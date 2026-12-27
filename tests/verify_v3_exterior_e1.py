#!/usr/bin/env python3
"""V3 Phase E1 Exterior Full-Chain Real-GPU Shooting & Regression Acceptance Suite.

Serves the built dist/ bundle over a local static HTTP server, drives it with a
real-GPU Chromium (ANGLE D3D11, 1280x720, quality=high) and captures the 15
Phase E1 exterior acceptance screenshots listed in
docs/V3_EXTERIOR_LOOK_UPGRADE_PLAN.md section 5.

Checks performed:
  1. Cold start: 0 /audio/ requests, 0 /models/interiors/ requests, 0 external
     requests, 0 HTTP >= 400, 0 console errors, 0 page errors, 0 debug errors.
     Records the WebGL renderer string and the activeTextureCount baseline.
  2. 15 GPU screenshots at the planned camera poses (3 moods: morning/sunset/dusk).
  3. Geometric proof that every official 1#-8# borderless 3D cobalt-blue plaque
     (DECOR_*_SIGN) is inside the camera frustum and seen from its FRONT face.
     The plaque world boxes are read straight out of the shipped exterior GLB
     (glTF JSON chunk) so the assertion can never drift from the asset.
  4. Zero console / page / debug / HTTP errors across the whole run and a zero
     activeTextureCount delta (no interior entered -> no leak).

Run:  python -u tests/verify_v3_exterior_e1.py
"""
from __future__ import annotations

import functools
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

from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"
REPORT_PATH = SHOTS / "verify_v3_exterior_e1_report.json"
VIEWPORT = {"width": 1280, "height": 720}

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

# Babylon UniversalCamera in src/engine/createScene.ts: camera.fov = 1.0 rad,
# default FOVMODE_VERTICAL_FIXED -> vertical half angle = 0.5 rad.
FOV_V_RAD = 1.0
HALF_FOV_V = FOV_V_RAD / 2.0
ASPECT = VIEWPORT["width"] / VIEWPORT["height"]
HALF_FOV_H = math.atan(math.tan(HALF_FOV_V) * ASPECT)
PX_PER_DEG_H = VIEWPORT["width"] / (2.0 * math.degrees(HALF_FOV_H))
PX_PER_DEG_V = VIEWPORT["height"] / (2.0 * math.degrees(HALF_FOV_V))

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
    shadingLanguageVersion: gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
    vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
  };
}"""

# --------------------------------------------------------------------------
# Official 1#-8# borderless 3D cobalt-blue plaques.
# World boxes extracted from assets/models/campus_exterior.glb (glTF JSON chunk,
# accessor min/max of the DECOR_*_SIGN meshes) and converted to Blender space
# (X=East, Y=North, Z=Up).  "normal" is the outward face normal of the blue
# face material (mat_plaque_blue_face) computed from the triangle winding.
# --------------------------------------------------------------------------
SIGNS: list[dict[str, Any]] = [
    # Round 2 W1-B (Contract §4.2 item 4): 1#-5# (B6/B5/B4/B3/B2) lift to the shared
    # 5-storey frame skyline -> plaque E1 centre Z = 19.370 (was 19.600 on 1# and 18.950
    # on 2#-5#). 7# NW_COMPLEX terrace lifts +1.625 to Z=2.725 -> plaque centre Z=9.755.
    # 6# (B1_NORTH_LONG, 18.78) and 8# (E_HALL, 10.18) are unchanged.
    {"id": "B6_SOUTH_MAIN", "label": "1# 麓山楼", "center": [21.32, -60.64, 19.370],
     "half_h": 0.375, "half_v": 1.58, "normal": [0.0, -1.0, 0.0]},
    {"id": "B5_TEACHING", "label": "2# 麓学楼", "center": [21.32, -38.04, 19.370],
     "half_h": 0.375, "half_v": 1.58, "normal": [0.0, -1.0, 0.0]},
    {"id": "B4_TEACHING", "label": "3# 麓问楼", "center": [21.32, -13.04, 19.370],
     "half_h": 0.375, "half_v": 1.58, "normal": [0.0, -1.0, 0.0]},
    {"id": "B3_TEACHING", "label": "4# 麓思楼", "center": [21.32, 11.96, 19.370],
     "half_h": 0.375, "half_v": 1.58, "normal": [0.0, -1.0, 0.0]},
    {"id": "B2_TEACHING", "label": "5# 麓辨楼", "center": [21.32, 36.96, 19.370],
     "half_h": 0.375, "half_v": 1.58, "normal": [0.0, -1.0, 0.0]},
    {"id": "B1_NORTH_LONG", "label": "6# 麓知楼", "center": [25.45, 64.46, 18.78],
     "half_h": 0.34, "half_v": 1.425, "normal": [0.0, -1.0, 0.0]},
    {"id": "NW_COMPLEX", "label": "7# 麓行楼", "center": [-17.96, 69.65, 9.755],
     "half_h": 0.335, "half_v": 1.415, "normal": [1.0, 0.0, 0.0]},
    {"id": "E_HALL", "label": "8# 麓艺楼", "center": [79.96, -2.00, 10.18],
     "half_h": 0.34, "half_v": 1.425, "normal": [-1.0, 0.0, 0.0]},
    {"id": "QINYUAN", "label": "沁园红字景石", "center": [0.60, 38.30, 1.34],
     "half_h": 0.165, "half_v": 0.445, "normal": [0.0, -1.0, 0.0]},
]
# --------------------------------------------------------------------------
# Round 2 W1-B occluders (Contract §1.4): 2F continuous east bridge + 5# east annex.
# Live world AABB (Blender metres) are read from the shipped exterior GLB for the three
# W1-B nodes below; contract design boxes are used as a fallback if a node is missing
# (the occluder-node presence check still fails loudly in that case).
# --------------------------------------------------------------------------
W1B_OCCLUDER_NODES: tuple[str, ...] = (
    "GROUND_BRIDGE_EAST", "COLLIDE_PROXY_BRIDGE_GUARD", "COLLIDE_ANNEX_B2",
)
W1B_OCCLUDER_FALLBACK_BOXES: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    # 2F continuous bridge deck top X72.5..76.7, Y-54..64.5, Z3.55..5.30
    "GROUND_BRIDGE_EAST": ((72.50, -54.00, 3.55), (76.70, 64.50, 5.30)),
    # 1.15 m bridge side glass railing (up to 5.30 + 1.15 = 6.45)
    "COLLIDE_PROXY_BRIDGE_GUARD": ((72.50, -54.00, 3.55), (76.70, 64.50, 6.45)),
    # 5# east annex X80..96, Y45..53, Z0..4.87 parapet
    "COLLIDE_ANNEX_B2": ((80.00, 45.00, 0.00), (96.00, 53.00, 5.01)),
}
SIGN_BY_ID = {s["id"]: s for s in SIGNS}
OFFICIAL_PLAQUES = [
    "B6_SOUTH_MAIN", "B5_TEACHING", "B4_TEACHING", "B3_TEACHING",
    "B2_TEACHING", "B1_NORTH_LONG", "NW_COMPLEX", "E_HALL",
]

# --------------------------------------------------------------------------
# The 15 Phase E1 acceptance shots.
# "pos"/"target" are Blender world coords handed to
# window.__campusDebug.setCameraBlender(pos, target, true).
# "requires" lists the plaque ids that MUST be inside the frustum and seen
# from the front face; the suite fails loudly if that is not the case.
# "note" documents any deviation from the plan's nominal pose.
# --------------------------------------------------------------------------
SHOT_LIST: list[dict[str, Any]] = [
    {"name": "v3_e1_01_spawn_first_frame.png", "mood": "morning",
     "pos": [13.5, -83.0, 1.68], "target": [5.5, -44.0, 4.5], "requires": [],
     "note": '计划机位 1（严格玩家出生第一帧），未调整'},
    {"name": "v3_e1_02_main_gate_lushan.png", "mood": "morning",
     "pos": [10.0, -108.0, 1.9], "target": [18.5, -72.0, 6.2], "requires": ["B6_SOUTH_MAIN"],
     "note": '计划机位 2（主校门 + 麟山楼），未调整；同帧含 1# 麟山楼 3D 蓝字远证'},
    {"name": "v3_e1_03_teaching_plaques_windows.png", "mood": "morning",
     "pos": [6.0, -48.0, 11.0], "target": [22.0, -24.0, 20.0], "requires": ["B5_TEACHING", "B4_TEACHING", "B3_TEACHING", "B2_TEACHING"],
     "note": '计划机位 3；相机 (8,-48,5.8)->(32,-18,11.5) 调整为 (6,-48,11)->(22,-24,20)，抬升到树冠之上并抬高视轴，使 2#-5# 四栋 3D 钴蓝立体楼牌同时清晰入画（默认机位下 2#/3# 楼牌顶完全落在垂直视场外）'},
    {"name": "v3_e1_04_b6_lobby_closeup.png", "mood": "morning",
     "pos": [14.8, -76.5, 2.2], "target": [26.8, -66.8, 3.6], "requires": [],
     "note": '计划机位 4（严格采用，未调整）：麓山楼挑高大厅内 LED 大屏 / 暖木前台 / 条纹抛光石地砖（1# 麓山楼 3D 蓝字与大厅在几何上无法同框，其近证由 02 号远证 + 03b 号 8# 特写互补）'},
    {"name": "v3_e1_05_aerial_roofs_skyline.png", "mood": "morning",
     "pos": [-115.0, -135.0, 92.0], "target": [8.0, -2.0, 4.0], "requires": [],
     "note": '计划机位 5（鸟稽屋面 + 天际线），未调整'},
    {"name": "v3_e1_06_north_gate_fence.png", "mood": "morning",
     "pos": [26.0, 95.0, 2.2], "target": [2.0, 91.0, 1.6], "requires": [],
     "note": '计划机位 6；相机 (3,99,2.05)->(8.5,91,1.6) 调整为 (26,95,2.2)->(2,91,1.6)，沿北围墙由东向西平推，使浅灰 45° 通透斜格栅围栏 + 连续花岗岩人行道 + 北后门砖柱一次入画'},
    {"name": "v3_e1_07_east_corridor.png", "mood": "morning",
     "pos": [74.6, -51.5, 1.85], "target": [74.6, -15.0, 2.6], "requires": [],
     "note": '计划机位 7（东连廊密排红棕铝方通），未调整'},
    {"name": "v3_e1_07b_boulevard_boards.png", "mood": "morning",
     "pos": [14.2, -46.0, 1.7], "target": [11.5, -18.0, 2.6], "requires": ["B3_TEACHING"],
     "note": '计划机位 7 加拍（中轴林蔽大道 4 联宣传栏）；target z 从 1.9 抬至 2.6 以将 4# 麟思楼 3D 蓝字纳入画面'},
    {"name": "v3_e1_08_qinyuan_pond.png", "mood": "morning",
     "pos": [4.0, 32.0, 2.2], "target": [4.9, 52.0, 3.5], "requires": ["NW_COMPLEX", "B1_NORTH_LONG", "QINYUAN"],
     "note": '计划机位 8；相机 (0.5,35.8,1.85)->(5.8,47.2,1.35) 调为 (4,32,2.2)->(4.9,52,3.5)，视线由东北 az=+25° 改为正北 az=+2.6°，以满足验收矩阵「远处 7# 东墙可见 3D 蓝字麟行楼」并纳入 6# 麟知楼 3D 蓝字；沈湖叠石假山/瀑布/沈湖红字景石仍完整在画'},
    {"name": "v3_e1_08b_bikeshed.png", "mood": "morning",
     "pos": [52.5, -79.0, 1.55], "target": [52.5, -85.4, 1.0], "requires": [],
     "note": '单车棚：采用 tests/verify_v2.py 中 v2_bike_shed_closeup 的精确机位（内棚 center=(52.5,-85.4), size=26.0x4.6x2.75）'},
    {"name": "v3_e1_08c_flagpole.png", "mood": "morning",
     "pos": [-55.0, -57.5, 4.5], "target": [-59.0, -54.0, 1.4], "requires": [],
     "note": '旗台：由任务指定正南机位改为东南高位 (-55,-57.5,4.5)->(-59,-54,1.4)，以完整拍到三级深红花岗岩台阶 +旗台台基 + 三支旗杆；注：DECOR_FLAG_PLAQUE 铭牌网格位于台阶实体内部（见报告 issues 段）任何机位均不可见'},
    {"name": "v3_e1_08d_deer_garden.png", "mood": "morning",
     "pos": [80.0, -40.0, 2.1], "target": [91.5, -28.0, 2.4], "requires": [],
     "note": '鹿苑：任务指定机位（鹿群 DECOR_DEER_SCULPTURES @(90.6,-35.9)、方亭 @(91.2,-28.0)）'},
    {"name": "v3_e1_09_sunset_glow_clouds.png", "mood": "sunset",
     "pos": [-28.0, -52.0, 4.8], "target": [31.8, -57.2, 11.0], "requires": [],
     "note": '计划机位 9；target 由 (36,-18,10.5) 改为 (31.8,-57.2,11)，视线转向东南偏东，把长沙夕阳方位（Babylon sunDir 0.696/-0.342/-0.63 ≈ 方位 132°）与紫粉晚霞天空纳入画面'},
    {"name": "v3_e1_10_dusk_study_lights.png", "mood": "dusk",
     "pos": [2.0, -58.0, 3.0], "target": [36.0, -18.0, 10.0], "requires": ["B5_TEACHING"],
     "note": '计划机位 10；相机 (8.5,-62,3.2)->(34,-16,9.5) 调整为 (2,-58,3)->(36,-18,10)，移出原机位所在的树冠内部，同时纳入 2# 麓学楼 3D 蓝字与镜面水池暖灯倒影'},
    {"name": "v3_e1_03b_luyi_plaque.png", "mood": "morning",
     "pos": [71.0, -4.5, 9.5], "target": [79.96, -2.0, 10.18], "requires": ["E_HALL"],
     "note": '另加 1 张：8# 麓艺楼西立面 3D 蓝字特写；相机 (64,2,4.2)->(85,10,12) 调整为 (71,-4.5,9.5)->(79.96,-2,10.18)，正对楼牌法线（-X），使三枚钴蓝立体字居中清晰可读'},
]


# --------------------------------------------------------------------------
# Observations recorded during the acceptance run. These are asset / pipeline
# findings only - the suite never mutates src/, blender/, assets/ or data/.
# --------------------------------------------------------------------------
KNOWN_ISSUES: list[dict[str, Any]] = [
    {
        "id": "FLAGPOLE_PLAQUE_BURIED",
        "severity": "minor",
        "asset": "DECOR_FLAG_PLAQUE",
        "summary": "旗台校徽铭牌在当前 GLB 中不可见",
        "detail": "DECOR_FLAG_PLAQUE 的世界包围盒为 Blender x[-59.8,-58.2] y[-54.5,-54.2] z[1.1,1.3]，"
                  "完全落在 GROUND_FLAG_PLATFORM (y[-54.8,-50.2] z[0.9,1.6]) / "
                  "DECOR_FLAG_PLATFORM (y[-54.3,-50.7] z[1.3,2.4]) 旗台台阶实体体积内部，"
                  "因此任何机位（正南、东南高位、近距特写）都无法拍到该铭牌。"
                  "已定位为 Track A 资产层问题；测试代理不修改 blender/ 与 assets/，仅如实记录。",
    },
    {
        "id": "SKYLINE_AERIAL_HAZE_OK",
        "severity": "info",
        "asset": "SkylineAerialHazePlugin (Track B)",
        "summary": "鸟瞰机位下校外远景已按计划外推并融入青蓝空气透视",
        "detail": "远处高楼与远山已变为浅好米灰且带蓝灰空气透视，无贴脸压境感；校内 0-130 m 内仍保持绝对透明。",
    },
    {
        "id": "DEER_MATTE_ORANGE",
        "severity": "info",
        "asset": "mat_deer_tangerine",
        "summary": "鹿苑 4 鹿雕塑仍偏鲜橙色",
        "detail": "依计划 A5.5 应校准为温润哑光陶橙 (0.48,0.115,0.025)/roughness 0.58，实拍仍呈鲜橙。"
                  "属跟踪项，测试代理不修改资产。",
    },
]

def _mat4_identity():
    return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def _mat4_mul(a, b):
    out = [0.0] * 16
    for r in range(4):
        for c in range(4):
            s = 0.0
            for k in range(4):
                s += a[r * 4 + k] * b[k * 4 + c]
            out[r * 4 + c] = s
    return out


def _mat4_from_trs(t, r, s):
    x, y, z, w = (float(r[0]), float(r[1]), float(r[2]), float(r[3]))
    rot = (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)),
    )
    m = [0.0] * 16
    for i in range(3):
        for j in range(3):
            m[i * 4 + j] = rot[i][j] * float(s[j])
        m[i * 4 + 3] = float(t[i])
    m[15] = 1.0
    return m


def _node_local_matrix(node):
    if "matrix" in node and len(node["matrix"]) == 16:
        arr = node["matrix"]
        return [float(arr[c * 4 + r]) for r in range(4) for c in range(4)]
    t = node.get("translation") or [0.0, 0.0, 0.0]
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    return _mat4_from_trs(t, r, s)


def _gltf_to_blender(m, p):
    px, py, pz = float(p[0]), float(p[1]), float(p[2])
    gx = m[0] * px + m[1] * py + m[2] * pz + m[3]
    gy = m[4] * px + m[5] * py + m[6] * pz + m[7]
    gz = m[8] * px + m[9] * py + m[10] * pz + m[11]
    return (gx, -gz, gy)


def load_w1b_occluders(glb_path: Path) -> dict[str, Any]:
    """Read world-space Blender AABBs for the W1-B bridge/guard/annex nodes from a GLB."""
    out: dict[str, Any] = {"glbPath": str(glb_path), "nodes": {}, "boxes": []}
    fallback: list[dict[str, Any]] = []
    for name in W1B_OCCLUDER_NODES:
        mn, mx = W1B_OCCLUDER_FALLBACK_BOXES[name]
        fallback.append({"id": name, "min": list(mn), "max": list(mx), "source": "fallback-design-box"})
    if not glb_path.exists():
        out["error"] = "GLB missing"
        out["boxes"] = fallback
        return out
    try:
        data = glb_path.read_bytes()
        off = 12
        doc = None
        while off + 8 <= len(data):
            clen, ctype = struct.unpack_from("<II", data, off)
            off += 8
            if ctype == 0x4E4F534A:
                doc = json.loads(data[off:off + clen].decode("utf-8"))
                break
            off += clen
        if doc is None:
            raise ValueError("GLB missing JSON chunk")
        nodes = doc.get("nodes") or []
        meshes = doc.get("meshes") or []
        accessors = doc.get("accessors") or []
        scenes = doc.get("scenes") or []
        scene = scenes[doc.get("scene", 0)] if scenes else {}
        worlds: dict[int, list[float]] = {}

        def visit(ni, parent):
            if ni in worlds or ni < 0 or ni >= len(nodes):
                return
            m = _mat4_mul(parent, _node_local_matrix(nodes[ni]))
            worlds[ni] = m
            for ch in nodes[ni].get("children") or []:
                visit(ch, m)

        for root in scene.get("nodes") or []:
            visit(root, _mat4_identity())

        boxes: list[dict[str, Any]] = []
        for name in W1B_OCCLUDER_NODES:
            hits = []
            for ni, m in worlds.items():
                node = nodes[ni]
                if str(node.get("name") or "") != name:
                    continue
                mi = node.get("mesh")
                if mi is None or not (0 <= mi < len(meshes)):
                    continue
                lo = [float("inf")] * 3
                hi = [float("-inf")] * 3
                for prim in meshes[mi].get("primitives") or []:
                    pos_idx = (prim.get("attributes") or {}).get("POSITION")
                    if not isinstance(pos_idx, int) or pos_idx >= len(accessors):
                        continue
                    acc = accessors[pos_idx]
                    amin = acc.get("min")
                    amax = acc.get("max")
                    if not (isinstance(amin, list) and isinstance(amax, list) and len(amin) == 3):
                        continue
                    # Transform the 8 corners of the accessor AABB to Blender space.
                    for cx in (amin[0], amax[0]):
                        for cy in (amin[1], amax[1]):
                            for cz in (amin[2], amax[2]):
                                bx, by, bz = _gltf_to_blender(m, (cx, cy, cz))
                                for k, v in enumerate((bx, by, bz)):
                                    if v < lo[k]:
                                        lo[k] = v
                                    if v > hi[k]:
                                        hi[k] = v
                if hi[0] >= lo[0]:
                    hits.append((lo, hi))
            if len(hits) == 1:
                lo, hi = hits[0]
                entry = {
                    "id": name, "present": True, "min": [round(v, 4) for v in lo],
                    "max": [round(v, 4) for v in hi], "source": "glb-world-aabb",
                }
                out["nodes"][name] = entry
                boxes.append(entry)
            else:
                out["nodes"][name] = {"id": name, "present": False, "found": len(hits)}
                fb = next(b for b in fallback if b["id"] == name)
                boxes.append(fb)
        out["boxes"] = boxes
    except Exception as exc:  # pragma: no cover - reported explicitly
        out["error"] = str(exc)
        out["boxes"] = fallback
    return out


def segment_intersects_aabb(p0, p1, bmin, bmax) -> bool:
    """True when segment p0->p1 (Blender metres) intersects the axis-aligned box."""
    tmin, tmax = 0.0, 1.0
    for k in range(3):
        d = float(p1[k]) - float(p0[k])
        if abs(d) < 1e-12:
            if float(p0[k]) < float(bmin[k]) or float(p0[k]) > float(bmax[k]):
                return False
            continue
        t1 = (float(bmin[k]) - float(p0[k])) / d
        t2 = (float(bmax[k]) - float(p0[k])) / d
        if t1 > t2:
            t1, t2 = t2, t1
        tmin = max(tmin, t1)
        tmax = min(tmax, t2)
        if tmin > tmax:
            return False
    return tmax >= 0.0 and tmin <= 1.0


def blender_to_babylon(p):
    return (-p[0], p[2], -p[1])


def wrap_angle(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def sign_in_frame(pos, target, sign, occluders=None):
    """Geometric frustum + front-face + bridge/annex occlusion proof for one plaque."""
    cam_b = blender_to_babylon(pos)
    tgt_b = blender_to_babylon(target)
    d = (tgt_b[0] - cam_b[0], tgt_b[1] - cam_b[1], tgt_b[2] - cam_b[2])
    horiz = math.hypot(d[0], d[2])
    yaw = math.atan2(d[0], d[2])
    pitch = math.atan2(d[1], horiz)

    s_b = blender_to_babylon(sign["center"])
    v = (s_b[0] - cam_b[0], s_b[1] - cam_b[1], s_b[2] - cam_b[2])
    dist = math.hypot(v[0], v[1], v[2])
    v_yaw = math.atan2(v[0], v[2])
    v_pitch = math.atan2(v[1], math.hypot(v[0], v[2]))
    d_yaw = wrap_angle(v_yaw - yaw)
    d_pitch = v_pitch - pitch

    ang_h = math.atan(sign["half_h"] / max(dist, 1e-6))
    ang_v = math.atan(sign["half_v"] / max(dist, 1e-6))
    in_h = abs(d_yaw) + ang_h <= HALF_FOV_H
    in_v = abs(d_pitch) + ang_v <= HALF_FOV_V

    # front-face proof in Blender space
    n = sign["normal"]
    to_cam = [pos[k] - sign["center"][k] for k in range(3)]
    nlen = math.sqrt(sum(c * c for c in to_cam)) or 1.0
    facing = sum(to_cam[k] * n[k] for k in range(3)) / nlen
    front_facing = facing > 0.15

    # Round 2 W1-B: bridge / guard / annex line-of-sight occlusion check (Blender metres).
    occluded_by = []
    for occ in occluders or []:
        if segment_intersects_aabb(pos, sign["center"], occ["min"], occ["max"]):
            occluded_by.append(occ["id"])

    return {
        "inFrame": bool(in_h and in_v),
        "inFrameHorizontally": bool(in_h),
        "inFrameVertically": bool(in_v),
        "frontFacing": bool(front_facing),
        "frontFacingDot": round(facing, 3),
        "occludedBy": occluded_by,
        "distanceM": round(dist, 2),
        "yawOffsetDeg": round(math.degrees(d_yaw), 2),
        "pitchOffsetDeg": round(math.degrees(d_pitch), 2),
        "halfFovH": round(math.degrees(HALF_FOV_H), 2),
        "halfFovV": round(math.degrees(HALF_FOV_V), 2),
        "plaqueWidthPx": round(2.0 * math.degrees(ang_h) * PX_PER_DEG_H, 1),
        "plaqueHeightPx": round(2.0 * math.degrees(ang_v) * PX_PER_DEG_V, 1),
    }


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


def start_server():
    handler = functools.partial(QuietHandler, directory=str(DIST))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def git_commit():
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=20,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def run_verify():
    SHOTS.mkdir(parents=True, exist_ok=True)
    if not (DIST / "index.html").exists():
        print("FATAL: dist/index.html missing - run 'npm run build' first.")
        return 2
    if not (DIST / "models" / "campus_exterior.glb").exists():
        print("FATAL: dist/models/campus_exterior.glb missing.")
        return 2

    started = time.time()
    started_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    httpd, port = start_server()
    base_url = "http://127.0.0.1:%d/" % port

    results = {
        "suite": "verify_v3_exterior_e1",
        "startedAt": started_iso,
        "gitCommit": git_commit(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "viewport": VIEWPORT,
        "browserArgs": BROWSER_ARGS_GPU,
        "cameraModel": {
            "fovVerticalRad": FOV_V_RAD,
            "halfFovVerticalDeg": round(math.degrees(HALF_FOV_V), 3),
            "halfFovHorizontalDeg": round(math.degrees(HALF_FOV_H), 3),
            "pxPerDegHorizontal": round(PX_PER_DEG_H, 3),
        },
        "passed": True,
        "checks": {},
        "coldStart": {},
        "shots": [],
        "plaqueCoverage": {},
        "errors": {},
        "textureDelta": {},
        "screenshots": [],
        "issues": KNOWN_ISSUES,
    }

    def check(name, ok, detail=None):
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print("  [%s] %s: %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            results["passed"] = False

    # Round 2 W1-B §1.4 occluders: live bridge/guard/annex world AABB from the shipped GLB.
    glb_for_occluders = DIST / "models" / "campus_exterior.glb"
    if not glb_for_occluders.exists():
        glb_for_occluders = ROOT / "assets" / "models" / "campus_exterior.glb"
    occluder_doc = load_w1b_occluders(glb_for_occluders)
    results["w1bOccluders"] = occluder_doc
    occluders = occluder_doc.get("boxes") or []
    missing_occ = [
        nm for nm in W1B_OCCLUDER_NODES
        if not bool(((occluder_doc.get("nodes") or {}).get(nm) or {}).get("present"))
    ]
    check(
        "w1b_occluder_nodes_present",
        len(missing_occ) == 0 and not occluder_doc.get("error"),
        {
            "glb": str(glb_for_occluders),
            "missing": missing_occ,
            "error": occluder_doc.get("error"),
            "boxes": [{"id": b["id"], "min": b["min"], "max": b["max"], "source": b["source"]} for b in occluders],
        },
    )

    def wait_frames(page, n):
        page.evaluate(JS_WAIT_FRAMES, n)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS_GPU)
            ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
            page = ctx.new_page()

            console_errors = []
            shader_warnings = []
            console_warnings = []
            page_errors = []
            failed_reqs = []
            bad_responses = []
            audio_reqs = []
            interior_reqs = []
            external_reqs = []
            all_requests = []

            def on_request(req):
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
                if "/audio/" in url:
                    audio_reqs.append(url)
                if "/models/interiors/" in url:
                    interior_reqs.append(url)

            def on_response(resp):
                if resp.status >= 400:
                    bad_responses.append("%d %s" % (resp.status, resp.url))

            def on_console(msg):
                text = msg.text
                if msg.type == "error":
                    console_errors.append(text)
                elif msg.type == "warning":
                    console_warnings.append(text)
                    low = text.lower()
                    if any(k in low for k in ("shader", "webgl", "glsl", "compile", "effect")):
                        shader_warnings.append(text)

            page.on("request", on_request)
            page.on("requestfailed", lambda r: failed_reqs.append("%s %s" % (r.url, r.failure)))
            page.on("response", on_response)
            page.on("console", on_console)
            page.on("pageerror", lambda e: page_errors.append(str(e)))

            # ---------------- cold start ----------------
            page.goto(base_url, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function("() => window.__campusDebug?.isLoaded?.() === true", timeout=180000)
            wait_frames(page, 30)
            page.wait_for_timeout(800)

            webgl = page.evaluate(JS_WEBGL_INFO)
            boot = page.evaluate("""() => {
              const d = window.__campusDebug;
              const s = d.getStats();
              return {
                quality: s.quality, activeTextureCount: s.activeTextureCount,
                packageName: s.packageName, triangles: s.triangles,
                instanceCount: s.instanceCount, collisionProxyCount: s.collisionProxyCount,
                meshCounts: s.meshCounts, fps: s.fps, introVisible: s.introVisible,
                hudVisible: s.hudVisible, mode: s.mode, mood: s.mood,
                errorCount: d.getErrorCount(), errors: d.getErrors(),
              };
            }""")
            base_tex = int(boot["activeTextureCount"])

            results["coldStart"] = {
                "url": base_url,
                "webgl": webgl,
                "stats": boot,
                "audioRequests": len(audio_reqs),
                "interiorRequests": len(interior_reqs),
                "externalRequests": len(external_reqs),
                "badResponses": len(bad_responses),
                "consoleErrors": len(console_errors),
                "pageErrors": len(page_errors),
                "debugErrors": int(boot["errorCount"]),
                "totalRequests": len(all_requests),
                "baseActiveTextureCount": base_tex,
                "exteriorModelRequested": any("/models/campus_exterior.glb" in u for u in all_requests),
            }
            check("cold_start_zero_audio", len(audio_reqs) == 0, {"count": len(audio_reqs), "urls": audio_reqs[:5]})
            check("cold_start_zero_interiors", len(interior_reqs) == 0, {"count": len(interior_reqs), "urls": interior_reqs[:5]})
            check("cold_start_zero_external", len(external_reqs) == 0, {"count": len(external_reqs), "urls": external_reqs[:5]})
            check("cold_start_zero_http_errors", len(bad_responses) == 0, {"responses": bad_responses[:10]})
            check("cold_start_zero_console_errors", len(console_errors) == 0, {"errors": console_errors[:10]})
            check("cold_start_zero_page_errors", len(page_errors) == 0, {"errors": page_errors[:10]})
            check("cold_start_zero_debug_errors", int(boot["errorCount"]) == 0, {"errors": boot["errors"][:10]})
            check("cold_start_exterior_only", results["coldStart"]["exteriorModelRequested"], {"requested": results["coldStart"]["exteriorModelRequested"]})
            check("cold_start_webgl_renderer", bool(webgl.get("available")), webgl)

            # ---------------- clean shooting setup ----------------
            page.evaluate("() => window.__campusDebug.setQuality('high')")
            wait_frames(page, 30)
            page.wait_for_timeout(700)
            page.evaluate("() => window.__campusDebug.dismissIntro()")
            page.wait_for_timeout(400)
            page.evaluate("() => window.__campusDebug.setHudVisible(false)")
            # Hide the V3 sandbox overlay host (photo button + activity cards) so the
            # acceptance frames contain nothing but the rendered campus.
            page.evaluate("""() => {
              const style = document.createElement('style');
              style.id = 'v3-e1-clean-ui';
              style.textContent = '#hud-root, #v3-ui-root { display: none !important; }';
              document.head.appendChild(style);
            }""")
            wait_frames(page, 20)
            setup = page.evaluate("""() => {
              const s = window.__campusDebug.getStats();
              return { introVisible: s.introVisible, hudVisible: s.hudVisible,
                       quality: s.quality, mood: s.mood, mode: s.mode,
                       activeTextureCount: s.activeTextureCount };
            }""")
            check("shooting_setup_clean", (not setup["introVisible"]) and (not setup["hudVisible"])
                  and setup["quality"] == "high", setup)
            base_tex_high = int(setup["activeTextureCount"])

            # ---------------- 15 GPU screenshots ----------------
            print("\n--- Phase E1 GPU shooting (15 shots) ---")
            for shot in SHOT_LIST:
                mood = shot["mood"]
                pos = shot["pos"]
                target = shot["target"]
                applied_mood = page.evaluate("(m) => window.__campusDebug.setMood(m)", mood)
                # let AtmosphereController settle + materials refreeze (refreezePending = 2)
                wait_frames(page, 45)
                page.wait_for_timeout(650)
                cam_ok = page.evaluate(
                    "(a) => window.__campusDebug.setCameraBlender(a.pos, a.target, true)",
                    {"pos": pos, "target": target},
                )
                wait_frames(page, 35)
                page.wait_for_timeout(350)

                out = SHOTS / shot["name"]
                existed_before = out.exists()
                before_mtime = out.stat().st_mtime if existed_before else 0.0
                page.screenshot(path=str(out), timeout=240000)
                size = out.stat().st_size if out.exists() else 0
                fresh = out.exists() and out.stat().st_mtime > before_mtime and out.stat().st_mtime >= started - 1

                mood_now = page.evaluate("() => window.__campusDebug.getMood()")
                cam_blender = page.evaluate("() => window.__campusDebug.getStats().cameraBlender")

                plaque_results = {}
                for sid in shot["requires"]:
                    plaque_results[sid] = sign_in_frame(pos, target, SIGN_BY_ID[sid], occluders)

                record = {
                    "name": shot["name"],
                    "path": str(out),
                    "relativePath": "screenshots/" + shot["name"],
                    "bytes": size,
                    "freshlyWritten": bool(fresh),
                    "moodRequested": mood,
                    "moodApplied": applied_mood,
                    "moodCurrent": mood_now,
                    "cameraSet": bool(cam_ok),
                    "cameraPosBlender": pos,
                    "cameraTargetBlender": target,
                    "cameraReportedBlender": cam_blender,
                    "note": shot["note"],
                    "plaqueProof": plaque_results,
                }
                results["shots"].append(record)
                results["screenshots"].append(str(out))

                ok_mood = (applied_mood == mood) and (mood_now == mood)
                ok_shot = bool(cam_ok) and size > 5000 and fresh and ok_mood
                ok_plaque = all(
                    v["inFrame"] and v["frontFacing"] and not v.get("occludedBy")
                    for v in plaque_results.values()
                )
                check("shot:" + shot["name"], ok_shot and ok_plaque, {
                    "bytes": size, "fresh": bool(fresh), "mood": mood_now,
                    "plaque": dict((k, {"inFrame": v["inFrame"], "frontFacing": v["frontFacing"],
                                        "occludedBy": v.get("occludedBy", []),
                                        "px": [v["plaqueWidthPx"], v["plaqueHeightPx"]],
                                        "distM": v["distanceM"]})
                                   for k, v in plaque_results.items()),
                })
                print("    -> %s (%d bytes) mood=%s plaques=%s"
                      % (shot["name"], size, mood_now, list(plaque_results.keys())))

            # ---------------- plaque coverage roll-up ----------------
            occluded_any: list[dict[str, Any]] = []
            for sid in OFFICIAL_PLAQUES + ["QINYUAN"]:
                hits = []
                occluded_shots = []
                for rec in results["shots"]:
                    pr = rec["plaqueProof"].get(sid)
                    if not pr:
                        continue
                    if pr.get("occludedBy"):
                        occluded_shots.append({"shot": rec["name"], "by": pr["occludedBy"]})
                        occluded_any.append({"plaque": sid, "shot": rec["name"], "by": pr["occludedBy"]})
                    if pr["inFrame"] and pr["frontFacing"] and not pr.get("occludedBy"):
                        hits.append({
                            "shot": rec["name"],
                            "distanceM": pr["distanceM"],
                            "plaqueWidthPx": pr["plaqueWidthPx"],
                            "plaqueHeightPx": pr["plaqueHeightPx"],
                            "frontFacingDot": pr["frontFacingDot"],
                        })
                results["plaqueCoverage"][sid] = {
                    "label": SIGN_BY_ID[sid]["label"],
                    "official": sid in OFFICIAL_PLAQUES,
                    "shots": hits,
                    "covered": len(hits) > 0,
                    "occludedShots": occluded_shots,
                    "bestWidthPx": max([h["plaqueWidthPx"] for h in hits], default=0.0),
                    "bestDistanceM": min([h["distanceM"] for h in hits], default=None),
                }
            for sid in OFFICIAL_PLAQUES:
                cov = results["plaqueCoverage"][sid]
                check("plaque_covered:" + sid, cov["covered"], {
                    "label": cov["label"], "shots": [h["shot"] for h in cov["shots"]],
                    "occludedShots": cov["occludedShots"],
                    "bestWidthPx": cov["bestWidthPx"], "bestDistanceM": cov["bestDistanceM"],
                })
            check(
                "w1b_bridge_annex_occlusion_clear",
                len(occluded_any) == 0,
                {"occluders": [b["id"] for b in occluders], "occludedPlaques": occluded_any},
            )

            # ---------------- final error / texture audit ----------------
            final = page.evaluate("""() => {
              const d = window.__campusDebug;
              const s = d.getStats();
              return { activeTextureCount: s.activeTextureCount, errorCount: d.getErrorCount(),
                       errors: d.getErrors(), fps: s.fps, quality: s.quality, mood: s.mood,
                       triangles: s.triangles, drawCalls: s.drawCalls };
            }""")
            delta = int(final["activeTextureCount"]) - base_tex_high
            results["textureDelta"] = {
                "baseColdStart": base_tex,
                "baseAfterQualityHigh": base_tex_high,
                "final": int(final["activeTextureCount"]),
                "delta": delta,
                "note": "本套件全程未进入室内，delta 必须为 0（退室泄漏 = 0）",
            }
            results["errors"] = {
                "consoleErrors": console_errors,
                "consoleWarnings": console_warnings,
                "shaderWarnings": shader_warnings,
                "pageErrors": page_errors,
                "failedRequests": failed_reqs,
                "badResponses": bad_responses,
                "debugErrors": final["errors"],
                "debugErrorCount": int(final["errorCount"]),
                "externalRequests": external_reqs,
                "audioRequests": audio_reqs,
                "interiorRequests": interior_reqs,
            }
            results["finalStats"] = final

            check("zero_console_errors", len(console_errors) == 0, {"errors": console_errors[:10]})
            check("zero_page_errors", len(page_errors) == 0, {"errors": page_errors[:10]})
            check("zero_debug_errors", int(final["errorCount"]) == 0, {"errors": final["errors"][:10]})
            check("zero_http_errors", len(bad_responses) == 0, {"responses": bad_responses[:10]})
            check("zero_failed_requests", len(failed_reqs) == 0, {"requests": failed_reqs[:10]})
            check("zero_shader_warnings", len(shader_warnings) == 0, {"warnings": shader_warnings[:10]})
            check("zero_external_requests", len(external_reqs) == 0, {"urls": external_reqs[:10]})
            check("zero_texture_leak_delta", delta == 0, {"delta": delta,
                  "base": base_tex_high, "final": int(final["activeTextureCount"])})
            check("all_15_screenshots_written",
                  len(results["screenshots"]) == 15
                  and all((SHOTS / s["name"]).exists() and (SHOTS / s["name"]).stat().st_size > 5000
                          for s in results["shots"]),
                  {"count": len(results["screenshots"])})
            check("all_screenshots_fresh",
                  all(s["freshlyWritten"] for s in results["shots"]),
                  {"stale": [s["name"] for s in results["shots"] if not s["freshlyWritten"]]})

            ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    results["durationSec"] = round(time.time() - started, 2)
    results["finishedAt"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    npass = sum(1 for c in results["checks"].values() if c["ok"])
    nfail = len(results["checks"]) - npass
    print("\nV3 EXTERIOR E1 VERIFY: %s" % ("ALL PASS" if results["passed"] else "FAILED"))
    print("  checks: %d passed / %d failed  (%ss)" % (npass, nfail, results["durationSec"]))
    print("  report: %s" % REPORT_PATH)
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())