import {
  Color3,
  Color4,
  DirectionalLight,
  Engine,
  HemisphericLight,
  ImageProcessingConfiguration,
  MeshBuilder,
  RawCubeTexture,
  Scene,
  ShadowGenerator,
  ShaderMaterial,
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
void main(void) {
  vec3 d = normalize(vDir);
  float h = d.y;
  vec3 zenith = vec3(0.20, 0.44, 0.76);
  vec3 midSky = vec3(0.47, 0.69, 0.90);
  vec3 horizon = vec3(0.87, 0.91, 0.95);
  vec3 below = vec3(0.79, 0.83, 0.86);
  vec3 col;
  if (h >= 0.0) {
    float t = pow(clamp(h, 0.0, 1.0), 0.6);
    col = mix(horizon, midSky, smoothstep(0.0, 0.45, t));
    col = mix(col, zenith, smoothstep(0.35, 1.0, t));
  } else {
    col = mix(horizon, below, clamp(-h * 5.0, 0.0, 1.0));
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

export function createEngineAndScene(canvas: HTMLCanvasElement): SceneBundle {
  const engine = new Engine(canvas, true, {
    antialias: true,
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
  scene.fogColor = new Color3(0.85, 0.89, 0.93);
  scene.fogStart = 235;
  scene.fogEnd = 520;

  const ipc = scene.imageProcessingConfiguration;
  ipc.toneMappingEnabled = true;
  ipc.toneMappingType = ImageProcessingConfiguration.TONEMAPPING_ACES;
  ipc.exposure = 1.02;
  ipc.contrast = 1.05;

  const envTex = createProceduralEnvironment(scene);
  if (envTex) {
    scene.environmentTexture = envTex;
    scene.environmentIntensity = 0.55;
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
  shadowGenerator.bias = 0.0022;
  shadowGenerator.normalBias = 0.025;
  shadowGenerator.darkness = 0.28;
  sun.shadowEnabled = true;

  const skyMat = new ShaderMaterial(
    "SKY_GRADIENT_MAT",
    scene,
    { vertexSource: SKY_VERTEX, fragmentSource: SKY_FRAGMENT },
    {
      attributes: ["position"],
      uniforms: ["worldViewProjection"],
      needAlphaBlending: false,
    },
  );
  skyMat.backFaceCulling = false;
  skyMat.disableDepthWrite = true;

  const sky = MeshBuilder.CreateSphere("SKY_ATMOSPHERE_SPHERE", { diameter: 1100, segments: 24 }, scene);
  sky.material = skyMat;
  sky.infiniteDistance = true;
  sky.isPickable = false;
  sky.applyFog = false;
  sky.alwaysSelectAsActiveMesh = true;
  sky.checkCollisions = false;
  sky.rotationQuaternion = null;

  return { engine, scene, camera, hemi, sun, shadowGenerator };
}
