#!/usr/bin/env python3
"""V3 Round-2 W1-B acceptance suite: full exterior (docs/V3_ROUND2_PRECISION_PLAN.md §1.1-§1.4).

Serves the built dist/ bundle over local HTTP, drives it in real-GPU Chromium
(ANGLE D3D11, 1280x720, quality=high) and verifies:

  1. Asset invariants: all seven interior GLBs keep their exact baseline SHA-256
     (7/7); exterior lightmap-excluded raw bytes <= 23 MiB (24,117,248 B) with
     headroom recorded vs W1-A (24,111,904 B) and 444f6b7; source total <= 25 MiB;
     dist Draco-16 <= 12 MiB; exterior expanded tris <= 1,050,000; 8-pack sum
     <= 1,200,000; non-lightmap images <= 162. Also reads the shipped exterior
     GLB to confirm plaque E1 centres (1#-5# 19.370, 7# 9.755, 6#/8# unchanged)
     and the 1# B6_SOUTH_MAIN 4-floor shell / 5-floor west portal geometry.
  2. All four teaching wings B5/B4/B3/B2 (2#-5#, S = -37.75 / -12.75 / 12.25 /
     37.25): west open entry (X 14.2 -> 35.0), south 3-step up/down, full 1F
     corridor X 21.2 <-> 69.5, east link ramp X 68.8 <-> 73.8, plus quick
     west-stairwell 1F -> 2F (Z 4.270) walks on B5, B3 and B2.
  3. 2F continuous east bridge + all six branch bridges (§1.4): 3# 2F east
     opening -> branch -> main bridge south to 1# junction (Z ~5.205) and north
     to 6# junction (Z ~3.636) with slope/continuity checks, side glass railing
     anti-fall, 8# branches Y=19/26 (X 74.6 -> 79.0, Z 4.27 -> ~4.19) with closed
     X=80.0 junction doors, and ground crossings below the bridge (Y=-10.5/19.0)
     that must NOT bleed onto the bridge probe.
  4. Five short basketball courts x ten hoops (§1.3): every hoop from C +-5.40
     facing C +-10.66 -> 10/10 independent scores via shootOptimal() settlement;
     four court-boundary walks (Y -50, -24, +2, +28) with smooth deck and active
     court switching.
  5. 7# NW_COMPLEX elevated terrace (Z 2.725) dual paths + gym stair (§1.2):
     twelve-step grand stairs (X -70, Y 58.2 <-> 64.0, Z 0.925 <-> 2.725, 12
     step-down snaps), alternate east ramp (Y 61.55, X -64.5 <-> -38.8,
     Z 0.900 <-> 2.725), east-edge return stair (X -16.15 north -> -14.35 south,
     Y 71.5 <-> 77.4, Z 2.725 <-> 0.0), gym inclined stair (X -70.5 -> -51.5,
     Y 65.95, Z 2.725 -> 7.175), and primary/secondary door triggers for gym
     (-71.2, 64.8, 2.725) / (-50.833, 65.90, 7.175) and canteen
     (-44, 64.6, 2.725) / (-16.80, 69.65, 2.725) with unified return positions.
  6. 8# west double glass door steps (78.5,19,0.02 -> 80.0,19,0.30) + auditorium
     trigger + closed door face at X=80.45; 5# east annex COLLIDE_ANNEX_B2 blocks
     (88,49), minimap click on (88,49) drops safely at (78.5,49,0.02), Y53..56
     north walkway clear; 1# office door retained; resolveCampusZone checks;
     all 10 check-ins including auditorium_door, nw_complex_door (Z=2.725) and
     lushan_hall reachable outside the 1# glass cube.
  7. Eight high-quality GPU screenshots written ONLY to screenshots/r2_w1b/ and
     bound in report.json["screenshots"].
  8. Zero console/page/debug/HTTP/external errors, cold start 0 interiors /
     0 audio, enter/exit canteen & gym -> activeTextureCount delta === 0; report
     at screenshots/r2_w1b/report.json.

Run (after `npm run build` has produced dist/):
    python -u tests/verify_r2_w1b.py
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import re
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_r2_w1a as w1a  # shared browser harness / autopilot / GLB helpers (W1-A)

DIST = ROOT / "dist"
SHOT_DIR = ROOT / "screenshots" / "r2_w1b"
REPORT_PATH = SHOT_DIR / "report.json"
BASELINE_PATH = ROOT / ".cache" / "campus" / "r2_baseline_sha256.json"
VIEWPORT = {"width": 1280, "height": 720}

INTERIOR_IDS = w1a.INTERIOR_IDS
EXTERIOR_SRC = w1a.EXTERIOR_SRC
EXTERIOR_DIST = w1a.EXTERIOR_DIST
EXTERIOR_SRC_BYTES_LIMIT = w1a.EXTERIOR_SRC_BYTES_LIMIT       # 25 MiB total source cap
EXTERIOR_SRC_RAW_BYTES_LIMIT = w1a.EXTERIOR_SRC_RAW_BYTES_LIMIT  # 23 MiB lightmap-excluded cap
EXTERIOR_DIST_BYTES_LIMIT = w1a.EXTERIOR_DIST_BYTES_LIMIT     # 12 MiB Draco-16 dist cap
EXTERIOR_TRIS_LIMIT = w1a.EXTERIOR_TRIS_LIMIT                 # 1,050,000 exterior tris
EXTERIOR_EIGHT_PACK_TRIS_LIMIT = w1a.EXTERIOR_EIGHT_PACK_TRIS_LIMIT  # 1,200,000 8-pack tris
EXTERIOR_IMAGES_LIMIT = w1a.EXTERIOR_IMAGES_LIMIT             # 162 non-lightmap images
INTERIORS_TRIS_LIMIT = w1a.INTERIORS_TRIS_LIMIT

# Reference snapshots for raw-byte headroom tracking (Contract §4.1 / §4.2).
W1A_SNAPSHOT_RAW_BYTES = 24111904       # W1-A exported greybox source GLB (no lightmap credit)
BASELINE_444F6B7 = dict(w1a.BASELINE_444F6B7)  # pre-W1-A baseline raw bytes 24,114,388

BROWSER_ARGS_GPU = w1a.BROWSER_ARGS_GPU
JS_WAIT_FRAMES = w1a.JS_WAIT_FRAMES
JS_WEBGL_INFO = w1a.JS_WEBGL_INFO
JS_BRIDGE_CHECK = w1a.JS_BRIDGE_CHECK
JS_AUTOPILOT_INSTALL = w1a.JS_AUTOPILOT_INSTALL
CLEAN_UI_JS = """() => {
  if (document.getElementById('r2-w1b-clean-ui')) return;
  const style = document.createElement('style');
  style.id = 'r2-w1b-clean-ui';
  style.textContent = '#hud-root, #v3-ui-root, .campus-transition-veil, .campus-transition-pill { display: none !important; }';
  document.head.appendChild(style);
}"""

PLAYER_RADIUS = w1a.PLAYER_RADIUS
STEP_HEIGHT = w1a.STEP_HEIGHT
STEP_DOWN_MAX = w1a.STEP_DOWN_MAX

# ---------------------------------------------------------------------------
# Round 2 W1-B geometry constants (docs/V3_ROUND2_PRECISION_PLAN.md §1.1-§1.4)
# ---------------------------------------------------------------------------
TEACHING_WINGS: list[dict[str, Any]] = [
    {"key": "b5", "bid": "B5_TEACHING", "label": "2# 麓学楼", "S": -37.75, "zone": "麓学楼（2#）"},
    {"key": "b4", "bid": "B4_TEACHING", "label": "3# 麓问楼", "S": -12.75, "zone": "麓问楼（3#）"},
    {"key": "b3", "bid": "B3_TEACHING", "label": "4# 麓思楼", "S": 12.25, "zone": "麓思楼（4#）"},
    {"key": "b2", "bid": "B2_TEACHING", "label": "5# 麓辨楼", "S": 37.25, "zone": "麓辨楼（5#）"},
]
WING_WEST_ENTRY_START_X = 14.2
WING_WEST_ENTRY_END_X = 35.0
WING_SOUTH_STEP_X = 32.60
WING_CORRIDOR_START_X = 21.2
WING_CORRIDOR_END_X = 69.5
WING_RAMP_START_X = 68.8
WING_RAMP_END_X = 73.8
WING_FLOOR_1F = 0.420
WING_FLOOR_2F = 4.270
WING_HALF_RISE = 1.925
WING_RISE = 1.925 / 12.0
WING_STAIR_WEST_XL = 31.55
WING_STAIR_WEST_XR = 33.65
QUICK_STAIR_WINGS = ("b5", "b3", "b2")

# 2F continuous east bridge + branches (§1.4).
BRIDGE_AXIS_X = 74.60
BRIDGE_X0, BRIDGE_X1 = 72.50, 76.70
BRIDGE_Y0, BRIDGE_Y1 = -54.00, 64.50
BRIDGE_H_SOUTH = 5.300
BRIDGE_H_MID = 4.270
BRIDGE_H_NORTH = 3.550
BRIDGE_Y_SOUTH_KNEE = -41.00       # 5.300 -> 4.270 ramp ends here
BRIDGE_Y_NORTH_KNEE = 54.50        # 4.270 -> 3.550 ramp starts here
BRIDGE_3F_BRANCH_Y = -10.50        # 3# (B4) branch bridge lane = S + 2.25
BRIDGE_1F_JUNCTION_Y = -52.80
BRIDGE_6F_JUNCTION_Y = 63.30
EHALL_BRANCH_X0, EHALL_BRANCH_X1 = 76.70, 80.00
EHALL_BRANCH_H0, EHALL_BRANCH_H1 = 4.270, 4.150
EHALL_BRANCH_YS = (19.0, 26.0)
EHALL_BRANCH_END_X = 79.0
EHALL_JUNCTION_X = 80.0

# Five short basketball courts (§1.3).
COURT_CENTERS = (-63.0, -37.0, -11.0, 15.0, 41.0)
COURT_IDS = {
    -63.0: "bb_south_0",
    -37.0: "bb_south_1",
    -11.0: "bb_center",
    15.0: "bb_north_0",
    41.0: "bb_north_1",
}
COURT_X = -15.2
COURT_FLOOR_Z = 0.944
COURT_RIM_OFFSET = 10.66
COURT_SHOOTER_OFFSET = 5.40
COURT_BOUNDARIES = (-50.0, -24.0, 2.0, 28.0)

# 7# NW_COMPLEX elevated terrace paths (§1.2).
NW_TERRACE_Z = 2.725
NW_SPORTS_Z = 0.925                # grand-stairs bottom datum (sports blue apron)
NW_GRAND_STEP_X = -70.0
NW_GRAND_STEP_START_Y = 58.2
NW_GRAND_STEP_END_Y = 64.0
NW_GRAND_STEP_N = 12
NW_GRAND_STEP_RISE = 0.150
NW_GRAND_STEP_TOP_Z = 0.925 + 12 * 0.150  # 2.725
NW_RAMP_Y = 61.55
NW_RAMP_X_START = -63.6
NW_RAMP_X_END = -38.8
NW_RAMP_Z_LOW = 0.900
NW_RAMP_DESIGN_X0, NW_RAMP_DESIGN_X1 = -62.0, -40.10
NW_RAMP_DESIGN_Z0, NW_RAMP_DESIGN_Z1 = 0.900, 2.725
NW_RETURN_X_W = -16.15             # west run (north-bound leg, upper half)
NW_RETURN_X_E = -14.35             # east run (south-bound leg, lower half)
# Actual generator layout: south landings Y 71.00..72.25 (west half top 2.725, east half
# bottom 0.0), middle flights Y 72.25..76.75, north shared half landing Y 76.75..78.00
# (Z=1.3625). DOWN: west run northbound 2.725->1.3625, east run southbound 1.3625->0.
NW_RETURN_Y_SOUTH = 71.5
NW_RETURN_Y_NORTH = 77.4
NW_RETURN_MID_Z = NW_TERRACE_Z / 2.0
NW_RETURN_RISE = NW_TERRACE_Z / 18.0
NW_GYM_STAIR_Y = 65.95
NW_GYM_STAIR_X_START = -70.5
NW_GYM_STAIR_X_END = -51.5
NW_GYM_STAIR_Z_START = 2.725
NW_GYM_STAIR_FIRST_PLATFORM_Z = 2.865
NW_GYM_STAIR_N = 20
NW_GYM_STAIR_RISE = 4.310 / 20.0
NW_GYM_STAIR_TOP_Z = 7.175

# 8# west door + 5# east annex (§1.2 / §1.4).
EHALL_STEP_XS = (79.20, 79.55, 79.90)
EHALL_STEP_ZS = (0.160, 0.300)
EHALL_DOOR_X = 80.45
EHALL_DOOR_START = [78.5, 19.0, 0.020]
ANNEX_RECT = {"minX": 80.0, "maxX": 96.0, "minY": 45.0, "maxY": 53.0}
ANNEX_SAFE_DROP = (78.5, 49.0, 0.020)
MINIMAP_BOUNDS = {"minX": -117.0, "maxX": 120.0, "minY": -95.0, "maxY": 96.0}

ZONE_NW = "麓行楼（7# 体育馆 / 食堂）"
ZONE_BBALL = "室外篮球场"
ZONE_8 = "麓艺楼（8# 艺术馆 / 报告厅）"

# Door / interior metadata (§2 external table).
RETURN_GYM = [-71.2, 64.1, 2.725]
RETURN_CANTEEN = [-44.0, 64.0, 2.725]
RETURN_AUDITORIUM = [76.0, 19.0, 0.020]

# Eight W1-B GPU screenshots written ONLY to screenshots/r2_w1b/.
R2_W1B_SHOTS: list[dict[str, Any]] = [
    {"name": "r2_w1b_four_wings_overview.png", "pos": [-10.0, -72.0, 34.0],
     "target": [40.0, 8.0, 12.0],
     "ref": "2#–5# 四栋教学楼共型全景：开放 1F 南廊、+0.420 抬升、五层齐平天际线"},
    {"name": "r2_w1b_b6_four_floor_portal.png", "pos": [-6.0, -82.0, 10.0],
     "target": [22.0, -61.0, 13.5],
     "ref": "1# 麓山楼四层重排 + 西框保五层天际线 22.170 + 蓝牌 E1 中心 Z=19.370"},
    {"name": "r2_w1b_nw_grand_stairs.png", "pos": [-70.0, 54.0, 2.55],
     "target": [-70.0, 64.0, 3.25],
     "ref": "P008049 7# 12 级宽大石台阶：顶 .925+.150k、黄边斜墙与上平台"},
    {"name": "r2_w1b_nw_east_gable_return_stair.png", "pos": [2.0, 58.0, 8.0],
     "target": [-15.0, 73.0, 6.0],
     "ref": "7# 东山墙玻璃门 + 3D 蓝牌 Z=9.755 + 东缘折返梯（9+9 级）"},
    {"name": "r2_w1b_basketball_five_courts.png", "pos": [-15.2, -19.0, 150.0],
     "target": [-15.2, -11.0, 0.944],
     "ref": "P003860 五片连续短场（C=-63+26i）× 十篮筐，Z=0.944 连续蓝红带"},
    {"name": "r2_w1b_east_bridge_2f.png", "pos": [74.6, 8.0, 5.87],
     "target": [74.6, 28.0, 5.60],
     "ref": "P006609/P021792 二层连续玻璃护栏东连廊（轴 X=74.60）"},
    {"name": "r2_w1b_ehall_west_double_door.png", "pos": [75.0, 23.0, 1.65],
     "target": [80.4, 19.0, 1.9],
     "ref": "8# 西侧黑框双开玻璃门（面退 X=80.45，底 .300）+ 两级 .350×.140 石阶"},
    {"name": "r2_w1b_annex_b2_north_walkway.png", "pos": [73.0, 39.0, 12.0],
     "target": [88.0, 49.0, 2.0],
     "ref": "P005765 5# 东侧单层附楼（X80..96/Y45..53）+ 北路 Y53–56 通路"},
]

# ---------------------------------------------------------------------------
# Pure geometry helpers
# ---------------------------------------------------------------------------
def bridge_h(y: float) -> float:
    """2F main bridge deck top height: 5.30 (south) -> 4.27 (mid) -> 3.55 (north)."""
    if y <= BRIDGE_Y0:
        return BRIDGE_H_SOUTH
    if y <= BRIDGE_Y_SOUTH_KNEE:
        t = (y - BRIDGE_Y0) / (BRIDGE_Y_SOUTH_KNEE - BRIDGE_Y0)
        return BRIDGE_H_SOUTH + (BRIDGE_H_MID - BRIDGE_H_SOUTH) * t
    if y <= BRIDGE_Y_NORTH_KNEE:
        return BRIDGE_H_MID
    if y <= BRIDGE_Y1:
        t = (y - BRIDGE_Y_NORTH_KNEE) / (BRIDGE_Y1 - BRIDGE_Y_NORTH_KNEE)
        return BRIDGE_H_MID + (BRIDGE_H_NORTH - BRIDGE_H_MID) * t
    return BRIDGE_H_NORTH


def ehall_branch_h(x: float) -> float:
    """8# 2F branch bridge deck: 4.270 at X=76.70 linearly to 4.150 at X=80.00."""
    if x <= EHALL_BRANCH_X0:
        return EHALL_BRANCH_H0
    if x >= EHALL_BRANCH_X1:
        return EHALL_BRANCH_H1
    t = (x - EHALL_BRANCH_X0) / (EHALL_BRANCH_X1 - EHALL_BRANCH_X0)
    return EHALL_BRANCH_H0 + (EHALL_BRANCH_H1 - EHALL_BRANCH_H0) * t


def nw_ramp_h(x: float) -> float:
    """7# alternate east ramp: .900 at X=-62.00 -> 2.725 at X=-40.10 (1:12)."""
    if x <= NW_RAMP_DESIGN_X0:
        return NW_RAMP_DESIGN_Z0
    if x >= NW_RAMP_DESIGN_X1:
        return NW_RAMP_DESIGN_Z1
    t = (x - NW_RAMP_DESIGN_X0) / (NW_RAMP_DESIGN_X1 - NW_RAMP_DESIGN_X0)
    return NW_RAMP_DESIGN_Z0 + (NW_RAMP_DESIGN_Z1 - NW_RAMP_DESIGN_Z0) * t


# ---------------------------------------------------------------------------
# GLB asset helpers (sign / shell world bounds from the shipped exterior GLB)
# ---------------------------------------------------------------------------
def _mat4_identity() -> list[float]:
    return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * 16
    for r in range(4):
        for c in range(4):
            s = 0.0
            for k in range(4):
                s += a[r * 4 + k] * b[k * 4 + c]
            out[r * 4 + c] = s
    return out


def _mat4_from_trs(t: Any, r: Any, s: Any) -> list[float]:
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


def _node_local_matrix(node: dict[str, Any]) -> list[float]:
    if "matrix" in node and len(node["matrix"]) == 16:
        arr = node["matrix"]
        return [float(arr[c * 4 + r]) for r in range(4) for c in range(4)]
    t = node.get("translation") or [0.0, 0.0, 0.0]
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    return _mat4_from_trs(t, r, s)


def _gltf_to_blender(m: list[float], p: tuple[float, float, float]) -> tuple[float, float, float]:
    px, py, pz = float(p[0]), float(p[1]), float(p[2])
    gx = m[0] * px + m[1] * py + m[2] * pz + m[3]
    gy = m[4] * px + m[5] * py + m[6] * pz + m[7]
    gz = m[8] * px + m[9] * py + m[10] * pz + m[11]
    return (gx, -gz, gy)


def glb_plain_node_bounds(glb_path: Path) -> dict[str, dict[str, list[float]]]:
    """World AABB (Blender metres) of plain (non-EXT-instanced) mesh nodes by name."""
    doc, _version, _bytes = w1a.glb_doc(glb_path)
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []
    scenes = doc.get("scenes") or []
    scene = scenes[doc.get("scene", 0)] if scenes else {}
    worlds: dict[int, list[float]] = {}

    def visit(ni: int, parent: list[float]) -> None:
        if ni in worlds or ni < 0 or ni >= len(nodes):
            return
        m = _mat4_mul(parent, _node_local_matrix(nodes[ni]))
        worlds[ni] = m
        for ch in nodes[ni].get("children") or []:
            visit(ch, m)

    for root in scene.get("nodes") or []:
        visit(root, _mat4_identity())

    out: dict[str, dict[str, list[float]]] = {}
    for ni, m in worlds.items():
        node = nodes[ni]
        name = str(node.get("name") or "")
        mi = node.get("mesh")
        if not name or mi is None or not (0 <= mi < len(meshes)):
            continue
        if isinstance((node.get("extensions") or {}).get("EXT_mesh_gpu_instancing"), dict):
            continue
        lo = [float("inf")] * 3
        hi = [float("-inf")] * 3
        for prim in meshes[mi].get("primitives") or []:
            pos_idx = (prim.get("attributes") or {}).get("POSITION")
            if not isinstance(pos_idx, int) or pos_idx >= len(accessors):
                continue
            acc = accessors[pos_idx]
            amin, amax = acc.get("min"), acc.get("max")
            if not (isinstance(amin, list) and isinstance(amax, list) and len(amin) == 3):
                continue
            for cx in (amin[0], amax[0]):
                for cy in (amin[1], amax[1]):
                    for cz in (amin[2], amax[2]):
                        bx, by, bz = _gltf_to_blender(m, (cx, cy, cz))
                        for k, v in enumerate((bx, by, bz)):
                            if v < lo[k]:
                                lo[k] = v
                            if v > hi[k]:
                                hi[k] = v
        if hi[0] < lo[0]:
            continue
        if name in out:
            prev = out[name]
            out[name] = {
                "min": [min(prev["min"][k], lo[k]) for k in range(3)],
                "max": [max(prev["max"][k], hi[k]) for k in range(3)],
            }
        else:
            out[name] = {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]}
    return out


# ---------------------------------------------------------------------------
# Walk analyses (pure functions over per-frame autopilot samples)
# ---------------------------------------------------------------------------
def analyze_west_entry(samples: list[dict[str, Any]], lane_y: float, direction: str) -> dict[str, Any]:
    on_building = w1a.lane_samples(samples, lambda x, y, z: x >= 14.9)
    probe_missing_building = [s for s in on_building if not s.get("probeMesh")]
    flat_out = w1a.lane_samples(samples, lambda x, y, z: x <= 14.75)
    on_top = w1a.lane_samples(samples, lambda x, y, z: x >= 20.2)
    ramp = w1a.lane_samples(samples, lambda x, y, z: 15.2 <= x <= 19.6)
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


def analyze_south_steps(samples: list[dict[str, Any]], S: float, direction: str) -> dict[str, Any]:
    below_cut = w1a.lane_samples(samples, lambda x, y, z: y <= S - 3.45)
    structure = w1a.lane_samples(samples, lambda x, y, z: S - 3.30 <= y <= S + 2.45)
    probe_missing_struct = [s for s in structure if not s.get("probeMesh")]
    step_zone = w1a.lane_samples(samples, lambda x, y, z: S - 3.30 <= y <= S - 1.15)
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
    lane_dev = [abs(float(s["x"]) - WING_SOUTH_STEP_X) for s in samples]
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


def analyze_corridor(samples: list[dict[str, Any]], lane_y: float, direction: str) -> dict[str, Any]:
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
        "laneDeviationMax": round(max((abs(y - lane_y) for y in ys), default=0.0), 4),
        "xCoverage": [round(min(xs), 3), round(max(xs), 3)] if xs else None,
        "maxBackwardStepM": round(max_back, 4),
        "zOutOfBand": [
            {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"]}
            for s in samples if not (0.40 <= float(s["z"]) <= 0.44)
        ][:8],
        "zOutOfBandCount": sum(1 for z in zs if not (0.40 <= z <= 0.44)),
    }


EAST_RAMP_X0 = 70.0
EAST_RAMP_X1 = 72.5
EAST_RAMP_Z0 = 0.420
EAST_RAMP_Z1 = 0.020
EAST_RAMP_SLOPE = (EAST_RAMP_Z0 - EAST_RAMP_Z1) / (EAST_RAMP_X1 - EAST_RAMP_X0)
EAST_RAMP_LOW_TOL = 0.036


def analyze_east_ramp(samples: list[dict[str, Any]], lane_y: float, direction: str) -> dict[str, Any]:
    ramp = w1a.lane_samples(samples, lambda x, y, z: EAST_RAMP_X0 + 0.05 <= x <= EAST_RAMP_X1 - 0.02)
    ramp_only = w1a.lane_samples(samples, lambda x, y, z: EAST_RAMP_X0 + 0.05 <= x <= EAST_RAMP_X1 - 0.25)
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
    high = w1a.lane_samples(samples, lambda x, y, z: x <= EAST_RAMP_X0 + 0.15)
    low = w1a.lane_samples(samples, lambda x, y, z: x >= EAST_RAMP_X1 - 0.15)
    high_z = [float(s["z"]) for s in high]
    low_z = [float(s["z"]) for s in low]
    lane_dev = [abs(float(s["y"]) - lane_y) for s in samples]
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


def analyze_step_run(
    samples: list[dict[str, Any]],
    expected_levels: list[float],
    start_z: float,
    end_z: float,
    allowed_extra: tuple[float, ...] = (),
    level_tol: float = 0.022,
    allowed_tol: float = 0.026,
    zone_pred: Any = None,
) -> dict[str, Any]:
    """Generic step-flight analysis: every tread level hit, no unexpected heights."""
    hits = w1a.level_hits(samples, expected_levels, level_tol)
    allowed = sorted(set([start_z, end_z] + list(allowed_extra) + list(expected_levels)))
    zone_samples = samples if zone_pred is None else [s for s in samples if zone_pred(float(s["x"]), float(s["y"]), float(s["z"]))]
    unexpected = [
        {"f": s.get("f"), "x": s["x"], "y": s["y"], "z": s["z"]}
        for s in zone_samples
        if min(abs(float(s["z"]) - a) for a in allowed) > allowed_tol
    ]
    zs = [float(s["z"]) for s in samples]
    z_first = zs[0] if zs else None
    z_last = zs[-1] if zs else None
    vertical_travel = abs(z_last - z_first) if (z_first is not None and z_last is not None) else 0.0
    expected_travel = abs(end_z - start_z)
    return {
        "samples": len(samples),
        "levelsExpected": len(expected_levels),
        "levelsHit": sum(1 for h in hits if h),
        "missingLevels": [
            {"index": k + 1, "z": round(expected_levels[k], 4)}
            for k, h in enumerate(hits) if not h
        ],
        "unexpectedHeights": unexpected[:8],
        "unexpectedHeightCount": len(unexpected),
        "zFirst": z_first,
        "zLast": z_last,
        "verticalTravelM": round(vertical_travel, 4),
        "expectedVerticalTravelM": round(expected_travel, 4),
        "minZ": round(min(zs), 4) if zs else None,
        "maxZ": round(max(zs), 4) if zs else None,
        "groundedAll": len(samples) > 0 and all(bool(s.get("grounded")) for s in samples),
        "probeAll": len(samples) > 0 and all(bool(s.get("probeMesh")) for s in samples),
        "probeMeshes": sorted({str(s.get("probeMesh")) for s in samples if s.get("probeMesh")}),
    }


def build_half_stair_up_path(xl: float, xr: float, S: float) -> list[dict[str, Any]]:
    return [
        {"x": xl, "y": S + 5.15, "tol": 0.24, "label": "1f_landing",
         "expectZ": WING_FLOOR_1F, "kind": "flat", "floor": 0},
        {"x": xl, "y": S + 11.55, "tol": 0.24, "label": "f0_half_landing_L",
         "expectZ": WING_FLOOR_1F + WING_HALF_RISE, "kind": "left_flight", "floor": 0},
        {"x": xr, "y": S + 11.55, "tol": 0.24, "label": "f0_half_landing_R",
         "expectZ": WING_FLOOR_1F + WING_HALF_RISE, "kind": "flat", "floor": 0},
        {"x": xr, "y": S + 5.15, "tol": 0.24, "label": "floor1_landing_R",
         "expectZ": WING_FLOOR_2F, "kind": "right_flight", "floor": 0},
        {"x": xl, "y": S + 5.15, "tol": 0.24, "label": "floor1_landing_L",
         "expectZ": WING_FLOOR_2F, "kind": "flat", "floor": 1},
        {"x": xl, "y": S + 2.25, "tol": 0.22, "label": "2f_corridor",
         "expectZ": WING_FLOOR_2F, "kind": "flat", "floor": 1},
        {"x": 45.0, "y": S + 2.25, "tol": 0.22, "label": "2f_corridor_east",
         "expectZ": WING_FLOOR_2F, "kind": "flat", "floor": 1},
    ]


# ---------------------------------------------------------------------------
# Main suite
# ---------------------------------------------------------------------------
def run_verify() -> int:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    started_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    results: dict[str, Any] = {
        "suite": "verify_r2_w1b",
        "contract": "docs/V3_ROUND2_PRECISION_PLAN.md §1.1-§1.4 / §4.4 item 4",
        "startedAt": started_iso,
        "gitCommit": w1a.git_commit(),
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
        "teachingWings": {},
        "bridge": {},
        "basketball": {},
        "nwComplex": {},
        "ehallDoor": {},
        "annex": {},
        "zones": {},
        "checkins": {},
        "doors": {},
        "screenshots": [],
        "textureDelta": {},
        "errors": {},
    }

    def check(name: str, ok: bool, detail: Any = None) -> bool:
        results["checks"][name] = {"ok": bool(ok), "detail": detail}
        print("  [%s] %s: %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            results["passed"] = False
        return bool(ok)

    # =====================================================================
    # 1. Asset invariants (offline)
    # =====================================================================
    print("\n--- 1. Asset invariants: 7 interiors SHA-256 + exterior budgets + W1-B node bounds ---")
    assets_report: dict[str, Any] = {
        "interiors": {}, "exterior": {}, "glbNodeBounds": {}, "baselinePath": str(BASELINE_PATH),
    }
    results["assets"] = assets_report
    if not BASELINE_PATH.exists():
        check("asset:baseline_sha_file_exists", False, {"path": str(BASELINE_PATH)})
    else:
        baseline = w1a.load_baseline()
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
            actual_sha = w1a.sha256_file(path)
            stats = w1a.glb_stats(path)
            interiors_tris_total += stats["trianglesExpanded"]
            entry.update({
                "exists": True,
                "bytes": stats["bytes"],
                "sha256": actual_sha,
                "trianglesExpanded": stats["trianglesExpanded"],
                "images": stats["images"],
                "matchesBaseline": bool(
                    base and actual_sha == base.get("sha256") and stats["bytes"] == base.get("bytes")
                ),
            })
            assets_report["interiors"][iid] = entry
            ok = bool(base and actual_sha == base.get("sha256") and stats["bytes"] == base.get("bytes"))
            if not ok:
                interiors_ok = False
            check("asset:interior_sha_unchanged:%s" % iid, ok, {
                "sha256": actual_sha,
                "baselineSha256": base.get("sha256") if base else None,
                "bytes": stats["bytes"],
                "baselineBytes": base.get("bytes") if base else None,
            })
        assets_report["interiorsTotalTriangles"] = interiors_tris_total
        assets_report["interiorsAllUnchanged"] = interiors_ok
        check("asset:interiors_all_7_sha_unchanged", interiors_ok, {
            "unchanged": sum(1 for v in assets_report["interiors"].values() if v.get("matchesBaseline")),
            "total": len(INTERIOR_IDS),
        })
        check("asset:interiors_total_tris_budget", interiors_tris_total <= INTERIORS_TRIS_LIMIT, {
            "triangles": interiors_tris_total, "limit": INTERIORS_TRIS_LIMIT,
        })

        base_ext = baseline.get("campus_exterior.glb")
        ext_entry: dict[str, Any] = {"baseline": base_ext}
        assets_report["exterior"] = ext_entry
        for label, path in (("source", EXTERIOR_SRC), ("dist", EXTERIOR_DIST)):
            sub: dict[str, Any] = {"path": str(path)}
            if not path.exists():
                sub["exists"] = False
                ext_entry[label] = sub
                check("asset:exterior_%s_exists" % label, False, sub)
                continue
            st = w1a.glb_stats(path)
            sub.update({"exists": True, **st})
            ext_entry[label] = sub
            check("asset:exterior_%s_exists" % label, True, {
                "bytes": st["bytes"], "trianglesExpanded": st["trianglesExpanded"],
                "images": st["images"], "sha256": st["sha256"],
            })
        src = ext_entry.get("source", {})
        dist = ext_entry.get("dist", {})
        if src.get("exists"):
            raw_bytes = int(src.get("rawBytes", src["bytes"]))
            lm_bytes = int(src.get("lightmapBytes", 0))
            headroom_cap = EXTERIOR_SRC_RAW_BYTES_LIMIT - raw_bytes
            headroom_vs_w1a = W1A_SNAPSHOT_RAW_BYTES + (EXTERIOR_SRC_RAW_BYTES_LIMIT - W1A_SNAPSHOT_RAW_BYTES) - raw_bytes
            ext_entry.update({
                "sourceDeltaBytesVsBaseline": src["bytes"] - base_ext["bytes"] if base_ext else None,
                "sourceShaChanged": bool(base_ext and src["sha256"] != base_ext.get("sha256")),
                "sourceRawHeadroomBytes": headroom_cap,
                "sourceRawHeadroomVsW1AHeadroomBytes": headroom_vs_w1a,
                "sourceRawDeltaVsW1ABytes": raw_bytes - W1A_SNAPSHOT_RAW_BYTES,
                "sourceRawDeltaVs444f6b7Bytes": raw_bytes - int(BASELINE_444F6B7["rawBytes"]),
            })
            check("asset:exterior_source_bytes_budget_25mib", src["bytes"] <= EXTERIOR_SRC_BYTES_LIMIT, {
                "bytes": src["bytes"], "limit": EXTERIOR_SRC_BYTES_LIMIT,
                "lightmapBytes": lm_bytes, "rawBytes": raw_bytes,
            })
            check("asset:exterior_source_raw_bytes_23mib", raw_bytes <= EXTERIOR_SRC_RAW_BYTES_LIMIT, {
                "bytes": src["bytes"], "lightmapBytes": lm_bytes, "rawBytes": raw_bytes,
                "limit": EXTERIOR_SRC_RAW_BYTES_LIMIT, "headroomBytes": headroom_cap,
                "w1aSnapshotRawBytes": W1A_SNAPSHOT_RAW_BYTES,
                "deltaVsW1A": raw_bytes - W1A_SNAPSHOT_RAW_BYTES,
                "headroomVsW1AHeadroom": headroom_vs_w1a,
                "baseline444f6b7RawBytes": int(BASELINE_444F6B7["rawBytes"]),
                "deltaVs444f6b7RawBytes": raw_bytes - int(BASELINE_444F6B7["rawBytes"]),
            })
            check("asset:exterior_source_tris_budget", src["trianglesExpanded"] <= EXTERIOR_TRIS_LIMIT, {
                "triangles": src["trianglesExpanded"], "limit": EXTERIOR_TRIS_LIMIT,
            })
            eight_pack_tris = int(src["trianglesExpanded"]) + int(interiors_tris_total)
            ext_entry["eightPackTriangles"] = eight_pack_tris
            check("asset:eight_pack_total_tris_budget", eight_pack_tris <= EXTERIOR_EIGHT_PACK_TRIS_LIMIT, {
                "eightPackTriangles": eight_pack_tris,
                "exteriorTriangles": src["trianglesExpanded"],
                "interiorsTriangles": interiors_tris_total,
                "limit": EXTERIOR_EIGHT_PACK_TRIS_LIMIT,
            })
            check("asset:exterior_source_non_lightmap_images_budget",
                  int(src.get("nonLmImages", src["images"])) <= EXTERIOR_IMAGES_LIMIT, {
                      "nonLmImages": src.get("nonLmImages"), "images": src["images"],
                      "lightmapImages": src.get("lightmapImages"), "limit": EXTERIOR_IMAGES_LIMIT,
                  })
        if dist.get("exists"):
            check("asset:exterior_dist_bytes_budget_12mib", dist["bytes"] <= EXTERIOR_DIST_BYTES_LIMIT, {
                "bytes": dist["bytes"], "limit": EXTERIOR_DIST_BYTES_LIMIT,
            })
            check("asset:exterior_dist_tris_budget", dist["trianglesExpanded"] <= EXTERIOR_TRIS_LIMIT, {
                "triangles": dist["trianglesExpanded"], "limit": EXTERIOR_TRIS_LIMIT,
            })
            check("asset:exterior_dist_images_budget", dist["images"] <= EXTERIOR_IMAGES_LIMIT, {
                "images": dist["images"], "limit": EXTERIOR_IMAGES_LIMIT,
            })
            check("asset:exterior_dist_non_lightmap_images_budget",
                  int(dist.get("nonLmImages", dist["images"])) <= EXTERIOR_IMAGES_LIMIT, {
                      "nonLmImages": dist.get("nonLmImages"), "images": dist["images"],
                      "limit": EXTERIOR_IMAGES_LIMIT,
                  })
        if src.get("exists") and dist.get("exists"):
            ext_entry["distVsSource"] = {
                "bytesDelta": dist["bytes"] - src["bytes"],
                "trianglesDelta": dist["trianglesExpanded"] - src["trianglesExpanded"],
                "imagesDelta": dist["images"] - src["images"],
                "sourceBytes": src["bytes"],
                "distBytes": dist["bytes"],
            }

        # ---- W1-B exterior GLB world bounds: plaque E1 centres + 1# 4-floor shell/portal ----
        if EXTERIOR_SRC.exists():
            try:
                bounds = glb_plain_node_bounds(EXTERIOR_SRC)
                assets_report["glbNodeBounds"] = bounds
                expected_sign_z = {
                    "DECOR_B6_SOUTH_MAIN_SIGN": 19.370,
                    "DECOR_B5_TEACHING_SIGN": 19.370,
                    "DECOR_B4_TEACHING_SIGN": 19.370,
                    "DECOR_B3_TEACHING_SIGN": 19.370,
                    "DECOR_B2_TEACHING_SIGN": 19.370,
                    "DECOR_B1_NORTH_LONG_SIGN": 18.780,
                    "DECOR_NW_COMPLEX_SIGN": 9.755,
                    "DECOR_E_HALL_SIGN": 10.180,
                }
                sign_ok = True
                sign_details: dict[str, Any] = {}
                for node_name, exp_z in expected_sign_z.items():
                    bb = bounds.get(node_name)
                    if bb is None:
                        sign_ok = False
                        sign_details[node_name] = {"present": False}
                        continue
                    cz = 0.5 * (bb["min"][2] + bb["max"][2])
                    ok_z = abs(cz - exp_z) <= 0.06
                    if not ok_z:
                        sign_ok = False
                    sign_details[node_name] = {
                        "present": True,
                        "centerZ": round(cz, 4),
                        "expectedZ": exp_z,
                        "deltaZ": round(cz - exp_z, 4),
                        "ok": ok_z,
                    }
                check("asset:sign_e1_centers_w1b", sign_ok, sign_details)

                shell = bounds.get("COLLIDE_B6_SOUTH_MAIN_SHELL")
                portal = bounds.get("COLLIDE_B6_SOUTH_MAIN_PORTAL")
                if shell is not None and portal is not None:
                    shell_max_z = float(shell["max"][2])
                    portal_max_z = float(portal["max"][2])
                    portal_min_x = float(portal["min"][0])
                    portal_max_x = float(portal["max"][0])
                    b6_detail = {
                        "shellMin": shell["min"], "shellMax": shell["max"],
                        "portalMin": portal["min"], "portalMax": portal["max"],
                        # 4 usable storeys: roof 16.25 / parapet 17.40 / rooftop penthouses ~19.26
                        "shellMaxZFloors4": 17.2 <= shell_max_z <= 20.0,
                        # west brick U-portal frame stays at the 5-storey skyline top 22.170
                        "portalFrameTopSkyline": 21.7 <= portal_max_z <= 23.2,
                        "portalSpanX20_4_to_34_5": (
                            20.1 <= portal_min_x <= 20.8 and 34.0 <= portal_max_x <= 34.9
                        ),
                        "roofWellBelowWestFrame": shell_max_z <= portal_max_z - 2.0,
                    }
                    ext_entry["b6FourFloorGeometry"] = b6_detail
                    check(
                        "asset:b6_south_main_4_floor_shell_with_5_floor_west_portal",
                        bool(b6_detail["shellMaxZFloors4"] and b6_detail["portalFrameTopSkyline"]
                             and b6_detail["portalSpanX20_4_to_34_5"]
                             and b6_detail["roofWellBelowWestFrame"]),
                        b6_detail,
                    )
                else:
                    check("asset:b6_south_main_4_floor_shell_with_5_floor_west_portal", False, {
                        "shellPresent": shell is not None, "portalPresent": portal is not None,
                    })
            except Exception as exc:  # pragma: no cover
                check("asset:glb_plain_node_bounds_computed", False, {"error": str(exc)})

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

    httpd, port = w1a.start_server()
    base_url = "http://127.0.0.1:%d/" % port
    results["server"] = {"url": base_url, "port": port, "root": str(DIST)}

    def wait_frames(page: Any, n: int) -> None:
        page.evaluate(JS_WAIT_FRAMES, n)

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
                lastGroundedMesh: ps ? ps.lastGroundedMesh : null,
                mode: s.mode, perspective: s.perspective, flying: Boolean(s.flying),
                active: d.getActiveInterior(), packageName: s.packageName,
                loadState: d.getInteriorLoadState(),
                activeTextureCount: s.activeTextureCount,
                quality: s.quality, mood: s.mood, paused: s.paused,
                zone: s.zone, minimapOpen: s.minimapOpen,
              };
            }"""
        )

    def teleport(page: Any, pos: list[float], yaw_deg: float, frames: int = 6) -> dict[str, Any]:
        page.evaluate(
            "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
            " d.setFlying(false); d.setPerspective('first'); }"
        )
        page.evaluate(
            "(a) => window.__campusDebug.teleportPlayerBlender(a.pos, a.yaw)",
            {"pos": pos, "yaw": yaw_deg},
        )
        wait_frames(page, frames)
        return read_state(page)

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
              };
            }"""
        )

    def query_door(page: Any, pos: list[float]) -> Any:
        return page.evaluate(
            "(p) => (typeof window.__campusDebug.getNearestInteriorDoor === 'function'"
            " ? window.__campusDebug.getNearestInteriorDoor(p) : '__missing__')",
            pos,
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
        summ = w1a.trace_summary(walk.get("samples") or [])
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
            "trace": w1a.downsample_trace(walk.get("samples") or []),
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

    def probe_meshes_of(samples: list[dict[str, Any]]) -> list[str]:
        return sorted({str(s.get("probeMesh")) for s in samples if s.get("probeMesh")})

    def grounded_feet_match(samples: list[dict[str, Any]]) -> bool:
        return all(
            s.get("probeZ") is not None and abs(float(s["z"]) - float(s["probeZ"])) <= 0.02
            for s in samples if s.get("grounded")
        )

    def waypoint_checks(path: list[dict[str, Any]], walk: dict[str, Any]) -> dict[str, Any]:
        events = walk.get("waypointEvents") or []
        ev_by_idx = {int(e["wpIndex"]): e for e in events}
        per_wp: list[dict[str, Any]] = []
        ok = True
        for idx, wp in enumerate(path):
            ev = ev_by_idx.get(idx)
            ez = wp.get("expectZ")
            wp_ok = ev is not None and bool(ev.get("grounded")) and ev.get("probeMesh") is not None
            zdiff = None
            if ev is not None and isinstance(ez, (int, float)):
                zdiff = round(float(ev["z"]) - float(ez), 4)
                if abs(zdiff) > 0.03:
                    wp_ok = False
            if not wp_ok:
                ok = False
            per_wp.append({
                "wpIndex": idx, "label": wp.get("label"), "expectZ": ez,
                "reached": ev is not None,
                "x": ev["x"] if ev else None, "y": ev["y"] if ev else None, "z": ev["z"] if ev else None,
                "zDelta": zdiff,
                "grounded": ev.get("grounded") if ev else None,
                "probeMesh": ev.get("probeMesh") if ev else None,
                "snap": ev.get("snap") if ev else None,
                "ok": wp_ok,
            })
        return {
            "allReached": len(events) == len(path),
            "allOk": ok and len(events) == len(path),
            "waypoints": per_wp,
        }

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

            page.evaluate(JS_AUTOPILOT_INSTALL)
            bridge = page.evaluate(JS_BRIDGE_CHECK)
            results["debugBridge"] = bridge
            check("debug_bridge:hooks_present",
                  bool(bridge.get("ok")) and bridge.get("hasProbeGroundRaw") and bridge.get("hasGetPlayerState")
                  and bridge.get("hasSetHeading") and bridge.get("hasGetNearestInteriorDoor")
                  and bridge.get("legacySignatures"), bridge)

            # =============================================================
            # 2. All four teaching wings (B5/B4/B3/B2)
            # =============================================================
            print("\n--- 2. Teaching wings: west entry, south steps, corridor, east ramp, stairwell ---")
            wings_report: dict[str, Any] = {}
            results["teachingWings"] = wings_report
            for wing in TEACHING_WINGS:
                wkey = wing["key"]
                S = float(wing["S"])
                lane_y = S + 2.25
                wr: dict[str, Any] = {"bid": wing["bid"], "S": S, "laneY": lane_y, "checks": {}}
                wings_report[wkey] = wr
                print("   wing %s (%s, S=%.2f, laneY=%.2f)" % (wkey, wing["bid"], S, lane_y))

                # ---- 2a. West open entry (X 14.2 -> 35.0) ----
                tag = "wing_%s_west_entry_east" % wkey
                st = teleport(page, [WING_WEST_ENTRY_START_X, lane_y, 0.0], 90.0)
                check(tag + ":start_grounded", bool(st["grounded"])
                      and abs(st["playerBlender"][0] - WING_WEST_ENTRY_START_X) <= 0.12, st)
                walk = run_walk(page, [{"x": WING_WEST_ENTRY_END_X, "y": lane_y, "tol": 0.18, "label": "east_end"}],
                                timeout_s=30.0)
                rec = record_walk(tag, walk, {"wing": wkey, "laneY": lane_y, "direction": "east"})
                an = analyze_west_entry(walk["samples"], lane_y, "east")
                rec["analysis"] = an
                walk_common_checks(tag, rec, require_probe=False)
                summ = rec["summary"]
                check(tag + ":reached_X35", (not rec["timedOut"]) and summ["end"][0] >= 34.8
                      and abs(summ["end"][1] - lane_y) <= 0.16,
                      {"end": summ["end"], "waypoints": rec["waypointsReached"]})
                check(tag + ":probe_present_on_structure", an["onBuildingSamples"] >= 10
                      and an["probeMissingOnBuilding"] == 0, an)
                check(tag + ":starts_at_ground_0", an["outsideSamples"] >= 1
                      and an["outsideMaxAbsZ"] is not None and an["outsideMaxAbsZ"] <= 0.08, an)
                check(tag + ":hall_height_042", an["topSamples"] >= 10 and an["topZMin"] is not None
                      and an["topZMin"] >= 0.39 and an["topZMax"] <= 0.45, an)
                check(tag + ":ramp_smooth_monotonic", an["rampSamples"] >= 8
                      and an["rampMonotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.25, an)
                check(tag + ":lane_held", an["maxLaneDeviation"] is not None
                      and an["maxLaneDeviation"] <= 0.18, an)
                wr["checks"]["westEntry"] = {"end": summ["end"], "analysis": an}

                # ---- 2b. South 3-step up / down at X=32.60 ----
                for direction, start_pos, yaw, target_y in (
                    ("up", [WING_SOUTH_STEP_X, S - 4.75, 0.0], 0.0, S + 2.25),
                    ("down", [WING_SOUTH_STEP_X, S + 2.25, 0.42], 180.0, S - 4.75),
                ):
                    tag = "wing_%s_south_steps_%s" % (wkey, direction)
                    st = teleport(page, start_pos, yaw)
                    start_ok = bool(st["grounded"]) and (
                        abs(st["playerBlender"][2] - 0.42) <= 0.03 if direction == "down"
                        else abs(st["playerBlender"][2]) <= 0.085
                    )
                    check(tag + ":start_grounded", start_ok, st)
                    walk = run_walk(page, [{"x": WING_SOUTH_STEP_X, "y": target_y, "tol": 0.18,
                                            "label": "corridor_1f" if direction == "up" else "stair_foot_0"}],
                                    timeout_s=30.0)
                    rec = record_walk(tag, walk, {"wing": wkey, "direction": direction})
                    an = analyze_south_steps(walk["samples"], S, direction)
                    rec["analysis"] = an
                    walk_common_checks(tag, rec, require_probe=False)
                    summ = rec["summary"]
                    if direction == "up":
                        check(tag + ":reached_corridor_042", (not rec["timedOut"]) and summ["end"][1] >= S + 2.05
                              and abs(summ["end"][2] - 0.42) <= 0.03
                              and abs(summ["end"][0] - WING_SOUTH_STEP_X) <= 0.16, {"end": summ["end"]})
                        check(tag + ":start_height_0", an["belowCutSamples"] >= 1
                              and an["belowCutMaxAbsZ"] <= 0.085, an)
                        check(tag + ":three_treads_014_028_042",
                              an["levelsHit"].get(0.14) and an["levelsHit"].get(0.28)
                              and an["levelsHit"].get(0.42) and an["stepZoneSamples"] >= 6, an)
                    else:
                        check(tag + ":returned_south_ground", (not rec["timedOut"]) and summ["end"][1] <= S - 4.45
                              and abs(summ["end"][2]) <= 0.085
                              and abs(summ["end"][0] - WING_SOUTH_STEP_X) <= 0.16, {"end": summ["end"]})
                        check(tag + ":three_treads_042_028_014_0",
                              an["levelsHit"].get(0.14) and an["levelsHit"].get(0.28)
                              and an["levelsHit"].get(0.42) and an["levelsHit"].get("0.000")
                              and an["stepZoneSamples"] >= 4, an)
                    check(tag + ":probe_present_in_structure", an["structureSamples"] >= 5
                          and an["probeMissingInStructure"] == 0, an)
                    check(tag + ":only_tread_heights", an["unexpectedHeightCount"] == 0, an)
                    check(tag + ":no_teleport_above_3step_rise", summ["maxAbsDzPerSample"] <= 0.50, {
                        "maxAbsDzPerSample": summ["maxAbsDzPerSample"], "at": summ["maxDzAt"],
                    })
                    check(tag + ":lane_held", an["maxLaneDeviation"] is not None
                          and an["maxLaneDeviation"] <= 0.16, an)
                    wr["checks"]["southSteps_" + direction] = {"end": summ["end"], "analysis": an}

                # ---- 2c. Full 1F corridor X 21.2 <-> 69.5 shared by all 4 wings ----
                for tag_suffix, start_pos, yaw, target_x, direction in (
                    ("corridor_east", [WING_CORRIDOR_START_X, lane_y, 0.42], 90.0, WING_CORRIDOR_END_X, "east"),
                    ("corridor_west", [WING_CORRIDOR_END_X, lane_y, 0.42], 270.0, WING_CORRIDOR_START_X, "west"),
                ):
                    tag = "wing_%s_%s" % (wkey, tag_suffix)
                    st = teleport(page, start_pos, yaw)
                    check(tag + ":start_grounded_at_042", bool(st["grounded"])
                          and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
                    walk = run_walk(page, [{"x": target_x, "y": lane_y, "tol": 0.2, "label": "corridor_end"}],
                                    timeout_s=60.0)
                    rec = record_walk(tag, walk, {"wing": wkey, "direction": direction})
                    an = analyze_corridor(walk["samples"], lane_y, direction)
                    rec["analysis"] = an
                    walk_common_checks(tag, rec)
                    summ = rec["summary"]
                    reached = (summ["end"][0] >= 69.25) if direction == "east" else (summ["end"][0] <= 21.45)
                    check(tag + ":full_corridor_reached", (not rec["timedOut"]) and reached
                          and abs(summ["end"][1] - lane_y) <= 0.16,
                          {"end": summ["end"], "wallSeconds": rec["wallSeconds"]})
                    check(tag + ":foot_height_040_to_044", an["zOutOfBandCount"] == 0 and summ["count"] >= 30, an)
                    check(tag + ":flat_no_step_jump", summ["maxAbsDzPerSample"] <= 0.03, {
                        "maxAbsDzPerSample": summ["maxAbsDzPerSample"], "at": summ["maxDzAt"],
                    })
                    check(tag + ":lane_held", an["laneDeviationMax"] <= 0.16, an)
                    wr["checks"][tag_suffix] = {"end": summ["end"], "analysis": an}

                # ---- 2d. East link ramp X 68.8 <-> 73.8 at lane Y = S + 2.25 ----
                for tag_suffix, start_pos, yaw, target_x, direction in (
                    ("east_ramp_east", [WING_RAMP_START_X, lane_y, 0.42], 90.0, WING_RAMP_END_X, "east"),
                    ("east_ramp_west", [WING_RAMP_END_X, lane_y, 0.02], 270.0, WING_RAMP_START_X, "west"),
                ):
                    tag = "wing_%s_%s" % (wkey, tag_suffix)
                    st = teleport(page, start_pos, yaw)
                    start_ok = bool(st["grounded"]) and (
                        abs(st["playerBlender"][2] - 0.42) <= 0.03 if direction == "east"
                        else st["playerBlender"][2] <= 0.09
                    )
                    check(tag + ":start_grounded", start_ok, st)
                    walk = run_walk(
                        page, [{"x": target_x, "y": lane_y, "tol": 0.18, "label": direction + "_end"}],
                        timeout_s=30.0)
                    rec = record_walk(tag, walk, {"wing": wkey, "direction": direction, "laneY": lane_y})
                    an = analyze_east_ramp(walk["samples"], lane_y, direction)
                    rec["analysis"] = an
                    walk_common_checks(tag, rec, require_probe=False)
                    summ = rec["summary"]
                    reached = (summ["end"][0] >= 73.6) if direction == "east" else (summ["end"][0] <= 69.0)
                    check(tag + ":reached_endpoint", (not rec["timedOut"]) and reached
                          and abs(summ["end"][1] - lane_y) <= 0.18,
                          {"end": summ["end"], "wallSeconds": rec["wallSeconds"]})
                    check(tag + ":ramp_probe_present_all",
                          an["rampSamples"] >= 8 and an["rampProbeMissing"] == 0, an)
                    check(tag + ":ramp_follows_design_slope",
                          an["rampDesignSamples"] >= 5 and an["rampDesignMaxDeviation"] is not None
                          and an["rampDesignMaxDeviation"] <= 0.03, an)
                    check(tag + ":high_end_042", an["highEndZMin"] is not None
                          and an["highEndZMin"] >= 0.39 and an["highEndZMax"] <= 0.45, an)
                    check(tag + ":low_end_0020", an["lowEndZMin"] is not None
                          and an["lowEndZMin"] >= EAST_RAMP_Z1 - 0.03
                          and an["lowEndZMax"] <= EAST_RAMP_Z1 + EAST_RAMP_LOW_TOL, {
                              "lowEndZ": [an["lowEndZMin"], an["lowEndZMax"]],
                              "designZ": EAST_RAMP_Z1, "tolerance": EAST_RAMP_LOW_TOL,
                          })
                    check(tag + ":smooth_monotonic",
                          an["rampMonotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.12, an)
                    check(tag + ":no_fall_below_ground", summ["min"][2] >= -0.01,
                          {"minZ": summ["min"][2]})
                    check(tag + ":lane_held", an["maxLaneDeviation"] is not None
                          and an["maxLaneDeviation"] <= 0.18, an)
                    wr["checks"][tag_suffix] = {"end": summ["end"], "analysis": an}

                # ---- 2e. Quick west-stairwell 1F -> 2F (Z 4.270) on B5 / B3 / B2 ----
                if wkey in QUICK_STAIR_WINGS:
                    tag = "wing_%s_stair_w_1f_to_2f" % wkey
                    xl, xr = WING_STAIR_WEST_XL, WING_STAIR_WEST_XR
                    st = teleport(page, [xl, lane_y, 0.42], 0.0)
                    check(tag + ":start_grounded_in_corridor", bool(st["grounded"])
                          and abs(st["playerBlender"][2] - 0.42) <= 0.03, st)
                    path = build_half_stair_up_path(xl, xr, S)
                    walk = run_walk(page, path, timeout_s=60.0)
                    rec = record_walk(tag, walk, {"wing": wkey, "well": "west", "floors": "1f->2f"})
                    wps = waypoint_checks(path, walk)
                    rec["waypointChecks"] = wps
                    check(tag + ":completed_without_stall",
                          (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"],
                          {"reason": rec["reason"], "reached": rec["waypointsReached"],
                           "of": rec["waypointCount"], "wallSeconds": rec["wallSeconds"]})
                    check(tag + ":all_landing_heights_exact", wps["allOk"], [
                        {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "grounded", "ok")}
                        for c in wps["waypoints"] if not c["ok"]
                    ])
                    walk_common_checks(tag, rec)
                    summ = rec["summary"]
                    samples = walk.get("samples") or []
                    flights_ok = True
                    flight_details = []
                    for idx, wp in enumerate(path):
                        kind = wp.get("kind")
                        if kind not in ("left_flight", "right_flight"):
                            continue
                        f = int(wp["floor"])
                        if kind == "left_flight":
                            start_z, end_z = WING_FLOOR_1F, WING_FLOOR_1F + WING_HALF_RISE
                            expected = [WING_FLOOR_1F + k * WING_RISE for k in range(1, 13)]
                        else:
                            start_z, end_z = WING_FLOOR_1F + WING_HALF_RISE, WING_FLOOR_2F
                            expected = [WING_FLOOR_1F + WING_HALF_RISE + k * WING_RISE for k in range(1, 13)]
                        seg = [s for s in samples if int(s.get("wp", -1)) == idx]
                        an_f = analyze_step_run(seg, expected, start_z, end_z)
                        an_f["label"] = wp.get("label")
                        an_f["flight"] = kind
                        an_f["travelOk"] = abs(an_f["verticalTravelM"] - WING_HALF_RISE) <= 0.045
                        an_f["ok"] = (an_f["levelsHit"] == 12 and an_f["unexpectedHeightCount"] == 0
                                      and an_f["groundedAll"] and an_f["probeAll"] and an_f["travelOk"]
                                      and an_f["samples"] >= 8)
                        if not an_f["ok"]:
                            flights_ok = False
                        flight_details.append(an_f)
                    check(tag + ":both_flights_12_treads_each", flights_ok, flight_details)
                    check(tag + ":each_flight_exactly_1925mm_travel",
                          flights_ok and all(abs(r["verticalTravelM"] - WING_HALF_RISE) <= 0.045
                                             for r in flight_details), flight_details)
                    check(tag + ":reached_2f_427",
                          abs(summ["end"][2] - WING_FLOOR_2F) <= 0.03
                          and abs(summ["end"][1] - lane_y) <= 0.25 and summ["end"][0] >= 44.6, {
                              "end": summ["end"],
                          })
                    check(tag + ":no_down_snap_while_ascending", summ.get("snapCount", 0) <= 4, {
                        "snapCount": summ.get("snapCount"),
                    })
                    check(tag + ":never_outside_bounds",
                          summ["min"][2] >= 0.39 and summ["max"][2] <= WING_FLOOR_2F + 0.25, {
                              "minZ": summ["min"][2], "maxZ": summ["max"][2],
                          })
                    wr["checks"]["stairwell1f2f"] = {"end": summ["end"], "flights": flight_details}

            # =============================================================
            # 3. 2F continuous east bridge + 6 branch bridges + under-bridge ground
            # =============================================================
            print("\n--- 3. 2F continuous east bridge, branches & under-bridge ground ---")
            bridge_report: dict[str, Any] = {}
            results["bridge"] = bridge_report

            # 3a. 3# (B4) 2F east opening -> branch bridge -> main bridge south to 1# junction
            tag = "bridge_3f_2f_to_1f_junction_south"
            st = teleport(page, [68.5, BRIDGE_3F_BRANCH_Y, 4.27], 90.0, frames=8)
            check(tag + ":start_grounded_on_3f_2f_corridor",
                  bool(st["grounded"]) and abs(st["playerBlender"][2] - 4.27) <= 0.03, st)
            south_junction_z = bridge_h(BRIDGE_1F_JUNCTION_Y)
            path = [
                {"x": BRIDGE_AXIS_X, "y": BRIDGE_3F_BRANCH_Y, "tol": 0.22, "label": "branch_to_main",
                 "expectZ": 4.27},
                {"x": BRIDGE_AXIS_X, "y": BRIDGE_Y_SOUTH_KNEE, "tol": 0.24, "label": "south_ramp_knee",
                 "expectZ": BRIDGE_H_MID},
                {"x": BRIDGE_AXIS_X, "y": -46.0, "tol": 0.24, "label": "south_ramp_mid",
                 "expectZ": bridge_h(-46.0)},
                {"x": BRIDGE_AXIS_X, "y": BRIDGE_1F_JUNCTION_Y, "tol": 0.24, "label": "1f_junction",
                 "expectZ": south_junction_z},
            ]
            walk = run_walk(page, path, timeout_s=60.0)
            rec = record_walk(tag, walk, {"kind": "bridge_south"})
            wps = waypoint_checks(path, walk)
            rec["waypointChecks"] = wps
            walk_common_checks(tag, rec)
            samples = walk.get("samples") or []
            deck_samples = [s for s in samples if float(s["x"]) >= 72.70]
            branch_samples = [s for s in samples if 70.15 <= float(s["x"]) <= 72.45]
            design_dev = [abs(float(s["z"]) - bridge_h(float(s["y"]))) for s in samples
                          if float(s["x"]) >= 70.15]
            an_south = {
                "branchSamples": len(branch_samples),
                "branchProbeMissing": sum(1 for s in branch_samples if not s.get("probeMesh")),
                "branchZMin": round(min((float(s["z"]) for s in branch_samples), default=0.0), 4) if branch_samples else None,
                "branchZMax": round(max((float(s["z"]) for s in branch_samples), default=0.0), 4) if branch_samples else None,
                "deckSamples": len(deck_samples),
                "deckProbeMissing": sum(1 for s in deck_samples if not s.get("probeMesh")),
                "deckProbeMeshes": probe_meshes_of(deck_samples),
                "deckProbeAllBridge": bool(deck_samples) and all(
                    "BRIDGE" in str(s.get("probeMesh") or "") for s in deck_samples),
                "deckHasGroundBridgeEast": any(
                    "GROUND_BRIDGE_EAST" in str(s.get("probeMesh") or "") for s in deck_samples),
                "designSamples": len(design_dev),
                "designMaxDeviation": round(max(design_dev), 4) if design_dev else None,
                "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                "minZ": rec["summary"]["min"][2],
                "maxZ": rec["summary"]["max"][2],
            }
            rec["analysis"] = an_south
            check(tag + ":all_waypoints_reached", (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"],
                  {"reached": rec["waypointsReached"], "of": rec["waypointCount"], "reason": rec["reason"]})
            check(tag + ":waypoint_heights_exact", wps["allOk"], [
                {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "ok")}
                for c in wps["waypoints"] if not c["ok"]
            ])
            check(tag + ":branch_bridge_present_flat_427",
                  an_south["branchSamples"] >= 5 and an_south["branchProbeMissing"] == 0
                  and an_south["branchZMin"] is not None and an_south["branchZMin"] >= 4.24
                  and an_south["branchZMax"] <= 4.30, an_south)
            check(tag + ":main_deck_probe_is_ground_bridge_east",
                  an_south["deckSamples"] >= 20 and an_south["deckProbeMissing"] == 0
                  and an_south["deckProbeAllBridge"] and an_south["deckHasGroundBridgeEast"], an_south)
            check(tag + ":continuous_slope_follows_bridge_h",
                  an_south["designSamples"] >= 20 and an_south["designMaxDeviation"] is not None
                  and an_south["designMaxDeviation"] <= 0.035, an_south)
            check(tag + ":reaches_1f_junction_z520",
                  rec["summary"]["end"][1] <= BRIDGE_1F_JUNCTION_Y + 0.3
                  and abs(rec["summary"]["end"][2] - south_junction_z) <= 0.035
                  and abs(rec["summary"]["end"][0] - BRIDGE_AXIS_X) <= 0.22, {
                      "end": rec["summary"]["end"], "designZ": round(south_junction_z, 4),
                  })
            check(tag + ":never_drops_off_bridge", an_south["minZ"] >= 4.18 and an_south["maxAbsDzPerSample"] <= 0.08,
                  {"minZ": an_south["minZ"], "maxAbsDzPerSample": an_south["maxAbsDzPerSample"]})
            bridge_report["south"] = {"end": rec["summary"]["end"], "analysis": an_south}

            # 3b. Main bridge north: 4.27 flat -> 3.55 ramp -> 6# junction (Y 63.3, Z ~3.636)
            tag = "bridge_main_north_to_6f_junction"
            st = teleport(page, [BRIDGE_AXIS_X, BRIDGE_3F_BRANCH_Y, 4.27], 0.0, frames=8)
            check(tag + ":start_grounded_on_main_bridge",
                  bool(st["grounded"]) and abs(st["playerBlender"][2] - 4.27) <= 0.03, st)
            north_junction_z = bridge_h(BRIDGE_6F_JUNCTION_Y)
            path = [
                {"x": BRIDGE_AXIS_X, "y": BRIDGE_Y_NORTH_KNEE, "tol": 0.24, "label": "north_ramp_knee",
                 "expectZ": BRIDGE_H_MID},
                {"x": BRIDGE_AXIS_X, "y": 59.0, "tol": 0.24, "label": "north_ramp_mid",
                 "expectZ": bridge_h(59.0)},
                {"x": BRIDGE_AXIS_X, "y": BRIDGE_6F_JUNCTION_Y, "tol": 0.24, "label": "6f_junction",
                 "expectZ": north_junction_z},
            ]
            walk = run_walk(page, path, timeout_s=75.0)
            rec = record_walk(tag, walk, {"kind": "bridge_north"})
            wps = waypoint_checks(path, walk)
            rec["waypointChecks"] = wps
            walk_common_checks(tag, rec)
            samples = walk.get("samples") or []
            design_dev = [abs(float(s["z"]) - bridge_h(float(s["y"]))) for s in samples]
            an_north = {
                "samples": len(samples),
                "probeMissing": sum(1 for s in samples if not s.get("probeMesh")),
                "probeMeshes": probe_meshes_of(samples),
                "probeAllBridge": bool(samples) and all("BRIDGE" in str(s.get("probeMesh") or "") for s in samples),
                "hasGroundBridgeEastProbe": any(
                    "GROUND_BRIDGE_EAST" in str(s.get("probeMesh") or "") for s in samples),
                "designMaxDeviation": round(max(design_dev), 4) if design_dev else None,
                "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                "minZ": rec["summary"]["min"][2],
                "maxZ": rec["summary"]["max"][2],
            }
            rec["analysis"] = an_north
            check(tag + ":all_waypoints_reached", (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"],
                  {"reached": rec["waypointsReached"], "of": rec["waypointCount"], "reason": rec["reason"]})
            check(tag + ":waypoint_heights_exact", wps["allOk"], [
                {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "ok")}
                for c in wps["waypoints"] if not c["ok"]
            ])
            check(tag + ":continuous_slope_follows_bridge_h",
                  an_north["samples"] >= 60 and an_north["designMaxDeviation"] is not None
                  and an_north["designMaxDeviation"] <= 0.035, an_north)
            check(tag + ":probe_is_ground_bridge_east", an_north["probeMissing"] == 0
                  and an_north["probeAllBridge"] and an_north["hasGroundBridgeEastProbe"], an_north)
            check(tag + ":reaches_6f_junction_z364",
                  rec["summary"]["end"][1] >= BRIDGE_6F_JUNCTION_Y - 0.3
                  and abs(rec["summary"]["end"][2] - north_junction_z) <= 0.035
                  and abs(rec["summary"]["end"][0] - BRIDGE_AXIS_X) <= 0.22, {
                      "end": rec["summary"]["end"], "designZ": round(north_junction_z, 4),
                  })
            check(tag + ":never_drops_off_bridge",
                  an_north["minZ"] >= 3.50 and an_north["maxAbsDzPerSample"] <= 0.08, {
                      "minZ": an_north["minZ"], "maxAbsDzPerSample": an_north["maxAbsDzPerSample"],
                  })
            bridge_report["north"] = {"end": rec["summary"]["end"], "analysis": an_north}

            # 3c. Closed 6# junction door face blocks further north (+ step test)
            tag = "bridge_6f_junction_closed_door_blocks"
            jz = bridge_h(BRIDGE_6F_JUNCTION_Y)
            st = teleport(page, [BRIDGE_AXIS_X, BRIDGE_6F_JUNCTION_Y, jz], 0.0, frames=6)
            check(tag + ":start_grounded_at_6f_junction", bool(st["grounded"]) and abs(st["playerBlender"][2] - jz) <= 0.03, st)
            walk = run_walk(page, None, heading_deg=0.0, autopilot=False, timeout_s=2.4)
            j_samples = walk.get("samples") or []
            j_max_y = max((float(s["y"]) for s in j_samples), default=0.0)
            j_min_z = min((float(s["z"]) for s in j_samples), default=99.0)
            j_blocked = sum(1 for s in j_samples if s.get("blocked"))
            j_step = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [BRIDGE_AXIS_X, BRIDGE_6F_JUNCTION_Y, jz], "to": [BRIDGE_AXIS_X, 67.0, jz]},
            )
            jg_ok = all(bool(s.get("grounded")) for s in j_samples) and len(j_samples) > 0
            bridge_report["sixthJunction"] = {
                "maxY": round(j_max_y, 4), "minZ": round(j_min_z, 4), "blockedFrames": j_blocked,
                "collisionStep": j_step, "groundedAll": jg_ok,
            }
            check(tag + ":blocked_before_wall_645", j_max_y <= 64.32 and j_step.get("blocked") is True,
                  {"maxY": round(j_max_y, 4), "step": j_step})
            check(tag + ":approached_door", j_max_y >= 63.70 and j_blocked >= 3,
                  {"maxY": round(j_max_y, 4), "blockedFrames": j_blocked})
            check(tag + ":grounded_no_fall", jg_ok and j_min_z >= 3.40,
                  {"groundedAll": jg_ok, "minZ": round(j_min_z, 4)})

            # 3d. Bridge side glass railing anti-fall (east edge hold-walk + both step tests)
            tag = "bridge_side_glass_railing_east"
            st = teleport(page, [BRIDGE_AXIS_X, 6.0, 4.27], 90.0, frames=6)
            check(tag + ":start_grounded_on_bridge", bool(st["grounded"]) and abs(st["playerBlender"][2] - 4.27) <= 0.03, st)
            walk = run_walk(page, None, heading_deg=90.0, autopilot=False, timeout_s=2.6)
            r_samples = walk.get("samples") or []
            r_max_x = max((float(s["x"]) for s in r_samples), default=0.0)
            r_min_z = min((float(s["z"]) for s in r_samples), default=99.0)
            r_blocked = sum(1 for s in r_samples if s.get("blocked"))
            r_grounded = len(r_samples) > 0 and all(bool(s.get("grounded")) for s in r_samples)
            r_step_east = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [BRIDGE_AXIS_X, 6.0, 4.27], "to": [78.5, 6.0, 4.27]},
            )
            r_step_west = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [BRIDGE_AXIS_X, 6.0, 4.27], "to": [70.5, 6.0, 4.27]},
            )
            bridge_report["sideRailing"] = {
                "eastMaxX": round(r_max_x, 4), "eastMinZ": round(r_min_z, 4),
                "eastBlockedFrames": r_blocked, "eastGroundedAll": r_grounded,
                "stepEast": r_step_east, "stepWest": r_step_west,
            }
            check(tag + ":blocks_at_east_glass_rail", r_max_x <= 76.85 and r_max_x >= 75.40,
                  {"maxX": round(r_max_x, 4), "blockedFrames": r_blocked})
            check(tag + ":never_falls_off_bridge", r_grounded and r_min_z >= 4.20 and r_blocked >= 3,
                  {"groundedAll": r_grounded, "minZ": round(r_min_z, 4), "blockedFrames": r_blocked})
            check(tag + ":collision_step_blocked_both_sides",
                  isinstance(r_step_east, dict) and r_step_east.get("blocked") is True
                  and isinstance(r_step_west, dict) and r_step_west.get("blocked") is True
                  and float((r_step_east.get("final") or [99, 0, 0])[0]) <= 76.9
                  and float((r_step_west.get("final") or [0, 0, 0])[0]) >= 72.2,
                  {"east": r_step_east, "west": r_step_west})

            # 3e. Two 8# E_HALL 2F branch bridges (Y=19 / Y=26) + closed junction doors at X=80.0
            for branch_y in EHALL_BRANCH_YS:
                ytag = str(int(branch_y))
                tag = "bridge_ehall_branch_y%s" % ytag
                st = teleport(page, [BRIDGE_AXIS_X, branch_y, 4.27], 90.0, frames=8)
                check(tag + ":start_grounded_at_main_bridge",
                      bool(st["grounded"]) and abs(st["playerBlender"][2] - 4.27) <= 0.03, st)
                end_z = ehall_branch_h(EHALL_BRANCH_END_X)
                path = [{"x": EHALL_BRANCH_END_X, "y": branch_y, "tol": 0.18, "label": "branch_end",
                         "expectZ": end_z}]
                walk = run_walk(page, path, timeout_s=20.0)
                rec = record_walk(tag, walk, {"kind": "ehall_branch", "branchY": branch_y})
                wps = waypoint_checks(path, walk)
                rec["waypointChecks"] = wps
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                b_samples = [s for s in samples if float(s["x"]) >= 76.75]
                design_dev = [abs(float(s["z"]) - ehall_branch_h(float(s["x"]))) for s in b_samples]
                b_an = {
                    "branchSamples": len(b_samples),
                    "branchProbeMissing": sum(1 for s in b_samples if not s.get("probeMesh")),
                    "branchProbeMeshes": probe_meshes_of(b_samples),
                    "designMaxDeviation": round(max(design_dev), 4) if design_dev else None,
                    "endZ": rec["summary"]["end"][2],
                    "minZ": rec["summary"]["min"][2],
                    "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                }
                rec["analysis"] = b_an
                check(tag + ":reaches_X79", (not rec["timedOut"]) and rec["summary"]["end"][0] >= 78.8
                      and abs(rec["summary"]["end"][1] - branch_y) <= 0.16, {"end": rec["summary"]["end"]})
                check(tag + ":slope_427_to_415_follows_design",
                      b_an["branchSamples"] >= 8 and b_an["branchProbeMissing"] == 0
                      and b_an["designMaxDeviation"] is not None and b_an["designMaxDeviation"] <= 0.035
                      and 4.13 <= float(b_an["endZ"]) <= 4.24, b_an)
                check(tag + ":never_below_410", b_an["minZ"] >= 4.10 and b_an["maxAbsDzPerSample"] <= 0.06, b_an)
                check(tag + ":probe_is_bridge", any("BRIDGE" in p for p in b_an["branchProbeMeshes"]), b_an)
                bridge_report["ehallBranch_y" + ytag] = {"end": rec["summary"]["end"], "analysis": b_an}

                # closed X=80.0 junction door blocks entry (hold walk + step test)
                tagj = "bridge_ehall_y%s_closed_junction_door_blocks" % ytag
                stj = teleport(page, [EHALL_BRANCH_END_X, branch_y, end_z], 90.0, frames=6)
                check(tagj + ":start_grounded_on_branch",
                      bool(stj["grounded"]) and abs(stj["playerBlender"][2] - end_z) <= 0.04, stj)
                walkj = run_walk(page, None, heading_deg=90.0, autopilot=False, timeout_s=2.4)
                js = walkj.get("samples") or []
                j_max_x = max((float(s["x"]) for s in js), default=0.0)
                j_min_z = min((float(s["z"]) for s in js), default=99.0)
                j_blocked = sum(1 for s in js if s.get("blocked"))
                j_grounded = len(js) > 0 and all(bool(s.get("grounded")) for s in js)
                j_step = page.evaluate(
                    "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                    {"from": [EHALL_BRANCH_END_X, branch_y, end_z], "to": [81.5, branch_y, 4.15]},
                )
                door_q = query_door(page, [EHALL_BRANCH_END_X, branch_y, end_z])
                bridge_report["ehallJunction_y" + ytag] = {
                    "maxX": round(j_max_x, 4), "minZ": round(j_min_z, 4), "blockedFrames": j_blocked,
                    "groundedAll": j_grounded, "collisionStep": j_step, "doorQuery": door_q,
                }
                check(tagj + ":blocked_at_X80_wall", j_max_x <= 80.10 and j_step.get("blocked") is True,
                      {"maxX": round(j_max_x, 4), "step": j_step})
                check(tagj + ":approached_door", j_max_x >= 79.35 and j_blocked >= 3,
                      {"maxX": round(j_max_x, 4), "blockedFrames": j_blocked})
                check(tagj + ":grounded_no_fall", j_grounded and j_min_z >= 4.10,
                      {"groundedAll": j_grounded, "minZ": round(j_min_z, 4)})
                check(tagj + ":2f_branch_does_not_trigger_1f_room", door_q is None, door_q)

            # 3f. Ground crossings below the bridge: no ceiling / bridge probe bleed
            for ground_y, tag_name in ((-10.5, "m1050"), (19.0, "p1900")):
                tag = "below_bridge_ground_y%s" % tag_name
                st = teleport(page, [71.0, ground_y, 0.02], 90.0, frames=8)
                check(tag + ":start_grounded", bool(st["grounded"]) and st["playerBlender"][2] <= 0.32, st)
                walk = run_walk(page, [{"x": 79.0, "y": ground_y, "tol": 0.18, "label": "east_ground_end"}],
                                timeout_s=30.0)
                rec = record_walk(tag, walk, {"kind": "below_bridge_ground", "groundY": ground_y})
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                lane_dev = max((abs(float(s["y"]) - ground_y) for s in samples), default=99.0)
                under = [s for s in samples if float(s["x"]) >= 72.55]
                if ground_y < 0:
                    check_zone = under
                else:
                    check_zone = samples
                zs_zone = [float(s["z"]) for s in check_zone]
                probes = probe_meshes_of(samples)
                an_g = {
                    "samples": len(samples),
                    "underBridgeSamples": len(under),
                    "zoneSamples": len(check_zone),
                    "zoneZMin": round(min(zs_zone), 4) if zs_zone else None,
                    "zoneZMax": round(max(zs_zone), 4) if zs_zone else None,
                    "allZMin": round(min((float(s["z"]) for s in samples), default=99.0), 4),
                    "allZMax": round(max((float(s["z"]) for s in samples), default=0.0), 4),
                    "probeMeshes": probes,
                    "anyBridgeProbe": any("BRIDGE" in p for p in probes),
                    "maxLaneDeviation": round(lane_dev, 4),
                    "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                }
                rec["analysis"] = an_g
                check(tag + ":reached_X79", (not rec["timedOut"]) and rec["summary"]["end"][0] >= 78.8
                      and abs(rec["summary"]["end"][1] - ground_y) <= 0.18, {"end": rec["summary"]["end"]})
                check(tag + ":ground_probes_stay_near_0020",
                      an_g["zoneSamples"] >= 10 and an_g["zoneZMin"] is not None
                      and an_g["zoneZMin"] >= -0.01 and an_g["zoneZMax"] <= 0.065, an_g)
                check(tag + ":no_ceiling_or_bridge_probe_bleed",
                      (not an_g["anyBridgeProbe"]) and an_g["allZMax"] <= 0.32, an_g)
                check(tag + ":flat_no_step_jump", an_g["maxAbsDzPerSample"] <= 0.045, an_g)
                check(tag + ":lane_held", an_g["maxLaneDeviation"] <= 0.16, an_g)
                bridge_report["groundCrossing_y" + tag_name] = {"end": rec["summary"]["end"], "analysis": an_g}

            # =============================================================
            # 4. Five short basketball courts x ten hoops + 4 boundary crossings (§1.3)
            # =============================================================
            print("\n--- 4. Five short basketball courts × 10 hoops + 4 boundary crossings ---")
            bball_report: dict[str, Any] = {"hoops": {}, "boundaries": {}}
            results["basketball"] = bball_report
            scored_hoops = 0
            for C in COURT_CENTERS:
                court_id = COURT_IDS[C]
                for s, side in ((-1, "south"), (1, "north")):
                    tag = "bball_%s_%s" % (court_id, side)
                    hoop_y = C + s * COURT_RIM_OFFSET
                    shooter_y = C + s * COURT_SHOOTER_OFFSET
                    yaw = 0.0 if s > 0 else 180.0
                    st = teleport(page, [COURT_X, shooter_y, COURT_FLOOR_Z], yaw, frames=10)
                    start_ok = (
                        bool(st["grounded"])
                        and abs(st["playerBlender"][2] - COURT_FLOOR_Z) <= 0.03
                        and abs(st["playerBlender"][1] - shooter_y) <= 0.10
                    )
                    before = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
                    expected_hoop = "%s_%s" % (court_id, side)
                    hoop_ok = (
                        bool(before.get("active")) and not bool(before.get("isGym"))
                        and before.get("targetHoopId") == expected_hoop
                    )
                    page.evaluate("() => window.__campusDebug.extensions.basketball.shootOptimal()")
                    t0 = time.time()
                    after = before
                    while time.time() - t0 < 5.0:
                        page.wait_for_timeout(120)
                        after = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
                        if int(after.get("makes", 0)) > int(before.get("makes", 0)):
                            break
                    settled_elapsed = round(time.time() - t0, 2)
                    page.wait_for_timeout(350)
                    page.evaluate(JS_WAIT_FRAMES, 4)
                    after = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
                    # Release any locked shot court / active ball so the next teleport can switch courts.
                    page.evaluate("() => window.__campusDebug.extensions.basketball.pickupOrReset()")
                    d_score = int(after.get("score", 0)) - int(before.get("score", 0))
                    d_makes = int(after.get("makes", 0)) - int(before.get("makes", 0))
                    d_attempts = int(after.get("attempts", 0)) - int(before.get("attempts", 0))
                    d_streak = int(after.get("streak", 0)) - int(before.get("streak", 0))
                    scored = d_makes == 1 and d_score == 2 and d_attempts == 1 and d_streak >= 1
                    if scored:
                        scored_hoops += 1
                    hrec = {
                        "courtId": court_id, "centerY": C, "side": side, "hoopY": hoop_y,
                        "shooterY": shooter_y, "startGrounded": start_ok, "startPos": st["playerBlender"],
                        "expectedHoopId": expected_hoop,
                        "before": {
                            "courtLabel": before.get("courtLabel"), "targetHoopId": before.get("targetHoopId"),
                            "score": before.get("score"), "makes": before.get("makes"),
                            "attempts": before.get("attempts"), "streak": before.get("streak"),
                        },
                        "after": {
                            "courtLabel": after.get("courtLabel"), "targetHoopId": after.get("targetHoopId"),
                            "score": after.get("score"), "makes": after.get("makes"),
                            "attempts": after.get("attempts"), "streak": after.get("streak"),
                            "lastShotLabel": after.get("lastShotLabel"),
                        },
                        "settledElapsedSec": settled_elapsed,
                        "dScore": d_score, "dMakes": d_makes, "dAttempts": d_attempts,
                        "dStreak": d_streak, "scored": scored,
                    }
                    bball_report["hoops"][tag] = hrec
                    check(tag + ":positioned_on_court", start_ok, {"state": st, "shooterY": shooter_y})
                    check(tag + ":targets_hoop_" + expected_hoop, hoop_ok, {
                        "targetHoopId": before.get("targetHoopId"), "courtLabel": before.get("courtLabel"),
                    })
                    check(tag + ":independent_score_increment_2", scored, hrec)
            check("bball:ten_of_ten_independent_scores", scored_hoops == 10, {
                "scored": scored_hoops, "total": 10,
            })

            # 4b. Walk across all four court boundaries (Y = -50, -24, +2, +28) along clear sideline X=-12.0
            # (centerline X=-15.2 holds the solid hoop support poles at C±12.20).
            COURT_BOUNDARY_WALK_X = -12.0
            for yb in COURT_BOUNDARIES:
                yb_tag = ("m" if yb < 0 else "p") + str(abs(int(yb)))
                tag = "bball_boundary_y" + yb_tag
                st = teleport(page, [COURT_BOUNDARY_WALK_X, yb - 1.5, COURT_FLOOR_Z], 0.0, frames=10)
                check(tag + ":start_grounded_on_court", bool(st["grounded"])
                      and abs(st["playerBlender"][2] - COURT_FLOOR_Z) <= 0.03, st)
                before = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
                walk = run_walk(page, [{"x": COURT_BOUNDARY_WALK_X, "y": yb + 1.5, "tol": 0.16, "label": "north_of_boundary"}],
                                timeout_s=15.0)
                rec = record_walk(tag, walk, {"kind": "court_boundary", "boundaryY": yb})
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                zs = [float(s["z"]) for s in samples]
                after = page.evaluate("() => window.__campusDebug.extensions.basketball.getState()")
                lane_dev = max((abs(float(s["x"]) - COURT_BOUNDARY_WALK_X) for s in samples), default=99.0)
                an_b = {
                    "samples": len(samples),
                    "zMin": round(min(zs), 4) if zs else None,
                    "zMax": round(max(zs), 4) if zs else None,
                    "zOutOfDeck": [
                        {"f": s.get("f"), "y": s["y"], "z": s["z"]}
                        for s in samples if not (0.915 <= float(s["z"]) <= 0.965)
                    ][:8],
                    "zOutOfDeckCount": sum(1 for z in zs if not (0.915 <= z <= 0.965)),
                    "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                    "maxLaneDeviation": round(lane_dev, 4),
                    "before": {"active": before.get("active"), "courtLabel": before.get("courtLabel")},
                    "after": {"active": after.get("active"), "courtLabel": after.get("courtLabel")},
                }
                rec["analysis"] = an_b
                check(tag + ":reached_north_side", (not rec["timedOut"]) and rec["summary"]["end"][1] >= yb + 1.3
                      and abs(rec["summary"]["end"][0] - COURT_BOUNDARY_WALK_X) <= 0.16, {"end": rec["summary"]["end"]})
                check(tag + ":deck_z_0944_smooth",
                      an_b["zOutOfDeckCount"] == 0 and an_b["maxAbsDzPerSample"] <= 0.04, an_b)
                switched = (
                    bool(before.get("active")) and bool(after.get("active"))
                    and bool(before.get("courtLabel")) and bool(after.get("courtLabel"))
                    and before.get("courtLabel") != after.get("courtLabel")
                )
                check(tag + ":active_court_switches", switched, an_b)
                bball_report["boundaries"]["y" + yb_tag] = {"end": rec["summary"]["end"], "analysis": an_b}

            # =============================================================
            # 5. 7# NW_COMPLEX elevated terrace (Z 2.725): dual paths + gym stair (§1.2)
            # =============================================================
            print("\n--- 5. 7# NW_COMPLEX terrace: 12-step grand stairs, east ramp, return stair, gym stair ---")
            nw_report: dict[str, Any] = {}
            results["nwComplex"] = nw_report
            grand_levels = [
                NW_SPORTS_Z + NW_GRAND_STEP_RISE * k for k in range(1, NW_GRAND_STEP_N + 1)
            ]

            # 5a. Twelve-step wide grand stairs (X=-70.0, Y 58.2 <-> 64.0)
            for direction, start_pos, yaw, target_y in (
                ("up", [NW_GRAND_STEP_X, NW_GRAND_STEP_START_Y, NW_SPORTS_Z], 0.0, NW_GRAND_STEP_END_Y),
                ("down", [NW_GRAND_STEP_X, NW_GRAND_STEP_END_Y, NW_GRAND_STEP_TOP_Z], 180.0, NW_GRAND_STEP_START_Y),
            ):
                tag = "nw_grand_stairs_12_" + direction
                st = teleport(page, start_pos, yaw, frames=6)
                check(tag + ":start_grounded", bool(st["grounded"])
                      and abs(st["playerBlender"][2] - start_pos[2]) <= 0.06, st)
                expect_end_z = NW_GRAND_STEP_TOP_Z if direction == "up" else NW_SPORTS_Z
                path = [{"x": NW_GRAND_STEP_X, "y": target_y, "tol": 0.22,
                         "label": "top_terrace" if direction == "up" else "bottom_apron",
                         "expectZ": expect_end_z}]
                walk = run_walk(page, path, timeout_s=30.0)
                rec = record_walk(tag, walk, {"kind": "nw_grand_stairs", "direction": direction})
                wps = waypoint_checks(path, walk)
                rec["waypointChecks"] = wps
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                sz = NW_SPORTS_Z if direction == "up" else NW_GRAND_STEP_TOP_Z
                ez = NW_GRAND_STEP_TOP_Z if direction == "up" else NW_SPORTS_Z
                an = analyze_step_run(
                    samples, grand_levels, sz, ez,
                    allowed_extra=(NW_SPORTS_Z, NW_GRAND_STEP_TOP_Z),
                    zone_pred=lambda x, y, z: 59.30 <= y <= 63.12,
                )
                flight_zone = [s for s in samples if 59.30 <= float(s["y"]) <= 63.12]
                an["flightZoneSamples"] = len(flight_zone)
                an["stepProbeSamples"] = sum(
                    1 for s in flight_zone
                    if "NW" in str(s.get("probeMesh") or "") and "STEPS" in str(s.get("probeMesh") or ""))
                an["maxLaneDeviation"] = round(
                    max((abs(float(s["x"]) - NW_GRAND_STEP_X) for s in samples), default=99.0), 4)
                end_zone = [s for s in samples
                            if (float(s["y"]) <= 59.30 if direction == "up" else float(s["y"]) >= 63.12)]
                an["endZoneSamples"] = len(end_zone)
                an["endZoneMaxDeviation"] = (
                    round(max((abs(float(s["z"]) - (NW_SPORTS_Z if direction == "up" else NW_GRAND_STEP_TOP_Z))
                               for s in end_zone), default=99.0), 4) if end_zone else None
                )
                an["snapCount"] = rec["summary"].get("snapCount")
                rec["analysis"] = an
                check(tag + ":completed_without_stall",
                      (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"], {
                          "reason": rec["reason"], "reached": rec["waypointsReached"],
                          "of": rec["waypointCount"], "wallSeconds": rec["wallSeconds"],
                      })
                check(tag + ":waypoint_height_exact", wps["allOk"], [
                    {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "ok")}
                    for c in wps["waypoints"] if not c["ok"]
                ])
                check(tag + ":all_12_tread_levels_hit",
                      an["levelsHit"] == NW_GRAND_STEP_N and an["unexpectedHeightCount"] == 0, an)
                check(tag + ":step_probe_is_ground_nw_steps",
                      an["flightZoneSamples"] >= 15 and an["stepProbeSamples"] >= 8, {
                          "flightZoneSamples": an["flightZoneSamples"],
                          "stepProbeSamples": an["stepProbeSamples"], "probeMeshes": an["probeMeshes"],
                      })
                check(tag + ":vertical_travel_1800mm",
                      abs(an["verticalTravelM"] - (NW_GRAND_STEP_TOP_Z - NW_SPORTS_Z)) <= 0.05, an)
                check(tag + ":reaches_" + ("terrace_2725" if direction == "up" else "apron_0925"),
                      abs(rec["summary"]["end"][2] - expect_end_z) <= 0.035
                      and (rec["summary"]["end"][1] >= NW_GRAND_STEP_END_Y - 0.3 if direction == "up"
                           else rec["summary"]["end"][1] <= NW_GRAND_STEP_START_Y + 0.3),
                      {"end": rec["summary"]["end"], "expectZ": expect_end_z})
                check(tag + ":end_zone_flat",
                      an["endZoneSamples"] >= 2 and an["endZoneMaxDeviation"] is not None
                      and an["endZoneMaxDeviation"] <= 0.04, an)
                check(tag + ":max_dz_per_sample", rec["summary"]["maxAbsDzPerSample"] <= 0.20, {
                    "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                })
                check(tag + ":lane_held", an["maxLaneDeviation"] <= 0.16, an)
                if direction == "down":
                    sc = int(rec["summary"].get("snapCount") or 0)
                    check(tag + ":twelve_step_down_snaps", 11 <= sc <= 15, {
                        "snapCount": sc, "expected": NW_GRAND_STEP_N,
                    })
                else:
                    check(tag + ":no_down_snap_while_ascending",
                          int(rec["summary"].get("snapCount") or 0) <= 4, {
                              "snapCount": rec["summary"].get("snapCount"),
                          })
                nw_report["grandStairs_" + direction] = {"end": rec["summary"]["end"], "analysis": an}

            # 5b. Alternate east ramp (Y=61.55, X -64.5 <-> -38.8, Z 0.900 <-> 2.725)
            for direction, start_pos, yaw, target_x in (
                ("up", [NW_RAMP_X_START, NW_RAMP_Y, NW_RAMP_Z_LOW], 90.0, NW_RAMP_X_END),
                ("down", [NW_RAMP_X_END, NW_RAMP_Y, NW_TERRACE_Z], 270.0, NW_RAMP_X_START),
            ):
                tag = "nw_east_ramp_" + direction
                st = teleport(page, start_pos, yaw, frames=6)
                check(tag + ":start_grounded", bool(st["grounded"])
                      and abs(st["playerBlender"][2] - start_pos[2]) <= 0.06, st)
                expect_end_z = NW_TERRACE_Z if direction == "up" else NW_RAMP_Z_LOW
                walk = run_walk(page, [{"x": target_x, "y": NW_RAMP_Y, "tol": 0.20, "label": "ramp_end"}],
                                timeout_s=30.0)
                rec = record_walk(tag, walk, {"kind": "nw_east_ramp", "direction": direction})
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                ramp = [s for s in samples if -61.95 <= float(s["x"]) <= -40.25]
                design_dev = [abs(float(s["z"]) - nw_ramp_h(float(s["x"]))) for s in ramp]
                sign_dir = 1.0 if direction == "up" else -1.0
                breaks = 0
                max_step = 0.0
                for a, b in zip(ramp, ramp[1:]):
                    dz = (float(b["z"]) - float(a["z"])) * sign_dir
                    max_step = max(max_step, abs(float(b["z"]) - float(a["z"])))
                    if dz < -0.004:
                        breaks += 1
                low_end = [float(s["z"]) for s in samples if float(s["x"]) <= -62.5]
                high_end = [float(s["z"]) for s in samples if float(s["x"]) >= -39.6]
                lane_dev = max((abs(float(s["y"]) - NW_RAMP_Y) for s in samples), default=99.0)
                an = {
                    "samples": len(samples),
                    "rampSamples": len(ramp),
                    "rampProbeMissing": sum(1 for s in ramp if not s.get("probeMesh")),
                    "probeMeshes": probe_meshes_of(samples),
                    "designMaxDeviation": round(max(design_dev), 4) if design_dev else None,
                    "monotonicBreaks": breaks,
                    "rampMaxStep": round(max_step, 4),
                    "lowEndZMin": round(min(low_end), 4) if low_end else None,
                    "lowEndZMax": round(max(low_end), 4) if low_end else None,
                    "highEndZMin": round(min(high_end), 4) if high_end else None,
                    "highEndZMax": round(max(high_end), 4) if high_end else None,
                    "minZ": rec["summary"]["min"][2],
                    "maxZ": rec["summary"]["max"][2],
                    "maxLaneDeviation": round(lane_dev, 4),
                }
                rec["analysis"] = an
                reached = (rec["summary"]["end"][0] >= NW_RAMP_X_END - 0.25 if direction == "up"
                           else rec["summary"]["end"][0] <= NW_RAMP_X_START + 0.25)
                check(tag + ":reached_endpoint", (not rec["timedOut"]) and reached
                      and abs(rec["summary"]["end"][1] - NW_RAMP_Y) <= 0.18, {"end": rec["summary"]["end"]})
                check(tag + ":ramp_probe_present_all",
                      an["rampSamples"] >= 20 and an["rampProbeMissing"] == 0, an)
                check(tag + ":follows_design_slope_1_to_12",
                      an["designMaxDeviation"] is not None and an["designMaxDeviation"] <= 0.035, an)
                check(tag + ":smooth_monotonic",
                      an["monotonicBreaks"] == 0 and an["rampMaxStep"] <= 0.06, an)
                check(tag + ":low_end_0900", an["lowEndZMin"] is not None
                      and 0.86 <= an["lowEndZMin"] and an["lowEndZMax"] <= 0.96, an)
                check(tag + ":high_end_2725", an["highEndZMin"] is not None
                      and 2.69 <= an["highEndZMin"] and an["highEndZMax"] <= 2.76, an)
                check(tag + ":end_z_matches",
                      abs(rec["summary"]["end"][2] - expect_end_z) <= 0.035, {
                          "end": rec["summary"]["end"], "expectZ": expect_end_z,
                      })
                check(tag + ":no_fall_below_terrace", an["minZ"] >= 0.85 and an["maxZ"] <= 2.78, an)
                check(tag + ":lane_held", an["maxLaneDeviation"] <= 0.16, an)
                nw_report["eastRamp_" + direction] = {"end": rec["summary"]["end"], "analysis": an}

            # 5c. East-edge return stair (X -16.15 north -> -14.35 south, Y 71.5..77.4, Z 2.725 <-> 0)
            def _return_levels(start_z: float, end_z: float, n: int = 9) -> list[float]:
                sign = 1.0 if end_z > start_z else -1.0
                return [start_z + sign * NW_RETURN_RISE * k for k in range(1, n + 1)]

            for direction, start_pos in (
                ("up", [NW_RETURN_X_E, NW_RETURN_Y_SOUTH, 0.0]),
                ("down", [NW_RETURN_X_W, NW_RETURN_Y_SOUTH, NW_TERRACE_Z]),
            ):
                tag = "nw_east_return_stair_" + direction
                st = teleport(page, start_pos, 0.0, frames=6)
                check(tag + ":start_grounded", bool(st["grounded"])
                      and abs(st["playerBlender"][2] - start_pos[2]) <= 0.06, st)
                if direction == "up":
                    path = [
                        {"x": NW_RETURN_X_E, "y": NW_RETURN_Y_NORTH, "tol": 0.24,
                         "label": "north_mid_landing", "expectZ": NW_RETURN_MID_Z,
                         "kind": "flight", "leg": "east_lower", "x_lane": NW_RETURN_X_E},
                        {"x": NW_RETURN_X_W, "y": NW_RETURN_Y_NORTH, "tol": 0.24,
                         "label": "north_mid_landing_west", "expectZ": NW_RETURN_MID_Z, "kind": "flat"},
                        {"x": NW_RETURN_X_W, "y": NW_RETURN_Y_SOUTH, "tol": 0.24,
                         "label": "south_top_platform", "expectZ": NW_TERRACE_Z,
                         "kind": "flight", "leg": "west_upper", "x_lane": NW_RETURN_X_W},
                    ]
                    seg_specs = {
                        0: (0.0, NW_RETURN_MID_Z, "east_lower"),
                        2: (NW_RETURN_MID_Z, NW_TERRACE_Z, "west_upper"),
                    }
                else:
                    path = [
                        {"x": NW_RETURN_X_W, "y": NW_RETURN_Y_NORTH, "tol": 0.24,
                         "label": "north_mid_landing", "expectZ": NW_RETURN_MID_Z,
                         "kind": "flight", "leg": "west_upper", "x_lane": NW_RETURN_X_W},
                        {"x": NW_RETURN_X_E, "y": NW_RETURN_Y_NORTH, "tol": 0.24,
                         "label": "north_mid_landing_east", "expectZ": NW_RETURN_MID_Z, "kind": "flat"},
                        {"x": NW_RETURN_X_E, "y": NW_RETURN_Y_SOUTH, "tol": 0.24,
                         "label": "south_ground_platform", "expectZ": 0.0,
                         "kind": "flight", "leg": "east_lower", "x_lane": NW_RETURN_X_E},
                    ]
                    seg_specs = {
                        0: (NW_TERRACE_Z, NW_RETURN_MID_Z, "west_upper"),
                        2: (NW_RETURN_MID_Z, 0.0, "east_lower"),
                    }
                walk = run_walk(page, path, timeout_s=30.0)
                rec = record_walk(tag, walk, {"kind": "nw_return_stair", "direction": direction})
                wps = waypoint_checks(path, walk)
                rec["waypointChecks"] = wps
                walk_common_checks(tag, rec)
                samples = walk.get("samples") or []
                flight_runs = []
                flights_ok = True
                for idx in sorted(seg_specs.keys()):
                    sz, ez, leg = seg_specs[idx]
                    seg = [s for s in samples if int(s.get("wp", -1)) == idx]
                    expected = _return_levels(sz, ez, 9)
                    an_f = analyze_step_run(seg, expected, sz, ez)
                    mid = [s for s in seg if 72.30 <= float(s["y"]) <= 76.70]
                    an_f.update({
                        "wpIndex": idx, "leg": leg, "startZ": sz, "endZ": ez,
                        "flightZoneSamples": len(mid),
                        "stepProbeSamples": sum(
                            1 for s in mid if "STAIR_E" in str(s.get("probeMesh") or "")),
                        "maxLaneDeviation": round(max(
                            (abs(float(s["x"]) - path[idx]["x_lane"]) for s in seg), default=99.0), 4),
                    })
                    an_f["travelOk"] = abs(an_f["verticalTravelM"] - abs(ez - sz)) <= 0.05
                    an_f["ok"] = (
                        an_f["levelsHit"] == 9 and an_f["unexpectedHeightCount"] == 0
                        and an_f["groundedAll"] and an_f["probeAll"] and an_f["travelOk"]
                        and an_f["samples"] >= 6 and an_f["maxLaneDeviation"] <= 0.26
                    )
                    if not an_f["ok"]:
                        flights_ok = False
                    flight_runs.append(an_f)
                end_z_expect = NW_TERRACE_Z if direction == "up" else 0.0
                rec["analysis"] = {
                    "flightRuns": flight_runs,
                    "endZ": rec["summary"]["end"][2],
                    "snapCount": rec["summary"].get("snapCount"),
                }
                check(tag + ":completed_all_waypoints",
                      (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"], {
                          "reason": rec["reason"], "reached": rec["waypointsReached"],
                          "of": rec["waypointCount"], "wallSeconds": rec["wallSeconds"],
                      })
                check(tag + ":waypoint_heights_exact", wps["allOk"], [
                    {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "ok")}
                    for c in wps["waypoints"] if not c["ok"]
                ])
                check(tag + ":two_flights_9_treads_each", flights_ok, flight_runs)
                check(tag + ":step_probe_is_ground_nw_stair_e",
                      all(r["stepProbeSamples"] >= 5 and r["flightZoneSamples"] >= 6
                          for r in flight_runs), [
                              {"leg": r["leg"], "zone": r["flightZoneSamples"],
                               "stepProbe": r["stepProbeSamples"]} for r in flight_runs
                          ])
                check(tag + ":reaches_end_z",
                      abs(rec["summary"]["end"][2] - end_z_expect) <= 0.03
                      and abs(rec["summary"]["end"][1] - NW_RETURN_Y_SOUTH) <= 0.35, {
                          "end": rec["summary"]["end"], "expectZ": end_z_expect,
                      })
                check(tag + ":never_below_ground", rec["summary"]["min"][2] >= -0.06, {
                    "minZ": rec["summary"]["min"][2],
                })
                check(tag + ":max_dz_per_sample", rec["summary"]["maxAbsDzPerSample"] <= 0.20, {
                    "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                })
                if direction == "down":
                    sc = int(rec["summary"].get("snapCount") or 0)
                    check(tag + ":eighteen_step_down_snaps", 16 <= sc <= 24, {
                        "snapCount": sc, "expected": 18,
                    })
                else:
                    check(tag + ":no_down_snap_while_ascending",
                          int(rec["summary"].get("snapCount") or 0) <= 4, {
                              "snapCount": rec["summary"].get("snapCount"),
                          })
                nw_report["returnStair_" + direction] = {
                    "end": rec["summary"]["end"], "flightRuns": flight_runs,
                }

            # 5d. Gym inclined stair (X -70.5 -> -51.5, Y=65.95, Z 2.725 -> 7.175)
            gym_levels = [
                NW_GYM_STAIR_FIRST_PLATFORM_Z + NW_GYM_STAIR_RISE * k
                for k in range(1, NW_GYM_STAIR_N + 1)
            ]
            tag = "nw_gym_inclined_stair_up"
            st = teleport(page, [NW_GYM_STAIR_X_START, NW_GYM_STAIR_Y, NW_GYM_STAIR_Z_START], 90.0, frames=6)
            check(tag + ":start_grounded", bool(st["grounded"])
                  and 2.68 <= st["playerBlender"][2] <= 2.90, st)
            path = [{"x": NW_GYM_STAIR_X_END, "y": NW_GYM_STAIR_Y, "tol": 0.22,
                     "label": "gym_upper_landing", "expectZ": NW_GYM_STAIR_TOP_Z}]
            walk = run_walk(page, path, timeout_s=45.0)
            rec = record_walk(tag, walk, {"kind": "nw_gym_stair"})
            wps = waypoint_checks(path, walk)
            rec["waypointChecks"] = wps
            walk_common_checks(tag, rec)
            samples = walk.get("samples") or []
            an = analyze_step_run(
                samples, gym_levels,
                NW_GYM_STAIR_Z_START, NW_GYM_STAIR_TOP_Z,
                allowed_extra=(NW_GYM_STAIR_Z_START, NW_GYM_STAIR_FIRST_PLATFORM_Z),
                level_tol=0.025, allowed_tol=0.028,
                zone_pred=lambda x, y, z: -69.55 <= x <= -53.45,
            )
            flight_zone = [s for s in samples if -69.55 <= float(s["x"]) <= -53.45]
            an["flightZoneSamples"] = len(flight_zone)
            an["stepProbeSamples"] = sum(
                1 for s in flight_zone if "STAIR_GYM" in str(s.get("probeMesh") or ""))
            an["maxLaneDeviation"] = round(
                max((abs(float(s["y"]) - NW_GYM_STAIR_Y) for s in samples), default=99.0), 4)
            end_zone = [s for s in samples if float(s["x"]) >= -52.0]
            an["endZoneSamples"] = len(end_zone)
            an["endZoneZMin"] = round(min((float(s["z"]) for s in end_zone), default=99.0), 4) if end_zone else None
            an["endZoneZMax"] = round(max((float(s["z"]) for s in end_zone), default=0.0), 4) if end_zone else None
            an["snapCount"] = rec["summary"].get("snapCount")
            rec["analysis"] = an
            check(tag + ":completed_without_stall",
                  (not rec["timedOut"]) and (not rec["stuck"]) and wps["allReached"], {
                      "reason": rec["reason"], "reached": rec["waypointsReached"],
                      "of": rec["waypointCount"], "wallSeconds": rec["wallSeconds"],
                  })
            check(tag + ":waypoint_height_exact", wps["allOk"], [
                {k: c[k] for k in ("label", "expectZ", "z", "zDelta", "reached", "ok")}
                for c in wps["waypoints"] if not c["ok"]
            ])
            check(tag + ":20_steps_all_levels_hit",
                  an["levelsHit"] == NW_GYM_STAIR_N and an["unexpectedHeightCount"] == 0, an)
            check(tag + ":step_probe_is_ground_nw_stair_gym",
                  an["flightZoneSamples"] >= 20 and an["stepProbeSamples"] >= 10, {
                      "flightZoneSamples": an["flightZoneSamples"],
                      "stepProbeSamples": an["stepProbeSamples"], "probeMeshes": an["probeMeshes"],
                  })
            check(tag + ":reaches_top_7175",
                  abs(rec["summary"]["end"][2] - NW_GYM_STAIR_TOP_Z) <= 0.03
                  and rec["summary"]["end"][0] <= NW_GYM_STAIR_X_END + 0.3, {
                      "end": rec["summary"]["end"], "expectZ": NW_GYM_STAIR_TOP_Z,
                  })
            check(tag + ":end_zone_flat_7175",
                  an["endZoneSamples"] >= 3 and an["endZoneZMin"] is not None
                  and 7.14 <= an["endZoneZMin"] and an["endZoneZMax"] <= 7.21, an)
            check(tag + ":lane_held", an["maxLaneDeviation"] <= 0.16, an)
            check(tag + ":max_dz_per_sample", rec["summary"]["maxAbsDzPerSample"] <= 0.30, {
                "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
            })
            check(tag + ":never_below_terrace", rec["summary"]["min"][2] >= 2.68, {
                "minZ": rec["summary"]["min"][2],
            })
            check(tag + ":no_down_snap_while_ascending",
                  int(rec["summary"].get("snapCount") or 0) <= 8, {
                      "snapCount": rec["summary"].get("snapCount"),
                  })
            nw_report["gymStair"] = {"end": rec["summary"]["end"], "analysis": an}

            # =============================================================
            # 6. 8# west double glass door steps + auditorium trigger (§1.2)
            # =============================================================
            print("\n--- 6. 8# west double glass door: 2 steps, auditorium trigger, closed door at X=80.45 ---")
            ehall_report: dict[str, Any] = {}
            results["ehallDoor"] = ehall_report
            tag = "ehall_west_double_door_steps"
            st = teleport(page, EHALL_DOOR_START, 90.0, frames=8)
            check(tag + ":start_grounded_at_0020",
                  bool(st["grounded"]) and abs(st["playerBlender"][2] - 0.02) <= 0.05
                  and abs(st["playerBlender"][0] - 78.5) <= 0.12, st)
            walk = run_walk(page, None, heading_deg=90.0, autopilot=False, timeout_s=3.0)
            rec = record_walk(tag, walk, {"kind": "ehall_west_door"})
            check(tag + ":grounded_all", rec["summary"]["count"] > 0 and rec["summary"].get("ungroundedCount", 1) == 0, rec["summary"])
            check(tag + ":probe_present_all", rec["summary"]["count"] > 0 and rec["summary"].get("probeMissingCount", 1) == 0, rec["summary"])
            check(tag + ":feet_match_probe", rec["summary"]["count"] > 0 and rec["summary"].get("probeMismatchCount", 1) == 0, rec["summary"])
            samples = walk.get("samples") or []
            max_x = max((float(s["x"]) for s in samples), default=0.0)
            min_z = min((float(s["z"]) for s in samples), default=99.0)
            max_z = max((float(s["z"]) for s in samples), default=0.0)
            lane_dev = max((abs(float(s["y"]) - 19.0) for s in samples), default=99.0)
            step_zone = [s for s in samples if float(s["x"]) >= 79.15]
            hits = {lvl: any(abs(float(s["z"]) - lvl) <= 0.022 for s in step_zone) for lvl in EHALL_STEP_ZS}
            top_landing = [float(s["z"]) for s in samples if float(s["x"]) >= 79.90]
            an_e = {
                "samples": len(samples),
                "maxX": round(max_x, 4),
                "minZ": round(min_z, 4),
                "maxZ": round(max_z, 4),
                "stepLevelsHit": {"0.160": hits.get(0.160), "0.300": hits.get(0.300)},
                "topLandingZMin": round(min(top_landing), 4) if top_landing else None,
                "topLandingZMax": round(max(top_landing), 4) if top_landing else None,
                "maxLaneDeviation": round(lane_dev, 4),
                "maxAbsDzPerSample": rec["summary"]["maxAbsDzPerSample"],
                "blockedFrames": rec["summary"].get("blockedFrames"),
                "probeMeshes": probe_meshes_of(samples),
            }
            rec["analysis"] = an_e
            ds = read_door_state(page)
            near = ds.get("nearest") if isinstance(ds.get("nearest"), dict) else None
            ehall_report["doorState"] = {"analysis": an_e, "door": ds}
            check(tag + ":climbs_two_steps_016_030", bool(hits.get(0.160)) and bool(hits.get(0.300)), an_e)
            check(tag + ":reaches_top_landing_030",
                  an_e["topLandingZMin"] is not None and an_e["topLandingZMin"] >= 0.27
                  and an_e["topLandingZMax"] <= 0.33 and max_x >= 79.9, an_e)
            check(tag + ":closed_glass_door_blocks_at_X8045",
                  max_x <= EHALL_DOOR_X - 0.30 and max_x >= 79.85, an_e)
            check(tag + ":grounded_no_fall", min_z >= -0.01 and max_z <= 0.34, an_e)
            check(tag + ":lane_held", an_e["maxLaneDeviation"] <= 0.16, an_e)
            check(tag + ":auditorium_door_triggers",
                  bool(near) and near.get("id") == "auditorium"
                  and abs(float(near["door"][0]) - 78.5) <= 1e-6
                  and abs(float(near["door"][1]) - 19.0) <= 1e-6
                  and abs(float(near["door"][2]) - 0.020) <= 1e-6, near)
            check(tag + ":prompt_mentions_auditorium",
                  (ds.get("promptHidden") is False) and "报告厅" in (ds.get("promptText") or ""),
                  {"hidden": ds.get("promptHidden"), "text": ds.get("promptText")})
            step_top = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [79.9, 19.0, 0.30], "to": [82.0, 19.0, 0.30]},
            )
            ehall_report["collisionStepTop"] = step_top
            check(tag + ":collision_step_blocked_at_door",
                  isinstance(step_top, dict) and step_top.get("blocked") is True
                  and float((step_top.get("final") or [99, 0, 0])[0]) <= 80.20, step_top)

            # =============================================================
            # 7. 5# east annex COLLIDE_ANNEX_B2 + minimap click + north walkway (§1.4)
            # =============================================================
            print("\n--- 7. 5# east annex COLLIDE_ANNEX_B2, minimap click drop & north walkway ---")
            annex_report: dict[str, Any] = {}
            results["annex"] = annex_report
            tag = "annex_b2_blocks_walk_to_88_49"
            st = teleport(page, [78.5, 49.0, 0.02], 90.0, frames=8)
            check(tag + ":start_grounded_west_of_annex",
                  bool(st["grounded"]) and float(st["playerBlender"][2]) <= 0.10, st)
            walk = run_walk(page, None, heading_deg=90.0, autopilot=False, timeout_s=2.6)
            rec = record_walk(tag, walk, {"kind": "annex_block"})
            check(tag + ":grounded_all", rec["summary"]["count"] > 0 and rec["summary"].get("ungroundedCount", 1) == 0, rec["summary"])
            check(tag + ":probe_present_all", rec["summary"]["count"] > 0 and rec["summary"].get("probeMissingCount", 1) == 0, rec["summary"])
            check(tag + ":feet_match_probe", rec["summary"]["count"] > 0 and rec["summary"].get("probeMismatchCount", 1) == 0, rec["summary"])
            samples = walk.get("samples") or []
            a_max_x = max((float(s["x"]) for s in samples), default=0.0)
            a_min_z = min((float(s["z"]) for s in samples), default=99.0)
            a_max_z = max((float(s["z"]) for s in samples), default=0.0)
            a_blocked = sum(1 for s in samples if s.get("blocked"))
            a_step = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [78.5, 49.0, 0.02], "to": [88.0, 49.0, 0.02]},
            )
            an_a = {
                "maxX": round(a_max_x, 4), "minZ": round(a_min_z, 4), "maxZ": round(a_max_z, 4),
                "blockedFrames": a_blocked, "collisionStep": a_step,
            }
            rec["analysis"] = an_a
            annex_report["walkBlock"] = an_a
            check(tag + ":blocked_before_annex_X80",
                  a_max_x <= 80.05 and isinstance(a_step, dict) and a_step.get("blocked") is True
                  and float((a_step.get("final") or [99, 0, 0])[0]) <= 80.05, an_a)
            check(tag + ":approached_annex_wall", a_max_x >= 79.35 and a_blocked >= 3, an_a)
            check(tag + ":grounded_near_0020", a_min_z >= -0.01 and a_max_z <= 0.09, an_a)

            tag = "annex_b2_minimap_click_88_49"
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
                " d.setFlying(false); d.setPerspective('first'); d.setHudVisible(true); }"
            )
            wait_frames(page, 4)
            page.evaluate("() => window.__campusDebug.teleportPlayerBlender([2.0, -82.0, 0.0], 0)")
            wait_frames(page, 6)
            page.click("#btn-minimap")
            page.wait_for_timeout(350)
            wait_frames(page, 5)
            canvas_rect = page.evaluate(
                """() => {
                  const c = document.getElementById('minimap-canvas');
                  if (!c) return null;
                  const r = c.getBoundingClientRect();
                  return { left: r.left, top: r.top, width: r.width, height: r.height,
                           open: Boolean(window.__campusDebug.getStats().minimapOpen) };
                }"""
            )
            check(tag + ":minimap_open_with_canvas",
                  isinstance(canvas_rect, dict) and canvas_rect.get("width", 0) > 100
                  and canvas_rect.get("height", 0) > 100 and bool(canvas_rect.get("open")), canvas_rect)
            if isinstance(canvas_rect, dict) and canvas_rect.get("width", 0) > 0:
                u = (88.0 - MINIMAP_BOUNDS["minX"]) / (MINIMAP_BOUNDS["maxX"] - MINIMAP_BOUNDS["minX"])
                v = (MINIMAP_BOUNDS["maxY"] - 49.0) / (MINIMAP_BOUNDS["maxY"] - MINIMAP_BOUNDS["minY"])
                cx = canvas_rect["left"] + u * canvas_rect["width"]
                cy = canvas_rect["top"] + v * canvas_rect["height"]
                page.mouse.click(cx, cy)
                wait_frames(page, 10)
                page.wait_for_timeout(300)
                mm = read_state(page)
                pb = mm["playerBlender"]
                an_m = {
                    "clickedClient": [round(cx, 2), round(cy, 2)],
                    "playerBlender": pb, "grounded": mm["grounded"],
                    "zone": mm["zone"], "minimapOpen": mm["minimapOpen"],
                }
                annex_report["minimapDrop"] = an_m
                check(tag + ":drops_safely_near_78_5_49_0020",
                      bool(mm["grounded"])
                      and abs(float(pb[0]) - ANNEX_SAFE_DROP[0]) <= 0.60
                      and abs(float(pb[1]) - ANNEX_SAFE_DROP[1]) <= 0.60
                      and 0.0 <= float(pb[2]) <= 0.07
                      and float(pb[0]) < ANNEX_RECT["minX"] - 0.25, an_m)
                check(tag + ":minimap_closed_after_drop", mm["minimapOpen"] is False, an_m)
            else:
                check(tag + ":drops_safely_near_78_5_49_0020", False, canvas_rect)

            tag = "annex_b2_north_walkway_Y53_56_clear"
            wclear = page.evaluate(
                "(a) => window.__campusDebug.testCollisionStep(a.from, a.to)",
                {"from": [80.5, 54.5, 0.05], "to": [95.5, 54.5, 0.05]},
            )
            annex_report["northWalkway"] = wclear
            check(tag, isinstance(wclear, dict) and wclear.get("blocked") is False
                  and abs(float(wclear.get("actualDistance", -9)) - 15.0) <= 0.05, wclear)

            # =============================================================
            # 8. resolveCampusZone checks (via getStats().zone) (§1.4)
            # =============================================================
            print("\n--- 8. resolveCampusZone checks ---")
            zones_report: dict[str, Any] = {"cases": {}}
            results["zones"] = zones_report

            def zone_at(tag: str, pos: list[float], mode: str, expected: Any) -> None:
                stz = teleport(page, pos, 0.0, frames=5)
                z = stz.get("zone")
                if mode == "eq":
                    ok = z == expected
                elif mode == "neq":
                    ok = bool(z) and z != expected
                elif mode == "contains_any":
                    ok = any(tok in str(z) for tok in expected)
                else:
                    ok = False
                zones_report["cases"][tag] = {
                    "pos": pos, "zone": z, "mode": mode, "expected": expected, "ok": ok,
                }
                check("zone:" + tag, ok, {"pos": pos, "zone": z, "expected": expected})

            zone_at("nw_grand_stairs", [-70.0, 61.0, 1.4], "eq", ZONE_NW)
            zone_at("nw_east_ramp", [-50.0, 61.5, 1.85], "eq", ZONE_NW)
            zone_at("basketball_south", [COURT_X, -31.6, COURT_FLOOR_Z], "eq", ZONE_BBALL)
            zone_at("basketball_north", [COURT_X, 41.0, COURT_FLOOR_Z], "eq", ZONE_BBALL)
            zone_at("basketball_outside_west_edge", [-23.8, -10.0, 0.9], "neq", ZONE_BBALL)
            for wing in TEACHING_WINGS:
                S = float(wing["S"])
                wkey = wing["key"]
                zone_at("wing_%s_corridor" % wkey, [45.0, S + 2.25, 0.42], "eq", wing["zone"])
                zone_at("wing_%s_west_ramp" % wkey, [18.0, S + 2.25, 0.2], "eq", wing["zone"])
                zone_at("wing_%s_east_link" % wkey, [71.0, S + 2.25, 0.26], "eq", wing["zone"])
            zone_at("ehall_branch_south_xy", [77.2, 19.0, 0.02], "eq", ZONE_8)
            zone_at("ehall_branch_north_xy", [77.2, 26.0, 0.02], "eq", ZONE_8)
            zone_at("main_bridge_axis", [BRIDGE_AXIS_X, 6.0, 4.27], "contains_any", ["连廊", "桥"])
            zone_at("annex_solid_88_49", [88.0, 49.0, 0.0], "contains_any", ["附楼", "辨"])
            # leave the player safely outside the annex solid
            teleport(page, [78.5, 49.0, 0.02], 0.0, frames=4)

            # =============================================================
            # 9. gym / canteen primary & secondary doors + interior cycles (§2)
            # =============================================================
            print("\n--- 9. gym/canteen primary & secondary doors, height filter, interior cycles ---")
            doors_report: dict[str, Any] = {"queries": {}, "cycles": {}}
            results["doors"] = doors_report
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
                " d.setFlying(false); d.setPerspective('first'); }"
            )
            wait_frames(page, 4)

            query_cases = [
                ("gym_secondary_at_7175", [-50.833, 65.90, 7.175], "gym", [-50.833, 65.90, 7.175], 1.4),
                ("gym_secondary_height_filtered_at_2725", [-50.833, 65.90, 2.725], None, None, None),
                ("gym_primary_at_2725", [-71.2, 64.8, 2.725], "gym", [-71.2, 64.8, 2.725], 3.0),
                ("canteen_secondary_at_2725", [-16.8, 69.65, 2.725], "canteen", [-16.8, 69.65, 2.725], 1.4),
                ("canteen_secondary_height_filtered_at_0000", [-16.8, 69.65, 0.0], None, None, None),
                ("canteen_primary_at_2725", [-44.0, 64.6, 2.725], "canteen", [-44.0, 64.6, 2.725], 3.0),
                ("office_primary_1f_b6", [36.0, -54.0, 0.0], "office", [36.0, -54.0, 0.0], 6.5),
                ("ehall_2f_branch_y19_no_false_trigger", [79.0, 19.0, ehall_branch_h(79.0)], None, None, None),
                ("ehall_2f_branch_y26_no_false_trigger", [79.0, 26.0, ehall_branch_h(79.0)], None, None, None),
            ]
            for qtag, qpos, exp_id, exp_door, exp_radius in query_cases:
                res_q = query_door(page, qpos)
                doors_report["queries"][qtag] = res_q
                if exp_id is None:
                    check("door_query:%s_is_null" % qtag, res_q is None, res_q)
                else:
                    ok_q = (
                        isinstance(res_q, dict) and res_q.get("id") == exp_id
                        and all(abs(float(res_q["door"][k]) - float(exp_door[k])) <= 1e-6 for k in range(3))
                        and abs(float(res_q.get("triggerRadius", -1)) - float(exp_radius)) <= 1e-6
                    )
                    check("door_query:%s" % qtag, ok_q, {
                        "got": res_q,
                        "expected": {"id": exp_id, "door": exp_door, "radius": exp_radius},
                    })

            tex_before_cycles = int(page.evaluate("() => window.__campusDebug.getStats().activeTextureCount"))
            results["textureDelta"]["beforeInteriorCycles"] = tex_before_cycles

            def door_cycle(
                key: str,
                interior_id: str,
                trigger_pos: list[float],
                start_z_range: tuple[float, float],
                return_pos: list[float],
                expected_label: str,
                yaw: float,
            ) -> None:
                tagc = "door_cycle_" + key
                stc = teleport(page, trigger_pos, yaw, frames=8)
                start_ok = (
                    bool(stc["grounded"])
                    and start_z_range[0] <= float(stc["playerBlender"][2]) <= start_z_range[1]
                )
                check(tagc + ":start_grounded", start_ok, stc)
                dsc = read_door_state(page)
                nearc = dsc.get("nearest") if isinstance(dsc.get("nearest"), dict) else None
                extc = dsc.get("extNearest") if isinstance(dsc.get("extNearest"), dict) else None
                check(tagc + ":nearest_door_is_" + interior_id,
                      bool(nearc) and nearc.get("id") == interior_id
                      and bool(extc) and extc.get("id") == interior_id,
                      {"nearest": nearc, "extNearest": extc})
                check(tagc + ":prompt_mentions_" + interior_id,
                      (dsc.get("promptHidden") is False)
                      and (expected_label in (dsc.get("promptText") or "")),
                      {"hidden": dsc.get("promptHidden"), "text": dsc.get("promptText")})
                page.keyboard.press("KeyE")
                entered = False
                try:
                    page.wait_for_function(
                        "(id) => window.__campusDebug.getActiveInterior() === id",
                        arg=interior_id, timeout=120000,
                    )
                    entered = True
                except PlaywrightError:
                    entered = False
                wait_frames(page, 8)
                inside = read_state(page)
                enter_ok = (
                    entered and inside["active"] == interior_id
                    and inside["packageName"] == "interiors/%s.glb" % interior_id
                    and bool(inside["grounded"])
                    and isinstance(inside["loadState"], dict)
                    and inside["loadState"].get("error") is None
                )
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
                wait_frames(page, 10)
                outside = read_state(page)
                opb = outside["playerBlender"]
                ret_ok = (
                    exited and outside["active"] is None
                    and outside["packageName"] == "campus_exterior.glb"
                    and bool(outside["grounded"])
                    and abs(float(opb[0]) - return_pos[0]) <= 0.25
                    and abs(float(opb[1]) - return_pos[1]) <= 0.25
                    and abs(float(opb[2]) - return_pos[2]) <= 0.16
                )
                cyc = {
                    "trigger": trigger_pos, "start": stc["playerBlender"], "door": nearc,
                    "enterOk": enter_ok,
                    "inside": {"active": inside["active"], "packageName": inside["packageName"],
                               "grounded": inside["grounded"]},
                    "exitOk": ret_ok,
                    "outside": {"playerBlender": opb, "active": outside["active"],
                                "packageName": outside["packageName"], "grounded": outside["grounded"]},
                    "expectedReturn": return_pos,
                }
                doors_report["cycles"][key] = cyc
                check(tagc + ":keyE_enters_" + interior_id, enter_ok, cyc["inside"])
                check(tagc + ":keyE_exits_to_unified_return", ret_ok, {
                    "outside": cyc["outside"], "expectedReturn": return_pos,
                })

            door_cycle("gym_primary", "gym", [-71.2, 64.8, 2.725], (2.68, 2.95), RETURN_GYM, "体育馆", 0.0)
            door_cycle("gym_secondary", "gym", [-50.833, 65.90, 7.175], (7.12, 7.24), RETURN_GYM, "体育馆", 180.0)
            door_cycle("canteen_primary", "canteen", [-44.0, 64.6, 2.725], (2.68, 2.78), RETURN_CANTEEN, "食堂", 0.0)
            door_cycle("canteen_secondary", "canteen", [-16.80, 69.65, 2.725], (2.68, 2.78), RETURN_CANTEEN, "食堂", 90.0)

            wait_frames(page, 20)
            page.wait_for_timeout(500)
            tex_after_cycles = int(page.evaluate("() => window.__campusDebug.getStats().activeTextureCount"))
            results["textureDelta"].update({
                "beforeInteriorCycles": tex_before_cycles,
                "afterInteriorCycles": tex_after_cycles,
                "delta": tex_after_cycles - tex_before_cycles,
                "note": "gym(主/次入口) + canteen(主/次入口) 共 4 次进出后 activeTextureCount 必须回到基线",
            })
            check("door_cycle:textures_released_zero_delta",
                  tex_after_cycles - tex_before_cycles == 0, {
                      "before": tex_before_cycles, "after": tex_after_cycles,
                      "delta": tex_after_cycles - tex_before_cycles,
                  })
            requested_basenames = sorted({
                u.split("/models/interiors/", 1)[1].split("?", 1)[0]
                for u in interior_reqs if "/models/interiors/" in u
            })
            check("door_cycle:only_canteen_and_gym_interiors_requested",
                  set(requested_basenames) <= {"canteen.glb", "gym.glb"}
                  and "canteen.glb" in requested_basenames and "gym.glb" in requested_basenames,
                  {"basenames": requested_basenames, "requestCount": len(interior_reqs)})

            # =============================================================
            # 10. All 10 check-ins (§1.4)
            # =============================================================
            print("\n--- 10. All 10 check-ins ---")
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
                " d.setFlying(false); d.setPerspective('first'); }"
            )
            wait_frames(page, 4)
            page.evaluate("() => window.__campusDebug.resetCheckins()")
            wait_frames(page, 4)
            checkins_report: dict[str, Any] = {"visited": {}, "radii": {}}
            results["checkins"] = checkins_report

            def pick_safe_ground(candidates: list[list[float]], max_z: float = 1.7) -> dict[str, Any] | None:
                for cx_, cy_ in candidates:
                    pr = page.evaluate(
                        "(a) => window.__campusDebug.probeGroundRaw(a[0], a[1], a[2])",
                        [cx_, cy_, 3.0],
                    )
                    if isinstance(pr, dict) and pr.get("hit") and pr.get("hitZBlender") is not None:
                        hz = float(pr["hitZBlender"])
                        mesh = str(pr.get("mesh") or "")
                        if (-0.08 <= hz <= max_z and "WATER" not in mesh and "INTERIOR" not in mesh
                                and "POND" not in mesh):
                            return {"x": float(cx_), "y": float(cy_), "z": round(hz, 3), "probe": pr}
                return None

            morning_pick = pick_safe_ground([
                [1.8, 43.8], [2.0, 42.0], [0.5, 46.0], [-1.0, 48.0], [5.0, 40.0],
                [3.0, 38.5], [6.5, 49.5], [9.0, 47.0], [10.0, 44.0], [-1.5, 41.0],
            ])
            confucius_pick = pick_safe_ground([
                [6.8, 3.5], [5.0, 8.0], [8.8, 8.0], [3.5, 5.5], [10.0, 6.5],
                [4.5, 9.5], [6.8, 11.5], [10.5, 8.5], [3.0, 10.0], [8.0, 12.0],
            ])
            checkins_report["picked"] = {"morning_pond": morning_pick, "confucius_plaza": confucius_pick}

            checkin_radii = {
                "main_gate": 8.5,
                "motto_pond": 8.0,
                "lushan_hall": 9.5,
                "deer_garden": 9.5,
                "auditorium_door": 8.5,
                "flag_terrace": 10.0,
                "morning_pond": 9.0,
                "nw_complex_door": 10.5,
                "confucius_plaza": 8.5,
                "back_gate_boulder": 10.0,
            }
            checkins_report["radii"] = checkin_radii
            checkin_specs = [
                ("main_gate", [2.0, -82.0, 0.0], [2.0, -82.0, 0.0]),
                ("motto_pond", [-5.5, -55.0, 0.0], [1.5, -55.0, 0.0]),
                ("lushan_hall", [17.5, -62.0, 0.0], [22.0, -62.0, 0.0]),
                ("deer_garden", [90.0, -32.0, 0.0], [90.0, -32.0, 0.0]),
                ("auditorium_door", [78.5, 19.0, 0.02], [78.5, 19.0, 0.02]),
                ("flag_terrace", [-57.6, -48.5, 0.95], [-59.0, -52.5, 0.9]),
                ("morning_pond",
                 [morning_pick["x"], morning_pick["y"], morning_pick["z"]] if morning_pick else [5.0, 45.5, 0.0],
                 [5.0, 45.5, 0.0]),
                ("nw_complex_door", [-44.0, 64.0, 2.725], [-44.0, 64.0, 2.725]),
                ("confucius_plaza",
                 [confucius_pick["x"], confucius_pick["y"], confucius_pick["z"]] if confucius_pick else [6.8, 6.5, 0.0],
                 [6.8, 6.5, 0.0]),
                ("back_gate_boulder", [-6.2, 83.5, 0.0], [-1.0, 82.0, 0.0]),
            ]
            for cid, pos, landmark_pos in checkin_specs:
                tag = "checkin_" + cid
                stc = teleport(page, pos, 0.0, frames=8)
                cs = page.evaluate("() => window.__campusDebug.getCheckinState()")
                visited = cs.get("visited") or []
                dist = math.hypot(pos[0] - landmark_pos[0], pos[1] - landmark_pos[1])
                ok_c = (
                    cid in visited and bool(stc["grounded"])
                    and dist <= checkin_radii[cid]
                )
                extra: dict[str, Any] = {}
                if cid == "lushan_hall":
                    px, py = float(stc["playerBlender"][0]), float(stc["playerBlender"][1])
                    outside_cube = not (20.5 <= px <= 34.5 and -72.0 <= py <= -60.4)
                    outside_shell = not (24.0 <= px <= 96.0 and -70.0 <= py <= -54.0)
                    extra = {
                        "outsideGlassCube": outside_cube, "outsideShellFootprint": outside_shell,
                        "groundedZ": stc["playerBlender"][2],
                        "lastGroundedMesh": stc.get("lastGroundedMesh"),
                    }
                    ok_c = ok_c and outside_cube and outside_shell and float(stc["playerBlender"][2]) <= 0.12
                if cid == "auditorium_door":
                    ok_c = ok_c and abs(float(stc["playerBlender"][2]) - 0.02) <= 0.06
                if cid == "nw_complex_door":
                    ok_c = ok_c and abs(float(stc["playerBlender"][2]) - 2.725) <= 0.05
                rec_c = {
                    "pos": pos, "landmarkPos": landmark_pos, "distanceM": round(dist, 3),
                    "radius": checkin_radii[cid],
                    "state": {"playerBlender": stc["playerBlender"], "grounded": stc["grounded"],
                              "zone": stc["zone"]},
                    "checkinState": cs, "extra": extra, "ok": ok_c,
                }
                checkins_report["visited"][cid] = rec_c
                check(tag + ":visited_grounded_in_radius", ok_c, rec_c)
            final_checkins = page.evaluate("() => window.__campusDebug.getCheckinState()")
            checkins_report["final"] = final_checkins
            check("checkin:all_10_visited",
                  final_checkins.get("total") == 10 and final_checkins.get("count") == 10
                  and all(cid in (final_checkins.get("visited") or []) for cid, _, _ in checkin_specs),
                  final_checkins)

            # =============================================================
            # 11. Eight GPU screenshots -> screenshots/r2_w1b/
            # =============================================================
            print("\n--- 11. GPU screenshots -> screenshots/r2_w1b/ ---")
            page.evaluate(
                "() => { const d = window.__campusDebug; if (d.getActiveInterior()) d.exitInterior();"
                " d.setFlying(false); d.setPerspective('first'); d.setMood('morning'); }"
            )
            wait_frames(page, 25)
            page.wait_for_timeout(500)
            page.evaluate("() => window.__campusDebug.setHudVisible(false)")
            page.evaluate(CLEAN_UI_JS)
            wait_frames(page, 15)
            shots_report: list[dict[str, Any]] = []
            results["screenshots"] = shots_report
            for shot in R2_W1B_SHOTS:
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
                fresh = out.exists() and (
                    not existed_before
                    or (out.stat().st_mtime > before_mtime and out.stat().st_mtime >= started - 1)
                )
                cam_reported = page.evaluate("() => window.__campusDebug.getStats().cameraBlender")
                ok_pos = (
                    isinstance(cam_reported, list) and len(cam_reported) == 3
                    and all(abs(float(cam_reported[k]) - shot["pos"][k]) <= 0.05 for k in range(3))
                )
                rec_shot = {
                    "name": shot["name"], "path": str(out),
                    "relativePath": "screenshots/r2_w1b/" + shot["name"],
                    "bytes": size,
                    "sha256": w1a.sha256_file(out) if out.exists() else None,
                    "freshlyWritten": bool(fresh), "cameraSet": bool(cam_ok),
                    "pos": shot["pos"], "target": shot["target"],
                    "cameraReportedBlender": cam_reported, "reference": shot["ref"],
                    "inOutputDir": out.parent == SHOT_DIR,
                }
                shots_report.append(rec_shot)
                check("shot:" + shot["name"],
                      bool(cam_ok) and size > 5000 and fresh and ok_pos and rec_shot["inOutputDir"],
                      {"bytes": size, "fresh": bool(fresh), "cameraReportedBlender": cam_reported})
            check("shots:all_8_written", len(shots_report) == 8
                  and all(s["bytes"] > 5000 for s in shots_report),
                  {"count": len(shots_report)})

            # =============================================================
            # 12. Final error audit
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
            interior_req_basenames = sorted({
                u.split("/models/interiors/", 1)[1].split("?", 1)[0]
                for u in interior_reqs if "/models/interiors/" in u
            })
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
                "interiorRequestBasenames": interior_req_basenames,
                "audioRequests": audio_reqs,
            }
            check("errors:zero_console_errors", len(console_errors) == 0, {"errors": console_errors[:8]})
            check("errors:zero_page_errors", len(page_errors) == 0, {"errors": page_errors[:8]})
            check("errors:zero_debug_errors", int(final["errorCount"]) == 0, {"errors": final["errors"][:8]})
            check("errors:zero_http_errors", len(bad_responses) == 0, {"responses": bad_responses[:8]})
            check("errors:zero_failed_requests", len(failed_reqs) == 0, {"requests": failed_reqs[:8]})
            check("errors:zero_external_requests", len(external_reqs) == 0, {"urls": external_reqs[:8]})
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
    print("\nR2 W1-B VERIFY: %s" % ("ALL PASS" if results["passed"] else "FAILED"))
    print("  checks: %d passed / %d failed  (%ss)" % (npass, nfail, results["durationSec"]))
    print("  report: %s" % REPORT_PATH)
    if nfail:
        for name, c in results["checks"].items():
            if not c["ok"]:
                print("  FAILED: %s" % name)
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run_verify())
