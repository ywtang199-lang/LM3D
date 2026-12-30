"""Compute the two-storey 5# west stair sample in Blender metres, without bpy.

XY surfaces are [west, south, east, north, top]. Boxes use two XYZ corners.
IDs are local to the building. Door thresholds alone bridge the room walls.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data/v4/west-stair.json"
BUILDINGS = ROOT / "data/buildings.json"
# Mirror the current fpsController ellipsoid and downward stair snap, in metres.
PLAYER_WIDTH, PLAYER_HEIGHT, MAX_DROP = 0.72, 1.72, 0.24


def read_inputs(wing=None):
    design = json.loads(SAMPLE.read_text(encoding="utf-8"))
    if wing is not None:
        if wing not in {f"B{i}_TEACHING" for i in range(2, 6)}:
            raise ValueError(f"Unknown west stair wing: {wing}")
        design["building"] = wing
    buildings = json.loads(BUILDINGS.read_text(encoding="utf-8"))["buildings"]
    building, = [b for b in buildings if b["id"] == design["building"]]
    return building, design


def _gap(left, right, distance):
    if not math.isfinite(distance) or distance <= 1e-8:
        raise ValueError(f"{left} / {right}: clearance {distance:.3f} m, must be positive")


def _point(*coords):
    return [round(v, 6) for v in coords]


def check_route(plan):
    """Require a shared edge wide enough to cross, including on the way down."""
    path = plan["roundTrip"]
    for a, b in zip(path, path[1:]):
        p, q = (plan["surfaces"][key] for key in (a, b))
        dx, dy = (min(p[i+2], q[i+2]) - max(p[i], q[i]) for i in (0, 1))
        if min(dx, dy) != 0 or max(dx, dy) <= PLAYER_WIDTH:
            raise ValueError(f"{a} / {b}: no walkable edge ({dx:.3f}, {dy:.3f})")
        if p[4] - q[4] > MAX_DROP + 1e-6:
            raise ValueError(f"{a} / {b}: drop {p[4]-q[4]:.3f} m exceeds {MAX_DROP}")


def compile_slice(building, design, *, depth=None, storey=None, well_width=None):
    """Overrides are independent what-ifs. Keep the original south and west datums."""
    if (building["id"] != design["building"] or building["rotationDeg"] != 0
            or building["floors"] < 2):
        raise ValueError("Expected the unrotated teaching wing with at least two floors")
    cx, cy, grade = building["center"]
    length, original_depth, _ = building["size"]
    west, south = cx - length / 2, cy - original_depth / 2
    entry, hall, well, room = (design[k] for k in ("entry", "hall", "well", "room"))
    depth = original_depth if depth is None else depth
    storey = building["floorHeight"] if storey is None else storey
    width = well["width"] if well_width is None else well_width
    for key, steps in (("entry", entry["steps"]), ("well", well["stepsPerFlight"])):
        if type(steps) is not int or steps < 1:
            raise ValueError(f"{key}: expected a positive integer step count")

    lower = grade + design["floorLift"]
    middle, upper = lower + storey / 2, lower + storey
    side, wall, slab = well["sideWall"], hall["wall"], design["slabThickness"]
    xl = west + well["westOffset"]
    xr, center = xl + width, xl + width / 2
    room_w, bay_e = xr + side, west + room["eastOffset"]
    room_e = bay_e - side / 2  # Partition centred on the next bay boundary.
    front, rear = south + hall["north"], south + depth - wall
    start = front + well["landing"]
    count, tread = well["stepsPerFlight"], well["tread"]
    turn = start + count * tread
    run = (width - well["gap"]) / 2
    offset = well["handrailOffset"]
    clear = run - 2 * offset - well["wallRadius"] - well["innerRadius"]
    for name, value in (("entry rise", lower-grade), ("storey", storey-slab),
                        ("slab", slab), ("side wall", side), ("hall wall", wall),
                        ("stair gap", well["gap"]), ("tread", tread), ("entry tread", entry["tread"]),
                        ("rail offset", offset), ("wall radius", well["wallRadius"]),
                        ("inner radius", well["innerRadius"]), ("landing", well["landing"]),
                        ("west setback", xl-side-west), ("east setback", west+length-bay_e)):
        _gap(name, "minimum", value)
    _gap("well.turn", "north.wall", rear-turn-PLAYER_WIDTH)
    _gap("well.wallRail", "well.innerRail", clear-PLAYER_WIDTH)
    _gap("well.landing", "player", well["landing"]-PLAYER_WIDTH)
    _gap("hall", "player", hall["north"]-hall["clearSouth"]-PLAYER_WIDTH)
    _gap("room.door", "player width", room["door"]["width"]-PLAYER_WIDTH)
    _gap("room.door", "player height", room["door"]["height"]-PLAYER_HEIGHT)
    if "sill" in room["door"]:
        raise ValueError("room.door: expected a flush threshold without sill")
    _gap("well.turnWindow", "well.turn", well["turnWindow"]["sill"])
    for key in ("entry", "well"):
        if design[key]["tread"] < 0.14:  # fpsController MAX_HORIZONTAL_SUBSTEP
            raise ValueError(f"{key}.tread: shorter than one controller substep")
    _gap("well.east", "room.east", room_e-room_w)

    surfaces, solids, openings, rails = {}, {}, {}, {}

    def floor(key, x0, y0, x1, y1, z):
        _gap(key, "width", x1-x0)
        _gap(key, "depth", y1-y0)
        surface = _point(x0, y0, x1, y1, z)
        if surface[0] >= surface[2] or surface[1] >= surface[3]:
            raise ValueError(f"{key}: degenerate surface after rounding")
        surfaces[key] = surface
        return key

    def box(key, x0, y0, z0, x1, y1, z1):
        lo, hi = _point(x0, y0, z0), _point(x1, y1, z1)
        if any(a >= b for a, b in zip(lo, hi)):
            raise ValueError(f"{key}: invalid box {lo} to {hi}")
        solids[key] = [lo, hi]

    def facade(key, x0, x1, y, base, top, holes):
        """Cut a wall into solid spans. Every opening has a matching world anchor."""
        cursor, previous = x0, key + ".west"
        for name, a, spec in holes:
            b = a + spec["width"]
            bottom = base + spec.get("sill", 0)
            head = bottom + spec["height"]
            _gap(previous, name, a-cursor)
            _gap(name, "width", b-a)
            _gap(name, "height", head-bottom)
            _gap(name, key + ".ceiling", top-head)
            box(name+".westPier", cursor, y, base, a, y+wall, top)
            box(name+".lintel", a, y, head, b, y+wall, top)
            if "sill" in spec:
                box(name+".under", a, y, base, b, y+wall, bottom)
            else:
                floor(name+".threshold", a, y, b, y+wall, base)
            openings[name] = {
                "bounds": [_point(a, y, bottom), _point(b, y+wall, head)],
                "anchor": _point((a+b)/2, y+wall/2, bottom),
                "normal": [0, -1 if y == front else 1, 0],
            }
            cursor, previous = b, name
        _gap(previous, key+".east", x1-cursor)
        box(key+".eastPier", cursor, y, base, x1, y+wall, top)

    # The clear corridor starts behind the existing southern column bases.
    hall_s = south + hall["clearSouth"]
    ex, ey = west + entry["westOffset"], south + entry["topOffset"]
    ex1 = ex + entry["width"]
    bottom = ey - entry["steps"] * entry["tread"]
    if ex < xl-side or ex1 > bay_e:
        raise ValueError("entry / corridor: top step outside the sample")
    route = [floor("outside", ex, bottom-entry["apron"], ex1, bottom, grade)]
    for i in range(entry["steps"]):
        y = bottom + i * entry["tread"]
        route.append(floor(f"entry.{i+1}", ex, y, ex1, y+entry["tread"],
                           grade + (i+1) * design["floorLift"] / entry["steps"]))
    route.append(floor("porch", ex, ey, ex1, hall_s, lower))

    door, front_win, rear_win = room["door"], room["hallWindow"], room["rearWindow"]
    for level, z in (("F1", lower), ("F2", upper)):
        ceiling = z + storey - slab
        floor(level+".hall", xl-side, hall_s, bay_e, front, z)
        floor(level+".landing", xl, front, xr, start, z)
        floor(level+".room", room_w, front+wall, room_e, rear, z)
        box(level+".westWall", xl-side, front, z, xl, rear, ceiling)
        box(level+".divider", xr, front, z, room_w, rear, ceiling)
        box(level+".eastWall", room_e, front, z, bay_e, rear, ceiling)
        facade(level+".front", room_w, room_e, front, z, ceiling, [
            (level+".door", room_w + door["fromWest"], door),
            (level+".hallWindow", bay_e-front_win["fromEast"]-front_win["width"], front_win),
        ])
        facade(level+".north", room_w, bay_e, rear, z, ceiling, [
            (level+".rearWindow", (room_w+bay_e-rear_win["width"])/2, rear_win),
        ])

    # The stairwell has no intervening slab at the half-height window.
    turn_win = well["turnWindow"]
    facade("well.north", xl-side, room_w, rear, lower, upper+storey-slab, [
        ("well.turnWindow", center-turn_win["width"]/2,
         {**turn_win, "sill": storey/2 + turn_win["sill"]}),
    ])
    floor("well.turn", xl, turn, xr, rear, middle)
    route.extend(["F1.hall", "F1.door.threshold", "F1.room", "F1.door.threshold",
                  "F1.hall", "F1.landing"])
    for name, x, y, z, direction in (("out", xl, start, lower, 1),
                                      ("back", xr-run, turn, middle, -1)):
        if direction < 0:
            route.append("well.turn")
        for i in range(count):
            y0 = y + direction * i * tread
            y1 = y0 + direction * tread
            route.append(floor(f"well.{name}.{i+1:02}", x, min(y0,y1), x+run,
                               max(y0,y1), z+(i+1)*storey/(2*count)))
        for edge, rx in (("west", x+offset), ("east", x+run-offset)):
            # Baselines for sloped rail profiles. Do not fill down to ground.
            rails[f"{name}.{edge}"] = [_point(rx, y, z), _point(rx, y1, z+storey/2)]
    route.extend(["F2.landing", "F2.hall", "F2.door.threshold", "F2.room"])
    # The upper deck wraps around the stair void. Include wall bearings between
    # the storeys, but never lay a full-width slab across the two flights.
    box("F2.slab.hall", xl-side, hall_s, upper-slab, bay_e, front, upper)
    box("F2.slab.landing", xl, front, upper-slab, xr, start, upper)
    box("F2.slab.west", xl-side, front, upper-slab, xl, rear, upper)
    box("F2.slab.room", xr, front, upper-slab, bay_e, rear, upper)
    box("F2.slab.north", room_w, rear, upper-slab, bay_e, rear+wall, upper)
    # Close only the unused half of each landing at the open end of the well.
    rails["F1.guard"] = [_point(xl+run-offset, start, lower), _point(xr, start, lower)]
    rails["F2.guard"] = [_point(xl, start, upper), _point(xr-run+offset, start, upper)]
    plan = {
        "building": building["id"], "south": round(south, 6),
        "levels": _point(lower, middle, upper), "clearRun": round(clear, 6),
        "slabThickness": slab, "upperSlabVoid": _point(xl, start, xr, rear),
        "surfaces": surfaces, "solids": solids, "openings": openings,
        "railBaselines": rails, "roundTrip": route + route[-2::-1],
    }
    # Reject non-finite dimensions even when called as a library from Blender.
    json.dumps(plan, allow_nan=False)
    check_route(plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("depth", "storey", "well-width"):
        parser.add_argument("--"+option, type=float)
    args = parser.parse_args()
    try:
        result = compile_slice(*read_inputs(), **vars(args))
    except (KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
