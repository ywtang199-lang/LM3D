"""Local-only sample. Serve the standard index unchanged and a south entrance shortcut."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]/".cache/campus"
stream = "--v43" in sys.argv
port = 4243 if stream else 4242
dist = root/("v43" if stream else "v42")/"dist"
plan = json.loads((root/"v4-west/west.json").read_text(encoding="utf8"))["plan"]
x, y, u, _, z = plan["surfaces"]["outside"]
start = [(x+u)/2, y-.48, z]
shortcut = """
<script type="module">
function enter() {
  const game = window.__campusDebug;
  if (!game?.isLoaded()) return requestAnimationFrame(enter);
  game.teleportPlayerBlender(START, 0);
  game.setPerspective("first");
  requestAnimationFrame(() => requestAnimationFrame(() => game.dismissIntro()));
}
enter();
</script>""".replace("START", json.dumps(start))


class Sample(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/west.html":
            return super().do_GET()
        # Rebuilds change the Vite chunk hashes while this local server stays up.
        html = (dist/"index.html").read_text(encoding="utf8").replace("</body>",shortcut+"</body>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html)


with ThreadingHTTPServer(("127.0.0.1",port), partial(Sample, directory=str(dist))) as server:
    print(f"http://127.0.0.1:{port}/west.html", flush=True)
    server.serve_forever()
