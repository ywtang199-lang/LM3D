import {
  Color3,
  Engine,
  Mesh,
  MeshBuilder,
  StandardMaterial,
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
import { drawAuditoriumLed } from "./ledRenderer";
import { PianoSynth } from "./pianoSynth";
import {
  BUILTIN_PIANO_SONGS,
  PIANO_KEY_BINDINGS,
  deletePianoRecording,
  loadPianoRecordings,
  midiToJianpu,
  midiToNoteName,
  savePianoRecording,
  type PianoRecording,
  type PianoSong,
  type RecordedNote,
} from "./songs";

export type PianoPlayMode = "idle" | "auto" | "manual";

export interface PianoTrackSummary {
  readonly id: string;
  readonly title: string;
  readonly subtitle: string;
  readonly isRecording: boolean;
  readonly noteCount: number;
}

export interface PianoUiState {
  readonly inAuditorium: boolean;
  readonly panelOpen: boolean;
  readonly mode: PianoPlayMode;
  readonly playing: boolean;
  readonly recording: boolean;
  readonly seatedRow5: boolean;
  readonly nearPiano: boolean;
  readonly nearRow5: boolean;
  readonly selectedTrackId: string;
  readonly activeTrackTitle: string;
  readonly activeTrackSubtitle: string;
  readonly progress: number;
  readonly octaveShift: number;
  readonly lastNoteLabel: string;
  readonly activeMidis: readonly number[];
  readonly nextHintMidis: readonly number[];
  readonly tracks: readonly PianoTrackSummary[];
  readonly recordings: readonly PianoRecording[];
  readonly exteriorBleedActive: boolean;
  readonly exteriorBleedDist: number;
}

interface CompiledNote {
  readonly timeSec: number;
  readonly durSec: number;
  readonly midi: number;
  readonly vel: number;
}

interface CompiledTrack {
  readonly id: string;
  readonly title: string;
  readonly subtitle: string;
  readonly durationSec: number;
  readonly notes: readonly CompiledNote[];
}

interface KeyGeometry {
  readonly midi: number;
  readonly isBlack: boolean;
  readonly posBab: Vector3;
  readonly scale: Vector3;
}

// Millimeter-accurate anchors from docs/V3_ANCHOR_SURVEY.json & blender/generators/prop_masters.py
const PIANO_ORIGIN_B: Vec3Tuple = [304.8, 268.0, 0.92];
const PIANO_BENCH_APPROACH_B: Vec3Tuple = [304.8, 266.72, 0.92];
const PIANO_LOOK_TARGET_B: Vec3Tuple = [304.8, 268.3, 2.02];
const ROW5_SEAT_B: Vec3Tuple = [311.15, 256.12, 1.36];
const ROW5_LOOK_TARGET_B: Vec3Tuple = [307.6, 268.4, 2.5];
const AUDITORIUM_EXTERIOR_WALL_B: Vec3Tuple = [78.5, 19.0, 2.5];

const PIANO_TRIGGER_RADIUS = 2.6;
const ROW5_TRIGGER_RADIUS = 1.65; // Strictly < 2.59 m distance from auditorium enterPos [310, 253.8]
const LED_MATERIAL_NAME = "mat_int_aud_led";
const MAX_RECORD_NOTES = 240;
const MAX_RECORD_MS = 90_000;

const BLACK_PITCH_CLASSES = new Set([1, 3, 6, 8, 10]);

function buildKeyGeometries(): KeyGeometry[] {
  const whites: number[] = [];
  for (let m = 21; m <= 108; m++) {
    if (!BLACK_PITCH_CLASSES.has(m % 12)) whites.push(m);
  }
  const xLeft = -0.62;
  const xRight = 0.62;
  const kw = (xRight - xLeft) / 52;
  const [ox, oy, oz] = PIANO_ORIGIN_B;

  const list: KeyGeometry[] = [];
  for (let m = 21; m <= 108; m++) {
    const isBlack = BLACK_PITCH_CLASSES.has(m % 12);
    if (!isBlack) {
      const wi = whites.indexOf(m);
      const cx = xLeft + (wi + 0.5) * kw;
      const posBab = blenderToBabylon([ox + cx, oy - 0.205, oz + 0.766]);
      list.push({
        midi: m,
        isBlack: false,
        posBab,
        scale: new Vector3(kw - 0.0022, 0.008, 0.172),
      });
    } else {
      const wi = whites.indexOf(m - 1);
      const bx = xLeft + (wi + 1) * kw;
      const posBab = blenderToBabylon([ox + bx, oy - 0.178, oz + 0.785]);
      list.push({
        midi: m,
        isBlack: true,
        posBab,
        scale: new Vector3(0.014, 0.008, 0.102),
      });
    }
  }
  return list;
}

const KEY_GEOMETRIES = buildKeyGeometries();
const CODE_TO_BINDING = new Map(PIANO_KEY_BINDINGS.map((b) => [b.code, b]));

function compileSong(song: PianoSong): CompiledTrack {
  const secPerBeat = 60 / Math.max(40, song.bpm);
  const notes: CompiledNote[] = song.notes
    .map((n) => ({
      timeSec: n.beat * secPerBeat,
      durSec: Math.max(0.12, n.dur * secPerBeat),
      midi: n.midi,
      vel: n.vel ?? 0.76,
    }))
    .sort((a, b) => a.timeSec - b.timeSec);
  const durationSec = Math.max(2.0, song.lengthBeats * secPerBeat);
  return {
    id: song.id,
    title: song.title,
    subtitle: song.subtitle,
    durationSec,
    notes,
  };
}

function compileRecording(rec: PianoRecording): CompiledTrack {
  const notes: CompiledNote[] = rec.notes
    .map((n) => ({
      timeSec: Math.max(0, n.timeMs / 1000),
      durSec: Math.max(0.14, n.durMs / 1000),
      midi: n.midi,
      vel: n.vel,
    }))
    .sort((a, b) => a.timeSec - b.timeSec);
  const lastEnd = notes.reduce((mx, n) => Math.max(mx, n.timeSec + n.durSec), 1.5);
  return {
    id: rec.id,
    title: rec.title,
    subtitle: `自录琴声 · ${notes.length} 音符`,
    durationSec: Math.max(1.8, Math.max(rec.durationMs / 1000, lastEnd) + 0.6),
    notes,
  };
}

export class AuditoriumPianoActivity implements FreeActivityPlugin {
  readonly id = "free/piano" as const;
  readonly label = "报告厅黑钢琴";
  readonly zones = ["auditorium", "exterior"] as const;

  private services: CampusServices | null = null;
  private synth: PianoSynth | null = null;
  private roomScope: ResourceScope | null = null;
  private keyCaptureHandle: Disposable | null = null;

  // 3D room visuals (owned by roomScope, zero leak on interior exit)
  private keyOverlayMesh: Mesh | null = null;
  private keyMatrixBuf = new Float32Array(88 * 16);
  private keyColorBuf = new Float32Array(88 * 4);
  private spotConeMat: StandardMaterial | null = null;
  private spotPoolMat: StandardMaterial | null = null;
  private ledOverride: Disposable | null = null;
  private ledUpdates = 0;
  private lastLedDrawAt = 0;

  // Active state
  private inAuditorium = false;
  private panelOpen = false;
  private mode: PianoPlayMode = "idle";
  private playing = false;
  private seatedRow5 = false;
  private nearPiano = false;
  private nearRow5 = false;
  private octaveShift = 0;
  private lastNoteLabel = "";
  private exteriorBleedDist = 999;

  // Songs & recordings
  private readonly compiledBuiltin = new Map<string, CompiledTrack>(
    BUILTIN_PIANO_SONGS.map((s) => [s.id, compileSong(s)]),
  );
  private recordings: PianoRecording[] = [];
  private selectedTrackId: string = BUILTIN_PIANO_SONGS[0]?.id ?? "twinkle";
  private activeTrack: CompiledTrack | null = null;
  private playheadSec = 0;
  private nextNoteIndex = 0;

  // Recording state
  private recording = false;
  private recordStartMs = 0;
  private recordedNotes: RecordedNote[] = [];
  private openRecordNotes = new Map<number, { startMs: number; vel: number }>();

  // Key highlight lifetimes (midi -> expire time in performance.now ms)
  private readonly keyExpireMs = new Map<number, number>();
  private readonly manualHeldMidis = new Set<number>();
  private readonly listeners = new Set<() => void>();
  private cachedUiState: PianoUiState | null = null;
  private lastUiNotifyMs = 0;

  // Saved pose before sitting at piano bench
  private savedPose: { feet: Vector3; yaw: number; pitch: number } | null = null;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    this.recordings = loadPianoRecordings(services.memory);
    this.activeTrack = this.resolveTrack(this.selectedTrackId);

    const synth = new PianoSynth(
      () => services.getAudioContext(),
      () => services.isAudioMuted(),
    );
    this.synth = synth;
    scope.own(synth);

    scope.defer(() => {
      this.closeManual(false);
      this.teardownAuditoriumVisuals();
      this.services = null;
      this.synth = null;
      this.listeners.clear();
    });

    // Attach lightweight debug extension without touching V2 debug signatures
    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.piano = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.piano;
      });
    }

    // If mounted while already inside auditorium
    const activeInt = services.interiors.getActive();
    if (activeInt?.id === "auditorium") {
      this.setupAuditoriumVisuals();
    }
    this.emitChange();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getUiState(): PianoUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const track = this.activeTrack ?? this.resolveTrack(this.selectedTrackId);
    const progress =
      track && track.durationSec > 0 ? Math.max(0, Math.min(1, this.playheadSec / track.durationSec)) : 0;
    const tracks: PianoTrackSummary[] = [
      ...BUILTIN_PIANO_SONGS.map((s) => ({
        id: s.id,
        title: s.title,
        subtitle: s.subtitle,
        isRecording: false,
        noteCount: s.notes.length,
      })),
      ...this.recordings.map((r) => ({
        id: r.id,
        title: r.title,
        subtitle: `自录 · ${r.notes.length} 音符`,
        isRecording: true,
        noteCount: r.notes.length,
      })),
    ];

    // Upcoming melody hint notes for manual guide
    const nextHintMidis: number[] = [];
    if (track && this.mode === "manual") {
      const baseIdx = Math.min(this.nextNoteIndex, Math.max(0, track.notes.length - 1));
      for (let i = baseIdx; i < Math.min(track.notes.length, baseIdx + 4); i++) {
        const m = track.notes[i].midi;
        if (!nextHintMidis.includes(m)) nextHintMidis.push(m);
      }
    }

    const activeMidis = [...new Set([...this.keyExpireMs.keys(), ...this.manualHeldMidis])];
    const state: PianoUiState = {
      inAuditorium: this.inAuditorium,
      panelOpen: this.panelOpen,
      mode: this.mode,
      playing: this.playing,
      recording: this.recording,
      seatedRow5: this.seatedRow5,
      nearPiano: this.nearPiano,
      nearRow5: this.nearRow5,
      selectedTrackId: this.selectedTrackId,
      activeTrackTitle: track?.title ?? "报告厅音乐会",
      activeTrackSubtitle: track?.subtitle ?? "黑钢琴演奏",
      progress,
      octaveShift: this.octaveShift,
      lastNoteLabel: this.lastNoteLabel,
      activeMidis,
      nextHintMidis,
      tracks,
      recordings: this.recordings,
      exteriorBleedActive: !this.inAuditorium && this.playing && this.mode === "auto",
      exteriorBleedDist: this.exteriorBleedDist,
    };
    this.cachedUiState = state;
    return state;
  }

  onInteriorEntered(def: InteriorDef, _handle: RoomHandle): void {
    if (def.id !== "auditorium") return;
    this.inAuditorium = true;
    this.seatedRow5 = false;
    this.synth?.setAcousticSpace("interior", 0);
    this.setupAuditoriumVisuals();
    this.emitChange();
  }

  onInteriorExited(def: InteriorDef): void {
    if (def.id !== "auditorium") return;
    this.closeManual(false);
    this.inAuditorium = false;
    this.panelOpen = false;
    this.seatedRow5 = false;
    this.nearPiano = false;
    this.nearRow5 = false;
    this.teardownAuditoriumVisuals();

    // If auto-play was running, seamlessly continue with 600 Hz wall-muffled bleed outside!
    if (this.mode === "auto" && this.playing) {
      const pos = this.services?.controller.getPlayerBlenderPos() ?? AUDITORIUM_EXTERIOR_WALL_B;
      const dist = Math.hypot(
        pos[0] - AUDITORIUM_EXTERIOR_WALL_B[0],
        pos[1] - AUDITORIUM_EXTERIOR_WALL_B[1],
      );
      this.exteriorBleedDist = dist;
      this.synth?.setAcousticSpace("exterior", dist);
    } else {
      this.synth?.stopAll();
    }
    this.emitChange();
  }

  getPromptText(frame: WorldFrame): string | null {
    if (!this.inAuditorium || this.panelOpen) return null;
    if (this.nearPiano) {
      return "按 E 坐上琴凳 · 弹奏报告厅黑钢琴（支持自动演奏 / 键盘弹奏）";
    }
    if (this.nearRow5 && !this.seatedRow5) {
      return this.playing
        ? "按 E 落座第 5 排观众席 · 静听舞台演奏"
        : "按 E 落座第 5 排 · 面向舞台黑钢琴";
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (!this.inAuditorium || frame.introVisible) return false;
    if (event.code === "KeyE" && !this.panelOpen) {
      if (this.nearPiano) {
        this.openPanel("manual");
        return true;
      }
      if (this.nearRow5) {
        this.sitInRow5();
        return true;
      }
    }
    return false;
  }

  update(frame: WorldFrame): void {
    const dt = Math.max(0, Math.min(0.1, frame.dt));
    const nowMs = frame.nowMs;

    // 1. Proximity detection inside auditorium OR exterior bleed attenuation outside
    if (this.inAuditorium) {
      const [px, py] = frame.playerBlender;
      const dPiano = Math.hypot(px - PIANO_BENCH_APPROACH_B[0], py - PIANO_BENCH_APPROACH_B[1]);
      const dRow5 = Math.hypot(px - ROW5_SEAT_B[0], py - ROW5_SEAT_B[1]);
      const nextNearPiano = dPiano <= PIANO_TRIGGER_RADIUS;
      const nextNearRow5 = !nextNearPiano && dRow5 <= ROW5_TRIGGER_RADIUS;
      if (nextNearPiano !== this.nearPiano || nextNearRow5 !== this.nearRow5) {
        this.nearPiano = nextNearPiano;
        this.nearRow5 = nextNearRow5;
        this.emitChange();
      }
      if (this.seatedRow5 && dRow5 > 2.2) {
        this.seatedRow5 = false;
        this.emitChange();
      }
      this.synth?.setAcousticSpace("interior", 0);
    } else if (this.mode === "auto" && this.playing) {
      const [px, py] = frame.playerBlender;
      const dist = Math.hypot(
        px - AUDITORIUM_EXTERIOR_WALL_B[0],
        py - AUDITORIUM_EXTERIOR_WALL_B[1],
      );
      this.exteriorBleedDist = dist;
      this.synth?.setAcousticSpace("exterior", dist);
    }

    // 2. Auto-play sequencer (runs both inside auditorium and during exterior bleed)
    if (this.mode === "auto" && this.playing && this.activeTrack) {
      this.advanceAutoPlay(dt, nowMs);
    }

    // 3. Recording safety cap
    if (this.recording && nowMs - this.recordStartMs >= MAX_RECORD_MS) {
      this.stopAndSaveRecording();
    }

    // 4. Prune expired key highlight markers
    let keysChanged = false;
    for (const [midi, exp] of this.keyExpireMs.entries()) {
      if (nowMs >= exp && !this.manualHeldMidis.has(midi)) {
        this.keyExpireMs.delete(midi);
        keysChanged = true;
      }
    }

    // 5. Update audio spectrum decay
    this.synth?.update(dt);

    // 6. Update 3D visuals when inside auditorium
    if (this.inAuditorium) {
      this.updateKeyOverlays(nowMs);
      this.updateSpotlight(nowMs);
      const ledInterval = this.playing || this.keyExpireMs.size > 0 || this.manualHeldMidis.size > 0 ? 50 : 250;
      if (nowMs - this.lastLedDrawAt >= ledInterval) {
        this.redrawLed(nowMs);
      }
    }

    // Throttled UI sync during auto-play progress / key releases
    if (keysChanged || (this.panelOpen && this.playing && nowMs - this.lastUiNotifyMs >= 160)) {
      this.lastUiNotifyMs = nowMs;
      this.emitChange();
    }
  }

  // ---------------- Public UI Actions ----------------

  openPanel(preferredMode: "auto" | "manual" = "manual"): void {
    if (!this.inAuditorium || !this.services) return;
    this.synth?.prime();
    this.panelOpen = true;
    this.seatedRow5 = false;

    if (preferredMode === "manual") {
      this.enterManualBenchMode();
    } else {
      this.releaseManualKeyCapture();
      this.mode = "auto";
      this.services.controller.exitPointerLock();
      if (!this.playing) {
        this.startAutoPlay(this.selectedTrackId);
      }
    }
    this.emitChange();
  }

  closeManual(restorePose = true): void {
    if (this.recording) {
      this.stopAndSaveRecording();
    }
    this.releaseAllManualKeys();
    this.releaseManualKeyCapture();
    this.panelOpen = false;
    if (this.mode === "manual") {
      this.mode = this.playing ? "auto" : "idle";
    }
    if (this.services) {
      this.services.controller.setPaused(false);
      if (restorePose && this.savedPose && this.inAuditorium) {
        this.services.controller.teleportFeet(
          this.savedPose.feet,
          this.savedPose.yaw,
          this.savedPose.pitch,
        );
      }
    }
    this.savedPose = null;
    this.emitChange();
  }

  switchPlayMode(target: "auto" | "manual"): void {
    if (!this.inAuditorium) return;
    this.synth?.prime();
    if (target === "manual") {
      this.playing = false;
      this.enterManualBenchMode();
    } else {
      if (this.recording) this.stopAndSaveRecording();
      this.releaseAllManualKeys();
      this.releaseManualKeyCapture();
      this.services?.controller.setPaused(false);
      this.mode = "auto";
      this.startAutoPlay(this.selectedTrackId);
    }
    this.emitChange();
  }

  selectTrack(trackId: string): void {
    const track = this.resolveTrack(trackId);
    if (!track) return;
    this.selectedTrackId = track.id;
    this.activeTrack = track;
    this.playheadSec = 0;
    this.nextNoteIndex = 0;
    if (this.mode === "auto" && this.playing) {
      this.synth?.stopAll();
    }
    this.emitChange();
    if (this.inAuditorium) this.redrawLed(performance.now());
  }

  startAutoPlay(trackId?: string): void {
    this.synth?.prime();
    if (trackId) {
      const track = this.resolveTrack(trackId);
      if (track) {
        this.selectedTrackId = track.id;
        this.activeTrack = track;
      }
    } else if (!this.activeTrack) {
      this.activeTrack = this.resolveTrack(this.selectedTrackId);
    }
    if (this.recording) this.stopAndSaveRecording();
    this.releaseAllManualKeys();
    this.releaseManualKeyCapture();
    this.services?.controller.setPaused(false);
    this.mode = "auto";
    this.playing = true;
    this.playheadSec = 0;
    this.nextNoteIndex = 0;
    this.emitChange();
    if (this.inAuditorium) this.redrawLed(performance.now());
  }

  togglePlayPause(): void {
    this.synth?.prime();
    if (this.mode !== "auto") {
      this.startAutoPlay(this.selectedTrackId);
      return;
    }
    this.playing = !this.playing;
    if (!this.playing) {
      this.synth?.stopAll();
    }
    this.emitChange();
    if (this.inAuditorium) this.redrawLed(performance.now());
  }

  stopPlayback(): void {
    this.playing = false;
    if (this.mode === "auto") this.mode = "idle";
    this.playheadSec = 0;
    this.nextNoteIndex = 0;
    this.synth?.stopAll();
    this.emitChange();
    if (this.inAuditorium) this.redrawLed(performance.now());
  }

  sitInRow5(): void {
    if (!this.inAuditorium || !this.services) return;
    // Close keyboard capture so player can look around from Row 5, while keeping auto-play alive!
    const keepAutoPlaying = this.mode === "auto" && this.playing;
    if (this.panelOpen && this.mode === "manual") {
      this.closeManual(false);
    }
    this.panelOpen = false;
    this.services.controller.setPaused(false);
    const feetBab = blenderToBabylon(ROW5_SEAT_B);
    const eyeBab = new Vector3(feetBab.x, feetBab.y + 1.35, feetBab.z);
    const targetBab = blenderToBabylon(ROW5_LOOK_TARGET_B);
    const { yaw, pitch } = yawPitchFromDirection(targetBab.subtract(eyeBab));
    this.services.controller.teleportFeet(feetBab, yaw, pitch);
    this.seatedRow5 = true;
    if (!keepAutoPlaying && !this.playing) {
      this.startAutoPlay(this.selectedTrackId);
    }
    this.services.hud.showStatusToast(
      "观众席第 5 排",
      `正在聆听《${this.activeTrack?.title ?? "舞台演奏"}》`,
      "WASD 起身漫游 · 走出报告厅后仍可听到隔墙余韵",
    );
    this.emitChange();
  }

  shiftOctave(delta: number): void {
    this.octaveShift = Math.max(-1, Math.min(1, this.octaveShift + delta));
    this.emitChange();
  }

  pressKey(midi: number, velocity = 0.84): void {
    this.synth?.prime();
    const clamped = Math.max(21, Math.min(108, Math.round(midi)));
    const nowMs = performance.now();
    this.manualHeldMidis.add(clamped);
    this.keyExpireMs.set(clamped, nowMs + 320);
    this.lastNoteLabel = `${midiToNoteName(clamped)} · ${midiToJianpu(clamped)}`;
    this.synth?.noteOn(clamped, velocity);

    if (this.recording && this.recordedNotes.length < MAX_RECORD_NOTES) {
      this.openRecordNotes.set(clamped, { startMs: nowMs - this.recordStartMs, vel: velocity });
    }
    this.emitChange();
  }

  releaseKey(midi: number): void {
    const clamped = Math.max(21, Math.min(108, Math.round(midi)));
    if (!this.manualHeldMidis.has(clamped)) return;
    this.manualHeldMidis.delete(clamped);
    this.keyExpireMs.set(clamped, performance.now() + 140);
    this.synth?.noteOff(clamped);

    if (this.recording) {
      const open = this.openRecordNotes.get(clamped);
      if (open) {
        this.openRecordNotes.delete(clamped);
        const durMs = Math.max(120, performance.now() - this.recordStartMs - open.startMs);
        this.recordedNotes.push({
          timeMs: Math.max(0, Math.round(open.startMs)),
          midi: clamped,
          durMs: Math.round(durMs),
          vel: open.vel,
        });
      }
    }
    this.emitChange();
  }

  toggleRecord(): void {
    if (!this.inAuditorium) return;
    if (this.recording) {
      this.stopAndSaveRecording();
      return;
    }
    if (this.mode !== "manual") {
      this.openPanel("manual");
    }
    this.recording = true;
    this.recordStartMs = performance.now();
    this.recordedNotes = [];
    this.openRecordNotes.clear();
    this.services?.hud.showStatusToast(
      "开始录音",
      "正在录制你的钢琴演奏",
      "点击“停止并保存”后可在自动演奏与故事模式中回放",
    );
    this.emitChange();
  }

  deleteRecording(id: string): void {
    if (!this.services) return;
    this.recordings = deletePianoRecording(this.services.memory, id);
    if (this.selectedTrackId === id) {
      this.selectedTrackId = BUILTIN_PIANO_SONGS[0]?.id ?? "twinkle";
      this.activeTrack = this.resolveTrack(this.selectedTrackId);
      if (this.playing) this.stopPlayback();
    }
    this.emitChange();
  }

  // ---------------- Internals ----------------

  private enterManualBenchMode(): void {
    if (!this.services) return;
    this.mode = "manual";
    this.playing = false;
    this.synth?.stopAll();

    if (!this.savedPose) {
      this.savedPose = {
        feet: this.services.controller.getFeetBabylon(),
        yaw: this.services.controller.getYaw(),
        pitch: this.services.controller.getPitch(),
      };
    }

    const benchBab = blenderToBabylon(PIANO_BENCH_APPROACH_B);
    const eyeBab = new Vector3(benchBab.x, benchBab.y + 1.42, benchBab.z);
    const lookBab = blenderToBabylon(PIANO_LOOK_TARGET_B);
    const { yaw, pitch } = yawPitchFromDirection(lookBab.subtract(eyeBab));
    this.services.controller.teleportFeet(benchBab, yaw, pitch);
    this.services.controller.exitPointerLock();
    this.services.controller.setPaused(true);

    this.releaseManualKeyCapture();
    this.keyCaptureHandle = this.services.captureKeys({
      id: "free/piano/manual",
      onKeyDown: (ev) => {
        if (ev.repeat) return true;
        if (ev.code === "BracketLeft") {
          this.shiftOctave(-1);
          return true;
        }
        if (ev.code === "BracketRight") {
          this.shiftOctave(1);
          return true;
        }
        const binding = CODE_TO_BINDING.get(ev.code);
        if (binding) {
          ev.preventDefault();
          this.pressKey(binding.midi + this.octaveShift * 12, 0.85);
          return true;
        }
        // Swallow movement & global shortcuts while seated at keyboard so notes never exit room
        return true;
      },
      onKeyUp: (ev) => {
        const binding = CODE_TO_BINDING.get(ev.code);
        if (binding) {
          this.releaseKey(binding.midi + this.octaveShift * 12);
          return true;
        }
        return false;
      },
      onEscape: () => {
        this.closeManual(true);
      },
    });
  }

  private releaseManualKeyCapture(): void {
    this.keyCaptureHandle?.dispose();
    this.keyCaptureHandle = null;
  }

  private releaseAllManualKeys(): void {
    for (const midi of [...this.manualHeldMidis]) {
      this.releaseKey(midi);
    }
  }

  private stopAndSaveRecording(): void {
    if (!this.recording) return;
    const nowMs = performance.now();
    for (const [midi, open] of this.openRecordNotes.entries()) {
      this.recordedNotes.push({
        timeMs: Math.max(0, Math.round(open.startMs)),
        midi,
        durMs: Math.max(140, Math.round(nowMs - this.recordStartMs - open.startMs)),
        vel: open.vel,
      });
    }
    this.openRecordNotes.clear();
    this.recording = false;

    if (this.recordedNotes.length > 0 && this.services) {
      const sorted = [...this.recordedNotes].sort((a, b) => a.timeMs - b.timeMs);
      const t0 = sorted[0].timeMs;
      const normalized = sorted.map((n) => ({ ...n, timeMs: n.timeMs - t0 }));
      const durationMs = normalized.reduce((mx, n) => Math.max(mx, n.timeMs + n.durMs), 1000);
      const idx = this.recordings.length + 1;
      const rec: PianoRecording = {
        id: `rec_${Date.now().toString(36)}`,
        title: `我的即兴录音 #${idx}`,
        createdAt: Date.now(),
        durationMs,
        notes: normalized,
      };
      this.recordings = savePianoRecording(this.services.memory, rec);
      this.selectedTrackId = rec.id;
      this.activeTrack = compileRecording(rec);
      this.services.hud.showStatusToast(
        "录音已保存",
        `${rec.title}（${rec.notes.length} 音符）`,
        "切换至自动演奏即可在报告厅大屏与舞台上回放",
      );
    }
    this.recordedNotes = [];
    this.emitChange();
  }

  private resolveTrack(id: string): CompiledTrack | null {
    const built = this.compiledBuiltin.get(id);
    if (built) return built;
    const rec = this.recordings.find((r) => r.id === id);
    if (rec) return compileRecording(rec);
    return this.compiledBuiltin.get(BUILTIN_PIANO_SONGS[0]?.id ?? "twinkle") ?? null;
  }

  private advanceAutoPlay(dt: number, nowMs: number): void {
    const track = this.activeTrack;
    if (!track || track.notes.length === 0) return;

    this.playheadSec += dt;
    while (this.nextNoteIndex < track.notes.length && track.notes[this.nextNoteIndex].timeSec <= this.playheadSec) {
      const note = track.notes[this.nextNoteIndex++];
      this.synth?.playNote(note.midi, note.vel, note.durSec);
      this.keyExpireMs.set(note.midi, nowMs + Math.max(160, note.durSec * 920));
      this.lastNoteLabel = `${midiToNoteName(note.midi)} · ${midiToJianpu(note.midi)}`;
    }

    if (this.playheadSec >= track.durationSec) {
      this.playheadSec = 0;
      this.nextNoteIndex = 0;
    }
  }

  // ---------------- 3D Auditorium Visuals ----------------

  private setupAuditoriumVisuals(): void {
    this.teardownAuditoriumVisuals();
    if (!this.services) return;
    const scope = createScope("free/piano/auditorium");
    this.roomScope = scope;
    const { scene } = this.services;

    // 1. 88-key thin-instance highlight overlays (12 tris total, zero z-fighting when idle)
    const keyBox = MeshBuilder.CreateBox("V3_PIANO_KEY_OVERLAYS", { size: 1 }, scene);
    keyBox.isPickable = false;
    keyBox.checkCollisions = false;
    keyBox.alwaysSelectAsActiveMesh = true;
    const keyMat = new StandardMaterial("V3_PIANO_KEY_MAT", scene);
    keyMat.disableLighting = true;
    keyMat.diffuseColor = Color3.White();
    keyMat.emissiveColor = Color3.White();
    keyMat.specularColor = Color3.Black();
    keyBox.material = keyMat;

    for (let i = 0; i < 88; i++) {
      this.writeKeyInstance(i, 0, false);
    }
    keyBox.thinInstanceSetBuffer("matrix", this.keyMatrixBuf, 16, false);
    keyBox.thinInstanceSetBuffer("color", this.keyColorBuf, 4, false);
    keyBox.thinInstanceCount = 88;
    this.keyOverlayMesh = keyBox;
    scope.own(keyBox);
    scope.own(keyMat);

    // 2. Zero-light concert stage spotlight cone & warm floor glow pool (~84 tris, 0 extra Lights)
    const cone = MeshBuilder.CreateCylinder(
      "V3_PIANO_SPOT_CONE",
      {
        diameterTop: 0.65,
        diameterBottom: 3.35,
        height: 6.4,
        tessellation: 20,
        cap: Mesh.NO_CAP,
      },
      scene,
    );
    cone.position.copyFrom(blenderToBabylon([PIANO_ORIGIN_B[0], PIANO_ORIGIN_B[1] - 0.15, PIANO_ORIGIN_B[2] + 3.25]));
    cone.isPickable = false;
    cone.checkCollisions = false;
    const coneMat = new StandardMaterial("V3_PIANO_SPOT_CONE_MAT", scene);
    coneMat.disableLighting = true;
    coneMat.emissiveColor = new Color3(1.0, 0.88, 0.66);
    coneMat.alpha = 0.022;
    coneMat.alphaMode = Engine.ALPHA_ADD;
    coneMat.backFaceCulling = false;
    coneMat.needDepthPrePass = false;
    cone.material = coneMat;
    this.spotConeMat = coneMat;
    scope.own(cone);
    scope.own(coneMat);

    const pool = MeshBuilder.CreateDisc("V3_PIANO_SPOT_POOL", { radius: 1.75, tessellation: 20 }, scene);
    pool.position.copyFrom(blenderToBabylon([PIANO_ORIGIN_B[0], PIANO_ORIGIN_B[1] - 0.2, PIANO_ORIGIN_B[2] + 0.014]));
    pool.rotation.x = Math.PI * 0.5;
    pool.isPickable = false;
    pool.checkCollisions = false;
    const poolMat = new StandardMaterial("V3_PIANO_SPOT_POOL_MAT", scene);
    poolMat.disableLighting = true;
    poolMat.emissiveColor = new Color3(1.0, 0.82, 0.48);
    poolMat.alpha = 0.06;
    poolMat.alphaMode = Engine.ALPHA_ADD;
    pool.material = poolMat;
    this.spotPoolMat = poolMat;
    scope.own(pool);
    scope.own(poolMat);

    // 3. LED ScreenBus override on mat_int_aud_led
    this.redrawLed(performance.now());
  }

  private teardownAuditoriumVisuals(): void {
    this.ledOverride?.dispose();
    this.ledOverride = null;
    this.roomScope?.dispose();
    this.roomScope = null;
    this.keyOverlayMesh = null;
    this.spotConeMat = null;
    this.spotPoolMat = null;
  }

  private writeKeyInstance(idx: number, intensity: number, pressed: boolean): void {
    const geom = KEY_GEOMETRIES[idx];
    const mOffset = idx * 16;
    const cOffset = idx * 4;
    if (intensity <= 0.01) {
      // Zero scale cleanly hides inactive key overlay without Z-fighting
      for (let k = 0; k < 16; k++) this.keyMatrixBuf[mOffset + k] = 0;
      this.keyColorBuf[cOffset] = 0;
      this.keyColorBuf[cOffset + 1] = 0;
      this.keyColorBuf[cOffset + 2] = 0;
      this.keyColorBuf[cOffset + 3] = 0;
      return;
    }

    const dipY = pressed ? -0.004 : -0.002 * intensity;
    // Zero-allocation column-major scale + translation matrix
    this.keyMatrixBuf[mOffset + 0] = geom.scale.x;
    this.keyMatrixBuf[mOffset + 1] = 0;
    this.keyMatrixBuf[mOffset + 2] = 0;
    this.keyMatrixBuf[mOffset + 3] = 0;
    this.keyMatrixBuf[mOffset + 4] = 0;
    this.keyMatrixBuf[mOffset + 5] = geom.scale.y;
    this.keyMatrixBuf[mOffset + 6] = 0;
    this.keyMatrixBuf[mOffset + 7] = 0;
    this.keyMatrixBuf[mOffset + 8] = 0;
    this.keyMatrixBuf[mOffset + 9] = 0;
    this.keyMatrixBuf[mOffset + 10] = geom.scale.z;
    this.keyMatrixBuf[mOffset + 11] = 0;
    this.keyMatrixBuf[mOffset + 12] = geom.posBab.x;
    this.keyMatrixBuf[mOffset + 13] = geom.posBab.y + dipY;
    this.keyMatrixBuf[mOffset + 14] = geom.posBab.z;
    this.keyMatrixBuf[mOffset + 15] = 1;

    if (geom.isBlack) {
      this.keyColorBuf[cOffset] = 1.0;
      this.keyColorBuf[cOffset + 1] = 0.56 + 0.18 * intensity;
      this.keyColorBuf[cOffset + 2] = 0.22;
      this.keyColorBuf[cOffset + 3] = 1.0;
    } else {
      this.keyColorBuf[cOffset] = 1.0;
      this.keyColorBuf[cOffset + 1] = 0.82 + 0.14 * intensity;
      this.keyColorBuf[cOffset + 2] = 0.34 + 0.18 * intensity;
      this.keyColorBuf[cOffset + 3] = 1.0;
    }
  }

  private updateKeyOverlays(nowMs: number): void {
    if (!this.keyOverlayMesh) return;
    for (let i = 0; i < 88; i++) {
      const midi = 21 + i;
      const held = this.manualHeldMidis.has(midi);
      const exp = this.keyExpireMs.get(midi) ?? 0;
      const rem = exp - nowMs;
      const intensity = held ? 1 : rem > 0 ? Math.min(1, rem / 160) : 0;
      this.writeKeyInstance(i, intensity, held || rem > 80);
    }
    this.keyOverlayMesh.thinInstanceBufferUpdated("matrix");
    this.keyOverlayMesh.thinInstanceBufferUpdated("color");
  }

  private updateSpotlight(nowMs: number): void {
    if (!this.spotConeMat || !this.spotPoolMat) return;
    const bars = this.synth?.getSpectrumBars();
    let energy = 0;
    if (bars) {
      for (let i = 0; i < 12; i++) energy += bars[i];
      energy /= 12;
    }
    const active = this.playing || this.manualHeldMidis.size > 0 || this.keyExpireMs.size > 0;
    const breathe = 0.5 + 0.5 * Math.sin(nowMs * 0.0024);
    this.spotConeMat.alpha = active ? 0.032 + energy * 0.042 : 0.016 + breathe * 0.01;
    this.spotPoolMat.alpha = active ? 0.075 + energy * 0.09 : 0.035 + breathe * 0.015;
  }

  private redrawLed(nowMs: number): void {
    if (!this.services || !this.inAuditorium) return;
    this.lastLedDrawAt = nowMs;
    const track = this.activeTrack ?? this.resolveTrack(this.selectedTrackId);
    const progress =
      track && track.durationSec > 0 ? Math.max(0, Math.min(1, this.playheadSec / track.durationSec)) : 0;
    const bars = this.synth?.getSpectrumBars() ?? [];
    const peaks = this.synth?.getSpectrumPeaks() ?? [];

    const handle = this.services.screenBus.overrideMaterial(
      LED_MATERIAL_NAME,
      512,
      256,
      (ctx, w, h) => {
        drawAuditoriumLed(ctx, w, h, {
          mode: this.mode,
          playing: this.playing,
          recording: this.recording,
          title: track?.title ?? "麓山梅溪湖 · 报告厅音乐会",
          subtitle: track?.subtitle ?? "黑钢琴双模式演奏",
          progress,
          activeNoteLabel: this.lastNoteLabel,
          bars,
          peaks,
          nowMs,
        });
      },
      1.15,
    );
    if (handle) {
      this.ledOverride = handle;
      this.ledUpdates++;
    }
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
        ledUpdates: this.ledUpdates,
        sampleCount: this.synth?.getSampleCount() ?? 0,
      }),
      openManual: () => this.openPanel("manual"),
      closeManual: () => this.closeManual(true),
      startAutoPlay: (trackId?: string) => this.startAutoPlay(trackId),
      stopPlayback: () => this.stopPlayback(),
      sitInRow5: () => this.sitInRow5(),
      pressKey: (midi: number) => this.pressKey(midi, 0.85),
      releaseKey: (midi: number) => this.releaseKey(midi),
      toggleRecord: () => this.toggleRecord(),
    };
  }
}
