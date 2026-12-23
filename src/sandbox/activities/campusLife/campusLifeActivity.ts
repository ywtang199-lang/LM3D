import type {
  CampusServices,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
import type { FpsController } from "../../../player/fpsController";
import type { InteriorDef } from "../../../systems/interiors";
import type { Vec3Tuple } from "../../../world/coords";
import { createBikeCockpit, type BikeCockpitHandle } from "./bikeCockpitBuilder";
import { OrganicFxManager } from "./organicFxBuilder";

type RideFeelCapableController = FpsController & {
  setRideFeel?: (active: boolean) => void;
};

export type CampusLifeSpot = "koi" | "deer" | "bike" | null;

export interface CampusLifeUiState {
  readonly nearSpot: CampusLifeSpot;
  readonly ridingBike: boolean;
  readonly bikeSpeedKmh: number;
  readonly koiFeeds: number;
  readonly deerFeeds: number;
  readonly lastFortune: string;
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

  // Dedicated ResourceScope-owned first-person bicycle cockpit & auto-disposing organic pond/deer FX
  private bikeScope: ResourceScope | null = null;
  private bikeCockpit: BikeCockpitHandle | null = null;
  private organicFx: OrganicFxManager | null = null;

  private readonly listeners = new Set<() => void>();
  private cachedUiState: CampusLifeUiState | null = null;
  private lastUiNotifyMs = 0;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    this.organicFx = new OrganicFxManager(services.scene);
    this.koiFeeds = services.memory.get<number>(KOI_MEM_KEY, 0) || 0;
    this.deerFeeds = services.memory.get<number>(DEER_MEM_KEY, 0) || 0;

    scope.defer(() => {
      this.setRidingBike(false);
      this.disposeBikeRig();
      this.clearTempFx();
      this.organicFx = null;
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
      this.bikeCockpit?.update({
        nowMs: frame.nowMs,
        dt,
        yawBabylon: frame.yawBabylon,
        speedKmh: this.bikeSpeedKmh,
        visible: showFirstRig,
      });
      if (frame.nowMs - this.lastUiNotifyMs >= 160) {
        this.lastUiNotifyMs = frame.nowMs;
        this.emitChange();
      }
    } else {
      this.bikeSpeedKmh = 0;
    }
    this.prevPosB = [px, py, frame.playerBlender[2]];

    // Step organic Morning Pond & Deer Garden FX (auto-disposes fxScope when queues drain empty)
    this.organicFx?.update(dt);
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
    this.bikeCockpit?.triggerBellStrike(performance.now());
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
    (this.services?.controller as RideFeelCapableController | undefined)?.setRideFeel?.(next);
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

  /** V3 first-person commuter bicycle cockpit owned by its own ResourceScope (zero texture leak). */
  private ensureBikeRig(): void {
    if (this.bikeCockpit || !this.services) return;
    const scope = createScope("free/campus_life/bike");
    this.bikeScope = scope;
    this.bikeCockpit = createBikeCockpit(this.services.scene, this.services.camera, scope);
  }

  private disposeBikeRig(): void {
    this.bikeCockpit = null;
    this.bikeScope?.dispose();
    this.bikeScope = null;
  }

  private spawnPondRipples(): void {
    this.organicFx?.spawnKoiFeedBurst(MORNING_POND_B, this.prevPosB ?? undefined);
  }

  private spawnDeerGlowMotes(): void {
    this.organicFx?.spawnDeerBurst(DEER_GARDEN_B);
  }

  private clearTempFx(): void {
    this.organicFx?.clear();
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
        bikeTriangles: this.bikeCockpit?.triangleCount ?? 0,
        hasActiveFx: this.organicFx?.hasActiveFx() ?? false,
      }),
      feedKoi: () => this.feedKoi(),
      feedDeer: () => this.feedDeer(),
      toggleBike: () => this.toggleBike(),
      ringBell: () => this.ringBell(),
    };
  }
}
