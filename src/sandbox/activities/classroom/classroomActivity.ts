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
import {
  createClassroomAtmosphere,
  type ClassroomAtmosphere,
} from "./classroomAtmosphere";
import { drawClassroomSmartboard, type ChalkStroke } from "./smartboardRenderer";

type GlideCapableController = FpsController & {
  glideToFeet?: (
    feet: Vector3,
    yaw?: number,
    pitch?: number,
    opts?: { durationMs?: number; seatedEyeHeight?: number },
  ) => void;
};

export interface ClassroomUiState {
  readonly inClassroom: boolean;
  readonly panelOpen: boolean;
  readonly seatedDesk: boolean;
  readonly nearPodium: boolean;
  readonly pomoRunning: boolean;
  readonly pomoLabel: string;
  readonly pomoMinutes: number;
  readonly rainOn: boolean;
  readonly blackboardNote: string;
  readonly strokeCount: number;
}

const SMARTBOARD_MAT = "mat_classroom_smartboard";
const PODIUM_POS_B: Vec3Tuple = [559.5, 263.8, 0.0];
const WINDOW_DESK_SEAT_B: Vec3Tuple = [557.55, 260.2, 0.0];
const SMARTBOARD_LOOK_B: Vec3Tuple = [560.0, 265.34, 1.85];

const NOTE_MEMORY_KEY = "classroom.note";
const STROKES_MEMORY_KEY = "classroom.strokes";
const DONE_VOICE_URL = "./audio/classroom/bell_done.mp3";
const MAX_STROKES = 40;

function formatClock(): string {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function formatTimer(sec: number): string {
  const s = Math.max(0, Math.ceil(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function sanitizeStrokes(raw: unknown): ChalkStroke[] {
  if (!Array.isArray(raw)) return [];
  const list: ChalkStroke[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const o = item as Record<string, unknown>;
    if (typeof o.color !== "string" || !Array.isArray(o.points)) continue;
    const pts: Array<[number, number]> = [];
    for (const pt of o.points) {
      if (
        Array.isArray(pt) &&
        pt.length >= 2 &&
        typeof pt[0] === "number" &&
        typeof pt[1] === "number" &&
        Number.isFinite(pt[0]) &&
        Number.isFinite(pt[1])
      ) {
        pts.push([Math.max(0, Math.min(1, pt[0])), Math.max(0, Math.min(1, pt[1]))]);
      }
    }
    if (pts.length >= 2) {
      list.push({ color: o.color, points: pts });
    }
  }
  return list.slice(-MAX_STROKES);
}

export class ClassroomActivity implements FreeActivityPlugin {
  readonly id = "free/classroom" as const;
  readonly label = "麓学楼智慧黑板与自习";
  readonly zones = ["classroom"] as const;

  private services: CampusServices | null = null;
  private roomScope: ResourceScope | null = null;
  private atmosphere: ClassroomAtmosphere | null = null;
  private keyCapture: Disposable | null = null;
  private boardOverride: Disposable | null = null;
  private boardUpdates = 0;
  private lastBoardDrawMs = 0;

  // Rain white-noise graph (lazy & cleanly torn down on exit)
  private rainSrc: AudioBufferSourceNode | null = null;
  private rainGain: GainNode | null = null;
  private doneVoiceBuf: AudioBuffer | null = null;

  private inClassroom = false;
  private panelOpen = false;
  private seatedDesk = false;
  private nearPodium = false;

  private pomoMinutes = 25;
  private pomoRemainingSec = 25 * 60;
  private pomoRunning = false;
  private rainOn = false;
  private blackboardNote = "专注当下，梅溪湖晚风在窗外等你。";
  private strokes: ChalkStroke[] = [];

  private readonly listeners = new Set<() => void>();
  private cachedUiState: ClassroomUiState | null = null;
  private lastUiTickMs = 0;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    const savedNote = services.memory.get<string>(NOTE_MEMORY_KEY, "");
    if (typeof savedNote === "string" && savedNote.trim()) {
      this.blackboardNote = savedNote.trim().slice(0, 48);
    }
    this.strokes = sanitizeStrokes(services.memory.get<unknown>(STROKES_MEMORY_KEY, []));

    scope.defer(() => {
      this.closePanel();
      this.stopRainAudio();
      this.disposeRoomAtmosphere();
      this.boardOverride?.dispose();
      this.boardOverride = null;
      this.services = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.classroom = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.classroom;
      });
    }

    if (services.interiors.getActive()?.id === "classroom") {
      this.enterClassroom();
    }
    this.emitChange();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getUiState(): ClassroomUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const state: ClassroomUiState = {
      inClassroom: this.inClassroom,
      panelOpen: this.panelOpen,
      seatedDesk: this.seatedDesk,
      nearPodium: this.nearPodium,
      pomoRunning: this.pomoRunning,
      pomoLabel: formatTimer(this.pomoRemainingSec),
      pomoMinutes: this.pomoMinutes,
      rainOn: this.rainOn,
      blackboardNote: this.blackboardNote,
      strokeCount: this.strokes.length,
    };
    this.cachedUiState = state;
    return state;
  }

  onInteriorEntered(def: InteriorDef, _handle: RoomHandle): void {
    if (def.id !== "classroom") return;
    this.enterClassroom();
  }

  onInteriorExited(def: InteriorDef): void {
    if (def.id !== "classroom") return;
    this.closePanel();
    this.stopRainAudio();
    this.disposeRoomAtmosphere();
    this.rainOn = false;
    this.pomoRunning = false;
    this.inClassroom = false;
    this.seatedDesk = false;
    this.nearPodium = false;
    this.boardOverride?.dispose();
    this.boardOverride = null;
    this.emitChange();
  }

  getPromptText(frame: WorldFrame): string | null {
    if (!this.inClassroom || this.panelOpen || frame.introVisible) return null;
    if (this.nearPodium) {
      return "按 E 打开希沃智慧黑板 · 粉笔涂鸦 / 班级留言 / 番茄自习";
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (!this.inClassroom || frame.introVisible) return false;
    if (event.code === "KeyE" && this.nearPodium && !this.panelOpen) {
      this.openPanel();
      return true;
    }
    return false;
  }

  update(frame: WorldFrame): void {
    if (!this.inClassroom) return;
    const dt = Math.max(0, Math.min(0.1, frame.dt));
    const nowMs = frame.nowMs;

    const dPodium = Math.hypot(
      frame.playerBlender[0] - PODIUM_POS_B[0],
      frame.playerBlender[1] - PODIUM_POS_B[1],
    );
    const nextNear = dPodium <= 2.65;
    if (nextNear !== this.nearPodium) {
      this.nearPodium = nextNear;
      this.emitChange();
    }
    if (this.seatedDesk) {
      const dDesk = Math.hypot(
        frame.playerBlender[0] - WINDOW_DESK_SEAT_B[0],
        frame.playerBlender[1] - WINDOW_DESK_SEAT_B[1],
      );
      if (dDesk > 1.8) {
        this.seatedDesk = false;
        this.emitChange();
      }
    }

    if (this.pomoRunning) {
      this.pomoRemainingSec = Math.max(0, this.pomoRemainingSec - dt);
      if (this.pomoRemainingSec <= 0) {
        this.pomoRunning = false;
        this.playDoneVoice();
        this.services?.hud.showStatusToast(
          "番茄专注完成",
          "自习计时结束 · 起身看看窗外吧",
          "可在黑板控制台重新开启下一轮专注",
        );
        this.redrawBoard(nowMs);
        this.emitChange();
      } else if (nowMs - this.lastUiTickMs >= 500) {
        this.lastUiTickMs = nowMs;
        this.emitChange();
      }
    }

    const interval = this.pomoRunning ? 950 : 5000;
    if (nowMs - this.lastBoardDrawMs >= interval) {
      this.redrawBoard(nowMs);
    }

    this.atmosphere?.update(dt, nowMs, this.rainOn);
  }

  // ---------------- Public UI Actions ----------------

  openPanel(): void {
    if (!this.inClassroom || !this.services) return;
    this.panelOpen = true;
    this.services.controller.exitPointerLock();
    this.services.controller.setPaused(true);

    this.keyCapture?.dispose();
    this.keyCapture = this.services.captureKeys({
      id: "free/classroom/board",
      onKeyDown: (ev) => {
        if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement) {
          return false;
        }
        return true;
      },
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

  sitAtWindowDesk(): void {
    if (!this.inClassroom || !this.services) return;
    this.closePanel();
    const feetBab = blenderToBabylon(WINDOW_DESK_SEAT_B);
    const eyeBab = new Vector3(feetBab.x, feetBab.y + 1.28, feetBab.z);
    const lookBab = blenderToBabylon(SMARTBOARD_LOOK_B);
    const { yaw, pitch } = yawPitchFromDirection(lookBab.subtract(eyeBab));
    const ctrl = this.services.controller as GlideCapableController;
    if (typeof ctrl.glideToFeet === "function") {
      ctrl.glideToFeet(feetBab, yaw, pitch, { durationMs: 440, seatedEyeHeight: 1.28 });
    } else {
      this.services.controller.teleportFeet(feetBab, yaw, pitch);
    }
    this.seatedDesk = true;
    this.services.hud.showStatusToast(
      "窗边自习座位",
      "已落座麓学楼 2F 窗边课桌",
      "可开启窗外细雨与番茄钟 · WASD 随时起身",
    );
    this.emitChange();
  }

  setPomoPreset(minutes: number): void {
    const mins = Math.max(1, Math.min(60, Math.round(minutes)));
    this.pomoMinutes = mins;
    this.pomoRemainingSec = mins * 60;
    this.pomoRunning = false;
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  togglePomo(): void {
    if (this.pomoRemainingSec <= 0) {
      this.pomoRemainingSec = this.pomoMinutes * 60;
    }
    this.pomoRunning = !this.pomoRunning;
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  resetPomo(): void {
    this.pomoRunning = false;
    this.pomoRemainingSec = this.pomoMinutes * 60;
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  toggleRain(): void {
    this.rainOn = !this.rainOn;
    if (this.rainOn) {
      this.startRainAudio();
    } else {
      this.stopRainAudio();
    }
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  setBlackboardNote(text: string): void {
    const clean = text.trim().slice(0, 48);
    if (!clean) return;
    this.blackboardNote = clean;
    this.services?.memory.set(NOTE_MEMORY_KEY, clean);
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  addStroke(color: string, points: readonly (readonly [number, number])[]): void {
    if (points.length < 2) return;
    const cleanPts = points
      .filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y))
      .map(([x, y]) => [Math.max(0, Math.min(1, x)), Math.max(0, Math.min(1, y))] as const);
    if (cleanPts.length < 2) return;
    this.strokes = [...this.strokes, { color, points: cleanPts }].slice(-MAX_STROKES);
    this.services?.memory.set(STROKES_MEMORY_KEY, this.strokes);
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  clearStrokes(): void {
    this.strokes = [];
    this.services?.memory.set(STROKES_MEMORY_KEY, []);
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  // ---------------- Internals ----------------

  private enterClassroom(): void {
    this.inClassroom = true;
    this.seatedDesk = false;
    this.disposeRoomAtmosphere();
    if (this.services) {
      const scope = createScope("free/classroom/room");
      this.roomScope = scope;
      this.atmosphere = createClassroomAtmosphere(this.services.scene, scope);
    }
    this.redrawBoard(performance.now());
    this.emitChange();
  }

  private disposeRoomAtmosphere(): void {
    this.roomScope?.dispose();
    this.roomScope = null;
    this.atmosphere = null;
  }

  private redrawBoard(nowMs: number): void {
    if (!this.services || !this.inClassroom) return;
    this.lastBoardDrawMs = nowMs;
    const totalSec = Math.max(1, this.pomoMinutes * 60);
    const pomoProgress = Math.max(0, Math.min(1, 1 - this.pomoRemainingSec / totalSec));

    const handle = this.services.screenBus.overrideMaterial(
      SMARTBOARD_MAT,
      1536,
      384,
      (ctx, w, h) => {
        drawClassroomSmartboard(ctx, w, h, {
          nowMs,
          clockText: formatClock(),
          pomoRunning: this.pomoRunning,
          pomoLabel: formatTimer(this.pomoRemainingSec),
          pomoProgress,
          rainOn: this.rainOn,
          blackboardNote: this.blackboardNote,
          strokes: this.strokes,
        });
      },
      1.0,
    );
    if (handle) {
      this.boardOverride = handle;
      this.boardUpdates++;
    }
  }

  private startRainAudio(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    this.stopRainAudio();

    const len = ctx.sampleRate * 3;
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    let lp = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      lp = lp * 0.72 + w * 0.28;
      data[i] = lp * 0.55;
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;

    const bp = ctx.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.value = 1150;
    bp.Q.value = 0.55;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, ctx.currentTime);
    gain.gain.linearRampToValueAtTime(0.095, ctx.currentTime + 0.6);

    src.connect(bp);
    bp.connect(gain);
    gain.connect(ctx.destination);
    src.start();
    this.rainSrc = src;
    this.rainGain = gain;
  }

  private stopRainAudio(): void {
    try {
      this.rainSrc?.stop();
      this.rainSrc?.disconnect();
      this.rainGain?.disconnect();
    } catch {
      // ignore
    }
    this.rainSrc = null;
    this.rainGain = null;
  }

  private playDoneVoice(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});

    const playBuf = (buf: AudioBuffer) => {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      const g = ctx.createGain();
      g.gain.value = 0.78;
      src.connect(g);
      g.connect(ctx.destination);
      src.start();
    };

    if (this.doneVoiceBuf) {
      playBuf(this.doneVoiceBuf);
      return;
    }
    void fetch(DONE_VOICE_URL)
      .then((r) => (r.ok ? r.arrayBuffer() : null))
      .then((arr) => (arr ? ctx.decodeAudioData(arr) : null))
      .then((decoded) => {
        if (decoded) {
          this.doneVoiceBuf = decoded;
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
        boardUpdates: this.boardUpdates,
      }),
      openPanel: () => this.openPanel(),
      closePanel: () => this.closePanel(),
      sitAtWindowDesk: () => this.sitAtWindowDesk(),
      togglePomo: () => this.togglePomo(),
      toggleRain: () => this.toggleRain(),
      setBlackboardNote: (t: string) => this.setBlackboardNote(t),
      addStroke: (color: string, pts: Array<[number, number]>) => this.addStroke(color, pts),
      clearStrokes: () => this.clearStrokes(),
    };
  }
}
