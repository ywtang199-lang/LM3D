"""Real input regressions at wing 3. One placement per case, no recovery keys."""
import json,sys,hashlib,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_r2_w1a import BROWSER_ARGS_GPU,JS_WEBGL_INFO,JS_WAIT_FRAMES
port=int(sys.argv[1])
out=Path(".cache/campus")/("motion-"+str(port))
out.mkdir(exist_ok=True)
errors=[]
report=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),errors=errors,cases={})
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,args=BROWSER_ARGS_GPU)
    p=browser.new_page(viewport={"width":1100,"height":620})
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda e:errors.append(e.text) if e.type=="error" else None)
    p.goto(f"http://127.0.0.1:{port}/west3.html")
    p.wait_for_function("window.__campusDebug?.isLoaded() && !window.__campusDebug.getStats().introVisible",timeout=120000)
    p.evaluate("()=>{window.d=window.__campusDebug; d.setQuality('high')}")
    report.update(browser=browser.version,gpu=p.evaluate(JS_WEBGL_INFO),sha256=hashlib.sha256(p.request.get(f"http://127.0.0.1:{port}/models/campus_exterior.glb").body()).hexdigest())
    def hold(key,ms):
        p.keyboard.down(key)
        p.wait_for_timeout(ms)
        p.keyboard.up(key)
        p.evaluate(JS_WAIT_FRAMES,3)
    def state():
        s=p.evaluate('d.getPlayerState()')
        return [*s["feetBlender"],s["lastGroundedMesh"],s["flying"]]
    for kind,x,y,h,heading in [
        ("wall",43,-10.4,4.27,0),("jump",38,-10.4,4.27,0),
        ("flying-wall",43,-10.4,4.27,0),("flying-window",38,-10.4,4.27,0),
        ("flying-glass",38,-11.8,4.27,180),("ceiling",38,-10.4,4.27,0),
        ("door",35.75,-10.4,4.27,0),("jump-door",35.75,-10.4,4.27,0),
        ("flying-door",35.75,-10.4,4.27,0),("flying-stair",33,-7,4.27,90)]:
        p.evaluate("a=>{d.teleportPlayerBlender(a.slice(0,3),a[3]);d.setPerspective('first')}",[x,y,h,heading])
        p.evaluate(JS_WAIT_FRAMES,12)
        if 'door' in kind:
            p.wait_for_function("d.extensions.west.state().some(r=>r.active && r.level==='F2' && r.building==='B4_TEACHING')")
        case=report["cases"][kind]=dict(start=state())
        if kind.startswith('flying') or kind=='ceiling':
            p.keyboard.press("Space")
            p.wait_for_timeout(70)
            p.keyboard.down("Space")
            p.wait_for_timeout(680 if kind=='ceiling' else 20)
            p.keyboard.up("Space")
            case["lift"]=state()
        if kind.startswith('jump'): p.keyboard.press('Space')
        if kind!='ceiling': hold('w',340 if kind.startswith('flying') else 850)
        case["push"]=state()
        if state()[-1]: hold('c',800)
        p.wait_for_timeout(400)
        case["landing"]=state()
        hold('s',700)
        case["back"]=state()
        print(kind,case,flush=True)
        (out/"report.json").write_text(json.dumps(report,indent=2))

    for kind,c in report["cases"].items():
        a,b,e=c["push"],c["landing"],c["back"]
        assert not b[-1] and abs(b[2]-4.27)<.06,(kind,b)
        assert not e[-1] and abs(e[2]-4.27)<.06,(kind,e)
        if "lift" in c: assert c["lift"][-1],kind
        if kind=="flying-glass":
            assert a[1]>-13.7 and e[1]>b[1]+1,kind
        elif kind=="flying-stair":
            assert a[0]<34.6 and e[0]<b[0]-1,kind
        elif kind=="ceiling":
            assert 5.5<a[2]<6.12,kind
        elif kind in ("door","jump-door"):
            assert a[1]>-8.36 and e[1]<-8.66,kind
        else:
            assert a[1]<-8.66 and e[1]<b[1]-1,kind
    assert not errors,errors
