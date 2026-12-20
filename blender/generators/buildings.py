"""Parameterized campus building generators matching reference photos of Lushan Meixihu HS."""
from __future__ import annotations

import math
from typing import Any
import bpy
from .common import MeshBuilder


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
    mb.add_box_bounds(x_center - hw - 0.06, x_center + hw + 0.06, yl0, yl1, z_sill + win_h, z_sill + win_h + 0.14, mats["brick_dark"], 2.5)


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
    mb.add_box_bounds(x0, x1, y0, y0 + pw, z_roof, z_roof + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x0, x1, y1 - pw, y1, z_roof, z_roof + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x0, x0 + pw, y0 + pw, y1 - pw, z_roof, z_roof + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x1 - pw, x1, y0 + pw, y1 - pw, z_roof, z_roof + parapet_h, wall_mat, 4.0)
    # Stone coping cap
    cap_h = 0.14
    mb.add_box_bounds(x0 - 0.08, x1 + 0.08, y0 - 0.08, y0 + pw + 0.08, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 - 0.08, x1 + 0.08, y1 - pw - 0.08, y1 + 0.08, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 - 0.08, x0 + pw + 0.08, y0, y1, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    mb.add_box_bounds(x1 - pw - 0.08, x1 + 0.08, y0, y1, z_roof + parapet_h, z_roof + parapet_h + cap_h, mats["stone_light"], 3.0)
    # Roof slab
    mb.add_box_bounds(x0 + pw, x1 - pw, y0 + pw, y1 - pw, z_roof - 0.2, z_roof + 0.05, mats["roof_slab"], 8.0)

    # Real rooftop gardens visible in aerial drone photo (green planted lawn beds + cross stone walkways!)
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    length = x1 - x0
    if length > 26:
        mb.add_box_bounds(x0 + pw + 0.6, x1 - pw - 0.6, y0 + pw + 0.6, y1 - pw - 0.6, z_roof + 0.05, z_roof + 0.16, mats["lawn"], 6.0)
        # Cross stone garden walkways dividing rooftop into crisp green beds
        mb.add_box_bounds(x0 + 10.6, x1 - 11.6, cy - 0.85, cy + 0.85, z_roof + 0.14, z_roof + 0.21, mats["paving_courtyard"], 3.5)
        for wx_r in (x0 + 18.0, cx, x1 - 18.0):
            if x0 + 11.5 < wx_r < x1 - 12.5:
                mb.add_box_bounds(wx_r - 0.65, wx_r + 0.65, y0 + pw + 0.6, y1 - pw - 0.6, z_roof + 0.14, z_roof + 0.21, mats["paving_courtyard"], 3.0)
        # Low rooftop shrub clusters flanking walkways
        for sx_g in range(int(x0 + 13.0), int(x1 - 13.0), 6):
            mb.add_box((sx_g + 1.2, y0 + pw + 2.0, z_roof + 0.42), (1.8, 1.2, 0.52), mats["shrub"], 2.0)
            mb.add_box((sx_g + 2.2, y1 - pw - 2.0, z_roof + 0.40), (1.6, 1.1, 0.48), mats["foliage_b"], 2.0)
        mb.add_box_bounds(x0 + 4.0, x0 + 10.5, cy - 3.2, cy + 3.2, z_roof, z_roof + 2.6, wall_mat, 4.0)
        mb.add_box_bounds(x0 + 3.8, x0 + 10.7, cy - 3.4, cy + 3.4, z_roof + 2.6, z_roof + 2.85, mats["stone_light"], 3.0)
        mb.add_box_bounds(x1 - 11.5, x1 - 5.5, cy - 2.8, cy + 2.8, z_roof, z_roof + 2.3, wall_mat, 4.0)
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


def build_teaching_building(
    cfg: dict[str, Any],
    defaults: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build parameterized red-brick teaching wing matching Lushan Meixihu HS photos."""
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    floors = int(cfg.get("floors", 5))
    fh = float(cfg.get("floorHeight", defaults["floorHeight"]))
    gfh = float(cfg.get("groundFloorHeight", fh))
    parapet_h = float(defaults.get("parapetHeight", 1.15))
    wall_key = cfg.get("material", "brickWarm")
    wall_mat = mats["brick_dark"] if wall_key == "brickDark" else mats["brick_warm"]

    def floor_z(idx: int) -> float:
        return cz if idx == 0 else cz + gfh + (idx - 1) * fh

    total_h = gfh + max(0, floors - 1) * fh
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5

    mb_solid = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))

    # Horizontal classroom windows & authentic open-air outer corridor gallery (supp_16.png, supp_17.png!)
    has_outer_cor = bool(cfg.get("outerCorridorSouth"))
    has_portal_west = bool(cfg.get("portalFrameWest"))
    gc_cfg_pre = cfg.get("glassCubeWest")
    has_cube_pre = bool(gc_cfg_pre and gc_cfg_pre.get("enabled"))
    open_1f_hall = has_outer_cor and has_portal_west and not has_cube_pre
    pf_d = 3.6
    y_cor_n = y0 + 4.15
    hall_end_x = x0 + 22.0

    # Plinth base strip (avoid blocking the open-air flush 1F terrazzo walk-in corridor!)
    if open_1f_hall:
        mb_solid.add_box_bounds(x0 - 0.15, x1 + 0.15, y_cor_n - 0.05, y1 + 0.15, cz - 0.35, cz + 0.24, mats["concrete_dark"], 4.0)
        mb_solid.add_box_bounds(hall_end_x - 0.1, x1 + 0.15, y0 - 0.15, y_cor_n, cz - 0.35, cz + 0.24, mats["concrete_dark"], 4.0)
    else:
        mb_solid.add_box_bounds(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, cz - 0.35, cz + 0.24, mats["concrete_dark"], 4.0)

    bays = int(cfg.get("windowBaysX", 9))
    usable_x0 = x0 + 3.2
    usable_x1 = x1 - 3.6
    bay_span = (usable_x1 - usable_x0) / max(bays, 1)
    win_w = min(float(defaults["windowWidth"]), bay_span * 0.68)
    win_h = float(defaults["windowHeight"])
    sill_off = float(defaults["windowSill"])

    # Main masonry volume: split 1F on teaching wings (B2-B5) to carve REAL walk-in supp_17.png open-air corridor!
    if open_1f_hall:
        z_f1 = floor_z(1)
        # Upper floors (2F-5F) solid masonry mass
        mb_solid.add_box_bounds(x0, x1, y0, y1, z_f1, cz + total_h, wall_mat, 4.2)
        # 1F north classroom wing solid mass (north wall of interior corridor at y_cor_n!)
        mb_solid.add_box_bounds(x0, x1, y_cor_n, y1, cz + 0.24, z_f1, wall_mat, 4.2)
        # 1F east seal block past the 22m deep walkable corridor vista
        mb_solid.add_box_bounds(hall_end_x, x1, y0, y_cor_n, cz + 0.24, z_f1, wall_mat, 4.2)
        # Glossy pale-grey terrazzo floor flush from outside portal straight 22m deep inside (supp_17.png!)
        mb_solid.add_box_bounds(x0 - pf_d - 0.6, hall_end_x + 0.05, y0 - 1.32, y_cor_n + 0.02, cz - 0.04, cz + 0.14, mats["int_tile_floor"], 3.2)
        # Crisp bright white interior north wall + subtle wainscot band (supp_17.png left wall!)
        mb_solid.add_box_bounds(x0 - 0.04, hall_end_x, y_cor_n - 0.05, y_cor_n + 0.04, cz + 0.14, z_f1 - 0.10, mats["int_wall_white"], 4.0)
        mb_solid.add_box_bounds(x0 - 0.04, hall_end_x, y_cor_n - 0.06, y_cor_n - 0.04, cz + 0.14, cz + 1.25, mats["stone_light"], 3.5)
        # Dark interior back stairwell alcove closing vista with glazed double door (supp_17.png!)
        mb_solid.add_box_bounds(hall_end_x - 0.08, hall_end_x + 0.04, y0, y_cor_n, cz + 0.14, z_f1 - 0.10, mats["int_wall_white"], 3.0)
        yc_end = 0.5 * (y0 + y_cor_n)
        mb_solid.add_box_bounds(hall_end_x - 0.15, hall_end_x - 0.06, yc_end - 1.05, yc_end + 1.05, cz + 0.14, cz + 2.55, mats["glass_blue"], 2.0)
        mb_solid.add_box_bounds(hall_end_x - 0.18, hall_end_x - 0.06, yc_end - 1.12, yc_end - 1.02, cz + 0.14, cz + 2.62, mats["metal_dark"], 1.0)
        mb_solid.add_box_bounds(hall_end_x - 0.18, hall_end_x - 0.06, yc_end + 1.02, yc_end + 1.12, cz + 0.14, cz + 2.62, mats["metal_dark"], 1.0)
        mb_solid.add_box_bounds(hall_end_x - 0.18, hall_end_x - 0.06, yc_end - 0.04, yc_end + 0.04, cz + 0.14, cz + 2.62, mats["metal_dark"], 1.0)
        mb_solid.add_box_bounds(hall_end_x - 0.18, hall_end_x - 0.06, yc_end - 1.12, yc_end + 1.12, cz + 2.54, cz + 2.62, mats["metal_dark"], 1.0)
        # Warm reddish-brown wooden classroom doors + class plaques + fire hydrant + EXIT signs + windows!
        for k_door, dx_d in enumerate((x0 + 3.2, x0 + 9.0, x0 + 14.8, x0 + 19.6)):
            mb_solid.add_box_bounds(dx_d - 0.62, dx_d + 0.62, y_cor_n - 0.12, y_cor_n - 0.04, cz + 0.14, cz + 2.48, mats["corridor_door_wood"], 1.8)
            mb_solid.add_box_bounds(dx_d - 0.68, dx_d - 0.60, y_cor_n - 0.15, y_cor_n - 0.04, cz + 0.14, cz + 2.54, mats["metal_dark"], 1.0)
            mb_solid.add_box_bounds(dx_d + 0.60, dx_d + 0.68, y_cor_n - 0.15, y_cor_n - 0.04, cz + 0.14, cz + 2.54, mats["metal_dark"], 1.0)
            mb_solid.add_box_bounds(dx_d - 0.22, dx_d + 0.22, y_cor_n - 0.14, y_cor_n - 0.09, cz + 1.48, cz + 2.08, mats["glass_blue"], 1.0)
            mb_solid.add_box_bounds(dx_d + 0.44, dx_d + 0.50, y_cor_n - 0.17, y_cor_n - 0.11, cz + 1.04, cz + 1.16, mats["stone_light"], 1.0)
            # Crisp dark-navy class nameplate above doorway + tiny glowing green EXIT sign beside door!
            mb_solid.add_box_bounds(dx_d - 0.34, dx_d + 0.34, y_cor_n - 0.12, y_cor_n - 0.05, cz + 2.66, cz + 2.86, mats["navy_accent"], 1.0)
            mb_solid.add_box_bounds(dx_d - 0.96, dx_d - 0.72, y_cor_n - 0.11, y_cor_n - 0.05, cz + 0.48, cz + 0.72, mats["int_exit_green"], 1.0)
            if k_door < 3:
                wx = dx_d + 2.9
                mb_solid.add_box_bounds(wx - 1.35, wx + 1.35, y_cor_n - 0.12, y_cor_n - 0.05, cz + 1.05, cz + 2.42, mats["glass_blue"], 2.0)
                mb_solid.add_box_bounds(wx - 1.42, wx + 1.42, y_cor_n - 0.15, y_cor_n - 0.04, cz + 0.98, cz + 1.06, mats["metal_dark"], 1.0)
                mb_solid.add_box_bounds(wx - 0.03, wx + 0.03, y_cor_n - 0.15, y_cor_n - 0.04, cz + 1.05, cz + 2.42, mats["metal_dark"], 1.0)
        # Recessed red fire hydrant cabinet midway along white corridor wall
        mb_solid.add_box_bounds(x0 + 1.35, x0 + 2.05, y_cor_n - 0.14, y_cor_n - 0.04, cz + 0.36, cz + 1.48, mats["hydrant_red"], 1.0)
        mb_solid.add_box_bounds(x0 + 1.46, x0 + 1.94, y_cor_n - 0.16, y_cor_n - 0.12, cz + 0.72, cz + 1.24, mats["stone_light"], 1.0)
        # Ribbed dark-grey aluminum slatted louver ceiling + 7 crisp glowing white linear LED strips (supp_17.png!)
        z_ceil = z_f1 - 0.22
        mb_solid.add_box_bounds(x0 - 0.05, hall_end_x, y0 + 0.02, y_cor_n, z_ceil, z_f1, mats["metal_dark"], 2.5)
        for rx_s in range(0, 26):
            rx = x0 + 0.35 + rx_s * 0.84
            mb_solid.add_box_bounds(rx - 0.04, rx + 0.04, y0 + 0.08, y_cor_n - 0.06, z_ceil - 0.08, z_ceil + 0.01, mats["concrete_dark"], 1.0)
        for lx_s in range(0, 7):
            sx_l = x0 + 1.6 + lx_s * 3.05
            mb_solid.add_box_bounds(sx_l - 0.18, sx_l + 0.18, y0 + 1.18, y_cor_n - 0.78, z_ceil - 0.10, z_ceil - 0.02, mats["int_led_panel"], 1.0)
        # Rhythmic recessed red-brick piers with grounded plinth collars, hallway study desks & potted plants (supp_16.png!)
        for sx_p in (x0 + 5.8, x0 + 11.4, x0 + 17.0):
            mb_solid.add_box_bounds(sx_p - 0.42, sx_p + 0.42, y0 - 0.22, y0 + 0.85, cz + 0.28, z_ceil, wall_mat, 3.0)
            mb_solid.add_box_bounds(sx_p - 0.47, sx_p + 0.47, y0 - 0.27, y0 + 0.90, cz + 0.14, cz + 0.30, mats["concrete_dark"], 2.0)
            # Warm-oak corridor study desk & chair tucked neatly beside each pier (exact supp_16.png signature!)
            dx_st = sx_p + 1.15
            mb_solid.add_box((dx_st, y0 + 0.56, cz + 0.88), (0.72, 0.50, 0.05), mats["int_pine_wood"], 1.5)
            mb_solid.add_box((dx_st - 0.28, y0 + 0.56, cz + 0.50), (0.05, 0.44, 0.72), mats["metal_dark"], 1.0)
            mb_solid.add_box((dx_st + 0.28, y0 + 0.56, cz + 0.50), (0.05, 0.44, 0.72), mats["metal_dark"], 1.0)
            mb_solid.add_box((dx_st, y0 + 1.02, cz + 0.58), (0.42, 0.38, 0.05), mats["int_pine_wood"], 1.0)
            mb_solid.add_box((dx_st, y0 + 1.18, cz + 0.82), (0.42, 0.05, 0.44), mats["int_pine_wood"], 1.0)
            # Lush multi-tuft potted hallway plant flanking pier corner (replaces faceted hex blob!)
            px_pl, py_pl = sx_p - 0.78, y0 + 0.38
            mb_solid.add_box((px_pl, py_pl, cz + 0.33), (0.40, 0.36, 0.36), mats["brick_dark"], 1.2)
            mb_solid.add_box((px_pl, py_pl, cz + 0.52), (0.44, 0.40, 0.05), mats["concrete_dark"], 1.0)
            for dx_t, dy_t, dz_t, rx_t, rz_t, fmat in (
                (0.0, 0.0, 0.72, 0.08, 0.15, mats["foliage_a"]),
                (-0.11, 0.07, 0.66, 0.34, 0.9, mats["foliage_b"]),
                (0.11, -0.06, 0.65, -0.32, 2.2, mats["foliage_c"]),
                (0.03, 0.10, 0.62, -0.38, 0.5, mats["foliage_b"]),
            ):
                mb_solid.add_box((px_pl + dx_t, py_pl + dy_t, cz + dz_t), (0.24, 0.12, 0.28), fmat, 1.0, rot_x=rx_t, rot_z=rz_t)
    else:
        mb_solid.add_box_bounds(x0, x1, y0, y1, cz + 0.24, cz + total_h, wall_mat, 4.2)

    for f in range(floors):
        zf = floor_z(f)
        cur_fh = gfh if f == 0 else fh
        cur_win_h = win_h + (0.65 if (f == 0 and gfh > fh + 0.4) else 0.0)
        for i in range(bays):
            xc = usable_x0 + (i + 0.5) * bay_span
            # North facade keeps crisp flush red-brick wall with recessed blue classroom windows
            _add_recessed_window_y(mb_solid, xc, y1, zf + sill_off, win_w, cur_win_h, +1, mats)
            if has_outer_cor:
                if open_1f_hall and f == 0 and xc < hall_end_x - 0.5:
                    continue  # Leave 1F corridor completely open to daylight & south gallery!
                z_deck = cz + 0.24 if f == 0 else zf + 0.16
                bx0 = xc - bay_span * 0.46
                bx1 = xc + bay_span * 0.46
                mb_solid.add_textured_panel_y(bx0, bx1, y0 - 0.04, z_deck, zf + cur_fh - 0.18, mats["corridor_gallery"], facing="-Y")
                mb_solid.add_box_bounds(xc - 0.75, xc + 0.75, y0 - 0.92, y0 - 0.52, zf + cur_fh - 0.24, zf + cur_fh - 0.18, mats["lamp_glow"], 1.0)
            else:
                _add_recessed_window_y(mb_solid, xc, y0, zf + sill_off, win_w, cur_win_h, -1, mats)

        # Authentic South Open-Air Gallery Slab + Open Dark-Metal Picket Railing (open 1F west entry bay!)
        if has_outer_cor:
            gal_y0 = y0 - 1.32
            if f >= 1:
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0, y0, zf - 0.14, zf + 0.16, mats["stone_light"], 3.5)
                z_deck = zf + 0.16
            else:
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0, y0, cz, cz + 0.14 if open_1f_hall else cz + 0.24, mats["stone_light"], 3.5)
                z_deck = cz + 0.14 if open_1f_hall else cz + 0.24
            # Open top & bottom dark metallic railing bars (skip 1F bay i==0 so west portal corridor opens freely!)
            rail_x0 = usable_x0 + bay_span if (open_1f_hall and f == 0) else usable_x0 - 0.4
            mb_solid.add_box_bounds(rail_x0, usable_x1 + 0.4, gal_y0 + 0.04, gal_y0 + 0.13, z_deck + 0.86, z_deck + 0.96, mats["metal_dark"], 2.0)
            mb_solid.add_box_bounds(rail_x0, usable_x1 + 0.4, gal_y0 + 0.05, gal_y0 + 0.11, z_deck, z_deck + 0.08, mats["metal_dark"], 2.0)
            for i in range(bays):
                if open_1f_hall and f == 0 and i == 0:
                    continue  # Walk-in open south-west corner connecting straight to courtyard!
                bx_c = usable_x0 + (i + 0.5) * bay_span
                n_bars = 6
                for kb in range(n_bars):
                    xp_b = bx_c - bay_span * 0.40 + kb * (bay_span * 0.80 / (n_bars - 1))
                    mb_solid.add_box_bounds(xp_b - 0.025, xp_b + 0.025, gal_y0 + 0.06, gal_y0 + 0.10, z_deck + 0.08, z_deck + 0.86, mats["metal_dark"], 1.0)
                if (i + f) % 2 == 0:
                    mb_solid.add_box((bx_c - 0.65, gal_y0 + 0.22, z_deck + 0.14), (0.34, 0.24, 0.24), mats["brick_dark"], 1.0)
                    mb_solid.add_icosphere((bx_c - 0.65, gal_y0 + 0.22, z_deck + 0.32), (0.22, 0.18, 0.16), 1, mats["foliage_b"], smooth=False)
                    mb_solid.add_box((bx_c + 0.55, gal_y0 + 0.22, z_deck + 0.14), (0.34, 0.24, 0.24), mats["brick_dark"], 1.0)
                    mb_solid.add_icosphere((bx_c + 0.55, gal_y0 + 0.22, z_deck + 0.32), (0.22, 0.18, 0.16), 1, mats["foliage_a"], smooth=False)

    # Full-height brick structural bay columns projecting along South open gallery & pilasters on North
    for i in range(0, bays + 1):
        xp = usable_x0 + i * bay_span
        if has_outer_cor:
            mb_solid.add_box_bounds(xp - 0.22, xp + 0.22, y0 - 1.38, y0, cz + 0.24, cz + total_h, wall_mat, 4.0)
        elif i % 2 == 0:
            mb_solid.add_box_bounds(xp - 0.16, xp + 0.16, y0 - 0.18, y0, cz + 0.24, cz + total_h, wall_mat, 4.0)
        if i % 2 == 0:
            mb_solid.add_box_bounds(xp - 0.16, xp + 0.16, y1, y1 + 0.18, cz + 0.24, cz + total_h, wall_mat, 4.0)
            mb_solid.add_cylinder((xp + 0.24, y1 + 0.12, cz + total_h * 0.5), 0.055, 0.055, total_h - 0.4, 6, mats["brick_dark"], tile_size=2.0)
            if i in (0, bays - 1):
                for f in range(1, floors):
                    zf = floor_z(f)
                    mb_solid.add_box((xp + 0.85, y1 + 0.26, zf + 0.92), (0.95, 0.42, 0.68), mats["stone_light"], 1.5)
                    mb_solid.add_box((xp + 0.85, y1 + 0.48, zf + 0.92), (0.78, 0.04, 0.52), mats["metal_dark"], 1.0)

    # East gable stair windows
    for f in range(floors):
        zf = floor_z(f)
        cur_win_h = win_h + (0.65 if (f == 0 and gfh > fh + 0.4) else 0.0)
        _add_recessed_window_x(mb_solid, x1, cy - 2.4, zf + sill_off, 2.1, cur_win_h, +1, mats)
        _add_recessed_window_x(mb_solid, x1, cy + 2.4, zf + sill_off, 2.1, cur_win_h, +1, mats)

    # Iconic West Giant Red-Brick Portal Frame (warm golden-ochre inner lining + open-air 1F walk-in corridor matching supp_17.png & supp_14.png!)
    if cfg.get("portalFrameWest"):
        gc_cfg = cfg.get("glassCubeWest")
        has_cube = bool(gc_cfg and gc_cfg.get("enabled"))
        pf_t = 1.05
        pf_h = total_h + parapet_h + 1.35
        if has_cube:
            # Keep portal frame north of B6's projecting white/blue glass cube (zero brick poke-through!)
            pf_y0 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"]) - 0.2
            pf_y1 = y1 + 0.25
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y0, pf_y0 + pf_t, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y1 - pf_t, pf_y1, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y0, pf_y1, cz + pf_h - 1.15, cz + pf_h, wall_mat, 4.0)
            # Authentic warm golden-ochre inner ceramic portal lining (supp_14.png!)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y0 + pf_t, pf_y0 + pf_t + 0.14, cz + 0.14, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y1 - pf_t - 0.14, pf_y1 - pf_t, cz + 0.14, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y0 + pf_t, pf_y1 - pf_t, cz + pf_h - 1.29, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            for f in range(1, floors):
                zf = floor_z(f)
                mb_solid.add_box_bounds(x0 - pf_d * 0.62, x0, pf_y0 + pf_t + 0.15, pf_y1 - pf_t - 0.15, zf - 0.18, zf + 0.12, mats["stone_light"], 3.0)
                mb_solid.add_box_bounds(x0 - pf_d * 0.58, x0 - pf_d * 0.48, pf_y0 + pf_t + 0.25, pf_y1 - pf_t - 0.25, zf + 0.12, zf + 1.02, mats["metal_dark"], 2.0)
                _add_recessed_window_x(mb_solid, x0, 0.5 * (pf_y0 + pf_y1), zf + 0.75, 2.2, 1.85, -1, mats)
            # Clean open-air recessed foyer inside B6's north red-brick portal (NO protruding office awning or glass barrier!)
            mb_solid.add_box_bounds(x0 - pf_d - 0.3, x0 + 0.02, pf_y0 + pf_t + 0.14, pf_y1 - pf_t - 0.14, cz - 0.04, cz + 0.14, mats["int_tile_floor"], 3.0)
            mb_solid.add_box_bounds(x0 - 0.12, x0 + 0.02, pf_y0 + pf_t + 0.14, pf_y1 - pf_t - 0.14, cz + 0.14, floor_z(1) - 0.18, mats["int_wall_white"], 3.0)
            mb_solid.add_box_bounds(x0 - 0.20, x0 - 0.10, 0.5 * (pf_y0 + pf_y1) - 1.1, 0.5 * (pf_y0 + pf_y1) + 1.1, cz + 0.14, cz + 2.85, mats["corridor_door_wood"], 2.0)
            mb_solid.add_box_bounds(x0 - 0.24, x0 - 0.18, 0.5 * (pf_y0 + pf_y1) - 0.04, 0.5 * (pf_y0 + pf_y1) + 0.04, cz + 0.14, cz + 2.85, mats["metal_dark"], 1.0)
            mb_solid.add_box_bounds(x0 - pf_d * 0.7, x0, pf_y0 + pf_t + 0.14, pf_y1 - pf_t - 0.14, floor_z(1) - 0.24, floor_z(1) - 0.16, mats["metal_dark"], 2.0)
            mb_solid.add_box_bounds(x0 - pf_d * 0.45, x0 - pf_d * 0.25, pf_y0 + pf_t + 0.5, pf_y1 - pf_t - 0.5, floor_z(1) - 0.29, floor_z(1) - 0.24, mats["int_led_panel"], 1.0)
            for k in range(5):
                xk = x0 - pf_d + 0.45 + k * 0.62
                mb_solid.add_box_bounds(xk, xk + 0.18, pf_y0 + pf_t + 0.12, pf_y1 - pf_t - 0.12, cz + pf_h - 1.0, cz + pf_h - 0.72, mats["metal_white"], 2.0)
            if cfg.get("verticalSign") == "lushan_lou":
                mb_solid.add_textured_panel_y(x0 - pf_d + 0.25, x0 - pf_d + 1.55, pf_y0 - 0.04, cz + pf_h - 4.9, cz + pf_h - 1.15, mats["lushan_lou"], facing="-Y")
                mb_solid.add_textured_panel_x(x0 - pf_d - 0.04, pf_y0 + 0.08, pf_y0 + pf_t - 0.08, cz + pf_h - 4.9, cz + pf_h - 1.15, mats["lushan_lou"], facing="-X")
        else:
            mb_solid.add_box_bounds(x0 - pf_d, x0, y0 - 0.25, y0 + pf_t, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, y1 - pf_t, y1 + 0.25, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, y0 - 0.25, y1 + 0.25, cz + pf_h - 1.15, cz + pf_h, wall_mat, 4.0)
            # Authentic warm golden-ochre ceramic inner portal lining (teaching_wings_pond_dusk.jpg & supp_04.gif!)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y0 + pf_t, y0 + pf_t + 0.14, cz + 0.14, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y1 - pf_t - 0.14, y1 - pf_t, cz + 0.14, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y0 + pf_t, y1 - pf_t, cz + pf_h - 1.29, cz + pf_h - 1.15, mats["portal_ochre"], 3.5)
            # Warm cream recessed back wall on UPPER floors (2F-5F) & 1F north classroom wall ONLY (1F south bay is 100% OPEN walk-in hallway!)
            mb_solid.add_box_bounds(x0 - 0.12, x0 + 0.01, y0 + pf_t + 0.14, y1 - pf_t - 0.14, floor_z(1) - 0.16, cz + total_h - 0.10, mats["stone_warm"], 4.0)
            if open_1f_hall:
                mb_solid.add_box_bounds(x0 - 0.12, x0 + 0.01, y_cor_n, y1 - pf_t - 0.14, cz + 0.14, floor_z(1) - 0.16, mats["int_wall_white"], 3.5)
                # Subtle dark baseboard trim + framed campus floor directory board grounding the white entry wall!
                mb_solid.add_box_bounds(x0 - 0.15, x0 - 0.11, y_cor_n, y1 - pf_t - 0.14, cz + 0.14, cz + 0.30, mats["concrete_dark"], 2.0)
                dir_yc = y_cor_n + 1.35
                mb_solid.add_box_bounds(x0 - 0.17, x0 - 0.11, dir_yc - 0.72, dir_yc + 0.72, cz + 0.92, cz + 2.86, mats["metal_dark"], 1.5)
                mb_solid.add_textured_panel_x(x0 - 0.18, dir_yc - 0.66, dir_yc + 0.66, cz + 0.98, cz + 2.80, mats["corridor_directory"], facing="-X")
                _add_recessed_window_x(mb_solid, x0 - 0.12, y1 - pf_t - 2.35, cz + 0.95, 2.2, 1.85, -1, mats)
                # Flush terrazzo apron pad right under the portal frame (zero door, zero steps, zero glass guardrail!)
                mb_solid.add_box_bounds(x0 - pf_d - 0.4, x0 + 0.04, y0 + pf_t + 0.14, y1 - pf_t - 0.14, cz - 0.04, cz + 0.14, mats["int_tile_floor"], 3.2)
            # Staggered asymmetric cantilevered white balcony slabs + glass/thin-metal railings on UPPER FLOORS ONLY (f >= 1)!
            inner_y0 = y0 + pf_t + 0.15
            inner_y1 = y1 - pf_t - 0.15
            inner_mid = 0.5 * (inner_y0 + inner_y1)
            for f in range(1, floors):
                zf = floor_z(f)
                sl_a, sl_b = (inner_y0, inner_mid + 2.8) if (f % 2 == 1) else (inner_mid - 2.8, inner_y1)
                mb_solid.add_box_bounds(x0 - pf_d * 0.72, x0, sl_a, sl_b, zf - 0.18, zf + 0.12, mats["stone_light"], 3.0)
                mb_solid.add_box_bounds(x0 - pf_d * 0.68, x0 - pf_d * 0.62, sl_a + 0.1, sl_b - 0.1, zf + 0.12, zf + 0.98, mats["glass_rail"], 2.0)
                mb_solid.add_box_bounds(x0 - pf_d * 0.69, x0 - pf_d * 0.61, sl_a + 0.08, sl_b - 0.08, zf + 0.98, zf + 1.06, mats["metal_dark"], 1.5)
                mb_solid.add_box_bounds(x0 - pf_d * 0.36, x0, inner_y0, inner_y1, zf - 0.14, zf + 0.06, mats["stone_light"], 3.0)
                mb_solid.add_box_bounds(x0 - pf_d * 0.34, x0 - pf_d * 0.22, cy - 2.6, cy + 2.6, zf - 0.20, zf - 0.14, mats["lamp_glow"], 1.5)
            # Horizontal slender accent window slits on red-brick portal south flank wall (teaching_wings_pond_dusk.jpg!)
            for f in range(1, floors):
                zf = floor_z(f) + 1.25
                mb_solid.add_box_bounds(x0 - pf_d * 0.72, x0 - pf_d * 0.18, y0 - 0.29, y0 - 0.20, zf, zf + 0.56, mats["glass_blue"], 1.5)
            # Upper floors (f >= 1) west wall glazing strips; 1F stays wide open!
            for f in range(1, floors):
                zf = floor_z(f)
                win_y = (cy - 2.4) if (f % 2 == 1) else (cy + 2.4)
                _add_recessed_window_x(mb_solid, x0 - 0.12, win_y, zf + sill_off, 2.8, win_h + 0.1, -1, mats)
            # Crisp 5 white pergola louver rafters spanning upper portal opening
            for k in range(5):
                xk = x0 - pf_d + 0.38 + k * 0.64
                mb_solid.add_box_bounds(xk, xk + 0.20, y0 + pf_t + 0.15, y1 - pf_t - 0.15, cz + pf_h - 1.0, cz + pf_h - 0.68, mats["metal_white"], 2.0)
            vsign = cfg.get("verticalSign")
            if vsign and vsign in mats:
                mb_solid.add_textured_panel_y(x0 - pf_d + 0.25, x0 - pf_d + 1.55, y0 - 0.28, cz + pf_h - 4.9, cz + pf_h - 1.15, mats[vsign], facing="-Y")
                mb_solid.add_textured_panel_x(x0 - pf_d - 0.04, y0 - 0.12, y0 + pf_t - 0.12, cz + pf_h - 4.9, cz + pf_h - 1.15, mats[vsign], facing="-X")

    # Iconic B6 South-West projecting white stone frame + tall open ground-floor lobby + deep blue curtain wall (supp_14.png!)
    gc = cfg.get("glassCubeWest")
    if gc and gc.get("enabled"):
        cw = float(gc["width"])
        cd = float(gc["depth"])
        ch = float(gc["height"])
        px = float(gc.get("protrudeX", 3.2))
        oy = float(gc.get("offsetY", -1.8))
        gx1 = x0 + cw - px
        gx0 = gx1 - cw
        gy0 = y0 + oy
        gy1 = gy0 + cd
        lob_h = gfh  # Tall 5.3m ground-floor lobby matching real 麓山楼 (supp_14.png)!

        # Ground-floor flush pale-stone entrance landing (NO dark basement plinth!)
        mb_solid.add_box_bounds(gx0 - 1.25, gx1 + 0.25, gy0 - 1.45, gy1 + 0.2, cz - 0.05, cz + 0.16, mats["stone_light"], 3.5)
        # Tall recessed glazed lobby volume underneath the high cantilevered white canopy (clean glass_blue, no mini-floor lines!)
        mb_solid.add_box_bounds(gx0 + 0.55, gx1 - 0.2, gy0 + 0.45, gy1 - 0.15, cz + 0.16, cz + lob_h, mats["glass_blue"], 4.5)
        # Slender pale-stone lobby structural corner columns framing the wide West & South glass entrance
        mb_solid.add_box_bounds(gx0 + 0.18, gx0 + 0.62, gy0 + 0.18, gy0 + 0.62, cz + 0.16, cz + lob_h, mats["stone_light"], 2.5)
        mb_solid.add_box_bounds(gx0 + 0.18, gx0 + 0.62, gy1 - 0.62, gy1 - 0.18, cz + 0.16, cz + lob_h, mats["stone_light"], 2.5)
        mb_solid.add_box_bounds(gx0 + 0.18, gx0 + 0.62, gy0 + cd * 0.44, gy0 + cd * 0.44 + 0.42, cz + 0.16, cz + lob_h, mats["stone_light"], 2.5)
        # Wide West main lobby triple-bay glass entrance doors + stainless handles facing main gate plaza (-X)!
        dl_y0, dl_y1 = gy0 + 0.72, gy1 - 0.72
        for iy in range(7):
            ym = dl_y0 + iy * ((dl_y1 - dl_y0) / 6.0)
            mb_solid.add_box_bounds(gx0 + 0.44, gx0 + 0.58, ym - 0.045, ym + 0.045, cz + 0.16, cz + lob_h, mats["metal_dark"], 1.5)
        mb_solid.add_box_bounds(gx0 + 0.44, gx0 + 0.58, dl_y0, dl_y1, cz + 3.10, cz + 3.22, mats["metal_dark"], 1.5)
        # Double main entrance door pull handles (West center bays)
        for hy_off in (-0.20, 0.20):
            my_d = gy0 + cd * 0.25 + hy_off
            mb_solid.add_box_bounds(gx0 + 0.34, gx0 + 0.43, my_d - 0.03, my_d + 0.03, cz + 1.05, cz + 1.95, mats["metal_white"], 1.0)
            my_d2 = gy0 + cd * 0.72 + hy_off
            mb_solid.add_box_bounds(gx0 + 0.34, gx0 + 0.43, my_d2 - 0.03, my_d2 + 0.03, cz + 1.05, cz + 1.95, mats["metal_white"], 1.0)
        # South lobby glazing mullions (matching West lobby height, seamless wrap!)
        for ix in range(6):
            xm = gx0 + 0.65 + ix * ((gx1 - gx0 - 0.95) / 5.0)
            mb_solid.add_box_bounds(xm - 0.05, xm + 0.05, gy0 + 0.36, gy0 + 0.50, cz + 0.16, cz + lob_h, mats["metal_dark"], 1.5)
        mb_solid.add_box_bounds(gx0 + 0.62, gx1 - 0.2, gy0 + 0.36, gy0 + 0.50, cz + 3.10, cz + 3.22, mats["metal_dark"], 1.5)

        # High cantilevered white entrance canopy wrapping BOTH West & South faces at z = lob_h..lob_h+0.68 (supp_14.png!)
        mb_solid.add_box_bounds(gx0 - 1.15, gx1 + 0.25, gy0 - 1.55, gy1 + 0.25, cz + lob_h, cz + lob_h + 0.68, mats["stone_light"], 3.0)
        # Warm recessed LED soffit downlights under the high West & South canopy overhang
        for ly_c in (gy0 + 1.6, gy0 + cd * 0.42, gy0 + cd * 0.72):
            mb_solid.add_box_bounds(gx0 - 0.72, gx0 - 0.18, ly_c - 0.25, ly_c + 0.25, cz + lob_h - 0.04, cz + lob_h + 0.01, mats["lamp_glow"], 1.0)
        for lx_c in (gx0 + 2.2, gx0 + 5.2, gx0 + 8.2):
            mb_solid.add_box_bounds(lx_c - 0.28, lx_c + 0.28, gy0 - 1.10, gy0 - 0.52, cz + lob_h - 0.04, cz + lob_h + 0.01, mats["lamp_glow"], 1.0)

        # Upper 3-floor dark blue reflective glass curtain box above canopy (cz + lob_h + 0.68 .. cz + ch - 0.6)
        up_z0 = cz + lob_h + 0.68
        up_z1 = cz + ch - 0.62
        mb_solid.add_box_bounds(gx0 + 0.45, gx1 - 0.25, gy0 + 0.35, gy1 - 0.25, up_z0, up_z1, mats["curtain_b6"], 11.2)
        # White stone wraparound upper frame (top crown + thin west edge frame + fluted north-west wall ABOVE canopy ONLY!)
        mb_solid.add_box_bounds(gx0 - 0.05, gx1 + 0.25, gy0 - 0.25, gy1 + 0.25, up_z1, cz + ch + 0.42, mats["stone_light"], 3.5)
        mb_solid.add_box_bounds(gx0 - 0.05, gx0 + 0.62, gy0 - 0.25, gy0 + cd * 0.40, up_z0, cz + ch + 0.42, mats["stone_light"], 3.5)
        mb_solid.add_box_bounds(gx0 - 0.16, gx0 + 0.72, gy0 + cd * 0.40, gy1 + 0.25, up_z0, cz + ch + 0.42, mats["stone_fluted"], 4.0)
        # Two realistic AC outdoor condenser units perched cleanly ON TOP of the high West canopy ledge (supp_14.png!)
        for ay_ac in (gy0 + cd * 0.49, gy0 + cd * 0.67):
            mb_solid.add_box((gx0 - 0.56, ay_ac, up_z0 + 0.05), (0.50, 0.84, 0.10), mats["concrete_dark"], 1.5)
            mb_solid.add_box((gx0 - 0.58, ay_ac, up_z0 + 0.42), (0.44, 0.78, 0.64), mats["roof_slab"], 1.5)
            mb_solid.add_box((gx0 - 0.58, ay_ac, up_z0 + 0.76), (0.48, 0.82, 0.06), mats["metal_white"], 1.5)
            mb_solid.add_box((gx0 - 0.81, ay_ac - 0.12, up_z0 + 0.42), (0.04, 0.38, 0.42), mats["metal_dark"], 1.0)

        # Curtain wall vertical & horizontal dark aluminum mullions on upper South & West exposed faces
        for ix in range(6):
            xm = gx0 + 0.8 + ix * ((gx1 - gx0 - 1.1) / 5.0)
            mb_solid.add_box_bounds(xm - 0.055, xm + 0.055, gy0 + 0.24, gy0 + 0.40, up_z0, up_z1, mats["metal_dark"], 1.5)
        for iz in range(1, 3):
            zm = up_z0 + iz * ((up_z1 - up_z0) / 3.0)
            mb_solid.add_box_bounds(gx0 + 0.62, gx1 - 0.15, gy0 + 0.24, gy0 + 0.40, zm - 0.06, zm + 0.06, mats["metal_dark"], 1.5)
            mb_solid.add_box_bounds(gx0 + 0.36, gx0 + 0.52, gy0 + 0.28, gy0 + cd * 0.40, zm - 0.06, zm + 0.06, mats["metal_dark"], 1.5)
        for iy in range(4):
            ym = gy0 + 0.5 + iy * ((cd * 0.40 - 0.6) / 3.0)
            mb_solid.add_box_bounds(gx0 + 0.36, gx0 + 0.52, ym - 0.055, ym + 0.055, up_z0, up_z1, mats["metal_dark"], 1.5)
        if gc.get("louverRoof"):
            for k in range(5):
                xk = gx1 + 0.5 + k * 0.85
                mb_solid.add_box_bounds(xk, xk + 0.18, gy0 + 2.8, gy1 - 0.6, cz + total_h - 0.15, cz + total_h + 0.35, mats["metal_white"], 2.0)

    # Entrance canopies on South ground floor with concrete steps & tall double glass doors
    if cfg.get("entranceSouth"):
        ex = cx + (10.0 if cfg.get("glassCubeWest") else 0.0)
        can_z = cz + (gfh - 0.35 if gfh > fh + 0.4 else 3.4)
        mb_solid.add_box_bounds(ex - 4.4, ex + 4.4, y0 - 2.4, y0, cz, cz + 0.18, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 4.0, ex + 4.0, y0 - 1.8, y0, cz + 0.18, cz + 0.35, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 4.2, ex + 4.2, y0 - 2.2, y0, can_z, can_z + 0.38, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 3.9, ex - 3.55, y0 - 2.0, y0 - 1.65, cz + 0.35, can_z, mats["metal_dark"], 2.0)
        mb_solid.add_box_bounds(ex + 3.55, ex + 3.9, y0 - 2.0, y0 - 1.65, cz + 0.35, can_z, mats["metal_dark"], 2.0)
        mb_solid.add_box_bounds(ex - 2.4, ex + 2.4, y0 - 0.08, y0 + 0.02, cz + 0.35, can_z - 0.1, mats["glass_blue"], 2.5)
        mb_solid.add_box_bounds(ex - 0.05, ex + 0.05, y0 - 0.10, y0 + 0.03, cz + 0.35, can_z - 0.1, mats["metal_dark"], 1.0)
        mb_solid.add_box_bounds(ex - 1.6, ex + 1.6, y0 - 1.4, y0 - 0.8, can_z - 0.06, can_z, mats["lamp_glow"], 1.0)

    # Roof parapets & mechanical boxes
    _add_rooftop_details(mb_solid, x0, x1, y0, y1, cz + total_h, parapet_h, wall_mat, mats)

    return [mb_solid.build()]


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
        mb.add_box_bounds(xp - 0.22, xp + 0.22, bal_y0 - 0.06, y0, cz + fh + 0.14, cz + total_h, wall_mat, 3.8)
        if i % 3 == 0:
            mb.add_cylinder((xp + 0.28, bal_y0 + 0.22, cz + fh + (total_h - fh) * 0.5), 0.05, 0.05, total_h - fh, 6, mats["metal_dark"], tile_size=2.0)

    # Clean West & East gable ends: tall recessed vertical stair-core glass strips + ground-floor west side entry
    for f in range(floors):
        zf = cz + f * fh
        _add_recessed_window_x(mb, x0, cy + 2.1, zf + 1.05, 2.2, 2.1, -1, mats)
        _add_recessed_window_x(mb, x1, cy - 2.2, zf + 1.05, 2.1, 1.9, +1, mats)
        _add_recessed_window_x(mb, x1, cy + 2.2, zf + 1.05, 2.1, 1.9, +1, mats)
    # Recessed West ground-floor side entrance (students approaching from north promenade & back gate!)
    _add_west_entrance_lobby(mb, x0, cy - 2.0, cz, door_w=3.2, door_h=2.95, mats=mats)

    # Dormitory rooftop: crisp light-stone trimmed parapet + stepped central stair penthouse + solar water-heater rows!
    pw = 0.48
    zr = cz + total_h
    mb.add_box_bounds(x0, x1, y0, y0 + pw, zr, zr + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x0, x1, y1 - pw, y1, zr, zr + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x0, x0 + pw, y0 + pw, y1 - pw, zr, zr + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x1 - pw, x1, y0 + pw, y1 - pw, zr, zr + parapet_h, wall_mat, 4.0)
    mb.add_box_bounds(x0 - 0.10, x1 + 0.10, y0 - 0.10, y0 + pw + 0.10, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 - 0.10, x1 + 0.10, y1 - pw - 0.10, y1 + 0.10, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 - 0.10, x0 + pw + 0.10, y0, y1, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x1 - pw - 0.10, x1 + 0.10, y0, y1, zr + parapet_h, zr + parapet_h + 0.18, trim_mat, 3.0)
    mb.add_box_bounds(x0 + pw, x1 - pw, y0 + pw, y1 - pw, zr - 0.18, zr + 0.05, mats["roof_slab"], 8.0)

    # Central elevated elevator/stair core penthouse + dual rows of angled dormitory solar hot-water panels!
    mb.add_box_bounds(cx - 5.2, cx + 5.2, cy - 3.6, cy + 3.6, zr, zr + 3.1, wall_mat, 3.8)
    mb.add_box_bounds(cx - 5.45, cx + 5.45, cy - 3.85, cy + 3.85, zr + 3.1, zr + 3.4, trim_mat, 3.0)
    for wing_x in range(int(x0 + 6.0), int(x1 - 5.0), 5):
        if abs(wing_x - cx) < 6.8:
            continue
        for ry in (cy - 2.6, cy + 2.4):
            mb.add_box((wing_x, ry, zr + 0.85), (3.8, 1.9, 0.10), mats["solar_panel"], 2.0, rot_x=0.38)
            mb.add_box((wing_x, ry + 0.68, zr + 1.32), (2.7, 0.44, 0.44), mats["metal_white"], 1.5)
            mb.add_box((wing_x, ry + 0.32, zr + 0.42), (3.1, 0.12, 0.78), mats["metal_dark"], 1.5)

    return [mb.build()]


def build_folded_roof_hall(
    cfg: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build NW_COMPLEX (艺体馆/综合楼): distinctive folded dark-metal roof + red brick + cream colonnade."""
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5
    heights = cfg.get("ridgeHeights", [14.8, 10.6, 13.8, 10.2, 13.0])

    mb = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))

    # Plinth base + elevated stone retaining terrace (+1.1m elevation step vs track/field, confirmed by user!)
    terrace_h = float(cfg.get("terraceHeight", 0.0))
    if terrace_h > 0.01:
        ty0 = y0 - 4.2
        ty1 = y1 + 3.0
        tx0 = x0 - 4.5
        tx1 = x1 + 4.5
        # Solid terrace body raised from z=0 to z=terrace_h
        mb.add_box_bounds(tx0, tx1, ty0, ty1, 0.0, terrace_h, mats["paving_courtyard"], 5.0)
        # Crisp dark-stone retaining wall & top coping along South edge facing running track
        mb.add_box_bounds(tx0, tx1, ty0 - 0.12, ty0 + 0.25, 0.0, terrace_h, mats["concrete_dark"], 3.5)
        mb.add_box_bounds(tx0 - 0.08, tx1 + 0.08, ty0 - 0.20, ty0 + 0.32, terrace_h, terrace_h + 0.14, mats["stone_light"], 3.0)
        # Protective dark metal railing flanking the stairs + ramp opening on terrace rim
        mb.add_box_bounds(tx0 + 0.4, cx - 5.2, ty0 + 0.04, ty0 + 0.12, terrace_h + 0.14, terrace_h + 1.10, mats["metal_dark"], 2.0)
        mb.add_box_bounds(cx + 12.6, tx1 - 0.4, ty0 + 0.04, ty0 + 0.12, terrace_h + 0.14, terrace_h + 1.10, mats["metal_dark"], 2.0)
        # Wide central concrete access steps rising cleanly from sports terrace (z=0.90) to NW_COMPLEX terrace (z=1.10)!
        sports_z = 0.90
        n_steps = 2
        step_d = 0.50
        step_h = (terrace_h - sports_z) / n_steps
        for s in range(n_steps):
            sy_a = ty0 - (n_steps - s) * step_d
            sy_b = ty0 + 0.02
            mb.add_box_bounds(cx - 5.0, cx + 5.0, sy_a, sy_b, sports_z - 0.04, sports_z + (s + 1) * step_h, mats["stone_light"], 3.0)
        # Flanking shallow concrete ADA ramp on east side of steps (flush from sports terrace z=0.90 to z=1.10!)
        ramp_prof = [(cx + 5.0, sports_z - 0.04), (cx + 12.2, sports_z - 0.04), (cx + 12.2, terrace_h), (cx + 5.0, sports_z)]
        mb.add_prism_y(ramp_prof, ty0 - 2.35, ty0 + 0.02, mats["paving_courtyard"], tile_size=3.0)
    mb.add_box_bounds(x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, cz - 0.35, cz + 0.4, mats["concrete_dark"], 4.0)

    # Folded roofline red-brick profile extruded along Y!
    n_pts = len(heights)
    profile = [(x0, cz + 0.4)]
    for i, h in enumerate(heights):
        px = x0 + (x1 - x0) * (i / (n_pts - 1))
        profile.append((px, cz + h))
    profile.append((x1, cz + 0.4))
    mb.add_prism_y(profile, y0, y1, mats["brick_warm"], tile_size=4.5)

    # Folded dark-grey overhanging metallic roof slabs matching each slope segment!
    over = 0.65
    thick = 0.55
    for i in range(n_pts - 1):
        px0 = x0 + (x1 - x0) * (i / (n_pts - 1)) - (over if i == 0 else 0.0)
        px1 = x0 + (x1 - x0) * ((i + 1) / (n_pts - 1)) + (over if i == n_pts - 2 else 0.0)
        z0 = cz + heights[i]
        z1 = cz + heights[i + 1]
        slab_prof = [(px0, z0 - 0.1), (px1, z1 - 0.1), (px1, z1 + thick), (px0, z0 + thick)]
        mb.add_prism_y(slab_prof, y0 - over, y1 + over, mats["roof_dark"], tile_size=6.0)

    # Recessed cream/warm-beige upper colonnade window bands matching asymmetric NW_COMPLEX roof (field_view_north_buildings.webp!)
    door_2f_x = x0 + 26.0 + (2 + 0.5) * (22.0 / 6.0)  # x0 + 35.17, exact center of k=2 bay!
    for (sx0, sx1, sz0, sz1) in [
        (x0 + 4.0, x0 + 18.0, cz + 5.0, cz + 8.3),
        (x0 + 26.0, x0 + 48.0, cz + 4.8, cz + 7.9),
        (x0 + 53.0, x1 - 4.0, cz + 4.4, cz + 7.2),
    ]:
        mb.add_box_bounds(sx0, sx1, y0 - 0.18, y0 + 0.12, sz0, sz1, mats["stone_warm"], 3.5)
        span = sx1 - sx0
        cols = max(2, int(span / 3.4))
        for k in range(cols):
            xc = sx0 + (k + 0.5) * (span / cols)
            if abs(xc - door_2f_x) < 1.2:
                continue  # Leave clean bay open for the 2F gym double-leaf entrance door!
            _add_recessed_window_y(mb, xc, y0 - 0.18, sz0 + 0.55, 2.2, min(1.9, sz1 - sz0 - 0.9), -1, mats)

    # Ground-floor glazed entrance arcade along South face (skip bays obscured by stair wall or replaced by real 1F doors!)
    door_1f_main_x = x0 + 42.0  # -44.0, centered cleanly under 1F canteen awning (matches interiors.json canteen beacon!)
    for i in range(12):
        xc = x0 + 4.5 + i * ((w - 9.0) / 11.0)
        if x0 + 19.0 <= xc <= x0 + 31.8:
            continue
        if abs(xc - door_2f_x) < 2.2 or abs(xc - door_1f_main_x) < 2.2:
            continue
        _add_recessed_window_y(mb, xc, y0, cz + 0.8, 3.0, 2.8, -1, mats)

    # Real 1F ground-floor double-leaf glass entrance doors underneath stair landing & under canteen awning!
    _add_south_glass_door(mb, door_2f_x, y0, cz, door_w=2.8, door_h=3.15, mats=mats, add_header_light=True)
    _add_south_glass_door(mb, door_1f_main_x, y0, cz, door_w=3.5, door_h=3.25, mats=mats, add_header_light=True)

    # Exterior brick staircase + crisp stone treads + open slim balustrade + upper landing + 2F gym entrance door!
    st_x0 = x0 + 16.5
    st_x1 = x0 + 32.5
    ld_x1 = x0 + 38.2
    st_y_out = y0 - 2.45
    st_y_in = y0 - 0.12
    ld_z = cz + 4.45
    # Lower landing threshold pad flush with terrace (+1.10m)
    mb.add_box_bounds(st_x0 - 1.8, st_x0 + 0.05, st_y_out, st_y_in, cz - 0.04, cz + 0.14, mats["stone_light"], 3.0)
    # Solid tapered red-brick under-stair cheek wall supporting treads cleanly (no floating wedge!)
    stair_wall_prof = [(st_x0, cz), (st_x1, cz), (st_x1, ld_z - 0.36), (st_x0, cz + 0.14)]
    mb.add_prism_y(stair_wall_prof, st_y_out + 0.14, st_y_in, mats["brick_warm"], tile_size=3.8)
    # Sloped red-brick outer parapet edge stringer (slim architectural profile)
    stringer_prof = [(st_x0, cz), (st_x0 + 0.32, cz), (st_x1, ld_z - 0.44), (st_x1, ld_z), (st_x0, cz + 0.30)]
    mb.add_prism_y(stringer_prof, st_y_out, st_y_out + 0.22, mats["brick_warm"], tile_size=3.2)
    # 20 crisp pale-grey granite stair treads rising uniformly from cz+0.14 to ld_z
    n_treads = 20
    tread_w = (st_x1 - st_x0) / n_treads
    tread_h = (ld_z - (cz + 0.14)) / n_treads
    for t in range(n_treads):
        tx_a = st_x0 + t * tread_w
        tx_b = tx_a + tread_w + 0.03
        tz_top = cz + 0.14 + (t + 1) * tread_h
        tz_bot = max(cz, tz_top - tread_h - 0.08)
        mb.add_box_bounds(tx_a, tx_b, st_y_out + 0.16, st_y_in, tz_bot, tz_top, mats["stone_light"], 2.4)
    # Open slim dark-metal sloped balustrade along stair run (top rail + mid rail + vertical posts!)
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

    # Upper landing platform (wide stone slab + red-brick fascia + 2 crisp support columns!)
    mb.add_box_bounds(st_x1, ld_x1, st_y_out - 0.12, y0 - 0.02, ld_z - 0.42, ld_z - 0.08, mats["brick_warm"], 3.0)
    mb.add_box_bounds(st_x1 - 0.05, ld_x1 + 0.08, st_y_out - 0.18, y0, ld_z - 0.08, ld_z + 0.02, mats["stone_light"], 2.8)
    for col_x in (st_x1 + 0.28, ld_x1 - 0.32):
        mb.add_box_bounds(col_x - 0.24, col_x + 0.24, st_y_out - 0.06, st_y_out + 0.42, cz - 0.04, ld_z - 0.42, mats["brick_warm"], 2.8)
        mb.add_box_bounds(col_x - 0.28, col_x + 0.28, st_y_out - 0.10, st_y_out + 0.46, cz - 0.04, cz + 0.36, mats["concrete_dark"], 2.0)

    # Open wrap-around dark-metal safety railing along south front & east edge of upper landing
    ld_y_rail = st_y_out - 0.08
    mb.add_box_bounds(st_x1, ld_x1 + 0.02, ld_y_rail - 0.03, ld_y_rail + 0.03, ld_z + 0.98, ld_z + 1.04, mats["metal_dark"], 1.5)
    mb.add_box_bounds(st_x1, ld_x1 + 0.02, ld_y_rail - 0.02, ld_y_rail + 0.02, ld_z + 0.52, ld_z + 0.56, mats["metal_dark"], 1.5)
    for px in (st_x1 + 0.08, st_x1 + 1.45, st_x1 + 2.85, st_x1 + 4.25, ld_x1 - 0.04):
        mb.add_box_bounds(px - 0.03, px + 0.03, ld_y_rail - 0.03, ld_y_rail + 0.03, ld_z, ld_z + 1.02, mats["metal_dark"], 1.5)
    # East edge railing closing the landing side cleanly back to facade
    mb.add_box_bounds(ld_x1 - 0.04, ld_x1 + 0.02, ld_y_rail, y0 - 0.16, ld_z + 0.98, ld_z + 1.04, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ld_x1 - 0.03, ld_x1 + 0.01, ld_y_rail, y0 - 0.16, ld_z + 0.52, ld_z + 0.56, mats["metal_dark"], 1.5)
    mb.add_box_bounds(ld_x1 - 0.04, ld_x1 + 0.02, (ld_y_rail + y0) * 0.5 - 0.03, (ld_y_rail + y0) * 0.5 + 0.03, ld_z, ld_z + 1.02, mats["metal_dark"], 1.5)

    # 2F Gym Double-Leaf Glass Entrance Door centered cleanly on upper landing (bay k=2)!
    dw_h = 1.60  # half width -> 3.20m wide double door + frame
    dz_top = ld_z + 2.95
    y_door_face = y0 - 0.18
    # Low pale stone door threshold + dark aluminum outer portal frame
    mb.add_box_bounds(door_2f_x - dw_h - 0.18, door_2f_x + dw_h + 0.18, y_door_face - 0.24, y_door_face + 0.04, ld_z, ld_z + 0.08, mats["stone_light"], 2.0)
    mb.add_box_bounds(door_2f_x - dw_h - 0.14, door_2f_x - dw_h, y_door_face - 0.22, y_door_face + 0.04, ld_z + 0.06, dz_top + 0.10, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x + dw_h, door_2f_x + dw_h + 0.14, y_door_face - 0.22, y_door_face + 0.04, ld_z + 0.06, dz_top + 0.10, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x - dw_h - 0.14, door_2f_x + dw_h + 0.14, y_door_face - 0.22, y_door_face + 0.04, dz_top - 0.12, dz_top + 0.10, mats["metal_dark"], 1.5)
    # Recessed glass double door leaves + central mullion + transom + twin brushed-silver handles
    mb.add_box_bounds(door_2f_x - dw_h, door_2f_x + dw_h, y_door_face - 0.11, y_door_face - 0.03, ld_z + 0.08, dz_top - 0.12, mats["glass_blue"], 2.0)
    mb.add_box_bounds(door_2f_x - 0.04, door_2f_x + 0.04, y_door_face - 0.16, y_door_face - 0.02, ld_z + 0.08, dz_top - 0.12, mats["metal_dark"], 1.5)
    mb.add_box_bounds(door_2f_x - dw_h, door_2f_x + dw_h, y_door_face - 0.16, y_door_face - 0.02, ld_z + 2.28, ld_z + 2.38, mats["metal_dark"], 1.5)
    for hx in (door_2f_x - 0.20, door_2f_x + 0.20):
        mb.add_box_bounds(hx - 0.03, hx + 0.03, y_door_face - 0.24, y_door_face - 0.18, ld_z + 0.92, ld_z + 1.52, mats["stone_light"], 1.0)
    # Warm backlit overhead door canopy projecting cleanly over 2F entrance landing + crisp "室内体育馆" signboard!
    mb.add_box_bounds(door_2f_x - dw_h - 0.65, door_2f_x + dw_h + 0.65, y_door_face - 1.95, y_door_face + 0.06, dz_top + 0.28, dz_top + 0.46, mats["metal_dark"], 2.5)
    mb.add_box_bounds(door_2f_x - dw_h + 0.2, door_2f_x + dw_h - 0.2, y_door_face - 1.25, y_door_face - 0.55, dz_top + 0.21, dz_top + 0.28, mats["lamp_glow"], 1.0)
    # Twin slim diagonal steel tension rods anchoring 2F canopy back to colonnade wall
    for rx_t in (door_2f_x - dw_h - 0.42, door_2f_x + dw_h + 0.42):
        mb.add_cylinder((rx_t, y_door_face - 0.85, dz_top + 0.78), 0.025, 0.025, 1.85, 6, mats["metal_dark"], rot_x=1.22, tile_size=1.0)
    mb.add_box_bounds(door_2f_x - 1.54, door_2f_x + 1.54, y_door_face - 1.96, y_door_face - 1.84, dz_top + 0.44, dz_top + 1.22, mats["metal_dark"], 1.5)
    mb.add_textured_panel_y(door_2f_x - 1.50, door_2f_x + 1.50, y_door_face - 1.97, dz_top + 0.46, dz_top + 1.20, mats["sign_gym_ext"], facing="-Y")

    # Ground-floor canteen entrance awning east of the upper stair landing + crisp "学生食堂" signboard!
    mb.add_box_bounds(ld_x1 + 0.4, x0 + 55.0, y0 - 1.9, y0, cz + 3.85, cz + 4.2, mats["metal_dark"], 3.0)
    mb.add_box_bounds(door_1f_main_x - 1.64, door_1f_main_x + 1.64, y0 - 1.91, y0 - 1.79, cz + 3.48, cz + 4.30, mats["metal_dark"], 1.5)
    mb.add_textured_panel_y(door_1f_main_x - 1.60, door_1f_main_x + 1.60, y0 - 1.92, cz + 3.50, cz + 4.28, mats["sign_canteen_ext"], facing="-Y")
    for fx_l in (x0 + 20.5, x0 + 22.0, x0 + 23.5, x0 + 50.0, x0 + 51.4):
        mb.add_box_bounds(fx_l - 0.09, fx_l + 0.09, y0 - 0.45, y0, cz + 4.3, cz + 8.3, mats["wood_trim"], 2.0)
    # Exterior brick terrace ramp on South-West corner
    mb.add_box_bounds(x0 + 2.0, x0 + 13.5, y0 - 2.6, y0, cz, cz + 0.45, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 + 2.0, x0 + 13.5, y0 - 2.6, y0 - 2.48, cz + 0.45, cz + 1.4, mats["metal_dark"], 2.0)
    # Rooftop ventilation skylights seated strictly onto the new asymmetric roofline heights!
    for (kx, kz) in [(x0 + 16.0, 10.6), (x0 + 34.0, 12.1), (x0 + 54.0, 8.85)]:
        mb.add_box((kx, cy, cz + kz), (5.6, 4.0, 1.1), mats["glass_blue"], 3.0)
        mb.add_box((kx, cy, cz + kz + 0.60), (6.0, 4.4, 0.20), mats["metal_dark"], 2.0)

    # North flank windows
    for i in range(10):
        xc = x0 + 6.0 + i * ((w - 12.0) / 9.0)
        _add_recessed_window_y(mb, xc, y1, cz + 5.4, 2.6, 2.0, +1, mats)
        _add_recessed_window_y(mb, xc, y1, cz + 1.0, 2.6, 2.2, +1, mats)

    # East gable wall facing back-gate road (warm golden-ochre U-portal frame matching real back-gate photo!)
    mb.add_box_bounds(x1 - 0.05, x1 + 0.14, y0 - 0.05, y1 + 0.05, cz + 4.15, cz + 4.42, mats["stone_light"], 3.0)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 8.2, y1 - 7.3, cz + 0.35, cz + 8.6, mats["brick_warm"], 3.2)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 0.9, y1 + 0.0, cz + 0.35, cz + 8.6, mats["brick_warm"], 3.2)
    mb.add_box_bounds(x1 - 0.06, x1 + 0.48, y1 - 8.2, y1, cz + 7.9, cz + 8.6, mats["brick_warm"], 3.2)
    mb.add_box_bounds(x1 - 0.01, x1 + 0.08, y1 - 7.3, y1 - 0.9, cz + 4.4, cz + 7.9, mats["portal_ochre"], 3.0)
    mb.add_box_bounds(x1 + 0.35, x1 + 0.42, y1 - 7.2, y1 - 1.0, cz + 4.4, cz + 5.3, mats["glass_rail"], 2.0)
    mb.add_cylinder((x1 + 0.14, y1 - 1.2, cz + 4.5), 0.06, 0.06, 8.6, 6, mats["metal_dark"], tile_size=2.0)
    for wy_e in (cy - 6.0, cy, cy + 6.0):
        _add_recessed_window_x(mb, x1, wy_e, cz + 1.0, 2.4, 2.1, +1, mats)
        _add_recessed_window_x(mb, x1, wy_e, cz + 5.1, 2.4, 1.9, +1, mats)

    return [mb.build()]


def build_hall_block(
    cfg: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build E_HALL (3-story canteen/multi-purpose hall with dark roof & skylights)."""
    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    floors = int(cfg.get("floors", 3))
    fh = float(cfg.get("floorHeight", 4.15))
    h = floors * fh
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5

    mb = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))
    mb.add_box_bounds(x0 - 0.18, x1 + 0.18, y0 - 0.18, y1 + 0.18, cz - 0.35, cz + 0.35, mats["concrete_dark"], 4.0)
    mb.add_box_bounds(x0, x1, y0, y1, cz + 0.35, cz + h, mats["brick_dark"], 4.2)
    # Warm golden-ochre 1F accent band facing the east pergola & art exhibition lawn (v3_013128_10.jpg!)
    mb.add_box_bounds(x0 - 0.05, x0 + 0.02, y0 + 2.0, y1 - 2.0, cz + 0.38, cz + fh - 0.12, mats["portal_ochre"], 3.5)
    # Stone cornice + crisp horizontal waist belts between floors + dark sloped low roof
    mb.add_box_bounds(x0 - 0.35, x1 + 0.35, y0 - 0.35, y1 + 0.35, cz + h, cz + h + 0.5, mats["stone_light"], 3.5)
    mb.add_box_bounds(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, cz + h + 0.5, cz + h + 1.15, mats["roof_dark"], 6.0)
    for z_belt in (cz + fh, cz + 2 * fh):
        mb.add_box_bounds(x0 - 0.12, x1 + 0.12, y0 - 0.14, y1 + 0.14, z_belt - 0.12, z_belt + 0.12, mats["stone_light"], 3.5)
    # Subtle vertical brick pilasters framing south & north facades (elevates p7_deer_garden.png!)
    for xp_h in (x0 + 2.5, x0 + 8.0, x1 - 8.0, x1 - 2.5):
        mb.add_box_bounds(xp_h - 0.22, xp_h + 0.22, y0 - 0.18, y0, cz + 0.35, cz + h, mats["brick_warm"], 3.5)
        mb.add_box_bounds(xp_h - 0.22, xp_h + 0.22, y1, y1 + 0.18, cz + 0.35, cz + h, mats["brick_warm"], 3.5)
    # Skylight bands
    for sy in (cy - 12.0, cy, cy + 12.0):
        mb.add_box_bounds(x0 + 4.0, x1 - 4.0, sy - 2.6, sy + 2.6, cz + h + 1.15, cz + h + 1.65, mats["glass_blue"], 3.5)
    # Windows along West and East facades
    bays_y = int(cfg.get("windowBaysY", 9))
    for f in range(floors):
        zf = cz + f * fh
        for i in range(bays_y):
            yc = (y0 + 3.2) + (i + 0.5) * ((d - 6.4) / bays_y)
            _add_recessed_window_x(mb, x0, yc, zf + 0.9, 2.7, 2.1, -1, mats)
            _add_recessed_window_x(mb, x1, yc, zf + 0.9, 2.7, 2.1, +1, mats)
        for i in range(4):
            xc = (x0 + 2.5) + (i + 0.5) * ((w - 5.0) / 4)
            _add_recessed_window_y(mb, xc, y0, zf + 0.9, 2.5, 2.0, -1, mats)
            _add_recessed_window_y(mb, xc, y1, zf + 0.9, 2.5, 2.0, +1, mats)
    return [mb.build()]
