import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const root = path.resolve(import.meta.dirname, "..");
const distDir = path.join(root, "dist-single");
const assetsDir = path.join(distDir, "assets");
const outDir = path.join(root, "release");
const outHtml = path.join(outDir, "麓山梅溪湖实验中学-3D校园漫游.html");
const INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"];
const MODEL_PATHS = [
  "models/campus_exterior.glb",
  ...INTERIOR_IDS.map((id) => "models/interiors/" + id + ".glb"),
];
const OPTIONAL_PATHS = ["custom_models/student_avatar.glb"];
const hdrPath = path.join(root, "assets", "env", "campus_sky.hdr");
const dracoJsPath = path.join(root, "assets", "draco", "draco_wasm_wrapper_gltf.js");
const dracoWasmPath = path.join(root, "assets", "draco", "draco_decoder_gltf.wasm");

const missing = [...MODEL_PATHS, "env/campus_sky.hdr", "draco/draco_wasm_wrapper_gltf.js", "draco/draco_decoder_gltf.wasm"]
  .map((rel) => ({ rel, abs: path.join(root, "assets", ...rel.split("/")) }))
  .filter((item) => !fs.existsSync(item.abs));
if (missing.length > 0) {
  console.error("[build_single_html] Missing required V2 assets for single-file build:");
  for (const m of missing) console.error("  - assets/" + m.rel);
  process.exit(1);
}

console.log("[1/4] Building single-chunk Vite bundle...");
execSync("npx vite build", {
  cwd: root,
  stdio: "inherit",
  env: { ...process.env, SINGLE_FILE: "1", SINGLE_HTML: "1" },
});

const assetFiles = fs.readdirSync(assetsDir);
const jsFiles = assetFiles.filter((f) => f.endsWith(".js"));
const cssFile = assetFiles.find((f) => f.endsWith(".css"));
if (jsFiles.length !== 1) {
  throw new Error("Expected 1 single JS bundle, got: " + assetFiles.join(", "));
}
const jsFile = jsFiles[0];

const jsBuf = fs.readFileSync(path.join(assetsDir, jsFile));
const cssText = cssFile ? fs.readFileSync(path.join(assetsDir, cssFile), "utf8") : "";
const hdrBuf = fs.readFileSync(hdrPath);
const dracoJsBuf = fs.readFileSync(dracoJsPath);
const dracoWasmBuf = fs.readFileSync(dracoWasmPath);

// Lazy model payloads: gzip each GLB independently and keep it as base64 text.
const modelEntries = [];
const optionalEntries = [];
const seenPaths = new Set();
function collectModel(rel, optional) {
  if (seenPaths.has(rel)) return;
  const abs = path.join(root, "assets", ...rel.split("/"));
  if (!fs.existsSync(abs)) return;
  seenPaths.add(rel);
  const raw = fs.readFileSync(abs);
  const gz = zlib.gzipSync(raw, { level: 9 });
  const b64 = gz.toString("base64");
  const entry = { rel, rawBytes: raw.length, gzBytes: gz.length, b64 };
  if (optional) optionalEntries.push(entry);
  else modelEntries.push(entry);
}
for (const rel of MODEL_PATHS) collectModel(rel, false);
for (const rel of OPTIONAL_PATHS) collectModel(rel, true);

console.log("[2/4] Gzipping JS + HDRI + local Draco decoder + " + (modelEntries.length + optionalEntries.length) + " GLB payload(s)...");
const jsGzB64 = zlib.gzipSync(jsBuf, { level: 9 }).toString("base64");
const hdrGzB64 = zlib.gzipSync(hdrBuf, { level: 9 }).toString("base64");
const dracoJsGzB64 = zlib.gzipSync(dracoJsBuf, { level: 9 }).toString("base64");
const dracoWasmGzB64 = zlib.gzipSync(dracoWasmBuf, { level: 9 }).toString("base64");

const safeCss = cssText.replace(/<\/style/gi, "<\\/style");

const bootstrap = [
  "(",
  "async function () {",
  "  const hud = document.getElementById(\"hud-root\");",
  "  const showMsg = (html) => {",
  "    if (!hud) return;",
  "    hud.innerHTML = '<div style=\"position:fixed;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(241,238,232,0.96);color:#1f2933;font-family:PingFang SC,Microsoft YaHei,sans-serif;z-index:9999;text-align:center;padding:24px;\"><div>' + html + '</div></div>';",
  "  };",
  "  if (typeof DecompressionStream !== 'function') {",
  "    showMsg('<h2 style=\"margin:0 0 8px;\">浏览器版本过低</h2><p style=\"margin:0;opacity:.75;\">请使用新版 Edge / Chrome / Safari / Firefox 打开本文件。</p>');",
  "    return;",
  "  }",
  "  try {",
  "    showMsg('<div style=\"font-size:16px;font-weight:600;margin-bottom:6px;\">麓山梅溪湖实验中学 · 3D 校园漫游</div><div style=\"font-size:13px;opacity:.68;\">正在本地解压离线启动资源，请稍候…</div>');",
  "    const b64ToBytes = (b64) => {",
  "      const bin = atob(String(b64 || \"\").trim());",
  "      const len = bin.length;",
  "      const bytes = new Uint8Array(len);",
  "      for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);",
  "      return bytes;",
  "    };",
  "    const gunzipToBuffer = async (b64) => {",
  "      const bytes = b64ToBytes(b64);",
  "      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(\"gzip\"));",
  "      return await new Response(stream).arrayBuffer();",
  "    };",
  "    const [jsRaw, hdrRaw, dracoJsRaw, dracoWasmRaw] = await Promise.all([",
  "      gunzipToBuffer(document.getElementById(\"campus-app-gz\").textContent),",
  "      gunzipToBuffer(document.getElementById(\"campus-hdr-gz\").textContent),",
  "      gunzipToBuffer(document.getElementById(\"campus-draco-js-gz\").textContent),",
  "      gunzipToBuffer(document.getElementById(\"campus-draco-wasm-gz\").textContent),",
  "    ]);",
  "    const assetIndex = new Map();",
  "    for (const el of document.querySelectorAll(\"script[data-campus-asset]\")) {",
  "      assetIndex.set(el.getAttribute(\"data-campus-asset\"), el.textContent);",
  "    }",
  "    const blobUrls = new Map();",
  "    const inflight = new Map();",
  "    const mimeFor = (p) => p.endsWith(\".glb\") ? \"model/gltf-binary\" : \"application/octet-stream\";",
  "    const releaseUrl = (p) => {",
  "      if (p) {",
  "        const u = blobUrls.get(p);",
  "        if (u) { URL.revokeObjectURL(u); blobUrls.delete(p); }",
  "        return;",
  "      }",
  "      for (const u of blobUrls.values()) URL.revokeObjectURL(u);",
  "      blobUrls.clear();",
  "    };",
  "    const resolver = {",
  "      has(path) { return assetIndex.has(path); },",
  "      resolve(path) {",
  "        if (blobUrls.has(path)) return Promise.resolve(blobUrls.get(path));",
  "        if (inflight.has(path)) return inflight.get(path);",
  "        if (!assetIndex.has(path)) return Promise.reject(new Error(\"Missing inline asset: \" + path));",
  "        const task = (async () => {",
  "          const raw = await gunzipToBuffer(assetIndex.get(path));",
  "          const url = URL.createObjectURL(new Blob([raw], { type: mimeFor(path) }));",
  "          blobUrls.set(path, url);",
  "          return url;",
  "        })();",
  "        inflight.set(path, task);",
  "        task.then(() => inflight.delete(path), () => inflight.delete(path));",
  "        return task;",
  "      },",
  "      release(path) { releaseUrl(path); },",
  "      releaseAll() { releaseUrl(); },",
  "    };",
  "    window.__CAMPUS_INLINE_ASSET_RESOLVER__ = resolver;",
  "    window.addEventListener(\"pagehide\", () => resolver.releaseAll());",
  "    window.__CAMPUS_INLINE_HDR_URL__ = URL.createObjectURL(new Blob([hdrRaw], { type: \"application/octet-stream\" }));",
  "    window.__CAMPUS_INLINE_DRACO_URLS__ = {",
  "      wasmUrl: URL.createObjectURL(new Blob([dracoJsRaw], { type: \"text/javascript\" })),",
  "      wasmBinaryUrl: URL.createObjectURL(new Blob([dracoWasmRaw], { type: \"application/wasm\" })),",
  "      wasmBinary: dracoWasmRaw,",
  "    };",
  "    const appUrl = URL.createObjectURL(new Blob([jsRaw], { type: \"text/javascript\" }));",
  "    const mod = document.createElement(\"script\");",
  "    mod.type = \"module\";",
  "    mod.src = appUrl;",
  "    mod.onerror = () => {",
  "      showMsg('<h2 style=\"margin:0 0 8px;\">脚本加载失败</h2><p style=\"margin:0;opacity:.75;\">若在微信/QQ内置浏览器预览，请点击右上角“用其他应用/浏览器打开”。</p>');",
  "    };",
  "    document.body.appendChild(mod);",
  "  } catch (err) {",
  "    showMsg('<h2 style=\"margin:0 0 8px;\">解压失败</h2><p style=\"margin:0;opacity:.75;\">' + String(err) + '</p>');",
  "  }",
  "})();",
].join("\n");

const scriptTag = (id, b64) => '<script type="text/plain" id="' + id + '">' + b64 + "</script>";
const modelTags = [...modelEntries, ...optionalEntries]
  .map((e) => '<script type="text/plain" data-campus-asset="' + e.rel + '">' + e.b64 + "</script>")
  .join("\n    ");

const html = [
  "<!doctype html>",
  '<html lang="zh-CN">',
  "  <head>",
  '    <meta charset="UTF-8" />',
  '    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />',
  '    <meta name="description" content="长沙市麓山梅溪湖实验中学 3D 校园漫游 — 离线单文件版（按需解压七室与室外包），双击浏览器直接运行。" />',
  '    <meta name="theme-color" content="#a6402b" />',
  "    <title>长沙市麓山梅溪湖实验中学 · 3D 校园漫游</title>",
  "    <style>" + safeCss + "</style>",
  "  </head>",
  "  <body>",
  '    <div id="app">',
  '      <canvas id="renderCanvas" touch-action="none"></canvas>',
  '      <div id="hud-root"></div>',
  "    </div>",
  "    " + scriptTag("campus-app-gz", jsGzB64),
  "    " + scriptTag("campus-hdr-gz", hdrGzB64),
  "    " + scriptTag("campus-draco-js-gz", dracoJsGzB64),
  "    " + scriptTag("campus-draco-wasm-gz", dracoWasmGzB64),
  "    " + modelTags,
  "    <script>" + bootstrap + "</script>",
  "  </body>",
  "</html>",
].join("\n");

fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(outHtml, html, "utf8");
fs.rmSync(distDir, { recursive: true, force: true });

const totalMB = fs.statSync(outHtml).size / (1024 * 1024);
const fmt = (n) => (n / (1024 * 1024)).toFixed(2) + " MiB";
console.log("[3/4] Single HTML assets:");
console.log("      JS=" + fmt(jsBuf.length) + " | HDR=" + fmt(hdrBuf.length) + " | Draco=" + fmt(dracoJsBuf.length + dracoWasmBuf.length));
for (const e of [...modelEntries, ...optionalEntries]) {
  console.log("      " + e.rel + ": raw=" + fmt(e.rawBytes) + " gz=" + fmt(e.gzBytes));
}
console.log("[4/4] Single HTML ready: " + outHtml + " (total " + totalMB.toFixed(2) + " MiB)");
