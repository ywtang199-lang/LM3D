import {
  Color3,
  Color4,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  ParticleSystem,
  Quaternion,
  Scene,
  StandardMaterial,
  Vector3,
} from "@babylonjs/core";
import { babylonToBlender, blenderToBabylon, directionFromYawPitch, type Vec3Tuple } from "../world/coords";

export type GoalSide = "north" | "south";

export interface FootballCallbacks {
  onKick?: (intensity: number) => void;
  onPostHit?: () => void;
  onGoal?: (side: GoalSide, score: number) => void;
  onReset?: () => void;
}

export interface FootballState {
  ballBlender: Vec3Tuple;
  velBlender: Vec3Tuple;
  score: number;
  southGoals: number;
  northGoals: number;
  inGoalCelebration: boolean;
}

// Pitch geometry synced directly with data/campus-layout.json & blender/generators/sports.py
const PITCH_CX = -59.0;
const PITCH_CY = -12.0;
const PITCH_GROUND_Z = 0.948; // terraceHeight (0.90) + turf surface (0.048)
const STRAIGHT_LEN = 74.0;
const BALL_RADIUS = 0.24; // stylized slightly oversized for crisp 3D readability & joyful play

// Playable track-inner rebound fence so ball stays on the elevated sports field
const BOUNDS_MIN_X = -85.2;
const BOUNDS_MAX_X = -32.8;
const BOUNDS_MIN_Y = -51.6;
const BOUNDS_MAX_Y = 27.6;

// Goals (standard 7.32m wide × 2.44m high × 1.5m deep)
const GOAL_HALF_W = 3.66;
const GOAL_HEIGHT = 2.44;
const GOAL_DEPTH = 1.5;
const POST_RADIUS = 0.09;
const SOUTH_GOAL_Y = PITCH_CY - (STRAIGHT_LEN * 0.5 - 2.6); // -46.4
const NORTH_GOAL_Y = PITCH_CY + (STRAIGHT_LEN * 0.5 - 2.6); // +22.4

const GRAVITY = 18.5;
const TURF_RESTITUTION = 0.54;
const AIR_DRAG = 0.08;
const ROLL_FRICTION = 1.32;
const DRIBBLE_REACH_EXTRA = 0.24;
const KICK_REACH = 3.6;
const RESET_DELAY_SEC = 2.4;

function createSoccerTexture(scene: Scene): DynamicTexture {
  const tex = new DynamicTexture("TEX_SOCCER_BALL", { width: 512, height: 256 }, scene, true);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;

  // Crisp classic matte-white leather base
  ctx.fillStyle = "#f4f6f8";
  ctx.fillRect(0, 0, 512, 256);

  // Subtle panel seam lines for tactile leather craft
  ctx.strokeStyle = "#d0d5dc";
  ctx.lineWidth = 2.5;
  for (let x = 0; x <= 512; x += 64) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 256);
    ctx.stroke();
  }
  for (let y = 0; y <= 256; y += 64) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(512, y);
    ctx.stroke();
  }

  // Classic charcoal-black pentagon patches across two equatorial bands + poles
  const drawPoly = (cx: number, cy: number, r: number, sides: number, rot = 0): void => {
    ctx.beginPath();
    for (let i = 0; i < sides; i++) {
      const a = rot + (i * Math.PI * 2) / sides;
      const px = cx + Math.cos(a) * r;
      const py = cy + Math.sin(a) * r;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.fillStyle = "#181d24";
    ctx.fill();
    ctx.strokeStyle = "#303843";
    ctx.lineWidth = 2;
    ctx.stroke();
  };

  for (let i = 0; i < 4; i++) {
    drawPoly(64 + i * 128, 86, 26, 5, -Math.PI * 0.5);
    drawPoly(i * 128, 170, 26, 5, Math.PI * 0.5);
  }
  drawPoly(512, 170, 26, 5, Math.PI * 0.5);
  // Dark polar caps
  ctx.fillStyle = "#181d24";
  ctx.fillRect(0, 0, 512, 22);
  ctx.fillRect(0, 234, 512, 22);

  // Subtle school navy trim accent band around stitches
  ctx.strokeStyle = "#1f4e84";
  ctx.lineWidth = 2;
  for (let i = 0; i < 4; i++) {
    ctx.beginPath();
    ctx.moveTo(64 + i * 128, 112);
    ctx.lineTo(128 + i * 128, 144);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(64 + i * 128, 112);
    ctx.lineTo(i * 128, 144);
    ctx.stroke();
  }

  tex.update(false);
  return tex;
}

function createSoftDiscTex(scene: Scene, name: string): DynamicTexture {
  const tex = new DynamicTexture(name, { width: 64, height: 64 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  g.addColorStop(0, "rgba(0,0,0,0.48)");
  g.addColorStop(0.6, "rgba(0,0,0,0.22)");
  g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
}

function createParticleTex(scene: Scene): DynamicTexture {
  const tex = new DynamicTexture("FX_FOOTBALL_PARTICLE", { width: 32, height: 32 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const g = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
  g.addColorStop(0, "rgba(255,255,255,1)");
  g.addColorStop(0.55, "rgba(255,255,255,0.65)");
  g.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 32, 32);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
}

export class FootballGame {
  private readonly ballMesh: Mesh;
  private readonly shadowMesh: Mesh;
  private readonly ringMesh: Mesh;
  private readonly ringMat: StandardMaterial;
  private readonly dustFx: ParticleSystem;
  private readonly confettiFx: ParticleSystem;
  private readonly callbacks: FootballCallbacks;

  private posB: [number, number, number] = [PITCH_CX, PITCH_CY, PITCH_GROUND_Z + BALL_RADIUS];
  private velB: [number, number, number] = [0, 0, 0];
  private prevPlayerB: [number, number, number] | null = null;
  private ballQuat = Quaternion.Identity();
  private inInterior = false;
  private fxEnabled = true;
  private elapsed = 0;

  private score = 0;
  private southGoals = 0;
  private northGoals = 0;
  private resetTimer = -1;
  private postSoundCooldown = 0;
  private dribbleCooldown = 0;

  constructor(scene: Scene, callbacks: FootballCallbacks = {}) {
    this.callbacks = callbacks;

    this.ballMesh = MeshBuilder.CreateSphere(
      "INTERACT_SOCCER_BALL",
      { diameter: BALL_RADIUS * 2, segments: 18 },
      scene,
    );
    const ballMat = new StandardMaterial("MAT_SOCCER_BALL", scene);
    ballMat.diffuseTexture = createSoccerTexture(scene);
    ballMat.specularColor = new Color3(0.28, 0.28, 0.28);
    ballMat.specularPower = 36;
    this.ballMesh.material = ballMat;
    this.ballMesh.isPickable = false;
    this.ballMesh.rotationQuaternion = this.ballQuat;

    // Grounded contact shadow disc that scales/fades with ball altitude
    this.shadowMesh = MeshBuilder.CreateDisc(
      "INTERACT_SOCCER_SHADOW",
      { radius: BALL_RADIUS * 1.45, tessellation: 16 },
      scene,
    );
    this.shadowMesh.rotation.x = Math.PI * 0.5;
    const shadowMat = new StandardMaterial("MAT_SOCCER_SHADOW", scene);
    shadowMat.diffuseTexture = createSoftDiscTex(scene, "TEX_SOCCER_SHADOW");
    shadowMat.opacityTexture = shadowMat.diffuseTexture;
    shadowMat.useAlphaFromDiffuseTexture = true;
    shadowMat.emissiveColor = new Color3(0, 0, 0);
    shadowMat.specularColor = new Color3(0, 0, 0);
    shadowMat.disableLighting = true;
    this.shadowMesh.material = shadowMat;
    this.shadowMesh.isPickable = false;

    // Pulsing subtle turf locator ring so players instantly spot the interactive football
    this.ringMesh = MeshBuilder.CreateTorus(
      "INTERACT_SOCCER_RING",
      { diameter: BALL_RADIUS * 3.8, thickness: 0.045, tessellation: 28 },
      scene,
    );
    this.ringMat = new StandardMaterial("MAT_SOCCER_RING", scene);
    this.ringMat.diffuseColor = new Color3(0.95, 0.80, 0.28);
    this.ringMat.emissiveColor = new Color3(0.95, 0.72, 0.18);
    this.ringMat.specularColor = new Color3(0, 0, 0);
    this.ringMat.alpha = 0.7;
    this.ringMesh.material = this.ringMat;
    this.ringMesh.isPickable = false;

    const pTex = createParticleTex(scene);

    // Kick & turf-bounce dust burst (standard alpha blend so dust reads cleanly against bright sky/turf)
    this.dustFx = new ParticleSystem("FX_FOOTBALL_DUST", 36, scene);
    this.dustFx.blendMode = ParticleSystem.BLENDMODE_STANDARD;
    this.dustFx.particleTexture = pTex;
    this.dustFx.emitter = blenderToBabylon(this.posB);
    this.dustFx.minEmitBox = new Vector3(-0.18, -0.05, -0.18);
    this.dustFx.maxEmitBox = new Vector3(0.18, 0.08, 0.18);
    this.dustFx.color1 = new Color4(0.92, 0.90, 0.82, 0.6);
    this.dustFx.color2 = new Color4(0.75, 0.88, 0.68, 0.45);
    this.dustFx.colorDead = new Color4(0.9, 0.9, 0.85, 0.0);
    this.dustFx.minSize = 0.12;
    this.dustFx.maxSize = 0.28;
    this.dustFx.minLifeTime = 0.25;
    this.dustFx.maxLifeTime = 0.55;
    this.dustFx.emitRate = 0;
    this.dustFx.gravity = new Vector3(0, -1.6, 0);
    this.dustFx.direction1 = new Vector3(-1.4, 0.6, -1.4);
    this.dustFx.direction2 = new Vector3(1.4, 1.8, 1.4);
    this.dustFx.minEmitPower = 0.6;
    this.dustFx.maxEmitPower = 1.8;
    this.dustFx.start();

    // Goal celebration vivid gold/crimson/royal confetti burst (standard alpha blend pops against daylight sky!)
    this.confettiFx = new ParticleSystem("FX_GOAL_CONFETTI", 96, scene);
    this.confettiFx.blendMode = ParticleSystem.BLENDMODE_STANDARD;
    this.confettiFx.particleTexture = pTex;
    this.confettiFx.emitter = blenderToBabylon([PITCH_CX, NORTH_GOAL_Y, PITCH_GROUND_Z + 1.8]);
    this.confettiFx.minEmitBox = new Vector3(-3.4, -0.3, -0.4);
    this.confettiFx.maxEmitBox = new Vector3(3.4, 0.8, 0.4);
    this.confettiFx.color1 = new Color4(1.0, 0.78, 0.14, 1.0);
    this.confettiFx.color2 = new Color4(0.92, 0.22, 0.20, 1.0);
    this.confettiFx.colorDead = new Color4(0.18, 0.56, 0.94, 0.0);
    this.confettiFx.minSize = 0.24;
    this.confettiFx.maxSize = 0.46;
    this.confettiFx.minLifeTime = 1.1;
    this.confettiFx.maxLifeTime = 2.2;
    this.confettiFx.emitRate = 0;
    this.confettiFx.gravity = new Vector3(0, -4.6, 0);
    this.confettiFx.direction1 = new Vector3(-2.8, 3.8, -2.6);
    this.confettiFx.direction2 = new Vector3(2.8, 6.8, 2.6);
    this.confettiFx.minEmitPower = 1.2;
    this.confettiFx.maxEmitPower = 3.2;
    this.confettiFx.start();

    this.syncMeshes();
  }

  setInInterior(inInterior: boolean): void {
    this.inInterior = inInterior;
    this.ballMesh.setEnabled(!inInterior);
    this.shadowMesh.setEnabled(!inInterior);
    this.ringMesh.setEnabled(!inInterior);
  }

  setEffectsEnabled(enabled: boolean): void {
    this.fxEnabled = enabled;
  }

  getScore(): number {
    return this.score;
  }

  getBallBlenderPos(): Vec3Tuple {
    return [this.posB[0], this.posB[1], this.posB[2]];
  }

  getState(): FootballState {
    return {
      ballBlender: [
        Math.round(this.posB[0] * 1000) / 1000,
        Math.round(this.posB[1] * 1000) / 1000,
        Math.round(this.posB[2] * 1000) / 1000,
      ],
      velBlender: [
        Math.round(this.velB[0] * 1000) / 1000,
        Math.round(this.velB[1] * 1000) / 1000,
        Math.round(this.velB[2] * 1000) / 1000,
      ],
      score: this.score,
      southGoals: this.southGoals,
      northGoals: this.northGoals,
      inGoalCelebration: this.resetTimer > 0,
    };
  }

  isNearBall(playerBlender: Vec3Tuple, maxDist = KICK_REACH): boolean {
    if (this.inInterior) return false;
    const dx = this.posB[0] - playerBlender[0];
    const dy = this.posB[1] - playerBlender[1];
    const dz = Math.abs(playerBlender[2] - PITCH_GROUND_Z);
    return dz < 2.1 && Math.hypot(dx, dy) <= maxDist;
  }

  isPlayerOnPitch(playerBlender: Vec3Tuple): boolean {
    if (this.inInterior) return false;
    return (
      playerBlender[0] >= -88 &&
      playerBlender[0] <= -30 &&
      playerBlender[1] >= -54 &&
      playerBlender[1] <= 30 &&
      Math.abs(playerBlender[2] - PITCH_GROUND_Z) < 2.4
    );
  }

  getPromptText(playerBlender: Vec3Tuple): string | null {
    if (this.inInterior) return null;
    if (this.resetTimer > 0 && this.isPlayerOnPitch(playerBlender)) {
      return "破门得分！即将自动开球 · 按 B 可立即重置";
    }
    if (this.isNearBall(playerBlender)) {
      return "靠近足球 · 按 G 射门 / Shift+G 大力抽射 · B 重置";
    }
    if (this.isPlayerOnPitch(playerBlender)) {
      return "足球场互动 · 走近足球自动带球，按 G 射门，B 回中圈";
    }
    return null;
  }

  resetToCenter(notify = false): void {
    this.posB = [PITCH_CX, PITCH_CY, PITCH_GROUND_Z + BALL_RADIUS];
    this.velB = [0, 0, 0];
    this.resetTimer = -1;
    this.dribbleCooldown = 0.25;
    this.burstDust(10);
    this.syncMeshes();
    if (notify) this.callbacks.onReset?.();
  }

  placeBallBlender(pos: Vec3Tuple): void {
    this.posB = [pos[0], pos[1], Math.max(PITCH_GROUND_Z + BALL_RADIUS, pos[2])];
    this.velB = [0, 0, 0];
    this.resetTimer = -1;
    this.syncMeshes();
  }

  kickFromPlayer(
    playerBlender: Vec3Tuple,
    yawBabylon: number,
    pitchBabylon: number,
    powerShot: boolean,
  ): { kicked: boolean; distance: number } {
    const dx = this.posB[0] - playerBlender[0];
    const dy = this.posB[1] - playerBlender[1];
    const dist = Math.hypot(dx, dy);
    if (!this.isNearBall(playerBlender, KICK_REACH)) {
      return { kicked: false, distance: dist };
    }
    const lookBab = directionFromYawPitch(yawBabylon, pitchBabylon);
    const lookB = babylonToBlender(lookBab);
    let hx = lookB[0];
    let hy = lookB[1];
    const hLen = Math.hypot(hx, hy);
    if (hLen < 0.05) {
      hx = dist > 0.01 ? dx / dist : 0;
      hy = dist > 0.01 ? dy / dist : 1;
    } else {
      hx /= hLen;
      hy /= hLen;
    }
    const speed = powerShot ? 24.5 : 17.5;
    const rawLoft = (powerShot ? 6.2 : 4.2) + Math.max(-1.0, Math.sin(pitchBabylon) * 9.5);
    const loft = Math.max(1.8, Math.min(powerShot ? 11.2 : 8.8, rawLoft));
    this.launchBall([hx * speed, hy * speed, loft], powerShot ? 1.0 : 0.72);
    return { kicked: true, distance: dist };
  }

  launchBall(velBlender: Vec3Tuple, intensity = 0.8): void {
    this.velB[0] = velBlender[0];
    this.velB[1] = velBlender[1];
    this.velB[2] = velBlender[2];
    this.dribbleCooldown = 0.22;
    this.burstDust(intensity > 0.85 ? 24 : 14);
    this.callbacks.onKick?.(Math.min(1, Math.max(0.2, intensity)));
  }

  private burstDust(count: number): void {
    if (!this.fxEnabled || this.inInterior) return;
    this.dustFx.emitter = blenderToBabylon([this.posB[0], this.posB[1], PITCH_GROUND_Z + 0.06]);
    this.dustFx.manualEmitCount += count;
  }

  private burstGoalConfetti(side: GoalSide): void {
    if (!this.fxEnabled || this.inInterior) return;
    const gy = side === "north" ? NORTH_GOAL_Y : SOUTH_GOAL_Y;
    this.confettiFx.emitter = blenderToBabylon([PITCH_CX, gy, PITCH_GROUND_Z + 1.9]);
    this.confettiFx.manualEmitCount += 68;
  }

  private triggerGoal(side: GoalSide): void {
    if (this.resetTimer > 0) return;
    this.score += 1;
    if (side === "north") this.northGoals += 1;
    else this.southGoals += 1;
    this.resetTimer = RESET_DELAY_SEC;
    this.burstGoalConfetti(side);
    this.callbacks.onGoal?.(side, this.score);
  }

  private collideCylinderPost(px: number, py: number, minZ: number, maxZ: number): void {
    const z = this.posB[2];
    if (z < minZ - BALL_RADIUS || z > maxZ + BALL_RADIUS) return;
    const dx = this.posB[0] - px;
    const dy = this.posB[1] - py;
    const d = Math.hypot(dx, dy);
    const minDist = POST_RADIUS + BALL_RADIUS;
    if (d < minDist && d > 1e-4) {
      const nx = dx / d;
      const ny = dy / d;
      this.posB[0] = px + nx * minDist;
      this.posB[1] = py + ny * minDist;
      const vn = this.velB[0] * nx + this.velB[1] * ny;
      if (vn < 0) {
        const bounce = 1.65;
        this.velB[0] -= bounce * vn * nx;
        this.velB[1] -= bounce * vn * ny;
        if (Math.abs(vn) > 2.0 && this.postSoundCooldown <= 0) {
          this.postSoundCooldown = 0.22;
          this.callbacks.onPostHit?.();
        }
      }
    }
  }

  private collideCrossbar(gy: number): void {
    const x = this.posB[0];
    if (x < PITCH_CX - GOAL_HALF_W - BALL_RADIUS || x > PITCH_CX + GOAL_HALF_W + BALL_RADIUS) return;
    const barZ = PITCH_GROUND_Z + GOAL_HEIGHT;
    const dy = this.posB[1] - gy;
    const dz = this.posB[2] - barZ;
    const d = Math.hypot(dy, dz);
    const minDist = POST_RADIUS + BALL_RADIUS;
    if (d < minDist && d > 1e-4) {
      const ny = dy / d;
      const nz = dz / d;
      this.posB[1] = gy + ny * minDist;
      this.posB[2] = barZ + nz * minDist;
      const vn = this.velB[1] * ny + this.velB[2] * nz;
      if (vn < 0) {
        this.velB[1] -= 1.62 * vn * ny;
        this.velB[2] -= 1.62 * vn * nz;
        if (Math.abs(vn) > 2.0 && this.postSoundCooldown <= 0) {
          this.postSoundCooldown = 0.22;
          this.callbacks.onPostHit?.();
        }
      }
    }
  }

  private stepGoalPhysics(side: GoalSide): void {
    const dir = side === "north" ? 1 : -1;
    const gy = side === "north" ? NORTH_GOAL_Y : SOUTH_GOAL_Y;
    const by = gy + dir * GOAL_DEPTH;
    const leftX = PITCH_CX - GOAL_HALF_W;
    const rightX = PITCH_CX + GOAL_HALF_W;
    const topZ = PITCH_GROUND_Z + GOAL_HEIGHT;

    // Uprights & crossbar
    this.collideCylinderPost(leftX, gy, PITCH_GROUND_Z, topZ);
    this.collideCylinderPost(rightX, gy, PITCH_GROUND_Z, topZ);
    this.collideCrossbar(gy);

    // Check if ball is past the goal line & inside the goal box
    const pastLine = dir > 0 ? this.posB[1] > gy + BALL_RADIUS * 0.65 : this.posB[1] < gy - BALL_RADIUS * 0.65;
    const withinWidth = this.posB[0] > leftX + POST_RADIUS && this.posB[0] < rightX - POST_RADIUS;
    const withinBack = dir > 0 ? this.posB[1] < by + 0.6 : this.posB[1] > by - 0.6;
    const belowBar = this.posB[2] < topZ - BALL_RADIUS * 0.4;

    if (pastLine && withinWidth && belowBar && withinBack) {
      this.triggerGoal(side);
      // Soft net containment (back net, side nets, top net)
      if (dir > 0 && this.posB[1] > by - BALL_RADIUS) {
        this.posB[1] = by - BALL_RADIUS;
        if (this.velB[1] > 0) this.velB[1] = -this.velB[1] * 0.22;
        this.velB[0] *= 0.55;
      } else if (dir < 0 && this.posB[1] < by + BALL_RADIUS) {
        this.posB[1] = by + BALL_RADIUS;
        if (this.velB[1] < 0) this.velB[1] = -this.velB[1] * 0.22;
        this.velB[0] *= 0.55;
      }
      if (this.posB[0] < leftX + BALL_RADIUS) {
        this.posB[0] = leftX + BALL_RADIUS;
        if (this.velB[0] < 0) this.velB[0] = -this.velB[0] * 0.25;
      } else if (this.posB[0] > rightX - BALL_RADIUS) {
        this.posB[0] = rightX - BALL_RADIUS;
        if (this.velB[0] > 0) this.velB[0] = -this.velB[0] * 0.25;
      }
      if (this.posB[2] > topZ - BALL_RADIUS) {
        this.posB[2] = topZ - BALL_RADIUS;
        if (this.velB[2] > 0) this.velB[2] = -this.velB[2] * 0.25;
      }
    }
  }

  update(dtRaw: number, playerBlender: Vec3Tuple, sprinting: boolean, playerInFlight: boolean): void {
    const dt = Math.min(Math.max(dtRaw, 0), 0.05);
    this.elapsed += dt;
    if (this.postSoundCooldown > 0) this.postSoundCooldown -= dt;
    if (this.dribbleCooldown > 0) this.dribbleCooldown -= dt;

    if (this.resetTimer > 0) {
      this.resetTimer -= dt;
      if (this.resetTimer <= 0) {
        this.resetToCenter(false);
      }
    }

    // Track player horizontal velocity for smooth auto-dribble touch kicks
    let pvx = 0;
    let pvy = 0;
    if (this.prevPlayerB && dt > 1e-4) {
      pvx = (playerBlender[0] - this.prevPlayerB[0]) / dt;
      pvy = (playerBlender[1] - this.prevPlayerB[1]) / dt;
    }
    this.prevPlayerB = [playerBlender[0], playerBlender[1], playerBlender[2]];

    // Auto-dribble contact with player feet when walking/sprinting on pitch
    if (!this.inInterior && !playerInFlight && this.dribbleCooldown <= 0) {
      const dz = Math.abs(playerBlender[2] - PITCH_GROUND_Z);
      const ballLow = this.posB[2] - BALL_RADIUS <= PITCH_GROUND_Z + 1.0;
      if (dz < 1.25 && ballLow) {
        const dx = this.posB[0] - playerBlender[0];
        const dy = this.posB[1] - playerBlender[1];
        const d = Math.hypot(dx, dy);
        const touchDist = 0.42 + BALL_RADIUS + DRIBBLE_REACH_EXTRA;
        if (d < touchDist && d > 1e-4) {
          const nx = dx / d;
          const ny = dy / d;
          // Push out immediately so ball never clips through player's ankles
          this.posB[0] = playerBlender[0] + nx * (touchDist + 0.04);
          this.posB[1] = playerBlender[1] + ny * (touchDist + 0.04);

          const pSpeed = Math.hypot(pvx, pvy);
          const dirX = pSpeed > 0.6 ? pvx / pSpeed * 0.55 + nx * 0.45 : nx;
          const dirY = pSpeed > 0.6 ? pvy / pSpeed * 0.55 + ny * 0.45 : ny;
          const dn = Math.hypot(dirX, dirY) || 1;
          const kickSpd = Math.max(sprinting ? 10.2 : 6.2, Math.min(13.0, pSpeed * 1.32));
          this.velB[0] = (dirX / dn) * kickSpd;
          this.velB[1] = (dirY / dn) * kickSpd;
          this.velB[2] = Math.max(this.velB[2], sprinting ? 1.85 : 1.05);
          this.dribbleCooldown = 0.16;
          this.burstDust(6);
          this.callbacks.onKick?.(sprinting ? 0.55 : 0.32);
        }
      }
    }

    // Integrate ball physics
    const airDrag = Math.max(0, 1 - AIR_DRAG * dt);
    this.velB[0] *= airDrag;
    this.velB[1] *= airDrag;
    this.velB[2] -= GRAVITY * dt;

    this.posB[0] += this.velB[0] * dt;
    this.posB[1] += this.velB[1] * dt;
    this.posB[2] += this.velB[2] * dt;

    // Turf ground collision, bounce & rolling friction
    const minZ = PITCH_GROUND_Z + BALL_RADIUS;
    if (this.posB[2] <= minZ) {
      this.posB[2] = minZ;
      if (this.velB[2] < -2.2) {
        this.burstDust(Math.min(14, Math.round(Math.abs(this.velB[2]) * 1.4)));
      }
      if (Math.abs(this.velB[2]) > 0.9) {
        this.velB[2] = -this.velB[2] * TURF_RESTITUTION;
      } else {
        this.velB[2] = 0;
      }
      const friction = Math.exp(-ROLL_FRICTION * dt);
      this.velB[0] *= friction;
      this.velB[1] *= friction;
      if (Math.hypot(this.velB[0], this.velB[1]) < 0.08 && this.velB[2] === 0) {
        this.velB[0] = 0;
        this.velB[1] = 0;
      }
    }

    // Goalposts, crossbars, nets & goal triggers
    this.stepGoalPhysics("north");
    this.stepGoalPhysics("south");

    // Outer pitch terrace rebound wall (keeps ball playfully inside sports field!)
    if (this.posB[0] < BOUNDS_MIN_X) {
      this.posB[0] = BOUNDS_MIN_X;
      if (this.velB[0] < 0) this.velB[0] = -this.velB[0] * 0.65;
    } else if (this.posB[0] > BOUNDS_MAX_X) {
      this.posB[0] = BOUNDS_MAX_X;
      if (this.velB[0] > 0) this.velB[0] = -this.velB[0] * 0.65;
    }
    if (this.posB[1] < BOUNDS_MIN_Y) {
      this.posB[1] = BOUNDS_MIN_Y;
      if (this.velB[1] < 0) this.velB[1] = -this.velB[1] * 0.65;
    } else if (this.posB[1] > BOUNDS_MAX_Y) {
      this.posB[1] = BOUNDS_MAX_Y;
      if (this.velB[1] > 0) this.velB[1] = -this.velB[1] * 0.65;
    }

    // Physical rolling quaternion rotation coupled to horizontal velocity (Babylon coords!)
    const hSpeed = Math.hypot(this.velB[0], this.velB[1]);
    if (hSpeed > 0.05) {
      const velBab = blenderToBabylon([this.velB[0], this.velB[1], 0]);
      const axis = new Vector3(velBab.z, 0, -velBab.x).normalize();
      const angle = (hSpeed * dt) / BALL_RADIUS;
      const dq = Quaternion.RotationAxis(axis, angle);
      this.ballQuat = dq.multiply(this.ballQuat).normalize();
    }

    this.syncMeshes();
  }

  private syncMeshes(): void {
    const ballBab = blenderToBabylon(this.posB);
    this.ballMesh.position.copyFrom(ballBab);
    this.ballMesh.rotationQuaternion = this.ballQuat;

    const altitude = Math.max(0, this.posB[2] - (PITCH_GROUND_Z + BALL_RADIUS));
    const shadowBab = blenderToBabylon([this.posB[0], this.posB[1], PITCH_GROUND_Z + 0.012]);
    this.shadowMesh.position.copyFrom(shadowBab);
    const shScale = Math.max(0.45, 1.0 - altitude * 0.08);
    this.shadowMesh.scaling.set(shScale, shScale, shScale);

    // Gentle pulsing gold ring around ball when on/near turf
    const showRing = altitude < 0.8 && this.resetTimer <= 0;
    this.ringMesh.isVisible = showRing;
    if (showRing) {
      this.ringMesh.position.copyFrom(blenderToBabylon([this.posB[0], this.posB[1], PITCH_GROUND_Z + 0.028]));
      const pulse = 0.92 + Math.sin(this.elapsed * 3.2) * 0.14;
      this.ringMesh.scaling.set(pulse, 1.0, pulse);
      this.ringMat.alpha = 0.42 + Math.sin(this.elapsed * 3.2) * 0.22;
    }
  }
}
