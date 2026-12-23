"""Verify baked RGB GI data survives Draco packaging across exterior and all 7 interiors."""
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"]


def _load_glb(path: Path) -> tuple[dict, memoryview]:
    blob = path.read_bytes()
    size = struct.unpack_from("<I", blob, 12)[0]
    doc = json.loads(blob[20:20 + size])
    binary = memoryview(blob)[28 + size:]
    return doc, binary


def verify_exterior(path: Path) -> None:
    doc, binary = _load_glb(path)
    maps = {}
    for index, image in enumerate(doc["images"]):
        name = image.get("name")
        if name not in ("campus_ground_ao", "sample_arch_ao"):
            continue
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        with Image.open(io.BytesIO(binary[start:start + view["byteLength"]])) as bitmap:
            rgb = np.asarray(bitmap.convert("RGB"))
            spread = np.ptp(rgb, axis=2)
            assert np.percentile(spread, 95) >= 2, f"{name} lost RGB response"
            maps[index] = name
    assert len(maps) == 2
    receivers = {name: set() for name in maps.values()}
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if "material" not in prim:
                continue
            mat = doc["materials"][prim["material"]]
            if mat.get("extras", {}).get("campusIrradiance") != "rgb-linear-v1":
                continue
            slot = mat["occlusionTexture"]
            assert slot["texCoord"] == 1 and "TEXCOORD_1" in prim["attributes"]
            tex = doc["textures"][slot["index"]]
            index = tex["extensions"]["EXT_texture_webp"]["source"]
            receivers[maps[index]].add(node["name"])
    assert len(receivers["sample_arch_ao"]) >= 34
    assert "GROUND_CAMPUS" in receivers["campus_ground_ao"]
    print(path, {k: len(v) for k, v in receivers.items()})


def verify_interior(path: Path, iid: str) -> None:
    doc, binary = _load_glb(path)
    expected_name = f"interior_{iid}_gi"
    gi_index = None
    for index, image in enumerate(doc.get("images", [])):
        if image.get("name") == expected_name:
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            with Image.open(io.BytesIO(binary[start:start + view["byteLength"]])) as bitmap:
                rgb = np.asarray(bitmap.convert("RGB"))
                spread = np.ptp(rgb, axis=2)
                assert np.percentile(spread, 95) >= 2, f"{path}: {expected_name} lost RGB response"
            gi_index = index
            break
    assert gi_index is not None, f"{path}: missing {expected_name}"
    receivers = set()
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if "material" not in prim:
                continue
            mat = doc["materials"][prim["material"]]
            if mat.get("extras", {}).get("campusIrradiance") != "interior-rgb-v1":
                continue
            slot = mat["occlusionTexture"]
            assert slot["texCoord"] == 1 and "TEXCOORD_1" in prim["attributes"]
            tex = doc["textures"][slot["index"]]
            index = tex["extensions"]["EXT_texture_webp"]["source"]
            assert index == gi_index
            receivers.add(node["name"])
    assert len(receivers) >= 2, f"{path}: expected >=2 GI receivers, got {receivers}"
    print(path, sorted(receivers))


if __name__ == "__main__":
    for folder in ("assets", "dist"):
        verify_exterior(Path(folder) / "models" / "campus_exterior.glb")
        for iid in INTERIOR_IDS:
            verify_interior(Path(folder) / "models" / "interiors" / f"{iid}.glb", iid)
