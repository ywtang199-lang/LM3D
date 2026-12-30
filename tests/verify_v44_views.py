"""Check the four shortcuts, east bridge joints and streamed rooms on the local V4.4 preview."""
import json
import statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_r2_w1a import BROWSER_ARGS_GPU, JS_WAIT_FRAMES, JS_WEBGL_INFO
from verify_v42_walk import collect_hashes, git_commit

root = Path(__file__).resolve().parents[1]
trial = root/".cache/campus/v44"
out = trial/"views"
out.mkdir(exist_ok=True)
errors = []
report = dict(commit=git_commit(), viewport=[1440,810], errors=errors, wings={})
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
    page = browser.new_page(viewport={"width":1440,"height":810})
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type=="error" else None)
    try:
        for bid in json.loads((root/"data/v4/wings.json").read_text()):
            number = 7-int(bid[1])
            file = trial/bid/"west.json"
            plan = json.loads(file.read_text())["plan"]
            wing = report["wings"][bid] = dict(hashes=collect_hashes(trial/"dist",file), views={})
            page.goto(f"http://127.0.0.1:4244/west{number}.html")
            page.wait_for_function("window.__campusDebug?.isLoaded() && !window.__campusDebug.getStats().introVisible",timeout=120000)
            page.evaluate("() => {window.d=window.__campusDebug;d.setQuality('high')}")
            page.evaluate(JS_WAIT_FRAMES,12)
            report.update(browser=browser.version,gpu=page.evaluate(JS_WEBGL_INFO))
            pos = wing["start"] = page.evaluate("d.getPlayerBlenderPos()")
            assert abs(pos[1]-plan["surfaces"]["outside"][1]+.48)<.05
            page.screenshot(path=out/f"{number}-entry.png")
            for level, mood in (("F1","morning"),("F2","dusk")):
                l,s,r,n,z = plan["surfaces"][level+".room"]
                page.evaluate("a=>{d.setMood(a.mood);d.teleportPlayerBlender(a.pos,-40)}",
                              dict(mood=mood,pos=[r-.6,s+.85,z]))
                page.wait_for_function("""a=>{const rooms=d.extensions.west.state().filter(r=>r.active);
                  return rooms.length===1 && rooms[0].building===a.bid && rooms[0].level===a.level}""",
                                       arg=dict(bid=bid,level=level),timeout=20000)
                page.evaluate(JS_WAIT_FRAMES,25)
                page.screenshot(path=out/f"{number}-{level}.png")
                times = page.evaluate("""async()=>{const times=[];
                    for(let i=0;i<=60;i++) times.push(await new Promise(requestAnimationFrame));
                    return times.slice(1).map((t,i)=>t-times[i])}""")
                stats=page.evaluate("d.getStats()")
                wing["views"][level]=dict(stats=stats,medianMs=statistics.median(times),p95Ms=sorted(times)[56])
            # Independent of the continuous stair test, cross the actual bridge joint in both directions.
            y = plan["south"]+2.25
            page.evaluate("a=>{d.setMood('morning');d.teleportPlayerBlender(a,90)}",[68.5,y,plan["levels"][2]])
            page.evaluate(JS_WAIT_FRAMES,15)
            wing["bridge"]=[]
            for key, goal in (("w",">73"),("s","<69")):
                page.keyboard.down(key)
                try:
                    page.wait_for_function("d.getPlayerBlenderPos()[0]"+goal,timeout=4500)
                finally:
                    page.keyboard.up(key)
                pos = page.evaluate("d.getPlayerBlenderPos()")
                wing["bridge"].append(pos)
                assert abs(pos[2]-plan["levels"][2])<.05, pos
            print(bid,wing["bridge"],flush=True)
            errors.extend(page.evaluate("d.getErrors()"))
        assert not errors, errors
        report["ok"]=True
    finally:
        browser.close()
        (out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
