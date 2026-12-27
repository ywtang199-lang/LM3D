"""Canonical shared architectural masters for V2 Stage 2 Module 1 (five teaching blocks).

``TeachingKit(mats, storage_col)`` builds each master **once** on a clean
``ArchMesh`` (beveled solids, profiled sweeps, chamfered reveals) with no
modifiers, caches the resulting ``bpy.types.Mesh`` and places every repeated
element as a transform-only shared instance named
``INST_ARCH_<module>_<bid>_<index>`` grouped under an
``INST_ARCH_<module>_<bid>`` parent empty so Blender's glTF exporter can emit
``EXT_mesh_gpu_instancing`` batches with zero mesh duplication and zero
negative scales.

Master orientation contract (docs/V2_STAGE2_MODULE1_PLAN.md):
    Y-facing masters look toward **-Y**.  North-facing placement = yaw π,
    east = +π/2, west = -π/2.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Callable

import bpy
from mathutils import Vector

from .arch_profiles import ArchMesh
from .common import create_empty, mesh_triangle_count, place_instance

# ---------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------


def _oct_rect(x0: float, x1: float, y0: float, y1: float, c: float) -> list[tuple[float, float]]:
    """Chamfered rectangle (8-point) polygon in (x, y)."""
    return [
        (x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c),
    ]


def _quad_y(x0: float, x1: float, y: float, z0: float, z1: float) -> list[tuple[float, float, float]]:
    """Vertices for a quad facing -Y (outward south)."""
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def _safe_tag(s: str | None) -> str:
    if not s:
        return ""
    return re.sub(r"[^0-9A-Za-z_]+", "_", str(s)).strip("_")


# ---------------------------------------------------------------------------
# Window masters (exterior brick / interior plaster variants share one builder)
# ---------------------------------------------------------------------------

def _make_window_mesh(kit: "TeachingKit", key: str, W: float, H: float, *, style: str, tri_limit: int = 300) -> bpy.types.Mesh:
    m = kit.mats
    if style == "exterior":
        reveal_mat = m["brick_warm"]
        sill_mat = m["stone_light"]
        lintel_mat = m["brick_dark"]
    elif style == "portal_cream":
        reveal_mat = m["stone_warm"]
        sill_mat = m["stone_light"]
        lintel_mat = None
    elif style == "portal_white":
        reveal_mat = m["int_wall_white"]
        sill_mat = m["stone_light"]
        lintel_mat = None
    else:
        reveal_mat = m["int_wall_white"]
        sill_mat = m["stone_light"]
        lintel_mat = None
    frame_mat = m["metal_dark"]
    glass_mat = m["glass_blue"]
    am = ArchMesh(f"ARCH_{key}", (reveal_mat, sill_mat, frame_mat, glass_mat, m["brick_dark"], m["int_wall_white"], m["metal_dark"], m["stone_warm"]))
    hw = W * 0.5

    # 1) Brick / plaster reveal (4 inward walls with subtle arris chamfer).
    am.reveal((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), W, H, 0.28, reveal_mat, bevel=0.012)

    # 2) Sloped stone sill with underside drip groove (滴水线).
    sill_poly = [
        (0.210, 0.015), (-0.060, 0.001), (-0.066, -0.005), (-0.066, -0.071),
        (-0.060, -0.077), (-0.038, -0.077), (-0.038, -0.065), (-0.024, -0.065),
        (-0.024, -0.077), (0.210, -0.077),
    ]
    am.extrude_x(-(hw + 0.08), hw + 0.08, sill_poly, sill_mat, caps=True)

    # 3) Dark brick soldier-course lintel with chamfered underside (exterior only).
    if lintel_mat is not None:
        lintel_poly = [
            (-0.016, H + 0.008), (-0.008, H), (0.060, H), (0.060, H + 0.21), (-0.016, H + 0.21),
        ]
        am.extrude_x(-(hw + 0.07), hw + 0.07, lintel_poly, lintel_mat, caps=True)

    # 4) Outer perimeter frame (closed mitred ring, 4 mm outer arris chamfer).
    frame_sec = [
        (0.0, 0.124), (0.004, 0.120), (0.051, 0.120), (0.055, 0.124), (0.055, 0.195), (0.0, 0.195),
    ]
    am.sweep([(-hw, 0.0, 0.0), (hw, 0.0, 0.0), (hw, 0.0, H), (-hw, 0.0, H)], frame_sec, (0.0, 1.0, 0.0), frame_mat, closed=True, caps=False, tile=1.0)

    # 5) Stepped inner sash ring (recessed 70 mm behind frame face).
    z_tr = 0.68 * H
    xs = hw - 0.055
    z_s0 = 0.055
    z_s1 = z_tr - 0.030
    sash_sec = [(0.0, 0.190), (0.038, 0.190), (0.038, 0.226), (0.0, 0.226)]
    am.sweep([(-xs, 0.0, z_s0), (xs, 0.0, z_s0), (xs, 0.0, z_s1), (-xs, 0.0, z_s1)], sash_sec, (0.0, 1.0, 0.0), frame_mat, closed=True, caps=False, tile=1.0)

    # 6) Center vertical mullion (proud nose).
    mull_xy = [(-0.032, 0.116), (-0.028, 0.112), (0.028, 0.112), (0.032, 0.116), (0.032, 0.192), (-0.032, 0.192)]
    am.extrude_z(0.050, H - 0.050, mull_xy, frame_mat, caps=True)

    # 7) Primary horizontal transom bar at 0.68 H.
    trans_yz = [
        (0.112, z_tr - 0.026), (0.116, z_tr - 0.030), (0.190, z_tr - 0.030),
        (0.190, z_tr + 0.030), (0.116, z_tr + 0.030), (0.112, z_tr + 0.026),
    ]
    am.extrude_x(-(xs + 0.005), xs + 0.005, trans_yz, frame_mat, caps=True)

    # 8) Two secondary vertical sash stiles splitting the lower tier into 4 columns.
    xs2 = xs * 0.5
    for sx in (-xs2, xs2):
        stile_xy = [
            (sx - 0.019, 0.194), (sx - 0.015, 0.190), (sx + 0.015, 0.190),
            (sx + 0.019, 0.194), (sx + 0.019, 0.226), (sx - 0.019, 0.226),
        ]
        am.extrude_z(z_s0 + 0.036, z_s1 - 0.036, stile_xy, frame_mat, caps=True)

    # 9) Three slim interior safety bars behind the lower sash (in front of glass).
    for zb in (0.28, 0.54, 0.80):
        if zb + 0.02 > H - 0.08:
            continue
        bar_yz = [(0.228, zb - 0.008), (0.244, zb - 0.008), (0.244, zb + 0.008), (0.228, zb + 0.008)]
        am.extrude_x(-xs, xs, bar_yz, frame_mat, caps=True)

    # 10) Recessed glass plane (single outward-facing quad, metric UV).
    gx0, gx1 = -(hw - 0.02), (hw - 0.02)
    gz0, gz1 = 0.02, H - 0.02
    uv = [(0.0, 0.0), (W / 2.5, 0.0), (W / 2.5, H / 2.5), (0.0, H / 2.5)]
    am.quad((gx0, 0.246, gz0), (gx1, 0.246, gz0), (gx1, 0.246, gz1), (gx0, 0.246, gz1), glass_mat, uv=uv)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# 2F-5F open-air corridor masters
# ---------------------------------------------------------------------------

CLEAR_BAY = 39.2 / 9.0 - 0.44  # 3.91556 m between brick pier cheeks
HALF_CLEAR = CLEAR_BAY * 0.5


def _make_corridor_bay(kit: "TeachingKit", key: str, door_bay: bool, tri_limit: int = 200) -> bpy.types.Mesh:
    m = kit.mats
    stone, conc, mw, led = m["stone_light"], m["concrete_dark"], m["metal_white"], m["int_led_panel"]
    am = ArchMesh(f"ARCH_{key}", (stone, conc, mw, led))
    hc = HALF_CLEAR
    yb = 0.85  # back wall face plane (local y)

    def wainscot(xa: float, xb: float, zt: float) -> None:
        if xb - xa < 0.01:
            return
        if zt >= 1.34:
            poly = [(yb, 0.26), (yb, 1.36), (yb - 0.002, 1.36), (yb - 0.017, 1.345), (yb - 0.017, 0.26)]
        else:
            poly = [(yb, 0.26), (yb, zt), (yb - 0.017, zt), (yb - 0.017, 0.26)]
        am.extrude_x(xa, xb, poly, stone, caps=False)

    def baseboard(xa: float, xb: float) -> None:
        if xb - xa < 0.01:
            return
        poly = [(yb, 0.16), (yb, 0.26), (yb - 0.022, 0.26), (yb - 0.022, 0.16)]
        am.extrude_x(xa, xb, poly, conc, caps=False)

    if not door_bay:
        wx0, wx1 = -1.10, 1.10
    else:
        wx0, wx1 = -1.352, 0.748

    # Stone wainscot below + flanking the classroom window.
    wainscot(wx0, wx1, 1.21)
    wainscot(-hc, wx0, 1.36)
    if not door_bay:
        wainscot(wx1, hc, 1.36)
    # Dark granite baseboard.
    baseboard(wx0, wx1)
    baseboard(-hc, wx0)
    if not door_bay:
        baseboard(wx1, hc)

    # Flush ceiling LED fixture (white chamfered bezel + recessed emissive diffuser).
    ly0, ly1 = -0.355, -0.115
    bezel_poly = [
        (ly0, 3.710), (ly0, 3.690), (ly0 + 0.015, 3.685), (ly1 - 0.015, 3.685),
        (ly1, 3.690), (ly1, 3.710),
    ]
    am.extrude_x(-0.74, 0.74, bezel_poly, mw, caps=True)
    # Emissive diffuser facing down (-Z).
    am.quad((-0.69, -0.325, 3.684), (-0.69, -0.145, 3.684), (0.69, -0.145, 3.684), (0.69, -0.325, 3.684), led)
    return am.finish(tri_limit=tri_limit)


def _make_corridor_door_upper(kit: "TeachingKit", key: str, tri_limit: int = 160) -> bpy.types.Mesh:
    m = kit.mats
    metal, wood, glass, steel = m["metal_dark"], m["corridor_door_wood"], m["glass_blue"], m["int_steel"]
    navy, exitg, mw = m["navy_accent"], m["int_exit_green"], m["metal_white"]
    am = ArchMesh(f"ARCH_{key}", (metal, wood, glass, steel, navy, exitg, mw))

    # Architrave jambs + lintel.
    left = [(-0.595, 0.0), (-0.595, -0.032), (-0.588, -0.040), (-0.525, -0.040), (-0.525, 0.0)]
    right = [(0.525, 0.0), (0.525, -0.040), (0.588, -0.040), (0.595, -0.032), (0.595, 0.0)]
    am.extrude_z(0.0, 2.45, left, metal, caps=False)
    am.extrude_z(0.0, 2.45, right, metal, caps=False)
    lintel = [(0.0, 2.45), (-0.040, 2.45), (-0.040, 2.512), (-0.032, 2.52), (0.0, 2.52)]
    am.extrude_x(-0.595, 0.595, lintel, metal, caps=False)

    # Door leaf (solid 12 mm recessed-panel wood leaf + raised side stiles).
    am.extrude_z(0.005, 2.08, [(-0.525, 0.003), (-0.525, -0.032), (0.525, -0.032), (0.525, 0.003)], wood, caps=True)
    am.quad((-0.44, -0.035, 0.14), (-0.37, -0.035, 0.14), (-0.37, -0.035, 1.96), (-0.44, -0.035, 1.96), wood)
    am.quad((0.37, -0.035, 0.14), (0.44, -0.035, 0.14), (0.44, -0.035, 1.96), (0.37, -0.035, 1.96), wood)
    # Vertical vision lite with dark bead + glass.
    am.quad((-0.17, -0.034, 1.15), (0.17, -0.034, 1.15), (0.17, -0.034, 1.81), (-0.17, -0.034, 1.81), metal)
    am.quad((-0.14, -0.036, 1.18), (0.14, -0.036, 1.18), (0.14, -0.036, 1.78), (-0.14, -0.036, 1.78), glass)
    # Transom above leaf (dark frame + glass).
    am.quad((-0.525, -0.006, 2.08), (0.525, -0.006, 2.08), (0.525, -0.006, 2.45), (-0.525, -0.006, 2.45), metal)
    am.quad((-0.485, -0.008, 2.12), (0.485, -0.008, 2.12), (0.485, -0.008, 2.41), (-0.485, -0.008, 2.41), glass)
    # Stainless lever handle + rose.
    am.quad((0.36, -0.034, 0.94), (0.42, -0.034, 0.94), (0.42, -0.034, 1.10), (0.36, -0.034, 1.10), steel)
    am.extrude_x(0.24, 0.40, [(-0.072, 0.995), (-0.058, 0.995), (-0.058, 1.011), (-0.072, 1.011)], steel, caps=True)
    # Silver-framed class plaque above lintel + framed green EXIT sign clear of architrave.
    am.quad((-0.23, -0.026, 2.56), (0.23, -0.026, 2.56), (0.23, -0.026, 2.76), (-0.23, -0.026, 2.76), mw)
    am.quad((-0.21, -0.030, 2.58), (0.21, -0.030, 2.58), (0.21, -0.030, 2.74), (-0.21, -0.030, 2.74), navy)
    am.quad((-0.90, -0.010, 0.43), (-0.60, -0.010, 0.43), (-0.60, -0.010, 0.63), (-0.90, -0.010, 0.63), mw)
    am.quad((-0.88, -0.014, 0.45), (-0.62, -0.014, 0.45), (-0.62, -0.014, 0.61), (-0.88, -0.014, 0.61), exitg)
    return am.finish(tri_limit=tri_limit)


def _make_corridor_rail(kit: "TeachingKit", key: str, tri_limit: int = 440) -> bpy.types.Mesh:
    m = kit.mats
    metal, conc = m["metal_dark"], m["concrete_dark"]
    am = ArchMesh(f"ARCH_{key}", (metal, conc))
    hx = HALF_CLEAR
    # The 0.49 x 0.63 m granite base collar projects 25 mm inside each bay; the lower shoe rail and
    # its bottom mounting plates stop on the collar cheek (module 1 hotfix) so nothing interpenetrates.
    hx_shoe = hx - 0.025

    # Profiled octagonal-oval top handrail (top at 1.10 m).
    hand_yz = [
        (-0.032, 1.069), (-0.032, 1.089), (-0.022, 1.100), (0.022, 1.100),
        (0.032, 1.089), (0.032, 1.069), (0.022, 1.058), (-0.022, 1.058),
    ]
    hand_sec = [(-y, z) for (y, z) in hand_yz]
    am.sweep([(-hx, 0.0, 0.0), (hx, 0.0, 0.0)], hand_sec, (0.0, 0.0, 1.0), metal, caps=True, tile=1.0)
    # Upper sub-rail + lower shoe rail.
    am.extrude_x(-hx, hx, [(-0.018, 0.887), (0.018, 0.887), (0.018, 0.913), (-0.018, 0.913)], metal, caps=True)
    am.extrude_x(-hx_shoe, hx_shoe, [(-0.026, 0.080), (0.026, 0.080), (0.026, 0.110), (-0.026, 0.110)], metal, caps=True)

    # 20 hexagonal vertical pickets (~184 mm OC, ends embedded cleanly in lower/upper rails).
    n_pk = 20
    for k in range(n_pk):
        px = -1.75 + k * (3.50 / (n_pk - 1))
        am.cylinder((px, 0.0, 0.10), (px, 0.0, 0.892), 0.0105, 0.0105, metal, segments=6, cap=False, smooth=False)

    # 2 structural stanchions running full height into the top handrail + bolted base anchor plates.
    for sx in (-hx / 3.0, hx / 3.0):
        am.extrude_z(0.012, 1.066, [(sx - 0.0225, -0.0225), (sx + 0.0225, -0.0225), (sx + 0.0225, 0.0225), (sx - 0.0225, 0.0225)], metal, caps=False)
        am.extrude_z(0.0, 0.012, [(sx - 0.055, -0.055), (sx + 0.055, -0.055), (sx + 0.055, 0.055), (sx - 0.055, 0.055)], conc, caps=True)

    # 6 side pier wall-mount flange plates (shoe rail, sub-rail, and top handrail on both cheeks).
    # The bottom shoe-rail plates land on the granite collar cheek (hx_shoe); upper plates seat on
    # the brick column cheek (hx).
    for sgn in (-1.0, 1.0):
        for zc in (0.095, 0.900, 1.079):
            if zc < 0.18:
                xa, xb = (hx_shoe - 0.012, hx_shoe) if sgn > 0 else (-hx_shoe, -hx_shoe + 0.012)
            else:
                xa, xb = (hx - 0.012, hx) if sgn > 0 else (-hx, -hx + 0.012)
            plate = [(-0.045, zc - 0.045), (0.045, zc - 0.045), (0.045, zc + 0.045), (-0.045, zc + 0.045)]
            am.extrude_x(xa, xb, plate, metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_corridor_pier_trim(kit: "TeachingKit", key: str, tri_limit: int = 80) -> bpy.types.Mesh:
    m = kit.mats
    conc = m["concrete_dark"]
    am = ArchMesh(f"ARCH_{key}", (conc,))
    # Chamfered granite base collar 0.49 x 0.63 x 0.18: uniform 25 mm skirt around the
    # 0.44 x 0.58 m freestanding 2F-5F column (placed at y0 - 1.405 -> spans y0 - 1.405 .. y0 - 0.775).
    am.solid((-0.245, 0.0, 0.0), (0.245, 0.63, 0.18), conc, bevel=0.012, segments=1)
    return am.finish(tri_limit=tri_limit)


def _make_planter(kit: "TeachingKit", key: str, tri_limit: int = 80) -> bpy.types.Mesh:
    m = kit.mats
    pot, leaf = m["brick_dark"], m["leaf_canna"]
    am = ArchMesh(f"ARCH_{key}", (pot, leaf))
    # Octagonal terracotta pot 0.34 x 0.24 x 0.24.
    oct_xy = _oct_rect(-0.17, 0.17, -0.12, 0.12, 0.035)
    am.extrude_z(0.0, 0.24, oct_xy, pot, caps=True)
    # Soil cap slightly recessed dark rim.
    rim_xy = _oct_rect(-0.155, 0.155, -0.105, 0.105, 0.03)
    am.extrude_z(0.24, 0.252, rim_xy, m["concrete_dark"], caps=True)
    # Two crossed botanical leaf-spray cards (alpha-cutout material, [0,1] UV).
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    am.quad((-0.23, 0.0, 0.20), (0.23, 0.0, 0.20), (0.23, 0.0, 0.70), (-0.23, 0.0, 0.70), leaf, uv=uv)
    am.quad((0.0, 0.21, 0.20), (0.0, -0.21, 0.20), (0.0, -0.21, 0.70), (0.0, 0.21, 0.70), leaf, uv=uv)
    return am.finish(tri_limit=tri_limit)


def _make_corridor_desk(kit: "TeachingKit", key: str, tri_limit: int = 90) -> bpy.types.Mesh:
    m = kit.mats
    pine, metal = m["int_pine_wood"], m["metal_dark"]
    am = ArchMesh(f"ARCH_{key}", (pine, metal))
    # Honey-oak desk top + steel sled panels.
    am.extrude_z(0.72, 0.76, [(-0.36, -0.25), (0.36, -0.25), (0.36, 0.25), (-0.36, 0.25)], pine, caps=True)
    for sx in (-0.32, 0.32):
        am.extrude_z(0.0, 0.72, [(sx - 0.02, -0.22), (sx + 0.02, -0.22), (sx + 0.02, 0.22), (sx - 0.02, 0.22)], metal, caps=True)
    # Contoured oak chair tucked behind (+Y) the desk.
    am.extrude_z(0.42, 0.46, [(-0.21, 0.28), (0.21, 0.28), (0.21, 0.66), (-0.21, 0.66)], pine, caps=True)
    am.extrude_z(0.46, 0.88, [(-0.21, 0.62), (0.21, 0.62), (0.21, 0.66), (-0.21, 0.66)], pine, caps=True)
    for sx in (-0.19, 0.19):
        am.extrude_z(0.0, 0.42, [(sx - 0.015, 0.30), (sx + 0.015, 0.30), (sx + 0.015, 0.62), (sx - 0.015, 0.62)], metal, caps=True)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# 1F open-air corridor masters
# ---------------------------------------------------------------------------

def _make_corridor_door_1f(kit: "TeachingKit", key: str, tri_limit: int = 200) -> bpy.types.Mesh:
    m = kit.mats
    metal, wood, glass, steel = m["metal_dark"], m["corridor_door_wood"], m["glass_blue"], m["int_steel"]
    navy, exitg, mw = m["navy_accent"], m["int_exit_green"], m["metal_white"]
    am = ArchMesh(f"ARCH_{key}", (metal, wood, glass, steel, navy, exitg, mw))

    # Dark-mahogany architrave jambs (75 mm face, 40 mm proud, chamfered) + lintel.
    left = [(-0.645, 0.0), (-0.645, -0.032), (-0.637, -0.040), (-0.570, -0.040), (-0.570, 0.0)]
    right = [(0.570, 0.0), (0.570, -0.040), (0.637, -0.040), (0.645, -0.032), (0.645, 0.0)]
    am.extrude_z(0.0, 2.42, left, metal, caps=False)
    am.extrude_z(0.0, 2.42, right, metal, caps=False)
    am.extrude_x(-0.645, 0.645, [(0.0, 2.42), (-0.040, 2.42), (-0.040, 2.487), (-0.032, 2.495), (0.0, 2.495)], metal, caps=False)

    # Dark jamb seal behind leaf.
    am.quad((-0.57, 0.03, 0.0), (0.57, 0.03, 0.0), (0.57, 0.03, 2.42), (-0.57, 0.03, 2.42), metal)
    # Molded wooden leaf (45 mm deep).
    am.extrude_z(0.005, 2.34, [(-0.52, 0.012), (-0.52, -0.032), (0.52, -0.032), (0.52, 0.012)], wood, caps=True)
    # Secondary raised stile molding on the leaf face (recessed panel read).
    am.quad((-0.44, -0.035, 0.20), (-0.37, -0.035, 0.20), (-0.37, -0.035, 2.14), (-0.44, -0.035, 2.14), wood)
    am.quad((0.37, -0.035, 0.20), (0.44, -0.035, 0.20), (0.44, -0.035, 2.14), (0.37, -0.035, 2.14), wood)
    # Vision lite (beaded dark frame + glass).
    am.quad((-0.17, -0.034, 1.21), (0.17, -0.034, 1.21), (0.17, -0.034, 1.89), (-0.17, -0.034, 1.89), metal)
    am.quad((-0.14, -0.036, 1.24), (0.14, -0.036, 1.24), (0.14, -0.036, 1.86), (-0.14, -0.036, 1.86), glass)
    # Stainless lever handle + rose.
    am.quad((0.36, -0.034, 0.94), (0.42, -0.034, 0.94), (0.42, -0.034, 1.12), (0.36, -0.034, 1.12), steel)
    am.extrude_x(0.24, 0.40, [(-0.075, 1.02), (-0.060, 1.02), (-0.060, 1.036), (-0.075, 1.036)], steel, caps=True)
    # Door closer arm.
    am.extrude_x(0.0, 0.20, [(-0.058, 2.22), (-0.032, 2.22), (-0.032, 2.27), (-0.058, 2.27)], metal, caps=True)
    # Silver-framed navy class plaque + low EXIT sign.
    am.quad((-0.26, -0.026, 2.55), (0.26, -0.026, 2.55), (0.26, -0.026, 2.75), (-0.26, -0.026, 2.75), mw)
    am.quad((-0.23, -0.030, 2.57), (0.23, -0.030, 2.57), (0.23, -0.030, 2.73), (-0.23, -0.030, 2.73), navy)
    am.quad((-0.95, -0.010, 0.44), (-0.65, -0.010, 0.44), (-0.65, -0.010, 0.64), (-0.95, -0.010, 0.64), mw)
    am.quad((-0.93, -0.014, 0.46), (-0.67, -0.014, 0.46), (-0.67, -0.014, 0.62), (-0.93, -0.014, 0.62), exitg)
    return am.finish(tri_limit=tri_limit)


def _make_hydrant_box(kit: "TeachingKit", key: str, tri_limit: int = 120) -> bpy.types.Mesh:
    m = kit.mats
    mw, red, metal, glass = m["metal_white"], m["hydrant_red"], m["metal_dark"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (mw, red, metal, glass))
    # Bezel frame 4 strips (0.70 x 1.12 hole, 50 mm face, 30 mm proud).
    for (za, zb) in ((0.0, 0.05), (1.07, 1.12)):
        am.extrude_x(-0.35, 0.35, [(-0.03, za), (0.0, za), (0.0, zb), (-0.03, zb)], mw, caps=True)
    for (xa, xb) in ((-0.35, -0.30), (0.30, 0.35)):
        am.extrude_z(0.05, 1.07, [(xa, -0.03), (xa, 0.0), (xb, 0.0), (xb, -0.03)], mw, caps=True)
    # Red cavity back + lower crimson band + upper glass viewing pane + vertical pull.
    am.quad((-0.30, 0.10, 0.05), (0.30, 0.10, 0.05), (0.30, 0.10, 1.07), (-0.30, 0.10, 1.07), red)
    am.quad((-0.12, -0.008, 0.74), (0.12, -0.008, 0.74), (0.12, -0.008, 1.00), (-0.12, -0.008, 1.00), glass)
    am.extrude_z(0.44, 0.64, [(0.205, -0.035), (0.235, -0.035), (0.235, -0.005), (0.205, -0.005)], metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_soffit_slat(kit: "TeachingKit", key: str, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    metal = m["metal_dark"]
    am = ArchMesh(f"ARCH_{key}", (metal,))
    L = 3.55
    poly = [(-0.03, 0.0), (0.03, 0.0), (0.03, 0.085), (0.015, 0.09), (-0.015, 0.09), (-0.03, 0.085)]
    am.extrude_y(0.0, L, poly, metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_soffit_led(kit: "TeachingKit", key: str, tri_limit: int = 60) -> bpy.types.Mesh:
    m = kit.mats
    mw, led = m["metal_white"], m["int_led_panel"]
    am = ArchMesh(f"ARCH_{key}", (mw, led))
    am.extrude_x(-0.10, 0.10, [(-0.975, 0.0), (0.975, 0.0), (0.975, 0.02), (-0.975, 0.02)], mw, caps=True)
    am.quad((-0.065, -0.925, -0.001), (-0.065, 0.925, -0.001), (0.065, 0.925, -0.001), (0.065, -0.925, -0.001), led)
    return am.finish(tri_limit=tri_limit)


def _make_directory_board(kit: "TeachingKit", key: str, tri_limit: int = 120) -> bpy.types.Mesh:
    m = kit.mats
    metal, poster, glass = m["metal_dark"], m["corridor_directory"], m["glass_rail"]
    am = ArchMesh(f"ARCH_{key}", (metal, poster, glass))
    # Cabinet body (1.44 x 1.94 x 0.06).
    am.extrude_z(0.0, 1.94, [(-0.72, 0.0), (-0.72, 0.06), (0.72, 0.06), (0.72, 0.0)], metal, caps=True)
    # Front bezel border quads (60 mm perimeter).
    by = -0.012
    am.quad((-0.72, by, 0.0), (0.72, by, 0.0), (0.72, by, 0.06), (-0.72, by, 0.06), metal)
    am.quad((-0.72, by, 1.88), (0.72, by, 1.88), (0.72, by, 1.94), (-0.72, by, 1.94), metal)
    am.quad((-0.72, by, 0.06), (-0.66, by, 0.06), (-0.66, by, 1.88), (-0.72, by, 1.88), metal)
    am.quad((0.66, by, 0.06), (0.72, by, 0.06), (0.72, by, 1.88), (0.66, by, 1.88), metal)
    # Poster graphic (full [0,1] UV) + glass cover plate.
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    am.quad((-0.66, -0.016, 0.07), (0.66, -0.016, 0.07), (0.66, -0.016, 1.87), (-0.66, -0.016, 1.87), poster, uv=uv)
    am.quad((-0.68, -0.022, 0.05), (0.68, -0.022, 0.05), (0.68, -0.022, 1.89), (-0.68, -0.022, 1.89), glass)
    return am.finish(tri_limit=tri_limit)


def _make_vestibule_door(kit: "TeachingKit", key: str, tri_limit: int = 200) -> bpy.types.Mesh:
    m = kit.mats
    metal, glass, steel = m["metal_dark"], m["glass_blue"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (metal, glass, steel))
    # Glazed double vestibule doors 2.10 x 2.48, facing -Y.
    am.quad((-1.02, 0.02, 0.04), (1.02, 0.02, 0.04), (1.02, 0.02, 2.44), (-1.02, 0.02, 2.44), glass)
    for (xa, xb) in ((-1.05, -0.98), (0.98, 1.05)):
        am.extrude_z(0.0, 2.48, [(xa, -0.03), (xa, 0.05), (xb, 0.05), (xb, -0.03)], metal, caps=True)
    am.extrude_x(-1.05, 1.05, [(-0.03, 2.42), (0.05, 2.42), (0.05, 2.48), (-0.03, 2.48)], metal, caps=True)
    am.extrude_z(0.0, 2.42, [(-0.035, -0.025), (-0.035, 0.05), (0.035, 0.05), (0.035, -0.025)], metal, caps=True)
    am.extrude_x(-0.98, 0.98, [(-0.03, 2.04), (0.05, 2.04), (0.05, 2.10), (-0.03, 2.10)], metal, caps=True)
    # Twin tubular stainless push handles.
    for hx in (-0.20, 0.20):
        am.extrude_z(1.02, 1.62, [(hx - 0.014, -0.06), (hx - 0.014, -0.03), (hx + 0.014, -0.03), (hx + 0.014, -0.06)], steel, caps=True)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# West U-portal / staggered balcony masters
# ---------------------------------------------------------------------------

def _make_portal_slit_sized(kit: "TeachingKit", key: str, W: float, H: float, tri_limit: int) -> bpy.types.Mesh:
    m = kit.mats
    brick, stone, metal, glass = m["brick_warm"], m["stone_light"], m["metal_dark"], m["glass_blue"]
    am = ArchMesh(f"ARCH_{key}", (brick, stone, metal, glass))
    am.reveal((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), W, H, 0.16, brick, bevel=0.010)
    # Sloped stone sill (50 mm, projecting 50 mm, small drip bevel).
    hw = W * 0.5
    am.extrude_x(-(hw + 0.06), hw + 0.06, [(0.16, 0.004), (-0.05, -0.012), (-0.05, -0.055), (0.16, -0.055)], stone, caps=True)
    # 45 mm dark aluminium perimeter frame ring.
    sec = [(0.0, 0.095), (0.045, 0.095), (0.045, 0.145), (0.0, 0.145)]
    am.sweep([(-hw, 0.0, 0.0), (hw, 0.0, 0.0), (hw, 0.0, H), (-hw, 0.0, H)], sec, (0.0, 1.0, 0.0), metal, closed=True, caps=False, tile=1.0)
    am.quad((-(hw - 0.04), 0.148, 0.02), (hw - 0.04, 0.148, 0.02), (hw - 0.04, 0.148, H - 0.02), (-(hw - 0.04), 0.148, H - 0.02), glass)
    return am.finish(tri_limit=tri_limit)


def _make_portal_slit(kit: "TeachingKit", key: str, tri_limit: int = 140) -> bpy.types.Mesh:
    return _make_portal_slit_sized(kit, key, 1.94, 0.56, tri_limit)


def _make_portal_slit_long(kit: "TeachingKit", key: str, tri_limit: int = 140) -> bpy.types.Mesh:
    """Long horizontal slot window (1.34 m) of the west portal slit band."""
    return _make_portal_slit_sized(kit, key, 1.34, 0.56, tri_limit)


def _make_portal_slit_short(kit: "TeachingKit", key: str, tri_limit: int = 140) -> bpy.types.Mesh:
    """Short horizontal slot window (0.50 m) — asymmetric companion of the long slit."""
    return _make_portal_slit_sized(kit, key, 0.50, 0.56, tri_limit)


def _make_portal_liner(kit: "TeachingKit", key: str, variant: str, tri_limit: int = 60) -> bpy.types.Mesh:
    m = kit.mats
    ochre = m["portal_ochre"]
    L, W, H = (float(v) for v in str(variant).split("x"))
    am = ArchMesh(f"ARCH_{key}", (ochre,))
    am.solid((0.0, 0.0, 0.0), (L, W, H), ochre, bevel=0.014, segments=1)
    return am.finish(tri_limit=tri_limit)


def _make_rafter(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 80) -> bpy.types.Mesh:
    m = kit.mats
    mw = m["metal_white"]
    L = float(variant) if variant else 11.62
    am = ArchMesh(f"ARCH_{key}", (mw,))
    poly = [(-0.10, -0.148), (-0.088, -0.16), (0.088, -0.16), (0.10, -0.148), (0.10, 0.16), (-0.10, 0.16)]
    am.extrude_y(0.0, L, poly, mw, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_rafter_cap(kit: "TeachingKit", key: str, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    metal = m["metal_dark"]
    am = ArchMesh(f"ARCH_{key}", (metal,))
    poly = _oct_rect(-0.12, 0.12, -0.18, 0.18, 0.022)
    am.extrude_x(-0.015, 0.015, poly, metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_glass(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    glass = m["glass_rail"]
    w = float(variant) if variant else 1.3317
    am = ArchMesh(f"ARCH_{key}", (glass,))
    # 12 mm tempered glass panel: 0.04..0.90 above deck, width w along Y, thickness along X.
    poly = [(-w * 0.5, 0.04), (w * 0.5, 0.04), (w * 0.5, 0.90), (-w * 0.5, 0.90)]
    am.extrude_x(-0.006, 0.006, poly, glass, caps=True, tile=1.0)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_clamp(kit: "TeachingKit", key: str, tri_limit: int = 44) -> bpy.types.Mesh:
    m = kit.mats
    steel = m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (steel,))
    # Paired clamp standoff gripping the 12 mm glass panel and tying back into the stanchion post (+X).
    am.cylinder((-0.022, 0.0, 0.0), (0.026, 0.0, 0.0), 0.024, 0.028, steel, segments=6, cap=True, smooth=False)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_post(kit: "TeachingKit", key: str, tri_limit: int = 72) -> bpy.types.Mesh:
    m = kit.mats
    metal, conc = m["metal_dark"], m["concrete_dark"]
    am = ArchMesh(f"ARCH_{key}", (metal, conc))
    # Stanchion post (x = +0.026 behind glass) rising from bolted base flange to handrail center z=0.915.
    am.extrude_z(0.0, 0.010, _oct_rect(-0.008, 0.056, -0.036, 0.036, 0.004), conc, caps=True)
    am.extrude_z(0.010, 0.915, _oct_rect(0.008, 0.044, -0.018, 0.018, 0.004), metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_cap(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 60) -> bpy.types.Mesh:
    m = kit.mats
    metal = m["metal_dark"]
    L = float(variant) if variant else 8.05
    am = ArchMesh(f"ARCH_{key}", (metal,))
    am.cylinder((0.0, -L * 0.5, 0.915), (0.0, L * 0.5, 0.915), 0.024, 0.024, metal, segments=8, cap=True, smooth=True)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_shoe(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    metal = m["metal_dark"]
    L = float(variant) if variant else 8.05
    am = ArchMesh(f"ARCH_{key}", (metal,))
    poly = [(-0.0275, 0.0), (0.0275, 0.0), (0.0275, 0.055), (0.022, 0.060), (-0.022, 0.060), (-0.0275, 0.055)]
    am.extrude_y(-L * 0.5, L * 0.5, poly, metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_balcony_slab_trim(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 40) -> bpy.types.Mesh:
    """Linear soffit cove-light emitter + dark trim seated in the slab cove recess."""
    m = kit.mats
    metal, glow = m["metal_dark"], m["lamp_glow"]
    L = float(variant) if variant else 5.2
    am = ArchMesh(f"ARCH_{key}", (metal, glow))
    trim = [(-0.09, 0.0), (0.09, 0.0), (0.09, 0.018), (0.075, 0.024), (-0.075, 0.024), (-0.09, 0.018)]
    am.extrude_y(-L * 0.5, L * 0.5, trim, metal, caps=True)
    am.quad((-0.055, -L * 0.5 + 0.04, -0.001), (-0.055, L * 0.5 - 0.04, -0.001), (0.055, L * 0.5 - 0.04, -0.001), (0.055, -L * 0.5 + 0.04, -0.001), glow)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# Rooftop masters
# ---------------------------------------------------------------------------

def _make_parapet_coping(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 64) -> bpy.types.Mesh:
    m = kit.mats
    stone = m["stone_light"]
    L = float(variant) if variant else 2.99
    am = ArchMesh(f"ARCH_{key}", (stone,))
    # Local origin: centre of outer brick face at z=0 (parapet top). y<0 = exterior.
    prof = [
        (-0.070, 0.0), (-0.055, 0.0), (-0.055, 0.012), (-0.041, 0.012), (-0.041, 0.0),
        (0.53, 0.0), (0.53, 0.18), (-0.072, 0.132), (-0.080, 0.124), (-0.080, 0.008),
    ]
    am.extrude_x(-L * 0.5, L * 0.5, prof, stone, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_downspout(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 140) -> bpy.types.Mesh:
    m = kit.mats
    metal, dark = m["metal_dark"], m["concrete_dark"]
    L = float(variant) if variant else 18.75
    am = ArchMesh(f"ARCH_{key}", (metal, dark))
    # Ø 85 mm downpipe along Z from 0..L.
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, L), 0.0425, 0.0425, metal, segments=8, cap=True, smooth=True)
    # 4 U-shaped wall clamps.
    n_cl = 4
    for k in range(n_cl):
        zc = 1.6 + k * ((L - 2.2) / max(n_cl - 1, 1))
        band = [(-0.065, -0.065), (0.065, -0.065), (0.065, 0.065), (-0.065, 0.065)]
        am.extrude_z(zc - 0.015, zc + 0.015, band, dark, caps=True)
    # Discharge shoe (angled stub near base).
    am.cylinder((0.0, 0.0, 0.08), (0.0, -0.02, 0.0), 0.0425, 0.0425, metal, segments=8, cap=True, smooth=True)
    return am.finish(tri_limit=tri_limit)


def _make_ac_wall_unit(kit: "TeachingKit", key: str, tri_limit: int = 120) -> bpy.types.Mesh:
    m = kit.mats
    shell, dark, mw = m["roof_slab"], m["metal_dark"], m["metal_white"]
    am = ArchMesh(f"ARCH_{key}", (shell, dark, mw))
    # Front faces -Y. Casing 0.78 x 0.34 x 0.56 on two L-brackets.
    am.solid((-0.39, -0.17, 0.02), (0.39, 0.17, 0.58), shell, bevel=0.012)
    # Fan grille recess (dark front face) + hub.
    am.quad((-0.30, -0.174, 0.10), (0.30, -0.174, 0.10), (0.30, -0.174, 0.50), (-0.30, -0.174, 0.50), dark)
    am.quad((-0.10, -0.178, 0.22), (0.10, -0.178, 0.22), (0.10, -0.178, 0.40), (-0.10, -0.178, 0.40), mw)
    # Twin steel wall brackets (L legs).
    for sx in (-0.28, 0.28):
        am.extrude_z(-0.02, 0.02, [(sx - 0.02, 0.10), (sx + 0.02, 0.10), (sx + 0.02, 0.34), (sx - 0.02, 0.34)], dark, caps=True)
        am.extrude_x(sx - 0.02, sx + 0.02, [(0.10, -0.02), (0.34, -0.02), (0.34, 0.0), (0.10, 0.0)], dark, caps=True)
    return am.finish(tri_limit=tri_limit)


def _make_ac_canopy_unit(kit: "TeachingKit", key: str, tri_limit: int = 160) -> bpy.types.Mesh:
    m = kit.mats
    shell, dark, mw, conc = m["roof_slab"], m["metal_dark"], m["metal_white"], m["concrete_dark"]
    am = ArchMesh(f"ARCH_{key}", (shell, dark, mw, conc))
    # Concrete plinth pad 40 mm.
    am.extrude_z(0.0, 0.04, _oct_rect(-0.45, 0.45, -0.25, 0.25, 0.015), conc, caps=True)
    # Chamfered light-grey casing 0.78 x 0.36 x 0.58, front faces -Y.
    am.solid((-0.39, -0.18, 0.04), (0.39, 0.18, 0.62), shell, bevel=0.010)
    # Recessed circular fan cavity: dark bezel ring + fan hub + louver bars (octagonal).
    am.quad((-0.19, -0.184, 0.15), (0.19, -0.184, 0.15), (0.19, -0.184, 0.53), (-0.19, -0.184, 0.53), dark)
    am.quad((-0.05, -0.188, 0.27), (0.05, -0.188, 0.27), (0.05, -0.188, 0.41), (-0.05, -0.188, 0.41), mw)
    for zb in (0.22, 0.34, 0.46):
        am.quad((-0.18, -0.187, zb - 0.012), (0.18, -0.187, zb - 0.012), (0.18, -0.187, zb + 0.012), (-0.18, -0.187, zb + 0.012), mw)
    return am.finish(tri_limit=tri_limit)


def _make_ac_louver_unit(kit: "TeachingKit", key: str, tri_limit: int = 260) -> bpy.types.Mesh:
    m = kit.mats
    metal, slab = m["metal_dark"], m["roof_slab"]
    am = ArchMesh(f"ARCH_{key}", (metal, slab))
    W, D, H = 2.4, 1.4, 2.2
    hw, hd = W * 0.5, D * 0.5
    # 4 corner posts 80 x 80.
    for sx in (-hw, hw):
        for sy in (-hd, hd):
            am.extrude_z(0.0, H, [(sx - 0.04, sy - 0.04), (sx + 0.04, sy - 0.04), (sx + 0.04, sy + 0.04), (sx - 0.04, sy + 0.04)], metal, caps=True)
    # Top + bottom channel rails (front/back/left/right).
    for zc in (0.05, H - 0.05):
        am.extrude_x(-hw, hw, [(-hd - 0.04, zc - 0.04), (hd + 0.04, zc - 0.04), (hd + 0.04, zc + 0.04), (-hd - 0.04, zc + 0.04)], metal, caps=True)
        am.extrude_y(-hd, hd, [(-hw - 0.04, zc - 0.04), (hw + 0.04, zc - 0.04), (hw + 0.04, zc + 0.04), (-hw - 0.04, zc + 0.04)], metal, caps=True)
    # 45-degree slanted louver blades (single outward quads) on front + two sides.
    for k in range(8):
        z0 = 0.18 + k * 0.24
        if z0 + 0.18 > H - 0.1:
            break
        am.quad((-hw + 0.06, -hd - 0.01, z0), (hw - 0.06, -hd - 0.01, z0), (hw - 0.06, -hd + 0.10, z0 + 0.16), (-hw + 0.06, -hd + 0.10, z0 + 0.16), metal)
        am.quad((-hw - 0.01, -hd + 0.06, z0), (-hw - 0.01, hd - 0.06, z0), (-hw + 0.10, hd - 0.06, z0 + 0.16), (-hw + 0.10, -hd + 0.06, z0 + 0.16), metal)
        am.quad((hw + 0.01, hd - 0.06, z0), (hw + 0.01, -hd + 0.06, z0), (hw - 0.10, -hd + 0.06, z0 + 0.16), (hw - 0.10, hd - 0.06, z0 + 0.16), metal)
    # Inner HVAC condenser body (beveled).
    am.solid((-0.8, -0.45, 0.09), (0.8, 0.45, 1.25), slab, bevel=0.02)
    return am.finish(tri_limit=tri_limit)


def _make_roof_louver_blade(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    mw = m["metal_white"]
    L = float(variant) if variant else 8.4
    am = ArchMesh(f"ARCH_{key}", (mw,))
    am.extrude_y(0.0, L, [(-0.09, 0.0), (0.09, 0.0), (0.09, 0.5), (-0.09, 0.5)], mw, caps=True)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# B6 麓山楼 signature masters
# ---------------------------------------------------------------------------

def _make_b6_fluted_cheek(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 2400) -> bpy.types.Mesh:
    m = kit.mats
    stone, conc = m["stone_light"], m["concrete_dark"]
    am = ArchMesh(f"ARCH_{key}", (stone, conc))
    pitch = 0.14
    n_flutes = 48
    cheek_w = n_flutes * pitch  # 6.72 m (gy0 + 0.40*cd .. gy1)
    height = 16.92 - 5.98  # 10.94
    # Profile points (y, depth_x): 0 = flute nose (outermost west), 0.030 = trough root.
    # One symmetric period [k*p, (k+1)*p]: trough 30 mm, shoulders 10 mm, flat nose 90 mm.
    pts: list[tuple[float, float]] = [(0.0, 0.030)]
    for k in range(n_flutes):
        base = k * pitch
        pts.append((base + 0.015, 0.030))
        pts.append((base + 0.025, 0.000))
        pts.append((base + 0.115, 0.000))
        pts.append((base + 0.125, 0.030))
    pts.append((cheek_w, 0.030))
    pts.append((cheek_w, 0.660))
    pts.append((0.0, 0.660))
    xy_poly = [(d, y) for (y, d) in pts]
    # 4 horizontal panel courses with 16 mm shadow reveal joints.
    gap = 0.016
    course_h = (height - 3 * gap) / 4.0
    for i in range(4):
        z0 = i * (course_h + gap)
        am.extrude_z(z0, z0 + course_h, xy_poly, stone, caps=False, tile=3.5)
    # Recessed dark backing visible inside the horizontal joints (in front of the solid back).
    am.extrude_z(0.0, height, [(0.040, 0.0), (0.10, 0.0), (0.10, cheek_w), (0.040, cheek_w)], conc, caps=True)
    # 2 vertical utility cover channels (130 x 110 mm) behind the canopy AC units.
    for yc in (1.10, 1.48):
        am.solid((-0.012, yc, 0.0), (0.095, yc + 0.13, 2.70), stone, bevel=0.006)
    # Stone top cap sealing the exposed flute nose (remaining depth hidden under the crown).
    am.solid((-0.012, -0.01, height), (0.115, cheek_w + 0.01, height + 0.02), stone, bevel=0.008)
    return am.finish(tri_limit=tri_limit)


def _make_b6_curtain_grid(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 2000) -> bpy.types.Mesh:
    """Upper 8-bay south + 3-bay west stepped curtain wall, spandrels, lobby mullions, thin lobby glass."""
    m = kit.mats
    metal, curtain, glass_rail, stone = m["metal_dark"], m["curtain_b6"], m["glass_rail"], m["stone_light"]
    am = ArchMesh(f"ARCH_{key}", (metal, curtain, glass_rail, stone))
    # Local origin = cube SW corner (gx0, gy0, 5.98).  x east 0..10.5, y north 0..11.2.
    up_z0, up_z1 = 5.98, 15.88
    # V3 Round 2 W1-B: 1# is a 4-storey building now — the 9.90 m upper curtain is
    # divided into 4 equal rows (2.475 m each) so no 5th-row residue remains.
    n_rows = 4
    row_h = (up_z1 - up_z0) / n_rows
    # Upper curtain glass box (opaque reflective textured glass, floor-aligned UVs for 4 rows;
    # curtain_b6.png carries exactly 4 storey bands top-to-bottom).
    glass_part = am.solid((0.48, 0.38, up_z0), (10.28, 10.98, up_z1), curtain, bevel=0.02, tile=13.2)
    uv_layer = am.uv_layer
    for f in glass_part.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            continue
        for loop in f.loops:
            co = loop.vert.co
            v = (co.z - up_z0) / (up_z1 - up_z0)
            if ax >= ay:
                # West 3 bays (0.40..4.48, 4.08 m): 0.60 texture width -> 3 interior ceiling light strips.
                u = (co.y - 0.40) / 6.80
            else:
                # South 8 bays (0.62..10.35, 9.73 m): 1.60 texture widths -> 8 interior ceiling light strips.
                u = (co.x - 0.62) / 6.08
            loop[uv_layer].uv = (u, v)

    def stepped_profile(across: bool, center: float, plane: float) -> list[tuple[float, float]]:
        # (a, d) offsets: cap front d=-0.042, shoulder d=+0.02, back d=+0.10.
        ad = [
            (-0.035, 0.10), (-0.035, 0.02), (-0.026, 0.02), (-0.026, -0.037),
            (-0.021, -0.042), (0.021, -0.042), (0.026, -0.037), (0.026, 0.02),
            (0.035, 0.02), (0.035, 0.10),
        ]
        if across:  # south face: across = x, depth = y
            return [(center + a, plane + d) for (a, d) in ad]
        # west face: across = y, depth = x
        return [(plane + d, center + a) for (a, d) in ad]

    # South vertical stepped mullions: 8 bays across local x 0.62..10.35.
    xs0, xs1 = 0.62, 10.35
    for k in range(9):
        xm = xs0 + k * ((xs1 - xs0) / 8.0)
        am.extrude_z(up_z0, up_z1, stepped_profile(True, xm, 0.38), metal, caps=False)
    # West vertical stepped mullions: 3 bays across local y 0.40..4.48 (clear of SW corner pier & fluted cheek).
    yw0, yw1 = 0.40, 4.48
    for k in range(4):
        ym = yw0 + k * ((yw1 - yw0) / 3.0)
        am.extrude_z(up_z0, up_z1, stepped_profile(False, ym, 0.48), metal, caps=False)

    # Horizontal spandrel bands (320 mm) at inter-floor slabs + awning transoms across all 3 floors (S & W wrapped).
    def _add_horiz_bar(za: float, zb: float) -> None:
        hh = (zb - za) * 0.5
        cham = min(0.006, hh * 0.4)
        prof_s = [(0.338, za + cham), (0.343, za), (0.48, za), (0.48, zb), (0.343, zb), (0.338, zb - cham)]
        am.extrude_x(xs0, xs1, prof_s, metal, caps=False)
        prof_w = [(0.438, za + cham), (0.443, za), (0.58, za), (0.58, zb), (0.443, zb), (0.438, zb - cham)]
        am.extrude_y(yw0, yw1, prof_w, metal, caps=False)

    for k in range(1, n_rows):
        zc = up_z0 + k * row_h
        _add_horiz_bar(zc - 0.16, zc + 0.16)
        _add_horiz_bar(zc - 0.72 - 0.035, zc - 0.72 + 0.035)
    # Top-floor awning transom bar (720 mm below top stone crown).
    _add_horiz_bar(up_z1 - 0.72 - 0.035, up_z1 - 0.72 + 0.035)

    # Sill & head perimeter caps (wrapping both South and West upper curtain faces).
    am.extrude_x(xs0, xs1, [(0.335, up_z0), (0.48, up_z0), (0.48, up_z0 + 0.08), (0.335, up_z0 + 0.08)], metal, caps=False)
    am.extrude_y(yw0, yw1, [(0.435, up_z0), (0.58, up_z0), (0.58, up_z0 + 0.08), (0.435, up_z0 + 0.08)], metal, caps=False)
    am.extrude_x(xs0, xs1, [(0.335, up_z1 - 0.08), (0.48, up_z1 - 0.08), (0.48, up_z1), (0.335, up_z1)], metal, caps=False)
    am.extrude_y(yw0, yw1, [(0.435, up_z1 - 0.08), (0.58, up_z1 - 0.08), (0.58, up_z1), (0.435, up_z1)], metal, caps=False)

    # Transparent 5.3 m lobby glazing: thin 20 mm West & South glass sheets (clear sightlines into foyer!).
    am.solid((0.49, 0.44, 0.16), (0.51, 11.05, 5.30), glass_rail, bevel=0.004, tile=1.0)
    am.solid((0.51, 0.44, 0.16), (10.50, 0.46, 5.30), glass_rail, bevel=0.004, tile=1.0)
    # Lobby mullions: 7 west + 7 south (closing SE corner at x=10.45), plus 3.10 m transom beam on both faces.
    for iy in range(7):
        ym = 0.72 + iy * ((10.70 - 0.72) / 6.0)
        am.extrude_z(0.16, 5.30, [(0.40, ym - 0.05), (0.40, ym + 0.05), (0.58, ym + 0.05), (0.58, ym - 0.05)], metal, caps=False)
    for ix in range(6):
        xm = 0.65 + ix * ((10.30 - 0.95) / 5.0)
        am.extrude_z(0.16, 5.30, [(xm - 0.05, 0.34), (xm + 0.05, 0.34), (xm + 0.05, 0.50), (xm - 0.05, 0.50)], metal, caps=False)
    am.extrude_z(0.16, 5.30, [(10.40, 0.34), (10.50, 0.34), (10.50, 0.50), (10.40, 0.50)], metal, caps=False)
    am.extrude_y(0.62, 10.70, [(0.38, 3.10), (0.58, 3.10), (0.58, 3.22), (0.38, 3.22)], metal, caps=False)
    am.extrude_x(0.62, 10.50, [(0.34, 3.10), (0.50, 3.10), (0.50, 3.22), (0.34, 3.22)], metal, caps=False)
    # Double-leaf entrance door framing at two west entry bays (y = 2.8 and 8.064 centres).
    for yc_d in (0.25 * 11.2, 0.72 * 11.2):
        for (ya, yb) in ((yc_d - 1.025, yc_d - 0.985), (yc_d - 0.020, yc_d + 0.020), (yc_d + 0.985, yc_d + 1.025)):
            am.extrude_z(0.16, 3.08, [(0.42, ya), (0.42, yb), (0.58, yb), (0.58, ya)], metal, caps=False)
        am.extrude_y(yc_d - 1.025, yc_d + 1.025, [(0.42, 2.94), (0.42, 3.08), (0.58, 3.08), (0.58, 2.94)], metal, caps=False)
        am.extrude_y(yc_d - 1.025, yc_d + 1.025, [(0.42, 0.16), (0.42, 0.30), (0.58, 0.30), (0.58, 0.16)], metal, caps=False)
    return am.finish(tri_limit=tri_limit)


def _make_b6_lobby_interior(kit: "TeachingKit", key: str, tri_limit: int = 2600) -> bpy.types.Mesh:
    """Finished 5.3 m double-height lobby interior (striped marble floor, warm walnut
    reception backdrop, high-mounted LED wall, blue-white emblem, cream walls, LEDs)."""
    m = kit.mats
    white, stone_w, stone = m["int_wall_white"], m["stone_warm"], m["stone_light"]
    conc, tile_m, led, mw = m["concrete_dark"], m["int_tile_floor"], m["int_led_panel"], m["metal_white"]
    metal, glass, steel = m["metal_dark"], m["glass_blue"], m["int_steel"]
    walnut = m["lobby_walnut"]
    desk_white = m["lobby_desk_white"]
    em_blue, em_white = m["emblem_blue"], m["emblem_white"]
    marb_l, marb_d = m["lobby_marble_light"], m["lobby_marble_dark"]
    lobby_led = m["lobby_led"]
    pot, leaf = m["brick_dark"], m["leaf_canna"]
    am = ArchMesh(
        f"ARCH_{key}",
        (white, stone_w, stone, conc, tile_m, led, mw, metal, glass, steel,
         walnut, desk_white, em_blue, em_white, marb_l, marb_d, lobby_led, pot, leaf),
    )

    # V3 Phase E1: striped polished marble floor instead of a flat white terrazzo sheet.
    n_strip = 8
    strip_w = (11.15 - 0.44) / n_strip
    for i in range(n_strip):
        ya = 0.44 + i * strip_w
        yb = ya + strip_w
        am.extrude_x(
            0.45, 10.52,
            [(ya, 0.13), (yb, 0.13), (yb, 0.16), (ya, 0.16)],
            marb_l if i % 2 == 0 else marb_d, caps=True, tile=2.4,
        )

    # Back East wall (x = 10.34..10.52, y = 0.44..11.15, z = 0.16..5.10) with cream plaster + stone dado + baseboard.
    am.extrude_y(0.44, 11.15, [(10.34, 1.25), (10.52, 1.25), (10.52, 5.10), (10.34, 5.10)], white, caps=True)
    am.extrude_y(0.44, 11.15, [(10.32, 0.28), (10.52, 0.28), (10.52, 1.25), (10.32, 1.25)], stone_w, caps=True)
    am.extrude_y(0.44, 11.15, [(10.31, 0.16), (10.52, 0.16), (10.52, 0.28), (10.31, 0.28)], conc, caps=True)

    # Back North wall (y = 10.95..11.15, x = 0.48..10.34, z = 0.16..5.10).
    am.extrude_x(0.48, 10.34, [(10.95, 1.25), (11.15, 1.25), (11.15, 5.10), (10.95, 5.10)], white, caps=True)
    am.extrude_x(0.48, 10.34, [(10.93, 0.28), (11.15, 0.28), (11.15, 1.25), (10.93, 1.25)], stone_w, caps=True)
    am.extrude_x(0.48, 10.34, [(10.92, 0.16), (11.15, 0.16), (11.15, 0.28), (10.92, 0.28)], conc, caps=True)

    # Vertical chamfered stone pilasters along back East & North walls.
    for yp in (2.40, 8.80):
        am.solid((10.24, yp - 0.22, 0.16), (10.36, yp + 0.22, 5.10), stone, bevel=0.012)
    for xp in (3.60, 7.20):
        am.solid((xp - 0.22, 10.85, 0.16), (xp + 0.22, 10.96, 5.10), stone, bevel=0.012)

    # Two freestanding interior lobby columns (5.40, 3.60) & (5.40, 8.20) with granite base collars.
    for cy_col in (3.60, 8.20):
        am.solid((5.14, cy_col - 0.26, 0.16), (5.66, cy_col + 0.26, 0.30), conc, bevel=0.010)
        am.solid((5.16, cy_col - 0.24, 0.30), (5.64, cy_col + 0.24, 5.10), stone, bevel=0.014)

    # Interior double glazed doorway on back East wall (y = 4.6..7.0) connecting lobby to main hall.
    yc_in = 5.80
    am.solid((10.26, yc_in - 1.28, 0.16), (10.36, yc_in - 1.18, 2.96), metal, bevel=0.008)
    am.solid((10.26, yc_in + 1.18, 0.16), (10.36, yc_in + 1.28, 2.96), metal, bevel=0.008)
    am.solid((10.26, yc_in - 1.28, 2.86), (10.36, yc_in + 1.28, 2.98), metal, bevel=0.008)
    am.quad((10.31, yc_in + 1.18, 0.18), (10.31, yc_in - 1.18, 0.18), (10.31, yc_in - 1.18, 2.86), (10.31, yc_in + 1.18, 2.86), glass)
    am.solid((10.28, yc_in - 0.03, 0.18), (10.34, yc_in + 0.03, 2.86), metal, bevel=0.004)
    for dy_h in (-0.22, 0.22):
        am.cylinder((10.26, yc_in + dy_h, 1.05), (10.26, yc_in + dy_h, 1.85), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)

    # Bright lobby ceiling soffit (z = 5.08..5.30) + 3 recessed linear LED ceiling strips.
    am.extrude_x(0.45, 10.52, [(0.44, 5.08), (11.15, 5.08), (11.15, 5.30), (0.44, 5.30)], white, caps=True)
    for x_led in (2.80, 5.40, 8.00):
        am.solid((x_led - 0.11, 1.60, 5.055), (x_led + 0.11, 9.80, 5.085), mw, bevel=0.004)
        am.quad((x_led - 0.07, 1.70, 5.053), (x_led - 0.07, 9.70, 5.053), (x_led + 0.07, 9.70, 5.053), (x_led + 0.07, 1.70, 5.053), led)

    # ------------------------------------------------------------------
    # V3 Phase E1 · 麓山楼挑高大厅 (v2_P014968 double-height lobby LED)
    # ------------------------------------------------------------------
    # High-mounted black-framed wide LED wall on the back east wall (Z = 3.05..4.90).
    led_y0, led_y1 = 2.90, 8.50
    led_z0, led_z1 = 3.05, 4.90
    am.quad(
        (10.325, led_y1, led_z0), (10.325, led_y0, led_z0),
        (10.325, led_y0, led_z1), (10.325, led_y1, led_z1),
        lobby_led, uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    # Black aluminium surround (70 mm face, 60 mm proud of the wall).
    for (fz0, fz1) in ((led_z0 - 0.07, led_z0), (led_z1, led_z1 + 0.07)):
        am.extrude_x(
            10.30, 10.37,
            [(led_y0 - 0.07, fz0), (led_y1 + 0.07, fz0), (led_y1 + 0.07, fz1), (led_y0 - 0.07, fz1)],
            metal, caps=True,
        )
    for (fy0, fy1) in ((led_y0 - 0.07, led_y0), (led_y1, led_y1 + 0.07)):
        am.extrude_x(
            10.30, 10.37,
            [(fy0, led_z0 - 0.07), (fy1, led_z0 - 0.07), (fy1, led_z1 + 0.07), (fy0, led_z1 + 0.07)],
            metal, caps=True,
        )
    # Warm walnut reception backdrop wall on both sides of the interior doorway.
    for (wy0, wy1) in ((1.10, 4.40), (7.20, 10.30)):
        am.solid((10.16, wy0, 0.30), (10.22, wy1, 2.70), walnut, bevel=0.014)
    # White reception service counter + pale stone counter top.
    am.solid((9.30, 2.55, 0.16), (9.92, 4.15, 1.02), desk_white, bevel=0.016)
    am.solid((9.24, 2.48, 1.02), (9.98, 4.22, 1.10), stone, bevel=0.012)
    # Blue-and-white school emblem relief on the walnut backdrop.
    am.cylinder((10.08, 3.35, 1.86), (10.10, 3.35, 1.86), 0.36, 0.36, em_white, segments=24, cap=True, smooth=True)
    am.cylinder((10.06, 3.35, 1.86), (10.08, 3.35, 1.86), 0.28, 0.28, em_blue, segments=24, cap=True, smooth=True)
    # Two CC0-style potted plants flanking the interior columns.
    for (px_p, py_p) in ((4.55, 3.60), (6.25, 8.20)):
        am.cylinder((px_p, py_p, 0.16), (px_p, py_p, 0.60), 0.22, 0.26, pot, segments=10, cap=True, smooth=True)
        am.cylinder((px_p, py_p, 0.58), (px_p, py_p, 0.64), 0.28, 0.28, pot, segments=10, cap=True, smooth=True)
        for k in range(3):
            a = 2.0 * math.pi * k / 3.0 + 0.5
            dx, dy = math.cos(a), math.sin(a)
            am.quad(
                (px_p - dx * 0.30, py_p - dy * 0.30, 0.62),
                (px_p + dx * 0.30, py_p + dy * 0.30, 0.62),
                (px_p + dx * 0.30, py_p + dy * 0.30, 1.56),
                (px_p - dx * 0.30, py_p - dy * 0.30, 1.56),
                leaf,
            )
    return am.finish(tri_limit=tri_limit)


def _make_pull_handle(kit: "TeachingKit", key: str, tri_limit: int = 90) -> bpy.types.Mesh:
    m = kit.mats
    steel = m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (steel,))
    # Local: glass face at y=0, outward -Y. Vertical Ø32 D-pull bar 0.90 m with 2 standoff bosses.
    am.cylinder((0.0, -0.065, 0.0), (0.0, -0.065, 0.90), 0.016, 0.016, steel, segments=8, cap=True, smooth=True)
    for zb in (0.10, 0.80):
        am.cylinder((0.0, 0.0, zb), (0.0, -0.065, zb), 0.011, 0.011, steel, segments=6, cap=False, smooth=True)
    return am.finish(tri_limit=tri_limit)


def _make_lobby_column(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 80) -> bpy.types.Mesh:
    m = kit.mats
    stone = m["stone_light"]
    h = float(variant) if variant else 5.14
    am = ArchMesh(f"ARCH_{key}", (stone,))
    am.solid((-0.22, -0.22, 0.0), (0.22, 0.22, h), stone, bevel=0.012)
    return am.finish(tri_limit=tri_limit)


def _make_canopy_downlight(kit: "TeachingKit", key: str, tri_limit: int = 130) -> bpy.types.Mesh:
    m = kit.mats
    mw, glow, metal = m["metal_white"], m["lamp_glow"], m["metal_dark"]
    am = ArchMesh(f"ARCH_{key}", (mw, glow, metal))
    # Local origin = centre on soffit plane z=0; light shines downward (-Z).
    # Chamfered white bezel annulus (Ø220 outer / Ø160 inner) + recessed lens 20 mm up.
    seg = 8
    ro, ri = 0.11, 0.08
    ring_bot: list[tuple[float, float, float]] = []
    ring_outer: list[tuple[float, float, float]] = []
    ring_inner: list[tuple[float, float, float]] = []
    for k in range(seg):
        a = 2.0 * math.pi * k / seg
        ca, sa = math.cos(a), math.sin(a)
        ring_bot.append((ro * ca, ro * sa, -0.015))
        ring_outer.append((ro * ca, ro * sa, 0.0))
        ring_inner.append((ri * ca, ri * sa, -0.015))
    for k in range(seg):
        k2 = (k + 1) % seg
        # Outer side wall.
        am.sweep([ring_outer[k], ring_outer[k2]], [(-0.002, -0.015), (0.002, -0.015), (0.002, 0.0), (-0.002, 0.0)], (0.0, 0.0, 1.0), mw, caps=False)
        # Bottom annulus (facing down).
        am.quad(ring_outer[k], ring_outer[k2], ring_bot[k2], ring_bot[k], mw)
        # Inner cavity wall.
        am.quad(ring_bot[k], ring_bot[k2], ring_inner[k2], ring_inner[k], metal)
    # Emissive lens disk recessed 20 mm into the cavity, facing down.
    rl = 0.078
    for k in range(seg):
        a1 = 2.0 * math.pi * k / seg
        a2 = 2.0 * math.pi * (k + 1) / seg
        p0 = (0.0, 0.0, -0.020)
        p1 = (rl * math.cos(a1), rl * math.sin(a1), -0.020)
        p2 = (rl * math.cos(a2), rl * math.sin(a2), -0.020)
        am.quad(p0, p2, p1, p0, glow)
    return am.finish(tri_limit=tri_limit)


def _make_b6_south_door(kit: "TeachingKit", key: str, tri_limit: int = 160) -> bpy.types.Mesh:
    m = kit.mats
    metal, glass, steel = m["metal_dark"], m["glass_blue"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (metal, glass, steel))
    # Recessed double glass entrance door 4.8 wide x 3.6 high, facing -Y.
    am.quad((-2.4, 0.0, 0.04), (2.4, 0.0, 0.04), (2.4, 0.0, 3.6), (-2.4, 0.0, 3.6), glass)
    for (xa, xb) in ((-2.48, -2.32), (-0.06, 0.06), (2.32, 2.48)):
        am.extrude_z(0.0, 3.7, [(xa, -0.12), (xa, 0.04), (xb, 0.04), (xb, -0.12)], metal, caps=True)
    am.extrude_x(-2.48, 2.48, [(-0.12, 3.56), (0.04, 3.56), (0.04, 3.7), (-0.12, 3.7)], metal, caps=True)
    for hx in (-0.26, 0.26):
        am.extrude_z(1.05, 1.95, [(hx - 0.02, -0.20), (hx - 0.02, -0.10), (hx + 0.02, -0.10), (hx + 0.02, -0.20)], steel, caps=True)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# Phase 3 stairwell masters (glazed dogleg flights, curtain bays, entrances, penthouse trim)
# ---------------------------------------------------------------------------

def _parse_stair_curtain_variant(variant: str | None) -> tuple[float, float, int, float, float]:
    """Parse '<W>x<H>x<floors>' or '<W>x<H>x<floors>@<first_slab>:<fh>'."""
    raw = str(variant or "3.30x14.93x4")
    first_off = 0.0
    fh_explicit = 0.0
    if "@" in raw:
        raw, slab_spec = raw.split("@", 1)
        if ":" in slab_spec:
            a, b = slab_spec.split(":", 1)
            first_off, fh_explicit = float(a), float(b)
        else:
            first_off = float(slab_spec)
    parts = raw.split("x")
    W = float(parts[0])
    H = float(parts[1])
    floors = int(parts[2]) if len(parts) >= 3 else 4
    return W, H, max(1, floors), first_off, fh_explicit


def _make_stair_flight_dogleg(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 680) -> bpy.types.Mesh:
    """One-story double-run dogleg stair assembly visible through exterior curtain glazing.

    Local origin: bottom-front-center (x=0 shaft centre, y=0 glass wall side, z=0 floor top).
    The half-landing faces -Y behind a 0.22 m daylight reveal slot so both flights, the slab
    edge, stainless handrails, and glowing ceiling soffit strip read crisply from outside.
    """
    m = kit.mats
    stone, tile, conc = m["stone_light"], m["int_tile_floor"], m["concrete_dark"]
    steel, mw, glow, shaft = m["int_steel"], m["metal_white"], m["stair_ceiling_glow"], m["stair_shaft_wall"]
    am = ArchMesh(f"ARCH_{key}", (stone, tile, conc, steel, mw, glow, shaft))

    raw = str(variant or "3.85x3.60")
    parts = raw.split("x")
    fh = float(parts[0])
    depth = float(parts[1])
    span_w = float(parts[2]) if len(parts) >= 3 else 2.56

    hw = span_w * 0.5
    well_hw = 0.12
    # Half-landing against the glazed -Y front with crisp 0.22 m daylight edge slot
    ld_y0 = 0.22
    ld_y1 = min(1.22, depth * 0.34)
    ld_z_top = fh * 0.5
    ld_t = 0.16
    ld_z_bot = ld_z_top - ld_t

    run_y0 = ld_y1
    run_y1 = depth - 0.16
    n_risers = 9
    rise = ld_z_top / n_risers
    tread = (run_y1 - run_y0) / n_risers
    waist = 0.16

    def _sawtooth_flight(x_a: float, x_b: float, going_up_back_to_front: bool) -> None:
        # Build monolithic sawtooth flight profile in (y, z) extruded once along X.
        if going_up_back_to_front:
            # Lower run: starts at (run_y1, 0), climbs toward (run_y0, ld_z_top)
            pts: list[tuple[float, float]] = [(run_y1, 0.0)]
            for s in range(n_risers):
                y_f = run_y1 - s * tread
                y_n = y_f - tread
                z_top = (s + 1) * rise
                pts.append((y_f, z_top))
                pts.append((y_n, z_top))
            pts.append((run_y0, ld_z_bot))
            pts.append((run_y1 - tread * 0.7, 0.0))
            pts_poly = list(reversed(pts))
        else:
            # Upper run: starts at (run_y0, ld_z_top), climbs back to (run_y1, fh)
            pts = [(run_y0, ld_z_bot)]
            for s in range(n_risers):
                y_f = run_y0 + s * tread
                y_n = y_f + tread
                z_top = ld_z_top + (s + 1) * rise
                pts.append((y_f, z_top))
                pts.append((y_n, z_top))
            pts.append((run_y1, fh - waist))
            pts.append((run_y0 + tread * 0.2, ld_z_bot))
            pts_poly = pts
        am.extrude_x(x_a, x_b, pts_poly, tile, caps=True, tile=1.8)
        # Subtle dark anti-slip nosing strips along each tread lip (2 tris each)
        for s in range(n_risers):
            if going_up_back_to_front:
                yn = run_y1 - s * tread
                zt = (s + 1) * rise + 0.004
                am.quad((x_a + 0.03, yn - 0.055, zt), (x_b - 0.03, yn - 0.055, zt), (x_b - 0.03, yn - 0.006, zt), (x_a + 0.03, yn - 0.006, zt), conc)
            else:
                yn = run_y0 + s * tread
                zt = ld_z_top + (s + 1) * rise + 0.004
                am.quad((x_a + 0.03, yn + 0.006, zt), (x_b - 0.03, yn + 0.006, zt), (x_b - 0.03, yn + 0.055, zt), (x_a + 0.03, yn + 0.055, zt), conc)

    # Lower run (left, -X) & upper run (right, +X)
    _sawtooth_flight(-hw, -well_hw, True)
    _sawtooth_flight(well_hw, hw, False)

    # Slim inclined side stringer cheek bands on outer exposed edges (warm-white stairwell wall material for dusk wash!)
    am.extrude_x(
        -hw - 0.03, -hw,
        [(run_y1, 0.0), (run_y0, ld_z_top - 0.14), (run_y0, ld_z_top + 0.06), (run_y1, 0.22)],
        shaft, caps=True, tile=2.4,
    )
    am.extrude_x(
        hw, hw + 0.03,
        [(run_y0, ld_z_bot), (run_y1, fh - 0.16), (run_y1, fh + 0.06), (run_y0, ld_z_top + 0.06)],
        shaft, caps=True, tile=2.4,
    )

    # Half-landing slab (exposed thick light-stone fascia facing curtain glass; warm-white underside soffit)
    am.extrude_x(-hw - 0.04, hw + 0.04, [(ld_y0, ld_z_bot), (ld_y1, ld_z_bot), (ld_y1, ld_z_top), (ld_y0, ld_z_top)], stone, caps=True, tile=2.4)
    am.quad((-hw, ld_y0 + 0.02, ld_z_top + 0.003), (hw, ld_y0 + 0.02, ld_z_top + 0.003), (hw, ld_y1, ld_z_top + 0.003), (-hw, ld_y1, ld_z_top + 0.003), tile)
    am.quad((-hw, ld_y1, ld_z_bot - 0.003), (hw, ld_y1, ld_z_bot - 0.003), (hw, ld_y0 + 0.02, ld_z_bot - 0.003), (-hw, ld_y0 + 0.02, ld_z_bot - 0.003), shaft)

    # Widened warm-white ceiling LED luminaire under half-landing soffit (1.45 x 0.38 m + 0.08 m glowing vertical side skirts!)
    am.extrude_x(-0.745, 0.745, [(ld_y0 + 0.22, ld_z_bot - 0.022), (ld_y0 + 0.64, ld_z_bot - 0.022), (ld_y0 + 0.64, ld_z_bot), (ld_y0 + 0.22, ld_z_bot)], mw, caps=True)
    am.extrude_x(-0.725, 0.725, [(ld_y0 + 0.24, ld_z_bot - 0.102), (ld_y0 + 0.62, ld_z_bot - 0.102), (ld_y0 + 0.62, ld_z_bot - 0.022), (ld_y0 + 0.24, ld_z_bot - 0.022)], glow, caps=True)

    # Brushed stainless steel dual-rail guardrails along central stairwell & half-landing edge
    hr = 0.92
    mr = 0.48
    # Lower flight inner rail (-well_hw)
    am.cylinder((-well_hw - 0.02, run_y1 - 0.08, hr), (-well_hw - 0.02, run_y0 + 0.04, ld_z_top + hr), 0.021, 0.021, steel, segments=6, cap=True, smooth=True)
    am.cylinder((-well_hw - 0.02, run_y1 - 0.08, mr), (-well_hw - 0.02, run_y0 + 0.04, ld_z_top + mr), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)
    # Upper flight inner rail (+well_hw)
    am.cylinder((well_hw + 0.02, run_y0 + 0.04, ld_z_top + hr), (well_hw + 0.02, run_y1 - 0.08, fh + hr), 0.021, 0.021, steel, segments=6, cap=True, smooth=True)
    am.cylinder((well_hw + 0.02, run_y0 + 0.04, ld_z_top + mr), (well_hw + 0.02, run_y1 - 0.08, fh + mr), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)
    # Landing front horizontal safety guardrail facing curtain glass (-Y)
    am.cylinder((-hw + 0.06, ld_y0 + 0.08, ld_z_top + hr), (hw - 0.06, ld_y0 + 0.08, ld_z_top + hr), 0.021, 0.021, steel, segments=6, cap=True, smooth=True)
    am.cylinder((-hw + 0.06, ld_y0 + 0.08, ld_z_top + mr), (hw - 0.06, ld_y0 + 0.08, ld_z_top + mr), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)
    # Turn bridge rail connecting lower/upper flights at well edge
    am.cylinder((-well_hw - 0.02, ld_y1 + 0.04, ld_z_top + hr), (well_hw + 0.02, ld_y1 + 0.04, ld_z_top + hr), 0.021, 0.021, steel, segments=6, cap=True, smooth=True)

    # Vertical stainless stanchions (square tubes, 10 posts total)
    for k in (0, 3, 6, 8):
        t = k / 8.0
        yl = run_y1 - 0.08 + t * (run_y0 + 0.04 - (run_y1 - 0.08))
        zl = t * ld_z_top
        am.extrude_z(zl, zl + hr, [(-well_hw - 0.036, yl - 0.016), (-well_hw - 0.004, yl - 0.016), (-well_hw - 0.004, yl + 0.016), (-well_hw - 0.036, yl + 0.016)], steel, caps=False)
        yu = run_y0 + 0.04 + t * (run_y1 - 0.08 - (run_y0 + 0.04))
        zu = ld_z_top + t * (fh - ld_z_top)
        am.extrude_z(zu, zu + hr, [(well_hw + 0.004, yu - 0.016), (well_hw + 0.036, yu - 0.016), (well_hw + 0.036, yu + 0.016), (well_hw + 0.004, yu + 0.016)], steel, caps=False)
    for px_l in (-hw + 0.08, 0.0, hw - 0.08):
        am.extrude_z(ld_z_top, ld_z_top + hr, [(px_l - 0.016, ld_y0 + 0.064), (px_l + 0.016, ld_y0 + 0.064), (px_l + 0.016, ld_y0 + 0.096), (px_l - 0.016, ld_y0 + 0.096)], steel, caps=False)

    return am.finish(tri_limit=tri_limit)


def _make_stair_curtain_bay(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 560) -> bpy.types.Mesh:
    """Full-height transparent stairwell glass curtain bay with stone pilaster surround & mullions."""
    m = kit.mats
    stone, metal, glass = m["stone_light"], m["metal_dark"], m["glass_rail"]
    am = ArchMesh(f"ARCH_{key}", (stone, metal, glass))

    W, H, floors, first_off, fh_explicit = _parse_stair_curtain_variant(variant)
    hw = W * 0.5

    # Proud light-stone vertical pilaster trim cheeks + top lintel cap + base drip sill
    p_w = 0.14
    am.extrude_z(-0.04, H + 0.16, [(-hw - p_w, -0.15), (-hw - 0.01, -0.16), (-hw - 0.01, 0.22), (-hw - p_w, 0.22)], stone, caps=True)
    am.extrude_z(-0.04, H + 0.16, [(hw + 0.01, -0.16), (hw + p_w, -0.15), (hw + p_w, 0.22), (hw + 0.01, 0.22)], stone, caps=True)
    am.extrude_x(-hw - p_w - 0.02, hw + p_w + 0.02, [(-0.18, H), (0.22, H), (0.22, H + 0.18), (-0.18, H + 0.16)], stone, caps=True)
    am.extrude_x(-hw - p_w, hw + p_w, [(-0.12, -0.05), (0.22, -0.05), (0.22, 0.02), (-0.12, 0.02)], stone, caps=True)

    # Dark thermal-break aluminum perimeter frame (recessed slightly inside stone cheeks)
    ft = 0.055
    yf0, yf1 = -0.035, 0.085
    am.extrude_z(0.0, H, [(-hw, yf0), (-hw + ft, yf0), (-hw + ft, yf1), (-hw, yf1)], metal, caps=False)
    am.extrude_z(0.0, H, [(hw - ft, yf0), (hw, yf0), (hw, yf1), (hw - ft, yf1)], metal, caps=False)
    am.extrude_x(-hw, hw, [(yf0, 0.0), (yf1, 0.0), (yf1, ft), (yf0, ft)], metal, caps=False)
    am.extrude_x(-hw, hw, [(yf0, H - ft), (yf1, H - ft), (yf1, H), (yf0, H)], metal, caps=False)

    # Vertical mullions (~1.05 - 1.15 m spacing)
    n_cols = 3 if W >= 2.85 else (2 if W >= 1.85 else 1)
    for k in range(1, n_cols):
        xm = -hw + k * (W / n_cols)
        am.extrude_z(ft, H - ft, [(xm - 0.028, yf0 - 0.022), (xm + 0.028, yf0 - 0.022), (xm + 0.028, yf1), (xm - 0.028, yf1)], metal, caps=False)

    # Horizontal transom bars aligned precisely to floor slabs & half-landing elevations
    trans_zs: list[float] = []
    if fh_explicit > 0.5:
        z_cur = first_off
        while z_cur < H - 0.25:
            if z_cur > 0.25:
                trans_zs.append(z_cur)
            z_half = z_cur + 0.5 * fh_explicit
            if 0.25 < z_half < H - 0.25:
                trans_zs.append(z_half)
            z_cur += fh_explicit
        if first_off * 0.5 > 0.35 and (first_off - 0.5 * fh_explicit) > 0.35:
            trans_zs.append(first_off - 0.5 * fh_explicit)
    else:
        fh_loc = H / max(1, floors)
        for f in range(floors):
            zf = f * fh_loc
            if f > 0:
                trans_zs.append(zf)
            zh = zf + 0.5 * fh_loc
            if 0.25 < zh < H - 0.25:
                trans_zs.append(zh)

    for zt in sorted(set(round(z, 3) for z in trans_zs)):
        is_slab = (
            (fh_explicit > 0.5 and abs(((zt - first_off) / fh_explicit) - round((zt - first_off) / fh_explicit)) < 0.08)
            or (fh_explicit <= 0.5 and abs((zt / (H / max(1, floors))) - round(zt / (H / max(1, floors)))) < 0.08)
        )
        hh = 0.048 if is_slab else 0.024
        y_pro = yf0 - (0.030 if is_slab else 0.012)
        am.extrude_x(-hw + ft, hw - ft, [(y_pro, zt - hh), (yf1, zt - hh), (yf1, zt + hh), (y_pro, zt + hh)], metal, caps=False)

    # Single ultra-thin 20 mm high-transparency glass sheet (clear sightline to dogleg stairs!)
    am.extrude_x(-hw + ft * 0.5, hw - ft * 0.5, [(0.055, ft * 0.5), (0.075, ft * 0.5), (0.075, H - ft * 0.5), (0.055, H - ft * 0.5)], glass, caps=True, tile=1.0)
    return am.finish(tri_limit=tri_limit)


def _make_stair_1f_entrance(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 260) -> bpy.types.Mesh:
    """Ground-floor glazed stairwell lobby entrance with granite steps, double door & EXIT sign."""
    m = kit.mats
    stone, metal, glass, steel, mw, exitg = (
        m["stone_light"], m["metal_dark"], m["glass_rail"], m["int_steel"], m["metal_white"], m["int_exit_green"]
    )
    am = ArchMesh(f"ARCH_{key}", (stone, metal, glass, steel, mw, exitg))

    parts = str(variant or "2.80x3.10").split("x")
    W, H = float(parts[0]), float(parts[1])
    hw = W * 0.5

    # Two low granite threshold steps projecting slightly south (-Y)
    am.extrude_x(-hw - 0.18, hw + 0.18, [(-0.46, -0.02), (0.14, -0.02), (0.14, 0.08), (-0.46, 0.08)], stone, caps=True)
    am.extrude_x(-hw - 0.10, hw + 0.10, [(-0.24, 0.08), (0.14, 0.08), (0.14, 0.14), (-0.24, 0.14)], stone, caps=True)

    # Outer dark aluminum portal surround & slim canopy lip
    jf = 0.075
    am.extrude_z(0.14, H, [(-hw, -0.08), (-hw + jf, -0.08), (-hw + jf, 0.18), (-hw, 0.18)], metal, caps=True)
    am.extrude_z(0.14, H, [(hw - jf, -0.08), (hw, -0.08), (hw, 0.18), (hw - jf, 0.18)], metal, caps=True)
    am.extrude_x(-hw, hw, [(-0.08, H - jf), (0.18, H - jf), (0.18, H), (-0.08, H)], metal, caps=True)
    # Protective slim rain visor
    am.extrude_x(-hw - 0.16, hw + 0.16, [(-0.68, H), (0.04, H), (0.04, H + 0.10), (-0.68, H + 0.08)], metal, caps=True)

    # Door transom & center leaf division (leaves <= 2.18 m high)
    z_tr = min(2.26, H - 0.36)
    am.extrude_x(-hw + jf, hw - jf, [(-0.04, z_tr), (0.12, z_tr), (0.12, z_tr + 0.06), (-0.04, z_tr + 0.06)], metal, caps=True)
    dw_h = min(0.95, hw - jf - 0.08)
    for xm in (-dw_h, 0.0, dw_h):
        if abs(xm) < hw - jf - 0.02:
            am.extrude_z(0.14, z_tr, [(xm - 0.028, -0.03), (xm + 0.028, -0.03), (xm + 0.028, 0.10), (xm - 0.028, 0.10)], metal, caps=True)

    # High-transparency glazing for double doors & transom sidelights
    am.extrude_x(-hw + jf, hw - jf, [(0.055, 0.15), (0.075, 0.15), (0.075, H - jf), (0.055, H - jf)], glass, caps=True, tile=1.0)

    # Twin brushed stainless tubular D-pull handles
    for hx in (-0.18, 0.18):
        am.cylinder((hx, -0.085, 0.92), (hx, -0.085, 1.56), 0.015, 0.015, steel, segments=6, cap=True, smooth=True)

    # Framed glowing green EXIT sign centered cleanly above transom
    ez0 = z_tr + 0.10
    ez1 = min(ez0 + 0.22, H - jf - 0.02)
    if ez1 - ez0 > 0.10:
        am.extrude_x(-0.24, 0.24, [(-0.045, ez0), (0.02, ez0), (0.02, ez1), (-0.045, ez1)], mw, caps=True)
        am.quad((-0.21, -0.048, ez0 + 0.02), (0.21, -0.048, ez0 + 0.02), (0.21, -0.048, ez1 - 0.02), (-0.21, -0.048, ez1 - 0.02), exitg)

    return am.finish(tri_limit=tri_limit)


def _make_stair_half_slit_win(kit: "TeachingKit", key: str, tri_limit: int = 180) -> bpy.types.Mesh:
    """Staggered gable half-landing horizontal window (2.20 x 0.95 m) with stone drip sill."""
    m = kit.mats
    brick, stone, bdark, metal, glass = m["brick_warm"], m["stone_light"], m["brick_dark"], m["metal_dark"], m["glass_rail"]
    am = ArchMesh(f"ARCH_{key}", (brick, stone, bdark, metal, glass))
    W, H = 2.20, 0.95
    hw = W * 0.5
    am.reveal((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), W, H, 0.26, brick, bevel=0.010)
    am.extrude_x(-(hw + 0.08), hw + 0.08, [(0.20, 0.01), (-0.075, -0.008), (-0.075, -0.072), (0.20, -0.072)], stone, caps=True)
    am.extrude_x(-(hw + 0.06), hw + 0.06, [(-0.016, H), (0.07, H), (0.07, H + 0.16), (-0.016, H + 0.16)], bdark, caps=True)
    sec = [(0.0, 0.105), (0.048, 0.105), (0.048, 0.165), (0.0, 0.165)]
    am.sweep([(-hw, 0.0, 0.0), (hw, 0.0, 0.0), (hw, 0.0, H), (-hw, 0.0, H)], sec, (0.0, 1.0, 0.0), metal, closed=True, caps=False, tile=1.0)
    am.extrude_z(0.04, H - 0.04, [(-0.025, 0.10), (0.025, 0.10), (0.025, 0.165), (-0.025, 0.165)], metal, caps=False)
    am.quad((-(hw - 0.03), 0.175, 0.03), (hw - 0.03, 0.175, 0.03), (hw - 0.03, 0.175, H - 0.03), (-(hw - 0.03), 0.175, H - 0.03), glass)
    return am.finish(tri_limit=tri_limit)


def _make_stair_penthouse_trim(kit: "TeachingKit", key: str, tri_limit: int = 240) -> bpy.types.Mesh:
    """Rooftop stair penthouse trim: steel fire door + lever + high louvered clerestory glass strip."""
    m = kit.mats
    conc, metal, glass, steel = m["concrete_dark"], m["metal_dark"], m["glass_blue"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (conc, metal, glass, steel))

    # Fire-rated steel maintenance door on left half (x=-1.68..-0.68, z=0.08..2.18)
    am.extrude_x(-1.82, -0.54, [(-0.28, 0.0), (0.02, 0.0), (0.02, 0.12), (-0.28, 0.12)], conc, caps=True)
    am.extrude_z(0.12, 2.22, [(-1.74, -0.05), (-1.66, -0.05), (-1.66, 0.02), (-1.74, 0.02)], metal, caps=True)
    am.extrude_z(0.12, 2.22, [(-0.70, -0.05), (-0.62, -0.05), (-0.62, 0.02), (-0.70, 0.02)], metal, caps=True)
    am.extrude_x(-1.74, -0.62, [(-0.05, 2.16), (0.02, 2.16), (0.02, 2.24), (-0.05, 2.24)], metal, caps=True)
    am.quad((-1.66, -0.028, 0.12), (-0.70, -0.028, 0.12), (-0.70, -0.028, 2.16), (-1.66, -0.028, 2.16), metal)
    # Vision lite & stainless lever handle
    am.quad((-1.32, -0.036, 1.38), (-1.04, -0.036, 1.38), (-1.04, -0.036, 1.84), (-1.32, -0.036, 1.84), glass)
    am.extrude_x(-0.92, -0.78, [(-0.072, 1.02), (-0.032, 1.02), (-0.032, 1.055), (-0.072, 1.055)], steel, caps=True)

    # Upper horizontal clerestory glass strip with louvers (x=-0.32..2.08, z=1.42..2.14, W=2.40, H=0.72)
    wx0, wx1, wz0, wz1 = -0.32, 2.08, 1.42, 2.14
    am.extrude_x(wx0 - 0.06, wx1 + 0.06, [(-0.07, wz0 - 0.06), (0.02, wz0 - 0.06), (0.02, wz0), (-0.07, wz0)], conc, caps=True)
    am.extrude_x(wx0, wx1, [(-0.05, wz1 - 0.045), (0.02, wz1 - 0.045), (0.02, wz1), (-0.05, wz1)], metal, caps=True)
    am.extrude_x(wx0, wx1, [(-0.05, wz0), (0.02, wz0), (0.02, wz0 + 0.045), (-0.05, wz0 + 0.045)], metal, caps=True)
    for xm in (wx0, wx0 + 0.80, wx0 + 1.60, wx1):
        am.extrude_z(wz0, wz1, [(xm - 0.025, -0.05), (xm + 0.025, -0.05), (xm + 0.025, 0.02), (xm - 0.025, 0.02)], metal, caps=True)
    am.quad((wx0 + 0.03, -0.022, wz0 + 0.04), (wx1 - 0.03, -0.022, wz0 + 0.04), (wx1 - 0.03, -0.022, wz1 - 0.04), (wx0 + 0.03, -0.022, wz1 - 0.04), glass)
    # 2 sleek horizontal louver sunshade blades across top half of strip
    for zl in (wz0 + 0.36, wz0 + 0.56):
        am.extrude_x(wx0 + 0.02, wx1 - 0.02, [(-0.095, zl - 0.02), (-0.035, zl + 0.01), (-0.035, zl + 0.028), (-0.095, zl - 0.002)], metal, caps=False)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# V3 Round 2 W1-A (3# 麓问楼) compact shared masters
# ---------------------------------------------------------------------------


def _r2_window(
    kit: "TeachingKit",
    key: str,
    W: float,
    H: float,
    mullions: int,
    *,
    reveal_style: str = "brick",
    tri_limit: int = 320,
) -> bpy.types.Mesh:
    m = kit.mats
    reveal_mat = m["brick_warm"] if reveal_style == "brick" else m["stone_warm"]
    frame, glass, sill = m["metal_dark"], m["glass_blue"], m["stone_light"]
    am = ArchMesh(f"ARCH_{key}", (reveal_mat, frame, glass, sill))
    am.reveal((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), W, H, 0.30, reveal_mat, bevel=0.010)
    am.extrude_x(-W * 0.5 - 0.05, W * 0.5 + 0.05,
                 [(-0.10, -0.06), (0.24, -0.06), (0.24, 0.01), (-0.10, 0.01)], sill, caps=True)
    hw = W * 0.5
    fw = 0.065
    yf = -0.015
    bars = (
        (-hw, -hw + fw, 0.0, H),
        (hw - fw, hw, 0.0, H),
        (-hw + fw, hw - fw, 0.0, fw),
        (-hw + fw, hw - fw, H - fw, H),
    )
    for (xa, xb, za, zb) in bars:
        am.quad((xa, yf, za), (xb, yf, za), (xb, yf, zb), (xa, yf, zb), frame)
    am.quad(
        (-hw + 0.02, 0.16, 0.02), (hw - 0.02, 0.16, 0.02),
        (hw - 0.02, 0.16, H - 0.02), (-hw + 0.02, 0.16, H - 0.02), glass,
    )
    for k in range(1, mullions + 1):
        xm = -hw + k * W / (mullions + 1)
        am.quad((xm - 0.025, -0.006, fw), (xm + 0.025, -0.006, fw),
                (xm + 0.025, -0.006, H - fw), (xm - 0.025, -0.006, H - fw), frame)
    if H > 0.90:
        zt = H * 0.62
        am.quad(
            (-hw + fw, -0.006, zt - 0.02), (hw - fw, -0.006, zt - 0.02),
            (hw - fw, -0.006, zt + 0.02), (-hw + fw, -0.006, zt + 0.02), frame,
        )
    return am.finish(tri_limit=tri_limit)


def _r2_door(kit: "TeachingKit", key: str, W: float, H: float, leaf_mat, tri_limit: int = 200) -> bpy.types.Mesh:
    m = kit.mats
    reveal_mat, frame, steel = m["brick_warm"], m["metal_dark"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (reveal_mat, frame, leaf_mat, steel))
    am.reveal((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), W, H, 0.30, reveal_mat, bevel=0.010)
    hw = W * 0.5
    yf = -0.012
    bars = (
        (-hw, -hw + 0.05, 0.0, H),
        (hw - 0.05, hw, 0.0, H),
        (-hw + 0.05, hw - 0.05, H - 0.05, H),
    )
    for (xa, xb, za, zb) in bars:
        am.quad((xa, yf, za), (xb, yf, za), (xb, yf, zb), (xa, yf, zb), frame)
    yl = 0.075
    am.quad(
        (-hw + 0.052, yl, 0.01), (hw - 0.052, yl, 0.01),
        (hw - 0.052, yl, H - 0.055), (-hw + 0.052, yl, H - 0.055), leaf_mat,
    )
    # Recessed panel shadow lines (2 slim dark reveals) and steel lever handle.
    for zr in (0.62, 1.42):
        if zr + 0.03 < H - 0.10:
            am.quad((-hw + 0.12, yl - 0.004, zr), (hw - 0.12, yl - 0.004, zr),
                    (hw - 0.12, yl - 0.004, zr + 0.022), (-hw + 0.12, yl - 0.004, zr + 0.022), frame)
    am.quad((hw - 0.21, 0.045, 0.96), (hw - 0.13, 0.045, 0.96),
            (hw - 0.13, 0.045, 1.12), (hw - 0.21, 0.045, 1.12), steel)
    return am.finish(tri_limit=tri_limit)


def _r2_stair_flight(
    kit: "TeachingKit",
    key: str,
    width: float,
    sdir: int,
    inner_min: bool,
    tri_limit: int = 560,
) -> bpy.types.Mesh:
    m = kit.mats
    stone, yellow = m["stone_light"], m["safety_yellow"]
    wood, steel = m["wood_trim"], m["int_steel"]
    am = ArchMesh(f"ARCH_{key}", (stone, yellow, wood, steel))
    rise = 1.925 / 12.0
    tread = 0.300
    L = 12 * tread
    drop = 0.006
    pts: list[tuple[float, float]] = [(0.0, -0.18), (L, 1.925 - 0.18), (L, 1.925 - drop)]
    for k in range(12, 0, -1):
        y_lo = (k - 1) * tread
        zt = k * rise - drop
        pts.append((y_lo, zt))
        if k > 1:
            pts.append((y_lo, (k - 1) * rise - drop))
    if sdir < 0:
        pts = [(-y, z) for (y, z) in pts]
    am.extrude_x(0.0, width, pts, stone, caps=True)
    # Anti-slip yellow nosing strips at the entry edge of every tread.
    for k in range(1, 13):
        z = k * rise + 0.0015
        base = (k - 1) * tread
        if sdir > 0:
            ya, yb = base + 0.022, base + 0.068
        else:
            ya, yb = -base - 0.068, -base - 0.022
        am.quad((0.04, ya, z), (width - 0.04, ya, z), (width - 0.04, yb, z), (0.04, yb, z), yellow)
    # Wooden centre-side handrail (1.05 m above nosing) + steel wall-side pipe.
    x_in = 0.055 if inner_min else width - 0.055
    x_wall = width - 0.055 if inner_min else 0.055
    y0_r, y1_r = 0.12 * sdir, 3.48 * sdir
    z0_r, z1_r = 1.05 + 0.12 * 1.925 / L, 1.05 + 3.48 * 1.925 / L
    am.cylinder((x_in, y0_r, z0_r), (x_in, y1_r, z1_r), 0.028, 0.028, wood,
                segments=5, cap=True, smooth=False)
    for t in (0.14, 0.50, 0.86):
        yp = t * L * sdir
        zp = t * 1.925
        am.cylinder((x_in, yp, zp - 0.01), (x_in, yp, zp + 1.02), 0.016, 0.016, steel,
                    segments=4, cap=False, smooth=False)
    am.cylinder((x_wall, 0.10 * sdir, 0.95 + 0.10 * 1.925 / L),
                (x_wall, 3.50 * sdir, 0.95 + 3.50 * 1.925 / L),
                0.021, 0.021, steel, segments=4, cap=True, smooth=False)
    return am.finish(tri_limit=tri_limit)


def _r2_rail(kit: "TeachingKit", key: str, variant: str | None, tri_limit: int = 120) -> bpy.types.Mesh:
    m = kit.mats
    metal, glass = m["metal_dark"], m["glass_rail"]
    am = ArchMesh(f"ARCH_{key}", (metal, glass))
    raw = str(variant or "3.20x1.15")
    parts = raw.split("x")
    L = float(parts[0])
    H = float(parts[1]) if len(parts) > 1 else 1.15
    am.quad(
        (0.04, 0.0, 0.05), (L - 0.04, 0.0, 0.05),
        (L - 0.04, 0.0, H - 0.07), (0.04, 0.0, H - 0.07), glass, double_sided=True,
    )
    am.extrude_x(0.0, L, [(-0.045, H - 0.07), (0.045, H - 0.07), (0.045, H), (-0.045, H)], metal, caps=True)
    am.extrude_x(0.0, L, [(-0.04, 0.0), (0.04, 0.0), (0.04, 0.045), (-0.04, 0.045)], metal, caps=True)
    return am.finish(tri_limit=tri_limit)


def _r2_plaque(kit: "TeachingKit", key: str, tri_limit: int = 180) -> bpy.types.Mesh:
    m = kit.mats
    white, blue = m["emblem_white"], m["emblem_blue"]
    am = ArchMesh(f"ARCH_{key}", (white, blue))
    am.cylinder((0.0, 0.02, 0.0), (0.0, -0.035, 0.0), 0.34, 0.34, white, segments=12, cap=True, smooth=False)
    am.cylinder((0.0, -0.005, 0.0), (0.0, -0.050, 0.0), 0.25, 0.25, blue, segments=12, cap=True, smooth=False)
    return am.finish(tri_limit=tri_limit)


def _r2_floor_sign(kit: "TeachingKit", key: str, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    white, blue = m["emblem_white"], m["emblem_blue"]
    am = ArchMesh(f"ARCH_{key}", (white, blue))
    am.quad((-0.20, 0.0, -0.14), (0.20, 0.0, -0.14), (0.20, 0.0, 0.14), (-0.20, 0.0, 0.14), white)
    am.quad((-0.17, -0.005, -0.11), (0.17, -0.005, -0.11), (0.17, -0.005, 0.11), (-0.17, -0.005, 0.11), blue)
    return am.finish(tri_limit=tri_limit)


def _r2_exit_sign(kit: "TeachingKit", key: str, tri_limit: int = 40) -> bpy.types.Mesh:
    m = kit.mats
    white, green = m["metal_white"], m["int_exit_green"]
    am = ArchMesh(f"ARCH_{key}", (white, green))
    am.quad((-0.26, 0.0, -0.09), (0.26, 0.0, -0.09), (0.26, 0.0, 0.09), (-0.26, 0.0, 0.09), white)
    am.quad((-0.23, -0.006, -0.065), (0.23, -0.006, -0.065), (0.23, -0.006, 0.065), (-0.23, -0.006, 0.065), green)
    return am.finish(tri_limit=tri_limit)


def _r2_soffit_slat(kit: "TeachingKit", key: str, tri_limit: int = 60) -> bpy.types.Mesh:
    m = kit.mats
    metal = m["metal_white"]
    am = ArchMesh(f"ARCH_{key}", (metal,))
    L = 5.20
    poly = [(-0.03, 0.0), (0.03, 0.0), (0.03, 0.085), (0.015, 0.09), (-0.015, 0.09), (-0.03, 0.085)]
    am.extrude_y(0.0, L, poly, metal, caps=True)
    return am.finish(tri_limit=tri_limit)


# ---------------------------------------------------------------------------
# Builder registry
# ---------------------------------------------------------------------------

_BUILDERS: dict[str, Callable[["TeachingKit", str | None], bpy.types.Mesh]] = {
    "WIN_STD_Y": lambda k, v: _make_window_mesh(k, "WIN_STD_Y", 2.45, 1.85, style="exterior"),
    "WIN_TALL_Y": lambda k, v: _make_window_mesh(k, "WIN_TALL_Y", 2.45, 2.50, style="exterior"),
    "WIN_GABLE_X": lambda k, v: _make_window_mesh(k, "WIN_GABLE_X", 2.10, 1.85, style="exterior"),
    "WIN_GABLE_TALL_X": lambda k, v: _make_window_mesh(k, "WIN_GABLE_TALL_X", 2.10, 2.50, style="exterior"),
    "WIN_WEST_X": lambda k, v: _make_window_mesh(k, "WIN_WEST_X", 2.20, 1.85, style="exterior"),
    "WIN_WEST_WHITE_X": lambda k, v: _make_window_mesh(k, "WIN_WEST_WHITE_X", 2.20, 1.85, style="portal_white"),
    "WIN_WEST_WIDE_X": lambda k, v: _make_window_mesh(k, "WIN_WEST_WIDE_X", 2.80, 1.95, style="portal_cream"),
    "WIN_GALLERY_PLAIN": lambda k, v: _make_window_mesh(k, "WIN_GALLERY_PLAIN", 2.20, 1.35, style="interior"),
    "WIN_GALLERY_NARROW": lambda k, v: _make_window_mesh(k, "WIN_GALLERY_NARROW", 2.10, 1.35, style="interior"),
    "CLASS_WIN_1F": lambda k, v: _make_window_mesh(k, "CLASS_WIN_1F", 2.60, 1.38, style="interior"),
    "CORRIDOR_BAY_PLAIN": lambda k, v: _make_corridor_bay(k, "CORRIDOR_BAY_PLAIN", False),
    "CORRIDOR_BAY_DOOR": lambda k, v: _make_corridor_bay(k, "CORRIDOR_BAY_DOOR", True),
    "CORRIDOR_DOOR_UPPER": lambda k, v: _make_corridor_door_upper(k, "CORRIDOR_DOOR_UPPER"),
    "CORRIDOR_RAIL": lambda k, v: _make_corridor_rail(k, "CORRIDOR_RAIL"),
    "CORRIDOR_PIER_TRIM": lambda k, v: _make_corridor_pier_trim(k, "CORRIDOR_PIER_TRIM"),
    "CORRIDOR_PLANTER": lambda k, v: _make_planter(k, "CORRIDOR_PLANTER"),
    "CORRIDOR_DESK": lambda k, v: _make_corridor_desk(k, "CORRIDOR_DESK"),
    "CORRIDOR_DOOR_1F": lambda k, v: _make_corridor_door_1f(k, "CORRIDOR_DOOR_1F"),
    "HYDRANT_BOX": lambda k, v: _make_hydrant_box(k, "HYDRANT_BOX"),
    "SOFFIT_SLAT": lambda k, v: _make_soffit_slat(k, "SOFFIT_SLAT"),
    "SOFFIT_LED": lambda k, v: _make_soffit_led(k, "SOFFIT_LED"),
    "DIRECTORY_BOARD": lambda k, v: _make_directory_board(k, "DIRECTORY_BOARD"),
    "VESTIBULE_DOOR": lambda k, v: _make_vestibule_door(k, "VESTIBULE_DOOR"),
    "PORTAL_SLIT": lambda k, v: _make_portal_slit(k, "PORTAL_SLIT"),
    "PORTAL_SLIT_LONG": lambda k, v: _make_portal_slit_long(k, "PORTAL_SLIT_LONG"),
    "PORTAL_SLIT_SHORT": lambda k, v: _make_portal_slit_short(k, "PORTAL_SLIT_SHORT"),
    "PORTAL_LINER": lambda k, v: _make_portal_liner(k, "PORTAL_LINER", v or "3.50x0.14x20.32"),
    "PORTAL_RAFTER": lambda k, v: _make_rafter(k, "PORTAL_RAFTER", v),
    "PORTAL_RAFTER_CAP": lambda k, v: _make_rafter_cap(k, "PORTAL_RAFTER_CAP"),
    "BALCONY_GLASS": lambda k, v: _make_balcony_glass(k, "BALCONY_GLASS", v),
    "BALCONY_GLASS_CLAMP": lambda k, v: _make_balcony_clamp(k, "BALCONY_GLASS_CLAMP"),
    "BALCONY_POST": lambda k, v: _make_balcony_post(k, "BALCONY_POST"),
    "BALCONY_CAP": lambda k, v: _make_balcony_cap(k, "BALCONY_CAP", v),
    "BALCONY_SHOE": lambda k, v: _make_balcony_shoe(k, "BALCONY_SHOE", v),
    "BALCONY_SLAB_TRIM": lambda k, v: _make_balcony_slab_trim(k, "BALCONY_SLAB_TRIM", v),
    "PARAPET_COPING_SEG": lambda k, v: _make_parapet_coping(k, "PARAPET_COPING_SEG", v),
    "DOWNSPOUT": lambda k, v: _make_downspout(k, "DOWNSPOUT", v),
    "AC_WALL_UNIT": lambda k, v: _make_ac_wall_unit(k, "AC_WALL_UNIT"),
    "AC_CANOPY_UNIT": lambda k, v: _make_ac_canopy_unit(k, "AC_CANOPY_UNIT"),
    "AC_LOUVER_UNIT": lambda k, v: _make_ac_louver_unit(k, "AC_LOUVER_UNIT"),
    "ROOF_LOUVER_BLADE": lambda k, v: _make_roof_louver_blade(k, "ROOF_LOUVER_BLADE", v),
    "B6_FLUTED_CHEEK": lambda k, v: _make_b6_fluted_cheek(k, "B6_FLUTED_CHEEK", v),
    "B6_CURTAIN_GRID": lambda k, v: _make_b6_curtain_grid(k, "B6_CURTAIN_GRID", v),
    "B6_LOBBY_INTERIOR": lambda k, v: _make_b6_lobby_interior(k, "B6_LOBBY_INTERIOR"),
    "LOBBY_PULL_HANDLE": lambda k, v: _make_pull_handle(k, "LOBBY_PULL_HANDLE"),
    "LOBBY_COLUMN": lambda k, v: _make_lobby_column(k, "LOBBY_COLUMN", v),
    "CANOPY_DOWNLIGHT": lambda k, v: _make_canopy_downlight(k, "CANOPY_DOWNLIGHT"),
    "B6_SOUTH_DOOR": lambda k, v: _make_b6_south_door(k, "B6_SOUTH_DOOR"),
    "STAIR_FLIGHT_DOGLEG": lambda k, v: _make_stair_flight_dogleg(k, "STAIR_FLIGHT_DOGLEG", v),
    "STAIR_CURTAIN_BAY": lambda k, v: _make_stair_curtain_bay(k, "STAIR_CURTAIN_BAY", v),
    "STAIR_1F_ENTRANCE": lambda k, v: _make_stair_1f_entrance(k, "STAIR_1F_ENTRANCE", v),
    "STAIR_HALF_SLIT_WIN": lambda k, v: _make_stair_half_slit_win(k, "STAIR_HALF_SLIT_WIN"),
    "STAIR_PENTHOUSE_TRIM": lambda k, v: _make_stair_penthouse_trim(k, "STAIR_PENTHOUSE_TRIM"),
    # V3 Round 2 W1-A compact masters (3# 麓问楼)
    "WIN_R2_S": lambda k, v: _r2_window(k, "WIN_R2_S", 4.80, 1.80, 3),
    "WIN_R2_N": lambda k, v: _r2_window(k, "WIN_R2_N", 5.30, 1.80, 3),
    "WIN_R2_W": lambda k, v: _r2_window(k, "WIN_R2_W", 3.60, 1.40, 2, reveal_style="stone"),
    "WIN_R2_SLOT": lambda k, v: _r2_window(k, "WIN_R2_SLOT", 1.66, 0.45, 0),
    "STAIR_R2_NORTH_WIN": lambda k, v: _r2_window(k, "STAIR_R2_NORTH_WIN", 3.00, 1.50, 2),
    "DOOR_R2_WOOD": lambda k, v: _r2_door(k, "DOOR_R2_WOOD", 1.00, 2.15, k.mats["corridor_door_wood"]),
    "DOOR_R2_BLUE": lambda k, v: _r2_door(k, "DOOR_R2_BLUE", 0.90, 2.15, k.mats["door_blue"]),
    "STAIR_R2_FLIGHT_A_L": lambda k, v: _r2_stair_flight(k, "STAIR_R2_FLIGHT_A_L", 1.90, 1, False),
    "STAIR_R2_FLIGHT_A_R": lambda k, v: _r2_stair_flight(k, "STAIR_R2_FLIGHT_A_R", 1.90, -1, True),
    "STAIR_R2_FLIGHT_B_L": lambda k, v: _r2_stair_flight(k, "STAIR_R2_FLIGHT_B_L", 1.50, 1, False),
    "STAIR_R2_FLIGHT_B_R": lambda k, v: _r2_stair_flight(k, "STAIR_R2_FLIGHT_B_R", 1.50, -1, True),
    "RAIL_R2_GLASS": lambda k, v: _r2_rail(k, "RAIL_R2_GLASS", v),
    "RAIL_R2_UNIT": lambda k, v: _r2_rail(k, "RAIL_R2_UNIT", "1.00x1.15"),
    "STAIR_R2_PLAQUE": lambda k, v: _r2_plaque(k, "STAIR_R2_PLAQUE"),
    "STAIR_R2_FLOOR_SIGN": lambda k, v: _r2_floor_sign(k, "STAIR_R2_FLOOR_SIGN"),
    "STAIR_R2_EXIT_SIGN": lambda k, v: _r2_exit_sign(k, "STAIR_R2_EXIT_SIGN"),
    "SOFFIT_R2_SLAT": lambda k, v: _r2_soffit_slat(k, "SOFFIT_R2_SLAT"),
}


# ---------------------------------------------------------------------------
# TeachingKit
# ---------------------------------------------------------------------------

class TeachingKit:
    """Builds and caches all canonical Module-1 architectural master meshes."""

    def __init__(self, mats: dict[str, bpy.types.Material], storage_col: bpy.types.Collection):
        self.mats = mats
        self.storage_col = storage_col
        self._masters: dict[tuple[str, str], bpy.types.Mesh] = {}
        self._group_parents: dict[tuple[str, str, str], bpy.types.Object] = {}
        self._counters: dict[tuple[str, str, str], int] = defaultdict(int)
        self.master_stats: dict[str, int] = {}
        self.instance_counts: dict[str, int] = defaultdict(int)

    @staticmethod
    def _label(key: str, variant: str | None) -> str:
        vk = str(variant) if variant is not None else ""
        return key if not vk else f"{key}[{vk}]"

    def master(self, key: str, variant: str | None = None) -> bpy.types.Mesh:
        if key not in _BUILDERS:
            raise KeyError(f"TeachingKit: unknown master key {key!r}")
        vk = str(variant) if variant is not None else ""
        cache_key = (key, vk)
        mesh = self._masters.get(cache_key)
        if mesh is None:
            mesh = _BUILDERS[key](self, vk or None)
            self._masters[cache_key] = mesh
            label = self._label(key, variant)
            self.master_stats[label] = mesh_triangle_count(mesh)
            self.instance_counts.setdefault(label, 0)
        return mesh

    def _parent_for(self, col: bpy.types.Collection, key: str, variant: str | None, bid: str) -> bpy.types.Object:
        vk = str(variant) if variant is not None else ""
        pkey = (key, vk, bid)
        parent = self._group_parents.get(pkey)
        if parent is None:
            tag = f"{key}_{_safe_tag(vk)}" if vk else key
            pname = f"INST_ARCH_{tag}_{bid}"
            parent = create_empty(pname, col, location=(0.0, 0.0, 0.0), size=0.25)
            self._group_parents[pkey] = parent
        return parent

    def place(
        self,
        key: str,
        variant: str | None,
        bid: str,
        index: int,
        origin: tuple[float, float, float],
        yaw: float,
        col: bpy.types.Collection,
        scale=1.0,
    ) -> bpy.types.Object:
        mesh = self.master(key, variant)
        parent = self._parent_for(col, key, variant, bid)
        vk = str(variant) if variant is not None else ""
        tag = f"{key}_{_safe_tag(vk)}" if vk else key
        name = f"INST_ARCH_{tag}_{bid}_{index}"
        obj = place_instance(
            name,
            mesh,
            location=(float(origin[0]), float(origin[1]), float(origin[2])),
            rotation_euler=(0.0, 0.0, float(yaw)),
            scale=scale,
            collection=col,
            parent=parent,
        )
        self.instance_counts[self._label(key, variant)] += 1
        self._counters[(key, vk, bid)] += 1
        return obj

    def summary_lines(self) -> list[str]:
        lines = ["[teaching_kit] masters:"]
        for k in sorted(self.master_stats.keys()):
            lines.append(f"  {k}: tris={self.master_stats[k]} instances={self.instance_counts.get(k, 0)}")
        placed_total = sum(self.instance_counts.values())
        lines.append(f"  TOTAL placed instances={placed_total}")
        return lines
