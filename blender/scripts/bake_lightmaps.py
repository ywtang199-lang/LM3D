"""Offline Cycles OPTIX GPU multi-bounce GI / AO lightmap baker for Lushan Meixihu V2/Route A.

Stages UV2 geometry, ground and architectural WebP atlases and metadata in
.cache/campus/lightmap_preview/. Run node scripts/pack_lightmaps.mjs to
embed them and replace the exterior GLB after inspecting the bake.

Usage:
    D:\\modify\\Blender-5.3.0\\blender.exe -b --factory-startup --python-exit-code 1 ^
        -P blender/scripts/bake_lightmaps.py
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))

BLEND_PATH = ROOT / "blender" / "scenes" / "campus_v2.blend"
OUTPUT = ROOT / ".cache" / "campus" / "lightmap_preview"
MODELS_DIR = OUTPUT / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
EXTERIOR_GLB = MODELS_DIR / "campus_exterior.glb"
LIGHTMAP_DIR = OUTPUT / "lightmaps"
TMP_DIR = ROOT / ".cache" / "campus" / "bake_tmp"

LIGHTMAP_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)

# Campus playable ground bake extent in Blender meters (X=East, Y=North)
GROUND_BOUNDS = (-122.0, 128.0, -120.0, 110.0)  # minX, maxX, minY, maxY (250m x 230m)
GROUND_GRID_X = 250
GROUND_GRID_Y = 230
GROUND_BAKE_RES = 2048
ARCH_BAKE_RES = 3072
BAKE_SAMPLES = 64

# Sample Zone hero architectural meshes receiving 3D UV2 Cycles GI/AO
SAMPLE_ARCH_NAMES = [
    # Main gate & guard booth
    "COLLIDE_GATE_SIGN",
    "COLLIDE_GATE_SIGN_FIN_1",
    "COLLIDE_GATE_SIGN_FIN_2",
    "COLLIDE_GATE_SIGN_FIN_3",
    "COLLIDE_GATE_SIGN_FIN_4",
    "COLLIDE_GATE_BOOTH",
    "COLLIDE_GATE_PLANTER",
    "COLLIDE_GATE_MOTOR_HEAD",
    # Reflecting pool rim & motto boulder
    "COLLIDE_POND_RIM",
    "COLLIDE_POND_MOTTO",
    # B6 Lushan Hall (Main landmark)
    "COLLIDE_B6_SOUTH_MAIN_SHELL",
    "COLLIDE_B6_SOUTH_MAIN_PIERS",
    "COLLIDE_B6_SOUTH_MAIN_PORTAL",
    "COLLIDE_B6_SOUTH_MAIN_DECK",
    "COLLIDE_B1_NORTH_LONG",
    "COLLIDE_E_HALL",
    "COLLIDE_NW_COMPLEX",
    "COLLIDE_BGATE_BOOTH_WALL",
    *(f"COLLIDE_B{block}_TEACHING_{part}" for block in (2, 3)
      for part in ("SHELL", "PIERS", "PORTAL", "DECK")),
    # B5 Lubian Hall
    "COLLIDE_B5_TEACHING_SHELL",
    "COLLIDE_B5_TEACHING_PIERS",
    "COLLIDE_B5_TEACHING_PORTAL",
    "COLLIDE_B5_TEACHING_DECK",
    # B4 Luxue Hall (visible down main courtyard axis)
    "COLLIDE_B4_TEACHING_SHELL",
    "COLLIDE_B4_TEACHING_PIERS",
    "COLLIDE_B4_TEACHING_PORTAL",
    "COLLIDE_B4_TEACHING_DECK",
    # W1-B structures and walkable surfaces with dedicated atlas islands
    "COLLIDE_ANNEX_B2",
    "COLLIDE_BRIDGE_EAST",
    "GROUND_BRIDGE_EAST",
    "DECOR_NW_TERRACE_BASE",
    "GROUND_NW_TERRACE",
    "GROUND_NW_STEPS",
    "GROUND_NW_STAIR_E",
    "GROUND_NW_STAIR_GYM",
    "GROUND_E_HALL_STEPS",
    "GROUND_ROSTRUM_STAIRS",
    "GROUND_ROSTRUM_DECK",
    *(f"GROUND_B{block}_TEACHING_{part}" for block in range(2, 6)
      for part in ("HALL", "STAIR_W", "STAIR_E", "STEPS")),
]

EXTERIOR_ROOT_COLLECTIONS = ("Buildings", "Sports", "Environment", "Meta")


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
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 4.0
    scene.cycles.sample_clamp_indirect = 2.0

    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 16
    if hasattr(scene.render.bake, "margin_type"):
        scene.render.bake.margin_type = "EXTEND"
    return backend


def setup_neutral_sky_world(scene: bpy.types.Scene) -> None:
    """Uniform physical sky-hemisphere dome (no directional sun -> valid across all 3 moods)."""
    world = bpy.data.worlds.new("BakeSkyHemisphere")
    world.use_nodes = True
    scene.world = world
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.05

    tex_coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.0
    e0.color = (0.36, 0.36, 0.35, 1.0)  # subtle ground bounce below horizon
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.52
    e1.color = (0.86, 0.89, 0.94, 1.0)  # bright soft horizon
    e2 = ramp.color_ramp.elements.new(0.88)
    e2.color = (1.0, 1.0, 1.0, 1.0)     # pure bright zenith

    # Map Generated.Z [-1, 1] -> [0, 1]
    map_r = nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -0.35
    map_r.inputs["From Max"].default_value = 0.95
    map_r.inputs["To Min"].default_value = 0.0
    map_r.inputs["To Max"].default_value = 1.0
    map_r.clamp = True

    links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    links.new(sep.outputs["Z"], map_r.inputs["Value"])
    links.new(map_r.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def hide_non_occluders() -> None:
    """Hide interiors, hidden masters, collision proxies, water, mist & preview lights."""
    hide_cols = {"Interiors", "MASTERS_HIDDEN", "PreviewLighting"}
    for col in bpy.data.collections:
        if col.name in hide_cols or col.name.startswith("Interior_"):
            col.hide_render = True
            col.hide_viewport = True

    for obj in bpy.data.objects:
        upper = obj.name.upper()
        if obj.type == "LIGHT":
            obj.hide_render = True
            continue
        if (
            upper.startswith("COLLIDE_PROXY_")
            or upper.startswith("WATER_")
            or upper.startswith("MASTER_")
            or upper.startswith("DECOR_SKYLINE")
            or "MIST" in upper
            or "SPAWN_MAIN" in upper
        ):
            obj.hide_render = True


def _is_glass_material(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in ("glass", "curtain_b6", "window", "water", "mist"))


def _find_foliage_alpha_image(mat: bpy.types.Material):
    if not mat.use_nodes or not mat.node_tree:
        return None
    low = mat.name.lower()
    is_leaf = any(
        k in low
        for k in ("leaf", "leaves", "foliage", "frond", "tree", "shrub", "hedge", "maple", "blossom", "canna", "camphor", "loropetalum")
    )
    if not is_leaf:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            return n.image
    return None


def prepare_diffuse_bounce_materials(bake_img: bpy.types.Image) -> None:
    """Retain source albedo graphs for colour bleeding without baking receiver albedo."""
    for mat in bpy.data.materials:
        if mat is None:
            continue
        if not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links

        leaf_img = _find_foliage_alpha_image(mat)
        is_glass = _is_glass_material(mat.name)

        # Preserve the original UV mapping, texture and tint feeding Base Color.
        bsdf = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
        base = bsdf.inputs["Base Color"] if bsdf else None
        for node in list(nodes):
            if node.type == "OUTPUT_MATERIAL":
                nodes.remove(node)
        out = nodes.new("ShaderNodeOutputMaterial")

        if is_glass:
            trans = nodes.new("ShaderNodeBsdfTransparent")
            trans.inputs["Color"].default_value = (0.94, 0.95, 0.97, 1.0)
            links.new(trans.outputs["BSDF"], out.inputs["Surface"])
        elif leaf_img is not None:
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = leaf_img
            thresh = nodes.new("ShaderNodeMath")
            thresh.operation = "GREATER_THAN"
            thresh.inputs[1].default_value = 0.42
            trans = nodes.new("ShaderNodeBsdfTransparent")
            diff = nodes.new("ShaderNodeBsdfDiffuse")
            links.new(tex.outputs["Color"], diff.inputs["Color"])
            mix = nodes.new("ShaderNodeMixShader")
            links.new(tex.outputs["Alpha"], thresh.inputs[0])
            links.new(thresh.outputs["Value"], mix.inputs["Fac"])
            links.new(trans.outputs["BSDF"], mix.inputs[1])
            links.new(diff.outputs["BSDF"], mix.inputs[2])
            links.new(mix.outputs["Shader"], out.inputs["Surface"])
        else:
            diff = nodes.new("ShaderNodeBsdfDiffuse")
            if base is not None and base.is_linked:
                links.new(base.links[0].from_socket, diff.inputs["Color"])
            else:
                diff.inputs["Color"].default_value = base.default_value if base is not None else mat.diffuse_color
            links.new(diff.outputs["BSDF"], out.inputs["Surface"])

        # Attach active unconnected target image node for Cycles baking
        bake_node = nodes.new("ShaderNodeTexImage")
        bake_node.name = "CYCLES_BAKE_TARGET"
        bake_node.image = bake_img
        bake_node.select = True
        nodes.active = bake_node


def _is_multilevel_ground(name: str) -> bool:
    name = name.upper().split(".", 1)[0]
    return name.startswith("GROUND_") and (
        name.startswith("GROUND_BRIDGE_")
        or "_STAIR_" in name
        or name.endswith("_HALL")
        or name in {"GROUND_ROSTRUM_STAIRS", "GROUND_ROSTRUM_DECK"}
    )


def build_height_snapped_ground_receiver(bake_img: bpy.types.Image) -> bpy.types.Object:
    """Snap 15 mm above terrain. Single-level terraces still supply elevation."""
    ground_objs = [
        o for o in bpy.data.objects
        if o.type == "MESH" and o.name.upper().startswith("GROUND_") and not o.hide_render
        and not _is_multilevel_ground(o.name)
    ]
    # Viewport isolation only: elevated geometry still casts Cycles shadows.
    hidden_state = {}
    for o in bpy.data.objects:
        if o.type == "MESH":
            hidden_state[o.name] = o.hide_viewport
            o.hide_viewport = o not in ground_objs
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    min_x, max_x, min_y, max_y = GROUND_BOUNDS
    nx, ny = GROUND_GRID_X, GROUND_GRID_Y

    bm = bmesh.new()
    verts_grid = []
    hits = 0
    for iy in range(ny + 1):
        v = iy / ny
        wy = min_y + (max_y - min_y) * v
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            wx = min_x + (max_x - min_x) * u
            ok, loc, _nor, _idx, _obj, _mat = bpy.context.scene.ray_cast(
                depsgraph, Vector((wx, wy, 4.5)), Vector((0.0, 0.0, -1.0)), distance=6.5
            )
            if ok and -0.5 <= loc.z <= 4.0:
                wz = loc.z + 0.015
                hits += 1
            else:
                wz = 0.02
            row.append(bm.verts.new((wx, wy, wz)))
        verts_grid.append(row)

    bm.verts.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for iy in range(ny):
        for ix in range(nx):
            v00 = verts_grid[iy][ix]
            v10 = verts_grid[iy][ix + 1]
            v11 = verts_grid[iy + 1][ix + 1]
            v01 = verts_grid[iy + 1][ix]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = False
            coords = [
                (ix / nx, iy / ny),
                ((ix + 1) / nx, iy / ny),
                ((ix + 1) / nx, (iy + 1) / ny),
                (ix / nx, (iy + 1) / ny),
            ]
            for loop, uv in zip(f.loops, coords):
                loop[uv_layer].uv = uv

    # Restore viewport visibility
    for name, was_hidden in hidden_state.items():
        if name in bpy.data.objects:
            bpy.data.objects[name].hide_viewport = was_hidden
    bpy.context.view_layer.update()

    mesh = bpy.data.meshes.new("BAKE_GROUND_RECEIVER")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BAKE_GROUND_RECEIVER", mesh)
    bpy.context.scene.collection.objects.link(obj)
    # Never occlude the scene or bounce on itself
    obj.visible_camera = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_shadow = False

    mat = bpy.data.materials.new("MAT_BAKE_GROUND_RECEIVER")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(diff.outputs["BSDF"], out.inputs["Surface"])
    bake_node = nt.nodes.new("ShaderNodeTexImage")
    bake_node.image = bake_img
    bake_node.select = True
    nt.nodes.active = bake_node
    mesh.materials.append(mat)

    print(f"[bake] ground receiver built: {nx}x{ny} grid, snapped hits={hits}/{(nx+1)*(ny+1)}")
    return obj


def generate_shared_uv2_atlas(target_objs: list[bpy.types.Object]) -> dict[str, list[tuple[float, float]]]:
    """Pack clean non-overlapping UV_LIGHTMAP (UV2) across all Sample Zone architectural objects."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target_objs:
        mesh = obj.data
        # Ensure primary UVMap exists & stays active_render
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
        island_margin=0.014,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(
        udim_source="CLOSEST_UDIM",
        shape_method="AABB",
        rotate=True,
        scale=True,
        margin=0.005,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Capture per-loop UV2 coordinates so we can transfer them verbatim onto clean campus_v2.blend
    uv2_data: dict[str, list[tuple[float, float]]] = {}
    for obj in target_objs:
        uv_layer = obj.data.uv_layers["UV_LIGHTMAP"]
        uv2_data[obj.name] = [(float(d.uv[0]), float(d.uv[1])) for d in uv_layer.data]
    print(f"[bake] packed UV_LIGHTMAP across {len(target_objs)} Sample Zone meshes", flush=True)
    return uv2_data


def postprocess_and_save_webp(
    blender_img: bpy.types.Image,
    out_webp: Path,
    *,
    p_high: float,
    min_floor: float,
    gamma_curve: float,
    blur_radius: float = 0.0,
) -> dict:
    """Normalize linear Cycles irradiance buffer -> crisp 8-bit WebP lightmap with zero clipping."""
    import subprocess
    import numpy as np

    w, h = blender_img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    blender_img.pixels.foreach_get(arr)
    rgba = arr.reshape((h, w, 4))
    # Flip vertically because Blender stores row 0 at bottom, PNG/WebP stores row 0 at top.
    rgb = np.flipud(rgba[:, :, :3])

    # Compute luminance of valid lit pixels to normalize open-sky radiance cleanly to 1.0
    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    valid = lum[lum > 0.01]
    if valid.size == 0 or not np.isfinite(lum).all():
        raise RuntimeError(f"Invalid Cycles bake: {out_webp.name}")
    ref_white = float(np.percentile(valid, p_high))
    ref_white = max(ref_white, 0.25)

    norm = np.clip(rgb / ref_white, 0.0, 1.0)
    # Apply gentle perceptual curve + floor so deep corners stay rich & readable, not pitch black
    shaped = min_floor + (1.0 - min_floor) * np.power(norm, gamma_curve)
    # Store the full RGB irradiance response in linear space. The runtime
    # multiplies by the receiver albedo and the current sky lighting once.
    balanced = shaped
    u8 = np.clip(np.round(balanced * 255.0), 0, 255).astype(np.uint8)

    raw_npy = TMP_DIR / f"{out_webp.stem}_u8.npy"
    np.save(str(raw_npy), u8)
    py_code = (
        "import sys, numpy as np; from PIL import Image, ImageFilter; "
        "arr = np.load(sys.argv[1]); img = Image.fromarray(arr, mode='RGB'); "
        "r = float(sys.argv[3]); "
        "img = img.filter(ImageFilter.GaussianBlur(radius=r)) if r > 0 else img; "
        "img.save(sys.argv[2], format='WEBP', quality=75, method=6)"
    )
    subprocess.run(["python", "-c", py_code, str(raw_npy), str(out_webp), str(blur_radius)], check=True)
    try:
        raw_npy.unlink()
    except OSError:
        pass

    stats = {
        "file": str(out_webp.relative_to(ROOT)).replace("\\", "/"),
        "width": w,
        "height": h,
        "bytes": out_webp.stat().st_size,
        "mean_channel_spread": round(float(np.mean(np.ptp(balanced, axis=2))), 5),
        "ref_white": round(ref_white, 4),
        "p05": round(float(np.percentile(balanced, 5)), 4),
        "p50": round(float(np.percentile(balanced, 50)), 4),
        "p95": round(float(np.percentile(balanced, 95)), 4),
    }
    print(f"[bake] saved {stats['file']} ({stats['bytes']/1024:.1f} KiB) | stats={stats}")
    return stats


def collect_exterior_objects() -> list[bpy.types.Object]:
    all_objs: set[bpy.types.Object] = set()
    for name in EXTERIOR_ROOT_COLLECTIONS:
        col = bpy.data.collections.get(name)
        if col is None:
            continue
        for o in col.all_objects:
            all_objs.add(o)
    for o in list(all_objs):
        p = o.parent
        while p is not None:
            all_objs.add(p)
            p = p.parent
    filtered = [o for o in all_objs if not o.name.startswith("MASTER_") and o.type in ("MESH", "EMPTY")]
    filtered.sort(key=lambda o: o.name)
    return filtered


def reexport_exterior_with_uv2(uv2_data: dict[str, list[tuple[float, float]]]) -> int:
    """Re-open unmodified campus_v2.blend, attach UV_LIGHTMAP (TEXCOORD_1) only, export GLB."""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    attached = 0
    for name, coords in uv2_data.items():
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            raise RuntimeError(f"Expected Sample Zone mesh missing in campus_v2.blend: {name}")
        mesh = obj.data
        if mesh.uv_layers:
            mesh.uv_layers[0].active = True
            mesh.uv_layers[0].active_render = True
        if "UV_LIGHTMAP" in mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers["UV_LIGHTMAP"])
        uv2 = mesh.uv_layers.new(name="UV_LIGHTMAP")
        if len(uv2.data) != len(coords):
            raise RuntimeError(f"UV2 loop mismatch on {name}: {len(uv2.data)} != {len(coords)}")
        for loop_uv, xy in zip(uv2.data, coords):
            loop_uv.uv = xy
        # Keep primary UVMap active so glTF TEXCOORD_0 stays primary and UV_LIGHTMAP exports as TEXCOORD_1
        mesh.uv_layers[0].active = True
        mesh.uv_layers[0].active_render = True
        attached += 1

    # Save a sibling .blend for inspection without mutating campus_v2.blend
    baked_blend = OUTPUT / "campus_v2_uv2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(baked_blend))

    exterior_objs = collect_exterior_objects()
    bpy.ops.object.select_all(action="DESELECT")
    for o in exterior_objs:
        try:
            o.select_set(True)
        except Exception:
            pass
    active = next((o for o in exterior_objs if o.type == "MESH"), exterior_objs[0])
    bpy.context.view_layer.objects.active = active

    tmp_glb = TMP_DIR / "campus_exterior.glb"
    if tmp_glb.exists():
        tmp_glb.unlink()

    t0 = time.time()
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
    size = tmp_glb.stat().st_size
    os.replace(tmp_glb, EXTERIOR_GLB)
    print(
        f"[bake] re-exported campus_exterior.glb with UV2 on {attached} meshes: "
        f"{size / (1024 * 1024):.2f} MiB ({size:,} B) in {time.time() - t0:.1f}s"
    )
    return size


def main() -> None:
    if not BLEND_PATH.is_file():
        raise SystemExit(f"Missing {BLEND_PATH}; run build_campus.py first.")

    # An interrupted bake must not leave a previous success marker.
    (LIGHTMAP_DIR / "lightmap_meta.json").unlink(missing_ok=True)
    t_total = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    scene = bpy.context.scene
    backend = configure_cycles_gpu(scene, BAKE_SAMPLES)
    print(f"[bake] Cycles backend={backend} samples={BAKE_SAMPLES}")

    setup_neutral_sky_world(scene)
    hide_non_occluders()

    # 1) Create target images
    img_ground = bpy.data.images.new(
        "CAMPUS_GROUND_AO", width=GROUND_BAKE_RES, height=GROUND_BAKE_RES, alpha=False, float_buffer=True
    )
    img_arch = bpy.data.images.new(
        "SAMPLE_ARCH_AO", width=ARCH_BAKE_RES, height=ARCH_BAKE_RES, alpha=False, float_buffer=True
    )

    # Prepare textured bounce materials, glass and cutout foliage (targeting img_arch initially)
    prepare_diffuse_bounce_materials(img_arch)

    # 2) Bake Campus-Wide Ground GI/AO Map (world-XZ height-snapped receiver)
    t0 = time.time()
    ground_receiver = build_height_snapped_ground_receiver(img_ground)
    bpy.ops.object.select_all(action="DESELECT")
    ground_receiver.select_set(True)
    bpy.context.view_layer.objects.active = ground_receiver
    scene.render.bake.margin = 4
    bpy.ops.object.bake(type="DIFFUSE")
    print(f"[bake] ground bake finished in {time.time() - t0:.1f}s")
    ground_stats = postprocess_and_save_webp(
        img_ground,
        LIGHTMAP_DIR / "campus_ground_ao.webp",
        p_high=97.0,
        min_floor=0.22,
        gamma_curve=0.92,
        blur_radius=0.8,
    )
    # Remove ground receiver before architectural bake
    bpy.data.objects.remove(ground_receiver, do_unlink=True)

    # 3) Bake Sample Zone Architectural 3D UV2 GI/AO Atlas
    target_objs = [
        obj for obj in collect_exterior_objects()
        if obj.type == "MESH" and (obj.name in SAMPLE_ARCH_NAMES or _is_multilevel_ground(obj.name))
    ]
    if not target_objs:
        raise RuntimeError("No exterior architectural lightmap receivers found")

    print(f"[bake] Unwrapping {len(target_objs)} meshes", flush=True)
    uv2_data = generate_shared_uv2_atlas(target_objs)
    t1 = time.time()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = target_objs[0]
    scene.render.bake.margin = 8
    bpy.ops.object.bake(type="DIFFUSE", uv_layer="UV_LIGHTMAP")
    print(f"[bake] sample arch bake finished in {time.time() - t1:.1f}s")
    arch_stats = postprocess_and_save_webp(
        img_arch,
        LIGHTMAP_DIR / "sample_arch_ao.webp",
        p_high=98.0,
        min_floor=0.24,
        gamma_curve=0.78,
        blur_radius=0.4,
    )

    # 4) Attach UV2 to clean campus_v2.blend and re-export campus_exterior.glb
    glb_bytes = reexport_exterior_with_uv2(uv2_data)

    meta = {
        "encoding": "rgb-linear-v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "backend": backend,
        "samples": BAKE_SAMPLES,
        "groundBoundsBlender": {
            "minX": GROUND_BOUNDS[0],
            "maxX": GROUND_BOUNDS[1],
            "minY": GROUND_BOUNDS[2],
            "maxY": GROUND_BOUNDS[3],
        },
        "groundMap": ground_stats,
        "sampleArchMap": arch_stats,
        # pack_lightmaps assigns planar UV2 only to GROUND_* outside this list.
        "sampleArchMeshes": list(uv2_data),
        "exteriorGlbBytes": glb_bytes,
    }
    (LIGHTMAP_DIR / "lightmap_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[bake] ALL DONE in {time.time() - t_total:.1f}s")


if __name__ == "__main__":
    main()
