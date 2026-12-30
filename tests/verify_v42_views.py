"""Capture the same eight real game views of the baseline and V4.2 candidate."""
import functools
import http.server
import json
from pathlib import Path
import statistics
import sys
import threading

from playwright.sync_api import sync_playwright
from verify_v42_walk import QuietHandler, git_commit, sha256_file
from verify_r2_w1a import BROWSER_ARGS_GPU, JS_WAIT_FRAMES, JS_WEBGL_INFO

ROOT = Path(__file__).resolve().parents[1]
trial = ROOT/".cache/campus/v42"
before = "--before" in sys.argv
dist = ROOT/"dist" if before else trial/"dist"
out = trial/("before" if before else "views")
out.mkdir(parents=True, exist_ok=True)
views = {
    "entry": ([32.6, 30.2, 1.62], [32.6, 42, 2.5]),
    "stairs": ([30, 41.9, 2.04], [30.8, 49, 3.1]),
    "turn": ([30.25, 50.8, 3.965], [33.1, 45, 5]),
    "exit": ([33.15, 44.9, 5.89], [35.75, 40.6, 5.45]),
    "door": ([35.3, 38, 2.04], [36, 44, 1.85]),
    "room": ([40.9, 42.45, 2.08], [35.6, 47.5, 1.96]),
    "window": ([38, 50.8, 5.89], [38, 61, 5.1]),
    "facade": ([38, 59, 5.65], [37, 50, 4.2]),
}
errors = []
report = dict(commit=git_commit(), sha256=sha256_file(dist/"models/campus_exterior.glb"),
              viewport=[1440,810], errors=errors, views={})
handler = functools.partial(QuietHandler, directory=str(dist))
with http.server.ThreadingHTTPServer(("127.0.0.1",0), handler) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
    page = browser.new_page(viewport={"width":1440,"height":810})
    page.on("console", lambda msg: errors.append(msg.text) if msg.type=="error" else None)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_function("window.__campusDebug?.isLoaded()", timeout=180000)
    page.evaluate("() => {window.d=window.__campusDebug; d.dismissIntro(); d.setQuality('high'); d.setHudVisible(false)}")
    report.update(browser=browser.version, gpu=page.evaluate(JS_WEBGL_INFO))
    for mood in ("morning","dusk"):
        page.evaluate("m => d.setMood(m)", mood)
        page.evaluate(JS_WAIT_FRAMES, 60)
        for name, camera in views.items():
            key = mood+"-"+name
            assert page.evaluate("c => d.setCameraBlender(...c)", camera)
            page.evaluate(JS_WAIT_FRAMES, 24)
            page.screenshot(path=out/(key+".png"))
            stats = page.evaluate("d.getStats()")
            if name in ("room","stairs"):
                page.evaluate(JS_WAIT_FRAMES, 60)
                frames = page.evaluate("""async () => {
                  const times = [];
                  for(let i=0;i<=120;i++) times.push(await new Promise(requestAnimationFrame));
                  return times.slice(1).map((v,i)=>v-times[i]);
                }""")
                stats.update(medianMs=statistics.median(frames),p95Ms=sorted(frames)[113],
                             meanFps=1000/statistics.mean(frames))
            report["views"][key]=dict(camera=camera,stats=stats)
    errors.extend(page.evaluate("d.getErrors()"))
    browser.close()
    server.shutdown()
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
print(out, errors)
if errors:
    sys.exit(1)
