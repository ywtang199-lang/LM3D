"""Build the eight streamed room packages without touching the exterior or V4.4."""
import json
import sys
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"blender/scripts"))
from build_campus import export_package
from generators.arch_profiles import ArchMesh
from generators.v4_classroom import furnish

out = root/".cache/campus/v45"
bpy.ops.wm.open_mainfile(filepath=str(root/"blender/scenes/campus_v2.blend"))
mats = {m.name.removeprefix("mat_"):m for m in bpy.data.materials}
for key,color in [("board_rail",(.17,.20,.21,1)),("classroom_smartboard",(1,1,1,1))]:
    mat=bpy.data.materials.new("mat_v45_"+key)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    shader=nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=color
    shader.inputs["Roughness"].default_value=.91
    shader.inputs["Specular IOR Level"].default_value=.12
    if key=="classroom_smartboard":
        tex=nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(out/"board.png"))
        mat.node_tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
    mats[key]=mat

for bid in json.loads((root/"data/v4/wings.json").read_text()):
    plan=json.loads((out.parent/"v44"/bid/"west.json").read_text())["plan"]
    folder=out/bid
    (folder/"tmp").mkdir(parents=True,exist_ok=True)
    for level in ("F1","F2"):
        art=ArchMesh("DECOR_V43_"+level,())
        proxy=ArchMesh("COLLIDE_PROXY_V43_"+level,())
        furnish(plan,level,art,proxy,mats)
        parts=[]
        for mesh in (art,proxy):
            obj=bpy.data.objects.new(mesh.name,mesh.finish(tri_limit=10000))
            bpy.context.scene.collection.objects.link(obj)
            parts.append(obj)
        bpy.context.view_layer.update()
        name=f"west-{level}.glb"
        export_package(name,folder/name,parts,folder/"tmp",dict(image_format="WEBP",gpu_instances=False,draco=False))
        for obj in parts:
            bpy.data.objects.remove(obj,do_unlink=True)
