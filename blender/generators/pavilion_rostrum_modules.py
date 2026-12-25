"""V2 Stage 2 Module 4 — Deer Garden Pavilion, Gull-Wing Rostrum Canopy, Bleachers & Flagpole Dais.

Authoritative scope:
    * Deer Garden Pavilion (``build_deer_garden_pavilion``):
      - Single-tier pale-granite plinth ``GROUND_DEER_PAVILION`` at (91.2, -28.0), 4.65 x 4.65 x 0.18 m.
      - 4 square ashlar granite piers with lower stepped collars, 3 horizontal V-grooves,
        steel shadow plates & recessed dark-timber neck posts (``COLLIDE_PAVILION_COLUMNS``).
      - Built-in pale-granite benches on West & East flanks ONLY (South & North 100% open).
      - Recessed ``鹿苑`` plaque with 3D beveled gold calligraphy & vertical couplet boards
        (``DECOR_PAVILION_SIGNAGE``).
      - 24.5 deg 4-way hipped overlapping dark-cedar wood-slat roof (22 courses/slope, mitered hips,
        NO gold finial, NO oversized corner ridge bars) inside ``DECOR_DEER_PAVILION_CANOPY`` +
        40 instanced exposed radial timber rafters (``INST_ARCH_PAVILION_RAFTER``).
      - Continuous curved 1.45 m granite walkway ribbon ``GROUND_DEER_PATH``, 8 dark-slate
        stepping stones, damp slate boulders, 2 instanced stone lanterns, CC0 park bench, and
        4 sculpted tangerine-orange sika deer (preserving ``custom-models.json`` ``deer`` override
        slot with rollback).
    * Gull-Wing / Twin-Bay Fan-Truss Rostrum Canopy, Stairs & Bleachers (``build_gullwing_rostrum``):
      - Red-brick podium with 4 real 160 mm recessed awning window bays, chamfered terrace slab
        ``GROUND_ROSTRUM_DECK``, framed ``mat_rostrum_led`` cabinet.
      - Frameless glass guardrail wrapping ALL 4 terrace edges (leaving clear >= 1.25 m stair
        landing gates on West back) with instanced brushed-stainless stanchions & spider clamps.
      - Draped crimson red-velvet conference desk, south host lectern, 6 instanced cushioned chairs.
      - Smooth lofted twin-bay doubly-curved PVDF tensile membrane (``DECOR_ROSTRUM_CANOPY_ROOF``)
        with wingtip droop, 3+3 pin-hinge deck columns (``COLLIDE_ROSTRUM_COLUMNS``), curved
        paired-chord steel truss arches, east triangular space-truss, tension tie-rods, 4 soffit
        downlights, 2 hanging PA boxes & CC0 CCTV camera.
      - 18-step walkable flanking concrete stairs (``GROUND_ROSTRUM_STAIRS``) + brick cheek walls +
        welded inclined handrails; apron-seated twin-pole PA speaker towers flanking OUTSIDE stairs.
      - 6-tier walkable multi-tone painted concrete bleachers (``GROUND_ROSTRUM_TIERS``, riser 0.34 m,
        rear concourse extended to X=-101.60), rear fence (``INST_ARCH_ROSTRUM_RAIL``), framed
        ``bleacher_banner`` & parked 5-a-side mini-goals.
    * Flagpole Ceremonial Platform (``build_flagpole_plaza``):
      - Walkable 3-level pale-granite dais ``GROUND_FLAG_PLATFORM`` (risers 0.225 / 0.225 / 0.28 m).
      - Winged white ceremonial parapet with 6 recessed relief bays & 4 non-clipping corner bollards.
      - 3 tapered stainless flagpoles strictly locked to ``livingWorld.ts`` ``polePos``
        ([14.73, 16.43, 14.73]), shaft tops [14.85, 16.55, 14.85], finial orbs [14.97, 16.67, 14.97].

Zero new image textures: reuses existing PBR materials in ``mats`` plus small solid-color PBR
additions.  ``mat_rostrum_led`` and ``mat_lamp_glow`` names are strictly preserved.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Callable, Sequence

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from .arch_profiles import ArchMesh
from .backgate_corridor_modules import ensure_module3_materials
from .common import create_empty, mesh_triangle_count, place_instance


# ---------------------------------------------------------------------------
# Locked constants
# ---------------------------------------------------------------------------

PAVILION_CX, PAVILION_CY = 91.2, -28.0
DEER_GARDEN_CX, DEER_GARDEN_CY = 90.0, -32.0

ROSTRUM_CX, ROSTRUM_CY = -96.5, -12.0
ROSTRUM_PODIUM_X0, ROSTRUM_PODIUM_X1 = -99.75, -93.25
ROSTRUM_PODIUM_Y0, ROSTRUM_PODIUM_Y1 = -21.00, -3.00
ROSTRUM_PODIUM_H = 3.20
ROSTRUM_DECK_H = 3.44  # local above terrace_z

FLAG_CX, FLAG_CY = -59.0, -52.5
FLAG_POLE_XS = (-61.8, -59.0, -56.2)
FLAG_POLE_TOP_Z = (14.85, 16.55, 14.85)  # world Z
FLAG_HOIST_Z = (14.73, 16.43, 14.73)     # matches livingWorld.ts polePos[2]
FLAG_ORB_Z = (14.97, 16.67, 14.97)       # r = 0.13 m
FLAG_BOLLARD_COORDS = (
    (-63.65, -54.05),
    (-54.35, -54.05),
    (-63.65, -50.95),
    (-54.35, -50.95),
)


# ---------------------------------------------------------------------------
# Solid-only PBR materials (zero new image files)
# ---------------------------------------------------------------------------

def ensure_module4_materials(mats: dict) -> dict:
    from .materials import make_solid_mat

    ensure_module3_materials(mats)
    additions = {
        # V3 P1-5: desaturated warm matte tangerine (was glaring fluorescent orange plastic).
        "deer_tangerine": ("mat_deer_tangerine", (0.48, 0.115, 0.025), 0.58, 0.0),
        "deer_shin_charcoal": ("mat_deer_shin_charcoal", (0.042, 0.045, 0.050), 0.52, 0.0),
        "deer_cream": ("mat_deer_cream", (0.88, 0.84, 0.76), 0.46, 0.0),
        "deer_antler": ("mat_deer_antler", (0.48, 0.36, 0.24), 0.62, 0.0),
        "deer_rock_slate": ("mat_deer_rock_slate", (0.108, 0.118, 0.127), 0.72, 0.0),
        "slate_step": ("mat_slate_step", (0.095, 0.105, 0.118), 0.78, 0.0),
        "rock_damp_slate": ("mat_rock_damp_slate", (0.11, 0.12, 0.13), 0.62, 0.0),
        "bleacher_olive": ("mat_bleacher_olive", (0.036, 0.072, 0.040), 0.68, 0.0),
        "bleacher_burgundy": ("mat_bleacher_burgundy", (0.18, 0.020, 0.022), 0.68, 0.0),
        # V3 A5: brighten the hexagonal pavilion cedar so the roof no longer reads as dead black.
        "pavilion_cedar": ("mat_pavilion_cedar", (0.11, 0.055, 0.036), 0.74, 0.0),
        "pavilion_cedar_alt": ("mat_pavilion_cedar_alt", (0.052, 0.025, 0.017), 0.76, 0.0),
        "pavilion_timber_dark": ("mat_pavilion_timber_dark", (0.042, 0.020, 0.014), 0.68, 0.0),
        "stainless_brushed": ("mat_stainless_brushed", (0.76, 0.78, 0.80), 0.24, 0.88),
        "bronze_brass": ("mat_bronze_brass", (0.72, 0.54, 0.22), 0.30, 0.84),
        "pa_cabinet_black": ("mat_pa_cabinet_black", (0.016, 0.018, 0.021), 0.58, 0.0),
        "pa_grille_dark": ("mat_pa_grille_dark", (0.005, 0.006, 0.008), 0.92, 0.0),
        "pa_cone": ("mat_pa_cone", (0.026, 0.028, 0.032), 0.52, 0.10),
    }
    for key, (mname, col, rough, metal) in additions.items():
        if key not in mats:
            mats[key] = make_solid_mat(mname, col, roughness=rough, metallic=metal)
    # Dedicated deep royal-crimson velvet for the rostrum desk/skirts (never mutates shared int_velvet_red).
    if "rostrum_velvet_red" not in mats:
        velvet = make_solid_mat("mat_rostrum_velvet_red", (0.209, 0.0069, 0.0116), roughness=0.88, metallic=0.0)
        bsdf = next((n for n in velvet.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if velvet.node_tree else None
        if bsdf is not None:
            for spec_name in ("Specular IOR Level", "Specular"):
                spec_inp = bsdf.inputs.get(spec_name)
                if spec_inp is not None:
                    spec_inp.default_value = 0.18
                    break
        mats["rostrum_velvet_red"] = velvet
    # Clear frameless low-iron glass for the rostrum guardrail (avoids milky double-face white-out over the crimson desk).
    if "rostrum_glass_rail" not in mats:
        mats["rostrum_glass_rail"] = make_solid_mat(
            "mat_rostrum_glass_rail", (0.14, 0.20, 0.24), roughness=0.030, metallic=0.0, alpha=0.060,
        )
    return mats


# ---------------------------------------------------------------------------
# Kit & shared helpers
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


def _add_rotated_box(
    am: ArchMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    rot_euler: tuple[float, float, float],
    mat,
    bevel: float = 0.004,
    tile: float = 1.0,
) -> None:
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


def _add_uv_sphere(
    am: ArchMesh,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    mat,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    seg_u: int = 12,
    seg_v: int = 8,
) -> None:
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    m = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((rx, ry, rz, 1.0))
    )
    res = bmesh.ops.create_uvsphere(am.bm, u_segments=int(seg_u), v_segments=int(seg_v), radius=1.0, matrix=m)
    vs = set(res["verts"])
    faces = list({f for v in vs for f in v.link_faces})
    idx = am._mi(mat)
    for f in faces:
        f.material_index = idx
        f.smooth = True
    am.bm.normal_update()
    am._box_uv_faces(faces, 1.0)


def _load_calligraphy_font():
    for cand in (
        r"C:\Windows\Fonts\STXINGKA.TTF",
        r"C:\Windows\Fonts\STKAITI.TTF",
        r"C:\Windows\Fonts\simkai.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
    ):
        try:
            return bpy.data.fonts.load(cand, check_existing=True)
        except Exception:
            continue
    return None


def _append_text_glyphs(
    am: ArchMesh,
    chars: Sequence[tuple[str, tuple[float, float, float]]],
    rot_euler: tuple[float, float, float],
    size: float,
    extrude: float,
    mat,
    col: bpy.types.Collection,
    *,
    bevel_depth: float = 0.002,
    resolution_u: int = 1,
) -> None:
    font = _load_calligraphy_font()
    idx_m = am._mi(mat)
    before = set(am.bm.faces)
    for gi, (ch, loc) in enumerate(chars):
        curve = bpy.data.curves.new(name=f"_tmp_m4_txt_{gi}", type="FONT")
        curve.body = ch
        if font is not None:
            curve.font = font
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = float(size)
        curve.extrude = float(extrude)
        curve.bevel_depth = float(bevel_depth)
        curve.bevel_resolution = 0
        curve.resolution_u = int(resolution_u)
        tmp = bpy.data.objects.new(f"_tmp_m4_txt_{gi}", curve)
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


def _eval_cubic_bezier(p0, p1, p2, p3, t: float) -> tuple[float, float]:
    u = 1.0 - t
    x = u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0]
    y = u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]
    return (x, y)


def _eval_quad_bezier(p0, p1, p2, t: float) -> tuple[float, float]:
    u = 1.0 - t
    x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
    y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
    return (x, y)


class PavilionRostrumKit:
    """Caches Module-4 master meshes and places EXT_mesh_gpu_instancing groups."""

    def __init__(self, mats: dict):
        self.mats = ensure_module4_materials(mats)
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
        instances: Sequence[tuple],
    ) -> bpy.types.Object:
        parent = create_empty(node_name, col, location=(0.0, 0.0, 0.0), size=0.25, empty_display="PLAIN_AXES")
        for idx, inst in enumerate(instances):
            loc, rot = inst[0], inst[1]
            sc = inst[2] if len(inst) > 2 else 1.0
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
        lines = ["[pavilion_rostrum_kit] masters:"]
        for k in sorted(self.master_stats.keys()):
            lines.append(f"  {k}: tris={self.master_stats[k]}")
        lines.append("[pavilion_rostrum_kit] groups:")
        for k in sorted(self.instance_counts.keys()):
            lines.append(f"  {k}: instances={self.instance_counts[k]}")
        for k in sorted(self.assertions.keys()):
            lines.append(f"  assert {k} = {self.assertions[k]}")
        return lines


# ---------------------------------------------------------------------------
# Master mesh builders (EXT_mesh_gpu_instancing)
# ---------------------------------------------------------------------------

def _make_pavilion_rafter_mesh(mats: dict) -> bpy.types.Mesh:
    """Exposed underside timber rafter (local X = 0..2.15 m outward, 50 x 110 mm beveled)."""
    wood = mats["pavilion_timber_dark"]
    am = ArchMesh("ARCH_PAVILION_RAFTER", ())
    am.solid((0.0, -0.025, -0.055), (2.15, 0.025, 0.055), wood, bevel=0.004, tile=1.5)
    return am.finish(tri_limit=80)


def _make_pavilion_lantern_mesh(mats: dict) -> bpy.types.Mesh:
    """Traditional hexagonal stone garden lantern (total H = 1.28 m, seated Z = 0)."""
    rock = mats["rock_damp_slate"]
    stone = mats["stone_light"]
    glow = mats["lamp_glow"]
    am = ArchMesh("ARCH_PAVILION_LANTERN", ())
    am.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, 0.22), 0.28, 0.23, rock, segments=6, cap=True, smooth=False)
    am.cylinder((0.0, 0.0, 0.22), (0.0, 0.0, 0.72), 0.11, 0.095, stone, segments=6, cap=True, smooth=False)
    am.solid((-0.18, -0.18, 0.72), (0.18, 0.18, 0.78), rock, bevel=0.008)
    am.solid((-0.13, -0.13, 0.78), (0.13, 0.13, 1.00), glow, bevel=0.004)
    # 4 slim corner mullions
    for sx in (-0.135, 0.135):
        for sy in (-0.135, 0.135):
            am.solid((sx - 0.018, sy - 0.018, 0.78), (sx + 0.018, sy + 0.018, 1.00), rock, bevel=0.002)
    am.cylinder((0.0, 0.0, 1.00), (0.0, 0.0, 1.20), 0.36, 0.07, rock, segments=6, cap=True, smooth=False)
    am.cylinder((0.0, 0.0, 1.20), (0.0, 0.0, 1.28), 0.055, 0.025, rock, segments=6, cap=True, smooth=True)
    return am.finish(tri_limit=420)


def _make_rostrum_post_mesh(mats: dict) -> bpy.types.Mesh:
    """Brushed-stainless glass guardrail stanchion (50x50 mm, H=1.10 m, bolted flange)."""
    steel = mats["stainless_brushed"]
    dark = mats["metal_dark"]
    am = ArchMesh("ARCH_ROSTRUM_POST", ())
    am.solid((-0.055, -0.055, 0.0), (0.055, 0.055, 0.012), steel, bevel=0.002)
    for bx in (-0.038, 0.038):
        for by in (-0.038, 0.038):
            am.cylinder((bx, by, 0.012), (bx, by, 0.022), 0.007, 0.007, dark, segments=6, cap=True, smooth=False)
    am.solid((-0.025, -0.025, 0.012), (0.025, 0.025, 1.075), steel, bevel=0.004)
    # Two spider clamp collars
    for cz in (0.24, 0.88):
        am.cylinder((0.0, -0.042, cz), (0.0, 0.042, cz), 0.022, 0.022, steel, segments=8, cap=True, smooth=True)
    return am.finish(tri_limit=420)


def _make_rostrum_chair_mesh(mats: dict) -> bpy.types.Mesh:
    """Sculpted dark-frame cushioned terrace chair (local front = +X, seated Z = 0)."""
    dark = mats["metal_dark"]
    cush = mats["rostrum_velvet_red"]
    am = ArchMesh("ARCH_ROSTRUM_CHAIR", ())
    for sx in (-0.21, 0.21):
        for sy in (-0.21, 0.21):
            am.cylinder((sx, sy, 0.0), (sx, sy, 0.44), 0.016, 0.016, dark, segments=6, cap=True, smooth=True)
    am.solid((-0.24, -0.24, 0.43), (0.24, 0.24, 0.49), cush, bevel=0.014, segments=1)
    # Backrest uprights & curved padded back (rear = -X)
    for sy in (-0.20, 0.20):
        am.cylinder((-0.21, sy, 0.44), (-0.26, sy, 0.88), 0.016, 0.014, dark, segments=6, cap=True, smooth=True)
    _add_rotated_box(am, (-0.255, 0.0, 0.72), (0.055, 0.44, 0.34), (0.0, math.radians(-8.0), 0.0), cush, bevel=0.014)
    return am.finish(tri_limit=400)


def _make_rostrum_rail_bay_mesh(mats: dict) -> bpy.types.Mesh:
    """1.40 m wide rear bleacher safety fence bay (local Y = -0.70..+0.70, Z = 0..1.12 m)."""
    dark = mats["metal_dark"]
    am = ArchMesh("ARCH_ROSTRUM_RAIL", ())
    # End posts
    am.solid((-0.025, -0.70, 0.0), (0.025, -0.65, 1.12), dark, bevel=0.003)
    # Top, mid, bottom horizontal rails
    for zr in (0.12, 0.62, 1.09):
        am.solid((-0.022, -0.70, zr - 0.022), (0.022, 0.70, zr + 0.022), dark, bevel=0.003)
    # 7 vertical pickets per 1.40 m bay (0.18 m spacing)
    for k in range(1, 8):
        py = -0.70 + k * (1.40 / 8.0)
        am.cylinder((0.0, py, 0.12), (0.0, py, 1.09), 0.013, 0.013, dark, segments=6, cap=False, smooth=True)
    return am.finish(tri_limit=320)


# ---------------------------------------------------------------------------
# Sculpted tangerine-orange sika deer fallback (4 organic poses)
# ---------------------------------------------------------------------------

def _deer_ellipse_ring(center, u_axis, v_axis, ru: float, rv: float, sides: int) -> list[Vector]:
    c = Vector(center)
    u = Vector(u_axis).normalized()
    v = Vector(v_axis).normalized()
    return [
        c + u * (ru * math.sin(2.0 * math.pi * j / sides)) + v * (rv * math.cos(2.0 * math.pi * j / sides))
        for j in range(sides)
    ]


def _deer_path_rings(centers, radii, sides: int, up_hint=(1.0, 0.0, 0.0)) -> list[list[Vector]]:
    pts = [Vector(c) for c in centers]
    n = len(pts)
    uh0 = Vector(up_hint)
    rings: list[list[Vector]] = []
    for i, (c, (ru, rv)) in enumerate(zip(pts, radii)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        uh = uh0
        if abs(t.dot(uh)) > 0.93:
            uh = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.80 else Vector((0.0, 1.0, 0.0))
        u = (uh - t * uh.dot(t)).normalized()
        v = t.cross(u).normalized()
        rings.append(_deer_ellipse_ring(c, u, v, ru, rv, sides))
    return rings


def _deer_add_loft(
    am: ArchMesh,
    rings_local: Sequence[Sequence[Vector]],
    mat_for_face,
    to_world: Callable[[Vector], Vector],
    *,
    cap_start_mat=None,
    cap_end_mat=None,
    smooth: bool = True,
    uv_tile: float = 1.0,
) -> None:
    """Add a closed, smooth multi-ring organic loft in local deer space."""
    before = set(am.bm.faces)
    n_rings = len(rings_local)
    sides = len(rings_local[0])
    w_rings = [[am.bm.verts.new(to_world(Vector(p))) for p in ring] for ring in rings_local]
    new_faces: list[bmesh.types.BMFace] = []

    def add_face(verts, mat) -> None:
        f = am.bm.faces.new(verts)
        f.material_index = am._mi(mat)
        f.smooth = smooth
        new_faces.append(f)

    for i in range(n_rings - 1):
        for j in range(sides):
            j2 = (j + 1) % sides
            mat = mat_for_face(i, j) if callable(mat_for_face) else mat_for_face
            add_face([w_rings[i][j], w_rings[i][j2], w_rings[i + 1][j2], w_rings[i + 1][j]], mat)
    if cap_start_mat is not None:
        c = sum((Vector(p) for p in rings_local[0]), Vector((0.0, 0.0, 0.0))) / sides
        vc = am.bm.verts.new(to_world(c))
        for j in range(sides):
            add_face([vc, w_rings[0][(j + 1) % sides], w_rings[0][j]], cap_start_mat)
    if cap_end_mat is not None:
        c = sum((Vector(p) for p in rings_local[-1]), Vector((0.0, 0.0, 0.0))) / sides
        vc = am.bm.verts.new(to_world(c))
        for j in range(sides):
            add_face([vc, w_rings[-1][j], w_rings[-1][(j + 1) % sides]], cap_end_mat)
    valid = [f for f in new_faces if f.is_valid]
    am.bm.normal_update()
    bmesh.ops.recalc_face_normals(am.bm, faces=valid)
    for f in valid:
        f.smooth = smooth
    am.bm.normal_update()
    am._box_uv_faces(valid, uv_tile)


def _deer_torso_spec() -> list[tuple[float, float, float, float]]:
    """(x, half-width ry, half-height rz, vertical center offset from body_z)."""
    return [
        (-0.480, 0.055, 0.085, 0.012),
        (-0.445, 0.132, 0.162, 0.024),
        (-0.365, 0.182, 0.202, 0.034),  # muscular rounded rump / haunches
        (-0.265, 0.176, 0.194, 0.020),
        (-0.155, 0.150, 0.172, 0.004),  # slender waist with gentle spine dip
        (-0.035, 0.153, 0.180, 0.002),
        (0.085, 0.164, 0.200, 0.012),
        (0.195, 0.182, 0.226, 0.018),   # deep brisket / chest
        (0.295, 0.178, 0.228, 0.016),
        (0.385, 0.138, 0.186, 0.026),
        (0.448, 0.072, 0.112, 0.038),
    ]


def _deer_torso_eval(x: float, spec) -> tuple[float, float, float]:
    if x <= spec[0][0]:
        return spec[0][1], spec[0][2], spec[0][3]
    if x >= spec[-1][0]:
        return spec[-1][1], spec[-1][2], spec[-1][3]
    for a, b in zip(spec, spec[1:]):
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return (
                a[1] + (b[1] - a[1]) * t,
                a[2] + (b[2] - a[2]) * t,
                a[3] + (b[3] - a[3]) * t,
            )
    return spec[-1][1], spec[-1][2], spec[-1][3]


def _deer_add_flush_spots(am: ArchMesh, spec, body_z: float, to_world, cream) -> None:
    """Irregular small cream sika spots conforming flush to both upper flanks."""
    base = (
        (-0.335, 33.0, 0.031, 7.4), (-0.262, 61.0, 0.037, 8.2), (-0.212, 42.0, 0.025, 6.2),
        (-0.138, 72.0, 0.033, 7.0), (-0.070, 47.0, 0.028, 6.5), (-0.004, 67.0, 0.033, 7.2),
        (0.066, 37.0, 0.025, 6.0), (0.122, 61.0, 0.031, 6.8), (0.196, 71.0, 0.027, 6.4),
        (0.238, 43.0, 0.025, 5.8), (-0.288, 23.0, 0.022, 5.2), (0.022, 21.0, 0.021, 5.2),
    )
    uv = am.uv_layer
    for side in (-1.0, 1.0):
        for idx, (xc, th_deg, ax, bth) in enumerate(base):
            xc_use = xc + 0.008 * math.sin(idx * 2.17 + side * 0.9)
            xc_use = max(spec[0][0] + 0.012, min(spec[-1][0] - 0.012, xc_use))
            th0 = math.radians(th_deg * side)
            ph0 = idx * 1.37 + (0.4 if side > 0 else 2.0)
            pts: list[Vector] = []
            norms: list[Vector] = []
            n_pts = 7
            for k in range(n_pts):
                phi = 2.0 * math.pi * k / n_pts + ph0
                rf = 1.0 + 0.14 * math.sin(3.0 * phi + ph0 * 1.7)
                dx = ax * rf * math.cos(phi)
                dth = math.radians(bth) * rf * math.sin(phi)
                xk = max(spec[0][0] + 0.010, min(spec[-1][0] - 0.010, xc_use + dx))
                thk = th0 + dth
                ry, rz, dz = _deer_torso_eval(xk, spec)
                ny = math.sin(thk) / max(ry, 0.02)
                nz = math.cos(thk) / max(rz, 0.02)
                nl = math.hypot(ny, nz) or 1.0
                nyl, nzl = ny / nl, nz / nl
                off = 0.0036
                pts.append(Vector((xk, ry * math.sin(thk) + off * nyl, body_z + dz + rz * math.cos(thk) + off * nzl)))
                norms.append(Vector((0.0, nyl, nzl)))
            ry0, rz0, dz0 = _deer_torso_eval(xc_use, spec)
            ny0 = math.sin(th0) / max(ry0, 0.02)
            nz0 = math.cos(th0) / max(rz0, 0.02)
            nl0 = math.hypot(ny0, nz0) or 1.0
            n0 = Vector((0.0, ny0 / nl0, nz0 / nl0))
            c_l = Vector((xc_use, ry0 * math.sin(th0) + 0.0050 * n0.y, body_z + dz0 + rz0 * math.cos(th0) + 0.0050 * n0.z))
            vc = am.bm.verts.new(to_world(c_l))
            pv = [am.bm.verts.new(to_world(p)) for p in pts]
            idx_m = am._mi(cream)
            for k in range(n_pts):
                k2 = (k + 1) % n_pts
                ln = (norms[k] + norms[k2] + n0).normalized()
                cross = (pts[k] - c_l).cross(pts[k2] - c_l)
                if cross.dot(ln) < 0.0:
                    f = am.bm.faces.new([vc, pv[k2], pv[k]])
                else:
                    f = am.bm.faces.new([vc, pv[k], pv[k2]])
                f.material_index = idx_m
                f.smooth = True
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv].uv = (co.x, co.y)


def _deer_add_ear(
    am: ArchMesh,
    head_origin: Vector,
    F: Vector,
    U: Vector,
    L: Vector,
    side: float,
    ear_scale: float,
    to_world,
    mats: dict,
) -> None:
    """Closed thin concave leaf-shaped ear shell (orange convex back, tan hollow front)."""
    orange = mats["deer_tangerine"]
    inner_m = mats["deer_antler"]
    e0 = head_origin + F * (-0.030) + L * (side * 0.050) + U * 0.050
    a = (-0.08 * F + side * 0.64 * L + 0.76 * U).normalized()
    n_raw = 0.30 * F + side * 0.86 * L + 0.10 * U
    n_ax = (n_raw - a * n_raw.dot(a)).normalized()
    b_ax = n_ax.cross(a).normalized()
    length = 0.150 * ear_scale
    w_max = 0.054 * ear_scale
    depth = 0.024 * ear_scale
    ts = (0.0, 0.30, 0.62, 1.0)
    ws_rel = (0.26, 1.0, 0.78, 0.02)
    ss = (-1.0, -0.45, 0.45, 1.0)
    outer: list[list[Vector]] = []
    inner: list[list[Vector]] = []
    for t, wf in zip(ts, ws_rel):
        w = w_max * wf
        c_line = e0 + a * (length * t) + n_ax * (0.010 * t * t)
        s_bowl = math.sin(math.pi * t) ** 0.7 if 0.0 < t < 1.0 else 0.0
        row_o: list[Vector] = []
        row_i: list[Vector] = []
        for s in ss:
            bowl = depth * s_bowl * (1.0 - s * s)
            row_o.append(c_line + b_ax * (w * s) - n_ax * (bowl + 0.004 * s_bowl))
            row_i.append(c_line + b_ax * (w * s) - n_ax * (bowl * 0.40 + 0.0015 * s_bowl))
        outer.append(row_o)
        inner.append(row_i)
    before = set(am.bm.faces)
    o_v = [[am.bm.verts.new(to_world(p)) for p in row] for row in outer]
    i_v = [[am.bm.verts.new(to_world(p)) for p in row] for row in inner]

    def fadd(verts, mat) -> None:
        f = am.bm.faces.new(verts)
        f.material_index = am._mi(mat)
        f.smooth = True

    for ti in range(len(ts) - 1):
        for si in range(len(ss) - 1):
            fadd([o_v[ti][si], o_v[ti][si + 1], o_v[ti + 1][si + 1], o_v[ti + 1][si]], orange)
            fadd([i_v[ti][si], i_v[ti + 1][si], i_v[ti + 1][si + 1], i_v[ti][si + 1]], inner_m)
        # side rims
        fadd([o_v[ti][0], o_v[ti + 1][0], i_v[ti + 1][0], i_v[ti][0]], orange)
        fadd([o_v[ti][-1], i_v[ti][-1], i_v[ti + 1][-1], o_v[ti + 1][-1]], orange)
    for si in range(len(ss) - 1):
        fadd([o_v[0][si], i_v[0][si], i_v[0][si + 1], o_v[0][si + 1]], orange)
        fadd([o_v[-1][si], o_v[-1][si + 1], i_v[-1][si + 1], i_v[-1][si]], orange)
    new_faces = [f for f in (set(am.bm.faces) - before) if f.is_valid]
    am.bm.normal_update()
    bmesh.ops.recalc_face_normals(am.bm, faces=new_faces)
    for f in new_faces:
        f.smooth = True
    am.bm.normal_update()
    am._box_uv_faces(new_faces, 1.0)


def _add_sculpted_sika_deer(
    am: ArchMesh,
    x: float,
    y: float,
    z: float,
    yaw: float,
    *,
    lying: bool,
    antlers: bool,
    grazing: bool,
    foreleg_lifted: bool,
    scale: float,
    mats: dict,
) -> None:
    """Sculpted tangerine-orange sika deer: lofted torso, arched neck, articulated legs, split hooves."""
    orange = mats["deer_tangerine"]
    cream = mats["deer_cream"]
    shin = mats["deer_shin_charcoal"]
    antler_m = mats["deer_antler"]
    black = mats["couplet_black"]

    cos_a, sin_a = math.cos(yaw), math.sin(yaw)

    def to_world(v: Vector) -> Vector:
        return Vector((
            x + (v.x * cos_a - v.y * sin_a) * scale,
            y + (v.x * sin_a + v.y * cos_a) * scale,
            z + v.z * scale,
        ))

    def pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        w = to_world(Vector((lx, ly, lz)))
        return (w.x, w.y, w.z)

    def add_hoof(lc, *, pitch: float = 0.0) -> None:
        for sgn in (-1.0, 1.0):
            cw = to_world(Vector((lc[0] + 0.012, lc[1] + sgn * 0.0115, lc[2])))
            _add_rotated_box(
                am,
                (cw.x, cw.y, cw.z),
                (0.074 * scale, 0.0205 * scale, 0.048 * scale),
                (0.0, pitch, yaw + sgn * 0.085),
                black,
                bevel=0.0,
            )

    body_z = 0.255 if lying else 0.80
    torso_spec = _deer_torso_spec()

    # ------------------------------------------------------------------ torso
    torso_rings = [
        _deer_ellipse_ring((sx, 0.0, body_z + dz), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), ry, rz, 12)
        for sx, ry, rz, dz in torso_spec
    ]

    def torso_mat(i: int, j: int):
        if 2 <= i <= 8 and j in (5, 6):
            return cream
        return orange

    _deer_add_loft(am, torso_rings, torso_mat, to_world, cap_start_mat=orange, cap_end_mat=orange, smooth=True)

    # flush irregular cream dorsal spots on both flanks
    _deer_add_flush_spots(am, torso_spec, body_z, to_world, cream)

    # fluffy cream-white tail lofted from rump
    tail_centers = [
        Vector((-0.452, 0.0, body_z + 0.075)),
        Vector((-0.515, 0.0, body_z + 0.040)),
        Vector((-0.575, 0.0, body_z - 0.010)),
        Vector((-0.618, 0.0, body_z - 0.070)),
    ]
    tail_radii = [(0.050, 0.056), (0.070, 0.078), (0.058, 0.062), (0.022, 0.026)]
    tail_rings = _deer_path_rings(tail_centers, tail_radii, 8, up_hint=(0.0, 0.0, 1.0))
    _deer_add_loft(am, tail_rings, cream, to_world, cap_start_mat=orange, cap_end_mat=cream, smooth=True)

    # ------------------------------------------------------- neck / head pose
    if lying:
        neck_centers = [
            Vector((0.270, 0.0, 0.330)), Vector((0.330, 0.0, 0.430)), Vector((0.385, 0.0, 0.550)),
            Vector((0.420, 0.0, 0.650)), Vector((0.435, 0.0, 0.715)),
        ]
        neck_radii = [(0.115, 0.105), (0.098, 0.090), (0.080, 0.073), (0.065, 0.059), (0.052, 0.048)]
        head_pitch = -0.12
        ear_scale = 0.96
    elif grazing:
        neck_centers = [
            Vector((0.310, 0.0, 0.860)), Vector((0.400, 0.0, 0.945)), Vector((0.510, 0.0, 0.910)),
            Vector((0.600, 0.0, 0.770)), Vector((0.665, 0.0, 0.575)), Vector((0.695, 0.0, 0.385)),
            Vector((0.703, 0.0, 0.275)),
        ]
        neck_radii = [
            (0.115, 0.105), (0.105, 0.094), (0.092, 0.083), (0.080, 0.072),
            (0.068, 0.060), (0.057, 0.051), (0.050, 0.046),
        ]
        head_pitch = math.radians(-58.0)
        ear_scale = 1.0
    elif foreleg_lifted:
        neck_centers = [
            Vector((0.310, 0.0, 0.860)), Vector((0.385, 0.0, 0.970)), Vector((0.445, 0.0, 1.090)),
            Vector((0.485, 0.0, 1.200)), Vector((0.505, 0.0, 1.280)),
        ]
        neck_radii = [(0.115, 0.105), (0.100, 0.090), (0.083, 0.074), (0.067, 0.060), (0.055, 0.051)]
        head_pitch = -0.16
        ear_scale = 1.08
    else:
        neck_centers = [
            Vector((0.310, 0.0, 0.860)), Vector((0.380, 0.0, 0.960)), Vector((0.440, 0.0, 1.080)),
            Vector((0.480, 0.0, 1.190)), Vector((0.495, 0.0, 1.265)),
        ]
        neck_radii = [(0.115, 0.105), (0.100, 0.090), (0.083, 0.074), (0.067, 0.060), (0.054, 0.050)]
        head_pitch = -0.10
        ear_scale = 0.98

    neck_rings = _deer_path_rings(neck_centers, neck_radii, 10, up_hint=(1.0, 0.0, 0.0))
    _deer_add_loft(am, neck_rings, orange, to_world, cap_start_mat=orange, cap_end_mat=orange, smooth=True)

    F = Vector((math.cos(head_pitch), 0.0, math.sin(head_pitch)))
    U = Vector((-math.sin(head_pitch), 0.0, math.cos(head_pitch)))
    Lax = Vector((0.0, 1.0, 0.0))
    H = Vector(neck_centers[-1]) + F * 0.018

    head_spec = [
        (-0.078, 0.050, 0.056, 0.010),
        (-0.032, 0.068, 0.074, 0.012),
        (0.015, 0.074, 0.078, 0.006),
        (0.060, 0.060, 0.064, -0.004),
        (0.105, 0.046, 0.050, -0.010),
        (0.150, 0.033, 0.037, -0.014),
        (0.195, 0.023, 0.025, -0.014),
    ]
    head_rings = [
        _deer_ellipse_ring(H + F * u + U * wc, Lax, U, ry, rz, 10)
        for u, ry, rz, wc in head_spec
    ]
    _deer_add_loft(am, head_rings, orange, to_world, cap_start_mat=orange, cap_end_mat=orange, smooth=True)

    # dark nose + recessed dark eyes
    nose_c = H + F * 0.202 + U * (-0.018)
    _add_uv_sphere(am, pt(nose_c.x, nose_c.y, nose_c.z), (0.023 * scale, 0.026 * scale, 0.021 * scale), black, (0.0, -head_pitch, yaw), seg_u=8, seg_v=5)
    for side in (-1.0, 1.0):
        eye_c = H + F * 0.030 + Lax * (side * 0.062) + U * 0.020
        _add_uv_sphere(am, pt(eye_c.x, eye_c.y, eye_c.z), (0.013 * scale, 0.008 * scale, 0.018 * scale), black, (0.0, -head_pitch, yaw), seg_u=7, seg_v=4)
        _deer_add_ear(am, H, F, U, Lax, side, ear_scale, to_world, mats)

    # antlers: 3-prong warm-tan buck (deer_2) or small forked young stag (deer_4)
    if antlers:
        for side in (-1.0, 1.0):
            base = H + F * (-0.020) + Lax * (side * 0.040) + U * 0.066
            segs = []
            if foreleg_lifted:
                q0 = base
                q1 = base - F * 0.022 + U * 0.080 + Lax * (side * 0.020)
                q2 = q1 - F * 0.004 + U * 0.085 + Lax * (side * 0.022)
                q3 = q2 + F * 0.022 + U * 0.075 + Lax * (side * 0.016)
                q4 = q3 + F * 0.030 + U * 0.050 + Lax * (side * 0.004)
                segs += [
                    (q0, q1, 0.013, 0.011), (q1, q2, 0.011, 0.009),
                    (q2, q3, 0.009, 0.007), (q3, q4, 0.007, 0.004),
                    (q1, q1 + F * 0.110 + U * 0.025 + Lax * (side * 0.010), 0.008, 0.003),
                    (q3, q3 + F * 0.075 + U * 0.055 + Lax * (side * 0.012), 0.007, 0.003),
                ]
            else:
                q0 = base
                q1 = base - F * 0.010 + U * 0.070 + Lax * (side * 0.019)
                q2 = q1 + F * 0.020 + U * 0.070 + Lax * (side * 0.012)
                segs += [
                    (q0, q1, 0.010, 0.008), (q1, q2, 0.008, 0.005),
                    (q1, q1 + F * 0.075 + U * 0.038 + Lax * (side * 0.010), 0.006, 0.003),
                ]
            for a, b, r0, r1 in segs:
                am.cylinder(tuple(to_world(a)), tuple(to_world(b)), r0 * scale, r1 * scale, antler_m, segments=6, cap=True, smooth=True)

    # ------------------------------------------------------------------ legs
    def add_leg(centers, radii, split_i: int, up_hint) -> None:
        rings = _deer_path_rings(centers, radii, 6, up_hint=up_hint)

        def leg_mat(i: int, j: int):
            return shin if i >= split_i else orange

        _deer_add_loft(am, rings, leg_mat, to_world, cap_start_mat=orange, cap_end_mat=shin, smooth=True)

    if lying:
        # folded resting legs tucked beside the belly with hocks/knees & hooves resting on turf
        for side in (-1.0, 1.0):
            front_centers = [
                Vector((0.235, side * 0.130, 0.290)), Vector((0.315, side * 0.185, 0.200)),
                Vector((0.395, side * 0.205, 0.115)), Vector((0.445, side * 0.185, 0.068)),
                Vector((0.505, side * 0.150, 0.058)),
            ]
            front_radii = [(0.050, 0.046), (0.042, 0.040), (0.033, 0.032), (0.025, 0.024), (0.020, 0.019)]
            add_leg(front_centers, front_radii, 2, (0.0, 0.0, 1.0))
            add_hoof((0.512, side * 0.150, 0.026), pitch=0.0)
            hind_centers = [
                Vector((-0.285, side * 0.140, 0.290)), Vector((-0.225, side * 0.190, 0.190)),
                Vector((-0.315, side * 0.205, 0.115)), Vector((-0.415, side * 0.190, 0.070)),
                Vector((-0.495, side * 0.150, 0.058)),
            ]
            hind_radii = [(0.052, 0.047), (0.044, 0.040), (0.033, 0.032), (0.025, 0.024), (0.020, 0.019)]
            add_leg(hind_centers, hind_radii, 2, (0.0, 0.0, 1.0))
            add_hoof((-0.508, side * 0.150, 0.026), pitch=0.0)
    else:
        front_radii = [
            (0.062, 0.052), (0.052, 0.044), (0.040, 0.034), (0.040, 0.033),
            (0.029, 0.026), (0.021, 0.020), (0.020, 0.019),
        ]
        hind_radii = [
            (0.074, 0.058), (0.062, 0.050), (0.050, 0.041), (0.038, 0.032),
            (0.030, 0.026), (0.022, 0.020), (0.020, 0.019),
        ]

        def planted_front(x0: float, yside: float) -> None:
            cs = [
                Vector((x0, yside, body_z + 0.02)), Vector((x0 - 0.006, yside, body_z - 0.12)),
                Vector((x0 - 0.004, yside, 0.50)), Vector((x0, yside, 0.43)),
                Vector((x0 - 0.004, yside, 0.36)), Vector((x0 - 0.002, yside, 0.13)),
                Vector((x0 + 0.002, yside, 0.052)),
            ]
            add_leg(cs, front_radii, 4, (1.0, 0.0, 0.0))
            add_hoof((x0 + 0.006, yside, 0.024), pitch=0.0)

        def planted_hind(xoff: float, yside: float) -> None:
            cs = [
                Vector((-0.310 + xoff, yside, body_z + 0.02)), Vector((-0.285 + xoff, yside, body_z - 0.14)),
                Vector((-0.245 + xoff, yside, 0.52)), Vector((-0.330 + xoff, yside, 0.42)),
                Vector((-0.335 + xoff, yside, 0.35)), Vector((-0.302 + xoff, yside, 0.13)),
                Vector((-0.295 + xoff, yside, 0.052)),
            ]
            add_leg(cs, hind_radii, 4, (1.0, 0.0, 0.0))
            add_hoof((-0.290 + xoff, yside, 0.024), pitch=0.0)

        def lifted_front(yside: float) -> None:
            cs = [
                Vector((0.285, yside, body_z + 0.02)), Vector((0.320, yside, body_z - 0.11)),
                Vector((0.355, yside, 0.55)), Vector((0.378, yside, 0.48)),
                Vector((0.364, yside, 0.42)), Vector((0.342, yside, 0.30)),
                Vector((0.338, yside, 0.238)),
            ]
            add_leg(cs, front_radii, 4, (1.0, 0.0, 0.0))
            add_hoof((0.350, yside, 0.205), pitch=math.radians(58.0))

        if foreleg_lifted:
            planted_front(0.255, -0.115)
            lifted_front(0.115)
            planted_hind(0.050, 0.125)
            planted_hind(-0.060, -0.125)
        elif grazing:
            planted_front(0.245, -0.115)
            planted_front(0.305, 0.115)
            planted_hind(-0.045, -0.125)
            planted_hind(0.055, 0.125)
        else:
            planted_front(0.280, -0.115)
            planted_front(0.252, 0.115)
            planted_hind(-0.035, -0.125)
            planted_hind(0.030, 0.125)


# ---------------------------------------------------------------------------
# A. Deer Garden Pavilion, Curved Walkway, Stepping Stones & Sika Deer
# ---------------------------------------------------------------------------

def _build_curved_walkway(am: ArchMesh, mats: dict) -> None:
    """Continuous 1.45 m wide beveled curved granite walkway ribbon with 0.10 m flush curbs."""
    stone_walk = mats["paving_courtyard"]
    curb_mat = mats["stone_light"]
    half_w = 0.725
    curb_w = 0.10
    z_top = 0.065
    z_curb = 0.072
    z_bot = -0.02

    # Two smooth contiguous curves meeting cleanly at the south plinth landing (91.2, -30.55)
    pts: list[tuple[float, float]] = []
    # Curve 1: ROAD_EAST_AVENUE (80.0, -39.5) -> south plinth landing (91.2, -30.65)
    for i in range(13):
        t = i / 12.0
        pts.append(_eval_cubic_bezier((80.0, -39.5), (83.6, -39.2), (87.4, -33.2), (91.2, -31.10), t))
    # Curve 2: south plinth landing -> ROAD_INNER_EAST_SERVICE curb (104.80, -28.0)
    for i in range(1, 13):
        t = i / 12.0
        pts.append(_eval_cubic_bezier((91.2, -31.10), (95.4, -31.10), (99.6, -28.6), (104.80, -28.0), t))

    def _ribbon(offset_l: float, offset_r: float, z0: float, z1: float, mat, tile: float) -> None:
        rings = []
        n = len(pts)
        for i, (px, py) in enumerate(pts):
            p_prev = pts[max(0, i - 1)]
            p_next = pts[min(n - 1, i + 1)]
            tx, ty = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
            ln = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / ln, tx / ln
            xl, yl = px + nx * offset_l, py + ny * offset_l
            xr, yr = px + nx * offset_r, py + ny * offset_r
            rings.append((
                am.bm.verts.new(Vector((xl, yl, z1))),
                am.bm.verts.new(Vector((xr, yr, z1))),
                am.bm.verts.new(Vector((xr, yr, z0))),
                am.bm.verts.new(Vector((xl, yl, z0))),
            ))
        idx = am._mi(mat)
        faces = []
        for i in range(n - 1):
            a0, a1, a2, a3 = rings[i]
            b0, b1, b2, b3 = rings[i + 1]
            faces.append(am._make_face([a0, a1, b1, b0], idx, smooth=False))  # top
            faces.append(am._make_face([a1, a2, b2, b1], idx, smooth=False))  # right
            faces.append(am._make_face([a3, b3, b0, a0], idx, smooth=False))  # left
        faces.append(am._make_face([rings[0][0], rings[0][3], rings[0][2], rings[0][1]], idx, smooth=False))
        faces.append(am._make_face([rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]], idx, smooth=False))
        am.bm.normal_update()
        am._box_uv_faces(faces, tile)

    _ribbon(-half_w, half_w, z_bot, z_top, stone_walk, 2.2)
    _ribbon(half_w, half_w + curb_w, z_bot, z_curb, curb_mat, 2.0)
    _ribbon(-half_w - curb_w, -half_w, z_bot, z_curb, curb_mat, 2.0)

    # Flush granite landing apron connecting walkway curve smoothly to pavilion south plinth (Y = -30.325)
    am.solid((PAVILION_CX - 1.15, PAVILION_CY - 3.30, z_bot), (PAVILION_CX + 1.15, PAVILION_CY - 2.30, z_top), stone_walk, bevel=0.010, tile=2.2)


def build_deer_garden_pavilion(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    asset_lib,
    kit: PavilionRostrumKit,
) -> list[bpy.types.Object]:
    mats = ensure_module4_materials(mats)
    objs: list[bpy.types.Object] = []
    pvx, pvy = PAVILION_CX, PAVILION_CY
    dcx, dcy = DEER_GARDEN_CX, DEER_GARDEN_CY

    # 1. Single-tier beveled pale-granite plinth (GROUND_DEER_PAVILION, Z = -0.02..+0.16 m)
    am_plinth = ArchMesh("GROUND_DEER_PAVILION", ())
    am_plinth.solid((pvx - 2.325, pvy - 2.325, -0.02), (pvx + 2.325, pvy + 2.325, 0.16), mats["stone_light"], bevel=0.014, tile=2.0)
    objs.append(_finish_obj(am_plinth, "GROUND_DEER_PAVILION", col, tri_limit=240))

    # 2. Curved granite walkway ribbon (GROUND_DEER_PATH)
    am_path = ArchMesh("GROUND_DEER_PATH", ())
    _build_curved_walkway(am_path, mats)
    objs.append(_finish_obj(am_path, "GROUND_DEER_PATH", col, tri_limit=1200))

    # 3. 4 square ashlar granite piers + floating timber neck posts (COLLIDE_PAVILION_COLUMNS)
    am_cols = ArchMesh("COLLIDE_PAVILION_COLUMNS", ())
    pier_offs = [(-1.75, -1.75), (1.75, -1.75), (-1.75, 1.75), (1.75, 1.75)]
    for ox, oy in pier_offs:
        px, py = pvx + ox, pvy + oy
        # Lower stepped collar base: 0.62 x 0.62, Z = 0.16..0.86 + 45 deg sloped wash cap Z = 0.86..0.90
        am_cols.solid((px - 0.31, py - 0.31, 0.16), (px + 0.31, py + 0.31, 0.86), mats["stone_light"], bevel=0.010, tile=2.0)
        # Sloped stone cap wash
        v0 = [am_cols.bm.verts.new(Vector((px + dx, py + dy, 0.86))) for dx, dy in ((-0.31, -0.31), (0.31, -0.31), (0.31, 0.31), (-0.31, 0.31))]
        v1 = [am_cols.bm.verts.new(Vector((px + dx, py + dy, 0.90))) for dx, dy in ((-0.24, -0.24), (0.24, -0.24), (0.24, 0.24), (-0.24, 0.24))]
        mi_st = am_cols._mi(mats["stone_light"])
        cap_f = []
        for k in range(4):
            k2 = (k + 1) % 4
            cap_f.append(am_cols._make_face([v0[k], v0[k2], v1[k2], v1[k]], mi_st, smooth=False))
        cap_f.append(am_cols._make_face(v1, mi_st, smooth=False))
        am_cols.bm.normal_update()
        am_cols._box_uv_faces(cap_f, 2.0)
        # Upper square granite shaft: 0.48 x 0.48, Z = 0.90..2.30 (4 stone courses + 3 V-grooves)
        course_h = (2.30 - 0.90) / 4.0
        for ci in range(4):
            cz0 = 0.90 + ci * course_h
            cz1 = cz0 + course_h - (0.008 if ci < 3 else 0.0)
            am_cols.solid((px - 0.24, py - 0.24, cz0), (px + 0.24, py + 0.24, cz1), mats["stone_light"], bevel=0.008, tile=2.0)
            if ci < 3:
                am_cols.solid((px - 0.228, py - 0.228, cz1), (px + 0.228, py + 0.228, cz1 + 0.008), mats["concrete_dark"], bevel=0.002, tile=2.0)
        # 20 mm dark-steel shadow plate + recessed dark-timber neck post (floating-roof reveal)
        am_cols.solid((px - 0.15, py - 0.15, 2.30), (px + 0.15, py + 0.15, 2.32), mats["metal_dark"], bevel=0.003)
        am_cols.solid((px - 0.13, py - 0.13, 2.32), (px + 0.13, py + 0.13, 2.60), mats["pavilion_timber_dark"], bevel=0.006, tile=1.5)
    objs.append(_finish_obj(am_cols, "COLLIDE_PAVILION_COLUMNS", col, tri_limit=2400))

    # 4. Built-in pale-granite benches (West & East flanks ONLY; South & North 100% open!)
    am_bench = ArchMesh("DECOR_PAVILION_BENCHES", ())
    for side_x, tag_s in ((-1.75, "W"), (1.75, "E")):
        bx = pvx + side_x
        # Recessed support apron underneath
        am_bench.solid((bx - 0.18, pvy - 1.44, 0.16), (bx + 0.18, pvy + 1.44, 0.54), mats["stone_light"], bevel=0.008, tile=2.0)
        # Bullnose overhanging seat slab top Z = 0.60 m
        am_bench.solid((bx - 0.23, pvy - 1.44, 0.54), (bx + 0.23, pvy + 1.44, 0.60), mats["stone_light"], bevel=0.015, segments=1, tile=2.0)
        objs.append(_make_proxy(f"COLLIDE_PROXY_PAVILION_BENCH_{tag_s}", (bx - 0.23, pvy - 1.44, 0.16), (bx + 0.23, pvy + 1.44, 0.60), mats, col))
    objs.append(_finish_obj(am_bench, "DECOR_PAVILION_BENCHES", col, tri_limit=480))

    # 5. Recessed `鹿苑` plaque & vertical calligraphy couplet boards (DECOR_PAVILION_SIGNAGE)
    am_sign = ArchMesh("DECOR_PAVILION_SIGNAGE", ())
    # `鹿苑` plaque hung cleanly under the south front ring beam (beam soffit Z = 2.60, beam face Y = pvy-1.86)
    pl_front = pvy - 1.886
    am_sign.solid((pvx - 0.44, pl_front, 2.285), (pvx + 0.44, pl_front + 0.068, 2.605), mats["couplet_black"], bevel=0.008)
    # Thin recessed brass pinstripe border + inner lacquer field
    am_sign.solid((pvx - 0.405, pl_front - 0.008, 2.315), (pvx + 0.405, pl_front, 2.575), mats["bronze_brass"], bevel=0.002)
    am_sign.solid((pvx - 0.390, pl_front - 0.014, 2.330), (pvx + 0.390, pl_front - 0.002, 2.560), mats["couplet_black"], bevel=0.002)
    # Twin dark steel mounting cleats into ring beam soffit
    for rx_h in (-0.28, 0.28):
        am_sign.solid((pvx + rx_h - 0.03, pl_front + 0.010, 2.595), (pvx + rx_h + 0.03, pl_front + 0.050, 2.625), mats["metal_dark"], bevel=0.004)
    # 3D beveled gold `鹿苑` calligraphy (facing -Y: left is -X = 鹿, right is +X = 苑)
    _append_text_glyphs(
        am_sign,
        [("鹿", (pvx - 0.170, pl_front - 0.015, 2.450)), ("苑", (pvx + 0.170, pl_front - 0.015, 2.450))],
        (math.pi * 0.5, 0.0, 0.0),
        size=0.168,
        extrude=0.005,
        mat=mats["bronze_brass"],
        col=col,
        bevel_depth=0.0012,
        resolution_u=1,
    )
    # Vertical lacquer couplet boards on south faces of the two south piers (Z = 0.98..2.285 m)
    couplet_lines = {1.75: "树深时见鹿", -1.75: "溪午不闻钟"}
    for ox in (-1.75, 1.75):
        cx_c = pvx + ox
        cy_back = pvy - 1.994
        cy_front = pvy - 2.038
        am_sign.solid((cx_c - 0.118, cy_front, 0.98), (cx_c + 0.118, cy_back, 2.285), mats["couplet_black"], bevel=0.006)
        # Thin gold pinstripe frame + recessed inner lacquer field
        am_sign.solid((cx_c - 0.098, cy_front - 0.007, 1.025), (cx_c + 0.098, cy_front, 2.245), mats["bronze_brass"], bevel=0.002)
        am_sign.solid((cx_c - 0.083, cy_front - 0.013, 1.040), (cx_c + 0.083, cy_front - 0.001, 2.230), mats["couplet_black"], bevel=0.002)
        # 4 tiny brass rosette screw caps on the frame border
        for sx_r in (-0.104, 0.104):
            for sz_r in (1.002, 2.263):
                am_sign.cylinder((cx_c + sx_r, cy_front - 0.008, sz_r), (cx_c + sx_r, cy_front - 0.001, sz_r), 0.007, 0.007, mats["bronze_brass"], segments=6)
        # 5-character vertical classical calligraphy
        glyphs_c = couplet_lines[ox]
        _append_text_glyphs(
            am_sign,
            [(ch, (cx_c, cy_front - 0.014, 2.055 - gi * 0.2025)) for gi, ch in enumerate(glyphs_c)],
            (math.pi * 0.5, 0.0, 0.0),
            size=0.108,
            extrude=0.0016,
            mat=mats["bronze_brass"],
            col=col,
            bevel_depth=0.00035,
            resolution_u=1,
        )
    objs.append(_finish_obj(am_sign, "DECOR_PAVILION_SIGNAGE", col, tri_limit=16000))

    # 6. 24.5 deg 4-way hipped overlapping wood-slat roof (DECOR_DEER_PAVILION_CANOPY)
    am_roof = ArchMesh("DECOR_DEER_PAVILION_CANOPY", ())
    # Timber perimeter ring beam (±1.75 m, 0.22 x 0.26 m, Z = 2.60..2.86 m)
    for sy in (-1.75, 1.75):
        am_roof.solid((pvx - 1.86, pvy + sy - 0.11, 2.60), (pvx + 1.86, pvy + sy + 0.11, 2.86), mats["pavilion_timber_dark"], bevel=0.008)
    for sx in (-1.75, 1.75):
        am_roof.solid((pvx + sx - 0.11, pvy - 1.64, 2.60), (pvx + sx + 0.11, pvy + 1.64, 2.86), mats["pavilion_timber_dark"], bevel=0.008)
    # Outer fascia skirt (5.60 x 5.60 m, Z = 2.82..3.04 m, drip bevel)
    hw_eave = 2.80
    z_eave = 2.98
    z_apex = 4.26
    rise = z_apex - z_eave
    pitch = math.atan2(rise, hw_eave)  # ~24.57 deg
    for sy in (-hw_eave, hw_eave):
        am_roof.solid((pvx - hw_eave, pvy + sy - 0.055, 2.82), (pvx + hw_eave, pvy + sy + 0.055, 3.04), mats["pavilion_timber_dark"], bevel=0.010)
    for sx in (-hw_eave, hw_eave):
        am_roof.solid((pvx + sx - 0.055, pvy - hw_eave + 0.055, 2.82), (pvx + sx + 0.055, pvy + hw_eave - 0.055, 3.04), mats["pavilion_timber_dark"], bevel=0.010)

    # Sealed 4-way hipped roof core shell (prevents daylight leaks between courses)
    apex_v = am_roof.bm.verts.new(Vector((pvx, pvy, z_apex - 0.025)))
    eave_vs = [
        am_roof.bm.verts.new(Vector((pvx - hw_eave, pvy - hw_eave, z_eave))),
        am_roof.bm.verts.new(Vector((pvx + hw_eave, pvy - hw_eave, z_eave))),
        am_roof.bm.verts.new(Vector((pvx + hw_eave, pvy + hw_eave, z_eave))),
        am_roof.bm.verts.new(Vector((pvx - hw_eave, pvy + hw_eave, z_eave))),
    ]
    apex_bot_v = am_roof.bm.verts.new(Vector((pvx, pvy, z_apex - 0.055)))
    eave_bot_vs = [
        am_roof.bm.verts.new(Vector((pvx - hw_eave, pvy - hw_eave, z_eave - 0.030))),
        am_roof.bm.verts.new(Vector((pvx + hw_eave, pvy - hw_eave, z_eave - 0.030))),
        am_roof.bm.verts.new(Vector((pvx + hw_eave, pvy + hw_eave, z_eave - 0.030))),
        am_roof.bm.verts.new(Vector((pvx - hw_eave, pvy + hw_eave, z_eave - 0.030))),
    ]
    mi_core = am_roof._mi(mats["pavilion_timber_dark"])
    core_faces = []
    for k in range(4):
        k2 = (k + 1) % 4
        core_faces.append(am_roof._make_face([eave_vs[k], eave_vs[k2], apex_v], mi_core, smooth=False))
        core_faces.append(am_roof._make_face([eave_bot_vs[k2], eave_bot_vs[k], apex_bot_v], mi_core, smooth=False))
    am_roof.bm.normal_update()
    am_roof._box_uv_faces(core_faces, 2.0)

    # 22 overlapping horizontal beveled dark-cedar wood-slat courses per slope (mitered hips!)
    n_courses = 22
    for ci in range(n_courses):
        t0 = ci / n_courses
        t1 = (ci + 1) / n_courses
        r0 = hw_eave * (1.0 - t0)
        r1 = hw_eave * (1.0 - t1)
        za = z_eave + rise * t0 + 0.018
        zb = z_eave + rise * t1 + 0.002
        cmat = mats["pavilion_cedar"] if ci % 2 == 0 else mats["pavilion_cedar_alt"]
        mi_c = am_roof._mi(cmat)
        # 4 trapezoidal mitered slats around the pyramid (zero overlap, clean 45-deg hip miters!)
        c_out = [
            Vector((pvx - r0, pvy - r0, za)),
            Vector((pvx + r0, pvy - r0, za)),
            Vector((pvx + r0, pvy + r0, za)),
            Vector((pvx - r0, pvy + r0, za)),
        ]
        c_in = [
            Vector((pvx - r1, pvy - r1, zb)),
            Vector((pvx + r1, pvy - r1, zb)),
            Vector((pvx + r1, pvy + r1, zb)),
            Vector((pvx - r1, pvy + r1, zb)),
        ]
        c_drop = [Vector((v.x, v.y, v.z - 0.022)) for v in c_out]
        slat_f = []
        for k in range(4):
            k2 = (k + 1) % 4
            va, vb = am_roof.bm.verts.new(c_out[k]), am_roof.bm.verts.new(c_out[k2])
            vc, vd = am_roof.bm.verts.new(c_in[k2]), am_roof.bm.verts.new(c_in[k])
            ve, vf = am_roof.bm.verts.new(c_drop[k]), am_roof.bm.verts.new(c_drop[k2])
            slat_f.append(am_roof._make_face([va, vb, vc, vd], mi_c, smooth=False))
            slat_f.append(am_roof._make_face([ve, vf, vb, va], mi_c, smooth=False))
        am_roof.bm.normal_update()
        am_roof._box_uv_faces(slat_f, 1.8)

    # 4 slim diagonal hip rafters tucked cleanly underneath the 4-way hipped roof
    hip_pitch = math.atan2(rise, math.hypot(hw_eave, hw_eave))
    for ang_h in (math.pi * 0.25, math.pi * 0.75, -math.pi * 0.25, -math.pi * 0.75):
        mid_r = 1.90
        mx = pvx + math.cos(ang_h) * mid_r
        my = pvy + math.sin(ang_h) * mid_r
        mz = z_apex - 0.24 - mid_r * math.tan(hip_pitch)
        _add_rotated_box(am_roof, (mx, my, mz), (3.15, 0.08, 0.09), (0.0, hip_pitch, ang_h), mats["pavilion_timber_dark"], bevel=0.004)

    # Central warm recessed soffit lantern
    am_roof.cylinder((pvx, pvy, 3.40), (pvx, pvy, 4.18), 0.015, 0.015, mats["metal_dark"], segments=6)
    am_roof.cylinder((pvx, pvy, 3.30), (pvx, pvy, 3.42), 0.22, 0.24, mats["metal_dark"], segments=10)
    am_roof.cylinder((pvx, pvy, 3.24), (pvx, pvy, 3.32), 0.17, 0.18, mats["lamp_glow"], segments=10)
    objs.append(_finish_obj(am_roof, "DECOR_DEER_PAVILION_CANOPY", col, tri_limit=6000))

    # 40 exposed radial underside timber rafters (INST_ARCH_PAVILION_RAFTER, 10 per side).
    # Each rafter is trimmed at the hip (start_r = |s| + 0.085) and scaled along X (end_r = 2.745)
    # so ZERO rafter vertex can ever rise above the roof shell / wood-slat surface at the hips.
    rafter_mesh = kit.master("pavilion_rafter", _make_pavilion_rafter_mesh)
    rafter_insts = []
    rafter_len = 2.15
    end_r = 2.745
    tan_pitch = math.tan(pitch)
    cos_pitch = math.cos(pitch)
    for side in range(4):
        yaw = side * math.pi * 0.5
        ca, sa = math.cos(yaw), math.sin(yaw)
        for ri in range(10):
            s = -1.95 + ri * (3.90 / 9.0)
            start_r = max(0.62, abs(s) + 0.085)
            scale_x = max(0.18, (end_r - start_r) / rafter_len)
            rx = pvx + start_r * ca - s * sa
            ry = pvy + start_r * sa + s * ca
            z_roof_base = z_apex - start_r * tan_pitch
            rz = z_roof_base - (0.075 + 0.055 * cos_pitch)
            rafter_insts.append(((rx, ry, rz), (0.0, pitch, yaw), (scale_x, 1.0, 1.0)))
    objs.append(kit.place_grouped("INST_ARCH_PAVILION_RAFTER", rafter_mesh, col, rafter_insts))

    # 7. 8 rounded dark-slate beveled stepping stones (clear >= 0.70 m of all 4 deer!)
    am_steps = ArchMesh("DECOR_DEER_STEPPING_STONES", ())
    stone_coords = [
        (86.8, -38.8, 0.36, 0.28, 0.2),
        (87.6, -37.9, 0.38, 0.30, 0.7),
        (88.5, -37.1, 0.35, 0.29, -0.3),
        (89.5, -36.5, 0.39, 0.31, 0.4),
        (90.5, -35.8, 0.36, 0.28, 1.1),
        (91.4, -34.9, 0.38, 0.30, -0.5),
        (92.1, -33.9, 0.35, 0.27, 0.3),
        (92.0, -32.8, 0.37, 0.29, 0.9),
    ]
    for sx, sy, rx_s, ry_s, rot_s in stone_coords:
        ca, sa = math.cos(rot_s), math.sin(rot_s)
        poly = [(sx + (rx_s * math.cos(a) * ca - ry_s * math.sin(a) * sa),
                 sy + (rx_s * math.cos(a) * sa + ry_s * math.sin(a) * ca))
                for a in [2.0 * math.pi * k / 10.0 for k in range(10)]]
        am_steps.extrude_z(-0.01, 0.055, poly, mats["slate_step"], caps=True, tile=1.2)
    objs.append(_finish_obj(am_steps, "DECOR_DEER_STEPPING_STONES", col, tri_limit=640))

    # 8. Two stone garden lanterns (clear of walkway & deer)
    lantern_mesh = kit.master("pavilion_lantern", _make_pavilion_lantern_mesh)
    objs.append(kit.place_grouped("INST_ARCH_PAVILION_LANTERN", lantern_mesh, col, [
        ((dcx - 3.6, dcy - 2.4, 0.0), (0.0, 0.0, 0.2)),
        ((96.4, -24.8, 0.0), (0.0, 0.0, -0.4)),
    ]))

    # 9. 4 sculpted sika deer (preserve custom-models.json `deer` override slot + rollback)
    deer_specs = [
        # (x, y, z, yaw, scale, lying, antlers, grazing, foreleg_lifted)
        (87.6, -36.0, 0.0, 0.22, 1.00, False, False, True, False),   # grazing doe
        (89.8, -34.8, 0.0, 0.65, 1.08, False, True, False, True),    # mid-stride antlered buck
        (91.6, -37.2, 0.0, -0.52, 0.95, True, False, False, False),  # resting/lying doe
        (93.8, -34.6, 0.0, 2.38, 0.90, False, True, False, False),   # alert young stag
    ]
    deer_placed = False
    if asset_lib is not None and asset_lib.has_valid_custom_slot("deer"):
        placed_list = []
        ok_all = True
        for (dx_d, dy_d, dz_d, yaw_l, sc_l, _l, _a, _g, _fl) in deer_specs:
            ob = asset_lib.place_custom_slot("deer", (dx_d, dy_d, dz_d), yaw_l + math.pi * 0.5, sc_l, col)
            if ob is None:
                ok_all = False
                break
            placed_list.append(ob)
        if ok_all:
            deer_placed = True
        else:
            for ob in placed_list:
                try:
                    bpy.data.objects.remove(ob, do_unlink=True)
                except Exception:
                    pass
    if not deer_placed:
        am_deer = ArchMesh("DECOR_DEER_SCULPTURES", ())
        for (dx_d, dy_d, dz_d, yaw_l, sc_l, lying, antlers, grazing, fl) in deer_specs:
            _add_sculpted_sika_deer(
                am_deer, dx_d, dy_d, dz_d, yaw_l,
                lying=lying, antlers=antlers, grazing=grazing, foreleg_lifted=fl,
                scale=sc_l, mats=mats,
            )
        objs.append(_finish_obj(am_deer, "DECOR_DEER_SCULPTURES", col, tri_limit=12000))

    # 10. CC0 park bench clear of walkway, pavilion north plinth & deer
    deer_bench = asset_lib.place_cc0(
        "modular_street_seating", (90.0, -24.7, 0.02), col,
        variant="charcoal_teak", yaw=0.0, scale=1.0, tag="DECOR",
    ) if asset_lib is not None else None
    if deer_bench is None:
        am_bk = ArchMesh("DECOR_DEER_BENCH", ())
        am_bk.solid((89.12, -24.95, 0.40), (90.88, -24.45, 0.48), mats["pavilion_timber_dark"], bevel=0.008)
        am_bk.solid((89.12, -24.51, 0.56), (90.88, -24.45, 0.96), mats["metal_dark"], bevel=0.006)
        am_bk.solid((89.20, -24.93, 0.0), (89.28, -24.47, 0.40), mats["metal_dark"], bevel=0.004)
        am_bk.solid((90.72, -24.93, 0.0), (90.80, -24.47, 0.40), mats["metal_dark"], bevel=0.004)
        objs.append(_finish_obj(am_bk, "DECOR_DEER_BENCH", col, tri_limit=240))

    return objs


# ---------------------------------------------------------------------------
# B. Gull-Wing / Twin-Bay Fan-Truss Rostrum Canopy, Stairs & Bleachers
# ---------------------------------------------------------------------------

def _add_pa_speaker(
    am: ArchMesh,
    center: tuple[float, float, float],
    tilt: float,
    mats: dict,
    *,
    yoke: str = "top",
    tile: float = 1.0,
) -> None:
    """Detailed line-array PA cabinet (front = local +X, width Y, height Z = 0.64 m).

    Chamfered bezel frame, recessed dark grille, dual stacked woofer drivers with trim rings,
    horn slot, horizontal ribs, side trunnion bolts and steel U-yoke (top) or rear trunnion mount.
    """
    cab = mats["pa_cabinet_black"]
    grille = mats["pa_grille_dark"]
    cone = mats["pa_cone"]
    steel = mats["metal_dark"]
    rot = (0.0, float(tilt), 0.0)
    mtx = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()

    def T(p: tuple[float, float, float]) -> Vector:
        return mtx @ Vector(p)

    def rbox(lc: tuple[float, float, float], dims: tuple[float, float, float], mat, bevel: float) -> None:
        wc = T(lc)
        _add_rotated_box(am, (wc.x, wc.y, wc.z), dims, rot, mat, bevel=bevel, tile=tile)

    # Main enclosure + chamfered perimeter bezel frame
    rbox((-0.020, 0.0, 0.0), (0.360, 0.500, 0.600), cab, 0.012)
    rbox((0.185, 0.0, 0.295), (0.055, 0.520, 0.050), cab, 0.008)
    rbox((0.185, 0.0, -0.295), (0.055, 0.520, 0.050), cab, 0.008)
    rbox((0.185, 0.235, 0.0), (0.055, 0.050, 0.540), cab, 0.008)
    rbox((0.185, -0.235, 0.0), (0.055, 0.050, 0.540), cab, 0.008)
    # Recessed dark acoustic grille (single quad facing local +X)
    am.quad(
        T((0.176, -0.210, -0.270)),
        T((0.176, 0.210, -0.270)),
        T((0.176, 0.210, 0.270)),
        T((0.176, -0.210, 0.270)),
        grille,
    )
    # Dual stacked woofer drivers (stepped concentric trim ring / cone / dust cap, recessed within bezel)
    for zc in (0.148, -0.148):
        am.cylinder(T((0.174, 0.0, zc)), T((0.192, 0.0, zc)), 0.094, 0.094, cone, segments=10, cap=True, smooth=True)
        am.cylinder(T((0.192, 0.0, zc)), T((0.198, 0.0, zc)), 0.073, 0.073, cab, segments=10, cap=True, smooth=True)
        am.cylinder(T((0.198, 0.0, zc)), T((0.207, 0.0, zc)), 0.026, 0.026, cone, segments=8, cap=True, smooth=True)
    # Central horn slot + twin slim horizontal grille ribs
    rbox((0.183, 0.0, 0.0), (0.020, 0.330, 0.072), cone, 0.004)
    rbox((0.194, 0.0, 0.0), (0.012, 0.250, 0.036), grille, 0.003)
    for zr in (0.047, -0.047):
        rbox((0.180, 0.0, zr), (0.012, 0.420, 0.011), cone, 0.002)
    # Side trunnion bolts
    for side_y in (-1.0, 1.0):
        am.cylinder(T((0.030, side_y * 0.255, 0.020)), T((0.030, side_y * 0.318, 0.020)), 0.022, 0.022, steel, segments=6)
    if yoke == "top":
        # Inverted steel U-yoke (flown under truss)
        rbox((0.020, 0.0, 0.345), (0.300, 0.600, 0.035), steel, 0.006)
        for side_y in (-1.0, 1.0):
            rbox((0.020, side_y * 0.295, 0.015), (0.300, 0.032, 0.690), steel, 0.006)


def _canopy_z(x: float, y: float) -> float:
    """Doubly-curved twin-bay PVDF tensile canopy surface (local h above terrace_z).

    Front East crest (X = -91.45) is almost horizontal & gently scalloped (7.50..7.65 m),
    with outermost triangular wingtips flaring out and dipping -0.85 m downward.
    Rear West edge (X = -100.35) sweeps down 3 taut saddle ridges to 6.35..6.55 m.
    """
    t = max(0.0, min(1.0, (x - (-100.35)) / ((-91.45) - (-100.35))))  # 0=west, 1=east
    dy = abs(y - ROSTRUM_CY)  # 0 at center spine, 9.90 at extreme wingtip
    # 3 taut saddle ridges at dy = 0, 6.0; gentle valley at dy = 3.0
    if dy <= 6.0:
        ridge_wave = math.cos(dy / 6.0 * math.pi * 2.0)  # +1 at 0 & 6, -1 at 3
        front_h = 7.575 + 0.075 * ridge_wave
        rear_h = 6.45 + 0.10 * ridge_wave
    else:
        # Outer wingtip droop beyond dy = 6.0 (down -0.85 m at dy = 9.90!)
        w = (dy - 6.0) / 3.90
        front_h = 7.65 - 0.85 * (w ** 1.35)
        rear_h = 6.55 - 0.72 * (w ** 1.35)
    # Gentle taut catenary sag between rear and front
    sag = -0.14 * math.sin(t * math.pi)
    return rear_h * (1.0 - t) + front_h * t + sag


def build_gullwing_rostrum(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    kit: PavilionRostrumKit,
    *,
    terrace_z: float = 0.90,
    asset_lib=None,
) -> list[bpy.types.Object]:
    mats = ensure_module4_materials(mats)
    objs: list[bpy.types.Object] = []
    tz = float(terrace_z)
    gx, gy = ROSTRUM_CX, ROSTRUM_CY
    px0, px1 = ROSTRUM_PODIUM_X0, ROSTRUM_PODIUM_X1
    py0, py1 = ROSTRUM_PODIUM_Y0, ROSTRUM_PODIUM_Y1

    # 1. Red-brick podium (COLLIDE_ROSTRUM_PODIUM) + chamfered deck (GROUND_ROSTRUM_DECK)
    am_pod = ArchMesh("COLLIDE_ROSTRUM_PODIUM", ())
    # Concrete base trim (0.12 m H)
    am_pod.solid((px0 - 0.02, py0 - 0.02, tz - 0.02), (px1 + 0.02, py1 + 0.02, tz + 0.12), mats["concrete_dark"], bevel=0.008, tile=3.0)
    # Main podium shell (leaving 160 mm recessed east wall cavity for 4 awning windows)
    am_pod.solid((px0, py0, tz + 0.12), (px1 - 0.16, py1, tz + ROSTRUM_PODIUM_H), mats["brick_warm"], bevel=0.012, tile=2.2)
    # East brick piers & spandrels forming 4 real 160 mm recessed window bays (Y=-19.8..-4.2, 3.50 x 0.66 m, h=1.46..2.12)
    win_centers = (-17.85, -13.95, -10.05, -6.15)
    win_hw = 1.75
    win_z0, win_z1 = tz + 1.46, tz + 2.12
    # Lower east brick band (h=0.12..1.46)
    am_pod.solid((px1 - 0.16, py0, tz + 0.12), (px1, py1, win_z0), mats["brick_warm"], bevel=0.008, tile=2.2)
    # Upper east brick band (h=2.12..3.20)
    am_pod.solid((px1 - 0.16, py0, win_z1), (px1, py1, tz + ROSTRUM_PODIUM_H), mats["brick_warm"], bevel=0.008, tile=2.2)
    # Brick piers between windows
    cur_y = py0
    for wy in win_centers:
        if wy - win_hw > cur_y + 0.01:
            am_pod.solid((px1 - 0.16, cur_y, win_z0), (px1, wy - win_hw, win_z1), mats["brick_warm"], bevel=0.006, tile=2.2)
        # Sloped pale-stone sill
        am_pod.solid((px1 - 0.18, wy - win_hw - 0.03, win_z0 - 0.045), (px1 + 0.03, wy + win_hw + 0.03, win_z0 + 0.01), mats["stone_light"], bevel=0.006)
        cur_y = wy + win_hw
    if cur_y < py1 - 0.01:
        am_pod.solid((px1 - 0.16, cur_y, win_z0), (px1, py1, win_z1), mats["brick_warm"], bevel=0.006, tile=2.2)
    objs.append(_finish_obj(am_pod, "COLLIDE_ROSTRUM_PODIUM", col, tri_limit=2200))

    # Podium proxy (leaves stair top openings clear)
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_BASE", (px0, py0, tz), (px1, py1, tz + ROSTRUM_PODIUM_H), mats, col))

    # Terrace deck slab (GROUND_ROSTRUM_DECK, h = 3.20..3.44 m)
    am_deck = ArchMesh("GROUND_ROSTRUM_DECK", ())
    am_deck.solid((-99.95, -21.20, tz + ROSTRUM_PODIUM_H), (-92.95, -2.80, tz + ROSTRUM_DECK_H), mats["stone_light"], bevel=0.020, tile=2.5)
    objs.append(_finish_obj(am_deck, "GROUND_ROSTRUM_DECK", col, tri_limit=240))

    # 2. Details: awning windows, LED bezel, glass guardrail, furniture, PA towers, banner, mini-goals
    am_det = ArchMesh("DECOR_ROSTRUM_DETAILS", ())
    # 4 recessed awning window frames, 2 mullions, dark backing & 20-deg tilted open reflective sashes
    for wy in win_centers:
        # Dark recessed interior cavity
        am_det.quad(
            (px1 - 0.155, wy - win_hw, win_z0), (px1 - 0.155, wy + win_hw, win_z0),
            (px1 - 0.155, wy + win_hw, win_z1), (px1 - 0.155, wy - win_hw, win_z1),
            mats["couplet_black"],
        )
        # Outer dark aluminum perimeter frame
        am_det.solid((px1 - 0.08, wy - win_hw, win_z1 - 0.05), (px1 - 0.02, wy + win_hw, win_z1), mats["metal_dark"], bevel=0.003)
        am_det.solid((px1 - 0.08, wy - win_hw, win_z0), (px1 - 0.02, wy + win_hw, win_z0 + 0.05), mats["metal_dark"], bevel=0.003)
        for dm in (-win_hw, -win_hw / 3.0, win_hw / 3.0, win_hw):
            am_det.solid((px1 - 0.08, wy + dm - 0.025, win_z0), (px1 - 0.02, wy + dm + 0.025, win_z1), mats["metal_dark"], bevel=0.003)
        # 3 top-hung 20 deg open awning sashes per bay: dark aluminum frame + reflective glass pane
        sash_w = (2.0 * win_hw) / 3.0 - 0.05
        tilt = math.radians(20.0)
        hinge_x = px1 - 0.035
        hinge_z = win_z1 - 0.055
        sash_h = 0.60
        ct, st = math.cos(tilt), math.sin(tilt)
        # Local -Z maps to (+sin(tilt), 0, -cos(tilt)): bottom swings outward (+X)
        cx_s = hinge_x + 0.5 * sash_h * st
        cz_s = hinge_z - 0.5 * sash_h * ct
        for si in range(3):
            sy_c = wy - win_hw + (si + 0.5) * (2.0 * win_hw / 3.0)
            _add_rotated_box(am_det, (cx_s, sy_c, cz_s), (0.028, sash_w, sash_h), (0.0, -tilt, 0.0), mats["metal_dark"], bevel=0.004)
            _add_rotated_box(am_det, (cx_s + 0.018 * ct, sy_c, cz_s + 0.018 * st), (0.008, sash_w - 0.085, sash_h - 0.085), (0.0, -tilt, 0.0), mats["glass_blue"], bevel=0.0015)

    # Framed LED banner cabinet (EXACT material name mat_rostrum_led!)
    led_y0, led_y1 = -19.80, -4.20
    led_z0, led_z1 = tz + 2.32, tz + 3.20
    am_det.solid((px1, led_y0 - 0.08, led_z1 - 0.06), (px1 + 0.14, led_y1 + 0.08, led_z1 + 0.06), mats["metal_dark"], bevel=0.008)
    am_det.solid((px1, led_y0 - 0.08, led_z0 - 0.06), (px1 + 0.14, led_y1 + 0.08, led_z0 + 0.06), mats["metal_dark"], bevel=0.008)
    am_det.solid((px1, led_y0 - 0.08, led_z0), (px1 + 0.14, led_y0, led_z1), mats["metal_dark"], bevel=0.006)
    am_det.solid((px1, led_y1, led_z0), (px1 + 0.14, led_y1 + 0.08, led_z1), mats["metal_dark"], bevel=0.006)
    am_det.solid((px1, led_y0, led_z0), (px1 + 0.10, led_y1, led_z1), mats["metal_dark"], bevel=0.004)
    # LED display quad facing +X (exact UV 0..1)
    am_det.quad(
        (px1 + 0.112, led_y0, led_z0),
        (px1 + 0.112, led_y1, led_z0),
        (px1 + 0.112, led_y1, led_z1),
        (px1 + 0.112, led_y0, led_z1),
        mats["rostrum_led"],
        uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )

    # Frameless glass guardrail wrapping ALL 4 terrace edges (leaving >= 1.25 m West entry gates!)
    rail_z0, rail_z1 = tz + ROSTRUM_DECK_H, tz + ROSTRUM_DECK_H + 1.10
    post_insts = []
    # East edge (X = -93.10, Y = -20.95..-3.05)
    for k in range(11):
        py_p = -20.95 + k * (17.90 / 10.0)
        post_insts.append(((-93.10, py_p, rail_z0), (0.0, 0.0, 0.0)))
    am_det.solid((-93.112, -20.90, rail_z0 + 0.06), (-93.088, -3.10, rail_z1 - 0.06), mats["rostrum_glass_rail"], bevel=0.003)
    am_det.cylinder((-93.10, -21.05, rail_z1), (-93.10, -2.95, rail_z1), 0.025, 0.025, mats["stainless_brushed"], segments=8)
    # North & South returns
    for ry_e in (-2.95, -21.05):
        for px_r in (-99.55, -97.95, -96.35, -94.75):
            post_insts.append(((px_r, ry_e, rail_z0), (0.0, 0.0, math.pi * 0.5)))
        am_det.solid((-99.50, ry_e - 0.012, rail_z0 + 0.06), (-93.15, ry_e + 0.012, rail_z1 - 0.06), mats["rostrum_glass_rail"], bevel=0.003)
        am_det.cylinder((-99.60, ry_e, rail_z1), (-93.10, ry_e, rail_z1), 0.025, 0.025, mats["stainless_brushed"], segments=8)
    # West back center section (Y = -19.55..-4.45 — leaves 1.50 m entry gates at BOTH stair landings!)
    for py_w in (-19.55, -17.0, -14.5, -12.0, -9.5, -7.0, -4.45):
        post_insts.append(((-99.60, py_w, rail_z0), (0.0, 0.0, 0.0)))
    am_det.solid((-99.612, -19.50, rail_z0 + 0.06), (-99.588, -4.50, rail_z1 - 0.06), mats["rostrum_glass_rail"], bevel=0.003)
    am_det.cylinder((-99.60, -19.55, rail_z1), (-99.60, -4.45, rail_z1), 0.025, 0.025, mats["stainless_brushed"], segments=8)

    post_mesh = kit.master("rostrum_post", _make_rostrum_post_mesh)
    objs.append(kit.place_grouped("INST_ARCH_ROSTRUM_POST", post_mesh, col, post_insts))

    # Tight hidden glass guardrail proxies
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_GLASS_E", (-93.14, -21.05, rail_z0), (-93.06, -2.95, rail_z1), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_GLASS_N", (-99.60, -2.99, rail_z0), (-93.10, -2.91, rail_z1), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_GLASS_S", (-99.60, -21.09, rail_z0), (-93.10, -21.01, rail_z1), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_GLASS_W", (-99.64, -19.55, rail_z0), (-99.56, -4.45, rail_z1), mats, col))

    # Terrace furniture: crimson red-velvet conference desk, lectern, 4 mic stands, 6 instanced chairs
    dz0 = tz + ROSTRUM_DECK_H
    velvet = mats["rostrum_velvet_red"]
    # Core velvet-clothed desk body (inset behind pleated skirts) + beveled dark-wood tabletop
    am_det.solid((-95.82, -16.36, dz0 + 0.02), (-94.86, -7.64, dz0 + 0.752), velvet, bevel=0.014)
    am_det.solid((-95.88, -16.47, dz0 + 0.755), (-94.74, -7.53, dz0 + 0.805), mats["pavilion_timber_dark"], bevel=0.014)
    # Slim brass edge banding inlay along the tabletop perimeter
    am_det.solid((-95.886, -16.476, dz0 + 0.762), (-94.734, -7.524, dz0 + 0.773), mats["bronze_brass"], bevel=0.002)

    def _pleat_skirt(along_y: bool, plane: float, a0: float, a1: float, out_sign: float, cycles: int) -> None:
        # 4 samples per fold cycle (0, +amp, 0, -amp) -> true sinusoidal corrugated velvet folds
        n_seg = cycles * 4
        z_bot, z_top = dz0 + 0.022, dz0 + 0.752
        amp = 0.026
        mi_v = am_det._mi(velvet)
        faces = []
        prev = None
        for k in range(n_seg + 1):
            phase = k / n_seg
            a = a0 + (a1 - a0) * phase
            d = plane + out_sign * amp * math.sin(2.0 * math.pi * cycles * phase)
            if along_y:
                vb = am_det.bm.verts.new(Vector((d, a, z_bot)))
                vt = am_det.bm.verts.new(Vector((d, a, z_top)))
            else:
                vb = am_det.bm.verts.new(Vector((a, d, z_bot)))
                vt = am_det.bm.verts.new(Vector((a, d, z_top)))
            if prev is not None:
                pb, pt = prev
                want_ccw = (out_sign > 0) if along_y else (out_sign < 0)
                faces.append(am_det._make_face([pb, vb, vt, pt] if want_ccw else [vb, pb, pt, vt], mi_v, smooth=True))
            prev = (vb, vt)
        am_det.bm.normal_update()
        am_det._box_uv_faces(faces, 1.2)

    _pleat_skirt(True, -94.82, -16.40, -7.60, 1.0, 40)    # front (east) pleated skirt
    _pleat_skirt(True, -95.86, -16.40, -7.60, -1.0, 40)   # rear (west) pleated skirt
    _pleat_skirt(False, -7.60, -95.86, -94.82, 1.0, 5)    # north end skirt
    _pleat_skirt(False, -16.40, -95.86, -94.82, -1.0, 5)  # south end skirt
    for my_m in (-14.8, -12.9, -11.1, -9.2):
        am_det.cylinder((-95.10, my_m, dz0 + 0.81), (-95.10, my_m, dz0 + 0.96), 0.008, 0.006, mats["bronze_brass"], segments=6)
        am_det.cylinder((-95.10, my_m, dz0 + 0.96), (-95.22, my_m, dz0 + 1.06), 0.006, 0.005, mats["metal_dark"], segments=6)
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_DESK", (-95.88, -16.42, dz0), (-94.78, -7.58, dz0 + 0.82), mats, col))
    # South host lectern
    am_det.solid((-95.18, -18.14, dz0), (-94.58, -17.46, dz0 + 0.06), mats["stone_light"], bevel=0.006)
    am_det.solid((-95.06, -18.02, dz0 + 0.06), (-94.70, -17.58, dz0 + 1.08), mats["int_pine_wood"], bevel=0.010)
    _add_rotated_box(am_det, (-94.88, -17.80, dz0 + 1.12), (0.58, 0.66, 0.05), (0.0, math.radians(-14.0), 0.0), mats["stone_light"], bevel=0.006)
    am_det.cylinder((-94.75, -17.80, dz0 + 1.14), (-94.75, -17.80, dz0 + 1.32), 0.007, 0.005, mats["bronze_brass"], segments=6)

    chair_mesh = kit.master("rostrum_chair", _make_rostrum_chair_mesh)
    chair_insts = [((-96.80, cy_c, dz0), (0.0, 0.0, 0.0)) for cy_c in (-15.2, -13.9, -12.6, -11.4, -10.1, -8.8)]
    objs.append(kit.place_grouped("INST_ARCH_ROSTRUM_CHAIR", chair_mesh, col, chair_insts))

    # Apron-seated twin-pole PA speaker towers OUTSIDE flanking stairs (h = 0.025..6.10 m!)
    for sy_sp, tag_pa in ((-23.35, "S"), (-0.65, "N")):
        sx_sp = -93.20
        am_det.solid((sx_sp - 0.24, sy_sp - 0.42, tz + 0.025), (sx_sp + 0.24, sy_sp + 0.42, tz + 0.30), mats["concrete_dark"], bevel=0.012)
        for dy_p in (-0.26, 0.26):
            am_det.cylinder((sx_sp, sy_sp + dy_p, tz + 0.30), (sx_sp, sy_sp + dy_p, tz + 6.10), 0.050, 0.048, mats["metal_white"], segments=8)
        for hz_c in (tz + 3.20, tz + 4.55, tz + 6.02):
            am_det.solid((sx_sp - 0.06, sy_sp - 0.31, hz_c - 0.04), (sx_sp + 0.06, sy_sp + 0.31, hz_c + 0.04), mats["metal_white"], bevel=0.005)
        # Two stacked detailed black line-array speaker enclosures (h = 4.60..5.95 m)
        for zc_pa in (tz + 4.92, tz + 5.63):
            # Horizontal steel clamp rail wrapping both poles
            am_det.solid((sx_sp - 0.078, sy_sp - 0.335, zc_pa + 0.02 - 0.038), (sx_sp + 0.078, sy_sp + 0.335, zc_pa + 0.02 + 0.038), mats["metal_dark"], bevel=0.007)
            # Side mounting arms from clamp rail to cabinet trunnion bolts
            for side_y in (-0.293, 0.293):
                am_det.solid((sx_sp + 0.040, sy_sp + side_y - 0.018, zc_pa + 0.02 - 0.026), (sx_sp + 0.305, sy_sp + side_y + 0.018, zc_pa + 0.02 + 0.026), mats["metal_dark"], bevel=0.005)
            _add_pa_speaker(am_det, (sx_sp + 0.265, sy_sp, zc_pa), 0.0, mats, yoke="rear", tile=1.0)
        objs.append(_make_proxy(f"COLLIDE_PROXY_ROSTRUM_PA_{tag_pa}", (sx_sp - 0.24, sy_sp - 0.42, tz + 0.025), (sx_sp + 0.48, sy_sp + 0.42, tz + 6.10), mats, col))

    # Aluminum-framed rear bleacher motto banner (facing +X, zero z-fighting)
    bz0, bz1 = tz + 2.24, tz + 3.06
    for by_c in (-29.8, 5.8):
        am_det.solid((-101.48, by_c - 6.22, bz0 - 0.05), (-101.42, by_c + 6.22, bz0), mats["stainless_brushed"], bevel=0.004)
        am_det.solid((-101.48, by_c - 6.22, bz1), (-101.42, by_c + 6.22, bz1 + 0.05), mats["stainless_brushed"], bevel=0.004)
        am_det.solid((-101.48, by_c - 6.22, bz0), (-101.42, by_c - 6.17, bz1), mats["stainless_brushed"], bevel=0.004)
        am_det.solid((-101.48, by_c + 6.17, bz0), (-101.42, by_c + 6.22, bz1), mats["stainless_brushed"], bevel=0.004)
        am_det.quad(
            (-101.41, by_c - 6.16, bz0),
            (-101.41, by_c + 6.16, bz0),
            (-101.41, by_c + 6.16, bz1),
            (-101.41, by_c - 6.16, bz1),
            mats["bleacher_banner"],
            uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )

    # Parked white 5-a-side mini-goals cleanly on apron clear of tier 0 (X = -92.15, Y = 3.2 & 7.5)
    for mg_y in (3.2, 7.5):
        mg_x = -92.15
        am_det.cylinder((mg_x, mg_y - 1.5, tz + 0.025), (mg_x, mg_y - 1.5, tz + 1.84), 0.045, 0.045, mats["metal_white"], segments=6)
        am_det.cylinder((mg_x, mg_y + 1.5, tz + 0.025), (mg_x, mg_y + 1.5, tz + 1.84), 0.045, 0.045, mats["metal_white"], segments=6)
        am_det.cylinder((mg_x, mg_y - 1.5, tz + 1.84), (mg_x, mg_y + 1.5, tz + 1.84), 0.045, 0.045, mats["metal_white"], segments=6)
        am_det.solid((mg_x - 0.85, mg_y - 1.5, tz + 0.025), (mg_x - 0.81, mg_y + 1.5, tz + 1.82), mats["goal_net"], bevel=0.004)
        am_det.solid((mg_x - 0.85, mg_y - 1.52, tz + 1.80), (mg_x, mg_y - 1.48, tz + 1.84), mats["metal_white"], bevel=0.004)
        am_det.solid((mg_x - 0.85, mg_y + 1.48, tz + 1.80), (mg_x, mg_y + 1.52, tz + 1.84), mats["metal_white"], bevel=0.004)

    objs.append(_finish_obj(am_det, "DECOR_ROSTRUM_DETAILS", col, tri_limit=18000))

    # 3. Twin-bay fan-truss tensile membrane canopy (DECOR_ROSTRUM_CANOPY_ROOF)
    am_can = ArchMesh("DECOR_ROSTRUM_CANOPY_ROOF", ())
    # ONE continuous smooth-shaded PVDF membrane grid across both bays (no normal seam at Y = -12)
    nx, ny = 14, 64
    x_min, x_max = -100.35, -91.45
    y_min_c, y_max_c = -21.90, -2.10
    mi_can = am_can._mi(mats["canopy_white"])
    can_faces = []
    grid_top = []
    grid_bot = []
    for ix in range(nx + 1):
        fx = x_min + (x_max - x_min) * (ix / nx)
        rt = []
        rb = []
        for iy in range(ny + 1):
            fy = y_min_c + (y_max_c - y_min_c) * (iy / ny)
            fz = tz + _canopy_z(fx, fy)
            rt.append(am_can.bm.verts.new(Vector((fx, fy, fz))))
            rb.append(am_can.bm.verts.new(Vector((fx, fy, fz - 0.06))))
        grid_top.append(rt)
        grid_bot.append(rb)
    for ix in range(nx):
        for iy in range(ny):
            can_faces.append(am_can._make_face([grid_top[ix][iy], grid_top[ix + 1][iy], grid_top[ix + 1][iy + 1], grid_top[ix][iy + 1]], mi_can, smooth=True))
            can_faces.append(am_can._make_face([grid_bot[ix][iy], grid_bot[ix][iy + 1], grid_bot[ix + 1][iy + 1], grid_bot[ix + 1][iy]], mi_can, smooth=True))
    # Perimeter edge skirt all around the continuous membrane
    for ix in range(nx):
        can_faces.append(am_can._make_face([grid_top[ix][0], grid_bot[ix][0], grid_bot[ix + 1][0], grid_top[ix + 1][0]], mi_can, smooth=False))
        can_faces.append(am_can._make_face([grid_top[ix + 1][ny], grid_bot[ix + 1][ny], grid_bot[ix][ny], grid_top[ix][ny]], mi_can, smooth=False))
    for iy in range(ny):
        can_faces.append(am_can._make_face([grid_top[0][iy + 1], grid_bot[0][iy + 1], grid_bot[0][iy], grid_top[0][iy]], mi_can, smooth=False))
        can_faces.append(am_can._make_face([grid_top[nx][iy], grid_bot[nx][iy], grid_bot[nx][iy + 1], grid_top[nx][iy + 1]], mi_can, smooth=False))
    am_can.bm.normal_update()
    am_can._box_uv_faces(can_faces, 4.0)

    # Funicular East overhang triangular steel space-truss (Y=-20.8..-3.2) following the membrane underside.
    # Top chords sit (0.06 membrane thickness + tube radius + 0.016 safety) BELOW the PVDF top surface -> ZERO piercing.
    x_te, x_tw, x_tb = -91.55, -92.60, -92.05
    r_te, r_tw, r_tb = 0.040, 0.038, 0.042

    def _truss_top_z(xx: float, yy: float, rr: float) -> float:
        return tz + _canopy_z(xx, yy) - 0.06 - rr - 0.016

    def _truss_bot_z(yy: float) -> float:
        return min(_truss_top_z(x_te, yy, r_te), _truss_top_z(x_tw, yy, r_tw)) - 0.36

    n_tr = 28
    tr_nodes = []
    for k in range(n_tr + 1):
        yy_k = -20.8 + k * (17.6 / n_tr)
        tr_nodes.append((yy_k, _truss_top_z(x_te, yy_k, r_te), _truss_top_z(x_tw, yy_k, r_tw), _truss_bot_z(yy_k)))
    for k in range(n_tr):
        ya, zte_a, ztw_a, zba = tr_nodes[k]
        yb, zte_b, ztw_b, zbb = tr_nodes[k + 1]
        # Twin upper chords + funicular bottom chord
        am_can.cylinder((x_te, ya, zte_a), (x_te, yb, zte_b), r_te, r_te, mats["metal_white"], segments=6)
        am_can.cylinder((x_tw, ya, ztw_a), (x_tw, yb, ztw_b), r_tw, r_tw, mats["metal_white"], segments=6)
        am_can.cylinder((x_tb, ya, zba), (x_tb, yb, zbb), r_tb, r_tb, mats["metal_white"], segments=6)
        # Triangular web diagonals from bottom chord node to both upper chords
        am_can.cylinder((x_tb, ya, zba), (x_te, yb, zte_b), 0.020, 0.020, mats["metal_white"], segments=5)
        am_can.cylinder((x_tb, ya, zba), (x_tw, yb, ztw_b), 0.020, 0.020, mats["metal_white"], segments=5)
        if k % 2 == 0:
            # Slim top lateral batten tying the twin upper chords
            am_can.cylinder((x_te, ya, zte_a), (x_tw, ya, ztw_a), 0.017, 0.017, mats["metal_white"], segments=5)

    # Curved paired-chord tubular steel truss arches fanning from each column pair (with diagonal web lacing)
    col_ys = (-18.0, -12.0, -6.0)
    for cy_c in col_ys:
        # Fan chord ribs reaching underside membrane along X
        for dy_fan in (-2.4, 0.0, 2.4):
            y_end = max(-20.8, min(-3.2, cy_c + dy_fan))
            p_e = (-93.60, cy_c, tz + 5.70)
            p_w = (-99.10, cy_c, tz + 5.55)
            p_et = (-91.80, y_end, tz + _canopy_z(-91.80, y_end) - 0.14)
            p_mt = (-96.20, y_end, tz + _canopy_z(-96.20, y_end) - 0.14)
            p_wt = (-100.10, y_end, tz + _canopy_z(-100.10, y_end) - 0.14)
            am_can.cylinder(p_e, p_et, 0.055, 0.042, mats["metal_white"], segments=6)
            am_can.cylinder(p_e, p_mt, 0.048, 0.038, mats["metal_white"], segments=6)
            am_can.cylinder(p_w, p_mt, 0.048, 0.038, mats["metal_white"], segments=6)
            am_can.cylinder(p_w, p_wt, 0.050, 0.038, mats["metal_white"], segments=6)
            # Paired lower chords
            low_e0 = Vector((-93.60, cy_c, tz + 5.45))
            low_w0 = Vector((-99.10, cy_c, tz + 5.32))
            low_mt = Vector((-96.20, y_end, tz + _canopy_z(-96.20, y_end) - 0.34))
            am_can.cylinder(tuple(low_e0), tuple(low_mt), 0.030, 0.026, mats["metal_white"], segments=5)
            am_can.cylinder(tuple(low_w0), tuple(low_mt), 0.030, 0.026, mats["metal_white"], segments=5)
            # Diagonal web lacing + vertical king-post struts between upper ribs and paired lower chords
            for ua, ub, la, lb in (
                (Vector(p_e), Vector(p_mt), low_e0, low_mt),
                (Vector(p_w), Vector(p_mt), low_w0, low_mt),
            ):
                for t_w in (0.22, 0.66):
                    am_can.cylinder(tuple(ua.lerp(ub, t_w)), tuple(la.lerp(lb, t_w)), 0.020, 0.020, mats["metal_white"], segments=5)
                for t_d in (0.44, 0.86):
                    am_can.cylinder(tuple(ua.lerp(ub, t_d)), tuple(la.lerp(lb, t_d - 0.22)), 0.016, 0.016, mats["metal_white"], segments=5)
    # 4 recessed soffit downlights mounted tight to membrane underside
    for ly_d in (-16.5, -13.5, -10.5, -7.5):
        ldz = tz + _canopy_z(-94.8, ly_d) - 0.085
        am_can.cylinder((-94.8, ly_d, ldz - 0.02), (-94.8, ly_d, ldz + 0.02), 0.095, 0.095, mats["metal_dark"], segments=10)
        am_can.cylinder((-94.8, ly_d, ldz - 0.025), (-94.8, ly_d, ldz - 0.012), 0.068, 0.068, mats["lamp_glow"], segments=10)
    # 2 hanging detailed dark PA line-array cabinets suspended from east space-truss bottom chord
    for sy_h in (-20.3, -3.7):
        z_b = _truss_bot_z(sy_h)
        tilt_h = math.radians(20.0)
        # U-yoke top crossbar world offset from cabinet center: (0.1368, 0.3174)
        xc_h = x_tb - 0.1368
        zc_h = z_b - 0.44
        # Truss clamp collar + drop link to U-yoke top crossbar
        am_can.solid((x_tb - 0.075, sy_h - 0.085, z_b - 0.06), (x_tb + 0.075, sy_h + 0.085, z_b + 0.06), mats["metal_dark"], bevel=0.008)
        am_can.cylinder((x_tb, sy_h, z_b - 0.055), (x_tb, sy_h, z_b - 0.115), 0.022, 0.022, mats["metal_dark"], segments=6)
        _add_pa_speaker(am_can, (xc_h, sy_h, zc_h), tilt_h, mats, yoke="top", tile=1.0)
    objs.append(_finish_obj(am_can, "DECOR_ROSTRUM_CANOPY_ROOF", col, tri_limit=26000))

    # CC0 white CCTV camera clamped to NE truss outrigger
    if asset_lib is not None:
        asset_lib.place_cc0("security_camera_01", (-91.65, -3.15, tz + 7.35), col, variant="clean_white", yaw=0.0, tag="DECOR")

    # 3+3 pin-hinge structural steel deck columns (COLLIDE_ROSTRUM_COLUMNS, NEVER poke above membrane!)
    am_rcol = ArchMesh("COLLIDE_ROSTRUM_COLUMNS", ())
    for cy_c in col_ys:
        for cx_c, h_top in ((-93.60, tz + 5.75), (-99.10, tz + 5.60)):
            am_rcol.solid((cx_c - 0.24, cy_c - 0.24, dz0), (cx_c + 0.24, cy_c + 0.24, dz0 + 0.05), mats["metal_dark"], bevel=0.008)
            # 4 anchor bolts fixing the base plate to the terrace deck
            for bx_b in (-0.18, 0.18):
                for by_b in (-0.18, 0.18):
                    am_rcol.cylinder((cx_c + bx_b, cy_c + by_b, dz0 + 0.05), (cx_c + bx_b, cy_c + by_b, dz0 + 0.082), 0.020, 0.020, mats["stainless_brushed"], segments=6)
            am_rcol.cylinder((cx_c, cy_c, dz0 + 0.05), (cx_c, cy_c, h_top), 0.14, 0.11, mats["metal_white"], segments=12, smooth=True)
            # Pin-hinge steel head casting enclosing converging fan-truss rib roots + cross pin
            am_rcol.solid((cx_c - 0.17, cy_c - 0.17, h_top - 0.12), (cx_c + 0.17, cy_c + 0.17, h_top + 0.05), mats["metal_dark"], bevel=0.010)
            am_rcol.cylinder((cx_c, cy_c - 0.225, h_top + 0.015), (cx_c, cy_c + 0.225, h_top + 0.015), 0.032, 0.032, mats["stainless_brushed"], segments=8)
    objs.append(_finish_obj(am_rcol, "COLLIDE_ROSTRUM_COLUMNS", col, tri_limit=2600))

    # 4. 18-step walkable flanking concrete stairs (GROUND_ROSTRUM_STAIRS)
    am_st = ArchMesh("GROUND_ROSTRUM_STAIRS", ())
    n_steps = 18
    riser = (ROSTRUM_DECK_H - 0.025) / n_steps  # 0.190 m <= 0.42 m!
    tread = 0.338
    for y_in, y_out, sgn in ((-3.00, -1.20, 1.0), (-21.00, -22.80, -1.0)):
        ya, yb = sorted((y_in, y_out))
        for si in range(n_steps):
            xa = -93.05 - (si + 1) * tread
            xb = -93.05 - si * tread
            z1 = tz + 0.025 + (si + 1) * riser
            am_st.solid((xa, ya, tz), (xb, yb, z1), mats["concrete_dark"], bevel=0.006, tile=2.5)
        # Level turning landing opening straight onto terrace deck
        am_st.solid((-100.40, ya, tz), (-99.134, yb, dz0), mats["stone_light"], bevel=0.010, tile=2.5)
        # Outer triangular brick cheek wall (spandrel) + sloped stone coping + 5 stanchions + inclined handrail
        y_wall_c = y_out - sgn * 0.12
        am_st.solid((-99.15, y_wall_c - 0.12, tz), (-93.05, y_wall_c + 0.12, tz + 0.55), mats["brick_warm"], bevel=0.008, tile=2.2)
        # Sloped coping beam along stair pitch
        p_bot = Vector((-93.05, y_wall_c, tz + 0.55))
        p_top = Vector((-99.15, y_wall_c, dz0 + 0.10))
        d_vec = p_top - p_bot
        l_cop = d_vec.length
        pitch_s = -math.atan2(d_vec.z, abs(d_vec.x))
        _add_rotated_box(am_st, tuple((p_bot + p_top) * 0.5), (l_cop, 0.28, 0.14), (0.0, -pitch_s, 0.0), mats["stone_light"], bevel=0.010)
        # 5 stanchions welded directly along coping centerline + continuous brushed-stainless inclined handrail
        for ki in range(5):
            tk = ki / 4.0
            pb = p_bot.lerp(p_top, tk)
            am_st.cylinder((pb.x, pb.y, pb.z + 0.06), (pb.x, pb.y, pb.z + 0.98), 0.022, 0.022, mats["stainless_brushed"], segments=6)
        am_st.cylinder((p_bot.x, p_bot.y, p_bot.z + 0.98), (p_top.x, p_top.y, p_top.z + 0.98), 0.024, 0.024, mats["stainless_brushed"], segments=8)
    objs.append(_finish_obj(am_st, "GROUND_ROSTRUM_STAIRS", col, tri_limit=2400))

    # 5. 6-tier walkable multi-tone painted concrete bleachers (GROUND_ROSTRUM_TIERS)
    am_bl = ArchMesh("GROUND_ROSTRUM_TIERS", ())
    bl_riser = 0.34  # <= 0.42 m auto-step!
    bl_tread = 0.95
    bl_x_east = -93.36
    bl_x_back = -101.60

    def _add_bleacher_zone(ya: float, yb: float, zone_mat) -> None:
        for s in range(6):
            xs_e = bl_x_east - s * bl_tread
            xs_w = bl_x_back if s == 5 else (xs_e - bl_tread - 0.02)
            z_top = tz + (s + 1) * bl_riser
            am_bl.solid((xs_w, ya, tz), (xs_e, yb, z_top), zone_mat, bevel=0.010, tile=3.0)
            # Crisp 40 mm white painted nosing stripe along riser edge
            am_bl.solid((xs_e - 0.05, ya, z_top - 0.002), (xs_e + 0.002, yb, z_top + 0.012), mats["metal_white"], bevel=0.002)

    # South bleachers: royal blue
    _add_bleacher_zone(-36.80, -22.80, mats["bleacher_blue"])
    # North bleachers: blue (-1.2..+6.3) -> olive (+6.3..+8.8) -> burgundy (+8.8..+12.8)
    _add_bleacher_zone(-1.20, 6.30, mats["bleacher_blue"])
    _add_bleacher_zone(6.30, 8.80, mats["bleacher_olive"])
    _add_bleacher_zone(8.80, 12.80, mats["bleacher_burgundy"])
    objs.append(_finish_obj(am_bl, "GROUND_ROSTRUM_TIERS", col, tri_limit=2400))

    # Rear safety fence along X = -101.55 (h = 2.04..3.16 m, INST_ARCH_ROSTRUM_RAIL + tight proxies)
    rail_mesh = kit.master("rostrum_rail", _make_rostrum_rail_bay_mesh)
    rail_z = tz + 6 * bl_riser
    rail_insts = []
    for by0 in (-36.80, -1.20):
        for k in range(10):
            rail_insts.append(((-101.55, by0 + (k + 0.5) * 1.40, rail_z), (0.0, 0.0, 0.0)))
    objs.append(kit.place_grouped("INST_ARCH_ROSTRUM_RAIL", rail_mesh, col, rail_insts))
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_RAIL_S", (-101.59, -36.80, rail_z), (-101.51, -22.80, rail_z + 1.12), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_ROSTRUM_RAIL_N", (-101.59, -1.20, rail_z), (-101.51, 12.80, rail_z + 1.12), mats, col))

    return objs


# ---------------------------------------------------------------------------
# C. Flagpole Ceremonial Platform (STRICTLY LOCKED to livingWorld.ts polePos!)
# ---------------------------------------------------------------------------

def build_flagpole_plaza(
    layout: dict,
    mats: dict,
    col: bpy.types.Collection,
    kit: PavilionRostrumKit,
    *,
    terrace_z: float = 0.90,
) -> list[bpy.types.Object]:
    mats = ensure_module4_materials(mats)
    objs: list[bpy.types.Object] = []
    tz = float(terrace_z)
    fx, fy = FLAG_CX, FLAG_CY

    # 1. Walkable 3-level deep-crimson polished granite dais (GROUND_FLAG_PLATFORM; risers 0.225 / 0.225 / 0.28 m <= 0.42 m!)
    # V3 A5 / P1-5: the old pale-granite dais read as a blank white slab; deep-red granite restores the
    # ceremonial look of v2_P011149 and gives the tilted school-name plaque a dark, contrasty host.
    am_dais = ArchMesh("GROUND_FLAG_PLATFORM", ())
    am_dais.solid((fx - 5.70, fy - 2.30, tz - 0.02), (fx + 5.70, fy + 2.30, tz + 0.225), mats["crimson_pedestal"], bevel=0.012, tile=2.5)
    am_dais.solid((fx - 5.20, fy - 2.00, tz + 0.225), (fx + 5.20, fy + 2.00, tz + 0.450), mats["crimson_pedestal"], bevel=0.012, tile=2.5)
    am_dais.solid((fx - 4.20, fy - 1.44, tz + 0.450), (fx + 4.20, fy + 1.44, tz + 0.730), mats["crimson_pedestal"], bevel=0.012, tile=2.5)
    objs.append(_finish_obj(am_dais, "GROUND_FLAG_PLATFORM", col, tri_limit=480))

    # 1b. Tilted 35 deg emblem + school-name plaque inset into the middle ceremonial step
    #     (school_sign_flagpole.png 512x128 -> mat_flagpole_plaque, hits TIER3_TEXT_LINE_RE "school_sign*").
    am_plq = ArchMesh("DECOR_FLAG_PLAQUE", ())
    _tilt = math.radians(35.0)
    _sdir = Vector((0.0, math.cos(_tilt), math.sin(_tilt)))   # up-slope direction (north + up)
    _ndir = Vector((0.0, -math.sin(_tilt), math.cos(_tilt)))  # outward face normal (south + up)
    _ex = Vector((1.0, 0.0, 0.0))
    _half_w = 0.80      # 1.60 m wide plaque (4:1 -> matches the 512x128 artwork)
    _slope_len = 0.38   # 0.38 m along the slope
    _thick = 0.045
    # Lower edge is seated 30 mm into the middle-step tread; the upper edge lands right under the
    # white parapet base, so the plate reads as leaning on the step instead of floating.
    _lower = Vector((fx, fy - 2.00, tz + 0.225 - 0.030))
    _c = _lower + _sdir * (_slope_len * 0.5)
    _pf = [
        _c - _ex * _half_w - _sdir * (_slope_len * 0.5),
        _c + _ex * _half_w - _sdir * (_slope_len * 0.5),
        _c + _ex * _half_w + _sdir * (_slope_len * 0.5),
        _c - _ex * _half_w + _sdir * (_slope_len * 0.5),
    ]
    _pb = [p - _ndir * _thick for p in _pf]
    am_plq.quad(_pf[0], _pf[1], _pf[2], _pf[3], mats["flagpole_plaque"],
                uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    am_plq.quad(_pb[3], _pb[2], _pb[1], _pb[0], mats["stainless_brushed"])
    for _i in range(4):
        _j = (_i + 1) % 4
        am_plq.quad(_pf[_i], _pb[_i], _pb[_j], _pf[_j], mats["stainless_brushed"])
    objs.append(_finish_obj(am_plq, "DECOR_FLAG_PLAQUE", col, tri_limit=64))

    # 2. Winged white ceremonial parapet + 4 non-clipping corner bollards
    am_par = ArchMesh("DECOR_FLAG_PLATFORM", ())
    z_s2 = tz + 0.450  # 1.35 m
    # South parapet Y = -54.05, X = [-63.20, -54.80] (cleanly inside corner bollards at ±4.65 m!)
    am_par.solid((-63.20, -54.22, z_s2), (-54.80, -53.88, z_s2 + 1.00), mats["stone_light"], bevel=0.010, tile=2.5)
    # Beveled overhanging coping
    am_par.solid((-63.24, -54.26, z_s2 + 0.98), (-54.76, -53.84, z_s2 + 1.05), mats["stone_light"], bevel=0.010, tile=2.5)
    # 7 chamfered pilasters + 6 recessed relief panels
    for pi in range(7):
        px_p = -63.10 + pi * (8.20 / 6.0)
        am_par.solid((px_p - 0.11, -53.90, z_s2), (px_p + 0.11, -53.83, z_s2 + 0.98), mats["stone_light"], bevel=0.008)
        if pi < 6:
            cx_b = px_p + (8.20 / 12.0)
            am_par.solid((cx_b - 0.48, -53.89, z_s2 + 0.14), (cx_b + 0.48, -53.85, z_s2 + 0.84), mats["concrete_dark"], bevel=0.006)
    # 4 corner stone bollards (0.48 x 0.48 x 0.72 m, Z_world = 1.35..2.07 m, chamfered caps)
    for bi, (bx_b, by_b) in enumerate(FLAG_BOLLARD_COORDS):
        am_par.solid((bx_b - 0.24, by_b - 0.24, z_s2), (bx_b + 0.24, by_b + 0.24, z_s2 + 0.66), mats["stone_light"], bevel=0.012)
        am_par.solid((bx_b - 0.26, by_b - 0.26, z_s2 + 0.66), (bx_b + 0.26, by_b + 0.26, z_s2 + 0.72), mats["stone_light"], bevel=0.012)
        objs.append(_make_proxy(f"COLLIDE_PROXY_FLAG_BOLLARD_{bi}", (bx_b - 0.26, by_b - 0.26, z_s2), (bx_b + 0.26, by_b + 0.26, z_s2 + 0.72), mats, col))
    objs.append(_make_proxy("COLLIDE_PROXY_FLAG_PARAPET", (-63.24, -54.26, z_s2), (-54.76, -53.84, z_s2 + 1.05), mats, col))
    objs.append(_finish_obj(am_par, "DECOR_FLAG_PLATFORM", col, tri_limit=1400))

    # 3. Three tapered stainless flagpoles strictly locked to livingWorld.ts polePos!
    z_plinth = tz + 0.730  # 1.63 m
    pole_names = ("BLUE", "CHINA", "WHITE")
    for idx, (px, top_z, hoist_z, orb_z, pname) in enumerate(zip(FLAG_POLE_XS, FLAG_POLE_TOP_Z, FLAG_HOIST_Z, FLAG_ORB_Z, pole_names)):
        am_p = ArchMesh(f"DECOR_FLAG_SHAFT_{pname}", ())
        # Bolted circular stainless base flange (Ø 0.36 x 0.025 m, 6 hex bolts)
        am_p.cylinder((px, fy, z_plinth), (px, fy, z_plinth + 0.025), 0.18, 0.18, mats["stainless_brushed"], segments=14, smooth=True)
        for bi in range(6):
            ba = bi * math.pi / 3.0
            am_p.cylinder((px + 0.145 * math.cos(ba), fy + 0.145 * math.sin(ba), z_plinth + 0.025), (px + 0.145 * math.cos(ba), fy + 0.145 * math.sin(ba), z_plinth + 0.045), 0.012, 0.012, mats["metal_dark"], segments=6)
        # Tapered decorative base boot (0.28 m H)
        am_p.cylinder((px, fy, z_plinth + 0.025), (px, fy, z_plinth + 0.305), 0.13, 0.088, mats["stainless_brushed"], segments=14, smooth=True)
        # Smooth 16-segment tapered shaft strictly ending at top_z ([14.85, 16.55, 14.85])
        am_p.cylinder((px, fy, z_plinth + 0.305), (px, fy, top_z), 0.088, 0.045, mats["stainless_brushed"], segments=16, smooth=True)
        # Coaxial hoist collar ring strictly at livingWorld.ts polePos Z ([14.73, 16.43, 14.73])
        am_p.cylinder((px, fy, hoist_z - 0.025), (px, fy, hoist_z + 0.025), 0.068, 0.068, mats["bronze_brass"], segments=12, smooth=True)
        # External halyard cleat at Z_world = 2.80 m
        am_p.solid((px - 0.11, fy - 0.04, 2.68), (px - 0.075, fy + 0.04, 2.92), mats["stainless_brushed"], bevel=0.004)
        # Smooth golden-chrome finial orb (r = 0.13 m) centered at [14.97, 16.67, 14.97]
        _add_uv_sphere(am_p, (px, fy, orb_z), (0.13, 0.13, 0.13), mats["bronze_brass"], seg_u=14, seg_v=9)
        objs.append(_finish_obj(am_p, f"DECOR_FLAG_SHAFT_{pname}", col, tri_limit=1200))
        objs.append(_make_proxy(f"COLLIDE_PROXY_FLAG_POLE_{pname}", (px - 0.18, fy - 0.18, z_plinth), (px + 0.18, fy + 0.18, z_plinth + 3.0), mats, col))

    return objs
