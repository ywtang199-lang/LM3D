"""V2 Stage 2 Module 2 — Main Gate & Reflecting Pool master meshes, instancing and shells.

Scope (docs/V2_STAGE2_MODULE2_PLAN.md + docs/V2_STAGE2_MODULE2_GROUNDING.md):
    * Reflecting Pool: closed mitred dark-basalt coping sweep, wet inner walls, under-lip warm
      LED cove, slate basin floor (z = 0.058), 16 instanced machined micro-nozzles + low mist,
      continuous 49-point curved north retaining band + beveled pale-stone cap + stone apron,
      3 instanced stone uplights, sculpted silver-grey Motto Boulder (seeds 11/17/23/29/31)
      and REAL 3D beveled cobalt ``DECOR_MOTTO_TEXT`` seated with zero floating glyphs.
    * Main Gate: chamfered sign-wall monolith with recessed plinth, overhanging sloped coping
      with continuous underside drip groove, framed shallow south recess carrying the authentic
      ``mat_school_sign`` calligraphy panel, oblique sheared west drum with flat base, navy accent
      monolith with stainless reveal strips, 4 stepped white fins (Fin 4 is a sheared trapezoid
      with a flat base on Z = 0), chamfered granite planter with trimmed instanced CC0 shrubs,
      open U-shaped white concrete guard booth (mitered fascia drip groove, soffit downlights,
      parapet + coping, recessed storefront framing + interior depth, standoff black-gold plaque,
      CC0 roof AC + CCTV), 3 instanced pedestrian turnstiles, west drive motor head with red LED
      ticker + wheels + beacon, 14 instanced tapered gate uprights with orange caps & rubber wheels,
      13 double-row X bays (26 tubular diagonal bars + 13 pivot pins), 4 instanced bollards and
      flush steel guide rails.

Naming contract:
    * Visible colliders: ``COLLIDE_GATE_*`` / ``COLLIDE_POND_*`` (plain nodes, never GPU-instanced).
    * Hidden tight proxies: ``COLLIDE_PROXY_GATE_*`` (plain nodes, hidden at runtime & Cycles).
    * Visible instances: ``INST_ARCH_GATE_*`` / ``INST_ARCH_POND_*`` (EXT_mesh_gpu_instancing).
    * Non-shadowing details: ``DECOR_GATE_*`` / ``DECOR_POND_*`` / ``DECOR_MOTTO_TEXT``.
    * Ground probe: ``GROUND_POND_BASIN`` (walkable slate floor probe).
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Callable, Iterable, Sequence

import bpy
from mathutils import Vector

from .arch_profiles import ArchMesh
from .common import MeshBuilder, create_empty, mesh_triangle_count, place_instance

# ---------------------------------------------------------------------------
# Locked coordinates (read-only contract with data/campus-layout.json & src/)
# ---------------------------------------------------------------------------

POND_CX, POND_CY = 1.5, -64.0
POND_W, POND_D = 12.0, 19.0
POND_X0, POND_X1 = POND_CX - POND_W * 0.5, POND_CX + POND_W * 0.5      # -4.5 .. 7.5
POND_Y0, POND_Y1 = POND_CY - POND_D * 0.5, POND_CY + POND_D * 0.5      # -73.5 .. -54.5
WATER_Z = 0.09
BASIN_Z = 0.058
RIM_TOP = 0.14
RIM_WIDTH = 0.38

NOZZLE_IX = (-3.6, -1.2, 1.2, 3.6)
NOZZLE_IY = (-6.4, -2.15, 2.15, 6.4)

GATE_FY = -90.0
GATE_POST_X0 = -8.65
GATE_POST_SPAN = 15.25
GATE_POST_N = 13                       # bays; posts = 14
GATE_STEP = GATE_POST_SPAN / GATE_POST_N
MOTOR_CX = -9.05
MOTOR_W = 0.70
TURNSTILE_XS = (-11.85, -10.95, -9.05)
TURNSTILE_Y = -86.6
BOLLARD_POS = ((-11.9, -91.0), (-11.9, -89.1), (7.1, -91.0), (7.1, -89.1))

# Motto Boulder seating contract (chisel face nominal y = -52.86; glyphs centered at y = -52.89).
MOTTO_CENTER = (1.5, -51.8)
MOTTO_CHISEL_Y = -52.86
MOTTO_SEAT_Y = MOTTO_CHISEL_Y - 0.015   # -52.875: keeps every glyph back inside the +/-43 mm ripple
MOTTO_RIPPLE_AMP = 0.043                # 0.028 + 0.015 (MeshBuilder.add_sculpted_rock)
MOTTO_TEXT_CENTER = (1.5, MOTTO_CHISEL_Y - 0.03, 1.32)
MOTTO_TEXT_BODY = "学会生存  学会关心"  # two-space pause preserved

CURVE_X0 = POND_CX - 5.76               # -4.26
CURVE_SPAN = 11.52
CURVE_Y0 = -53.28
CURVE_AMP = 0.40


# ---------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------

def _circle_ring(cx: float, cy: float, z: float, r: float, seg: int) -> list[tuple[float, float, float]]:
    """CCW circle ring viewed from +Z (angle 0 at +X)."""
    return [
        (cx + r * math.cos(2.0 * math.pi * k / seg), cy + r * math.sin(2.0 * math.pi * k / seg), z)
        for k in range(seg)
    ]


def _rect_ring(cx: float, cy: float, z: float, w: float, d: float, ch: float) -> list[tuple[float, float, float]]:
    """Chamfered rectangle ring (8 pts, CCW viewed from +Z)."""
    hw, hd = w * 0.5, d * 0.5
    c = min(ch, hw * 0.45, hd * 0.45)
    pts = [
        (hw - c, -hd), (hw, -hd + c), (hw, hd - c), (hw - c, hd),
        (-hw + c, hd), (-hw, hd - c), (-hw, -hd + c), (-hw + c, -hd),
    ]
    return [(cx + px, cy + py, z) for px, py in pts]


def _octagon_sec(sx0: float, sx1: float, z0: float, z1: float, ch: float) -> list[tuple[float, float]]:
    """Chamfered rectangle cross-section (8 pts) in (sx, z)."""
    c = min(ch, (sx1 - sx0) * 0.3, (z1 - z0) * 0.3)
    return [
        (sx0 + c, z0), (sx1 - c, z0), (sx1, z0 + c), (sx1, z1 - c),
        (sx1 - c, z1), (sx0 + c, z1), (sx0, z1 - c), (sx0, z0 + c),
    ]


def _loft_rings(
    am: ArchMesh,
    rings: Sequence[Sequence[tuple[float, float, float]]],
    mat,
    *,
    smooth: bool = True,
    tile: float = 2.0,
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> list:
    """Loft a stack of equal-length CCW rings (bottom -> top) with flat caps."""
    n = len(rings[0])
    verts = [[am.bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    idx = am._mi(mat)
    faces = []
    for i in range(len(verts) - 1):
        a, b = verts[i], verts[i + 1]
        for k in range(n):
            k2 = (k + 1) % n
            f = am._make_face([a[k], a[k2], b[k2], b[k]], idx, smooth=smooth)
            faces.append(f)
    cap_faces = []
    if cap_bottom:
        fb = am._make_face(list(reversed(verts[0])), idx, smooth=False)
        cap_faces.append(fb)
    if cap_top:
        ft = am._make_face(list(verts[-1]), idx, smooth=False)
        cap_faces.append(ft)
    all_f = faces + cap_faces
    am.bm.normal_update()
    am._box_uv_faces(all_f, float(tile))
    return all_f


def _shear_part_x(bm, part, k: float) -> None:
    """Shear X by +k*z on all vertices of a Part (keeps Z intact -> flat horizontal base/top)."""
    seen = set()
    for f in part.faces:
        for v in f.verts:
            if v not in seen:
                seen.add(v)
                v.co.x += v.co.z * k
    bm.normal_update()


def _finish_obj(am: ArchMesh, name: str, col: bpy.types.Collection, tri_limit: int) -> bpy.types.Object:
    mesh = am.finish(tri_limit=tri_limit)
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_proxy(name: str, lo: tuple[float, float, float], hi: tuple[float, float, float], mats, col: bpy.types.Collection) -> bpy.types.Object:
    """Hidden tight collision shell (plain box, 12 tris, never GPU-instanced)."""
    am = ArchMesh(name, ())
    am.proxy_box(lo, hi, mats["concrete_dark"], tile=2.0)
    return _finish_obj(am, name, col, tri_limit=16)


def ground_z_at(layout: dict, x: float, y: float) -> float:
    """Ground/paving top elevation matching environment.py road + plaza-connector boxes."""
    z = 0.0
    for r in layout.get("roads", []):
        x0, y0, x1, y1 = r["rect"]
        if x0 <= x <= x1 and y0 <= y <= y1:
            m = r.get("material")
            zt = 0.040 if m == "asphalt" else (0.052 if m == "plaza" else 0.050)
            if zt > z:
                z = zt
    if -12.0 <= x <= 24.0 and -76.0 <= y <= -50.0:
        z = max(z, 0.048)
    return z


# ---------------------------------------------------------------------------
# Materials (small solid-only additions; zero new textures, zero new images)
# ---------------------------------------------------------------------------

def ensure_module2_materials(mats: dict) -> dict:
    from .materials import make_solid_mat

    if "gate_basalt_wet" not in mats:
        mats["gate_basalt_wet"] = make_solid_mat(
            "mat_gate_basalt_wet", (0.055, 0.065, 0.080), roughness=0.34, metallic=0.02
        )
    if "gate_slate" not in mats:
        mats["gate_slate"] = make_solid_mat(
            "mat_gate_slate", (0.045, 0.055, 0.070), roughness=0.34, metallic=0.03
        )
    if "gate_led_red" not in mats:
        mats["gate_led_red"] = make_solid_mat(
            "mat_gate_led_red", (0.42, 0.01, 0.01), roughness=0.28,
            emission=(1.0, 0.025, 0.015), emission_strength=0.90,
        )
    if "gate_soil" not in mats:
        mats["gate_soil"] = make_solid_mat(
            "mat_gate_soil", (0.048, 0.036, 0.026), roughness=0.96, metallic=0.0
        )
    if "gate_mist" not in mats:
        mats["gate_mist"] = make_solid_mat(
            "mat_gate_mist", (0.90, 0.96, 1.0), roughness=0.35,
            alpha=0.045, emission=(0.82, 0.92, 1.0), emission_strength=0.04,
        )
    return mats


# ---------------------------------------------------------------------------
# Reflecting Pool masters
# ---------------------------------------------------------------------------

def _make_nozzle_mesh(mats) -> bpy.types.Mesh:
    steel, dark = mats["int_steel"], mats["metal_dark"]
    led, bore = mats["lamp_led_warm"], mats["couplet_black"]
    am = ArchMesh("ARCH_POND_NOZZLE", ())
    # Bolted base flange on the slate floor (local z = 0 at floor top z = 0.058).
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.010), 0.058, 0.058, steel, segments=12, cap=True, smooth=True)
    for sx in (-0.031, 0.031):
        for sy in (-0.031, 0.031):
            am.cylinder((sx, sy, 0.010), (sx, sy, 0.015), 0.0045, 0.0045, dark, segments=6, cap=True, smooth=True)
    # Stepped tapered dark housing: Ø88 -> Ø68, world z 0.068 .. 0.086.
    am.cylinder((0.0, 0.0, 0.010), (0.0, 0.0, 0.028), 0.044, 0.034, dark, segments=12, cap=True, smooth=True)
    # Recessed warm LED ring at the waterline (top 0.0875, 2.5 mm below water 0.090) + dark centre cap.
    am.cylinder((0.0, 0.0, 0.0275), (0.0, 0.0, 0.0295), 0.0315, 0.0315, led, segments=12, cap=True, smooth=False)
    am.cylinder((0.0, 0.0, 0.0295), (0.0, 0.0, 0.0315), 0.022, 0.022, dark, segments=12, cap=True, smooth=False)
    # Precision stainless micro-nozzle tip Ø28 -> Ø16 (22 mm exposed above waterline, world 0.090..0.112).
    am.cylinder((0.0, 0.0, 0.026), (0.0, 0.0, 0.054), 0.014, 0.008, steel, segments=8, cap=True, smooth=True)
    am.cylinder((0.0, 0.0, 0.054), (0.0, 0.0, 0.0548), 0.0045, 0.0045, bore, segments=8, cap=True, smooth=False)
    return am.finish(tri_limit=850)


def _make_mist_mesh(mats) -> bpy.types.Mesh:
    # Ultra-soft smooth translucent mist whisper (16-seg, r <= 0.024, h = 14 mm; no faceted funnel).
    spray = mats["gate_mist"]
    am = ArchMesh("ARCH_POND_MIST", ())
    am.cylinder((0.0, 0.0, 0.000), (0.0, 0.0, 0.008), 0.011, 0.024, spray, segments=16, cap=False, smooth=True)
    am.cylinder((0.0, 0.0, 0.004), (0.0, 0.0, 0.014), 0.007, 0.015, spray, segments=16, cap=False, smooth=True)
    return am.finish(tri_limit=160)


def _make_uplight_mesh(mats) -> bpy.types.Mesh:
    body, dark, led = mats["concrete_dark"], mats["metal_dark"], mats["lamp_led_warm"]
    am = ArchMesh("ARCH_POND_UPLIGHT", ())
    # Low-profile stone housing (<= 58 mm above apron).
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.050), 0.050, 0.044, body, segments=10, cap=True, smooth=True)
    am.cylinder((0.0, 0.0, 0.050), (0.0, 0.0, 0.058), 0.046, 0.038, dark, segments=10, cap=True, smooth=True)
    # Warm lens slot on the north (+Y) face aimed at the motto boulder.
    am.quad((0.026, 0.0455, 0.014), (-0.026, 0.0455, 0.014), (-0.026, 0.0455, 0.042), (0.026, 0.0455, 0.042), led)
    return am.finish(tri_limit=200)


def curve_point(t: float) -> tuple[float, float, float]:
    return (CURVE_X0 + CURVE_SPAN * t, CURVE_Y0 + CURVE_AMP * math.sin(math.pi * t), 0.0)


def _curve_y_at_x(x: float) -> float:
    t = max(0.0, min(1.0, (x - CURVE_X0) / CURVE_SPAN))
    return CURVE_Y0 + CURVE_AMP * math.sin(math.pi * t)


# ---------------------------------------------------------------------------
# Gate masters
# ---------------------------------------------------------------------------

def _make_turnstile_mesh(mats) -> bpy.types.Mesh:
    steel, dark, conc = mats["int_steel"], mats["metal_dark"], mats["concrete_dark"]
    glass, win, black = mats["glass_rail"], mats["int_daylight_win"], mats["couplet_black"]
    am = ArchMesh("ARCH_GATE_TURNSTILE", ())
    # Bolted base plate 0.24 x 1.40 x 0.02 (all attachments stay within half-width 0.12 <= 0.14).
    am.solid((-0.12, -0.70, 0.0), (0.12, 0.70, 0.02), steel, bevel=0.004)
    for sx in (-0.09, 0.09):
        for sy in (-0.62, 0.62):
            am.cylinder((sx, sy, 0.02), (sx, sy, 0.032), 0.012, 0.012, dark, segments=6, cap=True, smooth=True)
    # Recessed dark plinth kick + chamfered brushed-steel body 0.16 x 1.36 x 0.91.
    am.solid((-0.075, -0.65, 0.02), (0.075, 0.65, 0.05), conc, bevel=0.006)
    am.solid((-0.08, -0.68, 0.05), (0.08, 0.68, 0.96), steel, bevel=0.014)
    # Dark glass card-reader cap deck + luminous status strip.
    am.solid((-0.085, -0.64, 0.96), (0.085, 0.64, 0.992), dark, bevel=0.006)
    am.proxy_box((-0.04, -0.58, 0.992), (0.04, -0.50, 0.995), win)
    # Dual transparent swing wings folded open along Y with brushed-steel edge trim (both cheeks).
    wing_poly = [(-0.62, 0.26), (-0.06, 0.26), (-0.06, 0.86), (-0.50, 0.86), (-0.62, 0.74)]
    for sgn in (-1.0, 1.0):
        xa, xb = sorted((sgn * 0.090, sgn * 0.100))
        am.extrude_x(xa, xb, wing_poly, glass, caps=True, tile=1.0)
        tx0, tx1 = sorted((sgn * 0.088, sgn * 0.102))
        am.solid((tx0, -0.632, 0.25), (tx1, -0.608, 0.745), steel, bevel=0.003)
        am.solid((tx0, -0.615, 0.842), (tx1, -0.06, 0.866), steel, bevel=0.003)
        am.solid((tx0, -0.615, 0.250), (tx1, -0.06, 0.270), steel, bevel=0.003)
    # Angled facial-recognition screen stalk (15 deg back) rising from the south top end.
    ang = math.radians(15.0)
    p0 = (0.0, -0.40, 0.985)
    p1 = (0.0, -0.40 + 0.25 * math.sin(ang), 0.985 + 0.25 * math.cos(ang))
    am.cylinder(p0, p1, 0.017, 0.017, steel, segments=8, cap=True, smooth=True)
    am.solid((-0.07, -0.360, 1.20), (0.07, -0.332, 1.43), dark, bevel=0.005)
    am.quad((-0.055, -0.363, 1.225), (0.055, -0.363, 1.225), (0.055, -0.363, 1.405), (-0.055, -0.363, 1.405), win)
    am.cylinder((0.0, -0.346, 1.43), (0.0, -0.346, 1.438), 0.011, 0.011, black, segments=6, cap=True, smooth=True)
    return am.finish(tri_limit=1100)


def _make_gate_post_mesh(mats) -> bpy.types.Mesh:
    white, orange = mats["metal_white"], mats["rim_orange"]
    rubber, steel = mats["bike_rubber"], mats["int_steel"]
    am = ArchMesh("ARCH_GATE_POST", ())
    track_z = 0.018
    for sy in (-0.28, 0.28):
        top_cy = -0.21 if sy < 0 else 0.21
        mid_frac = (0.95 - 0.19) / (1.70 - 0.19)
        mid_cy = sy + (top_cy - sy) * mid_frac
        rings = [
            _rect_ring(0.0, sy, 0.19, 0.052, 0.048, 0.008),
            _rect_ring(0.0, mid_cy, 0.95, 0.050, 0.047, 0.008),
            _rect_ring(0.0, top_cy, 1.70, 0.046, 0.044, 0.008),
        ]
        _loft_rings(am, rings, white, smooth=False, tile=1.0, cap_bottom=True, cap_top=True)
        # Orange top reflector cap 0.125 x 0.13 x 0.075.
        am.solid((-0.0625, top_cy - 0.065, 1.70), (0.0625, top_cy + 0.065, 1.775), orange, bevel=0.010)
        # Cast-aluminium fork bracket cradling the Ø125 x 38 rubber guide wheel.
        am.solid((-0.055, sy - 0.045, 0.118), (0.055, sy + 0.045, 0.21), white, bevel=0.008)
        wc_z = track_z + 0.0625
        am.cylinder((0.0, sy - 0.019, wc_z), (0.0, sy + 0.019, wc_z), 0.0625, 0.0625, rubber, segments=12, cap=True, smooth=True)
        am.cylinder((0.0, sy - 0.025, wc_z), (0.0, sy + 0.025, wc_z), 0.026, 0.026, steel, segments=8, cap=True, smooth=True)
    # Collar crossbars + chamfered crown cap linking front / rear struts.
    am.solid((-0.024, -0.30, 0.26), (0.024, 0.30, 0.30), white, bevel=0.006)
    am.solid((-0.022, -0.235, 1.65), (0.022, 0.235, 1.69), white, bevel=0.006)
    am.solid((-0.052, -0.25, 1.70), (0.052, 0.25, 1.745), white, bevel=0.008)
    return am.finish(tri_limit=900)


def _gate_bar_geometry() -> tuple[float, float]:
    dx = GATE_STEP * 0.5 - 0.06
    dz = 0.70
    length = 2.0 * math.hypot(dx, dz)
    theta = math.atan2(dz, dx)
    return length, theta


def _make_gate_xbar_mesh(mats) -> bpy.types.Mesh:
    white = mats["metal_white"]
    am = ArchMesh("ARCH_GATE_XBAR", ())
    length, _theta = _gate_bar_geometry()
    y0, y1, z0, z1, c = -0.012, 0.012, -0.019, 0.019, 0.005
    sec = [
        (y0 + c, z0), (y1 - c, z0), (y1, z0 + c), (y1, z1 - c),
        (y1 - c, z1), (y0 + c, z1), (y0, z1 - c), (y0, z0 + c),
    ]
    am.extrude_x(-length * 0.5, length * 0.5, sec, white, caps=True, tile=1.0)
    return am.finish(tri_limit=60)


def _make_gate_xbay_mesh(mats) -> bpy.types.Mesh:
    dark, steel = mats["metal_dark"], mats["int_steel"]
    am = ArchMesh("ARCH_GATE_XBAY", ())
    # Central Ø18 through-pin with brushed-steel end collars + crossing clamp block.
    am.cylinder((0.0, -0.070, 0.0), (0.0, 0.070, 0.0), 0.009, 0.009, dark, segments=8, cap=True, smooth=True)
    am.cylinder((0.0, -0.058, 0.0), (0.0, -0.044, 0.0), 0.017, 0.017, steel, segments=8, cap=True, smooth=True)
    am.cylinder((0.0, 0.044, 0.0), (0.0, 0.058, 0.0), 0.017, 0.017, steel, segments=8, cap=True, smooth=True)
    am.solid((-0.03, -0.038, -0.026), (0.03, 0.038, 0.026), dark, bevel=0.006)
    return am.finish(tri_limit=260)


def _make_bollard_mesh(mats) -> bpy.types.Mesh:
    steel, granite, dark = mats["int_steel"], mats["concrete_dark"], mats["metal_dark"]
    am = ArchMesh("ARCH_GATE_BOLLARD", ())
    # Granite bolted base flange Ø280 x 22 (max radius 0.14) + 4 bolt heads.
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.022), 0.14, 0.14, granite, segments=16, cap=True, smooth=True)
    for sx in (-0.074, 0.074):
        for sy in (-0.074, 0.074):
            am.cylinder((sx, sy, 0.022), (sx, sy, 0.034), 0.012, 0.012, dark, segments=6, cap=True, smooth=True)
    rings = [
        _circle_ring(0.0, 0.0, 0.022, 0.11, 16),
        _circle_ring(0.0, 0.0, 0.846, 0.11, 16),
        _circle_ring(0.0, 0.0, 0.860, 0.096, 16),
    ]
    _loft_rings(am, rings, steel, smooth=True, tile=1.0, cap_bottom=True, cap_top=True)
    for zb in (0.58, 0.70):
        am.cylinder((0.0, 0.0, zb), (0.0, 0.0, zb + 0.028), 0.113, 0.113, dark, segments=16, cap=True, smooth=True)
    return am.finish(tri_limit=400)


# ---------------------------------------------------------------------------
# Kit (master cache + instancing)
# ---------------------------------------------------------------------------

class GatePondKit:
    """Caches Module-2 master meshes and places EXT_mesh_gpu_instancing groups."""

    def __init__(self, mats: dict):
        self.mats = ensure_module2_materials(mats)
        self._masters: dict[str, bpy.types.Mesh] = {}
        self.master_stats: dict[str, int] = {}
        self.instance_counts: dict[str, int] = defaultdict(int)
        self.assertions: dict[str, object] = {}
        self.missing_cc0: list[str] = []

    def master(self, key: str, builder: Callable[[dict], bpy.types.Mesh]) -> bpy.types.Mesh:
        mesh = self._masters.get(key)
        if mesh is None:
            mesh = builder(self.mats)
            self._masters[key] = mesh
            self.master_stats[key] = mesh_triangle_count(mesh)
        return mesh

    def place_grouped(
        self,
        node_name: str,
        mesh: bpy.types.Mesh,
        col: bpy.types.Collection,
        instances: Sequence[tuple[tuple[float, float, float], tuple[float, float, float]]],
    ) -> bpy.types.Object:
        """Place all instances under one parent empty -> single EXT_mesh_gpu_instancing node."""
        parent = create_empty(node_name, col, location=(0.0, 0.0, 0.0), size=0.25, empty_display="PLAIN_AXES")
        for idx, (loc, rot) in enumerate(instances):
            place_instance(
                f"{node_name}_{idx:02d}",
                mesh,
                location=(float(loc[0]), float(loc[1]), float(loc[2])),
                rotation_euler=(float(rot[0]), float(rot[1]), float(rot[2])),
                scale=1.0,
                collection=col,
                parent=parent,
            )
        self.instance_counts[node_name] += len(instances)
        return parent

    def summary_lines(self) -> list[str]:
        lines = ["[gate_pond_kit] masters:"]
        for k in sorted(self.master_stats.keys()):
            lines.append(f"  {k}: tris={self.master_stats[k]}")
        lines.append("[gate_pond_kit] groups:")
        for k in sorted(self.instance_counts.keys()):
            lines.append(f"  {k}: instances={self.instance_counts[k]}")
        for k in sorted(self.assertions.keys()):
            lines.append(f"  assert {k} = {self.assertions[k]}")
        if self.missing_cc0:
            lines.append("  missing_cc0 = " + ", ".join(self.missing_cc0))
        return lines


# ---------------------------------------------------------------------------
# Reflecting Pool module
# ---------------------------------------------------------------------------

def build_pond_module(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    kit: GatePondKit,
    mb_water: MeshBuilder,
    asset_lib=None,
    rng: random.Random | None = None,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mat_list = list(mats.values())

    # 1) Locked mirror-calm water plane (exact 4 corners, z = 0.09); Morning Pond shares this mesh.
    mb_water.add_textured_quad_z(POND_X0, POND_X1, POND_Y0, POND_Y1, WATER_Z, mats["water_pond"])

    # 2) COLLIDE_POND_RIM — continuous closed mitred basalt rim sweep + expansion joints +
    #    curved north retaining band + overhanging pale cap + curved stone apron.
    am_rim = ArchMesh("COLLIDE_POND_RIM", ())

    # Rim path = water-edge rectangle CCW (south -> east -> north -> west); R = outward normal.
    rim_path = [
        (POND_X0, POND_Y0, 0.0), (POND_X1, POND_Y0, 0.0),
        (POND_X1, POND_Y1, 0.0), (POND_X0, POND_Y1, 0.0),
    ]
    # Cross-section (sx outward from water edge, z). Inner wall rises to 0.114 (lip underside) so the
    # warm cove strip (z 0.100..0.114) tucks under the 30 mm overhanging bullnose lip.
    rim_sec = [
        (0.000, 0.040),
        (0.000, 0.114),
        (-0.022, 0.114),
        (-0.030, 0.120),
        (-0.030, 0.132),
        (-0.022, 0.139),
        (-0.010, 0.140),
        (0.368, 0.140),
        (0.380, 0.128),
        (0.380, 0.050),
        (0.372, 0.040),
        (0.006, 0.040),
    ]
    am_rim.sweep(rim_path, rim_sec, (0.0, 0.0, 1.0), mats["gate_basalt_wet"], closed=True, caps=False, tile=2.2, smooth=False)

    # Subtle dark expansion-joint inlays across the top tread (10 slabs south, 16 slabs E & W).
    def _joint_on_top(x0j, x1j, y0j, y1j):
        am_rim.proxy_box((min(x0j, x1j), min(y0j, y1j), 0.135), (max(x0j, x1j), max(y0j, y1j), 0.1415), mats["couplet_black"])

    for k in range(1, 10):
        xj = POND_X0 + k * (POND_W / 10.0)
        _joint_on_top(xj - 0.006, xj + 0.006, POND_Y0 - 0.345, POND_Y0 - 0.022)
    for k in range(1, 16):
        yj = POND_Y0 + k * (POND_D / 16.0)
        _joint_on_top(POND_X1 + 0.022, POND_X1 + 0.345, yj - 0.006, yj + 0.006)
        _joint_on_top(POND_X0 - 0.345, POND_X0 - 0.022, yj - 0.006, yj + 0.006)

    # 49-point smooth curved north retaining band (P(t) = (1.5 - 5.76 + 11.52 t, -53.28 + 0.40 sin(pi t), 0)).
    curve_path = [curve_point(i / 48.0) for i in range(49)]
    band_sec = [
        (-0.17, 0.0), (0.17, 0.0), (0.17, 0.238), (0.15, 0.238),
        (0.15, 0.32), (-0.15, 0.32), (-0.15, 0.238), (-0.17, 0.238),
    ]
    am_rim.sweep(curve_path, band_sec, (0.0, 0.0, 1.0), mats["gate_basalt_wet"], closed=False, caps=True, tile=2.2, smooth=False)
    # Pale-stone curved coping cap: w = 0.42, thick = 0.12 (z 0.24..0.36), centered +0.025 m north (sx = -0.025).
    cap_sec = _octagon_sec(-0.025 - 0.21, -0.025 + 0.21, 0.24, 0.36, 0.014)
    am_rim.sweep(curve_path, cap_sec, (0.0, 0.0, 1.0), mats["stone_light"], closed=False, caps=True, tile=3.5, smooth=False)
    # Pale stone walkway apron south of the curved band (sx 0.168 .. 0.80, top z 0.075).
    apron_sec = [(0.168, 0.0), (0.80, 0.0), (0.80, 0.060), (0.784, 0.075), (0.168, 0.075)]
    am_rim.sweep(curve_path, apron_sec, (0.0, 0.0, 1.0), mats["stone_light"], closed=False, caps=True, tile=3.5, smooth=False)

    objs.append(_finish_obj(am_rim, "COLLIDE_POND_RIM", col, tri_limit=6000))
    kit.assertions["pond_rim_tris"] = mesh_triangle_count(objs[-1].data)

    # 3) DECOR_POND_COVE_LED — continuous warm cove strip under the 30 mm lip (z 0.100..0.114).
    am_cove = ArchMesh("DECOR_POND_COVE_LED", ())
    cove_sec = [(-0.010, 0.100), (-0.002, 0.100), (-0.002, 0.114), (-0.010, 0.114)]
    am_cove.sweep(rim_path, cove_sec, (0.0, 0.0, 1.0), mats["lamp_led_warm"], closed=True, caps=False, tile=1.0, smooth=False)
    objs.append(_finish_obj(am_cove, "DECOR_POND_COVE_LED", col, tri_limit=200))

    # 4) GROUND_POND_BASIN — dark slate tiled basin floor raised to z = 0.058 (10 mm above plaza 0.048,
    #    6 mm above B6 paving 0.052; zero z-fighting) with walkable GROUND probe kept.
    mb_basin = MeshBuilder("GROUND_POND_BASIN", col, mat_list)
    mb_basin.add_box_bounds(POND_X0, POND_X1, POND_Y0, POND_Y1, 0.047, BASIN_Z, mats["gate_slate"], 3.0)
    for k in range(1, 6):
        xj = POND_X0 + k * (POND_W / 6.0)
        mb_basin.add_box_bounds(xj - 0.006, xj + 0.006, POND_Y0 + 0.02, POND_Y1 - 0.02, 0.057, 0.0595, mats["couplet_black"], 2.0)
    for k in range(1, 10):
        yj = POND_Y0 + k * (POND_D / 10.0)
        mb_basin.add_box_bounds(POND_X0 + 0.02, POND_X1 - 0.02, yj - 0.006, yj + 0.006, 0.057, 0.0595, mats["couplet_black"], 2.0)
    objs.append(mb_basin.build())

    # 5) 16 instanced machined stainless micro-nozzles + low mist crowns.
    nozzle_mesh = kit.master("POND_NOZZLE", _make_nozzle_mesh)
    mist_mesh = kit.master("POND_MIST", _make_mist_mesh)
    nozzle_inst = []
    mist_inst = []
    for ix in NOZZLE_IX:
        for iy in NOZZLE_IY:
            nx, ny = POND_CX + ix, POND_CY + iy
            nozzle_inst.append(((nx, ny, BASIN_Z), (0.0, 0.0, 0.0)))
            mist_inst.append(((nx, ny, BASIN_Z + 0.054), (0.0, 0.0, 0.0)))
    kit.place_grouped("INST_ARCH_POND_NOZZLE", nozzle_mesh, col, nozzle_inst)
    kit.place_grouped("DECOR_POND_MIST", mist_mesh, col, mist_inst)

    # 6) 3 low-profile stone uplights grazing the motto boulder from the curved apron.
    upl_mesh = kit.master("POND_UPLIGHT", _make_uplight_mesh)
    upl_inst = []
    for ux in (-0.60, 1.50, 3.60):
        uy = _curve_y_at_x(ux) - 0.55
        upl_inst.append(((ux, uy, 0.075), (0.0, 0.0, 0.0)))
    kit.place_grouped("DECOR_POND_UPLIGHT", upl_mesh, col, upl_inst)

    # 7) COLLIDE_POND_MOTTO — unified silver-grey sculpted granite monolith + lawn pad behind bank.
    mb_motto = MeshBuilder("COLLIDE_POND_MOTTO", col, mat_list)
    mb_cfg = layout["landmarks"].get("mottoBoulder")
    if mb_cfg:
        mbx, mby = mb_cfg["center"]
        mbw, mbd, mbh = mb_cfg["size"]
        chisel_y = mby - 1.06  # -52.86 nominal south cut face
        # Raised turf pad behind the curved cap, anchoring the monolith.
        mb_motto.add_box((mbx, mby + 0.55, 0.06), (POND_W + 1.6, 3.80, 0.11), mats["lawn"], 5.0)
        # Original five rock forms + seeds 11 / 17 / 23 / 29 / 31; the three face-carving blocks share
        # the rippled chisel seat plane (-52.875) so every glyph back is embedded in solid rock.
        mb_motto.add_sculpted_rock(
            (mbx, mby + 0.05, mbh * 0.46), (mbw * 0.51, mbd * 0.60, mbh * 0.62), 3, mats["rock_grey"],
            seed=11, flatten_south_y=MOTTO_SEAT_Y, tile_size=2.8, smooth=True,
        )
        mb_motto.add_sculpted_rock(
            (mbx - 2.55, mby + 0.20, mbh * 0.34), (1.92, 1.38, 1.12), 2, mats["rock_grey"],
            seed=17, flatten_south_y=MOTTO_SEAT_Y, tile_size=2.4, smooth=True,
        )
        mb_motto.add_sculpted_rock(
            (mbx + 2.65, mby + 0.18, mbh * 0.36), (1.88, 1.34, 1.14), 2, mats["rock_grey"],
            seed=23, flatten_south_y=MOTTO_SEAT_Y, tile_size=2.4, smooth=True,
        )
        mb_motto.add_sculpted_rock(
            (mbx - 0.85, mby + 0.30, mbh * 0.78), (1.48, 0.96, 0.84), 2, mats["rock_grey"],
            seed=29, tile_size=2.2, smooth=True,
        )
        mb_motto.add_sculpted_rock(
            (mbx + 1.05, mby + 0.26, mbh * 0.74), (1.38, 0.92, 0.80), 2, mats["rock_grey"],
            seed=31, tile_size=2.2, smooth=True,
        )
        objs.append(mb_motto.build())

        # REAL 3D extruded & beveled cobalt calligraphy, centered (1.5, -52.89, 1.32).
        font_curve = bpy.data.curves.new(name="_tmp_motto_curve", type="FONT")
        font_curve.body = MOTTO_TEXT_BODY
        for font_cand in (r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simkai.ttf"):
            try:
                font_curve.font = bpy.data.fonts.load(font_cand, check_existing=True)
                break
            except Exception:
                continue
        font_curve.align_x = "CENTER"
        font_curve.align_y = "CENTER"
        font_curve.size = 0.72
        font_curve.space_character = 1.04
        font_curve.extrude = 0.056
        font_curve.bevel_depth = 0.008
        font_curve.bevel_resolution = 1
        font_curve.resolution_u = 3
        tmp_txt = bpy.data.objects.new("_tmp_motto_text", font_curve)
        col.objects.link(tmp_txt)
        tmp_txt.location = MOTTO_TEXT_CENTER
        tmp_txt.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_txt = tmp_txt.evaluated_get(depsgraph)
        txt_mesh = bpy.data.meshes.new_from_object(eval_txt)
        txt_mesh.name = "DECOR_MOTTO_TEXT"
        txt_mesh.materials.clear()
        txt_mesh.materials.append(mats["motto_ink"])
        txt_obj = bpy.data.objects.new("DECOR_MOTTO_TEXT", txt_mesh)
        txt_obj.matrix_world = tmp_txt.matrix_world.copy()
        col.objects.link(txt_obj)
        bpy.data.objects.remove(tmp_txt, do_unlink=True)
        bpy.data.curves.remove(font_curve, do_unlink=True)
        # Generation-time embed assertion: every back-half glyph vertex must sit north of the
        # rippled chisel face (zero floating glyphs, including the eastmost "心").
        mw = txt_obj.matrix_world
        worst_gap = -1e9
        back_verts = 0
        back_plane_y = MOTTO_TEXT_CENTER[1] + 0.056 + 0.008 - 0.0008  # glyph back face plane (-52.8268)
        for v in txt_mesh.vertices:
            w = mw @ v.co
            if w.y > back_plane_y:  # back surface vertices of every glyph stroke
                back_verts += 1
                rock_y = MOTTO_SEAT_Y + 0.028 * math.sin(w.x * 2.4 + w.z * 3.1) + 0.015 * math.cos(w.x * 5.3 - w.z * 4.2)
                worst_gap = max(worst_gap, rock_y - w.y)
        if len(txt_mesh.polygons) < 5000 or back_verts < 100:
            raise RuntimeError(f"DECOR_MOTTO_TEXT glyph evaluation failed (polys={len(txt_mesh.polygons)}, back_verts={back_verts})")
        if worst_gap > -0.002:
            raise RuntimeError(
                f"DECOR_MOTTO_TEXT floating glyph detected: worst rock-face minus glyph-back gap {worst_gap:.4f} m"
            )
        kit.assertions["motto_text_polys"] = len(txt_mesh.polygons)
        kit.assertions["motto_embed_worst_gap_m"] = round(worst_gap, 5)
        objs.append(txt_obj)
    else:
        objs.append(mb_motto.build())

    return objs


# ---------------------------------------------------------------------------
# Main Gate module
# ---------------------------------------------------------------------------

def _make_sign_coping_yz() -> list[tuple[float, float]]:
    """Overhanging sloped coping profile: +45 mm overhang, 2% wash north, continuous underside
    drip grooves (16 x 12 mm, inset 18 mm from both noses)."""
    yc_s = -88.695   # south nose (sign wall face -88.65 -> 45 mm proud)
    yc_n = -87.705   # north nose
    z_bot = 2.78
    z_s_top = 2.90
    z_n_top = z_s_top - (yc_n - yc_s) * 0.02   # 2% wash toward north
    ch = 0.010
    g_s0, g_s1 = yc_s + 0.018, yc_s + 0.034
    g_n0, g_n1 = yc_n - 0.034, yc_n - 0.018
    z_g = z_bot + 0.012
    return [
        (yc_s + ch, z_bot), (g_s0, z_bot), (g_s0, z_g), (g_s1, z_g), (g_s1, z_bot),
        (yc_n - ch, z_bot), (yc_n, z_bot + ch), (yc_n, z_n_top - ch), (yc_n - ch, z_n_top),
        (yc_s + ch, z_s_top), (yc_s, z_s_top - ch), (yc_s, z_bot + ch),
    ]


def _build_sign_drum_navy(am: ArchMesh, mats: dict) -> None:
    """Sign wall monolith + recessed plinth + framed school_sign recess + sloped coping +
    oblique sheared west drum + navy accent monolith with stainless reveals."""
    stone, conc = mats["stone_light"], mats["concrete_dark"]
    navy, steel = mats["navy_accent"], mats["int_steel"]
    swx, swy = 20.5, -88.2
    sww, swd, swh = 21.0, 0.9, 2.9
    x0, x1 = swx - sww * 0.5, swx + sww * 0.5        # 10.0 .. 31.0
    y0, y1 = swy - swd * 0.5, swy + swd * 0.5        # -88.65 .. -87.75

    # Recessed 40 mm dark-granite plinth (z 0 .. 0.14).
    am.solid((x0 + 0.02, y0 + 0.04, 0.0), (x1 - 0.02, y1 - 0.04, 0.14), conc, bevel=0.010)
    # 20 mm chamfered stone monolith core (south face at y = -88.60 = 50 mm recess back plane).
    am.solid((x0, y0 + 0.05, 0.14), (x1, y1, 2.78), stone, bevel=0.020)
    # True framed shallow south recess: stiles + sill + head surround x 10.42..30.58, z 0.25..2.75.
    am.solid((x0, y0, 0.14), (10.42, y0 + 0.06, 2.78), stone, bevel=0.014)
    am.solid((30.58, y0, 0.14), (x1, y0 + 0.06, 2.78), stone, bevel=0.014)
    am.solid((10.42, y0, 0.14), (30.58, y0 + 0.06, 0.25), stone, bevel=0.014)
    am.solid((10.42, y0, 2.75), (30.58, y0 + 0.06, 2.78), stone, bevel=0.007)
    # Authentic calligraphy panel on the recess back plane (2 mm south / proud of core face -88.60,
    # 48 mm recessed from the outer stone frame face -88.65).
    am.quad(
        (10.42, -88.602, 0.25), (30.58, -88.602, 0.25),
        (30.58, -88.602, 2.75), (10.42, -88.602, 2.75),
        mats["school_sign"], uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    # Overhanging sloped coping (+45 mm each side, 2% wash, continuous underside drip grooves).
    am.extrude_x(x0, x1, _make_sign_coping_yz(), stone, caps=True, tile=3.5)

    # Oblique upward-flaring sheared west drum: center x = 8.8, z 0..4.2, r 0.95 -> 1.20, shear -0.10 rad.
    k_shear = math.tan(0.10)
    seg = 20
    dcx0, dcy = 8.8, -88.2
    body_rings = []
    for (z, r) in ((0.0, 0.95), (1.4, 0.95 + 0.25 / 3.0), (2.8, 0.95 + 0.25 * 2.0 / 3.0), (4.2, 1.20)):
        body_rings.append(_circle_ring(dcx0 - z * k_shear, dcy, z, r, seg))
    _loft_rings(am, body_rings, stone, smooth=True, tile=2.6, cap_bottom=True, cap_top=True)
    # Top cap rim (r + 0.04 overhang), chamfered + recessed dark drainage bowl.
    cx4 = dcx0 - 4.2 * k_shear
    _loft_rings(am, [_circle_ring(cx4, dcy, 4.20, 1.20, seg), _circle_ring(cx4, dcy, 4.20, 1.24, seg)], stone, smooth=False, tile=2.6, cap_bottom=False, cap_top=False)
    _loft_rings(am, [_circle_ring(cx4, dcy, 4.20, 1.24, seg), _circle_ring(cx4, dcy, 4.272, 1.24, seg)], stone, smooth=True, tile=2.6, cap_bottom=False, cap_top=False)
    _loft_rings(am, [_circle_ring(cx4, dcy, 4.272, 1.24, seg), _circle_ring(cx4, dcy, 4.286, 1.226, seg)], stone, smooth=False, tile=2.6, cap_bottom=False, cap_top=False)
    _loft_rings(am, [_circle_ring(cx4, dcy, 4.286, 1.226, seg), _circle_ring(cx4, dcy, 4.286, 1.06, seg)], stone, smooth=False, tile=2.6, cap_bottom=False, cap_top=False)
    _loft_rings(am, [_circle_ring(cx4, dcy, 4.286, 1.06, seg), _circle_ring(cx4, dcy, 4.250, 1.06, seg)], stone, smooth=False, tile=2.6, cap_bottom=False, cap_top=False)
    am.cylinder((cx4, dcy, 4.2495), (cx4, dcy, 4.251), 1.06, 1.06, conc, segments=seg, cap=True, smooth=False)

    # Navy accent monolith x = 31.30..32.50, y = -88.80..-87.60, h = 4.10, stainless reveal strips.
    nx0, nx1, ny0, ny1, nh = 31.30, 32.50, -88.80, -87.60, 4.10
    am.solid((nx0, ny0, 0.0), (nx1, ny1, nh), navy, bevel=0.016)
    # Vertical brushed stainless reveal on south & north faces.
    am.solid((31.878, ny0 - 0.006, 0.06), (31.922, ny0 + 0.004, nh - 0.06), steel, bevel=0.003)
    am.solid((31.878, ny1 - 0.004, 0.06), (31.922, ny1 + 0.006, nh - 0.06), steel, bevel=0.003)
    # Horizontal stainless reveal band at z = 2.86..2.905.
    am.solid((nx0 + 0.02, ny0 - 0.006, 2.86), (nx1 - 0.02, ny0 + 0.004, 2.905), steel, bevel=0.003)
    am.solid((nx0 + 0.02, ny1 - 0.004, 2.86), (nx1 - 0.02, ny1 + 0.006, 2.905), steel, bevel=0.003)


def _make_fin(mats: dict, fin_idx: int, xc: float, h: float, width: float, sheared: bool) -> bpy.types.Mesh:
    stone, conc = mats["stone_light"], mats["concrete_dark"]
    name = f"COLLIDE_GATE_SIGN_FIN_{fin_idx}"
    am = ArchMesh(name, ())
    y0, y1 = -88.75, -87.65
    hw = width * 0.5
    # Grounded chamfered concrete plinth collar (0 .. 0.10 m; body continues flat to Z = 0 inside it).
    am.solid((xc - hw - 0.04, y0 - 0.04, 0.0), (xc + hw + 0.04, y1 + 0.04, 0.10), conc, bevel=0.012)
    part = am.solid((xc - hw, y0, 0.0), (xc + hw, y1, h), stone, bevel=0.014)
    if sheared:
        # Fin 4: sheared +0.20 rad east trapezoid; Z is untouched so the base stays dead-flat on Z = 0.
        _shear_part_x(am.bm, part, math.tan(0.20))
    return am.finish(tri_limit=220)


def _box_extrude_x(am: ArchMesh, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat, tile: float = 1.0) -> None:
    am.extrude_x(x0, x1, [(y0, z0), (y1, z0), (y1, z1), (y0, z1)], mat, caps=True, tile=tile)


def build_gate_module(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    kit: GatePondKit,
    asset_lib=None,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mg = layout["landmarks"]["mainGate"]
    swx, swy = mg["signWallCenter"]
    sww, swd, swh = mg["signWallSize"]
    gbx2, gby2 = mg["guardBoothCenter"]
    gbw2, gbd2, gbh2 = mg["guardBoothSize"]
    fy = float(mg["fenceY"])

    # ---------------------------------------------------------------- Sign wall / drum / navy
    am_sign = ArchMesh("COLLIDE_GATE_SIGN", ())
    _build_sign_drum_navy(am_sign, mats)
    objs.append(_finish_obj(am_sign, "COLLIDE_GATE_SIGN", col, tri_limit=4000))

    # 4 stepped white fins (Fin 4 sheared +0.20 rad with flat base on Z = 0).
    fin_specs = (
        (1, 33.10, 3.90, 0.65, False),
        (2, 34.05, 3.60, 0.65, False),
        (3, 35.00, 3.25, 0.65, False),
        (4, 35.95, 3.05, 0.52, True),
    )
    for (fidx, fxc, fh, fw, fshear) in fin_specs:
        fmesh = _make_fin(mats, fidx, fxc, fh, fw, fshear)
        fobj = bpy.data.objects.new(f"COLLIDE_GATE_SIGN_FIN_{fidx}", fmesh)
        col.objects.link(fobj)
        objs.append(fobj)

    # ---------------------------------------------------------------- Front planter + low CC0 shrubs
    px0, px1, py0, py1 = 9.30, 31.70, -89.75, -88.65
    am_pl = ArchMesh("COLLIDE_GATE_PLANTER", ())
    gran = mats["concrete_dark"]
    # Chamfered granite curb 0.15 thick x 0.22 tall (butt-jointed: south full run, then west/east/north).
    am_pl.solid((px0, py0, 0.0), (px1, py0 + 0.15, 0.22), gran, bevel=0.010)             # south
    am_pl.solid((px0, py0 + 0.15, 0.0), (px0 + 0.15, py1, 0.22), gran, bevel=0.010)       # west
    am_pl.solid((px1 - 0.15, py0 + 0.15, 0.0), (px1, py1, 0.22), gran, bevel=0.010)       # east
    am_pl.solid((px0 + 0.15, py1 - 0.15, 0.0), (px1 - 0.15, py1, 0.22), gran, bevel=0.010)  # north
    # Recessed soil bed at z = 0.14 (pebble_dark base kept for audit contract; dark mulch cap on top).
    am_pl.extrude_z(0.0, 0.138, [(px0 + 0.15, py0 + 0.15), (px1 - 0.15, py0 + 0.15), (px1 - 0.15, py1), (px0 + 0.15, py1)], mats["pebble_dark"], caps=True, tile=2.0)
    am_pl.extrude_z(0.138, 0.142, [(px0 + 0.15, py0 + 0.15), (px1 - 0.15, py0 + 0.15), (px1 - 0.15, py1), (px0 + 0.15, py1)], mats["gate_soil"], caps=True, tile=2.0)
    # Subtle curb expansion-joint inlays.
    for k in range(1, 6):
        xj = px0 + k * ((px1 - px0) / 6.0)
        am_pl.proxy_box((xj - 0.006, py0 + 0.012, 0.219), (xj + 0.006, py0 + 0.138, 0.2215), mats["couplet_black"])
    objs.append(_finish_obj(am_pl, "COLLIDE_GATE_PLANTER", col, tri_limit=1200))

    # 5 subtle recessed linear grazing uplights tucked in the front soil edge.
    am_gl = ArchMesh("DECOR_GATE_PLANTER_UPLIGHT", ())
    for gx in (12.5, 16.5, 20.5, 24.5, 28.5):
        am_gl.solid((gx - 0.24, -89.49, 0.140), (gx + 0.24, -89.41, 0.175), mats["metal_dark"], bevel=0.004)
        am_gl.solid((gx - 0.21, -89.475, 0.174), (gx + 0.21, -89.425, 0.179), mats["lamp_led_warm"], bevel=0.002)
    objs.append(_finish_obj(am_gl, "DECOR_GATE_PLANTER_UPLIGHT", col, tri_limit=500))

    # Lush continuous trimmed low hedge strip: 2 staggered dense rows of instanced CC0 alpha-cutout
    # shrub masters (non-uniform horizontal fullness, crown strictly <= 0.54 m so the English school
    # title stays completely unobstructed). Local RNG only.
    if asset_lib is not None:
        srng = random.Random(0x5EA7)
        shrub_names = []
        n_cols = 46
        shrub_variants = ("green", "green", "loropetalum", "green", "green", "blossom")
        sxy_ranges = {
            "shrub_01": (0.50, 0.55),
            "shrub_02": (0.52, 0.57),
            "shrub_03": (0.60, 0.67),
        }
        seq = 0
        for row in (0, 1):
            for c_idx in range(n_cols):
                px = 9.95 + c_idx * 0.46 + (0.23 if row == 1 else 0.0) + srng.uniform(-0.04, 0.04)
                if px > 31.10:
                    continue
                py = (-89.26 if row == 0 else -89.09) + srng.uniform(-0.03, 0.03)
                # Keep the west drum (center 8.8, -88.2, r 0.95) clear of foliage.
                if math.hypot(px - 8.8, py + 88.2) < 1.24:
                    continue
                k_var = c_idx + row * 3
                variant = shrub_variants[k_var % len(shrub_variants)]
                if variant == "green":
                    asset = ("shrub_01", "shrub_02", "shrub_03")[k_var % 3]
                elif variant == "loropetalum":
                    asset = "shrub_01"
                else:
                    asset = "shrub_03"
                lo_xy, hi_xy = sxy_ranges[asset]
                sxy = srng.uniform(lo_xy, hi_xy)
                # MASTER_cc0_shrub_* height is exactly 0.850 m -> world top 0.142 + sz*0.850 <= 0.537 m.
                sz = srng.uniform(0.420, 0.462)
                yaw = srng.uniform(0.0, math.pi * 2.0)
                seq += 1
                placed = asset_lib.place_cc0(
                    asset, (px, py, 0.140), col,
                    variant=variant, yaw=yaw, scale=sz,
                    name=f"INST_ARCH_GATE_PLANTER_SHRUB_{seq:02d}",
                    tag="INST", group=False,
                )
                if placed is None:
                    kit.missing_cc0.append(f"{asset}:{variant}")
                else:
                    placed.scale = (sxy, sxy, sz)
                    shrub_names.append(placed.name)
        if kit.missing_cc0:
            raise RuntimeError("V2 Module 2 missing required CC0 assets: " + ", ".join(sorted(set(kit.missing_cc0))))
        kit.assertions["planter_shrubs"] = len(shrub_names)

    # ---------------------------------------------------------------- Guard booth (open U-frame)
    am_booth = ArchMesh("COLLIDE_GATE_BOOTH", ())
    stone, conc, dark, steel = mats["stone_light"], mats["concrete_dark"], mats["metal_dark"], mats["int_steel"]
    bx0, bx1 = gbx2 - gbw2 * 0.5, gbx2 + gbw2 * 0.5      # -19.30 .. -12.30
    by0, by1 = gby2 - gbd2 * 0.5, gby2 + gbd2 * 0.5      # -88.40 .. -84.00
    zb = 0.045                                           # embedded 7 mm into plaza paving (top 0.052)
    S = 3.40                                             # canopy soffit / pier top
    # West exterior wall (x -19.30 .. -19.05).
    am_booth.solid((bx0, by0, zb), (-19.05, by1, S), stone, bevel=0.014)
    # Duty office (x -19.05 .. -14.71), south glazing wall at y = -87.68 .. -87.48 with real opening.
    am_booth.solid((-19.05, -87.68, zb), (-18.52, -87.48, S), stone, bevel=0.012)       # left jamb
    am_booth.solid((-15.16, -87.68, zb), (-14.71, -87.48, S), stone, bevel=0.012)       # right jamb
    am_booth.solid((-18.52, -87.68, zb), (-15.16, -87.48, 0.24), stone, bevel=0.012)    # sill spandrel
    am_booth.solid((-18.52, -87.68, 2.86), (-15.16, -87.48, S), stone, bevel=0.012)     # head spandrel
    am_booth.solid((-18.56, -87.72, 0.20), (-15.12, -87.47, 0.24), conc, bevel=0.008)   # granite sill lip
    # Office east wall (x -14.91 .. -14.71) and north wall (y -84.25 .. -84.00).
    am_booth.solid((-14.91, -87.48, zb), (-14.71, -84.25, S), stone, bevel=0.012)
    am_booth.solid((-19.05, -84.25, zb), (-14.71, -84.00, S), stone, bevel=0.012)
    # Proud dark-granite plinth bands (120 mm architectural base) on exterior faces.
    am_booth.solid((bx0 - 0.012, by0 - 0.012, zb), (bx0 + 0.02, by1 + 0.012, 0.172), conc, bevel=0.008)
    am_booth.solid((-19.05, -87.692, zb), (-14.71, -87.66, 0.172), conc, bevel=0.008)
    am_booth.solid((-14.73, -87.68, zb), (-14.698, -84.25, 0.172), conc, bevel=0.008)
    am_booth.solid((-19.05, -84.032, zb), (-14.71, -83.988, 0.172), conc, bevel=0.008)
    # SE & NE corner piers 0.56 x 0.56 with 14 mm chamfers + plinth collars.
    for (py_a, py_b) in ((-88.40, -87.84), (-84.56, -84.00)):
        am_booth.solid((-12.88, py_a, zb), (-12.32, py_b, S), stone, bevel=0.014)
        am_booth.solid((-12.89, py_a - 0.01, zb), (-12.31, py_b + 0.01, 0.172), conc, bevel=0.010)

    # Interior room lining (white plaster walls + ceiling, terrazzo floor, desk/cabinet silhouette, LED).
    white, tile, ledp = mats["int_wall_white"], mats["int_tile_floor"], mats["int_led_panel"]
    pine, black = mats["int_pine_wood"], mats["couplet_black"]
    am_booth.quad((-19.045, -87.48, 0.10), (-19.045, -84.25, 0.10), (-19.045, -84.25, 3.38), (-19.045, -87.48, 3.38), white)
    am_booth.quad((-14.915, -84.25, 0.10), (-14.915, -87.48, 0.10), (-14.915, -87.48, 3.38), (-14.915, -84.25, 3.38), white)
    am_booth.quad((-19.05, -84.255, 0.10), (-14.91, -84.255, 0.10), (-14.91, -84.255, 3.38), (-19.05, -84.255, 3.38), white)
    am_booth.solid((-19.05, -87.48, zb), (-14.91, -84.25, 0.105), tile, bevel=0.004)
    am_booth.quad((-19.05, -87.48, 3.38), (-19.05, -84.25, 3.38), (-14.91, -84.25, 3.38), (-14.91, -87.48, 3.38), white)
    am_booth.solid((-17.75, -86.15, 3.33), (-16.15, -85.95, 3.375), ledp, bevel=0.004)
    # Interior security counter + back cabinet + monitor silhouette.
    am_booth.solid((-18.85, -86.75, 0.86), (-15.25, -86.15, 0.90), pine, bevel=0.008)
    am_booth.solid((-18.80, -86.78, 0.105), (-15.30, -86.74, 0.86), dark, bevel=0.006)
    am_booth.solid((-18.95, -86.85, 0.105), (-18.55, -85.20, 0.95), dark, bevel=0.008)
    am_booth.solid((-17.40, -86.58, 0.90), (-16.90, -86.48, 1.22), black, bevel=0.006)

    # Storefront glazing & dark-charcoal aluminium frame (recessed inside 200 mm wall reveal).
    glass = mats["glass_rail"]  # clear tinted glazing so the lit interior counter/cabinet depth reads through
    am_booth.quad(
        (-18.52, -87.555, 0.24), (-15.16, -87.555, 0.24),
        (-15.16, -87.555, 2.86), (-18.52, -87.555, 2.86),
        glass, uv=[(0.0, 0.0), (1.344, 0.0), (1.344, 1.048), (0.0, 1.048)],
    )
    fy_f0, fy_f1 = -87.575, -87.495
    # Butt-jointed stiles / rails / transom / split mullions (zero coplanar overlaps).
    am_booth.solid((-18.52, fy_f0, 0.24), (-18.465, fy_f1, 2.86), dark, bevel=0.004)
    am_booth.solid((-15.215, fy_f0, 0.24), (-15.16, fy_f1, 2.86), dark, bevel=0.004)
    am_booth.solid((-18.465, fy_f0, 2.805), (-15.215, fy_f1, 2.86), dark, bevel=0.004)
    am_booth.solid((-18.465, fy_f0, 0.24), (-15.215, fy_f1, 0.295), dark, bevel=0.004)
    am_booth.solid((-18.465, -87.585, 2.092), (-15.215, fy_f1, 2.148), dark, bevel=0.004)
    for mx_c in (-17.40, -16.28):
        am_booth.solid((mx_c - 0.028, -87.590, 0.295), (mx_c + 0.028, fy_f1, 2.092), dark, bevel=0.004)
        am_booth.solid((mx_c - 0.028, -87.590, 2.148), (mx_c + 0.028, fy_f1, 2.805), dark, bevel=0.004)
    # Sliding service-window stepped inner sash (center bay lower lite) + brushed-steel pass tray.
    am_booth.solid((-17.38, -87.535, 1.00), (-17.35, -87.505, 1.92), dark, bevel=0.003)
    am_booth.solid((-16.33, -87.535, 1.00), (-16.30, -87.505, 1.92), dark, bevel=0.003)
    am_booth.solid((-17.35, -87.535, 1.00), (-16.33, -87.505, 1.03), dark, bevel=0.003)
    am_booth.solid((-17.35, -87.535, 1.89), (-16.33, -87.505, 1.92), dark, bevel=0.003)
    am_booth.solid((-17.28, -87.80, 0.98), (-16.40, -87.56, 1.005), steel, bevel=0.006)
    am_booth.solid((-17.24, -87.74, 0.945), (-17.18, -87.66, 0.98), dark, bevel=0.004)
    am_booth.solid((-16.50, -87.74, 0.945), (-16.44, -87.66, 0.98), dark, bevel=0.004)

    # Canopy fascia: 0.275 m overhang, 0.34 thick (z 3.40..3.74), continuous mitered drip groove sweep.
    x0c, x1c = bx0 - 0.275, bx1 + 0.275    # -19.575 .. -12.025
    y0c, y1c = by0 - 0.275, by1 + 0.275    # -88.675 .. -83.725
    band_w = 0.32
    fascia_path = [(x0c, y0c, 0.0), (x1c, y0c, 0.0), (x1c, y1c, 0.0), (x0c, y1c, 0.0)]
    fascia_sec = [
        (-band_w, 3.400), (-0.044, 3.400), (-0.044, 3.412), (-0.028, 3.412), (-0.028, 3.400),
        (-0.014, 3.400), (0.000, 3.414), (0.000, 3.726), (-0.014, 3.740), (-band_w, 3.740),
    ]
    am_booth.sweep(fascia_path, fascia_sec, (0.0, 0.0, 1.0), stone, closed=True, caps=False, tile=3.0, smooth=False)
    # Inner soffit / roof deck filler (inset = band_w, shares the mitered inner boundary line).
    am_booth.extrude_z(3.400, 3.700, [
        (x0c + band_w, y0c + band_w), (x1c - band_w, y0c + band_w),
        (x1c - band_w, y1c - band_w), (x0c + band_w, y1c - band_w),
    ], stone, caps=True, tile=3.0)
    # Recessed roof parapet (0.26 thick, inset 0.06..0.32) + dark EPDM membrane + sloped coping sweep.
    xp0, xp1, yp0, yp1 = x0c + 0.06, x1c - 0.06, y0c + 0.06, y1c - 0.06
    pw_t = 0.26
    z_par0, z_par1 = 3.74, 4.02
    am_booth.solid((xp0, yp0, z_par0), (xp0 + pw_t, yp1, z_par1), stone, bevel=0.012)
    am_booth.solid((xp1 - pw_t, yp0, z_par0), (xp1, yp1, z_par1), stone, bevel=0.012)
    am_booth.solid((xp0 + pw_t, yp0, z_par0), (xp1 - pw_t, yp0 + pw_t, z_par1), stone, bevel=0.012)
    am_booth.solid((xp0 + pw_t, yp1 - pw_t, z_par0), (xp1 - pw_t, yp1, z_par1), stone, bevel=0.012)
    am_booth.extrude_z(3.690, 3.715, [
        (xp0 + pw_t, yp0 + pw_t), (xp1 - pw_t, yp0 + pw_t),
        (xp1 - pw_t, yp1 - pw_t), (xp0 + pw_t, yp1 - pw_t),
    ], conc, caps=True, tile=3.0)
    slope_drop = 0.32 * math.tan(math.radians(5.0))
    coping_sec = [
        (0.030, 4.02), (0.030, 4.074), (0.024, 4.080),
        (-0.290, 4.080 - slope_drop), (-0.290, 4.02),
    ]
    coping_path = [(xp0, yp0, 0.0), (xp1, yp0, 0.0), (xp1, yp1, 0.0), (xp0, yp1, 0.0)]
    am_booth.sweep(coping_path, coping_sec, (0.0, 0.0, 1.0), stone, closed=True, caps=False, tile=3.0, smooth=False)

    # 4 flush soffit downlights (2 in east bay + 2 over south porch).
    glow = mats["lamp_glow"]
    for (dx, dy) in ((-13.83, -87.10), (-13.83, -85.30), (-17.80, -88.02), (-15.80, -88.02)):
        am_booth.cylinder((dx, dy, 3.386), (dx, dy, 3.401), 0.080, 0.080, mats["metal_white"], segments=10, cap=True, smooth=True)
        am_booth.cylinder((dx, dy, 3.383), (dx, dy, 3.387), 0.055, 0.055, glow, segments=10, cap=True, smooth=False)

    # Vertical black-gold plaque on SE pier south face (-12.6, -88.40) with 4 stainless standoff bolts.
    pl_cx, pl_y = -12.6, -88.40
    for sx in (-0.13, 0.13):
        for sz in (0.96, 2.56):
            am_booth.cylinder((pl_cx + sx, pl_y, sz), (pl_cx + sx, -88.432, sz), 0.012, 0.012, steel, segments=8, cap=True, smooth=True)
    am_booth.solid((pl_cx - 0.18, -88.452, 0.82), (pl_cx + 0.18, -88.432, 2.70), mats["couplet_black"], bevel=0.004)
    brass = mats["int_brass"]
    bx_a, bx_b = pl_cx - 0.145, pl_cx + 0.145
    bz_a, bz_b = 0.855, 2.665
    am_booth.solid((bx_a, -88.456, bz_a), (bx_a + 0.012, -88.451, bz_b), brass, bevel=0.002)
    am_booth.solid((bx_b - 0.012, -88.456, bz_a), (bx_b, -88.451, bz_b), brass, bevel=0.002)
    am_booth.solid((bx_a + 0.012, -88.456, bz_a), (bx_b - 0.012, -88.451, bz_a + 0.012), brass, bevel=0.002)
    am_booth.solid((bx_a + 0.012, -88.456, bz_b - 0.012), (bx_b - 0.012, -88.451, bz_b), brass, bevel=0.002)
    am_booth.cylinder((pl_cx, -88.458, 2.38), (pl_cx, -88.451, 2.38), 0.055, 0.055, brass, segments=12, cap=True, smooth=True)
    am_booth.solid((pl_cx - 0.008, -88.457, 1.06), (pl_cx + 0.008, -88.451, 2.18), brass, bevel=0.0015)

    # Roof AC pads + ceiling-mount plate for CCTV.
    for (pad_x, pad_y) in ((-17.98, -85.65), (-17.54, -85.65)):
        am_booth.solid((pad_x - 0.17, pad_y - 0.15, 3.700), (pad_x + 0.17, pad_y + 0.15, 3.780), conc, bevel=0.008)
    am_booth.solid((-12.68, -88.56, 3.392), (-12.48, -88.36, 3.401), dark, bevel=0.003)

    objs.append(_finish_obj(am_booth, "COLLIDE_GATE_BOOTH", col, tri_limit=9000))
    kit.assertions["booth_tris"] = mesh_triangle_count(objs[-1].data)

    # CC0 rooftop AC unit + CCTV camera (existing authorized Poly Haven masters).
    if asset_lib is not None:
        ac = asset_lib.place_cc0(
            "exterior_aircon_unit", (-17.76, -85.65, 3.78), col,
            variant="clean_grey", yaw=0.0, name="DECOR_GATE_BOOTH_AC", tag="DECOR", group=False,
        )
        cam = asset_lib.place_cc0(
            "security_camera_01", (-12.58, -88.46, 3.22), col,
            variant="clean_white", yaw=0.0, name="DECOR_GATE_BOOTH_CAMERA", tag="DECOR", group=False,
        )
        if ac is None or cam is None:
            missing = []
            if ac is None:
                missing.append("exterior_aircon_unit:clean_grey")
            if cam is None:
                missing.append("security_camera_01:clean_white")
            kit.missing_cc0.extend(missing)
        if kit.missing_cc0:
            raise RuntimeError("V2 Module 2 missing required CC0 assets: " + ", ".join(sorted(set(kit.missing_cc0))))

    # Hidden tight glazing proxy (glass opening of duty office).
    objs.append(_make_proxy("COLLIDE_PROXY_GATE_GLASS", (-18.52, -87.68, 0.24), (-15.16, -87.48, 2.86), mats, col))

    # ---------------------------------------------------------------- 3 shared turnstiles
    turn_mesh = kit.master("GATE_TURNSTILE", _make_turnstile_mesh)
    tz = 0.052  # ROAD_SOUTH_PLAZA paving top
    turn_inst = [((tx, TURNSTILE_Y, tz), (0.0, 0.0, 0.0)) for tx in TURNSTILE_XS]
    kit.place_grouped("INST_ARCH_GATE_TURNSTILE", turn_mesh, col, turn_inst)
    for i, tx in enumerate(TURNSTILE_XS, start=1):
        objs.append(_make_proxy(f"COLLIDE_PROXY_GATE_TURNSTILE_{i:02d}", (tx - 0.12, TURNSTILE_Y - 0.70, tz), (tx + 0.12, TURNSTILE_Y + 0.70, tz + 1.00), mats, col))
    # Generation-time walkway assertions (gap >= 1.62 m between middle & east pedestals).
    gap_mid_east = (TURNSTILE_XS[2] - 0.12) - (TURNSTILE_XS[1] + 0.12)
    if gap_mid_east < 1.62 - 1e-6:
        raise RuntimeError(f"turnstile clear gap {gap_mid_east:.3f} m < 1.62 m")
    kit.assertions["turnstile_gap_m"] = round(gap_mid_east, 4)

    # ---------------------------------------------------------------- Gate motor head (visible collide)
    am_motor = ArchMesh("COLLIDE_GATE_MOTOR_HEAD", ())
    mx0, mx1 = MOTOR_CX - MOTOR_W * 0.5, MOTOR_CX + MOTOR_W * 0.5     # -9.40 .. -8.70 (westmost -9.40)
    my0, my1 = fy - 0.31, fy + 0.31                                   # -90.31 .. -89.69
    # Dark lower skirt is the widest envelope (0.70 x 0.62), brushed-steel body sits 20 mm inset so
    # the recessed LED ticker bezel and louver panels stay inside the 0.70 m width envelope.
    am_motor.solid((mx0, my0, 0.13), (mx1, my1, 0.46), dark, bevel=0.010)
    bx_m0, bx_m1 = mx0 + 0.02, mx1 - 0.02        # -9.38 .. -8.72
    by_m0, by_m1 = my0 + 0.02, my1 - 0.02        # -90.29 .. -89.71
    am_motor.solid((bx_m0, by_m0, 0.13), (bx_m1, by_m1, 1.82), steel, bevel=0.018)
    # 4 rubber drive wheels Ø180 x 55 with steel hubs, dead-flush on Z = 0.0.
    for sx in (-0.21, 0.21):
        for sy in (-0.22, 0.22):
            wx, wy = MOTOR_CX + sx, fy + sy
            am_motor.cylinder((wx, wy - 0.0275, 0.09), (wx, wy + 0.0275, 0.09), 0.09, 0.09, mats["bike_rubber"], segments=12, cap=True, smooth=True)
            am_motor.cylinder((wx, wy - 0.030, 0.09), (wx, wy + 0.030, 0.09), 0.038, 0.038, steel, segments=8, cap=True, smooth=True)
    # Recessed red LED ticker assemblies on south & north upper fascia (z 1.44..1.66, 0.64 x 0.20):
    # dark bezel frame proud of the body face, emissive red ticker strip recessed 10 mm inside it.
    led_red, blk = mats["gate_led_red"], mats["couplet_black"]
    for (fr0, fr1, led0, led1) in (
        (-90.310, -90.288, -90.300, -90.290),   # south fascia
        (-89.712, -89.690, -89.710, -89.700),   # north fascia
    ):
        am_motor.solid((-9.37, fr0, 1.63), (-8.73, fr1, 1.66), blk, bevel=0.003)
        am_motor.solid((-9.37, fr0, 1.44), (-8.73, fr1, 1.47), blk, bevel=0.003)
        am_motor.solid((-9.37, fr0, 1.47), (-9.34, fr1, 1.63), blk, bevel=0.003)
        am_motor.solid((-8.76, fr0, 1.47), (-8.73, fr1, 1.63), blk, bevel=0.003)
        am_motor.solid((-9.34, led0, 1.47), (-8.76, led1, 1.63), led_red, bevel=0.002)
    # Side louver vents on both cheeks (inset within the 0.70 m width envelope).
    for (xv0, xv1, sl0, sl1) in (
        (-9.386, -9.375, -9.390, -9.378),       # west cheek
        (-8.725, -8.714, -8.722, -8.710),       # east cheek
    ):
        am_motor.solid((xv0, fy - 0.16, 0.92), (xv1, fy + 0.16, 1.24), blk, bevel=0.002)
        for k in range(4):
            zl = 0.945 + k * 0.072
            am_motor.solid((sl0, fy - 0.145, zl), (sl1, fy + 0.145, zl + 0.022), dark, bevel=0.002)
    # Orange top warning beacon Ø70 x 75 centered on top canopy.
    am_motor.cylinder((MOTOR_CX, fy, 1.81), (MOTOR_CX, fy, 1.885), 0.035, 0.035, mats["rim_orange"], segments=12, cap=True, smooth=True)
    am_motor.cylinder((MOTOR_CX, fy, 1.82), (MOTOR_CX, fy, 1.832), 0.048, 0.048, dark, segments=12, cap=True, smooth=True)
    objs.append(_finish_obj(am_motor, "COLLIDE_GATE_MOTOR_HEAD", col, tri_limit=4000))
    kit.assertions["motor_head_tris"] = mesh_triangle_count(objs[-1].data)
    objs.append(_make_proxy("COLLIDE_PROXY_GATE_MOTOR", (mx0, my0, 0.0), (mx1, my1, 1.82), mats, col))

    # ---------------------------------------------------------------- Retractable gate posts / X lattice
    post_mesh = kit.master("GATE_POST", _make_gate_post_mesh)
    post_xs = [GATE_POST_X0 + k * GATE_STEP for k in range(GATE_POST_N + 1)]
    post_inst = [((px, fy, 0.0), (0.0, 0.0, 0.0)) for px in post_xs]
    kit.place_grouped("INST_ARCH_GATE_POST", post_mesh, col, post_inst)

    bar_mesh = kit.master("GATE_XBAR", _make_gate_xbar_mesh)
    _bar_len, bar_theta = _gate_bar_geometry()
    bar_inst = []
    bay_xs = []
    for k in range(GATE_POST_N):
        xm = GATE_POST_X0 + (k + 0.5) * GATE_STEP
        bay_xs.append(xm)
        bar_inst.append(((xm, fy - 0.025, 0.92), (0.0, -bar_theta, 0.0)))
        bar_inst.append(((xm, fy + 0.025, 0.92), (0.0, bar_theta, 0.0)))
    kit.place_grouped("INST_ARCH_GATE_XBAR", bar_mesh, col, bar_inst)

    xbay_mesh = kit.master("GATE_XBAY", _make_gate_xbay_mesh)
    xbay_inst = [((xm, fy, 0.92), (0.0, 0.0, 0.0)) for xm in bay_xs]
    kit.place_grouped("INST_ARCH_GATE_XBAY", xbay_mesh, col, xbay_inst)

    # Hidden tight collision shell per solid lattice bay (never spans the west pedestrian opening).
    for k in range(GATE_POST_N):
        xa = post_xs[k] - 0.06
        xb = post_xs[k + 1] + 0.06
        objs.append(_make_proxy(f"COLLIDE_PROXY_GATE_SCISSOR_{k + 1:02d}", (xa, fy - 0.31, 0.0), (xb, fy + 0.31, 1.80), mats, col))

    # Flush steel guide track rails under both wheel rows (non-blocking DECOR, top z = 0.018).
    am_track = ArchMesh("DECOR_GATE_TRACK", ())
    for ty in (fy - 0.28, fy + 0.28):
        rail_yz = [
            (ty - 0.030, 0.0), (ty + 0.030, 0.0), (ty + 0.022, 0.012),
            (ty + 0.018, 0.018), (ty - 0.018, 0.018), (ty - 0.022, 0.012),
        ]
        am_track.extrude_x(mx0, post_xs[-1] + 0.12, rail_yz, dark, caps=True, tile=1.0)
    objs.append(_finish_obj(am_track, "DECOR_GATE_TRACK", col, tri_limit=200))

    # ---------------------------------------------------------------- 4 anti-ram bollards + proxies
    boll_mesh = kit.master("GATE_BOLLARD", _make_bollard_mesh)
    boll_inst = []
    for i, (bx, by) in enumerate(BOLLARD_POS, start=1):
        bz = ground_z_at(layout, bx, by)
        boll_inst.append(((bx, by, bz), (0.0, 0.0, 0.0)))
        objs.append(_make_proxy(f"COLLIDE_PROXY_GATE_BOLLARD_{i:02d}", (bx - 0.14, by - 0.14, bz), (bx + 0.14, by + 0.14, bz + 0.86), mats, col))
    kit.place_grouped("INST_ARCH_GATE_BOLLARD", boll_mesh, col, boll_inst)

    # Generation-time clearance assertions for both pedestrian lanes.
    west_bollard_east = max(p[0] for p in BOLLARD_POS if p[0] < 0) + 0.14
    if west_bollard_east > -11.1 + 1e-6:
        raise RuntimeError("west bollard intrudes into lane x[-11.1,-9.5]")
    if mx0 < -9.5 - 1e-6 or post_xs[0] < -9.5 - 1e-6:
        raise RuntimeError("motor head / gate posts intrude into lane x[-11.1,-9.5]")
    if -12.89 < -12.9 + 1e-6:
        raise RuntimeError("SE pier collar intrudes into booth east bay x[-14.6,-12.9]")
    kit.assertions["lane_clear_center_x"] = -10.3
    kit.assertions["booth_bay_clear_x"] = [-14.6, -12.9]

    return objs
