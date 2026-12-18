"""Phase 1: Build pure campus blockout from data/*.json, save .blend, render verification views."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))

from generators.common import MeshBuilder, clear_scene, get_or_create_collection, scene_triangle_count
from generators.materials import create_blockout_materials

DATA_DIR = ROOT / "data"
SCENES_DIR = ROOT / "blender" / "scenes"
SHOTS_DIR = ROOT / "screenshots"
SCENES_DIR.mkdir(parents=True, exist_ok=True)
SHOTS_DIR.mkdir(parents=True, exist_ok=True)


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_preview_lighting() -> None:
    sun_data = bpy.data.lights.new("Sun", type="SUN")
    sun_data.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.location = (-60, -80, 110)
    look_at(sun, (10, 0, 0))

    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.82, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.85


def render_view(name: str, pos: tuple[float, float, float], target: tuple[float, float, float], lens: float = 28.0) -> None:
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_end = 900.0
    cam = bpy.data.objects.new(name, cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector(pos)
    look_at(cam, target)
    scene.camera = cam
    scene.render.filepath = str(SHOTS_DIR / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


def main() -> None:
    clear_scene()
    layout = json.loads((DATA_DIR / "campus-layout.json").read_text(encoding="utf-8"))
    buildings = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))

    col = get_or_create_collection("Blockout")
    mats = create_blockout_materials()
    mat_list = list(mats.values())
    mb = MeshBuilder("CAMPUS_BLOCKOUT", col, mat_list)

    fence = layout["meta"]["worldBounds"]["fence"]
    mb.add_box_bounds(fence["minX"] - 20, fence["maxX"] + 20, fence["minY"] - 20, fence["maxY"] + 20, -0.3, 0.0, mats["ground"], 20.0)

    # Roads
    for r in layout["roads"]:
        x0, y0, x1, y1 = r["rect"]
        mb.add_box_bounds(x0, x1, y0, y1, -0.02, 0.04, mats["road"], 12.0)

    # Track & pitch
    tr = layout["sports"]["trackOval"]
    cx, cy = tr["center"]
    s_len = tr["straightLength"]
    pw = tr["pitchWidth"]
    r_out = tr["innerRadius"] + tr["trackWidth"]
    mb.add_box((cx, cy, 0.03), (r_out * 2, s_len + r_out * 2 * 0.85, 0.06), mats["track"], 10.0)
    mb.add_box((cx, cy, 0.06), (pw, s_len, 0.08), mats["turf"], 10.0)

    # Grandstand
    gs = layout["sports"]["grandstand"]
    mb.add_box((gs["center"][0], gs["center"][1], 3.8), (gs["podiumSize"][0], gs["podiumSize"][1] + 28, 7.6), mats["canopy"], 8.0)

    # Basketball strip
    bb = layout["sports"]["basketballStrip"]
    for grp in bb["groups"]:
        y0, y1 = grp["yRange"]
        mb.add_box_bounds(bb["centerX"] - bb["width"] * 0.5, bb["centerX"] + bb["width"] * 0.5, y0, y1, 0.0, 0.07, mats["court"], 8.0)

    # Pond
    pond = layout["landmarks"]["reflectingPond"]
    mb.add_box((pond["center"][0], pond["center"][1], 0.05), (pond["size"][0], pond["size"][1], 0.1), mats["pond"], 6.0)

    # Buildings
    for b in buildings["buildings"]:
        bcx, bcy, bcz = b["center"]
        bw, bd, _ = b["size"]
        bh = int(b["floors"]) * float(b.get("floorHeight", 3.85))
        m_key = "hall" if b["type"] in ("folded_roof_hall", "hall_block") else "building"
        mb.add_box((bcx, bcy, bcz + bh * 0.5), (bw, bd, bh), mats[m_key], 8.0)
        if b.get("glassCubeWest", {}).get("enabled"):
            mb.add_box((bcx - bw * 0.5 + 2.5, bcy - bd * 0.2, 8.0), (10.5, 11.2, 16.0), mats["landmark"], 6.0)

    mb.build()
    setup_preview_lighting()

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    blend_path = SCENES_DIR / "campus_blockout.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    render_view("blockout_aerial", (-120.0, -140.0, 96.0), (4.0, -2.0, 4.0), lens=26.0)
    render_view("blockout_ground_gate", (2.0, -82.0, 1.8), (18.0, -35.0, 6.0), lens=24.0)
    render_view("blockout_topdown", (-2.0, 0.0, 265.0), (-2.0, 0.1, 0.0), lens=28.0)

    print(f"BLOCKOUT COMPLETE | tris={scene_triangle_count()} | saved={blend_path}")


if __name__ == "__main__":
    main()
