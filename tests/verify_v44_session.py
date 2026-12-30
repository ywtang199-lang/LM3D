"""Keep one GPU browser session alive across all west wing walks and check room isolation."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_v42_walk import (build_route, collect_hashes, git_commit, run_perspective,
                             JS_AUTOPILOT_INSTALL, JS_WEBGL_INFO, BROWSER_ARGS_GPU, VIEWPORT)

root = Path(__file__).resolve().parents[1]
trial = root/".cache/campus/v44"
out = trial/"session"
out.mkdir(exist_ok=True)
errors = []
report = dict(commit=git_commit(), viewport=VIEWPORT, errors=errors, routes={})
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
    page = browser.new_page(viewport=VIEWPORT)
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    page.add_init_script("window.rejections=[];addEventListener('unhandledrejection',e=>rejections.push(String(e.reason)))")
    try:
        page.goto("http://127.0.0.1:4244/")
        page.wait_for_function("window.__campusDebug?.isLoaded()",timeout=150000)
        page.evaluate("()=>{window.d=window.__campusDebug;d.dismissIntro();d.setQuality('high')}")
        page.evaluate(JS_AUTOPILOT_INSTALL)
        report.update(browser=browser.version,gpu=page.evaluate(JS_WEBGL_INFO))
        ids = json.loads((root/"data/v4/wings.json").read_text())
        state = "d.extensions.west.state()"
        before = page.evaluate(state)
        assert len(before)==2*len(ids) and not any(r["attempts"] for r in before)
        for view in ("first","third"):
            for bid in ids:
                file = trial/bid/"west.json"
                plan = json.loads(file.read_text())["plan"]
                start,path,meta = build_route(plan)
                target = out/bid
                target.mkdir(exist_ok=True)
                key = bid+"-"+view
                route = run_perspective(page,view,start,path,plan,meta,target,120)
                report["routes"][key] = route
                route["hashes"] = collect_hashes(trial/"dist",file)
                after = page.evaluate(state)
                changed = [(r["building"],r["level"]) for r,old in zip(after,before)
                           if r["attempts"]>old["attempts"]]
                route["loaded"] = changed
                route["resources"] = page.evaluate("d.extensions.west.resources()")
                if set(changed)!={(bid,"F1"),(bid,"F2")} or any(r["active"] or r["pending"] for r in after):
                    errors.append(key+" room isolation or release")
                if not route["ok"] or route["details"]["contactSource"]!="physics":
                    errors.append(key+" "+str(route["failures"]))
                print("ROUTE",key,route["ok"],changed,route["resources"],flush=True)
                before = after
        errors.extend(page.evaluate("[...rejections,...d.getErrors()]"))
        report["ok"] = not errors
        assert not errors, errors
    finally:
        (out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        browser.close()
