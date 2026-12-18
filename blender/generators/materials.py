"""Clean PBR material library for Blender 5.3 + glTF 2.0 export."""
from __future__ import annotations

from pathlib import Path
import bpy

TEX_DIR = Path(__file__).resolve().parents[2] / "assets" / "textures"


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
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    bsdf = _get_principled(mat)
    path = TEX_DIR / tex_file
    if path.exists():
        img = bpy.data.images.load(str(path), check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        mat.node_tree.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
            mat.node_tree.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            _set_input(bsdf, "Emission Strength", emission_strength)
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    if alpha < 1.0:
        _set_input(bsdf, "Alpha", alpha)
    return mat


def create_material_library() -> dict[str, bpy.types.Material]:
    return {
        # Building masonry & stone
        "brick_warm": make_textured_mat("mat_brick_warm", "brick_warm.png", roughness=0.82),
        "brick_dark": make_textured_mat("mat_brick_dark", "brick_dark.png", roughness=0.84),
        "stone_light": make_textured_mat("mat_stone_light", "stone_light.png", roughness=0.68),
        "stone_warm": make_textured_mat("mat_stone_warm", "stone_warm.png", roughness=0.72),
        "concrete_dark": make_solid_mat("mat_concrete_dark", (0.42, 0.43, 0.44), roughness=0.82),
        "wood_trim": make_solid_mat("mat_wood_trim", (0.58, 0.39, 0.22), roughness=0.72),
        "navy_accent": make_solid_mat("mat_navy_accent", (0.09, 0.22, 0.36), roughness=0.50, metallic=0.15),
        # Glass & frames
        "glass_blue": make_textured_mat("mat_glass_blue", "window_glass.png", roughness=0.14, metallic=0.35),
        "glass_rail": make_solid_mat("mat_glass_rail", (0.62, 0.78, 0.86), roughness=0.12, metallic=0.1, alpha=0.45),
        "metal_dark": make_solid_mat("mat_metal_dark", (0.14, 0.16, 0.18), roughness=0.42, metallic=0.65),
        "metal_white": make_solid_mat("mat_metal_white", (0.86, 0.87, 0.88), roughness=0.38, metallic=0.30),
        "roof_dark": make_solid_mat("mat_roof_dark", (0.20, 0.22, 0.25), roughness=0.55, metallic=0.45),
        "roof_slab": make_solid_mat("mat_roof_slab", (0.62, 0.62, 0.60), roughness=0.86),
        # Ground, roads & landscape
        "paving_courtyard": make_textured_mat("mat_paving_courtyard", "paving_courtyard.png", roughness=0.82),
        "paving_red": make_textured_mat("mat_paving_red", "paving_red_brick.png", roughness=0.82),
        "asphalt": make_textured_mat("mat_asphalt", "asphalt_road.png", roughness=0.90),
        "road_line": make_solid_mat("mat_road_line", (0.90, 0.90, 0.88), roughness=0.72),
        "lawn": make_textured_mat("mat_lawn", "lawn_green.png", roughness=0.92),
        "outer_ground": make_solid_mat("mat_outer_ground", (0.44, 0.48, 0.40), roughness=0.95),
        # Sports
        "turf_pitch": make_textured_mat("mat_turf_pitch", "turf_pitch.png", roughness=0.88),
        "track_red": make_textured_mat("mat_track_red", "track_red.png", roughness=0.76),
        "apron_blue": make_solid_mat("mat_apron_blue", (0.22, 0.60, 0.74), roughness=0.72),
        "court_blue": make_textured_mat("mat_court_blue", "basketball_court.png", roughness=0.72),
        "bleacher_blue": make_solid_mat("mat_bleacher_blue", (0.12, 0.36, 0.72), roughness=0.52),
        "canopy_white": make_solid_mat("mat_canopy_white", (0.94, 0.92, 0.87), roughness=0.60),
        "hoop_green": make_solid_mat("mat_hoop_green", (0.14, 0.42, 0.24), roughness=0.45, metallic=0.35),
        "rim_orange": make_solid_mat("mat_rim_orange", (0.86, 0.32, 0.12), roughness=0.42, metallic=0.35),
        # Landmarks & signs
        "school_sign": make_textured_mat("mat_school_sign", "school_sign_wall.png", roughness=0.64),
        "rostrum_led": make_textured_mat("mat_rostrum_led", "rostrum_led.png", roughness=0.35, emission_strength=0.9),
        "water_pond": make_solid_mat("mat_water_pond", (0.08, 0.16, 0.24), roughness=0.06, metallic=0.25),
        "lamp_glow": make_solid_mat("mat_lamp_glow", (1.0, 0.95, 0.82), roughness=0.2, emission=(1.0, 0.94, 0.78), emission_strength=2.2),
        # Vegetation & skyline
        "bark": make_solid_mat("mat_bark", (0.28, 0.21, 0.16), roughness=0.92),
        "foliage_a": make_solid_mat("mat_foliage_a", (0.14, 0.34, 0.12), roughness=0.82),
        "foliage_b": make_solid_mat("mat_foliage_b", (0.21, 0.41, 0.14), roughness=0.80),
        "foliage_c": make_solid_mat("mat_foliage_c", (0.11, 0.27, 0.11), roughness=0.84),
        "shrub": make_solid_mat("mat_shrub", (0.16, 0.36, 0.14), roughness=0.86),
        "goal_net": make_solid_mat("mat_goal_net", (0.94, 0.96, 0.98), roughness=0.55, alpha=0.18),
        "flag_red": make_solid_mat("mat_flag_red", (0.82, 0.12, 0.12), roughness=0.72),
        "flag_blue": make_solid_mat("mat_flag_blue", (0.12, 0.24, 0.48), roughness=0.72),
        "flag_white": make_solid_mat("mat_flag_white", (0.94, 0.95, 0.96), roughness=0.72),
        "tower_facade": make_textured_mat("mat_tower_facade", "tower_facade.png", roughness=0.82),
        "tower_roof": make_solid_mat("mat_tower_roof", (0.58, 0.57, 0.54), roughness=0.86),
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
