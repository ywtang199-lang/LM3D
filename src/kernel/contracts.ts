import type { Camera, Scene } from "@babylonjs/core";
import type { FpsController } from "../player/fpsController";
import type { AtmosphereController, MoodMode } from "../systems/atmosphere";
import type { FootballGame } from "../systems/football";
import type { InteriorDef, InteriorManager } from "../systems/interiors";
import type { Hud } from "../ui/hud";
import type { Vec3Tuple } from "../world/coords";
import type { RoomHandle } from "../world/loadInterior";
import type { MemoryBridge } from "./memoryBridge";
import type { ScreenBus } from "./screenBus";

export type CampusModeId = "free" | "scenario/one_more_try";

export interface Disposable {
  dispose(): void;
}

/** Flat cleanup collector owned by a mode or free-roam activity to guarantee zero leaks on teardown. */
export interface ResourceScope extends Disposable {
  readonly id: string;
  readonly active: boolean;
  own<T extends Disposable>(resource: T): T;
  defer(cleanup: () => void): void;
  addWindowListener<K extends keyof WindowEventMap>(
    type: K,
    listener: (ev: WindowEventMap[K]) => void,
    options?: boolean | AddEventListenerOptions,
  ): Disposable;
  timeout(callback: () => void, delayMs: number): Disposable;
}

export interface WorldFrame {
  readonly dt: number;
  readonly nowMs: number;
  readonly playerBlender: Vec3Tuple;
  readonly yawBabylon: number;
  readonly pitchBabylon: number;
  readonly activeInterior: InteriorDef | null;
  readonly mood: MoodMode;
  readonly introVisible: boolean;
  readonly pointerLocked: boolean;
  readonly shiftHeld: boolean;
}

export interface KeyCapture {
  readonly id: string;
  onKeyDown(event: KeyboardEvent): boolean;
  onKeyUp?(event: KeyboardEvent): boolean;
  onEscape?(): void;
}

export interface CampusServices {
  readonly scene: Scene;
  readonly camera: Camera;
  readonly controller: FpsController;
  readonly interiors: InteriorManager;
  readonly atmosphere: AtmosphereController;
  readonly football: FootballGame;
  readonly hud: Hud;
  readonly uiRoot: HTMLElement;
  readonly screenBus: ScreenBus;
  readonly memory: MemoryBridge;
  getAudioContext(): AudioContext | null;
  isAudioMuted(): boolean;
  setMood(mode: MoodMode, instant?: boolean): MoodMode;
  switchMode(id: CampusModeId): Promise<boolean>;
  getActiveModeId(): CampusModeId;
  captureKeys(handler: KeyCapture): Disposable;
}

export interface CampusModeLifecycle {
  readonly id: CampusModeId;
  readonly label: string;
  mount(scope: ResourceScope, services: CampusServices): void | Promise<void>;
  update(frame: WorldFrame): void;
  getPromptText?(frame: WorldFrame): string | null;
  onKeyDown?(event: KeyboardEvent, frame: WorldFrame): boolean;
  onInteriorEntered?(def: InteriorDef, handle: RoomHandle): void;
  onInteriorExited?(def: InteriorDef): void;
  unmount(): void | Promise<void>;
}

/** Decoupled plugin contract used inside Group B (src/sandbox/). */
export interface FreeActivityPlugin {
  readonly id: `free/${string}`;
  readonly label: string;
  readonly zones: readonly ("exterior" | "all" | string)[];
  mount(scope: ResourceScope, services: CampusServices): void | Promise<void>;
  update(frame: WorldFrame): void;
  getPromptText?(frame: WorldFrame): string | null;
  onKeyDown?(event: KeyboardEvent, frame: WorldFrame): boolean;
  onInteriorEntered?(def: InteriorDef, handle: RoomHandle): void;
  onInteriorExited?(def: InteriorDef): void;
}
