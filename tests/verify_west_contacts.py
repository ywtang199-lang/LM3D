"""V4.5 west classrooms. Place once per case, then move only by keyboard."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from verify_r2_w1a import BROWSER_ARGS_GPU, JS_WEBGL_INFO, JS_WAIT_FRAMES

url = "http://127.0.0.1:4245/"
corners = "--corners" in sys.argv
out = Path(".cache/campus") / ("west-corners.json" if corners else "west-contacts.json")
routes = [("corner",36.25,.15,-45)] if corners else [
    ("board",36.25,-4.7,-90), ("wall",43,-10.4,0),
    ("door",35.75,-10.4,0), ("rail",38,-11.8,180)]
errors = []
report = dict(commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              errors=errors, cases={}, hashes={})
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
    p = browser.new_page(viewport={"width": 1100, "height": 620})
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
    p.goto(url + "west3.html")
    p.wait_for_function("window.__campusDebug?.isLoaded() && !window.__campusDebug.getStats().introVisible", timeout=120000)
    p.evaluate("()=>{window.d=window.__campusDebug; d.setQuality('high')}")
    report.update(browser=browser.version, gpu=p.evaluate(JS_WEBGL_INFO))
    for path in ["models/campus_exterior.glb", *p.eval_on_selector_all("script[src]", "els=>els.map(e=>e.src)")]:
        report["hashes"][path] = hashlib.sha256(p.request.get(path if path.startswith("http") else url+path).body()).hexdigest()

    def hold(key, ms):
        p.keyboard.down(key)
        p.wait_for_timeout(ms)
        p.keyboard.up(key)
        p.evaluate(JS_WAIT_FRAMES, 3)
        return p.evaluate("d.getPlayerBlenderPos()")

    for number in range(2, 6):
        bid = f"B{7-number}_TEACHING"
        offset = (number-3)*25
        for level, z in [("F1", .42), ("F2", 4.27)]:
            room = bid+"-"+level
            report["hashes"][room] = hashlib.sha256(p.request.get(url+"models/west-"+room+".glb").body()).hexdigest()
            for name, x, y, yaw in routes:
                if name == "rail" and level == "F1":
                    continue  # open ground-floor approach
                key = room+"-"+name
                p.evaluate("a=>{d.teleportPlayerBlender(a.slice(0,3),a[3]);d.setPerspective('first')}", [x,y+offset,z,yaw])
                if name in ("board", "door", "corner"):
                    p.wait_for_function("a=>d.extensions.west.state().some(r=>r.active && r.level===a[0] && r.building===a[1])", arg=[level,bid])
                p.evaluate(JS_WAIT_FRAMES, 10)
                start = p.evaluate("d.getPlayerBlenderPos()")
                push = hold("w", 850)
                back = hold("s", 700 if name != "board" else 350)
                u, v = push[1]-offset, back[1]-offset
                ok = {"board":35.27 <= push[0] < 35.9 and back[0]-push[0]>.5,
                      "corner":34.8 < push[0] < 35.5 and 1 < u < 1.65 and v < u-.5 and back[0] > push[0]+.5,
                      "wall":-10 < u < -8.66 and v < u-1,
                      "door":u > -8.36 and v < -8.66,
                      "rail":-13.7 < u < -12 and v > u+1}[name]
                ok = ok and all(abs(pos[2]-z)<.06 for pos in (start,push,back))
                report["cases"][key] = dict(start=start,push=push,back=back,ok=ok)
                if not ok:
                    errors.append(key)
                print(key, ok, push, back, flush=True)
                out.write_text(json.dumps(report,indent=2),encoding="utf8")
    assert not errors, errors
