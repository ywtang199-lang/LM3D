#!/usr/bin/env python3
"""V3 Free Mode Slice 2 Verification (Gym 2F + Outdoor Basketball + Gull-Wing Rostrum PA Broadcast)."""
from __future__ import annotations

import functools
import http.server
import json
import sys
import threading
import time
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
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}: {detail}")
        if not ok:
            results["passed"] = False

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = ctx.new_page()
            console_errors: list[str] = []
            page_errors: list[str] = []
            failed_responses: list[tuple[int, str]] = []

            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: failed_responses.append((r.status, r.url)) if r.status >= 400 else None)

            page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.evaluate(JS_WAIT_FRAMES, 20)

            boot = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              hasBball: Boolean(window.__campusDebug.extensions?.basketball),
              hasBroadcast: Boolean(window.__campusDebug.extensions?.broadcast),
              overrides: window.__campusDebug.extensions?.runtime?.getDiagnostics?.()?.activeScreenOverrides,
            })""")
            check("boot_plugins_registered_zero_overhead", boot["hasBball"] and boot["hasBroadcast"] and boot["overrides"] == 0, boot)
            base_tex = boot["tex"]

            # -------- 1. Gym 2F Basketball + Scoreboard Overlay + Swish Shot --------
            ok_gym = page.evaluate("() => window.__campusDebug.enterInteriorAsync('gym')")
            page.evaluate(JS_WAIT_FRAMES, 20)
            check("enter_gym", bool(ok_gym), ok_gym)
            reset = page.evaluate("""() => {
              const game = window.__campusDebug.extensions.basketball;
              game.pickupOrReset();
              return game.getState().ballPosB;
            }""")
            check("gym_half_court_reset", reset == [425, 256.5, .122], reset)

            # Position shooter near east 3-pt line facing east hoop & north mezzanine scoreboard
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([430.5, 258.2, 1.65], [437.22, 260.0, 3.05], false);
              window.__campusDebug.extensions.basketball.pickupOrReset();
              window.__campusDebug.extensions.basketball.beginCharge();
            }""")
            time.sleep(0.55)
            page.evaluate(JS_WAIT_FRAMES, 12)
            gym_charge = page.evaluate("""() => ({
              hudVisible: Boolean(document.querySelector('.v3-bball-hud')),
              state: window.__campusDebug.extensions.basketball.getState(),
            })""")
            check(
                "gym_charge_and_scoreboard",
                gym_charge["hudVisible"]
                and gym_charge["state"]["isGym"]
                and gym_charge["state"]["charging"]
                and gym_charge["state"]["scoreboardUpdates"] >= 1,
                {
                    "hudVisible": gym_charge["hudVisible"],
                    "charging": gym_charge["state"]["charging"],
                    "charge01": round(gym_charge["state"]["charge01"], 2),
                    "scoreboardUpdates": gym_charge["state"]["scoreboardUpdates"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice2_gym_charge_arc.png"))

            # Wait for the scoring event, including on slow GPU frames.
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([431.22, 260.0, 1.65], [437.22, 260.0, 3.05], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 6)
            (SHOTS / "r2_w2a_b2").mkdir(exist_ok=True)
            page.screenshot(path=str(SHOTS / "r2_w2a_b2/gym_east_hoop.png"))
            page.evaluate("() => window.__campusDebug.extensions.basketball.shootOptimal()")
            page.wait_for_function("n => window.__campusDebug.extensions.basketball.getState().makes > n",
                                   arg=gym_charge["state"]["makes"], timeout=6000)
            page.evaluate(JS_WAIT_FRAMES, 18)
            # Look slightly up toward east hoop + north mezzanine scoreboard for screenshot!
            page.evaluate("() => window.__campusDebug.setCameraBlender([427.5, 254.0, 1.65], [433.6, 271.71, 7.95], false)")
            page.evaluate(JS_WAIT_FRAMES, 12)
            gym_scored = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
            check(
                "gym_swish_and_scoreboard_score",
                gym_scored["score"] >= gym_charge["state"]["score"] + 2
                and gym_scored["makes"] == gym_charge["state"]["makes"] + 1
                and gym_scored["streak"] == gym_charge["state"]["streak"] + 1,
                {
                    "score": gym_scored["score"],
                    "makes": gym_scored["makes"],
                    "streak": gym_scored["streak"],
                    "lastShot": gym_scored["lastShotLabel"],
                    "scoreboardUpdates": gym_scored["scoreboardUpdates"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice2_gym_scoreboard.png"))

            page.evaluate("() => window.__campusDebug.setCameraBlender([418.78,260,1.65], [412.78,260,3.05], false)")
            page.evaluate(JS_WAIT_FRAMES, 8)
            page.screenshot(path=str(SHOTS / "r2_w2a_b2/gym_west_hoop.png"))
            page.evaluate("() => window.__campusDebug.extensions.basketball.shootOptimal()")
            page.wait_for_function("n => window.__campusDebug.extensions.basketball.getState().makes > n",
                                   arg=gym_scored["makes"], timeout=6000)
            west = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
            check("gym_west_swish", west["targetHoopId"] == "gym_west"
                  and west["streak"] > gym_scored["streak"] and west["score"] > gym_scored["score"], west)
            # Exit gym -> verify 0 texture leak
            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 20)
            after_gym_exit = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              overrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
            })""")
            check(
                "gym_exit_zero_texture_leak",
                after_gym_exit["tex"] == base_tex and after_gym_exit["overrides"] == 0,
                {"tex": after_gym_exit["tex"], "base_tex": base_tex, "overrides": after_gym_exit["overrides"]},
            )

            # -------- 2. Outdoor Blue/Red Basketball Court Shooting --------
            # Round 2 W1-B §1.3: five short courts at C = -63 + 26 i (rims C +- 10.66).
            # bb_south_1 (C = -37): shooter at C + 5.40 = -31.60 aiming at the north rim -26.34.
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([-15.2, -31.60, 2.59], [-15.2, -26.34, 3.95], false);
              window.__campusDebug.extensions.basketball.pickupOrReset();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 14)
            score_before_ext = page.evaluate("() => window.__campusDebug.extensions.basketball.getState().score")
            page.evaluate("() => window.__campusDebug.extensions.basketball.beginCharge()")
            time.sleep(0.55)
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.screenshot(path=str(SHOTS / "v3_slice2_outdoor_basketball.png"))
            page.evaluate("() => window.__campusDebug.extensions.basketball.shootOptimal()")
            page.wait_for_timeout(1650)
            page.evaluate(JS_WAIT_FRAMES, 16)
            ext_bball = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
            check(
                "outdoor_basketball_score",
                ext_bball["active"] and not ext_bball["isGym"] and ext_bball["score"] > score_before_ext,
                {
                    "court": ext_bball["courtLabel"],
                    "scoreBefore": score_before_ext,
                    "scoreAfter": ext_bball["score"],
                    "lastShot": ext_bball["lastShotLabel"],
                },
            )

            # -------- 3. Gull-Wing Rostrum PA Broadcast + Giant LED Marquee --------
            # Move to rostrum host lectern, open broadcast console, play MiniMax voice announcement & verify lazy load
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([-94.5, -17.0, 5.99], [-80.0, -12.0, 4.0], false);
              const b = window.__campusDebug.extensions.broadcast;
              b.openPanel();
              b.playTrack('voice_welcome');
            }""")
            page.wait_for_timeout(900)
            page.evaluate(JS_WAIT_FRAMES, 15)
            bc_voice = page.evaluate("""() => ({
              dockVisible: Boolean(document.querySelector('.v3-broadcast-dock')),
              state: window.__campusDebug.extensions.broadcast.getState(),
            })""")
            check(
                "rostrum_minimax_voice_broadcast",
                bc_voice["dockVisible"] and bc_voice["state"]["loadedClipCount"] >= 1,
                {
                    "loadedClipCount": bc_voice["state"]["loadedClipCount"],
                    "track": bc_voice["state"]["activeTrackTitle"],
                    "playing": bc_voice["state"]["playing"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice2_rostrum_console.png"))

            # Switch to song + custom LED text and verify giant LED view from field
            page.evaluate("""() => {
              const b = window.__campusDebug.extensions.broadcast;
              b.setMarqueeText('麓山梅溪湖 · 自由校园广播站 测试播送中！');
              b.playTrack('luming');
            }""")
            page.wait_for_timeout(500)
            page.evaluate(JS_WAIT_FRAMES, 12)
            bc_open = page.evaluate("""() => ({
              dockVisible: Boolean(document.querySelector('.v3-broadcast-dock')),
              state: window.__campusDebug.extensions.broadcast.getState(),
              overrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
            })""")
            check(
                "rostrum_broadcast_console_and_led",
                bc_open["dockVisible"]
                and bc_open["state"]["playing"]
                and bc_open["state"]["ledUpdates"] >= 2
                and bc_open["overrides"] >= 1,
                {
                    "dockVisible": bc_open["dockVisible"],
                    "playing": bc_open["state"]["playing"],
                    "track": bc_open["state"]["activeTrackTitle"],
                    "ledUpdates": bc_open["state"]["ledUpdates"],
                    "overrides": bc_open["overrides"],
                },
            )

            # Close console & view giant gull-wing rostrum LED banner from the track/field side!
            page.keyboard.press("Escape")
            page.evaluate("() => window.__campusDebug.setCameraBlender([-76.0, -12.0, 1.65], [-93.0, -12.0, 4.2], false)")
            time.sleep(0.5)
            page.evaluate(JS_WAIT_FRAMES, 15)
            bc_field = page.evaluate("""() => ({
              dockVisible: Boolean(document.querySelector('.v3-broadcast-dock')),
              pillVisible: Boolean(document.querySelector('.v3-broadcast-pill')),
              state: window.__campusDebug.extensions.broadcast.getState(),
            })""")
            check(
                "rostrum_led_banner_and_pill",
                not bc_field["dockVisible"] and bc_field["pillVisible"] and bc_field["state"]["playing"],
                {
                    "pillVisible": bc_field["pillVisible"],
                    "distM": round(bc_field["state"]["distanceToPaM"], 1),
                    "ledUpdates": bc_field["state"]["ledUpdates"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice2_rostrum_led_view.png"))

            # Stop broadcast -> restore original mat_rostrum_led & verify exact base_tex
            page.evaluate("() => window.__campusDebug.extensions.broadcast.stopBroadcast()")
            page.evaluate(JS_WAIT_FRAMES, 15)
            after_bc_stop = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              overrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
              debugErrors: window.__campusDebug.getErrors(),
            })""")
            check(
                "rostrum_stop_zero_leak_and_zero_errors",
                after_bc_stop["tex"] == base_tex
                and after_bc_stop["overrides"] == 0
                and not console_errors
                and not page_errors
                and not failed_responses
                and not after_bc_stop["debugErrors"],
                {
                    "tex": after_bc_stop["tex"],
                    "base_tex": base_tex,
                    "overrides": after_bc_stop["overrides"],
                    "console": console_errors,
                    "page": page_errors,
                    "http": failed_responses,
                    "debug": after_bc_stop["debugErrors"],
                },
            )

            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    (SHOTS / "verify_v3_slice2_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSLICE 2 VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
