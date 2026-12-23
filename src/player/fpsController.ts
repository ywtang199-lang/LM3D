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
  private probeItems: ProbeItem[] = [];
  private probeRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, -1, 0), GROUND_PROBE_LENGTH);
  private camRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, 0, -1), THIRD_MAX_DIST);
  private escapeRay = new Ray(new Vector3(0, 0, 0), new Vector3(0, 0, 1), 1.0);
  private blockedMoveDirX = 0;
  private blockedMoveDirZ = 0;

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
    this.avatarFacingYaw = options.initialYaw;
    this.pitch = clampPitch(options.initialPitch);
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
      if (boostLift) {
        const g = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
        if (this.feet.y <= g + 0.15) {
          this.feet.y = Math.min(this.maxFlightHeight, this.feet.y + 0.65);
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

  private syncAvatarVisibility(): void {
    this.avatar.setVisible(this.perspective === "third" && this.mode === "fps");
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
  }

  getFeetBabylon(): Vector3 {
    if (this.mode === "free") {
      return this.camera.position.clone();
    }
    return this.feet.clone();
  }

  getPlayerBlenderPos(): Vec3Tuple {
    if (this.mode === "free") {
      return babylonToBlender(this.camera.position);
    }
    return babylonToBlender(this.feet);
  }

  getCameraBlenderPos(): Vec3Tuple {
    return babylonToBlender(this.camera.position);
  }

  setFreeCamera(position: Vector3, yaw: number, pitch: number): void {
    this.mode = "free";
    if (this.flying) {
      this.flying = false;
      this.options.onFlightChange?.(false);
    }
    this.yaw = normalizeAngle(yaw);
    this.pitch = clampPitch(pitch);
    this.velocityY = 0;
    this.grounded = false;
    this.blockedMoveDirX = 0;
    this.blockedMoveDirZ = 0;
    this.syncAvatarVisibility();
    this.camera.position.copyFrom(position);
    this.applyCameraRotation();
  }

  teleportFeet(feet: Vector3, yaw?: number, pitch?: number): void {
    this.mode = "fps";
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
    if (typeof pitch === "number" && Number.isFinite(pitch)) this.pitch = clampPitch(pitch);
    this.velocityY = 0;
    const ground = this.sampleGround(this.feet.x, this.feet.z, this.feet.y + GROUND_PROBE_HEIGHT);
    if (this.feet.y <= ground + 0.06 && this.feet.y >= ground - STEP_HEIGHT - 0.1) {
      this.feet.y = ground;
      this.grounded = true;
    } else if (this.feet.y < ground) {
      this.feet.y = ground;
      this.grounded = true;
    } else {
      this.grounded = false;
    }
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
    const nx = this.clampValue(this.feet.x + move.x * hSpeed * dt, b.minX + BOUNDS_INSET, b.maxX - BOUNDS_INSET);
    const nz = this.clampValue(this.feet.z + move.z * hSpeed * dt, b.minZ + BOUNDS_INSET, b.maxZ - BOUNDS_INSET);
    let ny = this.feet.y + upInput * vSpeed * dt;
    const ground = this.sampleGround(nx, nz, Math.max(ny + 2.0, this.feet.y + 1.0));

    if (ny > this.maxFlightHeight) ny = this.maxFlightHeight;
    if (ny <= ground + 0.05 && upInput < 0) {
      ny = ground;
      this.feet.set(nx, ny, nz);
      this.grounded = true;
      this.flying = false;
      this.velocityY = 0;
      this.options.onFlightChange?.(false);
    } else {
      ny = Math.max(ground + 0.05, ny);
      this.feet.set(nx, ny, nz);
      this.grounded = false;
    }

    const horizDist = move.length() * hSpeed;
    if (move.lengthSquared() > 0.02) {
      this.avatarFacingYaw = Math.atan2(move.x, move.z);
    } else {
      this.avatarFacingYaw = this.yaw;
    }

    const targetFov = sprinting && horizDist > 0.5 ? 1.07 : 1.02;
    this.camera.fov += (targetFov - this.camera.fov) * Math.min(1, dt * 8.0);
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

  private updateFree(dt: number): void {
    if (this.paused) {
      this.applyCameraRotation();
      return;
    }
    const fwdInput = (this.keys.has("forward") ? 1 : 0) - (this.keys.has("back") ? 1 : 0);
    const rightInput = (this.keys.has("right") ? 1 : 0) - (this.keys.has("left") ? 1 : 0);
    const upInput = (this.keys.has("jump") ? 1 : 0) - (this.keys.has("down") ? 1 : 0);

    const forward = directionFromYawPitch(this.yaw, this.pitch);
    const right = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const move = forward.scale(fwdInput).addInPlace(right.scale(rightInput));
    move.y += upInput;
    if (move.lengthSquared() > 1) move.normalize();

    const speed = this.keys.has("sprint") ? FREE_SPRINT_SPEED : FREE_SPEED;
    if (move.lengthSquared() > 1e-8) {
      this.camera.position.addInPlace(move.scale(speed * dt));
    }
    if (this.camera.position.y < 0.35) this.camera.position.y = 0.35;
    this.applyCameraRotation();
  }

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

    let vy = this.velocityY;
    if (this.grounded && this.jumpRequestedAt >= 0 && vy <= 0.001) {
      vy = JUMP_SPEED;
      this.grounded = false;
      this.jumpRequestedAt = -1;
    }
    if (!this.grounded) {
      vy -= GRAVITY * dt;
      if (vy < -30) vy = -30;
    } else {
      vy = 0;
    }
    const dy = vy * dt;

    const prevFeetY = this.feet.y;

    this.syncProxy();
    const startX = this.feet.x;
    const startZ = this.feet.z;
    this.proxy.moveWithCollisions(new Vector3(dx, 0, dz));
    let fx = this.proxy.position.x;
    let fz = this.proxy.position.z;

    const wantedHorizontal = Math.hypot(dx, dz);
    let actualHorizontal = Math.hypot(fx - startX, fz - startZ);

    if (wantedHorizontal > 1e-4) {
      const dirX = dx / wantedHorizontal;
      const dirZ = dz / wantedHorizontal;
      let progressAlongDir = (fx - startX) * dirX + (fz - startZ) * dirZ;
      const hasBlockedDir =
        this.blockedMoveDirX !== 0 || this.blockedMoveDirZ !== 0;
      const dotBlocked = hasBlockedDir
        ? dirX * this.blockedMoveDirX + dirZ * this.blockedMoveDirZ
        : 1;
      const pullingAway = hasBlockedDir && dotBlocked < 0.25;

      if (pullingAway) {
        // Pulling away from a wall/boulder we were just blocked against: reject any reverse
        // deflection from curved/overhanging collision faces (progressAlongDir < 0), and
        // nudge out cleanly along dir when raycasts confirm the escape direction is clear.
        if (progressAlongDir < 0.006) {
          fx = startX;
          fz = startZ;
          actualHorizontal = 0;
          progressAlongDir = 0;
          if (this.isHorizontalClear(startX, prevFeetY, startZ, dirX, dirZ, PLAYER_RADIUS + 0.08)) {
            const nudge = Math.min(wantedHorizontal, 0.04);
            const nudgedX = startX + dirX * nudge;
            const nudgedZ = startZ + dirZ * nudge;
            this.proxy.position.set(nudgedX, prevFeetY + PLAYER_HALF_HEIGHT, nudgedZ);
            this.proxy.computeWorldMatrix(true);
            const rem = wantedHorizontal - nudge;
            if (rem > 1e-4) {
              this.proxy.moveWithCollisions(new Vector3(dirX * rem, 0, dirZ * rem));
              const afterX = this.proxy.position.x;
              const afterZ = this.proxy.position.z;
              const afterProgress = (afterX - startX) * dirX + (afterZ - startZ) * dirZ;
              if (afterProgress >= nudge - 1e-4) {
                fx = afterX;
                fz = afterZ;
              } else {
                fx = nudgedX;
                fz = nudgedZ;
              }
            } else {
              fx = nudgedX;
              fz = nudgedZ;
            }
            actualHorizontal = Math.hypot(fx - startX, fz - startZ);
            progressAlongDir = (fx - startX) * dirX + (fz - startZ) * dirZ;
          }
        }
        if (progressAlongDir >= Math.min(0.012, wantedHorizontal * 0.25)) {
          this.blockedMoveDirX = 0;
          this.blockedMoveDirZ = 0;
        }
      } else if (
        progressAlongDir < -1e-4 ||
        actualHorizontal < Math.min(0.012, wantedHorizontal * 0.25)
      ) {
        // Reject Babylon moveWithCollisions reverse deflection or ellipsoid-epsilon wall creep
        // (~0.0036m/call) when pushing into a barrier (preserves angled wall sliding).
        fx = startX;
        fz = startZ;
        actualHorizontal = 0;
        this.blockedMoveDirX = dirX;
        this.blockedMoveDirZ = dirZ;
      } else if (actualHorizontal < wantedHorizontal * 0.6) {
        this.blockedMoveDirX = dirX;
        this.blockedMoveDirZ = dirZ;
      } else {
        this.blockedMoveDirX = 0;
        this.blockedMoveDirZ = 0;
      }
    }

    if (this.grounded && wantedHorizontal > 1e-6 && actualHorizontal < wantedHorizontal * 0.6) {
      const blockedX = fx;
      const blockedZ = fz;
      const dirX = dx / wantedHorizontal;
      const dirZ = dz / wantedHorizontal;
      const raise = STEP_HEIGHT + 0.02;
      const raisedCenterY = prevFeetY + PLAYER_HALF_HEIGHT + raise;
      this.proxy.position.set(startX, raisedCenterY, startZ);
      this.proxy.computeWorldMatrix(true);
      this.proxy.moveWithCollisions(new Vector3(dx, 0, dz));
      const raisedX = this.proxy.position.x;
      const raisedZ = this.proxy.position.z;
      const raisedProgress = (raisedX - startX) * dirX + (raisedZ - startZ) * dirZ;
      let accepted = false;
      // Require meaningful forward clearance at step height (not wall creep or reverse push).
      if (raisedProgress > Math.max(actualHorizontal + 0.015, wantedHorizontal * 0.35)) {
        const fromY = raisedCenterY - PLAYER_HALF_HEIGHT + GROUND_PROBE_HEIGHT;
        const g = this.probeGroundRaw(raisedX, raisedZ, fromY);
        if (g !== null && g >= prevFeetY - 0.04 && g <= prevFeetY + raise + 0.08) {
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

    const b = this.options.bounds;
    fx = this.clampValue(fx, b.minX + BOUNDS_INSET, b.maxX - BOUNDS_INSET);
    fz = this.clampValue(fz, b.minZ + BOUNDS_INSET, b.maxZ - BOUNDS_INSET);

    let fy = prevFeetY + dy;
    const ground = this.sampleGround(fx, fz, fy + GROUND_PROBE_HEIGHT);

    if (vy <= 0 && fy <= ground + 0.08) {
      const risingStep = ground > prevFeetY - 0.02 && ground - prevFeetY <= STEP_HEIGHT + 0.14;
      const landedFromAbove = prevFeetY >= ground - 0.02;
      if (landedFromAbove || risingStep) {
        fy = ground;
        vy = 0;
        this.grounded = true;
      } else {
        this.grounded = false;
      }
    } else {
      this.grounded = false;
    }

    if (fy < 0) {
      fy = 0;
      vy = 0;
      this.grounded = true;
    }

    this.feet.set(fx, fy, fz);
    this.velocityY = vy;
    const actualHorizSpeed = dt > 1e-4 ? Math.hypot(fx - startX, fz - startZ) / dt : 0;
    if (move.lengthSquared() > 0.02) {
      this.avatarFacingYaw = Math.atan2(move.x, move.z);
    } else if (this.perspective === "first") {
      this.avatarFacingYaw = this.yaw;
    }
    const sprinting = this.keys.has("sprint") || this.virtualSprint;
    const targetFov = sprinting && wantedHorizontal > 1e-4 ? 1.055 : 1.0;
    this.camera.fov += (targetFov - this.camera.fov) * Math.min(1, dt * 8.5);
    this.syncProxy();
    this.applyFpsCamera();
    this.avatar.update(dt, this.feet.x, this.feet.y, this.feet.z, ground, {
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

  private applyFpsCamera(): void {
    const eyePos = new Vector3(this.feet.x, this.feet.y + this.options.eyeHeight, this.feet.z);
    if (this.thirdBlend > 0.001 && this.mode === "fps") {
      // Subtle over-the-right-shoulder pivot keeps feet, football & forward sightline unobstructed!
      const shoulderRight = new Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw)).scale(0.55);
      const pivot = new Vector3(this.feet.x, this.feet.y + THIRD_PIVOT_HEIGHT + 0.12, this.feet.z).add(shoulderRight);
      const lookDir = directionFromYawPitch(this.yaw, this.pitch);
      const backDir = lookDir.scale(-1);
      let dist = this.thirdDist;

      // Spring-arm raycast pullback so third-person camera never clips behind walls/ceilings!
      if (this.probeItems.length > 0) {
        this.camRay.origin.copyFrom(pivot);
        this.camRay.direction.copyFrom(backDir);
        this.camRay.length = dist + 0.30;
        let hitDist: number | null = null;
        for (const item of this.probeItems) {
          const info = item.mesh.intersects(this.camRay, false);
          if (info.hit && info.distance > 0.15 && (hitDist === null || info.distance < hitDist)) {
            hitDist = info.distance;
          }
        }
        if (hitDist !== null) {
          dist = Math.max(0.75, Math.min(dist, hitDist - 0.32));
        }
      }

      const thirdPos = pivot.add(backDir.scale(dist));
      // Keep third-person camera strictly inside active room/campus bounds (fixes clipping outside interior walls!)
      const cb = this.options.bounds;
      const cInset = 0.25;
      thirdPos.x = this.clampValue(thirdPos.x, cb.minX + cInset, cb.maxX - cInset);
      thirdPos.z = this.clampValue(thirdPos.z, cb.minZ + cInset, cb.maxZ - cInset);
      const gCam = this.sampleGround(thirdPos.x, thirdPos.z, Math.max(thirdPos.y + 1.2, this.feet.y + 2.0));
      if (thirdPos.y < gCam + 0.25) thirdPos.y = gCam + 0.25;
      if (thirdPos.y < 0.28) thirdPos.y = 0.28;
      if (thirdPos.y > this.maxFlightHeight + 1.65) thirdPos.y = this.maxFlightHeight + 1.65;
      const eased = this.thirdBlend * this.thirdBlend * (3 - 2 * this.thirdBlend);
      this.camera.position.copyFrom(Vector3.Lerp(eyePos, thirdPos, eased));
      this.applyCameraRotation();
      return;
    }
    this.camera.position.copyFrom(eyePos);
    this.applyCameraRotation();
  }

  private clampValue(value: number, min: number, max: number): number {
    if (min > max) return (min + max) / 2;
    return Math.max(min, Math.min(max, value));
  }

  private isHorizontalClear(
    x: number,
    feetY: number,
    z: number,
    dirX: number,
    dirZ: number,
    distance: number,
  ): boolean {
    const heights = [feetY + 0.45, feetY + PLAYER_HALF_HEIGHT];
    this.escapeRay.direction.set(dirX, 0, dirZ);
    this.escapeRay.length = distance;
    // Query only the pre-baked world-space AABB-indexed collider proxies instead of all scene meshes.
    for (const h of heights) {
      this.escapeRay.origin.set(x, h, z);
      for (const item of this.probeItems) {
        const m = item.mesh;
        if (m === this.proxy || !m.isEnabled() || !m.checkCollisions) continue;
        if ((m.collisionGroup & 1) === 0) continue;
        if (item.maxY < h - 0.1 || item.minY > h + 0.1) continue;
        const info = m.intersects(this.escapeRay, false);
        if (info.hit && info.distance <= distance) {
          return false;
        }
      }
    }
    return true;
  }

  private probeGroundRaw(x: number, z: number, fromY: number): number | null {
    if (this.probeItems.length === 0) return null;
    this.probeRay.origin.set(x, fromY, z);
    this.probeRay.direction.set(0, -1, 0);
    this.probeRay.length = GROUND_PROBE_LENGTH;
    let best: number | null = null;
    for (const item of this.probeItems) {
      if (x < item.minX || x > item.maxX || z < item.minZ || z > item.maxZ) continue;
      if (item.minY > fromY + 0.02) continue;
      const info = item.mesh.intersects(this.probeRay, false);
      if (info.hit && info.pickedPoint) {
        const y = info.pickedPoint.y;
        if (y <= fromY + 0.03 && (best === null || y > best)) {
          best = y;
        }
      }
    }
    return best;
  }

  private sampleGround(x: number, z: number, fromY: number): number {
    const g = this.probeGroundRaw(x, z, fromY);
    return Math.max(0, g ?? 0);
  }

  private applyLook(dx: number, dy: number): void {
    if (!dx && !dy) return;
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
