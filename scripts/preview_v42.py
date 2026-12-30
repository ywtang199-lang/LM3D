"""Local-only sample. Serve the standard index unchanged and a south entrance shortcut."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]/".cache/campus"
stream = "--v43" in sys.argv
north = "--v45" in sys.argv
multi = north or "--v44" in sys.argv
port = 4245 if north else 4244 if multi else 4243 if stream else 4242
dist = root/("v45" if north else "v44" if multi else "v43" if stream else "v42")/"dist"
def entrance(file):
    plan = json.loads(file.read_text(encoding="utf8"))["plan"]
    x, y, u, _, z = plan["surfaces"]["outside"]
    return [(x+u)/2, y-.48, z]


if multi:
    ids = json.loads((root.parents[1]/"data/v4/wings.json").read_text(encoding="utf8"))
    starts = {f"/west{7-int(bid[1])}.html": entrance(root/"v44"/bid/"west.json") for bid in ids}
    starts["/west.html"] = starts.get("/west5.html", next(iter(starts.values())))
else:
    starts = {"/west.html": entrance(root/"v4-west/west.json")}
if north:
    starts["/north.html"] = [-12, 51, .944]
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
</script>"""


class Sample(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path not in starts:
            return super().do_GET()
        # Rebuilds change the Vite chunk hashes while this local server stays up.
        script = shortcut.replace("START", json.dumps(starts[self.path]))
        html = (dist/"index.html").read_text(encoding="utf8").replace("</body>",script+"</body>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html)


with ThreadingHTTPServer(("127.0.0.1",port), partial(Sample, directory=str(dist))) as server:
    print(f"http://127.0.0.1:{port}/west.html", flush=True)
    server.serve_forever()
