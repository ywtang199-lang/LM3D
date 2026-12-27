"""V2 Stage 2 Module 3 — Back Gate, East Red-Brick Pergola Corridor & Art Exhibition Spine.

Authoritative scope:
    * North Back Gate Complex (``build_back_gate``):
      - Open-sky north back gate (no legacy overhead navy gantry beam or 1.15 m piers).
      - West termination brick pier ``COLLIDE_BGATE_WEST_PIER`` at (-3.78, 92.0).
      - East-side red-brick guard booth at (12.25, 90.62) with concrete plinth, hollow 4-wall
        brick shell, stepped soldier-course parapet + coping drip groove, cantilevered north
        overhang canopy, north security door + transom + sidelite, west-side vertical stainless
        crest plaque on 4 standoffs, west recessed window + street-number sign + hooded notice
        box, corner CC0 CCTV + PVC conduit pipe + LED floodlight.
      - 5 instanced stainless facial-recognition turnstiles (4 clear 0.90 m lanes) + tight
        individual hidden proxies + flush slotted storm drain grate on ``GROUND_BGATE_APRON``.
      - West-half retractable silver X-lattice electric gate (10 instanced bays), east-end
        drive motor head with crimson LED ticker strips, twin steel floor rails, and navy
        vehicle boom barrier with seamless +38 deg raised red/white boom arm.
      - Sculpted warm-ochre boulder ``COLLIDE_BACK_BOULDER`` seated in rounded granite-curbed
        lawn island, per-glyph BVHTree-projected ``DECOR_BACK_BOULDER_TEXT``, 4 granite sphere
        bollards, striped inner walk ``GROUND_BACK_WALK``, and slender dark-steel rain canopy
        (``COLLIDE_BACK_GATE_CANOPY`` + ``DECOR_BACK_GATE_CANOPY``).
    * East Red-Brick Pergola Corridor (``build_east_spine``):
      - 5 segments along twin axes X = 72.65 & 76.55 (3.28 m plinth-to-plinth clear width).
      - 40 chamfered red-brick pillars with granite plinth collars & QR patrol badges inside
        ``COLLIDE_PERGOLA_PILLARS`` (baked world mesh, zero GPU-instancing on colliders).
      - Longitudinal brick entablature beams + stepped pale-stone coping with drip grooves in
        ``DECOR_PERGOLA_ROOF``, plus twin longitudinal tie purlins.
      - ~120 instanced chamfered pergola rafters (``INST_ARCH_PERGOLA_RAFTER``) and 20 station
        tie beams with recessed warm LED downlights (``INST_ARCH_PERGOLA_TIE``).
    * Outdoor Art Exhibition & E_HALL West Layered Edge (``build_exhibition``):
      - 4 tapered natural-pine A-frame easels at X = 77.95, Y = [11.4, 14.2, 16.4, 22.3]
        facing -X, with dual stacked mitered pine frames, matting borders, caption tags,
        wooden clamp blocks, and individual tight hidden proxies.
      - E_HALL west layered edge (Y = -5.0..43.0): granite curb, lawn strip, trimmed CC0
        boxwood hedge, brick plinth curb, and slate-grey tubular steel picket guardrail with
        mandatory 3.0 m open door breaks at auditorium (17.50..20.50) & art_studio (24.50..27.50).

Zero new image textures: reuses existing PBR materials in ``mats`` plus tiny solid-only PBR
additions.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Callable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from .arch_profiles import ArchMesh
from .common import MeshBuilder, create_empty, mesh_triangle_count, place_instance
from .gate_pond_modules import ensure_module2_materials


# ---------------------------------------------------------------------------
# Locked coordinates & segment stations (Reconciled Engineering Spec)
# ---------------------------------------------------------------------------

BACK_GATE_Y = 92.0
BGATE_WEST_PIER_X = -3.78
BGATE_BOOTH_CX, BGATE_BOOTH_CY = 12.25, 90.62
BGATE_BOOTH_X0, BGATE_BOOTH_X1 = 10.15, 14.35
BGATE_BOOTH_Y0, BGATE_BOOTH_Y1 = 89.07, 92.17
BGATE_APRON_Z = 0.044

TURNSTILE_Y = 91.90
TURNSTILE_XS = (4.65, 5.73, 6.81, 7.89, 8.97)  # 1.08 m pitch, 0.18 m body -> 4 x 0.90 m clear lanes

XGATE_MOTOR_X = 3.92
XGATE_Y = 91.90
XGATE_X0, XGATE_X1 = -3.28, 3.52
XGATE_BAY_COUNT = 10
XGATE_BAY_PITCH = (XGATE_X1 - XGATE_X0) / XGATE_BAY_COUNT  # 0.68 m

BOOM_CAB_X, BOOM_CAB_Y = -3.15, 90.35
BOOM_ARM_ELEV_DEG = 72.0

BOULDER_CX, BOULDER_CY = -6.2, 79.4
BOULDER_TEXT_BODY = "麓山梅溪湖实验中学"

BOLLARD_POS = (
    (4.85, 81.2),
    (9.35, 81.2),
    (4.85, 76.2),
    (9.35, 76.2),
)

CANOPY_Y = 74.5
CANOPY_XS = (-11.5, -5.5, 0.5, 6.5, 12.5)
CANOPY_COL_YS = (73.15, 75.85)

# East Red-Brick Pergola Corridor (5 segments; S4 first pillar moved 28.00 -> 28.30 per
# Round 2 W1-B §1.4 so it clears the 8# art_studio branch opening 24.50..27.50 by >= 0.36 m)
SPINE_X_CENTER = 74.6
SPINE_X_WEST = 72.65
SPINE_X_EAST = 76.55
SPINE_SEGMENTS = (
    # (seg_id, pillar_ys, roof_y0, roof_y1)
    ("S1", (-51.8, -48.2, -43.1, -38.4), -52.3, -37.9),
    ("S2", (-23.6, -20.8, -16.2, -13.4), -24.1, -12.9),
    ("S3", (1.4, 4.1, 8.9, 11.6), 0.9, 12.1),
    ("S4", (28.30, 29.3, 33.9, 36.6), 27.5, 37.1),
    ("S5", (51.4, 55.0, 60.0, 62.1), 50.9, 62.6),
)

# ---------------------------------------------------------------------------
# Round 2 W1-B §1.4 — continuous walkable 2F east bridge
# ---------------------------------------------------------------------------
BRIDGE_X0, BRIDGE_X1 = 72.50, 76.70
BRIDGE_Y0, BRIDGE_Y1 = -54.00, 64.50
BRIDGE_CENTER_X = 74.60
BRIDGE_FLAT_H = 4.270
BRIDGE_SOUTH_H = 5.300     # 1# B6_SOUTH_MAIN 2F (Y = -54.00)
BRIDGE_NORTH_H = 3.550     # 6# B1_NORTH_LONG 2F (Y = 64.50)
BRIDGE_SLOPE_SPLIT_S = -41.00
BRIDGE_SLOPE_SPLIT_N = 54.50
BRIDGE_SLAB_T = 0.20
BRIDGE_BEAM_DROP = 0.65
BRIDGE_GRID_DROP = 0.70
BRIDGE_RAIL_H = 1.15
BRIDGE_DOOR_W = 2.40
BRIDGE_DOOR_H = 2.70
BRIDGE_WEST_X0 = 70.00
BRIDGE_EAST_X1 = 80.00
BRIDGE_EAST_LOW_H = 4.150  # 8# E_HALL 2F (X = 80.00)
# 2#–5# teaching wing branches: Y = S + 1.00 .. S + 3.50 (S = -37.75/-12.75/12.25/37.25)
BRIDGE_WEST_BRANCH_SPANS = (
    (-36.75, -34.25),
    (-11.75, -9.25),
    (13.25, 15.75),
    (38.25, 40.75),
)
# 8# E_HALL branches: auditorium (17.50..20.50) & art_studio (24.50..27.50)
BRIDGE_EAST_BRANCH_SPANS = (
    (17.50, 20.50),
    (24.50, 27.50),
)
BRIDGE_GROUND_EPS = 0.004
SEAM_X0, SEAM_X1 = 72.50, 79.20
SEAM_Y0, SEAM_Y1 = -54.00, 64.50
SEAM_Z = 0.020


def bridge_deck_h(y: float) -> float:
    """Local bridge deck top elevation H(Y): 5.300@-54 -> 4.270 flat -> 3.550@64.50."""
    if y <= BRIDGE_SLOPE_SPLIT_S:
        t = (y - BRIDGE_Y0) / (BRIDGE_SLOPE_SPLIT_S - BRIDGE_Y0)
        return BRIDGE_SOUTH_H + t * (BRIDGE_FLAT_H - BRIDGE_SOUTH_H)
    if y <= BRIDGE_SLOPE_SPLIT_N:
        return BRIDGE_FLAT_H
    t = (y - BRIDGE_SLOPE_SPLIT_N) / (BRIDGE_Y1 - BRIDGE_SLOPE_SPLIT_N)
    return BRIDGE_FLAT_H + t * (BRIDGE_NORTH_H - BRIDGE_FLAT_H)


def bridge_east_branch_h(x: float) -> float:
    """E_HALL branch deck slope 4.270 @ X=76.70 -> 4.150 @ X=80.00."""
    t = (x - BRIDGE_X1) / (BRIDGE_EAST_X1 - BRIDGE_X1)
    return BRIDGE_FLAT_H + t * (BRIDGE_EAST_LOW_H - BRIDGE_FLAT_H)

# Art Exhibition Easels (X = 77.82, facing -X — clears E_HALL curb 78.55 cleanly)
EASEL_X = 77.82
EASEL_YS = (11.4, 14.2, 16.4, 22.3)

# E_HALL West Layered Edge runs (mandatory 3.0 m open door breaks at 17.50..20.50 & 24.50..27.50)
EHALL_EDGE_RUNS = (
    (-5.0, 17.50),
    (20.50, 24.50),
    (27.50, 43.0),
)


# ---------------------------------------------------------------------------
# Solid-only materials (zero new image textures)
# ---------------------------------------------------------------------------

def ensure_module3_materials(mats: dict) -> dict:
    from .materials import make_solid_mat

    ensure_module2_materials(mats)
    if "bgate_ink" not in mats:
        mats["bgate_ink"] = make_solid_mat(
            "mat_bgate_ink", (0.09, 0.07, 0.06), roughness=0.58, metallic=0.0
        )
    if "corridor_rail_steel" not in mats:
        mats["corridor_rail_steel"] = make_solid_mat(
            "mat_corridor_rail_steel", (0.48, 0.54, 0.60), roughness=0.38, metallic=0.68
        )
    if "bgate_flap_glass" not in mats:
        mats["bgate_flap_glass"] = make_solid_mat(
            "mat_bgate_flap_glass", (0.58, 0.72, 0.80), roughness=0.10, metallic=0.12, alpha=0.42
        )
    if "bgate_flap_chevron" not in mats:
        mats["bgate_flap_chevron"] = make_solid_mat(
            "mat_bgate_flap_chevron", (0.86, 0.88, 0.90), roughness=0.35, metallic=0.20
        )
    if "bgate_turn_led" not in mats:
        mats["bgate_turn_led"] = make_solid_mat(
            "mat_bgate_turn_led", (0.20, 0.85, 0.72), roughness=0.22,
            emission=(0.30, 0.92, 0.80), emission_strength=1.1,
        )
    # V3 Phase E1: restrained low-saturation dark-red LED for the retractable gate
    # motor head (the old fat fluorescent-red fascia block is gone).
    if "bgate_led_dim" not in mats:
        mats["bgate_led_dim"] = make_solid_mat(
            "mat_bgate_led_dim", (0.30, 0.055, 0.045), roughness=0.28,
            emission=(0.36, 0.07, 0.06), emission_strength=0.85,
        )
    return mats


# ---------------------------------------------------------------------------
# Shared geometry helpers & Kit
# ---------------------------------------------------------------------------

def _finish_obj(am: ArchMesh, name: str, col: bpy.types.Collection, tri_limit: int) -> bpy.types.Object:
    mesh = am.finish(tri_limit=tri_limit)
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_proxy(
    name: str,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    mats: dict,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    am = ArchMesh(name, ())
    am.proxy_box(lo, hi, mats["concrete_dark"], tile=2.0)
    return _finish_obj(am, name, col, tri_limit=16)


def _rect_poly_bevel(x0: float, x1: float, y0: float, y1: float, ch: float) -> list[tuple[float, float]]:
    c = min(ch, (x1 - x0) * 0.25, (y1 - y0) * 0.25)
    return [
        (x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c),
    ]


def _rounded_rect_path(x0: float, x1: float, y0: float, y1: float, r: float, seg_corner: int = 5) -> list[tuple[float, float, float]]:
    r = min(r, (x1 - x0) * 0.4, (y1 - y0) * 0.4)
    corners = [
        (x1 - r, y0 + r, -math.pi * 0.5, 0.0),
        (x1 - r, y1 - r, 0.0, math.pi * 0.5),
        (x0 + r, y1 - r, math.pi * 0.5, math.pi),
        (x0 + r, y0 + r, math.pi, math.pi * 1.5),
    ]
    pts: list[tuple[float, float, float]] = []
    for cx, cy, a0, a1 in corners:
        for i in range(seg_corner + 1):
            t = i / seg_corner
            ang = a0 + (a1 - a0) * t
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), 0.0))
    return pts


def _add_oct_pillar(
    am: ArchMesh,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    half_w: float,
    ch: float,
    mat,
    tile: float = 2.2,
) -> None:
    poly = _rect_poly_bevel(cx - half_w, cx + half_w, cy - half_w, cy + half_w, ch)
    am.extrude_z(z0, z1, poly, mat, caps=True, tile=tile)


def _add_tapered_prism(
    am: ArchMesh,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    hw0: float,
    hw1: float,
    ch: float,
    mat,
    tile: float = 2.2,
) -> None:
    """Water-wash beveled granite collar tapering from hw0 (z0) to hw1 (z1)."""
    p0 = _rect_poly_bevel(cx - hw0, cx + hw0, cy - hw0, cy + hw0, ch)
    p1 = _rect_poly_bevel(cx - hw1, cx + hw1, cy - hw1, cy + hw1, max(0.004, ch * (hw1 / hw0)))
    v0 = [am.bm.verts.new(Vector((px, py, z0))) for px, py in p0]
    v1 = [am.bm.verts.new(Vector((px, py, z1))) for px, py in p1]
    idx = am._mi(mat)
    n = len(p0)
    faces = []
    for k in range(n):
        k2 = (k + 1) % n
        faces.append(am._make_face([v0[k], v0[k2], v1[k2], v1[k]], idx, smooth=False))
    faces.append(am._make_face(list(reversed(v0)), idx, smooth=False))
    faces.append(am._make_face(v1, idx, smooth=False))
    am.bm.normal_update()
    am._box_uv_faces(faces, tile)


def _add_sphere(am: ArchMesh, center: tuple[float, float, float], radius: float, mat, seg_u: int = 16, seg_v: int = 10) -> None:
    res = bmesh.ops.create_uvsphere(
        am.bm,
        u_segments=int(seg_u),
        v_segments=int(seg_v),
        radius=float(radius),
        matrix=Matrix.Translation(Vector(center)),
    )
    vs = set(res["verts"])
    faces = list({f for v in vs for f in v.link_faces})
    idx = am._mi(mat)
    for f in faces:
        f.material_index = idx
        f.smooth = True
    am.bm.normal_update()
    am._box_uv_faces(faces, 2.0)


def _add_rotated_box(
    am: ArchMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    rot_euler: tuple[float, float, float],
    mat,
    bevel: float = 0.004,
    tile: float = 1.0,
) -> None:
    from mathutils import Euler

    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    before = set(am.bm.faces)
    res = bmesh.ops.create_cube(am.bm, size=1.0, matrix=m)
    bverts = set(res["verts"])
    bfaces = {f for v in bverts for f in v.link_faces}
    bedges = list({e for f in bfaces for e in f.edges})
    off = min(float(bevel), 0.25 * min(sx, sy, sz))
    bev_faces = set()
    if off > 1e-6:
        bev = bmesh.ops.bevel(
            am.bm, geom=bedges, offset=off, offset_type="OFFSET",
            segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
            material=-1, loop_slide=True,
        )
        bev_faces = {f for f in bev.get("faces", []) if f.is_valid}
    idx = am._mi(mat)
    all_f = {f for f in (set(am.bm.faces) - before) if f.is_valid}
    for f in all_f:
        f.material_index = idx
        f.smooth = f in bev_faces
    am.bm.normal_update()
    am._box_uv_faces(all_f, tile)


class BackGateCorridorKit:
    """Caches Module-3 master meshes and places EXT_mesh_gpu_instancing groups."""

    def __init__(self, mats: dict):
        self.mats = ensure_module3_materials(mats)
        self._masters: dict[str, bpy.types.Mesh] = {}
        self.master_stats: dict[str, int] = {}
        self.instance_counts: dict[str, int] = defaultdict(int)
        self.assertions: dict[str, object] = {}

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
        scales: Sequence[float | tuple[float, float, float]] | None = None,
    ) -> bpy.types.Object:
        parent = create_empty(node_name, col, location=(0.0, 0.0, 0.0), size=0.25, empty_display="PLAIN_AXES")
        for idx, (loc, rot) in enumerate(instances):
            sc = scales[idx] if scales is not None else 1.0
            place_instance(
                f"{node_name}_{idx:02d}",
                mesh,
                location=(float(loc[0]), float(loc[1]), float(loc[2])),
                rotation_euler=(float(rot[0]), float(rot[1]), float(rot[2])),
                scale=sc,
                collection=col,
                parent=parent,
            )
        self.instance_counts[node_name] += len(instances)
        return parent

    def summary_lines(self) -> list[str]:
        lines = ["[backgate_corridor_kit] masters:"]
        for k in sorted(self.master_stats.keys()):
            lines.append(f"  {k}: tris={self.master_stats[k]}")
        lines.append("[backgate_corridor_kit] groups:")
        for k in sorted(self.instance_counts.keys()):
            lines.append(f"  {k}: instances={self.instance_counts[k]}")
        for k in sorted(self.assertions.keys()):
            lines.append(f"  assert {k} = {self.assertions[k]}")
        return lines


# ---------------------------------------------------------------------------
# Master mesh builders (shared via EXT_mesh_gpu_instancing)
# ---------------------------------------------------------------------------

def _make_bgate_turnstile_mesh(mats: dict) -> bpy.types.Mesh:
    steel, dark, conc = mats["int_steel"], mats["metal_dark"], mats["concrete_dark"]
    led = mats["bgate_turn_led"]
    am = ArchMesh("ARCH_BGATE_TURNSTILE", ())
    # Local Z = 0 seated on granite apron (0.044 m)
    # Recessed dark base kick
    am.solid((-0.075, -0.66, 0.0), (0.075, 0.66, 0.045), conc, bevel=0.005)
    # Beveled brushed stainless pedestal body (0.18 x 1.38 x 0.98)
    am.solid((-0.09, -0.69, 0.045), (0.09, 0.69, 0.94), steel, bevel=0.014)
    # Chamfered dark tempered-glass top deck
    am.solid((-0.092, -0.66, 0.94), (0.092, 0.66, 0.98), dark, bevel=0.006)
    # Directional LED bar on north (+Y) deck nose
    am.quad((-0.045, 0.56, 0.981), (0.045, 0.56, 0.981), (0.045, 0.62, 0.981), (-0.045, 0.62, 0.981), led)
    # Subtle recessed flap slot trim on both pedestal cheeks
    for sgn in (-1.0, 1.0):
        x0, x1 = sorted((sgn * 0.088, sgn * 0.095))
        am.solid((x0, -0.055, 0.24), (x1, 0.055, 0.86), dark, bevel=0.002)
    # Angled cylindrical stalk + tilted facial-recognition scanner head facing +Y (north)
    am.cylinder((0.0, 0.42, 0.97), (0.0, 0.36, 1.21), 0.018, 0.018, steel, segments=8, cap=True, smooth=True)
    _add_rotated_box(am, (0.0, 0.365, 1.29), (0.145, 0.032, 0.22), (math.radians(-12.0), 0.0, 0.0), dark, bevel=0.005)
    # Dark smoked scanner screen + subtle thin camera lens bezel & tiny white/cyan ring dot
    _add_rotated_box(am, (0.0, 0.382, 1.29), (0.118, 0.006, 0.184), (math.radians(-12.0), 0.0, 0.0), mats["glass_blue"], bevel=0.001)
    am.cylinder((0.0, 0.388, 1.335), (0.0, 0.394, 1.335), 0.018, 0.018, steel, segments=12, cap=True, smooth=True)
    am.cylinder((0.0, 0.392, 1.335), (0.0, 0.397, 1.335), 0.010, 0.010, dark, segments=10, cap=True, smooth=False)
    am.cylinder((0.0, 0.386, 1.228), (0.0, 0.392, 1.228), 0.012, 0.012, led, segments=10, cap=True, smooth=False)
    return am.finish(tri_limit=720)


def _make_bgate_flap_mesh(mats: dict) -> bpy.types.Mesh:
    """Single lane-projecting translucent acrylic swing flap (hinge X=0, extends +X=0.33 m).

    Non-blocking visual detail (INST_* only, zero COLLIDE_*). Includes frosted chevron stripes
    matching the real north gate turnstiles.
    """
    glass = mats["bgate_flap_glass"]
    stripe = mats["bgate_flap_chevron"]
    dark = mats["metal_dark"]
    am = ArchMesh("ARCH_BGATE_FLAP", ())
    # Brushed hinge clamp collar at X = 0..0.032 m
    am.solid((0.0, -0.024, 0.27), (0.032, 0.024, 0.85), dark, bevel=0.003)
    # Main tinted translucent acrylic panel projecting +X (0.028..0.335 m, Z=0.28..0.84 m)
    am.solid((0.028, -0.008, 0.28), (0.335, 0.008, 0.84), glass, bevel=0.004)
    # Subtle perimeter frosted border trim
    am.solid((0.032, -0.010, 0.815), (0.331, 0.010, 0.838), stripe, bevel=0.002)
    am.solid((0.032, -0.010, 0.282), (0.331, 0.010, 0.305), stripe, bevel=0.002)
    am.solid((0.312, -0.010, 0.305), (0.331, 0.010, 0.815), stripe, bevel=0.002)
    # Two horizontal frosted chevron accent bands + angled chevron bars on both faces
    for cz in (0.48, 0.64):
        am.solid((0.055, -0.010, cz - 0.012), (0.295, 0.010, cz + 0.012), stripe, bevel=0.001)
    for cx_v in (0.14, 0.23):
        _add_rotated_box(am, (cx_v, 0.0, 0.595), (0.075, 0.022, 0.016), (0.0, math.radians(-38.0), 0.0), stripe, bevel=0.001)
        _add_rotated_box(am, (cx_v, 0.0, 0.545), (0.075, 0.022, 0.016), (0.0, math.radians(38.0), 0.0), stripe, bevel=0.001)
    return am.finish(tri_limit=520)


def _make_corridor_picket_mesh(mats: dict) -> bpy.types.Mesh:
    """Single slender Ø 22 mm vertical steel picket (Z = 0.40..1.28 m) for E_HALL guardrail."""
    rail_m = mats["corridor_rail_steel"]
    am = ArchMesh("ARCH_PERGOLA_PICKET", ())
    am.cylinder((0.0, 0.0, 0.40), (0.0, 0.0, 1.28), 0.011, 0.011, rail_m, segments=6, cap=False, smooth=True)
    return am.finish(tri_limit=24)


def _make_bgate_bay_mesh(mats: dict) -> bpy.types.Mesh:
    """One 0.68 m wide retractable silver X-lattice gate bay (local X = -0.34..+0.34, Z = 0 on rail)."""
    silver, dark, rubber = mats["int_steel"], mats["metal_dark"], mats["bike_rubber"]
    am = ArchMesh("ARCH_BGATE_BAY", ())
    half_p = XGATE_BAY_PITCH * 0.5
    ux = -half_p
    # Curved-arch twin beveled silver uprights at local x = ux
    for sy in (-0.23, 0.23):
        am.solid((ux - 0.022, sy - 0.024, 0.14), (ux + 0.022, sy + 0.024, 1.44), silver, bevel=0.005)
        # Cast wheel fork + rubber guide wheel seated dead-flush on floor rail (local z = 0)
        am.solid((ux - 0.030, sy - 0.032, 0.055), (ux + 0.030, sy + 0.032, 0.15), silver, bevel=0.004)
        am.cylinder((ux, sy - 0.018, 0.060), (ux, sy + 0.018, 0.060), 0.060, 0.060, rubber, segments=10, cap=True, smooth=True)
    # Arch top collar linking front & rear uprights (Z = 1.44..1.62)
    arch_pts = [
        (ux, -0.23, 1.44), (ux, -0.18, 1.54), (ux, -0.08, 1.60),
        (ux, 0.08, 1.60), (ux, 0.18, 1.54), (ux, 0.23, 1.44),
    ]
    arch_sec = [(-0.022, -0.020), (0.022, -0.020), (0.022, 0.020), (-0.022, 0.020)]
    am.sweep(arch_pts, arch_sec, (1.0, 0.0, 0.0), silver, caps=True, tile=1.0, smooth=False)
    # Lower tie collar
    am.solid((ux - 0.018, -0.22, 0.22), (ux + 0.018, 0.22, 0.26), silver, bevel=0.003)
    # Double-row chamfered diagonal scissor bars (26 x 18 mm) across [-half_p .. +half_p]
    diag_dx = XGATE_BAY_PITCH - 0.06
    diag_dz = 1.02
    diag_len = math.hypot(diag_dx, diag_dz)
    theta = math.atan2(diag_dz, diag_dx)
    for sy in (-0.23, 0.23):
        _add_rotated_box(am, (0.0, sy - 0.012, 0.80), (diag_len, 0.018, 0.026), (0.0, theta, 0.0), silver, bevel=0.003)
        _add_rotated_box(am, (0.0, sy + 0.012, 0.80), (diag_len, 0.018, 0.026), (0.0, -theta, 0.0), silver, bevel=0.003)
        # Central dark pivot pin
        am.cylinder((0.0, sy - 0.028, 0.80), (0.0, sy + 0.028, 0.80), 0.012, 0.012, dark, segments=6, cap=True, smooth=True)
    return am.finish(tri_limit=650)


def _make_bgate_ball_mesh(mats: dict) -> bpy.types.Mesh:
    """Ø 0.46 m smooth pale granite sphere bollard on chamfered Ø 0.30 x 0.045 m ring plinth."""
    stone, dark = mats["stone_light"], mats["concrete_dark"]
    am = ArchMesh("ARCH_BGATE_BALL", ())
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.036), 0.155, 0.150, dark, segments=14, cap=True, smooth=True)
    am.cylinder((0.0, 0.0, 0.036), (0.0, 0.0, 0.048), 0.150, 0.132, stone, segments=14, cap=True, smooth=True)
    _add_sphere(am, (0.0, 0.0, 0.045 + 0.23 - 0.018), 0.23, stone, seg_u=14, seg_v=9)
    return am.finish(tri_limit=420)


def _make_pergola_rafter_mesh(mats: dict) -> bpy.types.Mesh:
    """V3 Phase E1: crisp 50 x 120 mm warm red-brown baked-enamel aluminium square tube.

    Replaces the old grey timber batten: a slim, sharp-edged anodised section that
    reads as the real Meixihu red-brown grille roof of v2_P020224_east_brick_corridor.
    """
    red = mats["pergola_red_grille"]
    am = ArchMesh("ARCH_PERGOLA_RAFTER", ())
    # YZ cross-section extruded along X = -2.28 .. +2.28
    half_l = 2.28
    hw = 0.025
    z0, z1 = 0.0, 0.12
    ch = 0.003
    sec = [
        (-hw + ch, z0), (hw - ch, z0), (hw, z0 + ch), (hw, z1 - ch),
        (hw - ch, z1), (-hw + ch, z1), (-hw, z1 - ch), (-hw, z0 + ch),
    ]
    part = am.extrude_x(-half_l, half_l, sec, red, caps=True, tile=2.0)
    # 25-degree angled underside tail trim on both projecting ends (|x| > 1.98)
    slope = math.tan(math.radians(25.0))
    for f in part.faces:
        for v in f.verts:
            ax = abs(v.co.x)
            if ax > 2.00 and v.co.z < 0.06:
                v.co.z = min(v.co.z + (ax - 2.00) * slope * 0.22, z1 - 0.03)
    am.bm.normal_update()
    return am.finish(tri_limit=90)


def _make_pergola_tie_mesh(mats: dict) -> bpy.types.Mesh:
    """Cross-tie beam (X = -1.68..+1.68, 0.18 x 0.18 m) with recessed circular warm LED downlight."""
    stone, dark, led = mats["stone_light"], mats["metal_dark"], mats["lamp_led_warm"]
    am = ArchMesh("ARCH_PERGOLA_TIE", ())
    am.solid((-1.68, -0.09, 0.0), (1.68, 0.09, 0.18), stone, bevel=0.008, tile=2.2)
    # Beveled dark aluminum circular bezel housing (Ø 0.18 m)
    am.cylinder((0.0, 0.0, -0.022), (0.0, 0.0, 0.006), 0.090, 0.094, dark, segments=12, cap=True, smooth=True)
    # Recessed warm LED lens
    am.cylinder((0.0, 0.0, -0.024), (0.0, 0.0, -0.016), 0.064, 0.064, led, segments=12, cap=True, smooth=False)
    return am.finish(tri_limit=180)


def _make_easel_mesh(mats: dict, paint_key: str, mesh_name: str) -> bpy.types.Mesh:
    """Tapered natural-pine A-frame easel facing -X (dual stacked mitered pine frames, grounded Z=0)."""
    pine, dark = mats["int_pine_wood"], mats["metal_dark"]
    mat_paper, paint = mats["stone_light"], mats[paint_key]
    am = ArchMesh(mesh_name, ())

    tilt = math.radians(10.0)
    # Front A-frame legs (flat grounded at local Z = 0, leaning +X as they rise)
    for sy in (-0.28, 0.28):
        top_x = 0.0 + 1.62 * math.sin(tilt)
        top_z = 1.62 * math.cos(tilt)
        top_y = sy * 0.60
        _add_rotated_box(
            am,
            (top_x * 0.5, 0.5 * (sy + top_y), top_z * 0.5),
            (0.032, 0.044, 1.64),
            (math.atan2(sy - top_y, top_z), tilt, 0.0),
            pine,
            bevel=0.003,
            tile=1.0,
        )
    # Rear hinged strut leg + horizontal steel stay bar
    _add_rotated_box(am, (0.42, 0.0, 0.72), (0.030, 0.040, 1.54), (0.0, math.radians(-20.0), 0.0), pine, bevel=0.003)
    am.solid((0.10, -0.010, 0.58), (0.46, 0.010, 0.60), dark, bevel=0.002)
    # Central vertical mast + beveled trapezoidal wooden upper clamp block + twin wingnut bolts
    _add_rotated_box(am, (0.165, 0.0, 1.08), (0.028, 0.042, 1.24), (0.0, tilt, 0.0), pine, bevel=0.003)
    clamp_x = 0.165 + 0.54 * math.sin(tilt)
    clamp_z = 1.62
    am.solid((clamp_x - 0.05, -0.085, clamp_z - 0.042), (clamp_x + 0.02, 0.085, clamp_z + 0.042), pine, bevel=0.004)
    for wy in (-0.048, 0.048):
        am.cylinder((clamp_x - 0.068, wy, clamp_z), (clamp_x - 0.046, wy, clamp_z), 0.010, 0.010, dark, segments=6, cap=True, smooth=True)
    # Horizontal tray shelf with 22 mm front retaining lip
    shelf_x = 0.06
    am.solid((shelf_x - 0.06, -0.34, 0.54), (shelf_x + 0.05, 0.34, 0.572), pine, bevel=0.003)
    am.solid((shelf_x - 0.06, -0.34, 0.572), (shelf_x - 0.042, 0.34, 0.596), pine, bevel=0.002)

    # Dual stacked mitered pine frames (0.56 m W x 0.44 m H, 32 mm molding, matting + caption tag + art)
    for z_mid, use_alt in ((0.81, False), (1.30, True)):
        fx = shelf_x - 0.05 + (z_mid - 0.58) * math.sin(tilt)
        hw, hh = 0.28, 0.22
        m_w = 0.032
        # Top, bottom, left, right frame bars
        am.solid((fx - 0.016, -hw, z_mid + hh - m_w), (fx + 0.014, hw, z_mid + hh), pine, bevel=0.003)
        am.solid((fx - 0.016, -hw, z_mid - hh), (fx + 0.014, hw, z_mid - hh + m_w), pine, bevel=0.003)
        am.solid((fx - 0.016, -hw, z_mid - hh + m_w), (fx + 0.014, -hw + m_w, z_mid + hh - m_w), pine, bevel=0.003)
        am.solid((fx - 0.016, hw - m_w, z_mid - hh + m_w), (fx + 0.014, hw, z_mid + hh - m_w), pine, bevel=0.003)
        # Off-white recessed matting board
        am.quad(
            (fx - 0.006, hw - m_w, z_mid - hh + m_w),
            (fx - 0.006, -hw + m_w, z_mid - hh + m_w),
            (fx - 0.006, -hw + m_w, z_mid + hh - m_w),
            (fx - 0.006, hw - m_w, z_mid + hh - m_w),
            mat_paper,
            uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )
        # Recessed artwork canvas facing -X
        art_mat = mats["art_painting_b" if (paint_key == "art_painting_a") == use_alt else "art_painting_a"]
        am.quad(
            (fx - 0.009, hw - 0.068, z_mid - hh + 0.072),
            (fx - 0.009, -hw + 0.068, z_mid - hh + 0.072),
            (fx - 0.009, -hw + 0.068, z_mid + hh - 0.066),
            (fx - 0.009, hw - 0.068, z_mid + hh - 0.066),
            art_mat,
            uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )
        # Crisp bottom-right white student caption tag facing -X (viewer's right = -Y side)
        am.quad(
            (fx - 0.011, -hw + 0.122, z_mid - hh + 0.034),
            (fx - 0.011, -hw + 0.042, z_mid - hh + 0.034),
            (fx - 0.011, -hw + 0.042, z_mid - hh + 0.088),
            (fx - 0.011, -hw + 0.122, z_mid - hh + 0.088),
            mats["metal_white"],
            uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )
        # Subtle header bar + fine caption lines on tag matching reference photo card
        am.quad(
            (fx - 0.012, -hw + 0.118, z_mid - hh + 0.074),
            (fx - 0.012, -hw + 0.046, z_mid - hh + 0.074),
            (fx - 0.012, -hw + 0.046, z_mid - hh + 0.083),
            (fx - 0.012, -hw + 0.118, z_mid - hh + 0.083),
            mats["showcase_blue"],
        )
        for tz_l in (0.046, 0.056, 0.066):
            am.quad(
                (fx - 0.012, -hw + 0.116, z_mid - hh + tz_l),
                (fx - 0.012, -hw + 0.052, z_mid - hh + tz_l),
                (fx - 0.012, -hw + 0.052, z_mid - hh + tz_l + 0.003),
                (fx - 0.012, -hw + 0.116, z_mid - hh + tz_l + 0.003),
                mats["concrete_dark"],
            )

    return am.finish(tri_limit=960)


# ---------------------------------------------------------------------------
# Per-glyph BVHTree rock-surface projection for back-gate boulder text
# ---------------------------------------------------------------------------

def _build_boulder_calligraphy(
    boulder_obj: bpy.types.Object,
    mats: dict,
    col: bpy.types.Collection,
    kit: BackGateCorridorKit,
) -> bpy.types.Object:
    """Create 3D beveled calligraphy projected per-glyph onto COLLIDE_BACK_BOULDER's north face.

    Every glyph's back vertices embed 10..25 mm INTO the rock surface and front vertices stand
    25..45 mm proud — zero floating edge glyphs and zero buried middle glyphs.
    """
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(boulder_obj, deps)

    font_path = None
    for cand in (r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simkai.ttf"):
        try:
            font_path = bpy.data.fonts.load(cand, check_existing=True)
            break
        except Exception:
            continue

    n_chars = len(BOULDER_TEXT_BODY)
    spacing = 0.54
    total_w = (n_chars - 1) * spacing
    bm_out = bmesh.new()

    embed_min = 1e9
    embed_max = -1e9
    front_min = 1e9
    front_max = -1e9
    miss_count = 0

    for idx, ch in enumerate(BOULDER_TEXT_BODY):
        # Looking South from North (+Y -> -Y): East (+X) is LEFT, West (-X) is RIGHT.
        gx = BOULDER_CX + (total_w * 0.5) - idx * spacing
        gz = 1.38
        curve = bpy.data.curves.new(name=f"_tmp_bg_ch_{idx}", type="FONT")
        curve.body = ch
        if font_path is not None:
            curve.font = font_path
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.56
        curve.extrude = 0.025          # total depth = 2*0.025 + 2*0.004 = 0.058 m
        curve.bevel_depth = 0.004
        curve.bevel_resolution = 0
        curve.resolution_u = 2
        tmp_obj = bpy.data.objects.new(f"_tmp_bg_ch_{idx}", curve)
        col.objects.link(tmp_obj)
        tmp_obj.location = (gx, 80.50, gz)
        tmp_obj.rotation_euler = (math.pi * 0.5, 0.0, math.pi)
        bpy.context.view_layer.update()
        eval_obj = tmp_obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = bpy.data.meshes.new_from_object(eval_obj)

        mw = tmp_obj.matrix_world
        # Compute local world bounds
        ys = [(mw @ v.co).y for v in m.vertices]
        if ys:
            y_back = min(ys)
            y_front = max(ys)
            # Sample rock surface Y under every vertex's (x, z)
            sample_hits = []
            for v in m.vertices:
                w = mw @ v.co
                hit_loc, _nrm, _fi, _dist = bvh.ray_cast(Vector((w.x, 83.0, w.z)), Vector((0.0, -1.0, 0.0)), 6.0)
                if hit_loc is not None:
                    sample_hits.append(hit_loc.y)
                else:
                    miss_count += 1
            if sample_hits:
                # Seat each glyph cleanly on the frontmost local rock surface so NO character is
                # buried/cut off by rock curvature, while its back embeds into the rock.
                rock_y_max = max(sample_hits)
                rock_y_med = sorted(sample_hits)[len(sample_hits) // 2]
                target_rock_y = 0.70 * rock_y_max + 0.30 * rock_y_med
                # Front face stands ~38 mm proud of target_rock_y; back embeds ~20 mm behind
                desired_front_y = target_rock_y + 0.038
                dy = desired_front_y - y_front
                shift = Matrix.Translation(Vector((0.0, dy, 0.0)))
                m.transform(shift @ mw)

                # Record real embed / proud metrics
                for v in m.vertices:
                    hit_loc, _nrm, _fi, _dist = bvh.ray_cast(Vector((v.co.x, 83.0, v.co.z)), Vector((0.0, -1.0, 0.0)), 6.0)
                    if hit_loc is not None:
                        delta = v.co.y - hit_loc.y
                        if delta < 0.0:
                            embed_min = min(embed_min, delta)
                            embed_max = max(embed_max, delta)
                        else:
                            front_min = min(front_min, delta)
                            front_max = max(front_max, delta)
            else:
                m.transform(mw)

            bm_out.from_mesh(m)

        bpy.data.meshes.remove(m, do_unlink=True)
        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.curves.remove(curve, do_unlink=True)

    mesh_txt = bpy.data.meshes.new("DECOR_BACK_BOULDER_TEXT")
    mesh_txt.materials.append(mats["bgate_ink"])
    bm_out.to_mesh(mesh_txt)
    bm_out.free()
    mesh_txt.update()
    for p in mesh_txt.polygons:
        p.material_index = 0
        p.use_smooth = False

    txt_obj = bpy.data.objects.new("DECOR_BACK_BOULDER_TEXT", mesh_txt)
    col.objects.link(txt_obj)
    kit.assertions["boulder_text_tris"] = mesh_triangle_count(mesh_txt)
    kit.assertions["boulder_text_embed_m"] = [round(embed_min, 4) if embed_min < 1e8 else None, round(embed_max, 4) if embed_max > -1e8 else None]
    kit.assertions["boulder_text_front_m"] = [round(front_min, 4) if front_min < 1e8 else None, round(front_max, 4) if front_max > -1e8 else None]
    kit.assertions["boulder_text_ray_misses"] = miss_count
    return txt_obj


def _load_cjk_font():
    for cand in (r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\simkai.ttf"):
        try:
            return bpy.data.fonts.load(cand, check_existing=True)
        except Exception:
            continue
    return None


def _append_font_glyphs(
    am: ArchMesh,
    chars: Sequence[tuple[str, tuple[float, float, float]]],
    rot_euler: tuple[float, float, float],
    size: float,
    extrude: float,
    mat,
    col: bpy.types.Collection,
) -> None:
    """Append crisp low-res extruded font glyphs directly into ``am``."""
    font = _load_cjk_font()
    idx_m = am._mi(mat)
    before = set(am.bm.faces)
    for gi, (ch, loc) in enumerate(chars):
        curve = bpy.data.curves.new(name=f"_tmp_plq_{gi}", type="FONT")
        curve.body = ch
        if font is not None:
            curve.font = font
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = float(size)
        curve.extrude = float(extrude)
        curve.bevel_depth = 0.0
        curve.resolution_u = 1
        tmp = bpy.data.objects.new(f"_tmp_plq_{gi}", curve)
        col.objects.link(tmp)
        tmp.location = loc
        tmp.rotation_euler = rot_euler
        bpy.context.view_layer.update()
        eval_obj = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = bpy.data.meshes.new_from_object(eval_obj)
        m.transform(tmp.matrix_world)
        am.bm.from_mesh(m)
        bpy.data.meshes.remove(m, do_unlink=True)
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.curves.remove(curve, do_unlink=True)
    new_faces = {f for f in (set(am.bm.faces) - before) if f.is_valid}
    for f in new_faces:
        f.material_index = idx_m
        f.smooth = False
    am.bm.normal_update()
    am._box_uv_faces(new_faces, 1.0)


def _add_plaque_vertical_text(
    am: ArchMesh,
    cx: float,
    y_surface: float,
    z_top: float,
    z_bot: float,
    mat,
    col: bpy.types.Collection,
) -> None:
    """Crisp vertical etched school name on guard booth north stainless plaque (+Y facing)."""
    n = len(BOULDER_TEXT_BODY)
    step = (z_top - z_bot) / max(1, n - 1)
    chars = [(ch, (cx, y_surface, z_top - i * step)) for i, ch in enumerate(BOULDER_TEXT_BODY)]
    _append_font_glyphs(am, chars, (math.pi * 0.5, 0.0, math.pi), size=0.105, extrude=0.004, mat=mat, col=col)


def _add_west_glyph_text(
    am: ArchMesh,
    text: str,
    x_surface: float,
    cy: float,
    cz: float,
    size: float,
    mat,
    col: bpy.types.Collection,
) -> None:
    """Crisp extruded white street-number glyph facing West (-X)."""
    _append_font_glyphs(am, [(text, (x_surface, cy, cz))], (math.pi * 0.5, 0.0, -math.pi * 0.5), size=size, extrude=0.004, mat=mat, col=col)


# ---------------------------------------------------------------------------
# A. North Back Gate Complex (build_back_gate)
# ---------------------------------------------------------------------------

def build_back_gate(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    asset_lib,
    kit: BackGateCorridorKit,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mats = ensure_module3_materials(mats)
    mat_list = list(mats.values())
    brick, brick_d = mats["brick_warm"], mats["brick_dark"]
    stone, conc = mats["stone_light"], mats["concrete_dark"]
    steel, dark, white = mats["int_steel"], mats["metal_dark"], mats["metal_white"]
    glass_b, led_r, led_w = mats["glass_blue"], mats["gate_led_red"], mats["lamp_led_warm"]
    led_dim = mats["bgate_led_dim"]
    blue, navy, red = mats["showcase_blue"], mats["navy_accent"], mats["hydrant_red"]

    # 1) Ground aprons & striped inner walkway (GROUND_BGATE_APRON + GROUND_BACK_WALK)
    mb_g = MeshBuilder("GROUND_BGATE_APRON", col, mat_list)
    mb_g.add_box_bounds(-4.0, 14.8, 88.4, 93.8, -0.02, BGATE_APRON_Z, mats["paving_courtyard"], 4.2)
    objs.append(mb_g.build())

    mb_w = MeshBuilder("GROUND_BACK_WALK", col, mat_list)
    mb_w.add_box_bounds(4.4, 9.8, 64.5, 82.0, -0.02, 0.050, mats["paving_courtyard"], 4.2)
    # Subtle flush alternating light/dark stone stripes across inner walk
    y_s = 65.2
    idx_s = 0
    while y_s < 81.6:
        if idx_s % 2 == 0:
            mb_w.add_box_bounds(4.42, 9.78, y_s, y_s + 0.45, 0.046, 0.052, conc, 3.0)
        y_s += 1.35
        idx_s += 1
    objs.append(mb_w.build())

    # 2) West termination brick pier (COLLIDE_BGATE_WEST_PIER)
    am_wp = ArchMesh("COLLIDE_BGATE_WEST_PIER", ())
    _add_oct_pillar(am_wp, BGATE_WEST_PIER_X, BACK_GATE_Y, -0.02, 0.22, 0.32, 0.012, conc, tile=2.0)
    _add_oct_pillar(am_wp, BGATE_WEST_PIER_X, BACK_GATE_Y, 0.22, 2.40, 0.28, 0.014, brick, tile=2.2)
    # Overhanging beveled stone cap with drip groove
    am_wp.solid((BGATE_WEST_PIER_X - 0.34, BACK_GATE_Y - 0.34, 2.40), (BGATE_WEST_PIER_X + 0.34, BACK_GATE_Y + 0.34, 2.54), stone, bevel=0.012, tile=2.4)
    am_wp.solid((BGATE_WEST_PIER_X - 0.31, BACK_GATE_Y - 0.31, 2.385), (BGATE_WEST_PIER_X + 0.31, BACK_GATE_Y + 0.31, 2.402), dark, bevel=0.004)
    objs.append(_finish_obj(am_wp, "COLLIDE_BGATE_WEST_PIER", col, tri_limit=600))

    # 3) East-side Red-Brick Guard Booth at (12.25, 90.62)
    # Plinth (COLLIDE_BGATE_BOOTH_BASE)
    am_bb = ArchMesh("COLLIDE_BGATE_BOOTH_BASE", ())
    am_bb.solid((10.11, 89.03, -0.02), (14.39, 92.21, 0.18), conc, bevel=0.012, tile=2.6)
    objs.append(_finish_obj(am_bb, "COLLIDE_BGATE_BOOTH_BASE", col, tri_limit=220))

    # Hollow 4-wall brick shell + soldier-course parapet + drip coping (COLLIDE_BGATE_BOOTH_WALL)
    am_bw = ArchMesh("COLLIDE_BGATE_BOOTH_WALL", ())
    bx0, bx1, by0, by1 = BGATE_BOOTH_X0, BGATE_BOOTH_X1, BGATE_BOOTH_Y0, BGATE_BOOTH_Y1
    wt = 0.20
    # South solid wall
    am_bw.solid((bx0, by0, 0.18), (bx1, by0 + wt, 2.86), brick, bevel=0.016, tile=2.2)
    # East solid wall
    am_bw.solid((bx1 - wt, by0 + wt, 0.18), (bx1, by1 - wt, 2.86), brick, bevel=0.016, tile=2.2)
    # North wall with opening X = 11.55..13.85, Z = 0.18..2.36
    am_bw.solid((bx0, by1 - wt, 0.18), (11.55, by1, 2.86), brick, bevel=0.016, tile=2.2)
    am_bw.solid((13.85, by1 - wt, 0.18), (bx1, by1, 2.86), brick, bevel=0.016, tile=2.2)
    am_bw.solid((11.55, by1 - wt, 2.36), (13.85, by1, 2.86), brick, bevel=0.014, tile=2.2)
    am_bw.reveal((12.70, by1, 0.18), (0.0, 1.0, 0.0), 2.30, 2.18, 0.18, brick, bevel=0.012)
    # West wall with window opening Y = 89.70..91.50, Z = 1.00..2.28
    am_bw.solid((bx0, by0 + wt, 0.18), (bx0 + wt, 89.70, 2.86), brick, bevel=0.016, tile=2.2)
    am_bw.solid((bx0, 91.50, 0.18), (bx0 + wt, by1 - wt, 2.86), brick, bevel=0.016, tile=2.2)
    am_bw.solid((bx0, 89.70, 0.18), (bx0 + wt, 91.50, 1.00), brick, bevel=0.014, tile=2.2)
    am_bw.solid((bx0, 89.70, 2.28), (bx0 + wt, 91.50, 2.86), brick, bevel=0.014, tile=2.2)
    am_bw.reveal((bx0, 90.60, 1.00), (-1.0, 0.0, 0.0), 1.80, 1.28, 0.18, brick, bevel=0.012)
    # Sloped stone_light sill under west window
    am_bw.solid((bx0 - 0.055, 89.66, 0.94), (bx0 + 0.02, 91.54, 1.00), stone, bevel=0.008, tile=2.4)

    # Stepped soldier-course parapet (Z = 2.84..3.22)
    # Recessed shadow groove band
    am_bw.solid((bx0 + 0.018, by0 + 0.018, 2.84), (bx1 - 0.018, by1 - 0.018, 2.87), brick_d, bevel=0.006, tile=2.2)
    # Proud 65 mm soldier-course brick belt
    am_bw.solid((bx0 - 0.065, by0 - 0.065, 2.87), (bx1 + 0.065, by1 + 0.065, 3.11), brick_d, bevel=0.012, tile=1.2)
    # Overhanging beveled coping with underside drip edge
    am_bw.solid((bx0 - 0.080, by0 - 0.080, 3.11), (bx1 + 0.080, by1 + 0.080, 3.22), stone, bevel=0.012, tile=2.6)
    am_bw.solid((bx0 - 0.050, by0 - 0.050, 3.095), (bx1 + 0.050, by1 + 0.050, 3.112), dark, bevel=0.004)
    # Recessed dark roof membrane inside parapet
    am_bw.solid((bx0 + 0.12, by0 + 0.12, 2.86), (bx1 - 0.12, by1 - 0.12, 2.94), mats["roof_dark"], bevel=0.006, tile=3.0)
    objs.append(_finish_obj(am_bw, "COLLIDE_BGATE_BOOTH_WALL", col, tri_limit=2400))

    # Guard booth trim, overhang canopy, door/window frames, crest plaque, notice box & hardware (DECOR_BGATE_BOOTH)
    am_bd = ArchMesh("DECOR_BGATE_BOOTH", ())
    # Cantilevered north door overhang canopy (0.55 m north, X=11.40..14.35, Y=92.17..92.72, Z=2.38..2.66)
    am_bd.solid((11.40, by1, 2.38), (14.35, by1 + 0.55, 2.66), brick_d, bevel=0.012, tile=1.4)
    am_bd.solid((11.42, by1 + 0.02, 2.365), (14.33, by1 + 0.52, 2.385), dark, bevel=0.004)
    # Warm circular soffit downlight under north door canopy
    am_bd.cylinder((12.70, by1 + 0.28, 2.362), (12.70, by1 + 0.28, 2.380), 0.085, 0.090, dark, segments=10, cap=True, smooth=True)
    am_bd.cylinder((12.70, by1 + 0.28, 2.360), (12.70, by1 + 0.28, 2.366), 0.062, 0.062, led_w, segments=10, cap=True, smooth=False)

    # Interior counter desk & dark back panel for realistic glazing depth
    am_bd.solid((bx0 + 0.22, by0 + 0.26, 0.18), (bx1 - 0.30, by0 + 0.72, 0.90), conc, bevel=0.008)
    am_bd.solid((bx0 + 0.22, by0 + 0.72, 0.86), (bx0 + 0.72, by1 - 0.50, 0.92), conc, bevel=0.008)
    am_bd.solid((bx0 + 0.92, by0 + 0.32, 0.18), (bx1 - 0.26, by0 + 0.42, 2.45), dark, bevel=0.006)

    # North opening aluminum frame + brushed-stainless security door (11.55..12.55) + transom + glass sidelite
    ny_f = by1 - 0.11
    am_bd.solid((11.55, ny_f - 0.03, 0.18), (11.61, ny_f + 0.03, 2.36), dark, bevel=0.004)
    am_bd.solid((13.79, ny_f - 0.03, 0.18), (13.85, ny_f + 0.03, 2.36), dark, bevel=0.004)
    am_bd.solid((11.55, ny_f - 0.03, 2.30), (13.85, ny_f + 0.03, 2.36), dark, bevel=0.004)
    am_bd.solid((11.55, ny_f - 0.03, 2.02), (13.85, ny_f + 0.03, 2.08), dark, bevel=0.004)
    am_bd.solid((12.54, ny_f - 0.03, 0.18), (12.60, ny_f + 0.03, 2.36), dark, bevel=0.004)
    # Stainless security door (lower solid + upper glass lite with vertical stainless grille bars + handle)
    am_bd.solid((11.61, ny_f - 0.02, 0.18), (12.54, ny_f + 0.02, 0.96), steel, bevel=0.005)
    am_bd.solid((11.61, ny_f - 0.02, 0.96), (11.71, ny_f + 0.02, 2.02), steel, bevel=0.004)
    am_bd.solid((12.44, ny_f - 0.02, 0.96), (12.54, ny_f + 0.02, 2.02), steel, bevel=0.004)
    am_bd.solid((11.71, ny_f - 0.02, 1.92), (12.44, ny_f + 0.02, 2.02), steel, bevel=0.004)
    for gx_b in (11.83, 11.96, 12.09, 12.22, 12.35):
        am_bd.cylinder((gx_b, ny_f, 0.96), (gx_b, ny_f, 1.92), 0.010, 0.010, steel, segments=6, cap=True, smooth=True)
    # Vertical pull handle
    am_bd.cylinder((12.48, ny_f + 0.06, 0.92), (12.48, ny_f + 0.06, 1.24), 0.012, 0.012, steel, segments=6, cap=True, smooth=True)
    # Recessed off-white A4 notice sheet taped behind stainless door vision glass
    am_bd.solid((11.96, ny_f - 0.022, 1.28), (12.19, ny_f - 0.012, 1.58), white, bevel=0.001)
    am_bd.solid((11.98, ny_f - 0.024, 1.52), (12.17, ny_f - 0.019, 1.555), blue, bevel=0.001)
    # North door vision glass, transom & sidelite
    am_bd.solid((11.71, ny_f - 0.008, 0.96), (12.44, ny_f + 0.008, 1.92), glass_b, bevel=0.002)
    am_bd.solid((12.60, ny_f - 0.008, 0.18), (13.79, ny_f + 0.008, 2.02), glass_b, bevel=0.002)
    am_bd.solid((11.61, ny_f - 0.008, 2.08), (13.79, ny_f + 0.008, 2.30), glass_b, bevel=0.002)

    # West face aluminum window frame (Y = 89.70..91.50, Z = 1.00..2.28), 2 mullions
    wx_f = bx0 + 0.11
    am_bd.solid((wx_f - 0.03, 89.70, 1.00), (wx_f + 0.03, 89.76, 2.28), dark, bevel=0.004)
    am_bd.solid((wx_f - 0.03, 91.44, 1.00), (wx_f + 0.03, 91.50, 2.28), dark, bevel=0.004)
    am_bd.solid((wx_f - 0.03, 89.70, 2.22), (wx_f + 0.03, 91.50, 2.28), dark, bevel=0.004)
    am_bd.solid((wx_f - 0.03, 89.70, 1.00), (wx_f + 0.03, 91.50, 1.06), dark, bevel=0.004)
    for my_m in (90.30, 90.90):
        am_bd.solid((wx_f - 0.024, my_m - 0.02, 1.06), (wx_f + 0.024, my_m + 0.02, 2.22), dark, bevel=0.003)
    am_bd.solid((wx_f - 0.008, 89.76, 1.06), (wx_f + 0.008, 91.44, 2.22), glass_b, bevel=0.002)

    # WEST-side brushed-stainless vertical crest plaque on 4 cylindrical standoffs (X=10.65..11.09, Y=92.17, Z=0.56..2.32)
    am_bd.solid((10.65, by1 + 0.028, 0.56), (11.09, by1 + 0.046, 2.32), steel, bevel=0.005)
    for sx_p in (10.71, 11.03):
        for sz_p in (0.64, 2.24):
            am_bd.cylinder((sx_p, by1, sz_p), (sx_p, by1 + 0.030, sz_p), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)
    # Raised circular blue-white emblem (Ø 0.30 m) at Z = 1.98 m with stylized white wave/crescent ring
    am_bd.cylinder((10.87, by1 + 0.045, 1.98), (10.87, by1 + 0.060, 1.98), 0.150, 0.150, white, segments=18, cap=True, smooth=True)
    am_bd.cylinder((10.87, by1 + 0.056, 1.98), (10.87, by1 + 0.066, 1.98), 0.120, 0.120, blue, segments=18, cap=True, smooth=True)
    # Stylized white crescent/bird arc motif matching campus emblem
    arc_pts = [
        (10.87 + 0.072 * math.cos(a), by1 + 0.067, 1.98 + 0.072 * math.sin(a))
        for a in [math.radians(d) for d in (-45, -10, 25, 65, 110, 155, 195)]
    ]
    am_bd.sweep(arc_pts, [(-0.012, -0.005), (0.012, -0.005), (0.012, 0.005), (-0.012, 0.005)], (0.0, 1.0, 0.0), white, caps=True, tile=1.0, smooth=False)
    # Etched vertical dark-blue architectural typography bars & side frame accents below emblem
    for fx_e in (10.72, 11.02):
        am_bd.solid((fx_e - 0.005, by1 + 0.046, 0.68), (fx_e + 0.005, by1 + 0.050, 1.72), blue, bevel=0.001)
    # Subtle horizontal etched rule separating emblem & school-name block
    am_bd.solid((10.74, by1 + 0.046, 1.75), (11.00, by1 + 0.050, 1.765), blue, bevel=0.001)
    # Crisp 3D vertical school name glyphs on lower stainless crest plaque (麓山梅溪湖实验中学)
    _add_plaque_vertical_text(am_bd, 10.87, by1 + 0.048, 1.66, 0.72, blue, col)

    # West face blue street-number plaque (0.22 x 0.015 x 0.16 at Y=91.78, Z=1.88) + raised white "6"
    am_bd.solid((bx0 - 0.018, 91.67, 1.80), (bx0 - 0.002, 91.89, 1.96), blue, bevel=0.003)
    am_bd.solid((bx0 - 0.021, 91.682, 1.812), (bx0 - 0.016, 91.878, 1.822), white, bevel=0.001)
    am_bd.solid((bx0 - 0.021, 91.682, 1.938), (bx0 - 0.016, 91.878, 1.948), white, bevel=0.001)
    _add_west_glyph_text(am_bd, "6", bx0 - 0.020, 91.78, 1.88, 0.088, white, col)
    # Hooded notice frame below (Y=91.76, Z=0.90..1.58) with recessed white poster sheet + blue header
    am_bd.solid((bx0 - 0.036, 91.56, 0.90), (bx0 - 0.004, 91.96, 1.58), dark, bevel=0.004)
    am_bd.solid((bx0 - 0.041, 91.59, 0.95), (bx0 - 0.034, 91.93, 1.53), white, bevel=0.001)
    am_bd.solid((bx0 - 0.043, 91.61, 1.42), (bx0 - 0.038, 91.91, 1.50), blue, bevel=0.001)
    for nz_p in (1.06, 1.15, 1.24, 1.33):
        am_bd.solid((bx0 - 0.043, 91.63, nz_p), (bx0 - 0.039, 91.89, nz_p + 0.018), conc, bevel=0.001)
    am_bd.solid((bx0 - 0.085, 91.54, 1.56), (bx0 - 0.004, 91.98, 1.61), dark, bevel=0.004)
    # Vertical white PVC conduit pipe with 3 clip saddles at NW corner
    am_bd.cylinder((10.09, 92.04, 0.18), (10.09, 92.04, 2.52), 0.016, 0.016, white, segments=8, cap=True, smooth=True)
    for cz_s in (0.65, 1.45, 2.25):
        am_bd.solid((10.07, 92.02, cz_s - 0.02), (10.16, 92.06, cz_s + 0.02), dark, bevel=0.002)
    # Angled wall-mounted LED floodlight at (10.05, 91.85, 3.05)
    am_bd.solid((10.05, 91.82, 3.03), (10.16, 91.88, 3.07), dark, bevel=0.004)
    _add_rotated_box(am_bd, (9.96, 91.85, 2.98), (0.16, 0.22, 0.045), (0.0, math.radians(35.0), 0.0), dark, bevel=0.005)
    _add_rotated_box(am_bd, (9.95, 91.85, 2.955), (0.12, 0.18, 0.012), (0.0, math.radians(35.0), 0.0), led_w, bevel=0.002)
    objs.append(_finish_obj(am_bd, "DECOR_BGATE_BOOTH", col, tri_limit=9000))

    # Tight hidden glass proxies for guard booth openings
    objs.append(_make_proxy("COLLIDE_PROXY_BGATE_GLASS_N", (11.55, ny_f - 0.03, 0.18), (13.85, ny_f + 0.03, 2.36), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_BGATE_GLASS_W", (wx_f - 0.03, 89.70, 1.00), (wx_f + 0.03, 91.50, 2.28), mats, col))

    # CC0 security camera on NW corner of guard booth
    cam_bg = asset_lib.place_cc0(
        "security_camera_01", (10.05, 92.05, 2.48), col,
        variant="clean_white", yaw=math.pi * 0.75, tag="DECOR",
    )
    if cam_bg is None:
        am_cam = ArchMesh("DECOR_BGATE_CAMERA_FALLBACK", ())
        am_cam.solid((9.98, 91.98, 2.44), (10.12, 92.12, 2.54), white, bevel=0.006)
        objs.append(_finish_obj(am_cam, "DECOR_BGATE_CAMERA_FALLBACK", col, tri_limit=120))

    # 4) 5 Machined Stainless Facial-Recognition Turnstiles (4 clear 0.90 m lanes) + Swing Flaps + Storm Drain
    turn_mesh = kit.master("BGATE_TURNSTILE", _make_bgate_turnstile_mesh)
    turn_insts = [((tx, TURNSTILE_Y, BGATE_APRON_Z), (0.0, 0.0, 0.0)) for tx in TURNSTILE_XS]
    kit.place_grouped("INST_ARCH_BGATE_TURNSTILE", turn_mesh, col, turn_insts)
    # 8 paired non-blocking translucent acrylic swing flaps projecting 0.33 m into the 4 inner lanes
    flap_mesh = kit.master("BGATE_FLAP", _make_bgate_flap_mesh)
    flap_insts = []
    for li in range(len(TURNSTILE_XS) - 1):
        flap_insts.append(((TURNSTILE_XS[li] + 0.09, TURNSTILE_Y, BGATE_APRON_Z), (0.0, 0.0, 0.0)))
        flap_insts.append(((TURNSTILE_XS[li + 1] - 0.09, TURNSTILE_Y, BGATE_APRON_Z), (0.0, 0.0, math.pi)))
    kit.place_grouped("INST_ARCH_BGATE_FLAP", flap_mesh, col, flap_insts)
    for ti, tx in enumerate(TURNSTILE_XS):
        objs.append(_make_proxy(
            f"COLLIDE_PROXY_BGATE_TURN_{ti}",
            (tx - 0.09, TURNSTILE_Y - 0.69, BGATE_APRON_Z),
            (tx + 0.09, TURNSTILE_Y + 0.69, BGATE_APRON_Z + 1.00),
            mats, col,
        ))

    # Slotted cast-iron storm drain grate (X = 4.55..9.15, Y = 92.95..93.25, Z = 0.045)
    am_dr = ArchMesh("DECOR_BGATE_DRAIN", ())
    am_dr.solid((4.55, 92.95, 0.030), (9.15, 93.25, 0.046), dark, bevel=0.003)
    for dx_i in range(24):
        sx = 4.63 + dx_i * 0.19
        am_dr.solid((sx, 92.98, 0.042), (sx + 0.08, 93.22, 0.050), conc, bevel=0.002)
    objs.append(_finish_obj(am_dr, "DECOR_BGATE_DRAIN", col, tri_limit=1200))

    # 5) West-half Retractable X-Lattice Electric Gate + Drive Motor Head + Floor Rails + Boom Barrier
    am_mh = ArchMesh("DECOR_BGATE_MOTOR", ())
    # Drive motor head at east end X = 3.92, Y = 91.90 (0.68 x 0.54 x 1.72 m)
    mx0, mx1 = XGATE_MOTOR_X - 0.34, XGATE_MOTOR_X + 0.34
    my0, my1 = XGATE_Y - 0.27, XGATE_Y + 0.27
    am_mh.solid((mx0, my0, BGATE_APRON_Z + 0.08), (mx1, my1, BGATE_APRON_Z + 1.72), steel, bevel=0.016)
    # Dark corner trim strips
    for cx_m in (mx0 + 0.02, mx1 - 0.02):
        for cy_m in (my0 + 0.02, my1 - 0.02):
            am_mh.solid((cx_m - 0.028, cy_m - 0.028, BGATE_APRON_Z + 0.09), (cx_m + 0.028, cy_m + 0.028, BGATE_APRON_Z + 1.70), dark, bevel=0.005)
    # V3 Phase E1: the fat fluorescent-red fascia block is gone — a slim 80 mm
    # low-saturation dark-red LED ticker recessed inside a dark grey frame.
    for (fy_m, fs_m) in ((my1, 1.0), (my0, -1.0)):
        am_mh.solid(
            (mx0 + 0.08, fy_m - fs_m * 0.030, BGATE_APRON_Z + 1.37),
            (mx1 - 0.08, fy_m + fs_m * 0.006, BGATE_APRON_Z + 1.47), dark, bevel=0.004,
        )
        am_mh.solid(
            (mx0 + 0.10, fy_m - fs_m * 0.018, BGATE_APRON_Z + 1.385),
            (mx1 - 0.10, fy_m - fs_m * 0.002, BGATE_APRON_Z + 1.455), led_dim, bevel=0.003,
        )
    # 4 grounded rubber wheels
    for wx_m in (mx0 + 0.14, mx1 - 0.14):
        for wy_m in (my0 + 0.04, my1 - 0.04):
            am_mh.cylinder((wx_m, wy_m - 0.022, BGATE_APRON_Z + 0.075), (wx_m, wy_m + 0.022, BGATE_APRON_Z + 0.075), 0.075, 0.075, mats["bike_rubber"], segments=10, cap=True, smooth=True)
    # Twin low-profile steel floor rails (X = -3.45..4.40, Y = 91.90 ± 0.23, Z = 0.044..0.060)
    for ry_r in (XGATE_Y - 0.23, XGATE_Y + 0.23):
        am_mh.solid((-3.45, ry_r - 0.022, BGATE_APRON_Z), (4.40, ry_r + 0.022, BGATE_APRON_Z + 0.016), dark, bevel=0.004)
    objs.append(_finish_obj(am_mh, "DECOR_BGATE_MOTOR", col, tri_limit=900))
    objs.append(_make_proxy("COLLIDE_PROXY_BGATE_MOTOR", (mx0, my0, BGATE_APRON_Z), (mx1, my1, BGATE_APRON_Z + 1.72), mats, col))

    # 10 instanced X-lattice scissor bays (X = -3.28..+3.52, pitch = 0.68 m)
    bay_mesh = kit.master("BGATE_BAY", _make_bgate_bay_mesh)
    bay_insts = [
        ((XGATE_X0 + (i + 0.5) * XGATE_BAY_PITCH, XGATE_Y, BGATE_APRON_Z + 0.016), (0.0, 0.0, 0.0))
        for i in range(XGATE_BAY_COUNT)
    ]
    kit.place_grouped("INST_ARCH_BGATE_BAY", bay_mesh, col, bay_insts)
    objs.append(_make_proxy("COLLIDE_PROXY_BGATE_XGATE", (-3.32, 91.74, 0.08), (3.56, 92.06, 1.62), mats, col))

    # Vehicle boom barrier cabinet + white trim stripe + lid flange + single seamless arm raised +72 deg
    am_bm = ArchMesh("DECOR_BGATE_BOOM", ())
    am_bm.solid((BOOM_CAB_X - 0.22, BOOM_CAB_Y - 0.20, BGATE_APRON_Z), (BOOM_CAB_X + 0.22, BOOM_CAB_Y + 0.20, BGATE_APRON_Z + 0.025), dark, bevel=0.004)
    am_bm.solid((BOOM_CAB_X - 0.19, BOOM_CAB_Y - 0.17, BGATE_APRON_Z + 0.025), (BOOM_CAB_X + 0.19, BOOM_CAB_Y + 0.17, BGATE_APRON_Z + 1.07), navy, bevel=0.014)
    # Crisp white waist trim stripe & recessed lid flange
    am_bm.solid((BOOM_CAB_X - 0.193, BOOM_CAB_Y - 0.173, BGATE_APRON_Z + 0.86), (BOOM_CAB_X + 0.193, BOOM_CAB_Y + 0.173, BGATE_APRON_Z + 0.90), white, bevel=0.003)
    am_bm.solid((BOOM_CAB_X - 0.175, BOOM_CAB_Y - 0.155, BGATE_APRON_Z + 1.068), (BOOM_CAB_X + 0.175, BOOM_CAB_Y + 0.155, BGATE_APRON_Z + 1.084), dark, bevel=0.003)
    am_bm.solid((BOOM_CAB_X - 0.195, BOOM_CAB_Y - 0.175, BGATE_APRON_Z + 1.082), (BOOM_CAB_X + 0.195, BOOM_CAB_Y + 0.175, BGATE_APRON_Z + 1.13), navy, bevel=0.008)
    # Single seamless 4.20 m banded boom arm raised +72 deg (pivot at cabinet top right; clears boulder text!)
    piv_x, piv_z = BOOM_CAB_X + 0.04, BGATE_APRON_Z + 0.98
    elev = math.radians(BOOM_ARM_ELEV_DEG)
    seg_len = 0.60
    for si in range(7):
        d_mid = (si + 0.5) * seg_len
        sx = piv_x + d_mid * math.cos(elev)
        sz = piv_z + d_mid * math.sin(elev)
        _add_rotated_box(
            am_bm, (sx, BOOM_CAB_Y, sz), (seg_len + 0.004, 0.048, 0.092),
            (0.0, -elev, 0.0), red if si % 2 == 0 else white, bevel=0.008,
        )
    objs.append(_finish_obj(am_bm, "DECOR_BGATE_BOOM", col, tri_limit=600))
    objs.append(_make_proxy(
        "COLLIDE_PROXY_BGATE_BOOM",
        (BOOM_CAB_X - 0.19, BOOM_CAB_Y - 0.17, BGATE_APRON_Z),
        (BOOM_CAB_X + 0.19, BOOM_CAB_Y + 0.17, BGATE_APRON_Z + 1.12),
        mats, col,
    ))

    # 6) Warm-Ochre Boulder + Rounded Granite-Curbed Lawn Island + Uplights + Per-Glyph Text
    # Lower center Z=0.78 with rz=1.62 seats the boulder firmly INSIDE the turf (bottom ~-0.03 m, peak ~2.48 m)
    mb_bl = MeshBuilder("COLLIDE_BACK_BOULDER", col, mat_list)
    mb_bl.add_sculpted_rock(
        (BOULDER_CX, BOULDER_CY, 0.78), (3.95, 1.34, 1.62), 3, mats["danxia_rock"],
        seed=811, flatten_south_y=None, flatten_north_y=80.38, tile_size=2.4, smooth=True,
    )
    boulder_obj = mb_bl.build()
    objs.append(boulder_obj)

    # Rounded granite-curbed lawn island (X=-11.05..-1.35, Y=77.35..81.62 — fully encloses boulder noses, clear of 81.80!)
    am_ci = ArchMesh("DECOR_BGATE_CURB", ())
    curb_path = _rounded_rect_path(-11.05, -1.35, 77.35, 81.62, r=0.82, seg_corner=5)
    curb_sec = [(-0.08, -0.02), (0.08, -0.02), (0.08, 0.125), (0.068, 0.14), (-0.068, 0.14), (-0.08, 0.125)]
    am_ci.sweep(curb_path, curb_sec, (0.0, 0.0, 1.0), stone, closed=True, caps=False, tile=2.6, smooth=False)
    # 2 low dark hooded stone uplights
    for ux_u in (-8.4, -4.0):
        am_ci.cylinder((ux_u, 81.05, 0.09), (ux_u, 81.05, 0.135), 0.056, 0.048, dark, segments=10, cap=True, smooth=True)
        am_ci.cylinder((ux_u, 81.05, 0.132), (ux_u, 81.05, 0.138), 0.036, 0.036, led_w, segments=10, cap=True, smooth=False)
    objs.append(_finish_obj(am_ci, "DECOR_BGATE_CURB", col, tri_limit=1200))

    # Lawn turf fill inside rounded curb (GROUND_BGATE_LAWN)
    am_gl = ArchMesh("GROUND_BGATE_LAWN", ())
    lawn_xy = [(p[0], p[1]) for p in _rounded_rect_path(-10.97, -1.43, 77.43, 81.54, r=0.74, seg_corner=5)]
    am_gl.extrude_z(0.0, 0.11, lawn_xy, mats["lawn"], caps=True, tile=4.0)
    objs.append(_finish_obj(am_gl, "GROUND_BGATE_LAWN", col, tri_limit=400))

    # Per-glyph BVHTree-projected calligraphy
    objs.append(_build_boulder_calligraphy(boulder_obj, mats, col, kit))

    # 4 granite sphere bollards (INST_ARCH_BGATE_BALL) + tight proxies
    ball_mesh = kit.master("BGATE_BALL", _make_bgate_ball_mesh)
    kit.place_grouped("INST_ARCH_BGATE_BALL", ball_mesh, col, [((x, y, 0.050), (0.0, 0.0, 0.0)) for (x, y) in BOLLARD_POS])
    for bi, (bx_b, by_b) in enumerate(BOLLARD_POS):
        objs.append(_make_proxy(
            f"COLLIDE_PROXY_BGATE_BALL_{bi}",
            (bx_b - 0.23, by_b - 0.23, 0.050),
            (bx_b + 0.23, by_b + 0.23, 0.54),
            mats, col,
        ))

    # 7) Slender Dark-Steel Rain Canopy (COLLIDE_BACK_GATE_CANOPY + DECOR_BACK_GATE_CANOPY)
    am_cc = ArchMesh("COLLIDE_BACK_GATE_CANOPY", ())
    for rx in CANOPY_XS:
        for ry in CANOPY_COL_YS:
            # Concrete plinth collar + bolted base plate + 4 hex bolts + Ø 0.16 m steel shaft + capital flange
            am_cc.solid((rx - 0.21, ry - 0.21, -0.02), (rx + 0.21, ry + 0.21, 0.10), conc, bevel=0.010)
            am_cc.solid((rx - 0.19, ry - 0.19, 0.10), (rx + 0.19, ry + 0.19, 0.125), dark, bevel=0.004)
            for bx_o in (-0.13, 0.13):
                for by_o in (-0.13, 0.13):
                    am_cc.cylinder((rx + bx_o, ry + by_o, 0.125), (rx + bx_o, ry + by_o, 0.145), 0.014, 0.014, steel, segments=6, cap=True, smooth=True)
            am_cc.cylinder((rx, ry, 0.12), (rx, ry, 4.05), 0.080, 0.080, dark, segments=12, cap=True, smooth=True)
            am_cc.cylinder((rx, ry, 3.96), (rx, ry, 4.05), 0.125, 0.125, dark, segments=12, cap=True, smooth=True)
    objs.append(_finish_obj(am_cc, "COLLIDE_BACK_GATE_CANOPY", col, tri_limit=3000))

    am_cr = ArchMesh("DECOR_BACK_GATE_CANOPY", ())
    # Slim 0.22 m chamfered steel channel fascia + standing-seam roof deck (Z = 4.05..4.36)
    am_cr.solid((-12.4, 72.65, 4.05), (13.4, 76.35, 4.27), dark, bevel=0.010, tile=3.0)
    am_cr.solid((-12.32, 72.73, 4.27), (13.32, 76.27, 4.35), mats["roof_dark"], bevel=0.008, tile=3.5)
    # Raised standing-seam ribs every ~1.0 m
    sx_r = -12.0
    while sx_r <= 13.0 + 1e-4:
        am_cr.solid((sx_r - 0.018, 72.75, 4.345), (sx_r + 0.018, 76.25, 4.385), dark, bevel=0.004)
        sx_r += 1.0
    # Transverse dark purlins every 1.5 m on underside
    px_r = -11.5
    while px_r <= 12.5 + 1e-4:
        am_cr.solid((px_r - 0.04, 72.75, 3.99), (px_r + 0.04, 76.25, 4.055), dark, bevel=0.004)
        px_r += 1.5
    # 5 recessed circular warm LED soffit downlights (Ø 0.16 m)
    for lx_c in (-8.5, -2.5, 3.5, 9.5, 0.5):
        am_cr.cylinder((lx_c, CANOPY_Y, 4.036), (lx_c, CANOPY_Y, 4.055), 0.082, 0.086, dark, segments=12, cap=True, smooth=True)
        am_cr.cylinder((lx_c, CANOPY_Y, 4.034), (lx_c, CANOPY_Y, 4.042), 0.060, 0.060, led_w, segments=12, cap=True, smooth=False)
    objs.append(_finish_obj(am_cr, "DECOR_BACK_GATE_CANOPY", col, tri_limit=3000))

    kit.assertions["turnstile_count"] = len(TURNSTILE_XS)
    kit.assertions["xgate_bays"] = XGATE_BAY_COUNT
    kit.assertions["bollard_count"] = len(BOLLARD_POS)
    return objs


# ---------------------------------------------------------------------------
# Round 2 W1-B bridge geometry helpers
# ---------------------------------------------------------------------------

def _add_sloped_prism(
    am: ArchMesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z00: float,
    z10: float,
    z11: float,
    z01: float,
    thickness: float,
    mat,
    tile: float = 2.0,
) -> list[bmesh.types.BMFace]:
    """Closed 12-tri prism with per-corner top heights and vertical thickness downward."""
    pts_top = [(x0, y0, z00), (x1, y0, z10), (x1, y1, z11), (x0, y1, z01)]
    pts_bot = [(x, y, z - thickness) for (x, y, z) in pts_top]
    t = [am.bm.verts.new(p) for p in pts_top]
    b = [am.bm.verts.new(p) for p in pts_bot]
    idx = am._mi(mat)
    faces = [
        am._make_face([t[0], t[1], t[2], t[3]], idx, smooth=False),
        am._make_face([b[3], b[2], b[1], b[0]], idx, smooth=False),
        am._make_face([b[0], b[1], t[1], t[0]], idx, smooth=False),
        am._make_face([b[1], b[2], t[2], t[1]], idx, smooth=False),
        am._make_face([b[2], b[3], t[3], t[2]], idx, smooth=False),
        am._make_face([b[3], b[0], t[0], t[3]], idx, smooth=False),
    ]
    am.bm.normal_update()
    am._box_uv_faces(faces, tile)
    return faces


def _add_plain_box(
    am: ArchMesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    mat,
    tile: float = 2.0,
) -> list[bmesh.types.BMFace]:
    return _add_sloped_prism(am, x0, x1, y0, y1, z1, z1, z1, z1, z1 - z0, mat, tile)


def _add_bridge_edge_box(
    am: ArchMesh,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    half_w: float,
    dz0: float,
    dz1: float,
    mat,
    tile: float = 1.0,
) -> None:
    """Axis-aligned rail element following the deck elevation from p0 to p1 (deck Z)."""
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    thick = dz1 - dz0
    if thick <= 1e-5:
        return
    if abs(x1 - x0) >= abs(y1 - y0):
        if x0 > x1:
            x0, x1 = x1, x0
            z0, z1 = z1, z0
        yc = 0.5 * (y0 + y1)
        _add_sloped_prism(
            am, x0, x1, yc - half_w, yc + half_w,
            z0 + dz1, z1 + dz1, z1 + dz1, z0 + dz1, thick, mat, tile,
        )
    else:
        if y0 > y1:
            y0, y1 = y1, y0
            z0, z1 = z1, z0
        xc = 0.5 * (x0 + x1)
        _add_sloped_prism(
            am, xc - half_w, xc + half_w, y0, y1,
            z0 + dz1, z0 + dz1, z1 + dz1, z1 + dz1, thick, mat, tile,
        )


def _add_junction_door(
    am: ArchMesh,
    mats: dict,
    axis: str,
    plane: float,
    center: float,
    half_total: float,
    deck_z: float,
    side_mat,
) -> None:
    """Closed 2.40 x 2.70 glass/metal junction door + solid side infill at a bridge end."""
    frame_m = mats["metal_dark"]
    glass_m = mats["glass_rail"]
    steel_m = mats["int_steel"]
    z0 = deck_z
    z1 = deck_z + BRIDGE_DOOR_H
    door_half = BRIDGE_DOOR_W * 0.5

    def box(u0: float, u1: float, half_v: float, za: float, zb: float, mat, tile: float = 1.6) -> None:
        if axis == "y":
            _add_plain_box(am, center + u0, center + u1, plane - half_v, plane + half_v, za, zb, mat, tile)
        else:
            _add_plain_box(am, plane - half_v, plane + half_v, center + u0, center + u1, za, zb, mat, tile)

    # Solid side infill panels outside the 2.40 m clear door opening
    if half_total > door_half + 1e-3:
        box(-half_total, -door_half, 0.08, z0, z1, side_mat, 2.2)
        box(door_half, half_total, 0.08, z0, z1, side_mat, 2.2)
    # Frame: jambs, head, sill, center meeting stile
    box(-door_half, -door_half + 0.08, 0.055, z0, z1, frame_m)
    box(door_half - 0.08, door_half, 0.055, z0, z1, frame_m)
    box(-door_half, door_half, 0.06, z1 - 0.08, z1, frame_m)
    box(-door_half + 0.08, door_half - 0.08, 0.07, z0, z0 + 0.12, frame_m)
    box(-0.04, 0.04, 0.055, z0, z1, frame_m)
    # Two closed glass leaves as solid slabs -> watertight anti-passthrough collider
    box(-door_half + 0.08, -0.04, 0.022, z0 + 0.12, z1 - 0.08, glass_m, 1.2)
    box(0.04, door_half - 0.08, 0.022, z0 + 0.12, z1 - 0.08, glass_m, 1.2)
    # Brushed stainless pull handles
    box(-0.14, -0.10, 0.085, z0 + 0.90, z0 + 1.45, steel_m)
    box(0.10, 0.14, 0.085, z0 + 0.90, z0 + 1.45, steel_m)


# ---------------------------------------------------------------------------
# B. East Red-Brick Pergola Corridor (build_east_spine)
# ---------------------------------------------------------------------------

def build_east_spine(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    asset_lib,
    kit: BackGateCorridorKit,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mats = ensure_module3_materials(mats)
    brick, brick_d = mats["brick_warm"], mats["brick_dark"]
    stone, conc = mats["stone_light"], mats["concrete_dark"]
    dark, blue, white = mats["metal_dark"], mats["showcase_blue"], mats["metal_white"]
    steel = mats["int_steel"]
    rail_steel = mats["corridor_rail_steel"]
    glass = mats["glass_rail"]

    am_pcol = ArchMesh("COLLIDE_PERGOLA_PILLARS", ())
    am_roof = ArchMesh("DECOR_PERGOLA_ROOF", ())
    am_rails = ArchMesh("DECOR_BRIDGE_RAILS", ())
    am_guard = ArchMesh("COLLIDE_PROXY_BRIDGE_GUARD", ())
    am_branch_guard = ArchMesh("COLLIDE_PROXY_BRIDGE_BRANCH_GUARD", ())
    am_doors = ArchMesh("COLLIDE_BRIDGE_EAST", ())
    am_gbridge = ArchMesh("GROUND_BRIDGE_EAST", ())
    am_gbranch = ArchMesh("GROUND_BRIDGE_BRANCHES", ())
    rafter_insts: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    tie_insts: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []

    pillar_count = 0
    for _seg_id, py_stations, _ry0, _ry1 in SPINE_SEGMENTS:
        # 40 chamfered red-brick pillars + granite plinth collars + QR patrol badges.
        # Column tops rise seamlessly to the local bridge beam bottom H(Y) - 0.65.
        for py in py_stations:
            col_top = bridge_deck_h(py) - BRIDGE_BEAM_DROP
            for px, face_sgn in ((SPINE_X_WEST, -1.0), (SPINE_X_EAST, 1.0)):
                _add_oct_pillar(am_pcol, px, py, -0.01, 0.24, 0.31, 0.012, conc, tile=2.2)
                _add_tapered_prism(am_pcol, px, py, 0.24, 0.28, 0.31, 0.26, 0.012, conc, tile=2.2)
                _add_oct_pillar(am_pcol, px, py, 0.28, col_top, 0.25, 0.014, brick, tile=2.2)
                # Small blue-white QR badge (0.13 x 0.012 x 0.09 m) at Z = 2.15 m
                bx_q = px + face_sgn * 0.256
                _add_plain_box(am_pcol, bx_q - 0.006, bx_q + 0.006, py - 0.065, py + 0.065, 2.105, 2.195, blue, 1.0)
                bx_w = bx_q + face_sgn * 0.007
                _add_plain_box(am_pcol, bx_w - 0.003, bx_w + 0.003, py - 0.028, py + 0.028, 2.118, 2.182, white, 1.0)
                pillar_count += 1
            # Station tie beam with circular recessed warm LED downlight under beam bottom
            tie_insts.append(((SPINE_X_CENTER, py, col_top), (0.0, 0.0, 0.0)))

    # Continuous main bridge deck slab (H-0.20..H) + longitudinal brick beams (H-0.65..H-0.20)
    main_spans = (
        (BRIDGE_Y0, BRIDGE_SLOPE_SPLIT_S),
        (BRIDGE_SLOPE_SPLIT_S, BRIDGE_SLOPE_SPLIT_N),
        (BRIDGE_SLOPE_SPLIT_N, BRIDGE_Y1),
    )
    for ya, yb in main_spans:
        ha, hb = bridge_deck_h(ya), bridge_deck_h(yb)
        _add_sloped_prism(
            am_roof, BRIDGE_X0, BRIDGE_X1, ya, yb,
            ha, ha, hb, hb, BRIDGE_SLAB_T, stone, tile=2.6,
        )
        for bx in (SPINE_X_WEST, SPINE_X_EAST):
            _add_sloped_prism(
                am_roof, bx - 0.28, bx + 0.28, ya, yb,
                ha - 0.20, ha - 0.20, hb - 0.20, hb - 0.20,
                BRIDGE_BEAM_DROP - 0.20, brick, tile=2.2,
            )
        # Recessed white linear LED strip just under the dense red-brown grille
        _add_sloped_prism(
            am_roof, SPINE_X_CENTER - 0.035, SPINE_X_CENTER + 0.035, ya + 0.02, yb - 0.02,
            ha - 0.575, ha - 0.575, hb - 0.575, hb - 0.575, 0.03, mats["int_led_panel"], tile=1.0,
        )
        # Walkable top-surface probe quad only (no underside) slightly proud of slab top
        e = BRIDGE_GROUND_EPS
        am_gbridge.quad(
            (BRIDGE_X0, ya, ha + e), (BRIDGE_X1, ya, ha + e),
            (BRIDGE_X1, yb, hb + e), (BRIDGE_X0, yb, hb + e), mats["paving_courtyard"],
        )

    # 4 west teaching-wing branches (X 70.00..72.50, flat Z = 4.270) + top probes
    for ya, yb in BRIDGE_WEST_BRANCH_SPANS:
        h = BRIDGE_FLAT_H
        _add_sloped_prism(
            am_roof, BRIDGE_WEST_X0, BRIDGE_X0, ya, yb,
            h, h, h, h, BRIDGE_SLAB_T, stone, tile=2.6,
        )
        for by in (ya + 0.28, yb - 0.28):
            _add_plain_box(
                am_roof, BRIDGE_WEST_X0, BRIDGE_X0, by - 0.28, by + 0.28,
                h - BRIDGE_BEAM_DROP, h - 0.20, brick, 2.2,
            )
        e = BRIDGE_GROUND_EPS
        am_gbranch.quad(
            (BRIDGE_WEST_X0, ya, h + e), (BRIDGE_X0, ya, h + e),
            (BRIDGE_X0, yb, h + e), (BRIDGE_WEST_X0, yb, h + e), mats["paving_courtyard"],
        )

    # 2 east E_HALL branches (X 76.70..80.00, sloped 4.270 -> 4.150) + top probes + closed doors
    for ya, yb in BRIDGE_EAST_BRANCH_SPANS:
        h0, h1 = BRIDGE_FLAT_H, BRIDGE_EAST_LOW_H
        _add_sloped_prism(
            am_roof, BRIDGE_X1, BRIDGE_EAST_X1, ya, yb,
            h0, h1, h1, h0, BRIDGE_SLAB_T, stone, tile=2.6,
        )
        for by in (ya + 0.28, yb - 0.28):
            _add_sloped_prism(
                am_roof, BRIDGE_X1, BRIDGE_EAST_X1, by - 0.28, by + 0.28,
                h0 - 0.20, h1 - 0.20, h1 - 0.20, h0 - 0.20,
                BRIDGE_BEAM_DROP - 0.20, brick, tile=2.2,
            )
        e = BRIDGE_GROUND_EPS
        am_gbranch.quad(
            (BRIDGE_X1, ya, h0 + e), (BRIDGE_EAST_X1, ya, h1 + e),
            (BRIDGE_EAST_X1, yb, h1 + e), (BRIDGE_X1, yb, h0 + e), mats["paving_courtyard"],
        )
        _add_junction_door(
            am_doors, mats, "x", BRIDGE_EAST_X1 - 0.06, 0.5 * (ya + yb),
            0.5 * (yb - ya), h1, brick_d,
        )

    # Closed junction doors at 1# (Y=-54, Z=5.300) and 6# (Y=64.5, Z=3.550) bridge ends
    _add_junction_door(
        am_doors, mats, "y", BRIDGE_Y0 + 0.06, SPINE_X_CENTER,
        0.5 * (BRIDGE_X1 - BRIDGE_X0), BRIDGE_SOUTH_H, brick,
    )
    _add_junction_door(
        am_doors, mats, "y", BRIDGE_Y1 - 0.06, SPINE_X_CENTER,
        0.5 * (BRIDGE_X1 - BRIDGE_X0), BRIDGE_NORTH_H, brick,
    )

    # 1.15 m glass guardrails + continuous hidden anti-fall proxy along the union perimeter only
    rail_runs: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []

    def _main_edge_runs(x_edge: float) -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
        gaps = sorted(BRIDGE_WEST_BRANCH_SPANS if abs(x_edge - BRIDGE_X0) < 1e-6 else BRIDGE_EAST_BRANCH_SPANS)
        intervals: list[tuple[float, float]] = []
        cur = BRIDGE_Y0
        for ya, yb in gaps:
            if ya > cur + 1e-6:
                intervals.append((cur, ya))
            cur = max(cur, yb)
        if cur < BRIDGE_Y1 - 1e-6:
            intervals.append((cur, BRIDGE_Y1))
        # Split at H(Y) slope kinks so every rail/proxy run follows deck elevation exactly.
        cuts = (BRIDGE_SLOPE_SPLIT_S, BRIDGE_SLOPE_SPLIT_N)
        runs: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        for a, b in intervals:
            pts = [a] + [c for c in cuts if a + 1e-6 < c < b - 1e-6] + [b]
            for i in range(len(pts) - 1):
                ya, yb = pts[i], pts[i + 1]
                runs.append(((x_edge, ya, bridge_deck_h(ya)), (x_edge, yb, bridge_deck_h(yb))))
        return runs

    main_rail_runs = _main_edge_runs(BRIDGE_X0) + _main_edge_runs(BRIDGE_X1)
    branch_rail_runs: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    for ya, yb in BRIDGE_WEST_BRANCH_SPANS:
        branch_rail_runs.append(((BRIDGE_WEST_X0, ya, BRIDGE_FLAT_H), (BRIDGE_X0, ya, BRIDGE_FLAT_H)))
        branch_rail_runs.append(((BRIDGE_WEST_X0, yb, BRIDGE_FLAT_H), (BRIDGE_X0, yb, BRIDGE_FLAT_H)))
    for ya, yb in BRIDGE_EAST_BRANCH_SPANS:
        branch_rail_runs.append(((BRIDGE_X1, ya, BRIDGE_FLAT_H), (BRIDGE_EAST_X1, ya, BRIDGE_EAST_LOW_H)))
        branch_rail_runs.append(((BRIDGE_X1, yb, BRIDGE_FLAT_H), (BRIDGE_EAST_X1, yb, BRIDGE_EAST_LOW_H)))
    rail_runs = main_rail_runs + branch_rail_runs
    for p0, p1 in rail_runs:
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        # Continuous hidden anti-fall guard proxy (1.15 m tall from deck top).
        # Main bridge edges live in COLLIDE_PROXY_BRIDGE_GUARD (bounds audited to the
        # main X72.50..76.70 corridor); branch side edges get their own hidden proxy mesh.
        _add_bridge_edge_box(
            am_guard if (p0, p1) in main_rail_runs else am_branch_guard,
            p0, p1, 0.05, 0.0, BRIDGE_RAIL_H, conc, tile=2.0,
        )
        # Bottom shoe, glass panel (to 1.08 m) and brushed stainless top rail (to 1.15 m)
        _add_bridge_edge_box(am_rails, p0, p1, 0.032, 0.0, 0.06, rail_steel, tile=1.0)
        _add_bridge_edge_box(am_rails, p0, p1, 0.012, 0.06, 1.08, glass, tile=2.0)
        _add_bridge_edge_box(am_rails, p0, p1, 0.030, 1.08, BRIDGE_RAIL_H, steel, tile=1.0)
        # Vertical stainless posts every <= 2.8 m including both ends
        length = math.hypot(x1 - x0, y1 - y0)
        n_post = max(1, int(math.ceil(length / 2.8)))
        for k in range(n_post + 1):
            t = k / n_post
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t
            pz = z0 + (z1 - z0) * t
            _add_plain_box(
                am_rails, px - 0.03, px + 0.03, py - 0.03, py + 0.03,
                pz, pz + BRIDGE_RAIL_H, steel, 1.0,
            )

    # Overhead red-brown grille rafters at 0.30 m pitch, bottom at H(Y) - 0.70 (continuous)
    total_len = BRIDGE_Y1 - BRIDGE_Y0
    n_raf = max(12, int(round(total_len / 0.30)))
    for k in range(n_raf):
        ry = BRIDGE_Y0 + (k + 0.5) * (total_len / n_raf)
        rafter_insts.append(((SPINE_X_CENTER, ry, bridge_deck_h(ry) - BRIDGE_GRID_DROP), (0.0, 0.0, 0.0)))

    objs.append(_finish_obj(am_pcol, "COLLIDE_PERGOLA_PILLARS", col, tri_limit=12000))
    objs.append(_finish_obj(am_roof, "DECOR_PERGOLA_ROOF", col, tri_limit=6000))
    objs.append(_finish_obj(am_rails, "DECOR_BRIDGE_RAILS", col, tri_limit=5000))
    objs.append(_finish_obj(am_guard, "COLLIDE_PROXY_BRIDGE_GUARD", col, tri_limit=900))
    objs.append(_finish_obj(am_branch_guard, "COLLIDE_PROXY_BRIDGE_BRANCH_GUARD", col, tri_limit=600))
    objs.append(_finish_obj(am_doors, "COLLIDE_BRIDGE_EAST", col, tri_limit=2000))
    objs.append(_finish_obj(am_gbridge, "GROUND_BRIDGE_EAST", col, tri_limit=32))
    objs.append(_finish_obj(am_gbranch, "GROUND_BRIDGE_BRANCHES", col, tri_limit=32))

    rafter_mesh = kit.master("PERGOLA_RAFTER", _make_pergola_rafter_mesh)
    kit.place_grouped("INST_ARCH_PERGOLA_RAFTER", rafter_mesh, col, rafter_insts)

    tie_mesh = kit.master("PERGOLA_TIE", _make_pergola_tie_mesh)
    kit.place_grouped("INST_ARCH_PERGOLA_TIE", tie_mesh, col, tie_insts)

    # Unified Z = 0.020 ground-level paving seam (X 72.50..79.20, Y -54..64.50)
    mb_seam = MeshBuilder("GROUND_EAST_CORRIDOR_SEAM", col, [mats["paving_courtyard"]])
    mb_seam.add_box_bounds(SEAM_X0, SEAM_X1, SEAM_Y0, SEAM_Y1, -0.04, SEAM_Z, mats["paving_courtyard"], 4.5)
    objs.append(mb_seam.build())

    kit.assertions["pergola_pillars"] = pillar_count
    kit.assertions["pergola_rafters"] = len(rafter_insts)
    kit.assertions["pergola_ties"] = len(tie_insts)
    kit.assertions["bridge_rail_runs"] = len(rail_runs)
    return objs


# ---------------------------------------------------------------------------
# C. Outdoor Art Exhibition Easels & E_HALL West Layered Edge (build_exhibition)
# ---------------------------------------------------------------------------

def build_exhibition(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    asset_lib,
    kit: BackGateCorridorKit,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mats = ensure_module3_materials(mats)
    stone, brick = mats["stone_light"], mats["brick_warm"]
    rail_m = mats["corridor_rail_steel"]

    # 1) 4 tapered natural-pine A-frame easels (X = 77.82, Y = [11.4, 14.2, 16.4, 22.3], facing -X)
    easel_a = kit.master("EASEL_A", lambda m: _make_easel_mesh(m, "art_painting_a", "ARCH_EASEL_A"))
    easel_b = kit.master("EASEL_B", lambda m: _make_easel_mesh(m, "art_painting_b", "ARCH_EASEL_B"))
    inst_a, inst_b = [], []
    for ei, ey in enumerate(EASEL_YS):
        if ei % 2 == 0:
            inst_a.append(((EASEL_X, ey, SEAM_Z), (0.0, 0.0, 0.0)))
        else:
            inst_b.append(((EASEL_X, ey, SEAM_Z), (0.0, 0.0, 0.0)))
        objs.append(_make_proxy(
            f"COLLIDE_PROXY_CORRIDOR_EASEL_{ei}",
            (EASEL_X - 0.14, ey - 0.34, SEAM_Z),
            (EASEL_X + 0.42, ey + 0.34, SEAM_Z + 1.61),
            mats, col,
        ))
    if inst_a:
        kit.place_grouped("INST_ARCH_EASEL_A", easel_a, col, inst_a)
    if inst_b:
        kit.place_grouped("INST_ARCH_EASEL_B", easel_b, col, inst_b)

    # 2) E_HALL West Layered Edge (Y = -5.0..43.0) with 3.0 m open door breaks
    am_edge = ArchMesh("DECOR_CORRIDOR_EHALL_EDGE", ())
    picket_insts: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    hrng = random.Random(3042)
    hedge_count = 0
    for y0, y1 in EHALL_EDGE_RUNS:
        # Chamfered pale-granite path curb (X = 78.55..78.70, Z = 0.016..0.15; embedded in 0.020 seam)
        am_edge.solid((78.55, y0, 0.016), (78.70, y1, 0.15), stone, bevel=0.010, tile=2.4)
        # Low lawn strip (X = 78.70..79.55, Z = 0.016..0.11)
        am_edge.solid((78.70, y0, 0.016), (79.55, y1, 0.11), mats["lawn"], bevel=0.008, tile=4.0)
        # 0.28 m beveled red-brick plinth curb (X = 79.55..79.75, Z = 0.016..0.28)
        am_edge.solid((79.55, y0, 0.016), (79.75, y1, 0.28), brick, bevel=0.010, tile=2.2)

        # Cool slate-grey tubular steel picket guardrail (X = 79.65, Z = 0.28..1.32)
        am_edge.solid((79.622, y0, 1.275), (79.678, y1, 1.325), rail_m, bevel=0.005)
        am_edge.solid((79.622, y0, 0.355), (79.678, y1, 0.405), rail_m, bevel=0.005)
        # Posts every ~2.4 m + end posts
        span = y1 - y0
        n_posts = max(2, int(round(span / 2.4)) + 1)
        for pi in range(n_posts):
            py = y0 + (pi / (n_posts - 1)) * span
            am_edge.solid((79.622, py - 0.024, 0.28), (79.678, py + 0.024, 1.32), rail_m, bevel=0.004)
        # Tight ~0.15 m pitch vertical pickets via shared GPU instancing
        n_pck = max(2, int(round(span / 0.15)))
        step_p = span / n_pck
        for kp in range(1, n_pck):
            py_k = y0 + kp * step_p
            # Skip right on post centres to avoid redundant overlapping pickets
            if any(abs(py_k - (y0 + (pi / (n_posts - 1)) * span)) < 0.04 for pi in range(n_posts)):
                continue
            picket_insts.append(((79.65, py_k, 0.0), (0.0, 0.0, 0.0)))

        # Dense continuous trimmed CC0 boxwood hedge (2 staggered overlapping rows, ~0.62-0.70 m tall)
        # Kept strictly inside [y0 + 0.34, y1 - 0.34] so 3.0 m door breaks remain 100% open & clean!
        for row_idx, hx_base in enumerate((78.96, 79.31)):
            hy = y0 + 0.36 + (0.22 if row_idx == 1 else 0.0)
            while hy <= y1 - 0.36 + 1e-4:
                aid = "shrub_01" if ((hedge_count + row_idx) % 2 == 0) else "shrub_02"
                sc_h = hrng.uniform(0.72, 0.82)
                placed = asset_lib.place_cc0(
                    aid,
                    (hx_base + hrng.uniform(-0.04, 0.04), hy, 0.07),
                    col,
                    variant="green",
                    yaw=hrng.uniform(0.0, math.pi * 2.0),
                    scale=sc_h,
                    tag="INST",
                )
                if placed is not None:
                    hedge_count += 1
                hy += 0.45

    objs.append(_finish_obj(am_edge, "DECOR_CORRIDOR_EHALL_EDGE", col, tri_limit=6000))
    if picket_insts:
        picket_mesh = kit.master("PERGOLA_PICKET", _make_corridor_picket_mesh)
        kit.place_grouped("INST_ARCH_PERGOLA_PICKET", picket_mesh, col, picket_insts)
    kit.assertions["easel_count"] = len(EASEL_YS)
    kit.assertions["ehall_hedge_count"] = hedge_count
    kit.assertions["ehall_picket_count"] = len(picket_insts)
    return objs
