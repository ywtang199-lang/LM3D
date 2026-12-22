import type { Camera, Scene } from "@babylonjs/core";
import type { FpsController } from "../player/fpsController";
import type { AtmosphereController, MoodMode } from "../systems/atmosphere";
import type { FootballGame } from "../systems/football";
import type { InteriorDef, InteriorManager } from "../systems/interiors";
import type { Hud } from "../ui/hud";
import type { Vec3Tuple } from "../world/coords";
import type { RoomHandle } from "../world/loadInterior";
import type { AudioBus } from "./audioBus";
import type { BallPhysicsKernel } from "./ballPhysics";
import type { MemoryBridge } from "./memoryBridge";
import type { ScreenBus } from "./screenBus";

export type CampusModeId = "free" | "scenario/one_more_try" | `scenario/${string}`;

export type ModeUnmountReason = "switch" | "reset" | "dispose" | "failed" | "superseded";

export interface Disposable {
  dispose(): void;
}

/**
 * Lightweight cleanup tree owned by each active mode or free-roam activity.
 * Disposing a scope recursively cleans up child scopes, meshes, listeners, timers,
 * screen overrides and audio voices without touching shared V2 scene resources.
 */
export interface ResourceScope extends Disposable {
  readonly id: string;
  readonly signal: AbortSignal;
  readonly active: boolean;
  child(name: string): ResourceScope;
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

/**
 * Active keyboard capture layer (e.g. piano manual play).
 * Escape always takes highest priority to release the active layer.
 */
export interface KeyContextHandler {
  readonly id: string;
  onKeyDown(event: KeyboardEvent): boolean;
  onKeyUp?(event: KeyboardEvent): boolean;
  onEscape?(): void;
}

export interface ModeSwitchResult {
  readonly status: "committed" | "unchanged" | "superseded" | "failed";
  readonly modeId: CampusModeId;
  readonly epoch: number;
  readonly error?: string;
}

export interface ModeHostPort {
  readonly activeModeId: CampusModeId;
  readonly pendingModeId: CampusModeId | null;
  switchTo(id: CampusModeId): Promise<ModeSwitchResult>;
  listModeIds(): readonly CampusModeId[];
  pushKeyContext(handler: KeyContextHandler): Disposable;
  registerDebugExtension(namespace: string, handlers: Record<string, unknown>): Disposable;
  getDiagnostics(): {
    activeModeId: CampusModeId;
    pendingModeId: CampusModeId | null;
    epoch: number;
    activeScreenOverrides: number;
    activeBallBodies: number;
    keyContextStack: string[];
  };
}

export interface CampusServices {
  readonly scene: Scene;
  readonly camera: Camera;
  readonly controller: FpsController;
  readonly interiors: InteriorManager;
  readonly atmosphere: AtmosphereController;
  readonly football: FootballGame;
  readonly hud: Hud;
  readonly audioBus: AudioBus;
  readonly screenBus: ScreenBus;
  readonly ballPhysics: BallPhysicsKernel;
  readonly memory: MemoryBridge;
  readonly modeHost: ModeHostPort;
  setMood(mode: MoodMode, instant?: boolean): MoodMode;
}

export interface CampusModeContext {
  readonly modeId: CampusModeId;
  readonly epoch: number;
  readonly scope: ResourceScope;
  readonly services: CampusServices;
}

export interface CampusModeLifecycle {
  readonly id: CampusModeId;
  readonly label: string;
  mount(ctx: CampusModeContext): void | Promise<void>;
  update(frame: WorldFrame): void;
  getPromptText?(frame: WorldFrame): string | null;
  onKeyDown?(event: KeyboardEvent, frame: WorldFrame): boolean;
  onInteriorEntered?(def: InteriorDef, handle: RoomHandle): void;
  onInteriorExited?(def: InteriorDef): void;
  unmount(reason: ModeUnmountReason): void | Promise<void>;
}

/**
 * Plugin interface used exclusively inside Group B (src/sandbox/) so basketball,
 * piano, broadcast and future free-roam activities stay decoupled.
 */
export interface FreeActivityPlugin {
  readonly id: `free/${string}`;
  readonly label: string;
  readonly zones: readonly ("exterior" | string)[];
  mount(ctx: { scope: ResourceScope; services: CampusServices }): void | Promise<void>;
  update(frame: WorldFrame): void;
  getPromptText?(frame: WorldFrame): string | null;
  onKeyDown?(event: KeyboardEvent, frame: WorldFrame): boolean;
  onInteriorEntered?(def: InteriorDef, handle: RoomHandle): void;
  onInteriorExited?(def: InteriorDef): void;
}
