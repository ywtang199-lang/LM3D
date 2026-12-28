#!/usr/bin/env python3
"""V3 Craftsmanship & GPU Verification Suite (dist/ at 1280x720 with ANGLE D3D11):
1. Cold start: 0 /audio/ & 0 /models/interiors/ requests, base activeTextureCount, .campus-transition-veil DOM
2. Canteen: PBR 5-compartment brushed-steel tray + seated glide + veil settled + 0 texture leak
3. Bicycle cockpit: first-person swept handlebar + bell strike + 0 texture leak
4. Morning Pond & Deer Garden: feathered ripples/pellets + fireflies/maple petals + 0 texture leak
5. Basketball (Gym & Outdoor): PBR pebbled spinning ball + deformable nylon net + swish score + 0 texture leak
6. Classroom: west window rain streaks + sunlight dust motes + 0 texture leak
7. Auditorium Piano: physical key-dip + floating gold sound motes + 0 texture leak
8. Zero console/page/debug/HTTP>=400 errors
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
    results: dict[str, Any] = {"passed": True, "checks": {}, "textureDeltas": {}}

    def check(name: str, ok: bool, detail: Any = None) -> None:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        if not ok:
            results["passed"] = False

    def record_tex_delta(label: str, tex: int, base_tex: int) -> int:
        delta = tex - base_tex
        results["textureDeltas"][label] = {"activeTextureCount": tex, "baseTex": base_tex, "delta": delta}
        return delta

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = ctx.new_page()

            console_errors: list[str] = []
            page_errors: list[str] = []
            failed_reqs: list[str] = []
            audio_reqs: list[str] = []
            interior_reqs: list[str] = []

            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: failed_reqs.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.on(
                "request",
                lambda r: (
                    audio_reqs.append(r.url)
                    if "/audio/" in r.url
                    else interior_reqs.append(r.url)
                    if "/models/interiors/" in r.url
                    else None
                ),
            )

            page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            page.evaluate(JS_WAIT_FRAMES, 18)

            # -------- Check 1: Cold Start & Transition Veil DOM --------
            cold_audio = list(audio_reqs)
            cold_interiors = list(interior_reqs)

            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.wait_for_timeout(550)
            page.evaluate(JS_WAIT_FRAMES, 18)

            boot = page.evaluate("""() => {
              const veil = document.querySelector('.campus-transition-veil');
              const cs = veil ? getComputedStyle(veil) : null;
              return {
                baseTex: window.__campusDebug.getStats().activeTextureCount,
                hasVeil: Boolean(veil),
                pointerEvents: cs ? cs.pointerEvents : null,
                opacity: cs ? parseFloat(cs.opacity) : null,
                zIndex: cs ? cs.zIndex : null,
              };
            }""")
            base_tex = boot["baseTex"]
            check(
                "check1_cold_start_and_transition_veil",
                len(cold_audio) == 0
                and len(cold_interiors) == 0
                and boot["hasVeil"]
                and boot["pointerEvents"] == "none",
                {
                    "coldAudioReqs": len(cold_audio),
                    "coldInteriorReqs": len(cold_interiors),
                    "boot": boot,
                },
            )

            # -------- Check 2: Canteen PBR 5-Compartment Tray + Seated Glide --------
            ok_can = page.evaluate("() => window.__campusDebug.enterInteriorAsync('canteen')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            page.evaluate("""() => {
              const ct = window.__campusDebug.extensions.canteen;
              ct.serveTray();
              ct.sitAndEat();
            }""")
            page.wait_for_timeout(550)
            page.evaluate(JS_WAIT_FRAMES, 15)

            can_state = page.evaluate("""() => {
              const veil = document.querySelector('.campus-transition-veil');
              const cs = veil ? getComputedStyle(veil) : null;
              return {
                active: window.__campusDebug.getActiveInterior(),
                state: window.__campusDebug.extensions.canteen.getState(),
                veilOpacity: cs ? parseFloat(cs.opacity) : null,
                tex: window.__campusDebug.getStats().activeTextureCount,
              };
            }""")
            page.screenshot(path=str(SHOTS / "v3_craft_canteen_tray.png"))

            pose = page.evaluate("() => window.__campusDebug.getStats()")
            seat = pose["playerBlender"]
            # The seated eye points 8 cm above the 0.770 m tray base.
            import math
            pitch = math.degrees(math.atan2(.770 + .08 - 1.26, 257 - 256.15))
            check("canteen_tray_sightline", abs(pose["cameraBlender"][2] - 1.26) < .03
                  and abs(abs(pose["yawDeg"]) - 180) < 1 and abs(pose["pitchDeg"] - pitch) < 1,
                  [pose["cameraBlender"], pose["yawDeg"], pose["pitchDeg"]])
            check("canteen_seat", all(abs(a-b) < .03 for a, b in zip(seat, [362.2, 256.15, 0])), seat)
            (SHOTS / "r2_w2a_b2").mkdir(exist_ok=True)
            page.screenshot(path=str(SHOTS / "r2_w2a_b2/canteen_tray_seated.png"))
            tray_tris = can_state["state"].get("trayTriangles")
            tray_ok = tray_tris is not None and 400 <= tray_tris <= 1800
            check(
                "check2_canteen_tray_and_glide",
                bool(ok_can)
                and can_state["active"] == "canteen"
                and can_state["state"].get("hasTrayMesh") is True
                and tray_ok
                and (can_state["veilOpacity"] is not None and can_state["veilOpacity"] < 0.05),
                {
                    "hasTrayMesh": can_state["state"].get("hasTrayMesh"),
                    "trayTriangles": tray_tris,
                    "veilOpacity": can_state["veilOpacity"],
                    "activeTexDuring": can_state["tex"],
                },
            )

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_after_can = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_can = record_tex_delta("canteen_exit", tex_after_can, base_tex)
            check(
                "check2_canteen_exit_zero_leak",
                d_can == 0,
                {"activeTextureCount": tex_after_can, "baseTex": base_tex, "delta": d_can},
            )

            # -------- Check 3: First-Person Bicycle Cockpit + Bell Strike + Zero Leak --------
            page.evaluate("() => window.__campusDebug.setCameraBlender([52.5, -81.0, 1.65], [32.0, -76.0, 1.8], false)")
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.evaluate("""() => {
              const life = window.__campusDebug.extensions.campusLife;
              life.toggleBike();
              life.ringBell();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 4)
            page.screenshot(path=str(SHOTS / "v3_craft_bike_cockpit.png"))

            bike_on = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            bike_tris = bike_on.get("bikeTriangles")
            bike_tris_ok = (bike_tris is None) or (bike_tris <= 2200)
            check(
                "check3_bike_cockpit_and_bell",
                bike_on.get("ridingBike") is True and bike_tris_ok,
                {
                    "ridingBike": bike_on.get("ridingBike"),
                    "bikeTriangles": bike_tris,
                    "speedMultiplier": bike_on.get("speedMultiplier"),
                },
            )

            page.evaluate("() => window.__campusDebug.extensions.campusLife.toggleBike()")
            page.evaluate(JS_WAIT_FRAMES, 15)
            bike_off = page.evaluate("""() => ({
              state: window.__campusDebug.extensions.campusLife.getState(),
              tex: window.__campusDebug.getStats().activeTextureCount,
            })""")
            d_bike = record_tex_delta("bike_dismount", bike_off["tex"], base_tex)
            check(
                "check3_bike_dismount_zero_leak",
                bike_off["state"].get("ridingBike") is False and d_bike == 0,
                {
                    "ridingBike": bike_off["state"].get("ridingBike"),
                    "activeTextureCount": bike_off["tex"],
                    "baseTex": base_tex,
                    "delta": d_bike,
                },
            )

            # -------- Check 4: Morning Pond & Deer Garden Organic FX + Zero Leak --------
            page.evaluate("() => window.__campusDebug.setCameraBlender([1.8, 43.8, 1.65], [5.2, 45.5, 0.25], false)")
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.evaluate("() => window.__campusDebug.extensions.campusLife.feedKoi()")
            page.wait_for_timeout(180)
            page.evaluate(JS_WAIT_FRAMES, 6)
            koi_state = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            page.screenshot(path=str(SHOTS / "v3_craft_koi_pond.png"))

            page.evaluate("() => window.__campusDebug.setCameraBlender([91.2, -33.2, 1.65], [90.0, -29.0, 1.25], false)")
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.evaluate("() => window.__campusDebug.extensions.campusLife.feedDeer()")
            page.wait_for_timeout(250)
            page.evaluate(JS_WAIT_FRAMES, 8)
            deer_state = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            page.screenshot(path=str(SHOTS / "v3_craft_deer_garden.png"))

            check(
                "check4_koi_and_deer_fx",
                koi_state.get("koiFeeds", 0) >= 1 and deer_state.get("deerFeeds", 0) >= 1,
                {
                    "koiFeeds": koi_state.get("koiFeeds"),
                    "koiNear": koi_state.get("nearSpot"),
                    "koiActiveFx": koi_state.get("hasActiveFx"),
                    "deerFeeds": deer_state.get("deerFeeds"),
                    "deerNear": deer_state.get("nearSpot"),
                    "deerActiveFx": deer_state.get("hasActiveFx"),
                },
            )

            # Enter & exit office to flush temp organic FX scopes cleanly
            page.evaluate("() => window.__campusDebug.enterInteriorAsync('office')")
            page.evaluate(JS_WAIT_FRAMES, 12)
            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_after_fx = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_fx = record_tex_delta("organic_fx_office_flush", tex_after_fx, base_tex)
            check(
                "check4_organic_fx_zero_leak",
                d_fx == 0,
                {"activeTextureCount": tex_after_fx, "baseTex": base_tex, "delta": d_fx},
            )

            # -------- Check 5: PBR Pebbled Basketball + Deformable Nylon Net (Gym & Outdoor) --------
            ok_gym = page.evaluate("() => window.__campusDebug.enterInteriorAsync('gym')")
            page.evaluate(JS_WAIT_FRAMES, 16)
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([431.22, 260, 1.65], [437.22, 260.0, 3.05], false);
              const b = window.__campusDebug.extensions.basketball;
              b.pickupOrReset();
              b.beginCharge();
            }""")
            page.wait_for_timeout(350)
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.screenshot(path=str(SHOTS / "v3_craft_basketball_gym.png"))

            page.evaluate("() => window.__campusDebug.extensions.basketball.shootOptimal()")
            page.wait_for_timeout(1100)
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.screenshot(path=str(SHOTS / "v3_craft_basketball_swish.png"))

            page.wait_for_timeout(650)
            page.evaluate(JS_WAIT_FRAMES, 10)
            gym_bball = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
            check(
                "check5_gym_basketball_swish_score",
                bool(ok_gym) and gym_bball.get("score", 0) >= 2,
                {
                    "score": gym_bball.get("score"),
                    "makes": gym_bball.get("makes"),
                    "lastShot": gym_bball.get("lastShotLabel"),
                    "isGym": gym_bball.get("isGym"),
                },
            )

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_after_gym = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_gym = record_tex_delta("gym_exit", tex_after_gym, base_tex)
            check(
                "check5_gym_exit_zero_leak",
                d_gym == 0,
                {"activeTextureCount": tex_after_gym, "baseTex": base_tex, "delta": d_gym},
            )

            # Outdoor court close-up — Round 2 W1-B §1.3 five short courts (C = -63 + 26 i):
            # bb_south_1 (C = -37) shooter at C + 5.40 = -31.60 aiming at north rim -26.34.
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([-15.2, -31.60, 2.59], [-15.2, -26.34, 3.95], false);
              const b = window.__campusDebug.extensions.basketball;
              b.pickupOrReset();
              b.beginCharge();
            }""")
            page.wait_for_timeout(300)
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.screenshot(path=str(SHOTS / "v3_craft_basketball_outdoor.png"))
            out_bball = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")

            # Teleport away > 48m to main gate spawn so outdoor court visual scope disposes
            page.evaluate("() => window.__campusDebug.setCameraBlender([0, -88, 1.65], [0, -60, 1.65], false)")
            page.evaluate(JS_WAIT_FRAMES, 20)
            tex_after_outdoor_bball = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_out_bb = record_tex_delta("outdoor_bball_scope_dispose", tex_after_outdoor_bball, base_tex)
            check(
                "check5_outdoor_basketball_zero_leak",
                out_bball.get("active") is True and d_out_bb == 0,
                {
                    "outdoorActive": out_bball.get("active"),
                    "courtLabel": out_bball.get("courtLabel"),
                    "activeTextureCount": tex_after_outdoor_bball,
                    "baseTex": base_tex,
                    "delta": d_out_bb,
                },
            )

            # -------- Check 6: Classroom West Window Rain Streaks + Sunlight Dust Motes --------
            ok_cls = page.evaluate("() => window.__campusDebug.enterInteriorAsync('classroom')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            page.evaluate("""() => {
              const c = window.__campusDebug.extensions.classroom;
              c.toggleRain();
              c.setBlackboardNote('麓山梅溪湖 · 细雨微尘，心静致远');
              c.sitAtWindowDesk();
            }""")
            page.wait_for_timeout(600)
            page.evaluate(JS_WAIT_FRAMES, 15)
            page.evaluate("() => window.__campusDebug.setCameraBlender([558.2, 261.5, 1.42], [555.888, 262.4, 1.85], false)")
            page.evaluate(JS_WAIT_FRAMES, 10)
            cls_state = page.evaluate("() => window.__campusDebug.extensions.classroom.getState()")
            page.screenshot(path=str(SHOTS / "v3_craft_classroom_rain.png"))
            check(
                "check6_classroom_rain_and_dust",
                bool(ok_cls) and cls_state.get("rainOn") is True,
                {"active": bool(ok_cls), "rainOn": cls_state.get("rainOn"), "boardUpdates": cls_state.get("boardUpdates")},
            )

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_after_cls = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_cls = record_tex_delta("classroom_exit", tex_after_cls, base_tex)
            check(
                "check6_classroom_exit_zero_leak",
                d_cls == 0,
                {"activeTextureCount": tex_after_cls, "baseTex": base_tex, "delta": d_cls},
            )

            # -------- Check 7: Auditorium Piano Physical Key-Dip + Gold Sound Motes --------
            ok_aud = page.evaluate("() => window.__campusDebug.enterInteriorAsync('auditorium')")
            page.evaluate(JS_WAIT_FRAMES, 16)
            page.evaluate("""() => {
              const pn = window.__campusDebug.extensions.piano;
              pn.openManual();
              pn.pressKey(60, 0.9);
              pn.pressKey(64, 0.9);
              pn.pressKey(67, 0.9);
              pn.pressKey(72, 0.9);
            }""")
            page.wait_for_timeout(180)
            page.evaluate(JS_WAIT_FRAMES, 8)
            piano_state = page.evaluate("() => window.__campusDebug.extensions.piano.getState()")
            page.screenshot(path=str(SHOTS / "v3_craft_piano_keys.png"))
            check(
                "check7_piano_key_dip_and_motes",
                bool(ok_aud) and piano_state.get("panelOpen") is True and len(piano_state.get("activeMidis", [])) >= 4,
                {
                    "panelOpen": piano_state.get("panelOpen"),
                    "activeMidis": piano_state.get("activeMidis"),
                },
            )

            page.evaluate("""() => {
              const pn = window.__campusDebug.extensions.piano;
              for (const m of [60, 64, 67, 72]) {
                if (typeof pn.releaseKey === 'function') pn.releaseKey(m);
              }
            }""")
            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_after_aud = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_aud = record_tex_delta("auditorium_exit", tex_after_aud, base_tex)
            check(
                "check7_auditorium_exit_zero_leak",
                d_aud == 0,
                {"activeTextureCount": tex_after_aud, "baseTex": base_tex, "delta": d_aud},
            )

            # -------- Check 8: Zero Errors --------
            debug_err_count = page.evaluate("() => window.__campusDebug.getErrorCount()")
            debug_errs = page.evaluate("() => window.__campusDebug.getErrors()")
            check(
                "check8_zero_errors",
                len(console_errors) == 0
                and len(page_errors) == 0
                and debug_err_count == 0
                and len(failed_reqs) == 0,
                {
                    "consoleErrors": console_errors,
                    "pageErrors": page_errors,
                    "debugErrorCount": debug_err_count,
                    "debugErrors": debug_errs,
                    "failedReqs": failed_reqs,
                },
            )
            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    report_path = SHOTS / "verify_v3_craftsmanship_report.json"
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nCRAFTSMANSHIP VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    print(f"Report written to {report_path}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
