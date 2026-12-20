import {
  Matrix,
  Quaternion,
  SceneLoader,
  TransformNode,
  Vector3,
  type AbstractMesh,
  type AnimationGroup,
  type AssetContainer,
  type ISceneLoaderProgressEvent,
  type Scene,
} from "@babylonjs/core";
import "@babylonjs/loaders/glTF";
import { avatarSlot, hasCustomAvatar } from "virtual:campus-v2-manifest";
import { blenderToBabylon } from "../world/coords";
import { configureDracoDecoder } from "../world/loadCampus";
import { resolveGlbLoadTarget } from "../world/modelUrls";

export type AvatarSource = "procedural" | "custom";
export type CustomAvatarForward = "+X" | "-X" | "+Y" | "-Y";
export type AvatarAnimKey = "idle" | "walk" | "run" | "jump" | "sit";

export interface AvatarSlotConfig {
  heightM: number;
  forward: CustomAvatarForward;
  yawDeg: number;
  maxTris: number;
}

export interface CustomAvatarMotionState {
  speed: number;
  grounded: boolean;
  flying: boolean;
  sprinting: boolean;
}

export interface CustomAvatarHandle {
  readonly root: TransformNode;
  readonly container: AssetContainer;
  readonly meshes: AbstractMesh[];
  readonly animationGroups: AnimationGroup[];
  readonly availableAnimations: Partial<Record<AvatarAnimKey, string>>;
  update(dt: number, state: CustomAvatarMotionState): void;
  setEnabled(enabled: boolean): void;
  dispose(): void;
}

export const AVATAR_CUSTOM_MODEL_PATH = "custom_models/student_avatar.glb";

const ANIM_KEYS: AvatarAnimKey[] = ["idle", "walk", "run", "jump", "sit"];
const DEFAULT_FORWARD: CustomAvatarForward = "-Y";
const DEFAULT_SLOT: AvatarSlotConfig = {
  heightM: 1.72,
  forward: DEFAULT_FORWARD,
  yawDeg: 0,
  maxTris: 35000,
};

let activeAvatarSource: AvatarSource = "procedural";

export function getActiveAvatarSource(): AvatarSource {
  return activeAvatarSource;
}

export function setActiveAvatarSource(source: AvatarSource): void {
  activeAvatarSource = source;
}

export function getAvatarSlotManifest(): { hasCustomAvatar: boolean; avatarSlot: AvatarSlotConfig } {
  const slot = (avatarSlot ?? DEFAULT_SLOT) as AvatarSlotConfig;
  return {
    hasCustomAvatar: Boolean(hasCustomAvatar),
    avatarSlot: {
      heightM: Number.isFinite(slot.heightM) && slot.heightM > 0 ? slot.heightM : DEFAULT_SLOT.heightM,
      forward: slot.forward ?? DEFAULT_FORWARD,
      yawDeg: Number.isFinite(slot.yawDeg) ? slot.yawDeg : DEFAULT_SLOT.yawDeg,
      maxTris: Number.isFinite(slot.maxTris) && slot.maxTris > 0 ? slot.maxTris : DEFAULT_SLOT.maxTris,
    },
  };
}

/**
 * Map the configured source forward axis through the project's Blender->Babylon
 * coordinate mapping, then rotate around Y so the character faces the controller's
 * local forward (+Z), adding the configured yawDeg.
 */
export function avatarAlignYawRad(forward: CustomAvatarForward, yawDeg: number): number {
  const forwardVectors: Record<CustomAvatarForward, [number, number, number]> = {
    "+X": [1, 0, 0],
    "-X": [-1, 0, 0],
    "+Y": [0, 1, 0],
    "-Y": [0, -1, 0],
  };
  const mapped = blenderToBabylon(forwardVectors[forward] ?? forwardVectors[DEFAULT_FORWARD]);
  const solveToControllerForward = -Math.atan2(mapped.x, mapped.z);
  return solveToControllerForward + (yawDeg * Math.PI) / 180;
}

function isRootLikeNode(node: unknown, rootSet: Set<unknown>): boolean {
  if (rootSet.has(node)) return true;
  const transform = node as TransformNode | null;
  if (!transform || typeof transform.name !== "string") return false;
  const lower = transform.name.toLowerCase();
  if (!/(^|[^a-z])(root|armature|scene)([^a-z]|$)/.test(lower)) return false;
  return !transform.parent || rootSet.has(transform.parent);
}

function pickAnimation(
  groups: AnimationGroup[],
  key: AvatarAnimKey,
): AnimationGroup | null {
  let best: AnimationGroup | null = null;
  let bestScore = Infinity;
  for (const group of groups) {
    const lower = (group.name || "").toLowerCase().trim();
    if (!lower) continue;
    const tokens = lower.split(/[^a-z]+/).filter(Boolean);
    let score = Infinity;
    if (lower === key) score = 0;
    else if (tokens.includes(key)) score = 1 + lower.length * 0.001;
    else if (lower.includes(key)) score = 2 + lower.length * 0.001;
    if (score < bestScore) {
      bestScore = score;
      best = group;
    }
  }
  return best;
}

function buildCustomAvatarHandle(
  scene: Scene,
  parent: TransformNode,
  container: AssetContainer,
  slot: AvatarSlotConfig,
): CustomAvatarHandle {
  const rootNodes = container.rootNodes.slice();
  if (rootNodes.length === 0) {
    throw new Error("avatar glb has no root nodes");
  }

  let triangles = 0;
  for (const mesh of container.meshes) {
    const indices = mesh.getTotalIndices ? mesh.getTotalIndices() : 0;
    if (indices > 0) triangles += Math.round(indices / 3);
  }
  if (triangles > slot.maxTris) {
    throw new Error(`avatar triangle budget exceeded: ${triangles} > ${slot.maxTris}`);
  }

  let min = new Vector3(Infinity, Infinity, Infinity);
  let max = new Vector3(-Infinity, -Infinity, -Infinity);
  let geometryMeshes = 0;
  for (const node of rootNodes) {
    try {
      node.computeWorldMatrix(true);
    } catch {
      // ignore
    }
  }
  for (const mesh of container.meshes) {
    mesh.computeWorldMatrix(true);
    const vertexCount = mesh.getTotalVertices ? mesh.getTotalVertices() : 0;
    if (vertexCount === 0) continue;
    geometryMeshes++;
    const bb = mesh.getBoundingInfo().boundingBox;
    min = Vector3.Minimize(min, bb.minimumWorld);
    max = Vector3.Maximize(max, bb.maximumWorld);
  }
  if (geometryMeshes === 0) {
    throw new Error("avatar glb has no geometry");
  }
  const boundsFinite =
    Number.isFinite(min.x) &&
    Number.isFinite(min.y) &&
    Number.isFinite(min.z) &&
    Number.isFinite(max.x) &&
    Number.isFinite(max.y) &&
    Number.isFinite(max.z);
  if (!boundsFinite) {
    throw new Error("avatar glb has a non-finite bounding box");
  }
  const rawHeight = max.y - min.y;
  if (!(rawHeight > 1e-4)) {
    throw new Error("avatar glb has degenerate height");
  }

  // Normalize hidden animations: stop auto-play and strip root-motion translation.
  const rootSet = new Set<unknown>(rootNodes);
  for (const group of container.animationGroups) {
    try {
      group.stop();
    } catch {
      // ignore
    }
    for (const targeted of [...group.targetedAnimations]) {
      const animation = targeted.animation as unknown as {
        targetProperty?: string;
        target?: unknown;
      };
      const prop = animation?.targetProperty ?? "";
      const target = (targeted.target ?? animation?.target) as unknown;
      if (isRootLikeNode(target, rootSet) && /position/i.test(prop)) {
        try {
          group.removeTargetedAnimation(targeted.animation);
        } catch {
          // ignore
        }
      }
    }
  }

  const yawRad = avatarAlignYawRad(slot.forward, slot.yawDeg);
  const scale = slot.heightM / rawHeight;

  // Bounds after uniform scale + Y rotation, expressed in the normalizer's parent space.
  const rotateScale = Matrix.Compose(
    new Vector3(scale, scale, scale),
    Quaternion.RotationYawPitchRoll(yawRad, 0, 0),
    Vector3.Zero(),
  );
  let rotatedMin = new Vector3(Infinity, Infinity, Infinity);
  let rotatedMax = new Vector3(-Infinity, -Infinity, -Infinity);
  const tmp = new Vector3();
  for (const x of [min.x, max.x]) {
    for (const y of [min.y, max.y]) {
      for (const z of [min.z, max.z]) {
        Vector3.TransformCoordinatesFromFloatsToRef(x, y, z, rotateScale, tmp);
        rotatedMin = Vector3.Minimize(rotatedMin, tmp);
        rotatedMax = Vector3.Maximize(rotatedMax, tmp);
      }
    }
  }

  const normalizer = new TransformNode("PLAYER_AVATAR_CUSTOM_SLOT", scene);
  normalizer.parent = parent;
  normalizer.rotation.set(0, yawRad, 0);
  normalizer.scaling.set(scale, scale, scale);
  normalizer.position.set(
    -(rotatedMin.x + rotatedMax.x) / 2,
    -rotatedMin.y,
    -(rotatedMin.z + rotatedMax.z) / 2,
  );

  try {
    container.addAllToScene();
    for (const node of rootNodes) {
      node.parent = normalizer;
    }
    for (const mesh of container.meshes) {
      mesh.isPickable = false;
      mesh.checkCollisions = false;
      mesh.receiveShadows = false;
    }
  } catch (err) {
    try {
      normalizer.dispose();
    } catch {
      // ignore
    }
    throw err;
  }
  normalizer.computeWorldMatrix(true);

  const groups = container.animationGroups.slice();
  const available: Partial<Record<AvatarAnimKey, AnimationGroup>> = {};
  const availableNames: Partial<Record<AvatarAnimKey, string>> = {};
  for (const key of ANIM_KEYS) {
    const picked = pickAnimation(groups, key);
    if (picked) {
      available[key] = picked;
      availableNames[key] = picked.name;
    }
  }

  let disposed = false;
  let currentKey: AvatarAnimKey | null = null;

  const resolveAnimKey = (key: AvatarAnimKey): AvatarAnimKey | null => {
    const chain: AvatarAnimKey[] =
      key === "run"
        ? ["run", "walk", "idle"]
        : key === "walk"
          ? ["walk", "run", "idle"]
          : key === "jump"
            ? ["jump", "idle"]
            : key === "sit"
              ? ["sit", "idle"]
              : ["idle"];
    for (const candidate of chain) {
      if (available[candidate]) return candidate;
    }
    return null;
  };

  const playKey = (key: AvatarAnimKey): void => {
    const resolved = resolveAnimKey(key);
    if (!resolved) {
      if (currentKey !== null) {
        for (const group of groups) {
          if (group.isPlaying) group.stop();
        }
        currentKey = null;
      }
      return;
    }
    if (currentKey === resolved) return;
    for (const group of groups) {
      if (group.isPlaying) group.stop();
    }
    const target = available[resolved];
    if (!target) {
      currentKey = null;
      return;
    }
    try {
      target.start(true, 1.0);
      currentKey = resolved;
    } catch {
      currentKey = null;
    }
  };

  const handle: CustomAvatarHandle = {
    root: normalizer,
    container,
    meshes: container.meshes.slice(),
    animationGroups: groups,
    availableAnimations: availableNames,
    update(_dt: number, state: CustomAvatarMotionState): void {
      if (disposed) return;
      let key: AvatarAnimKey = "idle";
      if (state.flying) {
        key = state.speed > 0.6 ? "run" : "jump";
      } else if (!state.grounded) {
        key = "jump";
      } else if (state.speed > 0.25) {
        key = state.sprinting ? "run" : "walk";
      }
      playKey(key);
    },
    setEnabled(enabled: boolean): void {
      if (disposed) return;
      normalizer.setEnabled(enabled);
    },
    dispose(): void {
      if (disposed) return;
      disposed = true;
      for (const group of groups) {
        try {
          group.stop();
        } catch {
          // ignore
        }
      }
      try {
        container.removeAllFromScene();
      } catch {
        // ignore
      }
      try {
        container.dispose();
      } catch {
        // ignore
      }
      try {
        normalizer.dispose();
      } catch {
        // ignore
      }
    },
  };
  return handle;
}

export interface LoadCustomAvatarOptions {
  parent: TransformNode;
  slot?: AvatarSlotConfig;
  onProgress?: (event: ISceneLoaderProgressEvent) => void;
}

export async function loadCustomAvatar(
  scene: Scene,
  options: LoadCustomAvatarOptions,
): Promise<CustomAvatarHandle> {
  const slot = options.slot ?? getAvatarSlotManifest().avatarSlot;
  configureDracoDecoder();
  const target = await resolveGlbLoadTarget(AVATAR_CUSTOM_MODEL_PATH);
  let container: AssetContainer | null = null;
  try {
    container = await SceneLoader.LoadAssetContainerAsync(
      target.rootUrl,
      target.sceneFilename,
      scene,
      options.onProgress,
      ".glb",
    );
    return buildCustomAvatarHandle(scene, options.parent, container, slot);
  } catch (err) {
    try {
      container?.dispose();
    } catch {
      // ignore cleanup errors
    }
    throw err;
  }
}
