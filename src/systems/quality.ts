import {
  RenderTargetTexture,
  type AbstractMesh,
  type Camera,
  type DefaultRenderingPipeline,
  type DirectionalLight,
  type Engine,
  type Scene,
  type ShadowGenerator,
  type SSAO2RenderingPipeline,
} from "@babylonjs/core";

export type QualityLevel = "high" | "low";

export interface QualityPipelines {
  camera: Camera;
  ssao: SSAO2RenderingPipeline | null;
  postFx: DefaultRenderingPipeline | null;
}

export class QualityManager {
  private level: QualityLevel = "high";
  private alwaysCasters: AbstractMesh[] = [];
  private highOnlyCasters: AbstractMesh[] = [];
  private onChange?: (level: QualityLevel) => void;
  private pipelines: QualityPipelines | null = null;
  private pipelinesAttached = true;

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
    this.apply();
  }

  getLevel(): QualityLevel {
    return this.level;
  }

  setShadowCasters(always: AbstractMesh[], highOnly: AbstractMesh[]): void {
    this.alwaysCasters = always;
    this.highOnlyCasters = highOnly;
    this.applyShadowState();
  }

  getDprCap(): number {
    return this.level === "high" ? 2.0 : 1.0;
  }

  setLevel(level: QualityLevel): QualityLevel {
    if (level !== "high" && level !== "low") return this.level;
    if (this.level === level) return this.level;
    this.level = level;
    this.apply();
    this.onChange?.(this.level);
    return this.level;
  }

  toggle(): QualityLevel {
    return this.setLevel(this.level === "high" ? "low" : "high");
  }

  apply(): void {
    this.applyResolution();
    this.applyShadowState();
    this.applyPipelines();
  }

  private applyPipelines(): void {
    if (!this.pipelines) return;
    const high = this.level === "high";
    if (high === this.pipelinesAttached) return;
    const mgr = this.scene.postProcessRenderPipelineManager;
    if (high) {
      if (this.pipelines.ssao) {
        mgr.attachCamerasToRenderPipeline(this.pipelines.ssao.name, this.pipelines.camera);
      }
      if (this.pipelines.postFx) {
        mgr.attachCamerasToRenderPipeline(this.pipelines.postFx.name, this.pipelines.camera);
      }
    } else {
      if (this.pipelines.ssao) {
        mgr.detachCamerasFromRenderPipeline(this.pipelines.ssao.name, this.pipelines.camera);
      }
      if (this.pipelines.postFx) {
        mgr.detachCamerasFromRenderPipeline(this.pipelines.postFx.name, this.pipelines.camera);
      }
    }
    this.pipelinesAttached = high;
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
    this.sun.shadowEnabled = high;
    const shadowMap = this.shadowGenerator.getShadowMap();
    if (!shadowMap) return;
    shadowMap.renderList = [];
    if (!high) return;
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
