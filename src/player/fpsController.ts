import {
  Mesh,
  MeshBuilder,
  Ray,
  Scene,
  UniversalCamera,
  Vector3,
  type AbstractMesh,
} from "@babylonjs/core";
import {
  babylonToBlender,
  blenderToBabylon,
  blenderYawDegToBabylonYaw,
  clampPitch,
  directionFromYawPitch,
  normalizeAngle,
  yawPitchFromDirection,
  type Vec3Tuple,
} from "../world/coords";
import type { PlayableBounds } from "../world/layout";
import { StudentAvatar } from "./avatar";

export type ControlMode = "fps" | "free";
export type CameraPerspective = "first" | "third";
export type MoveAction = "forward" | "back" | "left" | "right" | "jump" | "sprint" | "down";

export interface FpsControllerOptions {
  eyeHeight: number;
  bounds: PlayableBounds;
  initialFeet: Vector3;
  initialYaw: number;
  initialPitch: number;
  onFlightChange?: (flying: boolean) => void;
  onPerspectiveChange?: (perspective: CameraPerspective) => void;
}

export interface CollisionStepResult {
  finalBabylon: Vec3Tuple;
  requestedDistance: number;
  actualDistance: number;
  blocked: boolean;
}

/** Read-only diagnostic snapshot (Blender meters) used by walk-verification suites. */
export interface PlayerDebugState {
  feetBlender: Vec3Tuple;
  feetBabylon: Vec3Tuple;
  velocityY: number;
  grounded: boolean;
  flying: boolean;
  mode: ControlMode;
  perspective: CameraPerspective;
  probeMeshCount: number;
  stepDownSnapCount: number;
  lastStepDownM: number;
  lastGroundedMesh: string | null;
  blocked: boolean;
  blockedDirBlender: [number, number];
}

/** Raw downward ground-probe result with the hit mesh name (no zero fallback). */
export interface GroundProbeDebugResult {
  x: number;
  y: number;
  fromZ: number;
  hit: boolean;
  hitZBlender: number | null;
  mesh: string | null;
}

interface LooseDebugApi {
  extensions?: Record<string, unknown>;
  probeGroundRaw?: unknown;
  getPlayerState?: unknown;
  setHeadingBlenderDeg?: unknown;
}

interface ProbeItem {
  mesh: AbstractMesh;
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
  minZ: number;
  maxZ: number;
}

const PLAYER_RADIUS = 0.36;
const PLAYER_HALF_HEIGHT = 0.86;
const GRAVITY = 17.0;
const JUMP_SPEED = 5.9;
const WALK_SPEED = 5.6;
const SPRINT_SPEED = 9.5;
const FREE_SPEED = 11.0;
const FREE_SPRINT_SPEED = 26.0;
const FLY_SPEED = 12.0;
const FLY_SPRINT_SPEED = 25.0;
const FLY_VERT_SPEED = 7.8;
const FLY_VERT_SPRINT_SPEED = 14.5;
const DOUBLE_TAP_SPACE_MS = 320;
const THIRD_DEFAULT_DIST = 4.2;
const THIRD_MIN_DIST = 2.2;
const THIRD_MAX_DIST = 9.0;
const THIRD_PIVOT_HEIGHT = 1.48;
const STEP_HEIGHT = 0.42;
const MOUSE_SENS = 0.0022;
const GROUND_PROBE_HEIGHT = 0.65;
const GROUND_PROBE_LENGTH = 3.4;
const BOUNDS_INSET = 0.05;
/** Contract §1.1(5): horizontal displacement is advanced in sub-steps <= 0.140 m. */
const MAX_HORIZONTAL_SUBSTEP = 0.14;
/** Contract §1.1(5): grounded walking may snap down to an adjacent tread <= 0.240 m. */
const STEP_DOWN_MAX = 0.24;

/**
 * Ground-probe meshes eligible for the adjacent-tread step-down snap.
 * Matches both raw GLB names (GROUND_B4_TEACHING_STAIR_W / _STEPS) and the baked
 * probe proxies created by loadCampus.ts (COLLISION_PROXY_GROUND_*), while excluding
 * ordinary walkable surfaces such as halls, ramps, decks, plazas, pavilions and campus ground.
 */
const STAIR_SURFACE_RE = /(?:^|_)(?:STAIR|STAIRS|STEPS)(?:_|\b)/i;
const INTERIOR_STAIRWELL_RE = /(?:^|_)STAIR(?:_|$)/i;
const EXTERIOR_STEPS_RE = /(?:^|_)(?:STEPS|STAIRS)(?:_|$)/i;
const ADJACENT_LANDING_RE = /(?:^|_)(?:HALL|DECK|LANDING|TERRACE|RAMP)(?:_|$)/i;
const STAIR_BUILDING_KEYS = (
  [
    "B1_NORTH_LONG",
    "B2_TEACHING",
    "B3_TEACHING",
    "B4_TEACHING",
    "B5_TEACHING",
    "B6_SOUTH_MAIN",
    "ROSTRUM",
    "E_HALL",
    "NW",
  ] as const
);
const STAIR_BUILDING_RES: Array<[string, RegExp]> = STAIR_BUILDING_KEYS.map((key) => [
  key,
  new RegExp(`(?:^|_)${key}(?:_|$)`),
]);

/** Strip baked proxy prefix and glTF multi-material primitive suffix to get canonical mesh name. */
function canonicalProbeName(meshName: string | null): string | null {
  if (typeof meshName !== "string" || meshName.length === 0) return null;
  let upper = meshName.toUpperCase();
  if (upper.startsWith("COLLISION_PROXY_")) {
    upper = upper.slice("COLLISION_PROXY_".length);
  }
  return upper.replace(/_PRIMITIVE\d+$/, "");
}

/** True only when the probe mesh name is a stair/steps walkable surface. */
export function isStairStepSurface(meshName: string | null): boolean {
  const norm = canonicalProbeName(meshName);
  return norm !== null && STAIR_SURFACE_RE.test(norm);
}

/** Building/structure owner tag of a stair mesh (e.g. B4_TEACHING, ROSTRUM, NW), if any. */
export function stairBuildingKey(meshName: string | null): string | null {
  const norm = canonicalProbeName(meshName);
  if (!norm) return null;
  for (const [key, re] of STAIR_BUILDING_RES) {
    if (re.test(norm)) return key;
  }
  return null;
}

function isInteriorStairwellSurface(norm: string): boolean {
  return INTERIOR_STAIRWELL_RE.test(norm);
}

function isExteriorStepsSurface(norm: string): boolean {
  return EXTERIOR_STEPS_RE.test(norm);
}

function isSameBuildingLanding(norm: string, owner: string): boolean {
  if (isStairStepSurface(norm)) return false;
  return stairBuildingKey(norm) === owner && ADJACENT_LANDING_RE.test(norm);
}

function isLegalExteriorStepsGroundBase(stepsNorm: string, groundNorm: string): boolean {
  const owner = stairBuildingKey(stepsNorm);
  if (owner === "ROSTRUM" || owner === "NW") {
    return groundNorm === "GROUND_SPORTS_FIELD";
  }
  if (
    owner === "B2_TEACHING" ||
    owner === "B3_TEACHING" ||
    owner === "B4_TEACHING" ||
    owner === "B5_TEACHING" ||
    owner === "E_HALL"
  ) {
    return groundNorm === "GROUND_CAMPUS";
  }
  return false;
}

/**
 * Contract §1.1(5): grounded step-down snap is strictly limited to:
 * 1) consecutive treads on the same stair/steps mesh (`p === n`),
 * 2) an interior stairwell (`*_STAIR_*`) and an adjacent landing (`HALL/DECK/TERRACE/LANDING/RAMP`)
 *    owned by the EXACT SAME building (never `GROUND_CAMPUS`, never another building, never another well),
 * 3) exterior entry steps (`*_STEPS` / `ROSTRUM_STAIRS`) and either their same-building landing
 *    or their exact adjoining ground datum (`GROUND_CAMPUS` for teaching/E_HALL steps;
 *    `GROUND_SPORTS_FIELD` for rostrum/NW steps).
 * Unknown/unowned surfaces, ordinary street curbs, raised plinths, and cross-structure transitions
 * always return false and fall back to normal gravity / free fall.
 */
export function canStepDownSnap(prevMesh: string | null, nextMesh: string | null): boolean {
  const p = canonicalProbeName(prevMesh);
  const n = canonicalProbeName(nextMesh);
  if (!p || !n) return false;

  const pInt = isInteriorStairwellSurface(p);
  const nInt = isInteriorStairwellSurface(n);
  const pExt = isExteriorStepsSurface(p);
  const nExt = isExteriorStepsSurface(n);
  if (!pInt && !nInt && !pExt && !nExt) return false;

  // 1) Same stair/steps mesh (tread-to-tread on the same stairwell or flight).
  if (p === n) return true;

  // 2) Two distinct stair/steps meshes never snap across each other (blocks STAIR_W <-> STAIR_E,
  //    cross-building stairs, and stairwell <-> exterior steps).
  if ((pInt || pExt) && (nInt || nExt)) return false;

  // 3) Interior stairwell <-> adjacent same-building landing ONLY (never GROUND_CAMPUS).
  if (pInt || nInt) {
    const stairNorm = pInt ? p : n;
    const otherNorm = pInt ? n : p;
    const owner = stairBuildingKey(stairNorm);
    return owner !== null && isSameBuildingLanding(otherNorm, owner);
  }

  // 4) Exterior entry steps <-> same-building landing OR its exact legal ground base.
  const stepsNorm = pExt ? p : n;
  const otherNorm = pExt ? n : p;
  const owner = stairBuildingKey(stepsNorm);
  if (owner !== null && isSameBuildingLanding(otherNorm, owner)) return true;
  return isLegalExteriorStepsGroundBase(stepsNorm, otherNorm);
}

function actionFromEvent(e: KeyboardEvent): MoveAction | null {
  switch (e.code) {
    case "KeyW":
    case "ArrowUp":
      return "forward";
    case "KeyS":
    case "ArrowDown":
      return "back";
    case "KeyA":
    case "ArrowLeft":
      return "left";
    case "KeyD":
    case "ArrowRight":
      return "right";
    case "Space":
      return "jump";
    case "ShiftLeft":
    case "ShiftRight":
      return "sprint";
    case "KeyC":
    case "ControlLeft":
      return "down";
    default:
      break;
  }
  const key = (e.key || "").toLowerCase();
  if (key === "w" || key === "arrowup") return "forward";
  if (key === "s" || key === "arrowdown") return "back";
  if (key === "a" || key === "arrowleft") return "left";
  if (key === "d" || key === "arrowright") return "right";
  if (key === " " || key === "spacebar") return "jump";
  if (key === "shift") return "sprint";
  if (key === "c") return "down";
  return null;
}

function isFormTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

export class FpsController {
  readonly camera: UniversalCamera;
  private readonly scene: Scene;
  private readonly canvas: HTMLCanvasElement;
  private readonly options: FpsControllerOptions;
  private readonly proxy: Mesh;
  private readonly avatar: StudentAvatar;

  private mode: ControlMode = "fps";
  private perspective: CameraPerspective = "first";
  private avatarPreviewInFree = false;
  private avatarPreviewSpeed = 0;
  private flying = false;
  private maxFlightHeight = 72.0;
  private thirdDist = THIRD_DEFAULT_DIST;
  private thirdBlend = 0;
  private avatarFacingYaw: number;
  private lastSpaceTapAt = -1;
  private feet: Vector3;
  private yaw: number;
  private pitch: number;
  private velocityY = 0;
  private grounded = false;
  private paused = true;
  private keys = new Set<MoveAction>();
  private virtualForward = 0;
  private virtualRight = 0;
  private virtualSprint = false;
  private speedMultiplier = 1.0;
  private jumpRequestedAt = -1;
  private dragging = false;
  private lastDragX = 0;
  private lastDragY = 0;
  private activeEyeHeight: number;
  private eyeHeightFrom: number;
  private eyeHeightTarget: number;
  private eyeHeightElapsed = 0;
  private eyeHeightDuration = 0;
  private glideActive = false;
  private glidePosActive = false;
  private glideRotActive = false;
  private glideIsFree = false;
  private glideElapsed = 0;
  private glideDuration = 0;
  private glideFromCamPos = new Vector3();
  private glideFromYaw = 0;
  private glideFromPitch = 0;
  private glideArcHeight = 0;
  private glideLookAccumPx = 0;
  private freeTargetPos = new Vector3();
  private rideFeelActive = false;
  private prevYaw: number;
  private filteredYawRate = 0;
  private cameraRoll = 0;
  private cadencePhase = 0;
  private rideBobX = 0;
  private rideBobY = 0;
  private probeItems: ProbeItem[] = [];
  private probeRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, -1, 0), GROUND_PROBE_LENGTH);
  private camRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, 0, -1), THIRD_MAX_DIST);
  private escapeRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, 0, 1), 1.0);
  private blockedMoveDirX = 0;
  private blockedMoveDirZ = 0;
  private stepDownSnapCount = 0;
  private lastStepDownSnap = 0;
  private lastGroundedMeshName: string | null = null;
  private debugHooksInstalled = false;

  constructor(
    scene: Scene,
    camera: UniversalCamera,
    canvas: HTMLCanvasElement,
    options: FpsControllerOptions,
  ) {
    this.scene = scene;
    this.camera = camera;
    this.canvas = canvas;
    this.options = options;
    this.feet = options.initialFeet.clone();
    this.yaw = options.initialYaw;
    this.prevYaw = options.initialYaw;
    this.avatarFacingYaw = options.initialYaw;
    this.pitch = clampPitch(options.initialPitch);
    this.activeEyeHeight = options.eyeHeight;
    this.eyeHeightFrom = options.eyeHeight;
    this.eyeHeightTarget = options.eyeHeight;
    this.avatar = new StudentAvatar(scene);

    this.proxy = MeshBuilder.CreateBox("FPS_PLAYER_COLLIDER", { size: 0.02 }, scene);
    this.proxy.isVisible = false;
    this.proxy.isPickable = false;
    this.proxy.checkCollisions = true;
    this.proxy.collisionGroup = 1;
    this.proxy.collisionMask = 1;
    this.proxy.ellipsoid = new Vector3(PLAYER_RADIUS, PLAYER_HALF_HEIGHT, PLAYER_RADIUS);
    this.proxy.ellipsoidOffset = Vector3.Zero();
    this.proxy.rotationQuaternion = null;

    this.syncProxy();
    this.applyFpsCamera();
    this.bindInputs();
  }

  get eyeHeight(): number {
    return this.options.eyeHeight;
  }

  getMode(): ControlMode {
    return this.mode;
  }

  getPerspective(): CameraPerspective {
    return this.perspective;
  }

  setPerspective(p: CameraPerspective): CameraPerspective {
    if (this.perspective === p) return p;
    this.perspective = p;
    if (p === "first") {
      this.avatarPreviewInFree = false;
      this.avatarPreviewSpeed = 0;
    }
    this.syncAvatarVisibility();
    if (this.mode === "fps") {
      this.applyFpsCamera();
    }
    this.options.onPerspectiveChange?.(p);
    return p;
  }

  togglePerspective(): CameraPerspective {
    return this.setPerspective(this.perspective === "first" ? "third" : "first");
  }

  isFlying(): boolean {
    return this.flying;
  }

  setMaxFlightHeight(maxH: number): void {
    this.maxFlightHeight = Math.max(2.0, maxH);
  }

  setFlying(next: boolean, boostLift = true): boolean {
    if (this.mode !== "fps" && next) {
      this.mode = "fps";
    }
    if (this.flying === next) return next;
    this.flying = next;
    this.velocityY = 0;
    this.jumpRequestedAt = -1;
    this.blockedMoveDirX = 0;
    this.blockedMoveDirZ = 0;
    if (next) {
      this.grounded = false;
      this.lastGroundedMeshName = null;
      if (boostLift) {
        const g = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
        if (this.feet.y <= g + 0.15) {
          this.feet.y = Math.min(this.maxFlightHeight, this.feet.y + this.clearLift(this.feet.x, this.feet.y, this.feet.z, .65));
        }
      }
      this.syncProxy();
      this.applyFpsCamera();
    }
    this.options.onFlightChange?.(next);
    return next;
  }

  toggleFlying(): boolean {
    return this.setFlying(!this.flying, true);
  }

  /**
   * Controlled inspection toggle allowing the third-person StudentAvatar to remain visible
   * at `this.feet` while a free camera orbits for close-up inspection. Automatically resets
   * when disabled, switched back to first-person, teleported, or moved by normal input.
   */
  setAvatarPreview(visible: boolean, walkSpeed?: number, walkPhase?: number): boolean {
    const enable = Boolean(visible);
    this.avatarPreviewInFree = enable;
    this.avatarPreviewSpeed =
      enable && typeof walkSpeed === "number" && Number.isFinite(walkSpeed)
        ? Math.max(0, walkSpeed)
        : 0;
    this.syncAvatarVisibility();
    if (enable && this.perspective === "third") {
      const ground = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
      const sprinting = this.avatarPreviewSpeed > 7.0;
      const freq = sprinting ? 11.4 : 8.2;
      if (typeof walkPhase === "number" && Number.isFinite(walkPhase) && walkPhase > 0 && this.avatarPreviewSpeed > 0.25) {
        const targetDt = 0.025;
        const steps = Math.min(32, Math.max(1, Math.round(walkPhase / (freq * targetDt))));
        for (let i = 0; i < steps; i++) {
          this.avatar.update(targetDt, this.feet.x, this.feet.y, this.feet.z, ground, {
            speed: this.avatarPreviewSpeed,
            grounded: true,
            flying: false,
            sprinting,
            facingYaw: this.avatarFacingYaw,
          });
        }
      } else {
        this.avatar.update(0.016, this.feet.x, this.feet.y, this.feet.z, ground, {
          speed: this.avatarPreviewSpeed,
          grounded: true,
          flying: false,
          sprinting,
          facingYaw: this.avatarFacingYaw,
        });
      }
    }
    return this.avatarPreviewInFree;
  }

  private syncAvatarVisibility(): void {
    const showInFree = this.avatarPreviewInFree && this.mode === "free";
    this.avatar.setVisible(this.perspective === "third" && (this.mode === "fps" || showInFree));
  }

  getYaw(): number {
    return this.yaw;
  }

  getPitch(): number {
    return this.pitch;
  }

  isGrounded(): boolean {
    return this.grounded;
  }

  isPaused(): boolean {
    return this.paused;
  }

  isPointerLocked(): boolean {
    return document.pointerLockElement === this.canvas;
  }

  setPaused(paused: boolean): void {
    this.paused = paused;
    if (paused) {
      this.keys.clear();
      this.virtualForward = 0;
      this.virtualRight = 0;
      this.virtualSprint = false;
      this.jumpRequestedAt = -1;
      this.dragging = false;
    }
  }

  /** Virtual thumbstick input for coarse-pointer touch controls (-1..1). */
  setVirtualMove(forward: number, right: number): void {
    this.virtualForward = Math.max(-1, Math.min(1, Number.isFinite(forward) ? forward : 0));
    this.virtualRight = Math.max(-1, Math.min(1, Number.isFinite(right) ? right : 0));
  }

  setVirtualSprint(active: boolean): void {
    this.virtualSprint = Boolean(active);
  }

  /** Temporary movement speed multiplier (e.g. campus bicycle riding = 1.85x; default 1.0). */
  setSpeedMultiplier(mult: number): void {
    this.speedMultiplier = Math.max(0.4, Math.min(2.4, Number.isFinite(mult) ? mult : 1.0));
  }

  getSpeedMultiplier(): number {
    return this.speedMultiplier;
  }

  /** Relative look delta in CSS pixels (shared sensitivity with mouse drag). */
  applyLookDelta(dx: number, dy: number): void {
    if (this.paused) return;
    this.applyLook(dx, dy);
  }

  triggerJump(): void {
    if (this.paused) return;
    if (!this.flying) {
      this.jumpRequestedAt = performance.now();
    }
  }

  setBounds(bounds: PlayableBounds): void {
    this.options.bounds = bounds;
  }

  requestPointerLock(): void {
    if (this.isPointerLocked()) return;
    try {
      const maybePromise = this.canvas.requestPointerLock() as unknown;
      if (maybePromise && typeof (maybePromise as Promise<void>).catch === "function") {
        (maybePromise as Promise<void>).catch(() => {
          /* pointer lock unavailable: drag fallback stays active */
        });
      }
    } catch {
      /* pointer lock unavailable: drag fallback stays active */
    }
  }

  exitPointerLock(): void {
    if (document.pointerLockElement === this.canvas) {
      document.exitPointerLock?.();
    }
  }

  setProbeMeshes(meshes: AbstractMesh[]): void {
    const items: ProbeItem[] = [];
    for (const mesh of meshes) {
      if (!mesh || mesh.isDisposed()) continue;
      if (!mesh.getTotalVertices || mesh.getTotalVertices() === 0) continue;
      mesh.computeWorldMatrix(true);
      const bb = mesh.getBoundingInfo().boundingBox;
      items.push({
        mesh,
        minX: Math.min(bb.minimumWorld.x, bb.maximumWorld.x) - 0.02,
        maxX: Math.max(bb.minimumWorld.x, bb.maximumWorld.x) + 0.02,
        minY: Math.min(bb.minimumWorld.y, bb.maximumWorld.y),
        maxY: Math.max(bb.minimumWorld.y, bb.maximumWorld.y),
        minZ: Math.min(bb.minimumWorld.z, bb.maximumWorld.z) - 0.02,
        maxZ: Math.max(bb.minimumWorld.z, bb.maximumWorld.z) + 0.02,
      });
    }
    this.probeItems = items;
    // Babylon otherwise visits every decorative mesh for each collision retry.
    this.proxy.surroundingMeshes = meshes.filter(m => (m.collisionGroup & 1) !== 0 && m !== this.proxy);
    // Probe swap (interior enter/exit) invalidates the previous surface identity.
    this.lastGroundedMeshName = null;
  }

  getFeetBabylon(): Vector3 {
    if (this.mode === "free") {
      return (this.glideActive && this.glideIsFree ? this.freeTargetPos : this.camera.position).clone();
    }
    return this.feet.clone();
  }

  getPlayerBlenderPos(): Vec3Tuple {
    if (this.mode === "free") {
      return babylonToBlender(this.glideActive && this.glideIsFree ? this.freeTargetPos : this.camera.position);
    }
    return babylonToBlender(this.feet);
  }

  getCameraBlenderPos(): Vec3Tuple {
    return babylonToBlender(this.camera.position);
  }

  setRideFeel(active: boolean): void {
    this.rideFeelActive = Boolean(active);
    if (!this.rideFeelActive) {
      this.filteredYawRate = 0;
    }
  }

  cancelGlide(): void {
    const hadFreeGlide = this.glideActive && this.glideIsFree;
    this.glideActive = false;
    this.glidePosActive = false;
    this.glideRotActive = false;
    this.glideIsFree = false;
    this.glideElapsed = 0;
    this.glideDuration = 0;
    this.glideArcHeight = 0;
    this.glideLookAccumPx = 0;
    this.activeEyeHeight = this.options.eyeHeight;
    this.eyeHeightFrom = this.options.eyeHeight;
    this.eyeHeightTarget = this.options.eyeHeight;
    this.eyeHeightElapsed = 0;
    this.eyeHeightDuration = 0;
    this.cameraRoll = 0;
    this.filteredYawRate = 0;
    this.rideBobX = 0;
    this.rideBobY = 0;
    this.prevYaw = this.yaw;
    if (hadFreeGlide) {
      this.camera.position.copyFrom(this.freeTargetPos);
      this.applyCameraRotation();
    } else if (this.mode === "fps") {
      this.applyFpsCamera();
    }
  }

  private resetGlideAndRideState(): void {
    this.glideActive = false;
    this.glidePosActive = false;
    this.glideRotActive = false;
    this.glideIsFree = false;
    this.glideElapsed = 0;
    this.glideDuration = 0;
    this.glideArcHeight = 0;
    this.glideLookAccumPx = 0;
    this.activeEyeHeight = this.options.eyeHeight;
    this.eyeHeightFrom = this.options.eyeHeight;
    this.eyeHeightTarget = this.options.eyeHeight;
    this.eyeHeightElapsed = 0;
    this.eyeHeightDuration = 0;
    this.cameraRoll = 0;
    this.filteredYawRate = 0;
    this.rideBobX = 0;
    this.rideBobY = 0;
    this.prevYaw = this.yaw;
  }

  private prefersReducedMotion(): boolean {
    return (
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  private easeOutCubic(t: number): number {
    const u = 1 - this.clampValue(t, 0, 1);
    return 1 - u * u * u;
  }

  private getVisualGlidePose(): { t: number; eased: number; yaw: number; pitch: number } {
    if (!this.glideActive || this.glideDuration <= 1e-6) {
      return { t: 1, eased: 1, yaw: this.yaw, pitch: this.pitch };
    }
    const t = this.clampValue(this.glideElapsed / this.glideDuration, 0, 1);
    const eased = this.easeOutCubic(t);
    const yaw = this.glideRotActive
      ? normalizeAngle(this.glideFromYaw + normalizeAngle(this.yaw - this.glideFromYaw) * eased)
      : this.yaw;
    const pitch = this.glideRotActive
      ? this.glideFromPitch + (this.pitch - this.glideFromPitch) * eased
      : this.pitch;
    return { t, eased, yaw, pitch };
  }

  private advanceGlide(dt: number): void {
    if (this.eyeHeightDuration > 0) {
      this.eyeHeightElapsed = Math.min(this.eyeHeightDuration, this.eyeHeightElapsed + dt);
      const t = this.eyeHeightElapsed / this.eyeHeightDuration;
      const eased = this.easeOutCubic(t);
      this.activeEyeHeight = this.eyeHeightFrom + (this.eyeHeightTarget - this.eyeHeightFrom) * eased;
      if (this.eyeHeightElapsed >= this.eyeHeightDuration) {
        this.activeEyeHeight = this.eyeHeightTarget;
        this.eyeHeightDuration = 0;
      }
    }
    if (!this.glideActive) return;
    this.glideElapsed += dt;
    if (this.glideElapsed >= this.glideDuration) {
      this.glideActive = false;
      this.glidePosActive = false;
      this.glideRotActive = false;
      this.glideElapsed = this.glideDuration;
      if (this.glideIsFree) {
        this.glideIsFree = false;
        this.camera.position.copyFrom(this.freeTargetPos);
      }
    }
  }

  private hasActiveMoveInput(): boolean {
    if (
      this.keys.has("forward") ||
      this.keys.has("back") ||
      this.keys.has("left") ||
      this.keys.has("right") ||
      this.keys.has("jump")
    ) {
      return true;
    }
    return Math.abs(this.virtualForward) + Math.abs(this.virtualRight) > 0.05;
  }

  private interruptGlideOnMove(): void {
    if (this.glidePosActive) {
      if (this.glideIsFree) {
        this.freeTargetPos.copyFrom(this.camera.position);
      }
      this.glidePosActive = false;
      if (!this.glideRotActive) {
        this.glideActive = false;
        this.glideIsFree = false;
      }
    }
    if (Math.abs(this.eyeHeightTarget - this.options.eyeHeight) > 1e-4) {
      this.eyeHeightFrom = this.activeEyeHeight;
      this.eyeHeightTarget = this.options.eyeHeight;
      this.eyeHeightElapsed = 0;
      this.eyeHeightDuration = 0.24;
    }
  }

  private isRideFeelEngaged(): boolean {
    return (
      (this.rideFeelActive || this.speedMultiplier > 1.35) &&
      this.mode === "fps" &&
      this.perspective === "first" &&
      !this.flying &&
      !this.paused
    );
  }

  private updateRideFeel(dt: number, horizSpeed: number): void {
    const safeDt = Math.max(dt, 1e-4);
    const rawYawRate = this.clampValue(normalizeAngle(this.yaw - this.prevYaw) / safeDt, -6, 6);
    this.prevYaw = this.yaw;
    const kYaw = 1 - Math.exp(-safeDt * 10);
    this.filteredYawRate += (rawYawRate - this.filteredYawRate) * kYaw;

    if (this.isRideFeelEngaged() && !this.glidePosActive) {
      const speedNorm = this.clampValue(horizSpeed / 10.0, 0, 1);
      const targetRoll = this.clampValue(-this.filteredYawRate * 0.032 * speedNorm, -0.052, 0.052);
      const kRoll = 1 - Math.exp(-safeDt * 9.5);
      this.cameraRoll += (targetRoll - this.cameraRoll) * kRoll;

      this.cadencePhase = (this.cadencePhase + safeDt * (7.5 + speedNorm * 4.5)) % (Math.PI * 2);
      const targetBobY = Math.sin(this.cadencePhase * 2) * 0.011 * speedNorm;
      const targetBobX = Math.sin(this.cadencePhase) * 0.007 * speedNorm;
      const kBob = 1 - Math.exp(-safeDt * 12);
      this.rideBobY += (targetBobY - this.rideBobY) * kBob;
      this.rideBobX += (targetBobX - this.rideBobX) * kBob;
      return;
    }

    const kReset = 1 - Math.exp(-safeDt * 12);
    this.cameraRoll *= 1 - kReset;
    this.rideBobX *= 1 - kReset;
    this.rideBobY *= 1 - kReset;
    if (Math.abs(this.cameraRoll) < 1e-4) this.cameraRoll = 0;
    if (Math.abs(this.rideBobX) < 1e-4) this.rideBobX = 0;
    if (Math.abs(this.rideBobY) < 1e-4) this.rideBobY = 0;
  }

  /**
   * Commit logical feet/yaw/pitch/proxy on frame 0 while smoothly gliding the visual camera
   * (and optional seated eye height). Interrupts immediately on movement or mouse look.
   */
  glideToFeet(
    feet: Vector3,
    yaw?: number,
    pitch?: number,
    opts?: { durationMs?: number; seatedEyeHeight?: number },
  ): void {
    const fromCamPos = this.camera.position.clone();
    const fromYaw = this.yaw;
    const fromPitch = this.pitch;

    this.teleportFeet(feet, yaw, pitch);

    const targetEye =
      typeof opts?.seatedEyeHeight === "number" && Number.isFinite(opts.seatedEyeHeight)
        ? this.clampValue(opts.seatedEyeHeight, 0.65, 2.2)
        : this.options.eyeHeight;
    this.activeEyeHeight = targetEye;
    this.eyeHeightFrom = targetEye;
    this.eyeHeightTarget = targetEye;
    this.eyeHeightElapsed = 0;
    this.eyeHeightDuration = 0;

    if (this.prefersReducedMotion()) {
      this.applyFpsCamera();
      return;
    }

    const toCamPos = this.computeFpsCameraTarget();
    const dist = Math.hypot(toCamPos.x - fromCamPos.x, toCamPos.z - fromCamPos.z);

    if (dist > 22) {
      const fx = Math.sin(this.yaw);
      const fz = Math.cos(this.yaw);
      this.glideFromCamPos.set(
        toCamPos.x - fx * 2.2,
        Math.max(0.35, toCamPos.y + 0.25),
        toCamPos.z - fz * 2.2,
      );
      this.glideDuration = (opts?.durationMs ?? 260) / 1000;
      this.glideArcHeight = 0;
    } else {
      this.glideFromCamPos.copyFrom(fromCamPos);
      const defaultMs = this.clampValue(260 + dist * 22, 280, 500);
      this.glideDuration = (opts?.durationMs ?? defaultMs) / 1000;
      this.glideArcHeight =
        this.perspective === "first" && (dist > 0.12 || Math.abs(toCamPos.y - fromCamPos.y) > 0.05)
          ? 0.045
          : 0;
    }

    if (this.glideDuration <= 0.001) {
      this.applyFpsCamera();
      return;
    }

    this.glideFromYaw = fromYaw;
    this.glideFromPitch = fromPitch;
    this.glideElapsed = 0;
    this.glideActive = true;
    this.glidePosActive = true;
    this.glideRotActive = true;
    this.glideIsFree = false;
    this.glideLookAccumPx = 0;
    this.applyFpsCamera();
  }

  /** Smoothly glide the free camera to a target viewpoint while committing logical pose on frame 0. */
  glideFreeCamera(position: Vector3, yaw: number, pitch: number, durationMs?: number): void {
    const fromCamPos = this.camera.position.clone();
    const fromYaw = this.yaw;
    const fromPitch = this.pitch;

    this.setFreeCamera(position, yaw, pitch);
    if (this.prefersReducedMotion()) return;

    this.freeTargetPos.copyFrom(position);
    const dist = Math.hypot(position.x - fromCamPos.x, position.z - fromCamPos.z);
    if (dist > 22) {
      const fx = Math.sin(this.yaw);
      const fz = Math.cos(this.yaw);
      this.glideFromCamPos.set(
        position.x - fx * 2.2,
        Math.max(0.35, position.y + 0.25),
        position.z - fz * 2.2,
      );
      this.glideDuration = (durationMs ?? 260) / 1000;
    } else {
      this.glideFromCamPos.copyFrom(fromCamPos);
      const defaultMs = this.clampValue(260 + dist * 22, 280, 500);
      this.glideDuration = (durationMs ?? defaultMs) / 1000;
    }

    if (this.glideDuration <= 0.001) return;

    this.glideFromYaw = fromYaw;
    this.glideFromPitch = fromPitch;
    this.glideElapsed = 0;
    this.glideActive = true;
    this.glidePosActive = true;
    this.glideRotActive = true;
    this.glideIsFree = true;
    this.glideArcHeight = 0;
    this.glideLookAccumPx = 0;
    this.applyFreeCameraPose();
  }

  setFreeCamera(position: Vector3, yaw: number, pitch: number): void {
    this.resetGlideAndRideState();
    this.mode = "free";
    if (this.flying) {
      this.flying = false;
      this.options.onFlightChange?.(false);
    }
    this.yaw = normalizeAngle(yaw);
    this.prevYaw = this.yaw;
    this.pitch = clampPitch(pitch);
    this.velocityY = 0;
    this.grounded = false;
    this.lastGroundedMeshName = null;
    this.blockedMoveDirX = 0;
    this.blockedMoveDirZ = 0;
    this.freeTargetPos.copyFrom(position);
    this.syncAvatarVisibility();
    this.camera.position.copyFrom(position);
    this.applyCameraRotation();
  }

  teleportFeet(feet: Vector3, yaw?: number, pitch?: number): void {
    this.resetGlideAndRideState();
    this.mode = "fps";
    this.avatarPreviewInFree = false;
    this.avatarPreviewSpeed = 0;
    if (this.flying) {
      this.flying = false;
      this.options.onFlightChange?.(false);
    }
    const b = this.options.bounds;
    this.feet.set(
      this.clampValue(feet.x, b.minX + BOUNDS_INSET, b.maxX - BOUNDS_INSET),
      Math.max(0, feet.y),
      this.clampValue(feet.z, b.minZ + BOUNDS_INSET, b.maxZ - BOUNDS_INSET),
    );
    if (typeof yaw === "number" && Number.isFinite(yaw)) {
      this.yaw = normalizeAngle(yaw);
      this.avatarFacingYaw = this.yaw;
    }
    this.prevYaw = this.yaw;
    if (typeof pitch === "number" && Number.isFinite(pitch)) this.pitch = clampPitch(pitch);
    this.velocityY = 0;
    const groundHit = this.probeGroundHit(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
    const ground = Math.max(0, groundHit ? groundHit.y : 0);
    if (this.feet.y <= ground + 0.06 && this.feet.y >= ground - STEP_HEIGHT - 0.1) {
      this.feet.y = ground;
      this.grounded = true;
    } else if (this.feet.y < ground) {
      this.feet.y = ground;
      this.grounded = true;
    } else {
      this.grounded = false;
    }
    this.lastGroundedMeshName = this.grounded ? (groundHit?.mesh ?? null) : null;
    this.jumpRequestedAt = -1;
    this.blockedMoveDirX = 0;
    this.blockedMoveDirZ = 0;
    this.syncAvatarVisibility();
    this.syncProxy();
    this.applyFpsCamera();
    this.avatar.update(0.016, this.feet.x, this.feet.y, this.feet.z, ground, {
      speed: 0,
      grounded: this.grounded,
      flying: false,
      sprinting: false,
      facingYaw: this.avatarFacingYaw,
    });
  }

  teleportFromEye(eye: Vector3, yaw: number, pitch: number): void {
    const feet = new Vector3(eye.x, Math.max(0, eye.y - this.options.eyeHeight), eye.z);
    this.teleportFeet(feet, yaw, pitch);
  }

  teleportLookAtBlender(feetOrEye: Vector3, targetBabylon: Vector3): void {
    const { yaw, pitch } = yawPitchFromDirection(targetBabylon.subtract(feetOrEye));
    this.teleportFeet(feetOrEye, yaw, pitch);
  }

  update(dt: number): void {
    this.installDebugHooks();
    if (dt <= 0) return;
    if (this.mode === "free") {
      this.updateFree(dt);
      return;
    }
    const targetBlend = this.perspective === "third" ? 1 : 0;
    this.thirdBlend += (targetBlend - this.thirdBlend) * Math.min(1, dt * 11.0);
    if (Math.abs(targetBlend - this.thirdBlend) < 0.005) {
      this.thirdBlend = targetBlend;
    }
    if (this.paused) {
      this.advanceGlide(dt);
      this.updateRideFeel(dt, 0);
      this.applyFpsCamera();
      const g = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
      this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, g, {
        speed: 0,
        grounded: this.grounded,
        flying: this.flying,
        sprinting: false,
        facingYaw: this.avatarFacingYaw,
      });
      return;
    }
    if (this.flying) {
      this.updateFlight(dt);
      return;
    }
    this.updateFps(dt);
  }

  // Ground meshes participate in probes but not horizontal blocking. Check
  // their undersides too, so jumping and flying cannot cross the next floor.
  private clearLift(x: number, y: number, z: number, lift: number): number {
    const head = y + 2 * PLAYER_HALF_HEIGHT;
    const ray = this.escapeRay;
    ray.direction.set(0,1,0);
    const r = PLAYER_RADIUS * .72;
    for (const [ox,oz] of [[0,0],[r,0],[-r,0],[0,r],[0,-r]]) {
      ray.origin.set(x+ox,head-.04,z+oz);
      ray.length = lift+.06;
      for (const item of this.probeItems) {
        if (item.maxY < head-.04 || item.minY > head+lift+.02 ||
            x+ox < item.minX || x+ox > item.maxX || z+oz < item.minZ || z+oz > item.maxZ ||
            !item.mesh.isEnabled()) continue;
        const hit = item.mesh.intersects(ray,false);
        if (hit.hit) lift = Math.max(0,Math.min(lift,hit.distance-.06));
      }
    }
    return lift;
  }

  // Ellipsoid sliding over a low rail or under a lintel may include a Y
  // displacement. Do not keep its horizontal component at the old height.
  private flightAxis(x: number, y: number, z: number, dx: number, dz: number): number {
    const len = Math.hypot(dx,dz);
    if (len < 1e-7) return 0;
    const dir = new Vector3(dx/len,0,dz/len);
    const origin = new Vector3(x,y,z);
    for (const h of [.025, 2*PLAYER_HALF_HEIGHT-.025]) {
      origin.y = y+h;
      const hit = this.castCameraSegment(origin,dir,len+PLAYER_RADIUS);
      if (hit !== null && hit < len+PLAYER_RADIUS) return 0;
    }
    this.proxy.position.set(x,y+PLAYER_HALF_HEIGHT,z);
    this.proxy.computeWorldMatrix(true);
    this.proxy.moveWithCollisions(new Vector3(dx,0,dz));
    if (Math.abs(this.proxy.position.y-y-PLAYER_HALF_HEIGHT) > .001) return 0;
    const along = (this.proxy.position.x-x)*dir.x+(this.proxy.position.z-z)*dir.z;
    return Math.sign(dx || dz)*this.clampValue(along,0,len);
  }

  private updateFlight(dt: number): void {
    const fwdInput = this.clampValue(
      (this.keys.has("forward") ? 1 : 0) - (this.keys.has("back") ? 1 : 0) + this.virtualForward,
      -1,
      1,
    );
    const rightInput = this.clampValue(
      (this.keys.has("right") ? 1 : 0) - (this.keys.has("left") ? 1 : 0) + this.virtualRight,
      -1,
      1,
    );
    const upInput = (this.keys.has("jump") ? 1 : 0) - (this.keys.has("down") ? 1 : 0);

    const forward = new Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const right = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const move = forward.scale(fwdInput).addInPlace(right.scale(rightInput));
    if (move.lengthSquared() > 1) move.normalize();

    const sprinting = this.keys.has("sprint") || this.virtualSprint;
    const hSpeed = sprinting ? FLY_SPRINT_SPEED : FLY_SPEED;
    const vSpeed = sprinting ? FLY_VERT_SPRINT_SPEED : FLY_VERT_SPEED;

    const b = this.options.bounds;
    const dx = move.x*hSpeed*dt, dz = move.z*hSpeed*dt;
    const dy = upInput*vSpeed*dt;
    const steps = Math.max(1,Math.ceil(Math.hypot(dx,dy,dz)/MAX_HORIZONTAL_SUBSTEP));
    let {x:nx,y:ny,z:nz} = this.feet;
    let groundHit = this.probeGroundHit(nx,nz,ny+.02);
    let ground = Math.max(0,groundHit?.y ?? 0);
    for (let i=0; i<steps; i++) {
      nx = this.clampValue(nx+this.flightAxis(nx,ny,nz,dx/steps,0),b.minX+BOUNDS_INSET,b.maxX-BOUNDS_INSET);
      nz = this.clampValue(nz+this.flightAxis(nx,ny,nz,0,dz/steps),b.minZ+BOUNDS_INSET,b.maxZ-BOUNDS_INSET);
      // Probe from the previous feet, never from above the player's head.
      groundHit = this.probeGroundHit(nx,nz,ny+.02);
      ground = Math.max(0,groundHit?.y ?? 0);
      if (dy > 0) ny = Math.min(this.maxFlightHeight,ny+this.clearLift(nx,ny,nz,dy/steps));
      else if (dy < 0) {
        ny += dy/steps;
        if (ny <= ground+.05) break;
      }
    }
    if (ny <= ground + 0.05 && upInput < 0) {
      ny = ground;
      this.feet.set(nx, ny, nz);
      this.grounded = true;
      this.flying = false;
      this.velocityY = 0;
      this.lastGroundedMeshName = groundHit?.mesh ?? null;
      this.options.onFlightChange?.(false);
    } else {
      ny = Math.max(ground + 0.05, ny);
      this.feet.set(nx, ny, nz);
      this.grounded = false;
      this.lastGroundedMeshName = null;
    }

    const horizDist = move.length() * hSpeed;
    if (move.lengthSquared() > 0.02) {
      this.avatarFacingYaw = Math.atan2(move.x, move.z);
    } else {
      this.avatarFacingYaw = this.yaw;
    }

    if (this.hasActiveMoveInput()) {
      this.interruptGlideOnMove();
    }
    const targetFov = sprinting && horizDist > 0.5 ? 1.07 : 1.0;
    this.camera.fov += (targetFov - this.camera.fov) * Math.min(1, dt * 8.0);
    this.advanceGlide(dt);
    this.updateRideFeel(dt, horizDist);
    this.syncProxy();
    this.applyFpsCamera();
    this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, ground, {
      speed: horizDist,
      grounded: this.grounded,
      flying: this.flying,
      sprinting,
      facingYaw: this.avatarFacingYaw,
    });
  }

  testCollisionStep(fromFeet: Vector3, toFeet: Vector3): CollisionStepResult {
    const saved = this.proxy.position.clone();
    const dispX = toFeet.x - fromFeet.x;
    const dispZ = toFeet.z - fromFeet.z;
    this.proxy.position.set(fromFeet.x, fromFeet.y + PLAYER_HALF_HEIGHT, fromFeet.z);
    this.proxy.computeWorldMatrix(true);
    this.proxy.moveWithCollisions(new Vector3(dispX, 0, dispZ));
    const finalX = this.proxy.position.x;
    const finalZ = this.proxy.position.z;
    this.proxy.position.copyFrom(saved);
    this.proxy.computeWorldMatrix(true);
    const requested = Math.hypot(dispX, dispZ);
    const actual = Math.hypot(finalX - fromFeet.x, finalZ - fromFeet.z);
    return {
      finalBabylon: [finalX, toFeet.y, finalZ],
      requestedDistance: requested,
      actualDistance: actual,
      blocked: requested > 1e-4 && actual < requested - 0.02,
    };
  }

  private applyFreeCameraPose(): void {
    const pose = this.getVisualGlidePose();
    if (this.glideActive && this.glideIsFree && this.glidePosActive) {
      Vector3.LerpToRef(this.glideFromCamPos, this.freeTargetPos, pose.eased, this.camera.position);
    }
    (this.camera as unknown as { rotationQuaternion: unknown }).rotationQuaternion = null;
    this.camera.rotation.set(-pose.pitch, pose.yaw, this.cameraRoll);
  }

  private updateFree(dt: number): void {
    if (this.paused) {
      this.advanceGlide(dt);
      this.updateRideFeel(dt, 0);
      this.applyFreeCameraPose();
      if (this.avatarPreviewInFree && this.perspective === "third") {
        const g = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
        this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, g, {
          speed: this.avatarPreviewSpeed,
          grounded: true,
          flying: false,
          sprinting: this.avatarPreviewSpeed > 7.0,
          facingYaw: this.avatarFacingYaw,
        });
      }
      return;
    }
    const fwdInput = (this.keys.has("forward") ? 1 : 0) - (this.keys.has("back") ? 1 : 0);
    const rightInput = (this.keys.has("right") ? 1 : 0) - (this.keys.has("left") ? 1 : 0);
    const upInput = (this.keys.has("jump") ? 1 : 0) - (this.keys.has("down") ? 1 : 0);
    if (fwdInput !== 0 || rightInput !== 0 || upInput !== 0) {
      this.interruptGlideOnMove();
      if (this.avatarPreviewInFree) {
        this.avatarPreviewInFree = false;
        this.avatarPreviewSpeed = 0;
        this.syncAvatarVisibility();
      }
    }

    const forward = directionFromYawPitch(this.yaw, this.pitch);
    const right = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const move = forward.scale(fwdInput).addInPlace(right.scale(rightInput));
    move.y += upInput;
    if (move.lengthSquared() > 1) move.normalize();

    const speed = this.keys.has("sprint") ? FREE_SPRINT_SPEED : FREE_SPEED;
    if (move.lengthSquared() > 1e-8) {
      this.camera.position.addInPlace(move.scale(speed * dt));
      if (this.glideActive && this.glideIsFree && !this.glidePosActive) {
        this.freeTargetPos.copyFrom(this.camera.position);
      }
    }
    if (this.camera.position.y < 0.35) this.camera.position.y = 0.35;
    this.advanceGlide(dt);
    this.updateRideFeel(dt, 0);
    this.applyFreeCameraPose();
    if (this.avatarPreviewInFree && this.perspective === "third") {
      const g = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
      this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, g, {
        speed: this.avatarPreviewSpeed,
        grounded: true,
        flying: false,
        sprinting: this.avatarPreviewSpeed > 7.0,
        facingYaw: this.avatarFacingYaw,
      });
    }
  }

  // Optional diagnostics for treads crossed between two rendered frames.
  onGroundStep?: (x: number, y: number, z: number) => void;

  private updateFps(dt: number): void {
    const fwdInput = this.clampValue(
      (this.keys.has("forward") ? 1 : 0) - (this.keys.has("back") ? 1 : 0) + this.virtualForward,
      -1,
      1,
    );
    const rightInput = this.clampValue(
      (this.keys.has("right") ? 1 : 0) - (this.keys.has("left") ? 1 : 0) + this.virtualRight,
      -1,
      1,
    );

    const forward = new Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const right = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const move = forward.scale(fwdInput).addInPlace(right.scale(rightInput));
    if (move.lengthSquared() > 1) move.normalize();

    const speed = (this.keys.has("sprint") || this.virtualSprint ? SPRINT_SPEED : WALK_SPEED) * this.speedMultiplier;
    const dx = move.x * speed * dt;
    const dz = move.z * speed * dt;
    const wantedHorizontal = Math.hypot(dx, dz);

    // Contract §1.1(5): advance horizontal movement in sub-steps <= 0.140 m and
    // re-probe the ground after every sub-step so sprinting cannot tunnel past a
    // 0.30 m tread or snag a riser. Player radius / step height / probe height stay
    // at 0.36 / 0.42 / 0.65 (no global upward snap).
    const substepCount = Math.max(1, Math.ceil(wantedHorizontal / MAX_HORIZONTAL_SUBSTEP));
    const subDx = dx / substepCount;
    const subDz = dz / substepCount;
    const subDt = dt / substepCount;
    const subWanted = wantedHorizontal / substepCount;

    const startX = this.feet.x;
    const startZ = this.feet.z;
    const startY = this.feet.y;

    let px = startX;
    let py = startY;
    let pz = startZ;
    let vy = this.velocityY;
    let grounded = this.grounded;
    let groundedMesh = grounded ? this.lastGroundedMeshName : null;
    let jumpedThisFrame = false;

    if (grounded && this.jumpRequestedAt >= 0 && vy <= 0.001) {
      vy = JUMP_SPEED;
      grounded = false;
      groundedMesh = null;
      jumpedThisFrame = true;
      this.jumpRequestedAt = -1;
    }

    const b = this.options.bounds;
    let lastGround = 0;

    for (let step = 0; step < substepCount; step++) {
      if (!grounded) {
        vy -= GRAVITY * subDt;
        if (vy < -30) vy = -30;
      } else {
        vy = 0;
      }
      let dy = vy * subDt;
      if (dy > 0) {
        const lift = this.clearLift(px,py,pz,dy);
        if (lift < dy) vy = 0;
        dy = lift;
      }
      const prevFeetY = py;
      const wasGrounded = grounded;

      this.proxy.position.set(px, py + PLAYER_HALF_HEIGHT, pz);
      this.proxy.computeWorldMatrix(true);
      if (subWanted > 0) this.proxy.moveWithCollisions(new Vector3(subDx, 0, subDz));
      let fx = this.proxy.position.x;
      let fz = this.proxy.position.z;

      let actualHorizontal = Math.hypot(fx - px, fz - pz);

      if (subWanted > 1e-4) {
        const dirX = subDx / subWanted;
        const dirZ = subDz / subWanted;
        let progressAlongDir = (fx - px) * dirX + (fz - pz) * dirZ;
        const hasBlockedDir =
          this.blockedMoveDirX !== 0 || this.blockedMoveDirZ !== 0;
        const dotBlocked = hasBlockedDir
          ? dirX * this.blockedMoveDirX + dirZ * this.blockedMoveDirZ
          : 1;
        const pullingAway = hasBlockedDir && dotBlocked < 0.25;
        const minClearDist = PLAYER_RADIUS + 0.08;
        const reverseDeflected = progressAlongDir < -1e-4;
        const stalledMove =
          reverseDeflected ||
          actualHorizontal < Math.min(0.012, subWanted * 0.25);

        if (pullingAway) {
          // Pulling away from a wall/boulder we were just blocked against: reject reverse
          // deflection from curved/overhanging/epsilon-overlapping faces while preserving
          // any genuine forward/lateral slide. Only step out along dir when no wall opposes it.
          if (reverseDeflected || (progressAlongDir < 0.006 && actualHorizontal < Math.min(0.012, subWanted * 0.25))) {
            fx = px;
            fz = pz;
            actualHorizontal = 0;
            progressAlongDir = 0;
            const nudge = Math.min(subWanted, 0.04);
            const oppWall = this.findOpposingWallNormal(px, prevFeetY, pz, dirX, dirZ, minClearDist + 0.14);
            if (!oppWall && this.isHorizontalClear(px, prevFeetY, pz, dirX, dirZ, minClearDist + nudge)) {
              ({ fx, fz } = this.nudgeAndContinue(px, prevFeetY, pz, dirX, dirZ, subWanted, nudge));
              actualHorizontal = Math.hypot(fx - px, fz - pz);
              progressAlongDir = (fx - px) * dirX + (fz - pz) * dirZ;
            } else if (oppWall) {
              const slid = this.depenetrateAndSlide(px, prevFeetY, pz, oppWall.nx, oppWall.nz, subDx, subDz, subWanted);
              if (slid) {
                fx = slid.fx;
                fz = slid.fz;
                actualHorizontal = Math.hypot(fx - px, fz - pz);
                progressAlongDir = (fx - px) * dirX + (fz - pz) * dirZ;
              }
            }
          }
          if (progressAlongDir >= Math.min(0.012, subWanted * 0.25)) {
            this.blockedMoveDirX = 0;
            this.blockedMoveDirZ = 0;
          }
        } else if (stalledMove) {
          // Babylon moveWithCollisions can reverse-deflect (~0.0036 m) or freeze when the
          // ellipsoid grazes a brick seam/epsilon overlap even when moving away or diagonally
          // along a flat wall. Never bypass moveWithCollisions into a wall:
          // - if a wall opposes dir, step 8 mm strictly OUTWARD along its normal and let
          //   moveWithCollisions slide along the wall tangent;
          // - if no wall opposes dir and the forward path is genuinely clear, take a bounded
          //   safe escape step along dir;
          // - otherwise stop cleanly and record the blocking direction.
          fx = px;
          fz = pz;
          actualHorizontal = 0;
          const nudge = Math.min(subWanted, 0.04);
          const wallHit = this.findOpposingWallNormal(px, prevFeetY, pz, dirX, dirZ, minClearDist + 0.14);
          if (wallHit) {
            const dotN = dirX * wallHit.nx + dirZ * wallHit.nz;
            const tx = dirX - wallHit.nx * dotN;
            const tz = dirZ - wallHit.nz * dotN;
            const tLen = Math.hypot(tx, tz);
            if (tLen > 0.22) {
              const slideDx = tx * subWanted;
              const slideDz = tz * subWanted;
              const slid = this.depenetrateAndSlide(px, prevFeetY, pz, wallHit.nx, wallHit.nz, slideDx, slideDz, subWanted * tLen);
              if (slid) {
                fx = slid.fx;
                fz = slid.fz;
                actualHorizontal = Math.hypot(fx - px, fz - pz);
              }
            }
            this.blockedMoveDirX = -wallHit.nx;
            this.blockedMoveDirZ = -wallHit.nz;
          } else if (this.isHorizontalClear(px, prevFeetY, pz, dirX, dirZ, minClearDist + nudge)) {
            ({ fx, fz } = this.nudgeAndContinue(px, prevFeetY, pz, dirX, dirZ, subWanted, nudge));
            actualHorizontal = Math.hypot(fx - px, fz - pz);
            progressAlongDir = (fx - px) * dirX + (fz - pz) * dirZ;
            if (progressAlongDir >= Math.min(0.012, subWanted * 0.25)) {
              this.blockedMoveDirX = 0;
              this.blockedMoveDirZ = 0;
            }
          } else {
            this.blockedMoveDirX = dirX;
            this.blockedMoveDirZ = dirZ;
          }
        } else if (actualHorizontal < subWanted * 0.6) {
          const wallHit = this.findOpposingWallNormal(px, prevFeetY, pz, dirX, dirZ, minClearDist + 0.14);
          if (wallHit) {
            this.blockedMoveDirX = -wallHit.nx;
            this.blockedMoveDirZ = -wallHit.nz;
          } else {
            this.blockedMoveDirX = dirX;
            this.blockedMoveDirZ = dirZ;
          }
        } else {
          this.blockedMoveDirX = 0;
          this.blockedMoveDirZ = 0;
        }
      }

      if (wasGrounded && subWanted > 1e-6 && actualHorizontal < subWanted * 0.6) {
        const blockedX = fx;
        const blockedZ = fz;
        const dirX = subDx / subWanted;
        const dirZ = subDz / subWanted;
        const raise = STEP_HEIGHT + 0.02;
        const raisedCenterY = prevFeetY + PLAYER_HALF_HEIGHT + raise;
        this.proxy.position.set(px, raisedCenterY, pz);
        this.proxy.computeWorldMatrix(true);
        this.proxy.moveWithCollisions(new Vector3(subDx, 0, subDz));
        const raisedX = this.proxy.position.x;
        const raisedZ = this.proxy.position.z;
        const raisedProgress = (raisedX - px) * dirX + (raisedZ - pz) * dirZ;
        let accepted = false;
        // Require meaningful forward clearance at step height (not wall creep or reverse push).
        if (raisedProgress > Math.max(actualHorizontal + 0.015, subWanted * 0.35)) {
          const fromY = raisedCenterY - PLAYER_HALF_HEIGHT + GROUND_PROBE_HEIGHT;
          const g = this.probeGroundRaw(raisedX, raisedZ, fromY);
          // Only accept a step-up when there is an actual higher step/tread (> +1.2 cm),
          // preventing flat forward wall-creep through low window sills into openings.
          if (g !== null && g > prevFeetY + 0.012 && g <= prevFeetY + raise + 0.08) {
            fx = raisedX;
            fz = raisedZ;
            accepted = true;
          }
        }
        if (!accepted) {
          fx = blockedX;
          fz = blockedZ;
        }
      }

      fx = this.clampValue(fx, b.minX + BOUNDS_INSET, b.maxX - BOUNDS_INSET);
      fz = this.clampValue(fz, b.minZ + BOUNDS_INSET, b.maxZ - BOUNDS_INSET);

      let fy = prevFeetY + dy;
      const groundHit = this.probeGroundHit(fx, fz, fy + GROUND_PROBE_HEIGHT);
      const ground = Math.max(0, groundHit ? groundHit.y : 0);
      lastGround = ground;

      let nextGrounded = false;
      if (vy <= 0 && fy <= ground + 0.08) {
        const risingStep = ground > prevFeetY - 0.02 && ground - prevFeetY <= STEP_HEIGHT + 0.14;
        const landedFromAbove = prevFeetY >= ground - 0.02;
        if (landedFromAbove || risingStep) {
          fy = ground;
          vy = 0;
          nextGrounded = true;
          groundedMesh = groundHit?.mesh ?? null;
        }
      } else if (
        wasGrounded &&
        !jumpedThisFrame &&
        vy <= 0.01 &&
        groundHit !== null &&
        prevFeetY - ground > 1e-4 &&
        prevFeetY - ground <= STEP_DOWN_MAX &&
        canStepDownSnap(groundedMesh, groundHit.mesh)
      ) {
        // Contract §1.1(5) step-down snap: only a grounded, non-jumping walker stepping
        // onto a lower surface within 0.240 m that is part of the same stair/steps run and
        // its adjacent landing snaps to the next tread and stays grounded. Ordinary curbs,
        // decks and plaza edges keep normal gravity/free fall, and a missing probe hit
        // (zero fallback) never counts as a standable surface.
        this.lastStepDownSnap = prevFeetY - ground;
        this.stepDownSnapCount++;
        fy = ground;
        vy = 0;
        nextGrounded = true;
        groundedMesh = groundHit.mesh;
      }

      if (fy < 0) {
        fy = 0;
        vy = 0;
        nextGrounded = true;
        groundedMesh = groundHit?.mesh ?? null;
      }

      if (!nextGrounded) groundedMesh = null;

      px = fx;
      py = fy;
      pz = fz;
      grounded = nextGrounded;
      if (grounded) this.onGroundStep?.(-px, -pz, py);
    }

    const fx = px;
    const fy = py;
    const fz = pz;
    this.feet.set(fx, fy, fz);
    this.velocityY = vy;
    this.grounded = grounded;
    this.lastGroundedMeshName = grounded ? groundedMesh : null;
    const actualHorizSpeed = dt > 1e-4 ? Math.hypot(fx - startX, fz - startZ) / dt : 0;
    if (move.lengthSquared() > 0.02) {
      this.avatarFacingYaw = Math.atan2(move.x, move.z);
    } else if (this.perspective === "first") {
      this.avatarFacingYaw = this.yaw;
    }
    if (this.hasActiveMoveInput()) {
      this.interruptGlideOnMove();
    }
    const sprinting = this.keys.has("sprint") || this.virtualSprint;
    const ridingBoost = this.isRideFeelEngaged() && wantedHorizontal > 1e-4;
    const targetFov = ridingBoost
      ? sprinting
        ? 1.09
        : 1.072
      : sprinting && wantedHorizontal > 1e-4
        ? 1.055
        : 1.0;
    this.camera.fov += (targetFov - this.camera.fov) * Math.min(1, dt * 8.5);
    this.advanceGlide(dt);
    this.updateRideFeel(dt, actualHorizSpeed);
    this.syncProxy();
    this.applyFpsCamera();
    this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, lastGround, {
      speed: actualHorizSpeed,
      grounded: this.grounded,
      flying: false,
      sprinting,
      facingYaw: this.avatarFacingYaw,
    });
  }

  private syncProxy(): void {
    this.proxy.position.set(this.feet.x, this.feet.y + PLAYER_HALF_HEIGHT, this.feet.z);
    this.proxy.computeWorldMatrix(true);
  }

  private applyCameraRotation(): void {
    (this.camera as unknown as { rotationQuaternion: unknown }).rotationQuaternion = null;
    this.camera.rotation.set(-this.pitch, this.yaw, 0);
  }

  private computeFpsCameraTarget(): Vector3 {
    const eyePos = new Vector3(this.feet.x, this.feet.y + this.activeEyeHeight, this.feet.z);
    if (this.thirdBlend > 0.001 && this.mode === "fps") {
      // Subtle over-the-right-shoulder pivot keeps feet, football & forward sightline unobstructed.
      const headCenter = new Vector3(
        this.feet.x,
        this.feet.y + THIRD_PIVOT_HEIGHT + 0.12,
        this.feet.z,
      );
      const rightDir = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
      const desiredShoulder = 0.55;
      // Step 1: Raycast the shoulder offset from the player centerline so the pivot can never
      // poke inside or behind an adjacent wall/corner (e.g. teaching-wing brick corners).
      let shoulderLen = desiredShoulder;
      if (this.probeItems.length > 0 && desiredShoulder > 0.01) {
        const sHit = this.castCameraSegment(headCenter, rightDir, desiredShoulder + 0.28);
        if (sHit !== null) {
          shoulderLen = Math.max(0, Math.min(desiredShoulder, sHit - 0.28));
        }
      }
      const pivot = headCenter.add(rightDir.scale(shoulderLen));
      const lookDir = directionFromYawPitch(this.yaw, this.pitch);
      const backDir = lookDir.scale(-1);
      let dist = this.thirdDist;

      // Step 2: Spring-arm pullback along backDir using center + small frustum-edge whiskers
      // so the third-person camera neither clips into walls nor gets filled by grazing corners.
      if (this.probeItems.length > 0) {
        const camPad = 0.32;
        const centerHit = this.castCameraSegment(pivot, backDir, dist + camPad);
        let minHit = centerHit;

        // Parallel offset rays approximating the near-plane half-width/height around pivot.
        const upBase = new Vector3(0, 1, 0);
        const sideAxis = rightDir;
        const upAxis = Vector3.Cross(backDir, sideAxis);
        if (upAxis.lengthSquared() > 1e-4) {
          upAxis.normalize();
        } else {
          upAxis.copyFrom(upBase);
        }
        const maxWhiskerDist = minHit !== null ? Math.min(dist, minHit) : dist;
        const whiskerOffsets: Array<[Vector3, number]> = [
          [sideAxis, 0.16],
          [sideAxis, -0.16],
          [upAxis, 0.12],
          [upAxis, -0.12],
        ];
        const whiskerOrigin = new Vector3();
        for (const [axis, mag] of whiskerOffsets) {
          const offsetHit = this.castCameraSegment(pivot, mag >= 0 ? axis : axis.scale(-1), Math.abs(mag) + 0.10);
          if (offsetHit !== null) continue;
          whiskerOrigin.copyFrom(pivot).addInPlace(axis.scale(mag));
          const wHit = this.castCameraSegment(whiskerOrigin, backDir, maxWhiskerDist + camPad);
          if (wHit !== null && (minHit === null || wHit < minHit)) {
            minHit = wHit;
          }
        }
        if (minHit !== null) {
          dist = Math.max(0.0, Math.min(dist, minHit - camPad));
        }
      }

      const thirdPos = pivot.add(backDir.scale(dist));
      // Keep third-person camera strictly inside active room/campus bounds.
      const cb = this.options.bounds;
      const cInset = 0.25;
      thirdPos.x = this.clampValue(thirdPos.x, cb.minX + cInset, cb.maxX - cInset);
      thirdPos.z = this.clampValue(thirdPos.z, cb.minZ + cInset, cb.maxZ - cInset);
      const gCam = this.sampleGround(thirdPos.x, thirdPos.z, Math.max(thirdPos.y + 1.2, this.feet.y + 2.0));
      if (thirdPos.y < gCam + 0.25) thirdPos.y = gCam + 0.25;
      if (thirdPos.y < 0.28) thirdPos.y = 0.28;
      if (thirdPos.y > this.maxFlightHeight + 1.65) thirdPos.y = this.maxFlightHeight + 1.65;

      // Step 3: Final centerline-to-camera verification catches any case where
      // bounds/ground clamps or a single-sided corner wall placed the camera behind a wall face.
      if (this.probeItems.length > 0) {
        const toCam = thirdPos.subtract(headCenter);
        const toCamLen = toCam.length();
        if (toCamLen > 0.05) {
          const toCamDir = toCam.scale(1 / toCamLen);
          const blockHit = this.castCameraSegment(headCenter, toCamDir, toCamLen);
          if (blockHit !== null && blockHit < toCamLen) {
            const safeLen = Math.max(0.0, blockHit - 0.28);
            thirdPos.copyFrom(headCenter).addInPlace(toCamDir.scale(safeLen));
          }
        }
      }

      // A center ray can pass through a window while the near plane straddles
      // the sill. Sweep the shoulder volume too, keeping the original sightline.
      const shoulder = new Vector3(this.feet.x, this.feet.y + 0.5, this.feet.z);
      for (let i = 0; i < 3; i++) {
        const sweep = this.testCollisionStep(shoulder, thirdPos);
        if (!sweep.blocked) break;
        const fraction = Math.max(0, sweep.actualDistance - 0.12) / sweep.requestedDistance;
        Vector3.LerpToRef(headCenter, thirdPos, i === 2 ? 0 : fraction, thirdPos);
      }
      const eased = this.thirdBlend * this.thirdBlend * (3 - 2 * this.thirdBlend);
      return Vector3.Lerp(eyePos, thirdPos, eased);
    }
    return eyePos;
  }

  private applyFpsCamera(): void {
    const targetPos = this.computeFpsCameraTarget();
    const pose = this.getVisualGlidePose();
    if (this.glideActive && !this.glideIsFree && this.glidePosActive) {
      Vector3.LerpToRef(this.glideFromCamPos, targetPos, pose.eased, this.camera.position);
      if (this.glideArcHeight > 0) {
        this.camera.position.y += this.glideArcHeight * Math.sin(Math.PI * pose.t);
      }
    } else {
      this.camera.position.copyFrom(targetPos);
    }
    if (this.perspective === "first" && (this.rideBobX !== 0 || this.rideBobY !== 0)) {
      const rightX = Math.cos(pose.yaw);
      const rightZ = -Math.sin(pose.yaw);
      this.camera.position.x += rightX * this.rideBobX;
      this.camera.position.z += rightZ * this.rideBobX;
      this.camera.position.y += this.rideBobY;
    }
    (this.camera as unknown as { rotationQuaternion: unknown }).rotationQuaternion = null;
    this.camera.rotation.set(-pose.pitch, pose.yaw, this.cameraRoll);
  }

  private clampValue(value: number, min: number, max: number): number {
    if (min > max) return (min + max) / 2;
    return Math.max(min, Math.min(max, value));
  }

  private castCameraSegment(origin: Vector3, dir: Vector3, length: number): number | null {
    if (length <= 0.01 || this.probeItems.length === 0) return null;
    const minX = Math.min(origin.x, origin.x + dir.x * length);
    const maxX = Math.max(origin.x, origin.x + dir.x * length);
    const minY = Math.min(origin.y, origin.y + dir.y * length);
    const maxY = Math.max(origin.y, origin.y + dir.y * length);
    const minZ = Math.min(origin.z, origin.z + dir.z * length);
    const maxZ = Math.max(origin.z, origin.z + dir.z * length);
    let hitDist: number | null = null;

    this.camRay.origin.copyFrom(origin);
    this.camRay.direction.copyFrom(dir);
    this.camRay.length = length;
    for (const item of this.probeItems) {
      const m = item.mesh;
      if (m === this.proxy || m.isDisposed() || !m.isEnabled()) continue;
      if (maxX < item.minX || minX > item.maxX ||
          maxY < item.minY || minY > item.maxY ||
          maxZ < item.minZ || minZ > item.maxZ) continue;
      const info = m.intersects(this.camRay, false);
      if (info.hit && info.distance > 0.005 && info.distance <= length && (hitDist === null || info.distance < hitDist)) {
        hitDist = info.distance;
      }
    }

    // Babylon ray/triangle picking is two-sided without a triangle predicate.
    return hitDist;
  }

  private depenetrateAndSlide(
    px: number,
    feetY: number,
    pz: number,
    nx: number,
    nz: number,
    slideDx: number,
    slideDz: number,
    slideWanted: number,
  ): { fx: number; fz: number } | null {
    if (slideWanted <= 1e-4) return null;
    const outStep = 0.008;
    // Only back out along the outward wall normal when the space away from the wall is clear.
    if (!this.isHorizontalClear(px, feetY, pz, nx, nz, PLAYER_RADIUS + outStep + 0.04)) {
      return null;
    }
    const sx = px + nx * outStep;
    const sz = pz + nz * outStep;
    this.proxy.position.set(sx, feetY + PLAYER_HALF_HEIGHT, sz);
    this.proxy.computeWorldMatrix(true);
    this.proxy.moveWithCollisions(new Vector3(slideDx, 0, slideDz));
    const afterX = this.proxy.position.x;
    const afterZ = this.proxy.position.z;
    const dirX = slideDx / slideWanted;
    const dirZ = slideDz / slideWanted;
    const progress = (afterX - px) * dirX + (afterZ - pz) * dirZ;
    if (progress >= Math.min(0.012, slideWanted * 0.25)) {
      return { fx: afterX, fz: afterZ };
    }
    return null;
  }

  private nudgeAndContinue(
    px: number,
    feetY: number,
    pz: number,
    dirX: number,
    dirZ: number,
    totalDist: number,
    nudge: number,
  ): { fx: number; fz: number } {
    const nudgedX = px + dirX * nudge;
    const nudgedZ = pz + dirZ * nudge;
    this.proxy.position.set(nudgedX, feetY + PLAYER_HALF_HEIGHT, nudgedZ);
    this.proxy.computeWorldMatrix(true);
    const rem = totalDist - nudge;
    if (rem > 1e-4) {
      this.proxy.moveWithCollisions(new Vector3(dirX * rem, 0, dirZ * rem));
      const afterX = this.proxy.position.x;
      const afterZ = this.proxy.position.z;
      const afterProgress = (afterX - px) * dirX + (afterZ - pz) * dirZ;
      if (afterProgress >= nudge - 1e-4) {
        return { fx: afterX, fz: afterZ };
      }
    }
    return { fx: nudgedX, fz: nudgedZ };
  }

  private findOpposingWallNormal(
    x: number,
    feetY: number,
    z: number,
    dirX: number,
    dirZ: number,
    distance: number,
  ): { nx: number; nz: number; dist: number } | null {
    // Check dir first, then a small angular fan (±45°, ±90°) so shallow grazing angles
    // against a flat wall still detect the perpendicular wall face we are pushing into.
    const angles = [0, 0.7854, -0.7854, 1.5708, -1.5708];
    const heights = [feetY + 0.45, feetY + PLAYER_HALF_HEIGHT, feetY + 1.32];
    let best: { nx: number; nz: number; dist: number } | null = null;
    for (const ang of angles) {
      const ca = Math.cos(ang);
      const sa = Math.sin(ang);
      const rx = dirX * ca - dirZ * sa;
      const rz = dirX * sa + dirZ * ca;
      this.escapeRay.direction.set(rx, 0, rz);
      this.escapeRay.length = distance;
      for (const h of heights) {
        this.escapeRay.origin.set(x, h, z);
        for (const item of this.probeItems) {
          const m = item.mesh;
          if (m === this.proxy || !m.isEnabled() || !m.checkCollisions) continue;
          if ((m.collisionGroup & 1) === 0) continue;
          if (x + distance < item.minX || x - distance > item.maxX ||
              z + distance < item.minZ || z - distance > item.maxZ) continue;
          if (item.maxY < h - 0.1 || item.minY > h + 0.1) continue;
          const info = m.intersects(this.escapeRay, false);
          if (info.hit && info.distance <= distance && (best === null || info.distance < best.dist)) {
            // Baked proxies only carry positions and indices. Use the triangle face.
            const n = info.getNormal(true, false);
            if (n) {
              const len = Math.hypot(n.x, n.z);
              if (len > 1e-4) {
                let nx = n.x / len;
                let nz = n.z / len;
                if (nx * rx + nz * rz > 0) {
                  nx = -nx;
                  nz = -nz;
                }
                // Only accept walls that actually oppose the requested movement direction.
                if (dirX * nx + dirZ * nz < -0.05) {
                  best = { nx, nz, dist: info.distance };
                }
              }
            }
          }
        }
      }
      if (ang === 0 && best !== null) return best;
    }
    return best;
  }

  private isHorizontalClear(
    x: number,
    feetY: number,
    z: number,
    dirX: number,
    dirZ: number,
    distance: number,
  ): boolean {
    const heights = [feetY + 0.45, feetY + PLAYER_HALF_HEIGHT, feetY + 1.32];
    const sideOffset = PLAYER_RADIUS * 0.55;
    const rx = -dirZ * sideOffset;
    const rz = dirX * sideOffset;
    const offsets: Array<[number, number]> = [
      [0, 0],
      [rx, rz],
      [-rx, -rz],
    ];
    this.escapeRay.direction.set(dirX, 0, dirZ);
    this.escapeRay.length = distance;
    // Query only the pre-baked world-space AABB-indexed collider proxies instead of all scene meshes.
    for (const h of heights) {
      for (const [ox, oz] of offsets) {
        const sx = x + ox;
        const sz = z + oz;
        this.escapeRay.origin.set(sx, h, sz);
        for (const item of this.probeItems) {
          const m = item.mesh;
          if (m === this.proxy || !m.isEnabled() || !m.checkCollisions) continue;
          if ((m.collisionGroup & 1) === 0) continue;
          if (sx + distance < item.minX || sx - distance > item.maxX ||
              sz + distance < item.minZ || sz - distance > item.maxZ) continue;
          if (item.maxY < h - 0.1 || item.minY > h + 0.1) continue;
          const info = m.intersects(this.escapeRay, false);
          if (info.hit && info.distance <= distance) {
            return false;
          }
        }
      }
    }
    return true;
  }

  private probeGroundHit(x: number, z: number, fromY: number): { y: number; mesh: string } | null {
    if (this.probeItems.length === 0) return null;
    this.probeRay.origin.set(x, fromY, z);
    this.probeRay.direction.set(0, -1, 0);
    this.probeRay.length = GROUND_PROBE_LENGTH;
    let bestGround: { y: number; mesh: string } | null = null;
    let bestAny: { y: number; mesh: string } | null = null;
    for (const item of this.probeItems) {
      if (x < item.minX || x > item.maxX || z < item.minZ || z > item.maxZ) continue;
      if (item.minY > fromY + 0.02) continue;
      const info = item.mesh.intersects(this.probeRay, false);
      if (info.hit && info.pickedPoint) {
        const y = info.pickedPoint.y;
        if (y <= fromY + 0.03) {
          if (bestAny === null || y > bestAny.y) {
            bestAny = { y, mesh: item.mesh.name };
          }
          if ((item.mesh.collisionGroup & 2) !== 0 && (bestGround === null || y > bestGround.y)) {
            bestGround = { y, mesh: item.mesh.name };
          }
        }
      }
    }
    // Contract §1.1(5): prefer explicit GROUND_* (group 2) walkable surfaces over coplanar/2 mm
    // COLLIDE_* trim strips (such as the +2 mm anti-slip yellow nosing on south steps).
    if (bestGround && bestAny && bestAny.y - bestGround.y <= 0.006) {
      return bestGround;
    }
    // At a quantized teaching-wing nosing the shell (3 mm below the upper
    // tread) can overlap the next explicit tread by a fraction of a mm.
    // Keep the authored step identity only for this same-building seam.
    if (bestGround && bestAny && Math.abs(bestAny.y - bestGround.y - 0.137) <= 0.002) {
      const steps = /^GROUND_(B[2-5]_TEACHING)_STEPS$/.exec(canonicalProbeName(bestGround.mesh) ?? "");
      if (steps && canonicalProbeName(bestAny.mesh) === `COLLIDE_${steps[1]}_SHELL`) return bestGround;
    }
    return bestAny;
  }

  private probeGroundRaw(x: number, z: number, fromY: number): number | null {
    return this.probeGroundHit(x, z, fromY)?.y ?? null;
  }

  private sampleGround(x: number, z: number, fromY: number): number {
    const g = this.probeGroundRaw(x, z, fromY);
    return Math.max(0, g ?? 0);
  }

  /**
   * Diagnostic only: raw downward ground probe at a Blender-space position
   * (x = East, y = North, fromZ = probe start height; defaults to 3.0 m).
   * Returns the hit height + mesh name with NO zero fallback.
   */
  probeGroundBlender(x: number, y: number, fromZ?: number): GroundProbeDebugResult {
    const from = typeof fromZ === "number" && Number.isFinite(fromZ) ? fromZ : 3.0;
    const bab = blenderToBabylon([x, y, from]);
    const hit = this.probeGroundHit(bab.x, bab.z, bab.y);
    return {
      x,
      y,
      fromZ: from,
      hit: hit !== null,
      hitZBlender: hit ? hit.y : null,
      mesh: hit ? hit.mesh : null,
    };
  }

  /** Read-only diagnostic snapshot of the player controller (Blender meters). */
  getDebugPlayerState(): PlayerDebugState {
    const b = babylonToBlender(this.feet);
    return {
      feetBlender: [b[0], b[1], b[2]],
      feetBabylon: [this.feet.x, this.feet.y, this.feet.z],
      velocityY: this.velocityY,
      grounded: this.grounded,
      flying: this.flying,
      mode: this.mode,
      perspective: this.perspective,
      probeMeshCount: this.probeItems.length,
      stepDownSnapCount: this.stepDownSnapCount,
      lastStepDownM: this.lastStepDownSnap,
      lastGroundedMesh: this.lastGroundedMeshName,
      blocked: this.blockedMoveDirX !== 0 || this.blockedMoveDirZ !== 0,
      blockedDirBlender: [-this.blockedMoveDirX, -this.blockedMoveDirZ],
    };
  }

  /**
   * Test/diagnostic helper: set only the horizontal facing heading (Blender degrees,
   * 0 = North/+Y, 90 = East/+X) without moving or teleporting the player. Movement
   * still goes through the normal key-driven FPS controller path.
   */
  setHeadingBlenderDeg(deg: number): number {
    if (!Number.isFinite(deg)) return (this.yaw * 180) / Math.PI;
    const yaw = normalizeAngle(blenderYawDegToBabylonYaw(deg));
    this.yaw = yaw;
    this.prevYaw = yaw;
    this.avatarFacingYaw = yaw;
    if (this.mode === "fps") this.applyFpsCamera();
    else this.applyCameraRotation();
    return deg;
  }

  /**
   * Lazily attach read-only diagnostics to window.__campusDebug without touching
   * debugApi.ts: adds probeGroundRaw / getPlayerState / setHeadingBlenderDeg only
   * when those names are not already defined, so existing signatures stay intact.
   */
  private installDebugHooks(): void {
    if (this.debugHooksInstalled || typeof window === "undefined") return;
    const dbg = (window as unknown as { __campusDebug?: LooseDebugApi }).__campusDebug;
    if (!dbg) return;
    this.debugHooksInstalled = true;
    const probeFn = (x: number, y: number, fromZ?: number) => this.probeGroundBlender(x, y, fromZ);
    const stateFn = () => this.getDebugPlayerState();
    const headingFn = (deg: number) => this.setHeadingBlenderDeg(deg);
    if (typeof dbg.probeGroundRaw !== "function") dbg.probeGroundRaw = probeFn;
    if (typeof dbg.getPlayerState !== "function") dbg.getPlayerState = stateFn;
    if (typeof dbg.setHeadingBlenderDeg !== "function") dbg.setHeadingBlenderDeg = headingFn;
    const ext = dbg.extensions;
    if (ext && typeof ext === "object" && !ext.player) {
      ext.player = {
        probeGroundRaw: probeFn,
        getPlayerState: stateFn,
        setHeadingBlenderDeg: headingFn,
        canStepDownSnap,
      };
    }
  }

  private applyLook(dx: number, dy: number): void {
    if (!dx && !dy) return;
    if (this.glideActive && this.glideRotActive) {
      this.glideLookAccumPx += Math.hypot(dx, dy);
      if (this.glideLookAccumPx > 3) {
        this.glideRotActive = false;
        if (!this.glidePosActive) {
          this.glideActive = false;
          this.glideIsFree = false;
        }
      }
    }
    this.yaw = normalizeAngle(this.yaw + dx * MOUSE_SENS);
    this.pitch = clampPitch(this.pitch - dy * MOUSE_SENS);
    if (this.mode === "fps" && this.paused) {
      this.applyCameraRotation();
    }
  }

  private bindInputs(): void {
    window.addEventListener("keydown", this.onKeyDown, { passive: false });
    window.addEventListener("keyup", this.onKeyUp);
    window.addEventListener("blur", this.onWindowBlur);
    document.addEventListener("pointerlockchange", this.onPointerLockChange);
    document.addEventListener("mousemove", this.onMouseMove);
    this.canvas.addEventListener("mousedown", this.onMouseDown);
    window.addEventListener("mouseup", this.onMouseUp);
    this.canvas.addEventListener("click", this.onCanvasClick);
    this.canvas.addEventListener("wheel", this.onWheel, { passive: true });
  }

  private onWheel = (e: WheelEvent): void => {
    if (this.paused || this.perspective !== "third" || this.mode !== "fps") return;
    this.thirdDist = this.clampValue(this.thirdDist + e.deltaY * 0.004, THIRD_MIN_DIST, THIRD_MAX_DIST);
  };

  private onKeyDown = (e: KeyboardEvent): void => {
    if (isFormTarget(e.target)) return;
    const action = actionFromEvent(e);
    if (!action) return;
    if (this.paused) return;
    if (e.code === "Space" || e.code.startsWith("Arrow") || e.key === " " || e.key.startsWith("Arrow")) {
      e.preventDefault();
    }
    this.keys.add(action);
    if (action === "jump" && !e.repeat) {
      const now = performance.now();
      if (this.mode === "fps" && this.lastSpaceTapAt >= 0 && now - this.lastSpaceTapAt <= DOUBLE_TAP_SPACE_MS) {
        this.lastSpaceTapAt = -1;
        this.toggleFlying();
      } else {
        this.lastSpaceTapAt = now;
        if (!this.flying) {
          this.jumpRequestedAt = now;
        }
      }
    }
  };

  private onKeyUp = (e: KeyboardEvent): void => {
    const action = actionFromEvent(e);
    if (!action) return;
    this.keys.delete(action);
  };

  private onWindowBlur = (): void => {
    this.keys.clear();
    this.dragging = false;
  };

  private onPointerLockChange = (): void => {
    if (this.isPointerLocked()) {
      this.dragging = false;
    }
  };

  private onCanvasClick = (): void => {
    if (this.paused) return;
    if (!this.isPointerLocked()) {
      this.requestPointerLock();
    }
  };

  private onMouseDown = (e: MouseEvent): void => {
    if (this.paused || e.button !== 0) return;
    if (this.isPointerLocked()) return;
    this.dragging = true;
    this.lastDragX = e.clientX;
    this.lastDragY = e.clientY;
  };

  private onMouseUp = (): void => {
    this.dragging = false;
  };

  private onMouseMove = (e: MouseEvent): void => {
    if (this.paused) return;
    if (this.isPointerLocked()) {
      this.applyLook(e.movementX || 0, e.movementY || 0);
      return;
    }
    if (this.dragging) {
      const dx = e.clientX - this.lastDragX;
      const dy = e.clientY - this.lastDragY;
      this.lastDragX = e.clientX;
      this.lastDragY = e.clientY;
      if (dx !== 0 || dy !== 0) {
        this.applyLook(dx, dy);
      } else {
        this.applyLook(e.movementX || 0, e.movementY || 0);
      }
    }
  };
}
