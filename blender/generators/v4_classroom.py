"""Furnish the V4.2 two-storey teaching wing classroom (5# west slice).

Public entry point:
    furnish(plan, level, decor, blockers, mats)

Builds only interior furnishings and simplified collision proxies inside
``plan['surfaces'][f'{level}.room']``. Walls, floor slab, doors and windows
are owned by the caller.
"""
from __future__ import annotations

import math

MIN_SOUTH_AISLE = 1.60
MIN_DOOR_CLEAR = 2.20


def _check_level(level: str) -> None:
    if level not in ("F1", "F2"):
        raise ValueError(f"v4_classroom.furnish: expected level 'F1' or 'F2', got {level!r}")


def _box(mesh, lo, hi, mat, *, tile: float = 1.0):
    """Sealed flat-shaded 12-tri box via ArchMesh's public proxy_box helper."""
    return mesh.proxy_box(lo, hi, mat, tile=tile)


def _double_desk(decor, x0: float, cy: float, z0: float, desk_dx: float, desk_w: float, mats: dict) -> None:
    """One double student desk facing West (-X): beveled pine top, bookbox, steel frame."""
    pine = mats["int_pine_wood"]
    blue = mats["desk_blue"]
    steel = mats["int_steel"]
    dark = mats["metal_dark"]

    y_lo = cy - desk_w * 0.5
    y_hi = cy + desk_w * 0.5
    top_h = 0.032
    top_z = 0.74

    # Hero beveled desktop.
    decor.solid(
        (x0, y_lo, z0 + top_z - top_h),
        (x0 + desk_dx, y_hi, z0 + top_z),
        pine,
        bevel=0.008,
        segments=1,
        tile=1.2,
    )
    # Bookbox trough under desktop.
    _box(
        decor,
        (x0 + 0.03, y_lo + 0.05, z0 + 0.57),
        (x0 + desk_dx - 0.03, y_hi - 0.05, z0 + 0.708),
        blue,
        tile=1.0,
    )
    # Front (west-facing) modesty panel slightly recessed from desk edge.
    _box(
        decor,
        (x0 + 0.02, y_lo + 0.04, z0 + 0.34),
        (x0 + 0.045, y_hi - 0.04, z0 + 0.57),
        blue,
        tile=1.0,
    )
    # Two steel side uprights + floor skids + mid stretcher.
    leg_w = 0.034
    for sy in (y_lo + 0.045, y_hi - 0.045 - leg_w):
        _box(
            decor,
            (x0 + 0.06, sy, z0 + 0.032),
            (x0 + 0.06 + leg_w, sy + leg_w, z0 + 0.708),
            steel,
            tile=1.0,
        )
        _box(
            decor,
            (x0 + 0.025, sy, z0),
            (x0 + desk_dx - 0.025, sy + leg_w, z0 + 0.032),
            dark,
            tile=1.0,
        )
    _box(
        decor,
        (x0 + 0.065, y_lo + 0.079, z0 + 0.20),
        (x0 + 0.092, y_hi - 0.079, z0 + 0.232),
        steel,
        tile=1.0,
    )


def _chair_facing_west(decor, x_front: float, cy: float, z0: float, mats: dict) -> None:
    """Single student chair facing West (-X), seat depth 0.32 m, width 0.38 m."""
    blue = mats["desk_blue"]
    steel = mats["int_steel"]
    dark = mats["metal_dark"]

    depth = 0.32
    half_w = 0.19
    y_lo = cy - half_w
    y_hi = cy + half_w
    x_back = x_front + depth
    leg_t = 0.026

    # Seat pan and backrest.
    _box(
        decor,
        (x_front, y_lo, z0 + 0.41),
        (x_back, y_hi, z0 + 0.442),
        blue,
        tile=1.0,
    )
    _box(
        decor,
        (x_back - 0.032, y_lo + 0.01, z0 + 0.62),
        (x_back, y_hi - 0.01, z0 + 0.80),
        blue,
        tile=1.0,
    )
    # Continuous rear uprights (floor to backrest) + bottom floor skids.
    for sy in (y_lo + 0.025, y_hi - 0.025 - leg_t):
        _box(
            decor,
            (x_back - 0.028, sy, z0 + 0.026),
            (x_back, sy + leg_t, z0 + 0.78),
            steel,
            tile=1.0,
        )
        _box(
            decor,
            (x_front + 0.02, sy, z0),
            (x_back, sy + leg_t, z0 + 0.026),
            dark,
            tile=1.0,
        )


def _wall_board_west(decor, blockers, x_wall: float, cy: float, z0: float, mats: dict) -> None:
    """West-wall blackboard/smartboard, chalk tray, motto banner and wall clock."""
    trim = mats["wood_trim"]
    dark = mats["metal_dark"]
    steel = mats["int_steel"]
    white = mats["int_wall_white"]
    cream = mats["wall_cream"]
    smart = mats["classroom_smartboard"]
    motto = mats["classroom_motto_banner"]

    # The board and tray share the same physical perimeter.
    board_w = 4.20
    board_h = 1.40
    board_z0 = z0 + 1.08
    frame_pad = 0.026
    frame_d = 0.055

    # Thin satin frame, without a second painted border.
    decor.solid(
        (x_wall + 0.005, cy - board_w * 0.5 - frame_pad, board_z0 - frame_pad),
        (x_wall + frame_d, cy + board_w * 0.5 + frame_pad, board_z0 + board_h + frame_pad),
        mats.get("board_rail", steel),
        bevel=0.004,
        segments=1,
        tile=1.2,
    )
    # Textured blackboard + central smartboard facing +X (south=left, north=right).
    fx = x_wall + frame_d + 0.004
    decor.quad(
        (fx, cy - board_w * 0.5, board_z0),
        (fx, cy + board_w * 0.5, board_z0),
        (fx, cy + board_w * 0.5, board_z0 + board_h),
        (fx, cy - board_w * 0.5, board_z0 + board_h),
        smart,
        uv=((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)),
    )
    # Protruding chalk tray.
    tray_z0 = board_z0 - frame_pad - 0.025
    decor.solid(
        (x_wall + 0.005, cy - board_w * 0.5 - frame_pad, tray_z0),
        (x_wall + 0.14, cy + board_w * 0.5 + frame_pad, tray_z0 + 0.032),
        steel,
        bevel=0.006,
        segments=1,
        tile=1.0,
    )
    blockers.proxy_box((x_wall, cy-board_w*.5-frame_pad, tray_z0),
                       (x_wall+.14, cy+board_w*.5+frame_pad, board_z0+board_h+frame_pad), dark)
    # Chalk sticks & eraser resting on the tray.
    _box(decor, (x_wall + 0.075, cy - 1.15, tray_z0 + 0.032), (x_wall + 0.125, cy - 1.01, tray_z0 + 0.068), cream, tile=0.4)
    for dy in (-0.82, -0.71, -0.58):
        _box(decor, (x_wall + 0.085, cy + dy, tray_z0 + 0.032), (x_wall + 0.098, cy + dy + 0.075, tray_z0 + 0.045), white, tile=0.2)

    # Motto banner texture is 1024x160 (6.4:1), centered above the blackboard.
    motto_w = 3.84
    motto_h = 0.60
    motto_z0 = board_z0 + board_h + 0.18
    decor.solid(
        (x_wall + 0.005, cy - motto_w * 0.5 - 0.04, motto_z0 - 0.04),
        (x_wall + 0.04, cy + motto_w * 0.5 + 0.04, motto_z0 + motto_h + 0.04),
        trim,
        bevel=0.01,
        segments=1,
        tile=1.0,
    )
    mx = x_wall + 0.044
    decor.quad(
        (mx, cy - motto_w * 0.5, motto_z0),
        (mx, cy + motto_w * 0.5, motto_z0),
        (mx, cy + motto_w * 0.5, motto_z0 + motto_h),
        (mx, cy - motto_w * 0.5, motto_z0 + motto_h),
        motto,
        uv=((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)),
    )

    # Restrained round wall clock north of the blackboard.
    clock_y = cy + board_w * 0.5 + 0.56
    clock_z = board_z0 + board_h + 0.12
    decor.cylinder(
        (x_wall + 0.008, clock_y, clock_z),
        (x_wall + 0.055, clock_y, clock_z),
        0.19,
        0.19,
        dark,
        segments=12,
        smooth=False,
        tile=0.5,
    )
    decor.cylinder(
        (x_wall + 0.052, clock_y, clock_z),
        (x_wall + 0.062, clock_y, clock_z),
        0.165,
        0.165,
        mats["metal_white"],
        segments=12,
        smooth=False,
        tile=0.5,
    )
    # Clock hands (approx. 10:10).
    _box(decor, (x_wall + 0.062, clock_y - 0.008, clock_z - 0.008), (x_wall + 0.072, clock_y + 0.008, clock_z + 0.095), dark, tile=0.2)
    _box(decor, (x_wall + 0.062, clock_y - 0.008, clock_z - 0.008), (x_wall + 0.072, clock_y + 0.115, clock_z + 0.008), dark, tile=0.2)


def _teacher_podium(decor, blockers, x_wall: float, cy: float, z0: float, mats: dict) -> None:
    """Compact warm wood teacher podium facing East (+X) with tucked stool/chair."""
    pine = mats["int_pine_wood"]
    trim = mats["wood_trim"]
    dark = mats["metal_dark"]

    px0 = x_wall + 0.70
    px1 = px0 + 0.42
    py0 = cy - 0.59
    py1 = cy + 0.59
    body_h = 0.88

    # Plinth, main cabinet, east-facing recessed accent panel, beveled top & modesty lip.
    _box(decor, (px0 + 0.03, py0 + 0.03, z0), (px1 - 0.03, py1 - 0.03, z0 + 0.06), dark, tile=1.0)
    _box(decor, (px0, py0, z0 + 0.06), (px1, py1, z0 + body_h), pine, tile=1.2)
    _box(decor, (px1, py0 + 0.10, z0 + 0.16), (px1 + 0.018, py1 - 0.10, z0 + body_h - 0.08), trim, tile=1.2)
    decor.solid(
        (px0 - 0.02, py0 - 0.03, z0 + body_h),
        (px1 + 0.03, py1 + 0.03, z0 + body_h + 0.042),
        trim,
        bevel=0.008,
        segments=1,
        tile=1.2,
    )
    _box(decor, (px0 - 0.01, py0 + 0.04, z0 + body_h + 0.042), (px0 + 0.02, py1 - 0.04, z0 + body_h + 0.10), trim, tile=1.0)
    blockers.proxy_box((px0 - 0.02, py0 - 0.03, z0), (px1 + 0.03, py1 + 0.03, z0 + body_h + 0.08), dark)

    # Teacher chair facing East (+X), tucked neatly behind the podium.
    cx0 = x_wall + 0.30
    cx1 = cx0 + 0.34
    cy0 = cy - 0.20
    cy1 = cy + 0.20
    blue = mats["desk_blue"]
    steel = mats["int_steel"]
    _box(decor, (cx0, cy0, z0 + 0.43), (cx1, cy1, z0 + 0.462), blue, tile=1.0)
    _box(decor, (cx0, cy0 + 0.01, z0 + 0.64), (cx0 + 0.032, cy1 - 0.01, z0 + 0.84), blue, tile=1.0)
    for sy in (cy0 + 0.025, cy1 - 0.051):
        _box(decor, (cx0, sy, z0 + 0.026), (cx0 + 0.028, sy + 0.026, z0 + 0.82), steel, tile=1.0)
        _box(decor, (cx0, sy, z0), (cx1 - 0.02, sy + 0.026, z0 + 0.026), dark, tile=1.0)
    blockers.proxy_box((cx0, cy0, z0), (cx1, cy1, z0 + 0.84), dark)


def _rear_bulletin_east(decor, x_east: float, cy: float, z0: float, mats: dict) -> None:
    """Shallow rear green bulletin board + pinned class notices on the east wall."""
    trim = mats["wood_trim"]
    board = mats["hoop_green"]
    white = mats["int_wall_white"]
    cream = mats["wall_cream"]
    blue = mats["desk_blue"]

    bw = 3.20
    bh = 1.15
    bz0 = z0 + 1.28
    depth = 0.045
    decor.solid(
        (x_east - depth, cy - bw * 0.5 - 0.05, bz0 - 0.05),
        (x_east - 0.005, cy + bw * 0.5 + 0.05, bz0 + bh + 0.05),
        trim,
        bevel=0.01,
        segments=1,
        tile=1.2,
    )
    bx = x_east - depth - 0.004
    # Facing -X: north=left (y_hi), south=right (y_lo).
    decor.quad(
        (bx, cy + bw * 0.5, bz0),
        (bx, cy - bw * 0.5, bz0),
        (bx, cy - bw * 0.5, bz0 + bh),
        (bx, cy + bw * 0.5, bz0 + bh),
        board,
    )
    # Restrained pinned paper notices (flush slightly proud of board face).
    px = bx - 0.006
    for dy, dz, pw, ph, mat in (
        (-1.05, 0.30, 0.52, 0.62, white),
        (-0.32, 0.38, 0.44, 0.54, cream),
        (0.32, 0.28, 0.48, 0.60, white),
        (1.02, 0.34, 0.46, 0.52, blue),
    ):
        decor.quad(
            (px, cy + dy + pw * 0.5, bz0 + dz),
            (px, cy + dy - pw * 0.5, bz0 + dz),
            (px, cy + dy - pw * 0.5, bz0 + dz + ph),
            (px, cy + dy + pw * 0.5, bz0 + dz + ph),
            mat,
        )


def _ceiling_lights(decor, x0: float, x1: float, y_start: float, y_end: float, ceil_z: float, mats: dict) -> None:
    """Suspended linear LED ceiling panels (2 x 3 grid)."""
    housing = mats["metal_white"]
    glow = mats["int_led_panel"]
    steel = mats["int_steel"]

    hang_z = ceil_z - 0.32
    panel_dx = 0.26
    panel_dy = 1.30
    panel_h = 0.05

    xs = (x0 + (x1 - x0) * 0.30, x0 + (x1 - x0) * 0.72)
    span = y_end - y_start
    ys = (y_start + span * 0.18, y_start + span * 0.50, y_start + span * 0.82)

    for lx in xs:
        for ly in ys:
            _box(
                decor,
                (lx - panel_dx * 0.5, ly - panel_dy * 0.5, hang_z),
                (lx + panel_dx * 0.5, ly + panel_dy * 0.5, hang_z + panel_h),
                housing,
                tile=1.0,
            )
            # Downward emissive diffuser quad (normal -Z).
            gz = hang_z - 0.003
            decor.quad(
                (lx - panel_dx * 0.44, ly - panel_dy * 0.46, gz),
                (lx - panel_dx * 0.44, ly + panel_dy * 0.46, gz),
                (lx + panel_dx * 0.44, ly + panel_dy * 0.46, gz),
                (lx + panel_dx * 0.44, ly - panel_dy * 0.46, gz),
                glow,
            )
            for ry in (ly - panel_dy * 0.36, ly + panel_dy * 0.36):
                _box(
                    decor,
                    (lx - 0.01, ry - 0.01, hang_z + panel_h),
                    (lx + 0.01, ry + 0.01, ceil_z),
                    steel,
                    tile=1.0,
                )


def furnish(plan: dict, level: str, decor, blockers, mats: dict) -> None:
    """Populate a single classroom floor ('F1' or 'F2') inside ``decor`` and ``blockers``.

    Clearance contract:
    - South cross-aisle from room south edge stays >= 1.60 m clear across the full width.
    - Door centerline northward stays >= 2.20 m clear.
    - No walls, floor, doors or windows are created.
    """
    _check_level(level)

    x0, y0, x1, y1, z0 = (float(v) for v in plan["surfaces"][f"{level}.room"])
    levels = plan["levels"]
    storey = float(levels[2]) - float(levels[0])
    ceil_z = z0 + storey - float(plan["slabThickness"])

    door = plan["openings"][f"{level}.door"]
    door_x = float(door["anchor"][0])
    south_clear_limit = y0 + MIN_SOUTH_AISLE
    door_clear_limit = y0 + MIN_DOOR_CLEAR

    # Four columns of double desks running South -> North, starting clear of both south & door zones.
    desk_dx = 0.44
    desk_w = 1.16
    chair_gap = 0.06
    chair_dx = 0.34
    col_aisle = 0.74
    num_cols = 4
    num_rows = 4
    row_pitch = 1.03

    desk_y0 = max(south_clear_limit, door_clear_limit) + 0.10
    desk_x0 = x0 + 2.08
    block_y1 = desk_y0 + num_cols * desk_w + (num_cols - 1) * col_aisle
    block_x1 = desk_x0 + (num_rows - 1) * row_pitch + desk_dx + chair_gap + chair_dx
    if block_y1 > y1 - 0.55 or block_x1 > x1 - 0.65:
        raise ValueError(
            f"v4_classroom.furnish({level}): room bounds ({x1-x0:.2f}x{y1-y0:.2f} m) "
            f"too small for classroom layout with required clearances"
        )
    teach_cy = 0.5 * (desk_y0 + block_y1)

    # Assert door clearance explicitly (south cross-aisle and door centerline northward).
    if desk_y0 < south_clear_limit - 1e-6:
        raise ValueError(f"v4_classroom.furnish({level}): south cross-aisle below {MIN_SOUTH_AISLE} m")
    if desk_x0 <= door_x + 0.5 and desk_y0 < door_clear_limit - 1e-6:
        raise ValueError(f"v4_classroom.furnish({level}): door clearance below {MIN_DOOR_CLEAR} m")

    # Shallow warm wood dado rails on solid west/east walls (zero floor obstruction).
    trim = mats["wood_trim"]
    _box(decor, (x0 + 0.002, desk_y0 - 0.25, z0 + 0.98), (x0 + 0.022, y1 - 0.20, z0 + 1.04), trim, tile=1.5)
    _box(decor, (x1 - 0.022, y0 + 0.25, z0 + 0.98), (x1 - 0.002, y1 - 0.20, z0 + 1.04), trim, tile=1.5)

    # West teaching wall + podium + rear bulletin board.
    _wall_board_west(decor, blockers, x0, teach_cy, z0, mats)
    _teacher_podium(decor, blockers, x0, teach_cy, z0, mats)
    _rear_bulletin_east(decor, x1, teach_cy, z0, mats)

    # Student double desks facing West (-X), grouped with snug per-group collision proxies.
    proxy_mat = mats["metal_dark"]
    level_seed = 0 if level == "F1" else 1
    for r in range(num_rows):
        rx = desk_x0 + r * row_pitch
        for c in range(num_cols):
            cy = desk_y0 + c * (desk_w + col_aisle) + desk_w * 0.5
            _double_desk(decor, rx, cy, z0, desk_dx, desk_w, mats)

            # Subtle chair tuck variation strictly inside the blocker footprint.
            tuck = 0.015 * math.sin((r * 5 + c * 3 + level_seed * 2) * 1.1)
            chair_front = rx + desk_dx + chair_gap + max(-0.015, min(0.0, tuck))
            for dy in (-desk_w * 0.255, desk_w * 0.255):
                _chair_facing_west(decor, chair_front, cy + dy, z0, mats)

            blockers.proxy_box(
                (rx, cy - desk_w * 0.5, z0),
                (rx + desk_dx + chair_gap + chair_dx, cy + desk_w * 0.5, z0 + 0.80),
                proxy_mat,
            )

    # Overhead warm LED linear panels.
    _ceiling_lights(decor, x0, x1, y0 + 0.90, y1 - 0.70, ceil_z, mats)
