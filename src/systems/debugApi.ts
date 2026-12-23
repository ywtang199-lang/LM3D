import type { Engine, Scene } from "@babylonjs/core";
import type { FpsController } from "../player/fpsController";
import type { MoodMode } from "./atmosphere";
import type { QualityLevel, QualityManager } from "./quality";
import type { Hud } from "../ui/hud";
import type { CampusLoadResult, MeshTag } from "../world/loadCampus";
import { resolveCampusZone } from "../world/zones";
import {
  babylonToBlender,
  blenderToBabylon,
  blenderYawDegToBabylonYaw,
  yawPitchFromDirection,
  type Vec3Tuple,
} from "../world/coords";

export interface ErrorTracker {
  record(source: string, message: string): void;
  getErrors(): string[];
  getErrorCount(): number;
}

function stringifyUnknown(value: unknown): string {
  if (value instanceof Error) return value.message || value.name;
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export function installErrorTracking(): ErrorTracker {
  const errors: string[] = [];
  const record = (source: string, message: string): void => {
    const text = `[${source}] ${message}`;
    if (errors.length < 100) errors.push(text);
  };

  window.addEventListener("error", (event: ErrorEvent) => {
    const msg = event.message || stringifyUnknown(event.error) || "Unknown error";
    record("error", msg);
  });

  window.addEventListener("unhandledrejection", (event: PromiseRejectionEvent) => {
    record("unhandledrejection", stringifyUnknown(event.reason));
  });

  return {
    record,
    getErrors: () => [...errors],
    getErrorCount: () => errors.length,
  };
}

export interface LiveCounters {
  fps: number;
  triangles: number;
  activeMeshes: number;
  drawCalls: number;
}

export interface DebugApiDeps {
  controller: FpsController;
  quality: QualityManager;
  hud: Hud;
  scene: Scene;
  engine: Engine;
  errors: ErrorTracker;
  isLoaded: () => boolean;
  getLoadError: () => string | null;
  getLoadResult: () => CampusLoadResult | null;
  getLiveCounters: () => LiveCounters;
  setViewpoint: (idOrIndex: string | number) => boolean;
  dismissIntro: () => void;
  setActiveViewpoint: (id: string | null) => void;
  getActiveViewpointId: () => string | null;
  setMood: (mode: MoodMode) => string;
  getMood: () => MoodMode;
  enterInterior: (id: string) => boolean;
  enterInteriorAsync: (id: string) => Promise<boolean>;
  exitInterior: () => boolean;
  getActiveInterior: () => string | null;
  getInteriorLoadState: () => {
    active: string | null;
    pending: string | null;
    epoch: number;
    error: string | null;
  };
  getAvatarSource?: () => "procedural" | "custom";
  getInteriorStats?: () => {
    activePackage: string | null;
    collisionProxies: number;
    groundProxies: number;
    textures: number;
    instances: number;
  };
  teleportMinimap?: (x: number, y: number) => [number, number, number];
  getCheckinState?: () => { count: number; total: number; visited: string[] };
  resetCheckins?: () => void;
  toggleAudio?: () => boolean;
  setPerspective?: (p: "first" | "third") => "first" | "third";
  setAvatarPreview?: (enabled: boolean, speed?: number) => boolean;
  setFlying?: (flying: boolean) => boolean;
  getFootballState?: () => Record<string, unknown>;
  kickBall?: (velBlender: [number, number, number], intensity?: number) => void;
  placeBallBlender?: (pos: [number, number, number]) => void;
  resetBall?: () => void;
  extensions?: Record<string, Record<string, unknown>>;
}

export interface CampusDebugApi {
  isLoaded(): boolean;
  getErrorCount(): number;
  getErrors(): string[];
  getStats(): Record<string, unknown>;
  setViewpoint(idOrIndex: string | number): boolean;
  setCameraBlender(pos: number[], target: number[], freeMode?: boolean): boolean;
  getPlayerBlenderPos(): Vec3Tuple;
  teleportPlayerBlender(pos: number[], yawDeg?: number): Vec3Tuple | null;
  testCollisionStep(from: number[], to: number[]): Record<string, unknown> | null;
  setQuality(level: QualityLevel): QualityLevel;
  setMood(mode: MoodMode): string;
  getMood(): MoodMode;
  enterInterior(id: string): boolean;
  enterInteriorAsync(id: string): Promise<boolean>;
  exitInterior(): boolean;
  getActiveInterior(): string | null;
  getInteriorLoadState(): {
    active: string | null;
    pending: string | null;
    epoch: number;
    error: string | null;
  };
  teleportMinimap(x: number, y: number): Vec3Tuple | null;
  getCheckinState(): { count: number; total: number; visited: string[] };
  resetCheckins(): void;
  toggleAudio(): boolean;
  setPerspective(p: "first" | "third"): "first" | "third";
  getPerspective(): "first" | "third";
  setAvatarPreview(enabled: boolean, speed?: number): boolean;
  setFlying(flying: boolean): boolean;
  isFlying(): boolean;
  getFootballState(): Record<string, unknown> | null;
  kickBall(velBlender: number[], intensity?: number): boolean;
  placeBallBlender(pos: number[]): boolean;
  resetBall(): void;
  setHudVisible(visible: boolean): void;
  dismissIntro(): void;
  getMeshSampleBounds(): Record<string, unknown>;
  readonly extensions: Record<string, Record<string, unknown>>;
}

declare global {
  interface Window {
    __campusDebug?: CampusDebugApi;
  }
}

function parseVec3(input: unknown): Vec3Tuple | null {
  if (!Array.isArray(input) || input.length < 3) return null;
  const x = Number(input[0]);
  const y = Number(input[1]);
  const z = Number(input[2]);
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) return null;
  return [x, y, z];
}

function round(value: number, digits = 3): number {
  const f = 10 ** digits;
  return Math.round(value * f) / f;
}

export function exposeDebugApi(deps: DebugApiDeps): CampusDebugApi {
  const { controller, quality, hud, scene, engine, errors } = deps;

  const api: CampusDebugApi = {
    extensions: deps.extensions ?? {},

    isLoaded(): boolean {
      return deps.isLoaded();
    },

    getErrorCount(): number {
      return errors.getErrorCount();
    },

    getErrors(): string[] {
      return errors.getErrors();
    },

    getStats(): Record<string, unknown> {
      const live = deps.getLiveCounters();
      const result = deps.getLoadResult();
      const loadState = deps.getInteriorLoadState();
      const interiorStats = deps.getInteriorStats?.() ?? null;
      const roomStats = loadState.active && interiorStats ? interiorStats : null;
      const playerB = controller.getPlayerBlenderPos();
      const camB = controller.getCameraBlenderPos();
      const playerBab = blenderToBabylon(playerB);
      return {
        loaded: deps.isLoaded(),
        loadError: deps.getLoadError(),
        fps: round(live.fps, 1),
        triangles: live.triangles,
        activeMeshes: live.activeMeshes,
        drawCalls: live.drawCalls,
        quality: quality.getLevel(),
        mood: deps.getMood(),
        zone: resolveCampusZone(playerB[0], playerB[1]),
        hudVisible: hud.isHudVisible(),
        shadowCasters: quality.getShadowCasterCount(),
        shadowEnabled: scene.getLightByName("SUN_DIR_KEY")?.shadowEnabled ?? false,
        mode: controller.getMode(),
        perspective: controller.getPerspective(),
        flying: controller.isFlying(),
        paused: controller.isPaused(),
        viewpoint: deps.getActiveViewpointId(),
        grounded: controller.isGrounded(),
        playerBlender: playerB.map((n) => round(n)) as Vec3Tuple,
        playerBabylon: [round(playerBab.x), round(playerBab.y), round(playerBab.z)],
        cameraBlender: camB.map((n) => round(n)) as Vec3Tuple,
        yawDeg: round((controller.getYaw() * 180) / Math.PI, 2),
        pitchDeg: round((controller.getPitch() * 180) / Math.PI, 2),
        pointerLocked: controller.isPointerLocked(),
        introVisible: hud.isIntroVisible(),
        minimapOpen: hud.isMinimapOpen(),
        errorCount: errors.getErrorCount(),
        totalMeshes: result?.meshes.length ?? 0,
        packageName: roomStats?.activePackage ?? result?.packageName ?? null,
        collisionProxyCount:
          (result?.collisionProxyCount ?? 0) + (roomStats?.collisionProxies ?? 0),
        groundProxyCount: roomStats?.groundProxies ?? 0,
        instanceCount: (result?.instanceCount ?? 0) + (roomStats?.instances ?? 0),
        avatarSource: deps.getAvatarSource?.() ?? "procedural",
        activeTextureCount:
          (result?.textures.length ?? 0) + (roomStats?.textures ?? 0),
        meshCounts: result?.counts ?? null,
        spawnSource: result?.spawnSource ?? null,
        hardwareScalingLevel: engine.getHardwareScalingLevel(),
        devicePixelRatio: window.devicePixelRatio || 1,
      };
    },

    setViewpoint(idOrIndex: string | number): boolean {
      return deps.setViewpoint(idOrIndex);
    },

    setCameraBlender(pos: number[], target: number[], freeMode = true): boolean {
      const p = parseVec3(pos);
      const t = parseVec3(target);
      if (!p || !t) return false;
      const posBab = blenderToBabylon(p);
      const targetBab = blenderToBabylon(t);
      const dir = targetBab.subtract(posBab);
      if (dir.lengthSquared() < 1e-8) return false;
      const { yaw, pitch } = yawPitchFromDirection(dir);
      if (freeMode) {
        controller.setFreeCamera(posBab, yaw, pitch);
        hud.setMode("free");
      } else {
        controller.teleportFromEye(posBab, yaw, pitch);
        hud.setMode("fps");
      }
      deps.setActiveViewpoint(null);
      return true;
    },

    getPlayerBlenderPos(): Vec3Tuple {
      const p = controller.getPlayerBlenderPos();
      return [round(p[0]), round(p[1]), round(p[2])];
    },

    teleportPlayerBlender(pos: number[], yawDeg?: number): Vec3Tuple | null {
      const p = parseVec3(pos);
      if (!p) return null;
      const feetBab = blenderToBabylon(p);
      const yaw =
        typeof yawDeg === "number" && Number.isFinite(yawDeg)
          ? blenderYawDegToBabylonYaw(yawDeg)
          : controller.getYaw();
      controller.teleportFeet(feetBab, yaw, 0);
      hud.setMode("fps");
      deps.setActiveViewpoint(null);
      const result = controller.getPlayerBlenderPos();
      return [round(result[0]), round(result[1]), round(result[2])];
    },

    testCollisionStep(from: number[], to: number[]): Record<string, unknown> | null {
      const f = parseVec3(from);
      const t = parseVec3(to);
      if (!f || !t) return null;
      const fromBab = blenderToBabylon(f);
      const toBab = blenderToBabylon(t);
      const result = controller.testCollisionStep(fromBab, toBab);
      const finalBab = {
        x: result.finalBabylon[0],
        y: result.finalBabylon[1],
        z: result.finalBabylon[2],
      };
      const finalBlender = babylonToBlender(finalBab);
      return {
        from: f,
        to: t,
        final: finalBlender.map((n) => round(n)),
        blocked: result.blocked,
        requestedDistance: round(result.requestedDistance, 4),
        actualDistance: round(result.actualDistance, 4),
      };
    },

    setQuality(level: QualityLevel): QualityLevel {
      return quality.setLevel(level);
    },

    setMood(mode: MoodMode): string {
      return deps.setMood(mode);
    },

    getMood(): MoodMode {
      return deps.getMood();
    },

    enterInterior(id: string): boolean {
      return deps.enterInterior(id);
    },

    enterInteriorAsync(id: string): Promise<boolean> {
      return deps.enterInteriorAsync(id);
    },

    exitInterior(): boolean {
      return deps.exitInterior();
    },

    getActiveInterior(): string | null {
      return deps.getActiveInterior();
    },

    getInteriorLoadState(): {
      active: string | null;
      pending: string | null;
      epoch: number;
      error: string | null;
    } {
      return deps.getInteriorLoadState();
    },

    teleportMinimap(x: number, y: number): Vec3Tuple | null {
      if (!deps.teleportMinimap) return null;
      return deps.teleportMinimap(Number(x), Number(y));
    },

    getCheckinState(): { count: number; total: number; visited: string[] } {
      return deps.getCheckinState?.() ?? { count: 0, total: 0, visited: [] };
    },

    resetCheckins(): void {
      deps.resetCheckins?.();
    },

    toggleAudio(): boolean {
      return deps.toggleAudio?.() ?? false;
    },

    setPerspective(p: "first" | "third"): "first" | "third" {
      if (deps.setPerspective) return deps.setPerspective(p);
      return controller.setPerspective(p);
    },

    getPerspective(): "first" | "third" {
      return controller.getPerspective();
    },

    setAvatarPreview(enabled: boolean, speed?: number): boolean {
      if (deps.setAvatarPreview) return deps.setAvatarPreview(Boolean(enabled), speed);
      return controller.setAvatarPreview(Boolean(enabled), speed);
    },

    setFlying(flying: boolean): boolean {
      if (deps.setFlying) return deps.setFlying(Boolean(flying));
      return controller.setFlying(Boolean(flying), true);
    },

    isFlying(): boolean {
      return controller.isFlying();
    },

    getFootballState(): Record<string, unknown> | null {
      return deps.getFootballState ? deps.getFootballState() : null;
    },

    kickBall(velBlender: number[], intensity = 0.85): boolean {
      const v = parseVec3(velBlender);
      if (!v || !deps.kickBall) return false;
      deps.kickBall(v, intensity);
      return true;
    },

    placeBallBlender(pos: number[]): boolean {
      const p = parseVec3(pos);
      if (!p || !deps.placeBallBlender) return false;
      deps.placeBallBlender(p);
      return true;
    },

    resetBall(): void {
      deps.resetBall?.();
    },

    setHudVisible(visible: boolean): void {
      hud.setHudVisible(Boolean(visible));
    },

    dismissIntro(): void {
      deps.dismissIntro();
    },

    getMeshSampleBounds(): Record<string, unknown> {
      const result = deps.getLoadResult();
      if (!result) {
        return { loaded: false, total: 0, counts: null, samples: [] };
      }
      const perTag: Record<string, number> = {};
      const samples: Array<Record<string, unknown>> = [];
      const maxPerTag = 8;
      for (const info of result.meshes) {
        const used = perTag[info.tag] ?? 0;
        if (used >= maxPerTag) continue;
        perTag[info.tag] = used + 1;
        const [minX, minY, minZ] = info.minBabylon;
        const [maxX, maxY, maxZ] = info.maxBabylon;
        const centerBab = {
          x: (minX + maxX) / 2,
          y: (minY + maxY) / 2,
          z: (minZ + maxZ) / 2,
        };
        const centerBlender = babylonToBlender(centerBab);
        const minBlender: Vec3Tuple = [-maxX, -maxZ, minY];
        const maxBlender: Vec3Tuple = [-minX, -minZ, maxY];
        samples.push({
          name: info.name,
          tag: info.tag as MeshTag,
          vertices: info.vertices,
          minBabylon: info.minBabylon.map((n) => round(n)),
          maxBabylon: info.maxBabylon.map((n) => round(n)),
          minBlender: minBlender.map((n) => round(n)),
          maxBlender: maxBlender.map((n) => round(n)),
          centerBlender: centerBlender.map((n) => round(n)),
          sizeBabylon: [round(maxX - minX), round(maxY - minY), round(maxZ - minZ)],
        });
      }
      return {
        loaded: true,
        total: result.meshes.length,
        counts: result.counts,
        spawnSource: result.spawnSource,
        spawnNodePositionBlender: result.spawnPosition
          ? babylonToBlender(result.spawnPosition).map((n) => round(n))
          : null,
        samples,
      };
    },
  };

  window.__campusDebug = api;
  return api;
}
