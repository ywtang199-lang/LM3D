import {
  Color3,
  Engine,
  Mesh,
  MeshBuilder,
  StandardMaterial,
  TransformNode,
  Vector3,
} from "@babylonjs/core";
import type {
  CampusServices,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import type { InteriorDef } from "../../../systems/interiors";
import { blenderToBabylon, type Vec3Tuple } from "../../../world/coords";

export type CampusLifeSpot = "koi" | "deer" | "bike" | null;

export interface CampusLifeUiState {
  readonly nearSpot: CampusLifeSpot;
  readonly ridingBike: boolean;
  readonly bikeSpeedKmh: number;
  readonly koiFeeds: number;
  readonly deerFeeds: number;
  readonly lastFortune: string;
}

interface RippleFx {
  mesh: Mesh;
  mat: StandardMaterial;
  age: number;
  maxAge: number;
}

interface FloatingMote {
  mesh: Mesh;
  mat: StandardMaterial;
  baseBab: Vector3;
  velY: number;
  phase: number;
  age: number;
  maxAge: number;
}

// Verified exterior anchors from data/campus-layout.json & docs/V3_ANCHOR_SURVEY.json
const MORNING_POND_B: Vec3Tuple = [5.0, 45.5, 0.13];
const DEER_GARDEN_B: Vec3Tuple = [90.0, -33.5, 0.0];
const BIKE_SHED_B: Vec3Tuple = [52.5, -84.0, 0.0];

const KOI_RADIUS = 11.0;
const DEER_RADIUS = 10.5;
const BIKE_RADIUS = 11.5;

const KOI_MEM_KEY = "campusLife.koiFeeds";
const DEER_MEM_KEY = "campusLife.deerFeeds";

const DEER_FORTUNES = [
  "树深时见鹿，溪午不闻钟 · 今日宜漫步梅溪湖畔",
  "梅花鹿轻轻点了点头 · 好运与好天气都在路上",
  "红枫与暖风正好 · 放慢脚步也是一种风景",
  "学会生存，学会关心 · 小鹿收下了你的香甜鹿饼",
] as const;

export class CampusLifeActivity implements FreeActivityPlugin {
  readonly id = "free/campus_life" as const;
  readonly label = "校园慢生活（晨池/鹿苑/单车）";
  readonly zones = ["exterior"] as const;

  private services: CampusServices | null = null;
  private nearSpot: CampusLifeSpot = null;
  private ridingBike = false;
  private bikeSpeedKmh = 0;
  private prevPosB: Vec3Tuple | null = null;

  private koiFeeds = 0;
  private deerFeeds = 0;
  private lastFortune = "";

  // Zero-texture lightweight dynamic effects & first-person bike handlebar rig
  private bikeHandlebar: TransformNode | null = null;
  private bikeMeshes: Mesh[] = [];
  private bikeMats: StandardMaterial[] = [];
  private ripples: RippleFx[] = [];
  private motes: FloatingMote[] = [];

  private readonly listeners = new Set<() => void>();
  private cachedUiState: CampusLifeUiState | null = null;
  private lastUiNotifyMs = 0;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    this.koiFeeds = services.memory.get<number>(KOI_MEM_KEY, 0) || 0;
    this.deerFeeds = services.memory.get<number>(DEER_MEM_KEY, 0) || 0;

    scope.defer(() => {
      this.setRidingBike(false);
      this.disposeBikeRig();
      this.clearTempFx();
      this.services = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.campusLife = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.campusLife;
      });
    }
    this.emitChange();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getUiState(): CampusLifeUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const state: CampusLifeUiState = {
      nearSpot: this.nearSpot,
      ridingBike: this.ridingBike,
      bikeSpeedKmh: this.bikeSpeedKmh,
      koiFeeds: this.koiFeeds,
      deerFeeds: this.deerFeeds,
      lastFortune: this.lastFortune,
    };
    this.cachedUiState = state;
    return state;
  }

  onInteriorEntered(_def: InteriorDef): void {
    if (this.ridingBike) {
      this.setRidingBike(false);
    }
    this.clearTempFx();
  }

  getPromptText(frame: WorldFrame): string | null {
    if (frame.activeInterior || frame.introVisible) return null;
    if (this.ridingBike) {
      return "校园骑行中 · G 清脆按铃 · E 下车停放";
    }
    if (this.nearSpot === "koi") return "晨池锦鲤 · 按 E 撒一把鱼食";
    if (this.nearSpot === "deer") return "鹿苑花园 · 按 E 投喂香甜鹿饼";
    if (this.nearSpot === "bike") return "校园单车棚 · 按 E 推车上路骑行";
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (frame.activeInterior || frame.introVisible) return false;
    if (this.ridingBike) {
      if (event.code === "KeyG") {
        this.ringBell();
        return true;
      }
      if (event.code === "KeyE" || event.code === "Escape") {
        this.setRidingBike(false);
        return true;
      }
      return false;
    }
    if (event.code === "KeyE" && this.nearSpot) {
      if (this.nearSpot === "koi") {
        this.feedKoi();
        return true;
      }
      if (this.nearSpot === "deer") {
        this.feedDeer();
        return true;
      }
      if (this.nearSpot === "bike") {
        this.toggleBike();
        return true;
      }
    }
    return false;
  }

  update(frame: WorldFrame): void {
    if (!this.services) return;
    const dt = Math.max(0, Math.min(0.1, frame.dt));
    const [px, py] = frame.playerBlender;

    // Proximity spot resolution
    const dKoi = Math.hypot(px - MORNING_POND_B[0], py - MORNING_POND_B[1]);
    const dDeer = Math.hypot(px - DEER_GARDEN_B[0], py - DEER_GARDEN_B[1]);
    const dBike = Math.hypot(px - BIKE_SHED_B[0], py - BIKE_SHED_B[1]);
    let nextSpot: CampusLifeSpot = null;
    if (dKoi <= KOI_RADIUS) nextSpot = "koi";
    else if (dDeer <= DEER_RADIUS) nextSpot = "deer";
    else if (dBike <= BIKE_RADIUS) nextSpot = "bike";

    if (nextSpot !== this.nearSpot) {
      this.nearSpot = nextSpot;
      this.emitChange();
    }

    // Track riding speed & gentle handlebar sway
    if (this.ridingBike) {
      if (this.prevPosB && dt > 0.001) {
        const dist = Math.hypot(px - this.prevPosB[0], py - this.prevPosB[1]);
        const kmh = (dist / dt) * 3.6;
        this.bikeSpeedKmh = this.bikeSpeedKmh * 0.72 + kmh * 0.28;
      }
      const showFirstRig = this.services.controller.getPerspective() === "first";
      if (this.bikeHandlebar) {
        this.bikeHandlebar.setEnabled(showFirstRig);
        if (showFirstRig) {
          const speedNorm = Math.min(1, this.bikeSpeedKmh / 24);
          this.bikeHandlebar.position.y = -0.195 + Math.sin(frame.nowMs * 0.012) * 0.008 * speedNorm;
        }
      }
      if (frame.nowMs - this.lastUiNotifyMs >= 160) {
        this.lastUiNotifyMs = frame.nowMs;
        this.emitChange();
      }
    } else {
      this.bikeSpeedKmh = 0;
    }
    this.prevPosB = [px, py, frame.playerBlender[2]];

    // Step expanding pond ripples
    for (let i = this.ripples.length - 1; i >= 0; i--) {
      const r = this.ripples[i];
      r.age += dt;
      if (r.age >= r.maxAge) {
        r.mesh.dispose(false, false);
        r.mat.dispose(false, false);
        this.ripples.splice(i, 1);
        continue;
      }
      const p = r.age / r.maxAge;
      const scale = 0.25 + p * 2.2;
      r.mesh.scaling.set(scale, scale, scale);
      r.mat.alpha = (1 - p) * 0.55;
    }

    // Step golden firefly/blessing motes
    for (let i = this.motes.length - 1; i >= 0; i--) {
      const m = this.motes[i];
      m.age += dt;
      if (m.age >= m.maxAge) {
        m.mesh.dispose(false, false);
        m.mat.dispose(false, false);
        this.motes.splice(i, 1);
        continue;
      }
      const p = m.age / m.maxAge;
      m.mesh.position.set(
        m.baseBab.x + Math.sin(m.age * 2.4 + m.phase) * 0.35,
        m.baseBab.y + m.velY * m.age,
        m.baseBab.z + Math.cos(m.age * 2.0 + m.phase) * 0.35,
      );
      m.mat.alpha = Math.sin(p * Math.PI) * 0.85;
    }
  }

  // ---------------- Public UI Actions ----------------

  feedKoi(): void {
    if (!this.services) return;
    this.koiFeeds += 1;
    this.services.memory.set(KOI_MEM_KEY, this.koiFeeds);
    this.spawnPondRipples();
    this.playWaterPlopSfx();
    this.services.hud.showStatusToast(
      `晨池喂鱼 · 第 ${this.koiFeeds} 次`,
      "锦鲤围拢过来啦 · 好运 +1",
      "五条红白锦鲤正欢快抢食，池面泛起圈圈涟漪",
    );
    this.emitChange();
  }

  feedDeer(): void {
    if (!this.services) return;
    this.deerFeeds += 1;
    this.services.memory.set(DEER_MEM_KEY, this.deerFeeds);
    this.lastFortune = DEER_FORTUNES[(this.deerFeeds - 1) % DEER_FORTUNES.length];
    this.spawnDeerGlowMotes();
    this.playChimeSfx();
    this.services.hud.showStatusToast(
      `鹿苑投喂 · 第 ${this.deerFeeds} 次`,
      this.lastFortune,
      "金色萤火微光在鹿苑凉亭与红枫间缓缓升起",
    );
    this.emitChange();
  }

  toggleBike(): void {
    this.setRidingBike(!this.ridingBike);
  }

  ringBell(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;

    // Classic crisp double metallic bicycle bell ("ding-ding!")
    for (const offset of [0, 0.14]) {
      for (const [freq, amp] of [
        [2180, 0.16],
        [4365, 0.08],
      ]) {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + offset);
        g.gain.setValueAtTime(0.001, now + offset);
        g.gain.linearRampToValueAtTime(amp, now + offset + 0.004);
        g.gain.exponentialRampToValueAtTime(0.0001, now + offset + 0.36);
        osc.connect(g);
        g.connect(ctx.destination);
        osc.start(now + offset);
        osc.stop(now + offset + 0.38);
      }
    }
  }

  // ---------------- Internals ----------------

  private setRidingBike(next: boolean): void {
    if (this.ridingBike === next) return;
    this.ridingBike = next;
    this.services?.controller.setSpeedMultiplier(next ? 1.88 : 1.0);
    if (next) {
      this.ensureBikeRig();
      this.ringBell();
      this.services?.hud.showStatusToast(
        "校园单车上路",
        "已推出单车 · 沿红砖林荫道畅快骑行",
        "Shift 加速 · G 清脆按铃 · E 或 Esc 随时下车",
      );
    } else {
      this.disposeBikeRig();
      this.bikeSpeedKmh = 0;
    }
    this.emitChange();
  }

  /** Minimal camera-attached zero-texture bicycle handlebar + chrome bell (~90 tris). */
  private ensureBikeRig(): void {
    if (this.bikeHandlebar || !this.services) return;
    const { scene, camera } = this.services;
    const root = new TransformNode("V3_BIKE_HANDLEBAR", scene);
    root.parent = camera;
    root.position.set(0, -0.195, 0.56);
    root.rotation.x = 0.14;

    const metalMat = new StandardMaterial("V3_BIKE_METAL_MAT", scene);
    metalMat.diffuseColor = new Color3(0.22, 0.25, 0.29);
    metalMat.specularColor = new Color3(0.5, 0.52, 0.55);

    const gripMat = new StandardMaterial("V3_BIKE_GRIP_MAT", scene);
    gripMat.diffuseColor = new Color3(0.64, 0.25, 0.17); // Lushan brick accent grips

    const bellMat = new StandardMaterial("V3_BIKE_BELL_MAT", scene);
    bellMat.diffuseColor = new Color3(0.86, 0.72, 0.36);
    bellMat.specularColor = new Color3(0.8, 0.8, 0.7);
    this.bikeMats = [metalMat, gripMat, bellMat];

    const bar = MeshBuilder.CreateCylinder(
      "V3_BIKE_BAR",
      { diameter: 0.022, height: 0.56, tessellation: 10 },
      scene,
    );
    bar.rotation.z = Math.PI * 0.5;
    bar.parent = root;
    bar.material = metalMat;
    bar.isPickable = false;

    const stem = MeshBuilder.CreateCylinder(
      "V3_BIKE_STEM",
      { diameter: 0.026, height: 0.18, tessellation: 8 },
      scene,
    );
    stem.position.set(0, -0.09, 0.02);
    stem.rotation.x = 0.25;
    stem.parent = root;
    stem.material = metalMat;
    stem.isPickable = false;

    const leftGrip = MeshBuilder.CreateCylinder(
      "V3_BIKE_GRIP_L",
      { diameter: 0.03, height: 0.11, tessellation: 10 },
      scene,
    );
    leftGrip.rotation.z = Math.PI * 0.5;
    leftGrip.position.set(-0.24, 0, 0);
    leftGrip.parent = root;
    leftGrip.material = gripMat;
    leftGrip.isPickable = false;

    const rightGrip = leftGrip.clone("V3_BIKE_GRIP_R");
    rightGrip.position.set(0.24, 0, 0);
    rightGrip.parent = root;

    const bell = MeshBuilder.CreateSphere(
      "V3_BIKE_BELL",
      { diameterX: 0.046, diameterY: 0.028, diameterZ: 0.046, segments: 8 },
      scene,
    );
    bell.position.set(0.12, 0.024, 0);
    bell.parent = root;
    bell.material = bellMat;
    bell.isPickable = false;

    this.bikeMeshes = [bar, stem, leftGrip, rightGrip, bell];
    this.bikeHandlebar = root;
  }

  private disposeBikeRig(): void {
    this.bikeMeshes.forEach((m) => m.dispose(false, false));
    this.bikeMats.forEach((m) => m.dispose(false, false));
    this.bikeHandlebar?.dispose();
    this.bikeMeshes = [];
    this.bikeMats = [];
    this.bikeHandlebar = null;
  }

  private spawnPondRipples(): void {
    if (!this.services) return;
    const { scene } = this.services;
    for (let i = 0; i < 4; i++) {
      const rx = MORNING_POND_B[0] + (Math.random() - 0.5) * 3.2;
      const ry = MORNING_POND_B[1] + (Math.random() - 0.5) * 4.0;
      const torus = MeshBuilder.CreateTorus(
        `V3_KOI_RIPPLE_${Date.now()}_${i}`,
        { diameter: 0.65, thickness: 0.022, tessellation: 18 },
        scene,
      );
      torus.position.copyFrom(blenderToBabylon([rx, ry, 0.135]));
      torus.isPickable = false;
      const mat = new StandardMaterial(`V3_KOI_RIPPLE_MAT_${i}`, scene);
      mat.disableLighting = true;
      mat.emissiveColor = new Color3(0.95, 0.98, 1.0);
      mat.alpha = 0.55;
      torus.material = mat;
      this.ripples.push({ mesh: torus, mat, age: i * 0.12, maxAge: 1.8 });
    }
  }

  private spawnDeerGlowMotes(): void {
    if (!this.services) return;
    const { scene } = this.services;
    for (let i = 0; i < 10; i++) {
      const dx = DEER_GARDEN_B[0] + (Math.random() - 0.5) * 6.5;
      const dy = DEER_GARDEN_B[1] + (Math.random() - 0.5) * 6.5;
      const dz = 0.5 + Math.random() * 1.1;
      const baseBab = blenderToBabylon([dx, dy, dz]);
      const orb = MeshBuilder.CreateSphere(
        `V3_DEER_MOTE_${Date.now()}_${i}`,
        { diameter: 0.08, segments: 6 },
        scene,
      );
      orb.position.copyFrom(baseBab);
      orb.isPickable = false;
      const mat = new StandardMaterial(`V3_DEER_MOTE_MAT_${i}`, scene);
      mat.disableLighting = true;
      mat.emissiveColor = new Color3(1.0, 0.86, 0.44);
      mat.alpha = 0.8;
      mat.alphaMode = Engine.ALPHA_ADD;
      orb.material = mat;
      this.motes.push({
        mesh: orb,
        mat,
        baseBab,
        velY: 0.35 + Math.random() * 0.35,
        phase: Math.random() * Math.PI * 2,
        age: 0,
        maxAge: 2.8 + Math.random() * 1.2,
      });
    }
  }

  private clearTempFx(): void {
    for (const r of this.ripples) {
      r.mesh.dispose(false, false);
      r.mat.dispose(false, false);
    }
    for (const m of this.motes) {
      m.mesh.dispose(false, false);
      m.mat.dispose(false, false);
    }
    this.ripples.length = 0;
    this.motes.length = 0;
  }

  private playWaterPlopSfx(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;
    for (let i = 0; i < 3; i++) {
      const t0 = now + i * 0.085;
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(340 + i * 95, t0);
      osc.frequency.exponentialRampToValueAtTime(760 + i * 110, t0 + 0.065);
      g.gain.setValueAtTime(0.001, t0);
      g.gain.linearRampToValueAtTime(0.14, t0 + 0.008);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.09);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.1);
    }
  }

  private playChimeSfx(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;
    [659.25, 783.99, 1046.5].forEach((freq, idx) => {
      const t0 = now + idx * 0.11;
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, t0);
      g.gain.setValueAtTime(0.001, t0);
      g.gain.linearRampToValueAtTime(0.1, t0 + 0.015);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.55);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + 0.58);
    });
  }

  private emitChange(): void {
    this.cachedUiState = null;
    for (const fn of this.listeners) {
      try {
        fn();
      } catch {
        // ignore
      }
    }
  }

  private getDebugApi(): Record<string, unknown> {
    return {
      getState: () => ({
        ...this.getUiState(),
        speedMultiplier: this.services?.controller.getSpeedMultiplier() ?? 1,
      }),
      feedKoi: () => this.feedKoi(),
      feedDeer: () => this.feedDeer(),
      toggleBike: () => this.toggleBike(),
      ringBell: () => this.ringBell(),
    };
  }
}
