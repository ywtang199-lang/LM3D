"""Reusable beveled / profiled architectural bmesh library (V2 Stage 2 Module 1).

Every visible architectural element on the five teaching buildings is built from
these primitives: beveled solids, mitred profile sweeps, chamfered wall reveals
and precision tubes.  Nothing in here uses raw un-beveled ``add_box`` stacking.

Contracts (docs/V2_STAGE2_MODULE1_PLAN.md section 2)
---------------------------------------------------
* ``ArchMesh(name, materials)`` deduplicates materials by object identity and
  fixes slot order up front.  Faces receive their ``material_index`` at
  creation time.  ``finish()`` appends all material slots to the new Mesh
  **before** ``bm.to_mesh(mesh)`` (never ``mesh.materials.clear()`` afterwards,
  which resets every polygon's material index to 0), then verifies per-slot
  polygon counts before/after the transfer.
* ``solid()`` forces a positive bevel on exposed convex edges using
  ``bmesh.ops.bevel(..., affect='EDGES', profile=0.5, clamp_overlap=True)``.
  Main faces stay flat-shaded, bevel faces smooth-shaded; area-weighted custom
  loop normals are written to the Mesh in ``finish()`` so chamfers catch crisp
  specular highlights while flat planes stay dead flat.
* ``sweep()`` mitres corners on the bisector plane, rejects zero-length
  segments and tangents collinear with ``up``, triangulates open-section end
  caps and maps UVs by cumulative path length / section perimeter divided by
  ``tile``.
* ``reveal()`` builds the four inward wall faces of a punched opening starting
  from the exterior wall plane with a subtle outer arris lip + chamfer.
* UV projection for masonry solids is metric box projection (brick 4.2 m,
  stone 3.5 m) sharing one origin so brick courses never stretch across edges.
* ``finish()`` removes degenerate faces, validates finite UVs, applies
  area-weighted custom normals, counts loop triangles and raises a descriptive
  ``RuntimeError`` when the master exceeds its ``tri_limit``.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]

# Metric box-projection tiles per material family (metres per texture repeat).
# V3 Phase E1: the brick tile now matches the new modern split-face facing brick
# (one 2.0 m tile = 32 courses x 8 stretchers), so a wall never shows fat
# European farm-shed blocks any more.
BRICK_TILE = 2.2
STONE_TILE = 3.5

_BRICK_MATS = {"mat_brick_warm", "mat_brick_dark", "brick_warm", "brick_dark"}
_STONE_MATS = {
    "mat_stone_light",
    "mat_stone_warm",
    "stone_light",
    "stone_warm",
    "mat_paving_courtyard",
    "mat_paving_red",
    "paving_courtyard",
    "paving_red",
}


def _vec3(p: Sequence[float]) -> Vector:
    return Vector((float(p[0]), float(p[1]), float(p[2])))


def _finite(*vals: float) -> bool:
    return all(math.isfinite(float(v)) for v in vals)


class Part:
    """Handle to a group of faces created in one primitive call."""

    __slots__ = ("faces", "mat_index", "tag")

    def __init__(self, faces: Iterable[bmesh.types.BMFace], mat_index: int, tag: str = ""):
        self.faces = list(faces)
        self.mat_index = mat_index
        self.tag = tag

    def __len__(self) -> int:
        return len(self.faces)


class ArchMesh:
    """Accumulates independently-built beveled/profiled parts into one Mesh."""

    def __init__(self, name: str, materials: Sequence[bpy.types.Material]):
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self._materials: list[bpy.types.Material] = []
        self._mat_index: dict[int, int] = {}
        for m in materials:
            self._register_material(m)

    # ------------------------------------------------------------------ materials

    def _register_material(self, mat) -> int:
        if isinstance(mat, str):
            resolved = bpy.data.materials.get(mat) or bpy.data.materials.get(f"mat_{mat}")
            if resolved is None:
                raise KeyError(f"ArchMesh({self.name}): unknown material {mat!r}")
            mat = resolved
        key = mat.as_pointer()
        idx = self._mat_index.get(key)
        if idx is None:
            idx = len(self._materials)
            self._materials.append(mat)
            self._mat_index[key] = idx
        return idx

    def _mi(self, mat) -> int:
        return self._register_material(mat)

    def _tile_for(self, mat) -> float:
        m = mat if isinstance(mat, str) else (mat.name or "")
        base = m[4:] if m.startswith("mat_") else m
        if m in _BRICK_MATS or base in ("brick_warm", "brick_dark"):
            return BRICK_TILE
        if m in _STONE_MATS or base in ("stone_light", "stone_warm", "paving_courtyard", "paving_red"):
            return STONE_TILE
        return 1.0

    # ------------------------------------------------------------------ UV helpers

    def _box_uv_faces(self, faces: Iterable[bmesh.types.BMFace], tile: float) -> None:
        inv = 1.0 / max(float(tile), 1e-4)
        uv = self.uv_layer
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
                loop[uv].uv = (u, v)

    def _make_face(self, verts: Sequence[bmesh.types.BMVert], mat_idx: int, smooth: bool = False) -> bmesh.types.BMFace:
        f = self.bm.faces.new(verts)
        f.material_index = mat_idx
        f.smooth = bool(smooth)
        return f

    # ------------------------------------------------------------------ solid

    def solid(
        self,
        lo: Vec3,
        hi: Vec3,
        mat,
        *,
        bevel: float,
        segments: int = 1,
        edges: str = "exposed",
        tile: float | None = None,
    ) -> Part:
        """Beveled axis-aligned solid between ``lo`` and ``hi`` (positive bevel required)."""
        if bevel is None or bevel <= 0.0:
            raise ValueError(f"ArchMesh({self.name}).solid requires a positive bevel, got {bevel!r}")
        if segments not in (1, 2):
            raise ValueError(f"ArchMesh({self.name}).solid segments must be 1 or 2, got {segments!r}")
        xa, xb = sorted((float(lo[0]), float(hi[0])))
        ya, yb = sorted((float(lo[1]), float(hi[1])))
        za, zb = sorted((float(lo[2]), float(hi[2])))
        dx, dy, dz = xb - xa, yb - ya, zb - za
        if min(dx, dy, dz) <= 1e-5:
            raise ValueError(f"ArchMesh({self.name}).solid degenerate bounds ({dx:.4f},{dy:.4f},{dz:.4f})")
        center = Vector(((xa + xb) * 0.5, (ya + yb) * 0.5, (za + zb) * 0.5))
        matrix = Matrix.Translation(center) @ Matrix.Diagonal((dx, dy, dz, 1.0))
        before_faces = set(self.bm.faces)
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=matrix)
        base_verts = set(res["verts"])
        base_faces = {f for v in base_verts for f in v.link_faces}
        idx = self._mi(mat)
        for f in base_faces:
            f.material_index = idx
            f.smooth = False
        if edges == "all":
            bevel_edges = list({e for f in base_faces for e in f.edges})
        elif edges == "exposed":
            # A standalone solid has all 12 convex edges exposed.
            bevel_edges = list({e for f in base_faces for e in f.edges})
        else:
            raise ValueError(f"ArchMesh({self.name}).solid unknown edges mode {edges!r}")
        offset = min(float(bevel), 0.25 * min(dx, dy, dz))
        bev_faces: set[bmesh.types.BMFace] = set()
        if offset > 1e-6:
            bev = bmesh.ops.bevel(
                self.bm,
                geom=bevel_edges,
                offset=offset,
                offset_type="OFFSET",
                segments=int(segments),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
                material=-1,
                loop_slide=True,
            )
            bev_faces = {f for f in bev.get("faces", []) if f.is_valid}
        self.bm.normal_update()
        # Collect every surviving face created by this solid (rebuilt inset main faces + bevel strips).
        all_faces = {f for f in (set(self.bm.faces) - before_faces) if f.is_valid}
        for f in all_faces:
            f.material_index = idx
            f.smooth = f in bev_faces
        self._box_uv_faces(all_faces, float(tile) if tile is not None else self._tile_for(mat))
        return Part(all_faces, idx, tag="solid")

    # ------------------------------------------------------------------ sweep

    def sweep(
        self,
        path: Sequence[Vec3],
        section: Sequence[Vec2],
        up: Vec3,
        mat,
        *,
        closed: bool = False,
        caps: bool = True,
        tile: float = 1.0,
        smooth: bool = False,
    ) -> Part:
        """Extrude a 2D section along a 3D path with bisector-plane mitred corners.

        Frame at each vertex: ``T`` tangent, ``R = normalize(T x up)``,
        ``U = R x T`` (orthonormal up).  Section points ``(sx, sy)`` map to
        ``P + R*sx + U*sy``.
        """
        pts = [_vec3(p) for p in path]
        if len(pts) < 2:
            raise ValueError(f"ArchMesh({self.name}).sweep requires at least 2 path points")
        upv = _vec3(up)
        if upv.length < 1e-9:
            raise ValueError(f"ArchMesh({self.name}).sweep zero up vector")
        upv.normalize()
        n = len(pts)
        sec = [(float(a), float(b)) for a, b in section]
        if len(sec) < 3:
            raise ValueError(f"ArchMesh({self.name}).sweep section needs >= 3 points")
        # Validate + normalise section winding to CCW in (sx, sy).
        area2 = 0.0
        for k in range(len(sec)):
            x1, y1 = sec[k]
            x2, y2 = sec[(k + 1) % len(sec)]
            area2 += x1 * y2 - x2 * y1
        if abs(area2) < 1e-12:
            raise ValueError(f"ArchMesh({self.name}).sweep degenerate section area")
        if area2 < 0.0:
            sec = list(reversed(sec))

        seg_count = n if closed else n - 1
        seg_dirs: list[Vector] = []
        seg_lens: list[float] = []
        for i in range(seg_count):
            a = pts[i]
            b = pts[(i + 1) % n]
            d = b - a
            L = d.length
            if L < 1e-7:
                raise ValueError(f"ArchMesh({self.name}).sweep zero-length segment at index {i}")
            t = d / L
            if abs(t.dot(upv)) > 0.9995:
                raise ValueError(f"ArchMesh({self.name}).sweep tangent collinear with up at segment {i}")
            seg_dirs.append(t)
            seg_lens.append(L)

        # Per-path-vertex frame with miter secant factor on R.
        frames: list[tuple[Vector, Vector, Vector, float]] = []
        for i in range(n):
            if closed or (0 < i < n - 1):
                t_prev = seg_dirs[(i - 1) % seg_count]
                t_next = seg_dirs[i % seg_count]
                t_m = t_prev + t_next
                if t_m.length < 1e-6:
                    raise ValueError(f"ArchMesh({self.name}).sweep 180-degree fold at vertex {i}")
                t_m.normalize()
                cos_half = t_m.dot(t_prev)
                if cos_half < 0.15:
                    raise ValueError(f"ArchMesh({self.name}).sweep too sharp a corner ({cos_half:.3f}) at vertex {i}")
                secant = 1.0 / cos_half
            else:
                t_m = seg_dirs[0] if i == 0 else seg_dirs[-1]
                secant = 1.0
            r = t_m.cross(upv)
            if r.length < 1e-6:
                raise ValueError(f"ArchMesh({self.name}).sweep tangent collinear with up")
            r.normalize()
            u = r.cross(t_m)
            if u.length < 1e-6:
                raise ValueError(f"ArchMesh({self.name}).sweep frame degenerate")
            u.normalize()
            frames.append((t_m, r, u, secant))

        # Section perimeter cumulative coords & in-plane outward normals.
        m = len(sec)
        perim = [0.0] * m
        acc = 0.0
        for k in range(m):
            x1, y1 = sec[k]
            x2, y2 = sec[(k + 1) % m]
            perim[k] = acc
            acc += math.hypot(x2 - x1, y2 - y1)
        total_perim = acc
        if total_perim < 1e-9:
            raise ValueError(f"ArchMesh({self.name}).sweep zero section perimeter")

        rings: list[list[bmesh.types.BMVert]] = []
        for i in range(n):
            _t, r, u, secant = frames[i]
            p = pts[i]
            ring = []
            for sx, sy in sec:
                co = p + r * (sx * secant) + u * sy
                ring.append(self.bm.verts.new(co))
            rings.append(ring)

        idx = self._mi(mat)
        inv_tile = 1.0 / max(float(tile), 1e-4)
        # Cumulative path length per vertex.
        s_cum = [0.0] * n
        for i in range(1, n):
            s_cum[i] = s_cum[i - 1] + seg_lens[i - 1]

        # Build bridging quads, then orient them consistently.
        quad_records: list[tuple[list[bmesh.types.BMVert], list[tuple[float, float]], Vector]] = []
        for i in range(seg_count):
            j = (i + 1) % n
            ring_i, ring_j = rings[i], rings[j]
            u_i = s_cum[i] * inv_tile
            if closed and i == seg_count - 1:
                u_j = (s_cum[n - 1] + seg_lens[-1]) * inv_tile
            else:
                u_j = s_cum[j] * inv_tile
            for k in range(m):
                k2 = (k + 1) % m
                x1, y1 = sec[k]
                x2, y2 = sec[k2]
                v1 = perim[k] * inv_tile
                v2 = (perim[k] + math.hypot(x2 - x1, y2 - y1)) * inv_tile
                verts = [ring_i[k], ring_i[k2], ring_j[k2], ring_j[k]]
                uvs = [(u_i, v1), (u_i, v2), (u_j, v2), (u_j, v1)]
                # Outward direction in (R, U) plane for CCW section = (dy, -dx).
                dx, dy = x2 - x1, y2 - y1
                _tm, r, u, _sc = frames[i]
                outward = r * dy + u * (-dx)
                quad_records.append((verts, uvs, outward))

        # Determine global winding once from the first quad.
        sample_verts, _sample_uvs, sample_out = quad_records[0]
        nrm = (sample_verts[1].co - sample_verts[0].co).cross(sample_verts[3].co - sample_verts[0].co)
        flip = nrm.dot(sample_out) < 0.0

        faces: list[bmesh.types.BMFace] = []
        uv = self.uv_layer
        for verts, uvs, _out in quad_records:
            if flip:
                verts = list(reversed(verts))
                uvs = list(reversed(uvs))
            f = self._make_face(verts, idx, smooth=smooth)
            for loop, uv_xy in zip(f.loops, uvs):
                loop[uv].uv = uv_xy
            faces.append(f)

        # End caps for open paths (concave-safe triangulation of ngon caps).
        if (not closed) and caps:
            def add_cap(ring: list[bmesh.types.BMVert], want_dir: Vector) -> None:
                f = self._make_face(list(ring), idx, smooth=False)
                self.bm.normal_update()
                if f.normal.dot(want_dir) < 0.0:
                    f.normal_flip()
                loop_uvs = []
                for loop in f.loops:
                    best = min(range(m), key=lambda kk: (loop.vert.co - ring[kk].co).length_squared)
                    sx, sy = sec[best]
                    loop_uvs.append((sx * inv_tile, sy * inv_tile))
                for loop, uv_xy in zip(f.loops, loop_uvs):
                    loop[uv].uv = uv_xy
                if m > 3:
                    tri = bmesh.ops.triangulate(self.bm, faces=[f], quad_method="BEAUTY", ngon_method="BEAUTY")
                    for tf in tri.get("faces", []):
                        if not tf.is_valid:
                            continue
                        tf.material_index = idx
                        tf.smooth = False
                        # Copy planar UVs by matching section coords through vertex position.
                        for loop in tf.loops:
                            best = min(range(m), key=lambda kk: (loop.vert.co - ring[kk].co).length_squared)
                            sx, sy = sec[best]
                            loop[uv].uv = (sx * inv_tile, sy * inv_tile)
                        faces.append(tf)
                else:
                    faces.append(f)

            add_cap(rings[0], -frames[0][0])
            add_cap(rings[-1], frames[-1][0])

        self.bm.normal_update()
        return Part(faces, idx, tag="sweep")

    # ------------------------------------------------------------------ axis profile helpers

    def extrude_x(self, x0: float, x1: float, yz_poly: Sequence[Vec2], mat, *, caps: bool = True, tile: float | None = None, smooth: bool = False) -> Part:
        """Extrude a closed (y, z) profile between x0 and x1 with world-metric box UVs."""
        xa, xb = sorted((float(x0), float(x1)))
        sec = [(-float(y), float(z)) for (y, z) in yz_poly]
        used_tile = float(tile) if tile is not None else self._tile_for(mat)
        part = self.sweep([(xa, 0.0, 0.0), (xb, 0.0, 0.0)], sec, (0.0, 0.0, 1.0), mat, caps=caps, tile=used_tile, smooth=smooth)
        self._box_uv_faces(part.faces, used_tile)
        return part

    def extrude_y(self, y0: float, y1: float, xz_poly: Sequence[Vec2], mat, *, caps: bool = True, tile: float | None = None, smooth: bool = False) -> Part:
        """Extrude a closed (x, z) profile between y0 and y1 with world-metric box UVs."""
        ya, yb = sorted((float(y0), float(y1)))
        sec = [(float(x), float(z)) for (x, z) in xz_poly]
        used_tile = float(tile) if tile is not None else self._tile_for(mat)
        part = self.sweep([(0.0, ya, 0.0), (0.0, yb, 0.0)], sec, (0.0, 0.0, 1.0), mat, caps=caps, tile=used_tile, smooth=smooth)
        self._box_uv_faces(part.faces, used_tile)
        return part

    def extrude_z(self, z0: float, z1: float, xy_poly: Sequence[Vec2], mat, *, caps: bool = True, tile: float | None = None, smooth: bool = False) -> Part:
        """Extrude a closed (x, y) profile between z0 and z1 with world-metric box UVs."""
        za, zb = sorted((float(z0), float(z1)))
        sec = [(-float(x), float(y)) for (x, y) in xy_poly]
        used_tile = float(tile) if tile is not None else self._tile_for(mat)
        part = self.sweep([(0.0, 0.0, za), (0.0, 0.0, zb)], sec, (0.0, 1.0, 0.0), mat, caps=caps, tile=used_tile, smooth=smooth)
        self._box_uv_faces(part.faces, used_tile)
        return part

    # ------------------------------------------------------------------ reveal

    def reveal(
        self,
        origin: Vec3,
        outward: Vec3,
        width: float,
        height: float,
        depth: float,
        mat,
        *,
        bevel: float = 0.012,
    ) -> Part:
        """Four inward walls of a punched opening.

        ``origin`` is the bottom-centre of the opening on the outer wall face,
        ``outward`` the exterior normal, ``width``/``height`` the nominal
        opening and ``depth`` how far the walls run inward (``-outward``).
        A subtle outer arris lip + chamfer masks the wall cut plane and casts a
        crisp masonry highlight.
        """
        O = _vec3(origin)
        out = _vec3(outward)
        if out.length < 1e-9:
            raise ValueError(f"ArchMesh({self.name}).reveal zero outward vector")
        out.normalize()
        h = Vector((-out.y, out.x, 0.0))
        if h.length < 1e-8:
            h = Vector((1.0, 0.0, 0.0))
        h.normalize()
        up = Vector((0.0, 0.0, 1.0))
        inward = -out
        w = float(width)
        hgt = float(height)
        dep = float(depth)
        bev = max(0.004, min(float(bevel), 0.04, w * 0.1, hgt * 0.1))

        wo = w * 0.5 + 0.004
        wi = w * 0.5 - 0.002
        d_lip = -0.003
        d_ch = bev

        def ring(hw: float, z0: float, z1: float, d: float) -> dict[str, Vector]:
            base = O + inward * d
            return {
                "bl": base - h * hw + up * z0,
                "br": base + h * hw + up * z0,
                "tr": base + h * hw + up * z1,
                "tl": base - h * hw + up * z1,
            }

        r_out = ring(wo, -0.004, hgt + 0.004, d_lip)
        r_in = ring(wi, 0.0, hgt, d_ch)
        r_back = ring(wi, 0.0, hgt, dep)
        idx = self._mi(mat)
        tile = self._tile_for(mat)
        uv = self.uv_layer
        faces: list[bmesh.types.BMFace] = []

        def quad(p0: Vector, p1: Vector, p2: Vector, p3: Vector, want: Vector) -> None:
            n = (p1 - p0).cross(p3 - p0)
            pts = [p0, p1, p2, p3]
            if n.dot(want) < 0.0:
                pts = [p3, p2, p1, p0]
            vs = [self.bm.verts.new(p) for p in pts]
            f = self._make_face(vs, idx, smooth=False)
            for loop in f.loops:
                co = loop.vert.co
                if abs(want.z) > 0.5:
                    loop[uv].uv = (co.x / tile, co.y / tile)
                elif abs(want.x) > 0.5:
                    loop[uv].uv = (co.y / tile, co.z / tile)
                else:
                    loop[uv].uv = (co.x / tile, co.z / tile)
            faces.append(f)

        # Left jamb (-h side, normal +h), right jamb (+h side, normal -h),
        # head (top, normal -up), sill (bottom, normal +up).
        sides = [
            ("left", r_out["tl"], r_out["bl"], r_in["bl"], r_in["tl"], h),
            ("left", r_in["tl"], r_in["bl"], r_back["bl"], r_back["tl"], h),
            ("right", r_out["br"], r_out["tr"], r_in["tr"], r_in["br"], -h),
            ("right", r_in["br"], r_in["tr"], r_back["tr"], r_back["br"], -h),
            ("head", r_out["tl"], r_out["tr"], r_in["tr"], r_in["tl"], -up),
            ("head", r_in["tl"], r_in["tr"], r_back["tr"], r_back["tl"], -up),
            ("sill", r_out["br"], r_out["bl"], r_in["bl"], r_in["br"], up),
            ("sill", r_in["br"], r_in["bl"], r_back["bl"], r_back["br"], up),
        ]
        for _nm, a, b, c, d, want in sides:
            quad(a, b, c, d, want)
        self.bm.normal_update()
        return Part(faces, idx, tag="reveal")

    # ------------------------------------------------------------------ tubes / quads

    def cylinder(
        self,
        p0: Vec3,
        p1: Vec3,
        r0: float,
        r1: float,
        mat,
        *,
        segments: int = 8,
        cap: bool = True,
        smooth: bool = True,
        tile: float | None = None,
    ) -> Part:
        """Cone/cylinder between p0 and p1."""
        a = _vec3(p0)
        b = _vec3(p1)
        d = b - a
        L = d.length
        if L < 1e-7:
            return Part([], self._mi(mat), tag="cyl")
        rot = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        m = Matrix.Translation((a + b) * 0.5) @ rot
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=bool(cap),
            cap_tris=False,
            segments=int(segments),
            radius1=float(r0),
            radius2=float(r1),
            depth=float(L),
            matrix=m,
        )
        vs = set(res["verts"])
        faces = list({f for v in vs for f in v.link_faces})
        idx = self._mi(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = bool(smooth) and len(f.verts) <= 4
        self.bm.normal_update()
        self._box_uv_faces(faces, float(tile) if tile is not None else self._tile_for(mat))
        return Part(faces, idx, tag="cyl")

    def quad(
        self,
        p0: Vec3,
        p1: Vec3,
        p2: Vec3,
        p3: Vec3,
        mat,
        *,
        uv: Sequence[Vec2] | None = None,
        double_sided: bool = False,
        smooth: bool = False,
    ) -> Part:
        """Single quad (or back-to-back pair) with explicit or metric-projected UVs."""
        pts = [_vec3(p0), _vec3(p1), _vec3(p2), _vec3(p3)]
        idx = self._mi(mat)
        tile = self._tile_for(mat)
        faces: list[bmesh.types.BMFace] = []
        uv_layer = self.uv_layer

        def make(ps: Sequence[Vector], uvs: Sequence[Vec2] | None) -> None:
            vs = [self.bm.verts.new(p) for p in ps]
            f = self._make_face(vs, idx, smooth=smooth)
            if uvs is not None:
                for loop, xy in zip(f.loops, uvs):
                    loop[uv_layer].uv = (float(xy[0]), float(xy[1]))
            else:
                n = f.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in f.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        u, v = co.x / tile, co.y / tile
                    elif ax >= ay:
                        u, v = co.y / tile, co.z / tile
                    else:
                        u, v = co.x / tile, co.z / tile
                    loop[uv_layer].uv = (u, v)
            faces.append(f)

        uv_list = list(uv) if uv is not None else None
        make(pts, uv_list)
        if double_sided:
            make(list(reversed(pts)), list(reversed(uv_list)) if uv_list is not None else None)
        return Part(faces, idx, tag="quad")

    def proxy_box(self, lo: Vec3, hi: Vec3, mat, *, tile: float = 4.0) -> Part:
        """Plain sealed box for hidden collision proxies (no bevel, 12 tris)."""
        xa, xb = sorted((float(lo[0]), float(hi[0])))
        ya, yb = sorted((float(lo[1]), float(hi[1])))
        za, zb = sorted((float(lo[2]), float(hi[2])))
        dx, dy, dz = xb - xa, yb - ya, zb - za
        if min(dx, dy, dz) <= 1e-5:
            raise ValueError(f"ArchMesh({self.name}).proxy_box degenerate bounds")
        center = Vector(((xa + xb) * 0.5, (ya + yb) * 0.5, (za + zb) * 0.5))
        matrix = Matrix.Translation(center) @ Matrix.Diagonal((dx, dy, dz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=matrix)
        vs = set(res["verts"])
        faces = list({f for v in vs for f in v.link_faces})
        idx = self._mi(mat)
        for f in faces:
            f.material_index = idx
            f.smooth = False
        self.bm.normal_update()
        self._box_uv_faces(faces, float(tile))
        return Part(faces, idx, tag="proxy")

    # ------------------------------------------------------------------ finish

    def finish(self, *, tri_limit: int) -> bpy.types.Mesh:
        """Finalise the mesh with weighted custom normals + strict slot verification."""
        bm = self.bm
        # Remove degenerate faces before UV / material verification.
        bad = [f for f in bm.faces if f.calc_area() < 1e-10]
        if bad:
            bmesh.ops.delete(bm, geom=bad, context="FACES")
        if len(bm.faces) == 0:
            raise RuntimeError(f"ArchMesh({self.name}): no faces generated")
        bm.normal_update()
        uv_layer = self.uv_layer

        # Validate finite UVs (and default anything missing to 0,0 defensively).
        for f in bm.faces:
            for loop in f.loops:
                u, v = loop[uv_layer].uv
                if not _finite(u, v):
                    loop[uv_layer].uv = (0.0, 0.0)

        # Compute area-weighted custom loop normals (flat for solid faces, smooth fans for bevels).
        loop_normals: list[tuple[float, float, float]] = []
        face_slot_before: dict[int, int] = {}
        for f in bm.faces:
            face_slot_before[f.material_index] = face_slot_before.get(f.material_index, 0) + 1
            if not f.smooth:
                fn = f.normal.copy()
                if fn.length < 1e-9:
                    fn = Vector((0.0, 0.0, 1.0))
                for _l in f.loops:
                    loop_normals.append((fn.x, fn.y, fn.z))
            else:
                for l in f.loops:
                    v = l.vert
                    acc = Vector((0.0, 0.0, 0.0))
                    for g in v.link_faces:
                        if g.normal.dot(f.normal) > -0.05:
                            w = g.calc_area()
                            if w > 1e-12:
                                acc += g.normal * w
                    if acc.length < 1e-9:
                        acc = f.normal.copy()
                    else:
                        acc.normalize()
                    loop_normals.append((acc.x, acc.y, acc.z))

        # Material slots MUST be appended to the mesh before bm.to_mesh().
        mesh = bpy.data.meshes.new(self.name)
        for m in self._materials:
            mesh.materials.append(m)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        # Per-slot polygon counts must be identical after the transfer.
        face_slot_after: dict[int, int] = {}
        for p in mesh.polygons:
            face_slot_after[p.material_index] = face_slot_after.get(p.material_index, 0) + 1
        if face_slot_after != face_slot_before:
            raise RuntimeError(
                f"ArchMesh({self.name}): material slot polygon counts changed during to_mesh: "
                f"before={face_slot_before} after={face_slot_after}"
            )
        if len(loop_normals) == len(mesh.loops):
            try:
                mesh.normals_split_custom_set(loop_normals)
            except Exception as exc:  # noqa: BLE001
                print(f"[ArchMesh:{self.name}] WARN custom normals skipped: {exc}")

        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles)
        limit = int(tri_limit)
        if tris > limit:
            raise RuntimeError(
                f"ArchMesh({self.name}): {tris} triangles exceeds tri_limit {limit}"
            )
        return mesh


def self_test_multi_material_safety() -> None:
    """Unit check: a brick + aluminum + glass 3-slot ArchMesh keeps every material index
    intact across ``finish()`` (run inside Blender: ``blender -b -P arch_profiles.py``)."""
    materials = []
    for nm in ("_selftest_brick", "_selftest_alum", "_selftest_glass"):
        mat = bpy.data.materials.new(nm)
        materials.append(mat)
    brick, alum, glass = materials
    am = ArchMesh("ARCH_SELFTEST", (brick, alum, glass))
    am.solid((0.0, 0.0, 0.0), (2.0, 0.3, 1.0), brick, bevel=0.02)
    am.sweep([(0.0, 0.0, 0.0), (2.0, 0.0, 0.0)], [(0.0, 0.0), (0.05, 0.0), (0.05, 0.075), (0.0, 0.075)], (0.0, 0.0, 1.0), alum, caps=True)
    am.reveal((0.0, 0.5, 0.0), (0.0, -1.0, 0.0), 1.2, 1.5, 0.28, brick, bevel=0.012)
    am.quad((0.0, 1.0, 0.0), (1.0, 1.0, 0.0), (1.0, 1.0, 1.0), (0.0, 1.0, 1.0), glass)
    mesh = am.finish(tri_limit=10000)
    counts = {0: 0, 1: 0, 2: 0}
    for poly in mesh.polygons:
        counts[poly.material_index] = counts.get(poly.material_index, 0) + 1
    if not all(counts.get(i, 0) > 0 for i in range(3)):
        raise AssertionError(f"multi-material slot indices were reset: {counts}")
    # tri_limit must raise with master name, actual and limit.
    try:
        bad = ArchMesh("ARCH_SELFTEST_LIMIT", (alum,))
        bad.solid((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), alum, bevel=0.05)
        bad.finish(tri_limit=10)
        raise AssertionError("tri_limit failed to raise")
    except RuntimeError as exc:
        if "ARCH_SELFTEST_LIMIT" not in str(exc):
            raise
    print(f"[arch_profiles] self-test OK: slot polygon counts = {counts}")


if __name__ == "__main__":
    self_test_multi_material_safety()
