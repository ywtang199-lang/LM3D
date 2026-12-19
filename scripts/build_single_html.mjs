import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const root = path.resolve(import.meta.dirname, "..");
const distDir = path.join(root, "dist-single");
const assetsDir = path.join(distDir, "assets");
const glbPath = path.join(root, "assets", "models", "campus.glb");
const outDir = path.join(root, "release");
const outHtml = path.join(outDir, "麓山梅溪湖实验中学-3D校园漫游.html");

console.log("[1/3] Building single-chunk Vite bundle...");
execSync("npx vite build", {
  cwd: root,
  stdio: "inherit",
  env: { ...process.env, SINGLE_FILE: "1" },
});

const assetFiles = fs.readdirSync(assetsDir);
const jsFile = assetFiles.find((f) => f.endsWith(".js"));
const cssFile = assetFiles.find((f) => f.endsWith(".css"));
if (!jsFile) throw new Error("No JS bundle found in dist-single/assets");
if (assetFiles.filter((f) => f.endsWith(".js")).length !== 1) {
  throw new Error(`Expected 1 single JS bundle, got: ${assetFiles.join(", ")}`);
}

const jsBuf = fs.readFileSync(path.join(assetsDir, jsFile));
const cssText = cssFile ? fs.readFileSync(path.join(assetsDir, cssFile), "utf8") : "";
const glbBuf = fs.readFileSync(glbPath);

console.log("[2/3] Gzipping JS + campus.glb for compact single-file delivery...");
const jsGzB64 = zlib.gzipSync(jsBuf, { level: 9 }).toString("base64");
const glbGzB64 = zlib.gzipSync(glbBuf, { level: 9 }).toString("base64");

// Escape accidental </style in CSS (defensive)
const safeCss = cssText.replace(/<\/style/gi, "<\\/style");

const bootstrap = `
(async function () {
  const hud = document.getElementById("hud-root");
  const showMsg = (html) => {
    if (!hud) return;
    hud.innerHTML = '<div style="position:fixed;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(241,238,232,0.96);color:#1f2933;font-family:PingFang SC,Microsoft YaHei,sans-serif;z-index:9999;text-align:center;padding:24px;"><div>' + html + '</div></div>';
  };
  if (typeof DecompressionStream !== "function") {
    showMsg('<h2 style="margin:0 0 8px;">浏览器版本过低</h2><p style="margin:0;opacity:.75;">请使用新版 Edge / Chrome / Safari / Firefox 打开本文件。</p>');
    return;
  }
  try {
    showMsg('<div style="font-size:16px;font-weight:600;margin-bottom:6px;">麓山梅溪湖实验中学 · 3D 校园漫游</div><div style="font-size:13px;opacity:.68;">正在本地解压离线场景资源，请稍候…</div>');
    const b64ToBytes = (b64) => {
      const bin = atob(b64.trim());
      const len = bin.length;
      const bytes = new Uint8Array(len);
      for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
      return bytes;
    };
    const gunzipToBlob = async (b64, mime) => {
      const bytes = b64ToBytes(b64);
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
      const raw = await new Response(stream).arrayBuffer();
      return new Blob([raw], { type: mime });
    };
    const [jsBlob, glbBlob] = await Promise.all([
      gunzipToBlob(document.getElementById("campus-app-gz").textContent, "text/javascript"),
      gunzipToBlob(document.getElementById("campus-glb-gz").textContent, "model/gltf-binary"),
    ]);
    window.__CAMPUS_INLINE_GLB_URL__ = URL.createObjectURL(glbBlob);
    const appUrl = URL.createObjectURL(jsBlob);
    const mod = document.createElement("script");
    mod.type = "module";
    mod.src = appUrl;
    mod.onerror = () => {
      showMsg('<h2 style="margin:0 0 8px;">脚本加载失败</h2><p style="margin:0;opacity:.75;">若在微信/QQ内置浏览器预览，请点击右上角“用其他应用/浏览器打开”。</p>');
    };
    document.body.appendChild(mod);
  } catch (err) {
    showMsg('<h2 style="margin:0 0 8px;">解压失败</h2><p style="margin:0;opacity:.75;">' + String(err) + '</p>');
  }
})();
`.trim();

const html = `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta
      name="viewport"
      content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"
    />
    <meta
      name="description"
      content="长沙市麓山梅溪湖实验中学 3D 校园漫游 — 离线单文件版，双击浏览器直接运行。"
    />
    <meta name="theme-color" content="#a6402b" />
    <title>长沙市麓山梅溪湖实验中学 · 3D 校园漫游</title>
    <style>${safeCss}</style>
  </head>
  <body>
    <div id="app">
      <canvas id="renderCanvas" touch-action="none"></canvas>
      <div id="hud-root"></div>
    </div>
    <script type="text/plain" id="campus-app-gz">${jsGzB64}</script>
    <script type="text/plain" id="campus-glb-gz">${glbGzB64}</script>
    <script>${bootstrap}</script>
  </body>
</html>
`;

fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(outHtml, html, "utf8");
fs.rmSync(distDir, { recursive: true, force: true });

const totalMB = fs.statSync(outHtml).size / (1024 * 1024);
console.log(`[3/3] Single HTML ready: ${outHtml}`);
console.log(
  `      JS gz b64=${(jsGzB64.length / 1048576).toFixed(2)} MiB | GLB gz b64=${(glbGzB64.length / 1048576).toFixed(2)} MiB | Total=${totalMB.toFixed(2)} MiB`,
);
