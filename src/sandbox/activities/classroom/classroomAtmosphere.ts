import {
  Color3,
  DynamicTexture,
  Engine,
  MeshBuilder,
  StandardMaterial,
  Texture,
  type Scene,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";

export interface ClassroomAtmosphere {
  update(dt: number, nowMs: number, rainOn: boolean): void;
}

// Two west bays at Blender X=555.888. Keep rain below the transom and inside each light.
const WINDOW_PANES_Y = [
  [255.90, 256.90], [257.10, 258.10], [258.30, 259.30],
  [260.70, 261.70], [261.90, 262.90], [263.10, 264.10],
] as const;
const RAIN_COUNT = 54;
const RAIN_MIN_X = 555.900;
const RAIN_MAX_X = 555.906;
const RAIN_MIN_Z = 1.05;
const RAIN_MAX_Z = 2.38;
const RAIN_SLANT_RAD = (11 * Math.PI) / 180;
const RAIN_COS = Math.cos(RAIN_SLANT_RAD);
const RAIN_SIN = Math.sin(RAIN_SLANT_RAD);

// Sunlit desk zone warm amber dust motes (Blender Z-up meters)
const DUST_COUNT = 40;
const DUST_MIN_X = 556.02;
const DUST_MAX_X = 559.10;
const DUST_MIN_Y = 256.6;
const DUST_MAX_Y = 264.2;
const DUST_MIN_Z = 1.05;
const DUST_MAX_Z = 2.62;

function seededRand(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function createRainStreakTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const w = 64;
  const h = 128;
  const tex = new DynamicTexture("V3_CLS_RAIN_TEX", { width: w, height: h }, scene, false);
  scope.own(tex);
  tex.hasAlpha = true;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;

  const ctx = tex.getContext();
  ctx.clearRect(0, 0, w, h);

  // Cool slate-indigo rain rivulets with condensed droplet head near bottom
  const vGrad = ctx.createLinearGradient(0, 0, 0, h);
  vGrad.addColorStop(0.0, "rgba(62, 92, 126, 0.0)");
  vGrad.addColorStop(0.25, "rgba(52, 80, 112, 0.68)");
  vGrad.addColorStop(0.78, "rgba(42, 68, 98, 0.94)");
  vGrad.addColorStop(1.0, "rgba(38, 64, 96, 0.0)");

  ctx.save();
  ctx.fillStyle = vGrad;
  ctx.fillRect(w * 0.36, 0, w * 0.28, h);
  ctx.restore();

  // Apply gentle horizontal feathering so streak edges never look boxy
  const img = ctx.getImageData(0, 0, w, h);
  const d = img.data;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const dx = (x + 0.5 - w * 0.5) / (w * 0.16);
      const hFade = Math.exp(-dx * dx * 1.9);
      const idx = (y * w + x) * 4;
      d[idx + 3] = Math.round(d[idx + 3] * hFade);
    }
  }
  ctx.putImageData(img, 0, 0);
  tex.update(false);
  return tex;
}

function createDustMoteTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const size = 64;
  const tex = new DynamicTexture("V3_CLS_DUST_TEX", { width: size, height: size }, scene, false);
  scope.own(tex);
  tex.hasAlpha = true;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;

  const ctx = tex.getContext();
  ctx.clearRect(0, 0, size, size);
  const grad = ctx.createRadialGradient(
    size * 0.5,
    size * 0.5,
    0,
    size * 0.5,
    size * 0.5,
    size * 0.5,
  );
  grad.addColorStop(0.0, "rgba(255, 246, 204, 1.0)");
  grad.addColorStop(0.28, "rgba(244, 174, 52, 0.88)");
  grad.addColorStop(0.64, "rgba(204, 120, 22, 0.36)");
  grad.addColorStop(1.0, "rgba(186, 102, 16, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  tex.update(false);
  return tex;
}

/**
 * Classroom inner window rain streaks (54 thin instances = 108 tris, 9 per clear sub-pane) +
 * sunlit desk zone floating warm amber dust motes (40 thin instances = 80 tris).
 * Uses exactly 2 tiny DynamicTextures (64x128 & 64x64), both registered via `scope.own(...)`.
 */
export function createClassroomAtmosphere(
  scene: Scene,
  scope: ResourceScope,
): ClassroomAtmosphere {
  const rand = seededRand(202603);

  // ---------------- 1. West Window Slanted Rain Streaks ----------------
  const rainTex = createRainStreakTexture(scene, scope);
  const rainMesh = MeshBuilder.CreatePlane("V3_CLS_RAIN_STREAKS", { size: 1 }, scene);
  rainMesh.isPickable = false;
  rainMesh.checkCollisions = false;
  rainMesh.alwaysSelectAsActiveMesh = true;

  const rainMat = new StandardMaterial("V3_CLS_RAIN_MAT", scene);
  rainMat.disableLighting = true;
  rainMat.diffuseColor = Color3.White();
  rainMat.emissiveColor = Color3.White();
  rainMat.diffuseTexture = rainTex;
  rainMat.useAlphaFromDiffuseTexture = true;
  rainMat.alphaMode = Engine.ALPHA_COMBINE;
  rainMat.alpha = 0;
  rainMat.disableDepthWrite = true;
  rainMat.backFaceCulling = false;
  rainMesh.material = rainMat;
  rainMesh.isVisible = false;
  scope.own(rainMesh);
  scope.own(rainMat);

  const rainPosBabX = new Float32Array(RAIN_COUNT);
  const rainPosBabY = new Float32Array(RAIN_COUNT);
  const rainPosBabZ = new Float32Array(RAIN_COUNT);
  const rainSpeed = new Float32Array(RAIN_COUNT);
  const rainWidth = new Float32Array(RAIN_COUNT);
  const rainLen = new Float32Array(RAIN_COUNT);
  const rainMatBuf = new Float32Array(RAIN_COUNT * 16);
  const rainColorBuf = new Float32Array(RAIN_COUNT * 4);

  const writeRainInstance = (i: number) => {
    const off = i * 16;
    const w = rainWidth[i];
    // Clip both rotated half-extents, including the width of the streak.
    const [lo, hi] = WINDOW_PANES_Y[i % WINDOW_PANES_Y.length];
    const y = -rainPosBabZ[i], z = rainPosBabY[i];
    const l = Math.max(0, Math.min(rainLen[i],
      (2 * Math.min(y - lo, hi - y) - w * RAIN_COS) / RAIN_SIN,
      (2 * Math.min(z - RAIN_MIN_Z, RAIN_MAX_Z - z) - w * RAIN_SIN) / RAIN_COS,
    ));
    // Local plane lies in XY; map local X -> window horizontal slanted right, local Y -> slanted up, normal -> Babylon -X
    rainMatBuf[off + 0] = 0;
    rainMatBuf[off + 1] = -RAIN_SIN * w;
    rainMatBuf[off + 2] = RAIN_COS * w;
    rainMatBuf[off + 3] = 0;
    rainMatBuf[off + 4] = 0;
    rainMatBuf[off + 5] = RAIN_COS * l;
    rainMatBuf[off + 6] = RAIN_SIN * l;
    rainMatBuf[off + 7] = 0;
    rainMatBuf[off + 8] = -1;
    rainMatBuf[off + 9] = 0;
    rainMatBuf[off + 10] = 0;
    rainMatBuf[off + 11] = 0;
    rainMatBuf[off + 12] = rainPosBabX[i];
    rainMatBuf[off + 13] = rainPosBabY[i];
    rainMatBuf[off + 14] = rainPosBabZ[i];
    rainMatBuf[off + 15] = 1;
  };

  for (let i = 0; i < RAIN_COUNT; i++) {
    const paneIdx = i % WINDOW_PANES_Y.length;
    const [paneMin, paneMax] = WINDOW_PANES_Y[paneIdx];
    const byMin = paneMin + 0.05;
    const byMax = paneMax - 0.05;
    const bx = RAIN_MIN_X + rand() * (RAIN_MAX_X - RAIN_MIN_X);
    const by = byMin + rand() * (byMax - byMin);
    const bz = RAIN_MIN_Z + rand() * (RAIN_MAX_Z - RAIN_MIN_Z);
    // blenderToBabylon: (-bx, bz, -by)
    rainPosBabX[i] = -bx;
    rainPosBabY[i] = bz;
    rainPosBabZ[i] = -by;
    rainSpeed[i] = 2.4 + rand() * 1.8;
    rainWidth[i] = 0.018 + rand() * 0.012;
    rainLen[i] = 0.26 + rand() * 0.16;
    writeRainInstance(i);

    const cOff = i * 4;
    const bright = 0.90 + rand() * 0.10;
    rainColorBuf[cOff + 0] = bright;
    rainColorBuf[cOff + 1] = bright;
    rainColorBuf[cOff + 2] = bright;
    rainColorBuf[cOff + 3] = 0.72 + rand() * 0.28;
  }

  rainMesh.thinInstanceSetBuffer("matrix", rainMatBuf, 16, false);
  rainMesh.thinInstanceSetBuffer("color", rainColorBuf, 4, false);
  rainMesh.thinInstanceCount = RAIN_COUNT;

  // ---------------- 2. Sunlit Desk Zone Golden Dust Motes ----------------
  const dustTex = createDustMoteTexture(scene, scope);
  const dustMesh = MeshBuilder.CreatePlane("V3_CLS_DUST_MOTES", { size: 1 }, scene);
  dustMesh.isPickable = false;
  dustMesh.checkCollisions = false;
  dustMesh.alwaysSelectAsActiveMesh = true;

  const dustMat = new StandardMaterial("V3_CLS_DUST_MAT", scene);
  dustMat.disableLighting = true;
  dustMat.diffuseColor = Color3.White();
  dustMat.emissiveColor = Color3.White();
  dustMat.diffuseTexture = dustTex;
  dustMat.useAlphaFromDiffuseTexture = true;
  dustMat.alphaMode = Engine.ALPHA_COMBINE;
  dustMat.alpha = 0.78;
  dustMat.disableDepthWrite = true;
  dustMat.backFaceCulling = false;
  dustMesh.material = dustMat;
  scope.own(dustMesh);
  scope.own(dustMat);

  const dustBaseX = new Float32Array(DUST_COUNT);
  const dustBaseY = new Float32Array(DUST_COUNT);
  const dustBaseZ = new Float32Array(DUST_COUNT);
  const dustDriftSpeed = new Float32Array(DUST_COUNT);
  const dustPhase = new Float32Array(DUST_COUNT);
  const dustSize = new Float32Array(DUST_COUNT);
  const dustMatBuf = new Float32Array(DUST_COUNT * 16);
  const dustColorBuf = new Float32Array(DUST_COUNT * 4);

  for (let i = 0; i < DUST_COUNT; i++) {
    const bx = DUST_MIN_X + rand() * (DUST_MAX_X - DUST_MIN_X);
    const by = DUST_MIN_Y + rand() * (DUST_MAX_Y - DUST_MIN_Y);
    const bz = DUST_MIN_Z + rand() * (DUST_MAX_Z - DUST_MIN_Z);
    // blenderToBabylon: (-bx, bz, -by)
    dustBaseX[i] = -bx;
    dustBaseY[i] = bz;
    dustBaseZ[i] = -by;
    dustDriftSpeed[i] = 0.03 + rand() * 0.05;
    dustPhase[i] = rand() * Math.PI * 2;
    dustSize[i] = 0.055 + rand() * 0.048;

    const cOff = i * 4;
    dustColorBuf[cOff + 0] = 1.0;
    dustColorBuf[cOff + 1] = 0.92 + rand() * 0.08;
    dustColorBuf[cOff + 2] = 0.82 + rand() * 0.13;
    dustColorBuf[cOff + 3] = 0.75 + rand() * 0.25;
  }

  dustMesh.thinInstanceSetBuffer("matrix", dustMatBuf, 16, false);
  dustMesh.thinInstanceSetBuffer("color", dustColorBuf, 4, false);
  dustMesh.thinInstanceCount = DUST_COUNT;

  let rainAlpha = 0;
  let dustAlpha = 0.78;

  const updateDustInstances = (nowMs: number) => {
    const camWm = scene.activeCamera?.getWorldMatrix().m;
    const rx = camWm ? camWm[0] : 1;
    const ry = camWm ? camWm[1] : 0;
    const rz = camWm ? camWm[2] : 0;
    const ux = camWm ? camWm[4] : 0;
    const uy = camWm ? camWm[5] : 1;
    const uz = camWm ? camWm[6] : 0;
    const fx = camWm ? camWm[8] : 0;
    const fy = camWm ? camWm[9] : 0;
    const fz = camWm ? camWm[10] : 1;

    const t = nowMs * 0.001;
    for (let i = 0; i < DUST_COUNT; i++) {
      const p = dustPhase[i];
      const sp = dustDriftSpeed[i];
      const wx = dustBaseX[i] + Math.sin(t * (0.45 + sp * 4) + p) * 0.16;
      const wy =
        DUST_MIN_Z +
        (((dustBaseY[i] - DUST_MIN_Z + t * sp * 0.65 + Math.sin(t * 0.6 + p * 1.7) * 0.08) %
          (DUST_MAX_Z - DUST_MIN_Z)) +
          (DUST_MAX_Z - DUST_MIN_Z)) %
          (DUST_MAX_Z - DUST_MIN_Z);
      const wz = dustBaseZ[i] + Math.cos(t * (0.38 + sp * 3.5) + p * 1.3) * 0.18;
      const sz = dustSize[i] * (0.85 + 0.15 * Math.sin(t * 1.4 + p * 2.1));

      const off = i * 16;
      dustMatBuf[off + 0] = rx * sz;
      dustMatBuf[off + 1] = ry * sz;
      dustMatBuf[off + 2] = rz * sz;
      dustMatBuf[off + 3] = 0;
      dustMatBuf[off + 4] = ux * sz;
      dustMatBuf[off + 5] = uy * sz;
      dustMatBuf[off + 6] = uz * sz;
      dustMatBuf[off + 7] = 0;
      dustMatBuf[off + 8] = fx * sz;
      dustMatBuf[off + 9] = fy * sz;
      dustMatBuf[off + 10] = fz * sz;
      dustMatBuf[off + 11] = 0;
      dustMatBuf[off + 12] = wx;
      dustMatBuf[off + 13] = wy;
      dustMatBuf[off + 14] = wz;
      dustMatBuf[off + 15] = 1;

      dustColorBuf[i * 4 + 3] = 0.58 + 0.42 * (0.5 + 0.5 * Math.sin(t * 1.15 + p * 3.0));
    }
    dustMesh.thinInstanceBufferUpdated("matrix");
    dustMesh.thinInstanceBufferUpdated("color");
  };

  // Seed initial billboarded dust positions so frame 0 renders immediately
  updateDustInstances(0);

  return {
    update(dt: number, nowMs: number, rainOn: boolean): void {
      const clampedDt = Math.max(0, Math.min(0.1, dt));

      // Smooth 450ms fade in/out for window rain streaks
      const targetRainAlpha = rainOn ? 0.82 : 0;
      const rainFadeRate = clampedDt / 0.45;
      if (rainAlpha < targetRainAlpha) {
        rainAlpha = Math.min(targetRainAlpha, rainAlpha + rainFadeRate * 0.82);
      } else if (rainAlpha > targetRainAlpha) {
        rainAlpha = Math.max(targetRainAlpha, rainAlpha - rainFadeRate * 0.82);
      }
      rainMat.alpha = rainAlpha;

      if (rainAlpha > 0.005) {
        rainMesh.isVisible = true;
        for (let i = 0; i < RAIN_COUNT; i++) {
          const paneIdx = i % WINDOW_PANES_Y.length;
          const [paneMin, paneMax] = WINDOW_PANES_Y[paneIdx];
          const byMin = paneMin + 0.05;
          const byMax = paneMax - 0.05;
          const babZMin = -byMax;
          const babZMax = -byMin;
          const paneSpan = byMax - byMin;
          const step = rainSpeed[i] * clampedDt;
          let y = rainPosBabY[i] - step * RAIN_COS;
          let z = rainPosBabZ[i] - step * RAIN_SIN;
          if (y < RAIN_MIN_Z) {
            y += RAIN_MAX_Z - RAIN_MIN_Z;
            z = babZMin + rand() * paneSpan;
          } else if (z < babZMin) {
            z += paneSpan;
          } else if (z > babZMax) {
            z -= paneSpan;
          }
          rainPosBabY[i] = y;
          rainPosBabZ[i] = z;
          writeRainInstance(i);
        }
        rainMesh.thinInstanceBufferUpdated("matrix");
      } else {
        rainMesh.isVisible = false;
      }

      // Dust motes gently soften during rainy overcast mood
      const targetDustAlpha = rainOn ? 0.62 : 0.78;
      dustAlpha += (targetDustAlpha - dustAlpha) * Math.min(1, clampedDt * 2.8);
      dustMat.alpha = dustAlpha;
      updateDustInstances(nowMs);
    },
  };
}
