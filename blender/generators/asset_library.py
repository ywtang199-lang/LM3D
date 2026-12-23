"""V2 unified asset & custom-override engine for the Lushan Meixihu campus.

Responsibilities
----------------
* Load ``data/custom-models.json`` and ``data/cc0-assets.json``.
* Custom override slots (``assets/custom_models/<slot>.glb``): strict self-contained
  GLB validation, isolated import, forward/yaw alignment, bottom-center pivot +
  uniform ``heightM`` scaling baked ONCE into a master mesh, negative-determinant
  winding fix, linked-instance placement, graceful fallback with clear logs.
* Poly Haven CC0 1k glTF masters from ``.cache/campus/<id>/<res>/<sha256>/``:
  import once, select the right module/variant, decimate (UV-preserving Collapse
  modifier) to ``maxTris`` when needed, photo-grounded material variants, alpha
  MASK leaf handling, texture downscaling / tint baking, bottom-center normalization.
* Procedural beveled masters from ``prop_masters.py`` (bicycle / piano / lamps).
* Every placed instance references ONE shared ``bpy.types.Mesh`` datablock grouped
  under clean ``INST_GROUP_*`` parent empties so Blender exports true shared meshes
  and/or ``EXT_mesh_gpu_instancing`` batches.

Coordinate / normalization contract (docs/V2_UPGRADE_PLAN.md):
  q = R_align @ M_world @ v
  p = ((xmin+xmax)/2, (ymin+ymax)/2, zmin);  s = heightM / (zmax - zmin)
  final = anchor + R_site @ (siteScale * s * (q - p))
  Only alignment, de-centering and target height are baked into the master once;
  site transform stays on the object.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import struct
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import materials as mm
from .common import (
    assign_materials_to_mesh,
    create_empty,
    ensure_mesh_material,
    link_object,
    mesh_triangle_count,
    normalize_mesh_bottom_center,
    place_instance,
)

ROOT = Path(__file__).resolve().parents[2]
CUSTOM_MODELS_DIR = ROOT / "assets" / "custom_models"
CUSTOM_MANIFEST_PATH = ROOT / "data" / "custom-models.json"
CC0_MANIFEST_PATH = ROOT / "data" / "cc0-assets.json"
CACHE_DIR = ROOT / ".cache" / "campus"

FORWARD_ANGLE_DEG = {"-Y": 0.0, "+X": -90.0, "+Y": 180.0, "-X": 90.0}

GROUP_CELL_SIZE = 32.0


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _reject_json_constant(token: str):
    raise ValueError(f"non-finite JSON constant {token!r}")


def _bind_mesh_materials(
    bm: bmesh.types.BMesh,
    mesh: bpy.types.Mesh,
    materials: list[bpy.types.Material],
) -> None:
    """Populate mesh material slots BEFORE bm.to_mesh() so multi-material face indices survive.

    Calling ``mesh.materials.clear()`` after ``bm.to_mesh(mesh)`` resets every
    polygon's ``material_index`` to 0 in Blender.
    """
    mesh.materials.clear()
    for m in materials:
        if m is not None:
            mesh.materials.append(m)
    bm.to_mesh(mesh)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _find_cached_gltf(asset_id: str, resolution: str, locked_sha: str | None) -> tuple[Path | None, Path | None]:
    """Locate the cached main .gltf for an asset (validating the lock hash when given)."""
    base = CACHE_DIR / asset_id / resolution
    if not base.is_dir():
        return None, None
    if locked_sha:
        cdir = base / locked_sha
        mpath = cdir / "_fetch_manifest.json"
        if mpath.is_file():
            try:
                meta = json.loads(mpath.read_text(encoding="utf-8"))
                main_rel = meta.get("main_file")
                if main_rel:
                    gltf = cdir / Path(*main_rel.split("/"))
                    if gltf.is_file():
                        return cdir, gltf
            except Exception:
                pass
        cands = list(cdir.glob("*.gltf"))
        if cands:
            return cdir, cands[0]
        return None, None
    # Unlocked fallback: pick the newest verified cache dir containing a .gltf.
    for cdir in sorted(base.iterdir(), reverse=True):
        if cdir.is_dir():
            cands = list(cdir.glob("*.gltf"))
            if cands:
                return cdir, cands[0]
    return None, None


def _make_woody_pred(asset_id: str, keep_tokens: tuple[str, ...]) -> Callable[[str], bool]:
    aid = asset_id.lower()

    def pred(mat_name: str) -> bool:
        ln = mat_name.lower()
        if "leaves" in ln or "twig" in ln or "dead" in ln:
            return False
        for token in keep_tokens:
            if token == "__main__" and ln == aid:
                return True
            if token != "__main__" and token in ln:
                return True
        return False

    return pred


# ---------------------------------------------------------------------------
# Material variant rules (photo-grounded, exporter-safe flat PBR overrides)
# ---------------------------------------------------------------------------
# Each rule is an ordered list of (material-name substring | None, spec). The
# first matching substring wins; ``None`` is the catch-all. Base color links are
# replaced with a flat calibrated color (normal maps stay wired) so the glTF
# exporter writes a clean Principled material (no unsupported Mix nodes).

DESK_BLUE = (0.24, 0.46, 0.66)

MATERIAL_VARIANTS: dict[str, dict[str, list[tuple[str | None, dict]]]] = {
    "SchoolDesk_01": {
        "sky_blue_desk": [(None, {"color": DESK_BLUE, "roughness": 0.45, "metallic": 0.0})],
    },
    "SchoolChair_01": {
        "sky_blue_chair": [(None, {"color": DESK_BLUE, "roughness": 0.42, "metallic": 0.0})],
    },
    "wooden_stool_01": {
        "honey_pine": [(None, {"color": (0.74, 0.56, 0.36), "roughness": 0.62, "metallic": 0.0})],
    },
    "modern_arm_chair_01": {
        "cream_walnut": [
            ("pillow", {"color": (0.88, 0.84, 0.78), "roughness": 0.78, "metallic": 0.0}),
            ("legs", {"color": (0.24, 0.09, 0.05), "roughness": 0.44, "metallic": 0.0}),
            (None, {"color": (0.88, 0.84, 0.78), "roughness": 0.78, "metallic": 0.0}),
        ],
    },
    "chinese_tea_table": {
        "dark_walnut": [(None, {"color": (0.34, 0.16, 0.10), "roughness": 0.32, "metallic": 0.0})],
    },
    "modern_coffee_table_01": {
        "dark_walnut_glass": [(None, {"color": (0.34, 0.16, 0.10), "roughness": 0.30, "metallic": 0.0})],
    },
    "tea_set_01": {
        "white_porcelain": [(None, {"color": (0.93, 0.93, 0.90), "roughness": 0.18, "metallic": 0.0})],
    },
    "modular_street_seating": {
        "charcoal_teak": [
            ("timber", {"color": (0.30, 0.165, 0.085), "roughness": 0.60, "metallic": 0.0}),
            ("armrests", {"color": (0.045, 0.052, 0.060), "roughness": 0.46, "metallic": 0.45}),
            ("supports", {"color": (0.045, 0.052, 0.060), "roughness": 0.50, "metallic": 0.45}),
            ("connectors", {"color": (0.045, 0.052, 0.060), "roughness": 0.50, "metallic": 0.45}),
            (None, {"color": (0.045, 0.052, 0.060), "roughness": 0.50, "metallic": 0.40}),
            # note: "back_support_*" / "crossbar" use the armrests/charcoal materials from the source,
            # their material names contain "armrests", so the rules above also cover them.
        ],
    },
    "planter_box_01": {
        "dark_slate": [(None, {"color": (0.22, 0.24, 0.26), "roughness": 0.82, "metallic": 0.0})],
    },
    "fire_hydrant": {
        "municipal_red": [(None, {"color": (0.78, 0.12, 0.10), "roughness": 0.40, "metallic": 0.25})],
    },
    "exterior_aircon_unit": {
        "clean_grey": [
            ("rusted", {"color": (0.72, 0.74, 0.76), "roughness": 0.48, "metallic": 0.3}),
            (None, {"color": (0.72, 0.74, 0.76), "roughness": 0.48, "metallic": 0.3}),
        ],
    },
    "security_camera_01": {
        "clean_white": [("glass", {"color": (0.08, 0.10, 0.12), "roughness": 0.10, "metallic": 0.0}),
                        (None, {"color": (0.88, 0.90, 0.92), "roughness": 0.36, "metallic": 0.15})],
    },
    "boulder_01": {
        "danxia_ochre": [(None, {"color": (0.76, 0.52, 0.28), "roughness": 0.86, "metallic": 0.0})],
    },
    "rock_moss_set_01": {
        "danxia_ochre": [(None, {"color": (0.76, 0.52, 0.28), "roughness": 0.88, "metallic": 0.0})],
        "moss_grey": [(None, {"color": (0.50, 0.52, 0.52), "roughness": 0.88, "metallic": 0.0})],
    },
    "pachira_aquatica_01": {
        "default": [],
        "emerald": [],
    },
    # Route A Phase 4 Stage 2: preserve authentic multi-material CC0 PBR textures (wood+steel / walnut+chalkboard+brass).
    "outdoor_table_chair_set_01": {
        "default": [],
        "campus_teak_charcoal": [],
    },
    "standing_chalkboard_01": {
        "default": [],
        "campus_walnut_board": [],
    },
}

# Multi-node / multi-variant Poly Haven assets: exact node names to include.
SELECT_EXACT_NAMES: dict[str, set[str]] = {
    "shrub_02": {"shrub_02_b"},
    "shrub_03": {"shrub_03_a"},
    "fern_02": {"fern_02_a"},
    "calathea_orbifolia_01": {"calathea_orbifolia_01_d"},
    "pachira_aquatica_01": {"pachira_aquatica_01_bark_b", "pachira_aquatica_01_leaves_b"},
    "potted_plant_02": {"potted_plant_02_pot", "potted_plant_02_leaves"},
    "modular_street_seating": {
        "seat", "seat_back", "back_support_l", "back_support_r",
        "arm_rest_01", "arm_rest_02", "crossbar",
        "legs_double", "legs_single", "suspended_support_01",
    },
    "exterior_aircon_unit": {"exterior_aircon_unit"},
    "tea_set_01": {
        "tea_set_01_teapot_01", "tea_set_01_teapot_01_lid",
        "tea_set_01_cup_small_01", "tea_set_01_saucer_circular_04",
    },
    "book_encyclopedia_set_01": {f"book_encyclopedia_set_01_book{i:02d}" for i in range(1, 21)},
}

# Assets whose raw mesh is a multi-variant pack: pick exactly one rock by default/variant.
ROCK_NODE_BY_VARIANT = {
    None: "rock_moss_set_01_rock02",
    "moss_grey": "rock_moss_set_01_rock02",
    "danxia_ochre": "rock_moss_set_01_rock02",
    "rock01": "rock_moss_set_01_rock01",
    "rock02": "rock_moss_set_01_rock02",
    "rock03": "rock_moss_set_01_rock03",
    "rock04": "rock_moss_set_01_rock04",
    "rock05": "rock_moss_set_01_rock05",
    "rock06": "rock_moss_set_01_rock06",
}


def _split_variant(asset_id: str, variant: str | None) -> tuple[str | None, str | None]:
    """Rock assets use ``<material_variant>@<node_variant>`` (e.g. ``danxia_ochre@rock03``)."""
    if variant and "@" in variant:
        mat_var, node_var = variant.split("@", 1)
        return mat_var or None, node_var or None
    return variant, variant


def _select_objects_for_asset(asset_id: str, variant: str | None, objs: list[bpy.types.Object]) -> list[bpy.types.Object]:
    meshes = [o for o in objs if o.type == "MESH"]
    if asset_id == "fire_hydrant":
        return [o for o in meshes if "aged" not in o.name.lower()]
    if asset_id == "rock_moss_set_01":
        base, node_var = _split_variant(asset_id, variant)
        want = ROCK_NODE_BY_VARIANT.get(node_var or base, "rock_moss_set_01_rock02")
        sel = [o for o in meshes if o.name == want]
        return sel or meshes[:1]
    if asset_id == "potted_plant_01":
        return [o for o in meshes if o.name in ("potted_plant_01_pot", "potted_plant_01_stem")]
    exact = SELECT_EXACT_NAMES.get(asset_id)
    if exact:
        sel = [o for o in meshes if o.name in exact]
        return sel or meshes
    return meshes


def _clean_stage2_baked_texture(
    asset_key: str,
    src_stem: str,
    baked_path: Path,
    is_non_color: bool,
) -> Path | None:
    """Deterministic cleanup on ``_masters_tex`` 512px copies ONLY (never mutates locked cache sources)."""
    import numpy as np

    low = src_stem.lower()
    if asset_key == "korean_fire_extinguisher_01":
        if "body_diff" in low:
            mode = "ext_body_diff"
        elif "body_nor_gl" in low:
            mode = "ext_body_nor"
        elif "paper_diff" in low:
            mode = "ext_paper_diff"
        else:
            return None
    elif asset_key == "standing_chalkboard_01" and "board_diff" in low:
        mode = "chalk_board_diff"
    else:
        return None

    out = baked_path.with_name(f"{baked_path.stem}_clean_v2.png")
    if out.exists() and out.stat().st_size > 128:
        return out

    img = bpy.data.images.load(str(baked_path), check_existing=False)
    try:
        w, h = int(img.size[0]), int(img.size[1])
        if w != 512 or h != 512:
            # Handle any non-512 safety gracefully via scaling coords
            pass
        buf = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        # Convert Blender bottom-up rows to top-down y_top coordinates.
        px = buf.reshape(h, w, 4)[::-1].copy()

        def draw_rect(x0: int, y0: int, x1: int, y1: int, rgb: tuple[float, float, float], alpha: float = 1.0) -> None:
            col = np.array(rgb, dtype=np.float32)[None, None, :]
            patch = px[y0:y1, x0:x1, :3]
            px[y0:y1, x0:x1, :3] = patch * (1.0 - alpha) + col * alpha

        if mode == "ext_body_diff":
            # 1) Cover top Hangul '소화기' band y_top=[2..64], x=[2..172] using clean fire-red sample strip y_top=[68..84], x=[16..160].
            sample = px[68:84, 16:160, :3]
            dst_h, dst_w = 62, 170
            yi = np.linspace(0, sample.shape[0] - 1, dst_h).round().astype(np.int32)
            xi = np.linspace(0, sample.shape[1] - 1, dst_w).round().astype(np.int32)
            patch = sample[np.ix_(yi, xi)]
            # Keep soft edge transition without altering surrounding grey valve islands.
            px[2:64, 2:172, :3] = patch

            # 2) Replace entire Korean cylinder sticker y_top=[296..348], x=[95..220] with text-free red/white/yellow compliance band.
            draw_rect(95, 296, 220, 348, (0.89, 0.88, 0.84), 1.0)
            draw_rect(97, 298, 218, 311, (0.66, 0.14, 0.11), 1.0)
            draw_rect(97, 337, 218, 346, (0.84, 0.67, 0.22), 1.0)
            # Clean thin neutral horizontal graphic bars (left & center columns, zero text)
            for bx0, bx1 in ((103, 148), (156, 212)):
                draw_rect(bx0, 303, bx1, 306, (0.95, 0.94, 0.91), 0.75)
            for by in (317, 323, 329):
                draw_rect(103, by, 146, by + 2, (0.34, 0.36, 0.38), 0.78)
            # Three minimal red safety icon medallions (right side)
            yy, xx = np.ogrid[314:334, 158:214]
            for cx_m in (168, 186, 204):
                ring = (xx - cx_m) ** 2 + (yy - 324) ** 2 <= 25
                inner = (xx - cx_m) ** 2 + (yy - 324) ** 2 <= 12
                sub = px[314:334, 158:214, :3]
                sub[ring] = np.array([0.70, 0.17, 0.14], dtype=np.float32)
                sub[inner] = np.array([0.92, 0.91, 0.88], dtype=np.float32)
                px[314:334, 158:214, :3] = sub

        elif mode == "ext_body_nor":
            # Flatten embossed '소화기' normal relief to neutral tangent normal (0.5, 0.5, 1.0).
            px[2:64, 2:172, 0] = 0.5
            px[2:64, 2:172, 1] = 0.5
            px[2:64, 2:172, 2] = 1.0
            # Blend smooth cylindrical normal band over old sticker relief at y_top=[296..348], x=[95..220].
            ref_row = px[288:289, 95:220, :3]
            px[296:348, 95:220, :3] = np.repeat(ref_row, 52, axis=0)

        elif mode == "ext_paper_diff":
            # Preserve outer rounded-card silhouette using bounding box interior (no ink-speck holes!) + single original punch hole.
            orig = px.copy()
            hole_mask = orig[16:40, 34:60, :3].mean(axis=2) < 0.08
            # Clean blank worn paper tile sampled strictly BELOW the back card's punch hole (y_top=[212..496], x=[268..486]).
            paper_src = orig[212:496, 268:486, :3]
            yi = np.linspace(0, paper_src.shape[0] - 1, 324).round().astype(np.int32)
            xi = np.linspace(0, paper_src.shape[1] - 1, 236).round().astype(np.int32)
            clean_paper = paper_src[np.ix_(yi, xi)]
            # Mask strictly to card interior (inside rounded edges: alpha/luma of exterior border)
            inner_mask = np.ones((324, 236), dtype=bool)
            inner_mask[:12, :12] = orig[8:20, 8:20, :3].mean(axis=2) > 0.08
            inner_mask[:12, -12:] = orig[8:20, 232:244, :3].mean(axis=2) > 0.08
            inner_mask[-12:, :12] = orig[320:332, 8:20, :3].mean(axis=2) > 0.08
            inner_mask[-12:, -12:] = orig[320:332, 232:244, :3].mean(axis=2) > 0.08
            dst = orig[8:332, 8:244, :3].copy()
            dst[inner_mask] = clean_paper[inner_mask]
            px[8:332, 8:244, :3] = dst
            # Clean red header bar + neutral thin horizontal check lines (zero Korean glyphs!)
            draw_rect(26, 28, 224, 66, (0.64, 0.16, 0.14), 0.90)
            draw_rect(72, 44, 182, 50, (0.94, 0.92, 0.89), 0.82)
            for ly in (98, 128, 158, 188, 218, 248, 278):
                draw_rect(34, ly, 216, ly + 2, (0.50, 0.48, 0.45), 0.55)
            draw_rect(90, 84, 92, 294, (0.50, 0.48, 0.45), 0.45)
            px[16:40, 34:60, :3][hole_mask] = 0.02

        elif mode == "chalk_board_diff":
            # Only edit the two slate writing panels y_top=[0..385]; leave wooden backing [386..512] untouched!
            slate = px[0:386, :, :3]
            lum = slate.mean(axis=2, keepdims=True)
            base_slate = np.array([44.0 / 255.0, 54.0 / 255.0, 52.0 / 255.0], dtype=np.float32)
            slate = np.clip(base_slate[None, None, :] + (lum - lum.mean()) * 0.85, 0.08, 0.45)
            px[0:386, :, :3] = slate

            # Draw balanced chalk-white/warm-cream minimalist exhibition guide on both faces.
            # NOTE: in standing_chalkboard_01 UVs, pos_y=1.436 (top) maps to y_top=386 and pos_y=0.326 (bottom) maps to y_top=1!
            chalk = (0.86, 0.85, 0.79)
            ochre = (0.84, 0.74, 0.52)
            for ox in (0, 256):
                # Thin outer chalk frame border
                draw_rect(ox + 20, 28, ox + 236, 30, chalk, 0.42)
                draw_rect(ox + 20, 356, ox + 236, 358, chalk, 0.42)
                draw_rect(ox + 20, 28, ox + 22, 358, chalk, 0.42)
                draw_rect(ox + 234, 28, ox + 236, 358, chalk, 0.42)
                # Top title & subtitle bars (at high y_top = physical top of board)
                draw_rect(ox + 48, 316, ox + 208, 326, chalk, 0.72)
                draw_rect(ox + 72, 296, ox + 184, 301, ochre, 0.62)
                # Twin framed artwork sketch boxes in middle
                for bx0, bx1 in ((ox + 36, ox + 118), (ox + 138, ox + 220)):
                    draw_rect(bx0, 128, bx1, 131, chalk, 0.62)
                    draw_rect(bx0, 260, bx1, 263, chalk, 0.62)
                    draw_rect(bx0, 128, bx0 + 3, 263, chalk, 0.62)
                    draw_rect(bx1 - 3, 128, bx1, 263, chalk, 0.62)
                # Left box minimalist mountain peak line sketch (upright in board space: peak toward high y_top!)
                for step in range(44):
                    t = step / 43.0
                    sx_l = ox + 46 + step
                    sy_l = int(round(160 + (1.0 - abs(t - 0.5) * 2.0) * 62))
                    draw_rect(sx_l, sy_l, sx_l + 2, sy_l + 3, chalk, 0.58)
                for step in range(28):
                    t = step / 27.0
                    sx_l = ox + 78 + step
                    sy_l = int(round(156 + (1.0 - abs(t - 0.5) * 2.0) * 40))
                    draw_rect(sx_l, sy_l, sx_l + 2, sy_l + 2, ochre, 0.55)
                draw_rect(ox + 44, 152, ox + 110, 154, chalk, 0.48)
                # Right box minimalist pavilion arch & sun motif
                yy, xx = np.ogrid[198:242, ox + 157:ox + 201]
                sun = ((xx - (ox + 179)) ** 2 + (yy - 220) ** 2 <= 18 ** 2) & ((xx - (ox + 179)) ** 2 + (yy - 220) ** 2 >= 15 ** 2)
                sub = px[198:242, ox + 157:ox + 201, :3]
                sub[sun] = np.array(ochre, dtype=np.float32) * 0.72 + sub[sun] * 0.28
                draw_rect(ox + 152, 154, ox + 206, 157, chalk, 0.58)
                draw_rect(ox + 158, 157, ox + 161, 186, chalk, 0.52)
                draw_rect(ox + 197, 157, ox + 200, 186, chalk, 0.52)
                draw_rect(ox + 148, 186, ox + 210, 190, chalk, 0.62)
                # Clean footer caption guide bars (near physical bottom of slate)
                draw_rect(ox + 48, 92, ox + 208, 97, chalk, 0.56)
                draw_rect(ox + 64, 72, ox + 192, 76, chalk, 0.46)
                draw_rect(ox + 88, 52, ox + 168, 56, ochre, 0.48)

        px = np.clip(px, 0.0, 1.0)
        ni = bpy.data.images.new(f"##clean:{mode}##", w, h, alpha=True, float_buffer=False)
        ni.colorspace_settings.name = "Non-Color" if is_non_color else "sRGB"
        # Flip back to Blender bottom-up row order before saving.
        ni.pixels.foreach_set(px[::-1].reshape(-1))
        ni.filepath_raw = str(out)
        ni.file_format = "PNG"
        ni.save()
        bpy.data.images.remove(ni)
        # Save quick verification copy under .cache/campus/
        check_copy = out.parents[1] / f"p4s2_clean_{mode}.png"
        try:
            import shutil
            shutil.copy2(out, check_copy)
        except Exception:
            pass
        print(f"[stage2_clean] wrote {out.name} ({mode})")
        return out
    finally:
        bpy.data.images.remove(img)


# ---------------------------------------------------------------------------
# Hybrid botanical styles (Poly Haven woody trunk + alpha-cutout leaf cards)
# ---------------------------------------------------------------------------
# Poly Haven 1k tree glTFs are real-leaf geometry with 1–7 million triangles and
# tens of thousands of disconnected leaf components; collapse decimation shreds
# them into dust and cannot reach the 2,200-tri canopy budget. We therefore keep
# the authentic decimated Poly Haven trunk/branch skeleton (with its PBR bark
# textures) and build a crisp, shared, alpha-MASK card canopy per species.

TREE_STYLES = {
    "camphor": {
        # 5 overlapping Changsha camphor/osmanthus dome tiers + inner core + branch-tip clusters
        "tiers": [
            # (n_cards, radius/H, z/H, card_w/H, card_h/H, pitch_rad)
            (16, 0.255, 0.49, 0.305, 0.265, 0.44),
            (20, 0.295, 0.60, 0.325, 0.285, 0.30),
            (18, 0.245, 0.72, 0.315, 0.275, 0.48),
            (14, 0.155, 0.83, 0.285, 0.250, 0.68),
            (8, 0.060, 0.92, 0.250, 0.220, 0.96),
        ],
        "core_rings": [
            (7, 0.085, 0.56, 0.28, 0.25, 0.85),
            (8, 0.105, 0.68, 0.29, 0.26, 0.62),
            (7, 0.075, 0.80, 0.26, 0.23, 0.78),
        ],
        "tip_sectors": 10,
        "tip_cards": 3,
        "bend": 0.22,
    },
    "camphor_hero": {
        # Broad southern umbrella camphor: central arch dome + 3 asymmetric spreading sub-crown lobes
        # (lower deep emerald -> mid bright camphor -> sunlit chartreuse crown tips!).
        "tiers": [
            (12, 0.255, 0.46, 0.310, 0.265, 0.42),
            (16, 0.295, 0.58, 0.320, 0.275, 0.28),
            (14, 0.235, 0.72, 0.300, 0.260, 0.48),
            (10, 0.145, 0.84, 0.275, 0.240, 0.72),
            (6, 0.055, 0.93, 0.245, 0.215, 0.96),
        ],
        "core_rings": [
            (6, 0.095, 0.55, 0.285, 0.250, 0.82),
            (6, 0.105, 0.69, 0.285, 0.250, 0.62),
        ],
        "sub_crowns": [
            # (azimuth_rad, offset_r/H, z/H, lobe_radius/H, n_cards, n_cap_cards)
            (0.28, 0.240, 0.56, 0.155, 11, 5),
            (2.38, 0.220, 0.63, 0.145, 11, 5),
            (4.42, 0.230, 0.59, 0.150, 11, 5),
        ],
        "tip_sectors": 8,
        "tip_cards": 2,
        "sunlit_layers": True,
        "bend": 0.23,
    },
    "conifer": {
        "tiers": [
            (14, 0.205, 0.24, 0.225, 0.215, 1.04),
            (16, 0.188, 0.35, 0.220, 0.210, 1.00),
            (15, 0.168, 0.46, 0.210, 0.205, 0.96),
            (14, 0.142, 0.57, 0.195, 0.195, 0.92),
            (12, 0.114, 0.68, 0.175, 0.185, 0.88),
            (10, 0.084, 0.78, 0.155, 0.170, 0.84),
            (7, 0.052, 0.87, 0.130, 0.150, 0.78),
            (4, 0.022, 0.94, 0.105, 0.130, 0.72),
        ],
        "core_rings": [
            (6, 0.085, 0.38, 0.19, 0.19, 0.85),
            (6, 0.070, 0.56, 0.17, 0.17, 0.80),
            (6, 0.048, 0.73, 0.14, 0.15, 0.75),
        ],
        "tip_sectors": 0,
        "tip_cards": 0,
        "bend": 0.18,
    },
}

TREE_RULES: dict[str, dict] = {
    "tree_small_02": {
        "woody_keep": ("trunk",),
        "woody_tris": 500,
        "woody_ratio": 0.86,
        "style": "camphor",
        "default_variant": "camphor",
        "variants": {
            "camphor": {"cards": [("project", "leaf_camphor_a"), ("project", "leaf_camphor_b")]},
            "camphor_hero": {
                "heightM": 8.2,
                "style": "camphor_hero",
                "cards": [
                    ("project", "leaf_camphor_a"),
                    ("project", "leaf_camphor_b"),
                    ("project", "leaf_camphor_sunlit"),
                ],
            },
            "red_maple": {
                "cards": [
                    ("variant", "mat_leaf_maple_v2", "leaf_maple_red.png", (0.58, 0.16, 0.14), 0.30),
                ]
            },
        },
    },
    "jacaranda_tree": {
        "woody_keep": ("trunk",),
        "woody_tris": 450,
        "woody_ratio": 0.74,
        "style": "camphor",
        "default_variant": "camphor_green",
        "variants": {
            "camphor_green": {
                "cards": [
                    ("variant", "mat_leaf_camphor_jacaranda_a", "leaf_camphor_a.png", (0.18, 0.40, 0.16), 0.30),
                    ("variant", "mat_leaf_camphor_jacaranda_b", "leaf_camphor_b.png", (0.18, 0.40, 0.16), 0.30),
                ]
            },
            "camphor_boulevard": {
                "heightM": 8.3,
                "style": "camphor_hero",
                "cards": [
                    ("project", "leaf_camphor_a"),
                    ("project", "leaf_camphor_b"),
                    ("project", "leaf_camphor_sunlit"),
                ],
            },
        },
    },
    "island_tree_01": {
        "woody_keep": ("__main__",),
        "woody_tris": 380,
        "woody_ratio": 0.80,
        "style": "camphor",
        "default_variant": "camphor_light",
        "variants": {
            "camphor_light": {
                "cards": [
                    ("variant", "mat_leaf_camphor_light_a", "leaf_camphor_a.png", (0.24, 0.45, 0.19), 0.28),
                    ("variant", "mat_leaf_camphor_light_b", "leaf_camphor_b.png", (0.24, 0.45, 0.19), 0.28),
                ]
            }
        },
    },
    "island_tree_02": {
        "woody_keep": ("__main__",),
        "woody_tris": 380,
        "woody_ratio": 0.80,
        "style": "camphor",
        "default_variant": "camphor_light",
        "variants": {
            "camphor_light": {
                "cards": [
                    ("variant", "mat_leaf_camphor_light_a", "leaf_camphor_a.png", (0.24, 0.45, 0.19), 0.28),
                    ("variant", "mat_leaf_camphor_light_b", "leaf_camphor_b.png", (0.24, 0.45, 0.19), 0.28),
                ]
            }
        },
    },
    "fir_tree_01": {
        "woody_keep": ("trunk",),
        "woody_tris": 400,
        "woody_ratio": 0.90,
        "style": "conifer",
        "node_filter": "_c_LOD0",
        "default_variant": "cedar",
        "variants": {
            "cedar": {
                "cards": [
                    ("variant", "mat_leaf_cedar_a", "leaf_camphor_a.png", (0.14, 0.30, 0.14), 0.55),
                    ("variant", "mat_leaf_cedar_b", "leaf_camphor_b.png", (0.14, 0.30, 0.14), 0.55),
                ]
            }
        },
    },
}

SHRUB_CARD_STYLES = {
    "shrub_01": {"seed": 11, "sets": [(3, 0.25, 1.24, 0.95), (3, 0.95, 1.12, 0.86)], "bend": 0.22},
    "shrub_02": {"seed": 23, "sets": [(4, 0.15, 1.14, 0.88), (3, 0.85, 1.24, 0.96)], "bend": 0.24},
    "shrub_03": {"seed": 37, "sets": [(3, 0.35, 1.06, 1.02), (3, 1.05, 1.18, 0.94)], "bend": 0.20},
}

SHRUB_CARD_VARIANTS = {
    "green": [("project", "leaf_camphor_a"), ("project", "leaf_camphor_b")],
    "loropetalum": [("variant", "mat_leaf_loropetalum_v2", "leaf_loropetalum.png", (0.30, 0.14, 0.22), 0.25)],
    "blossom": [("project", "leaf_blossom_pink"), ("project", "leaf_camphor_b")],
}

POTTED_PLANT_01_CARDS = [("project", "leaf_camphor_a"), ("project", "leaf_camphor_b")]


def _append_card(
    bm: bmesh.types.BMesh,
    uv_layer,
    mat_idx: int,
    center: tuple[float, float, float],
    width: float,
    height: float,
    rot_z: float,
    rot_x: float,
    rot_y: float,
    bend: float = 0.20,
    anchor_bottom: bool = True,
) -> None:
    """Gently V-curved 2-quad botanical leaf-spray card (matches MeshBuilder.add_foliage_card)."""
    hw = width * 0.5
    z0 = 0.0 if anchor_bottom else -height * 0.5
    z1 = height if anchor_bottom else height * 0.5
    depth = width * bend
    m = (
        Matrix.Translation(Vector(center))
        @ Matrix.Rotation(rot_z, 4, "Z")
        @ Matrix.Rotation(rot_y, 4, "Y")
        @ Matrix.Rotation(rot_x, 4, "X")
    )
    local = [
        (-hw, depth, z0), (0.0, -depth * 0.35, z0), (hw, depth, z0),
        (-hw, depth, z1), (0.0, -depth * 0.35, z1), (hw, depth, z1),
    ]
    vs = [bm.verts.new(m @ Vector(p)) for p in local]
    try:
        f1 = bm.faces.new((vs[0], vs[1], vs[4], vs[3]))
        f2 = bm.faces.new((vs[1], vs[2], vs[5], vs[4]))
    except ValueError:
        return
    for f, uvs in (
        (f1, [(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)]),
        (f2, [(0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0)]),
    ):
        f.material_index = mat_idx
        f.smooth = True
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv


def _card_spec_to_material(asset_id: str, variant: str, spec) -> bpy.types.Material:
    kind = spec[0]
    if kind == "project":
        name = "mat_" + spec[1]
        if name in bpy.data.materials:
            return bpy.data.materials[name]
        # Lazy fallback: rebuild the standard project card material.
        files = {
            "mat_leaf_camphor_a": "leaf_camphor_a.png",
            "mat_leaf_camphor_b": "leaf_camphor_b.png",
            "mat_leaf_camphor_sunlit": "leaf_camphor_sunlit.png",
            "mat_leaf_maple_red": "leaf_maple_red.png",
            "mat_leaf_loropetalum": "leaf_loropetalum.png",
            "mat_leaf_blossom_pink": "leaf_blossom_pink.png",
            "mat_leaf_canna": "leaf_canna.png",
        }
        return mm.make_leaf_card_variant_mat(name, files.get(name, spec[1] + ".png"))
    # ("variant", mat_name, source_card_file, tint_rgb, tint_mix)
    _, mat_name, card_file, tint_rgb, tint_mix = spec
    return mm.make_leaf_card_variant_mat(
        mat_name, card_file, roughness=0.62, alpha_cutoff=0.42, tint_rgb=tint_rgb, tint_mix=tint_mix
    )


# ---------------------------------------------------------------------------
# AssetLibrary
# ---------------------------------------------------------------------------

class AssetLibrary:
    def __init__(self, mats: dict[str, bpy.types.Material], storage_col: bpy.types.Collection):
        self.mats = mats
        self.storage_col = storage_col
        self.custom_slots: dict = json.loads(CUSTOM_MANIFEST_PATH.read_text(encoding="utf-8")).get("slots", {})
        self.cc0_assets: dict = json.loads(CC0_MANIFEST_PATH.read_text(encoding="utf-8")).get("assets", {})

        self._custom_state: dict[str, dict | None] = {}
        self._custom_checked: dict[str, bool] = {}
        self._cc0_masters: dict[tuple, bpy.types.Mesh | None] = {}
        self._cc0_stats: dict[tuple, dict] = {}
        self._prop_masters: dict | None = None
        self._group_parents: dict[tuple, bpy.types.Object] = {}
        self._counters: dict[str, int] = defaultdict(int)

        self.instances: list[dict] = []
        self.custom_errors: list[str] = []
        self.custom_fallbacks: dict[str, str] = {}
        self.fallback_logged: set[str] = set()
        self.stats: dict = {
            "placed": defaultdict(int),
            "masters": {},
            "custom": {},
            "missing_cc0": [],
        }

    # ------------------------------------------------------------------ custom slots

    def custom_glb_path(self, slot_id: str) -> Path:
        return CUSTOM_MODELS_DIR / f"{slot_id}.glb"

    def has_valid_custom_slot(self, slot_id: str) -> bool:
        return self._ensure_custom_master(slot_id) is not None

    def _ensure_custom_master(self, slot_id: str) -> dict | None:
        if slot_id in self._custom_state:
            return self._custom_state[slot_id]
        slot = self.custom_slots.get(slot_id)
        if slot is None:
            self._custom_state[slot_id] = None
            return None
        path = self.custom_glb_path(slot_id)
        if not path.is_file():
            self._custom_state[slot_id] = None
            self._custom_checked[slot_id] = False
            return None
        try:
            master = self._load_custom_master(slot_id, slot, path)
            self._custom_state[slot_id] = master
            self._custom_checked[slot_id] = True
            self.stats["custom"][slot_id] = {
                "source": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": master["sha256"],
                "tris": master["tris"],
                "height": master["height"],
            }
            print(
                f"[custom:{slot_id}] loaded {path.name} sha256={master['sha256'][:12]}… "
                f"tris={master['tris']} height={master['height']:.2f}m "
                f"size=({master['width']:.2f}×{master['depth']:.2f}×{master['height']:.2f})"
            )
        except Exception as exc:  # noqa: BLE001
            reason = str(exc)
            self._custom_state[slot_id] = None
            self._custom_checked[slot_id] = True
            self.custom_errors.append(f"{slot_id}: {reason}")
            self.custom_fallbacks[slot_id] = reason
            print(f"[custom:{slot_id}] ERROR {path.name}: {reason} — falling back to {slot.get('fallback')}")
        return self._custom_state[slot_id]

    def _load_custom_master(self, slot_id: str, slot: dict, path: Path) -> dict:
        # 1) Self-contained GLB structural validation before touching Blender import.
        data = path.read_bytes()
        if len(data) < 20:
            raise ValueError("file too small to be a GLB")
        magic, version, length = struct.unpack_from("<4sII", data, 0)
        if magic != b"glTF" or version != 2:
            raise ValueError("not a glTF 2.0 binary (.glb) file")
        if length != len(data):
            raise ValueError(f"GLB length header {length} != file size {len(data)}")
        doc = None
        off = 12
        while off + 8 <= len(data):
            clen, ctype = struct.unpack_from("<II", data, off)
            off += 8
            chunk = data[off:off + clen]
            off += clen
            if ctype == 0x4E4F534A:  # JSON
                doc = json.loads(chunk.decode("utf-8"), parse_constant=_reject_json_constant)
        if doc is None:
            raise ValueError("missing JSON chunk")
        asset = doc.get("asset") or {}
        if not str(asset.get("version", "")).startswith("2"):
            raise ValueError("glTF asset.version is not 2.x")
        for buf in doc.get("buffers", []) or []:
            uri = buf.get("uri")
            if uri is not None and not str(uri).startswith("data:"):
                raise ValueError(f"external buffer URI rejected: {uri!r}")
        for img in doc.get("images", []) or []:
            uri = img.get("uri")
            if uri is not None and not str(uri).startswith("data:"):
                raise ValueError(f"external image URI rejected: {uri!r}")
        meshes = doc.get("meshes") or []
        if not meshes:
            raise ValueError("contains no meshes")
        static_slot = slot.get("scope") != "runtime" and slot.get("tag") != "AVATAR"
        if static_slot:
            if doc.get("skins"):
                raise ValueError("skins/armature rejected for static slot")
            if doc.get("animations"):
                raise ValueError("animations rejected for static slot")
            if any(("skin" in n) for n in doc.get("nodes", []) or []):
                raise ValueError("skinned node rejected for static slot")

        # 2) Isolated import.
        before_objs = set(bpy.data.objects)
        before_cols = set(bpy.data.collections)
        before_meshes = set(bpy.data.meshes)
        before_mats = set(bpy.data.materials)
        before_imgs = set(bpy.data.images)
        before_arms = set(bpy.data.armatures)
        before_actions = set(bpy.data.actions)
        try:
            bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"glTF import failed: {exc}") from exc
        new_objs = [o for o in bpy.data.objects if o not in before_objs]
        new_cols = [c for c in bpy.data.collections if c not in before_cols]
        new_meshes = [m for m in bpy.data.meshes if m not in before_meshes]
        new_mats = [m for m in bpy.data.materials if m not in before_mats]
        new_imgs = [i for i in bpy.data.images if i not in before_imgs]
        new_arms = [a for a in bpy.data.armatures if a not in before_arms]
        new_actions = [a for a in bpy.data.actions if a not in before_actions]

        keep_mats: set[bpy.types.Material] = set()
        try:
            if static_slot and (new_arms or any(o.type == "ARMATURE" for o in new_objs)):
                raise ValueError("armature rejected for static slot")
            mesh_objs = [o for o in new_objs if o.type == "MESH" and o.data is not None]
            if not mesh_objs:
                raise ValueError("import produced no mesh geometry")

            # 3) Alignment: R_align maps configured forward direction to anchor -Y (+ yawDeg).
            yaw_deg = float(slot.get("yawDeg", 0.0))
            fwd = str(slot.get("forward", "-Y"))
            if fwd not in FORWARD_ANGLE_DEG:
                raise ValueError(f"unsupported forward {fwd!r}")
            angle = math.radians(FORWARD_ANGLE_DEG[fwd] + yaw_deg)
            r_align = Matrix.Rotation(angle, 4, "Z")

            # 4) Merge all mesh children into one master bmesh: q = R_align @ M_world @ v.
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new("UVMap")
            dst_mats: list[bpy.types.Material] = []
            dst_idx: dict = {}

            def mat_slot(m):
                if m not in dst_idx:
                    dst_idx[m] = len(dst_mats)
                    dst_mats.append(m)
                return dst_idx[m]

            total_tris = 0
            has_valid_geometry = False
            for obj in mesh_objs:
                me = obj.data
                if len(me.vertices) == 0 or len(me.polygons) == 0:
                    continue
                src_bm = bmesh.new()
                src_bm.from_mesh(me)
                src_uv = src_bm.loops.layers.uv.active
                xform = r_align @ obj.matrix_world
                det = xform.to_3x3().determinant()
                src_bm.transform(xform)
                if det < 0.0:
                    bmesh.ops.reverse_faces(src_bm, faces=list(src_bm.faces))
                src_bm.verts.ensure_lookup_table()
                src_bm.faces.ensure_lookup_table()
                for v in src_bm.verts:
                    if not (math.isfinite(v.co.x) and math.isfinite(v.co.y) and math.isfinite(v.co.z)):
                        src_bm.free()
                        raise ValueError("non-finite vertex coordinate")
                vmap = {v: bm.verts.new(v.co) for v in src_bm.verts}
                src_mats = list(me.materials) if me.materials else []
                for f in src_bm.faces:
                    try:
                        nf = bm.faces.new([vmap[v] for v in f.verts])
                    except ValueError:
                        continue
                    sm = src_mats[f.material_index] if f.material_index < len(src_mats) else None
                    if sm is not None:
                        keep_mats.add(sm)
                        nf.material_index = mat_slot(sm)
                        nf.smooth = f.smooth
                    if src_uv is not None:
                        for ls, ld in zip(f.loops, nf.loops):
                            try:
                                ld[uv].uv = ls[src_uv].uv
                            except Exception:
                                pass
                    total_tris += max(0, len(f.verts) - 2)
                    has_valid_geometry = True
                src_bm.free()

            if not has_valid_geometry or not bm.faces:
                bm.free()
                raise ValueError("empty geometry after merge")

            # 5) Normalize bottom-center + target height (height < 1e-5 m rejected).
            xs = [v.co.x for v in bm.verts]
            ys = [v.co.y for v in bm.verts]
            zs = [v.co.z for v in bm.verts]
            zmin, zmax = min(zs), max(zs)
            raw_h = zmax - zmin
            if raw_h < 1e-5:
                bm.free()
                raise ValueError("model height < 1e-5 m (degenerate/flat)")
            height_m = float(slot["heightM"])
            s = height_m / raw_h
            px = (min(xs) + max(xs)) * 0.5
            py = (min(ys) + max(ys)) * 0.5
            for v in bm.verts:
                co = v.co
                v.co = Vector(((co.x - px) * s, (co.y - py) * s, (co.z - zmin) * s))
            bm.normal_update()
            width = (max(xs) - min(xs)) * s
            depth = (max(ys) - min(ys)) * s
            mesh = bpy.data.meshes.new(f"MASTER_custom_{slot_id}")
            _bind_mesh_materials(bm, mesh, dst_mats)
            bm.free()

            # Shrink oversized imported textures to keep bundle budgets in check.
            for mat in dst_mats:
                self._prepare_material_images(mat, max_dim=1024, bake=False, asset_key=f"custom_{slot_id}")

            temp_obj = bpy.data.objects.new(f"_tmp_custom_{slot_id}", mesh)
            self.storage_col.objects.link(temp_obj)

            # Enforce the slot's single-copy triangle ceiling with a one-time master Decimate.
            max_tris = int(slot.get("maxTris", 30000))
            cur_tris = mesh_triangle_count(mesh)
            if cur_tris > max_tris:
                print(f"[custom:{slot_id}] tris {cur_tris} > maxTris {max_tris}; decimating master once")
                new_tris = self._decimate_object(temp_obj, max_tris)
                print(f"[custom:{slot_id}] decimated master to {new_tris} tris")
                if new_tris > max_tris * 1.05:
                    self._prune_components_to_budget(mesh, max_tris)
            final_tris = mesh_triangle_count(mesh)

            temp_obj.name = f"MASTER_custom_{slot_id}"
            temp_obj.data.name = f"MASTER_custom_{slot_id}"
            temp_obj.hide_render = True
            temp_obj.hide_viewport = True
            master = {
                "slot": slot_id,
                "mesh": mesh,
                "obj": temp_obj,
                "tris": final_tris,
                "height": height_m,
                "width": width,
                "depth": depth,
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            self.stats["masters"][f"custom_{slot_id}"] = final_tris
            return master
        finally:
            # Remove all temporary imported objects / collections / datablocks not kept.
            for o in new_objs:
                try:
                    if o.name in bpy.data.objects:
                        bpy.data.objects.remove(o, do_unlink=True)
                except Exception:
                    pass
            for c in new_cols:
                try:
                    if c.name in bpy.data.collections:
                        bpy.data.collections.remove(c)
                except Exception:
                    pass
            for m in new_meshes:
                try:
                    if m.users == 0:
                        bpy.data.meshes.remove(m)
                except Exception:
                    pass
            for a in new_arms:
                try:
                    if a.users == 0:
                        bpy.data.armatures.remove(a)
                except Exception:
                    pass
            for a in new_actions:
                try:
                    if a.users == 0:
                        bpy.data.actions.remove(a)
                except Exception:
                    pass
            for mat in new_mats:
                try:
                    if mat not in keep_mats and mat.users == 0:
                        bpy.data.materials.remove(mat)
                except Exception:
                    pass
            for img in new_imgs:
                try:
                    if img.users == 0:
                        bpy.data.images.remove(img)
                except Exception:
                    pass

    def place_custom_slot(
        self,
        slot_id: str,
        anchor_pos: tuple[float, float, float],
        site_yaw: float,
        site_scale: float,
        target_col: bpy.types.Collection,
        name_prefix: str | None = None,
        tilt_y: float = 0.0,
    ) -> bpy.types.Object | None:
        master = self._ensure_custom_master(slot_id)
        if master is None:
            return None
        slot = self.custom_slots[slot_id]
        tag = str(slot.get("tag", "DECOR"))
        prefix = {
            "INST": "INST_CUSTOM",
            "DECOR": "DECOR_CUSTOM",
            "COLLIDE": "DECOR_CUSTOM",
            "AVATAR": "AVATAR_CUSTOM",
        }.get(tag, "DECOR_CUSTOM")
        if name_prefix:
            prefix = name_prefix
        key = f"custom_{slot_id}"
        self._counters[key] += 1
        idx = self._counters[key]
        group = self._get_group_parent(target_col, f"INST_GROUP_custom_{slot_id}", (anchor_pos[0], anchor_pos[1]))
        obj = place_instance(
            f"{prefix}_{slot_id}_{idx}",
            master["mesh"],
            location=anchor_pos,
            rotation_euler=(0.0, float(tilt_y), float(site_yaw)),
            scale=float(site_scale),
            collection=target_col,
            parent=group,
        )
        if slot.get("collision") == "proxy":
            proxy = self._make_collision_proxy(
                f"COLLIDE_PROXY_custom_{slot_id}_{idx}",
                anchor_pos,
                site_yaw,
                site_scale,
                master["width"],
                master["depth"],
                master["height"],
                target_col,
            )
        self.stats["placed"][f"custom:{slot_id}"] += 1
        self.instances.append({
            "slot": slot_id,
            "source": f"custom_models/{slot_id}.glb",
            "sha256": master["sha256"],
            "anchor": tuple(round(float(v), 3) for v in anchor_pos),
            "trs": {"yawDeg": round(math.degrees(site_yaw), 2), "scale": round(float(site_scale), 3)},
            "collection": target_col.name,
            "object": obj.name,
            "fallback": None,
        })
        return obj

    def _make_collision_proxy(self, name, anchor, yaw, scale, width, depth, height, col) -> bpy.types.Object:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((width * scale, depth * scale, height * scale, 1.0)))
        for v in bm.verts:
            v.co.z += height * scale * 0.5
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mat = self.mats.get("concrete_dark")
        if mat is not None:
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        obj.location = Vector(anchor)
        obj.rotation_euler = (0.0, 0.0, float(yaw))
        col.objects.link(obj)
        return obj

    # ------------------------------------------------------------------ prop masters

    def ensure_prop_masters(self) -> dict:
        if self._prop_masters is None:
            from .prop_masters import build_prop_masters

            self._prop_masters = build_prop_masters(self.mats, self.storage_col)
            for k, v in self._prop_masters.get("stats", {}).items():
                self.stats["masters"][f"prop_{k}"] = v
        return self._prop_masters

    def get_prop_master(self, key: str, variant: str | None = None):
        masters = self.ensure_prop_masters()
        if key == "bicycle":
            variants = masters.get("bicycle", {})
            if variant in variants:
                return variants[variant]
            return next(iter(variants.values()), None)
        return masters.get(key)

    def place_prop(
        self,
        key: str,
        location: tuple[float, float, float],
        target_col: bpy.types.Collection,
        variant: str | None = None,
        yaw: float = 0.0,
        scale: float = 1.0,
        rotation_euler: tuple[float, float, float] | None = None,
        name: str | None = None,
        tag: str = "INST",
        group: bool = True,
    ) -> bpy.types.Object | None:
        master = self.get_prop_master(key, variant)
        if master is None:
            return None
        mesh = master.data if isinstance(master, bpy.types.Object) else master
        if name is None:
            ck = f"prop_{key}_{variant or ''}"
            self._counters[ck] += 1
            name = f"{tag}_{key}_{variant or 'v'}_{self._counters[ck]}"
        rot = rotation_euler if rotation_euler is not None else (0.0, 0.0, float(yaw))
        parent = None
        if group:
            parent = self._get_group_parent(target_col, f"INST_GROUP_prop_{key}_{variant or 'default'}", (location[0], location[1]))
        obj = place_instance(name, mesh, location=location, rotation_euler=rot, scale=float(scale), collection=target_col, parent=parent)
        self.stats["placed"][f"prop:{key}"] += 1
        self.instances.append({
            "slot": f"prop:{key}",
            "source": "prop_masters.py",
            "sha256": None,
            "anchor": tuple(round(float(v), 3) for v in location),
            "trs": {"yawDeg": round(math.degrees(rot[2]), 2), "scale": round(float(scale), 3)},
            "collection": target_col.name,
            "object": obj.name,
            "fallback": "master",
        })
        return obj

    # ------------------------------------------------------------------ CC0 masters

    def get_cc0_master(
        self,
        asset_id: str,
        variant: str | None = None,
        target_height: float | None = None,
        max_tris: int | None = None,
        mats_override: dict | None = None,
    ) -> bpy.types.Mesh | None:
        entry = self.cc0_assets.get(asset_id)
        if not entry or not entry.get("enabled") or not entry.get("sha256"):
            self._log_missing(asset_id, "disabled or missing sha256 in data/cc0-assets.json")
            return None
        height = float(target_height if target_height is not None else entry["heightM"])
        if target_height is None and entry.get("family") == "tree" and variant:
            v_cfg = TREE_RULES.get(asset_id, {}).get("variants", {}).get(variant)
            if v_cfg and v_cfg.get("heightM") is not None:
                height = float(v_cfg["heightM"])
        tri_cap = int(max_tris if max_tris is not None else entry["maxTris"])
        key = (asset_id, variant or "", round(height, 4), tri_cap)
        if key in self._cc0_masters:
            return self._cc0_masters[key]
        t0 = time.time()
        resolution = entry.get("resolution", "1k")
        cdir, gltf_path = _find_cached_gltf(asset_id, resolution, entry.get("sha256"))
        if gltf_path is None or not gltf_path.is_file():
            self._log_missing(asset_id, f"cache miss at .cache/campus/{asset_id}/{resolution}/<sha>/")
            self._cc0_masters[key] = None
            return None
        try:
            family = entry.get("family")
            if family == "tree":
                mesh = self._build_hybrid_tree_master(asset_id, variant, height, tri_cap, gltf_path, entry)
            elif asset_id in ("shrub_01", "shrub_02", "shrub_03"):
                mesh = self._build_shrub_card_master(asset_id, variant, height, tri_cap, entry)
            elif asset_id == "potted_plant_01":
                mesh = self._build_potted_plant_01_hybrid(asset_id, variant, height, tri_cap, gltf_path, entry)
            else:
                mesh = self._build_imported_master(asset_id, variant, height, tri_cap, gltf_path, entry, mats_override)
            self._cc0_masters[key] = mesh
            dt = time.time() - t0
            if mesh is not None:
                tris = mesh_triangle_count(mesh)
                self.stats["masters"][f"cc0_{asset_id}_{variant or 'default'}"] = tris
                print(
                    f"[cc0:{asset_id}:{variant or 'default'}] master ready tris={tris}/{tri_cap} "
                    f"height={height:.2f}m t={dt:.1f}s"
                )
            return mesh
        except Exception as exc:  # noqa: BLE001
            print(f"[cc0:{asset_id}:{variant or 'default'}] ERROR building master: {exc}")
            import traceback

            traceback.print_exc()
            self._cc0_masters[key] = None
            return None

    def _log_missing(self, asset_id: str, reason: str) -> None:
        tag = f"{asset_id}:{reason}"
        if asset_id not in self.fallback_logged:
            self.fallback_logged.add(asset_id)
            self.stats["missing_cc0"].append(tag)
            print(f"[cc0:{asset_id}] UNAVAILABLE ({reason}) — using legacy/procedural fallback")

    def place_cc0(
        self,
        asset_id: str,
        location: tuple[float, float, float],
        target_col: bpy.types.Collection,
        variant: str | None = None,
        yaw: float = 0.0,
        scale: float = 1.0,
        rotation_euler: tuple[float, float, float] | None = None,
        name: str | None = None,
        tag: str = "INST",
        group: bool = True,
    ) -> bpy.types.Object | None:
        mesh = self.get_cc0_master(asset_id, variant=variant)
        if mesh is None:
            return None
        if name is None:
            ck = f"cc0_{asset_id}_{variant or ''}"
            self._counters[ck] += 1
            name = f"{tag}_{asset_id}_{self._counters[ck]}"
        rot = rotation_euler if rotation_euler is not None else (0.0, 0.0, float(yaw))
        parent = None
        if group:
            parent = self._get_group_parent(target_col, f"INST_GROUP_{asset_id}_{variant or 'default'}", (location[0], location[1]))
        obj = place_instance(name, mesh, location=location, rotation_euler=rot, scale=float(scale), collection=target_col, parent=parent)
        self.stats["placed"][f"cc0:{asset_id}:{variant or 'default'}"] += 1
        self.instances.append({
            "slot": f"cc0:{asset_id}",
            "source": f"cc0/{asset_id}",
            "sha256": self.cc0_assets[asset_id].get("sha256"),
            "anchor": tuple(round(float(v), 3) for v in location),
            "trs": {"yawDeg": round(math.degrees(rot[2]), 2), "scale": round(float(scale), 3)},
            "collection": target_col.name,
            "object": obj.name,
            "fallback": None,
        })
        return obj

    def _get_group_parent(self, target_col: bpy.types.Collection, prefix: str, xy: tuple[float, float]) -> bpy.types.Object:
        cx = int(math.floor(xy[0] / GROUP_CELL_SIZE))
        cy = int(math.floor(xy[1] / GROUP_CELL_SIZE))
        key = (target_col.name, prefix, cx, cy)
        parent = self._group_parents.get(key)
        if parent is None:
            safe = prefix.replace(" ", "_")
            name = f"{safe}_c{cx}_{cy}"
            parent = create_empty(name, target_col, location=(0.0, 0.0, 0.0), size=0.25)
            self._group_parents[key] = parent
        return parent

    # ------------------------------------------------------------------ hybrid trees

    def _build_hybrid_tree_master(
        self,
        asset_id: str,
        variant: str | None,
        height: float,
        max_tris: int,
        gltf_path: Path,
        entry: dict,
    ) -> bpy.types.Mesh:
        rule = TREE_RULES[asset_id]
        variant = variant or rule["default_variant"]
        if variant not in rule["variants"]:
            print(f"[cc0:{asset_id}] unknown variant {variant!r}; using {rule['default_variant']}")
            variant = rule["default_variant"]
        yaw_deg = float(entry.get("yawDeg", 0.0))
        r_yaw = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        woody_pred = _make_woody_pred(asset_id, rule["woody_keep"])
        node_filter = rule.get("node_filter")

        seed = self._import_gltf(gltf_path)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        dst_mats: list[bpy.types.Material] = []
        dst_idx: dict = {}

        def mat_slot(m):
            if m not in dst_idx:
                dst_idx[m] = len(dst_mats)
                dst_mats.append(m)
            return dst_idx[m]

        woody_tris = 0
        keep_mats: set[bpy.types.Material] = set()
        try:
            for obj in seed["objects"]:
                if obj.type != "MESH" or obj.data is None:
                    continue
                if node_filter and node_filter not in obj.name:
                    continue
                src_bm = bmesh.new()
                src_bm.from_mesh(obj.data)
                src_mats = list(obj.data.materials) if obj.data.materials else []
                src_uv = src_bm.loops.layers.uv.active
                src_bm.faces.ensure_lookup_table()
                kill = []
                for f in src_bm.faces:
                    mname = src_mats[f.material_index].name if f.material_index < len(src_mats) else ""
                    if not woody_pred(mname):
                        kill.append(f)
                if kill:
                    bmesh.ops.delete(src_bm, geom=kill, context="FACES")
                loose = [v for v in src_bm.verts if not v.link_faces]
                if loose:
                    bmesh.ops.delete(src_bm, geom=loose, context="VERTS")
                if not src_bm.faces:
                    src_bm.free()
                    continue
                xform = r_yaw @ obj.matrix_world
                det = xform.to_3x3().determinant()
                src_bm.transform(xform)
                if det < 0.0:
                    bmesh.ops.reverse_faces(src_bm, faces=list(src_bm.faces))
                src_bm.verts.ensure_lookup_table()
                src_bm.faces.ensure_lookup_table()
                vmap = {v: bm.verts.new(v.co) for v in src_bm.verts}
                for f in src_bm.faces:
                    try:
                        nf = bm.faces.new([vmap[v] for v in f.verts])
                    except ValueError:
                        continue
                    sm = src_mats[f.material_index] if f.material_index < len(src_mats) else None
                    if sm is not None:
                        keep_mats.add(sm)
                        nf.material_index = mat_slot(sm)
                        nf.smooth = f.smooth
                    if src_uv is not None:
                        for ls, ld in zip(f.loops, nf.loops):
                            try:
                                ld[uv].uv = ls[src_uv].uv
                            except Exception:
                                pass
                    woody_tris += max(0, len(f.verts) - 2)
                src_bm.free()
        finally:
            self._cleanup_import(seed, keep_mats)

        if not bm.faces:
            bm.free()
            raise ValueError("no woody trunk/branch geometry retained")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(f"MASTER_cc0_{asset_id}_{variant}")
        _bind_mesh_materials(bm, mesh, dst_mats)
        bm.free()

        temp_obj = bpy.data.objects.new(f"_tmp_master_{asset_id}_{variant}", mesh)
        self.storage_col.objects.link(temp_obj)
        # Decimate woody skeleton on the master (UV-preserving Collapse).
        woody_target = int(rule["woody_tris"])
        if mesh_triangle_count(mesh) > woody_target * 1.15:
            self._decimate_object(temp_obj, woody_target)
        # Shrink Poly Haven bark textures to 512px.
        for mat in dst_mats:
            self._prepare_material_images(mat, max_dim=512, bake=True, asset_key=asset_id)

        # Center trunk base at (0, 0, 0), scale woody skeleton proportionally, tame root flare,
        # and seat a tapered bark collar cleanly below Z=0 so no jagged roots hover.
        card_specs = rule["variants"][variant]["cards"]
        card_mats = [_card_spec_to_material(asset_id, variant, spec) for spec in card_specs]
        for cm in card_mats:
            mm.configure_leaf_mask_material(cm, 0.42)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.verts.ensure_lookup_table()
        uv2 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")

        sorted_vs = sorted(bm.verts, key=lambda v: v.co.z)
        zmin = sorted_vs[0].co.z
        zmax = sorted_vs[-1].co.z
        raw_h = max(1e-5, zmax - zmin)
        woody_h = height * float(rule.get("woody_ratio", 0.84))
        s = woody_h / raw_h

        # Use median XY of the lowest trunk ring so crooked upper branches never drag the trunk off (0, 0).
        trunk_mat_idx = next(
            (i for i, m in enumerate(mesh.materials) if m and ("trunk" in m.name.lower() or "bark" in m.name.lower())),
            0,
        )
        trunk_vs = sorted(
            {v for f in bm.faces if f.material_index == trunk_mat_idx for v in f.verts},
            key=lambda v: v.co.z,
        ) or sorted_vs
        base_slice = [v for v in trunk_vs if v.co.z <= trunk_vs[0].co.z + raw_h * 0.15]
        if len(base_slice) < 3:
            base_slice = trunk_vs[:min(6, len(trunk_vs))]
        elif len(base_slice) > 24:
            base_slice = base_slice[:24]
        bx = sorted(v.co.x for v in base_slice)[len(base_slice) // 2]
        by = sorted(v.co.y for v in base_slice)[len(base_slice) // 2]
        for v in bm.verts:
            co = v.co
            v.co = Vector(((co.x - bx) * s, (co.y - by) * s, (co.z - zmin) * s))

        # Phase 3 P0-2 fix: for broadleaf camphor trees, smoothly pull the lower trunk (z < 2.2 m)
        # onto the vertical (0, 0) planter axis so yaw rotation NEVER drags a trunk out of its stone
        # pit, and add a sturdy grounded bark lower-trunk segment (z = -0.10..2.25 m, r = 0.22 -> 0.14 m).
        variant_cfg = rule["variants"][variant]
        style_name = variant_cfg.get("style", rule["style"])
        is_camphor_tree = style_name in ("camphor", "camphor_hero")

        if is_camphor_tree:
            # Compute smoothed horizontal trunk centerline across vertical slabs z in [0, 3.6]
            bin_h = 0.45
            slab_centers: list[tuple[float, float, float]] = []
            for bi in range(8):
                za, zb = bi * bin_h, (bi + 1) * bin_h
                pts_b = [v.co for v in bm.verts if za <= v.co.z < zb]
                if not pts_b:
                    continue
                xs_b = sorted(p.x for p in pts_b)
                ys_b = sorted(p.y for p in pts_b)
                mid_i = len(pts_b) // 2
                slab_centers.append((za + bin_h * 0.5, xs_b[mid_i], ys_b[mid_i]))
            if slab_centers:
                def _center_at(zc: float) -> tuple[float, float]:
                    if zc <= slab_centers[0][0]:
                        return slab_centers[0][1], slab_centers[0][2]
                    if zc >= slab_centers[-1][0]:
                        return slab_centers[-1][1], slab_centers[-1][2]
                    for k in range(len(slab_centers) - 1):
                        z0_s, x0_s, y0_s = slab_centers[k]
                        z1_s, x1_s, y1_s = slab_centers[k + 1]
                        if z0_s <= zc <= z1_s:
                            t_s = (zc - z0_s) / max(z1_s - z0_s, 1e-4)
                            return x0_s + (x1_s - x0_s) * t_s, y0_s + (y1_s - y0_s) * t_s
                    return 0.0, 0.0

                for v in bm.verts:
                    if v.co.z < 3.65:
                        cx_z, cy_z = _center_at(v.co.z)
                        if v.co.z <= 2.20:
                            w_pull = 1.0
                        else:
                            t_fade = (v.co.z - 2.20) / 1.45
                            w_pull = 1.0 - (t_fade * t_fade * (3.0 - 2.0 * t_fade))
                        v.co.x -= cx_z * w_pull
                        v.co.y -= cy_z * w_pull

        # Estimate mid-trunk shaft radius and tame wide angular root-flare spikes below 0.45 m.
        shaft_rs = sorted(
            math.hypot(v.co.x, v.co.y)
            for v in bm.verts
            if 0.55 <= v.co.z <= min(1.35, woody_h * 0.25)
        )
        r_shaft = shaft_rs[len(shaft_rs) // 2] if shaft_rs else 0.16
        r_shaft = max(0.11, min(0.28, r_shaft))
        r_flare_limit = max(0.26, r_shaft * 1.42)
        for v in bm.verts:
            if v.co.z < 0.45:
                r = math.hypot(v.co.x, v.co.y)
                if r > r_flare_limit:
                    sc_xy = r_flare_limit / r
                    v.co.x *= sc_xy
                    v.co.y *= sc_xy
                    v.co.z = min(v.co.z, -0.02)

        # Ensure sturdy grounded bark lower trunk / root flare centered at (0, 0).
        if is_camphor_tree:
            # Prefer real PBR bark material on the mesh when available
            bark_slot = next(
                (i for i, m in enumerate(mesh.materials) if m and ("trunk" in m.name.lower() or "bark" in m.name.lower())),
                -1,
            )
            if bark_slot < 0 and "bark" in self.mats:
                bark_slot = ensure_mesh_material(mesh, self.mats["bark"])
            if bark_slot < 0:
                bark_slot = trunk_mat_idx
            # Two stacked tapered bark rings: flared root neck (-0.10..0.32 m) + vertical shaft (0.32..2.25 m)
            for z0_t, z1_t, r1_t, r2_t in ((-0.10, 0.34, 0.22, 0.185), (0.32, 2.25, 0.185, 0.14)):
                seg_res = bmesh.ops.create_cone(
                    bm,
                    cap_ends=(z0_t < 0.0),
                    cap_tris=False,
                    segments=10,
                    radius1=r1_t,
                    radius2=r2_t,
                    depth=z1_t - z0_t,
                    matrix=Matrix.Translation(Vector((0.0, 0.0, 0.5 * (z0_t + z1_t)))),
                )
                for v in seg_res["verts"]:
                    for f in v.link_faces:
                        f.material_index = bark_slot
                        f.smooth = len(f.verts) <= 4
                        for loop in f.loops:
                            co = loop.vert.co
                            loop[uv2].uv = (math.atan2(co.y, co.x) / math.pi, co.z * 0.9)
        else:
            collar_res = bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=8,
                radius1=max(0.16, r_shaft * 1.32),
                radius2=max(0.10, r_shaft * 0.96),
                depth=0.34,
                matrix=Matrix.Translation(Vector((0.0, 0.0, 0.09))),
            )
            for v in collar_res["verts"]:
                for f in v.link_faces:
                    f.material_index = trunk_mat_idx
                    f.smooth = len(f.verts) <= 4
                    for loop in f.loops:
                        co = loop.vert.co
                        loop[uv2].uv = (math.atan2(co.y, co.x) / math.pi, co.z * 1.8)

        # Compute upper-branch crown centroid & sample outer branch-tip anchors before adding cards.
        upper_vs = [v.co.copy() for v in bm.verts if v.co.z >= woody_h * 0.46]
        if upper_vs:
            cx_c = 0.78 * (sum(p.x for p in upper_vs) / len(upper_vs))
            cy_c = 0.78 * (sum(p.y for p in upper_vs) / len(upper_vs))
        else:
            cx_c, cy_c = 0.0, 0.0

        card_indices = [ensure_mesh_material(mesh, cm) for cm in card_mats]
        style = TREE_STYLES[style_name]
        sunlit_layers = bool(style.get("sunlit_layers")) and len(card_indices) >= 3
        seed_rng = random.Random((sum(ord(c) for c in asset_id) * 131 + sum(ord(c) for c in variant)) & 0x7FFFFFFF)
        rot_seed = seed_rng.uniform(0.0, math.pi * 2.0)

        def pick_card_mat(z_norm: float, seq: int) -> int:
            if not sunlit_layers:
                return card_indices[seq % len(card_indices)]
            if z_norm >= 0.76:
                return card_indices[2] if (seq % 4 != 0) else card_indices[1]
            if z_norm >= 0.62:
                return card_indices[1] if (seq % 3 != 0) else card_indices[2]
            return card_indices[0] if (seq % 3 != 2) else card_indices[1]

        # 1) Branch-tip starburst clusters wrapping actual woody branch tips
        n_sectors = int(style.get("tip_sectors", 0))
        tip_cards = int(style.get("tip_cards", 0))
        if n_sectors > 0 and tip_cards > 0 and upper_vs:
            sector_tips: list[Vector | None] = [None] * n_sectors
            sector_r = [0.0] * n_sectors
            for p in upper_vs:
                if p.z < height * 0.48:
                    continue
                dx_p, dy_p = p.x - cx_c, p.y - cy_c
                rp = math.hypot(dx_p, dy_p)
                sec = int(((math.atan2(dy_p, dx_p) + math.pi) / (2.0 * math.pi)) * n_sectors) % n_sectors
                if rp > sector_r[sec]:
                    sector_r[sec] = rp
                    sector_tips[sec] = p
            apex_p = max(upper_vs, key=lambda p: p.z)
            tip_list = [t for t in sector_tips if t is not None and math.hypot(t.x - cx_c, t.y - cy_c) > 0.06 * height]
            tip_list.append(apex_p)
            for ti, tp in enumerate(tip_list):
                ang_base = math.atan2(tp.y - cy_c, tp.x - cx_c)
                dist_tip = math.hypot(tp.x - cx_c, tp.y - cy_c)
                for jc in range(tip_cards):
                    ang_c = ang_base + jc * (math.pi / tip_cards) + seed_rng.uniform(-0.22, 0.22)
                    _append_card(
                        bm,
                        uv2,
                        pick_card_mat(min(0.95, (tp.z / max(height, 1e-4)) + 0.04), ti + jc),
                        center=(
                            tp.x + seed_rng.uniform(-0.025, 0.025) * height,
                            tp.y + seed_rng.uniform(-0.025, 0.025) * height,
                            min(height * 0.94, tp.z + 0.03 * height + seed_rng.uniform(-0.02, 0.03) * height),
                        ),
                        width=0.285 * height * seed_rng.uniform(0.90, 1.15),
                        height=0.255 * height * seed_rng.uniform(0.90, 1.15),
                        rot_z=ang_c,
                        rot_x=0.52 + seed_rng.uniform(-0.34, 0.34),
                        rot_y=seed_rng.uniform(-0.25, 0.25),
                        bend=style["bend"],
                        anchor_bottom=False,
                    )
                if dist_tip > 0.27 * height:
                    # Bridge wide branch tips smoothly back into the central dome
                    _append_card(
                        bm,
                        uv2,
                        pick_card_mat((tp.z / max(height, 1e-4)) + 0.04, ti),
                        center=(0.55 * tp.x + 0.45 * cx_c, 0.55 * tp.y + 0.45 * cy_c, tp.z + 0.04 * height),
                        width=0.27 * height,
                        height=0.24 * height,
                        rot_z=ang_base + math.pi * 0.5,
                        rot_x=0.45,
                        rot_y=0.0,
                        bend=style["bend"],
                        anchor_bottom=False,
                    )

        # 2) Inner volumetric core cards filling canopy interior
        for ri, (n_core, rad_r, z_r, cw_r, ch_r, pitch) in enumerate(style.get("core_rings", [])):
            for k in range(n_core):
                ang = (2.0 * math.pi * k) / n_core + rot_seed + ri * 0.45 + seed_rng.uniform(-0.25, 0.25)
                r_k = rad_r * height * seed_rng.uniform(0.55, 1.15)
                _append_card(
                    bm,
                    uv2,
                    pick_card_mat(z_r - 0.05 if sunlit_layers else z_r, k + ri),
                    center=(
                        cx_c + math.cos(ang) * r_k,
                        cy_c + math.sin(ang) * r_k,
                        z_r * height + seed_rng.uniform(-0.03, 0.03) * height,
                    ),
                    width=cw_r * height * seed_rng.uniform(0.90, 1.15),
                    height=ch_r * height * seed_rng.uniform(0.90, 1.15),
                    rot_z=ang + seed_rng.uniform(-0.4, 0.4),
                    rot_x=pitch + seed_rng.uniform(-0.30, 0.30),
                    rot_y=seed_rng.uniform(-0.25, 0.25),
                    bend=style["bend"],
                    anchor_bottom=False,
                )

        # 3) Lush multi-tiered outer dome shell
        for ti, (n_cards, rad_r, z_r, cw_r, ch_r, pitch) in enumerate(style["tiers"]):
            for k in range(n_cards):
                ang = (2.0 * math.pi * k) / n_cards + rot_seed + ti * 0.31 + seed_rng.uniform(-0.22, 0.22)
                r_k = rad_r * height * seed_rng.uniform(0.76, 1.10)
                _append_card(
                    bm,
                    uv2,
                    pick_card_mat(z_r, k + ti),
                    center=(
                        cx_c + math.cos(ang) * r_k,
                        cy_c + math.sin(ang) * r_k,
                        z_r * height + seed_rng.uniform(-0.030, 0.035) * height,
                    ),
                    width=cw_r * height * seed_rng.uniform(0.90, 1.14),
                    height=ch_r * height * seed_rng.uniform(0.90, 1.14),
                    rot_z=ang + math.pi * 0.5 + seed_rng.uniform(-0.32, 0.32),
                    rot_x=pitch + seed_rng.uniform(-0.28, 0.28),
                    rot_y=seed_rng.uniform(-0.22, 0.22),
                    bend=style["bend"],
                    anchor_bottom=False,
                )

        # 4) Asymmetric spreading sub-crown lobes for mature hero camphors (umbrella volume + sunlit tops)
        for li, (az_l, off_r, z_l, lobe_r, n_side, n_cap) in enumerate(style.get("sub_crowns", [])):
            ang_l = az_l + rot_seed
            lx = cx_c + math.cos(ang_l) * off_r * height
            ly = cy_c + math.sin(ang_l) * off_r * height
            lz = z_l * height
            for k in range(n_side):
                ak = (2.0 * math.pi * k) / n_side + seed_rng.uniform(-0.22, 0.22)
                rk = lobe_r * height * seed_rng.uniform(0.72, 1.12)
                zk = lz + seed_rng.uniform(-0.055, 0.045) * height
                _append_card(
                    bm,
                    uv2,
                    pick_card_mat(zk / max(height, 1e-4) + 0.04, k + li * 3),
                    center=(lx + math.cos(ak) * rk, ly + math.sin(ak) * rk, zk),
                    width=0.255 * height * seed_rng.uniform(0.90, 1.14),
                    height=0.225 * height * seed_rng.uniform(0.90, 1.14),
                    rot_z=ak + math.pi * 0.5 + seed_rng.uniform(-0.30, 0.30),
                    rot_x=0.38 + seed_rng.uniform(-0.24, 0.28),
                    rot_y=seed_rng.uniform(-0.20, 0.20),
                    bend=style["bend"],
                    anchor_bottom=False,
                )
            for k in range(n_cap):
                ak = (2.0 * math.pi * k) / n_cap + li * 0.7 + seed_rng.uniform(-0.25, 0.25)
                rk = lobe_r * 0.52 * height * seed_rng.uniform(0.45, 1.05)
                zk = lz + 0.095 * height + seed_rng.uniform(-0.02, 0.03) * height
                mat_cap = card_indices[2] if sunlit_layers else card_indices[(k + li) % len(card_indices)]
                _append_card(
                    bm,
                    uv2,
                    mat_cap,
                    center=(lx + math.cos(ak) * rk, ly + math.sin(ak) * rk, zk),
                    width=0.245 * height * seed_rng.uniform(0.92, 1.14),
                    height=0.215 * height * seed_rng.uniform(0.92, 1.14),
                    rot_z=ak + seed_rng.uniform(-0.35, 0.35),
                    rot_x=0.82 + seed_rng.uniform(-0.22, 0.22),
                    rot_y=seed_rng.uniform(-0.18, 0.18),
                    bend=style["bend"],
                    anchor_bottom=False,
                )
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        final_tris = mesh_triangle_count(mesh)
        if final_tris > max_tris:
            print(f"[cc0:{asset_id}:{variant}] WARN master tris {final_tris} exceed maxTris {max_tris}; pruning")
            self._prune_components_to_budget(mesh, max_tris)
        temp_obj.name = f"MASTER_cc0_{asset_id}_{variant}"
        temp_obj.data.name = f"MASTER_cc0_{asset_id}_{variant}"
        temp_obj.hide_render = True
        temp_obj.hide_viewport = True
        return mesh

    # ------------------------------------------------------------------ card shrubs

    def _build_shrub_card_master(
        self, asset_id: str, variant: str | None, height: float, max_tris: int, entry: dict
    ) -> bpy.types.Mesh:
        variant = variant or "green"
        if variant not in SHRUB_CARD_VARIANTS:
            print(f"[cc0:{asset_id}] unknown shrub variant {variant!r}; using 'green'")
            variant = "green"
        card_specs = SHRUB_CARD_VARIANTS[variant]
        card_mats = [_card_spec_to_material(asset_id, variant, spec) for spec in card_specs]
        for cm in card_mats:
            mm.configure_leaf_mask_material(cm, 0.42)
        style = SHRUB_CARD_STYLES.get(asset_id, SHRUB_CARD_STYLES["shrub_01"])
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        mats_list: list[bpy.types.Material] = []
        mat_index: dict = {}

        def slot(cm):
            if cm not in mat_index:
                mat_index[cm] = len(mats_list)
                mats_list.append(cm)
            return mat_index[cm]

        rng = random.Random(style["seed"])
        ci = 0
        for (count, yaw0, w_c, h_c) in style["sets"]:
            for j in range(count):
                cm = card_mats[ci % len(card_mats)]
                # Crossed leaf-spray planes (matches legacy 3-plane shrub cards, 60° spacing for 3 planes).
                _append_card(
                    bm,
                    uv,
                    slot(cm),
                    center=(rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10), -0.02),
                    width=w_c * height / 0.85 * rng.uniform(0.92, 1.08),
                    height=h_c * height / 0.85 * rng.uniform(0.92, 1.08),
                    rot_z=yaw0 + j * (math.pi / count) + rng.uniform(-0.18, 0.18),
                    rot_x=rng.uniform(-0.22, 0.22),
                    rot_y=rng.uniform(-0.12, 0.12),
                    bend=style["bend"],
                    anchor_bottom=True,
                )
                ci += 1
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(f"MASTER_cc0_{asset_id}_{variant}")
        _bind_mesh_materials(bm, mesh, mats_list)
        bm.free()
        normalize_mesh_bottom_center(mesh, target_height=height, matrix=None)
        if mesh_triangle_count(mesh) > max_tris:
            self._prune_components_to_budget(mesh, max_tris)
        temp_obj = bpy.data.objects.new(f"MASTER_cc0_{asset_id}_{variant}", mesh)
        link_object(temp_obj, self.storage_col)
        temp_obj.hide_render = True
        temp_obj.hide_viewport = True
        return mesh

    # ------------------------------------------------------------------ potted_plant_01 hybrid

    def _build_potted_plant_01_hybrid(
        self, asset_id: str, variant: str | None, height: float, max_tris: int, gltf_path: Path, entry: dict
    ) -> bpy.types.Mesh:
        # The raw potted_plant_01 has 106k-tri real-leaf geometry that collapses into
        # dust. Keep its decimated pot + stem and add a crisp card foliage tuft.
        variant = variant or "terracotta"
        yaw_deg = float(entry.get("yawDeg", 0.0))
        r_yaw = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        seed = self._import_gltf(gltf_path)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        dst_mats: list[bpy.types.Material] = []
        dst_idx: dict = {}

        def mat_slot(m):
            if m not in dst_idx:
                dst_idx[m] = len(dst_mats)
                dst_mats.append(m)
            return dst_idx[m]

        keep_mats: set[bpy.types.Material] = set()
        try:
            for obj in seed["objects"]:
                if obj.type != "MESH" or obj.data is None:
                    continue
                if obj.name not in ("potted_plant_01_pot", "potted_plant_01_stem"):
                    continue
                src_bm = bmesh.new()
                src_bm.from_mesh(obj.data)
                src_uv = src_bm.loops.layers.uv.active
                src_bm.transform(r_yaw @ obj.matrix_world)
                src_bm.verts.ensure_lookup_table()
                src_bm.faces.ensure_lookup_table()
                vmap = {v: bm.verts.new(v.co) for v in src_bm.verts}
                src_mats = list(obj.data.materials) if obj.data.materials else []
                for f in src_bm.faces:
                    try:
                        nf = bm.faces.new([vmap[v] for v in f.verts])
                    except ValueError:
                        continue
                    sm = src_mats[f.material_index] if f.material_index < len(src_mats) else None
                    if sm is not None:
                        keep_mats.add(sm)
                        nf.material_index = mat_slot(sm)
                        nf.smooth = f.smooth
                    if src_uv is not None:
                        for ls, ld in zip(f.loops, nf.loops):
                            try:
                                ld[uv].uv = ls[src_uv].uv
                            except Exception:
                                pass
                src_bm.free()
        finally:
            self._cleanup_import(seed, keep_mats)
        if not bm.faces:
            bm.free()
            raise ValueError("no pot/stem geometry retained")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(f"MASTER_cc0_{asset_id}_{variant}")
        _bind_mesh_materials(bm, mesh, dst_mats)
        bm.free()

        # Normalize pot+stem first to full target height (pot ~57% of height in raw model).
        normalize_mesh_bottom_center(mesh, target_height=height, matrix=None)
        temp_obj = bpy.data.objects.new(f"_tmp_master_{asset_id}", mesh)
        self.storage_col.objects.link(temp_obj)
        self._decimate_object(temp_obj, max(240, max_tris - 96))
        for mat in dst_mats:
            # Terracotta ceramic pot override; keep stem botanical green.
            if "stem" in mat.name.lower():
                self._override_material(mat, {"color": (0.18, 0.34, 0.14), "roughness": 0.72, "metallic": 0.0})
            else:
                self._override_material(mat, {"color": (0.50, 0.25, 0.16), "roughness": 0.72, "metallic": 0.0})
            self._prepare_material_images(mat, max_dim=512, bake=True, asset_key=asset_id)

        # Add foliage card tuft around the upper stem.
        card_mats = [_card_spec_to_material(asset_id, variant, spec) for spec in POTTED_PLANT_01_CARDS]
        for cm in card_mats:
            mm.configure_leaf_mask_material(cm, 0.42)
        card_indices = [ensure_mesh_material(mesh, cm) for cm in card_mats]
        bm = bmesh.new()
        bm.from_mesh(mesh)
        uv2 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        rng = random.Random(4101)
        for layer_i, (z_base, radius, w, h, count) in enumerate([
            (height * 0.56, height * 0.10, height * 0.52, height * 0.46, 5),
            (height * 0.70, height * 0.06, height * 0.44, height * 0.40, 4),
        ]):
            for k in range(count):
                ang = (2.0 * math.pi * k) / count + 0.35 * layer_i + rng.uniform(-0.2, 0.2)
                _append_card(
                    bm,
                    uv2,
                    card_indices[(k + layer_i) % len(card_indices)],
                    center=(math.cos(ang) * radius, math.sin(ang) * radius, z_base + rng.uniform(-0.03, 0.03) * height),
                    width=w * rng.uniform(0.9, 1.1),
                    height=h * rng.uniform(0.9, 1.1),
                    rot_z=ang + math.pi * 0.5,
                    rot_x=0.38 + rng.uniform(-0.2, 0.2),
                    rot_y=rng.uniform(-0.2, 0.2),
                    bend=0.20,
                    anchor_bottom=False,
                )
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        normalize_mesh_bottom_center(mesh, target_height=height, matrix=None)
        if mesh_triangle_count(mesh) > max_tris:
            self._prune_components_to_budget(mesh, max_tris)
        temp_obj.name = f"MASTER_cc0_{asset_id}_{variant}"
        temp_obj.data.name = f"MASTER_cc0_{asset_id}_{variant}"
        temp_obj.hide_render = True
        temp_obj.hide_viewport = True
        return mesh

    # ------------------------------------------------------------------ generic imported CC0 master

    def _build_imported_master(
        self,
        asset_id: str,
        variant: str | None,
        height: float,
        max_tris: int,
        gltf_path: Path,
        entry: dict,
        mats_override: dict | None = None,
    ) -> bpy.types.Mesh:
        yaw_deg = float(entry.get("yawDeg", 0.0))
        r_yaw = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        raw_count_holder = {"tris": 0}
        mesh, dst_mats, keep_mats = self._import_and_merge(
            gltf_path,
            matrix_fn=lambda o: r_yaw @ o.matrix_world,
            select_fn=lambda objs: _select_objects_for_asset(asset_id, variant, objs),
            right_fn=None,
            triangle_holder=raw_count_holder,
            label=f"cc0:{asset_id}",
        )
        raw_tris = raw_count_holder["tris"]

        temp_obj = bpy.data.objects.new(f"_tmp_master_{asset_id}_{variant or 'default'}", mesh)
        self.storage_col.objects.link(temp_obj)

        # Decimate once on the master if the source mesh exceeds the tri ceiling.
        if mesh_triangle_count(mesh) > max_tris * 1.02:
            got = self._decimate_object(temp_obj, max_tris)
            if got > max_tris * 1.05:
                # Component floor reached (e.g. boulder_01 pebble scatter): prune smallest parts.
                got = self._prune_components_to_budget(mesh, max_tris)
                if got > max_tris * 1.05:
                    self._decimate_object(temp_obj, max_tris)

        # Photo-grounded material variants + texture budget processing.
        family = entry.get("family", "prop")
        max_dim = 1024 if family == "tree" else 512
        for mat in list(mesh.materials):
            if mat is None:
                continue
            self._apply_variant_rules(mat, asset_id, variant)
            if entry.get("alpha") == "leaf_mask":
                mm.configure_leaf_mask_material(mat, 0.42)
            self._prepare_material_images(mat, max_dim=max_dim, bake=True, asset_key=asset_id)

        normalize_mesh_bottom_center(mesh, target_height=height, matrix=None)
        final_tris = mesh_triangle_count(mesh)
        if final_tris > max_tris:
            print(f"[cc0:{asset_id}] note: final master tris {final_tris} exceeds ceiling {max_tris}")
        temp_obj.name = f"MASTER_cc0_{asset_id}_{variant or 'default'}"
        temp_obj.data.name = f"MASTER_cc0_{asset_id}_{variant or 'default'}"
        temp_obj.hide_render = True
        temp_obj.hide_viewport = True
        return mesh

    def _apply_variant_rules(self, mat: bpy.types.Material, asset_id: str, variant: str | None) -> None:
        if not variant:
            return
        base_variant, _node_var = _split_variant(asset_id, variant)
        rules = MATERIAL_VARIANTS.get(asset_id, {}).get(base_variant)
        if not rules:
            return
        lname = mat.name.lower()
        for needle, spec in rules:
            if needle is None or needle.lower() in lname:
                self._override_material(mat, spec)
                return

    def _override_material(self, mat: bpy.types.Material, spec: dict) -> None:
        if mat.node_tree is None:
            mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            return
        links = mat.node_tree.links

        def set_input(name: str, value) -> None:
            inp = bsdf.inputs.get(name)
            if inp is None:
                return
            for l in list(inp.links):
                links.remove(l)
            inp.default_value = value

        if "color" in spec:
            c = spec["color"]
            set_input("Base Color", (float(c[0]), float(c[1]), float(c[2]), 1.0))
        if "roughness" in spec:
            set_input("Roughness", float(spec["roughness"]))
        if "metallic" in spec:
            set_input("Metallic", float(spec["metallic"]))
        if "emission" in spec:
            e = spec["emission"]
            set_input("Emission Color", (float(e[0]), float(e[1]), float(e[2]), 1.0))
            set_input("Emission Strength", float(spec.get("emission_strength", 1.0)))

    def _prepare_material_images(self, mat: bpy.types.Material, max_dim: int, bake: bool, asset_key: str) -> None:
        """Downscale / color-space-preserve textures so WEBP bundle sizes stay inside budget."""
        if mat is None or mat.node_tree is None:
            return
        for node in mat.node_tree.nodes:
            if node.type != "TEX_IMAGE" or node.image is None:
                continue
            img = node.image
            # Skip image nodes that are no longer wired to anything (e.g. flattened base colors).
            if not any(out.is_linked for out in node.outputs):
                continue
            if bake and img.filepath:
                try:
                    abs_src = Path(bpy.path.abspath(img.filepath))
                    if abs_src.is_file() and abs_src.stat().st_size > 0:
                        cs = img.colorspace_settings.name
                        key = f"{asset_key}_{abs_src.parent.name}_{abs_src.stem}"
                        baked = mm.bake_tinted_texture_file(str(abs_src), (0.0, 0.0, 0.0), 0.0, max_dim, key)
                        # Route A P4S2 Revise: deterministic local cleanup on _masters_tex 512px copies only
                        # (never mutates locked .cache/campus/<asset>/1k/<sha>/ source files).
                        if asset_key in ("korean_fire_extinguisher_01", "standing_chalkboard_01"):
                            cleaned = _clean_stage2_baked_texture(asset_key, abs_src.stem, Path(baked), cs == "Non-Color")
                            if cleaned is not None:
                                baked = cleaned
                        if Path(baked).resolve() != abs_src.resolve():
                            new_img = bpy.data.images.load(str(baked), check_existing=True)
                            if cs == "Non-Color":
                                new_img.colorspace_settings.name = "Non-Color"
                            node.image = new_img
                        continue
                except Exception as exc:
                    print(f"[_prepare_material_images] WARN {asset_key}: {exc}")
            mm.shrink_image_datablock(img, max_dim)

    def _import_and_merge(
        self,
        gltf_path: Path,
        matrix_fn,
        select_fn,
        right_fn,
        triangle_holder: dict,
        label: str,
    ):
        seed = self._import_gltf(gltf_path)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        dst_mats: list[bpy.types.Material] = []
        dst_idx: dict = {}

        def mat_slot(m):
            if m not in dst_idx:
                dst_idx[m] = len(dst_mats)
                dst_mats.append(m)
            return dst_idx[m]

        keep_mats: set[bpy.types.Material] = set()
        tris = 0
        try:
            selected = select_fn(seed["objects"])
            if not selected:
                selected = [o for o in seed["objects"] if o.type == "MESH"]
            for obj in selected:
                if obj.type != "MESH" or obj.data is None or len(obj.data.polygons) == 0:
                    continue
                src_bm = bmesh.new()
                src_bm.from_mesh(obj.data)
                src_uv = src_bm.loops.layers.uv.active
                src_mats = list(obj.data.materials) if obj.data.materials else []
                if right_fn is not None:
                    kill = []
                    for f in src_bm.faces:
                        mname = src_mats[f.material_index].name if f.material_index < len(src_mats) else ""
                        if not right_fn(mname):
                            kill.append(f)
                    if kill:
                        bmesh.ops.delete(src_bm, geom=kill, context="FACES")
                    loose = [v for v in src_bm.verts if not v.link_faces]
                    if loose:
                        bmesh.ops.delete(src_bm, geom=loose, context="VERTS")
                if not src_bm.faces:
                    src_bm.free()
                    continue
                xform = matrix_fn(obj)
                det = xform.to_3x3().determinant()
                src_bm.transform(xform)
                if det < 0.0:
                    bmesh.ops.reverse_faces(src_bm, faces=list(src_bm.faces))
                src_bm.verts.ensure_lookup_table()
                src_bm.faces.ensure_lookup_table()
                for v in src_bm.verts:
                    if not (math.isfinite(v.co.x) and math.isfinite(v.co.y) and math.isfinite(v.co.z)):
                        src_bm.free()
                        raise ValueError(f"{label}: non-finite vertex coordinate")
                vmap = {v: bm.verts.new(v.co) for v in src_bm.verts}
                for f in src_bm.faces:
                    try:
                        nf = bm.faces.new([vmap[v] for v in f.verts])
                    except ValueError:
                        continue
                    sm = src_mats[f.material_index] if f.material_index < len(src_mats) else None
                    if sm is not None:
                        keep_mats.add(sm)
                        nf.material_index = mat_slot(sm)
                        nf.smooth = f.smooth
                    if src_uv is not None:
                        for ls, ld in zip(f.loops, nf.loops):
                            try:
                                ld[uv].uv = ls[src_uv].uv
                            except Exception:
                                pass
                    tris += max(0, len(f.verts) - 2)
                src_bm.free()
        finally:
            self._cleanup_import(seed, keep_mats)
        if not bm.faces:
            bm.free()
            raise ValueError(f"{label}: no geometry selected")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(f"MASTER_cc0_{label.replace(':', '_')}")
        _bind_mesh_materials(bm, mesh, dst_mats)
        bm.free()
        triangle_holder["tris"] = tris
        return mesh, dst_mats, keep_mats

    # ------------------------------------------------------------------ import / cleanup helpers

    def _import_gltf(self, gltf_path: Path) -> dict:
        before = {
            "objects": set(bpy.data.objects),
            "collections": set(bpy.data.collections),
            "meshes": set(bpy.data.meshes),
            "materials": set(bpy.data.materials),
            "images": set(bpy.data.images),
            "armatures": set(bpy.data.armatures),
            "actions": set(bpy.data.actions),
        }
        bpy.ops.import_scene.gltf(filepath=str(gltf_path), import_pack_images=False, merge_vertices=False)
        return {
            "before": before,
            "objects": [o for o in bpy.data.objects if o not in before["objects"]],
            "collections": [c for c in bpy.data.collections if c not in before["collections"]],
            "meshes": [m for m in bpy.data.meshes if m not in before["meshes"]],
            "materials": [m for m in bpy.data.materials if m not in before["materials"]],
            "images": [i for i in bpy.data.images if i not in before["images"]],
            "armatures": [a for a in bpy.data.armatures if a not in before["armatures"]],
            "actions": [a for a in bpy.data.actions if a not in before["actions"]],
        }

    def _cleanup_import(self, seed: dict, keep_mats: set) -> None:
        for o in seed["objects"]:
            try:
                if o.name in bpy.data.objects:
                    bpy.data.objects.remove(o, do_unlink=True)
            except Exception:
                pass
        for c in seed["collections"]:
            try:
                if c.name in bpy.data.collections:
                    bpy.data.collections.remove(c)
            except Exception:
                pass
        for m in seed["meshes"]:
            try:
                if m.users == 0:
                    bpy.data.meshes.remove(m)
            except Exception:
                pass
        for a in seed["armatures"]:
            try:
                if a.users == 0:
                    bpy.data.armatures.remove(a)
            except Exception:
                pass
        for a in seed["actions"]:
            try:
                if a.users == 0:
                    bpy.data.actions.remove(a)
            except Exception:
                pass
        for mat in seed["materials"]:
            try:
                if mat not in keep_mats and mat.users == 0:
                    bpy.data.materials.remove(mat)
            except Exception:
                pass
        for img in seed["images"]:
            try:
                if img.users == 0:
                    bpy.data.images.remove(img)
            except Exception:
                pass

    def _decimate_object(self, obj: bpy.types.Object, target_tris: int) -> int:
        cur = mesh_triangle_count(obj.data)
        if cur <= target_tris:
            return cur
        ratio = max(1e-5, float(target_tris) / float(cur))
        mod = obj.modifiers.new("V2Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        try:
            with bpy.context.temp_override(
                object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]
            ):
                bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            bpy.ops.object.select_all(action="DESELECT")
            obj.hide_viewport = False
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=mod.name)
        try:
            obj.select_set(False)
        except Exception:
            pass
        return mesh_triangle_count(obj.data)

    def _prune_components_to_budget(self, mesh: bpy.types.Mesh, max_tris: int) -> int:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.verts.ensure_lookup_table()
        seen: set[int] = set()
        comps: list[tuple[float, int, list]] = []
        for f in bm.faces:
            if f.index in seen:
                continue
            stack = [f]
            seen.add(f.index)
            comp = []
            area = 0.0
            tris = 0
            while stack:
                cur = stack.pop()
                comp.append(cur)
                area += cur.calc_area()
                tris += max(0, len(cur.verts) - 2)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf.index not in seen:
                            seen.add(nf.index)
                            stack.append(nf)
            comps.append((area, tris, comp))
        comps.sort(key=lambda t: t[0], reverse=True)
        keep_tris = 0
        del_faces = []
        for area, tris, comp in comps:
            if keep_tris == 0 or keep_tris + tris <= max_tris:
                keep_tris += tris
            else:
                del_faces.extend(comp)
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context="FACES")
            loose = [v for v in bm.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm, geom=loose, context="VERTS")
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
            mesh.update()
        bm.free()
        return mesh_triangle_count(mesh)

    # ------------------------------------------------------------------ reporting

    def summary_lines(self) -> list[str]:
        lines = []
        for k in sorted(self.stats["placed"].keys()):
            lines.append(f"  placed {k}: {self.stats['placed'][k]}")
        if self.stats["missing_cc0"]:
            lines.append("  missing cc0: " + ", ".join(self.stats["missing_cc0"]))
        if self.custom_errors:
            lines.append("  custom errors: " + " | ".join(self.custom_errors))
        return lines
