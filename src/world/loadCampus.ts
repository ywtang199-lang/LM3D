import {
  Color3,
  DracoCompression,
  DynamicTexture,
  InstancedMesh,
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
  AbstractMesh,
  type AssetContainer,
  type Geometry,
  type ISceneLoaderProgressEvent,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";
import { bindCampusIrradiance } from "./campusIrradiance";
import { type Vec3Tuple } from "./coords";
import { resolveGlbLoadTarget, resolvePublicAssetUrl } from "./modelUrls";
import { attachFoliageWind, type FoliageWindController } from "../systems/foliageWind";
import { attachFoliageCanopy, type FoliageCanopyController } from "../systems/foliageCanopy";
import { attachWindowGlass, type WindowGlassController } from "../systems/windowGlassPlugin";
import {
  attachAerialHaze,
  type AerialHazeController,
  type AerialHazeMaterialOptions,
} from "../systems/aerialHazePlugin";
import { createPondWaterState, PondWaterPlugin } from "./pondWaterPlugin";
import type { MirrorTexture } from "@babylonjs/core";

export type MeshTag = "COLLIDE" | "GROUND" | "WATER" | "INST" | "DECOR" | "INTERIOR" | "OTHER";

export const EXTERIOR_PACKAGE_NAME = "campus_exterior.glb" as const;
export const EXTERIOR_MODEL_PATH = "models/campus_exterior.glb";

export interface WaterPalette {
  albedo: Color3;
  emissive: Color3;
  envIntensity: number;
  /** South Main Gate reflecting pool (Babylon z > 0). */
  southShallow: Color3;
  southDeep: Color3;
  southRippleDistort: number;
  southReflectionBoost: number;
  /** North Qinyuan morning pond (Babylon z < 0). */
  northShallow: Color3;
  northDeep: Color3;
  northRippleDistort: number;
  northReflectionBoost: number;
  shimmerStrength: number;
}

export interface WaterHandle {
  material: PBRMaterial;
  normalMap: DynamicTexture;
  update(dt: number): void;
  setPalette(palette: WaterPalette): void;
  setMirror(mirror: MirrorTexture | null, active: boolean): void;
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
  renderMeshes: AbstractMesh[];
  alwaysCasters: AbstractMesh[];
  highOnlyCasters: AbstractMesh[];
  spawnPosition: Vector3 | null;
  spawnSource: "SPAWN_MAIN" | "layout";
  collisionProxyCount: number;
  probeMeshes: AbstractMesh[];
  water: WaterHandle | null;
  foliageWind: FoliageWindController | null;
  foliageCanopy: FoliageCanopyController | null;
  windowGlass: WindowGlassController | null;
  aerialHaze: AerialHazeController | null;
  textures: Texture[];
  staticMaterials: Material[];
  instanceCount: number;
  packageName: typeof EXTERIOR_PACKAGE_NAME;
}

export interface ProgressReporter {
  (fraction: number, label: string): void;
}

export interface ProxyBuckets {
  collisionProxies: Mesh[];
  groundProxies: Mesh[];
  probeMeshes: AbstractMesh[];
}

export function createProxyBuckets(): ProxyBuckets {
  return { collisionProxies: [], groundProxies: [], probeMeshes: [] };
}

export interface GlbContainerLoadResult {
  container: AssetContainer;
  isInline: boolean;
  url: string;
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

export function resolveTag(mesh: AbstractMesh): MeshTag {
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

export function collectNameChain(mesh: AbstractMesh): string {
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

export function isCollideProxyShell(mesh: AbstractMesh): boolean {
  return collectNameChain(mesh)
    .split("|")
    .some((part) => part.startsWith("COLLIDE_PROXY_"));
}

function isCanopyOrPergolaRoof(mesh: AbstractMesh): boolean {
  const names = collectNameChain(mesh);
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
    Math.sin(tau * (u * 3 + v * 2) + 0.4) * 0.36 +
    Math.sin(tau * (u * 2 - v * 4) + 1.7) * 0.30 +
    Math.sin(tau * (u * 5 + v * 3) + 2.6) * 0.22 +
    Math.sin(tau * (u * 3 - v * 7) + 0.9) * 0.16 +
    Math.sin(tau * (u * 8 - v * 3) + 4.1) * 0.10 +
    Math.sin(tau * (u * 5 + v * 9) + 5.2) * 0.08;

  const eps = 1 / 64;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const v = y / size;
      const hC = heightAt(u, v);
      const hU = heightAt(u + eps, v);
      const hV = heightAt(u, v + eps);
      const dhdu = (hU - hC) / eps;
      const dhdv = (hV - hC) / eps;
      let nx = -dhdu * 0.022;
      let ny = -dhdv * 0.022;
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
  texture.uScale = 3.6;
  texture.vScale = 4.9;
  texture.anisotropicFilteringLevel = 4;
  return texture;
}

function createWaterMaterial(scene: Scene): WaterHandle {
  const normalMap = createWaterNormalTexture(scene);
  const water = new PBRMaterial("WATER_PBR_ENHANCED", scene);
  // Pure dielectric water (never metallic silver mirror); reflectionTexture stays null
  // so campus_sky.hdr IBL stays permanently bound while PondWaterPlugin composites MirrorTexture.
  water.albedoColor = new Color3(0.03, 0.13, 0.22);
  water.metallic = 0.0;
  water.roughness = 0.035;
  water.alpha = 0.88;
  water.transparencyMode = Material.MATERIAL_ALPHABLEND;
  water.backFaceCulling = false;
  water.emissiveColor = new Color3(0.008, 0.032, 0.06);
  water.environmentIntensity = 1.15;
  water.reflectionTexture = null;
  water.clearCoat.isEnabled = true;
  water.clearCoat.intensity = 0.72;
  water.clearCoat.roughness = 0.03;
  water.needDepthPrePass = false;
  water.bumpTexture = normalMap;
  normalMap.level = 0.24;

  const pondState = createPondWaterState();
  new PondWaterPlugin(water, pondState);

  let offsetU = 0;
  let offsetV = 0;

  return {
    material: water,
    normalMap,
    update(dt: number): void {
      const step = Math.min(Math.max(dt, 0), 0.1);
      offsetU -= step * 0.028;
      offsetV += step * 0.019;
      if (offsetU < -1) offsetU += 1;
      if (offsetV > 1) offsetV -= 1;
      normalMap.uOffset = offsetU;
      normalMap.vOffset = offsetV;
      pondState.time += step;
    },
    setPalette(palette: WaterPalette): void {
      water.albedoColor.copyFrom(palette.albedo);
      water.emissiveColor.copyFrom(palette.emissive);
      water.environmentIntensity = Math.min(palette.envIntensity, 1.18);
      pondState.southShallowColor.copyFrom(palette.southShallow);
      pondState.southDeepColor.copyFrom(palette.southDeep);
      pondState.northShallowColor.copyFrom(palette.northShallow);
      pondState.northDeepColor.copyFrom(palette.northDeep);
      pondState.southRippleDistort = palette.southRippleDistort;
      pondState.northRippleDistort = palette.northRippleDistort;
      pondState.southReflectionBoost = palette.southReflectionBoost;
      pondState.shimmerStrength = palette.shimmerStrength;
    },
    setMirror(mirror: MirrorTexture | null, active: boolean): void {
      pondState.mirrorTexture = mirror;
      pondState.mirrorActive = active && Boolean(mirror);
    },
  };
}

export function collectMaterialTextures(materials: Material[]): Texture[] {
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

export function buildBakedCollider(
  mesh: AbstractMesh,
  scene: Scene,
  collisionGroup = 1,
  namePrefix = "COLLISION_PROXY_",
): Mesh | null {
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
  for (let i = 0; i < baked.length; i++) {
    if (!Number.isFinite(baked[i])) return null;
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

  const collider = new Mesh(`${namePrefix}${mesh.name}`, scene);
  const vertexData = new VertexData();
  vertexData.positions = baked;
  vertexData.indices = newIndices;
  vertexData.applyToMesh(collider, false);
  collider.isVisible = false;
  collider.isPickable = false;
  collider.checkCollisions = true;
  collider.collisionGroup = collisionGroup;
  collider.collisionMask = 0;
  collider.receiveShadows = false;
  collider.alwaysSelectAsActiveMesh = false;
  collider.computeWorldMatrix(true);
  (collider as unknown as { _createGlobalSubMesh(force: boolean): unknown })._createGlobalSubMesh(true);
  return collider;
}

export function registerProxyMeshes(
  mesh: AbstractMesh,
  scene: Scene,
  kind: "collider" | "ground",
  buckets: ProxyBuckets,
  options?: { disabled?: boolean },
): void {
  const proxy = buildBakedCollider(mesh, scene, kind === "collider" ? 1 : 2);
  if (proxy) {
    if (options?.disabled) proxy.setEnabled(false);
    if (kind === "collider") buckets.collisionProxies.push(proxy);
    else buckets.groundProxies.push(proxy);
    buckets.probeMeshes.push(proxy);
  } else {
    buckets.probeMeshes.push(mesh);
  }
}

export function instanceCountForMesh(mesh: AbstractMesh): number {
  if (mesh instanceof InstancedMesh) return 1;
  if (!(mesh instanceof Mesh)) return 1;
  const thinCount = (mesh as unknown as { thinInstanceCount?: number }).thinInstanceCount ?? 0;
  return thinCount > 0 ? thinCount : 1;
}

const LEAF_NAME_KEYWORDS = ["leaf", "leaves", "foliage", "frond", "needle"];
const LEAF_SOURCE_KEYWORDS = [
  "tree",
  "shrub",
  "plant",
  "bush",
  "fern",
  "hedge",
  "palm",
  "pine",
  "fir",
  "jacaranda",
  "sapling",
];
const PROTECTED_MATERIAL_KEYWORDS = ["glass", "water", "window", "curtain", "sky"];

export function isLeafLikeMaterial(material: PBRMaterial): boolean {
  const lower = material.name.toLowerCase();
  if (PROTECTED_MATERIAL_KEYWORDS.some((word) => lower.includes(word))) return false;
  if (lower.includes("mat_leaf_")) return true;
  if (LEAF_NAME_KEYWORDS.some((word) => lower.includes(word))) return true;
  const alphaTest =
    material.transparencyMode === PBRMaterial.PBRMATERIAL_ALPHATEST ||
    material.transparencyMode === Material.MATERIAL_ALPHATEST;
  const foliageSourceName = LEAF_SOURCE_KEYWORDS.some((word) => lower.includes(word));
  return alphaTest && foliageSourceName;
}

export interface V2MaterialRuleOptions {
  /**
   * Enable the V3 exterior architectural-glass calibration (exterior package only).
   * Interior packages keep the legacy glass values so the 7 room GLBs stay untouched.
   */
  exteriorGlass?: boolean;
}

/**
 * V2 material rules applied ONLY to the supplied container materials (never scene.materials).
 * Leaf/foliage alpha masking is two-sided with source cutoff preserved (default 0.42),
 * without clamping UV wrap modes or touching glass/water alpha blending.
 */
export function applyV2MaterialRules(
  materials: Material[],
  options: V2MaterialRuleOptions = {},
): void {
  for (const material of materials) {
    if (!(material instanceof PBRMaterial)) continue;
    const lower = material.name.toLowerCase();

    if (isLeafLikeMaterial(material)) {
      const alphaBlend =
        material.transparencyMode === PBRMaterial.PBRMATERIAL_ALPHABLEND ||
        material.transparencyMode === Material.MATERIAL_ALPHABLEND;
      if (alphaBlend) continue;
      const wasAlphaTest =
        material.transparencyMode === PBRMaterial.PBRMATERIAL_ALPHATEST ||
        material.transparencyMode === Material.MATERIAL_ALPHATEST;
      material.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHATEST;
      // glTF loader falls back to glTF's 0.5 default when alphaCutoff is omitted;
      // treat that default (and opaque conversions) as "unset" and use 0.42 instead.
      const cutoffUnset =
        !wasAlphaTest ||
        !Number.isFinite(material.alphaCutOff) ||
        material.alphaCutOff <= 0 ||
        Math.abs(material.alphaCutOff - 0.5) < 1e-6;
      if (cutoffUnset) {
        material.alphaCutOff = 0.42;
      }
      material.backFaceCulling = false;
      material.twoSidedLighting = true;
      material.useAlphaFromAlbedoTexture = true;
      if (material.albedoTexture) {
        material.albedoTexture.hasAlpha = true;
      }
      material.environmentIntensity = 0.72;
      continue;
    }

    if (lower.includes("mat_glass_blue") || lower.includes("mat_curtain_b6")) {
      if (options.exteriorGlass) {
        // V3 Track B: real architectural Low-E glass instead of "dead blue plastic".
        // metallic 0.55/0.50 was the root cause of the cheap metallic blue sheet.
        material.metallic = 0.08;
        material.roughness = 0.055;
        material.environmentIntensity = 1.35;
        material.clearCoat.isEnabled = true;
        material.clearCoat.intensity = 0.85;
        material.clearCoat.roughness = 0.03;
      } else {
        material.environmentIntensity = 1.45;
        material.roughness = Math.min(material.roughness ?? 0.06, 0.06);
        material.clearCoat.isEnabled = true;
        material.clearCoat.intensity = 0.78;
        material.clearCoat.roughness = 0.04;
      }
    } else if (lower.includes("mat_glass_rail")) {
      if (options.exteriorGlass) {
        // Clear low-iron glass for the Lushan Lou ground-floor lobby and the
        // staggered balcony balustrades: the LED wall and timber desk stay visible.
        material.albedoColor = Color3.FromHexString("#C8DCE8");
        material.alpha = 0.16;
        material.roughness = 0.04;
        material.metallic = 0.05;
        material.environmentIntensity = 1.25;
      }
    } else if (lower.includes("mat_skyline_curtain_")) {
      material.environmentIntensity = 1.25;
      material.clearCoat.isEnabled = true;
      material.clearCoat.intensity = 0.55;
      material.clearCoat.roughness = 0.08;
    } else if (lower.includes("mat_solar_panel")) {
      material.environmentIntensity = 1.1;
    } else if (lower.includes("mat_metal_")) {
      material.environmentIntensity = 1.05;
    }
  }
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

export function configureDracoDecoder(): void {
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
    const base = new URL(resolvePublicAssetUrl("draco/"));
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

let gltfLoaderPolicyInstalled = false;

export function configureGltfLoaderPolicy(): void {
  if (gltfLoaderPolicyInstalled) return;
  gltfLoaderPolicyInstalled = true;
  SceneLoader.OnPluginActivatedObservable.add((loader) => {
    if (loader.name === "gltf") {
      (loader as unknown as { createInstances?: boolean }).createInstances = true;
    }
  });
}

const thinMaster = new WeakMap<Mesh, number>();

/**
 * Workaround for @babylonjs/loaders@7.54.3 KHR_draco_mesh_compression + EXT_mesh_gpu_instancing:
 * Draco caches decoded Geometry per bufferView (`_dracoBabylonGeometry`), so multiple spatial
 * chunk meshes sharing one Draco-compressed master receive the SAME Geometry instance.
 * EXT_mesh_gpu_instancing then writes `world0..world3` onto that shared Geometry for each chunk,
 * disposing earlier chunks' matrix buffers and collapsing ~2,032 campus instances onto the last chunk.
 * Unsharing geometries per thin-instanced mesh and re-binding each mesh's intact CPU matrixData
 * restores every chunk with 0 extra triangles and 0 extra GLB bytes.
 */
function unshareThinInstanceGeometries(container: AssetContainer): void {
  const byGeom = new Map<Geometry, Mesh[]>();
  for (const m of container.meshes) {
    if (!(m instanceof Mesh) || !m.geometry) continue;
    let list = byGeom.get(m.geometry);
    if (!list) {
      list = [];
      byGeom.set(m.geometry, list);
    }
    list.push(m);
  }
  const worldKinds = ["world0", "world1", "world2", "world3"] as const;
  for (const [geom, group] of byGeom) {
    if (group.length <= 1) continue;
    const hasThin = group.some((m) => (m.thinInstanceCount ?? 0) > 0);
    if (!hasThin) continue;
    const entries = group.map((mesh) => {
      thinMaster.set(mesh, geom.uniqueId);
      const storage = (
        mesh as unknown as {
          _thinInstanceDataStorage?: {
            matrixData?: Float32Array | null;
            matrixBuffer?: { dispose?: () => void } | null;
          };
        }
      )._thinInstanceDataStorage;
      const matrices =
        (mesh.thinInstanceCount ?? 0) > 0 && storage?.matrixData
          ? new Float32Array(storage.matrixData)
          : null;
      return { mesh, storage, matrices };
    });
    for (const k of worldKinds) {
      geom.removeVerticesData(k);
    }
    for (const e of entries) {
      if (e.matrices && e.storage) {
        e.storage.matrixBuffer = null;
      }
    }
    const nonThinIdx = entries.findIndex((e) => e.matrices === null);
    const keepIdx = nonThinIdx >= 0 ? nonThinIdx : 0;
    for (let i = 0; i < entries.length; i++) {
      if (i !== keepIdx) {
        entries[i].mesh.makeGeometryUnique();
        const clonedGeom = entries[i].mesh.geometry;
        if (clonedGeom && container.geometries && !container.geometries.includes(clonedGeom)) {
          container.geometries.push(clonedGeom);
        }
      }
    }
    for (const e of entries) {
      if (e.matrices) {
        e.mesh.thinInstanceSetBuffer("matrix", e.matrices, 16, true);
        e.mesh.thinInstanceRefreshBoundingInfo(true);
      }
    }
  }
}

export async function loadGlbContainer(
  scene: Scene,
  relativePath: string,
  onProgress?: (event: ISceneLoaderProgressEvent, isInline: boolean) => void,
): Promise<GlbContainerLoadResult> {
  configureDracoDecoder();
  configureGltfLoaderPolicy();
  const target = await resolveGlbLoadTarget(relativePath);
  const container = await SceneLoader.LoadAssetContainerAsync(
    target.rootUrl,
    target.sceneFilename,
    scene,
    onProgress ? (event: ISceneLoaderProgressEvent) => onProgress(event, target.isInline) : undefined,
    ".glb",
  );
  unshareThinInstanceGeometries(container);
  return { container, isInline: target.isInline, url: target.url };
}

// Keep the original node graph and baked collision meshes addressable. Only
// the drawing and shadow lists use batches. Never merge alpha-sorted surfaces.
function batchExterior(
  infos: LoadedMeshInfo[], always: AbstractMesh[], high: AbstractMesh[],
): AbstractMesh[] {
  const groups = new Map<string, Mesh[]>();
  const extra: Mesh[] = [];
  for (const { mesh, tag } of infos) {
    if (!(mesh instanceof Mesh) || !mesh.isVisible || !mesh.isEnabled() || !mesh.geometry ||
        mesh.instances.length || mesh.visibility !== 1 || mesh.subMeshes.length !== 1 ||
        !mesh.material || mesh.material.needAlphaBlendingForMesh(mesh) ||
        /SIGN|MOTTO|LED_SCREEN|BILLBOARD/i.test(mesh.name)) continue;
    if (tag !== "INST" && tag !== "DECOR" && tag !== "GROUND" && tag !== "COLLIDE") continue;
    const thin = mesh.thinInstanceCount > 0;
    if (thin && (!thinMaster.has(mesh) || tag !== "INST")) continue;
    const key = [tag, mesh.material.uniqueId, mesh.sideOrientation, mesh.receiveShadows,
      mesh.renderingGroupId, mesh.getVerticesDataKinds().sort().join(","),
      thin ? thinMaster.get(mesh) : "static"].join(":");
    const group = groups.get(key);
    if (group) group.push(mesh);
    else groups.set(key, [mesh]);
  }
  for (const group of groups.values()) {
    if (group.length < 2) continue;
    const first = group[0];
    if (first.thinInstanceCount) {
      // The Draco loader split these from one master. Only concatenate local
      // matrices if every parent transform is identical.
      if (!group.every(m => m.getWorldMatrix().equals(first.getWorldMatrix()))) continue;
      const matrices = new Float32Array(group.reduce((n, m) => n + m.thinInstanceCount, 0) * 16);
      let offset = 0;
      for (const m of group) {
        for (const matrix of m.thinInstanceGetWorldMatrices()) {
          matrix.copyToArray(matrices, offset);
          offset += 16;
        }
      }
      first.doNotSyncBoundingInfo = false;
      first.thinInstanceSetBuffer("matrix", matrices, 16, true);
      first.thinInstanceRefreshBoundingInfo(true);
      first.doNotSyncBoundingInfo = true;
      for (const m of group.slice(1)) m.isVisible = false;
    } else {
      const batch = Mesh.MergeMeshes(group, false, true);
      if (!batch) continue;
      batch.checkCollisions = batch.isPickable = false;
      batch.receiveShadows = first.receiveShadows;
      batch.renderingGroupId = first.renderingGroupId;
      batch.freezeWorldMatrix();
      batch.doNotSyncBoundingInfo = true;
      extra.push(batch);
      if (always.includes(first)) always.push(batch);
      if (high.includes(first)) high.push(batch);
      for (const m of group) m.isVisible = false;
    }
  }
  for (const list of [always, high]) {
    const visible = list.filter(m => m.isVisible);
    list.splice(0, list.length, ...visible);
  }
  return infos.map(info => info.mesh).filter(m => m.isVisible).concat(extra);
}

export async function loadCampus(
  scene: Scene,
  onProgress?: ProgressReporter,
  isIndoors: () => boolean = () => false,
): Promise<CampusLoadResult> {
  onProgress?.(0.04, "正在连接校园模型…");

  const { container, isInline } = await loadGlbContainer(
    scene,
    EXTERIOR_MODEL_PATH,
    (event: ISceneLoaderProgressEvent, inline: boolean) => {
      const total = event.total || 0;
      const loaded = event.loaded || 0;
      let fraction: number;
      if (total > 0) {
        fraction = Math.min(0.92, (loaded / total) * 0.92);
      } else {
        fraction = Math.min(0.9, 0.08 + loaded / 6_000_000);
      }
      onProgress?.(
        Math.max(0.06, fraction),
        inline ? "正在载入校园模型…" : "正在下载校园模型…",
      );
    },
  );

  onProgress?.(0.95, "正在装配教学楼、操场与植被…");

  container.addAllToScene();

  const counts = emptyCounts();
  const meshes: LoadedMeshInfo[] = [];
  const alwaysCasters: AbstractMesh[] = [];
  const highOnlyCasters: AbstractMesh[] = [];
  const buckets = createProxyBuckets();
  const waterHandle = createWaterMaterial(scene);
  let waterMaterialUsed = false;

  applyV2MaterialRules(container.materials ?? [], { exteriorGlass: true });
  for (const texture of collectMaterialTextures(container.materials ?? [])) {
    texture.anisotropicFilteringLevel = 4;
  }

  for (const mesh of container.meshes) {
    const tag = resolveTag(mesh);
    counts[tag]++;

    mesh.isPickable = false;
    mesh.checkCollisions = false;
    const isInst = mesh instanceof InstancedMesh;
    if (!isInst) mesh.receiveShadows = false;

    // Refresh thin-instance bounds so culling/statistics reflect the batch extent.
    if (mesh instanceof Mesh) {
      const thinCount = (mesh as unknown as { thinInstanceCount?: number }).thinInstanceCount ?? 0;
      const refresh = (
        mesh as unknown as { thinInstanceRefreshBoundingInfo?: (force?: boolean) => void }
      ).thinInstanceRefreshBoundingInfo;
      if (thinCount > 0 && typeof refresh === "function") {
        try {
          refresh.call(mesh, false);
        } catch {
          // Best effort only; source bounds still apply.
        }
      }
    }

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
        const proxyShell = isCollideProxyShell(mesh);
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.collisionMask = 0;
        if (proxyShell) {
          // COLLIDE_PROXY_* is a render-hidden collision shell: keep its baked proxy,
          // cast no shadows, and show nothing.
          mesh.isVisible = false;
          if (!isInst) mesh.receiveShadows = false;
        } else {
          if (!isInst) mesh.receiveShadows = true;
          if (vertexCount > 0) alwaysCasters.push(mesh);
        }
        registerProxyMeshes(mesh, scene, "collider", buckets);
        break;
      }
      case "GROUND": {
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.collisionMask = 0;
        if (!isInst) mesh.receiveShadows = true;
        registerProxyMeshes(mesh, scene, "ground", buckets);
        break;
      }
      case "WATER": {
        mesh.material = waterHandle.material;
        waterMaterialUsed = true;
        if (!isInst) mesh.receiveShadows = false;
        break;
      }
      case "INST": {
        if (!isInst) mesh.receiveShadows = true;
        if (vertexCount > 0) highOnlyCasters.push(mesh);
        break;
      }
      case "DECOR": {
        const canopy = isCanopyOrPergolaRoof(mesh);
        if (!isInst) mesh.receiveShadows = canopy;
        if (canopy && vertexCount > 0) alwaysCasters.push(mesh);
        break;
      }
      case "INTERIOR": {
        const upper = collectNameChain(mesh);
        if (upper.includes("GROUND")) {
          mesh.checkCollisions = true;
          mesh.collisionGroup = 2;
          mesh.collisionMask = 0;
          registerProxyMeshes(mesh, scene, "ground", buckets);
        }
        if (!isInst) mesh.receiveShadows = false;
        break;
      }
      default: {
        if (!isInst) mesh.receiveShadows = true;
        break;
      }
    }

    // All exterior GLB meshes are static after load (water only scrolls UVs,
    // actors/flags/football/particles are created separately). Freeze world matrices
    // to skip redundant per-frame transform & bounding recomputation across 800+ nodes.
    if (tag !== "INTERIOR") {
      mesh.freezeWorldMatrix();
      mesh.doNotSyncBoundingInfo = true;
      mesh.cullingStrategy = AbstractMesh.CULLINGSTRATEGY_BOUNDINGSPHERE_ONLY;
    }
  }

  let instanceCount = 0;
  for (const mesh of container.meshes) {
    if (mesh.isVisible) instanceCount += instanceCountForMesh(mesh);
  }

  const renderMeshes = batchExterior(meshes, alwaysCasters, highOnlyCasters);
  // Babylon checks readiness and LOD before visibility. Exclude only permanent
  // non-renderers, retaining live scene order, room swaps and dynamic actors.
  const hidden = new Set<AbstractMesh>([...buckets.collisionProxies, ...buckets.groundProxies]);
  for (const { mesh } of meshes) if (!mesh.isVisible) hidden.add(mesh);
  // The remote rooms use a different light set. A long sightline through a
  // window must never submit frozen outdoor shadow samplers under room lights.
  const indoorHidden = new Set([...hidden, ...renderMeshes]);
  const candidates = { data: [] as AbstractMesh[], length: 0 };
  scene.getActiveMeshCandidates = () => {
    const excluded = isIndoors() ? indoorHidden : hidden;
    const data = candidates.data;
    let n = 0;
    for (const mesh of scene.meshes) {
      if (!excluded.has(mesh)) data[n++] = mesh;
    }
    data.length = candidates.length = n;
    return candidates;
  };
  let activeWater: WaterHandle | null = null;
  if (waterMaterialUsed) {
    activeWater = waterHandle;
  } else {
    waterHandle.material.dispose();
    waterHandle.normalMap.dispose();
  }

  const textures = collectMaterialTextures(container.materials ?? []);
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
    } else if (
      "getAbsolutePosition" in spawnNode &&
      typeof (spawnNode as AbstractMesh).getAbsolutePosition === "function"
    ) {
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

  // Attach GPU vertex breeze + canopy SSS/mip-alpha ONLY to exterior leaf MASK PBR materials
  // BEFORE mat.freeze(). Both plugins update dynamic uniforms via hardBindForSubMesh so leaf
  // materials can freeze safely alongside static building/ground materials.
  const exteriorLeafMaterials: PBRMaterial[] = [];
  for (const mat of container.materials ?? []) {
    if (!(mat instanceof PBRMaterial)) continue;
    if (!isLeafLikeMaterial(mat)) continue;
    const alphaBlend =
      mat.transparencyMode === PBRMaterial.PBRMATERIAL_ALPHABLEND ||
      mat.transparencyMode === Material.MATERIAL_ALPHABLEND;
    if (alphaBlend) continue;
    exteriorLeafMaterials.push(mat);
  }
  const foliageWind =
    exteriorLeafMaterials.length > 0 ? attachFoliageWind(exteriorLeafMaterials, 1.0) : null;
  const foliageCanopy =
    exteriorLeafMaterials.length > 0 ? attachFoliageCanopy(exteriorLeafMaterials, 0.11) : null;

  // V3 Track B: architectural window glass + off-campus aerial perspective.
  // Both plugins MUST be attached BEFORE any mat.freeze() call below so the
  // permanent defines are baked into the shader and the dynamic uniforms keep
  // flowing through hardBindForSubMesh on frozen materials.
  const windowGlassMaterials: PBRMaterial[] = [];
  const backdropMaterials: Array<{ material: PBRMaterial; options: AerialHazeMaterialOptions }> = [];
  for (const mat of container.materials ?? []) {
    if (!(mat instanceof PBRMaterial)) continue;
    const name = (mat.name || "").toLowerCase();
    if (name.includes("mat_glass_blue") || name.includes("mat_curtain_b6")) {
      windowGlassMaterials.push(mat);
      continue;
    }
    // Strictly off-campus backdrop materials (shared material-name contract).
    if (name.includes("mat_tower_facade")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.6 } });
    } else if (name.includes("mat_skyline_curtain_")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.58 } });
    } else if (name.includes("mat_tower_roof")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.52 } });
    } else if (name.includes("mat_hill_forest")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.4 } });
    } else if (name.includes("mat_mountain_mid")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.26 } });
    } else if (name.includes("mat_mountain_haze")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.16 } });
    } else if (name.includes("mat_outer_ground")) {
      backdropMaterials.push({ material: mat, options: { keep: 0.3, outerGround: true } });
    }
  }
  const windowGlass =
    windowGlassMaterials.length > 0 ? attachWindowGlass(windowGlassMaterials, "morning") : null;
  const aerialHaze =
    backdropMaterials.length > 0 ? attachAerialHaze(backdropMaterials, "morning") : null;

  const staticMaterials: Material[] = [];
  const glowRe =
    /(mat_lamp_glow|mat_rostrum_led|mat_curtain_b6|mat_glass_blue|mat_stair_ceiling_glow|mat_stair_shaft_wall|mat_skyline_curtain_|mat_int_led_panel)/i;
  for (const mat of container.materials ?? []) {
    if (!mat || mat === waterHandle.material) continue;
    const name = mat.name || "";
    if (glowRe.test(name)) {
      // Atmosphere unfreezes these before changing emissive values, then refreezes.
      if (mat instanceof PBRMaterial) staticMaterials.push(mat);
      continue;
    }
    // Skip dynamic/custom-shader or transparent alpha-blend materials whose state changes on mood.
    if (mat instanceof PBRMaterial) {
      if (mat.needAlphaBlending()) continue;
      // The exterior UV2 bake also shades the hemispheric fill in covered walks.
      // Limit the contribution so it does not double the directional shadows.
      if (!bindCampusIrradiance(mat) && mat.ambientTexture?.coordinatesIndex === 1) {
        mat.ambientTextureImpactOnAnalyticalLights = 0.48;
      }
      mat.freeze();
      staticMaterials.push(mat);
    }
  }

  return {
    loaded: true,
    counts,
    meshes,
    renderMeshes,
    alwaysCasters,
    highOnlyCasters,
    spawnPosition,
    spawnSource,
    collisionProxyCount: buckets.collisionProxies.length,
    probeMeshes: buckets.probeMeshes,
    water: activeWater,
    foliageWind,
    foliageCanopy,
    windowGlass,
    aerialHaze,
    textures,
    staticMaterials,
    instanceCount,
    packageName: EXTERIOR_PACKAGE_NAME,
  };
}
