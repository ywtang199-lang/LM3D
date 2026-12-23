import {
  MaterialPluginBase,
  PBRMaterial,
  ShaderLanguage,
  type AbstractEngine,
  type Scene,
  type SubMesh,
  type UniformBuffer,
} from "@babylonjs/core";

interface WindSharedState {
  time: number;
  amplitude: number;
  enabled: boolean;
}

/**
 * Lightweight GPU vertex sway plugin for outdoor alpha-cutout foliage materials.
 * - Babylon 7.54.3 frozen-material safe: declares permanent defines, skips Material UBO
 *   (omits size/type in getUniforms so uniforms register directly on Effect), sets
 *   registerForExtraEvents = true before _enable(true), and updates uWindTime/uWindAmp
 *   unconditionally via hardBindForSubMesh -> subMesh.effect.
 * - Works with static meshes, InstancedMesh, and EXT_mesh_gpu_instancing thin instances
 *   because displacement runs at CUSTOM_VERTEX_UPDATE_WORLDPOS after instancesVertex.
 * - Locks roots/planters bolted at local y <= 0.45 m.
 */
export class FoliageWindPlugin extends MaterialPluginBase {
  private readonly state: WindSharedState;

  constructor(material: PBRMaterial, state: WindSharedState) {
    super(
      material,
      "FoliageWind",
      190,
      { FOLIAGE_WIND_ATTACHED: true, FOLIAGE_WIND: true },
      true,
      false,
    );
    this.state = state;
    this.registerForExtraEvents = true;
    this._enable(true);
  }

  override isCompatible(shaderLanguage: ShaderLanguage): boolean {
    return shaderLanguage === ShaderLanguage.GLSL;
  }

  override getClassName(): string {
    return "FoliageWindPlugin";
  }

  override getUniforms(): {
    ubo: Array<{ name: string; size?: number; type?: string }>;
  } {
    // Omit size/type so Babylon skips adding these to the frozen Material UBO
    // while still registering them on the Effect uniform list.
    return {
      ubo: [{ name: "uWindTime" }, { name: "uWindAmp" }],
    };
  }

  override hardBindForSubMesh(
    _uniformBuffer: UniformBuffer,
    _scene: Scene,
    _engine: AbstractEngine,
    subMesh: SubMesh,
  ): void {
    const effect = subMesh.effect;
    if (!effect) return;
    effect.setFloat("uWindTime", this.state.time);
    effect.setFloat("uWindAmp", this.state.enabled ? this.state.amplitude : 0.0);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "vertex") return null;
    return {
      CUSTOM_VERTEX_DEFINITIONS: `
#ifdef FOLIAGE_WIND_ATTACHED
  uniform float uWindTime;
  uniform float uWindAmp;
#endif
`,
      CUSTOM_VERTEX_UPDATE_WORLDPOS: `
#if defined(FOLIAGE_WIND_ATTACHED) && defined(FOLIAGE_WIND)
  if (uWindAmp > 0.0001) {
    // Lock near-ground roots, stems, and planter bases firmly in place.
    float windH = clamp((positionUpdated.y - 0.45) * 0.45, 0.0, 1.4);
    float windPhase = dot(worldPos.xz, vec2(0.31, 0.23)) + positionUpdated.y * 0.42;
    float windGust = sin(uWindTime * 0.55 + dot(worldPos.xz, vec2(0.045, 0.032))) * 0.35 + 0.65;
    float swayX = sin(uWindTime * 1.35 + windPhase) * 0.032
                + sin(uWindTime * 2.90 + windPhase * 1.7) * 0.011;
    float swayZ = cos(uWindTime * 1.15 + windPhase * 0.8) * 0.024
                + cos(uWindTime * 2.40 + windPhase * 1.3) * 0.009;
    worldPos.xz += vec2(swayX, swayZ) * windH * windGust * uWindAmp;
    vPositionW = worldPos.xyz;
  }
#endif
`,
    };
  }
}

export interface FoliageWindController {
  readonly materials: Set<PBRMaterial>;
  update(dt: number): void;
  setEnabled(enabled: boolean): void;
  isEnabled(): boolean;
  setAmplitude(amplitude: number): void;
  getTime(): number;
  dispose(): void;
}

/**
 * Attach shared GPU vertex wind sway to the supplied exterior leaf PBR materials only.
 * Never iterates scene.materials or touches walls, glass, water, or interior materials.
 */
export function attachFoliageWind(
  leafMaterials: Iterable<PBRMaterial>,
  defaultAmplitude = 1.0,
): FoliageWindController {
  const state: WindSharedState = {
    time: 0,
    amplitude: defaultAmplitude,
    enabled: true,
  };
  const attached = new Set<PBRMaterial>();

  for (const mat of leafMaterials) {
    if (!mat || attached.has(mat)) continue;
    const existing = mat.pluginManager?.getPlugin("FoliageWind");
    if (!existing) {
      new FoliageWindPlugin(mat, state);
    }
    attached.add(mat);
  }

  return {
    materials: attached,
    update(dt: number): void {
      if (!state.enabled) return;
      const step = Math.min(Math.max(dt, 0), 0.1);
      state.time += step;
    },
    setEnabled(enabled: boolean): void {
      state.enabled = enabled;
    },
    isEnabled(): boolean {
      return state.enabled;
    },
    setAmplitude(amplitude: number): void {
      state.amplitude = Math.max(0, amplitude);
    },
    getTime(): number {
      return state.time;
    },
    dispose(): void {
      state.enabled = false;
      state.amplitude = 0;
      attached.clear();
    },
  };
}
