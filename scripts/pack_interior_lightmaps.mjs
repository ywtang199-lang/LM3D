// Run after bake_interior_lightmaps.py. Embeds per-room RGB GI WebP atlases into
// assets/models/interiors/<id>.glb while preserving exact material names (ScreenBus safety)
// and compacting UV2 (TEXCOORD_1) to normalized uint16.
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { readFileSync, renameSync, statSync } from "node:fs";

const root = ".cache/campus/interior_lightmaps";
const meta = JSON.parse(readFileSync(`${root}/interior_lightmap_meta.json`, "utf8"));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);

const SKIP_MAT_RE = /(led_stage|rostrum_led|smartboard|lamp_glow|screen|glass|window)/i;

for (const [id, info] of Object.entries(meta.rooms)) {
  const glbPath = `${root}/models/${id}.glb`;
  const mapPath = info.file;
  if (statSync(glbPath).size !== info.stagedGlbBytes) {
    throw new Error(`Incomplete interior GLB stage for ${id}`);
  }
  if (statSync(mapPath).size !== info.bytes) {
    throw new Error(`Incomplete interior lightmap for ${id}`);
  }

  const doc = await io.read(glbPath);
  const giTex = doc
    .createTexture(`interior_${id}_gi`)
    .setMimeType("image/webp")
    .setImage(readFileSync(mapPath));

  const targetSet = new Set(info.targets);
  const packedUV = new Set();
  const clonedMats = new Map();
  let boundPrims = 0;

  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh || !targetSet.has(node.getName())) continue;
    for (const prim of mesh.listPrimitives()) {
      const mat = prim.getMaterial();
      if (!mat) continue;
      if (SKIP_MAT_RE.test(mat.getName() || "")) continue;
      const uv2 = prim.getAttribute("TEXCOORD_1");
      if (!uv2) throw new Error(`${id}/${node.getName()} missing TEXCOORD_1`);
      if (!packedUV.has(uv2)) {
        const values = uv2.getArray();
        if (!values || !values.every(Number.isFinite)) {
          throw new Error(`Invalid UV2 in ${id}/${node.getName()}`);
        }
        uv2
          .setArray(
            Uint16Array.from(values, (v) =>
              Math.round(Math.max(0, Math.min(1, v)) * 65535),
            ),
          )
          .setNormalized(true);
        packedUV.add(uv2);
      }
      if (!clonedMats.has(mat)) {
        // Clone with exact original material name so ScreenBus & runtime lookups stay identical!
        const copy = mat
          .clone()
          .setName(mat.getName())
          .setOcclusionTexture(giTex)
          .setOcclusionStrength(0.65);
        copy.setExtras({ ...mat.getExtras(), campusIrradiance: meta.encoding });
        copy.getOcclusionTextureInfo().setTexCoord(1).setWrapS(33071).setWrapT(33071);
        clonedMats.set(mat, copy);
      }
      prim.setMaterial(clonedMats.get(mat));
      boundPrims++;
    }
  }

  if (boundPrims === 0) throw new Error(`${id}: zero primitives received interior GI`);
  const tmpOut = `${root}/packed_${id}.glb`;
  await io.write(tmpOut, doc);
  const outBytes = statSync(tmpOut).size;
  renameSync(tmpOut, `assets/models/interiors/${id}.glb`);
  console.log(
    `[pack-int] ${id.padEnd(11)} prims=${String(boundPrims).padStart(2)} mats=${clonedMats.size} ` +
      `map=${(info.bytes / 1024).toFixed(1)} KiB -> glb=${(outBytes / 1024).toFixed(1)} KiB`,
  );
}
