"""Pure-Python audit of the 8 split V2 GLB packages (no Blender required).

Usage:
    python blender/scripts/verify_exports.py
    python blender/scripts/verify_exports.py --json .cache/campus/export_audit.json

Checks
------
* All 8 GLB files exist, parse as valid glTF 2.0 binary containers, and contain
  zero external buffer/image URIs.
* ``campus_exterior.glb`` has zero ``INTERIOR_*`` nodes, contains exactly one
  ``SPAWN_MAIN`` matching ``data/campus-layout.json`` ``meta.spawn.positionBlender``
  after the glTF Y-up conversion ``(x, y, z) -> (x, z, -y)`` within 2 cm, and has
  exported MASK leaf materials (double-sided cutout).
* Each ``interiors/<id>.glb`` contains an ``INTERIOR_*_GROUND`` mesh and zero
  exterior buildings/trees/props/SPAWN_MAIN/master templates.
* Counts unique vs expanded triangles (``EXT_mesh_gpu_instancing`` accessors
  included; plain nodes x1), verifies real shared-mesh reuse/instancing, and
  enforces hard budgets: total expanded tris <= 1,500,000,
  exterior <= 32 MiB, each interior <= 8 MiB.

Exits non-zero on any violation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "assets" / "models"
INTERIORS_DIR = MODELS_DIR / "interiors"
LAYOUT_PATH = ROOT / "data" / "campus-layout.json"

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]
EXTERIOR_FILE = MODELS_DIR / "campus_exterior.glb"

MAX_TOTAL_EXPANDED_TRIS = 1_500_000
TARGET_TOTAL_EXPANDED_TRIS = 1_280_000
MAX_EXTERIOR_BYTES = 32 * 1024 * 1024
MAX_INTERIOR_BYTES = 8 * 1024 * 1024
SPAWN_TOLERANCE_M = 0.02

# Stage 2 Module 1 (teaching facades) audit budgets (docs/V2_STAGE2_MODULE1_PLAN.md).
MODULE1_BASELINE_EXTERIOR_EXPANDED_TRIS = 459_343
MODULE1_MAX_DELTA_EXPANDED_TRIS = 342_600          # exported + runtime baked replication cap
MODULE1_EXPORTED_DELTA_TARGET_TRIS = 330_600       # exported-only target
MODULE1_MAX_EXTERIOR_BYTES = 24 * 1024 * 1024      # 25,165,824 B (stop-merge limit)
MODULE1_BIDS = ("B2_TEACHING", "B3_TEACHING", "B4_TEACHING", "B5_TEACHING", "B6_SOUTH_MAIN")
MODULE1_WING_BIDS = ("B2_TEACHING", "B3_TEACHING", "B4_TEACHING", "B5_TEACHING")

# Stage 2 Module 2 (main gate & reflecting pool) audit budgets (docs/V2_STAGE2_MODULE2_PLAN.md).
MODULE2_BASELINE_EXTERIOR_EXPANDED_TRIS = 693_627
MODULE2_MAX_DELTA_EXPANDED_TRIS = 85_000
MODULE2_MAX_EXTERIOR_EXPANDED_TRIS = 778_627
MODULE2_MAX_EXTERIOR_BYTES = 16 * 1024 * 1024     # 16,777,216 B
MODULE2_MAX_TOTAL_EXPANDED_TRIS = 835_420
# Seven interior packs verified SHA-256 baseline (Round 2 W2-B Cycles RGB GI lightmaps baked).
MODULE2_INTERIOR_SHA256 = {
    "auditorium": "b120869f42b36c9b0b6cb3c2891d07572c82dceb7fc68a39c14e442061056684",
    "canteen": "afad5e3c92fc66edd530cf201b2ca40974ff8fa7299c948b810a9607a2fd754e",
    "gym": "14d2bfd49f94435abb896498446f73757e38a76e89115dcfb0e924f8f734303b",
    "dorm": "2c39570dd22e3dca5d7fa6320c6b8ce6820e43ffec1665b06a2ae06c15c95b4e",
    "art_studio": "a94cde8d9ae410b300f3d088bb6d1531d471d8baa22bf1b60984dcb1edfcced1",
    "classroom": "0e85e8badec6a6305f7871fc4190c78192d458035bd2293574228cc51b85d157",
    "office": "be0f8e8d231ad2bca15bd7719b80d201e3d872376adfb3835386a7f169081f43",
}
MODULE2_PREFIXES = (
    "COLLIDE_GATE_", "COLLIDE_POND_", "COLLIDE_PROXY_GATE_",
    "GROUND_POND_", "INST_ARCH_GATE_", "INST_ARCH_POND_",
    "DECOR_GATE_", "DECOR_POND_", "DECOR_MOTTO_TEXT",
)


def is_module2_arch(name: str) -> bool:
    return name.startswith("INST_ARCH_GATE_") or name.startswith("INST_ARCH_POND_")


# Stage 2 Module 3 (back gate, east pergola corridor & exhibition spine) audit budgets.
MODULE3_BASELINE_EXTERIOR_EXPANDED_TRIS = 722_235
MODULE3_MAX_DELTA_EXPANDED_TRIS = 65_000
MODULE3_MAX_EXTERIOR_EXPANDED_TRIS = 787_235
MODULE3_MAX_EXTERIOR_BYTES = int(16.5 * 1024 * 1024)  # 17,301,504 B
MODULE3_MAX_TOTAL_EXPANDED_TRIS = 844_028

# Stage 2 Module 4 (deer garden pavilion, gull-wing rostrum canopy, bleachers & flagpole dais) budgets.
MODULE4_BASELINE_EXTERIOR_EXPANDED_TRIS = 739_611
MODULE4_MAX_DELTA_EXPANDED_TRIS = 70_000
MODULE4_MAX_EXTERIOR_EXPANDED_TRIS = 809_611
MODULE4_MAX_EXTERIOR_BYTES = 18 * 1024 * 1024         # 18,874,368 B
MODULE4_MAX_TOTAL_EXPANDED_TRIS = 866_404
MODULE4_MAX_IMAGES = 111

# Route A Phase 3 (stairwells, Meixihu skyline, continuous hills & hero camphors) budgets.
PHASE3_BASELINE_EXTERIOR_EXPANDED_TRIS = 799_597
PHASE3_MAX_DELTA_EXPANDED_TRIS = 300_403
PHASE3_MAX_EXTERIOR_EXPANDED_TRIS = 1_100_000
PHASE3_MAX_EXTERIOR_BYTES = 23 * 1024 * 1024       # raw pre-lightmap cap (+ lightmap_payload <= 24.5 MiB)
PHASE3_MAX_TOTAL_EXPANDED_TRIS = 1_200_000         # well below V2 hard ceiling 1,500,000
PHASE3_MAX_IMAGES = 120                            # historical Phase 3 baseline cap

# Route A Phase 4 Stage 2 (8 CC0 PBR sets, 5 CC0 models, recycling_bin_pair, KHR_texture_transform) budgets.
PHASE4_STAGE2_BASELINE_EXTERIOR_EXPANDED_TRIS = 846_934
PHASE4_STAGE2_MAX_EXTERIOR_EXPANDED_TRIS = 1_050_000
PHASE4_STAGE2_MAX_TOTAL_EXPANDED_TRIS = 1_200_000
PHASE4_STAGE2_MAX_EXTERIOR_BYTES = 25 * 1024 * 1024
PHASE4_STAGE2_MAX_IMAGES = 162
PHASE4_STAGE2_NEW_CC0_ASSETS = (
    "fern_02",
    "calathea_orbifolia_01",
    "korean_fire_extinguisher_01",
    "outdoor_table_chair_set_01",
    "standing_chalkboard_01",
)
PHASE4_STAGE2_DETAIL_UV_SCALES = {
    "mat_track_red": (64.0, 64.0),
    "mat_court_blue": (32.0, 56.0),
    "mat_turf_pitch": (56.0, 84.0),
}

# Round 2 Wave 1-B (docs/V3_ROUND2_PRECISION_PLAN.md §1.1 / §4.2 item 4): all four
# open-corridor teaching wings (2#..5# = B5/B4/B3/B2_TEACHING) replace the legacy Phase 3
# stair template with rebuilt dual dogleg stairwells (2 wells x 4 storey intervals = 8
# dogleg groups each). 1# B6_SOUTH_MAIN keeps its real curtain bays / entrances / dogleg
# template but drops to 4 usable storeys: 5 wells (west portal + 2 north + 2 south facade)
# x 3 storey intervals = 15 dogleg groups. Total campus dogleg groups = 4*8 + 15 = 47.
R2_TEACHING_BIDS = ("B2_TEACHING", "B3_TEACHING", "B4_TEACHING", "B5_TEACHING")
R2_PROTOTYPE_BIDS = R2_TEACHING_BIDS  # backward-compatible alias (W1-A prototype name)
R2_FLIGHT_KINDS = ("A_L", "A_R", "B_L", "B_R")
R2_FLIGHT_INSTANCES_PER_NODE = 4      # 4 half-flights/well x 4 nodes -> 16 half-flights = 8 dogleg sets
R2_DOGLEG_SETS = 8
R2_NORTH_WIN_INSTANCES = 8            # 8 north 3-pane windows (one per floor-interval well)
R2_PENTHOUSE_INSTANCES = 2            # two shaft penthouses (west + east)
R2_LEGACY_ZERO_TOKENS = (
    "STAIR_1F_ENTRANCE",
    "VESTIBULE_DOOR",
    "STAIR_CURTAIN_BAY",
    "STAIR_HALF_SLIT_WIN",
)
R2_GROUND_PROBE_SUFFIXES = ("HALL", "RAMP_W", "RAMP_E", "STEPS", "STAIR_W", "STAIR_E")
# 1# 麓山楼 keeps real curtain bays but is now a 4-storey building (no x5 curtain variant).
B6_SOUTH_MAIN_BID = "B6_SOUTH_MAIN"
B6_DOGLEG_INSTANCES = 15              # 5 wells x 3 storey intervals
B6_CURTAIN_BAY_INSTANCES = 5          # 1 west portal + 2 north + 2 south facade wells
R2_TOTAL_DOGLEG_GROUPS = 47           # 4 teaching wings x 8 + B6 15
R2_MIN_TOTAL_DOGLEG_GROUPS = 36       # historical Phase 3 floor
# Round 2 Wave 1-B new exterior structures (Contract §1.2-§1.4) that must be present as
# plain (non-instanced, world-baked) collision/probe meshes in campus_exterior.glb.
R2_W1B_STRUCTURE_NODES = (
    "GROUND_BRIDGE_EAST",           # 2F continuous east bridge walkable top (X72.5..76.7, Y-54..64.5)
    "COLLIDE_PROXY_BRIDGE_GUARD",   # continuous 1.15 m bridge side glass-railing fall guard
    "COLLIDE_ANNEX_B2",             # 5# east annex solid red-brick block (X80..96, Y45..53)
    "GROUND_NW_TERRACE",            # 7# elevated terrace top (Z=2.725, X-90.5..-13.5, Y63.05..90.75)
    "GROUND_NW_STEPS",              # 7# 12-step wide grand stairs (X-75..-65, Y59.33..63.05)
    "GROUND_NW_STAIR_E",            # 7# east-edge return stair (X-17..-13.5, Y71..78)
    "GROUND_NW_STAIR_GYM",          # 7# gym inclined stair (X-69.5..-53.5 -> top landing)
    "GROUND_E_HALL_STEPS",          # 8# west door 2 stone steps + recessed threshold landing
)


def is_phase3_stair(name: str) -> bool:
    return name.startswith("INST_ARCH_STAIR_")
MODULE4_PREFIXES = (
    "GROUND_DEER_", "COLLIDE_PAVILION_", "COLLIDE_PROXY_PAVILION_",
    "DECOR_PAVILION_", "DECOR_DEER_", "INST_ARCH_PAVILION_",
    "COLLIDE_ROSTRUM_", "COLLIDE_PROXY_ROSTRUM_", "GROUND_ROSTRUM_",
    "DECOR_ROSTRUM_", "INST_ARCH_ROSTRUM_",
    "GROUND_FLAG_", "DECOR_FLAG_", "COLLIDE_PROXY_FLAG_",
)


def lightmap_payload(doc: dict) -> tuple[int, int]:
    """Credit only embedded AO images referenced by UV2 and their UV data."""
    images = doc.get("images", [])
    linked, uv = set(), set()
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            if "material" not in prim:
                continue
            ao = doc["materials"][prim["material"]].get("occlusionTexture", {})
            if ao.get("texCoord") != 1 or "TEXCOORD_1" not in prim["attributes"]:
                continue
            tex = doc["textures"][ao["index"]]
            source = tex.get("extensions", {}).get("EXT_texture_webp", {}).get("source")
            if source is None or images[source].get("name") not in {"campus_ground_ao", "sample_arch_ao"}:
                continue
            linked.add(source)
            uv.add(prim["attributes"]["TEXCOORD_1"])
    if {images[i]["name"] for i in linked} != {"campus_ground_ao", "sample_arch_ao"}:
        return 0, 0
    size = sum(doc["bufferViews"][images[i]["bufferView"]]["byteLength"] for i in linked)
    size += sum(doc["accessors"][i]["count"] * (4 if doc["accessors"][i]["componentType"] == 5123 else 8) for i in uv)
    return min(size, 1536 * 1024), 2


def is_module4_arch(name: str) -> bool:
    return name.startswith("INST_ARCH_PAVILION_") or name.startswith("INST_ARCH_ROSTRUM_")
MODULE3_PREFIXES = (
    "COLLIDE_BGATE_", "COLLIDE_BACK_", "COLLIDE_PROXY_BGATE_",
    "COLLIDE_PERGOLA_", "COLLIDE_PROXY_CORRIDOR_",
    "GROUND_BGATE_", "GROUND_BACK_WALK",
    "INST_ARCH_BGATE_", "INST_ARCH_PERGOLA_", "INST_ARCH_EASEL_",
    "DECOR_BGATE_", "DECOR_BACK_GATE_CANOPY", "DECOR_BACK_BOULDER_TEXT",
    "DECOR_PERGOLA_ROOF", "DECOR_CORRIDOR_",
)


def is_module3_arch(name: str) -> bool:
    return (
        name.startswith("INST_ARCH_BGATE_")
        or name.startswith("INST_ARCH_PERGOLA_")
        or name.startswith("INST_ARCH_EASEL_")
    )

INTERIOR_FORBIDDEN_PREFIXES = (
    "GROUND_",
    "COLLIDE_",
    "WATER_",
    "SPAWN_MAIN",
    "DECOR_SKYLINE",
    "DECOR_CAMPUS",
    "DECOR_PERGOLA",
    "INST_TREES",
)
INTERIOR_FORBIDDEN_TOKENS = (
    "tree_small_02",
    "jacaranda_tree",
    "island_tree_01",
    "island_tree_02",
    "fir_tree_01",
    "shrub_01",
    "shrub_02",
    "shrub_03",
    "modular_street_seating",
    "street_lamp_double",
    "street_lamp_bollard",
    "street_lamp_pathway",
    "bicycle",
    "confucius",
    "rockery",
    "exterior_aircon_unit",
    "fire_hydrant",
    "security_camera_01",
)

GROUND_RE = re.compile(r"^INTERIOR_[A-Z]+_GROUND$")

# Per-room expectations: (ground mesh node name, required furnishing node-name tokens)
EXPECTED_INTERIORS: dict[str, tuple[str, tuple[str, ...]]] = {
    "auditorium": ("INTERIOR_AUD_GROUND", ("DECOR_PIANO_STAGE",)),
    "canteen": ("INTERIOR_CANTEEN_GROUND", ()),
    "gym": ("INTERIOR_GYM_GROUND", ()),
    "dorm": ("INTERIOR_DORM_GROUND", ()),
    "art_studio": ("INTERIOR_ART_GROUND", ("wooden_stool_01",)),
    "classroom": (
        "INTERIOR_CLASS_GROUND",
        ("SchoolDesk_01", "SchoolChair_01", "book_encyclopedia_set_01", "wall_clock"),
    ),
    "office": (
        "INTERIOR_OFFICE_GROUND",
        ("modern_arm_chair_01", "chinese_tea_table", "tea_set_01", "modern_coffee_table_01", "pachira_aquatica_01"),
    ),
}


class GltfAuditError(RuntimeError):
    pass


def parse_glb(path: Path) -> tuple[dict, int, list[str], bytes]:
    errors: list[str] = []
    data = path.read_bytes()
    if len(data) < 20:
        raise GltfAuditError("file too small to be a GLB")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise GltfAuditError("bad GLB magic")
    if version != 2:
        raise GltfAuditError(f"unsupported GLB version {version}")
    if length != len(data):
        raise GltfAuditError(f"GLB header length {length} != file size {len(data)}")
    off = 12
    doc = None
    bin_len = 0
    bin_data = b""
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        off += 8
        if off + clen > len(data):
            raise GltfAuditError("chunk length overruns file")
        chunk = data[off:off + clen]
        off += clen
        if ctype == 0x4E4F534A:  # JSON
            doc = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:  # BIN
            bin_len = len(chunk)
            bin_data = chunk
    if doc is None:
        raise GltfAuditError("missing JSON chunk")
    asset = doc.get("asset") or {}
    if not str(asset.get("version", "")).startswith("2"):
        errors.append(f"asset.version is not 2.x: {asset.get('version')!r}")
    buffers = doc.get("buffers") or []
    if not buffers:
        errors.append("no buffers")
    for i, buf in enumerate(buffers):
        uri = buf.get("uri")
        if uri is not None and not str(uri).startswith("data:"):
            errors.append(f"external buffer URI in buffers[{i}]: {uri!r}")
        if uri is None and bin_len <= 0:
            errors.append("GLB buffer has no BIN chunk")
    for i, img in enumerate(doc.get("images") or []):
        uri = img.get("uri")
        if uri is not None and not str(uri).startswith("data:"):
            errors.append(f"external image URI in images[{i}]: {uri!r}")
    return doc, len(data), errors, bin_data


def mesh_triangle_count(doc: dict, mesh: dict) -> int:
    accessors = doc.get("accessors") or []
    total = 0
    for prim in mesh.get("primitives") or []:
        mode = prim.get("mode", 4)
        if mode != 4:
            # Non-triangle topology: count accessor elements conservatively (strips/fans).
            attrs = prim.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            cnt = accessors[pos_idx].get("count", 0) if pos_idx is not None and pos_idx < len(accessors) else 0
            if mode in (5, 6):
                total += max(0, cnt - 2)
            continue
        if "indices" in prim:
            idx = prim["indices"]
            if idx is None or idx >= len(accessors):
                raise GltfAuditError("primitive indices accessor out of range")
            total += int(accessors[idx].get("count", 0)) // 3
        else:
            pos_idx = (prim.get("attributes") or {}).get("POSITION")
            if pos_idx is None or pos_idx >= len(accessors):
                raise GltfAuditError("primitive missing POSITION accessor")
            total += int(accessors[pos_idx].get("count", 0)) // 3
    return total


def prim_material_names(mesh: dict, doc: dict) -> list[str]:
    mats = doc.get("materials") or []
    out: list[str] = []
    for prim in mesh.get("primitives") or []:
        mi = prim.get("material")
        if mi is not None and 0 <= mi < len(mats):
            out.append(str(mats[mi].get("name") or f"material_{mi}"))
    return sorted(set(out))


def audit_module1_exterior(doc: dict, records: list[dict], nbytes: int, expanded_tris: int) -> tuple[dict, list[str]]:
    """Stage 2 Module 1 stats: INST_ARCH instancing, COLLIDE/GROUND shells, budgets, legacy ban."""
    errs: list[str] = []
    nodes = doc.get("nodes") or []
    mats = doc.get("materials") or []
    images = doc.get("images") or []

    inst_arch = [r for r in records if r["name"].startswith("INST_ARCH_") and not is_module2_arch(r["name"]) and not is_module3_arch(r["name"]) and not is_module4_arch(r["name"])]
    collide_vis = [r for r in records if re.match(r"^COLLIDE_B[2-6]_", r["name"]) and not r["name"].startswith("COLLIDE_PROXY_")]
    collide_proxy = [r for r in records if r["name"].startswith("COLLIDE_PROXY_B")]
    ground_hall = [r for r in records if re.match(r"^GROUND_B[2-6]_[A-Z_]+_HALL$", r["name"])]
    decor_m1 = [r for r in records if re.match(r"^DECOR_B[2-6]_", r["name"])]
    legacy_gallery_nodes = [r["name"] for r in records if "corridor_gallery" in r["name"].lower()]
    legacy_gallery_mats = [str(m.get("name") or "") for m in mats if "corridor_gallery" in str(m.get("name") or "").lower()]
    legacy_gallery_imgs = [str(i.get("name") or "") for i in images if "corridor_gallery" in str(i.get("name") or "").lower()]

    # GPU instancing must never be applied to collision or probe meshes.
    for r in records:
        if r["ext"] and (r["name"].startswith("COLLIDE_") or r["name"].startswith("GROUND_")):
            errs.append(f"collision/probe mesh must not be GPU-instanced: {r['name']}")

    # Required Module 1 object naming contract per building.
    names = {r["name"] for r in records}
    for bid in MODULE1_BIDS:
        for suffix in ("SHELL", "PORTAL", "PIERS", "DECK"):
            req = f"COLLIDE_{bid}_{suffix}"
            if req not in names:
                errs.append(f"module1 missing {req}")
        if f"COLLIDE_PROXY_{bid}_INFILL" not in names:
            errs.append(f"module1 missing COLLIDE_PROXY_{bid}_INFILL")
        if f"DECOR_{bid}_SIGN" not in names:
            errs.append(f"module1 missing DECOR_{bid}_SIGN")
    for bid in MODULE1_WING_BIDS:
        if f"GROUND_{bid}_HALL" not in names:
            errs.append(f"module1 missing GROUND_{bid}_HALL")
        if f"COLLIDE_PROXY_{bid}_LOBBY" in names:
            errs.append(f"unexpected COLLIDE_PROXY_{bid}_LOBBY on wing {bid}")
    if "COLLIDE_PROXY_B6_SOUTH_MAIN_LOBBY" not in names:
        errs.append("module1 missing COLLIDE_PROXY_B6_SOUTH_MAIN_LOBBY")
    if "DECOR_B6_SOUTH_MAIN_CANOPY" not in names:
        errs.append("module1 missing DECOR_B6_SOUTH_MAIN_CANOPY")

    if legacy_gallery_nodes or legacy_gallery_mats or legacy_gallery_imgs:
        errs.append(
            f"legacy corridor_gallery leaked: nodes={legacy_gallery_nodes[:4]} mats={legacy_gallery_mats[:4]} imgs={legacy_gallery_imgs[:4]}"
        )

    def bucket(pred) -> dict:
        rs = [r for r in inst_arch if pred(r["name"])]
        return {
            "nodes": len(rs),
            "instances": sum(r["count"] for r in rs),
            "expanded_tris": sum(r["expanded_tris"] for r in rs),
            "ext_batches": sum(1 for r in rs if r["ext"]),
        }

    def classify_arch(n: str) -> str:
        # Mutually-exclusive classification of INST_ARCH_* module nodes.
        if "_WIN_GALLERY_" in n:
            return "gallery_windows"
        if "_CLASS_WIN_" in n:
            return "class_windows_1f"
        if "_WIN_" in n:
            return "facade_windows"
        if "_CORRIDOR_BAY_" in n:
            return "corridor_bay_upper"
        if "_CORRIDOR_RAIL_" in n:
            return "corridor_railings"
        if "_CORRIDOR_PIER_" in n:
            return "corridor_pier_trim"
        if "_CORRIDOR_DOOR_UPPER_" in n:
            return "corridor_doors_upper"
        if "_CORRIDOR_DOOR_1F_" in n:
            return "corridor_doors_1f"
        if "_CORRIDOR_DESK_" in n or "_CORRIDOR_PLANTER_" in n:
            return "corridor_furniture_planters"
        if "_SOFFIT_" in n:
            return "corridor_soffit_lighting"
        if "_BALCONY_" in n:
            return "balcony_glass_clamps_rails"
        if "_PORTAL_" in n:
            return "portal_liners_slits_rafters"
        if any(tok in n for tok in ("_PARAPET_", "_AC_WALL_", "_AC_LOUVER_", "_DOWNSPOUT")):
            return "roof_coping_ac_downspouts"
        if any(tok in n for tok in ("_B6_CURTAIN_GRID_", "_B6_FLUTED_CHEEK_", "_B6_SOUTH_DOOR_", "_LOBBY_", "_CANOPY_DOWNLIGHT_", "_AC_CANOPY_UNIT_", "_ROOF_LOUVER_BLADE_")):
            return "b6_curtain_fluted_canopy_lobby"
        return "misc_fittings"

    by_mesh: dict[int, dict] = {}
    for r in inst_arch:
        ent = by_mesh.setdefault(r["mesh"], {"mesh": r["mesh"], "tris": r["tris"], "instances": 0, "nodes": 0, "ext_nodes": 0, "materials": r["materials"], "names": []})
        ent["instances"] += r["count"]
        ent["nodes"] += 1
        ent["ext_nodes"] += 1 if r["ext"] else 0
        if len(ent["names"]) < 3:
            ent["names"].append(r["name"])
    inst_ext_batches = sum(1 for r in inst_arch if r["ext"])
    inst_ext_instances = sum(r["count"] for r in inst_arch if r["ext"])
    inst_plain_nodes = sum(1 for r in inst_arch if not r["ext"])
    # Every INST_ARCH mesh referenced more than once must be shared (one mesh index for many instances).
    unique_inst_meshes = len(by_mesh)
    inst_total_instances = sum(e["instances"] for e in by_mesh.values())
    shared_by_contract = all(
        (e["ext_nodes"] > 0) or (e["instances"] == 1) or (e["nodes"] >= 1 and e["instances"] == e["nodes"])
        for e in by_mesh.values()
    )

    delta = expanded_tris - MODULE1_BASELINE_EXTERIOR_EXPANDED_TRIS
    if expanded_tris > PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(
            f"exterior expanded tris {expanded_tris:,} exceeds Phase 3 cap {PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:,}"
        )
    if nbytes - lightmap_payload(doc)[0] > PHASE3_MAX_EXTERIOR_BYTES:
        errs.append(
            f"exterior GLB {nbytes / (1024 * 1024):.2f} MiB exceeds Phase 3 raw 23 MiB budget"
        )

    report = {
        "inst_arch": {
            "total_nodes": len(inst_arch),
            "unique_meshes": unique_inst_meshes,
            "total_instances": inst_total_instances,
            "ext_batches": inst_ext_batches,
            "ext_instances": inst_ext_instances,
            "plain_nodes": inst_plain_nodes,
            "expanded_tris": sum(r["expanded_tris"] for r in inst_arch),
            "unique_tris": sum(e["tris"] for e in by_mesh.values()),
            "all_shared_by_contract": shared_by_contract,
            "by_category": {
                cat: {
                    "nodes": sum(1 for r in rs if r["ext"] or r["count"] == 1),
                    "instances": sum(r["count"] for r in rs),
                    "expanded_tris": sum(r["expanded_tris"] for r in rs),
                    "ext_batches": sum(1 for r in rs if r["ext"]),
                    "unique_tris": sum(r["tris"] for r in rs),
                }
                for cat in sorted({classify_arch(r["name"]) for r in inst_arch})
                for rs in [[r for r in inst_arch if classify_arch(r["name"]) == cat]]
            },
            "by_mesh": sorted(by_mesh.values(), key=lambda e: (-e["instances"], e["mesh"])),
        },
        "collide_visible": [{"name": r["name"], "tris": r["tris"]} for r in collide_vis],
        "collide_proxy": [{"name": r["name"], "tris": r["tris"]} for r in collide_proxy],
        "ground_hall": [{"name": r["name"], "tris": r["tris"]} for r in ground_hall],
        "decor": [{"name": r["name"], "tris": r["tris"], "ext": r["ext"]} for r in decor_m1],
        "legacy_corridor_gallery": {
            "nodes": legacy_gallery_nodes,
            "materials": legacy_gallery_mats,
            "images": legacy_gallery_imgs,
        },
        "budget": {
            "baseline_exterior_expanded_tris": MODULE1_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_expanded_tris": expanded_tris,
            "delta_expanded_tris": delta,
            "delta_cap_expanded_tris": MODULE1_MAX_DELTA_EXPANDED_TRIS,
            "exported_delta_target_tris": MODULE1_EXPORTED_DELTA_TARGET_TRIS,
            "exterior_bytes": nbytes,
            "exterior_mib": round(nbytes / (1024 * 1024), 3),
            "exterior_limit_bytes": MODULE1_MAX_EXTERIOR_BYTES,
        },
    }
    return report, errs


# ---------------------------------------------------------------------------
# Stage 2 Module 2 — geometry & budget audit (main gate + reflecting pool)
# ---------------------------------------------------------------------------

_COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def _mat4_identity() -> list[float]:
    return [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * 16
    for r in range(4):
        for c in range(4):
            s = 0.0
            for k in range(4):
                s += a[r * 4 + k] * b[k * 4 + c]
            out[r * 4 + c] = s
    return out


def _mat4_from_trs(t, r, s) -> list[float]:
    x, y, z, w = (float(r[0]), float(r[1]), float(r[2]), float(r[3]))
    rot = (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)),
    )
    m = [0.0] * 16
    for i in range(3):
        for j in range(3):
            m[i * 4 + j] = rot[i][j] * float(s[j])
        m[i * 4 + 3] = float(t[i])
    m[15] = 1.0
    return m


def _node_local_matrix(node: dict) -> list[float]:
    if "matrix" in node and len(node["matrix"]) == 16:
        arr = node["matrix"]  # glTF column-major -> row-major
        return [float(arr[c * 4 + r]) for r in range(4) for c in range(4)]
    t = node.get("translation") or [0.0, 0.0, 0.0]
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    return _mat4_from_trs(t, r, s)


def _gltf_to_blender(m: list[float], p) -> tuple[float, float, float]:
    px, py, pz = float(p[0]), float(p[1]), float(p[2])
    gx = m[0] * px + m[1] * py + m[2] * pz + m[3]
    gy = m[4] * px + m[5] * py + m[6] * pz + m[7]
    gz = m[8] * px + m[9] * py + m[10] * pz + m[11]
    return (gx, -gz, gy)


def _read_accessor(doc: dict, bin_data: bytes, idx: int):
    accs = doc.get("accessors") or []
    bvs = doc.get("bufferViews") or []
    if idx is None or idx < 0 or idx >= len(accs):
        raise GltfAuditError(f"accessor index out of range: {idx}")
    acc = accs[idx]
    if "sparse" in acc:
        raise GltfAuditError("sparse accessors are not supported by the pure-Python audit")
    if "bufferView" not in acc:
        raise GltfAuditError("accessor without bufferView")
    bv = bvs[acc["bufferView"]]
    fmt, size = _COMPONENT[acc["componentType"]]
    ncomp = _NCOMP[acc["type"]]
    count = int(acc["count"])
    stride = int(bv.get("byteStride") or (size * ncomp))
    base = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    if count:
        need = base + (count - 1) * stride + size * ncomp
        if need > len(bin_data):
            raise GltfAuditError(f"accessor {idx} overruns BIN chunk ({need} > {len(bin_data)})")
    unpack = struct.Struct("<" + fmt * ncomp).unpack_from
    if ncomp == 1:
        return [unpack(bin_data, base + i * stride)[0] for i in range(count)]
    return [unpack(bin_data, base + i * stride) for i in range(count)]


def _scene_world_matrices(doc: dict) -> dict[int, list[float]]:
    nodes = doc.get("nodes") or []
    scenes = doc.get("scenes") or []
    scene_idx = doc.get("scene", 0)
    scene = scenes[scene_idx] if scenes and 0 <= scene_idx < len(scenes) else {}
    worlds: dict[int, list[float]] = {}

    def visit(ni: int, parent_m: list[float]) -> None:
        if ni in worlds or ni < 0 or ni >= len(nodes):
            return
        m = _mat4_mul(parent_m, _node_local_matrix(nodes[ni]))
        worlds[ni] = m
        for ch in nodes[ni].get("children") or []:
            visit(ch, m)

    ident = _mat4_identity()
    for root in scene.get("nodes") or []:
        visit(root, ident)
    return worlds


def _ground_z_layout(layout: dict | None, x: float, y: float) -> float:
    if layout is None:
        return 0.0
    z = 0.0
    for r in layout.get("roads", []):
        x0, y0, x1, y1 = r["rect"]
        if x0 <= x <= x1 and y0 <= y <= y1:
            m = r.get("material")
            zt = 0.040 if m == "asphalt" else (0.052 if m == "plaza" else 0.050)
            if zt > z:
                z = zt
    if -12.0 <= x <= 24.0 and -76.0 <= y <= -50.0:
        z = max(z, 0.048)
    return z


def _prim_triangle_area_normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    return 0.5 * ln, (nx, ny, nz), ln


def audit_module2_exterior(doc: dict, nbytes: int, expanded_tris: int, bin_data: bytes, layout: dict | None) -> tuple[dict, list[str]]:
    """Stage 2 Module 2 audit: node counts, decoded geometry assertions, water bounds & budgets.

    Decodes POSITION / TEXCOORD_0 / index / EXT_mesh_gpu_instancing accessors straight from the GLB
    BIN chunk, applies parent-chain + instance world matrices and verifies everything in Blender
    metre coordinates (glTF (x, y, z) -> Blender (x, -z, y)).
    """
    errs: list[str] = []
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    mats = doc.get("materials") or []

    for mi, mesh in enumerate(meshes):
        for prim in mesh.get("primitives") or []:
            if "KHR_draco_mesh_compression" in (prim.get("extensions") or {}):
                errs.append("module2 geometry audit requires uncompressed GLB (Draco primitive present)")

    worlds = _scene_world_matrices(doc)
    mesh_pos_cache: dict[int, list[tuple[float, float, float]]] = {}

    def mesh_nm(mi: int) -> str:
        return str(meshes[mi].get("name") or "")

    def mesh_positions(mi: int) -> list[tuple[float, float, float]]:
        pts = mesh_pos_cache.get(mi)
        if pts is not None:
            return pts
        out: list[tuple[float, float, float]] = []
        for prim in meshes[mi].get("primitives") or []:
            pos_idx = (prim.get("attributes") or {}).get("POSITION")
            if pos_idx is None:
                continue
            for p in _read_accessor(doc, bin_data, pos_idx):
                out.append((float(p[0]), float(p[1]), float(p[2])))
        mesh_pos_cache[mi] = out
        return out

    def mat_name_of(idx):
        if idx is None or idx < 0 or idx >= len(mats):
            return None
        return str(mats[idx].get("name") or "")

    def mesh_materials(mi: int) -> set[str]:
        out = set()
        for prim in meshes[mi].get("primitives") or []:
            nm = mat_name_of(prim.get("material"))
            if nm:
                out.add(nm)
        return out

    infos_by_name: dict[str, list[dict]] = {}
    all_infos: list[dict] = []
    for ni, world in worlds.items():
        node = nodes[ni]
        name = str(node.get("name") or "")
        mi = node.get("mesh")
        info = {
            "idx": ni, "name": name, "mesh": mi, "ext": False, "count": 0,
            "tris": 0, "materials": set(), "worlds": [], "translations": [], "rotations": [],
            "mesh_name": mesh_nm(mi) if mi is not None else "",
        }
        if mi is not None and 0 <= mi < len(meshes):
            info["tris"] = mesh_triangle_count(doc, meshes[mi])
            info["materials"] = mesh_materials(mi)
            gpu = (node.get("extensions") or {}).get("EXT_mesh_gpu_instancing")
            if isinstance(gpu, dict):
                info["ext"] = True
                attrs = gpu.get("attributes") or {}
                tr = _read_accessor(doc, bin_data, attrs["TRANSLATION"])
                rot = _read_accessor(doc, bin_data, attrs["ROTATION"]) if "ROTATION" in attrs else None
                scl = _read_accessor(doc, bin_data, attrs["SCALE"]) if "SCALE" in attrs else None
                info["rotations"] = rot or []
                for k in range(len(tr)):
                    r = rot[k] if rot is not None else (0.0, 0.0, 0.0, 1.0)
                    s = scl[k] if scl is not None else (1.0, 1.0, 1.0)
                    m = _mat4_mul(world, _mat4_from_trs(tr[k], r, s))
                    info["worlds"].append(m)
                    info["translations"].append(_gltf_to_blender(m, (0.0, 0.0, 0.0)))
                info["count"] = len(tr)
            else:
                info["worlds"].append(world)
                info["translations"].append(_gltf_to_blender(world, (0.0, 0.0, 0.0)))
                info["count"] = 1
        else:
            info["worlds"].append(world)
            info["translations"].append(_gltf_to_blender(world, (0.0, 0.0, 0.0)))
        all_infos.append(info)
        if name:
            infos_by_name.setdefault(name, []).append(info)

    def unique_node(name: str):
        lst = infos_by_name.get(name, [])
        if len(lst) != 1:
            errs.append(f"module2 expected exactly 1 node {name!r}, found {len(lst)}")
            return None
        if lst[0]["mesh"] is None:
            errs.append(f"module2 node {name!r} has no mesh")
            return None
        return lst[0]

    def world_bounds(info: dict, per_instance: bool = False):
        pts = mesh_positions(info["mesh"])
        if not pts:
            errs.append(f"module2 node {info['name']!r} mesh has no POSITION data")
            return None
        res = []
        for m in info["worlds"]:
            mn = [float("inf")] * 3
            mx = [float("-inf")] * 3
            for p in pts:
                bx, by, bz = _gltf_to_blender(m, p)
                if bx < mn[0]:
                    mn[0] = bx
                if by < mn[1]:
                    mn[1] = by
                if bz < mn[2]:
                    mn[2] = bz
                if bx > mx[0]:
                    mx[0] = bx
                if by > mx[1]:
                    mx[1] = by
                if bz > mx[2]:
                    mx[2] = bz
            res.append((tuple(mn), tuple(mx)))
        if per_instance:
            return res
        if len(res) == 1:
            return res[0]
        return (
            tuple(min(b[0][k] for b in res) for k in range(3)),
            tuple(max(b[1][k] for b in res) for k in range(3)),
        )

    def close(a: float, b: float, tol: float) -> bool:
        return abs(float(a) - float(b)) <= float(tol)

    # ---- global module2 checks: colliders never GPU-instanced, finite coordinates, no mat_shrub
    module2_infos = [i for i in all_infos if any(i["name"].startswith(p) for p in MODULE2_PREFIXES)]
    for i in all_infos:
        if i["ext"] and (i["name"].startswith("COLLIDE_") or i["name"].startswith("GROUND_")):
            errs.append(f"collision/probe mesh must not be GPU-instanced: {i['name']}")
    nonfinite = []
    for i in module2_infos:
        if i["mesh"] is None:
            continue
        for p in mesh_positions(i["mesh"]):
            if not all(math.isfinite(float(c)) for c in p):
                nonfinite.append(i["name"])
                break
    if nonfinite:
        errs.append(f"module2 non-finite POSITION coordinates: {sorted(set(nonfinite))[:6]}")
    for i in module2_infos:
        if "mat_shrub" in i["materials"]:
            errs.append(f"legacy solid shrub material still present on module2 mesh {i['name']!r}")

    report: dict = {"node_count": len(module2_infos)}
    report["module2_nodes_expanded_tris"] = sum(i["tris"] * i["count"] for i in module2_infos)

    # ---- 1) Sign wall + authentic school_sign panel
    sign_info = unique_node("COLLIDE_GATE_SIGN")
    if sign_info is not None:
        need_mats = {"mat_stone_light", "mat_navy_accent", "mat_int_steel", "mat_concrete_dark", "mat_school_sign"}
        missing = need_mats - sign_info["materials"]
        if missing:
            errs.append(f"COLLIDE_GATE_SIGN missing materials: {sorted(missing)}")
        if sign_info["ext"]:
            errs.append("COLLIDE_GATE_SIGN must be a plain (non-instanced) node")
        sb = world_bounds(sign_info)
        if sb:
            mn, mx = sb
            if not (mn[0] < 7.2 and mx[0] > 32.4 and 4.2 < mx[2] < 4.4):
                errs.append(f"COLLIDE_GATE_SIGN bounds unexpected: min={mn} max={mx}")
            report["sign_bounds"] = {"min": [round(v, 4) for v in mn], "max": [round(v, 4) for v in mx]}
        mi = sign_info["mesh"]
        found_sign = False
        for prim in meshes[mi].get("primitives") or []:
            if mat_name_of(prim.get("material")) != "mat_school_sign":
                continue
            found_sign = True
            pos_local = _read_accessor(doc, bin_data, (prim.get("attributes") or {})["POSITION"])
            wm = sign_info["worlds"][0]
            idx_vals = _read_accessor(doc, bin_data, prim["indices"]) if "indices" in prim else list(range(len(pos_local)))
            ref_ids = sorted(set(int(i) for i in idx_vals))
            pts_b = [_gltf_to_blender(wm, pos_local[i]) for i in ref_ids]
            xs = [p[0] for p in pts_b]
            ys = [p[1] for p in pts_b]
            zs = [p[2] for p in pts_b]
            if not (close(min(xs), 10.42, 0.012) and close(max(xs), 30.58, 0.012)):
                errs.append(f"school_sign x span {min(xs):.3f}..{max(xs):.3f} != 10.42..30.58")
            if not (close(min(zs), 0.25, 0.012) and close(max(zs), 2.75, 0.012)):
                errs.append(f"school_sign z span {min(zs):.3f}..{max(zs):.3f} != 0.25..2.75")
            if not (max(ys) < -88.59 and min(ys) > -88.66 and max(ys) - min(ys) < 0.004):
                errs.append(f"school_sign plane y {min(ys):.4f}..{max(ys):.4f} not recessed proud of core (-88.602)")
            area = 0.0
            facing_ok = len(idx_vals) >= 3
            for k in range(0, len(idx_vals) - 2, 3):
                a = _gltf_to_blender(wm, pos_local[idx_vals[k]])
                b = _gltf_to_blender(wm, pos_local[idx_vals[k + 1]])
                c = _gltf_to_blender(wm, pos_local[idx_vals[k + 2]])
                tri_area, nrm, ln = _prim_triangle_area_normal(a, b, c)
                if ln <= 1e-9 or (-nrm[1] / ln) < 0.99:   # must face -Y (south)
                    facing_ok = False
                area += tri_area
            if not facing_ok:
                errs.append("school_sign panel is not facing -Y")
            if not close(area, 20.16 * 2.50, 0.25):
                errs.append(f"school_sign panel area {area:.3f} m2 != 50.4 m2")
            uv_idx = (prim.get("attributes") or {}).get("TEXCOORD_0")
            if uv_idx is None:
                errs.append("school_sign primitive missing TEXCOORD_0")
            else:
                uv = _read_accessor(doc, bin_data, uv_idx)
                us = [float(uv[i][0]) for i in ref_ids]
                vs = [float(uv[i][1]) for i in ref_ids]
                if not (close(min(us), 0.0, 0.02) and close(max(us), 1.0, 0.02)
                        and close(min(vs), 0.0, 0.02) and close(max(vs), 1.0, 0.02)):
                    errs.append(f"school_sign UV not full 0..1 (u {min(us):.2f}..{max(us):.2f}, v {min(vs):.2f}..{max(vs):.2f})")
            report["school_sign_panel"] = {
                "x": [round(min(xs), 3), round(max(xs), 3)],
                "z": [round(min(zs), 3), round(max(zs), 3)],
                "y": round(sum(ys) / len(ys), 4),
                "area_m2": round(area, 3),
            }
        if not found_sign:
            errs.append("COLLIDE_GATE_SIGN missing mat_school_sign primitive")

    # ---- 2) Four stepped white fins (Fin 4 sheared +0.20 rad trapezoid, flat base on Z = 0)
    fin_specs = {
        1: (33.10, 3.90, 0.65, False), 2: (34.05, 3.60, 0.65, False),
        3: (35.00, 3.25, 0.65, False), 4: (35.95, 3.05, 0.52, True),
    }
    fin_names = [n for n in infos_by_name if re.match(r"^COLLIDE_GATE_SIGN_FIN_\d+$", n)]
    if len(fin_names) != 4:
        errs.append(f"module2 expected 4 fins, found {sorted(fin_names)}")
    fins_report = {}
    for fi, (xc, h, w, sheared) in fin_specs.items():
        info = unique_node(f"COLLIDE_GATE_SIGN_FIN_{fi}")
        if info is None:
            continue
        if info["ext"]:
            errs.append(f"fin {fi} must be a plain collide node")
        if not {"mat_stone_light", "mat_concrete_dark"} <= info["materials"]:
            errs.append(f"fin {fi} missing stone/concrete materials")
        wb = world_bounds(info)
        if not wb:
            continue
        mn, mx = wb
        if not close(mn[2], 0.0, 0.002):
            errs.append(f"fin {fi} base not flat on Z=0 (min z {mn[2]:.4f})")
        if not close(mx[2], h, 0.02):
            errs.append(f"fin {fi} height {mx[2]:.3f} != {h}")
        if not sheared and not (mn[0] <= xc - w * 0.5 and mx[0] >= xc + w * 0.5):
            errs.append(f"fin {fi} x span does not cover centre {xc}")
        pts = mesh_positions(info["mesh"])
        wm = info["worlds"][0]
        top_x = []
        bot_x = []
        for p in pts:
            bx, _by, bz = _gltf_to_blender(wm, p)
            if bz > h - 0.03:
                top_x.append(bx)
            if bz < 0.03:
                bot_x.append(bx)
        if top_x and bot_x:
            shift = (sum(top_x) / len(top_x)) - (sum(bot_x) / len(bot_x))
            exp_shift = h * math.tan(0.20) if sheared else 0.0
            if sheared and not close(shift, exp_shift, 0.06):
                errs.append(f"fin 4 shear shift {shift:.3f} != {exp_shift:.3f} m")
            if not sheared and abs(shift) > 0.03:
                errs.append(f"fin {fi} unexpected tilt shift {shift:.3f}")
            fins_report[f"fin_{fi}"] = {
                "height": round(mx[2], 3), "base_z": round(mn[2], 4),
                "top_shift_m": round(shift, 4), "sheared": sheared,
            }
    report["fins"] = fins_report

    # ---- 3) Drive motor head + tight proxy (1 head)
    motor = unique_node("COLLIDE_GATE_MOTOR_HEAD")
    if motor is not None:
        if motor["ext"]:
            errs.append("COLLIDE_GATE_MOTOR_HEAD must be a plain collide node")
        need_mats = {"mat_gate_led_red", "mat_rim_orange", "mat_int_steel", "mat_metal_dark"}
        missing = need_mats - motor["materials"]
        if missing:
            errs.append(f"motor head missing materials: {sorted(missing)}")
        wb = world_bounds(motor)
        if wb:
            mn, mx = wb
            if not (close(mn[0], -9.40, 0.005) and close(mx[0], -8.70, 0.005)):
                errs.append(f"motor head x span {mn[0]:.4f}..{mx[0]:.4f} != -9.40..-8.70 (westmost must be -9.40)")
            if not (close(mn[1], -90.31, 0.005) and close(mx[1], -89.69, 0.005)):
                errs.append(f"motor head y span {mn[1]:.4f}..{mx[1]:.4f} != -90.31..-89.69")
            if not close(mn[2], 0.0, 0.003):
                errs.append(f"motor head wheels not seated on Z=0 (min z {mn[2]:.4f})")
            if not (1.78 <= mx[2] <= 1.93):
                errs.append(f"motor head max z {mx[2]:.3f} unexpected")
            report["motor_head"] = {
                "x": [round(mn[0], 4), round(mx[0], 4)],
                "y": [round(mn[1], 4), round(mx[1], 4)],
                "z": [round(mn[2], 4), round(mx[2], 4)],
            }
    mproxy = unique_node("COLLIDE_PROXY_GATE_MOTOR")
    if mproxy is not None:
        if mproxy["ext"]:
            errs.append("COLLIDE_PROXY_GATE_MOTOR must not be GPU-instanced")
        wb = world_bounds(mproxy)
        if wb:
            mn, mx = wb
            if not (mn[0] >= -9.405 and mx[0] <= -8.695 and mn[1] >= -90.315 and mx[1] <= -89.685):
                errs.append(f"motor proxy not tight: {mn}..{mx}")
            if mn[0] < -9.5:
                errs.append("motor proxy intrudes into west pedestrian lane")

    # ---- 4) Three turnstiles (shared master, EXT count 3) + tight proxies
    turn = unique_node("INST_ARCH_GATE_TURNSTILE")
    if turn is not None:
        if not turn["ext"] or turn["count"] != 3:
            errs.append(f"INST_ARCH_GATE_TURNSTILE expected EXT count 3, got ext={turn['ext']} count={turn['count']}")
        exp_turn = [(x, -86.6, 0.052) for x in (-11.85, -10.95, -9.05)]
        got_turn = sorted(turn["translations"])
        if len(got_turn) != 3 or any(
            max(abs(got_turn[k][j] - exp_turn[k][j]) for j in range(3)) > 0.01 for k in range(min(3, len(got_turn)))
        ):
            errs.append(f"turnstile translations mismatch: {got_turn}")
        if not {"mat_int_steel", "mat_metal_dark", "mat_glass_rail"} <= turn["materials"]:
            errs.append(f"turnstile master materials incomplete: {sorted(turn['materials'])}")
        local_pts = mesh_positions(turn["mesh"])
        max_hw = max(abs(p[0]) for p in local_pts) if local_pts else 0.0
        if max_hw > 0.14 + 1e-4:
            errs.append(f"turnstile master half-width {max_hw:.4f} m exceeds 0.14 m")
        inst_b = world_bounds(turn, per_instance=True)
        if inst_b and len(inst_b) == 3:
            inst_b.sort(key=lambda b: 0.5 * (b[0][0] + b[1][0]))
            gap = inst_b[2][0][0] - inst_b[1][1][0]
            if gap < 1.62 - 1e-3:
                errs.append(f"turnstile clear gap {gap:.3f} m < 1.62 m")
            if not (inst_b[1][1][0] < -10.3 < inst_b[2][0][0]):
                errs.append("turnstile gap does not cover lane centre x=-10.3")
            if not (inst_b[0][1][0] <= -11.70):
                errs.append(f"west turnstile reaches x={inst_b[0][1][0]:.3f}, insufficient west clearance")
            report["turnstiles"] = {
                "instances": turn["count"], "master_half_width_m": round(max_hw, 4),
                "gap_mid_east_m": round(gap, 4),
            }
    for k in range(1, 4):
        p = unique_node(f"COLLIDE_PROXY_GATE_TURNSTILE_{k:02d}")
        if p is None:
            continue
        if p["ext"]:
            errs.append(f"turnstile proxy {k} must not be GPU-instanced")
        wb = world_bounds(p)
        if wb:
            mn, mx = wb
            cx_exp = (-11.85, -10.95, -9.05)[k - 1]
            if not (mn[0] >= cx_exp - 0.125 and mx[0] <= cx_exp + 0.125
                    and mn[1] >= -86.6 - 0.71 and mx[1] <= -86.6 + 0.71):
                errs.append(f"turnstile proxy {k} not tight: {mn}..{mx}")

    # ---- 5) Retractable gate: 14 posts + 13 X bays (26 bars + 13 pins) + per-bay tight proxies
    posts = unique_node("INST_ARCH_GATE_POST")
    post_xs = [-8.65 + k * 15.25 / 13.0 for k in range(14)]
    if posts is not None:
        if not posts["ext"] or posts["count"] != 14:
            errs.append(f"INST_ARCH_GATE_POST expected EXT count 14, got ext={posts['ext']} count={posts['count']}")
        got = sorted(posts["translations"])
        exp = [(px, -90.0, 0.0) for px in post_xs]
        if len(got) != 14 or any(
            max(abs(got[k][j] - exp[k][j]) for j in range(3)) > 0.01 for k in range(min(14, len(got)))
        ):
            errs.append("gate post translations mismatch x = -8.65 + k*15.25/13, y=-90, z=0")
        if not {"mat_rim_orange", "mat_bike_rubber", "mat_metal_white"} <= posts["materials"]:
            errs.append(f"gate post master missing orange caps / rubber wheels: {sorted(posts['materials'])}")
        lp = mesh_positions(posts["mesh"])
        if lp:
            zmin = min(p[1] for p in lp)   # glTF y == Blender z (no rotation)
            zmax = max(p[1] for p in lp)
            if not close(zmin, 0.018, 0.003):
                errs.append(f"gate post wheel bottom {zmin:.4f} != track top 0.018")
            if not close(zmax, 1.775, 0.015):
                errs.append(f"gate post top {zmax:.3f} != 1.775")
        report["gate_posts"] = {"instances": posts["count"]}
    bays = unique_node("INST_ARCH_GATE_XBAY")
    bay_xs = [-8.65 + (k + 0.5) * 15.25 / 13.0 for k in range(13)]
    if bays is not None:
        if not bays["ext"] or bays["count"] != 13:
            errs.append(f"INST_ARCH_GATE_XBAY expected EXT count 13, got ext={bays['ext']} count={bays['count']}")
        got = sorted(bays["translations"])
        exp = [(bx, -90.0, 0.92) for bx in bay_xs]
        if len(got) != 13 or any(
            max(abs(got[k][j] - exp[k][j]) for j in range(3)) > 0.01 for k in range(min(13, len(got)))
        ):
            errs.append("gate X bay (13 pivot pins) translations mismatch")
        if "mat_metal_dark" not in bays["materials"]:
            errs.append("gate X bay master missing pivot pin material (mat_metal_dark)")
        lp = mesh_positions(bays["mesh"])
        if lp:
            yext = max(p[2] for p in lp) - min(p[2] for p in lp)   # glTF z span == Blender y span
            if not close(yext, 0.14, 0.008):
                errs.append(f"gate X bay through-pin depth {yext:.3f} != 0.140")
        report["gate_x_bays"] = {"instances": bays["count"]}
    bars = unique_node("INST_ARCH_GATE_XBAR")
    if bars is not None:
        if not bars["ext"] or bars["count"] != 26:
            errs.append(f"INST_ARCH_GATE_XBAR expected EXT count 26, got ext={bars['ext']} count={bars['count']}")
        got = sorted(bars["translations"])
        exp = sorted(
            [(bx, -90.0 - 0.025, 0.92) for bx in bay_xs] + [(bx, -90.0 + 0.025, 0.92) for bx in bay_xs]
        )
        if len(got) != 26 or any(
            max(abs(got[k][j] - exp[k][j]) for j in range(3)) > 0.01 for k in range(min(26, len(got)))
        ):
            errs.append("gate X bar translations mismatch (expected 26 bars at 13 bay centres x 2 depths)")
        if "mat_metal_white" not in bars["materials"]:
            errs.append("gate X bar master missing mat_metal_white")
        if not bars["rotations"]:
            errs.append("gate X bar EXT missing ROTATION channel (diagonal tilt)")
        report["gate_x_bars"] = {"instances": bars["count"]}
    for k in range(1, 14):
        p = unique_node(f"COLLIDE_PROXY_GATE_SCISSOR_{k:02d}")
        if p is None:
            continue
        if p["ext"]:
            errs.append(f"scissor proxy {k} must not be GPU-instanced")
        wb = world_bounds(p)
        if wb:
            mn, mx = wb
            xa, xb = post_xs[k - 1], post_xs[k]
            if not (mn[0] >= xa - 0.07 and mx[0] <= xb + 0.07 and mn[1] >= -90.315 and mx[1] <= -89.685
                    and mn[2] >= -0.002 and mx[2] <= 1.82):
                errs.append(f"scissor proxy {k} not tight: {mn}..{mx}")
            if mn[0] < -8.75:
                errs.append(f"scissor proxy {k} crosses into pedestrian opening (x < -8.75)")

    # ---- 6) Four bollards + tight proxies
    boll = unique_node("INST_ARCH_GATE_BOLLARD")
    boll_pos = [(-11.9, -91.0), (-11.9, -89.1), (7.1, -91.0), (7.1, -89.1)]
    exp_boll = sorted([(x, y, _ground_z_layout(layout, x, y)) for (x, y) in boll_pos])
    if boll is not None:
        if not boll["ext"] or boll["count"] != 4:
            errs.append(f"INST_ARCH_GATE_BOLLARD expected EXT count 4, got ext={boll['ext']} count={boll['count']}")
        got = sorted(boll["translations"])
        if len(got) != 4 or any(
            max(abs(got[k][j] - exp_boll[k][j]) for j in range(3)) > 0.01 for k in range(min(4, len(got)))
        ):
            errs.append(f"bollard translations mismatch: got {got} expected {exp_boll}")
        if not {"mat_concrete_dark", "mat_int_steel"} <= boll["materials"]:
            errs.append(f"bollard master materials incomplete: {sorted(boll['materials'])}")
        lp = mesh_positions(boll["mesh"])
        if lp:
            max_r = max(math.hypot(p[0], p[2]) for p in lp)   # glTF x,z == Blender x,y
            zmax = max(p[1] for p in lp)
            if max_r > 0.14 + 0.001:
                errs.append(f"bollard radius {max_r:.4f} m exceeds 0.14 m")
            if not close(zmax, 0.86, 0.01):
                errs.append(f"bollard height {zmax:.3f} != 0.86")
            report["bollards"] = {"instances": boll["count"], "max_radius_m": round(max_r, 4), "height_m": round(zmax, 3)}
    for k in range(1, 5):
        p = unique_node(f"COLLIDE_PROXY_GATE_BOLLARD_{k:02d}")
        if p is None:
            continue
        if p["ext"]:
            errs.append(f"bollard proxy {k} must not be GPU-instanced")
        wb = world_bounds(p)
        if wb:
            mn, mx = wb
            bx, by, bz = exp_boll[k - 1]
            if not (mn[0] >= bx - 0.145 and mx[0] <= bx + 0.145 and mn[1] >= by - 0.145 and mx[1] <= by + 0.145
                    and mn[2] >= bz - 0.002 and mx[2] <= bz + 0.865):
                errs.append(f"bollard proxy {k} not tight: {mn}..{mx}")

    # ---- 7) 16 machined nozzles + mist + 3 uplights
    noz = unique_node("INST_ARCH_POND_NOZZLE")
    exp_noz = sorted(
        [(1.5 + ix, -64.0 + iy, 0.058) for ix in (-3.6, -1.2, 1.2, 3.6) for iy in (-6.4, -2.15, 2.15, 6.4)]
    )
    if noz is not None:
        if not noz["ext"] or noz["count"] != 16:
            errs.append(f"INST_ARCH_POND_NOZZLE expected EXT count 16, got ext={noz['ext']} count={noz['count']}")
        got = sorted(noz["translations"])
        if len(got) != 16 or any(
            max(abs(got[k][j] - exp_noz[k][j]) for j in range(3)) > 0.003 for k in range(min(16, len(got)))
        ):
            errs.append("nozzle translations do not match the 4x4 grid at z = 0.058")
        if not {"mat_lamp_led_warm", "mat_int_steel", "mat_metal_dark"} <= noz["materials"]:
            errs.append(f"nozzle master materials incomplete: {sorted(noz['materials'])}")
        lp = mesh_positions(noz["mesh"])
        if lp:
            zmax = max(p[1] for p in lp)
            max_r = max(math.hypot(p[0], p[2]) for p in lp)
            if zmax > 0.056 + 0.002:
                errs.append(f"nozzle tip height {zmax:.4f} m exceeds 0.056")
            if max_r > 0.09 + 0.001:
                errs.append(f"nozzle radius {max_r:.4f} m exceeds 0.09")
            report["nozzles"] = {"instances": noz["count"], "tip_local_z_m": round(zmax, 4), "max_radius_m": round(max_r, 4)}
    mist = unique_node("DECOR_POND_MIST")
    if mist is not None:
        if not mist["ext"] or mist["count"] != 16:
            errs.append(f"DECOR_POND_MIST expected EXT count 16, got ext={mist['ext']} count={mist['count']}")
        if "mat_gate_mist" not in mist["materials"]:
            errs.append("DECOR_POND_MIST missing translucent mat_gate_mist")
    upl = unique_node("DECOR_POND_UPLIGHT")
    if upl is not None and (not upl["ext"] or upl["count"] != 3):
        errs.append(f"DECOR_POND_UPLIGHT expected EXT count 3, got ext={upl['ext']} count={upl['count']}")

    # ---- 8) 1 DECOR_MOTTO_TEXT (glyph embedding + ink material) & COLLIDE_POND_MOTTO
    motto_col = unique_node("COLLIDE_POND_MOTTO")
    if motto_col is not None:
        if motto_col["ext"]:
            errs.append("COLLIDE_POND_MOTTO must be a plain collide node")
        if "mat_rock_grey" not in motto_col["materials"]:
            errs.append("COLLIDE_POND_MOTTO missing mat_rock_grey")
        if motto_col["tris"] < 600:
            errs.append(f"COLLIDE_POND_MOTTO tris too low ({motto_col['tris']})")
    txt = unique_node("DECOR_MOTTO_TEXT")
    if txt is not None:
        if "mat_motto_ink" not in txt["materials"]:
            errs.append("DECOR_MOTTO_TEXT missing mat_motto_ink")
        tx, ty, tz = txt["translations"][0]
        if not (close(tx, 1.5, 0.02) and close(ty, -52.89, 0.02) and close(tz, 1.32, 0.02)):
            errs.append(f"DECOR_MOTTO_TEXT translation {(round(tx, 3), round(ty, 3), round(tz, 3))} != (1.5, -52.89, 1.32)")
        pts = mesh_positions(txt["mesh"])
        wm = txt["worlds"][0]
        worst = -1e9
        bw = []
        for p in pts:
            bx, by, bz = _gltf_to_blender(wm, p)
            bw.append((bx, by, bz))
            if by > -52.827:   # glyph back-face vertices (extrusion 0.056 + bevel 0.008 from y=-52.89)
                rock_y = -52.875 + 0.028 * math.sin(bx * 2.4 + bz * 3.1) + 0.015 * math.cos(bx * 5.3 - bz * 4.2)
                worst = max(worst, rock_y - by)
        if txt["tris"] < 5000:
            errs.append(f"DECOR_MOTTO_TEXT triangle count too low ({txt['tris']}); missing glyphs?")
        if bw:
            xs = [p[0] for p in bw]
            ys = [p[1] for p in bw]
            zs = [p[2] for p in bw]
            if not (close(min(xs), -1.286, 0.06) and close(max(xs), 4.305, 0.06)):
                errs.append(f"DECOR_MOTTO_TEXT x span {min(xs):.3f}..{max(xs):.3f} incomplete")
            if not (close(min(zs), 1.031, 0.06) and close(max(zs), 1.678, 0.06)):
                errs.append(f"DECOR_MOTTO_TEXT z span {min(zs):.3f}..{max(zs):.3f} incomplete")
            if worst > -0.002:
                errs.append(f"DECOR_MOTTO_TEXT floating glyph: rock-face minus glyph-back {worst:.4f} m")
            report["motto_text"] = {
                "tris": txt["tris"],
                "x": [round(min(xs), 3), round(max(xs), 3)],
                "z": [round(min(zs), 3), round(max(zs), 3)],
                "embed_worst_gap_m": round(worst, 5),
            }

    # ---- 9) WATER_REFLECTING_POND — exact 4 corners at z = 0.09 + Morning Pond at z = 0.12 (per-triangle)
    water = unique_node("WATER_REFLECTING_POND")
    if water is not None:
        mi = water["mesh"]
        wm = water["worlds"][0]
        main_corners = [(-4.5, -73.5), (7.5, -73.5), (7.5, -54.5), (-4.5, -54.5)]
        refl_tris = 0
        refl_area = 0.0
        refl_verts: list[tuple[float, float, float]] = []
        refl_facing_ok = True
        morning_tris = 0
        morning_pts: list[tuple[float, float, float]] = []
        other_tris = 0
        for prim in meshes[mi].get("primitives") or []:
            if prim.get("mode", 4) != 4:
                errs.append("WATER_REFLECTING_POND contains non-triangle primitive")
                continue
            pos = _read_accessor(doc, bin_data, (prim.get("attributes") or {})["POSITION"])
            pts_b = [_gltf_to_blender(wm, p) for p in pos]
            idx_vals = _read_accessor(doc, bin_data, prim["indices"]) if "indices" in prim else list(range(len(pts_b)))
            for k in range(0, len(idx_vals) - 2, 3):
                tri = [pts_b[idx_vals[k]], pts_b[idx_vals[k + 1]], pts_b[idx_vals[k + 2]]]
                zs = [p[2] for p in tri]
                if max(zs) - min(zs) <= 0.004 and all(abs(z - 0.09) <= 0.004 for z in zs):
                    refl_tris += 1
                    refl_verts.extend(tri)
                    tri_area, nrm, _ln = _prim_triangle_area_normal(tri[0], tri[1], tri[2])
                    if nrm[2] <= 0.0:
                        refl_facing_ok = False
                    refl_area += tri_area
                elif max(zs) - min(zs) <= 0.004 and all(abs(z - 0.12) <= 0.004 for z in zs):
                    morning_tris += 1
                    morning_pts.extend(tri)
                else:
                    other_tris += 1
        if refl_tris != 2:
            errs.append(f"WATER_REFLECTING_POND expected 2 upward triangles at z=0.09, found {refl_tris}")
        if other_tris:
            errs.append(f"WATER_REFLECTING_POND has {other_tris} unexpected-height triangles")
        if not refl_facing_ok:
            errs.append("WATER_REFLECTING_POND reflecting triangles not facing +Z")
        if not close(refl_area, 12.0 * 19.0, 0.05):
            errs.append(f"WATER_REFLECTING_POND area {refl_area:.3f} != 228.0 m2")
        if refl_verts:
            for (cx_e, cy_e) in main_corners:
                dmin = min(math.hypot(p[0] - cx_e, p[1] - cy_e) for p in refl_verts)
                if dmin > 0.004:
                    errs.append(f"WATER_REFLECTING_POND corner ({cx_e}, {cy_e}) off by {dmin:.4f} m")
            for p in refl_verts:
                dmin = min(math.hypot(p[0] - cx_e, p[1] - cy_e) for (cx_e, cy_e) in main_corners)
                if dmin > 0.004:
                    errs.append(f"WATER_REFLECTING_POND stray vertex ({p[0]:.3f}, {p[1]:.3f})")
                    break
        if morning_tris < 8 or not morning_pts:
            errs.append(f"WATER_REFLECTING_POND Morning Pond component missing/small (tris={morning_tris})")
        else:
            mxs = [p[0] for p in morning_pts]
            mys = [p[1] for p in morning_pts]
            mzs = [p[2] for p in morning_pts]
            if not all(abs(z - 0.12) <= 0.004 for z in mzs):
                errs.append("Morning Pond water height deviates from z = 0.12")
            mcx = 0.5 * (min(mxs) + max(mxs))
            mcy = 0.5 * (min(mys) + max(mys))
            if not (4.0 <= mcx <= 6.0 and 44.5 <= mcy <= 46.5):
                errs.append(f"Morning Pond component centre off: ({mcx:.2f}, {mcy:.2f})")
            report["water"] = {
                "reflecting_tris": refl_tris, "reflecting_z": 0.09, "reflecting_area_m2": round(refl_area, 3),
                "morning_tris": morning_tris, "morning_z": 0.12,
            }

    # ---- 10) Unique pond rim + curved north bank sweep continuity
    rim = unique_node("COLLIDE_POND_RIM")
    if rim is not None:
        if rim["ext"]:
            errs.append("COLLIDE_POND_RIM must be a plain collide node")
        need_mats = {"mat_gate_basalt_wet", "mat_stone_light", "mat_couplet_black"}
        missing = need_mats - rim["materials"]
        if missing:
            errs.append(f"COLLIDE_POND_RIM missing materials: {sorted(missing)}")
        wb = world_bounds(rim)
        if wb:
            mn, mx = wb
            if not (close(mn[0], -4.88, 0.02) and close(mx[0], 7.88, 0.02)):
                errs.append(f"pond rim x extent {mn[0]:.3f}..{mx[0]:.3f} != -4.88..7.88")
            if not close(mn[1], -73.88, 0.02):
                errs.append(f"pond rim south edge {mn[1]:.3f} != -73.88")
            if not (-52.78 < mx[1] < -52.52):
                errs.append(f"pond rim curved bank north edge {mx[1]:.3f} != -52.645")
            if not (close(mn[2], 0.0, 0.006) and close(mx[2], 0.36, 0.01)):
                errs.append(f"pond rim z extent {mn[2]:.3f}..{mx[2]:.3f} != 0.0..0.36")
        pts = mesh_positions(rim["mesh"])
        wm = rim["worlds"][0]
        curve_x = set()
        for p in pts:
            bx, by, bz = _gltf_to_blender(wm, p)
            if abs(bz - 0.36) < 0.001 and -53.5 < by < -52.4:
                curve_x.add(round(bx, 3))
        if len(curve_x) < 48:
            errs.append(f"curved north bank cap sweep has only {len(curve_x)} x stations (expected 49-point sweep)")
        elif not (min(curve_x) <= -4.25 and max(curve_x) >= 7.25):
            errs.append(f"curved north bank cap x span {min(curve_x)}..{max(curve_x)} != -4.26..7.26")
        report["pond_rim"] = {"tris": rim["tris"], "curve_x_stations": len(curve_x)}

    # ---- 11) Front planter + trimmed CC0 MASK shrubs
    pl = unique_node("COLLIDE_GATE_PLANTER")
    if pl is not None:
        wb = world_bounds(pl)
        if wb:
            mn, mx = wb
            if not (close(mn[0], 9.30, 0.02) and close(mx[0], 31.70, 0.02)
                    and close(mn[1], -89.75, 0.02) and close(mx[1], -88.65, 0.02)
                    and close(mx[2], 0.22, 0.01)):
                errs.append(f"planter bounds unexpected: {mn}..{mx}")
        if not {"mat_concrete_dark", "mat_pebble_dark"} <= pl["materials"]:
            errs.append(f"planter missing granite/soil materials: {sorted(pl['materials'])}")
    shrub_infos = [i for i in all_infos if i["name"].startswith("INST_ARCH_GATE_PLANTER_SHRUB_")]
    if len(shrub_infos) < 15:
        errs.append(f"planter CC0 shrub instances too few: {len(shrub_infos)}")
    shrub_max_top = 0.0
    for si in shrub_infos:
        if si["mesh"] is None:
            continue
        mname = mesh_nm(si["mesh"])
        if not mname.startswith("MASTER_cc0_shrub_"):
            errs.append(f"planter shrub {si['name']} does not reference a CC0 shrub master ({mname!r})")
            continue
        alphas = [
            str(mats[prim["material"]].get("alphaMode", "OPAQUE")).upper()
            for prim in meshes[si["mesh"]].get("primitives") or [] if "material" in prim
        ]
        if not alphas or any(a != "MASK" for a in alphas):
            errs.append(f"planter shrub {si['name']} materials are not all MASK: {alphas}")
        wb = world_bounds(si)
        if wb:
            mn, mx = wb
            shrub_max_top = max(shrub_max_top, mx[2])
            if mx[2] > 0.62 + 0.002:
                errs.append(f"planter shrub {si['name']} crown top {mx[2]:.3f} m exceeds 0.62 m world cap")
            if mn[0] < 9.25 or mx[0] > 31.75 or mn[1] < -89.82 or mx[1] > -88.60:
                errs.append(f"planter shrub {si['name']} outside planter footprint: {mn}..{mx}")
    report["planter_shrubs"] = {"count": len(shrub_infos), "max_world_top_m": round(shrub_max_top, 4)}

    # ---- 12) CC0 roof AC + CCTV camera on the guard booth
    ac = unique_node("DECOR_GATE_BOOTH_AC")
    if ac is not None:
        if not ac["mesh_name"].startswith("MASTER_cc0_exterior_aircon_unit"):
            errs.append(f"booth AC not using CC0 exterior_aircon_unit master: {ac['mesh_name']!r}")
        x, y, z = ac["translations"][0]
        if not (close(x, -17.76, 0.05) and close(y, -85.65, 0.05) and close(z, 3.78, 0.05)):
            errs.append(f"booth AC position {(round(x, 3), round(y, 3), round(z, 3))} unexpected")
    cam = unique_node("DECOR_GATE_BOOTH_CAMERA")
    if cam is not None:
        if not cam["mesh_name"].startswith("MASTER_cc0_security_camera_01"):
            errs.append(f"booth CCTV not using CC0 security_camera_01 master: {cam['mesh_name']!r}")
        x, y, z = cam["translations"][0]
        if not (close(x, -12.58, 0.05) and close(y, -88.46, 0.05) and close(z, 3.22, 0.05)):
            errs.append(f"booth CCTV position {(round(x, 3), round(y, 3), round(z, 3))} unexpected")

    # ---- 13) Walk-lane clearance assertions (actual exported collider geometry)
    def _collider_infos():
        out = []
        for i in all_infos:
            if i["mesh"] is None:
                continue
            if (i["name"].startswith("COLLIDE_GATE_") or i["name"].startswith("COLLIDE_POND_")
                    or i["name"].startswith("COLLIDE_PROXY_GATE_") or i["name"].startswith("GROUND_POND_")):
                out.append(i)
        return out

    # West gate / turnstile lane centre line x = -10.3 with 0.36 m player radius, y -91.5..-84.0, z 0.06..2.2.
    lane_min = (-10.3 - 0.36, -91.5, 0.06)
    lane_max = (-10.3 + 0.36, -84.0, 2.20)
    # Legacy merged fence/garbage/back-gate mesh has a campus-wide AABB: verify it by vertices only.
    LANE_AABB_EXEMPT = {"COLLIDE_GATE_AND_FENCE"}
    lane_intruders = []

    def _verts_in_box(info: dict, bmin, bmax) -> bool:
        pts = mesh_positions(info["mesh"])
        for m in info["worlds"]:
            for p in pts:
                bx, by, bz = _gltf_to_blender(m, p)
                if bmin[0] < bx < bmax[0] and bmin[1] < by < bmax[1] and bmin[2] < bz < bmax[2]:
                    return True
        return False

    for i in _collider_infos():
        wb = world_bounds(i)
        if wb and i["name"] not in LANE_AABB_EXEMPT:
            mn, mx = wb
            if all(mn[k] < lane_max[k] and mx[k] > lane_min[k] for k in range(3)):
                lane_intruders.append(i["name"])
                continue
        if _verts_in_box(i, lane_min, lane_max):
            lane_intruders.append(i["name"])
    if lane_intruders:
        errs.append(f"colliders intersect west pedestrian lane centre corridor: {sorted(set(lane_intruders))}")
    # Guard booth east open bay x [-14.6, -12.9], y [-88.4, -84.0], z 0..2.2: zero geometry vertices inside.
    bay_min = (-14.59, -88.39, 0.01)
    bay_max = (-12.91, -84.01, 2.19)
    bay_intruders = [i["name"] for i in _collider_infos() if _verts_in_box(i, bay_min, bay_max)]
    if bay_intruders:
        errs.append(f"guard booth east bay obstructed by: {sorted(set(bay_intruders))}")

    # ---- 14) Budgets (historical Module 2 snapshot; enforced under Phase 3 ceiling)
    delta = expanded_tris - MODULE2_BASELINE_EXTERIOR_EXPANDED_TRIS
    if expanded_tris > PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(f"module2 exterior expanded tris {expanded_tris:,} exceed Phase 3 cap {PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:,}")
    if nbytes - lightmap_payload(doc)[0] > PHASE3_MAX_EXTERIOR_BYTES:
        errs.append(f"exterior GLB {nbytes / (1024 * 1024):.2f} MiB exceeds Phase 3 raw 23 MiB budget")

    report["budget"] = {
        "baseline_exterior_expanded_tris": MODULE2_BASELINE_EXTERIOR_EXPANDED_TRIS,
        "exterior_expanded_tris": expanded_tris,
        "delta_expanded_tris": delta,
        "delta_cap_expanded_tris": MODULE2_MAX_DELTA_EXPANDED_TRIS,
        "exterior_limit_expanded_tris": MODULE2_MAX_EXTERIOR_EXPANDED_TRIS,
        "exterior_bytes": nbytes,
        "exterior_mib": round(nbytes / (1024 * 1024), 3),
        "exterior_limit_bytes": MODULE2_MAX_EXTERIOR_BYTES,
        "total_cap_expanded_tris": MODULE2_MAX_TOTAL_EXPANDED_TRIS,
    }
    return report, errs


def _plain_node_world_bounds(doc: dict, bin_data: bytes, worlds: dict[int, list[float]], name: str):
    """World-space AABB (Blender metres) of exactly one plain (non-instanced) mesh node."""
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    hits = []
    for ni, world in worlds.items():
        node = nodes[ni]
        if str(node.get("name") or "") != name:
            continue
        mi = node.get("mesh")
        if mi is None or not (0 <= mi < len(meshes)):
            continue
        mn = [float("inf")] * 3
        mx = [float("-inf")] * 3
        for prim in meshes[mi].get("primitives") or []:
            pos_idx = (prim.get("attributes") or {}).get("POSITION")
            if pos_idx is None:
                continue
            for p in _read_accessor(doc, bin_data, pos_idx):
                bx, by, bz = _gltf_to_blender(world, p)
                if bx < mn[0]:
                    mn[0] = bx
                if by < mn[1]:
                    mn[1] = by
                if bz < mn[2]:
                    mn[2] = bz
                if bx > mx[0]:
                    mx[0] = bx
                if by > mx[1]:
                    mx[1] = by
                if bz > mx[2]:
                    mx[2] = bz
        if mx[0] >= mn[0]:
            hits.append((tuple(mn), tuple(mx)))
    if len(hits) != 1:
        return None
    return hits[0]


def audit_r2_w1b_exterior(doc: dict, records: list[dict], nbytes: int, expanded_tris: int, bin_data: bytes) -> tuple[dict, list[str]]:
    """Round 2 Wave 1-B §1.2-§1.4 exterior structure audit: 2F east bridge, 5# annex,
    7# elevated terrace paths (12-step grand stairs, east return stair, gym gym-stair)
    and 8# west double-door steps."""
    errs: list[str] = []
    worlds = _scene_world_matrices(doc)
    report: dict = {"required_nodes": list(R2_W1B_STRUCTURE_NODES), "node_status": {}, "bounds": {}}
    present_count = 0
    for name in R2_W1B_STRUCTURE_NODES:
        hits = [r for r in records if r["name"] == name]
        if len(hits) != 1:
            errs.append(
                f"r2 w1b missing required exterior structure node {name} "
                f"(found {len(hits)}, expected exactly 1 plain world-baked mesh node)"
            )
            report["node_status"][name] = {"present": False, "found": len(hits)}
            continue
        rec = hits[0]
        status = {
            "present": True, "tris": rec["tris"], "ext": rec["ext"], "materials": rec["materials"],
        }
        if rec["ext"]:
            errs.append(f"r2 w1b {name} must be a plain world-baked node (EXT_mesh_gpu_instancing found)")
        if rec["tris"] <= 0:
            errs.append(f"r2 w1b {name} has zero triangles")
        wb = _plain_node_world_bounds(doc, bin_data, worlds, name)
        if wb is None:
            errs.append(f"r2 w1b {name} world bounds unavailable (mesh POSITION missing or duplicated)")
        else:
            mn, mx = wb
            status["bounds"] = {"min": [round(v, 4) for v in mn], "max": [round(v, 4) for v in mx]}
            report["bounds"][name] = status["bounds"]
        report["node_status"][name] = status
        present_count += 1
    report["present_count"] = present_count

    def _chk_bounds(name: str, mn, mx, checks: list[tuple[int, str, float, float]]) -> None:
        """checks = [(axis_idx, 'min'|'max', lo, hi)]: coordinate must lie inside [lo, hi]."""
        labels = ("X", "Y", "Z")
        for axis, kind, lo, hi in checks:
            val = mn[axis] if kind == "min" else mx[axis]
            if not (lo <= val <= hi):
                errs.append(
                    f"r2 w1b {name} {kind} {labels[axis]} {val:.3f} not in expected "
                    f"[{lo:.2f}, {hi:.2f}]"
                )

    b = report["bounds"]
    if "GROUND_BRIDGE_EAST" in b:
        mn, mx = b["GROUND_BRIDGE_EAST"]["min"], b["GROUND_BRIDGE_EAST"]["max"]
        _chk_bounds("GROUND_BRIDGE_EAST (2F continuous east bridge)", mn, mx, [
            (0, "min", 72.2, 72.85), (0, "max", 76.35, 77.0),
            (1, "min", -54.35, -53.65), (1, "max", 64.15, 64.85),
            (2, "min", 3.35, 3.75), (2, "max", 5.15, 5.45),
        ])
    if "COLLIDE_PROXY_BRIDGE_GUARD" in b:
        mn, mx = b["COLLIDE_PROXY_BRIDGE_GUARD"]["min"], b["COLLIDE_PROXY_BRIDGE_GUARD"]["max"]
        _chk_bounds("COLLIDE_PROXY_BRIDGE_GUARD (bridge side glass railing)", mn, mx, [
            (0, "min", 71.8, 72.8), (0, "max", 76.4, 77.4),
            (1, "min", -54.5, -53.5), (1, "max", 64.0, 65.0),
            (2, "min", 3.2, 3.9), (2, "max", 6.2, 6.8),
        ])
    if "COLLIDE_ANNEX_B2" in b:
        mn, mx = b["COLLIDE_ANNEX_B2"]["min"], b["COLLIDE_ANNEX_B2"]["max"]
        _chk_bounds("COLLIDE_ANNEX_B2 (5# east annex X80..96 Y45..53)", mn, mx, [
            (0, "min", 79.5, 80.3), (0, "max", 95.7, 96.7),
            (1, "min", 44.6, 45.4), (1, "max", 52.6, 53.5),
            (2, "min", -0.6, 0.05), (2, "max", 4.6, 5.3),
        ])
    if "GROUND_NW_TERRACE" in b:
        mn, mx = b["GROUND_NW_TERRACE"]["min"], b["GROUND_NW_TERRACE"]["max"]
        _chk_bounds("GROUND_NW_TERRACE (Z=2.725 top surface)", mn, mx, [
            (0, "min", -90.95, -90.05), (0, "max", -13.95, -13.05),
            (1, "min", 62.65, 63.45), (1, "max", 90.35, 91.15),
            (2, "min", 2.60, 2.85), (2, "max", 2.60, 2.85),
        ])
    if "GROUND_NW_STEPS" in b:
        mn, mx = b["GROUND_NW_STEPS"]["min"], b["GROUND_NW_STEPS"]["max"]
        _chk_bounds("GROUND_NW_STEPS (12-step grand stairs X-75..-65 Y59.33..63.05)", mn, mx, [
            (0, "min", -75.45, -74.55), (0, "max", -65.45, -64.55),
            (1, "min", 58.95, 59.65), (1, "max", 62.75, 63.45),
            (2, "min", 0.85, 1.25), (2, "max", 2.65, 2.85),
        ])
    if "GROUND_NW_STAIR_E" in b:
        mn, mx = b["GROUND_NW_STAIR_E"]["min"], b["GROUND_NW_STAIR_E"]["max"]
        _chk_bounds("GROUND_NW_STAIR_E (east-edge return stair X-17..-13.5 Y71..78)", mn, mx, [
            (0, "min", -17.45, -16.55), (0, "max", -14.05, -13.05),
            (1, "min", 70.65, 71.35), (1, "max", 77.75, 78.35),
            (2, "min", -0.15, 0.60), (2, "max", 2.65, 2.85),
        ])
    if "GROUND_NW_STAIR_GYM" in b:
        mn, mx = b["GROUND_NW_STAIR_GYM"]["min"], b["GROUND_NW_STAIR_GYM"]["max"]
        _chk_bounds("GROUND_NW_STAIR_GYM (gym inclined stair X-69.5..-53.5 -> top landing)", mn, mx, [
            (0, "min", -69.95, -69.05), (0, "max", -53.75, -47.35),
            (1, "min", 64.35, 65.25), (1, "max", 66.85, 67.65),
            (2, "min", 2.60, 3.10), (2, "max", 7.10, 7.35),
        ])
    if "GROUND_E_HALL_STEPS" in b:
        mn, mx = b["GROUND_E_HALL_STEPS"]["min"], b["GROUND_E_HALL_STEPS"]["max"]
        _chk_bounds("GROUND_E_HALL_STEPS (8# west door 2 steps + landing)", mn, mx, [
            (0, "min", 78.85, 79.35), (0, "max", 79.85, 80.50),
            (1, "min", 17.65, 17.95), (1, "max", 20.05, 20.35),
            (2, "min", 0.12, 0.20), (2, "max", 0.26, 0.34),
        ])
    report["expanded_tris_new_structures"] = sum(
        v.get("tris", 0) for v in report["node_status"].values() if v.get("present")
    )
    report["exterior_expanded_tris"] = expanded_tris
    report["exterior_bytes"] = nbytes
    return report, errs


def audit_module3_exterior(doc: dict, nbytes: int, expanded_tris: int, bin_data: bytes, layout: dict | None) -> tuple[dict, list[str]]:
    """Stage 2 Module 3 audit: back gate, east pergola corridor, exhibition easels & budgets."""
    errs: list[str] = []
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    worlds = _scene_world_matrices(doc)

    infos_by_name: dict[str, list[dict]] = {}
    all_infos: list[dict] = []
    for ni, world in worlds.items():
        node = nodes[ni]
        name = str(node.get("name") or "")
        mi = node.get("mesh")
        info = {
            "idx": ni, "name": name, "mesh": mi, "ext": False, "count": 0, "tris": 0,
            "world": world,
        }
        if mi is not None and 0 <= mi < len(meshes):
            info["tris"] = mesh_triangle_count(doc, meshes[mi])
            gpu = (node.get("extensions") or {}).get("EXT_mesh_gpu_instancing")
            if isinstance(gpu, dict):
                info["ext"] = True
                attrs = gpu.get("attributes") or {}
                tr = _read_accessor(doc, bin_data, attrs["TRANSLATION"])
                info["count"] = len(tr)
            else:
                info["count"] = 1
        all_infos.append(info)
        if name:
            infos_by_name.setdefault(name, []).append(info)

    def req_node(name: str, expect_ext: bool | None = None, expect_count: int | None = None) -> dict | None:
        lst = infos_by_name.get(name, [])
        if len(lst) != 1:
            errs.append(f"module3 expected exactly 1 node {name!r}, found {len(lst)}")
            return None
        info = lst[0]
        if info["mesh"] is None:
            errs.append(f"module3 node {name!r} has no mesh")
            return None
        if expect_ext is True and not info["ext"]:
            errs.append(f"module3 node {name!r} must use EXT_mesh_gpu_instancing")
        if expect_ext is False and info["ext"]:
            errs.append(f"module3 node {name!r} must NOT use EXT_mesh_gpu_instancing")
        if expect_count is not None and info["count"] != expect_count:
            errs.append(f"module3 node {name!r} expected count={expect_count}, got {info['count']}")
        return info

    # Colliders must never use GPU instancing
    for i in all_infos:
        if i["ext"] and (i["name"].startswith("COLLIDE_") or i["name"].startswith("GROUND_")):
            errs.append(f"module3 collision/probe mesh must not be GPU-instanced: {i['name']}")

    # Required Back Gate nodes
    for nm in (
        "GROUND_BGATE_APRON", "GROUND_BACK_WALK", "GROUND_BGATE_LAWN",
        "COLLIDE_BGATE_WEST_PIER", "COLLIDE_BGATE_BOOTH_BASE", "COLLIDE_BGATE_BOOTH_WALL",
        "DECOR_BGATE_BOOTH", "DECOR_BGATE_DRAIN", "DECOR_BGATE_MOTOR", "DECOR_BGATE_BOOM",
        "DECOR_BGATE_CURB", "COLLIDE_BACK_BOULDER", "DECOR_BACK_BOULDER_TEXT",
        "COLLIDE_BACK_GATE_CANOPY", "DECOR_BACK_GATE_CANOPY",
        "COLLIDE_PROXY_BGATE_GLASS_N", "COLLIDE_PROXY_BGATE_GLASS_W",
        "COLLIDE_PROXY_BGATE_MOTOR", "COLLIDE_PROXY_BGATE_XGATE", "COLLIDE_PROXY_BGATE_BOOM",
    ):
        req_node(nm, expect_ext=False)
    for k in range(5):
        req_node(f"COLLIDE_PROXY_BGATE_TURN_{k}", expect_ext=False)
    for k in range(4):
        req_node(f"COLLIDE_PROXY_BGATE_BALL_{k}", expect_ext=False)
    turn = req_node("INST_ARCH_BGATE_TURNSTILE", expect_ext=True, expect_count=5)
    bay = req_node("INST_ARCH_BGATE_BAY", expect_ext=True, expect_count=10)
    ball = req_node("INST_ARCH_BGATE_BALL", expect_ext=True, expect_count=4)

    # Required East Pergola & Exhibition nodes
    req_node("COLLIDE_PERGOLA_PILLARS", expect_ext=False)
    req_node("DECOR_PERGOLA_ROOF", expect_ext=False)
    req_node("DECOR_CORRIDOR_EHALL_EDGE", expect_ext=False)
    rafter = req_node("INST_ARCH_PERGOLA_RAFTER", expect_ext=True)
    if rafter is not None and rafter["count"] < 100:
        errs.append(f"module3 INST_ARCH_PERGOLA_RAFTER count {rafter['count']} < 100")
    tie = req_node("INST_ARCH_PERGOLA_TIE", expect_ext=True, expect_count=20)
    easel_a = req_node("INST_ARCH_EASEL_A", expect_ext=True, expect_count=2)
    easel_b = req_node("INST_ARCH_EASEL_B", expect_ext=True, expect_count=2)
    for k in range(4):
        req_node(f"COLLIDE_PROXY_CORRIDOR_EASEL_{k}", expect_ext=False)

    # Round 2 Wave 1-B §1.4: continuous 2F east bridge deck (top surface only).
    # X 72.50..76.70 (axis 74.60), Y -54.00..64.50, Z 5.30 (south ramp top) -> 4.27 (mid)
    # -> 3.55 (north ramp end). Only the top surface is GROUND_BRIDGE_*; the legacy
    # DECOR_PERGOLA_ROOF (ground-level red grille) is never used as the bridge walkway.
    bridge_bounds_report = None
    bridge_node = req_node("GROUND_BRIDGE_EAST", expect_ext=False)
    if bridge_node is not None:
        wb = _plain_node_world_bounds(doc, bin_data, worlds, "GROUND_BRIDGE_EAST")
        if wb is None:
            errs.append("module3 GROUND_BRIDGE_EAST world bounds unavailable (missing/duplicated mesh POSITION)")
        else:
            bmn, bmx = wb
            bridge_bounds_report = {
                "min": [round(v, 4) for v in bmn], "max": [round(v, 4) for v in bmx],
            }

            def _in(v: float, lo: float, hi: float) -> bool:
                return lo <= v <= hi

            if not (_in(bmn[0], 72.2, 72.85) and _in(bmx[0], 76.35, 77.0)):
                errs.append(
                    f"module3 GROUND_BRIDGE_EAST X span {bmn[0]:.3f}..{bmx[0]:.3f} != ~72.50..76.70"
                )
            if not (_in(bmn[1], -54.35, -53.65) and _in(bmx[1], 64.15, 64.85)):
                errs.append(
                    f"module3 GROUND_BRIDGE_EAST Y span {bmn[1]:.3f}..{bmx[1]:.3f} != "
                    f"~-54.00..64.50 (bridge not continuous)"
                )
            if not (_in(bmn[2], 3.35, 3.75) and _in(bmx[2], 5.15, 5.45)):
                errs.append(
                    f"module3 GROUND_BRIDGE_EAST Z span {bmn[2]:.3f}..{bmx[2]:.3f} != ~3.55..5.30"
                )

    # Budgets (historical Module 3 snapshot; enforced under Phase 3 ceiling)
    delta = expanded_tris - MODULE3_BASELINE_EXTERIOR_EXPANDED_TRIS
    if expanded_tris > PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(f"module3 exterior expanded tris {expanded_tris:,} exceed Phase 3 cap {PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:,}")
    if nbytes - lightmap_payload(doc)[0] > PHASE3_MAX_EXTERIOR_BYTES:
        errs.append(f"module3 exterior GLB {nbytes / (1024 * 1024):.2f} MiB exceeds Phase 3 raw 23 MiB cap")

    m3_infos = [i for i in all_infos if any(i["name"].startswith(p) for p in MODULE3_PREFIXES)]
    report = {
        "node_count": len(m3_infos),
        "module3_nodes_expanded_tris": sum(i["tris"] * i["count"] for i in m3_infos),
        "bgate_turnstiles": turn["count"] if turn else 0,
        "bgate_bays": bay["count"] if bay else 0,
        "bgate_balls": ball["count"] if ball else 0,
        "pergola_rafters": rafter["count"] if rafter else 0,
        "pergola_ties": tie["count"] if tie else 0,
        "easels": (easel_a["count"] if easel_a else 0) + (easel_b["count"] if easel_b else 0),
        "bridge_bounds": bridge_bounds_report,
        "budget": {
            "baseline_exterior_expanded_tris": MODULE3_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_expanded_tris": expanded_tris,
            "delta_expanded_tris": delta,
            "delta_cap_expanded_tris": MODULE3_MAX_DELTA_EXPANDED_TRIS,
            "exterior_limit_expanded_tris": MODULE3_MAX_EXTERIOR_EXPANDED_TRIS,
            "exterior_bytes": nbytes,
            "exterior_mib": round(nbytes / (1024 * 1024), 3),
            "exterior_limit_bytes": MODULE3_MAX_EXTERIOR_BYTES,
            "total_cap_expanded_tris": MODULE3_MAX_TOTAL_EXPANDED_TRIS,
        },
    }
    return report, errs


def audit_module4_exterior(doc: dict, nbytes: int, expanded_tris: int, bin_data: bytes, layout: dict | None) -> tuple[dict, list[str]]:
    """Stage 2 Module 4 audit: Deer Garden pavilion, gull-wing rostrum, bleachers & flagpole dais."""
    errs: list[str] = []
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    mats = doc.get("materials") or []
    images = doc.get("images") or []
    worlds = _scene_world_matrices(doc)

    infos_by_name: dict[str, list[dict]] = {}
    all_infos: list[dict] = []
    for ni, world in worlds.items():
        node = nodes[ni]
        name = str(node.get("name") or "")
        mi = node.get("mesh")
        info = {"idx": ni, "name": name, "mesh": mi, "ext": False, "count": 0, "tris": 0, "world": world}
        if mi is not None and 0 <= mi < len(meshes):
            info["tris"] = mesh_triangle_count(doc, meshes[mi])
            gpu = (node.get("extensions") or {}).get("EXT_mesh_gpu_instancing")
            if isinstance(gpu, dict):
                info["ext"] = True
                tr = _read_accessor(doc, bin_data, (gpu.get("attributes") or {})["TRANSLATION"])
                info["count"] = len(tr)
            else:
                info["count"] = 1
        all_infos.append(info)
        if name:
            infos_by_name.setdefault(name, []).append(info)

    def req_node(name: str, expect_ext: bool | None = None, expect_count: int | None = None) -> dict | None:
        lst = infos_by_name.get(name, [])
        if len(lst) != 1:
            errs.append(f"module4 expected exactly 1 node {name!r}, found {len(lst)}")
            return None
        info = lst[0]
        if info["mesh"] is None:
            errs.append(f"module4 node {name!r} has no mesh")
            return None
        if expect_ext is True and not info["ext"]:
            errs.append(f"module4 node {name!r} must use EXT_mesh_gpu_instancing")
        if expect_ext is False and info["ext"]:
            errs.append(f"module4 node {name!r} must NOT use EXT_mesh_gpu_instancing")
        if expect_count is not None and info["count"] != expect_count:
            errs.append(f"module4 node {name!r} expected count={expect_count}, got {info['count']}")
        return info

    # Colliders / ground probes must never be GPU-instanced
    for i in all_infos:
        if i["ext"] and (i["name"].startswith("COLLIDE_") or i["name"].startswith("GROUND_")):
            errs.append(f"module4 collision/probe mesh must not be GPU-instanced: {i['name']}")

    # Required Deer Garden Pavilion nodes
    for nm in (
        "GROUND_DEER_PAVILION", "GROUND_DEER_PATH",
        "COLLIDE_PAVILION_COLUMNS", "COLLIDE_PROXY_PAVILION_BENCH_W", "COLLIDE_PROXY_PAVILION_BENCH_E",
        "DECOR_PAVILION_BENCHES", "DECOR_PAVILION_SIGNAGE", "DECOR_DEER_PAVILION_CANOPY",
        "DECOR_DEER_STEPPING_STONES",
    ):
        req_node(nm, expect_ext=False)
    rafters = req_node("INST_ARCH_PAVILION_RAFTER", expect_ext=True, expect_count=40)
    lanterns = req_node("INST_ARCH_PAVILION_LANTERN", expect_ext=True, expect_count=2)

    # Required Rostrum / Stairs / Bleachers nodes
    for nm in (
        "COLLIDE_ROSTRUM_PODIUM", "COLLIDE_PROXY_ROSTRUM_BASE", "GROUND_ROSTRUM_DECK",
        "DECOR_ROSTRUM_DETAILS", "DECOR_ROSTRUM_CANOPY_ROOF", "COLLIDE_ROSTRUM_COLUMNS",
        "GROUND_ROSTRUM_STAIRS", "GROUND_ROSTRUM_TIERS",
        "COLLIDE_PROXY_ROSTRUM_GLASS_E", "COLLIDE_PROXY_ROSTRUM_GLASS_N",
        "COLLIDE_PROXY_ROSTRUM_GLASS_S", "COLLIDE_PROXY_ROSTRUM_GLASS_W",
        "COLLIDE_PROXY_ROSTRUM_DESK",
        "COLLIDE_PROXY_ROSTRUM_PA_N", "COLLIDE_PROXY_ROSTRUM_PA_S",
        "COLLIDE_PROXY_ROSTRUM_RAIL_N", "COLLIDE_PROXY_ROSTRUM_RAIL_S",
    ):
        req_node(nm, expect_ext=False)
    posts = req_node("INST_ARCH_ROSTRUM_POST", expect_ext=True, expect_count=26)
    chairs = req_node("INST_ARCH_ROSTRUM_CHAIR", expect_ext=True, expect_count=6)
    rails = req_node("INST_ARCH_ROSTRUM_RAIL", expect_ext=True, expect_count=20)

    # Required Flagpole Dais nodes (locked to livingWorld.ts!)
    for nm in (
        "GROUND_FLAG_PLATFORM", "DECOR_FLAG_PLATFORM",
        "DECOR_FLAG_SHAFT_BLUE", "DECOR_FLAG_SHAFT_CHINA", "DECOR_FLAG_SHAFT_WHITE",
        "COLLIDE_PROXY_FLAG_PARAPET",
        "COLLIDE_PROXY_FLAG_POLE_BLUE", "COLLIDE_PROXY_FLAG_POLE_CHINA", "COLLIDE_PROXY_FLAG_POLE_WHITE",
    ):
        req_node(nm, expect_ext=False)
    for bi in range(4):
        req_node(f"COLLIDE_PROXY_FLAG_BOLLARD_{bi}", expect_ext=False)

    # Material name lock for atmosphere.ts
    mat_names = {str(m.get("name") or "") for m in mats}
    for req_mat in ("mat_rostrum_led", "mat_lamp_glow"):
        if req_mat not in mat_names:
            errs.append(f"module4 required material missing: {req_mat!r}")

    # Image count cap rolled up to Phase 4 Stage 2 ceiling
    if len(images) - lightmap_payload(doc)[1] > PHASE4_STAGE2_MAX_IMAGES:
        errs.append(f"exterior image count {len(images)} exceeds Phase 4 Stage 2 cap {PHASE4_STAGE2_MAX_IMAGES}")

    # Verify flagpole shaft tops match livingWorld.ts lock (blue/china/white -> 14.85 / 16.55 / 14.85 + orb top 15.10 / 16.80 / 15.10)
    for pname, exp_orb_top in (("BLUE", 15.10), ("CHINA", 16.80), ("WHITE", 15.10)):
        info = infos_by_name.get(f"DECOR_FLAG_SHAFT_{pname}", [None])[0]
        if info and info["mesh"] is not None:
            pts = []
            for prim in meshes[info["mesh"]].get("primitives") or []:
                pos_idx = (prim.get("attributes") or {}).get("POSITION")
                if pos_idx is not None:
                    for p in _read_accessor(doc, bin_data, pos_idx):
                        pts.append(_gltf_to_blender(info["world"], p))
            if pts:
                max_z = max(p[2] for p in pts)
                if abs(max_z - exp_orb_top) > 0.02:
                    errs.append(f"module4 flagpole {pname} max_z {max_z:.3f} != expected {exp_orb_top:.3f}")

    # Budgets rolled up to Phase 3 ceiling
    delta = expanded_tris - MODULE4_BASELINE_EXTERIOR_EXPANDED_TRIS
    if expanded_tris > PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(f"exterior expanded tris {expanded_tris:,} exceed Phase 3 cap {PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:,}")
    if nbytes - lightmap_payload(doc)[0] > PHASE3_MAX_EXTERIOR_BYTES:
        errs.append(f"exterior GLB {nbytes / (1024 * 1024):.2f} MiB exceeds Phase 3 raw 23.0 MiB cap")

    m4_infos = [i for i in all_infos if any(i["name"].startswith(p) for p in MODULE4_PREFIXES)]
    report = {
        "node_count": len(m4_infos),
        "module4_nodes_expanded_tris": sum(i["tris"] * i["count"] for i in m4_infos),
        "images": len(images),
        "pavilion_rafters": rafters["count"] if rafters else 0,
        "pavilion_lanterns": lanterns["count"] if lanterns else 0,
        "rostrum_posts": posts["count"] if posts else 0,
        "rostrum_chairs": chairs["count"] if chairs else 0,
        "rostrum_rails": rails["count"] if rails else 0,
        "budget": {
            "baseline_exterior_expanded_tris": MODULE4_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_expanded_tris": expanded_tris,
            "delta_expanded_tris": delta,
            "delta_cap_expanded_tris": MODULE4_MAX_DELTA_EXPANDED_TRIS,
            "exterior_limit_expanded_tris": MODULE4_MAX_EXTERIOR_EXPANDED_TRIS,
            "exterior_bytes": nbytes,
            "exterior_mib": round(nbytes / (1024 * 1024), 3),
            "exterior_limit_bytes": MODULE4_MAX_EXTERIOR_BYTES + lightmap_payload(doc)[0],
            "lightmap_payload_bytes": lightmap_payload(doc)[0],
            "total_cap_expanded_tris": MODULE4_MAX_TOTAL_EXPANDED_TRIS,
        },
    }
    return report, errs


def audit_file(path: Path, label: str, expect_interior: bool, layout: dict | None, interior_id: str | None = None) -> dict:
    doc, nbytes, errors, bin_data = parse_glb(path)
    accessors = doc.get("accessors") or []
    meshes = doc.get("meshes") or []
    nodes = doc.get("nodes") or []
    scenes = doc.get("scenes") or []
    scene_idx = doc.get("scene", 0)
    scene = scenes[scene_idx] if scenes and 0 <= scene_idx < len(scenes) else {}

    mesh_tris = [mesh_triangle_count(doc, m) for m in meshes]

    # Traverse reachable nodes from the active scene roots.
    reachable: list[int] = []
    visited: set[int] = set()
    stack = list(scene.get("nodes") or [])
    while stack:
        ni = stack.pop()
        if ni in visited or ni < 0 or ni >= len(nodes):
            continue
        visited.add(ni)
        reachable.append(ni)
        for ch in nodes[ni].get("children") or []:
            stack.append(ch)

    expanded_tris = 0
    plain_mesh_nodes = 0
    ext_batches = 0
    ext_instances = 0
    mesh_ref_counts: dict[int, int] = {}
    node_names: list[str] = []
    spawn_translations: list[list[float]] = []
    node_records: list[dict] = []

    for ni in reachable:
        node = nodes[ni]
        name = str(node.get("name") or "")
        node_names.append(name)
        if name == "SPAWN_MAIN":
            spawn_translations.append(list(node.get("translation", [0.0, 0.0, 0.0])))
        mi = node.get("mesh")
        if mi is None:
            continue
        if mi < 0 or mi >= len(meshes):
            errors.append(f"node {name!r} references invalid mesh {mi}")
            continue
        tris = mesh_tris[mi]
        exts = node.get("extensions") or {}
        gpu = exts.get("EXT_mesh_gpu_instancing")
        if isinstance(gpu, dict):
            attrs = gpu.get("attributes") or {}
            tr_idx = attrs.get("TRANSLATION")
            if tr_idx is None or tr_idx >= len(accessors):
                errors.append(f"EXT_mesh_gpu_instancing node {name!r} missing TRANSLATION accessor")
                continue
            count = int(accessors[tr_idx].get("count", 0))
            for ch_name in ("ROTATION", "SCALE"):
                ci = attrs.get(ch_name)
                if ci is not None:
                    if ci >= len(accessors):
                        errors.append(f"EXT channel {ch_name} accessor out of range on {name!r}")
                    elif int(accessors[ci].get("count", 0)) != count:
                        errors.append(
                            f"EXT channel {ch_name} count {accessors[ci].get('count')} != TRANSLATION count {count} on {name!r}"
                        )
            if count <= 0:
                errors.append(f"EXT_mesh_gpu_instancing node {name!r} has zero instances")
            ext_batches += 1
            ext_instances += count
            expanded_tris += tris * count
            mesh_ref_counts[mi] = mesh_ref_counts.get(mi, 0) + count
            node_records.append({
                "name": name, "mesh": mi, "tris": tris, "count": count,
                "expanded_tris": tris * count, "ext": True, "materials": prim_material_names(meshes[mi], doc),
            })
        else:
            plain_mesh_nodes += 1
            expanded_tris += tris
            mesh_ref_counts[mi] = mesh_ref_counts.get(mi, 0) + 1
            node_records.append({
                "name": name, "mesh": mi, "tris": tris, "count": 1,
                "expanded_tris": tris, "ext": False, "materials": prim_material_names(meshes[mi], doc),
            })

    unique_tris = sum(mesh_tris[mi] for mi in mesh_ref_counts.keys())
    unique_meshes_used = len(mesh_ref_counts)
    total_instance_refs = plain_mesh_nodes + ext_instances
    shared_meshes = sum(1 for refs in mesh_ref_counts.values() if refs > 1)
    shared_refs = sum(refs for refs in mesh_ref_counts.values() if refs > 1)

    # Common checks
    for name in node_names:
        if name.startswith("MASTER_"):
            errors.append(f"hidden master template leaked into package: {name!r}")
    if not meshes:
        errors.append("package contains no meshes")

    if not expect_interior:
        # Exterior checks
        interior_leaks = [n for n in node_names if n.startswith("INTERIOR_")]
        if interior_leaks:
            errors.append(f"exterior contains interior nodes: {interior_leaks[:6]}")
        if len(spawn_translations) != 1:
            errors.append(f"expected exactly 1 SPAWN_MAIN node, found {len(spawn_translations)}")
        elif layout is not None:
            bx, by, bz = layout["meta"]["spawn"]["positionBlender"]
            expected = (float(bx), float(bz), float(-by))  # Blender Z-up -> glTF Y-up
            got = spawn_translations[0]
            if len(got) != 3:
                errors.append(f"SPAWN_MAIN translation malformed: {got!r}")
            else:
                err = max(abs(float(got[k]) - expected[k]) for k in range(3))
                if err > SPAWN_TOLERANCE_M:
                    errors.append(
                        f"SPAWN_MAIN position mismatch: got {tuple(round(float(x), 4) for x in got)}, "
                        f"expected {tuple(round(x, 4) for x in expected)} (err {err:.4f} m > {SPAWN_TOLERANCE_M} m)"
                    )
        # Leaf alpha-cutout (MASK, double-sided) contract
        mask_mats = [
            m for m in (doc.get("materials") or [])
            if str(m.get("alphaMode", "OPAQUE")).upper() == "MASK"
        ]
        if not mask_mats:
            errors.append("exterior has zero MASK alpha-cutout materials (leaf cards missing?)")
        else:
            good = [
                m for m in mask_mats
                if bool(m.get("doubleSided")) and 0.0 < float(m.get("alphaCutoff", 0.5)) <= 1.0
            ]
            if not good:
                errors.append("MASK materials exist but none are doubleSided with a valid alphaCutoff")
    else:
        # Interior checks
        ground_nodes = [n for n in node_names if GROUND_RE.match(n)]
        if not ground_nodes:
            errors.append("interior missing INTERIOR_*_GROUND mesh node")
        if interior_id and interior_id in EXPECTED_INTERIORS:
            exp_ground, req_tokens = EXPECTED_INTERIORS[interior_id]
            if exp_ground not in node_names:
                errors.append(f"interior missing expected ground node {exp_ground!r} (found {ground_nodes})")
            for tok in req_tokens:
                if not any(tok.lower() in n.lower() for n in node_names):
                    errors.append(f"interior missing expected furnishing node matching {tok!r}")
        if len(spawn_translations) > 0:
            errors.append("SPAWN_MAIN leaked into interior package")
        interior_proxy_re = re.compile(
            r"^COLLIDE_PROXY_(?:INT_)?(AUD|CANTEEN|GYM|DORM|ART|CLASS|OFFICE)(?:_|$)"
        )
        leaks = []
        for n in node_names:
            if not n:
                continue
            if interior_proxy_re.match(n):
                continue
            if any(n.startswith(p) for p in INTERIOR_FORBIDDEN_PREFIXES):
                leaks.append(n)
                continue
            low = n.lower()
            if any(tok.lower() in low for tok in INTERIOR_FORBIDDEN_TOKENS):
                leaks.append(n)
        if leaks:
            errors.append(f"exterior geometry leaked into interior: {sorted(set(leaks))[:8]}")

    # Shared-mesh reuse check (applies to every package: no duplicated vertex buffers for instanced props)
    has_shared = shared_meshes > 0 or ext_batches > 0

    result = {
        "label": label,
        "bytes": nbytes,
        "nodes": len(reachable),
        "meshes": len(meshes),
        "materials": len(doc.get("materials") or []),
        "images": len(doc.get("images") or []),
        "unique_tris": unique_tris,
        "expanded_tris": expanded_tris,
        "plain_mesh_nodes": plain_mesh_nodes,
        "ext_batches": ext_batches,
        "ext_instances": ext_instances,
        "instance_refs": total_instance_refs,
        "unique_meshes_used": unique_meshes_used,
        "shared_meshes": shared_meshes,
        "shared_refs": shared_refs,
        "has_shared": has_shared,
        "errors": errors,
    }
    if not expect_interior:
        m1, m1_errs = audit_module1_exterior(doc, node_records, nbytes, expanded_tris)
        result["module1"] = m1
        errors.extend(m1_errs)
        m2, m2_errs = audit_module2_exterior(doc, nbytes, expanded_tris, bin_data, layout)
        result["module2"] = m2
        errors.extend(m2_errs)
        m3, m3_errs = audit_module3_exterior(doc, nbytes, expanded_tris, bin_data, layout)
        result["module3"] = m3
        errors.extend(m3_errs)
        m4, m4_errs = audit_module4_exterior(doc, nbytes, expanded_tris, bin_data, layout)
        result["module4"] = m4
        errors.extend(m4_errs)
        p3, p3_errs = audit_phase3_exterior(doc, node_records, nbytes, expanded_tris)
        result["phase3"] = p3
        errors.extend(p3_errs)
        p4s2, p4s2_errs = audit_phase4_stage2_exterior(doc, node_records, nbytes, expanded_tris)
        result["phase4_stage2"] = p4s2
        errors.extend(p4s2_errs)
        r2w1b, r2w1b_errs = audit_r2_w1b_exterior(doc, node_records, nbytes, expanded_tris, bin_data)
        result["r2_w1b"] = r2w1b
        errors.extend(r2w1b_errs)
    return result


def audit_phase3_exterior(doc: dict, records: list[dict], nbytes: int, expanded_tris: int) -> tuple[dict, list[str]]:
    """Route A Phase 3 audit: glazed dogleg stairwells, Meixihu skyline, ridge rings & sunlit hero camphors."""
    errs: list[str] = []
    mats = doc.get("materials") or []
    images = doc.get("images") or []
    mat_by_name = {str(m.get("name") or ""): m for m in mats}

    stair_nodes = [r for r in records if is_phase3_stair(r["name"])]
    flight_nodes = [r for r in stair_nodes if "STAIR_FLIGHT_DOGLEG" in r["name"]]
    curtain_nodes = [r for r in stair_nodes if "STAIR_CURTAIN_BAY" in r["name"]]
    entrance_nodes = [r for r in stair_nodes if "STAIR_1F_ENTRANCE" in r["name"]]
    slit_nodes = [r for r in stair_nodes if "STAIR_HALF_SLIT_WIN" in r["name"]]
    pent_nodes = [r for r in stair_nodes if "STAIR_PENTHOUSE_TRIM" in r["name"]]

    flight_instances = sum(r["count"] for r in flight_nodes)
    if not stair_nodes:
        errs.append("phase3 missing INST_ARCH_STAIR_* nodes")
    # Round 2 Wave 1-B: the legacy aggregate ">= 36 STAIR_FLIGHT_DOGLEG instances" floor is
    # replaced below by exact per-building / per-well coverage. 1# keeps 15 legacy dogleg
    # instances and each of the four teaching wings contributes 8 rebuilt dogleg groups
    # (16 instanced half-flights), giving exactly 47 groups campus-wide (>= 36 preserved).

    # Verify legacy Phase 3 coverage across B6_SOUTH_MAIN only; the four teaching wings
    # B2..B5 use the rebuilt dual dogleg stairwells audited below instead.
    for bid in MODULE1_BIDS:
        if bid in R2_TEACHING_BIDS:
            continue
        if not any(bid in r["name"] for r in flight_nodes):
            errs.append(f"phase3 missing STAIR_FLIGHT_DOGLEG coverage for {bid}")
        if not any(bid in r["name"] for r in curtain_nodes):
            errs.append(f"phase3 missing STAIR_CURTAIN_BAY coverage for {bid}")
        if not any(bid in r["name"] for r in pent_nodes):
            errs.append(f"phase3 missing STAIR_PENTHOUSE_TRIM coverage for {bid}")

    # 1# 麓山楼 (B6_SOUTH_MAIN) — 4 usable storeys. Keeps its real STAIR_CURTAIN_BAY /
    # STAIR_1F_ENTRANCE / STAIR_PENTHOUSE_TRIM / STAIR_FLIGHT_DOGLEG template, but the
    # west portal + 4 facade wells each stop after f=2 (3 storey intervals):
    # 5 wells x 3 = 15 dogleg instances; every 5-storey curtain variant ('x5') becomes 'x4'.
    b6_flight_hits = [r for r in flight_nodes if B6_SOUTH_MAIN_BID in r["name"]]
    b6_dogleg_instances = sum(r["count"] for r in b6_flight_hits)
    if b6_dogleg_instances != B6_DOGLEG_INSTANCES:
        errs.append(
            f"r2 phase3 {B6_SOUTH_MAIN_BID} transformed STAIR_FLIGHT_DOGLEG instances "
            f"{b6_dogleg_instances} != {B6_DOGLEG_INSTANCES} "
            f"(5 wells: west portal + 2 north + 2 south x 3 storey intervals, 4-floor building)"
        )
    b6_curtain_hits = [r for r in curtain_nodes if B6_SOUTH_MAIN_BID in r["name"]]
    b6_curtain_instances = sum(r["count"] for r in b6_curtain_hits)
    if b6_curtain_instances != B6_CURTAIN_BAY_INSTANCES:
        errs.append(
            f"r2 phase3 {B6_SOUTH_MAIN_BID} STAIR_CURTAIN_BAY instances {b6_curtain_instances} "
            f"!= {B6_CURTAIN_BAY_INSTANCES} (1 west portal + 2 north + 2 south facade wells)"
        )
    b6_x5_curtains = [
        r for r in b6_curtain_hits if re.search(r"x5_\d", r["name"])
    ]
    for r in b6_x5_curtains:
        errs.append(
            f"r2 phase3 {B6_SOUTH_MAIN_BID} 5-storey curtain variant still present: {r['name']}"
        )
    b6_x4_curtain_instances = sum(
        r["count"] for r in b6_curtain_hits if re.search(r"x4_\d", r["name"])
    )
    if b6_x4_curtain_instances <= 0:
        errs.append(
            f"r2 phase3 {B6_SOUTH_MAIN_BID} missing 4-storey curtain variant (x4) in STAIR_CURTAIN_BAY"
        )
    b6_entrance_instances = sum(r["count"] for r in entrance_nodes if B6_SOUTH_MAIN_BID in r["name"])
    if b6_entrance_instances <= 0:
        errs.append(f"r2 phase3 {B6_SOUTH_MAIN_BID} missing real STAIR_1F_ENTRANCE")
    b6_penthouse_instances = sum(r["count"] for r in pent_nodes if B6_SOUTH_MAIN_BID in r["name"])
    if b6_penthouse_instances <= 0:
        errs.append(f"r2 phase3 {B6_SOUTH_MAIN_BID} missing real STAIR_PENTHOUSE_TRIM")
    b6_south_main = {
        "expected_storeys": 4,
        "dogleg_instances": b6_dogleg_instances,
        "expected_dogleg_instances": B6_DOGLEG_INSTANCES,
        "dogleg_node_groups": [
            {"name": r["name"], "count": r["count"], "ext": r["ext"]} for r in b6_flight_hits
        ],
        "curtain_bay_instances": b6_curtain_instances,
        "curtain_x4_instances": b6_x4_curtain_instances,
        "curtain_x5_nodes": [r["name"] for r in b6_x5_curtains],
        "entrance_instances": b6_entrance_instances,
        "penthouse_instances": b6_penthouse_instances,
        "storey_variant_ok": bool(b6_x5_curtains == [] and b6_x4_curtain_instances > 0),
    }

    # Round 2 Wave 1-B wing audit (all four teaching wings): exact transformed-instance
    # counts for the rebuilt dual dogleg stairwells, zero legacy Phase 3 stair nodes, and
    # required ground probes.
    r2_teaching: dict[str, dict] = {}
    for bid in R2_TEACHING_BIDS:
        def _exact_nodes(expected_name: str, expected_count: int, label: str) -> list[dict]:
            hits = [r for r in records if r["name"] == expected_name]
            if len(hits) != 1:
                errs.append(f"r2 phase3 expected exactly 1 node {expected_name}, found {len(hits)}")
                if not hits:
                    return []
            for r in hits:
                if r["count"] > 1 and not r["ext"]:
                    errs.append(f"r2 phase3 multi-instance node must use EXT_mesh_gpu_instancing: {r['name']}")
            cnt = sum(r["count"] for r in hits)
            if cnt != expected_count:
                errs.append(f"r2 phase3 {label} {expected_name} instances {cnt} != {expected_count}")
            return hits

        flights: dict[str, int] = {}
        for kind in R2_FLIGHT_KINDS:
            node_name = f"INST_ARCH_STAIR_R2_FLIGHT_{kind}_{bid}"
            hits = _exact_nodes(node_name, R2_FLIGHT_INSTANCES_PER_NODE, "flight")
            flights[kind] = sum(r["count"] for r in hits)
        half_flight_total = sum(flights.values())
        dogleg_sets = half_flight_total // 2
        if half_flight_total != R2_FLIGHT_INSTANCES_PER_NODE * len(R2_FLIGHT_KINDS):
            errs.append(
                f"r2 phase3 {bid} half-flight instances {half_flight_total} != "
                f"{R2_FLIGHT_INSTANCES_PER_NODE * len(R2_FLIGHT_KINDS)}"
            )
        if dogleg_sets != R2_DOGLEG_SETS:
            errs.append(f"r2 phase3 {bid} dogleg sets {dogleg_sets} != {R2_DOGLEG_SETS}")

        north_win_name = f"INST_ARCH_STAIR_R2_NORTH_WIN_{bid}"
        north_win_hits = _exact_nodes(north_win_name, R2_NORTH_WIN_INSTANCES, "north window")
        north_win_count = sum(r["count"] for r in north_win_hits)

        penthouse_name = f"INST_ARCH_STAIR_PENTHOUSE_TRIM_{bid}"
        penthouse_hits = _exact_nodes(penthouse_name, R2_PENTHOUSE_INSTANCES, "penthouse")
        penthouse_count = sum(r["count"] for r in penthouse_hits)

        legacy_counts: dict[str, int] = {}
        for tok in R2_LEGACY_ZERO_TOKENS:
            legacy_nodes = [r for r in records if tok in r["name"] and bid in r["name"]]
            legacy_count = sum(r["count"] for r in legacy_nodes)
            legacy_counts[tok] = legacy_count
            if legacy_count != 0:
                errs.append(f"r2 phase3 {bid} legacy {tok} instances {legacy_count} != 0")

        ground_probes: dict[str, bool] = {}
        for suffix in R2_GROUND_PROBE_SUFFIXES:
            probe_name = f"GROUND_{bid}_{suffix}"
            present = any(r["name"] == probe_name for r in records)
            ground_probes[probe_name] = present
            if not present:
                errs.append(f"r2 phase3 missing required ground probe {probe_name}")

        r2_teaching[bid] = {
            "flights": flights,
            "half_flight_instances": half_flight_total,
            "dogleg_sets": dogleg_sets,
            "north_win_instances": north_win_count,
            "penthouse_instances": penthouse_count,
            "legacy_instances": legacy_counts,
            "ground_probes": ground_probes,
        }

    # Campus-wide dogleg coverage: 4 wings x 8 rebuilt groups + 1# 15 legacy groups = 47.
    r2_teaching_dogleg_total = sum(info["dogleg_sets"] for info in r2_teaching.values())
    total_dogleg_groups = r2_teaching_dogleg_total + b6_dogleg_instances
    if total_dogleg_groups < R2_MIN_TOTAL_DOGLEG_GROUPS:
        errs.append(
            f"r2 phase3 total dogleg groups {total_dogleg_groups} < {R2_MIN_TOTAL_DOGLEG_GROUPS} "
            f"(wings={r2_teaching_dogleg_total}, {B6_SOUTH_MAIN_BID}={b6_dogleg_instances})"
        )
    if total_dogleg_groups != R2_TOTAL_DOGLEG_GROUPS:
        errs.append(
            f"r2 phase3 total dogleg groups {total_dogleg_groups} != {R2_TOTAL_DOGLEG_GROUPS} "
            f"(expected 4 teaching wings x {R2_DOGLEG_SETS} + {B6_SOUTH_MAIN_BID} "
            f"{B6_DOGLEG_INSTANCES})"
        )

    # Every multi-instance stair node must use GPU instancing or share its mesh index across siblings
    stair_mesh_counts: dict[int, int] = {}
    for r in stair_nodes:
        stair_mesh_counts[r["mesh"]] = stair_mesh_counts.get(r["mesh"], 0) + r["count"]
        if r["count"] > 1 and not r["ext"]:
            errs.append(f"phase3 multi-instance stair node must use EXT_mesh_gpu_instancing: {r['name']}")

    # Skyline & ridge ring material checks
    sky_nodes = [r for r in records if r["name"] == "DECOR_SKYLINE_TOWERS"]
    if len(sky_nodes) != 1:
        errs.append(f"phase3 expected 1 DECOR_SKYLINE_TOWERS node, found {len(sky_nodes)}")
    else:
        sky_mats = set(sky_nodes[0]["materials"])
        req_sky = {
            "mat_skyline_curtain_blue",
            "mat_skyline_curtain_champagne",
            "mat_tower_facade",
            "mat_tower_facade_cool",
            "mat_hill_forest",
            "mat_mountain_mid",
            "mat_mountain_haze",
        }
        missing_sky = req_sky - sky_mats
        if missing_sky:
            errs.append(f"phase3 DECOR_SKYLINE_TOWERS missing materials: {sorted(missing_sky)}")

    # Sunlit camphor foliage card contract: MASK + doubleSided
    sun_mat = mat_by_name.get("mat_leaf_camphor_sunlit")
    if sun_mat is None:
        errs.append("phase3 missing mat_leaf_camphor_sunlit material")
    else:
        if str(sun_mat.get("alphaMode", "OPAQUE")).upper() != "MASK":
            errs.append(f"phase3 mat_leaf_camphor_sunlit alphaMode={sun_mat.get('alphaMode')!r} != MASK")
        if not bool(sun_mat.get("doubleSided")):
            errs.append("phase3 mat_leaf_camphor_sunlit must be doubleSided")
    if "mat_stair_ceiling_glow" not in mat_by_name:
        errs.append("phase3 missing mat_stair_ceiling_glow material")

    # Hero camphor instance check
    hero_camphors = [r for r in records if "camphor_hero" in r["name"] or "camphor_boulevard" in r["name"]]
    hero_inst_count = sum(r["count"] for r in hero_camphors)
    if hero_inst_count < 16:
        errs.append(f"phase3 hero camphor instances {hero_inst_count} < 16")

    raw_bytes = nbytes - lightmap_payload(doc)[0]
    delta = expanded_tris - PHASE3_BASELINE_EXTERIOR_EXPANDED_TRIS
    if expanded_tris > PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(f"phase3 exterior expanded tris {expanded_tris:,} exceed cap {PHASE3_MAX_EXTERIOR_EXPANDED_TRIS:,}")
    if raw_bytes > PHASE3_MAX_EXTERIOR_BYTES:
        errs.append(f"phase3 raw exterior bytes {raw_bytes / (1024 * 1024):.2f} MiB exceed cap 23.0 MiB")
    if len(images) - lightmap_payload(doc)[1] > PHASE4_STAGE2_MAX_IMAGES:
        errs.append(f"phase3 image count {len(images)} exceeds Stage 2 rolled-up cap {PHASE4_STAGE2_MAX_IMAGES}")

    report = {
        "stair_nodes": len(stair_nodes),
        "stair_unique_meshes": len(stair_mesh_counts),
        "stair_flight_instances": flight_instances,
        "stair_curtain_instances": sum(r["count"] for r in curtain_nodes),
        "stair_entrance_instances": sum(r["count"] for r in entrance_nodes),
        "stair_half_slit_instances": sum(r["count"] for r in slit_nodes),
        "stair_penthouse_instances": sum(r["count"] for r in pent_nodes),
        "stair_expanded_tris": sum(r["expanded_tris"] for r in stair_nodes),
        "r2_teaching": r2_teaching,
        "b6_south_main": b6_south_main,
        "r2_teaching_dogleg_groups": r2_teaching_dogleg_total,
        "total_dogleg_groups": total_dogleg_groups,
        "expected_total_dogleg_groups": R2_TOTAL_DOGLEG_GROUPS,
        "skyline_tris": sum(r["expanded_tris"] for r in sky_nodes),
        "skyline_materials": sorted(sky_nodes[0]["materials"]) if sky_nodes else [],
        "hero_camphor_instances": hero_inst_count,
        "images": len(images),
        "budget": {
            "baseline_exterior_expanded_tris": PHASE3_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_expanded_tris": expanded_tris,
            "delta_expanded_tris": delta,
            "delta_cap_expanded_tris": PHASE3_MAX_DELTA_EXPANDED_TRIS,
            "exterior_limit_expanded_tris": PHASE3_MAX_EXTERIOR_EXPANDED_TRIS,
            "exterior_bytes": nbytes,
            "raw_exterior_bytes": raw_bytes,
            "exterior_mib": round(nbytes / (1024 * 1024), 3),
            "exterior_limit_bytes": PHASE3_MAX_EXTERIOR_BYTES + lightmap_payload(doc)[0],
            "total_cap_expanded_tris": PHASE3_MAX_TOTAL_EXPANDED_TRIS,
        },
    }
    return report, errs


def audit_phase4_stage2_exterior(doc: dict, records: list[dict], nbytes: int, expanded_tris: int) -> tuple[dict, list[str]]:
    """Route A Phase 4 Stage 2 audit: KHR_texture_transform sports detail, dual-sided MASK foliage, 5 CC0 props & recycling bins."""
    errs: list[str] = []
    mats = doc.get("materials") or []
    images = doc.get("images") or []
    mat_by_name = {str(m.get("name") or ""): m for m in mats}

    # 1) Verify baseColorTexture stays 1x1 untouched while normalTexture has expected KHR_texture_transform.scale
    detail_report: dict[str, dict] = {}
    for mname, (eu, ev) in PHASE4_STAGE2_DETAIL_UV_SCALES.items():
        mat = mat_by_name.get(mname)
        if mat is None:
            errs.append(f"phase4_stage2 missing material {mname!r}")
            continue
        pbr = mat.get("pbrMetallicRoughness") or {}
        base_tex = pbr.get("baseColorTexture") or {}
        base_tf = (base_tex.get("extensions") or {}).get("KHR_texture_transform")
        if base_tf and base_tf.get("scale") not in (None, [1, 1], [1.0, 1.0]):
            errs.append(f"phase4_stage2 {mname} baseColorTexture must remain 1x1, got scale={base_tf.get('scale')}")
        nor_tex = mat.get("normalTexture") or {}
        if "index" not in nor_tex:
            errs.append(f"phase4_stage2 {mname} missing normalTexture")
            nor_scale = None
        else:
            nor_tf = (nor_tex.get("extensions") or {}).get("KHR_texture_transform") or {}
            nor_scale = nor_tf.get("scale")
            if not (isinstance(nor_scale, list) and len(nor_scale) == 2
                    and abs(float(nor_scale[0]) - eu) < 0.05 and abs(float(nor_scale[1]) - ev) < 0.05):
                errs.append(f"phase4_stage2 {mname} normalTexture scale {nor_scale!r} != expected {[eu, ev]}")
        detail_report[mname] = {"base_transform": base_tf, "normal_scale": nor_scale}

    # 2) Verify 5 new CC0 assets and recycling_bin_pair are present & instanced
    asset_counts: dict[str, int] = {}
    for aid in PHASE4_STAGE2_NEW_CC0_ASSETS:
        hits = [r for r in records if aid in r["name"]]
        cnt = sum(r["count"] for r in hits)
        asset_counts[aid] = cnt
        if cnt <= 0:
            errs.append(f"phase4_stage2 missing CC0 asset instances for {aid!r}")
    bin_hits = [r for r in records if "recycling_bin_pair" in r["name"]]
    bin_cnt = sum(r["count"] for r in bin_hits)
    asset_counts["recycling_bin_pair"] = bin_cnt
    if bin_cnt < 6:
        errs.append(f"phase4_stage2 recycling_bin_pair instances {bin_cnt} < 6")

    # 3) Verify fern_02 and calathea_orbifolia_01 export as double-sided MASK foliage
    foliage_check: dict[str, dict] = {}
    for aid in ("fern_02", "calathea_orbifolia_01"):
        hits = [r for r in records if aid in r["name"]]
        mat_names = sorted({m for r in hits for m in r["materials"]})
        if not mat_names:
            errs.append(f"phase4_stage2 {aid} has no materials on exported nodes")
            continue
        good = []
        for mn in mat_names:
            mobj = mat_by_name.get(mn)
            if mobj and str(mobj.get("alphaMode", "OPAQUE")).upper() == "MASK" and bool(mobj.get("doubleSided")):
                good.append(mn)
        if not good:
            errs.append(f"phase4_stage2 {aid} missing double-sided MASK material (mats={mat_names})")
        foliage_check[aid] = {"materials": mat_names, "mask_double_sided": good}

    # 4) Verify Stage 2 budgets (including lightmap-adjusted image count)
    lm_bytes, lm_imgs = lightmap_payload(doc)
    non_lm_images = len(images) - lm_imgs
    raw_bytes = nbytes - lm_bytes
    if expanded_tris > PHASE4_STAGE2_MAX_EXTERIOR_EXPANDED_TRIS:
        errs.append(
            f"phase4_stage2 exterior expanded tris {expanded_tris:,} exceed cap {PHASE4_STAGE2_MAX_EXTERIOR_EXPANDED_TRIS:,}"
        )
    if nbytes > PHASE4_STAGE2_MAX_EXTERIOR_BYTES:
        errs.append(
            f"phase4_stage2 exterior bytes {nbytes / (1024 * 1024):.2f} MiB exceed cap 25.0 MiB"
        )
    if non_lm_images > PHASE4_STAGE2_MAX_IMAGES:
        errs.append(
            f"phase4_stage2 non-lightmap image count {non_lm_images} (total {len(images)}) exceeds cap {PHASE4_STAGE2_MAX_IMAGES}"
        )

    return {
        "detail_materials": detail_report,
        "asset_counts": asset_counts,
        "foliage_mask_check": foliage_check,
        "images_total": len(images),
        "images_non_lightmap": non_lm_images,
        "budget": {
            "baseline_exterior_expanded_tris": PHASE4_STAGE2_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_expanded_tris": expanded_tris,
            "delta_expanded_tris": expanded_tris - PHASE4_STAGE2_BASELINE_EXTERIOR_EXPANDED_TRIS,
            "exterior_limit_expanded_tris": PHASE4_STAGE2_MAX_EXTERIOR_EXPANDED_TRIS,
            "exterior_bytes": nbytes,
            "raw_exterior_bytes": raw_bytes,
            "exterior_mib": round(nbytes / (1024 * 1024), 3),
            "exterior_limit_bytes": PHASE4_STAGE2_MAX_EXTERIOR_BYTES,
            "total_cap_expanded_tris": PHASE4_STAGE2_MAX_TOTAL_EXPANDED_TRIS,
        },
    }, errs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit the 8 split V2 GLB packages")
    parser.add_argument("--json", dest="json_out", default=None, help="Optional path to write the audit summary JSON")
    args = parser.parse_args(argv)

    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    expected_files: list[tuple[str, Path, bool, str | None]] = [("campus_exterior.glb", EXTERIOR_FILE, False, None)]
    for iid in INTERIOR_IDS:
        expected_files.append((f"interiors/{iid}.glb", INTERIORS_DIR / f"{iid}.glb", True, iid))

    global_errors: list[str] = []
    results: list[dict] = []

    for label, path, is_interior, interior_id in expected_files:
        if not path.is_file():
            global_errors.append(f"MISSING package: {label} ({path})")
            continue
        try:
            res = audit_file(path, label, is_interior, layout, interior_id=interior_id)
        except Exception as exc:  # noqa: BLE001
            global_errors.append(f"{label}: GLB parse/audit failed: {exc}")
            continue
        # Hard size budget
        limit = MAX_INTERIOR_BYTES if is_interior else MAX_EXTERIOR_BYTES
        if res["bytes"] > limit:
            res["errors"].append(
                f"size {res['bytes'] / (1024 * 1024):.2f} MiB exceeds limit {limit / (1024 * 1024):.0f} MiB"
            )
        res["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if is_interior and interior_id:
            exp_sha = MODULE2_INTERIOR_SHA256.get(interior_id)
            if exp_sha and res["sha256"] != exp_sha:
                res["errors"].append(
                    f"interior SHA-256 changed vs Module 1 baseline: {res['sha256'][:12]} != {exp_sha[:12]}"
                )
        if not res["has_shared"] and not is_interior:
            res["errors"].append("exterior has no shared-mesh reuse or EXT_mesh_gpu_instancing")
        # A package only needs shared reuse when it actually places repeated meshes;
        # all-unique legacy rooms (e.g. canteen/dorm) legitimately have none.
        if res["instance_refs"] > res["unique_meshes_used"] and res["shared_meshes"] == 0:
            res["errors"].append(
                f"mesh referenced {res['instance_refs']} times across {res['unique_meshes_used']} meshes without sharing"
            )
        results.append(res)

    total_unique = sum(r["unique_tris"] for r in results)
    total_expanded = sum(r["expanded_tris"] for r in results)
    total_bytes = sum(r["bytes"] for r in results)
    total_ext_instances = sum(r["ext_instances"] for r in results)
    total_ext_batches = sum(r["ext_batches"] for r in results)

    if total_expanded > MAX_TOTAL_EXPANDED_TRIS:
        global_errors.append(
            f"total expanded tris {total_expanded:,} exceed hard ceiling {MAX_TOTAL_EXPANDED_TRIS:,}"
        )
    if total_expanded > PHASE3_MAX_TOTAL_EXPANDED_TRIS:
        global_errors.append(
            f"8-pack total expanded tris {total_expanded:,} exceed Phase 3 cap {PHASE3_MAX_TOTAL_EXPANDED_TRIS:,}"
        )

    header = (
        f"{'file':26s} {'MiB':>7s} {'nodes':>6s} {'meshes':>6s} {'uniqTris':>9s} "
        f"{'expTris':>9s} {'extBatch':>8s} {'extInst':>8s} {'sharedMesh':>10s}  status"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        status = "OK" if not r["errors"] else "FAIL"
        print(
            f"{r['label']:26s} {r['bytes'] / (1024 * 1024):7.2f} {r['nodes']:6d} {r['meshes']:6d} "
            f"{r['unique_tris']:9d} {r['expanded_tris']:9d} {r['ext_batches']:8d} {r['ext_instances']:8d} "
            f"{r['shared_meshes']:10d}  {status}"
        )
        for err in r["errors"]:
            print(f"    ! {r['label']}: {err}")
    print("-" * len(header))
    print(
        f"TOTAL files={len(results)}/{len(expected_files)} size={total_bytes / (1024 * 1024):.2f} MiB "
        f"uniqueTris={total_unique:,} expandedTris={total_expanded:,}/{MAX_TOTAL_EXPANDED_TRIS:,} "
        f"extBatches={total_ext_batches} extInstances={total_ext_instances} "
        f"plainMeshNodes={sum(r['plain_mesh_nodes'] for r in results)} "
        f"sharedMeshRefs={sum(r['shared_refs'] for r in results)}"
    )
    if total_expanded > TARGET_TOTAL_EXPANDED_TRIS:
        print(
            f"NOTE: expanded tris {total_expanded:,} exceed the {TARGET_TOTAL_EXPANDED_TRIS:,} target "
            f"(hard ceiling {MAX_TOTAL_EXPANDED_TRIS:,}) — document reasons if intentional."
        )
    ext_res = next((r for r in results if r["label"] == "campus_exterior.glb"), None)
    if ext_res and "module1" in ext_res:
        m1 = ext_res["module1"]
        ia = m1["inst_arch"]
        bd = m1["budget"]
        print(
            f"MODULE1 inst_arch: nodes={ia['total_nodes']} meshes={ia['unique_meshes']} instances={ia['total_instances']} "
            f"extBatches={ia['ext_batches']} extInst={ia['ext_instances']} plainNodes={ia['plain_nodes']} "
            f"uniqueTris={ia['unique_tris']:,} expandedTris={ia['expanded_tris']:,}"
        )
        print(
            f"MODULE1 budget: exterior={bd['exterior_mib']:.2f} MiB/{bd['exterior_limit_bytes'] / (1024 * 1024):.0f} MiB "
            f"expandedTris={bd['exterior_expanded_tris']:,} delta={bd['delta_expanded_tris']:+,} "
            f"cap=+{bd['delta_cap_expanded_tris']:,}"
        )
        print(
            "MODULE1 categories: "
            + ", ".join(f"{k}={v['expanded_tris']:,}({v['instances']}x)" for k, v in ia["by_category"].items())
        )
        print(
            f"MODULE1 legacy corridor_gallery: nodes={len(m1['legacy_corridor_gallery']['nodes'])} "
            f"materials={len(m1['legacy_corridor_gallery']['materials'])} images={len(m1['legacy_corridor_gallery']['images'])}"
        )
    if ext_res and "module2" in ext_res:
        m2 = ext_res["module2"]
        bd2 = m2["budget"]
        print(
            f"MODULE2 budget: exterior={bd2['exterior_mib']:.2f} MiB/{bd2['exterior_limit_bytes'] / (1024 * 1024):.0f} MiB "
            f"expandedTris={bd2['exterior_expanded_tris']:,} delta={bd2['delta_expanded_tris']:+,} "
            f"cap=+{bd2['delta_cap_expanded_tris']:,} limit={bd2['exterior_limit_expanded_tris']:,} "
            f"8packCap={bd2['total_cap_expanded_tris']:,}"
        )
        print(
            f"MODULE2 nodes={m2.get('node_count')} nodesExpandedTris={m2.get('module2_nodes_expanded_tris', 0):,} "
            f"fins={len(m2.get('fins', {}))} turnstiles={m2.get('turnstiles', {}).get('instances', 0)} "
            f"posts={m2.get('gate_posts', {}).get('instances', 0)} xBays={m2.get('gate_x_bays', {}).get('instances', 0)} "
            f"xBars={m2.get('gate_x_bars', {}).get('instances', 0)} bollards={m2.get('bollards', {}).get('instances', 0)} "
            f"nozzles={m2.get('nozzles', {}).get('instances', 0)} mottoTextTris={m2.get('motto_text', {}).get('tris', 0)} "
            f"shrubs={m2.get('planter_shrubs', {}).get('count', 0)}"
        )
        if "water" in m2:
            w = m2["water"]
            print(
                f"MODULE2 water: reflectingTris={w['reflecting_tris']} z={w['reflecting_z']} area={w['reflecting_area_m2']}m2 "
                f"morningTris={w['morning_tris']} z={w['morning_z']}"
            )
        if "motto_text" in m2:
            print(f"MODULE2 motto text: {m2['motto_text']}")
        if "turnstiles" in m2:
            print(f"MODULE2 turnstiles: {m2['turnstiles']}")
        if "pond_rim" in m2:
            print(f"MODULE2 pond rim: {m2['pond_rim']}")
    if ext_res and "module3" in ext_res:
        m3 = ext_res["module3"]
        bd3 = m3["budget"]
        print(
            f"MODULE3 budget: exterior={bd3['exterior_mib']:.2f} MiB/{bd3['exterior_limit_bytes'] / (1024 * 1024):.1f} MiB "
            f"expandedTris={bd3['exterior_expanded_tris']:,} delta={bd3['delta_expanded_tris']:+,} "
            f"cap=+{bd3['delta_cap_expanded_tris']:,} limit={bd3['exterior_limit_expanded_tris']:,} "
            f"8packCap={bd3['total_cap_expanded_tris']:,}"
        )
        print(
            f"MODULE3 nodes={m3.get('node_count')} nodesExpandedTris={m3.get('module3_nodes_expanded_tris', 0):,} "
            f"turnstiles={m3.get('bgate_turnstiles')} bays={m3.get('bgate_bays')} balls={m3.get('bgate_balls')} "
            f"rafters={m3.get('pergola_rafters')} ties={m3.get('pergola_ties')} easels={m3.get('easels')}"
        )
    if ext_res and "module4" in ext_res:
        m4 = ext_res["module4"]
        bd4 = m4["budget"]
        print(
            f"MODULE4 budget: exterior={bd4['exterior_mib']:.2f} MiB/{bd4['exterior_limit_bytes'] / (1024 * 1024):.1f} MiB "
            f"expandedTris={bd4['exterior_expanded_tris']:,} delta={bd4['delta_expanded_tris']:+,} "
            f"cap=+{bd4['delta_cap_expanded_tris']:,} limit={bd4['exterior_limit_expanded_tris']:,} "
            f"8packCap={bd4['total_cap_expanded_tris']:,} images={m4['images']}"
        )
        print(
            f"MODULE4 nodes={m4.get('node_count')} nodesExpandedTris={m4.get('module4_nodes_expanded_tris', 0):,} "
            f"rafters={m4.get('pavilion_rafters')} lanterns={m4.get('pavilion_lanterns')} "
            f"posts={m4.get('rostrum_posts')} chairs={m4.get('rostrum_chairs')} rails={m4.get('rostrum_rails')}"
        )
    if ext_res and "phase3" in ext_res:
        p3 = ext_res["phase3"]
        bdp = p3["budget"]
        print(
            f"PHASE3 budget: exterior={bdp['exterior_mib']:.2f} MiB (raw {bdp['raw_exterior_bytes'] / (1024 * 1024):.2f}/23.0 MiB) "
            f"expandedTris={bdp['exterior_expanded_tris']:,} delta={bdp['delta_expanded_tris']:+,} "
            f"cap=+{bdp['delta_cap_expanded_tris']:,} limit={bdp['exterior_limit_expanded_tris']:,} "
            f"8packCap={bdp['total_cap_expanded_tris']:,} images={p3['images']}"
        )
        print(
            f"PHASE3 assets: stairFlights={p3['stair_flight_instances']} stairCurtains={p3['stair_curtain_instances']} "
            f"stairEntrances={p3['stair_entrance_instances']} halfSlits={p3['stair_half_slit_instances']} "
            f"penthouses={p3['stair_penthouse_instances']} stairTris={p3['stair_expanded_tris']:,} "
            f"skylineTris={p3['skyline_tris']:,} heroCamphors={p3['hero_camphor_instances']}"
        )
        for bid, info in p3.get("r2_teaching", {}).items():
            print(
                f"PHASE3 R2 wing {bid}: halfFlights={info['half_flight_instances']} "
                f"doglegSets={info['dogleg_sets']} northWins={info['north_win_instances']} "
                f"penthouses={info['penthouse_instances']} "
                f"legacyZero={all(v == 0 for v in info['legacy_instances'].values())} "
                f"groundProbes={sum(1 for v in info['ground_probes'].values() if v)}/{len(info['ground_probes'])}"
            )
        b6 = p3.get("b6_south_main") or {}
        if b6:
            print(
                f"PHASE3 B6_SOUTH_MAIN (4-storey): doglegInstances={b6.get('dogleg_instances')}/{b6.get('expected_dogleg_instances')} "
                f"curtainBays={b6.get('curtain_bay_instances')} x4={b6.get('curtain_x4_instances')} "
                f"x5Nodes={len(b6.get('curtain_x5_nodes') or [])} entrances={b6.get('entrance_instances')} "
                f"penthouses={b6.get('penthouse_instances')}"
            )
        print(
            f"PHASE3 R2 total dogleg groups: {p3.get('total_dogleg_groups')}/"
            f"{p3.get('expected_total_dogleg_groups')} "
            f"(wings={p3.get('r2_teaching_dogleg_groups')})"
        )
    if ext_res and "phase4_stage2" in ext_res:
        s2 = ext_res["phase4_stage2"]
        bds = s2["budget"]
        print(
            f"PHASE4_S2 budget: exterior={bds['exterior_mib']:.2f}/25.0 MiB (raw {bds['raw_exterior_bytes'] / (1024 * 1024):.2f} MiB) "
            f"expandedTris={bds['exterior_expanded_tris']:,}/{bds['exterior_limit_expanded_tris']:,} "
            f"delta={bds['delta_expanded_tris']:+,} images={s2['images_total']} (nonLM={s2['images_non_lightmap']}/{PHASE4_STAGE2_MAX_IMAGES})"
        )
        print(f"PHASE4_S2 assets: {s2['asset_counts']}")
    if ext_res and "r2_w1b" in ext_res:
        w1b = ext_res["r2_w1b"]
        print(
            f"R2_W1B structures: {w1b.get('present_count')}/{len(R2_W1B_STRUCTURE_NODES)} present "
            f"tris={w1b.get('expanded_tris_new_structures', 0):,}"
        )
        for nm in R2_W1B_STRUCTURE_NODES:
            st = (w1b.get("node_status") or {}).get(nm) or {}
            bd = st.get("bounds")
            if st.get("present") and bd:
                mn, mx = bd["min"], bd["max"]
                print(
                    f"  {nm}: min=({mn[0]:.2f},{mn[1]:.2f},{mn[2]:.2f}) "
                    f"max=({mx[0]:.2f},{mx[1]:.2f},{mx[2]:.2f}) tris={st.get('tris')}"
                )
            else:
                print(f"  {nm}: MISSING")
    for g in global_errors:
        print(f"GLOBAL ERROR: {g}")
    failed = bool(global_errors) or any(r["errors"] for r in results) or len(results) != len(expected_files)
    print("VERIFY_EXPORTS:", "FAIL" if failed else "PASS")

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(
                {
                    "passed": not failed,
                    "total_unique_tris": total_unique,
                    "total_expanded_tris": total_expanded,
                    "total_bytes": total_bytes,
                    "total_ext_instances": total_ext_instances,
                    "total_ext_batches": total_ext_batches,
                    "files": results,
                    "module1": ext_res.get("module1") if ext_res else None,
                    "module2": ext_res.get("module2") if ext_res else None,
                    "module3": ext_res.get("module3") if ext_res else None,
                    "module4": ext_res.get("module4") if ext_res else None,
                    "phase3": ext_res.get("phase3") if ext_res else None,
                    "phase4_stage2": ext_res.get("phase4_stage2") if ext_res else None,
                    "r2_w1b": ext_res.get("r2_w1b") if ext_res else None,
                    "global_errors": global_errors,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
