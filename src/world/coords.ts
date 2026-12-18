import { Vector3 } from "@babylonjs/core/Maths/math.vector";

export type Vec3Tuple = [number, number, number];

export interface YawPitch {
  yaw: number;
  pitch: number;
}

/**
 * Blender (X=East, Y=North, Z=Up) -> Babylon Y-up left-handed world.
 * Blender (x, y, z) ===> Babylon (-x, z, -y)
 */
export function blenderToBabylon(b: readonly number[]): Vector3 {
  return new Vector3(-(b[0] ?? 0), b[2] ?? 0, -(b[1] ?? 0));
}

/**
 * Babylon (x, y, z) -> Blender (X=East, Y=North, Z=Up)
 * Babylon (x, y, z) ===> Blender (-x, -z, y)
 */
export function babylonToBlender(v: { x: number; y: number; z: number }): Vec3Tuple {
  return [-v.x, -v.z, v.y];
}

export function clampPitch(pitch: number): number {
  const limit = Math.PI / 2 - 0.03;
  return Math.max(-limit, Math.min(limit, pitch));
}

export function normalizeAngle(angle: number): number {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

/**
 * Babylon camera yaw/pitch from a look direction.
 * forward(yaw, pitch) = (sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
 * Babylon camera.rotation.x = -pitch, camera.rotation.y = yaw
 */
export function yawPitchFromDirection(dir: { x: number; y: number; z: number }): YawPitch {
  const horizontal = Math.hypot(dir.x, dir.z);
  const yaw = Math.atan2(dir.x, dir.z);
  const pitch = Math.atan2(dir.y, horizontal);
  return { yaw, pitch: clampPitch(pitch) };
}

export function directionFromYawPitch(yaw: number, pitch: number): Vector3 {
  const cp = Math.cos(pitch);
  return new Vector3(Math.sin(yaw) * cp, Math.sin(pitch), Math.cos(yaw) * cp);
}

/**
 * Convert a Blender ground heading (degrees, 0 = North/+Y, 90 = East/+X) to Babylon yaw.
 */
export function blenderYawDegToBabylonYaw(yawDeg: number): number {
  const rad = (yawDeg * Math.PI) / 180;
  const dirB = new Vector3(-Math.sin(rad), 0, -Math.cos(rad));
  return Math.atan2(dirB.x, dirB.z);
}

export function toRadians(deg: number): number {
  return (deg * Math.PI) / 180;
}
