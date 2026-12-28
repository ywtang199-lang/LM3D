"""V3 Round 2 W1-A · 3# 麓问楼 (B4_TEACHING) explicit-plan teaching wing builder.

Implements docs/V3_ROUND2_PRECISION_PLAN.md §1.1 P0 for the open-corridor
teaching wings (currently switched on for B4_TEACHING only via
``buildings.is_r2_teaching_wing`` so every other building stays untouched).

Coordinate contract
-------------------
* Blender world metres: +X east, +Y north, +Z up.
* ``S = cy - d/2`` is the south facade line (B4: S = -12.750) and all plan
  offsets are expressed as ``v = Y - S`` exactly like the plan document.
* Storey datum ``F(f) = 0.420 + 3.850 * f`` (f = 0..4):
  0.420 / 4.270 / 8.120 / 11.970 / 15.820; roof 19.670; parapet 20.820;
  portal frame height 22.170.  Nothing is ever offset a second time on
  ``cz + 0.14``.
"""
from __future__ import annotations

import math
from typing import Any

import bpy

from .arch_profiles import ArchMesh
from .common import get_or_create_collection
from .teaching_modules import TeachingKit


def build_teaching_r2(
    cfg: dict[str, Any],
    defaults: dict[str, Any],
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    teaching_kit: TeachingKit | None = None,
) -> list[bpy.types.Object]:
    from .buildings import (
        VERTICAL_SIGN_TEXT,
        _build_3d_vertical_sign,
        _wall_along_x,
        _wall_along_y,
    )

    bid = cfg["id"]
    cx, cy, cz = cfg["center"]
    w, d, _ = cfg["size"]
    cz = float(cz)
    floors = int(cfg.get("floors", 5))
    x0, x1 = float(cx - w * 0.5), float(cx + w * 0.5)  # 24 .. 70
    S = float(cy - d * 0.5)                             # south facade line (-12.75)
    y1 = S + float(d)
    F = [0.420 + 3.850 * f for f in range(floors)]
    storey = 3.850
    roof_z = F[-1] + storey                             # 19.670
    parapet_h = float(defaults.get("parapetHeight", 1.15))
    top_parapet = roof_z + parapet_h                    # 20.820
    pf_h = roof_z + parapet_h + 1.35                    # 22.170
    half_rise = storey * 0.5                            # 1.925
    rise = half_rise / 12.0
    tread = 0.300
    pf_d = 3.60
    px0 = x0 - pf_d                                     # 20.40

    if teaching_kit is None:
        storage = get_or_create_collection("MASTERS_HIDDEN")
        storage.hide_render = True
        storage.hide_viewport = True
        teaching_kit = TeachingKit(mats, storage)
    kit = teaching_kit

    _idx: dict[tuple[str, str], int] = {}

    def place(
        key: str,
        variant: str | None,
        origin: tuple[float, float, float],
        yaw: float = 0.0,
        scale=1.0,
    ) -> bpy.types.Object:
        tag = (key, str(variant) if variant is not None else "")
        i = _idx.get(tag, 0)
        _idx[tag] = i + 1
        return kit.place(key, variant, bid, i, origin, yaw, col, scale=scale)

    def wall_x_nc(
        am: ArchMesh, xa: float, xb: float, ya: float, yb: float, za: float, zb: float, mat, openings
    ) -> None:
        """Same slicing as _wall_along_x but open-ended (end caps hidden by reveals/corners)."""
        xs = [xa, xb]
        for (ox0, ox1, oz0, oz1) in openings:
            if ox1 <= xa or ox0 >= xb or oz1 <= za or oz0 >= zb:
                continue
            xs.append(max(xa, min(xb, ox0)))
            xs.append(max(xa, min(xb, ox1)))
        xs = sorted({round(v, 5) for v in xs})
        for i in range(len(xs) - 1):
            xA, xB = xs[i], xs[i + 1]
            if xB - xA < 0.02:
                continue
            mid = 0.5 * (xA + xB)
            ops = sorted([o for o in openings if o[0] < mid < o[1] and o[2] < zb and o[3] > za], key=lambda o: o[2])
            if not ops:
                am.extrude_x(xA, xB, [(ya, za), (yb, za), (yb, zb), (ya, zb)], mat, caps=False)
                continue
            cur = za
            for (_ox0, _ox1, oz0, oz1) in ops:
                oz_a, oz_b = max(za, oz0), min(zb, oz1)
                if oz_a > cur + 0.01:
                    am.extrude_x(xA, xB, [(ya, cur), (yb, cur), (yb, oz_a), (ya, oz_a)], mat, caps=False)
                cur = max(cur, oz_b)
            if cur < zb - 0.01:
                am.extrude_x(xA, xB, [(ya, cur), (yb, cur), (yb, zb), (ya, zb)], mat, caps=False)

    objects: list[bpy.types.Object] = []

    def finish_obj(am: ArchMesh, name: str, tri_limit: int = 30000) -> bpy.types.Object:
        mesh = am.finish(tri_limit=tri_limit)
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        objects.append(obj)
        return obj

    # Materials (all existing solid / textured library entries; no new images).
    brick = mats["brick_warm"]
    white = mats["int_wall_white"]
    stone = mats["stone_light"]
    conc = mats["concrete_dark"]
    roof_slab = mats["roof_slab"]
    cream = mats["wall_cream"]
    metal_dark = mats["metal_dark"]
    glass_rail = mats["glass_rail"]
    yellow = mats["safety_yellow"]
    metal_white = mats["metal_white"]
    tile = mats["int_tile_floor"]
    ci = mats["concrete_dark"]

    well_defs = (
        # (net x0, net x1, axis c, run width, tag, flight masters)
        (30.60, 34.60, 32.60, 1.90, "W", "STAIR_R2_FLIGHT_A_L", "STAIR_R2_FLIGHT_A_R"),
        (65.00, 68.20, 66.60, 1.50, "E", "STAIR_R2_FLIGHT_B_L", "STAIR_R2_FLIGHT_B_R"),
    )
    col_xs = [27.20, 30.40, 34.80, 42.30, 49.80, 57.30, 64.30, 69.40]
    y_col = S - 0.95
    class_a = [34.80 + 7.50 * i for i in range(4)]

    # =====================================================================
    # COLLIDE_<bid>_SHELL — masonry shell, portal walls, roof, stair guards
    # =====================================================================
    shell = ArchMesh(f"COLLIDE_{bid}_SHELL", ())

    # ---- West wall X=24..24.30 only v=4.09..13.50, office windows per storey
    west_ops = [(S + 6.00, S + 9.60, F[f] + 1.15, F[f] + 2.55) for f in range(floors)]
    _wall_along_y(shell, x0, x0 + 0.30, S + 4.09, y1, 0.0, roof_z, brick, west_ops)

    # ---- North wall v=13.20..13.50: 4 classroom windows + 2 stair 3-pane windows
    north_ops: list[tuple[float, float, float, float]] = []
    for a in class_a:
        for f in range(floors):
            north_ops.append((a + 1.10, a +6.40, F[f] + 0.95, F[f] + 2.75))
    for (_xl, _xr, c, _rw, _tag, _ml, _mr) in well_defs:
        for f in range(floors - 1):
            north_ops.append((c - 1.50, c + 1.50, F[f] + 2.825, F[f] + 4.325))
    wall_x_nc(shell, x0, x1, S + 13.20, y1, 0.0, roof_z, brick, north_ops)

    # ---- Corridor back wall v=4.09..4.39 (office / 4 classrooms / east toilet)
    office_ops: list[tuple[float, float, float, float]] = []
    for f in range(floors):
        office_ops.append((24.72, 26.38, F[f] + 1.45, F[f] + 1.90))
        office_ops.append((26.70, 27.70, F[f], F[f] + 2.15))
    wall_x_nc(shell, x0, 30.40, S + 4.09, S + 4.39, 0.0, roof_z, white, office_ops)

    class_ops: list[tuple[float, float, float, float]] = []
    for a in class_a:
        for f in range(floors):
            class_ops.append((a + 0.45, a + 1.45, F[f], F[f] + 2.15))
            class_ops.append((a + 2.00, a + 6.80, F[f] + 0.95, F[f] + 2.75))
    wall_x_nc(shell, 34.80, 64.80, S + 4.09, S + 4.39, 0.0, roof_z, white, class_ops)

    toilet_ops: list[tuple[float, float, float, float]] = []
    for f in range(floors):
        toilet_ops.append((68.65, 69.55, F[f], F[f] + 2.15))
    wall_x_nc(shell, 68.40, x1, S + 4.09, S + 4.39, 0.0, roof_z, white, toilet_ops)

    # ---- Stairwell side walls (0.20 outwards from each net well)
    for (xl, xr, _c, _rw, _tag, _ml, _mr) in well_defs:
        _wall_along_y(shell, xl - 0.20, xl, S + 4.09, S + 13.20, 0.0, roof_z, brick, [])
        _wall_along_y(shell, xr, xr + 0.20, S + 4.09, S + 13.20, 0.0, roof_z, brick, [])

    # ---- East end: cream protruding end wall (SE corner) + east wall piers + passage
    shell.extrude_x(
        68.40, x1,
        [(S - 1.32, 0.0), (S + 0.50, 0.0), (S + 0.50, roof_z), (S - 1.32, roof_z)],
        cream, caps=True,
    )
    # cream return north of the protruding block up to the passage south edge v=1.00
    shell.extrude_x(
        69.70, x1,
        [(S + 0.50, 0.0), (S + 1.00, 0.0), (S + 1.00, roof_z), (S + 0.50, roof_z)],
        cream, caps=True,
    )
    # brick east wall north of the passage v=3.50..13.50 (toilet east wall included)
    shell.extrude_x(
        69.70, x1,
        [(S + 3.50, 0.0), (y1, 0.0), (y1, roof_z), (S + 3.50, roof_z)],
        brick, caps=True,
    )

    # ---- South-west balconies are in DECK; roof + parapet + copings + penthouses here
    pw = 0.45
    roof_y0, roof_y1 = S - 1.32, y1
    shell.extrude_x(
        x0, x1,
        [(roof_y0, roof_z), (roof_y0 + pw, roof_z), (roof_y0 + pw, top_parapet), (roof_y0, top_parapet)],
        brick, caps=True,
    )
    shell.extrude_x(
        x0, x1,
        [(roof_y1 - pw, roof_z), (roof_y1, roof_z), (roof_y1, top_parapet), (roof_y1 - pw, top_parapet)],
        brick, caps=True,
    )
    shell.extrude_y(
        roof_y0 + pw, roof_y1 - pw,
        [(x0, roof_z), (x0 + pw, roof_z), (x0 + pw, top_parapet), (x0, top_parapet)],
        brick, caps=True,
    )
    shell.extrude_y(
        roof_y0 + pw, roof_y1 - pw,
        [(x1 - pw, roof_z), (x1, roof_z), (x1, top_parapet), (x1 - pw, top_parapet)],
        brick, caps=True,
    )
    shell.extrude_x(
        x0 + pw, x1 - pw,
        [(roof_y0 + pw, roof_z - 0.14), (roof_y1 - pw, roof_z - 0.14),
         (roof_y1 - pw, roof_z + 0.05), (roof_y0 + pw, roof_z + 0.05)],
        roof_slab, caps=True,
    )
    cap_t0, cap_t1 = top_parapet, top_parapet + 0.12
    shell.extrude_x(
        x0 - 0.08, x1 + 0.08,
        [(roof_y0 - 0.08, cap_t0), (roof_y0 + pw + 0.08, cap_t0),
         (roof_y0 + pw + 0.08, cap_t1), (roof_y0 - 0.08, cap_t1)],
        stone, caps=True,
    )
    shell.extrude_x(
        x0 - 0.08, x1 + 0.08,
        [(roof_y1 - pw - 0.08, cap_t0), (roof_y1 + 0.08, cap_t0),
         (roof_y1 + 0.08, cap_t1), (roof_y1 - pw - 0.08, cap_t1)],
        stone, caps=True,
    )
    shell.extrude_y(
        roof_y0 + pw + 0.08, roof_y1 - pw - 0.08,
        [(x0 - 0.08, cap_t0), (x0 + pw + 0.08, cap_t0),
         (x0 + pw + 0.08, cap_t1), (x0 - 0.08, cap_t1)],
        stone, caps=True,
    )
    shell.extrude_y(
        roof_y0 + pw + 0.08, roof_y1 - pw - 0.08,
        [(x1 - pw - 0.08, cap_t0), (x1 + 0.08, cap_t0),
         (x1 + 0.08, cap_t1), (x1 - pw - 0.08, cap_t1)],
        stone, caps=True,
    )

    # ---- Two roof penthouses closing the stair wells (keep legacy relative heights)
    for (pxa, pxb, phh) in ((30.40, 34.80, 2.60), (64.80, 68.40, 2.30)):
        ya_p, yb_p = S + 5.50, S + 12.50
        shell.extrude_x(
            pxa, pxb,
            [(ya_p, roof_z + 0.05), (yb_p, roof_z + 0.05), (yb_p, roof_z + phh), (ya_p, roof_z + phh)],
            brick, caps=True,
        )
        shell.extrude_x(
            pxa - 0.22, pxb + 0.22,
            [(ya_p - 0.22, roof_z + phh), (yb_p + 0.22, roof_z + phh),
             (yb_p + 0.22, roof_z + phh + 0.26), (ya_p - 0.22, roof_z + phh + 0.26)],
            stone, caps=True,
        )
        place("STAIR_PENTHOUSE_TRIM", None, (0.5 * (pxa + pxb), ya_p, roof_z + 0.05), 0.0)

    # ---- Stair landings (visual slabs), central continuous guards, dead-end/under-run solids
    for (xl, xr, c, rw, tag, _ml, _mr) in well_defs:
        for f in range(floors):
            shell.extrude_x(
                xl, xr,
                [(S + 4.09, F[f] - 0.204), (S + 6.50, F[f] - 0.204),
                 (S + 6.50, F[f] - 0.004), (S + 4.09, F[f] - 0.004)],
                stone, caps=False,
            )
        for f in range(floors - 1):
            zh = F[f] + half_rise
            shell.extrude_x(
                xl, xr,
                [(S + 10.10, zh - 0.204), (S + 13.20, zh - 0.204),
                 (S + 13.20, zh - 0.004), (S + 10.10, zh - 0.004)],
                stone, caps=False,
            )
            # central continuous guard [c-0.10, c+0.10] between the two runs
            z_lo = F[f]
            g_poly = [
                (S + 6.50, z_lo),
                (S + 10.10, z_lo),
                (S + 10.10, z_lo + half_rise + 1.05),
                (S + 6.50, z_lo + storey + 1.05),
            ]
            shell.extrude_x(c - 0.10, c + 0.10, g_poly, glass_rail, caps=True)
            cap_poly = [
                (S + 6.50, z_lo + storey + 1.01),
                (S + 10.10, z_lo + half_rise + 1.01),
                (S + 10.10, z_lo + half_rise + 1.05),
                (S + 6.50, z_lo + storey + 1.05),
            ]
            shell.extrude_x(c - 0.11, c + 0.11, cap_poly, metal_dark, caps=True)
        # 1F right-run under-flight entry protection (solid infill under 2F slab edge)
        shell.extrude_x(
            c + 0.10, xr,
            [(S + 6.40, F[0]), (S + 6.50, F[0]), (S + 6.50, F[1]), (S + 6.40, F[1])],
            brick, caps=True,
        )
        # 5F left-run dead-end solid guard (no fifth left flight above 5F)
        shell.extrude_x(
            xl, c - 0.10,
            [(S + 6.40, F[4]), (S + 6.50, F[4]), (S + 6.50, F[4] + 1.10), (S + 6.40, F[4] + 1.10)],
            brick, caps=True,
        )

    # ---- South 3-step entrance (X 31.00..34.20, v -2.37..-1.32): +Y rise .140/.280/.420
    for k in range(1, 4):
        v0 = -2.37 + 0.35 * (k - 1)
        v1 = v0 + 0.35
        ztop = 0.140 * k
        shell.extrude_x(
            31.00, 34.20,
            [(S + v0, 0.0), (S + v1, 0.0), (S + v1, ztop - 0.003), (S + v0, ztop - 0.003)],
            stone, caps=True,
        )
        # anti-slip yellow strip: width .045, 0.025 behind the riser front edge
        zs = ztop + 0.002
        shell.quad(
            (31.04, S + v0 + 0.025, zs), (34.16, S + v0 + 0.025, zs),
            (34.16, S + v0 + 0.070, zs), (31.04, S + v0 + 0.070, zs), yellow,
        )

    # ---- West sloped approach (X 14.76..19.80, v 1.00..3.80, 0 -> 0.420) side cheeks
    shell.extrude_y(S + 0.96, S + 1.00, [(14.76, 0.0), (19.80, 0.0), (19.80, 0.420)], stone, caps=True)
    shell.extrude_y(S + 3.80, S + 3.84, [(14.76, 0.0), (19.80, 0.0), (19.80, 0.420)], stone, caps=True)
    # ---- East link ramp (X 70..72.50, v 1.00..3.50, 0.420 -> 0.020) side cheeks
    shell.extrude_y(S + 0.96, S + 1.00, [(70.0, 0.0), (70.0, 0.420), (72.50, 0.020), (72.50, 0.0)], stone, caps=True)
    shell.extrude_y(S + 3.50, S + 3.54, [(70.0, 0.0), (70.0, 0.420), (72.50, 0.020), (72.50, 0.0)], stone, caps=True)

    # =====================================================================
    # COLLIDE_<bid>_PORTAL — west red-brick U-portal frame with slit windows
    # =====================================================================
    portal = ArchMesh(f"COLLIDE_{bid}_PORTAL", ())
    sy0, sy1 = S - 1.57, S + 0.80  # south leg: v -1.57..0.80
    slit_ops: list[tuple[float, float, float, float]] = []
    for f in range(1, floors):
        z0 = F[f] + 1.25
        z1 = z0 + 0.56
        slit_ops.append((21.408, 22.748, z0, z1))
        slit_ops.append((22.852, 23.352, z0, z1))
    portal.extrude_x(px0, 21.408, [(sy0, 0.0), (sy1, 0.0), (sy1, pf_h), (sy0, pf_h)], brick, caps=True)
    portal.extrude_x(23.352, x0, [(sy0, 0.0), (sy1, 0.0), (sy1, pf_h), (sy0, pf_h)], brick, caps=True)
    _wall_along_x(portal, 21.408, 23.352, sy0, sy1, 0.0, pf_h, brick, slit_ops)
    # north leg v 12.70..13.75 (y1-0.80 .. y1+0.25)
    portal.extrude_x(
        px0, x0,
        [(y1 - 0.80, 0.0), (y1 + 0.25, 0.0), (y1 + 0.25, pf_h), (y1 - 0.80, pf_h)],
        brick, caps=True,
    )
    # header (pf_h - 1.15 .. pf_h)
    portal.extrude_x(
        px0, x0,
        [(sy0, pf_h - 1.15), (y1 + 0.25, pf_h - 1.15), (y1 + 0.25, pf_h), (sy0, pf_h)],
        brick, caps=True,
    )
    finish_obj(portal, f"COLLIDE_{bid}_PORTAL", 6000)

    # =====================================================================
    # COLLIDE_<bid>_PIERS — south colonnade columns + engaged back-wall piers
    # =====================================================================
    piers = ArchMesh(f"COLLIDE_{bid}_PIERS", ())
    for xp in col_xs:
        if abs(xp - 69.40) < 1e-6:
            # SE corner column stands inside the full-height cream end block (no plinth)
            piers.extrude_x(
                xp - 0.22, xp + 0.22,
                [(y_col - 0.22, 0.418), (y_col + 0.22, 0.418), (y_col + 0.22, roof_z), (y_col - 0.22, roof_z)],
                brick, caps=False,
            )
            continue
        piers.extrude_x(
            xp - 0.22, xp + 0.22,
            [(y_col - 0.22, 0.418), (y_col + 0.22, 0.418), (y_col + 0.22, roof_z), (y_col - 0.22, roof_z)],
            brick, caps=True,
        )
        piers.extrude_x(
            xp - 0.47, xp + 0.47,
            [(y_col - 0.47, F[0]), (y_col + 0.47, F[0]), (y_col + 0.47, F[0] + 0.22), (y_col - 0.47, F[0] + 0.22)],
            conc, caps=True,
        )
    for xp in (42.30, 49.80, 57.30):
        piers.extrude_x(
            xp - 0.22, xp + 0.22,
            [(S + 3.65, F[0]), (S + 4.09, F[0]), (S + 4.09, roof_z), (S + 3.65, roof_z)],
            brick, caps=True,
        )
    finish_obj(piers, f"COLLIDE_{bid}_PIERS", 4000)

    # =====================================================================
    # COLLIDE_<bid>_DECK — 1F slab, upper gallery slabs, soffits, low walls, balconies
    # =====================================================================
    deck = ArchMesh(f"COLLIDE_{bid}_DECK", ())
    # 1F structural slab (2 cm under the GROUND probe at F(0)=0.420)
    deck.extrude_x(x0, 68.40, [(S - 1.32, 0.0), (S + 4.09, 0.0), (S + 4.09, 0.400), (S - 1.32, 0.400)], conc, caps=True)
    deck.extrude_x(68.40, x1, [(S + 0.50, 0.0), (S + 4.09, 0.0), (S + 4.09, 0.400), (S + 0.50, 0.400)], conc, caps=True)
    deck.extrude_x(19.80, x0, [(S + 1.00, 0.0), (S + 3.80, 0.0), (S + 3.80, 0.400), (S + 1.00, 0.400)], stone, caps=True)
    # Upper south galleries (0.20 thick, top 5 mm under the GROUND probe) + grey soffit panels
    for f in range(1, floors):
        zt = F[f] - 0.005
        zb = F[f] - 0.205
        deck.extrude_x(x0, 68.40, [(S - 1.32, zb), (S + 4.09, zb), (S + 4.09, zt), (S - 1.32, zt)], stone, caps=True)
        deck.extrude_x(68.40, x1, [(S + 0.50, zb), (S + 4.09, zb), (S + 4.09, zt), (S + 0.50, zt)], stone, caps=True)
    for f in range(floors):
        z0s = F[f] + 3.30
        z1s = z0s + 0.09
        deck.extrude_x(x0, 68.40, [(S - 1.32, z0s), (S + 4.09, z0s), (S + 4.09, z1s), (S - 1.32, z1s)], metal_white, caps=True)
        deck.extrude_x(68.40, x1, [(S + 0.50, z0s), (S + 4.09, z0s), (S + 4.09, z1s), (S + 0.50, z1s)], metal_white, caps=True)

    low_bays = [
        (24.10, 26.98), (27.42, 30.18),
        (35.02, 42.08), (42.52, 49.58), (50.02, 57.08), (57.52, 64.08), (64.52, 68.40),
    ]
    for (xa, xb) in low_bays:
        deck.extrude_x(
            xa, xb,
            [(S - 1.03, F[0]), (S - 0.87, F[0]), (S - 0.87, F[0] + 1.25), (S - 1.03, F[0] + 1.25)],
            white, caps=True,
        )
        deck.extrude_x(
            xa - 0.02, xb + 0.02,
            [(S - 1.07, F[0] + 1.25), (S - 0.83, F[0] + 1.25),
             (S - 0.83, F[0] + 1.29), (S - 1.07, F[0] + 1.29)],
            stone, caps=True,
        )
    # Cantilevered west terraces inside the portal (alternating halves in front of office wall)
    for f in range(1, floors):
        if f % 2 == 1:
            va, vb = 4.20, 10.00
        else:
            va, vb = 7.60, 12.50
        deck.extrude_x(
            21.42, x0,
            [(S + va, F[f] - 0.18), (S + vb, F[f] - 0.18),
             (S + vb, F[f] + 0.12), (S + va, F[f] + 0.12)],
            stone, caps=True,
        )
    finish_obj(deck, f"COLLIDE_{bid}_DECK", 8000)

    # =====================================================================
    # GROUND probes (top faces only, never a bottom face as an upward probe)
    # =====================================================================
    def up_q(am: ArchMesh, xa: float, xb: float, ya: float, yb: float, z: float, mat) -> None:
        am.quad((xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z), mat)

    gh = ArchMesh(f"GROUND_{bid}_HALL", ())
    for f in range(floors):
        z = F[f]
        if f == 0:
            cuts = [(xp - 0.47, xp + 0.47) for xp in col_xs if xp < 68.0]
            cur = x0
            for (ca, cb) in cuts:
                if ca - cur > 0.02:
                    up_q(gh, cur, ca, S - 1.32, S - 0.48, z, tile)
                cur = cb
            if 68.40 - cur > 0.02:
                up_q(gh, cur, 68.40, S - 1.32, S - 0.48, z, tile)
            up_q(gh, x0, 68.40, S - 0.48, S + 4.09, z, tile)
            up_q(gh, 68.40, x1, S + 0.50, S + 4.09, z, tile)
            up_q(gh, 19.80, x0, S + 1.00, S + 3.80, z, tile)
        else:
            up_q(gh, x0, 68.40, S - 1.32, S + 4.09, z, tile)
            up_q(gh, 68.40, x1, S + 0.50, S + 4.09, z, tile)
    finish_obj(gh, f"GROUND_{bid}_HALL", 2000)

    grw = ArchMesh(f"GROUND_{bid}_RAMP_W", ())
    grw.quad((14.76, S + 1.00, 0.0), (19.80, S + 1.00, 0.420), (19.80, S + 3.80, 0.420), (14.76, S + 3.80, 0.0), stone)
    finish_obj(grw, f"GROUND_{bid}_RAMP_W", 50)

    gre = ArchMesh(f"GROUND_{bid}_RAMP_E", ())
    gre.quad((70.0, S + 1.00, 0.420), (72.50, S + 1.00, 0.020), (72.50, S + 3.50, 0.020), (70.0, S + 3.50, 0.420), stone)
    finish_obj(gre, f"GROUND_{bid}_RAMP_E", 50)

    gsteps = ArchMesh(f"GROUND_{bid}_STEPS", ())
    up_q(gsteps, 31.00, 34.20, S - 3.37, S - 2.37, 0.0, stone)
    for k in range(1, 4):
        v0 = -2.37 + 0.35 * (k - 1)
        up_q(gsteps, 31.00, 34.20, S + v0, S + v0 + 0.35, 0.140 * k, stone)
    finish_obj(gsteps, f"GROUND_{bid}_STEPS", 200)

    for (xl, xr, c, rw, tag, _ml, _mr) in well_defs:
        gst = ArchMesh(f"GROUND_{bid}_STAIR_{tag}", ())
        for f in range(floors):
            up_q(gst, xl, xr, S + 4.09, S + 6.50, F[f], stone)
        for f in range(floors - 1):
            up_q(gst, xl, xr, S + 10.10, S + 13.20, F[f] + half_rise, stone)
            for k in range(1, 13):
                # left flight: climbs north from v=6.50
                yl0 = S + 6.50 + (k - 1) * tread
                up_q(gst, xl, xl + rw, yl0, yl0 + tread, F[f] + k * rise, stone)
                # right flight: climbs south from v=10.10 back to v=6.50
                yr0 = S + 10.10 - k * tread
                up_q(gst, c + 0.10, c + 0.10 + rw, yr0, yr0 + tread, F[f] + half_rise + k * rise, stone)
        finish_obj(gst, f"GROUND_{bid}_STAIR_{tag}", 3000)

    # =====================================================================
    # COLLIDE_PROXY_<bid>_INFILL / _STAIR — hidden segmented collision seals
    # =====================================================================
    infill = ArchMesh(f"COLLIDE_PROXY_{bid}_INFILL", ())
    # back-wall room seals v=4.14..4.64 (seals closed wood door leaves & room backing; stair mouths stay open)
    for (xa, xb) in ((x0, 30.40), (34.80, 64.80), (68.40, x1)):
        infill.proxy_box((xa, S + 4.14, 0.0), (xb, S + 4.64, roof_z), ci)
    # north wall band (seals window openings) & west wall band (seals office windows)
    infill.proxy_box((x0, S + 13.20, 0.0), (x1, y1, roof_z), ci)
    infill.proxy_box((x0, S + 4.09, 0.0), (x0 + 0.30, y1, roof_z), ci)
    # upper gallery south edge glass guards (segmented per storey)
    for f in range(1, floors):
        infill.proxy_box((24.10, S - 1.00, F[f]), (68.40, S - 0.90, F[f] + 1.15), ci)
    # east passage upper guard: 1F/2F stay fully open to the continuous 2F east bridge
    # (X=70.00, v=1.00..3.50, Z=4.270); only 3F-5F keep the permanent 1.15 m glass rail.
    infill.proxy_box((69.70, S + 1.00, F[2]), (69.84, S + 3.50, F[-1] + 1.15), ci)
    # west corridor end upper guard
    infill.proxy_box((24.00, S + 0.94, F[1]), (24.12, S + 4.09, F[-1] + 1.15), ci)
    finish_obj(infill, f"COLLIDE_PROXY_{bid}_INFILL", 2000)

    stair_proxy = ArchMesh(f"COLLIDE_PROXY_{bid}_STAIR", ())
    for (xl, xr, c, rw, tag, _ml, _mr) in well_defs:
        # 1F under-right-run entry guard and 5F left-run dead-end guard, per well per edge
        stair_proxy.proxy_box((c + 0.10, S + 6.40, F[0]), (xr, S + 6.50, F[1]), ci)
        stair_proxy.proxy_box((xl, S + 6.40, F[4]), (c - 0.10, S + 6.50, F[4] + 1.10), ci)
    finish_obj(stair_proxy, f"COLLIDE_PROXY_{bid}_STAIR", 500)

    # =====================================================================
    # Instanced masters: windows, doors, flights, rails, signs, portal, props
    # =====================================================================
    # West wall horizontal office windows (v 6.00..9.60, Z F+1.15..2.55)
    for f in range(floors):
        place("WIN_R2_W", None, (x0, S + 7.80, F[f] + 1.15), -math.pi * 0.5)
    # Office south slot windows + wooden doors
    for f in range(floors):
        place("WIN_R2_SLOT", None, (25.55, S + 4.09, F[f] + 1.45), 0.0)
        place("DOOR_R2_WOOD", None, (27.20, S + 4.09, F[f]), 0.0)
    # Four classrooms: door + south/north windows
    for a in class_a:
        for f in range(floors):
            place("DOOR_R2_WOOD", None, (a + 0.95, S + 4.09, F[f]), 0.0)
            place("WIN_R2_S", None, (a + 4.40, S + 4.09, F[f] + 0.95), 0.0)
            place("WIN_R2_N", None, (a + 3.75, y1, F[f] + 0.95), math.pi)
    # East toilet blue doors
    for f in range(floors):
        place("DOOR_R2_BLUE", None, (69.10, S + 4.09, F[f]), 0.0)
    # Stair half-landing three-pane north windows
    for (_xl, _xr, c, _rw, _tag, _ml, _mr) in well_defs:
        for f in range(floors - 1):
            place("STAIR_R2_NORTH_WIN", None, (c, y1, F[f] + 2.825), math.pi)
    # Dogleg flights: 4 intervals per well, left north-bound + right south-bound
    for (xl, _xr, c, _rw, tag, mk_l, mk_r) in well_defs:
        for f in range(floors - 1):
            place(mk_l, None, (xl, S + 6.50, F[f]), 0.0)
            place(mk_r, None, (c + 0.10, S + 10.10, F[f]), 0.0)
    # Stair-mouth round plaques, floor signs & exit signs
    for (x_plaque, x_outer) in ((34.70, 30.50), (68.30, 64.90)):
        for f in range(floors):
            place("STAIR_R2_PLAQUE", None, (x_plaque, S + 4.09 - 0.0225, F[f] + 2.45), 0.0)
            place("STAIR_R2_FLOOR_SIGN", None, (x_outer, S + 4.09 - 0.004, F[f] + 2.05), 0.0)
            place("STAIR_R2_EXIT_SIGN", None, (x_outer, S + 4.09 - 0.004, F[f] + 2.72), 0.0)
    # West portal slit windows, ochre liners, rafters
    for f in range(1, floors):
        place("PORTAL_SLIT_LONG", None, (22.078, S - 1.57, F[f] + 1.25), 0.0)
        place("PORTAL_SLIT_SHORT", None, (23.102, S - 1.57, F[f] + 1.25), 0.0)
    cheek_h = pf_h - 1.29 - F[0]
    place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (px0 + 0.10, S + 0.80, F[0]), 0.0)
    place("PORTAL_LINER", f"3.50x0.14x{cheek_h:.2f}", (px0 + 0.10, S + 12.56, F[0]), 0.0)
    place("PORTAL_LINER", "3.50x11.62x0.14", (px0 + 0.10, S + 0.94, pf_h - 1.29), 0.0)
    r_y0, r_L, r_zc = S + 0.94, 11.62, pf_h - 1.29 - 0.16
    for k in range(5):
        xk = px0 + 0.38 + 0.64 * k
        place("PORTAL_RAFTER", f"{r_L:.2f}", (xk, r_y0, r_zc), 0.0)
        place("PORTAL_RAFTER_CAP", None, (xk, r_y0 - 0.012, r_zc), 0.0)
        place("PORTAL_RAFTER_CAP", None, (xk, r_y0 + r_L + 0.012, r_zc), 0.0)
    # South gallery glass rails between columns on 2F-5F
    rail_bays = [
        (24.10, 26.98), (27.42, 30.18), (30.62, 34.58), (35.02, 42.08),
        (42.52, 49.58), (50.02, 57.08), (57.52, 64.08), (64.52, 68.40),
    ]
    for f in range(1, floors):
        for (xa, xb) in rail_bays:
            place("RAIL_R2_UNIT", None, (xa, S - 0.95, F[f]), 0.0, scale=(xb - xa, 1.0, 1.0))
        # west corridor end open edge (v 0.94..4.09)
        place("RAIL_R2_UNIT", None, (24.06, S + 0.94, F[f]), math.pi * 0.5, scale=(3.15, 1.0, 1.0))
        # east passage edge: 2F is the open bridge connection; 3F-5F keep the glass rail
        if f >= 2:
            place("RAIL_R2_UNIT", None, (69.80, S + 1.00, F[f]), math.pi * 0.5, scale=(2.50, 1.0, 1.0))
        # west terrace balustrades (glass panel + top/shoe rails)
        if f % 2 == 1:
            va, vb = 4.20, 10.00
        else:
            va, vb = 7.60, 12.50
        place("RAIL_R2_UNIT", None, (21.50, S + va, F[f] + 0.12), math.pi * 0.5, scale=(vb - va, 1.0, 1.0))
    # Planters on 1F low walls and upper galleries
    for (xa, xb) in low_bays:
        L = xb - xa
        if L >= 6.0:
            for q in (0.30, 0.70):
                place("CORRIDOR_PLANTER", None, (xa + L * q, S - 0.95, F[0] + 1.29), 0.0)
        else:
            place("CORRIDOR_PLANTER", None, (0.5 * (xa + xb), S - 0.95, F[0] + 1.29), 0.0)
    for f in range(1, floors):
        for (xa, xb) in rail_bays:
            place("CORRIDOR_PLANTER", None, (0.5 * (xa + xb), S - 0.95 + 0.20, F[f]), 0.0)
    # Downspouts, wall AC condensers (aligned to F), rooftop louver units
    pipe_L = f"{(roof_z + 0.10) - 0.45:.2f}"
    for xd in (29.0, 47.0, 63.5):
        place("DOWNSPOUT", pipe_L, (xd, y1 + 0.0825, 0.45), 0.0)
    for f in (1, 2, 3):
        for xa_ac in (26.2, 67.6):
            place("AC_WALL_UNIT", None, (xa_ac, y1 + 0.23, F[f] + 0.58), math.pi)
    for xl_ac in (40.5, 47.0, 53.5, 60.0):
        place("AC_LOUVER_UNIT", None, (xl_ac, S + 8.50, roof_z + 0.05), 0.0)

    # =====================================================================
    # DECOR_<bid>_SIGN — official 3D cobalt building name (E1 centre Z = 19.370)
    # =====================================================================
    sign_text = VERTICAL_SIGN_TEXT.get(cfg.get("verticalSign") or "")
    if sign_text:
        sign_am = ArchMesh(f"DECOR_{bid}_SIGN", ())
        _build_3d_vertical_sign(
            sign_am, sign_text, "-Y", x0 - pf_d + 0.92, S - 0.25, pf_h - 1.55, 1.05, 1.22, mats, col
        )
        finish_obj(sign_am, f"DECOR_{bid}_SIGN", 20000)

    # =====================================================================
    # DECOR_<bid>_COLUMN_PLAQUE — left column south face black/gold vertical plaque
    # centre (30.40, S - 1.19, 2.02), board 0.32 x 2.00.
    # 2# 麓学楼 & 4# 麓思楼: 「於斯悟道」 (col_plaque_24 / b5_column_plaque.png);
    # 3# 麓问楼 & 5# 麓辨楼: 「盛世肇贤著」 (col_plaque / b4_column_plaque.png).
    # =====================================================================
    plaque_mat = mats["col_plaque_24"] if bid in ("B5_TEACHING", "B3_TEACHING") else mats["col_plaque"]
    plaque = ArchMesh(f"DECOR_{bid}_COLUMN_PLAQUE", (mats["couplet_black"], plaque_mat))
    # thin black backing board (0.32 x 2.00, centre 30.40 / S-1.19 / 2.02)
    plaque.extrude_x(
        30.40 - 0.16, 30.40 + 0.16,
        [(S - 1.195, 1.02), (S - 1.170, 1.02), (S - 1.170, 3.02), (S - 1.195, 3.02)],
        mats["couplet_black"], caps=True,
    )
    # gold vertical lettering texture (96 x 600 px, one quad)
    yb = S - 1.197
    plaque.quad(
        (30.40 - 0.16, yb, 1.02), (30.40 + 0.16, yb, 1.02),
        (30.40 + 0.16, yb, 3.02), (30.40 - 0.16, yb, 3.02),
        plaque_mat, uv=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    finish_obj(plaque, f"DECOR_{bid}_COLUMN_PLAQUE", 200)

    finish_obj(shell, f"COLLIDE_{bid}_SHELL", 30000)
    return objects
