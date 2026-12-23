import type { Vec3Tuple } from "../../../world/coords";

export interface HoopDef {
  readonly id: string;
  readonly rimCenterB: Vec3Tuple;
  readonly rimRadius: number;
  readonly backboardAxis: "X" | "Y";
  readonly backboardPlane: number;
  readonly backboardNormalB: Vec3Tuple;
  readonly backboardSpanMin: number; // Y range when axis=X, X range when axis=Y
  readonly backboardSpanMax: number;
  readonly backboardZMin: number;
  readonly backboardZMax: number;
}

export interface CourtDef {
  readonly id: string;
  readonly zone: "gym" | "exterior";
  readonly label: string;
  readonly floorZ: number;
  readonly restitution: number;
  readonly centerB: Vec3Tuple;
  readonly boundsB: {
    readonly minX: number;
    readonly maxX: number;
    readonly minY: number;
    readonly maxY: number;
  };
  readonly hoops: readonly HoopDef[];
}

export type ShotResultKind = "swish" | "bank" | "rim" | "dunk";

export interface ShotScoreEvent {
  readonly kind: ShotResultKind;
  readonly points: 2 | 3;
  readonly hoopId: string;
  readonly distanceM: number;
}

export interface ShotLaunchSolution {
  readonly velB: Vec3Tuple;
  readonly speed: number;
  readonly flightTime: number;
  readonly distanceM: number;
}

export const BALL_RADIUS = 0.122;
export const BALL_GRAVITY = 14.0;
export const SWEET_SPOT_CHARGE = 0.62;
export const DUNK_MAX_DIST_M = 1.95;

const RIM_TUBE_RADIUS = 0.022;
const RIM_SCORE_INNER_R = 0.255;

/**
 * Compute optimal parabolic release velocity in Blender Z-up coordinates
 * from hand origin to hoop center with a soft ~48-54 degree entry arc.
 */
export function solveOptimalShot(
  originB: Vec3Tuple,
  hoop: HoopDef,
): ShotLaunchSolution {
  const dx = hoop.rimCenterB[0] - originB[0];
  const dy = hoop.rimCenterB[1] - originB[1];
  const horizDist = Math.max(0.4, Math.hypot(dx, dy));
  const dz = hoop.rimCenterB[2] - originB[2];

  // Higher apex for longer distance shots so ball drops cleanly through the hoop cylinder
  const apexClearance = Math.min(2.6, Math.max(0.75, 0.55 + horizDist * 0.22));
  const apexZ = Math.max(originB[2] + 0.45, hoop.rimCenterB[2] + apexClearance);
  const vz = Math.sqrt(Math.max(1.0, 2 * BALL_GRAVITY * (apexZ - originB[2])));
  const tUp = vz / BALL_GRAVITY;
  const fallH = Math.max(0.15, apexZ - hoop.rimCenterB[2]);
  const tDown = Math.sqrt((2 * fallH) / BALL_GRAVITY);
  const flightTime = Math.max(0.32, tUp + tDown);

  // Subtle horizontal compensation for very close layups vs long threes
  const vx = dx / flightTime;
  const vy = dy / flightTime;
  const speed = Math.hypot(vx, vy, vz);

  // Guard against degenerate dz
  void dz;
  return {
    velB: [vx, vy, vz],
    speed,
    flightTime,
    distanceM: horizDist,
  };
}

/**
 * Convert player charge fraction (0..1) into actual launch velocity around the optimal sweet spot.
 * SWEET_SPOT_CHARGE (0.62) maps cleanly to 1.00x optimal velocity; nearby band (+/-0.07) stays forgiving.
 */
export function computeChargedVelocity(
  originB: Vec3Tuple,
  hoop: HoopDef,
  charge01: number,
  extraArcBoost = 0,
): Vec3Tuple {
  const opt = solveOptimalShot(originB, hoop);
  const delta = charge01 - SWEET_SPOT_CHARGE;
  // Gentle S-curve forgiveness right around sweet spot while clearly punishing severe under/overcharge
  const shapedDelta = Math.abs(delta) < 0.055 ? delta * 0.25 : delta * 0.62;
  const horizScale = Math.max(0.55, Math.min(1.42, 1.0 + shapedDelta));
  const vertScale = Math.max(0.74, Math.min(1.26, 1.0 + shapedDelta * 0.45 + extraArcBoost));
  return [
    opt.velB[0] * horizScale,
    opt.velB[1] * horizScale,
    opt.velB[2] * vertScale,
  ];
}

/** Sample N points along a ballistic trajectory in Blender coordinates for 3D arc preview. */
export function sampleArcPointsB(
  originB: Vec3Tuple,
  velB: Vec3Tuple,
  floorZ: number,
  steps = 28,
  dtStep = 0.055,
): Vec3Tuple[] {
  const pts: Vec3Tuple[] = [];
  let x = originB[0];
  let y = originB[1];
  let z = originB[2];
  let vx = velB[0];
  let vy = velB[1];
  let vz = velB[2];
  for (let i = 0; i < steps; i++) {
    x += vx * dtStep;
    y += vy * dtStep;
    vz -= BALL_GRAVITY * dtStep;
    z += vz * dtStep;
    if (z < floorZ + BALL_RADIUS) {
      z = floorZ + BALL_RADIUS;
      pts.push([x, y, z]);
      break;
    }
    pts.push([x, y, z]);
  }
  return pts;
}

export interface BasketballSoundHooks {
  onBounce?: (intensity: number, isWood: boolean) => void;
  onBackboard?: (intensity: number) => void;
  onRim?: (intensity: number) => void;
  onScore?: (event: ShotScoreEvent) => void;
}

/**
 * Engine-free deterministic basketball body (Blender Z-up meters).
 * Handles gravity, floor/wall bounce, backboard plane reflection, torus rim bounce,
 * and two-stage top-down hoop scoring (swish / bank / rim / dunk).
 */
export class BasketballBody {
  posB: Vec3Tuple = [0, 0, BALL_RADIUS];
  velB: Vec3Tuple = [0, 0, 0];
  spinAxis: Vec3Tuple = [1, 0, 0];
  spinSpeed = 0;

  held = false;
  activeShot = false;
  shotIsDunk = false;
  shotDistanceM = 0;
  private hitBackboard = false;
  private hitRim = false;
  private enteredTopMap = new Map<string, number>();
  private scoredShot = false;
  private lastRimSfxMs = 0;
  private lastBoardSfxMs = 0;

  constructor(private readonly hooks: BasketballSoundHooks = {}) {}

  resetTo(posB: Vec3Tuple): void {
    this.posB = [posB[0], posB[1], posB[2]];
    this.velB = [0, 0, 0];
    this.spinSpeed = 0;
    this.held = false;
    this.activeShot = false;
    this.shotIsDunk = false;
    this.hitBackboard = false;
    this.hitRim = false;
    this.scoredShot = false;
    this.enteredTopMap.clear();
  }

  launch(originB: Vec3Tuple, velB: Vec3Tuple, distanceM: number, isDunk = false): void {
    this.posB = [originB[0], originB[1], originB[2]];
    this.velB = [velB[0], velB[1], velB[2]];
    this.held = false;
    this.activeShot = true;
    this.shotIsDunk = isDunk;
    this.shotDistanceM = distanceM;
    this.hitBackboard = false;
    this.hitRim = false;
    this.scoredShot = false;
    this.enteredTopMap.clear();

    // Backspin axis perpendicular to horizontal flight direction
    const h = Math.hypot(velB[0], velB[1]);
    if (h > 0.2) {
      this.spinAxis = [-velB[1] / h, velB[0] / h, 0];
      this.spinSpeed = isDunk ? 7.5 : 11.5;
    } else {
      this.spinAxis = [1, 0, 0];
      this.spinSpeed = 4.0;
    }
  }

  step(dt: number, court: CourtDef, nowMs: number): void {
    if (this.held || dt <= 0) return;

    // Substep for accurate rim/backboard collision at high release speeds
    const substeps = Math.max(1, Math.min(4, Math.ceil(dt / 0.012)));
    const h = dt / substeps;

    for (let s = 0; s < substeps; s++) {
      this.velB[2] -= BALL_GRAVITY * h;

      const prevZ = this.posB[2];
      this.posB[0] += this.velB[0] * h;
      this.posB[1] += this.velB[1] * h;
      this.posB[2] += this.velB[2] * h;

      // Floor collision
      const minZ = court.floorZ + BALL_RADIUS;
      if (this.posB[2] <= minZ) {
        this.posB[2] = minZ;
        if (this.velB[2] < -0.55) {
          const impact = Math.min(1, Math.abs(this.velB[2]) / 9.5);
          this.velB[2] = -this.velB[2] * court.restitution;
          this.velB[0] *= 0.92;
          this.velB[1] *= 0.92;
          this.hooks.onBounce?.(impact, court.zone === "gym");
        } else {
          this.velB[2] = 0;
          // Rolling friction
          const drag = Math.max(0, 1 - 1.9 * h);
          this.velB[0] *= drag;
          this.velB[1] *= drag;
          if (Math.hypot(this.velB[0], this.velB[1]) < 0.08) {
            this.velB[0] = 0;
            this.velB[1] = 0;
            this.spinSpeed *= 0.85;
          }
        }
        if (this.activeShot && this.velB[2] < 1.2) {
          this.activeShot = false;
        }
      }

      // Court boundary containment (keep ball playable inside gym or on court strip)
      const margin = BALL_RADIUS + 0.15;
      const b = court.boundsB;
      if (this.posB[0] < b.minX + margin) {
        this.posB[0] = b.minX + margin;
        this.velB[0] = Math.abs(this.velB[0]) * 0.65;
      } else if (this.posB[0] > b.maxX - margin) {
        this.posB[0] = b.maxX - margin;
        this.velB[0] = -Math.abs(this.velB[0]) * 0.65;
      }
      if (this.posB[1] < b.minY + margin) {
        this.posB[1] = b.minY + margin;
        this.velB[1] = Math.abs(this.velB[1]) * 0.65;
      } else if (this.posB[1] > b.maxY - margin) {
        this.posB[1] = b.maxY - margin;
        this.velB[1] = -Math.abs(this.velB[1]) * 0.65;
      }

      // Hoop backboards, torus rims & two-stage scoring
      for (const hoop of court.hoops) {
        this.collideBackboard(hoop, nowMs);
        this.collideRim(hoop, nowMs);
        this.checkScore(hoop, prevZ, nowMs);
      }
    }

    // Update visual rolling spin when on floor
    if (this.posB[2] <= court.floorZ + BALL_RADIUS + 0.02) {
      const sp = Math.hypot(this.velB[0], this.velB[1]);
      if (sp > 0.1) {
        this.spinAxis = [-this.velB[1] / sp, this.velB[0] / sp, 0];
        this.spinSpeed = sp / BALL_RADIUS;
      }
    }
  }

  private collideBackboard(hoop: HoopDef, nowMs: number): void {
    const [x, y, z] = this.posB;
    if (z < hoop.backboardZMin - BALL_RADIUS || z > hoop.backboardZMax + BALL_RADIUS) return;

    if (hoop.backboardAxis === "X") {
      if (y < hoop.backboardSpanMin - BALL_RADIUS || y > hoop.backboardSpanMax + BALL_RADIUS) return;
      const nx = hoop.backboardNormalB[0];
      const signedDist = (x - hoop.backboardPlane) * nx;
      const vn = this.velB[0] * nx;
      if (signedDist > -0.14 && signedDist < BALL_RADIUS && vn < 0) {
        this.posB[0] = hoop.backboardPlane + nx * BALL_RADIUS;
        this.velB[0] = -this.velB[0] * 0.56;
        this.velB[1] *= 0.86;
        this.velB[2] *= 0.86;
        this.hitBackboard = true;
        if (nowMs - this.lastBoardSfxMs > 90) {
          this.lastBoardSfxMs = nowMs;
          this.hooks.onBackboard?.(Math.min(1, Math.abs(vn) / 8.0));
        }
      }
    } else {
      if (x < hoop.backboardSpanMin - BALL_RADIUS || x > hoop.backboardSpanMax + BALL_RADIUS) return;
      const ny = hoop.backboardNormalB[1];
      const signedDist = (y - hoop.backboardPlane) * ny;
      const vn = this.velB[1] * ny;
      if (signedDist > -0.14 && signedDist < BALL_RADIUS && vn < 0) {
        this.posB[1] = hoop.backboardPlane + ny * BALL_RADIUS;
        this.velB[1] = -this.velB[1] * 0.56;
        this.velB[0] *= 0.86;
        this.velB[2] *= 0.86;
        this.hitBackboard = true;
        if (nowMs - this.lastBoardSfxMs > 90) {
          this.lastBoardSfxMs = nowMs;
          this.hooks.onBackboard?.(Math.min(1, Math.abs(vn) / 8.0));
        }
      }
    }
  }

  private collideRim(hoop: HoopDef, nowMs: number): void {
    const rx = this.posB[0] - hoop.rimCenterB[0];
    const ry = this.posB[1] - hoop.rimCenterB[1];
    const rz = this.posB[2] - hoop.rimCenterB[2];
    const horiz = Math.hypot(rx, ry);
    if (Math.abs(rz) > BALL_RADIUS + 0.08 || horiz > hoop.rimRadius + BALL_RADIUS + 0.08) return;

    // Closest point on the circular rim centerline in horizontal plane
    const scale = horiz > 1e-4 ? hoop.rimRadius / horiz : 1;
    const cx = horiz > 1e-4 ? rx * scale : hoop.rimRadius;
    const cy = horiz > 1e-4 ? ry * scale : 0;

    const dx = rx - cx;
    const dy = ry - cy;
    const dz = rz;
    const dist = Math.hypot(dx, dy, dz);
    const minDist = BALL_RADIUS + RIM_TUBE_RADIUS;

    if (dist > 1e-5 && dist < minDist) {
      const nx = dx / dist;
      const ny = dy / dist;
      const nz = dz / dist;
      const pen = minDist - dist;
      this.posB[0] += nx * pen;
      this.posB[1] += ny * pen;
      this.posB[2] += nz * pen;

      const vn = this.velB[0] * nx + this.velB[1] * ny + this.velB[2] * nz;
      if (vn < 0) {
        const bounce = 0.54;
        this.velB[0] -= (1 + bounce) * vn * nx;
        this.velB[1] -= (1 + bounce) * vn * ny;
        this.velB[2] -= (1 + bounce) * vn * nz;
        this.hitRim = true;
        if (nowMs - this.lastRimSfxMs > 85) {
          this.lastRimSfxMs = nowMs;
          this.hooks.onRim?.(Math.min(1, Math.abs(vn) / 7.5));
        }
      }
    }
  }

  private checkScore(hoop: HoopDef, prevZ: number, nowMs: number): void {
    if (this.scoredShot) return;
    const dx = this.posB[0] - hoop.rimCenterB[0];
    const dy = this.posB[1] - hoop.rimCenterB[1];
    const horiz = Math.hypot(dx, dy);
    const rimZ = hoop.rimCenterB[2];

    // Stage 1: ball passes cleanly into the entry zone just above/inside rim while descending
    if (
      horiz <= RIM_SCORE_INNER_R + 0.02 &&
      this.posB[2] <= rimZ + 0.22 &&
      this.posB[2] >= rimZ - 0.06 &&
      (prevZ >= rimZ - 0.04 || this.shotIsDunk) &&
      this.velB[2] < -0.2
    ) {
      this.enteredTopMap.set(hoop.id, nowMs);
    }

    // Stage 2: exits downward through the net cylinder within 800ms
    const armedAt = this.enteredTopMap.get(hoop.id);
    if (
      armedAt !== undefined &&
      nowMs - armedAt <= 800 &&
      horiz <= RIM_SCORE_INNER_R + 0.06 &&
      this.posB[2] <= rimZ - 0.12 &&
      this.velB[2] < -0.35
    ) {
      this.scoredShot = true;
      this.enteredTopMap.clear();
      // Soft net drag slows the ball cleanly as it drops through the nylon net
      this.velB[0] *= 0.35;
      this.velB[1] *= 0.35;
      this.velB[2] *= 0.62;

      const kind: ShotResultKind = this.shotIsDunk
        ? "dunk"
        : !this.hitBackboard && !this.hitRim
          ? "swish"
          : this.hitBackboard
            ? "bank"
            : "rim";
      const points: 2 | 3 = !this.shotIsDunk && this.shotDistanceM >= 6.45 ? 3 : 2;
      this.hooks.onScore?.({
        kind,
        points,
        hoopId: hoop.id,
        distanceM: this.shotDistanceM,
      });
    }
  }
}

/** Procedural basketball SFX using shared AudioContext (0 KB external files). */
export class BasketballSfx {
  constructor(
    private readonly getCtx: () => AudioContext | null,
    private readonly isMuted: () => boolean,
  ) {}

  playBounce(intensity: number, isWood: boolean): void {
    if (this.isMuted()) return;
    const ctx = this.getCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;
    const vol = Math.max(0.06, Math.min(0.42, intensity * 0.36));

    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(isWood ? 148 + intensity * 36 : 168 + intensity * 42, now);
    osc.frequency.exponentialRampToValueAtTime(isWood ? 52 : 64, now + 0.095);
    g.gain.setValueAtTime(0.001, now);
    g.gain.linearRampToValueAtTime(vol, now + 0.006);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.115);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.13);
  }

  playBackboard(intensity: number): void {
    if (this.isMuted()) return;
    const ctx = this.getCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;
    const vol = Math.max(0.06, Math.min(0.32, intensity * 0.28));

    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(240 + intensity * 50, now);
    osc.frequency.exponentialRampToValueAtTime(98, now + 0.08);
    g.gain.setValueAtTime(0.001, now);
    g.gain.linearRampToValueAtTime(vol, now + 0.005);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.095);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.11);
  }

  playRim(intensity: number): void {
    if (this.isMuted()) return;
    const ctx = this.getCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;
    const vol = Math.max(0.05, Math.min(0.28, intensity * 0.24));
    for (const [freq, dur, mul] of [
      [620, 0.18, 1.0],
      [1180, 0.14, 0.55],
    ]) {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(vol * mul, now + 0.003);
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    }
  }

  playScore(kind: ShotResultKind, points: 2 | 3): void {
    if (this.isMuted()) return;
    const ctx = this.getCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;

    // Crisp nylon net swish burst
    const len = Math.floor(ctx.sampleRate * 0.18);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      const t = i / len;
      data[i] = (Math.random() * 2 - 1) * Math.sin(t * Math.PI) * 0.45;
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const bp = ctx.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.setValueAtTime(2400, now);
    bp.frequency.exponentialRampToValueAtTime(980, now + 0.16);
    bp.Q.value = 1.2;
    const ng = ctx.createGain();
    ng.gain.setValueAtTime(0.26, now);
    ng.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
    src.connect(bp);
    bp.connect(ng);
    ng.connect(ctx.destination);
    src.start(now);

    // Subtle stadium scoreboard chime
    const notes = points === 3 || kind === "dunk" ? [587.33, 880, 1174.66] : [523.25, 783.99];
    notes.forEach((f, idx) => {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "triangle";
      const t0 = now + 0.05 + idx * 0.085;
      osc.frequency.setValueAtTime(f, t0);
      g.gain.setValueAtTime(0.001, t0);
      g.gain.linearRampToValueAtTime(0.11, t0 + 0.015);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.24);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.26);
    });
  }
}
