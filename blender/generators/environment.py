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

    # 2. Reflecting Pond (matching teaching_wings_pond_day.jpg & teaching_wings_pond_dusk.jpg!)
    pond = layout["landmarks"]["reflectingPond"]
    pcx, pcy = pond["center"]
    pw, pd = pond["size"]
    mb_pond_rim = MeshBuilder("COLLIDE_POND_RIM", col, mat_list)
    mb_water = MeshBuilder("WATER_REFLECTING_POND", col, mat_list)
    rim_t = 0.48
    rim_h = 0.28
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx + pw * 0.5 + rim_t, pcy - pd * 0.5 - rim_t, pcy - pd * 0.5, 0.0, rim_h, mats["stone_light"], 3.0)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx + pw * 0.5 + rim_t, pcy + pd * 0.5, pcy + pd * 0.5 + rim_t, 0.0, rim_h, mats["stone_light"], 3.0)
    mb_pond_rim.add_box_bounds(pcx - pw * 0.5 - rim_t, pcx - pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["stone_light"], 3.0)
    mb_pond_rim.add_box_bounds(pcx + pw * 0.5, pcx + pw * 0.5 + rim_t, pcy - pd * 0.5, pcy + pd * 0.5, 0.0, rim_h, mats["stone_light"], 3.0)
    # Dark basin water plane
    mb_water.add_textured_quad_z(pcx - pw * 0.5, pcx + pw * 0.5, pcy - pd * 0.5, pcy + pd * 0.5, 0.14, mats["water_pond"])
    objs.append(mb_pond_rim.build())
    objs.append(mb_water.build())

    mb_decor = MeshBuilder("DECOR_CAMPUS_PROPS", col, mat_list)
    # Small glowing fountain dot lights across reflecting pool (iconic in real photos!)
    for ix in (-3.2, 0.0, 3.2):
        for iy in (-7.2, -2.4, 2.4, 7.2):
            mb_decor.add_cylinder((pcx + ix, pcy + iy, 0.18), 0.12, 0.09, 0.12, 8, mats["lamp_glow"])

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

    # Low open sliding steel gate pillars (keep east side clear so tilted sign cylinder stands cleanly!)
    mb_gate.add_box((gx0 - 0.5, fy, 1.4), (0.85, 0.85, 2.8), mats["brick_warm"], 2.5)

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

    def add_tree(tx: float, ty: float, scale: float = 1.0) -> None:
        h_trunk = 3.1 * scale
        mb_trees.add_cylinder((tx, ty, h_trunk * 0.5), 0.23 * scale, 0.14 * scale, h_trunk, 7, mats["bark"])
        fmat = rng.choice(foliage_mats)
        # Smooth organic layered 4-lobe canopy (warm campus trees, avoids flat faceted look!)
        mb_trees.add_icosphere((tx, ty, h_trunk + 1.65 * scale), (2.25 * scale, 2.05 * scale, 1.55 * scale), 2, fmat, rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx + 0.9 * scale, ty + 0.45 * scale, h_trunk + 1.2 * scale), (1.35 * scale, 1.28 * scale, 1.05 * scale), 2, rng.choice(foliage_mats), rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.75 * scale, ty - 0.5 * scale, h_trunk + 2.1 * scale), (1.25 * scale, 1.18 * scale, 0.98 * scale), 2, rng.choice(foliage_mats), rot_z=rng.uniform(0, math.pi), smooth=True)
        mb_trees.add_icosphere((tx - 0.2 * scale, ty + 0.85 * scale, h_trunk + 1.55 * scale), (1.15 * scale, 1.12 * scale, 0.95 * scale), 2, rng.choice(foliage_mats), rot_z=rng.uniform(0, math.pi), smooth=True)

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
        add_tree(tx, ty, sc)

    # Low sculpted hedges / shrub clusters along courtyards & pond
    for (hx, hy, sx, sy) in [
        (32.0, -49.5, 5.2, 1.3), (47.0, -49.5, 4.8, 1.3), (34.0, -22.5, 4.5, 1.2), (48.0, -14.5, 4.5, 1.2),
        (34.0, 10.5, 4.6, 1.2), (48.0, 27.5, 4.6, 1.2), (5.0, -48.5, 4.2, 1.4), (5.0, -34.0, 3.8, 1.3),
        (5.0, -6.0, 3.8, 1.4), (5.0, 22.0, 4.0, 1.4), (5.0, 44.0, 4.2, 1.4),
    ]:
        mb_trees.add_box((hx, hy, 0.42), (sx, sy, 0.84), mats["shrub"], 2.2)

    objs.append(mb_trees.build())

    # Campus streetlights & courtyard benches
    for (lx, ly) in [
        (16.0, -48.0), (16.0, -26.0), (16.0, -4.0), (16.0, 18.0), (16.0, 40.0),
        (1.0, -68.0), (1.0, -40.0), (1.0, -12.0), (1.0, 16.0), (1.0, 44.0),
        (67.0, -36.0), (67.0, -6.0), (67.0, 24.0), (67.0, 52.0),
    ]:
        mb_decor.add_cylinder((lx, ly, 2.3), 0.08, 0.055, 4.6, 6, mats["metal_dark"])
        mb_decor.add_box((lx, ly, 4.68), (0.65, 0.24, 0.12), mats["lamp_glow"], 1.0)

    # Courtyard benches (matching corridor_pergola_walkway.webp!)
    for (bx, by, rot) in [
        (17.2, -52.5, 0.0), (17.2, -39.5, 0.0), (17.2, -16.5, 0.0), (17.2, 8.5, 0.0),
        (1.8, -56.0, math.pi * 0.5), (1.8, -28.0, math.pi * 0.5),
    ]:
        mb_decor.add_box((bx, by, 0.46), (1.8, 0.55, 0.10), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by - (0.24 if rot == 0.0 else 0.0), 0.80), (1.8, 0.08, 0.45), mats["wood_trim"], 1.5, rot_z=rot)
        mb_decor.add_box((bx, by, 0.22), (1.5, 0.46, 0.44), mats["metal_dark"], 1.5, rot_z=rot)

    objs.append(mb_decor.build())

    # 7. Distant muted high-rise residential skyline towers (no collision, atmospheric backdrop!)
    mb_sky = MeshBuilder("DECOR_SKYLINE_TOWERS", col, mat_list)
    for t in layout["surroundingTowers"]:
        tcx, tcy = t["center"]
        tsx, tsy, tsz = t["size"]
        mb_sky.add_box((tcx, tcy, tsz * 0.5), (tsx, tsy, tsz), mats["tower_facade"], tile_size=28.0)
        mb_sky.add_box((tcx, tcy, tsz + 0.8), (tsx - 1.2, tsy - 1.2, 1.6), mats["tower_roof"], tile_size=14.0)
    objs.append(mb_sky.build())

    return objs
