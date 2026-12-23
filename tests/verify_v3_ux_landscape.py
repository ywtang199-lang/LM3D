#!/usr/bin/env python3
"""V3 UX & Mobile Landscape/Portrait Verification:
- Clean permanent viewport (guides tucked in Menu, all destinations inside Interactive Map)
- Desktop 1280x720 + Mobile Landscape 844x390 + Mobile Portrait 390x844
"""
from __future__ import annotations

import functools
import http.server
import json
import sys
import threading
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"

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

JS_WAIT_FRAMES = """(n) => new Promise((resolve) => {
  let i = 0;
  const step = () => { if (++i >= n) resolve(true); else requestAnimationFrame(step); };
  requestAnimationFrame(step);
})"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(DIST))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def run_verify() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    httpd, port = start_server()
    base_url = f"http://127.0.0.1:{port}/"
    results: dict[str, Any] = {"passed": True, "checks": {}}

    def check(name: str, ok: bool, detail: Any = None) -> None:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        if not ok:
            results["passed"] = False

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)

            # -------- 1. Desktop 1280x720 --------
            d_ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = d_ctx.new_page()
            errs: list[str] = []
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.wait_for_timeout(550)
            page.evaluate(JS_WAIT_FRAMES, 15)

            clean_d = page.evaluate("""() => ({
              noViewpointBar: !document.querySelector('.viewpoint-bar'),
              noKeyHints: !document.querySelector('.key-hints'),
              menuHidden: document.getElementById('menu-overlay')?.hidden === true,
              mapHidden: document.getElementById('map-overlay')?.hidden === true,
              menuBtn: Boolean(document.getElementById('btn-menu')),
              mapBtn: Boolean(document.getElementById('btn-minimap')),
            })""")
            check("desktop_clean_permanent_hud", all(clean_d.values()), clean_d)
            page.screenshot(path=str(SHOTS / "v3_ux_desktop_clean.png"))

            # Open Menu
            page.click("#btn-menu")
            page.evaluate(JS_WAIT_FRAMES, 8)
            menu_d = page.evaluate("""() => ({
              open: document.getElementById('menu-overlay')?.hidden === false,
              guideCards: document.querySelectorAll('.guide-card').length,
              hasQuality: Boolean(document.getElementById('btn-quality')),
              overlayAttr: document.getElementById('campus-hud')?.dataset.overlayOpen,
            })""")
            check(
                "desktop_menu_drawer",
                menu_d["open"] and menu_d["guideCards"] >= 3 and menu_d["hasQuality"] and menu_d["overlayAttr"] == "true",
                menu_d,
            )
            page.screenshot(path=str(SHOTS / "v3_ux_desktop_menu.png"))

            # Press M while Menu is open -> auto-closes Menu and opens Interactive Map
            page.keyboard.press("KeyM")
            page.evaluate(JS_WAIT_FRAMES, 10)
            map_d = page.evaluate("""() => ({
              mapOpen: document.getElementById('map-overlay')?.hidden === false,
              menuClosed: document.getElementById('menu-overlay')?.hidden === true,
              activities: document.querySelectorAll('#activity-pills .act-pill').length,
              interiors: document.querySelectorAll('#interior-pills .int-pill:not(.int-exit-pill)').length,
              viewpoints: document.querySelectorAll('#viewpoint-pills .vp-pill').length,
            })""")
            check(
                "desktop_interactive_map_destinations",
                map_d["mapOpen"]
                and map_d["menuClosed"]
                and map_d["activities"] == 10
                and map_d["interiors"] == 7
                and map_d["viewpoints"] == 7,
                map_d,
            )
            page.screenshot(path=str(SHOTS / "v3_ux_desktop_map.png"))

            # Click Gull-Wing Rostrum Broadcast quick destination -> lands on elevated deck z >= 4.2
            page.click('[data-activity="rostrum_pa"]')
            page.evaluate(JS_WAIT_FRAMES, 15)
            rostrum_pos = page.evaluate("""() => ({
              mapClosed: document.getElementById('map-overlay')?.hidden === true,
              pos: window.__campusDebug.getPlayerBlenderPos(),
            })""")
            check(
                "map_quick_dest_rostrum_deck",
                rostrum_pos["mapClosed"] and rostrum_pos["pos"][2] >= 4.2 and rostrum_pos["pos"][0] < -90,
                rostrum_pos,
            )

            # Open Map -> click Auditorium -> enters auditorium & top exit pill appears
            page.click("#btn-minimap")
            page.evaluate(JS_WAIT_FRAMES, 6)
            page.click('[data-interior="auditorium"]')
            page.wait_for_function("() => window.__campusDebug.getActiveInterior() === 'auditorium'", timeout=30000)
            page.evaluate(JS_WAIT_FRAMES, 12)
            aud_check = page.evaluate("""() => ({
              active: window.__campusDebug.getActiveInterior(),
              exitVisible: document.getElementById('btn-hud-exit')?.hidden === false,
              debugErrors: window.__campusDebug.getErrorCount(),
            })""")
            check(
                "map_enter_auditorium_and_exit_btn",
                aud_check["active"] == "auditorium" and aud_check["exitVisible"] and aud_check["debugErrors"] == 0 and not errs,
                {"state": aud_check, "errors": errs},
            )
            d_ctx.close()

            # -------- 2. Mobile Landscape 844x390 --------
            l_ctx = browser.new_context(
                viewport={"width": 844, "height": 390},
                has_touch=True,
                is_mobile=True,
                device_scale_factor=2,
            )
            l_page = l_ctx.new_page()
            l_errs: list[str] = []
            l_page.on("console", lambda m: l_errs.append(m.text) if m.type == "error" else None)
            l_page.on("pageerror", lambda e: l_errs.append(str(e)))
            l_page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            l_page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            l_page.evaluate(JS_WAIT_FRAMES, 12)

            intro_box = l_page.locator("#btn-enter").bounding_box()
            check(
                "landscape_intro_fits_viewport",
                intro_box is not None and intro_box["y"] + intro_box["height"] <= 390,
                intro_box,
            )
            l_page.screenshot(path=str(SHOTS / "v3_ux_landscape_intro.png"))

            l_page.evaluate("() => window.__campusDebug.dismissIntro()")
            l_page.wait_for_timeout(550)
            l_page.evaluate(JS_WAIT_FRAMES, 15)

            l_roam = l_page.evaluate("""() => {
              const joy = document.querySelector('.v3-joy-zone')?.getBoundingClientRect();
              const acts = document.querySelector('.v3-touch-actions')?.getBoundingClientRect();
              const topL = document.querySelector('.hud-top-left')?.getBoundingClientRect();
              return {
                quality: window.__campusDebug.getStats().quality,
                joyBottom: joy ? Math.round(joy.bottom) : null,
                joyTop: joy ? Math.round(joy.top) : null,
                actsBottom: acts ? Math.round(acts.bottom) : null,
                topHeight: topL ? Math.round(topL.bottom) : null,
              };
            }""")
            check(
                "landscape_roam_ergonomics",
                l_roam["quality"] == "low"
                and l_roam["joyBottom"] is not None
                and l_roam["joyBottom"] <= 390
                and l_roam["joyTop"] > (l_roam["topHeight"] or 0) + 60,
                l_roam,
            )
            l_page.screenshot(path=str(SHOTS / "v3_ux_landscape_roam.png"))

            # Landscape Interactive Map (two-column + hides touch controls underneath)
            l_page.click("#btn-minimap")
            l_page.evaluate(JS_WAIT_FRAMES, 10)
            l_map = l_page.evaluate("""() => {
              const panel = document.getElementById('minimap-panel')?.getBoundingClientRect();
              const canvas = document.getElementById('minimap-canvas')?.getBoundingClientRect();
              return {
                touchHidden: !document.querySelector('.v3-touch-layer'),
                panelH: panel ? Math.round(panel.height) : null,
                canvasW: canvas ? Math.round(canvas.width) : null,
                canvasH: canvas ? Math.round(canvas.height) : null,
              };
            }""")
            check(
                "landscape_map_two_col_and_hides_touch",
                l_map["touchHidden"] and l_map["panelH"] is not None and l_map["panelH"] <= 382,
                l_map,
            )
            l_page.screenshot(path=str(SHOTS / "v3_ux_landscape_map.png"))

            # Landscape Piano Dock inside Auditorium
            l_page.click('[data-activity="piano"]')
            l_page.wait_for_function("() => window.__campusDebug.getActiveInterior() === 'auditorium'", timeout=30000)
            l_page.evaluate(JS_WAIT_FRAMES, 12)
            l_page.evaluate("() => window.__campusDebug.extensions.piano.openManual()")
            l_page.evaluate(JS_WAIT_FRAMES, 10)
            l_piano = l_page.evaluate("""() => {
              const dock = document.querySelector('.v3-piano-dock')?.getBoundingClientRect();
              return {
                dockTop: dock ? Math.round(dock.top) : null,
                dockH: dock ? Math.round(dock.height) : null,
                dockBottom: dock ? Math.round(dock.bottom) : null,
                debugErrors: window.__campusDebug.getErrorCount(),
              };
            }""")
            check(
                "landscape_piano_dock_compact",
                l_piano["dockH"] is not None
                and l_piano["dockH"] <= 235
                and l_piano["dockBottom"] <= 390
                and l_piano["debugErrors"] == 0
                and not l_errs,
                {"state": l_piano, "errors": l_errs},
            )
            l_page.screenshot(path=str(SHOTS / "v3_ux_landscape_piano.png"))
            l_ctx.close()

            # -------- 3. Mobile Portrait 390x844 --------
            p_ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                has_touch=True,
                is_mobile=True,
                device_scale_factor=2,
            )
            p_page = p_ctx.new_page()
            p_errs: list[str] = []
            p_page.on("console", lambda m: p_errs.append(m.text) if m.type == "error" else None)
            p_page.on("pageerror", lambda e: p_errs.append(str(e)))
            p_page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            p_page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            p_page.evaluate("() => window.__campusDebug.dismissIntro()")
            p_page.wait_for_timeout(550)
            p_page.evaluate(JS_WAIT_FRAMES, 15)
            p_page.screenshot(path=str(SHOTS / "v3_ux_portrait_clean.png"))

            p_page.click("#btn-minimap")
            p_page.evaluate(JS_WAIT_FRAMES, 10)
            p_map = p_page.evaluate("""() => {
              const panel = document.getElementById('minimap-panel')?.getBoundingClientRect();
              return {
                open: document.getElementById('map-overlay')?.hidden === false,
                touchHidden: !document.querySelector('.v3-touch-layer'),
                panelH: panel ? Math.round(panel.height) : null,
                debugErrors: window.__campusDebug.getErrorCount(),
              };
            }""")
            check(
                "portrait_clean_and_map_overlay",
                p_map["open"] and p_map["touchHidden"] and p_map["debugErrors"] == 0 and not p_errs,
                {"state": p_map, "errors": p_errs},
            )
            p_page.screenshot(path=str(SHOTS / "v3_ux_portrait_map.png"))
            p_ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    (SHOTS / "verify_v3_ux_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nUX & LANDSCAPE VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
