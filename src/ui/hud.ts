import { isMoodMode, type MoodMode } from "../systems/atmosphere";
import type { QualityLevel } from "../systems/quality";
import type { Vec3Tuple } from "../world/coords";
import type { Viewpoint } from "../world/layout";
import { MinimapRenderer, minimapClientToBlender, type MinimapCheckinDot } from "./minimap";

export interface QuickDestination {
  readonly id: string;
  readonly tag: string;
  readonly label: string;
  readonly interiorId?: string;
  readonly posB?: Vec3Tuple;
  readonly lookAtB?: Vec3Tuple;
}

export const QUICK_DESTINATIONS: readonly QuickDestination[] = [
  { id: "piano", tag: "琴", label: "报告厅黑钢琴", interiorId: "auditorium" },
  { id: "gym_bball", tag: "馆", label: "体育馆 2F 投篮", interiorId: "gym" },
  {
    id: "outdoor_bball",
    tag: "篮",
    label: "室外蓝红球场",
    posB: [-15.2, -31.6, 0.944],
    lookAtB: [-15.2, -26.34, 3.95],
  },
  {
    id: "rostrum_pa",
    tag: "播",
    label: "海鸥翼主席台广播",
    posB: [-94.6, -17.0, 4.34],
    lookAtB: [-72.0, -12.0, 3.6],
  },
  {
    id: "football",
    tag: "足",
    label: "绿茵足球场",
    posB: [-54.5, -18.0, 0.92],
    lookAtB: [-54.5, 4.0, 1.8],
  },
  {
    id: "deer_garden",
    tag: "鹿",
    label: "鹿苑凉亭喂鹿",
    posB: [91.2, -33.2, 0.06],
    lookAtB: [91.2, -28.0, 1.8],
  },
  { id: "classroom_study", tag: "课", label: "教室黑板自习", interiorId: "classroom" },
  { id: "canteen_food", tag: "食", label: "食堂湘味点餐", interiorId: "canteen" },
  {
    id: "morning_koi",
    tag: "鱼",
    label: "晨池喂锦鲤",
    posB: [2.0, 44.0, 0.0],
    lookAtB: [5.5, 45.5, 0.5],
  },
  {
    id: "bike_shed",
    tag: "车",
    label: "单车棚骑行",
    posB: [52.5, -81.0, 0.0],
    lookAtB: [52.5, -85.4, 1.2],
  },
];

export interface HudCallbacks {
  onEnter: () => void;
  onRetry: () => void;
  onQualityToggle: () => void;
  onViewpoint: (id: string) => void;
  onMoodSelect: (mode: MoodMode) => void;
  onInteriorSelect: (id: string | null) => void;
  onMinimapTeleport?: (x: number, y: number) => void;
  onQuickDestination?: (dest: QuickDestination) => void;
  onOverlayChange?: (open: boolean) => void;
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
  <div class="hud" id="campus-hud" data-mode="fps" data-overlay-open="false">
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
        <button id="btn-menu" class="hud-pill-btn glass" type="button" title="打开菜单与操作指引">
          <span class="hud-pill-icon" aria-hidden="true">☰</span>
          <span>菜单</span>
        </button>
        <button id="btn-hud-exit" class="hud-pill-btn hud-exit-btn glass" type="button" hidden title="返回校园室外 (E)">
          <span>返回室外</span>
        </button>
      </div>
    </div>

    <div class="hud-top-right">
      <button type="button" class="hud-pill-btn hud-map-btn glass" id="btn-minimap" title="打开校园互动地图与快捷导航 (M)">
        <span class="minimap-dot" aria-hidden="true"></span>
        <span>地图</span>
        <kbd class="hud-pill-kbd" id="minimap-toggle-label">M</kbd>
      </button>
    </div>

    <div class="hud-modal-overlay" id="menu-overlay" hidden aria-hidden="true">
      <div class="hud-modal-backdrop" data-close-overlay="menu"></div>
      <aside class="menu-drawer glass" id="menu-panel" role="dialog" aria-modal="true" aria-label="校园菜单与操作指引">
        <div class="drawer-header">
          <div class="drawer-title-wrap">
            <div class="drawer-title">校园菜单 · 设置与指引</div>
            <div class="drawer-sub">画质、时段光影、漫游按键与自由玩法一览</div>
          </div>
          <button type="button" class="drawer-close" id="btn-menu-close" aria-label="关闭菜单">✕</button>
        </div>
        <div class="drawer-body">
          <section class="menu-section">
            <div class="menu-section-title">漫游设置与实时状态</div>
            <div class="menu-stats-grid">
              <span class="stat"><span class="stat-label">FPS</span><span class="stat-value" id="stat-fps">--</span></span>
              <span class="stat"><span class="stat-label">三角面</span><span class="stat-value" id="stat-tris">--</span></span>
              <span class="checkin-stat" id="stat-checkin" title="校园打卡进度">打卡 0/10</span>
              <span class="score-stat" id="stat-score" title="足球场进球数 (G 射门 / B 重置)">进球 0</span>
            </div>
            <div class="menu-controls-row">
              <button id="btn-quality" class="btn-chip" type="button" title="切换画质 (Q)">画质 · 高</button>
              <button id="btn-perspective" class="btn-chip" type="button" title="切换第一/第三人称 (F)">一人称</button>
              <button id="btn-audio" class="btn-chip" type="button" title="环境音效开关 (V)">音效 · 关</button>
            </div>
            <div class="menu-mood-row">
              <span class="menu-label">时段光影</span>
              <div class="mood-switch" role="group" aria-label="时段光影">
                <button class="mood-pill" type="button" data-mood="morning" aria-pressed="true" title="晴朗上午 (T)">上午</button>
                <button class="mood-pill" type="button" data-mood="sunset" aria-pressed="false" title="金色夕阳 (T)">夕阳</button>
                <button class="mood-pill" type="button" data-mood="dusk" aria-pressed="false" title="校园黄昏 (T)">黄昏</button>
              </div>
              <kbd class="mood-key" title="切换时段 (T)">T</kbd>
            </div>
          </section>

          <section class="menu-section">
            <div class="menu-section-title">操作与自由玩法指引</div>
            <div class="guide-grid">
              <div class="guide-card">
                <div class="guide-card-title">基础漫游与视角</div>
                <div class="guide-list">
                  <div class="guide-item"><kbd>WASD</kbd><span>移动 / 飞行方向</span></div>
                  <div class="guide-item"><kbd>Shift</kbd><span>奔跑 / 飞行加速</span></div>
                  <div class="guide-item"><kbd>Space</kbd><span>跳跃 · 双击起飞 / 降落（C 下降）</span></div>
                  <div class="guide-item"><kbd>M</kbd><span>打开校园地图（直达所有室场与观景点）</span></div>
                  <div class="guide-item"><kbd>E</kbd><span>互动（钢琴 / 广播台 / 进出室内）</span></div>
                  <div class="guide-item"><kbd>F</kbd><span>切换第一 / 第三人称（滚轮调距）</span></div>
                  <div class="guide-item"><kbd>T / V / R</kbd><span>切换时段 / 音效开关 / 返回校门</span></div>
                  <div class="guide-item"><kbd>H / 1-7</kbd><span>隐藏界面 / 快捷观景点</span></div>
                </div>
              </div>
              <div class="guide-card">
                <div class="guide-card-title">自由校园玩法</div>
                <div class="guide-list">
                  <div class="guide-item"><kbd>钢琴</kbd><span>报告厅舞台按 E 弹奏或自动演奏，离厅仍有隔墙余韵</span></div>
                  <div class="guide-item"><kbd>篮球</kbd><span>体育馆 2F 与室外 4 场：按住 G 蓄力瞄准甜区，篮下暴扣，B 取球</span></div>
                  <div class="guide-item"><kbd>广播</kbd><span>海鸥翼主席台讲台按 E 点歌、播校园钟声、改巨幅 LED 标语</span></div>
                  <div class="guide-item"><kbd>足球</kbd><span>绿茵场靠近带球，G 射门 / Shift+G 抽射 / B 回中圈</span></div>
                  <div class="guide-item"><kbd>P 拍照</kbd><span>随时打开校园明信片相机，4 款胶片滤镜加盖校徽邮戳并保存相册</span></div>
                  <div class="guide-item"><kbd>教室</kbd><span>麓问楼 2F 教室可在黑板涂鸦留言、开番茄钟与窗外轻雨白噪声</span></div>
                  <div class="guide-item"><kbd>食堂</kbd><span>一楼湘味窗口选菜打饭，端上不锈钢餐盘并在热气腾腾的餐桌入座</span></div>
                  <div class="guide-item"><kbd>慢生活</kbd><span>晨池按 E 喂锦鲤、鹿苑投喂鹿饼抽签、单车棚按 E 推车骑行（G 按铃）</span></div>
                </div>
              </div>
              <div class="guide-card">
                <div class="guide-card-title">手机触屏（支持横屏 / 竖屏）</div>
                <div class="guide-list">
                  <div class="guide-item"><kbd>左手</kbd><span>左下虚拟摇杆控制移动</span></div>
                  <div class="guide-item"><kbd>右手</kbd><span>右半屏滑动转向，右下键奔跑 / 跳跃 / 互动</span></div>
                  <div class="guide-item"><kbd>去哪里</kbd><span>点右上角「地图」一键直达室内、球场与观景点</span></div>
                </div>
              </div>
            </div>
          </section>
        </div>
      </aside>
    </div>

    <div class="hud-modal-overlay" id="map-overlay" hidden aria-hidden="true">
      <div class="hud-modal-backdrop" data-close-overlay="map"></div>
      <aside class="map-modal glass" id="minimap-panel" role="dialog" aria-modal="true" aria-label="校园互动地图与目的地导航">
        <div class="map-modal-header">
          <div class="map-modal-title-wrap">
            <span class="minimap-dot" aria-hidden="true"></span>
            <span class="map-modal-title">校园地图 · 去哪里</span>
            <span class="map-modal-tip">点地图任意位置或右侧地标即可直达</span>
          </div>
          <button type="button" class="drawer-close" id="btn-map-close" aria-label="关闭地图">✕</button>
        </div>
        <div class="map-modal-body" id="minimap-body">
          <div class="map-canvas-col">
            <div class="minimap-canvas-wrap">
              <canvas id="minimap-canvas" width="480" height="400" title="点击小地图任意位置传送"></canvas>
              <span class="minimap-north" aria-hidden="true">N</span>
            </div>
            <div class="map-legend">
              <span><i class="leg-dot leg-self"></i>当前位置</span>
              <span><i class="leg-dot leg-checkin"></i>打卡点</span>
              <span><i class="leg-dot leg-act"></i>自由玩法</span>
            </div>
          </div>
          <div class="map-nav-col">
            <div class="map-nav-section">
              <div class="viewpoint-title">自由玩法直达 <span class="viewpoint-tip">一键传送</span></div>
              <div class="viewpoint-pills" id="activity-pills"></div>
            </div>
            <div class="map-nav-section">
              <div class="viewpoint-title">室内漫游 <span class="viewpoint-tip">门前按 E</span></div>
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
            <div class="map-nav-section">
              <div class="viewpoint-title">特色观景点 <span class="viewpoint-tip">数字键 1-7</span></div>
              <div class="viewpoint-pills" id="viewpoint-pills"></div>
            </div>
          </div>
        </div>
      </aside>
    </div>

    <div class="portal-prompt glass" id="portal-prompt" hidden></div>
    <div class="checkin-toast glass" id="checkin-toast" role="status" aria-live="polite">
      <span class="checkin-toast-tag" id="checkin-toast-tag">已打卡 1/8</span>
      <span id="checkin-toast-title">主校门</span>
      <span class="checkin-toast-sub" id="checkin-toast-sub"></span>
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
        <div class="intro-foot">左上「菜单」查看操作与设置 · 右上「地图」一键直达全校室内与玩法</div>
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
  private readonly menuBtn: HTMLButtonElement;
  private readonly hudExitBtn: HTMLButtonElement;
  private readonly menuOverlay: HTMLElement;
  private readonly mapOverlay: HTMLElement;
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
  private readonly activityPillsEl: HTMLElement;
  private readonly pillsEl: HTMLElement;
  private readonly interiorPillsEl: HTMLElement;
  private readonly portalPromptEl: HTMLElement;
  private readonly moodPills: HTMLButtonElement[];
  private readonly minimapToggleLabel: HTMLElement;
  private readonly minimapCanvas: HTMLCanvasElement;
  private readonly lockPrompt: HTMLElement;
  private readonly minimap = new MinimapRenderer();
  private introVisible = true;
  private minimapOpen = false;
  private menuOpen = false;
  private hudVisible = true;
  private lockPromptVisible = false;
  private currentMood: MoodMode = "morning";
  private currentZone = "";
  private lastMinimapDraw = 0;
  private lastMinimapState: Parameters<MinimapRenderer["draw"]>[1] | null = null;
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
    this.menuBtn = root.querySelector<HTMLButtonElement>("#btn-menu")!;
    this.hudExitBtn = root.querySelector<HTMLButtonElement>("#btn-hud-exit")!;
    this.menuOverlay = root.querySelector<HTMLElement>("#menu-overlay")!;
    this.mapOverlay = root.querySelector<HTMLElement>("#map-overlay")!;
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
    this.activityPillsEl = root.querySelector<HTMLElement>("#activity-pills")!;
    this.pillsEl = root.querySelector<HTMLElement>("#viewpoint-pills")!;
    this.interiorPillsEl = root.querySelector<HTMLElement>("#interior-pills")!;
    this.portalPromptEl = root.querySelector<HTMLElement>("#portal-prompt")!;
    this.moodPills = Array.from(root.querySelectorAll<HTMLButtonElement>(".mood-pill"));
    this.minimapToggleLabel = root.querySelector<HTMLElement>("#minimap-toggle-label")!;
    this.minimapCanvas = root.querySelector<HTMLCanvasElement>("#minimap-canvas")!;
    this.lockPrompt = root.querySelector<HTMLElement>("#lock-prompt")!;

    this.activityPillsEl.innerHTML = QUICK_DESTINATIONS.map(
      (dest) =>
        `<button class="vp-pill act-pill" type="button" data-activity="${dest.id}"><kbd>${dest.tag}</kbd><span>${dest.label}</span></button>`,
    ).join("");

    this.pillsEl.innerHTML = viewpoints
      .map(
        (vp, i) =>
          `<button class="vp-pill" type="button" data-id="${vp.id}" aria-pressed="false"><kbd>${i + 1}</kbd><span>${vp.label}</span></button>`,
      )
      .join("");

    this.activityPillsEl.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".act-pill");
      if (!target) return;
      const dest = QUICK_DESTINATIONS.find((d) => d.id === target.dataset.activity);
      target.blur();
      if (!dest) return;
      this.setMinimapOpen(false);
      if (this.callbacks.onQuickDestination) {
        this.callbacks.onQuickDestination(dest);
      } else if (dest.interiorId) {
        this.callbacks.onInteriorSelect(dest.interiorId);
      } else if (dest.posB && this.callbacks.onMinimapTeleport) {
        this.callbacks.onMinimapTeleport(dest.posB[0], dest.posB[1]);
      }
    });

    this.pillsEl.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".vp-pill");
      if (!target) return;
      const id = target.dataset.id;
      target.blur();
      if (id) {
        this.setMinimapOpen(false);
        this.callbacks.onViewpoint(id);
      }
    });

    this.interiorPillsEl.addEventListener("click", (e) => {
      const target = (e.target as HTMLElement).closest<HTMLButtonElement>(".int-pill");
      if (!target) return;
      const id = target.dataset.interior;
      target.blur();
      this.setMinimapOpen(false);
      this.callbacks.onInteriorSelect(id === "exit" ? null : (id ?? null));
    });

    this.hudExitBtn.addEventListener("click", () => {
      this.hudExitBtn.blur();
      this.callbacks.onInteriorSelect(null);
    });

    this.menuBtn.addEventListener("click", () => {
      this.menuBtn.blur();
      this.toggleMenu();
    });
    root.querySelector<HTMLButtonElement>("#btn-menu-close")?.addEventListener("click", () => {
      this.setMenuOpen(false);
    });
    root.querySelector<HTMLButtonElement>("#btn-map-close")?.addEventListener("click", () => {
      this.setMinimapOpen(false);
    });
    root.querySelectorAll<HTMLElement>("[data-close-overlay]").forEach((el) => {
      el.addEventListener("click", () => {
        if (el.dataset.closeOverlay === "menu") this.setMenuOpen(false);
        else this.setMinimapOpen(false);
      });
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
      if (pt) {
        this.setMinimapOpen(false);
        this.callbacks.onMinimapTeleport(pt[0], pt[1]);
      }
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

  private syncOverlayFlag(): void {
    const anyOpen = this.menuOpen || this.minimapOpen;
    this.root.dataset.overlayOpen = anyOpen ? "true" : "false";
    this.callbacks.onOverlayChange?.(anyOpen);
  }

  isAnyOverlayOpen(): boolean {
    return this.menuOpen || this.minimapOpen;
  }

  isMenuOpen(): boolean {
    return this.menuOpen;
  }

  setMenuOpen(open: boolean): boolean {
    if (this.introVisible && open) return false;
    if (open && this.minimapOpen) {
      this.minimapOpen = false;
      this.mapOverlay.classList.remove("open");
      this.mapOverlay.hidden = true;
      this.mapOverlay.setAttribute("aria-hidden", "true");
    }
    this.menuOpen = open;
    this.menuOverlay.hidden = !open;
    this.menuOverlay.classList.toggle("open", open);
    this.menuOverlay.setAttribute("aria-hidden", open ? "false" : "true");
    this.menuBtn.classList.toggle("is-active", open);
    this.syncOverlayFlag();
    return this.menuOpen;
  }

  toggleMenu(): boolean {
    return this.setMenuOpen(!this.menuOpen);
  }

  setMinimapOpen(open: boolean): boolean {
    if (this.introVisible && open) return false;
    if (open && this.menuOpen) {
      this.menuOpen = false;
      this.menuOverlay.classList.remove("open");
      this.menuOverlay.hidden = true;
      this.menuOverlay.setAttribute("aria-hidden", "true");
      this.menuBtn.classList.remove("is-active");
    }
    this.minimapOpen = open;
    this.mapOverlay.hidden = !open;
    this.mapOverlay.classList.toggle("open", open);
    this.mapOverlay.setAttribute("aria-hidden", open ? "false" : "true");
    this.minimapToggleLabel.textContent = open ? "关闭" : "M";
    if (open && this.lastMinimapState) {
      this.minimap.draw(this.minimapCanvas, this.lastMinimapState);
    }
    this.syncOverlayFlag();
    return this.minimapOpen;
  }

  closeOverlays(): boolean {
    if (!this.menuOpen && !this.minimapOpen) return false;
    if (this.menuOpen) this.setMenuOpen(false);
    if (this.minimapOpen) this.setMinimapOpen(false);
    return true;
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
    if (!visible) this.closeOverlays();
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
    this.hudExitBtn.hidden = !id;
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

  private portalText: string | null | undefined;

  setPortalPrompt(text: string | null): void {
    if (this.portalText === text) return;
    this.portalText = text;
    if (!text) {
      this.portalPromptEl.hidden = true;
      this.portalPromptEl.classList.remove("is-visible");
      return;
    }
    if (this.portalPromptEl.textContent !== text) {
      this.portalPromptEl.textContent = text;
    }
    this.portalPromptEl.hidden = false;
    this.portalPromptEl.classList.add("is-visible");
  }

  setMode(mode: "fps" | "free"): void {
    this.root.dataset.mode = mode;
  }

  setLockPrompt(visible: boolean): void {
    const effective = visible && !this.menuOpen && !this.minimapOpen;
    if (effective === this.lockPromptVisible) return;
    this.lockPromptVisible = effective;
    this.lockPrompt.classList.toggle("show", effective);
  }

  toggleMinimap(): boolean {
    return this.setMinimapOpen(!this.minimapOpen);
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
    this.lastMinimapState = { x, y, yaw, freeMode, checkins, ballPos };
    if (!this.minimapOpen) return;
    const now = performance.now();
    if (!forceDraw && now - this.lastMinimapDraw < 70) return;
    this.lastMinimapDraw = now;
    this.minimap.draw(this.minimapCanvas, this.lastMinimapState);
  }
}
