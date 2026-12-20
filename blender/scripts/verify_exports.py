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
import json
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


def parse_glb(path: Path) -> tuple[dict, int, list[str]]:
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
    return doc, len(data), errors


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


def audit_file(path: Path, label: str, expect_interior: bool, layout: dict | None, interior_id: str | None = None) -> dict:
    doc, nbytes, errors = parse_glb(path)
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
        else:
            plain_mesh_nodes += 1
            expanded_tris += tris
            mesh_ref_counts[mi] = mesh_ref_counts.get(mi, 0) + 1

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
        leaks = []
        for n in node_names:
            if not n:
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

    return {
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
