import {
  Color3,
  DynamicTexture,
  Engine,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  Quaternion,
  StandardMaterial,
  Texture,
  TransformNode,
  VertexBuffer,
  VertexData,
  type Scene,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import { blenderToBabylon } from "../../../world/coords";
import { BALL_RADIUS, type CourtDef, type HoopDef } from "./ballBody";

export type NetFeedbackKind = "score" | "dunk" | "rim";

export interface CourtVisualRig {
  readonly root: TransformNode;
  readonly spinNode: TransformNode;
  readonly shadowDisc: Mesh;
  readonly shadowMat: StandardMaterial;
  triggerNetFeedback(hoopId: string, kind: NetFeedbackKind): void;
  update(dt: number): void;
}

const TEX_W = 512;
const TEX_H = 256;
const NET_COLS = 12;
const NET_ROWS = 5; // 4 diamond cord bands = 4 * 12 * 2 = 96 ribbons = 192 tris/net
const NET_RING_HEIGHTS = [-0.015, -0.115, -0.225, -0.325, -0.42] as const;
const NET_RING_RADII = [0.225, 0.175, 0.132, 0.134, 0.144] as const;
const NET_RIBBON_HALF_W = [0.0068, 0.0062, 0.0058, 0.0054, 0.005] as const;

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

/** Deterministic integer hash in [0, 1) for pebbled composite leather grain. */
function hash2(ix: number, iy: number): number {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263);
  n = (n ^ (n >>> 13)) >>> 0;
  n = Math.imul(n, 1274126177) >>> 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

/**
 * Generates paired 512x256 equirectangular pebbled-leather Albedo + Bump DynamicTextures
 * with recessed matte charcoal 8-panel basketball seam grooves (no protruding black torus rings).
 */
function createBasketballTextures(
  scene: Scene,
  scope: ResourceScope,
  tag: string,
): { albedoTex: DynamicTexture; bumpTex: DynamicTexture } {
  const albedoTex = new DynamicTexture(
    `V3_BBALL_ALBEDO_${tag}`,
    { width: TEX_W, height: TEX_H },
    scene,
    true,
  );
  const bumpTex = new DynamicTexture(
    `V3_BBALL_BUMP_${tag}`,
    { width: TEX_W, height: TEX_H },
    scene,
    true,
  );
  scope.own(albedoTex);
  scope.own(bumpTex);

  albedoTex.wrapU = Texture.WRAP_ADDRESSMODE;
  albedoTex.wrapV = Texture.CLAMP_ADDRESSMODE;
  bumpTex.wrapU = Texture.WRAP_ADDRESSMODE;
  bumpTex.wrapV = Texture.CLAMP_ADDRESSMODE;

  const aCtx = albedoTex.getContext();
  const bCtx = bumpTex.getContext();
  const aImg = aCtx.getImageData(0, 0, TEX_W, TEX_H);
  const bImg = bCtx.getImageData(0, 0, TEX_W, TEX_H);
  const aData = aImg.data;
  const bData = bImg.data;

  // Classic 8-panel recessed seam geometry in unit-sphere space
  const seamHalf = 0.022;
  const seamFeather = 0.011;

  for (let py = 0; py < TEX_H; py++) {
    const v = (py + 0.5) / TEX_H;
    const lat = (v - 0.5) * Math.PI;
    const cosLat = Math.cos(lat);
    const sinLat = Math.sin(lat);
    // Keep pebble spacing roughly isotropic across latitude
    const pebbleFreqX = 160;
    const pebbleFreqY = 80;

    for (let px = 0; px < TEX_W; px++) {
      const u = (px + 0.5) / TEX_W;
      const lon = (u - 0.5) * Math.PI * 2;
      const x = cosLat * Math.cos(lon);
      const y = sinLat;
      const z = cosLat * Math.sin(lon);

      // 1. Equator seam (y = 0)
      const dEq = Math.abs(y);
      // 2. Prime meridian seam (z = 0)
      const dMer = Math.abs(z);
      // 3. Twin classic curved horseshoe side ribs wrapping +/-X caps
      //    Crosses equator at |x| = 0.34 and smoothly meets prime meridian near |y| = 0.80
      const ribTarget = 0.34 + 0.40 * y * y;
      const ribGrad = Math.hypot(1.0, 0.80 * y);
      const dRib = Math.abs(Math.abs(x) - ribTarget) / ribGrad;

      const dSeam = Math.min(dEq, dMer, dRib);
      const grooveMask = 1.0 - smoothstep(seamHalf - seamFeather * 0.4, seamHalf + seamFeather, dSeam);
      const shoulderMask =
        1.0 - smoothstep(seamHalf + seamFeather * 0.2, seamHalf + seamFeather * 2.4, dSeam);

      // Hex-staggered pebbled leather grain
      const gy = v * pebbleFreqY;
      const rowIdx = Math.floor(gy);
      const gx = (u * pebbleFreqX) * Math.max(0.28, cosLat) + (rowIdx & 1) * 0.5;
      const colIdx = Math.floor(gx);
      const fx = gx - colIdx - 0.5;
      const fy = gy - rowIdx - 0.5;
      const jx = (hash2(colIdx, rowIdx) - 0.5) * 0.18;
      const jy = (hash2(colIdx + 31, rowIdx + 17) - 0.5) * 0.18;
      const distPeb = Math.hypot(fx - jx, fy - jy);
      const radPeb = 0.34 + hash2(colIdx + 7, rowIdx + 53) * 0.08;
      const pebbleDome =
        distPeb < radPeb ? Math.sqrt(Math.max(0, 1 - (distPeb / radPeb) ** 2)) : 0;
      const pebHeightVar = 0.72 + hash2(colIdx + 91, rowIdx + 11) * 0.28;
      const pebble = pebbleDome * pebHeightVar;

      // Subtle panel-to-panel composite leather warmth variation (#B64513 .. #D45E24)
      const panelId =
        (y >= 0 ? 1 : 0) +
        (z >= 0 ? 2 : 0) +
        (Math.abs(x) > ribTarget ? 4 : 0);
      const panelTint = (hash2(panelId * 13, 5) - 0.5) * 14;
      const fineGrain = (hash2(px * 3 + 11, py * 3 + 29) - 0.5) * 7;

      // Base warm brown-orange composite leather (#C6511A -> rgb 198, 81, 26)
      const crownShade = 0.88 + pebble * 0.22 - shoulderMask * 0.14;
      const lr = (198 + panelTint + fineGrain) * crownShade;
      const lg = (81 + panelTint * 0.52 + fineGrain * 0.45) * crownShade;
      const lb = (26 + panelTint * 0.25 + fineGrain * 0.22) * crownShade;

      // Blend cleanly into matte charcoal recessed rubber groove (#171413)
      const r = Math.max(0, Math.min(255, lr * (1 - grooveMask) + 23 * grooveMask));
      const g = Math.max(0, Math.min(255, lg * (1 - grooveMask) + 20 * grooveMask));
      const b = Math.max(0, Math.min(255, lb * (1 - grooveMask) + 19 * grooveMask));

      const idx = (py * TEX_W + px) * 4;
      aData[idx + 0] = r;
      aData[idx + 1] = g;
      aData[idx + 2] = b;
      aData[idx + 3] = 255;

      // Height / Bump: pebbled domes (118..244) with crisp recessed U-channel seams (24..44)
      const leatherH = 0.46 + pebble * 0.50 - shoulderMask * 0.10;
      const seamH = 0.08 + 0.06 * smoothstep(0, seamHalf, dSeam);
      const hVal = Math.max(
        0,
        Math.min(255, Math.round((leatherH * (1 - grooveMask) + seamH * grooveMask) * 255)),
      );
      bData[idx + 0] = hVal;
      bData[idx + 1] = hVal;
      bData[idx + 2] = hVal;
      bData[idx + 3] = 255;
    }
  }

  aCtx.putImageData(aImg, 0, 0);
  bCtx.putImageData(bImg, 0, 0);
  albedoTex.update(false);
  bumpTex.update(false);

  return { albedoTex, bumpTex };
}

/** 128x128 radial Gaussian soft floor contact shadow (alpha-only black disc). */
function createSoftShadowTexture(
  scene: Scene,
  scope: ResourceScope,
  tag: string,
): DynamicTexture {
  const size = 128;
  const tex = new DynamicTexture(
    `V3_BBALL_SHADOW_TEX_${tag}`,
    { width: size, height: size },
    scene,
    false,
  );
  scope.own(tex);
  tex.hasAlpha = true;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;

  const ctx = tex.getContext();
  const img = ctx.getImageData(0, 0, size, size);
  const data = img.data;
  const half = size * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x + 0.5 - half) / half;
      const dy = (y + 0.5 - half) / half;
      const r2 = dx * dx + dy * dy;
      const edgeFade = 1.0 - smoothstep(0.68, 1.0, Math.sqrt(r2));
      const gauss = Math.exp(-r2 * 4.2) * edgeFade;
      const idx = (y * size + x) * 4;
      data[idx + 0] = 0;
      data[idx + 1] = 0;
      data[idx + 2] = 0;
      data[idx + 3] = Math.max(0, Math.min(255, Math.round(gauss * 255)));
    }
  }
  ctx.putImageData(img, 0, 0);
  tex.update(false);
  return tex;
}

interface NetRig {
  readonly hoopId: string;
  readonly mesh: Mesh;
  readonly positions: Float32Array;
  readonly normals: Float32Array;
  readonly ringMesh: Mesh;
  readonly ringMat: StandardMaterial;
  // Local knot coordinates (relative to rim center in Babylon space)
  readonly knotX: Float32Array;
  readonly knotY: Float32Array;
  readonly knotZ: Float32Array;
  // Spring animation state
  active: boolean;
  mode: NetFeedbackKind;
  elapsed: number;
  duration: number;
  ringElapsed: number;
  ringDuration: number;
  ringMaxScale: number;
}

const TOTAL_KNOTS = NET_ROWS * NET_COLS;
const TOTAL_RIBBONS = (NET_ROWS - 1) * NET_COLS * 2; // 96 ribbons
const TOTAL_VERTS = TOTAL_RIBBONS * 4;

/** Writes open-weave diamond nylon ribbon geometry from knot coordinates with zero GC allocation. */
function writeNetVertices(rig: NetRig): void {
  const { positions, normals, knotX, knotY, knotZ } = rig;
  let vIdx = 0;

  for (let r = 0; r < NET_ROWS - 1; r++) {
    const hwA = NET_RIBBON_HALF_W[r];
    const hwB = NET_RIBBON_HALF_W[r + 1];
    const oddRow = (r & 1) === 1;

    for (let c = 0; c < NET_COLS; c++) {
      const a = r * NET_COLS + c;
      const ax = knotX[a];
      const ay = knotY[a];
      const az = knotZ[a];

      // Even row connects to (c) and (c - 1); odd row connects to (c) and (c + 1)
      const c2 = oddRow ? (c + 1) % NET_COLS : (c - 1 + NET_COLS) % NET_COLS;
      for (let branch = 0; branch < 2; branch++) {
        const bc = branch === 0 ? c : c2;
        const b = (r + 1) * NET_COLS + bc;
        const bx = knotX[b];
        const by = knotY[b];
        const bz = knotZ[b];

        // Cord tangent T = B - A
        let tx = bx - ax;
        let ty = by - ay;
        let tz = bz - az;
        const tLen = Math.hypot(tx, ty, tz) || 1;
        tx /= tLen;
        ty /= tLen;
        tz /= tLen;

        // Outward radial vector R at strand midpoint in Babylon XZ plane
        let rx = (ax + bx) * 0.5;
        let rz = (az + bz) * 0.5;
        const rLen = Math.hypot(rx, rz) || 1;
        rx /= rLen;
        rz /= rLen;

        // Side width axis W = normalize(cross(T, R)) tangent to net cylinder
        let wx = ty * rz;
        let wy = tz * rx - tx * rz;
        let wz = -ty * rx;
        const wLen = Math.hypot(wx, wy, wz) || 1;
        wx /= wLen;
        wy /= wLen;
        wz /= wLen;

        const pBase = vIdx * 3;
        // v0: A - W
        positions[pBase + 0] = ax - wx * hwA;
        positions[pBase + 1] = ay - wy * hwA;
        positions[pBase + 2] = az - wz * hwA;
        // v1: A + W
        positions[pBase + 3] = ax + wx * hwA;
        positions[pBase + 4] = ay + wy * hwA;
        positions[pBase + 5] = az + wz * hwA;
        // v2: B + W
        positions[pBase + 6] = bx + wx * hwB;
        positions[pBase + 7] = by + wy * hwB;
        positions[pBase + 8] = bz + wz * hwB;
        // v3: B - W
        positions[pBase + 9] = bx - wx * hwB;
        positions[pBase + 10] = by - wy * hwB;
        positions[pBase + 11] = bz - wz * hwB;

        for (let k = 0; k < 4; k++) {
          const nOff = pBase + k * 3;
          normals[nOff + 0] = rx;
          normals[nOff + 1] = 0.08;
          normals[nOff + 2] = rz;
        }
        vIdx += 4;
      }
    }
  }
}

function updateNetKnotCoords(rig: NetRig, t: number, mode: NetFeedbackKind, active: boolean): void {
  const { knotX, knotY, knotZ } = rig;

  for (let r = 0; r < NET_ROWS; r++) {
    const baseR = NET_RING_RADII[r];
    const baseY = NET_RING_HEIGHTS[r];
    const stagger = (r & 1) === 1 ? Math.PI / NET_COLS : 0;
    const rowNorm = r / (NET_ROWS - 1); // 0 at rim, 1 at bottom hem

    let radialDelta = 0;
    let yDelta = 0;
    let twist = 0;

    if (active && r > 0) {
      if (mode === "score") {
        // 560ms damped spring swish: belly bulges +0.075m, hem kicks up +0.095m
        const env = Math.exp(-t * 4.4);
        const bellyWeight = Math.sin(rowNorm * Math.PI * 0.85);
        const hemWeight = rowNorm * rowNorm;
        radialDelta = 0.075 * env * Math.sin(t * 20.0) * bellyWeight;
        yDelta = 0.095 * env * Math.max(0, Math.sin(t * 14.0 - 0.15)) * hemWeight;
        twist = 0.18 * env * Math.sin(t * 12.0) * rowNorm;
      } else if (mode === "dunk") {
        // Violent downward yank -0.065m then whip rebound upward +0.115m
        const env = Math.exp(-t * 3.8);
        const yank = t < 0.11 ? -0.065 * Math.sin((t / 0.11) * Math.PI * 0.5) : 0;
        const rebound = t >= 0.11 ? 0.115 * Math.exp(-(t - 0.11) * 4.6) * Math.sin((t - 0.11) * 15.0) : 0;
        radialDelta = 0.085 * env * Math.sin(t * 18.0) * Math.sin(rowNorm * Math.PI * 0.88);
        yDelta = (yank + Math.max(0, rebound)) * rowNorm;
        twist = 0.24 * env * Math.sin(t * 10.5) * rowNorm;
      } else {
        // 240ms crisp high-frequency rim tremor concentrated near upper loops
        const env = Math.exp(-t * 10.0);
        const upperWeight = 1.0 - rowNorm * 0.45;
        radialDelta = 0.018 * env * Math.sin(t * 62.0) * upperWeight;
        yDelta = 0.010 * env * Math.cos(t * 58.0) * upperWeight;
      }
    }

    const rad = Math.max(0.08, baseR + radialDelta);
    for (let c = 0; c < NET_COLS; c++) {
      const ang = (c / NET_COLS) * Math.PI * 2 + stagger + twist;
      const idx = r * NET_COLS + c;
      knotX[idx] = Math.cos(ang) * rad;
      knotY[idx] = baseY + yDelta;
      knotZ[idx] = Math.sin(ang) * rad;
    }
  }
}

/** Builds a flat 16-segment annular glow ring (32 tris) for rim feedback pulses. */
function createRimPulseRing(
  scene: Scene,
  scope: ResourceScope,
  name: string,
  innerR: number,
  outerR: number,
): { mesh: Mesh; mat: StandardMaterial } {
  const segs = 16;
  const positions = new Float32Array((segs + 1) * 2 * 3);
  const normals = new Float32Array((segs + 1) * 2 * 3);
  const indices: number[] = [];

  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    const ca = Math.cos(a);
    const sa = Math.sin(a);
    const pOff = i * 6;
    positions[pOff + 0] = ca * innerR;
    positions[pOff + 1] = 0;
    positions[pOff + 2] = sa * innerR;
    positions[pOff + 3] = ca * outerR;
    positions[pOff + 4] = 0;
    positions[pOff + 5] = sa * outerR;

    normals[pOff + 0] = 0;
    normals[pOff + 1] = 1;
    normals[pOff + 2] = 0;
    normals[pOff + 3] = 0;
    normals[pOff + 4] = 1;
    normals[pOff + 5] = 0;

    if (i < segs) {
      const v0 = i * 2;
      const v1 = v0 + 1;
      const v2 = v0 + 2;
      const v3 = v0 + 3;
      indices.push(v0, v1, v2, v2, v1, v3);
    }
  }

  const mesh = new Mesh(name, scene);
  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.indices = indices;
  vd.applyToMesh(mesh, false);
  mesh.isPickable = false;
  mesh.checkCollisions = false;

  const mat = new StandardMaterial(`${name}_MAT`, scene);
  mat.disableLighting = true;
  mat.diffuseColor = Color3.Black();
  mat.emissiveColor = new Color3(1.0, 0.77, 0.36);
  mat.alpha = 0;
  mat.alphaMode = Engine.ALPHA_ADD;
  mat.disableDepthWrite = true;
  mat.backFaceCulling = false;
  mesh.material = mat;
  mesh.isVisible = false;

  scope.own(mesh);
  scope.own(mat);
  return { mesh, mat };
}

function createNetRig(
  scene: Scene,
  scope: ResourceScope,
  netMat: PBRMaterial,
  tag: string,
  hoop: HoopDef,
): NetRig {
  const positions = new Float32Array(TOTAL_VERTS * 3);
  const normals = new Float32Array(TOTAL_VERTS * 3);
  const indices = new Uint16Array(TOTAL_RIBBONS * 6);

  for (let i = 0; i < TOTAL_RIBBONS; i++) {
    const vBase = i * 4;
    const iBase = i * 6;
    indices[iBase + 0] = vBase + 0;
    indices[iBase + 1] = vBase + 1;
    indices[iBase + 2] = vBase + 2;
    indices[iBase + 3] = vBase + 0;
    indices[iBase + 4] = vBase + 2;
    indices[iBase + 5] = vBase + 3;
  }

  const knotX = new Float32Array(TOTAL_KNOTS);
  const knotY = new Float32Array(TOTAL_KNOTS);
  const knotZ = new Float32Array(TOTAL_KNOTS);

  const mesh = new Mesh(`V3_BBALL_NET_${tag}_${hoop.id}`, scene);
  const rimBab = blenderToBabylon(hoop.rimCenterB);
  mesh.position.copyFrom(rimBab);
  mesh.isPickable = false;
  mesh.checkCollisions = false;
  mesh.material = netMat;

  const { mesh: ringMesh, mat: ringMat } = createRimPulseRing(
    scene,
    scope,
    `V3_BBALL_RING_${tag}_${hoop.id}`,
    0.215,
    0.285,
  );
  ringMesh.position.set(rimBab.x, rimBab.y + 0.015, rimBab.z);

  const rig: NetRig = {
    hoopId: hoop.id,
    mesh,
    positions,
    normals,
    ringMesh,
    ringMat,
    knotX,
    knotY,
    knotZ,
    active: false,
    mode: "score",
    elapsed: 0,
    duration: 0.56,
    ringElapsed: 0,
    ringDuration: 0.36,
    ringMaxScale: 1.78,
  };

  updateNetKnotCoords(rig, 0, "score", false);
  writeNetVertices(rig);

  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.indices = indices;
  vd.applyToMesh(mesh, true);

  scope.own(mesh);
  return rig;
}

/**
 * Builds the entire court-scoped visual kit inside `scope`:
 * - 512x256 pebbled PBR basketball (albedo + bump, 8-panel recessed seams, ~480 tris)
 * - 128x128 Gaussian radial soft contact shadow (16 tris)
 * - 2 deformable woven nylon hoop nets (~192 tris each) + rim pulse rings (32 tris each)
 * All DynamicTextures, materials, meshes, and nodes are explicitly registered with `scope.own(...)`.
 */
export function createBasketballVisualRig(
  scene: Scene,
  scope: ResourceScope,
  tag: string,
  court: CourtDef,
): CourtVisualRig {
  const { albedoTex, bumpTex } = createBasketballTextures(scene, scope, tag);
  const shadowTex = createSoftShadowTexture(scene, scope, tag);

  const root = new TransformNode(`V3_BBALL_ROOT_${tag}`, scene);
  const spinNode = new TransformNode(`V3_BBALL_SPIN_${tag}`, scene);
  spinNode.parent = root;
  spinNode.rotationQuaternion = Quaternion.Identity();
  scope.own(spinNode);
  scope.own(root);

  const sphere = MeshBuilder.CreateSphere(
    `V3_BBALL_SPHERE_${tag}`,
    { diameter: BALL_RADIUS * 2, segments: 16 },
    scene,
  );
  sphere.parent = spinNode;
  sphere.isPickable = false;
  sphere.checkCollisions = false;

  const leatherMat = new PBRMaterial(`V3_BBALL_PBR_${tag}`, scene);
  leatherMat.albedoTexture = albedoTex;
  leatherMat.bumpTexture = bumpTex;
  leatherMat.bumpTexture.level = 0.55;
  leatherMat.metallic = 0.04;
  leatherMat.roughness = 0.68;
  leatherMat.environmentIntensity = 0.85;
  sphere.material = leatherMat;
  scope.own(sphere);
  scope.own(leatherMat);

  const shadowDisc = MeshBuilder.CreateDisc(
    `V3_BBALL_SHADOW_${tag}`,
    { radius: BALL_RADIUS * 1.48, tessellation: 16 },
    scene,
  );
  shadowDisc.rotation.x = Math.PI * 0.5;
  shadowDisc.isPickable = false;
  shadowDisc.checkCollisions = false;

  const shadowMat = new StandardMaterial(`V3_BBALL_SHADOW_MAT_${tag}`, scene);
  shadowMat.disableLighting = true;
  shadowMat.diffuseColor = Color3.Black();
  shadowMat.emissiveColor = Color3.Black();
  shadowMat.diffuseTexture = shadowTex;
  shadowMat.useAlphaFromDiffuseTexture = true;
  shadowMat.alpha = 0.36;
  shadowMat.disableDepthWrite = true;
  shadowMat.backFaceCulling = false;
  shadowMat.zOffset = -1;
  shadowDisc.material = shadowMat;
  scope.own(shadowDisc);
  scope.own(shadowMat);

  // Shared woven cream-white nylon cord material for both hoops of the active court
  const netMat = new PBRMaterial(`V3_BBALL_NET_MAT_${tag}`, scene);
  netMat.albedoColor = new Color3(0.94, 0.93, 0.90);
  netMat.emissiveColor = new Color3(0.08, 0.08, 0.07);
  netMat.metallic = 0.0;
  netMat.roughness = 0.82;
  netMat.backFaceCulling = false;
  netMat.twoSidedLighting = true;
  scope.own(netMat);

  const nets: NetRig[] = court.hoops.map((hoop) => createNetRig(scene, scope, netMat, tag, hoop));
  const netByHoopId = new Map<string, NetRig>(nets.map((n) => [n.hoopId, n]));

  return {
    root,
    spinNode,
    shadowDisc,
    shadowMat,
    triggerNetFeedback(hoopId: string, kind: NetFeedbackKind): void {
      const rig = netByHoopId.get(hoopId);
      if (!rig) return;
      rig.active = true;
      rig.mode = kind;
      rig.elapsed = 0;
      rig.ringElapsed = 0;
      if (kind === "score") {
        rig.duration = 0.56;
        rig.ringDuration = 0.36;
        rig.ringMaxScale = 1.78;
        rig.ringMat.emissiveColor.set(1.0, 0.77, 0.36); // #FFC45C warm gold
      } else if (kind === "dunk") {
        rig.duration = 0.68;
        rig.ringDuration = 0.42;
        rig.ringMaxScale = 2.02;
        rig.ringMat.emissiveColor.set(0.92, 0.33, 0.17); // #EA552B fiery terracotta
      } else {
        rig.duration = 0.24;
        rig.ringDuration = 0.24;
        rig.ringMaxScale = 1.44;
        rig.ringMat.emissiveColor.set(0.86, 0.90, 0.96); // cool silver glint
      }
      rig.ringMesh.isVisible = true;
    },
    update(dt: number): void {
      if (dt <= 0) return;
      for (const rig of nets) {
        if (rig.active) {
          rig.elapsed += dt;
          if (rig.elapsed >= rig.duration) {
            rig.active = false;
            rig.elapsed = 0;
            updateNetKnotCoords(rig, 0, rig.mode, false);
          } else {
            updateNetKnotCoords(rig, rig.elapsed, rig.mode, true);
          }
          writeNetVertices(rig);
          rig.mesh.updateVerticesData(VertexBuffer.PositionKind, rig.positions, false, false);
          rig.mesh.updateVerticesData(VertexBuffer.NormalKind, rig.normals, false, false);
        }

        if (rig.ringMesh.isVisible) {
          rig.ringElapsed += dt;
          const frac = rig.ringElapsed / rig.ringDuration;
          if (frac >= 1) {
            rig.ringMesh.isVisible = false;
            rig.ringMat.alpha = 0;
          } else {
            const ease = 1 - Math.pow(1 - frac, 3);
            const scale = 1.0 + (rig.ringMaxScale - 1.0) * ease;
            rig.ringMesh.scaling.set(scale, 1, scale);
            const peak = rig.mode === "dunk" ? 0.95 : rig.mode === "score" ? 0.85 : 0.72;
            rig.ringMat.alpha = peak * (1 - frac);
          }
        }
      }
    },
  };
}
