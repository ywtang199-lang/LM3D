"""Campus environment generator aligned with real Lushan Meixihu HS photos & user corrections."""
from __future__ import annotations

import math
import random
from typing import Any
import bpy
from .common import MeshBuilder, get_or_create_collection
from .arch_profiles import ArchMesh
from .asset_library import AssetLibrary
from .buildings import _build_3d_vertical_sign
from .gate_pond_modules import GatePondKit, build_gate_module, build_pond_module
from .backgate_corridor_modules import (
    BGATE_BOOTH_X1,
    BGATE_WEST_PIER_X,
    BackGateCorridorKit,
    _add_rotated_box,
    build_back_gate,
    build_east_spine,
    build_exhibition,
)
from .pavilion_rostrum_modules import (
    FLAG_BOLLARD_COORDS,
    PavilionRostrumKit,
    build_deer_garden_pavilion,
    ensure_module4_materials,
)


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
    # V3 Phase E1: dark fine-asphalt pad with crisp white parking-bay lines (v2_P020498).
    mb_decor.add_box((cx, cy, 0.03), (length_x + 0.8, depth_y + 0.6, 0.08), mats["asphalt"], 3.5)
    n_lanes = max(2, int((length_x - 1.0) / 1.05))
    lane_x0 = cx - (n_lanes - 1) * 0.525 - 0.525
    for k_l in range(n_lanes + 1):
        mb_decor.add_box(
            (lane_x0 + k_l * 1.05, cy, 0.078), (0.07, depth_y - 0.5, 0.012), mats["road_line"], 1.0,
        )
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


# Round 2 W1-B: all four teaching wings (2#–5#) share the same entry-clearance envelope.
_TEACHING_WING_S = (-37.75, -12.75, 12.25, 37.25)
# Round 2 W1-B site clearances (7# NW terrace/grand stairs/east ramp/return stair,
# 5# annex footprint, and the 3rd center basketball court strip).
_ANNEX_CLEAR_RECT = (79.5, 96.5, 44.5, 53.5)
_COURT3_CLEAR_RECT = (-23.7, -6.7, -24.1, 2.1)
# Round 2 W1-B east corridor / 8# seam: pavers at Z=0.020 replace GROUND_CAMPUS here so the
# unified GROUND_EAST_CORRIDOR_SEAM slab is the top walkable surface (no 5 cm lip poke-through).
_SEAM_CUT_RECTS = (
    (72.50, 79.20, -54.0, 64.5),
    (79.20, 80.00, 17.50, 20.50),
    (79.20, 80.00, 24.50, 27.50),
)


def _in_b4_entry_clear(x: float, y: float) -> bool:
    """Round 2 W1-B: keep all 4 teaching wings' west mouth, south steps & east opening clear."""
    for s_wing in _TEACHING_WING_S:
        v = y - s_wing
        if 14.26 <= x <= 24.50 and 0.50 <= v <= 4.30:
            return True   # west ramp/entry (expanded 0.50 m)
        if 30.50 <= x <= 34.70 and -3.87 <= v <= -0.82:
            return True   # south 3-step entrance / stair foot (expanded 0.50 m)
        if 69.50 <= x <= 73.00 and 0.50 <= v <= 4.00:
            return True   # east ramp/opening
    return False


def _in_round2_site_clear(x: float, y: float) -> bool:
    """Round 2 W1-B: keep 7# NW terrace, 5# annex & central court 3 free of landscape props."""
    if -91.0 <= x <= -13.0 and 59.0 <= y <= 91.2:
        return True       # 7# NW elevated terrace, grand stairs, east ramp & east return stair
    ax0, ax1, ay0, ay1 = _ANNEX_CLEAR_RECT
    if ax0 <= x <= ax1 and ay0 <= y <= ay1:
        return True       # 5# annex footprint (X 80..96, Y 45..53, +0.50 m)
    cx0, cx1, cy0, cy1 = _COURT3_CLEAR_RECT
    if cx0 <= x <= cx1 and cy0 <= y <= cy1:
        return True       # 3rd center basketball court (bb_center, C = -11)
    return False


def _in_round2_clear(x: float, y: float) -> bool:
    return _in_b4_entry_clear(x, y) or _in_round2_site_clear(x, y)


def _make_fence_grille_mesh(mats: dict[str, bpy.types.Material], light: bool):
    """Shared 6.0 m 45-degree slanted iron grille bay master (instanced along all fence runs)."""
    name = "ARCH_FENCE_GRILLE_LIGHT" if light else "ARCH_FENCE_GRILLE_DARK"
    iron = mats["metal_white"] if light else mats["metal_dark"]
    am = ArchMesh(name, ())
    bay_w = 6.0
    clear_half = max(0.30, bay_w * 0.5 - 0.30)
    n_slats = 9
    slat_len = 1.30 / math.cos(math.pi * 0.25)
    for kd in range(n_slats):
        off_l = -clear_half + kd * (2.0 * clear_half / (n_slats - 1))
        _add_rotated_box(
            am, (off_l, 0.0, 1.51), (0.048, 0.048, slat_len),
            (0.0, math.pi * 0.25, 0.0), iron, bevel=0.0, tile=1.0,
        )
    # Bottom & top rails plus slim vertical stiles framing the grille bay.
    _add_rotated_box(am, (0.0, 0.0, 0.94), (bay_w - 0.48, 0.07, 0.07), (0.0, 0.0, 0.0), iron, bevel=0.0, tile=2.0)
    _add_rotated_box(am, (0.0, 0.0, 2.08), (bay_w - 0.48, 0.07, 0.07), (0.0, 0.0, 0.0), iron, bevel=0.0, tile=2.0)
    for st_side in (-1.0, 1.0):
        st_off = st_side * (clear_half + 0.03)
        _add_rotated_box(am, (st_off, 0.0, 1.51), (0.06, 0.06, 1.20), (0.0, 0.0, 0.0), iron, bevel=0.0, tile=1.0)
    return am.finish(tri_limit=260)


def _subtract_rects(
    x0: float, x1: float, y0: float, y1: float,
    cuts: tuple[tuple[float, float, float, float], ...],
) -> list[tuple[float, float, float, float]]:
    pieces = [(x0, x1, y0, y1)]
    for cx0, cx1, cy0, cy1 in cuts:
        nxt: list[tuple[float, float, float, float]] = []
        for a0, a1, b0, b1 in pieces:
            if a1 <= cx0 or a0 >= cx1 or b1 <= cy0 or b0 >= cy1:
                nxt.append((a0, a1, b0, b1))
                continue
            if a0 < cx0:
                nxt.append((a0, cx0, b0, b1))
            if a1 > cx1:
                nxt.append((cx1, a1, b0, b1))
            ia0, ia1 = max(a0, cx0), min(a1, cx1)
            if b0 < cy0:
                nxt.append((ia0, ia1, b0, cy0))
            if b1 > cy1:
                nxt.append((ia0, ia1, cy1, b1))
        pieces = nxt
    return pieces


def build_environment(
    layout: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    asset_lib: AssetLibrary | None = None,
) -> list[bpy.types.Object]:
    objs: list[bpy.types.Object] = []
    rng = random.Random(2026)
    if asset_lib is None:
        asset_lib = AssetLibrary(mats, get_or_create_collection("MASTERS_HIDDEN"))
    # V2 Stage 2 Module 2 master cache (also registers its solid-only materials).
    gp_kit = GatePondKit(mats)
    # V2 Stage 2 Module 3 master cache (also registers its solid-only materials).
    bc_kit = BackGateCorridorKit(mats)
    mat_list = list(mats.values())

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
        for px0, px1, py0, py1 in _subtract_rects(x0, x1, y0, y1, _SEAM_CUT_RECTS):
            if px1 - px0 > 1e-4 and py1 - py0 > 1e-4:
                mb_gnd.add_box_bounds(px0, px1, py0, py1, -0.02, z_top, mat, tile)

    # Red-brick courtyard walkways between teaching wings B1..B6 with pale stone curb borders (supp_13.png!)
    # Stop cleanly at X = 72.05 m (west of east pergola plinths at 72.65 - 0.31 = 72.34)
    for wy in (-45.5, -18.5, 6.5, 31.5, 57.5):
        mb_gnd.add_box_bounds(24.0, 72.05, wy - 1.55, wy + 1.55, -0.01, 0.064, mats["paving_red"], 3.2)
        mb_gnd.add_box_bounds(24.0, 72.05, wy - 1.72, wy - 1.55, -0.01, 0.076, mats["stone_light"], 2.5)
        mb_gnd.add_box_bounds(24.0, 72.05, wy + 1.55, wy + 1.72, -0.01, 0.076, mats["stone_light"], 2.5)
    # Diagonal garden paths inside West greenbelt strip (skip y=2..14 so Confucius plaza sits cleanly on lawn!)
    for (py0, py1) in [(-46.0, -34.0), (-22.0, -10.0), (16.0, 28.0)]:
        dx, dy = 12.0, py1 - py0
        ang = math.atan2(dy, dx)
        ln = math.hypot(dx, dy)
        mb_gnd.add_box((5.2, 0.5 * (py0 + py1), 0.035), (ln, 2.2, 0.045), mats["paving_courtyard"], 4.0, rot_z=ang)
    # Smooth plaza connector linking West track road, reflecting pond & wide B6 entrance avenue
    mb_gnd.add_box_bounds(-12.0, 24.0, -76.0, -50.0, -0.02, 0.048, mats["paving_courtyard"], 4.5)
    # Main-gate entrance granite apron & flanking south sidewalk (grounds all 4 bollards,
    # retractable gate wheels/track, guard-booth apron & sign planter cleanly on stone paving;
    # z_top = 0.004 stays flush with z = 0.0 bases without burying track/flanges or z-fighting lawn).
    mb_gnd.add_box_bounds(-19.8, 37.0, -94.0, -88.98, -0.04, 0.004, mats["paving_courtyard"], 4.5)
    mb_gnd.add_box_bounds(-112.0, -19.8, -94.0, -90.0, -0.04, 0.004, mats["paving_courtyard"], 4.5)
    mb_gnd.add_box_bounds(37.0, 116.0, -94.0, -90.0, -0.04, 0.004, mats["paving_courtyard"], 4.5)
    # V3 Phase E1: continuous pale-granite footway outside the north back gate — kills the
    # exposed pale-green ground patch seen in v2_s2m3_web_north_gate.png.
    mb_gnd.add_box_bounds(-32.0, 116.0, 92.0, 96.0, -0.02, 0.042, mats["paving_courtyard"], 4.5)
    mb_gnd.add_box_bounds(-32.0, 116.0, 95.78, 96.12, -0.02, 0.152, mats["stone_light"], 3.0)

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

    # Reusable builders (mb_pond_rim removed: V2 Stage 2 Module 2 builds the pool shell)
    mb_water = MeshBuilder("WATER_REFLECTING_POND", col, mat_list)
    mb_decor = MeshBuilder("DECOR_CAMPUS_PROPS", col, mat_list)
    mb_props_col = MeshBuilder("COLLIDE_CAMPUS_PROPS", col, mat_list)

    # 2. Main Reflecting Pool, 16 machined micro-nozzles, curved north bank & Motto Boulder
    #    (V2 Stage 2 Module 2 — gate_pond_modules.py; exact water bounds & z = 0.09 locked).
    objs.extend(build_pond_module(layout, mats, col, gp_kit, mb_water, asset_lib=asset_lib, rng=rng))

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
            # V3 Phase E1: extra angular stepped boulders give the rockery a craggy,
            # terraced Danxia silhouette instead of one smooth rounded blob.
            (-2.05, -0.85, 0.52, (1.05, 0.92, 0.78), "danxia_rock"),
            (1.95, 0.78, 0.62, (0.96, 0.84, 0.72), "danxia_rock"),
            (-1.05, 1.25, 1.28, (0.88, 0.76, 0.80), "rock_grey"),
            (1.05, 1.35, 0.96, (0.80, 0.70, 0.66), "danxia_rock"),
            (0.15, -1.35, 0.46, (0.92, 0.80, 0.62), "danxia_rock"),
        ]
        # Always consume the 6 legacy rot_z RNG draws, even when a custom rockery override replaces the peaks.
        # (Extra V3 boulders use fixed angles so the legacy RNG stream stays byte-identical.)
        peak_rots = [rng_mp.uniform(0, math.pi) for _ in peak_specs[:6]]
        peak_rots += [0.37 * i + 0.71 for i in range(len(peak_specs) - 6)]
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
        # V3 Phase E1: 3-tier thin translucent falling-water sheets hugging the rock
        # steps (no more milky-white plastic ice pillars) + a fine foam ring at the base.
        for (wx_c, wy_c, wz_c, ww_c, wh_c, rot_w) in [
            (rx0 - 0.35, ry0 - 1.15, 2.06, 0.54, 0.82, 0.58),
            (rx0 - 0.62, ry0 - 1.75, 1.30, 0.72, 0.86, 0.50),
            (rx0 - 0.42, ry0 - 2.38, 0.56, 0.92, 0.84, 0.42),
        ]:
            mb_decor.add_box(
                (wx_c, wy_c - 0.10, wz_c - wh_c * 0.44),
                (ww_c * 0.88, 0.05, wh_c * 0.92),
                mats["water_film"], 1.5, rot_x=0.22,
            )
            mb_decor.add_box(
                (wx_c, wy_c - 0.28, wz_c - wh_c * 0.90),
                (ww_c * 0.66, 0.26, 0.05), mats["water_spray"], 1.0,
            )
        # Lush alpha-cutout arching canna lily fans (美人蕉) planted cleanly ON the grassy shoreline!
        for (cx_l, cy_l) in [(mcx - 4.8, mcy - 6.8), (mcx - 5.4, mcy - 2.2), (mcx + 4.4, mcy - 6.5)]:
            for da in (0.0, 0.78, 1.57, 2.35):
                mb_decor.add_foliage_card(
                    (cx_l + rng_mp.uniform(-0.18, 0.18), cy_l + rng_mp.uniform(-0.18, 0.18), 0.0),
                    1.35, 1.45, mats["leaf_canna"], rot_z=da + rng_mp.uniform(-0.2, 0.2), rot_x=rng_mp.uniform(-0.12, 0.12), bend=0.18, anchor_bottom=True,
                )
        # V3 Phase E1: 3-segment streamlined spindle koi (red-white / gold-orange).
        for (kx, ky, ka, ks) in [
            (mcx - 1.6, mcy - 1.5, 0.4, 1.00),
            (mcx + 0.8, mcy - 3.0, 1.3, 0.88),
            (mcx - 0.6, mcy + 0.4, -0.8, 0.94),
        ]:
            ca_k, sa_k = math.cos(ka), math.sin(ka)
            for seg_i, (dx_s, half_w, seg_mat) in enumerate((
                (-0.15, 0.075, mats["koi_orange"]),
                (0.01, 0.085, mats["int_wall_white"]),
                (0.16, 0.038, mats["koi_orange"]),
            )):
                mb_decor.add_box(
                    (kx + dx_s * ka * 0.0 + dx_s * ca_k, ky + dx_s * sa_k, 0.105),
                    (0.17 * ks, half_w * 2.0 * ks, 0.032),
                    seg_mat, 1.0, rot_z=ka,
                )
        # Natural ochre landscape stone with carved vermilion "沁园" calligraphy.
        qx_q, qy_q = 0.6, 39.2
        mb_decor.add_sculpted_rock(
            (qx_q, qy_q, 0.92), (1.32, 0.92, 1.24), 2, mats["danxia_rock"],
            seed=511, rot_z=0.22, tile_size=2.5, smooth=True,
        )
        qin_am = ArchMesh("DECOR_QINYUAN_SIGN", ())
        _build_3d_vertical_sign(
            qin_am, "沁园", "-Y", qx_q, qy_q - 0.86, 1.66, 0.50, 0.58, mats, col,
            face_mat=mats["qinyuan_red"], side_mat=mats["qinyuan_red"],
        )
        qin_mesh = qin_am.finish(tri_limit=3600)
        qin_mesh.name = "DECOR_QINYUAN_SIGN"
        col.objects.link(bpy.data.objects.new("DECOR_QINYUAN_SIGN", qin_mesh))
        # Lush framing shrubs overhanging Danxia rocks (instanced Poly Haven CC0 shrub masters)
        _place_shrub_bed(asset_lib, col, mcx - 4.2, mcy - 7.5, 4.0, rng_mp, mats, mb_fallback=mb_decor)
        _place_shrub_bed(asset_lib, col, mcx + 3.2, mcy + 7.2, 4.2, rng_mp, mats, mb_fallback=mb_decor)

    # 2d. East-South REAL Garden: Refined 3D Sculpted "鹿苑花园" (supp_01.webp, supp_03.gif!)
    dg = layout["landmarks"].get("deerGarden")
    if dg:
        dcx, dcy = dg["center"]
        rng_dg = random.Random(707)
        ensure_module4_materials(mats)
        pr_kit = PavilionRostrumKit(mats)
        # Gentle 3D rolling grassy berms / terrain mounds flanking borders (lowered & clear of curved walkway!)
        for (bx_m, by_m, rx_m, ry_m, rz_m) in [
            (dcx - 5.2, dcy + 4.8, 4.2, 3.2, 0.34),
            (dcx + 6.2, dcy + 3.2, 4.4, 4.2, 0.68),
            (dcx + 5.6, dcy - 7.8, 4.8, 3.2, 0.56),
            (dcx - 1.8, dcy - 9.2, 4.2, 2.4, 0.44),
        ]:
            mb_decor.add_icosphere((bx_m, by_m, -0.10), (rx_m, ry_m, rz_m), 2, mats["lawn"], smooth=True)
        # Embedded moorland boulders nesting on berm slopes (damp dark slate-grey, clear of curved walkway!)
        deer_rock_variants = ("rock02", "rock06", "rock04", "rock01", "rock05", "rock03")
        for idx_g, (rx_b, ry_b, rz_b, s_b, rkey) in enumerate([
            (dcx - 4.4, dcy + 2.2, 0.28, (0.85, 0.68, 0.45), "deer_rock_slate"),
            (dcx - 3.6, dcy + 1.6, 0.20, (0.55, 0.48, 0.32), "deer_rock_slate"),
            (dcx + 4.8, dcy - 0.8, 0.32, (0.95, 0.72, 0.52), "deer_rock_slate"),
            (dcx + 5.6, dcy - 1.4, 0.22, (0.62, 0.52, 0.36), "deer_rock_slate"),
            (dcx - 4.6, dcy - 4.8, 0.28, (0.88, 0.62, 0.46), "deer_rock_slate"),
            (dcx + 2.4, dcy - 6.6, 0.24, (0.72, 0.56, 0.40), "deer_rock_slate"),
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
            if placed is not None:
                # Dedicated damp moorland slate material (moss_grey@rockXX is used ONLY by Deer Garden rocks).
                if placed.data is not None:
                    placed.data.materials.clear()
                    placed.data.materials.append(mats["deer_rock_slate"])
            else:
                mb_decor.add_sculpted_rock((rx_b, ry_b, rz_b), s_b, 2, mats[rkey], seed=500 + idx_g * 19, rot_z=rot_g, tile_size=2.0, smooth=True)

        # Module 4 Deer Garden Pavilion, curved walkway, stepping stones, lanterns, sika deer & park bench
        pvx, pvy = dcx + 1.2, dcy + 4.0
        objs.extend(build_deer_garden_pavilion(layout, mats, col, asset_lib, pr_kit))

        # Rich layered loropetalum, emerald/chartreuse bush drifts, pink & gold blossoms (instanced shrubs)
        for (sx_b, sy_b, sl_b) in [
            (dcx - 5.4, dcy + 2.4, 5.4), (dcx - 4.2, dcy + 4.6, 4.4),
            (dcx + 6.0, dcy + 2.6, 5.2), (dcx + 5.8, dcy - 0.6, 4.0),
            (dcx - 4.0, dcy - 7.0, 6.2), (dcx + 4.8, dcy - 6.8, 5.6),
            (dcx - 0.8, dcy - 8.2, 4.0),
        ]:
            _place_shrub_bed(asset_lib, col, sx_b, sy_b, sl_b, rng_dg, mats, mb_fallback=mb_decor, rich=True)

        # Japanese red maples (红枫) pulled clear of pavilion roof eaves (preserves rng_dg consumption!)
        for (mx_r, my_r, sc_m) in [(96.0, -28.2, 1.08), (86.5, -29.6, 0.96), (pvx + 5.4, pvy + 2.8, 0.85)]:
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

    objs.append(mb_water.build())

    # 3. Single-story open ground-level red-brick pergola walkways (V2 Stage 2 Module 3)
    objs.extend(build_east_spine(layout, mats, col, asset_lib, bc_kit))

    # 4. Gate, Fence, White Guard Booth (supp_15.png), Garbage Station (NO shed between B5 & B6! supp_12.png!)
    mb_gate = MeshBuilder("COLLIDE_GATE_AND_FENCE", col, mat_list)

    # Top-left Garbage Station House seated flush on raised +0.90m west sports terrace (aerial_real_oblique.jpg + supp_09.png)
    gs_cfg = layout["landmarks"].get("garbageStation")
    terrace_z = float(layout["sports"]["trackOval"].get("terraceHeight", 0.90))
    if gs_cfg:
        gbx, gby = gs_cfg["center"]
        gbw, gbd, gbh = gs_cfg["size"]
        mb_gate.add_box((gbx, gby, terrace_z + gbh * 0.5), (gbw, gbd, gbh), mats["brick_warm"], 2.2)
        mb_gate.add_box((gbx, gby, terrace_z + gbh + 0.20), (gbw + 0.85, gbd + 0.85, 0.40), mats["roof_dark"], 3.5)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 1.6, terrace_z + 0.03), (gbw + 1.4, 3.2, 0.06), mats["concrete_dark"], 3.0)
        for dx_s in (-2.0, 2.0):
            mb_decor.add_textured_panel_y(gbx + dx_s - 1.25, gbx + dx_s + 1.25, gby - gbd * 0.5 - 0.05, terrace_z + 0.06, terrace_z + 2.52, mats["shutter_door"], facing="-Y")
        for k, bmat in enumerate((mats["bin_blue"], mats["bin_green"], mats["concrete_dark"], mats["bin_green"])):
            mb_decor.add_box((gbx - 3.6 + k * 0.72, gby - gbd * 0.5 - 0.9, terrace_z + 0.50), (0.56, 0.56, 0.98), bmat, 1.0)
        mb_decor.add_box((gbx, gby - gbd * 0.5 - 0.04, terrace_z + 2.98), (6.4, 0.06, 0.36), mats["metal_dark"], 1.5)

    # Iconic South Main Gate, Guard Booth, Turnstiles, X-Lattice Gate & Bollards
    # (V2 Stage 2 Module 2 — gate_pond_modules.py; 100% beveled/swept, zero raw add_box stacking).
    mg = layout["landmarks"]["mainGate"]
    gx0, gx1 = mg["openingXRange"]
    fy = float(mg["fenceY"])
    objs.extend(build_gate_module(layout, mats, col, gp_kit, asset_lib=asset_lib))

    # V3 Phase E1: the opaque black steel fence panels are gone.  Every perimeter run is
    # now a 0.84 m red-brick dwarf wall with a pale stone coping strip, topped by an
    # open 45-degree iron grille (south/west deep charcoal, north/east light silver).
    mb_fence_proxy = MeshBuilder("COLLIDE_PROXY_FENCE_UPPER", col, mat_list)

    # Round 2 W1-B Stage 0: the 45-degree slanted grille bay is a shared GPU-instanced master
    # (6.0 m standard bay, scaled along its local X to the actual span) instead of ~120 baked
    # 13-box copies inside DECOR_CAMPUS_PROPS (~1.25 MiB uncompressed mesh buffer recovery).
    fence_dark_insts: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    fence_dark_scales: list[tuple[float, float, float]] = []
    fence_light_insts: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    fence_light_scales: list[tuple[float, float, float]] = []

    def add_fence_run(x_a: float, y_a: float, x_b: float, y_b: float, light: bool = False) -> None:
        dist = math.hypot(x_b - x_a, y_b - y_a)
        steps = max(1, int(round(dist / 6.0)))
        dx, dy = (x_b - x_a) / steps, (y_b - y_a) / steps
        ang = math.atan2(dy, dx)
        seg = dist / steps
        grille_scale = ((seg - 0.60) / 5.40, 1.0, 1.0)
        for i in range(steps):
            mx = x_a + (i + 0.5) * dx
            my = y_a + (i + 0.5) * dy
            # Brick dwarf wall + pale stone coping strip.
            mb_gate.add_box((mx, my, 0.42), (seg, 0.34, 0.84), mats["brick_warm"], 2.2, rot_z=ang)
            mb_gate.add_box((mx, my, 0.88), (seg + 0.06, 0.42, 0.06), mats["stone_light"], 3.0, rot_z=ang)
            # Shared instanced 45-degree grille bay (Z = 0.90 .. 2.12) clipped in the clear bay.
            if light:
                fence_light_insts.append(((mx, my, 0.0), (0.0, 0.0, ang)))
                fence_light_scales.append(grille_scale)
            else:
                fence_dark_insts.append(((mx, my, 0.0), (0.0, 0.0, ang)))
                fence_dark_scales.append(grille_scale)
            # Hidden collision shell so nobody walks through the open grille.
            mb_fence_proxy.add_box(
                (mx, my, 1.51), (seg - 0.30, 0.12, 1.30), mats["concrete_dark"], 1.0, rot_z=ang
            )
            # Brick pier with a chamfered pale stone cap.
            px = x_a + i * dx
            py = y_a + i * dy
            mb_gate.add_box((px, py, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.2)
            mb_gate.add_box((px, py, 2.43), (0.58, 0.58, 0.06), mats["stone_light"], 2.0)
        mb_gate.add_box((x_b, y_b, 1.2), (0.48, 0.48, 2.4), mats["brick_warm"], 2.2)
        mb_gate.add_box((x_b, y_b, 2.43), (0.58, 0.58, 0.06), mats["stone_light"], 2.0)

    fx0, fx1, fy0, fy1 = fence["minX"], fence["maxX"], fence["minY"], fence["maxY"]
    add_fence_run(fx0, fy0, gx0 - 7.8, fy0)  # South-West (deep charcoal ironwork)
    add_fence_run(36.25, fy0, fx1, fy0)  # South-East (clears tilted Fin 4 at x = 35.95)
    # North perimeter fence split around the Back Gate (后门) centered between 体育馆·食堂(-18) & 寝室楼(+24)!
    bg = layout["landmarks"].get("backGate")
    if bg:
        by_f = float(bg["fenceY"])
        # Clean cut around open-sky back gate & east-side guard booth (x = -3.78 .. 14.35)
        add_fence_run(fx0, by_f, BGATE_WEST_PIER_X, by_f, light=True)
        add_fence_run(BGATE_BOOTH_X1, by_f, fx1, by_f, light=True)
        objs.extend(build_back_gate(layout, mats, col, asset_lib, bc_kit))
    else:
        add_fence_run(fx0, fy1, fx1, fy1, light=True)  # North
    add_fence_run(fx0, fy0, fx0, fy1)  # West (deep charcoal ironwork)
    add_fence_run(fx1, fy0, fx1, fy1, light=True)  # East road (light silver-white grille, supp_01.webp!)

    if fence_dark_insts:
        dark_grille_mesh = bc_kit.master("FENCE_GRILLE_DARK", lambda m: _make_fence_grille_mesh(m, False))
        bc_kit.place_grouped(
            "INST_ARCH_FENCE_GRILLE_DARK", dark_grille_mesh, col, fence_dark_insts, scales=fence_dark_scales
        )
    if fence_light_insts:
        light_grille_mesh = bc_kit.master("FENCE_GRILLE_LIGHT", lambda m: _make_fence_grille_mesh(m, True))
        bc_kit.place_grouped(
            "INST_ARCH_FENCE_GRILLE_LIGHT", light_grille_mesh, col, fence_light_insts, scales=fence_light_scales
        )

    objs.append(mb_gate.build())
    objs.append(mb_fence_proxy.build())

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

    # 5c. Outdoor Art Exhibition Easels & E_HALL West Layered Edge (V2 Stage 2 Module 3)
    objs.extend(build_exhibition(layout, mats, col, asset_lib, bc_kit))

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
            # V3 Phase E1: low flat chamfered pale-granite pit edging (50 mm proud) filled
            # with dark gravel / bark mulch instead of a raised bright-green turf block.
            for (ox_p, oy_p, sx_p, sy_p) in (
                (0.0, 0.79, 1.72, 0.14), (0.0, -0.79, 1.72, 0.14),
                (0.79, 0.0, 0.14, 1.72), (-0.79, 0.0, 0.14, 1.72),
            ):
                mb_trees.add_box(
                    (tx + ox_p * scale, ty + oy_p * scale, tz_g + 0.025),
                    (sx_p * scale, sy_p * scale, 0.05), mats["stone_light"], 2.0,
                )
            mb_trees.add_box((tx, ty, tz_g + 0.02), (1.44 * scale, 1.44 * scale, 0.04), mats["gravel_dark"], 2.0)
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
            sc_cand = rng.uniform(0.9, 1.22)
            if not _in_round2_clear(tx_cand, ty_cand):
                tree_coords.append((tx_cand, ty_cand, sc_cand))
        if rng.random() > 0.45:
            tx2 = rng.uniform(7.6, 10.2)
            ty2 = ty + rng.uniform(2.0, 5.0)
            if not (0.5 <= ty2 <= 15.0):
                sc2 = rng.uniform(0.72, 0.96)
                if not _in_round2_clear(tx2, ty2):
                    tree_coords.append((tx2, ty2, sc2))
    # Lush grove framing Morning Pond (晨池) at far north of basketball courts (kept clear of boulevard!)
    for (tx, ty, sc) in [(-1.5, 38.0, 1.02), (-1.2, 52.0, 1.12), (9.8, 37.5, 0.88), (10.2, 54.0, 0.98)]:
        if not _in_round2_clear(tx, ty):
            tree_coords.append((tx, ty, sc))
    # Courtyard garden trees between teaching wings B1..B6 (keep B1 lobby & honor wall clear!)
    for cy_g in (-45.5, -18.5, 6.5, 31.5, 57.5):
        for tx_g in (35.0, 44.5, 53.0, 61.0):
            if cy_g == 57.5 and 48.0 <= tx_g <= 64.0:
                continue  # Keep B1 dorm front lobby entrance canopy & steps completely clear!
            if cy_g == -45.5 and 49.0 <= tx_g <= 64.0:
                continue  # Keep "做豪迈的中国人" gantry & honor board wide open!
            tx_tree = tx_g + rng.uniform(-1.2, 1.2)
            ty_tree = cy_g + rng.choice([-3.6, 3.6])
            sc_tree = rng.uniform(0.72, 0.98)
            if not _in_round2_clear(tx_tree, ty_tree):
                tree_coords.append((tx_tree, ty_tree, sc_tree))
    # Framing trees around Deer Garden (鹿苑花园) & South facade (keep B6 glass cube & pool edge clear!)
    for (tx, ty, sc) in [
        (83.0, -19.0, 1.05), (100.0, -21.0, 1.15), (101.5, -43.0, 1.05), (83.5, -45.0, 0.95),
        (11.6, -52.5, 0.92), (38.5, -75.8, 0.98), (52.0, -76.5, 1.05), (66.0, -76.0, 1.0), (82.0, -76.5, 1.12),
        (-95.0, -78.0, 1.1), (-86.0, -84.0, 0.95), (-65.0, -85.0, 1.05), (-44.0, -85.0, 1.0),
    ]:
        if not _in_round2_clear(tx, ty):
            tree_coords.append((tx, ty, sc))
    # Perimeter street trees (kept cleanly clear of the east & north internal service road + back gate!)
    for ty in range(-78, 82, 14):
        sc_e = rng.uniform(0.95, 1.22)
        if not _in_round2_clear(113.8, ty):
            tree_coords.append((113.8, ty, sc_e))
        if not (46 <= ty <= 62):
            wx = -107.0 + rng.uniform(-1.5, 1.5)
            wsc = rng.uniform(0.95, 1.2)
            if not _in_round2_clear(wx, ty):
                tree_coords.append((wx, ty, wsc))
    for tx in range(-100, 110, 18):
        if not (-22 <= tx <= 68):
            sc_s = rng.uniform(0.9, 1.15)
            if not _in_round2_clear(tx, -93.0):
                tree_coords.append((tx, -93.0, sc_s))
        if not (-10 <= tx <= 114):
            sc_n = rng.uniform(0.95, 1.2)
            if not _in_round2_clear(tx, 89.2):
                tree_coords.append((tx, 89.2, sc_n))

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
                asset, variant, s_mul = "tree_small_02", "camphor_hero", 0.96
            elif r < 0.86:
                asset, variant, s_mul = "jacaranda_tree", "camphor_boulevard", 0.94
            else:
                asset, variant, s_mul = "island_tree_01", "camphor_light", 1.15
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
        if _in_round2_clear(tx, ty):
            continue
        place_tree(
            tx,
            ty,
            sc,
            with_pit=(-2.5 <= tx <= 14.0 and -80.0 <= ty <= -50.0),
            with_stakes=(2.5 <= tx <= 11.0 and -46.0 <= ty <= 34.0),
            idx=idx_t,
        )

    # Phase 3 landmark hero camphors: sightline-verified mature umbrella camphors
    # framing reflecting pool west bank, main plaza tree pits & central boulevard!
    # (P0-2 fix: removed B6 lobby-conflicting trees at x=21.6, moved west plaza trees
    # away from lamps/benches/pond rim, tucked boulevard trees inside X=2.5..11.8 lawn,
    # and added proper stone tree pits for the two east walkway trees.)
    hero_camphor_specs = [
        # (asset_id, variant, x, y, scale, with_pit)
        # 1) Reflecting pool west lawn colonnade (3) — casts emerald canopy reflection in pond
        ("tree_small_02", "camphor_hero", -7.2, -71.0, 1.06, False),
        ("jacaranda_tree", "camphor_boulevard", -7.2, -62.0, 1.12, False),
        ("tree_small_02", "camphor_hero", -7.2, -53.2, 1.04, False),
        # 2) Main plaza west-edge tree pits (2, >=3.7m clear of lamps & benches) + B6 SE lawn accent (1)
        ("tree_small_02", "camphor_hero", 8.8, -74.6, 1.04, True),
        ("jacaranda_tree", "camphor_boulevard", 8.8, -63.2, 1.06, True),
        ("tree_small_02", "camphor_hero", 33.5, -75.8, 1.05, False),
        # 3) Central boulevard west lawn edge (7 @ X=9.6, well inside curb X=11.8!)
        #    Leaves Y in [-38.5,-30.5] & [-2,15.5] wide open!
        ("tree_small_02", "camphor_hero", 9.6, -45.5, 1.10, False),
        ("jacaranda_tree", "camphor_boulevard", 9.6, -27.0, 1.14, False),
        ("tree_small_02", "camphor_hero", 9.6, -18.0, 1.08, False),
        ("jacaranda_tree", "camphor_boulevard", 9.6, -8.5, 1.12, False),
        ("tree_small_02", "camphor_hero", 9.6, 17.5, 1.10, False),
        ("jacaranda_tree", "camphor_boulevard", 9.6, 27.5, 1.15, False),
        ("tree_small_02", "camphor_hero", 9.6, 37.5, 1.08, False),
        # 4) East granite walkway tree pits (2, proper stone planter curbs!)
        ("tree_small_02", "camphor_hero", 22.6, -23.0, 1.02, True),
        ("jacaranda_tree", "camphor_boulevard", 22.6, 2.0, 1.04, True),
    ]
    for hi, (h_aid, h_var, h_x, h_y, h_sc, h_pit) in enumerate(hero_camphor_specs):
        if _in_round2_clear(h_x, h_y):
            continue
        tz_h = ground_z_at(h_x, h_y)
        h_yaw = (hi * 2.399963) % (math.pi * 2.0)
        placed_h = asset_lib.place_cc0(
            h_aid, (h_x, h_y, tz_h - 0.10), col, variant=h_var, yaw=h_yaw, scale=h_sc, tag="INST"
        )
        if placed_h is not None and h_pit:
            mb_trees.add_box((h_x, h_y, tz_h + 0.08), (1.65, 1.65, 0.16), mats["stone_light"], 2.0)
            mb_trees.add_box((h_x, h_y, tz_h + 0.14), (1.32, 1.32, 0.08), mats["lawn"], 2.0)

    # Organic layered shrub beds across courtyards (instanced shared-mesh CC0 shrub masters)
    for (hx, hy, sx) in [
        (40.0, -49.5, 5.2), (55.0, -49.5, 4.8), (42.0, -22.5, 4.5), (56.0, -14.5, 4.5),
        (42.0, 10.5, 4.6), (56.0, 27.5, 4.6), (4.8, -34.0, 3.8), (4.8, -6.0, 3.8), (4.8, 22.0, 4.0),
    ]:
        if _in_round2_clear(hx, hy):
            continue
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

    # Extra outer urban forest ring grounded on flat perimeter greenbelt R = 122..142 m
    # (strictly clear of outer asphalt roads & well inside Ring 1 hillside at r_in=204 m!)
    outer_belt_specs = [
        (-136, -116, 1.48), (-96, -116, 1.42), (-52, -116, 1.54), (-16, -116, 1.40),
        (54, -116, 1.46), (96, -116, 1.52), (138, -116, 1.44),
        (-138, 118, 1.56), (-86, 118, 1.60), (-30, 118, 1.52), (18, 118, 1.58), (68, 118, 1.50), (118, 118, 1.48),
        (-138, -58, 1.50), (-139, -4, 1.56), (-138, 46, 1.48), (140, -34, 1.52), (140, 62, 1.54),
    ]
    for obi, (obx, oby, obsc) in enumerate(outer_belt_specs):
        ob_aid, ob_var = ("fir_tree_01", "cedar") if obi % 4 == 0 else ("jacaranda_tree", "camphor_green")
        asset_lib.place_cc0(
            ob_aid, (obx, oby, -0.10), col, variant=ob_var, yaw=(obi * 1.91) % (math.pi * 2.0), scale=obsc, tag="INST"
        )

    objs.append(mb_trees.build())

    # Modern dark-charcoal street lamps & bollards (beveled procedural masters; photo-grounded)
    pathway_lamp_coords = {(1.0, -36.0), (1.0, -10.0), (1.0, 18.0)}
    for (lx, ly) in [
        (12.2, -48.0), (12.2, -26.0), (12.2, -4.0), (12.2, 18.0), (12.2, 40.0),
        (9.2, -70.0), (9.2, -55.0), (1.0, -36.0), (1.0, -10.0), (1.0, 18.0),
        (78.6, -36.0), (78.6, -6.0), (77.7, 29.0), (78.6, 52.0),
        # Internal East & North service road lighting hugging curbs (zero road obstruction!)
        (104.2, -62.0), (104.2, -32.0), (104.2, -2.0), (104.2, 28.0), (104.2, 58.0),
        (18.0, 81.2), (46.0, 81.2), (74.0, 81.2), (98.0, 81.2),
    ]:
        if _in_round2_clear(lx, ly):
            continue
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
        if _in_round2_clear(blx, bly):
            continue
        placed = asset_lib.place_prop("street_lamp_bollard", (blx, bly, ground_z_at(blx, bly)), col, yaw=0.0, tag="INST")
        if placed is not None:
            continue
        mb_decor.add_cylinder((blx, bly, 0.38), 0.075, 0.075, 0.76, 6, mats["metal_dark"])
        mb_decor.add_cylinder((blx, bly, 0.68), 0.082, 0.082, 0.14, 6, mats["lamp_glow"])

    # Campus Notice Boards (校园宣传栏 — facing South plaza & East wide boulevard, clear of trees & lamps!)
    # V3 Phase E1: the old half-cropped board that blocked the very first frame in front of
    # the 麓山楼 south entrance is moved clear to the plaza's south-east green edge.
    for (nbx, nby, nrot) in [(26.2, -74.2, 0.0), (11.4, -15.5, math.pi * 0.5)]:
        if _in_round2_clear(nbx, nby):
            continue
        mb_decor.add_box((nbx, nby, 1.25), (3.4, 0.26, 1.9), mats["metal_dark"], 2.0, rot_z=nrot)
        mb_decor.add_box((nbx, nby, 2.28), (3.7, 0.55, 0.16), mats["brick_warm"], 2.2, rot_z=nrot)
        if nrot == 0.0:
            mb_decor.add_textured_panel_y(nbx - 1.55, nbx + 1.55, nby - 0.15, 0.42, 2.05, mats["notice_board"], facing="-Y")
        else:
            mb_decor.add_textured_panel_x(nbx + 0.15, nby - 1.55, nby + 1.55, 0.42, 2.05, mats["notice_board"], facing="+X")

    # V3 Phase E1: 4-unit boulevard board row east of the central axis (v2_P018498) —
    # deep marine-blue posts, sloped blue canopy, warm orange-red inner frame.
    for nby_b in (-42.0, -32.0, -22.0, -12.0):
        bx_b = 10.6
        for py_p in (nby_b - 1.35, nby_b + 1.35):
            mb_decor.add_box((bx_b - 0.14, py_p, 1.22), (0.22, 0.22, 1.86), mats["banner_blue"], 1.5)
        mb_decor.add_box((bx_b - 0.02, nby_b, 1.22), (0.10, 3.10, 1.62), mats["banner_red"], 1.5)
        mb_decor.add_textured_panel_x(bx_b + 0.035, nby_b - 1.48, nby_b + 1.48, 0.46, 1.98, mats["notice_board"], facing="+X")
        mb_decor.add_box((bx_b + 0.08, nby_b, 2.38), (0.78, 3.36, 0.10), mats["banner_blue"], 1.5, rot_y=-0.18)
        mb_decor.add_box((bx_b - 0.08, nby_b, 0.10), (0.46, 3.20, 0.20), mats["stone_light"], 1.5)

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
        (71.4, -41.5, math.pi * 0.5), (71.4, -14.8, math.pi * 0.5), (77.7, 3.0, math.pi * 0.5), (77.7, 35.0, math.pi * 0.5),
    ]:
        if _in_round2_clear(bx, by):
            continue
        bench = asset_lib.place_cc0(
            "modular_street_seating", (bx, by, ground_z_at(bx, by)), col,
            variant="charcoal_teak", yaw=rot + math.pi, scale=1.0, tag="INST",
        )
        if bench is None:
            mb_decor.add_box((bx, by, 0.46), (1.8, 0.55, 0.10), mats["wood_trim"], 1.5, rot_z=rot)
            mb_decor.add_box((bx, by - (0.24 if rot == 0.0 else 0.0), 0.80), (1.8, 0.08, 0.45), mats["wood_trim"], 1.5, rot_z=rot)
            mb_decor.add_box((bx, by, 0.22), (1.5, 0.46, 0.44), mats["metal_dark"], 1.5, rot_z=rot)
        if bx < 70.0:
            # Tangential offset so longitudinal benches (rot=pi/2) get their recycling bin neatly beside their end.
            off_x, off_y = (1.68, 0.0) if abs(math.sin(rot)) < 0.5 else (0.0, 1.58)
            bx_bin, by_bin = bx + off_x, by + off_y
            bin_placed = asset_lib.place_prop(
                "recycling_bin_pair", (bx_bin, by_bin, ground_z_at(bx_bin, by_bin)), col, yaw=rot, tag="INST"
            )
            if bin_placed is None:
                for dbx, bmat in ((-0.24, mats["bin_blue"]), (0.24, mats["bin_green"])):
                    mb_decor.add_box((bx_bin + dbx, by_bin, 0.04), (0.42, 0.42, 0.08), mats["concrete_dark"], 1.0)
                    mb_decor.add_box((bx_bin + dbx, by_bin, 0.47), (0.36, 0.36, 0.78), bmat, 1.0)
                    mb_decor.add_box((bx_bin + dbx, by_bin, 0.89), (0.39, 0.39, 0.08), mats["bin_frame"], 1.0)
                    mb_decor.add_box((bx_bin + dbx, by_bin - 0.16, 0.74), (0.24, 0.06, 0.12), mats["couplet_black"], 1.0)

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
        # Corridor gallery small pots along East pergola (B2–B5 spine, clear of benches, pillars & walkways)
        ("potted_plant_02", None, 71.85, -50.0, 0.05, 0.3, 1.0),
        ("potted_plant_04", None, 71.85, -39.6, 0.05, 1.1, 1.0),
        ("potted_plant_02", None, 71.85, -30.0, 0.05, 2.0, 1.0),
        ("potted_plant_04", None, 71.85, -22.2, 0.05, 0.7, 1.0),
        ("potted_plant_02", None, 71.85, 3.0, 0.05, 1.5, 1.0),
        ("potted_plant_04", None, 71.85, 16.0, 0.05, 2.6, 1.0),
        ("potted_plant_02", None, 71.85, 32.0, 0.05, 0.2, 1.0),
        ("potted_plant_04", None, 71.85, 53.5, 0.05, 1.8, 1.0),
    ]
    # Flagpole podium corner pedestals (4 pots synced exactly to FLAG_BOLLARD_COORDS, Z = 2.07 m)
    fp_cfg = layout.get("sports", {}).get("flagpoles")
    if fp_cfg:
        ffh = float(fp_cfg["platformSize"][2])
        for (bx_f, by_f) in FLAG_BOLLARD_COORDS:
            potted_planter_specs.append(("potted_plant_01", "terracotta", bx_f, by_f, terrace_z + ffh + 0.72, 0.0, 0.95))
    for (aid_p, var_p, px_p, py_p, pz_p, yaw_p, sc_p) in potted_planter_specs:
        if _in_round2_clear(px_p, py_p):
            continue
        asset_lib.place_cc0(aid_p, (px_p, py_p, pz_p), col, variant=var_p, yaw=yaw_p, scale=sc_p, tag="INST")
    # Extra exterior aircon units (B6 south facade x2, B1 north wall x1, E_HALL west wall x1)
    for (ax_p, ay_p, az_p, ayaw_p) in [
        (40.0, -70.22, 4.30, 0.0),
        (80.0, -70.22, 4.30, 0.0),
        (36.0, 79.72, 4.60, math.pi),
        (79.78, 30.0, 3.40, -math.pi * 0.5),
    ]:
        asset_lib.place_cc0("exterior_aircon_unit", (ax_p, ay_p, az_p), col, variant="clean_grey", yaw=ayaw_p, tag="DECOR")
    # East pergola CCTV camera mounted firmly on S3 NE pillar north face (X=76.55, Y=11.85)
    mb_decor.add_box((76.55, 11.96, 3.60), (0.06, 0.32, 0.06), mats["metal_dark"], 1.0)
    asset_lib.place_cc0("security_camera_01", (76.55, 12.10, 3.60), col, variant="clean_white", yaw=math.pi, tag="DECOR")
    # Municipal crimson fire hydrants along service roads
    for (hx_p, hy_p) in [(104.3, -48.0), (104.3, 35.0), (28.0, 81.4)]:
        asset_lib.place_cc0("fire_hydrant", (hx_p, hy_p, ground_z_at(hx_p, hy_p)), col, variant="municipal_red", yaw=0.0, tag="INST")

    # Route A Phase 4 Stage 2: 5 curated pure CC0 groundcover & modern campus props
    # 1) 22 fern_02 shade clumps (dual-sided MASK, zero collision, >=0.35m inside soil/lawn)
    # Optional 4th tuple element specifies explicit Z (for perched Danxia rock crevices above 0.12m water).
    fern_specs: list[tuple[float, ...]] = [
        # Morning Pond Danxia rock crevices (2 perched on south rock ledges above water + 2 on dry east/west shores + 4 south shore)
        (4.65, 49.15, 1.18, 0.26), (8.65, 48.95, 1.14, 0.24),
        (1.35, 49.45, 1.12, 0.04), (9.85, 48.55, 1.12, 0.04),
        (0.6, 40.4, 0.98), (2.0, 38.8, 1.12), (7.4, 38.6, 0.94), (9.6, 42.2, 1.04),
        # Deer Garden boulders & pavilion steps (8)
        (85.1, -30.5, 1.05), (85.8, -28.9, 0.92), (94.4, -32.1, 1.08), (96.0, -34.0, 0.96),
        (84.9, -36.1, 1.02), (93.1, -38.1, 0.98), (88.8, -29.6, 0.90), (93.6, -29.6, 0.94),
        # Courtyard hero camphor shade beds (6)
        (33.9, -75.0, 1.02), (41.2, -49.2, 0.96), (43.2, -22.2, 1.04),
        (55.2, -14.8, 0.98), (43.0, 10.2, 1.00), (55.4, 27.2, 1.06),
    ]
    for fi, fspec in enumerate(fern_specs):
        fx_f, fy_f, fsc = fspec[0], fspec[1], fspec[2]
        if _in_round2_clear(fx_f, fy_f):
            continue
        fz_f = fspec[3] if len(fspec) > 3 else ground_z_at(fx_f, fy_f) - 0.02
        asset_lib.place_cc0(
            "fern_02", (fx_f, fy_f, fz_f), col,
            yaw=(fi * 1.73) % (math.pi * 2.0), scale=fsc, tag="INST",
        )

    # 2) 18 calathea_orbifolia_01 broad-leaf groundcovers (dual-sided MASK, zero collision)
    calathea_specs = [
        # Main gate sign wall planter front edge (4)
        (11.2, -86.8, 0.05, 1.04), (16.8, -86.8, 0.05, 0.96), (24.2, -86.8, 0.05, 1.02), (29.8, -86.8, 0.05, 0.98),
        # Confucius plaza rear bed flanking pedestal north & south edges (4)
        (8.6, 3.3, 0.02, 1.24), (9.4, 4.5, 0.02, 1.18), (9.4, 8.6, 0.02, 1.22), (8.5, 9.7, 0.02, 1.20),
        # West plaza tree pit soil corners (2) + B6 south lawn (4) + courtyard corners (4)
        (8.4, -63.6, 0.14, 0.92), (9.2, -62.8, 0.14, 0.90),
        (35.6, -75.4, 0.0, 1.08), (40.8, -75.2, 0.0, 0.98), (53.2, -76.0, 0.0, 1.04), (67.4, -75.8, 0.0, 1.00),
        (39.2, -49.5, 0.0, 1.02), (56.6, -49.5, 0.0, 0.96), (41.2, -22.5, 0.0, 1.05), (41.2, 10.5, 0.0, 0.98),
    ]
    for ci, (cx_c, cy_c, cz_c, csc) in enumerate(calathea_specs):
        if _in_round2_clear(cx_c, cy_c):
            continue
        asset_lib.place_cc0(
            "calathea_orbifolia_01", (cx_c, cy_c, cz_c - 0.02), col,
            yaw=(ci * 2.17) % (math.pi * 2.0), scale=csc, tag="INST",
        )

    # 3) 14 korean_fire_extinguisher_01 (flush <=0.18m to walls, >1.1m clear of walk axis)
    ext_specs = [
        # B2-B5 1F open corridors paired compactly (0.32m spacing) at X=28.60/28.92, v=3.92, Z=0.420 (8)
        (28.60, -33.83, 0.42, 0.0), (28.92, -33.83, 0.42, 0.0),   # B5 (S=-37.75, v=3.92)
        (28.60, -8.83, 0.42, 0.0),  (28.92, -8.83, 0.42, 0.0),    # B4 R2 (v=3.92, Z=0.420)
        (28.60, 16.17, 0.42, 0.0),  (28.92, 16.17, 0.42, 0.0),    # B3 (S=12.25, v=3.92)
        (28.60, 41.17, 0.42, 0.0),  (28.92, 41.17, 0.42, 0.0),    # B2 (S=37.25, v=3.92)
        # B6 south wall flanking x=70.0 main doorway (2)
        (67.60, -70.18, 0.02, 0.0), (72.40, -70.18, 0.02, 0.0),
        # Main & back guard booths inside doorway corners (2)
        (-15.14, -84.54, 0.105, math.pi),
        (13.94, 91.68, 0.18, math.pi),
        # Inner bike shed & garbage station (2)
        (40.10, -83.40, 0.0, 0.0),
        (-96.95, 50.20, terrace_z, 0.0),
    ]
    for ex_p, ey_p, ez_p, eyaw in ext_specs:
        asset_lib.place_cc0(
            "korean_fire_extinguisher_01", (ex_p, ey_p, ez_p), col, yaw=eyaw, scale=1.0, tag="INST",
        )

    # 4) 5 outdoor_table_chair_set_01 + individual tight hidden COLLIDE_PROXY_* boxes
    table_specs = [
        (83.2, -33.4, -0.55),  # Deer Garden NW level open lawn (>=2.7m clear of curved path, berms, shrubs, lamp, rocks & deer)
        (94.6, -23.8, -0.35),  # Deer Garden NE flat lawn (clear of NE berm toe)
        (64.5, -22.5, 0.0),
        (64.5, 2.5, math.pi * 0.5),
        (71.8, 22.2, 0.0),
    ]
    for ti, (tx_t, ty_t, tyaw) in enumerate(table_specs):
        if _in_round2_clear(tx_t, ty_t):
            continue
        tz_t = ground_z_at(tx_t, ty_t)
        placed_t = asset_lib.place_cc0(
            "outdoor_table_chair_set_01", (tx_t, ty_t, tz_t), col,
            variant="campus_teak_charcoal", yaw=tyaw, scale=1.0, tag="INST",
        )
        if placed_t is not None:
            mb_tp = MeshBuilder(f"COLLIDE_PROXY_TABLE_SET_{ti}", col, mat_list)
            mb_tp.add_box((tx_t, ty_t, tz_t + 0.38), (1.42, 0.88, 0.76), mats["concrete_dark"], rot_z=tyaw)
            objs.append(mb_tp.build())

    # 5) 3 standing_chalkboard_01 + individual tight hidden COLLIDE_PROXY_* boxes
    board_specs = [
        (77.38, 12.65, math.radians(-58.0)), # Outdoor art gallery guide (clear of S3 pillar x=76.55 & easels x=77.82)
        (-15.4, 56.5, math.radians(-30.0)),  # Canteen approach menu board
        (32.0, -73.8, math.radians(20.0)),   # B6 foyer SE promo board
    ]
    for bi, (bx_b, by_b, byaw) in enumerate(board_specs):
        if _in_round2_clear(bx_b, by_b):
            continue
        bz_b = ground_z_at(bx_b, by_b)
        placed_b = asset_lib.place_cc0(
            "standing_chalkboard_01", (bx_b, by_b, bz_b), col,
            variant="campus_walnut_board", yaw=byaw, scale=1.0, tag="INST",
        )
        if placed_b is not None:
            mb_bp = MeshBuilder(f"COLLIDE_PROXY_CHALKBOARD_{bi}", col, mat_list)
            mb_bp.add_box((bx_b, by_b, bz_b + 0.58), (0.62, 0.48, 1.16), mats["concrete_dark"], rot_z=byaw)
            objs.append(mb_bp.build())

    objs.append(mb_decor.build())

    # 7. Meixihu International City skyline (22 rotated varied buildings across 4 archetypes)
    #    + 3 continuous 72-segment sculpted forest hill / Yuelu mountain ridge rings!
    mb_sky = MeshBuilder("DECOR_SKYLINE_TOWERS", col, mat_list)

    def _add_rbox(cx: float, cy: float, lx: float, ly: float, cz: float, sx: float, sy: float, sz: float, rot: float, mat, tile: float = 24.0) -> None:
        ca, sa = math.cos(rot), math.sin(rot)
        mb_sky.add_box((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, cz), (sx, sy, sz), mat, tile_size=tile, rot_z=rot)

    def _add_skyline_archetype_a(cx: float, cy: float, sx: float, sy: float, h: float, rot_deg: float, idx: int) -> None:
        """Type A: Meixihu CBD modern stepped curtain-wall office landmark (96-132m)."""
        rot = math.radians(rot_deg)
        curt = mats["skyline_curtain_blue"] if idx % 2 == 0 else mats["skyline_curtain_champagne"]
        trim = mats["metal_white"]
        # Deep anchored foundation plinth + two-story glazed commercial podium + cantilevered canopy
        pw, pd, ph = sx + 8.5, sy + 7.5, 9.2
        _add_rbox(cx, cy, 0.0, 0.0, -0.15, pw + 0.8, pd + 0.8, 2.7, rot, mats["concrete_dark"], 14.0)
        _add_rbox(cx, cy, 0.0, 0.0, ph * 0.5, pw, pd, ph, rot, curt, 18.0)
        _add_rbox(cx, cy, 0.0, 0.0, ph + 0.35, pw + 1.4, pd + 1.4, 0.7, rot, trim, 16.0)
        # Main lower tower shaft (0 -> 0.68 H)
        h1 = h * 0.68
        _add_rbox(cx, cy, 0.0, 0.0, h1 * 0.5, sx, sy, h1, rot, curt, 26.0)
        # 4 proud vertical silver-white aluminum architectural fins accenting tower corners
        for fx_s in (-0.42, 0.42):
            _add_rbox(cx, cy, fx_s * sx, -sy * 0.51, h1 * 0.52, 0.9, 1.0, h1 * 0.96, rot, trim, 18.0)
            _add_rbox(cx, cy, fx_s * sx, sy * 0.51, h1 * 0.52, 0.9, 1.0, h1 * 0.96, rot, trim, 18.0)
        # Asymmetric setback upper tower (0.68 H -> H)
        h2 = h * 0.32
        sx2, sy2 = sx * 0.74, sy * 0.76
        off_x = sx * 0.11 * (1.0 if idx % 2 == 0 else -1.0)
        _add_rbox(cx, cy, 0.0, 0.0, h1 + 0.4, sx + 0.8, sy + 0.8, 0.8, rot, trim, 18.0)
        _add_rbox(cx, cy, off_x, 0.0, h1 + h2 * 0.5, sx2, sy2, h2, rot, curt, 24.0)
        # Slanted chamfered crown parapet + subtle dusk sky-line glow band
        _add_rbox(cx, cy, off_x, 0.0, h + 1.9, sx2 + 0.5, sy2 + 0.5, 3.8, rot, mats["tower_roof"], 16.0)
        _add_rbox(cx, cy, off_x, -sy2 * 0.51, h + 3.2, sx2 * 0.94, 0.35, 0.48, rot, mats["lamp_glow"], 8.0)
        _add_rbox(cx, cy, off_x, sy2 * 0.51, h + 3.2, sx2 * 0.94, 0.35, 0.48, rot, mats["lamp_glow"], 8.0)

    def _add_skyline_archetype_b(cx: float, cy: float, sx: float, sy: float, h: float, rot_deg: float, idx: int) -> None:
        """Type B: Varied Changsha twin-wing residential high-rise (68-94m, zero electric-blue center slot!)."""
        rot = math.radians(rot_deg)
        fac = mats["tower_facade"] if idx % 2 == 0 else mats["tower_facade_cool"]
        core_mat = mats["tower_facade_cool"] if idx % 2 == 0 else mats["tower_facade"]
        slot_mat = mats["skyline_curtain_blue"] if idx % 3 == 0 else mats["skyline_curtain_champagne"]
        trim = mats["stone_light"]
        # Deep grounded foundation plinth
        _add_rbox(cx, cy, 0.0, 0.0, -0.5, sx + 2.4, sy + 2.8, 2.0, rot, mats["concrete_dark"], 14.0)
        # Narrow recessed central lift core + varied twin-wing height offset (3.0..7.0 m!)
        core_w, core_d = sx * 0.34, sy * 0.62
        wing_w, wing_d = sx * 0.38, sy
        dy_off = sy * 0.14 * (1.0 if idx % 2 == 0 else -1.0)
        dh_wing = 3.2 + (idx % 4) * 1.25
        h_left = h if idx % 2 == 0 else h - dh_wing
        h_right = h - dh_wing if idx % 2 == 0 else h
        _add_rbox(cx, cy, 0.0, 0.0, (min(h_left, h_right) + 2.2) * 0.5, core_w, core_d, min(h_left, h_right) + 2.2, rot, core_mat, 24.0)
        # Subtle narrow recessed window slot (1.4-1.8 m wide, dark curtain — no 5.5 m electric blue bar!)
        slot_w = min(1.8, max(1.4, core_w * 0.155))
        _add_rbox(cx, cy, 0.0, -core_d * 0.51, h * 0.48, slot_w, 0.42, h * 0.90, rot, slot_mat, 16.0)
        _add_rbox(cx, cy, 0.0, core_d * 0.51, h * 0.48, slot_w, 0.42, h * 0.90, rot, slot_mat, 16.0)
        _add_rbox(cx, cy, -sx * 0.33, dy_off, h_left * 0.5, wing_w, wing_d, h_left, rot, fac, 26.0)
        _add_rbox(cx, cy, sx * 0.33, -dy_off, h_right * 0.5, wing_w, wing_d, h_right, rot, fac, 26.0)
        # Projecting pale-stone belt courses every ~6 stories (~18 m)
        z_belt = 18.0
        while z_belt < max(h_left, h_right) - 8.0:
            if z_belt < h_left - 6.0:
                _add_rbox(cx, cy, -sx * 0.33, dy_off, z_belt, wing_w + 0.6, wing_d + 0.6, 0.65, rot, trim, 18.0)
            if z_belt < h_right - 6.0:
                _add_rbox(cx, cy, sx * 0.33, -dy_off, z_belt, wing_w + 0.6, wing_d + 0.6, 0.65, rot, trim, 18.0)
            z_belt += 18.0
        # Varied rooftop parapet crown & stepped penthouse across alternating towers
        if idx % 2 == 0:
            _add_rbox(cx, cy, -sx * 0.33, dy_off, h_left + 1.1, wing_w + 0.5, wing_d + 0.5, 2.2, rot, trim, 16.0)
            _add_rbox(cx, cy, sx * 0.33, -dy_off, h_right + 1.6, wing_w * 0.72, wing_d * 0.74, 3.2, rot, mats["tower_roof"], 14.0)
        else:
            _add_rbox(cx, cy, sx * 0.33, -dy_off, h_right + 1.2, wing_w + 0.5, wing_d + 0.5, 2.4, rot, trim, 16.0)
            _add_rbox(cx, cy, -sx * 0.33, dy_off, h_left + 2.0, wing_w * 0.68, wing_d * 0.68, 4.0, rot, mats["tower_roof"], 14.0)
        _add_rbox(cx, cy, 0.0, 0.0, min(h_left, h_right) + 3.8, core_w * 0.76, core_d * 0.72, 3.4, rot, mats["tower_roof"], 14.0)

    def _add_skyline_archetype_c(cx: float, cy: float, sx: float, sy: float, h: float, rot_deg: float, idx: int) -> None:
        """Type C: Modern cool-slate stepped slab apartment tower (54-82m, muted curtain podium)."""
        rot = math.radians(rot_deg)
        fac = mats["tower_facade_cool"]
        podium_curt = mats["skyline_curtain_champagne"] if idx % 2 == 0 else mats["skyline_curtain_blue"]
        trim = mats["stone_light"]
        h_low = h * 0.76
        # Deep grounded plinth + muted architectural curtain podium with stone pilasters
        _add_rbox(cx, cy, 0.0, 0.0, -0.5, sx + 5.8, sy + 5.0, 2.0, rot, mats["concrete_dark"], 14.0)
        _add_rbox(cx, cy, 0.0, 0.0, 3.2, sx + 5.0, sy + 4.2, 6.4, rot, podium_curt, 16.0)
        _add_rbox(cx, cy, 0.0, 0.0, 6.7, sx + 5.6, sy + 4.8, 0.8, rot, trim, 16.0)
        for p_sx in (-0.48, 0.48):
            for p_sy in (-0.48, 0.48):
                _add_rbox(cx, cy, p_sx * (sx + 5.0), p_sy * (sy + 4.2), 3.3, 1.1, 1.1, 6.6, rot, trim, 12.0)
        # Stepped twin slab volumes
        _add_rbox(cx, cy, -sx * 0.14, 0.0, h * 0.5, sx * 0.72, sy, h, rot, fac, 26.0)
        _add_rbox(cx, cy, sx * 0.28, sy * 0.06, h_low * 0.5, sx * 0.44, sy * 0.86, h_low, rot, mats["tower_facade"], 24.0)
        # Top garden terrace cornice + roof cap
        _add_rbox(cx, cy, sx * 0.28, sy * 0.06, h_low + 0.5, sx * 0.46, sy * 0.90, 1.0, rot, trim, 14.0)
        _add_rbox(cx, cy, -sx * 0.14, 0.0, h + 1.0, sx * 0.76, sy + 0.5, 2.0, rot, mats["tower_roof"], 14.0)

    def _add_skyline_archetype_d(cx: float, cy: float, sx: float, sy: float, h: float, rot_deg: float, idx: int) -> None:
        """Type D: Mid-rise civic / retail podium filler (22-36m, muted curtain base + dark coping)."""
        rot = math.radians(rot_deg)
        fac = mats["skyline_curtain_champagne"] if idx % 2 == 0 else mats["tower_facade"]
        base_curt = mats["skyline_curtain_blue"] if idx % 2 == 0 else mats["skyline_curtain_champagne"]
        _add_rbox(cx, cy, 0.0, 0.0, -0.5, sx + 1.2, sy + 1.2, 2.0, rot, mats["concrete_dark"], 14.0)
        _add_rbox(cx, cy, 0.0, 0.0, h * 0.5, sx, sy, h, rot, fac, 18.0)
        _add_rbox(cx, cy, 0.0, 0.0, h * 0.16, sx + 0.8, sy + 0.8, h * 0.32, rot, base_curt, 14.0)
        _add_rbox(cx, cy, 0.0, 0.0, h + 0.7, sx + 1.0, sy + 1.0, 1.4, rot, mats["metal_dark"], 14.0)

    # V3 Phase E1: all 22 rotated towers are pushed out to R = 195..250 m so they stop
    # crowding the campus edge, the three towers hugging the Deer Garden are pushed past
    # X = 215 m and rebuilt as pale warm-beige residential blocks, and the 128 m
    # skyscrapers are pulled back to a 108 m ceiling.
    skyline_specs = [
        # Type A (3) — Meixihu CBD landmark skyscrapers (deep blue curtain wall)
        ("A", -54, 226, 28, 22, 108, 18),
        ("A", 69, 215, 30, 22, 108, -14),
        ("A", -228, 68, 28, 20, 102, -24),
        # Type B (9) — Changsha twin-wing residential clusters in soft warm limestone
        ("B", 232, 75, 26, 24, 108, 22),
        ("B", -125, 163, 34, 18, 86, 15),
        ("B", -97, 195, 32, 18, 92, 19),
        ("B", -15, 240, 36, 18, 78, -12),
        ("B", 31, 210, 34, 18, 88, -18),
        ("B", 130, 210, 34, 18, 82, 24),
        ("B", 135, 145, 30, 18, 74, 28),
        ("B", 198, 128, 32, 18, 84, 16),
        ("B", 250, -12, 32, 18, 72, -16),
        # Type C (5) — West / SW / SE stepped slate apartment towers
        ("C", -195, 16, 28, 20, 76, 12),
        ("C", -217, -56, 26, 20, 68, -20),
        ("C", -209, -123, 26, 18, 60, 26),
        ("C", -108, -175, 28, 20, 58, -15),
        ("C", 138, -173, 30, 20, 56, -22),
        # Type D (3) — Mid-rise foreground retail/civic connectors
        ("D", -176, 102, 26, 18, 32, -14),
        ("D", 20, 209, 32, 18, 26, 8),
        ("D", 110, 220, 28, 18, 34, -10),
        # Deer-Garden side low-rise residential (pale warm beige, X >= 215 m)
        ("B", 233, -91, 28, 20, 66, 18),
        ("B", 219, 38, 26, 18, 46, 10),
    ]
    for idx_s, (arch, scx, scy, ssx, ssy, ssh, srot) in enumerate(skyline_specs):
        if arch == "A":
            _add_skyline_archetype_a(scx, scy, ssx, ssy, ssh, srot, idx_s)
        elif arch == "B":
            _add_skyline_archetype_b(scx, scy, ssx, ssy, ssh, srot, idx_s)
        elif arch == "C":
            _add_skyline_archetype_c(scx, scy, ssx, ssy, ssh, srot, idx_s)
        else:
            _add_skyline_archetype_d(scx, scy, ssx, ssy, ssh, srot, idx_s)

    # 3 continuous 72-segment sculpted ridge rings pushed STRICTLY OUTSIDE all 22 skyline towers!
    def _add_ridge_ring(
        r_in: float,
        r_mid: float,
        r_out: float,
        z_base: float,
        h_fn,
        mat,
        segs: int = 72,
    ) -> None:
        v_in, v_crest, v_out = [], [], []
        for k in range(segs):
            ang = (2.0 * math.pi * k) / segs
            ca, sa = math.cos(ang), math.sin(ang)
            crest_h = float(h_fn(ang))
            r_c = r_mid + math.sin(ang * 4.0 + 0.5) * (r_out - r_in) * 0.14
            v_in.append(mb_sky.bm.verts.new((ca * r_in, sa * r_in, z_base)))
            v_crest.append(mb_sky.bm.verts.new((ca * r_c, sa * r_c, crest_h)))
            v_out.append(mb_sky.bm.verts.new((ca * r_out, sa * r_out, z_base)))
        mi_r = mb_sky._mat_idx(mat)
        uv_r = mb_sky.uv_layer
        for k in range(segs):
            k2 = (k + 1) % segs
            f_front = mb_sky.bm.faces.new((v_in[k], v_in[k2], v_crest[k2], v_crest[k]))
            f_back = mb_sky.bm.faces.new((v_crest[k], v_crest[k2], v_out[k2], v_out[k]))
            for f in (f_front, f_back):
                f.material_index = mi_r
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_r].uv = (co.x * 0.02, co.y * 0.02)

    # V3 Phase E1: the three continuous ridge rings are pushed outward as well, so the
    # skyline towers never spear into the mountains any more.
    # Ring 1: Near deep-green forest ridge BEHIND towers (262..320 m, peak 18..28 m)
    _add_ridge_ring(
        262.0, 290.0, 320.0, -3.0,
        lambda a: 23.0 + 3.1 * math.sin(a * 5.0 + 0.3) + 1.9 * math.cos(a * 9.0 - 0.8),
        mats["hill_forest"], segs=72,
    )
    # Ring 2: Mid-distance Xiangbiwo / Yuelu foothill ridge (315..390 m, peak 34..48 m)
    _add_ridge_ring(
        315.0, 350.0, 390.0, -5.0,
        lambda a: (
            38.8
            + 4.5 * math.sin(a * 4.0 + 0.9)
            + 2.4 * math.cos(a * 7.0 + 0.2)
            + 4.5 * math.exp(-((math.sin((a - 2.35) * 0.5)) ** 2) / 0.16)
        ),
        mats["mountain_mid"], segs=72,
    )
    # Ring 3: Far Xiangjiang / Yuelu atmospheric slate-blue mountain ring (380..465 m, peak 52..68 m)
    _add_ridge_ring(
        380.0, 420.0, 465.0, -6.0,
        lambda a: (
            57.5
            + 5.2 * math.sin(a * 3.0 + 0.5)
            + 3.2 * math.cos(a * 6.0 - 0.4)
            + 5.5 * math.exp(-((math.sin((a - 2.15) * 0.5)) ** 2) / 0.22)
        ),
        mats["mountain_haze"], segs=72,
    )
    objs.append(mb_sky.build())

    for _line in gp_kit.summary_lines():
        print(_line)
    for _line in bc_kit.summary_lines():
        print(_line)

    return objs
