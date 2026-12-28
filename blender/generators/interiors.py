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
    for x in (300.06, 319.94):
        for y in range(249, 271, 3):
            mb_d.add_box((x, y, h/2), (.1, .28, h), mats["stone_light"])
        for dy in (-.35, .35):
            mb_d.add_box((x, 265+dy, 1.05), (.08, .69, 2.1), mats["corridor_door_wood"])
        mb_d.add_box((x, 265, 2.42), (.1, .52, .24), mats["int_exit_green"])
    for x, width in ((301, .9), (304, 1.8), (316, 1.8), (319, .9)):
        leaves = 2 if width > 1 else 1
        for leaf in range(leaves):
            cx = x - width/2 + (leaf+.5)*width/leaves
            mb_d.add_box((cx, 247.05, 4.11), (width/leaves-.01, .09, 2.1), mats["corridor_door_wood"])
            mb_d.add_box((cx, 247.11, 4.08), (.62, .045, .06), mats["int_brass"])
    for k in range(4):
        by, bz = 250.25 + 6.5*k, 8 + .3*k
        mb_d.add_box((ox, by, bz+.11), (w, 6.5, .22), mats["int_wall_white"], 4)
        for x in (302, 306, 310, 314, 318):
            mb_d.add_cylinder((x, by, bz-.02), .16, .16, .04, 8, mats["int_led_panel"])
        for x in (300.2, 319.8):
            mb_d.add_box((x, by, bz-.05), (.12, 6.46, .08), mats["int_led_panel"])

    # Stage (+Y north end): birch wood stage, blue-grey apron, LED backdrop screen, pleated red velvet curtains!
    st_y0, st_y1, st_z = 267, 273, .92
    proxy = MeshBuilder("COLLIDE_PROXY_AUD", col, mat_list)
    mb_g.add_box_bounds(301.5, 318.5, 267, 273, 0, st_z, mats["int_pine_wood"], 4)
    proxy.add_box_bounds(303, 317, 267, 267.08, 0, st_z, mats["int_aud_floor"])
    for left in (301.5, 317):
        for step in range(4):
            y = 265.4 + .4*step
            mb_g.add_box_bounds(left, left+1.5, y, y+.4, 0, .23*(step+1), mats["int_pine_wood"])
    # Huge glowing LED screen displaying real school banner "鹿鸣合唱团" (f3c4d9af!)
    mb_d.add_textured_panel_y(ox - 6.6, ox + 6.6, st_y1 - 0.65, st_z + 0.38, st_z + 6.45, mats["int_aud_led"], facing="-Y")
    # Rich pleated deep-crimson velvet stage curtains flanking screen + top valance
    for cx_c in (ox - 8.2, ox + 8.2):
        mb_d.add_textured_panel_y(cx_c - 1.75, cx_c + 1.75, st_y1 - 0.85, st_z, st_z + 7.2, mats["int_stage_curtain"], facing="-Y")
        mb_d.add_box((cx_c, st_y0 + 1.4, st_z + 3.6), (3.4, 0.25, 7.2), mats["int_stage_curtain"], 3.0)
    mb_d.add_box((ox, st_y0 + 1.35, st_z + 7.05), (w - 0.4, 0.32, 1.05), mats["int_stage_curtain"], 3.5)
    # Detailed upright black piano + bench on left side of stage + 3-tier choir risers.
    # V2: beveled piano master (52 white + 36 ebony keys, score desk, 3 brass pedals) or
    # custom override slot `piano` at (ox-5.2, st_y0+1, st_z), keyboard facing -Y (south).
    px, py = ox - 5.2, st_y0 + 1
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
    mb_d.add_box((px, py - 0.80, st_z + 0.405), (0.88, 0.38, 0.07), mats["metal_dark"], 1.0)
    for bl_x in (-0.36, 0.36):
        mb_d.add_box((px + bl_x, py - 0.80, st_z + 0.22), (0.06, 0.30, 0.42), mats["metal_dark"], 1.0)
    for r_i in range(3):
        mb_d.add_box((ox + 0.4, st_y0 + 3.4 + r_i * 0.72, st_z + 0.14 + r_i * 0.24), (8.2, 0.66, 0.28 + r_i * 0.24), mats["int_pine_wood"], 2.5)
    # Stage apron floor monitor speakers + wooden podium lectern & mic stand on stage right!
    for mx_s in (-3.4, -1.6, 1.6, 4.8):
        mb_d.add_box((ox + mx_s, st_y0 + 0.35, st_z + 0.16), (0.62, 0.42, 0.30), mats["metal_dark"], 1.0)
    mb_d.add_box((ox + 5.4, st_y0 + 1.45, st_z + 0.58), (0.68, 0.48, 1.12), mats["int_pine_wood"], 1.5)
    mb_d.add_box((ox + 5.4, st_y0 + 1.42, st_z + 1.16), (0.76, 0.56, 0.08), mats["wood_trim"], 1.5, rot_x=0.18)
    mb_d.add_cylinder((ox + 5.4, st_y0 + 1.28, st_z + 1.32), 0.015, 0.01, 0.32, 6, mats["metal_dark"], rot_x=0.32)
    # Five boxes per shared seat, 60 triangles. Keep all collision in row blocks.
    from .common import create_empty
    seat = MeshBuilder("INST_AudSeat", col, mat_list)
    seat.add_box((0, .035, .4), (.46, .45, .10), mats["navy_accent"])
    seat.add_box((0, -.215, .65), (.46, .09, .5), mats["metal_white"])
    seat.add_box((0, -.215, .925), (.46, .09, .05), mats["navy_accent"])
    for x in (-.235, .235):
        seat.add_box((x, -.025, .285), (.04, .34, .57), mats["metal_dark"])
    master = seat.build()
    master.parent = create_empty("INST_GROUP_AudSeat", col)
    mb_g.add_box_bounds(300, 320, 247, 248.25, 0, 3.06, mats["int_aud_floor"], 3.5)
    for r in range(18):
        y, z = 264 - .9*r, .18*r
        if r:
            mb_g.add_box_bounds(300, 320, y-.45, y+.45, 0, z, mats["int_aud_floor"], 3.5)
        for side in (-1, 1):
            proxy.add_box((ox+side*4.65, y, z+.475), (7.7, .52, .95), mats["metal_dark"])
            for j in range(14):
                obj = master
                if r or side > 0 or j:
                    obj = master.copy()
                    col.objects.link(obj)
                obj.location = (ox+side*(.8+.55*(j+.5)), y, z)

    # Flush control booth above the landing, clear of the rear doors.
    mb_d.add_box((310, 247.07, 5.35), (4.2, .1, 1.55), mats["metal_dark"])
    for x in (308.65, 310, 311.35):
        mb_d.add_box((x, 247.14, 5.35), (1.29, .06, 1.4), mats["glass_blue"])
    # Wall-mounted black PA speakers + glowing green EXIT signs mounted cleanly on actual side walls (off curtains!)
    for sx_p in (-w * 0.5 + 0.28, w * 0.5 - 0.28):
        for sy_p in (oy + 3.0, oy - 3.8):
            mb_d.add_box((ox + sx_p, sy_p, oz + 5.2), (0.36, 0.42, 0.68), mats["metal_dark"], 1.0)
    for ex_x in (ox - w * 0.5 + 0.09, ox + w * 0.5 - 0.09):
        mb_d.add_box((ex_x, oy + 4.4, oz + 2.95), (0.08, 0.52, 0.24), mats["int_exit_green"], 1.0)

    return [mb_g.build(), mb_d.build(), proxy.build()]


def _build_canteen(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    floor = MeshBuilder("INTERIOR_CANTEEN_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_CANTEEN_DECOR", col, mat_list)
    shell = MeshBuilder("COLLIDE_PROXY_INT_CANTEEN", col, mat_list)
    box, bounds = mb_d.add_box, mb_d.add_box_bounds
    wall, dark, steel = mats["int_wall_white"], mats["metal_dark"], mats["int_steel"]
    # Four tiles / eight ceiling cells per texture repeat.
    floor.add_box((ox, oy, -.05), (w, d, .1), mats["int_tile_floor"], 4 * .8)
    box((ox, oy, h + .1), (w, d, .2), mats["int_ceiling_grid"], 8 * .6)
    for x in (354, 359, 365, 371, 376):
        for y in (247, 253, 259, 265, 271):
            box((x, y, 4.1), (1.2, .6, .2), mats["int_led_panel"])
    for x in (349.88, 380.12):
        shell.add_box((x, oy, h/2), (.24, d, h), wall)
    for y in (243.88, 276.12):
        shell.add_box((ox, y, h/2), (w, .24, h), wall)
    bounds(349.76, 350, 244, 276, 0, h, wall)
    bounds(350, 380, 243.76, 244, 0, h, wall)
    for x in (364.25, 365.75):
        box((x, 244.03, 1.25), (1.5, .06, 2.5), mats["corridor_door_wood"])
        box((x, 244.07, 1.7), (.95, .03, .8), mats["glass_blue"])
    box((365, 244.05, 2.75), (.52, .1, .24), mats["int_exit_green"])
    for low, high in ((0, 1.2), (3.5, h)):
        bounds(350, 380, 276, 276.24, low, high, wall)
    start = 350
    for x in range(355, 376, 4):
        bounds(start, x-1.46, 276, 276.24, 1.2, 3.5, wall)
        start = x+1.46
        for z in (1.18, 3.52):
            box((x, 275.92, z), (3.08, .16, .09), dark)
        for dx in (-1.48, 0, 1.48):
            box((x+dx, 275.92, 2.35), (.08, .16, 2.36), dark)
    bounds(start, 380, 276, 276.24, 1.2, 3.5, wall)
    for low, high in ((0, 1.19), (3.51, h)):
        bounds(380, 380.24, 244, 276, low, high, wall)
    start = 244
    for y in (250, 260, 270):
        bounds(380, 380.24, start, y-1.81, 1.19, 3.51, wall)
        start = y+1.81
    bounds(380, 380.24, start, 276, 1.19, 3.51, wall)

    for cx_p in (360, 370):
        for cy_p in range(248, 273, 6):
            for part in (shell, mb_d):
                part.add_box((cx_p, cy_p, h/2), (.5, .5, h), wall)
            mb_d.add_box((cx_p + 0.34, cy_p, oz + 2.74), (0.18, 0.10, 0.20), mats["metal_dark"], 1.0)
            mb_d.add_cylinder((cx_p + 0.43, cy_p, oz + 2.74), 0.34, 0.34, 0.04, 16, mats["metal_dark"], rot_y=math.pi * 0.5, cap_ends=False)
            mb_d.add_cylinder((cx_p + 0.43, cy_p, oz + 2.74), 0.21, 0.21, 0.03, 14, mats["metal_dark"], rot_y=math.pi * 0.5, cap_ends=False)
            mb_d.add_cylinder((cx_p + 0.45, cy_p, oz + 2.74), 0.075, 0.075, 0.10, 10, mats["metal_dark"], rot_y=math.pi * 0.5)
            for fa in (0.25, 1.82, 3.39, 4.96):
                mb_d.add_box((cx_p + 0.44, cy_p + math.cos(fa) * 0.17, oz + 2.74 + math.sin(fa) * 0.17), (0.025, 0.22, 0.10), mats["apron_blue"], 1.0, rot_x=fa + 0.35)

    for part in (shell, mb_d):
        part.add_box_bounds(352, 353, 248, 272, 0, .95, steel)
    bounds(352.2, 352.39, 248, 272, 2.3, h, dark)
    bounds(354.46, 354.54, 248, 272, .001, .003, mats["blossom_gold"])
    mb_d.add_textured_panel_x(352.4, 248.75, 271.25, 2.5, 4.1, mats["int_canteen_menu"], facing="+X")
    # Seven-segment serving bay numbers, read from the queue (+X).
    segments = [(0,.062), (.04,.031), (.04,-.031), (0,-.062), (-.04,-.031), (-.04,.031), (0,0)]
    for i, digits in enumerate(("12", "01643", "01236", "5612", "05623", "056423")):
        y = 250 + 4*i
        for dy in (-1.875, 1.875):
            box((352.3, y+dy, 1.625), (.18, .25, 1.35), steel)
        box((352.41, y, 2.4), (.04, .35, .19), mats["apron_blue"])
        for digit in digits:
            dy, dz = segments[int(digit)]
            box((352.434, y+dy, 2.4+dz), (.008, .015 if dy else .09, .063 if dy else .015), mats["int_led_panel"])
    for x in (357.8, 362.5, 367.5, 372.5, 377):
        for y in (251, 257, 263, 269):
            box((x, y, .74), (2.6, .9, .06), wall)
            shell.add_box((x, y, .385), (2.6, .9, .77), wall)
            box((x+.9, y, .83), (.18, .14, .12), mats["apron_blue"])
            for dx in (-1, 1):
                box((x+dx, y, .355), (.09, .65, .71), steel)
            for sy in (y-.85, y+.85):
                box((x, sy, .35), (2.24, .08, .1), dark)
                for dx in (-.9, -.3, .3, .9):
                    box((x+dx, sy, .425), (.48, .4, .05), steel)
                    box((x+dx, sy, .15), (.08, .16, .30), dark)
    return [floor.build(), mb_d.build(), shell.build()]


def _build_gym(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """体育馆·食堂 二楼室内体育馆 matching d3dc41d6 & 0c0f8c6a."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    from .materials import make_solid_mat
    maple = make_solid_mat("mat_int_gym_maple", (.75, .62, .415), roughness=.32)
    mb_g = MeshBuilder("INTERIOR_GYM_GROUND", col, [*mat_list, maple])
    mb_d = MeshBuilder("INTERIOR_GYM_DECOR", col, mat_list)

    shell = MeshBuilder("COLLIDE_PROXY_INT_GYM", col, mat_list)
    box, bounds = mb_d.add_box, mb_d.add_box_bounds
    wall, dark, white = mats["int_acoustic_slat"], mats["metal_dark"], mats["metal_white"]
    mb_g.add_textured_quad_z(411, 439, 252.5, 267.5, 0, mats["int_gym_floor"])
    for left, right, south, north in ((407,411,248,272), (439,443,248,272),
                                      (411,439,248,252.5), (411,439,267.5,272)):
        mb_g.add_box_bounds(left, right, south, north, -.1, 0, maple)
    for y in (247.87, 272.13):
        for part in (shell, mb_d):
            part.add_box((ox, y, h/2), (w, .26, h), wall)
    for x in (424.4, 425.6):
        box((x, 248.04, 1.2), (1.2, .08, 2.4), white)
        box((x, 248.09, 1.65), (.65, .03, .65), mats["glass_blue"])
    box((407.04, 252.8, 1.2), (.08, 1.8, 2.4), white)
    box((407.09, 252.8, 1.65), (.03, 1.2, .65), mats["glass_blue"])
    bounds(407, 407.19, 250, 255, 3, 7, dark)
    box((ox, oy, h+.1), (w, d, .2), mats["int_wall_white"])
    for i in range(8):
        x = 407 + 36*i/7
        for z in (9.18, 10.42):
            box((x, oy, z), (.28, d, .16), white)
        for j in range(24):
            box((x, 248.5+j, 9.8), (.14, .1, 1.56), white, rot_x=(-1)**j * .68)
        # Recess the north supports behind the scoreboard and mezzanine doors.
        for y, depth in ((248.3, .6), (271.94, .12)):
            for part in (mb_d, shell):
                part.add_box((x, y, 4.55), (.4, depth, 9.1), white)
    for x in (413, 421, 429, 437):
        for y in (253.5, 260, 266.5):
            box((x, y, 10.25), (.06, .06, .5), dark)
            box((x, y, 10.06), (1.35, .62, .12), mats["int_led_panel"])

    bounds(407, 443, 269.5, 272, 3.4, 4.4, white)
    mb_d.add_textured_panel_y(421.8, 428.2, 269.49, 3.41, 4.39, mats["int_gym_slogan"], facing="-Y")
    box((425, 269.56, 4.975), (35.6, .06, 1.15), mats["glass_rail"])
    box((425, 269.56, 5.53), (35.6, .1, .04), dark)
    for x in range(408, 443, 2):
        box((x, 269.56, 4.975), (.05, .08, 1.15), dark)
    bounds(431.9, 435.3, 271.74, 272, 7.225, 8.675, dark)
    for x in (422.8, 427.2):
        box((x, 271.83, 5.55), (1.55, .08, 2.3), white)
        box((x, 271.77, 6.05), (.35, .04, .42), mats["glass_blue"])
    for x in (416.8, 433.2):
        for tier in range(4):
            height = .45 + tier*.36
            for part in (mb_d, shell):
                part.add_box((x, 270.25+tier*.5, height/2), (8.4, .5, height), mats["bleacher_blue"])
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

    for side in (-1, 1):
        board = ox + side*12.5
        box((ox+side*15.25, oy, 3.4), (5.5, .24, .22), white)
        box((board, oy, 3.45), (.06, 1.84, 1.08), mats["glass_rail"])
        for z in (2.93, 3.97):
            box((board, oy, z), (.08, 1.84, .04), white)
        for y in (259.1, 260.9):
            box((board, y, 3.45), (.08, .04, 1.08), white)
        for i in range(24):
            angle = i*math.tau/24
            box((board-side*.28+.24*math.cos(angle), oy+.24*math.sin(angle), 3.05),
                (.025, .066, .025), mats["rim_orange"], rot_z=angle)

        x = ox + side*18
        left, right = sorted((x, x+side*.26))
        shell.add_box_bounds(left, right, 248, 272, 0, h, wall)
        for low, high in ((0, 1.3), (5.1, h)):
            bounds(left, right, 248, 272, low, high, wall)
        start = 248
        for y in (252.8, 256.4, 263.6, 267.2):
            if side < 0 and y == 252.8:
                continue
            bounds(left, right, start, y-.675, 1.3, 5.1, wall)
            start = y+.675
            frame = x-side*.05
            box((frame, y, 4.45), (.07, 1.4, 1.15), mats["apron_blue"])
            box((frame, y, 5.055), (.07, 1.4, .06), dark)
            for dy in (-.7, .7):
                box((frame, y+dy, 3.2), (.12, .08, 3.92), dark)
            for z in (1.28, 3.88, 5.12):
                box((frame, y, z), (.12, 1.48, .08), dark)
        bounds(left, right, start, 272, 1.3, 5.1, wall)
    return [mb_g.build(), mb_d.build(), shell.build()]


def _build_dorm(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """Sixth building, eight berths and a clear central aisle."""
    ox, oy, _ = cfg["origin"]
    w, d, h = cfg["roomSize"]
    floor = MeshBuilder("INTERIOR_DORM_GROUND", col, mat_list)
    decor = MeshBuilder("INTERIOR_DORM_DECOR", col, mat_list)
    shell = MeshBuilder("COLLIDE_PROXY_DORM", col, mat_list)
    wall, pine, trim = mats["int_wall_white"], mats["int_pine_wood"], mats["wood_trim"]
    steel, white = mats["metal_dark"], mats["metal_white"]
    box = decor.add_box
    floor.add_box_bounds(478, 482, 256.8, 265, -.1, 0, mats["int_tile_floor"], 1.8)
    box((ox, oy, h + .08), (w, d, .16), wall)
    for y in (259.2, 261.5):
        box((ox, y, h - .03), (.18, 1.2, .06), mats["int_led_panel"])
    for y in (256.72, 263.28):
        shell.add_box((ox, y, h / 2), (w, .16, h), wall)
    box((ox, 256.72, h / 2), (w, .16, h), wall)
    box((ox, 256.825, 1.05), (.95, .05, 2.1), mats["corridor_door_wood"])
    box((480.34, 256.89, 1), (.14, .08, .035), steel)
    box((ox, 263.28, 2.75), (2, .16, .8), wall)
    box((ox, 263.07, 2.66), (1.08, .26, .32), white)
    box((ox, 262.936, 2.57), (.94, .012, .045), steel)
    box((ox, 264.97, 1.12), (w, .06, .06), steel)
    for i in range(21):
        box((478.04 + .196 * i, 264.97, .545), (.032, .032, 1.09), steel)

    # Seven-segment numerals on the inward-facing locker doors.
    segments = ((0, .06), (.032, .03), (.032, -.03), (0, -.06),
                (-.032, -.03), (-.032, .03), (0, 0))
    digits = ("12", "01643", "01236", "5612", "05623", "056234", "012", "0123456")
    for side in (-1, 1):
        x = ox + side * 1.45
        box((ox + side * 2.08, oy, h / 2), (.16, d, h), wall)
        box((ox + side * 1.5, 263.28, h / 2), (1, .16, h), wall)
        y = 263.24 + side * .03
        box((ox + side * .5, y, 1.175), (.95, .012, 2.31), mats["glass_rail"])
        for dx in (0, .975):
            box((ox + side * dx, y, 1.175), (.05, .05, 2.35), steel)
        for z in (.02, 2.33):
            box((ox + side * .5, y, z), (.95, .05, .04), steel)
        shell.add_box((x, 260, 1.02), (1.2, 4, 2.04), wall)
        shell.add_box((x, 257.4, 1.25), (1, .4, 2.5), wall)
        shell.add_box((x, 262.55, 1.375), (.95, .8, 2.75), wall)
        box((x, 257.42, 1.25), (1, .36, 2.5), pine)
        for dx in (-.25, .25):
            for tier in (0, 1.25):
                for z, height in ((.36, .70), (.92, .35), (1.17, .13)):
                    box((x + dx, 257.22, tier + z), (.48, .04, height), trim if z == .92 else pine)
                box((x + dx, 257.19, tier + 1.04), (.15, .02, .024), steel)
                for hinge in (-.17, .17):
                    box((x + dx + hinge, 257.19, tier + .74), (.06, .02, .025), steel)
        box((x + side * .02, 262.55, 1.375), (.91, .8, 2.75), trim)
        for i in range(4):
            z = (i + .5) * 2.75 / 4
            box((x - side * .455, 262.55, z), (.04, .778, .67), pine)
            box((x - side * .49, 262.26, z), (.03, .035, .14), steel)
            for j in digits[i + (4 if side > 0 else 0)]:
                dy, dz = segments[int(j)]
                size = (.01, .06, .01) if dy == 0 else (.01, .01, .055)
                box((x - side * .48, 262.55 - side * dy, z + dz), size, steel)
        for y in (258.975, 260.975):
            for dx in (-.465, .465):
                for dy in (-.94, .94):
                    box((x + dx, y + dy, 1.025), (.07, .07, 2.05), pine)
            for z in (.45, 1.65):
                box((x, y, z - .05), (1, 1.95, .10), pine)
                box((x, y, z + .035), (.91, 1.8, .07), white)
                box((x, y - .21, z + .11), (.86, 1.34, .08), mats["int_dorm_quilt"])
                box((x, y + .68, z + .136), (.68, .35, .132), white)
                box((x, y - .64, z + .215), (.80, .44, .13), mats["int_curtain_navy"])
            for z in (1.86, 2.015):
                box((x - side * .465, y + .23, z), (.06, 1.42, .07), pine)
            for dy in (-.90, -.50):
                box((x - side * .55, y + dy, 1.025), (.1, .045, 2.05), pine)
            for i in range(6):
                box((x - side * .55, y - .7, .25 + i * .27), (.07, .36, .04), trim)
    return [floor.build(), decor.build(), shell.build()]


def _build_art_studio(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """Twelve north-facing easels with east daylight and a plaster study wall."""
    ox, oy, _ = cfg["origin"]
    w, d, h = cfg["roomSize"]
    floor = MeshBuilder("INTERIOR_ART_GROUND", col, mat_list)
    decor = MeshBuilder("INTERIOR_ART_DECOR", col, mat_list)
    shell = MeshBuilder("COLLIDE_PROXY_ART", col, mat_list)
    wall, pine, trim = mats["int_wall_white"], mats["int_pine_wood"], mats["wood_trim"]
    box = decor.add_box
    floor.add_box((ox, oy, -.05), (w, d, .1), mats["int_aud_floor"], 3)
    box((ox, oy, h + .1), (w, d, .2), mats["int_ceiling_grid"], 3)
    for y in (254.5, 265.5):
        box((ox, y, h / 2), (w, .2, h), wall)
    box((515.7, oy, h / 2), (.2, d, h), wall)
    for x in (515.7, 524.3):
        shell.add_box((x, oy, h / 2), (.2, d, h), wall)
    edge = 254.6
    for y in (256.8, 260.2, 263.6):
        decor.add_box_bounds(524.2, 524.4, edge, y - 1.155, 0, h, wall)
        box((524.3, y, .5), (.2, 2.31, 1), wall)
        box((524.3, y, 3.7), (.2, 2.31, 1.2), wall)
        edge = y + 1.155
    decor.add_box_bounds(524.2, 524.4, edge, 265.4, 0, h, wall)
    for y in (256.2, 263.8):
        box((515.84, y, 1.05), (.08, .9, 2.1), mats["bin_frame"])
        box((515.89, y, 1.025), (.02, .82, 2.05), mats["metal_white"])
        box((515.93, y + .28, 1.02), (.06, .14, .04), mats["metal_dark"])
    for y in (258.95, 261.05):
        box((515.84, y, 1.72), (.08, 2.10, 1.38), trim)
        box((515.89, y, 1.72), (.02, 2, 1.28), mats["apron_blue"])
    box((516.3, oy, 3.90), (.45, d, .36), mats["metal_white"])
    for y in (256.4, 260, 263.6):
        box((516.3, y, 3.92), (.48, .055, .40), mats["bin_frame"])
        for x in (517.4, 520, 522.6):
            box((x, y, 4.26), (1.3, .32, .08), mats["int_led_panel"])
    box((520, 265.37, 1.8), (4.14, .06, 1.44), trim)
    box((520, 265.34, 1.8), (4, .04, 1.3), mats["hoop_green"])
    for x, mat in ((516.9, "art_painting_a"), (523.1, "art_painting_b")):
        box((x, 265.36, 1.8), (1.32, .08, 1.02), trim)
        decor.add_textured_panel_y(x - .6, x + .6, 265.315, 1.35, 2.25, mats[mat], facing="-Y")

    for i in range(11):
        box((516.3 + .74 * i, 254.85, 1.6), (.034, .45, 3.2), pine)
    for z in (.05, .8, 1.6, 2.4, 3.2):
        box((520, 254.85, z - .02), (7.4, .45, .04), trim)
    for x in (517.41, 519.63, 522.59):
        box((x, 254.85, 1.64), (.35, .32, .08), wall)
        decor.add_icosphere((x, 254.85, 1.78), (.24, .14, .12), 2, wall)
        decor.add_cylinder((x, 254.85, 1.92), .09, .069, .21, 10, wall)
        decor.add_icosphere((x, 254.85, 2.11), (.13, .142, .18), 2, wall)
        decor.add_icosphere((x, 254.99, 2.09), (.028, .033, .05), 1, wall)
    for row, y in enumerate((257.6, 259.5, 261.4)):
        for col_idx, x in enumerate((517.1, 518.55, 521.45, 522.9)):
            for dx in (-.225, .225):
                box((x + dx, y - .12, .72), (.045, .045, 1.464), pine, rot_x=-.18)
            box((x, y + .14, .59), (.05, .05, 1.20), pine, rot_x=.18)
            box((x, y - .08, .74), (.55, .18, .07), trim)
            box((x, y - .04, 1.075), (.55, .065, .60), pine)
            painting = "art_painting_a" if (row + col_idx) % 2 else "art_painting_b"
            decor.add_textured_panel_y(x - .245, x + .245, y - .074, .81, 1.34, mats[painting], facing="-Y")
            stool = asset_lib.place_cc0("wooden_stool_01", (x, y - .65, 0), col, variant="honey_pine") if asset_lib else None
            if stool:
                stool.dimensions = (.40, .40, .42)
            else:
                box((x, y - .65, .21), (.4, .4, .42), pine)
            shell.add_box((x, y, .72), (.55, .55, 1.44), wall)
            shell.add_box((x, y - .65, .21), (.4, .4, .42), wall)
    shell.add_box((520, 263.5, .425), (2.4, .9, .85), wall)
    box((520, 263.5, .81), (2.4, .9, .08), pine)
    for x in (518.94, 521.06):
        for y in (263.17, 263.83):
            box((x, y, .385), (.09, .09, .77), trim)
    decor.add_cylinder((519.7, 263.5, 1.02), .105, .18, .34, 14, wall)
    decor.add_cylinder((519.7, 263.5, 1.27), .18, .07, .16, 14, wall)
    box((520.45, 263.5, 1.025), (.35, .35, .35), wall, rot_z=.35)
    decor.add_icosphere((520.05, 263.34, .98), (.13, .13, .13), 2, mats["int_velvet_red"])
    return [floor.build(), decor.build(), shell.build()]


def _build_classroom(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """Standard classroom, north-facing board and two west window bays."""
    from .materials import make_solid_mat
    frosted = make_solid_mat("mat_class_frosted", (.55, .7, .77), roughness=.84)
    mat_list = [*mat_list, frosted]
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    mb_g = MeshBuilder("INTERIOR_CLASS_GROUND", col, mat_list)
    mb_d = MeshBuilder("INTERIOR_CLASS_DECOR", col, mat_list)

    mb_g.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz - 0.1, oz, mats["int_tile_floor"], 2.2)
    mb_d.add_box_bounds(ox - w * 0.5, ox + w * 0.5, oy - d * 0.5, oy + d * 0.5, oz + h, oz + h + 0.18, mats["int_wall_white"], 3.0)
    proxy = MeshBuilder("COLLIDE_PROXY_CLASS", col, mat_list)
    for x in (555.8, 564.2):
        proxy.add_box((x, oy, h/2), (.08, d, h), mats["int_wall_white"])
    for y in (254.5, 265.5):
        mb_d.add_box((ox, y, h/2), (w, .2, h), mats["int_wall_white"], 3.5)
    for lo, hi in ((254.6, 255.8), (259.4, 260.6), (264.2, 265.4)):
        mb_d.add_box_bounds(555.6, 555.8, lo, hi, .95, 2.75, mats["int_wall_white"])
    mb_d.add_box_bounds(555.6, 555.83, 254.6, 265.4, 0, .95, mats["stone_warm"])
    mb_d.add_box_bounds(555.6, 555.8, 254.6, 265.4, 2.75, h, mats["int_wall_white"])
    for cy in (257.6, 262.4):
        for side in (-1, 1):
            mb_d.add_cylinder((555.96, cy+side*1.95, 2), .105, .09, 2.42, 10, mats["int_curtain_navy"])
    # Leave actual clerestory and door recesses in the east wall.
    for lo, hi in ((254.6, 255.44), (256.36, 263.64), (264.56, 265.4)):
        mb_d.add_box_bounds(564.2, 564.4, lo, hi, 0, 2.1, mats["int_wall_white"])
    for lo, hi in ((2.1, 2.35), (3, h)):
        mb_d.add_box_bounds(564.2, 564.4, 254.6, 265.4, lo, hi, mats["int_wall_white"])
    for lo, hi in ((254.6, 256.8), (259.2, 260.8), (263.2, 265.4)):
        mb_d.add_box_bounds(564.2, 564.4, lo, hi, 2.35, 3, mats["int_wall_white"])
    for y in (255.9, 264.1):
        mb_d.add_box((564.16, y, 1.05), (.08, .92, 2.1), mats["corridor_door_wood"])
        mb_d.add_box((564.11, y, 1.54), (.03, .32, .44), mats["glass_blue"])
        mb_d.add_box((564.08, y+.32, 1), (.09, .13, .035), mats["int_brass"])
    for y in (258, 262):
        mb_d.add_box((564.16, y, 2.675), (.07, 2.4, .65), frosted)
        for z in (2.35, 3):
            mb_d.add_box((564.12, y, z), (.06, 2.46, .04), mats["int_steel"])
        for dy in (-1.2, 0, 1.2):
            mb_d.add_box((564.12, y+dy, 2.675), (.06, .04, .65), mats["int_steel"])
    for z in (.025, .425, .825):
        mb_d.add_box((564, oy, z), (.4, 6, .05), mats["int_pine_wood"])
    for j in range(16):
        mb_d.add_box((564, 257.02+j*5.96/15, .425), (.4, .04, .75), mats["wood_trim"])
    for x in (557.3, 560, 562.7):
        for y in (256.8, 260, 263.2):
            mb_d.add_box((x, y, 3.08), (1.35, .36, .06), mats["int_led_panel"])
            for dx in (-.48, .48):
                mb_d.add_box((x+dx, y, 3.395), (.02, .02, .51), mats["int_steel"])
    for x in (558.65, 561.35):
        for y in (258.4, 261.6):
            mb_d.add_cylinder((x, y, 3.3), .02, .02, .7, 6, mats["int_steel"])
            mb_d.add_cylinder((x, y, 2.95), .1, .1, .12, 8, mats["metal_white"])
            for angle in (.4, .4+math.pi/2):
                mb_d.add_box((x, y, 2.95), (1.09, .1, .02), mats["int_steel"], rot_z=angle)
    mb_d.add_box((560, 265.375, 1.85), (6.2, .05, 1.4), mats["hoop_green"])
    mb_d.add_box((560, 265.345, 1.15), (6.2, .1, .035), mats["int_steel"])
    mb_d.add_textured_panel_y(558.8, 561.2, 265.34, 1.175, 2.525, mats["classroom_smartboard"], facing="-Y")
    mb_d.add_textured_panel_y(557.6, 562.4, 265.35, 2.66, 3.28, mats["classroom_motto_banner"], facing="-Y")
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
    mb_d.add_box((559.5, 264.35, .45), (1.32, .54, .9), mats["int_pine_wood"])
    mb_d.add_box((559.5, 264.35, .925), (1.4, .6, .05), mats["wood_trim"])

    from .common import create_empty
    desk = MeshBuilder("INST_SchoolDesk_01", col, mat_list)
    chair = MeshBuilder("INST_SchoolChair_01", col, mat_list)
    desk.add_box((0, 0, .725), (.6, .45, .05), mats["desk_blue"])
    desk.add_box((0, 0, .565), (.54, .39, .025), mats["metal_white"])
    desk.add_box((0, .185, .64), (.54, .02, .12), mats["desk_blue"])
    chair.add_box((0, 0, .42), (.4, .37, .04), mats["desk_blue"])
    chair.add_box((0, -.18, .71), (.4, .035, .18), mats["desk_blue"])
    for sign in (-1, 1):
        desk.add_box((sign*.26, 0, .64), (.02, .39, .12), mats["metal_white"])
        for item, x, height in ((desk, sign*.235, .56), (chair, sign*.16, .4)):
            item.add_box((x, 0, height/2), (.032, .05, height), mats["int_steel"])
            item.add_box((x, 0, .018), (.036, .36, .036), mats["int_steel"])
        chair.add_box((sign*.16, -.16, .54), (.026, .026, .44), mats["int_steel"])
    masters = (desk.build(), chair.build())
    for obj in masters:
        obj.parent = create_empty("INST_GROUP_"+obj.name[5:], col)
    for r in range(6):
        y = 256.6+r
        for j, x in enumerate((557.2, 557.95, 558.7, 560, 561.3, 562.05, 562.8)):
            for master, dy in zip(masters, (0, -.4)):
                obj = master
                if r or j:
                    obj = master.copy()
                    col.objects.link(obj)
                obj.location = (x, y+dy, 0)
            if asset_lib and (j+r*2)%7 in (1, 4):
                asset_lib.place_cc0("book_encyclopedia_set_01", (x+.1, y+.04, .75), col,
                                    yaw=.14*(-1)**j, scale=.85, tag="INST")
    return [mb_g.build(), mb_d.build(), proxy.build()]


def _build_office(cfg: dict[str, Any], mats: dict[str, bpy.types.Material], col: bpy.types.Collection, mat_list: list, asset_lib: AssetLibrary | None = None) -> list[bpy.types.Object]:
    """Reception with two north-facing bays and ten inward-facing seats."""
    ox, oy, _ = cfg["origin"]
    w, d, h = cfg["roomSize"]
    floor = MeshBuilder("INTERIOR_OFFICE_GROUND", col, mat_list)
    decor = MeshBuilder("INTERIOR_OFFICE_DECOR", col, mat_list)
    shell = MeshBuilder("COLLIDE_PROXY_OFFICE", col, mat_list)
    wall, wood = mats["int_wall_white"], mats["corridor_door_wood"]
    box = decor.add_box
    floor.add_box((ox, oy, -.05), (w, d, .1), mats["int_pine_wood"], 2.4)
    box((ox, oy, h + .1), (w, d, .2), wall)
    box((ox, oy, h - .03), (2.4, 4.2, .06), mats["int_led_panel"])
    for inset, drop in ((.85, .12), (.42, .24)):
        for s in (-1, 1):
            box((ox + s * (w - inset) / 2, oy, h - drop + .06), (inset, d, .12), wall)
            box((ox, oy + s * (d - inset) / 2, h - drop + .06), (w - 2 * inset, inset, .12), wall)
    box((ox, 255.4, h / 2), (w, .2, h), wall)
    box((ox, 255.53, 1.1), (1.2, .06, 2.2), wood)
    box((600.44, 255.594, 1.05), (.18, .068, .035), mats["metal_dark"])
    for y in (255.4, 264.6):
        shell.add_box((ox, y, h / 2), (w, .2, h), wall)
    for s in (-1, 1):
        box((ox + s * 3.9, oy, h / 2), (.2, d, h), wall)
        box((ox + s * 2.2, 255.54, 1.605), (3.2, .08, 3.21), mats["int_acoustic_slat"], 2.6)
        for i in range(20):
            box((ox + s * (.68 + .16 * i), 255.597, 1.605), (.045, .034, 3.21), wood)
    for x, width in ((596.725, 1.05), (600, .70), (603.275, 1.05)):
        box((x, 264.6, h / 2), (width, .2, h), wall)
    for x in (598.45, 601.55):
        box((x, 264.6, .47), (2.4, .2, .94), wall)
        box((x, 264.6, 3.155), (2.4, .2, .59), wall)
        box((x, 264.27, 3.05), (3, .04, .04), mats["metal_dark"])
        for s in (-1, 1):
            for i in range(3):
                decor.add_cylinder((x + s * (1.32 + .071 * i), 264.27 - .04 * (i % 2), 1.57),
                                   .059, .049, 2.94, 8, mats["int_curtain_navy"])

    def chair(x, y, yaw):
        seat = asset_lib.place_cc0("modern_arm_chair_01", (x, y, 0), col, variant="cream_walnut", yaw=yaw) if asset_lib else None
        if seat:
            seat.dimensions = (.95, .90, .95)
        else:
            box((x, y, .22), (.95, .9, .44), mats["stone_light"], rot_z=yaw)
            box((x - .37 * math.sin(yaw), y + .37 * math.cos(yaw), .695),
                (.95, .16, .51), mats["stone_light"], rot_z=yaw)

    for s in (-1, 1):
        x = ox + s * 2.75
        shell.add_box((x, 259.55, .4), (.9, 5.45, .8), wall)
        for i in range(4):
            chair(x, 257.3 + i * 1.5, -s * math.pi / 2)
        for y in (258.05, 259.55, 261.05):
            box((x, y, .47), (.5, .5, .06), wood)
            for dx in (-.20, .20):
                for dy in (-.20, .20):
                    box((x + dx, y + dy, .22), (.05, .05, .44), wood)
            for dy in (-.1, .1):
                decor.add_cylinder((x, y + dy, .51), .065, .073, .02, 8, mats["metal_white"])
                decor.add_cylinder((x, y + dy, .56), .032, .045, .08, 8, mats["metal_white"])
        chair(ox + s * .85, 263.55, 0)
    shell.add_box((ox, 263.55, .4), (2.65, .9, .8), wall)
    if asset_lib:
        table = asset_lib.place_cc0("chinese_tea_table", (ox, 263.55, 0), col, variant="dark_walnut")
        if table:
            table.dimensions = (.5, .5, .5)
            asset_lib.place_cc0("tea_set_01", (ox, 263.55, .5), col, variant="white_porcelain", scale=.85)
        asset_lib.place_cc0("modern_coffee_table_01", (601.95, 256.06, 0), col,
                            variant="dark_walnut_glass", yaw=math.pi / 2)
        decor.add_cylinder((597.13, 256.26, .17), .16, .22, .34, 14, mats["stone_light"])
        decor.add_cylinder((597.13, 256.26, .33), .20, .20, .02, 14, mats["pebble_dark"])
        asset_lib.place_cc0("pachira_aquatica_01", (597.2, 256.12, 0), col, yaw=.5)
    return [floor.build(), decor.build(), shell.build()]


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
