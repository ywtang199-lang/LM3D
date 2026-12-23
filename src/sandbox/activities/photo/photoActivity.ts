import type {
  CampusServices,
  Disposable,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { resolveCampusZone } from "../../../world/zones";

export type PhotoFilterId = "natural" | "warm_film" | "sunset_cinema" | "vintage_card";

export interface SavedPostcard {
  readonly id: string;
  readonly dataUrl: string;
  readonly zone: string;
  readonly takenAt: string;
  readonly filterLabel: string;
}

export interface PhotoUiState {
  readonly viewfinderOpen: boolean;
  readonly flashActive: boolean;
  readonly filter: PhotoFilterId;
  readonly previewCard: SavedPostcard | null;
  readonly albumOpen: boolean;
  readonly album: readonly SavedPostcard[];
}

const ALBUM_MEMORY_KEY = "photo.album";
const MAX_ALBUM_CARDS = 6;

const FILTER_META: Record<
  PhotoFilterId,
  { label: string; cssFilter: string; tint: string | null }
> = {
  natural: { label: "原片晴空", cssFilter: "contrast(1.04) saturate(1.08)", tint: null },
  warm_film: {
    label: "暖秋胶片",
    cssFilter: "contrast(1.08) saturate(1.16) sepia(0.18) brightness(1.03)",
    tint: "rgba(248, 198, 128, 0.11)",
  },
  sunset_cinema: {
    label: "暮色电影",
    cssFilter: "contrast(1.12) saturate(1.18) hue-rotate(-6deg)",
    tint: "rgba(182, 86, 52, 0.12)",
  },
  vintage_card: {
    label: "复古明信片",
    cssFilter: "contrast(1.05) sepia(0.34) saturate(0.92) brightness(1.02)",
    tint: "rgba(218, 194, 152, 0.14)",
  },
};

function sanitizeAlbum(raw: unknown): SavedPostcard[] {
  if (!Array.isArray(raw)) return [];
  const out: SavedPostcard[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const o = item as Record<string, unknown>;
    if (
      typeof o.id === "string" &&
      typeof o.dataUrl === "string" &&
      o.dataUrl.startsWith("data:image/") &&
      typeof o.zone === "string" &&
      typeof o.takenAt === "string"
    ) {
      out.push({
        id: o.id,
        dataUrl: o.dataUrl,
        zone: o.zone,
        takenAt: o.takenAt,
        filterLabel: typeof o.filterLabel === "string" ? o.filterLabel : "原片晴空",
      });
    }
  }
  return out.slice(0, MAX_ALBUM_CARDS);
}

export class PhotoActivity implements FreeActivityPlugin {
  readonly id = "free/photo" as const;
  readonly label = "校园明信片相机";
  readonly zones = ["all"] as const;

  private services: CampusServices | null = null;
  private scope: ResourceScope | null = null;
  private keyCapture: Disposable | null = null;

  private viewfinderOpen = false;
  private flashActive = false;
  private filter: PhotoFilterId = "natural";
  private previewCard: SavedPostcard | null = null;
  private albumOpen = false;
  private album: SavedPostcard[] = [];
  private prevHudVisible = true;
  private capturing = false;

  private readonly listeners = new Set<() => void>();
  private cachedUiState: PhotoUiState | null = null;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    this.scope = scope;
    this.album = sanitizeAlbum(services.memory.get<unknown>(ALBUM_MEMORY_KEY, []));

    scope.defer(() => {
      this.closeViewfinder();
      this.services = null;
      this.scope = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.photo = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.photo;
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

  getUiState(): PhotoUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const state: PhotoUiState = {
      viewfinderOpen: this.viewfinderOpen,
      flashActive: this.flashActive,
      filter: this.filter,
      previewCard: this.previewCard,
      albumOpen: this.albumOpen,
      album: this.album,
    };
    this.cachedUiState = state;
    return state;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (frame.introVisible) return false;
    if (event.code === "KeyP" && !this.viewfinderOpen && !this.previewCard && !this.albumOpen) {
      this.openViewfinder();
      return true;
    }
    return false;
  }

  update(_frame: WorldFrame): void {
    // Event-driven activity; zero per-frame overhead when idle.
  }

  // ---------------- Public UI Actions ----------------

  openViewfinder(): void {
    if (!this.services) return;
    if (!this.viewfinderOpen && !this.previewCard && !this.albumOpen) {
      this.prevHudVisible = this.services.hud.isHudVisible();
    }
    this.services.hud.closeOverlays();
    this.services.hud.setHudVisible(false);
    this.services.controller.exitPointerLock();
    this.viewfinderOpen = true;
    this.previewCard = null;
    this.albumOpen = false;
    this.bindKeys();
    this.emitChange();
  }

  closeViewfinder(): void {
    this.keyCapture?.dispose();
    this.keyCapture = null;
    const wasActive = this.viewfinderOpen || this.previewCard !== null || this.albumOpen;
    this.viewfinderOpen = false;
    this.previewCard = null;
    this.albumOpen = false;
    this.flashActive = false;
    if (wasActive && this.services) {
      this.services.hud.setHudVisible(this.prevHudVisible);
    }
    this.emitChange();
  }

  setFilter(filter: PhotoFilterId): void {
    if (!(filter in FILTER_META)) return;
    this.filter = filter;
    this.emitChange();
  }

  toggleAlbum(): void {
    this.albumOpen = !this.albumOpen;
    if (this.albumOpen) {
      this.viewfinderOpen = false;
      this.previewCard = this.album[0] ?? null;
      this.bindKeys();
    } else if (!this.previewCard) {
      this.closeViewfinder();
      return;
    }
    this.emitChange();
  }

  openPreview(card: SavedPostcard): void {
    this.previewCard = card;
    this.albumOpen = true;
    this.viewfinderOpen = false;
    this.emitChange();
  }

  closePreview(): void {
    this.closeViewfinder();
  }

  deleteCard(id: string): void {
    this.album = this.album.filter((c) => c.id !== id);
    this.services?.memory.set(ALBUM_MEMORY_KEY, this.album);
    if (this.previewCard?.id === id) {
      this.previewCard = this.album[0] ?? null;
    }
    this.emitChange();
  }

  capture(): void {
    if (!this.services || this.capturing) return;
    this.capturing = true;
    this.playShutterSfx();
    this.flashActive = true;
    this.emitChange();

    const { scene, interiors, controller } = this.services;
    const renderCanvas = scene.getEngine().getRenderingCanvas();
    if (!renderCanvas) {
      this.capturing = false;
      this.flashActive = false;
      this.emitChange();
      return;
    }

    const activeInt = interiors.getActive();
    const posB = controller.getPlayerBlenderPos();
    const zoneLabel = activeInt ? activeInt.building : resolveCampusZone(posB[0], posB[1]);

    // Capture right after the next WebGL frame finishes rendering (never black without preserveDrawingBuffer)
    scene.onAfterRenderObservable.addOnce(() => {
      try {
        const card = this.composePostcard(renderCanvas, zoneLabel);
        this.album = [card, ...this.album].slice(0, MAX_ALBUM_CARDS);
        this.services?.memory.set(ALBUM_MEMORY_KEY, this.album);
        this.previewCard = card;
        this.viewfinderOpen = false;
        this.albumOpen = true;
      } catch (err) {
        console.warn("[PhotoActivity] capture failed:", err);
      } finally {
        this.capturing = false;
        this.scope?.timeout(() => {
          this.flashActive = false;
          this.emitChange();
        }, 160);
        this.emitChange();
      }
    });
  }

  downloadCard(card: SavedPostcard): void {
    const a = document.createElement("a");
    a.href = card.dataUrl;
    a.download = `lsmxh_${card.zone.replace(/[^\u4e00-\u9fa5\w-]+/g, "_")}_${card.id}.jpg`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  // ---------------- Internals ----------------

  private bindKeys(): void {
    if (!this.services) return;
    this.keyCapture?.dispose();
    this.keyCapture = this.services.captureKeys({
      id: "free/photo/camera",
      onKeyDown: (ev) => {
        if (this.viewfinderOpen && (ev.code === "Space" || ev.code === "Enter")) {
          ev.preventDefault();
          this.capture();
          return true;
        }
        if (ev.code === "KeyP") {
          this.closeViewfinder();
          return true;
        }
        return false; // Let WASD camera framing stay active while viewfinder is open!
      },
      onEscape: () => {
        this.closeViewfinder();
      },
    });
  }

  private composePostcard(sourceCanvas: HTMLCanvasElement, zoneLabel: string): SavedPostcard {
    const W = 960;
    const PHOTO_H = 540;
    const FOOTER_H = 88;
    const H = PHOTO_H + FOOTER_H;

    const out = document.createElement("canvas");
    out.width = W;
    out.height = H;
    const ctx = out.getContext("2d")!;

    // Archival warm paper base
    ctx.fillStyle = "#f7f3ec";
    ctx.fillRect(0, 0, W, H);

    // Center-crop WebGL frame cleanly into 16:9 postcard window
    const pad = 16;
    const dstW = W - pad * 2;
    const dstH = PHOTO_H - pad;
    const srcW = Math.max(1, sourceCanvas.width);
    const srcH = Math.max(1, sourceCanvas.height);
    const srcAspect = srcW / srcH;
    const dstAspect = dstW / dstH;
    let sx = 0;
    let sy = 0;
    let sw = srcW;
    let sh = srcH;
    if (srcAspect > dstAspect) {
      sw = srcH * dstAspect;
      sx = (srcW - sw) * 0.5;
    } else {
      sh = srcW / dstAspect;
      sy = (srcH - sh) * 0.5;
    }

    const meta = FILTER_META[this.filter];
    ctx.save();
    ctx.filter = meta.cssFilter;
    ctx.drawImage(sourceCanvas, sx, sy, sw, sh, pad, pad, dstW, dstH);
    ctx.restore();

    if (meta.tint) {
      ctx.fillStyle = meta.tint;
      ctx.fillRect(pad, pad, dstW, dstH);
    }

    // Subtle thin architectural frame border around image
    ctx.strokeStyle = "rgba(31, 41, 51, 0.14)";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(pad + 0.5, pad + 0.5, dstW - 1, dstH - 1);

    // Postcard footer typography
    const now = new Date();
    const takenAt = `${now.getFullYear()}.${String(now.getMonth() + 1).padStart(2, "0")}.${String(
      now.getDate(),
    ).padStart(2, "0")} ${String(now.getHours()).padStart(2, "0")}:${String(
      now.getMinutes(),
    ).padStart(2, "0")}`;

    ctx.fillStyle = "#1f2933";
    ctx.font = '700 22px "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.textBaseline = "middle";
    ctx.fillText("长沙市麓山梅溪湖实验中学", pad + 6, PHOTO_H + 30);

    ctx.fillStyle = "#5c6875";
    ctx.font = '500 13.5px "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.fillText(
      `拍摄地点：${zoneLabel}  ·  ${meta.label}  ·  ${takenAt}`,
      pad + 6,
      PHOTO_H + 60,
    );

    // Red school crest postmark stamp on right
    const stampX = W - pad - 56;
    const stampY = PHOTO_H + 44;
    ctx.save();
    ctx.translate(stampX, stampY);
    ctx.rotate(-0.14);
    ctx.strokeStyle = "rgba(166, 64, 43, 0.72)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(0, 0, 30, 0, Math.PI * 2);
    ctx.stroke();
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(0, 0, 24, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = "rgba(166, 64, 43, 0.85)";
    ctx.font = '700 11px "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.textAlign = "center";
    ctx.fillText("麓山梅溪湖", 0, -4);
    ctx.font = '600 9px "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.fillText("学会生存·关心", 0, 10);
    ctx.restore();

    return {
      id: Date.now().toString(36),
      dataUrl: out.toDataURL("image/jpeg", 0.86),
      zone: zoneLabel,
      takenAt,
      filterLabel: meta.label,
    };
  }

  private playShutterSfx(): void {
    if (!this.services || this.services.isAudioMuted()) return;
    const ctx = this.services.getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume?.().catch(() => {});
    const now = ctx.currentTime;

    for (const offset of [0, 0.065]) {
      const len = Math.floor(ctx.sampleRate * 0.032);
      const buf = ctx.createBuffer(1, len, ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i++) {
        data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.5);
      }
      const src = ctx.createBufferSource();
      src.buffer = buf;
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.value = offset === 0 ? 3200 : 2100;
      bp.Q.value = 1.4;
      const g = ctx.createGain();
      g.gain.setValueAtTime(offset === 0 ? 0.28 : 0.2, now + offset);
      g.gain.exponentialRampToValueAtTime(0.0001, now + offset + 0.032);
      src.connect(bp);
      bp.connect(g);
      g.connect(ctx.destination);
      src.start(now + offset);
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
        albumCount: this.album.length,
      }),
      openViewfinder: () => this.openViewfinder(),
      closeViewfinder: () => this.closeViewfinder(),
      setFilter: (f: PhotoFilterId) => this.setFilter(f),
      capture: () => this.capture(),
    };
  }
}
