// Preserve the baked campus. Transfer only the isolated Blender replacement nodes.
import assert from "node:assert/strict";
import { copyFileSync, cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { copyToDocument, dedup, prune, unpartition } from "@gltf-transform/functions";

const stream = process.argv.includes("--v43");
const out = stream ? ".cache/campus/v43" : ".cache/campus/v42";
const {plan} = JSON.parse(readFileSync(".cache/campus/v4-west/west.json"));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const campus = await io.read("assets/models/campus_exterior.glb");
const patch = await io.read(out + "/west-patch.glb");
const root = campus.getRoot();
const scene = root.getDefaultScene() ?? root.listScenes()[0];
const base = new Map(root.listNodes().map(n => [n.getName(), n]));
const countUV2 = () => root.listMeshes().flatMap(m => m.listPrimitives())
  .filter(p => p.getAttribute("TEXCOORD_1")).length;
const baked = countUV2();
assert(baked > 0, "Expected baked exterior with UV2");
for (const ext of patch.getRoot().listExtensionsUsed()) {
  campus.createExtension(ext.constructor).setRequired(ext.isRequired());
}
const parts = patch.getRoot().listNodes();
assert.equal(parts.length, 13);
const copies = copyToDocument(campus, patch, parts);
for (const part of parts) {
  const name = part.getName();
  const prev = base.get(name);
  if (!name.includes("V42")) {
    assert(prev, "Missing original " + name);
    if (name.startsWith("INST_")) {
      const count = n => n.getExtension("EXT_mesh_gpu_instancing").getAttribute("TRANSLATION").getCount();
      assert.equal(count(prev)-count(part), 2, "Expected two replacements: " + name);
    } else {
      assert.equal(name, "COLLIDE_PROXY_B2_TEACHING_INFILL");
    }
    prev.dispose();
  }
  scene.addChild(copies.get(part));
}

// Only drop triangles of the old lower glass curtain and cap. Re-exporting
// the entire shell from the authoring .blend would discard the baked UVs.
const shell = base.get("COLLIDE_B2_TEACHING_SHELL");
assert.deepEqual(shell.getTranslation(), [0,0,0]);
const {surfaces:s, levels} = plan;
const left = s["well.out.01"][2], right = s["well.back.01"][0];
const start = s["well.out.01"][1], end = s["well.turn"][1];
for (const material of ["mat_glass_rail","mat_metal_dark"]) {
  const prim = shell.getMesh().listPrimitives().find(p => p.getMaterial().getName() === material);
  const position = prim.getAttribute("POSITION");
  const indices = prim.getIndices();
  const kept = [];
  for (let i=0; i<indices.getCount(); i+=3) {
    const tri = [0,1,2].map(k => indices.getScalar(i+k));
    const inside = tri.every(index => {
      const [x,z,minusY] = position.getElement(index, []);
      return x >= left-.011 && x <= right+.011 && -minusY >= start-.001 &&
             -minusY <= end+.001 && z >= levels[0]-.001 && z <= levels[2]+1.051;
    });
    const nextBase = tri.every(index => Math.abs(position.getElement(index, [])[1]-levels[2]) < .001);
    if (!inside || nextBase) kept.push(...tri);
  }
  assert.equal(indices.getCount()-kept.length, 36, material+" curtain mismatch");
  prim.setIndices(indices.clone().setArray(new Uint32Array(kept)));
  // The glass above F2 previously hung down to a horizontal base even
  // over the stair void. Seat its far edge on the rising flight instead.
  if (material === "mat_glass_rail") {
    for (const i of new Set(kept)) {
      const [x,z,my] = position.getElement(i, []);
      if (x >= left-.001 && x <= right+.001 && Math.abs(z-levels[2]) < .001 && Math.abs(my+end)<.001)
        position.setElement(i, [x,levels[2]+levels[1]-levels[0],my]);
    }
  }
}
await campus.transform(prune({keepAttributes:true, keepLeaves:true}), dedup({propertyTypes:["Texture"]}), unpartition());
const finalNames = new Set(root.listNodes().map(n => n.getName()));
for (const name of base.keys()) assert(finalNames.has(name), "Lost campus node: " + name);
assert.equal(countUV2(), baked);
mkdirSync(out+"/dist/models", {recursive:true});
await io.write(out+"/dist/models/campus_exterior.glb", campus);
if (stream) {
  // Vite changes chunk names on rebuild. Only replace the generated preview chunks.
  rmSync(".cache/campus/v43/dist/assets", {recursive:true, force:true});
  cpSync("dist",out+"/dist",{recursive:true,filter:src=>!src.endsWith("campus_exterior.glb")});
  const rooms = ["F1","F2"].map(level => ({
    level, bounds: plan.surfaces[level+".room"], door: plan.openings[level+".door"].bounds,
    height: levels[2]-levels[0],
  }));
  for (const {level} of rooms) copyFileSync(out+"/west-"+level+".glb",out+"/dist/models/west-"+level+".glb");
  const html = readFileSync("dist/index.html", "utf8").replace("</head>",
    '<script type="application/json" id="west-rooms">'+JSON.stringify(rooms)+'</script></head>');
  writeFileSync(out+"/dist/index.html", html);
}
console.log(stream ? "V4.3" : "V4.2", "transferred", parts.length, "nodes. Preserved", baked, "UV2 primitives.");
