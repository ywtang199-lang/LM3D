// Run after bake_lightmaps.py. Embed both atlases in the exterior only.
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { readFileSync, renameSync, statSync } from "node:fs";

const root = ".cache/campus/lightmap_preview";
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(root + "/models/campus_exterior.glb");
const meta = JSON.parse(readFileSync(root + "/lightmaps/lightmap_meta.json"));
for (const [file, bytes] of [
  ["models/campus_exterior.glb", meta.exteriorGlbBytes],
  ["lightmaps/campus_ground_ao.webp", meta.groundMap.bytes],
  ["lightmaps/sample_arch_ao.webp", meta.sampleArchMap.bytes],
]) {
  if (statSync(root + "/" + file).size !== bytes) throw Error("Incomplete bake: " + file);
}
const pending = new Set(meta.sampleArchMeshes);
const maps = ["campus_ground_ao", "sample_arch_ao"].map(name =>
  doc.createTexture(name).setMimeType("image/webp")
    .setImage(readFileSync(root + "/lightmaps/" + name + ".webp")));
const packedUV = new Set();
const materials = [new Map(), new Map()];
const { minX, maxX, minY, maxY } = meta.groundBoundsBlender;
for (const node of doc.getRoot().listNodes()) {
  const mesh = node.getMesh();
  if (!mesh) continue;
  const arch = pending.delete(node.getName());
  if (!arch && !node.getName().startsWith("GROUND_")) continue;
  const k = Number(arch);
  const groundUV = new Map();
  for (const prim of mesh.listPrimitives()) {
    const mat = prim.getMaterial();
    if (!mat || mat.getOcclusionTexture()) continue;
    if (!arch) {
      const pos = prim.getAttribute("POSITION");
      if (!groundUV.has(pos)) {
        const uv = new Float32Array(pos.getCount() * 2);
        const m = node.getWorldMatrix();
        for (let i = 0; i < pos.getCount(); i++) {
          const [x,y,z] = pos.getElement(i, []);
          uv[i*2] = (m[0]*x + m[4]*y + m[8]*z + m[12] - minX) / (maxX-minX);
          uv[i*2+1] = (maxY + m[2]*x + m[6]*y + m[10]*z + m[14]) / (maxY-minY);
        }
        groundUV.set(pos, doc.createAccessor().setType("VEC2").setArray(uv).setBuffer(pos.getBuffer()));
      }
      prim.setAttribute("TEXCOORD_1", groundUV.get(pos));
    }
    if (!prim.getAttribute("TEXCOORD_1")) throw Error(node.getName() + " missing UV2");
    // Keep out-of-range ground coordinates intact until texture sampling.
    const uv2 = prim.getAttribute("TEXCOORD_1");
    if (arch && !packedUV.has(uv2)) {
      const values = uv2.getArray();
      if (!values.every(Number.isFinite)) throw Error("Invalid UV2 " + node.getName());
      uv2.setArray(Uint16Array.from(values, v => Math.round(Math.max(0, Math.min(1, v)) * 65535)))
        .setNormalized(true);
      packedUV.add(uv2);
    }
    if (!materials[k].has(mat)) {
      const copy = mat.clone().setOcclusionTexture(maps[k]).setOcclusionStrength(arch ? .42 : .55);
      if (meta.encoding === "rgb-linear-v1") {
        copy.setExtras({ ...mat.getExtras(), campusIrradiance: meta.encoding });
      }
      copy.getOcclusionTextureInfo().setTexCoord(1).setWrapS(33071).setWrapT(33071);
      materials[k].set(mat, copy);
    }
    prim.setMaterial(materials[k].get(mat));
  }
}
if (pending.size || materials.some(m => !m.size)) throw Error("Incomplete bake " + [...pending]);
await io.write(root + "/packed.glb", doc);
renameSync(root + "/packed.glb", "assets/models/campus_exterior.glb");
