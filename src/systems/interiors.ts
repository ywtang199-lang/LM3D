import {
  Color3,
  Color4,
  DirectionalLight,
  HemisphericLight,
  PointLight,
  Scene,
  Vector3,
  type AbstractMesh,
} from "@babylonjs/core";
import interiorsJson from "../../data/interiors.json";
import { blenderToBabylon, clampPitch, yawPitchFromDirection, type Vec3Tuple } from "../world/coords";
import type { PlayableBounds } from "../world/layout";
import type { ControlMode, FpsController } from "../player/fpsController";
import type { AtmosphereController } from "./atmosphere";
import type { QualityLevel } from "./quality";
import type { RoomHandle } from "../world/loadInterior";

export interface InteriorSecondaryDoor {
  pos: Vec3Tuple;
  triggerRadius: number;
}

export interface InteriorDef {
  id: string;
  label: string;
  building: string;
  origin: Vec3Tuple;
  roomSize: Vec3Tuple;
  bounds: { minX: number; maxX: number; minY: number; maxY: number };
  enterPos: Vec3Tuple;
  enterLookAt: Vec3Tuple;
  exteriorDoor: Vec3Tuple;
  exteriorReturnPos: Vec3Tuple;
  exteriorReturnLookAt: Vec3Tuple;
  triggerRadius: number;
  /** Contract §2: optional extra exterior entrances reusing the same interior id. */
  readonly secondaryDoors?: ReadonlyArray<InteriorSecondaryDoor>;
  lighting: {
    hemiIntensity: number;
    hemiDiffuse: Vec3Tuple;
    hemiGround: Vec3Tuple;
    clearColor: Vec3Tuple;
    lights: Array<{ pos: Vec3Tuple; color: Vec3Tuple; intensity: number; range: number }>;
  };
}

export interface InteriorLoadState {
  active: string | null;
  pending: string | null;
  epoch: number;
  error: string | null;
}

export interface InteriorManagerHooks {
  getQualityLevel?: () => QualityLevel;
  onPendingChange?: (def: InteriorDef | null) => void;
  onError?: (def: InteriorDef, message: string) => void;
  onEnterCommitted?: (def: InteriorDef, handle: RoomHandle) => void;
  onBeforeExit?: (def: InteriorDef) => void;
  onExitCommitted?: (def: InteriorDef) => void;
  onProbesChanged?: (probes: AbstractMesh[]) => void;
}

export const EXTERIOR_MAX_FLIGHT_HEIGHT = 72.0;

/**
 * Contract §2 / §1.4: an exterior door only triggers when the player's feet are on
 * the same storey as the door (|ΔZ| <= 0.60 m). Without this, a 2F corridor directly
 * above a 1F door (e.g. 3# 麓问楼 2F Z=4.27 over the 1F classroom door Z=0.42) would
 * wrongly offer / enter the 1F room.
 */
export const EXTERIOR_DOOR_MAX_LEVEL_DELTA = 0.6;

export interface NearestInteriorDoorInfo {
  id: string;
  label: string;
  building: string;
  door: Vec3Tuple;
  horizontalDistanceM: number;
  verticalDeltaM: number;
  triggerRadius: number;
}

interface LooseInteriorDebugApi {
  extensions?: Record<string, unknown>;
  getNearestInteriorDoor?: unknown;
}

export const INTERIORS = interiorsJson.interiors as InteriorDef[];

interface ExteriorEnvSnapshot {
  fogMode: number;
  sunEnabled: boolean;
  skyEnabled: boolean;
  hemiIntensity: number;
  hemiDiffuse: Color3;
  hemiGround: Color3;
  hemiSpecular: Color3;
  clearColor: Color4;
  environmentIntensity: number;
  bloomWeight: number | null;
}

interface PoseSnapshot {
  mode: ControlMode;
  feet: Vector3;
  yaw: number;
  pitch: number;
  freeEye: Vector3;
}

function boundsFromDef(def: InteriorDef): PlayableBounds {
  const a = blenderToBabylon([def.bounds.minX, def.bounds.minY, 0]);
  const b = blenderToBabylon([def.bounds.maxX, def.bounds.maxY, 0]);
  return {
    minX: Math.min(a.x, b.x),
    maxX: Math.max(a.x, b.x),
    minZ: Math.min(a.z, b.z),
    maxZ: Math.max(a.z, b.z),
  };
}

export class InteriorManager {
  private active: InteriorDef | null = null;
  private activeHandle: RoomHandle | null = null;
  private nearby: InteriorDef | null = null;
  private nearbyDist = Infinity;
  private nearbyVerticalDelta = 0;
  private nearbyDoor: Vec3Tuple | null = null;
  private nearbyRadius = 0;
  private debugHooksInstalled = false;
  private pending: InteriorDef | null = null;
  private pendingPromise: Promise<boolean> | null = null;
  private pendingEpoch = 0;
  private epoch = 0;
  private error: string | null = null;
  private exteriorProbeMeshes: AbstractMesh[] = [];
  private currentBounds: PlayableBounds;
  private currentMaxFlight = EXTERIOR_MAX_FLIGHT_HEIGHT;
  private exteriorEnv: ExteriorEnvSnapshot | null = null;
  private readonly initialFogMode: number;
  private readonly roomLights: PointLight[];
  private readonly hooks: InteriorManagerHooks;

  constructor(
    private readonly scene: Scene,
    private readonly hemi: HemisphericLight,
    private readonly sun: DirectionalLight,
    private readonly skyMesh: AbstractMesh,
    private readonly exteriorBounds: PlayableBounds,
    private readonly controller: FpsController,
    private readonly atmosphere: AtmosphereController,
    private readonly defaultPipeline: { bloomWeight: number } | null = null,
    hooks: InteriorManagerHooks = {},
  ) {
    this.hooks = hooks;
    this.initialFogMode = scene.fogMode;
    this.currentBounds = exteriorBounds;
    this.roomLights = [0, 1].map((idx) => {
      const pl = new PointLight(`INTERIOR_POINT_${idx}`, new Vector3(0, 5, 0), scene);
      pl.setEnabled(false);
      pl.intensity = 1.0;
      pl.range = 24;
      pl.specular = new Color3(0.35, 0.35, 0.35);
      return pl;
    });
  }

  getActive(): InteriorDef | null {
    return this.active;
  }

  getActiveHandle(): RoomHandle | null {
    return this.activeHandle;
  }

  getNearby(): InteriorDef | null {
    return this.nearby;
  }

  getById(id: string): InteriorDef | null {
    return INTERIORS.find((item) => item.id === id) ?? null;
  }

  getInteriorLoadState(): InteriorLoadState {
    return {
      active: this.active?.id ?? null,
      pending: this.pending?.id ?? null,
      epoch: this.epoch,
      error: this.error,
    };
  }

  setExteriorProbes(meshes: AbstractMesh[]): void {
    this.exteriorProbeMeshes = [...meshes];
    if (!this.active) {
      this.controller.setProbeMeshes(this.exteriorProbeMeshes);
      this.hooks.onProbesChanged?.(this.exteriorProbeMeshes);
    }
  }

  /**
   * Cancel any in-flight interior load (exit, teleport, respawn, viewpoint change).
   * Always bumps epoch, even when no room is active, so stale loads are discarded.
   */
  cancelPending(): void {
    const hadPending = this.pending !== null || this.pendingPromise !== null;
    this.epoch++;
    this.pending = null;
    this.pendingPromise = null;
    this.pendingEpoch = 0;
    if (hadPending) {
      this.error = null;
      this.hooks.onPendingChange?.(null);
    }
  }

  /**
   * Synchronously accept an interior entry request.
   * Returns true when accepted (or already active), false for an invalid id.
   */
  enter(id: string): boolean {
    const def = this.getById(id);
    if (!def) return false;
    if (this.active?.id === id) {
      if (this.pending && this.pending.id !== id) this.cancelPending();
      return true;
    }
    if (this.pending?.id === id && this.pendingPromise) return true;
    void this.startEnter(def);
    return true;
  }

  /**
   * Accept an interior entry request and resolve true only once the room has been
   * validated, mounted and committed. Duplicate requests share the same Promise.
   */
  enterAsync(id: string): Promise<boolean> {
    const def = this.getById(id);
    if (!def) return Promise.resolve(false);
    if (this.active?.id === id) {
      if (this.pending && this.pending.id !== id) this.cancelPending();
      return Promise.resolve(true);
    }
    if (this.pending?.id === id && this.pendingPromise) return this.pendingPromise;
    return this.startEnter(def);
  }

  private startEnter(def: InteriorDef): Promise<boolean> {
    this.epoch++;
    const myEpoch = this.epoch;
    this.pending = def;
    this.pendingEpoch = myEpoch;
    this.error = null;
    this.hooks.onPendingChange?.(def);
    const promise = this.loadAndCommit(def, myEpoch).finally(() => {
      if (this.pendingEpoch === myEpoch && this.epoch === myEpoch) {
        this.pending = null;
        this.pendingPromise = null;
        this.pendingEpoch = 0;
      }
    });
    this.pendingPromise = promise;
    return promise;
  }

  private isStale(id: string, myEpoch: number): boolean {
    return this.epoch !== myEpoch || this.pendingEpoch !== myEpoch || this.pending?.id !== id;
  }

  private async loadAndCommit(def: InteriorDef, myEpoch: number): Promise<boolean> {
    let handle: RoomHandle | null = null;
    try {
      // Dynamic import keeps the interior loader (and all interior-only code) out of the entry chunk.
      const { loadInterior } = await import("../world/loadInterior");
      if (this.isStale(def.id, myEpoch)) return false;
      const quality = this.hooks.getQualityLevel?.() ?? "high";
      handle = await loadInterior(this.scene, def.id, quality);
      if (this.isStale(def.id, myEpoch)) {
        this.safeDispose(handle);
        return false;
      }
      this.commitEnter(def, handle);
      handle = null;
      return true;
    } catch (err) {
      if (handle) this.safeDispose(handle);
      if (this.isStale(def.id, myEpoch)) return false;
      const message = err instanceof Error ? err.message : String(err);
      this.error = message;
      this.pending = null;
      this.pendingPromise = null;
      this.pendingEpoch = 0;
      this.hooks.onPendingChange?.(null);
      this.hooks.onError?.(def, message);
      return false;
    }
  }

  private captureEnv(): ExteriorEnvSnapshot {
    return {
      fogMode: this.scene.fogMode,
      sunEnabled: this.sun.isEnabled(),
      skyEnabled: this.skyMesh.isEnabled(),
      hemiIntensity: this.hemi.intensity,
      hemiDiffuse: this.hemi.diffuse.clone(),
      hemiGround: this.hemi.groundColor.clone(),
      hemiSpecular: this.hemi.specular.clone(),
      clearColor: this.scene.clearColor.clone(),
      environmentIntensity: this.scene.environmentIntensity,
      bloomWeight: this.defaultPipeline ? this.defaultPipeline.bloomWeight : null,
    };
  }

  private applyEnvSnapshot(snap: ExteriorEnvSnapshot): void {
    this.scene.fogMode = snap.fogMode;
    this.sun.setEnabled(snap.sunEnabled);
    this.skyMesh.setEnabled(snap.skyEnabled);
    this.hemi.intensity = snap.hemiIntensity;
    this.hemi.diffuse.copyFrom(snap.hemiDiffuse);
    this.hemi.groundColor.copyFrom(snap.hemiGround);
    this.hemi.specular.copyFrom(snap.hemiSpecular);
    this.scene.clearColor.copyFrom(snap.clearColor);
    this.scene.environmentIntensity = snap.environmentIntensity;
    if (this.defaultPipeline && snap.bloomWeight !== null) {
      this.defaultPipeline.bloomWeight = snap.bloomWeight;
    }
  }

  private applyInteriorLighting(def: InteriorDef): void {
    this.sun.setEnabled(false);
    this.skyMesh.setEnabled(false);
    this.scene.fogMode = Scene.FOGMODE_NONE;
    this.scene.environmentIntensity = 0.25;
    if (this.defaultPipeline) this.defaultPipeline.bloomWeight = 0.07;
    const lc = def.lighting;
    this.scene.clearColor.copyFromFloats(lc.clearColor[0], lc.clearColor[1], lc.clearColor[2], 1);
    this.hemi.intensity = lc.hemiIntensity;
    this.hemi.diffuse.set(lc.hemiDiffuse[0], lc.hemiDiffuse[1], lc.hemiDiffuse[2]);
    this.hemi.groundColor.set(lc.hemiGround[0], lc.hemiGround[1], lc.hemiGround[2]);
    this.hemi.specular.set(0.18, 0.18, 0.18);

    this.roomLights.forEach((pl, i) => {
      const cfg = lc.lights[i];
      if (!cfg) {
        pl.setEnabled(false);
        return;
      }
      pl.position.copyFrom(blenderToBabylon(cfg.pos));
      pl.diffuse.set(cfg.color[0], cfg.color[1], cfg.color[2]);
      pl.intensity = cfg.intensity;
      pl.range = cfg.range;
      pl.setEnabled(true);
    });
  }

  private restoreExteriorEnvironment(): void {
    if (this.exteriorEnv) {
      this.applyEnvSnapshot(this.exteriorEnv);
    } else {
      this.sun.setEnabled(true);
      this.skyMesh.setEnabled(true);
      this.scene.fogMode = this.initialFogMode;
      if (this.defaultPipeline) this.defaultPipeline.bloomWeight = 0.16;
    }
  }

  private capturePose(): PoseSnapshot {
    return {
      mode: this.controller.getMode(),
      feet: this.controller.getFeetBabylon().clone(),
      yaw: this.controller.getYaw(),
      pitch: this.controller.getPitch(),
      freeEye: this.controller.camera.position.clone(),
    };
  }

  private restorePose(pose: PoseSnapshot): void {
    if (pose.mode === "free") {
      this.controller.setFreeCamera(pose.freeEye, pose.yaw, pose.pitch);
    } else {
      this.controller.teleportFeet(pose.feet, pose.yaw, pose.pitch);
    }
  }

  private teleportIntoRoom(def: InteriorDef): void {
    const enterFeet = blenderToBabylon(def.enterPos);
    const enterEye = new Vector3(enterFeet.x, enterFeet.y + this.controller.eyeHeight, enterFeet.z);
    const lookTarget = blenderToBabylon(def.enterLookAt);
    const { yaw, pitch } = yawPitchFromDirection(lookTarget.subtract(enterEye));
    this.controller.teleportFeet(enterFeet, yaw, clampPitch(pitch));
  }

  /**
   * Single synchronous transaction: mount + enable the prebuilt room, atomically swap
   * probes, apply room lighting/bounds/spawn, update HUD hooks, then dispose any
   * previous room. Any exception restores the previous probes, pose and lighting.
   */
  private commitEnter(def: InteriorDef, handle: RoomHandle): void {
    const prevDef = this.active;
    const prevHandle = this.activeHandle;
    const prevBounds = this.currentBounds;
    const prevMaxFlight = this.currentMaxFlight;
    const prevPose = this.capturePose();
    const wasExterior = prevDef === null;
    const prevEnv = this.captureEnv();
    const roomBounds = boundsFromDef(def);
    const roomMaxFlight = Math.max(2.2, def.roomSize[2] - 2.0);

    try {
      handle.activate();
      if (wasExterior) {
        this.exteriorEnv = prevEnv;
      }
      this.applyInteriorLighting(def);
      this.controller.setMaxFlightHeight(roomMaxFlight);
      this.controller.setBounds(roomBounds);
      const roomProbes = handle.probes;
      this.controller.setProbeMeshes(roomProbes);
      this.hooks.onProbesChanged?.(roomProbes);
      this.teleportIntoRoom(def);

      this.active = def;
      this.activeHandle = handle;
      this.currentBounds = roomBounds;
      this.currentMaxFlight = roomMaxFlight;
      this.pending = null;
      this.pendingPromise = null;
      this.pendingEpoch = 0;
      this.error = null;

      this.hooks.onPendingChange?.(null);
      this.hooks.onEnterCommitted?.(def, handle);
    } catch (err) {
      // Roll back to the previous state (exterior or previously active room).
      if (wasExterior) this.exteriorEnv = null;
      this.active = prevDef;
      this.activeHandle = prevHandle;
      this.currentBounds = prevBounds;
      this.currentMaxFlight = prevMaxFlight;
      this.pending = def;
      this.pendingEpoch = this.epoch;

      const rollbackProbes = prevHandle ? prevHandle.probes : this.exteriorProbeMeshes;
      try {
        this.controller.setProbeMeshes(rollbackProbes);
        this.hooks.onProbesChanged?.(rollbackProbes);
      } catch {
        // ignore rollback probe failure
      }
      try {
        this.roomLights.forEach((pl) => pl.setEnabled(false));
        if (prevDef) this.applyInteriorLighting(prevDef);
        else this.applyEnvSnapshot(prevEnv);
      } catch {
        // ignore rollback lighting failure
      }
      try {
        this.controller.setBounds(prevBounds);
        this.controller.setMaxFlightHeight(prevMaxFlight);
        this.restorePose(prevPose);
      } catch {
        // ignore rollback pose failure
      }
      throw err;
    }

    // Switching A->B succeeded: dispose the previous room after the new one is live.
    if (prevHandle && prevHandle !== handle) {
      this.safeDispose(prevHandle);
    }
  }

  private safeDispose(handle: RoomHandle): void {
    try {
      handle.dispose();
    } catch (err) {
      console.warn(
        "[interiors] failed to dispose room handle:",
        err instanceof Error ? err.message : String(err),
      );
    }
  }

  exit(): boolean {
    this.cancelPending();
    if (!this.active) return false;
    const prev = this.active;
    const prevHandle = this.activeHandle;
    this.hooks.onBeforeExit?.(prev);

    // 1) Restore exterior probes first so no stale room proxy stays registered.
    this.controller.setProbeMeshes(this.exteriorProbeMeshes);
    this.hooks.onProbesChanged?.(this.exteriorProbeMeshes);

    // 2) Restore exterior lighting/atmosphere and bounds before teleporting back.
    this.roomLights.forEach((pl) => pl.setEnabled(false));
    this.restoreExteriorEnvironment();
    this.atmosphere.refresh();
    this.controller.setMaxFlightHeight(EXTERIOR_MAX_FLIGHT_HEIGHT);
    this.controller.setBounds(this.exteriorBounds);
    this.currentBounds = this.exteriorBounds;
    this.currentMaxFlight = EXTERIOR_MAX_FLIGHT_HEIGHT;

    const retFeet = blenderToBabylon(prev.exteriorReturnPos);
    const retEye = new Vector3(retFeet.x, retFeet.y + this.controller.eyeHeight, retFeet.z);
    const lookTarget = blenderToBabylon(prev.exteriorReturnLookAt);
    const { yaw, pitch } = yawPitchFromDirection(lookTarget.subtract(retEye));
    this.controller.teleportFeet(retFeet, yaw, clampPitch(pitch));

    this.active = null;
    this.activeHandle = null;
    this.error = null;
    this.exteriorEnv = null;

    if (prevHandle) this.safeDispose(prevHandle);
    this.nearby = null;
    this.nearbyDist = Infinity;
    this.nearbyVerticalDelta = 0;
    this.nearbyDoor = null;
    this.nearbyRadius = 0;
    this.hooks.onExitCommitted?.(prev);
    return true;
  }

  togglePortal(): string | null {
    if (this.active) {
      this.exit();
      return null;
    }
    if (this.nearby) {
      this.enter(this.nearby.id);
      return this.nearby.id;
    }
    return null;
  }

  updateProximity(playerBlender: Vec3Tuple): InteriorDef | null {
    this.installDebugHooks();
    if (this.active) {
      this.nearby = null;
      this.nearbyDist = Infinity;
      this.nearbyVerticalDelta = 0;
      this.nearbyDoor = null;
      this.nearbyRadius = 0;
      return null;
    }
    const hit = this.findNearestDoor(playerBlender);
    this.nearby = hit ? hit.def : null;
    this.nearbyDist = hit ? hit.distance : Infinity;
    this.nearbyVerticalDelta = hit ? hit.verticalDelta : 0;
    this.nearbyDoor = hit ? hit.door : null;
    this.nearbyRadius = hit ? hit.radius : 0;
    return this.nearby;
  }

  /**
   * Nearest same-storey exterior door within its trigger radius. Evaluates each
   * interior's primary door plus any secondary doors (Contract §2). Doors directly
   * above/below the player (|ΔZ| > 0.60 m) are ignored so upper-floor corridors
   * never trigger lower-floor rooms.
   */
  private findNearestDoor(playerBlender: Vec3Tuple): {
    def: InteriorDef;
    door: Vec3Tuple;
    radius: number;
    distance: number;
    verticalDelta: number;
  } | null {
    let best: {
      def: InteriorDef;
      door: Vec3Tuple;
      radius: number;
      distance: number;
      verticalDelta: number;
    } | null = null;
    const playerFeetZ = Number.isFinite(playerBlender[2]) ? playerBlender[2] : 0;
    for (const def of INTERIORS) {
      const doors: ReadonlyArray<{ pos: Vec3Tuple; triggerRadius: number }> = [
        { pos: def.exteriorDoor, triggerRadius: def.triggerRadius },
        ...(def.secondaryDoors ?? []),
      ];
      for (const entry of doors) {
        const dx = playerBlender[0] - entry.pos[0];
        const dy = playerBlender[1] - entry.pos[1];
        const distance = Math.hypot(dx, dy);
        if (distance > entry.triggerRadius) continue;
        const verticalDelta = Math.abs(playerFeetZ - entry.pos[2]);
        if (verticalDelta > EXTERIOR_DOOR_MAX_LEVEL_DELTA) continue;
        if (!best || distance < best.distance) {
          best = {
            def,
            door: [entry.pos[0], entry.pos[1], entry.pos[2]],
            radius: entry.triggerRadius,
            distance,
            verticalDelta,
          };
        }
      }
    }
    return best;
  }

  private describeDoor(hit: {
    def: InteriorDef;
    door: Vec3Tuple;
    radius: number;
    distance: number;
    verticalDelta: number;
  }): NearestInteriorDoorInfo {
    return {
      id: hit.def.id,
      label: hit.def.label,
      building: hit.def.building,
      door: [hit.door[0], hit.door[1], hit.door[2]],
      horizontalDistanceM: hit.distance,
      verticalDeltaM: hit.verticalDelta,
      triggerRadius: hit.radius,
    };
  }

  /**
   * Current nearest same-storey door (or the nearest door for an explicit Blender
   * position). Returns null inside an interior or when no same-storey door is in range.
   */
  getNearestInteriorDoor(playerBlender?: Vec3Tuple): NearestInteriorDoorInfo | null {
    this.installDebugHooks();
    if (this.active) return null;
    if (playerBlender) {
      const hit = this.findNearestDoor(playerBlender);
      if (!hit) return null;
      return this.describeDoor(hit);
    }
    if (!this.nearby) return null;
    return this.describeDoor({
      def: this.nearby,
      door: this.nearbyDoor ?? this.nearby.exteriorDoor,
      radius: this.nearbyRadius || this.nearby.triggerRadius,
      distance: this.nearbyDist,
      verticalDelta: this.nearbyVerticalDelta,
    });
  }

  /** Lazily expose read-only door diagnostics without modifying debugApi.ts. */
  private installDebugHooks(): void {
    if (this.debugHooksInstalled || typeof window === "undefined") return;
    const dbg = (window as unknown as { __campusDebug?: LooseInteriorDebugApi }).__campusDebug;
    if (!dbg) return;
    this.debugHooksInstalled = true;
    const queryFn = (playerBlender?: Vec3Tuple) => this.getNearestInteriorDoor(playerBlender);
    if (typeof dbg.getNearestInteriorDoor !== "function") dbg.getNearestInteriorDoor = queryFn;
    if (dbg.extensions && typeof dbg.extensions === "object" && !dbg.extensions.interiors) {
      dbg.extensions.interiors = {
        getNearestInteriorDoor: queryFn,
        getNearbyId: () => this.nearby?.id ?? null,
        getPromptText: () => this.getPromptText(),
      };
    }
  }

  getPromptText(): string | null {
    if (this.pending) {
      return `正在加载室内：${this.pending.label}…`;
    }
    if (this.active) {
      return `当前位于：${this.active.building} · 按 E 返回室外`;
    }
    if (this.nearby) {
      return `按 E 进入 ${this.nearby.label}（${this.nearby.building}）`;
    }
    return null;
  }
}
