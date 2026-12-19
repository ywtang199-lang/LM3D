"""Campus environment generator aligned with real Lushan Meixihu HS photos & user corrections."""
from __future__ import annotations

import math
import random
from typing import Any
import bpy
from .common import MeshBuilder


def _add_sika_deer(mb: MeshBuilder, x: float, y: float, z: float, yaw: float, lying: bool, mats: dict[str, bpy.types.Material]) -> None:
    """Stylized orange-and-white-spotted sika deer sculpture (supp_01.webp!)."""
    cos_a, sin_a = math.cos(yaw), math.sin(yaw)

    def pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (x + lx * cos_a - ly * sin_a, y + lx * sin_a + ly * cos_a, z + lz)

    body_z = 0.34 if lying else 0.76
    mb.add_box(pt(0.0, 0.0, body_z), (0.98, 0.40, 0.36), mats["deer_orange"], 1.5, rot_z=yaw)
    # White spot accents on flanks
    for sx, sy, sz in [(-0.22, 0.20, 0.08), (0.14, 0.20, 0.05), (-0.06, -0.20, 0.06), (0.24, -0.20, 0.02)]:
        mb.add_icosphere(pt(sx, sy, body_z + sz), (0.06, 0.03, 0.05), 1, mats["metal_white"], smooth=True)
    # Neck & head
    neck_z = body_z + (0.36 if lying else 0.42)
    mb.add_box(pt(0.42, 0.0, neck_z), (0.20, 0.18, 0.56), mats["deer_orange"], 1.5, rot_z=yaw, rot_y=0.25)
    head_z = neck_z + 0.28
    mb.add_box(pt(0.56, 0.0, head_z), (0.36, 0.18, 0.20), mats["deer_orange"], 1.5, rot_z=yaw)
    # Antlers
    for sy in (-0.08, 0.08):
        mb.add_cylinder(pt(0.52, sy, head_z + 0.24), 0.022, 0.015, 0.34, 5, mats["stone_warm"], rot_x=sy * 2.4)
    # Legs
    if not lying:
        for lx, ly in [(-0.34, -0.14), (-0.34, 0.14), (0.34, -0.14), (0.34, 0.14)]:
            mb.add_cylinder(pt(lx, ly, 0.36), 0.05, 0.038, 0.72, 6, mats["deer_orange"])


def _add_organic_shrub_bed(mb: MeshBuilder, x: float, y: float, length_x: float, rng: random.Random, mats: dict[str, bpy.types.Material]) -> None:
    """Natural layered purple loropetalum + green mound + pink blossom bed (replaces boxy green cubes!)."""
    palette = [mats["shrub"], mats["loropetalum"], mats["foliage_b"], mats["shrub"]]
    n = max(3, int(round(length_x / 1.15)))
    for i in range(n):
        ox = -length_x * 0.45 + i * (length_x * 0.9 / max(1, n - 1))
        oy = rng.uniform(-0.28, 0.28)
        m = mats["loropetalum"] if i % 3 == 1 else rng.choice(palette)
        mb.add_icosphere((x + ox, y + oy, rng.uniform(0.32, 0.48)), (rng.uniform(0.62, 0.95), rng.uniform(0.55, 0.85), rng.uniform(0.38, 0.56)), 1, m, smooth=True)
        if rng.random() > 0.55:
            mb.add_icosphere((x + ox + 0.15, y + oy, 0.66), (0.28, 0.26, 0.18), 1, mats["blossom_pink"], smooth=True)


def build_environment(
    layout: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mat_list = list(mats.values())
    rng = random.Random(2026)

    bounds = layout["meta"]["worldBounds"]
    ext = bounds["groundExtent"]
    fence = bounds["fence"]

    # 1. Ground plane, campus lawns, paved avenues, outer roads
    mb_gnd = MeshBuilder("GROUND_CAMPUS", col, mat_list)
    mb_gnd.add_box_bounds(ext["minX"], ext["maxX"], ext["minY"], ext["maxY"], -0.5, -0.04, mats["outer_ground"], 28.0)
    mb_gnd.add_box_bounds(fence["minX"], fence["maxX"], fence["minY"], fence["maxY"], -0.04, 0.0, mats["lawn"], 12.0)

    for r in layout["roads"]:
        x0, y0, x1, y1 = r["rect"]
        m_key = r["material"]
        if m_key == "asphalt":
            mat, z_top, tile = mats["asphalt"], 0.012, 10.0
        elif m_key == "plaza":
            mat, z_top, tile = mats["paving_courtyard"], 0.022, 4.5
        else:
            mat, z_top, tile = mats["paving_courtyard"], 0.020, 4.5
        mb_gnd.add_box_bounds(x0, x1, y0, y1, -0.02, z_top, mat, tile)

    # Red-brick courtyard walkways between teaching wings B1..B6 with pale stone curb borders (supp_13.png!)
    for wy in (-45.5, -18.5, 6.5, 31.5, 57.5):
        mb_gnd.add_box_bounds(24.0, 74.0, wy - 1.55, wy + 1.55, -0.01, 0.032, mats["paving_red"], 3.2)
        mb_gnd.add_box_bounds(24.0, 74.0, wy - 1.72, wy - 1.55, -0.01, 0.046, mats["stone_light"], 2.5)
        mb_gnd.add_box_bounds(24.0, 74.0, wy + 1.55, wy + 1.72, -0.01, 0.046, mats["stone_light"], 2.5)
    # Diagonal garden paths inside West greenbelt strip (kept strictly west of the wide campus avenue!)
    for (py0, py1) in [(-46.0, -34.0), (-22.0, -10.0), (2.0, 14.0)]:
        dx, dy = 12.0, py1 - py0
        ang = math.atan2(dy, dx)
        ln = math.hypot(dx, dy)
        mb_gnd.add_box((5.2, 0.5 * (py0 + py1), 0.015), (ln, 2.2, 0.035), mats["paving_courtyard"], 4.0, rot_z=ang)
    # Smooth plaza connector linking West track road, reflecting pond & wide B6 entrance avenue
    mb_gnd.add_box_bounds(-12.0, 24.0, -76.0, -50.0, -0.02, 0.020, mats["paving_courtyard"], 4.5)

    # Subtle white dashed lane markings on outer asphalt roads
    for x in range(-175, 185, 16):
        mb_gnd.add_box((x, -102.0, 0.02), (6.0, 0.25, 0.01), mats["road_line"], 2.0)
        mb_gnd.add_box((x, 104.0, 0.02), (6.0, 0.25, 0.01), mats["road_line"], 2.0)
    for y in range(-95, 95, 16):
        mb_gnd.add_box((-124.0, y, 0.02), (0.25, 6.0, 0.01), mats["road_line"], 2.0)
        mb_gnd.add_box((128.0, y, 0.02), (0.25, 6.0, 0.01), mats["road_line"], 2.0)

    objs.append(mb_gnd.build())

    # Reusable builders
    mb_pond_rim = MeshBuilder("COLLIDE_POND_RIM", col, mat_list)
    mb_water = MeshBuilder("WATER_REFLECTING_POND", col, mat_list)
    mb_decor = MeshBuilder("DECOR_CAMPUS_PROPS", col, mat_list)
    mb_props_col = MeshBuilder("COLLIDE_CAMPUS_PROPS", col, mat_list)

    # 2. Main Gate Reflecting Pool (supp_15.png & supp_02.gif: flush dark basalt coping, aligned behind electric gate, NO giant cones!)
    pond = layout["landmarks"]["reflectingPond"]
    pcx, pcy = pond["center"]
    pw, pd = pond["size"]
    rim_t = 0.38
    rim_h = 0.14  # low flush stone rim matching left & right grey plaza walkways!
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx + pw * 0.5 + rim_t, pcy - pd * 0.5 - rim_t, pcy - pd * 0.5, 0.0, rim_h, mats["pebble_dark"], 2.8)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx + pw * 0.5 + rim_t, pcy + pd * 0.5, pcy + pd * 0.5 + rim_t, 0.0, rim_h, mats["pebble_dark"], 2.8)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx - pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["pebble_dark"], 2.8)
    mb_pond_rim.add_box_bounds(pcx + pw * 0.5, pcx + pw * 0.5 + rim_t, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["pebble_dark"], 2.8)
    # Recessed dark slate bottom floor
    mb_decor.add_box_bounds(pcx - pw * 0.5, pcx + pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, -0.02, 0.04, mats["pebble_dark"], 3.0)
    # Subtle warm under-lip linear LED cove strip (glows cleanly at sunset/dusk!)
    mb_decor.add_box_bounds(pcx - pw * 0.5 + 0.06, pcx + pw * 0.5 - 0.06, pcy - pd * 0.5 + 0.06, pcy - pd * 0.5 + 0.11, 0.09, 0.11, mats["lamp_glow"], 2.0)
    mb_decor.add_box_bounds(pcx - pw * 0.5 + 0.06, pcx + pw * 0.5 - 0.06, pcy + pd * 0.5 - 0.11, pcy + pd * 0.5 - 0.06, 0.09, 0.11, mats["lamp_glow"], 2.0)
    # Mirror-calm dark water plane
    mb_water.add_textured_quad_z(pcx - pw * 0.5, pcx + pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.09, mats["water_pond"])
    # Delicate low pinpoint glowing fountain nozzles (matches teaching_wings_pond_dusk.jpg & supp_15.png!)
    for ix in (-4.0, -1.35, 1.35, 4.0):
        for iy in (-6.5, -2.2, 2.2, 6.5):
            nx, ny = pcx + ix, pcy + iy
            mb_decor.add_cylinder((nx, ny, 0.075), 0.10, 0.08, 0.06, 8, mats["metal_white"])
            mb_decor.add_cylinder((nx, ny, 0.115), 0.085, 0.07, 0.03, 10, mats["lamp_glow"])
            # Tiny whisper of water bubble/spray right above nozzle (subtle, not giant cones!)
            mb_decor.add_icosphere((nx, ny, 0.18), (0.09, 0.09, 0.07), 1, mats["water_spray"], smooth=True)

    # 2b. Iconic Motto Granite Boulder "学会生存 学会关心" right on the North bank of Reflecting Pool (supp_02.gif & supp_15.png!)
    mb_cfg = layout["landmarks"].get("mottoBoulder")
    if mb_cfg:
        mbx, mby = mb_cfg["center"]
        mbw, mbd, mbh = mb_cfg["size"]
        # Low pale-grey retaining curb behind water rim matching supp_02.gif!
        mb_props_col.add_box((mbx, mby - 1.3, 0.28), (pw + 1.0, 0.55, 0.56), mats["stone_light"], 3.0)
        mb_decor.add_box((mbx, mby + 0.5, 0.06), (pw + 2.0, 4.2, 0.12), mats["lawn"], 5.0)
        # Sculpted mottled grey boulder mound
        mb_props_col.add_icosphere((mbx, mby, mbh * 0.44), (mbw * 0.48, mbd * 0.56, mbh * 0.58), 2, mats["rock_grey"], smooth=False)
        mb_props_col.add_icosphere((mbx - 2.3, mby + 0.2, mbh * 0.30), (1.7, 1.25, 0.92), 1, mats["rock_grey"], smooth=False)
        mb_props_col.add_icosphere((mbx + 2.4, mby + 0.15, mbh * 0.32), (1.65, 1.2, 0.95), 1, mats["rock_grey"], smooth=False)
        # Crisp curved-front inscription panel facing South (-Y) across the reflecting pool!
        mb_decor.add_textured_panel_y(mbx - 2.85, mbx + 2.85, mby - mbd * 0.55 - 0.05, 0.62, 1.98, mats["motto_boulder"], facing="-Y")

    # 2c. REAL Morning Pond / Sunken Rockery Pond (晨池/沉池) RIGHT of the LAST (northernmost) basketball court (aerial_real_oblique.jpg + supp_04.gif!)
    mp = layout["landmarks"].get("morningPond")
    if mp:
        mcx, mcy = mp["center"]
        mpw, mpd = mp["size"]
        pond_pts = []
        n_seg = 14
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / n_seg
            rx = (mpw * 0.43) * (1.0 + 0.14 * math.sin(ang * 2.0 + 0.5))
            ry = (mpd * 0.42) * (1.0 + 0.12 * math.cos(ang * 3.0))
            pond_pts.append((mcx + math.cos(ang) * rx, mcy + math.sin(ang) * ry))
        mb_decor.add_filled_poly_z(pond_pts, 0.03, mats["pebble_dark"], tile_size=4.0)
        mb_water.add_filled_poly_z(pond_pts, 0.12, mats["water_pond"], tile_size=4.0)
        # Warm terracotta-ochre Danxia sandstone shoreline boulders & rockery waterfall (supp_04.gif!)
        rng_mp = random.Random(404)
        for i, (bx, by) in enumerate(pond_pts):
            rm = mats["danxia_rock"] if i % 3 != 0 else (mats["danxia_dark"] if i % 2 == 0 else mats["rock_moss"])
            mb_decor.add_icosphere((bx, by, 0.22 + rng_mp.uniform(-0.04, 0.14)),
                                   (rng_mp.uniform(0.7, 1.25), rng_mp.uniform(0.65, 1.15), rng_mp.uniform(0.42, 0.72)),
                                   1, rm, rot_z=rng_mp.uniform(0, math.pi), smooth=False)
        rx0, ry0 = mcx + 1.8, mcy + 4.8
        for (ox, oy, oz, rad, rkey) in [
            (0.0, 0.0, 1.15, (2.4, 2.0, 1.55), "danxia_rock"),
            (-1.4, 0.6, 0.92, (1.6, 1.4, 1.2), "danxia_dark"),
            (1.3, -0.5, 0.88, (1.5, 1.3, 1.1), "danxia_rock"),
            (-0.2, 0.4, 2.05, (1.5, 1.3, 1.35), "danxia_rock"),
            (0.7, 0.1, 2.45, (1.1, 0.95, 1.25), "danxia_dark"),
            (-0.9, -0.4, 1.65, (1.0, 0.9, 0.95), "rock_moss"),
        ]:
            mb_decor.add_icosphere((rx0 + ox, ry0 + oy, oz), rad, 1, mats[rkey], rot_z=rng_mp.uniform(0, math.pi), smooth=False)
        # Cascading waterfall ribbon into Morning Pond (supp_04.gif!)
        mb_decor.add_box((rx0 - 0.6, ry0 - 1.25, 1.08), (0.72, 0.20, 1.85), mats["water_spray"], 1.5, rot_x=0.45)
        mb_decor.add_icosphere((rx0 - 0.6, ry0 - 1.88, 0.16), (0.62, 0.45, 0.12), 1, mats["water_spray"], smooth=True)
        # Subtle orange koi swimming in Morning Pond
        for (kx, ky, ka) in [(mcx - 1.6, mcy - 1.5, 0.4), (mcx + 0.8, mcy - 3.0, 1.3), (mcx - 0.6, mcy + 0.4, -0.8)]:
            mb_decor.add_box((kx, ky, 0.095), (0.42, 0.12, 0.03), mats["koi_orange"], 1.0, rot_z=ka)
        # Lush framing shrubs overhanging Danxia rocks (supp_04.gif!)
        _add_organic_shrub_bed(mb_decor, mcx - 4.2, mcy - 7.5, 4.0, rng_mp, mats)
        _add_organic_shrub_bed(mb_decor, mcx + 3.2, mcy + 7.2, 4.2, rng_mp, mats)

    # 2d. East-South REAL Garden: Deer Pavilion Garden "鹿苑花园" (supp_01.webp, supp_03.gif, replacing old pond!)
    dg = layout["landmarks"].get("deerGarden")
    if dg:
        dcx, dcy = dg["center"]
        # Winding pale-stone garden walkway + stepping stones across lush lawn
        for k in range(10):
            t = k / 9.0
            px = dcx - 8.5 + t * 17.5
            py = dcy - 9.0 + math.sin(t * math.pi * 1.15) * 6.5 + t * 8.0
            mb_decor.add_box((px, py, 0.03), (2.2, 1.6, 0.05), mats["paving_courtyard"], 2.5, rot_z=0.35 * math.cos(t * math.pi))
        for sx, sy in [(dcx - 1.2, dcy - 6.8), (dcx + 0.2, dcy - 5.8), (dcx + 1.6, dcy - 5.1), (dcx + 2.8, dcy - 4.2)]:
            mb_decor.add_cylinder((sx, sy, 0.03), 0.36, 0.34, 0.05, 8, mats["concrete_dark"])
        # Square hipped dark-wood-shingle Pavilion "鹿苑凉亭" (supp_01.webp & supp_03.gif!)
        pvx, pvy = dcx + 1.2, dcy + 3.5
        mb_props_col.add_box((pvx, pvy, 0.14), (4.6, 4.6, 0.28), mats["stone_light"], 2.5)
        for ox, oy in [(-1.75, -1.75), (1.75, -1.75), (-1.75, 1.75), (1.75, 1.75)]:
            mb_props_col.add_box((pvx + ox, pvy + oy, 1.52), (0.44, 0.44, 2.56), mats["stone_light"], 2.0)
            # Subtle black-gold vertical couplet plaques on south pillars (supp_03.gif!)
            if oy < 0:
                mb_decor.add_box((pvx + ox, pvy + oy - 0.24, 1.58), (0.18, 0.04, 1.28), mats["couplet_black"], 1.0)
        # Built-in stone bench rails inside pavilion
        mb_props_col.add_box((pvx, pvy + 1.65, 0.56), (3.1, 0.50, 0.44), mats["stone_light"], 2.0)
        mb_props_col.add_box((pvx - 1.65, pvy, 0.56), (0.50, 2.8, 0.44), mats["stone_light"], 2.0)
        # Dark wooden eaves ring & hipped pyramid roof (4 layered tiers for crisp architectural bevel!)
        mb_decor.add_box((pvx, pvy, 2.86), (4.4, 4.4, 0.28), mats["pavilion_roof"], 2.5)
        mb_decor.add_cylinder((pvx, pvy, 3.65), 3.65, 0.18, 1.38, 4, mats["pavilion_roof"], rot_z=math.pi * 0.25)
        # 3 sculpted orange-and-white-spotted sika deer on garden lawn (supp_01.webp!)
        _add_sika_deer(mb_decor, dcx - 1.6, dcy - 2.6, 0.0, 0.45, lying=False, mats=mats)
        _add_sika_deer(mb_decor, dcx - 4.0, dcy - 1.2, 0.0, -0.55, lying=True, mats=mats)
        _add_sika_deer(mb_decor, dcx + 3.2, dcy - 2.0, 0.0, 2.35, lying=True, mats=mats)
        # Layered purple loropetalum, red maple & blooming garden mounds (supp_01.webp & supp_03.gif!)
        rng_dg = random.Random(707)
        _add_organic_shrub_bed(mb_decor, dcx - 5.2, dcy + 1.8, 5.2, rng_dg, mats)
        _add_organic_shrub_bed(mb_decor, dcx + 5.8, dcy + 2.2, 4.4, rng_dg, mats)
        _add_organic_shrub_bed(mb_decor, dcx - 4.0, dcy - 6.8, 5.6, rng_dg, mats)
        _add_organic_shrub_bed(mb_decor, dcx + 4.8, dcy - 6.4, 4.8, rng_dg, mats)
        # Delicate red Japanese maple accents beside pavilion
        for (mx_r, my_r) in [(pvx + 3.4, pvy - 0.8), (pvx - 3.6, pvy - 2.4)]:
            mb_decor.add_cylinder((mx_r, my_r, 1.1), 0.08, 0.05, 2.2, 6, mats["bark"])
            mb_decor.add_icosphere((mx_r, my_r, 2.5), (1.1, 1.0, 0.72), 1, mats["maple_red"], smooth=True)

    objs.append(mb_pond_rim.build())
    objs.append(mb_water.build())

    # 3. Single-story open ground-level red-brick pergola walkways ONLY (NO 2nd-floor skybridge! supp_06.png!)
    mb_pcol = MeshBuilder("COLLIDE_PERGOLA_PILLARS", col, mat_list)
    mb_proof = MeshBuilder("DECOR_PERGOLA_ROOF", col, mat_list)
    for cor in layout["corridors"]:
        cx_c = float(cor["x"])
        cw_c = float(cor["width"])
        ch_c = float(cor["height"])
        for seg in cor["segments"]:
            ys, ye = float(seg["yStart"]), float(seg["yEnd"])
            ln = ye - ys
            ym = 0.5 * (ys + ye)
            n_bays = max(2, int(round(ln / 4.2)))
            for i in range(n_bays + 1):
                py = ys + (i / n_bays) * ln
                mb_pcol.add_box((cx_c - cw_c * 0.44, py, ch_c * 0.5), (0.48, 0.48, ch_c), mats["brick_warm"], 2.5)
                mb_pcol.add_box((cx_c + cw_c * 0.44, py, ch_c * 0.5), (0.48, 0.48, ch_c), mats["brick_warm"], 2.5)
            mb_proof.add_box((cx_c - cw_c * 0.44, ym, ch_c + 0.35), (0.52, ln + 0.3, 0.72), mats["brick_warm"], 3.5)
            mb_proof.add_box((cx_c + cw_c * 0.44, ym, ch_c + 0.35), (0.52, ln + 0.3, 0.72), mats["brick_warm"], 3.5)
            n_raf = max(6, int(ln / 0.85))
            for k in range(n_raf):
                ry = ys + (k + 0.5) * (ln / n_raf)
                mb_proof.add_box((cx_c, ry, ch_c + 0.52), (cw_c, 0.14, 0.24), mats["wood_trim"], 2.0)

    objs.append(mb_pcol.build())
    objs.append(mb_proof.build())

    # 4. Gate, Fence, White Guard Booth (supp_15.png), Garbage Station (NO shed between B5 & B6! supp_12.png!)
    mb_gate = MeshBuilder("COLLIDE_GATE_AND_FENCE", col, mat_list)

    # Top-left Garbage Station House (aerial_real_oblique.jpg + supp_09.png — upgraded ribbed metallic rolling shutters!)
    gs_cfg = layout["landmarks"].get("garbageStation")
    if gs_cfg:
        gbx, gby = gs_cfg["center"]
        gbw, gbd, gbh = gs_cfg["size"]
        mb_gate.add_box((gbx, gby, gbh * 0.5), (gbw, gbd, gbh), mats["brick_warm"], 3.2)
        mb_gate.add_box((gbx, gby, gbh + 0.20), (gbw + 0.85, gbd + 0.85, 0.40), mats["roof_dark"], 3.5)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 1.6, 0.03), (gbw + 1.4, 3.2, 0.06), mats["concrete_dark"], 3.0)
        for dx_s in (-2.0, 2.0):
            mb_decor.add_textured_panel_y(gbx + dx_s - 1.25, gbx + dx_s + 1.25, gby - gbd * 0.5 - 0.05, 0.06, 2.52, mats["shutter_door"], facing="-Y")
        for k, bmat in enumerate((mats["bin_blue"], mats["bin_green"], mats["concrete_dark"], mats["bin_green"])):
            mb_decor.add_box((gbx - 3.6 + k * 0.72, gby - gbd * 0.5 - 0.9, 0.50), (0.56, 0.56, 0.98), bmat, 1.0)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 0.04, 2.98), (6.4, 0.06, 0.36), mats["metal_dark"], 1.5)

    # Iconic South Main Gate, Sign Wall, White Guard Booth & Silver X-Lattice Electric Gate (supp_14.png, supp_15.png!)
    mg = layout["landmarks"]["mainGate"]
    gx0, gx1 = mg["openingXRange"]
    fy = float(mg["fenceY"])
    swx, swy = mg["signWallCenter"]
    sww, swd, swh = mg["signWallSize"]

    mb_gate.add_box((swx, swy, swh * 0.5), (sww, swd, swh), mats["stone_light"], 3.5)
    mb_decor.add_textured_panel_y(swx - sww * 0.48, swx + sww * 0.48, swy - swd * 0.5 - 0.04, 0.25, swh - 0.15, mats["school_sign"], facing="-Y")
    mb_gate.add_cylinder((swx - sww * 0.5 - 1.2, swy, 2.1), 0.95, 1.2, 4.2, 16, mats["stone_light"], rot_y=-0.10)
    mb_gate.add_box((swx + sww * 0.5 + 0.9, swy + 0.1, 2.05), (1.3, 1.2, 4.1), mats["navy_accent"], 2.5)
    for k, fh_fin in enumerate((3.9, 3.6, 3.25)):
        mb_gate.add_box((swx + sww * 0.5 + 2.1 + k * 0.95, swy + 0.1, fh_fin * 0.5), (0.65, 1.15, fh_fin), mats["stone_light"], 2.5)
    mb_decor.add_box((swx, swy - 1.0, 0.28), (sww + 1.4, 1.1, 0.56), mats["shrub"], 2.5)

    # White rectangular framed Guard Booth (门卫室) on LEFT of sliding gate (supp_15.png!)
    gb_c = mg.get("guardBoothCenter")
    if gb_c:
        gbx2, gby2 = gb_c
        gbw2, gbd2, gbh2 = mg["guardBoothSize"]
        mb_gate.add_box((gbx2, gby2, gbh2 * 0.5), (gbw2, gbd2, gbh2), mats["stone_light"], 3.0)
        mb_gate.add_box((gbx2, gby2, gbh2 + 0.14), (gbw2 + 0.55, gbd2 + 0.55, 0.28), mats["stone_light"], 3.0)
        # Wide dark-framed glazed observation windows facing South & East
        mb_decor.add_box((gbx2, gby2 - gbd2 * 0.5 - 0.04, 1.55), (gbw2 - 1.4, 0.08, 1.85), mats["glass_blue"], 2.0)
        mb_decor.add_box((gbx2 + gbw2 * 0.5 + 0.04, gby2, 1.55), (0.08, gbd2 - 1.4, 1.85), mats["glass_blue"], 2.0)
        mb_decor.add_box((gbx2 + gbw2 * 0.5 + 0.06, gby2 - gbd2 * 0.5 + 0.55, 2.0), (0.14, 0.14, 2.4), mats["metal_dark"], 1.0)

    # Silver X-lattice retractable electric gate spanning main opening (supp_14.png & supp_15.png!)
    n_gate = 13
    g_start = gx0 + 0.4
    g_step = (gx1 - 1.6 - g_start) / n_gate
    for k in range(n_gate + 1):
        kx = g_start + k * g_step
        mb_decor.add_box((kx, fy, 0.88), (0.10, 0.46, 1.68), mats["metal_white"], 1.5)
        mb_decor.add_box((kx, fy, 1.74), (0.12, 0.48, 0.08), mats["rim_orange"], 1.0)
        if k < n_gate:
            mx = kx + g_step * 0.5
            mb_decor.add_box((mx, fy - 0.18, 0.90), (g_step * 1.15, 0.04, 0.08), mats["metal_white"], 1.0, rot_y=0.72)
            mb_decor.add_box((mx, fy - 0.18, 0.90), (g_step * 1.15, 0.04, 0.08), mats["metal_white"], 1.0, rot_y=-0.72)

    # Perimeter Campus Fence (brick piers + low base; East road next to Deer Garden uses white diagonal louver fence from supp_01.webp!)
    def add_fence_run(x_a: float, y_a: float, x_b: float, y_b: float, white_diag: bool = False) -> None:
        dist = math.hypot(x_b - x_a, y_b - y_a)
        steps = max(1, int(round(dist / 6.0)))
        dx, dy = (x_b - x_a) / steps, (y_b - y_a) / steps
        ang = math.atan2(dy, dx)
        for i in range(steps):
            mx = x_a + (i + 0.5) * dx
            my = y_a + (i + 0.5) * dy
            seg = dist / steps
            mb_gate.add_box((mx, my, 0.42), (seg, 0.34, 0.84), mats["brick_warm"], 3.0, rot_z=ang)
            if white_diag:
                # Crisp white diagonal-louver steel fence matching supp_01.webp background!
                mb_decor.add_box((mx, my, 1.48), (seg, 0.06, 0.08), mats["metal_white"], 2.0, rot_z=ang)
                mb_decor.add_box((mx, my, 2.05), (seg, 0.06, 0.08), mats["metal_white"], 2.0, rot_z=ang)
                mb_decor.add_box((mx, my, 0.92), (seg, 0.06, 0.08), mats["metal_white"], 2.0, rot_z=ang)
                for kd in range(6):
                    off_l = -seg * 0.4 + kd * (seg * 0.8 / 5.0)
                    mb_decor.add_box((mx + off_l * math.cos(ang), my + off_l * math.sin(ang), 1.48), (0.06, 0.05, 1.25), mats["metal_white"], 1.0, rot_z=ang, rot_x=0.52)
            else:
                mb_gate.add_box((mx, my, 1.45), (seg, 0.10, 1.25), mats["metal_dark"], 3.0, rot_z=ang)
            px = x_a + i * dx
            py = y_a + i * dy
            mb_gate.add_box((px, py, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.5)
        mb_gate.add_box((x_b, y_b, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.5)

    fx0, fx1, fy0, fy1 = fence["minX"], fence["maxX"], fence["minY"], fence["maxY"]
    add_fence_run(fx0, fy0, gx0 - 7.8, fy0)  # South-West
    add_fence_run(swx + sww * 0.5 + 4.8, fy0, fx1, fy0)  # South-East
    add_fence_run(fx0, fy1, fx1, fy1)  # North
    add_fence_run(fx0, fy0, fx0, fy1)  # West
    add_fence_run(fx1, fy0, fx1, fy1, white_diag=True)  # East road white diagonal-louver fence (supp_01.webp!)

    objs.append(mb_gate.build())

    # 5. Campus Motto Wall "做豪迈的中国人" moved OFF B1 dormitory to South-West perimeter lawn (supp_07.png!)
    mw = layout["landmarks"].get("mottoWall")
    if mw:
        mwx, mwy = mw["center"]
        mww, mwd, mwh = mw["size"]
        mb_props_col.add_box((mwx, mwy, mwh * 0.5), (mww, mwd, mwh), mats["stone_light"], 3.0)
        mb_decor.add_textured_panel_y(mwx - mww * 0.48, mwx + mww * 0.48, mwy + mwd * 0.5 + 0.04, 0.42, mwh - 0.30, mats["motto_wall"], facing="+Y")
        mb_decor.add_textured_panel_y(mwx - mww * 0.48, mwx + mww * 0.48, mwy - mwd * 0.5 - 0.04, 0.42, mwh - 0.30, mats["motto_wall"], facing="-Y")
        _add_organic_shrub_bed(mb_decor, mwx, mwy + 0.9, mww, rng, mats)

    # 6. Stylized Forked Multi-Crown Trees, Organic Flowerbeds, Lamps, Notice Boards, Bike Shelter, Benches
    mb_trees = MeshBuilder("INST_TREES_AND_SHRUBS", col, mat_list)

    def add_tree(tx: float, ty: float, scale: float = 1.0, with_pit: bool = False) -> None:
        h_trunk = 3.1 * scale
        if with_pit:
            mb_trees.add_box((tx, ty, 0.08), (1.75 * scale, 1.75 * scale, 0.16), mats["stone_light"], 2.0)
            mb_trees.add_box((tx, ty, 0.14), (1.42 * scale, 1.42 * scale, 0.08), mats["lawn"], 2.0)
        mb_trees.add_cylinder((tx, ty, h_trunk * 0.5), 0.22 * scale, 0.13 * scale, h_trunk, 7, mats["bark"])
        mb_trees.add_cylinder((tx + 0.35 * scale, ty + 0.18 * scale, h_trunk * 0.88), 0.09 * scale, 0.06 * scale, 1.2 * scale, 5, mats["bark"], rot_y=0.52, rot_z=0.35)
        mb_trees.add_cylinder((tx - 0.32 * scale, ty - 0.22 * scale, h_trunk * 0.84), 0.08 * scale, 0.05 * scale, 1.1 * scale, 5, mats["bark"], rot_y=-0.48, rot_z=-0.4)
        mb_trees.add_icosphere((tx, ty, h_trunk + 1.15 * scale), (1.95 * scale, 1.85 * scale, 1.15 * scale), 2, mats["foliage_c"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx, ty, h_trunk + 1.85 * scale), (1.85 * scale, 1.72 * scale, 1.25 * scale), 2, rng.choice([mats["foliage_a"], mats["foliage_b"]]), rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx + 0.88 * scale, ty + 0.42 * scale, h_trunk + 1.48 * scale), (1.28 * scale, 1.18 * scale, 0.96 * scale), 2, mats["foliage_b"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.78 * scale, ty - 0.50 * scale, h_trunk + 2.12 * scale), (1.18 * scale, 1.12 * scale, 0.92 * scale), 2, mats["foliage_b"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.25 * scale, ty + 0.82 * scale, h_trunk + 1.68 * scale), (1.10 * scale, 1.05 * scale, 0.88 * scale), 2, mats["foliage_a"], rot_z=rng.uniform(0, math.pi), smooth=True)

    tree_coords: list[tuple[float, float, float]] = []
    # West greenbelt park trees (kept cleanly WEST of x=10.5 so the boulevard to teaching buildings is 9m+ wide!)
    for ty in range(-44, 34, 12):
        tree_coords.append((rng.uniform(3.2, 7.0), ty + rng.uniform(-2.0, 2.0), rng.uniform(0.9, 1.22)))
        if rng.random() > 0.45:
            tree_coords.append((rng.uniform(7.6, 10.2), ty + rng.uniform(2.0, 5.0), rng.uniform(0.72, 0.96)))
    # Lush grove framing Morning Pond (晨池) at far north of basketball courts (kept clear of boulevard!)
    for (tx, ty, sc) in [(-1.5, 38.0, 1.02), (-1.2, 52.0, 1.12), (9.8, 37.5, 0.88), (10.2, 54.0, 0.98)]:
        tree_coords.append((tx, ty, sc))
    # Courtyard garden trees between teaching wings B1..B6 (shifted +8m East with buildings!)
    for cy_g in (-45.5, -18.5, 6.5, 31.5, 57.5):
        for tx_g in (35.0, 44.5, 53.0, 61.0):
            tree_coords.append((tx_g + rng.uniform(-1.2, 1.2), cy_g + rng.choice([-3.6, 3.6]), rng.uniform(0.72, 0.98)))
    # Framing trees around Deer Garden (鹿苑花园) & South facade (keep B6 glass cube clear!)
    for (tx, ty, sc) in [
        (81.5, -19.0, 1.05), (100.0, -21.0, 1.15), (101.5, -43.0, 1.05), (82.0, -45.0, 0.95),
        (10.8, -52.5, 0.92), (38.5, -75.8, 0.98), (52.0, -76.5, 1.05), (66.0, -76.0, 1.0), (82.0, -76.5, 1.12),
        (-95.0, -78.0, 1.1), (-86.0, -84.0, 0.95), (-65.0, -85.0, 1.05), (-44.0, -85.0, 1.0),
    ]:
        tree_coords.append((tx, ty, sc))
    # Perimeter street trees
    for ty in range(-78, 82, 14):
        tree_coords.append((109.0 + rng.uniform(-2.0, 2.5), ty, rng.uniform(0.95, 1.25)))
        if not (46 <= ty <= 62):
            tree_coords.append((-107.0 + rng.uniform(-1.5, 1.5), ty, rng.uniform(0.95, 1.2)))
    for tx in range(-100, 110, 18):
        if not (-22 <= tx <= 38):
            tree_coords.append((tx, -93.0, rng.uniform(0.9, 1.15)))
        tree_coords.append((tx, 89.0, rng.uniform(0.95, 1.2)))

    for tx, ty, sc in tree_coords:
        add_tree(tx, ty, sc, with_pit=(-2.5 <= tx <= 14.0 and -80.0 <= ty <= -50.0))

    # Organic layered shrub beds across courtyards (shifted +8m East with buildings!)
    for (hx, hy, sx) in [
        (40.0, -49.5, 5.2), (55.0, -49.5, 4.8), (42.0, -22.5, 4.5), (56.0, -14.5, 4.5),
        (42.0, 10.5, 4.6), (56.0, 27.5, 4.6), (4.8, -34.0, 3.8), (4.8, -6.0, 3.8), (4.8, 22.0, 4.0),
    ]:
        _add_organic_shrub_bed(mb_trees, hx, hy, sx, rng, mats)

    objs.append(mb_trees.build())

    # Double-arm curved street lamps along edges (keeps center 9m boulevard completely clear!)
    for (lx, ly) in [
        (12.2, -48.0), (12.2, -26.0), (12.2, -4.0), (12.2, 18.0), (12.2, 40.0),
        (7.2, -70.0), (7.2, -55.0), (1.0, -36.0), (1.0, -10.0), (1.0, 18.0),
        (75.0, -36.0), (75.0, -6.0), (75.0, 24.0), (75.0, 52.0),
    ]:
        mb_decor.add_cylinder((lx, ly, 2.35), 0.085, 0.055, 4.7, 7, mats["metal_dark"])
        mb_decor.add_cylinder((lx, ly, 0.35), 0.16, 0.12, 0.7, 7, mats["metal_dark"])
        mb_decor.add_box((lx, ly, 4.72), (1.28, 0.10, 0.09), mats["metal_dark"], 1.0)
        mb_decor.add_box((lx - 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
        mb_decor.add_box((lx + 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
    for (blx, bly) in [
        (33.0, -47.2), (41.0, -47.2), (49.0, -47.2), (57.0, -47.2),
        (11.8, -58.0), (11.8, -66.0), (11.8, -34.0), (11.8, -20.0), (11.8, 6.0), (11.8, 30.0),
        (83.0, -36.0), (96.0, -28.0),
    ]:
        mb_decor.add_cylinder((blx, bly, 0.38), 0.075, 0.075, 0.76, 6, mats["metal_dark"])
        mb_decor.add_cylinder((blx, bly, 0.68), 0.082, 0.082, 0.14, 6, mats["lamp_glow"])

    # Campus Notice Boards (校园宣传栏)
    for (nbx, nby, nrot) in [(21.0, -75.8, 0.0), (3.0, -22.5, math.pi * 0.5)]:
        mb_decor.add_box((nbx, nby, 1.25), (3.4, 0.26, 1.9), mats["metal_dark"], 2.0, rot_z=nrot)
        mb_decor.add_box((nbx, nby, 2.28), (3.7, 0.55, 0.16), mats["brick_warm"], 2.0, rot_z=nrot)
        if nrot == 0.0:
            mb_decor.add_textured_panel_y(nbx - 1.55, nbx + 1.55, nby - 0.15, 0.42, 2.05, mats["notice_board"], facing="-Y")
        else:
            mb_decor.add_textured_panel_x(nbx - 0.15, nby - 1.55, nby + 1.55, 0.42, 2.05, mats["notice_board"], facing="-X")

    # Student bicycle parking shelter north of E_HALL (shifted +8m East!)
    bp_x, bp_y = 92.0, 52.5
    mb_props_col.add_box((bp_x - 4.0, bp_y - 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_props_col.add_box((bp_x + 4.0, bp_y - 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_props_col.add_box((bp_x - 4.0, bp_y + 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_props_col.add_box((bp_x + 4.0, bp_y + 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    objs.append(mb_props_col.build())
    mb_decor.add_box((bp_x, bp_y, 2.75), (9.2, 12.2, 0.18), mats["roof_dark"], 4.0, rot_y=0.06)
    for by_k in range(-4, 5, 2):
        mb_decor.add_box((bp_x - 1.6, bp_y + by_k, 0.55), (1.3, 0.18, 0.85), mats["metal_dark"], 1.0)
        mb_decor.add_box((bp_x + 1.6, bp_y + by_k, 0.55), (1.3, 0.18, 0.85), mats["navy_accent"], 1.0)

    # Courtyard benches + paired recycling trash bins (clear of pergola pillars at x=26.46!)
    for (bx, by, rot) in [
        (23.4, -52.0, 0.0), (23.4, -39.5, 0.0), (23.4, -15.5, 0.0), (23.4, 9.2, 0.0),
        (7.5, -59.5, math.pi * 0.5), (1.8, -28.0, math.pi * 0.5),
    ]:
        mb_decor.add_box((bx, by, 0.46), (1.8, 0.55, 0.10), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by - (0.24 if rot == 0.0 else 0.0), 0.80), (1.8, 0.08, 0.45), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by, 0.22), (1.5, 0.46, 0.44), mats["metal_dark"], 1.5, rot_z=rot)
        mb_decor.add_box((bx + 1.45, by, 0.46), (0.36, 0.36, 0.88), mats["bin_blue"], 1.0)
        mb_decor.add_box((bx + 1.88, by, 0.46), (0.36, 0.36, 0.88), mats["bin_green"], 1.0)

    objs.append(mb_decor.build())

    # 7. Varied stepped high-rise residential skyline towers
    mb_sky = MeshBuilder("DECOR_SKYLINE_TOWERS", col, mat_list)
    for idx, t in enumerate(layout["surroundingTowers"]):
        tcx, tcy = t["center"]
        tsx, tsy, tsz = t["size"]
        tmat = mats["tower_facade"] if idx % 2 == 0 else mats["tower_facade_cool"]
        mb_sky.add_box((tcx, tcy, tsz * 0.5), (tsx, tsy, tsz), tmat, tile_size=28.0)
        mb_sky.add_box((tcx, tcy, tsz + 0.9), (tsx - 1.2, tsy - 1.2, 1.8), mats["tower_roof"], tile_size=14.0)
        mb_sky.add_box((tcx + (tsx * 0.14 if idx % 2 == 0 else -tsx * 0.14), tcy, tsz + 3.4), (tsx * 0.42, tsy * 0.48, 3.6), mats["tower_roof"], tile_size=12.0)
        mb_sky.add_box((tcx, tcy, 3.6), (tsx + 5.0, tsy + 4.0, 7.2), mats["stone_light"], tile_size=14.0)
    objs.append(mb_sky.build())

    return objs
