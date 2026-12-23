"""Local GPU frame sampling against the production build."""
import functools, hashlib, http.server, subprocess, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_v2 import BROWSER_ARGS_GPU

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory="dist")) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(args=BROWSER_ARGS_GPU)
    page = browser.new_page(viewport={"width":1280, "height":720})
    page.on("pageerror", lambda error: print("ERROR", error))
    # Production builds can share a Git revision during local iteration.
    for entry in Path("dist/assets").glob("index-*.js"):
        print(entry.name, hashlib.sha256(entry.read_bytes()).hexdigest())
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_function("window.__campusDebug?.isLoaded()")
    print(browser.version, subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip(),
          hashlib.sha256(Path("dist/models/campus_exterior.glb").read_bytes()).hexdigest())
    print(page.evaluate("""() => {
      const gl = document.querySelector('canvas').getContext('webgl2');
      return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
    }"""))
    for mode in ("pond", "walking", "gate", "aerial"):
        print(mode, page.evaluate("""async mode => {
          const d = window.__campusDebug;
          d.setQuality('high');
          const aim = x => d.setCameraBlender([x,-63.8,1.9],[1.5,-52.95,1.18],true);
          if (mode === 'gate') d.setViewpoint('spawn');
          else if (mode === 'aerial') d.setCameraBlender([40,-118,56],[42,8,14],true);
          else aim(2.6);
          const frame = () => new Promise(requestAnimationFrame);
          for(let i=0;i<60;i++) await frame();
          const times=[], dc=[];
          let last=await frame();
          for(let i=0;i<120;i++){
            if(mode==='walking') aim(2.6+i*.035);
            const now=await frame();
            times.push(now-last); last=now;
            dc.push(d.getStats().drawCalls);
          }
          return {fps: +(120000/times.reduce((a,b)=>a+b)).toFixed(1),
            p95: +times.sort((a,b)=>a-b)[113].toFixed(2),
            drawsMean: Math.round(dc.reduce((a,b)=>a+b)/dc.length),
            drawsMin: Math.min(...dc), drawsMax: Math.max(...dc)};
        }""", mode))
    browser.close()
    server.shutdown()
