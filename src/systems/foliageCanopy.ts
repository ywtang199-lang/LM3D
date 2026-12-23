import {
  Color3,
  MaterialPluginBase,
  PBRMaterial,
  ShaderLanguage,
  Vector3,
  type AbstractEngine,
  type Scene,
  type SubMesh,
  type UniformBuffer,
} from "@babylonjs/core";

interface CanopySharedState {
  sunDir: Vector3;
  sssColor: Color3;
  sssIntensity: number;
  wrapStrength: number;
  mipAlphaBoost: number;
  enabled: boolean;
}

/**
 * Lightweight single-sun foliage optical plugin (0 extra textures, 0 extra passes):
 * - Injects UV-derivative mip alpha compensation at CUSTOM_FRAGMENT_UPDATE_ALBEDO
 *   (before ALPHATEST discard; uses only vAlbedoUV and alpha, never normalW).
 * - Injects single-sun backlit translucency (SSS) and soft wrap diffuse at
 *   CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION (priority 195, after CampusIrradiance 180).
 * - Babylon 7.54.3 frozen-material safe via permanent define, omitted size/type in
 *   getUniforms(), registerForExtraEvents = true before _enable(true), and
 *   hardBindForSubMesh -> subMesh.effect.
 */
export class FoliageCanopyPlugin extends MaterialPluginBase {
  private readonly state: CanopySharedState;
  private readonly mat: PBRMaterial;
  private readonly fallbackTexSize: number;

  constructor(material: PBRMaterial, state: CanopySharedState, fallbackTexSize = 256.0) {
    super(material, "FoliageCanopy", 195, { FOLIAGE_CANOPY_ATTACHED: true }, true, false);
    this.mat = material;
    this.state = state;
    this.fallbackTexSize = fallbackTexSize;
    this.registerForExtraEvents = true;
    this._enable(true);
  }

  override isCompatible(shaderLanguage: ShaderLanguage): boolean {
    return shaderLanguage === ShaderLanguage.GLSL;
  }

  override getClassName(): string {
    return "FoliageCanopyPlugin";
  }

  override getUniforms(): {
    ubo: Array<{ name: string; size?: number; type?: string }>;
  } {
    return {
      ubo: [
        { name: "uCanopySunDir" },
        { name: "uCanopySssColor" },
        { name: "uCanopyParams" },
      ],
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
    const s = this.state;
    const texW = this.mat.albedoTexture?.getSize?.().width ?? 0;
    const texSize = texW > 0 ? Math.max(128, Math.min(1024, texW)) : this.fallbackTexSize;
    effect.setVector3("uCanopySunDir", s.sunDir);
    effect.setColor3("uCanopySssColor", s.sssColor);
    effect.setFloat4(
      "uCanopyParams",
      s.enabled ? s.sssIntensity : 0.0,
      s.enabled ? s.wrapStrength : 0.0,
      texSize,
      s.enabled ? s.mipAlphaBoost : 0.0,
    );
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef FOLIAGE_CANOPY_ATTACHED
  uniform vec3 uCanopySunDir;
  uniform vec3 uCanopySssColor;
  uniform vec4 uCanopyParams;
#endif
`,
      CUSTOM_FRAGMENT_UPDATE_ALBEDO: `
#if defined(FOLIAGE_CANOPY_ATTACHED) && defined(ALBEDO) && defined(ALPHATEST)
  vec2 canopyDx = dFdx(vAlbedoUV) * uCanopyParams.z;
  vec2 canopyDy = dFdy(vAlbedoUV) * uCanopyParams.z;
  float canopyFootprint = max(dot(canopyDx, canopyDx), dot(canopyDy, canopyDy));
  float canopyMip = clamp(0.5 * log2(max(canopyFootprint, 1.0)), 0.0, 4.0);
  alpha *= 1.0 + canopyMip * uCanopyParams.w;
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(FOLIAGE_CANOPY_ATTACHED) && !defined(UNLIT)
  if (uCanopyParams.x > 0.0001 || uCanopyParams.y > 0.0001) {
    vec3 canopyL = normalize(uCanopySunDir);
    vec3 canopyV = normalize(viewDirectionW);
    vec3 canopyN = normalize(normalW);
    float backAlign = pow(clamp(dot(canopyV, -canopyL), 0.0, 1.0), 3.0);
    float leafThin = 0.35 + 0.65 * clamp(1.0 - abs(dot(canopyN, canopyL)), 0.0, 1.0);
    float skyOpen = clamp((canopyN.y + 0.65) * 0.75, 0.25, 1.0);
    vec3 leafTint = surfaceAlbedo * vec3(1.18, 1.28, 0.58);
    vec3 sssTerm = leafTint * uCanopySssColor * (backAlign * leafThin * skyOpen * uCanopyParams.x);
    float wrapLit = clamp((dot(canopyN, canopyL) + 0.48) / 1.48, 0.0, 1.0);
    vec3 wrapTerm = surfaceAlbedo * uCanopySssColor * (wrapLit * skyOpen * uCanopyParams.y);
    finalDiffuse += sssTerm + wrapTerm;
  }
#endif
`,
    };
  }
}

export interface FoliageCanopyController {
  readonly materials: Set<PBRMaterial>;
  setSunAndMood(
    sunDirToSun: Vector3,
    sssColor: Color3,
    sssIntensity: number,
    wrapStrength: number,
  ): void;
  setEnabled(enabled: boolean): void;
  isEnabled(): boolean;
  dispose(): void;
}

/**
 * Attach FoliageCanopyPlugin to outdoor alpha-cutout leaf PBR materials only
 * BEFORE mat.freeze(). Also enables specular AA (and GL_OES_standard_derivatives).
 */
export function attachFoliageCanopy(
  leafMaterials: Iterable<PBRMaterial>,
  mipAlphaBoost = 0.11,
): FoliageCanopyController {
  const state: CanopySharedState = {
    sunDir: new Vector3(-0.46, 0.73, 0.51).normalize(),
    sssColor: new Color3(1.0, 0.96, 0.74),
    sssIntensity: 0.52,
    wrapStrength: 0.14,
    mipAlphaBoost,
    enabled: true,
  };
  const attached = new Set<PBRMaterial>();

  for (const mat of leafMaterials) {
    if (!mat || attached.has(mat)) continue;
    mat.enableSpecularAntiAliasing = true;
    const existing = mat.pluginManager?.getPlugin("FoliageCanopy");
    if (!existing) {
      new FoliageCanopyPlugin(mat, state, 256.0);
    }
    attached.add(mat);
  }

  return {
    materials: attached,
    setSunAndMood(
      sunDirToSun: Vector3,
      sssColor: Color3,
      sssIntensity: number,
      wrapStrength: number,
    ): void {
      if (sunDirToSun.lengthSquared() > 1e-6) {
        state.sunDir.copyFrom(sunDirToSun).normalize();
      }
      state.sssColor.copyFrom(sssColor);
      state.sssIntensity = Math.max(0, sssIntensity);
      state.wrapStrength = Math.max(0, wrapStrength);
    },
    setEnabled(enabled: boolean): void {
      state.enabled = enabled;
    },
    isEnabled(): boolean {
      return state.enabled;
    },
    dispose(): void {
      state.enabled = false;
      state.sssIntensity = 0;
      state.wrapStrength = 0;
      attached.clear();
    },
  };
}
