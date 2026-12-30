"""Repeatable wing 3 board-edge approach, camera clearance and retreat."""
import hashlib,json,subprocess,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_r2_w1a import BROWSER_ARGS_GPU,JS_WEBGL_INFO,JS_WAIT_FRAMES
out=Path(".cache/campus/board")/sys.argv[1]
out.mkdir(parents=True,exist_ok=True)
errors=[]
report=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),errors=errors,cases={})
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=True,args=BROWSER_ARGS_GPU)
    p=b.new_page(viewport=dict(width=1000,height=548))
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda e:errors.append(e.text) if e.type=="error" else None)
    url="http://127.0.0.1:4245/"
    p.goto(url+"west3.html")
    p.wait_for_function("window.__campusDebug?.isLoaded() && !window.__campusDebug.getStats().introVisible",timeout=120000)
    p.evaluate("()=>{window.d=window.__campusDebug;d.setQuality('high');d.setMood('morning')}")
    report.update(browser=b.version,gpu=p.evaluate(JS_WEBGL_INFO),hashes={f:hashlib.sha256(p.request.get(url+'models/'+f+'.glb').body()).hexdigest() for f in ['campus_exterior','west-B4_TEACHING-F2']})
    def hold(k,ms):
        p.keyboard.down(k)
        p.wait_for_timeout(ms)
        p.keyboard.up(k)
        p.evaluate(JS_WAIT_FRAMES,6)
    for name,y,view in [('edge',-4.70,'first'),('face',-4.0,'first'),('podium',-2.63,'first'),('shoulder',-4.7,'third'),('north',-.56,'first')]:
        p.evaluate("a=>{d.teleportPlayerBlender([36.25,a[0],4.27],-90);d.setPerspective(a[1])}",[y,view])
        p.wait_for_function("d.extensions.west.state().some(r=>r.active && r.level==='F2' && r.building==='B4_TEACHING')")
        p.evaluate(JS_WAIT_FRAMES,20)
        hold('w',750)
        case=report['cases'][name]=p.evaluate("()=>({feet:d.getPlayerBlenderPos(),cam:d.getStats().cameraBlender})")
        p.screenshot(path=out/(name+'.png'))
        hold('s',350)
        case['back']=p.evaluate('d.getPlayerBlenderPos()')
        print(name,case,flush=True)
        (out/'report.json').write_text(json.dumps(report,indent=2))

    for tag,heading,start,end in [('south',0,-5.45,-1.25),('north',180,-1.25,-5.45)]:
        p.evaluate("a=>{d.teleportPlayerBlender([36.33,a[0],4.27],a[1]);d.setPerspective('first')}",[start,heading])
        p.evaluate(JS_WAIT_FRAMES,12)
        hold('w',1050)
        pos=p.evaluate("d.getPlayerBlenderPos()")
        report["aisle-"+tag]=pos
        print(tag,pos,flush=True)
        if (pos[1]-end)*(end-start)<0: errors.append(tag)
    (out/'report.json').write_text(json.dumps(report,indent=2))
    for key,c in report["cases"].items():
        if c["cam"][0] < 35.27 or c["back"][0]-c["feet"][0]<.5: errors.append(key)
    report["rooms"]={}
    for number in (2,3,4,5):
        bid=f"B{7-number}_TEACHING"
        for level,z in [("F1",.42),("F2",4.27)]:
            y=-2.63+(number-3)*25
            key=bid+"-"+level
            p.evaluate("a=>{d.teleportPlayerBlender(a,-90); d.setPerspective('first')}",[36.33,y,z])
            p.wait_for_function("a=>d.extensions.west.state().some(r=>r.active && r.building===a[0] && r.level===a[1])",arg=[bid,level],timeout=15000)
            p.evaluate(JS_WAIT_FRAMES,8)
            report["rooms"][key]=dict(pos=p.evaluate("d.getPlayerBlenderPos()"),sha256=hashlib.sha256(p.request.get(url+"models/west-"+key+".glb").body()).hexdigest())
            if number==3 and level=="F2":
                for name,eye,target in [
                    ("oblique",[35.30,y+1.94,z+1.68],[34.86,y+2.05,z+2.38]),
                    ("wide",[38.46,y,z+1.68],[34.86,y,z+1.68])]:
                    p.evaluate("a=>d.setCameraBlender(a[0],a[1],true)",[eye,target])
                    p.evaluate(JS_WAIT_FRAMES,24)
                    p.screenshot(path=out/(name+".png"))
    (out/'report.json').write_text(json.dumps(report,indent=2))
    assert not errors,errors
