#!/usr/bin/env python3
"""V3 Round-2 W1-A acceptance suite: 3# 麓问楼 (B4_TEACHING, S = -12.750).

Serves the built dist/ bundle over local HTTP, drives it in real-GPU Chromium
(ANGLE D3D11, 1280x720, quality=high) and verifies docs/V3_ROUND2_PRECISION_PLAN.md:

  1. Asset invariants: all seven interior GLBs keep their exact baseline SHA-256
     (.cache/campus/r2_baseline_sha256.json); exterior source/dist GLB bytes,
     lightmap-excluded raw bytes (<= 23 MiB = 24,117,248 B), expanded triangles,
     total/non-lightmap image counts and the 3-remaining-wing (B5/B3/B2) W1-B
     replication projection are recorded vs baseline (444f6b7) and hard caps.
  2. Real key-driven walks (per-frame samples of feet height, raw probeGroundRaw
     hit mesh, grounded state, horizontal progress and blocked-normal direction):
       - west entry (ramp X 14.76..19.80 -> tongue -> hall) at Y -10.50/-10.80/-10.20
         and reverse, plus sprint + third-person variants;
       - south 3-step entrance Y -17.5 -> -10.5 at X 32.60/32.30/32.90 and reverse;
       - 1F corridor X 21.2 -> 69.5 and reverse (+ sprint);
       - east link ramp X 70.00 <-> 72.50 at Y -10.50 (Z 0.420 <-> 0.020) both ways;
       - both dogleg stairwells (west c=32.600, east c=66.600): 4 floor intervals
         x 2 flights x 12 treads = 96 steps up to 5F (Z ~ 15.82) and 96 steps back
         down to 1F (Z ~ 0.42), checking every landing height, tread plateau,
         step-down snap count, grounded-at-all-times and no skipping/falling —
         first-person walk, Shift sprint and third-person full round trips.
  3. Negative blocking walks (closed classroom wood door, wall under classroom
     window, south brick column, east toilet wall, west office wood door, west
     stairwell half-landing north 3-pane window, 2F east passage removable
     1.15 m railing anti-fall).
  4. classroom 1F door recognition + E-key enter/exit cycles returning to Z~0.42,
     and 2F corridor directly above (25.5, -10.5, 4.27) must NOT trigger 1F room.
  4b. P0-2 step-down-snap negative regressions: non-stair deer-pavilion plinth
     drop (0.16 m), Space jump on the flat 1F corridor, and a > 0.24 m free-fall
     off the rostrum bleacher tier (0.34 m) — all must keep stepDownSnapCount
     delta === 0 (never snap off stair/steps surfaces).
  5. Four high-quality GPU comparison screenshots written ONLY to
     screenshots/r2_w1a/; same-camera pre-change (444f6b7) screenshots are read
     from screenshots/r2_w1a/before/ and paired in report.json["beforeAfterEvidence"].
  6. Zero console/page/debug/HTTP errors, zero activeTextureCount leak after
     interior cycles; full report at screenshots/r2_w1a/report.json.

Run (after `npm run build` has produced dist/):
    python -u tests/verify_r2_w1a.py
Capture only the four §4.5 before-change cameras (run against a deliberately
built pre-W1-A 444f6b7 exterior dist/ build; writes screenshots/r2_w1a/before/):
    python -u tests/verify_r2_w1a.py --capture-before-only
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import json
import math
import platform
import re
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
BEFORE_DIR = SHOT_DIR / "before"
REPORT_PATH = SHOT_DIR / "report.json"
BASELINE_PATH = ROOT / ".cache" / "campus" / "r2_baseline_sha256.json"
VIEWPORT = {"width": 1280, "height": 720}

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
EXTERIOR_SRC = ROOT / "assets" / "models" / "campus_exterior.glb"
EXTERIOR_DIST = DIST / "models" / "campus_exterior.glb"

# Contract §4.1 hard limits (bytes / expanded triangles / images).
EXTERIOR_SRC_BYTES_LIMIT = 26214400       # 25 MiB complete source cap
EXTERIOR_SRC_RAW_BYTES_LIMIT = 24117248   # 23 MiB lightmap-excluded source cap
EXTERIOR_DIST_BYTES_LIMIT = 12582912      # 12 MiB dist Draco-16 cap
EXTERIOR_TRIS_LIMIT = 1050000
EXTERIOR_EIGHT_PACK_TRIS_LIMIT = 1200000
EXTERIOR_IMAGES_LIMIT = 162
INTERIORS_TRIS_LIMIT = 150000

# Contract §4.1 baseline (444f6b7, pre-W1-A) used by the 4-wing replication estimate.
BASELINE_444F6B7 = {
    "commit": "444f6b7",
    "bytes": 25606160,
    "rawBytes": 24114388,       # 25,606,160 - 1,491,772 credited lightmap payload
    "lightmapBytes": 1491772,
    "trianglesExpanded": 968810,
    "nonLmImages": 156,
}

# Contract §4.5 four exterior comparison cameras (identical for before/after).
R2_SHOTS: list[dict[str, Any]] = [
    {"name": "r2_w1a_west_entry.png", "pos": [16, -10.5, 1.75], "target": [35, -10.5, 2.05],
     "ref": "P013876 西入口"},
    {"name": "r2_w1a_south_steps.png", "pos": [32.6, -18, 1.55], "target": [32.6, -13.7, 0.95],
     "ref": "P013888 南梯"},
    {"name": "r2_w1a_west_stairwell.png", "pos": [32.6, -10.6, 2.02], "target": [32.6, -1.3, 3.24],
     "ref": "P010592 西梯"},
    {"name": "r2_w1a_east_entry.png", "pos": [61, -10.5, 2.02], "target": [68, -8.3, 1.95],
     "ref": "P016630 东口"},
]
CLEAN_UI_JS = """() => {
  if (document.getElementById('r2-w1a-clean-ui')) return;
  const style = document.createElement('style');
  style.id = 'r2-w1a-clean-ui';
  style.textContent = '#hud-root, #v3-ui-root, .campus-transition-veil, .campus-transition-pill { display: none !important; }';
  document.head.appendChild(style);
}"""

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
      if (r.autopilot && r.wpIndex < r.path.length) {
        const prev = r.lastState;
        const pointToSegDist = (px, py, ax, ay, bx, by) => {
          const vx = bx - ax, vy = by - ay;
          const l2 = vx * vx + vy * vy;
          if (l2 < 1e-9) return Math.hypot(px - ax, py - ay);
          const t = Math.max(0, Math.min(1, ((px - ax) * vx + (py - ay) * vy) / l2));
          return Math.hypot(px - (ax + t * vx), py - (ay + t * vy));
        };
        while (r.wpIndex < r.path.length) {
          const wp = r.path[r.wpIndex];
          const tol = typeof wp.tol === 'number' ? wp.tol : r.tolDefault;
          const distNow = Math.hypot(wp.x - rd.x, wp.y - rd.y);
          const distSeg = prev ? pointToSegDist(wp.x, wp.y, prev.x, prev.y, rd.x, rd.y) : distNow;
          if (distNow <= tol || distSeg <= tol) {
            r.waypointEvents.push({
              wpIndex: r.wpIndex, label: wp.label || null, x: rd.x, y: rd.y, z: rd.z,
              expectZ: typeof wp.expectZ === 'number' ? wp.expectZ : null,
              grounded: rd.grounded, snap: rd.snap, probeMesh: rd.probeMesh,
              frame: r.frame, t: Math.round(performance.now()),
            });
            r.wpIndex++;
            r.bestRemain = Infinity;
            r.lastProgressAt = performance.now();
          } else {
            break;
          }
        }
        if (r.wpIndex >= r.path.length) {
          r.done = true; r.active = false; r.reason = r.reason || 'completed';
        } else {
          const wp = r.path[r.wpIndex];
          const dx = wp.x - rd.x;
          const dy = wp.y - rd.y;
          const dist = Math.hypot(dx, dy);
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
          persp: rd.perspective,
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


def glb_doc(path: Path) -> tuple[dict[str, Any], int, int]:
    """Parse a GLB into (JSON chunk doc, glbVersion, byte length)."""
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
    return doc, version, len(data)


def lightmap_payload_bytes(doc: dict[str, Any]) -> tuple[int, int]:
    """Mirror blender/scripts/verify_exports.py:lightmap_payload(doc).

    Credits only embedded AO images referenced by UV2 (TEXCOORD_1) whose names are
    campus_ground_ao + sample_arch_ao, plus their UV2 accessor payload; capped at
    1536 KiB; returns (0, 0) for greybox exports without both lightmaps.
    """
    images = doc.get("images", [])
    linked: set[int] = set()
    uv: set[int] = set()
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "material" not in prim:
                continue
            mat_idx = prim["material"]
            mats = doc.get("materials", [])
            if not isinstance(mat_idx, int) or mat_idx < 0 or mat_idx >= len(mats):
                continue
            ao = mats[mat_idx].get("occlusionTexture", {}) or {}
            if ao.get("texCoord") != 1 or "TEXCOORD_1" not in prim.get("attributes", {}):
                continue
            tex_idx = ao.get("index")
            textures = doc.get("textures", [])
            if not isinstance(tex_idx, int) or tex_idx < 0 or tex_idx >= len(textures):
                continue
            tex = textures[tex_idx]
            source = (tex.get("extensions") or {}).get("EXT_texture_webp", {}).get("source")
            if source is None or source >= len(images) or images[source].get("name") not in {
                "campus_ground_ao", "sample_arch_ao"
            }:
                continue
            linked.add(source)
            uv.add(prim["attributes"]["TEXCOORD_1"])
    if {images[i].get("name") for i in linked} != {"campus_ground_ao", "sample_arch_ao"}:
        return 0, 0
    size = 0
    for i in linked:
        bv = images[i].get("bufferView")
        bvs = doc.get("bufferViews", [])
        if isinstance(bv, int) and 0 <= bv < len(bvs):
            size += bvs[bv].get("byteLength", 0)
    accessors = doc.get("accessors", [])
    for i in uv:
        if isinstance(i, int) and 0 <= i < len(accessors):
            acc = accessors[i]
            size += acc.get("count", 0) * (4 if acc.get("componentType") == 5123 else 8)
    return min(size, 1536 * 1024), 2


def glb_stats(path: Path) -> dict[str, Any]:
    """Parse a GLB JSON chunk and report bytes / raw bytes / triangles / images."""
    doc, version, total_bytes = glb_doc(path)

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

    lm_bytes, lm_images = lightmap_payload_bytes(doc)
    image_count = len(doc.get("images", []))
    return {
        "bytes": total_bytes,
        "sha256": sha256_file(path),
        "glbVersion": version,
        "meshes": len(meshes),
        "nodes": len(nodes),
        "materials": len(doc.get("materials", [])),
        "images": image_count,
        "textures": len(doc.get("textures", [])),
        "trianglesExpanded": tris,
        "gpuInstancedNodes": gpu_instanced_nodes,
        "extensionsUsed": doc.get("extensionsUsed", []),
        "lightmapBytes": lm_bytes,
        "lightmapImages": lm_images,
        "rawBytes": total_bytes - lm_bytes,
        "nonLmImages": image_count - lm_images,
    }


def four_wing_projection(
    src_path: Path,
    src_stats: dict[str, Any],
    interiors_tris_total: int,
) -> dict[str, Any]:
    """Project W1-B switching the remaining 3 teaching wings (B5/B3/B2) to R2.

    Measures the current exterior GLB JSON directly:
      * R2-only shared masters (STAIR_R2_/WIN_R2_/DOOR_R2_/RAIL_R2_/SOFFIT_R2_):
        unique geometry bytes are paid ONCE (already in the current W1-A file) and
        reused as extra instances per additional wing (only the instancing accessor
        payload + node JSON grows per wing);
      * legacy stair/door/curtain/vestibule masters referenced ONLY by the three
        legacy wings (B5/B3/B2): their unique geometry disappears when the last
        legacy wing switches;
      * expanded triangles count every instance, so shared-master reuse saves file
        bytes but NOT expanded triangles (the legacy per-instance tris already drop
        out inside the measured B4 delta).
    Only the 4-wing replication is projected; W1-B's §1.2-1.4 additions (bridge,
    annex, NW complex, 1#/6#/8#) are NOT included and must fit in the headroom.
    """
    doc, _version, _total = glb_doc(src_path)
    accessors = doc.get("accessors", [])
    meshes = doc.get("meshes", [])
    buffer_views = doc.get("bufferViews", [])
    nodes = doc.get("nodes", [])

    def _mesh_tris(mi: int) -> int:
        t = 0
        for prim in meshes[mi].get("primitives", []):
            if int(prim.get("mode", 4)) != 4:
                continue
            if "indices" in prim:
                idx = prim.get("indices")
                cnt = accessors[idx].get("count", 0) if isinstance(idx, int) and idx < len(accessors) else 0
            else:
                pos = (prim.get("attributes") or {}).get("POSITION")
                cnt = accessors[pos].get("count", 0) if isinstance(pos, int) and pos < len(accessors) else 0
            t += int(cnt) // 3
        return t

    def _mesh_geom_bytes(mi: int) -> int:
        acc_ids: set[int] = set()
        for prim in meshes[mi].get("primitives", []):
            idx = prim.get("indices")
            if isinstance(idx, int):
                acc_ids.add(idx)
            for v in (prim.get("attributes") or {}).values():
                if isinstance(v, int):
                    acc_ids.add(v)
        bv_ids: set[int] = set()
        for ai in acc_ids:
            if 0 <= ai < len(accessors):
                bv = accessors[ai].get("bufferView")
                if isinstance(bv, int):
                    bv_ids.add(bv)
        return sum(buffer_views[b].get("byteLength", 0) for b in bv_ids if 0 <= b < len(buffer_views))

    mesh_node_names: dict[int, list[str]] = {}
    mesh_instances: dict[int, int] = {}
    for node in nodes:
        mi = node.get("mesh")
        if not isinstance(mi, int) or mi < 0 or mi >= len(meshes):
            continue
        mesh_node_names.setdefault(mi, []).append(str(node.get("name", "")))
        inst = 1
        gpu = ((node.get("extensions") or {}).get("EXT_mesh_gpu_instancing"))
        if isinstance(gpu, dict):
            attrs = gpu.get("attributes") or {}
            for attr in ("TRANSLATION", "ROTATION", "SCALE"):
                ai = attrs.get(attr)
                if isinstance(ai, int) and 0 <= ai < len(accessors):
                    cnt = accessors[ai].get("count")
                    if isinstance(cnt, int) and cnt > 0:
                        inst = max(inst, cnt)
                        break
        mesh_instances[mi] = mesh_instances.get(mi, 0) + inst

    r2_tokens = ("STAIR_R2_", "WIN_R2_", "DOOR_R2_", "RAIL_R2_", "SOFFIT_R2_")
    all_blds = (
        "B1_NORTH_LONG", "B2_TEACHING", "B3_TEACHING", "B4_TEACHING",
        "B5_TEACHING", "B6_SOUTH_MAIN", "NW_COMPLEX", "E_HALL",
    )
    legacy_wings = ("B5_TEACHING", "B3_TEACHING", "B2_TEACHING")
    other_blds = tuple(b for b in all_blds if b not in legacy_wings)
    legacy_token_re = re.compile(r"(STAIR_|CURTAIN|VESTIBULE|ENTRANCE|GLASS_DOOR|DOOR_)")

    r2_geom_bytes = 0
    r2_master_count = 0
    r2_instances = 0
    r2_instance_payload_bytes = 0
    for mi, names in mesh_node_names.items():
        if any(any(tok in nm for tok in r2_tokens) for nm in names):
            r2_master_count += 1
            r2_geom_bytes += _mesh_geom_bytes(mi)
            r2_instances += mesh_instances.get(mi, 0)
    for node in nodes:
        nm = str(node.get("name", ""))
        if not any(tok in nm for tok in r2_tokens):
            continue
        gpu = ((node.get("extensions") or {}).get("EXT_mesh_gpu_instancing"))
        if not isinstance(gpu, dict):
            continue
        for ai in (gpu.get("attributes") or {}).values():
            if isinstance(ai, int) and 0 <= ai < len(accessors):
                bv = accessors[ai].get("bufferView")
                if isinstance(bv, int) and 0 <= bv < len(buffer_views):
                    r2_instance_payload_bytes += buffer_views[bv].get("byteLength", 0)

    legacy_only_geom_bytes = 0
    legacy_only_mesh_tris = 0
    legacy_only_masters: list[str] = []
    for mi, names in mesh_node_names.items():
        if not names:
            continue
        only_legacy = all(
            any(w in nm for w in legacy_wings) and not any(o in nm for o in other_blds)
            for nm in names
        )
        if not only_legacy:
            continue
        if not any(legacy_token_re.search(nm) for nm in names):
            continue
        gb = _mesh_geom_bytes(mi)
        if gb <= 0:
            continue
        legacy_only_geom_bytes += gb
        legacy_only_mesh_tris += _mesh_tris(mi) * mesh_instances.get(mi, 0)
        legacy_only_masters.append(names[0])

    cur_bytes = int(src_stats["bytes"])
    cur_raw = int(src_stats["rawBytes"])
    cur_tris = int(src_stats["trianglesExpanded"])
    cur_nonlm = int(src_stats["nonLmImages"])
    base = BASELINE_444F6B7
    delta_bytes = cur_raw - base["rawBytes"]
    delta_tris = cur_tris - base["trianglesExpanded"]
    delta_nonlm = cur_nonlm - base["nonLmImages"]

    linear_raw = cur_raw + 3 * delta_bytes
    linear_tris = cur_tris + 3 * delta_tris
    linear_nonlm = cur_nonlm + 3 * delta_nonlm
    # Realistic: R2 masters reused (pay only extra instance payload), legacy-only masters retired.
    realistic_raw = cur_raw + 3 * (delta_bytes - r2_geom_bytes + r2_instance_payload_bytes) - legacy_only_geom_bytes
    realistic_tris = linear_tris
    realistic_nonlm = linear_nonlm

    def _caps(raw_bytes: int, tris: int, nonlm: int) -> dict[str, Any]:
        eight = tris + int(interiors_tris_total)
        return {
            "projectedRawBytes": raw_bytes,
            "headroomRawBytes": EXTERIOR_SRC_RAW_BYTES_LIMIT - raw_bytes,
            "rawBytesWithin23MiB": raw_bytes <= EXTERIOR_SRC_RAW_BYTES_LIMIT,
            "projectedTriangles": tris,
            "headroomTriangles": EXTERIOR_TRIS_LIMIT - tris,
            "trianglesWithinExteriorCap": tris <= EXTERIOR_TRIS_LIMIT,
            "projectedEightPackTriangles": eight,
            "headroomEightPackTriangles": EXTERIOR_EIGHT_PACK_TRIS_LIMIT - eight,
            "eightPackWithin1200kCap": eight <= EXTERIOR_EIGHT_PACK_TRIS_LIMIT,
            "projectedNonLmImages": nonlm,
            "headroomNonLmImages": EXTERIOR_IMAGES_LIMIT - nonlm,
            "nonLmImagesWithin162Cap": nonlm <= EXTERIOR_IMAGES_LIMIT,
        }

    linear = _caps(linear_raw, linear_tris, linear_nonlm)
    realistic = _caps(realistic_raw, realistic_tris, realistic_nonlm)
    linear["withinAllCaps"] = bool(
        linear["rawBytesWithin23MiB"] and linear["trianglesWithinExteriorCap"]
        and linear["eightPackWithin1200kCap"] and linear["nonLmImagesWithin162Cap"]
    )
    realistic["withinAllCaps"] = bool(
        realistic["rawBytesWithin23MiB"] and realistic["trianglesWithinExteriorCap"]
        and realistic["eightPackWithin1200kCap"] and realistic["nonLmImagesWithin162Cap"]
    )
    return {
        "baseline": dict(base),
        "current": {
            "bytes": cur_bytes, "rawBytes": cur_raw, "trianglesExpanded": cur_tris,
            "nonLmImages": cur_nonlm, "lightmapBytes": src_stats.get("lightmapBytes", 0),
        },
        "perWingDelta_B4_legacy_to_R2": {
            "deltaBytes": delta_bytes,
            "deltaTris": delta_tris,
            "deltaNonLmImages": delta_nonlm,
        },
        "caps": {
            "rawBytes23MiB": EXTERIOR_SRC_RAW_BYTES_LIMIT,
            "exteriorTriangles": EXTERIOR_TRIS_LIMIT,
            "eightPackTriangles": EXTERIOR_EIGHT_PACK_TRIS_LIMIT,
            "nonLmImages": EXTERIOR_IMAGES_LIMIT,
            "interiorsTrianglesIncluded": int(interiors_tris_total),
        },
        "sharedR2MasterGeometry": {
            "masters": r2_master_count,
            "instancesInB4": r2_instances,
            "uniqueGeometryBytesPaidOnce": r2_geom_bytes,
            "instancePayloadBytesPerWingApprox": r2_instance_payload_bytes,
        },
        "legacyOnlyWingMasters": {
            "masters": len(legacy_only_masters),
            "uniqueGeometryBytesRetired": legacy_only_geom_bytes,
            "expandedTrianglesRetired": legacy_only_mesh_tris,
            "names": sorted(legacy_only_masters),
        },
        "linear_1x_plus_3x": linear,
        "sharedMasterRealistic": realistic,
        "notes": (
            "Wings-only projection (B5/B3/B2 replicate the measured B4 delta). "
            "linear repeats the full B4 raw-byte/triangle delta 3x; sharedMaster pays the "
            "R2 master geometry once, adds only per-wing instance payload, and retires the "
            "legacy-only masters. Triangles are counted expanded per instance, so both tris "
            "projections are equal. W1-B §1.2-1.4 additions (bridge, annex, NW complex, "
            "1#/6#/8#) are NOT included and must fit the remaining realistic headroom."
        ),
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
        "regressions": {},
        "screenshots": [],
        "beforeScreenshots": [],
        "beforeAfterEvidence": {},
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
            path = ROOT / "assets" / "models" / "interiors" / f"{iid}.glb"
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
                "lightmapBytes": src.get("lightmapBytes"), "rawBytes": src.get("rawBytes"),
                "deltaVsBaseline": ext_entry.get("sourceDeltaBytesVsBaseline"),
            })
            # Contract §4.1 + HANDOFF P1-3: independent lightmap-excluded <= 23 MiB assertion.
            raw_bytes = int(src.get("rawBytes", src["bytes"]))
            lm_bytes = int(src.get("lightmapBytes", 0))
            raw_detail = {
                "bytes": src["bytes"],
                "lightmapBytes": lm_bytes,
                "rawBytes": raw_bytes,
                "limit": EXTERIOR_SRC_RAW_BYTES_LIMIT,
                "headroomBytes": EXTERIOR_SRC_RAW_BYTES_LIMIT - raw_bytes,
                "baselineRawBytes": BASELINE_444F6B7["rawBytes"],
            }
            ext_entry["sourceRawBytesHeadroom"] = EXTERIOR_SRC_RAW_BYTES_LIMIT - raw_bytes
            check("asset:exterior_source_raw_bytes_23mib",
                  raw_bytes <= EXTERIOR_SRC_RAW_BYTES_LIMIT, raw_detail)
            check("asset:exterior_source_tris_budget", src["trianglesExpanded"] <= EXTERIOR_TRIS_LIMIT, {
                "triangles": src["trianglesExpanded"], "limit": EXTERIOR_TRIS_LIMIT,
            })
            check("asset:exterior_source_images_budget", src["images"] <= EXTERIOR_IMAGES_LIMIT, {
                "images": src["images"], "limit": EXTERIOR_IMAGES_LIMIT,
                "lightmapImages": src.get("lightmapImages"), "nonLmImages": src.get("nonLmImages"),
            })
            check("asset:exterior_source_non_lightmap_images_budget",
                  int(src.get("nonLmImages", src["images"])) <= EXTERIOR_IMAGES_LIMIT, {
                      "nonLmImages": src.get("nonLmImages"), "images": src["images"],
                      "lightmapImages": src.get("lightmapImages"), "limit": EXTERIOR_IMAGES_LIMIT,
                  })
            # Four-wing (B5/B3/B2 remaining) W1-B replication estimate vs hard caps.
            try:
                proj = four_wing_projection(EXTERIOR_SRC, src, interiors_tris_total)
                ext_entry["fourWingReplicationEstimate"] = proj
                check("asset:four_wing_linear_projection_within_caps",
                      bool(proj["linear_1x_plus_3x"]["withinAllCaps"]),
                      proj["linear_1x_plus_3x"])
                check("asset:four_wing_shared_master_projection_within_caps",
                      bool(proj["sharedMasterRealistic"]["withinAllCaps"]),
                      proj["sharedMasterRealistic"])
            except Exception as exc:  # pragma: no cover - report parse failures explicitly
                ext_entry["fourWingReplicationEstimate"] = {"error": str(exc)}
                check("asset:four_wing_projection_computed", False, {"error": str(exc)})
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
        assets_report["exterior"] = ext_entry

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
        perspective: str = "first",
        timeout_s: float = 60.0,
        poll_ms: int = 50,
    ) -> dict[str, Any]:
        if perspective != "first":
            page.evaluate("(p) => window.__campusDebug.setPerspective(p)", perspective)
            wait_frames(page, 4)
        page.evaluate(
            "(o) => window.__r2w.start(o)",
            {"path": path or [], "headingDeg": heading_deg, "autopilot": autopilot, "tol": 0.22},
        )
        if sprint:
            page.keyboard.down("ShiftLeft")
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
                    page.keyboard.up("ShiftLeft")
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
                      and an["outsideMaxAbsZ"] is not None and an["outsideMaxAbsZ"] <= 0.08, an)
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
                  and an["outsideMaxAbsZ"] is not None and an["outsideMaxAbsZ"] <= 0.08, an)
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
                check(tag + ":start_grounded", bool(st["grounded"]) and abs(st["playerBlender"][2]) <= 0.085, st)
                walk = run_walk(page, [{"x": x_lane, "y": -10.5, "tol": 0.18, "label": "corridor_1f"}], timeout_s=30.0)
                rec = record_walk(tag, walk, {"laneX": x_lane, "direction": "north"})
                an = analyze_south_steps(walk["samples"], x_lane, "up")
                rec["analysis"] = an
                walk_common_checks(tag, rec, require_probe=False)
                summ = rec["summary"]
                check(tag + ":reached_corridor", (not rec["timedOut"]) and summ["end"][1] >= -10.75
                      and abs(summ["end"][2] - 0.42) <= 0.03 and abs(summ["end"][0] - x_lane) <= 0.16,
                      {"end": summ["end"]})
                check(tag + ":start_height_0", an["belowCutSamples"] >= 1 and an["belowCutMaxAbsZ"] <= 0.085, an)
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
                  and abs(summ["end"][2]) <= 0.085 and abs(summ["end"][0] - 32.6) <= 0.16, {"end": summ["end"]})
            check(tag + ":ends_ground_0", an["belowCutSamples"] >= 1 and an["belowCutMaxAbsZ"] <= 0.085, an)
            check(tag + ":probe_present_in_structure", an["structureSamples"] >= 5
                  and an["probeMissingInStructure"] == 0, an)
            check(tag + ":three_treads_042_028_014_0",
                  an["levelsHit"].get(0.14) and an["levelsHit"].get(0.28) and an["levelsHit"].get(0.42)
                  and an["levelsHit"].get("0.000") and an["stepZoneSamples"] >= 4, an)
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
            # 2c-2. East link ramp: X 70.00 <-> 72.50, Z 0.420 <-> 0.020
            # =============================================================
            print("\n--- 2c-2. East link ramp bidirectional (X 70.00 <-> 72.50, Y -10.50) ---")
            EAST_RAMP_X0 = 70.0
            EAST_RAMP_X1 = 72.5
            EAST_RAMP_Z0 = 0.420
            EAST_RAMP_Z1 = 0.020
            EAST_RAMP_SLOPE = (EAST_RAMP_Z0 - EAST_RAMP_Z1) / (EAST_RAMP_X1 - EAST_RAMP_X0)  # 0.16 m/m
            # GENERATOR TRUTH: buildings_r2.py GROUND_B4_TEACHING_RAMP_E ends at Z=0.020 at X=72.50,
            # while the existing ROAD_EAST_AVENUE paving (GROUND_CAMPUS) top sits at Z=0.050 over
            # X 70..80 until W1-B re-lays the seam to 0.020 (+-Draco-16 quantization ~1 mm).
            EAST_RAMP_LOW_TOL = 0.036

            def analyze_east_ramp(samples: list[dict[str, Any]], direction: str) -> dict[str, Any]:
                ramp = lane_samples(
                    samples, lambda x, y, z: EAST_RAMP_X0 + 0.05 <= x <= EAST_RAMP_X1 - 0.02)
                ramp_only = lane_samples(
                    samples, lambda x, y, z: EAST_RAMP_X0 + 0.05 <= x <= EAST_RAMP_X1 - 0.25)
                ramp_probe_missing = [s for s in ramp if not s.get("probeMesh")]
                design_dev = [
                    abs(float(s["z"]) - (EAST_RAMP_Z0 - EAST_RAMP_SLOPE * (float(s["x"]) - EAST_RAMP_X0)))
                    for s in ramp_only
                ]
                zs = [float(s["z"]) for s in ramp]
                breaks = 0
                max_step = 0.0
                for a, b in zip(zs, zs[1:]):
                    d = (b - a) if direction == "east" else (a - b)
                    max_step = max(max_step, abs(b - a))
                    if d > 0.006:
                        breaks += 1
                high = lane_samples(samples, lambda x, y, z: x <= EAST_RAMP_X0 + 0.15)
                low = lane_samples(samples, lambda x, y, z: x >= EAST_RAMP_X1 - 0.15)
                high_z = [float(s["z"]) for s in high]
                low_z = [float(s["z"]) for s in low]
                lane_dev = [abs(float(s["y"]) + 10.5) for s in samples]
                return {
                    "rampSamples": len(ramp),
                    "rampProbeMissing": len(ramp_probe_missing),
                    "rampProbeMissingExamples": ramp_probe_missing[:4],
                    "rampZMin": round(min(zs), 4) if zs else None,
                    "rampZMax": round(max(zs), 4) if zs else None,
                    "rampMonotonicBreaks": breaks,
                    "rampMaxStep": round(max_step, 4),
                    "rampDesignSamples": len(ramp_only),
                    "rampDesignMaxDeviation": round(max(design_dev), 4) if design_dev else None,
                    "highEndZMin": round(min(high_z), 4) if high_z else None,
                    "highEndZMax": round(max(high_z), 4) if high_z else None,
                    "lowEndZMin": round(min(low_z), 4) if low_z else None,
                    "lowEndZMax": round(max(low_z), 4) if low_z else None,
                    "maxLaneDeviation": round(max(lane_dev), 4) if lane_dev else None,
                }

            for tag, start_pos, yaw, target_x, direction in (
                ("east_ramp_east", [68.8, -10.5, 0.42], 90.0, 73.8, "east"),
                ("east_ramp_west", [73.8, -10.5, 0.02], 270.0, 68.8, "west"),
            ):
                st = teleport(page, start_pos, yaw)
                start_ok = bool(st["grounded"]) and (
                    abs(st["playerBlender"][2] - 0.42) <= 0.03 if direction == "east"
                    else st["playerBlender"][2] <= 0.09
                )
                check(tag + ":start_grounded", start_ok, st)
                walk = run_walk(
                    page, [{"x": target_x, "y": -10.5, "tol": 0.18, "label": direction + "_end"}],
                    timeout_s=30.0)
                rec = record_walk(tag, walk, {"direction": direction, "laneY": -10.5})
                an = analyze_east_ramp(walk["samples"], direction)
                rec["analysis"] = an
                walk_common_checks(tag, rec, require_probe=False)
                summ = rec["summary"]
                reached = (summ["end"][0] >= 73.6) if direction == "east" else (summ["end"][0] <= 69.0)
                check(tag + ":reached_endpoint", (not rec["timedOut"]) and reached
                      and abs(summ["end"][1] + 10.5) <= 0.18, {"end": summ["end"],
                                                             "wallSeconds": rec["wallSeconds"]})
                check(tag + ":ramp_probe_present_all",
                      an["rampSamples"] >= 8 and an["rampProbeMissing"] == 0, an)
                check(tag + ":ramp_follows_design_slope",
                      an["rampDesignSamples"] >= 5 and an["rampDesignMaxDeviation"] is not None
                      and an["rampDesignMaxDeviation"] <= 0.03, an)
                check(tag + ":high_end_042", an["highEndZMin"] is not None
                      and an["highEndZMin"] >= 0.39 and an["highEndZMax"] <= 0.45, an)
                check(tag + ":low_end_0020_within_tol", an["lowEndZMin"] is not None
                      and an["lowEndZMin"] >= EAST_RAMP_Z1 - 0.03
                      and an["lowEndZMax"] <= EAST_RAMP_Z1 + EAST_RAMP_LOW_TOL, {
                          "lowEndZ": [an["lowEndZMin"], an["lowEndZMax"]],
                          "designZ": EAST_RAMP_Z1, "tolerance": EAST_RAMP_LOW_TOL,
                          "note": "east corridor paving GROUND_CAMPUS top 0.050 until W1-B seam",
                      })
                check(tag + ":smooth_monotonic",
                      an["rampMonotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.12, an)
                check(tag + ":no_fall_below_ground", summ["min"][2] >= -0.01,
                      {"minZ": summ["min"][2]})
                check(tag + ":lane_held", an["maxLaneDeviation"] is not None
                      and an["maxLaneDeviation"] <= 0.18, an)

            # =============================================================
            # 2d. Both stairwells: 4 floor intervals x 2 flights x 12 treads up & down
            # =============================================================
            print("\n--- 2d. Dogleg stairwells: full 5-floor round trips ---")

            def analyze_stairs(samples: list[dict[str, Any]], walk: dict[str, Any],
                               path: list[dict[str, Any]], direction: str,
                               min_treads: int = 10) -> dict[str, Any]:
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
                    eff_min_treads = min_treads if len(seg) >= 22 else max(6, min(min_treads, len(seg) - 5))
                    run_ok = (len(seg) >= 8 and n_hit >= eff_min_treads and len(unexpected) == 0
                              and seg_grounded and seg_probe and travel_ok and span >= 10.5 * RISE)
                    if not run_ok:
                        all_flights_ok = False
                    flight_runs.append({
                        "wpIndex": idx, "label": wp.get("label"), "flight": kind, "floor": f,
                        "dir": wp.get("dir"), "samples": len(seg),
                        "levelsHit": n_hit, "levelsExpected": 12, "minTreadsRequired": min_treads,
                        "missingLevels": [k + 1 for k, h in enumerate(hits) if not h],
                        "spanM": round(span, 4), "zFirst": z_first, "zLast": z_last,
                        "verticalTravelM": round(vertical_travel, 4),
                        "expectVerticalTravelM": HALF_RISE,
                        "endsAtLandings": ends_at_landings,
                        "travelOk": travel_ok,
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
            # 2d-2. Stairwells: Shift sprint + third-person full round trips
            # =============================================================
            print("\n--- 2d-2. Stairwells: sprint (ShiftLeft) & third-person 1F->5F->1F ---")

            def stair_checks(prefix: str, rec: dict[str, Any], an: dict[str, Any],
                             direction: str, xl: float) -> None:
                summ = an["summary"]
                check(prefix + ":completed_without_stall",
                      (not rec["timedOut"]) and (not rec["stuck"]) and an["allWaypointsReached"],
                      {"reason": rec["reason"], "reached": rec["waypointsReached"],
                       "of": rec["waypointCount"], "wallSeconds": rec["wallSeconds"]})
                check(prefix + ":all_landing_heights_exact", an["waypointsOk"], [
                    {"label": c["label"], "expectZ": c["expectZ"], "z": c["z"], "zDelta": c["zDelta"],
                     "reached": c["reached"], "grounded": c["grounded"], "ok": c["ok"]}
                    for c in an["waypointChecks"] if not c["ok"]
                ])
                check(prefix + ":grounded_all_frames", summ.get("ungroundedCount", 1) == 0, {
                    "ungroundedCount": summ.get("ungroundedCount"),
                    "frames": summ.get("ungroundedFrames"),
                })
                check(prefix + ":probe_present_all", summ.get("probeMissingCount", 1) == 0, {
                    "probeMissingCount": summ.get("probeMissingCount"),
                    "examples": summ.get("probeMissingExamples"),
                })
                check(prefix + ":feet_match_probe", summ.get("probeMismatchCount", 1) == 0, {
                    "probeMismatchCount": summ.get("probeMismatchCount"),
                    "examples": summ.get("probeMismatchExamples"),
                })
                check(prefix + ":no_stall", summ.get("maxStallRun", 99) <= 6
                      and summ.get("stallFrames", 99) <= max(6, int(0.03 * summ.get("count", 0))), {
                          "stallFrames": summ.get("stallFrames"), "maxStallRun": summ.get("maxStallRun"),
                          "examples": summ.get("stallExamples"),
                      })
                check(prefix + ":each_flight_exactly_1925mm_travel",
                      len(an["flightRuns"]) == 8 and all(
                          abs(r["verticalTravelM"] - HALF_RISE) <= 0.045 and r["endsAtLandings"]
                          for r in an["flightRuns"]),
                      [{"label": r["label"], "verticalTravelM": r["verticalTravelM"],
                        "expect": r["expectVerticalTravelM"], "endsAtLandings": r["endsAtLandings"]}
                       for r in an["flightRuns"] if not r.get("travelOk")])
                check(prefix + ":all_8_flights_12_treads_each", an["flightsOk"], [
                    {"label": r["label"], "samples": r["samples"], "levelsHit": r["levelsHit"],
                     "missing": r["missingLevels"], "spanM": r["spanM"], "unexpected": r["unexpectedHeights"],
                     "groundedAll": r["groundedAll"], "probeAll": r["probeAll"]}
                    for r in an["flightRuns"] if not r["ok"]
                ])
                if direction == "up":
                    check(prefix + ":reached_5f_1582",
                          abs(summ["end"][2] - FLOORS[4]) <= 0.03 and abs(summ["end"][0] - xl) <= 0.28
                          and abs(summ["end"][1] + 7.60) <= 0.28, {"end": summ["end"]})
                    check(prefix + ":no_down_snap_while_ascending",
                          summ.get("snapCount", 0) <= 6, {"snapCount": summ.get("snapCount")})
                    check(prefix + ":never_below_or_above_bounds",
                          summ["min"][2] >= FLOORS[0] - 0.03 and summ["max"][2] <= FLOORS[4] + 0.25, {
                              "minZ": summ["min"][2], "maxZ": summ["max"][2],
                          })
                else:
                    check(prefix + ":snap_count_matches_96_steps", summ.get("snapCount", 0) >= 90, {
                        "snapDelta": summ.get("snapCount"), "expectedSteps": 96,
                    })
                    check(prefix + ":returned_to_1f_042",
                          abs(summ["end"][2] - FLOORS[0]) <= 0.03
                          and abs(summ["end"][1] + 10.5) <= 0.28
                          and abs(summ["end"][0] - xl) <= 0.28, {"end": summ["end"]})
                    check(prefix + ":never_below_1f_floor", summ["min"][2] >= FLOORS[0] - 0.03, {
                        "minZ": summ["min"][2],
                    })

            for well, xl, xr in (("west", 31.55, 33.65), ("east", 65.75, 67.45)):
                for variant, sprint, perspective in (
                    ("sprint", True, "first"),
                    ("third_person", False, "third"),
                ):
                    pfx = "stairs_%s_%s" % (well, variant)
                    up_tag = pfx + "_up"
                    down_tag = pfx + "_down"
                    st = teleport(page, [xl, -10.5, 0.42], 0.0)
                    start_ok = bool(st["grounded"]) and abs(st["playerBlender"][2] - 0.42) <= 0.03
                    if perspective != "first":
                        page.evaluate("(p) => window.__campusDebug.setPerspective(p)", perspective)
                        wait_frames(page, 4)
                        st = read_state(page)
                        check(pfx + ":perspective_is_third", st.get("perspective") == "third",
                              {"perspective": st.get("perspective")})
                    check(pfx + ":start_grounded_in_corridor", start_ok, st)

                    # At sprint speed (~9 m/s), a 3.6m flight takes ~0.4s (~16 rAF frames), so a
                    # single rAF can span two 0.14m internal substeps (still verified to hit 96/96
                    # treads via stepDownSnapCount on descent and min_treads=10 on slow walks).
                    mt = 8 if sprint else 10
                    up_path = build_stair_up_path(xl, xr)
                    walk_up = run_walk(page, up_path, sprint=sprint, perspective=perspective,
                                       timeout_s=140.0)
                    rec_up = record_walk(up_tag, walk_up, {
                        "well": well, "sprint": sprint, "perspective": perspective,
                    })
                    an_up = analyze_stairs(walk_up["samples"], walk_up, up_path, "up", min_treads=mt)
                    rec_up["analysis"] = an_up
                    stair_checks(up_tag, rec_up, an_up, "up", xl)
                    if perspective != "first":
                        persps = [s.get("persp") for s in (walk_up.get("samples") or [])]
                        check(up_tag + ":perspective_held_all_frames",
                              len(persps) > 0 and all(p == perspective for p in persps),
                              {"perspective": perspective, "distinct": sorted(set(str(p) for p in persps))})

                    down_path = build_stair_down_path(xl, xr)
                    walk_down = run_walk(page, down_path, sprint=sprint, perspective=perspective,
                                         timeout_s=140.0)
                    rec_down = record_walk(down_tag, walk_down, {
                        "well": well, "sprint": sprint, "perspective": perspective,
                    })
                    an_down = analyze_stairs(walk_down["samples"], walk_down, down_path, "down", min_treads=mt)
                    rec_down["analysis"] = an_down
                    stair_checks(down_tag, rec_down, an_down, "down", xl)
                    if perspective != "first":
                        persps = [s.get("persp") for s in (walk_down.get("samples") or [])]
                        check(down_tag + ":perspective_held_all_frames",
                              len(persps) > 0 and all(p == perspective for p in persps),
                              {"perspective": perspective, "distinct": sorted(set(str(p) for p in persps))})
                        page.evaluate("() => window.__campusDebug.setPerspective('first')")
                        wait_frames(page, 4)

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
                {
                    # buildings_r2.py L167-169: office south wall v=4.09..4.39 -> Y=-8.66..-8.36,
                    # wood door [26.70, 27.70]; COLLIDE_PROXY_B4_TEACHING_INFILL seals v=4.14..4.64
                    # (front face Y=S+4.14=-8.61) -> stop at Y ~ -8.61-0.36 = -8.97.
                    "name": "west_office_wood_door",
                    "desc": "西侧办公室木门（X=27.20, v=4.09 -> Y=-8.66，门 [26.70,27.70]）可靠阻挡",
                    "start": [27.20, -10.0, 0.42], "yawDeg": 0.0, "holdS": 2.6,
                    "axis": "y", "mode": "max_le", "limit": -8.35,
                    "approach": ("y", ">=", -9.40),
                    "step": {"from": [27.20, -10.0, 0.42], "to": [27.20, -6.5, 0.42]},
                },
                {
                    # buildings_r2.py L286-294 + L503: west half-landing v=10.10..13.20
                    # (Y=-2.65..+0.45) at Z=F0+1.925=2.345; north wall starts v=13.20 -> Y=+0.45
                    # with 3-pane window [c-1.50,c+1.50] at Z=F0+2.825..4.325; north band infill
                    # proxy seals Y=0.45..0.75 -> stop at Y ~ 0.45-0.36 = 0.09.
                    "name": "west_stair_north_window",
                    "desc": "西梯井半平台北三格窗（X=32.60, Y=+0.45, Z=2.345）可靠阻挡且不坠落",
                    "start": [32.60, -1.60, 2.345], "yawDeg": 0.0, "holdS": 2.6,
                    "axis": "y", "mode": "max_le", "limit": 0.45,
                    "min_z": 2.25,
                    "approach": ("y", ">=", -0.30),
                    "step": {"from": [32.60, -1.60, 2.345], "to": [32.60, 2.0, 2.345]},
                },
                {
                    # buildings_r2.py L526-529 + L598: 2F east passage removable 1.15 m guard is
                    # COLLIDE_PROXY_B4_TEACHING_INFILL X=69.70..69.84, v 1.00..3.50 (Y -11.75..-9.25),
                    # Z F1..F4+1.15 -> stop at X ~ 69.70-0.36 = 69.34, must never fall off 2F (Z=4.27).
                    "name": "east_passage_2f_temp_railing",
                    "desc": "2F 东通口临时 1.15m 玻璃栏（X=69.70..69.84, v1.00..3.50）防坠可靠阻挡",
                    "start": [68.60, -10.50, 4.27], "yawDeg": 90.0, "holdS": 2.5,
                    "axis": "x", "mode": "max_le", "limit": 69.85,
                    "min_z": 4.20,
                    "approach": ("x", ">=", 69.15),
                    "step": {"from": [68.60, -10.50, 4.27], "to": [72.0, -10.50, 4.27]},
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
                z_min = summ.get("min", [None, None, None])[2] if summ.get("min") else None
                neg_entry = {
                    "desc": nc["desc"], "start": nc["start"], "yawDeg": nc["yawDeg"],
                    "holdSeconds": walk.get("wallSeconds"), "samples": summ.get("count"),
                    "final": final_pt, "min": summ.get("min"), "max": summ.get("max"),
                    "minZ": z_min,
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
                if isinstance(nc.get("min_z"), (int, float)):
                    check("negative:%s:never_drops_below_z" % name,
                          z_min is not None and z_min >= float(nc["min_z"]),
                          {"minZ": z_min, "limit": nc["min_z"]})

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
            # 4b. P0-2 regressions: non-stair curb / jump / >0.24m free-fall
            # =============================================================
            print("\n--- 4b. P0-2 regressions: non-stair curb, jump, >0.24m free-fall ---")
            reg_report: dict[str, Any] = {}
            results["regressions"] = reg_report
            STAIR_TOKEN_RE = re.compile(r"(?:STAIR|STAIRS|STEPS)", re.IGNORECASE)

            def probe_meshes_of(samples: list[dict[str, Any]]) -> list[str]:
                return sorted({str(s.get("probeMesh")) for s in samples if s.get("probeMesh")})

            def grounded_feet_match(samples: list[dict[str, Any]]) -> bool:
                return all(
                    s.get("probeZ") is not None and abs(float(s["z"]) - float(s["probeZ"])) <= 0.02
                    for s in samples if s.get("grounded")
                )

            # 4b-1. Non-stair raised plinth edge: GROUND_DEER_PAVILION top Z=0.16
            # (pavilion_rostrum_modules.py:1000 -> solid -0.02..+0.16 at 91.2,-28.0, 4.65x4.65,
            # north side open; columns at X 89.45/92.95, bench at 90.0,-24.7) -> GROUND_CAMPUS
            # lawn Z=0.00 => deltaZ = 0.16 m (0.06 < drop <= 0.24, no stair/steps mesh involved).
            curb_tag = "regress_non_stair_curb_deer_plinth"
            st = teleport(page, [91.4, -26.0, 0.16], 0.0)
            page.wait_for_timeout(150)
            st0 = read_state(page)
            start_probe = page.evaluate(
                "(a) => window.__campusDebug.probeGroundRaw(a[0], a[1], a[2])",
                [91.4, -26.0, 0.16 + 0.65])
            check(curb_tag + ":start_grounded_on_plinth_016",
                  bool(st0["grounded"]) and abs(st0["playerBlender"][2] - 0.16) <= 0.03
                  and isinstance(start_probe, dict) and bool(start_probe.get("hit"))
                  and "GROUND_DEER_PAVILION" in str(start_probe.get("mesh")),
                  {"state": st0, "probe": start_probe})
            walk = run_walk(page, [{"x": 91.4, "y": -24.0, "tol": 0.16, "label": "lawn_north"}],
                            heading_deg=0.0, timeout_s=14.0)
            rec = record_walk(curb_tag, walk, {
                "kind": "non_stair_curb_drop",
                "sourceMesh": "GROUND_DEER_PAVILION", "targetMesh": "GROUND_CAMPUS",
            })
            cs = walk.get("samples") or []
            csumm = trace_summary(cs)
            on_plinth = lane_samples(cs, lambda x, y, z: y <= -25.72)
            off_plinth = lane_samples(cs, lambda x, y, z: y >= -25.50)
            c_air = [s for s in cs if not s.get("grounded")]
            c_probes = probe_meshes_of(cs)
            c_stair = [p for p in c_probes if STAIR_TOKEN_RE.search(p)]
            c_start_z = float(on_plinth[0]["z"]) if on_plinth else None
            c_land_z = float(off_plinth[-1]["z"]) if off_plinth else None
            c_drop = (c_start_z - min(float(s["z"]) for s in off_plinth)) if (
                c_start_z is not None and off_plinth) else None
            c_an = {
                "startZ": c_start_z, "landZ": c_land_z,
                "dropM": round(c_drop, 4) if c_drop is not None else None,
                "onPlinthSamples": len(on_plinth), "offPlinthSamples": len(off_plinth),
                "airborneFrames": len(c_air),
                "airborneZ": [round(float(s["z"]), 4) for s in c_air[:10]],
                "probeMeshes": c_probes, "stairTokenProbes": c_stair,
                "snapDelta": csumm.get("snapCount"),
                "groundedFeetMatch": grounded_feet_match(cs),
                "probeMissing": csumm.get("probeMissingCount"),
            }
            rec["analysis"] = c_an
            reg_report["nonStairCurb"] = rec
            check(curb_tag + ":completed_reached_lawn",
                  (not rec["timedOut"]) and (not rec["stuck"]) and csumm.get("end") is not None
                  and csumm["end"][1] >= -24.20 and abs(csumm["end"][0] - 91.4) <= 0.20,
                  {"end": csumm.get("end"), "reason": rec["reason"]})
            check(curb_tag + ":delta_z_in_006_024_window",
                  c_drop is not None and 0.06 < c_drop <= 0.24, c_an)
            check(curb_tag + ":probes_are_non_stair_surfaces",
                  len(c_probes) >= 2 and len(c_stair) == 0
                  and any("GROUND_DEER_PAVILION" in p for p in c_probes)
                  and any("GROUND_CAMPUS" in p for p in c_probes), c_an)
            check(curb_tag + ":zero_step_down_snap", csumm.get("snapCount") == 0, {
                "snapDelta": csumm.get("snapCount"), "expected": 0,
                "note": "P0-2: only stair/steps treads may step-down snap; a non-stair plinth edge must not.",
            })
            check(curb_tag + ":free_falls_then_lands_cleanly",
                  len(c_air) >= 1 and c_land_z is not None and abs(c_land_z) <= 0.03
                  and bool(cs) and bool(cs[-1].get("grounded")), c_an)
            check(curb_tag + ":probe_present_and_grounded_feet_match",
                  csumm.get("probeMissingCount") == 0 and grounded_feet_match(cs)
                  and csumm.get("maxAbsDzPerSample", 9) <= 0.24, {
                      "probeMissing": csumm.get("probeMissingCount"),
                      "groundedFeetMatch": grounded_feet_match(cs),
                      "maxAbsDzPerSample": csumm.get("maxAbsDzPerSample"),
                  })

            # 4b-2. Space jump on the flat 1F corridor (no double-tap flight, zero snap).
            jump_tag = "regress_jump_corridor_1f"
            JX0, JY0, JZ0 = 45.0, -10.5, 0.42
            st = teleport(page, [JX0, JY0, JZ0], 90.0)
            page.wait_for_timeout(150)
            st0 = read_state(page)
            jsnap0 = int(st0["snap"]) if isinstance(st0.get("snap"), (int, float)) else 0
            check(jump_tag + ":start_grounded_at_042",
                  bool(st0["grounded"]) and abs(st0["playerBlender"][2] - JZ0) <= 0.03, st0)
            page.evaluate(
                "(o) => window.__r2w.start(o)",
                {"path": [], "headingDeg": 90.0, "autopilot": False, "tol": 0.22},
            )
            page.wait_for_timeout(90)
            page.keyboard.down("Space")
            page.wait_for_timeout(70)
            page.keyboard.up("Space")
            page.wait_for_timeout(1200)
            jump_walk = page.evaluate("() => window.__r2w.stop()")
            jump_walk["timedOut"] = False
            jump_walk["stuck"] = False
            jump_walk["reason"] = "completed"
            jump_walk["wallSeconds"] = round((1200 + 160) / 1000.0, 2)
            jump_after = read_state(page)
            rec = record_walk(jump_tag, jump_walk, {"kind": "jump", "key": "Space"})
            js = jump_walk.get("samples") or []
            jsumm = trace_summary(js)
            jzs = [float(s["z"]) for s in js]
            j_air = [s for s in js if not s.get("grounded")]
            j_probes = probe_meshes_of(js)
            j_snap_end = int(js[-1].get("snap", 0)) if js else None
            j_an = {
                "samples": len(js),
                "airborneFrames": len(j_air),
                "airborneFirstFrame": j_air[0].get("f") if j_air else None,
                "startZ": round(jzs[0], 4) if jzs else None,
                "maxZ": round(max(jzs), 4) if jzs else None,
                "apexAbove042": round(max(jzs) - JZ0, 4) if jzs else None,
                "minZ": round(min(jzs), 4) if jzs else None,
                "endZ": round(jzs[-1], 4) if jzs else None,
                "endGrounded": bool(js[-1].get("grounded")) if js else None,
                "flyingFrames": jsumm.get("flyingFrames"),
                "finalFlying": bool(jump_after.get("flying")),
                "maxHorizontalDrift": round(max(
                    (math.hypot(float(s["x"]) - JX0, float(s["y"]) - JY0) for s in js), default=0.0), 4),
                "snapStart": jsnap0, "snapEnd": j_snap_end,
                "snapDelta": (j_snap_end - jsnap0) if j_snap_end is not None else None,
                "traceSnapDelta": jsumm.get("snapCount"),
                "probeMeshes": j_probes,
            }
            rec["analysis"] = j_an
            reg_report["jump"] = rec
            check(jump_tag + ":airborne", len(j_air) >= 3, j_an)
            check(jump_tag + ":apex_at_least_035m_above_floor",
                  bool(jzs) and (max(jzs) - JZ0) >= 0.35, j_an)
            check(jump_tag + ":lands_back_at_042",
                  bool(js) and bool(js[-1].get("grounded")) and abs(jzs[-1] - JZ0) <= 0.03
                  and min(jzs) >= JZ0 - 0.02, j_an)
            check(jump_tag + ":zero_step_down_snap",
                  j_an["snapDelta"] == 0 and jsumm.get("snapCount") == 0, {
                      "snapDelta": j_an["snapDelta"], "traceSnapDelta": jsumm.get("snapCount"),
                  })
            check(jump_tag + ":no_double_tap_flight",
                  jsumm.get("flyingFrames") == 0 and not bool(jump_after.get("flying")), j_an)
            check(jump_tag + ":stays_in_place_on_hall_probe",
                  j_an["maxHorizontalDrift"] <= 0.08 and len(j_probes) >= 1
                  and all("GROUND_B4_TEACHING_HALL" in p for p in j_probes), j_an)

            # 4b-3. > 0.24 m free-fall off the rostrum bleacher tier 0:
            # pavilion_rostrum_modules.py:1778-1800 -> GROUND_ROSTRUM_TIERS riser 0.34 m on the
            # +0.90 m west sports terrace; south zone Y -36.80..-22.80, tier 0 top = 0.90+0.34 = 1.24,
            # open east edge at X=-93.36 dropping to GROUND_SPORTS_FIELD terrace top Z=0.90
            # (no railing/column in the way: columns only Y -18/-12/-6, podium proxy Y -21..-3).
            ff_tag = "regress_free_fall_bleacher_tier_034"
            st = teleport(page, [-93.8, -30.0, 1.24], 90.0)
            page.wait_for_timeout(150)
            st0 = read_state(page)
            ff_probe = page.evaluate(
                "(a) => window.__campusDebug.probeGroundRaw(a[0], a[1], a[2])",
                [-93.8, -30.0, 1.24 + 0.65])
            check(ff_tag + ":start_grounded_on_bleacher_tier_124",
                  bool(st0["grounded"]) and abs(st0["playerBlender"][2] - 1.24) <= 0.03
                  and isinstance(ff_probe, dict) and bool(ff_probe.get("hit"))
                  and "GROUND_ROSTRUM_TIERS" in str(ff_probe.get("mesh")),
                  {"state": st0, "probe": ff_probe})
            walk = run_walk(page, [{"x": -91.8, "y": -30.0, "tol": 0.16, "label": "terrace_east"}],
                            heading_deg=90.0, timeout_s=14.0)
            rec = record_walk(ff_tag, walk, {
                "kind": "free_fall_gt_024",
                "sourceMesh": "GROUND_ROSTRUM_TIERS", "targetMesh": "GROUND_SPORTS_FIELD",
            })
            ffs = walk.get("samples") or []
            fsumm = trace_summary(ffs)
            on_tier = lane_samples(ffs, lambda x, y, z: x <= -93.44)
            off_tier = lane_samples(ffs, lambda x, y, z: x >= -93.20)
            ff_air = [s for s in ffs if not s.get("grounded")]
            ff_probes = probe_meshes_of(ffs)
            ff_stair = [p for p in ff_probes if STAIR_TOKEN_RE.search(p)]
            ff_tier_z = float(on_tier[0]["z"]) if on_tier else None
            ff_land_z = float(off_tier[-1]["z"]) if off_tier else None
            ff_drop = (ff_tier_z - min(float(s["z"]) for s in off_tier)) if (
                ff_tier_z is not None and off_tier) else None
            ff_an = {
                "tierZ": ff_tier_z, "landZ": ff_land_z,
                "dropM": round(ff_drop, 4) if ff_drop is not None else None,
                "onTierSamples": len(on_tier), "offTierSamples": len(off_tier),
                "airborneFrames": len(ff_air),
                "airborneMinZ": round(min((float(s["z"]) for s in ff_air), default=0.0), 4) if ff_air else None,
                "probeMeshes": ff_probes, "stairTokenProbes": ff_stair,
                "snapDelta": fsumm.get("snapCount"),
                "groundedFeetMatch": grounded_feet_match(ffs),
                "probeMissing": fsumm.get("probeMissingCount"),
            }
            rec["analysis"] = ff_an
            reg_report["freeFall"] = rec
            check(ff_tag + ":completed_reached_terrace",
                  (not rec["timedOut"]) and (not rec["stuck"]) and fsumm.get("end") is not None
                  and fsumm["end"][0] >= -91.98 and abs(fsumm["end"][1] + 30.0) <= 0.20,
                  {"end": fsumm.get("end"), "reason": rec["reason"]})
            check(ff_tag + ":drop_exceeds_024m",
                  ff_drop is not None and ff_drop > 0.24 and abs(ff_drop - 0.34) <= 0.04, ff_an)
            check(ff_tag + ":airborne_mid_drop", len(ff_air) >= 2, {
                "airborneFrames": ff_an["airborneFrames"], "airborneMinZ": ff_an["airborneMinZ"],
                "tierZ": ff_an["tierZ"], "landZ": ff_an["landZ"],
            })
            check(ff_tag + ":lands_cleanly_at_090",
                  ff_land_z is not None and abs(ff_land_z - 0.90) <= 0.03
                  and bool(ffs) and bool(ffs[-1].get("grounded")), ff_an)
            check(ff_tag + ":zero_step_down_snap", fsumm.get("snapCount") == 0, {
                "snapDelta": fsumm.get("snapCount"), "expected": 0,
            })
            check(ff_tag + ":probes_are_non_stair_surfaces",
                  len(ff_probes) >= 2 and len(ff_stair) == 0
                  and any("GROUND_ROSTRUM_TIERS" in p for p in ff_probes)
                  and any("GROUND_SPORTS_FIELD" in p for p in ff_probes), ff_an)
            check(ff_tag + ":never_below_terrace",
                  fsumm["min"][2] >= 0.87 and fsumm["max"][2] <= 1.27, {
                      "minZ": fsumm["min"][2], "maxZ": fsumm["max"][2],
                  })

            # 4b-4. Cross-structure step-down snap scope matrix (validates tightened P0-2 rules
            # directly against compiled canStepDownSnap in window.__campusDebug.extensions.player).
            snap_matrix_cases = [
                # Legal transitions
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", True),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_HALL", "COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", True),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_B4_TEACHING_HALL", True),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_HALL", "COLLISION_PROXY_GROUND_B4_TEACHING_STEPS", True),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STEPS", "COLLISION_PROXY_GROUND_CAMPUS_primitive0", True),
                ("COLLISION_PROXY_GROUND_ROSTRUM_DECK", "COLLISION_PROXY_GROUND_ROSTRUM_STAIRS", True),
                ("COLLISION_PROXY_GROUND_ROSTRUM_STAIRS", "COLLISION_PROXY_GROUND_SPORTS_FIELD_primitive7", True),
                # Forbidden cross-structure / unknown-owner / non-stair transitions
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_CAMPUS_primitive0", False),
                ("COLLISION_PROXY_GROUND_CAMPUS_primitive0", "COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_E", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_B5_TEACHING_HALL", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", "COLLISION_PROXY_GROUND_B4_TEACHING_STEPS", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STEPS", "COLLISION_PROXY_GROUND_DEER_PAVILION", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STEPS", "COLLISION_PROXY_GROUND_SPORTS_FIELD", False),
                ("COLLISION_PROXY_GROUND_ROSTRUM_STAIRS", "COLLISION_PROXY_GROUND_CAMPUS", False),
                ("COLLISION_PROXY_GROUND_ROSTRUM_STAIRS", "COLLISION_PROXY_GROUND_ROSTRUM_TIERS_primitive0", False),
                ("COLLISION_PROXY_GROUND_DEER_PAVILION", "COLLISION_PROXY_GROUND_CAMPUS", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_HALL", "COLLISION_PROXY_GROUND_CAMPUS", False),
                (None, "COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", False),
                ("COLLISION_PROXY_GROUND_B4_TEACHING_STAIR_W", None, False),
            ]
            matrix_res = page.evaluate(
                """(cases) => {
                  const fn = window.__campusDebug && window.__campusDebug.extensions
                    && window.__campusDebug.extensions.player
                    && window.__campusDebug.extensions.player.canStepDownSnap;
                  if (typeof fn !== 'function') return { available: false, results: [] };
                  return {
                    available: true,
                    results: cases.map(([a, b, exp]) => {
                      const got = Boolean(fn(a, b));
                      return { prev: a, next: b, expected: exp, got, ok: got === exp };
                    }),
                  };
                }""",
                snap_matrix_cases,
            )
            reg_report["stepDownScopeMatrix"] = matrix_res
            m_failed = [r for r in (matrix_res.get("results") or []) if not r.get("ok")]
            check("regress_step_down_scope_matrix:all_20_cases_exact",
                  bool(matrix_res.get("available")) and len(m_failed) == 0
                  and len(matrix_res.get("results") or []) == len(snap_matrix_cases),
                  {"available": matrix_res.get("available"), "total": len(snap_matrix_cases),
                   "failed": m_failed})

            # 4b-5. Legacy staircase full UP + DOWN walk regression (Contract §3.1):
            # GROUND_ROSTRUM_STAIRS north flight (Y=-3.00..-1.20, lane Y=-2.18; 18 steps,
            # riser 0.190 m, tread 0.338 m from X=-93.05 Z=0.925 to top landing X=-99.75 Z=4.34).
            RS_Y = -2.18
            RS_BOT_X, RS_BOT_Z = -91.80, 0.926
            RS_TOP_X, RS_TOP_Z = -99.75, 4.34

            rs_up_tag = "regress_legacy_rostrum_stairs_up"
            st = teleport(page, [RS_BOT_X, RS_Y, RS_BOT_Z], 270.0)
            check(rs_up_tag + ":start_grounded_on_terrace",
                  bool(st["grounded"]) and abs(st["playerBlender"][2] - RS_BOT_Z) <= 0.04, st)
            walk_rsu = run_walk(page, [{"x": RS_TOP_X, "y": RS_Y, "tol": 0.22, "label": "rostrum_top_landing"}],
                                heading_deg=270.0, timeout_s=25.0)
            rec_rsu = record_walk(rs_up_tag, walk_rsu, {"kind": "legacy_stair_up", "mesh": "GROUND_ROSTRUM_STAIRS"})
            rsu_s = walk_rsu.get("samples") or []
            rsu_summ = trace_summary(rsu_s)
            rsu_probes = probe_meshes_of(rsu_s)
            rsu_an = {
                "samples": len(rsu_s), "start": rsu_summ.get("start"), "end": rsu_summ.get("end"),
                "minZ": rsu_summ["min"][2] if rsu_s else None, "maxZ": rsu_summ["max"][2] if rsu_s else None,
                "ungroundedCount": rsu_summ.get("ungroundedCount"),
                "probeMissingCount": rsu_summ.get("probeMissingCount"),
                "probeMeshes": rsu_probes, "snapDelta": rsu_summ.get("snapCount"),
            }
            rec_rsu["analysis"] = rsu_an
            reg_report["legacyRostrumStairsUp"] = rec_rsu
            check(rs_up_tag + ":reached_top_landing_434",
                  (not rec_rsu["timedOut"]) and (not rec_rsu["stuck"]) and rsu_summ.get("end") is not None
                  and abs(rsu_summ["end"][0] - RS_TOP_X) <= 0.28 and abs(rsu_summ["end"][2] - RS_TOP_Z) <= 0.04,
                  rsu_an)
            check(rs_up_tag + ":grounded_and_probe_present_all",
                  rsu_summ.get("ungroundedCount", 1) == 0 and rsu_summ.get("probeMissingCount", 1) == 0
                  and any("GROUND_ROSTRUM_STAIRS" in p for p in rsu_probes), rsu_an)

            rs_dn_tag = "regress_legacy_rostrum_stairs_down"
            walk_rsd = run_walk(page, [{"x": RS_BOT_X, "y": RS_Y, "tol": 0.22, "label": "rostrum_bottom_terrace"}],
                                heading_deg=90.0, timeout_s=25.0)
            rec_rsd = record_walk(rs_dn_tag, walk_rsd, {"kind": "legacy_stair_down", "mesh": "GROUND_ROSTRUM_STAIRS"})
            rsd_s = walk_rsd.get("samples") or []
            rsd_summ = trace_summary(rsd_s)
            rsd_probes = probe_meshes_of(rsd_s)
            rsd_an = {
                "samples": len(rsd_s), "start": rsd_summ.get("start"), "end": rsd_summ.get("end"),
                "minZ": rsd_summ["min"][2] if rsd_s else None, "maxZ": rsd_summ["max"][2] if rsd_s else None,
                "ungroundedCount": rsd_summ.get("ungroundedCount"),
                "probeMissingCount": rsd_summ.get("probeMissingCount"),
                "probeMeshes": rsd_probes, "snapDelta": rsd_summ.get("snapCount"),
            }
            rec_rsd["analysis"] = rsd_an
            reg_report["legacyRostrumStairsDown"] = rec_rsd
            check(rs_dn_tag + ":returned_to_terrace_0926",
                  (not rec_rsd["timedOut"]) and (not rec_rsd["stuck"]) and rsd_summ.get("end") is not None
                  and abs(rsd_summ["end"][0] - RS_BOT_X) <= 0.28 and abs(rsd_summ["end"][2] - RS_BOT_Z) <= 0.04,
                  rsd_an)
            check(rs_dn_tag + ":grounded_with_18_step_down_snaps",
                  rsd_summ.get("ungroundedCount", 1) == 0 and rsd_summ.get("probeMissingCount", 1) == 0
                  and rsd_summ.get("snapCount", 0) >= 16
                  and any("GROUND_ROSTRUM_STAIRS" in p for p in rsd_probes)
                  and any("GROUND_SPORTS_FIELD" in p for p in rsd_probes), rsd_an)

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
            page.evaluate(CLEAN_UI_JS)
            wait_frames(page, 15)

            shots = R2_SHOTS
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
                    "sha256": sha256_file(out) if out.exists() else None,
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

            # -------------------------------------------------------------
            # 5b. Same-camera before-change (444f6b7) evidence pairing (§4.5)
            # -------------------------------------------------------------
            before_manifest: dict[str, Any] = {}
            before_manifest_path = BEFORE_DIR / "report.json"
            if before_manifest_path.exists():
                try:
                    before_manifest = json.loads(before_manifest_path.read_text(encoding="utf-8"))
                except Exception:
                    before_manifest = {}
            manifest_shots = {
                str(s.get("name")): s for s in (before_manifest.get("screenshots") or [])
                if isinstance(s, dict)
            }
            before_entries: list[dict[str, Any]] = []
            evidence_pairs: list[dict[str, Any]] = []
            all_before_present = True
            manifest_camera_ok = bool(manifest_shots)
            for shot, after_rec in zip(shots, shots_report):
                bpath = BEFORE_DIR / shot["name"]
                bexists = bpath.exists()
                bentry: dict[str, Any] = {
                    "name": shot["name"],
                    "path": str(bpath),
                    "relativePath": "screenshots/r2_w1a/before/" + shot["name"],
                    "exists": bexists,
                    "pos": shot["pos"],
                    "target": shot["target"],
                    "reference": shot["ref"],
                }
                if bexists:
                    st_b = bpath.stat()
                    bentry.update({
                        "bytes": st_b.st_size,
                        "sha256": sha256_file(bpath),
                        "capturedBeforeSuiteStart": st_b.st_mtime < started,
                    })
                else:
                    all_before_present = False
                before_entries.append(bentry)
                ms = manifest_shots.get(shot["name"])
                same_manifest_cam: bool | None = None
                if isinstance(ms, dict):
                    mp = ms.get("pos")
                    mt = ms.get("target")
                    same_manifest_cam = bool(
                        isinstance(mp, list) and isinstance(mt, list)
                        and len(mp) == 3 and len(mt) == 3
                        and all(abs(float(mp[i]) - shot["pos"][i]) <= 1e-6 for i in range(3))
                        and all(abs(float(mt[i]) - shot["target"][i]) <= 1e-6 for i in range(3))
                    )
                    if not same_manifest_cam:
                        manifest_camera_ok = False
                evidence_pairs.append({
                    "name": shot["name"].replace("r2_w1a_", "").replace(".png", ""),
                    "reference": shot["ref"],
                    "camera": {"pos": shot["pos"], "target": shot["target"]},
                    "sameCamera": True,
                    "before": bentry,
                    "after": {
                        "path": after_rec["path"],
                        "relativePath": after_rec["relativePath"],
                        "bytes": after_rec["bytes"],
                        "sha256": after_rec.get("sha256"),
                        "freshlyWritten": after_rec["freshlyWritten"],
                        "cameraReportedBlender": after_rec.get("cameraReportedBlender"),
                    },
                    "changed": (bentry.get("sha256") != after_rec.get("sha256")) if bexists else None,
                    "beforeCaptureManifestCameraMatches": same_manifest_cam,
                })
            results["beforeScreenshots"] = before_entries
            results["beforeAfterEvidence"] = {
                "beforeDir": str(BEFORE_DIR),
                "beforeManifestPath": str(before_manifest_path),
                "beforeManifestPresent": bool(manifest_shots),
                "beforeManifestCommit": before_manifest.get("gitCommit") if before_manifest else None,
                "captureCommand": "python -u tests/verify_r2_w1a.py --capture-before-only",
                "pairs": evidence_pairs,
            }
            check("evidence:before_after_all_present", all_before_present, {
                "beforeDir": str(BEFORE_DIR),
                "missing": [b["relativePath"] for b in before_entries if not b["exists"]],
                "hint": "run `python -u tests/verify_r2_w1a.py --capture-before-only` against the 444f6b7 exterior build",
            })
            check("evidence:before_capture_manifest_same_cameras", manifest_camera_ok, {
                "beforeManifestPresent": bool(manifest_shots),
                "beforeManifestCommit": before_manifest.get("gitCommit") if before_manifest else None,
                "pairs": [{"name": p["name"], "sameCamera": p["sameCamera"],
                           "manifestMatch": p["beforeCaptureManifestCameraMatches"]} for p in evidence_pairs],
            })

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


# ---------------------------------------------------------------------------
# Before-change evidence capture (--capture-before-only, contract §4.5)
# ---------------------------------------------------------------------------
def capture_before_screenshots() -> int:
    """Capture ONLY the four §4.5 exterior cameras into screenshots/r2_w1a/before/.

    Run this against a dist/ built from the pre-W1-A baseline exterior
    (444f6b7 campus_exterior.glb) so the same-camera before/after pair is real.
    Never touches the main after screenshots or screenshots/r2_w1a/report.json.
    """
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    manifest: dict[str, Any] = {
        "suite": "verify_r2_w1a",
        "mode": "--capture-before-only",
        "contract": "docs/V3_ROUND2_PRECISION_PLAN.md §4.5",
        "capturedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "gitCommit": git_commit(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "viewport": VIEWPORT,
        "browserArgs": BROWSER_ARGS_GPU,
        "outputDir": str(BEFORE_DIR),
        "note": (
            "Before-change GPU screenshots at the exact §4.5 cameras; intended to be captured "
            "from the pre-W1-A 444f6b7 exterior GLB. Pair with the after screenshots written by "
            "a normal `python -u tests/verify_r2_w1a.py` run via report.json['beforeAfterEvidence']."
        ),
        "assets": {},
        "screenshots": [],
        "passed": True,
        "error": None,
    }
    for label, path in (("sourceExterior", EXTERIOR_SRC), ("distExterior", EXTERIOR_DIST)):
        if not path.exists():
            manifest["assets"][label] = {"path": str(path), "exists": False}
            continue
        st = glb_stats(path)
        manifest["assets"][label] = {
            "path": str(path), "exists": True, "bytes": st["bytes"], "sha256": st["sha256"],
            "trianglesExpanded": st["trianglesExpanded"], "images": st["images"],
            "rawBytes": st["rawBytes"], "lightmapBytes": st["lightmapBytes"],
        }
    if not (DIST / "index.html").exists() or not EXTERIOR_DIST.exists():
        manifest["passed"] = False
        manifest["error"] = (
            "dist/index.html or dist/models/campus_exterior.glb missing - "
            "build the 444f6b7 pre-W1-A exterior into dist/ first."
        )
        (BEFORE_DIR / "report.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print("FATAL:", manifest["error"])
        return 2

    def wait_frames(page: Any, n: int) -> None:
        page.evaluate(JS_WAIT_FRAMES, n)

    httpd, port = start_server()
    base_url = "http://127.0.0.1:%d/" % port
    manifest["server"] = {"url": base_url, "port": port, "root": str(DIST)}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(base_url, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=240000)
            wait_frames(page, 30)
            page.wait_for_timeout(600)
            manifest["webgl"] = page.evaluate(JS_WEBGL_INFO)
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            wait_frames(page, 10)
            page.evaluate("() => window.__campusDebug.setQuality('high')")
            wait_frames(page, 30)
            page.wait_for_timeout(500)
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior(); "
                "d.setFlying(false); d.setPerspective('first'); d.setMood('morning'); }"
            )
            wait_frames(page, 25)
            page.wait_for_timeout(500)
            page.evaluate("() => window.__campusDebug.setHudVisible(false)")
            page.evaluate(CLEAN_UI_JS)
            wait_frames(page, 15)

            for shot in R2_SHOTS:
                out = BEFORE_DIR / shot["name"]
                existed = out.exists()
                before_mtime = out.stat().st_mtime if existed else 0.0
                cam_ok = page.evaluate(
                    "(a) => window.__campusDebug.setCameraBlender(a.pos, a.target, true)",
                    {"pos": shot["pos"], "target": shot["target"]},
                )
                wait_frames(page, 35)
                page.wait_for_timeout(400)
                page.screenshot(path=str(out), timeout=240000)
                size = out.stat().st_size if out.exists() else 0
                fresh = out.exists() and (
                    not existed or (out.stat().st_mtime > before_mtime and out.stat().st_mtime >= started - 1))
                cam_reported = page.evaluate("() => window.__campusDebug.getStats().cameraBlender")
                ok_pos = (
                    isinstance(cam_reported, list) and len(cam_reported) == 3
                    and abs(float(cam_reported[0]) - shot["pos"][0]) <= 0.05
                    and abs(float(cam_reported[1]) - shot["pos"][1]) <= 0.05
                    and abs(float(cam_reported[2]) - shot["pos"][2]) <= 0.05
                )
                ok = bool(cam_ok) and size > 5000 and fresh and ok_pos
                if not ok:
                    manifest["passed"] = False
                manifest["screenshots"].append({
                    "name": shot["name"],
                    "path": str(out),
                    "relativePath": "screenshots/r2_w1a/before/" + shot["name"],
                    "bytes": size,
                    "sha256": sha256_file(out) if out.exists() else None,
                    "freshlyWritten": bool(fresh),
                    "cameraSet": bool(cam_ok),
                    "pos": shot["pos"],
                    "target": shot["target"],
                    "cameraReportedBlender": cam_reported,
                    "reference": shot["ref"],
                    "ok": ok,
                })
                print("  [%s] before shot %s (%d B)" % ("PASS" if ok else "FAIL", shot["name"], size))
            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    manifest["durationSec"] = round(time.time() - started, 2)
    (BEFORE_DIR / "report.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("BEFORE CAPTURE: %s -> %s" % ("ALL PASS" if manifest["passed"] else "FAILED", BEFORE_DIR))
    return 0 if manifest["passed"] else 1


if __name__ == "__main__":
    if "--capture-before-only" in sys.argv[1:]:
        raise SystemExit(capture_before_screenshots())
    raise SystemExit(run_verify())
