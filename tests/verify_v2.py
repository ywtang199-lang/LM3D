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
import http.server
import json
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
  await new Promise((r) => setTimeout(r, 100));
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
    page.screenshot(path=str(path))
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
    page.screenshot(path=str(path))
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

    # ---------- A2 subpath /campus/ (clean second context) ----------
    log("\n=== A2 Subpath (/campus/) ===")
    sub_ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
    sub_page = sub_ctx.new_page()
    sub_probe = PageProbe(sub_page)
    try:
        sub_page.goto(base_url + "/campus/", wait_until="domcontentloaded", timeout=90000)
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
            interior_info["screenshots"]["v2_int_auditorium.png"] = plain_screenshot(
                page, results, "v2_int_auditorium.png", frames=5
            )
            interior_info["screenshots"]["v2_int_auditorium_piano.png"] = capture_screenshot(
                page,
                results,
                "v2_int_auditorium_piano.png",
                [305.5, 264.8, 2.2],
                [304.8, 268.0, 1.45],
                frames=7,
            )
        elif interior_id == "classroom":
            interior_info["screenshots"]["v2_int_classroom_desks.png"] = capture_screenshot(
                page,
                results,
                "v2_int_classroom_desks.png",
                [563.4, 255.0, 2.75],
                [558.6, 262.2, 0.95],
                frames=7,
            )
        elif interior_id == "office":
            interior_info["screenshots"]["v2_int_office_furniture.png"] = capture_screenshot(
                page,
                results,
                "v2_int_office_furniture.png",
                [596.6, 258.4, 2.35],
                [600.8, 262.6, 0.9],
                frames=7,
            )
        elif interior_id == "art_studio":
            interior_info["screenshots"]["v2_int_art_studio_stools.png"] = capture_screenshot(
                page,
                results,
                "v2_int_art_studio_stools.png",
                [520.0, 255.3, 2.4],
                [520.0, 262.0, 0.85],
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


def git_commit() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True, timeout=10)
        return out.strip()
    except Exception:
        return "unknown"


def main() -> int:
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
        }
    }

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietCampusHandler)
    server.daemon_threads = True
    port = server.server_address[1]
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f"http://127.0.0.1:{port}"
    report["meta"]["baseUrl"] = base_url
    log(f"Serving {DIST} at {base_url}/ and {base_url}/campus/")

    fatal_error: str | None = None
    browser: Any = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS)
            report["meta"]["browserVersion"] = browser.version
            log(f"Chromium: {browser.version}")

            # Normal-path context: A2 cold start, A2 subpath, A3 interiors+leak, A6/A7 screenshots+gameplay.
            ctx_main, page, probe_main = run_cold_start_and_subpath(browser, base_url, results, report)
            try:
                run_interiors(page, probe_main, results, report)
                run_gameplay_and_exterior_shots(page, probe_main, results, report)
            finally:
                ctx_main.close()

            # Separate clean context for intentional faults so normal-path error logs stay pristine.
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
        "reportPath": str(REPORT_PATH),
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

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
