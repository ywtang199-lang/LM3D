import {
  Color3,
  Color4,
  DefaultRenderingPipeline,
  DirectionalLight,
  Engine,
  HDRCubeTexture,
  HemisphericLight,
  ImageProcessingConfiguration,
  MeshBuilder,
  RawCubeTexture,
  RenderTargetTexture,
  Scene,
  ShadowGenerator,
  ShaderMaterial,
  SSAO2RenderingPipeline,
  Texture,
  UniversalCamera,
  Vector3,
} from "@babylonjs/core";

export interface SceneBundle {
  engine: Engine;
  scene: Scene;
  camera: UniversalCamera;
  hemi: HemisphericLight;
  sun: DirectionalLight;
  shadowGenerator: ShadowGenerator;
  skyMat: ShaderMaterial;
  skyMesh: ReturnType<typeof MeshBuilder.CreateSphere>;
  ssaoPipeline: SSAO2RenderingPipeline | null;
  defaultPipeline: DefaultRenderingPipeline | null;
}

const SKY_VERTEX = `
precision highp float;
attribute vec3 position;
uniform mat4 worldViewProjection;
varying vec3 vDir;
void main(void) {
  vDir = position;
  gl_Position = worldViewProjection * vec4(position, 1.0);
}
`;

const SKY_FRAGMENT = `
precision highp float;
varying vec3 vDir;
uniform vec3 uZenith;
uniform vec3 uMid;
uniform vec3 uHorizon;
uniform vec3 uBelow;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uCloudColor;
uniform vec3 uCloudShadow;
uniform float uSunGlow;
uniform float uSunDiscCos;
uniform float uCloudAmount;
uniform float uStars;
uniform float uCloudSpeed;
uniform float uTime;

float hash21(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float valueNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbmClouds(vec2 p) {
  float sum = 0.0;
  float amp = 0.5;
  mat2 rot = mat2(1.6, 1.2, -1.2, 1.6);
  for (int i = 0; i < 4; i++) {
    sum += amp * valueNoise(p);
    p = rot * p + vec2(1.7, 9.2);
    amp *= 0.5;
  }
  return sum;
}

void main(void) {
  vec3 d = normalize(vDir);
  float h = d.y;
  vec3 col;
  if (h >= 0.0) {
    float t = pow(clamp(h, 0.0, 1.0), 0.6);
    col = mix(uHorizon, uMid, smoothstep(0.0, 0.42, t));
    col = mix(col, uZenith, smoothstep(0.32, 1.0, t));
  } else {
    col = mix(uHorizon, uBelow, clamp(-h * 5.0, 0.0, 1.0));
  }

  vec3 sunDir = normalize(uSunDir);
  float sunCos = max(dot(d, sunDir), 0.0);
  float sunAbove = smoothstep(-0.04, 0.12, h);

  float halo = pow(sunCos, 6.0) * 0.32 + pow(sunCos, 48.0) * 0.55;
  col += uSunColor * uSunGlow * halo * sunAbove;

  vec3 flatD = normalize(vec3(d.x, 0.0, d.z) + vec3(1e-5, 0.0, 1e-5));
  vec3 flatSun = normalize(vec3(sunDir.x, 0.0, sunDir.z) + vec3(1e-5, 0.0, 1e-5));
  float az = max(dot(flatD, flatSun), 0.0);
  float band = pow(1.0 - clamp(abs(h), 0.0, 1.0), 5.0);
  col += uSunColor * uSunGlow * 0.2 * pow(az, 4.0) * band;

  float disc = smoothstep(uSunDiscCos - 0.00014, uSunDiscCos + 0.00016, sunCos);
  vec3 discColor = mix(vec3(1.0), uSunColor, 0.45) * 1.35;
  col = mix(col, discColor, disc * smoothstep(-0.02, 0.06, h));

  if (h > 0.012 && uCloudAmount > 0.001) {
    float drift = uTime * uCloudSpeed;
    vec2 p = d.xz / (h + 0.22) * 0.58;
    vec2 q = p * 1.20 + vec2(drift * 0.0055, drift * 0.0022);
    float warp = fbmClouds(p * 0.65 + vec2(drift * 0.0028, -drift * 0.0016));
    float base = fbmClouds(q + warp * 0.50);
    float detail = fbmClouds(q * 2.45 - vec2(drift * 0.004, drift * 0.003));
    float n = base * 0.78 + detail * 0.22;
    float cover = smoothstep(0.46, 0.72, n) * smoothstep(0.012, 0.14, h);
    cover *= uCloudAmount;
    // Directional cumulus self-shading: bright sunlit crowns + cool soft cloud undersides
    float crown = smoothstep(0.48, 0.78, base + (detail - 0.5) * 0.35);
    float lit = 0.48 + 0.34 * crown + 0.28 * pow(sunCos, 2.2);
    vec3 cloud = mix(uCloudShadow, uCloudColor, clamp(lit, 0.0, 1.12));
    cloud += uSunColor * uSunGlow * 0.24 * pow(sunCos, 6.0) * (1.0 - crown * 0.35);
    col = mix(col, cloud, clamp(cover, 0.0, 0.88));
  }

  // ---- V3 Track B: high altitude stretched cirrus / altocumulus streaks ----
  // Changsha sunset signature: purple-pink cloud bases (#7A5672) with molten
  // gold-orange crowns (#FFA858). Only 2 extra valueNoise taps (cheap).
  if (h > 0.02) {
    vec2 cp = d.xz / (h + 0.34) * 0.34;
    cp = vec2(cp.x, cp.y * 0.28);
    float drift2 = uTime * uCloudSpeed * 0.0032;
    float streakA = valueNoise(cp * vec2(0.52, 2.45) + vec2(drift2, -drift2 * 0.42));
    float streakB = valueNoise(cp * vec2(1.30, 4.60) + vec2(drift2 * 1.7, drift2 * 0.55));
    float cirrus = smoothstep(0.50, 0.86, streakA * 0.68 + streakB * 0.32);
    cirrus *= smoothstep(0.03, 0.30, h);
    float sunsetBand = smoothstep(0.02, 0.24, h) * (1.0 - smoothstep(0.28, 0.70, h));
    vec3 cirrusBase = mix(uCloudColor, uCloudShadow, 0.35);
    vec3 cirrusGold = vec3(1.0, 0.659, 0.345);
    vec3 cirrusPurple = vec3(0.478, 0.337, 0.447);
    float glowMix = clamp((uSunGlow - 0.9) / 0.7, 0.0, 1.0);
    vec3 streakCol = mix(cirrusBase, mix(cirrusPurple, cirrusGold, 0.55), glowMix * sunsetBand);
    streakCol = mix(streakCol, cirrusGold, glowMix * pow(max(az, 0.0), 3.0) * 0.62);
    col = mix(col, streakCol, cirrus * mix(0.34, 0.74, glowMix));
  }

  if (uStars > 0.001 && h > 0.06) {
    vec3 cell = floor(d * 260.0);
    float starSeed = hash21(cell.xy + vec2(cell.z * 17.3, cell.z * 5.1));
    float star = smoothstep(0.9975, 1.0, starSeed) * smoothstep(0.06, 0.28, h);
    col += vec3(0.78, 0.85, 1.0) * star * uStars * 0.6;
  }

  gl_FragColor = vec4(col, 1.0);
}
`;

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function createProceduralEnvironment(scene: Scene): RawCubeTexture | null {
  try {
    const size = 32;
    const faceDirFns: Array<(u: number, v: number) => [number, number, number]> = [
      (u, v) => [1, (v - 0.5) * 2, -(u - 0.5) * 2],
      (u, v) => [-1, (v - 0.5) * 2, (u - 0.5) * 2],
      (u, v) => [(u - 0.5) * 2, 1, (v - 0.5) * 2],
      (u, v) => [(u - 0.5) * 2, -1, -(v - 0.5) * 2],
      (u, v) => [(u - 0.5) * 2, (v - 0.5) * 2, 1],
      (u, v) => [-(u - 0.5) * 2, (v - 0.5) * 2, -1],
    ];
    const zenith = [0.30, 0.52, 0.82];
    const horizon = [0.97, 0.90, 0.80];
    const ground = [0.36, 0.40, 0.34];
    const faces: Uint8Array[] = [];

    for (let f = 0; f < 6; f++) {
      const data = new Uint8Array(size * size * 4);
      const dirFn = faceDirFns[f];
      let idx = 0;
      for (let y = 0; y < size; y++) {
        for (let x = 0; x < size; x++) {
          const u = (x + 0.5) / size;
          const v = (y + 0.5) / size;
          const d = dirFn(u, v);
          const len = Math.hypot(d[0], d[1], d[2]) || 1;
          const h = d[1] / len;
          let r: number;
          let g: number;
          let b: number;
          if (h >= 0) {
            const t = Math.pow(h, 0.55);
            r = lerp(horizon[0], zenith[0], t);
            g = lerp(horizon[1], zenith[1], t);
            b = lerp(horizon[2], zenith[2], t);
          } else {
            const t = Math.min(1, -h * 3);
            r = lerp(horizon[0], ground[0], t);
            g = lerp(horizon[1], ground[1], t);
            b = lerp(horizon[2], ground[2], t);
          }
          data[idx++] = Math.round(r * 255);
          data[idx++] = Math.round(g * 255);
          data[idx++] = Math.round(b * 255);
          data[idx++] = 255;
        }
      }
      faces.push(data);
    }

    const tex = new RawCubeTexture(
      scene,
      faces,
      size,
      Engine.TEXTUREFORMAT_RGBA,
      Engine.TEXTURETYPE_UNSIGNED_BYTE,
      true,
      false,
      Texture.TRILINEAR_SAMPLINGMODE,
    );
    tex.name = "PROCEDURAL_ENV_CUBE";
    tex.gammaSpace = true;
    tex.coordinatesMode = Texture.CUBIC_MODE;
    return tex;
  } catch {
    return null;
  }
}

export function createEngineAndScene(
  canvas: HTMLCanvasElement,
  options?: { onEnvironmentReady?: () => void },
): SceneBundle {
  const engine = new Engine(canvas, false, {
    // The final full-screen pass already applies FXAA.
    antialias: false,
    stencil: true,
    preserveDrawingBuffer: false,
    powerPreference: "high-performance",
  });

  const scene = new Scene(engine);

  scene.clearColor = new Color4(0.84, 0.89, 0.94, 1);
  scene.ambientColor = new Color3(1, 1, 1);
  scene.collisionsEnabled = true;
  scene.skipPointerMovePicking = true;

  scene.fogMode = Scene.FOGMODE_LINEAR;
  scene.fogColor = new Color3(0.76, 0.87, 0.96);
  scene.fogStart = 320;
  scene.fogEnd = 780;

  const ipc = scene.imageProcessingConfiguration;
  ipc.toneMappingEnabled = true;
  ipc.toneMappingType = ImageProcessingConfiguration.TONEMAPPING_ACES;
  ipc.exposure = 1.04;
  ipc.contrast = 1.08;

  const envTex = createProceduralEnvironment(scene);
  if (envTex) {
    scene.environmentTexture = envTex;
    scene.environmentIntensity = 0.75;
  }

  const inlineHdrUrl = (window as unknown as { __CAMPUS_INLINE_HDR_URL__?: string }).__CAMPUS_INLINE_HDR_URL__;
  const hdrUrl =
    inlineHdrUrl || new URL(`${import.meta.env.BASE_URL}env/campus_sky.hdr`, window.location.href).href;
  try {
    const hdrTex = new HDRCubeTexture(
      hdrUrl,
      scene,
      256,
      false,
      true,
      false,
      true,
      () => {
        hdrTex.name = "CAMPUS_SUNNY_HDRI";
        hdrTex.rotationY = Math.PI * 0.35;
        scene.environmentTexture = hdrTex;
        envTex?.dispose();
        options?.onEnvironmentReady?.();
      },
      () => {
        hdrTex.dispose();
      },
    );
  } catch {
    // Keep procedural environment cube fallback.
  }

  const camera = new UniversalCamera("CAMPUS_FPS_CAMERA", new Vector3(-2, 1.68, 82), scene);
  camera.minZ = 0.15;
  camera.maxZ = 700;
  camera.fov = 1.0;
  camera.inertia = 0;
  camera.inputs.clear();
  (camera as unknown as { rotationQuaternion: unknown }).rotationQuaternion = null;
  camera.checkCollisions = false;
  camera.applyGravity = false;

  const hemi = new HemisphericLight("SUN_HEMI_SKY", new Vector3(0.12, 1, 0.08), scene);
  hemi.intensity = 0.82;
  hemi.diffuse = new Color3(1.0, 0.95, 0.87);
  hemi.groundColor = new Color3(0.56, 0.62, 0.68);
  hemi.specular = new Color3(0.22, 0.2, 0.18);

  const sun = new DirectionalLight("SUN_DIR_KEY", new Vector3(0.46, -0.73, -0.51).normalize(), scene);
  sun.position = new Vector3(-104, 166, 116);
  sun.intensity = 2.25;
  sun.diffuse = new Color3(1.0, 0.95, 0.86);
  sun.specular = new Color3(1.0, 0.96, 0.88);
  sun.shadowMinZ = 20;
  sun.shadowMaxZ = 520;
  sun.autoUpdateExtends = true;
  sun.autoCalcShadowZBounds = true;

  const shadowGenerator = new ShadowGenerator(2048, sun);
  shadowGenerator.usePercentageCloserFiltering = true;
  shadowGenerator.filteringQuality = ShadowGenerator.QUALITY_HIGH;
  shadowGenerator.transparencyShadow = true;
  shadowGenerator.bias = 0.0022;
  shadowGenerator.normalBias = 0.025;
  shadowGenerator.darkness = 0.28;
  sun.shadowEnabled = true;
  // Sun is static except during mood transitions or quality/interior changes:
  // cache the 2048x2048 PCF shadow map instead of re-rasterizing ~943 casters every frame.
  const shadowMap = shadowGenerator.getShadowMap();
  if (shadowMap) {
    shadowMap.refreshRate = RenderTargetTexture.REFRESHRATE_RENDER_ONCE;
  }

  const skyMat = new ShaderMaterial(
    "SKY_GRADIENT_MAT",
    scene,
    { vertexSource: SKY_VERTEX, fragmentSource: SKY_FRAGMENT },
    {
      attributes: ["position"],
      uniforms: [
        "worldViewProjection",
        "uZenith",
        "uMid",
        "uHorizon",
        "uBelow",
        "uSunDir",
        "uSunColor",
        "uCloudColor",
        "uCloudShadow",
        "uSunGlow",
        "uSunDiscCos",
        "uCloudAmount",
        "uStars",
        "uCloudSpeed",
        "uTime",
      ],
      needAlphaBlending: false,
    },
  );
  skyMat.backFaceCulling = false;
  skyMat.disableDepthWrite = true;
  skyMat.setColor3("uZenith", new Color3(0.20, 0.44, 0.76));
  skyMat.setColor3("uMid", new Color3(0.47, 0.69, 0.90));
  skyMat.setColor3("uHorizon", new Color3(0.87, 0.91, 0.95));
  skyMat.setColor3("uBelow", new Color3(0.79, 0.83, 0.86));
  skyMat.setVector3("uSunDir", new Vector3(-0.46, 0.73, 0.51).normalize());
  skyMat.setColor3("uSunColor", new Color3(1.0, 0.93, 0.78));
  skyMat.setColor3("uCloudColor", new Color3(1.0, 0.99, 0.97));
  skyMat.setColor3("uCloudShadow", new Color3(0.72, 0.80, 0.91));
  skyMat.setFloat("uSunGlow", 0.7);
  skyMat.setFloat("uSunDiscCos", 0.99972);
  skyMat.setFloat("uCloudAmount", 0.52);
  skyMat.setFloat("uStars", 0);
  skyMat.setFloat("uCloudSpeed", 1.0);
  skyMat.setFloat("uTime", 0);

  const sky = MeshBuilder.CreateSphere("SKY_ATMOSPHERE_SPHERE", { diameter: 1100, segments: 24 }, scene);
  sky.material = skyMat;
  sky.infiniteDistance = true;
  sky.isPickable = false;
  sky.applyFog = false;
  sky.alwaysSelectAsActiveMesh = true;
  sky.checkCollisions = false;
  sky.rotationQuaternion = null;

  let ssaoPipeline: SSAO2RenderingPipeline | null = null;
  try {
    if (SSAO2RenderingPipeline.IsSupported) {
      ssaoPipeline = new SSAO2RenderingPipeline(
        "CAMPUS_SSAO2",
        scene,
        { ssaoRatio: 0.5, blurRatio: 0.5 },
        [camera],
        false,
      );
      ssaoPipeline.radius = 1.15;
      ssaoPipeline.totalStrength = 0.62;
      ssaoPipeline.base = 0.08;
      ssaoPipeline.samples = 12;
      ssaoPipeline.maxZ = 220;
      ssaoPipeline.epsilon = 0.018;
      ssaoPipeline.expensiveBlur = false;
    }
  } catch {
    ssaoPipeline?.dispose();
    ssaoPipeline = null;
  }

  let defaultPipeline: DefaultRenderingPipeline | null = null;
  try {
    defaultPipeline = new DefaultRenderingPipeline("CAMPUS_POSTFX", true, scene, [camera]);
    defaultPipeline.samples = 1;
    defaultPipeline.fxaaEnabled = true;
    defaultPipeline.bloomEnabled = true;
    // V3 Track B: tighter bloom keeps white brick walls / the lobby from blooming out.
    defaultPipeline.bloomThreshold = 0.94;
    defaultPipeline.bloomWeight = 0.14;
    defaultPipeline.bloomKernel = 32;
    defaultPipeline.bloomScale = 0.5;
    defaultPipeline.sharpenEnabled = true;
    // V3 Track B: gentler sharpen preserves the fine brick texture without noise.
    defaultPipeline.sharpen.edgeAmount = 0.14;
    defaultPipeline.sharpen.colorAmount = 1.0;
    defaultPipeline.imageProcessingEnabled = true;
  } catch {
    defaultPipeline?.dispose();
    defaultPipeline = null;
  }

  return {
    engine,
    scene,
    camera,
    hemi,
    sun,
    shadowGenerator,
    skyMat,
    skyMesh: sky,
    ssaoPipeline,
    defaultPipeline,
  };
}
