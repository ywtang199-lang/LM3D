import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import layoutJson from "../../data/campus-layout.json";
import buildingsJson from "../../data/buildings.json";
import { blenderToBabylon, yawPitchFromDirection, clampPitch, Vec3Tuple } from "./coords";

export interface Viewpoint {
  id: string;
  label: string;
  pos: Vec3Tuple;
  target: Vec3Tuple;
}

export interface PlayableBounds {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export interface SpawnSetup {
  feetBlender: Vec3Tuple;
  feetBabylon: Vector3;
  eyeBabylon: Vector3;
  lookAtBabylon: Vector3;
  yaw: number;
  pitch: number;
}

export interface ViewpointSetup {
  free: boolean;
  eyeBabylon: Vector3;
  feetBabylon: Vector3;
  yaw: number;
  pitch: number;
}

export const layout = layoutJson;
export const buildingsData = buildingsJson;
export const viewpoints = layoutJson.meta.viewpoints as Viewpoint[];
export const EYE_HEIGHT: number = layoutJson.meta.spawn.eyeHeight ?? 1.68;

export function getPlayableBoundsBabylon(): PlayableBounds {
  const p = layoutJson.meta.worldBounds.playable;
  const a = blenderToBabylon([p.minX, p.minY, 0]);
  const b = blenderToBabylon([p.maxX, p.maxY, 0]);
  return {
    minX: Math.min(a.x, b.x),
    maxX: Math.max(a.x, b.x),
    minZ: Math.min(a.z, b.z),
    maxZ: Math.max(a.z, b.z),
  };
}

export function getMovementBoundsBabylon(): PlayableBounds {
  const base = getPlayableBoundsBabylon();
  let { minX, maxX, minZ, maxZ } = base;
  const margin = 3;
  for (const vp of viewpoints) {
    if (vp.id === "aerial") continue;
    const p = blenderToBabylon(vp.pos);
    minX = Math.min(minX, p.x - margin);
    maxX = Math.max(maxX, p.x + margin);
    minZ = Math.min(minZ, p.z - margin);
    maxZ = Math.max(maxZ, p.z + margin);
  }
  return { minX, maxX, minZ, maxZ };
}

export function getDefaultSpawn(): SpawnSetup {
  const spawn = layoutJson.meta.spawn;
  const feetBabylon = blenderToBabylon(spawn.positionBlender);
  const eyeBabylon = new Vector3(feetBabylon.x, feetBabylon.y + EYE_HEIGHT, feetBabylon.z);
  const lookAtBabylon = blenderToBabylon(spawn.lookAtBlender);
  const { yaw, pitch } = yawPitchFromDirection(lookAtBabylon.subtract(eyeBabylon));
  return {
    feetBlender: [...spawn.positionBlender] as Vec3Tuple,
    feetBabylon,
    eyeBabylon,
    lookAtBabylon,
    yaw,
    pitch,
  };
}

export function getViewpointSetup(vp: Viewpoint): ViewpointSetup {
  const posBab = blenderToBabylon(vp.pos);
  const targetBab = blenderToBabylon(vp.target);
  const free = vp.id === "aerial";
  const eyeBabylon = posBab.clone();
  const feetBabylon = new Vector3(posBab.x, Math.max(0, posBab.y - EYE_HEIGHT), posBab.z);
  const { yaw, pitch } = yawPitchFromDirection(targetBab.subtract(posBab));
  return {
    free,
    eyeBabylon,
    feetBabylon,
    yaw,
    pitch: clampPitch(pitch),
  };
}

export function resolveViewpoint(idOrIndex: string | number): Viewpoint | null {
  if (typeof idOrIndex === "number") {
    if (!Number.isFinite(idOrIndex)) return null;
    return viewpoints[idOrIndex] ?? null;
  }
  const raw = String(idOrIndex).trim();
  if (!raw) return null;
  const byId = viewpoints.find((v) => v.id === raw);
  if (byId) return byId;
  const lower = raw.toLowerCase();
  const byIdLower = viewpoints.find((v) => v.id.toLowerCase() === lower);
  if (byIdLower) return byIdLower;
  if (/^\d+$/.test(raw)) {
    const n = parseInt(raw, 10);
    return viewpoints[n] ?? viewpoints[n - 1] ?? null;
  }
  return null;
}

export function getSpawnLookForFeet(feet: Vector3): { yaw: number; pitch: number; eyeBabylon: Vector3 } {
  const spawn = layoutJson.meta.spawn;
  const eyeBabylon = new Vector3(feet.x, feet.y + EYE_HEIGHT, feet.z);
  const lookAtBabylon = blenderToBabylon(spawn.lookAtBlender);
  const { yaw, pitch } = yawPitchFromDirection(lookAtBabylon.subtract(eyeBabylon));
  return { yaw, pitch: clampPitch(pitch), eyeBabylon };
}
