import {
  Color3,
  Material,
  Mesh,
  PBRMaterial,
  Scene,
  SceneLoader,
  TransformNode,
  Vector3,
  VertexBuffer,
  VertexData,
  type AbstractMesh,
  type ISceneLoaderProgressEvent,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";
import { type Vec3Tuple } from "./coords";

export type MeshTag = "COLLIDE" | "GROUND" | "WATER" | "INST" | "DECOR" | "OTHER";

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
}

export interface ProgressReporter {
  (fraction: number, label: string): void;
}

const TAGS: MeshTag[] = ["COLLIDE", "GROUND", "WATER", "INST", "DECOR"];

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

function createWaterMaterial(scene: Scene): PBRMaterial {
  const water = new PBRMaterial("WATER_PBR_ENHANCED", scene);
  water.albedoColor = new Color3(0.04, 0.15, 0.24);
  water.metallic = 0.25;
  water.roughness = 0.06;
  water.alpha = 0.9;
  water.transparencyMode = Material.MATERIAL_ALPHABLEND;
  water.backFaceCulling = false;
  water.emissiveColor = new Color3(0.015, 0.05, 0.085);
  water.environmentIntensity = 1.25;
  water.clearCoat.isEnabled = true;
  water.clearCoat.intensity = 0.85;
  water.clearCoat.roughness = 0.04;
  water.needDepthPrePass = false;
  return water;
}

function buildBakedCollider(mesh: AbstractMesh, scene: Scene): Mesh | null {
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
  for (let i = 0; i < indices.length; i++) {
    newIndices[i] = indices[i];
  }

  const collider = new Mesh(`COLLISION_PROXY_${mesh.name}`, scene);
  const vertexData = new VertexData();
  vertexData.positions = baked;
  vertexData.indices = newIndices;
  vertexData.applyToMesh(collider, false);
  collider.isVisible = false;
  collider.isPickable = false;
  collider.checkCollisions = true;
  collider.collisionGroup = 1;
  collider.collisionMask = 0;
  collider.alwaysSelectAsActiveMesh = false;
  collider.computeWorldMatrix(true);
  (collider as unknown as { _createGlobalSubMesh(force: boolean): unknown })._createGlobalSubMesh(true);
  return collider;
}

function emptyCounts(): Record<MeshTag, number> {
  return { COLLIDE: 0, GROUND: 0, WATER: 0, INST: 0, DECOR: 0, OTHER: 0 };
}

export async function loadCampus(
  scene: Scene,
  onProgress?: ProgressReporter,
): Promise<CampusLoadResult> {
  const rootUrl = `${import.meta.env.BASE_URL}models/`;
  onProgress?.(0.04, "正在连接校园模型…");

  const container = await SceneLoader.LoadAssetContainerAsync(
    rootUrl,
    "campus.glb",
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
      onProgress?.(Math.max(0.06, fraction), "正在下载校园模型…");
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
  const waterMaterial = createWaterMaterial(scene);
  let waterMaterialUsed = false;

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
        if (proxy) collisionProxies.push(proxy);
        break;
      }
      case "GROUND": {
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.receiveShadows = true;
        break;
      }
      case "WATER": {
        mesh.material = waterMaterial;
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
      default: {
        mesh.receiveShadows = true;
        break;
      }
    }
  }

  if (!waterMaterialUsed) {
    waterMaterial.dispose();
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
  };
}
