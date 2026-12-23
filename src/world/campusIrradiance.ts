import { MaterialPluginBase, PBRMaterial } from "@babylonjs/core";

// Cycles bakes the RGB response to a neutral sky without receiver albedo.
// Redirect the ambient contribution through that response, retaining live
// exposure, sky colour and albedo. Never darken specular or emissive light.
class CampusIrradiance extends MaterialPluginBase {
  constructor(material: PBRMaterial) {
    super(material, "CampusIrradiance", 180, {}, true, true);
  }

  override getCustomCode(stage: string) {
    if (stage !== "fragment") return null;
    return {
      CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION: `
#if defined(LIGHTMAP) && !defined(UNLIT)
  vec3 campusSky = mix(vec3(1.0), lightmapColor.rgb, 0.88);
  finalAmbient *= campusSky;
  #ifdef REFLECTION
    finalIrradiance *= campusSky;
  #endif
  // Babylon combines hemispheric fill and direct sun in finalDiffuse.
  finalDiffuse *= mix(vec3(1.0), campusSky, 0.48);
  // Suppress the default additive pass: the irradiance was applied above.
  lightmapColor.rgb = vec3(0.0);
#endif
`,
    };
  }
}

export function bindCampusIrradiance(material: PBRMaterial): boolean {
  const map = material.ambientTexture;
  if (!map || map.coordinatesIndex !== 1 ||
      material.metadata?.gltf?.extras?.campusIrradiance !== "rgb-linear-v1") return false;
  // glTF carries a red-channel AO fallback. Move the same texture to the
  // lightmap slot so RGB is sampled once, without a second AO multiplication.
  material.ambientTexture = null;
  map.gammaSpace = false;
  material.lightmapTexture = map;
  material.useLightmapAsShadowmap = false;
  new CampusIrradiance(material);
  return true;
}
