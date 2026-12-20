"""Fast bmesh geometry helpers with world-space meter-scaled box UVs."""
from __future__ import annotations

import math
from typing import Sequence
import bpy
import bmesh
from mathutils import Matrix, Vector


def get_or_create_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_object(obj: bpy.types.Object, collection: bpy.types.Collection) -> bpy.types.Object:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def _assign_mat_index(obj_bm: bmesh.types.BMesh, faces: Sequence[bmesh.types.BMFace], mat_idx: int) -> None:
    for f in faces:
        f.material_index = mat_idx


def _box_uv_faces(bm: bmesh.types.BMesh, faces: Sequence[bmesh.types.BMFace], uv_layer, tile_size: float = 4.0) -> None:
    inv = 1.0 / max(tile_size, 1e-4)
    for f in faces:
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
            loop[uv_layer].uv = (u, v)


def _planar_uv_faces(
    bm: bmesh.types.BMesh,
    faces: Sequence[bmesh.types.BMFace],
    uv_layer,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    axis: str = "Z",
    flip_u: bool = False,
) -> None:
    dx = max(x1 - x0, 1e-5)
    dy = max(y1 - y0, 1e-5)
    for f in faces:
        for loop in f.loops:
            co = loop.vert.co
            if axis == "Z":
                u = (co.x - x0) / dx
                v = (co.y - y0) / dy
            elif axis == "Y":
                u = (co.x - x0) / dx
                v = (co.z - y0) / dy
            else:
                u = (co.y - x0) / dx
                v = (co.z - y0) / dy
            if flip_u:
                u = 1.0 - u
            loop[uv_layer].uv = (u, v)


class MeshBuilder:
    """Accumulates geometry across multiple materials into a single clean Blender mesh."""

    def __init__(self, name: str, collection: bpy.types.Collection, materials: list[bpy.types.Material]):
        self.name = name
        self.collection = collection
        self.materials = materials
        self.mat_map = {m.name: i for i, m in enumerate(materials)}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def _mat_idx(self, mat_or_name: bpy.types.Material | str) -> int:
        if isinstance(mat_or_name, str):
            return self.mat_map[mat_or_name]
        return self.mat_map[mat_or_name.name]

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        mat: bpy.types.Material | str,
        tile_size: float = 4.0,
        rot_z: float = 0.0,
        rot_x: float = 0.0,
        rot_y: float = 0.0,
    ) -> list[bmesh.types.BMFace]:
        sx, sy, sz = size
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        idx = self._mat_idx(mat)
        _assign_mat_index(self.bm, faces, idx)
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def add_box_bounds(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        mat: bpy.types.Material | str,
        tile_size: float = 4.0,
    ) -> list[bmesh.types.BMFace]:
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)
        cz = 0.5 * (z0 + z1)
        return self.add_box((cx, cy, cz), (x1 - x0, y1 - y0, z1 - z0), mat, tile_size=tile_size)

    def add_textured_quad_z(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z: float,
        mat: bpy.types.Material | str,
        flip_u: bool = False,
        flip_v: bool = False,
        double_sided: bool = False,
    ) -> list[bmesh.types.BMFace]:
        v0 = self.bm.verts.new((x0, y0, z))
        v1 = self.bm.verts.new((x1, y0, z))
        v2 = self.bm.verts.new((x1, y1, z))
        v3 = self.bm.verts.new((x0, y1, z))
        f = self.bm.faces.new((v0, v1, v2, v3))
        f.material_index = self._mat_idx(mat)
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        if flip_u:
            uvs = [(1.0 - u, v) for u, v in uvs]
        if flip_v:
            uvs = [(u, 1.0 - v) for u, v in uvs]
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv_layer].uv = uv
        out = [f]
        if double_sided:
            f2 = self.bm.faces.new((v3, v2, v1, v0))
            f2.material_index = f.material_index
            for loop, uv in zip(f2.loops, reversed(uvs)):
                loop[self.uv_layer].uv = uv
            out.append(f2)
        return out

    def add_textured_panel_y(
        self,
        x0: float,
        x1: float,
        y: float,
        z0: float,
        z1: float,
        mat: bpy.types.Material | str,
        facing: str = "-Y",
    ) -> bmesh.types.BMFace:
        if facing == "-Y":
            verts = [
                self.bm.verts.new((x0, y, z0)),
                self.bm.verts.new((x1, y, z0)),
                self.bm.verts.new((x1, y, z1)),
                self.bm.verts.new((x0, y, z1)),
            ]
        else:
            verts = [
                self.bm.verts.new((x1, y, z0)),
                self.bm.verts.new((x0, y, z0)),
                self.bm.verts.new((x0, y, z1)),
                self.bm.verts.new((x1, y, z1)),
            ]
        f = self.bm.faces.new(verts)
        f.material_index = self._mat_idx(mat)
        for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
            loop[self.uv_layer].uv = uv
        return f

    def add_textured_panel_x(
        self,
        x: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        mat: bpy.types.Material | str,
        facing: str = "+X",
    ) -> bmesh.types.BMFace:
        if facing == "+X":
            verts = [
                self.bm.verts.new((x, y0, z0)),
                self.bm.verts.new((x, y1, z0)),
                self.bm.verts.new((x, y1, z1)),
                self.bm.verts.new((x, y0, z1)),
            ]
        else:
            verts = [
                self.bm.verts.new((x, y1, z0)),
                self.bm.verts.new((x, y0, z0)),
                self.bm.verts.new((x, y0, z1)),
                self.bm.verts.new((x, y1, z1)),
            ]
        f = self.bm.faces.new(verts)
        f.material_index = self._mat_idx(mat)
        for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
            loop[self.uv_layer].uv = uv
        return f

    def add_cylinder(
        self,
        center: tuple[float, float, float],
        radius_bottom: float,
        radius_top: float,
        depth: float,
        segments: int,
        mat: bpy.types.Material | str,
        rot_x: float = 0.0,
        rot_y: float = 0.0,
        rot_z: float = 0.0,
        tile_size: float = 3.0,
        cap_ends: bool = True,
    ) -> list[bmesh.types.BMFace]:
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
        )
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=cap_ends,
            cap_tris=False,
            segments=segments,
            radius1=radius_bottom,
            radius2=radius_top,
            depth=depth,
            matrix=m,
        )
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        _assign_mat_index(self.bm, faces, self._mat_idx(mat))
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def add_icosphere(
        self,
        center: tuple[float, float, float],
        radius_xyz: tuple[float, float, float],
        subdivisions: int,
        mat: bpy.types.Material | str,
        rot_z: float = 0.0,
        tile_size: float = 3.0,
        smooth: bool = True,
    ) -> list[bmesh.types.BMFace]:
        sx, sy, sz = radius_xyz
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdivisions, radius=1.0, matrix=m)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        _assign_mat_index(self.bm, faces, self._mat_idx(mat))
        for f in faces:
            f.smooth = smooth
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def add_prism_y(
        self,
        profile_xz: list[tuple[float, float]],
        y0: float,
        y1: float,
        mat: bpy.types.Material | str,
        tile_size: float = 5.0,
    ) -> list[bmesh.types.BMFace]:
        """Extrude a closed 2D polygon in (x, z) from y0 to y1."""
        front_verts = [self.bm.verts.new((x, y0, z)) for x, z in profile_xz]
        back_verts = [self.bm.verts.new((x, y1, z)) for x, z in profile_xz]
        faces = []
        idx = self._mat_idx(mat)
        f_front = self.bm.faces.new(front_verts)
        f_front.material_index = idx
        faces.append(f_front)
        f_back = self.bm.faces.new(list(reversed(back_verts)))
        f_back.material_index = idx
        faces.append(f_back)
        n = len(profile_xz)
        for i in range(n):
            j = (i + 1) % n
            f = self.bm.faces.new((front_verts[i], back_verts[i], back_verts[j], front_verts[j]))
            f.material_index = idx
            faces.append(f)
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def add_ring_strip_z(
        self,
        pts_inner: list[tuple[float, float]],
        pts_outer: list[tuple[float, float]],
        z: float,
        mat: bpy.types.Material | str,
        closed: bool = True,
        uv_repeat_along: float = 12.0,
    ) -> list[bmesh.types.BMFace]:
        assert len(pts_inner) == len(pts_outer)
        n = len(pts_inner)
        vi = [self.bm.verts.new((x, y, z)) for x, y in pts_inner]
        vo = [self.bm.verts.new((x, y, z)) for x, y in pts_outer]
        idx = self._mat_idx(mat)
        faces = []
        dist = 0.0
        count = n if closed else n - 1
        for i in range(count):
            j = (i + 1) % n
            seg_len = math.hypot(pts_inner[j][0] - pts_inner[i][0], pts_inner[j][1] - pts_inner[i][1])
            v0 = dist / uv_repeat_along
            v1 = (dist + seg_len) / uv_repeat_along
            dist += seg_len
            f = self.bm.faces.new((vi[i], vo[i], vo[j], vi[j]))
            f.material_index = idx
            for loop, uv in zip(f.loops, [(0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1)]):
                loop[self.uv_layer].uv = uv
            faces.append(f)
        return faces

    def add_filled_poly_z(
        self,
        pts: list[tuple[float, float]],
        z: float,
        mat: bpy.types.Material | str,
        tile_size: float = 6.0,
    ) -> bmesh.types.BMFace:
        verts = [self.bm.verts.new((x, y, z)) for x, y in pts]
        f = self.bm.faces.new(verts)
        f.material_index = self._mat_idx(mat)
        self.bm.normal_update()
        _box_uv_faces(self.bm, [f], self.uv_layer, tile_size=tile_size)
        return f

    def add_foliage_card(
        self,
        center: tuple[float, float, float],
        width: float,
        height: float,
        mat: bpy.types.Material | str,
        rot_z: float = 0.0,
        rot_x: float = 0.0,
        rot_y: float = 0.0,
        bend: float = 0.16,
        anchor_bottom: bool = False,
    ) -> list[bmesh.types.BMFace]:
        """Gently V-curved 2-quad botanical leaf-spray card (mapped [0,1] UV, zero flat-card stiffness!)."""
        hw = width * 0.5
        z0 = 0.0 if anchor_bottom else -height * 0.5
        z1 = height if anchor_bottom else height * 0.5
        depth = width * bend
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
        )
        local = [
            (-hw, depth, z0),
            (0.0, -depth * 0.35, z0),
            (hw, depth, z0),
            (-hw, depth, z1),
            (0.0, -depth * 0.35, z1),
            (hw, depth, z1),
        ]
        vs = [self.bm.verts.new(m @ Vector(p)) for p in local]
        idx = self._mat_idx(mat)
        f1 = self.bm.faces.new((vs[0], vs[1], vs[4], vs[3]))
        f2 = self.bm.faces.new((vs[1], vs[2], vs[5], vs[4]))
        for f, uvs in (
            (f1, [(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)]),
            (f2, [(0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0)]),
        ):
            f.material_index = idx
            f.smooth = True
            for loop, uv in zip(f.loops, uvs):
                loop[self.uv_layer].uv = uv
        return [f1, f2]

    def add_sculpted_rock(
        self,
        center: tuple[float, float, float],
        radius_xyz: tuple[float, float, float],
        subdivisions: int,
        mat: bpy.types.Material | str,
        seed: int = 1,
        rot_z: float = 0.0,
        flat_bottom: bool = True,
        flatten_south_y: float | None = None,
        flatten_north_y: float | None = None,
        tile_size: float = 2.6,
        smooth: bool = True,
    ) -> list[bmesh.types.BMFace]:
        """Organic displaced geological boulder using deterministic multi-octave trig fBM."""
        sx, sy, sz = radius_xyz
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdivisions, radius=1.0)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        cos_a, sin_a = math.cos(rot_z), math.sin(rot_z)
        cx, cy, cz = center
        s1 = seed * 1.73
        s2 = seed * 3.19
        for v in verts:
            px, py, pz = v.co.x, v.co.y, v.co.z
            # Layered natural strata & angular rock face noise
            n1 = math.sin(px * 3.1 + s1) * math.cos(py * 2.9 - s2) * math.sin(pz * 3.5 + s1 * 0.5)
            n2 = math.sin((px + py) * 5.7 + s2) * math.cos((pz - px) * 6.1 - s1)
            n3 = math.sin(pz * 7.8 + s1 * 1.3) * 0.5  # subtle horizontal sedimentary strata
            disp = 1.0 + 0.24 * n1 + 0.11 * n2 + 0.06 * n3
            lx, ly, lz = px * sx * disp, py * sy * disp, pz * sz * disp
            if flat_bottom and lz < -sz * 0.36:
                lz = -sz * 0.36 + (lz + sz * 0.36) * 0.22
            wx = cx + lx * cos_a - ly * sin_a
            wy = cy + lx * sin_a + ly * cos_a
            wz = cz + lz
            if flatten_south_y is not None and wy < flatten_south_y:
                # Subtle chiseled granite face ripple so 3D carved calligraphy embeds seamlessly
                wy = flatten_south_y + 0.028 * math.sin(wx * 2.4 + wz * 3.1) + 0.015 * math.cos(wx * 5.3 - wz * 4.2)
            if flatten_north_y is not None and wy > flatten_north_y:
                wy = flatten_north_y - 0.028 * math.sin(wx * 2.4 + wz * 3.1) - 0.015 * math.cos(wx * 5.3 - wz * 4.2)
            v.co = Vector((wx, wy, wz))
        _assign_mat_index(self.bm, faces, self._mat_idx(mat))
        for f in faces:
            f.smooth = smooth
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def add_slope_slab(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        mat: bpy.types.Material | str,
        tile_size: float = 4.0,
        axis: str = "x",
        z_bottom: float = -0.04,
    ) -> list[bmesh.types.BMFace]:
        """Solid watertight wedge/embankment slab whose top slopes linearly along X or Y."""
        if axis == "x":
            za, zb, zc, zd = z0, z1, z1, z0
        else:
            za, zb, zc, zd = z0, z0, z1, z1
        pts_bot = [(x0, y0, z_bottom), (x1, y0, z_bottom), (x1, y1, z_bottom), (x0, y1, z_bottom)]
        pts_top = [(x0, y0, za), (x1, y0, zb), (x1, y1, zc), (x0, y1, zd)]
        vb = [self.bm.verts.new(p) for p in pts_bot]
        vt = [self.bm.verts.new(p) for p in pts_top]
        faces = [
            self.bm.faces.new((vt[0], vt[1], vt[2], vt[3])),
            self.bm.faces.new((vb[3], vb[2], vb[1], vb[0])),
            self.bm.faces.new((vb[0], vb[1], vt[1], vt[0])),
            self.bm.faces.new((vb[1], vb[2], vt[2], vt[1])),
            self.bm.faces.new((vb[2], vb[3], vt[3], vt[2])),
            self.bm.faces.new((vb[3], vb[0], vt[0], vt[3])),
        ]
        idx = self._mat_idx(mat)
        _assign_mat_index(self.bm, faces, idx)
        self.bm.normal_update()
        _box_uv_faces(self.bm, faces, self.uv_layer, tile_size=tile_size)
        return faces

    def translate_z(self, dz: float) -> None:
        if abs(dz) < 1e-6:
            return
        bmesh.ops.translate(self.bm, vec=(0.0, 0.0, dz), verts=self.bm.verts)

    def build(self) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.materials:
            mesh.materials.append(m)
        obj = bpy.data.objects.new(self.name, mesh)
        link_object(obj, self.collection)
        return obj


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def scene_triangle_count() -> int:
    total = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data is not None:
            for poly in obj.data.polygons:
                total += max(0, len(poly.vertices) - 2)
    return total
