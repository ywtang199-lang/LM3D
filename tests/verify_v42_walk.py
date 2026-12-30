#!/usr/bin/env python3
"""V4.2 continuous GPU walk verification for the west stair & two classrooms.

Serves `.cache/campus/v42/dist` over local HTTP, reads `plan` from
`.cache/campus/v4-west/west.json`, and drives real-GPU Chromium (first and
third person perspectives) using the existing Playwright keyboard + autopilot
heading controller from `verify_r2_w1a.py`.

For each perspective, the player is positioned ONLY ONCE at the south exterior
start point (`x = outside center`, `y = 33.4`), then walks continuously via
normal held `W` input (no teleport, reset, fly, or jump):
  outside (y=33.4) -> entry steps -> porch -> F1.hall -> F1.door centerline
  -> F1.room (1.3m past door north edge) -> back to F1.hall -> west stair
  (12 out + turn + 12 back = 24 steps up) -> F2.hall -> F2.door centerline
  -> F2.room (1.3m past door north edge) -> back along the same route down
  24 steps -> outside (y=33.4).

Outputs `report.json`, per-perspective trace JSONs, and screenshots under
`.cache/campus/v42/walk`. Exits non-zero if any check, timeout, or error fails.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import math
import platform
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from verify_r2_w1a import (  # noqa: E402
    BROWSER_ARGS_GPU,
    JS_AUTOPILOT_INSTALL,
    JS_WAIT_FRAMES,
    JS_WEBGL_INFO,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIST = ROOT / ".cache" / "campus" / "v42" / "dist"
DEFAULT_WEST_JSON = ROOT / ".cache" / "campus" / "v4-west" / "west.json"
DEFAULT_OUT = ROOT / ".cache" / "campus" / "v42" / "walk"
VIEWPORT = {"width": 1440, "height": 810}


ROOM_ENTER_M = 1.3
HEIGHT_TOL_M = 0.09
TRANSITION_HEIGHT_TOL_M = 0.22
MAX_FRAME_JUMP_M = 1.5
POLL_INTERVAL_S = 0.05
FLOOR_MATCH_TOL_M = 0.09


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rect_cx(rect: list[float]) -> float:
    return (float(rect[0]) + float(rect[2])) * 0.5


def rect_cy(rect: list[float]) -> float:
    return (float(rect[1]) + float(rect[3])) * 0.5


def point_in_rect(x: float, y: float, rect: list[float], pad: float = 0.0) -> bool:
    return (
        float(rect[0]) - pad <= x <= float(rect[2]) + pad
        and float(rect[1]) - pad <= y <= float(rect[3]) + pad
    )


def git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        return None


def collect_hashes(dist_dir: Path, west_json: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    if west_json.is_file():
        hashes["west.json"] = sha256_file(west_json)
    west_glb = west_json.parent / "west.glb"
    if west_glb.is_file():
        hashes["west.glb"] = sha256_file(west_glb)
    index_html = dist_dir / "index.html"
    if index_html.is_file():
        hashes["dist/index.html"] = sha256_file(index_html)
    ext_glb = dist_dir / "models" / "campus_exterior.glb"
    if ext_glb.is_file():
        hashes["dist/models/campus_exterior.glb"] = sha256_file(ext_glb)
    for glb in sorted((dist_dir / "models").glob("west-*.glb")):
        hashes[f"dist/models/{glb.name}"] = sha256_file(glb)
    interiors_dir = dist_dir / "models" / "interiors"
    if interiors_dir.is_dir():
        for glb in sorted(interiors_dir.glob("*.glb")):
            hashes[f"dist/models/interiors/{glb.name}"] = sha256_file(glb)
    return hashes


def build_route(plan: dict[str, Any]) -> tuple[list[float], list[dict[str, Any]], dict[str, Any]]:
    surfaces = plan["surfaces"]
    openings = plan["openings"]
    levels = [float(v) for v in plan["levels"]]
    f1_z, turn_z, f2_z = levels[0], levels[1], levels[2]
    outside = surfaces["outside"]
    outside_z = float(outside[4])

    entry_x = rect_cx(outside)
    porch_y = rect_cy(surfaces["porch"])
    outside_y = rect_cy(outside)
    start_y = round(outside[1] - 0.48, 4)
    hall_y = rect_cy(surfaces["F1.hall"])
    landing_y = rect_cy(surfaces["F1.landing"])

    f1_door = openings["F1.door"]
    f1_door_x = float(f1_door["anchor"][0])
    f1_door_y = float(f1_door["anchor"][1])
    f1_door_north = float(f1_door["bounds"][1][1])
    f1_room_y = f1_door_north + ROOM_ENTER_M

    f2_door = openings["F2.door"]
    f2_door_x = float(f2_door["anchor"][0])
    f2_door_y = float(f2_door["anchor"][1])
    f2_door_north = float(f2_door["bounds"][1][1])
    f2_room_y = f2_door_north + ROOM_ENTER_M

    out_x = rect_cx(surfaces["well.out.01"])
    back_x = rect_cx(surfaces["well.back.01"])
    well_south_y = float(surfaces["well.out.01"][1])
    turn_y = rect_cy(surfaces["well.turn"])

    start = [round(entry_x, 4), start_y, round(outside_z, 4)]

    def wp(
        label: str,
        x: float,
        y: float,
        expect_z: float,
        tol: float = 0.14,
        z_tol: float = HEIGHT_TOL_M,
    ) -> dict[str, Any]:
        return {
            "label": label,
            "x": round(x, 4),
            "y": round(y, 4),
            "expectZ": round(expect_z, 4),
            "tol": tol,
            "zTol": z_tol,
        }

    path = [
        wp("porch_in", entry_x, porch_y, f1_z, tol=0.16),
        wp("F1.hall_in", entry_x, hall_y, f1_z, tol=0.16),
        wp("F1.door_align", f1_door_x, hall_y, f1_z, tol=0.12),
        wp("F1.door_threshold", f1_door_x, f1_door_y, f1_z, tol=0.10),
        wp("F1.room_in", f1_door_x, f1_room_y, f1_z, tol=0.12),
        wp("F1.door_exit", f1_door_x, f1_door_y, f1_z, tol=0.10),
        wp("F1.hall_after_room", f1_door_x, hall_y, f1_z, tol=0.14),
        wp("F1.stair_approach", out_x, hall_y, f1_z, tol=0.14),
        wp("F1.landing_up", out_x, landing_y, f1_z, tol=0.14),
        wp("well.out_start", out_x, well_south_y, f1_z, tol=0.14, z_tol=TRANSITION_HEIGHT_TOL_M),
        wp("well.turn_up_west", out_x, turn_y, turn_z, tol=0.16),
        wp("well.turn_up_east", back_x, turn_y, turn_z, tol=0.16),
        wp("well.back_top", back_x, well_south_y, f2_z, tol=0.16, z_tol=TRANSITION_HEIGHT_TOL_M),
        wp("F2.landing_up", back_x, landing_y, f2_z, tol=0.16),
        wp("F2.hall_up", back_x, hall_y, f2_z, tol=0.16),
        wp("F2.door_align", f2_door_x, hall_y, f2_z, tol=0.12),
        wp("F2.door_threshold", f2_door_x, f2_door_y, f2_z, tol=0.10),
        wp("F2.room_in", f2_door_x, f2_room_y, f2_z, tol=0.12),
        wp("F2.door_exit", f2_door_x, f2_door_y, f2_z, tol=0.10),
        wp("F2.hall_after_room", f2_door_x, hall_y, f2_z, tol=0.14),
        wp("F2.stair_approach", back_x, hall_y, f2_z, tol=0.14),
        wp("F2.landing_down", back_x, landing_y, f2_z, tol=0.14),
        wp("well.back_start_down", back_x, well_south_y, f2_z, tol=0.14, z_tol=TRANSITION_HEIGHT_TOL_M),
        wp("well.turn_down_east", back_x, turn_y, turn_z, tol=0.16),
        wp("well.turn_down_west", out_x, turn_y, turn_z, tol=0.16),
        wp("well.out_bottom", out_x, well_south_y, f1_z, tol=0.16, z_tol=TRANSITION_HEIGHT_TOL_M),
        wp("F1.landing_down", out_x, landing_y, f1_z, tol=0.16),
        wp("F1.hall_down", out_x, hall_y, f1_z, tol=0.16),
        wp("F1.exit_align", entry_x, hall_y, f1_z, tol=0.16),
        wp("porch_out", entry_x, porch_y, f1_z, tol=0.16),
        wp("outside_landing", entry_x, outside_y, outside_z, tol=0.16),
        wp("outside_return", entry_x, start_y, outside_z, tol=0.16),
    ]

    meta = {
        "levels": levels,
        "outsideZ": outside_z,
        "startY": start_y,
        "f1DoorX": f1_door_x,
        "f1DoorNorthY": f1_door_north,
        "f1RoomTargetY": f1_room_y,
        "f2DoorX": f2_door_x,
        "f2DoorNorthY": f2_door_north,
        "f2RoomTargetY": f2_room_y,
    }
    return start, path, meta


def analyze_treads(
    samples: list[dict[str, Any]],
    surfaces: dict[str, list[float]],
    ordered_keys: list[str],
    tol_z: float = FLOOR_MATCH_TOL_M,
) -> tuple[list[str], list[str], dict[str, dict[str, Any]]]:
    hit_keys: list[str] = []
    missing_keys: list[str] = []
    details: dict[str, dict[str, Any]] = {}
    for key in ordered_keys:
        rect = surfaces[key]
        expect_z = float(rect[4])
        matched = [
            s
            for s in samples
            if s.get("grounded")
            and point_in_rect(float(s["x"]), float(s["y"]), rect)
            and abs(float(s["z"]) - expect_z) <= tol_z
        ]
        if matched:
            hit_keys.append(key)
            details[key] = {
                "count": len(matched),
                "expectZ": round(expect_z, 4),
                "firstFrame": matched[0]["f"],
                "zSample": matched[0]["z"],
            }
        else:
            missing_keys.append(key)
    return hit_keys, missing_keys, details


def evaluate_route_samples(
    plan: dict[str, Any],
    path: list[dict[str, Any]],
    meta: dict[str, Any],
    result: dict[str, Any],
    timed_out: bool,
) -> tuple[dict[str, bool], dict[str, Any], list[str]]:
    surfaces = plan["surfaces"]
    samples: list[dict[str, Any]] = result.get("samples", [])
    wp_events: list[dict[str, Any]] = result.get("waypointEvents", [])
    ev_by_label = {ev.get("label"): ev for ev in wp_events if ev.get("label")}

    out_keys = [f"well.out.{i:02d}" for i in range(1, 13)]
    back_keys = [f"well.back.{i:02d}" for i in range(1, 13)]
    up_order = out_keys + back_keys
    down_order = list(reversed(back_keys)) + list(reversed(out_keys))

    wp_by_label = {w["label"]: w for w in path}
    height_mismatches: list[dict[str, Any]] = []
    for ev in wp_events:
        lbl = ev.get("label")
        spec = wp_by_label.get(lbl, {})
        expect_z = spec.get("expectZ", ev.get("expectZ"))
        z_tol = float(spec.get("zTol", HEIGHT_TOL_M))
        if expect_z is not None:
            dz = abs(float(ev["z"]) - float(expect_z))
            if dz > z_tol or not ev.get("grounded"):
                height_mismatches.append({
                    "label": lbl,
                    "x": ev.get("x"),
                    "y": ev.get("y"),
                    "z": ev.get("z"),
                    "expectZ": expect_z,
                    "dz": round(dz, 4),
                    "zTol": z_tol,
                    "grounded": ev.get("grounded"),
                })

    ungrounded = [s for s in samples if not s.get("grounded")]
    flying = [s for s in samples if s.get("flying")]
    max_frame_jump = 0.0
    max_jump_at: dict[str, Any] | None = None
    for i in range(1, len(samples)):
        a, b = samples[i - 1], samples[i]
        d_xy = math.hypot(float(b["x"]) - float(a["x"]), float(b["y"]) - float(a["y"]))
        if d_xy > max_frame_jump:
            max_frame_jump = d_xy
            max_jump_at = {
                "fromFrame": a.get("f"),
                "toFrame": b.get("f"),
                "from": [a.get("x"), a.get("y"), a.get("z")],
                "to": [b.get("x"), b.get("y"), b.get("z")],
                "distXY": round(d_xy, 4),
            }

    f1_rect = surfaces["F1.room"]
    f2_rect = surfaces["F2.room"]
    f1_z, turn_z, f2_z = meta["levels"]
    outside_z = meta["outsideZ"]

    f1_room_hits = [
        s
        for s in samples
        if s.get("grounded")
        and point_in_rect(float(s["x"]), float(s["y"]), f1_rect)
        and abs(float(s["x"]) - meta["f1DoorX"]) <= 0.30
        and float(s["y"]) >= meta["f1RoomTargetY"] - 0.16
        and abs(float(s["z"]) - f1_z) <= HEIGHT_TOL_M
    ]
    f2_room_hits = [
        s
        for s in samples
        if s.get("grounded")
        and point_in_rect(float(s["x"]), float(s["y"]), f2_rect)
        and abs(float(s["x"]) - meta["f2DoorX"]) <= 0.30
        and float(s["y"]) >= meta["f2RoomTargetY"] - 0.16
        and abs(float(s["z"]) - f2_z) <= HEIGHT_TOL_M
    ]

    if "F1.landing_up" in ev_by_label and "F2.landing_up" in ev_by_label:
        up_start_f = int(ev_by_label["F1.landing_up"]["frame"])
        up_end_f = int(ev_by_label["F2.landing_up"]["frame"])
        up_samples = [s for s in samples if up_start_f <= int(s["f"]) <= up_end_f]
    else:
        up_samples = []

    if "F2.landing_down" in ev_by_label and "F1.landing_down" in ev_by_label:
        down_start_f = int(ev_by_label["F2.landing_down"]["frame"])
        down_end_f = int(ev_by_label["F1.landing_down"]["frame"])
        down_samples = [s for s in samples if down_start_f <= int(s["f"]) <= down_end_f]
    else:
        down_samples = []

    # Preserve frame-only misses for comparison. A slow frame can contain multiple
    # actual foot contacts. Never interpolate heights between rendered frames.
    def contacts(frames):
        if not frames or result.get("contacts") is None:
            return frames
        return [s for s in result["contacts"] if frames[0]["f"] <= s["f"] <= frames[-1]["f"]]

    up_hit, up_missing, up_details = analyze_treads(contacts(up_samples), surfaces, up_order)
    down_hit, down_missing, down_details = analyze_treads(contacts(down_samples), surfaces, down_order)

    # Also compute rounded riser levels for cross-check with verify_north_revision.py.
    half_rise = turn_z - f1_z
    up_levels = {round((float(s["z"]) - f1_z) * 12.0 / half_rise) for s in up_samples} if up_samples else set()
    down_levels = {round((float(s["z"]) - f1_z) * 12.0 / half_rise) for s in down_samples} if down_samples else set()

    end = samples[-1] if samples else None
    returned_outside = bool(
        end
        and end.get("grounded")
        and float(end["y"]) <= meta["startY"] + 0.25
        and abs(float(end["z"]) - outside_z) <= HEIGHT_TOL_M
    )

    checks = {
        "completedRoute": (not timed_out) and result.get("wpIndex") == len(path),
        "noStall": not bool(result.get("stuck")),
        "noTimeout": not timed_out,
        "noTeleportOrAirborne": (not flying) and (not ungrounded) and max_frame_jump <= MAX_FRAME_JUMP_M,
        "floorHeightsOk": len(height_mismatches) == 0,
        "visitedF1Room": len(f1_room_hits) > 0,
        "visitedF2Room": len(f2_room_hits) > 0,
        "stairsUp24": len(up_missing) == 0 and len(up_hit) == 24,
        "stairsDown24": len(down_missing) == 0 and len(down_hit) == 24,
        "returnedOutside": returned_outside,
    }

    details = {
        "sampleCount": len(samples),
        "waypointCount": len(path),
        "reachedWaypoints": result.get("wpIndex", 0),
        "ungroundedCount": len(ungrounded),
        "ungroundedExamples": ungrounded[:5],
        "flyingCount": len(flying),
        "maxFrameJumpM": round(max_frame_jump, 4),
        "maxJumpAt": max_jump_at,
        "heightMismatches": height_mismatches,
        "f1RoomHitCount": len(f1_room_hits),
        "f2RoomHitCount": len(f2_room_hits),
        "stairsUpHitCount": len(up_hit),
        "contactSource": "physics" if result.get("contacts") is not None else "frames",
        "frameOnlyUpMissing": analyze_treads(up_samples, surfaces, up_order)[1],
        "frameOnlyDownMissing": analyze_treads(down_samples, surfaces, down_order)[1],
        "stairsUpMissing": up_missing,
        "stairsUpRoundedLevelCount": len(up_levels),
        "stairsUpTreads": up_details,
        "stairsDownHitCount": len(down_hit),
        "stairsDownMissing": down_missing,
        "stairsDownRoundedLevelCount": len(down_levels),
        "stairsDownTreads": down_details,
        "endSample": end,
    }

    failures = [k for k, ok in checks.items() if not ok]
    return checks, details, failures


def run_perspective(
    page: Any,
    view: str,
    start: list[float],
    path: list[dict[str, Any]],
    plan: dict[str, Any],
    meta: dict[str, Any],
    out_dir: Path,
    route_timeout_s: float,
) -> dict[str, Any]:
    # Position ONLY ONCE at the south exterior start point for this perspective.
    page.evaluate(
        "a => { d.setFlying(false); d.teleportPlayerBlender(a.pos, a.heading); d.setPerspective(a.view); }",
        {"pos": start, "heading": 0, "view": view},
    )
    page.evaluate(JS_WAIT_FRAMES, 36)

    start_shot = out_dir / f"{view}-start.png"
    page.screenshot(path=str(start_shot))
    screenshots = [start_shot.name]

    js_path = [{"x": w["x"], "y": w["y"], "tol": w["tol"], "label": w["label"], "expectZ": w["expectZ"]} for w in path]
    page.evaluate("""path => {
        const r = window.__r2w;
        r.contacts = null;
        if (d.extensions?.west?.observeSteps) {
            r.contacts = [];
            d.extensions.west.observeSteps((x,y,z) => {
                if (r.active) r.contacts.push({x,y,z,grounded:true,f:r.frame+1});
            });
        }
        r.start({ path, autopilot: true, tol: 0.14 });
    }""", js_path)

    progress_log: list[dict[str, Any]] = []
    t0 = time.monotonic()
    deadline = t0 + route_timeout_s
    timed_out = False
    last_wp_logged = -1
    last_poll: dict[str, Any] = {}

    page.keyboard.down("w")
    try:
        while True:
            last_poll = page.evaluate("() => window.__r2w.poll()")
            wp_idx = int(last_poll.get("wpIndex", 0))
            now = time.monotonic()
            if wp_idx != last_wp_logged or (progress_log and now - progress_log[-1]["elapsedS"] >= 5.0):
                st = last_poll.get("lastState") or {}
                entry = {
                    "elapsedS": round(now - t0, 2),
                    "wpIndex": wp_idx,
                    "wpCount": len(path),
                    "nextLabel": path[wp_idx]["label"] if wp_idx < len(path) else "DONE",
                    "x": round(float(st["x"]), 4) if "x" in st else None,
                    "y": round(float(st["y"]), 4) if "y" in st else None,
                    "z": round(float(st["z"]), 4) if "z" in st else None,
                    "grounded": st.get("grounded"),
                }
                progress_log.append(entry)
                print(
                    f"[{view}] t={entry['elapsedS']:6.2f}s wp={wp_idx:02d}/{len(path)} "
                    f"next={entry['nextLabel']} pos=({entry['x']},{entry['y']},{entry['z']}) "
                    f"grounded={entry['grounded']}",
                    flush=True,
                )
                last_wp_logged = wp_idx
            if last_poll.get("done"):
                break
            if now >= deadline:
                timed_out = True
                break
            time.sleep(POLL_INTERVAL_S)
    finally:
        page.keyboard.up("w")

    elapsed_s = round(time.monotonic() - t0, 2)
    result = page.evaluate("""() => {
        d.extensions?.west?.observeSteps?.();
        return {...window.__r2w.stop(), contacts:window.__r2w.contacts};
    }""")
    if timed_out:
        result["reason"] = "timeout"

    checks, details, failures = evaluate_route_samples(plan, path, meta, result, timed_out)
    checks["perspective"] = all(s["persp"] == view and s["mode"] == "fps" for s in result["samples"])
    if not checks["perspective"]:
        failures.append("unexpected perspective or camera mode")
    ok = len(failures) == 0

    end_sample = result["samples"][-1] if result.get("samples") else (last_poll.get("lastState") or None)
    failure_coords = None
    if not ok:
        wp_idx = int(result.get("wpIndex", 0))
        failure_coords = {
            "reason": result.get("reason"),
            "wpIndex": wp_idx,
            "targetLabel": path[wp_idx]["label"] if wp_idx < len(path) else None,
            "targetXY": [path[wp_idx]["x"], path[wp_idx]["y"]] if wp_idx < len(path) else None,
            "actual": end_sample,
        }
        fail_shot = out_dir / f"{view}-failure.png"
        page.screenshot(path=str(fail_shot))
        screenshots.append(fail_shot.name)
    else:
        done_shot = out_dir / f"{view}-done.png"
        page.screenshot(path=str(done_shot))
        screenshots.append(done_shot.name)

    trace_path = out_dir / f"{view}-trace.json"
    trace_path.write_text(
        json.dumps(
            {
                "view": view,
                "start": start,
                "reason": result.get("reason"),
                "timedOut": timed_out,
                "wpIndex": result.get("wpIndex"),
                "wpCount": len(path),
                "waypointEvents": result.get("waypointEvents", []),
                "samples": result.get("samples", []),
                "contacts": result.get("contacts"),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return {
        "view": view,
        "ok": ok,
        "reason": result.get("reason"),
        "elapsedS": elapsed_s,
        "routeTimeoutS": route_timeout_s,
        "start": start,
        "end": end_sample,
        "failureCoords": failure_coords,
        "failures": failures,
        "checks": checks,
        "details": details,
        "progressLog": progress_log,
        "screenshots": screenshots,
        "traceFile": trace_path.name,
    }


def check_edges(page, plan, view):
    """Separate contact tests after the uninterrupted trip. Hold W, then back out with S."""
    surfaces = plan["surfaces"]
    door = plan["openings"]["F1.door"]["bounds"][0]
    x, south, east, _, z = surfaces["well.out.06"]
    y = south + .15
    tests = [
        ("solid_wall", [door[0]+2,door[1]-1.4,door[2]], 0, 1, 1, door[1]),
        ("closed_neighbor", [surfaces["F1.hall"][2]+.95,door[1]-1.4,door[2]], 0, 1, 1, door[1]+.05),
        ("inner_rail", [east-1.3,y,z], 90, 0, 1, east),
        ("outer_wall", [x+1.3,y,z], -90, 0, -1, x),
    ]
    results = {}
    for name, start, yaw, axis, sign, limit in tests:
        page.evaluate("a => {d.teleportPlayerBlender(a.start,a.yaw); d.setPerspective(a.view)}",
                      dict(start=start,yaw=yaw,view=view))
        page.evaluate(JS_WAIT_FRAMES, 15)
        positions = []
        for key, frames in (("w",28), ("s",12)):
            page.keyboard.down(key)
            try:
                page.evaluate(JS_WAIT_FRAMES, frames)
            finally:
                page.keyboard.up(key)
            positions.append(page.evaluate("d.getPlayerBlenderPos()"))
        contact, retreat = positions
        gap = (limit-contact[axis])*sign
        ok = (0.25 < gap < .55 and (contact[axis]-retreat[axis])*sign > .35
              and all(abs(p[2]-start[2]) < .03 for p in positions))
        results[name] = dict(start=start,contact=contact,retreat=retreat,ok=ok)
    return results


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="V4.2 continuous GPU walk verifier")
    ap.add_argument("--dist", type=Path, default=DEFAULT_DIST, help="Directory to serve")
    ap.add_argument("--west-json", type=Path, default=DEFAULT_WEST_JSON, help="Path to west.json")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output directory")
    ap.add_argument("--route-timeout", type=float, default=120.0, help="Per-route timeout in seconds")
    ap.add_argument("--views", default="first,third", help="Comma-separated perspectives")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    dist_dir = args.dist.resolve()
    west_json = args.west_json.resolve()
    out_dir = args.out.resolve()
    views = [v.strip() for v in args.views.split(",") if v.strip()]
    if not views or any(v not in {"first", "third"} for v in views):
        raise ValueError(f"Invalid views: {views}")
    if not west_json.is_file():
        print(f"ERROR: missing west.json: {west_json}", file=sys.stderr)
        return 2
    if not dist_dir.is_dir():
        print(f"ERROR: missing dist dir: {dist_dir}", file=sys.stderr)
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    plan = json.loads(west_json.read_text(encoding="utf-8"))["plan"]
    start, path, meta = build_route(plan)

    console_errors: list[str] = []
    page_errors: list[str] = []
    errors: list[str] = []

    report: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "commit": git_commit(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "viewport": VIEWPORT,
        "distDir": str(dist_dir),
        "westJson": str(west_json),
        "outDir": str(out_dir),
        "routeTimeoutS": args.route_timeout,
        "hashes": collect_hashes(dist_dir, west_json),
        "routeMeta": meta,
        "consoleErrors": console_errors,
        "pageErrors": page_errors,
        "debugErrors": [],
        "routes": {},
        "errors": errors,
        "ok": False,
    }

    handler = functools.partial(QuietHandler, directory=str(dist_dir))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
                try:
                    page = browser.new_page(viewport=VIEWPORT)
                    requests = report["roomRequests"] = []
                    page.on("request", lambda req: requests.append(req.url.split("/")[-1])
                            if "/models/west-" in req.url else None)
                    page.on("pageerror", lambda e: page_errors.append(str(e)))
                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.add_init_script(
                        "window.__v42Rejections = []; "
                        "window.addEventListener('unhandledrejection', e => "
                        "window.__v42Rejections.push(String(e.reason || e)));"
                    )
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_function("window.__campusDebug?.isLoaded()", timeout=180000)
                    page.evaluate("() => { window.d = window.__campusDebug; d.dismissIntro(); d.setQuality('high'); }")
                    page.evaluate(JS_AUTOPILOT_INSTALL)

                    report["browser"] = browser.version
                    report["gpu"] = page.evaluate(JS_WEBGL_INFO)

                    multi = any(r.get("building") for r in page.evaluate("d.extensions?.west?.state() ?? []"))
                    if multi and requests:
                        errors.append("Unexpected room prefetch at spawn")
                    for view in views:
                        offset = len(requests)
                        route_report = run_perspective(
                            page=page,
                            view=view,
                            start=start,
                            path=path,
                            plan=plan,
                            meta=meta,
                            out_dir=out_dir,
                            route_timeout_s=args.route_timeout,
                        )
                        report["routes"][view] = route_report
                        if not route_report["ok"]:
                            errors.append(f"{view}: {route_report['failures']}")
                        if multi:
                            expected = {f"west-{plan['building']}-{level}.glb" for level in ("F1", "F2")}
                            if set(requests[offset:]) != expected:
                                errors.append(f"{view}: wrong room selection {requests[offset:]}")
                            if page.evaluate("d.extensions.west.state().some(r=>r.active||r.pending)"):
                                errors.append(f"{view}: room still resident outside")
                        contacts = check_edges(page, plan, view)
                        route_report["contacts"] = contacts
                        errors.extend(f"{view}: {name}" for name, test in contacts.items() if not test["ok"])

                    rejections = page.evaluate("() => window.__v42Rejections || []")
                    for rej in rejections:
                        page_errors.append(f"unhandledrejection: {rej}")
                    debug_errors = page.evaluate("() => d.getErrors?.() || []")
                    report["debugErrors"] = debug_errors
                    if console_errors:
                        errors.append(f"consoleErrors ({len(console_errors)})")
                    if page_errors:
                        errors.append(f"pageErrors ({len(page_errors)})")
                    if debug_errors:
                        errors.append(f"debugErrors ({len(debug_errors)})")
                finally:
                    browser.close()
        finally:
            server.shutdown()

    report["ok"] = len(errors) == 0
    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"REPORT: {report_path} ok={report['ok']} errors={errors}", flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
