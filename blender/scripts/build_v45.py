"""V4.5 isolated north stair planting, nosings and teaching gallery mullions."""
import json, math, random
from pathlib import Path
import bpy


root = Path(__file__).resolve().parents[2]
out = root/".cache/campus/v45"
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
rng = random.Random(45)
groups = {}
def mat(name, rgb):
    m = bpy.data.materials.new("V45_"+name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb,1)
    shader.inputs["Roughness"].default_value = .8
    return m
steel = mat("bronze", (.078,.085,.09))
stone = mat("sandstone", (.54,.47,.365))
edge = mat("ochre", (.72,.47,.13))
earth = mat("soil", (.095,.052,.025))
greens = [mat("leaf"+str(i), c) for i,c in enumerate([(.055,.19,.054),(.17,.32,.064),(.085,.255,.092)])]
def part(group, material, xyz, size, shrub=False):
    if shrub:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, location=xyz)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    o = bpy.context.object
    o.scale = size
    o.data.materials.append(material)
    groups.setdefault(group, []).append(o)

for bid in json.loads((root/"data/v4/wings.json").read_text()):
    plan = json.loads((out.parent/"v44"/bid/"west.json").read_text())["plan"]
    for f in range(1,5):
        z = plan["levels"][0]+f*(plan["levels"][2]-plan["levels"][0])
        for a,b in [(24.10,26.98),(27.42,30.18),(30.62,34.58),(35.02,42.08),
                    (42.52,49.58),(50.02,57.08),(57.52,64.08),(64.52,68.40)]:
            count = math.ceil((b-a)/1.55)
            for i in range(1,count):
                part("DECOR_V45_GALLERY",steel,(a+(b-a)*i/count,plan["south"]-.95,z+.56),(.035,.052,1.06))
for i in range(10):
    part("DECOR_V45_NOSING",edge,(-12,56+i*.45+.055,.90+(i+1)*.145+.003),(4.2,.055,.005))
for x in (-15.1,-8.9):
    for y,z in [(55.13,.90),(64.1,2.725)]:
        part("COLLIDE_V45_PLANTERS",stone,(x,y,z+.22),(.92,1.5,.44))
        part("DECOR_V45_GREEN",earth,(x,y,z+.448),(.81,1.39,.024))
        for i in range(7):
            part("DECOR_V45_GREEN",rng.choice(greens),(x+(-1)**i*.14,y-.51+i*.17,z+.55),
                 (.27,.29,rng.uniform(.22,.42)),True)
for name, parts in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    parts[0].name = name
bpy.ops.export_scene.gltf(filepath=str(out/"north.glb"),export_format="GLB",export_yup=True)
