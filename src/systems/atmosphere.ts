import {
  Color3,
  DirectionalLight,
  HemisphericLight,
  Material,
  PBRMaterial,
  RenderTargetTexture,
  Scene,
  ShaderMaterial,
  ShadowGenerator,
  Vector3,
} from "@babylonjs/core";
import type { WaterHandle } from "../world/loadCampus";
import type { FoliageCanopyController } from "./foliageCanopy";

export type MoodMode = "morning" | "sunset" | "dusk";

export const MOOD_ORDER: MoodMode[] = ["morning", "sunset", "dusk"];

export const MOOD_LABELS: Record<MoodMode, string> = {
  morning: "上午",
  sunset: "夕阳",
  dusk: "黄昏",
};

export function isMoodMode(value: unknown): value is MoodMode {
  return value === "morning" || value === "sunset" || value === "dusk";
}

export function nextMoodMode(current: MoodMode): MoodMode {
  const index = MOOD_ORDER.indexOf(current);
  return MOOD_ORDER[(index + 1) % MOOD_ORDER.length];
}

type GlowKey =
  | "mat_lamp_glow"
  | "mat_rostrum_led"
  | "mat_curtain_b6"
  | "mat_glass_blue"
  | "mat_stair_ceiling_glow"
  | "mat_stair_shaft_wall"
  | "mat_skyline_curtain_";

const GLOW_KEYS: GlowKey[] = [
  "mat_lamp_glow",
  "mat_rostrum_led",
  "mat_curtain_b6",
  "mat_glass_blue",
  "mat_stair_ceiling_glow",
  "mat_stair_shaft_wall",
  "mat_skyline_curtain_",
];

interface GlowValue {
  color: Color3;
  intensity: number;
}

interface SkyState {
  zenith: Color3;
  mid: Color3;
  horizon: Color3;
  below: Color3;
  sunColor: Color3;
  cloudColor: Color3;
  cloudShadow: Color3;
  sunGlow: number;
  sunDiscCos: number;
  cloudAmount: number;
  stars: number;
  cloudSpeed: number;
}

interface WaterTint {
  albedo: Color3;
  emissive: Color3;
  envIntensity: number;
}

interface CanopyTint {
  sssColor: Color3;
  sssIntensity: number;
  wrapStrength: number;
}

interface MoodState {
  sky: SkyState;
  sunDir: Vector3;
  sunIntensity: number;
  sunDiffuse: Color3;
  sunSpecular: Color3;
  hemiIntensity: number;
  hemiDiffuse: Color3;
  hemiGround: Color3;
  hemiSpecular: Color3;
  fogColor: Color3;
  fogStart: number;
  fogEnd: number;
  exposure: number;
  contrast: number;
  envIntensity: number;
  shadowDarkness: number;
  water: WaterTint;
  canopy: CanopyTint;
  glows: Record<GlowKey, GlowValue>;
}

function c(r: number, g: number, b: number): Color3 {
  return new Color3(r, g, b);
}

function dir(x: number, y: number, z: number): Vector3 {
  return new Vector3(x, y, z).normalize();
}

function createPresets(): Record<MoodMode, MoodState> {
  return {
    morning: {
      sky: {
        zenith: c(0.11, 0.36, 0.78),
        mid: c(0.31, 0.62, 0.93),
        horizon: c(0.78, 0.89, 0.98),
        below: c(0.70, 0.78, 0.85),
        sunColor: c(1.0, 0.95, 0.82),
        cloudColor: c(1.0, 0.995, 0.98),
        cloudShadow: c(0.64, 0.76, 0.90),
        sunGlow: 0.76,
        sunDiscCos: 0.99972,
        cloudAmount: 0.62,
        stars: 0,
        cloudSpeed: 1.0,
      },
      sunDir: dir(0.46, -0.73, -0.51),
      sunIntensity: 3.05,
      sunDiffuse: c(1.0, 0.96, 0.89),
      sunSpecular: c(1.0, 0.97, 0.90),
      hemiIntensity: 0.56,
      hemiDiffuse: c(0.78, 0.89, 1.0),
      hemiGround: c(0.45, 0.41, 0.36),
      hemiSpecular: c(0.18, 0.18, 0.20),
      fogColor: c(0.76, 0.87, 0.96),
      fogStart: 280,
      fogEnd: 720,
      exposure: 1.04,
      contrast: 1.08,
      envIntensity: 0.68,
      shadowDarkness: 0.08,
      water: {
        albedo: c(0.03, 0.13, 0.22),
        emissive: c(0.008, 0.032, 0.06),
        envIntensity: 1.28,
      },
      canopy: {
        sssColor: c(1.0, 0.96, 0.74),
        sssIntensity: 0.52,
        wrapStrength: 0.14,
      },
      glows: {
        mat_lamp_glow: { color: c(1.0, 0.82, 0.55), intensity: 0.35 },
        mat_rostrum_led: { color: c(1.0, 0.36, 0.28), intensity: 0.8 },
        mat_curtain_b6: { color: c(0.95, 0.90, 0.80), intensity: 0.04 },
        mat_glass_blue: { color: c(0.45, 0.65, 0.90), intensity: 0.03 },
        mat_stair_ceiling_glow: { color: c(1.0, 0.94, 0.82), intensity: 0.45 },
        mat_stair_shaft_wall: { color: c(1.0, 0.96, 0.88), intensity: 0.0 },
        mat_skyline_curtain_: { color: c(0.76, 0.86, 0.96), intensity: 0.0 },
      },
    },
    sunset: {
      sky: {
        zenith: c(0.09, 0.21, 0.46),
        mid: c(0.56, 0.40, 0.52),
        horizon: c(1.0, 0.58, 0.30),
        below: c(0.32, 0.25, 0.29),
        sunColor: c(1.0, 0.72, 0.36),
        cloudColor: c(1.0, 0.75, 0.48),
        cloudShadow: c(0.38, 0.30, 0.44),
        sunGlow: 1.38,
        sunDiscCos: 0.99972,
        cloudAmount: 0.70,
        stars: 0.03,
        cloudSpeed: 1.15,
      },
      sunDir: dir(0.696, -0.342, -0.63),
      sunIntensity: 2.85,
      sunDiffuse: c(1.0, 0.67, 0.40),
      sunSpecular: c(1.0, 0.78, 0.52),
      hemiIntensity: 0.48,
      hemiDiffuse: c(0.94, 0.80, 0.72),
      hemiGround: c(0.28, 0.32, 0.54),
      hemiSpecular: c(0.36, 0.28, 0.20),
      fogColor: c(0.88, 0.76, 0.66),
      fogStart: 245,
      fogEnd: 620,
      exposure: 1.06,
      contrast: 1.08,
      envIntensity: 0.58,
      shadowDarkness: 0.12,
      water: {
        albedo: c(0.07, 0.10, 0.15),
        emissive: c(0.09, 0.05, 0.03),
        envIntensity: 1.25,
      },
      canopy: {
        sssColor: c(1.0, 0.68, 0.32),
        sssIntensity: 0.78,
        wrapStrength: 0.18,
      },
      glows: {
        mat_lamp_glow: { color: c(1.0, 0.68, 0.32), intensity: 1.2 },
        mat_rostrum_led: { color: c(1.0, 0.26, 0.18), intensity: 1.4 },
        mat_curtain_b6: { color: c(0.65, 0.76, 0.90), intensity: 0.14 },
        mat_glass_blue: { color: c(0.65, 0.72, 0.85), intensity: 0.06 },
        mat_stair_ceiling_glow: { color: c(1.0, 0.85, 0.58), intensity: 1.25 },
        mat_stair_shaft_wall: { color: c(0.98, 0.82, 0.56), intensity: 0.24 },
        mat_skyline_curtain_: { color: c(1.0, 0.84, 0.58), intensity: 0.28 },
      },
    },
    dusk: {
      sky: {
        zenith: c(0.04, 0.08, 0.22),
        mid: c(0.12, 0.19, 0.37),
        horizon: c(0.46, 0.29, 0.28),
        below: c(0.09, 0.11, 0.16),
        sunColor: c(1.0, 0.55, 0.32),
        cloudColor: c(0.36, 0.38, 0.52),
        cloudShadow: c(0.10, 0.12, 0.22),
        sunGlow: 0.45,
        sunDiscCos: 0.9998,
        cloudAmount: 0.48,
        stars: 0.88,
        cloudSpeed: 0.8,
      },
      sunDir: dir(0.78, -0.156, -0.61),
      sunIntensity: 0.46,
      sunDiffuse: c(0.88, 0.62, 0.50),
      sunSpecular: c(0.52, 0.38, 0.32),
      hemiIntensity: 0.34,
      hemiDiffuse: c(0.34, 0.44, 0.74),
      hemiGround: c(0.12, 0.14, 0.26),
      hemiSpecular: c(0.12, 0.14, 0.24),
      fogColor: c(0.24, 0.32, 0.45),
      fogStart: 205,
      fogEnd: 540,
      exposure: 1.12,
      contrast: 1.07,
      envIntensity: 0.36,
      shadowDarkness: 0.22,
      water: {
        albedo: c(0.02, 0.04, 0.11),
        emissive: c(0.015, 0.032, 0.095),
        envIntensity: 1.15,
      },
      canopy: {
        sssColor: c(0.36, 0.46, 0.68),
        sssIntensity: 0.03,
        wrapStrength: 0.04,
      },
      glows: {
        mat_lamp_glow: { color: c(1.0, 0.62, 0.24), intensity: 2.7 },
        mat_rostrum_led: { color: c(1.0, 0.20, 0.12), intensity: 2.15 },
        mat_curtain_b6: { color: c(0.32, 0.52, 0.78), intensity: 0.24 },
        mat_glass_blue: { color: c(0.38, 0.56, 0.82), intensity: 0.09 },
        mat_stair_ceiling_glow: { color: c(1.0, 0.88, 0.66), intensity: 2.35 },
        mat_stair_shaft_wall: { color: c(1.0, 0.84, 0.58), intensity: 0.52 },
        mat_skyline_curtain_: { color: c(1.0, 0.82, 0.52), intensity: 0.85 },
      },
    },
  };
}

function cloneState(state: MoodState): MoodState {
  const glows = {} as Record<GlowKey, GlowValue>;
  for (const key of GLOW_KEYS) {
    glows[key] = {
      color: state.glows[key].color.clone(),
      intensity: state.glows[key].intensity,
    };
  }
  return {
    sky: {
      zenith: state.sky.zenith.clone(),
      mid: state.sky.mid.clone(),
      horizon: state.sky.horizon.clone(),
      below: state.sky.below.clone(),
      sunColor: state.sky.sunColor.clone(),
      cloudColor: state.sky.cloudColor.clone(),
      cloudShadow: state.sky.cloudShadow.clone(),
      sunGlow: state.sky.sunGlow,
      sunDiscCos: state.sky.sunDiscCos,
      cloudAmount: state.sky.cloudAmount,
      stars: state.sky.stars,
      cloudSpeed: state.sky.cloudSpeed,
    },
    sunDir: state.sunDir.clone(),
    sunIntensity: state.sunIntensity,
    sunDiffuse: state.sunDiffuse.clone(),
    sunSpecular: state.sunSpecular.clone(),
    hemiIntensity: state.hemiIntensity,
    hemiDiffuse: state.hemiDiffuse.clone(),
    hemiGround: state.hemiGround.clone(),
    hemiSpecular: state.hemiSpecular.clone(),
    fogColor: state.fogColor.clone(),
    fogStart: state.fogStart,
    fogEnd: state.fogEnd,
    exposure: state.exposure,
    contrast: state.contrast,
    envIntensity: state.envIntensity,
    shadowDarkness: state.shadowDarkness,
    water: {
      albedo: state.water.albedo.clone(),
      emissive: state.water.emissive.clone(),
      envIntensity: state.water.envIntensity,
    },
    canopy: {
      sssColor: state.canopy.sssColor.clone(),
      sssIntensity: state.canopy.sssIntensity,
      wrapStrength: state.canopy.wrapStrength,
    },
    glows,
  };
}

function hover(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function lerpState(a: MoodState, b: MoodState, t: number): MoodState {
  const glows = {} as Record<GlowKey, GlowValue>;
  for (const key of GLOW_KEYS) {
    glows[key] = {
      color: Color3.Lerp(a.glows[key].color, b.glows[key].color, t),
      intensity: hover(a.glows[key].intensity, b.glows[key].intensity, t),
    };
  }
  return {
    sky: {
      zenith: Color3.Lerp(a.sky.zenith, b.sky.zenith, t),
      mid: Color3.Lerp(a.sky.mid, b.sky.mid, t),
      horizon: Color3.Lerp(a.sky.horizon, b.sky.horizon, t),
      below: Color3.Lerp(a.sky.below, b.sky.below, t),
      sunColor: Color3.Lerp(a.sky.sunColor, b.sky.sunColor, t),
      cloudColor: Color3.Lerp(a.sky.cloudColor, b.sky.cloudColor, t),
      cloudShadow: Color3.Lerp(a.sky.cloudShadow, b.sky.cloudShadow, t),
      sunGlow: hover(a.sky.sunGlow, b.sky.sunGlow, t),
      sunDiscCos: hover(a.sky.sunDiscCos, b.sky.sunDiscCos, t),
      cloudAmount: hover(a.sky.cloudAmount, b.sky.cloudAmount, t),
      stars: hover(a.sky.stars, b.sky.stars, t),
      cloudSpeed: hover(a.sky.cloudSpeed, b.sky.cloudSpeed, t),
    },
    sunDir: Vector3.Lerp(a.sunDir, b.sunDir, t).normalize(),
    sunIntensity: hover(a.sunIntensity, b.sunIntensity, t),
    sunDiffuse: Color3.Lerp(a.sunDiffuse, b.sunDiffuse, t),
    sunSpecular: Color3.Lerp(a.sunSpecular, b.sunSpecular, t),
    hemiIntensity: hover(a.hemiIntensity, b.hemiIntensity, t),
    hemiDiffuse: Color3.Lerp(a.hemiDiffuse, b.hemiDiffuse, t),
    hemiGround: Color3.Lerp(a.hemiGround, b.hemiGround, t),
    hemiSpecular: Color3.Lerp(a.hemiSpecular, b.hemiSpecular, t),
    fogColor: Color3.Lerp(a.fogColor, b.fogColor, t),
    fogStart: hover(a.fogStart, b.fogStart, t),
    fogEnd: hover(a.fogEnd, b.fogEnd, t),
    exposure: hover(a.exposure, b.exposure, t),
    contrast: hover(a.contrast, b.contrast, t),
    envIntensity: hover(a.envIntensity, b.envIntensity, t),
    shadowDarkness: hover(a.shadowDarkness, b.shadowDarkness, t),
    water: {
      albedo: Color3.Lerp(a.water.albedo, b.water.albedo, t),
      emissive: Color3.Lerp(a.water.emissive, b.water.emissive, t),
      envIntensity: hover(a.water.envIntensity, b.water.envIntensity, t),
    },
    canopy: {
      sssColor: Color3.Lerp(a.canopy.sssColor, b.canopy.sssColor, t),
      sssIntensity: hover(a.canopy.sssIntensity, b.canopy.sssIntensity, t),
      wrapStrength: hover(a.canopy.wrapStrength, b.canopy.wrapStrength, t),
    },
    glows,
  };
}

const TRANSITION_SECONDS = 1.1;
const SUN_POSITION_DISTANCE = 226;

type EmissiveMaterial = Material & {
  emissiveColor?: Color3;
  emissiveIntensity?: number;
};

export class AtmosphereController {
  private readonly presets: Record<MoodMode, MoodState>;
  private current: MoodState;
  private mood: MoodMode = "morning";
  private transitionFrom: MoodState | null = null;
  private transitionTo: MoodState | null = null;
  private transitionT = 0;
  private transitioning = false;
  private elapsed = 0;
  private water: WaterHandle | null = null;
  private foliageCanopy: FoliageCanopyController | null = null;
  private staticMaterials: Material[] = [];
  private refreezePending = 0;
  private readonly skySunDir = new Vector3(0, 1, 0);

  constructor(
    private readonly scene: Scene,
    private readonly hemi: HemisphericLight,
    private readonly sun: DirectionalLight,
    private readonly shadowGenerator: ShadowGenerator,
    private readonly skyMaterial: ShaderMaterial,
  ) {
    this.presets = createPresets();
    this.current = cloneState(this.presets.morning);
    this.elapsed = 0;
    this.skyMaterial.setFloat("uTime", 0);
    this.applyState(this.current);
  }

  getMood(): MoodMode {
    return this.mood;
  }

  setMood(mode: MoodMode, instant = false): MoodMode {
    if (!isMoodMode(mode)) return this.mood;
    if (mode === this.mood && !this.transitioning) return this.mood;
    this.mood = mode;
    const target = this.presets[mode];
    if (instant) {
      this.transitioning = false;
      this.transitionFrom = null;
      this.transitionTo = null;
      this.transitionT = 0;
      this.current = cloneState(target);
      this.setStaticMaterialsFrozen(false);
      this.applyState(this.current);
      this.refreezePending = 2;
      return this.mood;
    }
    this.setStaticMaterialsFrozen(false);
    this.refreezePending = 0;
    this.transitionFrom = cloneState(this.current);
    this.transitionTo = target;
    this.transitionT = 0;
    this.transitioning = true;
    return this.mood;
  }

  bindWater(water: WaterHandle | null): void {
    this.water = water;
    this.applyWater(this.current.water);
  }

  bindFoliageCanopy(canopy: FoliageCanopyController | null): void {
    this.foliageCanopy = canopy;
    this.foliageCanopy?.setSunAndMood(
      this.skySunDir,
      this.current.canopy.sssColor,
      this.current.canopy.sssIntensity,
      this.current.canopy.wrapStrength,
    );
  }

  bindStaticMaterials(materials: Material[]): void {
    this.staticMaterials = materials;
  }

  private setStaticMaterialsFrozen(frozen: boolean): void {
    for (const mat of this.staticMaterials) {
      if (!mat) continue;
      try {
        if (frozen) {
          mat.freeze();
        } else {
          mat.unfreeze();
        }
      } catch {
        // Material may be disposed; ignore.
      }
    }
  }

  refresh(): void {
    this.setStaticMaterialsFrozen(false);
    this.applyState(this.current);
    this.refreezePending = 2;
  }

  update(rawDt: number): void {
    const dt = Math.min(Math.max(rawDt, 0), 0.1);
    this.elapsed += dt;
    this.skyMaterial.setFloat("uTime", this.elapsed);

    if (this.transitioning && this.transitionFrom && this.transitionTo) {
      this.transitionT = Math.min(1, this.transitionT + dt / TRANSITION_SECONDS);
      const t = this.transitionT;
      const eased = t * t * (3 - 2 * t);
      this.current = lerpState(this.transitionFrom, this.transitionTo, eased);
      this.applyState(this.current);
      if (this.transitionT >= 1) {
        this.transitioning = false;
        this.transitionFrom = null;
        this.transitionTo = null;
        this.current = cloneState(this.presets[this.mood]);
        this.applyState(this.current);
        this.refreezePending = 2;
      }
    } else if (this.refreezePending > 0) {
      this.refreezePending--;
      if (this.refreezePending === 0) {
        this.setStaticMaterialsFrozen(true);
      }
    }

    this.water?.update(dt);
  }

  private applyState(state: MoodState): void {
    this.sun.direction.copyFrom(state.sunDir);
    this.sun.position.copyFrom(state.sunDir.scale(-SUN_POSITION_DISTANCE));
    this.sun.intensity = state.sunIntensity;
    this.sun.diffuse.copyFrom(state.sunDiffuse);
    this.sun.specular.copyFrom(state.sunSpecular);

    this.hemi.intensity = state.hemiIntensity;
    this.hemi.diffuse.copyFrom(state.hemiDiffuse);
    this.hemi.groundColor.copyFrom(state.hemiGround);
    this.hemi.specular.copyFrom(state.hemiSpecular);

    this.scene.fogColor.copyFrom(state.fogColor);
    this.scene.fogStart = state.fogStart;
    this.scene.fogEnd = state.fogEnd;
    this.scene.clearColor.copyFromFloats(
      state.fogColor.r,
      state.fogColor.g,
      state.fogColor.b,
      1,
    );

    const ipc = this.scene.imageProcessingConfiguration;
    ipc.exposure = state.exposure;
    ipc.contrast = state.contrast;
    this.scene.environmentIntensity = state.envIntensity;
    this.shadowGenerator.darkness = state.shadowDarkness;

    this.skySunDir.copyFrom(state.sunDir).scaleInPlace(-1).normalize();
    const sky = this.skyMaterial;
    sky.setColor3("uZenith", state.sky.zenith);
    sky.setColor3("uMid", state.sky.mid);
    sky.setColor3("uHorizon", state.sky.horizon);
    sky.setColor3("uBelow", state.sky.below);
    sky.setVector3("uSunDir", this.skySunDir);
    sky.setColor3("uSunColor", state.sky.sunColor);
    sky.setColor3("uCloudColor", state.sky.cloudColor);
    sky.setColor3("uCloudShadow", state.sky.cloudShadow);
    sky.setFloat("uSunGlow", state.sky.sunGlow);
    sky.setFloat("uSunDiscCos", state.sky.sunDiscCos);
    sky.setFloat("uCloudAmount", state.sky.cloudAmount);
    sky.setFloat("uStars", state.sky.stars);
    sky.setFloat("uCloudSpeed", state.sky.cloudSpeed);

    this.applyWater(state.water);
    this.foliageCanopy?.setSunAndMood(
      this.skySunDir,
      state.canopy.sssColor,
      state.canopy.sssIntensity,
      state.canopy.wrapStrength,
    );
    this.applyGlows(state.glows);

    // Re-bake the cached static shadow map once whenever sun lighting state updates (only if shadows active).
    const shadowMap = this.shadowGenerator.getShadowMap();
    if (shadowMap && this.sun.shadowEnabled) {
      shadowMap.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
      shadowMap.resetRefreshCounter();
    }
  }

  private applyWater(tint: WaterTint): void {
    this.water?.setPalette(tint.albedo, tint.emissive, tint.envIntensity);
  }

  private applyGlows(glows: Record<GlowKey, GlowValue>): void {
    for (const material of this.scene.materials) {
      if (!material) continue;
      const lower = material.name.toLowerCase();
      let matched: GlowKey | null = null;
      for (const key of GLOW_KEYS) {
        if (lower.includes(key)) {
          matched = key;
          break;
        }
      }
      if (!matched) continue;
      const glow = glows[matched];
      if (matched === "mat_skyline_curtain_" && material instanceof PBRMaterial && glow.intensity > 0.04) {
        if (!material.emissiveTexture && material.albedoTexture) {
          material.emissiveTexture = material.albedoTexture;
        }
      }
      const target = material as EmissiveMaterial;
      if (target.emissiveColor instanceof Color3) {
        target.emissiveColor.copyFrom(glow.color);
      } else {
        target.emissiveColor = glow.color.clone();
      }
      if (typeof target.emissiveIntensity === "number") {
        target.emissiveIntensity = glow.intensity;
      }
    }
  }
}
