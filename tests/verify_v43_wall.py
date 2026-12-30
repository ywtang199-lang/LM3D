#!/usr/bin/env python3
"""V4.3 reproducible wall-stuck & third-person camera verification for 4# 麓思楼 (B3_TEACHING).

Supports comparing a frozen V4.2 dist build (`.cache/campus/v42/dist`) against the live
source served by a temporary Vite dev server (no `npm run build`, no changes to `dist/`).

Checks on B3_TEACHING (S = 12.25):
  1. Backing up (S), diagonal backing (S+A / S+D), and diagonal wall sliding (W+A / W+D)
     at red-brick inside corners (1F/2F SW portal corner, west stairwell NE/NW corners,
     north classroom wall seam, and SE brick corner).
  2. Negative anti-clip & radius-integrity checks: pushing straight into solid walls and
     the SE brick corner must stay blocked with no clipping, no teleporting, and clean escape.
  3. Third-person camera 360-degree heading sweep (12 headings x 30 deg) at 6 tight corner
     positions: verifies no collider blocks the segment between player head and camera.
  4. Stair sanity check in B3_TEACHING west stairwell (continuous grounded ascent + descent)
     to confirm stair feel/probes are preserved.
  5. Screenshots and structured JSON report for direct before/after comparison.

Examples:
    python -u tests/verify_v43_wall.py --dist .cache/campus/v42/dist --out .cache/campus/v43/before
    python -u tests/verify_v43_wall.py --vite --out .cache/campus/v43/after
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import math
import os
import platform
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from verify_r2_w1a import (  # noqa: E402
    BROWSER_ARGS_GPU,
    JS_WAIT_FRAMES,
    JS_WEBGL_INFO,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIST = ROOT / ".cache" / "campus" / "v42" / "dist"
DEFAULT_OUT = ROOT / ".cache" / "campus" / "v43" / "report"
VIEWPORT = {"width": 1280, "height": 720}
S_B3 = 12.25
MAX_SINGLE_STEP_M = 1.0


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return None


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_http(url: str, timeout_s: float = 45.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if 200 <= resp.status < 400:
                    return
        except Exception as exc:
            last_err = exc
        time.sleep(0.4)
    raise RuntimeError(f"Server did not start at {url}: {last_err}")


def start_vite_server() -> tuple[subprocess.Popen[str], str, Path]:
    port = find_free_port()
    env = os.environ.copy()
    env["DEV_PORT"] = str(port)
    env["PORT"] = str(port)
    npx = shutil.which("npx") or shutil.which("npx.cmd") or "npx"
    log_path = Path(__file__).resolve().parent.parent / ".cache" / "campus" / "v43" / "vite_dev.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_fh = log_path.open("w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        [npx, "vite", "--host", "127.0.0.1", "--port", str(port), "--strictPort", "--clearScreen", "false"],
        cwd=str(ROOT),
        env=env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    url = f"http://127.0.0.1:{port}/"
    try:
        wait_for_http(url, timeout_s=45.0)
    except Exception:
        stop_process(proc)
        raise
    return proc, url, log_path


def stop_process(proc: subprocess.Popen[str] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.terminate()
            proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def hold_keys(page: Any, keys: list[str], frames: int) -> None:
    for k in keys:
        page.keyboard.down(k)
    try:
        page.evaluate("""ms => new Promise(done => {
            const start = performance.now();
            function tick() {
                if (performance.now()-start >= ms) done();
                else requestAnimationFrame(tick);
            }
            requestAnimationFrame(tick);
        })""", frames * 1000 / 60)
    finally:
        for k in keys:
            page.keyboard.up(k)


def dist2d(a: list[float], b: list[float]) -> float:
    return math.hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))


def sample_hold(page: Any, keys: list[str], steps: int, frames_per_step: int = 5) -> dict[str, Any]:
    start = page.evaluate("d.getPlayerBlenderPos()")
    prev = start
    max_step = 0.0
    ungrounded = 0
    total_frames = steps * frames_per_step
    for k in keys:
        page.keyboard.down(k)
    try:
        # Record frames inside the browser. CDP round trips lost frames and
        # extended a 0.42 s keypress to several seconds on slower machines.
        samples = page.evaluate("""ms => new Promise(done => {
            const start = performance.now(), samples = [];
            function tick() {
                const {feetBlender, grounded} = d.getPlayerState();
                samples.push({feetBlender, grounded});
                if (performance.now()-start >= ms) done(samples);
                else requestAnimationFrame(tick);
            }
            requestAnimationFrame(tick);
        })""", total_frames * 1000 / 60)
        for st in samples:
            cur = st["feetBlender"]
            step_d = dist2d(prev, cur)
            if step_d > max_step:
                max_step = step_d
            if not st["grounded"]:
                ungrounded += 1
            prev = cur
    finally:
        for k in keys:
            page.keyboard.up(k)
    end = prev
    return {
        "start": [round(float(v), 4) for v in start],
        "end": [round(float(v), 4) for v in end],
        "movedM": round(dist2d(start, end), 4),
        "maxStepM": round(max_step, 4),
        "ungroundedSteps": ungrounded,
    }


def teleport(page: Any, pos: list[float], heading: float, view: str = "third", settle_frames: int = 12) -> None:
    page.evaluate(
        "a => { d.setFlying(false); d.teleportPlayerBlender(a.pos, a.hdg); d.setPerspective(a.view); }",
        {"pos": pos, "hdg": heading, "view": view},
    )
    page.evaluate(JS_WAIT_FRAMES, settle_frames)


def run_movement_cases(page: Any, out_dir: Path) -> list[dict[str, Any]]:
    # Each subtest: (label, keys, steps, expect_mode, min_moved_m, boundary_check)
    # expect_mode:
    #   "move": must escape / slide >= min_moved_m without teleporting
    #   "block": negative anti-clip check — must stay blocked by solid wall
    cases: list[dict[str, Any]] = [
        {
            "name": "b3_1f_corridor_north_seam",
            "start": [26.0, S_B3 + 2.2, 0.42],
            "heading": 20,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 35,
            "shot": "case_corridor_north_seam.png",
            "subtests": [
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.65},
                {"label": "slide_wd_east", "keys": ["w", "d"], "steps": 5, "expect": "move", "minMovedM": 0.55},
                {"label": "slide_wa_west", "keys": ["w", "a"], "steps": 5, "expect": "move", "minMovedM": 0.55},
            ],
        },
        {
            "name": "b3_1f_stair_w_ne_corner",
            "start": [31.5, S_B3 + 2.8, 0.42],
            "heading": 45,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 45,
            "shot": "case_stair_w_ne_corner.png",
            "subtests": [
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.60},
                {"label": "diag_sa_west", "keys": ["s", "a"], "steps": 5, "expect": "move", "minMovedM": 0.35},
                {"label": "diag_sd_south", "keys": ["s", "d"], "steps": 5, "expect": "move", "minMovedM": 0.60},
            ],
        },
        {
            "name": "b3_1f_stair_w_nw_corner",
            "start": [30.5, S_B3 + 2.8, 0.42],
            "heading": 315,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 45,
            "shot": "case_stair_w_nw_corner.png",
            "subtests": [
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.60},
                {"label": "diag_sa_south", "keys": ["s", "a"], "steps": 5, "expect": "move", "minMovedM": 0.60},
                {"label": "diag_sd_east", "keys": ["s", "d"], "steps": 5, "expect": "move", "minMovedM": 0.35},
            ],
        },
        {
            "name": "b3_1f_sw_brick_corner",
            "start": [25.2, S_B3 + 2.0, 0.42],
            "heading": 225,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 45,
            "shot": "case_1f_sw_corner.png",
            "subtests": [
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.80},
                {"label": "diag_sa_east", "keys": ["s", "a"], "steps": 5, "expect": "move", "minMovedM": 0.80},
                {"label": "diag_sd_north", "keys": ["s", "d"], "steps": 5, "expect": "move", "minMovedM": 0.80},
            ],
        },
        {
            "name": "b3_2f_sw_brick_corner",
            "start": [25.2, S_B3 + 2.0, 4.27],
            "heading": 225,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 45,
            "shot": "case_2f_sw_corner.png",
            "subtests": [
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.30},
                {"label": "diag_sa_east", "keys": ["s", "a"], "steps": 5, "expect": "move", "minMovedM": 0.60},
                {"label": "diag_sd_north", "keys": ["s", "d"], "steps": 5, "expect": "move", "minMovedM": 0.30},
            ],
        },
        {
            "name": "b3_1f_se_brick_corner_escape_and_block",
            "start": [68.2, S_B3 + 2.0, 0.42],
            "heading": 135,
            "view": "third",
            "approachKeys": ["w"],
            "approachFrames": 45,
            "shot": "case_se_corner.png",
            "subtests": [
                {"label": "block_w_corner", "keys": ["w"], "steps": 5, "expect": "block", "maxMovedM": 0.12},
                {"label": "block_wa_east", "keys": ["w", "a"], "steps": 5, "expect": "block", "maxMovedM": 0.12},
                {"label": "block_wd_south", "keys": ["w", "d"], "steps": 5, "expect": "block", "maxMovedM": 0.12},
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.80},
                {"label": "diag_sa_north", "keys": ["s", "a"], "steps": 5, "expect": "move", "minMovedM": 0.80},
                {"label": "diag_sd_west", "keys": ["s", "d"], "steps": 5, "expect": "move", "minMovedM": 0.80},
            ],
        },
        {
            "name": "b3_1f_north_solid_wall_block_and_back",
            "start": [26.0, S_B3 + 2.2, 0.42],
            "heading": 0,
            "view": "first",
            "approachKeys": ["w"],
            "approachFrames": 35,
            "subtests": [
                {"label": "block_w_wall", "keys": ["w"], "steps": 5, "expect": "block", "maxMovedM": 0.12},
                {"label": "back_s", "keys": ["s"], "steps": 5, "expect": "move", "minMovedM": 0.80},
            ],
        },
    ]

    results: list[dict[str, Any]] = []
    for case in cases:
        teleport(page, case["start"], case["heading"], case["view"], settle_frames=14)
        hold_keys(page, case["approachKeys"], case["approachFrames"])
        contact_state = page.evaluate("() => ({ p: d.getPlayerState(), st: d.getStats() })")
        contact_pos = contact_state["p"]["feetBlender"]
        contact_cam = contact_state["st"]["cameraBlender"]
        if case.get("shot"):
            page.evaluate(JS_WAIT_FRAMES, 8)
            page.screenshot(path=str(out_dir / case["shot"]))

        sub_results: list[dict[str, Any]] = []
        case_ok = True
        for sub in case["subtests"]:
            teleport(page, case["start"], case["heading"], case["view"], settle_frames=10)
            hold_keys(page, case["approachKeys"], case["approachFrames"])
            res = sample_hold(page, sub["keys"], sub["steps"], frames_per_step=5)
            no_teleport = res["maxStepM"] <= MAX_SINGLE_STEP_M
            if sub["expect"] == "move":
                ok = res["movedM"] >= sub["minMovedM"] and no_teleport
            else:
                ok = res["movedM"] <= sub["maxMovedM"] and no_teleport
            # Verify z stayed on same floor (tolerance 0.25m for subtle step seams)
            dz = abs(res["end"][2] - res["start"][2])
            if dz > 0.25:
                ok = False
            sub_rec = {
                "label": sub["label"],
                "keys": sub["keys"],
                "expect": sub["expect"],
                "ok": ok,
                **res,
                "dzM": round(dz, 4),
            }
            sub_results.append(sub_rec)
            if not ok:
                case_ok = False
            print(
                f"  [{'PASS' if ok else 'FAIL'}] {case['name']} / {sub['label']:16s} "
                f"moved={res['movedM']:.3f}m maxStep={res['maxStepM']:.3f}m "
                f"from={res['start'][:2]} -> {res['end'][:2]}",
                flush=True,
            )

        results.append({
            "name": case["name"],
            "view": case["view"],
            "heading": case["heading"],
            "contactPos": [round(float(v), 4) for v in contact_pos],
            "contactCam": [round(float(v), 4) for v in contact_cam],
            "ok": case_ok,
            "subtests": sub_results,
        })
    return results


def run_camera_sweeps(page: Any, out_dir: Path) -> list[dict[str, Any]]:
    # Sweep 12 headings every 30 deg at tight B3_TEACHING brick corners in third-person.
    # Verify no collider blocks the segment from player head (z + 1.60) to camera.
    spots = [
        {"label": "1F_SW_brick_corner", "pos": [24.3, 13.1, 0.42], "shotHeading": 0},
        {"label": "2F_SW_brick_corner", "pos": [24.35, 13.0, 4.27], "shotHeading": 0},
        {"label": "1F_StairNE_brick_corner", "pos": [34.2, 18.0, 0.42], "shotHeading": 0},
        {"label": "1F_StairNW_brick_corner", "pos": [29.0, 18.0, 0.42], "shotHeading": 0},
        {"label": "1F_CorridorW_portal", "pos": [24.5, 14.5, 0.42], "shotHeading": 90},
        {"label": "1F_PierCorner", "pos": [26.6, 15.9, 0.42], "shotHeading": 240},
    ]

    results: list[dict[str, Any]] = []
    for spot in spots:
        pos = spot["pos"]
        blocked: list[dict[str, Any]] = []
        angles: list[dict[str, Any]] = []
        for hdg in range(0, 360, 30):
            teleport(page, pos, hdg, "third", settle_frames=14)
            st = page.evaluate("d.getStats()")
            cam = st["cameraBlender"]
            cam_dist = math.sqrt((cam[0] - pos[0]) ** 2 + (cam[1] - pos[1]) ** 2 + (cam[2] - (pos[2] + 1.60)) ** 2)
            # Use testCollisionStep at chest/head height (z+0.5 center -> ellipsoid spans z+0.5..z+2.2)
            # to check whether solid geometry lies strictly between player center and camera.
            step = page.evaluate(
                "a => d.testCollisionStep([a.p[0], a.p[1], a.p[2] + 0.5], [a.c[0], a.c[1], a.p[2] + 0.5])",
                {"p": pos, "c": cam},
            )
            gap = float(step["requestedDistance"]) - float(step["actualDistance"])
            # Ignore near-tangent grazing (<0.36 m ellipsoid radius margin when camera sits cleanly beside a wall).
            is_blocked = bool(step["blocked"]) and gap > 0.36
            rec = {
                "heading": hdg,
                "camBlender": [round(float(v), 3) for v in cam],
                "camDist3d": round(cam_dist, 3),
                "reqDist": step["requestedDistance"],
                "actDist": step["actualDistance"],
                "gapM": round(gap, 3),
                "blocked": is_blocked,
            }
            angles.append(rec)
            if is_blocked:
                blocked.append(rec)
            if hdg == spot["shotHeading"]:
                page.screenshot(path=str(out_dir / f"cam_{spot['label']}_h{hdg}.png"))
        ok = len(blocked) == 0
        print(
            f"  [{'PASS' if ok else 'FAIL'}] cam_sweep {spot['label']:24s} "
            f"blocked={len(blocked)}/12"
            + (f" first={blocked[0]}" if blocked else ""),
            flush=True,
        )
        results.append({
            "label": spot["label"],
            "pos": pos,
            "ok": ok,
            "blockedCount": len(blocked),
            "angles": angles,
        })
    return results


def run_stair_sanity(page: Any) -> dict[str, Any]:
    # Verify B3_TEACHING west stairwell walking up & backing down stays grounded and smooth.
    start = [30.2, S_B3 + 4.0, 0.42]
    teleport(page, start, 0, "third", settle_frames=16)
    up = sample_hold(page, ["w"], steps=12, frames_per_step=4)
    down = sample_hold(page, ["s"], steps=12, frames_per_step=4)
    rise = round(up["end"][2] - up["start"][2], 4)
    drop = round(down["start"][2] - down["end"][2], 4)
    ok = (
        rise >= 0.80
        and drop >= 0.60
        and up["ungroundedSteps"] == 0
        and down["ungroundedSteps"] == 0
        and up["maxStepM"] <= MAX_SINGLE_STEP_M
        and down["maxStepM"] <= MAX_SINGLE_STEP_M
    )
    print(
        f"  [{'PASS' if ok else 'FAIL'}] stair_sanity rise={rise:.3f}m drop={drop:.3f}m "
        f"ungrounded=({up['ungroundedSteps']},{down['ungroundedSteps']})",
        flush=True,
    )
    return {"ok": ok, "up": up, "down": down, "riseM": rise, "dropM": drop}


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="V4.3 B3_TEACHING wall & camera verification")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dist", type=Path, default=DEFAULT_DIST, help="Static dist directory to serve")
    mode.add_argument("--vite", action="store_true", help="Serve live repo source via temporary Vite dev server")
    ap.add_argument(
        "--glb-override",
        type=Path,
        default=None,
        help="Optional campus_exterior.glb to fulfill over Playwright route (defaults to V4.2 GLB in --vite mode)",
    )
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output directory for report + screenshots")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    vite_proc: subprocess.Popen[str] | None = None
    http_server_obj: http.server.ThreadingHTTPServer | None = None
    url = ""
    mode_label = "vite" if args.vite else "dist"
    target_info = "vite-dev-server" if args.vite else str(args.dist.resolve())
    glb_override: Path | None = None
    if args.glb_override is not None:
        glb_override = args.glb_override.resolve()
    elif args.vite and (DEFAULT_DIST / "models" / "campus_exterior.glb").is_file():
        glb_override = (DEFAULT_DIST / "models" / "campus_exterior.glb").resolve()

    hashes: dict[str, str] = {}
    if args.vite:
        ext_glb = glb_override if (glb_override and glb_override.is_file()) else (ROOT / "assets" / "models" / "campus_exterior.glb")
        if ext_glb.is_file():
            hashes[f"exterior_glb ({ext_glb.name})"] = sha256_file(ext_glb)
        fps_ts = ROOT / "src" / "player" / "fpsController.ts"
        if fps_ts.is_file():
            hashes["src/player/fpsController.ts"] = sha256_file(fps_ts)
    else:
        dist_dir = args.dist.resolve()
        if not dist_dir.is_dir():
            print(f"ERROR: missing dist dir: {dist_dir}", file=sys.stderr)
            return 2
        ext_glb = dist_dir / "models" / "campus_exterior.glb"
        if ext_glb.is_file():
            hashes["dist/models/campus_exterior.glb"] = sha256_file(ext_glb)
        idx = dist_dir / "index.html"
        if idx.is_file():
            hashes["dist/index.html"] = sha256_file(idx)

    console_errors: list[str] = []
    page_errors: list[str] = []
    report: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "commit": git_commit(),
        "mode": mode_label,
        "target": target_info,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "viewport": VIEWPORT,
        "hashes": hashes,
        "consoleErrors": console_errors,
        "pageErrors": page_errors,
        "debugErrors": [],
        "movementCases": [],
        "cameraSweeps": [],
        "stairSanity": None,
        "ok": False,
    }

    try:
        if args.vite:
            vite_proc, url, vite_log = start_vite_server()
            print(f"Started temporary Vite dev server: {url} (log: {vite_log})", flush=True)
        else:
            vite_log = None
            handler = functools.partial(QuietHandler, directory=str(args.dist.resolve()))
            http_server_obj = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=http_server_obj.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{http_server_obj.server_port}/"
            print(f"Serving static dist: {url}", flush=True)

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            try:
                page = browser.new_page(viewport=VIEWPORT)
                if glb_override is not None and glb_override.is_file():
                    glb_bytes = glb_override.read_bytes()
                    def _fulfill_glb(route: Any) -> None:
                        route.fulfill(status=200, content_type="model/gltf-binary", body=glb_bytes)
                    page.route("**/models/campus_exterior.glb*", _fulfill_glb)
                    print(f"Overriding campus_exterior.glb with: {glb_override}", flush=True)
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                if args.vite:
                    page.on(
                        "framenavigated",
                        lambda frame: print(f"  [nav] {frame.url}", flush=True) if frame == page.main_frame else None,
                    )
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
                )
                page.add_init_script(
                    "window.__v43Rejections = []; "
                    "window.addEventListener('unhandledrejection', e => "
                    "window.__v43Rejections.push(String(e.reason || e)));"
                )
                page.goto(url, wait_until="domcontentloaded", timeout=90000)
                page.wait_for_function("window.__campusDebug?.isLoaded()", timeout=180000)
                # Let Vite optimizeDeps/HMR finish any initial dev-only reload if it occurs.
                if args.vite:
                    page.wait_for_timeout(2000)
                    page.wait_for_function("window.__campusDebug?.isLoaded()", timeout=180000)
                page.evaluate("() => { window.d = window.__campusDebug; d.dismissIntro(); d.setQuality('high'); }")

                report["browser"] = browser.version
                report["gpu"] = page.evaluate(JS_WEBGL_INFO)

                print("=== Movement & Corner Cases ===", flush=True)
                report["movementCases"] = run_movement_cases(page, out_dir)
                print("=== Third-Person Camera Sweeps ===", flush=True)
                report["cameraSweeps"] = run_camera_sweeps(page, out_dir)
                print("=== Stair Sanity ===", flush=True)
                report["stairSanity"] = run_stair_sanity(page)

                rejections = page.evaluate("() => window.__v43Rejections || []")
                for rej in rejections:
                    page_errors.append(f"unhandledrejection: {rej}")
                report["debugErrors"] = page.evaluate("() => d.getErrors?.() || []")
            finally:
                browser.close()
    finally:
        if http_server_obj is not None:
            http_server_obj.shutdown()
        stop_process(vite_proc)

    moves_ok = all(c["ok"] for c in report["movementCases"]) and len(report["movementCases"]) > 0
    cams_ok = all(c["ok"] for c in report["cameraSweeps"]) and len(report["cameraSweeps"]) > 0
    stair_ok = bool(report["stairSanity"] and report["stairSanity"]["ok"])
    errs_ok = not console_errors and not page_errors and not report["debugErrors"]
    report["summary"] = {
        "movementPassed": sum(1 for c in report["movementCases"] if c["ok"]),
        "movementTotal": len(report["movementCases"]),
        "cameraSweepsPassed": sum(1 for c in report["cameraSweeps"] if c["ok"]),
        "cameraSweepsTotal": len(report["cameraSweeps"]),
        "totalBlockedHeadings": sum(c["blockedCount"] for c in report["cameraSweeps"]),
        "stairSanityOk": stair_ok,
        "errorCount": len(console_errors) + len(page_errors) + len(report["debugErrors"]),
    }
    report["ok"] = moves_ok and cams_ok and stair_ok and errs_ok

    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"REPORT: {report_path} ok={report['ok']} summary={report['summary']}", flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
