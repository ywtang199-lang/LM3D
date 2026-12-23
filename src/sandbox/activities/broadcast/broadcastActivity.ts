import type {
  CampusServices,
  Disposable,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import type { Vec3Tuple } from "../../../world/coords";
import {
  BUILTIN_PIANO_SONGS,
  loadPianoRecordings,
  type PianoRecording,
  type PianoSong,
} from "../piano/songs";
import { BroadcastPaAudio } from "./broadcastAudio";
import {
  BROADCAST_PRESET_MESSAGES,
  BROADCAST_VOICE_CLIPS,
  CAMPUS_BROADCAST_CHIMES,
} from "./chimes";
import { drawRostrumLed } from "./rostrumLedRenderer";

export interface BroadcastTrackItem {
  readonly id: string;
  readonly title: string;
  readonly subtitle: string;
  readonly kind: "voice" | "chime" | "song" | "recording";
}

export interface BroadcastUiState {
  readonly panelOpen: boolean;
  readonly nearLectern: boolean;
  readonly playing: boolean;
  readonly inInterior: boolean;
  readonly distanceToPaM: number;
  readonly selectedTrackId: string;
  readonly activeTrackTitle: string;
  readonly marqueeText: string;
  readonly tracks: readonly BroadcastTrackItem[];
}

interface CompiledPaNote {
  readonly timeSec: number;
  readonly durSec: number;
  readonly midi: number;
  readonly vel: number;
}

interface CompiledPaTrack {
  readonly id: string;
  readonly title: string;
  readonly kind: "chime" | "song" | "recording";
  readonly durationSec: number;
  readonly notes: readonly CompiledPaNote[];
}

// Verified Gull-Wing Rostrum anchors from docs/V3_ANCHOR_SURVEY.json
const ROSTRUM_LECTERN_B: Vec3Tuple = [-94.88, -17.8, 4.34];
const ROSTRUM_DESK_B: Vec3Tuple = [-95.34, -12.0, 4.34];
const LECTERN_TRIGGER_RADIUS = 3.8;
const ROSTRUM_LED_MAT = "mat_rostrum_led";
const MARQUEE_MEMORY_KEY = "broadcast.marquee";

function compileSong(song: PianoSong, kind: "chime" | "song"): CompiledPaTrack {
  const spb = 60 / Math.max(40, song.bpm);
  const notes: CompiledPaNote[] = song.notes
    .map((n) => ({
      timeSec: n.beat * spb,
      durSec: Math.max(0.14, n.dur * spb),
      midi: n.midi,
      vel: n.vel ?? 0.78,
    }))
    .sort((a, b) => a.timeSec - b.timeSec);
  return {
    id: song.id,
    title: song.title,
    kind,
    durationSec: Math.max(2.0, song.lengthBeats * spb),
    notes,
  };
}

function compileRecording(rec: PianoRecording): CompiledPaTrack {
  const notes: CompiledPaNote[] = rec.notes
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
    kind: "recording",
    durationSec: Math.max(2.0, Math.max(rec.durationMs / 1000, lastEnd) + 0.8),
    notes,
  };
}

export class BroadcastActivity implements FreeActivityPlugin {
  readonly id = "free/broadcast" as const;
  readonly label = "海鸥翼主席台广播站";
  readonly zones = ["all"] as const;

  private services: CampusServices | null = null;
  private paAudio: BroadcastPaAudio | null = null;
  private keyCapture: Disposable | null = null;
  private ledOverride: Disposable | null = null;
  private ledUpdates = 0;
  private lastLedDrawMs = 0;

  private panelOpen = false;
  private nearLectern = false;
  private playing = false;
  private inInterior = false;
  private selectedTrackId = BROADCAST_VOICE_CLIPS[0]?.id ?? CAMPUS_BROADCAST_CHIMES[0]?.id ?? "bell_class";
  private marqueeText =
    BROADCAST_PRESET_MESSAGES[0]?.text ?? "麓山梅溪湖实验中学 · 校园之声广播站 欢迎漫游校园";
  private customLedActive = false;

  private activeTrack: CompiledPaTrack | null = null;
  private activeVoiceTitle: string | null = null;
  private playheadSec = 0;
  private nextNoteIndex = 0;

  private readonly listeners = new Set<() => void>();
  private cachedUiState: BroadcastUiState | null = null;
  private lastUiNotifyMs = 0;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    const savedMarquee = services.memory.get<string>(MARQUEE_MEMORY_KEY, "");
    if (typeof savedMarquee === "string" && savedMarquee.trim().length > 0) {
      this.marqueeText = savedMarquee.trim().slice(0, 64);
    }

    const paAudio = new BroadcastPaAudio(
      () => services.getAudioContext(),
      () => services.isAudioMuted(),
    );
    this.paAudio = paAudio;
    scope.own(paAudio);

    scope.defer(() => {
      this.closePanel();
      this.releaseLedOverride();
      this.services = null;
      this.paAudio = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.broadcast = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.broadcast;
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

  getUiState(): BroadcastUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const tracks = this.listTracks();
    const activeItem = tracks.find((t) => t.id === this.selectedTrackId) ?? tracks[0];
    const state: BroadcastUiState = {
      panelOpen: this.panelOpen,
      nearLectern: this.nearLectern,
      playing: this.playing,
      inInterior: this.inInterior,
      distanceToPaM: this.paAudio?.getDistanceM() ?? 0,
      selectedTrackId: this.selectedTrackId,
      activeTrackTitle: activeItem?.title ?? "校园广播",
      marqueeText: this.marqueeText,
      tracks,
    };
    this.cachedUiState = state;
    return state;
  }

  getPromptText(frame: WorldFrame): string | null {
    if (frame.activeInterior || this.panelOpen || frame.introVisible) return null;
    if (this.nearLectern) {
      return this.playing
        ? "按 E 打开海鸥翼主席台广播点歌台（正在播送中）"
        : "按 E 打开海鸥翼主席台广播站 · 点歌与大屏标语";
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (frame.activeInterior || frame.introVisible) return false;
    if (event.code === "KeyE" && this.nearLectern && !this.panelOpen) {
      this.openPanel();
      return true;
    }
    return false;
  }

  update(frame: WorldFrame): void {
    const dt = Math.max(0, Math.min(0.1, frame.dt));
    const nowMs = frame.nowMs;
    const nextInInterior = Boolean(frame.activeInterior);
    if (nextInInterior !== this.inInterior) {
      this.inInterior = nextInInterior;
      if (nextInInterior && this.panelOpen) {
        this.closePanel();
      }
      this.emitChange();
    }

    // Proximity to rostrum lectern / broadcast desk (only outdoors & up on deck)
    if (!nextInInterior) {
      const [px, py, pz] = frame.playerBlender;
      const dLectern = Math.hypot(px - ROSTRUM_LECTERN_B[0], py - ROSTRUM_LECTERN_B[1]);
      const dDesk = Math.hypot(px - ROSTRUM_DESK_B[0], py - ROSTRUM_DESK_B[1]);
      const onDeck = pz >= 3.2;
      const nextNear = onDeck && Math.min(dLectern, dDesk) <= LECTERN_TRIGGER_RADIUS;
      if (nextNear !== this.nearLectern) {
        this.nearLectern = nextNear;
        this.emitChange();
      }
    } else if (this.nearLectern) {
      this.nearLectern = false;
      this.emitChange();
    }

    // Spatial PA mix & playback sequencer
    this.paAudio?.setListenerState(frame.playerBlender, nextInInterior);
    if (this.playing && this.activeTrack) {
      this.advanceTrack(dt);
    }
    this.paAudio?.update(dt);

    // Update giant rostrum LED ticker when active outdoors (~18 Hz)
    if ((this.playing || this.customLedActive) && !nextInInterior) {
      if (nowMs - this.lastLedDrawMs >= 55) {
        this.redrawRostrumLed(nowMs);
      }
    }

    if (this.playing && nowMs - this.lastUiNotifyMs >= 450) {
      this.lastUiNotifyMs = nowMs;
      this.emitChange();
    }
  }

  // ---------------- Public UI Actions ----------------

  openPanel(): void {
    if (!this.services || this.inInterior) return;
    this.paAudio?.prime();
    this.panelOpen = true;
    this.services.controller.exitPointerLock();
    this.services.controller.setPaused(true);

    this.keyCapture?.dispose();
    this.keyCapture = this.services.captureKeys({
      id: "free/broadcast/console",
      onKeyDown: (ev) => {
        // Allow typing freely inside the custom LED marquee text input
        if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement) {
          return false;
        }
        return true;
      },
      onEscape: () => {
        this.closePanel();
      },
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

  playTrack(id: string): void {
    this.paAudio?.prime();
    const voice = BROADCAST_VOICE_CLIPS.find((v) => v.id === id);
    if (voice) {
      this.selectedTrackId = voice.id;
      this.activeTrack = null;
      this.activeVoiceTitle = voice.title;
      this.playing = true;
      this.playheadSec = 0;
      this.nextNoteIndex = 0;
      this.marqueeText = voice.marqueeText;
      this.customLedActive = true;
      if (!this.inInterior) {
        this.redrawRostrumLed(performance.now());
      }
      void this.paAudio?.playVoiceClip(voice.url, () => {
        if (this.selectedTrackId === voice.id && this.activeVoiceTitle === voice.title) {
          this.playing = false;
          this.activeVoiceTitle = null;
          this.emitChange();
        }
      });
      this.services?.hud.showStatusToast(
        "校园广播播报",
        `《${voice.title}》正在通过主席台双塔 PA 音响播送`,
        "操场、跑道与教学楼外廊均可听到真实校园广播声",
      );
      this.emitChange();
      return;
    }

    this.paAudio?.stopClip();
    this.activeVoiceTitle = null;
    const compiled = this.resolveTrack(id);
    if (!compiled) return;
    this.selectedTrackId = compiled.id;
    this.activeTrack = compiled;
    this.playing = true;
    this.playheadSec = 0;
    this.nextNoteIndex = 0;
    this.customLedActive = true;
    if (!this.inInterior) {
      this.redrawRostrumLed(performance.now());
    }
    this.services?.hud.showStatusToast(
      "校园广播播送",
      `《${compiled.title}》正在通过主席台双塔音响播送`,
      "操场、跑道、球场与教学楼外廊均可听到广播声",
    );
    this.emitChange();
  }

  togglePlayPause(): void {
    if (this.playing) {
      this.stopBroadcast();
    } else {
      this.playTrack(this.selectedTrackId);
    }
  }

  stopBroadcast(): void {
    this.paAudio?.stopClip();
    this.activeVoiceTitle = null;
    this.playing = false;
    this.playheadSec = 0;
    this.nextNoteIndex = 0;
    this.customLedActive = false;
    this.releaseLedOverride();
    this.emitChange();
  }

  setMarqueeText(text: string): void {
    const clean = text.trim().slice(0, 64);
    if (!clean) return;
    this.marqueeText = clean;
    this.customLedActive = true;
    this.services?.memory.set(MARQUEE_MEMORY_KEY, clean);
    if (!this.inInterior) {
      this.redrawRostrumLed(performance.now());
    }
    this.services?.hud.showStatusToast("主席台 LED 已更新", clean, "操场与跑道方向即可看到大屏滚动标语");
    this.emitChange();
  }

  // ---------------- Internals ----------------

  private listTracks(): BroadcastTrackItem[] {
    const recs = this.services ? loadPianoRecordings(this.services.memory) : [];
    return [
      ...BROADCAST_VOICE_CLIPS.map((v) => ({
        id: v.id,
        title: v.title,
        subtitle: v.subtitle,
        kind: "voice" as const,
      })),
      ...CAMPUS_BROADCAST_CHIMES.map((c) => ({
        id: c.id,
        title: c.title,
        subtitle: c.subtitle,
        kind: "chime" as const,
      })),
      ...BUILTIN_PIANO_SONGS.map((s) => ({
        id: s.id,
        title: s.title,
        subtitle: s.subtitle,
        kind: "song" as const,
      })),
      ...recs.map((r) => ({
        id: r.id,
        title: r.title,
        subtitle: `报告厅自录 · ${r.notes.length} 音符`,
        kind: "recording" as const,
      })),
    ];
  }

  private resolveTrack(id: string): CompiledPaTrack | null {
    const chime = CAMPUS_BROADCAST_CHIMES.find((c) => c.id === id);
    if (chime) return compileSong(chime, "chime");
    const song = BUILTIN_PIANO_SONGS.find((s) => s.id === id);
    if (song) return compileSong(song, "song");
    if (this.services) {
      const rec = loadPianoRecordings(this.services.memory).find((r) => r.id === id);
      if (rec) return compileRecording(rec);
    }
    const fallback = CAMPUS_BROADCAST_CHIMES[0];
    return fallback ? compileSong(fallback, "chime") : null;
  }

  private advanceTrack(dt: number): void {
    const track = this.activeTrack;
    if (!track || track.notes.length === 0) return;

    this.playheadSec += dt;
    const isChime = track.kind === "chime";
    while (
      this.nextNoteIndex < track.notes.length &&
      track.notes[this.nextNoteIndex].timeSec <= this.playheadSec
    ) {
      const n = track.notes[this.nextNoteIndex++];
      this.paAudio?.playNote(n.midi, n.vel, n.durSec, isChime);
    }

    if (this.playheadSec >= track.durationSec) {
      if (isChime) {
        // Bell chimes play cleanly once and keep LED banner live for a moment before settling
        this.playing = false;
        this.playheadSec = 0;
        this.nextNoteIndex = 0;
        this.emitChange();
      } else {
        this.playheadSec = 0;
        this.nextNoteIndex = 0;
      }
    }
  }

  private redrawRostrumLed(nowMs: number): void {
    if (!this.services || this.inInterior) return;
    this.lastLedDrawMs = nowMs;
    const trackTitle = this.playing
      ? (this.activeVoiceTitle ?? this.activeTrack?.title ?? "")
      : "";
    const energy = this.paAudio?.getEnergy() ?? 0;

    const handle = this.services.screenBus.overrideMaterial(
      ROSTRUM_LED_MAT,
      1536,
      96,
      (ctx, w, h) => {
        drawRostrumLed(ctx, w, h, {
          playing: this.playing,
          trackTitle,
          marqueeText: this.marqueeText,
          energy,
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

  private releaseLedOverride(): void {
    this.ledOverride?.dispose();
    this.ledOverride = null;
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
        energy: this.paAudio?.getEnergy() ?? 0,
        loadedClipCount: this.paAudio?.getLoadedClipCount() ?? 0,
      }),
      openPanel: () => this.openPanel(),
      closePanel: () => this.closePanel(),
      playTrack: (id: string) => this.playTrack(id),
      stopBroadcast: () => this.stopBroadcast(),
      setMarqueeText: (text: string) => this.setMarqueeText(text),
    };
  }
}
