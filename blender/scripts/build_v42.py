"""Build only the sandbox exterior from the current north-revision Blender scene."""
import json
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender/scripts"))
from build_campus import export_package, collect_package_objects, EXTERIOR_ROOT_COLLECTIONS
from generators.arch_profiles import ArchMesh
from generators.v4_west import compile_slice, read_inputs
from generators.v4_classroom import furnish

wing = sys.argv[sys.argv.index("--wing")+1] if "--wing" in sys.argv else None
stream = "--v43" in sys.argv or wing is not None
OUT = ROOT / ".cache/campus" / ("v43" if stream else "v42")
details = {}
plan = compile_slice(*read_inputs(wing))
bid = plan["building"]
levels = plan["levels"]
rise = levels[2]-levels[0]
if wing:
    OUT = OUT.parent/"v44"/bid
elif plan != json.loads((OUT.parent/"v4-west/west.json").read_text(encoding="utf8"))["plan"]:
    raise ValueError("Regenerate preview_v4_west.py for the current plan first")
bpy.ops.wm.open_mainfile(filepath=str(ROOT/"blender/scenes/campus_v2.blend"))
col = bpy.data.collections["Buildings"]
mats = {m.name.removeprefix("mat_"): m for m in bpy.data.materials}
tile, white, dark = (mats[k] for k in ("int_tile_floor", "int_wall_white", "metal_dark"))
wood = mats["corridor_door_wood"]
decor = ArchMesh("DECOR_V42_CLASS", ())
walls = ArchMesh("COLLIDE_V42_CLASS", ())
floor = ArchMesh(f"GROUND_{bid}_V42_CLASS", ())
proxy = ArchMesh("COLLIDE_PROXY_V42_CLASS", ())


def link(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def remove_parts(obj, predicate, count):
    """Select disconnected solids by bounds; never edit a shared master."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    unseen, removed = set(bm.verts), []
    while unseen:
        part = {unseen.pop()}
        stack = list(part)
        while stack:
            v = stack.pop()
            for edge in v.link_edges:
                other = edge.other_vert(v)
                if other in unseen:
                    unseen.remove(other)
                    part.add(other)
                    stack.append(other)
        axes = list(zip(*(v.co for v in part)))
        lo, hi = ([round(fn(axis), 4) for axis in axes] for fn in (min, max))
        if predicate(lo, hi):
            removed.append((lo, hi))
            bmesh.ops.delete(bm, geom=list(part), context="VERTS")
    if len(removed) != count:
        raise ValueError(f"Unexpected base scene: {obj.name} matched {removed}")
    bm.to_mesh(obj.data)
    bm.free()
    return removed


def bake_nodes(obj, setup):
    group = bpy.data.node_groups.new(obj.name, "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        group.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    src = group.nodes.new("NodeGroupInput")
    dest = group.nodes.new("NodeGroupOutput")
    end = setup(group.nodes.new, group.links.new, src.outputs[0])
    group.links.new(end, dest.inputs[0])
    mod = obj.modifiers.new("V42", "NODES")
    mod.node_group = group
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    result = bpy.data.meshes.new_from_object(evaluated)
    if not result.polygons:
        raise ValueError(f"{obj.name}: empty GN result")
    obj.modifiers.clear()
    obj.data = result


def window_pair(tag, key):
    # Reuse the detailed reveal, mullions and sill. Clear glazing replaces the
    # simulated room reflection only where there is a real room behind it.
    instances = []
    for i in range(2):
        hole = plan["openings"][f"F{i+1}.{key}"]
        x, _, z = hole["anchor"]
        y = hole["bounds"][int(tag == "N")][1]
        obj, = [o for o in col.objects if o.name.startswith(f"INST_ARCH_WIN_R2_{tag}_{bid}_")
                and (o.location.x-x)**2+(o.location.y-y)**2+(o.location.z-z)**2 < 1e-6]
        instances.append(obj)
    a, b = instances
    a.data = a.data.copy()
    a.data.materials[a.data.materials.find("mat_glass_blue")] = mats["glass_rail"]
    a.name = f"DECOR_V42_WINDOW_{tag}"
    bpy.data.objects.remove(b, do_unlink=True)
    count = len(a.data.polygons)

    def array(new, connect, geometry):
        points = new("GeometryNodeMeshLine")
        points.inputs["Count"].default_value = 2
        points.inputs["Offset"].default_value = (0, 0, rise)
        place = new("GeometryNodeInstanceOnPoints")
        connect(points.outputs[0], place.inputs["Points"])
        connect(geometry, place.inputs["Instance"])
        realize = new("GeometryNodeRealizeInstances")
        connect(place.outputs[0], realize.inputs[0])
        return realize.outputs[0]

    bake_nodes(a, array)
    if len(a.data.polygons) != count*2 or not a.data.uv_layers:
        raise ValueError("Window array lost faces or UV")


def classroom(level):
    x, y, u, v, z = plan["surfaces"][level+".room"]
    ceiling = z+rise-plan["slabThickness"]
    (a, front, _), (b, back, head) = plan["openings"][level+".door"]["bounds"]
    old, = [o for o in col.objects if o.name.startswith(f"INST_ARCH_DOOR_R2_WOOD_{bid}_")
            and abs(o.location.x-(a+b)/2)<.001 and abs(o.location.z-z)<.001]
    bpy.data.objects.remove(old, do_unlink=True)
    # Label the existing round stair plaque, using the bundled Blender font.
    badge, = [o for o in col.objects if o.name.startswith(f"INST_ARCH_STAIR_R2_PLAQUE_{bid}_")
              and abs(o.location.x-x+.10)<.001 and abs(o.location.z-z-2.45)<.001]
    text = bpy.data.curves.new("V42_level", "FONT")
    text.body, text.size = level[1]+"F", .25
    text.align_x = text.align_y = "CENTER"
    text.materials.append(white)
    label = link("DECOR_V42_LEVEL_"+level, text)
    label.location = badge.location.copy()
    label.location.y -= .055
    label.rotation_euler.x = math.pi/2
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(label.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj = link(label.name+"_mesh", mesh)
    obj.matrix_world = label.matrix_world.copy()
    bpy.data.objects.remove(label, do_unlink=True)
    for part in ("room", "door.threshold"):
        l, s, r, n, h = plan["surfaces"][level+"."+part]
        floor.quad((l,s,h), (r,s,h), (r,n,h), (l,n,h), tile)
    walls.proxy_box(*plan["solids"][level+".eastWall"], white)
    decor.proxy_box((x,y,ceiling), (u,v,z+rise-.005), mats["int_ceiling_grid"])
    # Interior paint over the existing brick lining. Leave both real openings clear.
    decor.quad((x+.002,y,z),(x+.002,v,z),(x+.002,v,ceiling),(x+.002,y,ceiling),white)
    for side in ("hallWindow", "rearWindow"):
        (l,s,h), (r,n,t) = plan["openings"][level+"."+side]["bounds"]
        if side == "hallWindow":
            proxy.proxy_box((l,s+.14,h), (r,s+.17,t), dark)
        for i in range(5):
            cx = l+(r-l)*i/4
            cy = n-.04 if side == "hallWindow" else s+.04
            decor.proxy_box((cx-.02,cy-.02,h), (cx+.02,cy+.02,t), dark)
        decor.proxy_box((l,cy-.02,h+(t-h)*.62-.02), (r,cy+.02,h+(t-h)*.62+.02), dark)
    # Lining outside the clear opening. Leaf is parked flat against the return.
    for l, r in ((a-.055,a), (b,b+.055)):
        decor.proxy_box((l,front-.02,z), (r,back+.02,head), wood)
    decor.proxy_box((a-.055,front-.02,head), (b+.055,back+.02,head+.07), wood)
    decor.proxy_box((a-.05,back,z+.01), (a,back+b-a,head), wood)
    proxy.proxy_box((a-.05,back,z), (a,back+b-a,head), dark)
    decor.proxy_box((a,back+.84,z+.94), (a+.055,back+.96,z+.97), mats["int_brass"])
    if stream:
        furniture = ArchMesh("DECOR_V43_"+level, ())
        blockers = ArchMesh("COLLIDE_PROXY_V43_"+level, ())
        furnish(plan, level, furniture, blockers, mats)
        details[level] = [link(m.name, m.finish(tri_limit=10000)) for m in (furniture, blockers)]
    else:
        furnish(plan, level, decor, proxy, mats)


def stair():
    x, start, u, _ = plan["upperSlabVoid"]
    turn = plan["surfaces"]["well.turn"][1]
    left = plan["surfaces"]["well.out.01"][2]
    right = plan["surfaces"]["well.back.01"][0]
    # Replace the floor-height glass curtain and its cap with two separate
    # open balustrades. The gap remains blocked across the entire rise.
    shell = bpy.data.objects[f"COLLIDE_{bid}_SHELL"]
    remove_parts(shell, lambda lo,hi: left-.02 <= lo[0] <= left and right <= hi[0] <= right+.02
                 and lo[1] == start and hi[1] == turn and hi[2] < levels[2]+1.06, 2)
    decor.proxy_box((x,start,levels[0]-.20), (u,plan["upperSlabVoid"][3],levels[0]-.01), tile)
    for k in range(12):
        step = plan["surfaces"][f"well.back.{k+1:02}"]
        proxy.proxy_box((left,step[1],levels[0]), (right,step[3],step[4]+1.05), dark)
    verts, edges = [], []
    for leg, edge in (("out","east"), ("back","west")):
        (rx,sy,sz), (_,ey,ez) = plan["railBaselines"][leg+"."+edge]
        wall_edge = "west" if leg == "out" else "east"
        wx = plan["railBaselines"][leg+"."+wall_edge][0][0]
        for q in (.08,.35,.65,.92):
            y, z = sy+(ey-sy)*q, sz+(ez-sz)*q+.95
            decor.cylinder((x if leg=="out" else u,y,z-.06), (wx,y,z-.06),
                           .016,.016,dark,segments=8,cap=True)
            decor.cylinder((wx,y,z-.06), (wx,y,z), .016,.016,dark,segments=8,cap=True)
        # Keep the wooden top and wall-side steel rail of the existing flight.
        # Lower rails and pickets attach to their actual nosing line.
        for h in (.38,.72):
            idx = len(verts)
            for q in (.12/(turn-start), 1-.12/(turn-start)):
                verts.append((rx,sy+(ey-sy)*q,sz+(ez-sz)*q+h))
            edges.append((idx,idx+1))
        for k in range(12):
            q = (k+.5)/12
            cy = sy+(ey-sy)*q
            bottom = plan["surfaces"][f"well.{leg}.{k+1:02}"][4]
            decor.cylinder((rx,cy,bottom-.008),(rx,cy,sz+(ez-sz)*q+1.05),
                           .013,.013,dark,segments=6,cap=True)
    # Continuous timber return joining the two inner rails at the half landing.
    mid = levels[1]+1.05
    for leg, edge, sign in (("out","east",-1), ("back","west",1)):
        rx = plan["railBaselines"][leg+"."+edge][0][0]
        decor.cylinder((rx,turn-.12,mid+sign*.12*(rise/2)/(turn-start)), (rx,turn,mid),
                       .028,.028,mats["wood_trim"],segments=8,cap=True)
    decor.cylinder((left-.055,turn,mid),(right+.055,turn,mid),
                   .028,.028,mats["wood_trim"],segments=8,cap=True)
    path = bpy.data.meshes.new("V42_rail_paths")
    path.from_pydata(verts, edges, [])
    def rails(new, connect, geometry):
        curve = new("GeometryNodeMeshToCurve")
        connect(geometry, curve.inputs[0])
        profile = new("GeometryNodeCurvePrimitiveCircle")
        profile.inputs["Resolution"].default_value = 8
        profile.inputs["Radius"].default_value = .016
        sweep = new("GeometryNodeCurveToMesh")
        connect(curve.outputs[0], sweep.inputs[0])
        connect(profile.outputs[0], sweep.inputs[1])
        sweep.inputs["Fill Caps"].default_value = True
        paint = new("GeometryNodeSetMaterial")
        paint.inputs["Material"].default_value = dark
        connect(sweep.outputs[0], paint.inputs[0])
        return paint.outputs[0]
    bake_nodes(link("DECOR_V42_RAILS", path), rails)


room = plan["surfaces"]["F1.room"]
bay = plan["solids"]["F1.eastWall"][1][0]
front = plan["openings"]["F1.door"]["bounds"][0][1]
(lo, hi), = remove_parts(bpy.data.objects[f"COLLIDE_PROXY_{bid}_INFILL"],
                         lambda a,b: a[0] == room[0] and a[1] == round(front+.05,4), 1)
proxy.proxy_box((bay,lo[1],lo[2]), hi, dark)
proxy.proxy_box((lo[0],lo[1],levels[2]+rise), (bay,hi[1],hi[2]), dark)
for level in ("F1","F2"):
    classroom(level)
window_pair("N", "rearWindow")
window_pair("S", "hallWindow")
stair()
for mesh in (decor, walls, floor, proxy):
    link(mesh.name, mesh.finish(tri_limit=20000))
bpy.context.view_layer.update()
if not stream:
    shutil.copytree(ROOT/"dist", OUT/"dist", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("campus_exterior.glb"))
changed = (f"COLLIDE_PROXY_{bid}_INFILL", f"INST_ARCH_DOOR_R2_WOOD_{bid}",
           f"INST_ARCH_WIN_R2_N_{bid}", f"INST_ARCH_WIN_R2_S_{bid}")
parts = [o for o in collect_package_objects(list(EXTERIOR_ROOT_COLLECTIONS))
         if "V42" in o.name or o.name.startswith(changed)]
(OUT/"tmp").mkdir(parents=True, exist_ok=True)
export_package("west-patch.glb", OUT/"west-patch.glb", parts, OUT/"tmp",
               dict(image_format="WEBP", gpu_instances=True, draco=False))
for level, objects in details.items():
    name = f"west-{level}.glb"
    export_package(name, OUT/name, objects, OUT/"tmp",
                   dict(image_format="WEBP", gpu_instances=False, draco=False))
if wing:
    (OUT/"west.json").write_text(json.dumps({"plan": plan}, indent=2), encoding="utf8")
