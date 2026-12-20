import "./style.css";
import { Vector3 } from "@babylonjs/core";
import { createEngineAndScene } from "./engine/createScene";
import { applyTextureAnisotropy, loadCampus, type CampusLoadResult } from "./world/loadCampus";
import { resolveCampusZone } from "./world/zones";
import { FpsController } from "./player/fpsController";
import { QualityManager } from "./systems/quality";
import {
  AtmosphereController,
  isMoodMode,
  nextMoodMode,
  type MoodMode,
} from "./systems/atmosphere";
import { AmbientCampusFx } from "./systems/ambientFx";
import { InteriorManager } from "./systems/interiors";
import { Hud } from "./ui/hud";
import { exposeDebugApi, installErrorTracking } from "./systems/debugApi";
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
} = createEngineAndScene(canvas);
const bounds = getMovementBoundsBabylon();
const spawnDef = getDefaultSpawn();
const atmosphere = new AtmosphereController(scene, hemi, sun, shadowGenerator, skyMat);

let loaded = false;
let loadError: string | null = null;
let loadResult: CampusLoadResult | null = null;
let activeViewpointId: string | null = "spawn";
let introVisible = true;
let currentZone = resolveCampusZone(2, -82);

const controller = new FpsController(scene, camera, canvas, {
  eyeHeight: EYE_HEIGHT,
  bounds,
  initialFeet: spawnDef.feetBabylon,
  initialYaw: spawnDef.yaw,
  initialPitch: spawnDef.pitch,
});
controller.setPaused(true);

const interiors = new InteriorManager(scene, hemi, sun, skyMesh, bounds, controller, atmosphere, defaultPipeline);
const ambientFx = new AmbientCampusFx(scene);

let hud: Hud | null = null;
const quality = new QualityManager(
  engine,
  scene,
  sun,
  shadowGenerator,
  (level) => {
    hud?.setQuality(level);
    applyTextureAnisotropy(loadResult, level);
    ambientFx.setEnabled(level === "high");
  },
  { camera, ssao: ssaoPipeline, postFx: defaultPipeline },
);

function setMoodMode(mode: MoodMode, instant: boolean): MoodMode {
  if (!isMoodMode(mode)) return atmosphere.getMood();
  const applied = atmosphere.setMood(mode, instant);
  hud?.setMood(applied);
  return applied;
}

function setActiveViewpoint(id: string | null): void {
  activeViewpointId = id;
  hud?.setActiveViewpoint(id);
}

function enterInterior(id: string): boolean {
  if (!interiors.enter(id)) return false;
  ambientFx.setInInterior(true);
  const active = interiors.getActive();
  hud?.setMode("fps");
  hud?.setActiveInterior(id);
  hud?.setActiveViewpoint(null);
  if (active) {
    hud?.setZone(active.building);
    hud?.updateMinimap(active.exteriorDoor[0], active.exteriorDoor[1], 0, false, true);
  }
  hud?.setPortalPrompt(interiors.getPromptText());
  return true;
}

function exitInterior(): boolean {
  if (!interiors.exit()) return false;
  ambientFx.setInInterior(false);
  hud?.setMode("fps");
  hud?.setActiveInterior(null);
  hud?.setPortalPrompt(null);
  return true;
}

function applyViewpointById(idOrIndex: string | number): boolean {
  const vp = resolveViewpoint(idOrIndex);
  if (!vp) return false;
  if (interiors.getActive()) exitInterior();
  const setup = getViewpointSetup(vp);
  if (setup.free) {
    controller.setFreeCamera(setup.eyeBabylon, setup.yaw, setup.pitch);
    hud?.setMode("free");
  } else {
    controller.teleportFeet(setup.feetBabylon, setup.yaw, setup.pitch);
    hud?.setMode("fps");
  }
  setActiveViewpoint(vp.id);
  return true;
}

function dismissIntro(): void {
  if (!introVisible) return;
  introVisible = false;
  hud?.dismissIntro();
  controller.setPaused(false);
}

function enterCampus(): void {
  dismissIntro();
  controller.requestPointerLock();
  hud?.setLockPrompt(!controller.isPointerLocked());
}

function respawnAtSpawn(): void {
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
  return `暂时无法加载校园模型 /models/campus.glb。请确认 assets/models/campus.glb 已由 Blender 流程生成，然后点击“重新加载”。（${detail}）`;
}

let loading = false;

async function startLoad(): Promise<void> {
  if (loading) return;
  loading = true;
  loaded = false;
  loadError = null;
  hud?.setRetrying();
  try {
    const result = await loadCampus(scene, (fraction, label) => {
      hud?.setProgress(fraction, label);
    });
    loadResult = result;

    const probeMeshes = result.meshes
      .filter((m) => m.tag === "GROUND" || m.tag === "COLLIDE" || (m.tag === "INTERIOR" && m.name.toUpperCase().includes("GROUND")))
      .map((m) => m.mesh);
    controller.setProbeMeshes(probeMeshes);
    quality.setShadowCasters(result.alwaysCasters, result.highOnlyCasters);
    atmosphere.bindWater(result.water);
    atmosphere.refresh();
    applyTextureAnisotropy(result, quality.getLevel());
    renderedTotalTris = result.meshes.reduce(
      (sum, info) => sum + Math.round((info.mesh.getTotalIndices() || 0) / 3),
      0,
    );
    lastTriangles = renderedTotalTris;

    loaded = true;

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

    hud?.setProgress(1, "校园已就绪，点击进入漫游");
    hud?.setLoaded();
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
      void startLoad();
    },
    onQualityToggle: () => {
      quality.toggle();
    },
    onViewpoint: (id) => {
      applyViewpointById(id);
    },
    onMoodSelect: (mode) => {
      setMoodMode(mode, false);
    },
    onInteriorSelect: (id) => {
      if (id) enterInterior(id);
      else exitInterior();
    },
  },
  viewpoints,
  () => ({ fps: smoothedFps, triangles: lastTriangles }),
  quality.getLevel(),
);
const hudInstance: Hud = hud;
hudInstance.setActiveViewpoint("spawn");
hudInstance.setMode(controller.getMode());
hudInstance.setQuality(quality.getLevel());
hudInstance.setMood(atmosphere.getMood());
hudInstance.setZone(currentZone);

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
    const simulated = Math.min(Math.max(rawDt, 0.0005), 0.34);
    const substeps = Math.max(1, Math.ceil(simulated / 0.034));
    const stepDt = simulated / substeps;
    for (let i = 0; i < substeps; i++) {
      controller.update(stepDt);
    }
  }
  hudInstance.setLockPrompt(!introVisible && !controller.isPointerLocked());

  const dt = Math.min(Math.max(rawDt, 0), 0.1);
  atmosphere.update(dt);
  ambientFx.update(dt);

  const pos = controller.getPlayerBlenderPos();
  const activeInt = interiors.getActive();
  if (activeInt) {
    if (currentZone !== activeInt.building) {
      currentZone = activeInt.building;
      hudInstance.setZone(activeInt.building);
    }
    hudInstance.setPortalPrompt(interiors.getPromptText());
    if (!introVisible) {
      hudInstance.updateMinimap(activeInt.exteriorDoor[0], activeInt.exteriorDoor[1], 0, false);
    }
  } else {
    const zone = resolveCampusZone(pos[0], pos[1]);
    if (zone !== currentZone) {
      currentZone = zone;
      hudInstance.setZone(zone);
    }
    interiors.updateProximity(pos);
    hudInstance.setPortalPrompt(introVisible ? null : interiors.getPromptText());
    if (!introVisible) {
      hudInstance.updateMinimap(pos[0], pos[1], controller.getYaw(), controller.getMode() === "free");
    }
  }

  const dc = (engine as unknown as { _drawCalls?: { current?: number; fetchNewFrame?: () => void } })._drawCalls;
  dc?.fetchNewFrame?.();
  scene.render();
  if (dc && typeof dc.current === "number") {
    lastDrawCalls = dc.current;
  }

  let activeTris = 0;
  const activeMeshes = scene.getActiveMeshes();
  for (let i = 0; i < activeMeshes.length; i++) {
    const m = activeMeshes.data[i];
    if (m.isVisible && m.name !== "SKY_ATMOSPHERE_SPHERE") {
      activeTris += (m.getTotalIndices() || 0) / 3;
    }
  }
  lastTriangles = activeTris > 0 ? Math.round(activeTris) : renderedTotalTris;
  frames++;
  frameTimeAcc += rawDt;
  if (frameTimeAcc >= 0.5) {
    const instant = frames / frameTimeAcc;
    smoothedFps = smoothedFps > 0 ? smoothedFps * 0.35 + instant * 0.65 : instant;
    frames = 0;
    frameTimeAcc = 0;
  }
});

window.addEventListener("resize", () => {
  quality.refreshResolution();
});

window.addEventListener("keydown", (e) => {
  if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target instanceof HTMLElement) {
    const tag = e.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  }
  switch (e.code) {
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
    case "KeyE":
      if (!introVisible) {
        const res = interiors.togglePortal();
        hudInstance.setActiveInterior(res);
        hudInstance.setPortalPrompt(interiors.getPromptText());
        if (res) hudInstance.setActiveViewpoint(null);
      }
      return;
    case "KeyR":
      if (!introVisible) {
        if (interiors.getActive()) exitInterior();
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
    applyViewpointById(viewpoints[idx].id);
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
  setViewpoint: applyViewpointById,
  dismissIntro,
  setActiveViewpoint,
  getActiveViewpointId: () => activeViewpointId,
  setMood: (mode) => setMoodMode(mode, true),
  getMood: () => atmosphere.getMood(),
  enterInterior,
  exitInterior,
  getActiveInterior: () => interiors.getActive()?.id ?? null,
});

void startLoad();
