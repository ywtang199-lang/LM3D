"""Campus environment generator: grounds, roads, pond, pergolas, gate sign wall, fence, trees, skyline."""
from __future__ import annotations

import math
import random
from typing import Any
import bpy
from .common import MeshBuilder


def build_environment(
    layout: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mat_list = list(mats.values())

    bounds = layout["meta"]["worldBounds"]
    ext = bounds["groundExtent"]
    fence = bounds["fence"]

    # 1. Ground plane, campus lawns, paved avenues, outer roads
    mb_gnd = MeshBuilder("GROUND_CAMPUS", col, mat_list)
    # Vast outer surround ground slightly below z=0
    mb_gnd.add_box_bounds(ext["minX"], ext["maxX"], ext["minY"], ext["maxY"], -0.5, -0.04, mats["outer_ground"], 28.0)
    # Playable campus lawn pad
    mb_gnd.add_box_bounds(fence["minX"], fence["maxX"], fence["minY"], fence["maxY"], -0.04, 0.0, mats["lawn"], 12.0)

    # Roads & plazas from config (zero hardcoding!)
    for r in layout["roads"]:
        x0, y0, x1, y1 = r["rect"]
        m_key = r["material"]
        if m_key == "asphalt":
            mat = mats["asphalt"]
            z_top = 0.012
            tile = 10.0
        elif m_key == "plaza":
            mat = mats["stone_light"]
            z_top = 0.022
            tile = 5.0
        else:
            mat = mats["paving_courtyard"]
            z_top = 0.020
            tile = 4.5
        mb_gnd.add_box_bounds(x0, x1, y0, y1, -0.02, z_top, mat, tile)

    # Red-brick courtyard walkways between teaching wings B1..B6 (matches teaching_facade_sunset.webp!)
    for wy in (-45.5, -18.5, 6.5, 31.5, 57.5):
        mb_gnd.add_box_bounds(18.0, 66.0, wy - 1.6, wy + 1.6, -0.01, 0.030, mats["paving_red"], 3.2)
    # Diagonal garden paths inside West greenbelt strip (X ∈ [-2, 16], matches aerial_topdown.jpg!)
    for (py0, py1) in [(-46.0, -34.0), (-22.0, -10.0), (2.0, 14.0), (26.0, 38.0)]:
        dx, dy = 15.0, py1 - py0
        ang = math.atan2(dy, dx)
        ln = math.hypot(dx, dy)
        mb_gnd.add_box((6.5, 0.5 * (py0 + py1), 0.015), (ln, 2.2, 0.035), mats["paving_courtyard"], 4.0, rot_z=ang)
    # Central plaza cross-walk from south gate to pond/B6
    mb_gnd.add_box_bounds(-2.5, 16.5, -80.0, -73.0, -0.01, 0.030, mats["stone_light"], 4.0)

    # Subtle white dashed lane markings on outer asphalt roads
    for x in range(-175, 175, 16):
        mb_gnd.add_box((x, -102.0, 0.02), (6.0, 0.25, 0.01), mats["road_line"], 2.0)
        mb_gnd.add_box((x, 104.0, 0.02), (6.0, 0.25, 0.01), mats["road_line"], 2.0)
    for y in range(-95, 95, 16):
        mb_gnd.add_box((-124.0, y, 0.02), (0.25, 6.0, 0.01), mats["road_line"], 2.0)
        mb_gnd.add_box((120.0, y, 0.02), (0.25, 6.0, 0.01), mats["road_line"], 2.0)

    objs.append(mb_gnd.build())

    # 2. Refined Front Entrance Reflecting Pond (double-tier coping, wet dark slate bed, nozzles, water plumes, LED edge!)
    pond = layout["landmarks"]["reflectingPond"]
    pcx, pcy = pond["center"]
    pw, pd = pond["size"]
    mb_pond_rim = MeshBuilder("COLLIDE_POND_RIM", col, mat_list)
    mb_water = MeshBuilder("WATER_REFLECTING_POND", col, mat_list)
    mb_decor = MeshBuilder("DECOR_CAMPUS_PROPS", col, mat_list)

    rim_outer_t = 0.62
    rim_inner_t = 0.24
    rim_h = 0.34
    # Outer light precast stone seat-wall coping curb
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t, pcx + pw * 0.5 + rim_outer_t, pcy - pd * 0.5 - rim_outer_t, pcy - pd * 0.5, 0.0, rim_h, mats["stone_light"], 2.8)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t, pcx + pw * 0.5 + rim_outer_t, pcy + pd * 0.5, pcy + pd * 0.5 + rim_outer_t, 0.0, rim_h, mats["stone_light"], 2.8)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t, pcx - pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["stone_light"], 2.8)
    mb_pond_rim.add_box_bounds(pcx + pw * 0.5, pcx + pw * 0.5 + rim_outer_t, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["stone_light"], 2.8)
    # Recessed dark basalt wet inner collar + cap overhang lip
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t - 0.06, pcx + pw * 0.5 + rim_outer_t + 0.06, pcy - pd * 0.5 - rim_outer_t - 0.06, pcy - pd * 0.5 + 0.06, rim_h - 0.02, rim_h + 0.06, mats["stone_light"], 2.5)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t - 0.06, pcx + pw * 0.5 + rim_outer_t + 0.06, pcy + pd * 0.5 - 0.06, pcy + pd * 0.5 + rim_outer_t + 0.06, rim_h - 0.02, rim_h + 0.06, mats["stone_light"], 2.5)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_outer_t - 0.06, pcx - pw * 0.5 + 0.06, pcy - pd * 0.5, pcy + pd * 0.5, rim_h - 0.02, rim_h + 0.06, mats["stone_light"], 2.5)
    mb_pond_rim.add_box_bounds(pcx + pw * 0.5 - 0.06, pcx + pw * 0.5 + rim_outer_t + 0.06, pcy - pd * 0.5, pcy + pd * 0.5, rim_h - 0.02, rim_h + 0.06, mats["stone_light"], 2.5)
    # Inner dark granite wall lining right along waterline
    mb_decor.add_box_bounds(pcx - pw * 0.5, pcx + pw * 0.5, pcy - pd * 0.5, pcy - pd * 0.5 + rim_inner_t, 0.0, 0.24, mats["pebble_dark"], 2.0)
    mb_decor.add_box_bounds(pcx - pw * 0.5, pcx + pw * 0.5, pcy + pd * 0.5 - rim_inner_t, pcy + pd * 0.5, 0.0, 0.24, mats["pebble_dark"], 2.0)
    mb_decor.add_box_bounds(pcx - pw * 0.5, pcx - pw * 0.5 + rim_inner_t, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, 0.24, mats["pebble_dark"], 2.0)
    mb_decor.add_box_bounds(pcx + pw * 0.5 - rim_inner_t, pcx + pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, 0.24, mats["pebble_dark"], 2.0)
    # Submerged dark slate pool floor & subtle stone divider strips
    mb_decor.add_box_bounds(pcx - pw * 0.5, pcx + pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, -0.02, 0.06, mats["pebble_dark"], 3.0)
    # Recessed warm linear LED cove strip right beneath inner coping edge (glows softly at sunset/dusk!)
    mb_decor.add_box_bounds(pcx - pw * 0.5 + 0.24, pcx + pw * 0.5 - 0.24, pcy - pd * 0.5 + 0.25, pcy - pd * 0.5 + 0.31, 0.22, 0.26, mats["lamp_glow"], 2.0)
    mb_decor.add_box_bounds(pcx - pw * 0.5 + 0.24, pcx + pw * 0.5 - 0.24, pcy + pd * 0.5 - 0.31, pcy + pd * 0.5 - 0.25, 0.22, 0.26, mats["lamp_glow"], 2.0)
    mb_decor.add_box_bounds(pcx - pw * 0.5 + 0.25, pcx - pw * 0.5 + 0.31, pcy - pd * 0.5 + 0.25, pcy + pd * 0.5 - 0.25, 0.22, 0.26, mats["lamp_glow"], 2.0)
    mb_decor.add_box_bounds(pcx + pw * 0.5 - 0.31, pcx + pw * 0.5 - 0.25, pcy - pd * 0.5 + 0.25, pcy + pd * 0.5 - 0.25, 0.22, 0.26, mats["lamp_glow"], 2.0)
    # Subtle stepped stone viewing edge along South plaza front + corner granite planter boxes
    mb_decor.add_box_bounds(pcx - 4.2, pcx + 4.2, pcy - pd * 0.5 - rim_outer_t - 0.55, pcy - pd * 0.5 - rim_outer_t, 0.0, 0.17, mats["stone_light"], 2.5)
    for (qx, qy) in [
        (pcx - pw * 0.5 - 0.9, pcy - pd * 0.5 - 0.9),
        (pcx - pw * 0.5 - 0.9, pcy + pd * 0.5 + 0.9),
    ]:
        mb_decor.add_box((qx, qy, 0.24), (1.1, 1.1, 0.48), mats["stone_light"], 2.0)
        mb_decor.add_icosphere((qx, qy, 0.62), (0.48, 0.44, 0.28), 1, mats["shrub"], smooth=True)
    # Dark basin water plane
    mb_water.add_textured_quad_z(pcx - pw * 0.5 + 0.18, pcx + pw * 0.5 - 0.18, pcy - pd * 0.5 + 0.18, pcy + pd * 0.5 - 0.18, 0.19, mats["water_pond"])

    # Sculpted fountain jet plinths + stainless nozzles + warm glowing halos + delicate spray plumes (teaching_wings_pond_dusk.jpg!)
    for ix in (-3.2, 0.0, 3.2):
        for iy in (-7.2, -2.4, 2.4, 7.2):
            nx, ny = pcx + ix, pcy + iy
            mb_decor.add_cylinder((nx, ny, 0.15), 0.22, 0.18, 0.14, 10, mats["pebble_dark"])
            mb_decor.add_cylinder((nx, ny, 0.24), 0.06, 0.04, 0.10, 8, mats["metal_white"])
            # Underwater warm glow ring
            mb_decor.add_cylinder((nx, ny, 0.20), 0.16, 0.15, 0.03, 12, mats["lamp_glow"])
            # Delicate tapering vertical fountain plume
            mb_decor.add_cylinder((nx, ny, 0.58), 0.03, 0.13, 0.62, 8, mats["water_spray"])
            mb_decor.add_icosphere((nx, ny, 0.90), (0.14, 0.14, 0.08), 1, mats["water_spray"], smooth=True)
    # Floating decorative lotus pads near north-west corner of reflecting pool
    for (lx_p, ly_p, lr) in [(pcx - 4.4, pcy + 8.6, 0.36), (pcx - 3.6, pcy + 9.2, 0.28), (pcx - 4.8, pcy + 7.7, 0.24)]:
        mb_decor.add_cylinder((lx_p, ly_p, 0.205), lr, lr, 0.02, 10, mats["foliage_b"])

    # 2b. East-South Scenic Garden: Rockery + Koi Pond (假山配池塘, confirmed by user & aerial_topdown.jpg!)
    rp = layout["landmarks"].get("rockeryPond")
    if rp:
        rcx, rcy = rp["center"]
        rpw, rpd = rp["size"]
        # Curving organic water basin (12-vertex kidney/garden pond silhouette!)
        pond_pts = []
        n_seg = 16
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / n_seg
            rx = (rpw * 0.42) * (1.0 + 0.14 * math.sin(ang * 2.0 + 0.6))
            ry = (rpd * 0.38) * (1.0 + 0.12 * math.cos(ang * 3.0))
            pond_pts.append((rcx + math.cos(ang) * rx, rcy + math.sin(ang) * ry))
        # Dark recessed pond bed + glossy water surface
        mb_decor.add_filled_poly_z(pond_pts, 0.04, mats["pebble_dark"], tile_size=4.0)
        mb_water.add_filled_poly_z(pond_pts, 0.16, mats["water_pond"], tile_size=5.0)
        # Natural stacked boulder shoreline edging
        rng_rk = random.Random(901)
        for i, (bx, by) in enumerate(pond_pts):
            rm = mats["rock_grey"] if i % 3 != 0 else (mats["rock_warm"] if i % 2 == 0 else mats["rock_moss"])
            mb_decor.add_icosphere((bx, by, 0.24 + rng_rk.uniform(-0.04, 0.12)),
                                   (rng_rk.uniform(0.85, 1.55), rng_rk.uniform(0.75, 1.35), rng_rk.uniform(0.45, 0.78)),
                                   1, rm, rot_z=rng_rk.uniform(0, math.pi), smooth=False)
        # Sculpted Multi-Tiered Chinese Rockery Mound (假山) on North-East side of the pond!
        rx0, ry0 = rcx + 2.8, rcy + 4.4
        rock_clusters = [
            (0.0, 0.0, 1.35, (3.2, 2.6, 1.85), "rock_grey"),
            (-1.8, 0.8, 1.05, (2.2, 1.9, 1.45), "rock_warm"),
            (1.9, -0.7, 0.95, (2.0, 1.7, 1.35), "rock_grey"),
            (-0.4, 0.5, 2.45, (2.0, 1.6, 1.65), "rock_warm"),
            (0.9, 0.2, 2.95, (1.45, 1.25, 1.55), "rock_grey"),
            (-1.2, -0.4, 2.05, (1.35, 1.15, 1.20), "rock_moss"),
            (0.2, -1.6, 0.85, (1.6, 1.25, 1.05), "rock_moss"),
            (2.8, 1.0, 0.78, (1.5, 1.4, 1.05), "rock_warm"),
            (-2.9, -0.8, 0.65, (1.4, 1.2, 0.85), "rock_grey"),
        ]
        for (ox, oy, oz, rad, rkey) in rock_clusters:
            mb_decor.add_icosphere((rx0 + ox, ry0 + oy, oz), rad, 1, mats[rkey], rot_z=rng_rk.uniform(0, math.pi), smooth=False)
        # Trickling waterfall water ribbon cascading down rockery front face into pond!
        mb_decor.add_box((rx0 - 0.8, ry0 - 1.55, 1.28), (0.85, 0.24, 2.25), mats["water_spray"], 1.5, rot_x=0.45)
        mb_decor.add_icosphere((rx0 - 0.8, ry0 - 2.35, 0.22), (0.75, 0.55, 0.14), 1, mats["water_spray"], smooth=True)
        # Curved stone stepping-slab mini-bridge across the southern neck of the pond
        for k in range(5):
            t = k / 4.0
            sx = rcx - 4.8 + t * 9.6
            sy = rcy - 3.6 + math.sin(t * math.pi) * 0.8
            sz = 0.28 + math.sin(t * math.pi) * 0.18
            mb_decor.add_box((sx, sy, sz), (1.75, 1.45, 0.22), mats["stone_light"], 2.0)
        # Subtle orange koi fish shapes swimming near pond surface
        for (kx, ky, ka) in [(rcx - 2.8, rcy + 0.8, 0.4), (rcx - 1.6, rcy - 0.6, 1.2), (rcx + 0.8, rcy - 1.8, -0.8), (rcx - 3.5, rcy - 1.5, 2.1), (rcx + 1.8, rcy + 0.4, 0.2)]:
            mb_decor.add_box((kx, ky, 0.135), (0.48, 0.14, 0.04), mats["koi_orange"], 1.0, rot_z=ka)
        # Traditional stone garden lantern (石灯笼) beside rockery + curved gravel path border
        glx, gly = rcx - 7.8, rcy + 4.8
        mb_decor.add_cylinder((glx, gly, 0.48), 0.24, 0.16, 0.96, 6, mats["rock_grey"])
        mb_decor.add_box((glx, gly, 1.08), (0.42, 0.42, 0.32), mats["lamp_glow"], 1.0)
        mb_decor.add_cylinder((glx, gly, 1.38), 0.52, 0.08, 0.28, 6, mats["rock_grey"])
        # Ornamental garden willow/blossom accents framing rockery pond
        mb_decor.add_box((rcx - 7.2, rcy - 6.8, 0.34), (3.4, 1.4, 0.68), mats["shrub"], 2.0)
        mb_decor.add_icosphere((rcx - 7.0, rcy - 6.8, 0.72), (0.55, 0.48, 0.32), 1, mats["blossom_pink"], smooth=True)
        mb_decor.add_icosphere((rx0 + 2.4, ry0 + 2.4, 1.4), (0.85, 0.8, 0.62), 1, mats["blossom_pink"], smooth=True)

    objs.append(mb_pond_rim.build())
    objs.append(mb_water.build())

    # 3. Covered Pergola / Corridor Walkways (连廊, matching corridor_pergola_walkway.webp!)
    mb_pcol = MeshBuilder("COLLIDE_PERGOLA_PILLARS", col, mat_list)
    mb_proof = MeshBuilder("DECOR_PERGOLA_ROOF", col, mat_list)
    for cor in layout["corridors"]:
        cx_c = float(cor["x"])
        cw_c = float(cor["width"])
        ch_c = float(cor["height"])
        two_story = bool(cor.get("twoStoryBridge", False))
        for seg in cor["segments"]:
            ys, ye = float(seg["yStart"]), float(seg["yEnd"])
            ln = ye - ys
            ym = 0.5 * (ys + ye)
            # Vertical red-brick pillars (open walkable archways underneath!)
            n_bays = max(2, int(round(ln / 4.2)))
            for i in range(n_bays + 1):
                py = ys + (i / n_bays) * ln
                mb_pcol.add_box((cx_c - cw_c * 0.44, py, ch_c * 0.5), (0.48, 0.48, ch_c), mats["brick_warm"], 2.5)
                mb_pcol.add_box((cx_c + cw_c * 0.44, py, ch_c * 0.5), (0.48, 0.48, ch_c), mats["brick_warm"], 2.5)
            # Overhead red-brick lintel fascia beams (player walks freely beneath!)
            mb_proof.add_box((cx_c - cw_c * 0.44, ym, ch_c + 0.35), (0.52, ln + 0.3, 0.72), mats["brick_warm"], 3.5)
            mb_proof.add_box((cx_c + cw_c * 0.44, ym, ch_c + 0.35), (0.52, ln + 0.3, 0.72), mats["brick_warm"], 3.5)
            # Wood-colored pergola rafters across roof opening
            n_raf = max(6, int(ln / 0.85))
            for k in range(n_raf):
                ry = ys + (k + 0.5) * (ln / n_raf)
                mb_proof.add_box((cx_c, ry, ch_c + 0.52), (cw_c, 0.14, 0.24), mats["wood_trim"], 2.0)
            if two_story:
                # Enclosed 2nd-story glass bridge slab (classic school corridor!)
                mb_proof.add_box((cx_c, ym, ch_c + 0.85), (cw_c + 0.3, ln, 0.32), mats["stone_light"], 3.0)
                mb_proof.add_box((cx_c - cw_c * 0.46, ym, ch_c + 2.2), (0.14, ln, 2.4), mats["glass_blue"], 3.0)
                mb_proof.add_box((cx_c + cw_c * 0.46, ym, ch_c + 2.2), (0.14, ln, 2.4), mats["glass_blue"], 3.0)
                mb_proof.add_box((cx_c, ym, ch_c + 3.55), (cw_c + 0.4, ln, 0.35), mats["brick_warm"], 3.0)

    objs.append(mb_pcol.build())
    objs.append(mb_proof.build())

    # 4. Small Red-Brick Guardhouse Kiosk (matching corridor_pergola_walkway.webp left foreground!)
    gh = layout["landmarks"]["guardHouse"]
    ghx, ghy = gh["center"]
    gw, gd, ghh = gh["size"]
    mb_gate = MeshBuilder("COLLIDE_GATE_AND_FENCE", col, mat_list)
    mb_gate.add_box((ghx, ghy, ghh * 0.5), (gw, gd, ghh), mats["brick_warm"], 3.0)
    mb_gate.add_box((ghx, ghy, ghh + 0.12), (gw + 0.65, gd + 0.65, 0.24), mats["stone_light"], 3.0)
    mb_gate.add_box((ghx - gw * 0.5 - 0.04, ghy, 1.85), (0.10, 2.4, 1.25), mats["metal_dark"], 1.5)

    # 4b. Top-left Garbage Station House (垃圾站, confirmed by user & aerial_real_oblique.jpg far left!)
    gs_cfg = layout["landmarks"].get("garbageStation")
    if gs_cfg:
        gbx, gby = gs_cfg["center"]
        gbw, gbd, gbh = gs_cfg["size"]
        mb_gate.add_box((gbx, gby, gbh * 0.5), (gbw, gbd, gbh), mats["brick_warm"], 3.2)
        mb_gate.add_box((gbx, gby, gbh + 0.18), (gbw + 0.65, gbd + 0.65, 0.36), mats["roof_dark"], 3.5)
        # Concrete service apron pad + double grey rolling shutter doors facing South toward track road
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 1.6, 0.03), (gbw + 1.4, 3.2, 0.06), mats["concrete_dark"], 3.0)
        for dx_s in (-2.0, 2.0):
            mb_decor.add_box((gbx + dx_s, gby - gbd * 0.5 - 0.05, 1.35), (2.5, 0.08, 2.35), mats["shutter_grey"], 2.0)
        # Sorted recycling bins lined cleanly beside garbage station entrance
        for k, bmat in enumerate((mats["bin_blue"], mats["bin_green"], mats["concrete_dark"], mats["bin_green"])):
            mb_decor.add_box((gbx - 3.6 + k * 0.72, gby - gbd * 0.5 - 0.9, 0.50), (0.56, 0.56, 0.98), bmat, 1.0)
        # Small upper ventilation louver strip
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 0.04, 2.95), (6.2, 0.06, 0.42), mats["metal_dark"], 1.5)

    # 5. Iconic South Main Gate & School Sign Wall (matching main_gate_day.jpg & main_gate_dusk.jpg!)
    mg = layout["landmarks"]["mainGate"]
    gx0, gx1 = mg["openingXRange"]
    fy = float(mg["fenceY"])
    swx, swy = mg["signWallCenter"]
    sww, swd, swh = mg["signWallSize"]

    # Main grey stone sign wall
    mb_gate.add_box((swx, swy, swh * 0.5), (sww, swd, swh), mats["stone_light"], 3.5)
    # Front textured lettering facing South (-Y) AND subtle duplicate on north face so readable from both sides!
    mb_decor.add_textured_panel_y(swx - sww * 0.48, swx + sww * 0.48, swy - swd * 0.5 - 0.04, 0.25, swh - 0.15, mats["school_sign"], facing="-Y")
    # Tilted cylindrical stone pillar on West side of sign wall (matches main_gate_dusk.jpg!)
    mb_gate.add_cylinder((swx - sww * 0.5 - 1.2, swy, 2.1), 0.95, 1.2, 4.2, 16, mats["stone_light"], rot_y=-0.10)
    # Navy vertical accent block + stepped white stone fins on East side of sign wall (matches main_gate_dusk.jpg!)
    mb_gate.add_box((swx + sww * 0.5 + 0.9, swy + 0.1, 2.05), (1.3, 1.2, 4.1), mats["navy_accent"], 2.5)
    for k, fh_fin in enumerate((3.9, 3.6, 3.25)):
        mb_gate.add_box((swx + sww * 0.5 + 2.1 + k * 0.95, swy + 0.1, fh_fin * 0.5), (0.65, 1.15, fh_fin), mats["stone_light"], 2.5)
    # Low planting bed strip right in front of sign wall
    mb_decor.add_box((swx, swy - 1.0, 0.28), (sww + 1.4, 1.1, 0.56), mats["shrub"], 2.5)

    # Low open sliding steel gate pillar + open electric retractable gate grille (校门伸缩门) + plaza bollards!
    mb_gate.add_box((gx0 - 0.5, fy, 1.4), (0.85, 0.85, 2.8), mats["brick_warm"], 2.5)
    # Partially retracted dark-metal electric sliding gate on west side of opening
    for k in range(8):
        kx = gx0 + 0.6 + k * 0.72
        mb_decor.add_box((kx, fy, 0.82), (0.08, 0.42, 1.56), mats["metal_dark"], 1.5)
    mb_decor.add_box((gx0 + 3.1, fy, 1.58), (5.2, 0.14, 0.10), mats["metal_white"], 1.5)
    # Low stone security bollards across open gate plaza (walkable wide spacing!)
    for bx_p in (-4.0, -1.0, 2.0, 5.0):
        mb_gate.add_cylinder((bx_p, fy + 1.2, 0.42), 0.14, 0.12, 0.84, 8, mats["stone_light"])
        mb_decor.add_cylinder((bx_p, fy + 1.2, 0.72), 0.132, 0.132, 0.10, 8, mats["lamp_glow"])

    # Perimeter Campus Fence (brick piers + low brick base + dark iron grille)
    def add_fence_run(x_a: float, y_a: float, x_b: float, y_b: float) -> None:
        dist = math.hypot(x_b - x_a, y_b - y_a)
        steps = max(1, int(round(dist / 6.0)))
        dx, dy = (x_b - x_a) / steps, (y_b - y_a) / steps
        ang = math.atan2(dy, dx)
        for i in range(steps):
            mx = x_a + (i + 0.5) * dx
            my = y_a + (i + 0.5) * dy
            seg = dist / steps
            mb_gate.add_box((mx, my, 0.42), (seg, 0.34, 0.84), mats["brick_warm"], 3.0, rot_z=ang)
            mb_gate.add_box((mx, my, 1.45), (seg, 0.10, 1.25), mats["metal_dark"], 3.0, rot_z=ang)
            px = x_a + i * dx
            py = y_a + i * dy
            mb_gate.add_box((px, py, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.5)
        mb_gate.add_box((x_b, y_b, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.5)

    fx0, fx1, fy0, fy1 = fence["minX"], fence["maxX"], fence["minY"], fence["maxY"]
    add_fence_run(fx0, fy0, gx0 - 1.0, fy0)  # South-West
    add_fence_run(swx + sww * 0.5 + 4.8, fy0, fx1, fy0)  # South-East
    add_fence_run(fx0, fy1, fx1, fy1)  # North
    add_fence_run(fx0, fy0, fx0, fy1)  # West
    add_fence_run(fx1, fy0, fx1, fy1)  # East

    objs.append(mb_gate.build())

    # 6. Stylized Multi-Crown Campus Trees, Shrubs, Streetlights & Benches
    rng = random.Random(2026)
    mb_trees = MeshBuilder("INST_TREES_AND_SHRUBS", col, mat_list)
    foliage_mats = [mats["foliage_a"], mats["foliage_b"], mats["foliage_c"]]

    def add_tree(tx: float, ty: float, scale: float = 1.0, with_pit: bool = False) -> None:
        h_trunk = 3.1 * scale
        if with_pit:
            # Stone/brick tree pit curb so trunks never poke raw out of concrete plazas!
            mb_trees.add_box((tx, ty, 0.08), (1.75 * scale, 1.75 * scale, 0.16), mats["stone_light"], 2.0)
            mb_trees.add_box((tx, ty, 0.14), (1.42 * scale, 1.42 * scale, 0.08), mats["lawn"], 2.0)
        mb_trees.add_cylinder((tx, ty, h_trunk * 0.5), 0.22 * scale, 0.13 * scale, h_trunk, 7, mats["bark"])
        # Two subtle forked primary branches beneath foliage for botanical silhouette!
        mb_trees.add_cylinder((tx + 0.35 * scale, ty + 0.18 * scale, h_trunk * 0.88), 0.09 * scale, 0.06 * scale, 1.2 * scale, 5, mats["bark"], rot_y=0.52, rot_z=0.35)
        mb_trees.add_cylinder((tx - 0.32 * scale, ty - 0.22 * scale, h_trunk * 0.84), 0.08 * scale, 0.05 * scale, 1.1 * scale, 5, mats["bark"], rot_y=-0.48, rot_z=-0.4)
        # Layered organic 5-lobe crown: darker shaded base, mid main volume, sunlit warm upper puffs!
        mb_trees.add_icosphere((tx, ty, h_trunk + 1.15 * scale), (1.95 * scale, 1.85 * scale, 1.15 * scale), 2, mats["foliage_c"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx, ty, h_trunk + 1.85 * scale), (1.85 * scale, 1.72 * scale, 1.25 * scale), 2, rng.choice([mats["foliage_a"], mats["foliage_b"]]), rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx + 0.88 * scale, ty + 0.42 * scale, h_trunk + 1.48 * scale), (1.28 * scale, 1.18 * scale, 0.96 * scale), 2, mats["foliage_b"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.78 * scale, ty - 0.50 * scale, h_trunk + 2.12 * scale), (1.18 * scale, 1.12 * scale, 0.92 * scale), 2, mats["foliage_b"], rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.25 * scale, ty + 0.82 * scale, h_trunk + 1.68 * scale), (1.10 * scale, 1.05 * scale, 0.88 * scale), 2, mats["foliage_a"], rot_z=rng.uniform(0, math.pi), smooth=True)

    tree_coords: list[tuple[float, float, float]] = []
    # West greenbelt park trees between basketball courts & teaching wings
    for ty in range(-48, 56, 12):
        tree_coords.append((rng.uniform(4.2, 8.8), ty + rng.uniform(-2.0, 2.0), rng.uniform(0.9, 1.28)))
        if rng.random() > 0.35:
            tree_coords.append((rng.uniform(9.5, 13.0), ty + rng.uniform(2.0, 5.0), rng.uniform(0.75, 1.05)))
    # Courtyard garden trees between teaching wings B1..B6 (carefully clear of walkways!)
    for cy_g in (-45.5, -18.5, 6.5, 31.5, 57.5):
        for tx_g in (27.0, 36.5, 45.0, 53.0):
            tree_coords.append((tx_g + rng.uniform(-1.2, 1.2), cy_g + rng.choice([-3.4, 3.4]), rng.uniform(0.72, 0.98)))
    # Framing trees around reflecting pool & main entrance (keep B6 glass cube unobstructed!)
    for (tx, ty, sc) in [
        (-1.2, -73.0, 0.95), (-1.2, -55.0, 1.05), (13.8, -51.5, 0.92),
        (30.5, -75.8, 0.98), (44.0, -76.5, 1.05), (58.0, -76.0, 1.0), (74.0, -76.5, 1.12),
        (-95.0, -78.0, 1.1), (-86.0, -84.0, 0.95), (-65.0, -85.0, 1.05), (-40.0, -85.0, 1.0),
    ]:
        tree_coords.append((tx, ty, sc))
    # East lawn garden behind E_HALL & campus perimeter street trees
    for ty in range(-78, 82, 14):
        tree_coords.append((101.0 + rng.uniform(-2.0, 2.5), ty, rng.uniform(0.95, 1.25)))
        tree_coords.append((-107.0 + rng.uniform(-1.5, 1.5), ty, rng.uniform(0.95, 1.2)))
    for tx in range(-100, 100, 18):
        if not (-14 <= tx <= 32):
            tree_coords.append((tx, -93.0, rng.uniform(0.9, 1.15)))
        tree_coords.append((tx, 87.0, rng.uniform(0.95, 1.2)))

    for tx, ty, sc in tree_coords:
        add_tree(tx, ty, sc, with_pit=(-2.5 <= tx <= 16.0 and -80.0 <= ty <= -50.0))

    # Low sculpted hedges & subtle flowering ornamental shrub beds (teaching_facade_sunset.webp!)
    for (hx, hy, sx, sy) in [
        (32.0, -49.5, 5.2, 1.3), (47.0, -49.5, 4.8, 1.3), (34.0, -22.5, 4.5, 1.2), (48.0, -14.5, 4.5, 1.2),
        (34.0, 10.5, 4.6, 1.2), (48.0, 27.5, 4.6, 1.2), (5.0, -48.5, 4.2, 1.4), (5.0, -34.0, 3.8, 1.3),
        (5.0, -6.0, 3.8, 1.4), (5.0, 22.0, 4.0, 1.4), (5.0, 44.0, 4.2, 1.4),
    ]:
        mb_trees.add_box((hx, hy, 0.40), (sx, sy, 0.80), mats["shrub"], 2.2)
        for bx_o in (-sx * 0.28, 0.0, sx * 0.28):
            bmat = mats["blossom_pink"] if (int(hx + bx_o) % 2 == 0) else mats["blossom_gold"]
            mb_trees.add_icosphere((hx + bx_o, hy, 0.82), (0.38, 0.34, 0.22), 1, bmat, smooth=True)

    objs.append(mb_trees.build())

    # Double-arm curved courtyard street lamps & low garden bollard lights (teaching_facade_sunset.webp!)
    for (lx, ly) in [
        (16.0, -48.0), (16.0, -26.0), (16.0, -4.0), (16.0, 18.0), (16.0, 40.0),
        (1.0, -68.0), (1.0, -40.0), (1.0, -12.0), (1.0, 16.0), (1.0, 44.0),
        (67.0, -36.0), (67.0, -6.0), (67.0, 24.0), (67.0, 52.0),
    ]:
        mb_decor.add_cylinder((lx, ly, 2.35), 0.085, 0.055, 4.7, 7, mats["metal_dark"])
        mb_decor.add_cylinder((lx, ly, 0.35), 0.16, 0.12, 0.7, 7, mats["metal_dark"])
        mb_decor.add_box((lx, ly, 4.72), (1.28, 0.10, 0.09), mats["metal_dark"], 1.0)
        mb_decor.add_box((lx - 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
        mb_decor.add_box((lx + 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
    # Low warm path bollard lights along West greenbelt & B5/B6 gardens
    for (blx, bly) in [
        (25.0, -47.2), (33.0, -47.2), (41.0, -47.2), (49.0, -47.2),
        (14.0, -58.0), (14.0, -66.0), (-0.8, -60.0), (-0.8, -68.0),
        (14.0, -34.0), (14.0, -20.0), (14.0, 6.0), (14.0, 30.0),
    ]:
        mb_decor.add_cylinder((blx, bly, 0.38), 0.075, 0.075, 0.76, 6, mats["metal_dark"])
        mb_decor.add_cylinder((blx, bly, 0.68), 0.082, 0.082, 0.14, 6, mats["lamp_glow"])

    # Campus Motto Wall (verified from campus_brochure_collage.webp: 做豪迈的中国人) along North-West greenbelt entry!
    mb_pcol2 = MeshBuilder("COLLIDE_CAMPUS_PROPS", col, mat_list)
    mb_pcol2.add_box((5.5, 58.2, 1.35), (8.6, 0.72, 2.7), mats["stone_light"], 3.0)
    mb_decor.add_textured_panel_y(1.4, 9.6, 57.80, 0.45, 2.38, mats["motto_wall"], facing="-Y")
    mb_decor.add_box((5.5, 57.4, 0.26), (9.2, 0.85, 0.52), mats["shrub"], 2.0)

    # Campus Notice Boards (校园宣传栏) near Main Plaza & West Greenbelt
    for (nbx, nby, nrot) in [(-4.8, -77.2, 0.0), (3.0, -22.5, math.pi * 0.5)]:
        mb_decor.add_box((nbx, nby, 1.25), (3.4, 0.26, 1.9), mats["metal_dark"], 2.0, rot_z=nrot)
        mb_decor.add_box((nbx, nby, 2.28), (3.7, 0.55, 0.16), mats["brick_warm"], 2.0, rot_z=nrot)
        if nrot == 0.0:
            mb_decor.add_textured_panel_y(nbx - 1.55, nbx + 1.55, nby - 0.15, 0.42, 2.05, mats["notice_board"], facing="-Y")
        else:
            mb_decor.add_textured_panel_x(nbx - 0.15, nby - 1.55, nby + 1.55, 0.42, 2.05, mats["notice_board"], facing="-X")

    # Student bicycle / e-scooter parking shelter shifted north of E_HALL (keeps SE Rockery & Koi Pond completely clear!)
    bp_x, bp_y = 84.0, 52.5
    mb_pcol2.add_box((bp_x - 4.0, bp_y - 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_pcol2.add_box((bp_x + 4.0, bp_y - 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_pcol2.add_box((bp_x - 4.0, bp_y + 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    mb_pcol2.add_box((bp_x + 4.0, bp_y + 5.5, 1.3), (0.20, 0.20, 2.6), mats["metal_dark"], 1.0)
    objs.append(mb_pcol2.build())
    mb_decor.add_box((bp_x, bp_y, 2.75), (9.2, 12.2, 0.18), mats["roof_dark"], 4.0, rot_y=0.06)
    # Row of simplified parked bike silhouettes
    for by_k in range(-4, 5, 2):
        mb_decor.add_box((bp_x - 1.6, bp_y + by_k, 0.55), (1.3, 0.18, 0.85), mats["metal_dark"], 1.0)
        mb_decor.add_box((bp_x + 1.6, bp_y + by_k, 0.55), (1.3, 0.18, 0.85), mats["navy_accent"], 1.0)

    # Courtyard benches + paired recycling trash bins (corridor_pergola_walkway.webp!)
    for (bx, by, rot) in [
        (17.2, -52.5, 0.0), (17.2, -39.5, 0.0), (17.2, -16.5, 0.0), (17.2, 8.5, 0.0),
        (1.8, -56.0, math.pi * 0.5), (1.8, -28.0, math.pi * 0.5),
    ]:
        mb_decor.add_box((bx, by, 0.46), (1.8, 0.55, 0.10), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by - (0.24 if rot == 0.0 else 0.0), 0.80), (1.8, 0.08, 0.45), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by, 0.22), (1.5, 0.46, 0.44), mats["metal_dark"], 1.5, rot_z=rot)
        # Paired recycling bins beside bench
        mb_decor.add_box((bx + 1.45, by, 0.46), (0.36, 0.36, 0.88), mats["bin_blue"], 1.0)
        mb_decor.add_box((bx + 1.88, by, 0.46), (0.36, 0.36, 0.88), mats["bin_green"], 1.0)

    objs.append(mb_decor.build())

    # 7. Varied stepped high-rise residential skyline towers (warm beige & cool slate tints + rooftop cores!)
    mb_sky = MeshBuilder("DECOR_SKYLINE_TOWERS", col, mat_list)
    for idx, t in enumerate(layout["surroundingTowers"]):
        tcx, tcy = t["center"]
        tsx, tsy, tsz = t["size"]
        tmat = mats["tower_facade"] if idx % 2 == 0 else mats["tower_facade_cool"]
        mb_sky.add_box((tcx, tcy, tsz * 0.5), (tsx, tsy, tsz), tmat, tile_size=28.0)
        mb_sky.add_box((tcx, tcy, tsz + 0.9), (tsx - 1.2, tsy - 1.2, 1.8), mats["tower_roof"], tile_size=14.0)
        # Stepped elevator penthouse core breaks up repetitive box silhouettes!
        mb_sky.add_box((tcx + (tsx * 0.14 if idx % 2 == 0 else -tsx * 0.14), tcy, tsz + 3.4), (tsx * 0.42, tsy * 0.48, 3.6), mats["tower_roof"], tile_size=12.0)
        # Mid-rise podium skirt at base of towers
        mb_sky.add_box((tcx, tcy, 3.6), (tsx + 5.0, tsy + 4.0, 7.2), mats["stone_light"], tile_size=14.0)
    objs.append(mb_sky.build())

    return objs
