import {
  Color3,
  DracoCompression,
  DynamicTexture,
  Material,
  Mesh,
  PBRMaterial,
  Scene,
  SceneLoader,
  Texture,
  TransformNode,
  Vector3,
  VertexBuffer,
  VertexData,
  type AbstractMesh,
  type ISceneLoaderProgressEvent,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";
import { type Vec3Tuple } from "./coords";

export type MeshTag = "COLLIDE" | "GROUND" | "WATER" | "INST" | "DECOR" | "INTERIOR" | "OTHER";

export interface WaterHandle {
  material: PBRMaterial;
  normalMap: DynamicTexture;
  update(dt: number): void;
  setPalette(albedo: Color3, emissive: Color3, envIntensity: number): void;
}

export interface LoadedMeshInfo {
  name: string;
  tag: MeshTag;
  mesh: AbstractMesh;
  vertices: number;
  minBabylon: Vec3Tuple;
  maxBabylon: Vec3Tuple;
}

export interface CampusLoadResult {
  loaded: boolean;
  counts: Record<MeshTag, number>;
  meshes: LoadedMeshInfo[];
  alwaysCasters: AbstractMesh[];
  highOnlyCasters: AbstractMesh[];
  spawnPosition: Vector3 | null;
  spawnSource: "SPAWN_MAIN" | "layout";
  collisionProxyCount: number;
  probeMeshes: AbstractMesh[];
  water: WaterHandle | null;
  textures: Texture[];
}

export interface ProgressReporter {
  (fraction: number, label: string): void;
}

export function applyTextureAnisotropy(
  result: CampusLoadResult | null,
  level: "high" | "low",
): void {
  if (!result) return;
  const value = level === "high" ? 4 : 1;
  for (const texture of result.textures) {
    try {
      texture.anisotropicFilteringLevel = value;
    } catch {
      // Texture may have been disposed on a retry load; ignore.
    }
  }
}

const TAGS: MeshTag[] = ["COLLIDE", "GROUND", "WATER", "INST", "DECOR", "INTERIOR"];

function tagFromName(name: string): MeshTag | null {
  const upper = name.toUpperCase();
  for (const tag of TAGS) {
    if (upper === tag || upper.startsWith(`${tag}_`) || upper.startsWith(`${tag}.`)) {
      return tag;
    }
  }
  return null;
}

function resolveTag(mesh: AbstractMesh): MeshTag {
  let node: { name?: string; parent?: unknown } | null = mesh;
  let depth = 0;
  while (node && depth < 12) {
    const tag = tagFromName(node.name || "");
    if (tag) return tag;
    node = (node.parent as { name?: string; parent?: unknown } | null) ?? null;
    depth++;
  }
  return "OTHER";
}

function collectNames(mesh: AbstractMesh): string {
  let node: { name?: string; parent?: unknown } | null = mesh;
  const parts: string[] = [];
  let depth = 0;
  while (node && depth < 12) {
    if (node.name) parts.push(node.name.toUpperCase());
    node = (node.parent as { name?: string; parent?: unknown } | null) ?? null;
    depth++;
  }
  return parts.join("|");
}

function isCanopyOrPergolaRoof(mesh: AbstractMesh): boolean {
  const names = collectNames(mesh);
  return /(CANOPY|PERGOLA|ROSTRUM.*ROOF|ROOF.*ROSTRUM)/.test(names);
}

function createWaterNormalTexture(scene: Scene): DynamicTexture {
  const size = 256;
  const texture = new DynamicTexture(
    "WATER_RIPPLE_NORMAL",
    { width: size, height: size },
    scene,
    true,
  );
  const ctx = texture.getContext() as unknown as CanvasRenderingContext2D;
  const image = ctx.createImageData(size, size);
  const data = image.data;
  const tau = Math.PI * 2;

  const heightAt = (u: number, v: number): number =>
    Math.sin(tau * (u * 3 + v * 1) + 0.4) * 0.5 +
    Math.sin(tau * (u * 1 - v * 4) + 1.7) * 0.35 +
    Math.sin(tau * (u * 5 + v * 3) + 2.6) * 0.22 +
    Math.sin(tau * (u * 2 - v * 7) + 0.9) * 0.16 +
    Math.sin(tau * (u * 7 - v * 2) + 4.1) * 0.1;

  const eps = 1 / 48;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const v = y / size;
      const hC = heightAt(u, v);
      const hU = heightAt(u + eps, v);
      const hV = heightAt(u, v + eps);
      const dhdu = (hU - hC) / eps;
      const dhdv = (hV - hC) / eps;
      let nx = -dhdu * 0.05;
      let ny = -dhdv * 0.05;
      let nz = 1;
      const len = Math.hypot(nx, ny, nz) || 1;
      nx /= len;
      ny /= len;
      nz /= len;
      const i = (y * size + x) * 4;
      data[i] = Math.round((nx * 0.5 + 0.5) * 255);
      data[i + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      data[i + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      data[i + 3] = 255;
    }
  }

  ctx.putImageData(image, 0, 0);
  texture.update(false);
  texture.wrapU = Texture.WRAP_ADDRESSMODE;
  texture.wrapV = Texture.WRAP_ADDRESSMODE;
  texture.gammaSpace = false;
  texture.uScale = 2.4;
  texture.vScale = 3.0;
  texture.anisotropicFilteringLevel = 4;
  return texture;
}

function createWaterMaterial(scene: Scene): WaterHandle {
  const normalMap = createWaterNormalTexture(scene);
  const water = new PBRMaterial("WATER_PBR_ENHANCED", scene);
  water.albedoColor = new Color3(0.04, 0.16, 0.26);
  water.metallic = 0.25;
  water.roughness = 0.06;
  water.alpha = 0.78;
  water.transparencyMode = Material.MATERIAL_ALPHABLEND;
  water.backFaceCulling = false;
  water.emissiveColor = new Color3(0.015, 0.055, 0.095);
  water.environmentIntensity = 1.3;
  water.clearCoat.isEnabled = true;
  water.clearCoat.intensity = 0.85;
  water.clearCoat.roughness = 0.04;
  water.needDepthPrePass = false;
  water.bumpTexture = normalMap;
  normalMap.level = 0.55;

  let offsetU = 0;
  let offsetV = 0;

  return {
    material: water,
    normalMap,
    update(dt: number): void {
      const step = Math.min(Math.max(dt, 0), 0.1);
      offsetU -= step * 0.017;
      offsetV += step * 0.011;
      if (offsetU < -1) offsetU += 1;
      if (offsetV > 1) offsetV -= 1;
      normalMap.uOffset = offsetU;
      normalMap.vOffset = offsetV;
    },
    setPalette(albedo: Color3, emissive: Color3, envIntensity: number): void {
      water.albedoColor.copyFrom(albedo);
      water.emissiveColor.copyFrom(emissive);
      water.environmentIntensity = envIntensity;
    },
  };
}

function collectMaterialTextures(materials: Material[]): Texture[] {
  const textures: Texture[] = [];
  const seen = new Set<Texture>();
  const add = (candidate: unknown): void => {
    if (candidate instanceof Texture && !seen.has(candidate)) {
      seen.add(candidate);
      textures.push(candidate);
    }
  };
  for (const material of materials) {
    const record = material as unknown as Record<string, unknown>;
    add(record.albedoTexture);
    add(record.diffuseTexture);
    add(record.bumpTexture);
    add(record.metallicTexture);
    add(record.emissiveTexture);
    add(record.clearCoatTexture);
  }
  return textures;
}

function buildBakedCollider(mesh: AbstractMesh, scene: Scene, collisionGroup = 1): Mesh | null {
  if (!(mesh instanceof Mesh)) return null;
  const vertexCount = mesh.getTotalVertices ? mesh.getTotalVertices() : 0;
  if (vertexCount === 0) return null;
  const positions = mesh.getVerticesData(VertexBuffer.PositionKind);
  const indices = mesh.getIndices();
  if (!positions || !indices || positions.length === 0 || indices.length === 0) return null;

  mesh.computeWorldMatrix(true);
  const world = mesh.getWorldMatrix();
  const det = world.determinant();
  if (!Number.isFinite(det) || Math.abs(det) < 1e-12) return null;

  const baked = new Float32Array(positions.length);
  const tmp = new Vector3();
  for (let i = 0; i < positions.length; i += 3) {
    Vector3.TransformCoordinatesFromFloatsToRef(
      positions[i],
      positions[i + 1],
      positions[i + 2],
      world,
      tmp,
    );
    baked[i] = tmp.x;
    baked[i + 1] = tmp.y;
    baked[i + 2] = tmp.z;
  }

  const newIndices = new Uint32Array(indices.length);
  if (det < 0) {
    for (let i = 0; i < indices.length; i += 3) {
      newIndices[i] = indices[i];
      newIndices[i + 1] = indices[i + 2];
      newIndices[i + 2] = indices[i + 1];
    }
  } else {
    for (let i = 0; i < indices.length; i++) {
      newIndices[i] = indices[i];
    }
  }

  const collider = new Mesh(`COLLISION_PROXY_${mesh.name}`, scene);
  const vertexData = new VertexData();
  vertexData.positions = baked;
  vertexData.indices = newIndices;
  vertexData.applyToMesh(collider, false);
  collider.isVisible = false;
  collider.isPickable = false;
  collider.checkCollisions = true;
  collider.collisionGroup = collisionGroup;
  collider.collisionMask = 0;
  collider.alwaysSelectAsActiveMesh = false;
  collider.computeWorldMatrix(true);
  (collider as unknown as { _createGlobalSubMesh(force: boolean): unknown })._createGlobalSubMesh(true);
  return collider;
}

function emptyCounts(): Record<MeshTag, number> {
  return { COLLIDE: 0, GROUND: 0, WATER: 0, INST: 0, DECOR: 0, INTERIOR: 0, OTHER: 0 };
}

let dracoConfigured = false;

interface InlineDracoConfig {
  wasmUrl: string;
  wasmBinaryUrl: string;
  wasmBinary?: ArrayBuffer;
}

function configureDracoDecoder(): void {
  if (dracoConfigured) return;
  const win = window as unknown as { __CAMPUS_INLINE_DRACO_URLS__?: InlineDracoConfig };
  const inline = win.__CAMPUS_INLINE_DRACO_URLS__;
  if (inline?.wasmUrl && inline?.wasmBinaryUrl) {
    DracoCompression.DefaultNumWorkers = 0;
    DracoCompression.Configuration = {
      decoder: {
        wasmUrl: inline.wasmUrl,
        wasmBinaryUrl: inline.wasmBinaryUrl,
        ...(inline.wasmBinary ? { wasmBinary: inline.wasmBinary } : {}),
        numWorkers: 0,
      },
    };
  } else {
    const base = new URL(`${import.meta.env.BASE_URL}draco/`, window.location.href);
    DracoCompression.DefaultNumWorkers = window.location.protocol === "file:" ? 0 : 1;
    DracoCompression.Configuration = {
      decoder: {
        wasmUrl: new URL("draco_wasm_wrapper_gltf.js", base).href,
        wasmBinaryUrl: new URL("draco_decoder_gltf.wasm", base).href,
        ...(window.location.protocol === "file:" ? { numWorkers: 0 } : {}),
      },
    };
  }
  DracoCompression.ResetDefault();
  dracoConfigured = true;
}

export async function loadCampus(
  scene: Scene,
  onProgress?: ProgressReporter,
): Promise<CampusLoadResult> {
  configureDracoDecoder();
  const inlineGlbUrl = (window as unknown as { __CAMPUS_INLINE_GLB_URL__?: string }).__CAMPUS_INLINE_GLB_URL__;
  const rootUrl = inlineGlbUrl ? inlineGlbUrl : `${import.meta.env.BASE_URL}models/`;
  const sceneFilename = inlineGlbUrl ? "" : "campus.glb";
  onProgress?.(0.04, "正在连接校园模型…");

  const container = await SceneLoader.LoadAssetContainerAsync(
    rootUrl,
    sceneFilename,
    scene,
    (event: ISceneLoaderProgressEvent) => {
      const total = event.total || 0;
      const loaded = event.loaded || 0;
      let fraction: number;
      if (total > 0) {
        fraction = Math.min(0.92, (loaded / total) * 0.92);
      } else {
        fraction = Math.min(0.9, 0.08 + loaded / 6_000_000);
      }
      onProgress?.(Math.max(0.06, fraction), inlineGlbUrl ? "正在载入校园模型…" : "正在下载校园模型…");
    },
    ".glb",
  );

  onProgress?.(0.95, "正在装配教学楼、操场与植被…");

  container.addAllToScene();

  const counts = emptyCounts();
  const meshes: LoadedMeshInfo[] = [];
  const alwaysCasters: AbstractMesh[] = [];
  const highOnlyCasters: AbstractMesh[] = [];
  const collisionProxies: Mesh[] = [];
  const probeMeshes: AbstractMesh[] = [];
  const waterHandle = createWaterMaterial(scene);
  let waterMaterialUsed = false;

  const importedTextures = collectMaterialTextures([
    ...(container.materials ?? []),
    ...scene.materials,
  ]);
  for (const texture of importedTextures) {
    texture.anisotropicFilteringLevel = 4;
  }

  for (const material of container.materials ?? []) {
    if (!(material instanceof PBRMaterial)) continue;
    const lower = material.name.toLowerCase();
    if (lower.includes("mat_leaf_")) {
      material.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHATEST;
      material.alphaCutOff = 0.42;
      material.backFaceCulling = false;
      material.twoSidedLighting = true;
      material.useAlphaFromAlbedoTexture = true;
      if (material.albedoTexture) {
        material.albedoTexture.hasAlpha = true;
        material.albedoTexture.wrapU = Texture.CLAMP_ADDRESSMODE;
        material.albedoTexture.wrapV = Texture.CLAMP_ADDRESSMODE;
      }
      material.environmentIntensity = 0.72;
    } else if (lower.includes("mat_glass_blue") || lower.includes("mat_curtain_b6")) {
      material.environmentIntensity = 1.25;
      material.roughness = Math.min(material.roughness ?? 0.08, 0.08);
    } else if (lower.includes("mat_solar_panel")) {
      material.environmentIntensity = 1.1;
    } else if (lower.includes("mat_metal_")) {
      material.environmentIntensity = 1.05;
    }
  }

  for (const mesh of container.meshes) {
    const tag = resolveTag(mesh);
    counts[tag]++;

    mesh.isPickable = false;
    mesh.checkCollisions = false;
    mesh.receiveShadows = false;
    mesh.computeWorldMatrix(true);

    const bb = mesh.getBoundingInfo().boundingBox;
    const minBabylon: Vec3Tuple = [
      Math.min(bb.minimumWorld.x, bb.maximumWorld.x),
      Math.min(bb.minimumWorld.y, bb.maximumWorld.y),
      Math.min(bb.minimumWorld.z, bb.maximumWorld.z),
    ];
    const maxBabylon: Vec3Tuple = [
      Math.max(bb.minimumWorld.x, bb.maximumWorld.x),
      Math.max(bb.minimumWorld.y, bb.maximumWorld.y),
      Math.max(bb.minimumWorld.z, bb.maximumWorld.z),
    ];

    const vertexCount = mesh.getTotalVertices ? mesh.getTotalVertices() : 0;
    meshes.push({ name: mesh.name, tag, mesh, vertices: vertexCount, minBabylon, maxBabylon });

    switch (tag) {
      case "COLLIDE": {
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.collisionMask = 0;
        mesh.receiveShadows = true;
        if (vertexCount > 0) alwaysCasters.push(mesh);
        const proxy = buildBakedCollider(mesh, scene);
        if (proxy) {
          collisionProxies.push(proxy);
          probeMeshes.push(proxy);
        } else {
          probeMeshes.push(mesh);
        }
        break;
      }
      case "GROUND": {
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.receiveShadows = true;
        const gProxy = buildBakedCollider(mesh, scene, 2);
        probeMeshes.push(gProxy ?? mesh);
        break;
      }
      case "WATER": {
        mesh.material = waterHandle.material;
        waterMaterialUsed = true;
        mesh.receiveShadows = false;
        break;
      }
      case "INST": {
        mesh.receiveShadows = true;
        if (vertexCount > 0) highOnlyCasters.push(mesh);
        break;
      }
      case "DECOR": {
        const canopy = isCanopyOrPergolaRoof(mesh);
        mesh.receiveShadows = canopy;
        if (canopy && vertexCount > 0) alwaysCasters.push(mesh);
        break;
      }
      case "INTERIOR": {
        const upper = mesh.name.toUpperCase();
        if (upper.includes("GROUND")) {
          mesh.checkCollisions = true;
          mesh.collisionGroup = 2;
          const igProxy = buildBakedCollider(mesh, scene, 2);
          probeMeshes.push(igProxy ?? mesh);
        }
        mesh.receiveShadows = false;
        break;
      }
      default: {
        mesh.receiveShadows = true;
        break;
      }
    }
  }

  let activeWater: WaterHandle | null = null;
  if (waterMaterialUsed) {
    activeWater = waterHandle;
  } else {
    waterHandle.material.dispose();
    waterHandle.normalMap.dispose();
  }

  const textures = collectMaterialTextures([
    ...(container.materials ?? []),
    ...scene.materials,
  ]);
  if (activeWater && !textures.includes(activeWater.normalMap)) {
    textures.push(activeWater.normalMap);
  }
  for (const texture of textures) {
    texture.anisotropicFilteringLevel = 4;
  }

  let spawnPosition: Vector3 | null = null;
  let spawnSource: CampusLoadResult["spawnSource"] = "layout";
  const spawnNode = scene.getNodeByName("SPAWN_MAIN");
  if (spawnNode) {
    let worldPos: Vector3 | null = null;
    if (spawnNode instanceof TransformNode) {
      spawnNode.computeWorldMatrix(true);
      worldPos = spawnNode.getAbsolutePosition().clone();
    } else if ("getAbsolutePosition" in spawnNode && typeof (spawnNode as AbstractMesh).getAbsolutePosition === "function") {
      const m = spawnNode as AbstractMesh;
      m.computeWorldMatrix(true);
      worldPos = m.getAbsolutePosition().clone();
    }
    if (worldPos && Number.isFinite(worldPos.x) && Number.isFinite(worldPos.y) && Number.isFinite(worldPos.z)) {
      if (Math.abs(worldPos.x) < 500 && Math.abs(worldPos.z) < 500 && worldPos.y > -10 && worldPos.y < 60) {
        spawnPosition = worldPos;
        spawnSource = "SPAWN_MAIN";
      }
    }
  }

  onProgress?.(0.99, "正在点亮校园光影…");

  return {
    loaded: true,
    counts,
    meshes,
    alwaysCasters,
    highOnlyCasters,
    spawnPosition,
    spawnSource,
    collisionProxyCount: collisionProxies.length,
    probeMeshes,
    water: activeWater,
    textures,
  };
}
