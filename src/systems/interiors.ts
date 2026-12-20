import {
  Color3,
  HemisphericLight,
  PointLight,
  Scene,
  DirectionalLight,
  AbstractMesh,
  Vector3,
} from "@babylonjs/core";
import interiorsJson from "../../data/interiors.json";
import { blenderToBabylon, clampPitch, yawPitchFromDirection, type Vec3Tuple } from "../world/coords";
import type { PlayableBounds } from "../world/layout";
import type { FpsController } from "../player/fpsController";
import type { AtmosphereController } from "./atmosphere";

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
  lighting: {
    hemiIntensity: number;
    hemiDiffuse: Vec3Tuple;
    hemiGround: Vec3Tuple;
    clearColor: Vec3Tuple;
    lights: Array<{ pos: Vec3Tuple; color: Vec3Tuple; intensity: number; range: number }>;
  };
}

export const INTERIORS = interiorsJson.interiors as InteriorDef[];

export class InteriorManager {
  private active: InteriorDef | null = null;
  private nearby: InteriorDef | null = null;
  private readonly roomLights: PointLight[];
  private savedFogMode = Scene.FOGMODE_LINEAR;

  constructor(
    private readonly scene: Scene,
    private readonly hemi: HemisphericLight,
    private readonly sun: DirectionalLight,
    private readonly skyMesh: AbstractMesh,
    private readonly exteriorBounds: PlayableBounds,
    private readonly controller: FpsController,
    private readonly atmosphere: AtmosphereController,
    private readonly defaultPipeline: { bloomWeight: number } | null = null,
  ) {
    this.savedFogMode = scene.fogMode;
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

  getNearby(): InteriorDef | null {
    return this.nearby;
  }

  getById(id: string): InteriorDef | null {
    return INTERIORS.find((item) => item.id === id) ?? null;
  }

  enter(id: string): boolean {
    const def = this.getById(id);
    if (!def) return false;
    if (!this.active) {
      this.savedFogMode = this.scene.fogMode;
    }
    this.active = def;
    this.nearby = null;

    // Dedicated interior lighting & zero exterior sunlight/fog leakage!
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

    // Constrain FPS player cleanly to room interior walls
    const a = blenderToBabylon([def.bounds.minX, def.bounds.minY, 0]);
    const b = blenderToBabylon([def.bounds.maxX, def.bounds.maxY, 0]);
    this.controller.setBounds({
      minX: Math.min(a.x, b.x),
      maxX: Math.max(a.x, b.x),
      minZ: Math.min(a.z, b.z),
      maxZ: Math.max(a.z, b.z),
    });

    const enterFeet = blenderToBabylon(def.enterPos);
    const enterEye = new Vector3(enterFeet.x, enterFeet.y + this.controller.eyeHeight, enterFeet.z);
    const lookTarget = blenderToBabylon(def.enterLookAt);
    const { yaw, pitch } = yawPitchFromDirection(lookTarget.subtract(enterEye));
    this.controller.teleportFeet(enterFeet, yaw, clampPitch(pitch));
    return true;
  }

  exit(): boolean {
    if (!this.active) return false;
    const prev = this.active;
    this.active = null;

    this.roomLights.forEach((pl) => pl.setEnabled(false));
    this.sun.setEnabled(true);
    this.skyMesh.setEnabled(true);
    this.scene.fogMode = this.savedFogMode || Scene.FOGMODE_LINEAR;
    if (this.defaultPipeline) this.defaultPipeline.bloomWeight = 0.16;
    this.atmosphere.refresh();

    this.controller.setBounds(this.exteriorBounds);
    const retFeet = blenderToBabylon(prev.exteriorReturnPos);
    const retEye = new Vector3(retFeet.x, retFeet.y + this.controller.eyeHeight, retFeet.z);
    const lookTarget = blenderToBabylon(prev.exteriorReturnLookAt);
    const { yaw, pitch } = yawPitchFromDirection(lookTarget.subtract(retEye));
    this.controller.teleportFeet(retFeet, yaw, clampPitch(pitch));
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
    if (this.active) {
      this.nearby = null;
      return null;
    }
    let best: InteriorDef | null = null;
    let bestDist = Infinity;
    for (const def of INTERIORS) {
      const dx = playerBlender[0] - def.exteriorDoor[0];
      const dy = playerBlender[1] - def.exteriorDoor[1];
      const dist = Math.hypot(dx, dy);
      if (dist <= def.triggerRadius && dist < bestDist) {
        best = def;
        bestDist = dist;
      }
    }
    this.nearby = best;
    return best;
  }

  getPromptText(): string | null {
    if (this.active) {
      return `当前位于：${this.active.building} · 按 E 返回室外`;
    }
    if (this.nearby) {
      return `按 E 进入 ${this.nearby.label}（${this.nearby.building}）`;
    }
    return null;
  }
}
