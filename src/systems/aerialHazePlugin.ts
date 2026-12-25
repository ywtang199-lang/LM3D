import {
  Color3,
  MaterialPluginBase,
  ShaderLanguage,
  type AbstractEngine,
  type PBRMaterial,
  type Scene,
  type SubMesh,
  type UniformBuffer,
} from "@babylonjs/core";
import { linearFromHex } from "./windowGlassPlugin";

export type AerialHazeMood = "morning" | "sunset" | "dusk";

export interface AerialHazeParams {
  /** Ground-level haze colour (Rayleigh / Mie tint of the three timeperiods). */
  color: Color3;
  /** High-altitude haze colour (upper part of the skyline / far ridges). */
  skyColor: Color3;
  /** Global haze strength multiplier. */
  strength: number;
  /** Radial distance (m) where the haze starts to bite. */
  distStart: number;
  /** Radial distance (m) where the haze saturates. */
  distEnd: number;
  /** Vertical falloff of the low ground fog (1/m). */
  heightFalloff: number;
  /** Radial distance (m) where mat_outer_ground starts to fade into the haze. */
  groundFadeStart: number;
  /** Radial distance (m) where mat_outer_ground is fully merged into the haze. */
  groundFadeEnd: number;
  /** Darkening factor applied to the outer ground while it melts into the haze. */
  groundDarken: number;
}

export interface AerialHazeState extends AerialHazeParams {
  enabled: boolean;
}

/**
 * Per-mood aerial perspective presets.
 * morning: pale sky-cyan haze (#C6DDF0) - towers keep ~55-70% contour,
 *          far ridges melt 75-90% into a continuous ink-wash mountain range.
 * sunset:  warm golden rose haze (#E4B494) - the golden silhouette of the
 *          Changsha skyline.
 * dusk:    deep blue twilight (#2A3956) while the tower windows keep glowing
 *          through the thin mist.
 */
export const AERIAL_HAZE_MOOD_PRESETS: Record<AerialHazeMood, AerialHazeParams> = {
  morning: {
    color: linearFromHex("#C6DDF0"),
    skyColor: linearFromHex("#9FBBD8"),
    strength: 0.88,
    distStart: 130,
    distEnd: 340,
    heightFalloff: 0.032,
    groundFadeStart: 125,
    groundFadeEnd: 280,
    groundDarken: 0.62,
  },
  sunset: {
    color: linearFromHex("#E4B494"),
    skyColor: linearFromHex("#C98F80"),
    strength: 0.96,
    distStart: 125,
    distEnd: 330,
    heightFalloff: 0.03,
    groundFadeStart: 120,
    groundFadeEnd: 265,
    groundDarken: 0.68,
  },
  dusk: {
    color: linearFromHex("#2A3956"),
    skyColor: linearFromHex("#1B2740"),
    strength: 1.0,
    distStart: 122,
    distEnd: 320,
    heightFalloff: 0.034,
    groundFadeStart: 118,
    groundFadeEnd: 250,
    groundDarken: 0.55,
  },
};

/**
 * Per-material aerial haze behaviour.
 * keep: fraction of the original surface contrast that always survives the
 *       haze (towers keep their silhouette, distant ridges almost dissolve).
 * outerGround: mat_outer_ground gets the extra ground fade + darkening that
 *       removes the hard plastic green plateau seam seen from the air.
 */
export interface AerialHazeMaterialOptions {
  keep: number;
  outerGround?: boolean;
}

/**
 * Layered aerial perspective plugin (Babylon 7.54.3 frozen-material safe).
 *
 * Instead of pulling the global scene.fogStart forward (which would grey out
 * the campus itself), this plugin is attached ONLY to the off-campus backdrop
 * materials: the Changsha skyline towers, the three mountain ridges and the
 * outer ground. Inside the campus (0..~130 m) nothing changes at all.
 */
export class SkylineAerialHazePlugin extends MaterialPluginBase {
  private readonly state: AerialHazeState;
  private readonly options: AerialHazeMaterialOptions;

  constructor(
    material: PBRMaterial,
    state: AerialHazeState,
    options: AerialHazeMaterialOptions,
  ) {
    super(material, "SkylineAerialHaze", 196, { CAMPUS_AERIAL_HAZE: true }, true, false);
    this.state = state;
    this.options = options;
    this.registerForExtraEvents = true;
    this._enable(true);
  }

  override isCompatible(shaderLanguage: ShaderLanguage): boolean {
    return shaderLanguage === ShaderLanguage.GLSL;
  }

  override getClassName(): string {
    return "SkylineAerialHazePlugin";
  }

  override getUniforms(): {
    ubo: Array<{ name: string; size?: number; type?: string }>;
  } {
    return {
      ubo: [
        { name: "uHazeParams" },
        { name: "uHazeGround" },
        { name: "uHazeColor" },
        { name: "uHazeSky" },
        { name: "uHazeFlags" },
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
    const on = s.enabled;
    effect.setFloat4(
      "uHazeParams",
      s.distStart,
      s.distEnd,
      s.heightFalloff,
      on ? s.strength : 0,
    );
    effect.setFloat4(
      "uHazeGround",
      s.groundFadeStart,
      s.groundFadeEnd,
      s.groundDarken,
      0,
    );
    effect.setFloat4("uHazeColor", s.color.r, s.color.g, s.color.b, 0);
    effect.setFloat4("uHazeSky", s.skyColor.r, s.skyColor.g, s.skyColor.b, 0);
    effect.setFloat4(
      "uHazeFlags",
      this.options.keep,
      this.options.outerGround ? 1 : 0,
      0,
      0,
    );
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef CAMPUS_AERIAL_HAZE
  uniform vec4 uHazeParams;
  uniform vec4 uHazeGround;
  uniform vec4 uHazeColor;
  uniform vec4 uHazeSky;
  uniform vec4 uHazeFlags;
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(CAMPUS_AERIAL_HAZE) && !defined(UNLIT)
{
  // Radial distance from the campus core and distance to the active camera.
  float hazeR = length(vPositionW.xz);
  float hazeD = length(vPositionW - vEyePosition.xyz);

  // Distance haze (Rayleigh-ish) + a thin low-lying ground mist.
  float hazeDist = smoothstep(uHazeParams.x, uHazeParams.y, max(hazeR, hazeD * 0.78));
  float hazeHeight =
    exp(-max(vPositionW.y, 0.0) * uHazeParams.z) *
    smoothstep(uHazeParams.x - 10.0, uHazeParams.y * 0.62, hazeR);

  float hazeAmount = clamp(max(hazeDist, hazeHeight * 0.88) * uHazeParams.w, 0.0, 1.0);
  // Never dissolve more than (1 - keep) of the surface contrast.
  hazeAmount = min(hazeAmount, max(0.0, 1.0 - uHazeFlags.x));

  float hazeHeightMix = clamp(vPositionW.y / 55.0, 0.0, 1.0);
  vec3 hazeCol = mix(uHazeColor.rgb, uHazeSky.rgb, hazeHeightMix);

  finalDiffuse = mix(finalDiffuse, hazeCol, hazeAmount);

  #ifdef REFLECTION
    finalRadianceScaled = mix(finalRadianceScaled, finalRadianceScaled * hazeCol * 1.4, hazeAmount * 0.55);
  #endif

  // mat_outer_ground: gentle darkening + haze merge kills the plastic green
  // plateau seam at the far edge of the aerial view.
  if (uHazeFlags.y > 0.5) {
    float hazeGroundFade = smoothstep(uHazeGround.x, uHazeGround.y, hazeR);
    vec3 hazeGroundCol = hazeCol * uHazeGround.z;
    finalDiffuse = mix(finalDiffuse, hazeGroundCol, hazeGroundFade * 0.88);
  }
}
#endif
`,
    };
  }
}

export interface AerialHazeController {
  readonly materials: Set<PBRMaterial>;
  /** Apply a built-in mood preset. */
  setMood(mood: AerialHazeMood): void;
  /** Apply explicit (already interpolated) parameters. */
  setParams(params: AerialHazeParams): void;
  setEnabled(enabled: boolean): void;
  isEnabled(): boolean;
  dispose(): void;
}

/**
 * Attach SkylineAerialHazePlugin to the off-campus backdrop materials ONLY.
 * The campus interior materials (0..130 m) are never touched.
 */
export function attachAerialHaze(
  backdropMaterials: Iterable<{ material: PBRMaterial; options: AerialHazeMaterialOptions }>,
  initialMood: AerialHazeMood = "morning",
): AerialHazeController {
  const preset = AERIAL_HAZE_MOOD_PRESETS[initialMood];
  const state: AerialHazeState = {
    color: preset.color.clone(),
    skyColor: preset.skyColor.clone(),
    strength: preset.strength,
    distStart: preset.distStart,
    distEnd: preset.distEnd,
    heightFalloff: preset.heightFalloff,
    groundFadeStart: preset.groundFadeStart,
    groundFadeEnd: preset.groundFadeEnd,
    groundDarken: preset.groundDarken,
    enabled: true,
  };
  const attached = new Set<PBRMaterial>();

  for (const entry of backdropMaterials) {
    const mat = entry.material;
    if (!mat || attached.has(mat)) continue;
    const existing = mat.pluginManager?.getPlugin("SkylineAerialHaze");
    if (!existing) {
      new SkylineAerialHazePlugin(mat, state, entry.options);
    }
    attached.add(mat);
  }

  return {
    materials: attached,
    setMood(mood: AerialHazeMood): void {
      const next = AERIAL_HAZE_MOOD_PRESETS[mood];
      if (!next) return;
      state.color.copyFrom(next.color);
      state.skyColor.copyFrom(next.skyColor);
      state.strength = next.strength;
      state.distStart = next.distStart;
      state.distEnd = next.distEnd;
      state.heightFalloff = next.heightFalloff;
      state.groundFadeStart = next.groundFadeStart;
      state.groundFadeEnd = next.groundFadeEnd;
      state.groundDarken = next.groundDarken;
    },
    setParams(params: AerialHazeParams): void {
      state.color.copyFrom(params.color);
      state.skyColor.copyFrom(params.skyColor);
      state.strength = params.strength;
      state.distStart = params.distStart;
      state.distEnd = params.distEnd;
      state.heightFalloff = params.heightFalloff;
      state.groundFadeStart = params.groundFadeStart;
      state.groundFadeEnd = params.groundFadeEnd;
      state.groundDarken = params.groundDarken;
    },
    setEnabled(enabled: boolean): void {
      state.enabled = enabled;
    },
    isEnabled(): boolean {
      return state.enabled;
    },
    dispose(): void {
      state.enabled = false;
      state.strength = 0;
      attached.clear();
    },
  };
}
