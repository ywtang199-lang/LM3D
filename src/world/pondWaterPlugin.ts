import {
  Color3,
  MaterialPluginBase,
  Matrix,
  PBRMaterial,
  ShaderLanguage,
  type AbstractEngine,
  type MirrorTexture,
  type RenderTargetTexture,
  type Scene,
  type SmartArray,
  type SubMesh,
  type UniformBuffer,
} from "@babylonjs/core";

export interface PondWaterState {
  mirrorTexture: MirrorTexture | null;
  mirrorActive: boolean;
  rippleDistort: number;
  shallowColor: Color3;
  deepColor: Color3;
  shimmerStrength: number;
}

/**
 * Dielectric architectural pond water plugin decoupling MirrorTexture from
 * material.reflectionTexture so campus_sky.hdr IBL stays permanently bound
 * with zero shader recompilations when entering/leaving pool proximity.
 *
 * Features (0 DepthRenderer, 0 extra scene passes):
 * - Projects MirrorTexture with Babylon's native REFLECTIONMAP_PROJECTION matrix
 *   perturbed by animated normalW.xz ripples and gamma-space conversion safety.
 * - Analytical world-space pool-edge distance field for the south Gate Pool
 *   (Babylon [-1.5, 0.09, 64.0], half 6.0 x 9.5 m) and north Morning Pond
 *   (Babylon [-5.0, 0.12, -45.5], ellipse 5.1 x 7.9 m) driving shallow/deep tint
 *   and shoreline contact AO.
 * - Dielectric Schlick Fresnel (IOR = 1.333, F0 = 0.02) blending mirror reflection
 *   with HDRI IBL + gentle overhead ripple shimmer.
 */
export class PondWaterPlugin extends MaterialPluginBase {
  readonly state: PondWaterState;
  private readonly identity = Matrix.Identity();

  constructor(material: PBRMaterial, state: PondWaterState) {
    super(material, "PondWater", 198, { POND_WATER_ATTACHED: true }, true, false);
    this.state = state;
    this.registerForExtraEvents = true;
    this._enable(true);
  }

  override isCompatible(shaderLanguage: ShaderLanguage): boolean {
    return shaderLanguage === ShaderLanguage.GLSL;
  }

  override getClassName(): string {
    return "PondWaterPlugin";
  }

  override hasRenderTargetTextures(): boolean {
    return Boolean(this.state.mirrorActive && this.state.mirrorTexture);
  }

  override fillRenderTargetTextures(renderTargets: SmartArray<RenderTargetTexture>): void {
    if (this.state.mirrorActive && this.state.mirrorTexture) {
      renderTargets.push(this.state.mirrorTexture);
    }
  }

  override isReadyForSubMesh(): boolean {
    if (!this.state.mirrorActive || !this.state.mirrorTexture) return true;
    return this.state.mirrorTexture.isReady();
  }

  override getSamplers(samplers: string[]): void {
    samplers.push("uPondMirrorSampler");
  }

  override getUniforms(): {
    ubo: Array<{ name: string; size?: number; type?: string }>;
  } {
    return {
      ubo: [
        { name: "uPondMirrorMatrix" },
        { name: "uPondParams" },
        { name: "uPondShallowColor" },
        { name: "uPondDeepColor" },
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
    const mirror = s.mirrorTexture;
    const ready = Boolean(s.mirrorActive && mirror && mirror.isReady());
    if (mirror) {
      // Always bind the existing MirrorTexture reference when allocated to keep the
      // sampler unit valid in WebGL2; it is only re-rendered when mirrorActive is true.
      effect.setTexture("uPondMirrorSampler", mirror);
      effect.setMatrix("uPondMirrorMatrix", mirror.getReflectionTextureMatrix());
    } else {
      effect.setMatrix("uPondMirrorMatrix", this.identity);
    }
    effect.setFloat4(
      "uPondParams",
      ready ? 1.0 : 0.0,
      s.rippleDistort,
      mirror?.gammaSpace ? 1.0 : 0.0,
      s.shimmerStrength,
    );
    effect.setColor3("uPondShallowColor", s.shallowColor);
    effect.setColor3("uPondDeepColor", s.deepColor);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef POND_WATER_ATTACHED
  uniform sampler2D uPondMirrorSampler;
  uniform mat4 uPondMirrorMatrix;
  uniform vec4 uPondParams;
  uniform vec3 uPondShallowColor;
  uniform vec3 uPondDeepColor;
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(POND_WATER_ATTACHED) && !defined(UNLIT)
  {
    vec3 pondN = normalize(normalW);
    vec3 pondV = normalize(viewDirectionW);
    // Analytical shoreline distance field for south Gate Pool and north Morning Pond (Babylon coords)
    float edgeDist;
    if (vPositionW.z > 0.0) {
      edgeDist = min(6.0 - abs(vPositionW.x + 1.5), 9.5 - abs(vPositionW.z - 64.0));
    } else {
      vec2 ne = (vPositionW.xz - vec2(-5.0, -45.5)) / vec2(5.1, 7.9);
      edgeDist = (1.0 - length(ne)) * 6.0;
    }
    float depthFactor = smoothstep(0.0, 1.65, max(edgeDist, 0.0));
    float rimAO = mix(0.76, 1.0, smoothstep(0.0, 0.35, max(edgeDist, 0.0)));

    // Dielectric Schlick Fresnel (water IOR = 1.333 -> F0 = 0.02)
    float ndotv = clamp(dot(pondN, pondV), 0.0, 1.0);
    float pondFresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 5.0);

    // Overhead scrolling ripple caustic/refraction shimmer keeps top-down views clearly alive
    float rippleShimmer = dot(pondN.xz, vec2(0.78, 0.62));
    vec3 waterBody = mix(uPondShallowColor, uPondDeepColor, depthFactor) * rimAO;
    waterBody *= 1.0 + rippleShimmer * (0.34 * uPondParams.w);
    finalDiffuse = mix(finalDiffuse, waterBody, 0.84) +
                   uPondShallowColor * (max(rippleShimmer, 0.0) * 0.42 * uPondParams.w);

    #ifdef REFLECTION
      finalIrradiance *= mix(0.72, 0.46, depthFactor) * rimAO;
      if (uPondParams.x > 0.5) {
        vec3 pondProj = vec3(uPondMirrorMatrix * (view * vec4(vPositionW, 1.0)));
        vec2 mirrorUV = pondProj.xy / max(pondProj.z, 1e-4);
        mirrorUV.y = 1.0 - mirrorUV.y;
        mirrorUV = clamp(mirrorUV + pondN.xz * uPondParams.y, vec2(0.003), vec2(0.997));
        vec3 mirrorCol = texture2D(uPondMirrorSampler, mirrorUV).rgb;
        if (uPondParams.z > 0.5) {
          mirrorCol = toLinearSpace(mirrorCol);
        }
        float reflMix = clamp(pondFresnel * 1.45 + 0.18, 0.18, 0.94);
        finalRadianceScaled = mix(finalRadianceScaled * 0.48, mirrorCol * 0.96, reflMix);
        #ifdef CLEARCOAT
          clearcoatOut.finalClearCoatRadianceScaled *= mix(0.50, 0.20, reflMix);
        #endif
      } else {
        finalRadianceScaled *= mix(0.45, 0.92, pondFresnel);
      }
    #endif

    alpha = clamp(mix(0.72, 0.94, depthFactor) + pondFresnel * 0.18, 0.68, 0.96);
  }
#endif
`,
    };
  }
}

export function createPondWaterState(): PondWaterState {
  return {
    mirrorTexture: null,
    mirrorActive: false,
    rippleDistort: 0.016,
    shallowColor: new Color3(0.06, 0.22, 0.28),
    deepColor: new Color3(0.02, 0.09, 0.17),
    shimmerStrength: 1.0,
  };
}
