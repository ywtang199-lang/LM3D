"""Exercise delayed, cancelled, invalid, and repeated west room loads in the game."""
import functools
import http.server
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_v42_walk import QuietHandler, git_commit, sha256_file
from verify_r2_w1a import BROWSER_ARGS_GPU, JS_WAIT_FRAMES, JS_WEBGL_INFO

root = Path(__file__).resolve().parents[1] / ".cache/campus/v43"
out = root/"stream"
out.mkdir(exist_ok=True)
dist = root/"dist"
release = threading.Event()


class FaultServer(QuietHandler):
    mode = "delay"

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.endswith("/west-F1.glb"):
            if self.mode == "delay":
                release.wait(20)
            elif self.mode == "wrong":
                self.path = "/models/west-F2.glb"
        try:
            super().do_GET()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass


errors, requests = [], []
report = dict(commit=git_commit(), errors=errors, requests=requests, hashes={
    f.name:sha256_file(f) for f in (dist/"models").glob("*.glb")}, states={})
with http.server.ThreadingHTTPServer(("127.0.0.1",0), functools.partial(FaultServer,directory=str(dist))) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser = pw.chromium.launch(headless=True,args=BROWSER_ARGS_GPU)
    p = browser.new_page(viewport={"width":1440,"height":810})
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    p.on("request",lambda req:requests.append(req.url.split("/")[-1]) if ".glb" in req.url else None)

    def record(label):
        state = p.evaluate("() => [states(),...d.extensions.west.resources(),d.getPlayerBlenderPos()]")
        print(label,state,flush=True)
        report["states"][label]=state
        return state

    def place(x,y,z):
        p.evaluate("pos => d.teleportPlayerBlender(pos,0)",[x,y,z])
        p.evaluate(JS_WAIT_FRAMES,5)

    def wait(expr):
        p.wait_for_function("() => "+expr,timeout=15000)

    try:
        p.goto(f"http://127.0.0.1:{server.server_port}/")
        p.wait_for_function("window.__campusDebug?.isLoaded() || window.__campusDebug?.getStats().loadError",timeout=160000)
        p.evaluate("() => {window.d=window.__campusDebug; window.states=d.extensions.west.state}")
        assert p.evaluate("d.isLoaded()"),p.evaluate("d.getStats().loadError")
        p.evaluate("d.dismissIntro()")
        p.evaluate(JS_WAIT_FRAMES,32)
        p.screenshot(path=out/"start.png")
        report.update(browser=browser.version,gpu=p.evaluate(JS_WEBGL_INFO))
        assert requests == ["campus_exterior.glb"],requests
        base=record("cold")
        place(35.75,39,.42)
        wait("states()[0].pending")
        p.keyboard.down("w")
        p.evaluate(JS_WAIT_FRAMES,45)
        p.keyboard.up("w")
        pending=record("closed")
        assert pending[0][0]["closed"] and 40.8<pending[-1][1]<41.4
        p.keyboard.down("s")
        p.wait_for_function("d.getPlayerBlenderPos()[1]<39.5",timeout=6000)
        p.keyboard.up("s")
        p.evaluate("d.setHeadingBlenderDeg(90)")
        p.keyboard.down("w")
        p.wait_for_function("d.getPlayerBlenderPos()[0]>44",timeout=6000)
        p.keyboard.up("w")
        wait("!states()[0].pending")
        release.set()
        p.evaluate(JS_WAIT_FRAMES,24)
        assert not record("cancelled")[0][0]["active"]
        FaultServer.mode="wrong"
        place(35.75,39,.42)
        wait("!!states()[0].error")
        assert record("rejected")[0][0]["closed"]
        FaultServer.mode="normal"
        place(35.75,40.6,.42)
        wait("states()[0].active")
        p.evaluate(JS_WAIT_FRAMES,20)
        active = record("retry")
        assert active[1] > base[1] and active[2] > base[2]
        p.screenshot(path=out/"open.png")
        for i in range(3):
            for key, goal in (("w",">42.6"),("s","<40.4")):
                p.keyboard.down(key)
                try:
                    p.wait_for_function("d.getPlayerBlenderPos()[1]"+goal,timeout=4000)
                finally:
                    p.keyboard.up(key)
        assert record("threshold")[0][0]["attempts"]==3
        place(35.75,39,4.27)
        wait("states()[1].active && !states()[0].active")
        record("upper")
        place(32.6,33.4,0)
        wait("states().every(s=>!s.active && !s.pending)")
        p.evaluate(JS_WAIT_FRAMES,20)
        after=record("released")
        for i in range(2):
            place(35.75,39,.42)
            wait("states()[0].active")
            place(32.6,33.4,0)
            p.evaluate(JS_WAIT_FRAMES,20)
        again=record("repeat")
        assert again[1:4]==after[1:4]==base[1:4],(base,after,again)
        assert p.evaluate("d.enterInteriorAsync('classroom')")
        assert p.evaluate("d.getActiveInterior()")=="classroom"
        assert p.evaluate("d.exitInterior()")
        assert not p.evaluate("d.getActiveInterior()")
        errors.extend(p.evaluate("d.getErrors()"))
        assert not errors,errors
        report["ok"]=True
    finally:
        release.set()
        (out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        browser.close()
        server.shutdown()
