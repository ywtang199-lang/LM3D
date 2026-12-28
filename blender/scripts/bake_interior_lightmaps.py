"""Offline Cycles OPTIX GPU full RGB GI lightmap baker for all 7 walkable interiors.

Bakes multi-bounce RGB irradiance (direct ceiling/window/stage area lights + 4-bounce
diffuse color bleeding from real furniture, pine bunks, maple floors, red curtains &
warm wainscoting) onto UV2 (UV_LIGHTMAP -> glTF TEXCOORD_1) for each interior's unique
architectural meshes (INTERIOR_*_GROUND + INTERIOR_*_DECOR), while every instanced CC0
desk, chair, stool, sofa, tea table and grand piano casts genuine soft contact shadows.

Outputs staged to .cache/campus/interior_lightmaps/:
    lightmaps/<id>_gi.webp            - 1024x1024 (1536x1536 auditorium) linear RGB WebP
    models/<id>.glb                   - Staged GLB with UV_LIGHTMAP (TEXCOORD_1)
    interior_lightmap_meta.json       - Per-room stats & integrity byte counts

Run `node scripts/pack_interior_lightmaps.mjs` afterwards to embed the lightmaps into
assets/models/interiors/<id>.glb cleanly.

Usage:
    D:\\modify\\Blender-5.3.0\\blender.exe -b --factory-startup --python-exit-code 1 ^
        -P blender/scripts/bake_interior_lightmaps.py
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))

BLEND_PATH = ROOT / "blender" / "scenes" / "campus_v2.blend"
INTERIORS_JSON = ROOT / "data" / "interiors.json"
OUTPUT = ROOT / ".cache" / "campus" / "interior_lightmaps"
MODELS_DIR = OUTPUT / "models"
LIGHTMAP_DIR = OUTPUT / "lightmaps"
TMP_DIR = ROOT / ".cache" / "campus" / "bake_tmp_int"

for d in (MODELS_DIR, LIGHTMAP_DIR, TMP_DIR):
    d.mkdir(parents=True, exist_ok=True)

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
BAKE_SAMPLES = 96

# Room-specific resolution and sample count (extra samples on large enclosed auditorium for silk-smooth walls)
ROOM_RES = {
    "auditorium": 1536,
    "canteen": 1024,
    "gym": 1024,
    "dorm": 1024,
    "art_studio": 1024,
    "classroom": 1024,
    "office": 1024,
}
ROOM_SAMPLES = {
    "auditorium": 144,
    "canteen": 96,
    "gym": 96,
    "dorm": 96,
    "art_studio": 96,
    "classroom": 112,
    "office": 96,
}


def configure_cycles_gpu(scene: bpy.types.Scene, samples: int) -> str:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    backend = "CPU"
    for candidate in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = candidate
            prefs.refresh_devices()
            gpus = [d for d in prefs.devices if d.type == candidate]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == candidate
                scene.cycles.device = "GPU"
                backend = f"{candidate}:{gpus[0].name}"
                break
        except Exception:
            continue
    if backend == "CPU":
        scene.cycles.device = "CPU"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 3.0

    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 12
    if hasattr(scene.render.bake, "margin_type"):
        scene.render.bake.margin_type = "EXTEND"
    return backend


def set_dim_world(scene: bpy.types.Scene) -> None:
    """Keep exterior world dim so interior lighting comes from room area/window lamps."""
    world = bpy.data.worlds.new("InteriorBakeWorld")
    world.use_nodes = True
    scene.world = world
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.85, 0.90, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 0.12


def add_area_light(
    col: bpy.types.Collection,
    name: str,
    loc: tuple[float, float, float],
    target: tuple[float, float, float],
    energy: float,
    color: tuple[float, float, float],
    size_x: float,
    size_y: float,
    spread_deg: float = 135.0,
) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    lobj = bpy.data.objects.new(name, ldata)
    col.objects.link(lobj)
    lobj.location = Vector(loc)
    direction = Vector(target) - lobj.location
    if direction.length > 1e-4:
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


def build_room_lights(iid: str, cfg: dict, col: bpy.types.Collection) -> list[bpy.types.Object]:
    """Create realistic architectural ceiling panels, window portals & stage spotlights."""
    ox, oy, oz = cfg["origin"]
    w, d, h = cfg["roomSize"]
    created: list[bpy.types.Object] = []

    if iid == "auditorium":
        # Dramatic warm stage spotlights illuminating piano, stairs & red velvet curtains
        created.append(add_area_light(col, "AUD_STAGE_KEY_L", (ox - 4.2, oy + 9.2, h - 0.9), (ox - 3.6, oy + 10.6, 1.2), 1800.0, (1.0, 0.90, 0.74), 2.4, 1.6, 78.0))
        created.append(add_area_light(col, "AUD_STAGE_KEY_C", (ox, oy + 8.6, h - 0.9), (ox, oy + 10.2, 1.4), 2100.0, (1.0, 0.93, 0.80), 3.6, 1.8, 88.0))
        created.append(add_area_light(col, "AUD_STAGE_KEY_R", (ox + 4.4, oy + 9.2, h - 0.9), (ox + 4.0, oy + 10.6, 1.2), 1500.0, (1.0, 0.90, 0.74), 2.4, 1.6, 82.0))
        # Soft ceiling house downlight rows over tiered auditorium seating
        for ry in (-10, -5, 0, 5):
            for rx in (-5, 0, 5):
                created.append(add_area_light(col, f"AUD_HOUSE_{rx}_{ry}", (ox + rx, oy + ry, 7.65), (ox + rx, oy + ry, 0.0), 420 * 9 / 12, (0.94, 0.96, 1.0), 2.2, 2.2, 115.0))
    elif iid == "classroom":
        # Crisp fluorescent ceiling light panel grid (3x3)
        for ry in (-3.2, 0, 3.2):
            for rx in (-2.7, 0, 2.7):
                created.append(add_area_light(col, f"CLS_CEIL_{rx}_{ry}", (ox + rx, oy + ry, h - 0.22), (ox + rx, oy + ry, 0.0), 220 * 6 / 9, (1.0, 0.98, 0.94), 1.4, 1.2, 125.0))
        # Natural cool-azure daylight streaming from west window wall (x = ox - w/2)
        created.append(add_area_light(col, "CLS_WIN_DAYLIGHT", (ox - w * 0.5 + 0.35, oy, 1.85), (ox + 1.8, oy, 0.9), 420.0, (0.86, 0.94, 1.0), 1.4, d * 0.72, 110.0))
    elif iid == "dorm":
        # Warm overhead ceiling fixture + crisp daylight streaming from north balcony glass door
        created.append(add_area_light(col, "DORM_CEIL_1", (ox, oy - 0.8, h - 0.22), (ox, oy - 0.8, 0.0), 135.0, (1.0, 0.93, 0.82), 1.0, 1.2, 130.0))
        created.append(add_area_light(col, "DORM_CEIL_2", (ox, oy + 1.5, h - 0.22), (ox, oy + 1.5, 0.0), 115.0, (1.0, 0.94, 0.85), 1.0, 1.0, 130.0))
        created.append(add_area_light(col, "DORM_BALCONY_DAY", (ox, oy + d * 0.5 - 0.35, 1.65), (ox, oy - 1.2, 0.8), 320.0, (0.86, 0.94, 1.0), 2.0, 1.9, 108.0))
    elif iid == "canteen":
        # Bright modern dining hall recessed LED panels + window side daylight
        for ry in (-13, -7, -1, 5, 11):
            for rx in (-11, -6, 0, 6, 11):
                created.append(add_area_light(col, f"CAN_CEIL_{rx}_{ry}", (ox + rx, oy + ry, h - 0.24), (ox + rx, oy + ry, 0.0), 340.0 * 12 / 25, (0.98, 0.99, 1.0), 1.8, 1.8, 128.0))
        # Warm service counter strip light along west counter
        created.append(add_area_light(col, "CAN_COUNTER_WARM", (ox - w * 0.5 + 2.2, oy, h - 0.35), (ox - w * 0.5 + 1.2, oy, 0.9), 420.0, (1.0, 0.91, 0.78), 1.2, d * 0.75, 110.0))
    elif iid == "gym":
        # High-bay gymnasium arena LED banks + tall clerestory window light
        for ry in (-6.5, 0.0, 6.5):
            for rx in (-12, -4, 4, 12):
                created.append(add_area_light(col, f"GYM_BAY_{rx}_{ry}", (ox + rx, oy + ry, h - 0.55), (ox + rx, oy + ry, 0.0), 1350.0 * 9 / 12, (1.0, 0.97, 0.92), 2.8, 2.8, 118.0))
        created.append(add_area_light(col, "GYM_CLERESTORY", (ox + w * 0.5 - 0.5, oy, 5.2), (ox - 2.0, oy, 1.0), 1400.0, (0.86, 0.94, 1.0), 2.6, d * 0.76, 112.0))
    elif iid == "art_studio":
        # Gallery track lighting + bright east-facing windows
        for ry in (-3.6, 0.0, 3.6):
            for rx in (-2.6, 0.0, 2.6):
                created.append(add_area_light(col, f"ART_CEIL_{rx}_{ry}", (ox + rx, oy + ry, h - 0.25), (ox + rx, oy + ry, 0.0), 210.0, (0.99, 0.98, 0.96), 1.3, 1.3, 120.0))
        created.append(add_area_light(col, "ART_EAST_WIN", (523.85, 260.2, 2.05), (518.5, 260.2, 1.0), 460.0, (0.87, 0.94, 1.0), d * 0.72, 1.7, 112.0))
    else:  # office
        # Warm reception ceiling downlights + soft north window daylight
        for ry in (-2.25, 2.25):
            for rx in (-1.9, 1.9):
                created.append(add_area_light(col, f"OFF_CEIL_{rx}_{ry}", (ox + rx, oy + ry, h - 0.22), (ox + rx, oy + ry, 0.0), 180.0, (1.0, 0.94, 0.85), 1.2, 1.2, 122.0))
        for x in (598.45, 601.55):
            created.append(add_area_light(col, f"OFF_WIN_DAY_{x}", (x, 264.15, 1.9), (x, 259.0, 0.9), 170.0, (0.88, 0.95, 1.0), 2.4, 1.92, 112.0))

    return created


def _is_emissive_or_glass(mat_name: str) -> str:
    low = mat_name.lower()
    if any(k in low for k in ("glass", "window", "mirror")):
        return "glass"
    if any(k in low for k in ("led", "smartboard", "lamp_glow", "screen")):
        return "emissive"
    return "normal"


def prepare_room_materials_for_bake(room_objs: list[bpy.types.Object], bake_img: bpy.types.Image) -> None:
    """Keep real colors/textures for RGB bounce, make windows translucent, attach active bake node."""
    seen: set[bpy.types.Material] = set()
    for obj in room_objs:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None or mat in seen:
                continue
            seen.add(mat)
            if not mat.use_nodes:
                mat.use_nodes = True
            nt = mat.node_tree
            nodes = nt.nodes
            links = nt.links

            kind = _is_emissive_or_glass(mat.name)
            if kind == "glass":
                nodes.clear()
                out = nodes.new("ShaderNodeOutputMaterial")
                trans = nodes.new("ShaderNodeBsdfTransparent")
                trans.inputs["Color"].default_value = (0.94, 0.96, 0.98, 1.0)
                links.new(trans.outputs["BSDF"], out.inputs["Surface"])
            else:
                # Keep original Base Color / texture link; lower metallic slightly if needed
                # so metallic furniture/legs don't bake pure black diffuse irradiance.
                bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf is not None:
                    if "Metallic" in bsdf.inputs and not bsdf.inputs["Metallic"].is_linked:
                        bsdf.inputs["Metallic"].default_value = min(bsdf.inputs["Metallic"].default_value, 0.25)
                    if "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
                        bsdf.inputs["Roughness"].default_value = max(bsdf.inputs["Roughness"].default_value, 0.45)

            # Remove any stale bake node and attach a fresh active unconnected target image node
            for n in list(nodes):
                if n.name == "CYCLES_INT_BAKE_TARGET":
                    nodes.remove(n)
                n.select = False
            bake_node = nodes.new("ShaderNodeTexImage")
            bake_node.name = "CYCLES_INT_BAKE_TARGET"
            bake_node.image = bake_img
            bake_node.select = True
            nodes.active = bake_node


def unwrap_room_uv2(target_objs: list[bpy.types.Object]) -> dict[str, list[tuple[float, float]]]:
    """Pack clean non-overlapping UV_LIGHTMAP (UV2) across the room's architectural meshes."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target_objs:
        mesh = obj.data
        if mesh.uv_layers:
            mesh.uv_layers[0].active_render = True
        if "UV_LIGHTMAP" in mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers["UV_LIGHTMAP"])
        uv2 = mesh.uv_layers.new(name="UV_LIGHTMAP")
        mesh.uv_layers.active = uv2
        obj.hide_viewport = False
        obj.select_set(True)

    bpy.context.view_layer.objects.active = target_objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        island_margin=0.012,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(
        udim_source="CLOSEST_UDIM",
        rotate=True,
        scale=True,
        margin=0.008,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    uv2_data: dict[str, list[tuple[float, float]]] = {}
    for obj in target_objs:
        uv_layer = obj.data.uv_layers["UV_LIGHTMAP"]
        uv2_data[obj.name] = [(float(d.uv[0]), float(d.uv[1])) for d in uv_layer.data]
    return uv2_data


def postprocess_and_save_rgb_webp(
    blender_img: bpy.types.Image,
    out_webp: Path,
    *,
    p_high: float = 97.5,
    min_floor: float = 0.16,
    gamma_curve: float = 0.72,
    blur_radius: float = 0.5,
) -> dict:
    """Normalize linear Cycles RGB irradiance -> clean 8-bit linear-ready RGB WebP."""
    import numpy as np

    w, h = blender_img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    blender_img.pixels.foreach_get(arr)
    rgba = arr.reshape((h, w, 4))
    rgb = np.flipud(rgba[:, :, :3])
    rgb = np.nan_to_num(rgb, nan=0.0, posinf=0.0, neginf=0.0)
    rgb = np.maximum(rgb, 0.0)

    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    valid = lum[lum > 0.005]
    if valid.size == 0:
        raise RuntimeError(f"Empty interior Cycles bake: {out_webp.name}")
    ref_white = max(float(np.percentile(valid, p_high)), 0.12)

    norm = np.clip(rgb / ref_white, 0.0, 1.0)
    # Soft perceptual roll-off preserving bright light pools & deep contact shadows under furniture
    shaped = min_floor + (1.0 - min_floor) * np.power(norm, gamma_curve)
    u8 = np.clip(np.round(shaped * 255.0), 0, 255).astype(np.uint8)

    raw_npy = TMP_DIR / f"{out_webp.stem}_u8.npy"
    np.save(str(raw_npy), u8)
    py_code = (
        "import sys, numpy as np; from PIL import Image, ImageFilter; "
        "arr = np.load(sys.argv[1]); img = Image.fromarray(arr, mode='RGB'); "
        "r = float(sys.argv[3]); "
        "img = img.filter(ImageFilter.GaussianBlur(radius=r)) if r > 0 else img; "
        "img.save(sys.argv[2], format='WEBP', quality=88, method=6)"
    )
    subprocess.run(["python", "-c", py_code, str(raw_npy), str(out_webp), str(blur_radius)], check=True)
    try:
        raw_npy.unlink()
    except OSError:
        pass

    spread = float(np.mean(np.ptp(shaped, axis=2)))
    return {
        "file": str(out_webp.relative_to(ROOT)).replace("\\", "/"),
        "width": w,
        "height": h,
        "bytes": out_webp.stat().st_size,
        "ref_white": round(ref_white, 4),
        "mean_channel_spread": round(spread, 5),
        "p05": round(float(np.percentile(shaped, 5)), 4),
        "p50": round(float(np.percentile(shaped, 50)), 4),
        "p95": round(float(np.percentile(shaped, 95)), 4),
    }


def collect_interior_export_objects(iid: str) -> list[bpy.types.Object]:
    col = bpy.data.collections.get(f"Interior_{iid}")
    if col is None:
        raise RuntimeError(f"Missing collection Interior_{iid}")
    all_objs: set[bpy.types.Object] = set(col.all_objects)
    for o in list(all_objs):
        p = o.parent
        while p is not None:
            all_objs.add(p)
            p = p.parent
    filtered = [o for o in all_objs if not o.name.startswith("MASTER_") and o.type in ("MESH", "EMPTY")]
    filtered.sort(key=lambda o: o.name)
    return filtered


def main() -> None:
    if not BLEND_PATH.is_file():
        raise SystemExit(f"Missing {BLEND_PATH}")

    interiors_cfg = {item["id"]: item for item in json.loads(INTERIORS_JSON.read_text(encoding="utf-8"))["interiors"]}
    meta_path = OUTPUT / "interior_lightmap_meta.json"
    if meta_path.exists():
        meta_path.unlink()

    t_total = time.time()
    all_uv2: dict[str, dict[str, list[tuple[float, float]]]] = {}
    rooms_meta: dict[str, dict] = {}
    backend = "UNKNOWN"

    # Pass 1: Bake each room in isolation on RTX 5060 OPTIX
    for iid in INTERIOR_IDS:
        t0 = time.time()
        bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
        scene = bpy.context.scene
        backend = configure_cycles_gpu(scene, ROOM_SAMPLES.get(iid, BAKE_SAMPLES))
        set_dim_world(scene)

        # Hide everything except Interior_<iid>
        target_col_name = f"Interior_{iid}"
        for col in bpy.data.collections:
            if col.name == target_col_name:
                col.hide_render = False
                col.hide_viewport = False
            elif col.name == "Interiors":
                col.hide_render = False
                col.hide_viewport = False
            else:
                col.hide_render = True
                col.hide_viewport = True
        for obj in bpy.data.objects:
            if obj.type == "LIGHT":
                obj.hide_render = True
            elif obj.name.upper().startswith("COLLIDE_PROXY_"):
                obj.hide_render = True

        target_col = bpy.data.collections[target_col_name]
        room_meshes = [o for o in target_col.all_objects if o.type == "MESH" and not o.hide_render]
        # Only unique architectural meshes (INTERIOR_*_GROUND + INTERIOR_*_DECOR) receive UV2;
        # instanced CC0 desks/chairs/stools/sofas/piano stay in scene as shadow casters & color bouncers!
        bake_targets = [o for o in room_meshes if o.data.users == 1]
        if not bake_targets:
            raise RuntimeError(f"{iid}: no unique architectural bake targets found")

        light_col = bpy.data.collections.new(f"BakeLights_{iid}")
        scene.collection.children.link(light_col)
        build_room_lights(iid, interiors_cfg[iid], light_col)

        res = ROOM_RES[iid]
        bake_img = bpy.data.images.new(f"INT_{iid.upper()}_GI", width=res, height=res, alpha=False, float_buffer=True)
        prepare_room_materials_for_bake(room_meshes, bake_img)
        uv2_data = unwrap_room_uv2(bake_targets)
        all_uv2[iid] = uv2_data

        bpy.ops.object.select_all(action="DESELECT")
        for obj in bake_targets:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = bake_targets[0]
        bpy.ops.object.bake(type="DIFFUSE")

        out_webp = LIGHTMAP_DIR / f"{iid}_gi.webp"
        stats = postprocess_and_save_rgb_webp(
            bake_img,
            out_webp,
            p_high=97.5,
            min_floor=0.18 if iid == "auditorium" else 0.20,
            gamma_curve=0.68 if iid == "auditorium" else 0.72,
            blur_radius=1.8 if iid == "auditorium" else 1.2,
        )
        stats["targets"] = [o.name for o in bake_targets]
        stats["bake_seconds"] = round(time.time() - t0, 1)
        rooms_meta[iid] = stats
        print(
            f"[int-bake] {iid:12s} res={res} targets={stats['targets']} "
            f"size={stats['bytes']/1024:.1f} KiB spread={stats['mean_channel_spread']} t={stats['bake_seconds']}s"
        )

    # Pass 2: Re-open clean unmodified campus_v2.blend, attach UV2 ONLY, export all 7 staged interior GLBs
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    for iid in INTERIOR_IDS:
        for obj_name, coords in all_uv2[iid].items():
            obj = bpy.data.objects[obj_name]
            mesh = obj.data
            if mesh.uv_layers:
                mesh.uv_layers[0].active = True
                mesh.uv_layers[0].active_render = True
            if "UV_LIGHTMAP" in mesh.uv_layers:
                mesh.uv_layers.remove(mesh.uv_layers["UV_LIGHTMAP"])
            uv2 = mesh.uv_layers.new(name="UV_LIGHTMAP")
            if len(uv2.data) != len(coords):
                raise RuntimeError(f"{iid}/{obj_name}: UV2 loop mismatch {len(uv2.data)} != {len(coords)}")
            for loop_uv, xy in zip(uv2.data, coords):
                loop_uv.uv = xy
            mesh.uv_layers[0].active = True
            mesh.uv_layers[0].active_render = True

        objs = collect_interior_export_objects(iid)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            try:
                o.select_set(True)
            except Exception:
                pass
        active = next((o for o in objs if o.type == "MESH"), objs[0])
        bpy.context.view_layer.objects.active = active

        out_glb = MODELS_DIR / f"{iid}.glb"
        tmp_glb = TMP_DIR / f"{iid}.glb"
        if tmp_glb.exists():
            tmp_glb.unlink()
        bpy.ops.export_scene.gltf(
            filepath=str(tmp_glb),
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
            export_image_format="WEBP",
            export_image_quality=78,
            export_gpu_instances=True,
            export_draco_mesh_compression_enable=False,
        )
        os.replace(tmp_glb, out_glb)
        rooms_meta[iid]["stagedGlbBytes"] = out_glb.stat().st_size
        print(f"[int-export] {iid:12s} staged={out_glb.stat().st_size/1024:.1f} KiB")

    meta = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "backend": backend,
        "samples": BAKE_SAMPLES,
        "encoding": "interior-rgb-v1",
        "total_seconds": round(time.time() - t_total, 1),
        "rooms": rooms_meta,
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[int-bake] ALL 7 INTERIORS DONE in {meta['total_seconds']}s")


if __name__ == "__main__":
    main()
