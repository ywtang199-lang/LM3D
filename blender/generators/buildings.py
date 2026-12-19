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

    # Stair penthouse & subtle rooftop HVAC equipment + solar array (aerial_real_oblique.jpg!)
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    length = x1 - x0
    if length > 26:
        mb.add_box_bounds(x0 + 4.0, x0 + 10.5, cy - 3.2, cy + 3.2, z_roof, z_roof + 2.6, wall_mat, 4.0)
        mb.add_box_bounds(x0 + 3.8, x0 + 10.7, cy - 3.4, cy + 3.4, z_roof + 2.6, z_roof + 2.85, mats["stone_light"], 3.0)
        mb.add_box_bounds(x1 - 11.5, x1 - 5.5, cy - 2.8, cy + 2.8, z_roof, z_roof + 2.3, wall_mat, 4.0)
        mb.add_box_bounds(x1 - 11.7, x1 - 5.3, cy - 3.0, cy + 3.0, z_roof + 2.3, z_roof + 2.55, mats["stone_light"], 3.0)
        # Mechanical condenser boxes + tilted rooftop solar arrays
        for off in (-6.0, 2.0, 9.0):
            mb.add_box((cx + off, cy + 2.2, z_roof + 0.65), (2.2, 1.4, 1.2), mats["concrete_dark"], 2.0)
        for sx in range(int(x0 + 13.5), int(x1 - 13.5), 5):
            mb.add_box((sx + 1.8, cy - 2.2, z_roof + 0.72), (3.6, 2.4, 0.12), mats["solar_panel"], 2.0, rot_x=0.34)
            mb.add_box((sx + 1.8, cy - 2.2, z_roof + 0.35), (3.1, 0.12, 0.68), mats["metal_dark"], 1.5)
        # Rooftop low safety guardrail accent
        mb.add_box_bounds(x0 + pw + 0.4, x1 - pw - 0.4, y0 + pw + 0.3, y0 + pw + 0.38, z_roof + parapet_h, z_roof + parapet_h + 0.42, mats["metal_dark"], 2.0)
        mb.add_box_bounds(x0 + pw + 0.4, x1 - pw - 0.4, y1 - pw - 0.38, y1 - pw - 0.3, z_roof + parapet_h, z_roof + parapet_h + 0.42, mats["metal_dark"], 2.0)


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
    parapet_h = float(defaults.get("parapetHeight", 1.15))
    wall_key = cfg.get("material", "brickWarm")
    wall_mat = mats["brick_dark"] if wall_key == "brickDark" else mats["brick_warm"]

    total_h = floors * fh
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - d * 0.5, cy + d * 0.5

    mb_solid = MeshBuilder(f"COLLIDE_{bid}", col, list(mats.values()))

    # Plinth base strip (concrete grounding so walls never appear to float!)
    mb_solid.add_box_bounds(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, cz - 0.35, cz + 0.35, mats["concrete_dark"], 4.0)

    # Main masonry volume
    mb_solid.add_box_bounds(x0, x1, y0, y1, cz + 0.35, cz + total_h, wall_mat, 4.2)

    # Subtle vertical brick pilasters & rainwater drainpipes along N & S facades
    bays = int(cfg.get("windowBaysX", 9))
    usable_x0 = x0 + 3.2
    usable_x1 = x1 - 3.6
    bay_span = (usable_x1 - usable_x0) / max(bays, 1)
    win_w = min(float(defaults["windowWidth"]), bay_span * 0.68)
    win_h = float(defaults["windowHeight"])
    sill_off = float(defaults["windowSill"])

    # Horizontal classroom windows & authentic open-air outer corridor gallery (supp_16.png, supp_17.png!)
    has_outer_cor = bool(cfg.get("outerCorridorSouth"))
    for f in range(floors):
        zf = cz + f * fh
        for i in range(bays):
            xc = usable_x0 + (i + 0.5) * bay_span
            # North facade keeps crisp flush red-brick wall with recessed blue classroom windows
            _add_recessed_window_y(mb_solid, xc, y1, zf + sill_off, win_w, win_h, +1, mats)
            if has_outer_cor:
                # Authentic open-air white corridor bay: bright classroom back wall + door/window + orange desk hint!
                bx0 = xc - bay_span * 0.46
                bx1 = xc + bay_span * 0.46
                mb_solid.add_textured_panel_y(bx0, bx1, y0 - 0.04, zf + 0.16, zf + fh - 0.18, mats["corridor_gallery"], facing="-Y")
                # Subtle glowing warm white ceiling light strip tucked under slab above open corridor
                mb_solid.add_box_bounds(xc - 0.75, xc + 0.75, y0 - 0.92, y0 - 0.52, zf + fh - 0.24, zf + fh - 0.18, mats["lamp_glow"], 1.0)
            else:
                _add_recessed_window_y(mb_solid, xc, y0, zf + sill_off, win_w, win_h, -1, mats)

        # Authentic South Open-Air Gallery Slab + Open Dark-Metal Picket Railing + Student Flowerpots (supp_16.png!)
        if has_outer_cor:
            gal_y0 = y0 - 1.32
            if f >= 1:
                # Slim white floor slab edge
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0, y0, zf - 0.14, zf + 0.16, mats["stone_light"], 3.5)
                # Open top & bottom dark metallic railing bars (NO solid grey wall!)
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0 + 0.04, gal_y0 + 0.13, zf + 1.02, zf + 1.12, mats["metal_dark"], 2.0)
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0 + 0.05, gal_y0 + 0.11, zf + 0.16, zf + 0.24, mats["metal_dark"], 2.0)
                # Crisp vertical picket bars across each bay (spaced cleanly for low tris + unmistakable airy look!)
                for i in range(bays):
                    bx_c = usable_x0 + (i + 0.5) * bay_span
                    n_bars = 6
                    for kb in range(n_bars):
                        xp_b = bx_c - bay_span * 0.40 + kb * (bay_span * 0.80 / (n_bars - 1))
                        mb_solid.add_box_bounds(xp_b - 0.025, xp_b + 0.025, gal_y0 + 0.06, gal_y0 + 0.10, zf + 0.24, zf + 1.02, mats["metal_dark"], 1.0)
                    # Small row of green potted plants lining balcony rail (supp_16.png!)
                    if (i + f) % 2 == 0:
                        mb_solid.add_box((bx_c - 0.65, gal_y0 + 0.22, zf + 0.30), (0.34, 0.24, 0.24), mats["brick_dark"], 1.0)
                        mb_solid.add_icosphere((bx_c - 0.65, gal_y0 + 0.22, zf + 0.48), (0.22, 0.18, 0.16), 1, mats["foliage_b"], smooth=False)
                        mb_solid.add_box((bx_c + 0.55, gal_y0 + 0.22, zf + 0.30), (0.34, 0.24, 0.24), mats["brick_dark"], 1.0)
                        mb_solid.add_icosphere((bx_c + 0.55, gal_y0 + 0.22, zf + 0.48), (0.22, 0.18, 0.16), 1, mats["foliage_a"], smooth=False)
            else:
                # Ground-floor paved porch skirt under corridor overhang
                mb_solid.add_box_bounds(usable_x0 - 0.4, usable_x1 + 0.4, gal_y0, y0, cz, cz + 0.16, mats["stone_light"], 3.5)

    # Full-height brick structural bay columns projecting along South open gallery & pilasters on North
    for i in range(0, bays + 1):
        xp = usable_x0 + i * bay_span
        if has_outer_cor:
            mb_solid.add_box_bounds(xp - 0.22, xp + 0.22, y0 - 1.38, y0, cz + 0.16, cz + total_h, wall_mat, 4.0)
        elif i % 2 == 0:
            mb_solid.add_box_bounds(xp - 0.16, xp + 0.16, y0 - 0.18, y0, cz + 0.35, cz + total_h, wall_mat, 4.0)
        if i % 2 == 0:
            mb_solid.add_box_bounds(xp - 0.16, xp + 0.16, y1, y1 + 0.18, cz + 0.35, cz + total_h, wall_mat, 4.0)
            mb_solid.add_cylinder((xp + 0.24, y1 + 0.12, cz + total_h * 0.5), 0.055, 0.055, total_h - 0.4, 6, mats["brick_dark"], tile_size=2.0)
            if i in (0, bays - 1):
                for f in range(1, floors):
                    zf = cz + f * fh
                    mb_solid.add_box((xp + 0.85, y1 + 0.26, zf + 0.92), (0.95, 0.42, 0.68), mats["stone_light"], 1.5)
                    mb_solid.add_box((xp + 0.85, y1 + 0.48, zf + 0.92), (0.78, 0.04, 0.52), mats["metal_dark"], 1.0)

    # East gable stair windows
    for f in range(floors):
        zf = cz + f * fh
        _add_recessed_window_x(mb_solid, x1, cy - 2.4, zf + sill_off, 2.1, win_h, +1, mats)
        _add_recessed_window_x(mb_solid, x1, cy + 2.4, zf + sill_off, 2.1, win_h, +1, mats)

    # Iconic West Giant Red-Brick Portal Frame with warm-wood/beige inner reveal (images.jpg, images (1).jpg, 3.webp!)
    if cfg.get("portalFrameWest"):
        gc_cfg = cfg.get("glassCubeWest")
        has_cube = bool(gc_cfg and gc_cfg.get("enabled"))
        pf_d = 3.2
        pf_t = 1.05
        pf_h = total_h + parapet_h + 1.35
        if has_cube:
            # Keep portal frame north of B6's projecting white/blue glass cube (zero brick poke-through!)
            # Cube occupies southern portion; red brick portal frame rises cleanly behind/beside its north edge.
            pf_y0 = y0 + float(gc_cfg.get("offsetY", -1.8)) + float(gc_cfg["depth"]) - 0.2
            pf_y1 = y1 + 0.25
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y0, pf_y0 + pf_t, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y1 - pf_t, pf_y1, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, pf_y0, pf_y1, cz + pf_h - 1.15, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y0 + pf_t, pf_y0 + pf_t + 0.14, cz + 0.3, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y1 - pf_t - 0.14, pf_y1 - pf_t, cz + 0.3, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, pf_y0 + pf_t, pf_y1 - pf_t, cz + pf_h - 1.29, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            for k in range(5):
                xk = x0 - pf_d + 0.45 + k * 0.55
                mb_solid.add_box_bounds(xk, xk + 0.16, pf_y0 + pf_t + 0.12, pf_y1 - pf_t - 0.12, cz + pf_h - 1.0, cz + pf_h - 0.72, mats["metal_white"], 2.0)
            # Crisp vertical blue metallic building plaque '麓山楼' on B6 portal pier (supp_14.png!)
            if cfg.get("verticalSign") == "lushan_lou":
                mb_solid.add_textured_panel_y(x0 - pf_d + 0.25, x0 - pf_d + 1.55, pf_y0 - 0.04, cz + pf_h - 4.9, cz + pf_h - 1.15, mats["lushan_lou"], facing="-Y")
                mb_solid.add_textured_panel_x(x0 - pf_d - 0.04, pf_y0 + 0.08, pf_y0 + pf_t - 0.08, cz + pf_h - 4.9, cz + pf_h - 1.15, mats["lushan_lou"], facing="-X")
        else:
            # Left/Right/Top giant red brick surround frame projecting west (-X)
            mb_solid.add_box_bounds(x0 - pf_d, x0, y0 - 0.25, y0 + pf_t, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, y1 - pf_t, y1 + 0.25, cz, cz + pf_h, wall_mat, 4.0)
            mb_solid.add_box_bounds(x0 - pf_d, x0, y0 - 0.25, y1 + 0.25, cz + pf_h - 1.15, cz + pf_h, wall_mat, 4.0)
            # Warm-beige/wood-toned inner reveal lining (iconic in real photos!)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y0 + pf_t, y0 + pf_t + 0.14, cz + 0.3, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y1 - pf_t - 0.14, y1 - pf_t, cz + 0.3, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            mb_solid.add_box_bounds(x0 - pf_d + 0.08, x0, y0 + pf_t, y1 - pf_t, cz + pf_h - 1.29, cz + pf_h - 1.15, mats["stone_warm"], 3.5)
            # Recessed white corridor slabs + warm soffit strip lights + balcony railings on west face inside portal frame!
            for f in range(1, floors):
                zf = cz + f * fh
                mb_solid.add_box_bounds(x0 - pf_d * 0.62, x0, y0 + pf_t + 0.15, y1 - pf_t - 0.15, zf - 0.18, zf + 0.12, mats["stone_light"], 3.0)
                mb_solid.add_box_bounds(x0 - pf_d * 0.58, x0 - pf_d * 0.48, y0 + pf_t + 0.25, y1 - pf_t - 0.25, zf + 0.12, zf + 1.05, mats["metal_dark"], 2.0)
                # Subtle glowing warm ceiling light strip inside corridor (shines softly at sunset/dusk!)
                mb_solid.add_box_bounds(x0 - pf_d * 0.44, x0 - pf_d * 0.28, cy - 2.6, cy + 2.6, zf - 0.24, zf - 0.18, mats["lamp_glow"], 1.5)
            # Ground-floor entry steps & recessed glass double doors inside West portal
            mb_solid.add_box_bounds(x0 - 2.0, x0, cy - 2.2, cy + 2.2, cz, cz + 0.18, mats["stone_light"], 2.0)
            mb_solid.add_box_bounds(x0 - 1.3, x0, cy - 1.8, cy + 1.8, cz + 0.18, cz + 0.36, mats["stone_light"], 2.0)
            # Vertical accent window slits on red-brick portal flank walls (matches teaching_wings_pond_day.jpg!)
            for f in range(1, floors - 1):
                zf = cz + f * fh + 1.35
                mb_solid.add_box_bounds(x0 - pf_d * 0.62, x0 - pf_d * 0.22, y0 - 0.28, y0 - 0.20, zf, zf + 0.85, mats["glass_blue"], 1.5)
            # Recessed west wall glazing strips
            for f in range(floors):
                zf = cz + f * fh
                _add_recessed_window_x(mb_solid, x0, cy - 2.6, zf + sill_off, 2.5, win_h + 0.2, -1, mats)
                _add_recessed_window_x(mb_solid, x0, cy + 2.6, zf + sill_off, 2.5, win_h + 0.2, -1, mats)
            # Top pergola louver slats inside upper portal frame (images (1).jpg!)
            for k in range(5):
                xk = x0 - pf_d + 0.45 + k * 0.55
                mb_solid.add_box_bounds(xk, xk + 0.16, y0 + pf_t + 0.15, y1 - pf_t - 0.15, cz + pf_h - 1.0, cz + pf_h - 0.72, mats["metal_white"], 2.0)
            # Crisp vertical blue metallic building plaque on west portal pier (麓辩楼 / 麓学楼 / 麓问楼)
            vsign = cfg.get("verticalSign")
            if vsign and vsign in mats:
                mb_solid.add_textured_panel_y(x0 - pf_d + 0.25, x0 - pf_d + 1.55, y0 - 0.28, cz + pf_h - 4.9, cz + pf_h - 1.15, mats[vsign], facing="-Y")
                mb_solid.add_textured_panel_x(x0 - pf_d - 0.04, y0 - 0.12, y0 + pf_t - 0.12, cz + pf_h - 4.9, cz + pf_h - 1.15, mats[vsign], facing="-X")

    # Iconic B6 South-West projecting white stone frame + deep blue curtain-wall glass cube!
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

        # Dark blue reflective glass curtain box with glowing interior classroom ceiling strips (exact 1:1 floor scale!)
        mb_solid.add_box_bounds(gx0 + 0.45, gx1 - 0.25, gy0 + 0.35, gy1 - 0.25, cz + 0.35, cz + ch - 0.55, mats["curtain_b6"], 14.8)
        # Crisp white stone wraparound architectural frame (west, top, bottom overhang canopy!)
        mb_solid.add_box_bounds(gx0, gx0 + 0.65, gy0 - 0.25, gy1 + 0.25, cz + 2.6, cz + ch + 0.4, mats["stone_light"], 3.5)
        mb_solid.add_box_bounds(gx0, gx1 + 0.2, gy0 - 0.25, gy1 + 0.25, cz + ch - 0.65, cz + ch + 0.4, mats["stone_light"], 3.5)
        # South protruding white entrance canopy (seen in main_gate_dusk.jpg & main_gate_day.jpg!)
        mb_solid.add_box_bounds(gx0 - 0.8, gx1 + 0.2, gy0 - 1.6, gy1 + 0.1, cz + 3.2, cz + 3.85, mats["stone_light"], 3.0)
        # White vertically fluted solid west feature wall section (matching supp_14.png!) — clean proud of brick corner
        mb_solid.add_box_bounds(gx0 - 0.18, gx0 + 0.72, gy0 + cd * 0.40, gy1 + 0.25, cz + 0.35, cz + ch + 0.4, mats["stone_fluted"], 4.0)
        # Two small white AC outdoor condenser units on B6 cantilevered white canopy ledge (supp_14.png!)
        for ay_ac in (gy0 + cd * 0.48, gy0 + cd * 0.66):
            mb_solid.add_box((gx0 - 0.42, ay_ac, cz + 4.22), (0.46, 0.78, 0.66), mats["stone_light"], 1.5)
            mb_solid.add_box((gx0 - 0.66, ay_ac, cz + 4.22), (0.04, 0.52, 0.48), mats["metal_dark"], 1.0)
        # Clean south-west masonry base plinth under white glass box (no stray brick protrusion)
        mb_solid.add_box_bounds(gx0 - 0.05, gx1 + 0.25, gy0 - 0.1, gy1 + 0.15, cz - 0.35, cz + 0.35, mats["concrete_dark"], 3.0)

        # Curtain wall vertical & horizontal dark aluminum mullions on South & West exposed faces
        for ix in range(6):
            xm = gx0 + 0.8 + ix * ((gx1 - gx0 - 1.1) / 5.0)
            mb_solid.add_box_bounds(xm - 0.055, xm + 0.055, gy0 + 0.24, gy0 + 0.40, cz + 0.35, cz + ch - 0.65, mats["metal_dark"], 1.5)
        for iz in range(1, 5):
            zm = cz + iz * (ch / 4.2)
            mb_solid.add_box_bounds(gx0 + 0.65, gx1 - 0.15, gy0 + 0.24, gy0 + 0.40, zm - 0.06, zm + 0.06, mats["metal_dark"], 1.5)
        for iy in range(4):
            ym = gy0 + 0.5 + iy * ((cd * 0.42 - 0.6) / 3.0)
            mb_solid.add_box_bounds(gx0 + 0.36, gx0 + 0.52, ym - 0.055, ym + 0.055, cz + 0.35, cz + ch - 0.65, mats["metal_dark"], 1.5)
        # Louver skylight fins recessed cleanly behind the white roof parapet (no overhang onto brick front)
        if gc.get("louverRoof"):
            for k in range(5):
                xk = gx1 + 0.5 + k * 0.85
                mb_solid.add_box_bounds(xk, xk + 0.18, gy0 + 2.8, gy1 - 0.6, cz + total_h - 0.15, cz + total_h + 0.35, mats["metal_white"], 2.0)

    # Entrance canopies on South / West ground floor with concrete steps & double glass doors
    if cfg.get("entranceSouth"):
        ex = cx + (10.0 if cfg.get("glassCubeWest") else 0.0)
        mb_solid.add_box_bounds(ex - 4.4, ex + 4.4, y0 - 2.4, y0, cz, cz + 0.18, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 4.0, ex + 4.0, y0 - 1.8, y0, cz + 0.18, cz + 0.35, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 4.2, ex + 4.2, y0 - 2.2, y0, cz + 3.4, cz + 3.78, mats["stone_light"], 3.0)
        mb_solid.add_box_bounds(ex - 3.9, ex - 3.55, y0 - 2.0, y0 - 1.65, cz + 0.35, cz + 3.4, mats["metal_dark"], 2.0)
        mb_solid.add_box_bounds(ex + 3.55, ex + 3.9, y0 - 2.0, y0 - 1.65, cz + 0.35, cz + 3.4, mats["metal_dark"], 2.0)
        mb_solid.add_box_bounds(ex - 2.4, ex + 2.4, y0 - 0.08, y0 + 0.02, cz + 0.35, cz + 3.2, mats["glass_blue"], 2.5)
        mb_solid.add_box_bounds(ex - 0.05, ex + 0.05, y0 - 0.10, y0 + 0.03, cz + 0.35, cz + 3.2, mats["metal_dark"], 1.0)
        mb_solid.add_box_bounds(ex - 1.6, ex + 1.6, y0 - 1.4, y0 - 0.8, cz + 3.34, cz + 3.40, mats["lamp_glow"], 1.0)

    # Roof parapets & mechanical boxes
    _add_rooftop_details(mb_solid, x0, x1, y0, y1, cz + total_h, parapet_h, wall_mat, mats)

    return [mb_solid.build()]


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
        # Protective dark metal railing flanking the staircase opening on terrace rim
        mb.add_box_bounds(tx0 + 0.4, cx - 5.2, ty0 + 0.04, ty0 + 0.12, terrace_h + 0.14, terrace_h + 1.10, mats["metal_dark"], 2.0)
        mb.add_box_bounds(cx + 5.2, tx1 - 0.4, ty0 + 0.04, ty0 + 0.12, terrace_h + 0.14, terrace_h + 1.10, mats["metal_dark"], 2.0)
        # Wide central concrete access staircase (5 crisp steps rising smoothly from z=0 to terrace_h!)
        n_steps = 5
        step_d = 0.46
        step_h = terrace_h / n_steps
        for s in range(n_steps):
            sy_a = ty0 - (n_steps - s) * step_d
            sy_b = ty0 + 0.02
            mb.add_box_bounds(cx - 4.8, cx + 4.8, sy_a, sy_b, 0.0, (s + 1) * step_h, mats["stone_light"], 3.0)
        # Flanking sloped concrete ADA ramp on east side of stairs
        ramp_prof = [(cx + 5.2, 0.0), (cx + 12.2, 0.0), (cx + 12.2, terrace_h), (cx + 5.2, 0.0)]
        mb.add_prism_y(ramp_prof, ty0 - 2.3, ty0, mats["paving_courtyard"], tile_size=3.0)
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

    # Recessed cream/warm-beige upper colonnade window bands on South facade (matches field_view_north_buildings.webp!)
    for (sx0, sx1, sz0, sz1) in [
        (x0 + 4.0, x0 + 18.0, cz + 5.2, cz + 8.6),
        (x0 + 26.0, x0 + 48.0, cz + 5.0, cz + 8.2),
        (x0 + 53.0, x1 - 4.0, cz + 4.8, cz + 8.0),
    ]:
        mb.add_box_bounds(sx0, sx1, y0 - 0.18, y0 + 0.12, sz0, sz1, mats["stone_warm"], 3.5)
        span = sx1 - sx0
        cols = max(2, int(span / 3.4))
        for k in range(cols):
            xc = sx0 + (k + 0.5) * (span / cols)
            _add_recessed_window_y(mb, xc, y0 - 0.18, sz0 + 0.65, 2.2, 1.9, -1, mats)

    # Ground-floor glazed entrance arcade along South face (facing football field!)
    for i in range(12):
        xc = x0 + 4.5 + i * ((w - 9.0) / 11.0)
        _add_recessed_window_y(mb, xc, y0, cz + 0.8, 3.0, 2.8, -1, mats)
    # Long entrance awning + architectural vertical louver fins on upper beige colonnade (field_view_north_buildings.webp)
    mb.add_box_bounds(x0 + 14.0, x0 + 52.0, y0 - 1.9, y0, cz + 3.85, cz + 4.2, mats["metal_dark"], 3.0)
    for fx_l in (x0 + 20.5, x0 + 22.0, x0 + 23.5, x0 + 50.0, x0 + 51.4):
        mb.add_box_bounds(fx_l - 0.09, fx_l + 0.09, y0 - 0.45, y0, cz + 4.3, cz + 8.9, mats["wood_trim"], 2.0)
    # Exterior brick terrace ramp on South-West corner
    mb.add_box_bounds(x0 + 2.0, x0 + 13.5, y0 - 2.6, y0, cz, cz + 0.45, mats["stone_light"], 3.0)
    mb.add_box_bounds(x0 + 2.0, x0 + 13.5, y0 - 2.6, y0 - 2.48, cz + 0.45, cz + 1.4, mats["metal_dark"], 2.0)
    # Rooftop ventilation skylights along NW complex ridge
    for kx in (x0 + 16.0, x0 + 34.0, x0 + 52.0):
        mb.add_box((kx, cy, cz + 12.6), (6.0, 4.2, 1.3), mats["glass_blue"], 3.0)
        mb.add_box((kx, cy, cz + 13.3), (6.4, 4.6, 0.22), mats["metal_dark"], 2.0)

    # North flank windows
    for i in range(10):
        xc = x0 + 6.0 + i * ((w - 12.0) / 9.0)
        _add_recessed_window_y(mb, xc, y1, cz + 5.4, 2.6, 2.0, +1, mats)
        _add_recessed_window_y(mb, xc, y1, cz + 1.0, 2.6, 2.2, +1, mats)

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
    # Stone cornice + dark sloped low roof
    mb.add_box_bounds(x0 - 0.35, x1 + 0.35, y0 - 0.35, y1 + 0.35, cz + h, cz + h + 0.5, mats["stone_light"], 3.5)
    mb.add_box_bounds(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, cz + h + 0.5, cz + h + 1.15, mats["roof_dark"], 6.0)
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
