#!/usr/bin/env python3
"""V3 Interior Real-Depth Parallax Window Vista & Architectural Frame GPU Verification Suite.

Runs dist/ at 1280x720 with ANGLE D3D11 (RTX 5060 GPU):
1. Cold start: 0 /audio/ & 0 /models/interiors/ requests, activeRoomId === null, base activeTextureCount
2. Classroom: morning + parallax shift + sunset + dusk + rain (windowCount=3, portalMeshCount=1, tris<=1500, addedTex=0)
3. Direct A->B switch: classroom -> office without exit, 0 lingering V3_WIN_*classroom* meshes, office shot, exit delta=0
4. Canteen: windowCount=9, portalMeshCount=2, tris<=1500, addedTex=0, shot, exit delta=0
5. Gym: windowCount=7 (skips west cy=252.8), portalMeshCount=2, tris<=1500, addedTex=0, shot, exit delta=0
6. Art Studio: windowCount=3, portalMeshCount=1, tris<=1500, addedTex=0, shot, exit delta=0
7. Dorm: windowCount=1, portalMeshCount=1, tris<=1500, addedTex=0, shot, exit delta=0
8. Auditorium: skipped (activeRoomId===null, windowCount===0), exit delta=0
9. Zero console/WebGL/GLSL/page/debug/HTTP>=400 errors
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

JS_LIST_V3_WIN_MESHES = """() => {
  const dbg = window.__campusDebug;
  const scene = dbg?.getScene?.() || dbg?.scene || window.__babylonScene || null;
  if (!scene || !Array.isArray(scene.meshes)) return { available: false, meshes: [] };
  const meshes = scene.meshes
    .filter((m) => m && typeof m.name === 'string' && m.name.startsWith('V3_WIN_') && !m.isDisposed?.())
    .map((m) => m.name);
  return { available: true, meshes };
}"""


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
    results: dict[str, Any] = {
        "passed": True,
        "checks": {},
        "textureDeltas": {},
        "roomStats": {},
        "screenshots": [],
    }

    def check(name: str, ok: bool, detail: Any = None) -> None:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        if not ok:
            results["passed"] = False

    def record_tex_delta(label: str, tex: int, base_tex: int) -> int:
        delta = tex - base_tex
        results["textureDeltas"][label] = {
            "activeTextureCount": tex,
            "baseTex": base_tex,
            "delta": delta,
        }
        return delta

    def save_shot(page: Any, filename: str) -> None:
        out = SHOTS / filename
        page.screenshot(path=str(out))
        results["screenshots"].append(str(out))
        print(f"    -> saved {out.name}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = ctx.new_page()

            console_errors: list[str] = []
            console_warnings: list[str] = []
            page_errors: list[str] = []
            failed_reqs: list[str] = []
            audio_reqs: list[str] = []
            interior_reqs: list[str] = []

            def on_console(m: Any) -> None:
                if m.type == "error":
                    console_errors.append(m.text)
                elif m.type == "warning" and any(
                    k in m.text.lower() for k in ("shader", "webgl", "glsl", "compile", "v3_win")
                ):
                    console_warnings.append(m.text)

            page.on("console", on_console)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on(
                "response",
                lambda r: failed_reqs.append(f"{r.status} {r.url}") if r.status >= 400 else None,
            )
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

            # -------- 1. Cold Start Check --------
            cold_audio = list(audio_reqs)
            cold_interiors = list(interior_reqs)

            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.wait_for_timeout(550)
            page.evaluate(JS_WAIT_FRAMES, 18)

            boot = page.evaluate("""() => ({
              baseTex: window.__campusDebug.getStats().activeTextureCount,
              winState: window.__campusDebug.extensions?.windows?.getState?.() ?? null,
              hasSyncMoodNow: typeof window.__campusDebug.extensions?.windows?.syncMoodNow === 'function',
            })""")
            base_tex = boot["baseTex"]
            win_boot = boot["winState"]
            check(
                "cold_start",
                len(cold_audio) == 0
                and len(cold_interiors) == 0
                and win_boot is not None
                and win_boot.get("activeRoomId") is None
                and boot["hasSyncMoodNow"] is True,
                {
                    "coldAudioReqs": len(cold_audio),
                    "coldInteriorReqs": len(cold_interiors),
                    "baseTex": base_tex,
                    "activeRoomId": win_boot.get("activeRoomId") if win_boot else "MISSING",
                    "hasSyncMoodNow": boot["hasSyncMoodNow"],
                },
            )

            # -------- 2. Classroom (morning + parallax shift + sunset + dusk + rain) --------
            ok_cls = page.evaluate("() => window.__campusDebug.enterInteriorAsync('classroom')")
            page.evaluate(JS_WAIT_FRAMES, 14)

            cls_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["classroom"] = cls_state
            check(
                "classroom_state",
                bool(ok_cls)
                and cls_state.get("activeRoomId") == "classroom"
                and cls_state.get("windowCount") == 2
                and cls_state.get("portalMeshCount") == 1
                and cls_state.get("hardwareTriangles", 99999) <= 1500
                and cls_state.get("addedTextures") == 0,
                cls_state,
            )

            (SHOTS / "r2_w2a_b3").mkdir(exist_ok=True)

            def b3_view(name, eye, target):
                page.evaluate("a => window.__campusDebug.setCameraBlender(a[0], a[1], false)", [eye, target])
                page.evaluate(JS_WAIT_FRAMES, 14)
                save_shot(page, f"r2_w2a_b3/{name}.png")

            page.evaluate("() => window.__campusDebug.setMood('morning', true)")
            b3_view("classroom_pano", [560, 255.25, 1.65], [560, 265.34, 1.85])
            # Shot #1: morning
            page.evaluate("""() => {
              window.__campusDebug.setMood('morning', true);
              window.__campusDebug.extensions.windows.syncMoodNow();
              window.__campusDebug.setCameraBlender([558.2, 261.5, 1.42], [555.888, 262.4, 1.85], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            save_shot(page, "r2_w2a_b3/classroom_w2_morning.png")

            # Shot #2: parallax shift
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([558.2, 263.3, 1.42], [555.888, 262.4, 1.85], false);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            save_shot(page, "r2_w2a_b3/classroom_w2_shift.png")

            # Shot #3: sunset
            page.evaluate("""() => {
              window.__campusDebug.setCameraBlender([558.2, 261.5, 1.42], [555.888, 262.4, 1.85], false);
              window.__campusDebug.setMood('sunset', true);
              window.__campusDebug.extensions.windows.syncMoodNow();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            sunset_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            save_shot(page, "r2_w2a_b3/classroom_w2_sunset.png")
            check(
                "classroom_sunset_mood",
                sunset_state.get("mood") == "sunset" and sunset_state.get("moodMix", [0, 0])[0] >= 0.9,
                sunset_state,
            )

            # Shot #4: dusk
            page.evaluate("""() => {
              window.__campusDebug.setMood('dusk', true);
              window.__campusDebug.extensions.windows.syncMoodNow();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            dusk_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            save_shot(page, "r2_w2a_b3/classroom_w2_dusk.png")
            check(
                "classroom_dusk_mood",
                dusk_state.get("mood") == "dusk" and dusk_state.get("moodMix", [0, 0])[1] >= 0.9,
                dusk_state,
            )

            # Shot #5: rain
            page.evaluate("""() => {
              window.__campusDebug.setMood('morning', true);
              window.__campusDebug.extensions.windows.syncMoodNow();
              window.__campusDebug.extensions.classroom.toggleRain();
            }""")
            page.wait_for_timeout(600)
            page.evaluate(JS_WAIT_FRAMES, 15)
            rain_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            save_shot(page, "r2_w2a_b3/classroom_w2_rain.png")
            check(
                "classroom_rain",
                rain_state.get("rainWeight", 0) > 0.5,
                rain_state,
            )

            for i, cy in enumerate((256.4, 257.6, 258.8, 261.2, 262.4, 263.6), 1):
                b3_view(f"classroom_rain_pane_{i}", [557.35, cy, 1.75], [555.888, cy, 1.75])

            # -------- 3. Direct A->B Switch (classroom -> office) + Office Shot #6 --------
            ok_off = page.evaluate("() => window.__campusDebug.enterInteriorAsync('office')")
            page.evaluate(JS_WAIT_FRAMES, 14)

            off_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            lingering_check = page.evaluate(JS_LIST_V3_WIN_MESHES)
            lingering_cls = [
                n for n in lingering_check["meshes"] if "classroom" in n.lower()
            ]
            results["roomStats"]["office"] = off_state
            check(
                "direct_switch_classroom_to_office",
                bool(ok_off)
                and off_state.get("activeRoomId") == "office"
                and off_state.get("windowCount") == 2
                and off_state.get("portalMeshCount") == 1
                and off_state.get("hardwareTriangles", 99999) <= 1500
                and off_state.get("addedTextures") == 0
                and len(lingering_cls) == 0,
                {
                    "state": off_state,
                    "sceneMeshAuditAvailable": lingering_check["available"],
                    "lingeringClassroomMeshes": lingering_cls,
                    "activeV3WinMeshes": lingering_check["meshes"],
                },
            )

            def batch_view(name, eye, target):
                folder = SHOTS / "r2_w2a_b1"
                folder.mkdir(exist_ok=True)
                ok = page.evaluate(
                    "a => window.__campusDebug.setCameraBlender(a.eye, a.target, false)",
                    {"eye": eye, "target": target},
                )
                check(name + "_camera", bool(ok), [eye, target])
                page.evaluate(JS_WAIT_FRAMES, 12)
                save_shot(page, f"r2_w2a_b1/{name}.png")

            batch_view("office_pano", [600, 256.45, 1.48], [600, 264.412, 1.5])
            batch_view("office_north_o2", [600.2, 260.4, 1.48], [601.55, 264.412, 1.9])
            batch_view("office_north_o1", [600.2, 260.4, 1.48], [598.45, 264.412, 1.9])
            batch_view("office_shift_x", [600.8, 260.4, 1.48], [599.05, 264.412, 1.90])

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            off_exit = page.evaluate("""() => ({
              tex: window.__campusDebug.getStats().activeTextureCount,
              winState: window.__campusDebug.extensions.windows.getState(),
            })""")
            d_off = record_tex_delta("office_exit", off_exit["tex"], base_tex)
            check(
                "office_exit_zero_leak",
                d_off == 0 and off_exit["winState"].get("activeRoomId") is None,
                {"delta": d_off, "tex": off_exit["tex"], "baseTex": base_tex, "activeRoomId": off_exit["winState"].get("activeRoomId")},
            )

            # -------- 4. Canteen Shot #7 --------
            ok_can = page.evaluate("() => window.__campusDebug.enterInteriorAsync('canteen')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            can_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["canteen"] = can_state
            check(
                "canteen_state",
                bool(ok_can)
                and can_state.get("activeRoomId") == "canteen"
                and can_state.get("windowCount") == 9
                and can_state.get("portalMeshCount") == 2
                and can_state.get("hardwareTriangles", 99999) <= 1500
                and can_state.get("addedTextures") == 0,
                can_state,
            )

            def b2_view(name, eye, target):
                folder = SHOTS / "r2_w2a_b2"
                folder.mkdir(exist_ok=True)
                ok = page.evaluate("a => window.__campusDebug.setCameraBlender(...a, false)", [eye, target])
                check(name + "_camera", bool(ok), [eye, target])
                page.evaluate(JS_WAIT_FRAMES, 12)
                save_shot(page, f"r2_w2a_b2/{name}.png")

            b2_view("canteen_pano", [365, 245.5, 1.6], [365, 273, 1.7])
            b2_view("canteen_north_n3", [365, 271, 1.55], [363, 275.912, 2.35])
            b2_view("canteen_east_win", [374, 262, 1.55], [379.912, 260, 2.35])
            save_shot(page, "v3_win_canteen.png")

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_can = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_can = record_tex_delta("canteen_exit", tex_can, base_tex)
            check(
                "canteen_exit_zero_leak",
                d_can == 0,
                {"delta": d_can, "tex": tex_can, "baseTex": base_tex},
            )

            # -------- 5. Gym Shot #8 --------
            ok_gym = page.evaluate("() => window.__campusDebug.enterInteriorAsync('gym')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            gym_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["gym"] = gym_state
            check(
                "gym_state",
                bool(ok_gym)
                and gym_state.get("activeRoomId") == "gym"
                and gym_state.get("windowCount") == 7
                and gym_state.get("portalMeshCount") == 2
                and gym_state.get("hardwareTriangles", 99999) <= 1500
                and gym_state.get("addedTextures") == 0,
                gym_state,
            )

            b2_view("gym_pano", [409, 250, 1.7], [434, 265, 4])
            b2_view("gym_west_win", [414, 258.5, 1.7], [407.088, 256.4, 2.58])
            b2_view("gym_hoops_scoreboard", [425, 249, 1.7], [425, 269, 4.5])
            b2_view("gym_boom", [417, 251, 1.7], [410, 260, 3.4])
            b2_view("gym_east_win", [436, 258.5, 1.7], [442.912, 263.6, 2.58])
            save_shot(page, "v3_win_gym.png")

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_gym = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_gym = record_tex_delta("gym_exit", tex_gym, base_tex)
            check(
                "gym_exit_zero_leak",
                d_gym == 0,
                {"delta": d_gym, "tex": tex_gym, "baseTex": base_tex},
            )

            # -------- 6. Art Studio Shot #9 --------
            ok_art = page.evaluate("() => window.__campusDebug.enterInteriorAsync('art_studio')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            art_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["art_studio"] = art_state
            check(
                "art_studio_state",
                bool(ok_art)
                and art_state.get("activeRoomId") == "art_studio"
                and art_state.get("windowCount") == 3
                and art_state.get("portalMeshCount") == 1
                and art_state.get("hardwareTriangles", 99999) <= 1500
                and art_state.get("addedTextures") == 0,
                art_state,
            )

            batch_view("art_pano", [520, 255.6, 1.65], [520, 264, 1.35])
            batch_view("art_east_win", [521.2, 258.2, 1.52], [524.112, 260.2, 2.05])

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_art = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_art = record_tex_delta("art_studio_exit", tex_art, base_tex)
            check(
                "art_studio_exit_zero_leak",
                d_art == 0,
                {"delta": d_art, "tex": tex_art, "baseTex": base_tex},
            )

            # -------- 7. Dorm Shot #10 --------
            ok_dorm = page.evaluate("() => window.__campusDebug.enterInteriorAsync('dorm')")
            page.evaluate(JS_WAIT_FRAMES, 14)
            dorm_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["dorm"] = dorm_state
            check(
                "dorm_state",
                bool(ok_dorm)
                and dorm_state.get("activeRoomId") == "dorm"
                and dorm_state.get("windowCount") == 1
                and dorm_state.get("portalMeshCount") == 1
                and dorm_state.get("hardwareTriangles", 99999) <= 1500
                and dorm_state.get("addedTextures") == 0,
                dorm_state,
            )

            batch_view("dorm_pano", [480, 257.55, 1.52], [480, 263.2, 1.45])
            batch_view("dorm_balcony", [480, 259, 1.52], [480, 268, 2.2])

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_dorm = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_dorm = record_tex_delta("dorm_exit", tex_dorm, base_tex)
            check(
                "dorm_exit_zero_leak",
                d_dorm == 0,
                {"delta": d_dorm, "tex": tex_dorm, "baseTex": base_tex},
            )

            # -------- 8. Auditorium Skip Check --------
            ok_aud = page.evaluate("() => window.__campusDebug.enterInteriorAsync('auditorium')")
            page.evaluate(JS_WAIT_FRAMES, 12)
            page.evaluate("() => window.__campusDebug.setMood('morning', true)")
            b3_view("auditorium_pano", [310, 248, 4.66], [310, 269, 2.5])
            b3_view("auditorium_reverse", [310, 268, 2.52], [310, 254, 2.6])
            aud_state = page.evaluate("() => window.__campusDebug.extensions.windows.getState()")
            results["roomStats"]["auditorium"] = aud_state
            check(
                "auditorium_skipped",
                bool(ok_aud)
                and aud_state.get("activeRoomId") is None
                and aud_state.get("windowCount") == 0,
                aud_state,
            )

            page.evaluate("() => window.__campusDebug.exitInterior()")
            page.evaluate(JS_WAIT_FRAMES, 18)
            tex_aud = page.evaluate("() => window.__campusDebug.getStats().activeTextureCount")
            d_aud = record_tex_delta("auditorium_exit", tex_aud, base_tex)
            check(
                "auditorium_exit_zero_leak",
                d_aud == 0,
                {"delta": d_aud, "tex": tex_aud, "baseTex": base_tex},
            )

            # -------- 9. Zero Errors --------
            debug_err_count = page.evaluate("() => window.__campusDebug.getErrorCount()")
            debug_errs = page.evaluate("() => window.__campusDebug.getErrors()")
            check(
                "zero_errors",
                len(console_errors) == 0
                and len(page_errors) == 0
                and debug_err_count == 0
                and len(failed_reqs) == 0,
                {
                    "consoleErrors": console_errors,
                    "shaderWarnings": console_warnings,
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

    report_path = SHOTS / "verify_v3_windows_report.json"
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nV3 WINDOWS VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    print(f"Report written to {report_path}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
