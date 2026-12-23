import {
  Color3,
  Engine,
  Mesh,
  MeshBuilder,
  Quaternion,
  StandardMaterial,
  TransformNode,
  Vector3,
} from "@babylonjs/core";
import type {
  CampusServices,
  Disposable,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
import type { InteriorDef } from "../../../systems/interiors";
import { blenderToBabylon, type Vec3Tuple } from "../../../world/coords";
import type { RoomHandle } from "../../../world/loadInterior";
import {
  BALL_RADIUS,
  BasketballBody,
  BasketballSfx,
  DUNK_MAX_DIST_M,
  SWEET_SPOT_CHARGE,
  computeChargedVelocity,
  sampleArcPointsB,
  solveOptimalShot,
  type CourtDef,
  type HoopDef,
  type ShotResultKind,
  type ShotScoreEvent,
} from "./ballBody";
import { drawGymScoreboard } from "./scoreboardRenderer";

export interface BasketballUiState {
  readonly active: boolean;
  readonly courtLabel: string;
  readonly isGym: boolean;
  readonly holdingBall: boolean;
  readonly charging: boolean;
  readonly charge01: number;
  readonly canDunk: boolean;
  readonly distanceToHoopM: number;
  readonly score: number;
  readonly makes: number;
  readonly attempts: number;
  readonly streak: number;
  readonly bestStreak: number;
  readonly lastShotLabel: string;
  readonly lastShotActive: boolean;
}

interface PersistedBasketballStats {
  score: number;
  makes: number;
  attempts: number;
  bestStreak: number;
}

const STATS_MEMORY_KEY = "basketball.stats";
const ARC_STEPS = 28;
const CHARGE_CYCLE_SEC = 1.15;
const GYM_SCOREBOARD_OVERLAY_ID = "gym_scoreboard";

// Millimeter-accurate courts & hoops from docs/V3_ANCHOR_SURVEY.json
const GYM_COURT: CourtDef = {
  id: "gym_2f",
  zone: "gym",
  label: "二楼体育馆 · 木地板主馆",
  floorZ: 0.0,
  restitution: 0.78,
  centerB: [425.0, 260.0, 0.0],
  boundsB: { minX: 411.4, maxX: 438.6, minY: 248.4, maxY: 271.6 },
  hoops: [
    {
      id: "gym_west",
      rimCenterB: [412.78, 260.0, 3.05],
      rimRadius: 0.24,
      backboardAxis: "X",
      backboardPlane: 412.5,
      backboardNormalB: [1, 0, 0],
      backboardSpanMin: 259.08,
      backboardSpanMax: 260.92,
      backboardZMin: 2.91,
      backboardZMax: 3.99,
    },
    {
      id: "gym_east",
      rimCenterB: [437.22, 260.0, 3.05],
      rimRadius: 0.24,
      backboardAxis: "X",
      backboardPlane: 437.5,
      backboardNormalB: [-1, 0, 0],
      backboardSpanMin: 259.08,
      backboardSpanMax: 260.92,
      backboardZMin: 2.91,
      backboardZMax: 3.99,
    },
  ],
};

function makeOutdoorCourt(id: string, label: string, centerY: number): CourtDef {
  return {
    id,
    zone: "exterior",
    label,
    floorZ: 0.944,
    restitution: 0.72,
    centerB: [-15.2, centerY, 0.944],
    boundsB: { minX: -21.9, maxX: -8.5, minY: centerY - 13.0, maxY: centerY + 13.0 },
    hoops: [
      {
        id: `${id}_south`,
        rimCenterB: [-15.2, centerY - 11.06, 3.95],
        rimRadius: 0.24,
        backboardAxis: "Y",
        backboardPlane: centerY - 11.32,
        backboardNormalB: [0, 1, 0],
        backboardSpanMin: -16.12,
        backboardSpanMax: -14.28,
        backboardZMin: 3.76,
        backboardZMax: 4.84,
      },
      {
        id: `${id}_north`,
        rimCenterB: [-15.2, centerY + 11.06, 3.95],
        rimRadius: 0.24,
        backboardAxis: "Y",
        backboardPlane: centerY + 11.32,
        backboardNormalB: [0, -1, 0],
        backboardSpanMin: -16.12,
        backboardSpanMax: -14.28,
        backboardZMin: 3.76,
        backboardZMax: 4.84,
      },
    ],
  };
}

const OUTDOOR_COURTS: readonly CourtDef[] = [
  makeOutdoorCourt("bb_south_0", "室外 1 号蓝红球场（南）", -62.0),
  makeOutdoorCourt("bb_south_1", "室外 2 号蓝红球场（中南）", -34.0),
  makeOutdoorCourt("bb_north_0", "室外 3 号蓝红球场（中北）", 12.0),
  makeOutdoorCourt("bb_north_1", "室外 4 号蓝红球场（北）", 40.0),
];

function isPointNearCourt(posB: Vec3Tuple, court: CourtDef, pad = 2.6): boolean {
  const b = court.boundsB;
  return (
    posB[0] >= b.minX - pad &&
    posB[0] <= b.maxX + pad &&
    posB[1] >= b.minY - pad &&
    posB[1] <= b.maxY + pad
  );
}

function formatShotLabel(kind: ShotResultKind, points: 2 | 3): string {
  switch (kind) {
    case "dunk":
      return `暴扣 +${points}`;
    case "swish":
      return `空心入网 +${points}`;
    case "bank":
      return `打板命中 +${points}`;
    case "rim":
      return `擦筐命中 +${points}`;
  }
}

interface VisualBallRig {
  readonly root: TransformNode;
  readonly spinNode: TransformNode;
  readonly shadowDisc: Mesh;
  readonly dispose: () => void;
}

/** Zero-texture procedural pebbled orange basketball with crisp dark seam rings + soft floor shadow. */
function createBallRig(scene: CampusServices["scene"], tag: string): VisualBallRig {
  const root = new TransformNode(`V3_BBALL_ROOT_${tag}`, scene);
  const spinNode = new TransformNode(`V3_BBALL_SPIN_${tag}`, scene);
  spinNode.parent = root;
  spinNode.rotationQuaternion = Quaternion.Identity();

  const sphere = MeshBuilder.CreateSphere(
    `V3_BBALL_SPHERE_${tag}`,
    { diameter: BALL_RADIUS * 2, segments: 14 },
    scene,
  );
  sphere.parent = spinNode;
  sphere.isPickable = false;
  sphere.checkCollisions = false;

  const leatherMat = new StandardMaterial(`V3_BBALL_MAT_${tag}`, scene);
  leatherMat.diffuseColor = new Color3(0.83, 0.36, 0.11);
  leatherMat.specularColor = new Color3(0.24, 0.14, 0.08);
  leatherMat.specularPower = 24;
  leatherMat.emissiveColor = new Color3(0.08, 0.03, 0.01);
  sphere.material = leatherMat;

  const seamMat = new StandardMaterial(`V3_BBALL_SEAM_${tag}`, scene);
  seamMat.diffuseColor = new Color3(0.11, 0.09, 0.08);
  seamMat.specularColor = Color3.Black();

  const seams: Mesh[] = [];
  const rotations: Array<[number, number, number]> = [
    [0, 0, 0],
    [Math.PI * 0.5, 0, 0],
    [0, 0, Math.PI * 0.5],
  ];
  rotations.forEach(([rx, ry, rz], idx) => {
    const ring = MeshBuilder.CreateTorus(
      `V3_BBALL_SEAM_${tag}_${idx}`,
      { diameter: BALL_RADIUS * 2.012, thickness: 0.006, tessellation: 20 },
      scene,
    );
    ring.parent = spinNode;
    ring.rotation.set(rx, ry, rz);
    ring.isPickable = false;
    ring.checkCollisions = false;
    ring.material = seamMat;
    seams.push(ring);
  });

  const shadowDisc = MeshBuilder.CreateDisc(
    `V3_BBALL_SHADOW_${tag}`,
    { radius: BALL_RADIUS * 1.15, tessellation: 14 },
    scene,
  );
  shadowDisc.rotation.x = Math.PI * 0.5;
  shadowDisc.isPickable = false;
  shadowDisc.checkCollisions = false;
  const shadowMat = new StandardMaterial(`V3_BBALL_SHADOW_MAT_${tag}`, scene);
  shadowMat.disableLighting = true;
  shadowMat.diffuseColor = Color3.Black();
  shadowMat.emissiveColor = Color3.Black();
  shadowMat.alpha = 0.28;
  shadowDisc.material = shadowMat;

  return {
    root,
    spinNode,
    shadowDisc,
    dispose: () => {
      sphere.dispose(false, false);
      seams.forEach((m) => m.dispose(false, false));
      shadowDisc.dispose(false, false);
      leatherMat.dispose(false, false);
      seamMat.dispose(false, false);
      shadowMat.dispose(false, false);
      spinNode.dispose();
      root.dispose();
    },
  };
}

export class BasketballActivity implements FreeActivityPlugin {
  readonly id = "free/basketball" as const;
  readonly label = "校园篮球投篮";
  readonly zones = ["gym", "exterior"] as const;

  private services: CampusServices | null = null;
  private sfx: BasketballSfx | null = null;
  private body: BasketballBody | null = null;

  private outdoorRig: VisualBallRig | null = null;
  private gymScope: ResourceScope | null = null;
  private gymRig: VisualBallRig | null = null;
  private scoreboardOverlay: Disposable | null = null;
  private scoreboardUpdates = 0;

  // Shared 28-dot trajectory arc thin-instance mesh (0 textures)
  private arcMesh: Mesh | null = null;
  private arcMatrixBuf = new Float32Array(ARC_STEPS * 16);
  private arcColorBuf = new Float32Array(ARC_STEPS * 4);

  // Active court & gameplay state
  private inGym = false;
  private activeCourt: CourtDef | null = null;
  private outdoorCourt: CourtDef = OUTDOOR_COURTS[1]; // bb_south_1 near main spine
  private targetHoop: HoopDef | null = null;
  private charging = false;
  private chargeStartMs = 0;
  private charge01 = 0;
  private pickupCooldownSec = 0;
  private distanceToHoopM = 6.0;
  private canDunk = false;

  // Stats
  private score = 0;
  private makes = 0;
  private attempts = 0;
  private streak = 0;
  private bestStreak = 0;
  private lastShotLabel = "";
  private lastShotAtMs = -99999;
  private lastScoreboardDrawMs = 0;

  private readonly listeners = new Set<() => void>();
  private cachedUiState: BasketballUiState | null = null;
  private lastUiNotifyMs = 0;

  mount(scope: ResourceScope, services: CampusServices): void {
    this.services = services;
    const saved = services.memory.get<Partial<PersistedBasketballStats>>(STATS_MEMORY_KEY, {});
    this.score = typeof saved.score === "number" && Number.isFinite(saved.score) ? saved.score : 0;
    this.makes = typeof saved.makes === "number" && Number.isFinite(saved.makes) ? saved.makes : 0;
    this.attempts =
      typeof saved.attempts === "number" && Number.isFinite(saved.attempts) ? saved.attempts : 0;
    this.bestStreak =
      typeof saved.bestStreak === "number" && Number.isFinite(saved.bestStreak)
        ? saved.bestStreak
        : 0;

    const sfx = new BasketballSfx(
      () => services.getAudioContext(),
      () => services.isAudioMuted(),
    );
    this.sfx = sfx;

    this.body = new BasketballBody({
      onBounce: (intensity, isWood) => sfx.playBounce(intensity, isWood),
      onBackboard: (intensity) => sfx.playBackboard(intensity),
      onRim: (intensity) => sfx.playRim(intensity),
      onScore: (ev) => this.handleScore(ev),
    });
    this.body.resetTo([
      this.outdoorCourt.centerB[0],
      this.outdoorCourt.centerB[1],
      this.outdoorCourt.floorZ + BALL_RADIUS,
    ]);

    // Outdoor basketball rig (0 textures, ~120 tris)
    const outdoorRig = createBallRig(services.scene, "EXT");
    this.outdoorRig = outdoorRig;
    scope.own(outdoorRig);
    this.syncRigToBody(outdoorRig, this.body, this.outdoorCourt.floorZ, 0);

    // 28-dot thin-instance aim arc mesh (0 textures, refined compact dots)
    const arcDot = MeshBuilder.CreateSphere(
      "V3_BBALL_ARC_DOTS",
      { diameter: 0.046, segments: 8 },
      services.scene,
    );
    arcDot.isPickable = false;
    arcDot.checkCollisions = false;
    arcDot.alwaysSelectAsActiveMesh = true;
    const arcMat = new StandardMaterial("V3_BBALL_ARC_MAT", services.scene);
    arcMat.disableLighting = true;
    arcMat.diffuseColor = Color3.White();
    arcMat.emissiveColor = Color3.White();
    arcMat.alpha = 0.88;
    arcMat.alphaMode = Engine.ALPHA_COMBINE;
    arcDot.material = arcMat;
    this.clearArcInstances();
    arcDot.thinInstanceSetBuffer("matrix", this.arcMatrixBuf, 16, false);
    arcDot.thinInstanceSetBuffer("color", this.arcColorBuf, 4, false);
    arcDot.thinInstanceCount = ARC_STEPS;
    arcDot.isVisible = false;
    this.arcMesh = arcDot;
    scope.own(arcDot);
    scope.own(arcMat);

    // Listen for KeyG release to fire charged shot
    scope.addWindowListener("keyup", (ev) => {
      if (ev.code === "KeyG" && this.charging) {
        this.releaseShot();
      }
    });

    scope.defer(() => {
      this.teardownGymVisuals();
      this.outdoorRig = null;
      this.arcMesh = null;
      this.body = null;
      this.sfx = null;
      this.services = null;
      this.listeners.clear();
    });

    const debugGlobal = (window as unknown as {
      __campusDebug?: { extensions?: Record<string, unknown> };
    }).__campusDebug;
    if (debugGlobal?.extensions) {
      debugGlobal.extensions.basketball = this.getDebugApi();
      scope.defer(() => {
        if (debugGlobal.extensions) delete debugGlobal.extensions.basketball;
      });
    }

    if (services.interiors.getActive()?.id === "gym") {
      this.enterGymMode();
    }
    this.emitChange();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getUiState(): BasketballUiState {
    if (this.cachedUiState) return this.cachedUiState;
    const nowMs = performance.now();
    const lastShotActive = nowMs - this.lastShotAtMs < 2600 && this.lastShotLabel.length > 0;
    const state: BasketballUiState = {
      active: this.activeCourt !== null,
      courtLabel: this.activeCourt?.label ?? "",
      isGym: this.inGym,
      holdingBall: Boolean(this.body?.held),
      charging: this.charging,
      charge01: this.charge01,
      canDunk: this.canDunk,
      distanceToHoopM: this.distanceToHoopM,
      score: this.score,
      makes: this.makes,
      attempts: this.attempts,
      streak: this.streak,
      bestStreak: this.bestStreak,
      lastShotLabel: this.lastShotLabel,
      lastShotActive,
    };
    this.cachedUiState = state;
    return state;
  }

  onInteriorEntered(def: InteriorDef, _handle: RoomHandle): void {
    if (def.id === "gym") {
      this.enterGymMode();
    } else {
      this.charging = false;
      if (this.arcMesh) this.arcMesh.isVisible = false;
      if (this.outdoorRig) {
        this.outdoorRig.root.setEnabled(false);
        this.outdoorRig.shadowDisc.setEnabled(false);
      }
      this.activeCourt = null;
      this.emitChange();
    }
  }

  onInteriorExited(def: InteriorDef): void {
    if (def.id === "gym") {
      this.teardownGymVisuals();
      this.inGym = false;
      this.charging = false;
      if (this.arcMesh) this.arcMesh.isVisible = false;
      this.activeCourt = null;
      if (this.body) {
        this.body.resetTo([
          this.outdoorCourt.centerB[0],
          this.outdoorCourt.centerB[1],
          this.outdoorCourt.floorZ + BALL_RADIUS,
        ]);
      }
    }
    if (this.outdoorRig) {
      this.outdoorRig.root.setEnabled(true);
      this.outdoorRig.shadowDisc.setEnabled(true);
    }
    this.emitChange();
  }

  getPromptText(frame: WorldFrame): string | null {
    if (!this.activeCourt || !this.body || frame.introVisible) return null;
    if (this.body.held) {
      if (this.canDunk) {
        return "篮下暴扣区 · 点按 G 直接暴扣 · B 重摆球";
      }
      return this.charging
        ? "松开 G 出手投篮 · 对准甜区空心入网！"
        : "持球中 · 按住 G 蓄力瞄准投篮 · B 重摆球";
    }
    const distBall = Math.hypot(
      frame.playerBlender[0] - this.body.posB[0],
      frame.playerBlender[1] - this.body.posB[1],
    );
    if (distBall < 4.0) {
      return "靠近自动拾球 · 或按 B 立即取球投篮";
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (!this.activeCourt || frame.introVisible || !this.body) return false;
    if (event.code === "KeyG") {
      if (!this.body.held) {
        this.pickupOrReset();
      }
      if (this.canDunk) {
        this.executeDunk();
      } else {
        this.beginCharge();
      }
      return true;
    }
    if (event.code === "KeyB") {
      this.pickupOrReset();
      return true;
    }
    return false;
  }

  update(frame: WorldFrame): void {
    if (!this.body || !this.services) return;
    const dt = Math.max(0, Math.min(0.08, frame.dt));
    const nowMs = frame.nowMs;

    // Determine active court (gym or nearest outdoor basketball court)
    let court: CourtDef | null = null;
    if (this.inGym) {
      court = GYM_COURT;
    } else if (!frame.activeInterior) {
      for (const c of OUTDOOR_COURTS) {
        if (isPointNearCourt(frame.playerBlender, c, 2.8)) {
          court = c;
          break;
        }
      }
      if (court && court.id !== this.outdoorCourt.id && !this.body.activeShot) {
        this.outdoorCourt = court;
        if (!this.body.held) {
          this.body.resetTo([court.centerB[0], court.centerB[1], court.floorZ + BALL_RADIUS]);
        }
      }
    }

    const prevCourtId = this.activeCourt?.id ?? null;
    this.activeCourt = court;
    if ((court?.id ?? null) !== prevCourtId) {
      if (!court) {
        this.charging = false;
        this.body.held = false;
        if (this.arcMesh) this.arcMesh.isVisible = false;
      }
      this.emitChange();
    }

    const simCourt = this.inGym ? GYM_COURT : this.outdoorCourt;
    const activeRig = this.inGym ? this.gymRig : this.outdoorRig;

    // Pick target hoop & check auto-pickup when on an active court
    if (court && !frame.introVisible) {
      this.targetHoop = this.selectTargetHoop(frame.playerBlender, frame.yawBabylon, court);
      if (this.targetHoop) {
        const dHoop = Math.hypot(
          frame.playerBlender[0] - this.targetHoop.rimCenterB[0],
          frame.playerBlender[1] - this.targetHoop.rimCenterB[1],
        );
        this.distanceToHoopM = dHoop;
        this.canDunk = this.body.held && dHoop <= DUNK_MAX_DIST_M;
      }

      // Auto-pickup loose ball only after simulation cooldown & not while rising on an active shot
      if (this.pickupCooldownSec > 0) {
        this.pickupCooldownSec = Math.max(0, this.pickupCooldownSec - dt);
      }
      if (!this.body.held && this.pickupCooldownSec <= 0 && !this.body.activeShot) {
        const dBall = Math.hypot(
          frame.playerBlender[0] - this.body.posB[0],
          frame.playerBlender[1] - this.body.posB[1],
        );
        const lowEnough = this.body.posB[2] <= court.floorZ + 1.65;
        if (dBall <= 1.38 && lowEnough) {
          this.body.held = true;
          this.body.activeShot = false;
          this.emitChange();
        }
      }
    }

    // Update held position (gentle dribble bob in front-right of player) or step free physics
    if (this.body.held && court) {
      const handB = this.computeShooterHandB(frame.playerBlender, frame.yawBabylon, nowMs);
      this.body.posB = handB;
      this.body.velB = [0, 0, 0];
      if (this.charging && this.targetHoop) {
        const elapsedSec = (nowMs - this.chargeStartMs) / 1000;
        // Ping-pong sweep 0 -> 1 -> 0 for crisp timing skill
        const phase = (elapsedSec / CHARGE_CYCLE_SEC) % 2;
        this.charge01 = phase <= 1 ? phase : 2 - phase;
        this.updateArcPreview(handB, this.targetHoop, court.floorZ);
      } else if (this.arcMesh) {
        this.arcMesh.isVisible = false;
      }
    } else {
      if (this.arcMesh) this.arcMesh.isVisible = false;
      this.body.step(dt, simCourt, nowMs);
    }

    if (activeRig) {
      this.syncRigToBody(activeRig, this.body, simCourt.floorZ, dt);
    }

    // Refresh gym scoreboard glow decay when inside gym
    if (this.inGym) {
      const flashActive = nowMs - this.lastShotAtMs < 2800;
      const interval = flashActive ? 80 : 1200;
      if (nowMs - this.lastScoreboardDrawMs >= interval) {
        this.redrawGymScoreboard(nowMs);
      }
    }

    // Throttled Preact UI sync while charging or showing shot banner
    if (
      court &&
      (this.charging ||
        nowMs - this.lastShotAtMs < 2700 ||
        nowMs - this.lastUiNotifyMs >= 220)
    ) {
      this.lastUiNotifyMs = nowMs;
      this.emitChange();
    }
  }

  // ---------------- Public UI Actions ----------------

  beginCharge(): void {
    if (!this.activeCourt || !this.body) return;
    if (!this.body.held) this.pickupOrReset();
    if (this.canDunk) {
      this.executeDunk();
      return;
    }
    if (this.charging) return;
    this.charging = true;
    this.chargeStartMs = performance.now();
    this.charge01 = 0.08;
    this.emitChange();
  }

  releaseShot(overrideCharge?: number): void {
    if (!this.activeCourt || !this.body || !this.services) return;
    if (typeof overrideCharge !== "number" && !this.charging) return;
    const hoop =
      this.targetHoop ??
      this.selectTargetHoop(
        this.services.controller.getPlayerBlenderPos(),
        this.services.controller.getYaw(),
        this.activeCourt,
      );
    if (!hoop) {
      this.charging = false;
      if (this.arcMesh) this.arcMesh.isVisible = false;
      return;
    }
    const charge = typeof overrideCharge === "number" ? overrideCharge : this.charge01;
    const playerB = this.services.controller.getPlayerBlenderPos();
    const handB = this.computeShooterHandB(playerB, this.services.controller.getYaw(), performance.now());
    const distM = Math.hypot(playerB[0] - hoop.rimCenterB[0], playerB[1] - hoop.rimCenterB[1]);
    const velB = computeChargedVelocity(handB, hoop, charge);

    this.charging = false;
    this.charge01 = 0;
    if (this.arcMesh) this.arcMesh.isVisible = false;
    this.pickupCooldownSec = 0.65;
    this.attempts += 1;
    this.persistStats();
    this.body.launch(handB, velB, distM, false);
    this.sfx?.playBounce(0.35, this.inGym);
    if (this.inGym) this.redrawGymScoreboard(performance.now());
    this.emitChange();
  }

  executeDunk(): void {
    if (!this.activeCourt || !this.body || !this.services) return;
    const hoop =
      this.targetHoop ??
      this.selectTargetHoop(
        this.services.controller.getPlayerBlenderPos(),
        this.services.controller.getYaw(),
        this.activeCourt,
      );
    if (!hoop) return;

    this.charging = false;
    if (this.arcMesh) this.arcMesh.isVisible = false;
    this.pickupCooldownSec = 0.7;
    this.attempts += 1;
    this.persistStats();
    this.services.controller.triggerJump();

    // Launch ball directly from just above the rim straight downward for a thunderous dunk
    const dunkOriginB: Vec3Tuple = [
      hoop.rimCenterB[0],
      hoop.rimCenterB[1],
      hoop.rimCenterB[2] + 0.24,
    ];
    this.body.launch(dunkOriginB, [0, 0, -5.2], 1.2, true);
    this.sfx?.playRim(0.95);
    if (this.inGym) this.redrawGymScoreboard(performance.now());
    this.emitChange();
  }

  pickupOrReset(): void {
    if (!this.body || !this.services) return;
    const court = this.activeCourt ?? (this.inGym ? GYM_COURT : this.outdoorCourt);
    this.charging = false;
    this.charge01 = 0;
    if (this.arcMesh) this.arcMesh.isVisible = false;
    this.body.resetTo([court.centerB[0], court.centerB[1], court.floorZ + BALL_RADIUS]);
    this.body.held = true;
    this.pickupCooldownSec = 0;
    this.emitChange();
  }

  // ---------------- Internals ----------------

  private enterGymMode(): void {
    this.teardownGymVisuals();
    if (!this.services) return;
    this.inGym = true;
    this.activeCourt = GYM_COURT;
    if (this.outdoorRig) {
      this.outdoorRig.root.setEnabled(false);
      this.outdoorRig.shadowDisc.setEnabled(false);
    }

    const scope = createScope("free/basketball/gym");
    this.gymScope = scope;
    const rig = createBallRig(this.services.scene, "GYM");
    this.gymRig = rig;
    scope.own(rig);

    if (this.body) {
      // Place ball conveniently at gym mid-south court so player immediately sees it on entry
      this.body.resetTo([425.0, 256.5, GYM_COURT.floorZ + BALL_RADIUS]);
      this.syncRigToBody(rig, this.body, GYM_COURT.floorZ, 0);
    }

    this.redrawGymScoreboard(performance.now());
    this.emitChange();
  }

  private teardownGymVisuals(): void {
    this.scoreboardOverlay?.dispose();
    this.scoreboardOverlay = null;
    this.gymScope?.dispose();
    this.gymScope = null;
    this.gymRig = null;
  }

  private handleScore(ev: ShotScoreEvent): void {
    const nowMs = performance.now();
    this.score += ev.points;
    this.makes += 1;
    this.streak += 1;
    if (this.streak > this.bestStreak) this.bestStreak = this.streak;
    this.lastShotLabel = formatShotLabel(ev.kind, ev.points);
    this.lastShotAtMs = nowMs;
    this.persistStats();

    this.sfx?.playScore(ev.kind, ev.points);
    this.services?.hud.showStatusToast(
      this.lastShotLabel,
      `总分 ${this.score} · 连中 ${this.streak}`,
      this.inGym ? "二楼体育馆北夹层计分牌已同步更新" : "走近拾球或按 B 再次投篮",
    );
    if (this.inGym) {
      this.redrawGymScoreboard(nowMs);
    }
    this.emitChange();
  }

  private persistStats(): void {
    this.services?.memory.set<PersistedBasketballStats>(STATS_MEMORY_KEY, {
      score: this.score,
      makes: this.makes,
      attempts: this.attempts,
      bestStreak: this.bestStreak,
    });
  }

  private selectTargetHoop(playerB: Vec3Tuple, yawBabylon: number, court: CourtDef): HoopDef {
    // Player forward in Blender XY from Babylon yaw: bab=(sin(yaw), cos(yaw)) -> blender=(-sin(yaw), -cos(yaw))
    const fwdX = -Math.sin(yawBabylon);
    const fwdY = -Math.cos(yawBabylon);
    let best = court.hoops[0];
    let bestScore = -Infinity;
    for (const h of court.hoops) {
      const dx = h.rimCenterB[0] - playerB[0];
      const dy = h.rimCenterB[1] - playerB[1];
      const dist = Math.max(0.5, Math.hypot(dx, dy));
      const align = (dx * fwdX + dy * fwdY) / dist;
      const metric = align * 2.2 - dist * 0.08;
      if (metric > bestScore) {
        bestScore = metric;
        best = h;
      }
    }
    return best;
  }

  private computeShooterHandB(playerB: Vec3Tuple, yawBabylon: number, nowMs: number): Vec3Tuple {
    const fwdX = -Math.sin(yawBabylon);
    const fwdY = -Math.cos(yawBabylon);
    const rightX = -Math.cos(yawBabylon);
    const rightY = Math.sin(yawBabylon);
    const bob = this.charging ? 0.12 : Math.sin(nowMs * 0.008) * 0.055;
    const zLift = this.charging ? 1.32 : 1.04 + bob;
    return [
      playerB[0] + fwdX * 0.68 + rightX * 0.30,
      playerB[1] + fwdY * 0.68 + rightY * 0.30,
      playerB[2] + zLift,
    ];
  }

  private syncRigToBody(rig: VisualBallRig, body: BasketballBody, floorZ: number, dt: number): void {
    const bab = blenderToBabylon(body.posB);
    rig.root.position.copyFrom(bab);
    if (body.spinSpeed > 0.05 && dt > 0 && rig.spinNode.rotationQuaternion) {
      const axisBab = new Vector3(-body.spinAxis[0], body.spinAxis[2], -body.spinAxis[1]);
      if (axisBab.lengthSquared() > 1e-4) {
        axisBab.normalize();
        const dq = Quaternion.RotationAxis(axisBab, body.spinSpeed * dt);
        rig.spinNode.rotationQuaternion = dq.multiply(rig.spinNode.rotationQuaternion);
      }
    }

    const heightAbove = Math.max(0, body.posB[2] - floorZ - BALL_RADIUS);
    const s = Math.max(0.42, 1.0 - heightAbove * 0.14);
    rig.shadowDisc.position.copyFrom(blenderToBabylon([body.posB[0], body.posB[1], floorZ + 0.012]));
    rig.shadowDisc.scaling.set(s, s, s);
  }

  private clearArcInstances(): void {
    this.arcMatrixBuf.fill(0);
    this.arcColorBuf.fill(0);
  }

  private updateArcPreview(originB: Vec3Tuple, hoop: HoopDef, floorZ: number): void {
    if (!this.arcMesh) return;
    const velB = computeChargedVelocity(originB, hoop, this.charge01);
    const rawPts = sampleArcPointsB(originB, velB, floorZ, ARC_STEPS + 2, 0.048);
    // Skip first 2 points right next to the camera so dots never loom huge in foreground
    const pts = rawPts.slice(2);
    const inSweet = Math.abs(this.charge01 - SWEET_SPOT_CHARGE) <= 0.07;

    this.clearArcInstances();
    for (let i = 0; i < pts.length && i < ARC_STEPS; i++) {
      const pBab = blenderToBabylon(pts[i]);
      const frac = i / Math.max(1, pts.length - 1);
      const scale = 0.95 - frac * 0.35;
      const mOff = i * 16;
      this.arcMatrixBuf[mOff + 0] = scale;
      this.arcMatrixBuf[mOff + 5] = scale;
      this.arcMatrixBuf[mOff + 10] = scale;
      this.arcMatrixBuf[mOff + 12] = pBab.x;
      this.arcMatrixBuf[mOff + 13] = pBab.y;
      this.arcMatrixBuf[mOff + 14] = pBab.z;
      this.arcMatrixBuf[mOff + 15] = 1;

      const cOff = i * 4;
      if (inSweet) {
        this.arcColorBuf[cOff + 0] = 0.24;
        this.arcColorBuf[cOff + 1] = 0.92;
        this.arcColorBuf[cOff + 2] = 0.56;
      } else {
        this.arcColorBuf[cOff + 0] = 1.0;
        this.arcColorBuf[cOff + 1] = 0.72 - frac * 0.25;
        this.arcColorBuf[cOff + 2] = 0.24;
      }
      this.arcColorBuf[cOff + 3] = 1.0 - frac * 0.45;
    }
    this.arcMesh.isVisible = true;
    this.arcMesh.thinInstanceBufferUpdated("matrix");
    this.arcMesh.thinInstanceBufferUpdated("color");
  }

  private redrawGymScoreboard(nowMs: number): void {
    if (!this.services || !this.inGym) return;
    this.lastScoreboardDrawMs = nowMs;
    const elapsed = nowMs - this.lastShotAtMs;
    const flash = elapsed < 2600 ? Math.max(0, 1 - elapsed / 2600) : 0;

    this.scoreboardOverlay = this.services.screenBus.upsertOverlay(
      GYM_SCOREBOARD_OVERLAY_ID,
      {
        centerB: [433.6, 271.71, 7.95],
        widthM: 3.4,
        heightM: 1.45,
        facing: "-Y",
        texWidth: 512,
        texHeight: 256,
      },
      (ctx, w, h) => {
        drawGymScoreboard(ctx, w, h, {
          score: this.score,
          makes: this.makes,
          attempts: this.attempts,
          streak: this.streak,
          bestStreak: this.bestStreak,
          lastShotLabel: this.lastShotLabel,
          lastShotFlash: flash,
          nowMs,
        });
      },
    );
    this.scoreboardUpdates++;
  }

  private emitChange(): void {
    this.cachedUiState = null;
    for (const fn of this.listeners) {
      try {
        fn();
      } catch {
        // ignore
      }
    }
  }

  private getDebugApi(): Record<string, unknown> {
    return {
      getState: () => ({
        ...this.getUiState(),
        ballPosB: this.body ? [...this.body.posB] : null,
        targetHoopId: this.targetHoop?.id ?? null,
        scoreboardUpdates: this.scoreboardUpdates,
      }),
      pickupOrReset: () => this.pickupOrReset(),
      beginCharge: () => this.beginCharge(),
      shootOptimal: () => {
        this.pickupOrReset();
        if (this.activeCourt && this.services) {
          this.targetHoop = this.selectTargetHoop(
            this.services.controller.getPlayerBlenderPos(),
            this.services.controller.getYaw(),
            this.activeCourt,
          );
        }
        this.releaseShot(SWEET_SPOT_CHARGE);
      },
      dunk: () => {
        this.pickupOrReset();
        this.executeDunk();
      },
      solveOptimalForCurrent: () => {
        if (!this.activeCourt || !this.services) return null;
        const p = this.services.controller.getPlayerBlenderPos();
        const h = this.selectTargetHoop(p, this.services.controller.getYaw(), this.activeCourt);
        return solveOptimalShot(this.computeShooterHandB(p, this.services.controller.getYaw(), performance.now()), h);
      },
    };
  }
}
