"""Parameterized campus building generators matching reference photos of Lushan Meixihu HS."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any
import bpy
from .arch_profiles import ArchMesh
from .common import MeshBuilder, get_or_create_collection
from .teaching_modules import TeachingKit
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# V3 Phase E1 · official 1#-8# building names (data/buildings.json "verticalSign")
# ---------------------------------------------------------------------------
VERTICAL_SIGN_TEXT = {
    "lushan_lou": "麓山楼",   # 1# 麓山楼 (landmark_teaching)
    "luxue_lou": "麓学楼",    # 2# 教学楼
    "luwen_lou": "麓问楼",    # 3# 教学楼
    "lusi_lou": "麓思楼",     # 4# 教学楼
    "lubian_lou": "麓辨楼",   # 5# 教学楼 (official plaque uses 辨, not 辩)
    "luzhi_lou": "麓知楼",    # 6# 寝室楼
    "luxing_lou": "麓行楼",   # 7# 1F 食堂 / 2F 体育馆
    "luyi_lou": "麓艺楼",     # 8# 艺术馆 · 报告厅
}

# Real Chinese typefaces present on the build machine.  STKAITI (华文楷体) is the
# closest match to the school's heavy 楷体 / 行楷 vertical plaques.
_SIGN_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\STKAITI.TTF",
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
)


def _load_sign_font():
    for cand in _SIGN_FONT_CANDIDATES:
        try:
            return bpy.data.fonts.load(cand, check_existing=True)
        except Exception:
            continue
    return None


R2_TEACHING_WING_IDS = ("B5_TEACHING", "B4_TEACHING", "B3_TEACHING", "B2_TEACHING")


def is_r2_teaching_wing(bid: str) -> bool:
    """V3 Round 2 W1-B switch: all four open-corridor teaching wings use the
    shared-plan R2 builder (buildings_r2.py).  Every other building stays on the
    legacy builders untouched.
    """
    return bid in R2_TEACHING_WING_IDS


def _build_3d_vertical_sign(
    am: ArchMesh,
    text: str,
    face: str,
    across: float,
    face_coord: float,
    z_top: float,
    char_size: float,
    line_spacing: float,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    face_mat: bpy.types.Material | None = None,
    side_mat: bpy.types.Material | None = None,
    resolution_u: int = 1,
    extrude: float = 0.045,
    bevel_depth: float = 0.0,
    depth_offset: float = 0.037,
) -> None:
    """Extrude the official building name as borderless 3D cobalt-metal characters.

    The glyphs are pushed 8 mm into the brick face and stand 82 mm proud of it, so
    the sign reads as solid metal lettering bolted straight onto the wall — no
    black frame and no red backdrop panel any more.
    """
    font = _load_sign_font()
    idx_face = am._mi(face_mat if face_mat is not None else mats["plaque_blue_face"])
    idx_side = am._mi(side_mat if side_mat is not None else mats["plaque_blue_side"])
    rot = {
        "-Y": Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))),
        "+X": Matrix(((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))),
        "-X": Matrix(((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))),
    }[face]
    outward = {
        "-Y": Vector((0.0, -1.0, 0.0)),
        "+X": Vector((1.0, 0.0, 0.0)),
        "-X": Vector((-1.0, 0.0, 0.0)),
    }[face]
    before = set(am.bm.faces)
    for gi, ch in enumerate(text):
        curve = bpy.data.curves.new(name=f"_tmp_sign_{gi}", type="FONT")
        curve.body = ch
        if font is not None:
            curve.font = font
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = float(char_size)
        curve.extrude = float(extrude)
        curve.bevel_depth = float(bevel_depth)
        curve.bevel_resolution = 0
        curve.resolution_u = int(resolution_u)
        tmp = bpy.data.objects.new(f"_tmp_sign_{gi}", curve)
        col.objects.link(tmp)
        zc = z_top - gi * line_spacing
        if face == "-Y":
            tmp.location = (across, face_coord - depth_offset, zc)
        elif face == "+X":
            tmp.location = (face_coord + depth_offset, across, zc)
        else:
            tmp.location = (face_coord - depth_offset, across, zc)
        tmp.rotation_euler = rot.to_euler()
        bpy.context.view_layer.update()
        eval_obj = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = bpy.data.meshes.new_from_object(eval_obj)
        m.transform(tmp.matrix_world)
        am.bm.from_mesh(m)
        bpy.data.meshes.remove(m, do_unlink=True)
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.curves.remove(curve, do_unlink=True)
    new_faces = {f for f in (set(am.bm.faces) - before) if f.is_valid}
    am.bm.normal_update()
    for f in new_faces:
        # Front caps catch the sky and read as bright cobalt; the deep extruded
        # side folds fall into shadow and read as dark navy.
        f.material_index = idx_face if f.normal.dot(outward) > 0.7 else idx_side
        f.smooth = False
    am._box_uv_faces(new_faces, 1.0)


def _make_vertical_sign_object(
    col: bpy.types.Collection,
    obj_name: str,
    text: str,
    face: str,
    across: float,
    face_coord: float,
    z_top: float,
    char_size: float,
    line_spacing: float,
    mats: dict[str, bpy.types.Material],
    tri_limit: int = 20000,
) -> bpy.types.Object:
    """Build the standalone DECOR_*_SIGN object for one official building name."""
    am = ArchMesh(obj_name, ())
    _build_3d_vertical_sign(
        am, text, face, across, face_coord, z_top, char_size, line_spacing, mats, col
    )
    mesh = am.finish(tri_limit=tri_limit)
    mesh.name = obj_name
    obj = bpy.data.objects.new(obj_name, mesh)
    col.objects.link(obj)
    return obj


def _add_recessed_window_y(
    mb: MeshBuilder,
    x_center: float,
    y_wall: float,
    z_sill: float,
    win_w: float,
    win_h: float,
    side: int,  # -1 for south face (-Y), +1 for north face (+Y)
    mats: dict[str, bpy.types.Material],
) -> None:
    """Create a realistic recessed window with sill, lintel, frame mullions, and blue glass."""
    hw = win_w * 0.5
    depth = 0.24
    # Outer sill projection
    y_sill = y_wall + side * 0.14
    mb.add_box_bounds(x_center - hw - 0.10, x_center + hw + 0.10,
                      min(y_wall, y_sill), max(y_wall, y_sill),
                      z_sill - 0.10, z_sill + 0.02, mats["stone_light"], tile_size=2.0)
    # Recessed glass pane placed slightly outside main box (clean zero z-fight)
    y_glass = y_wall + side * 0.03
    mb.add_box_bounds(x_center - hw + 0.06, x_center + hw - 0.06,
                      min(y_glass, y_glass + side * 0.04), max(y_glass, y_glass + side * 0.04),
                      z_sill + 0.04, z_sill + win_h - 0.04, mats["glass_blue"], tile_size=2.5)
    # Dark aluminum surround frame (top, bottom, left, right, center mullion, transom)
    ft = 0.09
    yf0 = min(y_wall + side * 0.01, y_wall + side * 0.13)
    yf1 = max(y_wall + side * 0.01, y_wall + side * 0.13)
    # Top & bottom
    mb.add_box_bounds(x_center - hw, x_center + hw, yf0, yf1, z_sill + win_h - ft, z_sill + win_h, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_center - hw, x_center + hw, yf0, yf1, z_sill, z_sill + ft, mats["metal_dark"], 1.5)
    # Left & right jambs
    mb.add_box_bounds(x_center - hw, x_center - hw + ft, yf0, yf1, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_center + hw - ft, x_center + hw, yf0, yf1, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)
    # Center vertical mullion & upper horizontal transom (matches teaching_facade_sunset.webp!)
    mb.add_box_bounds(x_center - 0.035, x_center + 0.035, yf0, yf1, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)
    z_transom = z_sill + win_h * 0.68
    mb.add_box_bounds(x_center - hw, x_center + hw, yf0, yf1, z_transom - 0.03, z_transom + 0.03, mats["metal_dark"], 1.5)
    # Subtle brick lintel reveal depth line above window
    yl0 = min(y_wall, y_wall + side * depth * 0.55)
    yl1 = max(y_wall, y_wall + side * depth * 0.55)
    mb.add_box_bounds(x_center - hw - 0.06, x_center + hw + 0.06, yl0, yl1, z_sill + win_h, z_sill + win_h + 0.14, mats["brick_dark"], 2.2)


def _add_recessed_window_x(
    mb: MeshBuilder,
    x_wall: float,
    y_center: float,
    z_sill: float,
    win_w: float,
    win_h: float,
    side: int,  # +1 for east (+X), -1 for west (-X)
    mats: dict[str, bpy.types.Material],
) -> None:
    hw = win_w * 0.5
    ft = 0.09
    x_sill = x_wall + side * 0.14
    mb.add_box_bounds(min(x_wall, x_sill), max(x_wall, x_sill),
                      y_center - hw - 0.08, y_center + hw + 0.08,
                      z_sill - 0.09, z_sill + 0.02, mats["stone_light"], tile_size=2.0)
    xg = x_wall + side * 0.03
    mb.add_box_bounds(min(xg, xg + side * 0.04), max(xg, xg + side * 0.04),
                      y_center - hw + 0.05, y_center + hw - 0.05,
                      z_sill + 0.04, z_sill + win_h - 0.04, mats["glass_blue"], tile_size=2.5)
    xf0 = min(x_wall + side * 0.01, x_wall + side * 0.12)
    xf1 = max(x_wall + side * 0.01, x_wall + side * 0.12)
    mb.add_box_bounds(xf0, xf1, y_center - hw, y_center + hw, z_sill + win_h - ft, z_sill + win_h, mats["metal_dark"], 1.5)
    mb.add_box_bounds(xf0, xf1, y_center - hw, y_center + hw, z_sill, z_sill + ft, mats["metal_dark"], 1.5)
    mb.add_box_bounds(xf0, xf1, y_center - hw, y_center - hw + ft, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)
    mb.add_box_bounds(xf0, xf1, y_center + hw - ft, y_center + hw, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)
    mb.add_box_bounds(xf0, xf1, y_center - 0.035, y_center + 0.035, z_sill, z_sill + win_h, mats["metal_dark"], 1.5)


def _add_rooftop_details(
    mb: MeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_roof: float,
    parapet_h: float,
    wall_mat: bpy.types.Material,
    mats: dict[str, bpy.types.Material],
) -> None:
    pw = 0.45
    # Parapet walls
    mb.add_box_bounds(x0, x1, y0, y0 + pw, z_roof, z_roof + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x0, x1, y1 - pw, y1, z_roof, z_roof + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x0, x0 + pw, y0 + pw, y1 - pw, z_roof, z_roof + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x1 - pw, x1, y0 + pw, y1 - pw, z_roof, z_roof + parapet_h, wall_mat, 2.2)
    # Stone coping cap
    cap_h = 0.14
    mb.add_box_bounds(x0 - 0.08, x1 + 0.08, y0 - 0.08, y0 + pw + 0.08, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 - 0.08, x1 + 0.08, y1 - pw - 0.08, y1 + 0.08, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 - 0.08, x0 + pw + 0.08, y0, y1, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x1 - pw - 0.08, x1 + 0.08, y0, y1, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    # Roof slab
    mb.add_box_bounds(x0 + pw, x1 - pw, y0 + pw, y1 - pw, z_roof - 0.2, z_roof + 0.05, mats["roof_slab"], 8.0)

    # V3 Phase E1: a real light warm-grey waterproof concrete roof deck with pale
    # expansion-joint strips — the fictional fluorescent-green lawn beds and the
    # blocky fake shrubs are gone for good.
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    length = x1 - x0
    if length > 26:
        mb.add_box_bounds(x0 + pw + 0.35, x1 - pw - 0.35, y0 + pw + 0.35, y1 - pw - 0.35, z_roof + 0.05, z_roof + 0.14, mats["roof_slab"], 8.0)
        for jx_r in (x0 + 12.0, cx, x1 - 12.0):
            if x0 + pw + 1.6 < jx_r < x1 - pw - 1.6:
                mb.add_box_bounds(jx_r - 0.09, jx_r + 0.09, y0 + pw + 0.35, y1 - pw - 0.35, z_roof + 0.14, z_roof + 0.175, mats["stone_light"], 3.0)
        mb.add_box_bounds(x0 + pw + 0.35, x1 - pw - 0.35, cy - 0.09, cy + 0.09, z_roof + 0.14, z_roof + 0.175, mats["stone_light"], 3.0)
        mb.add_box_bounds(x0 + 4.0, x0 + 10.5, cy - 3.2, cy + 3.2, z_roof, z_roof + 2.6, wall_mat, 2.2)
        mb.add_box_bounds(x0 + 3.8, x0 + 10.7, cy - 3.4, cy + 3.4, z_roof + 2.6, z_roof + 2.85, mats["stone_light"], 3.0)
        mb.add_box_bounds(x1 - 11.5, x1 - 5.5, cy - 2.8, cy + 2.8, z_roof, z_roof + 2.3, wall_mat, 2.2)
        mb.add_box_bounds(x1 - 11.7, x1 - 5.3, cy - 3.0, cy + 3.0, z_roof + 2.3, z_roof + 2.55, mats["stone_light"], 3.0)
        # Mechanical condenser boxes tucked neatly along north service edge
        for off in (-6.0, 2.0, 9.0):
            mb.add_box((cx + off, cy + 2.8, z_roof + 0.65), (2.2, 1.4, 1.2), mats["concrete_dark"], 2.0)
        # Rooftop low safety guardrail accent
        mb.add_box_bounds(x0 + pw + 0.4, x1 - pw - 0.4, y0 + pw + 0.3, y0 + pw + 0.38, z_roof + parapet_h, z_roof + parapet_h + 0.42, mats["metal_dark"], 2.0)
        mb.add_box_bounds(x0 + pw + 0.4, x1 - pw - 0.4, y1 - pw - 0.38, y1 - pw - 0.3, z_roof + parapet_h, z_roof + parapet_h + 0.42, mats["metal_dark"], 2.0)


def _add_west_entrance_lobby(
    mb: MeshBuilder,
    x_wall: float,
    y_center: float,
    cz: float,
    door_w: float,
    door_h: float,
    mats: dict[str, bpy.types.Material],
) -> None:
    """Create an unmistakable recessed west-side entrance doorway/lobby opening with canopy, steps & handles."""
    hw = door_w * 0.5
    # Two-tier stone landing steps approaching west entrance
    mb.add_box_bounds(x_wall - 2.3, x_wall, y_center - hw - 0.9, y_center + hw + 0.9, cz, cz + 0.14, mats["stone_light"], 2.5)
    mb.add_box_bounds(x_wall - 1.5, x_wall, y_center - hw - 0.55, y_center + hw + 0.55, cz + 0.14, cz + 0.28, mats["stone_light"], 2.5)
    # Recessed dark-aluminum vestibule surround framing the open entry
    mb.add_box_bounds(x_wall - 0.44, x_wall + 0.02, y_center - hw - 0.28, y_center - hw - 0.06, cz + 0.28, cz + door_h + 0.22, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_wall - 0.44, x_wall + 0.02, y_center + hw + 0.06, y_center + hw + 0.28, cz + 0.28, cz + door_h + 0.22, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_wall - 0.44, x_wall + 0.02, y_center - hw - 0.28, y_center + hw + 0.28, cz + door_h + 0.04, cz + door_h + 0.24, mats["metal_dark"], 1.5)
    # Deep blue-tinted glazed double entrance doors + sidelights (clean glass_blue, NOT multi-floor curtain texture!)
    mb.add_box_bounds(x_wall - 0.10, x_wall + 0.01, y_center - hw - 0.06, y_center + hw + 0.06, cz + 0.28, cz + door_h + 0.04, mats["glass_blue"], 3.5)
    # Vertical aluminum mullions splitting sidelights & central double doors
    for my in (y_center - hw * 0.46, y_center, y_center + hw * 0.46):
        mb.add_box_bounds(x_wall - 0.16, x_wall - 0.06, my - 0.045, my + 0.045, cz + 0.28, cz + door_h + 0.04, mats["metal_dark"], 1.0)
    # Horizontal transom bar separating door leaves from upper lobby glazing
    z_tr = cz + min(2.45, door_h * 0.72)
    mb.add_box_bounds(x_wall - 0.16, x_wall - 0.06, y_center - hw - 0.06, y_center + hw + 0.06, z_tr - 0.04, z_tr + 0.04, mats["metal_dark"], 1.0)
    # Sleek vertical silver stainless push handles on double doors
    for hy in (y_center - 0.18, y_center + 0.18):
        mb.add_box_bounds(x_wall - 0.24, x_wall - 0.16, hy - 0.03, hy + 0.03, cz + 1.05, cz + 1.75, mats["metal_white"], 1.0)
    # Crisp projecting white entrance awning with warm recessed soffit light
    mb.add_box_bounds(x_wall - 2.25, x_wall, y_center - hw - 0.75, y_center + hw + 0.75, cz + door_h + 0.22, cz + door_h + 0.48, mats["stone_light"], 3.0)
    mb.add_box_bounds(x_wall - 1.45, x_wall - 0.75, y_center - hw * 0.72, y_center + hw * 0.72, cz + door_h + 0.17, cz + door_h + 0.22, mats["lamp_glow"], 1.0)


def _add_south_glass_door(
    mb: MeshBuilder,
    x_center: float,
    y_wall: float,
    z_base: float,
    door_w: float,
    door_h: float,
    mats: dict[str, bpy.types.Material],
    add_header_light: bool = True,
) -> None:
    """Create a recessed South-facing (-Y) double-leaf glass entrance door with stone threshold & handles."""
    hw = door_w * 0.5
    # Low stone landing step threshold
    mb.add_box_bounds(x_center - hw - 0.30, x_center + hw + 0.30, y_wall - 0.65, y_wall + 0.04, z_base - 0.04, z_base + 0.08, mats["stone_light"], 2.2)
    # Dark aluminum portal surround jambs & header
    mb.add_box_bounds(x_center - hw - 0.18, x_center - hw, y_wall - 0.28, y_wall + 0.04, z_base + 0.06, z_base + door_h + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_center + hw, x_center + hw + 0.18, y_wall - 0.28, y_wall + 0.04, z_base + 0.06, z_base + door_h + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_center - hw - 0.18, x_center + hw + 0.18, y_wall - 0.28, y_wall + 0.04, z_base + door_h - 0.12, z_base + door_h + 0.14, mats["metal_dark"], 1.5)
    # Glazed double door leaves + central mullion + transom
    mb.add_box_bounds(x_center - hw, x_center + hw, y_wall - 0.12, y_wall - 0.02, z_base + 0.08, z_base + door_h - 0.12, mats["glass_blue"], 2.4)
    mb.add_box_bounds(x_center - 0.045, x_center + 0.045, y_wall - 0.17, y_wall - 0.01, z_base + 0.08, z_base + door_h - 0.12, mats["metal_dark"], 1.0)
    z_tr = z_base + min(2.38, door_h * 0.74)
    mb.add_box_bounds(x_center - hw, x_center + hw, y_wall - 0.17, y_wall - 0.01, z_tr - 0.04, z_tr + 0.04, mats["metal_dark"], 1.0)
    # Twin vertical stainless push/pull handles
    for hx in (x_center - 0.20, x_center + 0.20):
        mb.add_box_bounds(hx - 0.03, hx + 0.03, y_wall - 0.25, y_wall - 0.18, z_base + 0.96, z_base + 1.62, mats["stone_light"], 1.0)
    if add_header_light:
        mb.add_box_bounds(x_center - hw * 0.65, x_center + hw * 0.65, y_wall - 0.40, y_wall - 0.14, z_base + door_h + 0.06, z_base + door_h + 0.13, mats["lamp_glow"], 1.0)


def _oct_rect(x0: float, x1: float, y0: float, y1: float, c: float) -> list[tuple[float, float]]:
    return [
        (x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c),
    ]


def _wall_along_x(
    am: ArchMesh,
    xa: float,
    xb: float,
    ya: float,
    yb: float,
    za: float,
    zb: float,
    mat,
    openings: list[tuple[float, float, float, float]],
) -> None:
    """Masonry wall slab running along X with real punched openings (ox0, ox1, oz0, oz1)."""
    xs = [xa, xb]
    for (ox0, ox1, oz0, oz1) in openings:
        if ox1 <= xa or ox0 >= xb or oz1 <= za or oz0 >= zb:
            continue
        xs.append(max(xa, min(xb, ox0)))
        xs.append(max(xa, min(xb, ox1)))
    xs = sorted({round(v, 5) for v in xs})
    for i in range(len(xs) - 1):
        xA, xB = xs[i], xs[i + 1]
        if xB - xA < 0.02:
            continue
        mid = 0.5 * (xA + xB)
        ops = sorted(
            [o for o in openings if o[0] < mid < o[1] and o[2] < zb and o[3] > za],
            key=lambda o: o[2],
        )
        if not ops:
            am.extrude_x(xA, xB, [(ya, za), (yb, za), (yb, zb), (ya, zb)], mat, caps=True)
            continue
        cur = za
        for (_ox0, _ox1, oz0, oz1) in ops:
            oz_a, oz_b = max(za, oz0), min(zb, oz1)
            if oz_a > cur + 0.01:
                am.extrude_x(xA, xB, [(ya, cur), (yb, cur), (yb, oz_a), (ya, oz_a)], mat, caps=True)
            cur = max(cur, oz_b)
        if cur < zb - 0.01:
            am.extrude_x(xA, xB, [(ya, cur), (yb, cur), (yb, zb), (ya, zb)], mat, caps=True)


def _wall_along_y(
    am: ArchMesh,
    xa: float,
    xb: float,
    ya: float,
    yb: float,
    za: float,
    zb: float,
    mat,
    openings: list[tuple[float, float, float, float]],
) -> None:
    """Masonry wall slab running along Y with real punched openings (oy0, oy1, oz0, oz1)."""
    ys = [ya, yb]
    for (oy0, oy1, oz0, oz1) in openings:
        if oy1 <= ya or oy0 >= yb or oz1 <= za or oz0 >= zb:
            continue
        ys.append(max(ya, min(yb, oy0)))
        ys.append(max(ya, min(yb, oy1)))
    ys = sorted({round(v, 5) for v in ys})
    for i in range(len(ys) - 1):
        yA, yB = ys[i], ys[i + 1]
        if yB - yA < 0.02:
            continue
        mid = 0.5 * (yA + yB)
        ops = sorted(
            [o for o in openings if o[0] < mid < o[1] and o[2] < zb and o[3] > za],
            key=lambda o: o[2],
        )
        if not ops:
            am.extrude_y(yA, yB, [(xa, za), (xb, za), (xb, zb), (xa, zb)], mat, caps=True)
            continue
        cur = za
        for (_oy0, _oy1, oz0, oz1) in ops:
            oz_a, oz_b = max(za, oz0), min(zb, oz1)
            if oz_a > cur + 0.01:
                am.extrude_y(yA, yB, [(xa, cur), (xb, cur), (xb, oz_a), (xa, oz_a)], mat, caps=True)
            cur = max(cur, oz_b)
        if cur < zb - 0.01:
            am.extrude_y(yA, yB, [(xa, cur), (xb, cur), (xb, zb), (xa, zb)], mat, caps=True)


def _add_sign_panel(
    am: ArchMesh,
    face: str,
    x_face: float,
    y_face: float,
    across_c: float,
    z0: float,
    z1: float,
    width: float,
    sign_mat,
    metal,
    accent,
) -> None:
    """Framed 3D building-name plaque mounted on 4 standoffs (25 mm off the brick)."""
    h = z1 - z0
    bw = 0.045
    # Build geometry in a local panel frame then emit per face orientation.
    def P(a: float, d: float, z: float) -> tuple[float, float, float]:
        # a = across offset from plaque centre, d = depth outward from brick face (>0 proud)
        if face == "-Y":
            return (across_c + a, y_face - d, z)
        return (x_face - d, across_c + a, z)

    # 4 standoffs.
    for a_s in (-width * 0.36, width * 0.36):
        for z_s in (z0 + h * 0.12, z1 - h * 0.12):
            am.solid(
                tuple(min(P(a_s - 0.028, 0.0, z_s - 0.028)[k], P(a_s + 0.028, 0.025, z_s + 0.028)[k]) for k in range(3)),
                tuple(max(P(a_s - 0.028, 0.0, z_s - 0.028)[k], P(a_s + 0.028, 0.025, z_s + 0.028)[k]) for k in range(3)),
                metal, bevel=0.004,
            )
    # Outer chamfered bezel frame (45 mm wide x 40 mm deep) from d=0.025..0.065.
    hw = width * 0.5
    d0, d1 = 0.025, 0.065
    # Vertical side rails.
    for sgn in (-1.0, 1.0):
        a0, a1 = (sgn * hw, sgn * (hw - bw))
        aa, bb = min(a0, a1), max(a0, a1)
        if face == "-Y":
            am.extrude_z(z0, z1, [(across_c + aa, y_face - d1), (across_c + bb, y_face - d1), (across_c + bb, y_face - d0), (across_c + aa, y_face - d0)], metal, caps=True)
        else:
            am.extrude_z(z0, z1, [(x_face - d1, across_c + aa), (x_face - d1, across_c + bb), (x_face - d0, across_c + bb), (x_face - d0, across_c + aa)], metal, caps=True)
    # Top & bottom rails.
    for (za, zb) in ((z0, z0 + bw), (z1 - bw, z1)):
        if face == "-Y":
            am.extrude_x(across_c - hw, across_c + hw, [(y_face - d1, za), (y_face - d0, za), (y_face - d0, zb), (y_face - d1, zb)], metal, caps=True)
        else:
            am.extrude_y(across_c - hw, across_c + hw, [(x_face - d1, za), (x_face - d0, za), (x_face - d0, zb), (x_face - d1, zb)], metal, caps=True)
    # Raised inner accent panel + sign face (25 mm proud of bezel back plane).
    d_back = 0.050
    d_face = 0.052
    if face == "-Y":
        am.quad((across_c - hw + 0.005, y_face - d_back, z0 + 0.005), (across_c + hw - 0.005, y_face - d_back, z0 + 0.005),
                (across_c + hw - 0.005, y_face - d_back, z1 - 0.005), (across_c - hw + 0.005, y_face - d_back, z1 - 0.005), accent)
        piv = [
            (across_c - hw + 0.02, y_face - d_face, z0 + 0.02),
            (across_c + hw - 0.02, y_face - d_face, z0 + 0.02),
            (across_c + hw - 0.02, y_face - d_face, z1 - 0.02),
            (across_c - hw + 0.02, y_face - d_face, z1 - 0.02),
        ]
    else:
        am.quad((x_face - d_back, across_c + hw - 0.005, z0 + 0.005), (x_face - d_back, across_c - hw + 0.005, z0 + 0.005),
                (x_face - d_back, across_c - hw + 0.005, z1 - 0.005), (x_face - d_back, across_c + hw - 0.005, z1 - 0.005), accent)
        piv = [
            (x_face - d_face, across_c + hw - 0.02, z0 + 0.02),
            (x_face - d_face, across_c - hw + 0.02, z0 + 0.02),
            (x_face - d_face, across_c - hw + 0.02, z1 - 0.02),
            (x_face - d_face, across_c + hw - 0.02, z1 - 0.02),
        ]
    am.quad(piv[0], piv[1], piv[2], piv[3], sign_mat, uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])


def build_teaching_building(
    cfg: dict[str, Any],
    defaults: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    teaching_kit: TeachingKit | None = None,
) -> list[bpy.types.Object]:
    """V2 Stage 2 Module 1: beveled/profiled teaching block built from shared architectural masters."""
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    cz = float(cz)
    floors = int(cfg.get("floors", 5))
    fh = float(cfg.get("floorHeight", defaults["floorHeight"]))
    gfh = float(cfg.get("groundFloorHeight", fh))
    parapet_h = float(defaults.get("parapetHeight", 1.15))
    wall_key = cfg.get("material", "brickWarm")
    wall_mat = mats["brick_dark"] if wall_key == "brickDark" else mats["brick_warm"]
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5
    total_h = gfh + max(0, floors - 1) * fh
    roof_z = cz + total_h
    top_parapet = roof_z + parapet_h
    def floor_z(idx: int) -> float:
        return cz if idx == 0 else cz + gfh + (idx - 1) * fh
    z_f1 = floor_z(1)

    has_outer_cor = bool(cfg.get("outerCorridorSouth"))
    has_portal = bool(cfg.get("portalFrameWest"))
    gc_cfg = cfg.get("glassCubeWest")
    has_cube = bool(gc_cfg and gc_cfg.get("enabled"))
    open_1f_hall = has_outer_cor and has_portal and not has_cube

    if is_r2_teaching_wing(bid) and open_1f_hall:
        from .buildings_r2 import build_teaching_r2

        return build_teaching_r2(cfg, defaults, mats, col, teaching_kit=teaching_kit)

    if teaching_kit is None:
        storage = get_or_create_collection("MASTERS_HIDDEN")
        storage.hide_render = True
        storage.hide_viewport = True
        teaching_kit = TeachingKit(mats, storage)
    kit = teaching_kit

    _idx_counter: dict[tuple[str, str], int] = defaultdict(int)
    def place(key: str, variant: str | None, origin: tuple[float, float, float], yaw: float = 0.0) -> bpy.types.Object:
        tag = (key, str(variant) if variant is not None else "")
        i = _idx_counter[tag]
        _idx_counter[tag] = i + 1
        return kit.place(key, variant, bid, i, origin, yaw, col)

    bays = int(cfg.get("windowBaysX", 9))
    usable_x0, usable_x1 = x0 + 3.2, x1 - 3.6
    bay_span = (usable_x1 - usable_x0) / max(bays, 1)
    win_w = float(defaults.get("windowWidth", 2.45))
    win_h = float(defaults.get("windowHeight", 1.85))
    sill_off = float(defaults.get("windowSill", 0.95))
    pf_d, pf_t = 3.6, 1.05
    # V3 Round 2 W1-B §1.2: 1# B6_SOUTH_MAIN is a 4-storey building now, but its west
    # portal frame stays at the 5-storey teaching-wing skyline top (22.170 m), decoupled
    # from `floors` so it stays flush with 2#-5#.
    pf_h = 22.170 if has_cube else total_h + parapet_h + 1.35
    gal_y0 = y0 - 1.32
    y_cor_back = y0 + 0.85
    hall_end_x = x0 + 22.0
    end_x = x0 + 21.92
    y_cor_n_fin = y0 + 4.09
    y_cor_n_base = y0 + 4.15
    f0_extra = 0.65 if (gfh > fh + 0.4) else 0.0

    def xc_of(i: int) -> float:
        return usable_x0 + (i + 0.5) * bay_span

    def xp_of(i: int) -> float:
        return usable_x0 + i * bay_span

    objects: list[bpy.types.Object] = []

    def finish_obj(am: ArchMesh, name: str, tri_limit: int = 30000, target_col=None) -> bpy.types.Object:
        mesh = am.finish(tri_limit=tri_limit)
        obj = bpy.data.objects.new(name, mesh)
        (target_col or col).objects.link(obj)
        objects.append(obj)
        return obj

    # =====================================================================
    # COLLIDE_<bid>_SHELL  — visible chamfered masonry walls / roof / penthouses
    # =====================================================================
    shell = ArchMesh(f"COLLIDE_{bid}_SHELL", ())
    brick, stone_warm, white = mats["brick_warm"], mats["stone_warm"], mats["int_wall_white"]
    shaft_wall = mats["stair_shaft_wall"]
    stone, conc, roof_slab = mats["stone_light"], mats["concrete_dark"], mats["roof_slab"]

    # ---- North facade wall (real punched openings, 0.30 m masonry thickness)
    north_ops = []
    b6_stair_bays = (3, 12) if has_cube else ()
    for i in range(bays):
        xc = xc_of(i)
        if i in b6_stair_bays:
            north_ops.append((xc - 1.65, xc + 1.65, cz + 0.14, roof_z - 0.48))
            continue
        for f in range(floors):
            zs = floor_z(f) + sill_off
            wh = win_h + (f0_extra if f == 0 else 0.0)
            north_ops.append((xc - win_w * 0.5, xc + win_w * 0.5, zs, zs + wh))
    _wall_along_x(shell, x0, x1, y1 - 0.30, y1, cz, roof_z, brick, north_ops)

    # ---- North windows & B6 symmetric glazed stairwell curtain bays (instanced)
    for i in range(bays):
        xc = xc_of(i)
        if i in b6_stair_bays:
            place("STAIR_1F_ENTRANCE", "3.30x3.10", (xc, y1, cz), math.pi)
            place("STAIR_CURTAIN_BAY", f"3.30x{(roof_z - 0.48) - 3.10:.2f}x4@2.20:3.65", (xc, y1, cz + 3.10), math.pi)
            continue
        for f in range(floors):
            zs = floor_z(f) + sill_off
            key = "WIN_TALL_Y" if (f == 0 and gfh > fh + 0.4) else "WIN_STD_Y"
            place(key, None, (xc, y1, zs), math.pi)

    # ---- East gable wall
    east_ops = []
    east_half_slits: list[float] = []
    for f in range(floors):
        zs = floor_z(f) + sill_off
        wh = win_h + (f0_extra if f == 0 else 0.0)
        for dy in (-2.4, 2.4):
            if open_1f_hall and dy > 0:
                zh_s = floor_z(f) + 0.5 * fh - 0.475
                east_ops.append((cy + dy - 1.10, cy + dy + 1.10, zh_s, zh_s + 0.95))
                east_half_slits.append(zh_s)
            elif open_1f_hall and dy < 0 and f == 0:
                east_ops.append((cy + dy - 1.05, cy + dy + 1.05, cz + 0.14, cz + 2.95))
            else:
                east_ops.append((cy + dy - 1.05, cy + dy + 1.05, zs, zs + wh))
    _wall_along_y(shell, x1 - 0.30, x1, y0, y1, cz, roof_z, brick, east_ops)
    for f in range(floors):
        zs = floor_z(f) + sill_off
        key = "WIN_GABLE_TALL_X" if (f == 0 and gfh > fh + 0.4) else "WIN_GABLE_X"
        for dy in (-2.4, 2.4):
            if open_1f_hall and dy > 0:
                continue
            if open_1f_hall and dy < 0 and f == 0:
                place("STAIR_1F_ENTRANCE", "2.10x2.95", (x1, cy + dy, cz), math.pi * 0.5)
            else:
                place(key, None, (x1, cy + dy, zs), math.pi * 0.5)
    for zh_s in east_half_slits:
        place("STAIR_HALF_SLIT_WIN", None, (x1, cy + 2.4, zh_s), math.pi * 0.5)

    # ---- West wall (upper floors + gables)
    if open_1f_hall:
        # 2F-5F west wall: cream return wall + north-half glazed stairwell curtain bay (Y = y0+7.80..y0+11.60).
        w_curt_y0, w_curt_y1 = y0 + 7.80, y0 + 11.60
        w_curt_z0, w_curt_z1 = z_f1 + 0.12, roof_z - 0.35
        west_ops_up = [(w_curt_y0, w_curt_y1, w_curt_z0, w_curt_z1)]
        for f in range(1, floors):
            if f % 2 == 1:
                yc = cy - 2.4
                zs = floor_z(f) + sill_off
                west_ops_up.append((yc - 1.40, yc + 1.40, zs, zs + win_h + 0.10))
        _wall_along_y(shell, x0, x0 + 0.30, y0, y1, z_f1 - 0.22, roof_z, stone_warm, west_ops_up)
        for f in range(1, floors):
            if f % 2 == 1:
                place("WIN_WEST_WIDE_X", None, (x0, cy - 2.4, floor_z(f) + sill_off), -math.pi * 0.5)
        place(
            "STAIR_CURTAIN_BAY",
            f"3.80x{w_curt_z1 - w_curt_z0:.2f}x4@3.73:3.85",
            (x0, 0.5 * (w_curt_y0 + w_curt_y1), w_curt_z0),
            -math.pi * 0.5,
        )
        # 1F west wall north of the open corridor mouth (clear of DIRECTORY_BOARD at y0+4.72..y0+6.16!).
        yc_1f_st = y0 + 10.10
        _wall_along_y(shell, x0, x0 + 0.30, y_cor_n_fin, y1, cz + 0.14, z_f1, white,
                      [(y0 + 8.70, y0 + 11.50, cz + 0.14, cz + 3.10)])
        place("STAIR_1F_ENTRANCE", "2.80x3.10", (x0, yc_1f_st, cz), -math.pi * 0.5)
    elif has_cube:
        # B6 west portal: 1F tall glazed stair entrance + 2F-5F full-height glazed stairwell curtain bay!
        pf_y0_b6 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
        pf_y1_b6 = y1 + 0.25
        y_st_b6 = 0.5 * (pf_y0_b6 + pf_y1_b6)
        b6_wc_z0, b6_wc_z1 = z_f1 + 0.12, roof_z - 0.42
        west_ops_b6 = [
            (y0, pf_y0_b6, cz, cz + gfh),
            (y_st_b6 - 1.725, y_st_b6 + 1.725, cz + 0.14, cz + 4.85),
            (y_st_b6 - 1.80, y_st_b6 + 1.80, b6_wc_z0, b6_wc_z1),
        ]
        _wall_along_y(shell, x0, x0 + 0.30, y0, y1, cz, roof_z, brick, west_ops_b6)
        place("STAIR_1F_ENTRANCE", "3.45x4.85", (x0, y_st_b6, cz), -math.pi * 0.5)
        place(
            "STAIR_CURTAIN_BAY",
            f"3.60x{b6_wc_z1 - b6_wc_z0:.2f}x4@3.53:3.65",
            (x0, y_st_b6, b6_wc_z0),
            -math.pi * 0.5,
        )
        # Bright interior stair shaft behind B6 west portal + 5 dogleg flights (f=0..4)
        sh_y0_b6, sh_y1_b6 = y_st_b6 - 2.15, y_st_b6 + 2.15
        shell.extrude_y(sh_y0_b6, sh_y1_b6, [(x0 + 3.66, cz + 0.14), (x0 + 3.84, cz + 0.14), (x0 + 3.84, roof_z - 0.05), (x0 + 3.66, roof_z - 0.05)], shaft_wall, caps=True)
        shell.extrude_x(x0 + 0.30, x0 + 3.84, [(sh_y0_b6, cz + 0.14), (sh_y0_b6 + 0.16, cz + 0.14), (sh_y0_b6 + 0.16, roof_z - 0.05), (sh_y0_b6, roof_z - 0.05)], shaft_wall, caps=True)
        shell.extrude_x(x0 + 0.30, x0 + 3.84, [(sh_y1_b6 - 0.16, cz + 0.14), (sh_y1_b6, cz + 0.14), (sh_y1_b6, roof_z - 0.05), (sh_y1_b6 - 0.16, roof_z - 0.05)], shaft_wall, caps=True)
        place("STAIR_FLIGHT_DOGLEG", "5.30x3.60", (x0 + 0.32, y_st_b6, cz), -math.pi * 0.5)
        # 4 storeys: ground flight (0 -> 5.30) + f=1,2 (5.30 -> 8.95 -> 12.60); no 5th-storey flight.
        for f in range(1, floors - 1):
            place("STAIR_FLIGHT_DOGLEG", "3.65x3.60", (x0 + 0.32, y_st_b6, floor_z(f)), -math.pi * 0.5)
    else:
        _wall_along_y(shell, x0, x0 + 0.30, y0, y1, cz, roof_z, brick, [])

    # ---- South facade
    if open_1f_hall:
        # 2F-5F corridor back wall (white plaster, punched gallery windows) spanning the gallery zone.
        bx_a, bx_b = usable_x0 - 0.44, usable_x1 + 0.44
        back_ops = []
        for f in range(1, floors):
            zf = floor_z(f)
            for i in range(bays):
                xc = xc_of(i)
                if i % 2 == 0:
                    back_ops.append((xc - 1.10, xc + 1.10, zf + 1.21, zf + 1.21 + 1.35))
                else:
                    xw = xc - 0.302
                    back_ops.append((xw - 1.05, xw + 1.05, zf + 1.21, zf + 1.21 + 1.35))
        _wall_along_x(shell, bx_a, bx_b, y_cor_back, y_cor_back + 0.30, z_f1 - 0.22, roof_z, white, back_ops)
        # Hollow glazed stair-core end enclosures flanking the 2F-5F gallery:
        # 1) West south-facade slit window (X = 24.72..26.38, Z = z_f1+0.38..roof_z-0.38)
        ws_x0, ws_x1 = 24.72, 26.38
        ws_z0, ws_z1 = z_f1 + 0.38, roof_z - 0.38
        _wall_along_x(shell, x0 + 0.30, bx_a, y0, y0 + 0.30, z_f1 + 0.16, roof_z, brick, [(ws_x0, ws_x1, ws_z0, ws_z1)])
        shell.extrude_x(x0 + 0.30, bx_a, [(y0 + 3.20, z_f1 + 0.16), (y0 + 3.40, z_f1 + 0.16), (y0 + 3.40, roof_z), (y0 + 3.20, roof_z)], shaft_wall, caps=True)
        shell.extrude_y(y0 + 0.30, y0 + 3.40, [(bx_a - 0.18, z_f1 + 0.16), (bx_a, z_f1 + 0.16), (bx_a, roof_z), (bx_a - 0.18, roof_z)], brick, caps=True)
        for f in range(1, floors):
            zf_s = floor_z(f)
            shell.extrude_x(x0 + 0.30, bx_a - 0.18, [(y0 + 0.30, zf_s - 0.14), (y0 + 3.20, zf_s - 0.14), (y0 + 3.20, zf_s + 0.12), (y0 + 0.30, zf_s + 0.12)], stone, caps=True)
        place("STAIR_CURTAIN_BAY", f"1.66x{ws_z1 - ws_z0:.2f}x4@3.47:3.85", (0.5 * (ws_x0 + ws_x1), y0, ws_z0), 0.0)
        # West portal interior bright stairwell shaft (X=24.30..28.05, Y=y0+7.65..y0+11.75) + 5 dogleg flights!
        wy_sh0, wy_sh1 = y0 + 7.65, y0 + 11.75
        shell.extrude_y(wy_sh0, wy_sh1, [(x0 + 3.92, cz + 0.14), (x0 + 4.10, cz + 0.14), (x0 + 4.10, roof_z - 0.05), (x0 + 3.92, roof_z - 0.05)], shaft_wall, caps=True)
        shell.extrude_x(x0 + 0.30, x0 + 4.10, [(wy_sh0, cz + 0.14), (wy_sh0 + 0.16, cz + 0.14), (wy_sh0 + 0.16, roof_z - 0.05), (wy_sh0, roof_z - 0.05)], shaft_wall, caps=True)
        shell.extrude_x(x0 + 0.30, x0 + 4.10, [(wy_sh1 - 0.16, cz + 0.14), (wy_sh1, cz + 0.14), (wy_sh1, roof_z - 0.05), (wy_sh1 - 0.16, roof_z - 0.05)], shaft_wall, caps=True)
        for f in range(floors):
            place("STAIR_FLIGHT_DOGLEG", "3.85x3.60", (x0 + 0.32, 0.5 * (wy_sh0 + wy_sh1), floor_z(f)), -math.pi * 0.5)
        # 2) East hollow glazed stair core (X=66.84..69.70, south opening X=67.25..69.35, Z=0.35..roof_z-0.38)
        es_x0, es_x1 = 67.25, 69.35
        es_z0, es_z1 = cz + 0.35, roof_z - 0.38
        _wall_along_x(shell, bx_b, x1 - 0.30, y0, y0 + 0.30, z_f1 + 0.16, roof_z, brick, [(es_x0, es_x1, es_z0, es_z1)])
        shell.extrude_x(bx_b, x1 - 0.30, [(y0 + 3.92, cz + 0.14), (y0 + 4.10, cz + 0.14), (y0 + 4.10, roof_z - 0.05), (y0 + 3.92, roof_z - 0.05)], shaft_wall, caps=True)
        shell.extrude_y(y0 + 0.30, y0 + 4.10, [(bx_b, cz + 0.14), (bx_b + 0.18, cz + 0.14), (bx_b + 0.18, roof_z - 0.05), (bx_b, roof_z - 0.05)], shaft_wall, caps=True)
        place("STAIR_CURTAIN_BAY", f"2.10x{es_z1 - es_z0:.2f}x5@3.50:3.85", (0.5 * (es_x0 + es_x1), y0, es_z0), 0.0)
        for f in range(floors):
            place("STAIR_FLIGHT_DOGLEG", "3.85x3.60", (0.5 * (es_x0 + es_x1), y0 + 0.32, floor_z(f)), 0.0)
        # 1F corridor north wall (interior finish, real punched door/window/hydrant openings).
        door_xs = (x0 + 3.2, x0 + 9.0, x0 + 14.8, x0 + 19.6)
        win_xs = tuple(dx + 2.80 for dx in door_xs[:3])
        cor_ops = []
        for dx in door_xs:
            cor_ops.append((dx - 0.57, dx + 0.57, cz + 0.14, cz + 0.14 + 2.42))
        for wx in win_xs:
            cor_ops.append((wx - 1.30, wx + 1.30, cz + 1.00, cz + 1.00 + 1.38))
        hyd_xc, hyd_z0, hyd_z1 = x0 + 1.70, cz + 0.36, cz + 1.48
        cor_ops.append((hyd_xc - 0.35, hyd_xc + 0.35, hyd_z0, hyd_z1))
        _wall_along_x(shell, x0 + 0.30, end_x, y_cor_n_fin, y_cor_n_fin + 0.40, cz + 0.14, z_f1 - 0.22, white, cor_ops)
        # 1F east block south facade (brick, 4 recessed standard windows + full-height east stair opening) + corridor end wall.
        eb_ops = [(67.25, 69.35, cz + 0.35, z_f1)]
        for i in range(bays):
            xc = xc_of(i)
            if xc > end_x + 2.4 and xc < 66.2:
                eb_ops.append((xc - win_w * 0.5, xc + win_w * 0.5, cz + sill_off, cz + sill_off + win_h))
        _wall_along_x(shell, end_x, x1, y0, y0 + 0.30, cz + 0.14, z_f1, brick, eb_ops)
        for i in range(bays):
            xc = xc_of(i)
            if xc > end_x + 2.4 and xc < 66.2:
                place("WIN_STD_Y", None, (xc, y0, cz + sill_off), 0.0)
        yc_end = y0 + 2.10
        _wall_along_y(shell, end_x, end_x + 0.30, y0 + 0.30, y_cor_n_fin, cz + 0.14, z_f1 - 0.22, white,
                      [(yc_end - 1.05, yc_end + 1.05, cz + 0.14, cz + 0.14 + 2.48)])
        place("VESTIBULE_DOOR", None, (end_x, yc_end, cz + 0.14), -math.pi * 0.5)
        # Dark base plinth strips (avoid crossing the flush 1F west entry).
        shell.extrude_x(x0 - 0.15, x1 + 0.15, [(y1, 0.0), (y1 + 0.15, 0.0), (y1 + 0.15, 0.24), (y1, 0.24)], conc, caps=True)
        shell.extrude_y(y0 - 0.15, y1 + 0.15, [(x1, 0.0), (x1 + 0.15, 0.0), (x1 + 0.15, 0.24), (x1, 0.24)], conc, caps=True)
        shell.extrude_y(y_cor_n_fin, y1, [(x0 - 0.15, 0.0), (x0, 0.0), (x0, 0.24), (x0 - 0.15, 0.24)], conc, caps=True)
        shell.extrude_x(x0 + 22.05, x1 + 0.15, [(y0 - 0.15, 0.0), (y0, 0.0), (y0, 0.24), (y0 - 0.15, 0.24)], conc, caps=True)
    else:
        # B6 (and any non-corridor teaching block): full south facade with recessed windows & symmetric glazed stairwells.
        south_ops = []
        if has_cube:
            gx1_s = x0 + float(gc_cfg["width"]) - float(gc_cfg.get("protrudeX", 3.2))
            south_ops.append((x0, gx1_s, cz, cz + gfh))  # 1F open inside transparent lobby
        south_win_placements: list[tuple[str, float, float]] = []
        for i in range(bays):
            xc = xc_of(i)
            if has_cube and i == 0:
                continue  # glassCubeWest attaches here
            if i in b6_stair_bays:
                south_ops.append((xc - 1.65, xc + 1.65, cz + 0.14, roof_z - 0.48))
                continue
            for f in range(floors):
                zf = floor_z(f)
                zs = zf + sill_off
                wh = win_h + (f0_extra if f == 0 else 0.0)
                key = "WIN_TALL_Y" if (f == 0 and gfh > fh + 0.4) else "WIN_STD_Y"
                if f == 0 and has_cube and abs(xc - (cx + 10.0)) < 5.2:
                    continue  # south entrance (x = 70) replaces ground-floor windows i=8,9
                south_ops.append((xc - win_w * 0.5, xc + win_w * 0.5, zs, zs + wh))
                south_win_placements.append((key, xc, zs))
        if has_cube and cfg.get("entranceSouth"):
            ex = cx + 10.0
            south_ops.append((ex - 2.4, ex + 2.4, cz + 0.35, cz + 0.35 + 3.6))
        _wall_along_x(shell, x0, x1, y0, y0 + 0.30, cz, roof_z, brick, south_ops)
        for key, xc, zs in south_win_placements:
            place(key, None, (xc, y0, zs), 0.0)
        for i in b6_stair_bays:
            xc = xc_of(i)
            place("STAIR_1F_ENTRANCE", "3.30x3.10", (xc, y0, cz), 0.0)
            place("STAIR_CURTAIN_BAY", f"3.30x{(roof_z - 0.48) - 3.10:.2f}x4@2.20:3.65", (xc, y0, cz + 3.10), 0.0)
            # Symmetric interior bright white stairwell shafts + 5 dogleg flights on BOTH south & north bays!
            for sgn, y_glass, y_back in ((-1, y0 + 0.30, y0 + 4.30), (1, y1 - 0.30, y1 - 4.30)):
                yb0, yb1 = min(y_glass, y_back), max(y_glass, y_back)
                y_bw = (y_back, y_back + 0.16) if sgn < 0 else (y_back - 0.16, y_back)
                shell.extrude_x(xc - 1.68, xc + 1.68, [(y_bw[0], cz + 0.14), (y_bw[1], cz + 0.14), (y_bw[1], roof_z - 0.05), (y_bw[0], roof_z - 0.05)], shaft_wall, caps=True)
                shell.extrude_y(yb0, yb1, [(xc - 1.84, cz + 0.14), (xc - 1.68, cz + 0.14), (xc - 1.68, roof_z - 0.05), (xc - 1.84, roof_z - 0.05)], shaft_wall, caps=True)
                shell.extrude_y(yb0, yb1, [(xc + 1.68, cz + 0.14), (xc + 1.84, cz + 0.14), (xc + 1.84, roof_z - 0.05), (xc + 1.68, roof_z - 0.05)], shaft_wall, caps=True)
                y_st = (y0 + 0.32) if sgn < 0 else (y1 - 0.32)
                yaw_st = 0.0 if sgn < 0 else math.pi
                place("STAIR_FLIGHT_DOGLEG", "5.30x3.86", (xc, y_st, cz), yaw_st)
                # 4 storeys: ground flight + f=1,2 only (15 dogleg flights across 5 wells).
                for f in range(1, floors - 1):
                    place("STAIR_FLIGHT_DOGLEG", "3.65x3.80", (xc, y_st, floor_z(f)), yaw_st)
        # Plinth strips.
        shell.extrude_x(x0 - 0.15, x1 + 0.15, [(y1, 0.0), (y1 + 0.15, 0.0), (y1 + 0.15, 0.24), (y1, 0.24)], conc, caps=True)
        shell.extrude_y(y0 - 0.15, y1 + 0.15, [(x1, 0.0), (x1 + 0.15, 0.0), (x1 + 0.15, 0.24), (x1, 0.24)], conc, caps=True)
        if has_cube:
            shell.extrude_x(x0 + 7.6, x0 + 41.6, [(y0 - 0.15, 0.0), (y0, 0.0), (y0, 0.24), (y0 - 0.15, 0.24)], conc, caps=True)
            shell.extrude_x(x0 + 50.4, x1 + 0.15, [(y0 - 0.15, 0.0), (y0, 0.0), (y0, 0.24), (y0 - 0.15, 0.24)], conc, caps=True)

        # ---- B6 south entrance steps + south door master
        if cfg.get("entranceSouth"):
            ex = cx + 10.0
            shell.extrude_x(ex - 4.4, ex + 4.4, [(y0 - 2.4, cz), (y0, cz), (y0, cz + 0.18), (y0 - 2.4, cz + 0.18)], stone, caps=True)
            shell.extrude_x(ex - 4.0, ex + 4.0, [(y0 - 1.8, cz + 0.18), (y0, cz + 0.18), (y0, cz + 0.35), (y0 - 1.8, cz + 0.35)], stone, caps=True)
            place("B6_SOUTH_DOOR", None, (ex, y0, cz + 0.35), 0.0)

        # ---- B6 glass cube landing slab + stone crown / west edge frame (visible shell)
        if has_cube:
            cw = float(gc_cfg["width"])
            cd = float(gc_cfg["depth"])
            ch = float(gc_cfg["height"])
            px = float(gc_cfg.get("protrudeX", 3.2))
            oy = float(gc_cfg.get("offsetY", -1.8))
            gx1 = x0 + cw - px
            gx0 = gx1 - cw
            gy0 = y0 + oy
            gy1 = gy0 + cd
            lob_h = gfh
            up_z0 = cz + lob_h + 0.68
            up_z1 = cz + ch - 0.62
            # Pale-stone entrance landing with chamfered front edge.
            shell.extrude_x(gx0 - 1.25, gx1 + 0.25, [(gy0 - 1.45, cz - 0.05), (gy1 + 0.2, cz - 0.05), (gy1 + 0.2, cz + 0.14), (gy0 - 1.45, cz + 0.14)], stone, caps=True)
            # Wraparound white stone crown + SW corner stone pier above the curtain wall.
            shell.solid((gx0 - 0.05, gy0 - 0.25, up_z1), (gx1 + 0.25, gy1, cz + ch + 0.42), stone, bevel=0.018)
            shell.solid((gx0 - 0.05, gy0 - 0.25, up_z0), (gx0 + 0.62, gy0 + 0.40, cz + ch + 0.42), stone, bevel=0.018)

    # =====================================================================
    # Roof slab, parapets, penthouses, rooftop garden (visible SHELL)
    # =====================================================================
    pw = 0.45
    shell.solid((x0, y0, roof_z), (x1, y0 + pw, top_parapet), wall_mat, bevel=0.014)
    shell.solid((x0, y1 - pw, roof_z), (x1, y1, top_parapet), wall_mat, bevel=0.014)
    shell.solid((x0, y0 + pw, roof_z), (x0 + pw, y1 - pw, top_parapet), wall_mat, bevel=0.014)
    shell.solid((x1 - pw, y0 + pw, roof_z), (x1, y1 - pw, top_parapet), wall_mat, bevel=0.014)
    shell.extrude_x(x0 + pw, x1 - pw, [(y0 + pw, roof_z - 0.14), (y1 - pw, roof_z - 0.14), (y1 - pw, roof_z + 0.05), (y0 + pw, roof_z + 0.05)], roof_slab, caps=True)
    if w > 26:
        # V3 Phase E1: the fictional fluorescent-green rooftop lawn is gone.  The deck
        # is now a real light warm-grey waterproof concrete slab divided by pale
        # expansion-joint strips, with an orderly row of HVAC louvre units.
        rw_x0, rw_x1 = x0 + pw + 0.35, x1 - pw - 0.35
        rw_y0, rw_y1 = y0 + pw + 0.35, y1 - pw - 0.35
        shell.extrude_x(rw_x0, rw_x1, [(rw_y0, roof_z + 0.05), (rw_y1, roof_z + 0.05), (rw_y1, roof_z + 0.11), (rw_y0, roof_z + 0.11)], mats["roof_slab"], caps=True)
        for jx_r in (x0 + 12.0, cx, x1 - 12.0):
            if rw_x0 + 1.2 < jx_r < rw_x1 - 1.2:
                shell.extrude_y(rw_y0, rw_y1, [(jx_r - 0.09, roof_z + 0.11), (jx_r + 0.09, roof_z + 0.11), (jx_r + 0.09, roof_z + 0.145), (jx_r - 0.09, roof_z + 0.145)], mats["stone_light"], caps=True)
        shell.extrude_x(rw_x0, rw_x1, [(cy - 0.09, roof_z + 0.11), (cy + 0.09, roof_z + 0.11), (cy + 0.09, roof_z + 0.145), (cy - 0.09, roof_z + 0.145)], mats["stone_light"], caps=True)
        # Staircase penthouses with beveled overhanging stone caps + rooftop fire doors & clerestory louvers.
        if has_cube:
            ph_boxes = [(41.2, 46.2, cy - 3.2, cy + 3.2, 2.70), (83.2, 88.2, cy - 3.2, cy + 3.2, 2.70)]
        else:
            ph_boxes = [(x0 + 4.0, x0 + 10.5, cy - 3.2, cy + 3.2, 2.60), (x1 - 11.5, x1 - 5.5, cy - 2.8, cy + 2.8, 2.30)]
        for (px0, px1, py0, py1, ph_h) in ph_boxes:
            shell.solid((px0, py0, roof_z + 0.05), (px1, py1, roof_z + ph_h), wall_mat, bevel=0.015)
            shell.solid((px0 - 0.22, py0 - 0.22, roof_z + ph_h), (px1 + 0.22, py1 + 0.22, roof_z + ph_h + 0.26), stone, bevel=0.015)
            place("STAIR_PENTHOUSE_TRIM", None, (0.5 * (px0 + px1), py0, roof_z + 0.05), 0.0)
        # Rooftop low guardrails (chamfered slim bars).
        shell.extrude_x(x0 + pw + 0.4, x1 - pw - 0.4, [(y0 + pw + 0.3, top_parapet), (y0 + pw + 0.38, top_parapet), (y0 + pw + 0.38, top_parapet + 0.40), (y0 + pw + 0.3, top_parapet + 0.40)], mats["metal_dark"], caps=True)
        shell.extrude_x(x0 + pw + 0.4, x1 - pw - 0.4, [(y1 - pw - 0.38, top_parapet), (y1 - pw - 0.3, top_parapet), (y1 - pw - 0.3, top_parapet + 0.40), (y1 - pw - 0.38, top_parapet + 0.40)], mats["metal_dark"], caps=True)
        for off in (-6.0, 2.0, 9.0):
            place("AC_LOUVER_UNIT", None, (cx + off, cy + 2.6, roof_z + 0.11), 0.0)

    # =====================================================================
    # COLLIDE_<bid>_PIERS — brick columns, corridor piers, north pilasters
    # =====================================================================
    piers = ArchMesh(f"COLLIDE_{bid}_PIERS", ())
    if open_1f_hall:
        # 1F interior brick columns (3) with beveled granite plinths.
        for sx_p in (x0 + 5.8, x0 + 11.4, x0 + 17.0):
            piers.solid((sx_p - 0.47, y0 - 0.27, cz + 0.14), (sx_p + 0.47, y0 + 0.90, cz + 0.36), conc, bevel=0.014)
            piers.solid((sx_p - 0.42, y0 - 0.22, cz + 0.36), (sx_p + 0.42, y0 + 0.85, z_f1 - 0.22), wall_mat, bevel=0.012)
        # 1F outer colonnade (i=0..9): chamfered brick columns.
        for i in range(bays + 1):
            xp = xp_of(i)
            poly = _oct_rect(xp - 0.22, xp + 0.22, y0 - 1.38, y0, 0.014)
            piers.extrude_z(cz + 0.14, z_f1 - 0.22, poly, wall_mat, caps=True)
        # 2F-5F freestanding outer gallery columns (0.44 x 0.58) with 14 mm chamfered arrises.
        # V2 Stage 2 Module 1 hotfix: columns stand only at the outer railing line so a continuous
        # 1.65 m wide walkway (y0 - 0.80 .. y0 + 0.85) runs behind every bay.
        for i in range(bays + 1):
            xp = xp_of(i)
            poly = _oct_rect(xp - 0.22, xp + 0.22, y0 - 1.38, y0 - 0.80, 0.014)
            piers.extrude_z(z_f1 - 0.22, roof_z, poly, wall_mat, caps=True)
    if has_cube and cfg.get("entranceSouth"):
        ex = cx + 10.0
        for sx in (ex - 3.72, ex + 3.72):
            piers.solid((sx - 0.175, y0 - 2.0, cz + 0.35), (sx + 0.175, y0 - 1.65, cz + 4.95), stone, bevel=0.014)
    # North brick pilasters (even bays) with chamfered outer arrises.
    for i in range(0, bays + 1, 2):
        xp = xp_of(i)
        poly = [(xp - 0.16, y1), (xp + 0.16, y1), (xp + 0.16, y1 + 0.17), (xp + 0.15, y1 + 0.18), (xp - 0.15, y1 + 0.18), (xp - 0.16, y1 + 0.17)]
        piers.extrude_z(cz + 0.24, top_parapet - 0.14, poly, wall_mat, caps=True)

    # =====================================================================
    # COLLIDE_<bid>_PORTAL — giant west brick U-portal, ochre liners, slits
    # =====================================================================
    if has_portal:
        portal = ArchMesh(f"COLLIDE_{bid}_PORTAL", ())
        if has_cube:
            pf_y0 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
            pf_y1 = y1 + 0.25
            portal.solid((x0 - pf_d, pf_y0, cz), (x0, pf_y0 + pf_t, cz + pf_h), brick, bevel=0.018)
            portal.solid((x0 - pf_d, pf_y1 - pf_t, cz), (x0, pf_y1, cz + pf_h), brick, bevel=0.018)
            # V3 Round 2 W1-B §1.2: the independent 5-storey west frame now spans
            # X 20.40..34.50 (x0 - 3.60 .. x0 + 10.50) with its top decoupled from
            # `floors` at 22.170, flush with the 2#-5# teaching-wing skyline; the
            # glass cube keeps its 10.50 x 11.20 x 16.50 box inside this west bay.
            portal.solid((x0 - pf_d, pf_y0, cz + pf_h - 1.15), (x0 + float(gc_cfg["width"]), pf_y1, cz + pf_h), brick, bevel=0.018)
            # East frame pier (1.05 x 1.05) kept clear of the north facade window bays.
            portal.solid((x0 + float(gc_cfg["width"]) - pf_t, pf_y0, cz), (x0 + float(gc_cfg["width"]), pf_y0 + pf_t, cz + pf_h), brick, bevel=0.018)
            cheek_h = pf_h - 1.29 - 0.14
            span_y = (pf_y1 - pf_t - 0.14) - (pf_y0 + pf_t + 0.14)
            place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (x0 - pf_d + 0.10, pf_y0 + pf_t, cz + 0.14), 0.0)
            place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (x0 - pf_d + 0.10, pf_y1 - pf_t - 0.14, cz + 0.14), 0.0)
            place("PORTAL_LINER", f"3.50x{span_y:.2f}x0.14", (x0 - pf_d + 0.10, pf_y0 + pf_t + 0.14, cz + pf_h - 1.29), 0.0)
            # Open-air 1F foyer floor (back wall opens through glazed STAIR_1F_ENTRANCE into stairwell!)
            inner_y0, inner_y1 = pf_y0 + pf_t, pf_y1 - pf_t
            portal.extrude_x(x0 - pf_d + 0.10, x0, [(inner_y0, cz), (inner_y1, cz), (inner_y1, cz + 0.14), (inner_y0, cz + 0.14)], mats["int_tile_floor"], caps=True)
        else:
            # B2-B5 portal: south leg punched for 4 recessed flank slits.
            slit_x0, slit_x1 = x0 - pf_d + pf_d * 0.28, x0 - pf_d + pf_d * 0.82  # 21.408 .. 23.352
            slit_xc = 0.5 * (slit_x0 + slit_x1)
            portal.solid((x0 - pf_d, y0 - 0.25, cz), (slit_x0, y0 + 0.80, cz + pf_h), brick, bevel=0.018)
            portal.solid((slit_x1, y0 - 0.25, cz), (x0, y0 + 0.80, cz + pf_h), brick, bevel=0.018)
            cur = cz
            # V3 Phase E1: the slit band is split by a slim brick pier into an
            # asymmetric long + short horizontal slot pair on every floor.
            pier_x0 = slit_x0 + 1.34
            pier_x1 = pier_x0 + 0.104
            for f in range(1, floors):
                zs = floor_z(f) + 1.25
                if zs > cur + 0.02:
                    portal.extrude_x(slit_x0, slit_x1, [(y0 - 0.25, cur), (y0 + 0.80, cur), (y0 + 0.80, zs), (y0 - 0.25, zs)], brick, caps=True)
                portal.extrude_x(pier_x0, pier_x1, [(y0 - 0.25, zs), (y0 + 0.80, zs), (y0 + 0.80, zs + 0.56), (y0 - 0.25, zs + 0.56)], brick, caps=True)
                cur = zs + 0.56
            if cur < cz + pf_h:
                portal.extrude_x(slit_x0, slit_x1, [(y0 - 0.25, cur), (y0 + 0.80, cur), (y0 + 0.80, cz + pf_h), (y0 - 0.25, cz + pf_h)], brick, caps=True)
            portal.solid((x0 - pf_d, y1 - 0.80, cz), (x0, y1 + 0.25, cz + pf_h), brick, bevel=0.018)
            portal.solid((x0 - pf_d, y0 - 0.25, cz + pf_h - 1.15), (x0, y1 + 0.25, cz + pf_h), brick, bevel=0.018)
            cheek_h = pf_h - 1.29 - 0.14
            span_y = (y1 - 0.94) - (y0 + 0.94)
            place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (x0 - pf_d + 0.10, y0 + 0.80, cz + 0.14), 0.0)
            place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (x0 - pf_d + 0.10, y1 - 0.94, cz + 0.14), 0.0)
            place("PORTAL_LINER", f"3.50x{span_y:.2f}x0.14", (x0 - pf_d + 0.10, y0 + 0.94, cz + pf_h - 1.29), 0.0)
            for f in range(1, floors):
                # V3 Phase E1: asymmetric long + short horizontal slot pair per floor.
                place("PORTAL_SLIT_LONG", None, (slit_x0 + 0.67, y0 - 0.25, floor_z(f) + 1.25), 0.0)
                place("PORTAL_SLIT_SHORT", None, (slit_x1 - 0.25, y0 - 0.25, floor_z(f) + 1.25), 0.0)
        finish_obj(portal, f"COLLIDE_{bid}_PORTAL", 20000)

    # =====================================================================
    # COLLIDE_<bid>_DECK — corridor slabs, 1F ceiling, balcony slabs, half-walls
    # =====================================================================
    deck = ArchMesh(f"COLLIDE_{bid}_DECK", ())
    if open_1f_hall:
        # 2F floor slab doubles as the 1F corridor ceiling (bottom 3.63, deck top 4.01).
        z1b, z1t = z_f1 - 0.22, z_f1 + 0.16
        prof1 = [
            (y_cor_n_fin, z1t), (gal_y0 + 0.012, z1t), (gal_y0, z1t - 0.012), (gal_y0, z1b + 0.012),
            (gal_y0 + 0.012, z1b), (gal_y0 + 0.028, z1b), (gal_y0 + 0.028, z1b + 0.012),
            (gal_y0 + 0.044, z1b + 0.012), (gal_y0 + 0.044, z1b), (y_cor_n_fin, z1b),
        ]
        # Span x0+0.30 .. x1-0.30 (hidden between the gable walls), 2 mm shy of the north wall face.
        prof1s = [(y_cor_n_fin - 0.002, pz) if i == 0 or i == 9 else (py, pz) for i, (py, pz) in enumerate(prof1)]
        deck.extrude_x(x0 + 0.30, x1 - 0.30, prof1s, stone, caps=True)
        # 3F-5F gallery slabs with underside drip groove near the south nose.
        for f in range(2, floors):
            zf = floor_z(f)
            prof = [
                (y_cor_back, zf + 0.16), (gal_y0 + 0.012, zf + 0.16), (gal_y0, zf + 0.148), (gal_y0, zf - 0.128),
                (gal_y0 + 0.012, zf - 0.14), (gal_y0 + 0.028, zf - 0.14), (gal_y0 + 0.028, zf - 0.128),
                (gal_y0 + 0.044, zf - 0.128), (gal_y0 + 0.044, zf - 0.14), (y_cor_back, zf - 0.14),
            ]
            deck.extrude_x(usable_x0 - 0.44, usable_x1 + 0.44, prof, stone, caps=True)
        # Dark matte soffit backing behind the 1F ceiling louvers.
        deck.extrude_x(x0, end_x, [(y0 + 0.02, z_f1 - 0.238), (y_cor_n_fin, z_f1 - 0.238), (y_cor_n_fin, z_f1 - 0.225), (y0 + 0.02, z_f1 - 0.225)], conc, caps=True)
        # White perimeter coffer bulkheads + transverse structural beams.
        deck.extrude_x(x0, end_x, [(y_cor_n_fin - 0.32, z_f1 - 0.32), (y_cor_n_fin, z_f1 - 0.32), (y_cor_n_fin, z_f1 - 0.20), (y_cor_n_fin - 0.32, z_f1 - 0.20)], white, caps=True)
        deck.extrude_x(x0, end_x, [(y0, z_f1 - 0.32), (y0 + 0.28, z_f1 - 0.32), (y0 + 0.28, z_f1 - 0.20), (y0, z_f1 - 0.20)], white, caps=True)
        for bx in (x0 + 5.8, x0 + 11.4, x0 + 17.0):
            deck.extrude_y(y0 + 0.28, y_cor_n_fin - 0.32, [(bx - 0.19, z_f1 - 0.32), (bx + 0.19, z_f1 - 0.32), (bx + 0.19, z_f1 - 0.20), (bx - 0.19, z_f1 - 0.20)], white, caps=True)
        # 1F white courtyard half-wall spandrels between outer columns (i=1 bay, i=0 west entry left open).
        col_xs = [xp_of(i) for i in range(bays + 1)]
        for i in range(1, 4):
            xa, xb = col_xs[i] + 0.22, col_xs[i + 1] - 0.22
            if xb - xa < 0.3:
                continue
            deck.extrude_x(xa, xb, [(y0 - 0.04, cz + 0.14), (y0 + 0.12, cz + 0.14), (y0 + 0.12, cz + 1.25), (y0 - 0.04, cz + 1.25)], white, caps=True)
            deck.extrude_x(xa - 0.02, xb + 0.02, [(y0 - 0.08, cz + 1.25), (y0 + 0.16, cz + 1.25), (y0 + 0.16, cz + 1.29), (y0 - 0.08, cz + 1.29)], stone, caps=True)

        # ---- Staggered cantilevered balconies inside the west U-portal (f=1..4)
        proxy_prof = [
            (24.0, 0.12), (21.420, 0.12), (21.408, 0.108), (21.408, -0.168), (21.420, -0.18),
            (21.436, -0.18), (21.436, -0.168), (21.452, -0.168), (21.452, -0.18),
            (22.56, -0.18), (22.56, -0.156), (22.72, -0.156), (22.72, -0.18), (24.0, -0.18),
        ]
        for f in range(1, floors):
            zf = floor_z(f)
            sl_a, sl_b = (y0 + 1.20, cy + 2.80) if (f % 2 == 1) else (cy - 2.80, y1 - 1.20)
            deck.extrude_y(sl_a, sl_b, [(px, zf + pz) for (px, pz) in proxy_prof], stone, caps=True)
            deck.extrude_y(y0 + 1.20, y1 - 1.20, [(24.0, zf - 0.14), (22.70, zf - 0.14), (22.70, zf + 0.06), (24.0, zf + 0.06)], stone, caps=True)
            mid = 0.5 * (sl_a + sl_b)
            glass_L = (sl_b - 0.15) - (sl_a + 0.15)
            w_panel = (glass_L - 5 * 0.012) / 6.0
            w_var = f"{w_panel:.4f}"
            for k in range(6):
                yk = sl_a + 0.15 + w_panel * 0.5 + k * (w_panel + 0.012)
                place("BALCONY_GLASS", w_var, (21.508, yk, zf + 0.12), 0.0)
            for k in range(7):
                yj = sl_a + 0.15 + k * (w_panel + 0.012) - 0.006
                place("BALCONY_POST", None, (21.508, yj, zf + 0.12), 0.0)
                if 0 < k < 6:
                    for dz_c in (0.24, 0.72):
                        place("BALCONY_GLASS_CLAMP", None, (21.508, yj, zf + 0.12 + dz_c), 0.0)
            place("BALCONY_CAP", f"{glass_L:.4f}", (21.508, mid, zf + 0.12), 0.0)
            place("BALCONY_SHOE", f"{glass_L:.4f}", (21.508, mid, zf + 0.12), 0.0)
            place("BALCONY_SLAB_TRIM", "5.2000", (22.64, mid, zf - 0.18), 0.0)
    elif has_cube:
        # B6 portal bay balconies (full-width slabs inside the north U-portal).
        pf_y0_b6 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
        pf_y1_b6 = y1 + 0.25
        inner_y0_b6, inner_y1_b6 = pf_y0_b6 + pf_t, pf_y1_b6 - pf_t
        proxy_prof = [
            (24.0, 0.12), (21.420, 0.12), (21.408, 0.108), (21.408, -0.168), (21.420, -0.18),
            (21.436, -0.18), (21.436, -0.168), (21.452, -0.168), (21.452, -0.18),
            (22.56, -0.18), (22.56, -0.156), (22.72, -0.156), (22.72, -0.18), (24.0, -0.18),
        ]
        for f in range(1, floors):
            zf = floor_z(f)
            deck.extrude_y(inner_y0_b6, inner_y1_b6, [(px, zf + pz) for (px, pz) in proxy_prof], stone, caps=True)
            mid = 0.5 * (inner_y0_b6 + inner_y1_b6)
            glass_L = (inner_y1_b6 - 0.15) - (inner_y0_b6 + 0.15)
            w_panel = (glass_L - 3 * 0.012) / 4.0
            w_var = f"{w_panel:.4f}"
            for k in range(4):
                yk = inner_y0_b6 + 0.15 + w_panel * 0.5 + k * (w_panel + 0.012)
                place("BALCONY_GLASS", w_var, (21.508, yk, zf + 0.12), 0.0)
            for k in range(5):
                yj = inner_y0_b6 + 0.15 + k * (w_panel + 0.012) - 0.006
                place("BALCONY_POST", None, (21.508, yj, zf + 0.12), 0.0)
                if 0 < k < 4:
                    for dz_c in (0.24, 0.72):
                        place("BALCONY_GLASS_CLAMP", None, (21.508, yj, zf + 0.12 + dz_c), 0.0)
            place("BALCONY_CAP", f"{glass_L:.4f}", (21.508, mid, zf + 0.12), 0.0)
            place("BALCONY_SHOE", f"{glass_L:.4f}", (21.508, mid, zf + 0.12), 0.0)
            place("BALCONY_SLAB_TRIM", "4.0000", (22.64, mid, zf - 0.18), 0.0)

    # =====================================================================
    # Ground floor hall floor GROUND_<bid>_HALL + 1F open-air corridor details
    # =====================================================================
    if open_1f_hall:
        g_am = ArchMesh(f"GROUND_{bid}_HALL", ())
        g_am.extrude_x(x0 - pf_d - 0.6, x0 + 22.05, [(y0 - 1.32, cz - 0.08), (y0 + 4.17, cz - 0.08), (y0 + 4.17, cz + 0.14), (y0 - 1.32, cz + 0.14)], mats["int_tile_floor"], caps=True, tile=3.2)
        finish_obj(g_am, f"GROUND_{bid}_HALL", 2000)

        # Wainscot (stone) + dark baseboard strips on the 1F north wall around openings.
        door_xs = (x0 + 3.2, x0 + 9.0, x0 + 14.8, x0 + 19.6)
        win_xs = tuple(dx + 2.80 for dx in door_xs[:3])
        hyd_xc = x0 + 1.70
        openings_x = [(hyd_xc - 0.35, hyd_xc + 0.35, cz + 0.36), ]
        for dx in door_xs:
            openings_x.append((dx - 0.57, dx + 0.57, cz + 0.14))
        for wx in win_xs:
            openings_x.append((wx - 1.30, wx + 1.30, cz + 1.00))
        openings_x.sort()
        yw = y_cor_n_fin
        def _wainscot_strip(xa: float, xb: float, ztop: float) -> None:
            if xb - xa < 0.05 or ztop <= cz + 0.16:
                return
            shell.extrude_x(xa, xb, [(yw, cz + 0.14), (yw - 0.028, cz + 0.14), (yw - 0.028, cz + 0.26), (yw - 0.015, cz + 0.26), (yw - 0.015, ztop - 0.012), (yw, ztop)], mats["concrete_dark"], caps=False)
            shell.extrude_x(xa, xb, [(yw - 0.027, cz + 0.26), (yw - 0.015, cz + 0.261), (yw - 0.015, ztop), (yw - 0.027, ztop)], stone, caps=False)
        cur_x = x0 + 0.30
        for (ox0, ox1, ozb) in openings_x:
            ox0 = max(ox0, x0 + 0.30)
            ox1 = max(ox1, x0 + 0.30)
            _wainscot_strip(cur_x, ox0, cz + 1.25)
            if ozb > cz + 0.30:
                _wainscot_strip(ox0, ox1, min(cz + 1.25, ozb - 0.03))
            cur_x = ox1
        _wainscot_strip(cur_x, end_x, cz + 1.25)

        # 1F classroom doors / windows / hydrant / soffit louvers / LEDs / directory / furniture.
        for dx in door_xs:
            place("CORRIDOR_DOOR_1F", None, (dx, y_cor_n_fin, cz + 0.14), 0.0)
        for wx in win_xs:
            place("CLASS_WIN_1F", None, (wx, y_cor_n_fin, cz + 1.00), 0.0)
        place("HYDRANT_BOX", None, (hyd_xc, y_cor_n_fin, hyd_z0), 0.0)
        for k in range(26):
            xs = x0 + 0.35 + k * 0.84
            place("SOFFIT_SLAT", None, (xs, y0 + 0.28, z_f1 - 0.30), 0.0)
        for k in range(7):
            xl = x0 + 1.6 + k * 3.05
            place("SOFFIT_LED", None, (xl, y0 + 2.055, z_f1 - 0.295), 0.0)
        place("DIRECTORY_BOARD", None, (x0, y_cor_n_fin + 1.35, cz + 0.92), -math.pi * 0.5)
        for sx_p in (x0 + 5.8, x0 + 11.4, x0 + 17.0):
            place("CORRIDOR_DESK", None, (sx_p + 1.15, y0 + 0.56, cz + 0.14), math.pi)
            place("CORRIDOR_PLANTER", None, (sx_p - 0.78, y0 + 0.38, cz + 0.14), 0.0)

    # =====================================================================
    # 2F-5F open-air corridor gallery modules (B2-B5)
    # =====================================================================
    if has_outer_cor:
        for f in range(1, floors):
            zf = floor_z(f)
            for i in range(bays):
                xc = xc_of(i)
                door_bay = (i % 2 == 1)
                place("CORRIDOR_BAY_DOOR" if door_bay else "CORRIDOR_BAY_PLAIN", None, (xc, y0, zf), 0.0)
                if door_bay:
                    place("WIN_GALLERY_NARROW", None, (xc - 0.302, y_cor_back, zf + 1.21), 0.0)
                    place("CORRIDOR_DOOR_UPPER", None, (xc + 1.363, y_cor_back, zf + 0.16), 0.0)
                else:
                    place("WIN_GALLERY_PLAIN", None, (xc, y_cor_back, zf + 1.21), 0.0)
                place("CORRIDOR_RAIL", None, (xc, gal_y0 + 0.08, zf + 0.16), 0.0)
                if (i + f) % 2 == 1:
                    place("CORRIDOR_PLANTER", None, (xc - 0.65, gal_y0 + 0.26, zf + 0.16), 0.0)
                    place("CORRIDOR_PLANTER", None, (xc + 0.65, gal_y0 + 0.26, zf + 0.16), 0.0)
                if i in (0, 4, 8):
                    place("CORRIDOR_DESK", None, (xc, y_cor_back - 0.30, zf + 0.16), math.pi)
            for i in range(bays + 1):
                xp = xp_of(i)
                place("CORRIDOR_PIER_TRIM", None, (xp, y0 - 1.405, zf + 0.16), 0.0)

    # =====================================================================
    # Roof coping segments, downspouts, wall AC units, portal rafters, B6 pieces
    # =====================================================================
    def _lay_coping(face: str, a0: float, a1: float, fixed: float, ztop: float) -> None:
        L = a1 - a0
        n = max(1, int(round(L / 3.0)))
        seg = (L - (n - 1) * 0.01) / n
        var = f"{seg:.4f}"
        for k in range(n):
            c = a0 + seg * 0.5 + k * (seg + 0.01)
            if face == "S":
                place("PARAPET_COPING_SEG", var, (c, fixed, ztop), 0.0)
            elif face == "N":
                place("PARAPET_COPING_SEG", var, (c, fixed, ztop), math.pi)
            elif face == "W":
                place("PARAPET_COPING_SEG", var, (fixed, c, ztop), -math.pi * 0.5)
            else:
                place("PARAPET_COPING_SEG", var, (fixed, c, ztop), math.pi * 0.5)

    _lay_coping("S", x0, x1, y0, top_parapet)
    _lay_coping("N", x0, x1, y1, top_parapet)
    _lay_coping("W", y0 + 0.53, y1 - 0.53, x0, top_parapet)
    _lay_coping("E", y0 + 0.53, y1 - 0.53, x1, top_parapet)

    # Downspouts next to even-bay north pilasters.
    pipe_L = f"{(roof_z + 0.10) - 0.55:.2f}"
    for i in range(0, bays + 1, 2):
        xp = xp_of(i)
        place("DOWNSPOUT", pipe_L, (xp + 0.24, y1 + 0.0825, cz + 0.55), 0.0)
    # Wall-mounted beveled AC condensers on north ends.
    for f in range(1, floors):
        zf = floor_z(f)
        for i in (0, bays - 1):
            xp = xp_of(i)
            place("AC_WALL_UNIT", None, (xp + 0.85, y1 + 0.23, zf + 0.58), math.pi)

    # West portal rafters + end caps (hanging under the ochre-lined header soffit).
    if has_portal:
        if has_cube:
            pf_y0 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
            pf_y1 = y1 + 0.25
            r_y0, r_y1 = pf_y0 + pf_t + 0.14, pf_y1 - pf_t - 0.14
            r_L = r_y1 - r_y0
            r_zc = cz + pf_h - 1.29 - 0.16
            for k in range(5):
                xk = x0 - pf_d + 0.38 + k * 0.64
                place("PORTAL_RAFTER", f"{r_L:.2f}", (xk, r_y0, r_zc), 0.0)
                for yc_cap in (r_y0 - 0.012, r_y1 + 0.012):
                    place("PORTAL_RAFTER_CAP", None, (xk, yc_cap, r_zc), 0.0)
        else:
            r_y0, r_y1 = y0 + 0.94, y1 - 0.94
            r_L = r_y1 - r_y0
            r_zc = cz + pf_h - 1.29 - 0.16
            for k in range(5):
                xk = x0 - pf_d + 0.38 + k * 0.64
                place("PORTAL_RAFTER", f"{r_L:.2f}", (xk, r_y0, r_zc), 0.0)
                for yc_cap in (r_y0 - 0.012, r_y1 + 0.012):
                    place("PORTAL_RAFTER_CAP", None, (xk, yc_cap, r_zc), 0.0)

    # =====================================================================
    # B6 麓山楼: fluted cheek, curtain grid, lobby columns/handles/downlights, canopy AC
    # =====================================================================
    if has_cube:
        cw = float(gc_cfg["width"])
        cd = float(gc_cfg["depth"])
        ch = float(gc_cfg["height"])
        px = float(gc_cfg.get("protrudeX", 3.2))
        oy = float(gc_cfg.get("offsetY", -1.8))
        gx1 = x0 + cw - px
        gx0 = gx1 - cw
        gy0 = y0 + oy
        gy1 = gy0 + cd
        lob_h = gfh
        up_z0 = cz + lob_h + 0.68
        place("B6_CURTAIN_GRID", None, (gx0, gy0, 0.0), 0.0)
        place("B6_LOBBY_INTERIOR", None, (gx0, gy0, 0.0), 0.0)
        place("B6_FLUTED_CHEEK", None, (gx0 - 0.06, gy0 + cd * 0.40, up_z0), 0.0)
        col_h = f"{lob_h - 0.16:.2f}"
        for (cx_c, cy_c) in (
            (gx0 + 0.40, gy0 + 0.40),
            (gx0 + 0.40, gy1 - 0.40),
            (gx0 + 0.40, gy0 + cd * 0.44 + 0.21),
        ):
            place("LOBBY_COLUMN", col_h, (cx_c, cy_c, cz + 0.16), 0.0)
        for y_entry in (gy0 + cd * 0.25, gy0 + cd * 0.72):
            for dy_h in (-0.20, 0.20):
                place("LOBBY_PULL_HANDLE", None, (gx0 + 0.43, y_entry + dy_h, cz + 1.00), -math.pi * 0.5)
        # 6 + 4 recessed circular soffit downlights under the high canopy.
        for k in range(6):
            y_l = gy0 + 1.2 + k * ((cd - 2.4) / 5.0)
            place("CANOPY_DOWNLIGHT", None, (gx0 - 0.62, y_l, cz + lob_h), 0.0)
        for k in range(4):
            x_l = gx0 + 1.5 + k * ((cw - 3.0) / 3.0)
            place("CANOPY_DOWNLIGHT", None, (x_l, gy0 - 0.80, cz + lob_h), 0.0)
        # 3 beveled AC condenser units on the canopy top ledge (facing west).
        for y_ac in (gy0 + cd * 0.43, gy0 + cd * 0.515, gy1 - 1.10):
            place("AC_CANOPY_UNIT", None, (gx0 - 0.56, y_ac, cz + lob_h + 0.68), -math.pi * 0.5)
        if gc_cfg.get("louverRoof"):
            for k in range(5):
                xk = gx1 + 0.5 + k * 0.85
                place("ROOF_LOUVER_BLADE", f"{cd - 3.4:.2f}", (xk, gy0 + 2.8, roof_z - 0.15), 0.0)

        # DECOR_B6_SOUTH_MAIN_CANOPY: high cantilevered chamfered white canopy + south entrance canopy.
        canopy = ArchMesh(f"DECOR_{bid}_CANOPY", ())
        c_lo = (gx0 - 1.15, gy0 - 1.55, cz + lob_h)
        c_hi = (gx1 + 0.25, gy1 + 0.25, cz + lob_h + 0.68)
        canopy.solid(c_lo, c_hi, stone, bevel=0.022)
        # Fascia panel joint shadow reveals (6 mm wide dark quads slightly proud of the fascia).
        c_top = c_hi[2]
        y_face_c = c_lo[1]
        x_face_c = c_lo[0]
        y_len = c_hi[1] - c_lo[1]
        x_len = c_hi[0] - c_lo[0]
        for j in range(1, int(x_len / 1.2) + 1):
            xj = c_lo[0] + j * 1.2
            if xj > c_hi[0] - 0.2:
                break
            canopy.quad((xj - 0.004, y_face_c - 0.001, c_lo[2] + 0.02), (xj + 0.004, y_face_c - 0.001, c_lo[2] + 0.02), (xj + 0.004, y_face_c - 0.001, c_top - 0.02), (xj - 0.004, y_face_c - 0.001, c_top - 0.02), conc)
        for j in range(1, int(y_len / 1.2) + 1):
            yj = c_lo[1] + j * 1.2
            if yj > c_hi[1] - 0.2:
                break
            canopy.quad((x_face_c - 0.001, yj - 0.004, c_lo[2] + 0.02), (x_face_c - 0.001, yj + 0.004, c_lo[2] + 0.02), (x_face_c - 0.001, yj + 0.004, c_top - 0.02), (x_face_c - 0.001, yj - 0.004, c_top - 0.02), conc)
        # 45 mm inward-sloped metal flashing cap along the top fascia edge.
        canopy.extrude_y(c_lo[1], c_hi[1], [(c_lo[0] - 0.004, c_top - 0.004), (c_lo[0] + 0.046, c_top - 0.004), (c_lo[0] + 0.046, c_top + 0.036), (c_lo[0] - 0.004, c_top + 0.012)], mats["metal_white"], caps=True)
        canopy.extrude_x(c_lo[0], c_hi[0], [(c_lo[1] - 0.004, c_top - 0.004), (c_lo[1] + 0.046, c_top - 0.004), (c_lo[1] + 0.046, c_top + 0.036), (c_lo[1] - 0.004, c_top + 0.012)], mats["metal_white"], caps=True)
        # Underside soffit lip (80 wide x 35 deep) forming a continuous perimeter drip edge.
        z_lip0, z_lip1 = cz + lob_h - 0.035, cz + lob_h
        canopy.extrude_y(c_lo[1], c_hi[1], [(c_lo[0], z_lip0), (c_lo[0] + 0.08, z_lip0), (c_lo[0] + 0.08, z_lip1), (c_lo[0], z_lip1)], stone, caps=True)
        canopy.extrude_x(c_lo[0], c_hi[0], [(c_lo[1], z_lip0), (c_lo[1] + 0.08, z_lip0), (c_lo[1] + 0.08, z_lip1), (c_lo[1], z_lip1)], stone, caps=True)
        canopy.extrude_y(c_lo[1], c_hi[1], [(c_hi[0], z_lip0), (c_hi[0] - 0.08, z_lip0), (c_hi[0] - 0.08, z_lip1), (c_hi[0], z_lip1)], stone, caps=True)
        canopy.extrude_x(c_lo[0], c_hi[0], [(c_hi[1], z_lip0), (c_hi[1] - 0.08, z_lip0), (c_hi[1] - 0.08, z_lip1), (c_hi[1], z_lip1)], stone, caps=True)
        # South entrance canopy at x = 70 (z = 4.95..5.33, 0.38 thick, chamfered).
        if cfg.get("entranceSouth"):
            ex = cx + 10.0
            can_z = cz + gfh - 0.35
            canopy.solid((ex - 4.2, y0 - 2.2, can_z), (ex + 4.2, y0, can_z + 0.38), stone, bevel=0.03)
            canopy.extrude_x(ex - 1.6, ex + 1.6, [(y0 - 1.4, can_z - 0.03), (y0 - 0.8, can_z - 0.03), (y0 - 0.8, can_z + 0.01), (y0 - 1.4, can_z + 0.01)], mats["lamp_glow"], caps=True)
        finish_obj(canopy, f"DECOR_{bid}_CANOPY", 4000)

    # =====================================================================
    # DECOR_<bid>_SIGN — borderless 3D cobalt-metal official building name
    # =====================================================================
    vsign = cfg.get("verticalSign")
    sign_text = VERTICAL_SIGN_TEXT.get(vsign or "")
    if has_portal and sign_text:
        sign_am = ArchMesh(f"DECOR_{bid}_SIGN", ())
        if has_cube:
            # B6: the west portal south brick face starts at the north edge of the
            # glass cube, so the plaque hangs high above the curtain-wall crown.
            sign_y = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
        else:
            sign_y = y0 - 0.25
        _build_3d_vertical_sign(
            sign_am,
            sign_text,
            "-Y",
            x0 - pf_d + 0.92,
            sign_y,
            cz + pf_h - 1.55,
            1.05,
            1.22,
            mats,
            col,
        )
        finish_obj(sign_am, f"DECOR_{bid}_SIGN", 20000)

    # =====================================================================
    # COLLIDE_PROXY_<bid>_INFILL / _LOBBY — hidden single-material collision seals
    # =====================================================================
    infill = ArchMesh(f"COLLIDE_PROXY_{bid}_INFILL", ())
    ci = mats["concrete_dark"]
    infill.proxy_box((x0, y1 - 0.45, cz), (x1, y1 - 0.30, roof_z), ci)
    infill.proxy_box((x1 - 0.45, y0, cz), (x1 - 0.30, y1, roof_z), ci)
    if open_1f_hall:
        infill.proxy_box((x0, y_cor_back + 0.30, z_f1 - 0.22), (x1, y_cor_back + 0.45, roof_z), ci)
        infill.proxy_box((x0 + 0.30, y0, z_f1 - 0.22), (x0 + 0.45, y1, roof_z), ci)
        infill.proxy_box((x0 + 0.30, y_cor_n_fin, cz + 0.14), (x0 + 0.45, y1, z_f1), ci)
        infill.proxy_box((x0 + 0.30, y_cor_n_fin + 0.40, cz + 0.14), (end_x, y_cor_n_fin + 0.55, z_f1), ci)
        infill.proxy_box((end_x, y0 + 0.30, cz + 0.14), (x1, y0 + 0.45, z_f1), ci)
        infill.proxy_box((end_x + 0.30, y0 + 0.30, cz + 0.14), (end_x + 0.45, y_cor_n_fin, z_f1), ci)
    elif has_cube:
        gx1_in = x0 + float(gc_cfg["width"]) - float(gc_cfg.get("protrudeX", 3.2))
        gy1_in = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"])
        infill.proxy_box((gx1_in, y0 + 0.30, cz), (x1, y0 + 0.45, cz + gfh), ci)
        infill.proxy_box((x0, y0 + 0.30, cz + gfh), (x1, y0 + 0.45, roof_z), ci)
        infill.proxy_box((x0 + 0.30, gy1_in, cz), (x0 + 0.45, y1, cz + gfh), ci)
        infill.proxy_box((x0 + 0.30, y0, cz + gfh), (x0 + 0.45, y1, roof_z), ci)
    else:
        infill.proxy_box((x0, y0 + 0.30, cz), (x1, y0 + 0.45, roof_z), ci)
        infill.proxy_box((x0 + 0.30, y0, cz), (x0 + 0.45, y1, roof_z), ci)
    finish_obj(infill, f"COLLIDE_PROXY_{bid}_INFILL", 2000)

    if has_cube:
        lobby = ArchMesh(f"COLLIDE_PROXY_{bid}_LOBBY", ())
        # Seal west + south lobby glazing front (player cannot enter through glass).
        lobby.proxy_box((gx0 + 0.44, gy0 + 0.40, cz + 0.16), (gx0 + 0.60, gy1 - 0.10, cz + lob_h), ci)
        lobby.proxy_box((gx0 + 0.44, gy0 + 0.32, cz + 0.16), (gx1 - 0.15, gy0 + 0.48, cz + lob_h), ci)
        finish_obj(lobby, f"COLLIDE_PROXY_{bid}_LOBBY", 1000)

    # =====================================================================
    # Finish visible COLLIDE meshes
    # =====================================================================
    finish_obj(shell, f"COLLIDE_{bid}_SHELL", 40000)
    finish_obj(piers, f"COLLIDE_{bid}_PIERS", 20000)
    finish_obj(deck, f"COLLIDE_{bid}_DECK", 20000)
    return objects


def build_dorm_building(
    cfg: dict[str, Any],
    defaults: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build B1_NORTH_LONG (寝室楼): distinct 6-story residential dormitory with private recessed balconies & solar roof."""
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    floors = int(cfg.get("floors", 6))
    fh = float(cfg.get("floorHeight", 3.55))
    parapet_h = 1.25
    total_h = floors * fh
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5
    wall_mat = mats["brick_warm"]
    trim_mat = mats["stone_light"]

    mb = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))

    # Ground plinth & clean main masonry mass (NO giant cantilevered teaching-wing west portal frame!)
    mb.add_box_bounds(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, cz - 0.35, cz + 0.26, mats["concrete_dark"], 4.0)
    mb.add_box_bounds(x0, x1, y0, y1, cz + 0.26, cz + total_h, wall_mat, 4.2)

    # Distinct light-stone horizontal waist band between 1F base and 2F–6F residential balconies
    mb.add_box_bounds(x0 - 0.22, x1 + 0.22, y0 - 0.24, y1 + 0.24, cz + fh - 0.16, cz + fh + 0.14, trim_mat, 3.8)
    # Subtle pale-stone corner vertical pilasters framing dorm block cleanly
    for px in (x0 - 0.08, x1 - 0.32):
        mb.add_box_bounds(px, px + 0.40, y0 - 0.12, y0 + 0.28, cz + 0.26, cz + total_h, trim_mat, 3.5)
        mb.add_box_bounds(px, px + 0.40, y1 - 0.28, y1 + 0.12, cz + 0.26, cz + total_h, trim_mat, 3.5)

    # 12 individual recessed residential dorm room balconies on Floors 2–6 South facade (aerial_real_oblique.jpg!)
    bays = int(cfg.get("windowBaysX", 12))
    bx_start = x0 + 2.8
    bx_end = x1 - 2.8
    bay_w = (bx_end - bx_start) / max(bays, 1)

    for f in range(floors):
        zf = cz + f * fh
        if f == 0:
            # Ground-floor base: crisp residential casement windows flanking the central dorm lobby entrance
            for i in range(bays):
                xc = bx_start + (i + 0.5) * bay_w
                if abs(xc - cx) < 3.6:
                    continue
                _add_recessed_window_y(mb, xc, y0, zf + 0.95, min(2.4, bay_w * 0.56), 1.85, -1, mats)
            # Central wide dormitory lobby entrance on South face (matching exteriorDoor [56, 63, 0]!)
            mb.add_box_bounds(cx - 4.4, cx + 4.4, y0 - 2.55, y0, cz, cz + 0.18, trim_mat, 3.0)
            mb.add_box_bounds(cx - 4.0, cx + 4.0, y0 - 1.85, y0, cz + 0.18, cz + 0.34, trim_mat, 3.0)
            mb.add_box_bounds(cx - 4.6, cx + 4.6, y0 - 2.45, y0 + 0.04, cz + 3.42, cz + 3.76, mats["metal_dark"], 2.8)
            mb.add_box_bounds(cx - 4.2, cx - 3.85, y0 - 2.25, y0 - 1.90, cz + 0.34, cz + 3.42, trim_mat, 2.0)
            mb.add_box_bounds(cx + 3.85, cx + 4.2, y0 - 2.25, y0 - 1.90, cz + 0.34, cz + 3.42, trim_mat, 2.0)
            mb.add_box_bounds(cx - 4.26, cx - 3.79, y0 - 2.31, y0 - 1.84, cz + 0.34, cz + 0.62, mats["concrete_dark"], 1.5)
            mb.add_box_bounds(cx + 3.79, cx + 4.26, y0 - 2.31, y0 - 1.84, cz + 0.34, cz + 0.62, mats["concrete_dark"], 1.5)
            # Paired decorative potted green shrubs flanking dormitory main entrance steps
            for sx_sh in (cx - 4.85, cx + 4.85):
                mb.add_box((sx_sh, y0 - 1.55, cz + 0.28), (0.58, 0.58, 0.56), mats["concrete_dark"], 1.5)
                mb.add_icosphere((sx_sh, y0 - 1.55, cz + 0.78), (0.46, 0.46, 0.44), 1, mats["foliage_a"], smooth=False)
            mb.add_box_bounds(cx - 1.9, cx + 1.9, y0 - 1.60, y0 - 0.85, cz + 3.36, cz + 3.42, mats["lamp_glow"], 1.0)
            _add_south_glass_door(mb, cx, y0, cz + 0.26, door_w=4.2, door_h=3.0, mats=mats, add_header_light=False)
        else:
            # Private recessed student balconies (cream walls, sliding glass balcony door, dark-metal railing!)
            bal_y0 = y0 - 1.08
            for i in range(bays):
                b0 = bx_start + i * bay_w
                b1 = b0 + bay_w
                xc = 0.5 * (b0 + b1)
                # Pale-cream inner balcony back panel so bays pop brightly like real dormitory facade
                mb.add_box_bounds(b0 + 0.22, b1 - 0.22, y0 - 0.06, y0 + 0.02, zf + 0.14, zf + fh - 0.16, mats["stone_warm"], 3.0)
                # Dark-aluminum sliding balcony glass door (matches uploaded_media_1_1797735972996.jpg!)
                dw_h = min(1.22, bay_w * 0.30)
                # Bright reflective blue glass pane proudly visible inside 4-sided dark aluminum frame!
                mb.add_box_bounds(xc - dw_h, xc + dw_h, y0 - 0.145, y0 - 0.05, zf + 0.18, zf + 2.46, mats["glass_blue"], 2.0)
                # Slim 4-sided outer frame jambs, header, central mullion & upper transom
                mb.add_box_bounds(xc - dw_h - 0.08, xc - dw_h, y0 - 0.175, y0 - 0.04, zf + 0.16, zf + 2.54, mats["metal_dark"], 1.5)
                mb.add_box_bounds(xc + dw_h, xc + dw_h + 0.08, y0 - 0.175, y0 - 0.04, zf + 0.16, zf + 2.54, mats["metal_dark"], 1.5)
                mb.add_box_bounds(xc - dw_h - 0.08, xc + dw_h + 0.08, y0 - 0.175, y0 - 0.04, zf + 2.46, zf + 2.54, mats["metal_dark"], 1.5)
                mb.add_box_bounds(xc - 0.035, xc + 0.035, y0 - 0.175, y0 - 0.04, zf + 0.18, zf + 2.46, mats["metal_dark"], 1.0)
                mb.add_box_bounds(xc - dw_h, xc + dw_h, y0 - 0.175, y0 - 0.04, zf + 1.96, zf + 2.04, mats["metal_dark"], 1.0)
                # Subtle royal-blue dorm curtain glimpsed inside balcony door edge (cleanly visible!)
                if (i * 3 + f) % 2 == 0:
                    mb.add_box_bounds(xc - dw_h + 0.06, xc - dw_h + 0.42, y0 - 0.155, y0 - 0.145, zf + 0.22, zf + 1.96, mats["int_curtain_navy"], 1.0)
                # Cantilevered balcony deck slab + bright stone soffit
                mb.add_box_bounds(b0 + 0.10, b1 - 0.10, bal_y0, y0, zf - 0.12, zf + 0.14, trim_mat, 3.0)
                # Open vertical-picket dark-metal balcony guardrail (matching dorm balcony photo!)
                mb.add_box_bounds(b0 + 0.18, b1 - 0.18, bal_y0 + 0.03, bal_y0 + 0.10, zf + 1.06, zf + 1.13, mats["metal_dark"], 1.5)
                mb.add_box_bounds(b0 + 0.18, b1 - 0.18, bal_y0 + 0.04, bal_y0 + 0.09, zf + 0.16, zf + 0.22, mats["metal_dark"], 1.2)
                for kp in range(7):
                    xp_b = b0 + 0.36 + kp * ((bay_w - 0.72) / 6.0)
                    mb.add_box_bounds(xp_b - 0.02, xp_b + 0.02, bal_y0 + 0.05, bal_y0 + 0.08, zf + 0.22, zf + 1.06, mats["metal_dark"], 1.0)
                # Compact white AC outdoor unit tucked neatly on alternating balcony corners + slim clothes drying bar
                if (i + f) % 2 == 1:
                    mb.add_box((b1 - 0.56, y0 - 0.42, zf + 0.48), (0.58, 0.34, 0.52), mats["metal_white"], 1.2)
                    mb.add_box((b1 - 0.56, y0 - 0.60, zf + 0.48), (0.34, 0.04, 0.34), mats["metal_dark"], 1.0)
                else:
                    mb.add_box_bounds(b0 + 0.42, b1 - 0.42, bal_y0 + 0.42, bal_y0 + 0.47, zf + 2.48, zf + 2.53, mats["metal_white"], 1.2)

        # North facade: rhythmic paired dormitory casement windows + sills + AC boxes
        for i in range(bays):
            xc = bx_start + (i + 0.5) * bay_w
            _add_recessed_window_y(mb, xc, y1, zf + 1.02, min(2.35, bay_w * 0.52), 1.65, +1, mats)
            if f >= 1 and (i + f) % 3 == 0:
                mb.add_box((xc + 1.45, y1 + 0.24, zf + 0.90), (0.72, 0.36, 0.54), mats["metal_white"], 1.2)
                mb.add_box((xc + 1.45, y1 + 0.43, zf + 0.90), (0.40, 0.04, 0.36), mats["metal_dark"], 1.0)

    # Full-height red-brick room divider fins & vertical rainwater drainpipes (built once outside floor loop!)
    bal_y0 = y0 - 1.08
    for i in range(bays + 1):
        xp = bx_start + i * bay_w
        mb.add_box_bounds(xp - 0.22, xp + 0.22, bal_y0 - 0.06, y0, cz + fh + 0.14, cz + total_h, wall_mat, 2.2)
        if i % 3 == 0:
            mb.add_cylinder((xp + 0.28, bal_y0 + 0.22, cz + fh + (total_h - fh) * 0.5), 0.05, 0.05, total_h - fh, 6, mats["metal_dark"], tile_size=2.0)

    # Clean West & East gable ends: glazed vertical stair strips starting STRICTLY above 1F stone belt (z=3.79..20.92)
    z_st0 = cz + fh + 0.24   # strictly above 1F stone waist band (cz+fh+0.14 = 3.69)
    z_st1 = cz + total_h - 0.38
    for (xw_s, yc_s, side_s) in ((x0, cy + 2.1, -1), (x1, cy + 2.2, +1)):
        def _band(d0: float, d1: float, ya: float, yb: float, za: float, zb: float, mat_s, tile: float = 1.8, rot_x: float = 0.0) -> None:
            xa, xb = min(xw_s + side_s * d0, xw_s + side_s * d1), max(xw_s + side_s * d0, xw_s + side_s * d1)
            if abs(rot_x) < 1e-4:
                mb.add_box_bounds(xa, xb, ya, yb, za, zb, mat_s, tile)
            else:
                mb.add_box((0.5 * (xa + xb), 0.5 * (ya + yb), 0.5 * (za + zb)), (xb - xa, yb - ya, zb - za), mat_s, tile, rot_x=rot_x)

        # Raised 0.08 m shallow pale-stone outer frame collar enclosing the glazed stair strip
        _band(0.0, 0.08, yc_s - 1.30, yc_s - 1.18, z_st0, z_st1, mats["stone_light"], 2.0)
        _band(0.0, 0.08, yc_s + 1.18, yc_s + 1.30, z_st0, z_st1, mats["stone_light"], 2.0)
        _band(0.0, 0.10, yc_s - 1.34, yc_s + 1.34, z_st0 - 0.09, z_st0, mats["stone_light"], 2.0)
        _band(0.0, 0.10, yc_s - 1.34, yc_s + 1.34, z_st1, z_st1 + 0.12, mats["stone_light"], 2.0)

        # Recessed warm-white stair shaft backing (glows softly at dusk via mat_stair_shaft_wall!)
        _band(0.005, 0.022, yc_s - 1.18, yc_s + 1.18, z_st0, z_st1, mats["stair_shaft_wall"], 3.0)

        # Diagonal dark-concrete stair flight silhouettes + half-landing bars + warm ceiling LED strips behind glass
        for f in range(1, floors):
            zf = cz + f * fh
            z_hl = zf + 0.5 * fh
            if z_hl < z_st1 - 0.25:
                # Half-landing horizontal slab silhouette + warm glowing soffit strip
                _band(0.024, 0.072, yc_s - 1.14, yc_s + 1.14, z_hl - 0.09, z_hl + 0.06, mats["concrete_dark"], 1.5)
                _band(0.024, 0.056, yc_s - 0.72, yc_s + 0.72, z_hl - 0.17, z_hl - 0.095, mats["stair_ceiling_glow"], 1.0)
            # Lower & upper diagonal stair stringers rising across each story
            if zf >= z_st0 - 0.05 and z_hl <= z_st1:
                mb.add_box(
                    (xw_s + side_s * 0.044, yc_s, 0.5 * (zf + z_hl)),
                    (0.036, 2.65, 0.22), mats["concrete_dark"], 1.5, rot_x=0.66,
                )
            if z_hl >= z_st0 and zf + fh <= z_st1 + 0.12:
                mb.add_box(
                    (xw_s + side_s * 0.044, yc_s, 0.5 * (z_hl + zf + fh)),
                    (0.036, 2.65, 0.22), mats["concrete_dark"], 1.5, rot_x=-0.66,
                )

        # Dark-aluminum outer mullions, center vertical bar & floor/half-landing transoms
        _band(0.076, 0.122, yc_s - 1.18, yc_s - 1.12, z_st0, z_st1, mats["metal_dark"], 1.5)
        _band(0.076, 0.122, yc_s + 1.12, yc_s + 1.18, z_st0, z_st1, mats["metal_dark"], 1.5)
        _band(0.076, 0.118, yc_s - 0.025, yc_s + 0.025, z_st0, z_st1, mats["metal_dark"], 1.5)
        for f in range(1, floors):
            for z_bar, bh_b in ((cz + f * fh, 0.055), (cz + f * fh + 0.5 * fh, 0.030)):
                if z_st0 + 0.12 < z_bar < z_st1 - 0.12:
                    _band(0.076, 0.122, yc_s - 1.18, yc_s + 1.18, z_bar - bh_b, z_bar + bh_b, mats["metal_dark"], 1.5)

        # Semi-transparent architectural glass sheet (glass_rail) revealing flights & warm glow behind!
        _band(0.078, 0.092, yc_s - 1.12, yc_s + 1.12, z_st0, z_st1, mats["glass_rail"], 2.0)

    for f in range(floors):
        zf = cz + f * fh
        _add_recessed_window_x(mb, x1, cy - 2.2, zf + 1.05, 2.1, 1.9, +1, mats)
    # Recessed West ground-floor side entrance (students approaching from north promenade & back gate!)
    _add_west_entrance_lobby(mb, x0, cy - 2.0, cz, door_w=3.2, door_h=2.95, mats=mats)

    # Dormitory rooftop: crisp light-stone trimmed parapet + stepped central stair penthouse + solar water-heater rows!
    pw = 0.48
    zr = cz + total_h
    mb.add_box_bounds(x0, x1, y0, y0 + pw, zr, zr + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x0, x1, y1 - pw, y1, zr, zr + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x0, x0 + pw, y0 + pw, y1 - pw, zr, zr + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x1 - pw, x1, y0 + pw, y1 - pw, zr, zr + parapet_h, wall_mat, 2.2)
    mb.add_box_bounds(x0 - 0.10, x1 + 0.10, y0 - 0.10, y0 + pw + 0.10, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 - 0.10, x1 + 0.10, y1 - pw - 0.10, y1 + 0.10, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 - 0.10, x0 + pw + 0.10, y0, y1, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x1 - pw - 0.10, x1 + 0.10, y0, y1, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 + pw, x1 - pw, y0 + pw, y1 - pw, zr - 0.18, zr + 0.05, mats["roof_slab"], 8.0)

    # Central elevated elevator/stair core penthouse (with south maintenance door + clerestory window!) + solar arrays
    mb.add_box_bounds(cx - 5.2, cx + 5.2, cy - 3.6, cy + 3.6, zr, zr + 3.1, wall_mat, 2.2)
    mb.add_box_bounds(cx - 5.45, cx + 5.45, cy - 3.85, cy + 3.85, zr + 3.1, zr + 3.4, trim_mat, 3.0)
    mb.add_box_bounds(cx - 2.35, cx - 1.15, cy - 3.74, cy - 3.58, zr + 0.05, zr + 0.16, mats["concrete_dark"], 1.5)
    mb.add_box_bounds(cx - 2.25, cx - 1.25, cy - 3.67, cy - 3.59, zr + 0.16, zr + 2.26, mats["metal_dark"], 1.5)
    mb.add_box_bounds(cx - 1.92, cx - 1.58, cy - 3.70, cy - 3.66, zr + 1.42, zr + 1.92, mats["glass_blue"], 1.0)
    mb.add_box_bounds(cx - 1.46, cx - 1.34, cy - 3.74, cy - 3.66, zr + 1.08, zr + 1.13, mats["int_steel"], 1.0)
    _add_recessed_window_y(mb, cx + 1.2, cy - 3.6, zr + 1.62, 3.4, 0.85, -1, mats)
    for wing_x in range(int(x0 + 6.0), int(x1 - 5.0), 5):
        if abs(wing_x - cx) < 6.8:
            continue
        for ry in (cy - 2.6, cy + 2.4):
            mb.add_box((wing_x, ry, zr + 0.85), (3.8, 1.9, 0.10), mats["solar_panel"], 2.0, rot_x=0.38)
            mb.add_box((wing_x, ry + 0.68, zr + 1.32), (2.7, 0.44, 0.44), mats["metal_white"], 1.5)
            mb.add_box((wing_x, ry + 0.32, zr + 0.42), (3.1, 0.12, 0.78), mats["metal_dark"], 1.5)

    # 6# 麓知楼 — borderless 3D cobalt characters on the solid west end of the
    # south facade (clear of the recessed private balcony bays).
    sign_text = VERTICAL_SIGN_TEXT.get(cfg.get("verticalSign") or "")
    if sign_text:
        _make_vertical_sign_object(
            col, f"DECOR_{bid}_SIGN", sign_text, "-Y",
            x0 + 1.45, y0, cz + total_h - 1.4, 0.95, 1.10, mats,
        )

    return [mb.build()]


def _mb_prism_x(
    mb: MeshBuilder,
    yz_poly: list[tuple[float, float]],
    x0: float,
    x1: float,
    mat,
    tile_size: float = 4.0,
):
    """Extrude a closed (y, z) polygon along X between x0 and x1 inside a MeshBuilder."""
    from .common import _box_uv_faces

    xa, xb = sorted((float(x0), float(x1)))
    front = [mb.bm.verts.new((xa, y, z)) for (y, z) in yz_poly]
    back = [mb.bm.verts.new((xb, y, z)) for (y, z) in yz_poly]
    faces = []
    idx = mb._mat_idx(mat)
    f_front = mb.bm.faces.new(front)
    f_back = mb.bm.faces.new(list(reversed(back)))
    for f in (f_front, f_back):
        f.material_index = idx
        faces.append(f)
    n = len(yz_poly)
    for i in range(n):
        j = (i + 1) % n
        f = mb.bm.faces.new((front[i], back[i], back[j], front[j]))
        f.material_index = idx
        faces.append(f)
    mb.bm.normal_update()
    _box_uv_faces(mb.bm, faces, mb.uv_layer, tile_size=tile_size)
    return faces


def build_folded_roof_hall(
    cfg: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build NW_COMPLEX (麓行楼 · 1F 食堂 / 2F 体育馆).

    V3 Round 2 W1-B §1.2 (docs/V3_ROUND2_PRECISION_PLAN.md):
    * terrace centre.z = terraceHeight = 2.725 (+1.625 m over the old 1.10 level);
      the 68 x 20.5 m building rises with cz so relative ridge heights are kept:
      absolute ridges 18.125 / 12.325 / 15.325 / 11.325 / 11.925.
    * 12-step wide stone grand stairs (P008049) X -75..-65, Y 59.330..63.050,
      tread 0.310, tops 0.925 + 0.150 k (sports blue face .925 -> terrace 2.725),
      white sloped cheek walls 0.18 m outward (east cheek starts Y=59.40 to clear
      the track blue arc max Y 59.279).
    * alternate 1:12 east ramp X -62..-40.10, Y 60.25..62.85, 0.900 -> 2.725,
      lower landing X -64..-62, upper landing X -40.10..-38.10 to Y 63.05.
    * east-edge return stair down to ground 0: X -17..-13.50, Y 71..78:
      south top/bottom landings 1.25 m, north half landing 1.25 m, mid run 4.50 m,
      west run descends north + east run descends south, 9 treads each (0.50,
      riser 2.725/18), bottom landing opens east to ground 0 at X=-13.50.
    * red-brick values frame behind the grand stairs X -78..-62, Y 67.05..67.25,
      Z 7.40..11.70.
    * gym inclined stair preserved & raised on cz=2.725: X -69.50..-53.50,
      Y 64.80..67.13, lower pad 2.865, 20 treads 0.800 wide (rise 4.310/20),
      top landing 7.175 to X=-47.80.
    * visual base in DECOR_NW_TERRACE_BASE (+ DECOR_NW_STEPS / _RAMP / _STAIR_E /
      _STAIR_GYM / _VALUES_FRAME); blockers (building walls, side walls, cheek
      walls, railings) strictly in COLLIDE_NW_COMPLEX; walkable tops only in
      upward GROUND_NW_{TERRACE,STEPS,STAIR_E,STAIR_GYM} probes, plus the
      auxiliary GROUND_NW_RAMP (ramp + upper/lower landings) and
      GROUND_NW_GYM_LANDING (gym stair foot pad) probes so each required
      GROUND_NW_* node keeps its exact verifier world bounds.
    """
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    cz = float(cz)
    x0, x1 = cx - w * 0.5, cx + w * 0.5      # -86 .. -18
    y0, y1 = cy - d * 0.5, cy + d * 0.5      # 67.25 .. 87.75
    heights = cfg.get("ridgeHeights", [15.4, 9.6, 12.6, 8.6, 9.2])
    terrace_h = float(cfg.get("terraceHeight", cz))   # 2.725
    if terrace_h > 0.01 and abs(terrace_h - cz) > 1e-6:
        cz = terrace_h
    # Terrace footprint: X -90.50..-13.50, Y 63.05..90.75
    tx0, tx1 = x0 - 4.5, x1 + 4.5
    ty0, ty1 = y0 - 4.2, y1 + 3.0

    # ---- key layout constants shared by meshes and probes ----
    # East-edge return stair slot (cut out of the terrace base)
    sx0, sx1 = -17.00, -13.50
    sy0, sy1 = 71.00, 78.00
    s_rail_x0, s_rail_x1 = -15.30, -15.20
    stair_rise = terrace_h / 18.0             # 2.725 / 18 = 0.15139
    stair_tread = 0.50
    stair_half_z = terrace_h * 0.5            # 1.3625
    s_top_y1 = sy0 + 1.25                     # 72.25 (south landings depth)
    s_mid_y0 = sy1 - 1.25                     # 76.75 (north half landing start)
    # Grand stairs (sports blue face Z=0.925)
    gs_x0, gs_x1 = -75.00, -65.00
    gs_y0 = 59.330
    gs_tread = 0.310
    gs_n = 12
    gs_y1 = gs_y0 + gs_n * gs_tread           # 63.050
    gs_z_base = 0.925
    gs_rise = 0.150
    gs_cheek = 0.18
    # Alternate east ramp
    rp_x0, rp_x1 = -62.00, -40.10
    rp_y0, rp_y1 = 60.25, 62.85
    rp_z0, rp_z1 = 0.900, terrace_h           # 0.900 -> 2.725 (1:12)
    rp_ll_x0 = -64.00
    rp_ul_x1 = -38.10
    rp_ul_y1 = 63.05
    # Gym inclined stair
    st_x0 = x0 + 16.5                         # -69.50
    st_x1 = x0 + 32.5                         # -53.50
    ld_x1 = x0 + 38.2                         # -47.80
    st_y_out = y0 - 2.45                      # 64.80
    st_y_in = y0 - 0.12                       # 67.13
    ld_z = cz + 4.45                          # 7.175
    st_pad_x0 = st_x0 - 1.8                   # -71.30
    st_pad_z = cz + 0.14                      # 2.865
    n_treads = 20
    st_tread_w = (st_x1 - st_x0) / n_treads   # 0.800
    st_tread_h = (ld_z - st_pad_z) / n_treads # 0.2155
    st_tread_y0 = st_y_out + 0.16             # 64.96
    # Red-brick values frame behind grand stairs
    vf_x0, vf_x1 = -78.00, -62.00
    vf_y0, vf_y1 = 67.05, 67.25
    vf_z0, vf_z1 = 7.40, 11.70
    # Door x positions (rise with cz)
    door_2f_x = x0 + 26.0 + (2 + 0.5) * (22.0 / 6.0)   # -50.833
    door_1f_main_x = x0 + 42.0                          # -44.0

    up_eps = 0.003   # visual walkable faces sit 3 mm below GROUND probes (no z-fighting)
    rim_top = terrace_h - 0.012

    def _cheek_top(y: float) -> float:
        z_b = gs_z_base + 0.95
        z_t = terrace_h + 0.95
        return z_b + (y - gs_y0) * (z_t - z_b) / (gs_y1 - gs_y0)

    def _rim_guard(mb_: MeshBuilder, xa: float, xb: float, ya: float, yb: float, z_top: float) -> None:
        """Solid 0.42 m low wall + 1.10 m dark-metal handrail on an axis-aligned rim strip."""
        mb_.add_box_bounds(xa, xb, ya, yb, z_top - 0.03, z_top + 0.42, mats["stone_light"], 2.4)
        along_x = (xb - xa) >= (yb - ya)
        xc, yc = 0.5 * (xa + xb), 0.5 * (ya + yb)
        if along_x:
            mb_.add_box_bounds(xa, xb, yc - 0.025, yc + 0.025, z_top + 1.03, z_top + 1.09, mats["metal_dark"], 1.5)
            mb_.add_box_bounds(xa, xb, yc - 0.02, yc + 0.02, z_top + 0.58, z_top + 0.63, mats["metal_dark"], 1.5)
            n = max(2, int(round((xb - xa) / 2.2)) + 1)
            for k in range(n):
                px = xa + (xb - xa) * (k / (n - 1))
                px = min(max(px, xa + 0.03), xb - 0.03)
                mb_.add_box_bounds(px - 0.025, px + 0.025, yc - 0.025, yc + 0.025, z_top + 0.42, z_top + 1.06, mats["metal_dark"], 1.5)
        else:
            mb_.add_box_bounds(xc - 0.025, xc + 0.025, ya, yb, z_top + 1.03, z_top + 1.09, mats["metal_dark"], 1.5)
            mb_.add_box_bounds(xc - 0.02, xc + 0.02, ya, yb, z_top + 0.58, z_top + 0.63, mats["metal_dark"], 1.5)
            n = max(2, int(round((yb - ya) / 2.2)) + 1)
            for k in range(n):
                py = ya + (yb - ya) * (k / (n - 1))
                py = min(max(py, ya + 0.03), yb - 0.03)
                mb_.add_box_bounds(xc - 0.025, xc + 0.025, py - 0.025, py + 0.025, z_top + 0.42, z_top + 1.06, mats["metal_dark"], 1.5)

    # =====================================================================
    # COLLIDE_NW_COMPLEX — building masonry, roof, doors/windows, side walls,
    # cheek walls, railings and every static blocker (no tread/landing solids).
    # =====================================================================
    mb = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))
    stone_l, conc, brick = mats["stone_light"], mats["concrete_dark"], mats["brick_warm"]

    # ---- Building plinth (flush with wall faces, never protrudes over south doors) ----
    mb.add_box_bounds(x0, x1, y0, y1, cz - 0.35, cz + 0.4, conc, 4.0)

    # ---- Folded roofline red-brick profile extruded along Y (ridges on cz) ----
    n_pts = len(heights)
    profile = [(x0, cz + 0.4)]
    for i, h in enumerate(heights):
        px = x0 + (x1 - x0) * (i / (n_pts - 1))
        profile.append((px, cz + h))
    profile.append((x1, cz + 0.4))
    mb.add_prism_y(profile, y0, y1, brick, tile_size=2.2)

    # ---- Folded dark-grey overhanging metallic roof slabs ----
    over = 0.65
    thick = 0.55
    for i in range(n_pts - 1):
        px0 = x0 + (x1 - x0) * (i / (n_pts - 1)) - (over if i == 0 else 0.0)
        px1 = x0 + (x1 - x0) * ((i + 1) / (n_pts - 1)) + (over if i == n_pts - 2 else 0.0)
        z0 = cz + heights[i]
        z1 = cz + heights[i + 1]
        slab_prof = [(px0, z0 - 0.1), (px1, z1 - 0.1), (px1, z1 + thick), (px0, z0 + thick)]
        mb.add_prism_y(slab_prof, y0 - over, y1 + over, mats["roof_dark"], tile_size=6.0)

    # ---- Recessed cream/warm-beige upper colonnade window bands ----
    for (bnd_x0, bnd_x1, bnd_z0, bnd_z1) in [
        (x0 + 4.0, x0 + 18.0, cz + 5.0, cz + 8.3),
        (x0 + 26.0, x0 + 48.0, cz + 4.8, cz + 7.9),
        (x0 + 53.0, x1 - 4.0, cz + 4.4, cz + 7.2),
    ]:
        mb.add_box_bounds(bnd_x0, bnd_x1, y0 - 0.18, y0 + 0.12, bnd_z0, bnd_z1, mats["stone_warm"], 3.5)
        span = bnd_x1 - bnd_x0
        cols = max(2, int(span / 3.4))
        for k in range(cols):
            xc = bnd_x0 + (k + 0.5) * (span / cols)
            if abs(xc - door_2f_x) < 1.2:
                continue  # bay kept open for the 2F gym double-leaf entrance door
            # Bays inside the values frame footprint would poke through its front face.
            if (xc + 1.1 > vf_x0) and (xc - 1.1 < vf_x1) and (bnd_z0 < vf_z1) and (bnd_z1 > vf_z0):
                continue
            _add_recessed_window_y(mb, xc, y0 - 0.18, bnd_z0 + 0.55, 2.2, min(1.9, bnd_z1 - bnd_z0 - 0.9), -1, mats)

    # ---- Ground-floor glazed entrance arcade along South face ----
    for i in range(12):
        xc = x0 + 4.5 + i * ((w - 9.0) / 11.0)
        if x0 + 19.0 <= xc <= x0 + 31.8:
            continue
        if abs(xc - door_2f_x) < 2.2 or abs(xc - door_1f_main_x) < 2.2:
            continue
        _add_recessed_window_y(mb, xc, y0, cz + 0.8, 3.0, 2.8, -1, mats)

    # ---- Real 1F double-leaf glass doors (rise with cz=2.725; clear headroom under gym landing) ----
    _add_south_glass_door(mb, door_2f_x, y0, cz, door_w=2.8, door_h=3.15, mats=mats, add_header_light=True)
    _add_south_glass_door(mb, door_1f_main_x, y0, cz, door_w=3.5, door_h=3.25, mats=mats, add_header_light=True)

    # ---- East gable glass door (X=-18, Y=69.65, bottom 2.725, clear 2.80 x 3.15, facing +X) ----
    east_door_y = 69.65
    _add_east_glass_door(mb, x1, east_door_y, cz, door_w=2.80, door_h=3.15, mats=mats, add_header_light=True)

    # ---- Gym inclined stair rails / columns / landing rails (walkable visuals in DECOR) ----
    rail_len = math.hypot(st_x1 - st_x0, ld_z - (cz + 0.30))
    rail_ang = -math.atan2(ld_z - (cz + 0.30), st_x1 - st_x0)
    rail_cx = (st_x0 + st_x1) * 0.5
    rail_cz_base = ((cz + 0.30) + ld_z) * 0.5
    rail_y = st_y_out + 0.10
    mb.add_box((rail_cx, rail_y, rail_cz_base + 1.00), (rail_len, 0.06, 0.055), mats["metal_dark"], 1.5, rot_y=rail_ang)
    mb.add_box((rail_cx, rail_y, rail_cz_base + 0.54), (rail_len, 0.04, 0.035), mats["metal_dark"], 1.5, rot_y=rail_ang)
    for t in range(0, n_treads + 1, 2):
        frac = t / n_treads
        px = st_x0 + frac * (st_x1 - st_x0)
        pz_base = (cz + 0.30) + frac * (ld_z - (cz + 0.30))
        mb.add_box_bounds(px - 0.03, px + 0.03, rail_y - 0.03, rail_y + 0.03, pz_base - 0.06, pz_base + 1.00, mats["metal_dark"], 1.5)

    for col_x in (st_x1 + 0.28, ld_x1 - 0.32):
        mb.add_box_bounds(col_x - 0.24, col_x + 0.24, st_y_out - 0.06, st_y_out + 0.42, cz - 0.04, ld_z - 0.42, brick, 2.2)
        mb.add_box_bounds(col_x - 0.28, col_x + 0.28, st_y_out - 0.10, st_y_out + 0.46, cz - 0.04, cz + 0.36, conc, 2.0)

    ld_y_rail = st_y_out - 0.08
    mb.add_box_bounds(st_x1, ld_x1 + 0.02, ld_y_rail - 0.03, ld_y_rail + 0.03, ld_z + 0.98, ld_z + 1.04, mats["metal_dark"], 1.5)
    mb.add_box_bounds(st_x1, ld_x1 + 0.02, ld_y_rail - 0.02, ld_y_rail + 0.02, ld_z + 0.52, ld_z + 0.56, mats["metal_dark"], 1.5)
    for px in (st_x1 + 0.08, st_x1 + 1.45, st_x1 + 2.85, st_x1 + 4.25, ld_x1 - 0.04):
        mb.add_box_bounds(px - 0.03, px + 0.03, ld_y_rail - 0.03, ld_y_rail + 0.03, ld_z, ld_z + 1.02, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ld_x1 - 0.04, ld_x1 + 0.02, ld_y_rail, y0 - 0.16, ld_z + 0.98, ld_z + 1.04, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ld_x1 - 0.03, ld_x1 + 0.01, ld_y_rail, y0 - 0.16, ld_z + 0.52, ld_z + 0.56, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ld_x1 - 0.04, ld_x1 + 0.02, (ld_y_rail + y0) * 0.5 - 0.03, (ld_y_rail + y0) * 0.5 + 0.03, ld_z, ld_z + 1.02, mats["metal_dark"], 1.5)

    # ---- 2F Gym double-leaf glass entrance door centred on the upper landing ----
    dw_h = 1.60
    dz_top = ld_z + 2.95
    y_door_face = y0 - 0.18
    mb.add_box_bounds(door_2f_x - dw_h - 0.18, door_2f_x + dw_h + 0.18, y_door_face - 0.24, y_door_face + 0.04, ld_z, ld_z + 0.08, stone_l, 2.0)
    mb.add_box_bounds(door_2f_x - dw_h - 0.14, door_2f_x - dw_h, y_door_face - 0.22, y_door_face + 0.04, ld_z + 0.06, dz_top + 0.10, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x + dw_h, door_2f_x + dw_h + 0.14, y_door_face - 0.22, y_door_face + 0.04, ld_z + 0.06, dz_top + 0.10, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x - dw_h - 0.14, door_2f_x + dw_h + 0.14, y_door_face - 0.22, y_door_face + 0.04, dz_top - 0.12, dz_top + 0.10, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x - dw_h, door_2f_x + dw_h, y_door_face - 0.11, y_door_face - 0.03, ld_z + 0.08, dz_top - 0.12, mats["glass_blue"], 2.0)
    mb.add_box_bounds(door_2f_x - 0.04, door_2f_x + 0.04, y_door_face - 0.16, y_door_face - 0.02, ld_z + 0.08, dz_top - 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x - dw_h, door_2f_x + dw_h, y_door_face - 0.16, y_door_face - 0.02, ld_z + 2.28, ld_z + 2.38, mats["metal_dark"], 1.5)
    for hx in (door_2f_x - 0.20, door_2f_x + 0.20):
        mb.add_box_bounds(hx - 0.03, hx + 0.03, y_door_face - 0.24, y_door_face - 0.18, ld_z + 0.92, ld_z + 1.52, stone_l, 1.0)
    mb.add_box_bounds(door_2f_x - dw_h - 0.65, door_2f_x + dw_h + 0.65, y_door_face - 1.95, y_door_face + 0.06, dz_top + 0.28, dz_top + 0.46, mats["metal_dark"], 2.5)
    mb.add_box_bounds(door_2f_x - dw_h + 0.2, door_2f_x + dw_h - 0.2, y_door_face - 1.25, y_door_face - 0.55, dz_top + 0.21, dz_top + 0.28, mats["lamp_glow"], 1.0)
    for rx_t in (door_2f_x - dw_h - 0.42, door_2f_x + dw_h + 0.42):
        mb.add_cylinder((rx_t, y_door_face - 0.85, dz_top + 0.78), 0.025, 0.025, 1.85, 6, mats["metal_dark"], rot_x=1.22, tile_size=1.0)
    mb.add_box_bounds(door_2f_x - 1.54, door_2f_x + 1.54, y_door_face - 1.96, y_door_face - 1.84, dz_top + 0.44, dz_top + 1.22, mats["metal_dark"], 1.5)
    mb.add_textured_panel_y(door_2f_x - 1.50, door_2f_x + 1.50, y_door_face - 1.97, dz_top + 0.46, dz_top + 1.20, mats["sign_gym_ext"], facing="-Y")

    # ---- Ground-floor canteen entrance awning east of the upper stair landing ----
    mb.add_box_bounds(ld_x1 + 0.4, x0 + 55.0, y0 - 1.9, y0, cz + 3.85, cz + 4.2, mats["metal_dark"], 3.0)
    mb.add_box_bounds(door_1f_main_x - 1.64, door_1f_main_x + 1.64, y0 - 1.91, y0 - 1.79, cz + 3.48, cz + 4.30, mats["metal_dark"], 1.5)
    mb.add_textured_panel_y(door_1f_main_x - 1.60, door_1f_main_x + 1.60, y0 - 1.92, cz + 3.50, cz + 4.28, mats["sign_canteen_ext"], facing="-Y")
    for fx_l in (x0 + 20.5, x0 + 22.0, x0 + 23.5, x0 + 50.0, x0 + 51.4):
        mb.add_box_bounds(fx_l - 0.09, fx_l + 0.09, y0 - 0.45, y0, cz + 4.3, cz + 8.3, mats["wood_trim"], 2.0)

    # ---- Shrunk SW raised concrete pad (east boundary X=-75.50, clear of the grand stairs) ----
    mb.add_box_bounds(x0 + 2.0, -75.50, y0 - 2.6, y0, cz, cz + 0.45, stone_l, 3.0)
    mb.add_box_bounds(x0 + 2.0, -75.50, y0 - 2.6, y0 - 2.48, cz + 0.45, cz + 1.40, mats["metal_dark"], 2.0)

    # ---- Rooftop ventilation skylights seated on the asymmetric roofline heights ----
    for (kx, kz) in [(x0 + 16.0, 10.6), (x0 + 34.0, 12.1), (x0 + 54.0, 8.85)]:
        mb.add_box((kx, cy, cz + kz), (5.6, 4.0, 1.1), mats["glass_blue"], 3.0)
        mb.add_box((kx, cy, cz + kz + 0.60), (6.0, 4.4, 0.20), mats["metal_dark"], 2.0)

    # ---- North flank windows ----
    for i in range(10):
        xc = x0 + 6.0 + i * ((w - 12.0) / 9.0)
        _add_recessed_window_y(mb, xc, y1, cz + 5.4, 2.6, 2.0, +1, mats)
        _add_recessed_window_y(mb, xc, y1, cz + 1.0, 2.6, 2.2, +1, mats)

    # ---- East gable wall: stone belt, ochre U-portal frame, high windows (drop Y=71.5 lower window) ----
    mb.add_box_bounds(x1 - 0.05, x1 + 0.14, y0 - 0.05, y1 + 0.05, cz + 4.15, cz + 4.42, stone_l, 3.0)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 8.2, y1 - 7.3, cz + 0.35, cz + 8.6, brick, 2.2)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 0.9, y1 + 0.0, cz + 0.35, cz + 8.6, brick, 2.2)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 8.2, y1, cz + 7.9, cz + 8.6, brick, 2.2)
    mb.add_box_bounds(x1 - 0.01, x1 + 0.08, y1 - 7.3, y1 - 0.9, cz + 4.4, cz + 7.9, mats["portal_ochre"], 3.0)
    mb.add_box_bounds(x1 + 0.35, x1 + 0.42, y1 - 7.2, y1 - 1.0, cz + 4.4, cz + 5.3, mats["glass_rail"], 2.0)
    mb.add_cylinder((x1 + 0.14, y1 - 1.2, cz + 4.5), 0.06, 0.06, 8.6, 6, mats["metal_dark"], tile_size=2.0)
    for wy_e in (cy - 6.0, cy, cy + 6.0):
        # The lower window at Y=71.5 (spans 70.3..72.7) conflicts with the new east gable
        # door (Y 68.25..71.05); drop only that lower window and keep its upper window.
        if abs(wy_e - east_door_y) > 2.8:
            _add_recessed_window_x(mb, x1, wy_e, cz + 1.0, 2.4, 2.1, +1, mats)
        _add_recessed_window_x(mb, x1, wy_e, cz + 5.1, 2.4, 1.9, +1, mats)

    # ---- Terrace perimeter retaining walls + segmented rim guards (§1.2) ----
    # Outer wall faces sit 6 mm proud of the DECOR base (never coplanar) and stop 12 mm
    # below the GROUND_NW_TERRACE probe plane; copings close the top band.
    rim_t = 0.25
    cop0, cop1 = rim_top, terrace_h + 0.10
    # South rim Y 63.05..63.30, open at grand stairs X -75.18..-64.82 and ramp landing X -40.10..-38.10
    for (sa, sb) in ((tx0, gs_x0 - gs_cheek), (gs_x1 + gs_cheek, rp_x1), (rp_ul_x1, tx1)):
        mb.add_box_bounds(sa, sb, ty0 - 0.006, ty0 + rim_t, 0.0, rim_top, conc, 3.5)
        mb.add_box_bounds(sa, sb, ty0 - 0.08, ty0 + 0.30, cop0, cop1, stone_l, 3.0)
        _rim_guard(mb, sa, sb, ty0 + 0.02, ty0 + 0.17, terrace_h)
    # West rim
    mb.add_box_bounds(tx0 - 0.006, tx0 + rim_t, ty0 + rim_t, ty1 - rim_t, 0.0, rim_top, conc, 3.5)
    mb.add_box_bounds(tx0 - 0.06, tx0 + 0.30, ty0, ty1, cop0, cop1, stone_l, 3.0)
    _rim_guard(mb, tx0 + 0.02, tx0 + 0.16, ty0 + 0.17, ty1 - 0.17, terrace_h)
    # North rim
    mb.add_box_bounds(tx0, tx1, ty1 - rim_t, ty1 + 0.006, 0.0, rim_top, conc, 3.5)
    mb.add_box_bounds(tx0 - 0.06, tx1 + 0.06, ty1 - 0.30, ty1 + 0.06, cop0, cop1, stone_l, 3.0)
    _rim_guard(mb, tx0 + 0.16, tx1 - 0.16, ty1 - 0.16, ty1, terrace_h)
    # East rim (south and north of the stair slot)
    for (ya_e, yb_e) in ((ty0 + rim_t, sy0), (sy1, ty1 - rim_t)):
        mb.add_box_bounds(tx1 - rim_t, tx1 + 0.006, ya_e, yb_e, 0.0, rim_top, conc, 3.5)
        mb.add_box_bounds(tx1 - 0.30, tx1 + 0.06, ya_e, yb_e, cop0, cop1, stone_l, 3.0)
        _rim_guard(mb, tx1 - 0.16, tx1, ya_e, yb_e, terrace_h)

    # ---- Grand stairs white sloped cheek walls (0.18 m outward; east cheek starts Y=59.40) ----
    for (cxa, cxb, cy_start) in (
        (gs_x0 - gs_cheek, gs_x0, gs_y0),
        (gs_x1, gs_x1 + gs_cheek, 59.40),
    ):
        cheek_poly = [
            (cy_start, gs_z_base - 0.04),
            (gs_y1, gs_z_base - 0.04),
            (gs_y1, _cheek_top(gs_y1)),
            (cy_start, _cheek_top(cy_start)),
        ]
        _mb_prism_x(mb, cheek_poly, cxa, cxb, mats["int_wall_white"], 2.4)

    # ---- Ramp south kerb/railing + upper landing guards (mouths stay clear) ----
    rp_kerb_prof = [
        (rp_x0, rp_z0 + 1.05),
        (rp_x1, rp_z1 + 1.05),
        (rp_x1, rp_z1 - 0.06),
        (rp_x0, rp_z0 - 0.06),
    ]
    mb.add_prism_y(rp_kerb_prof, rp_y0, rp_y0 + 0.14, mats["metal_dark"], tile_size=1.5)
    # upper landing south + east edge guard (2.725 -> top 3.775) and retaining skirt
    mb.add_box_bounds(rp_x1, rp_ul_x1, rp_y0 - 0.006, rp_y0 + 0.15, 0.0, rim_top, conc, 3.0)
    mb.add_box_bounds(rp_ul_x1 - 0.15, rp_ul_x1 + 0.006, rp_y0, rp_ul_y1, 0.0, rim_top, conc, 3.0)
    _rim_guard(mb, rp_x1, rp_ul_x1, rp_y0 - 0.006, rp_y0 + 0.15, terrace_h)
    _rim_guard(mb, rp_ul_x1 - 0.15, rp_ul_x1 + 0.006, rp_y0 + 0.15, rp_ul_y1, terrace_h)

    # ---- East-edge return stair guards (Contract §1.2 literal orientation) ----
    # South edge Y=71.00: west half (-17..-15.30) is the 2.725 top landing OPEN to the terrace
    # & east gable door; east half (-15.20..-13.50) is the 0.0 bottom landing (retaining wall +
    # terrace guard along south edge; open east at X=-13.50, cleanly south of the north canopy!).
    mb.add_box_bounds(s_rail_x0, sx1, sy0 - 0.015, sy0 + 0.005, 0.0, rim_top, conc, 3.0)
    _rim_guard(mb, s_rail_x0, sx1, sy0 - 0.14, sy0, terrace_h)
    # North edge Y=78.00: full-width 1.3625 half landing sits below 2.725 north terrace,
    # so add the full-width retaining wall + terrace-side guard.
    mb.add_box_bounds(sx0, sx1, sy1 - 0.005, sy1 + 0.015, 0.0, rim_top, conc, 3.0)
    _rim_guard(mb, sx0, sx1, sy1, sy1 + 0.14, terrace_h)
    # West wall separating the 1 m terrace sliver (X -18..-17) from the slot (Y 72.25..78.00);
    # open at Y 71.00..72.25 where the south-west top landing joins the terrace at 2.725.
    mb.add_box_bounds(sx0 - 0.005, sx0 + 0.075, s_top_y1, sy1, 0.0, terrace_h + 1.05, stone_l, 2.4)
    # East outer edge of the stair slot (X=-13.50, Y 72.25..78.00): east run + north half-landing
    # guard; Y 71.00..72.25 is the OPEN bottom-landing exit to ground 0.0 at X=-13.50.
    east_guard_poly = [
        (s_top_y1, 0.0),
        (sy1, 0.0),
        (sy1, stair_half_z + 1.05),
        (s_mid_y0, stair_half_z + 1.05),
        (s_top_y1, 1.05),
    ]
    _mb_prism_x(mb, east_guard_poly, sx1 - 0.08, sx1, stone_l, 2.4)
    # Central divider X -15.30..-15.20: separates south-west top landing (2.725) from
    # south-east bottom landing (0.0) and divides the two flights (Y 71.00..76.75); stops at
    # Y=76.75 so the north half-landing (Y 76.75..78.00) is fully open for the U-turn.
    central_poly = [
        (sy0, 0.0),
        (s_mid_y0, 0.0),
        (s_mid_y0, stair_half_z + 1.05),
        (s_top_y1, terrace_h + 1.05),
        (sy0, terrace_h + 1.05),
    ]
    _mb_prism_x(mb, central_poly, s_rail_x0, s_rail_x1, stone_l, 2.4)

    # =====================================================================
    # DECOR_NW_TERRACE_BASE — visual retaining base body cut around stair slot
    # =====================================================================
    base_mb = MeshBuilder("DECOR_NW_TERRACE_BASE", col, list(mats.values()))
    pav = mats["paving_courtyard"]
    base_mb.add_box_bounds(tx0, sx0, ty0, ty1, 0.0, terrace_h - 0.004, pav, 5.0)
    base_mb.add_box_bounds(sx0, tx1, ty0, sy0, 0.0, terrace_h - 0.004, pav, 5.0)
    base_mb.add_box_bounds(sx0, tx1, sy1, ty1, 0.0, terrace_h - 0.004, pav, 5.0)

    # =====================================================================
    # DECOR_NW_STEPS — visual bodies of the 12 grand stair treads
    # =====================================================================
    steps_mb = MeshBuilder("DECOR_NW_STEPS", col, list(mats.values()))
    for k in range(1, gs_n + 1):
        sy_a = gs_y0 + (k - 1) * gs_tread
        sy_b = gs_y0 + k * gs_tread
        z_top = gs_z_base + gs_rise * k
        steps_mb.add_box_bounds(gs_x0, gs_x1, sy_a, sy_b, gs_z_base - 0.04, z_top - up_eps, stone_l, 3.0)

    # =====================================================================
    # DECOR_NW_RAMP — visual ramp body + lower / upper landing bodies
    # =====================================================================
    ramp_mb = MeshBuilder("DECOR_NW_RAMP", col, list(mats.values()))
    ramp_prof = [
        (rp_x0, 0.0),
        (rp_x1, 0.0),
        (rp_x1, rp_z1 - up_eps),
        (rp_x0, rp_z0 - up_eps),
    ]
    ramp_mb.add_prism_y(ramp_prof, rp_y0, rp_y1, pav, tile_size=3.0)
    ramp_mb.add_box_bounds(rp_ll_x0, rp_x0, rp_y0, rp_y1, 0.0, rp_z0 - up_eps, pav, 3.0)
    ramp_mb.add_box_bounds(rp_x1, rp_ul_x1, rp_y0, rp_ul_y1, 0.0, terrace_h - up_eps, conc, 3.5)
    ramp_mb.add_box_bounds(rp_x1 - 0.02, rp_ul_x1 + 0.06, rp_y0 - 0.02, rp_ul_y1, terrace_h - 0.06, terrace_h - up_eps, stone_l, 2.8)

    # =====================================================================
    # DECOR_NW_STAIR_E — visual stepped masonry of the east-edge return stair
    # =====================================================================
    stair_e_mb = MeshBuilder("DECOR_NW_STAIR_E", col, list(mats.values()))
    # south-west top landing body (X -17..-15.30, Y 71.00..72.25) at 2.725
    stair_e_mb.add_box_bounds(sx0, s_rail_x0, sy0, s_top_y1, 0.0, terrace_h - up_eps, stone_l, 2.8)
    # south-east bottom landing body (X -15.20..-13.50, Y 71.00..72.25) at Z=0
    stair_e_mb.add_box_bounds(s_rail_x1, sx1, sy0, s_top_y1, -0.05, -0.004, pav, 3.0)
    # west run: 9 treads descending north from Y=72.25 (2.725 -> 1.514; north half-landing 1.3625)
    for k in range(1, 10):
        ya = s_mid_y0 - k * stair_tread
        yb = s_mid_y0 - (k - 1) * stair_tread
        zt = stair_half_z + k * stair_rise
        stair_e_mb.add_box_bounds(sx0, s_rail_x0, ya, yb, 0.0, zt - up_eps, stone_l, 2.8)
    # east run: 9 treads ascending north from Y=72.25 (0.151 -> 1.3625)
    for k in range(1, 10):
        ya = s_top_y1 + (k - 1) * stair_tread
        yb = s_top_y1 + k * stair_tread
        zt = k * stair_rise
        stair_e_mb.add_box_bounds(s_rail_x1, sx1, ya, yb, 0.0, zt - up_eps, stone_l, 2.8)
    # north full-width half-landing (X -17..-13.50, Y 76.75..78.00) at 1.3625
    stair_e_mb.add_box_bounds(sx0, sx1, s_mid_y0, sy1, 0.0, stair_half_z - up_eps, stone_l, 2.8)

    # =====================================================================
    # DECOR_NW_STAIR_GYM — visual inclined stair: pad, 20 treads, wedge, landing
    # =====================================================================
    gym_mb = MeshBuilder("DECOR_NW_STAIR_GYM", col, list(mats.values()))
    gym_mb.add_box_bounds(st_pad_x0, st_x0 + 0.05, st_y_out, st_y_in, cz - 0.04, st_pad_z - up_eps, stone_l, 3.0)
    stair_wall_prof = [(st_x0, cz), (st_x1, cz), (st_x1, ld_z - 0.36), (st_x0, cz + 0.14)]
    gym_mb.add_prism_y(stair_wall_prof, st_y_out + 0.14, st_y_in, brick, tile_size=2.2)
    stringer_prof = [(st_x0, cz), (st_x0 + 0.32, cz), (st_x1, ld_z - 0.44), (st_x1, ld_z), (st_x0, cz + 0.30)]
    gym_mb.add_prism_y(stringer_prof, st_y_out, st_y_out + 0.22, brick, tile_size=2.2)
    for t in range(n_treads):
        tx_a = st_x0 + t * st_tread_w
        tx_b = tx_a + st_tread_w + 0.03
        tz_top = st_pad_z + (t + 1) * st_tread_h
        tz_bot = max(cz, tz_top - st_tread_h - 0.08)
        gym_mb.add_box_bounds(tx_a, tx_b, st_y_out + 0.16, st_y_in, tz_bot, tz_top - up_eps, stone_l, 2.4)
    gym_mb.add_box_bounds(st_x1, ld_x1, st_y_out - 0.12, y0 - 0.02, ld_z - 0.42, ld_z - 0.08, brick, 2.2)
    gym_mb.add_box_bounds(st_x1 - 0.05, ld_x1 + 0.08, st_y_out - 0.18, y0, ld_z - 0.08, ld_z - up_eps, stone_l, 2.8)

    # =====================================================================
    # DECOR_NW_VALUES_FRAME — red-brick values frame behind the grand stairs
    # =====================================================================
    vf_mb = MeshBuilder("DECOR_NW_VALUES_FRAME", col, list(mats.values()))
    vf_mb.add_box_bounds(vf_x0, vf_x1, vf_y0, vf_y1, vf_z0, vf_z0 + 0.45, brick, 2.2)
    vf_mb.add_box_bounds(vf_x0, vf_x1, vf_y0, vf_y1, vf_z1 - 0.85, vf_z1, brick, 2.2)
    vf_mb.add_box_bounds(vf_x0, vf_x0 + 1.0, vf_y0, vf_y1, vf_z0 + 0.45, vf_z1 - 0.85, brick, 2.2)
    vf_mb.add_box_bounds(vf_x1 - 1.0, vf_x1, vf_y0, vf_y1, vf_z0 + 0.45, vf_z1 - 0.85, brick, 2.2)
    vf_mb.add_box_bounds(vf_x0 + 1.0, vf_x1 - 1.0, vf_y0 + 0.10, vf_y1, vf_z0 + 0.45, vf_z1 - 0.85, mats["stone_warm"], 3.0)
    for wx_c in (-73.5, -70.0, -66.5):
        vf_mb.add_box_bounds(wx_c - 0.34, wx_c + 0.34, vf_y0 + 0.045, vf_y0 + 0.11, 8.10, 10.45, mats["metal_dark"], 1.2)
        vf_mb.add_box_bounds(wx_c - 0.22, wx_c + 0.22, vf_y0 + 0.03, vf_y0 + 0.055, 8.22, 10.33, mats["glass_blue"], 2.0)
    for (hz0, hz1) in ((vf_z1 - 0.62, vf_z1 - 0.50), (vf_z1 - 0.40, vf_z1 - 0.28)):
        vf_mb.add_box_bounds(vf_x0 + 0.45, vf_x1 - 0.45, vf_y0 - 0.025, vf_y0, hz0, hz1, mats["int_wall_white"], 1.5)

    # =====================================================================
    # GROUND probes — strictly upward walkable top faces only
    # =====================================================================
    def _up_q(am_, xa: float, xb: float, ya: float, yb: float, z: float, mat) -> None:
        am_.quad((xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z), mat)

    # ---- GROUND_NW_TERRACE (terrace top Z=2.725 only; ramp is a separate RAMP probe) ----
    gt = ArchMesh("GROUND_NW_TERRACE", (pav,))
    _up_q(gt, tx0, tx1, ty0, y0, terrace_h, pav)                 # south band (full width, 4.2 m deep)
    _up_q(gt, tx0, x0, y0, y1, terrace_h, pav)                   # west band
    _up_q(gt, x0, tx1, y1, ty1, terrace_h, pav)                  # north band
    _up_q(gt, x1, tx1, y0, sy0, terrace_h, pav)                  # east band south of slot
    _up_q(gt, x1, sx0, sy0, sy1, terrace_h, pav)                 # east 1 m sliver beside slot
    _up_q(gt, x1, tx1, sy1, y1, terrace_h, pav)                  # east band north of slot
    gt_mesh = gt.finish(tri_limit=400)
    gt_obj = bpy.data.objects.new("GROUND_NW_TERRACE", gt_mesh)
    col.objects.link(gt_obj)

    # ---- GROUND_NW_RAMP (1:12 east ramp surface + upper / lower landings) ----
    gr = ArchMesh("GROUND_NW_RAMP", (pav, stone_l))
    _up_q(gr, rp_x1, rp_ul_x1, rp_y0, rp_ul_y1, terrace_h, stone_l)   # upper landing to Y=63.05
    gr.quad((rp_x0, rp_y0, rp_z0), (rp_x1, rp_y0, rp_z1), (rp_x1, rp_y1, rp_z1), (rp_x0, rp_y1, rp_z0), pav)
    _up_q(gr, rp_ll_x0, rp_x0, rp_y0, rp_y1, rp_z0, pav)              # lower landing (0.900)
    gr_mesh = gr.finish(tri_limit=100)
    gr_obj = bpy.data.objects.new("GROUND_NW_RAMP", gr_mesh)
    col.objects.link(gr_obj)

    # ---- GROUND_NW_STEPS (12 grand stair treads) ----
    gsteps = ArchMesh("GROUND_NW_STEPS", (stone_l,))
    for k in range(1, gs_n + 1):
        sy_a = gs_y0 + (k - 1) * gs_tread
        sy_b = gs_y0 + k * gs_tread
        _up_q(gsteps, gs_x0, gs_x1, sy_a, sy_b, gs_z_base + gs_rise * k, stone_l)
    gsteps_mesh = gsteps.finish(tri_limit=200)
    gsteps_obj = bpy.data.objects.new("GROUND_NW_STEPS", gsteps_mesh)
    col.objects.link(gsteps_obj)

    # ---- GROUND_NW_STAIR_E (18 east-edge return stair treads + landings, Contract §1.2) ----
    gse = ArchMesh("GROUND_NW_STAIR_E", (stone_l,))
    _up_q(gse, sx0, s_rail_x0, sy0, s_top_y1, terrace_h, stone_l)            # south-west top landing (2.725)
    _up_q(gse, s_rail_x1, sx1, sy0, s_top_y1, 0.0, stone_l)                  # south-east bottom landing (0.0)
    for k in range(1, 10):
        # west run: ascending south from north half-landing (1.3625 + k*rise -> 2.725)
        ya_w = s_mid_y0 - k * stair_tread
        yb_w = s_mid_y0 - (k - 1) * stair_tread
        _up_q(gse, sx0, s_rail_x0, ya_w, yb_w, stair_half_z + k * stair_rise, stone_l)
        # east run: ascending north from south-east bottom landing (k*rise -> 1.3625)
        ya_e = s_top_y1 + (k - 1) * stair_tread
        yb_e = s_top_y1 + k * stair_tread
        _up_q(gse, s_rail_x1, sx1, ya_e, yb_e, k * stair_rise, stone_l)
    _up_q(gse, sx0, sx1, s_mid_y0, sy1, stair_half_z, stone_l)               # north full-width half landing (1.3625)
    gse_mesh = gse.finish(tri_limit=300)
    gse_obj = bpy.data.objects.new("GROUND_NW_STAIR_E", gse_mesh)
    col.objects.link(gse_obj)

    # ---- GROUND_NW_STAIR_GYM (20 treads + upper landing; the lower threshold pad is a landing) ----
    gsg = ArchMesh("GROUND_NW_STAIR_GYM", (stone_l,))
    for t in range(n_treads):
        gx_a = st_x0 + t * st_tread_w
        gx_b = st_x0 + (t + 1) * st_tread_w
        _up_q(gsg, gx_a, gx_b, st_tread_y0, st_y_in, st_pad_z + (t + 1) * st_tread_h, stone_l)
    _up_q(gsg, st_x1, ld_x1, st_y_out, y0, ld_z, stone_l)
    gsg_mesh = gsg.finish(tri_limit=300)
    gsg_obj = bpy.data.objects.new("GROUND_NW_STAIR_GYM", gsg_mesh)
    col.objects.link(gsg_obj)

    # ---- GROUND_NW_GYM_LANDING (lower threshold pad Z=2.865; NW-owned LANDING for stair rules) ----
    ggl = ArchMesh("GROUND_NW_GYM_LANDING", (stone_l,))
    _up_q(ggl, st_pad_x0, st_x0, st_y_out, st_y_in, st_pad_z, stone_l)
    ggl_mesh = ggl.finish(tri_limit=50)
    ggl_obj = bpy.data.objects.new("GROUND_NW_GYM_LANDING", ggl_mesh)
    col.objects.link(ggl_obj)

    # =====================================================================
    # 7# 麓行楼 — borderless 3D cobalt characters on the east gable, south end,
    # tucked under the folded metal eave.  E1 centre Z = 9.755.
    # =====================================================================
    sign_text = VERTICAL_SIGN_TEXT.get(cfg.get("verticalSign") or "")
    sign_objs: list[bpy.types.Object] = []
    if sign_text:
        sign_objs.append(
            _make_vertical_sign_object(
                col, f"DECOR_{bid}_SIGN", sign_text, "+X",
                y0 + 2.4, x1, cz + 8.154, 0.92, 1.10, mats,
            )
        )

    objs = [
        mb.build(),
        base_mb.build(),
        steps_mb.build(),
        ramp_mb.build(),
        stair_e_mb.build(),
        gym_mb.build(),
        vf_mb.build(),
        gt_obj,
        gr_obj,
        gsteps_obj,
        gse_obj,
        gsg_obj,
        ggl_obj,
    ]
    objs.extend(sign_objs)
    return objs


def _add_east_glass_door(
    mb: MeshBuilder,
    x_wall: float,
    y_center: float,
    z_base: float,
    door_w: float,
    door_h: float,
    mats: dict[str, bpy.types.Material],
    add_header_light: bool = True,
) -> None:
    """Recessed West-facing-flipped (+X facing) double-leaf glass entrance door.

    Mirror of ``_add_south_glass_door`` for the 7# NW_COMPLEX east gable wall
    (X = x1, facing +X): stone threshold, dark aluminum portal surround, glazed
    double leaves with centre mullion, transom, twin stainless pulls and header light.
    """
    hw = door_w * 0.5
    # Stone landing threshold projecting east of the gable face
    mb.add_box_bounds(x_wall - 0.04, x_wall + 0.65, y_center - hw - 0.30, y_center + hw + 0.30, z_base - 0.04, z_base + 0.08, mats["stone_light"], 2.2)
    # Dark aluminum portal surround jambs & header
    mb.add_box_bounds(x_wall - 0.04, x_wall + 0.28, y_center - hw - 0.18, y_center - hw, z_base + 0.06, z_base + door_h + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_wall - 0.04, x_wall + 0.28, y_center + hw, y_center + hw + 0.18, z_base + 0.06, z_base + door_h + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(x_wall - 0.04, x_wall + 0.28, y_center - hw - 0.18, y_center + hw + 0.18, z_base + door_h - 0.12, z_base + door_h + 0.14, mats["metal_dark"], 1.5)
    # Glazed double door leaves + centre mullion + transom
    mb.add_box_bounds(x_wall + 0.02, x_wall + 0.12, y_center - hw, y_center + hw, z_base + 0.08, z_base + door_h - 0.12, mats["glass_blue"], 2.4)
    mb.add_box_bounds(x_wall + 0.01, x_wall + 0.17, y_center - 0.045, y_center + 0.045, z_base + 0.08, z_base + door_h - 0.12, mats["metal_dark"], 1.0)
    z_tr = z_base + min(2.38, door_h * 0.74)
    mb.add_box_bounds(x_wall + 0.01, x_wall + 0.17, y_center - hw, y_center + hw, z_tr - 0.04, z_tr + 0.04, mats["metal_dark"], 1.0)
    # Twin vertical stainless push/pull handles
    for hy in (y_center - 0.20, y_center + 0.20):
        mb.add_box_bounds(x_wall + 0.18, x_wall + 0.25, hy - 0.03, hy + 0.03, z_base + 0.96, z_base + 1.62, mats["stone_light"], 1.0)
    if add_header_light:
        mb.add_box_bounds(x_wall + 0.14, x_wall + 0.40, y_center - hw * 0.65, y_center + hw * 0.65, z_base + door_h + 0.06, z_base + door_h + 0.13, mats["lamp_glow"], 1.0)


def build_hall_block(
    cfg: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build E_HALL (3-story canteen/multi-purpose hall with dark roof & skylights).

    V3 Round 2 W1-B §1.2 W1-B: the west wall X=80.0 is cut at Y=17.80..20.20 with a
    recessed 2.40 x 2.80 black-frame double glass door (door face recessed to X=80.45,
    base Z=0.300), preceded by two 0.350 m stone treads rising 0.140 m each from the
    paving (0.020 -> 0.160 -> 0.300) plus a dedicated upward GROUND_E_HALL_STEPS probe.
    The closed door face stays solid in COLLIDE_E_HALL.  The art studio corridor
    (Y=24.50..27.50) is preserved untouched as a simple opening.
    """
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    floors = int(cfg.get("floors", 3))
    fh = float(cfg.get("floorHeight", 4.15))
    h = floors * fh
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5

    # West-door recess contract (§1.2): Y 17.80..20.20, recess 0.45 m to X=80.45,
    # base Z=0.300, clear opening 2.40 x 2.80 (top Z=3.100).
    door_y0, door_y1 = 17.80, 20.20
    door_yc = 0.5 * (door_y0 + door_y1)
    door_x = x0 + 0.45
    door_base = 0.300
    door_h = 2.80
    niche_top = door_base + door_h  # 3.100

    mb = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))
    conc, brick, stone = mats["concrete_dark"], mats["brick_dark"], mats["stone_light"]
    # Base slab below grade + segmented 0.18 m plinth strips (west strip skipped in the door niche).
    mb.add_box_bounds(x0, x1, y0, y1, cz - 0.35, cz, conc, 4.0)
    mb.add_box_bounds(x0 - 0.18, x1 + 0.18, y0 - 0.18, y0, cz - 0.35, cz + 0.35, conc, 4.0)
    mb.add_box_bounds(x0 - 0.18, x1 + 0.18, y1, y1 + 0.18, cz - 0.35, cz + 0.35, conc, 4.0)
    mb.add_box_bounds(x1, x1 + 0.18, y0, y1, cz - 0.35, cz + 0.35, conc, 4.0)
    mb.add_box_bounds(x0 - 0.18, x0, y0, door_y0, cz - 0.35, cz + 0.35, conc, 4.0)
    mb.add_box_bounds(x0 - 0.18, x0, door_y1, y1, cz - 0.35, cz + 0.35, conc, 4.0)
    # Ground-floor west wall: solid masonry either side of the niche; upper body spans full footprint above it.
    mb.add_box_bounds(x0, x0 + 0.45, y0, door_y0, cz, niche_top, brick, 2.2)
    mb.add_box_bounds(x0, x0 + 0.45, door_y1, y1, cz, niche_top, brick, 2.2)
    mb.add_box_bounds(x0 + 0.45, x1, y0, y1, cz, niche_top, brick, 2.2)
    mb.add_box_bounds(x0, x1, y0, y1, niche_top, cz + h, brick, 2.2)
    # Warm golden-ochre 1F accent band facing the east pergola & art exhibition lawn (split around the niche).
    mb.add_box_bounds(x0 - 0.05, x0 + 0.02, y0 + 2.0, door_y0, cz + 0.38, cz + fh - 0.12, mats["portal_ochre"], 3.5)
    mb.add_box_bounds(x0 - 0.05, x0 + 0.02, door_y1, y1 - 2.0, cz + 0.38, cz + fh - 0.12, mats["portal_ochre"], 3.5)
    # Stone cornice + crisp horizontal waist belts between floors + dark sloped low roof
    mb.add_box_bounds(x0 - 0.35, x1 + 0.35, y0 - 0.35, y1 + 0.35, cz + h, cz + h + 0.5, stone, 3.5)
    mb.add_box_bounds(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, cz + h + 0.5, cz + h + 1.15, mats["roof_dark"], 6.0)
    for z_belt in (cz + fh, cz + 2 * fh):
        mb.add_box_bounds(x0 - 0.12, x1 + 0.12, y0 - 0.14, y1 + 0.14, z_belt - 0.12, z_belt + 0.12, stone, 3.5)
    # Subtle vertical brick pilasters framing south & north facades (elevates p7_deer_garden.png!)
    for xp_h in (x0 + 2.5, x0 + 8.0, x1 - 8.0, x1 - 2.5):
        mb.add_box_bounds(xp_h - 0.22, xp_h + 0.22, y0 - 0.18, y0, cz + 0.35, cz + h, mats["brick_warm"], 2.2)
        mb.add_box_bounds(xp_h - 0.22, xp_h + 0.22, y1, y1 + 0.18, cz + 0.35, cz + h, mats["brick_warm"], 2.2)
    # Skylight bands
    for sy in (cy - 12.0, cy, cy + 12.0):
        mb.add_box_bounds(x0 + 4.0, x1 - 4.0, sy - 2.6, sy + 2.6, cz + h + 1.15, cz + h + 1.65, mats["glass_blue"], 3.5)
    # Windows along West and East facades (skip the ground-floor west bay overlapping the door niche)
    bays_y = int(cfg.get("windowBaysY", 9))
    for f in range(floors):
        zf = cz + f * fh
        for i in range(bays_y):
            yc = (y0 + 3.2) + (i + 0.5) * ((d - 6.4) / bays_y)
            west_overlaps_niche = (yc + 1.35 > door_y0) and (yc - 1.35 < door_y1)
            if not (f == 0 and west_overlaps_niche):
                _add_recessed_window_x(mb, x0, yc, zf + 0.9, 2.7, 2.1, -1, mats)
            _add_recessed_window_x(mb, x1, yc, zf + 0.9, 2.7, 2.1, +1, mats)
        for i in range(4):
            xc = (x0 + 2.5) + (i + 0.5) * ((w - 5.0) / 4)
            _add_recessed_window_y(mb, xc, y0, zf + 0.9, 2.5, 2.0, -1, mats)
            _add_recessed_window_y(mb, xc, y1, zf + 0.9, 2.5, 2.0, +1, mats)

    # West entrance: 2 stone steps (0.350 treads, +0.140 each) + threshold landing inside the recess.
    # Tread tops sit 4 mm below the GROUND_E_HALL_STEPS probe planes (no coplanar z-fight;
    # the upward GROUND_* probe is the single walkable foot datum, risers stay in COLLIDE).
    mb.add_box_bounds(79.20, 79.55, door_y0, door_y1, cz, 0.156, stone, 2.5)
    mb.add_box_bounds(79.55, 79.90, door_y0, door_y1, cz, 0.296, stone, 2.5)
    mb.add_box_bounds(79.90, door_x, door_y0, door_y1, cz, door_base - 0.004, stone, 2.5)
    # Closed 2.40 x 2.80 black-frame double glass door face at X = 80.45 (solid in COLLIDE_E_HALL).
    mb.add_box_bounds(door_x - 0.09, door_x, door_y0, door_y0 + 0.09, door_base, niche_top, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_x - 0.09, door_x, door_y1 - 0.09, door_y1, door_base, niche_top, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_x - 0.09, door_x, door_y0, door_y1, niche_top - 0.09, niche_top, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_x - 0.06, door_x - 0.01, door_y0 + 0.09, door_y1 - 0.09, door_base + 0.02, niche_top - 0.09, mats["glass_blue"], 2.4)
    mb.add_box_bounds(door_x - 0.11, door_x, door_yc - 0.045, door_yc + 0.045, door_base + 0.02, niche_top - 0.09, mats["metal_dark"], 1.0)
    z_tr = door_base + min(2.38, door_h * 0.74)
    mb.add_box_bounds(door_x - 0.11, door_x, door_y0 + 0.09, door_y1 - 0.09, z_tr - 0.04, z_tr + 0.04, mats["metal_dark"], 1.0)
    for hy in (door_yc - 0.20, door_yc + 0.20):
        mb.add_box_bounds(door_x - 0.17, door_x - 0.10, hy - 0.03, hy + 0.03, door_base + 0.96, door_base + 1.62, mats["stone_light"], 1.0)
    # Thin dark threshold strip at the closed door base.
    mb.add_box_bounds(door_x - 0.08, door_x, door_y0, door_y1, door_base, door_base + 0.015, mats["metal_dark"], 1.0)

    objs: list[bpy.types.Object] = [mb.build()]

    # Dedicated upward-only probe for the two stone steps + recessed threshold landing.
    gs = ArchMesh(f"GROUND_{bid}_STEPS", ())
    gs.quad((79.20, door_y0, 0.160), (79.55, door_y0, 0.160), (79.55, door_y1, 0.160), (79.20, door_y1, 0.160), stone)
    gs.quad((79.55, door_y0, 0.300), (door_x, door_y0, 0.300), (door_x, door_y1, 0.300), (79.55, door_y1, 0.300), stone)
    gs_mesh = gs.finish(tri_limit=100)
    gs_obj = bpy.data.objects.new(f"GROUND_{bid}_STEPS", gs_mesh)
    col.objects.link(gs_obj)
    objs.append(gs_obj)

    # 8# 麓艺楼 — borderless 3D cobalt characters on the south end of the west
    # facade upper edge, facing the east corridor and art promenade.
    sign_text = VERTICAL_SIGN_TEXT.get(cfg.get("verticalSign") or "")
    if sign_text:
        _make_vertical_sign_object(
            col, f"DECOR_{bid}_SIGN", sign_text, "-X",
            y0 + 3.0, x0, cz + h - 1.15, 0.95, 1.10, mats,
        )

    # 5# east annex placeholder (single-storey red-brick, X 80..96 / Y 45..53, roof 4.27, parapet 4.87).
    if bid == "E_HALL":
        objs.extend(build_annex_b2(mats, col))
    return objs


def build_annex_b2(
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """5# 东侧单层附楼 placeholder (X 80..96, Y 45..53, centre (88, 49, 0), 16 x 8 m).

    Solid single-storey red-brick block with roof 4.27 m, parapet 4.87 m, stone
    coping, closed 2.40 x 2.70 west-face door centred at Y=49.0 and crisp windows.
    Standalone collider object ``COLLIDE_ANNEX_B2``; no interior package.
    Keeps the Y=53..56 north walkway clear (8# north wall is at Y=43 -> 2 m gap).
    """
    ax0, ax1, ay0, ay1 = 80.0, 96.0, 45.0, 53.0
    roof_z, parapet_top = 4.27, 4.87
    brick, stone, conc = mats["brick_warm"], mats["stone_light"], mats["concrete_dark"]
    mb = MeshBuilder("COLLIDE_ANNEX_B2", col, list(mats.values()))
    # Ground plinth + solid brick body up to roof datum.
    mb.add_box_bounds(ax0 - 0.15, ax1 + 0.15, ay0 - 0.15, ay1 + 0.15, -0.35, 0.30, conc, 4.0)
    mb.add_box_bounds(ax0, ax1, ay0, ay1, 0.30, roof_z, brick, 2.2)
    # Roof deck inside the parapet (4.27 m).
    mb.add_box_bounds(ax0 + 0.38, ax1 - 0.38, ay0 + 0.38, ay1 - 0.38, roof_z - 0.12, roof_z + 0.04, mats["roof_slab"], 6.0)
    # Parapet walls to 4.87 m + overhanging stone coping.
    pw = 0.40
    mb.add_box_bounds(ax0, ax1, ay0, ay0 + pw, roof_z - 0.06, parapet_top, brick, 2.2)
    mb.add_box_bounds(ax0, ax1, ay1 - pw, ay1, roof_z - 0.06, parapet_top, brick, 2.2)
    mb.add_box_bounds(ax0, ax0 + pw, ay0 + pw, ay1 - pw, roof_z - 0.06, parapet_top, brick, 2.2)
    mb.add_box_bounds(ax1 - pw, ax1, ay0 + pw, ay1 - pw, roof_z - 0.06, parapet_top, brick, 2.2)
    cap0, cap1 = parapet_top, parapet_top + 0.14
    mb.add_box_bounds(ax0 - 0.08, ax1 + 0.08, ay0 - 0.08, ay0 + pw + 0.08, cap0, cap1, stone, 3.0)
    mb.add_box_bounds(ax0 - 0.08, ax1 + 0.08, ay1 - pw - 0.08, ay1 + 0.08, cap0, cap1, stone, 3.0)
    mb.add_box_bounds(ax0 - 0.08, ax0 + pw + 0.08, ay0 + pw, ay1 - pw, cap0, cap1, stone, 3.0)
    mb.add_box_bounds(ax1 - pw - 0.08, ax1 + 0.08, ay0 + pw, ay1 - pw, cap0, cap1, stone, 3.0)
    # Stone waist/eave belt separating 1F base from parapet.
    mb.add_box_bounds(ax0 - 0.06, ax1 + 0.06, ay0 - 0.06, ay1 + 0.06, roof_z - 0.16, roof_z + 0.02, stone, 3.2)

    # Closed 2.40 x 2.70 west-face door centred at Y = 49.0 (base 0.14 above threshold step).
    dy0, dy1 = 49.0 - 1.20, 49.0 + 1.20
    dz0, dz1 = 0.02, 0.02 + 2.70
    # Flush stone door sill only 3 cm proud of the paving (walkable z stays <= 0.05).
    mb.add_box_bounds(ax0 - 0.30, ax0, dy0 - 0.12, dy1 + 0.12, -0.02, 0.035, stone, 2.4)
    mb.add_box_bounds(ax0 - 0.10, ax0 + 0.02, dy0 - 0.10, dy0, dz0, dz1 + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ax0 - 0.10, ax0 + 0.02, dy1, dy1 + 0.10, dz0, dz1 + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ax0 - 0.10, ax0 + 0.02, dy0, dy1, dz1, dz1 + 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ax0 - 0.06, ax0 - 0.005, dy0, dy1, dz0, dz1, mats["glass_blue"], 2.2)
    mb.add_box_bounds(ax0 - 0.11, ax0 - 0.02, 49.0 - 0.04, 49.0 + 0.04, dz0, dz1, mats["metal_dark"], 1.0)
    mb.add_box_bounds(ax0 - 0.11, ax0 - 0.02, dy0, dy1, dz0 + 2.05, dz0 + 2.13, mats["metal_dark"], 1.0)
    for hy in (49.0 - 0.19, 49.0 + 0.19):
        mb.add_box_bounds(ax0 - 0.17, ax0 - 0.10, hy - 0.025, hy + 0.025, dz0 + 0.86, dz0 + 1.46, mats["int_steel"], 1.0)
    # Crisp windows: west (flanking the door), east, south and north faces.
    for wy in (46.15, 51.85):
        _add_recessed_window_x(mb, ax0, wy, 1.15, 1.60, 1.70, -1, mats)
    for wy in (46.6, 49.0, 51.4):
        _add_recessed_window_x(mb, ax1, wy, 1.15, 1.60, 1.70, +1, mats)
    for wx in (82.6, 88.0, 93.4):
        _add_recessed_window_y(mb, wx, ay0, 1.15, 2.00, 1.70, -1, mats)
        _add_recessed_window_y(mb, wx, ay1, 1.15, 2.00, 1.70, +1, mats)
    return [mb.build()]
