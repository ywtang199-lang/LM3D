"""Photo-accurate 3D walkable campus interiors: 报告厅, 一楼食堂, 二楼体育馆, 学生寝室."""
from __future__ import annotations

import math
from typing import Any
import bpy
from .common import MeshBuilder, get_or_create_collection
from .asset_library import AssetLibrary


def _build_auditorium(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """艺术馆·报告厅 (1F-2F double-height auditorium) matching ff3fddef & f3c4d9af."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_AUD_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_AUD_DECOR", col, mat_list)

    # Front flat orchestra zone & elevated birch wood stage (+Y north end)
    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.12, oz, mats["int_aud_floor"], 4.0)
    # Walls & acoustic pilasters
    t = 0.25
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    # Subtle vertical acoustic panel ribs & warm LED upper wall cove strips!
    for py in range(-10, 12, 3):
        for sx in (-w * 0.5 + 0.06, w * 0.5 - 0.06):
            mb_d.add_box((sx + ox, oy + py, oz + h * 0.5), (0.09, 0.28, h - 0.8), mats["stone_light"], 2.0)
    mb_d.add_box((ox - w * 0.5 + 0.14, oy, oz + h - 0.85), (0.14, d - 1.2, 0.10), mats["int_led_panel"], 2.0)
    mb_d.add_box((ox + w * 0.5 - 0.14, oy, oz + h - 0.85), (0.14, d - 1.2, 0.10), mats["int_led_panel"], 2.0)

    # Stepped angled white acoustic ceiling baffles + recessed circular LED downlights (ff3fddef!)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.25, mats["int_wall_white"], 5.0)
    for k in range(5):
        by = oy - 9.0 + k * 4.5
        bz = oz + h - 0.55 - (0.35 if k % 2 == 0 else 0.0)
        mb_d.add_box((ox, by, bz), (w - 0.6, 3.4, 0.22), mats["int_wall_white"], 4.0, rot_x=0.06)
        for lx in (-6.8, -3.4, 0.0, 3.4, 6.8):
            mb_d.add_cylinder((ox + lx, by, bz - 0.13), 0.16, 0.16, 0.04, 8, mats["int_led_panel"])

    # Stage (+Y north end): birch wood stage, blue-grey apron, LED backdrop screen, pleated red velvet curtains!
    st_y0, st_y1, st_z = oy + 5.8, oy + d * 0.5, oz + 0.92
    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, st_y0, st_y1, oz, st_z, mats["int_pine_wood"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, st_y0 - 0.06, st_y0 + 0.02, oz, st_z, mats["int_aud_floor"], 3.0)
    # Huge glowing LED screen displaying real school banner "鹿鸣合唱团" (f3c4d9af!)
    mb_d.add_textured_panel_y(ox - 6.6, ox + 6.6, st_y1 - 0.65, st_z + 0.38, st_z + 6.45, mats["int_aud_led"], facing="-Y")
    # Rich pleated deep-crimson velvet stage curtains flanking screen + top valance
    for cx_c in (ox - 8.2, ox + 8.2):
        mb_d.add_textured_panel_y(cx_c - 1.75, cx_c + 1.75, st_y1 - 0.85, st_z, st_z + 7.2, mats["int_stage_curtain"], facing="-Y")
        mb_d.add_box((cx_c, st_y0 + 1.4, st_z + 3.6), (3.4, 0.25, 7.2), mats["int_stage_curtain"], 3.0)
    mb_d.add_box((ox, st_y0 + 1.35, st_z + 7.05), (w - 0.4, 0.32, 1.05), mats["int_stage_curtain"], 3.5)
    # Detailed upright black piano + bench on left side of stage + 3-tier choir risers.
    # V2: beveled piano master (52 white + 36 ebony keys, score desk, 3 brass pedals) or
    # custom override slot `piano` at (ox-5.2, st_y0+2.2, st_z), keyboard facing -Y (south).
    px, py = ox - 5.2, st_y0 + 2.2
    piano_placed = None
    if asset_lib is not None:
        if asset_lib.has_valid_custom_slot("piano"):
            piano_placed = asset_lib.place_custom_slot("piano", (px, py, st_z), 0.0, 1.0, col)
        if piano_placed is None:
            piano_placed = asset_lib.place_prop(
                "piano", (px, py, st_z), col, yaw=0.0, tag="DECOR", group=False, name="DECOR_PIANO_STAGE"
            )
    if piano_placed is None:
        mb_d.add_box((px, py, st_z + 0.64), (1.58, 0.58, 1.28), mats["metal_dark"], 1.5)
        mb_d.add_box((px, py - 0.32, st_z + 0.94), (1.54, 0.08, 0.56), mats["couplet_black"], 1.2)
        # Glossy white/black keyboard bed + brass foot pedals + angled sheet-music stand
        mb_d.add_box((px, py - 0.38, st_z + 0.72), (1.50, 0.28, 0.09), mats["metal_dark"], 1.0)
        mb_d.add_box((px, py - 0.40, st_z + 0.765), (1.38, 0.22, 0.03), mats["metal_white"], 1.0)
        for kb_x in (-0.54, -0.34, -0.08, 0.12, 0.36, 0.54):
            mb_d.add_box((px + kb_x, py - 0.35, st_z + 0.785), (0.09, 0.10, 0.025), mats["couplet_black"], 1.0)
        mb_d.add_box((px, py - 0.28, st_z + 1.12), (0.68, 0.04, 0.26), mats["metal_white"], 1.0, rot_x=-0.22)
        for pd_x in (-0.12, 0.0, 0.12):
            mb_d.add_box((px + pd_x, py - 0.30, st_z + 0.07), (0.04, 0.12, 0.04), mats["int_brass"], 1.0)
    # Piano bench preserved at (px, py-0.80, st_z+0.44)
    mb_d.add_box((px, py - 0.80, st_z + 0.44), (0.88, 0.38, 0.07), mats["metal_dark"], 1.0)
    for bl_x in (-0.36, 0.36):
        mb_d.add_box((px + bl_x, py - 0.80, st_z + 0.22), (0.06, 0.30, 0.42), mats["metal_dark"], 1.0)
    for r_i in range(3):
        mb_d.add_box((ox + 0.4, st_y0 + 4.4 + r_i * 0.72, st_z + 0.14 + r_i * 0.24), (8.2, 0.66, 0.28 + r_i * 0.24), mats["int_pine_wood"], 2.5)
    # Stage apron floor monitor speakers + wooden podium lectern & mic stand on stage right!
    for mx_s in (-4.8, -1.6, 1.6, 4.8):
        mb_d.add_box((ox + mx_s, st_y0 + 0.35, st_z + 0.16), (0.62, 0.42, 0.30), mats["metal_dark"], 1.0)
    mb_d.add_box((ox + 5.4, st_y0 + 1.45, st_z + 0.58), (0.68, 0.48, 1.12), mats["int_pine_wood"], 1.5)
    mb_d.add_box((ox + 5.4, st_y0 + 1.42, st_z + 1.16), (0.76, 0.56, 0.08), mats["wood_trim"], 1.5, rot_x=0.18)
    mb_d.add_cylinder((ox + 5.4, st_y0 + 1.28, st_z + 1.32), 0.015, 0.01, 0.32, 6, mats["metal_dark"], rot_x=0.32)
    # Warm golden vertical stage-side sconces + brushed-brass central aisle handrail
    n_rows = 9
    for sx_s in (-w * 0.5 + 0.18, w * 0.5 - 0.18):
        for sy_s in (oy + 5.2, oy + 0.8, oy - 3.6):
            mb_d.add_box((ox + sx_s, sy_s, oz + 3.4), (0.12, 0.14, 0.92), mats["int_brass"], 1.0)
            mb_d.add_box((ox + sx_s, sy_s, oz + 3.4), (0.14, 0.08, 0.72), mats["int_led_panel"], 1.0)
    for r_i in range(n_rows - 1):
        ya = oy + 1.4 - r_i * 1.32
        za = oz + r_i * 0.34 + 0.92
        mb_d.add_cylinder((ox, ya, za - 0.46), 0.025, 0.025, 0.92, 6, mats["int_brass"])
        mb_d.add_box((ox, ya - 0.66, za + 0.17), (0.04, 1.36, 0.04), mats["int_brass"], 1.0, rot_x=-0.25)

    # Front-row VIP long tables draped in lush crimson velvet skirts (ff3fddef!)
    for tx_v in (-4.2, 4.2):
        mb_d.add_box((ox + tx_v, oy + 3.2, oz + 0.40), (6.4, 0.82, 0.78), mats["int_velvet_red"], 2.0)
        mb_d.add_box((ox + tx_v, oy + 3.2, oz + 0.80), (6.44, 0.86, 0.04), mats["metal_white"], 2.0)
        for np_x in (-2.2, -0.75, 0.75, 2.2):
            mb_d.add_box((ox + tx_v + np_x, oy + 3.38, oz + 0.87), (0.34, 0.12, 0.12), mats["metal_white"], 1.0, rot_x=-0.3)

    # Stepped blue-grey carpeted auditorium rows sloping up from front (y=+1.2) to rear 2F (y=-10.2)!
    for r in range(n_rows):
        ry = oy + 1.4 - r * 1.32
        rz = oz + r * 0.34
        mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, ry - 0.68, ry + 0.66, oz, rz, mats["int_aud_floor"], 3.5)
        for side_x in range(-6, 7):
            if side_x == 0:
                continue  # crisp central aisle
            cx_s = ox + side_x * 1.15
            # Sculpted white-backed seat with navy cushion & school-crest white headrest cover!
            mb_d.add_box((cx_s, ry, rz + 0.42), (0.48, 0.46, 0.09), mats["navy_accent"], 1.0)
            mb_d.add_box((cx_s, ry - 0.21, rz + 0.68), (0.46, 0.08, 0.48), mats["metal_white"], 1.0)
            mb_d.add_box((cx_s, ry - 0.21, rz + 0.93), (0.48, 0.09, 0.05), mats["navy_accent"], 1.0)
            mb_d.add_textured_panel_y(cx_s - 0.20, cx_s + 0.20, ry - 0.16, rz + 0.70, rz + 0.90, mats["int_chair_cover"], facing="+Y")
            mb_d.add_box((cx_s - 0.26, ry - 0.04, rz + 0.55), (0.05, 0.40, 0.05), mats["metal_dark"], 1.0)

    # Floating rear 2F projection/control booth window (ff3fddef upper-left!)
    mb_d.add_box((ox - 3.6, oy - d * 0.5 + 1.25, oz + 5.75), (6.4, 2.3, 2.3), mats["int_wall_white"], 3.0)
    mb_d.add_box((ox - 3.6, oy - d * 0.5 + 2.41, oz + 5.95), (3.8, 0.08, 1.15), mats["glass_blue"], 2.0)
    for mx_b in (-5.5, -3.6, -1.7):
        mb_d.add_box((ox + mx_b, oy - d * 0.5 + 2.44, oz + 5.95), (0.08, 0.10, 1.18), mats["metal_dark"], 1.0)
    mb_d.add_box((ox - 3.6, oy - d * 0.5 + 2.44, oz + 5.36), (3.92, 0.12, 0.08), mats["metal_dark"], 1.0)
    mb_d.add_box((ox - 3.6, oy - d * 0.5 + 2.44, oz + 6.54), (3.92, 0.12, 0.08), mats["metal_dark"], 1.0)
    # Wall-mounted black PA speakers + glowing green EXIT signs mounted cleanly on actual side walls (off curtains!)
    for sx_p in (-w * 0.5 + 0.28, w * 0.5 - 0.28):
        for sy_p in (oy + 3.0, oy - 3.8):
            mb_d.add_box((ox + sx_p, sy_p, oz + 5.2), (0.36, 0.42, 0.68), mats["metal_dark"], 1.0)
    for ex_x in (ox - w * 0.5 + 0.09, ox + w * 0.5 - 0.09):
        mb_d.add_box((ex_x, oy + 4.4, oz + 2.95), (0.08, 0.52, 0.24), mats["int_exit_green"], 1.0)

    return [mb_g.build(), mb_d.build()]


def _build_canteen(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """体育馆·食堂 一楼学生餐厅 matching 08eecefe."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_CANTEEN_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_CANTEEN_DECOR", col, mat_list)

    # Glossy light-grey tiled floor + bright white grid LED ceiling
    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.1, oz, mats["int_tile_floor"], 2.4)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.2, mats["int_ceiling_grid"], 3.2)
    # Walls (large dark-framed daylight windows on north & east walls!)
    t = 0.24
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 4.0)
    # Bright sunlit sky-blue exterior windows along North (+Y) & East (+X) walls + full dark frames!
    for wx in range(-9, 12, 4):
        mb_d.add_box((ox + wx, oy + d * 0.5 - 0.05, oz + 2.35), (2.92, 0.06, 2.3), mats["int_daylight_win"], 2.0)
        mb_d.add_box((ox + wx, oy + d * 0.5 - 0.08, oz + 1.18), (3.08, 0.12, 0.09), mats["metal_dark"], 1.0)
        mb_d.add_box((ox + wx, oy + d * 0.5 - 0.08, oz + 3.52), (3.08, 0.12, 0.09), mats["metal_dark"], 1.0)
        for mx_w in (-1.48, 0.0, 1.48):
            mb_d.add_box((ox + wx + mx_w, oy + d * 0.5 - 0.08, oz + 2.35), (0.08, 0.10, 2.36), mats["metal_dark"], 1.0)
    for wy in range(-6, 9, 5):
        mb_d.add_box((ox + w * 0.5 - 0.05, oy + wy, oz + 2.35), (0.06, 3.6, 2.3), mats["int_daylight_win"], 2.0)
    mb_d.add_box((ox + 1.0, oy + d * 0.5 - 0.18, oz + 3.85), (1.45, 0.30, 0.42), mats["metal_white"], 1.5)
    # Green EXIT sign mounted cleanly ABOVE window lintel line (no overlap on glass pane!)
    mb_d.add_box((ox - 3.0, oy + d * 0.5 - 0.10, oz + 3.82), (0.52, 0.08, 0.24), mats["int_exit_green"], 1.0)

    # Structural white columns fitted with detailed industrial wall fans (dual concentric rings + pitched blades!)
    for cx_p in (ox - 5.2, ox + 3.8):
        for cy_p in (oy - 4.2, oy + 3.4):
            mb_d.add_box((cx_p, cy_p, oz + h * 0.5), (0.68, 0.68, h), mats["int_wall_white"], 2.5)
            mb_d.add_box((cx_p + 0.38, cy_p, oz + 2.65), (0.18, 0.10, 0.20), mats["metal_dark"], 1.0)
            mb_d.add_cylinder((cx_p + 0.47, cy_p, oz + 2.65), 0.34, 0.34, 0.04, 16, mats["metal_dark"], rot_y=math.pi * 0.5, cap_ends=False)
            mb_d.add_cylinder((cx_p + 0.47, cy_p, oz + 2.65), 0.21, 0.21, 0.03, 14, mats["metal_dark"], rot_y=math.pi * 0.5, cap_ends=False)
            mb_d.add_cylinder((cx_p + 0.45, cy_p, oz + 2.65), 0.075, 0.075, 0.10, 10, mats["metal_dark"], rot_y=math.pi * 0.5)
            for fa in (0.25, 1.82, 3.39, 4.96):
                mb_d.add_box((cx_p + 0.48, cy_p + math.cos(fa) * 0.17, oz + 2.65 + math.sin(fa) * 0.17), (0.025, 0.22, 0.10), mats["apron_blue"], 1.0, rot_x=fa + 0.35)

    # Left (West) stainless-steel serving counter + kitchen backsplash + glass sneeze guard + 6 glowing red LED menu boards!
    sx_c = ox - w * 0.5 + 2.9
    mb_d.add_box((sx_c - 1.6, oy, oz + 1.8), (0.14, d - 2.6, 3.6), mats["int_wall_white"], 3.0)
    mb_d.add_box((sx_c, oy, oz + 0.48), (1.15, d - 2.6, 0.96), mats["int_steel"], 3.0)
    mb_d.add_box((sx_c + 0.52, oy, oz + 1.68), (0.05, d - 2.6, 1.48), mats["glass_rail"], 3.0)
    for div_y in range(-9, 10, 3):
        mb_d.add_box((sx_c + 0.52, oy + div_y, oz + 1.68), (0.06, 0.05, 1.48), mats["int_steel"], 1.0)
    mb_d.add_textured_panel_x(sx_c + 0.56, oy - 9.2, oy + 9.2, oz + 2.65, oz + 3.88, mats["int_canteen_menu"], facing="+X")
    # Self-service soup bowl table in foreground left with neat arrays of shiny stainless-steel bowls!
    mb_d.add_box((ox - 7.2, oy - 4.8, oz + 0.42), (1.1, 3.6, 0.84), mats["int_pine_wood"], 2.0)
    for bi in range(4):
        for bj in range(10):
            mb_d.add_cylinder((ox - 7.58 + bi * 0.25, oy - 6.3 + bj * 0.33, oz + 0.89), 0.085, 0.055, 0.08, 8, mats["int_steel"])

    # Orderly rows of communal student dining tables + attached steel bench stools + trays & napkin holders!
    for ti, tx_d in enumerate((ox - 1.2, ox + 3.6, ox + 8.4)):
        for tj, ty_d in enumerate((oy - 6.8, oy - 2.8, oy + 1.2, oy + 5.2)):
            mb_d.add_box((tx_d, ty_d, oz + 0.74), (3.4, 0.82, 0.06), mats["int_wall_white"], 2.0)
            mb_d.add_box((tx_d, ty_d, oz + 0.36), (3.0, 0.14, 0.70), mats["int_steel"], 2.0)
            # Subtle napkin box & meal tray accent
            mb_d.add_box((tx_d, ty_d, oz + 0.82), (0.18, 0.14, 0.12), mats["apron_blue"] if (ti + tj) % 2 == 0 else mats["bin_green"], 1.0)
            if (ti + tj) % 3 == 0:
                mb_d.add_box((tx_d - 0.85, ty_d + 0.18, oz + 0.785), (0.42, 0.30, 0.03), mats["int_steel"], 1.0)
            for sy_b in (-0.64, 0.64):
                mb_d.add_box((tx_d, ty_d + sy_b, oz + 0.44), (3.2, 0.32, 0.05), mats["int_steel"], 2.0)
                mb_d.add_box((tx_d - 1.2, ty_d + sy_b, oz + 0.22), (0.08, 0.28, 0.44), mats["metal_dark"], 1.0)
                mb_d.add_box((tx_d + 1.2, ty_d + sy_b, oz + 0.22), (0.08, 0.28, 0.44), mats["metal_dark"], 1.0)

    return [mb_g.build(), mb_d.build()]


def _build_gym(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """体育馆·食堂 二楼室内体育馆 matching d3dc41d6 & 0c0f8c6a."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_GYM_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_GYM_DECOR", col, mat_list)

    # Gleaming pale honey-maple basketball court with crisp royal-blue markings!
    mb_g.add_textured_quad_z(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, mats["int_gym_floor"])
    # Acoustic wood-slat vertical ribbed walls around arena (0c0f8c6a!)
    t = 0.26
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_acoustic_slat"], 4.0)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_acoustic_slat"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_acoustic_slat"], 4.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_acoustic_slat"], 4.0)
    # Ceiling + steel roof trusses + bright high-bay LED gym lights
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.3, mats["int_wall_white"], 6.0)
    for ty_tr in range(-8, 10, 4):
        mb_d.add_box((ox, oy + ty_tr, oz + h - 0.55), (w - 0.4, 0.26, 0.55), mats["metal_white"], 4.0)
        for lx_g in (-8.5, 0.0, 8.5):
            mb_d.add_box((ox + lx_g, oy + ty_tr, oz + h - 0.90), (1.35, 0.62, 0.12), mats["int_led_panel"], 2.0)

    # Signature bold red slogan "更快 更高 更强" along the North (+Y) mezzanine fascia + upper glass balustrade walkway (0c0f8c6a!)
    mb_d.add_textured_panel_y(ox - 12.2, ox + 12.2, oy + d * 0.5 - 0.14, oz + 3.45, oz + 5.75, mats["int_gym_slogan"], facing="-Y")
    # 2F mezzanine walkway glass guardrail + steel stanchions + double white service doors + LED scoreboard
    mb_d.add_box((ox, oy + d * 0.5 - 0.42, oz + 6.45), (w - 1.2, 0.06, 1.15), mats["glass_rail"], 4.0)
    mb_d.add_box((ox, oy + d * 0.5 - 0.42, oz + 7.05), (w - 1.2, 0.10, 0.08), mats["int_steel"], 3.0)
    for st_x in range(-12, 14, 2):
        mb_d.add_box((ox + st_x, oy + d * 0.5 - 0.42, oz + 6.42), (0.06, 0.06, 1.22), mats["int_steel"], 1.0)
    # Compact digital scoreboard mounted right of upper mezzanine doors (clean geometric score segments!)
    mb_d.add_box((ox + 8.6, oy + d * 0.5 - 0.16, oz + 7.95), (3.4, 0.16, 1.45), mats["metal_dark"], 1.5)
    mb_d.add_box((ox + 7.55, oy + d * 0.5 - 0.25, oz + 7.98), (0.78, 0.04, 0.62), mats["rim_orange"], 1.0)
    mb_d.add_box((ox + 9.65, oy + d * 0.5 - 0.25, oz + 7.98), (0.78, 0.04, 0.62), mats["apron_blue"], 1.0)
    mb_d.add_box((ox + 8.60, oy + d * 0.5 - 0.25, oz + 8.28), (0.52, 0.04, 0.24), mats["int_led_panel"], 1.0)
    mb_d.add_box((ox + 8.60, oy + d * 0.5 - 0.25, oz + 7.62), (0.12, 0.04, 0.12), mats["int_led_panel"], 1.0)
    for dx_d in (-2.2, 2.2):
        mb_d.add_box((ox + dx_d, oy + d * 0.5 - 0.08, oz + 7.05), (1.55, 0.08, 2.3), mats["metal_white"], 2.0)
        mb_d.add_box((ox + dx_d, oy + d * 0.5 - 0.13, oz + 7.55), (0.35, 0.04, 0.42), mats["glass_blue"], 1.0)

    # Retractable bright royal-blue 3-tier bleachers against the North wall flanking center passage (0c0f8c6a!)
    for side_b in (-1, 1):
        bx_c = ox + side_b * 8.2
        for tier in range(4):
            mb_d.add_box((bx_c, oy + d * 0.5 - 2.1 + tier * 0.52, oz + 0.24 + tier * 0.36), (8.4, 0.48, 0.48), mats["bleacher_blue"], 2.5)
    # Two southern lion-dance mascots flanking the north bleachers: custom override slot `lion`
    # (2 linked instances at (ox±4.4, oy+d/2-2.8, oz) facing -Y); legacy mascots remain as fallback.
    for lx_m, lmat in [(ox - 4.4, mats["int_velvet_red"]), (ox + 4.4, mats["bleacher_blue"])]:
        lion_pos = (lx_m, oy + d * 0.5 - 2.8, oz)
        lion_placed = None
        if asset_lib is not None:
            lion_placed = asset_lib.place_custom_slot("lion", lion_pos, 0.0, 1.0, col)
        if lion_placed is not None:
            continue
        mb_d.add_cylinder((lx_m, oy + d * 0.5 - 2.8, oz + 0.72), 0.48, 0.28, 1.38, 10, lmat)
        mb_d.add_cylinder((lx_m, oy + d * 0.5 - 2.8, oz + 0.12), 0.50, 0.48, 0.22, 10, mats["blossom_gold"])
        mb_d.add_icosphere((lx_m, oy + d * 0.5 - 2.8, oz + 1.62), (0.46, 0.46, 0.42), 1, lmat, smooth=True)
        mb_d.add_icosphere((lx_m, oy + d * 0.5 - 3.16, oz + 1.60), (0.34, 0.18, 0.26), 1, mats["metal_white"], smooth=True)
        for ex_o in (-0.16, 0.16):
            mb_d.add_icosphere((lx_m + ex_o, oy + d * 0.5 - 3.24, oz + 1.72), (0.08, 0.08, 0.08), 1, mats["blossom_gold"], smooth=True)
            mb_d.add_icosphere((lx_m + ex_o, oy + d * 0.5 - 3.30, oz + 1.72), (0.04, 0.04, 0.04), 1, mats["couplet_black"], smooth=True)
            # Rounded gold-trimmed lion ears & festive forehead tuft
            mb_d.add_icosphere((lx_m + ex_o * 2.1, oy + d * 0.5 - 2.92, oz + 2.02), (0.11, 0.08, 0.13), 1, mats["blossom_gold"], smooth=True)
        mb_d.add_icosphere((lx_m, oy + d * 0.5 - 3.10, oz + 1.98), (0.14, 0.10, 0.10), 1, mats["blossom_gold"], smooth=True)

    # Wall-mounted glass basketball hoops at East & West ends + framed tall windows with sky-blue roller shades (d3dc41d6!)
    for side_h in (-1, 1):
        hx_w = ox + side_h * (w * 0.5 - 1.5)
        mb_d.add_box((ox + side_h * (w * 0.5 - 0.75), oy, oz + 3.4), (1.45, 0.24, 0.22), mats["metal_white"], 2.0)
        mb_d.add_box((hx_w, oy, oz + 3.45), (0.06, 1.84, 1.08), mats["glass_rail"], 2.0)
        mb_d.add_box((hx_w - side_h * 0.28, oy, oz + 3.05), (0.48, 0.48, 0.06), mats["rim_orange"], 1.0)
        # Tall narrow sunlit windows framed cleanly in dark aluminum mullions with sky-blue roller shades (d3dc41d6!)
        for wy_w in (-7.2, -3.6, 3.6, 7.2):
            wx_f = ox + side_h * (w * 0.5 - 0.05)
            mb_d.add_box((wx_f, oy + wy_w, oz + 3.2), (0.06, 1.35, 3.8), mats["int_daylight_win"], 2.0)
            mb_d.add_box((wx_f, oy + wy_w, oz + 4.45), (0.07, 1.40, 1.15), mats["apron_blue"], 1.5)
            for fm_y in (-0.70, 0.70):
                mb_d.add_box((wx_f, oy + wy_w + fm_y, oz + 3.2), (0.12, 0.08, 3.92), mats["metal_dark"], 1.0)
            for fm_z in (1.28, 3.88, 5.12):
                mb_d.add_box((wx_f, oy + wy_w, oz + fm_z), (0.12, 1.48, 0.08), mats["metal_dark"], 1.0)
    # Large dark LED stage display wall on West (-X) end (d3dc41d6!)
    mb_d.add_box((ox - w * 0.5 + 0.12, oy - 7.6, oz + 3.6), (0.14, 5.4, 5.2), mats["metal_dark"], 3.0)

    return [mb_g.build(), mb_d.build()]


def _build_dorm(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """寝室楼 (B1) 标准四人间内饰 matching 2914de86."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_DORM_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_DORM_DECOR", col, mat_list)

    # Light-grey terrazzo floor + bright white walls & ceiling + LED strip lamp
    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5 + 1.8, oz - 0.1, oz, mats["int_tile_floor"], 1.8)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.18, mats["int_wall_white"], 3.0)
    mb_d.add_box((ox, oy, oz + h - 0.05), (0.18, 1.65, 0.06), mats["int_led_panel"], 1.0)
    t = 0.16
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.0)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 3.0)
    # North balcony wall framed around crisp open sliding glass door
    mb_d.add_box_bounds(ox - w * 0.5, ox - 0.85, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 2.5)
    mb_d.add_box_bounds(ox + 0.85, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 2.5)
    mb_d.add_box_bounds(ox - 0.85, ox + 0.85, oy + d * 0.5, oy + d * 0.5 + t, oz + 2.48, oz + h, mats["int_wall_white"], 2.5)
    # Dark-framed glass balcony door + deep royal-blue pleated blackout curtain on left + white split AC unit above!
    mb_d.add_box((ox - 0.42, oy + d * 0.5 + 0.04, oz + 1.24), (0.86, 0.05, 2.46), mats["glass_rail"], 2.0)
    mb_d.add_box((ox - 0.84, oy + d * 0.5 + 0.02, oz + 1.24), (0.07, 0.08, 2.48), mats["metal_dark"], 1.0)
    mb_d.add_box((ox + 0.84, oy + d * 0.5 + 0.02, oz + 1.24), (0.07, 0.08, 2.48), mats["metal_dark"], 1.0)
    mb_d.add_box((ox, oy + d * 0.5 + 0.02, oz + 2.46), (1.72, 0.08, 0.08), mats["metal_dark"], 1.0)
    # Soft 3-pleat draped deep royal-blue blackout curtain + tie-back strap (2914de86!)
    for cp_i, cp_x in enumerate((-0.94, -0.82, -0.70)):
        mb_d.add_cylinder((ox + cp_x, oy + d * 0.5 - 0.14 - (cp_i % 2) * 0.04, oz + 1.44), 0.095, 0.082, 2.86, 10, mats["int_curtain_navy"])
    mb_d.add_box((ox - 0.82, oy + d * 0.5 - 0.16, oz + 1.18), (0.34, 0.22, 0.06), mats["int_curtain_navy"], 1.0)
    # Split-unit wall AC centered above balcony door (2914de86!)
    mb_d.add_box((ox, oy + d * 0.5 - 0.14, oz + 2.82), (0.98, 0.24, 0.30), mats["metal_white"], 1.5)
    mb_d.add_box((ox, oy + d * 0.5 - 0.26, oz + 2.74), (0.84, 0.04, 0.05), mats["metal_dark"], 1.0)
    # Sunlit exterior balcony railing + distant warm red-brick teaching wing backdrop outside!
    mb_d.add_box((ox, oy + d * 0.5 + 1.72, oz + 1.12), (w, 0.06, 0.06), mats["metal_dark"], 1.5)
    for rx_b in range(-9, 10, 2):
        mb_d.add_box((ox + rx_b * 0.21, oy + d * 0.5 + 1.72, oz + 0.56), (0.04, 0.04, 1.10), mats["metal_dark"], 1.0)
    mb_d.add_box((ox, oy + d * 0.5 + 6.5, oz + 1.8), (12.0, 0.4, 7.5), mats["brick_warm"], 3.5)
    mb_d.add_box((ox, oy + d * 0.5 + 7.2, oz + 6.2), (16.0, 0.3, 4.5), mats["int_daylight_win"], 4.0)

    # Twin honey-pine solid wood bunk beds on LEFT (-X) & RIGHT (+X) with navy school quilts & lockers!
    for side in (-1, 1):
        bx = ox + side * (w * 0.5 - 0.56)
        by = oy - 0.35
        # 4 pine corner posts
        for dx_p in (-0.45, 0.45):
            for dy_p in (-1.02, 1.02):
                mb_d.add_box((bx + dx_p, by + dy_p, oz + 1.06), (0.08, 0.08, 2.12), mats["int_pine_wood"], 1.5)
        # Lower & upper bed frames + pale-mint mattress rim + plump white pillows + neatly folded deep-navy school quilts!
        for bz in (0.48, 1.56):
            mb_d.add_box((bx, by, oz + bz), (0.94, 2.06, 0.10), mats["int_pine_wood"], 2.0)
            mb_d.add_box((bx, by, oz + bz + 0.075), (0.90, 2.00, 0.05), mats["stone_light"], 1.6)
            mb_d.add_box((bx, by - 0.10, oz + bz + 0.135), (0.88, 1.28, 0.10), mats["int_dorm_quilt"], 1.8)
            mb_d.add_box((bx, by - 0.54, oz + bz + 0.28), (0.76, 0.70, 0.20), mats["int_dorm_quilt"], 1.4)
            # Crisp white sleeping pillow resting cleanly on exposed mint sheet at headboard (+Y balcony side)
            mb_d.add_icosphere((bx, by + 0.80, oz + bz + 0.165), (0.34, 0.18, 0.075), 1, mats["metal_white"], smooth=True)
        # Small white student stool tucked cleanly on floor beside each bunk
        mb_d.add_cylinder((bx - side * 0.62, by + 0.65, oz + 0.44), 0.18, 0.18, 0.04, 10, mats["metal_white"])
        mb_d.add_cylinder((bx - side * 0.62, by + 0.65, oz + 0.22), 0.04, 0.04, 0.42, 6, mats["int_steel"])
        # Upper bunk pine guardrail slats facing room aisle
        ax = bx - side * 0.45
        mb_d.add_box((ax, by, oz + 1.96), (0.05, 1.96, 0.07), mats["int_pine_wood"], 1.5)
        for sy_r in (-0.65, -0.35, -0.05, 0.25, 0.55):
            mb_d.add_box((ax, by + sy_r, oz + 1.76), (0.04, 0.05, 0.38), mats["int_pine_wood"], 1.0)
        # Vertical wooden ladder near entry end
        ly_l = by - 0.96
        for lx_l in (bx - side * 0.20, bx + side * 0.20):
            mb_d.add_box((lx_l, ly_l, oz + 0.95), (0.05, 0.05, 1.86), mats["int_pine_wood"], 1.0)
        for lz_r in (0.42, 0.78, 1.14, 1.50):
            mb_d.add_box((bx, ly_l, oz + lz_r), (0.44, 0.05, 0.04), mats["int_pine_wood"], 1.0)
        # Tall warm greige student wardrobe locker between bunk & balcony wall (2914de86!)
        mb_d.add_box((bx, oy + d * 0.5 - 1.15, oz + 1.05), (0.92, 0.62, 2.10), mats["int_locker_greige"], 2.0)
        mb_d.add_box((bx - side * 0.47, oy + d * 0.5 - 1.25, oz + 1.12), (0.04, 0.04, 0.16), mats["metal_dark"], 1.0)
        mb_d.add_box((bx - side * 0.47, oy + d * 0.5 - 1.05, oz + 1.12), (0.04, 0.04, 0.16), mats["metal_dark"], 1.0)

    # Compact pale-wood 3-tier shoe rack near left entry door with neat pairs of sneakers (2914de86 lower-left!)
    sx_r, sy_r = ox - w * 0.5 + 0.28, oy - d * 0.5 + 0.65
    for sz_r in (0.14, 0.42, 0.70):
        mb_d.add_box((sx_r, sy_r, oz + sz_r), (0.42, 0.96, 0.04), mats["int_pine_wood"], 1.2)
    mb_d.add_box((sx_r, sy_r - 0.45, oz + 0.36), (0.42, 0.05, 0.72), mats["int_pine_wood"], 1.0)
    mb_d.add_box((sx_r, sy_r + 0.45, oz + 0.36), (0.42, 0.05, 0.72), mats["int_pine_wood"], 1.0)
    for sh_z, sh_y, sh_mat in [
        (0.20, -0.22, mats["metal_white"]), (0.20, -0.06, mats["metal_white"]),
        (0.48, -0.18, mats["metal_dark"]), (0.48, -0.02, mats["metal_dark"]),
        (0.48, 0.20, mats["blossom_pink"]), (0.48, 0.34, mats["blossom_pink"]),
    ]:
        mb_d.add_box((sx_r, sy_r + sh_y, oz + sh_z), (0.24, 0.10, 0.08), sh_mat, 1.0)

    return [mb_g.build(), mb_d.build()]


def _build_art_studio(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """艺术馆·报告厅 2F 美术画室 matching v3_013128_12.jpg."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_ART_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_ART_DECOR", col, mat_list)

    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.1, oz, mats["int_aud_floor"], 3.0)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.18, mats["int_ceiling_grid"], 3.0)
    t = 0.2
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    # Tall daylight studio windows on East (+X) wall
    for wy in (-3.2, 0.2, 3.6):
        mb_d.add_box((ox + w * 0.5 - 0.05, oy + wy, oz + 2.05), (0.06, 2.3, 2.15), mats["int_daylight_win"], 2.0)
        mb_d.add_box((ox + w * 0.5 - 0.08, oy + wy, oz + 0.96), (0.10, 2.42, 0.08), mats["metal_dark"], 1.0)
        mb_d.add_box((ox + w * 0.5 - 0.08, oy + wy, oz + 3.14), (0.10, 2.42, 0.08), mats["metal_dark"], 1.0)
    # Display gallery framed paintings along north wall
    for i, gx in enumerate((-3.2, -1.1, 1.1, 3.2)):
        pm = mats["art_painting_a"] if i % 2 == 0 else mats["art_painting_b"]
        mb_d.add_textured_panel_y(ox + gx - 0.68, ox + gx + 0.68, oy + d * 0.5 - 0.06, oz + 1.45, oz + 2.45, pm, facing="-Y")
    # 3×2 rows of wooden painting/drafting easels flanking an open sunlit central gallery aisle!
    for ri, ry in enumerate((-2.4, 0.6, 3.6)):
        for ci, cx in enumerate((-3.4, -1.65, 1.65, 3.4)):
            ex, ey = ox + cx, oy + ry
            pm = mats["art_painting_a"] if (ri + ci) % 2 == 0 else mats["art_painting_b"]
            # Cabinet drawer base
            mb_d.add_box((ex, ey, oz + 0.42), (0.68, 0.56, 0.72), mats["int_pine_wood"], 1.4)
            mb_d.add_box((ex, ey - 0.29, oz + 0.62), (0.56, 0.04, 0.14), mats["wood_trim"], 1.0)
            # Angled tall wooden easel frame
            mb_d.add_box((ex, ey + 0.16, oz + 1.16), (0.72, 0.08, 0.86), mats["int_pine_wood"], 1.4, rot_x=-0.18)
            mb_d.add_textured_panel_y(ex - 0.30, ex + 0.30, ey + 0.10, oz + 0.82, oz + 1.44, pm, facing="-Y")
            # Student wooden stool behind/beside easel → instanced CC0 wooden_stool_01 (honey pine)
            stool = None
            if asset_lib is not None:
                stool = asset_lib.place_cc0(
                    "wooden_stool_01", (ex, ey - 0.62, oz), col, variant="honey_pine", yaw=0.0, scale=1.0, tag="INST"
                )
            if stool is None:
                mb_d.add_box((ex, ey - 0.62, oz + 0.44), (0.34, 0.34, 0.05), mats["int_pine_wood"], 1.0)
                for lx in (-0.12, 0.12):
                    for ly in (-0.12, 0.12):
                        mb_d.add_box((ex + lx, ey - 0.62 + ly, oz + 0.22), (0.04, 0.04, 0.44), mats["int_pine_wood"], 1.0)

    return [mb_g.build(), mb_d.build()]


def _build_classroom(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """麓学楼 2F 标准教室 matching v4_013350_05.jpg & 06.jpg."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_CLASS_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_CLASS_DECOR", col, mat_list)

    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.1, oz, mats["int_tile_floor"], 2.2)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.18, mats["int_wall_white"], 3.0)
    for ly in (-3.2, 0.0, 3.2):
        for lx in (-2.0, 2.0):
            mb_d.add_box((ox + lx, oy + ly, oz + h - 0.05), (1.35, 0.36, 0.06), mats["int_led_panel"], 1.5)
    t = 0.2
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    # Warm beige dado wainscoting band along lower walls
    mb_d.add_box_bounds(ox - w * 0.5 + 0.01, ox - w * 0.5 + 0.04, oy - d * 0.5, oy + d * 0.5, oz, oz + 1.15, mats["stone_warm"], 2.5)
    mb_d.add_box_bounds(ox + w * 0.5 - 0.04, ox + w * 0.5 - 0.01, oy - d * 0.5, oy + d * 0.5, oz, oz + 1.15, mats["stone_warm"], 2.5)
    # Front wall (+Y): dual green chalkboards + center glowing Seewo smartboard + "学会生存 ★ 学会关心" banner + clock + podium!
    mb_d.add_textured_panel_y(ox - 2.9, ox + 2.9, oy + d * 0.5 - 0.06, oz + 1.05, oz + 2.48, mats["classroom_smartboard"], facing="-Y")
    mb_d.add_textured_panel_y(ox - 2.4, ox + 2.4, oy + d * 0.5 - 0.05, oz + 2.66, oz + 3.28, mats["classroom_motto_banner"], facing="-Y")
    # Wall clock right of smartboard → instanced CC0 wall_clock (0.42 m, bottom-center pivot),
    # facing -Y cleanly into the room and seated proud of the +Y wall (oy + d*0.5 = 265.40).
    clock_obj = None
    if asset_lib is not None:
        clock_obj = asset_lib.place_cc0(
            "wall_clock", (ox + 3.45, oy + d * 0.5 - 0.06, oz + 2.55 - 0.21), col,
            yaw=0.0, scale=1.0, tag="DECOR",
        )
    if clock_obj is None:
        mb_d.add_cylinder((ox + 3.45, oy + d * 0.5 - 0.06, oz + 2.55), 0.22, 0.22, 0.06, 14, mats["metal_white"], rot_x=math.pi * 0.5)
    # Teacher podium desk & raised step
    mb_d.add_box((ox, oy + d * 0.5 - 1.15, oz + 0.09), (3.8, 1.3, 0.18), mats["stone_light"], 2.0)
    mb_d.add_box((ox - 1.1, oy + d * 0.5 - 1.12, oz + 0.60), (1.15, 0.58, 0.88), mats["int_pine_wood"], 1.5)
    # Red steel classroom front door on right corner (+X) matching v4_013350_06.jpg!
    mb_d.add_box((ox + w * 0.5 - 0.08, oy + d * 0.5 - 1.1, oz + 1.08), (0.08, 0.96, 2.12), mats["corridor_door_wood"], 1.5)
    mb_d.add_box((ox + w * 0.5 - 0.10, oy + d * 0.5 - 1.1, oz + 1.48), (0.09, 0.34, 0.48), mats["glass_blue"], 1.0)
    # West (-X) window wall draped with deep navy blackout curtains
    for wy in (-2.6, 0.8, 3.6):
        mb_d.add_box((ox - w * 0.5 + 0.05, oy + wy, oz + 2.0), (0.06, 2.15, 1.95), mats["int_daylight_win"], 2.0)
        for cp in (-0.98, 0.98):
            mb_d.add_cylinder((ox - w * 0.5 + 0.16, oy + wy + cp, oz + 2.02), 0.11, 0.10, 2.35, 8, mats["int_curtain_navy"])
    # 5 rows × 4 sky-blue student desks & chairs with stacked books (instanced CC0 masters):
    # SchoolDesk_01 `sky_blue_desk` (yaw=pi puts open book cubby toward student -Y),
    # SchoolChair_01 `sky_blue_chair` (yaw=pi faces +Y chalkboard; ry-0.38 gives ~0.10 m seat tuck),
    # book_encyclopedia_set_01.
    for r in range(5):
        ry = oy + 2.2 - r * 1.48
        for ci_i, c_i in enumerate((-2.45, -1.15, 1.15, 2.45)):
            dx = ox + c_i
            desk_obj = None
            chair_obj = None
            if asset_lib is not None:
                desk_obj = asset_lib.place_cc0(
                    "SchoolDesk_01", (dx, ry, oz), col, variant="sky_blue_desk", yaw=math.pi, scale=1.0, tag="INST"
                )
                chair_obj = asset_lib.place_cc0(
                    "SchoolChair_01", (dx, ry - 0.38, oz), col, variant="sky_blue_chair", yaw=math.pi, scale=1.0, tag="INST"
                )
            if desk_obj is None:
                mb_d.add_box((dx, ry, oz + 0.72), (0.72, 0.48, 0.05), mats["desk_blue"], 1.2)
                mb_d.add_box((dx, ry, oz + 0.58), (0.64, 0.40, 0.18), mats["metal_white"], 1.0)
                for lx in (-0.30, 0.30):
                    mb_d.add_box((dx + lx, ry, oz + 0.36), (0.04, 0.40, 0.70), mats["int_steel"], 1.0)
            if chair_obj is None:
                mb_d.add_box((dx, ry - 0.46, oz + 0.43), (0.42, 0.38, 0.05), mats["desk_blue"], 1.0)
                mb_d.add_box((dx, ry - 0.64, oz + 0.68), (0.42, 0.05, 0.32), mats["desk_blue"], 1.0)
                mb_d.add_box((dx, ry - 0.46, oz + 0.21), (0.36, 0.34, 0.42), mats["int_steel"], 1.0)
            # Textbook stack corner on desk top (Z = 0.74 m, varied yaw ±10°)
            book_obj = None
            if asset_lib is not None:
                book_yaw = 0.17 if (r + ci_i) % 2 == 0 else -0.17
                book_obj = asset_lib.place_cc0(
                    "book_encyclopedia_set_01", (dx + 0.18, ry + 0.08, oz + 0.74), col,
                    yaw=book_yaw, scale=1.0, tag="INST",
                )
            if book_obj is None:
                mb_d.add_box((dx + 0.18, ry + 0.08, oz + 0.80), (0.24, 0.18, 0.12), mats["metal_white"] if (r + int(c_i)) % 2 == 0 else mats["stone_warm"], 1.0)

    return [mb_g.build(), mb_d.build()]


def _build_office(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """麓山楼 2F 行政接待室 matching v3_013128_07.jpg."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_OFFICE_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_OFFICE_DECOR", col, mat_list)

    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.1, oz, mats["int_pine_wood"], 2.4)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.18, mats["int_wall_white"], 3.0)
    mb_d.add_box((ox, oy, oz + h - 0.05), (4.2, 2.2, 0.06), mats["int_led_panel"], 1.5)
    t = 0.2
    mb_d.add_box_bounds(ox - w * 0.5 - t, ox - w * 0.5, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox + w * 0.5, ox + w * 0.5 + t, oy - d * 0.5, oy + d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5 - t, oy - d * 0.5, oz, oz + h, mats["int_wall_white"], 3.5)
    # Warm fluted acoustic wood accent wall behind reception sofas (v3_013128_07.jpg!)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy + d * 0.5, oy + d * 0.5 + t, oz, oz + h, mats["int_acoustic_slat"], 2.6)
    mb_d.add_textured_panel_y(ox - 1.6, ox + 1.6, oy + d * 0.5 - 0.05, oz + 1.65, oz + 2.85, mats["art_painting_a"], facing="-Y")
    # Dark wood door on left (-X) wall & sunlit window overlooking red-brick campus on East (+X) wall
    mb_d.add_box((ox - w * 0.5 + 0.08, oy + 1.6, oz + 1.1), (0.08, 1.05, 2.18), mats["corridor_door_wood"], 1.5)
    mb_d.add_box((ox + w * 0.5 - 0.05, oy, oz + 1.9), (0.06, 3.6, 1.9), mats["int_daylight_win"], 2.0)
    mb_d.add_box((ox + w * 0.5 + 4.5, oy, oz + 1.5), (0.3, 10.0, 7.0), mats["brick_warm"], 3.5)
    # Cream-ivory & walnut reception armchairs (instanced CC0 modern_arm_chair_01 `cream_walnut`)
    for sx in (-2.4, 0.0, 2.4):
        cx_s = ox + sx
        cy_s = oy + d * 0.5 - 1.15
        chair = None
        if asset_lib is not None:
            chair = asset_lib.place_cc0(
                "modern_arm_chair_01", (cx_s, cy_s, oz), col, variant="cream_walnut", yaw=0.0, scale=1.0, tag="INST"
            )
        if chair is None:
            mb_d.add_box((cx_s, cy_s, oz + 0.28), (1.12, 0.86, 0.42), mats["stone_light"], 1.6)
            mb_d.add_box((cx_s, cy_s + 0.34, oz + 0.68), (1.10, 0.22, 0.62), mats["stone_light"], 1.5)
            mb_d.add_box((cx_s, cy_s + 0.22, oz + 0.88), (0.76, 0.06, 0.24), mats["metal_white"], 1.0)
            for ax in (-0.54, 0.54):
                mb_d.add_box((cx_s + ax, cy_s, oz + 0.50), (0.14, 0.84, 0.46), mats["corridor_door_wood"], 1.2)
    # Dark-walnut side tea tables with white porcelain tea sets on top (Z = 0.62 m)
    for tx_s in (-1.2, 1.2):
        tx_w = ox + tx_s
        ty_w = oy + d * 0.5 - 1.15
        table = None
        if asset_lib is not None:
            table = asset_lib.place_cc0(
                "chinese_tea_table", (tx_w, ty_w, oz), col, variant="dark_walnut", yaw=0.0, scale=1.0, tag="INST"
            )
            tea = asset_lib.place_cc0(
                "tea_set_01", (tx_w, ty_w, oz + 0.62), col, variant="white_porcelain", yaw=0.4 if tx_s < 0 else -0.4, scale=1.0, tag="DECOR"
            )
            if tea is None:
                mb_d.add_cylinder((tx_w - 0.12, ty_w, oz + 0.69), 0.055, 0.045, 0.10, 8, mats["metal_white"])
                mb_d.add_cylinder((tx_w + 0.14, ty_w + 0.05, oz + 0.69), 0.055, 0.045, 0.10, 8, mats["metal_white"])
        if table is None:
            mb_d.add_box((tx_w, ty_w, oz + 0.32), (0.62, 0.62, 0.62), mats["corridor_door_wood"], 1.4)
            mb_d.add_cylinder((tx_w - 0.12, ty_w, oz + 0.69), 0.055, 0.045, 0.10, 8, mats["metal_white"])
            mb_d.add_cylinder((tx_w + 0.14, ty_w + 0.05, oz + 0.69), 0.055, 0.045, 0.10, 8, mats["metal_white"])
    # Central coffee table (long axis along X) + pachira money tree in NE corner
    coffee = None
    if asset_lib is not None:
        coffee = asset_lib.place_cc0(
            "modern_coffee_table_01", (ox, oy - 0.75, oz), col, variant="dark_walnut_glass", yaw=math.pi * 0.5, scale=1.0, tag="INST"
        )
    if coffee is None:
        mb_d.add_box((ox, oy - 0.75, oz + 0.28), (1.85, 0.88, 0.50), mats["corridor_door_wood"], 1.8)
        mb_d.add_box((ox, oy - 0.75, oz + 0.55), (1.76, 0.80, 0.04), mats["glass_rail"], 1.5)
    pachira = None
    if asset_lib is not None:
        # Stately 1.60 m money tree seated inside a crisp off-white ceramic corner pot
        # (pot centered under pachira_aquatica_01's braided trunk base at ox+3.32, oy+2.58)
        mb_d.add_cylinder((ox + 3.32, oy + 2.58, oz + 0.17), 0.16, 0.22, 0.34, 14, mats["stone_light"])
        mb_d.add_cylinder((ox + 3.32, oy + 2.58, oz + 0.33), 0.20, 0.20, 0.02, 14, mats["pebble_dark"])
        pachira = asset_lib.place_cc0(
            "pachira_aquatica_01", (ox + 3.4, oy + 2.4, oz), col, yaw=0.5, scale=1.60 / 1.32, tag="INST"
        )
    if pachira is None:
        mb_d.add_cylinder((ox + 3.4, oy + 2.4, oz + 0.28), 0.24, 0.18, 0.54, 12, mats["stone_warm"])
        for leaf_ox, leaf_oy, leaf_oz, leaf_s in [
            (0.0, 0.0, 0.86, (0.28, 0.28, 0.30)),
            (-0.18, 0.08, 0.72, (0.20, 0.18, 0.22)),
            (0.18, -0.06, 0.74, (0.22, 0.20, 0.22)),
        ]:
            mb_d.add_icosphere((ox + 3.4 + leaf_ox, oy + 2.4 + leaf_oy, oz + leaf_oz), leaf_s, 2, mats["foliage_a"], smooth=True)

    return [mb_g.build(), mb_d.build()]


def build_interiors(
    interiors_cfg: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col_int_root: bpy.types.Collection,
    asset_lib: AssetLibrary | None = None,
) -> list[bpy.types.Object]:
    """Build each of the 7 walkable interiors inside its own child collection ``Interior_<id>``."""
    mat_list = list(mats.values())
    objs: list[bpy.types.Object] = []
    if asset_lib is None:
        asset_lib = AssetLibrary(mats, get_or_create_collection("MASTERS_HIDDEN"))
    builders = {
        "auditorium": _build_auditorium,
        "canteen": _build_canteen,
        "gym": _build_gym,
        "dorm": _build_dorm,
        "art_studio": _build_art_studio,
        "classroom": _build_classroom,
        "office": _build_office,
    }
    for cfg in interiors_cfg["interiors"]:
        fn = builders.get(cfg["id"])
        if fn:
            room_col = get_or_create_collection(f"Interior_{cfg['id']}", parent=col_int_root)
            objs.extend(fn(cfg, mats, room_col, mat_list, asset_lib))
    return objs
