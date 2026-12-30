"""Local-only sample. Serve the standard index unchanged and a south entrance shortcut."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]/".cache/campus"
dist = root/"v42/dist"
plan = json.loads((root/"v4-west/west.json").read_text(encoding="utf8"))["plan"]
x, y, u, _, z = plan["surfaces"]["outside"]
start = [(x+u)/2, y-.48, z]
shortcut = """
<script type="module">
function enter() {
  const game = window.__campusDebug;
  if (!game?.isLoaded()) return requestAnimationFrame(enter);
  game.dismissIntro();
  game.teleportPlayerBlender(START, 0);
  game.setPerspective("first");
}
enter();
</script>""".replace("START", json.dumps(start))
html = (dist/"index.html").read_text(encoding="utf8").replace("</body>",shortcut+"</body>").encode()


class Sample(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/west.html":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html)


with ThreadingHTTPServer(("127.0.0.1",4242), partial(Sample, directory=str(dist))) as server:
    print("http://127.0.0.1:4242/west.html", flush=True)
    server.serve_forever()
