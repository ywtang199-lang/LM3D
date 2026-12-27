"""Hybrid CC0 Poly Haven 1K PBR + botanical alpha-cutout + procedural signage material library for Blender 5.3."""
from __future__ import annotations

from pathlib import Path
import bpy

TEX_DIR = Path(__file__).resolve().parents[2] / "assets" / "textures"
CC0_DIR = TEX_DIR / "cc0"
FOLIAGE_DIR = TEX_DIR / "foliage"


def _get_principled(mat: bpy.types.Material):
    if mat.node_tree is None:
        mat.use_nodes = True
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            return node
    node = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    out = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None:
        out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(node.outputs["BSDF"], out.inputs["Surface"])
    return node


def _set_input(node, name: str, value) -> None:
    if name in node.inputs:
        node.inputs[name].default_value = value


def make_solid_mat(
    name: str,
    color: tuple[float, float, float],
    roughness: float = 0.68,
    metallic: float = 0.0,
    alpha: float = 1.0,
    emission: tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    _set_input(bsdf, "Base Color", (color[0], color[1], color[2], 1.0))
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    if alpha < 1.0:
        _set_input(bsdf, "Alpha", alpha)
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = "BLEND"
            except Exception:
                pass
    if emission is not None and emission_strength > 0.0:
        _set_input(bsdf, "Emission Color", (emission[0], emission[1], emission[2], 1.0))
        _set_input(bsdf, "Emission Strength", emission_strength)
    return mat


def make_textured_mat(
    name: str,
    tex_file: str,
    roughness: float = 0.72,
    metallic: float = 0.0,
    alpha: float = 1.0,
    emission_strength: float = 0.0,
    normal_file: str | None = None,
    normal_strength: float = 0.55,
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    path = TEX_DIR / tex_file
    if path.exists():
        img = bpy.data.images.load(str(path), check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
            links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            _set_input(bsdf, "Emission Strength", emission_strength)

    if normal_file:
        npath = TEX_DIR / normal_file
        if npath.exists():
            nimg = bpy.data.images.load(str(npath), check_existing=True)
            nimg.colorspace_settings.name = "Non-Color"
            try:
                nimg.pack()
            except Exception:
                pass
            ntex = nodes.new("ShaderNodeTexImage")
            ntex.image = nimg
            nmap = nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
            links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    if alpha < 1.0:
        _set_input(bsdf, "Alpha", alpha)
    return mat


def make_cc0_pbr_mat(
    name: str,
    cc0_key: str,
    fallback_tex: str,
    fallback_normal: str | None = None,
    normal_strength: float = 0.85,
    roughness_fallback: float = 0.78,
    metallic: float = 0.0,
    diff_override: str | None = None,
    base_color_override: tuple[float, float, float] | None = None,
) -> bpy.types.Material:
    """Load real CC0 Poly Haven 1K PBR set (Diffuse + Normal + Roughness), falling back gracefully."""
    diff_path = CC0_DIR / (diff_override if diff_override else f"{cc0_key}_diff.jpg")
    nor_path = CC0_DIR / f"{cc0_key}_nor.jpg"
    rough_path = CC0_DIR / f"{cc0_key}_rough.jpg"
    if base_color_override is None and not diff_path.exists():
        return make_textured_mat(name, fallback_tex, roughness=roughness_fallback, metallic=metallic, normal_file=fallback_normal, normal_strength=normal_strength * 0.65)

    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    if base_color_override is not None:
        _set_input(bsdf, "Base Color", (base_color_override[0], base_color_override[1], base_color_override[2], 1.0))
    else:
        dimg = bpy.data.images.load(str(diff_path), check_existing=True)
        try:
            dimg.pack()
        except Exception:
            pass
        dtex = nodes.new("ShaderNodeTexImage")
        dtex.image = dimg
        links.new(dtex.outputs["Color"], bsdf.inputs["Base Color"])

    if nor_path.exists():
        nimg = bpy.data.images.load(str(nor_path), check_existing=True)
        nimg.colorspace_settings.name = "Non-Color"
        try:
            nimg.pack()
        except Exception:
            pass
        ntex = nodes.new("ShaderNodeTexImage")
        ntex.image = nimg
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if rough_path.exists():
        rimg = bpy.data.images.load(str(rough_path), check_existing=True)
        rimg.colorspace_settings.name = "Non-Color"
        try:
            rimg.pack()
        except Exception:
            pass
        rtex = nodes.new("ShaderNodeTexImage")
        rtex.image = rimg
        links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        _set_input(bsdf, "Roughness", roughness_fallback)

    _set_input(bsdf, "Metallic", metallic)
    return mat


def make_textured_detail_pbr_mat(
    name: str,
    base_tex_file: str,
    detail_cc0_key: str,
    uv_scale: tuple[float, float] = (24.0, 24.0),
    normal_strength: float = 0.45,
    roughness_fallback: float = 0.72,
    metallic: float = 0.0,
) -> bpy.types.Material:
    """Keep a 1x1 original Base Color map untouched while tiling CC0 micro normal/roughness via KHR_texture_transform."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bpath = TEX_DIR / base_tex_file
    if bpath.exists():
        bimg = bpy.data.images.load(str(bpath), check_existing=True)
        try:
            bimg.pack()
        except Exception:
            pass
        btex = nodes.new("ShaderNodeTexImage")
        btex.image = bimg
        # Intentionally NO Mapping node on Base Color so markings stay 1x1 un-resampled!
        links.new(btex.outputs["Color"], bsdf.inputs["Base Color"])

    nor_path = CC0_DIR / f"{detail_cc0_key}_nor.jpg"
    rough_path = CC0_DIR / f"{detail_cc0_key}_rough.jpg"
    if nor_path.exists() or rough_path.exists():
        tc = nodes.new("ShaderNodeTexCoord")
        mp = nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (float(uv_scale[0]), float(uv_scale[1]), 1.0)
        links.new(tc.outputs["UV"], mp.inputs["Vector"])

        if nor_path.exists():
            nimg = bpy.data.images.load(str(nor_path), check_existing=True)
            nimg.colorspace_settings.name = "Non-Color"
            try:
                nimg.pack()
            except Exception:
                pass
            ntex = nodes.new("ShaderNodeTexImage")
            ntex.image = nimg
            ntex.extension = "REPEAT"
            links.new(mp.outputs["Vector"], ntex.inputs["Vector"])
            nmap = nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
            links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        if rough_path.exists():
            rimg = bpy.data.images.load(str(rough_path), check_existing=True)
            rimg.colorspace_settings.name = "Non-Color"
            try:
                rimg.pack()
            except Exception:
                pass
            rtex = nodes.new("ShaderNodeTexImage")
            rtex.image = rimg
            rtex.extension = "REPEAT"
            links.new(mp.outputs["Vector"], rtex.inputs["Vector"])
            links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
        else:
            _set_input(bsdf, "Roughness", roughness_fallback)
    else:
        _set_input(bsdf, "Roughness", roughness_fallback)

    _set_input(bsdf, "Metallic", metallic)
    return mat


def make_foliage_card_mat(
    name: str,
    card_file: str,
    roughness: float = 0.62,
    alpha_cutoff: float = 0.42,
) -> bpy.types.Material:
    """Crisp double-sided alpha-cutout (MASK) botanical leaf-spray material."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = False
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    path = FOLIAGE_DIR / card_file
    if path.exists():
        img = bpy.data.images.load(str(path), check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = img
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        thresh = nodes.new("ShaderNodeMath")
        thresh.operation = "GREATER_THAN"
        thresh.inputs[1].default_value = alpha_cutoff
        links.new(tex.outputs["Alpha"], thresh.inputs[0])
        links.new(thresh.outputs["Value"], bsdf.inputs["Alpha"])

    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", 0.0)
    return mat


def configure_leaf_mask_material(mat: bpy.types.Material, cutoff: float = 0.42) -> bpy.types.Material:
    """Force a material to behave as a crisp double-sided alpha-cutout (glTF MASK) leaf material.

    The Blender glTF exporter derives ``alphaMode: MASK`` + ``alphaCutoff`` from a
    ``Math: GREATER_THAN(alpha, cutoff) -> Principled.Alpha`` node and ``doubleSided``
    from ``use_backface_culling = False``. Existing project foliage-card materials are
    left untouched when they already follow this pattern.
    """
    mat.use_backface_culling = False
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    alpha_in = bsdf.inputs.get("Alpha")
    if alpha_in is None:
        return mat
    alpha_src = None
    if alpha_in.is_linked:
        src_socket = alpha_in.links[0].from_socket
        # Already wired through a clip math node?
        node = src_socket.node
        if node.type == "MATH" and node.operation in ("GREATER_THAN", "ROUND"):
            if node.operation == "GREATER_THAN" and len(node.inputs) > 1 and not node.inputs[1].is_linked:
                node.inputs[1].default_value = cutoff
            return mat
        if node.type == "TEX_IMAGE" and node.image is not None:
            alpha_src = node.outputs["Alpha"]
    if alpha_src is None:
        # Find the base-color image texture upstream of Principled Base Color.
        base_in = bsdf.inputs.get("Base Color")
        if base_in is not None and base_in.is_linked:
            n = base_in.links[0].from_node
            if n.type == "TEX_IMAGE" and n.image is not None:
                alpha_src = n.outputs["Alpha"]
    if alpha_src is None:
        # No usable texture alpha: opaque material, leave alpha at 1.0.
        return mat
    thresh = nodes.new("ShaderNodeMath")
    thresh.operation = "GREATER_THAN"
    thresh.inputs[1].default_value = float(cutoff)
    links.new(alpha_src, thresh.inputs[0])
    links.new(thresh.outputs["Value"], alpha_in)
    return mat


def make_leaf_card_variant_mat(
    name: str,
    card_file: str,
    roughness: float = 0.62,
    alpha_cutoff: float = 0.42,
    tint_rgb: tuple[float, float, float] | None = None,
    tint_mix: float = 0.0,
) -> bpy.types.Material:
    """Alpha-cutout botanical card material loaded from ``assets/textures/foliage``.

    Images are shared via ``check_existing=True`` (deduplicated datablocks). Optional
    ``tint_rgb``/``tint_mix`` bakes a color-graded copy into
    ``.cache/campus/_masters_tex/`` so the exported glTF keeps a clean
    ``Texture -> Base Color`` link (no exporter-unsupported Mix nodes).
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = False
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    src_path = FOLIAGE_DIR / card_file
    if tint_rgb is not None and tint_mix > 0.0 and src_path.exists():
        src_path = bake_tinted_texture_file(str(src_path), tint_rgb, tint_mix, 512, f"card_{name}")
    if src_path.exists():
        img = bpy.data.images.load(str(src_path), check_existing=True)
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = img
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        thresh = nodes.new("ShaderNodeMath")
        thresh.operation = "GREATER_THAN"
        thresh.inputs[1].default_value = alpha_cutoff
        links.new(tex.outputs["Alpha"], thresh.inputs[0])
        links.new(thresh.outputs["Value"], bsdf.inputs["Alpha"])
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", 0.0)
    return mat


def bake_tinted_texture_file(
    src_path: str,
    tint_rgb: tuple[float, float, float],
    mix_factor: float,
    max_dim: int,
    cache_key: str,
) -> "Path":
    """Bake a resized, color-tinted copy of a texture into ``.cache/campus/_masters_tex``.

    Uses only Blender's bundled numpy + Image API (works inside Blender's Python).
    Pixel values are raw sRGB for byte images, matching PIL exactly; alpha is preserved.
    Returns the cached output path (or the source path if baking is unavailable).
    """
    from pathlib import Path
    import numpy as np

    src = Path(src_path)
    cache_dir = Path(__file__).resolve().parents[2] / ".cache" / "campus" / "_masters_tex"
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_key = "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in cache_key)
    out = cache_dir / f"{safe_key}_{max_dim}.png"
    if out.exists() and out.stat().st_size > 64:
        return out
    try:
        img = bpy.data.images.load(str(src), check_existing=False)
        w, h = int(img.size[0]), int(img.size[1])
        if w <= 0 or h <= 0:
            bpy.data.images.remove(img)
            return src
        buf = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        px = buf.reshape(h, w, 4)
        # Resize (power-of-two box filter for common 1024 -> 512 / 2048 -> 1024 cases).
        tw, th = w, h
        if max(w, h) > max_dim:
            if w == h and w % max_dim == 0:
                f = w // max_dim
                px = px.reshape(max_dim, f, max_dim, f, 4).mean(axis=(1, 3))
                tw = th = max_dim
            else:
                scale = max_dim / float(max(w, h))
                tw, th = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
                yi = np.clip((np.arange(th) * (h / th)).astype(np.int32), 0, h - 1)
                xi = np.clip((np.arange(tw) * (w / tw)).astype(np.int32), 0, w - 1)
                px = px[np.ix_(yi, xi)]
        tint = np.array([tint_rgb[0], tint_rgb[1], tint_rgb[2]], dtype=np.float32)
        m = float(max(0.0, min(1.0, mix_factor)))
        px[..., :3] = px[..., :3] * (1.0 - m) + tint[None, None, :] * m
        px[..., :3] = np.clip(px[..., :3], 0.0, 1.0)
        px[..., 3] = np.clip(px[..., 3], 0.0, 1.0)
        ni = bpy.data.images.new(f"##bake:{safe_key}##", tw, th, alpha=True, float_buffer=False)
        ni.colorspace_settings.name = "sRGB"
        ni.pixels.foreach_set(px.reshape(-1))
        ni.filepath_raw = str(out)
        ni.file_format = "PNG"
        ni.save()
        bpy.data.images.remove(img)
        bpy.data.images.remove(ni)
        return out
    except Exception as exc:  # noqa: BLE001
        print(f"[bake_tinted_texture_file] WARN {cache_key}: {exc}")
        return src


def make_baked_pbr_mat(
    name: str,
    diffuse_path: str | Path | None,
    normal_path: str | Path | None = None,
    roughness: float = 0.68,
    metallic: float = 0.0,
    normal_strength: float = 0.7,
    fixed_color: tuple[float, float, float] | None = None,
    max_dim: int = 512,
) -> bpy.types.Material:
    """Create a clean exporter-friendly Principled material from cached texture files.

    Either a fixed base color or an sRGB diffuse texture (scaled to ``max_dim`` via a
    baked copy in the cache) is wired directly to Base Color; normal maps stay wired
    through a Normal Map node so the glTF exporter keeps full PBR detail.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    from pathlib import Path

    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    if fixed_color is not None:
        _set_input(bsdf, "Base Color", (fixed_color[0], fixed_color[1], fixed_color[2], 1.0))
    elif diffuse_path is not None and Path(diffuse_path).exists():
        baked = bake_tinted_texture_file(str(diffuse_path), (0, 0, 0), 0.0, max_dim, f"pbr_{name}")
        img = bpy.data.images.load(str(baked), check_existing=True)
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = img
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        _set_input(bsdf, "Base Color", (0.6, 0.6, 0.6, 1.0))
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    if normal_path is not None and Path(normal_path).exists():
        nimg = bpy.data.images.load(str(normal_path), check_existing=True)
        try:
            nimg.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        if max(nimg.size) > max_dim:
            try:
                nimg.scale(max_dim, max_dim)
                nimg.pack()
            except Exception:
                pass
        ntex = nodes.new("ShaderNodeTexImage")
        ntex.image = nimg
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def shrink_image_datablock(img: bpy.types.Image, max_dim: int) -> bool:
    """Resize a loaded Blender image in memory to <= ``max_dim`` so WEBP export stays small."""
    try:
        w, h = int(img.size[0]), int(img.size[1])
        if w <= 0 or h <= 0 or max(w, h) <= max_dim:
            return False
        if w >= h:
            nw, nh = max_dim, max(1, int(round(h * (max_dim / float(w)))))
        else:
            nh, nw = max_dim, max(1, int(round(w * (max_dim / float(h)))))
        img.scale(nw, nh)
        return True
    except Exception:
        return False


def create_material_library() -> dict[str, bpy.types.Material]:
    return {
        # Building masonry & stone — real CC0 Poly Haven 1K PBR sets (Albedo + Normal + Roughness)!
        # V3 Phase E1: modern slim split-face terracotta facing brick (procedural 1024^2, 245 x 60 mm unit).
        "brick_warm": make_textured_mat("mat_brick_warm", "brick_lushan_warm.png", roughness=0.78, normal_file="brick_lushan_warm_n.png", normal_strength=0.42),
        "brick_dark": make_textured_mat("mat_brick_dark", "brick_lushan_dark.png", roughness=0.78, normal_file="brick_lushan_dark_n.png", normal_strength=0.42),
        "stone_light": make_cc0_pbr_mat("mat_stone_light", "stone_light", "stone_light.png", "stone_light_n.png", normal_strength=0.55, roughness_fallback=0.68),
        "stone_warm": make_cc0_pbr_mat("mat_stone_warm", "stone_warm", "stone_warm.png", None, normal_strength=0.58, roughness_fallback=0.72),
        "concrete_dark": make_cc0_pbr_mat("mat_concrete_dark", "concrete_clean", "stone_light.png", None, normal_strength=0.50, roughness_fallback=0.88),
        "wood_trim": make_cc0_pbr_mat("mat_wood_trim", "pavilion_roof", "stone_warm.png", None, normal_strength=0.70, roughness_fallback=0.72),
        "navy_accent": make_solid_mat("mat_navy_accent", (0.09, 0.22, 0.36), roughness=0.38, metallic=0.25),
        # Glass & frames — crisp low roughness so real sunny-sky HDRI reflects clouds & blue sky!
        "glass_blue": make_textured_mat("mat_glass_blue", "window_glass.png", roughness=0.06, metallic=0.55),
        "curtain_b6": make_textured_mat("mat_curtain_b6", "curtain_b6.png", roughness=0.06, metallic=0.50),
        "glass_rail": make_solid_mat("mat_glass_rail", (0.62, 0.78, 0.86), roughness=0.08, metallic=0.14, alpha=0.24),
        "metal_dark": make_cc0_pbr_mat("mat_metal_dark", "metal_coated", "stone_light.png", None, normal_strength=0.22, roughness_fallback=0.34, metallic=0.74),
        "bin_frame": make_cc0_pbr_mat("mat_bin_frame", "metal_coated", "stone_light.png", None, normal_strength=0.22, roughness_fallback=0.42, metallic=0.45, base_color_override=(0.14, 0.16, 0.19)),
        "metal_white": make_solid_mat("mat_metal_white", (0.87, 0.88, 0.89), roughness=0.30, metallic=0.45),
        "roof_dark": make_cc0_pbr_mat("mat_roof_dark", "roof_slate", "stone_light.png", None, normal_strength=0.65, roughness_fallback=0.42, metallic=0.35),
        "roof_slab": make_cc0_pbr_mat("mat_roof_slab", "concrete_clean", "stone_light.png", None, normal_strength=0.36, roughness_fallback=0.86, diff_override="roof_slab_diff.jpg"),
        "gate_basalt_wet": make_cc0_pbr_mat("mat_gate_basalt_wet", "basalt_slate", "stone_light.png", None, normal_strength=0.48, roughness_fallback=0.34, metallic=0.02),
        "gate_slate": make_cc0_pbr_mat("mat_gate_slate", "basalt_slate", "stone_light.png", None, normal_strength=0.48, roughness_fallback=0.34, metallic=0.03),
        "solar_panel": make_textured_mat("mat_solar_panel", "solar_panel.png", roughness=0.14, metallic=0.65),
        # Ground, roads & landscape — real CC0 Poly Haven 1K PBR sets!
        # V3 Phase E1: bright two-tone light-granite striped courtyard paving (procedural 1024^2).
        "paving_courtyard": make_textured_mat("mat_paving_courtyard", "paving_courtyard.png", roughness=0.66, normal_file="paving_courtyard_n.png", normal_strength=0.35),
        "paving_red": make_cc0_pbr_mat("mat_paving_red", "paving_red_brick", "paving_red_brick.png", "paving_red_brick_n.png", normal_strength=0.80),
        "asphalt": make_cc0_pbr_mat("mat_asphalt", "asphalt", "asphalt_road.png", None, normal_strength=0.85, roughness_fallback=0.90),
        "road_line": make_solid_mat("mat_road_line", (0.90, 0.90, 0.88), roughness=0.72),
        "lawn": make_cc0_pbr_mat("mat_lawn", "lawn", "lawn_green.png", None, normal_strength=0.85, roughness_fallback=0.92),
        "sandpit": make_solid_mat("mat_sandpit", (0.80, 0.72, 0.56), roughness=0.94),
        "outer_ground": make_solid_mat("mat_outer_ground", (0.36, 0.43, 0.34), roughness=0.95),
        # Sports — original 1x1 markings untouched + KHR_texture_transform micro normal/roughness
        "turf_pitch": make_textured_detail_pbr_mat("mat_turf_pitch", "turf_pitch.png", "lawn", uv_scale=(56.0, 84.0), normal_strength=0.68, roughness_fallback=0.88),
        "track_red": make_textured_detail_pbr_mat("mat_track_red", "track_red.png", "track_epdm", uv_scale=(64.0, 64.0), normal_strength=0.78, roughness_fallback=0.72),
        "apron_blue": make_cc0_pbr_mat("mat_apron_blue", "track_epdm", "stone_light.png", None, normal_strength=0.42, roughness_fallback=0.68),
        "court_blue": make_textured_detail_pbr_mat("mat_court_blue", "basketball_court.png", "track_epdm", uv_scale=(32.0, 56.0), normal_strength=0.55, roughness_fallback=0.66),
        "bleacher_blue": make_solid_mat("mat_bleacher_blue", (0.12, 0.36, 0.72), roughness=0.42),
        # V3 Phase E1: brightened translucent white tensile membrane for the gull-wing rostrum canopy.
        "canopy_white": make_solid_mat("mat_canopy_white", (0.96, 0.95, 0.91), roughness=0.52, emission=(0.96, 0.95, 0.92), emission_strength=0.06),
        "hoop_green": make_solid_mat("mat_hoop_green", (0.14, 0.42, 0.24), roughness=0.36, metallic=0.45),
        "rim_orange": make_solid_mat("mat_rim_orange", (0.86, 0.32, 0.12), roughness=0.35, metallic=0.45),
        "backboard": make_textured_mat("mat_backboard", "backboard.png", roughness=0.14, metallic=0.15, alpha=0.88),
        "goal_net": make_solid_mat("mat_goal_net", (0.94, 0.96, 0.98), roughness=0.55, alpha=0.22),
        # Landmarks & signs
        "school_sign": make_textured_mat("mat_school_sign", "school_sign_wall.png", roughness=0.58),
        "motto_wall": make_textured_mat("mat_motto_wall", "motto_wall.png", roughness=0.58),
        "motto_boulder": make_textured_mat("mat_motto_boulder", "motto_boulder.png", roughness=0.86),
        "motto_ink": make_solid_mat("mat_motto_ink", (0.05, 0.22, 0.56), roughness=0.38, metallic=0.06),
        # V3 Phase E1: 3D extruded cobalt-metal official 1#-8# building plaques (no frame, no backdrop).
        "plaque_blue_face": make_solid_mat("mat_plaque_blue_face", (0.012, 0.098, 0.485), roughness=0.26, metallic=0.35),
        "plaque_blue_side": make_solid_mat("mat_plaque_blue_side", (0.004, 0.013, 0.034), roughness=0.45, metallic=0.45),
        "stone_fluted": make_textured_mat("mat_stone_fluted", "stone_fluted.png", roughness=0.60),
        "corridor_gallery": make_textured_mat("mat_corridor_gallery", "corridor_gallery.png", roughness=0.70),
        "shutter_door": make_textured_mat("mat_shutter_door", "shutter_door.png", roughness=0.38, metallic=0.68),
        "danxia_rock": make_cc0_pbr_mat("mat_danxia_rock", "danxia_rock", "stone_warm.png", None, normal_strength=1.0, roughness_fallback=0.90),
        "danxia_dark": make_solid_mat("mat_danxia_dark", (0.44, 0.25, 0.17), roughness=0.92),
        "deer_orange": make_solid_mat("mat_deer_orange", (0.82, 0.42, 0.16), roughness=0.50),
        "loropetalum": make_solid_mat("mat_loropetalum", (0.30, 0.14, 0.22), roughness=0.84),
        "maple_red": make_solid_mat("mat_maple_red", (0.58, 0.20, 0.16), roughness=0.78),
        "pavilion_roof": make_cc0_pbr_mat("mat_pavilion_roof", "pavilion_roof", "stone_warm.png", None, normal_strength=0.90, roughness_fallback=0.76),
        "couplet_black": make_solid_mat("mat_couplet_black", (0.10, 0.08, 0.07), roughness=0.48),
        "notice_board": make_textured_mat("mat_notice_board", "notice_board.png", roughness=0.34),
        "rostrum_led": make_textured_mat("mat_rostrum_led", "rostrum_led.png", roughness=0.28, emission_strength=0.95),
        "water_pond": make_solid_mat("mat_water_pond", (0.05, 0.14, 0.23), roughness=0.04, metallic=0.30),
        "water_spray": make_solid_mat("mat_water_spray", (0.86, 0.94, 1.0), roughness=0.14, metallic=0.0, alpha=0.48, emission=(0.75, 0.88, 1.0), emission_strength=0.42),
        "rock_grey": make_cc0_pbr_mat("mat_rock_grey", "rock_grey", "stone_light.png", "stone_light_n.png", normal_strength=1.0, roughness_fallback=0.88),
        "rock_warm": make_solid_mat("mat_rock_warm", (0.52, 0.48, 0.42), roughness=0.88),
        "rock_moss": make_solid_mat("mat_rock_moss", (0.28, 0.36, 0.22), roughness=0.92),
        "pebble_dark": make_solid_mat("mat_pebble_dark", (0.20, 0.21, 0.23), roughness=0.82),
        "koi_orange": make_solid_mat("mat_koi_orange", (0.90, 0.38, 0.12), roughness=0.30),
        "shutter_grey": make_solid_mat("mat_shutter_grey", (0.34, 0.37, 0.40), roughness=0.46, metallic=0.60),
        "lamp_glow": make_solid_mat("mat_lamp_glow", (1.0, 0.95, 0.82), roughness=0.2, emission=(1.0, 0.92, 0.72), emission_strength=1.6),
        "bin_blue": make_solid_mat("mat_bin_blue", (0.14, 0.42, 0.68), roughness=0.48),
        "bin_green": make_solid_mat("mat_bin_green", (0.18, 0.50, 0.28), roughness=0.48),
        # Vegetation — real CC0 bark + crisp alpha-cutout botanical leaf-spray cards!
        "bark": make_cc0_pbr_mat("mat_bark", "bark", "stone_warm.png", None, normal_strength=1.0, roughness_fallback=0.94),
        "leaf_camphor_a": make_foliage_card_mat("mat_leaf_camphor_a", "leaf_camphor_a.png", roughness=0.62),
        "leaf_camphor_b": make_foliage_card_mat("mat_leaf_camphor_b", "leaf_camphor_b.png", roughness=0.60),
        "leaf_camphor_sunlit": make_foliage_card_mat("mat_leaf_camphor_sunlit", "leaf_camphor_sunlit.png", roughness=0.56),
        "leaf_maple_red": make_foliage_card_mat("mat_leaf_maple_red", "leaf_maple_red.png", roughness=0.62),
        "leaf_loropetalum": make_foliage_card_mat("mat_leaf_loropetalum", "leaf_loropetalum.png", roughness=0.64),
        "leaf_blossom_pink": make_foliage_card_mat("mat_leaf_blossom_pink", "leaf_blossom_pink.png", roughness=0.60),
        "leaf_canna": make_foliage_card_mat("mat_leaf_canna", "leaf_canna.png", roughness=0.58),
        # Legacy solid greens retained only for small planters/accents
        "foliage_a": make_solid_mat("mat_foliage_a", (0.14, 0.34, 0.12), roughness=0.82),
        "foliage_b": make_solid_mat("mat_foliage_b", (0.22, 0.42, 0.14), roughness=0.80),
        "foliage_c": make_solid_mat("mat_foliage_c", (0.10, 0.27, 0.11), roughness=0.84),
        "shrub": make_solid_mat("mat_shrub", (0.16, 0.37, 0.14), roughness=0.86),
        "blossom_pink": make_solid_mat("mat_blossom_pink", (0.82, 0.48, 0.52), roughness=0.78),
        "blossom_gold": make_solid_mat("mat_blossom_gold", (0.84, 0.68, 0.28), roughness=0.78),
        "flag_china": make_textured_mat("mat_flag_china", "flag_china.png", roughness=0.72),
        "flag_blue": make_solid_mat("mat_flag_blue", (0.12, 0.24, 0.48), roughness=0.72),
        "flag_white": make_solid_mat("mat_flag_white", (0.94, 0.95, 0.96), roughness=0.72),
        "tower_facade": make_textured_mat("mat_tower_facade", "tower_facade.png", roughness=0.68, metallic=0.04),
        "tower_facade_cool": make_textured_mat("mat_tower_facade_cool", "tower_facade_cool.png", roughness=0.64, metallic=0.06),
        "skyline_curtain_blue": make_textured_mat("mat_skyline_curtain_blue", "skyline_curtain_blue.png", roughness=0.14, metallic=0.48),
        "skyline_curtain_champagne": make_textured_mat("mat_skyline_curtain_champagne", "skyline_curtain_champagne.png", roughness=0.20, metallic=0.38),
        "tower_roof": make_solid_mat("mat_tower_roof", (0.56, 0.56, 0.54), roughness=0.86),
        "stair_ceiling_glow": make_solid_mat("mat_stair_ceiling_glow", (1.0, 0.94, 0.82), roughness=0.18, emission=(1.0, 0.90, 0.72), emission_strength=1.55),
        "stair_shaft_wall": make_solid_mat("mat_stair_shaft_wall", (0.93, 0.91, 0.87), roughness=0.82),
        # Phase 8 walkable campus interiors (photo-accurate!)
        "int_aud_led": make_textured_mat("mat_int_aud_led", "interiors/aud_led_stage.png", roughness=0.32, emission_strength=0.45),
        "back_gate_sign": make_textured_mat("mat_back_gate_sign", "interiors/back_gate_sign.png", roughness=0.40),
        "int_canteen_menu": make_textured_mat("mat_int_canteen_menu", "interiors/canteen_menu.png", roughness=0.26, emission_strength=0.95),
        "int_gym_floor": make_textured_mat("mat_int_gym_floor", "interiors/gym_floor.png", roughness=0.26, metallic=0.05),
        "int_acoustic_slat": make_textured_mat("mat_int_acoustic_slat", "interiors/acoustic_slat.png", roughness=0.82),
        "int_gym_slogan": make_textured_mat("mat_int_gym_slogan", "interiors/gym_slogan_wall.png", roughness=0.78),
        "int_dorm_quilt": make_textured_mat("mat_int_dorm_quilt", "interiors/dorm_quilt.png", roughness=0.88),
        "int_tile_floor": make_textured_mat("mat_int_tile_floor", "interiors/tile_floor_light.png", roughness=0.28, metallic=0.04),
        "int_ceiling_grid": make_textured_mat("mat_int_ceiling_grid", "interiors/ceiling_grid.png", roughness=0.75, emission_strength=0.32),
        "int_stage_curtain": make_textured_mat("mat_int_stage_curtain", "interiors/stage_curtain.png", roughness=0.88),
        "int_chair_cover": make_textured_mat("mat_int_chair_cover", "interiors/chair_cover.png", roughness=0.80),
        "int_pine_wood": make_textured_mat("mat_int_pine_wood", "interiors/pine_wood.png", roughness=0.46),
        "int_wall_white": make_solid_mat("mat_int_wall_white", (0.94, 0.94, 0.92), roughness=0.82),
        "int_aud_floor": make_solid_mat("mat_int_aud_floor", (0.50, 0.62, 0.78), roughness=0.58),
        "int_velvet_red": make_solid_mat("mat_int_velvet_red", (0.62, 0.05, 0.07), roughness=0.82),
        "int_locker_greige": make_solid_mat("mat_int_locker_greige", (0.64, 0.60, 0.52), roughness=0.48, metallic=0.12),
        "int_curtain_navy": make_solid_mat("mat_int_curtain_navy", (0.10, 0.16, 0.34), roughness=0.86),
        "int_steel": make_solid_mat("mat_int_steel", (0.78, 0.80, 0.82), roughness=0.22, metallic=0.85),
        "int_led_panel": make_solid_mat("mat_int_led_panel", (1.0, 0.99, 0.96), roughness=0.15, emission=(1.0, 0.98, 0.94), emission_strength=1.8),
        "int_exit_green": make_solid_mat("mat_int_exit_green", (0.10, 0.78, 0.28), roughness=0.25, emission=(0.15, 0.92, 0.32), emission_strength=1.4),
        "int_daylight_win": make_solid_mat("mat_int_daylight_win", (0.58, 0.78, 0.96), roughness=0.14, emission=(0.50, 0.72, 0.94), emission_strength=0.62),
        "int_brass": make_solid_mat("mat_int_brass", (0.84, 0.66, 0.28), roughness=0.22, metallic=0.88),
        "portal_ochre": make_solid_mat("mat_portal_ochre", (0.76, 0.59, 0.34), roughness=0.78),
        "corridor_door_wood": make_cc0_pbr_mat("mat_corridor_door_wood", "walnut_door", "stone_warm.png", None, normal_strength=0.38, roughness_fallback=0.52),
        "hydrant_red": make_solid_mat("mat_hydrant_red", (0.76, 0.14, 0.12), roughness=0.40, metallic=0.25),
        "sign_canteen_ext": make_textured_mat("mat_sign_canteen_ext", "interiors/sign_canteen_ext.png", roughness=0.35),
        "sign_gym_ext": make_textured_mat("mat_sign_gym_ext", "interiors/sign_gym_ext.png", roughness=0.35),
        "corridor_directory": make_textured_mat("mat_corridor_directory", "interiors/corridor_directory.png", roughness=0.42),
        "bleacher_banner": make_textured_mat("mat_bleacher_banner", "interiors/bleacher_banner.png", roughness=0.68),
        "confucius_plaque": make_textured_mat("mat_confucius_plaque", "interiors/confucius_plaque.png", roughness=0.36, metallic=0.25),
        "honor_board": make_textured_mat("mat_honor_board", "interiors/honor_board.png", roughness=0.36),
        "motto_vertical_blue": make_textured_mat("mat_motto_vertical_blue", "interiors/motto_vertical_blue.png", roughness=0.48),
        "art_painting_a": make_textured_mat("mat_art_painting_a", "interiors/art_painting_a.png", roughness=0.58),
        "art_painting_b": make_textured_mat("mat_art_painting_b", "interiors/art_painting_b.png", roughness=0.58),
        "classroom_smartboard": make_textured_mat("mat_classroom_smartboard", "interiors/classroom_smartboard.png", roughness=0.30, emission_strength=0.32),
        "classroom_motto_banner": make_textured_mat("mat_classroom_motto_banner", "interiors/classroom_motto_banner.png", roughness=0.68),
        "statue_bronze": make_cc0_pbr_mat("mat_statue_bronze", "metal_coated", "stone_light.png", None, normal_strength=0.18, roughness_fallback=0.36, metallic=0.72, base_color_override=(0.20, 0.16, 0.12)),
        "crimson_pedestal": make_cc0_pbr_mat("mat_crimson_pedestal", "crimson_granite", "stone_light.png", None, normal_strength=0.32, roughness_fallback=0.30, metallic=0.06),
        "showcase_blue": make_solid_mat("mat_showcase_blue", (0.09, 0.30, 0.66), roughness=0.42),
        "showcase_red": make_solid_mat("mat_showcase_red", (0.72, 0.14, 0.14), roughness=0.46),
        "desk_blue": make_solid_mat("mat_desk_blue", (0.24, 0.46, 0.66), roughness=0.48),
        "mountain_haze": make_solid_mat("mat_mountain_haze", (0.40, 0.49, 0.59), roughness=0.98),
        "mountain_mid": make_solid_mat("mat_mountain_mid", (0.14, 0.21, 0.19), roughness=0.96),
        "hill_forest": make_solid_mat("mat_hill_forest", (0.10, 0.17, 0.11), roughness=0.96),
        # V2 procedural beveled masters (prop_masters.py) — photo-grounded modern campus fixtures
        "lamp_charcoal": make_solid_mat("mat_lamp_charcoal", (0.021, 0.025, 0.031), roughness=0.42, metallic=0.62),
        "lamp_led_warm": make_solid_mat("mat_lamp_led_warm", (1.0, 0.92, 0.78), roughness=0.2, emission=(1.0, 0.88, 0.64), emission_strength=2.0),
        "bike_rubber": make_solid_mat("mat_bike_rubber", (0.035, 0.036, 0.040), roughness=0.86),
        "bike_alloy": make_solid_mat("mat_bike_alloy", (0.64, 0.67, 0.70), roughness=0.28, metallic=0.85),
        "bike_saddle": make_solid_mat("mat_bike_saddle", (0.055, 0.048, 0.045), roughness=0.72),
        "piano_black": make_solid_mat("mat_piano_black", (0.014, 0.014, 0.018), roughness=0.10, metallic=0.05),
        "piano_ivory": make_solid_mat("mat_piano_ivory", (0.95, 0.94, 0.89), roughness=0.18),
        "piano_ebony": make_solid_mat("mat_piano_ebony", (0.020, 0.020, 0.026), roughness=0.18),
        "piano_paper": make_solid_mat("mat_piano_paper", (0.95, 0.94, 0.89), roughness=0.65),
        # ---- V3 Phase E1 · Track A additions (exterior look upgrade) ----
        # East corridor dense red-brown baked-enamel aluminium square tube (sRGB #6E2C1E).
        "pergola_red_grille": make_solid_mat("mat_pergola_red_grille", (0.156, 0.025, 0.013), roughness=0.34, metallic=0.38),
        # Boulevard notice board: deep marine-blue posts (sRGB #173B78) + warm orange-red inner frame (sRGB #C84C28).
        "banner_blue": make_solid_mat("mat_banner_blue", (0.0086, 0.0438, 0.1878), roughness=0.38, metallic=0.20),
        "banner_red": make_solid_mat("mat_banner_red", (0.5775, 0.0722, 0.0212), roughness=0.40, metallic=0.12),
        # Qinyuan carved vermilion landscape stone (sRGB #B81D18).
        "qinyuan_red": make_solid_mat("mat_qinyuan_red", (0.479, 0.0123, 0.0091), roughness=0.42, metallic=0.05),
        # Tree-pit gravel / bark mulch infill and low chamfered granite pit edging.
        "gravel_dark": make_solid_mat("mat_gravel_dark", (0.085, 0.083, 0.078), roughness=0.94),
        # B6 double-height lobby: warm walnut reception backdrop, white desk, blue-white emblem,
        # striped polished marble floor and the high-mounted LED wall.
        "lobby_walnut": make_solid_mat("mat_lobby_walnut", (0.105, 0.050, 0.022), roughness=0.42),
        "lobby_desk_white": make_solid_mat("mat_lobby_desk_white", (0.90, 0.90, 0.88), roughness=0.26),
        "emblem_blue": make_solid_mat("mat_emblem_blue", (0.0086, 0.0438, 0.1878), roughness=0.30, metallic=0.18),
        "emblem_white": make_solid_mat("mat_emblem_white", (0.93, 0.93, 0.91), roughness=0.30),
        "lobby_marble_light": make_solid_mat("mat_lobby_marble_light", (0.72, 0.72, 0.70), roughness=0.16, metallic=0.04),
        "lobby_marble_dark": make_solid_mat("mat_lobby_marble_dark", (0.30, 0.31, 0.32), roughness=0.16, metallic=0.04),
        "lobby_led": make_textured_mat("mat_lobby_led", "school_sign_lobby.png", roughness=0.22, emission_strength=0.65),
        "flagpole_plaque": make_textured_mat("mat_flagpole_plaque", "school_sign_flagpole.png", roughness=0.32, metallic=0.35),
        # Thin translucent falling-water sheet for the Qinyuan rockery (no more milk-white ice pillars).
        "water_film": make_solid_mat("mat_water_film", (0.62, 0.78, 0.82), roughness=0.08, alpha=0.28, emission=(0.55, 0.72, 0.78), emission_strength=0.08),
        # ---- V3 Round 2 W1-A (3# 麓问楼) additions ----
        "safety_yellow": make_solid_mat("mat_safety_yellow", (0.95, 0.72, 0.05), roughness=0.45),
        "door_blue": make_solid_mat("mat_door_blue", (0.05, 0.28, 0.66), roughness=0.38, metallic=0.10),
        "wall_cream": make_solid_mat("mat_wall_cream", (0.82, 0.74, 0.54), roughness=0.72),
        "col_plaque": make_textured_mat("mat_col_plaque", "b4_column_plaque.png", roughness=0.42, metallic=0.15),
        # 2#/4# left-column plaque 「於斯悟道」 (3#/5# keep 「盛世肇贤著」 via col_plaque).
        "col_plaque_24": make_textured_mat("mat_col_plaque_24", "b5_column_plaque.png", roughness=0.42, metallic=0.15),
    }


def create_blockout_materials() -> dict[str, bpy.types.Material]:
    return {
        "ground": make_solid_mat("blk_ground", (0.76, 0.76, 0.74), roughness=0.9),
        "building": make_solid_mat("blk_building", (0.72, 0.48, 0.40), roughness=0.82),
        "landmark": make_solid_mat("blk_landmark", (0.88, 0.88, 0.86), roughness=0.78),
        "hall": make_solid_mat("blk_hall", (0.48, 0.46, 0.46), roughness=0.82),
        "turf": make_solid_mat("blk_turf", (0.34, 0.58, 0.32), roughness=0.88),
        "track": make_solid_mat("blk_track", (0.74, 0.42, 0.36), roughness=0.84),
        "court": make_solid_mat("blk_court", (0.34, 0.56, 0.72), roughness=0.82),
        "road": make_solid_mat("blk_road", (0.52, 0.53, 0.54), roughness=0.88),
        "pond": make_solid_mat("blk_pond", (0.20, 0.34, 0.48), roughness=0.25),
        "canopy": make_solid_mat("blk_canopy", (0.92, 0.92, 0.90), roughness=0.72),
    }
