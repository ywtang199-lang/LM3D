import { installDaylight } from "./world/daylight";
import "./style.css";
import { Mesh, Vector3, Ray } from "@babylonjs/core";
import { createEngineAndScene } from "./engine/createScene";
import { applyTextureAnisotropy, loadCampus, type CampusLoadResult } from "./world/loadCampus";
import { resolveCampusZone } from "./world/zones";
import { blenderToBabylon, yawPitchFromDirection } from "./world/coords";
import { FpsController } from "./player/fpsController";
import { QualityManager } from "./systems/quality";
import {
  AtmosphereController,
  isMoodMode,
  nextMoodMode,
  type MoodMode,
} from "./systems/atmosphere";
import { AmbientCampusFx } from "./systems/ambientFx";
import { CHECKIN_LANDMARKS, CheckinSystem } from "./systems/checkin";
import { LivingWorldFx } from "./systems/livingWorld";
import { CampusSoundscape } from "./systems/soundscape";
import { FootballGame } from "./systems/football";
import { InteriorManager } from "./systems/interiors";
import { getActiveAvatarSource } from "./player/loadAvatar";
import { Hud, type QuickDestination } from "./ui/hud";
import { TransitionCurtain } from "./ui/transitionCurtain";
import { exposeDebugApi, installErrorTracking } from "./systems/debugApi";
import { MemoryBridge } from "./kernel/memoryBridge";
import { ModeHost } from "./kernel/modeHost";
import { ScreenBus } from "./kernel/screenBus";
import type { WorldFrame } from "./kernel/contracts";
import {
  EYE_HEIGHT,
  getDefaultSpawn,
  getMovementBoundsBabylon,
  getSpawnLookForFeet,
  getViewpointSetup,
  resolveViewpoint,
  viewpoints,
} from "./world/layout";

const tracker = installErrorTracking();

const canvas = document.getElementById("renderCanvas");
if (!(canvas instanceof HTMLCanvasElement)) {
  throw new Error("renderCanvas element not found");
}

const hudRoot = document.getElementById("hud-root") ?? document.body;
const v3UiRoot = document.getElementById("v3-ui-root") ?? document.body;

let envReadyCallback: (() => void) | null = null;
const {
  engine,
  scene,
  camera,
  hemi,
  sun,
  shadowGenerator,
  skyMat,
  skyMesh,
  ssaoPipeline,
  defaultPipeline,
} = createEngineAndScene(canvas, {
  onEnvironmentReady: () => {
    envReadyCallback?.();
  },
});
const bounds = getMovementBoundsBabylon();
const spawnDef = getDefaultSpawn();
const atmosphere = new AtmosphereController(scene, hemi, sun, shadowGenerator, skyMat);
envReadyCallback = () => atmosphere.refresh();

let loaded = false;
let loadError: string | null = null;
let loadResult: CampusLoadResult | null = null;
let westRooms: ReturnType<typeof import("./world/westRooms").installWestRooms> | undefined;
let activeViewpointId: string | null = "spawn";
let introVisible = true;
let currentZone = resolveCampusZone(2, -82);

const controller = new FpsController(scene, camera, canvas, {
  eyeHeight: EYE_HEIGHT,
  bounds,
  initialFeet: spawnDef.feetBabylon,
  initialYaw: spawnDef.yaw,
  initialPitch: spawnDef.pitch,
  onFlightChange: (flying) => {
    hud?.setFlightBadge(flying);
    if (!introVisible) {
      hud?.showStatusToast(
        flying ? "飞行起飞" : "已降落",
        flying ? "自由飞行模式" : "地面步行模式",
        flying ? "Space 上升 · C 下降 · Shift 加速 · 双击 Space 降落" : "双击 Space 可再次起飞",
      );
    }
  },
  onPerspectiveChange: (p) => {
    hud?.setPerspective(p);
    if (!introVisible) {
      hud?.showStatusToast(
        "视角切换",
        p === "third" ? "第三人称漫游" : "第一人称漫游",
        p === "third" ? "鼠标滚轮缩放相机距离 · F 键切回" : "F 键可切换至第三人称",
      );
    }
  },
});
controller.setPaused(true);

let hud: Hud | null = null;
let transitionCurtain: TransitionCurtain | null = null;
let groundProbeMeshes: import("@babylonjs/core").AbstractMesh[] = [];
let shiftHeld = false;

const interiors = new InteriorManager(scene, hemi, sun, skyMesh, bounds, controller, atmosphere, defaultPipeline, {
  getQualityLevel: () => quality.getLevel(),
  onPendingChange: (def) => {
    if (def) {
      transitionCurtain?.beginPending(def.label);
    } else {
      transitionCurtain?.abort();
    }
  },
  onError: (def, message) => {
    transitionCurtain?.abort();
    const detail = message.length > 120 ? `${message.slice(0, 117)}…` : message;
    hud?.showStatusToast("室内加载失败", `${def.label} 加载失败，可按 E 或点击菜单重试`, detail);
  },
  onEnterCommitted: (def, handle) => {
    transitionCurtain?.commitReveal(def.label);
    controller.setAvatarPreview(false);
    currentZone = def.building;
    ambientFx.setInInterior(true);
    livingWorld.setInInterior(true);
    loadResult?.foliageWind?.setEnabled(false);
    loadResult?.foliageCanopy?.setEnabled(false);
    football.setInInterior(true);
    checkins.setInInterior(true);
    hud?.setMode("fps");
    hud?.setActiveInterior(def.id);
    hud?.setActiveViewpoint(null);
    hud?.setZone(def.building);
    hud?.updateMinimap(def.exteriorDoor[0], def.exteriorDoor[1], 0, false, true, getMinimapDots(), null);
    hud?.setPortalPrompt(interiors.getPromptText());
    setActiveViewpoint(null);
    hud?.showStatusToast("室内漫游", `${def.label} · ${def.building}`, "按 E 或“返回室外”回到校园 · WASD 自由探索");
    modeHost.notifyInteriorEntered(def, handle);
  },
  onBeforeExit: (def) => {
    transitionCurtain?.holdMask(0.94, def.label);
  },
  onExitCommitted: (def) => {
    transitionCurtain?.commitReveal(def.label);
    modeHost.notifyInteriorExited(def);
    ambientFx.setInInterior(false);
    livingWorld.setInInterior(false);
    loadResult?.foliageWind?.setEnabled(quality.getLevel() === "high");
    loadResult?.foliageCanopy?.setEnabled(true);
    football.setInInterior(false);
    checkins.setInInterior(false);
    hud?.setMode("fps");
    hud?.setActiveInterior(null);
    hud?.setPortalPrompt(null);
    const p = controller.getPlayerBlenderPos();
    const zone = resolveCampusZone(p[0], p[1]);
    if (zone !== currentZone) {
      currentZone = zone;
      hud?.setZone(zone);
    }
  },
  onProbesChanged: (probes) => {
    groundProbeMeshes = probes;
  },
});
const ambientFx = new AmbientCampusFx(scene);
const livingWorld = new LivingWorldFx(scene);
const soundscape = new CampusSoundscape();
const screenBus = new ScreenBus(scene);
const memoryBridge = new MemoryBridge();
const modeHost = new ModeHost();

const football = new FootballGame(scene, {
  onKick: (intensity) => {
    soundscape.playBallKick(intensity);
  },
  onPostHit: () => {
    soundscape.playPostClang();
    hud?.showStatusToast("门柱！", "击中立柱/横梁", "再调整一下角度试试");
  },
  onGoal: (side, score) => {
    soundscape.playGoalCheer();
    hud?.setFootballScore(score);
    hud?.showStatusToast(
      `进球 ${score}`,
      side === "north" ? "北侧球门破门！" : "南侧球门破门！",
      "精彩射门 · 足球即将自动回到中圈",
    );
  },
  onReset: () => {
    hud?.showStatusToast("已重置", "足球回到中圈开球点", "靠近带球 · 按 G 射门 / Shift+G 抽射");
  },
});

const checkins = new CheckinSystem(scene, (lm, count, total) => {
  hud?.showCheckinToast(lm.label, lm.desc, count, total);
});

const minimapDots = CHECKIN_LANDMARKS.map(lm => ({ x: lm.pos[0], y: lm.pos[1], visited: false }));

function getMinimapDots(): Array<{ x: number; y: number; visited: boolean }> {
  for (let i = 0; i < minimapDots.length; i++) {
    minimapDots[i].visited = checkins.hasVisited(CHECKIN_LANDMARKS[i].id);
  }
  return minimapDots;
}

function toggleAudio(): boolean {
  const on = soundscape.toggle();
  hud?.setAudioEnabled(on);
  return on;
}

function sampleGroundZBlender(bx: number, by: number): number {
  if (groundProbeMeshes.length === 0) return 0;
  const origin = blenderToBabylon([bx, by, 3.0]);
  const ray = new Ray(origin, new Vector3(0, -1, 0), 5.0);
  const hit = scene.pickWithRay(ray, (m) => groundProbeMeshes.includes(m));
  if (hit?.hit && hit.pickedPoint) {
    return Math.max(0, Math.min(1.6, hit.pickedPoint.y));
  }
  return 0;
}

function navigateQuickDestination(dest: QuickDestination): void {
  if (dest.interiorId) {
    enterInterior(dest.interiorId);
    return;
  }
  if (!dest.posB) return;
  const wasInterior = interiors.getActive() !== null;
  interiors.cancelPending();
  if (wasInterior) exitInterior();
  const [bx, by, bz] = dest.posB;
  const feetBab = blenderToBabylon([bx, by, bz]);
  let yaw = controller.getYaw();
  let pitch = 0;
  if (dest.lookAtB) {
    const eyeBab = new Vector3(feetBab.x, feetBab.y + EYE_HEIGHT, feetBab.z);
    const targetBab = blenderToBabylon(dest.lookAtB);
    const dir = targetBab.subtract(eyeBab);
    if (dir.lengthSquared() > 1e-6) {
      const yp = yawPitchFromDirection(dir);
      yaw = yp.yaw;
      pitch = yp.pitch;
    }
  }
  if (!wasInterior) {
    transitionCurtain?.pulseMask(0.76, 200);
  }
  controller.glideToFeet(feetBab, yaw, pitch, { durationMs: 300 });
  hud?.setMode("fps");
  setActiveViewpoint(null);
  hud?.showStatusToast("快捷导航", `已抵达 · ${dest.label}`, "点右上角「地图」可随时前往全校各处");
}

function teleportFromMinimap(bx: number, by: number): [number, number, number] {
  interiors.cancelPending();
  if (interiors.getActive()) exitInterior();
  const bab = blenderToBabylon([bx, by, 0]);
  const clampedX = Math.max(bounds.minX + 1.5, Math.min(bounds.maxX - 1.5, bab.x));
  const clampedZ = Math.max(bounds.minZ + 1.5, Math.min(bounds.maxZ - 1.5, bab.z));
  const targetBlenderX = -clampedX;
  const targetBlenderY = -clampedZ;
  const groundZ = sampleGroundZBlender(targetBlenderX, targetBlenderY);
  const feet = new Vector3(clampedX, groundZ, clampedZ);
  controller.teleportFeet(feet, controller.getYaw(), 0);
  hud?.setMode("fps");
  setActiveViewpoint(null);
  hud?.updateMinimap(targetBlenderX, targetBlenderY, controller.getYaw(), false, true, getMinimapDots());
  return [targetBlenderX, targetBlenderY, groundZ];
}

const isCoarseMobile =
  typeof window !== "undefined" &&
  window.matchMedia?.("(pointer: coarse)").matches &&
  (navigator.maxTouchPoints ?? 0) > 0;

const quality = new QualityManager(
  engine,
  scene,
  sun,
  shadowGenerator,
  (level) => {
    hud?.setQuality(level);
    applyTextureAnisotropy(loadResult, level);
    ambientFx.setEnabled(level === "high");
    livingWorld.setEnabled(level === "high");
    loadResult?.foliageWind?.setEnabled(level === "high" && !interiors.getActive());
    // V3 Track B: the window glass and the skyline aerial haze are pure
    // analytic shaders (0 textures, 0 extra passes) so they stay active on
    // every quality level - the exterior look must never collapse.
    loadResult?.windowGlass?.setEnabled(true);
    loadResult?.aerialHaze?.setEnabled(true);
    football.setEffectsEnabled(level === "high");
  },
  {
    camera,
    ssao: ssaoPipeline,
    postFx: defaultPipeline,
    onPipelineChange: () => atmosphere.refresh(),
  },
);
if (isCoarseMobile) {
  quality.setLevel("low");
}

function setMoodMode(mode: MoodMode, instant: boolean): MoodMode {
  if (!isMoodMode(mode)) return atmosphere.getMood();
  const applied = atmosphere.setMood(mode, instant);
  livingWorld.setMood(applied);
  hud?.setMood(applied);
  return applied;
}

function setActiveViewpoint(id: string | null): void {
  activeViewpointId = id;
  hud?.setActiveViewpoint(id);
}

function enterInterior(id: string): boolean {
  return interiors.enter(id);
}

function enterInteriorAsync(id: string): Promise<boolean> {
  return interiors.enterAsync(id);
}

function exitInterior(): boolean {
  return interiors.exit();
}

function applyViewpointById(idOrIndex: string | number, smooth = false): boolean {
  const vp = resolveViewpoint(idOrIndex);
  if (!vp) return false;
  const wasInterior = interiors.getActive() !== null;
  const fromCamPos = controller.camera.position.clone();
  interiors.cancelPending();
  if (wasInterior) exitInterior();
  const setup = getViewpointSetup(vp);
  if (setup.free) {
    if (smooth) {
      const dist = Math.hypot(setup.eyeBabylon.x - fromCamPos.x, setup.eyeBabylon.z - fromCamPos.z);
      if (!wasInterior && dist > 22) {
        transitionCurtain?.pulseMask(0.82, 210);
      }
      controller.glideFreeCamera(setup.eyeBabylon, setup.yaw, setup.pitch);
    } else {
      controller.setFreeCamera(setup.eyeBabylon, setup.yaw, setup.pitch);
    }
    hud?.setMode("free");
  } else {
    if (smooth) {
      const dist = Math.hypot(setup.feetBabylon.x - fromCamPos.x, setup.feetBabylon.z - fromCamPos.z);
      if (!wasInterior && dist > 22) {
        transitionCurtain?.pulseMask(0.82, 210);
      }
      controller.glideToFeet(setup.feetBabylon, setup.yaw, setup.pitch);
    } else {
      controller.teleportFeet(setup.feetBabylon, setup.yaw, setup.pitch);
    }
    hud?.setMode("fps");
  }
  setActiveViewpoint(vp.id);
  return true;
}

function dismissIntro(): void {
  if (!loaded || !introVisible) return;
  introVisible = false;
  hud?.dismissIntro();
  controller.setPaused(false);
}

function enterCampus(): void {
  if (!loaded) return;
  dismissIntro();
  controller.requestPointerLock();
  hud?.setLockPrompt(!controller.isPointerLocked());
}

function respawnAtSpawn(): void {
  interiors.cancelPending();
  if (interiors.getActive()) exitInterior();
  const spawnNodePos = loadResult?.spawnPosition ?? null;
  const feet = spawnNodePos ? spawnNodePos.clone() : spawnDef.feetBabylon.clone();
  feet.y = Math.max(0, feet.y);
  const { yaw, pitch } = getSpawnLookForFeet(feet);
  controller.teleportFeet(feet, yaw, pitch);
  hud?.setMode("fps");
  setActiveViewpoint("spawn");
}

function formatLoadError(err: unknown): string {
  const detail = err instanceof Error ? err.message : String(err);
  return `暂时无法加载校园模型 /models/campus_exterior.glb。请确认 assets/models/campus_exterior.glb 已由 V2 Blender 流程生成，然后点击“重新加载”。（${detail}）`;
}

let loading = false;

// GLB parsing can finish while the GPU is still compiling the exterior shaders.
// Wait for actual draws, not the procedural sky, NPCs or a fixed timer.
function waitForCampusFrame(result: CampusLoadResult): Promise<void> {
  return new Promise((resolve, reject) => {
    let ground = false, building = false;
    const subscriptions: Array<() => void> = [];
    for (const mesh of result.renderMeshes) {
      if (!(mesh instanceof Mesh) || !/^(GROUND_|COLLIDE_)/i.test(mesh.name)) continue;
      const observer = mesh.onAfterRenderObservable.add(() => {
        if (engine.currentRenderPassId !== camera.renderPassId) return;
        if (/^GROUND_/i.test(mesh.name)) ground = true;
        else building = true;
      });
      subscriptions.push(() => observer.remove());
    }
    const deadline = performance.now()+60000;
    const frame = scene.onAfterRenderObservable.add(() => {
      if ((!ground || !building) && performance.now()<deadline) {
        ground = building = false;
        return;
      }
      frame.remove();
      for (const unsubscribe of subscriptions) unsubscribe();
      if (ground && building) resolve();
      else reject(Error("校园首帧未完成，请重新加载页面"));
    });
  });
}

async function startLoad(): Promise<void> {
  if (loading) return;
  loading = true;
  loaded = false;
  loadError = null;
  hud?.setRetrying();
  try {
    const result = await loadCampus(
      scene,
      (fraction, label) => hud?.setProgress(fraction, label),
      () => interiors.getActive() !== null,
    );
    loadResult = result;

    interiors.setExteriorProbes(result.probeMeshes);
    quality.setShadowCasters(result.alwaysCasters, result.highOnlyCasters);
    installDaylight(
      scene,
      result,
      skyMesh,
      () => quality.getLevel() === "high" && !interiors.getActive(),
      () => quality.getMirrorMinRefreshMs(),
      // V3 Track B: 768 px pond mirror on discrete GPUs, 512 px on low / integrated.
      () => (quality.getLevel() === "high" && !quality.isIntegrated() ? 768 : 512),
    );
    atmosphere.bindWater(result.water);
    atmosphere.bindFoliageCanopy(result.foliageCanopy);
    atmosphere.bindWindowGlass(result.windowGlass);
    atmosphere.bindAerialHaze(result.aerialHaze);
    atmosphere.bindStaticMaterials(result.staticMaterials);
    atmosphere.refresh();
    applyTextureAnisotropy(result, quality.getLevel());
    result.foliageWind?.setEnabled(quality.getLevel() === "high" && !interiors.getActive());
    result.foliageCanopy?.setEnabled(!interiors.getActive());
    renderedTotalTris = result.meshes.reduce(
      (sum, info) => sum + Math.round((info.mesh.getTotalIndices() || 0) / 3),
      0,
    );
    lastTriangles = renderedTotalTris;

    const manifest = document.getElementById("west-rooms")?.textContent;
    if (manifest) {
      const {installWestRooms} = await import("./world/westRooms");
      westRooms = installWestRooms(scene, JSON.parse(manifest), extra =>
        interiors.setExteriorProbes([...result.probeMeshes,...extra]));
    }

    if (result.spawnPosition && (activeViewpointId === "spawn" || activeViewpointId === null)) {
      const feet = new Vector3(
        result.spawnPosition.x,
        Math.max(0, result.spawnPosition.y),
        result.spawnPosition.z,
      );
      const { yaw, pitch } = getSpawnLookForFeet(feet);
      controller.teleportFeet(feet, yaw, pitch);
      hud?.setMode("fps");
      setActiveViewpoint("spawn");
    }

    hud?.setProgress(.99, "正在绘制校园…");
    await waitForCampusFrame(result);
    loaded = true;
    hud?.setProgress(1, "校园已就绪，点击进入漫游");
    hud?.setLoaded();
    void modeHost.switchTo("free");
  } catch (err) {
    loaded = false;
    loadError = formatLoadError(err);
    hud?.setLoadError(loadError);
  } finally {
    loading = false;
  }
}

hud = new Hud(
  hudRoot,
  {
    onEnter: enterCampus,
    onRetry: () => {
      if (loadResult) return location.reload();
      void startLoad();
    },
    onQualityToggle: () => {
      quality.toggle();
    },
    onViewpoint: (id) => {
      applyViewpointById(id, true);
    },
    onMoodSelect: (mode) => {
      setMoodMode(mode, false);
    },
    onInteriorSelect: (id) => {
      if (id) enterInterior(id);
      else exitInterior();
    },
    onMinimapTeleport: (x, y) => {
      const wasInterior = interiors.getActive() !== null;
      if (!wasInterior) {
        const cur = controller.getPlayerBlenderPos();
        if (Math.hypot(x - cur[0], y - cur[1]) > 22) {
          transitionCurtain?.pulseMask(0.82, 210);
        }
      }
      teleportFromMinimap(x, y);
    },
    onQuickDestination: (dest) => {
      navigateQuickDestination(dest);
    },
    onOverlayChange: (open) => {
      if (open) {
        controller.exitPointerLock();
      }
    },
    onAudioToggle: () => {
      toggleAudio();
    },
    onPerspectiveToggle: () => {
      controller.togglePerspective();
    },
  },
  viewpoints,
  () => ({ fps: smoothedFps, triangles: lastTriangles }),
  quality.getLevel(),
);
const hudInstance: Hud = hud;
transitionCurtain = new TransitionCurtain(hudRoot);
const initProgress = checkins.getProgress();
hudInstance.setCheckinCount(initProgress.count, initProgress.total);
hudInstance.setAudioEnabled(soundscape.isEnabled());
hudInstance.setPerspective(controller.getPerspective());
hudInstance.setActiveViewpoint("spawn");
hudInstance.setMode(controller.getMode());
hudInstance.setQuality(quality.getLevel());
hudInstance.setMood(atmosphere.getMood());
hudInstance.setZone(currentZone);

modeHost.bindServices({
  scene,
  camera,
  controller,
  interiors,
  atmosphere,
  football,
  hud: hudInstance,
  uiRoot: v3UiRoot,
  screenBus,
  memory: memoryBridge,
  getAudioContext: () => soundscape.ensureSharedAudioContext(),
  isAudioMuted: () => soundscape.isUserMuted(),
  setMood: (mode, instant = false) => setMoodMode(mode, instant),
  switchMode: (id) => modeHost.switchTo(id),
  getActiveModeId: () => modeHost.getActiveModeId(),
  captureKeys: (handler) => modeHost.captureKeys(handler),
});

function buildWorldFrame(dt: number, playerBlender = controller.getPlayerBlenderPos()): WorldFrame {
  return {
    dt,
    nowMs: performance.now(),
    playerBlender,
    yawBabylon: controller.getYaw(),
    pitchBabylon: controller.getPitch(),
    activeInterior: interiors.getActive(),
    mood: atmosphere.getMood(),
    introVisible,
    pointerLocked: controller.isPointerLocked(),
    shiftHeld,
  };
}

let frames = 0;
let frameTimeAcc = 0;
let smoothedFps = 0;
let lastTriangles = 0;
let renderedTotalTris = 0;

let lastDrawCalls = 0;

function getDrawCalls(): number {
  return lastDrawCalls;
}

engine.runRenderLoop(() => {
  const rawDt = engine.getDeltaTime() / 1000;
  if (introVisible) {
    controller.update(0.016);
  } else {
    const simulated = Math.min(Math.max(rawDt, 0.0005), 0.136);
    const substeps = Math.max(1, Math.ceil(simulated / 0.034));
    const stepDt = simulated / substeps;
    for (let i = 0; i < substeps; i++) {
      controller.update(stepDt);
      football.update(
        stepDt,
        controller.getPlayerBlenderPos(),
        shiftHeld,
        controller.getMode() === "free" || controller.isFlying(),
      );
    }
  }
  hudInstance.setLockPrompt(!introVisible && !controller.isPointerLocked());

  const dt = Math.min(Math.max(rawDt, 0), 0.1);
  atmosphere.update(dt);
  ambientFx.update(dt);
  livingWorld.update(dt);
  loadResult?.foliageWind?.update(dt);
  if (loaded && !introVisible) {
    quality.updateFrameBudget(rawDt);
  }

  const pos = controller.getPlayerBlenderPos();
  const activeInt = interiors.getActive();
  const frame = buildWorldFrame(dt, pos);
  const westPrompt = westRooms?.update(pos, loaded && !introVisible && !activeInt, safe => {
    if (controller.getMode() === "fps" && !controller.isFlying())
      controller.teleportFeet(blenderToBabylon(safe), Math.PI, 0);
  });
  if (loaded) {
    modeHost.update(frame);
  }
  soundscape.update(dt, pos, Boolean(activeInt), atmosphere.getMood());
  checkins.update(dt, pos, !introVisible && loaded && !activeInt);

  const modePrompt = !introVisible && loaded ? modeHost.getPromptText(frame) : null;
  if (activeInt) {
    if (currentZone !== activeInt.building) {
      currentZone = activeInt.building;
      hudInstance.setZone(activeInt.building);
    }
    hudInstance.setPortalPrompt(modePrompt ?? interiors.getPromptText());
    if (!introVisible && hudInstance.isMinimapOpen()) {
      hudInstance.updateMinimap(activeInt.exteriorDoor[0], activeInt.exteriorDoor[1], 0, false, false, getMinimapDots(), null);
    }
  } else {
    const zone = resolveCampusZone(pos[0], pos[1]);
    if (zone !== currentZone) {
      currentZone = zone;
      hudInstance.setZone(zone);
    }
    interiors.updateProximity(pos);
    const promptText = westPrompt || (modePrompt ?? interiors.getPromptText() ?? football.getPromptText(pos));
    hudInstance.setPortalPrompt(introVisible ? null : promptText);
    if (!introVisible && hudInstance.isMinimapOpen()) {
      const ballP = football.getBallBlenderPos();
      hudInstance.updateMinimap(
        pos[0],
        pos[1],
        controller.getYaw(),
        controller.getMode() === "free" || controller.isFlying(),
        false,
        getMinimapDots(),
        [ballP[0], ballP[1]],
      );
    }
  }

  const dc = (engine as unknown as { _drawCalls?: { current?: number; fetchNewFrame?: () => void } })._drawCalls;
  dc?.fetchNewFrame?.();
  scene.render();
  if (dc && typeof dc.current === "number") {
    lastDrawCalls = dc.current;
  }

  frames++;
  frameTimeAcc += rawDt;
  if (frameTimeAcc >= 0.5) {
    let activeTris = 0;
    const activeMeshes = scene.getActiveMeshes();
    for (let i = 0; i < activeMeshes.length; i++) {
      const m = activeMeshes.data[i];
      if (m.isVisible && m.name !== "SKY_ATMOSPHERE_SPHERE") {
        activeTris += (m.getTotalIndices() || 0) / 3;
      }
    }
    lastTriangles = activeTris > 0 ? Math.round(activeTris) : renderedTotalTris;
    const instant = frames / frameTimeAcc;
    smoothedFps = smoothedFps > 0 ? smoothedFps * 0.35 + instant * 0.65 : instant;
    frames = 0;
    frameTimeAcc = 0;
  }
});

window.addEventListener("resize", () => {
  quality.refreshResolution();
});

window.addEventListener("keyup", (e) => {
  if (e.code === "ShiftLeft" || e.code === "ShiftRight") shiftHeld = false;
  modeHost.handleKeyUp(e);
});
window.addEventListener("blur", () => {
  shiftHeld = false;
});

window.addEventListener("keydown", (e) => {
  if (e.code === "ShiftLeft" || e.code === "ShiftRight") shiftHeld = true;
  if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target instanceof HTMLElement) {
    const tag = e.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  }
  if (!introVisible && loaded && modeHost.handleKeyDown(e, buildWorldFrame(0))) {
    return;
  }
  if (e.code === "Escape" && hudInstance.closeOverlays()) {
    return;
  }
  switch (e.code) {
    case "KeyG":
      if (!introVisible && !interiors.getActive()) {
        const res = football.kickFromPlayer(
          controller.getPlayerBlenderPos(),
          controller.getYaw(),
          controller.getPitch(),
          e.shiftKey,
        );
        if (!res.kicked && football.isPlayerOnPitch(controller.getPlayerBlenderPos())) {
          hudInstance.showStatusToast("太远啦", "靠近足球再按 G 射门", "小地图上的黑白圆点就是足球位置 · B 重置");
        }
      }
      return;
    case "KeyB":
      if (!introVisible && !interiors.getActive()) {
        football.resetToCenter(true);
      }
      return;
    case "KeyQ":
      quality.toggle();
      return;
    case "KeyM":
      hudInstance.toggleMinimap();
      return;
    case "KeyT":
      setMoodMode(nextMoodMode(atmosphere.getMood()), false);
      return;
    case "KeyH":
      if (!introVisible) hudInstance.toggleHud();
      return;
    case "KeyV":
      toggleAudio();
      return;
    case "KeyF":
      if (!introVisible) controller.togglePerspective();
      return;
    case "KeyE":
      if (!introVisible) {
        if (interiors.getActive()) {
          exitInterior();
        } else {
          const nearby = interiors.getNearby();
          if (nearby) enterInterior(nearby.id);
        }
      }
      return;
    case "KeyU": {
      if (loaded && !introVisible && !interiors.getActive()) {
        const safe = westRooms?.corridor(controller.getPlayerBlenderPos());
        if (safe) controller.teleportFeet(blenderToBabylon(safe), Math.PI, 0);
      }
      return;
    }
    case "KeyR":
      if (!introVisible) {
        respawnAtSpawn();
      }
      return;
    default:
      break;
  }
  let idx = -1;
  if (e.code.startsWith("Digit")) {
    idx = parseInt(e.code.slice(5), 10) - 1;
  } else if (e.code.startsWith("Numpad")) {
    idx = parseInt(e.code.slice(6), 10) - 1;
  }
  if (idx >= 0 && idx < viewpoints.length && !introVisible) {
    applyViewpointById(viewpoints[idx].id, true);
  }
});

exposeDebugApi({
  controller,
  quality,
  hud: hudInstance,
  scene,
  engine,
  errors: tracker,
  isLoaded: () => loaded,
  getLoadError: () => loadError,
  getLoadResult: () => loadResult,
  getLiveCounters: () => ({
    fps: smoothedFps,
    triangles: lastTriangles,
    activeMeshes: scene.getActiveMeshes().length,
    drawCalls: getDrawCalls(),
  }),
  setViewpoint: (idOrIndex) => applyViewpointById(idOrIndex, false),
  dismissIntro,
  setActiveViewpoint,
  getActiveViewpointId: () => activeViewpointId,
  setMood: (mode) => setMoodMode(mode, true),
  getMood: () => atmosphere.getMood(),
  enterInterior,
  enterInteriorAsync,
  exitInterior,
  getActiveInterior: () => interiors.getActive()?.id ?? null,
  getInteriorLoadState: () => interiors.getInteriorLoadState(),
  getAvatarSource: () => getActiveAvatarSource(),
  getInteriorStats: () => {
    const handle = interiors.getActiveHandle();
    if (!handle) {
      return {
        activePackage: null,
        collisionProxies: 0,
        groundProxies: 0,
        textures: 0,
        instances: 0,
      };
    }
    return {
      activePackage: handle.packageName,
      collisionProxies: handle.collisionProxies.length,
      groundProxies: handle.groundProxies.length,
      textures: handle.textures.length,
      instances: handle.instanceCount,
    };
  },
  teleportMinimap: teleportFromMinimap,
  getCheckinState: () => checkins.getProgress(),
  resetCheckins: () => {
    checkins.reset();
    const prog = checkins.getProgress();
    hudInstance.setCheckinCount(prog.count, prog.total);
  },
  toggleAudio,
  setPerspective: (p) => controller.setPerspective(p),
  setAvatarPreview: (enabled, speed) => controller.setAvatarPreview(enabled, speed),
  setFlying: (flying) => controller.setFlying(flying, true),
  getFootballState: () => football.getState() as unknown as Record<string, unknown>,
  kickBall: (vel, intensity) => football.launchBall(vel, intensity),
  placeBallBlender: (pos) => football.placeBallBlender(pos),
  resetBall: () => football.resetToCenter(false),
  extensions: {
    runtime: modeHost.getDebugExtension(),
    west: {
      observeSteps: (listener?: (x: number, y: number, z: number) => void) => {
        controller.onGroundStep = typeof listener === "function" ? listener : undefined;
      },
      state: () => westRooms?.state() ?? [],
      resources: () => [scene.meshes.length, scene.textures.length, scene.materials.length],
    },
  },
});

void startLoad();
