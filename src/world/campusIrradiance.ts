import { MaterialPluginBase, PBRMaterial } from "@babylonjs/core";

type IrradianceMode = "rgb-linear-v1" | "interior-rgb-v1";

// Cycles bakes the RGB irradiance response without receiver albedo.
// Exterior mode ("rgb-linear-v1") amplifies genuine red-brick / lawn color bounce
// around luminance and sculpts covered corridors while keeping live sun shadows & moods.
// Interior mode ("interior-rgb-v1") drives rich room light pools, soft furniture contact
// shadows and wall/ceiling color bleeding across all 7 walkable interiors.
class CampusIrradiance extends MaterialPluginBase {
  private readonly mode: IrradianceMode;

  constructor(material: PBRMaterial, mode: IrradianceMode) {
    super(material, "CampusIrradiance", 180, { CAMPUS_IRRADIANCE_ATTACHED: true }, true, true);
    this.mode = mode;
  }

  override getClassName(): string {
    return "CampusIrradiance";
  }

  override getCustomCode(stage: string) {
    if (stage !== "fragment") return null;
    if (this.mode === "interior-rgb-v1") {
      return {
        CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(LIGHTMAP) && !defined(UNLIT)
  vec3 rawGi = max(lightmapColor.rgb, vec3(0.001));
  float giLum = dot(rawGi, vec3(0.2126, 0.7152, 0.0722));
  // Gently enrich Cycles color bleeding (wood/curtain/wainscot bounce) while keeping clean whites.
  vec3 boostedGi = max(vec3(giLum) + (rawGi - vec3(giLum)) * 1.45, vec3(0.02));
  vec3 campusSky = pow(clamp(boostedGi, vec3(0.04), vec3(1.15)), vec3(1.06));
  // Interior lighting comes almost entirely from baked room lamps + bounces; preserve live specular.
  finalAmbient *= mix(vec3(1.0), campusSky, 0.94);
  #ifdef REFLECTION
    finalIrradiance *= mix(vec3(1.0), campusSky, 0.92);
  #endif
  finalDiffuse *= mix(vec3(1.0), campusSky * 1.18, 0.84);
  lightmapColor.rgb = vec3(0.0);
#endif
`,
      };
    }
    return {
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(LIGHTMAP) && !defined(UNLIT)
  vec3 rawGi = max(lightmapColor.rgb, vec3(0.001));
  float giLum = dot(rawGi, vec3(0.2126, 0.7152, 0.0722));
  // Amplify genuine Cycles chromatic bounce (brick warmth, lawn green, cool sky pockets)
  // around baked luminance so bounce reads naturally without shifting neutral grays.
  vec3 richGi = max(vec3(giLum) + (rawGi - vec3(giLum)) * 1.90, vec3(0.04));
  vec3 curvedGi = pow(clamp(richGi, vec3(0.04), vec3(1.05)), vec3(1.16));
  vec3 campusSky = mix(vec3(1.0), curvedGi, 0.94);
  finalAmbient *= campusSky;
  #ifdef REFLECTION
    finalIrradiance *= campusSky;
  #endif
  // Babylon combines hemispheric fill and direct sun in finalDiffuse.
  finalDiffuse *= mix(vec3(1.0), campusSky, 0.58);
  // Suppress the default additive pass: the irradiance was applied above.
  lightmapColor.rgb = vec3(0.0);
#endif
`,
    };
  }
}

export function bindCampusIrradiance(material: PBRMaterial): boolean {
  const map = material.ambientTexture;
  const tag = material.metadata?.gltf?.extras?.campusIrradiance;
  if (
    !map ||
    map.coordinatesIndex !== 1 ||
    (tag !== "rgb-linear-v1" && tag !== "interior-rgb-v1")
  ) {
    return false;
  }
  // glTF carries a red-channel AO fallback. Move the same texture to the
  // lightmap slot so RGB is sampled once, without a second AO multiplication.
  material.ambientTexture = null;
  map.gammaSpace = false;
  material.lightmapTexture = map;
  material.useLightmapAsShadowmap = false;
  new CampusIrradiance(material, tag);
  return true;
}
