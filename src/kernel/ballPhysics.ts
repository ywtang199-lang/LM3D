import type { Vec3Tuple } from "../world/coords";

export interface BoxColliderB {
  readonly minX: number;
  readonly maxX: number;
  readonly minY: number;
  readonly maxY: number;
  readonly minZ: number;
  readonly maxZ: number;
  readonly restitution?: number;
  readonly tag?: string;
}

export interface HoopColliderB {
  readonly id: string;
  readonly rimCenterB: Vec3Tuple;
  readonly rimRadius: number;
  readonly tubeRadius?: number;
  readonly netDropZ?: number;
  readonly restitution?: number;
}

export interface BallBodyConfig {
  readonly id: string;
  readonly radius: number;
  readonly gravity: number;
  readonly groundZ: number;
  readonly groundRestitution: number;
  readonly airDrag: number;
  readonly rollFriction: number;
  readonly maxSpeed?: number;
  readonly boundsXY?: {
    readonly minX: number;
    readonly maxX: number;
    readonly minY: number;
    readonly maxY: number;
    readonly restitution?: number;
  };
  readonly boxes?: readonly BoxColliderB[];
  readonly hoops?: readonly HoopColliderB[];
}

export type ShotResultKind = "swish" | "bank" | "rim";

export interface BallStepEvents {
  bouncedGround: boolean;
  hitBoxTag: string | null;
  hitRimId: string | null;
  scoredHoopId: string | null;
  shotKind: ShotResultKind | null;
}

interface HoopTrackState {
  enteredTop: boolean;
  touchedRim: boolean;
  touchedBoard: boolean;
}

/**
 * Engine-free Blender-Z-up sphere physics body derived from football.ts.
 * Leaves FootballGame untouched while powering basketball hoops and A-group props.
 */
export class BallBody {
  public posB: [number, number, number];
  public velB: [number, number, number] = [0, 0, 0];
  public active = true;
  private readonly cfg: BallBodyConfig;
  private readonly hoopState = new Map<string, HoopTrackState>();
  private inNetHoopId: string | null = null;

  constructor(cfg: BallBodyConfig, initialPosB: Vec3Tuple) {
    this.cfg = cfg;
    this.posB = [initialPosB[0], initialPosB[1], initialPosB[2]];
  }

  get config(): BallBodyConfig {
    return this.cfg;
  }

  reset(posB: Vec3Tuple, velB: Vec3Tuple = [0, 0, 0]): void {
    this.posB = [posB[0], posB[1], posB[2]];
    this.velB = [velB[0], velB[1], velB[2]];
    this.hoopState.clear();
    this.inNetHoopId = null;
  }

  launch(velB: Vec3Tuple): void {
    this.velB = [velB[0], velB[1], velB[2]];
    this.hoopState.clear();
    this.inNetHoopId = null;
  }

  step(dtRaw: number): BallStepEvents {
    const events: BallStepEvents = {
      bouncedGround: false,
      hitBoxTag: null,
      hitRimId: null,
      scoredHoopId: null,
      shotKind: null,
    };
    if (!this.active) return events;

    const dt = Math.min(Math.max(dtRaw, 0), 0.04);
    if (dt <= 0) return events;

    const prevZ = this.posB[2];
    const maxSpd = this.cfg.maxSpeed ?? 22;

    // Clamp excessive velocity to prevent tunneling through thin backboards
    const speedSq =
      this.velB[0] * this.velB[0] + this.velB[1] * this.velB[1] + this.velB[2] * this.velB[2];
    if (speedSq > maxSpd * maxSpd) {
      const s = maxSpd / Math.sqrt(speedSq);
      this.velB[0] *= s;
      this.velB[1] *= s;
      this.velB[2] *= s;
    }

    const drag = Math.max(0, 1 - this.cfg.airDrag * dt);
    this.velB[0] *= drag;
    this.velB[1] *= drag;
    this.velB[2] -= this.cfg.gravity * dt;

    // Net damping while dropping through a scored hoop
    if (this.inNetHoopId) {
      this.velB[0] *= Math.exp(-5.0 * dt);
      this.velB[1] *= Math.exp(-5.0 * dt);
      if (this.velB[2] < -2.4) this.velB[2] = -2.4;
    }

    this.posB[0] += this.velB[0] * dt;
    this.posB[1] += this.velB[1] * dt;
    this.posB[2] += this.velB[2] * dt;

    // 1. Box colliders (backboards, walls)
    if (this.cfg.boxes) {
      for (const box of this.cfg.boxes) {
        if (this.collideBox(box)) {
          events.hitBoxTag = box.tag ?? "box";
          if (box.tag === "backboard") {
            for (const hoop of this.cfg.hoops ?? []) {
              const st = this.getOrCreateHoopState(hoop.id);
              st.touchedBoard = true;
            }
          }
        }
      }
    }

    // 2. Circular hoop rims & two-stage top-down scoring check
    if (this.cfg.hoops) {
      for (const hoop of this.cfg.hoops) {
        const hitRim = this.collideHoopRim(hoop);
        if (hitRim) {
          events.hitRimId = hoop.id;
          const st = this.getOrCreateHoopState(hoop.id);
          st.touchedRim = true;
        }
        const scored = this.checkHoopScore(hoop, prevZ);
        if (scored) {
          events.scoredHoopId = hoop.id;
          events.shotKind = scored;
        }
      }
    }

    // 3. Ground plane bounce + rolling friction
    const minZ = this.cfg.groundZ + this.cfg.radius;
    if (this.posB[2] <= minZ) {
      this.posB[2] = minZ;
      this.inNetHoopId = null;
      if (this.velB[2] < -0.75) {
        this.velB[2] = -this.velB[2] * this.cfg.groundRestitution;
        events.bouncedGround = true;
      } else {
        this.velB[2] = 0;
      }
      const fric = Math.exp(-this.cfg.rollFriction * dt);
      this.velB[0] *= fric;
      this.velB[1] *= fric;
      if (Math.hypot(this.velB[0], this.velB[1]) < 0.06 && this.velB[2] === 0) {
        this.velB[0] = 0;
        this.velB[1] = 0;
      }
    }

    // 4. Optional court XY containment bounds
    const b = this.cfg.boundsXY;
    if (b) {
      const br = b.restitution ?? 0.6;
      const r = this.cfg.radius;
      if (this.posB[0] < b.minX + r) {
        this.posB[0] = b.minX + r;
        if (this.velB[0] < 0) this.velB[0] = -this.velB[0] * br;
      } else if (this.posB[0] > b.maxX - r) {
        this.posB[0] = b.maxX - r;
        if (this.velB[0] > 0) this.velB[0] = -this.velB[0] * br;
      }
      if (this.posB[1] < b.minY + r) {
        this.posB[1] = b.minY + r;
        if (this.velB[1] < 0) this.velB[1] = -this.velB[1] * br;
      } else if (this.posB[1] > b.maxY - r) {
        this.posB[1] = b.maxY - r;
        if (this.velB[1] > 0) this.velB[1] = -this.velB[1] * br;
      }
    }

    return events;
  }

  /** Forward-rollout preview using identical gravity/drag constants for 1:1 shot arcs. */
  static previewTrajectory(
    startPosB: Vec3Tuple,
    launchVelB: Vec3Tuple,
    gravity: number,
    airDrag: number,
    groundZ: number,
    radius: number,
    steps = 48,
    stepDt = 0.032,
  ): Vec3Tuple[] {
    const pts: Vec3Tuple[] = [];
    let x = startPosB[0];
    let y = startPosB[1];
    let z = startPosB[2];
    let vx = launchVelB[0];
    let vy = launchVelB[1];
    let vz = launchVelB[2];
    const minZ = groundZ + radius;
    const drag = Math.max(0, 1 - airDrag * stepDt);

    for (let i = 0; i < steps; i++) {
      vx *= drag;
      vy *= drag;
      vz -= gravity * stepDt;
      x += vx * stepDt;
      y += vy * stepDt;
      z += vz * stepDt;
      if (z <= minZ) {
        pts.push([x, y, minZ]);
        break;
      }
      pts.push([x, y, z]);
    }
    return pts;
  }

  /** Analytical ideal launch speed for hitting target rim at chosen elevation angle (rad). */
  static solveIdealShotSpeed(
    fromB: Vec3Tuple,
    targetB: Vec3Tuple,
    elevationRad: number,
    gravity: number,
  ): number | null {
    const d = Math.hypot(targetB[0] - fromB[0], targetB[1] - fromB[1]);
    const h = targetB[2] - fromB[2];
    const cosT = Math.cos(elevationRad);
    const denom = 2 * cosT * cosT * (d * Math.tan(elevationRad) - h);
    if (d < 0.25 || denom <= 0.05) return null;
    return Math.sqrt((gravity * d * d) / denom);
  }

  private getOrCreateHoopState(id: string): HoopTrackState {
    let st = this.hoopState.get(id);
    if (!st) {
      st = { enteredTop: false, touchedRim: false, touchedBoard: false };
      this.hoopState.set(id, st);
    }
    return st;
  }

  private collideBox(box: BoxColliderB): boolean {
    const cx = Math.max(box.minX, Math.min(this.posB[0], box.maxX));
    const cy = Math.max(box.minY, Math.min(this.posB[1], box.maxY));
    const cz = Math.max(box.minZ, Math.min(this.posB[2], box.maxZ));
    const dx = this.posB[0] - cx;
    const dy = this.posB[1] - cy;
    const dz = this.posB[2] - cz;
    const distSq = dx * dx + dy * dy + dz * dz;
    const r = this.cfg.radius;
    if (distSq >= r * r || distSq < 1e-9) return false;
    const dist = Math.sqrt(distSq);
    const nx = dx / dist;
    const ny = dy / dist;
    const nz = dz / dist;
    const pen = r - dist;
    this.posB[0] += nx * pen;
    this.posB[1] += ny * pen;
    this.posB[2] += nz * pen;
    const vn = this.velB[0] * nx + this.velB[1] * ny + this.velB[2] * nz;
    if (vn < 0) {
      const e = box.restitution ?? 0.76;
      const imp = (1 + e) * vn;
      this.velB[0] -= imp * nx;
      this.velB[1] -= imp * ny;
      this.velB[2] -= imp * nz;
    }
    return true;
  }

  private collideHoopRim(hoop: HoopColliderB): boolean {
    const [rx, ry, rz] = hoop.rimCenterB;
    const dx = this.posB[0] - rx;
    const dy = this.posB[1] - ry;
    const horiz = Math.hypot(dx, dy);
    // Nearest point on horizontal torus centerline
    const ux = horiz > 1e-4 ? dx / horiz : 1;
    const uy = horiz > 1e-4 ? dy / horiz : 0;
    const nearX = rx + ux * hoop.rimRadius;
    const nearY = ry + uy * hoop.rimRadius;
    const nearZ = rz;

    const ox = this.posB[0] - nearX;
    const oy = this.posB[1] - nearY;
    const oz = this.posB[2] - nearZ;
    const dSq = ox * ox + oy * oy + oz * oz;
    const minDist = this.cfg.radius + (hoop.tubeRadius ?? 0.02);
    if (dSq >= minDist * minDist || dSq < 1e-9) return false;

    const d = Math.sqrt(dSq);
    const nx = ox / d;
    const ny = oy / d;
    const nz = oz / d;
    const pen = minDist - d;
    this.posB[0] += nx * pen;
    this.posB[1] += ny * pen;
    this.posB[2] += nz * pen;

    const vn = this.velB[0] * nx + this.velB[1] * ny + this.velB[2] * nz;
    if (vn < 0) {
      const e = hoop.restitution ?? 0.55;
      const imp = (1 + e) * vn;
      this.velB[0] -= imp * nx;
      this.velB[1] -= imp * ny;
      this.velB[2] -= imp * nz;
    }
    return true;
  }

  private checkHoopScore(hoop: HoopColliderB, prevZ: number): ShotResultKind | null {
    const [rx, ry, rz] = hoop.rimCenterB;
    const horiz = Math.hypot(this.posB[0] - rx, this.posB[1] - ry);
    const st = this.getOrCreateHoopState(hoop.id);
    const dropZ = hoop.netDropZ ?? 0.36;

    // Stage 1: top-down crossing of rim plane inside rim radius
    if (!st.enteredTop) {
      if (prevZ >= rz && this.posB[2] < rz && this.velB[2] < 0 && horiz < hoop.rimRadius * 0.94) {
        st.enteredTop = true;
        this.inNetHoopId = hoop.id;
      }
      return null;
    }

    // Abort if ball bounced back above rim or left net cylinder
    if (this.posB[2] > rz + 0.08 || horiz > hoop.rimRadius * 1.35) {
      st.enteredTop = false;
      if (this.inNetHoopId === hoop.id) this.inNetHoopId = null;
      return null;
    }

    // Stage 2: ball dropped cleanly out bottom of net
    if (this.posB[2] <= rz - dropZ) {
      const kind: ShotResultKind =
        !st.touchedRim && !st.touchedBoard ? "swish" : st.touchedBoard ? "bank" : "rim";
      st.enteredTop = false;
      st.touchedRim = false;
      st.touchedBoard = false;
      this.inNetHoopId = null;
      return kind;
    }
    return null;
  }
}

/** Registry tracking active V3 ball bodies for diagnostics and scoped cleanup. */
export class BallPhysicsKernel {
  private readonly bodies = new Map<string, BallBody>();

  register(body: BallBody): () => void {
    this.bodies.set(body.config.id, body);
    return () => {
      if (this.bodies.get(body.config.id) === body) {
        this.bodies.delete(body.config.id);
      }
    };
  }

  get(id: string): BallBody | undefined {
    return this.bodies.get(id);
  }

  count(): number {
    return this.bodies.size;
  }
}
