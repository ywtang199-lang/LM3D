import { Vector2, Vector3 } from "@babylonjs/core";
import type {
  CampusServices,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
import type { MoodMode } from "../../../systems/atmosphere";
import type { InteriorDef } from "../../../systems/interiors";
import type { RoomHandle } from "../../../world/loadInterior";
import { buildRoomWindows, type BuiltRoomWindows } from "./windowHardwareBuilder";
import { isWindowRoomId, ROOM_WINDOW_REGISTRY, WINDOW_ROOM_IDS } from "./windowRegistry";

export interface WindowVistaDebugState {
  activeRoomId: string | null;
  windowCount: number;
  portalMeshCount: number;
  hardwareTriangles: number;
  addedTextures: number;
  mood: MoodMode;
  moodMix: [number, number];
  rainWeight: number;
}

function moodToTarget(mood: MoodMode): [number, number] {
  if (mood === "sunset") return [1, 0];
  if (mood === "dusk") return [0, 1];
  return [0, 0];
}

export class WindowVistaActivity implements FreeActivityPlugin {
  readonly id = "free/window-vista" as const;
  readonly label = "室内真景深视差窗景与立体窗框";
  readonly zones = WINDOW_ROOM_IDS;

  private services: CampusServices | null = null;
  private roomScope: ResourceScope | null = null;
  private built: BuiltRoomWindows | null = null;
  private readonly getClassroomRainOn: () => boolean;

  private activeRoomId: string | null = null;
  private elapsedSec = 0;
  private currentMood: MoodMode = "morning";
  private moodSunset = 0;
  private moodDusk = 0;
  private rainWeight = 0;
  private readonly moodVec = new Vector2(0, 0);
  private readonly camPosVec = new Vector3();

  constructor(getClassroomRainOn: () => boolean) {
    this.getClassroomRainOn = getClassroomRainOn;
  }

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.windows = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.windows;
      });
    }

    scope.defer(() => {
      this.teardownRoom();
      this.services = null;
    });

    const active = services.interiors.getActive();
    if (active && isWindowRoomId(active.id)) {
      this.enterRoom(active.id);
    }
  }

  onInteriorEntered(def: InteriorDef, _handle: RoomHandle): void {
    // Always tear down any existing roomScope first (safe guard on direct A -> B switches)
    this.teardownRoom();
    if (!isWindowRoomId(def.id)) return;
    this.enterRoom(def.id);
  }

  onInteriorExited(def: InteriorDef): void {
    if (this.activeRoomId === def.id || isWindowRoomId(def.id)) {
      this.teardownRoom();
    }
  }

  update(frame: WorldFrame): void {
    const built = this.built;
    const services = this.services;
    if (!built || !services || !this.activeRoomId) return;

    const dt = Math.max(0, Math.min(0.1, frame.dt));
    this.elapsedSec += dt;
    this.currentMood = frame.mood;

    const [tSunset, tDusk] = moodToTarget(frame.mood);
    const moodAlpha = 1 - Math.exp(-dt * 6.5);
    this.moodSunset += (tSunset - this.moodSunset) * moodAlpha;
    this.moodDusk += (tDusk - this.moodDusk) * moodAlpha;

    const targetRain = this.activeRoomId === "classroom" && this.getClassroomRainOn() ? 1 : 0;
    const rainAlpha = 1 - Math.exp(-dt * 3.8);
    this.rainWeight += (targetRain - this.rainWeight) * rainAlpha;

    this.pushUniforms();
  }

  private enterRoom(roomId: string): void {
    if (!this.services || !isWindowRoomId(roomId)) return;
    const config = ROOM_WINDOW_REGISTRY[roomId];
    const scope = createScope(`free/window-vista/${roomId}`);
    this.roomScope = scope;
    this.activeRoomId = roomId;
    this.built = buildRoomWindows(this.services.scene, scope, config);

    this.syncMoodNow();
    this.rainWeight = roomId === "classroom" && this.getClassroomRainOn() ? 1 : 0;
    this.pushUniforms();
  }

  private teardownRoom(): void {
    this.roomScope?.dispose();
    this.roomScope = null;
    this.built = null;
    this.activeRoomId = null;
    this.rainWeight = 0;
  }

  private syncMoodNow(): void {
    const mood = this.services?.atmosphere.getMood() ?? this.currentMood;
    this.currentMood = mood;
    const [tSunset, tDusk] = moodToTarget(mood);
    this.moodSunset = tSunset;
    this.moodDusk = tDusk;
    this.pushUniforms();
  }

  private pushUniforms(): void {
    const built = this.built;
    const services = this.services;
    if (!built || !services) return;

    const cam = services.scene.activeCamera;
    if (cam) {
      this.camPosVec.copyFrom(cam.globalPosition ?? cam.position);
    }
    this.moodVec.set(this.moodSunset, this.moodDusk);

    for (const mat of built.portalMaterials) {
      mat.setVector3("uCameraPos", this.camPosVec);
      mat.setFloat("uTime", this.elapsedSec);
      mat.setVector2("uMoodMix", this.moodVec);
      mat.setFloat("uRain", this.rainWeight);
    }

    if (built.shaftMaterial) {
      built.shaftMaterial.setVector3("uCameraPos", this.camPosVec);
      built.shaftMaterial.setVector2("uMoodMix", this.moodVec);
      built.shaftMaterial.setFloat("uRain", this.rainWeight);
    }
  }

  private getState(): WindowVistaDebugState {
    const mood = this.services?.atmosphere.getMood() ?? this.currentMood;
    return {
      activeRoomId: this.activeRoomId,
      windowCount: this.built?.windowCount ?? 0,
      portalMeshCount: this.built?.portalMeshCount ?? 0,
      hardwareTriangles: this.built?.triangleCount ?? 0,
      addedTextures: 0,
      mood,
      moodMix: [
        Math.round(this.moodSunset * 1000) / 1000,
        Math.round(this.moodDusk * 1000) / 1000,
      ],
      rainWeight: Math.round(this.rainWeight * 1000) / 1000,
    };
  }

  private getDebugApi(): Record<string, unknown> {
    return {
      getState: () => this.getState(),
      syncMoodNow: () => this.syncMoodNow(),
    };
  }
}
