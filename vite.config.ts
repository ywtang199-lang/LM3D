import { defineConfig } from "vite";

const isSingle = process.env.SINGLE_FILE === "1";

export default defineConfig({
  publicDir: "assets",
  base: "./",
  server: {
    host: true,
    port: 5173,
  },
  preview: {
    host: true,
    port: 4173,
  },
  build: {
    target: "es2020",
    outDir: isSingle ? "dist-single" : "dist",
    emptyOutDir: true,
    copyPublicDir: !isSingle,
    chunkSizeWarningLimit: 6000,
    rollupOptions: isSingle
      ? {
          output: {
            inlineDynamicImports: true,
          },
        }
      : undefined,
  },
});
