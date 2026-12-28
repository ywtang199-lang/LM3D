"""Sports zone generator: football pitch, running track oval, tensile canopy rostrum, flagpoles, basketball courts."""
from __future__ import annotations

import math
from typing import Any
import bpy
from .common import MeshBuilder
from .pavilion_rostrum_modules import (
    PavilionRostrumKit,
    build_flagpole_plaza,
    build_gullwing_rostrum,
)


def _oval_loop(cx: float, cy: float, straight_len: float, radius: float, segs_arc: int = 24) -> list[tuple[float, float]]:
    half_s = straight_len * 0.5
    pts: list[tuple[float, float]] = []
    # Top semicircle (+Y) from East (+X) to West (-X)
    for i in range(segs_arc + 1):
        a = (math.pi * i) / segs_arc
        pts.append((cx + math.cos(a) * radius, cy + half_s + math.sin(a) * radius))
    # Bottom semicircle (-Y) from West (-X) to East (+X)
    for i in range(segs_arc + 1):
        a = math.pi + (math.pi * i) / segs_arc
        pts.append((cx + math.cos(a) * radius, cy - half_s + math.sin(a) * radius))
    return pts


def build_sports_zone(
    layout: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mat_list = list(mats.values())

    # 1. Running track oval + football pitch + sky-blue outer apron
    tr = layout["sports"]["trackOval"]
    cx, cy = tr["center"]
    s_len = float(tr["straightLength"])
    pw = float(tr["pitchWidth"])
    r_in = float(tr["innerRadius"])
    tw = float(tr["trackWidth"])
    aw = float(tr["apronWidth"])

    mb_ground = MeshBuilder("GROUND_SPORTS_FIELD", col, mat_list)
    # Slight Z layering (2cm steps) prevents z-fighting on all viewing distances
    apron_in = _oval_loop(cx, cy, s_len, r_in + tw, 28)
    apron_out = _oval_loop(cx, cy, s_len, r_in + tw + aw, 28)
    mb_ground.add_ring_strip_z(apron_in, apron_out, 0.025, mats["apron_blue"], closed=True, uv_repeat_along=14.0)

    # Extra blue straight edge pockets along East & West straights (matches aerial_real_oblique.jpg)
    mb_ground.add_box_bounds(cx - r_in - tw - aw, cx + r_in + tw + aw, cy - s_len * 0.5 - 2.0, cy + s_len * 0.5 + 2.0, -0.02, 0.015, mats["apron_blue"], 12.0)

    # Infield turf apron inside track oval
    infield_pts = _oval_loop(cx, cy, s_len, r_in + 0.15, 28)
    mb_ground.add_filled_poly_z(infield_pts, 0.032, mats["lawn"], tile_size=10.0)

    # Striped football pitch quad
    mb_ground.add_textured_quad_z(cx - pw * 0.5, cx + pw * 0.5, cy - s_len * 0.5, cy + s_len * 0.5, 0.048, mats["turf_pitch"])

    # Terracotta-red running track oval with 6 white lanes
    track_in = _oval_loop(cx, cy, s_len, r_in, 28)
    track_out = _oval_loop(cx, cy, s_len, r_in + tw, 28)
    mb_ground.add_ring_strip_z(track_in, track_out, 0.040, mats["track_red"], closed=True, uv_repeat_along=16.0)

    # Keep track oval crisp without stray protruding lawn rectangle
    # Subtle outer blue straight bumper on east & west sides
    mb_ground.add_box_bounds(cx - r_in - tw - aw, cx + r_in + tw + aw, cy - s_len * 0.5, cy + s_len * 0.5, -0.02, 0.022, mats["apron_blue"], 12.0)

    mb_courts = MeshBuilder("GROUND_BASKETBALL", col, mat_list)
    mb_hoops = MeshBuilder("COLLIDE_SPORTS_HOOPS", col, mat_list)
    mb_nets = MeshBuilder("DECOR_SPORTS_DETAILS", col, mat_list)

    # Football pitch corner flags + long-jump sandpit (blocking dugout_1/2 removed per Module 4 real photos!)
    for (fx_c, fy_c) in [
        (cx - pw * 0.45, cy - s_len * 0.46),
        (cx + pw * 0.45, cy - s_len * 0.46),
        (cx - pw * 0.45, cy + s_len * 0.46),
        (cx + pw * 0.45, cy + s_len * 0.46),
    ]:
        mb_nets.add_cylinder((fx_c, fy_c, 0.72), 0.025, 0.02, 1.45, 6, mats["metal_white"])
        mb_nets.add_box((fx_c + 0.22, fy_c, 1.28), (0.42, 0.02, 0.28), mats["rim_orange"], 1.0)
    # Dual long-jump sandpits & twin white takeoff lanes near SE track straight (v2_011926_08.jpg!)
    for l_off in (0.0, 2.8):
        mb_ground.add_box((cx + r_in - 3.6 - l_off, cy - 28.0, 0.046), (2.2, 8.6, 0.02), mats["sandpit"], 3.0)
        mb_ground.add_box((cx + r_in - 3.6 - l_off, cy - 12.0, 0.045), (1.15, 23.0, 0.018), mats["track_red"], 3.0)
        mb_ground.add_box((cx + r_in - 3.6 - l_off, cy - 23.5, 0.052), (1.15, 0.28, 0.02), mats["metal_white"], 1.0)

    # Basketball courts — 5 continuous short courts (BB_ALL, centers C = -63 + 26 * i)
    bb = layout["sports"]["basketballStrip"]
    bcx = float(bb["centerX"])
    bw = float(bb["width"])
    cl = float(bb["courtLength"])
    cw = float(bb["courtWidth"])

    for grp in bb["groups"]:
        y0, y1 = grp["yRange"]
        count = int(grp["count"])
        span = (y1 - y0) / count
        # Continuous sky-blue outer deck underneath courts (exact Y range, no ±0.6 overhang)
        mb_courts.add_box_bounds(bcx - bw * 0.5 - 0.6, bcx + bw * 0.5 + 0.6, y0, y1, -0.02, 0.026, mats["apron_blue"], 12.0)
        for i in range(count):
            court_cy = y0 + (i + 0.5) * span
            # Textured court quad: X -22.70..-7.70, Y C±12.60, Z 0.944 (local 0.044)
            mb_courts.add_textured_quad_z(
                bcx - cw * 0.5 - 0.8, bcx + cw * 0.5 + 0.8,
                court_cy - cl * 0.5, court_cy + cl * 0.5,
                0.044, mats["court_blue"],
            )
            # 10 hoops (s = -1 south / +1 north): base pole C+s*12.20, backboard face C+s*10.92,
            # rim C+s*10.66 at world Z=3.95 (local Z 3.05), radius 0.24.
            for side in (-1, 1):
                arm_dir = -side
                base_y = court_cy + side * 12.20
                board_face_y = court_cy + side * 10.92
                board_mid_y = court_cy + side * 10.945
                rim_y = court_cy + side * 10.66
                # Green pole + small neat blocking base in COLLIDE_SPORTS_HOOPS; arm in DECOR
                mb_hoops.add_box((bcx, base_y, 1.6), (0.24, 0.24, 3.2), mats["hoop_green"], 2.0)
                mb_hoops.add_box((bcx, base_y, 0.08), (0.34, 0.34, 0.16), mats["hoop_green"], 2.0)
                mb_nets.add_box((bcx, base_y + arm_dir * 0.65, 3.1), (0.18, 1.3, 0.18), mats["hoop_green"], 2.0)
                # Tempered glass backboard with red shooter's target square + hoop net ring!
                mb_nets.add_textured_panel_y(
                    bcx - 0.92, bcx + 0.92, board_face_y, 2.86, 3.94,
                    mats["backboard"], facing="-Y" if side == 1 else "+Y",
                )
                mb_nets.add_box((bcx, board_mid_y, 3.4), (1.84, 0.05, 1.08), mats["glass_rail"], 2.0)
                mb_nets.add_box((bcx, board_mid_y, 2.86), (1.88, 0.08, 0.08), mats["metal_white"], 1.5)
                mb_nets.add_box((bcx, board_mid_y, 3.94), (1.88, 0.08, 0.08), mats["metal_white"], 1.5)
                # Orange rim + subtle white tapered net ring
                mb_nets.add_cylinder((bcx, rim_y, 3.05), 0.24, 0.24, 0.06, 12, mats["rim_orange"], cap_ends=False)
                mb_nets.add_cylinder((bcx, rim_y, 2.80), 0.14, 0.22, 0.44, 10, mats["goal_net"], cap_ends=False)
        # 6 slim court floodlight poles at X = -7.50, with small pole base colliders
        for ly_c in (-74.0, -52.0, -26.0, 2.0, 28.0, 52.0):
            pole_x = -7.50
            mb_hoops.add_cylinder((pole_x, ly_c, 4.6), 0.10, 0.06, 9.2, 6, mats["metal_white"])
            mb_hoops.add_box((pole_x, ly_c, 0.12), (0.34, 0.34, 0.24), mats["metal_white"], 2.0)
            mb_nets.add_box((pole_x - 0.34, ly_c, 9.15), (0.75, 0.28, 0.18), mats["metal_dark"], 1.0)
            mb_nets.add_box((pole_x - 0.47, ly_c, 9.04), (0.58, 0.22, 0.08), mats["lamp_glow"], 1.0)

    # Elevate the entire western sports complex (track, pitch, rostrum, flagpoles, courts, hoops, lights)
    # onto the +0.90m raised terrace ("高半个身子") matching aerial_real_oblique.jpg!
    tz = float(tr.get("terraceHeight", 0.90))
    mb_ground.translate_z(tz)
    mb_courts.translate_z(tz)

    # Watertight raised terrace deck (bottom anchored at -0.04m) + gentle grassy embankments + 5 stone pedestrian ramps!
    bb_east = bcx + bw * 0.5 + 0.6  # -7.2
    bb_west = bcx - bw * 0.5 - 0.6  # -23.2
    mb_ground.add_box_bounds(-105.0, bb_west, -84.2, 60.6, -0.04, tz, mats["lawn"], 8.0)
    mb_ground.add_box_bounds(bb_west, bb_east, -76.0, 54.0, -0.04, tz, mats["lawn"], 8.0)

    # East slope alongside reflecting pool (stops cleanly at x=-4.96, clear of pool coping x=-4.88!)
    mb_ground.add_slope_slab(bb_east, -4.96, -76.0, -53.8, tz, 0.005, mats["lawn"], tile_size=6.0, axis="x")
    mb_ground.add_box_bounds(bb_east - 0.22, bb_east + 0.02, -76.0, -53.8, tz, tz + 0.07, mats["stone_light"], 3.0)
    # Gentle south stone access ramp next to south gate plaza & reflecting pool
    mb_ground.add_slope_slab(bb_east, -4.96, -76.0, -72.8, tz + 0.015, 0.012, mats["paving_courtyard"], tile_size=3.0, axis="x")

    # East grassy embankment north of reflecting pool (y=-53.8..+54.6) dropping smoothly over 4.8m (~10.6 deg)
    # interrupted by 5 crisp pale-grey granite sloped pedestrian ramps connecting to courtyard walkways & 晨池!
    slope_east_x = bb_east + 4.8  # -2.4
    ramp_ys = [-49.0, -22.5, -5.5, 19.5, 42.5]
    ramp_half = 1.6
    cur_y = -53.8
    for ry in ramp_ys:
        if ry - ramp_half > cur_y:
            mb_ground.add_slope_slab(bb_east, slope_east_x, cur_y, ry - ramp_half, tz, 0.005, mats["lawn"], tile_size=6.0, axis="x")
            mb_ground.add_box_bounds(bb_east - 0.22, bb_east + 0.02, cur_y, ry - ramp_half, tz, tz + 0.06, mats["stone_light"], 3.0)
        mb_ground.add_slope_slab(bb_east, slope_east_x, ry - ramp_half, ry + ramp_half, tz + 0.015, 0.015, mats["paving_courtyard"], tile_size=3.0, axis="x")
        # Low stone side kerbs flanking each sloped ramp
        for ky in (ry - ramp_half - 0.08, ry + ramp_half + 0.08):
            mb_ground.add_slope_slab(bb_east, slope_east_x, ky - 0.08, ky + 0.08, tz + 0.08, 0.06, mats["stone_light"], tile_size=2.5, axis="x")
        cur_y = ry + ramp_half
    if cur_y < 54.0:
        mb_ground.add_slope_slab(bb_east, slope_east_x, cur_y, 54.0, tz, 0.005, mats["lawn"], tile_size=6.0, axis="x")
        mb_ground.add_box_bounds(bb_east - 0.22, bb_east + 0.02, cur_y, 54.0, tz, tz + 0.06, mats["stone_light"], 3.0)

    # North embankment slopes (west/east edges drop to z=0; central strip [-90.5,-23.2] extends
    # cleanly to the NW_COMPLEX terrace seam at Y=63.05 at Z=0.90)
    mb_ground.add_slope_slab(-105.0, -90.5, 60.6, 65.4, tz, 0.005, mats["lawn"], tile_size=6.0, axis="y")
    mb_ground.add_box_bounds(-90.5, -23.2, 60.6, 63.05, -0.04, tz, mats["lawn"], 8.0)
    # Round 2 W1-B §1.2: crisp Z=0.925 pale-stone arc apron between the north track outer arc
    # (center (cx, cy + straightLength/2) = (-59, 25), R = 34.8 = r_in + tw + aw) and the foot of
    # the 12-step NW grand stairs (X -75..-65, Y 59.33) / east ramp lower landing (X -64..-62,
    # Y 60.25). It never cuts into the blue track apron. The old X -57.6..-39.4 bridge pad is gone.
    arc_cx = cx
    arc_cy = cy + s_len * 0.5
    arc_r = r_in + tw + aw  # 34.8 m blue apron outer radius

    def _arc_y(xq: float) -> float:
        dxq = xq - arc_cx
        return arc_cy + math.sqrt(max(0.0, arc_r * arc_r - dxq * dxq))

    def _add_apron_slab(pts: list[tuple[float, float]], z_top: float, mat) -> None:
        """Closed 25 mm stone slab (robust outward normals) raised from terrace Z=0.90."""
        z_bot = z_top - 0.025
        top_v = [mb_ground.bm.verts.new((x, y, z_top)) for x, y in pts]
        bot_v = [mb_ground.bm.verts.new((x, y, z_bot)) for x, y in pts]
        idx = mb_ground._mat_idx(mat)
        faces = [mb_ground.bm.faces.new(top_v), mb_ground.bm.faces.new(list(reversed(bot_v)))]
        n_p = len(pts)
        for i_p in range(n_p):
            j_p = (i_p + 1) % n_p
            faces.append(mb_ground.bm.faces.new((bot_v[i_p], bot_v[j_p], top_v[j_p], top_v[i_p])))
        for f in faces:
            f.material_index = idx
            for lp in f.loops:
                co = lp.vert.co
                lp[mb_ground.uv_layer].uv = (co.x / 2.0, co.y / 2.0)
        mb_ground.bm.normal_update()

    for (ax0, ax1, y_top) in (
        (-75.0, -65.0, 59.33),   # foot of the 12-step NW grand stairs
        (-65.0, -64.0, 63.05),   # slot between stair east cheek and ramp lower landing
        (-64.0, -62.0, 60.25),   # south edge of the east ramp lower landing
    ):
        n_ap = max(2, int(math.ceil((ax1 - ax0) / 0.40)))
        ap_pts = []
        for k_ap in range(n_ap + 1):
            xk = ax0 + (ax1 - ax0) * k_ap / n_ap
            ap_pts.append((xk, _arc_y(xk)))
        ap_pts.extend([(ax1, y_top), (ax0, y_top)])
        _add_apron_slab(ap_pts, tz + 0.025, mats["stone_light"])
    # East flank of NW_COMPLEX terrace bridge drops gently east toward courtyard & north service road
    mb_ground.add_slope_slab(-23.2, -18.4, 59.4, 63.05, tz, 0.005, mats["lawn"], tile_size=6.0, axis="x")
    mb_ground.add_slope_slab(bb_west, bb_east, 54.0, 59.4, tz, 0.005, mats["lawn"], tile_size=6.0, axis="y")
    # South embankment slopes (clear of guard booth at y=-84.0..-88.4!)
    mb_ground.add_slope_slab(-105.0, bb_west, -89.0, -84.2, 0.005, tz, mats["lawn"], tile_size=6.0, axis="y")
    mb_ground.add_slope_slab(bb_west, bb_east, -81.0, -76.0, 0.005, tz, mats["lawn"], tile_size=6.0, axis="y")
    mb_ground.add_slope_slab(bb_west, bb_west + 4.8, -84.2, -76.0, tz, 0.005, mats["lawn"], tile_size=6.0, axis="x")
    # West embankment slope behind rostrum & bleachers (inside west fence x=-112)
    mb_ground.add_slope_slab(-109.5, -105.0, -84.2, 60.6, 0.005, tz, mats["lawn"], tile_size=6.0, axis="x")

    objs.append(mb_ground.build())
    objs.append(mb_courts.build())

    # Football goals at North & South ends of the pitch (crisp tubular frame + thin net bars)
    for side in (-1, 1):
        gy = cy + side * (s_len * 0.5 - 2.6)
        mb_nets.add_cylinder((cx - 3.66, gy, 1.22), 0.08, 0.08, 2.44, 8, mats["metal_white"])
        mb_nets.add_cylinder((cx + 3.66, gy, 1.22), 0.08, 0.08, 2.44, 8, mats["metal_white"])
        mb_nets.add_cylinder((cx, gy, 2.44), 0.08, 0.08, 7.45, 8, mats["metal_white"], rot_y=math.pi * 0.5)
        by = gy + side * 1.5
        mb_nets.add_box((cx - 3.66, by, 1.15), (0.06, 0.06, 2.3), mats["metal_white"], 1.0)
        mb_nets.add_box((cx + 3.66, by, 1.15), (0.06, 0.06, 2.3), mats["metal_white"], 1.0)
        mb_nets.add_box((cx, by, 2.32), (7.35, 0.06, 0.06), mats["metal_white"], 1.0)
        # Lightweight open-weave back cords (zero milky opaque blockage!)
        mb_nets.add_box((cx - 3.66, 0.5 * (gy + by), 2.38), (0.04, 1.5, 0.04), mats["metal_white"], 1.0)
        mb_nets.add_box((cx + 3.66, 0.5 * (gy + by), 2.38), (0.04, 1.5, 0.04), mats["metal_white"], 1.0)
        for nx in range(-3, 4):
            mb_nets.add_box((cx + nx * 1.05, by, 1.15), (0.025, 0.025, 2.3), mats["goal_net"], 1.0)
        for nz in (0.6, 1.2, 1.8):
            mb_nets.add_box((cx, by, nz), (7.32, 0.025, 0.025), mats["goal_net"], 1.0)

    # 4 tall white stadium floodlight masts with wide multi-lamp LED arrays (field_flagpoles_sunset.webp & aerial_real_oblique.jpg!)
    for (lx, ly) in [
        (cx - r_in - tw - 2.5, cy - s_len * 0.5 + 4.0),
        (cx - r_in - tw - 2.5, cy + s_len * 0.5 - 4.0),
        (cx + r_in + tw + 2.8, cy - s_len * 0.5 + 4.0),
        (cx + r_in + tw + 2.8, cy + s_len * 0.5 - 4.0),
    ]:
        mb_hoops.add_cylinder((lx, ly, 9.5), 0.28, 0.14, 19.0, 8, mats["metal_white"])
        face_x = 0.28 if lx < cx else -0.28
        mb_nets.add_box((lx, ly, 19.1), (0.65, 3.1, 1.65), mats["metal_dark"], 1.5)
        for dy_l in (-1.05, -0.35, 0.35, 1.05):
            for dz_l in (-0.38, 0.38):
                mb_nets.add_box((lx + face_x, ly + dy_l, 19.1 + dz_l), (0.14, 0.54, 0.56), mats["lamp_glow"], 1.0)

    # 2. Module 4 Gull-Wing / Twin-Bay Fan-Truss Rostrum Canopy, Stairs, Bleachers & Flagpole Dais
    pr_kit = PavilionRostrumKit(mats)
    objs.extend(build_gullwing_rostrum(layout, mats, col, pr_kit, terrace_z=tz))
    objs.extend(build_flagpole_plaza(layout, mats, col, pr_kit, terrace_z=tz))

    for mb_elev in (mb_hoops, mb_nets):
        mb_elev.translate_z(tz)

    objs.append(mb_hoops.build())
    objs.append(mb_nets.build())
    return objs
