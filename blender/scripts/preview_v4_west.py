"""Independent V4.1 geometry preview. Run via Blender -b --factory-startup -P."""
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender/generators"))
from v4_west import BUILDINGS, SAMPLE, compile_slice, read_inputs

OUT = ROOT / ".cache/campus/v4-west"
OUT.mkdir(parents=True, exist_ok=True)
glb = OUT / "west.glb"
plan = compile_slice(*read_inputs())
bid = plan["building"]
bpy.ops.wm.read_factory_settings(use_empty=True)
expected = {}
materials = {}
for key, shade in (("wall", 0.64), ("floor", 0.42), ("rail", 0.16)):
    mat = bpy.data.materials.new(key)
    mat.diffuse_color = (shade, shade, shade, 1)
    materials[key] = mat


def mesh(name, bottom, material, height=0):
    # A bare walkable quad is the sole probe. Boxes never supply probe bottoms.
    vertices = list(bottom)
    faces = [(0, 1, 2, 3)]
    if height:
        vertices.extend((x, y, z+height) for x, y, z in bottom)
        faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
        if name.endswith((".slab.hall", ".slab.landing", ".slab.room")):
            # Floor quads already cover the walkable top. Avoid coplanar faces.
            faces.pop()
        faces.extend((i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4))
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(materials[material])
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    expected[name] = (sorted(vertices), material, len(faces)*2)


def rect(x, y, u, v, z):
    return [(x,y,z), (u,y,z), (u,v,z), (x,v,z)]


for key, ((x,y,z), (u,v,w)) in plan["solids"].items():
    prefix = "DECOR" if ".slab." in key else "COLLIDE"
    mesh(f"{prefix}_{bid}_{key}", rect(x,y,u,v,z), "wall", w-z)

for key, coords in plan["surfaces"].items():
    tag = "DECK"
    if key.startswith("entry."):
        tag = "STEPS"
    elif key.startswith("well."):
        tag = "STAIR_W"
    elif key.endswith(".landing"):
        tag = "LANDING"
    mesh(f"GROUND_{bid}_{tag}_{key}", rect(*coords), "floor")

# Thin solid bands show baseline direction and landing closures in section.
# These are diagnostic guides only. Final handrails and blockers belong to V4.2.
for key, ((x,y,z), (u,v,w)) in plan["railBaselines"].items():
    dx, dy = (0.02, 0) if x == u else (0, 0.02)
    corners = [(x-dx,y-dy,z), (x+dx,y+dy,z), (u+dx,v+dy,w), (u-dx,v-dy,w)]
    if (v-y)*dx < (u-x)*dy:
        corners.reverse()
    mesh(f"DECOR_{bid}_{key}", [(a,b,c+0.95) for a,b,c in corners], "rail", 0.05)

bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True,
                          export_draco_mesh_compression_enable=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb))
actual = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
if actual.keys() != expected.keys():
    raise ValueError(f"GLB part mismatch: {actual.keys() ^ expected.keys()}")
for name, (verts, material, triangles) in expected.items():
    obj = actual[name]
    points = sorted(set(tuple(obj.matrix_world @ v.co) for v in obj.data.vertices))
    if len(points) != len(verts) or any(abs(a-b) > 1e-5 for p,q in zip(points, verts)
                                        for a,b in zip(p,q)):
        raise ValueError(f"{name}: displaced vertices")
    if len(obj.data.loop_triangles) != triangles or obj.active_material.name != material:
        raise ValueError(f"{name}: triangle or material mismatch")
    if name.startswith("GROUND_") and any(f.normal.z < 0.999 for f in obj.data.polygons):
        raise ValueError(f"{name}: inverted probe")

report = dict(blender=bpy.app.version_string, meshes=len(actual),
              triangles=sum(item[2] for item in expected.values()),
              sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (BUILDINGS, SAMPLE, glb)})
(OUT / "west.json").write_text(json.dumps(dict(report=report, plan=plan), indent=2), encoding="utf-8")
print(json.dumps(report))
