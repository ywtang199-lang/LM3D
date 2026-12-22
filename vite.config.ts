import fs from "node:fs";
import path from "node:path";
import { defineConfig, type Plugin } from "vite";

const INTERIOR_IDS = ["auditorium", "canteen", "gym", "dorm", "art_studio", "classroom", "office"] as const;
const VIRTUAL_MANIFEST_ID = "virtual:campus-v2-manifest";
const RESOLVED_VIRTUAL_MANIFEST_ID = "\0" + VIRTUAL_MANIFEST_ID;
const DEFAULT_AVATAR_SLOT = {
  heightM: 1.72,
  forward: "-Y",
  yawDeg: 0,
  maxTris: 35000,
} as const;
const VALID_FORWARDS = new Set(["+X", "-X", "+Y", "-Y"]);

interface AvatarSlotConfig {
  heightM: number;
  forward: "+X" | "-X" | "+Y" | "-Y";
  yawDeg: number;
  maxTris: number;
}

interface CampusV2Manifest {
  hasCustomAvatar: boolean;
  avatarSlot: AvatarSlotConfig;
}

function isFile(filePath: string): boolean {
  try {
    return fs.statSync(filePath).isFile();
  } catch {
    return false;
  }
}

function readCampusV2Manifest(rootDir: string): CampusV2Manifest {
  const avatarPath = path.resolve(rootDir, "assets/custom_models/student_avatar.glb");
  const hasCustomAvatar = isFile(avatarPath);
  let avatarSlot: AvatarSlotConfig = { ...DEFAULT_AVATAR_SLOT };
  try {
    const customModelsPath = path.resolve(rootDir, "data/custom-models.json");
    if (fs.existsSync(customModelsPath)) {
      const parsed = JSON.parse(fs.readFileSync(customModelsPath, "utf8")) as {
        slots?: { student_avatar?: Partial<Record<keyof AvatarSlotConfig, unknown>> };
      };
      const raw = parsed?.slots?.student_avatar;
      if (raw && typeof raw === "object") {
        const heightM = Number(raw.heightM);
        const yawDeg = Number(raw.yawDeg);
        const maxTris = Number(raw.maxTris);
        const forward = typeof raw.forward === "string" && VALID_FORWARDS.has(raw.forward)
          ? (raw.forward as AvatarSlotConfig["forward"])
          : DEFAULT_AVATAR_SLOT.forward;
        avatarSlot = {
          heightM: Number.isFinite(heightM) && heightM > 0 ? heightM : DEFAULT_AVATAR_SLOT.heightM,
          forward,
          yawDeg: Number.isFinite(yawDeg)
            ? Math.max(-180, Math.min(180, yawDeg))
            : DEFAULT_AVATAR_SLOT.yawDeg,
          maxTris:
            Number.isFinite(maxTris) && maxTris >= 1
              ? Math.floor(maxTris)
              : DEFAULT_AVATAR_SLOT.maxTris,
        };
      }
    }
  } catch (err) {
    console.warn(
      `[campus-v2-manifest] failed to read data/custom-models.json, using defaults: ${
        err instanceof Error ? err.message : String(err)
      }`,
    );
  }
  return { hasCustomAvatar, avatarSlot };
}

function campusV2ManifestPlugin(rootDir: string): Plugin {
  return {
    name: "campus-v2-manifest",
    enforce: "pre",
    resolveId(id: string) {
      if (id === VIRTUAL_MANIFEST_ID) return RESOLVED_VIRTUAL_MANIFEST_ID;
      return null;
    },
    load(id: string) {
      if (id !== RESOLVED_VIRTUAL_MANIFEST_ID) return null;
      const manifest = readCampusV2Manifest(rootDir);
      return [
        `export const hasCustomAvatar = ${JSON.stringify(manifest.hasCustomAvatar)};`,
        `export const avatarSlot = ${JSON.stringify(manifest.avatarSlot)};`,
        `export default { hasCustomAvatar, avatarSlot };`,
        "",
      ].join("\n");
    },
    configureServer(server) {
      const handleChange = (file: string): void => {
        const normalized = file.replace(/\\/g, "/");
        if (
          !normalized.endsWith("data/custom-models.json") &&
          !normalized.includes("assets/custom_models/")
        ) {
          return;
        }
        const mod = server.moduleGraph.getModuleById(RESOLVED_VIRTUAL_MANIFEST_ID);
        if (mod) server.moduleGraph.invalidateModule(mod);
        server.ws.send({ type: "full-reload" });
      };
      server.watcher.on("change", handleChange);
      server.watcher.on("add", handleChange);
      server.watcher.on("unlink", handleChange);
    },
  };
}

function copyV2PublicAssetsPlugin(rootDir: string, allowMissing: boolean): Plugin {
  let completed = false;
  return {
    name: "campus-v2-copy-public",
    apply: "build",
    closeBundle() {
      if (completed) return;
      completed = true;
      const distRoot = path.resolve(rootDir, "dist");
      const required: Array<{ from: string; to: string }> = [
        { from: "assets/models/campus_exterior.glb", to: "models/campus_exterior.glb" },
        ...INTERIOR_IDS.map((id) => ({
          from: `assets/models/interiors/${id}.glb`,
          to: `models/interiors/${id}.glb`,
        })),
        { from: "assets/env/campus_sky.hdr", to: "env/campus_sky.hdr" },
        { from: "assets/draco/draco_wasm_wrapper_gltf.js", to: "draco/draco_wasm_wrapper_gltf.js" },
        { from: "assets/draco/draco_decoder_gltf.wasm", to: "draco/draco_decoder_gltf.wasm" },
      ];
      const missing = required
        .filter(({ from }) => !isFile(path.resolve(rootDir, from)))
        .map(({ from }) => from);

      if (missing.length > 0) {
        const message = `[campus-v2-copy-public] Missing required V2 public assets:\n${missing
          .map((item) => `  - ${item}`)
          .join("\n")}`;
        if (!allowMissing) {
          throw new Error(
            `${message}\nRun the V2 Blender export pipeline first (see docs/V2_UPGRADE_PLAN.md).`,
          );
        }
        console.warn(
          `${message}\n  ALLOW_MISSING_V2_MODELS=1: continuing without these files (verification only).`,
        );
      }

      const copyOne = (fromRel: string, toRel: string): void => {
        const src = path.resolve(rootDir, fromRel);
        if (!isFile(src)) return;
        const dest = path.join(distRoot, toRel);
        fs.mkdirSync(path.dirname(dest), { recursive: true });
        fs.copyFileSync(src, dest);
      };

      for (const { from, to } of required) copyOne(from, to);

      // Whitelist the whole local Draco decoder directory (never textures/cache/models).
      const dracoDir = path.resolve(rootDir, "assets/draco");
      if (fs.existsSync(dracoDir)) {
        for (const entry of fs.readdirSync(dracoDir, { withFileTypes: true })) {
          if (!entry.isFile()) continue;
          copyOne(`assets/draco/${entry.name}`, `draco/${entry.name}`);
        }
      }

      // Optional runtime-only avatar slot; raw static custom slots are never deployed.
      const avatarSrc = path.resolve(rootDir, "assets/custom_models/student_avatar.glb");
      if (isFile(avatarSrc)) {
        copyOne("assets/custom_models/student_avatar.glb", "custom_models/student_avatar.glb");
      }

      // Optional lazy-loaded audio samples (e.g. auditorium piano samples, never loaded on cold start).
      const audioRoot = path.resolve(rootDir, "assets/audio");
      const copyAudioDir = (dirAbs: string, relPrefix: string): void => {
        if (!fs.existsSync(dirAbs)) return;
        for (const entry of fs.readdirSync(dirAbs, { withFileTypes: true })) {
          const nextAbs = path.join(dirAbs, entry.name);
          const nextRel = relPrefix ? `${relPrefix}/${entry.name}` : entry.name;
          if (entry.isDirectory()) copyAudioDir(nextAbs, nextRel);
          else if (entry.isFile()) copyOne(`assets/audio/${nextRel}`, `audio/${nextRel}`);
        }
      };
      copyAudioDir(audioRoot, "");

      console.log("[campus-v2-copy-public] whitelist deployed to dist/.");
    },
  };
}

export default defineConfig(({ command }) => {
  const rootDir = process.cwd();
  const isServe = command === "serve";
  const isSingle = process.env.SINGLE_FILE === "1" || process.env.SINGLE_HTML === "1";
  const allowMissing = process.env.ALLOW_MISSING_V2_MODELS === "1";

  const plugins: Plugin[] = [campusV2ManifestPlugin(rootDir)];
  if (!isServe && !isSingle) {
    plugins.push(copyV2PublicAssetsPlugin(rootDir, allowMissing));
  }

  return {
    publicDir: isServe ? "assets" : false,
    base: "./",
    esbuild: {
      jsx: "automatic",
      jsxImportSource: "preact",
    },
    plugins,
    server: {
      host: true,
      port: 5173,
    },
    preview: {
      host: true,
      port: 4173,
    },
    build: isSingle
      ? {
          target: "es2020",
          outDir: "dist-single",
          emptyOutDir: true,
          copyPublicDir: false,
          chunkSizeWarningLimit: 8000,
          rollupOptions: {
            output: {
              inlineDynamicImports: true,
            },
          },
        }
      : {
          target: "es2020",
          outDir: "dist",
          emptyOutDir: true,
          copyPublicDir: false,
          manifest: true,
          chunkSizeWarningLimit: 6000,
          rollupOptions: {
            output: {
              manualChunks(id: string) {
                if (!id.includes("node_modules")) return undefined;
                const normalized = id.replace(/\\/g, "/");
                if (
                  normalized.includes("/@babylonjs/loaders/") ||
                  normalized.includes("/babylonjs-gltf2interface/")
                ) {
                  return "babylon-loaders";
                }
                if (normalized.includes("/@babylonjs/")) return "babylon-core";
                return "vendor";
              },
            },
          },
        },
  };
});
