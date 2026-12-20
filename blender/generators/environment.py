"""Campus environment generator aligned with real Lushan Meixihu HS photos & user corrections."""
from __future__ import annotations

import math
import random
from typing import Any
import bpy
from .common import MeshBuilder, get_or_create_collection
from .asset_library import AssetLibrary


def _add_sika_deer(
    mb: MeshBuilder,
    x: float,
    y: float,
    z: float,
    yaw: float,
    lying: bool,
    mats: dict[str, bpy.types.Material],
    scale: float = 1.0,
    antlers: bool = True,
    grazing: bool = False,
) -> None:
    """Sculpted stylized orange-and-white-spotted sika deer (supp_01.webp!) with curved neck, ears, tail & hooves."""
    cos_a, sin_a = math.cos(yaw), math.sin(yaw)

    def pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (x + (lx * cos_a - ly * sin_a) * scale, y + (lx * sin_a + ly * cos_a) * scale, z + lz * scale)

    def sz(sx: float, sy: float, sz_: float) -> tuple[float, float, float]:
        return (sx * scale, sy * scale, sz_ * scale)

    body_z = 0.30 if lying else 0.78
    # Rounded torso + chest + haunches for organic sculpted silhouette
    mb.add_icosphere(pt(0.0, 0.0, body_z), sz(0.56, 0.25, 0.24), 2, mats["deer_orange"], rot_z=yaw, smooth=True)
    mb.add_icosphere(pt(0.28, 0.0, body_z + 0.03), sz(0.28, 0.23, 0.23), 1, mats["deer_orange"], rot_z=yaw, smooth=True)
    mb.add_icosphere(pt(-0.30, 0.0, body_z + 0.02), sz(0.29, 0.24, 0.22), 1, mats["deer_orange"], rot_z=yaw, smooth=True)
    # Soft white belly/tail accent
    mb.add_icosphere(pt(-0.56, 0.0, body_z + 0.04), sz(0.09, 0.08, 0.12), 1, mats["metal_white"], rot_z=yaw, smooth=True)
    # Crisp clusters of white sika spots along both flanks
    for sx, sy, sz_ in [
        (-0.26, 0.21, 0.09), (-0.08, 0.23, 0.11), (0.10, 0.22, 0.08), (0.24, 0.19, 0.06),
        (-0.18, 0.22, -0.01), (0.04, 0.23, -0.02),
        (-0.26, -0.21, 0.09), (-0.08, -0.23, 0.11), (0.10, -0.22, 0.08), (0.24, -0.19, 0.06),
        (-0.18, -0.22, -0.01), (0.04, -0.23, -0.02),
    ]:
        mb.add_icosphere(pt(sx, sy, body_z + sz_), sz(0.045, 0.024, 0.038), 1, mats["metal_white"], smooth=True)
    # Graceful tapered neck, sculpted snout & alert ears (grazing lowers head toward meadow!)
    if grazing:
        neck_z = body_z + 0.02
        mb.add_cylinder(pt(0.46, 0.0, neck_z), 0.11 * scale, 0.078 * scale, 0.56 * scale, 7, mats["deer_orange"], rot_z=yaw, rot_y=2.05)
        head_z = neck_z - 0.18
        head_x = 0.74
    else:
        neck_z = body_z + (0.34 if lying else 0.39)
        mb.add_cylinder(pt(0.42, 0.0, neck_z), 0.11 * scale, 0.078 * scale, 0.54 * scale, 7, mats["deer_orange"], rot_z=yaw, rot_y=0.34)
        head_z = neck_z + 0.26
        head_x = 0.56
    mb.add_icosphere(pt(head_x, 0.0, head_z), sz(0.18, 0.10, 0.11), 1, mats["deer_orange"], rot_z=yaw, smooth=True)
    mb.add_icosphere(pt(head_x + 0.13, 0.0, head_z - 0.04), sz(0.09, 0.065, 0.068), 1, mats["deer_orange"], rot_z=yaw, smooth=True)
    mb.add_icosphere(pt(head_x + 0.20, 0.0, head_z - 0.04), sz(0.028, 0.030, 0.028), 1, mats["couplet_black"], smooth=True)
    # Ears
    for sy in (-0.085, 0.085):
        mb.add_icosphere(pt(head_x - 0.08, sy, head_z + 0.11), sz(0.04, 0.065, 0.09), 1, mats["deer_orange"], rot_z=yaw + (0.25 if sy > 0 else -0.25), smooth=True)
    # Branched multi-prong antlers (buck)
    if antlers:
        for sy in (-0.075, 0.075):
            mb.add_cylinder(pt(0.50, sy, head_z + 0.24), 0.020 * scale, 0.011 * scale, 0.34 * scale, 5, mats["stone_warm"], rot_z=yaw, rot_x=sy * 3.0, rot_y=-0.15)
            mb.add_cylinder(pt(0.55, sy * 1.45, head_z + 0.28), 0.012 * scale, 0.008 * scale, 0.16 * scale, 5, mats["stone_warm"], rot_z=yaw, rot_x=sy * 4.2, rot_y=0.35)
    # Slender tapered legs & dark hooves (standing or gracefully folded tucked legs!)
    if not lying:
        for lx, ly in [(-0.34, -0.14), (-0.34, 0.14), (0.34, -0.13), (0.34, 0.13)]:
            mb.add_cylinder(pt(lx, ly, 0.38), 0.044 * scale, 0.032 * scale, 0.76 * scale, 6, mats["deer_orange"])
            mb.add_cylinder(pt(lx, ly, 0.04), 0.038 * scale, 0.034 * scale, 0.08 * scale, 6, mats["couplet_black"])
    else:
        for lx, ly in [(0.32, -0.18), (0.32, 0.18), (-0.28, -0.20), (-0.28, 0.20)]:
            mb.add_box(pt(lx, ly, 0.10), sz(0.32, 0.08, 0.10), mats["deer_orange"], 1.0, rot_z=yaw + (0.25 if ly > 0 else -0.25))


def _add_organic_shrub_bed(
    mb: MeshBuilder,
    x: float,
    y: float,
    length_x: float,
    rng: random.Random,
    mats: dict[str, bpy.types.Material],
    rich: bool = False,
) -> None:
    """Lush crossed alpha-cutout botanical shrub drifts (loropetalum, camphor greens & pink blossoms)."""
    palette = [mats["leaf_camphor_a"], mats["leaf_loropetalum"], mats["leaf_camphor_b"], mats["leaf_camphor_a"]]
    n = max(4, int(round(length_x / (0.68 if rich else 0.90))))
    for i in range(n):
        t = i / max(1, n - 1)
        ox = -length_x * 0.46 + t * length_x * 0.92
        oy = rng.uniform(-0.34 if rich else -0.24, 0.34 if rich else 0.24)
        if i % 3 == 1:
            m = mats["leaf_loropetalum"]
        elif rich and rng.random() > 0.62:
            m = mats["leaf_blossom_pink"]
        else:
            m = rng.choice(palette)
        w_c = rng.uniform(1.05, 1.48 if rich else 1.28)
        h_c = rng.uniform(0.78, 1.18 if rich else 0.98)
        yaw0 = rng.uniform(0, math.pi)
        for da in (0.0, 1.047, 2.094):
            mb.add_foliage_card(
                (x + ox + rng.uniform(-0.14, 0.14), y + oy + rng.uniform(-0.14, 0.14), -0.04),
                w_c,
                h_c,
                m,
                rot_z=yaw0 + da,
                rot_x=rng.uniform(-0.22, 0.22),
                bend=0.22,
                anchor_bottom=True,
            )


def _add_bike_shed(
    mb_col: MeshBuilder,
    mb_decor: MeshBuilder,
    cx: float,
    cy: float,
    length_x: float,
    depth_y: float,
    height: float,
    mats: dict[str, bpy.types.Material],
    asset_lib: AssetLibrary | None = None,
    col: bpy.types.Collection | None = None,
) -> None:
    """Modern steel-and-translucent-polycarbonate campus bicycle shelter with parked bikes."""
    # Concrete base pad
    mb_decor.add_box((cx, cy, 0.03), (length_x + 0.8, depth_y + 0.6, 0.08), mats["paving_courtyard"], 3.5)
    n_bays = max(3, int(round(length_x / 4.2)))
    x0 = cx - length_x * 0.5
    dx = length_x / n_bays
    hy = depth_y * 0.42
    # Steel columns + curved/sloped roof ribs
    for i in range(n_bays + 1):
        px = x0 + i * dx
        for sy, ph in ((-hy, height - 0.16), (hy, height + 0.18)):
            mb_col.add_box((px, cy + sy, ph * 0.5), (0.14, 0.14, ph), mats["metal_dark"], 1.5)
            mb_decor.add_box((px, cy + sy, 0.08), (0.28, 0.28, 0.06), mats["concrete_dark"], 1.0)
        # Sloped roof rafter beam spanning front-to-back
        mb_decor.add_box((px, cy, height + 0.02), (0.10, depth_y + 0.35, 0.12), mats["metal_dark"], 1.5, rot_x=0.09)
    # Longitudinal purlins & crisp white fascia trims
    mb_decor.add_box((cx, cy - hy - 0.18, height - 0.14), (length_x + 0.5, 0.10, 0.16), mats["metal_white"], 2.5)
    mb_decor.add_box((cx, cy + hy + 0.18, height + 0.20), (length_x + 0.5, 0.10, 0.16), mats["metal_white"], 2.5)
    mb_decor.add_box((cx, cy, height + 0.05), (length_x + 0.4, 0.08, 0.08), mats["metal_dark"], 2.0)
    # Translucent tinted polycarbonate canopy roof
    mb_decor.add_box((cx, cy, height + 0.10), (length_x + 0.45, depth_y + 0.48, 0.08), mats["glass_rail"], 4.0, rot_x=0.09)
    # Low ground steel wheel-holder rail + neat rows of parked bicycles
    mb_decor.add_box((cx, cy + hy * 0.38, 0.14), (length_x - 0.8, 0.12, 0.14), mats["metal_dark"], 2.0)
    bike_colors = [mats["navy_accent"], mats["metal_dark"], mats["metal_white"], mats["rim_orange"], mats["brick_dark"]]
    bike_keys = ["navy_accent", "metal_dark", "metal_white", "rim_orange", "brick_dark"]
    n_bikes = int((length_x - 1.4) / 1.05)
    bx_start = cx - (n_bikes - 1) * 0.525
    has_custom_bike = bool(asset_lib is not None and col is not None and asset_lib.has_valid_custom_slot("bicycle"))
    for k in range(n_bikes):
        bx = bx_start + k * 1.05
        if (k * 7) % 5 == 2:
            continue  # leave realistic occasional empty slots!
        no_color_idx = k % len(bike_colors)
        bm = bike_colors[no_color_idx]
        tilt = 0.08 if k % 2 == 0 else -0.06
        placed = None
        if asset_lib is not None and col is not None:
            # Wheel-axle midpoint projected onto the inner shed pad (Z = 0.07 m); front rolls North (+Y).
            bike_pos = (bx, cy + 0.01, 0.07)
            if has_custom_bike:
                placed = asset_lib.place_custom_slot(
                    "bicycle", bike_pos, math.pi, 1.0, col, tilt_y=tilt
                )
            if placed is None:
                placed = asset_lib.place_prop(
                    "bicycle",
                    bike_pos,
                    col,
                    variant=bike_keys[no_color_idx],
                    rotation_euler=(0.0, tilt, math.pi),
                    tag="INST",
                )
        if placed is not None:
            continue
        # Legacy fallback geometry (kept intact for offline/missing-cache builds)
        # Two wheels
        mb_decor.add_cylinder((bx, cy - 0.52, 0.33), 0.30, 0.30, 0.055, 10, mats["metal_dark"], rot_y=math.pi * 0.5)
        mb_decor.add_cylinder((bx, cy + 0.54, 0.33), 0.30, 0.30, 0.055, 10, mats["metal_dark"], rot_y=math.pi * 0.5)
        # Frame bar, front fork, seat tube, rear stays, seat & handlebar (grounded cleanly on wheels!)
        mb_decor.add_box((bx, cy + 0.01, 0.62), (0.05, 0.72, 0.06), bm, 1.0, rot_y=tilt)
        mb_decor.add_box((bx, cy + 0.44, 0.60), (0.05, 0.05, 0.58), bm, 1.0, rot_x=0.22)
        mb_decor.add_box((bx, cy - 0.18, 0.58), (0.05, 0.05, 0.54), bm, 1.0, rot_x=-0.18)
        mb_decor.add_box((bx, cy - 0.36, 0.48), (0.04, 0.04, 0.42), bm, 1.0, rot_x=0.68)
        mb_decor.add_box((bx, cy + 0.38, 0.88), (0.48, 0.05, 0.04), mats["metal_dark"], 1.0)
        mb_decor.add_box((bx, cy - 0.24, 0.84), (0.14, 0.22, 0.06), mats["couplet_black"], 1.0)


# ---------------------------------------------------------------------------
# V2 instanced vegetation helpers (legacy RNG stream preserved exactly!)
# ---------------------------------------------------------------------------

def _advance_legacy_tree_rng(rng: random.Random) -> None:
    """Consume the exact RNG calls legacy `add_tree` used so downstream random layout is unchanged."""
    rng.uniform(0.0, math.pi * 2.0)  # rot_seed
    for n_cards in (9, 10, 5):
        for _k in range(n_cards):
            for _ in range(8):
                rng.uniform(-0.5, 0.5)


def _advance_legacy_shrub_bed_rng(rng: random.Random, length_x: float, rich: bool) -> None:
    """Consume the exact RNG calls legacy `_add_organic_shrub_bed` used (same branches/order)."""
    n = max(4, int(round(length_x / (0.68 if rich else 0.90))))
    palette = (0, 1, 2, 3)
    for i in range(n):
        rng.uniform(-0.34 if rich else -0.24, 0.34 if rich else 0.24)  # oy
        if i % 3 == 1:
            pass
        elif rich and rng.random() > 0.62:
            pass
        else:
            rng.choice(palette)
        rng.uniform(1.05, 1.48 if rich else 1.28)  # w_c
        rng.uniform(0.78, 1.18 if rich else 0.98)  # h_c
        rng.uniform(0.0, math.pi)  # yaw0
        for _da in (0.0, 1.047, 2.094):
            rng.uniform(-0.14, 0.14)
            rng.uniform(-0.14, 0.14)
            rng.uniform(-0.22, 0.22)


def _place_shrub_bed(
    asset_lib: AssetLibrary,
    col: bpy.types.Collection,
    x: float,
    y: float,
    length_x: float,
    rng: random.Random,
    mats: dict[str, bpy.types.Material],
    mb_fallback: MeshBuilder | None = None,
    rich: bool = False,
) -> None:
    """Instanced shared-mesh shrub bed (Poly Haven CC0 shrub ids, alpha-cutout MASK cards).

    Consumes the legacy RNG stream identically, then uses a deterministic local stream for
    placement so every bed stays visually varied yet reproducible.
    """
    _advance_legacy_shrub_bed_rng(rng, length_x, rich)
    seed = (int(round(x * 37.0)) * 73856093) ^ (int(round(y * 53.0)) * 19349663) ^ (int(round(length_x * 17.0)) * 83492791) ^ (0x9E37 if rich else 0)
    brng = random.Random(seed & 0x7FFFFFFF)
    n = max(4, int(round(length_x / (0.68 if rich else 0.90))))
    choices_green = (("shrub_01", "green"), ("shrub_02", "green"), ("shrub_03", "green"))
    for i in range(n):
        t = i / max(1, n - 1)
        ox = -length_x * 0.46 + t * length_x * 0.92
        oy = brng.uniform(-0.34 if rich else -0.24, 0.34 if rich else 0.24)
        if i % 3 == 1:
            asset, variant = "shrub_01", "loropetalum"
        elif rich and brng.random() > 0.62:
            asset, variant = "shrub_03", "blossom"
        else:
            asset, variant = choices_green[brng.randrange(3)]
        w_mul = brng.uniform(0.92, 1.12) * (1.08 if rich else 1.0)
        yaw0 = brng.uniform(0.0, math.pi * 2.0)
        px = x + ox + brng.uniform(-0.14, 0.14)
        py = y + oy + brng.uniform(-0.14, 0.14)
        placed = asset_lib.place_cc0(asset, (px, py, 0.0), col, variant=variant, yaw=yaw0, scale=w_mul, tag="INST")
        if placed is None and mb_fallback is not None:
            # Offline fallback: legacy alpha-cutout card trio using the local stream.
            _add_legacy_shrub_cards(
                mb_fallback, px, py, [mats["leaf_camphor_a"], mats["leaf_loropetalum"], mats["leaf_camphor_b"], mats["leaf_blossom_pink"]],
                brng, rich,
            )


def _add_legacy_shrub_cards(mb: MeshBuilder, x: float, y: float, palette: list, rng: random.Random, rich: bool = False) -> None:
    m = rng.choice(palette) if not (rich and rng.random() > 0.62) else palette[1]
    w_c = rng.uniform(1.05, 1.48 if rich else 1.28)
    h_c = rng.uniform(0.78, 1.18 if rich else 0.98)
    yaw0 = rng.uniform(0.0, math.pi)
    for da in (0.0, 1.047, 2.094):
        mb.add_foliage_card(
            (x + rng.uniform(-0.14, 0.14), y + rng.uniform(-0.14, 0.14), -0.04),
            w_c, h_c, m, rot_z=yaw0 + da, rot_x=rng.uniform(-0.22, 0.22), bend=0.22, anchor_bottom=True,
        )


def build_environment(
    layout: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    asset_lib: AssetLibrary | None = None,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    mat_list = list(mats.values())
    rng = random.Random(2026)
    if asset_lib is None:
        asset_lib = AssetLibrary(mats, get_or_create_collection("MASTERS_HIDDEN"))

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
            mat, z_top, tile = mats["asphalt"], 0.040, 10.0
        elif m_key == "plaza":
            mat, z_top, tile = mats["paving_courtyard"], 0.052, 4.5
        else:
            mat, z_top, tile = mats["paving_courtyard"], 0.050, 4.5
        mb_gnd.add_box_bounds(x0, x1, y0, y1, -0.02, z_top, mat, tile)

    # Red-brick courtyard walkways between teaching wings B1..B6 with pale stone curb borders (supp_13.png!)
    for wy in (-45.5, -18.5, 6.5, 31.5, 57.5):
        mb_gnd.add_box_bounds(24.0, 74.0, wy - 1.55, wy + 1.55, -0.01, 0.064, mats["paving_red"], 3.2)
        mb_gnd.add_box_bounds(24.0, 74.0, wy - 1.72, wy - 1.55, -0.01, 0.076, mats["stone_light"], 2.5)
        mb_gnd.add_box_bounds(24.0, 74.0, wy + 1.55, wy + 1.72, -0.01, 0.076, mats["stone_light"], 2.5)
    # Diagonal garden paths inside West greenbelt strip (skip y=2..14 so Confucius plaza sits cleanly on lawn!)
    for (py0, py1) in [(-46.0, -34.0), (-22.0, -10.0), (16.0, 28.0)]:
        dx, dy = 12.0, py1 - py0
        ang = math.atan2(dy, dx)
        ln = math.hypot(dx, dy)
        mb_gnd.add_box((5.2, 0.5 * (py0 + py1), 0.035), (ln, 2.2, 0.045), mats["paving_courtyard"], 4.0, rot_z=ang)
    # Smooth plaza connector linking West track road, reflecting pond & wide B6 entrance avenue
    mb_gnd.add_box_bounds(-12.0, 24.0, -76.0, -50.0, -0.02, 0.048, mats["paving_courtyard"], 4.5)

    # Crisp concrete curbs & subtle dashed markings along East & North internal service roads!
    mb_gnd.add_box_bounds(104.8, 105.05, -77.2, 82.0, -0.01, 0.085, mats["stone_light"], 3.0)
    mb_gnd.add_box_bounds(111.55, 111.82, -83.2, 88.6, -0.01, 0.085, mats["stone_light"], 3.0)
    mb_gnd.add_box_bounds(-10.0, 105.0, 81.8, 82.05, -0.01, 0.085, mats["stone_light"], 3.0)
    mb_gnd.add_box_bounds(-10.0, 111.82, 88.55, 88.8, -0.01, 0.085, mats["stone_light"], 3.0)
    for y in range(-72, 82, 12):
        mb_gnd.add_box((108.3, y, 0.052), (0.18, 4.2, 0.012), mats["road_line"], 2.0)
    for x in range(-4, 104, 12):
        mb_gnd.add_box((x, 85.3, 0.052), (4.2, 0.18, 0.012), mats["road_line"], 2.0)

    # Subtle white dashed lane markings on outer asphalt roads
    for x in range(-175, 185, 16):
        mb_gnd.add_box((x, -102.0, 0.050), (6.0, 0.25, 0.012), mats["road_line"], 2.0)
        mb_gnd.add_box((x, 104.0, 0.050), (6.0, 0.25, 0.012), mats["road_line"], 2.0)
    for y in range(-95, 95, 16):
        mb_gnd.add_box((-124.0, y, 0.050), (0.25, 6.0, 0.012), mats["road_line"], 2.0)
        mb_gnd.add_box((128.0, y, 0.050), (0.25, 6.0, 0.012), mats["road_line"], 2.0)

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
    for ix in (-3.6, -1.2, 1.2, 3.6):
        for iy in (-6.4, -2.15, 2.15, 6.4):
            nx, ny = pcx + ix, pcy + iy
            mb_decor.add_cylinder((nx, ny, 0.065), 0.075, 0.06, 0.05, 8, mats["metal_white"])
            mb_decor.add_cylinder((nx, ny, 0.095), 0.06, 0.048, 0.024, 10, mats["lamp_glow"])
            # Subtle mist whisper right above nozzle
            mb_decor.add_icosphere((nx, ny, 0.135), (0.055, 0.055, 0.038), 1, mats["water_spray"], smooth=True)

    # 2b. Iconic Motto Granite Boulder "学会生存 学会关心" — REAL sculpted silver-grey granite + 3D extruded cobalt calligraphy (ZERO sticker!)
    mb_cfg = layout["landmarks"].get("mottoBoulder")
    if mb_cfg:
        mbx, mby = mb_cfg["center"]
        mbw, mbd, mbh = mb_cfg["size"]
        chisel_y = mby - 1.06
        # Curved wet dark-slate retaining band + crisp white curved walkway curb behind water edge (supp_02.gif!)
        for k_c in range(9):
            t = k_c / 8.0
            cx_b = mbx - pw * 0.48 + t * pw * 0.96
            cy_b = mby - 1.48 + math.sin(t * math.pi) * 0.40
            ang_b = math.atan2(math.cos(t * math.pi) * 0.40 * math.pi, pw * 0.96)
            mb_props_col.add_box((cx_b, cy_b, 0.16), (pw * 0.14, 0.34, 0.32), mats["pebble_dark"], 2.5, rot_z=ang_b)
            mb_decor.add_box((cx_b, cy_b + 0.28, 0.30), (pw * 0.14, 0.42, 0.12), mats["stone_light"], 2.5, rot_z=ang_b)
        mb_decor.add_box((mbx, mby + 0.55, 0.06), (pw + 1.6, 4.2, 0.12), mats["lawn"], 5.0)
        # Cohesive multi-ridge pale silver-grey granite monolith with gently chiseled South face (supp_02.gif!)
        mb_props_col.add_sculpted_rock((mbx, mby + 0.05, mbh * 0.46), (mbw * 0.51, mbd * 0.60, mbh * 0.62), 3, mats["rock_grey"], seed=11, flatten_south_y=chisel_y, tile_size=2.8, smooth=True)
        mb_props_col.add_sculpted_rock((mbx - 2.55, mby + 0.20, mbh * 0.34), (1.92, 1.38, 1.12), 2, mats["rock_grey"], seed=17, flatten_south_y=chisel_y + 0.06, tile_size=2.4, smooth=True)
        mb_props_col.add_sculpted_rock((mbx + 2.65, mby + 0.18, mbh * 0.36), (1.88, 1.34, 1.14), 2, mats["rock_grey"], seed=23, flatten_south_y=chisel_y + 0.06, tile_size=2.4, smooth=True)
        mb_decor.add_sculpted_rock((mbx - 0.85, mby + 0.30, mbh * 0.78), (1.48, 0.96, 0.84), 2, mats["rock_grey"], seed=29, tile_size=2.2, smooth=True)
        mb_decor.add_sculpted_rock((mbx + 1.05, mby + 0.26, mbh * 0.74), (1.38, 0.92, 0.80), 2, mats["rock_grey"], seed=31, tile_size=2.2, smooth=True)

        # REAL 3D extruded & beveled Chinese calligraphy carved directly into the silver-grey granite face!
        font_curve = bpy.data.curves.new(name="_tmp_motto_curve", type="FONT")
        font_curve.body = "学会生存  学会关心"
        for font_cand in (r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simkai.ttf"):
            try:
                font_curve.font = bpy.data.fonts.load(font_cand, check_existing=True)
                break
            except Exception:
                continue
        font_curve.align_x = "CENTER"
        font_curve.align_y = "CENTER"
        font_curve.size = 0.72
        font_curve.space_character = 1.04
        font_curve.extrude = 0.056
        font_curve.bevel_depth = 0.008
        font_curve.bevel_resolution = 1
        font_curve.resolution_u = 3
        tmp_txt = bpy.data.objects.new("_tmp_motto_text", font_curve)
        col.objects.link(tmp_txt)
        tmp_txt.location = (mbx, chisel_y - 0.03, 1.32)
        tmp_txt.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_txt = tmp_txt.evaluated_get(depsgraph)
        txt_mesh = bpy.data.meshes.new_from_object(eval_txt)
        txt_mesh.name = "DECOR_MOTTO_TEXT"
        txt_mesh.materials.clear()
        txt_mesh.materials.append(mats["motto_ink"])
        txt_obj = bpy.data.objects.new("DECOR_MOTTO_TEXT", txt_mesh)
        txt_obj.matrix_world = tmp_txt.matrix_world.copy()
        col.objects.link(txt_obj)
        bpy.data.objects.remove(tmp_txt, do_unlink=True)
        bpy.data.curves.remove(font_curve, do_unlink=True)
        objs.append(txt_obj)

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
        # Sculpted warm terracotta-ochre Danxia sandstone shoreline boulders (instanced CC0 rock_moss_set_01
        # variants with danxia_ochre grading) & hero waterfall peak rockery (custom slot `rockery` override).
        rng_mp = random.Random(404)
        rock_variants = ("rock01", "rock02", "rock03", "rock04", "rock05", "rock06")
        for i, (bx, by) in enumerate(pond_pts):
            # Consume the legacy RNG calls in the exact same order (stream preservation).
            dz_b = rng_mp.uniform(-0.04, 0.14)
            rx_b = rng_mp.uniform(0.72, 1.22)
            ry_b = rng_mp.uniform(0.66, 1.12)
            rz_b = rng_mp.uniform(0.42, 0.70)
            rot_b = rng_mp.uniform(0, math.pi)
            rm = mats["danxia_rock"] if i % 3 != 0 else mats["rock_grey"]
            placed = asset_lib.place_cc0(
                "rock_moss_set_01",
                (bx, by, 0.035),
                col,
                variant=f"danxia_ochre@{rock_variants[i % 6]}",
                yaw=rot_b,
                scale=max(0.55, rz_b / 0.65),
                tag="INST",
            )
            if placed is None:
                mb_decor.add_sculpted_rock(
                    (bx, by, 0.20 + dz_b), (rx_b, ry_b, rz_b),
                    2, rm, seed=100 + i * 7, rot_z=rot_b, tile_size=2.2, smooth=True,
                )
        rx0, ry0 = mcx + 1.8, mcy + 4.8
        peak_specs = [
            (0.0, 0.0, 1.12, (2.35, 1.95, 1.52), "danxia_rock"),
            (-1.45, 0.55, 0.92, (1.62, 1.40, 1.20), "danxia_rock"),
            (1.35, -0.48, 0.88, (1.52, 1.32, 1.12), "danxia_rock"),
            (-0.22, 0.42, 2.02, (1.48, 1.28, 1.32), "danxia_rock"),
            (0.72, 0.12, 2.42, (1.12, 0.96, 1.22), "danxia_rock"),
            (-0.92, -0.35, 1.62, (1.02, 0.90, 0.95), "rock_grey"),
        ]
        # Always consume the 6 legacy rot_z RNG draws, even when a custom rockery override replaces the peaks.
        peak_rots = [rng_mp.uniform(0, math.pi) for _ in peak_specs]
        rockery_placed = None
        if asset_lib is not None:
            rockery_placed = asset_lib.place_custom_slot(
                "rockery", (rx0, ry0, 0.0), math.radians(-25.0), 1.0, col
            )
        if rockery_placed is None:
            for idx_r, (ox, oy, oz, rad, rkey) in enumerate(peak_specs):
                mb_decor.add_sculpted_rock(
                    (rx0 + ox, ry0 + oy, oz), rad, 2, mats[rkey], seed=300 + idx_r * 13,
                    rot_z=peak_rots[idx_r], tile_size=2.5, smooth=True,
                )
        # 3-tier natural split cascading waterfall ribbons + soft aerated foam puffs (supp_04.gif!)
        for (wx_c, wy_c, wz_c, ww_c, wh_c, rot_w) in [
            (rx0 - 0.35, ry0 - 1.15, 2.06, 0.54, 0.82, 0.58),
            (rx0 - 0.62, ry0 - 1.75, 1.30, 0.72, 0.86, 0.50),
            (rx0 - 0.42, ry0 - 2.38, 0.56, 0.92, 0.84, 0.42),
        ]:
            for dx_s, sc_s in [(-0.26, 0.34), (0.0, 0.44), (0.26, 0.32)]:
                mb_decor.add_icosphere((wx_c + dx_s * ww_c, wy_c - 0.04, wz_c), (ww_c * sc_s * 0.55, 0.11, wh_c * 0.52), 1, mats["water_spray"], smooth=True)
            mb_decor.add_icosphere((wx_c, wy_c - 0.32, wz_c - wh_c * 0.36), (ww_c * 0.72, 0.34, 0.10), 1, mats["water_spray"], smooth=True)
        # Lush alpha-cutout arching canna lily fans (美人蕉) planted cleanly ON the grassy shoreline!
        for (cx_l, cy_l) in [(mcx - 4.8, mcy - 6.8), (mcx - 5.4, mcy - 2.2), (mcx + 4.4, mcy - 6.5)]:
            for da in (0.0, 0.78, 1.57, 2.35):
                mb_decor.add_foliage_card(
                    (cx_l + rng_mp.uniform(-0.18, 0.18), cy_l + rng_mp.uniform(-0.18, 0.18), 0.0),
                    1.35, 1.45, mats["leaf_canna"], rot_z=da + rng_mp.uniform(-0.2, 0.2), rot_x=rng_mp.uniform(-0.12, 0.12), bend=0.18, anchor_bottom=True,
                )
        # Subtle orange koi swimming in Morning Pond
        for (kx, ky, ka) in [(mcx - 1.6, mcy - 1.5, 0.4), (mcx + 0.8, mcy - 3.0, 1.3), (mcx - 0.6, mcy + 0.4, -0.8)]:
            mb_decor.add_box((kx, ky, 0.095), (0.42, 0.12, 0.03), mats["koi_orange"], 1.0, rot_z=ka)
        # Lush framing shrubs overhanging Danxia rocks (instanced Poly Haven CC0 shrub masters)
        _place_shrub_bed(asset_lib, col, mcx - 4.2, mcy - 7.5, 4.0, rng_mp, mats, mb_fallback=mb_decor)
        _place_shrub_bed(asset_lib, col, mcx + 3.2, mcy + 7.2, 4.2, rng_mp, mats, mb_fallback=mb_decor)

    # 2d. East-South REAL Garden: Refined 3D Sculpted "鹿苑花园" (supp_01.webp, supp_03.gif!)
    dg = layout["landmarks"].get("deerGarden")
    if dg:
        dcx, dcy = dg["center"]
        rng_dg = random.Random(707)
        # Gentle 3D rolling grassy berms / terrain mounds flanking borders (kept clear of curved stone walkway!)
        for (bx_m, by_m, rx_m, ry_m, rz_m) in [
            (dcx - 4.8, dcy + 4.2, 4.6, 3.6, 0.62),
            (dcx + 6.2, dcy + 3.2, 4.4, 4.2, 0.68),
            (dcx + 5.6, dcy - 7.8, 4.8, 3.2, 0.56),
            (dcx - 1.8, dcy - 9.2, 4.2, 2.4, 0.44),
        ]:
            mb_decor.add_icosphere((bx_m, by_m, -0.10), (rx_m, ry_m, rz_m), 2, mats["lawn"], smooth=True)
        # Embedded moorland boulders nesting on berm slopes: instanced CC0 rock_moss_set_01 (moss_grey).
        deer_rock_variants = ("rock02", "rock06", "rock04", "rock01", "rock05", "rock03")
        for idx_g, (rx_b, ry_b, rz_b, s_b, rkey) in enumerate([
            (dcx - 3.6, dcy + 1.2, 0.28, (0.85, 0.68, 0.45), "rock_grey"),
            (dcx - 2.9, dcy + 0.6, 0.20, (0.55, 0.48, 0.32), "rock_grey"),
            (dcx + 4.8, dcy - 0.8, 0.32, (0.95, 0.72, 0.52), "rock_grey"),
            (dcx + 5.6, dcy - 1.4, 0.22, (0.62, 0.52, 0.36), "rock_moss"),
            (dcx - 4.6, dcy - 4.8, 0.28, (0.88, 0.62, 0.46), "rock_grey"),
            (dcx + 2.4, dcy - 6.6, 0.24, (0.72, 0.56, 0.40), "rock_grey"),
        ]):
            rot_g = rng_dg.uniform(0, math.pi)
            placed = asset_lib.place_cc0(
                "rock_moss_set_01",
                (rx_b, ry_b, 0.02),
                col,
                variant=f"moss_grey@{deer_rock_variants[idx_g % 6]}",
                yaw=rot_g,
                scale=max(0.6, (s_b[2] * 1.5) / 0.65),
                tag="DECOR",
            )
            if placed is None:
                mb_decor.add_sculpted_rock((rx_b, ry_b, rz_b), s_b, 2, mats[rkey], seed=500 + idx_g * 19, rot_z=rot_g, tile_size=2.0, smooth=True)

        # Continuous smooth curved pale-stone garden walkway with stone edging curbs!
        n_path = 18
        for k in range(n_path):
            t = k / (n_path - 1)
            px = dcx - 9.2 + t * 19.2
            py = dcy - 9.2 + math.sin(t * math.pi * 1.1) * 5.6 + t * 11.2
            t_next = min(1.0, t + 0.05)
            nx_p = dcx - 9.2 + t_next * 19.2
            ny_p = dcy - 9.2 + math.sin(t_next * math.pi * 1.1) * 5.6 + t_next * 11.2
            ang = math.atan2(ny_p - py, nx_p - px)
            mb_decor.add_box((px, py, 0.08), (1.75, 1.55, 0.14), mats["paving_courtyard"], 2.2, rot_z=ang)
            # Crisp flanking pale granite curbs
            nx_n, ny_n = -math.sin(ang) * 0.84, math.cos(ang) * 0.84
            mb_decor.add_box((px + nx_n, py + ny_n, 0.105), (1.78, 0.14, 0.17), mats["stone_light"], 1.8, rot_z=ang)
            mb_decor.add_box((px - nx_n, py - ny_n, 0.105), (1.78, 0.14, 0.17), mats["stone_light"], 1.8, rot_z=ang)
        # Organic circular river-stone stepping stones curving into the deer lawn
        for sx, sy, sr in [
            (dcx - 2.6, dcy - 6.4, 0.36), (dcx - 1.3, dcy - 5.6, 0.32), (dcx + 0.0, dcy - 5.0, 0.38),
            (dcx + 1.4, dcy - 4.5, 0.34), (dcx + 2.7, dcy - 3.8, 0.36), (dcx + 3.9, dcy - 2.8, 0.32),
        ]:
            mb_decor.add_cylinder((sx, sy, 0.05), sr + 0.03, sr, 0.09, 10, mats["rock_grey"])

        # Upgraded multi-tiered slatted-wood Pavilion "鹿苑凉亭" (supp_01.webp & supp_03.gif!)
        pvx, pvy = dcx + 1.2, dcy + 4.0
        # Two-tier stone base plinth + decorative south approach stairs
        mb_props_col.add_box((pvx, pvy, 0.10), (5.3, 5.3, 0.20), mats["concrete_dark"], 2.8)
        mb_props_col.add_box((pvx, pvy, 0.24), (4.6, 4.6, 0.24), mats["stone_light"], 2.5)
        mb_props_col.add_box((pvx, pvy - 2.55, 0.12), (2.4, 0.72, 0.22), mats["stone_light"], 2.0)
        # Four banded pale-stone pillars with base plinths, capitals & black-gold couplets (楹联!)
        for ox, oy in [(-1.75, -1.75), (1.75, -1.75), (-1.75, 1.75), (1.75, 1.75)]:
            mb_props_col.add_box((pvx + ox, pvy + oy, 0.45), (0.62, 0.62, 0.22), mats["stone_warm"], 1.5)
            mb_props_col.add_box((pvx + ox, pvy + oy, 1.66), (0.44, 0.44, 2.38), mats["stone_light"], 2.0)
            mb_decor.add_box((pvx + ox, pvy + oy, 1.66), (0.48, 0.48, 0.08), mats["stone_warm"], 1.5)
            mb_decor.add_box((pvx + ox, pvy + oy, 2.78), (0.58, 0.58, 0.16), mats["stone_warm"], 1.5)
            if oy < 0:
                mb_decor.add_box((pvx + ox, pvy + oy - 0.24, 1.68), (0.20, 0.04, 1.32), mats["couplet_black"], 1.0)
                mb_decor.add_box((pvx + ox, pvy + oy - 0.26, 1.68), (0.14, 0.02, 1.18), mats["blossom_gold"], 1.0)
        # Built-in stone & slatted wood benches inside pavilion
        mb_props_col.add_box((pvx, pvy + 1.65, 0.62), (3.1, 0.52, 0.40), mats["stone_light"], 2.0)
        mb_decor.add_box((pvx, pvy + 1.65, 0.84), (3.15, 0.56, 0.07), mats["wood_trim"], 1.8)
        mb_props_col.add_box((pvx - 1.65, pvy, 0.62), (0.52, 2.8, 0.40), mats["stone_light"], 2.0)
        mb_decor.add_box((pvx - 1.65, pvy, 0.84), (0.56, 2.85, 0.07), mats["wood_trim"], 1.8)
        # Horizontal front pavilion signboard lintel ("鹿苑") + rich eaves beam frame
        mb_decor.add_box((pvx, pvy, 2.98), (4.45, 4.45, 0.28), mats["pavilion_roof"], 2.5)
        mb_decor.add_box((pvx, pvy - 2.02, 2.84), (1.35, 0.10, 0.46), mats["couplet_black"], 1.2)
        mb_decor.add_box((pvx, pvy - 2.06, 2.84), (1.18, 0.04, 0.34), mats["blossom_gold"], 1.0)
        # Wide low-pitched 8-step slatted dark-wood hipped roof (~24 deg pitch matching supp_03.gif top-right!) + finial
        for tier in range(8):
            t = tier / 7.0
            span_r = 6.15 * (1.0 - t * 0.88)
            zt = 3.10 + tier * 0.135
            mb_decor.add_box((pvx, pvy, zt), (span_r, span_r, 0.11), mats["pavilion_roof"], 2.5)
            mb_decor.add_box((pvx, pvy, zt + 0.06), (span_r - 0.14, span_r - 0.14, 0.04), mats["wood_trim"], 2.5)
        # Diagonal corner hip ridges + sculpted bronze/stone roof finial synced to low wide roof peak
        for ang_h in (math.pi * 0.25, math.pi * 0.75, -math.pi * 0.25, -math.pi * 0.75):
            mb_decor.add_box((pvx + math.cos(ang_h) * 2.05, pvy + math.sin(ang_h) * 2.05, 3.60), (4.15, 0.12, 0.12), mats["couplet_black"], 2.0, rot_z=ang_h, rot_y=0.25)
        mb_decor.add_cylinder((pvx, pvy, 4.22), 0.24, 0.10, 0.28, 8, mats["blossom_gold"])
        mb_decor.add_icosphere((pvx, pvy, 4.44), (0.13, 0.13, 0.14), 1, mats["blossom_gold"], smooth=True)

        # Two traditional stone garden lanterns (石灯笼) flanking meadow & pavilion (clear of grazing deer!)
        for (slx, sly) in [(dcx - 3.4, dcy - 2.8), (dcx + 4.4, dcy + 1.2)]:
            mb_decor.add_cylinder((slx, sly, 0.14), 0.34, 0.28, 0.28, 6, mats["rock_grey"])
            mb_decor.add_cylinder((slx, sly, 0.56), 0.14, 0.12, 0.58, 6, mats["stone_light"])
            mb_decor.add_box((slx, sly, 0.96), (0.34, 0.34, 0.26), mats["lamp_glow"], 1.0)
            mb_decor.add_cylinder((slx, sly, 1.18), 0.42, 0.08, 0.24, 6, mats["rock_grey"])

        # 4 sika deer matching supp_03.gif (grazing, antlered buck, resting, young doe).
        # Custom override slot `deer` (front mapped from -Y to +X convention via +90° site yaw);
        # falls back to legacy sculpted deer when no valid custom GLB is present.
        deer_specs = [
            (dcx - 2.2, dcy - 4.0, 0.0, 0.22, 1.02, False, False, True),
            (dcx - 0.2, dcy - 3.4, 0.0, 0.65, 1.08, False, True, False),
            (dcx + 1.7, dcy - 4.9, 0.0, -0.52, 0.98, True, False, False),
            (dcx + 3.5, dcy - 3.0, 0.0, 2.38, 0.82, False, False, False),
        ]
        deer_placed = False
        if asset_lib.has_valid_custom_slot("deer"):
            ok_all = True
            for (dx_d, dy_d, dz_d, yaw_l, sc_l, _lying, _ant, _graz) in deer_specs:
                ob = asset_lib.place_custom_slot("deer", (dx_d, dy_d, dz_d), yaw_l + math.pi * 0.5, sc_l, col)
                if ob is None:
                    ok_all = False
                    break
            deer_placed = ok_all
        if not deer_placed:
            for (dx_d, dy_d, dz_d, yaw_l, sc_l, lying, antlers, grazing) in deer_specs:
                _add_sika_deer(mb_decor, dx_d, dy_d, dz_d, yaw_l, lying=lying, mats=mats, scale=sc_l, antlers=antlers, grazing=grazing)
        # Black garden park bench behind stepping stones → instanced CC0 modular_street_seating
        deer_bench = asset_lib.place_cc0(
            "modular_street_seating", (dcx - 0.2, dcy - 0.8, 0.02), col,
            variant="charcoal_teak", yaw=0.0, scale=1.0, tag="DECOR",
        )
        if deer_bench is None:
            mb_decor.add_box((dcx - 0.2, dcy - 0.8, 0.44), (1.75, 0.50, 0.08), mats["wood_trim"], 1.5)
            mb_decor.add_box((dcx - 0.2, dcy - 0.58, 0.76), (1.75, 0.07, 0.40), mats["metal_dark"], 1.5)
            mb_decor.add_box((dcx - 0.85, dcy - 0.8, 0.22), (0.08, 0.46, 0.44), mats["metal_dark"], 1.0)
            mb_decor.add_box((dcx + 0.45, dcy - 0.8, 0.22), (0.08, 0.46, 0.44), mats["metal_dark"], 1.0)

        # Rich layered loropetalum, emerald/chartreuse bush drifts, pink & gold blossoms (instanced shrubs)
        for (sx_b, sy_b, sl_b) in [
            (dcx - 5.4, dcy + 2.4, 5.4), (dcx - 4.2, dcy + 4.6, 4.4),
            (dcx + 6.0, dcy + 2.6, 5.2), (dcx + 5.8, dcy - 0.6, 4.0),
            (dcx - 4.0, dcy - 7.0, 6.2), (dcx + 4.8, dcy - 6.8, 5.6),
            (dcx - 0.8, dcy - 8.2, 4.0),
        ]:
            _place_shrub_bed(asset_lib, col, sx_b, sy_b, sl_b, rng_dg, mats, mb_fallback=mb_decor, rich=True)

        # Japanese red maples (红枫) flanking the pavilion: instanced tree_small_02 `red_maple` variant (3.2 m).
        for (mx_r, my_r, sc_m) in [(pvx + 3.8, pvy - 0.6, 1.08), (pvx - 3.9, pvy - 2.2, 0.96), (pvx + 4.8, pvy + 2.4, 0.85)]:
            maple_rng = random.Random(int(abs(mx_r * 131.0 + my_r * 977.0)) & 0x7FFFFFFF)
            # Preserve legacy rng_dg consumption for the 14-card maple crown.
            for _k_m in range(14):
                rng_dg.uniform(-0.2, 0.2)
                rng_dg.uniform(-0.18, 0.22)
                rng_dg.uniform(0.65, 1.22)
            maple = asset_lib.place_cc0(
                "tree_small_02", (mx_r, my_r, -0.08), col,
                variant="red_maple", yaw=maple_rng.uniform(0.0, math.pi * 2.0),
                scale=sc_m * (3.2 / 6.2), tag="INST",
            )
            if maple is None:
                mb_decor.add_cylinder((mx_r, my_r, 0.95 * sc_m), 0.11 * sc_m, 0.065 * sc_m, 1.9 * sc_m, 6, mats["bark"], rot_y=0.14)
                mb_decor.add_cylinder((mx_r + 0.35 * sc_m, my_r + 0.18 * sc_m, 1.85 * sc_m), 0.055 * sc_m, 0.028 * sc_m, 1.05 * sc_m, 5, mats["bark"], rot_y=0.58, rot_z=0.4)
                mb_decor.add_cylinder((mx_r - 0.38 * sc_m, my_r - 0.16 * sc_m, 1.72 * sc_m), 0.05 * sc_m, 0.026 * sc_m, 0.98 * sc_m, 5, mats["bark"], rot_y=-0.52, rot_z=-0.3)
                for k_m in range(14):
                    ang_m = (2.0 * math.pi * k_m) / 14.0 + rng_dg.uniform(-0.2, 0.2)
                    ring = 0.0 if k_m < 3 else (0.72 if k_m < 9 else 1.15)
                    zc_m = (2.55 if k_m < 3 else (2.25 if k_m < 9 else 1.95)) * sc_m
                    mb_decor.add_foliage_card(
                        (mx_r + math.cos(ang_m) * ring * sc_m, my_r + math.sin(ang_m) * ring * sc_m, zc_m + rng_dg.uniform(-0.18, 0.22)),
                        1.65 * sc_m, 1.35 * sc_m,
                        mats["leaf_maple_red"] if k_m % 5 != 4 else mats["leaf_loropetalum"],
                        rot_z=ang_m + math.pi * 0.5,
                        rot_x=rng_dg.uniform(0.65, 1.22),
                        bend=0.20,
                    )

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
                # Grounded dark-concrete plinth collars seating every brick pillar cleanly onto stone pavers
                mb_pcol.add_box((cx_c - cw_c * 0.44, py, 0.14), (0.60, 0.60, 0.28), mats["concrete_dark"], 2.0)
                mb_pcol.add_box((cx_c + cw_c * 0.44, py, 0.14), (0.60, 0.60, 0.28), mats["concrete_dark"], 2.0)
            mb_proof.add_box((cx_c - cw_c * 0.44, ym, ch_c + 0.56), (0.54, ln + 0.3, 1.14), mats["brick_warm"], 3.5)
            mb_proof.add_box((cx_c + cw_c * 0.44, ym, ch_c + 0.56), (0.54, ln + 0.3, 1.14), mats["brick_warm"], 3.5)
            # Crisp stone coping caps topping both longitudinal brick lintels
            mb_proof.add_box((cx_c - cw_c * 0.44, ym, ch_c + 1.16), (0.62, ln + 0.38, 0.08), mats["stone_light"], 3.0)
            mb_proof.add_box((cx_c + cw_c * 0.44, ym, ch_c + 1.16), (0.62, ln + 0.38, 0.08), mats["stone_light"], 3.0)
            n_raf = max(8, int(ln / 0.68))
            for k in range(n_raf):
                ry = ys + (k + 0.5) * (ln / n_raf)
                mb_proof.add_box((cx_c, ry, ch_c + 0.46), (cw_c, 0.14, 0.24), mats["wood_trim"], 2.0)
            # Warm recessed soffit lights illuminating pergola bays at sunset/dusk
            for ly_off in (-ln * 0.28, ln * 0.28):
                mb_proof.add_box((cx_c, ym + ly_off, ch_c + 0.32), (0.34, 0.34, 0.06), mats["lamp_glow"], 1.0)

    objs.append(mb_pcol.build())
    objs.append(mb_proof.build())

    # 4. Gate, Fence, White Guard Booth (supp_15.png), Garbage Station (NO shed between B5 & B6! supp_12.png!)
    mb_gate = MeshBuilder("COLLIDE_GATE_AND_FENCE", col, mat_list)

    # Top-left Garbage Station House seated flush on raised +0.90m west sports terrace (aerial_real_oblique.jpg + supp_09.png)
    gs_cfg = layout["landmarks"].get("garbageStation")
    terrace_z = float(layout["sports"]["trackOval"].get("terraceHeight", 0.90))
    if gs_cfg:
        gbx, gby = gs_cfg["center"]
        gbw, gbd, gbh = gs_cfg["size"]
        mb_gate.add_box((gbx, gby, terrace_z + gbh * 0.5), (gbw, gbd, gbh), mats["brick_warm"], 3.2)
        mb_gate.add_box((gbx, gby, terrace_z + gbh + 0.20), (gbw + 0.85, gbd + 0.85, 0.40), mats["roof_dark"], 3.5)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 1.6, terrace_z + 0.03), (gbw + 1.4, 3.2, 0.06), mats["concrete_dark"], 3.0)
        for dx_s in (-2.0, 2.0):
            mb_decor.add_textured_panel_y(gbx + dx_s - 1.25, gbx + dx_s + 1.25, gby - gbd * 0.5 - 0.05, terrace_z + 0.06, terrace_z + 2.52, mats["shutter_door"], facing="-Y")
        for k, bmat in enumerate((mats["bin_blue"], mats["bin_green"], mats["concrete_dark"], mats["bin_green"])):
            mb_decor.add_box((gbx - 3.6 + k * 0.72, gby - gbd * 0.5 - 0.9, terrace_z + 0.50), (0.56, 0.56, 0.98), bmat, 1.0)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 0.04, terrace_z + 2.98), (6.4, 0.06, 0.36), mats["metal_dark"], 1.5)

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
    # 4th rightward-tilted slender white accent fin matching main_gate_dusk.jpg!
    mb_gate.add_box((swx + sww * 0.5 + 4.95, swy + 0.1, 1.52), (0.52, 1.10, 3.05), mats["stone_light"], 2.5, rot_y=0.20)
    mb_decor.add_box((swx, swy - 1.0, 0.28), (sww + 1.4, 1.1, 0.56), mats["shrub"], 2.5)

    # Open U-shaped white concrete Guard Booth (门卫室) with recessed glass office, rooftop AC, black-gold plaque & pedestrian turnstiles (supp_15.png!)
    gb_c = mg.get("guardBoothCenter")
    if gb_c:
        gbx2, gby2 = gb_c
        gbw2, gbd2, gbh2 = mg["guardBoothSize"]
        # Recessed dark-glass duty office occupying left 62% (leaves open pass-through pedestrian bay on right!)
        off_w = gbw2 * 0.62
        off_cx = gbx2 - gbw2 * 0.5 + off_w * 0.5 + 0.25
        mb_gate.add_box((off_cx, gby2 + 0.35, (gbh2 - 0.15) * 0.5), (off_w, gbd2 - 0.85, gbh2 - 0.15), mats["stone_light"], 3.0)
        mb_decor.add_box((off_cx, gby2 - gbd2 * 0.5 + 0.72, 1.48), (off_w - 0.35, 0.08, 2.55), mats["glass_blue"], 2.0)
        mb_decor.add_box((off_cx, gby2 - gbd2 * 0.5 + 0.70, 1.48), (off_w - 0.32, 0.10, 0.08), mats["metal_dark"], 1.0)
        # White corner piers framing open pedestrian corridor on right (east) side
        mb_gate.add_box((gbx2 - gbw2 * 0.5 + 0.28, gby2 - gbd2 * 0.5 + 0.28, gbh2 * 0.5), (0.56, 0.56, gbh2), mats["stone_light"], 2.5)
        mb_gate.add_box((gbx2 + gbw2 * 0.5 - 0.30, gby2 - gbd2 * 0.5 + 0.28, gbh2 * 0.5), (0.60, 0.56, gbh2), mats["stone_light"], 2.5)
        mb_gate.add_box((gbx2 + gbw2 * 0.5 - 0.30, gby2 + gbd2 * 0.5 - 0.28, gbh2 * 0.5), (0.60, 0.56, gbh2), mats["stone_light"], 2.5)
        # Vertical black-gold plaque on front-right corner pier (supp_15.png!)
        mb_decor.add_box((gbx2 + gbw2 * 0.5 - 0.30, gby2 - gbd2 * 0.5 - 0.02, 1.65), (0.34, 0.05, 1.75), mats["couplet_black"], 1.0)
        mb_decor.add_box((gbx2 + gbw2 * 0.5 - 0.30, gby2 - gbd2 * 0.5 - 0.04, 1.65), (0.20, 0.02, 1.50), mats["blossom_gold"], 1.0)
        # Flat white parapet canopy overhanging entire booth + recessed dark roof membrane + 1 rooftop AC unit!
        mb_gate.add_box((gbx2, gby2, gbh2 + 0.14), (gbw2 + 0.55, gbd2 + 0.55, 0.28), mats["stone_light"], 3.0)
        mb_decor.add_box((gbx2, gby2, gbh2 + 0.30), (gbw2 - 0.35, gbd2 - 0.35, 0.08), mats["concrete_dark"], 3.0)
        mb_decor.add_box((gbx2, gby2 - gbd2 * 0.5 - 0.12, gbh2 + 0.42), (gbw2 + 0.55, 0.26, 0.36), mats["stone_light"], 3.0)
        mb_decor.add_box((gbx2, gby2 + gbd2 * 0.5 + 0.12, gbh2 + 0.42), (gbw2 + 0.55, 0.26, 0.36), mats["stone_light"], 3.0)
        # Rooftop split AC unit → instanced CC0 exterior_aircon_unit (clean grey variant)
        ac_roof = asset_lib.place_cc0(
            "exterior_aircon_unit", (gbx2 - gbw2 * 0.28, gby2 + 0.55, gbh2 + 0.34), col,
            variant="clean_grey", yaw=0.0, tag="DECOR",
        )
        if ac_roof is None:
            mb_decor.add_box((gbx2 - gbw2 * 0.28, gby2 + 0.55, gbh2 + 0.66), (0.82, 0.48, 0.66), mats["roof_slab"], 1.5)
            mb_decor.add_box((gbx2 - gbw2 * 0.28, gby2 + 0.30, gbh2 + 0.66), (0.48, 0.04, 0.44), mats["metal_dark"], 1.0)
        # Guard booth CCTV camera → instanced CC0 security_camera_01 facing south plaza
        cam_guard = asset_lib.place_cc0(
            "security_camera_01", (gbx2 + gbw2 * 0.5 - 0.55, gby2 - gbd2 * 0.5 - 0.02, gbh2 + 0.22), col,
            variant="clean_white", yaw=0.0, tag="DECOR",
        )
        # 3 low stainless pedestrian facial-recognition turnstile gates beside guard booth (supp_15.png!)
        for tg_x in (gbx2 + gbw2 * 0.5 + 0.65, gbx2 + gbw2 * 0.5 + 1.55, gbx2 + gbw2 * 0.5 + 2.45):
            mb_decor.add_box((tg_x, gby2 - 0.4, 0.48), (0.20, 1.35, 0.96), mats["metal_white"], 1.5)
            mb_decor.add_box((tg_x, gby2 - 0.4, 0.98), (0.22, 1.38, 0.06), mats["metal_dark"], 1.0)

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
    # North perimeter fence split around the Back Gate (后门) centered between 体育馆·食堂(-18) & 寝室楼(+24)!
    bg = layout["landmarks"].get("backGate")
    if bg:
        bx0, bx1 = bg["openingXRange"]
        by_f = float(bg["fenceY"])
        add_fence_run(fx0, by_f, bx0, by_f)
        add_fence_run(bx1, by_f, fx1, by_f)
        # Brick gate piers framing North Back Gate (后门) + REAL red-brick guard booth, 4 turnstiles, boulder & rain canopy!
        for px_b in (bx0 - 0.55, bx1 + 0.55):
            mb_gate.add_box((px_b, by_f, 1.85), (1.15, 1.15, 3.7), mats["brick_warm"], 2.8)
            mb_decor.add_box((px_b, by_f, 3.82), (1.35, 1.35, 0.24), mats["stone_light"], 2.2)
        bg_mid = 0.5 * (bx0 + bx1)
        mb_decor.add_box((bg_mid, by_f, 3.92), (bx1 - bx0 + 1.4, 0.65, 0.92), mats["navy_accent"], 3.0)
        mb_decor.add_textured_panel_y(bg_mid - 4.6, bg_mid + 4.6, by_f - 0.35, 3.55, 4.28, mats["back_gate_sign"], facing="-Y")
        mb_decor.add_textured_panel_y(bg_mid - 4.6, bg_mid + 4.6, by_f + 0.35, 3.55, 4.28, mats["back_gate_sign"], facing="+Y")
        # Silver X-lattice retractable electric gate on WEST half (x=-3.2..1.8) + 4 stainless turnstiles on EAST half!
        for k_bg in range(7):
            gx_k = bx0 + 0.35 + k_bg * (4.9 / 6.0)
            mb_decor.add_box((gx_k, by_f, 0.92), (0.09, 0.38, 1.72), mats["metal_white"], 1.4)
            if k_bg < 6:
                mx_k = gx_k + (4.9 / 12.0)
                mb_decor.add_box((mx_k, by_f + 0.14, 0.92), (1.12, 0.04, 0.07), mats["metal_white"], 1.0, rot_y=0.68)
                mb_decor.add_box((mx_k, by_f + 0.14, 0.92), (1.12, 0.04, 0.07), mats["metal_white"], 1.0, rot_y=-0.68)
        for t_idx in range(5):
            tx_t = bx0 + 5.75 + t_idx * 0.94
            mb_decor.add_box((tx_t, by_f, 0.50), (0.18, 1.38, 0.98), mats["int_steel"], 1.4)
            mb_decor.add_box((tx_t, by_f, 1.01), (0.20, 1.40, 0.06), mats["metal_dark"], 1.0)
            mb_decor.add_box((tx_t, by_f + 0.36, 1.24), (0.13, 0.08, 0.22), mats["metal_dark"], 1.0)
        # REAL Red-Brick Guard Booth (uploaded_media_1) on EAST side of back gate (left side looking south into campus!)
        nbx_g, nby_g = bx1 + 2.8, by_f - 1.55
        mb_gate.add_box((nbx_g, nby_g, 0.10), (4.2, 3.6, 0.20), mats["concrete_dark"], 2.4)
        mb_gate.add_box((nbx_g, nby_g, 1.65), (3.8, 3.2, 3.1), mats["brick_warm"], 2.8)
        mb_decor.add_box((nbx_g, nby_g, 3.28), (4.15, 3.55, 0.22), mats["brick_dark"], 2.6)
        mb_decor.add_box((nbx_g, nby_g + 1.62, 1.48), (2.35, 0.08, 1.62), mats["glass_blue"], 2.0)
        mb_decor.add_box((nbx_g - 1.92, nby_g, 1.48), (0.08, 1.95, 1.62), mats["glass_blue"], 2.0)
        # Vertical stainless school logo plaque & CCTV camera on guard booth corner
        mb_decor.add_box((nbx_g + 1.38, nby_g + 1.63, 1.42), (0.42, 0.05, 1.65), mats["int_steel"], 1.2)
        mb_decor.add_box((nbx_g + 1.38, nby_g + 1.66, 1.95), (0.28, 0.03, 0.28), mats["showcase_blue"], 1.0)
        cam_back = asset_lib.place_cc0(
            "security_camera_01", (nbx_g + 1.72, nby_g + 1.55, 2.66), col,
            variant="clean_white", yaw=math.pi, tag="DECOR",
        )
        if cam_back is None:
            mb_decor.add_box((nbx_g + 1.72, nby_g + 1.72, 2.75), (0.14, 0.34, 0.12), mats["metal_white"], 1.0)
        # Vehicle boom barrier on west lane beside retracting gate
        bb_x, bb_y = bx0 + 0.25, by_f - 1.65
        mb_gate.add_box((bb_x, bb_y, 0.56), (0.38, 0.34, 1.12), mats["navy_accent"], 1.5)
        for seg_b in range(4):
            arm_x = bb_x + 0.65 + seg_b * 1.15
            arm_mat = mats["hydrant_red"] if seg_b % 2 == 0 else mats["metal_white"]
            mb_decor.add_box((arm_x, bb_y, 0.96), (1.12, 0.08, 0.11), arm_mat, 1.0)
        # Iconic warm-ochre carved Back-Gate boulder ("麓山梅溪湖实验中学") inside on right lawn (clear of service road y>=82!)
        b_x, b_y = -6.2, 79.4
        b_north_y = b_y + 0.96
        mb_props_col.add_sculpted_rock((b_x, b_y, 1.02), (4.1, 1.45, 1.30), 3, mats["danxia_rock"], seed=811, flatten_south_y=None, flatten_north_y=b_north_y, tile_size=2.6, smooth=True)
        mb_decor.add_box((b_x, b_y, 0.06), (8.6, 3.6, 0.12), mats["lawn"], 4.0)
        # Real 3D beveled dark calligraphy mounted proud on north face of back-gate boulder (faces incoming visitors!)
        bf_curve = bpy.data.curves.new(name="_tmp_back_boulder_curve", type="FONT")
        bf_curve.body = "麓山梅溪湖实验中学"
        for font_cand in (r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simkai.ttf"):
            try:
                bf_curve.font = bpy.data.fonts.load(font_cand, check_existing=True)
                break
            except Exception:
                continue
        bf_curve.align_x = "CENTER"
        bf_curve.align_y = "CENTER"
        bf_curve.size = 0.52
        bf_curve.extrude = 0.08
        bf_curve.bevel_depth = 0.008
        bf_curve.resolution_u = 2
        btmp = bpy.data.objects.new("_tmp_back_boulder_txt", bf_curve)
        col.objects.link(btmp)
        btmp.location = (b_x, b_north_y + 0.06, 1.08)
        btmp.rotation_euler = (math.pi * 0.5, 0.0, math.pi)
        bpy.context.view_layer.update()
        beval = btmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
        bmesh_txt = bpy.data.meshes.new_from_object(beval)
        bmesh_txt.name = "DECOR_BACK_BOULDER_TEXT"
        bmesh_txt.materials.clear()
        bmesh_txt.materials.append(mats["couplet_black"])
        bobj_txt = bpy.data.objects.new("DECOR_BACK_BOULDER_TEXT", bmesh_txt)
        bobj_txt.matrix_world = btmp.matrix_world.copy()
        col.objects.link(bobj_txt)
        bpy.data.objects.remove(btmp, do_unlink=True)
        bpy.data.curves.remove(bf_curve, do_unlink=True)
        objs.append(bobj_txt)
        # Overhead dark-steel rain canopy corridor (风雨连廊) arching across inner back-gate walkway (uploaded_media_1!)
        rc_y, rc_h = 74.5, 4.15
        for rc_x in (-11.5, -5.5, 0.5, 6.5, 12.5):
            mb_props_col.add_cylinder((rc_x, rc_y - 1.35, rc_h * 0.5), 0.11, 0.10, rc_h, 7, mats["metal_dark"])
            mb_props_col.add_cylinder((rc_x, rc_y + 1.35, rc_h * 0.5), 0.11, 0.10, rc_h, 7, mats["metal_dark"])
        mb_decor.add_box((0.5, rc_y, rc_h + 0.16), (25.6, 3.3, 0.28), mats["concrete_dark"], 4.0)
        mb_decor.add_box((0.5, rc_y, rc_h + 0.34), (25.8, 3.5, 0.10), mats["metal_dark"], 3.5)
    else:
        add_fence_run(fx0, fy1, fx1, fy1)  # North
    add_fence_run(fx0, fy0, fx0, fy1)  # West
    add_fence_run(fx1, fy0, fx1, fy1, white_diag=True)  # East road white diagonal-louver fence (supp_01.webp!)

    objs.append(mb_gate.build())

    # 5. "做豪迈的中国人" Royal-Blue & Crimson Honor Showcase Gantry (right lawn between 麓山楼 & 麓辩楼, v3_013128_17.jpg!)
    mw = layout["landmarks"].get("mottoWall")
    if mw:
        mwx, mwy = mw["center"]
        # Blue gantry outer columns + top beam
        mb_props_col.add_box((mwx - 4.8, mwy, 1.75), (0.55, 0.55, 3.5), mats["showcase_blue"], 2.0)
        mb_props_col.add_box((mwx - 0.2, mwy, 1.75), (0.55, 0.55, 3.5), mats["showcase_blue"], 2.0)
        mb_props_col.add_box((mwx + 5.1, mwy, 1.75), (0.55, 0.55, 3.5), mats["showcase_blue"], 2.0)
        mb_decor.add_box((mwx + 0.15, mwy, 3.42), (10.6, 0.42, 0.42), mats["showcase_blue"], 2.5)
        # Left white vertical calligraphy pillar: "做豪迈的中国人"
        mb_decor.add_box((mwx - 3.9, mwy, 1.78), (0.98, 0.22, 2.95), mats["metal_white"], 2.0)
        mb_decor.add_textured_panel_y(mwx - 4.38, mwx - 3.42, mwy - 0.13, 0.34, 3.22, mats["motto_vertical_blue"], facing="-Y")
        mb_decor.add_textured_panel_y(mwx - 4.38, mwx - 3.42, mwy + 0.13, 0.34, 3.22, mats["motto_vertical_blue"], facing="+Y")
        # Vivid crimson vertical crest plaque next to motto with ringed school emblem
        mb_decor.add_box((mwx - 2.25, mwy, 1.72), (1.35, 0.20, 3.00), mats["showcase_red"], 2.0)
        mb_decor.add_cylinder((mwx - 2.25, mwy - 0.115, 2.52), 0.42, 0.42, 0.05, 18, mats["showcase_blue"], rot_x=math.pi * 0.5)
        mb_decor.add_cylinder((mwx - 2.25, mwy - 0.13, 2.52), 0.27, 0.27, 0.04, 16, mats["metal_white"], rot_x=math.pi * 0.5)
        mb_decor.add_cylinder((mwx - 2.25, mwy - 0.142, 2.52), 0.15, 0.15, 0.04, 14, mats["showcase_blue"], rot_x=math.pi * 0.5)
        # Right open-frame crimson glass-cased honor showcase board ("教师风采光荣榜")
        mb_decor.add_box((mwx + 2.45, mwy, 1.72), (4.65, 0.18, 2.45), mats["showcase_red"], 2.0)
        mb_decor.add_textured_panel_y(mwx + 0.25, mwx + 4.65, mwy - 0.11, 0.62, 2.82, mats["honor_board"], facing="-Y")
        mb_decor.add_textured_panel_y(mwx + 0.25, mwx + 4.65, mwy + 0.11, 0.62, 2.82, mats["honor_board"], facing="+Y")
        _place_shrub_bed(asset_lib, col, mwx + 0.15, mwy + 1.15, 8.8, rng, mats, mb_fallback=mb_decor)

    # 5b. Confucius Statue Plaza (between 2nd 麓学楼 & 3rd 麓问楼, v3_013128_03.jpg!)
    cp_cfg = layout["landmarks"].get("confuciusPlaza")
    if cp_cfg:
        cpx, cpy = cp_cfg["center"]
        cpr = float(cp_cfg.get("radius", 3.6))
        # Concentric white granite curb + dark-black cobblestone disc + decorative pale ring accent
        mb_decor.add_cylinder((cpx, cpy, 0.045), cpr + 0.32, cpr + 0.32, 0.09, 28, mats["stone_light"])
        mb_decor.add_cylinder((cpx, cpy, 0.058), cpr, cpr, 0.09, 28, mats["pebble_dark"])
        mb_decor.add_cylinder((cpx, cpy, 0.066), cpr - 0.52, cpr - 0.52, 0.088, 28, mats["stone_light"])
        mb_decor.add_cylinder((cpx, cpy, 0.072), cpr - 0.68, cpr - 0.68, 0.088, 28, mats["pebble_dark"])
        # Crimson-red polished square pedestal + gold-bordered "孔子" front plaque
        mb_props_col.add_box((cpx, cpy + 0.35, 0.85), (1.72, 1.62, 1.62), mats["crimson_pedestal"], 2.0)
        mb_decor.add_box((cpx, cpy + 0.35, 1.70), (1.88, 1.78, 0.10), mats["crimson_pedestal"], 2.0)
        mb_decor.add_textured_panel_x(cpx - 0.88, cpy - 0.20, cpy + 0.90, 0.48, 1.28, mats["confucius_plaque"], facing="-X")
        mb_decor.add_textured_panel_y(cpx - 0.56, cpx + 0.56, cpy - 0.48, 0.48, 1.28, mats["confucius_plaque"], facing="-Y")
        # Bronze Confucius statue: custom override slot `confucius` (anchor at pedestal top, facing West -X);
        # pedestal, plaques and marble scroll are preserved; legacy statue remains as fallback.
        st_z = 1.75
        confucius_placed = None
        if asset_lib is not None:
            confucius_placed = asset_lib.place_custom_slot(
                "confucius", (cpx, cpy + 0.35, st_z), math.radians(-90.0), 1.0, col
            )
        if confucius_placed is None:
            # Sculpted antique bronze Confucius statue (flowing robes, sleeves, hands in bow, bearded head & topknot!)
            mb_decor.add_cylinder((cpx, cpy + 0.35, st_z + 0.08), 0.58, 0.54, 0.16, 14, mats["statue_bronze"])
            mb_decor.add_cylinder((cpx, cpy + 0.35, st_z + 0.96), 0.48, 0.34, 1.64, 12, mats["statue_bronze"])
            mb_decor.add_icosphere((cpx, cpy + 0.35, st_z + 1.66), (0.42, 0.32, 0.34), 2, mats["statue_bronze"], smooth=True)
            # Wide flowing scholar sleeves & clasped teaching hands
            for sy_s in (-0.36, 0.36):
                mb_decor.add_icosphere((cpx - 0.10, cpy + 0.35 + sy_s, st_z + 1.28), (0.28, 0.18, 0.42), 1, mats["statue_bronze"], smooth=True)
            mb_decor.add_icosphere((cpx - 0.30, cpy + 0.35, st_z + 1.38), (0.16, 0.22, 0.16), 1, mats["statue_bronze"], smooth=True)
            # Head, beard & traditional topknot bun
            mb_decor.add_icosphere((cpx - 0.02, cpy + 0.35, st_z + 2.04), (0.19, 0.17, 0.22), 2, mats["statue_bronze"], smooth=True)
            mb_decor.add_icosphere((cpx - 0.16, cpy + 0.35, st_z + 1.84), (0.09, 0.12, 0.16), 1, mats["statue_bronze"], smooth=True)
            mb_decor.add_icosphere((cpx + 0.02, cpy + 0.35, st_z + 2.26), (0.10, 0.10, 0.10), 1, mats["statue_bronze"], smooth=True)
        # Carved white marble open scroll/book sculpture in front of pedestal
        bk_x, bk_y = cpx - 1.55, cpy - 0.85
        mb_props_col.add_box((bk_x, bk_y, 0.32), (1.15, 1.55, 0.48), mats["stone_light"], 1.5, rot_z=0.35)
        mb_decor.add_box((bk_x - 0.05, bk_y - 0.34, 0.62), (1.02, 0.72, 0.16), mats["metal_white"], 1.2, rot_z=0.35, rot_x=0.22)
        mb_decor.add_box((bk_x + 0.18, bk_y + 0.34, 0.62), (1.02, 0.72, 0.16), mats["metal_white"], 1.2, rot_z=0.35, rot_x=-0.22)
        mb_decor.add_cylinder((bk_x - 0.32, bk_y - 0.66, 0.68), 0.14, 0.14, 1.02, 10, mats["metal_white"], rot_y=math.pi * 0.5, rot_z=0.35)
        mb_decor.add_cylinder((bk_x + 0.42, bk_y + 0.66, 0.68), 0.14, 0.14, 1.02, 10, mats["metal_white"], rot_y=math.pi * 0.5, rot_z=0.35)
        # Flanking blue-and-red cultural showcase frame on NE lawn corner behind Confucius (kept clear of boulevard!)
        for f_off in (-2.0, 2.0):
            mb_decor.add_box((cpx + 3.2, cpy + 5.2 + f_off * 0.85, 1.45), (0.28, 0.30, 2.9), mats["showcase_blue"], 1.5)
        mb_decor.add_box((cpx + 3.2, cpy + 5.2, 2.75), (0.34, 4.0, 0.32), mats["showcase_blue"], 1.8)
        mb_decor.add_box((cpx + 3.2, cpy + 5.2, 1.55), (0.14, 3.2, 1.85), mats["showcase_red"], 1.5)
        mb_decor.add_textured_panel_x(cpx + 3.11, cpy + 3.72, cpy + 6.68, 0.72, 2.38, mats["honor_board"], facing="-X")

    # 5c. Outdoor Art Exhibition Easels along East Pergola facing 艺术馆·报告厅 (v3_013128_10.jpg!)
    for idx_e, ey_e in enumerate((12.8, 16.0, 22.8)):
        ex_e = 78.6
        pmat = mats["art_painting_a"] if idx_e % 2 == 0 else mats["art_painting_b"]
        mb_decor.add_box((ex_e - 0.22, ey_e - 0.26, 0.85), (0.06, 0.06, 1.72), mats["int_pine_wood"], 1.0, rot_y=0.14)
        mb_decor.add_box((ex_e - 0.22, ey_e + 0.26, 0.85), (0.06, 0.06, 1.72), mats["int_pine_wood"], 1.0, rot_y=0.14)
        mb_decor.add_box((ex_e + 0.26, ey_e, 0.78), (0.06, 0.06, 1.62), mats["int_pine_wood"], 1.0, rot_y=-0.26)
        mb_decor.add_box((ex_e - 0.18, ey_e, 1.08), (0.06, 0.86, 0.68), mats["int_pine_wood"], 1.0, rot_y=0.14)
        mb_decor.add_textured_panel_x(ex_e - 0.24, ey_e - 0.38, ey_e + 0.38, 0.78, 1.38, pmat, facing="-X")

    # 6. Stylized Forked Multi-Crown Trees, Organic Flowerbeds, Lamps, Notice Boards, Bike Shelter, Benches
    mb_trees = MeshBuilder("INST_TREES_AND_SHRUBS", col, mat_list)

    def ground_z_at(gx: float, gy: float) -> float:
        # Match raised west sports terrace (+0.90m) & perimeter slopes so no tree trunk floats or sinks!
        if -105.0 <= gx <= -23.2 and -84.2 <= gy <= 60.6:
            return terrace_z
        if -109.5 <= gx < -105.0 and -84.2 <= gy <= 60.6:
            return terrace_z * (gx + 109.5) / 4.5
        if -105.0 <= gx <= -23.2 and -89.0 <= gy < -84.2:
            return terrace_z * (gy + 89.0) / 4.8
        return 0.0

    def add_tree(tx: float, ty: float, scale: float = 1.0, with_pit: bool = False, with_stakes: bool = False) -> None:
        tz_g = ground_z_at(tx, ty)
        h_trunk = 3.1 * scale
        if with_pit:
            mb_trees.add_box((tx, ty, tz_g + 0.08), (1.75 * scale, 1.75 * scale, 0.16), mats["stone_light"], 2.0)
            mb_trees.add_box((tx, ty, tz_g + 0.14), (1.42 * scale, 1.42 * scale, 0.08), mats["lawn"], 2.0)
        if with_stakes:
            # Subtle green-painted wooden tripod support stakes (teaching_facade_sunset.webp!)
            for a_st in (0.0, 2.094, 4.188):
                sx_st = tx + math.cos(a_st) * 0.55 * scale
                sy_st = ty + math.sin(a_st) * 0.55 * scale
                mb_trees.add_cylinder((sx_st, sy_st, tz_g + 0.85 * scale), 0.032, 0.025, 1.75 * scale, 5, mats["foliage_a"], rot_z=a_st, rot_y=-0.30)
        # Tapered organic bark trunk tucked cleanly inside forked crown (hides cylinder cap!) + 4 primary branches
        mb_trees.add_cylinder((tx, ty, tz_g + h_trunk * 0.46), 0.24 * scale, 0.095 * scale, h_trunk * 0.94, 8, mats["bark"], tile_size=1.8)
        branch_specs = [
            (0.45, 0.52, 1.55),
            (2.05, 0.48, 1.48),
            (3.65, 0.55, 1.52),
            (5.15, 0.46, 1.40),
        ]
        rot_seed = rng.uniform(0, math.pi * 2.0)
        for b_az, b_tilt, b_len in branch_specs:
            az = b_az + rot_seed
            mb_trees.add_cylinder(
                (tx + math.cos(az) * 0.40 * scale, ty + math.sin(az) * 0.40 * scale, tz_g + h_trunk * 0.88),
                0.09 * scale, 0.042 * scale, b_len * scale, 6, mats["bark"], rot_z=az, rot_y=b_tilt, tile_size=1.4,
            )
        # 3 stacked crown tiers of crisp overlapping botanical leaf-spray cards (full, airy, natural canopy!)
        crown_tiers = [
            (9, 1.55, tz_g + h_trunk + 0.95 * scale, 2.35, 2.05, 0.42),
            (10, 1.12, tz_g + h_trunk + 1.82 * scale, 2.45, 2.15, 0.18),
            (5, 0.48, tz_g + h_trunk + 2.55 * scale, 2.15, 1.90, 0.72),
        ]
        for n_cards, rad_xy, z_base, cw_b, ch_b, pitch_b in crown_tiers:
            for k in range(n_cards):
                ang_k = (2.0 * math.pi * k) / n_cards + rot_seed + rng.uniform(-0.28, 0.28)
                r_k = rad_xy * scale * rng.uniform(0.68, 1.14)
                lmat = mats["leaf_camphor_a"] if (k % 2 == 0) else mats["leaf_camphor_b"]
                mb_trees.add_foliage_card(
                    (tx + math.cos(ang_k) * r_k, ty + math.sin(ang_k) * r_k, z_base + rng.uniform(-0.25, 0.28) * scale),
                    cw_b * scale * rng.uniform(0.88, 1.16),
                    ch_b * scale * rng.uniform(0.88, 1.16),
                    lmat,
                    rot_z=ang_k + math.pi * 0.5 + rng.uniform(-0.35, 0.35),
                    rot_x=pitch_b + rng.uniform(-0.32, 0.32),
                    rot_y=rng.uniform(-0.22, 0.22),
                    bend=0.22,
                )

    tree_coords: list[tuple[float, float, float]] = []
    # West greenbelt park trees (clear Confucius statue plaza at x=2.5..11.8, y=0..15!)
    for ty in range(-44, 34, 12):
        tx_cand = rng.uniform(3.2, 7.0)
        ty_cand = ty + rng.uniform(-2.0, 2.0)
        if not (0.5 <= ty_cand <= 15.0):
            tree_coords.append((tx_cand, ty_cand, rng.uniform(0.9, 1.22)))
        if rng.random() > 0.45:
            tx2 = rng.uniform(7.6, 10.2)
            ty2 = ty + rng.uniform(2.0, 5.0)
            if not (0.5 <= ty2 <= 15.0):
                tree_coords.append((tx2, ty2, rng.uniform(0.72, 0.96)))
    # Lush grove framing Morning Pond (晨池) at far north of basketball courts (kept clear of boulevard!)
    for (tx, ty, sc) in [(-1.5, 38.0, 1.02), (-1.2, 52.0, 1.12), (9.8, 37.5, 0.88), (10.2, 54.0, 0.98)]:
        tree_coords.append((tx, ty, sc))
    # Courtyard garden trees between teaching wings B1..B6 (keep B1 lobby & honor wall clear!)
    for cy_g in (-45.5, -18.5, 6.5, 31.5, 57.5):
        for tx_g in (35.0, 44.5, 53.0, 61.0):
            if cy_g == 57.5 and 48.0 <= tx_g <= 64.0:
                continue  # Keep B1 dorm front lobby entrance canopy & steps completely clear!
            if cy_g == -45.5 and 49.0 <= tx_g <= 64.0:
                continue  # Keep "做豪迈的中国人" gantry & honor board wide open!
            tree_coords.append((tx_g + rng.uniform(-1.2, 1.2), cy_g + rng.choice([-3.6, 3.6]), rng.uniform(0.72, 0.98)))
    # Framing trees around Deer Garden (鹿苑花园) & South facade (keep B6 glass cube & pool edge clear!)
    for (tx, ty, sc) in [
        (81.5, -19.0, 1.05), (100.0, -21.0, 1.15), (101.5, -43.0, 1.05), (82.0, -45.0, 0.95),
        (11.6, -52.5, 0.92), (38.5, -75.8, 0.98), (52.0, -76.5, 1.05), (66.0, -76.0, 1.0), (82.0, -76.5, 1.12),
        (-95.0, -78.0, 1.1), (-86.0, -84.0, 0.95), (-65.0, -85.0, 1.05), (-44.0, -85.0, 1.0),
    ]:
        tree_coords.append((tx, ty, sc))
    # Perimeter street trees (kept cleanly clear of the east & north internal service road + back gate!)
    for ty in range(-78, 82, 14):
        tree_coords.append((113.8, ty, rng.uniform(0.95, 1.22)))
        if not (46 <= ty <= 62):
            tree_coords.append((-107.0 + rng.uniform(-1.5, 1.5), ty, rng.uniform(0.95, 1.2)))
    for tx in range(-100, 110, 18):
        if not (-22 <= tx <= 68):
            tree_coords.append((tx, -93.0, rng.uniform(0.9, 1.15)))
        if not (-10 <= tx <= 114):
            tree_coords.append((tx, 89.2, rng.uniform(0.95, 1.2)))

    def place_tree(tx: float, ty: float, sc: float, with_pit: bool, with_stakes: bool, idx: int) -> None:
        # Always mirror legacy add_tree RNG consumption first (preserves downstream random layout).
        _advance_legacy_tree_rng(rng)
        tz_g = ground_z_at(tx, ty)
        trng = random.Random(((idx * 2654435761) ^ int(round(tx * 100.0)) ^ (int(round(ty * 100.0)) << 7)) & 0x7FFFFFFF)
        in_pit = (-2.5 <= tx <= 14.0 and -80.0 <= ty <= -50.0)
        in_west = (2.0 <= tx <= 12.5 and -48.0 <= ty <= 36.0)
        near_pond = (-4.0 < tx < 14.0 and 34.0 <= ty <= 58.0)
        in_deer = (78.0 <= tx <= 104.0 and -47.0 <= ty <= -17.0)
        is_perim = (tx > 108.0 or tx < -95.0 or ty < -88.0 or ty > 85.0)
        r = trng.random()
        if in_pit:
            asset, variant, s_mul = "tree_small_02", "camphor", 1.0
        elif is_perim:
            if trng.random() < 0.30:
                asset, variant, s_mul = "fir_tree_01", "cedar", 0.92
            elif r < 0.48:
                asset, variant, s_mul = "jacaranda_tree", "camphor_green", 0.86
            else:
                asset, variant, s_mul = "tree_small_02", "camphor", 1.0
        elif in_west or near_pond:
            if r < 0.56:
                asset = "island_tree_01" if trng.random() < 0.5 else "island_tree_02"
                variant, s_mul = "camphor_light", 1.08
            elif r < 0.86:
                asset, variant, s_mul = "tree_small_02", "camphor", 1.0
            else:
                asset, variant, s_mul = "jacaranda_tree", "camphor_green", 0.82
        elif in_deer:
            if r < 0.52:
                asset, variant, s_mul = "jacaranda_tree", "camphor_green", 0.86
            else:
                asset, variant, s_mul = "tree_small_02", "camphor", 1.0
        else:
            if r < 0.58:
                asset, variant, s_mul = "tree_small_02", "camphor", 1.0
            elif r < 0.82:
                asset, variant, s_mul = "jacaranda_tree", "camphor_green", 0.84
            else:
                asset, variant, s_mul = "island_tree_01", "camphor_light", 1.05
        yaw = trng.uniform(0.0, math.pi * 2.0)
        placed = asset_lib.place_cc0(
            asset, (tx, ty, tz_g - 0.10), col, variant=variant, yaw=yaw, scale=sc * s_mul, tag="INST"
        )
        if placed is None:
            add_tree(tx, ty, sc, with_pit=with_pit, with_stakes=with_stakes)
            return
        if with_pit:
            mb_trees.add_box((tx, ty, tz_g + 0.08), (1.75 * sc, 1.75 * sc, 0.16), mats["stone_light"], 2.0)
            mb_trees.add_box((tx, ty, tz_g + 0.14), (1.42 * sc, 1.42 * sc, 0.08), mats["lawn"], 2.0)
        if with_stakes:
            # Green-painted wooden tripod support stakes (teaching_facade_sunset.webp!)
            for a_st in (0.0, 2.094, 4.188):
                sx_st = tx + math.cos(a_st) * 0.55 * sc
                sy_st = ty + math.sin(a_st) * 0.55 * sc
                mb_trees.add_cylinder((sx_st, sy_st, tz_g + 0.85 * sc), 0.032, 0.025, 1.75 * sc, 5, mats["foliage_a"], rot_z=a_st, rot_y=-0.30)

    for idx_t, (tx, ty, sc) in enumerate(tree_coords):
        place_tree(
            tx,
            ty,
            sc,
            with_pit=(-2.5 <= tx <= 14.0 and -80.0 <= ty <= -50.0),
            with_stakes=(2.5 <= tx <= 11.0 and -46.0 <= ty <= 34.0),
            idx=idx_t,
        )

    # Organic layered shrub beds across courtyards (instanced shared-mesh CC0 shrub masters)
    for (hx, hy, sx) in [
        (40.0, -49.5, 5.2), (55.0, -49.5, 4.8), (42.0, -22.5, 4.5), (56.0, -14.5, 4.5),
        (42.0, 10.5, 4.6), (56.0, 27.5, 4.6), (4.8, -34.0, 3.8), (4.8, -6.0, 3.8), (4.8, 22.0, 4.0),
    ]:
        _place_shrub_bed(asset_lib, col, hx, hy, sx, rng, mats, mb_fallback=mb_trees)

    # Outer greenbelt background tree belt beyond perimeter roads (instanced conifer/camphor masters)
    def place_bg_tree(tx: float, ty: float, scale: float = 1.0) -> None:
        rot_seed = rng.uniform(0, math.pi * 2.0)  # mirror legacy rng consumption
        trng = random.Random(int(abs(tx * 131.0 + ty * 977.0)) & 0x7FFFFFFF)
        r = trng.random()
        if r < 0.55:
            asset, variant, s_mul = "fir_tree_01", "cedar", 0.95
        elif r < 0.82:
            asset, variant, s_mul = "jacaranda_tree", "camphor_green", 0.88
        else:
            asset, variant, s_mul = "tree_small_02", "camphor", 1.05
        placed = asset_lib.place_cc0(
            asset, (tx, ty, -0.10), col, variant=variant, yaw=trng.uniform(0.0, math.pi * 2.0), scale=scale * s_mul, tag="INST"
        )
        if placed is not None:
            return
        # Legacy background billboard fallback
        h_trunk = 3.4 * scale
        mb_trees.add_cylinder((tx, ty, h_trunk * 0.45), 0.28 * scale, 0.12 * scale, h_trunk * 0.90, 6, mats["bark"], tile_size=2.0)
        for k in range(8):
            ang_k = (2.0 * math.pi * k) / 8.0 + rot_seed
            r_k = (1.15 if k < 6 else 0.35) * scale
            z_b = h_trunk + (1.15 if k < 6 else 2.25) * scale
            mb_trees.add_foliage_card(
                (tx + math.cos(ang_k) * r_k, ty + math.sin(ang_k) * r_k, z_b),
                2.85 * scale, 2.55 * scale,
                mats["leaf_camphor_a"] if k % 2 == 0 else mats["leaf_camphor_b"],
                rot_z=ang_k + math.pi * 0.5,
                rot_x=0.35 if k < 6 else 0.68,
                bend=0.18,
            )

    for ty in range(-96, 108, 17):
        place_bg_tree(-136.0 + rng.uniform(-3.0, 2.0), ty + rng.uniform(-2.5, 2.5), rng.uniform(1.35, 1.85))
        place_bg_tree(140.0 + rng.uniform(-2.0, 3.0), ty + rng.uniform(-2.5, 2.5), rng.uniform(1.30, 1.75))
    for tx in range(-124, 130, 19):
        place_bg_tree(tx + rng.uniform(-2.5, 2.5), 116.0 + rng.uniform(-2.0, 3.5), rng.uniform(1.35, 1.85))

    objs.append(mb_trees.build())

    # Modern dark-charcoal street lamps & bollards (beveled procedural masters; photo-grounded)
    pathway_lamp_coords = {(1.0, -36.0), (1.0, -10.0), (1.0, 18.0)}
    for (lx, ly) in [
        (12.2, -48.0), (12.2, -26.0), (12.2, -4.0), (12.2, 18.0), (12.2, 40.0),
        (9.2, -70.0), (9.2, -55.0), (1.0, -36.0), (1.0, -10.0), (1.0, 18.0),
        (78.6, -36.0), (78.6, -6.0), (78.6, 24.0), (78.6, 52.0),
        # Internal East & North service road lighting hugging curbs (zero road obstruction!)
        (104.2, -62.0), (104.2, -32.0), (104.2, -2.0), (104.2, 28.0), (104.2, 58.0),
        (18.0, 81.2), (46.0, 81.2), (74.0, 81.2), (98.0, 81.2),
    ]:
        lamp_key = "street_lamp_pathway" if (lx, ly) in pathway_lamp_coords else "street_lamp_double"
        placed = asset_lib.place_prop(lamp_key, (lx, ly, ground_z_at(lx, ly)), col, yaw=0.0, tag="INST")
        if placed is not None:
            continue
        mb_decor.add_cylinder((lx, ly, 2.35), 0.085, 0.055, 4.7, 7, mats["metal_dark"])
        mb_decor.add_cylinder((lx, ly, 0.35), 0.16, 0.12, 0.7, 7, mats["metal_dark"])
        mb_decor.add_box((lx, ly, 4.72), (1.28, 0.10, 0.09), mats["metal_dark"], 1.0)
        mb_decor.add_box((lx - 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
        mb_decor.add_box((lx + 0.56, ly, 4.62), (0.34, 0.22, 0.10), mats["lamp_glow"], 1.0)
    for (blx, bly) in [
        (33.0, -47.2), (41.0, -47.2), (49.0, -47.2), (57.0, -47.2),
        (11.8, -58.0), (11.8, -66.0), (11.8, -34.0), (11.8, -20.0), (11.8, 30.0),
        (83.0, -36.0), (96.0, -28.0),
    ]:
        placed = asset_lib.place_prop("street_lamp_bollard", (blx, bly, ground_z_at(blx, bly)), col, yaw=0.0, tag="INST")
        if placed is not None:
            continue
        mb_decor.add_cylinder((blx, bly, 0.38), 0.075, 0.075, 0.76, 6, mats["metal_dark"])
        mb_decor.add_cylinder((blx, bly, 0.68), 0.082, 0.082, 0.14, 6, mats["lamp_glow"])

    # Campus Notice Boards (校园宣传栏 — facing South plaza & East wide boulevard, clear of trees & lamps!)
    for (nbx, nby, nrot) in [(21.0, -75.8, 0.0), (11.4, -15.5, math.pi * 0.5)]:
        mb_decor.add_box((nbx, nby, 1.25), (3.4, 0.26, 1.9), mats["metal_dark"], 2.0, rot_z=nrot)
        mb_decor.add_box((nbx, nby, 2.28), (3.7, 0.55, 0.16), mats["brick_warm"], 2.0, rot_z=nrot)
        if nrot == 0.0:
            mb_decor.add_textured_panel_y(nbx - 1.55, nbx + 1.55, nby - 0.15, 0.42, 2.05, mats["notice_board"], facing="-Y")
        else:
            mb_decor.add_textured_panel_x(nbx + 0.15, nby - 1.55, nby + 1.55, 0.42, 2.05, mats["notice_board"], facing="+X")

    # Dual Bicycle Parking Sheds EAST of main gate sign wall — BOTH inside & outside campus fence!
    bs_cfg = layout["landmarks"].get("bikeSheds")
    if bs_cfg:
        inner = bs_cfg["inner"]
        outer = bs_cfg["outer"]
        _add_bike_shed(mb_props_col, mb_decor, inner["center"][0], inner["center"][1], inner["size"][0], inner["size"][1], inner["size"][2], mats, asset_lib=asset_lib, col=col)
        _add_bike_shed(mb_props_col, mb_decor, outer["center"][0], outer["center"][1], outer["size"][0], outer["size"][1], outer["size"][2], mats, asset_lib=asset_lib, col=col)
        # Paved access paths linking inner bike shed to south plaza & 麓山楼 south front
        mb_decor.add_box_bounds(24.0, inner["center"][0] - inner["size"][0] * 0.5, -86.6, -83.8, -0.01, 0.024, mats["paving_courtyard"], 3.5)
        mb_decor.add_box_bounds(inner["center"][0] - 1.8, inner["center"][0] + 1.8, inner["center"][1] + inner["size"][1] * 0.5, -70.0, -0.01, 0.024, mats["paving_courtyard"], 3.5)
    objs.append(mb_props_col.build())

    # Courtyard benches (instanced CC0 modular_street_seating) + paired recycling trash bins
    for (bx, by, rot) in [
        (23.4, -52.0, 0.0), (23.4, -39.5, 0.0), (23.4, -15.5, 0.0), (23.4, 9.2, 0.0),
        (9.6, -59.5, math.pi * 0.5), (1.8, -28.0, math.pi * 0.5),
        (71.4, -46.0, math.pi * 0.5), (71.4, -18.5, math.pi * 0.5), (77.8, 6.5, math.pi * 0.5), (77.8, 31.5, math.pi * 0.5),
    ]:
        bench = asset_lib.place_cc0(
            "modular_street_seating", (bx, by, ground_z_at(bx, by)), col,
            variant="charcoal_teak", yaw=rot + math.pi, scale=1.0, tag="INST",
        )
        if bench is None:
            mb_decor.add_box((bx, by, 0.46), (1.8, 0.55, 0.10), mats["wood_trim"], 1.5, rot_z=rot)
            mb_decor.add_box((bx, by - (0.24 if rot == 0.0 else 0.0), 0.80), (1.8, 0.08, 0.45), mats["wood_trim"], 1.5, rot_z=rot)
            mb_decor.add_box((bx, by, 0.22), (1.5, 0.46, 0.44), mats["metal_dark"], 1.5, rot_z=rot)
        if bx < 70.0:
            for dbx, bmat in ((1.45, mats["bin_blue"]), (1.92, mats["bin_green"])):
                mb_decor.add_box((bx + dbx, by, 0.04), (0.42, 0.42, 0.08), mats["concrete_dark"], 1.0)
                mb_decor.add_box((bx + dbx, by, 0.47), (0.36, 0.36, 0.78), bmat, 1.0)
                mb_decor.add_box((bx + dbx, by, 0.89), (0.39, 0.39, 0.08), mats["metal_dark"], 1.0)
                mb_decor.add_box((bx + dbx, by - 0.16, 0.74), (0.24, 0.06, 0.12), mats["couplet_black"], 1.0)

    # V2 CC0 planters, potted plants, aircon units, CCTV cameras & municipal fire hydrants
    # (anchors and heights follow docs/V2_VISUAL_GROUNDING.md §3.3–3.4)
    potted_planter_specs = [
        # (asset_id, variant, x, y, z, yaw, scale)
        # Main gate sign wall flankers (terracotta pots with bushy camellia/osmanthus)
        ("potted_plant_01", "terracotta", 8.6, -86.6, 0.05, 0.0, 1.0),
        ("potted_plant_01", "terracotta", 33.6, -86.6, 0.05, 1.3, 1.0),
        # B6 麓山楼 south entrance flankers + box planters
        ("potted_plant_01", "terracotta", 57.4, -71.3, 0.05, 0.4, 1.0),
        ("potted_plant_01", "terracotta", 62.6, -71.3, 0.05, 2.1, 1.0),
        ("planter_box_01", "dark_slate", 54.6, -71.2, 0.02, 0.0, 1.0),
        ("planter_box_01", "dark_slate", 65.4, -71.2, 0.02, 0.0, 1.0),
        # B1 dormitory south lobby flankers
        ("planter_box_01", "dark_slate", 51.15, 62.95, 0.02, 0.0, 1.0),
        ("planter_box_01", "dark_slate", 60.85, 62.95, 0.02, 0.0, 1.0),
        ("potted_plant_01", "terracotta", 48.4, 63.1, 0.02, 0.8, 1.0),
        ("potted_plant_01", "terracotta", 63.6, 63.1, 0.02, 1.9, 1.0),
        # Corridor gallery small pots along East pergola (B2–B5 spine)
        ("potted_plant_02", None, 73.2, -50.0, 0.05, 0.3, 1.0),
        ("potted_plant_04", None, 73.2, -42.0, 0.05, 1.1, 1.0),
        ("potted_plant_02", None, 73.2, -30.0, 0.05, 2.0, 1.0),
        ("potted_plant_04", None, 73.2, -16.0, 0.05, 0.7, 1.0),
        ("potted_plant_02", None, 73.2, 4.0, 0.05, 1.5, 1.0),
        ("potted_plant_04", None, 73.2, 16.0, 0.05, 2.6, 1.0),
        ("potted_plant_02", None, 73.2, 32.0, 0.05, 0.2, 1.0),
        ("potted_plant_04", None, 73.2, 54.0, 0.05, 1.8, 1.0),
    ]
    # Flagpole podium corner pedestals (4 pots atop the stone corner bollard planters, Z = 2.07 m)
    fp_cfg = layout.get("sports", {}).get("flagpoles")
    if fp_cfg:
        ffx, ffy = fp_cfg["center"]
        ffw, ffd, ffh = fp_cfg["platformSize"]
        for (bx_f, by_f) in [(-ffw * 0.44, -ffd * 0.40), (ffw * 0.44, -ffd * 0.40), (-ffw * 0.44, ffd * 0.40), (ffw * 0.44, ffd * 0.40)]:
            potted_planter_specs.append(("potted_plant_01", "terracotta", ffx + bx_f, ffy + by_f, terrace_z + ffh + 0.72, 0.0, 0.95))
    for (aid_p, var_p, px_p, py_p, pz_p, yaw_p, sc_p) in potted_planter_specs:
        asset_lib.place_cc0(aid_p, (px_p, py_p, pz_p), col, variant=var_p, yaw=yaw_p, scale=sc_p, tag="INST")
    # Extra exterior aircon units (B6 south facade x2, B1 north wall x1, E_HALL west wall x1)
    for (ax_p, ay_p, az_p, ayaw_p) in [
        (40.0, -70.22, 4.30, 0.0),
        (80.0, -70.22, 4.30, 0.0),
        (36.0, 79.72, 4.60, math.pi),
        (79.78, 30.0, 3.40, -math.pi * 0.5),
    ]:
        asset_lib.place_cc0("exterior_aircon_unit", (ax_p, ay_p, az_p), col, variant="clean_grey", yaw=ayaw_p, tag="DECOR")
    # East pergola CCTV camera
    asset_lib.place_cc0("security_camera_01", (74.6, 22.0, 3.62), col, variant="clean_white", yaw=-math.pi * 0.5, tag="DECOR")
    # Municipal crimson fire hydrants along service roads
    for (hx_p, hy_p) in [(104.3, -48.0), (104.3, 35.0), (28.0, 81.4)]:
        asset_lib.place_cc0("fire_hydrant", (hx_p, hy_p, ground_z_at(hx_p, hy_p)), col, variant="municipal_red", yaw=0.0, tag="INST")

    objs.append(mb_decor.build())

    # 7. Varied stepped high-rise residential skyline towers + distant Yuelu Mountain horizon ring!
    mb_sky = MeshBuilder("DECOR_SKYLINE_TOWERS", col, mat_list)
    for idx, t in enumerate(layout["surroundingTowers"]):
        tcx, tcy = t["center"]
        tsx, tsy, tsz = t["size"]
        tmat = mats["tower_facade"] if idx % 2 == 0 else mats["tower_facade_cool"]
        mb_sky.add_box((tcx, tcy, tsz * 0.5), (tsx, tsy, tsz), tmat, tile_size=28.0)
        mb_sky.add_box((tcx, tcy, tsz + 0.9), (tsx - 1.2, tsy - 1.2, 1.8), mats["tower_roof"], tile_size=14.0)
        mb_sky.add_box((tcx + (tsx * 0.14 if idx % 2 == 0 else -tsx * 0.14), tcy, tsz + 3.4), (tsx * 0.42, tsy * 0.48, 3.6), mats["tower_roof"], tile_size=12.0)
        # Detailed commercial podium with recessed dark shopfront glass band, stone piers, base plinth & cornice cap
        pw_p, pd_p, ph_p = tsx + 5.0, tsy + 4.0, 7.2
        mb_sky.add_box((tcx, tcy, 0.45), (pw_p + 0.4, pd_p + 0.4, 0.90), mats["concrete_dark"], tile_size=14.0)
        mb_sky.add_box((tcx, tcy, 3.65), (pw_p - 0.3, pd_p - 0.3, 5.5), mats["glass_blue"], tile_size=10.0)
        # Upper podium spandrel fascia + projecting stone cornice cap
        mb_sky.add_box((tcx, tcy, 6.45), (pw_p + 0.2, pd_p + 0.2, 1.55), mats["stone_light"], tile_size=14.0)
        mb_sky.add_box((tcx, tcy, ph_p + 0.24), (pw_p + 0.9, pd_p + 0.9, 0.48), mats["stone_light"], tile_size=14.0)
        # Corner & rhythmic stone podium pilasters framing shopfront bays
        for sx_p in (-0.48, -0.16, 0.16, 0.48):
            mb_sky.add_box((tcx + sx_p * pw_p, tcy - pd_p * 0.49, 3.65), (1.45, 0.65, 6.4), mats["stone_light"], tile_size=10.0)
            mb_sky.add_box((tcx + sx_p * pw_p, tcy + pd_p * 0.49, 3.65), (1.45, 0.65, 6.4), mats["stone_light"], tile_size=10.0)
        for sy_p in (-0.46, 0.0, 0.46):
            mb_sky.add_box((tcx - pw_p * 0.49, tcy + sy_p * pd_p, 3.65), (0.65, 1.45, 6.4), mats["stone_light"], tile_size=10.0)
            mb_sky.add_box((tcx + pw_p * 0.49, tcy + sy_p * pd_p, 3.65), (0.65, 1.45, 6.4), mats["stone_light"], tile_size=10.0)
        # Subtle mid-height cornice trim belt for architectural rhythm
        mb_sky.add_box((tcx, tcy, tsz * 0.52), (tsx + 0.6, tsy + 0.6, 0.75), mats["stone_light"], tile_size=16.0)
    # Two-tier layered rolling distant mountains (岳麓山 / 梅溪湖 backdrop) with rich depth separation
    for i in range(18):
        ang = (2.0 * math.pi * i) / 18.0 + 0.14
        dist_f = 248.0 + 14.0 * math.cos(ang * 4.0)
        mx = math.cos(ang) * dist_f
        my = math.sin(ang) * dist_f
        mh = 12.0 + 9.0 * (0.5 + 0.5 * math.sin(ang * 6.0 + 0.5))
        mb_sky.add_icosphere((mx, my, mh * 0.12 - 5.5), (72.0, 38.0, mh), 2, mats["mountain_mid"], rot_z=ang + math.pi * 0.5, smooth=True)
    n_mtn = 22
    for i in range(n_mtn):
        ang = (2.0 * math.pi * i) / n_mtn
        dist_m = 308.0 + 18.0 * math.sin(ang * 3.0 + 0.4)
        mx = math.cos(ang) * dist_m
        my = math.sin(ang) * dist_m
        mh = 20.0 + 14.0 * (0.5 + 0.5 * math.sin(ang * 5.0 + 1.1)) + (9.0 if 0.2 < ang < 2.2 else 0.0)
        mb_sky.add_icosphere((mx, my, mh * 0.12 - 5.0), (88.0, 48.0, mh), 2, mats["mountain_haze"], rot_z=ang + math.pi * 0.5, smooth=True)
    objs.append(mb_sky.build())

    return objs
