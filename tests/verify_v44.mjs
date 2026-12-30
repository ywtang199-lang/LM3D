// Read deployed GLBs, including Draco and GPU instances. Keep runtime headroom separate.
import assert from "node:assert/strict";
import fs from "node:fs";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import draco from "draco3dgltf";
import { westTreeClearance } from "../scripts/west_tree_clearance.mjs";

const base = ".cache/campus/v44";
const read = file => JSON.parse(fs.readFileSync(file));
const wings = read("data/v4/wings.json");
const buildings = read("data/buildings.json").buildings;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({"draco3d.decoder":await draco.createDecoderModule()});
const report = {commit:execFileSync("git",["rev-parse","HEAD"],{encoding:"utf8"}).trim(),
  files:{}, bridges:{}, triangles:0, proxies:0, instances:0};
const modelDir = base+"/dist/models/";
const files = ["campus_exterior.glb", ...fs.readdirSync(modelDir+"interiors").map(f=>"interiors/"+f),
  ...wings.flatMap(id=>["F1","F2"].map(level=>"west-"+id+"-"+level+".glb"))];
const avatar = "../custom_models/student_avatar.glb";
if (fs.existsSync(modelDir+avatar)) files.push(avatar);
for (const file of files) {
  const bytes = fs.readFileSync(modelDir+file);
  const glb = JSON.parse(bytes.toString("utf8",20,20+bytes.readUInt32LE(12)));
  let triangles=0, proxies=0, instances=0;
  for (const n of glb.nodes) {
    if (n.mesh == null) continue;
    const attrs = n.extensions?.EXT_mesh_gpu_instancing?.attributes;
    const count = attrs ? glb.accessors[Object.values(attrs)[0]].count : 1;
    if (attrs) instances+=count;
    for (const p of glb.meshes[n.mesh].primitives) {
      assert.equal(p.mode ?? 4,4);
      const tris=glb.accessors[p.indices ?? p.attributes.POSITION].count/3*count;
      triangles+=tris;
      if (/^(COLLIDE_|GROUND_|INTERIOR_.*_GROUND)/.test(n.name)) proxies+=tris;
    }
  }
  report.files[file]={bytes:bytes.length,sha256:createHash("sha256").update(bytes).digest("hex"),triangles,proxies,instances};
  report.triangles+=triangles;
  report.proxies+=proxies;
  report.instances+=instances;
}
const root = (await io.read(modelDir+files[0])).getRoot();
westTreeClearance(root,wings.map(id=>read(base+"/"+id+"/west.json").plan));
const nodes = root.listNodes();
// Compare the decoded surfaces used by the player, independent of the tree transforms.
function collisionDigest(list) {
  const hash = createHash("sha256");
  for (const n of list.filter(n=>/^(GROUND_|COLLIDE_)/.test(n.getName()))) {
    hash.update(JSON.stringify([n.getName(),n.getWorldMatrix()]));
    for (const p of n.getMesh().listPrimitives()) {
      hash.update(p.getAttribute("POSITION").getArray());
      if (p.getIndices()) hash.update(p.getIndices().getArray());
    }
    const group = n.getExtension("EXT_mesh_gpu_instancing");
    if (group) for (const a of group.listAttributes()) hash.update(a.getArray());
  }
  return hash.digest("hex");
}
report.collisionDigest = collisionDigest(nodes);
if (process.argv[2]) {
  const previous = process.argv[2];
  const old = await io.read(previous);
  report.comparedWith = createHash("sha256").update(fs.readFileSync(previous)).digest("hex");
  assert.equal(collisionDigest(old.getRoot().listNodes()),report.collisionDigest);
}
const positions = nodes.find(n=>n.getName()==="GROUND_BRIDGE_BRANCHES").getMesh().listPrimitives()[0].getAttribute("POSITION");
const vertices = Array.from({length:positions.getCount()},(_,i)=>positions.getElement(i,[]));
for (const id of wings) {
  const {plan} = read(base+"/"+id+"/west.json");
  const b = buildings.find(b=>b.id===id);
  const east = b.center[0]+b.size[0]/2;
  const seam = vertices.filter(([x,z,my])=>Math.abs(x-east)<.01 && Math.abs(z-plan.levels[2])<.01 &&
    -my>=plan.south && -my<=plan.south+b.size[1]).map(v=>-v[2]);
  const span = [Math.min(...seam),Math.max(...seam)];
  assert(Math.abs(span[0]-plan.south-1)<.01 && Math.abs(span[1]-plan.south-3.5)<.01,id+" bridge mismatch");
  report.bridges[id]={east,span,floor:plan.levels[2]};
  for (const prefix of ["COLLIDE_V42_CLASS","COLLIDE_PROXY_V42_CLASS","DECOR_V42_RAILS","GROUND_"+id+"_V42_CLASS"])
    assert.equal(nodes.filter(n=>n.getName()===prefix+"_"+id).length,1,prefix+" "+id);
}
assert(report.instances>0);
report.remaining = 1500000-report.triangles-report.proxies;
fs.writeFileSync(base+"/geometry.json",JSON.stringify(report,null,2)+"\n");
console.log(report.bridges, report.triangles,report.proxies,report.instances,report.remaining);
assert(report.remaining>=80000,"Insufficient headroom for runtime geometry");
