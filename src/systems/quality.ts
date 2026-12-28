import {
  Material,
  RenderTargetTexture,
  type AbstractMesh,
  type Camera,
  type DefaultRenderingPipeline,
  type DirectionalLight,
  type Engine,
  type Observer,
  type Scene,
  type ShadowGenerator,
  type SSAO2RenderingPipeline,
} from "@babylonjs/core";

export type QualityLevel = "high" | "low";

export interface QualityPipelines {
  camera: Camera;
  ssao: SSAO2RenderingPipeline | null;
  postFx: DefaultRenderingPipeline | null;
  onPipelineChange?: () => void;
}

/**
 * Identify desktop/mobile integrated GPUs while explicitly excluding software rasterizers
 * (SwiftShader/llvmpipe) so headless CI tests get deterministic discrete-high behavior.
 */
export function detectIntegratedGpu(engine: Engine): boolean {
  try {
    const renderer = engine.getGlInfo()?.renderer ?? "";
    if (/SwiftShader|llvmpipe|Software/i.test(renderer)) return false;
    return /Intel.*(UHD|Iris|HD Graphics)|Radeon(?:\(TM\))?\s+(?:Graphics|Vega|\d{3,4}M\b)|Mali-|Adreno|Apple GPU/i.test(renderer);
  } catch {
    return false;
  }
}

export class QualityManager {
  private level: QualityLevel = "high";
  private alwaysCasters: AbstractMesh[] = [];
  private highOnlyCasters: AbstractMesh[] = [];
  private onChange?: (level: QualityLevel) => void;
  private pipelines: QualityPipelines | null = null;
  private readonly isIntegratedGpu: boolean;
  private ssaoAttached = false;
  private postFxAttached = false;
  private adaptiveSsaoOff = false;
  private adaptiveDprCap: number | null = null;
  private emaFrameMs = 16.6;
  private slowAccum = 0;
  private fastAccum = 0;
  private transitionEpoch = 0;
  private savedHotSwap: Map<Material, boolean> | null = null;
  private hotSwapRestoreObserver: Observer<Scene> | null = null;

  constructor(
    private readonly engine: Engine,
    private readonly scene: Scene,
    private readonly sun: DirectionalLight,
    private readonly shadowGenerator: ShadowGenerator,
    onChange?: (level: QualityLevel) => void,
    pipelines?: QualityPipelines,
  ) {
    this.onChange = onChange;
    this.pipelines = pipelines ?? null;
    this.isIntegratedGpu = detectIntegratedGpu(engine);
    if (this.pipelines?.ssao) {
      this.ssaoAttached = true;
    }
    if (this.pipelines?.postFx) {
      this.postFxAttached = true;
    }
    this.apply();
  }

  getLevel(): QualityLevel {
    return this.level;
  }

  isIntegrated(): boolean {
    return this.isIntegratedGpu;
  }

  getMirrorMinRefreshMs(): number {
    return this.isIntegratedGpu ? 65 : 42;
  }

  setShadowCasters(always: AbstractMesh[], highOnly: AbstractMesh[]): void {
    this.alwaysCasters = always;
    this.highOnlyCasters = highOnly;
    this.applyShadowState();
  }

  getDprCap(): number {
    // Bound the full-resolution MRT and post-processing surfaces on large displays.
    const canvas = this.engine.getRenderingCanvas();
    const pixels = (canvas?.clientWidth || window.innerWidth) * (canvas?.clientHeight || window.innerHeight);
    const budget = this.isIntegratedGpu ? 1600 * 900 : 1920 * 1080;
    const maxDpr = this.level === "low" ? 1 : this.isIntegratedGpu ? 1.25 : 1.5;
    const baseCap = Math.min(maxDpr, Math.sqrt(budget / Math.max(1, pixels)));
    return this.adaptiveDprCap !== null ? Math.min(baseCap, this.adaptiveDprCap) : baseCap;
  }

  setLevel(level: QualityLevel): QualityLevel {
    if (level !== "high" && level !== "low") return this.level;
    if (this.level === level) return this.level;
    this.level = level;
    this.adaptiveSsaoOff = false;
    this.adaptiveDprCap = null;
    this.slowAccum = 0;
    this.fastAccum = 0;
    this.emaFrameMs = 16.6;
    this.apply();
    this.onChange?.(this.level);
    return this.level;
  }

  toggle(): QualityLevel {
    return this.setLevel(this.level === "high" ? "low" : "high");
  }

  apply(): void {
    const epoch = ++this.transitionEpoch;
    const prevShadow = this.sun.shadowEnabled;
    if (!this.savedHotSwap) {
      this.savedHotSwap = new Map();
    }
    if (this.hotSwapRestoreObserver) {
      this.scene.onAfterRenderObservable.remove(this.hotSwapRestoreObserver);
      this.hotSwapRestoreObserver = null;
    }
    // Prevent Babylon from drawing stale SHADOWPCF0 / PREPASS shaders against an unbound
    // depth/shadow sampler during frames where the new quality shaders are compiling or switching.
    for (const mat of this.scene.materials) {
      if (!mat) continue;
      if (!this.savedHotSwap.has(mat)) {
        this.savedHotSwap.set(mat, mat.allowShaderHotSwapping);
      }
      mat.allowShaderHotSwapping = false;
    }
    this.applyResolution();
    this.applyShadowState();
    this.applyPipelines();
    if (this.sun.shadowEnabled !== prevShadow) {
      this.scene.resetCachedMaterial();
      for (const mat of this.scene.materials) {
        if (!mat) continue;
        try {
          mat.markAsDirty(Material.AllDirtyFlag);
        } catch {
          // Ignore disposed or custom shader materials.
        }
      }
      for (const mesh of this.scene.meshes) {
        if (!mesh || !mesh.subMeshes) continue;
        for (const sm of mesh.subMeshes) {
          sm.resetDrawCache();
        }
      }
    }
    // Wait several rendered frames (never synchronously inside executeWhenReady) so every
    // visible subMesh has swapped off stale SHADOWPCF0 effects before restoring hot-swap.
    let framesLeft = 8;
    this.hotSwapRestoreObserver = this.scene.onAfterRenderObservable.add(() => {
      if (epoch !== this.transitionEpoch) return;
      if (framesLeft > 0) {
        framesLeft--;
        return;
      }
      if (!this.scene.isReady()) return;
      if (this.hotSwapRestoreObserver) {
        this.scene.onAfterRenderObservable.remove(this.hotSwapRestoreObserver);
        this.hotSwapRestoreObserver = null;
      }
      if (this.savedHotSwap) {
        for (const [mat, prev] of this.savedHotSwap) {
          if (!mat || !this.scene.materials.includes(mat)) continue;
          mat.allowShaderHotSwapping = prev;
        }
        this.savedHotSwap = null;
      }
    });
  }

  /**
   * Gentle hysteresis frame-time guard for "high" mode only:
   * - Slow (> 21.5 ms for 1.8 s): detach SSAO2 first, then lower DPR cap to 1.0.
   * - Fast (< 13.8 ms for 4.0 s): restore DPR cap first, then re-attach SSAO2 (discrete GPUs).
   * Dead-zone of 7.7 ms eliminates oscillation; never calls scene.freezeActiveMeshes().
   */
  updateFrameBudget(rawDtSec: number): void {
    if (this.level !== "high") return;
    if (typeof document !== "undefined" && document.visibilityState !== "visible") return;
    const dt = Math.min(Math.max(rawDtSec, 0.001), 0.25);
    const frameMs = dt * 1000;
    this.emaFrameMs = this.emaFrameMs * 0.9 + frameMs * 0.1;

    if (this.emaFrameMs > 21.5) {
      this.slowAccum += dt;
      this.fastAccum = 0;
      if (this.slowAccum >= 1.8) {
        this.slowAccum = 0;
        if (this.pipelines?.ssao && !this.isIntegratedGpu && !this.adaptiveSsaoOff) {
          this.adaptiveSsaoOff = true;
          this.applyPipelines();
        } else if (this.adaptiveDprCap === null || this.adaptiveDprCap > 1.0) {
          this.adaptiveDprCap = 1.0;
          this.applyResolution();
        }
      }
    } else if (this.emaFrameMs < 13.8) {
      this.fastAccum += dt;
      this.slowAccum = 0;
      if (this.fastAccum >= 4.0) {
        this.fastAccum = 0;
        if (this.adaptiveDprCap !== null) {
          this.adaptiveDprCap = null;
          this.applyResolution();
        } else if (this.adaptiveSsaoOff && !this.isIntegratedGpu && this.pipelines?.ssao) {
          this.adaptiveSsaoOff = false;
          this.applyPipelines();
        }
      }
    } else {
      this.slowAccum = Math.max(0, this.slowAccum - dt * 0.5);
      this.fastAccum = Math.max(0, this.fastAccum - dt * 0.5);
    }
  }

  private applyPipelines(): void {
    if (!this.pipelines) return;
    const high = this.level === "high";
    const mgr = this.scene.postProcessRenderPipelineManager;
    const { camera, ssao, postFx } = this.pipelines;

    // Keep CAMPUS_POSTFX permanently attached so ACES tone mapping, 33^3 daylight LUT,
    // and autoClear remain 100% consistent across high <-> low toggles (no grey flash/trails).
    if (postFx) {
      if (!this.postFxAttached) {
        mgr.attachCamerasToRenderPipeline(postFx.name, camera);
        this.postFxAttached = true;
      }
      postFx.imageProcessingEnabled = true;
      postFx.fxaaEnabled = true;
      postFx.bloomEnabled = high;
      postFx.sharpenEnabled = high;
    }
    this.scene.autoClear = true;

    const wantSsao = Boolean(ssao && high && !this.isIntegratedGpu && !this.adaptiveSsaoOff);
    if (ssao && wantSsao !== this.ssaoAttached) {
      if (wantSsao) {
        this.scene.enablePrePassRenderer?.();
        mgr.attachCamerasToRenderPipeline(ssao.name, camera);
      } else {
        mgr.detachCamerasFromRenderPipeline(ssao.name, camera);
        this.scene.disablePrePassRenderer?.();
      }
      this.ssaoAttached = wantSsao;
      this.pipelines.onPipelineChange?.();
    }
  }

  refreshResolution(): void {
    this.applyResolution();
  }

  private applyResolution(): void {
    const dpr = Math.min(window.devicePixelRatio || 1, this.getDprCap());
    this.engine.setHardwareScalingLevel(1 / Math.max(0.5, dpr));
    this.engine.resize();
  }

  private applyShadowState(): void {
    const high = this.level === "high";
    this.scene.shadowsEnabled = high;
    this.sun.shadowEnabled = high;
    const shadowMap = this.shadowGenerator.getShadowMap();
    if (!shadowMap) return;
    shadowMap.renderList = [];
    if (!high) {
      shadowMap.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
      return;
    }
    const list = shadowMap.renderList;
    for (const mesh of this.alwaysCasters) {
      if (mesh.isDisposed()) continue;
      list.push(mesh);
    }
    for (const mesh of this.highOnlyCasters) {
      if (mesh.isDisposed()) continue;
      list.push(mesh);
    }
    this.invalidateShadows();
  }

  invalidateShadows(): void {
    const map = this.shadowGenerator.getShadowMap();
    if (!map) return;
    map.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
    map.resetRefreshCounter();
  }

  getShadowCasterCount(): number {
    const map = this.shadowGenerator.getShadowMap();
    return map?.renderList?.length ?? 0;
  }
}
