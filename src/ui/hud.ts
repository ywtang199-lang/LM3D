import { isMoodMode, type MoodMode } from "../systems/atmosphere";
import type { QualityLevel } from "../systems/quality";
import type { Viewpoint } from "../world/layout";
import { MinimapRenderer, minimapClientToBlender, type MinimapCheckinDot } from "./minimap";

export interface HudCallbacks {
  onEnter: () => void;
  onRetry: () => void;
  onQualityToggle: () => void;
  onViewpoint: (id: string) => void;
  onMoodSelect: (mode: MoodMode) => void;
  onInteriorSelect: (id: string | null) => void;
  onMinimapTeleport?: (x: number, y: number) => void;
  onAudioToggle?: () => void;
  onPerspectiveToggle?: () => void;
}

export interface LiveStats {
  fps: number;
  triangles: number;
}

function formatTriangles(n: number): string {
  if (!Number.isFinite(n) || n < 0) return "--";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 100_000) return `${Math.round(n / 1000)}k`;
  if (n >= 1_000) return `${(n / 1000).toFixed(1)}k`;
  return String(Math.round(n));
}

function formatFps(n: number): string {
  if (!Number.isFinite(n) || n <= 0) return "--";
  return String(Math.round(n));
}

const HUD_TEMPLATE = `
  <div class="hud" id="campus-hud" data-mode="fps">
    <div class="hud-top-left">
      <div class="top-badge-row">
        <div class="campus-badge glass">
          <div class="badge-mark" aria-hidden="true">麓</div>
          <div class="badge-text">
            <div class="badge-title">麓山梅溪湖实验中学</div>
            <div class="badge-sub">3D 校园漫游 · CAMPUS WALK</div>
          </div>
        </div>
        <div class="zone-badge glass" title="当前位置">
          <span class="zone-dot" aria-hidden="true"></span>
          <span class="zone-kicker">区域</span>
          <span class="zone-value" id="zone-badge">主校门广场</span>
        </div>
      </div>
      <div class="stats-row glass">
        <span class="stat"><span class="stat-label">FPS</span><span class="stat-value" id="stat-fps">--</span></span>
        <span class="stat-divider" aria-hidden="true"></span>
        <span class="stat"><span class="stat-label">三角面</span><span class="stat-value" id="stat-tris">--</span></span>
        <span class="stat-divider" aria-hidden="true"></span>
        <button id="btn-quality" class="btn-chip" type="button" title="切换画质 (Q)">画质 · 高</button>
        <span class="stat-divider" aria-hidden="true"></span>
        <button id="btn-perspective" class="btn-chip" type="button" title="切换第一/第三人称 (F)">一人称</button>
        <span class="stat-divider" aria-hidden="true"></span>
        <button id="btn-audio" class="btn-chip" type="button" title="环境音效开关 (V)">音效 · 关</button>
        <span class="stat-divider" aria-hidden="true"></span>
        <span class="checkin-stat" id="stat-checkin" title="校园打卡进度">打卡 0/10</span>
        <span class="stat-divider" aria-hidden="true"></span>
        <span class="score-stat" id="stat-score" title="足球场进球数 (G 射门 / B 重置)">进球 0</span>
        <span class="stat-divider" aria-hidden="true"></span>
        <div class="mood-switch" role="group" aria-label="时段光影">
          <button class="mood-pill" type="button" data-mood="morning" aria-pressed="true" title="晴朗上午 (T)">上午</button>
          <button class="mood-pill" type="button" data-mood="sunset" aria-pressed="false" title="金色夕阳 (T)">夕阳</button>
          <button class="mood-pill" type="button" data-mood="dusk" aria-pressed="false" title="校园黄昏 (T)">黄昏</button>
        </div>
        <kbd class="mood-key" title="切换时段 (T)">T</kbd>
      </div>
    </div>

    <aside class="minimap-panel glass" id="minimap-panel" aria-label="校园小地图">
      <button type="button" class="minimap-header" id="btn-minimap" title="展开/收起小地图 (M)">
        <span class="minimap-title"><span class="minimap-dot" aria-hidden="true"></span>校园地图</span>
        <span class="minimap-toggle" id="minimap-toggle-label">M 收起</span>
      </button>
      <div class="minimap-body" id="minimap-body">
        <div class="minimap-canvas-wrap">
          <canvas id="minimap-canvas" width="480" height="400" title="点击小地图任意位置传送"></canvas>
          <span class="minimap-north" aria-hidden="true">N</span>
        </div>
      </div>
    </aside>

    <div class="viewpoint-bar glass" aria-label="观景点快捷传送">
      <div class="viewpoint-title">观景点 <span class="viewpoint-tip">数字键 1-7</span></div>
      <div class="viewpoint-pills" id="viewpoint-pills"></div>
      <div class="viewpoint-title interior-title">室内漫游 <span class="viewpoint-tip">门前按 E</span></div>
      <div class="viewpoint-pills" id="interior-pills">
        <button class="vp-pill int-pill" type="button" data-interior="auditorium"><span>报告厅</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="canteen"><span>食堂</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="gym"><span>体育馆</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="dorm"><span>寝室</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="art_studio"><span>画室</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="classroom"><span>教室</span></button>
        <button class="vp-pill int-pill" type="button" data-interior="office"><span>接待室</span></button>
        <button class="vp-pill int-pill int-exit-pill" type="button" data-interior="exit" hidden><span>返回室外</span></button>
      </div>
    </div>

    <div class="portal-prompt glass" id="portal-prompt" hidden></div>
    <div class="checkin-toast glass" id="checkin-toast" role="status" aria-live="polite">
      <span class="checkin-toast-tag" id="checkin-toast-tag">已打卡 1/8</span>
      <span id="checkin-toast-title">主校门</span>
      <span class="checkin-toast-sub" id="checkin-toast-sub"></span>
    </div>

    <div class="key-hints glass">
      <span class="hint-group hint-ground">
        <span><kbd>WASD</kbd>移动</span><i>·</i>
        <span><kbd>Space</kbd>跳跃</span><i>·</i>
        <span><kbd>双击Space</kbd>起飞</span><i>·</i>
        <span><kbd>G</kbd>踢球</span><i>·</i>
        <span><kbd>F</kbd>人称</span><i>·</i>
        <span><kbd>E</kbd>进出室内</span><i>·</i>
        <span><kbd>T</kbd>时段</span><i>·</i>
        <span><kbd>V</kbd>音效</span><i>·</i>
        <span><kbd>H</kbd>界面</span><i>·</i>
        <span><kbd>1-7</kbd>观景点</span>
      </span>
      <span class="hint-group hint-free">
        <span><kbd>WASD</kbd>飞行</span><i>·</i>
        <span><kbd>Space</kbd>上升</span><i>·</i>
        <span><kbd>C</kbd>下降</span><i>·</i>
        <span><kbd>Shift</kbd>加速</span><i>·</i>
        <span><kbd>双击Space</kbd>降落</span><i>·</i>
        <span><kbd>F</kbd>人称</span><i>·</i>
        <span><kbd>T</kbd>时段</span><i>·</i>
        <span><kbd>H</kbd>界面</span><i>·</i>
        <span><kbd>R</kbd>返回地面</span>
      </span>
    </div>

    <div class="lock-prompt" id="lock-prompt">
      <span class="lock-dot" aria-hidden="true"></span>点击画面继续漫游
    </div>

    <div class="intro-overlay" id="intro-overlay" role="dialog" aria-modal="true" aria-label="进入校园">
      <div class="intro-bg-decor" aria-hidden="true"></div>
      <div class="intro-card">
        <div class="intro-eyebrow">CAMPUS EXPLORATION · 3D WALK</div>
        <h1 class="intro-title">
          长沙市麓山梅溪湖实验中学
          <span class="intro-title-accent"> · 3D 校园漫游</span>
        </h1>
        <p class="intro-desc">
          走进梅溪湖畔的红砖校园，自由漫步教学楼群、镜面水池、鹿苑花园、晨池与抬高田径场，还可推门探索报告厅、食堂、二楼体育馆与学生寝室。
        </p>
        <div class="intro-progress" id="intro-progress-wrap">
          <div class="intro-progress-track">
            <div class="intro-progress-fill" id="intro-progress-fill"></div>
          </div>
          <div class="intro-progress-meta">
            <span id="intro-status">正在准备校园场景…</span>
            <span id="intro-percent">0%</span>
          </div>
        </div>
        <div class="intro-error" id="intro-error" hidden></div>
        <div class="intro-actions">
          <button class="btn-primary" id="btn-enter" type="button" disabled>进入校园</button>
          <button class="btn-ghost" id="btn-retry" type="button" hidden>重新加载</button>
        </div>
        <div class="intro-foot">WASD 移动 · 鼠标 视角 · Shift 奔跑 · Space 跳跃 · 1-7 观景点</div>
      </div>
    </div>
  </div>
`;

export class Hud {
  private readonly root: HTMLElement;
  private readonly overlay: HTMLElement;
  private readonly progressFill: HTMLElement;
  private readonly progressWrap: HTMLElement;
  private readonly progressPercent: HTMLElement;
  private readonly statusEl: HTMLElement;
  private readonly errorEl: HTMLElement;
  private readonly enterBtn: HTMLButtonElement;
  private readonly retryBtn: HTMLButtonElement;
  private readonly qualityBtn: HTMLButtonElement;
  private readonly perspectiveBtn: HTMLButtonElement;
  private readonly audioBtn: HTMLButtonElement;
  private readonly checkinStatEl: HTMLElement;
  private readonly scoreStatEl: HTMLElement;
  private readonly checkinToastEl: HTMLElement;
  private readonly checkinToastTag: HTMLElement;
  private readonly checkinToastTitle: HTMLElement;
  private readonly checkinToastSub: HTMLElement;
  private toastTimer: number | null = null;
  private readonly fpsEl: HTMLElement;
  private readonly trisEl: HTMLElement;
  private readonly zoneEl: HTMLElement;
  private readonly pillsEl: HTMLElement;
  private readonly interiorPillsEl: HTMLElement;
  private readonly portalPromptEl: HTMLElement;
  private readonly moodPills: HTMLButtonElement[];
  private readonly minimapPanel: HTMLElement;
  private readonly minimapToggleLabel: HTMLElement;
  private readonly minimapCanvas: HTMLCanvasElement;
  private readonly lockPrompt: HTMLElement;
  private readonly minimap = new MinimapRenderer();
  private introVisible = true;
  private minimapOpen = true;
  private hudVisible = true;
  private lockPromptVisible = false;
  private currentMood: MoodMode = "morning";
  private currentZone = "";
  private lastMinimapDraw = 0;
  private readonly callbacks: HudCallbacks;

  constructor(
    root: HTMLElement,
    callbacks: HudCallbacks,
    viewpoints: Viewpoint[],
    getLiveStats: () => LiveStats,
    initialQuality: QualityLevel = "high",
  ) {
    this.callbacks = callbacks;
    root.innerHTML = HUD_TEMPLATE;
    this.root = root.querySelector<HTMLElement>("#campus-hud")!;
    this.overlay = root.querySelector<HTMLElement>("#intro-overlay")!;
    this.progressFill = root.querySelector<HTMLElement>("#intro-progress-fill")!;
    this.progressWrap = root.querySelector<HTMLElement>("#intro-progress-wrap")!;
    this.progressPercent = root.querySelector<HTMLElement>("#intro-percent")!;
    this.statusEl = root.querySelector<HTMLElement>("#intro-status")!;
    this.errorEl = root.querySelector<HTMLElement>("#intro-error")!;
    this.enterBtn = root.querySelector<HTMLButtonElement>("#btn-enter")!;
    this.retryBtn = root.querySelector<HTMLButtonElement>("#btn-retry")!;
    this.qualityBtn = root.querySelector<HTMLButtonElement>("#btn-quality")!;
    this.perspectiveBtn = root.querySelector<HTMLButtonElement>("#btn-perspective")!;
    this.audioBtn = root.querySelector<HTMLButtonElement>("#btn-audio")!;
    this.checkinStatEl = root.querySelector<HTMLElement>("#stat-checkin")!;
    this.scoreStatEl = root.querySelector<HTMLElement>("#stat-score")!;
    this.checkinToastEl = root.querySelector<HTMLElement>("#checkin-toast")!;
    this.checkinToastTag = root.querySelector<HTMLElement>("#checkin-toast-tag")!;
    this.checkinToastTitle = root.querySelector<HTMLElement>("#checkin-toast-title")!;
    this.checkinToastSub = root.querySelector<HTMLElement>("#checkin-toast-sub")!;
    this.fpsEl = root.querySelector<HTMLElement>("#stat-fps")!;
    this.trisEl = root.querySelector<HTMLElement>("#stat-tris")!;
    this.zoneEl = root.querySelector<HTMLElement>("#zone-badge")!;
    this.pillsEl = root.querySelector<HTMLElement>("#viewpoint-pills")!;
    this.interiorPillsEl = root.querySelector<HTMLElement>("#interior-pills")!;
    this.portalPromptEl = root.querySelector<HTMLElement>("#portal-prompt")!;
    this.moodPills = Array.from(root.querySelectorAll<HTMLButtonElement>(".mood-pill"));
    this.minimapPanel = root.querySelector<HTMLElement>("#minimap-panel")!;
    this.minimapToggleLabel = root.querySelector<HTMLElement>("#minimap-toggle-label")!;
    this.minimapCanvas = root.querySelector<HTMLCanvasElement>("#minimap-canvas")!;
    this.lockPrompt = root.querySelector<HTMLElement>("#lock-prompt")!;

    this.pillsEl.innerHTML = viewpoints
      .map(
        (vp, i) =>
          `<button class="vp-pill" type="button" data-id="${vp.id}" aria-pressed="false"><kbd>${i + 1}</kbd><span>${vp.label}</span></button>`,
      )
      .join("");

    this.pillsEl.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".vp-pill");
      if (!target) return;
      const id = target.dataset.id;
      if (id) this.callbacks.onViewpoint(id);
      target.blur();
    });

    this.interiorPillsEl.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".int-pill");
      if (!target) return;
      const id = target.dataset.interior;
      this.callbacks.onInteriorSelect(id === "exit" ? null : (id ?? null));
      target.blur();
    });

    this.enterBtn.addEventListener("click", () => {
      this.enterBtn.blur();
      this.callbacks.onEnter();
    });
    this.retryBtn.addEventListener("click", () => {
      this.retryBtn.blur();
      this.callbacks.onRetry();
    });
    this.qualityBtn.addEventListener("click", () => {
      this.qualityBtn.blur();
      this.callbacks.onQualityToggle();
    });
    this.perspectiveBtn.addEventListener("click", () => {
      this.perspectiveBtn.blur();
      this.callbacks.onPerspectiveToggle?.();
    });
    this.audioBtn.addEventListener("click", () => {
      this.audioBtn.blur();
      this.callbacks.onAudioToggle?.();
    });
    this.minimapCanvas.addEventListener("click", (e) => {
      if (this.introVisible || !this.callbacks.onMinimapTeleport) return;
      const pt = minimapClientToBlender(this.minimapCanvas, e.clientX, e.clientY);
      if (pt) this.callbacks.onMinimapTeleport(pt[0], pt[1]);
    });
    root.querySelector<HTMLButtonElement>("#btn-minimap")!.addEventListener("click", (e) => {
      (e.currentTarget as HTMLElement).blur();
      this.toggleMinimap();
    });
    root.querySelector<HTMLElement>(".mood-switch")?.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".mood-pill");
      if (!target) return;
      const mode = target.dataset.mood;
      target.blur();
      if (isMoodMode(mode)) this.callbacks.onMoodSelect(mode);
    });

    this.setQuality(initialQuality);
    this.setMood(this.currentMood);
    window.setInterval(() => {
      const stats = getLiveStats();
      this.fpsEl.textContent = formatFps(stats.fps);
      this.trisEl.textContent = formatTriangles(stats.triangles);
      this.trisEl.title = `${Math.round(stats.triangles).toLocaleString("en-US")} triangles`;
    }, 500);
  }

  setProgress(fraction: number, label?: string): void {
    const clamped = Math.max(0, Math.min(1, Number.isFinite(fraction) ? fraction : 0));
    this.progressWrap.classList.remove("has-error");
    this.progressFill.style.width = `${Math.round(clamped * 100)}%`;
    this.progressPercent.textContent = `${Math.round(clamped * 100)}%`;
    if (label) this.statusEl.textContent = label;
  }

  setLoaded(): void {
    this.progressWrap.classList.remove("has-error");
    this.progressFill.style.width = "100%";
    this.progressPercent.textContent = "100%";
    this.statusEl.textContent = "校园已就绪，点击进入漫游";
    this.errorEl.hidden = true;
    this.retryBtn.hidden = true;
    this.enterBtn.disabled = false;
    this.enterBtn.classList.add("is-ready");
    this.enterBtn.focus({ preventScroll: true });
  }

  setRetrying(): void {
    this.progressWrap.classList.remove("has-error");
    this.progressFill.style.width = "0%";
    this.progressPercent.textContent = "0%";
    this.statusEl.textContent = "正在重新加载校园模型…";
    this.errorEl.hidden = true;
    this.retryBtn.hidden = true;
    this.enterBtn.disabled = true;
    this.enterBtn.classList.remove("is-ready");
  }

  setLoadError(message: string): void {
    this.progressWrap.classList.add("has-error");
    this.progressFill.style.width = "100%";
    this.progressPercent.textContent = "--";
    this.statusEl.textContent = "校园模型加载失败";
    this.errorEl.hidden = false;
    this.errorEl.textContent = message;
    this.retryBtn.hidden = false;
    this.enterBtn.disabled = true;
    this.enterBtn.classList.remove("is-ready");
  }

  dismissIntro(): void {
    if (!this.introVisible) return;
    this.introVisible = false;
    this.overlay.classList.add("hidden");
    this.overlay.setAttribute("aria-hidden", "true");
    this.enterBtn.blur();
    this.retryBtn.blur();
  }

  isIntroVisible(): boolean {
    return this.introVisible;
  }

  setQuality(level: QualityLevel): void {
    this.qualityBtn.textContent = `画质 · ${level === "high" ? "高" : "低"}`;
    this.qualityBtn.classList.toggle("is-low", level === "low");
    this.qualityBtn.title = `切换画质 (Q) · 当前：${level === "high" ? "高画质" : "低画质"}`;
  }

  setMood(mode: MoodMode): void {
    this.currentMood = mode;
    for (const pill of this.moodPills) {
      const active = pill.dataset.mood === mode;
      pill.classList.toggle("active", active);
      pill.setAttribute("aria-pressed", active ? "true" : "false");
    }
  }

  setZone(zone: string): void {
    if (zone === this.currentZone) return;
    this.currentZone = zone;
    this.zoneEl.textContent = zone;
  }

  setHudVisible(visible: boolean): void {
    if (visible === this.hudVisible) return;
    this.hudVisible = visible;
    this.root.classList.toggle("is-hidden", !visible);
  }

  isHudVisible(): boolean {
    return this.hudVisible;
  }

  toggleHud(): boolean {
    this.setHudVisible(!this.hudVisible);
    return this.hudVisible;
  }

  setActiveViewpoint(id: string | null): void {
    const pills = this.pillsEl.querySelectorAll<HTMLButtonElement>(".vp-pill");
    pills.forEach((pill) => {
      const active = pill.dataset.id === id;
      pill.classList.toggle("active", active);
      pill.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  setActiveInterior(id: string | null): void {
    const pills = this.interiorPillsEl.querySelectorAll<HTMLButtonElement>(".int-pill");
    pills.forEach((pill) => {
      const pid = pill.dataset.interior;
      if (pid === "exit") {
        pill.hidden = !id;
        return;
      }
      const active = pid === id;
      pill.classList.toggle("active", active);
      pill.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  setPortalPrompt(text: string | null): void {
    if (!text) {
      this.portalPromptEl.hidden = true;
      return;
    }
    this.portalPromptEl.textContent = text;
    this.portalPromptEl.hidden = false;
  }

  setMode(mode: "fps" | "free"): void {
    this.root.dataset.mode = mode;
  }

  setLockPrompt(visible: boolean): void {
    if (visible === this.lockPromptVisible) return;
    this.lockPromptVisible = visible;
    this.lockPrompt.classList.toggle("show", visible);
  }

  toggleMinimap(): boolean {
    this.minimapOpen = !this.minimapOpen;
    this.minimapPanel.classList.toggle("collapsed", !this.minimapOpen);
    this.minimapToggleLabel.textContent = this.minimapOpen ? "M 收起" : "M 展开";
    return this.minimapOpen;
  }

  isMinimapOpen(): boolean {
    return this.minimapOpen;
  }

  setPerspective(p: "first" | "third"): void {
    this.perspectiveBtn.textContent = p === "third" ? "第三人称" : "一人称";
    this.perspectiveBtn.classList.toggle("is-third", p === "third");
    this.perspectiveBtn.title = `切换第一/第三人称 (F) · 滚轮缩放距角`;
  }

  setFlightBadge(flying: boolean): void {
    this.setMode(flying ? "free" : "fps");
  }

  showStatusToast(tag: string, title: string, desc: string): void {
    this.checkinToastTag.textContent = tag;
    this.checkinToastTitle.textContent = title;
    this.checkinToastSub.textContent = desc;
    this.checkinToastEl.classList.add("show");
    if (this.toastTimer !== null) window.clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      this.checkinToastEl.classList.remove("show");
      this.toastTimer = null;
    }, 2600);
  }

  setAudioEnabled(enabled: boolean): void {
    this.audioBtn.textContent = `音效 · ${enabled ? "开" : "关"}`;
    this.audioBtn.classList.toggle("is-audio-on", enabled);
    this.audioBtn.title = `环境音效开关 (V) · 当前：${enabled ? "开启" : "静音"}`;
  }

  setCheckinCount(count: number, total: number): void {
    this.checkinStatEl.textContent = `打卡 ${count}/${total}`;
  }

  setFootballScore(score: number): void {
    this.scoreStatEl.textContent = `进球 ${score}`;
  }

  showCheckinToast(label: string, desc: string, count: number, total: number): void {
    this.setCheckinCount(count, total);
    this.checkinToastTag.textContent = count >= total ? `集齐 ${count}/${total}` : `已打卡 ${count}/${total}`;
    this.checkinToastTitle.textContent = count >= total ? `${label} · 校园打卡完成` : label;
    this.checkinToastSub.textContent = desc;
    this.checkinToastEl.classList.add("show");
    if (this.toastTimer !== null) window.clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      this.checkinToastEl.classList.remove("show");
      this.toastTimer = null;
    }, 3400);
  }

  updateMinimap(
    x: number,
    y: number,
    yaw: number,
    freeMode: boolean,
    forceDraw = false,
    checkins?: MinimapCheckinDot[],
    ballPos?: [number, number] | null,
  ): void {
    if (!this.minimapOpen) return;
    const now = performance.now();
    if (!forceDraw && now - this.lastMinimapDraw < 70) return;
    this.lastMinimapDraw = now;
    this.minimap.draw(this.minimapCanvas, { x, y, yaw, freeMode, checkins, ballPos });
  }
}
