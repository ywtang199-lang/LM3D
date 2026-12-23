import {
  Color3,
  DynamicTexture,
  Mesh,
  PBRMaterial,
  Scene,
  StandardMaterial,
  Texture,
  TransformNode,
  VertexData,
} from "@babylonjs/core";

export type UniformVariant = "A" | "B" | "C";
export type HairStyle = "short" | "fringe" | "ponytail";

export interface StudentRigOptions {
  namePrefix: string;
  uniform?: UniformVariant;
  hair?: HairStyle;
  backpack?: boolean;
  scale?: number;
}

export interface StudentGaitPose {
  bobY: number;
  torsoPitch: number;
  torsoTwist: number;
  headPitch: number;
  hipL: number;
  hipR: number;
  kneeL: number;
  kneeR: number;
  armPitchL: number;
  armPitchR: number;
  armAbductL: number;
  armAbductR: number;
  elbowL: number;
  elbowR: number;
  ponytailPitch: number;
}

export interface StudentCharacterRig {
  readonly root: TransformNode;
  readonly hipBase: TransformNode;
  readonly torsoTilt: TransformNode;
  readonly headPivot: TransformNode;
  readonly hipL: TransformNode;
  readonly hipR: TransformNode;
  readonly kneeL: TransformNode;
  readonly kneeR: TransformNode;
  readonly shoulderL: TransformNode;
  readonly shoulderR: TransformNode;
  readonly elbowL: TransformNode;
  readonly elbowR: TransformNode;
  readonly ponytailPivot: TransformNode | null;
  readonly shadowDisc: Mesh | { position: { y: number }; scaling: { set(x: number, y: number, z: number): void }; setEnabled(v: boolean): void } | null;
  applyPose(pose: StudentGaitPose): void;
  setEnabled(enabled: boolean): void;
}

/**
 * Evaluate anatomically grounded two-segment gait in Babylon left-handed space:
 * - Forward pitch of +Y torso/head: rotation.x > 0
 * - Forward swing of -Y thigh/arm: rotation.x < 0
 * - Single-direction backward knee flexion: rotation.x >= 0 (walk ~40 deg, run ~63 deg)
 * - Single-direction forward elbow flexion: rotation.x <= 0 (walk ~13-28 deg, run ~47-68 deg)
 */
export function evaluateStudentGait(
  phase: number,
  runBlend: number,
): StudentGaitPose {
  const rb = Math.max(0, Math.min(1, runBlend));
  const lerp = (a: number, b: number): number => a + (b - a) * rb;

  const hipAmp = lerp(0.42, 0.68);
  const kneeAmp = lerp(0.70, 1.10); // ~40 deg walk, ~63 deg jog/sprint
  const armAmp = lerp(0.40, 0.72);
  const armAbduct = lerp(0.075, 0.095);
  const elbowBase = lerp(0.22, 0.80);
  const elbowSwing = lerp(0.26, 0.36);
  const torsoLean = lerp(0.038, 0.135);
  const twistAmp = lerp(0.046, 0.072);
  const bobAmp = lerp(0.026, 0.052);

  const evalLeg = (s: number): { hip: number; knee: number } => {
    const hip = -hipAmp * (Math.sin(s) - 0.06 * Math.cos(2 * s));
    const swingKnee = Math.pow(Math.max(0, Math.sin(s + 1.22)), 1.45);
    const loadKnee = 0.09 * Math.pow(Math.max(0, Math.sin(s - 1.35)), 2);
    const knee = Math.max(0, kneeAmp * swingKnee + kneeAmp * loadKnee);
    return { hip, knee };
  };

  const legL = evalLeg(phase);
  const legR = evalLeg(phase + Math.PI);

  // Arms swing opposite the legs; elbow bends forward MORE during the forward arm drive.
  const armPitchL = armAmp * Math.sin(phase) - rb * 0.10;
  const armPitchR = -armAmp * Math.sin(phase) - rb * 0.10;
  const elbowL = -(elbowBase + elbowSwing * Math.max(0, Math.sin(-phase + 0.25)));
  const elbowR = -(elbowBase + elbowSwing * Math.max(0, Math.sin(phase + 0.25)));

  const bobY = Math.abs(Math.cos(phase)) * bobAmp - rb * 0.012;
  const torsoTwist = Math.sin(phase) * twistAmp;
  const ponytailPitch = 0.08 + rb * 0.18 + Math.sin(phase * 2 - 0.55) * lerp(0.09, 0.20);

  return {
    bobY,
    torsoPitch: torsoLean + Math.abs(Math.sin(phase)) * lerp(0.012, 0.028),
    torsoTwist,
    headPitch: -torsoLean * 0.58,
    hipL: legL.hip,
    hipR: legR.hip,
    kneeL: legL.knee,
    kneeR: legR.knee,
    armPitchL,
    armPitchR,
    armAbductL: -armAbduct,
    armAbductR: armAbduct,
    elbowL,
    elbowR,
    ponytailPitch: Math.max(0.02, ponytailPitch),
  };
}

export function evaluateStudentIdlePose(elapsed: number): StudentGaitPose {
  const breath = Math.sin(elapsed * 2.1);
  const sway = Math.sin(elapsed * 0.72);
  return {
    bobY: breath * 0.008,
    torsoPitch: 0.014 + breath * 0.008,
    torsoTwist: sway * 0.016,
    headPitch: -0.01 + Math.sin(elapsed * 1.15) * 0.014,
    hipL: -0.015,
    hipR: 0.015,
    kneeL: 0.03,
    kneeR: 0.02,
    armPitchL: -0.03 + breath * 0.015,
    armPitchR: 0.02 - breath * 0.015,
    armAbductL: -0.072 - breath * 0.008,
    armAbductR: 0.072 + breath * 0.008,
    elbowL: -0.16,
    elbowR: -0.15,
    ponytailPitch: 0.06 + Math.sin(elapsed * 1.7) * 0.025,
  };
}

export function evaluateStudentSitPose(elapsed: number): StudentGaitPose {
  const breath = Math.sin(elapsed * 2.0);
  return {
    bobY: -0.34 + breath * 0.006,
    torsoPitch: 0.04 + breath * 0.008,
    torsoTwist: 0,
    headPitch: -0.02,
    hipL: -1.42,
    hipR: -1.42,
    kneeL: 1.48,
    kneeR: 1.48,
    armPitchL: -0.42,
    armPitchR: -0.42,
    armAbductL: -0.10,
    armAbductR: 0.10,
    elbowL: -0.58,
    elbowR: -0.58,
    ponytailPitch: 0.05,
  };
}

interface LoftRing {
  y: number;
  rx: number;
  rz: number;
  ox?: number;
  oz?: number;
  /** Superellipse exponent: 2 = ellipse, >2 = subtly squared, <2 = pinched/tapered. */
  n?: number;
  /** Optional v coordinate override (defaults to interpolated ring index). */
  v?: number;
  /** Optional front/back z multiplier asymmetry for natural chest/calf/nose shaping. */
  zFrontScale?: number;
  zBackScale?: number;
}

interface LoftOptions {
  segments: number;
  uMin?: number;
  uMax?: number;
  vMin?: number;
  vMax?: number;
  capBottom?: boolean;
  capTop?: boolean;
  /** Rotate starting azimuth relative to -PI/2 (back center seam). */
  thetaOffset?: number;
  /** Legacy alias for thetaOffset. */
  phaseOffset?: number;
  /** Optional procedural vertex displacement (local space) applied before normals. */
  deform?: (x: number, y: number, z: number, u01: number, v01: number) => [number, number, number];
}

function signedPow(val: number, exp: number): number {
  return Math.sign(val) * Math.pow(Math.abs(val), exp);
}

/**
 * Smooth superellipse loft mesh builder with seamless cylindrical seam normal welding.
 * Winding follows Babylon LH outward normal convention: (a, b, c) and (b, d, c).
 * u = 0/1 maps to -Z (back seam), u = 0.25 to +X (right), u = 0.50 to +Z (front), u = 0.75 to -X (left).
 */
function buildLoftVertexData(rings: LoftRing[], opts: LoftOptions): VertexData {
  const segs = opts.segments;
  const stride = segs + 1;
  const uMin = opts.uMin ?? 0;
  const uMax = opts.uMax ?? 1;
  const vMin = opts.vMin ?? 0;
  const vMax = opts.vMax ?? 1;
  const thetaOffset = opts.thetaOffset ?? opts.phaseOffset ?? 0;

  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  for (let r = 0; r < rings.length; r++) {
    const ring = rings[r];
    const n = ring.n ?? 2.0;
    const exp = 2.0 / n;
    const v01 = ring.v !== undefined ? ring.v : r / Math.max(1, rings.length - 1);
    const v = vMin + (vMax - vMin) * v01;
    const ox = ring.ox ?? 0;
    const oz = ring.oz ?? 0;
    const zF = ring.zFrontScale ?? 1.0;
    const zB = ring.zBackScale ?? 1.0;

    for (let s = 0; s <= segs; s++) {
      const u01 = s / segs;
      const theta = -Math.PI * 0.5 + thetaOffset + u01 * Math.PI * 2;
      const ct = Math.cos(theta);
      const st = Math.sin(theta);
      let x = ox + ring.rx * signedPow(ct, exp);
      let z = oz + ring.rz * signedPow(st, exp) * (st >= 0 ? zF : zB);
      let y = ring.y;
      if (opts.deform) {
        [x, y, z] = opts.deform(x, y, z, u01, v01);
      }
      positions.push(x, y, z);
      uvs.push(uMin + (uMax - uMin) * u01, v);
    }
  }

  for (let r = 0; r < rings.length - 1; r++) {
    for (let s = 0; s < segs; s++) {
      const a = r * stride + s;
      const b = a + 1;
      const c = (r + 1) * stride + s;
      const d = c + 1;
      indices.push(a, b, c, b, d, c);
    }
  }

  // Optional clean flat/pole end caps so joints never reveal hollow interiors
  if (opts.capBottom && rings.length > 0) {
    const r0 = rings[0];
    const cIdx = positions.length / 3;
    const vBottom = vMin + (vMax - vMin) * (r0.v ?? 0);
    positions.push(r0.ox ?? 0, r0.y, r0.oz ?? 0);
    uvs.push((uMin + uMax) * 0.5, vBottom);
    for (let s = 0; s < segs; s++) {
      indices.push(s + 1, s, cIdx);
    }
  }

  if (opts.capTop && rings.length > 0) {
    const last = rings.length - 1;
    const rT = rings[last];
    const cIdx = positions.length / 3;
    const base = last * stride;
    const vTop = vMin + (vMax - vMin) * (rT.v ?? 1);
    positions.push(rT.ox ?? 0, rT.y, rT.oz ?? 0);
    uvs.push((uMin + uMax) * 0.5, vTop);
    for (let s = 0; s < segs; s++) {
      indices.push(base + s, base + s + 1, cIdx);
    }
  }

  const normals = new Array<number>(positions.length).fill(0);
  VertexData.ComputeNormals(positions, indices, normals);

  // Weld cylindrical seam normals between s = 0 and s = segs on every ring
  for (let r = 0; r < rings.length; r++) {
    const i0 = r * stride * 3;
    const i1 = (r * stride + segs) * 3;
    const nx = normals[i0] + normals[i1];
    const ny = normals[i0 + 1] + normals[i1 + 1];
    const nz = normals[i0 + 2] + normals[i1 + 2];
    const len = Math.hypot(nx, ny, nz) || 1;
    normals[i0] = normals[i1] = nx / len;
    normals[i0 + 1] = normals[i1 + 1] = ny / len;
    normals[i0 + 2] = normals[i1 + 2] = nz / len;
  }

  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.uvs = uvs;
  vd.indices = indices;
  return vd;
}

function mergeVertexDataList(parts: VertexData[]): VertexData {
  let totalPos = 0;
  let totalIdx = 0;
  for (const p of parts) {
    totalPos += (p.positions?.length ?? 0);
    totalIdx += (p.indices?.length ?? 0);
  }
  const positions = new Float32Array(totalPos);
  const normals = new Float32Array(totalPos);
  const uvs = new Float32Array((totalPos / 3) * 2);
  const indices = new Uint32Array(totalIdx);

  let posOff = 0;
  let uvOff = 0;
  let idxOff = 0;
  let vertOff = 0;

  for (const p of parts) {
    const pp = p.positions!;
    const pn = p.normals!;
    const pu = p.uvs!;
    const pi = p.indices!;
    positions.set(pp, posOff);
    normals.set(pn, posOff);
    uvs.set(pu, uvOff);
    for (let i = 0; i < pi.length; i++) {
      indices[idxOff + i] = pi[i] + vertOff;
    }
    vertOff += pp.length / 3;
    posOff += pp.length;
    uvOff += pu.length;
    idxOff += pi.length;
  }

  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.uvs = uvs;
  vd.indices = indices;
  return vd;
}

function createMeshFromVD(name: string, vd: VertexData, scene: Scene): Mesh {
  const mesh = new Mesh(name, scene);
  vd.applyToMesh(mesh, false);
  return mesh;
}

function transformVD(
  vd: VertexData,
  tx: number,
  ty: number,
  tz: number,
  rx = 0,
  ry = 0,
  rz = 0,
): VertexData {
  const pos = Array.from(vd.positions ?? []);
  const nor = Array.from(vd.normals ?? []);
  const cx = Math.cos(rx), sx = Math.sin(rx);
  const cy = Math.cos(ry), sy = Math.sin(ry);
  const cz = Math.cos(rz), sz = Math.sin(rz);

  const rotVec = (x: number, y: number, z: number): [number, number, number] => {
    // Babylon LH order: X -> Y -> Z
    let y1 = y * cx - z * sx;
    let z1 = y * sx + z * cx;
    let x1 = x;
    let x2 = x1 * cy + z1 * sy;
    let z2 = -x1 * sy + z1 * cy;
    let y2 = y1;
    let x3 = x2 * cz - y2 * sz;
    let y3 = x2 * sz + y2 * cz;
    return [x3, y3, z2];
  };

  for (let i = 0; i < pos.length; i += 3) {
    const [px, py, pz] = rotVec(pos[i], pos[i + 1], pos[i + 2]);
    pos[i] = px + tx;
    pos[i + 1] = py + ty;
    pos[i + 2] = pz + tz;
    const [nx, ny, nz] = rotVec(nor[i], nor[i + 1], nor[i + 2]);
    const nl = Math.hypot(nx, ny, nz) || 1;
    nor[i] = nx / nl;
    nor[i + 1] = ny / nl;
    nor[i + 2] = nz / nl;
  }

  const out = new VertexData();
  out.positions = pos;
  out.normals = nor;
  out.uvs = Array.from(vd.uvs ?? []);
  out.indices = Array.from(vd.indices ?? []);
  return out;
}

// =====================================================================
// Procedural PBR Texture Synthesis (Shared once per Babylon Scene)
// =====================================================================

function drawSchoolCrest(ctx: CanvasRenderingContext2D, cx: number, cy: number, r: number): void {
  ctx.save();
  // Soft fabric drop shadow behind embroidered crest
  ctx.fillStyle = "rgba(18, 28, 48, 0.20)";
  ctx.beginPath();
  ctx.arc(cx + 1, cy + 1.5, r + 1.5, 0, Math.PI * 2);
  ctx.fill();

  // Outer gold embroidered border
  ctx.fillStyle = "#CFA856";
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fill();

  // Deep Lushan royal-navy disk
  ctx.fillStyle = "#163B70";
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.87, 0, Math.PI * 2);
  ctx.fill();

  // Crisp ivory inner ring
  ctx.strokeStyle = "#E8EEF5";
  ctx.lineWidth = r * 0.08;
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.68, 0, Math.PI * 2);
  ctx.stroke();

  // Stylized mountain & open book emblem (Yuelu / Meixihu motif)
  ctx.fillStyle = "#76B7EE";
  ctx.beginPath();
  ctx.moveTo(cx - r * 0.42, cy + r * 0.14);
  ctx.lineTo(cx - r * 0.12, cy - r * 0.30);
  ctx.lineTo(cx + r * 0.08, cy - r * 0.06);
  ctx.lineTo(cx + r * 0.22, cy - r * 0.22);
  ctx.lineTo(cx + r * 0.44, cy + r * 0.14);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = "#F0D284";
  ctx.lineWidth = r * 0.09;
  ctx.beginPath();
  ctx.moveTo(cx - r * 0.36, cy + r * 0.22);
  ctx.quadraticCurveTo(cx - r * 0.16, cy + r * 0.34, cx, cy + r * 0.24);
  ctx.quadraticCurveTo(cx + r * 0.16, cy + r * 0.34, cx + r * 0.36, cy + r * 0.22);
  ctx.stroke();

  ctx.restore();
}

function drawUniformWeaveNoise(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  alpha = 0.032,
): void {
  ctx.save();
  ctx.fillStyle = `rgba(12, 18, 30, ${alpha})`;
  for (let row = y; row < y + h; row += 4) {
    ctx.fillRect(x, row, w, 1);
  }
  ctx.fillStyle = `rgba(255, 255, 255, ${alpha * 0.7})`;
  for (let col = x; col < x + w; col += 4) {
    ctx.fillRect(col, y, 1, h);
  }
  ctx.restore();
}

function createUniformAlbedoTexture(scene: Scene): DynamicTexture {
  const S = 1024;
  const tex = new DynamicTexture("TEX_STU_UNIFORM_ALBEDO", { width: S, height: S }, scene, true);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;

  // Fill neutral matte dark navy base
  ctx.fillStyle = "#18243B";
  ctx.fillRect(0, 0, S, S);

  // -----------------------------------------------------------------
  // Quadrant A (u:0..0.5, v:0.5..1 -> canvas x:0..512, y:0..512)
  // Authentic Lushan Meixihu HS Classic Jacket:
  //   Matte warm-white raglan upper + deep navy 16° V-stripe lower + sky-blue twin piping
  // -----------------------------------------------------------------
  {
    const x0 = 0;
    const W = 512;
    const H = 512;
    const cx = x0 + W * 0.5; // front center u=0.25

    // Deep navy lower torso
    ctx.fillStyle = "#17243D";
    ctx.fillRect(x0, 0, W, H);

    // Subtle vertical cloth AO shading across torso cylinder
    const bodyAO = ctx.createLinearGradient(x0, 0, x0 + W, 0);
    bodyAO.addColorStop(0.0, "rgba(6,10,20,0.22)");
    bodyAO.addColorStop(0.22, "rgba(6,10,20,0.06)");
    bodyAO.addColorStop(0.5, "rgba(255,255,255,0.03)");
    bodyAO.addColorStop(0.78, "rgba(6,10,20,0.06)");
    bodyAO.addColorStop(1.0, "rgba(6,10,20,0.22)");
    ctx.fillStyle = bodyAO;
    ctx.fillRect(x0, 0, W, H);

    // Warm matte white raglan upper yoke with 16-degree V-chevron dip on chest
    const vApexY = 304;
    const vSideY = 236; // ~tan(16°) * 128 ≈ 37 -> sharper heroic track chevron visually
    const vBackY = 232;
    const drawChevron = (yOffset: number): void => {
      ctx.beginPath();
      ctx.moveTo(x0, vBackY + yOffset);
      ctx.lineTo(x0 + W * 0.23, vSideY + yOffset);
      ctx.lineTo(cx, vApexY + yOffset);
      ctx.lineTo(x0 + W * 0.77, vSideY + yOffset);
      ctx.lineTo(x0 + W, vBackY + yOffset);
    };

    ctx.beginPath();
    ctx.moveTo(x0, 0);
    ctx.lineTo(x0 + W, 0);
    ctx.lineTo(x0 + W, vBackY);
    ctx.lineTo(x0 + W * 0.77, vSideY);
    ctx.lineTo(cx, vApexY);
    ctx.lineTo(x0 + W * 0.23, vSideY);
    ctx.lineTo(x0, vBackY);
    ctx.closePath();
    ctx.fillStyle = "#E7EBF1"; // matte warm-white (<0.92, never clips!)
    ctx.fill();

    // Subtle soft shading under shoulder slopes and back yoke
    const yokeShade = ctx.createLinearGradient(0, 48, 0, 304);
    yokeShade.addColorStop(0.0, "rgba(25, 38, 64, 0.08)");
    yokeShade.addColorStop(0.45, "rgba(255, 255, 255, 0.0)");
    yokeShade.addColorStop(1.0, "rgba(25, 38, 64, 0.10)");
    ctx.fillStyle = yokeShade;
    ctx.fillRect(x0, 48, W, 260);

    // Sky-blue + ivory twin piping right along the V-chevron boundary
    ctx.lineCap = "butt";
    ctx.lineJoin = "miter";
    drawChevron(0);
    ctx.strokeStyle = "#111A2E";
    ctx.lineWidth = 4;
    ctx.stroke();

    drawChevron(-6);
    ctx.strokeStyle = "#5DA5E2";
    ctx.lineWidth = 10;
    ctx.stroke();

    drawChevron(-16);
    ctx.strokeStyle = "#1E3A6A";
    ctx.lineWidth = 4;
    ctx.stroke();

    drawChevron(-22);
    ctx.strokeStyle = "#DCE5F0";
    ctx.lineWidth = 4;
    ctx.stroke();

    // Upturned deep-navy stand collar band + crisp sky/white rim line
    ctx.fillStyle = "#172540";
    ctx.fillRect(x0, 0, W, 62);
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(x0, 12, W, 4);
    ctx.fillStyle = "#E4EAF2";
    ctx.fillRect(x0, 18, W, 3);
    // Neckline collar seam shadow
    const collarAO = ctx.createLinearGradient(0, 62, 0, 90);
    collarAO.addColorStop(0, "rgba(12, 20, 38, 0.28)");
    collarAO.addColorStop(1, "rgba(12, 20, 38, 0)");
    ctx.fillStyle = collarAO;
    ctx.fillRect(x0, 62, W, 28);

    // Subtle raglan shoulder seam lines curving down from collar to sides
    ctx.strokeStyle = "rgba(40, 56, 84, 0.20)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx - 46, 62);
    ctx.quadraticCurveTo(cx - 98, 120, x0 + W * 0.23, 210);
    ctx.moveTo(cx + 46, 62);
    ctx.quadraticCurveTo(cx + 98, 120, x0 + W * 0.77, 210);
    ctx.stroke();

    // Waist subtle fold AO & elastic ribbed bottom hem
    ctx.fillStyle = "rgba(6, 10, 20, 0.25)";
    ctx.fillRect(x0, 456, W, 56);
    for (let rx = x0; rx < x0 + W; rx += 6) {
      ctx.fillStyle = "rgba(255,255,255,0.03)";
      ctx.fillRect(rx, 460, 2, 52);
    }
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(x0, 454, W, 3);

    // Center-front recessed zipper seam & pull tab
    ctx.fillStyle = "rgba(8, 12, 22, 0.45)";
    ctx.fillRect(cx - 4, 62, 8, 450);
    ctx.fillStyle = "#8B95A6";
    ctx.fillRect(cx - 1.5, 62, 3, 444);
    for (let zy = 68; zy < 498; zy += 7) {
      ctx.fillStyle = "rgba(20, 28, 44, 0.65)";
      ctx.fillRect(cx - 2, zy, 4, 2);
    }
    // Small brushed zipper pull at collar
    ctx.fillStyle = "#C3CBD6";
    ctx.fillRect(cx - 3.5, 70, 7, 13);

    // Side welt pocket trim hints
    ctx.strokeStyle = "rgba(8, 12, 22, 0.42)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(cx - 88, 355);
    ctx.lineTo(cx - 108, 422);
    ctx.moveTo(cx + 88, 355);
    ctx.lineTo(cx + 108, 422);
    ctx.stroke();

    // Left chest Lushan Meixihu circular school crest (nudged inward clear of outer strap)
    drawSchoolCrest(ctx, cx + 46, 174, 23);

    drawUniformWeaveNoise(ctx, x0, 0, W, H, 0.025);
  }

  // -----------------------------------------------------------------
  // Quadrant B (u:0.5..1.0, v:0.5..1 -> canvas x:512..1024, y:0..512)
  // Secondary Variant: Misty Sky-Blue & Warm-White Track Jacket
  // -----------------------------------------------------------------
  {
    const x0 = 512;
    const W = 512;
    const H = 512;
    const cx = x0 + W * 0.5;

    ctx.fillStyle = "#335E8F";
    ctx.fillRect(x0, 0, W, H);

    // Crisp white upper yoke dipping slightly in front
    ctx.beginPath();
    ctx.moveTo(x0, 0);
    ctx.lineTo(x0 + W, 0);
    ctx.lineTo(x0 + W, 206);
    ctx.lineTo(x0 + W * 0.78, 212);
    ctx.lineTo(cx, 252);
    ctx.lineTo(x0 + W * 0.22, 212);
    ctx.lineTo(x0, 206);
    ctx.closePath();
    ctx.fillStyle = "#E9EDF3";
    ctx.fill();

    const drawYokeLine = (yOff: number): void => {
      ctx.beginPath();
      ctx.moveTo(x0, 206 + yOff);
      ctx.lineTo(x0 + W * 0.22, 212 + yOff);
      ctx.lineTo(cx, 252 + yOff);
      ctx.lineTo(x0 + W * 0.78, 212 + yOff);
      ctx.lineTo(x0 + W, 206 + yOff);
    };
    drawYokeLine(2);
    ctx.strokeStyle = "#1B2E4E";
    ctx.lineWidth = 8;
    ctx.stroke();
    drawYokeLine(11);
    ctx.strokeStyle = "#E4EAF2";
    ctx.lineWidth = 4;
    ctx.stroke();

    // Stand collar
    ctx.fillStyle = "#223F69";
    ctx.fillRect(x0, 0, W, 62);
    ctx.fillStyle = "#E8EEF5";
    ctx.fillRect(x0, 14, W, 4);

    // Ribbed hem
    ctx.fillStyle = "#203B63";
    ctx.fillRect(x0, 456, W, 56);
    ctx.fillStyle = "#E2E8F0";
    ctx.fillRect(x0, 454, W, 3);

    // Front zipper
    ctx.fillStyle = "rgba(10, 18, 34, 0.38)";
    ctx.fillRect(cx - 3.5, 62, 7, 450);
    ctx.fillStyle = "#A0AABB";
    ctx.fillRect(cx - 1.2, 62, 2.4, 444);

    drawSchoolCrest(ctx, cx + 56, 152, 22);
    drawUniformWeaveNoise(ctx, x0, 0, W, H, 0.025);
  }

  // -----------------------------------------------------------------
  // Region C (u:0..0.5, v:0.25..0.5 -> canvas x:0..512, y:512..768)
  // Tertiary Variant: Summer Pale Slate-Blue Polo/Track Top + Navy Trim
  // -----------------------------------------------------------------
  {
    const x0 = 0;
    const y0 = 512;
    const W = 512;
    const H = 256;
    const cx = x0 + W * 0.5;

    ctx.fillStyle = "#6F97BE";
    ctx.fillRect(x0, y0, W, H);
    // Warm-white chest band
    ctx.fillStyle = "#E7ECF2";
    ctx.fillRect(x0, y0 + 68, W, 46);
    ctx.fillStyle = "#182742";
    ctx.fillRect(x0, y0 + 64, W, 5);
    ctx.fillRect(x0, y0 + 114, W, 5);

    // Navy collar
    ctx.fillStyle = "#182742";
    ctx.fillRect(x0, y0, W, 36);
    ctx.fillStyle = "#DCE5F0";
    ctx.fillRect(x0, y0 + 9, W, 3);

    // Bottom hem
    ctx.fillStyle = "#1B2E4E";
    ctx.fillRect(x0, y0 + 224, W, 32);

    // Short front placket
    ctx.fillStyle = "rgba(18, 28, 48, 0.35)";
    ctx.fillRect(cx - 4, y0 + 36, 8, 66);
    ctx.fillStyle = "#E8EEF5";
    ctx.beginPath();
    ctx.arc(cx, y0 + 50, 2.5, 0, Math.PI * 2);
    ctx.arc(cx, y0 + 70, 2.5, 0, Math.PI * 2);
    ctx.fill();

    drawSchoolCrest(ctx, cx + 56, y0 + 91, 17);
    drawUniformWeaveNoise(ctx, x0, y0, W, H, 0.025);
  }

  // -----------------------------------------------------------------
  // Sleeves & Forearm Cuffs (u:0.5..1.0, v:0.25..0.5 -> canvas x:512..1024, y:512..768)
  // -----------------------------------------------------------------
  {
    const y0 = 512;
    const H = 256;
    // Sleeve A (x:512..716): warm-white raglan upper transitioning to deep navy + sky-blue stripes
    ctx.fillStyle = "#E7EBF1";
    ctx.fillRect(512, y0, 204, 108);
    ctx.fillStyle = "#17243D";
    ctx.fillRect(512, y0 + 108, 204, H - 108);
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(512, y0 + 100, 204, 8);
    // Outer twin stripe down sleeve center
    ctx.fillStyle = "#DCE5F0";
    ctx.fillRect(512 + 95, y0 + 108, 5, H - 108);
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(512 + 104, y0 + 108, 5, H - 108);

    // Sleeve B (x:716..920): misty sky-blue with white twin stripes
    ctx.fillStyle = "#335E8F";
    ctx.fillRect(716, y0, 204, H);
    ctx.fillStyle = "#E7ECF2";
    ctx.fillRect(716, y0 + 78, 204, 10);
    ctx.fillStyle = "#E4EAF2";
    ctx.fillRect(716 + 96, y0, 5, H);
    ctx.fillStyle = "#9CC9F0";
    ctx.fillRect(716 + 104, y0, 4, H);

    // Forearm lower sleeve + ribbed wrist cuff (x:920..1024)
    ctx.fillStyle = "#16233C";
    ctx.fillRect(920, y0, 104, H);
    ctx.fillStyle = "#DCE5F0";
    ctx.fillRect(920 + 46, y0, 4, H - 34);
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(920 + 53, y0, 4, H - 34);
    // Ribbed cuff band at wrist bottom
    ctx.fillStyle = "#101A2E";
    ctx.fillRect(920, y0 + 216, 104, 40);
    ctx.fillStyle = "#E3E9F2";
    ctx.fillRect(920, y0 + 214, 104, 3);
    drawUniformWeaveNoise(ctx, 512, y0, 512, H, 0.028);
  }

  // -----------------------------------------------------------------
  // Track Pants (u:0..0.5, v:0..0.25 -> canvas x:0..512, y:768..1024)
  // Deep navy track pants + outer-side twin ivory & sky-blue stripe at u=0.125 (+X side!)
  // -----------------------------------------------------------------
  {
    const x0 = 0;
    const y0 = 768;
    const W = 512;
    const H = 256;
    ctx.fillStyle = "#151F35";
    ctx.fillRect(x0, y0, W, H);
    // Outer seam stripe strictly at +X (local u01=0.25 -> atlas x = 0 + 0.25*512 = 128)
    const sx = x0 + 128;
    ctx.fillStyle = "#E2E8F0";
    ctx.fillRect(sx - 12, y0, 9, H - 14);
    ctx.fillStyle = "#5DA5E2";
    ctx.fillRect(sx + 2, y0, 9, H - 14);
    // Ankle ribbed jogger cuff
    ctx.fillStyle = "#0F1729";
    ctx.fillRect(x0, y0 + H - 22, W, 22);
    // Soft knee/thigh crease AO
    const kneeAO = ctx.createLinearGradient(0, y0 + 90, 0, y0 + 170);
    kneeAO.addColorStop(0, "rgba(0,0,0,0)");
    kneeAO.addColorStop(0.5, "rgba(255,255,255,0.035)");
    kneeAO.addColorStop(1, "rgba(0,0,0,0.08)");
    ctx.fillStyle = kneeAO;
    ctx.fillRect(x0, y0 + 90, W, 80);
    drawUniformWeaveNoise(ctx, x0, y0, W, H, 0.028);
  }

  // -----------------------------------------------------------------
  // Sport Running Shoe (u:0.5..0.75, v:0..0.25 -> canvas x:512..768, y:768..1024)
  // Top = matte white mesh upper + navy swoosh, Mid = EVA midsole, Bottom = charcoal outsole
  // -----------------------------------------------------------------
  {
    const x0 = 512;
    const y0 = 768;
    const W = 256;
    const H = 256;
    // Matte white knit mesh upper
    ctx.fillStyle = "#DFE4EB";
    ctx.fillRect(x0, y0, W, 148);
    // Subtle athletic side wave accent
    ctx.fillStyle = "#192F52";
    ctx.beginPath();
    ctx.moveTo(x0 + 20, y0 + 124);
    ctx.quadraticCurveTo(x0 + 64, y0 + 68, x0 + 104, y0 + 114);
    ctx.lineTo(x0 + 104, y0 + 132);
    ctx.quadraticCurveTo(x0 + 60, y0 + 92, x0 + 20, y0 + 134);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(x0 + 236, y0 + 124);
    ctx.quadraticCurveTo(x0 + 192, y0 + 68, x0 + 152, y0 + 114);
    ctx.lineTo(x0 + 152, y0 + 132);
    ctx.quadraticCurveTo(x0 + 196, y0 + 92, x0 + 236, y0 + 134);
    ctx.closePath();
    ctx.fill();
    // Crisp sky-blue collar trim near shoe top
    ctx.fillStyle = "#5B9FDA";
    ctx.fillRect(x0, y0 + 8, W, 12);
    // Shoelace detail centered at front (x=640)
    ctx.fillStyle = "#C5CCD6";
    for (let ly = y0 + 38; ly < y0 + 108; ly += 14) {
      ctx.fillRect(x0 + 106, ly, 44, 5);
    }
    // White cushioned EVA midsole
    ctx.fillStyle = "#E8ECF1";
    ctx.fillRect(x0, y0 + 148, W, 62);
    ctx.fillStyle = "rgba(30, 42, 60, 0.14)";
    ctx.fillRect(x0, y0 + 178, W, 4);
    // Charcoal rubber anti-slip outsole
    ctx.fillStyle = "#252930";
    ctx.fillRect(x0, y0 + 210, W, 46);
    drawUniformWeaveNoise(ctx, x0, y0, W, 148, 0.022);
  }

  // -----------------------------------------------------------------
  // Canvas Backpack (u:0.75..1.0, v:0..0.25 -> canvas x:768..1024, y:768..1024)
  // -----------------------------------------------------------------
  {
    const x0 = 768;
    const y0 = 768;
    const W = 256;
    const H = 256;
    ctx.fillStyle = "#232D3F";
    ctx.fillRect(x0, y0, W, H);
    // Canvas coarse grid weave
    drawUniformWeaveNoise(ctx, x0, y0, W, H, 0.07);
    // Front stitched pocket border & recessed panel (centered at back u=0 -> x0 / x0+W or front u=0.5 -> x0+128)
    ctx.fillStyle = "#1B2333";
    ctx.fillRect(x0 + 52, y0 + 112, 152, 114);
    ctx.strokeStyle = "#324059";
    ctx.lineWidth = 3;
    ctx.strokeRect(x0 + 52, y0 + 112, 152, 114);
    // Muted amber woven zipper pull accent
    ctx.fillStyle = "#C38A38";
    ctx.fillRect(x0 + 56, y0 + 96, 144, 6);
    ctx.fillStyle = "#A9B2C2";
    ctx.fillRect(x0 + 122, y0 + 93, 12, 12);
    // Subtle corner wear AO
    ctx.fillStyle = "rgba(8, 12, 20, 0.25)";
    ctx.fillRect(x0, y0 + H - 18, W, 18);
  }

  tex.update(true);
  tex.anisotropicFilteringLevel = 4;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  return tex;
}

function createUniformOrmTexture(scene: Scene): DynamicTexture {
  const S = 512;
  const tex = new DynamicTexture("TEX_STU_UNIFORM_ORM", { width: S, height: S }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;

  // R=255 (AO unused), G=roughness*255, B=0 (metallic=0 everywhere)
  // Default cotton-poly fabric: roughness 0.88 -> 224
  ctx.fillStyle = "rgb(255, 224, 0)";
  ctx.fillRect(0, 0, S, S);

  // Subtle fabric micro variation so surfaces never read uniform CG plastic
  for (let y = 0; y < S; y += 8) {
    for (let x = 0; x < S; x += 8) {
      const jitter = ((x * 13 + y * 37) % 11) - 5;
      const g = Math.max(216, Math.min(234, 224 + jitter));
      ctx.fillStyle = `rgb(255, ${g}, 0)`;
      ctx.fillRect(x, y, 8, 8);
    }
  }

  // Front zipper teeth slightly lower roughness (~0.42 -> 107)
  ctx.fillStyle = "rgb(255, 107, 0)";
  ctx.fillRect(127, 31, 2, 222);
  ctx.fillRect(383, 31, 2, 222);

  // Shoe mesh upper: matte 0.84 -> 214
  ctx.fillStyle = "rgb(255, 214, 0)";
  ctx.fillRect(256, 384, 128, 74);
  // Shoe white rubber EVA midsole: 0.55 -> 140
  ctx.fillStyle = "rgb(255, 140, 0)";
  ctx.fillRect(256, 458, 128, 31);
  // Shoe dark rubber outsole: 0.78 -> 199
  ctx.fillStyle = "rgb(255, 199, 0)";
  ctx.fillRect(256, 489, 128, 23);

  // Canvas backpack: matte coarse cotton 0.90 -> 230
  ctx.fillStyle = "rgb(255, 230, 0)";
  ctx.fillRect(384, 384, 128, 128);

  tex.update(true);
  tex.gammaSpace = false;
  tex.anisotropicFilteringLevel = 4;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  return tex;
}

function createUniformBumpTexture(scene: Scene): DynamicTexture {
  const S = 512;
  const tex = new DynamicTexture("TEX_STU_UNIFORM_BUMP", { width: S, height: S }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const img = ctx.createImageData(S, S);
  const data = img.data;

  for (let y = 0; y < S; y++) {
    for (let x = 0; x < S; x++) {
      const isBackpack = x >= 384 && y >= 384;
      const isShoeMid = x >= 256 && x < 384 && y >= 458;
      let dx = 0;
      let dy = 0;
      if (isShoeMid) {
        // Fine horizontal molded EVA groove
        dy = y === 473 || y === 474 ? -0.45 : 0;
      } else if (isBackpack) {
        // Coarser canvas cross-hatch weave
        dx = Math.sin(x * 1.45) * 0.30;
        dy = Math.sin(y * 1.45) * 0.30;
      } else {
        // Fine cotton-polyester interlock knit micro-weave
        dx = Math.sin(x * 1.85 + y * 0.25) * 0.14;
        dy = Math.cos(y * 2.15 + x * 0.20) * 0.14;
        // Front zipper ridge on A/B torso quadrants
        if ((x === 127 || x === 383) && y > 30 && y < 252) dx = -0.6;
        if ((x === 129 || x === 385) && y > 30 && y < 252) dx = 0.6;
      }
      const nx = dx;
      const ny = dy;
      const nz = 1.0;
      const len = Math.hypot(nx, ny, nz) || 1;
      const i = (y * S + x) * 4;
      data[i] = Math.round(((nx / len) * 0.5 + 0.5) * 255);
      data[i + 1] = Math.round(((ny / len) * 0.5 + 0.5) * 255);
      data[i + 2] = Math.round(((nz / len) * 0.5 + 0.5) * 255);
      data[i + 3] = 255;
    }
  }

  ctx.putImageData(img, 0, 0);
  tex.update(true);
  tex.gammaSpace = false;
  tex.anisotropicFilteringLevel = 4;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  return tex;
}

function createSkinFaceTexture(scene: Scene): DynamicTexture {
  const S = 512;
  const tex = new DynamicTexture("TEX_STU_SKIN_FACE", { width: S, height: S }, scene, true);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;

  // Natural warm East Asian youth skin tone (matte, realistic)
  ctx.fillStyle = "#E1B89D";
  ctx.fillRect(0, 0, S, S);

  // Left half (u:0..0.5 -> canvas x:0..256) wraps head + neck (front center u=0.25 -> x=128)
  const fx = 128;

  // Subtle neck shadow strictly BELOW the chin (canvas y = 362..512 — never darkens jawline!)
  const neckGrad = ctx.createLinearGradient(0, 362, 0, 512);
  neckGrad.addColorStop(0.0, "rgba(155, 96, 68, 0.0)");
  neckGrad.addColorStop(0.45, "rgba(150, 92, 66, 0.22)");
  neckGrad.addColorStop(1.0, "rgba(128, 76, 54, 0.26)");
  ctx.fillStyle = neckGrad;
  ctx.fillRect(0, 362, 256, 150);

  // Subtle dark hairline blend along scalp/nape back so no bright skin flashes through layered hair
  ctx.fillStyle = "#261E1D";
  ctx.fillRect(0, 0, 256, 58);
  const backFade = ctx.createLinearGradient(0, 58, 0, 128);
  backFade.addColorStop(0, "rgba(38, 30, 29, 0.90)");
  backFade.addColorStop(1, "rgba(38, 30, 29, 0.0)");
  ctx.fillStyle = backFade;
  ctx.fillRect(0, 58, 256, 70);

  // Soft healthy cheek & nose-bridge warmth
  for (const bx of [fx - 28, fx + 28]) {
    const blush = ctx.createRadialGradient(bx, 228, 2, bx, 228, 24);
    blush.addColorStop(0, "rgba(222, 128, 110, 0.25)");
    blush.addColorStop(1, "rgba(222, 128, 110, 0.0)");
    ctx.fillStyle = blush;
    ctx.fillRect(bx - 26, 202, 52, 52);
  }

  // Natural arched eyebrows
  ctx.strokeStyle = "#332520";
  ctx.lineWidth = 4.4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(fx - 33, 168);
  ctx.quadraticCurveTo(fx - 20, 160, fx - 8, 166);
  ctx.moveTo(fx + 8, 166);
  ctx.quadraticCurveTo(fx + 20, 160, fx + 33, 168);
  ctx.stroke();

  // Bright expressive almond eyes (zero protruding black sphere eyeballs!)
  for (const side of [-1, 1] as const) {
    const ex = fx + side * 20;
    const ey = 193;

    // Clean warm sclera
    ctx.fillStyle = "#F4EFEA";
    ctx.beginPath();
    ctx.ellipse(ex, ey, 11.2, 8.2, side * 0.04, 0, Math.PI * 2);
    ctx.fill();

    // Rich warm dark-brown iris
    ctx.fillStyle = "#32221B";
    ctx.beginPath();
    ctx.arc(ex, ey, 6.4, 0, Math.PI * 2);
    ctx.fill();

    // Crisp pupil
    ctx.fillStyle = "#16100E";
    ctx.beginPath();
    ctx.arc(ex, ey, 3.1, 0, Math.PI * 2);
    ctx.fill();

    // Clear lively primary & secondary catchlights
    ctx.fillStyle = "rgba(255, 252, 248, 0.94)";
    ctx.beginPath();
    ctx.arc(ex - 2.1, ey - 2.2, 1.9, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(255, 252, 248, 0.60)";
    ctx.beginPath();
    ctx.arc(ex + 2.0, ey + 2.0, 0.9, 0, Math.PI * 2);
    ctx.fill();

    // Soft upper lash arc & subtle lower lid hint
    ctx.strokeStyle = "#261B17";
    ctx.lineWidth = 3.0;
    ctx.beginPath();
    ctx.moveTo(ex - 11.8, ey + 0.5);
    ctx.quadraticCurveTo(ex, ey - 10.2, ex + 11.8, ey + 0.8);
    ctx.stroke();

    ctx.strokeStyle = "rgba(128, 84, 68, 0.35)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(ex - 7.5, ey + 7.2);
    ctx.quadraticCurveTo(ex, ey + 9.2, ex + 7.5, ey + 7.2);
    ctx.stroke();
  }

  // Soft nose bridge & gentle tip shadow
  const noseShadow = ctx.createRadialGradient(fx, 234, 1, fx, 234, 10);
  noseShadow.addColorStop(0, "rgba(155, 98, 72, 0.28)");
  noseShadow.addColorStop(1, "rgba(155, 98, 72, 0.0)");
  ctx.fillStyle = noseShadow;
  ctx.fillRect(fx - 12, 222, 24, 24);

  // Short natural warm rose-terracotta gentle smile
  ctx.strokeStyle = "#B86E62";
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(fx - 9.5, 263);
  ctx.quadraticCurveTo(fx, 268.5, fx + 9.5, 263);
  ctx.stroke();
  ctx.strokeStyle = "rgba(148, 82, 72, 0.42)";
  ctx.lineWidth = 1.3;
  ctx.beginPath();
  ctx.moveTo(fx - 7.5, 264);
  ctx.quadraticCurveTo(fx, 265.2, fx + 7.5, 264);
  ctx.stroke();

  // Right half (x:256..512): warm smooth hand/ear skin with gentle knuckle warmth
  const palmGrad = ctx.createLinearGradient(256, 0, 256, S);
  palmGrad.addColorStop(0.0, "#DCB095");
  palmGrad.addColorStop(0.65, "#E2B99E");
  palmGrad.addColorStop(1.0, "#D39F82");
  ctx.fillStyle = palmGrad;
  ctx.fillRect(256, 0, 256, S);

  tex.update(true);
  tex.anisotropicFilteringLevel = 4;
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  return tex;
}

function createHairTextures(scene: Scene): { albedo: DynamicTexture; bump: DynamicTexture } {
  const S = 256;
  const albedo = new DynamicTexture("TEX_STU_HAIR_ALBEDO", { width: S, height: S }, scene, true);
  const actx = albedo.getContext() as unknown as CanvasRenderingContext2D;
  actx.fillStyle = "#1B181C";
  actx.fillRect(0, 0, S, S);

  // Directional vertical hair strand shading + soft crown sheen highlight band
  for (let x = 0; x < S; x++) {
    const wave = Math.sin(x * 0.48) * 0.5 + Math.cos(x * 1.13) * 0.5;
    const tone = Math.round(24 + wave * 12);
    actx.fillStyle = `rgb(${tone + 4}, ${tone}, ${tone + 6})`;
    actx.fillRect(x, 0, 1, S);
  }
  const sheenBand = actx.createLinearGradient(0, 48, 0, 152);
  sheenBand.addColorStop(0.0, "rgba(255,255,255,0)");
  sheenBand.addColorStop(0.45, "rgba(185,170,178,0.12)");
  sheenBand.addColorStop(0.62, "rgba(185,170,178,0.04)");
  sheenBand.addColorStop(1.0, "rgba(0,0,0,0.18)");
  actx.fillStyle = sheenBand;
  actx.fillRect(0, 48, S, 104);
  albedo.update(true);
  albedo.anisotropicFilteringLevel = 4;

  const bump = new DynamicTexture("TEX_STU_HAIR_BUMP", { width: S, height: S }, scene, false);
  const bctx = bump.getContext() as unknown as CanvasRenderingContext2D;
  const img = bctx.createImageData(S, S);
  const data = img.data;
  for (let y = 0; y < S; y++) {
    for (let x = 0; x < S; x++) {
      const dx = Math.sin(x * 0.92 + Math.sin(y * 0.08) * 1.2) * 0.38;
      const dy = Math.cos(y * 0.14) * 0.05;
      const nz = 1.0;
      const len = Math.hypot(dx, dy, nz) || 1;
      const i = (y * S + x) * 4;
      data[i] = Math.round(((dx / len) * 0.5 + 0.5) * 255);
      data[i + 1] = Math.round(((dy / len) * 0.5 + 0.5) * 255);
      data[i + 2] = Math.round(((nz / len) * 0.5 + 0.5) * 255);
      data[i + 3] = 255;
    }
  }
  bctx.putImageData(img, 0, 0);
  bump.update(true);
  bump.gammaSpace = false;
  return { albedo, bump };
}

function createSoftContactShadowTexture(scene: Scene): DynamicTexture {
  const tex = new DynamicTexture("TEX_STU_SOFT_SHADOW", { width: 64, height: 64 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const grad = ctx.createRadialGradient(32, 32, 4, 32, 32, 30);
  grad.addColorStop(0.0, "rgba(10, 14, 22, 0.52)");
  grad.addColorStop(0.55, "rgba(10, 14, 22, 0.24)");
  grad.addColorStop(1.0, "rgba(10, 14, 22, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 64, 64);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
}

// =====================================================================
// Anatomical Sculpted Geometry Builders (7.3-head HS student, 1.70 m)
// =====================================================================

function buildTorsoVD(variant: UniformVariant): VertexData {
  // UV region per uniform style
  const uv =
    variant === "A"
      ? { uMin: 0.0, uMax: 0.5, vMin: 0.5, vMax: 1.0 }
      : variant === "B"
        ? { uMin: 0.5, uMax: 1.0, vMin: 0.5, vMax: 1.0 }
        : { uMin: 0.0, uMax: 0.5, vMin: 0.25, vMax: 0.5 };

  // Local origin at waist pivot (world y = 0.90 m).
  // Hem sits at natural waist/hip line -0.052 (0.848 m) draping cleanly over pelvis,
  // stand collar rim at +0.502 (1.402 m), wide smooth trapezius slope absorbs sleeves cleanly.
  const rings: LoftRing[] = [
    { y: -0.052, rx: 0.178, rz: 0.112, n: 2.35, v: 0.00 }, // ribbed hem wrapping trouser waist
    { y: -0.010, rx: 0.184, rz: 0.116, n: 2.30, v: 0.09 }, // lower hem fullness
    { y: 0.048, rx: 0.168, rz: 0.108, n: 2.25, v: 0.20 },  // natural waist curve
    { y: 0.115, rx: 0.166, rz: 0.109, n: 2.25, v: 0.34 },  // upper waist
    { y: 0.205, rx: 0.178, rz: 0.117, n: 2.30, zFrontScale: 1.05, zBackScale: 0.98, v: 0.50 }, // lower chest
    { y: 0.295, rx: 0.194, rz: 0.118, n: 2.35, zFrontScale: 1.06, zBackScale: 1.02, v: 0.67 }, // full chest & blades
    { y: 0.355, rx: 0.196, rz: 0.112, n: 2.38, zFrontScale: 1.02, zBackScale: 0.98, v: 0.77 }, // broad shoulder line
    { y: 0.395, rx: 0.174, rz: 0.100, n: 2.28, v: 0.82 },  // wide collarbone/trapezius slope
    { y: 0.426, rx: 0.118, rz: 0.086, n: 2.12, v: 0.86 },  // inner shoulder transition
    { y: 0.448, rx: 0.082, rz: 0.076, n: 2.02, v: 0.89 },  // collar base
    { y: 0.464, rx: 0.070, rz: 0.070, n: 2.00, v: 0.91 },  // collar snug throat
    { y: 0.502, rx: 0.076, rz: 0.074, n: 2.00, v: 0.99 },  // stand-up track collar rim
  ];

  return buildLoftVertexData(rings, {
    segments: 16,
    ...uv,
    capBottom: true,
    capTop: true,
  });
}

function buildPelvisVD(): VertexData {
  // Deep navy track-pants pelvis bridge seated under hipBase (world y = 0.86 m)
  // Top tucked inside widened jacket hem; bottom bridges both hips seamlessly.
  // UV samples pure solid navy trouser region (u: 0.30..0.48, clear of twin stripe at u=0.226..0.271!).
  const rings: LoftRing[] = [
    { y: -0.052, rx: 0.115, rz: 0.082, n: 2.15, v: 0.06 },
    { y: -0.032, rx: 0.136, rz: 0.088, n: 2.20, v: 0.12 },
    { y: -0.008, rx: 0.150, rz: 0.091, n: 2.22, v: 0.17 },
    { y: 0.035, rx: 0.154, rz: 0.092, n: 2.22, v: 0.22 },
  ];
  return buildLoftVertexData(rings, {
    segments: 14,
    uMin: 0.30,
    uMax: 0.48,
    vMin: 0.06,
    vMax: 0.22,
    capBottom: true,
    capTop: true,
  });
}

function buildUpperArmVD(variant: "A" | "B"): VertexData {
  // Local origin at lowered/tucked shoulder socket (torso-local (±0.172, 0.352, -0.006)).
  // Top cap ends at +0.036 so the sleeve shoulder nests flush under the trapezius slope!
  const uMin = variant === "A" ? 0.5 : 0.7;
  const uMax = variant === "A" ? 0.7 : 0.9;
  const rings: LoftRing[] = [
    { y: -0.278, rx: 0.042, rz: 0.044, n: 2.0, v: 0.00 }, // tucked elbow cap inside forearm
    { y: -0.255, rx: 0.053, rz: 0.055, n: 2.0, v: 0.10 }, // flush elbow outer ring
    { y: -0.175, rx: 0.056, rz: 0.058, n: 2.1, v: 0.36 }, // mid sleeve taper
    { y: -0.085, rx: 0.060, rz: 0.063, n: 2.1, v: 0.64 }, // upper bicep sleeve
    { y: -0.008, rx: 0.062, rz: 0.064, n: 2.0, v: 0.86 }, // smooth deltoid fullness
    { y: 0.022, rx: 0.054, rz: 0.054, n: 2.0, v: 0.95 },  // tucked shoulder rim
    { y: 0.036, rx: 0.026, rz: 0.026, n: 2.0, v: 1.00 },  // flat low dome under trapezius
  ];
  return buildLoftVertexData(rings, {
    segments: 12,
    uMin,
    uMax,
    vMin: 0.25,
    vMax: 0.5,
    capBottom: true,
    capTop: true,
  });
}

function buildForearmSleeveVD(): VertexData {
  // Local origin at elbow pivot, hangs down to ribbed wrist cuff (-0.218 m).
  const rings: LoftRing[] = [
    { y: -0.218, rx: 0.036, rz: 0.038, n: 2.05, v: 0.02 }, // snug ribbed cuff rim
    { y: -0.188, rx: 0.043, rz: 0.045, n: 2.10, v: 0.16 }, // ribbed cuff bulge
    { y: -0.115, rx: 0.049, rz: 0.051, n: 2.05, v: 0.50 }, // forearm mid
    { y: -0.022, rx: 0.052, rz: 0.054, n: 2.00, v: 0.82 }, // upper forearm
    { y: 0.000, rx: 0.052, rz: 0.054, n: 2.00, v: 0.90 },  // flush match to upper arm elbow
    { y: 0.028, rx: 0.040, rz: 0.042, n: 2.00, v: 1.00 },  // inner elbow dome tucked inside sleeve
  ];
  return buildLoftVertexData(rings, {
    segments: 12,
    uMin: 0.9,
    uMax: 1.0,
    vMin: 0.25,
    vMax: 0.5,
    capBottom: true,
    capTop: true,
  });
}

function buildHandVD(side: -1 | 1): VertexData {
  // Attached to elbow pivot space at wrist y = -0.210 -> palm extends to -0.320.
  // Subtle palm flatness and slight inner thumb ridge (side=-1 left -> thumb on +X/+Z).
  const innerSign = side === -1 ? 1 : -1;
  const palmRings: LoftRing[] = [
    { y: -0.322, rx: 0.015, rz: 0.025, n: 2.1, oz: 0.004, v: 0.00 }, // fingertips
    { y: -0.296, rx: 0.019, rz: 0.036, n: 2.2, oz: 0.003, v: 0.26 }, // curved fingers
    { y: -0.262, rx: 0.022, rz: 0.040, n: 2.3, oz: 0.001, v: 0.55 }, // wide palm
    { y: -0.232, rx: 0.025, rz: 0.032, n: 2.1, oz: 0.000, v: 0.80 }, // palm heel
    { y: -0.206, rx: 0.026, rz: 0.027, n: 2.0, oz: 0.000, v: 1.00 }, // wrist tucked in cuff
  ];
  const palm = buildLoftVertexData(palmRings, {
    segments: 10,
    uMin: 0.52,
    uMax: 0.98,
    vMin: 0.05,
    vMax: 0.95,
    capBottom: true,
    capTop: true,
  });
  const thumbRings: LoftRing[] = [
    { y: -0.058, rx: 0.008, rz: 0.009, n: 2.0 },
    { y: -0.030, rx: 0.011, rz: 0.012, n: 2.0 },
    { y: 0.000, rx: 0.013, rz: 0.014, n: 2.0 },
  ];
  const thumb = transformVD(
    buildLoftVertexData(thumbRings, {
      segments: 8,
      uMin: 0.55,
      uMax: 0.95,
      vMin: 0.1,
      vMax: 0.9,
      capBottom: true,
      capTop: true,
    }),
    innerSign * 0.011,
    -0.232,
    0.030,
    -0.28,
    0,
    innerSign * 0.14,
  );
  return mergeVertexDataList([palm, thumb]);
}

function buildThighVD(): VertexData {
  // Local origin at hip pivot (world y = 0.86 m). Symmetric front/back so left leg
  // can cleanly rotate 180° around Y to place the twin outer stripe on -X!
  // Keeps full pant width across knee (-0.388) and tucks cap cleanly inside calf.
  const rings: LoftRing[] = [
    { y: -0.420, rx: 0.036, rz: 0.038, n: 2.00, v: 0.00 }, // hidden inner knee dome
    { y: -0.408, rx: 0.052, rz: 0.054, n: 2.00, v: 0.04 }, // gentle inner taper
    { y: -0.388, rx: 0.061, rz: 0.064, n: 2.05, v: 0.09 }, // flush knee cylinder width
    { y: -0.310, rx: 0.066, rz: 0.070, n: 2.10, v: 0.28 }, // lower thigh
    { y: -0.200, rx: 0.075, rz: 0.080, n: 2.12, v: 0.52 }, // mid thigh
    { y: -0.080, rx: 0.082, rz: 0.088, n: 2.15, v: 0.78 }, // upper thigh
    { y: 0.015, rx: 0.080, rz: 0.086, n: 2.10, v: 0.93 },  // hip root
    { y: 0.052, rx: 0.052, rz: 0.052, n: 2.00, v: 1.00 },  // tucked hip cap inside pelvis
  ];
  return buildLoftVertexData(rings, {
    segments: 12,
    uMin: 0.0,
    uMax: 0.5,
    vMin: 0.0,
    vMax: 0.25,
    capBottom: true,
    capTop: true,
  });
}

function buildCalfAndShoeVD(side: -1 | 1): VertexData {
  // Local origin at knee pivot (world y = 0.47 m). Bottom shoe sole sits at -0.470 m (world 0.000 m!).
  // Left leg (side=-1) flips only the UV seam rotation so the twin stripe runs down -X (outer side)!
  const calfRings: LoftRing[] = [
    { y: -0.405, rx: 0.044, rz: 0.047, n: 2.10, v: 0.05 }, // ankle ribbed jogger cuff
    { y: -0.355, rx: 0.049, rz: 0.053, n: 2.12, v: 0.20 }, // slim lower calf
    { y: -0.235, rx: 0.057, rz: 0.064, n: 2.05, zBackScale: 1.14, zFrontScale: 0.94, v: 0.50 }, // gastrocnemius curve
    { y: -0.115, rx: 0.060, rz: 0.064, n: 2.05, zBackScale: 1.06, zFrontScale: 0.98, v: 0.74 }, // upper shin
    { y: -0.025, rx: 0.059, rz: 0.062, n: 2.05, v: 0.89 }, // knee match
    { y: 0.000, rx: 0.059, rz: 0.062, n: 2.05, v: 0.94 },  // flush knee width eliminates seam line
    { y: 0.025, rx: 0.046, rz: 0.048, n: 2.00, v: 1.00 },  // inner knee dome tucked inside thigh
  ];
  const calf = buildLoftVertexData(calfRings, {
    segments: 12,
    uMin: 0.0,
    uMax: 0.5,
    vMin: 0.0,
    vMax: 0.25,
    phaseOffset: side === -1 ? Math.PI : 0,
    capBottom: true,
    capTop: true,
  });

  // Sculpted running shoe loft along Y-to-Z silhouette (height y = -0.470 .. -0.375)
  // Sole bottom flush at y = -0.470! Top collar tucked neatly inside jogger cuff.
  const shoeRings: LoftRing[] = [
    { y: -0.470, rx: 0.052, rz: 0.128, oz: 0.042, n: 2.35, zFrontScale: 1.04, zBackScale: 0.92, v: 0.02 }, // outsole base
    { y: -0.450, rx: 0.056, rz: 0.132, oz: 0.042, n: 2.35, zFrontScale: 1.05, zBackScale: 0.94, v: 0.19 }, // EVA midsole bottom
    { y: -0.432, rx: 0.053, rz: 0.126, oz: 0.038, n: 2.28, zFrontScale: 1.02, zBackScale: 0.92, v: 0.39 }, // EVA midsole top
    { y: -0.412, rx: 0.048, rz: 0.106, oz: 0.024, n: 2.20, zFrontScale: 1.04, zBackScale: 0.88, v: 0.62 }, // streamlined vamp
    { y: -0.392, rx: 0.042, rz: 0.068, oz: 0.008, n: 2.10, v: 0.84 }, // tongue & ankle collar
    { y: -0.376, rx: 0.039, rz: 0.043, oz: 0.000, n: 2.05, v: 0.98 }, // collar rim tucked inside cuff
  ];
  const shoe = buildLoftVertexData(shoeRings, {
    segments: 14,
    uMin: 0.5,
    uMax: 0.75,
    vMin: 0.0,
    vMax: 0.25,
    capBottom: true,
    capTop: true,
    deform: (x, y, z, _u01, v01) => {
      // Subtle toe spring lifting the very tip slightly off the ground
      const frontT = Math.max(0, (z - 0.10) / 0.08);
      const lift = frontT * frontT * (1 - v01 * 0.4) * 0.012;
      return [x, y + lift, z];
    },
  });

  return mergeVertexDataList([calf, shoe]);
}

function buildHeadAndNeckVD(): VertexData {
  // Local origin at shortened youthful neck base pivot (torso-local (0, 0.434, 0.006)).
  // Horizontal radii widened (rx * 1.08, rz * 1.04) with softened jawline transition.
  const rings: LoftRing[] = [
    { y: -0.026, rx: 0.058, rz: 0.058, oz: -0.004, n: 2.0, v: 0.00 }, // tucked inside stand collar
    { y: 0.028, rx: 0.054, rz: 0.054, oz: -0.002, n: 2.0, v: 0.13 },  // short clean neck
    { y: 0.074, rx: 0.056, rz: 0.058, oz: 0.006, n: 2.0, v: 0.25 },   // upper neck taper
    { y: 0.092, rx: 0.064, rz: 0.074, oz: 0.015, n: 2.05, zFrontScale: 1.04, zBackScale: 0.90, v: 0.32 }, // soft chin
    { y: 0.122, rx: 0.078, rz: 0.086, oz: 0.012, n: 2.08, zFrontScale: 1.05, zBackScale: 0.96, v: 0.43 }, // smooth jawline
    { y: 0.158, rx: 0.089, rz: 0.096, oz: 0.008, n: 2.08, zFrontScale: 1.05, zBackScale: 0.99, v: 0.54 }, // lower cheek
    { y: 0.195, rx: 0.093, rz: 0.101, oz: 0.004, n: 2.06, zFrontScale: 1.04, zBackScale: 1.00, v: 0.63 }, // cheekbones/eyes
    { y: 0.228, rx: 0.093, rz: 0.102, oz: 0.001, n: 2.04, zFrontScale: 1.02, zBackScale: 1.02, v: 0.72 }, // brow / temples
    { y: 0.264, rx: 0.085, rz: 0.095, oz: -0.004, n: 2.00, v: 0.83 }, // forehead
    { y: 0.295, rx: 0.060, rz: 0.068, oz: -0.006, n: 2.00, v: 0.93 }, // upper crown
    { y: 0.308, rx: 0.024, rz: 0.028, oz: -0.006, n: 2.00, v: 1.00 }, // crown pole
  ];
  const head = buildLoftVertexData(rings, {
    segments: 18,
    uMin: 0.0,
    uMax: 0.5,
    vMin: 0.0,
    vMax: 1.0,
    capBottom: true,
    capTop: true,
    deform: (x, y, z, _u01, v01) => {
      // Gentle anatomical nose bridge ridge & slight chin taper
      let dz = 0;
      if (z > 0.04 && Math.abs(x) < 0.027 && y > 0.145 && y < 0.210) {
        const nx = 1 - Math.abs(x) / 0.027;
        const ny = Math.sin(((y - 0.145) / 0.065) * Math.PI);
        dz = nx * nx * ny * 0.015;
      }
      const jawFactor = v01 > 0.28 && v01 < 0.42 && z > 0 ? 0.96 : 1.0;
      return [x * jawFactor, y, z + dz];
    },
  });

  // Soft sculpted ears seated beside widened temples
  const earParts: VertexData[] = [head];
  for (const side of [-1, 1] as const) {
    const earRings: LoftRing[] = [
      { y: -0.022, rx: 0.007, rz: 0.011, n: 2.0 },
      { y: 0.000, rx: 0.012, rz: 0.018, n: 2.0 },
      { y: 0.020, rx: 0.009, rz: 0.015, n: 2.0 },
    ];
    const ear = transformVD(
      buildLoftVertexData(earRings, {
        segments: 8,
        uMin: 0.55,
        uMax: 0.95,
        vMin: 0.1,
        vMax: 0.9,
        capBottom: true,
        capTop: true,
      }),
      side * 0.091,
      0.186,
      -0.006,
      0,
      side * -0.25,
      side * -0.08,
    );
    earParts.push(ear);
  }
  return mergeVertexDataList(earParts);
}

function buildHairCrownVD(style: HairStyle): VertexData {
  // Widened matte hair cap matching head (rx * 1.08, rz * 1.04) with lifted side-part bangs
  const rings: LoftRing[] = [
    { y: 0.132, rx: 0.091, rz: 0.098, oz: -0.014, n: 2.0, v: 0.05 }, // nape base
    { y: 0.178, rx: 0.100, rz: 0.108, oz: -0.010, n: 2.05, v: 0.25 },
    { y: 0.226, rx: 0.105, rz: 0.113, oz: -0.006, n: 2.05, v: 0.50 },
    { y: 0.270, rx: 0.099, rz: 0.108, oz: -0.006, n: 2.02, v: 0.72 },
    { y: 0.308, rx: 0.078, rz: 0.085, oz: -0.006, n: 2.00, v: 0.90 },
    { y: 0.328, rx: 0.032, rz: 0.035, oz: -0.006, n: 2.00, v: 1.00 },
  ];

  const cap = buildLoftVertexData(rings, {
    segments: 16,
    uMin: 0,
    uMax: 1,
    vMin: 0,
    vMax: 1,
    capBottom: false,
    capTop: true,
    deform: (x, y, z, u01, v01) => {
      // Carve front face opening so lifted bangs reveal natural eyebrows and lively eyes!
      const isFront = z > 0.025;
      let ny = y;
      let nz = z;
      let nx = x;
      if (isFront && v01 < 0.68) {
        const frontW = Math.min(1, (z - 0.025) / 0.075);
        // Subtle natural side-part notch around x ≈ +0.022 lifting forehead slightly
        const partNotch = Math.exp(-Math.pow((x - 0.022) / 0.028, 2)) * 0.014;
        const bangEdge =
          style === "short"
            ? 0.256 + Math.sin(u01 * Math.PI * 10 + 0.4) * 0.011 + partNotch
            : style === "fringe"
              ? 0.248 + Math.sin((x + 0.04) * 28) * 0.012 + partNotch
              : 0.244 + Math.cos(x * 36) * 0.007 + partNotch * 0.6;
        if (y < bangEdge) {
          ny = bangEdge + (0.68 - v01) * 0.002 * frontW;
          nz = z - 0.003 * (1 - frontW);
        }
      }
      // Subtle sculpted volume strands on short layered hair
      if (style === "short" && v01 > 0.45) {
        const ridge = Math.sin(u01 * Math.PI * 12) * 0.0045 * (1 - Math.abs(v01 - 0.72) * 1.8);
        nx += x * ridge * 6.0;
        nz += z * ridge * 6.0;
        ny += Math.max(0, ridge * 1.2);
      }
      // Girls' bob/ponytail has soft temple-framing side locks
      if (style === "ponytail" && Math.abs(x) > 0.074 && z > -0.02 && v01 < 0.4) {
        ny -= 0.018 * (0.4 - v01) * 2.5;
      }
      return [nx, ny, nz];
    },
  });

  if (style !== "ponytail") {
    // Add subtle back-side layered hair volume fin/tuft matching widened head
    const tuftRings: LoftRing[] = [
      { y: 0.095, rx: 0.065, rz: 0.031, oz: -0.075, n: 2.2 },
      { y: 0.145, rx: 0.084, rz: 0.044, oz: -0.075, n: 2.2 },
      { y: 0.185, rx: 0.089, rz: 0.037, oz: -0.069, n: 2.1 },
    ];
    const nape = buildLoftVertexData(tuftRings, {
      segments: 10,
      uMin: 0,
      uMax: 1,
      vMin: 0.2,
      vMax: 0.9,
      capBottom: true,
      capTop: true,
    });
    return mergeVertexDataList([cap, nape]);
  }

  // Low ponytail hair tie ring tucked cleanly at nape (matches widened rz * 1.04)
  const tieRings: LoftRing[] = [
    { y: -0.016, rx: 0.026, rz: 0.025, n: 2.0 },
    { y: 0.000, rx: 0.030, rz: 0.029, n: 2.0 },
    { y: 0.016, rx: 0.026, rz: 0.025, n: 2.0 },
  ];
  const tie = transformVD(
    buildLoftVertexData(tieRings, {
      segments: 10,
      capBottom: true,
      capTop: true,
    }),
    0,
    0.132,
    -0.102,
    Math.PI * 0.42,
    0,
    0,
  );
  return mergeVertexDataList([cap, tie]);
}

function buildPonytailStrandVD(): VertexData {
  // Local origin at hair tie (head-local (0, 0.132, -0.104)); hangs downward & gently back
  const rings: LoftRing[] = [
    { y: -0.215, rx: 0.010, rz: 0.009, oz: -0.042, n: 2.0, v: 0.0 },
    { y: -0.165, rx: 0.024, rz: 0.020, oz: -0.038, n: 2.0, v: 0.25 },
    { y: -0.100, rx: 0.034, rz: 0.028, oz: -0.032, n: 2.0, v: 0.55 },
    { y: -0.042, rx: 0.030, rz: 0.024, oz: -0.020, n: 2.0, v: 0.82 },
    { y: 0.004, rx: 0.018, rz: 0.016, oz: 0.000, n: 2.0, v: 1.0 },
  ];
  return buildLoftVertexData(rings, {
    segments: 10,
    capBottom: true,
    capTop: true,
  });
}

type Vec3 = [number, number, number];

function norm3(v: Vec3): Vec3 {
  const len = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / len, v[1] / len, v[2] / len];
}

function cross3(a: Vec3, b: Vec3): Vec3 {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ];
}

function catmullRom3(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, t: number): Vec3 {
  const t2 = t * t;
  const t3 = t2 * t;
  const evalAxis = (i: 0 | 1 | 2): number =>
    0.5 *
    (2 * p1[i] +
      (-p0[i] + p2[i]) * t +
      (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t2 +
      (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t3);
  return [evalAxis(0), evalAxis(1), evalAxis(2)];
}

/**
 * Smooth swept webbing strap following a 3D centerline curve (no folding / pinching).
 */
function buildSweptStrapVD(
  controls: Vec3[],
  outwards: Vec3[],
  halfWidth: number,
  halfThick: number,
  subdivsPerSeg = 4,
): VertexData {
  const samples: Vec3[] = [];
  const sampleOut: Vec3[] = [];
  const segCount = controls.length - 1;
  for (let i = 0; i < segCount; i++) {
    const p0 = controls[Math.max(0, i - 1)];
    const p1 = controls[i];
    const p2 = controls[i + 1];
    const p3 = controls[Math.min(segCount, i + 2)];
    const o1 = outwards[i];
    const o2 = outwards[i + 1];
    const steps = i === segCount - 1 ? subdivsPerSeg + 1 : subdivsPerSeg;
    for (let s = 0; s < steps; s++) {
      const t = s / subdivsPerSeg;
      samples.push(catmullRom3(p0, p1, p2, p3, t));
      sampleOut.push(
        norm3([
          o1[0] + (o2[0] - o1[0]) * t,
          o1[1] + (o2[1] - o1[1]) * t,
          o1[2] + (o2[2] - o1[2]) * t,
        ]),
      );
    }
  }

  const ringSegs = 8;
  const stride = ringSegs + 1;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  const radialCheck: Vec3[] = [];

  for (let i = 0; i < samples.length; i++) {
    const p = samples[i];
    const prev = samples[Math.max(0, i - 1)];
    const next = samples[Math.min(samples.length - 1, i + 1)];
    const tangent = norm3([next[0] - prev[0], next[1] - prev[1], next[2] - prev[2]]);
    const outRaw = sampleOut[i];
    const dot = outRaw[0] * tangent[0] + outRaw[1] * tangent[1] + outRaw[2] * tangent[2];
    const normal = norm3([
      outRaw[0] - tangent[0] * dot,
      outRaw[1] - tangent[1] * dot,
      outRaw[2] - tangent[2] * dot,
    ]);
    const binorm = norm3(cross3(tangent, normal));
    const v = 0.02 + (i / Math.max(1, samples.length - 1)) * 0.2;

    for (let s = 0; s <= ringSegs; s++) {
      const u01 = s / ringSegs;
      const a = u01 * Math.PI * 2;
      const ca = Math.cos(a);
      const sa = Math.sin(a);
      const ox = binorm[0] * ca * halfWidth + normal[0] * sa * halfThick;
      const oy = binorm[1] * ca * halfWidth + normal[1] * sa * halfThick;
      const oz = binorm[2] * ca * halfWidth + normal[2] * sa * halfThick;
      positions.push(p[0] + ox, p[1] + oy, p[2] + oz);
      radialCheck.push([ox, oy, oz]);
      uvs.push(0.76 + u01 * 0.08, v);
    }
  }

  for (let i = 0; i < samples.length - 1; i++) {
    for (let s = 0; s < ringSegs; s++) {
      const a = i * stride + s;
      const b = a + 1;
      const c = (i + 1) * stride + s;
      const d = c + 1;
      indices.push(a, b, c, b, d, c);
    }
  }

  const normals = new Array<number>(positions.length).fill(0);
  VertexData.ComputeNormals(positions, indices, normals);
  // Guarantee outward winding in Babylon LH regardless of cross-product handedness along curve
  let dotSum = 0;
  for (let i = 0; i < radialCheck.length; i++) {
    const r = radialCheck[i];
    dotSum += normals[i * 3] * r[0] + normals[i * 3 + 1] * r[1] + normals[i * 3 + 2] * r[2];
  }
  if (dotSum < 0) {
    for (let i = 0; i < indices.length; i += 3) {
      const tmp = indices[i + 1];
      indices[i + 1] = indices[i + 2];
      indices[i + 2] = tmp;
    }
    VertexData.ComputeNormals(positions, indices, normals);
  }

  // Weld ring seam normals
  for (let i = 0; i < samples.length; i++) {
    const i0 = i * stride * 3;
    const i1 = (i * stride + ringSegs) * 3;
    const nx = normals[i0] + normals[i1];
    const ny = normals[i0 + 1] + normals[i1 + 1];
    const nz = normals[i0 + 2] + normals[i1 + 2];
    const len = Math.hypot(nx, ny, nz) || 1;
    normals[i0] = normals[i1] = nx / len;
    normals[i0 + 1] = normals[i1 + 1] = ny / len;
    normals[i0 + 2] = normals[i1 + 2] = nz / len;
  }

  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.uvs = uvs;
  vd.indices = indices;
  return vd;
}

function buildBackpackVD(): VertexData {
  // Parented to torsoTilt (local y=0 -> world 0.90 m). Flush against student back!
  const bodyRings: LoftRing[] = [
    { y: 0.055, rx: 0.140, rz: 0.068, oz: -0.172, n: 2.8, v: 0.05 }, // rounded base
    { y: 0.125, rx: 0.150, rz: 0.076, oz: -0.178, n: 3.1, v: 0.24 }, // lower belly
    { y: 0.275, rx: 0.144, rz: 0.070, oz: -0.170, n: 3.0, v: 0.65 }, // upper body tapers slightly
    { y: 0.375, rx: 0.120, rz: 0.058, oz: -0.156, n: 2.6, v: 0.92 }, // curved shoulder top
    { y: 0.402, rx: 0.088, rz: 0.038, oz: -0.146, n: 2.4, v: 0.99 },
  ];
  const body = buildLoftVertexData(bodyRings, {
    segments: 14,
    uMin: 0.75,
    uMax: 1.0,
    vMin: 0.0,
    vMax: 0.25,
    thetaOffset: Math.PI,
    capBottom: true,
    capTop: true,
  });

  // Outer zipped front pouch sculpted onto the back face (-Z) of the pack
  const pouchRings: LoftRing[] = [
    { y: 0.072, rx: 0.118, rz: 0.026, oz: -0.242, n: 2.8, v: 0.08 },
    { y: 0.150, rx: 0.122, rz: 0.030, oz: -0.246, n: 3.0, v: 0.42 },
    { y: 0.228, rx: 0.114, rz: 0.024, oz: -0.238, n: 2.8, v: 0.72 },
  ];
  const pouch = buildLoftVertexData(pouchRings, {
    segments: 10,
    uMin: 0.78,
    uMax: 0.97,
    vMin: 0.02,
    vMax: 0.16,
    thetaOffset: Math.PI,
    capBottom: true,
    capTop: true,
  });

  // True ergonomic under-arm closed-loop shoulder straps clearing the front white V-chest & crest!
  const parts: VertexData[] = [body, pouch];
  for (const side of [-1, 1] as const) {
    const strap = buildSweptStrapVD(
      [
        [side * 0.092, 0.365, -0.128], // top back anchor into pack
        [side * 0.135, 0.408, 0.012],  // over outer shoulder slope
        [side * 0.158, 0.310, 0.106],  // outer front deltoid edge (clears chest crest!)
        [side * 0.166, 0.185, 0.030],  // wraps snugly beneath armpit
        [side * 0.128, 0.095, -0.132], // returns cleanly into lower pack corner
      ],
      [
        [0, 0.35, -0.94],
        [side * 0.28, 0.94, 0.20],
        [side * 0.46, 0.05, 0.89],
        [side * 0.94, -0.15, 0.30],
        [side * 0.45, -0.25, -0.86],
      ],
      0.019,
      0.0085,
      4,
    );
    parts.push(strap);
  }
  return mergeVertexDataList(parts);
}

// =====================================================================
// Shared Per-Scene Character Kit (Materials + Textures + Optional NPC Masters)
// =====================================================================

export interface StudentCharacterKit {
  readonly uniformMat: PBRMaterial;
  readonly skinMat: PBRMaterial;
  readonly hairMat: PBRMaterial;
  readonly shadowMat: StandardMaterial;
  readonly textures: Texture[];
  buildHeroRig(parent: TransformNode, opts: StudentRigOptions): StudentCharacterRig;
  createNpcCrowdFactory(parent: TransformNode): StudentNpcCrowdFactory;
}

export interface StudentNpcCrowdFactory {
  readonly masterCount: number;
  spawn(opts: StudentRigOptions): StudentCharacterRig;
}

const kitCache = new WeakMap<Scene, StudentCharacterKit>();

function createContactShadowDiscVD(radius = 0.34): VertexData {
  const segs = 16;
  const positions: number[] = [0, 0, 0];
  const normals: number[] = [0, 1, 0];
  const uvs: number[] = [0.5, 0.5];
  const indices: number[] = [];
  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    const c = Math.cos(a);
    const s = Math.sin(a);
    positions.push(c * radius, 0, s * radius);
    normals.push(0, 1, 0);
    uvs.push(0.5 + c * 0.5, 0.5 + s * 0.5);
  }
  for (let i = 1; i <= segs; i++) {
    // Facing +Y upward in Babylon LH
    indices.push(0, i + 1, i);
  }
  const vd = new VertexData();
  vd.positions = positions;
  vd.normals = normals;
  vd.uvs = uvs;
  vd.indices = indices;
  return vd;
}

function makeRigNodes(
  scene: Scene,
  parent: TransformNode,
  namePrefix: string,
  scale: number,
  withPonytail: boolean,
): {
  root: TransformNode;
  hipBase: TransformNode;
  torsoTilt: TransformNode;
  headPivot: TransformNode;
  hipL: TransformNode;
  hipR: TransformNode;
  kneeL: TransformNode;
  kneeR: TransformNode;
  shoulderL: TransformNode;
  shoulderR: TransformNode;
  elbowL: TransformNode;
  elbowR: TransformNode;
  ponytailPivot: TransformNode | null;
} {
  const root = new TransformNode(`${namePrefix}_ROOT`, scene);
  root.parent = parent;
  root.scaling.setAll(scale);

  const hipBase = new TransformNode(`${namePrefix}_HIP_BASE`, scene);
  hipBase.position.set(0, 0.86, 0);
  hipBase.parent = root;

  const torsoTilt = new TransformNode(`${namePrefix}_TORSO_TILT`, scene);
  torsoTilt.position.set(0, 0.04, 0); // world y = 0.90 m
  torsoTilt.parent = hipBase;

  const headPivot = new TransformNode(`${namePrefix}_HEAD_PIVOT`, scene);
  headPivot.position.set(0, 0.434, 0.006); // shortened youthful neck (~2.8-3.2 cm above collar)
  headPivot.parent = torsoTilt;

  const hipL = new TransformNode(`${namePrefix}_HIP_L`, scene);
  hipL.position.set(-0.088, 0, 0);
  hipL.parent = hipBase;

  const kneeL = new TransformNode(`${namePrefix}_KNEE_L`, scene);
  kneeL.position.set(0, -0.39, 0); // world y = 0.47 m
  kneeL.parent = hipL;

  const hipR = new TransformNode(`${namePrefix}_HIP_R`, scene);
  hipR.position.set(0.088, 0, 0);
  hipR.parent = hipBase;

  const kneeR = new TransformNode(`${namePrefix}_KNEE_R`, scene);
  kneeR.position.set(0, -0.39, 0);
  kneeR.parent = hipR;

  const shoulderL = new TransformNode(`${namePrefix}_SH_L`, scene);
  shoulderL.position.set(-0.172, 0.352, -0.006); // tucked under trapezius slope
  shoulderL.rotation.z = -0.045;
  shoulderL.parent = torsoTilt;

  const elbowL = new TransformNode(`${namePrefix}_EL_L`, scene);
  elbowL.position.set(0, -0.255, 0);
  elbowL.parent = shoulderL;

  const shoulderR = new TransformNode(`${namePrefix}_SH_R`, scene);
  shoulderR.position.set(0.172, 0.352, -0.006);
  shoulderR.rotation.z = 0.045;
  shoulderR.parent = torsoTilt;

  const elbowR = new TransformNode(`${namePrefix}_EL_R`, scene);
  elbowR.position.set(0, -0.255, 0);
  elbowR.parent = shoulderR;

  let ponytailPivot: TransformNode | null = null;
  if (withPonytail) {
    ponytailPivot = new TransformNode(`${namePrefix}_PONY_PIVOT`, scene);
    ponytailPivot.position.set(0, 0.132, -0.108);
    ponytailPivot.parent = headPivot;
  }

  return {
    root,
    hipBase,
    torsoTilt,
    headPivot,
    hipL,
    hipR,
    kneeL,
    kneeR,
    shoulderL,
    shoulderR,
    elbowL,
    elbowR,
    ponytailPivot,
  };
}

function attachRigApi(
  nodes: ReturnType<typeof makeRigNodes>,
  shadowDisc: StudentCharacterRig["shadowDisc"],
): StudentCharacterRig {
  return {
    ...nodes,
    shadowDisc,
    applyPose(pose: StudentGaitPose): void {
      nodes.hipBase.position.y = 0.86 + pose.bobY;
      nodes.torsoTilt.rotation.x = pose.torsoPitch;
      nodes.torsoTilt.rotation.y = pose.torsoTwist;
      nodes.headPivot.rotation.x = pose.headPitch;
      nodes.headPivot.rotation.y = -pose.torsoTwist * 0.45;
      nodes.hipL.rotation.x = pose.hipL;
      nodes.hipR.rotation.x = pose.hipR;
      nodes.kneeL.rotation.x = Math.max(0, pose.kneeL);
      nodes.kneeR.rotation.x = Math.max(0, pose.kneeR);
      nodes.shoulderL.rotation.x = pose.armPitchL;
      nodes.shoulderR.rotation.x = pose.armPitchR;
      nodes.shoulderL.rotation.z = pose.armAbductL;
      nodes.shoulderR.rotation.z = pose.armAbductR;
      nodes.elbowL.rotation.x = Math.min(0, pose.elbowL);
      nodes.elbowR.rotation.x = Math.min(0, pose.elbowR);
      if (nodes.ponytailPivot) {
        nodes.ponytailPivot.rotation.x = pose.ponytailPitch;
      }
    },
    setEnabled(enabled: boolean): void {
      nodes.root.setEnabled(enabled);
    },
  };
}

export function getStudentCharacterKit(scene: Scene): StudentCharacterKit {
  const cached = kitCache.get(scene);
  if (cached) return cached;

  const uniformAlbedo = createUniformAlbedoTexture(scene);
  const uniformOrm = createUniformOrmTexture(scene);
  const uniformBump = createUniformBumpTexture(scene);
  const skinAlbedo = createSkinFaceTexture(scene);
  const hairTex = createHairTextures(scene);
  const shadowTex = createSoftContactShadowTexture(scene);

  // Matte anti-plastic PBR fabric (cotton-polyester interlock + subtle cloth sheen!)
  const uniformMat = new PBRMaterial("MAT_PBR_STU_UNIFORM", scene);
  uniformMat.albedoTexture = uniformAlbedo;
  uniformMat.metallicTexture = uniformOrm;
  uniformMat.useRoughnessFromMetallicTextureAlpha = false;
  uniformMat.useRoughnessFromMetallicTextureGreen = true;
  uniformMat.useMetallnessFromMetallicTextureBlue = false;
  uniformMat.useAmbientOcclusionFromMetallicTextureRed = false;
  uniformMat.metallic = 0.0;
  uniformMat.roughness = 1.0; // multiplied by ORM G-channel: fabric ~0.88, EVA midsole ~0.55
  uniformMat.specularIntensity = 0.20;
  uniformMat.environmentIntensity = 0.62;
  uniformMat.bumpTexture = uniformBump;
  uniformBump.level = 0.28;
  uniformMat.sheen.isEnabled = true;
  uniformMat.sheen.intensity = 0.28;
  uniformMat.sheen.roughness = 0.85;
  uniformMat.sheen.color = new Color3(0.92, 0.95, 1.0);
  uniformMat.backFaceCulling = true;

  // Natural matte East Asian skin PBR (soft specular, zero plastic glare)
  const skinMat = new PBRMaterial("MAT_PBR_STU_SKIN", scene);
  skinMat.albedoTexture = skinAlbedo;
  skinMat.metallic = 0.0;
  skinMat.roughness = 0.65;
  skinMat.specularIntensity = 0.24;
  skinMat.environmentIntensity = 0.68;
  skinMat.backFaceCulling = true;

  // Silky low-gloss layered dark hair PBR
  const hairMat = new PBRMaterial("MAT_PBR_STU_HAIR", scene);
  hairMat.albedoTexture = hairTex.albedo;
  hairMat.bumpTexture = hairTex.bump;
  hairTex.bump.level = 0.22;
  hairMat.metallic = 0.0;
  hairMat.roughness = 0.48;
  hairMat.specularIntensity = 0.35;
  hairMat.environmentIntensity = 0.58;
  hairMat.backFaceCulling = true;

  const shadowMat = new StandardMaterial("MAT_STU_CONTACT_SHADOW", scene);
  shadowMat.diffuseTexture = shadowTex;
  shadowMat.diffuseTexture.hasAlpha = true;
  shadowMat.useAlphaFromDiffuseTexture = true;
  shadowMat.disableLighting = true;
  shadowMat.emissiveColor = new Color3(1, 1, 1);
  shadowMat.backFaceCulling = false;

  // Lazily built shared VertexData blueprints so hero & NPC masters reuse exact sculpts
  let blueprints: {
    torsoA: VertexData;
    torsoB: VertexData;
    torsoC: VertexData;
    pelvis: VertexData;
    upperArmA: VertexData;
    upperArmB: VertexData;
    forearm: VertexData;
    handL: VertexData;
    handR: VertexData;
    thigh: VertexData;
    calfShoeL: VertexData;
    calfShoeR: VertexData;
    head: VertexData;
    hairShort: VertexData;
    hairFringe: VertexData;
    hairPonytail: VertexData;
    ponytailTail: VertexData;
    backpack: VertexData;
    shadowDisc: VertexData;
  } | null = null;

  const getBlueprints = () => {
    if (!blueprints) {
      blueprints = {
        torsoA: buildTorsoVD("A"),
        torsoB: buildTorsoVD("B"),
        torsoC: buildTorsoVD("C"),
        pelvis: buildPelvisVD(),
        upperArmA: buildUpperArmVD("A"),
        upperArmB: buildUpperArmVD("B"),
        forearm: buildForearmSleeveVD(),
        handL: buildHandVD(-1),
        handR: buildHandVD(1),
        thigh: buildThighVD(),
        calfShoeL: buildCalfAndShoeVD(-1),
        calfShoeR: buildCalfAndShoeVD(1),
        head: buildHeadAndNeckVD(),
        hairShort: buildHairCrownVD("short"),
        hairFringe: buildHairCrownVD("fringe"),
        hairPonytail: buildHairCrownVD("ponytail"),
        ponytailTail: buildPonytailStrandVD(),
        backpack: buildBackpackVD(),
        shadowDisc: createContactShadowDiscVD(0.35),
      };
    }
    return blueprints;
  };

  const attachMesh = (
    name: string,
    vd: VertexData,
    mat: PBRMaterial | StandardMaterial,
    parent: TransformNode,
  ): Mesh => {
    const m = createMeshFromVD(name, vd, scene);
    m.material = mat;
    m.isPickable = false;
    m.checkCollisions = false;
    m.parent = parent;
    return m;
  };

  const kit: StudentCharacterKit = {
    uniformMat,
    skinMat,
    hairMat,
    shadowMat,
    textures: [
      uniformAlbedo,
      uniformOrm,
      uniformBump,
      skinAlbedo,
      hairTex.albedo,
      hairTex.bump,
      shadowTex,
    ],

    buildHeroRig(parent: TransformNode, opts: StudentRigOptions): StudentCharacterRig {
      const bp = getBlueprints();
      const uniform = opts.uniform ?? "A";
      const hair = opts.hair ?? "short";
      const nodes = makeRigNodes(
        scene,
        parent,
        opts.namePrefix,
        opts.scale ?? 1.0,
        hair === "ponytail",
      );

      const torsoVd = uniform === "A" ? bp.torsoA : uniform === "B" ? bp.torsoB : bp.torsoC;
      const upperArmVd = uniform === "A" ? bp.upperArmA : bp.upperArmB;
      const hairVd =
        hair === "short" ? bp.hairShort : hair === "fringe" ? bp.hairFringe : bp.hairPonytail;

      attachMesh(`${opts.namePrefix}_TORSO`, torsoVd, uniformMat, nodes.torsoTilt);
      attachMesh(`${opts.namePrefix}_PELVIS`, bp.pelvis, uniformMat, nodes.hipBase);
      if (opts.backpack !== false) {
        attachMesh(`${opts.namePrefix}_PACK`, bp.backpack, uniformMat, nodes.torsoTilt);
      }

      attachMesh(`${opts.namePrefix}_HEAD`, bp.head, skinMat, nodes.headPivot);
      attachMesh(`${opts.namePrefix}_HAIR`, hairVd, hairMat, nodes.headPivot);
      if (nodes.ponytailPivot) {
        attachMesh(`${opts.namePrefix}_PONY`, bp.ponytailTail, hairMat, nodes.ponytailPivot);
      }

      // Thigh master has outer stripe at +X; rotate left leg mesh 180° around Y so stripe sits on -X
      const thighL = attachMesh(`${opts.namePrefix}_THIGH_L`, bp.thigh, uniformMat, nodes.hipL);
      thighL.rotation.y = Math.PI;
      attachMesh(`${opts.namePrefix}_THIGH_R`, bp.thigh, uniformMat, nodes.hipR);

      attachMesh(`${opts.namePrefix}_CALF_SHOE_L`, bp.calfShoeL, uniformMat, nodes.kneeL);
      attachMesh(`${opts.namePrefix}_CALF_SHOE_R`, bp.calfShoeR, uniformMat, nodes.kneeR);

      attachMesh(`${opts.namePrefix}_UARM_L`, upperArmVd, uniformMat, nodes.shoulderL);
      attachMesh(`${opts.namePrefix}_UARM_R`, upperArmVd, uniformMat, nodes.shoulderR);
      attachMesh(`${opts.namePrefix}_FARM_L`, bp.forearm, uniformMat, nodes.elbowL);
      attachMesh(`${opts.namePrefix}_FARM_R`, bp.forearm, uniformMat, nodes.elbowR);
      attachMesh(`${opts.namePrefix}_HAND_L`, bp.handL, skinMat, nodes.elbowL);
      attachMesh(`${opts.namePrefix}_HAND_R`, bp.handR, skinMat, nodes.elbowR);

      // Keep hero shadow disc directly under root (caller handles height offset during jumps/flight)
      const shadowDisc = attachMesh(`${opts.namePrefix}_SHADOW`, bp.shadowDisc, shadowMat, nodes.root);
      shadowDisc.position.y = 0.028;

      const rig = attachRigApi(nodes, shadowDisc);
      rig.applyPose(evaluateStudentIdlePose(0));
      return rig;
    },

    createNpcCrowdFactory(parent: TransformNode): StudentNpcCrowdFactory {
      const bp = getBlueprints();
      const mkMaster = (name: string, vd: VertexData, mat: PBRMaterial | StandardMaterial): Mesh => {
        const m = createMeshFromVD(name, vd, scene);
        m.material = mat;
        m.isVisible = false;
        m.isPickable = false;
        m.checkCollisions = false;
        m.parent = parent;
        return m;
      };

      // 19 shared hardware-instanced master meshes (<= 19 draw call budget!)
      // supporting 3 uniform styles, seamless navy pelvis, 3 hairstyles (with animated low
      // ponytail), outer-leg twin stripes on BOTH sides, two-segment limbs, backpack & shadow.
      const masters = {
        torsoA: mkMaster("M_STU_TORSO_A", bp.torsoA, uniformMat),
        torsoB: mkMaster("M_STU_TORSO_B", bp.torsoB, uniformMat),
        torsoC: mkMaster("M_STU_TORSO_C", bp.torsoC, uniformMat),
        pelvis: mkMaster("M_STU_PELVIS", bp.pelvis, uniformMat),
        upperArmA: mkMaster("M_STU_UARM_A", bp.upperArmA, uniformMat),
        upperArmB: mkMaster("M_STU_UARM_B", bp.upperArmB, uniformMat),
        forearm: mkMaster("M_STU_FOREARM", bp.forearm, uniformMat),
        handL: mkMaster("M_STU_HAND_L", bp.handL, skinMat),
        handR: mkMaster("M_STU_HAND_R", bp.handR, skinMat),
        thigh: mkMaster("M_STU_THIGH", bp.thigh, uniformMat),
        calfShoeL: mkMaster("M_STU_CALF_SHOE_L", bp.calfShoeL, uniformMat),
        calfShoeR: mkMaster("M_STU_CALF_SHOE_R", bp.calfShoeR, uniformMat),
        head: mkMaster("M_STU_HEAD", bp.head, skinMat),
        hairShort: mkMaster("M_STU_HAIR_SHORT", bp.hairShort, hairMat),
        hairFringe: mkMaster("M_STU_HAIR_FRINGE", bp.hairFringe, hairMat),
        hairPonytail: mkMaster("M_STU_HAIR_PONY_CROWN", bp.hairPonytail, hairMat),
        ponytailTail: mkMaster("M_STU_PONY_TAIL", bp.ponytailTail, hairMat),
        backpack: mkMaster("M_STU_BACKPACK", bp.backpack, uniformMat),
        shadow: mkMaster("M_STU_SHADOW", bp.shadowDisc, shadowMat),
      };

      const masterCount = Object.keys(masters).length;

      return {
        masterCount,
        spawn(opts: StudentRigOptions): StudentCharacterRig {
          const uniform = opts.uniform ?? "A";
          const hair = opts.hair ?? "short";
          const nodes = makeRigNodes(
            scene,
            parent,
            opts.namePrefix,
            opts.scale ?? 1.0,
            hair === "ponytail",
          );

          const mTorso =
            uniform === "A" ? masters.torsoA : uniform === "B" ? masters.torsoB : masters.torsoC;
          const mUpperArm = uniform === "A" ? masters.upperArmA : masters.upperArmB;
          const mHair =
            hair === "short"
              ? masters.hairShort
              : hair === "fringe"
                ? masters.hairFringe
                : masters.hairPonytail;

          const inst = (m: Mesh, suffix: string, p: TransformNode) => {
            const i = m.createInstance(`${opts.namePrefix}_${suffix}`);
            i.isPickable = false;
            i.checkCollisions = false;
            i.parent = p;
            return i;
          };

          inst(mTorso, "T", nodes.torsoTilt);
          inst(masters.pelvis, "PV", nodes.hipBase);
          if (opts.backpack !== false) {
            inst(masters.backpack, "PK", nodes.torsoTilt);
          }

          inst(masters.head, "H", nodes.headPivot);
          inst(mHair, "HR", nodes.headPivot);
          if (nodes.ponytailPivot) {
            inst(masters.ponytailTail, "PT", nodes.ponytailPivot);
          }

          const thighL = inst(masters.thigh, "THL", nodes.hipL);
          thighL.rotation.y = Math.PI;
          inst(masters.thigh, "THR", nodes.hipR);

          inst(masters.calfShoeL, "CSL", nodes.kneeL);
          inst(masters.calfShoeR, "CSR", nodes.kneeR);

          inst(mUpperArm, "UAL", nodes.shoulderL);
          inst(mUpperArm, "UAR", nodes.shoulderR);
          inst(masters.forearm, "FAL", nodes.elbowL);
          inst(masters.forearm, "FAR", nodes.elbowR);
          inst(masters.handL, "HDL", nodes.elbowL);
          inst(masters.handR, "HDR", nodes.elbowR);

          const sh = inst(masters.shadow, "SH", nodes.root);
          sh.position.y = 0.025;

          const rig = attachRigApi(nodes, sh);
          rig.applyPose(evaluateStudentIdlePose(0));
          return rig;
        },
      };
    },
  };

  kitCache.set(scene, kit);
  return kit;
}
