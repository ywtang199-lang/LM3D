"""Beveled, photo-grounded procedural prop masters for the V2 campus upgrade.

Every master is built ONCE on a clean bmesh (bevels, curves and normal fixes are
baked into the master mesh; no modifiers remain), materials are bound to Mesh
DATA, and the pivot is bottom-center (0, 0, 0) with the exact target height
baked in. Placed instances only ever reference these shared Mesh datablocks via
``common.place_instance`` so Blender exports true shared meshes / GPU instances.

Masters provided:
  * ``bicycle``             — 5 frame-color variants (9990–1,400 tris each)
  * ``piano``               — chamfered upright piano 1.54×0.62×1.32 m
  * ``street_lamp_double``  — modern charcoal double-arm boulevard lamp 4.9 m
  * ``street_lamp_bollard`` — modern charcoal garden bollard 0.72 m
  * ``street_lamp_pathway`` — modern charcoal single-pole disc pathway lamp 3.6 m

Photo grounding (docs/V2_VISUAL_GROUNDING.md):
  Campus fixtures are 2020s dark-charcoal (#24282C) municipal designs — Poly Haven
  ``street_lamp_01``/``02`` are Victorian cast-iron lanterns and are intentionally
  NOT used. Bicycles reuse the exact five school bike-shed frame colors.
"""
from __future__ import annotations

import math
from typing import Iterable
import bpy
import bmesh
from mathutils import Matrix, Vector

from .common import assign_materials_to_mesh, link_object, mesh_triangle_count, normalize_mesh_bottom_center

BICYCLE_COLORS = ("navy_accent", "metal_dark", "metal_white", "rim_orange", "brick_dark")

# Target heights normalized (bottom-center pivot) once on each master.
MASTER_HEIGHTS = {
    "bicycle": 1.08,
    "piano": 1.32,
    "street_lamp_double": 4.9,
    "street_lamp_bollard": 0.72,
    "street_lamp_pathway": 3.6,
    "recycling_bin_pair": 0.94,
}


class _MasterBM:
    """Small bmesh helper: materials by index, beveled boxes, tubes, tori, smooth control."""

    def __init__(self, name: str, materials: list[bpy.types.Material]):
        self.name = name
        self.materials = materials
        self.mat_index = {}
        for i, m in enumerate(materials):
            self.mat_index[m.name] = i
            if m.name.startswith("mat_"):
                self.mat_index.setdefault(m.name[4:], i)
        self.bm = bmesh.new()
        self.tile = 1.0

    def _mi(self, mat) -> int:
        if isinstance(mat, str):
            return self.mat_index[mat]
        return self.mat_index[mat.name]

    def box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        mat,
        bevel: float = 0.0,
        segments: int = 1,
        rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> list[bmesh.types.BMFace]:
        sx, sy, sz = size
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot[2], 4, "Z")
            @ Matrix.Rotation(rot[1], 4, "Y")
            @ Matrix.Rotation(rot[0], 4, "X")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        idx = self._mi(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = False
        if bevel > 0.0:
            edges = list({e for f in faces for e in f.edges})
            bev = bmesh.ops.bevel(
                self.bm,
                geom=edges,
                offset=float(bevel),
                offset_type="OFFSET",
                segments=int(segments),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
                material=-1,
                loop_slide=True,
            )
            for f in bev.get("faces", []):
                f.material_index = idx
                f.smooth = False
        self.bm.normal_update()
        return faces

    def tube(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        r0: float,
        r1: float,
        mat,
        segments: int = 6,
        cap_ends: bool = True,
        smooth: bool = True,
    ) -> list[bmesh.types.BMFace]:
        a = Vector(p0)
        b = Vector(p1)
        d = b - a
        length = d.length
        if length < 1e-6:
            return []
        rot = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        m = Matrix.Translation((a + b) * 0.5) @ rot
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=bool(cap_ends),
            cap_tris=False,
            segments=int(segments),
            radius1=float(r0),
            radius2=float(r1),
            depth=float(length),
            matrix=m,
        )
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        idx = self._mi(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = smooth and len(f.verts) <= 4
        self.bm.normal_update()
        return faces

    def cylinder(
        self,
        center: tuple[float, float, float],
        radius_bottom: float,
        radius_top: float,
        depth: float,
        mat,
        segments: int = 8,
        rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
        cap_ends: bool = True,
        smooth: bool = True,
    ) -> list[bmesh.types.BMFace]:
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot[2], 4, "Z")
            @ Matrix.Rotation(rot[1], 4, "Y")
            @ Matrix.Rotation(rot[0], 4, "X")
        )
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=bool(cap_ends),
            cap_tris=False,
            segments=int(segments),
            radius1=float(radius_bottom),
            radius2=float(radius_top),
            depth=float(depth),
            matrix=m,
        )
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        idx = self._mi(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = smooth and len(f.verts) <= 4
        self.bm.normal_update()
        return faces

    def torus_wheel(
        self,
        center: tuple[float, float, float],
        major_r: float,
        minor_r: float,
        major_seg: int,
        minor_seg: int,
        mat,
    ) -> list[bmesh.types.BMFace]:
        """Torus lying in the YZ plane (axle along X) for bicycle tires / rims."""
        idx = self._mi(mat)
        cx, cy, cz = center
        ring: list[list[bmesh.types.BMVert]] = []
        for i in range(major_seg):
            u = 2.0 * math.pi * i / major_seg
            cu, su = math.cos(u), math.sin(u)
            row = []
            for j in range(minor_seg):
                v = 2.0 * math.pi * j / minor_seg
                r = major_r + minor_r * math.cos(v)
                x = cx + minor_r * math.sin(v)
                y = cy + r * cu
                z = cz + r * su
                row.append(self.bm.verts.new((x, y, z)))
            ring.append(row)
        faces = []
        for i in range(major_seg):
            i2 = (i + 1) % major_seg
            for j in range(minor_seg):
                j2 = (j + 1) % minor_seg
                f = self.bm.faces.new((ring[i][j], ring[i][j2], ring[i2][j2], ring[i2][j]))
                f.material_index = idx
                f.smooth = True
                faces.append(f)
        self.bm.normal_update()
        return faces

    def finish(self, storage_col: bpy.types.Collection, target_height: float | None = None) -> bpy.types.Object:
        # Deterministic box UVs (needed for clean glTF attributes even on solid materials).
        uv = self.bm.loops.layers.uv.get("UVMap") or self.bm.loops.layers.uv.new("UVMap")
        inv = 1.0 / max(self.tile, 1e-4)
        for f in self.bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * inv, co.y * inv
                elif ax >= ay:
                    u, v = co.y * inv, co.z * inv
                else:
                    u, v = co.x * inv, co.z * inv
                loop[uv].uv = (u, v)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        mesh = bpy.data.meshes.new(self.name)
        # Populate material slots BEFORE bm.to_mesh() so multi-material face indices are preserved
        # (calling mesh.materials.clear() after to_mesh() resets all polygon material_index values to 0).
        for m in self.materials:
            if m is not None:
                mesh.materials.append(m)
        self.bm.to_mesh(mesh)
        self.bm.free()
        normalize_mesh_bottom_center(mesh, target_height=target_height, matrix=None)
        obj = bpy.data.objects.new(self.name, mesh)
        link_object(obj, storage_col)
        obj.hide_render = True
        return obj


# ---------------------------------------------------------------------------
# Bicycle master (front = -Y; wheels Ø 0.66 m; bottom at Z = 0; H = 1.08 m)
# ---------------------------------------------------------------------------

def _build_bicycle_mesh(name: str, frame_mat: bpy.types.Material, mats: dict[str, bpy.types.Material]):
    materials = [frame_mat, mats["bike_rubber"], mats["bike_alloy"], mats["bike_saddle"], mats["metal_dark"]]
    frame, rubber, alloy, saddle, dark = ("frame", "bike_rubber", "bike_alloy", "bike_saddle", "metal_dark")
    # Register frame material name in index map (it may differ per variant).
    mb = _MasterBM(name, materials)
    mb.mat_index[frame_mat.name] = 0
    mb.mat_index["__frame__"] = 0
    frame = "__frame__"

    for wy in (-0.53, 0.53):
        wc = (0.0, wy, 0.33)
        # Tire (Ø 0.66 m outer) + alloy rim + hub + 8 radial spokes (hollow spoke clearance!)
        mb.torus_wheel(wc, 0.304, 0.026, 20, 5, rubber)
        mb.torus_wheel(wc, 0.286, 0.010, 16, 4, alloy)
        mb.cylinder(wc, 0.026, 0.026, 0.085, alloy, segments=6, rot=(0.0, math.pi * 0.5, 0.0))
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0 + 0.2
            sx = 0.022 if k % 2 == 0 else -0.022
            rim_p = (0.0, wy + math.cos(a) * 0.286, 0.33 + math.sin(a) * 0.286)
            hub_p = (sx, wy + math.cos(a) * 0.024, 0.33 + math.sin(a) * 0.024)
            mb.tube(hub_p, rim_p, 0.0032, 0.0032, alloy, segments=3, cap_ends=False)

    # Diamond tubular frame (Ø 0.032–0.038 m, 6-sided smooth)
    bb = (0.0, 0.02, 0.30)
    st_top = (0.0, 0.225, 0.875)
    ht_bot = (0.0, -0.445, 0.655)
    ht_top = (0.0, -0.385, 0.870)
    mb.tube(bb, st_top, 0.018, 0.016, frame, segments=6)
    mb.tube((0.0, 0.205, 0.82), (0.0, -0.385, 0.82), 0.016, 0.016, frame, segments=6)
    mb.tube(ht_bot, bb, 0.017, 0.019, frame, segments=6)
    mb.tube(ht_bot, ht_top, 0.021, 0.021, frame, segments=6)
    for side in (-1.0, 1.0):
        mb.tube((side * 0.034, -0.435, 0.67), (side * 0.045, -0.53, 0.33), 0.012, 0.009, frame, segments=5)
        mb.tube((side * 0.036, 0.03, 0.30), (side * 0.045, 0.53, 0.33), 0.010, 0.008, frame, segments=4)
        mb.tube((side * 0.022, 0.215, 0.84), (side * 0.045, 0.53, 0.33), 0.009, 0.007, frame, segments=4)

    # Stem + swept commuter handlebar + dark rubber grips (top Z = 1.08 m)
    mb.tube((0.0, -0.38, 0.87), (0.0, -0.425, 1.02), 0.014, 0.013, alloy, segments=5)
    mb.tube((-0.19, -0.45, 1.045), (0.19, -0.45, 1.045), 0.012, 0.012, alloy, segments=5)
    for side in (-1.0, 1.0):
        mb.tube((side * 0.19, -0.45, 1.045), (side * 0.25, -0.405, 1.055), 0.012, 0.012, alloy, segments=5)
        mb.tube((side * 0.25, -0.405, 1.055), (side * 0.285, -0.33, 1.060), 0.012, 0.012, alloy, segments=5)
        mb.tube((side * 0.262, -0.394, 1.057), (side * 0.285, -0.33, 1.060), 0.018, 0.018, saddle, segments=6)

    # Saddle + seatpost
    mb.tube((0.0, 0.225, 0.875), (0.0, 0.232, 0.905), 0.013, 0.013, alloy, segments=5)
    mb.box((0.0, 0.235, 0.915), (0.155, 0.19, 0.05), saddle, bevel=0.018)
    mb.box((0.0, 0.10, 0.915), (0.065, 0.15, 0.04), saddle, bevel=0.014)

    # Chainring + cranks + pedals (right side X+, left side X-)
    mb.cylinder((0.046, 0.02, 0.30), 0.092, 0.092, 0.006, alloy, segments=12, rot=(0.0, math.pi * 0.5, 0.0))
    mb.tube((0.062, 0.02, 0.30), (0.078, -0.055, 0.19), 0.009, 0.008, alloy, segments=4)
    mb.tube((-0.062, 0.02, 0.30), (-0.078, 0.095, 0.41), 0.009, 0.008, alloy, segments=4)
    mb.box((0.105, -0.055, 0.19), (0.09, 0.07, 0.018), rubber, bevel=0.004)
    mb.box((-0.105, 0.095, 0.41), (0.09, 0.07, 0.018), rubber, bevel=0.004)

    # Kickstand leaning to ground at Z = 0
    mb.tube((-0.04, 0.14, 0.28), (-0.14, 0.22, 0.0), 0.008, 0.008, dark, segments=4)

    return mb


def _build_bicycle_master(name: str, frame_mat, mats, storage_col) -> bpy.types.Object:
    mb = _build_bicycle_mesh(name, frame_mat, mats)
    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["bicycle"])


# ---------------------------------------------------------------------------
# Upright piano master (front = -Y; 1.54 × 0.62 × 1.32 m; 52 white + 36 black keys)
# ---------------------------------------------------------------------------

def _build_piano_master(name: str, mats: dict[str, bpy.types.Material], storage_col) -> bpy.types.Object:
    materials = [
        mats["piano_black"],
        mats["piano_ivory"],
        mats["piano_ebony"],
        mats["int_brass"],
        mats["piano_paper"],
    ]
    mb = _MasterBM(name, materials)
    black, ivory, ebony, brass, paper = ("piano_black", "piano_ivory", "piano_ebony", "int_brass", "piano_paper")

    # Main chamfered upright case (y -0.115..+0.305, z 0.06..1.30)
    mb.box((0.0, 0.095, 0.68), (1.52, 0.42, 1.24), black, bevel=0.012)
    # Overhanging top lid + lower plinth rail
    mb.box((0.0, 0.105, 1.295), (1.54, 0.44, 0.05), black, bevel=0.010)
    mb.box((0.0, 0.095, 0.10), (1.50, 0.40, 0.08), black, bevel=0.010)
    # Recessed decorative front molding panels (upper & lower)
    mb.box((0.0, -0.124, 1.075), (1.16, 0.024, 0.28), black, bevel=0.008)
    mb.box((0.0, -0.124, 0.865), (1.16, 0.024, 0.12), black, bevel=0.006)
    # Side pilasters framing the front panel
    for side in (-1.0, 1.0):
        mb.box((side * 0.665, -0.118, 0.97), (0.11, 0.032, 0.44), black, bevel=0.008)

    # Side cheek consoles, front legs, toe blocks
    for side in (-1.0, 1.0):
        mb.box((side * 0.735, -0.215, 0.73), (0.06, 0.21, 0.14), black, bevel=0.012)
        mb.box((side * 0.715, -0.28, 0.36), (0.072, 0.072, 0.56), black, bevel=0.008)
        mb.box((side * 0.715, 0.285, 0.085), (0.08, 0.06, 0.05), black, bevel=0.008)
        # 4 brass casters (z 0..0.06) — front pair under legs, rear pair under toe blocks
        mb.cylinder((side * 0.715, -0.285, 0.028), 0.028, 0.028, 0.034, brass, segments=8, rot=(0.0, math.pi * 0.5, 0.0))
        mb.cylinder((side * 0.665, 0.285, 0.028), 0.028, 0.028, 0.034, brass, segments=8, rot=(0.0, math.pi * 0.5, 0.0))

    # Keybed, dark key-floor, red felt strip, front key slip
    mb.box((0.0, -0.165, 0.695), (1.44, 0.30, 0.07), black, bevel=0.008)
    mb.box((0.0, -0.175, 0.727), (1.39, 0.27, 0.02), black)
    mb.box((0.0, -0.305, 0.705), (1.47, 0.03, 0.06), black, bevel=0.006)

    # 52 white keys (C-based layout matching 88-key piano A0..C8)
    whites = [m for m in range(21, 109) if m % 12 in (0, 2, 4, 5, 7, 9, 11)]
    assert len(whites) == 52, f"expected 52 white keys, got {len(whites)}"
    x_left, x_right = -0.62, 0.62
    kw = (x_right - x_left) / 52.0
    for i in range(52):
        cx = x_left + (i + 0.5) * kw
        mb.box((cx, -0.205, 0.751), (kw - 0.0014, 0.175, 0.026), ivory)

    # 36 raised beveled ebony keys in 2 + 3 octave groupings
    black_pitch_classes = (1, 3, 6, 8, 10)
    n_black = 0
    for m in range(21, 109):
        if m % 12 in black_pitch_classes:
            lower_white = m - 1
            wi = whites.index(lower_white)
            bx = x_left + (wi + 1) * kw
            mb.box((bx, -0.178, 0.772), (0.0135, 0.105, 0.020), ebony, bevel=0.0025)
            n_black += 1
    assert n_black == 36, f"expected 36 black keys, got {n_black}"

    # Sloped music desk + open two-page score sheet (proud in front of -0.136 molding face)
    rot_desk = (-0.21, 0.0, 0.0)
    mb.box((0.0, -0.155, 1.065), (0.76, 0.028, 0.25), black, bevel=0.005, rot=rot_desk)
    mb.box((0.0, -0.180, 0.942), (0.76, 0.036, 0.018), black, bevel=0.003)
    mb.box((-0.135, -0.174, 1.068), (0.245, 0.008, 0.20), paper, rot=rot_desk)
    mb.box((0.135, -0.174, 1.068), (0.245, 0.008, 0.20), paper, rot=rot_desk)
    # Crisp stave lines on each sheet-music page so the score reads clearly at close range
    for sx_p in (-0.135, 0.135):
        for stave_dz in (-0.055, -0.020, 0.015, 0.050):
            sy_off = -stave_dz * math.sin(-0.21)
            sz_off = stave_dz * math.cos(-0.21)
            mb.box((sx_p, -0.180 + sy_off, 1.068 + sz_off), (0.185, 0.004, 0.0035), ebony, rot=rot_desk)

    # Brass hinges (top lid + fallboard) and 3 brass pedals with lyre support
    for hx in (-0.46, 0.0, 0.46):
        mb.box((hx, -0.125, 1.283), (0.07, 0.012, 0.03), brass)
    for hx in (-0.56, 0.56):
        mb.box((hx, -0.140, 0.805), (0.05, 0.02, 0.025), brass)
    for side in (-1.0, 1.0):
        mb.box((side * 0.115, -0.09, 0.19), (0.028, 0.024, 0.26), brass)
    for px in (-0.08, 0.0, 0.08):
        mb.box((px, -0.145, 0.048), (0.044, 0.155, 0.028), brass, bevel=0.005)

    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["piano"])


# ---------------------------------------------------------------------------
# Modern charcoal street lamps (photo-grounded #24282C)
# ---------------------------------------------------------------------------

def _build_street_lamp_double(name: str, mats, storage_col) -> bpy.types.Object:
    materials = [mats["lamp_charcoal"], mats["lamp_led_warm"]]
    mb = _MasterBM(name, materials)
    dark, glow = ("lamp_charcoal", "lamp_led_warm")
    # Base flange + tapered pole
    mb.cylinder((0.0, 0.0, 0.06), 0.17, 0.15, 0.12, dark, segments=8)
    mb.cylinder((0.0, 0.0, 2.44), 0.088, 0.048, 4.64, dark, segments=8)
    mb.cylinder((0.0, 0.0, 4.72), 0.062, 0.05, 0.10, dark, segments=8)
    # Curved twin arms + finial
    for side in (-1.0, 1.0):
        mb.tube((0.0, 0.0, 4.56), (side * 0.24, 0.0, 4.76), 0.034, 0.028, dark, segments=5)
        mb.tube((side * 0.24, 0.0, 4.76), (side * 0.52, 0.0, 4.82), 0.028, 0.024, dark, segments=5)
        mb.tube((side * 0.52, 0.0, 4.82), (side * 0.62, 0.0, 4.80), 0.024, 0.020, dark, segments=5)
        # Angled flat LED head + warm emissive underside diffuser
        mb.box((side * 0.56, 0.0, 4.745), (0.36, 0.22, 0.075), dark, bevel=0.014, rot=(0.0, side * 0.12, 0.0))
        mb.box((side * 0.56, 0.0, 4.700), (0.30, 0.175, 0.016), glow, rot=(0.0, side * 0.12, 0.0))
    mb.cylinder((0.0, 0.0, 4.80), 0.052, 0.022, 0.10, dark, segments=6)
    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["street_lamp_double"])


def _build_street_lamp_pathway(name: str, mats, storage_col) -> bpy.types.Object:
    materials = [mats["lamp_charcoal"], mats["lamp_led_warm"]]
    mb = _MasterBM(name, materials)
    dark, glow = ("lamp_charcoal", "lamp_led_warm")
    mb.cylinder((0.0, 0.0, 0.045), 0.13, 0.12, 0.09, dark, segments=8)
    mb.cylinder((0.0, 0.0, 1.77), 0.062, 0.036, 3.36, dark, segments=8)
    # Thin flat circular LED disc luminaire (Ø 0.48 m) with warm under-disc lens
    mb.cylinder((0.0, 0.0, 3.49), 0.24, 0.24, 0.055, dark, segments=14)
    mb.cylinder((0.0, 0.0, 3.452), 0.205, 0.205, 0.02, glow, segments=14)
    mb.cylinder((0.0, 0.0, 3.525), 0.18, 0.14, 0.025, dark, segments=10)
    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["street_lamp_pathway"])


def _build_street_lamp_bollard(name: str, mats, storage_col) -> bpy.types.Object:
    materials = [mats["lamp_charcoal"], mats["lamp_led_warm"]]
    mb = _MasterBM(name, materials)
    dark, glow = ("lamp_charcoal", "lamp_led_warm")
    mb.cylinder((0.0, 0.0, 0.015), 0.095, 0.09, 0.03, dark, segments=10)
    mb.cylinder((0.0, 0.0, 0.305), 0.070, 0.064, 0.55, dark, segments=10)
    # Warm-glow louver ring under the mushroom cap
    mb.cylinder((0.0, 0.0, 0.53), 0.067, 0.067, 0.085, glow, segments=10)
    for k in range(4):
        a = 2.0 * math.pi * k / 4.0
        mb.box((math.cos(a) * 0.068, math.sin(a) * 0.068, 0.53), (0.02, 0.02, 0.09), dark, rot=(0.0, 0.0, a))
    # Mushroom cap (Ø 0.24 m)
    mb.cylinder((0.0, 0.0, 0.668), 0.125, 0.118, 0.05, dark, segments=10)
    mb.cylinder((0.0, 0.0, 0.705), 0.10, 0.085, 0.03, dark, segments=10)
    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["street_lamp_bollard"])


def _build_recycling_bin_pair(name: str, mats, storage_col) -> bpy.types.Object:
    """Modern Chinese campus dual-stream recycling bin (<=460 tris, curved rain hood, 0.94m tall)."""
    materials = [
        mats["bin_frame"],       # Lifted satin charcoal steel outer frame & canopy (shares metal_coated nor/rough)
        mats["bin_blue"],        # Recyclable liner
        mats["bin_green"],       # Other/organic liner
        mats["int_steel"],       # Brushed stainless throw-in rim trim
        mats["couplet_black"],   # Dark recessed throw-in aperture
        mats["metal_white"],     # Twin silver-white front classification plaques
    ]
    mb = _MasterBM(name, materials)
    frame, blue, green, steel, slot, plaque = ("bin_frame", "bin_blue", "bin_green", "int_steel", "couplet_black", "metal_white")
    mb.tile = 1.2

    # Chamfered plinth base
    mb.box((0.0, 0.0, 0.03), (0.90, 0.38, 0.06), frame, bevel=0.008)
    # Dual inner liner bodies (beveled corners)
    mb.box((-0.215, 0.0, 0.35), (0.36, 0.32, 0.58), blue, bevel=0.008)
    mb.box((0.215, 0.0, 0.35), (0.36, 0.32, 0.58), green, bevel=0.008)
    # Outer charcoal coated-steel frame uprights, center divider & back panel
    mb.box((-0.425, 0.0, 0.46), (0.045, 0.36, 0.80), frame)
    mb.box((0.425, 0.0, 0.46), (0.045, 0.36, 0.80), frame)
    mb.box((0.0, 0.0, 0.46), (0.036, 0.36, 0.80), frame)
    mb.box((0.0, 0.165, 0.46), (0.86, 0.03, 0.80), frame)
    # Brushed stainless throw-in slot trims, dark recessed apertures, color bands & silver-white classification plaques (front = -Y)
    for sx, liner_mat in ((-0.215, blue), (0.215, green)):
        mb.box((sx, -0.168, 0.655), (0.34, 0.026, 0.055), steel)
        mb.box((sx, -0.155, 0.595), (0.26, 0.030, 0.085), slot)
        mb.box((sx, -0.172, 0.728), (0.31, 0.018, 0.045), liner_mat)
        mb.box((sx, -0.168, 0.50), (0.13, 0.014, 0.10), plaque)

    # Curved arched rain-hood canopy (extruded profile along X: -0.47 .. +0.47)
    n_seg = 6
    x0, x1 = -0.47, 0.47
    y_half = 0.215
    thick = 0.024
    z_edge, z_peak = 0.835, 0.916
    prof_top: list[tuple[float, float]] = []
    prof_bot: list[tuple[float, float]] = []
    for i in range(n_seg + 1):
        t = i / n_seg
        ang = (t - 0.5) * math.pi  # -pi/2 .. +pi/2
        yy = math.sin(ang) * y_half
        zz = z_edge + math.cos(ang) * (z_peak - z_edge)
        prof_top.append((yy, zz + thick))
        prof_bot.append((yy, zz))

    f_idx = mb._mi(frame)
    left_t = [mb.bm.verts.new((x0, yy, zz)) for yy, zz in prof_top]
    right_t = [mb.bm.verts.new((x1, yy, zz)) for yy, zz in prof_top]
    left_b = [mb.bm.verts.new((x0, yy, zz)) for yy, zz in prof_bot]
    right_b = [mb.bm.verts.new((x1, yy, zz)) for yy, zz in prof_bot]
    for i in range(n_seg):
        ft = mb.bm.faces.new((left_t[i], right_t[i], right_t[i + 1], left_t[i + 1]))
        fb = mb.bm.faces.new((left_b[i + 1], right_b[i + 1], right_b[i], left_b[i]))
        ft.material_index = fb.material_index = f_idx
        ft.smooth = fb.smooth = True
    # Canopy front/back rims + end skirts
    for v_a, v_b, v_c, v_d in (
        (left_b[0], right_b[0], right_t[0], left_t[0]),
        (right_b[-1], left_b[-1], left_t[-1], right_t[-1]),
    ):
        fe = mb.bm.faces.new((v_a, v_b, v_c, v_d))
        fe.material_index = f_idx
        fe.smooth = False
    for i in range(n_seg):
        fl = mb.bm.faces.new((left_t[i], left_t[i + 1], left_b[i + 1], left_b[i]))
        fr = mb.bm.faces.new((right_t[i + 1], right_t[i], right_b[i], right_b[i + 1]))
        fl.material_index = fr.material_index = f_idx
        fl.smooth = fr.smooth = False
    mb.bm.normal_update()

    return mb.finish(storage_col, target_height=MASTER_HEIGHTS["recycling_bin_pair"])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_prop_masters(mats: dict[str, bpy.types.Material], storage_col: bpy.types.Collection) -> dict:
    """Build (once) and return all procedural beveled master templates.

    Returns a dict::

        {
          "bicycle": {color_key: master_obj, ...},
          "piano": master_obj,
          "street_lamp_double": master_obj,
          "street_lamp_bollard": master_obj,
          "street_lamp_pathway": master_obj,
          "stats": {key: tri_count, ...},
        }

    Master objects live in ``storage_col`` (never exported) with ``hide_render=True``;
    placed instances share ``master_obj.data`` directly.
    """
    masters: dict = {"bicycle": {}, "stats": {}}
    for color_key in BICYCLE_COLORS:
        frame_mat = mats[color_key]
        obj = _build_bicycle_master(f"MASTER_bicycle_{color_key}", frame_mat, mats, storage_col)
        masters["bicycle"][color_key] = obj
        masters["stats"][f"bicycle_{color_key}"] = mesh_triangle_count(obj.data)
    masters["piano"] = _build_piano_master("MASTER_piano", mats, storage_col)
    masters["street_lamp_double"] = _build_street_lamp_double("MASTER_street_lamp_double", mats, storage_col)
    masters["street_lamp_bollard"] = _build_street_lamp_bollard("MASTER_street_lamp_bollard", mats, storage_col)
    masters["street_lamp_pathway"] = _build_street_lamp_pathway("MASTER_street_lamp_pathway", mats, storage_col)
    masters["recycling_bin_pair"] = _build_recycling_bin_pair("MASTER_recycling_bin_pair", mats, storage_col)
    for key in ("piano", "street_lamp_double", "street_lamp_bollard", "street_lamp_pathway", "recycling_bin_pair"):
        masters["stats"][key] = mesh_triangle_count(masters[key].data)
    print("[prop_masters] built:", ", ".join(f"{k}={v}" for k, v in masters["stats"].items()))
    return masters
