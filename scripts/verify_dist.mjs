import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const multi = (process.argv.includes("--v44") || process.argv.includes("--v45"));
const distDir = multi ? path.join(root, ".cache", "campus", (process.argv.includes("--v45") ? "v45" : "v44"), "dist")
  : process.argv.includes("--v43")
  ? path.join(root, ".cache", "campus", "v43", "dist")
  : process.argv.includes("--v42")
  ? path.join(root, ".cache", "campus", "v42", "dist")
  : path.join(root, "dist");
const INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"];
const westFiles = multi ? JSON.parse(fs.readFileSync(path.join(root,"data/v4/wings.json"))).flatMap(
  id => ["F1","F2"].map(level => "models/west-"+id+"-"+level+".glb"))
  : process.argv.includes("--v43") ? ["models/west-F1.glb", "models/west-F2.glb"] : [];
const REQUIRED_ASSETS = [
  ...westFiles,
  "models/campus_exterior.glb",
  ...INTERIOR_IDS.map((id) => "models/interiors/" + id + ".glb"),
  "env/campus_sky.hdr",
  "draco/draco_wasm_wrapper_gltf.js",
  "draco/draco_decoder_gltf.wasm",
];

const errors = [];
const fail = (msg) => errors.push(msg);
const fmtSize = (bytes) => {
  if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(2) + " MiB";
  if (bytes >= 1024) return (bytes / 1024).toFixed(1) + " KiB";
  return bytes + " B";
};

if (!fs.existsSync(distDir)) {
  console.error("[verify_dist] dist/ not found. Run `npm run build` first.");
  process.exit(1);
}

const manifestPath = path.join(distDir, ".vite", "manifest.json");
let manifest = null;
if (!fs.existsSync(manifestPath)) {
  fail("missing dist/.vite/manifest.json");
} else {
  try {
    manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  } catch (err) {
    fail("invalid manifest JSON: " + (err instanceof Error ? err.message : String(err)));
  }
}

const records = manifest
  ? Object.entries(manifest).map(([key, value]) => ({ key, ...value }))
  : [];
const byKey = new Map(records.map((r) => [r.key, r]));

function staticClosure(startKeys) {
  const seen = new Set();
  const stack = [...startKeys];
  while (stack.length > 0) {
    const key = stack.pop();
    if (seen.has(key)) continue;
    seen.add(key);
    const rec = byKey.get(key);
    if (!rec) {
      fail("manifest references missing chunk: " + key);
      continue;
    }
    for (const dep of rec.imports ?? []) stack.push(dep);
  }
  return seen;
}

const entry = records.find((r) => r.isEntry);
let entryClosure = new Set();
if (!entry) {
  fail("manifest has no entry chunk");
} else {
  entryClosure = staticClosure(entry.imports ?? []);
  entryClosure.add(entry.key);
  const entryFile = path.join(distDir, entry.file);
  if (!fs.existsSync(entryFile)) fail("entry file missing: " + entry.file);
  console.log("[verify_dist] entry:", entry.file, entry.file && fs.existsSync(entryFile) ? "(" + fmtSize(fs.statSync(entryFile).size) + ")" : "");
}

const interiorChunk = records.find((r) => r.isDynamicEntry && (
  (r.name ?? "").toLowerCase().includes("loadinterior") ||
  (r.src ?? "").replace(/\\/g, "/").toLowerCase().endsWith("src/world/loadinterior.ts") ||
  path.basename(r.file ?? "").toLowerCase().includes("loadinterior")
));
if (!interiorChunk) {
  fail("manifest is missing a dynamic loadInterior chunk");
} else {
  console.log("[verify_dist] dynamic interior chunk:", interiorChunk.file, "(" + fmtSize(fs.statSync(path.join(distDir, interiorChunk.file)).size) + ")");
  if (entryClosure.has(interiorChunk.key)) {
    fail("entry static import closure must NOT include the lazy loadInterior chunk");
  }
  for (const key of entryClosure) {
    const rec = byKey.get(key);
    if (rec && rec.file === interiorChunk.file) {
      fail("entry static import closure includes loadInterior file: " + rec.file);
    }
  }
  const referencedDynamically = records.some((r) => (r.dynamicImports ?? []).includes(interiorChunk.key));
  if (!referencedDynamically) {
    fail("lazy loadInterior chunk is not referenced via dynamicImports in the manifest");
  }
}

function findChunk(nameFragment) {
  return records.find((r) => {
    const name = (r.name ?? "").toLowerCase();
    const base = path.basename(r.file ?? "").toLowerCase();
    return name.includes(nameFragment) || base.includes(nameFragment);
  });
}

for (const vendorName of ["babylon-core", "babylon-loaders"]) {
  const chunk = findChunk(vendorName);
  if (!chunk) {
    fail("missing split vendor chunk: " + vendorName);
    continue;
  }
  if (entry && chunk.key === entry.key) {
    fail("vendor chunk " + vendorName + " was merged into the entry chunk");
  }
  if (!entryClosure.has(chunk.key)) {
    fail("vendor chunk " + vendorName + " is not statically imported by the entry");
  }
  const file = path.join(distDir, chunk.file);
  const size = fs.existsSync(file) ? fmtSize(fs.statSync(file).size) : "MISSING";
  console.log("[verify_dist] vendor chunk:", chunk.file, "(" + size + ")");
}

console.log("[verify_dist] required assets:");
for (const rel of REQUIRED_ASSETS) {
  const file = path.join(distDir, ...rel.split("/"));
  if (!fs.existsSync(file)) {
    fail("missing required asset: dist/" + rel);
    continue;
  }
  const size = fs.statSync(file).size;
  if (size <= 0) fail("empty required asset: dist/" + rel);
  console.log("  - " + rel + " (" + fmtSize(size) + ")");
}

const forbidden = [];
function walk(dir, relBase) {
  for (const entryDirent of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entryDirent.name);
    const rel = relBase ? relBase + "/" + entryDirent.name : entryDirent.name;
    if (entryDirent.isDirectory()) {
      if (entryDirent.name === ".cache" || rel === "textures" || rel.endsWith("/textures")) {
        forbidden.push(rel + "/");
        continue;
      }
      walk(abs, rel);
    } else {
      const lower = rel.toLowerCase();
      if (entryDirent.name.toLowerCase() === "campus.glb") forbidden.push(rel);
      else if (lower.startsWith("models/west-") && !westFiles.includes(rel)) forbidden.push(rel);
      else if (lower.split("/").includes(".cache")) forbidden.push(rel);
      else if (lower.startsWith("textures/") || lower.includes("/textures/")) forbidden.push(rel);
      else if (lower.startsWith("custom_models/") && lower !== "custom_models/student_avatar.glb") forbidden.push(rel);
      else if (lower.startsWith("raw/") || lower.startsWith("references/")) forbidden.push(rel);
    }
  }
}
walk(distDir, "");
for (const rel of forbidden) fail("forbidden file present in dist: " + rel);

const totalBytes = (() => {
  let sum = 0;
  const visit = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name);
      if (e.isDirectory()) visit(p);
      else sum += fs.statSync(p).size;
    }
  };
  visit(distDir);
  return sum;
})();
console.log("[verify_dist] total dist size:", fmtSize(totalBytes));

if (errors.length > 0) {
  console.error("\n[verify_dist] FAILED (" + errors.length + " issue(s)):");
  for (const err of errors) console.error("  - " + err);
  process.exit(1);
}
console.log("[verify_dist] OK: split chunks, lazy interior, all 8 GLBs + HDR + Draco verified.");
