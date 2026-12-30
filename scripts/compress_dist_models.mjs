/**
 * Build-time GLB geometry compression (Draco) for dist/models/**.
 *
 * - Keeps source assets/models/** untouched so Blender verify_exports.py stays valid.
 * - Uses existing same-origin assets/draco/ decoder already bundled in dist/draco/.
 * - Preserves EXT_mesh_gpu_instancing, materials, UVs, alphaMode, and sub-cm precision
 *   (16-bit position quantization -> ~6 mm precision across 450 m campus).
 *
 * Usage:
 *   node scripts/compress_dist_models.mjs          # compress dist/models in place
 *   node scripts/compress_dist_models.mjs --bench  # benchmark Draco-16 vs Draco-14 vs Meshopt (no writes to dist/)
 */
import fs from "node:fs";
import path from "node:path";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { draco, meshopt } from "@gltf-transform/functions";
import draco3d from "draco3dgltf";
import { MeshoptEncoder } from "meshoptimizer";

const ROOT = path.resolve(import.meta.dirname, "..");
const DIST_MODELS = path.join(ROOT, "dist", "models");
const SRC_EXTERIOR = path.join(ROOT, "assets", "models", "campus_exterior.glb");

const fmt = (bytes) =>
  bytes >= 1048576
    ? `${(bytes / 1048576).toFixed(2)} MiB`
    : `${(bytes / 1024).toFixed(1)} KiB`;

async function makeIO() {
  await MeshoptEncoder.ready;
  return new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      "draco3d.decoder": await draco3d.createDecoderModule(),
      "draco3d.encoder": await draco3d.createEncoderModule(),
      "meshopt.encoder": MeshoptEncoder,
    });
}

async function runBench() {
  const io = await makeIO();
  const raw = fs.readFileSync(SRC_EXTERIOR);
  console.log(`[bench] RAW campus_exterior.glb: ${fmt(raw.byteLength)} (${raw.byteLength.toLocaleString()} B)`);

  for (const [label, transformFn] of [
    [
      "DRACO-16 (edgebreaker, qPos=16, qNor=10, qUV=14)",
      () =>
        draco({
          method: "edgebreaker",
          encodeSpeed: 5,
          decodeSpeed: 5,
          quantizePosition: 16,
          quantizeNormal: 10,
          quantizeTexcoord: 14,
        }),
    ],
    [
      "DRACO-15 (edgebreaker, qPos=15, qNor=10, qUV=12)",
      () =>
        draco({
          method: "edgebreaker",
          encodeSpeed: 5,
          decodeSpeed: 5,
          quantizePosition: 15,
          quantizeNormal: 10,
          quantizeTexcoord: 12,
        }),
    ],
    [
      "MESHOPT-MED",
      () => meshopt({ encoder: MeshoptEncoder, level: "medium" }),
    ],
    [
      "MESHOPT-HIGH",
      () => meshopt({ encoder: MeshoptEncoder, level: "high" }),
    ],
  ]) {
    const t0 = performance.now();
    const doc = await io.readBinary(new Uint8Array(raw));
    await doc.transform(transformFn());
    const out = await io.writeBinary(doc);
    const pct = ((1 - out.byteLength / raw.byteLength) * 100).toFixed(1);
    const hasGpuInst = doc.getRoot().listExtensionsUsed().some((e) => e.extensionName === "EXT_mesh_gpu_instancing");
    console.log(
      `[bench] ${label}: ${fmt(out.byteLength)} (${pct}% smaller) in ${(performance.now() - t0).toFixed(0)} ms | gpuInst=${hasGpuInst}`,
    );
  }
}

function collectGlbs(dir) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...collectGlbs(abs));
    else if (entry.name.toLowerCase().endsWith(".glb")) out.push(abs);
  }
  return out.sort();
}

async function compressDist() {
  const io = await makeIO();
  const files = (process.argv.includes("--v44") || process.argv.includes("--v45"))
    ? ["campus_exterior", ...JSON.parse(fs.readFileSync(path.join(ROOT,"data/v4/wings.json"))).flatMap(
        id => ["F1","F2"].map(level => "west-"+id+"-"+level)
      )].map(name => path.join(ROOT, ".cache", "campus", (process.argv.includes("--v45") ? "v45" : "v44"), "dist", "models", name+".glb"))
    : process.argv.includes("--v43")
    ? ["campus_exterior", "west-F1", "west-F2"].map(name => path.join(ROOT, ".cache", "campus", "v43", "dist", "models", name+".glb"))
    : process.argv.includes("--v42")
    ? [path.join(ROOT, ".cache", "campus", "v42", "dist", "models", "campus_exterior.glb")]
    : collectGlbs(DIST_MODELS);
  if (files.length === 0) {
    console.error("[compress_dist_models] No GLBs found under dist/models/. Run `vite build` first.");
    process.exit(1);
  }
  let totalBefore = 0;
  let totalAfter = 0;
  for (const file of files) {
    const rel = path.relative(ROOT, file).replace(/\\/g, "/");
    const before = fs.readFileSync(file);
    totalBefore += before.byteLength;
    const t0 = performance.now();
    const doc = await io.readBinary(new Uint8Array(before));
    await doc.transform(
      draco({
        method: "edgebreaker",
        encodeSpeed: 5,
        decodeSpeed: 7,
        quantizePosition: 16,
        quantizeNormal: 10,
        quantizeTexcoord: 14,
      }),
    );
    const after = await io.writeBinary(doc);
    // Only overwrite when compression actually saves space.
    if (after.byteLength < before.byteLength) {
      fs.writeFileSync(file, after);
      totalAfter += after.byteLength;
      const pct = ((1 - after.byteLength / before.byteLength) * 100).toFixed(1);
      console.log(
        `[compress] ${rel}: ${fmt(before.byteLength)} -> ${fmt(after.byteLength)} (-${pct}%) in ${(performance.now() - t0).toFixed(0)} ms`,
      );
    } else {
      totalAfter += before.byteLength;
      console.log(`[compress] ${rel}: kept original ${fmt(before.byteLength)} (already optimal)`);
    }
  }
  const pct = totalBefore > 0 ? ((1 - totalAfter / totalBefore) * 100).toFixed(1) : "0.0";
  console.log(`[compress] TOTAL models: ${fmt(totalBefore)} -> ${fmt(totalAfter)} (-${pct}%)`);
}

if (process.argv.includes("--bench")) {
  await runBench();
} else {
  await compressDist();
}
