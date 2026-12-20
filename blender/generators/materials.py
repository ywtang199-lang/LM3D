"""Clean PBR material library with normal-map support for Blender 5.3 + glTF 2.0 export."""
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


def create_material_library() -> dict[str, bpy.types.Material]:
    return {
        # Building masonry & stone with subtle tangent-space normal relief
        "brick_warm": make_textured_mat("mat_brick_warm", "brick_warm.png", roughness=0.80, normal_file="brick_warm_n.png", normal_strength=0.62),
        "brick_dark": make_textured_mat("mat_brick_dark", "brick_dark.png", roughness=0.82, normal_file="brick_dark_n.png", normal_strength=0.58),
        "stone_light": make_textured_mat("mat_stone_light", "stone_light.png", roughness=0.64, normal_file="stone_light_n.png", normal_strength=0.45),
        "stone_warm": make_textured_mat("mat_stone_warm", "stone_warm.png", roughness=0.70),
        "concrete_dark": make_solid_mat("mat_concrete_dark", (0.40, 0.41, 0.43), roughness=0.84),
        "wood_trim": make_solid_mat("mat_wood_trim", (0.56, 0.36, 0.20), roughness=0.70),
        "navy_accent": make_solid_mat("mat_navy_accent", (0.09, 0.22, 0.36), roughness=0.48, metallic=0.18),
        # Glass & frames
        "glass_blue": make_textured_mat("mat_glass_blue", "window_glass.png", roughness=0.12, metallic=0.38),
        "curtain_b6": make_textured_mat("mat_curtain_b6", "curtain_b6.png", roughness=0.10, metallic=0.35),
        "glass_rail": make_solid_mat("mat_glass_rail", (0.62, 0.78, 0.86), roughness=0.12, metallic=0.10, alpha=0.42),
        "metal_dark": make_solid_mat("mat_metal_dark", (0.14, 0.16, 0.18), roughness=0.40, metallic=0.68),
        "metal_white": make_solid_mat("mat_metal_white", (0.87, 0.88, 0.89), roughness=0.35, metallic=0.35),
        "roof_dark": make_solid_mat("mat_roof_dark", (0.19, 0.21, 0.24), roughness=0.50, metallic=0.50),
        "roof_slab": make_solid_mat("mat_roof_slab", (0.60, 0.60, 0.58), roughness=0.86),
        "solar_panel": make_textured_mat("mat_solar_panel", "solar_panel.png", roughness=0.22, metallic=0.55),
        # Ground, roads & landscape
        "paving_courtyard": make_textured_mat("mat_paving_courtyard", "paving_courtyard.png", roughness=0.80, normal_file="paving_courtyard_n.png", normal_strength=0.42),
        "paving_red": make_textured_mat("mat_paving_red", "paving_red_brick.png", roughness=0.80, normal_file="paving_red_brick_n.png", normal_strength=0.46),
        "asphalt": make_textured_mat("mat_asphalt", "asphalt_road.png", roughness=0.90),
        "road_line": make_solid_mat("mat_road_line", (0.90, 0.90, 0.88), roughness=0.72),
        "lawn": make_textured_mat("mat_lawn", "lawn_green.png", roughness=0.92),
        "sandpit": make_solid_mat("mat_sandpit", (0.80, 0.72, 0.56), roughness=0.94),
        "outer_ground": make_solid_mat("mat_outer_ground", (0.44, 0.48, 0.40), roughness=0.95),
        # Sports
        "turf_pitch": make_textured_mat("mat_turf_pitch", "turf_pitch.png", roughness=0.88),
        "track_red": make_textured_mat("mat_track_red", "track_red.png", roughness=0.76),
        "apron_blue": make_solid_mat("mat_apron_blue", (0.22, 0.60, 0.74), roughness=0.72),
        "court_blue": make_textured_mat("mat_court_blue", "basketball_court.png", roughness=0.72),
        "bleacher_blue": make_solid_mat("mat_bleacher_blue", (0.12, 0.36, 0.72), roughness=0.48),
        "canopy_white": make_solid_mat("mat_canopy_white", (0.94, 0.92, 0.87), roughness=0.58),
        "hoop_green": make_solid_mat("mat_hoop_green", (0.14, 0.42, 0.24), roughness=0.42, metallic=0.38),
        "rim_orange": make_solid_mat("mat_rim_orange", (0.86, 0.32, 0.12), roughness=0.40, metallic=0.38),
        "backboard": make_textured_mat("mat_backboard", "backboard.png", roughness=0.22, metallic=0.10, alpha=0.88),
        "goal_net": make_solid_mat("mat_goal_net", (0.94, 0.96, 0.98), roughness=0.55, alpha=0.20),
        # Landmarks & signs
        "school_sign": make_textured_mat("mat_school_sign", "school_sign_wall.png", roughness=0.62),
        "motto_wall": make_textured_mat("mat_motto_wall", "motto_wall.png", roughness=0.62),
        "motto_boulder": make_textured_mat("mat_motto_boulder", "motto_boulder.png", roughness=0.86),
        "lushan_lou": make_textured_mat("mat_lushan_lou", "lushan_lou.png", roughness=0.72),
        "lubian_lou": make_textured_mat("mat_lubian_lou", "lubian_lou.png", roughness=0.72),
        "luxue_lou": make_textured_mat("mat_luxue_lou", "luxue_lou.png", roughness=0.72),
        "luwen_lou": make_textured_mat("mat_luwen_lou", "luwen_lou.png", roughness=0.72),
        "luxing_lou": make_textured_mat("mat_luxing_lou", "luxing_lou.png", roughness=0.72),
        "stone_fluted": make_textured_mat("mat_stone_fluted", "stone_fluted.png", roughness=0.62),
        "corridor_gallery": make_textured_mat("mat_corridor_gallery", "corridor_gallery.png", roughness=0.72),
        "shutter_door": make_textured_mat("mat_shutter_door", "shutter_door.png", roughness=0.45, metallic=0.62),
        "danxia_rock": make_solid_mat("mat_danxia_rock", (0.62, 0.36, 0.25), roughness=0.90),
        "danxia_dark": make_solid_mat("mat_danxia_dark", (0.48, 0.27, 0.19), roughness=0.92),
        "deer_orange": make_solid_mat("mat_deer_orange", (0.82, 0.42, 0.16), roughness=0.58),
        "loropetalum": make_solid_mat("mat_loropetalum", (0.30, 0.14, 0.22), roughness=0.86),
        "maple_red": make_solid_mat("mat_maple_red", (0.58, 0.20, 0.16), roughness=0.80),
        "pavilion_roof": make_solid_mat("mat_pavilion_roof", (0.28, 0.19, 0.15), roughness=0.72),
        "couplet_black": make_solid_mat("mat_couplet_black", (0.10, 0.08, 0.07), roughness=0.55),
        "notice_board": make_textured_mat("mat_notice_board", "notice_board.png", roughness=0.40),
        "rostrum_led": make_textured_mat("mat_rostrum_led", "rostrum_led.png", roughness=0.32, emission_strength=0.95),
        "water_pond": make_solid_mat("mat_water_pond", (0.05, 0.14, 0.23), roughness=0.05, metallic=0.25),
        "water_spray": make_solid_mat("mat_water_spray", (0.86, 0.94, 1.0), roughness=0.18, metallic=0.0, alpha=0.45, emission=(0.75, 0.88, 1.0), emission_strength=0.35),
        "rock_grey": make_solid_mat("mat_rock_grey", (0.42, 0.41, 0.39), roughness=0.90),
        "rock_warm": make_solid_mat("mat_rock_warm", (0.50, 0.47, 0.41), roughness=0.88),
        "rock_moss": make_solid_mat("mat_rock_moss", (0.28, 0.36, 0.22), roughness=0.92),
        "pebble_dark": make_solid_mat("mat_pebble_dark", (0.22, 0.23, 0.25), roughness=0.85),
        "koi_orange": make_solid_mat("mat_koi_orange", (0.90, 0.38, 0.12), roughness=0.35),
        "shutter_grey": make_solid_mat("mat_shutter_grey", (0.34, 0.37, 0.40), roughness=0.52, metallic=0.55),
        "lamp_glow": make_solid_mat("mat_lamp_glow", (1.0, 0.95, 0.82), roughness=0.2, emission=(1.0, 0.92, 0.72), emission_strength=1.6),
        "bin_blue": make_solid_mat("mat_bin_blue", (0.14, 0.42, 0.68), roughness=0.55),
        "bin_green": make_solid_mat("mat_bin_green", (0.18, 0.50, 0.28), roughness=0.55),
        # Vegetation & skyline
        "bark": make_solid_mat("mat_bark", (0.28, 0.20, 0.15), roughness=0.92),
        "foliage_a": make_solid_mat("mat_foliage_a", (0.14, 0.34, 0.12), roughness=0.82),
        "foliage_b": make_solid_mat("mat_foliage_b", (0.22, 0.42, 0.14), roughness=0.80),
        "foliage_c": make_solid_mat("mat_foliage_c", (0.10, 0.27, 0.11), roughness=0.84),
        "shrub": make_solid_mat("mat_shrub", (0.16, 0.37, 0.14), roughness=0.86),
        "blossom_pink": make_solid_mat("mat_blossom_pink", (0.82, 0.48, 0.52), roughness=0.78),
        "blossom_gold": make_solid_mat("mat_blossom_gold", (0.84, 0.68, 0.28), roughness=0.78),
        "flag_china": make_textured_mat("mat_flag_china", "flag_china.png", roughness=0.72),
        "flag_blue": make_solid_mat("mat_flag_blue", (0.12, 0.24, 0.48), roughness=0.72),
        "flag_white": make_solid_mat("mat_flag_white", (0.94, 0.95, 0.96), roughness=0.72),
        "tower_facade": make_textured_mat("mat_tower_facade", "tower_facade.png", roughness=0.82),
        "tower_facade_cool": make_textured_mat("mat_tower_facade_cool", "tower_facade_cool.png", roughness=0.82),
        "tower_roof": make_solid_mat("mat_tower_roof", (0.56, 0.56, 0.54), roughness=0.86),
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
