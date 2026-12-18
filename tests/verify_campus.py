"""Real-browser Playwright verification & multi-angle screenshot capture for the campus 3D MVP."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS_DIR = ROOT / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
PORT = 4173
URL = f"http://127.0.0.1:{PORT}/"


def wait_for_server(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.35)
    return False


def main() -> int:
    # Serve built dist/ (exact production bundle check!)
    dist_dir = ROOT / "dist"
    if not (dist_dir / "index.html").exists():
        print("ERROR: dist/index.html missing. Run `npm run build` first.")
        return 1

    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1", "--directory", str(dist_dir)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    console_errors: list[str] = []
    page_errors: list[str] = []
    results: dict = {}

    try:
        if not wait_for_server(URL):
            print("ERROR: Static preview server did not start in time.")
            return 1

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--disable-dev-shm-usage",
                ],
            )
            page = browser.new_page(viewport={"width": 1280, "height": 720})

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            print(f"Opening {URL} ...")
            page.goto(URL, wait_until="domcontentloaded", timeout=30000)

            # Wait up to 90s for WebGL + campus.glb load (SwiftShader CPU shader compile can take several seconds)
            page.wait_for_function("() => Boolean(window.__campusDebug && window.__campusDebug.isLoaded())", timeout=90000)
            time.sleep(1.2)

            # Dismiss intro overlay if visible
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            time.sleep(0.8)

            def wait_frames(n: int = 8) -> None:
                page.evaluate(f"""() => new Promise(res => {{
                    let i = 0;
                    const step = () => {{ if (++i >= {n}) res(); else requestAnimationFrame(step); }};
                    requestAnimationFrame(step);
                }})""")

            wait_frames(12)

            # 1. Capture Player FPS spawn view (1st person)
            page.evaluate("() => window.__campusDebug.setViewpoint('spawn')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_fps_spawn.png"))
            print("Saved game_fps_spawn.png")

            # 2. Aerial overview
            page.evaluate("() => window.__campusDebug.setViewpoint('aerial')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_aerial.png"))
            print("Saved game_aerial.png")

            # 3. Teaching building front
            page.evaluate("() => window.__campusDebug.setViewpoint('teaching_front')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_teaching_front.png"))
            print("Saved game_teaching_front.png")

            # 4. Courtyard pergola walkway
            page.evaluate("() => window.__campusDebug.setViewpoint('courtyard')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_courtyard.png"))
            print("Saved game_courtyard.png")

            # 5. Football field & track + NW complex + flagpoles
            page.evaluate("() => window.__campusDebug.setViewpoint('field')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_field.png"))
            print("Saved game_field.png")

            # 6. Basketball courts
            page.evaluate("() => window.__campusDebug.setViewpoint('basketball')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_basketball.png"))
            print("Saved game_basketball.png")

            # 7. Iconic Main Gate Sign Wall
            page.evaluate("() => window.__campusDebug.setViewpoint('gate_front')")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_gate_front.png"))
            print("Saved game_gate_front.png")

            # 8. Reflecting pond looking NE across B6 white/blue cube & teaching wings
            page.evaluate("() => window.__campusDebug.setCameraBlender([4.5, -78.0, 1.8], [22.0, -22.0, 6.5], false)")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_pond_wings.png"))
            print("Saved game_pond_wings.png")

            # 8b. User-requested landmarks: Rockery + Koi Pond (假山配池塘) & Garbage Station (垃圾站)
            page.evaluate("() => window.__campusDebug.setCameraBlender([70.0, -45.5, 2.2], [84.5, -28.5, 1.6], true)")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_rockery_pond.png"))
            print("Saved game_rockery_pond.png")

            page.evaluate("() => window.__campusDebug.setCameraBlender([-92.0, 39.0, 2.0], [-101.0, 53.5, 1.8], true)")
            wait_frames(10)
            page.screenshot(path=str(SHOTS_DIR / "game_garbage_station.png"))
            print("Saved game_garbage_station.png")

            # 9. Golden Sunset & Blue-Hour Dusk atmosphere screenshots (if supported)
            has_moods = page.evaluate("() => typeof window.__campusDebug.setMood === 'function'")
            if has_moods:
                page.evaluate("() => window.__campusDebug.setMood('sunset')")
                page.evaluate("() => window.__campusDebug.setViewpoint('field')")
                wait_frames(10)
                page.screenshot(path=str(SHOTS_DIR / "game_sunset_field.png"))
                print("Saved game_sunset_field.png")

                page.evaluate("() => window.__campusDebug.setMood('dusk')")
                page.evaluate("() => window.__campusDebug.setCameraBlender([4.5, -78.0, 1.8], [22.0, -22.0, 6.5], false)")
                wait_frames(10)
                page.screenshot(path=str(SHOTS_DIR / "game_dusk_pond.png"))
                print("Saved game_dusk_pond.png")

                page.evaluate("() => window.__campusDebug.setViewpoint('gate_front')")
                wait_frames(10)
                page.screenshot(path=str(SHOTS_DIR / "game_dusk_gate.png"))
                print("Saved game_dusk_gate.png")

                # 10. Clean HUD-hidden cinematic aerial in Golden Sunset
                page.evaluate("() => window.__campusDebug.setMood('sunset')")
                page.evaluate("() => window.__campusDebug.setViewpoint('aerial')")
                page.evaluate("() => typeof window.__campusDebug.setHudVisible === 'function' && window.__campusDebug.setHudVisible(false)")
                wait_frames(10)
                page.screenshot(path=str(SHOTS_DIR / "game_sunset_aerial_clean.png"))
                print("Saved game_sunset_aerial_clean.png")

                page.evaluate("() => typeof window.__campusDebug.setHudVisible === 'function' && window.__campusDebug.setHudVisible(true)")
                page.evaluate("() => window.__campusDebug.setMood('morning')")
                wait_frames(6)

            # Functional tests: movement, collision, quality toggle, stats, bounds
            stats = page.evaluate("() => window.__campusDebug.getStats()")
            debug_err_count = page.evaluate("() => window.__campusDebug.getErrorCount()")
            debug_errors = page.evaluate("() => window.__campusDebug.getErrors()")
            mesh_bounds = page.evaluate("() => typeof window.__campusDebug.getMeshSampleBounds === 'function' ? window.__campusDebug.getMeshSampleBounds() : null")

            # Test solid collision walking directly into B5_TEACHING south facade (y=-37.75, x=39)
            collision_res = page.evaluate("() => window.__campusDebug.testCollisionStep([39.0, -42.0, 0.0], [39.0, -32.0, 0.0])")

            # Test live WASD input from spawn
            page.evaluate("() => window.__campusDebug.teleportPlayerBlender([2.0, -82.0, 0.0], 0)")
            wait_frames(4)
            pos_before = page.evaluate("() => window.__campusDebug.getPlayerBlenderPos()")
            page.keyboard.down("w")
            time.sleep(0.55)
            page.keyboard.up("w")
            wait_frames(4)
            pos_after = page.evaluate("() => window.__campusDebug.getPlayerBlenderPos()")

            # Test quality toggle low -> high
            page.evaluate("() => window.__campusDebug.setQuality('low')")
            wait_frames(5)
            page.evaluate("() => window.__campusDebug.setQuality('high')")
            wait_frames(5)

            results = {
                "stats": stats,
                "debugErrorCount": debug_err_count,
                "debugErrors": debug_errors,
                "consoleErrors": console_errors,
                "pageErrors": page_errors,
                "collisionTest": collision_res,
                "wasdBefore": pos_before,
                "wasdAfter": pos_after,
                "meshSampleBounds": mesh_bounds,
            }
            (SHOTS_DIR / "verify_report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(results, indent=2, ensure_ascii=False))
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except Exception:
            server.kill()

    if page_errors or console_errors or results.get("debugErrorCount", 0) > 0:
        print("WARNING: Runtime errors detected!")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
