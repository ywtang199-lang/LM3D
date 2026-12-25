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

export type WindowGlassMood = "morning" | "sunset" | "dusk";

export interface WindowGlassParams {
  /**
   * Room-seed threshold. A classroom counts as "lit" when its deterministic
   * seed is greater than this value, so 0.82 -> ~18% lit, 0.58 -> ~42%,
   * 0.30 -> ~70% (dusk study-light sea).
   */
  litThreshold: number;
  /** Emissive strength of the interior lamp bands. */
  litIntensity: number;
  /** Virtual room depth (meters) used by the analytical parallax interior. */
  interiorDepth: number;
  /** Global gain of the analytical interior contribution. */
  interiorGain: number;
  /** Warm interior lamp colour (morning 5600K / sunset 4200K / dusk 3600K). */
  warmColor: Color3;
  /** Secondary interior lamp colour (dusk 4800K) for per-room variation. */
  coolColor: Color3;
  /** Grazing-angle sky / sunset reflection tint. */
  skyTint: Color3;
  /** Strength of the grazing-angle sky reflection tinting. */
  skyReflection: number;
}

export interface WindowGlassState extends WindowGlassParams {
  enabled: boolean;
}

function srgbChannel(c: number): number {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

/** sRGB hex -> linear-space Color3 (shader works in linear space). */
export function linearFromHex(hex: string): Color3 {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16) / 255;
  const g = parseInt(h.slice(2, 4), 16) / 255;
  const b = parseInt(h.slice(4, 6), 16) / 255;
  return new Color3(srgbChannel(r), srgbChannel(g), srgbChannel(b));
}

/**
 * Per-mood presets for the campus window glass.
 * morning: ~18% of classrooms show a faint 5600K cool-white tube.
 * sunset:  ~42% of classrooms show a warm 4200K lamp + molten gold reflection.
 * dusk:    ~70% of classrooms show the warm study-light sea (3600K/4800K mix).
 */
export const WINDOW_GLASS_MOOD_PRESETS: Record<WindowGlassMood, WindowGlassParams> = {
  morning: {
    litThreshold: 0.82,
    litIntensity: 0.22,
    interiorDepth: 2.4,
    interiorGain: 0.62,
    warmColor: linearFromHex("#EDF4FF"),
    coolColor: linearFromHex("#F2F8FF"),
    skyTint: linearFromHex("#C7DCF2"),
    skyReflection: 0.55,
  },
  sunset: {
    litThreshold: 0.58,
    litIntensity: 0.62,
    interiorDepth: 2.45,
    interiorGain: 0.74,
    warmColor: linearFromHex("#FFE2B0"),
    coolColor: linearFromHex("#FFD699"),
    skyTint: linearFromHex("#FFC08A"),
    skyReflection: 0.72,
  },
  dusk: {
    litThreshold: 0.3,
    litIntensity: 1.15,
    interiorDepth: 2.6,
    interiorGain: 0.9,
    warmColor: linearFromHex("#FFBE70"),
    coolColor: linearFromHex("#FFE7C2"),
    skyTint: linearFromHex("#5E76AE"),
    skyReflection: 0.44,
  },
};

/**
 * Architectural window glass plugin (Babylon 7.54.3 frozen-material safe).
 *
 * Features (0 new textures, 0 new triangles, 0 extra render passes):
 * - Deterministic world-space classroom cell hash drives per-window interior
 *   brightness, venetian blind height and lamp on/off state, so no two
 *   neighbouring windows read the same ("no more one-size-fits-all glass").
 * - Analytical parallax interior: the view ray is refracted into a virtual
 *   room 2.4 m behind the pane, revealing a warm grey wall, a ceiling with
 *   two fluorescent tube bands and venetian blinds that shift with the camera.
 * - Dielectric Schlick Fresnel (IOR 1.52 -> F0 0.04) balances the face-on
 *   interior depth against the grazing-angle sky / sunset reflection.
 * - Three-timeperiod study-light sea driven by AtmosphereController.
 */
export class CampusWindowGlassPlugin extends MaterialPluginBase {
  private readonly state: WindowGlassState;

  constructor(material: PBRMaterial, state: WindowGlassState) {
    super(material, "CampusWindowGlass", 192, { CAMPUS_WINDOW_GLASS: true }, true, false);
    this.state = state;
    this.registerForExtraEvents = true;
    this._enable(true);
  }

  override isCompatible(shaderLanguage: ShaderLanguage): boolean {
    return shaderLanguage === ShaderLanguage.GLSL;
  }

  override getClassName(): string {
    return "CampusWindowGlassPlugin";
  }

  override getUniforms(): {
    ubo: Array<{ name: string; size?: number; type?: string }>;
  } {
    return {
      ubo: [
        { name: "uWinParams" },
        { name: "uWinWarmColor" },
        { name: "uWinCoolColor" },
        { name: "uWinSkyTint" },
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
      "uWinParams",
      s.litThreshold,
      on ? s.litIntensity : 0,
      s.interiorDepth,
      on ? s.interiorGain : 0,
    );
    effect.setFloat4("uWinWarmColor", s.warmColor.r, s.warmColor.g, s.warmColor.b, 0);
    effect.setFloat4("uWinCoolColor", s.coolColor.r, s.coolColor.g, s.coolColor.b, 0);
    effect.setFloat4("uWinSkyTint", s.skyTint.r, s.skyTint.g, s.skyTint.b, s.skyReflection);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef CAMPUS_WINDOW_GLASS
  uniform vec4 uWinParams;
  uniform vec4 uWinWarmColor;
  uniform vec4 uWinCoolColor;
  uniform vec4 uWinSkyTint;
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(CAMPUS_WINDOW_GLASS) && !defined(UNLIT)
{
  vec3 winN = normalize(normalW);
  vec3 winV = normalize(viewDirectionW);
  float winNdV = clamp(dot(winN, winV), 0.0, 1.0);

  // ---- Facade frame: winU runs along the wall, winUp is world up ----
  vec3 winUp = vec3(0.0, 1.0, 0.0);
  vec3 winURaw = cross(winUp, winN);
  float winULen = length(winURaw);
  vec3 winU = winULen > 1e-4 ? winURaw / winULen : vec3(1.0, 0.0, 0.0);
  vec3 winDepth = cross(winU, winUp);

  // ---- Deterministic classroom cell (bay 3.6 m x floor 3.75 m) ----
  // The four cell hashes are blended bilinearly so a window pane never shows a
  // hard cell seam; the resulting field varies smoothly along the facade.
  float winUCoord = dot(vPositionW, winU) / 3.6;
  float winVCoord = vPositionW.y / 3.75;
  float winSalt = floor(dot(vPositionW, winDepth) / 3.6);
  vec2 winCell = floor(vec2(winUCoord, winVCoord));
  vec2 winFrac = vec2(winUCoord, winVCoord) - winCell;
  float winH00 = fract(sin(dot(winCell, vec2(127.1, 311.7)) + winSalt * 0.731) * 43758.5453);
  float winH10 = fract(sin(dot(winCell + vec2(1.0, 0.0), vec2(127.1, 311.7)) + winSalt * 0.731) * 43758.5453);
  float winH01 = fract(sin(dot(winCell + vec2(0.0, 1.0), vec2(127.1, 311.7)) + winSalt * 0.731) * 43758.5453);
  float winH11 = fract(sin(dot(winCell + vec2(1.0, 1.0), vec2(127.1, 311.7)) + winSalt * 0.731) * 43758.5453);
  float winSeed = mix(mix(winH00, winH10, winFrac.x), mix(winH01, winH11, winFrac.x), winFrac.y);
  winSeed = clamp((winSeed - 0.5) * 1.75 + 0.5, 0.0, 1.0);
  float winVariant = fract(winSeed * 7.31 + winSalt * 0.117);

  // ---- Analytical parallax interior (virtual room behind the pane) ----
  vec3 winPerp = winV - winN * winNdV;
  float winTravel = uWinParams.z / max(winNdV, 0.3);
  vec2 winRoom = vec2(dot(winPerp, winU), dot(winPerp, winUp)) * winTravel / 1.15;
  winRoom += vec2(winSeed * 6.7, winVariant * 4.3);

  float winCeil = smoothstep(0.16, 0.44, winRoom.y) * (1.0 - smoothstep(0.76, 1.04, winRoom.y));
  float winTubes = winCeil *
    (0.48 + 0.52 * smoothstep(0.12, 0.88, abs(fract(winRoom.x * 1.4 + winSeed * 3.7) - 0.5) * 2.0));
  float winBlindTop = -0.72 + winVariant * 1.28;
  float winBlind = (1.0 - smoothstep(winBlindTop - 0.05, winBlindTop + 0.05, winRoom.y)) * step(-1.35, winRoom.y);
  float winSlat = 0.56 + 0.44 * smoothstep(0.24, 0.5, abs(fract(winRoom.y * 8.0 + winSeed * 2.3) - 0.5));

  vec3 winWall = vec3(0.115, 0.108, 0.098);
  vec3 winInterior = mix(winWall, winWall * winSlat * 1.45, winBlind);
  winInterior += uWinCoolColor.rgb * winTubes * 0.42;

  // ---- Three-timeperiod study lights ----
  float winLit = step(uWinParams.x, winSeed);
  vec3 winLamp = mix(uWinWarmColor.rgb, uWinCoolColor.rgb, step(0.58, winVariant));
  float winLampGlow = winLit * uWinParams.y * (0.28 + 0.72 * winTubes);
  winInterior += winLamp * winLampGlow;

  // ---- Dielectric Schlick Fresnel (glass IOR 1.52 -> F0 = 0.04) ----
  float winFresnel = clamp(0.04 + 0.96 * pow(1.0 - winNdV, 4.2), 0.04, 0.95);
  vec3 winGlassTint = mix(vec3(0.8, 0.87, 0.94), uWinSkyTint.rgb, 0.3);
  vec3 winInteriorCol = winInterior * winGlassTint;
  float winInteriorMix = (1.0 - winFresnel) * 0.88 * uWinParams.w;
  finalDiffuse = mix(finalDiffuse, finalDiffuse * 0.58 + winInteriorCol, winInteriorMix);

  #ifdef REFLECTION
    finalRadianceScaled = mix(
      finalRadianceScaled,
      finalRadianceScaled * uWinSkyTint.rgb,
      winFresnel * uWinSkyTint.a
    );
    finalRadianceScaled *= mix(1.0, 1.18, winFresnel);
  #endif

  // The window light sea itself is emissive so it survives the ACES tone map.
  finalEmissive += winLamp * winLit * uWinParams.y * (0.18 + 0.82 * winTubes) * 0.95;
}
#endif
`,
    };
  }
}

export interface WindowGlassController {
  readonly materials: Set<PBRMaterial>;
  /** Apply a built-in mood preset. */
  setMood(mood: WindowGlassMood): void;
  /** Apply explicit (already interpolated) parameters. */
  setParams(params: WindowGlassParams): void;
  setEnabled(enabled: boolean): void;
  isEnabled(): boolean;
  dispose(): void;
}

/**
 * Attach CampusWindowGlassPlugin to the outdoor classroom / curtain-wall glass
 * materials ONLY (mat_glass_blue + mat_curtain_b6). It must never touch
 * mat_glass_rail or any interior material.
 */
export function attachWindowGlass(
  glassMaterials: Iterable<PBRMaterial>,
  initialMood: WindowGlassMood = "morning",
): WindowGlassController {
  const preset = WINDOW_GLASS_MOOD_PRESETS[initialMood];
  const state: WindowGlassState = {
    litThreshold: preset.litThreshold,
    litIntensity: preset.litIntensity,
    interiorDepth: preset.interiorDepth,
    interiorGain: preset.interiorGain,
    warmColor: preset.warmColor.clone(),
    coolColor: preset.coolColor.clone(),
    skyTint: preset.skyTint.clone(),
    skyReflection: preset.skyReflection,
    enabled: true,
  };
  const attached = new Set<PBRMaterial>();

  for (const mat of glassMaterials) {
    if (!mat || attached.has(mat)) continue;
    const existing = mat.pluginManager?.getPlugin("CampusWindowGlass");
    if (!existing) {
      new CampusWindowGlassPlugin(mat, state);
    }
    attached.add(mat);
  }

  return {
    materials: attached,
    setMood(mood: WindowGlassMood): void {
      const next = WINDOW_GLASS_MOOD_PRESETS[mood];
      if (!next) return;
      state.litThreshold = next.litThreshold;
      state.litIntensity = next.litIntensity;
      state.interiorDepth = next.interiorDepth;
      state.interiorGain = next.interiorGain;
      state.warmColor.copyFrom(next.warmColor);
      state.coolColor.copyFrom(next.coolColor);
      state.skyTint.copyFrom(next.skyTint);
      state.skyReflection = next.skyReflection;
    },
    setParams(params: WindowGlassParams): void {
      state.litThreshold = params.litThreshold;
      state.litIntensity = params.litIntensity;
      state.interiorDepth = params.interiorDepth;
      state.interiorGain = params.interiorGain;
      state.warmColor.copyFrom(params.warmColor);
      state.coolColor.copyFrom(params.coolColor);
      state.skyTint.copyFrom(params.skyTint);
      state.skyReflection = params.skyReflection;
    },
    setEnabled(enabled: boolean): void {
      state.enabled = enabled;
    },
    isEnabled(): boolean {
      return state.enabled;
    },
    dispose(): void {
      state.enabled = false;
      state.litIntensity = 0;
      state.interiorGain = 0;
      attached.clear();
    },
  };
}
