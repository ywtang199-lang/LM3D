"""Run with python -B tests/verify_v4_west.py, no Blender or game assets needed."""
import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blender.generators.v4_west import PLAYER_HEIGHT, check_route, compile_slice, read_inputs


def intersects(a, b):
    return all(min(hi, other_hi) > max(lo, other_lo)
               for lo, hi, other_lo, other_hi in zip(*a, *b))


class WestStair(unittest.TestCase):
    def setUp(self):
        self.building, self.design = read_inputs()
        self.base = self.compile()

    def compile(self, **changes):
        return compile_slice(self.building, self.design, **changes)

    def test_clearances(self):
        for change in ({}, {"storey": 4.1}, {"depth": 15.2}, {"well_width": 6.2}):
            with self.subTest(change=change):
                p = self.compile(**change)
                boxes = p["solids"]
                for (a, x), (b, y) in itertools.combinations(boxes.items(), 2):
                    self.assertFalse(intersects(x, y), (a, b))
                for key, opening in p["openings"].items():
                    for name, box in boxes.items():
                        self.assertFalse(intersects(opening["bounds"], box), (key, name))
                for key, (x, y, u, v, z) in p["surfaces"].items():
                    for name, box in boxes.items():
                        self.assertFalse(intersects([[x, y, z], [u, v, z+PLAYER_HEIGHT]], box),
                                         (key, name))
                x, y, u, v = p["upperSlabVoid"]
                z = p["levels"][2]
                for name, box in boxes.items():
                    self.assertFalse(intersects([[x, y, z-p["slabThickness"]], [u, v, z]], box), name)
                for level in ("F1", "F2"):
                    pier = boxes[level+".north.eastPier"]
                    self.assertEqual(pier[1][0], boxes[level+".eastWall"][1][0])
                    self.assertEqual(pier[0][1], boxes[level+".eastWall"][1][1])
                    west = boxes[level+".rearWindow.westPier"]
                    self.assertAlmostEqual(pier[1][0]-pier[0][0], west[1][0]-west[0][0])
                    lo, hi = p["openings"][level+".door"]["bounds"]
                    self.assertEqual(p["surfaces"][level+".door.threshold"],
                                     [*lo[:2], *hi[:2], lo[2]])
                    self.assertEqual(boxes[level+".door.lintel"][0][2], hi[2])

    def test_route(self):
        p = self.base
        route = p["roundTrip"]
        self.assertEqual(route, route[::-1])
        self.assertEqual(route[0], "outside")
        self.assertEqual(route[len(route)//2], "F2.room")
        self.assertLess(route.index("F1.room"), route.index("well.turn"))
        self.assertEqual(set(route), set(p["surfaces"]))
        self.assertEqual(p["clearRun"], 2.741)
        p["surfaces"]["F2.door.threshold"][1] += 0.01
        with self.assertRaisesRegex(ValueError, "F2.hall / F2.door.threshold"):
            check_route(p)

    def test_storey(self):
        p = self.compile(storey=self.building["floorHeight"]+0.2)
        for group, key, index, delta in (
            ("surfaces", "well.turn", 4, 0.1), ("surfaces", "F2.room", 4, 0.2),
            ("surfaces", "well.back.06", 4, 0.15)):
            self.assertAlmostEqual(p[group][key][index]-self.base[group][key][index], delta)
        self.assertEqual(p["railBaselines"]["back.east"][1][2], p["levels"][2])
        self.assertEqual(p["solids"]["F2.slab.room"][1][2], p["levels"][2])
        self.assertEqual(p["openings"]["F1.door"], self.base["openings"]["F1.door"])

    def test_depth(self):
        p = self.compile(depth=self.building["size"][1]+0.4)
        self.assertEqual(p["south"], self.base["south"])
        self.assertEqual(p["railBaselines"], self.base["railBaselines"])
        for key in ("well.turn", "F1.room", "F2.room"):
            self.assertAlmostEqual(p["surfaces"][key][3]-self.base["surfaces"][key][3], 0.4)
        for key in ("well.turnWindow", "F1.rearWindow", "F2.rearWindow"):
            self.assertEqual(p["openings"][key]["bounds"][0][1], p["upperSlabVoid"][3])

    def test_widen(self):
        p = self.compile(well_width=6.2)
        self.assertAlmostEqual(p["clearRun"]-self.base["clearRun"], 0.1)
        for level in ("F1", "F2"):
            self.assertEqual(p["solids"][level+".eastWall"], self.base["solids"][level+".eastWall"])
            self.assertAlmostEqual(p["openings"][level+".door"]["anchor"][0] -
                                   self.base["openings"][level+".door"]["anchor"][0], 0.2)
        self.assertEqual(p["railBaselines"]["F2.guard"][1], p["railBaselines"]["back.west"][1])
        self.assertEqual(p["railBaselines"]["F1.guard"][0], p["railBaselines"]["out.east"][0])
        with self.assertRaisesRegex(ValueError, r"F1.door / F1.hallWindow: clearance -0\.150"):
            self.compile(well_width=6.6)
        self.assertEqual(self.compile(), self.base)

    def test_invalid_details(self):
        for spec, key, value, message in (
            (self.design["well"]["turnWindow"], "sill", -0.5, "well.turnWindow"),
            (self.design["room"]["door"], "sill", 0.5, "flush threshold"),
            (self.design["well"], "tread", 0.05, "controller substep"),
        ):
            original = spec.copy()
            spec[key] = value
            with self.assertRaisesRegex(ValueError, message):
                self.compile()
            spec.clear()
            spec.update(original)

    def test_impossible_dimensions(self):
        for changes, message in (({"depth": 11.5}, "well.turn"), ({"storey": 6}, "drop"),
                                 ({"well_width": 1.8}, "wallRail"), ({"depth": float("nan")}, "well.turn")):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, message):
                self.compile(**changes)
        self.design["room"]["door"]["width"] = 0.7
        with self.assertRaisesRegex(ValueError, "room.door / player width"):
            self.compile()


if __name__ == "__main__":
    unittest.main(verbosity=2)
