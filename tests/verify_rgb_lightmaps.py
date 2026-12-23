"""Verify baked RGB data survives Draco packaging, including per-primitive UV2."""
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def verify(path: Path) -> None:
    blob = path.read_bytes()
    size = struct.unpack_from("<I", blob, 12)[0]
    doc = json.loads(blob[20:20 + size])
    binary = memoryview(blob)[28 + size:]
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


if __name__ == "__main__":
    for folder in ("assets", "dist"):
        verify(Path(folder) / "models" / "campus_exterior.glb")
