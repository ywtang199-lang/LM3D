"""V2 campus generator: build the full scene once, then export 8 split GLB packages.

Packages (fixed hand-off contract, read-only downstream):
    assets/models/campus_exterior.glb          (Buildings + Sports + Environment + Meta only)
    assets/models/interiors/auditorium.glb
    assets/models/interiors/canteen.glb
    assets/models/interiors/gym.glb
    assets/models/interiors/dorm.glb
    assets/models/interiors/art_studio.glb
    assets/models/interiors/classroom.glb
    assets/models/interiors/office.glb

Usage:
    blender.exe -b --factory-startup --python-exit-code 1 \\
        -P blender/scripts/build_campus.py -- --no-render
    ... -- --no-render --only-exterior
    ... -- --no-render --only-interior classroom
    ... -- --cycles-closeup <module>        (Step 3 hook, reserved)

Every package is written to a temporary file, verified non-empty, then moved into
place atomically. Exports select objects strictly by collection whitelist so
interiors never leak into the exterior, and hidden master templates / preview
lights / cameras are never exported.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))

from generators.common import clear_scene, create_empty, get_or_create_collection, link_object
from generators.materials import create_material_library
from generators.buildings import build_dorm_building, build_folded_roof_hall, build_hall_block, build_teaching_building
from generators.sports import build_sports_zone
from generators.environment import build_environment
from generators.interiors import build_interiors
from generators.asset_library import AssetLibrary

DATA_DIR = ROOT / "data"
SCENES_DIR = ROOT / "blender" / "scenes"
MODELS_DIR = ROOT / "assets" / "models"
INTERIORS_DIR = MODELS_DIR / "interiors"
SHOTS_DIR = ROOT / "screenshots"
CACHE_DIR = ROOT / ".cache" / "campus"

SCENES_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
INTERIORS_DIR.mkdir(parents=True, exist_ok=True)
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
EXTERIOR_ROOT_COLLECTIONS = ("Buildings", "Sports", "Environment", "Meta")

REQUIRED_EXPORT_PROPS = (
    "export_format",
    "use_selection",
    "export_yup",
    "export_apply",
    "export_materials",
    "export_texcoords",
    "export_normals",
    "export_lights",
    "export_cameras",
    "export_animations",
    "export_shared_accessors",
    "export_image_format",
    "export_gpu_instances",
    "export_draco_mesh_compression_enable",
    "export_draco_mesh_compression_level",
    "export_draco_position_quantization",
)


def assert_exporter_rna() -> None:
    rna = bpy.ops.export_scene.gltf.get_rna_type()
    props = {p.identifier for p in rna.properties}
    missing = [p for p in REQUIRED_EXPORT_PROPS if p not in props]
    if missing:
        raise RuntimeError(f"Blender glTF exporter missing required RNA properties: {missing}")


def parse_args() -> dict:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {
        "no_render": False,
        "only_exterior": False,
        "only_interiors": [],
        "cycles_closeup": None,
        # GPU instancing + shared accessors verified cleanly with Babylon 7.54's
        # EXT_mesh_gpu_instancing / EXT_texture_webp support.
        "gpu_instances": True,
        # Draco is OFF by default: Blender 5.3's Draco bridge crashes (access violation)
        # when combined with export_shared_accessors=True on legacy COLLIDE_B1_NORTH_LONG.
        # WEBP + shared meshes already keeps every bundle far below budget (exterior ~15.6 MiB).
        "draco": False,
        "image_format": "WEBP",
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--no-render":
            opts["no_render"] = True
        elif a == "--only-exterior":
            opts["only_exterior"] = True
        elif a == "--only-interior":
            if i + 1 >= len(argv):
                raise SystemExit("--only-interior requires an interior id")
            vals = argv[i + 1].split(",")
            for v in vals:
                v = v.strip()
                if v not in INTERIOR_IDS:
                    raise SystemExit(f"unknown interior id {v!r}; expected one of {INTERIOR_IDS}")
                opts["only_interiors"].append(v)
            i += 1
        elif a == "--cycles-closeup":
            if i + 1 >= len(argv):
                raise SystemExit("--cycles-closeup requires a module id")
            opts["cycles_closeup"] = argv[i + 1]
            i += 1
        elif a == "--no-gpu-instances":
            opts["gpu_instances"] = False
        elif a == "--draco":
            opts["draco"] = True
        elif a == "--no-draco":
            opts["draco"] = False
        elif a == "--image-format":
            if i + 1 >= len(argv):
                raise SystemExit("--image-format requires AUTO|WEBP|JPEG")
            opts["image_format"] = argv[i + 1].upper()
            i += 1
        else:
            print(f"[build_campus] ignoring unknown arg: {a}")
        i += 1
    return opts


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


def collect_collection_objects(col: bpy.types.Collection, out: set[bpy.types.Object]) -> None:
    for obj in col.objects:
        out.add(obj)
    for child in col.children:
        collect_collection_objects(child, out)


def collect_package_objects(collections: list[str], missing_ok: bool = False) -> list[bpy.types.Object]:
    objs: set[bpy.types.Object] = set()
    for name in collections:
        col = bpy.data.collections.get(name)
        if col is None:
            if missing_ok:
                continue
            raise RuntimeError(f"expected export collection missing: {name}")
        collect_collection_objects(col, objs)
    # Include ancestor empties/parents so hierarchy stays valid without pulling in foreign collections.
    all_objs = set(objs)
    for o in list(objs):
        p = o.parent
        while p is not None:
            all_objs.add(p)
            p = p.parent
    # Drop hidden master templates and preview lights/cameras defensively.
    filtered = [o for o in all_objs if not o.name.startswith("MASTER_") and o.type in ("MESH", "EMPTY")]
    filtered.sort(key=lambda o: o.name)
    return filtered


def export_package(
    package_name: str,
    final_path: Path,
    objects: list[bpy.types.Object],
    tmp_dir: Path,
    opts: dict,
) -> dict:
    if not objects:
        raise RuntimeError(f"{package_name}: no objects to export")
    bpy.ops.object.select_all(action="DESELECT")
    selected = 0
    for o in objects:
        try:
            o.select_set(True)
            selected += 1
        except Exception:
            pass
    active = next((o for o in objects if o.type == "MESH"), objects[0])
    bpy.context.view_layer.objects.active = active

    tmp_path = tmp_dir / final_path.name
    if tmp_path.exists():
        tmp_path.unlink()

    kwargs = dict(
        filepath=str(tmp_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_lights=False,
        export_cameras=False,
        export_animations=False,
        export_extras=False,
        export_shared_accessors=True,
        export_image_format=opts["image_format"],
        export_image_quality=78,
        export_gpu_instances=bool(opts["gpu_instances"]),
        export_draco_mesh_compression_enable=bool(opts["draco"]),
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=16,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_generic_quantization=12,
    )
    t0 = time.time()
    bpy.ops.export_scene.gltf(**kwargs)
    if not tmp_path.is_file() or tmp_path.stat().st_size < 128:
        raise RuntimeError(f"{package_name}: exporter produced no valid GLB at {tmp_path}")
    size = tmp_path.stat().st_size
    os.replace(tmp_path, final_path)
    print(
        f"[export] {package_name:22s} objects={selected:4d} size={size / (1024 * 1024):6.2f} MiB "
        f"t={time.time() - t0:.1f}s -> {final_path.relative_to(ROOT)}"
    )
    return {"package": package_name, "path": str(final_path.relative_to(ROOT)).replace("\\", "/"), "objects": selected, "bytes": size}


def main() -> None:
    opts = parse_args()
    assert_exporter_rna()
    if opts["cycles_closeup"]:
        # Step 3 / Stage 2 hook (reserved; must not alter production packages or collision).
        print(f"[cycles-closeup] module={opts['cycles_closeup']!r} requested — hook reserved for Step 3; no closeup rendered in Step 2.")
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
    # Hidden master template storage — never part of any export whitelist.
    storage_col = get_or_create_collection("MASTERS_HIDDEN")
    storage_col.hide_render = True
    storage_col.hide_viewport = True

    asset_lib = AssetLibrary(mats, storage_col)
    # Fail fast on malformed or present-but-invalid custom override GLBs (release audit requirement).
    for slot_id in asset_lib.custom_slots.keys():
        if asset_lib.custom_glb_path(slot_id).is_file():
            asset_lib._ensure_custom_master(slot_id)
    if asset_lib.custom_errors:
        raise RuntimeError("Present but invalid custom override GLB(s): " + " | ".join(asset_lib.custom_errors))

    t_start = time.time()
    # 1. Environment (ground, roads, pond, pergolas, gate, back gate, instanced trees/shrubs, skyline)
    build_environment(layout, mats, col_env, asset_lib=asset_lib)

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

    # 4. Walkable interiors, each in its own child collection Interior_<id>
    build_interiors(interiors_cfg, mats, col_int, asset_lib=asset_lib)

    # 5. Spawn empty marker (unique; exact game-engine sync)
    spawn_pos = layout["meta"]["spawn"]["positionBlender"]
    create_empty("SPAWN_MAIN", col_meta, location=(spawn_pos[0], spawn_pos[1], spawn_pos[2]), size=0.5)

    setup_preview_lighting()
    bpy.context.view_layer.update()

    # Save the reproducible .blend (before exports; contains hidden master templates for inspection).
    blend_path = SCENES_DIR / "campus_v2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Determine packages to export
    want_exterior = not opts["only_interiors"]
    want_interiors = [] if opts["only_exterior"] else (opts["only_interiors"] or list(INTERIOR_IDS))
    if opts["only_exterior"]:
        want_exterior = True
        want_interiors = []

    tmp_dir = MODELS_DIR / f".export_tmp_{os.getpid()}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)

    results = []
    exterior_objs = collect_package_objects(list(EXTERIOR_ROOT_COLLECTIONS))
    interior_objects_map = {
        iid: collect_package_objects([f"Interior_{iid}"]) for iid in INTERIOR_IDS
    }
    try:
        if want_exterior:
            results.append(
                export_package(
                    "campus_exterior.glb",
                    MODELS_DIR / "campus_exterior.glb",
                    exterior_objs,
                    tmp_dir,
                    opts,
                )
            )
        for iid in want_interiors:
            results.append(
                export_package(
                    f"interiors/{iid}.glb",
                    INTERIORS_DIR / f"{iid}.glb",
                    interior_objects_map[iid],
                    tmp_dir,
                    opts,
                )
            )
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    print(f"[build_campus] total build+export time: {time.time() - t_start:.1f}s")
    print("[asset_library] master stats:")
    for k in sorted(asset_lib.stats["masters"].keys()):
        print(f"  {k}: {asset_lib.stats['masters'][k]}")
    print("[asset_library] placed instances:")
    for k in sorted(asset_lib.stats["placed"].keys()):
        print(f"  {k}: {asset_lib.stats['placed'][k]}")
    for line in asset_lib.summary_lines():
        print(line)
    if asset_lib.stats["missing_cc0"]:
        print("[asset_library] WARNING missing CC0 caches (fell back to legacy): " + ", ".join(asset_lib.stats["missing_cc0"]))

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blender_version": bpy.app.version_string,
        "export_options": {
            "gpu_instances": opts["gpu_instances"],
            "draco": opts["draco"],
            "image_format": opts["image_format"],
            "export_apply": False,
            "export_yup": True,
        },
        "packages": results,
        "masters": asset_lib.stats["masters"],
        "placed": dict(asset_lib.stats["placed"]),
        "custom_errors": asset_lib.custom_errors,
        "missing_cc0": asset_lib.stats["missing_cc0"],
        "instances_recorded": len(asset_lib.instances),
    }
    (CACHE_DIR / "last_build_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAMPUS V2 BUILT | packages={len(results)} | blend={blend_path}")

    if not opts["no_render"]:
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = 1024
        scene.render.resolution_y = 576
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        render_view("blender_aerial", (-118.0, -135.0, 92.0), (4.0, -2.0, 4.0), lens=26.0)
        render_view("blender_gate_pond", (16.5, -106.0, 2.0), (18.0, -74.0, 5.2), lens=24.0)


if __name__ == "__main__":
    main()
