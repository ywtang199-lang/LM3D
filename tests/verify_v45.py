"""Compare V4.4 and V4.5 room retention, then walk the north loop."""
import hashlib, json, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_r2_w1a import JS_AUTOPILOT_INSTALL, JS_WAIT_FRAMES, BROWSER_ARGS_GPU, JS_WEBGL_INFO

out = Path(".cache/campus/v45/check")
out.mkdir(exist_ok=True)
errors = []
report = dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),errors=errors)
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True,args=BROWSER_ARGS_GPU)
    page = browser.new_page(viewport={"width":1100,"height":620})
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda e:errors.append(e.text) if e.type=="error" else None)
    def place(pos,heading=0,view="first"):
        page.evaluate("a=>{d.teleportPlayerBlender(a.pos,a.heading); d.setPerspective(a.view)}",dict(pos=pos,heading=heading,view=view))
        page.evaluate(JS_WAIT_FRAMES,15)
    def snap(name):
        page.screenshot(path=out/(name+".png"))
    def save():
        (out/"report.json").write_text(json.dumps(report,indent=2))
    for v in (44,45):
        model = Path(f".cache/campus/v{v}/dist/models/campus_exterior.glb")
        page.goto(f"http://127.0.0.1:42{v}/west3.html")
        page.wait_for_function("window.__campusDebug?.isLoaded() && !window.__campusDebug.getStats().introVisible",timeout=100000)
        page.evaluate("()=>{window.d=window.__campusDebug;d.setQuality('high');d.setMood('morning')}")
        report.update(browser=browser.version,gpu=page.evaluate(JS_WEBGL_INFO))
        state = "d.extensions.west.state().find(r=>r.building==='B4_TEACHING' && r.level==='F2')"
        place([38,-4,4.27],210)
        page.wait_for_function(state+".active")
        page.evaluate("()=>d.setFlying(true)")
        page.keyboard.down("Space")
        try:
            page.wait_for_function("d.getPlayerBlenderPos()[2]>5.84",timeout=2500)
        finally:
            page.keyboard.up("Space")
        page.evaluate(JS_WAIT_FRAMES,10)
        report[str(v)]=dict(sha256=hashlib.sha256(model.read_bytes()).hexdigest(),pos=page.evaluate("d.getPlayerBlenderPos()"),state=page.evaluate(state))
        print(report[str(v)],flush=True)
        snap(str(v)+"-room")
        save()
        if v==45:
            page.keyboard.press("u")
            page.evaluate(JS_WAIT_FRAMES,12)
            report["escape"]=page.evaluate("d.getPlayerBlenderPos()")
            print("escape",report["escape"],flush=True)
        place([38,-10.3,4.27],185)
        snap(str(v)+"-glass")
    # A player arriving behind the gate must be able to escape even if the asset is corrupt.
    place([-12,51,.944])
    url = "**/west-B4_TEACHING-F2.glb"
    page.route(url,lambda route:route.fulfill(status=200,body=b"bad model"))
    place([38,-4,4.27])
    page.wait_for_function("d.getPlayerBlenderPos()[1]<-9.9",timeout=5000)
    report["failedRoomEscape"]=page.evaluate("d.getPlayerBlenderPos()")
    page.unroute(url)
    place([-12,51,.944])
    place([35.75,-10.06,4.27])
    page.wait_for_function(state+".active")
    report["retry"]=page.evaluate(state)
    page.evaluate(JS_AUTOPILOT_INSTALL)
    def walk(name,path,height):
        page.evaluate("path=>window.__r2w.start({path,autopilot:true,tol:.22})",[dict(x=x,y=y) for x,y in path])
        page.keyboard.down("w")
        try:
            page.wait_for_function("window.__r2w.poll().done",timeout=90000)
        finally:
            page.keyboard.up("w")
        result=page.evaluate("window.__r2w.stop()")
        end=result["samples"][-1]
        report[name]=dict(reason=result["reason"],end=end,reached=result["wpIndex"],points=len(path))
        print(name,report[name],flush=True)
        if result["wpIndex"]!=len(path) or abs(end["z"]-height)>.1 or not end["grounded"]: errors.append(name)
        save()
        snap(name)
    place([-12,51,.944])
    snap("north")
    walk("court-return",[(-12,55),(-12,60.6),(-12,67),(-12,60.6),(-12,55),(-12,51)],.944)
    place([-12,51,.944],0,"third")
    walk("court-to-dorm",[(-12,60.6),(-12,67),(20.7,67),(20.7,61.55),(56,61.55)],2.505)
    walk("dorm",[(56,61.55),(56,63.2)],3.065)
    walk("canteen",[(56,61.55),(20.7,61.55),(20.7,67),(-16,67)],2.725)
    if not errors:
        walk("return",[(-12,67),(-12,60.6),(-12,55),(-12,51)],.944)
    assert report["45"]["state"]["active"] and abs(report["escape"][1]+10.06)<.1 and not errors,report
