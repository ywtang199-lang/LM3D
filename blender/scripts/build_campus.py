"""Phase 2 & 3: Build full parameterized campus scene, save .blend, export GLB, render verification previews."""
from __future__ import annotations

import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))

from generators.common import clear_scene, get_or_create_collection, link_object, scene_triangle_count
from generators.materials import create_material_library
from generators.buildings import build_dorm_building, build_folded_roof_hall, build_hall_block, build_teaching_building
from generators.sports import build_sports_zone
from generators.environment import build_environment
from generators.interiors import build_interiors

DATA_DIR = ROOT / "data"
SCENES_DIR = ROOT / "blender" / "scenes"
MODELS_DIR = ROOT / "assets" / "models"
SHOTS_DIR = ROOT / "screenshots"
SCENES_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
SHOTS_DIR.mkdir(parents=True, exist_ok=True)


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_preview_lighting() -> None:
    col = get_or_create_collection("PreviewLighting")
    sun_data = bpy.data.lights.new("Sun_Main", type="SUN")
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.95, 0.86)
    sun = bpy.data.objects.new("Sun_Main", sun_data)
    link_object(sun, col)
    sun.location = (-85.0, -95.0, 120.0)
    look_at(sun, (10.0, 0.0, 0.0))

    world = bpy.data.worlds.new("CampusSky")
    bpy.context.scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.64, 0.78, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.9


def render_view(name: str, pos: tuple[float, float, float], target: tuple[float, float, float], lens: float = 26.0) -> None:
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.2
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
    skip_render = "--no-render" in sys.argv
    clear_scene()

    layout = json.loads((DATA_DIR / "campus-layout.json").read_text(encoding="utf-8"))
    buildings_cfg = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))
    interiors_cfg = json.loads((DATA_DIR / "interiors.json").read_text(encoding="utf-8"))
    defaults = buildings_cfg["defaults"]

    mats = create_material_library()
    col_bld = get_or_create_collection("Buildings")
    col_spt = get_or_create_collection("Sports")
    col_env = get_or_create_collection("Environment")
    col_int = get_or_create_collection("Interiors")
    col_meta = get_or_create_collection("Meta")

    # 1. Environment (ground, roads, pond, pergolas, gate, back gate, trees, skyline)
    build_environment(layout, mats, col_env)

    # 2. Sports zone (track, football pitch, rostrum canopy, flagpoles, basketball courts)
    build_sports_zone(layout, mats, col_spt)

    # 3. Parameterized buildings
    for b in buildings_cfg["buildings"]:
        btype = b["type"]
        if btype in ("teaching_wing", "landmark_teaching"):
            build_teaching_building(b, defaults, mats, col_bld)
        elif btype == "dormitory":
            build_dorm_building(b, defaults, mats, col_bld)
        elif btype == "folded_roof_hall":
            build_folded_roof_hall(b, mats, col_bld)
        elif btype == "hall_block":
            build_hall_block(b, mats, col_bld)

    # 4. Walkable photo-accurate campus interiors (报告厅, 食堂, 二楼体育馆, 学生寝室)
    build_interiors(interiors_cfg, mats, col_int)

    # 4. Spawn empty marker for exact game-engine sync
    spawn_pos = layout["meta"]["spawn"]["positionBlender"]
    spawn = bpy.data.objects.new("SPAWN_MAIN", None)
    spawn.location = Vector((spawn_pos[0], spawn_pos[1], spawn_pos[2]))
    link_object(spawn, col_meta)

    setup_preview_lighting()

    # Select only exportable meshes + SPAWN_MAIN (skip Sun/Camera)
    bpy.ops.object.select_all(action="DESELECT")
    export_objs = [o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]
    for o in export_objs:
        o.select_set(True)

    tris = scene_triangle_count()
    blend_path = SCENES_DIR / "campus_mvp.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    glb_path = MODELS_DIR / "campus.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_lights=False,
        export_cameras=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=16,
    )
    glb_mb = glb_path.stat().st_size / (1024 * 1024)

    print(f"CAMPUS MVP BUILT | meshes={sum(1 for o in export_objs if o.type=='MESH')} | tris={tris} | glb={glb_mb:.2f} MB | path={glb_path}")

    if not skip_render:
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 1024
        scene.render.resolution_y = 576
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"

        render_view("blender_aerial", (-118.0, -135.0, 92.0), (4.0, -2.0, 4.0), lens=26.0)
        render_view("blender_gate_pond", (16.5, -106.0, 2.0), (18.0, -74.0, 5.2), lens=24.0)
        render_view("blender_pond_wings", (4.5, -78.0, 1.8), (22.0, -22.0, 6.5), lens=22.0)
        render_view("blender_courtyard", (20.2, -51.5, 1.8), (20.2, 18.0, 2.8), lens=22.0)
        render_view("blender_field", (-56.0, -38.0, 1.8), (-28.0, 38.0, 7.5), lens=22.0)
        render_view("blender_basketball", (-12.0, -73.0, 1.8), (-12.0, 30.0, 4.5), lens=22.0)


if __name__ == "__main__":
    main()
