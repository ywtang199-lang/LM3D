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

import hashlib
import json
import math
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
from generators.teaching_modules import TeachingKit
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


# ---------------------------------------------------------------------------
# Stage 2 Module 1 — independent Cycles close-up harness (`--cycles-closeup teaching_facade`)
# ---------------------------------------------------------------------------

CYCLES_CLOSEUP_MODULES = ("teaching_facade", "gate_pond", "back_gate_corridor", "pavilion_rostrum")

# Fixed camera presets (docs/V2_STAGE2_MODULE3_GROUNDING.md sightline-verified open-sky angles).
# suffix, position, target, lens_mm, sun_az_deg, sun_el_deg
def _sun_vec_deg(az_deg: float, el_deg: float) -> tuple[float, float, float]:
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    return (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))


BACK_GATE_CORRIDOR_VIEWS = (
    ("north_gate", (3.0, 99.0, 2.05), (7.9, 91.2, 1.58), 24.0, _sun_vec_deg(115.0, 35.0)),
    ("stone_canopy", (1.6, 97.4, 2.58), (-3.6, 81.2, 1.38), 24.0, _sun_vec_deg(62.0, 30.0)),
    ("spine", (74.6, -52.8, 1.85), (74.6, -34.0, 2.85), 21.0, _sun_vec_deg(25.0, 39.0)),
    ("gallery", (75.6, 13.6, 1.50), (78.4, 16.4, 1.25), 24.0, _sun_vec_deg(228.0, 38.0)),
)

# Fixed camera presets (Module 4: sightline-verified Cycles close-ups).
PAVILION_ROSTRUM_VIEWS = (
    ("pavilion_detail", (89.8, -42.6, 2.35), (91.2, -29.0, 2.05), 28.0, _sun_vec_deg(245.0, 36.0)),
    ("rostrum_canopy", (-74.0, -21.5, 3.40), (-96.5, -10.5, 4.80), 28.0, _sun_vec_deg(335.0, 28.0)),
    ("rostrum_truss", (-88.6, -18.2, 4.65), (-94.2, -13.2, 5.75), 32.0, _sun_vec_deg(340.0, 30.0)),
    ("flagpole_dais", (-49.6, -48.6, 2.35), (-59.0, -52.5, 2.15), 32.0, _sun_vec_deg(35.0, 32.0)),
    ("rostrum_bleachers", (-80.5, 21.0, 4.20), (-99.5, 4.5, 2.70), 28.0, _sun_vec_deg(350.0, 32.0)),
)

# Fixed camera presets (docs/V2_STAGE2_MODULE2_PLAN.md section 5).
GATE_POND_VIEWS = (
    ("gate_sign", (17.0, -113.0, 4.3), (22.0, -88.2, 2.0), 26.0, (-0.55, -0.8, 0.55)),
    ("guard_turnstiles", (-8.1, -99.0, 2.15), (-13.1, -87.8, 1.75), 24.0, (0.65, -0.75, 0.48)),
    ("pond_nozzle", (-1.45, -69.92, 0.46), (-2.62, -70.82, 0.085), 26.0, (0.55, -0.65, 0.32)),
    ("motto_curb", (2.6, -63.8, 1.9), (1.5, -52.95, 1.18), 29.0, (-0.65, -0.70, 0.38)),
)

# Fixed camera presets (docs/V2_STAGE2_MODULE1_PLAN.md section 4).
# suffix, position, target, lens_mm, sun_vector
TEACHING_FACADE_VIEWS = (
    ("b5_rail", (44.6, -45.2, 6.0), (46.8, -38.8, 6.4), 27.0, (-0.6, -0.7, 0.65)),
    ("b5_sill", (45.6, -21.0, 4.08), (46.8, -24.25, 4.99), 48.0, (-0.6, 0.7, 0.45)),
    ("b5_portal", (1.0, -42.0, 6.2), (22.5, -31.8, 10.4), 20.0, (-0.6, -0.7, 0.65)),
    ("b6_lobby", (1.0, -87.0, 6.3), (24.0, -66.0, 9.6), 23.0, (-0.6, -0.7, 0.65)),
)


def _setup_cycles_world_and_sun(sun_vec: tuple[float, float, float]) -> bpy.types.Object:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("CyclesCloseupWorld")
    world.use_nodes = True
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.62, 0.78, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.65
    col_l = get_or_create_collection("CloseupLighting")
    sun_data = bpy.data.lights.new("Sun_Cycles", type="SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(2.0)
    sun_data.color = (1.0, 0.96, 0.90)
    sun = bpy.data.objects.new("Sun_Cycles", sun_data)
    col_l.objects.link(sun)
    d = Vector(sun_vec).normalized()
    # SUN lamp emits along local -Z; point +Z toward the sun vector.
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sun.location = (0.0, 0.0, 60.0)
    return sun


def _configure_cycles_render() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    cy = scene.cycles
    cy.samples = 48
    cy.seed = 21
    cy.use_adaptive_sampling = False
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    try:
        cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    cy.max_bounces = 6
    cy.transparent_max_bounces = 24
    cy.use_preview_denoising = False


def _try_enable_optix() -> bool:
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        enabled = False
        for dev in prefs.devices:
            if dev.type in ("OPTIX", "CUDA"):
                dev.use = True
                enabled = enabled or dev.type == "OPTIX"
        if any(dev.use and dev.type == "OPTIX" for dev in prefs.devices):
            bpy.context.scene.cycles.device = "GPU"
            return True
        for dev in prefs.devices:
            dev.use = dev.type == "OPTIX"
        return False
    except Exception as exc:  # noqa: BLE001
        print(f"[cycles-closeup] OPTIX probe unavailable: {exc}")
        return False


def run_cycles_closeup_teaching_facade() -> None:
    """Render the four fixed Cycles close-ups on B5 + B6 only; never exports GLBs."""
    clear_scene()
    buildings_cfg = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))
    defaults = buildings_cfg["defaults"]
    mats = create_material_library()
    col_bld = get_or_create_collection("Buildings")
    storage_col = get_or_create_collection("MASTERS_HIDDEN")
    storage_col.hide_render = True
    storage_col.hide_viewport = True
    kit = TeachingKit(mats, storage_col)

    scene = bpy.context.scene
    _configure_cycles_render()
    # Neutral ground plane (no full campus environment for fast close-ups).
    gcol = get_or_create_collection("CloseupGround")
    from generators.arch_profiles import ArchMesh

    g_am = ArchMesh("GROUND_CLOSEUP_FLAT", ())
    g_am.extrude_x(-70.0, 160.0, [(-130.0, -0.10), (90.0, -0.10), (90.0, 0.0), (-130.0, 0.0)], mats["paving_courtyard"], caps=True, tile=4.5)
    g_mesh = g_am.finish(tri_limit=100)
    g_obj = bpy.data.objects.new("GROUND_CLOSEUP_FLAT", g_mesh)
    gcol.objects.link(g_obj)

    for b in buildings_cfg["buildings"]:
        if b["id"] in ("B5_TEACHING", "B6_SOUTH_MAIN"):
            build_teaching_building(b, defaults, mats, col_bld, teaching_kit=kit)

    # Hide invisible collision-proxy shells from rendering.
    for obj in bpy.data.objects:
        if obj.name.startswith("COLLIDE_PROXY_"):
            obj.hide_render = True
            obj.hide_viewport = True
    if "MASTERS_HIDDEN" in bpy.data.collections:
        bpy.data.collections["MASTERS_HIDDEN"].hide_render = True

    print("[cycles-closeup] teaching_facade masters: " + ", ".join(f"{k}={v}" for k, v in sorted(kit.master_stats.items())))

    optix_ok = _try_enable_optix()
    print(f"[cycles-closeup] device preference: {'OPTIX GPU' if optix_ok else 'CPU'}")

    cam_data = bpy.data.cameras.new("CloseupCam")
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.03
    cam_data.clip_end = 500.0
    cam = bpy.data.objects.new("CloseupCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    sun = None
    for suffix, pos, target, lens_mm, sun_vec in TEACHING_FACADE_VIEWS:
        if sun is not None:
            bpy.data.objects.remove(sun, do_unlink=True)
        sun = _setup_cycles_world_and_sun(sun_vec)
        cam_data.lens = float(lens_mm)
        cam.location = Vector(pos)
        look_at(cam, target)
        out_path = SHOTS_DIR / f"v2_s2m1_cycles_{suffix}.png"
        scene.render.filepath = str(out_path)
        bpy.context.view_layer.update()
        rendered = False
        if optix_ok:
            try:
                scene.cycles.device = "GPU"
                bpy.ops.render.render(write_still=True)
                rendered = True
                print(f"[cycles-closeup] {suffix}: rendered on OPTIX GPU -> {out_path.name}")
            except Exception as exc:  # noqa: BLE001
                print(f"[cycles-closeup] {suffix}: OPTIX render failed ({exc}); retrying on CPU")
        if not rendered:
            scene.cycles.device = "CPU"
            bpy.ops.render.render(write_still=True)
            print(f"[cycles-closeup] {suffix}: rendered on CPU -> {out_path.name}")
    print("[cycles-closeup] teaching_facade complete (no GLB touched).")


def _snapshot_glb_sha256() -> dict[Path, str]:
    """SHA-256 snapshot of campus_exterior.glb + all 7 interior packs (must exist)."""
    paths = [MODELS_DIR / "campus_exterior.glb"] + [INTERIORS_DIR / f"{iid}.glb" for iid in INTERIOR_IDS]
    out: dict[Path, str] = {}
    for p in paths:
        if not p.is_file():
            raise RuntimeError(f"[cycles-closeup] missing GLB for SHA snapshot: {p}")
        out[p] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def run_cycles_closeup_gate_pond() -> None:
    """Render the four fixed Module-2 Cycles close-ups using the production scene path.

    Never exports, saves .blend files or modifies any GLB; the 8-pack SHA-256 snapshot is
    captured before the build/render and re-checked in ``finally`` (also on exceptions).
    """
    before = _snapshot_glb_sha256()
    try:
        clear_scene()
        layout = json.loads((DATA_DIR / "campus-layout.json").read_text(encoding="utf-8"))
        buildings_cfg = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))
        defaults = buildings_cfg["defaults"]
        mats = create_material_library()
        col_bld = get_or_create_collection("Buildings")
        col_spt = get_or_create_collection("Sports")
        col_env = get_or_create_collection("Environment")
        col_meta = get_or_create_collection("Meta")
        storage_col = get_or_create_collection("MASTERS_HIDDEN")
        storage_col.hide_render = True
        storage_col.hide_viewport = True
        asset_lib = AssetLibrary(mats, storage_col)
        teaching_kit = TeachingKit(mats, storage_col)
        for slot_id in asset_lib.custom_slots.keys():
            if asset_lib.custom_glb_path(slot_id).is_file():
                asset_lib._ensure_custom_master(slot_id)
        if asset_lib.custom_errors:
            raise RuntimeError("Present but invalid custom override GLB(s): " + " | ".join(asset_lib.custom_errors))

        # Same material library, asset library, environment/ground and building path as production.
        build_environment(layout, mats, col_env, asset_lib=asset_lib)
        build_sports_zone(layout, mats, col_spt)
        for b in buildings_cfg["buildings"]:
            btype = b["type"]
            if btype in ("teaching_wing", "landmark_teaching"):
                build_teaching_building(b, defaults, mats, col_bld, teaching_kit=teaching_kit)
            elif btype == "dormitory":
                build_dorm_building(b, defaults, mats, col_bld)
            elif btype == "folded_roof_hall":
                build_folded_roof_hall(b, mats, col_bld)
            elif btype == "hall_block":
                build_hall_block(b, mats, col_bld)
        spawn_pos = layout["meta"]["spawn"]["positionBlender"]
        create_empty("SPAWN_MAIN", col_meta, location=(spawn_pos[0], spawn_pos[1], spawn_pos[2]), size=0.5)
        bpy.context.view_layer.update()

        # Cycles-only physically refractive water for mat_water_pond so underwater nozzle flange,
        # hex bolts, warm LED ring and slate floor read crisply while shallow angles reflect sky/rim.
        # Never exported or saved; Babylon WebGL replaces WATER_* with its own WaterHandle shader.
        wp_mat = mats.get("water_pond")
        if wp_mat is not None and wp_mat.use_nodes:
            nt = wp_mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            if bsdf is not None and out_node is not None:
                bsdf.inputs["Base Color"].default_value = (0.68, 0.82, 0.90, 1.0)
                bsdf.inputs["Metallic"].default_value = 0.0
                bsdf.inputs["Roughness"].default_value = 0.025
                if "IOR" in bsdf.inputs:
                    bsdf.inputs["IOR"].default_value = 1.333
                if "Transmission Weight" in bsdf.inputs:
                    bsdf.inputs["Transmission Weight"].default_value = 0.90
                lp = nt.nodes.new("ShaderNodeLightPath")
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                tr.inputs["Color"].default_value = (0.86, 0.93, 0.96, 1.0)
                mx = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs["Fac"])
                nt.links.new(bsdf.outputs["BSDF"], mx.inputs[1])
                nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
                nt.links.new(mx.outputs["Shader"], out_node.inputs["Surface"])

        # Hide invisible collision-proxy shells (COLLIDE_PROXY_*) from Cycles rendering.
        for obj in bpy.data.objects:
            if obj.name.startswith("COLLIDE_PROXY_"):
                obj.hide_render = True
                obj.hide_viewport = True
        if "MASTERS_HIDDEN" in bpy.data.collections:
            bpy.data.collections["MASTERS_HIDDEN"].hide_render = True

        scene = bpy.context.scene
        _configure_cycles_render()
        optix_ok = _try_enable_optix()
        print(f"[cycles-closeup] device preference: {'OPTIX GPU' if optix_ok else 'CPU'}")

        cam_data = bpy.data.cameras.new("CloseupCam")
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.sensor_width = 36.0
        cam_data.clip_start = 0.03
        cam_data.clip_end = 500.0
        cam = bpy.data.objects.new("CloseupCam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam

        sun = None
        for suffix, pos, target, lens_mm, sun_vec in GATE_POND_VIEWS:
            if sun is not None:
                bpy.data.objects.remove(sun, do_unlink=True)
            sun = _setup_cycles_world_and_sun(sun_vec)
            cam_data.lens = float(lens_mm)
            cam.location = Vector(pos)
            look_at(cam, target)
            out_path = SHOTS_DIR / f"v2_s2m2_cycles_{suffix}.png"
            scene.render.filepath = str(out_path)
            bpy.context.view_layer.update()
            rendered = False
            if optix_ok:
                try:
                    scene.cycles.device = "GPU"
                    bpy.ops.render.render(write_still=True)
                    rendered = True
                    print(f"[cycles-closeup] {suffix}: rendered on OPTIX GPU -> {out_path.name}")
                except Exception as exc:  # noqa: BLE001
                    print(f"[cycles-closeup] {suffix}: OPTIX render failed ({exc}); retrying on CPU")
            if not rendered:
                scene.cycles.device = "CPU"
                bpy.ops.render.render(write_still=True)
                print(f"[cycles-closeup] {suffix}: rendered on CPU -> {out_path.name}")
        print("[cycles-closeup] gate_pond complete (no GLB touched).")
    finally:
        after = _snapshot_glb_sha256()
        changed = [str(k.relative_to(ROOT)) for k in before if before[k] != after.get(k)]
        if changed:
            raise RuntimeError("[cycles-closeup] GLB SHA-256 changed during render: " + ", ".join(changed))
        print("[cycles-closeup] 8-pack GLB SHA-256 verified identical before/after render.")


def run_cycles_closeup_back_gate_corridor() -> None:
    """Render the four fixed Module-3 Cycles close-ups using the production scene path.

    Never exports, saves .blend files or modifies any GLB; the 8-pack SHA-256 snapshot is
    captured before the build/render and re-checked in ``finally`` (also on exceptions).
    """
    before = _snapshot_glb_sha256()
    try:
        clear_scene()
        layout = json.loads((DATA_DIR / "campus-layout.json").read_text(encoding="utf-8"))
        buildings_cfg = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))
        defaults = buildings_cfg["defaults"]
        mats = create_material_library()
        col_bld = get_or_create_collection("Buildings")
        col_spt = get_or_create_collection("Sports")
        col_env = get_or_create_collection("Environment")
        col_meta = get_or_create_collection("Meta")
        storage_col = get_or_create_collection("MASTERS_HIDDEN")
        storage_col.hide_render = True
        storage_col.hide_viewport = True
        asset_lib = AssetLibrary(mats, storage_col)
        teaching_kit = TeachingKit(mats, storage_col)
        for slot_id in asset_lib.custom_slots.keys():
            if asset_lib.custom_glb_path(slot_id).is_file():
                asset_lib._ensure_custom_master(slot_id)
        if asset_lib.custom_errors:
            raise RuntimeError("Present but invalid custom override GLB(s): " + " | ".join(asset_lib.custom_errors))

        build_environment(layout, mats, col_env, asset_lib=asset_lib)
        build_sports_zone(layout, mats, col_spt)
        for b in buildings_cfg["buildings"]:
            btype = b["type"]
            if btype in ("teaching_wing", "landmark_teaching"):
                build_teaching_building(b, defaults, mats, col_bld, teaching_kit=teaching_kit)
            elif btype == "dormitory":
                build_dorm_building(b, defaults, mats, col_bld)
            elif btype == "folded_roof_hall":
                build_folded_roof_hall(b, mats, col_bld)
            elif btype == "hall_block":
                build_hall_block(b, mats, col_bld)
        spawn_pos = layout["meta"]["spawn"]["positionBlender"]
        create_empty("SPAWN_MAIN", col_meta, location=(spawn_pos[0], spawn_pos[1], spawn_pos[2]), size=0.5)
        bpy.context.view_layer.update()

        for obj in bpy.data.objects:
            if obj.name.startswith("COLLIDE_PROXY_"):
                obj.hide_render = True
                obj.hide_viewport = True
        if "MASTERS_HIDDEN" in bpy.data.collections:
            bpy.data.collections["MASTERS_HIDDEN"].hide_render = True

        scene = bpy.context.scene
        _configure_cycles_render()
        optix_ok = _try_enable_optix()
        print(f"[cycles-closeup] device preference: {'OPTIX GPU' if optix_ok else 'CPU'}")

        cam_data = bpy.data.cameras.new("CloseupCam")
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.sensor_width = 36.0
        cam_data.clip_start = 0.03
        cam_data.clip_end = 500.0
        cam = bpy.data.objects.new("CloseupCam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam

        sun = None
        for suffix, pos, target, lens_mm, sun_vec in BACK_GATE_CORRIDOR_VIEWS:
            if sun is not None:
                bpy.data.objects.remove(sun, do_unlink=True)
            sun = _setup_cycles_world_and_sun(sun_vec)
            cam_data.lens = float(lens_mm)
            cam.location = Vector(pos)
            look_at(cam, target)
            out_path = SHOTS_DIR / f"v2_s2m3_cycles_{suffix}.png"
            scene.render.filepath = str(out_path)
            bpy.context.view_layer.update()
            rendered = False
            if optix_ok:
                try:
                    scene.cycles.device = "GPU"
                    bpy.ops.render.render(write_still=True)
                    rendered = True
                    print(f"[cycles-closeup] {suffix}: rendered on OPTIX GPU -> {out_path.name}")
                except Exception as exc:  # noqa: BLE001
                    print(f"[cycles-closeup] {suffix}: OPTIX render failed ({exc}); retrying on CPU")
            if not rendered:
                scene.cycles.device = "CPU"
                bpy.ops.render.render(write_still=True)
                print(f"[cycles-closeup] {suffix}: rendered on CPU -> {out_path.name}")
        print("[cycles-closeup] back_gate_corridor complete (no GLB touched).")
    finally:
        after = _snapshot_glb_sha256()
        changed = [str(k.relative_to(ROOT)) for k in before if before[k] != after.get(k)]
        if changed:
            raise RuntimeError("[cycles-closeup] GLB SHA-256 changed during render: " + ", ".join(changed))
        print("[cycles-closeup] 8-pack GLB SHA-256 verified identical before/after render.")


def run_cycles_closeup_pavilion_rostrum() -> None:
    """Render the four fixed Module-4 Cycles close-ups using the production scene path.

    Never exports, saves .blend files or modifies any GLB; the 8-pack SHA-256 snapshot is
    captured before the build/render and re-checked in ``finally`` (also on exceptions).
    """
    before = _snapshot_glb_sha256()
    try:
        clear_scene()
        layout = json.loads((DATA_DIR / "campus-layout.json").read_text(encoding="utf-8"))
        buildings_cfg = json.loads((DATA_DIR / "buildings.json").read_text(encoding="utf-8"))
        defaults = buildings_cfg["defaults"]
        mats = create_material_library()
        col_bld = get_or_create_collection("Buildings")
        col_spt = get_or_create_collection("Sports")
        col_env = get_or_create_collection("Environment")
        col_meta = get_or_create_collection("Meta")
        storage_col = get_or_create_collection("MASTERS_HIDDEN")
        storage_col.hide_render = True
        storage_col.hide_viewport = True
        asset_lib = AssetLibrary(mats, storage_col)
        teaching_kit = TeachingKit(mats, storage_col)
        for slot_id in asset_lib.custom_slots.keys():
            if asset_lib.custom_glb_path(slot_id).is_file():
                asset_lib._ensure_custom_master(slot_id)
        if asset_lib.custom_errors:
            raise RuntimeError("Present but invalid custom override GLB(s): " + " | ".join(asset_lib.custom_errors))

        build_environment(layout, mats, col_env, asset_lib=asset_lib)
        build_sports_zone(layout, mats, col_spt)
        for b in buildings_cfg["buildings"]:
            btype = b["type"]
            if btype in ("teaching_wing", "landmark_teaching"):
                build_teaching_building(b, defaults, mats, col_bld, teaching_kit=teaching_kit)
            elif btype == "dormitory":
                build_dorm_building(b, defaults, mats, col_bld)
            elif btype == "folded_roof_hall":
                build_folded_roof_hall(b, mats, col_bld)
            elif btype == "hall_block":
                build_hall_block(b, mats, col_bld)
        spawn_pos = layout["meta"]["spawn"]["positionBlender"]
        create_empty("SPAWN_MAIN", col_meta, location=(spawn_pos[0], spawn_pos[1], spawn_pos[2]), size=0.5)
        bpy.context.view_layer.update()

        for obj in bpy.data.objects:
            if obj.name.startswith("COLLIDE_PROXY_"):
                obj.hide_render = True
                obj.hide_viewport = True
        if "MASTERS_HIDDEN" in bpy.data.collections:
            bpy.data.collections["MASTERS_HIDDEN"].hide_render = True

        scene = bpy.context.scene
        _configure_cycles_render()
        scene.cycles.transparent_max_bounces = 24
        optix_ok = _try_enable_optix()
        print(f"[cycles-closeup] device preference: {'OPTIX GPU' if optix_ok else 'CPU'}")

        cam_data = bpy.data.cameras.new("CloseupCam")
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.sensor_width = 36.0
        cam_data.clip_start = 0.03
        cam_data.clip_end = 500.0
        cam = bpy.data.objects.new("CloseupCam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam

        sun = None
        for suffix, pos, target, lens_mm, sun_vec in PAVILION_ROSTRUM_VIEWS:
            if sun is not None:
                bpy.data.objects.remove(sun, do_unlink=True)
            sun = _setup_cycles_world_and_sun(sun_vec)
            cam_data.lens = float(lens_mm)
            cam.location = Vector(pos)
            look_at(cam, target)
            out_path = SHOTS_DIR / f"v2_s2m4_cycles_{suffix}.png"
            scene.render.filepath = str(out_path)
            bpy.context.view_layer.update()
            rendered = False
            if optix_ok:
                try:
                    scene.cycles.device = "GPU"
                    bpy.ops.render.render(write_still=True)
                    rendered = True
                    print(f"[cycles-closeup] {suffix}: rendered on OPTIX GPU -> {out_path.name}")
                except Exception as exc:  # noqa: BLE001
                    print(f"[cycles-closeup] {suffix}: OPTIX render failed ({exc}); retrying on CPU")
            if not rendered:
                scene.cycles.device = "CPU"
                bpy.ops.render.render(write_still=True)
                print(f"[cycles-closeup] {suffix}: rendered on CPU -> {out_path.name}")
        print("[cycles-closeup] pavilion_rostrum complete (no GLB touched).")
    finally:
        after = _snapshot_glb_sha256()
        changed = [str(k.relative_to(ROOT)) for k in before if before[k] != after.get(k)]
        if changed:
            raise RuntimeError("[cycles-closeup] GLB SHA-256 changed during render: " + ", ".join(changed))
        print("[cycles-closeup] 8-pack GLB SHA-256 verified identical before/after render.")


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
    if opts["cycles_closeup"]:
        mod = opts["cycles_closeup"]
        if mod not in CYCLES_CLOSEUP_MODULES:
            raise SystemExit(
                f"--cycles-closeup unknown module {mod!r}; expected one of {CYCLES_CLOSEUP_MODULES}"
            )
        if opts["no_render"] or opts["only_exterior"] or opts["only_interiors"]:
            raise SystemExit("--cycles-closeup cannot be combined with --no-render or --only-* flags")
    assert_exporter_rna()
    if opts["cycles_closeup"]:
        if opts["cycles_closeup"] == "teaching_facade":
            run_cycles_closeup_teaching_facade()
        elif opts["cycles_closeup"] == "gate_pond":
            run_cycles_closeup_gate_pond()
        elif opts["cycles_closeup"] == "back_gate_corridor":
            run_cycles_closeup_back_gate_corridor()
        elif opts["cycles_closeup"] == "pavilion_rostrum":
            run_cycles_closeup_pavilion_rostrum()
        return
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
    # One TeachingKit per build (Stage 2 Module 1): canonical shared architectural masters.
    teaching_kit = TeachingKit(mats, storage_col)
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
            build_teaching_building(b, defaults, mats, col_bld, teaching_kit=teaching_kit)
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
    for line in teaching_kit.summary_lines():
        print(line)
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
        "teaching_kit": {
            "masters": dict(sorted(teaching_kit.master_stats.items())),
            "instances": dict(sorted(teaching_kit.instance_counts.items())),
        },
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
