#!/usr/bin/env python3
"""V2 End-to-End Browser Verification (A2-A7) for the Lushan Meixihu campus 3D web game.

- Serves dist/ over local HTTP under both / and /campus/ (subpath deployment check).
- Drives the production build in headless Chromium (SwiftShader WebGL, 1280x720).
- Covers A2 cold start + subpath, A3 all 7 lazy interiors + leak cycles, A6/A7 gameplay
  regression + V2 exterior screenshots, and A4 fault injection / race conditions in a
  clean second page so intentional failures never pollute the normal-path error count.
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import json
import math
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"
REPORT_PATH = SHOTS / "verify_v2_report.json"
VIEWPORT = {"width": 1280, "height": 720}
INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
LOAD_TIMEOUT_MS = 240000

BROWSER_ARGS = [
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--ignore-gpu-blocklist",
    "--disable-dev-shm-usage",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
]

BROWSER_ARGS_GPU = [
    "--use-gl=angle",
    "--use-angle=d3d11",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--disable-dev-shm-usage",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
]

FORBIDDEN_INTERIOR_RE = re.compile(r"/models/interiors/")
FORBIDDEN_AVATAR_RE = re.compile(r"/custom_models/student_avatar\.glb$")
FORBIDDEN_LEGACY_RE = re.compile(r"/models/campus\.glb$")
EXTERIOR_MODEL_RE = re.compile(r"/models/campus_exterior\.glb$")

JS_WAIT_FRAMES = """(n) => new Promise((resolve) => {
  let i = 0;
  const step = () => { if (++i >= n) resolve(true); else requestAnimationFrame(step); };
  requestAnimationFrame(step);
})"""

JS_STATE = """() => {
  const d = window.__campusDebug;
  const s = d.getStats();
  return {
    loaded: d.isLoaded(),
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    stats: s,
    errorCount: d.getErrorCount(),
    errors: d.getErrors(),
    mood: d.getMood(),
    perspective: d.getPerspective(),
    flying: d.isFlying(),
    checkins: d.getCheckinState(),
  };
}"""

RACE_JS = """async () => {
  const d = window.__campusDebug;
  const accepted = d.enterInterior("canteen");
  const epochAfterCanteen = d.getInteriorLoadState().epoch;
  const pendingAfterCanteen = d.getInteriorLoadState().pending;
  // Wait long enough for the lazy loadInterior chunk to finish loading and issue
  // the route-delayed (800 ms) canteen.glb request before gym preempts it.
  await new Promise((r) => setTimeout(r, 350));
  const gymOk = await d.enterInteriorAsync("gym");
  const atGymCommit = {
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
  };
  await new Promise((r) => setTimeout(r, 1400));
  const s = d.getStats();
  return {
    accepted,
    epochAfterCanteen,
    pendingAfterCanteen,
    gymOk,
    atGymCommit,
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    packageName: s.packageName,
    grounded: s.grounded,
    collisionProxyCount: s.collisionProxyCount,
    groundProxyCount: s.groundProxyCount,
  };
}"""

CANCEL_JS = """async () => {
  const d = window.__campusDebug;
  const accepted = d.enterInterior("dorm");
  const pendingAfterEnter = d.getInteriorLoadState().pending;
  // Let the lazy loader issue the (route-delayed) dorm.glb request, then cancel
  // immediately via exitInterior() + setViewpoint("spawn").
  await new Promise((r) => setTimeout(r, 150));
  const pendingBeforeCancel = d.getInteriorLoadState().pending;
  const exitRet = d.exitInterior();
  const vpRet = d.setViewpoint("spawn");
  const pendingAfterCancel = d.getInteriorLoadState().pending;
  await new Promise((r) => setTimeout(r, 900));
  const mid = {
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    packageName: d.getStats().packageName,
  };
  await new Promise((r) => setTimeout(r, 500));
  const s = d.getStats();
  return {
    accepted,
    pendingAfterEnter,
    pendingBeforeCancel,
    exitRet,
    vpRet,
    pendingAfterCancel,
    mid,
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    packageName: s.packageName,
    grounded: s.grounded,
  };
}"""

OFFICE_404_JS = """async () => {
  const d = window.__campusDebug;
  const ok = await d.enterInteriorAsync("office");
  const s = d.getStats();
  return {
    ok,
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    packageName: s.packageName,
    grounded: s.grounded,
  };
}"""

OFFICE_RETRY_JS = """async () => {
  const d = window.__campusDebug;
  const ok = await d.enterInteriorAsync("office");
  const s = d.getStats();
  return {
    ok,
    active: d.getActiveInterior(),
    loadState: d.getInteriorLoadState(),
    packageName: s.packageName,
    grounded: s.grounded,
    collisionProxyCount: s.collisionProxyCount,
    groundProxyCount: s.groundProxyCount,
    activeTextureCount: s.activeTextureCount,
  };
}"""


def log(msg: str) -> None:
    print(msg, flush=True)


def wait_frames(page: Any, n: int = 6) -> None:
    page.evaluate(JS_WAIT_FRAMES, n)


def get_state(page: Any) -> dict[str, Any]:
    return page.evaluate(JS_STATE)


def url_parts(url: str) -> tuple[str, str, str]:
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme, (parsed.hostname or ""), parsed.path


class Results:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.failures: list[str] = []
        self.screenshots: dict[str, dict[str, Any]] = {}

    def check(self, name: str, cond: Any, detail: Any = None) -> bool:
        passed = bool(cond)
        entry: dict[str, Any] = {"name": name, "pass": passed}
        if detail is not None:
            entry["detail"] = detail
        self.checks.append(entry)
        if passed:
            log(f"[PASS] {name}")
        else:
            self.failures.append(name)
            try:
                rendered = json.dumps(detail, ensure_ascii=False, default=str)
            except Exception:
                rendered = str(detail)
            log(f"[FAIL] {name} | {rendered}")
        return passed

    @property
    def ok(self) -> bool:
        return len(self.failures) == 0

    def passed_count(self) -> int:
        return sum(1 for c in self.checks if c["pass"])


class QuietCampusHandler(http.server.SimpleHTTPRequestHandler):
    """Serves DIST at both /<path> and /campus/<path>."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".glb": "model/gltf-binary",
        ".gltf": "model/gltf+json",
        ".hdr": "application/octet-stream",
        ".wasm": "application/wasm",
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".json": "application/json",
    }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(DIST), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    @staticmethod
    def strip_campus_prefix(path: str) -> str:
        if path.startswith("/campus/"):
            return path[len("/campus"):]
        if path == "/campus":
            return "/"
        return path

    def translate_path(self, path: str) -> str:
        parsed = urllib.parse.urlsplit(path)
        return super().translate_path(self.strip_campus_prefix(parsed.path))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/campus":
            self.send_response(301)
            self.send_header("Location", "/campus/")
            self.end_headers()
            return
        if parsed.path in ("/favicon.ico", "/campus/favicon.ico"):
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def do_HEAD(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/campus":
            self.send_response(301)
            self.send_header("Location", "/campus/")
            self.end_headers()
            return
        if parsed.path in ("/favicon.ico", "/campus/favicon.ico"):
            self.send_response(204)
            self.end_headers()
            return
        super().do_HEAD()


class PageProbe:
    """Records every network / console / page event for a Playwright page."""

    def __init__(self, page: Any) -> None:
        self.page = page
        self.all_requests: list[dict[str, Any]] = []
        self.requests: list[dict[str, Any]] = []
        self.failed_requests: list[dict[str, Any]] = []
        self.bad_responses: list[dict[str, Any]] = []
        self.console_errors: list[str] = []
        self.console_warnings: list[str] = []
        self.page_errors: list[str] = []
        page.on("request", self._on_request)
        page.on("requestfailed", self._on_request_failed)
        page.on("response", self._on_response)
        page.on("console", self._on_console)
        page.on("pageerror", self._on_page_error)

    def _on_request(self, request: Any) -> None:
        scheme, host, path = url_parts(request.url)
        if scheme not in ("http", "https"):
            return
        entry = {
            "url": request.url,
            "host": host,
            "path": path,
            "method": request.method,
            "resourceType": request.resource_type,
        }
        self.all_requests.append(entry)
        self.requests.append(entry)

    def _on_request_failed(self, request: Any) -> None:
        self.failed_requests.append(
            {"url": request.url, "failure": request.failure}
        )

    def _on_response(self, response: Any) -> None:
        if response.status >= 400:
            self.bad_responses.append(
                {"url": response.url, "status": response.status}
            )

    def _on_console(self, msg: Any) -> None:
        if msg.type == "error":
            self.console_errors.append(msg.text)
        elif msg.type == "warning":
            self.console_warnings.append(msg.text)

    def _on_page_error(self, err: Any) -> None:
        self.page_errors.append(str(err))


def forbidden_request_issues(
    requests: list[dict[str, Any]], *, allow_interiors: bool = False
) -> list[str]:
    """Return policy violations for a request window.

    - External hosts, custom avatar requests and legacy campus.glb are always forbidden.
    - Interior requests are forbidden on cold start; pass allow_interiors=True for
      windows where interior GLBs are intentionally being loaded (A3 / normal-path
      cumulative requests), where the exact expected GLB is asserted separately.
    """
    issues: list[str] = []
    for req in requests:
        path = req["path"]
        host = req["host"]
        if host not in ("127.0.0.1",):
            issues.append(f"external request: {req['url']}")
        if not allow_interiors and FORBIDDEN_INTERIOR_RE.search(path):
            issues.append(f"interior requested: {path}")
        if FORBIDDEN_AVATAR_RE.search(path):
            issues.append(f"avatar requested: {path}")
        if FORBIDDEN_LEGACY_RE.search(path):
            issues.append(f"legacy campus.glb requested: {path}")
    return issues


def model_requests(requests: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for req in requests:
        path = req["path"]
        if "/models/" in path or path.lower().endswith(".glb"):
            out.append(path)
    return out


def capture_screenshot(
    page: Any,
    results: Results,
    filename: str,
    pos: list[float],
    target: list[float],
    frames: int = 7,
    free_mode: bool = True,
) -> dict[str, Any]:
    cam_ok = page.evaluate(
        "(args) => window.__campusDebug.setCameraBlender(args.pos, args.target, args.freeMode)",
        {"pos": pos, "target": target, "freeMode": free_mode},
    )
    wait_frames(page, frames)
    page.wait_for_timeout(120)
    path = SHOTS / filename
    page.screenshot(path=str(path), timeout=180000)
    size = path.stat().st_size if path.exists() else 0
    info = {
        "name": filename,
        "path": str(path),
        "relativePath": f"screenshots/{filename}",
        "bytes": size,
        "cameraSet": bool(cam_ok),
        "camera": {"pos": pos, "target": target, "freeMode": free_mode},
    }
    results.screenshots[filename] = info
    results.check(
        f"screenshot:{filename}",
        bool(cam_ok) and path.exists() and size > 5000,
        {"bytes": size, "cameraSet": bool(cam_ok)},
    )
    log(f"[SHOT] {path} ({size} bytes)")
    return info


def plain_screenshot(page: Any, results: Results, filename: str, frames: int = 5) -> dict[str, Any]:
    wait_frames(page, frames)
    page.wait_for_timeout(120)
    path = SHOTS / filename
    page.screenshot(path=str(path), timeout=180000)
    size = path.stat().st_size if path.exists() else 0
    info = {
        "name": filename,
        "path": str(path),
        "relativePath": f"screenshots/{filename}",
        "bytes": size,
    }
    results.screenshots[filename] = info
    results.check(f"screenshot:{filename}", path.exists() and size > 5000, {"bytes": size})
    log(f"[SHOT] {path} ({size} bytes)")
    return info


def stats_subset(stats: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "packageName",
        "collisionProxyCount",
        "groundProxyCount",
        "instanceCount",
        "avatarSource",
        "activeTextureCount",
        "triangles",
        "drawCalls",
        "activeMeshes",
        "grounded",
        "mode",
        "perspective",
        "flying",
        "mood",
        "quality",
        "zone",
    ]
    return {k: stats.get(k) for k in keys}


STAGE2_M1_SHOTS: list[tuple[str, list[float], list[float]]] = [
    # Round 2 W1-B: all four teaching wings lift to F(f)=.420+3.850f. B5 rail / sill
    # close-ups follow the +0.420 structure lift; the B5 1F walking eye stays 1.61 m
    # above the new 0.420 corridor datum (0.420 + 1.61 = 2.03; Contract §4.4).
    ("v2_s2m1_web_b5_rail.png", [44.6, -45.2, 6.42], [46.8, -38.8, 6.82]),
    ("v2_s2m1_web_b5_sill.png", [45.6, -21.0, 4.50], [46.8, -24.25, 5.41]),
    ("v2_s2m1_web_b5_portal.png", [1.0, -42.0, 6.2], [22.5, -31.8, 10.4]),
    ("v2_s2m1_web_b6_lobby.png", [1.0, -87.0, 6.3], [24.0, -66.0, 9.6]),
    ("v2_s2m1_web_b5_walk.png", [23.2, -35.5, 2.03], [41.0, -35.5, 2.03]),
]

STAGE2_M2_SHOTS: list[tuple[str, list[float], list[float]]] = [
    ("v2_s2m2_web_gate_sign.png", [17.0, -113.0, 4.3], [22.0, -88.2, 2.0]),
    ("v2_s2m2_web_guard_turnstiles.png", [-8.1, -99.0, 2.15], [-13.1, -87.8, 1.75]),
    ("v2_s2m2_web_pond_nozzle.png", [-1.45, -69.92, 0.46], [-2.62, -70.82, 0.085]),
    ("v2_s2m2_web_motto_curb.png", [2.6, -63.8, 1.9], [1.5, -52.95, 1.18]),
]

STAGE2_M2_DUSK_SHOT: tuple[str, list[float], list[float]] = (
    "v2_s2m2_web_pond_dusk.png",
    [2.6, -63.8, 1.9],
    [1.5, -52.95, 1.18],
)

CORRIDOR_WINGS: list[tuple[str, float]] = [
    ("b5", -35.5),
    ("b4", -10.5),
    ("b3", 14.5),
    ("b2", 39.5),
]

DOOR_CYCLES: list[dict[str, Any]] = [
    {
        "id": "classroom",
        "label": "B4 classroom",
        # Round 2 W1-B: classroom exterior door / return datum sits on the lifted 1F floor Z=0.420.
        "returnPos": [23.2, -10.5, 0.420],
        "door": [25.5, -10.5],
        "yawDeg": 90.0,
        "stopDist": 0.45,
    },
    {
        "id": "office",
        "label": "B6 office",
        "returnPos": [36.0, -51.6, 0.0],
        "door": [36.0, -54.0],
        "yawDeg": 180.0,
        "stopDist": 0.6,
    },
]


def read_player(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const d = window.__campusDebug;
          const s = d.getStats();
          return {
            playerBlender: s.playerBlender,
            grounded: s.grounded,
            mode: s.mode,
            flying: s.flying,
            perspective: s.perspective,
            yawDeg: s.yawDeg,
            active: d.getActiveInterior(),
            packageName: s.packageName,
            loadState: d.getInteriorLoadState(),
          };
        }"""
    )


def walk_sampler_start(page: Any) -> None:
    page.evaluate(
        """() => {
          window.__s2m1Walk = { active: true, samples: [] };
          const record = () => {
            const w = window.__s2m1Walk;
            if (!w) return;
            const d = window.__campusDebug;
            const s = d.getStats();
            const p = s.playerBlender || [0, 0, 0];
            w.samples.push({
              x: p[0], y: p[1], z: p[2],
              grounded: Boolean(s.grounded),
              mode: s.mode,
              flying: Boolean(s.flying),
            });
          };
          const tick = () => {
            const w = window.__s2m1Walk;
            if (!w) return;
            record();
            if (w.active) requestAnimationFrame(tick);
          };
          record();
          requestAnimationFrame(tick);
        }"""
    )


def walk_sampler_stop(page: Any) -> list[dict[str, Any]]:
    return page.evaluate(
        """() => {
          const w = window.__s2m1Walk;
          if (!w) return [];
          w.active = false;
          const samples = w.samples.slice();
          delete window.__s2m1Walk;
          return samples;
        }"""
    )


def walk_key_until(
    page: Any, key: str, predicate: Any, timeout_s: float = 40.0, poll_ms: int = 100
) -> tuple[bool, dict[str, Any]]:
    page.keyboard.down(key)
    reached = False
    last = read_player(page)
    t0 = time.time()
    try:
        while time.time() - t0 < timeout_s:
            page.wait_for_timeout(poll_ms)
            last = read_player(page)
            if predicate(last):
                reached = True
                break
    finally:
        try:
            page.keyboard.up(key)
        except PlaywrightError:
            pass
    return reached, last


def walk_key_toward_door(
    page: Any, key: str, door: list[float], stop_dist: float, timeout_s: float = 20.0, poll_ms: int = 100
) -> dict[str, Any]:
    page.keyboard.down(key)
    reached = False
    stopped_by_wall = False
    last = read_player(page)
    best_dist = float("inf")
    last_progress = time.time()
    t0 = time.time()
    try:
        while time.time() - t0 < timeout_s:
            page.wait_for_timeout(poll_ms)
            last = read_player(page)
            p = last.get("playerBlender") or [0.0, 0.0, 0.0]
            dist = math.hypot(p[0] - door[0], p[1] - door[1])
            if dist < best_dist - 0.02:
                best_dist = dist
                last_progress = time.time()
            if dist <= stop_dist:
                reached = True
                break
            # SwiftShader can take >1s per frame in close-up scenes; allow several
            # frames without forward progress before treating the walk as wall-blocked.
            if time.time() - last_progress > 6.0:
                stopped_by_wall = True
                break
    finally:
        try:
            page.keyboard.up(key)
        except PlaywrightError:
            pass
    p = last.get("playerBlender") or [0.0, 0.0, 0.0]
    return {
        "reached": reached,
        "stoppedByWall": stopped_by_wall,
        "finalDist": round(math.hypot(p[0] - door[0], p[1] - door[1]), 4),
        "last": last,
    }


def press_key_and_wait_interior(page: Any, key: str, interior_id: str, timeout_ms: int = 120000) -> bool:
    page.keyboard.press(key)
    try:
        page.wait_for_function(
            "(id) => window.__campusDebug.getActiveInterior() === id",
            arg=interior_id,
            timeout=timeout_ms,
        )
        return True
    except PlaywrightError:
        return False


def press_key_and_wait_exterior(page: Any, key: str, timeout_ms: int = 60000) -> bool:
    page.keyboard.press(key)
    try:
        page.wait_for_function(
            "() => window.__campusDebug.getActiveInterior() === null"
            " && window.__campusDebug.getStats().packageName === 'campus_exterior.glb'",
            timeout=timeout_ms,
        )
        return True
    except PlaywrightError:
        return False


def open_game(browser: Any, url: str) -> tuple[Any, Any, PageProbe]:
    context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
    page = context.new_page()
    probe = PageProbe(page)
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_function(
        "() => Boolean(window.__campusDebug && window.__campusDebug.isLoaded())",
        timeout=LOAD_TIMEOUT_MS,
    )
    page.evaluate("() => window.__campusDebug.dismissIntro()")
    wait_frames(page, 8)
    return context, page, probe


def run_cold_start_and_subpath(browser: Any, base_url: str, results: Results, report: dict[str, Any]) -> tuple[Any, Any, PageProbe]:
    # ---------- A2 cold start at / ----------
    log("\n=== A2 Cold Start (/) ===")
    ctx, page, probe = open_game(browser, base_url + "/")
    # Give post-load idle frames a chance to reveal any accidental eager requests.
    wait_frames(page, 6)
    state = get_state(page)
    stats = state["stats"]
    cold_requests = list(probe.all_requests)
    cold_paths = [r["path"] for r in cold_requests]
    cold_models = model_requests(cold_requests)
    cold_issues = forbidden_request_issues(cold_requests)

    results.check("a2_root:isLoaded", state["loaded"] is True)
    results.check(
        "a2_root:exterior_glb_requested",
        any(EXTERIOR_MODEL_RE.search(r["path"]) for r in cold_requests),
        {"modelRequests": cold_models},
    )
    results.check("a2_root:no_forbidden_or_external_requests", len(cold_issues) == 0, cold_issues)
    results.check(
        "a2_root:no_interior_avatar_legacy_requests",
        not any(
            FORBIDDEN_INTERIOR_RE.search(p) or FORBIDDEN_AVATAR_RE.search(p) or FORBIDDEN_LEGACY_RE.search(p)
            for p in cold_paths
        ),
        {"paths": cold_paths},
    )
    results.check("a2_root:console_errors_empty", probe.console_errors == [], probe.console_errors)
    results.check("a2_root:page_errors_empty", probe.page_errors == [], probe.page_errors)
    results.check("a2_root:failed_requests_empty", probe.failed_requests == [], probe.failed_requests)
    results.check("a2_root:bad_http_responses_empty", probe.bad_responses == [], probe.bad_responses)
    results.check(
        "a2_root:packageName_exterior",
        stats.get("packageName") == "campus_exterior.glb",
        stats.get("packageName"),
    )
    required_stats_keys = [
        "packageName",
        "collisionProxyCount",
        "groundProxyCount",
        "instanceCount",
        "avatarSource",
        "activeTextureCount",
        "triangles",
        "drawCalls",
    ]
    missing_keys = [k for k in required_stats_keys if k not in stats]
    results.check("a2_root:stats_keys_present", len(missing_keys) == 0, {"missing": missing_keys})

    log("Stats (cold start):")
    log(json.dumps(stats_subset(stats), ensure_ascii=False, indent=2))
    log("Cold-start model requests: " + json.dumps(cold_models, ensure_ascii=False))
    log(f"Cold-start total HTTP requests: {len(cold_requests)}")
    report["a2_cold_start"] = {
        "url": base_url + "/",
        "requestPaths": cold_paths,
        "modelRequests": cold_models,
        "forbiddenIssues": cold_issues,
        "stats": stats,
        "statsSubset": stats_subset(stats),
        "consoleErrors": list(probe.console_errors),
        "pageErrors": list(probe.page_errors),
        "failedRequests": list(probe.failed_requests),
        "badResponses": list(probe.bad_responses),
        "debugErrorCount": state["errorCount"],
    }

    # ---------- A2 subpath /campus/ (clean second page, dedicated browser process) ----------
    # The live "/" page keeps a SwiftShader WebGL render loop saturated; a second page inside the
    # same browser process stalls before engine init and never reaches DOMContentLoaded. Use a
    # separate clean Chromium process (same version and args) so both pages load deterministically.
    log("\n=== A2 Subpath (/campus/) ===")
    sub_browser = browser.browser_type.launch(headless=True, args=BROWSER_ARGS)
    sub_ctx = sub_browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
    sub_page = sub_ctx.new_page()
    sub_probe = PageProbe(sub_page)
    try:
        sub_page.goto(base_url + "/campus/", wait_until="domcontentloaded", timeout=150000)
        sub_page.wait_for_function(
            "() => Boolean(window.__campusDebug && window.__campusDebug.isLoaded())",
            timeout=LOAD_TIMEOUT_MS,
        )
        sub_page.evaluate("() => window.__campusDebug.dismissIntro()")
        wait_frames(sub_page, 8)
        sub_state = get_state(sub_page)
        sub_stats = sub_state["stats"]
        sub_requests = list(sub_probe.all_requests)
        sub_paths = [r["path"] for r in sub_requests]
        sub_models = model_requests(sub_requests)
        sub_issues = forbidden_request_issues(sub_requests)
        wrong_prefix = [
            p for p in sub_paths
            if not p.startswith("/campus/") and p not in ("/favicon.ico", "/campus/favicon.ico")
        ]
        results.check("a2_campus:isLoaded", sub_state["loaded"] is True)
        results.check("a2_campus:console_errors_empty", sub_probe.console_errors == [], sub_probe.console_errors)
        results.check("a2_campus:page_errors_empty", sub_probe.page_errors == [], sub_probe.page_errors)
        results.check("a2_campus:failed_requests_empty", sub_probe.failed_requests == [], sub_probe.failed_requests)
        results.check("a2_campus:bad_http_responses_empty", sub_probe.bad_responses == [], sub_probe.bad_responses)
        results.check("a2_campus:no_forbidden_or_external_requests", len(sub_issues) == 0, sub_issues)
        results.check("a2_campus:all_requests_under_campus_prefix", len(wrong_prefix) == 0, wrong_prefix)
        results.check(
            "a2_campus:exterior_requested_under_campus",
            any(p.startswith("/campus/") and EXTERIOR_MODEL_RE.search(p) for p in sub_paths),
            {"modelRequests": sub_models},
        )
        results.check(
            "a2_campus:packageName_exterior",
            sub_stats.get("packageName") == "campus_exterior.glb",
            sub_stats.get("packageName"),
        )
        results.check(
            "a2_campus:no_debug_errors",
            sub_state["errorCount"] == 0,
            {"errorCount": sub_state["errorCount"], "errors": sub_state["errors"]},
        )
        report["a2_subpath"] = {
            "url": base_url + "/campus/",
            "requestPaths": sub_paths,
            "modelRequests": sub_models,
            "forbiddenIssues": sub_issues,
            "wrongPrefixRequests": wrong_prefix,
            "statsSubset": stats_subset(sub_stats),
            "consoleErrors": list(sub_probe.console_errors),
            "pageErrors": list(sub_probe.page_errors),
            "failedRequests": list(sub_probe.failed_requests),
            "badResponses": list(sub_probe.bad_responses),
            "debugErrorCount": sub_state["errorCount"],
        }
    finally:
        sub_ctx.close()
        sub_browser.close()
    return ctx, page, probe


def run_interiors(page: Any, probe: PageProbe, results: Results, report: dict[str, Any]) -> None:
    log("\n=== A3 All 7 Lazy Interiors ===")
    interiors_report: dict[str, Any] = {}
    # Clear-only request window (all_requests stays cumulative).
    for interior_id in INTERIOR_IDS:
        probe.requests.clear()
        model_path = f"/models/interiors/{interior_id}.glb"
        log(f"-- entering {interior_id} --")
        t0 = time.time()
        try:
            returned = page.evaluate("(id) => window.__campusDebug.enterInteriorAsync(id)", interior_id)
        except PlaywrightError as exc:
            returned = f"EXCEPTION: {exc}"
        elapsed = round(time.time() - t0, 2)
        wait_frames(page, 5)
        state = get_state(page)
        stats = state["stats"]
        load_state = state["loadState"]
        window_requests = list(probe.requests)
        window_paths = [r["path"] for r in window_requests]
        model_reqs = model_requests(window_requests)
        window_issues = forbidden_request_issues(window_requests, allow_interiors=True)

        results.check(f"a3_{interior_id}:enterInteriorAsync_true", returned is True, returned)
        results.check(
            f"a3_{interior_id}:only_expected_glb_requested",
            model_reqs == [model_path],
            {"modelRequests": model_reqs, "allRequests": window_paths},
        )
        results.check(f"a3_{interior_id}:no_forbidden_or_external_requests", len(window_issues) == 0, window_issues)
        results.check(
            f"a3_{interior_id}:active_interior",
            state["active"] == interior_id,
            {"active": state["active"], "loadState": load_state},
        )
        results.check(
            f"a3_{interior_id}:packageName",
            stats.get("packageName") == f"interiors/{interior_id}.glb",
            stats.get("packageName"),
        )
        results.check(f"a3_{interior_id}:grounded_true", stats.get("grounded") is True, stats.get("grounded"))
        results.check(
            f"a3_{interior_id}:load_state_clean",
            load_state.get("pending") is None and load_state.get("error") is None,
            load_state,
        )

        interior_info: dict[str, Any] = {
            "returned": returned,
            "elapsedSec": elapsed,
            "requestPaths": window_paths,
            "modelRequests": model_reqs,
            "active": state["active"],
            "packageName": stats.get("packageName"),
            "grounded": stats.get("grounded"),
            "statsSubset": stats_subset(stats),
            "loadState": load_state,
            "screenshots": {},
        }
        log(
            f"   active={state['active']} package={stats.get('packageName')} "
            f"grounded={stats.get('grounded')} collisions={stats.get('collisionProxyCount')} "
            f"groundProxies={stats.get('groundProxyCount')} textures={stats.get('activeTextureCount')} "
            f"tris={stats.get('triangles')} elapsed={elapsed}s"
        )

        # Screenshots while the room is active.
        if interior_id == "auditorium":
            interior_info["screenshots"]["v2_int_auditorium.png"] = capture_screenshot(
                page, results, "v2_int_auditorium.png", [310, 248, 4.66], [310, 269, 2.5], frames=5
            )
            interior_info["screenshots"]["v2_int_auditorium_piano.png"] = capture_screenshot(
                page,
                results,
                "v2_int_auditorium_piano.png",
                [305.8, 267.6, 2.26],
                [304.8, 267.92, 1.56],
                frames=7,
            )
        elif interior_id == "classroom":
            interior_info["screenshots"]["v2_int_classroom_desks.png"] = capture_screenshot(
                page,
                results,
                "v2_int_classroom_desks.png",
                [560, 255.25, 1.65],
                [560, 265.34, 1.85],
                frames=7,
            )
        elif interior_id == "office":
            interior_info["screenshots"]["v2_int_office_furniture.png"] = capture_screenshot(
                page,
                results,
                "v2_int_office_furniture.png",
                [600, 256.45, 1.48],
                [600, 264.412, 1.5],
                frames=7,
            )
        elif interior_id == "art_studio":
            interior_info["screenshots"]["v2_int_art_studio_stools.png"] = capture_screenshot(
                page,
                results,
                "v2_int_art_studio_stools.png",
                [520, 255.6, 1.65],
                [520, 264, 1.35],
                frames=7,
            )

        # Exit back to exterior.
        exit_ok = page.evaluate("() => window.__campusDebug.exitInterior()")
        wait_frames(page, 5)
        after = get_state(page)
        after_stats = after["stats"]
        after_load = after["loadState"]
        results.check(f"a3_{interior_id}:exitInterior_true", exit_ok is True, exit_ok)
        results.check(
            f"a3_{interior_id}:active_null_after_exit",
            after["active"] is None,
            {"active": after["active"], "loadState": after_load},
        )
        results.check(
            f"a3_{interior_id}:packageName_exterior_after_exit",
            after_stats.get("packageName") == "campus_exterior.glb",
            after_stats.get("packageName"),
        )
        results.check(
            f"a3_{interior_id}:load_state_clean_after_exit",
            after_load.get("pending") is None and after_load.get("error") is None,
            after_load,
        )
        interior_info["exit"] = {
            "exitOk": exit_ok,
            "active": after["active"],
            "packageName": after_stats.get("packageName"),
            "loadState": after_load,
        }
        interiors_report[interior_id] = interior_info

    report["a3_interiors"] = interiors_report

    # ---------- A3 leak check: 3 consecutive classroom enter/exit cycles ----------
    log("\n=== A3 Leak Check (classroom x3 cycles) ===")
    probe.requests.clear()
    wait_frames(page, 3)
    baseline_state = get_state(page)
    baseline_stats = baseline_state["stats"]
    baseline_counters = {
        "collisionProxyCount": baseline_stats.get("collisionProxyCount"),
        "groundProxyCount": baseline_stats.get("groundProxyCount"),
        "activeTextureCount": baseline_stats.get("activeTextureCount"),
        "activeMeshes": baseline_stats.get("activeMeshes"),
    }
    log("Exterior baseline: " + json.dumps(baseline_counters, ensure_ascii=False))

    cycles: list[dict[str, Any]] = []
    for cycle_index in range(1, 4):
        enter_ok = page.evaluate("() => window.__campusDebug.enterInteriorAsync('classroom')")
        wait_frames(page, 4)
        during_state = get_state(page)
        during_stats = during_state["stats"]
        during = {
            "active": during_state["active"],
            "packageName": during_stats.get("packageName"),
            "grounded": during_stats.get("grounded"),
            "collisionProxyCount": during_stats.get("collisionProxyCount"),
            "groundProxyCount": during_stats.get("groundProxyCount"),
            "activeTextureCount": during_stats.get("activeTextureCount"),
            "activeMeshes": during_stats.get("activeMeshes"),
            "triangles": during_stats.get("triangles"),
        }
        exit_ok = page.evaluate("() => window.__campusDebug.exitInterior()")
        wait_frames(page, 4)
        after_state = get_state(page)
        after_stats = after_state["stats"]
        after = {
            "active": after_state["active"],
            "packageName": after_stats.get("packageName"),
            "collisionProxyCount": after_stats.get("collisionProxyCount"),
            "groundProxyCount": after_stats.get("groundProxyCount"),
            "activeTextureCount": after_stats.get("activeTextureCount"),
            "activeMeshes": after_stats.get("activeMeshes"),
            "triangles": after_stats.get("triangles"),
        }
        cycle_info = {
            "cycle": cycle_index,
            "enterOk": enter_ok,
            "exitOk": exit_ok,
            "during": during,
            "afterExit": after,
        }
        cycles.append(cycle_info)
        log(f"cycle {cycle_index} during: {json.dumps(during, ensure_ascii=False)}")
        log(f"cycle {cycle_index} exit:   {json.dumps(after, ensure_ascii=False)}")

        results.check(f"a3_leak_c{cycle_index}:enter_true", enter_ok is True, enter_ok)
        results.check(
            f"a3_leak_c{cycle_index}:active_state",
            during["active"] == "classroom"
            and during["packageName"] == "interiors/classroom.glb"
            and during["grounded"] is True,
            during,
        )
        results.check(
            f"a3_leak_c{cycle_index}:exit_state",
            exit_ok is True
            and after["active"] is None
            and after["packageName"] == "campus_exterior.glb",
            after,
        )
        results.check(
            f"a3_leak_c{cycle_index}:matches_first_cycle_counters",
            cycle_index == 1
            or (
                during["collisionProxyCount"] == cycles[0]["during"]["collisionProxyCount"]
                and during["groundProxyCount"] == cycles[0]["during"]["groundProxyCount"]
                and during["activeTextureCount"] == cycles[0]["during"]["activeTextureCount"]
            ),
            {
                "cycle": during,
                "first": cycles[0]["during"],
            },
        )
        results.check(
            f"a3_leak_c{cycle_index}:after_exit_matches_exterior_baseline",
            after["collisionProxyCount"] == baseline_counters["collisionProxyCount"]
            and after["groundProxyCount"] == baseline_counters["groundProxyCount"]
            and after["activeTextureCount"] == baseline_counters["activeTextureCount"],
            {"afterExit": after, "baseline": baseline_counters},
        )

    report["a3_leak_cycles"] = {
        "baseline": baseline_counters,
        "cycles": cycles,
        "leakFree": all(
            c["during"]["collisionProxyCount"] == cycles[0]["during"]["collisionProxyCount"]
            and c["during"]["groundProxyCount"] == cycles[0]["during"]["groundProxyCount"]
            and c["during"]["activeTextureCount"] == cycles[0]["during"]["activeTextureCount"]
            and c["afterExit"]["collisionProxyCount"] == baseline_counters["collisionProxyCount"]
            and c["afterExit"]["groundProxyCount"] == baseline_counters["groundProxyCount"]
            and c["afterExit"]["activeTextureCount"] == baseline_counters["activeTextureCount"]
            for c in cycles
        ),
    }


def run_stage2_module1(page: Any, results: Results, report: dict[str, Any]) -> None:
    """Stage 2 Module 1: teaching-building facade close-ups, 4-wing 1F corridor
    collision / walk-through checks and B4 classroom / B6 office door entry cycles."""
    log("\n=== Stage 2 Module 1: WebGL Close-Up Screenshots ===")
    page.evaluate(
        "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
        " d.setFlying(false); d.setPerspective('first'); d.setViewpoint('spawn'); }"
    )
    wait_frames(page, 5)
    module1_report: dict[str, Any] = {}

    web_shots: dict[str, Any] = {}
    for filename, pos, target in STAGE2_M1_SHOTS:
        web_shots[filename] = capture_screenshot(page, results, filename, pos, target, frames=8)
    module1_report["webShots"] = web_shots

    # Reset camera and leave flying/free mode cleanly before collision and walking checks.
    reset_result = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setFlying(false);
          d.setPerspective('first');
          const viewpointOk = d.setViewpoint('spawn');
          return {
            viewpointOk,
            flying: d.isFlying(),
            perspective: d.getPerspective(),
            active: d.getActiveInterior(),
          };
        }"""
    )
    wait_frames(page, 5)
    after_reset = get_state(page)
    results.check(
        "s2m1:shots_camera_reset_to_fps_spawn",
        reset_result.get("viewpointOk") is True
        and reset_result.get("flying") is False
        and reset_result.get("perspective") == "first"
        and reset_result.get("active") is None
        and after_reset["stats"].get("mode") == "fps"
        and after_reset["flying"] is False
        and after_reset["stats"].get("packageName") == "campus_exterior.glb",
        {"reset": reset_result, "after": stats_subset(after_reset["stats"])},
    )

    # ---------- 4-wing 1F corridor collision checks ----------
    log("\n=== Stage 2 Module 1: 4-Wing 1F Corridor Collisions ===")
    corridor_report: dict[str, Any] = {}
    step_js = "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)"
    CORRIDOR_Z = 0.42  # Round 2 W1-B: teaching wings 1F corridor datum F(0) = 0.420

    def clear_step_ok(step: Any) -> bool:
        return (
            isinstance(step, dict)
            and step.get("blocked") is False
            and abs(float(step.get("actualDistance", -9)) - float(step.get("requestedDistance", 0))) <= 0.02
        )

    for wing, y in CORRIDOR_WINGS:
        prefix = f"s2m1_corridor_{wing}"
        # Round 2 W1-B shared teaching-wing plan: open 1F corridor X 23.2 <-> 69.5 at Z=0.420.
        east_fwd = page.evaluate(step_js, {"from": [23.2, y, CORRIDOR_Z], "to": [69.5, y, CORRIDOR_Z]})
        west_rev = page.evaluate(step_js, {"from": [69.5, y, CORRIDOR_Z], "to": [23.2, y, CORRIDOR_Z]})
        # The old 43.0 -> 47.5 corridor "east_seal" wall was removed; it is clear now.
        mid_clear = page.evaluate(step_js, {"from": [43.0, y, CORRIDOR_Z], "to": [47.5, y, CORRIDOR_Z]})
        # X=32.0 (X 30.60..34.60) is now the open west stairwell mouth (no north back wall).
        north_stair_mouth = page.evaluate(step_js, {"from": [32.0, y, CORRIDOR_Z], "to": [32.0, y + 2.0, CORRIDOR_Z]})
        # X=38.0 remains a solid north classroom-window sill wall (v=4.09..4.39).
        north_window_wall = page.evaluate(step_js, {"from": [38.0, y, CORRIDOR_Z], "to": [38.0, y + 3.0, CORRIDOR_Z]})
        # South brick pier moved to column axis X=30.40 (foot 0.94 m at v=-0.95).
        south_pier = page.evaluate(step_js, {"from": [30.40, y, CORRIDOR_Z], "to": [30.40, y - 3.2, CORRIDOR_Z]})
        # East toilet solid wall / closed blue door at X=69.10, wall face v=4.09 (Y = y + 1.84).
        east_toilet_wall = page.evaluate(step_js, {"from": [69.10, y, CORRIDOR_Z], "to": [69.10, y + 3.0, CORRIDOR_Z]})

        results.check(f"{prefix}:eastbound_corridor_clear", clear_step_ok(east_fwd), east_fwd)
        results.check(f"{prefix}:westbound_corridor_clear", clear_step_ok(west_rev), west_rev)
        results.check(f"{prefix}:mid_corridor_43_47_5_clear", clear_step_ok(mid_clear), mid_clear)
        results.check(f"{prefix}:north_stair_mouth_x32_open", clear_step_ok(north_stair_mouth), north_stair_mouth)
        results.check(
            f"{prefix}:north_window_sill_wall_x38_blocks",
            isinstance(north_window_wall, dict) and north_window_wall.get("blocked") is True,
            north_window_wall,
        )
        results.check(
            f"{prefix}:south_brick_pier_x304_blocks",
            isinstance(south_pier, dict) and south_pier.get("blocked") is True,
            south_pier,
        )
        results.check(
            f"{prefix}:east_toilet_solid_wall_blocks",
            isinstance(east_toilet_wall, dict) and east_toilet_wall.get("blocked") is True,
            east_toilet_wall,
        )
        wing_info: dict[str, Any] = {
            "y": y,
            "z": CORRIDOR_Z,
            "eastbound": east_fwd,
            "westbound": west_rev,
            "midCorridorClear": mid_clear,
            "northStairMouth": north_stair_mouth,
            "northWindowWall": north_window_wall,
            "southBrickPier": south_pier,
            "eastToiletWall": east_toilet_wall,
        }
        log(
            f"   {wing} y={y}: fwd blocked={east_fwd.get('blocked') if isinstance(east_fwd, dict) else east_fwd}"
            f" rev blocked={west_rev.get('blocked') if isinstance(west_rev, dict) else west_rev}"
            f" midClear={mid_clear.get('blocked') if isinstance(mid_clear, dict) else mid_clear}"
            f" northMouth={north_stair_mouth.get('blocked') if isinstance(north_stair_mouth, dict) else north_stair_mouth}"
            f" northWinWall={north_window_wall.get('blocked') if isinstance(north_window_wall, dict) else north_window_wall}"
            f" southPier={south_pier.get('blocked') if isinstance(south_pier, dict) else south_pier}"
            f" eastToilet={east_toilet_wall.get('blocked') if isinstance(east_toilet_wall, dict) else east_toilet_wall}"
        )

        if wing == "b5":
            # Half-meter scan from 23.2 all the way to 69.2 (both directions).
            xs = [round(23.2 + 0.5 * i, 3) for i in range(0, 93)]
            step_failures: list[dict[str, Any]] = []
            step_count = 0
            for i in range(len(xs) - 1):
                a, b = xs[i], xs[i + 1]
                for direction, start_x, end_x in (("east", a, b), ("west", b, a)):
                    step = page.evaluate(
                        step_js,
                        {"from": [start_x, y, CORRIDOR_Z], "to": [end_x, y, CORRIDOR_Z]},
                    )
                    step_count += 1
                    if not clear_step_ok(step):
                        step_failures.append(
                            {"direction": direction, "fromX": start_x, "toX": end_x, "result": step}
                        )
            results.check(
                "s2m1_corridor_b5:half_meter_steps_clear",
                step_count == (len(xs) - 1) * 2 and len(step_failures) == 0,
                {"stepCount": step_count, "lastX": xs[-1], "failures": step_failures[:10]},
            )
            wing_info["halfMeterSteps"] = {"stepCount": step_count, "lastX": xs[-1], "failures": step_failures}
        corridor_report[wing] = wing_info
    module1_report["corridorCollisions"] = corridor_report

    # ---------- B5 1F corridor real walk-through (west outside -> east) ----------
    log("\n=== Stage 2 Module 1: B5 1F Corridor Walk-Through ===")
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setFlying(false);
          d.setPerspective('first');
          d.teleportPlayerBlender([21.2, -35.5, 0.42], 90);
        }"""
    )
    wait_frames(page, 6)
    walk_start = read_player(page)
    walk_sampler_start(page)
    walk_reached, walk_last = walk_key_until(
        page,
        "KeyW",
        lambda st: float((st.get("playerBlender") or [0.0])[0]) >= 69.0,
        timeout_s=90.0,
        poll_ms=100,
    )
    walk_samples_raw = walk_sampler_stop(page)
    walk_samples = [s for s in walk_samples_raw if isinstance(s.get("x"), (int, float))]

    start_pb = walk_start.get("playerBlender") or [0.0, 0.0, 0.0]
    results.check(
        "s2m1_walk_b5:start_on_west_ground",
        walk_start.get("grounded") is True
        and walk_start.get("mode") == "fps"
        and walk_start.get("flying") is False
        and abs(float(start_pb[0]) - 21.2) <= 0.12
        and abs(float(start_pb[1]) + 35.5) <= 0.12
        and abs(float(start_pb[2]) - 0.42) <= 0.03,
        walk_start,
    )
    last_pb = walk_last.get("playerBlender") or [0.0, 0.0, 0.0]
    results.check(
        "s2m1_walk_b5:reaches_east_corridor",
        walk_reached is True
        and float(last_pb[0]) >= 69.0
        and abs(float(last_pb[1]) + 35.5) <= 0.12,
        {"reached": walk_reached, "last": walk_last, "samples": len(walk_samples)},
    )
    corridor_samples = [s for s in walk_samples if 21.25 <= float(s["x"]) <= 68.9]
    results.check(
        "s2m1_walk_b5:corridor_grounded_and_flat",
        len(corridor_samples) >= 3
        and all(s.get("grounded") is True for s in corridor_samples)
        and all(0.40 <= float(s["z"]) <= 0.44 for s in corridor_samples),
        {
            "sampleCount": len(corridor_samples),
            "minZ": min((float(s["z"]) for s in corridor_samples), default=None),
            "maxZ": max((float(s["z"]) for s in corridor_samples), default=None),
            "ungrounded": [s for s in corridor_samples if s.get("grounded") is not True][:10],
        },
    )
    results.check(
        "s2m1_walk_b5:never_airborne_during_walk",
        len(walk_samples) >= 5 and all(s.get("grounded") is True for s in walk_samples),
        {
            "sampleCount": len(walk_samples),
            "ungroundedSamples": [s for s in walk_samples if s.get("grounded") is not True][:10],
        },
    )
    moving_interior = [s for s in walk_samples if 21.25 <= float(s["x"]) <= 68.9]
    max_dz = 0.0
    max_backward_dx = 0.0
    stall_run = 0
    max_stall_run = 0
    max_forward_dx = 0.0
    for a, b in zip(walk_samples, walk_samples[1:]):
        max_dz = max(max_dz, abs(float(b["z"]) - float(a["z"])))
    for a, b in zip(moving_interior, moving_interior[1:]):
        dx = float(b["x"]) - float(a["x"])
        max_forward_dx = max(max_forward_dx, dx)
        max_backward_dx = min(max_backward_dx, dx)
        if dx < 0.005:
            stall_run += 1
            max_stall_run = max(max_stall_run, stall_run)
        else:
            stall_run = 0
    results.check(
        "s2m1_walk_b5:smooth_no_snag",
        len(moving_interior) >= 4
        and max_dz <= 0.16
        and max_backward_dx >= -0.02
        and max_stall_run <= 2,
        {
            "movingSamples": len(moving_interior),
            "maxStepDz": round(max_dz, 4),
            "maxForwardDx": round(max_forward_dx, 4),
            "maxBackwardDx": round(max_backward_dx, 4),
            "maxStallRun": max_stall_run,
        },
    )
    module1_report["b5Walk"] = {
        "start": walk_start,
        "reached": walk_reached,
        "last": walk_last,
        "sampleCount": len(walk_samples),
        "corridorSamples": corridor_samples,
        "maxStepDz": round(max_dz, 4),
        "maxBackwardDx": round(max_backward_dx, 4),
        "maxStallRun": max_stall_run,
        "samples": walk_samples,
    }
    log(
        f"   walk samples={len(walk_samples)} corridor={len(corridor_samples)} "
        f"final={walk_last.get('playerBlender')} grounded={walk_last.get('grounded')} "
        f"maxDz={max_dz:.4f} maxBackDx={max_backward_dx:.4f} stallRun={max_stall_run}"
    )

    # ---------- B4 classroom / B6 office exterior door cycles ----------
    log("\n=== Stage 2 Module 1: B4 classroom / B6 office Door Entry Cycles ===")
    door_report: dict[str, Any] = {}
    for spec in DOOR_CYCLES:
        interior_id = spec["id"]
        label = spec["label"]
        door = spec["door"]
        return_pos = spec["returnPos"]
        prefix = f"s2m1_door_{interior_id}"
        cycle: dict[str, Any] = {}

        page.evaluate(
            """(arg) => {
              const d = window.__campusDebug;
              if (d.getActiveInterior()) d.exitInterior();
              d.setFlying(false);
              d.setPerspective('first');
              d.setViewpoint('spawn');
              d.teleportPlayerBlender(arg.pos, arg.yawDeg);
            }""",
            {"pos": return_pos, "yawDeg": spec["yawDeg"]},
        )
        wait_frames(page, 6)
        cycle["returnStart"] = read_player(page)

        walk_info = walk_key_toward_door(
            page, "KeyW", door, float(spec["stopDist"]), timeout_s=15.0
        )
        wait_frames(page, 2)
        after_walk = read_player(page)
        cycle["approachWalk"] = {**walk_info, "afterWalk": after_walk}
        approach_dist = float(walk_info.get("finalDist", 99))
        results.check(
            f"{prefix}:walk_into_door_trigger_zone",
            (walk_info.get("reached") is True or walk_info.get("stoppedByWall") is True)
            and approach_dist <= 0.85
            and after_walk.get("grounded") is True
            and after_walk.get("active") is None,
            {"walk": walk_info, "afterWalk": after_walk},
        )

        e_enter_ok = press_key_and_wait_interior(page, "KeyE", interior_id, timeout_ms=120000)
        wait_frames(page, 5)
        inside = read_player(page)
        cycle["enterByKeyE"] = {"ok": e_enter_ok, "state": inside}
        results.check(
            f"{prefix}:keyE_enters_interior",
            e_enter_ok is True
            and inside.get("active") == interior_id
            and inside.get("packageName") == f"interiors/{interior_id}.glb"
            and inside.get("grounded") is True
            and isinstance(inside.get("loadState"), dict)
            and inside["loadState"].get("pending") is None
            and inside["loadState"].get("error") is None,
            inside,
        )
        results.check(
            f"{prefix}:interior_grounded_landing",
            inside.get("grounded") is True and inside.get("mode") == "fps",
            inside,
        )
        if not e_enter_ok:
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior(); }"
            )
            cycle["aborted"] = True
            door_report[interior_id] = cycle
            log(f"   {label} door: approachDist={approach_dist} enter={e_enter_ok} (aborted)")
            continue

        e_exit_ok = press_key_and_wait_exterior(page, "KeyE", timeout_ms=60000)
        wait_frames(page, 5)
        outside = read_player(page)
        out_pb = outside.get("playerBlender") or [0.0, 0.0, 0.0]
        at_return = (
            abs(float(out_pb[0]) - float(return_pos[0])) <= 0.25
            and abs(float(out_pb[1]) - float(return_pos[1])) <= 0.25
            and abs(float(out_pb[2]) - float(return_pos[2])) <= 0.06
        )
        cycle["exitByKeyE"] = {"ok": e_exit_ok, "state": outside, "atReturnPos": at_return}
        results.check(
            f"{prefix}:keyE_exits_to_exterior_return",
            e_exit_ok is True
            and outside.get("active") is None
            and outside.get("packageName") == "campus_exterior.glb"
            and outside.get("grounded") is True
            and at_return,
            {"exitOk": e_exit_ok, "state": outside, "returnPos": return_pos},
        )

        rewalk_info = walk_key_toward_door(
            page, "KeyW", door, float(spec["stopDist"]), timeout_s=15.0
        )
        wait_frames(page, 2)
        after_rewalk = read_player(page)
        cycle["approachWalkAgain"] = {**rewalk_info, "afterWalk": after_rewalk}
        rewalk_dist = float(rewalk_info.get("finalDist", 99))
        results.check(
            f"{prefix}:rewalk_after_exit_reaches_trigger",
            (rewalk_info.get("reached") is True or rewalk_info.get("stoppedByWall") is True)
            and rewalk_dist <= 0.85
            and after_rewalk.get("grounded") is True,
            {"walk": rewalk_info, "afterWalk": after_rewalk},
        )

        e_enter2_ok = press_key_and_wait_interior(page, "KeyE", interior_id, timeout_ms=120000)
        wait_frames(page, 4)
        inside2 = read_player(page)
        cycle["enterAgainByKeyE"] = {"ok": e_enter2_ok, "state": inside2}
        results.check(
            f"{prefix}:rewalk_keyE_reenters",
            e_enter2_ok is True
            and inside2.get("active") == interior_id
            and inside2.get("packageName") == f"interiors/{interior_id}.glb"
            and inside2.get("grounded") is True,
            inside2,
        )
        e_exit2_ok = press_key_and_wait_exterior(page, "KeyE", timeout_ms=60000)
        wait_frames(page, 4)
        outside2 = read_player(page)
        cycle["exitAgainByKeyE"] = {"ok": e_exit2_ok, "state": outside2}
        results.check(
            f"{prefix}:second_exit_clean",
            e_exit2_ok is True
            and outside2.get("active") is None
            and outside2.get("packageName") == "campus_exterior.glb"
            and outside2.get("grounded") is True,
            outside2,
        )
        door_report[interior_id] = cycle
        log(
            f"   {label} door: approachDist={approach_dist} enter={e_enter_ok} exit={e_exit_ok} "
            f"rewalkDist={rewalk_dist} reenter={e_enter2_ok} secondExit={e_exit2_ok}"
        )
    module1_report["doorCycles"] = door_report
    report["s2m1_module1"] = module1_report


def teleport_ground_player(page: Any, pos: list[float], yaw_deg: float = 0.0) -> dict[str, Any]:
    page.evaluate(
        """(arg) => {
          const d = window.__campusDebug;
          if (d.getActiveInterior()) d.exitInterior();
          d.setFlying(false);
          d.setPerspective('first');
          return d.teleportPlayerBlender(arg.pos, arg.yawDeg);
        }""",
        {"pos": pos, "yawDeg": yaw_deg},
    )
    wait_frames(page, 5)
    return read_player(page)


def pb_xyz(state: dict[str, Any]) -> tuple[float, float, float]:
    pb = state.get("playerBlender") or [0.0, 0.0, 0.0]
    return float(pb[0]), float(pb[1]), float(pb[2])


def run_sampled_walk(
    page: Any, key: str, predicate: Any, timeout_s: float = 45.0, poll_ms: int = 100
) -> tuple[bool, dict[str, Any], list[dict[str, Any]]]:
    walk_sampler_start(page)
    reached, last = walk_key_until(page, key, predicate, timeout_s=timeout_s, poll_ms=poll_ms)
    raw = walk_sampler_stop(page)
    samples = [s for s in raw if isinstance(s.get("x"), (int, float))]
    return reached, last, samples


def walk_samples_grounded_fps(samples: list[dict[str, Any]], min_samples: int = 3) -> bool:
    return (
        len(samples) >= min_samples
        and all(s.get("grounded") is True for s in samples)
        and all(s.get("mode") == "fps" for s in samples)
        and all(s.get("flying") is False for s in samples)
    )


def walk_samples_fps_no_flight(samples: list[dict[str, Any]]) -> bool:
    return (
        len(samples) >= 3
        and all(s.get("mode") == "fps" for s in samples)
        and all(s.get("flying") is False for s in samples)
    )


def max_consecutive_ungrounded(samples: list[dict[str, Any]]) -> int:
    run = 0
    worst = 0
    for s in samples:
        if s.get("grounded") is True:
            run = 0
        else:
            run += 1
            worst = max(worst, run)
    return worst


def walk_until_stall(
    page: Any, key: str = "KeyW", timeout_s: float = 30.0, stall_s: float = 6.0, poll_ms: int = 100
) -> tuple[bool, dict[str, Any], list[dict[str, Any]]]:
    """Hold a movement key until position stops advancing for stall_s wall seconds."""
    page.keyboard.down(key)
    stalled = False
    samples: list[dict[str, Any]] = []
    last = read_player(page)
    prev = pb_xyz(last)
    last_progress = time.time()
    t0 = time.time()
    try:
        while time.time() - t0 < timeout_s:
            page.wait_for_timeout(poll_ms)
            last = read_player(page)
            p = pb_xyz(last)
            samples.append(
                {
                    "x": p[0],
                    "y": p[1],
                    "z": p[2],
                    "grounded": bool(last.get("grounded")),
                    "mode": last.get("mode"),
                    "flying": bool(last.get("flying")),
                }
            )
            if math.hypot(p[0] - prev[0], p[1] - prev[1]) > 0.03:
                prev = p
                last_progress = time.time()
            elif time.time() - last_progress >= stall_s:
                stalled = True
                break
    finally:
        try:
            page.keyboard.up(key)
        except PlaywrightError:
            pass
    return stalled, last, samples


def png_diff_stats(a_bytes: bytes, b_bytes: bytes) -> dict[str, Any]:
    try:
        import io

        from PIL import Image, ImageChops

        ia = Image.open(io.BytesIO(a_bytes)).convert("RGB")
        ib = Image.open(io.BytesIO(b_bytes)).convert("RGB")
        if ia.size != ib.size:
            return {"available": False, "reason": f"size mismatch {ia.size} vs {ib.size}"}
        diff = ImageChops.difference(ia, ib)
        r, g, b = diff.split()
        maxdiff = ImageChops.lighter(ImageChops.lighter(r, g), b)
        hist = maxdiff.histogram()
        total = ia.size[0] * ia.size[1]
        changed = sum(hist[7:])  # per-pixel max channel delta > 6
        strong = sum(hist[16:])  # per-pixel max channel delta > 15
        mean = sum(i * count for i, count in enumerate(hist)) / total if total else 0.0
        return {
            "available": True,
            "width": ia.size[0],
            "height": ia.size[1],
            "totalPixels": total,
            "changedPixels": changed,
            "strongChangedPixels": strong,
            "changedFraction": round(changed / total, 5) if total else 0.0,
            "strongFraction": round(strong / total, 5) if total else 0.0,
            "meanMaxChannelDiff": round(mean, 3),
            "identicalPngBytes": a_bytes == b_bytes,
        }
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": str(exc), "identicalPngBytes": a_bytes == b_bytes}


def run_stage2_module2(page: Any, results: Results, report: dict[str, Any]) -> None:
    """Stage 2 Module 2: main gate sign wall / guard booth / turnstiles / electric gate /
    reflecting pool / motto curb close-up WebGL shots, ground walks, collisions, water,
    spawn respawn and check-in triggers."""
    log("\n=== Stage 2 Module 2: WebGL Close-Up Screenshots ===")
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          if (d.getActiveInterior()) d.exitInterior();
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
          d.setHudVisible(true);
        }"""
    )
    wait_frames(page, 5)
    module2_report: dict[str, Any] = {}

    # ---------- 5 new WebGL close-ups (4 day + 1 dusk) ----------
    web_shots: dict[str, Any] = {}
    for filename, pos, target in STAGE2_M2_SHOTS:
        web_shots[filename] = capture_screenshot(page, results, filename, pos, target, frames=8)

    dusk_name, dusk_pos, dusk_target = STAGE2_M2_DUSK_SHOT
    dusk_applied = page.evaluate("(m) => window.__campusDebug.setMood(m)", "dusk")
    wait_frames(page, 4)
    dusk_state = page.evaluate(
        "() => ({ mood: window.__campusDebug.getMood(), statsMood: window.__campusDebug.getStats().mood })"
    )
    web_shots[dusk_name] = capture_screenshot(page, results, dusk_name, dusk_pos, dusk_target, frames=8)
    morning_applied = page.evaluate("(m) => window.__campusDebug.setMood(m)", "morning")
    wait_frames(page, 4)
    morning_state = page.evaluate(
        "() => ({ mood: window.__campusDebug.getMood(), statsMood: window.__campusDebug.getStats().mood })"
    )
    results.check(
        "s2m2:web_pond_dusk_mood_apply_and_restore",
        dusk_applied == "dusk"
        and dusk_state.get("mood") == "dusk"
        and dusk_state.get("statsMood") == "dusk"
        and morning_applied == "morning"
        and morning_state.get("mood") == "morning"
        and morning_state.get("statsMood") == "morning",
        {
            "duskApplied": dusk_applied,
            "duskState": dusk_state,
            "morningApplied": morning_applied,
            "morningState": morning_state,
        },
    )
    module2_report["webShots"] = web_shots

    # Reset camera, mood, flying and HUD cleanly before collision / walking checks.
    reset_result = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          const viewpointOk = d.setViewpoint('spawn');
          return {
            viewpointOk,
            flying: d.isFlying(),
            perspective: d.getPerspective(),
            active: d.getActiveInterior(),
            mood: d.getMood(),
          };
        }"""
    )
    wait_frames(page, 5)
    after_reset = get_state(page)
    results.check(
        "s2m2:shots_camera_mood_reset_to_fps_spawn",
        reset_result.get("viewpointOk") is True
        and reset_result.get("flying") is False
        and reset_result.get("perspective") == "first"
        and reset_result.get("active") is None
        and reset_result.get("mood") == "morning"
        and after_reset["stats"].get("mode") == "fps"
        and after_reset["flying"] is False
        and after_reset["stats"].get("packageName") == "campus_exterior.glb"
        and after_reset["mood"] == "morning",
        {"reset": reset_result, "after": stats_subset(after_reset["stats"])},
    )

    # ---------- Main gate lane walk: x=-10.3, y=-92 -> -83 -> back south ----------
    log("\n=== Stage 2 Module 2: Gate Lane & Guard Booth Bay Ground Walks ===")
    walks_report: dict[str, Any] = {}

    gate_start = teleport_ground_player(page, [-10.3, -92.0, 0.0], 0.0)
    sx, sy, sz = pb_xyz(gate_start)
    gate_start_ok = (
        gate_start.get("grounded") is True
        and gate_start.get("mode") == "fps"
        and gate_start.get("flying") is False
        and abs(sx + 10.3) <= 0.15
        and abs(sy + 92.0) <= 0.15
    )
    results.check("s2m2_walk_gate_lane:start_grounded_fps", gate_start_ok, gate_start)

    north_reached, north_last, north_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -83.0,
        timeout_s=75.0,
    )
    nx, ny, nz = pb_xyz(north_last)
    north_ys = [float(s["y"]) for s in north_samples]
    north_xs = [float(s["x"]) for s in north_samples]
    north_crossed = (
        len(north_ys) >= 3
        and min(north_ys) <= -90.0
        and max(north_ys) >= -86.0
        and any(y > -90.0 for y in north_ys)
        and any(y < -86.6 for y in north_ys)
    )
    results.check(
        "s2m2_walk_gate_lane:north_crosses_gate_line_and_turnstiles",
        north_reached is True
        and ny >= -83.0
        and abs(nx + 10.3) <= 0.30
        and all(abs(x + 10.3) <= 0.45 for x in north_xs)
        and north_crossed
        and walk_samples_grounded_fps(north_samples),
        {
            "reached": north_reached,
            "final": [nx, ny, nz],
            "sampleCount": len(north_samples),
            "minY": min(north_ys, default=None),
            "maxY": max(north_ys, default=None),
            "grounded": [s.get("grounded") for s in north_samples][:40],
        },
    )

    south_reached, south_last, south_samples = run_sampled_walk(
        page,
        "KeyS",
        lambda st: pb_xyz(st)[1] <= -91.5,
        timeout_s=75.0,
    )
    bx, by, bz = pb_xyz(south_last)
    south_ys = [float(s["y"]) for s in south_samples]
    south_crossed = (
        len(south_ys) >= 3
        and max(south_ys) >= -86.0
        and min(south_ys) <= -90.0
        and any(y < -86.6 for y in south_ys)
        and any(y < -90.0 for y in south_ys)
    )
    results.check(
        "s2m2_walk_gate_lane:returns_south_through_lane",
        south_reached is True
        and by <= -91.5
        and abs(bx + 10.3) <= 0.30
        and south_crossed
        and walk_samples_grounded_fps(south_samples),
        {
            "reached": south_reached,
            "final": [bx, by, bz],
            "sampleCount": len(south_samples),
            "minY": min(south_ys, default=None),
            "maxY": max(south_ys, default=None),
        },
    )
    walks_report["gateLane"] = {
        "start": gate_start,
        "north": {"reached": north_reached, "final": [nx, ny, nz], "samples": len(north_samples)},
        "south": {"reached": south_reached, "final": [bx, by, bz], "samples": len(south_samples)},
    }
    log(
        f"   gate lane: start=({sx:.2f},{sy:.2f}) northFinal=({nx:.2f},{ny:.2f},z={nz:.3f}) "
        f"southFinal=({bx:.2f},{by:.2f},z={bz:.3f}) samples={len(north_samples)}/{len(south_samples)}"
    )

    # ---------- Guard booth east open bay walk: x=-13.75, y=-89 -> -83 -> back south ----------
    bay_start = teleport_ground_player(page, [-13.75, -89.0, 0.0], 0.0)
    bsx, bsy, _ = pb_xyz(bay_start)
    results.check(
        "s2m2_walk_booth_bay:start_grounded_fps",
        bay_start.get("grounded") is True
        and bay_start.get("mode") == "fps"
        and bay_start.get("flying") is False
        and abs(bsx + 13.75) <= 0.15
        and abs(bsy + 89.0) <= 0.15,
        bay_start,
    )

    bay_n_reached, bay_n_last, bay_n_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -83.0,
        timeout_s=75.0,
    )
    bnx, bny, bnz = pb_xyz(bay_n_last)
    bay_n_ys = [float(s["y"]) for s in bay_n_samples]
    bay_n_xs = [float(s["x"]) for s in bay_n_samples]
    bay_n_inside = any(-88.3 <= y <= -84.1 for y in bay_n_ys)
    results.check(
        "s2m2_walk_booth_bay:north_passage_clear",
        bay_n_reached is True
        and bny >= -83.0
        and abs(bnx + 13.75) <= 0.30
        and all(abs(x + 13.75) <= 0.45 for x in bay_n_xs)
        and min(bay_n_ys, default=0.0) <= -88.0
        and max(bay_n_ys, default=-99.0) >= -84.0
        and bay_n_inside
        and walk_samples_grounded_fps(bay_n_samples),
        {
            "reached": bay_n_reached,
            "final": [bnx, bny, bnz],
            "sampleCount": len(bay_n_samples),
            "insideSamples": bay_n_inside,
            "minY": min(bay_n_ys, default=None),
            "maxY": max(bay_n_ys, default=None),
        },
    )

    bay_s_reached, bay_s_last, bay_s_samples = run_sampled_walk(
        page,
        "KeyS",
        lambda st: pb_xyz(st)[1] <= -88.8,
        timeout_s=60.0,
    )
    bsx2, bsy2, bsz2 = pb_xyz(bay_s_last)
    bay_s_ys = [float(s["y"]) for s in bay_s_samples]
    results.check(
        "s2m2_walk_booth_bay:returns_south_clear",
        bay_s_reached is True
        and bsy2 <= -88.8
        and abs(bsx2 + 13.75) <= 0.30
        and max(bay_s_ys, default=-99.0) >= -84.5
        and walk_samples_grounded_fps(bay_s_samples),
        {
            "reached": bay_s_reached,
            "final": [bsx2, bsy2, bsz2],
            "sampleCount": len(bay_s_samples),
            "minY": min(bay_s_ys, default=None),
            "maxY": max(bay_s_ys, default=None),
        },
    )
    walks_report["boothBay"] = {
        "start": bay_start,
        "north": {"reached": bay_n_reached, "final": [bnx, bny, bnz], "samples": len(bay_n_samples)},
        "south": {"reached": bay_s_reached, "final": [bsx2, bsy2, bsz2], "samples": len(bay_s_samples)},
    }
    log(
        f"   booth bay: northFinal=({bnx:.2f},{bny:.2f},z={bnz:.3f}) "
        f"southFinal=({bsx2:.2f},{bsy2:.2f},z={bsz2:.3f})"
    )

    # ---------- Collision stops: blocked outside, held while pressing, backs out cleanly ----------
    log("\n=== Stage 2 Module 2: Gate / Guard Booth Collision Stops ===")
    collision_report: dict[str, Any] = {}
    obstacles = [
        {"name": "office", "x": -17.0, "startY": -89.0, "limitY": -87.70, "label": "guard booth duty office"},
        {"name": "se_pier", "x": -12.6, "startY": -89.5, "limitY": -88.42, "label": "guard booth SE corner pier"},
        {"name": "gate_scissor", "x": 0.0, "startY": -92.0, "limitY": -90.33, "label": "retractable X-lattice gate"},
    ]
    for obs in obstacles:
        name = obs["name"]
        ox, oy = float(obs["x"]), float(obs["startY"])
        limit_y = float(obs["limitY"])
        start_state = teleport_ground_player(page, [ox, oy, 0.0], 0.0)
        stalled, stall_last, stall_samples = walk_until_stall(page, "KeyW", timeout_s=45.0, stall_s=6.0)
        fx, fy, fz = pb_xyz(stall_last)
        stall_ys = [float(s["y"]) for s in stall_samples]
        # The held tail (last samples after the 6 s no-progress stall window) must be motionless;
        # the full stall_ys series also contains the approach walk from startY to the obstacle.
        stall_tail_ys = stall_ys[-5:]
        stop_ok = (
            stalled is True
            and fy <= limit_y
            and fy > oy + 0.25
            and abs(fx - ox) <= 0.45
            and stall_last.get("grounded") is True
            and stall_last.get("mode") == "fps"
            and stall_last.get("flying") is False
            and walk_samples_grounded_fps(stall_samples)
        )
        results.check(
            f"s2m2_collide_{name}:stops_outside",
            stop_ok,
            {
                "label": obs["label"],
                "stalled": stalled,
                "final": [fx, fy, fz],
                "limitY": limit_y,
                "startY": oy,
                "sampleCount": len(stall_samples),
                "minY": min(stall_ys, default=None),
                "maxY": max(stall_ys, default=None),
            },
        )
        results.check(
            f"s2m2_collide_{name}:holds_at_wall",
            stalled is True
            and len(stall_tail_ys) >= 2
            and max(stall_ys) <= limit_y
            and (max(stall_tail_ys) - min(stall_tail_ys)) <= 0.02
            and stall_last.get("grounded") is True,
            {
                "stalled": stalled,
                "maxY": max(stall_ys, default=None),
                "minY": min(stall_ys, default=None),
                "tailMaxY": max(stall_tail_ys, default=None),
                "tailMinY": min(stall_tail_ys, default=None),
                "tailCount": len(stall_tail_ys),
                "limitY": limit_y,
            },
        )

        back_reached, back_last, back_samples = run_sampled_walk(
            page,
            "KeyS",
            lambda st, target=fy - 0.5: pb_xyz(st)[1] <= target,
            timeout_s=45.0,
        )
        bx2, by2, bz2 = pb_xyz(back_last)
        results.check(
            f"s2m2_collide_{name}:backs_out_cleanly",
            back_reached is True
            and by2 <= fy - 0.45
            and abs(bx2 - ox) <= 0.45
            and back_last.get("grounded") is True
            and back_last.get("mode") == "fps"
            and back_last.get("flying") is False
            and walk_samples_grounded_fps(back_samples, min_samples=2),
            {
                "reached": back_reached,
                "blockedFinalY": fy,
                "backedOutFinal": [bx2, by2, bz2],
                "sampleCount": len(back_samples),
            },
        )
        collision_report[name] = {
            "label": obs["label"],
            "start": start_state,
            "stalled": stalled,
            "blockedFinal": [fx, fy, fz],
            "stallSamples": len(stall_samples),
            "stallMinY": min(stall_ys, default=None),
            "stallMaxY": max(stall_ys, default=None),
            "backedOut": {"reached": back_reached, "final": [bx2, by2, bz2], "samples": len(back_samples)},
        }
        log(
            f"   collide {name}: stalled={stalled} blockedFinal=({fx:.2f},{fy:.2f},z={fz:.3f}) "
            f"limitY={limit_y} backedOut=({bx2:.2f},{by2:.2f})"
        )

    report["s2m2_module2"] = module2_report
    module2_report["walks"] = walks_report
    module2_report["collisionStops"] = collision_report

    # ---------- Reflecting pool: no water collision proxy + ripple UV animation ----------
    log("\n=== Stage 2 Module 2: Reflecting Pool Water & Ripple ===")
    water_report: dict[str, Any] = {}
    water_segments = [
        {"from": [1.5, -72.0, 0.06], "to": [1.5, -56.0, 0.06]},
        {"from": [-3.2, -64.0, 0.06], "to": [6.2, -64.0, 0.06]},
        {"from": [-3.0, -71.0, 0.06], "to": [6.0, -57.0, 0.06]},
    ]
    step_js = "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)"
    seg_results: list[dict[str, Any]] = []
    for seg in water_segments:
        step = page.evaluate(step_js, seg)
        ok = (
            isinstance(step, dict)
            and step.get("blocked") is False
            and abs(float(step.get("actualDistance", -9)) - float(step.get("requestedDistance", 0))) <= 0.02
        )
        seg_results.append({"segment": seg, "ok": ok, "result": step})
    results.check(
        "s2m2_water:no_collision_proxy_over_pond",
        all(item["ok"] for item in seg_results),
        [{"ok": item["ok"], "from": item["segment"]["from"], "to": item["segment"]["to"], "result": item["result"]} for item in seg_results],
    )
    results.check(
        "s2m2_water:interior_steps_unblocked_all",
        all(
            isinstance(item["result"], dict)
            and item["result"].get("blocked") is False
            for item in seg_results
        ),
        seg_results,
    )
    water_report["collisionSegments"] = seg_results

    # Ripple animation: top-down free camera over open water, hide HUD, diff a water-only crop
    # between two frames separated in time.
    page.evaluate("() => window.__campusDebug.setHudVisible(false)")
    ripple_cam_ok = page.evaluate(
        "() => window.__campusDebug.setCameraBlender([1.5, -64.0, 3.1], [1.5, -64.06, 0.09], true)"
    )
    wait_frames(page, 6)
    page.wait_for_timeout(200)
    clip = {"x": 440, "y": 190, "width": 400, "height": 330}
    try:
        shot_a = page.screenshot(clip=clip, timeout=180000)
        wait_frames(page, 12)
        page.wait_for_timeout(800)
        shot_b = page.screenshot(clip=clip, timeout=180000)
        diff_stats = png_diff_stats(shot_a, shot_b)
    except PlaywrightError as exc:
        diff_stats = {"available": False, "reason": f"screenshot exception: {exc}", "identicalPngBytes": None}
    ripple_animates = bool(
        diff_stats.get("available") is True
        and float(diff_stats.get("changedFraction", 0.0)) >= 0.01
        and int(diff_stats.get("strongChangedPixels", 0)) >= 200
    )
    results.check(
        "s2m2_water:normal_map_ripple_animates",
        bool(ripple_cam_ok) and ripple_animates,
        {"cameraSet": bool(ripple_cam_ok), "clip": clip, **diff_stats},
    )
    water_report["ripple"] = {"cameraSet": bool(ripple_cam_ok), "clip": clip, **diff_stats}
    log("   ripple diff: " + json.dumps(diff_stats, ensure_ascii=False))

    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setHudVisible(true);
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
        }"""
    )
    wait_frames(page, 5)
    module2_report["water"] = water_report

    # ---------- Pool rim contact: south (x=1.5, y=-76 -> north) and east (x=9.0, y=-64 -> west) ----------
    log("\n=== Stage 2 Module 2: Pool Rim Contact Walks ===")
    rim_report: dict[str, Any] = {}

    rim_s_start = teleport_ground_player(page, [1.5, -76.0, 0.0], 0.0)
    rsx, rsy, rsz = pb_xyz(rim_s_start)
    results.check(
        "s2m2_pond_rim_south:start_grounded_fps",
        rim_s_start.get("grounded") is True
        and rim_s_start.get("mode") == "fps"
        and rim_s_start.get("flying") is False
        and abs(rsx - 1.5) <= 0.15
        and abs(rsy + 76.0) <= 0.15,
        rim_s_start,
    )
    rim_s_reached, rim_s_last, rim_s_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -71.5,
        timeout_s=60.0,
    )
    rs_x, rs_y, rs_z = pb_xyz(rim_s_last)
    rs_zs = [float(s["z"]) for s in rim_s_samples]
    rs_xs = [float(s["x"]) for s in rim_s_samples]
    rs_ungrounded_run = max_consecutive_ungrounded(rim_s_samples)
    results.check(
        "s2m2_pond_rim_south:crosses_rim_no_fall_no_snag",
        rim_s_reached is True
        and rs_y >= -71.5
        and abs(rs_x - 1.5) <= 0.30
        and all(abs(x - 1.5) <= 0.45 for x in rs_xs)
        and walk_samples_fps_no_flight(rim_s_samples)
        and rs_ungrounded_run <= 3
        and min(rs_zs, default=-9.0) >= -0.02
        and max(rs_zs, default=9.0) <= 0.30
        and rim_s_last.get("grounded") is True
        and rs_z <= 0.15,
        {
            "reached": rim_s_reached,
            "final": [rs_x, rs_y, rs_z],
            "sampleCount": len(rim_s_samples),
            "minZ": min(rs_zs, default=None),
            "maxZ": max(rs_zs, default=None),
            "maxConsecutiveUngrounded": rs_ungrounded_run,
        },
    )
    rim_report["south"] = {
        "start": rim_s_start,
        "reached": rim_s_reached,
        "final": [rs_x, rs_y, rs_z],
        "samples": len(rim_s_samples),
        "minZ": min(rs_zs, default=None),
        "maxZ": max(rs_zs, default=None),
        "maxConsecutiveUngrounded": rs_ungrounded_run,
    }
    log(
        f"   rim south: final=({rs_x:.2f},{rs_y:.2f},z={rs_z:.3f}) samples={len(rim_s_samples)} "
        f"minZ={min(rs_zs, default=0):.3f} maxZ={max(rs_zs, default=0):.3f} ungroundedRun={rs_ungrounded_run}"
    )

    rim_e_start = teleport_ground_player(page, [9.0, -64.0, 0.0], 270.0)
    rex, rey, rez = pb_xyz(rim_e_start)
    results.check(
        "s2m2_pond_rim_east:start_grounded_fps",
        rim_e_start.get("grounded") is True
        and rim_e_start.get("mode") == "fps"
        and rim_e_start.get("flying") is False
        and abs(rex - 9.0) <= 0.15
        and abs(rey + 64.0) <= 0.15,
        rim_e_start,
    )
    rim_e_reached, rim_e_last, rim_e_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[0] <= 5.5,
        timeout_s=60.0,
    )
    re_x, re_y, re_z = pb_xyz(rim_e_last)
    re_zs = [float(s["z"]) for s in rim_e_samples]
    re_ys = [float(s["y"]) for s in rim_e_samples]
    re_ungrounded_run = max_consecutive_ungrounded(rim_e_samples)
    results.check(
        "s2m2_pond_rim_east:crosses_rim_no_fall_no_snag",
        rim_e_reached is True
        and re_x <= 5.5
        and abs(re_y + 64.0) <= 0.30
        and all(abs(y + 64.0) <= 0.45 for y in re_ys)
        and walk_samples_fps_no_flight(rim_e_samples)
        and re_ungrounded_run <= 3
        and min(re_zs, default=-9.0) >= -0.02
        and max(re_zs, default=9.0) <= 0.30
        and rim_e_last.get("grounded") is True
        and re_z <= 0.15,
        {
            "reached": rim_e_reached,
            "final": [re_x, re_y, re_z],
            "sampleCount": len(rim_e_samples),
            "minZ": min(re_zs, default=None),
            "maxZ": max(re_zs, default=None),
            "maxConsecutiveUngrounded": re_ungrounded_run,
        },
    )
    rim_report["east"] = {
        "start": rim_e_start,
        "reached": rim_e_reached,
        "final": [re_x, re_y, re_z],
        "samples": len(rim_e_samples),
        "minZ": min(re_zs, default=None),
        "maxZ": max(re_zs, default=None),
        "maxConsecutiveUngrounded": re_ungrounded_run,
    }
    log(
        f"   rim east: final=({re_x:.2f},{re_y:.2f},z={re_z:.3f}) samples={len(rim_e_samples)} "
        f"minZ={min(re_zs, default=0):.3f} maxZ={max(re_zs, default=0):.3f} ungroundedRun={re_ungrounded_run}"
    )
    module2_report["pondRim"] = rim_report

    # ---------- SPAWN_MAIN respawn via R and check-in triggers ----------
    log("\n=== Stage 2 Module 2: SPAWN_MAIN Respawn & Check-Ins ===")
    spawn_report: dict[str, Any] = {}
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          if (d.getActiveInterior()) d.exitInterior();
          d.setFlying(false);
          d.setPerspective('first');
          d.teleportPlayerBlender([-10.3, -92.0, 0.0], 0);
        }"""
    )
    wait_frames(page, 4)
    page.keyboard.press("KeyR")
    wait_frames(page, 6)
    respawn_state = read_player(page)
    respawn_stats = page.evaluate("() => window.__campusDebug.getStats()")
    rpx, rpy, rpz = pb_xyz(respawn_state)
    results.check(
        "s2m2_spawn:keyR_respawns_at_SPAWN_MAIN",
        abs(rpx - 13.5) <= 0.20
        and abs(rpy + 83.0) <= 0.20
        and 0.0 <= rpz <= 0.15
        and respawn_state.get("grounded") is True
        and respawn_state.get("mode") == "fps"
        and respawn_state.get("flying") is False
        and respawn_state.get("active") is None
        and respawn_stats.get("spawnSource") == "SPAWN_MAIN"
        and respawn_stats.get("packageName") == "campus_exterior.glb",
        {
            "player": respawn_state.get("playerBlender"),
            "grounded": respawn_state.get("grounded"),
            "spawnSource": respawn_stats.get("spawnSource"),
            "packageName": respawn_stats.get("packageName"),
        },
    )
    look_angle_deg = None
    try:
        yaw = math.radians(float(respawn_stats["yawDeg"]))
        pitch = math.radians(float(respawn_stats["pitchDeg"]))
        fx = math.sin(yaw) * math.cos(pitch)
        fy_b = math.sin(pitch)
        fz = math.cos(yaw) * math.cos(pitch)
        # Babylon direction -> Blender direction: (-bx, -bz, by)
        bdir = (-fx, -fz, fy_b)
        eye = respawn_stats.get("cameraBlender") or [0.0, 0.0, 0.0]
        target = [5.5, -44.0, 4.5]
        tvec = [target[i] - float(eye[i]) for i in range(3)]
        mag = math.sqrt(sum(v * v for v in tvec))
        bmag = math.sqrt(sum(v * v for v in bdir))
        dot = sum(bdir[i] * tvec[i] for i in range(3)) / (mag * bmag)
        look_angle_deg = round(math.degrees(math.acos(max(-1.0, min(1.0, dot)))), 2)
    except Exception:  # noqa: BLE001
        look_angle_deg = None
    results.check(
        "s2m2_spawn:respawn_looks_toward_plaza_axis",
        look_angle_deg is not None and look_angle_deg <= 3.0,
        {
            "angleDeg": look_angle_deg,
            "yawDeg": respawn_stats.get("yawDeg"),
            "pitchDeg": respawn_stats.get("pitchDeg"),
            "cameraBlender": respawn_stats.get("cameraBlender"),
        },
    )
    spawn_report["respawn"] = {
        "player": respawn_state.get("playerBlender"),
        "grounded": respawn_state.get("grounded"),
        "spawnSource": respawn_stats.get("spawnSource"),
        "lookAngleDeg": look_angle_deg,
    }
    log(
        f"   respawn: player={respawn_state.get('playerBlender')} grounded={respawn_state.get('grounded')} "
        f"spawnSource={respawn_stats.get('spawnSource')} lookAngle={look_angle_deg}"
    )

    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.resetCheckins();
          d.teleportPlayerBlender([2.0, -82.0, 0.0], 0);
        }"""
    )
    wait_frames(page, 8)
    checkin_1 = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m2_checkin:main_gate_at_2_-82",
        checkin_1.get("total") == 10
        and checkin_1.get("count", 0) >= 1
        and "main_gate" in (checkin_1.get("visited") or []),
        checkin_1,
    )
    page.evaluate("() => window.__campusDebug.teleportPlayerBlender([-5.5, -55.0, 0.0], 0)")
    wait_frames(page, 8)
    checkin_2 = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m2_checkin:motto_pond_at_-5.5_-55",
        checkin_2.get("total") == 10
        and checkin_2.get("count", 0) >= 2
        and "motto_pond" in (checkin_2.get("visited") or [])
        and "main_gate" in (checkin_2.get("visited") or []),
        checkin_2,
    )
    spawn_report["checkins"] = {"main_gate": checkin_1, "motto_pond": checkin_2}
    log(
        f"   checkins: mainGate={checkin_1.get('visited')} mottoPond={checkin_2.get('visited')}"
    )
    module2_report["spawnAndCheckins"] = spawn_report

    # Leave the player back at spawn, morning, first-person, grounded for later sections.
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
        }"""
    )
    wait_frames(page, 5)


STAGE2_M3_SHOTS: list[tuple[str, list[float], list[float]]] = [
    ("v2_s2m3_web_north_gate.png", [3.0, 99.0, 2.05], [7.9, 91.2, 1.58]),
    ("v2_s2m3_web_stone_canopy.png", [1.6, 97.4, 2.58], [-3.6, 81.2, 1.38]),
    ("v2_s2m3_web_spine.png", [74.6, -52.8, 1.85], [74.6, -34.0, 2.85]),
    ("v2_s2m3_web_gallery.png", [75.6, 13.6, 1.50], [78.4, 16.4, 1.25]),
    ("v2_s2m3_web_back_inner.png", [6.8, 84.5, 1.75], [7.2, 91.6, 1.65]),
]


def run_stage2_module3(page: Any, results: Results, report: dict[str, Any]) -> None:
    """Stage 2 Module 3: North back gate, boulder, rain canopy, east red-brick pergola
    corridor, outdoor art exhibition easels and E_HALL door breaks (auditorium/art_studio)."""
    log("\n=== Stage 2 Module 3: WebGL Close-Up Screenshots ===")
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          if (d.getActiveInterior()) d.exitInterior();
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
          d.setHudVisible(true);
        }"""
    )
    wait_frames(page, 5)
    module3_report: dict[str, Any] = {}
    step_js = "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)"

    def clear_step_ok(step: Any) -> bool:
        return (
            isinstance(step, dict)
            and step.get("blocked") is False
            and abs(float(step.get("actualDistance", -9)) - float(step.get("requestedDistance", 0))) <= 0.02
        )

    def blocked_step_ok(step: Any) -> bool:
        return isinstance(step, dict) and step.get("blocked") is True

    # ---------- 5 WebGL close-up screenshots ----------
    web_shots: dict[str, Any] = {}
    for filename, pos, target in STAGE2_M3_SHOTS:
        web_shots[filename] = capture_screenshot(page, results, filename, pos, target, frames=8)
    module3_report["webShots"] = web_shots

    reset_result = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          const viewpointOk = d.setViewpoint('spawn');
          return {
            viewpointOk,
            flying: d.isFlying(),
            perspective: d.getPerspective(),
            active: d.getActiveInterior(),
            mood: d.getMood(),
          };
        }"""
    )
    wait_frames(page, 5)
    after_reset = get_state(page)
    results.check(
        "s2m3:shots_camera_mood_reset_to_fps_spawn",
        reset_result.get("viewpointOk") is True
        and reset_result.get("flying") is False
        and reset_result.get("perspective") == "first"
        and reset_result.get("active") is None
        and reset_result.get("mood") == "morning"
        and after_reset["stats"].get("mode") == "fps"
        and after_reset["flying"] is False
        and after_reset["stats"].get("packageName") == "campus_exterior.glb"
        and after_reset["mood"] == "morning",
        {"reset": reset_result, "after": stats_subset(after_reset["stats"])},
    )

    # ---------- East Red-Brick Pergola Corridor walkability & collisions ----------
    log("\n=== Stage 2 Module 3: East Red-Brick Pergola Corridor ===")
    spine_segments = [
        ("S1", -52.6, -37.5),
        ("S2", -24.5, -12.5),
        ("S3", 0.5, 12.5),
        ("S4", 25.5, 37.5),
        ("S5", 50.5, 62.8),
    ]
    spine_xs = [74.6, 73.45, 75.75]
    spine_report: dict[str, Any] = {"segments": {}, "walks": {}}

    all_seg_results: list[dict[str, Any]] = []
    for seg_id, y0, y1 in spine_segments:
        seg_info: dict[str, Any] = {}
        for sx in spine_xs:
            res = page.evaluate(step_js, {"from": [sx, y0, 0.05], "to": [sx, y1, 0.05]})
            ok = clear_step_ok(res)
            seg_info[f"x={sx}"] = res
            all_seg_results.append({"seg": seg_id, "x": sx, "y0": y0, "y1": y1, "ok": ok, "res": res})
        results.check(
            f"s2m3_spine_{seg_id}:clear_along_all_3_axes",
            all(clear_step_ok(v) for v in seg_info.values()),
            seg_info,
        )
        spine_report["segments"][seg_id] = seg_info

    trans_s5 = page.evaluate(step_js, {"from": [70.8, 57.5, 0.05], "to": [78.5, 57.5, 0.05]})
    results.check("s2m3_spine_S5:transverse_crossing_clear", clear_step_ok(trans_s5), trans_s5)
    spine_report["transverseS5"] = trans_s5

    # Real keyboard FPS walks northbound along x=74.6 across S1 and S3
    for seg_id, y0, y1 in (("S1", -52.6, -37.5), ("S3", 0.5, 12.5)):
        w_start = teleport_ground_player(page, [74.6, y0, 0.0], 0.0)
        w_reached, w_last, w_samples = run_sampled_walk(
            page,
            "KeyW",
            lambda st, target=y1: pb_xyz(st)[1] >= target,
            timeout_s=75.0,
        )
        wx, wy, wz = pb_xyz(w_last)
        w_xs = [float(s["x"]) for s in w_samples]
        max_drift = max((abs(x - 74.6) for x in w_xs), default=99.0)
        results.check(
            f"s2m3_spine_walk_{seg_id}:north_grounded_straight",
            w_reached is True
            and wy >= y1
            and abs(wx - 74.6) <= 0.30
            and max_drift <= 0.30
            and walk_samples_grounded_fps(w_samples),
            {
                "reached": w_reached,
                "start": w_start.get("playerBlender"),
                "final": [wx, wy, wz],
                "maxLateralDrift": round(max_drift, 4),
                "sampleCount": len(w_samples),
                "ungrounded": [s for s in w_samples if s.get("grounded") is not True][:10],
            },
        )
        spine_report["walks"][seg_id] = {
            "reached": w_reached,
            "final": [wx, wy, wz],
            "maxLateralDrift": round(max_drift, 4),
            "samples": len(w_samples),
        }
        log(f"   spine walk {seg_id}: reached={w_reached} final=({wx:.2f},{wy:.2f},z={wz:.3f}) drift={max_drift:.3f}")

    # Pillar collision stop vs open mid-bay in S3
    s3_pillar = page.evaluate(step_js, {"from": [74.6, 4.1, 0.05], "to": [77.5, 4.1, 0.05]})
    s3_pillar_final = (s3_pillar.get("final") if isinstance(s3_pillar, dict) else None) or [99.0, 0.0, 0.0]
    results.check(
        "s2m3_spine_S3:pillar_blocks_east_west_of_76_25",
        blocked_step_ok(s3_pillar) and float(s3_pillar_final[0]) < 76.25,
        s3_pillar,
    )
    s3_midbay = page.evaluate(step_js, {"from": [74.6, 6.5, 0.05], "to": [77.5, 6.5, 0.05]})
    results.check("s2m3_spine_S3:midbay_open_east", clear_step_ok(s3_midbay), s3_midbay)
    spine_report["s3Pillar"] = s3_pillar
    spine_report["s3Midbay"] = s3_midbay
    module3_report["eastSpine"] = spine_report

    # ---------- E_HALL Door Break & Interior Cycles (auditorium & art_studio) ----------
    log("\n=== Stage 2 Module 3: E_HALL Door Breaks (auditorium & art_studio) ===")
    ehall_doors = [
        {
            "id": "auditorium",
            "label": "E_HALL auditorium",
            # Round 2 W1-B: east seam paving unified at Z=0.020 (8# west double glass door).
            "startPos": [74.6, 19.0, 0.020],
            "door": [78.5, 19.0],
            "returnPos": [76.0, 19.0, 0.020],
            "yawDeg": 90.0,
            "stopDist": 0.45,
        },
        {
            "id": "art_studio",
            "label": "E_HALL art_studio",
            "startPos": [74.6, 26.0, 0.020],
            "door": [78.6, 26.0],
            "returnPos": [76.2, 26.0, 0.020],
            "yawDeg": 90.0,
            "stopDist": 0.45,
        },
    ]
    ehall_report: dict[str, Any] = {}
    for spec in ehall_doors:
        iid = spec["id"]
        prefix = f"s2m3_ehall_{iid}"
        teleport_ground_player(page, spec["startPos"], float(spec["yawDeg"]))
        walk_info = walk_key_toward_door(page, "KeyW", spec["door"], float(spec["stopDist"]), timeout_s=30.0)
        wait_frames(page, 2)
        after_walk = read_player(page)
        approach_dist = float(walk_info.get("finalDist", 99.0))
        results.check(
            f"{prefix}:walk_through_break_to_door",
            (walk_info.get("reached") is True or walk_info.get("stoppedByWall") is True)
            and approach_dist <= 0.85
            and after_walk.get("grounded") is True
            and after_walk.get("active") is None,
            {"walk": walk_info, "afterWalk": after_walk},
        )

        e_enter_ok = press_key_and_wait_interior(page, "KeyE", iid, timeout_ms=120000)
        wait_frames(page, 5)
        inside = read_player(page)
        results.check(
            f"{prefix}:keyE_enters_grounded",
            e_enter_ok is True
            and inside.get("active") == iid
            and inside.get("packageName") == f"interiors/{iid}.glb"
            and inside.get("grounded") is True,
            inside,
        )

        e_exit_ok = press_key_and_wait_exterior(page, "KeyE", timeout_ms=60000)
        wait_frames(page, 5)
        outside = read_player(page)
        ox, oy, oz = pb_xyz(outside)
        rpos = spec["returnPos"]
        at_return = (
            abs(ox - float(rpos[0])) <= 0.25
            and abs(oy - float(rpos[1])) <= 0.25
            and abs(oz - float(rpos[2])) <= 0.06
        )
        results.check(
            f"{prefix}:keyE_exits_to_return_pos",
            e_exit_ok is True
            and outside.get("active") is None
            and outside.get("packageName") == "campus_exterior.glb"
            and outside.get("grounded") is True
            and at_return,
            {"exitOk": e_exit_ok, "outside": outside, "expectedReturn": rpos},
        )
        ehall_report[iid] = {
            "approachDist": approach_dist,
            "enterOk": e_enter_ok,
            "exitOk": e_exit_ok,
            "returnPlayer": [ox, oy],
            "atReturn": at_return,
        }
        log(f"   {spec['label']}: approachDist={approach_dist} enter={e_enter_ok} exit={e_exit_ok} atReturn={at_return}")
    module3_report["ehallDoors"] = ehall_report

    # ---------- North Back Gate Inner Walk, Rain Canopy, Boulder Check-In & Collisions ----------
    log("\n=== Stage 2 Module 3: North Back Gate Inner Walk, Canopy & Boulder ===")
    bg_report: dict[str, Any] = {}
    page.evaluate("() => window.__campusDebug.resetCheckins()")
    inner_start = teleport_ground_player(page, [7.1, 69.0, 0.0], 0.0)
    in_reached, in_last, in_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= 84.5,
        timeout_s=75.0,
    )
    inx, iny, inz = pb_xyz(in_last)
    in_xs = [float(s["x"]) for s in in_samples]
    wait_frames(page, 6)
    bg_checkin = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m3_bgate_inner:walk_under_canopy_and_bollards",
        in_reached is True
        and iny >= 84.5
        and abs(inx - 7.1) <= 0.30
        and all(abs(x - 7.1) <= 0.45 for x in in_xs)
        and walk_samples_grounded_fps(in_samples),
        {
            "reached": in_reached,
            "start": inner_start.get("playerBlender"),
            "final": [inx, iny, inz],
            "sampleCount": len(in_samples),
            "ungrounded": [s for s in in_samples if s.get("grounded") is not True][:10],
        },
    )
    results.check(
        "s2m3_bgate_inner:checkin_back_gate_boulder",
        bg_checkin.get("total") == 10
        and "back_gate_boulder" in (bg_checkin.get("visited") or []),
        bg_checkin,
    )
    bg_report["innerWalk"] = {"reached": in_reached, "final": [inx, iny, inz], "samples": len(in_samples)}
    bg_report["checkin"] = bg_checkin
    log(f"   inner walk: reached={in_reached} final=({inx:.2f},{iny:.2f},z={inz:.3f}) checkin={bg_checkin.get('visited')}")

    canopy_sweep = page.evaluate(step_js, {"from": [-10.5, 74.5, 0.05], "to": [11.5, 74.5, 0.05]})
    canopy_col = page.evaluate(step_js, {"from": [0.5, 71.0, 0.05], "to": [0.5, 74.0, 0.05]})
    results.check("s2m3_bgate_canopy:transverse_sweep_clear", clear_step_ok(canopy_sweep), canopy_sweep)
    results.check("s2m3_bgate_canopy:column_blocks", blocked_step_ok(canopy_col), canopy_col)
    bg_report["canopySweep"] = canopy_sweep
    bg_report["canopyColumn"] = canopy_col

    # Real keyboard walk south into COLLIDE_BACK_BOULDER (-6.2, 79.4)
    teleport_ground_player(page, [-6.2, 83.5, 0.0], 180.0)
    b_stalled, b_last, b_samples = walk_until_stall(page, "KeyW", timeout_s=45.0, stall_s=6.0)
    bx, by, bz = pb_xyz(b_last)
    b_ys = [float(s["y"]) for s in b_samples]
    b_tail_ys = b_ys[-5:]
    results.check(
        "s2m3_boulder:stops_outside_north",
        b_stalled is True
        and by >= 80.5
        and by < 83.0
        and abs(bx + 6.2) <= 0.45
        and b_last.get("grounded") is True
        and b_last.get("mode") == "fps"
        and b_last.get("flying") is False
        and walk_samples_grounded_fps(b_samples),
        {
            "stalled": b_stalled,
            "final": [bx, by, bz],
            "sampleCount": len(b_samples),
            "minY": min(b_ys, default=None),
            "maxY": max(b_ys, default=None),
        },
    )
    results.check(
        "s2m3_boulder:holds_at_boulder",
        b_stalled is True
        and len(b_tail_ys) >= 2
        and min(b_ys, default=0.0) >= 80.5
        and (max(b_tail_ys) - min(b_tail_ys)) <= 0.02
        and b_last.get("grounded") is True,
        {"stalled": b_stalled, "tailMinY": min(b_tail_ys, default=None), "tailMaxY": max(b_tail_ys, default=None)},
    )
    bb_reached, bb_last, bb_samples = run_sampled_walk(
        page,
        "KeyS",
        lambda st, target=by + 0.5: pb_xyz(st)[1] >= target,
        timeout_s=45.0,
    )
    wait_frames(page, 10)
    bb_settled = read_player(page)
    bbx, bby, bbz = pb_xyz(bb_settled)
    results.check(
        "s2m3_boulder:backs_out_cleanly",
        bb_reached is True
        and bby >= by + 0.45
        and abs(bbx + 6.2) <= 0.45
        and bb_settled.get("grounded") is True
        and bb_settled.get("mode") == "fps"
        and bb_settled.get("flying") is False
        and len(bb_samples) >= 2
        and all(s.get("mode") == "fps" and s.get("flying") is False for s in bb_samples)
        and max_consecutive_ungrounded(bb_samples) <= 3,
        {
            "reached": bb_reached,
            "blockedFinalY": by,
            "backedOutLast": [round(v, 3) for v in pb_xyz(bb_last)],
            "backedOutFinal": [bbx, bby, bbz],
            "sampleCount": len(bb_samples),
            "ungroundedSamples": sum(1 for s in bb_samples if s.get("grounded") is not True),
        },
    )
    bg_report["boulder"] = {
        "stalled": b_stalled,
        "blockedFinal": [bx, by, bz],
        "backedOut": {"reached": bb_reached, "final": [bbx, bby, bbz]},
    }
    log(f"   boulder: stalled={b_stalled} blocked=({bx:.2f},{by:.2f},z={bz:.3f}) backedOut=({bbx:.2f},{bby:.2f})")

    # Playable north bound clamp: walk north from (7.1, 86.5) -> clamps at y = 88.95 +/- 0.08
    teleport_ground_player(page, [7.1, 86.5, 0.0], 0.0)
    nb_stalled, nb_last, nb_samples = walk_until_stall(page, "KeyW", timeout_s=45.0, stall_s=5.0)
    nbx, nby, nbz = pb_xyz(nb_last)
    results.check(
        "s2m3_bgate_bounds:north_playable_clamp_at_88_95",
        nb_stalled is True
        and abs(nby - 88.95) <= 0.08
        and abs(nbx - 7.1) <= 0.30
        and nb_last.get("grounded") is True
        and walk_samples_grounded_fps(nb_samples),
        {"stalled": nb_stalled, "final": [nbx, nby, nbz], "sampleCount": len(nb_samples)},
    )
    bg_report["northBoundClamp"] = {"stalled": nb_stalled, "final": [nbx, nby, nbz]}
    log(f"   north bound clamp: stalled={nb_stalled} final=({nbx:.2f},{nby:.3f},z={nbz:.3f})")
    module3_report["backGate"] = bg_report

    # ---------- Out-of-bounds independent baked proxy checks ----------
    log("\n=== Stage 2 Module 3: Back Gate & Easel Baked Proxy Checks ===")
    proxy_report: dict[str, Any] = {}
    proxy_xgate = page.evaluate(step_js, {"from": [0.0, 90.8, 0.05], "to": [0.0, 93.0, 0.05]})
    proxy_motor = page.evaluate(step_js, {"from": [3.92, 90.8, 0.05], "to": [3.92, 93.0, 0.05]})
    proxy_booth = page.evaluate(step_js, {"from": [12.25, 93.4, 0.05], "to": [12.25, 90.5, 0.05]})
    results.check("s2m3_proxy:xgate_blocks", blocked_step_ok(proxy_xgate), proxy_xgate)
    results.check("s2m3_proxy:motor_blocks", blocked_step_ok(proxy_motor), proxy_motor)
    results.check("s2m3_proxy:booth_blocks", blocked_step_ok(proxy_booth), proxy_booth)
    proxy_report["xgate"] = proxy_xgate
    proxy_report["motor"] = proxy_motor
    proxy_report["booth"] = proxy_booth

    turn_xs = [4.65, 5.73, 6.81, 7.89, 8.97]
    turn_results = {}
    for i, tx in enumerate(turn_xs):
        res = page.evaluate(step_js, {"from": [tx, 90.6, 0.05], "to": [tx, 93.2, 0.05]})
        turn_results[f"turn_{i}"] = res
    results.check(
        "s2m3_proxy:all_5_turnstiles_block",
        all(blocked_step_ok(r) for r in turn_results.values()),
        turn_results,
    )
    proxy_report["turnstiles"] = turn_results

    lane_xs = [5.19, 6.27, 7.35, 8.43]
    lane_results = {}
    for i, lx in enumerate(lane_xs):
        res = page.evaluate(step_js, {"from": [lx, 90.6, 0.05], "to": [lx, 93.2, 0.05]})
        lane_results[f"lane_{i}"] = res
    results.check(
        "s2m3_proxy:all_4_pedestrian_lanes_clear",
        all(clear_step_ok(r) for r in lane_results.values()),
        lane_results,
    )
    proxy_report["lanes"] = lane_results

    # EASEL_X = 77.82, EASEL_YS = (11.4, 14.2, 16.4, 22.3) from backgate_corridor_modules.py
    easel_ys = [11.4, 14.2, 16.4, 22.3]
    easel_results = {}
    for i, ey in enumerate(easel_ys):
        res = page.evaluate(step_js, {"from": [76.5, ey, 0.05], "to": [79.0, ey, 0.05]})
        easel_results[f"easel_{i}"] = res
    results.check(
        "s2m3_proxy:all_4_easels_block",
        all(blocked_step_ok(r) for r in easel_results.values()),
        easel_results,
    )
    proxy_report["easels"] = easel_results
    module3_report["proxies"] = proxy_report
    report["s2m3_module3"] = module3_report

    # Leave the player back at spawn, morning, first-person, grounded for later sections.
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
        }"""
    )
    wait_frames(page, 5)


WALK_CLOCK_INSTALL_JS = """(stepMs) => {
  if (window.__s2m4VirtualClock) return { ok: false, reason: "already-installed" };
  const realNow = performance.now.bind(performance);
  const state = { installed: true, stepMs, realNow, virtual: realNow(), rafId: null };
  window.__s2m4VirtualClock = state;
  performance.now = () => state.virtual;
  const tick = () => {
    if (!state.installed) return;
    state.virtual += state.stepMs;
    state.rafId = requestAnimationFrame(tick);
  };
  state.rafId = requestAnimationFrame(tick);
  return { ok: true, stepMs, virtual: state.virtual };
}"""

WALK_CLOCK_RESTORE_JS = """() => {
  const state = window.__s2m4VirtualClock;
  if (!state) return { ok: false, reason: "not-installed" };
  state.installed = false;
  if (state.rafId != null) cancelAnimationFrame(state.rafId);
  performance.now = state.realNow;
  delete window.__s2m4VirtualClock;
  return { ok: true, cleared: !window.__s2m4VirtualClock };
}"""


def install_walk_clock(page: Any, step_ms: float = 80.0) -> dict[str, Any]:
    """Replace window.performance.now with a fixed-step clock advanced once per rAF.

    Under headless SwiftShader the render loop drops to ~3-4 fps, so Babylon's
    per-frame delta hits the 0.34 s clamp and the player jumps 1.904 m per frame,
    overshooting the 1.266 m stair landing past its open west edge. A fixed 80 ms
    simulated step per rendered frame (0.448 m at WALK_SPEED 5.6 m/s, split into
    three 0.0267 s substeps) keeps genuine FPS movement physics while removing
    the low-fps frame-spike artifact. Always pair with restore_walk_clock()."""
    return page.evaluate(WALK_CLOCK_INSTALL_JS, step_ms)


def restore_walk_clock(page: Any) -> dict[str, Any]:
    return page.evaluate(WALK_CLOCK_RESTORE_JS)


STAGE2_M4_SHOTS: list[tuple[str, list[float], list[float]]] = [
    ("v2_s2m4_web_pavilion_detail.png", [89.8, -42.6, 2.35], [91.2, -29.0, 2.05]),
    ("v2_s2m4_web_rostrum_canopy.png", [-74.0, -21.5, 3.40], [-96.5, -10.5, 4.80]),
    ("v2_s2m4_web_rostrum_truss.png", [-88.6, -18.2, 4.65], [-94.2, -13.2, 5.75]),
    ("v2_s2m4_web_flagpole_dais.png", [-49.6, -48.6, 2.35], [-59.0, -52.5, 2.15]),
    ("v2_s2m4_web_rostrum_bleachers.png", [-80.5, 21.0, 4.20], [-99.5, 4.5, 2.70]),
]


def run_stage2_module4(page: Any, results: Results, report: dict[str, Any]) -> None:
    """Stage 2 Module 4: Deer Garden Pavilion plinth/piers/benches/walkway, Gull-Wing
    Rostrum canopy/stairs/glass guardrail/bleachers, Flagpole dais/poles and dusk
    living-world survival."""
    log("\n=== Stage 2 Module 4: WebGL Close-Up Screenshots ===")
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          if (d.getActiveInterior()) d.exitInterior();
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
          d.setHudVisible(true);
        }"""
    )
    wait_frames(page, 5)
    module4_report: dict[str, Any] = {}
    step_js = "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)"

    def clear_step_ok(step: Any) -> bool:
        return (
            isinstance(step, dict)
            and step.get("blocked") is False
            and abs(float(step.get("actualDistance", -9)) - float(step.get("requestedDistance", 0))) <= 0.02
        )

    def blocked_step_ok(step: Any) -> bool:
        return isinstance(step, dict) and step.get("blocked") is True

    # ---------- 5 WebGL close-up screenshots (PAVILION_ROSTRUM_VIEWS) ----------
    web_shots: dict[str, Any] = {}
    for filename, pos, target in STAGE2_M4_SHOTS:
        web_shots[filename] = capture_screenshot(page, results, filename, pos, target, frames=8)
    module4_report["webShots"] = web_shots

    reset_result = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          const viewpointOk = d.setViewpoint('spawn');
          d.setHudVisible(true);
          return {
            viewpointOk,
            flying: d.isFlying(),
            perspective: d.getPerspective(),
            active: d.getActiveInterior(),
            mood: d.getMood(),
            hudVisible: d.getStats().hudVisible,
          };
        }"""
    )
    wait_frames(page, 5)
    after_reset = get_state(page)
    results.check(
        "s2m4:shots_camera_mood_reset_to_fps_spawn",
        reset_result.get("viewpointOk") is True
        and reset_result.get("flying") is False
        and reset_result.get("perspective") == "first"
        and reset_result.get("active") is None
        and reset_result.get("mood") == "morning"
        and reset_result.get("hudVisible") is True
        and after_reset["stats"].get("mode") == "fps"
        and after_reset["flying"] is False
        and after_reset["stats"].get("packageName") == "campus_exterior.glb"
        and after_reset["mood"] == "morning"
        and after_reset["stats"].get("hudVisible") is True,
        {"reset": reset_result, "after": stats_subset(after_reset["stats"])},
    )

    # ---------- Deer Garden Pavilion & Walkway ----------
    log("\n=== Stage 2 Module 4: Deer Garden Pavilion & Walkway ===")
    pav_report: dict[str, Any] = {}

    pav_south_clear = page.evaluate(step_js, {"from": [91.2, -32.5, 0.05], "to": [91.2, -28.0, 0.05]})
    pav_north_clear = page.evaluate(step_js, {"from": [91.2, -28.0, 0.16], "to": [91.2, -25.0, 0.16]})
    results.check("s2m4_pavilion:south_center_opening_clear", clear_step_ok(pav_south_clear), pav_south_clear)
    results.check("s2m4_pavilion:north_center_opening_clear", clear_step_ok(pav_north_clear), pav_north_clear)
    pav_report["southClear"] = pav_south_clear
    pav_report["northClear"] = pav_north_clear

    # Real FPS walk onto the single-tier 0.16 m granite plinth from the south.
    page.evaluate("() => window.__campusDebug.resetCheckins()")
    pav_start = teleport_ground_player(page, [91.2, -32.5, 0.0], 0.0)
    pav_reached, pav_last, pav_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -29.2,
        timeout_s=45.0,
        poll_ms=40,
    )
    px, py, pz = pb_xyz(pav_last)
    p_zs = [float(s["z"]) for s in pav_samples]
    # Allow <= 0.015 m micro-drop across the curved walkway's real 7 mm proud granite curb (0.072 -> 0.065).
    p_monotonic = all(b >= a - 0.015 for a, b in zip(p_zs, p_zs[1:]))
    wait_frames(page, 6)
    pav_checkin_walk = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m4_pavilion:walk_south_to_plinth_grounded",
        pav_reached is True
        and -30.2 <= py <= -25.9
        and abs(px - 91.2) <= 0.25
        and abs(pz - 0.16) <= 0.03
        and max(p_zs, default=0.0) >= 0.15
        and p_monotonic
        and pav_last.get("grounded") is True
        and pav_last.get("mode") == "fps"
        and pav_last.get("flying") is False
        and walk_samples_grounded_fps(pav_samples)
        and all(abs(float(s["x"]) - 91.2) <= 0.30 for s in pav_samples),
        {
            "start": pav_start.get("playerBlender"),
            "reached": pav_reached,
            "final": [round(px, 3), round(py, 3), round(pz, 3)],
            "zLevels": [round(v, 3) for v in p_zs],
            "sampleCount": len(pav_samples),
        },
    )
    results.check(
        "s2m4_pavilion:checkin_deer_garden_by_walk",
        pav_checkin_walk.get("total") == 10
        and "deer_garden" in (pav_checkin_walk.get("visited") or []),
        pav_checkin_walk,
    )
    pav_report["walkToPlinth"] = {
        "start": pav_start.get("playerBlender"),
        "reached": pav_reached,
        "final": [round(px, 3), round(py, 3), round(pz, 3)],
        "zLevels": [round(v, 3) for v in p_zs],
        "samples": len(pav_samples),
    }
    pav_report["checkinWalk"] = pav_checkin_walk

    # Real FPS north exit sightline (y=-28.0 -> -25.0) off the plinth.
    pav_exit_start = teleport_ground_player(page, [91.2, -28.0, 0.2], 0.0)
    pav_exit_reached, pav_exit_last, pav_exit_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -24.5,
        timeout_s=45.0,
        poll_ms=40,
    )
    wait_frames(page, 4)
    pav_exit_settled = read_player(page)
    ex, ey, ez = pb_xyz(pav_exit_settled)
    results.check(
        "s2m4_pavilion:walk_north_exit_grounded",
        pav_exit_reached is True
        and ey >= -24.5
        and abs(ex - 91.2) <= 0.30
        and abs(ez) <= 0.06
        and pav_exit_settled.get("grounded") is True
        and pav_exit_settled.get("mode") == "fps"
        and pav_exit_settled.get("flying") is False
        and len(pav_exit_samples) >= 2
        and all(s.get("mode") == "fps" and s.get("flying") is False for s in pav_exit_samples),
        {
            "start": pav_exit_start.get("playerBlender"),
            "reached": pav_exit_reached,
            "last": [round(v, 3) for v in pb_xyz(pav_exit_last)],
            "settled": [round(ex, 3), round(ey, 3), round(ez, 3)],
            "sampleCount": len(pav_exit_samples),
        },
    )
    pav_report["northExit"] = {
        "start": pav_exit_start.get("playerBlender"),
        "reached": pav_exit_reached,
        "settled": [round(ex, 3), round(ey, 3), round(ez, 3)],
        "samples": len(pav_exit_samples),
    }

    # Teleport check-in trigger on the Deer Garden meadow center (90.0, -32.0).
    page.evaluate("() => window.__campusDebug.resetCheckins()")
    teleport_ground_player(page, [90.0, -32.0, 0.0], 0.0)
    wait_frames(page, 6)
    pav_checkin_tp = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m4_pavilion:checkin_deer_garden_by_teleport",
        pav_checkin_tp.get("total") == 10
        and "deer_garden" in (pav_checkin_tp.get("visited") or []),
        pav_checkin_tp,
    )
    pav_report["checkinTeleport"] = pav_checkin_tp

    # Pier & bench collision stops (pier collars 0.62 m; benches x=89.22..89.68 & 92.72..93.18).
    pav_pier_nw = page.evaluate(step_js, {"from": [90.4, -26.25, 0.16], "to": [88.9, -26.25, 0.16]})
    pav_pier_ne = page.evaluate(step_js, {"from": [91.9, -26.25, 0.16], "to": [93.8, -26.25, 0.16]})
    pier_nw_final = (pav_pier_nw.get("final") if isinstance(pav_pier_nw, dict) else None) or [0.0, 0.0, 0.0]
    pier_ne_final = (pav_pier_ne.get("final") if isinstance(pav_pier_ne, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_pavilion:piers_block",
        blocked_step_ok(pav_pier_nw)
        and float(pier_nw_final[0]) > 89.76
        and blocked_step_ok(pav_pier_ne)
        and float(pier_ne_final[0]) < 92.64,
        {"nw": pav_pier_nw, "ne": pav_pier_ne},
    )
    pav_bench_w = page.evaluate(step_js, {"from": [91.2, -28.0, 0.16], "to": [88.6, -28.0, 0.16]})
    pav_bench_e = page.evaluate(step_js, {"from": [91.2, -28.0, 0.16], "to": [93.8, -28.0, 0.16]})
    bench_w_final = (pav_bench_w.get("final") if isinstance(pav_bench_w, dict) else None) or [0.0, 0.0, 0.0]
    bench_e_final = (pav_bench_e.get("final") if isinstance(pav_bench_e, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_pavilion:benches_block",
        blocked_step_ok(pav_bench_w)
        and float(bench_w_final[0]) > 89.0
        and blocked_step_ok(pav_bench_e)
        and float(bench_e_final[0]) < 93.4,
        {"west": pav_bench_w, "east": pav_bench_e},
    )
    pav_report["collisions"] = {
        "pierNW": pav_pier_nw,
        "pierNE": pav_pier_ne,
        "benchWest": pav_bench_w,
        "benchEast": pav_bench_e,
    }
    module4_report["pavilion"] = pav_report

    # ---------- Gull-Wing Rostrum Stairs, Terrace, Glass Rail & Bleachers ----------
    log("\n=== Stage 2 Module 4: Rostrum Stairs, Terrace, Glass Rail & Bleachers ===")
    ros_report: dict[str, Any] = {"stairs": {}, "bleachers": {}}

    # 18-step flanking stairs (riser 0.1897 m) from the apron (z=0.925) to terrace z=4.34.
    # The landing x in [-100.40, -99.134] has an open west edge, so under headless
    # SwiftShader (~3-4 fps real, 0.34 s delta clamp = 1.904 m/frame) a raw frame can
    # jump clean over it. Drive these two FPS walks with a fixed 80 ms simulated frame
    # step (0.448 m/frame, 3 substeps of 0.0267 s) so stopping is deterministic.
    for side, sy in (("north", -2.1), ("south", -21.9)):
        clock_inst = install_walk_clock(page, 80.0)
        try:
            st = teleport_ground_player(page, [-92.6, sy, 0.93], 270.0)
            reached, last, samples = run_sampled_walk(
                page,
                "KeyW",
                lambda s: pb_xyz(s)[0] <= -98.95,
                timeout_s=60.0,
                poll_ms=30,
            )
        finally:
            clock_restored = restore_walk_clock(page)
        wait_frames(page, 4)
        settled_stairs = read_player(page)
        fx, fy, fz = pb_xyz(last)
        zs = [float(s["z"]) for s in samples]
        max_drift = max((abs(float(s["y"]) - sy) for s in samples), default=99.0)
        start_z = float((st.get("playerBlender") or [0.0, 0.0, 0.0])[2])
        results.check(
            f"s2m4_rostrum:stairs_{side}_walk_up_grounded",
            reached is True
            and -100.7 <= fx <= -98.9
            and abs(fy - sy) <= 0.25
            and max_drift <= 0.25
            and abs(fz - 4.34) <= 0.12
            and abs(start_z - 0.925) <= 0.06
            and last.get("grounded") is True
            and last.get("mode") == "fps"
            and last.get("flying") is False
            and walk_samples_grounded_fps(samples)
            and min(zs, default=99.0) <= 1.05
            and max(zs, default=0.0) >= 4.20
            and clock_inst.get("ok") is True
            and clock_restored.get("ok") is True
            and clock_restored.get("cleared") is True,
            {
                "start": st.get("playerBlender"),
                "reached": reached,
                "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
                "maxLateralDrift": round(max_drift, 4),
                "zMin": round(min(zs, default=0.0), 3),
                "zMax": round(max(zs, default=0.0), 3),
                "sampleCount": len(samples),
                "xSteps": [round(float(samples[i + 1]["x"]) - float(samples[i]["x"]), 3) for i in range(min(3, len(samples) - 1))],
                "simulatedStepMs": 80.0,
                "clockInstalled": clock_inst.get("ok"),
                "clockRestored": clock_restored.get("ok"),
                "settledGrounded": settled_stairs.get("grounded"),
                "settledMode": settled_stairs.get("mode"),
            },
        )
        ros_report["stairs"][side] = {
            "start": st.get("playerBlender"),
            "reached": reached,
            "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
            "samples": len(samples),
            "zMin": round(min(zs, default=0.0), 3),
            "zMax": round(max(zs, default=0.0), 3),
            "simulatedStepMs": 80.0,
            "clockInstalled": clock_inst.get("ok"),
            "clockRestored": clock_restored.get("ok"),
        }
        log(f"   stairs {side}: reached={reached} final=({fx:.2f},{fy:.2f},z={fz:.3f}) samples={len(samples)}")

    # Terrace column collision (COLLIDE_ROSTRUM_COLUMNS at x=-93.60, y=-12.0, deck z=4.34).
    ros_col = page.evaluate(step_js, {"from": [-93.60, -14.2, 4.36], "to": [-93.60, -10.5, 4.36]})
    col_final = (ros_col.get("final") if isinstance(ros_col, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_rostrum:columns_block_on_deck",
        blocked_step_ok(ros_col)
        and abs(float(col_final[0]) + 93.60) <= 0.10
        and float(col_final[1]) <= -12.24,
        ros_col,
    )
    ros_report["columnsOnDeck"] = ros_col

    # East frameless glass guardrail blocks stepping east off the terrace edge.
    # Clear-y test south of the desk collider (glass E proxy x=-93.14..-93.06, y=-21.05..-2.95).
    ros_glass = page.evaluate(step_js, {"from": [-96.5, -19.0, 4.36], "to": [-91.5, -19.0, 4.36]})
    glass_final = (ros_glass.get("final") if isinstance(ros_glass, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_rostrum:glass_east_blocks_step_off",
        blocked_step_ok(ros_glass)
        and -93.95 <= float(glass_final[0]) <= -93.14
        and abs(float(glass_final[1]) + 19.0) <= 0.10,
        ros_glass,
    )
    ros_report["glassEast"] = ros_glass
    ros_glass_mid = page.evaluate(step_js, {"from": [-95.0, -12.0, 4.36], "to": [-91.5, -12.0, 4.36]})
    glass_mid_final = (ros_glass_mid.get("final") if isinstance(ros_glass_mid, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_rostrum:glass_east_blocks_midline_coords",
        blocked_step_ok(ros_glass_mid) and float(glass_mid_final[0]) <= -93.2,
        {
            "note": "The literal midline start lies inside the rostrum desk collider; the clear-y -19.0 check isolates the glass proxy.",
            "step": ros_glass_mid,
        },
    )
    ros_report["glassMidlineExact"] = ros_glass_mid

    # 6-tier multi-tone bleachers (riser 0.34 m) from the apron west to the upper concourse z=2.94.
    for side, by in (("north", 5.8), ("south", -29.8)):
        st = teleport_ground_player(page, [-92.6, by, 0.93], 270.0)
        reached, last, samples = run_sampled_walk(
            page,
            "KeyW",
            lambda s: pb_xyz(s)[0] <= -99.9,
            timeout_s=60.0,
            poll_ms=40,
        )
        fx, fy, fz = pb_xyz(last)
        zs = [float(s["z"]) for s in samples]
        max_drift = max((abs(float(s["y"]) - by) for s in samples), default=99.0)
        start_z = float((st.get("playerBlender") or [0.0, 0.0, 0.0])[2])
        results.check(
            f"s2m4_rostrum:bleachers_{side}_walk_up_grounded",
            reached is True
            and -101.55 <= fx <= -99.9
            and abs(fy - by) <= 0.25
            and max_drift <= 0.25
            and abs(fz - 2.94) <= 0.12
            and abs(start_z - 0.925) <= 0.06
            and last.get("grounded") is True
            and last.get("mode") == "fps"
            and last.get("flying") is False
            and walk_samples_grounded_fps(samples)
            and min(zs, default=99.0) <= 1.0
            and max(zs, default=0.0) >= 2.85,
            {
                "start": st.get("playerBlender"),
                "reached": reached,
                "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
                "maxLateralDrift": round(max_drift, 4),
                "zMin": round(min(zs, default=0.0), 3),
                "zMax": round(max(zs, default=0.0), 3),
                "sampleCount": len(samples),
            },
        )
        ros_report["bleachers"][side] = {
            "start": st.get("playerBlender"),
            "reached": reached,
            "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
            "samples": len(samples),
            "zMin": round(min(zs, default=0.0), 3),
            "zMax": round(max(zs, default=0.0), 3),
        }
        log(f"   bleachers {side}: reached={reached} final=({fx:.2f},{fy:.2f},z={fz:.3f}) samples={len(samples)}")

    # Rear concourse safety fence blocks stepping west off tier 5.
    ros_rail_s = page.evaluate(step_js, {"from": [-100.2, -29.8, 2.96], "to": [-103.0, -29.8, 2.96]})
    ros_rail_n = page.evaluate(step_js, {"from": [-100.2, 5.8, 2.96], "to": [-103.0, 5.8, 2.96]})
    rail_s_final = (ros_rail_s.get("final") if isinstance(ros_rail_s, dict) else None) or [0.0, 0.0, 0.0]
    rail_n_final = (ros_rail_n.get("final") if isinstance(ros_rail_n, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_rostrum:rear_rail_blocks_west",
        blocked_step_ok(ros_rail_s)
        and float(rail_s_final[0]) > -101.6
        and blocked_step_ok(ros_rail_n)
        and float(rail_n_final[0]) > -101.6,
        {"south": ros_rail_s, "north": ros_rail_n},
    )
    ros_report["rearRail"] = {"south": ros_rail_s, "north": ros_rail_n}
    module4_report["rostrum"] = ros_report

    # ---------- Flagpole Ceremonial Platform & Check-In ----------
    log("\n=== Stage 2 Module 4: Flagpole Ceremonial Platform & Check-In ===")
    flag_report: dict[str, Any] = {}

    # Three dais tier heights: 1.125 / 1.35 / 1.63 m (0.90 + 0.225 / +0.450 / +0.730).
    tier_probes = [
        ("L1", [-57.6, -54.65, 1.0], 1.125),
        ("L2", [-57.6, -54.38, 1.15], 1.35),
        ("L3", [-57.6, -53.0, 1.45], 1.63),
    ]
    tier_states: dict[str, Any] = {}
    tier_ok = True
    for tag, pos, expected in tier_probes:
        st = teleport_ground_player(page, pos, 0.0)
        pz_tier = float((st.get("playerBlender") or [0.0, 0.0, 0.0])[2])
        tier_states[tag] = {
            "pos": pos,
            "player": st.get("playerBlender"),
            "expected": expected,
            "grounded": st.get("grounded"),
        }
        if abs(pz_tier - expected) > 0.03 or st.get("grounded") is not True:
            tier_ok = False
    results.check("s2m4_flag_dais:tier_heights_1125_135_163", tier_ok, tier_states)
    flag_report["tierProbes"] = tier_states

    # Real FPS walk from the open north/field side onto all 3 dais levels without jumping.
    page.evaluate("() => window.__campusDebug.resetCheckins()")
    flag_start = teleport_ground_player(page, [-57.6, -48.5, 0.95], 180.0)
    flag_reached, flag_last, flag_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] <= -52.0,
        timeout_s=45.0,
        poll_ms=40,
    )
    fx, fy, fz = pb_xyz(flag_last)
    f_zs = [float(s["z"]) for s in flag_samples]
    wait_frames(page, 4)
    flag_checkin = page.evaluate("() => window.__campusDebug.getCheckinState()")
    results.check(
        "s2m4_flag_dais:north_entry_walk_up_3_levels_grounded",
        flag_reached is True
        and -53.75 <= fy <= -51.9
        and abs(fx + 57.6) <= 0.25
        and abs(fz - 1.63) <= 0.06
        and max(f_zs, default=0.0) >= 1.60
        and min(f_zs, default=99.0) <= 1.0
        and flag_last.get("grounded") is True
        and flag_last.get("mode") == "fps"
        and flag_last.get("flying") is False
        and walk_samples_grounded_fps(flag_samples),
        {
            "start": flag_start.get("playerBlender"),
            "reached": flag_reached,
            "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
            "zLevels": [round(v, 3) for v in f_zs],
            "sampleCount": len(flag_samples),
        },
    )
    results.check(
        "s2m4_flag_dais:checkin_flag_terrace_by_walk",
        flag_checkin.get("total") == 10
        and "flag_terrace" in (flag_checkin.get("visited") or []),
        flag_checkin,
    )
    flag_report["northEntry"] = {
        "start": flag_start.get("playerBlender"),
        "reached": flag_reached,
        "final": [round(fx, 3), round(fy, 3), round(fz, 3)],
        "zLevels": [round(v, 3) for v in f_zs],
        "samples": len(flag_samples),
    }
    flag_report["checkin"] = flag_checkin

    # Reverse back north off the top tier to the field-side ground (z ~= 0.93-0.95).
    flag_exit_start = teleport_ground_player(page, [-57.6, -52.6, 1.65], 0.0)
    flag_exit_reached, flag_exit_last, flag_exit_samples = run_sampled_walk(
        page,
        "KeyW",
        lambda st: pb_xyz(st)[1] >= -49.0,
        timeout_s=45.0,
        poll_ms=40,
    )
    wait_frames(page, 4)
    flag_exit_settled = read_player(page)
    ex, ey, ez = pb_xyz(flag_exit_settled)
    results.check(
        "s2m4_flag_dais:north_exit_walk_down_to_ground",
        flag_exit_reached is True
        and ey >= -49.0
        and abs(ex + 57.6) <= 0.25
        and 0.85 <= ez <= 1.0
        and flag_exit_settled.get("grounded") is True
        and flag_exit_settled.get("mode") == "fps"
        and flag_exit_settled.get("flying") is False
        and len(flag_exit_samples) >= 2
        and all(s.get("mode") == "fps" and s.get("flying") is False for s in flag_exit_samples),
        {
            "start": flag_exit_start.get("playerBlender"),
            "reached": flag_exit_reached,
            "last": [round(v, 3) for v in pb_xyz(flag_exit_last)],
            "settled": [round(ex, 3), round(ey, 3), round(ez, 3)],
            "sampleCount": len(flag_exit_samples),
            "ungroundedSamples": sum(1 for s in flag_exit_samples if s.get("grounded") is not True),
        },
    )
    flag_report["northExit"] = {
        "start": flag_exit_start.get("playerBlender"),
        "reached": flag_exit_reached,
        "settled": [round(ex, 3), round(ey, 3), round(ez, 3)],
        "samples": len(flag_exit_samples),
    }

    # South approach at x=-57.6 from y=-56 is intentionally stopped by the ceremonial parapet;
    # depending on step contact timing the player's capsule (r=0.36) rests on Step 1 (1.125) or Step 2 (1.35).
    flag_south_start = teleport_ground_player(page, [-57.6, -56.0, 0.95], 0.0)
    s_stalled, s_last, s_samples = walk_until_stall(page, "KeyW", timeout_s=25.0, stall_s=4.0)
    sx, sy, sz = pb_xyz(s_last)
    results.check(
        "s2m4_flag_dais:south_parapet_blocks_direct_approach",
        s_stalled is True
        and -54.75 <= sy <= -54.0
        and 1.08 <= sz <= 1.40
        and s_last.get("grounded") is True
        and s_last.get("mode") == "fps"
        and s_last.get("flying") is False
        and all(s.get("flying") is False and s.get("mode") == "fps" for s in s_samples),
        {
            "note": "South face is enclosed by COLLIDE_PROXY_FLAG_PARAPET + corner bollards; the open walkable entrance is from the north/field side.",
            "start": flag_south_start.get("playerBlender"),
            "stalled": s_stalled,
            "final": [round(sx, 3), round(sy, 3), round(sz, 3)],
            "sampleCount": len(s_samples),
        },
    )
    flag_report["southParapetApproach"] = {
        "start": flag_south_start.get("playerBlender"),
        "stalled": s_stalled,
        "final": [round(sx, 3), round(sy, 3), round(sz, 3)],
        "samples": len(s_samples),
    }

    # Center flagpole collider blocks walking north straight into (-59.0, -52.5).
    flag_pole = page.evaluate(step_js, {"from": [-59.0, -53.4, 1.65], "to": [-59.0, -51.4, 1.65]})
    pole_final = (flag_pole.get("final") if isinstance(flag_pole, dict) else None) or [0.0, 0.0, 0.0]
    results.check(
        "s2m4_flag_dais:center_pole_blocks_northbound_step",
        blocked_step_ok(flag_pole)
        and abs(float(pole_final[0]) + 59.0) <= 0.10
        and float(pole_final[1]) <= -52.68,
        flag_pole,
    )
    flag_report["centerPoleStep"] = flag_pole
    module4_report["flagDais"] = flag_report

    # ---------- Living World Dusk Survival ----------
    log("\n=== Stage 2 Module 4: Living World Dusk Survival ===")
    dusk_before = page.evaluate(
        "() => ({ errors: window.__campusDebug.getErrorCount(), mood: window.__campusDebug.getMood() })"
    )
    dusk_ret = page.evaluate("() => window.__campusDebug.setMood('dusk')")
    wait_frames(page, 4)
    dusk_after = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          const s = d.getStats();
          return {
            mood: d.getMood(),
            statsMood: s.mood,
            errorCount: d.getErrorCount(),
            errors: d.getErrors(),
            active: d.getActiveInterior(),
            packageName: s.packageName,
            mode: s.mode,
          };
        }"""
    )
    results.check(
        "s2m4_livingWorld:dusk_mood_applies_cleanly",
        dusk_ret == "dusk"
        and dusk_before.get("mood") == "morning"
        and dusk_after.get("mood") == "dusk"
        and dusk_after.get("statsMood") == "dusk"
        and dusk_after.get("errorCount") == 0
        and dusk_after.get("errors") == []
        and dusk_after.get("active") is None
        and dusk_after.get("packageName") == "campus_exterior.glb"
        and dusk_after.get("mode") == "fps",
        {"setMoodReturn": dusk_ret, "before": dusk_before, "after": dusk_after},
    )
    restore_result = page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          const viewpointOk = d.setViewpoint('spawn');
          d.setHudVisible(true);
          return {
            viewpointOk,
            mood: d.getMood(),
            flying: d.isFlying(),
            perspective: d.getPerspective(),
            hudVisible: d.getStats().hudVisible,
            errorCount: d.getErrorCount(),
          };
        }"""
    )
    wait_frames(page, 5)
    restored = get_state(page)
    results.check(
        "s2m4_livingWorld:restored_morning_fps_spawn",
        restore_result.get("viewpointOk") is True
        and restore_result.get("mood") == "morning"
        and restored["mood"] == "morning"
        and restored["stats"].get("mood") == "morning"
        and restored["stats"].get("mode") == "fps"
        and restored["stats"].get("flying") is False
        and restored["stats"].get("perspective") == "first"
        and restored["stats"].get("hudVisible") is True
        and restored["active"] is None
        and restored["stats"].get("packageName") == "campus_exterior.glb"
        and restored["errorCount"] == 0,
        {"restore": restore_result, "after": stats_subset(restored["stats"])},
    )
    module4_report["livingWorld"] = {"dusk": dusk_after, "restore": restore_result}
    report["s2m4_module4"] = module4_report

    # Leave the player back at spawn, morning, first-person, grounded for later sections.
    page.evaluate(
        """() => {
          const d = window.__campusDebug;
          d.setMood('morning');
          d.setFlying(false);
          d.setPerspective('first');
          d.setViewpoint('spawn');
          d.setHudVisible(true);
        }"""
    )
    wait_frames(page, 5)


def run_gameplay_and_exterior_shots(page: Any, probe: PageProbe, results: Results, report: dict[str, Any]) -> None:
    log("\n=== A6/A7 Exterior V2 Screenshots ===")
    page.evaluate("() => window.__campusDebug.setViewpoint('spawn')")
    wait_frames(page, 4)

    exterior_shots: dict[str, Any] = {}
    # Spawn plaza looking north: trees, double-arm charcoal lamps, benches, planters.
    exterior_shots["v2_spawn_trees_lamps.png"] = capture_screenshot(
        page, results, "v2_spawn_trees_lamps.png", [13.5, -83.0, 1.7], [13.5, -52.0, 3.2]
    )
    # Inner bike shed: layout data has bikeSheds.inner.center = [52.5, -85.4], size [26.0, 4.6, 2.75].
    # Frame the shed centre squarely from the north apron.
    exterior_shots["v2_bike_shed_closeup.png"] = capture_screenshot(
        page, results, "v2_bike_shed_closeup.png", [52.5, -79.0, 1.55], [52.5, -85.4, 1.0]
    )
    exterior_shots["v2_deer_garden_maples.png"] = capture_screenshot(
        page, results, "v2_deer_garden_maples.png", [82.0, -40.5, 2.0], [90.0, -32.0, 1.5]
    )
    exterior_shots["v2_confucius_benches.png"] = capture_screenshot(
        page, results, "v2_confucius_benches.png", [0.8, 1.8, 1.85], [8.8, 7.6, 2.35]
    )
    exterior_shots["v2_east_pergola_benches.png"] = capture_screenshot(
        page, results, "v2_east_pergola_benches.png", [75.5, -26.0, 1.8], [79.5, 6.0, 2.0]
    )
    exterior_shots["v2_aerial_overview.png"] = capture_screenshot(
        page, results, "v2_aerial_overview.png", [40.0, -118.0, 56.0], [42.0, 8.0, 14.0]
    )
    report["v2_exterior_screenshots"] = exterior_shots

    log("\n=== A6/A7 Gameplay Regression ===")
    gameplay: dict[str, Any] = {}

    # --- 3P perspective + procedural avatar ---
    page.evaluate("() => { const d = window.__campusDebug; d.setViewpoint('spawn'); d.setPerspective('third'); }")
    wait_frames(page, 6)
    state_3p = get_state(page)
    s3 = state_3p["stats"]
    avatar_requests = [r["url"] for r in probe.all_requests if "student_avatar" in r["path"]]
    gameplay["thirdPerson"] = {
        "getPerspective": state_3p["perspective"],
        "statsPerspective": s3.get("perspective"),
        "mode": s3.get("mode"),
        "avatarSource": s3.get("avatarSource"),
        "avatarRequests": avatar_requests,
    }
    results.check("a6:perspective_third", state_3p["perspective"] == "third" and s3.get("perspective") == "third", gameplay["thirdPerson"])
    results.check("a6:third_person_mode_fps", s3.get("mode") == "fps", s3.get("mode"))
    results.check("a6:avatar_source_procedural", s3.get("avatarSource") == "procedural", s3.get("avatarSource"))
    results.check("a6:no_avatar_network_request", len(avatar_requests) == 0, avatar_requests)
    page.evaluate("() => window.__campusDebug.setPerspective('first')")
    wait_frames(page, 3)
    persp_first = page.evaluate("() => ({ p: window.__campusDebug.getPerspective(), sp: window.__campusDebug.getStats().perspective })")
    gameplay["firstPersonRestore"] = persp_first
    results.check("a6:perspective_back_to_first", persp_first["p"] == "first" and persp_first["sp"] == "first", persp_first)

    # --- Flight toggle ---
    fly_on_ret = page.evaluate("() => window.__campusDebug.setFlying(true)")
    wait_frames(page, 4)
    fly_on_state = page.evaluate("() => ({ isFlying: window.__campusDebug.isFlying(), statsFlying: window.__campusDebug.getStats().flying, mode: window.__campusDebug.getStats().mode })")
    fly_off_ret = page.evaluate("() => window.__campusDebug.setFlying(false)")
    wait_frames(page, 3)
    fly_off_state = page.evaluate("() => ({ isFlying: window.__campusDebug.isFlying(), statsFlying: window.__campusDebug.getStats().flying })")
    gameplay["flight"] = {
        "enableReturn": fly_on_ret,
        "onState": fly_on_state,
        "disableReturn": fly_off_ret,
        "offState": fly_off_state,
    }
    results.check("a6:flight_enable", fly_on_state["isFlying"] is True and fly_on_state["statsFlying"] is True, gameplay["flight"])
    results.check("a6:flight_disable", fly_off_state["isFlying"] is False and fly_off_state["statsFlying"] is False, fly_off_state)

    # --- B6 wall collision (B6_SOUTH_MAIN: centre [60,-62], size 72x16 -> south facade y=-54) ---
    collision = page.evaluate(
        "() => window.__campusDebug.testCollisionStep([60.0, -48.0, 0.0], [60.0, -60.0, 0.0])"
    )
    gameplay["b6WallCollision"] = collision
    results.check(
        "a6:b6_wall_blocks_player",
        bool(collision)
        and collision.get("blocked") is True
        and collision.get("actualDistance", 99) < collision.get("requestedDistance", 0) - 0.02,
        collision,
    )
    results.check(
        "s2m1:b6_north_wall_stops_outside",
        bool(collision)
        and isinstance(collision.get("final"), list)
        and len(collision["final"]) >= 2
        and float(collision["final"][1]) > -54.5,
        collision,
    )

    # --- Football kick & reset ---
    fb_reset = page.evaluate("() => { const d = window.__campusDebug; d.resetBall(); return d.getFootballState(); }")
    fb_place = page.evaluate(
        "() => { const d = window.__campusDebug; const ok = d.placeBallBlender([-59.0, -14.0, 1.25]); return { ok, state: d.getFootballState() }; }"
    )
    wait_frames(page, 2)
    fb_pre_kick = page.evaluate("() => window.__campusDebug.getFootballState()")
    fb_kick = page.evaluate(
        "() => { const d = window.__campusDebug; const ok = d.kickBall([0.0, 8.0, 3.0], 0.85); return { ok, state: d.getFootballState() }; }"
    )
    wait_frames(page, 8)
    fb_post_kick = page.evaluate("() => window.__campusDebug.getFootballState()")
    fb_reset_final = page.evaluate("() => { const d = window.__campusDebug; d.resetBall(); return d.getFootballState(); }")
    gameplay["football"] = {
        "afterReset": fb_reset,
        "placed": fb_place,
        "preKick": fb_pre_kick,
        "kick": fb_kick,
        "postKick": fb_post_kick,
        "finalReset": fb_reset_final,
    }
    results.check(
        "a6:football_placeBallBlender",
        fb_place.get("ok") is True
        and abs(fb_place["state"]["ballBlender"][0] - (-59.0)) < 0.05
        and abs(fb_place["state"]["ballBlender"][1] - (-14.0)) < 0.05
        and abs(fb_place["state"]["ballBlender"][2] - 1.25) < 0.1,
        fb_place,
    )
    results.check("a6:football_kickBall_returns_true", fb_kick.get("ok") is True, fb_kick)
    moved_north = fb_post_kick["ballBlender"][1] - fb_pre_kick["ballBlender"][1]
    moved_dist = (
        (fb_post_kick["ballBlender"][0] - fb_pre_kick["ballBlender"][0]) ** 2
        + (fb_post_kick["ballBlender"][1] - fb_pre_kick["ballBlender"][1]) ** 2
        + (fb_post_kick["ballBlender"][2] - fb_pre_kick["ballBlender"][2]) ** 2
    ) ** 0.5
    results.check(
        "a6:football_kick_moves_ball",
        moved_north > 0.4 and moved_dist > 0.4,
        {"movedNorth": round(moved_north, 3), "movedDist": round(moved_dist, 3), "pre": fb_pre_kick["ballBlender"], "post": fb_post_kick["ballBlender"]},
    )
    results.check(
        "a6:football_reset_returns_to_center",
        abs(fb_reset_final["ballBlender"][0] - (-59.0)) < 0.15
        and abs(fb_reset_final["ballBlender"][1] - (-12.0)) < 0.15
        and abs(fb_reset_final["ballBlender"][2] - 1.188) < 0.15
        and all(abs(v) < 1e-3 for v in fb_reset_final["velBlender"]),
        fb_reset_final,
    )

    # --- 3 moods then back to morning ---
    mood_results: dict[str, Any] = {}
    for mood in ("morning", "sunset", "dusk", "morning"):
        applied = page.evaluate("(m) => window.__campusDebug.setMood(m)", mood)
        wait_frames(page, 3)
        mood_now = page.evaluate("() => ({ mood: window.__campusDebug.getMood(), statsMood: window.__campusDebug.getStats().mood })")
        mood_results[f"{mood}_{len(mood_results)}"] = {"requested": mood, "applied": applied, **mood_now}
        results.check(
            f"a7:mood_{mood}_{len(mood_results) - 1}",
            applied == mood and mood_now["mood"] == mood and mood_now["statsMood"] == mood,
            mood_results[f"{mood}_{len(mood_results) - 1}"],
        )
    gameplay["moods"] = mood_results

    # --- Quality toggle low -> high ---
    q_low = page.evaluate("() => window.__campusDebug.setQuality('low')")
    wait_frames(page, 4)
    q_low_stats = page.evaluate("() => window.__campusDebug.getStats().quality")
    q_high = page.evaluate("() => window.__campusDebug.setQuality('high')")
    wait_frames(page, 4)
    q_high_stats = page.evaluate("() => window.__campusDebug.getStats().quality")
    gameplay["quality"] = {"lowReturn": q_low, "lowStats": q_low_stats, "highReturn": q_high, "highStats": q_high_stats}
    results.check("a7:quality_low_then_high", q_low == "low" and q_low_stats == "low" and q_high == "high" and q_high_stats == "high", gameplay["quality"])

    # --- Check-in state ---
    page.evaluate("() => { const d = window.__campusDebug; d.resetCheckins(); d.teleportPlayerBlender([2.0, -82.0, 0.0], 0); }")
    wait_frames(page, 6)
    checkin_state = page.evaluate("() => window.__campusDebug.getCheckinState()")
    player_now = page.evaluate("() => window.__campusDebug.getPlayerBlenderPos()")
    gameplay["checkins"] = {"state": checkin_state, "playerBlender": player_now}
    results.check(
        "a7:checkin_main_gate_after_reset",
        checkin_state.get("total") == 10
        and checkin_state.get("count", 0) >= 1
        and "main_gate" in checkin_state.get("visited", []),
        gameplay["checkins"],
    )

    # --- Normal-path error assertions (after all normal interactions, before any fault injection) ---
    final_state = get_state(page)
    all_normal_requests = list(probe.all_requests)
    normal_external = forbidden_request_issues(all_normal_requests, allow_interiors=True)
    gameplay["normalPath"] = {
        "consoleErrors": list(probe.console_errors),
        "pageErrors": list(probe.page_errors),
        "failedRequests": list(probe.failed_requests),
        "badResponses": list(probe.bad_responses),
        "debugErrorCount": final_state["errorCount"],
        "debugErrors": final_state["errors"],
        "totalRequests": len(all_normal_requests),
        "forbiddenIssues": normal_external,
        "finalStatsSubset": stats_subset(final_state["stats"]),
    }
    results.check("a7:normal_console_errors_empty", probe.console_errors == [], probe.console_errors)
    results.check("a7:normal_page_errors_empty", probe.page_errors == [], probe.page_errors)
    results.check("a7:normal_debug_error_count_zero", final_state["errorCount"] == 0, {"errors": final_state["errors"]})
    results.check("a7:normal_failed_requests_empty", probe.failed_requests == [], probe.failed_requests)
    results.check("a7:normal_bad_responses_empty", probe.bad_responses == [], probe.bad_responses)
    results.check("a7:normal_no_forbidden_or_external_requests", len(normal_external) == 0, normal_external)
    report["a6_a7_gameplay"] = gameplay


def run_fault_injection(browser: Any, base_url: str, results: Results, report: dict[str, Any]) -> None:
    log("\n=== A4 Fault Injection / Race Conditions (clean page) ===")
    ctx, page, probe = open_game(browser, base_url + "/")
    report_fault: dict[str, Any] = {}
    try:
        # ---- Race test: slow canteen vs gym ----
        probe.requests.clear()

        def delay_canteen(route: Any) -> None:
            time.sleep(0.8)
            try:
                route.continue_()
            except Exception:
                pass

        page.route("**/models/interiors/canteen.glb", delay_canteen)
        race = None
        try:
            race = page.evaluate(RACE_JS)
        except PlaywrightError as exc:
            race = {"exception": str(exc)}
        finally:
            page.unroute("**/models/interiors/canteen.glb")
        race_paths = [r["path"] for r in probe.requests]
        report_fault["race"] = {"result": race, "requestPaths": race_paths}
        log("race result: " + json.dumps(race, ensure_ascii=False))
        results.check("a4_race:no_exception", isinstance(race, dict) and "exception" not in race, race)
        if isinstance(race, dict) and "exception" not in race:
            results.check("a4_race:enter_sync_accepted", race.get("accepted") is True, race.get("accepted"))
            results.check("a4_race:canteen_requested_and_delayed", "/models/interiors/canteen.glb" in race_paths, race_paths)
            results.check("a4_race:gym_enter_async_true", race.get("gymOk") is True, race.get("gymOk"))
            results.check(
                "a4_race:final_active_is_gym",
                race.get("active") == "gym" and race.get("packageName") == "interiors/gym.glb",
                {"active": race.get("active"), "packageName": race.get("packageName")},
            )
            results.check(
                "a4_race:state_clean_after_stale_discard",
                race.get("loadState", {}).get("pending") is None
                and race.get("loadState", {}).get("error") is None
                and race.get("grounded") is True,
                race.get("loadState"),
            )
            results.check(
                "a4_race:epoch_advanced_for_gym",
                isinstance(race.get("epochAfterCanteen"), int)
                and race.get("loadState", {}).get("epoch", 0) > race["epochAfterCanteen"],
                {"epochAfterCanteen": race.get("epochAfterCanteen"), "finalEpoch": race.get("loadState", {}).get("epoch")},
            )

        # ---- Cancel test: slow dorm then immediate exit + viewpoint change ----
        probe.requests.clear()

        def delay_dorm(route: Any) -> None:
            time.sleep(0.6)
            try:
                route.continue_()
            except Exception:
                pass

        page.route("**/models/interiors/dorm.glb", delay_dorm)
        cancel = None
        try:
            cancel = page.evaluate(CANCEL_JS)
        except PlaywrightError as exc:
            cancel = {"exception": str(exc)}
        finally:
            page.unroute("**/models/interiors/dorm.glb")
        cancel_paths = [r["path"] for r in probe.requests]
        report_fault["cancel"] = {"result": cancel, "requestPaths": cancel_paths}
        log("cancel result: " + json.dumps(cancel, ensure_ascii=False))
        results.check("a4_cancel:no_exception", isinstance(cancel, dict) and "exception" not in cancel, cancel)
        if isinstance(cancel, dict) and "exception" not in cancel:
            results.check(
                "a4_cancel:enter_accepted_then_cancelled",
                cancel.get("accepted") is True
                and cancel.get("pendingAfterEnter") == "dorm"
                and cancel.get("pendingBeforeCancel") == "dorm",
                {"pendingAfterEnter": cancel.get("pendingAfterEnter"), "pendingBeforeCancel": cancel.get("pendingBeforeCancel")},
            )
            results.check("a4_cancel:pending_cleared_immediately", cancel.get("pendingAfterCancel") is None, cancel.get("pendingAfterCancel"))
            results.check("a4_cancel:dorm_requested_and_delayed", "/models/interiors/dorm.glb" in cancel_paths, cancel_paths)
            results.check(
                "a4_cancel:active_stays_null_after_delay",
                cancel.get("active") is None
                and cancel.get("mid", {}).get("active") is None
                and cancel.get("loadState", {}).get("pending") is None,
                {"active": cancel.get("active"), "mid": cancel.get("mid"), "loadState": cancel.get("loadState")},
            )
            results.check(
                "a4_cancel:package_remains_exterior",
                cancel.get("packageName") == "campus_exterior.glb" and cancel.get("mid", {}).get("packageName") == "campus_exterior.glb",
                {"packageName": cancel.get("packageName"), "mid": cancel.get("mid")},
            )

        # ---- 404 + retry test: office ----
        probe.requests.clear()

        def missing_office(route: Any) -> None:
            try:
                route.fulfill(
                    status=404,
                    content_type="text/plain; charset=utf-8",
                    body="intentionally missing office.glb for A4 fault-injection test",
                )
            except Exception:
                pass

        page.route("**/models/interiors/office.glb", missing_office)
        office_404 = None
        try:
            office_404 = page.evaluate(OFFICE_404_JS)
        except PlaywrightError as exc:
            office_404 = {"exception": str(exc)}
        finally:
            page.unroute("**/models/interiors/office.glb")
        report_fault["office404"] = {"result": office_404}
        log("office 404 result: " + json.dumps(office_404, ensure_ascii=False))
        results.check("a4_404:no_exception", isinstance(office_404, dict) and "exception" not in office_404, office_404)
        if isinstance(office_404, dict) and "exception" not in office_404:
            results.check("a4_404:returns_false", office_404.get("ok") is False, office_404.get("ok"))
            results.check(
                "a4_404:error_state_reported",
                isinstance(office_404.get("loadState", {}).get("error"), str)
                and len(office_404["loadState"]["error"]) > 0,
                office_404.get("loadState"),
            )
            results.check(
                "a4_404:active_null_and_exterior_package",
                office_404.get("active") is None
                and office_404.get("packageName") == "campus_exterior.glb"
                and office_404.get("loadState", {}).get("pending") is None,
                {"active": office_404.get("active"), "packageName": office_404.get("packageName"), "loadState": office_404.get("loadState")},
            )

        probe.requests.clear()
        office_retry = None
        try:
            office_retry = page.evaluate(OFFICE_RETRY_JS)
        except PlaywrightError as exc:
            office_retry = {"exception": str(exc)}
        retry_paths = [r["path"] for r in probe.requests]
        report_fault["officeRetry"] = {"result": office_retry, "requestPaths": retry_paths}
        log("office retry result: " + json.dumps(office_retry, ensure_ascii=False))
        results.check("a4_retry:no_exception", isinstance(office_retry, dict) and "exception" not in office_retry, office_retry)
        if isinstance(office_retry, dict) and "exception" not in office_retry:
            results.check("a4_retry:returns_true", office_retry.get("ok") is True, office_retry.get("ok"))
            results.check(
                "a4_retry:active_office_and_package",
                office_retry.get("active") == "office"
                and office_retry.get("packageName") == "interiors/office.glb"
                and office_retry.get("grounded") is True,
                {"active": office_retry.get("active"), "packageName": office_retry.get("packageName"), "grounded": office_retry.get("grounded")},
            )
            results.check(
                "a4_retry:error_cleared",
                office_retry.get("loadState", {}).get("error") is None
                and office_retry.get("loadState", {}).get("pending") is None,
                office_retry.get("loadState"),
            )
            results.check(
                "a4_retry:office_request_succeeded",
                "/models/interiors/office.glb" in retry_paths,
                retry_paths,
            )
        report_fault["faultPageConsoleErrors"] = list(probe.console_errors)
        report_fault["faultPagePageErrors"] = list(probe.page_errors)
        report_fault["faultPageBadResponses"] = list(probe.bad_responses)
    finally:
        report["a4_fault_injection"] = report_fault
        ctx.close()


def collect_dist_metrics() -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    total = 0
    for path in sorted(DIST.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        total += len(data)
        files.append(
            {
                "path": path.relative_to(DIST).as_posix(),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    return {"dist": str(DIST), "fileCount": len(files), "totalBytes": total, "files": files}


def git_commit() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True, timeout=10)
        return out.strip()
    except Exception:
        return "unknown"


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="V2 End-to-End Browser Verification")
    parser.add_argument(
        "--only",
        type=str,
        default="",
        help="Comma-separated sections to run (a2,a3,s2m1,s2m2,s2m3,s2m4,gameplay,a4). Empty runs all.",
    )
    parser.add_argument(
        "--gpu",
        action="store_true",
        help="Use hardware ANGLE D3D11 WebGL instead of SwiftShader software WebGL (much faster on RTX GPUs).",
    )
    parser.add_argument(
        "--report",
        type=str,
        default="",
        help="Optional custom JSON report output path (defaults to screenshots/verify_v2_report.json).",
    )
    args = parser.parse_args()
    selected = {s.strip().lower() for s in args.only.split(",") if s.strip()}
    run_all = not selected
    report_out = Path(args.report) if args.report else REPORT_PATH
    browser_args = BROWSER_ARGS_GPU if args.gpu else BROWSER_ARGS

    if not (DIST / "index.html").exists():
        log("ERROR: dist/index.html missing. Run npm run build first.")
        return 1
    SHOTS.mkdir(parents=True, exist_ok=True)
    started = time.time()
    results = Results()
    report: dict[str, Any] = {
        "meta": {
            "commit": git_commit(),
            "viewport": VIEWPORT,
            "dist": str(DIST),
            "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "distMetrics": collect_dist_metrics(),
            "only": sorted(selected) if selected else "all",
            "gpu": bool(args.gpu),
        }
    }

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietCampusHandler)
    server.daemon_threads = True
    port = server.server_address[1]
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f"http://127.0.0.1:{port}"
    report["meta"]["baseUrl"] = base_url
    log(f"Serving {DIST} at {base_url}/ and {base_url}/campus/ (gpu={bool(args.gpu)}, only={sorted(selected) if selected else 'all'})")

    fatal_error: str | None = None
    browser: Any = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=browser_args)
            report["meta"]["browserVersion"] = browser.version
            log(f"Chromium: {browser.version}")

            need_main = run_all or bool(selected & {"a2", "a3", "s2m1", "s2m2", "s2m3", "s2m4", "gameplay"})
            if need_main:
                if run_all or "a2" in selected:
                    ctx_main, page, probe_main = run_cold_start_and_subpath(browser, base_url, results, report)
                else:
                    ctx_main, page, probe_main = open_game(browser, base_url + "/")
                try:
                    report["meta"]["userAgent"] = page.evaluate("() => navigator.userAgent")
                    report["meta"]["webgl"] = page.evaluate(
                        """() => {
                          const c = document.createElement('canvas');
                          const gl = c.getContext('webgl2') || c.getContext('webgl');
                          if (!gl) return null;
                          const dbg = gl.getExtension('WEBGL_debug_renderer_info');
                          return {
                            version: gl.getParameter(gl.VERSION),
                            shadingLanguageVersion: gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
                            vendor: gl.getParameter(gl.VENDOR),
                            renderer: gl.getParameter(gl.RENDERER),
                            unmaskedRenderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
                          };
                        }"""
                    )
                    log(f"WebGL renderer: {report['meta']['webgl'].get('unmaskedRenderer') or report['meta']['webgl'].get('renderer')}")
                    if run_all or "a3" in selected:
                        run_interiors(page, probe_main, results, report)
                    if run_all or "s2m1" in selected:
                        run_stage2_module1(page, results, report)
                    if run_all or "s2m2" in selected:
                        run_stage2_module2(page, results, report)
                    if run_all or "s2m3" in selected:
                        run_stage2_module3(page, results, report)
                    if run_all or "s2m4" in selected:
                        run_stage2_module4(page, results, report)
                    if run_all or "gameplay" in selected:
                        run_gameplay_and_exterior_shots(page, probe_main, results, report)
                    elif not run_all:
                        final_state = get_state(page)
                        results.check("partial:normal_console_errors_empty", probe_main.console_errors == [], probe_main.console_errors)
                        results.check("partial:normal_page_errors_empty", probe_main.page_errors == [], probe_main.page_errors)
                        results.check("partial:normal_debug_error_count_zero", final_state["errorCount"] == 0, {"errors": final_state["errors"]})
                        results.check("partial:normal_failed_requests_empty", probe_main.failed_requests == [], probe_main.failed_requests)
                        results.check("partial:normal_bad_responses_empty", probe_main.bad_responses == [], probe_main.bad_responses)
                finally:
                    ctx_main.close()

            # Separate clean context for intentional faults so normal-path error logs stay pristine.
            if run_all or "a4" in selected:
                run_fault_injection(browser, base_url, results, report)
    except Exception as exc:  # noqa: BLE001
        fatal_error = f"{type(exc).__name__}: {exc}"
        log("FATAL: " + fatal_error)
        traceback.print_exc()
        report["fatalError"] = fatal_error
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        server.shutdown()
        server.server_close()

    duration = round(time.time() - started, 1)
    report["checks"] = results.checks
    report["screenshots"] = results.screenshots
    report["summary"] = {
        "ok": results.ok and fatal_error is None,
        "passed": results.passed_count(),
        "failed": len(results.failures),
        "totalChecks": len(results.checks),
        "failures": results.failures,
        "fatalError": fatal_error,
        "durationSec": duration,
        "screenshots": {name: info.get("relativePath") for name, info in results.screenshots.items()},
        "reportPath": str(report_out),
    }
    report_out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    log("\n=== V2 VERIFICATION SUMMARY ===")
    summary_for_stdout = dict(report["summary"])
    summary_for_stdout["coldStartStats"] = report.get("a2_cold_start", {}).get("statsSubset")
    summary_for_stdout["interiors"] = {
        iid: {
            "active": info.get("active"),
            "packageName": info.get("packageName"),
            "grounded": info.get("grounded"),
            "elapsedSec": info.get("elapsedSec"),
            "modelRequests": info.get("modelRequests"),
        }
        for iid, info in report.get("a3_interiors", {}).items()
    }
    summary_for_stdout["leakCycles"] = report.get("a3_leak_cycles")
    s2m1 = report.get("s2m1_module1", {})
    summary_for_stdout["s2m1"] = {
        "webShots": list(s2m1.get("webShots", {}).keys()),
        "corridorCollisions": {
            wing: {
                key: {
                    "blocked": val.get("blocked"),
                    "actualDistance": val.get("actualDistance"),
                    "requestedDistance": val.get("requestedDistance"),
                }
                for key, val in info.items()
                if key in (
                    "eastbound", "westbound", "midCorridorClear", "northStairMouth",
                    "northWindowWall", "southBrickPier", "eastToiletWall",
                )
                and isinstance(val, dict)
            }
            for wing, info in s2m1.get("corridorCollisions", {}).items()
        },
        "b5Walk": {
            k: v
            for k, v in s2m1.get("b5Walk", {}).items()
            if k in ("start", "reached", "last", "sampleCount", "maxStepDz", "maxBackwardDx", "maxStallRun")
        },
        "doorCycles": {
            iid: {
                "approachDist": info.get("approachWalk", {}).get("finalDist"),
                "enter": info.get("enterByKeyE", {}).get("ok"),
                "exit": info.get("exitByKeyE", {}).get("ok"),
                "atReturnPos": info.get("exitByKeyE", {}).get("atReturnPos"),
                "rewalkDist": info.get("approachWalkAgain", {}).get("finalDist"),
                "reenter": info.get("enterAgainByKeyE", {}).get("ok"),
                "secondExit": info.get("exitAgainByKeyE", {}).get("ok"),
            }
            for iid, info in s2m1.get("doorCycles", {}).items()
        },
    }
    s2m2 = report.get("s2m2_module2", {})
    summary_for_stdout["s2m2"] = {
        "webShots": list(s2m2.get("webShots", {}).keys()),
        "walks": {
            key: {
                k: (v if k != "start" else {"grounded": v.get("grounded"), "mode": v.get("mode"), "player": v.get("playerBlender")})
                for k, v in item.items()
            }
            for key, item in s2m2.get("walks", {}).items()
        },
        "collisionStops": {
            name: {
                "stalled": info.get("stalled"),
                "blockedFinal": info.get("blockedFinal"),
                "stallMinY": info.get("stallMinY"),
                "stallMaxY": info.get("stallMaxY"),
                "backedOut": info.get("backedOut", {}).get("final"),
            }
            for name, info in s2m2.get("collisionStops", {}).items()
        },
        "water": {
            "collisionClear": all(
                seg.get("ok") for seg in s2m2.get("water", {}).get("collisionSegments", [])
            ),
            "ripple": s2m2.get("water", {}).get("ripple"),
        },
        "pondRim": {
            side: {
                "reached": info.get("reached"),
                "final": info.get("final"),
                "minZ": info.get("minZ"),
                "maxZ": info.get("maxZ"),
                "maxConsecutiveUngrounded": info.get("maxConsecutiveUngrounded"),
            }
            for side, info in s2m2.get("pondRim", {}).items()
        },
        "spawnAndCheckins": s2m2.get("spawnAndCheckins"),
    }
    s2m3 = report.get("s2m3_module3", {})
    summary_for_stdout["s2m3"] = {
        "webShots": list(s2m3.get("webShots", {}).keys()),
        "spineWalks": s2m3.get("eastSpine", {}).get("walks"),
        "ehallDoors": s2m3.get("ehallDoors"),
        "backGate": {
            "innerWalk": s2m3.get("backGate", {}).get("innerWalk"),
            "checkin": s2m3.get("backGate", {}).get("checkin"),
            "boulder": s2m3.get("backGate", {}).get("boulder"),
            "northBoundClamp": s2m3.get("backGate", {}).get("northBoundClamp"),
        },
        "proxiesBlocked": {
            "xgate": (s2m3.get("proxies", {}).get("xgate") or {}).get("blocked"),
            "motor": (s2m3.get("proxies", {}).get("motor") or {}).get("blocked"),
            "booth": (s2m3.get("proxies", {}).get("booth") or {}).get("blocked"),
            "turnstiles": [
                (v or {}).get("blocked")
                for v in (s2m3.get("proxies", {}).get("turnstiles") or {}).values()
            ],
            "lanes": [
                (v or {}).get("blocked")
                for v in (s2m3.get("proxies", {}).get("lanes") or {}).values()
            ],
            "easels": [
                (v or {}).get("blocked")
                for v in (s2m3.get("proxies", {}).get("easels") or {}).values()
            ],
        },
    }
    s2m4 = report.get("s2m4_module4", {})
    s2m4_pav = s2m4.get("pavilion", {})
    s2m4_ros = s2m4.get("rostrum", {})
    s2m4_flag = s2m4.get("flagDais", {})
    summary_for_stdout["s2m4"] = {
        "webShots": list(s2m4.get("webShots", {}).keys()),
        "pavilion": {
            "walkToPlinth": s2m4_pav.get("walkToPlinth"),
            "northExit": s2m4_pav.get("northExit"),
            "collisions": {
                key: {
                    "blocked": val.get("blocked"),
                    "final": val.get("final"),
                    "requestedDistance": val.get("requestedDistance"),
                    "actualDistance": val.get("actualDistance"),
                }
                for key, val in (s2m4_pav.get("collisions") or {}).items()
                if isinstance(val, dict)
            },
            "checkinWalk": (s2m4_pav.get("checkinWalk") or {}).get("visited"),
            "checkinTeleport": (s2m4_pav.get("checkinTeleport") or {}).get("visited"),
        },
        "rostrum": {
            "stairs": s2m4_ros.get("stairs"),
            "bleachers": s2m4_ros.get("bleachers"),
            "columnsOnDeck": {
                "blocked": (s2m4_ros.get("columnsOnDeck") or {}).get("blocked"),
                "final": (s2m4_ros.get("columnsOnDeck") or {}).get("final"),
            },
            "glassEast": {
                "blocked": (s2m4_ros.get("glassEast") or {}).get("blocked"),
                "final": (s2m4_ros.get("glassEast") or {}).get("final"),
            },
            "glassMidlineExact": {
                "blocked": (s2m4_ros.get("glassMidlineExact") or {}).get("blocked"),
                "final": (s2m4_ros.get("glassMidlineExact") or {}).get("final"),
            },
            "rearRail": {
                side: {
                    "blocked": (val or {}).get("blocked"),
                    "final": (val or {}).get("final"),
                }
                for side, val in (s2m4_ros.get("rearRail") or {}).items()
            },
        },
        "flagDais": {
            "tierProbes": {
                tag: info.get("player")
                for tag, info in (s2m4_flag.get("tierProbes") or {}).items()
            },
            "northEntry": s2m4_flag.get("northEntry"),
            "northExit": s2m4_flag.get("northExit"),
            "southParapetApproach": s2m4_flag.get("southParapetApproach"),
            "centerPoleStep": {
                "blocked": (s2m4_flag.get("centerPoleStep") or {}).get("blocked"),
                "final": (s2m4_flag.get("centerPoleStep") or {}).get("final"),
            },
            "checkin": (s2m4_flag.get("checkin") or {}).get("visited"),
        },
        "livingWorld": s2m4.get("livingWorld"),
    }
    summary_for_stdout["normalPathErrors"] = {
        k: report.get("a6_a7_gameplay", {}).get("normalPath", {}).get(k)
        for k in ("consoleErrors", "pageErrors", "debugErrorCount", "failedRequests", "badResponses")
    }
    summary_for_stdout["faultInjection"] = {
        "race": report.get("a4_fault_injection", {}).get("race", {}).get("result"),
        "cancel": report.get("a4_fault_injection", {}).get("cancel", {}).get("result"),
        "office404": report.get("a4_fault_injection", {}).get("office404", {}).get("result"),
        "officeRetry": report.get("a4_fault_injection", {}).get("officeRetry", {}).get("result"),
    }
    log(json.dumps(summary_for_stdout, ensure_ascii=False, indent=2))
    log(f"\nFull report: {REPORT_PATH}")
    return 0 if report["summary"]["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
