import { Vector3 } from "@babylonjs/core";
import type {
  CampusServices,
  Disposable,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
import type { FpsController } from "../../../player/fpsController";
import type { InteriorDef } from "../../../systems/interiors";
import { blenderToBabylon, yawPitchFromDirection, type Vec3Tuple } from "../../../world/coords";
import type { RoomHandle } from "../../../world/loadInterior";
import { drawCanteenMenuBoard } from "./menuBoardRenderer";
import {
  CANTEEN_DISHES,
  loadTastedDishes,
  pickRandomCombo,
  recordTastedDishes,
  type CanteenDish,
} from "./menuData";
import { buildCanteenMealTray, type MealTrayHandle } from "./trayBuilder";

type GlideCapableController = FpsController & {
  glideToFeet?: (
    feet: Vector3,
    yaw?: number,
    pitch?: number,
    opts?: { durationMs?: number; seatedEyeHeight?: number },
  ) => void;
};

export interface CanteenUiState {
  readonly inCanteen: boolean;
  readonly panelOpen: boolean;
  readonly nearCounter: boolean;
  readonly selectedIds: readonly string[];
  readonly totalPrice: number;
  readonly servedCount: number;
  readonly tastedCount: number;
  readonly totalDishes: number;
  readonly lastOrderTitle: string;
}

const MENU_BOARD_MAT = "mat_int_canteen_menu";
const COUNTER_LINE_X = 356.0; // Queue at (355, 258), facing the west counter.
const TRAY_TABLE_B: Vec3Tuple = [362.20, 257.0, 0.770]; // Open west half of table (clear of napkin box at 363.4, 257.0)
const DINING_SEAT_B: Vec3Tuple = [362.20, 256.15, 0.0];
const AUNTIE_VOICE_URL = "./audio/canteen/auntie_serve.mp3";

export class CanteenActivity implements FreeActivityPlugin {
  readonly id = "free/canteen" as const;
  readonly label = "一楼食堂打饭窗口";
  readonly zones = ["canteen"] as const;

  private services: CampusServices | null = null;
  private keyCapture: Disposable | null = null;
  private menuOverride: Disposable | null = null;
  private trayScope: ResourceScope | null = null;
  private trayHandle: MealTrayHandle | null = null;
  private menuUpdates = 0;
  private lastMenuDrawMs = 0;

  private auntieVoiceBuf: AudioBuffer | null = null;
  private voiceLoaded = false;

  private inCanteen = false;
  private panelOpen = false;
  private nearCounter = false;
  private selectedIds: string[] = ["chili_pork", "tomato_egg", "seaweed_egg_soup"];
  private servedCount = 0;
  private tastedIds: string[] = [];
  private lastOrderTitle = "";

  private readonly listeners = new Set<() => void>();
  private cachedUiState: CanteenUiState | null = null;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    this.tastedIds = loadTastedDishes(services.memory);

    scope.defer(() => {
      this.closePanel();
      this.clearTrayVisuals();
      this.menuOverride?.dispose();
      this.menuOverride = null;
      this.services = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.canteen = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.canteen;
      });
    }

    if (services.interiors.getActive()?.id === "canteen") {
      this.enterCanteen();
    }
    this.emitChange();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getUiState(): CanteenUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const dishes = this.getSelectedDishes();
    const totalPrice = dishes.reduce((s, d) => s + d.price, 0);
    const state: CanteenUiState = {
      inCanteen: this.inCanteen,
      panelOpen: this.panelOpen,
      nearCounter: this.nearCounter,
      selectedIds: this.selectedIds,
      totalPrice,
      servedCount: this.servedCount,
      tastedCount: this.tastedIds.length,
      totalDishes: CANTEEN_DISHES.length,
      lastOrderTitle: this.lastOrderTitle,
    };
    this.cachedUiState = state;
    return state;
  }

  onInteriorEntered(def: InteriorDef, _handle: RoomHandle): void {
    if (def.id !== "canteen") return;
    this.enterCanteen();
  }

  onInteriorExited(def: InteriorDef): void {
    if (def.id !== "canteen") return;
    this.closePanel();
    this.clearTrayVisuals();
    this.menuOverride?.dispose();
    this.menuOverride = null;
    this.inCanteen = false;
    this.nearCounter = false;
    this.emitChange();
  }

  getPromptText(frame: WorldFrame): string | null {
    if (!this.inCanteen || this.panelOpen || frame.introVisible) return null;
    if (this.nearCounter) {
      return "按 E 走到湘味打饭窗口点餐 · 端上餐桌开吃";
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (!this.inCanteen || frame.introVisible) return false;
    if (event.code === "KeyE" && this.nearCounter && !this.panelOpen) {
      this.openPanel();
      return true;
    }
    return false;
  }

  update(frame: WorldFrame): void {
    if (!this.inCanteen) return;
    const [x, y] = frame.playerBlender;
    const nextNear = x <= COUNTER_LINE_X && y >= 248 && y <= 272;
    if (nextNear !== this.nearCounter) {
      this.nearCounter = nextNear;
      this.emitChange();
    }

    // Smooth ~11 Hz scrolling LED ticker along bottom of the 6-window canteen menu board
    if (frame.nowMs - this.lastMenuDrawMs >= 90) {
      this.redrawMenuBoard(frame.nowMs);
    }

    // Gentle rising feathered steam wisps above freshly served meal tray
    if (this.trayHandle && this.trayHandle.steamPuffs.length > 0) {
      const t = frame.nowMs * 0.001;
      for (const puff of this.trayHandle.steamPuffs) {
        const cyc = (t * puff.speed + puff.phase) % 1;
        puff.mesh.position.set(
          puff.baseLocal.x + Math.sin(t * 1.9 + puff.phase * 6.2) * puff.swayAmp,
          puff.baseLocal.y + cyc * puff.riseHeight,
          puff.baseLocal.z + Math.cos(t * 1.5 + puff.phase * 4.4) * (puff.swayAmp * 0.7),
        );
        const s = 0.62 + cyc * 0.85;
        puff.mesh.scaling.set(s, s, s);
        puff.mesh.visibility = Math.sin(cyc * Math.PI) * 0.95;
      }
    }
  }

  // ---------------- Public UI Actions ----------------

  openPanel(): void {
    if (!this.inCanteen || !this.services) return;
    this.panelOpen = true;
    this.services.controller.exitPointerLock();
    this.services.controller.setPaused(true);

    this.keyCapture?.dispose();
    this.keyCapture = this.services.captureKeys({
      id: "free/canteen/order",
      onKeyDown: () => true,
      onEscape: () => this.closePanel(),
    });
    this.emitChange();
  }

  closePanel(): void {
    this.keyCapture?.dispose();
    this.keyCapture = null;
    if (this.panelOpen) {
      this.panelOpen = false;
      this.services?.controller.setPaused(false);
    }
    this.emitChange();
  }

  toggleDish(id: string): void {
    if (this.selectedIds.includes(id)) {
      this.selectedIds = this.selectedIds.filter((x) => x !== id);
    } else if (this.selectedIds.length < 4) {
      this.selectedIds = [...this.selectedIds, id];
    }
    this.redrawMenuBoard();
    this.emitChange();
  }

  pickRandom(): void {
    this.selectedIds = pickRandomCombo();
    this.redrawMenuBoard();
    this.emitChange();
  }

  serveTray(): void {
    if (!this.inCanteen || !this.services) return;
    const dishes = this.getSelectedDishes();
    if (dishes.length === 0) {
      this.pickRandom();
    }
    const finalDishes = this.getSelectedDishes();
    const total = finalDishes.reduce((s, d) => s + d.price, 0);
    this.servedCount += 1;
    this.tastedIds = recordTastedDishes(
      this.services.memory,
      finalDishes.map((d) => d.id),
    );
    this.lastOrderTitle = finalDishes.map((d) => d.name).join(" + ");

    this.spawnMealTray(finalDishes);
    this.redrawMenuBoard();
    this.playAuntieVoice();
    this.closePanel();

    this.services.hud.showStatusToast(
      `出餐成功 · ¥${total.toFixed(1)}`,
      this.lastOrderTitle,
      `热腾腾的餐盘已端上身旁餐桌 · 美食图鉴 ${this.tastedIds.length}/${CANTEEN_DISHES.length}`,
    );
    this.emitChange();
  }

  sitAndEat(): void {
    if (!this.inCanteen || !this.services) return;
    if (this.servedCount === 0) {
      this.serveTray();
    } else {
      this.closePanel();
    }
    const feetBab = blenderToBabylon(DINING_SEAT_B);
    const eyeBab = new Vector3(feetBab.x, feetBab.y + 1.26, feetBab.z);
    const targetBab = blenderToBabylon([TRAY_TABLE_B[0], TRAY_TABLE_B[1], TRAY_TABLE_B[2] + 0.08]);
    const { yaw, pitch } = yawPitchFromDirection(targetBab.subtract(eyeBab));
    const ctrl = this.services.controller as GlideCapableController;
    if (typeof ctrl.glideToFeet === "function") {
      ctrl.glideToFeet(feetBab, yaw, pitch, { durationMs: 420, seatedEyeHeight: 1.26 });
    } else {
      this.services.controller.teleportFeet(feetBab, yaw, pitch);
    }
  }

  // ---------------- Internals ----------------

  private enterCanteen(): void {
    this.inCanteen = true;
    this.redrawMenuBoard();
    this.emitChange();
  }

  private getSelectedDishes(): CanteenDish[] {
    return this.selectedIds
      .map((id) => CANTEEN_DISHES.find((d) => d.id === id))
      .filter((d): d is CanteenDish => Boolean(d));
  }

  private redrawMenuBoard(nowMs: number = performance.now()): void {
    if (!this.services || !this.inCanteen) return;
    this.lastMenuDrawMs = nowMs;
    const dishes = this.getSelectedDishes();
    const totalPrice = dishes.reduce((s, d) => s + d.price, 0);

    const handle = this.services.screenBus.overrideMaterial(
      MENU_BOARD_MAT,
      1800,
      128,
      (ctx, w, h) => {
        drawCanteenMenuBoard(ctx, w, h, {
          selectedNames: dishes.map((d) => d.name),
          totalPrice,
          servedCount: this.servedCount,
          lastOrderTitle: this.lastOrderTitle,
          nowMs,
        });
      },
      1.05,
    );
    if (handle) {
      this.menuOverride = handle;
      this.menuUpdates++;
    }
  }

  /** V3 brushed 304 stainless steel 5-compartment meal tray + porcelain bowls + Hunan dishes + steam wisps. */
  private spawnMealTray(dishes: readonly CanteenDish[]): void {
    this.clearTrayVisuals();
    if (!this.services) return;
    const scope = createScope("free/canteen/tray");
    this.trayScope = scope;
    this.trayHandle = buildCanteenMealTray(
      this.services.scene,
      scope,
      dishes,
      blenderToBabylon(TRAY_TABLE_B),
    );
  }

  private clearTrayVisuals(): void {
    this.trayHandle = null;
    this.trayScope?.dispose();
    this.trayScope = null;
  }

  private playAuntieVoice(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});

    const playBuf = (buf: AudioBuffer) => {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      const g = ctx.createGain();
      g.gain.value = 0.82;
      src.connect(g);
      g.connect(ctx.destination);
      src.start();
    };

    if (this.auntieVoiceBuf) {
      playBuf(this.auntieVoiceBuf);
      return;
    }
    void fetch(AUNTIE_VOICE_URL)
      .then((r) => (r.ok ? r.arrayBuffer() : null))
      .then((arr) => (arr ? ctx.decodeAudioData(arr) : null))
      .then((decoded) => {
        if (decoded) {
          this.auntieVoiceBuf = decoded;
          this.voiceLoaded = true;
          playBuf(decoded);
        }
      })
      .catch(() => {});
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
        menuUpdates: this.menuUpdates,
        voiceLoaded: this.voiceLoaded,
        hasTrayMesh: this.trayScope !== null,
        trayTriangles: this.trayHandle?.triangleCount ?? 0,
      }),
      openPanel: () => this.openPanel(),
      closePanel: () => this.closePanel(),
      pickRandom: () => this.pickRandom(),
      serveTray: () => this.serveTray(),
      sitAndEat: () => this.sitAndEat(),
    };
  }
}
