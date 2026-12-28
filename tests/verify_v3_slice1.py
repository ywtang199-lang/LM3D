#!/usr/bin/env python3
"""V3 Free Mode Slice 1 Verification (Auditorium Piano Dual Mode + Preact UI + Mobile Touch)."""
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


def verify_exported_keys(keys, check):
    """Compare overlays with the actual GLB tops (2/3 mm lift, sub-3 mm pivot tolerance)."""
    import struct
    blob = (ROOT / "assets/models/interiors/auditorium.glb").read_bytes()
    size = struct.unpack_from("<I", blob, 12)[0]
    doc = json.loads(blob[20:20+size])
    piano = next(n for n in doc["nodes"] if n["name"] == "DECOR_PIANO_STAGE")
    tx, ty, tz = piano["translation"]

    def unpack(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        offset = size + 28 + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        fmt = {5121:"<B", 5123:"<H", 5125:"<I", 5126:"<fff"}[a["componentType"]]
        stride = v.get("byteStride", struct.calcsize(fmt))
        return [struct.unpack_from(fmt, blob, offset+i*stride) for i in range(a["count"])]

    physical_errors = []
    for prim in doc["meshes"][piano["mesh"]]["primitives"]:
        mat = doc["materials"][prim["material"]]["name"]
        if mat not in ("mat_piano_ivory", "mat_piano_ebony"):
            continue
        black = mat == "mat_piano_ebony"
        vertices = unpack(prim["attributes"]["POSITION"])
        points = [vertices[i] for i, in set(unpack(prim["indices"]))]
        for midi, x, y, z in keys:
            if (midi % 12 in (1,3,6,8,10)) != black:
                continue
            group = [(tx+a, -tz-c, ty+b) for a,b,c in points if b < .8 and abs(tx+a-x) < .0119]
            xs, ys, zs = zip(*group)
            physical_errors.append(max(abs((min(xs)+max(xs))/2-x), abs((min(ys)+max(ys))/2-y),
                                       abs(max(zs)+(0.003 if black else 0.002)-z)))
    check("exported_key_alignment", len(physical_errors) == 88 and max(physical_errors) < .003,
          [len(physical_errors), max(physical_errors)])


def run_verify() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    httpd, port = start_server()
    base_url = f"http://127.0.0.1:{port}/"
    results: dict[str, Any] = {"passed": True, "checks": {}, "errors": []}

    def check(name: str, ok: bool, detail: Any = None) -> None:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}: {detail}")
        if not ok:
            results["passed"] = False

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)

            # -------- 1. Desktop 1280x720 Verification --------
            ctx = browser.new_context(viewport={"width": 1280, "height": 720})
            page = ctx.new_page()
            console_errors: list[str] = []
            page_errors: list[str] = []
            requests: list[str] = []
            failed_responses: list[tuple[int, str]] = []

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("request", lambda req: requests.append(req.url))
            page.on("response", lambda res: failed_responses.append((res.status, res.url)) if res.status >= 400 else None)

            page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            page.evaluate(JS_WAIT_FRAMES, 20)

            audio_reqs = [u for u in requests if "/audio/" in u]
            interior_reqs = [u for u in requests if "/models/interiors/" in u]
            check("cold_start_zero_audio_reqs", len(audio_reqs) == 0, audio_reqs)
            check("cold_start_zero_interior_reqs", len(interior_reqs) == 0, interior_reqs)

            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.evaluate(JS_WAIT_FRAMES, 15)

            boot = page.evaluate("""() => {
              const d = window.__campusDebug;
              return {
                mode: d.extensions?.runtime?.getActiveMode?.(),
                hasPiano: Boolean(d.extensions?.piano),
                tex: d.getStats().activeTextureCount,
                quality: d.getStats().quality,
              };
            }""")
            check("desktop_boot_free_mode", boot["mode"] == "free" and boot["hasPiano"], boot)
            check("desktop_quality_high", boot["quality"] == "high", boot["quality"])
            base_tex = boot["tex"]

            # Enter auditorium
            ok_enter = page.evaluate("() => window.__campusDebug.enterInteriorAsync('auditorium')")
            page.evaluate(JS_WAIT_FRAMES, 20)
            check("enter_auditorium", bool(ok_enter), ok_enter)

            aud_idle = page.evaluate("""() => ({
              chipVisible: Boolean(document.querySelector('.v3-aud-chip')),
              piano: window.__campusDebug.extensions.piano.getState(),
              screenOverrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
            })""")
            check(
                "auditorium_led_and_chip",
                aud_idle["chipVisible"] and aud_idle["piano"]["ledUpdates"] >= 1 and aud_idle["screenOverrides"] >= 1,
                {
                    "chipVisible": aud_idle["chipVisible"],
                    "ledUpdates": aud_idle["piano"]["ledUpdates"],
                    "screenOverrides": aud_idle["screenOverrides"],
                },
            )

            from verify_r2_w1a import JS_AUTOPILOT_INSTALL
            page.evaluate(JS_AUTOPILOT_INSTALL)
            batch = SHOTS / "r2_w2a_b3"
            batch.mkdir(exist_ok=True)

            def feet():
                return page.evaluate("() => window.__campusDebug.getPlayerState().feetBlender")

            def at(name, expected, tolerance=.06):
                pos = feet()
                check(name, max(abs(a-b) for a,b in zip(pos, expected)) < tolerance, pos)

            def walk(name, points):
                path = [dict(x=x, y=y, tol=.13) for x, y in points]
                page.evaluate("path => window.__r2w.start({path, autopilot:true, headingDeg:0})", path)
                page.keyboard.down("KeyW")
                try:
                    page.wait_for_function("() => window.__r2w.poll().done", timeout=30000)
                finally:
                    page.keyboard.up("KeyW")
                result = page.evaluate("() => window.__r2w.stop()")
                page.evaluate(JS_WAIT_FRAMES, 8)
                check(name, result["reason"] == "completed" and result["wpIndex"] == len(path),
                      [result["reason"], result["wpIndex"], feet()])

            at("auditorium_spawn", [310,248,3.06])
            check("spawn_no_trigger", not aud_idle["piano"]["nearRow5"] and not aud_idle["piano"]["nearPiano"])
            keys = page.evaluate("() => window.__campusDebug.extensions.piano.getKeyCentersBlender()")
            white = 0
            errors = []
            for midi, x, y, z in keys:
                black = midi % 12 in (1, 3, 6, 8, 10)
                expected_x = 304.18 + (white if black else white+.5)*1.24/52
                errors.append(max(abs(x-expected_x), abs(y-(267.822 if black else 267.795)),
                                  abs(z-(1.705 if black else 1.686))))
                white += int(not black)
            check("88_key_centers", [k[0] for k in keys] == list(range(21,109))
                  and white == 52 and max(errors) < .0001, max(errors))
            verify_exported_keys(keys, check)
            walk("central_aisle", [(310,260.4)])
            at("row5_approach", [310,260.4,.72], .32)
            check("near_row5", page.evaluate("() => window.__campusDebug.extensions.piano.getState().nearRow5"))
            # Start auto-play & sit in Row 5
            page.evaluate("""() => {
              const p = window.__campusDebug.extensions.piano;
              p.startAutoPlay('luming');
              p.sitInRow5();
            }""")
            time.sleep(0.9)
            page.evaluate(JS_WAIT_FRAMES, 25)
            row5_state = page.evaluate("() => window.__campusDebug.extensions.piano.getState()")
            check(
                "auto_play_row5_and_lazy_piano_samples",
                row5_state["playing"]
                and row5_state["seatedRow5"]
                and row5_state["ledUpdates"] >= 2
                and row5_state["sampleCount"] == 7,
                {
                    "playing": row5_state["playing"],
                    "seatedRow5": row5_state["seatedRow5"],
                    "ledUpdates": row5_state["ledUpdates"],
                    "sampleCount": row5_state["sampleCount"],
                    "track": row5_state["activeTrackTitle"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice1_auditorium_row5.png"))

            page.screenshot(path=str(batch / "auditorium_row5.png"))
            at("row5_seat", [311.075,260.4,.72])
            page.keyboard.press("KeyE")
            page.evaluate(JS_WAIT_FRAMES, 10)
            at("row5_return", [310,260.4,.72])
            walk("west_stage_stairs", [(310,264.92),(302.25,264.92),(302.25,267.6),(305.8,267.6)])
            at("piano_approach", [305.8,267.6,.92], .35)
            check("near_piano", page.evaluate("() => window.__campusDebug.extensions.piano.getState().nearPiano"))
            saved_feet = feet()
            # Open manual mode, test recording & KeyE capture (must NOT exit auditorium!)
            page.evaluate("""() => {
              const p = window.__campusDebug.extensions.piano;
              p.openManual();
              p.toggleRecord();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 10)
            for code in ("KeyZ", "KeyC", "KeyB", "KeyQ", "KeyE"):
                page.keyboard.down(code)
                time.sleep(0.08)
                page.keyboard.up(code)
                time.sleep(0.04)
            page.evaluate("() => window.__campusDebug.extensions.piano.toggleRecord()")
            page.evaluate(JS_WAIT_FRAMES, 10)

            # Hold a C-major chord for visual screenshot of glowing keys + Preact dock
            page.evaluate("""() => {
              const p = window.__campusDebug.extensions.piano;
              p.pressKey(60);
              p.pressKey(64);
              p.pressKey(67);
              p.pressKey(72);
            }""")
            page.evaluate(JS_WAIT_FRAMES, 12)
            manual_state = page.evaluate("""() => ({
              activeInterior: window.__campusDebug.getActiveInterior(),
              dockVisible: Boolean(document.querySelector('.v3-piano-dock')),
              keyCapture: window.__campusDebug.extensions.runtime.getDiagnostics().keyCapture,
              piano: window.__campusDebug.extensions.piano.getState(),
              memoryRaw: window.localStorage.getItem('lsmxh_v3_shared_memory_v1'),
            })""")
            check(
                "manual_play_record_and_keycapture",
                manual_state["activeInterior"] == "auditorium"
                and manual_state["dockVisible"]
                and manual_state["keyCapture"] == "free/piano/manual"
                and len(manual_state["piano"]["recordings"]) >= 1
                and "piano.recordings" in (manual_state["memoryRaw"] or ""),
                {
                    "activeInterior": manual_state["activeInterior"],
                    "dockVisible": manual_state["dockVisible"],
                    "keyCapture": manual_state["keyCapture"],
                    "recordings": len(manual_state["piano"]["recordings"]),
                    "activeMidis": manual_state["piano"]["activeMidis"],
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice1_piano_manual.png"))

            at("piano_bench", [304.8,267.2,.92])
            page.screenshot(path=str(batch / "auditorium_piano_keys.png"))
            # Press Escape -> closes piano panel cleanly without leaving auditorium
            page.keyboard.press("Escape")
            page.evaluate(JS_WAIT_FRAMES, 10)
            at("bench_return", saved_feet)
            after_esc = page.evaluate("""() => ({
              activeInterior: window.__campusDebug.getActiveInterior(),
              panelOpen: window.__campusDebug.extensions.piano.getState().panelOpen,
              keyCapture: window.__campusDebug.extensions.runtime.getDiagnostics().keyCapture,
            })""")
            check(
                "escape_closes_piano_panel",
                after_esc["activeInterior"] == "auditorium"
                and not after_esc["panelOpen"]
                and after_esc["keyCapture"] is None,
                after_esc,
            )

            # Start auto-play then exit auditorium -> exterior 600 Hz muffled bleed + 0 texture leak
            page.evaluate("""() => {
              window.__campusDebug.extensions.piano.startAutoPlay('farewell');
              window.__campusDebug.exitInterior();
            }""")
            page.evaluate(JS_WAIT_FRAMES, 25)
            after_exit = page.evaluate("""() => ({
              activeInterior: window.__campusDebug.getActiveInterior(),
              tex: window.__campusDebug.getStats().activeTextureCount,
              screenOverrides: window.__campusDebug.extensions.runtime.getDiagnostics().activeScreenOverrides,
              bleedPillVisible: Boolean(document.querySelector('.v3-bleed-pill')),
              piano: window.__campusDebug.extensions.piano.getState(),
            })""")
            check(
                "exterior_bleed_and_zero_tex_leak",
                after_exit["activeInterior"] is None
                and after_exit["tex"] == base_tex
                and after_exit["screenOverrides"] == 0
                and after_exit["bleedPillVisible"]
                and after_exit["piano"]["exteriorBleedActive"]
                and after_exit["piano"]["exteriorBleedDist"] < 20.0,
                {
                    "tex": after_exit["tex"],
                    "base_tex": base_tex,
                    "screenOverrides": after_exit["screenOverrides"],
                    "bleedPillVisible": after_exit["bleedPillVisible"],
                    "bleedDist": round(after_exit["piano"]["exteriorBleedDist"], 2),
                },
            )
            page.screenshot(path=str(SHOTS / "v3_slice1_exterior_bleed.png"))
            page.evaluate("() => window.__campusDebug.extensions.piano.stopPlayback()")

            debug_errs = page.evaluate("() => window.__campusDebug.getErrors()")
            check("desktop_zero_errors", not console_errors and not page_errors and not failed_responses and not debug_errs, {
                "console": console_errors,
                "page": page_errors,
                "http4xx5xx": failed_responses,
                "debug": debug_errs,
            })
            ctx.close()

            # -------- 2. Mobile Coarse-Pointer Verification (390x844) --------
            m_ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                has_touch=True,
                is_mobile=True,
                device_scale_factor=2,
            )
            m_page = m_ctx.new_page()
            m_errs: list[str] = []
            m_page.on("console", lambda msg: m_errs.append(msg.text) if msg.type == "error" else None)
            m_page.on("pageerror", lambda err: m_errs.append(str(err)))
            m_page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
            m_page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=90000)
            m_page.evaluate("() => window.__campusDebug.dismissIntro()")
            time.sleep(0.65)
            m_page.evaluate(JS_WAIT_FRAMES, 18)

            mobile_state = m_page.evaluate("""() => ({
              quality: window.__campusDebug.getStats().quality,
              touchLayer: Boolean(document.querySelector('.v3-touch-layer')),
              joyZone: Boolean(document.querySelector('.v3-joy-zone')),
              jumpBtn: Boolean(document.querySelector('.v3-touch-btn.is-jump')),
              debugErrors: window.__campusDebug.getErrorCount(),
            })""")
            check(
                "mobile_auto_low_and_touch_controls",
                mobile_state["quality"] == "low"
                and mobile_state["touchLayer"]
                and mobile_state["joyZone"]
                and mobile_state["jumpBtn"]
                and mobile_state["debugErrors"] == 0
                and len(m_errs) == 0,
                {"state": mobile_state, "errors": m_errs},
            )
            m_page.screenshot(path=str(SHOTS / "v3_slice1_mobile_touch.png"))
            m_ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    (SHOTS / "verify_v3_slice1_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSLICE 1 VERIFY: {'ALL PASS' if results['passed'] else 'FAILED'}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
