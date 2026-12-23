import {
  Color3,
  Mesh,
  MeshBuilder,
  StandardMaterial,
  TransformNode,
  Vector3,
} from "@babylonjs/core";
import type {
  CampusServices,
  Disposable,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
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
const COUNTER_LINE_X = 357.8; // West stainless serving counter sits at x=353.9
const TRAY_TABLE_B: Vec3Tuple = [362.88, 257.05, 0.77]; // Open west half of table (clear of napkin box at 363.8, 257.2)
const DINING_SEAT_B: Vec3Tuple = [362.88, 256.20, 0.0];
const AUNTIE_VOICE_URL = "./audio/canteen/auntie_serve.mp3";

interface SteamPuff {
  mesh: Mesh;
  baseBab: Vector3;
  phase: number;
}

export class CanteenActivity implements FreeActivityPlugin {
  readonly id = "free/canteen" as const;
  readonly label = "一楼食堂打饭窗口";
  readonly zones = ["canteen"] as const;

  private services: CampusServices | null = null;
  private keyCapture: Disposable | null = null;
  private menuOverride: Disposable | null = null;
  private trayScope: ResourceScope | null = null;
  private steamPuffs: SteamPuff[] = [];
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
    const nextNear = frame.playerBlender[0] <= COUNTER_LINE_X;
    if (nextNear !== this.nearCounter) {
      this.nearCounter = nextNear;
      this.emitChange();
    }

    // Smooth ~11 Hz scrolling LED ticker along bottom of the 6-window canteen menu board
    if (frame.nowMs - this.lastMenuDrawMs >= 90) {
      this.redrawMenuBoard(frame.nowMs);
    }

    // Gentle rising warm steam puffs above freshly served meal tray
    if (this.steamPuffs.length > 0) {
      const t = frame.nowMs * 0.001;
      for (const puff of this.steamPuffs) {
        const cyc = (t * 0.65 + puff.phase) % 1;
        puff.mesh.position.set(
          puff.baseBab.x + Math.sin(t * 2.1 + puff.phase * 6) * 0.03,
          puff.baseBab.y + cyc * 0.32,
          puff.baseBab.z + Math.cos(t * 1.7 + puff.phase * 4) * 0.02,
        );
        const s = 0.65 + cyc * 0.9;
        puff.mesh.scaling.set(s, s, s);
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
    this.services.controller.teleportFeet(feetBab, yaw, pitch);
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

  /** Zero-texture 3D stainless divided meal tray + colorful dishes + warm rising steam (~130 tris). */
  private spawnMealTray(dishes: readonly CanteenDish[]): void {
    this.clearTrayVisuals();
    if (!this.services) return;
    const { scene } = this.services;
    const scope = createScope("free/canteen/tray");
    this.trayScope = scope;

    const root = new TransformNode("V3_CANTEEN_TRAY_ROOT", scene);
    root.position.copyFrom(blenderToBabylon(TRAY_TABLE_B));
    scope.own(root);

    const steelMat = new StandardMaterial("V3_CANTEEN_STEEL_MAT", scene);
    steelMat.diffuseColor = new Color3(0.58, 0.62, 0.67);
    steelMat.specularColor = new Color3(0.7, 0.72, 0.76);
    scope.own(steelMat);

    const rimMat = new StandardMaterial("V3_CANTEEN_RIM_MAT", scene);
    rimMat.diffuseColor = new Color3(0.32, 0.36, 0.41);
    scope.own(rimMat);

    // Outer metallic tray bezel + recessed stainless body
    const rim = MeshBuilder.CreateBox(
      "V3_CANTEEN_TRAY_RIM",
      { width: 0.46, height: 0.016, depth: 0.34 },
      scene,
    );
    rim.parent = root;
    rim.position.y = 0.008;
    rim.material = rimMat;
    rim.isPickable = false;
    scope.own(rim);

    const tray = MeshBuilder.CreateBox(
      "V3_CANTEEN_TRAY",
      { width: 0.43, height: 0.022, depth: 0.31 },
      scene,
    );
    tray.parent = root;
    tray.position.y = 0.013;
    tray.material = steelMat;
    tray.isPickable = false;
    scope.own(tray);

    // Pair of warm bamboo chopsticks resting beside tray
    const woodMat = new StandardMaterial("V3_CANTEEN_WOOD_MAT", scene);
    woodMat.diffuseColor = new Color3(0.68, 0.48, 0.25);
    scope.own(woodMat);
    for (const offsetZ of [-0.012, 0.012]) {
      const stick = MeshBuilder.CreateCylinder(
        `V3_CANTEEN_STICK_${offsetZ > 0 ? "1" : "0"}`,
        { diameter: 0.008, height: 0.23, tessellation: 6 },
        scene,
      );
      stick.rotation.z = Math.PI * 0.5;
      stick.position.set(0.06, 0.028, 0.12 + offsetZ);
      stick.parent = root;
      stick.material = woodMat;
      stick.isPickable = false;
      scope.own(stick);
    }

    // Steaming white rice mound in lower-left compartment
    const riceMat = new StandardMaterial("V3_CANTEEN_RICE_MAT", scene);
    riceMat.diffuseColor = new Color3(0.96, 0.95, 0.91);
    scope.own(riceMat);
    const rice = MeshBuilder.CreateSphere(
      "V3_CANTEEN_RICE",
      { diameterX: 0.14, diameterY: 0.06, diameterZ: 0.11, segments: 8 },
      scene,
    );
    rice.parent = root;
    rice.position.set(-0.11, 0.036, 0.06);
    rice.material = riceMat;
    rice.isPickable = false;
    scope.own(rice);

    const slotOffsets: Array<[number, number]> = [
      [-0.12, -0.07],
      [0.0, -0.07],
      [0.12, -0.07],
      [0.11, 0.06],
    ];
    dishes.slice(0, 4).forEach((dish, idx) => {
      const [ox, oz] = slotOffsets[idx];
      const mat = new StandardMaterial(`V3_CANTEEN_DISH_MAT_${idx}`, scene);
      mat.diffuseColor = Color3.FromHexString(dish.colorHex);
      mat.emissiveColor = mat.diffuseColor.scale(0.14);
      scope.own(mat);

      const isSoup = dish.category === "汤饮";
      const mesh = isSoup
        ? MeshBuilder.CreateCylinder(
            `V3_CANTEEN_DISH_${idx}`,
            { diameterTop: 0.11, diameterBottom: 0.08, height: 0.055, tessellation: 12 },
            scene,
          )
        : MeshBuilder.CreateSphere(
            `V3_CANTEEN_DISH_${idx}`,
            { diameterX: 0.105, diameterY: 0.044, diameterZ: 0.095, segments: 8 },
            scene,
          );
      mesh.parent = root;
      mesh.position.set(ox, isSoup ? 0.045 : 0.032, oz);
      mesh.material = mat;
      mesh.isPickable = false;
      scope.own(mesh);
    });

    // 4 gentle translucent steam puffs
    const steamMat = new StandardMaterial("V3_CANTEEN_STEAM_MAT", scene);
    steamMat.disableLighting = true;
    steamMat.emissiveColor = new Color3(0.98, 0.96, 0.92);
    steamMat.alpha = 0.24;
    scope.own(steamMat);
    const baseBab = blenderToBabylon([TRAY_TABLE_B[0], TRAY_TABLE_B[1], TRAY_TABLE_B[2] + 0.08]);
    for (let i = 0; i < 4; i++) {
      const sp = MeshBuilder.CreateSphere(`V3_CANTEEN_STEAM_${i}`, { diameter: 0.055, segments: 6 }, scene);
      sp.material = steamMat;
      sp.isPickable = false;
      sp.position.copyFrom(baseBab);
      scope.own(sp);
      this.steamPuffs.push({ mesh: sp, baseBab: baseBab.clone(), phase: i * 0.25 });
    }
  }

  private clearTrayVisuals(): void {
    this.steamPuffs.length = 0;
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
      }),
      openPanel: () => this.openPanel(),
      closePanel: () => this.closePanel(),
      pickRandom: () => this.pickRandom(),
      serveTray: () => this.serveTray(),
      sitAndEat: () => this.sitAndEat(),
    };
  }
}
