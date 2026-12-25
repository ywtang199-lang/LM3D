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
  /** Overall animation gain of the surface shimmer / silk glints. */
  shimmerStrength: number;
  /** Monotonic seconds, drives the analytic silk ripple. */
  time: number;
  /** South Main Gate reflecting pool (Babylon z > 0): deep basalt mirror water. */
  southShallowColor: Color3;
  southDeepColor: Color3;
  southRippleDistort: number;
  southReflectionBoost: number;
  /** North Qinyuan morning pond (Babylon z < 0): shallow emerald-brown water. */
  northShallowColor: Color3;
  northDeepColor: Color3;
  northRippleDistort: number;
  northReflectionBoost: number;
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
 * - V3 Track B: the two ponds are fully differentiated from the native
 *   vPositionW.z > 0 split - the south gate pool becomes a razor sharp deep
 *   basalt mirror, the north Qinyuan pond keeps a clear emerald-brown tint.
 * - Analytic "silk" ripple driven by uPondParams.w keeps the surface alive even
 *   where the mirror reflection is intentionally left undistorted.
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
        { name: "uPondRipple" },
        { name: "uPondSouthShallow" },
        { name: "uPondSouthDeep" },
        { name: "uPondNorthShallow" },
        { name: "uPondNorthDeep" },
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
      mirror?.gammaSpace ? 1.0 : 0.0,
      s.shimmerStrength,
      s.time,
    );
    effect.setFloat4(
      "uPondRipple",
      s.southRippleDistort,
      s.northRippleDistort,
      s.southReflectionBoost,
      s.northReflectionBoost,
    );
    effect.setColor3("uPondSouthShallow", s.southShallowColor);
    effect.setColor3("uPondSouthDeep", s.southDeepColor);
    effect.setColor3("uPondNorthShallow", s.northShallowColor);
    effect.setColor3("uPondNorthDeep", s.northDeepColor);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef POND_WATER_ATTACHED
  uniform sampler2D uPondMirrorSampler;
  uniform mat4 uPondMirrorMatrix;
  uniform vec4 uPondParams;
  uniform vec4 uPondRipple;
  uniform vec3 uPondSouthShallow;
  uniform vec3 uPondSouthDeep;
  uniform vec3 uPondNorthShallow;
  uniform vec3 uPondNorthDeep;
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(POND_WATER_ATTACHED) && !defined(UNLIT)
  {
    vec3 pondN = normalize(normalW);
    vec3 pondV = normalize(viewDirectionW);

    // V3 Track B: native split of the two ponds (south gate z>0, north Qinyuan z<0).
    float pondIsSouth = step(0.0, vPositionW.z);

    // Analytical shoreline distance field for south Gate Pool and north Morning Pond (Babylon coords)
    float edgeDist;
    if (pondIsSouth > 0.5) {
      edgeDist = min(6.0 - abs(vPositionW.x + 1.5), 9.5 - abs(vPositionW.z - 64.0));
    } else {
      vec2 ne = (vPositionW.xz - vec2(-5.0, -45.5)) / vec2(5.1, 7.9);
      edgeDist = (1.0 - length(ne)) * 6.0;
    }
    float depthFactor = smoothstep(0.0, 1.65, max(edgeDist, 0.0));
    float pondEdgeFade = smoothstep(0.0, 0.35, max(edgeDist, 0.0));
    // South mirror pool: deep contact AO along the coping; north pond keeps the softer rim.
    float rimAO = mix(
      mix(0.76, 1.0, pondEdgeFade),
      mix(0.62, 1.0, pondEdgeFade),
      pondIsSouth
    );

    vec3 pondShallow = mix(uPondNorthShallow, uPondSouthShallow, pondIsSouth);
    vec3 pondDeep = mix(uPondNorthDeep, uPondSouthDeep, pondIsSouth);
    float pondDistort = mix(uPondRipple.y, uPondRipple.x, pondIsSouth);
    float pondReflBoost = mix(uPondRipple.w, uPondRipple.z, pondIsSouth);

    // Dielectric Schlick Fresnel (water IOR = 1.333 -> F0 = 0.02)
    float ndotv = clamp(dot(pondN, pondV), 0.0, 1.0);
    float pondFresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 5.0);

    // Analytic "silk" ripple: a slow travelling wave field that keeps both ponds
    // alive even where the mirror reflection is intentionally razor sharp.
    vec2 pondRp = vPositionW.xz;
    float pondSilk =
      0.55 * sin(dot(pondRp, vec2(0.83, 0.56)) * 1.35 + uPondParams.w * 0.85) +
      0.32 * cos(dot(pondRp, vec2(-0.47, 0.88)) * 1.05 - uPondParams.w * 0.62) +
      0.16 * sin(dot(pondRp, vec2(0.21, -0.98)) * 2.55 + uPondParams.w * 1.35);

    // Overhead scrolling ripple caustic/refraction shimmer keeps top-down views clearly alive
    float rippleShimmer = dot(pondN.xz, vec2(0.78, 0.62));
    vec3 waterBody = mix(pondShallow, pondDeep, depthFactor) * rimAO;
    waterBody *= 1.0 + rippleShimmer * (0.34 * uPondParams.z);
    waterBody *= 1.0 + pondSilk * (0.05 * uPondParams.z);
    finalDiffuse = mix(finalDiffuse, waterBody, 0.84) +
                   pondShallow * (max(rippleShimmer, 0.0) * 0.42 * uPondParams.z);

    #ifdef REFLECTION
      finalIrradiance *= mix(0.72, 0.46, depthFactor) * rimAO;
      if (uPondParams.x > 0.5) {
        vec3 pondProj = vec3(uPondMirrorMatrix * (view * vec4(vPositionW, 1.0)));
        vec2 mirrorUV = pondProj.xy / max(pondProj.z, 1e-4);
        mirrorUV.y = 1.0 - mirrorUV.y;
        mirrorUV = clamp(mirrorUV + pondN.xz * pondDistort, vec2(0.003), vec2(0.997));
        vec3 mirrorCol = texture2D(uPondMirrorSampler, mirrorUV).rgb;
        if (uPondParams.y > 0.5) {
          mirrorCol = toLinearSpace(mirrorCol);
        }
        // South gate pool: crisp architectural mirror. North pond: softer, greener.
        float reflMix = clamp(pondFresnel * pondReflBoost + mix(0.18, 0.30, pondIsSouth), 0.18, 0.96);
        finalRadianceScaled = mix(finalRadianceScaled * 0.48, mirrorCol * 0.96, reflMix);
        #ifdef CLEARCOAT
          clearcoatOut.finalClearCoatRadianceScaled *= mix(0.50, 0.20, reflMix);
        #endif
      } else {
        finalRadianceScaled *= mix(0.45, 0.92, pondFresnel);
      }
    #endif

    // Travelling silvery sky glint: a real reflecting pool always carries a
    // moving specular sheen; it also guarantees visible surface motion.
    float pondGlint = pow(max(pondSilk, 0.0), 3.0);
    finalEmissive += vec3(0.60, 0.68, 0.80) * pondGlint * (0.055 * uPondParams.z) *
                      (1.0 - 0.35 * depthFactor);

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
    shimmerStrength: 1.0,
    time: 0,
    southShallowColor: new Color3(0.018, 0.034, 0.042),
    southDeepColor: new Color3(0.008, 0.014, 0.02),
    southRippleDistort: 0.0075,
    southReflectionBoost: 1.55,
    northShallowColor: new Color3(0.045, 0.072, 0.042),
    northDeepColor: new Color3(0.022, 0.04, 0.028),
    northRippleDistort: 0.012,
    northReflectionBoost: 1.45,
  };
}
