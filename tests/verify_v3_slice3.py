#!/usr/bin/env python3
"""V3 Free Mode Slice 3 Verification (GPU Chromium on dist/):
1. Cold start: 0 /audio/ requests, 4 new plugins registered, Photo FAB visible & non-overlapping
2. Postcard Camera (P): viewfinder -> filter -> capture -> archival postcard JPEG + MemoryBridge album
3. Classroom 2F (classroom): live Seewo smartboard texture, chalk doodle, note, Pomodoro, rain, zero leak on exit
4. Canteen (canteen): live red LED menu board, dish selection, 3D stainless steel tray + steam, lazy MiniMax voice, zero leak on exit
5. Exterior Slow-Life: Morning Pond koi feeding, Deer Garden biscuit + poetic fortune, Bike Shed cycling 1.88x + bell
6. Mobile Landscape 844x390 ergonomics check for Classroom & Canteen docks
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

            # ================= 1. Desktop 1280x720 =================
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = ctx.new_page()
            errs: list[str] = []
            failed_reqs: list[str] = []
            audio_reqs: list[str] = []
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.on("response", lambda r: failed_reqs.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.on("request", lambda r: audio_reqs.append(r.url) if "/audio/" in r.url else None)

            page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.wait_for_timeout(550)
            page.evaluate(JS_WAIT_FRAMES, 18)

            boot = page.evaluate("""() => {
              const ext = window.__campusDebug.extensions || {};
              const fab = document.querySelector('.v3-photo-fab')?.getBoundingClientRect();
              const mapBtn = document.getElementById('btn-minimap')?.getBoundingClientRect();
              return {
                tex: window.__campusDebug.getStats().activeTextureCount,
                hasPhoto: Boolean(ext.photo),
                hasClassroom: Boolean(ext.classroom),
                hasCanteen: Boolean(ext.canteen),
                hasCampusLife: Boolean(ext.campusLife),
                fabRect: fab ? { left: Math.round(fab.left), right: Math.round(fab.right), top: Math.round(fab.top) } : null,
                mapRect: mapBtn ? { left: Math.round(mapBtn.left), right: Math.round(mapBtn.right), top: Math.round(mapBtn.top) } : null,
              };
            }""")
            fab_clear = (
                boot["fabRect"] is not None
                and boot["mapRect"] is not None
                and boot["fabRect"]["right"] <= boot["mapRect"]["left"] - 6
            )
            check(
                "boot_slice3_zero_audio_and_fab",
                boot["hasPhoto"]
                and boot["hasClassroom"]
                and boot["hasCanteen"]
                and boot["hasCampusLife"]
                and len(audio_reqs) == 0
                and fab_clear,
                {"boot": boot, "coldAudioReqs": len(audio_reqs)},
            )
            base_tex = boot["tex"]

            # -------- 2. Campus Postcard Camera (P) --------
            page.keyboard.press("KeyP")
            page.evaluate(JS_WAIT_FRAMES, 8)
            vf_open = page.evaluate("""() => ({
              vf: Boolean(document.querySelector('.v3-photo-viewfinder')),
              fabHidden: !document.querySelector('.v3-photo-fab'),
              state: window.__campusDebug.extensions.photo.getState(),
            })""")
            page.evaluate("""() => {
              window.__campusDebug.extensions.photo.setFilter('warm_film');
              window.__campusDebug.extensions.photo.capture();
            }""")
            page.wait_for_function(
                "() => window.__campusDebug.extensions.photo.getState().albumCount >= 1",
                timeout=10000,
            )
            page.wait_for_timeout(260)
            page.evaluate(JS_WAIT_FRAMES, 10)
            photo_res = page.evaluate("""() => {
              const st = window.__campusDebug.extensions.photo.getState();
              const img = document.querySelector('.v3-photo-img');
              return {
                albumCount: st.albumCount,
                filter: st.filter,
                zone: st.previewCard?.zone || '',
                isJpeg: Boolean(st.previewCard?.dataUrl?.startsWith('data:image/jpeg')),
                imgW: img ? img.naturalWidth : 0,
                imgH: img ? img.naturalHeight : 0,
                modalVisible: Boolean(document.querySelector('.v3-photo-modal')),
              };
            }""")
            check(
                "photo_postcard_capture_and_preview",
                vf_open["vf"]
                and vf_open["fabHidden"]
                and photo_res["albumCount"] >= 1
                and photo_res["isJpeg"]
                and photo_res["imgW"] == 960
                and photo_res["imgH"] == 628
                and photo_res["modalVisible"],
                {"vf": vf_open["vf"], "photo": photo_res},
            )
            page.screenshot(path=str(SHOTS / "v3_slice3_photo_postcard.png"))
            page.evaluate("() => window.__campusDebug.extensions.photo.closeViewfinder()")
            page.evaluate(JS_WAIT_FRAMES, 8)

            # -------- 3. Classroom Seewo Smartboard & Self-Study --------
            ok_cls = page.evaluate("() => window.__campusDebug.enterInteriorAsync('classroom')")
            page.evaluate(JS_WAIT_FRAMES, 18)
            page.evaluate("""() => {
              const c = window.__campusDebug.extensions.classroom;
              c.setBlackboardNote('麓山梅溪湖 · 专注当下，奔赴山海！');
              c.addStroke('#f5d26b', [[0.06, 0.72], [0.13, 0.62], [0.21, 0.75]]);
              c.addStroke('#8ed6fb', [[0.78, 0.65], [0.88, 0.56], [0.94, 0.69]]);
              c.togglePomo();
              c.toggleRain();
              c.sitAtWindowDesk();
            }""")
            page.wait_for_timeout(450)
            page.evaluate(JS_WAIT_FRAMES, 14)
            feet = page.evaluate("() => window.__campusDebug.getPlayerState().feetBlender")
            check("classroom_window_seat", all(abs(a-b) < .05 for a,b in zip(feet, [557.2,260.2,0])), feet)
            cls_res = page.evaluate("""() => ({
              active: window.__campusDebug.getActiveInterior(),
              state: window.__campusDebug.extensions.classroom.getState(),
              chipVisible: Boolean(document.querySelector('.v3-class-chip')),
            })""")
            check(
                "classroom_smartboard_pomo_rain",
                bool(ok_cls)
                and cls_res["active"] == "classroom"
                and cls_res["state"]["boardUpdates"] >= 2
                and cls_res["state"]["pomoRunning"]
                and cls_res["state"]["rainOn"]
                and cls_res["state"]["strokeCount"] >= 2
                and cls_res["chipVisible"],
                cls_res,
            )
            page.screenshot(path=str(SHOTS / "v3_slice3_classroom_board.png"))

            # Open classroom dock for visual check too
            page.evaluate("() => window.__campusDebug.extensions.classroom.openPanel()")
            page.evaluate(JS_WAIT_FRAMES, 10)
            page.screenshot(path=str(SHOTS / "v3_slice3_classroom_panel.png"))
            page.evaluate("() => window.__campusDebug.extensions.classroom.closePanel()")

            # Exit classroom -> verify 0 texture leak
            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            after_cls = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              overrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
            })""")
            check(
                "classroom_exit_zero_texture_leak",
                after_cls["tex"] == base_tex and after_cls["overrides"] == 0,
                {"tex": after_cls["tex"], "base_tex": base_tex, "overrides": after_cls["overrides"]},
            )

            # -------- 4. Canteen Window Ordering + 3D Tray + Lazy MiniMax Voice --------
            ok_can = page.evaluate("() => window.__campusDebug.enterInteriorAsync('canteen')")
            page.evaluate(JS_WAIT_FRAMES, 18)
            for y in (247, 273):
                page.evaluate("y => window.__campusDebug.setCameraBlender([355,y,1.65], [352,y,1.65], false)", y)
                page.evaluate(JS_WAIT_FRAMES, 5)
                near = page.evaluate("() => window.__campusDebug.extensions.canteen.getState().nearCounter")
                check(f"canteen_outside_queue_{y}", near is False, near)
            # Walk across the queue boundary before framing the menu.
            page.evaluate("() => window.__campusDebug.setCameraBlender([357,258,1.65], [352.4,258,1.65], false)")
            page.evaluate(JS_WAIT_FRAMES, 6)
            page.keyboard.down("w")
            try:
                page.wait_for_function("() => window.__campusDebug.extensions.canteen.getState().nearCounter", timeout=5000)
            finally:
                page.keyboard.up("w")
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([355, 258, 1.65], [352.4, 260, 3.30], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 4)
            (SHOTS / "r2_w2a_b2").mkdir(exist_ok=True)
            page.screenshot(path=str(SHOTS / "r2_w2a_b2/canteen_counter.png"))
            page.keyboard.press("e")
            page.evaluate(JS_WAIT_FRAMES, 12)
            can_open = page.evaluate("""() => ({
              dockVisible: Boolean(document.querySelector('.v3-canteen-dock')),
              dishCards: document.querySelectorAll('.v3-dish-card').length,
              state: window.__campusDebug.extensions.canteen.getState(),
            })""")
            page.screenshot(path=str(SHOTS / "v3_slice3_canteen_order.png"))

            # Serve tray -> spawns 3D stainless meal tray + triggers lazy MiniMax auntie_serve.mp3
            page.evaluate("""() => {
              const ct = window.__campusDebug.extensions.canteen;
              ct.serveTray();
              ct.sitAndEat();
            }""")
            page.wait_for_timeout(850)
            page.evaluate(JS_WAIT_FRAMES, 15)
            can_served = page.evaluate("() => window.__campusDebug.extensions.canteen.getState()")
            check(
                "canteen_menu_tray_and_minimax_voice",
                bool(ok_can)
                and can_open["dockVisible"]
                and can_open["dishCards"] == 8
                and can_served["menuUpdates"] >= 2
                and can_served["hasTrayMesh"]
                and can_served["servedCount"] >= 1
                and can_served["tastedCount"] >= 3
                and any("auntie_serve.mp3" in u for u in audio_reqs),
                {
                    "dishCards": can_open["dishCards"],
                    "served": can_served,
                    "audioReqs": [u.split("/")[-1] for u in audio_reqs],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice3_canteen_tray.png"))

            # Exit canteen -> verify 0 texture leak
            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            after_can = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              overrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
            })""")
            check(
                "canteen_exit_zero_texture_leak",
                after_can["tex"] == base_tex and after_can["overrides"] == 0,
                {"tex": after_can["tex"], "base_tex": base_tex, "overrides": after_can["overrides"]},
            )

            # -------- 5. Exterior Slow-Life (Morning Pond Koi + Deer Garden + Bike Shed) --------
            # 5a. Morning Pond Koi
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([1.8, 43.8, 1.65], [5.2, 45.5, 0.3], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            page.evaluate("() => window.__campusDebug.extensions.campusLife.feedKoi()")
            page.evaluate(JS_WAIT_FRAMES, 10)
            koi_st = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            check(
                "exterior_morning_pond_koi_feed",
                koi_st["nearSpot"] == "koi" and koi_st["koiFeeds"] >= 1,
                koi_st,
            )
            page.screenshot(path=str(SHOTS / "v3_slice3_koi_pond.png"))

            # 5b. Deer Garden Biscuit + Poetic Fortune
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([91.2, -33.2, 1.65], [90.0, -29.0, 1.3], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            page.evaluate("() => window.__campusDebug.extensions.campusLife.feedDeer()")
            page.evaluate(JS_WAIT_FRAMES, 10)
            deer_st = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            check(
                "exterior_deer_garden_feed",
                deer_st["nearSpot"] == "deer" and deer_st["deerFeeds"] >= 1 and len(deer_st["lastFortune"]) > 4,
                deer_st,
            )

            # 5c. Bike Shed Cycling 1.88x + Bell + Handlebar Rig + Dismount
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([52.5, -81.0, 1.65], [32.0, -76.0, 1.8], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            page.evaluate("""() => {
              const l = window.__campusDebug.extensions.campusLife;
              l.toggleBike();
              l.ringBell();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            bike_on = page.evaluate("""() => ({
              hud: Boolean(document.querySelector('.v3-bike-hud')),
              state: window.__campusDebug.extensions.campusLife.getState(),
            })""")
            page.screenshot(path=str(SHOTS / "v3_slice3_bike_ride.png"))

            page.evaluate("() => window.__campusDebug.extensions.campusLife.toggleBike()")
            page.evaluate(JS_WAIT_FRAMES, 10)
            bike_off = page.evaluate("() => window.__campusDebug.extensions.campusLife.getState()")
            check(
                "exterior_bike_cycling_and_dismount",
                bike_on["hud"]
                and bike_on["state"]["ridingBike"]
                and abs(bike_on["state"]["speedMultiplier"] - 1.88) < 0.02
                and (not bike_off["ridingBike"])
                and abs(bike_off["speedMultiplier"] - 1.0) < 0.02,
                {"on": bike_on, "off": bike_off},
            )

            dbg_errs = page.evaluate("() => window.__campusDebug.getErrorCount()")
            check(
                "desktop_zero_errors",
                dbg_errs == 0 and len(errs) == 0 and len(failed_reqs) == 0,
                {"debugErrors": dbg_errs, "consoleErrors": errs, "failedReqs": failed_reqs},
            )
            ctx.close()

            # ================= 6. Mobile Landscape 844x390 Spot Check =================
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
            l_page.evaluate("() => window.__campusDebug.dismissIntro()")
            l_page.wait_for_timeout(450)
            l_page.evaluate(JS_WAIT_FRAMES, 14)

            l_page.evaluate("() => window.__campusDebug.enterInteriorAsync('classroom')")
            l_page.evaluate(JS_WAIT_FRAMES, 14)
            l_page.evaluate("() => window.__campusDebug.extensions.classroom.openPanel()")
            l_page.evaluate(JS_WAIT_FRAMES, 10)
            l_cls = l_page.evaluate("""() => {
              const r = document.querySelector('.v3-class-dock')?.getBoundingClientRect();
              return {
                h: r ? Math.round(r.height) : null,
                bottom: r ? Math.round(r.bottom) : null,
                touchHidden: !document.querySelector('.v3-touch-layer'),
              };
            }""")
            l_page.screenshot(path=str(SHOTS / "v3_slice3_landscape_classroom.png"))

            l_page.evaluate("() => window.__campusDebug.enterInteriorAsync('canteen')")
            l_page.evaluate(JS_WAIT_FRAMES, 14)
            l_page.evaluate("() => window.__campusDebug.extensions.canteen.openPanel()")
            l_page.evaluate(JS_WAIT_FRAMES, 10)
            l_can = l_page.evaluate("""() => {
              const r = document.querySelector('.v3-canteen-dock')?.getBoundingClientRect();
              return {
                h: r ? Math.round(r.height) : null,
                bottom: r ? Math.round(r.bottom) : null,
                touchHidden: !document.querySelector('.v3-touch-layer'),
                classroomClosedOnSwitch: !document.querySelector('.v3-class-dock'),
              };
            }""")
            l_page.screenshot(path=str(SHOTS / "v3_slice3_landscape_canteen.png"))

            l_dbg = l_page.evaluate("() => window.__campusDebug.getErrorCount()")
            check(
                "mobile_landscape_slice3_panels",
                l_cls["h"] is not None
                and l_cls["bottom"] <= 390
                and l_cls["touchHidden"]
                and l_can["h"] is not None
                and l_can["bottom"] <= 390
                and l_can["touchHidden"]
                and l_can["classroomClosedOnSwitch"]
                and l_dbg == 0
                and not l_errs,
                {"classroom": l_cls, "canteen": l_can, "errors": l_errs},
            )
            l_ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    (SHOTS / "verify_v3_slice3_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSLICE 3 VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
