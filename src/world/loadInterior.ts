import {
  PBRMaterial,
  Ray,
  Vector3,
  type AbstractMesh,
  type AssetContainer,
  type Mesh,
  type Scene,
  type Texture,
} from "@babylonjs/core";
import interiorsJson from "../../data/interiors.json";
import { bindCampusIrradiance } from "./campusIrradiance";
import { blenderToBabylon } from "./coords";
import type { PlayableBounds } from "./layout";
import type { QualityLevel } from "../systems/quality";
import {
  applyV2MaterialRules,
  collectMaterialTextures,
  collectNameChain,
  createProxyBuckets,
  instanceCountForMesh,
  isCollideProxyShell,
  loadGlbContainer,
  registerProxyMeshes,
  resolveTag,
  type ProxyBuckets,
} from "./loadCampus";

export const ALLOWED_INTERIOR_IDS = [
  "auditorium",
  "canteen",
  "gym",
  "dorm",
  "art_studio",
  "classroom",
  "office",
] as const;

export type InteriorId = (typeof ALLOWED_INTERIOR_IDS)[number];

export interface RoomHandle {
  id: InteriorId;
  packageName: string;
  container: AssetContainer;
  meshes: AbstractMesh[];
  /** Baked proxy meshes created for this room (collision + ground). */
  proxies: AbstractMesh[];
  /** Probe meshes handed to FpsController and minimap ground sampling. */
  probes: AbstractMesh[];
  collisionProxies: Mesh[];
  groundProxies: Mesh[];
  textures: Texture[];
  instanceCount: number;
  boundsBabylon: PlayableBounds;
  activate(): void;
  dispose(): void;
  isActive(): boolean;
}

interface InteriorJsonDef {
  id: string;
  bounds: { minX: number; maxX: number; minY: number; maxY: number };
  enterPos: [number, number, number];
}

function isAllowedInteriorId(id: string): id is InteriorId {
  return (ALLOWED_INTERIOR_IDS as readonly string[]).includes(id);
}

function getInteriorJsonDef(id: string): InteriorJsonDef | null {
  const defs = (interiorsJson as unknown as { interiors: InteriorJsonDef[] }).interiors;
  return defs.find((item) => item.id === id) ?? null;
}

function boundsFromInteriorJson(def: InteriorJsonDef): PlayableBounds {
  const a = blenderToBabylon([def.bounds.minX, def.bounds.minY, 0]);
  const b = blenderToBabylon([def.bounds.maxX, def.bounds.maxY, 0]);
  return {
    minX: Math.min(a.x, b.x),
    maxX: Math.max(a.x, b.x),
    minZ: Math.min(a.z, b.z),
    maxZ: Math.max(a.z, b.z),
  };
}

function isGroundMesh(mesh: AbstractMesh): boolean {
  if (resolveTag(mesh) === "GROUND") return true;
  const parts = collectNameChain(mesh).split("|");
  return parts.some(
    (part) =>
      /^INTERIOR_.*_GROUND($|_)/.test(part) || part === "GROUND" || part.startsWith("GROUND_"),
  );
}

function hasInteriorNamedGround(mesh: AbstractMesh): boolean {
  const parts = collectNameChain(mesh).split("|");
  return parts.some((part) => /^INTERIOR_.*_GROUND($|_)/.test(part));
}

function hasSurfaceBelowProbes(probes: AbstractMesh[], feet: Vector3): boolean {
  const ray = new Ray(new Vector3(feet.x, feet.y + 2.0, feet.z), new Vector3(0, -1, 0), 6.0);
  for (const probe of probes) {
    if (!probe || probe.isDisposed()) continue;
    try {
      probe.computeWorldMatrix(true);
      const info = probe.intersects(ray, false);
      if (info.hit && info.pickedPoint) {
        const y = info.pickedPoint.y;
        if (y <= feet.y + 0.9 && y >= feet.y - 1.5) return true;
      }
    } catch {
      // Fall back to bounding-box coverage below.
    }
  }
  for (const probe of probes) {
    if (!probe || probe.isDisposed()) continue;
    const bb = probe.getBoundingInfo().boundingBox;
    const min = bb.minimumWorld;
    const max = bb.maximumWorld;
    if (
      feet.x >= min.x - 0.08 &&
      feet.x <= max.x + 0.08 &&
      feet.z >= min.z - 0.08 &&
      feet.z <= max.z + 0.08 &&
      min.y <= feet.y + 0.9 &&
      max.y >= feet.y - 1.5
    ) {
      return true;
    }
  }
  return false;
}

function disposePartialRoom(
  container: AssetContainer,
  proxies: Mesh[],
  activated: boolean,
): void {
  for (const proxy of proxies) {
    try {
      if (!proxy.isDisposed()) proxy.dispose(false, false);
    } catch {
      // best effort cleanup
    }
  }
  try {
    if (activated) container.removeAllFromScene();
  } catch {
    // ignore removal errors during failure cleanup
  }
  try {
    container.dispose();
  } catch {
    // ignore container disposal errors during failure cleanup
  }
}

/**
 * Lazily load and validate a single interior GLB off-scene.
 * Nothing is mounted or enabled until RoomHandle.activate() is called synchronously
 * inside the interior transaction commit.
 */
export async function loadInterior(
  scene: Scene,
  id: string,
  qualityLevel: QualityLevel = "high",
): Promise<RoomHandle> {
  if (!isAllowedInteriorId(id)) {
    throw new Error(`Unsupported interior id: ${id}`);
  }
  const def = getInteriorJsonDef(id);
  if (!def) {
    throw new Error(`Missing interior definition for id: ${id}`);
  }

  const packageName = `interiors/${id}.glb`;
  let loaded: Awaited<ReturnType<typeof loadGlbContainer>>;
  try {
    loaded = await loadGlbContainer(scene, `models/${packageName}`);
  } catch (err) {
    const detail = err instanceof Error ? err.message : String(err);
    throw new Error(`Failed to load interior "${id}" (${packageName}): ${detail}`);
  }

  const { container } = loaded;
  const buckets: ProxyBuckets = createProxyBuckets();
  let activated = false;

  try {
    // Only the room's own materials are processed — never scene.materials or shared HDRI.
    applyV2MaterialRules(container.materials ?? []);
    for (const mat of container.materials ?? []) {
      if (mat instanceof PBRMaterial && !mat.needAlphaBlending()) {
        bindCampusIrradiance(mat);
      }
    }

    const textures = collectMaterialTextures(container.materials ?? []);
    const aniso = qualityLevel === "high" ? 4 : 1;
    for (const texture of textures) {
      try {
        texture.anisotropicFilteringLevel = aniso;
      } catch {
        // ignore
      }
    }

    let hasInteriorGround = false;
    let unionMin = new Vector3(Infinity, Infinity, Infinity);
    let unionMax = new Vector3(-Infinity, -Infinity, -Infinity);
    let geometryMeshes = 0;

    for (const mesh of container.meshes) {
      mesh.isPickable = false;
      mesh.checkCollisions = false;
      mesh.receiveShadows = false;
      mesh.computeWorldMatrix(true);

      const vertexCount = mesh.getTotalVertices ? mesh.getTotalVertices() : 0;
      if (vertexCount > 0) {
        geometryMeshes++;
        const bb = mesh.getBoundingInfo().boundingBox;
        unionMin = Vector3.Minimize(unionMin, bb.minimumWorld);
        unionMax = Vector3.Maximize(unionMax, bb.maximumWorld);
      }

      if (isGroundMesh(mesh)) {
        if (hasInteriorNamedGround(mesh)) hasInteriorGround = true;
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.collisionMask = 0;
        registerProxyMeshes(mesh, scene, "ground", buckets, { disabled: true });
        continue;
      }

      if (resolveTag(mesh) === "COLLIDE") {
        if (isCollideProxyShell(mesh)) {
          mesh.isVisible = false;
        }
        mesh.checkCollisions = true;
        mesh.collisionGroup = 2;
        mesh.collisionMask = 0;
        registerProxyMeshes(mesh, scene, "collider", buckets, { disabled: true });
      }
    }

    if (geometryMeshes === 0) {
      throw new Error(`interior "${id}" has no renderable geometry`);
    }
    if (!hasInteriorGround) {
      throw new Error(`interior "${id}" is missing required INTERIOR_*_GROUND mesh`);
    }
    const boundsFinite =
      Number.isFinite(unionMin.x) &&
      Number.isFinite(unionMin.y) &&
      Number.isFinite(unionMin.z) &&
      Number.isFinite(unionMax.x) &&
      Number.isFinite(unionMax.y) &&
      Number.isFinite(unionMax.z);
    if (!boundsFinite) {
      throw new Error(`interior "${id}" has a non-finite world bounding box`);
    }
    const spanX = unionMax.x - unionMin.x;
    const spanY = unionMax.y - unionMin.y;
    const spanZ = unionMax.z - unionMin.z;
    if (!(spanX > 1e-4) || !(spanY > 1e-4) || !(spanZ > 1e-4)) {
      throw new Error(`interior "${id}" has a degenerate world bounding box`);
    }
    if (buckets.probeMeshes.length === 0) {
      throw new Error(`interior "${id}" produced no ground/collision probes`);
    }

    const enterFeet = blenderToBabylon(def.enterPos);
    if (!hasSurfaceBelowProbes(buckets.probeMeshes, enterFeet)) {
      throw new Error(`interior "${id}" has no walkable surface below the entrance`);
    }

    let instanceCount = 0;
    for (const mesh of container.meshes) {
      if (mesh.isVisible) instanceCount += instanceCountForMesh(mesh);
    }

    const proxies: AbstractMesh[] = [...buckets.collisionProxies, ...buckets.groundProxies];
    const probes: AbstractMesh[] = [...buckets.probeMeshes];
    const meshes: AbstractMesh[] = [...container.meshes];
    const boundsBabylon = boundsFromInteriorJson(def);

    let disposed = false;

    const handle: RoomHandle = {
      id,
      packageName,
      container,
      meshes,
      proxies,
      probes,
      collisionProxies: buckets.collisionProxies,
      groundProxies: buckets.groundProxies,
      textures,
      instanceCount,
      boundsBabylon,
      activate(): void {
        if (disposed) throw new Error(`Room "${id}" has already been disposed`);
        if (activated) return;
        container.addAllToScene();
        for (const proxy of buckets.collisionProxies) proxy.setEnabled(true);
        for (const proxy of buckets.groundProxies) proxy.setEnabled(true);
        activated = true;
      },
      dispose(): void {
        if (disposed) return;
        disposed = true;
        disposePartialRoom(container, proxies as Mesh[], activated);
        activated = false;
      },
      isActive(): boolean {
        return activated && !disposed;
      },
    };
    return handle;
  } catch (err) {
    disposePartialRoom(
      container,
      [...buckets.collisionProxies, ...buckets.groundProxies],
      activated,
    );
    const detail = err instanceof Error ? err.message : String(err);
    throw new Error(`Invalid interior "${id}": ${detail}`);
  }
}
