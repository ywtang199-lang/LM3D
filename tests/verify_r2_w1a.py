#!/usr/bin/env python3
"""V3 Round-2 W1-A acceptance suite: 3# 麓问楼 (B4_TEACHING, S = -12.750).

Serves the built dist/ bundle over local HTTP, drives it in real-GPU Chromium
(ANGLE D3D11, 1280x720, quality=high) and verifies docs/V3_ROUND2_PRECISION_PLAN.md:

  1. Asset invariants: all seven interior GLBs keep their exact baseline SHA-256
     (.cache/campus/r2_baseline_sha256.json); exterior source/dist GLB bytes,
     expanded triangles and image counts are recorded vs baseline and hard caps.
  2. Real key-driven walks (per-frame samples of feet height, raw probeGroundRaw
     hit mesh, grounded state, horizontal progress and blocked-normal direction):
       - west entry (ramp X 14.76..19.80 -> tongue -> hall) at Y -10.50/-10.80/-10.20
         and reverse, plus sprint + third-person variants;
       - south 3-step entrance Y -17.5 -> -10.5 at X 32.60/32.30/32.90 and reverse;
       - 1F corridor X 21.2 -> 69.5 and reverse (+ sprint);
       - both dogleg stairwells (west c=32.600, east c=66.600): 4 floor intervals
         x 2 flights x 12 treads = 96 steps up to 5F (Z ~ 15.82) and 96 steps back
         down to 1F (Z ~ 0.42), checking every landing height, tread plateau,
         step-down snap count, grounded-at-all-times and no skipping/falling.
  3. Negative blocking walks (closed classroom wood door, wall under classroom
     window, south brick column, east toilet wall).
  4. classroom 1F door recognition + E-key enter/exit cycles returning to Z~0.42,
     and 2F corridor directly above (25.5, -10.5, 4.27) must NOT trigger 1F room.
  5. Four high-quality GPU comparison screenshots written ONLY to
     screenshots/r2_w1a/ (root screenshots/v2_* and v3_* are never touched).
  6. Zero console/page/debug/HTTP errors, zero activeTextureCount leak after
     interior cycles; full report at screenshots/r2_w1a/report.json.

Run (after `npm run build` has produced dist/):
    python -u tests/verify_r2_w1a.py
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import json
import math
import platform
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SHOT_DIR = ROOT / "screenshots" / "r2_w1a"
REPORT_PATH = SHOT_DIR / "report.json"
BASELINE_PATH = ROOT / ".cache" / "campus" / "r2_baseline_sha256.json"
VIEWPORT = {"width": 1280, "height": 720}

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
EXTERIOR_SRC = ROOT / "assets" / "models" / "campus_exterior.glb"
EXTERIOR_DIST = DIST / "models" / "campus_exterior.glb"

# Contract §4.1 hard limits (bytes / expanded triangles / images).
EXTERIOR_SRC_BYTES_LIMIT = 26214400   # 25 MiB source cap
EXTERIOR_DIST_BYTES_LIMIT = 12582912  # 12 MiB dist Draco-16 cap
EXTERIOR_TRIS_LIMIT = 1050000
EXTERIOR_IMAGES_LIMIT = 162
INTERIORS_TRIS_LIMIT = 150000

# fpController constants mirrored for assertions (must stay unchanged).
PLAYER_RADIUS = 0.36
STEP_HEIGHT = 0.42
STEP_DOWN_MAX = 0.24

# 3# 麓问楼 geometry (contract §1.1 / §2).
S3 = -12.75
RISE = 1.925 / 12.0
HALF_RISE = 1.925
FLOORS = [0.42, 4.27, 8.12, 11.97, 15.82]  # F(f) = .420 + 3.850 f, f = 0..4

BROWSER_ARGS_GPU = [
    "--use-gl=angle",
    "--use-angle=d3d11",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--disable-dev-shm-usage",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
]

JS_WAIT_FRAMES = """(n) => new Promise((resolve) => {
  let i = 0;
  const step = () => { if (++i >= n) resolve(true); else requestAnimationFrame(step); };
  requestAnimationFrame(step);
})"""

JS_WEBGL_INFO = """() => {
  const c = document.querySelector('canvas');
  if (!c) return { available: false };
  const gl = c.getContext('webgl2') || c.getContext('webgl');
  if (!gl) return { available: false };
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return {
    available: true,
    version: gl.getParameter(gl.VERSION),
    vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
  };
}"""

JS_BRIDGE_CHECK = """() => {
  const d = window.__campusDebug;
  if (!d) return { ok: false, reason: 'no __campusDebug' };
  return {
    ok: true,
    hasProbeGroundRaw: typeof d.probeGroundRaw === 'function',
    hasGetPlayerState: typeof d.getPlayerState === 'function',
    hasSetHeading: typeof d.setHeadingBlenderDeg === 'function',
    hasGetNearestInteriorDoor: typeof d.getNearestInteriorDoor === 'function',
    extensionKeys: Object.keys(d.extensions || {}),
    legacySignatures: [
      'isLoaded', 'getErrorCount', 'getErrors', 'getStats', 'setViewpoint',
      'setCameraBlender', 'getPlayerBlenderPos', 'teleportPlayerBlender',
      'testCollisionStep', 'setQuality', 'setMood', 'getMood', 'enterInterior',
      'enterInteriorAsync', 'exitInterior', 'getActiveInterior',
      'getInteriorLoadState', 'teleportMinimap', 'getCheckinState',
      'resetCheckins', 'toggleAudio', 'setPerspective', 'getPerspective',
      'setAvatarPreview', 'setFlying', 'isFlying', 'getFootballState',
      'kickBall', 'placeBallBlender', 'resetBall', 'setHudVisible',
      'dismissIntro', 'getMeshSampleBounds',
    ].every((k) => typeof d[k] === 'function'),
  };
}"""

# In-page autopilot + per-frame sampler. Movement is driven ONLY by real held
# keys from Playwright; this only steers the facing via setHeadingBlenderDeg
# (test input aid) and records physics state each animation frame.
JS_AUTOPILOT_INSTALL = """() => {
  if (window.__r2w) return true;
  const R = {
    active: false, autopilot: false, path: [], wpIndex: 0, tolDefault: 0.22,
    samples: [], waypointEvents: [], done: true, stuck: false, reason: null,
    startedAt: 0, lastProgressAt: 0, bestRemain: Infinity, lastHeadingDeg: null,
    frame: 0, maxSamples: 80000, lastState: null,
  };
  const round = (v, d) => { const k = Math.pow(10, d); return Math.round(v * k) / k; };
  const readNow = () => {
    const d = window.__campusDebug;
    const st = d.getStats();
    const ps = typeof d.getPlayerState === 'function' ? d.getPlayerState() : null;
    const pb = ps ? ps.feetBlender : (st.playerBlender || [0, 0, 0]);
    let probe = null;
    if (typeof d.probeGroundRaw === 'function') {
      try { probe = d.probeGroundRaw(pb[0], pb[1], pb[2] + 0.65); } catch (e) { probe = null; }
    }
    return {
      x: pb[0], y: pb[1], z: pb[2],
      grounded: Boolean(ps ? ps.grounded : st.grounded),
      velY: ps ? ps.velocityY : 0,
      snap: ps ? ps.stepDownSnapCount : 0,
      blocked: ps ? Boolean(ps.blocked) : false,
      nx: ps ? ps.blockedDirBlender[0] : 0,
      ny: ps ? ps.blockedDirBlender[1] : 0,
      probeHit: probe ? Boolean(probe.hit) : false,
      probeZ: probe && probe.hit ? probe.hitZBlender : null,
      probeMesh: probe && probe.hit ? probe.mesh : null,
      mode: ps ? ps.mode : st.mode,
      flying: ps ? ps.flying : st.flying,
      perspective: ps ? ps.perspective : st.perspective,
    };
  };
  const tick = () => {
    requestAnimationFrame(tick);
    const r = window.__r2w;
    if (!r || !r.active) return;
    try {
      r.frame++;
      const rd = readNow();
      const wpNow = r.wpIndex;
      const wp = r.path[wpNow] || null;
      if (r.autopilot && wp) {
        const dx = wp.x - rd.x;
        const dy = wp.y - rd.y;
        const dist = Math.hypot(dx, dy);
        const tol = typeof wp.tol === 'number' ? wp.tol : r.tolDefault;
        if (dist <= tol) {
          r.waypointEvents.push({
            wpIndex: wpNow, label: wp.label || null, x: rd.x, y: rd.y, z: rd.z,
            expectZ: typeof wp.expectZ === 'number' ? wp.expectZ : null,
            grounded: rd.grounded, snap: rd.snap, probeMesh: rd.probeMesh,
            frame: r.frame, t: Math.round(performance.now()),
          });
          r.wpIndex++;
          r.bestRemain = Infinity;
          r.lastProgressAt = performance.now();
          if (r.wpIndex >= r.path.length) {
            r.done = true; r.active = false; r.reason = r.reason || 'completed';
          }
        } else {
          const heading = Math.atan2(dx, dy) * 180 / Math.PI;
          let delta = 180;
          if (r.lastHeadingDeg !== null) {
            delta = Math.abs(((heading - r.lastHeadingDeg + 540) % 360) - 180);
          }
          if (r.lastHeadingDeg === null || delta > 0.4) {
            if (typeof window.__campusDebug.setHeadingBlenderDeg === 'function') {
              window.__campusDebug.setHeadingBlenderDeg(heading);
            }
            r.lastHeadingDeg = heading;
          }
          if (dist < r.bestRemain - 0.015) {
            r.bestRemain = dist;
            r.lastProgressAt = performance.now();
          } else if (performance.now() - r.lastProgressAt > 4000) {
            r.stuck = true; r.done = true; r.active = false; r.reason = 'stall';
          }
        }
      }
      if (r.samples.length < r.maxSamples) {
        r.samples.push({
          f: r.frame, t: Math.round(performance.now()),
          x: round(rd.x, 4), y: round(rd.y, 4), z: round(rd.z, 4),
          grounded: rd.grounded ? 1 : 0,
          velY: round(rd.velY, 3),
          probeZ: rd.probeZ === null ? null : round(rd.probeZ, 4),
          probeMesh: rd.probeMesh,
          blocked: rd.blocked ? 1 : 0,
          nx: round(rd.nx, 3), ny: round(rd.ny, 3),
          snap: rd.snap, wp: wpNow,
          mode: rd.mode, flying: rd.flying ? 1 : 0,
        });
      }
      r.lastState = rd;
    } catch (err) {
      r.reason = 'error: ' + (err && err.message ? err.message : String(err));
      r.stuck = true; r.done = true; r.active = false;
    }
  };
  R.start = (opts) => {
    const o = opts || {};
    R.active = true;
    R.autopilot = Boolean(o.autopilot);
    R.path = Array.isArray(o.path) ? o.path : [];
    R.wpIndex = 0;
    R.tolDefault = typeof o.tol === 'number' ? o.tol : 0.22;
    R.samples = [];
    R.waypointEvents = [];
    R.done = false;
    R.stuck = false;
    R.reason = null;
    R.frame = 0;
    R.bestRemain = Infinity;
    R.lastProgressAt = performance.now();
    R.startedAt = R.lastProgressAt;
    R.lastHeadingDeg = null;
    R.lastState = null;
    if (typeof o.headingDeg === 'number' && Number.isFinite(o.headingDeg)) {
      if (typeof window.__campusDebug.setHeadingBlenderDeg === 'function') {
        window.__campusDebug.setHeadingBlenderDeg(o.headingDeg);
      }
      R.lastHeadingDeg = o.headingDeg;
    }
    return true;
  };
  R.poll = () => {
    const r = window.__r2w;
    return {
      done: r.done, stuck: r.stuck, reason: r.reason,
      wpIndex: r.wpIndex, wpCount: r.path.length, active: r.active,
      frame: r.frame, sampleCount: r.samples.length, lastState: r.lastState,
    };
  };
  R.stop = () => {
    const r = window.__r2w;
    r.active = false;
    return {
      done: r.done, stuck: r.stuck, reason: r.reason, wpIndex: r.wpIndex,
      path: r.path, frames: r.frame, samples: r.samples, waypointEvents: r.waypointEvents,
    };
  };
  window.__r2w = R;
  requestAnimationFrame(tick);
  return true;
}"""


# ---------------------------------------------------------------------------
# Asset / GLB helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def glb_stats(path: Path) -> dict[str, Any]:
    """Parse a GLB JSON chunk and report bytes / expanded triangles / images."""
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a GLB: %s" % path)
    version, _total_len = struct.unpack_from("<II", data, 4)
    off = 12
    doc = None
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        off += 8
        if ctype == 0x4E4F534A:  # 'JSON'
            doc = json.loads(data[off:off + clen].decode("utf-8"))
            break
        off += clen
    if doc is None:
        raise ValueError("GLB missing JSON chunk: %s" % path)

    accessors = doc.get("accessors", [])
    meshes = doc.get("meshes", [])
    nodes = doc.get("nodes", [])

    mesh_instances = [0] * len(meshes)
    gpu_instanced_nodes = 0
    for node in nodes:
        mi = node.get("mesh")
        if not isinstance(mi, int) or mi < 0 or mi >= len(meshes):
            continue
        inst = 1
        ext = node.get("extensions") or {}
        gpu = ext.get("EXT_mesh_gpu_instancing")
        if isinstance(gpu, dict):
            attrs = gpu.get("attributes") or {}
            tr = attrs.get("TRANSLATION")
            if not isinstance(tr, int):
                tr = attrs.get("ROTATION")
            if not isinstance(tr, int):
                tr = attrs.get("SCALE")
            if isinstance(tr, int) and 0 <= tr < len(accessors):
                cnt = accessors[tr].get("count")
                if isinstance(cnt, int) and cnt > 0:
                    inst = max(inst, cnt)
                    gpu_instanced_nodes += 1
        mesh_instances[mi] += inst

    tris = 0
    for mi, mesh in enumerate(meshes):
        inst = mesh_instances[mi]
        if inst <= 0:
            continue
        for prim in mesh.get("primitives", []):
            if int(prim.get("mode", 4)) != 4:
                continue
            if "indices" in prim:
                idx = prim.get("indices")
                cnt = accessors[idx].get("count", 0) if isinstance(idx, int) and idx < len(accessors) else 0
            else:
                pos = (prim.get("attributes") or {}).get("POSITION")
                cnt = accessors[pos].get("count", 0) if isinstance(pos, int) and pos < len(accessors) else 0
            tris += (int(cnt) // 3) * inst

    return {
        "bytes": len(data),
        "sha256": sha256_file(path),
        "glbVersion": version,
        "meshes": len(meshes),
        "nodes": len(nodes),
        "materials": len(doc.get("materials", [])),
        "images": len(doc.get("images", [])),
        "textures": len(doc.get("textures", [])),
        "trianglesExpanded": tris,
        "gpuInstancedNodes": gpu_instanced_nodes,
        "extensionsUsed": doc.get("extensionsUsed", []),
    }


def load_baseline() -> dict[str, dict[str, Any]]:
    raw = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return {k.replace("\\", "/"): v for k, v in raw.items()}


# ---------------------------------------------------------------------------
# Trace analysis
# ---------------------------------------------------------------------------
def trace_summary(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if not samples:
        return {"count": 0}
    xs = [float(s["x"]) for s in samples]
    ys = [float(s["y"]) for s in samples]
    zs = [float(s["z"]) for s in samples]
    ungrounded = [i for i, s in enumerate(samples) if not s.get("grounded")]
    no_probe = [i for i, s in enumerate(samples) if not s.get("probeMesh")]
    probe_mismatch = []
    for i, s in enumerate(samples):
        if s.get("probeZ") is not None and abs(float(s["z"]) - float(s["probeZ"])) > 0.02:
            probe_mismatch.append({
                "f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"],
                "probeZ": s["probeZ"], "probeMesh": s.get("probeMesh"),
            })
    max_abs_dz = 0.0
    max_dz_at = None
    for i in range(1, len(samples)):
        a, b = samples[i - 1], samples[i]
        dz = abs(float(b["z"]) - float(a["z"]))
        if dz > max_abs_dz:
            max_abs_dz = dz
            max_dz_at = {
                "f": b.get("f"),
                "from": [a["x"], a["y"], a["z"]],
                "to": [b["x"], b["y"], b["z"]],
            }
    # Stall: horizontal speed < 0.6 m/s between frames once movement started.
    stall_frames = 0
    cur_run = 0
    max_stall_run = 0
    stall_examples: list[dict[str, Any]] = []
    started = False
    for i in range(1, len(samples)):
        a, b = samples[i - 1], samples[i]
        dt_ms = float(b["t"]) - float(a["t"])
        dist = math.hypot(float(b["x"]) - float(a["x"]), float(b["y"]) - float(a["y"]))
        if not started:
            if dist > 0.01:
                started = True
            continue
        if dt_ms <= 0.5:
            continue
        speed = dist / (dt_ms / 1000.0)
        if speed < 0.6:
            stall_frames += 1
            cur_run += 1
            if cur_run > max_stall_run:
                max_stall_run = cur_run
            if len(stall_examples) < 10:
                stall_examples.append({
                    "f": b.get("f"), "t": b.get("t"), "x": b["x"], "y": b["y"], "z": b["z"],
                    "speed": round(speed, 3), "blocked": b.get("blocked"),
                })
        else:
            cur_run = 0
    snaps = [int(s.get("snap", 0)) for s in samples]
    return {
        "count": len(samples),
        "durationMs": round(float(samples[-1]["t"]) - float(samples[0]["t"]), 1),
        "start": [round(xs[0], 4), round(ys[0], 4), round(zs[0], 4)],
        "end": [round(xs[-1], 4), round(ys[-1], 4), round(zs[-1], 4)],
        "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
        "ungroundedCount": len(ungrounded),
        "ungroundedFrames": [samples[i].get("f") for i in ungrounded[:8]],
        "probeMissingCount": len(no_probe),
        "probeMissingExamples": [
            {"f": samples[i].get("f"), "x": samples[i]["x"], "y": samples[i]["y"], "z": samples[i]["z"]}
            for i in no_probe[:6]
        ],
        "probeMismatchCount": len(probe_mismatch),
        "probeMismatchExamples": probe_mismatch[:6],
        "maxAbsDzPerSample": round(max_abs_dz, 4),
        "maxDzAt": max_dz_at,
        "stallFrames": stall_frames,
        "maxStallRun": max_stall_run,
        "stallExamples": stall_examples,
        "snapCount": (snaps[-1] - snaps[0]) if snaps else 0,
        "blockedFrames": sum(1 for s in samples if s.get("blocked")),
        "flyingFrames": sum(1 for s in samples if s.get("flying")),
    }


def downsample_trace(samples: list[dict[str, Any]], target: int = 140) -> list[dict[str, Any]]:
    if not samples:
        return []
    stride = max(1, math.ceil(len(samples) / target))
    picked = samples[::stride]
    if picked[-1] is not samples[-1]:
        picked.append(samples[-1])
    return picked


def lane_samples(samples: list[dict[str, Any]], pred: Any) -> list[dict[str, Any]]:
    return [s for s in samples if pred(float(s["x"]), float(s["y"]), float(s["z"]))]


def level_hits(samples: list[dict[str, Any]], expected: list[float], tol: float = 0.022) -> list[bool]:
    return [any(abs(float(s["z"]) - ez) <= tol for s in samples) for ez in expected]


# ---------------------------------------------------------------------------
# Path builders for 3# 麓问楼 stairs
# ---------------------------------------------------------------------------
def build_stair_up_path(xl: float, xr: float) -> list[dict[str, Any]]:
    path: list[dict[str, Any]] = []
    path.append({"x": xl, "y": -7.60, "tol": 0.24, "label": "1f_landing",
                 "expectZ": FLOORS[0], "kind": "flat", "floor": 0})
    for f in range(4):
        path.append({"x": xl, "y": -1.20, "tol": 0.24, "label": "f%d_half_landing_L" % f,
                     "expectZ": FLOORS[f] + HALF_RISE, "kind": "left_flight", "floor": f, "dir": "up"})
        path.append({"x": xr, "y": -1.20, "tol": 0.24, "label": "f%d_half_landing_R" % f,
                     "expectZ": FLOORS[f] + HALF_RISE, "kind": "flat", "floor": f})
        path.append({"x": xr, "y": -7.60, "tol": 0.24, "label": "floor%d_landing_R" % (f + 1),
                     "expectZ": FLOORS[f + 1], "kind": "right_flight", "floor": f, "dir": "up"})
        if f < 3:
            path.append({"x": xl, "y": -7.60, "tol": 0.24, "label": "floor%d_landing_L" % (f + 1),
                         "expectZ": FLOORS[f + 1], "kind": "flat", "floor": f + 1})
    path.append({"x": xl, "y": -7.60, "tol": 0.24, "label": "5f_landing_L",
                 "expectZ": FLOORS[4], "kind": "flat", "floor": 4})
    return path


def build_stair_down_path(xl: float, xr: float) -> list[dict[str, Any]]:
    path: list[dict[str, Any]] = []
    path.append({"x": xr, "y": -7.60, "tol": 0.24, "label": "5f_landing_R",
                 "expectZ": FLOORS[4], "kind": "flat", "floor": 4})
    for f in range(3, -1, -1):
        path.append({"x": xr, "y": -1.20, "tol": 0.24, "label": "f%d_half_landing_R_down" % f,
                     "expectZ": FLOORS[f] + HALF_RISE, "kind": "right_flight", "floor": f, "dir": "down"})
        path.append({"x": xl, "y": -1.20, "tol": 0.24, "label": "f%d_half_landing_L_down" % f,
                     "expectZ": FLOORS[f] + HALF_RISE, "kind": "flat", "floor": f})
        path.append({"x": xl, "y": -7.60, "tol": 0.24, "label": "floor%d_landing_L_down" % f,
                     "expectZ": FLOORS[f], "kind": "left_flight", "floor": f, "dir": "down"})
        if f > 0:
            path.append({"x": xr, "y": -7.60, "tol": 0.24, "label": "floor%d_landing_R_down" % f,
                         "expectZ": FLOORS[f], "kind": "flat", "floor": f})
    path.append({"x": xl, "y": -10.5, "tol": 0.22, "label": "1f_corridor_exit",
                 "expectZ": FLOORS[0], "kind": "flat", "floor": 0})
    return path


# ---------------------------------------------------------------------------
# HTTP server
# ---------------------------------------------------------------------------
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(DIST))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=20,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


# ---------------------------------------------------------------------------
# Main suite
# ---------------------------------------------------------------------------
def run_verify() -> int:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    started_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    results: dict[str, Any] = {
        "suite": "verify_r2_w1a",
        "contract": "docs/V3_ROUND2_PRECISION_PLAN.md",
        "building": {"id": "B4_TEACHING", "name": "3# 麓问楼", "S": S3},
        "startedAt": started_iso,
        "gitCommit": git_commit(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "viewport": VIEWPORT,
        "browserArgs": BROWSER_ARGS_GPU,
        "outputDir": str(SHOT_DIR),
        "passed": True,
        "checks": {},
        "assets": {},
        "coldStart": {},
        "walks": {},
        "negativeBlocking": {},
        "door": {},
        "screenshots": [],
        "errors": {},
        "textureDelta": {},
    }

    def check(name: str, ok: bool, detail: Any = None) -> bool:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print("  [%s] %s: %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            results["passed"] = False
        return bool(ok)

    # =====================================================================
    # 1. Asset invariants (offline, before launching the browser)
    # =====================================================================
    print("\n--- 1. Asset invariants: 7 interiors SHA-256 + exterior budget ---")
    assets_report: dict[str, Any] = {"interiors": {}, "exterior": {}, "baselinePath": str(BASELINE_PATH)}
    results["assets"] = assets_report
    if not BASELINE_PATH.exists():
        check("asset:baseline_sha_file_exists", False, {"path": str(BASELINE_PATH)})
    else:
        baseline = load_baseline()
        check("asset:baseline_sha_file_exists", True, {"keys": sorted(baseline.keys())})

        interiors_ok = True
        interiors_tris_total = 0
        for iid in INTERIOR_IDS:
            path = ROOT / "assets" / "models" / "interiors" / "%s.glb" % iid
            bkey = "interiors/%s.glb" % iid
            base = baseline.get(bkey)
            entry: dict[str, Any] = {"path": str(path), "baseline": base}
            if not path.exists():
                entry["exists"] = False
                check("asset:interior_sha_unchanged:%s" % iid, False, entry)
                interiors_ok = False
                assets_report["interiors"][iid] = entry
                continue
            actual_sha = sha256_file(path)
            stats = glb_stats(path)
            interiors_tris_total += stats["trianglesExpanded"]
            entry.update({
                "exists": True,
                "bytes": stats["bytes"],
                "sha256": actual_sha,
                "trianglesExpanded": stats["trianglesExpanded"],
                "images": stats["images"],
                "matchesBaseline": bool(base and actual_sha == base.get("sha256") and stats["bytes"] == base.get("bytes")),
            })
            assets_report["interiors"][iid] = entry
            ok = bool(base and actual_sha == base.get("sha256") and stats["bytes"] == base.get("bytes"))
            if not ok:
                interiors_ok = False
            check("asset:interior_sha_unchanged:%s" % iid, ok, {
                "sha256": actual_sha, "baselineSha256": base.get("sha256") if base else None,
                "bytes": stats["bytes"], "baselineBytes": base.get("bytes") if base else None,
            })
        assets_report["interiorsTotalTriangles"] = interiors_tris_total
        check("asset:interiors_total_tris_budget", interiors_tris_total <= INTERIORS_TRIS_LIMIT, {
            "triangles": interiors_tris_total, "limit": INTERIORS_TRIS_LIMIT,
        })
        assets_report["interiorsAllUnchanged"] = interiors_ok

        base_ext = baseline.get("campus_exterior.glb")
        ext_entry: dict[str, Any] = {"baseline": base_ext}
        for label, path in (("source", EXTERIOR_SRC), ("dist", EXTERIOR_DIST)):
            sub: dict[str, Any] = {"path": str(path)}
            if not path.exists():
                sub["exists"] = False
                ext_entry[label] = sub
                check("asset:exterior_%s_exists" % label, False, sub)
                continue
            st = glb_stats(path)
            sub.update({"exists": True, **st})
            ext_entry[label] = sub
            check("asset:exterior_%s_exists" % label, True, {
                "bytes": st["bytes"], "trianglesExpanded": st["trianglesExpanded"],
                "images": st["images"], "sha256": st["sha256"],
            })
        src = ext_entry.get("source", {})
        dist = ext_entry.get("dist", {})
        if src.get("exists"):
            ext_entry["sourceDeltaBytesVsBaseline"] = (
                src["bytes"] - base_ext["bytes"] if base_ext else None
            )
            ext_entry["sourceShaChanged"] = bool(base_ext and src["sha256"] != base_ext.get("sha256"))
            check("asset:exterior_source_bytes_budget", src["bytes"] <= EXTERIOR_SRC_BYTES_LIMIT, {
                "bytes": src["bytes"], "limit": EXTERIOR_SRC_BYTES_LIMIT,
                "deltaVsBaseline": ext_entry.get("sourceDeltaBytesVsBaseline"),
            })
            check("asset:exterior_source_tris_budget", src["trianglesExpanded"] <= EXTERIOR_TRIS_LIMIT, {
                "triangles": src["trianglesExpanded"], "limit": EXTERIOR_TRIS_LIMIT,
            })
            check("asset:exterior_source_images_budget", src["images"] <= EXTERIOR_IMAGES_LIMIT, {
                "images": src["images"], "limit": EXTERIOR_IMAGES_LIMIT,
            })
        if dist.get("exists"):
            check("asset:exterior_dist_bytes_budget", dist["bytes"] <= EXTERIOR_DIST_BYTES_LIMIT, {
                "bytes": dist["bytes"], "limit": EXTERIOR_DIST_BYTES_LIMIT,
            })
            check("asset:exterior_dist_tris_budget", dist["trianglesExpanded"] <= EXTERIOR_TRIS_LIMIT, {
                "triangles": dist["trianglesExpanded"], "limit": EXTERIOR_TRIS_LIMIT,
            })
            check("asset:exterior_dist_images_budget", dist["images"] <= EXTERIOR_IMAGES_LIMIT, {
                "images": dist["images"], "limit": EXTERIOR_IMAGES_LIMIT,
            })
        if src.get("exists") and dist.get("exists"):
            ext_entry["distVsSource"] = {
                "bytesDelta": dist["bytes"] - src["bytes"],
                "trianglesDelta": dist["trianglesExpanded"] - src["trianglesExpanded"],
                "imagesDelta": dist["images"] - src["images"],
                "sourceBytes": src["bytes"],
                "distBytes": dist["bytes"],
            }

    # =====================================================================
    # 2. Browser session
    # =====================================================================
    if not (DIST / "index.html").exists():
        print("FATAL: dist/index.html missing - run 'npm run build' first.")
        REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return 2
    if not EXTERIOR_DIST.exists():
        print("FATAL: dist/models/campus_exterior.glb missing.")
        REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return 2

    httpd, port = start_server()
    base_url = "http://127.0.0.1:%d/" % port
    results["server"] = {"url": base_url, "port": port, "root": str(DIST)}

    def wait_frames(page: Any, n: int) -> None:
        page.evaluate(JS_WAIT_FRAMES, n)

    def teleport(page: Any, pos: list[float], yaw_deg: float, frames: int = 5) -> dict[str, Any]:
        page.evaluate(
            "() => { const d = window.__campusDebug; d.setFlying(false); d.setPerspective('first'); }"
        )
        page.evaluate(
            "(a) => window.__campusDebug.teleportPlayerBlender(a.pos, a.yaw)",
            {"pos": pos, "yaw": yaw_deg},
        )
        wait_frames(page, frames)
        return read_state(page)

    def read_state(page: Any) -> dict[str, Any]:
        return page.evaluate(
            """() => {
              const d = window.__campusDebug;
              const s = d.getStats();
              const ps = typeof d.getPlayerState === 'function' ? d.getPlayerState() : null;
              return {
                playerBlender: ps ? ps.feetBlender : s.playerBlender,
                grounded: ps ? ps.grounded : s.grounded,
                velY: ps ? ps.velocityY : null,
                snap: ps ? ps.stepDownSnapCount : null,
                mode: s.mode, perspective: s.perspective, flying: Boolean(s.flying),
                active: d.getActiveInterior(), packageName: s.packageName,
                loadState: d.getInteriorLoadState(),
                activeTextureCount: s.activeTextureCount,
                quality: s.quality, mood: s.mood, paused: s.paused,
              };
            }"""
        )

    def read_door_state(page: Any) -> dict[str, Any]:
        return page.evaluate(
            """() => {
              const d = window.__campusDebug;
              const el = document.getElementById('portal-prompt');
              const nearest = typeof d.getNearestInteriorDoor === 'function'
                ? d.getNearestInteriorDoor() : '__missing__';
              const ext = d.extensions && d.extensions.interiors;
              return {
                nearest,
                extNearest: ext && typeof ext.getNearestInteriorDoor === 'function'
                  ? ext.getNearestInteriorDoor() : '__missing__',
                extPromptText: ext && typeof ext.getPromptText === 'function' ? ext.getPromptText() : null,
                promptHidden: el ? Boolean(el.hidden) : null,
                promptVisibleClass: el ? el.classList.contains('is-visible') : null,
                promptText: el ? el.textContent : null,
                queries: {
                  q2f: typeof d.getNearestInteriorDoor === 'function' ? d.getNearestInteriorDoor([25.5, -10.5, 4.27]) : '__missing__',
                  q1f: typeof d.getNearestInteriorDoor === 'function' ? d.getNearestInteriorDoor([25.5, -10.5, 0.42]) : '__missing__',
                  qAbove: typeof d.getNearestInteriorDoor === 'function' ? d.getNearestInteriorDoor([25.5, -10.5, 1.08]) : '__missing__',
                  qWithin: typeof d.getNearestInteriorDoor === 'function' ? d.getNearestInteriorDoor([25.5, -10.5, 0.92]) : '__missing__',
                  qFar: typeof d.getNearestInteriorDoor === 'function' ? d.getNearestInteriorDoor([25.5, -20.0, 0.42]) : '__missing__',
                },
              };
            }"""
        )

    def run_walk(
        page: Any,
        path: list[dict[str, Any]] | None = None,
        heading_deg: float | None = None,
        autopilot: bool = True,
        sprint: bool = False,
        timeout_s: float = 60.0,
        poll_ms: int = 50,
    ) -> dict[str, Any]:
        page.evaluate(
            "(o) => window.__r2w.start(o)",
            {"path": path or [], "headingDeg": heading_deg, "autopilot": autopilot, "tol": 0.22},
        )
        if sprint:
            page.keyboard.down("Shift")
        page.keyboard.down("KeyW")
        t0 = time.time()
        status: dict[str, Any] = {"done": False}
        try:
            while time.time() - t0 < timeout_s:
                page.wait_for_timeout(poll_ms)
                status = page.evaluate("() => window.__r2w.poll()")
                if status.get("done"):
                    break
        finally:
            try:
                page.keyboard.up("KeyW")
            except PlaywrightError:
                pass
            if sprint:
                try:
                    page.keyboard.up("Shift")
                except PlaywrightError:
                    pass
        out = page.evaluate("() => window.__r2w.stop()")
        out["timedOut"] = not bool(status.get("done"))
        out["wallSeconds"] = round(time.time() - t0, 2)
        out["pollStatus"] = status
        return out

    def record_walk(key: str, walk: dict[str, Any], extra: dict[str, Any] | None = None) -> dict[str, Any]:
        summ = trace_summary(walk.get("samples") or [])
        rec = {
            "key": key,
            "timedOut": bool(walk.get("timedOut")),
            "stuck": bool(walk.get("stuck")),
            "reason": walk.get("reason"),
            "wallSeconds": walk.get("wallSeconds"),
            "waypointCount": len(walk.get("path") or []),
            "waypointsReached": len(walk.get("waypointEvents") or []),
            "waypointEvents": walk.get("waypointEvents") or [],
            "summary": summ,
            "trace": downsample_trace(walk.get("samples") or []),
        }
        if extra:
            rec.update(extra)
        results["walks"][key] = rec
        return rec

    def walk_common_checks(prefix: str, rec: dict[str, Any], require_probe: bool = True) -> None:
        summ = rec["summary"]
        n = summ.get("count", 0)
        check(prefix + ":completed", (not rec["timedOut"]) and (not rec["stuck"]) and summ.get("end") is not None, {
            "reason": rec["reason"], "timedOut": rec["timedOut"], "wallSeconds": rec["wallSeconds"],
            "end": summ.get("end"), "samples": n,
        })
        check(prefix + ":grounded_all", n > 0 and summ.get("ungroundedCount", 1) == 0, {
            "ungroundedCount": summ.get("ungroundedCount"), "frames": summ.get("ungroundedFrames"),
        })
        if require_probe:
            check(prefix + ":probe_present_all", n > 0 and summ.get("probeMissingCount", 1) == 0, {
                "probeMissingCount": summ.get("probeMissingCount"),
                "examples": summ.get("probeMissingExamples"),
            })
        check(prefix + ":feet_match_probe", n > 0 and summ.get("probeMismatchCount", 1) == 0, {
            "probeMismatchCount": summ.get("probeMismatchCount"),
            "examples": summ.get("probeMismatchExamples"),
        })
        check(prefix + ":no_stall", n > 0 and summ.get("maxStallRun", 99) <= 4
              and summ.get("stallFrames", 99) <= max(4, int(0.03 * n)), {
            "stallFrames": summ.get("stallFrames"), "maxStallRun": summ.get("maxStallRun"),
            "examples": summ.get("stallExamples"),
        })

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
            page = ctx.new_page()

            console_errors: list[str] = []
            console_warnings: list[str] = []
            page_errors: list[str] = []
            failed_reqs: list[str] = []
            bad_responses: list[str] = []
            external_reqs: list[str] = []
            interior_reqs: list[str] = []
            audio_reqs: list[str] = []
            all_requests: list[str] = []

            def on_request(req: Any) -> None:
                url = req.url
                all_requests.append(url)
                if url.startswith("http://") or url.startswith("https://"):
                    host = url.split("//", 1)[1].split("/", 1)[0].split(":")[0]
                    if host not in ("127.0.0.1", "localhost"):
                        external_reqs.append(url)
                        return
                elif not (url.startswith("blob:") or url.startswith("data:")):
                    external_reqs.append(url)
                    return
                if "/models/interiors/" in url:
                    interior_reqs.append(url)
                if "/audio/" in url:
                    audio_reqs.append(url)

            def on_response(resp: Any) -> None:
                if resp.status >= 400:
                    bad_responses.append("%d %s" % (resp.status, resp.url))

            def on_console(msg: Any) -> None:
                if msg.type == "error":
                    console_errors.append(msg.text)
                elif msg.type == "warning":
                    console_warnings.append(msg.text)

            page.on("request", on_request)
            page.on("requestfailed", lambda r: failed_reqs.append("%s %s" % (r.url, r.failure)))
            page.on("response", on_response)
            page.on("console", on_console)
            page.on("pageerror", lambda e: page_errors.append(str(e)))

            # ---------------- cold start ----------------
            page.goto(base_url, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=240000)
            wait_frames(page, 30)
            page.wait_for_timeout(600)
            webgl = page.evaluate(JS_WEBGL_INFO)
            boot = page.evaluate(
                """() => {
                  const d = window.__campusDebug;
                  const s = d.getStats();
                  return {
                    quality: s.quality, activeTextureCount: s.activeTextureCount,
                    packageName: s.packageName, triangles: s.triangles,
                    instanceCount: s.instanceCount, collisionProxyCount: s.collisionProxyCount,
                    meshCounts: s.meshCounts, mood: s.mood, mode: s.mode,
                    errorCount: d.getErrorCount(), errors: d.getErrors(),
                  };
                }"""
            )
            cold_snapshot = {
                "audioRequests": len(audio_reqs),
                "interiorRequests": len(interior_reqs),
                "externalRequests": len(external_reqs),
                "badResponses": len(bad_responses),
                "consoleErrors": len(console_errors),
                "pageErrors": len(page_errors),
                "debugErrors": int(boot["errorCount"]),
            }
            results["coldStart"] = {
                "url": base_url, "webgl": webgl, "stats": boot,
                "requests": cold_snapshot,
                "totalRequests": len(all_requests),
                "exteriorModelRequested": any("/models/campus_exterior.glb" in u for u in all_requests),
            }
            check("cold_start:webgl_available", bool(webgl.get("available")), webgl)
            check("cold_start:real_gpu_renderer",
                  bool(webgl.get("available")) and "swiftshader" not in str(webgl.get("renderer", "")).lower(),
                  {"renderer": webgl.get("renderer"), "vendor": webgl.get("vendor")})
            check("cold_start:zero_interiors", cold_snapshot["interiorRequests"] == 0, cold_snapshot)
            check("cold_start:zero_audio", cold_snapshot["audioRequests"] == 0, cold_snapshot)
            check("cold_start:zero_external", cold_snapshot["externalRequests"] == 0, {
                "urls": external_reqs[:5],
            })
            check("cold_start:zero_debug_errors", cold_snapshot["debugErrors"] == 0, {"errors": boot["errors"][:5]})
            check("cold_start:exterior_requested", results["coldStart"]["exteriorModelRequested"], None)

            # ---------------- clean play setup ----------------
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            wait_frames(page, 10)
            page.evaluate("() => window.__campusDebug.setQuality('high')")
            wait_frames(page, 30)
            page.wait_for_timeout(500)
            setup = read_state(page)
            check("setup:unpaused_high_quality_fps",
                  (not setup["paused"]) and setup["quality"] == "high" and setup["mode"] == "fps", setup)
            base_tex = int(setup["activeTextureCount"])
            results["textureDelta"]["baseAfterQualityHigh"] = base_tex

            # install autopilot / sampler
            page.evaluate(JS_AUTOPILOT_INSTALL)
            bridge = page.evaluate(JS_BRIDGE_CHECK)
            results["debugBridge"] = bridge
            check("debug_bridge:hooks_present",
                  bool(bridge.get("ok")) and bridge.get("hasProbeGroundRaw") and bridge.get("hasGetPlayerState")
                  and bridge.get("hasSetHeading") and bridge.get("hasGetNearestInteriorDoor")
                  and bridge.get("legacySignatures"), bridge)

            # =============================================================
            # 2. Real walks: west entry (3 lanes) + reverse + sprint + 3rd person
            # =============================================================
            print("\n--- 2a. West entry walks (X 14.2 -> 35.0) ---")

            def analyze_west_entry(samples: list[dict[str, Any]], lane_y: float, direction: str) -> dict[str, Any]:
                on_building = lane_samples(samples, lambda x, y, z: x >= 14.9)
                probe_missing_building = [s for s in on_building if not s.get("probeMesh")]
                flat_out = lane_samples(samples, lambda x, y, z: x <= 14.75)
                on_top = lane_samples(samples, lambda x, y, z: x >= 20.2)
                ramp = lane_samples(samples, lambda x, y, z: 15.2 <= x <= 19.6)
                if direction == "west":
                    ramp = list(reversed(ramp))
                outside_z = [abs(float(s["z"])) for s in flat_out]
                top_z = [float(s["z"]) for s in on_top]
                ramp_z = [float(s["z"]) for s in ramp]
                ramp_mono_breaks = 0
                max_ramp_step = 0.0
                for a, b in zip(ramp_z, ramp_z[1:]):
                    d = (b - a) if direction == "east" else (a - b)
                    max_ramp_step = max(max_ramp_step, abs(b - a))
                    if d < -0.006:
                        ramp_mono_breaks += 1
                lane_dev = [abs(float(s["y"]) - lane_y) for s in samples]
                return {
                    "onBuildingSamples": len(on_building),
                    "probeMissingOnBuilding": len(probe_missing_building),
                    "probeMissingOnBuildingExamples": probe_missing_building[:5],
                    "outsideSamples": len(flat_out),
                    "outsideMaxAbsZ": round(max(outside_z), 4) if outside_z else None,
                    "topSamples": len(on_top),
                    "topZMin": round(min(top_z), 4) if top_z else None,
                    "topZMax": round(max(top_z), 4) if top_z else None,
                    "rampSamples": len(ramp),
                    "rampZMin": round(min(ramp_z), 4) if ramp_z else None,
                    "rampZMax": round(max(ramp_z), 4) if ramp_z else None,
                    "rampMonotonicBreaks": ramp_mono_breaks,
                    "rampMaxStep": round(max_ramp_step, 4),
                    "maxLaneDeviation": round(max(lane_dev), 4) if lane_dev else None,
                }

            west_specs: list[dict[str, Any]] = []
            for lane_y in (-10.50, -10.80, -10.20):
                tag = "west_entry_east_%s" % ("m1050" if lane_y == -10.50 else ("m1080" if lane_y == -10.80 else "m1020"))
                st = teleport(page, [14.2, lane_y, 0.0], 90.0)
                check(tag + ":start_grounded", bool(st["grounded"]) and abs(st["playerBlender"][0] - 14.2) <= 0.12, st)
                walk = run_walk(page, [{"x": 35.0, "y": lane_y, "tol": 0.18, "label": "east_end"}], timeout_s=30.0)
                rec = record_walk(tag, walk, {"laneY": lane_y, "direction": "east"})
                an = analyze_west_entry(walk["samples"], lane_y, "east")
                rec["analysis"] = an
                west_specs.append({"tag": tag, "rec": rec})
                walk_common_checks(tag, rec, require_probe=False)
                summ = rec["summary"]
                check(tag + ":reached_X35", (not rec["timedOut"]) and summ["end"][0] >= 34.8
                      and abs(summ["end"][1] - lane_y) <= 0.16, {"end": summ["end"], "waypoints": rec["waypointsReached"]})
                check(tag + ":probe_present_on_structure", an["onBuildingSamples"] >= 10
                      and an["probeMissingOnBuilding"] == 0, an)
                check(tag + ":starts_at_ground_0", an["outsideSamples"] >= 1
                      and an["outsideMaxAbsZ"] is not None and an["outsideMaxAbsZ"] <= 0.02, an)
                check(tag + ":hall_height_042", an["topSamples"] >= 10 and an["topZMin"] is not None
                      and an["topZMin"] >= 0.39 and an["topZMax"] <= 0.45, an)
                check(tag + ":ramp_smooth_monotonic", an["rampSamples"] >= 8
                      and an["rampMonotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.25, an)
                check(tag + ":lane_held", an["maxLaneDeviation"] is not None and an["maxLaneDeviation"] <= 0.18, an)

            # reverse west entry on the centre lane
            tag = "west_entry_west_m1050"
            st = teleport(page, [35.0, -10.5, 0.42], 270.0)
            check(tag + ":start_grounded_at_042", bool(st["grounded"]) and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
            walk = run_walk(page, [{"x": 14.2, "y": -10.5, "tol": 0.18, "label": "west_end"}], timeout_s=30.0)
            rec = record_walk(tag, walk, {"laneY": -10.5, "direction": "west"})
            an = analyze_west_entry(walk["samples"], -10.5, "west")
            rec["analysis"] = an
            walk_common_checks(tag, rec, require_probe=False)
            summ = rec["summary"]
            check(tag + ":reached_X14_2", (not rec["timedOut"]) and summ["end"][0] <= 14.45
                  and abs(summ["end"][1] + 10.5) <= 0.16, {"end": summ["end"]})
            check(tag + ":probe_present_on_structure", an["onBuildingSamples"] >= 10
                  and an["probeMissingOnBuilding"] == 0, an)
            check(tag + ":returns_to_ground_0", an["outsideSamples"] >= 1
                  and an["outsideMaxAbsZ"] is not None and an["outsideMaxAbsZ"] <= 0.02, an)
            check(tag + ":starts_at_hall_042", an["topSamples"] >= 10 and an["topZMin"] is not None
                  and an["topZMin"] >= 0.39 and an["topZMax"] <= 0.45, an)
            check(tag + ":ramp_smooth_monotonic", an["rampSamples"] >= 8
                  and an["rampMonotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.25, an)
            check(tag + ":lane_held", an["maxLaneDeviation"] is not None and an["maxLaneDeviation"] <= 0.18, an)

            # sprint variant (exercises sub-stepping: 9.5 m/s -> 2+ substeps/frame)
            tag = "west_entry_sprint_m1050"
            st = teleport(page, [14.2, -10.5, 0.0], 90.0)
            walk = run_walk(page, [{"x": 35.0, "y": -10.5, "tol": 0.2, "label": "east_end_sprint"}], sprint=True, timeout_s=30.0)
            rec = record_walk(tag, walk, {"laneY": -10.5, "direction": "east", "sprint": True})
            an = analyze_west_entry(walk["samples"], -10.5, "east")
            rec["analysis"] = an
            walk_common_checks(tag, rec, require_probe=False)
            summ = rec["summary"]
            check(tag + ":reached_X35_sprint", (not rec["timedOut"]) and summ["end"][0] >= 34.8
                  and abs(summ["end"][1] + 10.5) <= 0.2, {"end": summ["end"]})
            check(tag + ":hall_height_042", an["topSamples"] >= 5 and an["topZMin"] is not None
                  and an["topZMin"] >= 0.39 and an["topZMax"] <= 0.45, an)
            check(tag + ":probe_present_on_structure", an["probeMissingOnBuilding"] == 0 and an["onBuildingSamples"] >= 5, an)

            # third-person variant
            tag = "west_entry_third_person_m1050"
            page.evaluate("() => window.__campusDebug.setPerspective('third')")
            st = teleport(page, [14.2, -10.5, 0.0], 90.0)
            # teleport() resets perspective to first; set third again after teleport
            page.evaluate("() => window.__campusDebug.setPerspective('third')")
            wait_frames(page, 4)
            walk = run_walk(page, [{"x": 35.0, "y": -10.5, "tol": 0.2, "label": "east_end_third"}], timeout_s=30.0)
            rec = record_walk(tag, walk, {"laneY": -10.5, "direction": "east", "perspective": "third"})
            an = analyze_west_entry(walk["samples"], -10.5, "east")
            rec["analysis"] = an
            walk_common_checks(tag, rec, require_probe=False)
            summ = rec["summary"]
            check(tag + ":reached_X35", (not rec["timedOut"]) and summ["end"][0] >= 34.8
                  and abs(summ["end"][1] + 10.5) <= 0.2, {"end": summ["end"]})
            check(tag + ":hall_height_042", an["topSamples"] >= 5 and an["topZMin"] is not None
                  and an["topZMin"] >= 0.39 and an["topZMax"] <= 0.45, an)
            page.evaluate("() => window.__campusDebug.setPerspective('first')")
            wait_frames(page, 4)

            # =============================================================
            # 2b. South 3-step entrance
            # =============================================================
            print("\n--- 2b. South 3-step entrance (Y -17.5 -> -10.5) ---")

            def analyze_south_steps(samples: list[dict[str, Any]], x_lane: float, direction: str) -> dict[str, Any]:
                below_cut = lane_samples(samples, lambda x, y, z: y <= -16.2)
                structure = lane_samples(samples, lambda x, y, z: -16.05 <= y <= -10.3)
                probe_missing_struct = [s for s in structure if not s.get("probeMesh")]
                step_zone = lane_samples(samples, lambda x, y, z: -16.05 <= y <= -13.9)
                zs_zone = [float(s["z"]) for s in step_zone]
                allowed = [0.0, 0.14, 0.28, 0.42]
                unexpected = [
                    {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"]}
                    for s in step_zone
                    if min(abs(float(s["z"]) - a) for a in allowed) > 0.02
                ]
                hits = {lvl: any(abs(float(s["z"]) - lvl) <= 0.02 for s in step_zone)
                        for lvl in (0.14, 0.28, 0.42)}
                if direction == "down":
                    hits["0.000"] = any(abs(float(s["z"]) - 0.0) <= 0.02 for s in step_zone)
                lane_dev = [abs(float(s["x"]) - x_lane) for s in samples]
                return {
                    "belowCutSamples": len(below_cut),
                    "belowCutMaxAbsZ": round(max((abs(float(s["z"])) for s in below_cut), default=0.0), 4),
                    "structureSamples": len(structure),
                    "probeMissingInStructure": len(probe_missing_struct),
                    "probeMissingExamples": probe_missing_struct[:5],
                    "stepZoneSamples": len(step_zone),
                    "levelsHit": hits,
                    "unexpectedHeights": unexpected[:8],
                    "unexpectedHeightCount": len(unexpected),
                    "maxLaneDeviation": round(max(lane_dev), 4) if lane_dev else None,
                }

            for x_lane, xtag in ((32.60, "3260"), (32.30, "3230"), (32.90, "3290")):
                tag = "south_steps_up_%s" % xtag
                st = teleport(page, [x_lane, -17.5, 0.0], 0.0)
                check(tag + ":start_grounded", bool(st["grounded"]) and abs(st["playerBlender"][2]) <= 0.03, st)
                walk = run_walk(page, [{"x": x_lane, "y": -10.5, "tol": 0.18, "label": "corridor_1f"}], timeout_s=30.0)
                rec = record_walk(tag, walk, {"laneX": x_lane, "direction": "north"})
                an = analyze_south_steps(walk["samples"], x_lane, "up")
                rec["analysis"] = an
                walk_common_checks(tag, rec, require_probe=False)
                summ = rec["summary"]
                check(tag + ":reached_corridor", (not rec["timedOut"]) and summ["end"][1] >= -10.75
                      and abs(summ["end"][2] - 0.42) <= 0.03 and abs(summ["end"][0] - x_lane) <= 0.16,
                      {"end": summ["end"]})
                check(tag + ":start_height_0", an["belowCutSamples"] >= 1 and an["belowCutMaxAbsZ"] <= 0.02, an)
                check(tag + ":probe_present_in_structure", an["structureSamples"] >= 10
                      and an["probeMissingInStructure"] == 0, an)
                check(tag + ":three_treads_014_028_042",
                      an["levelsHit"].get(0.14) and an["levelsHit"].get(0.28) and an["levelsHit"].get(0.42)
                      and an["stepZoneSamples"] >= 6, an)
                check(tag + ":only_tread_heights", an["unexpectedHeightCount"] == 0, an)
                check(tag + ":no_teleport_above_3step_rise", summ["maxAbsDzPerSample"] <= 0.42 + 0.08, {
                    "maxAbsDzPerSample": summ["maxAbsDzPerSample"], "at": summ["maxDzAt"],
                })
                check(tag + ":lane_held", an["maxLaneDeviation"] is not None and an["maxLaneDeviation"] <= 0.16, an)

            tag = "south_steps_down_3260"
            st = teleport(page, [32.6, -10.5, 0.42], 180.0)
            check(tag + ":start_grounded_at_042", bool(st["grounded"]) and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
            walk = run_walk(page, [{"x": 32.6, "y": -17.5, "tol": 0.18, "label": "stair_foot_0"}], timeout_s=30.0)
            rec = record_walk(tag, walk, {"laneX": 32.6, "direction": "south"})
            an = analyze_south_steps(walk["samples"], 32.6, "down")
            rec["analysis"] = an
            walk_common_checks(tag, rec, require_probe=False)
            summ = rec["summary"]
            check(tag + ":reached_south_ground", (not rec["timedOut"]) and summ["end"][1] <= -17.2
                  and abs(summ["end"][2]) <= 0.02 and abs(summ["end"][0] - 32.6) <= 0.16, {"end": summ["end"]})
            check(tag + ":ends_ground_0", an["belowCutSamples"] >= 1 and an["belowCutMaxAbsZ"] <= 0.02, an)
            check(tag + ":probe_present_in_structure", an["structureSamples"] >= 5
                  and an["probeMissingInStructure"] == 0, an)
            check(tag + ":three_treads_042_028_014_0",
                  an["levelsHit"].get(0.14) and an["levelsHit"].get(0.28) and an["levelsHit"].get(0.42)
                  and an["levelsHit"].get("0.000") and an["stepZoneSamples"] >= 6, an)
            check(tag + ":only_tread_heights", an["unexpectedHeightCount"] == 0, an)
            check(tag + ":no_teleport_above_3step_rise", summ["maxAbsDzPerSample"] <= 0.42 + 0.08, {
                "maxAbsDzPerSample": summ["maxAbsDzPerSample"], "at": summ["maxDzAt"],
            })
            check(tag + ":lane_held", an["maxLaneDeviation"] is not None and an["maxLaneDeviation"] <= 0.16, an)

            # =============================================================
            # 2c. 1F corridor full line + reverse + sprint
            # =============================================================
            print("\n--- 2c. 1F corridor full line (X 21.2 <-> 69.5) ---")

            def analyze_corridor(samples: list[dict[str, Any]], direction: str) -> dict[str, Any]:
                zs = [float(s["z"]) for s in samples]
                ys = [float(s["y"]) for s in samples]
                xs = [float(s["x"]) for s in samples]
                max_back = 0.0
                for a, b in zip(xs, xs[1:]):
                    d = (b - a) if direction == "east" else (a - b)
                    if d < 0:
                        max_back = max(max_back, -d)
                return {
                    "zMin": round(min(zs), 4) if zs else None,
                    "zMax": round(max(zs), 4) if zs else None,
                    "laneDeviationMax": round(max((abs(y + 10.5) for y in ys), default=0.0), 4),
                    "xCoverage": [round(min(xs), 3), round(max(xs), 3)] if xs else None,
                    "maxBackwardStepM": round(max_back, 4),
                    "zOutOfBand": [
                        {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"]}
                        for s in samples if not (0.40 <= float(s["z"]) <= 0.44)
                    ][:8],
                    "zOutOfBandCount": sum(1 for z in zs if not (0.40 <= z <= 0.44)),
                }

            corridor_specs = [
                ("corridor_east_walk", [21.2, -10.5, 0.42], 90.0, 69.5, "east", False, 45.0),
                ("corridor_west_walk", [69.5, -10.5, 0.42], 270.0, 21.2, "west", False, 45.0),
                ("corridor_east_sprint", [21.2, -10.5, 0.42], 90.0, 69.5, "east", True, 30.0),
            ]
            for tag, start_pos, yaw, target_x, direction, sprint, tmo in corridor_specs:
                st = teleport(page, start_pos, yaw)
                check(tag + ":start_grounded_at_042", bool(st["grounded"])
                      and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
                walk = run_walk(page, [{"x": target_x, "y": -10.5, "tol": 0.2, "label": "corridor_end"}],
                                sprint=sprint, timeout_s=tmo)
                rec = record_walk(tag, walk, {"direction": direction, "sprint": sprint})
                an = analyze_corridor(walk["samples"], direction)
                rec["analysis"] = an
                walk_common_checks(tag, rec)
                summ = rec["summary"]
                reached = (summ["end"][0] >= 69.25) if direction == "east" else (summ["end"][0] <= 21.45)
                check(tag + ":full_corridor_reached", (not rec["timedOut"]) and reached
                      and abs(summ["end"][1] + 10.5) <= 0.16, {"end": summ["end"], "wallSeconds": rec["wallSeconds"]})
                check(tag + ":foot_height_040_to_044", an["zOutOfBandCount"] == 0 and summ["count"] >= 30, an)
                check(tag + ":flat_no_step_jump", summ["maxAbsDzPerSample"] <= 0.03, {
                    "maxAbsDzPerSample": summ["maxAbsDzPerSample"], "at": summ["maxDzAt"],
                })
                check(tag + ":lane_held", an["laneDeviationMax"] <= 0.16, an)

            # =============================================================
            # 2d. Both stairwells: 4 floor intervals x 2 flights x 12 treads up & down
            # =============================================================
            print("\n--- 2d. Dogleg stairwells: full 5-floor round trips ---")

            def analyze_stairs(samples: list[dict[str, Any]], walk: dict[str, Any],
                               path: list[dict[str, Any]], direction: str) -> dict[str, Any]:
                events = walk.get("waypointEvents") or []
                ev_by_idx = {int(e["wpIndex"]): e for e in events}
                wp_checks: list[dict[str, Any]] = []
                wp_ok = True
                for idx, wp in enumerate(path):
                    ev = ev_by_idx.get(idx)
                    ez = wp.get("expectZ")
                    ok = ev is not None and bool(ev.get("grounded")) and ev.get("probeMesh") is not None
                    zdiff = None
                    if ev is not None and isinstance(ez, (int, float)):
                        zdiff = round(float(ev["z"]) - ez, 4)
                        if abs(zdiff) > 0.03:
                            ok = False
                    if not ok:
                        wp_ok = False
                    wp_checks.append({
                        "wpIndex": idx, "label": wp.get("label"), "expectZ": ez,
                        "reached": ev is not None,
                        "z": ev["z"] if ev is not None else None,
                        "x": ev["x"] if ev is not None else None,
                        "y": ev["y"] if ev is not None else None,
                        "zDelta": zdiff,
                        "grounded": ev.get("grounded") if ev is not None else None,
                        "probeMesh": ev.get("probeMesh") if ev is not None else None,
                        "snap": ev.get("snap") if ev is not None else None,
                        "ok": ok,
                    })

                flight_runs: list[dict[str, Any]] = []
                all_flights_ok = True
                for idx, wp in enumerate(path):
                    kind = wp.get("kind")
                    if kind not in ("left_flight", "right_flight"):
                        continue
                    f = int(wp["floor"])
                    if kind == "left_flight":
                        start_z = FLOORS[f]
                        end_z = FLOORS[f] + HALF_RISE
                        expected = [FLOORS[f] + k * RISE for k in range(1, 13)]
                    else:
                        start_z = FLOORS[f] + HALF_RISE
                        end_z = FLOORS[f + 1]
                        expected = [FLOORS[f] + HALF_RISE + k * RISE for k in range(1, 13)]
                    allowed = [start_z, end_z] + expected
                    seg = [s for s in samples if int(s.get("wp", -1)) == idx]
                    hits = level_hits(seg, expected)
                    unexpected = [
                        {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"]}
                        for s in seg
                        if min(abs(float(s["z"]) - a) for a in allowed) > 0.022
                    ]
                    zs_seg = [float(s["z"]) for s in seg]
                    span = (max(zs_seg) - min(zs_seg)) if zs_seg else 0.0
                    seg_grounded = all(bool(s.get("grounded")) for s in seg) and len(seg) > 0
                    seg_probe = all(s.get("probeMesh") for s in seg) and len(seg) > 0
                    n_hit = sum(1 for h in hits if h)
                    z_first = zs_seg[0] if zs_seg else None
                    z_last = zs_seg[-1] if zs_seg else None
                    vertical_travel = abs(z_last - z_first) if (z_first is not None and z_last is not None) else 0.0
                    ends_at_landings = (
                        z_first is not None and z_last is not None
                        and min(abs(z_first - start_z), abs(z_first - end_z)) <= 0.025
                        and min(abs(z_last - start_z), abs(z_last - end_z)) <= 0.03
                    )
                    travel_ok = ends_at_landings and abs(vertical_travel - HALF_RISE) <= 0.045
                    run_ok = (len(seg) >= 8 and n_hit >= 10 and len(unexpected) == 0
                              and seg_grounded and seg_probe and travel_ok and span >= 10.5 * RISE)
                    if not run_ok:
                        all_flights_ok = False
                    flight_runs.append({
                        "wpIndex": idx, "label": wp.get("label"), "flight": kind, "floor": f,
                        "dir": wp.get("dir"), "samples": len(seg),
                        "levelsHit": n_hit, "levelsExpected": 12,
                        "missingLevels": [k + 1 for k, h in enumerate(hits) if not h],
                        "spanM": round(span, 4), "zFirst": z_first, "zLast": z_last,
                        "verticalTravelM": round(vertical_travel, 4),
                        "expectVerticalTravelM": HALF_RISE,
                        "endsAtLandings": ends_at_landings,
                        "unexpectedHeights": unexpected[:5],
                        "groundedAll": seg_grounded, "probeAll": seg_probe, "ok": run_ok,
                    })
                summ = trace_summary(samples)
                return {
                    "direction": direction,
                    "allWaypointsReached": len(events) == len(path),
                    "waypointsOk": wp_ok,
                    "waypointChecks": wp_checks,
                    "flightRuns": flight_runs,
                    "flightsOk": all_flights_ok,
                    "summary": summ,
                }

            for well, xl, xr in (("west", 31.55, 33.65), ("east", 65.75, 67.45)):
                print("    stairwell %s (c=%.3f, XL=%.2f, XR=%.2f)" % (well, 32.6 if well == "west" else 66.6, xl, xr))
                up_tag = "stairs_%s_up" % well
                down_tag = "stairs_%s_down" % well
                st = teleport(page, [xl, -10.5, 0.42], 0.0)
                check(up_tag + ":start_grounded_in_corridor",
                      bool(st["grounded"]) and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
                up_path = build_stair_up_path(xl, xr)
                walk_up = run_walk(page, up_path, timeout_s=140.0)
                rec_up = record_walk(up_tag, walk_up, {"well": well})
                an_up = analyze_stairs(walk_up["samples"], walk_up, up_path, "up")
                rec_up["analysis"] = an_up
                check(up_tag + ":completed_without_stall",
                      (not rec_up["timedOut"]) and (not rec_up["stuck"]) and an_up["allWaypointsReached"],
                      {"reason": rec_up["reason"], "reached": rec_up["waypointsReached"],
                       "of": rec_up["waypointCount"], "wallSeconds": rec_up["wallSeconds"]})
                check(up_tag + ":all_landing_heights_exact", an_up["waypointsOk"], [
                    {"label": c["label"], "expectZ": c["expectZ"], "z": c["z"], "zDelta": c["zDelta"],
                     "reached": c["reached"], "grounded": c["grounded"], "ok": c["ok"]}
                    for c in an_up["waypointChecks"] if not c["ok"]
                ])
                summ_up = an_up["summary"]
                check(up_tag + ":grounded_all_frames", summ_up.get("ungroundedCount", 1) == 0, {
                    "ungroundedCount": summ_up.get("ungroundedCount"),
                    "frames": summ_up.get("ungroundedFrames"),
                })
                check(up_tag + ":probe_present_all", summ_up.get("probeMissingCount", 1) == 0, {
                    "probeMissingCount": summ_up.get("probeMissingCount"),
                    "examples": summ_up.get("probeMissingExamples"),
                })
                check(up_tag + ":feet_match_probe", summ_up.get("probeMismatchCount", 1) == 0, {
                    "probeMismatchCount": summ_up.get("probeMismatchCount"),
                    "examples": summ_up.get("probeMismatchExamples"),
                })
                check(up_tag + ":no_stall", summ_up.get("maxStallRun", 99) <= 6
                      and summ_up.get("stallFrames", 99) <= max(6, int(0.03 * summ_up.get("count", 0))), {
                    "stallFrames": summ_up.get("stallFrames"), "maxStallRun": summ_up.get("maxStallRun"),
                    "examples": summ_up.get("stallExamples"),
                })
                check(up_tag + ":each_flight_exactly_1925mm_travel",
                      an_up["flightsOk"] and all(
                          abs(r["verticalTravelM"] - HALF_RISE) <= 0.045 and r["endsAtLandings"]
                          for r in an_up["flightRuns"]),
                      [{"label": r["label"], "verticalTravelM": r["verticalTravelM"],
                        "expect": r["expectVerticalTravelM"], "endsAtLandings": r["endsAtLandings"]}
                       for r in an_up["flightRuns"] if not r["ok"]])
                check(up_tag + ":all_8_flights_12_treads_each", an_up["flightsOk"], [
                    {"label": r["label"], "samples": r["samples"], "levelsHit": r["levelsHit"],
                     "missing": r["missingLevels"], "spanM": r["spanM"], "unexpected": r["unexpectedHeights"],
                     "groundedAll": r["groundedAll"], "probeAll": r["probeAll"]}
                    for r in an_up["flightRuns"] if not r["ok"]
                ])
                check(up_tag + ":reached_5f_1582",
                      abs(summ_up["end"][2] - FLOORS[4]) <= 0.03 and abs(summ_up["end"][0] - xl) <= 0.28
                      and abs(summ_up["end"][1] + 7.60) <= 0.28, {"end": summ_up["end"]})
                check(up_tag + ":no_down_snap_while_ascending", summ_up.get("snapCount", 0) <= 4, {
                    "snapCount": summ_up.get("snapCount"),
                })

                # descent continues from the 5F landing
                down_path = build_stair_down_path(xl, xr)
                walk_down = run_walk(page, down_path, timeout_s=140.0)
                rec_down = record_walk(down_tag, walk_down, {"well": well})
                an_down = analyze_stairs(walk_down["samples"], walk_down, down_path, "down")
                rec_down["analysis"] = an_down
                check(down_tag + ":completed_without_stall",
                      (not rec_down["timedOut"]) and (not rec_down["stuck"]) and an_down["allWaypointsReached"],
                      {"reason": rec_down["reason"], "reached": rec_down["waypointsReached"],
                       "of": rec_down["waypointCount"], "wallSeconds": rec_down["wallSeconds"]})
                check(down_tag + ":all_landing_heights_exact", an_down["waypointsOk"], [
                    {"label": c["label"], "expectZ": c["expectZ"], "z": c["z"], "zDelta": c["zDelta"],
                     "reached": c["reached"], "grounded": c["grounded"], "ok": c["ok"]}
                    for c in an_down["waypointChecks"] if not c["ok"]
                ])
                summ_down = an_down["summary"]
                check(down_tag + ":grounded_all_frames_step_down_snap", summ_down.get("ungroundedCount", 1) == 0, {
                    "ungroundedCount": summ_down.get("ungroundedCount"),
                    "frames": summ_down.get("ungroundedFrames"),
                })
                check(down_tag + ":probe_present_all", summ_down.get("probeMissingCount", 1) == 0, {
                    "probeMissingCount": summ_down.get("probeMissingCount"),
                    "examples": summ_down.get("probeMissingExamples"),
                })
                check(down_tag + ":feet_match_probe", summ_down.get("probeMismatchCount", 1) == 0, {
                    "probeMismatchCount": summ_down.get("probeMismatchCount"),
                    "examples": summ_down.get("probeMismatchExamples"),
                })
                check(down_tag + ":no_stall", summ_down.get("maxStallRun", 99) <= 6
                      and summ_down.get("stallFrames", 99) <= max(6, int(0.03 * summ_down.get("count", 0))), {
                    "stallFrames": summ_down.get("stallFrames"), "maxStallRun": summ_down.get("maxStallRun"),
                    "examples": summ_down.get("stallExamples"),
                })
                check(down_tag + ":each_flight_exactly_1925mm_travel",
                      an_down["flightsOk"] and all(
                          abs(r["verticalTravelM"] - HALF_RISE) <= 0.045 and r["endsAtLandings"]
                          for r in an_down["flightRuns"]),
                      [{"label": r["label"], "verticalTravelM": r["verticalTravelM"],
                        "expect": r["expectVerticalTravelM"], "endsAtLandings": r["endsAtLandings"]}
                       for r in an_down["flightRuns"] if not r["ok"]])
                check(down_tag + ":all_8_flights_12_treads_each", an_down["flightsOk"], [
                    {"label": r["label"], "samples": r["samples"], "levelsHit": r["levelsHit"],
                     "missing": r["missingLevels"], "spanM": r["spanM"], "unexpected": r["unexpectedHeights"],
                     "groundedAll": r["groundedAll"], "probeAll": r["probeAll"]}
                    for r in an_down["flightRuns"] if not r["ok"]
                ])
                check(down_tag + ":snap_count_matches_96_steps", summ_down.get("snapCount", 0) >= 90, {
                    "snapDelta": summ_down.get("snapCount"), "expectedSteps": 96,
                })
                check(down_tag + ":returned_to_1f_042",
                      abs(summ_down["end"][2] - FLOORS[0]) <= 0.03
                      and abs(summ_down["end"][1] + 10.5) <= 0.28
                      and abs(summ_down["end"][0] - xl) <= 0.28, {"end": summ_down["end"]})
                check(down_tag + ":never_below_1f_floor", summ_down["min"][2] >= FLOORS[0] - 0.03, {
                    "minZ": summ_down["min"][2],
                })
                check(up_tag + ":never_below_or_above_bounds",
                      summ_up["min"][2] >= FLOORS[0] - 0.03 and summ_up["max"][2] <= FLOORS[4] + 0.25, {
                    "minZ": summ_up["min"][2], "maxZ": summ_up["max"][2],
                  })

            # =============================================================
            # 3. Negative blocking walks
            # =============================================================
            print("\n--- 3. Negative blocking walks ---")
            step_js = "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)"

            negative_cases = [
                {
                    "name": "classroom_wood_door",
                    "desc": "教室木门（X=35.75, Y=-8.66）可靠阻挡",
                    "start": [35.75, -10.2, 0.42], "yawDeg": 0.0, "holdS": 2.6,
                    # walking north (+Y) into the wall plane Y=-8.66: every sample must keep y <= -8.94
                    "axis": "y", "mode": "max_le", "limit": -8.66 - 0.28,
                    "approach": ("y", ">=", -9.35),
                    "step": {"from": [35.75, -10.0, 0.42], "to": [35.75, -7.0, 0.42]},
                },
                {
                    "name": "classroom_north_window_sill_wall",
                    "desc": "教室北窗下墙（X=38.0, Y=-8.66）可靠阻挡",
                    "start": [38.0, -10.2, 0.42], "yawDeg": 0.0, "holdS": 2.6,
                    "axis": "y", "mode": "max_le", "limit": -8.66 - 0.28,
                    "approach": ("y", ">=", -9.35),
                    "step": {"from": [38.0, -10.0, 0.42], "to": [38.0, -7.0, 0.42]},
                },
                {
                    "name": "south_column_front",
                    "desc": "南立柱正面（X=30.40, Y=-13.70）可靠阻挡",
                    "start": [30.40, -11.4, 0.42], "yawDeg": 180.0, "holdS": 2.6,
                    # walking south (-Y) into the column at Y=-13.70 (shaft 0.44 square -> north
                    # face Y=-13.48, foot 0.94 square -> north face Y=-13.23; player radius 0.36
                    # -> expected stop Y in [-13.12, -12.87]). Every sample must keep y >= -13.20.
                    "axis": "y", "mode": "min_ge", "limit": -13.20,
                    "approach": ("y", "<=", -12.55),
                    "step": {"from": [30.40, -11.6, 0.42], "to": [30.40, -15.6, 0.42]},
                },
                {
                    "name": "east_toilet_solid_wall",
                    "desc": "东厕实墙（从 (71.0,-7.45,0.02) 向西走向 X=69.0）可靠阻挡",
                    "start": [71.0, -7.45, 0.02], "yawDeg": 270.0, "holdS": 2.6,
                    # walking west (-X) into the east wall face X=70: every sample must keep x >= 69.75
                    "axis": "x", "mode": "min_ge", "limit": 70.0 - 0.25,
                    "approach": ("x", "<=", 70.85),
                    "step": {"from": [71.0, -7.45, 0.02], "to": [68.0, -7.45, 0.02]},
                },
            ]
            neg_report: dict[str, Any] = {}
            results["negativeBlocking"] = neg_report
            for nc in negative_cases:
                name = nc["name"]
                st = teleport(page, nc["start"], nc["yawDeg"])
                walk = run_walk(page, None, heading_deg=nc["yawDeg"], autopilot=False, timeout_s=nc["holdS"])
                samples = walk.get("samples") or []
                summ = trace_summary(samples)
                # per-frame blocked direction / normal samples
                blocked_normals = [
                    {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"], "nx": s.get("nx"), "ny": s.get("ny")}
                    for s in samples if s.get("blocked")
                ]
                axis_idx = 0 if nc["axis"] == "x" else 1
                coords = [float(s[nc["axis"]]) for s in samples] or [float(st["playerBlender"][axis_idx])]
                final_pt = summ["end"] if summ.get("end") else st["playerBlender"]
                if nc["mode"] == "max_le":
                    extreme = max(coords)
                    blocked_ok = extreme <= nc["limit"]
                else:
                    extreme = min(coords)
                    blocked_ok = extreme >= nc["limit"]
                chk_axis, chk_op, chk_val = nc["approach"]
                chk_c = float(final_pt[0 if chk_axis == "x" else 1])
                approached = (chk_c <= chk_val) if chk_op == "<=" else (chk_c >= chk_val)
                step_res = page.evaluate(step_js, nc["step"])
                last_blocked = blocked_normals[-1] if blocked_normals else None
                neg_entry = {
                    "desc": nc["desc"], "start": nc["start"], "yawDeg": nc["yawDeg"],
                    "holdSeconds": walk.get("wallSeconds"), "samples": summ.get("count"),
                    "final": final_pt, "min": summ.get("min"), "max": summ.get("max"),
                    "groundedAll": summ.get("ungroundedCount", 1) == 0,
                    "ungroundedCount": summ.get("ungroundedCount"),
                    "blockedFrames": len(blocked_normals),
                    "lastBlockedNormalSample": last_blocked,
                    "blockedNormalsSample": blocked_normals[-6:],
                    "collisionStep": step_res,
                    "checks": {
                        "blockedBeforeWall": blocked_ok,
                        "approached": approached,
                        "collisionStepBlocked": bool(isinstance(step_res, dict) and step_res.get("blocked") is True),
                    },
                    "trace": downsample_trace(samples, 60),
                }
                neg_report[name] = neg_entry
                check("negative:%s:blocked" % name, blocked_ok, {
                    "final": final_pt, "axis": nc["axis"], "mode": nc["mode"],
                    "extreme": round(extreme, 4), "limit": nc["limit"],
                    "min": summ.get("min"), "max": summ.get("max"),
                })
                check("negative:%s:approached_obstacle" % name, approached, {"final": final_pt})
                check("negative:%s:collision_step_blocked" % name,
                      bool(isinstance(step_res, dict) and step_res.get("blocked") is True), step_res)
                check("negative:%s:grounded_all" % name, summ.get("ungroundedCount", 1) == 0, {
                    "ungroundedCount": summ.get("ungroundedCount"),
                })
                check("negative:%s:collision_normal_recorded" % name, len(blocked_normals) >= 3, {
                    "blockedFrames": len(blocked_normals), "last": last_blocked,
                })

            # =============================================================
            # 4. classroom door: 1F enter/exit cycles + 2F no false trigger
            # =============================================================
            print("\n--- 4. classroom door: 1F enter/exit + 2F anti-false-trigger ---")
            door_report: dict[str, Any] = {}
            results["door"] = door_report
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior(); d.setFlying(false); d.setPerspective('first'); }"
            )
            wait_frames(page, 4)

            st1 = teleport(page, [25.5, -10.5, 0.42], 90.0, frames=10)
            ds1 = read_door_state(page)
            door_report["firstFloor"] = {"state": st1, "door": ds1}
            nearest1 = ds1.get("nearest") if isinstance(ds1.get("nearest"), dict) else None

            def modal_matches(door: dict[str, Any] | None, expect_id: str, expect_z: float) -> bool:
                return bool(
                    door and door.get("id") == expect_id
                    and abs(float(door["door"][0]) - 25.5) <= 1e-6
                    and abs(float(door["door"][1]) + 10.5) <= 1e-6
                    and abs(float(door["door"][2]) - expect_z) <= 1e-6
                    and float(door.get("verticalDeltaM", 99)) <= 0.001
                )

            check("door_1f:nearest_is_classroom", modal_matches(nearest1, "classroom", 0.42), ds1.get("nearest"))
            check("door_1f:extension_query_matches",
                  isinstance(ds1.get("extNearest"), dict) and ds1["extNearest"].get("id") == "classroom",
                  ds1.get("extNearest"))
            check("door_1f:prompt_visible_and_mentions_classroom",
                  ds1.get("promptHidden") is False and "教室" in (ds1.get("promptText") or ""),
                  {"hidden": ds1.get("promptHidden"), "text": ds1.get("promptText"),
                   "visibleClass": ds1.get("promptVisibleClass")})
            queries = ds1.get("queries") or {}
            check("door_query:1f_triggers", isinstance(queries.get("q1f"), dict) and queries["q1f"].get("id") == "classroom",
                  queries.get("q1f"))
            check("door_query:2f_same_xy_is_null", queries.get("q2f") is None, queries.get("q2f"))
            check("door_query:above_060_is_null", queries.get("qAbove") is None, queries.get("qAbove"))
            check("door_query:within_060_triggers",
                  isinstance(queries.get("qWithin"), dict) and queries["qWithin"].get("id") == "classroom",
                  {"query": queries.get("qWithin")})
            check("door_query:outside_radius_is_null", queries.get("qFar") is None, queries.get("qFar"))

            tex_before = int(page.evaluate("() => window.__campusDebug.getStats().activeTextureCount"))

            cycles: list[dict[str, Any]] = []
            for cyc in (1, 2):
                page.keyboard.press("KeyE")
                entered = False
                try:
                    page.wait_for_function(
                        "() => window.__campusDebug.getActiveInterior() === 'classroom'",
                        timeout=180000,
                    )
                    entered = True
                except PlaywrightError:
                    entered = False
                wait_frames(page, 15)
                inside = read_state(page)
                enter_ok = bool(entered) and inside["active"] == "classroom" \
                    and "classroom" in str(inside["packageName"]) and bool(inside["grounded"])
                page.keyboard.press("KeyE")
                exited = False
                try:
                    page.wait_for_function(
                        "() => window.__campusDebug.getActiveInterior() === null"
                        " && window.__campusDebug.getStats().packageName === 'campus_exterior.glb'",
                        timeout=60000,
                    )
                    exited = True
                except PlaywrightError:
                    exited = False
                wait_frames(page, 12)
                after = read_state(page)
                pb = after["playerBlender"]
                exit_ok = bool(exited) and after["active"] is None and after["packageName"] == "campus_exterior.glb" \
                    and abs(pb[0] - 23.2) <= 0.12 and abs(pb[1] + 10.5) <= 0.12 \
                    and abs(pb[2] - 0.42) <= 0.03 and bool(after["grounded"])
                cycles.append({"cycle": cyc, "entered": enter_ok, "inside": inside,
                               "exited": exit_ok, "afterExit": after})
                check("door_1f:cycle%d_enter_classroom" % cyc, enter_ok, {
                    "active": inside["active"], "packageName": inside["packageName"], "grounded": inside["grounded"],
                })
                check("door_1f:cycle%d_exit_returns_to_042" % cyc, exit_ok, {
                    "playerBlender": pb, "grounded": after["grounded"], "packageName": after["packageName"],
                })
            door_report["cycles"] = cycles

            # texture release after interior cycles
            wait_frames(page, 20)
            page.wait_for_timeout(400)
            tex_after = int(page.evaluate("() => window.__campusDebug.getStats().activeTextureCount"))
            results["textureDelta"].update({
                "beforeClassroomCycles": tex_before,
                "afterClassroomCycles": tex_after,
                "delta": tex_after - tex_before,
                "note": "两轮教室进出后 activeTextureCount 必须回到室内前基线（共享 HDR/室外仍在）",
            })
            check("door_1f:textures_released_after_cycles", tex_after - tex_before == 0, {
                "before": tex_before, "after": tex_after, "delta": tex_after - tex_before,
            })

            # 2F corridor directly above the 1F classroom door must not trigger it
            st2 = teleport(page, [25.5, -10.5, 4.27], 90.0, frames=12)
            ds2 = read_door_state(page)
            door_report["secondFloor"] = {"state": st2, "door": ds2}
            check("door_2f:teleport_lands_at_427", abs(st2["playerBlender"][2] - 4.27) <= 0.03 and bool(st2["grounded"]), st2)
            check("door_2f:nearest_door_is_null", ds2.get("nearest") is None, ds2.get("nearest"))
            check("door_2f:extension_door_is_null", ds2.get("extNearest") is None, ds2.get("extNearest"))
            check("door_2f:prompt_hidden_or_no_classroom",
                  (ds2.get("promptHidden") is True) or ("教室" not in (ds2.get("promptText") or "")),
                  {"hidden": ds2.get("promptHidden"), "text": ds2.get("promptText"),
                   "extPromptText": ds2.get("extPromptText")})
            check("door_2f:interior_manager_prompt_null", ds2.get("extPromptText") in (None, False),
                  {"extPromptText": ds2.get("extPromptText")})
            page.keyboard.press("KeyE")
            page.wait_for_timeout(700)
            wait_frames(page, 6)
            st2b = read_state(page)
            check("door_2f:E_does_not_enter_classroom",
                  st2b["active"] is None and st2b["loadState"].get("pending") is None
                  and st2b["packageName"] == "campus_exterior.glb", {
                      "active": st2b["active"], "loadState": st2b["loadState"],
                      "packageName": st2b["packageName"],
                  })
            # 1F trigger still works after 2F test (no corrupted nearby state)
            st3 = teleport(page, [25.5, -10.5, 0.42], 90.0, frames=10)
            ds3 = read_door_state(page)
            check("door_2f:back_to_1f_still_triggers",
                  isinstance(ds3.get("nearest"), dict) and ds3["nearest"].get("id") == "classroom", ds3.get("nearest"))

            # =============================================================
            # 5. Four GPU comparison screenshots (contract §4.5)
            # =============================================================
            print("\n--- 5. GPU screenshots -> screenshots/r2_w1a/ ---")
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior(); d.setFlying(false); d.setPerspective('first'); d.setMood('morning'); }"
            )
            wait_frames(page, 25)
            page.wait_for_timeout(500)
            page.evaluate("() => window.__campusDebug.setHudVisible(false)")
            page.evaluate(
                """() => {
                  if (document.getElementById('r2-w1a-clean-ui')) return;
                  const style = document.createElement('style');
                  style.id = 'r2-w1a-clean-ui';
                  style.textContent = '#hud-root, #v3-ui-root, .campus-transition-veil, .campus-transition-pill { display: none !important; }';
                  document.head.appendChild(style);
                }"""
            )
            wait_frames(page, 15)

            shots = [
                {"name": "r2_w1a_west_entry.png", "pos": [16, -10.5, 1.75], "target": [35, -10.5, 2.05],
                 "ref": "P013876 西入口"},
                {"name": "r2_w1a_south_steps.png", "pos": [32.6, -18, 1.55], "target": [32.6, -13.7, 0.95],
                 "ref": "P013888 南梯"},
                {"name": "r2_w1a_west_stairwell.png", "pos": [32.6, -10.6, 2.02], "target": [32.6, -1.3, 3.24],
                 "ref": "P010592 西梯"},
                {"name": "r2_w1a_east_entry.png", "pos": [61, -10.5, 2.02], "target": [68, -8.3, 1.95],
                 "ref": "P016630 东口"},
            ]
            shots_report: list[dict[str, Any]] = []
            results["screenshots"] = shots_report
            for shot in shots:
                out = SHOT_DIR / shot["name"]
                existed_before = out.exists()
                before_mtime = out.stat().st_mtime if existed_before else 0.0
                cam_ok = page.evaluate(
                    "(a) => window.__campusDebug.setCameraBlender(a.pos, a.target, true)",
                    {"pos": shot["pos"], "target": shot["target"]},
                )
                wait_frames(page, 35)
                page.wait_for_timeout(400)
                page.screenshot(path=str(out), timeout=240000)
                size = out.stat().st_size if out.exists() else 0
                fresh = out.exists() and (not existed_before or (out.stat().st_mtime > before_mtime and out.stat().st_mtime >= started - 1))
                cam_reported = page.evaluate("() => window.__campusDebug.getStats().cameraBlender")
                rec = {
                    "name": shot["name"],
                    "path": str(out),
                    "relativePath": "screenshots/r2_w1a/" + shot["name"],
                    "bytes": size,
                    "freshlyWritten": bool(fresh),
                    "cameraSet": bool(cam_ok),
                    "pos": shot["pos"],
                    "target": shot["target"],
                    "cameraReportedBlender": cam_reported,
                    "reference": shot["ref"],
                    "inOutputDir": out.parent == SHOT_DIR,
                }
                shots_report.append(rec)
                ok_pos = (
                    isinstance(cam_reported, list) and len(cam_reported) == 3
                    and abs(float(cam_reported[0]) - shot["pos"][0]) <= 0.05
                    and abs(float(cam_reported[1]) - shot["pos"][1]) <= 0.05
                    and abs(float(cam_reported[2]) - shot["pos"][2]) <= 0.05
                )
                check("shot:" + shot["name"],
                      bool(cam_ok) and size > 5000 and fresh and ok_pos and rec["inOutputDir"],
                      {"bytes": size, "fresh": bool(fresh), "cameraReportedBlender": cam_reported, "pos": shot["pos"]})

            # =============================================================
            # 6. Final error / state audit
            # =============================================================
            final = page.evaluate(
                """() => {
                  const d = window.__campusDebug;
                  const s = d.getStats();
                  return {
                    activeTextureCount: s.activeTextureCount, errorCount: d.getErrorCount(),
                    errors: d.getErrors(), fps: s.fps, quality: s.quality, mood: s.mood,
                    activeInterior: d.getActiveInterior(), packageName: s.packageName,
                  };
                }"""
            )
            results["finalStats"] = final
            results["errors"] = {
                "consoleErrors": console_errors,
                "consoleWarnings": console_warnings[:40],
                "pageErrors": page_errors,
                "failedRequests": failed_reqs,
                "badResponses": bad_responses,
                "debugErrors": final["errors"],
                "debugErrorCount": int(final["errorCount"]),
                "externalRequests": external_reqs,
                "interiorRequests": interior_reqs,
                "audioRequests": audio_reqs,
            }
            check("errors:zero_console_errors", len(console_errors) == 0, {"errors": console_errors[:8]})
            check("errors:zero_page_errors", len(page_errors) == 0, {"errors": page_errors[:8]})
            check("errors:zero_debug_errors", int(final["errorCount"]) == 0, {"errors": final["errors"][:8]})
            check("errors:zero_http_errors", len(bad_responses) == 0, {"responses": bad_responses[:8]})
            check("errors:zero_failed_requests", len(failed_reqs) == 0, {"requests": failed_reqs[:8]})
            check("errors:zero_external_requests", len(external_reqs) == 0, {"urls": external_reqs[:8]})
            check("errors:only_classroom_interior_requested",
                  len(interior_reqs) >= 1 and all("/models/interiors/classroom.glb" in u for u in interior_reqs),
                  {"count": len(interior_reqs), "urls": sorted(set(interior_reqs))[:5]})
            check("final:no_active_interior", final["activeInterior"] is None
                  and final["packageName"] == "campus_exterior.glb", final)

            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    results["durationSec"] = round(time.time() - started, 2)
    results["finishedAt"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    npass = sum(1 for c in results["checks"].values() if c["ok"])
    nfail = len(results["checks"]) - npass
    print("\nR2 W1-A VERIFY: %s" % ("ALL PASS" if results["passed"] else "FAILED"))
    print("  checks: %d passed / %d failed  (%ss)" % (npass, nfail, results["durationSec"]))
    print("  report: %s" % REPORT_PATH)
    if nfail:
        for name, c in results["checks"].items():
            if not c["ok"]:
                print("  FAILED: %s" % name)
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
