import {
  Color3,
  Mesh,
  MeshBuilder,
  Scene,
  StandardMaterial,
  TransformNode,
} from "@babylonjs/core";
import {
  getAvatarSlotManifest,
  loadCustomAvatar,
  setActiveAvatarSource,
  type AvatarSlotConfig,
  type AvatarSource,
  type CustomAvatarHandle,
} from "./loadAvatar";

export interface AvatarAnimState {
  speed: number;
  grounded: boolean;
  flying: boolean;
  sprinting: boolean;
  facingYaw: number;
}

function makeMat(scene: Scene, name: string, color: Color3, roughness = 0.72, alpha = 1.0): StandardMaterial {
  const mat = new StandardMaterial(name, scene);
  mat.diffuseColor = color;
  mat.specularColor = new Color3(1 - roughness, 1 - roughness, 1 - roughness).scale(0.18);
  if (alpha < 1) {
    mat.alpha = alpha;
    mat.disableLighting = true;
    mat.emissiveColor = color;
  }
  return mat;
}

/**
 * Lightweight stylized student avatar dressed in Lushan Meixihu HS uniform:
 * royal-blue & white jacket/polo, navy tracksuit trousers with white side stripes,
 * white sneakers, and a slate-navy backpack for third-person exploration & flight.
 *
 * Optionally swaps to a user-supplied runtime GLB (custom_models/student_avatar.glb)
 * on first third-person visibility while keeping the procedural character as fallback.
 */
export class StudentAvatar {
  readonly root: TransformNode;
  private readonly scene: Scene;
  private readonly bodyTilt: TransformNode;
  private readonly headGroup: TransformNode;
  private readonly leftArmPivot: TransformNode;
  private readonly rightArmPivot: TransformNode;
  private readonly leftLegPivot: TransformNode;
  private readonly rightLegPivot: TransformNode;
  private readonly shadowDisc: Mesh;
  private readonly flightAura: Mesh;
  private readonly flightAuraMat: StandardMaterial;
  private readonly customParent: TransformNode;
  private customHandle: CustomAvatarHandle | null = null;
  private customLoadStarted = false;
  private customLoadToken = 0;
  private visible = false;
  private source: AvatarSource = "procedural";
  private disposed = false;
  private walkPhase = 0;
  private elapsed = 0;
  private currentYaw = 0;

  constructor(scene: Scene) {
    this.scene = scene;
    this.root = new TransformNode("PLAYER_AVATAR_ROOT", scene);
    this.bodyTilt = new TransformNode("PLAYER_AVATAR_TILT", scene);
    this.bodyTilt.parent = this.root;
    this.customParent = new TransformNode("PLAYER_AVATAR_CUSTOM_PARENT", scene);
    this.customParent.parent = this.root;
    this.customParent.setEnabled(false);
    setActiveAvatarSource("procedural");

    const skinMat = makeMat(scene, "AVATAR_SKIN", new Color3(0.95, 0.79, 0.68), 0.78);
    const hairMat = makeMat(scene, "AVATAR_HAIR", new Color3(0.10, 0.09, 0.11), 0.85);
    const uniformBlue = makeMat(scene, "AVATAR_UNIFORM_BLUE", new Color3(0.11, 0.38, 0.74), 0.74);
    const uniformWhite = makeMat(scene, "AVATAR_UNIFORM_WHITE", new Color3(0.94, 0.95, 0.97), 0.70);
    const navyMat = makeMat(scene, "AVATAR_NAVY", new Color3(0.11, 0.16, 0.27), 0.76);
    const bagMat = makeMat(scene, "AVATAR_BAG", new Color3(0.20, 0.24, 0.32), 0.80);
    const amberMat = makeMat(scene, "AVATAR_AMBER", new Color3(0.86, 0.60, 0.22), 0.55);
    const shoeSole = makeMat(scene, "AVATAR_SHOE_SOLE", new Color3(0.22, 0.24, 0.28), 0.78);
    const eyeMat = makeMat(scene, "AVATAR_EYE", new Color3(0.08, 0.08, 0.10), 0.30);

    // Subtle ground contact shadow disc beneath feet
    const shadowMat = makeMat(scene, "AVATAR_SHADOW_MAT", new Color3(0.04, 0.05, 0.07), 1.0, 0.28);
    this.shadowDisc = MeshBuilder.CreateDisc("AVATAR_SHADOW", { radius: 0.34, tessellation: 18 }, scene);
    this.shadowDisc.rotation.x = Math.PI * 0.5;
    this.shadowDisc.position.y = 0.025;
    this.shadowDisc.material = shadowMat;
    this.shadowDisc.isPickable = false;
    this.shadowDisc.checkCollisions = false;
    this.shadowDisc.parent = this.root;

    // Subtle pulsing sky-blue wind ring beneath sneakers ONLY during flight mode!
    this.flightAuraMat = makeMat(scene, "AVATAR_FLIGHT_AURA_MAT", new Color3(0.45, 0.80, 1.0), 1.0, 0.45);
    this.flightAura = MeshBuilder.CreateTorus("AVATAR_FLIGHT_AURA", { diameter: 0.72, thickness: 0.04, tessellation: 24 }, scene);
    this.flightAura.position.y = -0.02;
    this.flightAura.material = this.flightAuraMat;
    this.flightAura.isPickable = false;
    this.flightAura.checkCollisions = false;
    this.flightAura.setEnabled(false);
    this.flightAura.parent = this.root;

    // Legs (hip pivot at y = 0.80)
    const buildLeg = (side: -1 | 1): TransformNode => {
      const pivot = new TransformNode(`AVATAR_LEG_${side}`, scene);
      pivot.parent = this.bodyTilt;
      pivot.position.set(side * 0.105, 0.80, 0);

      const pant = MeshBuilder.CreateBox(`AVATAR_PANT_${side}`, { width: 0.155, height: 0.68, depth: 0.165 }, scene);
      pant.position.y = -0.34;
      pant.material = navyMat;
      pant.isPickable = false;
      pant.parent = pivot;

      const stripe = MeshBuilder.CreateBox(`AVATAR_STRIPE_${side}`, { width: 0.025, height: 0.66, depth: 0.03 }, scene);
      stripe.position.set(side * 0.075, -0.33, 0);
      stripe.material = uniformWhite;
      stripe.isPickable = false;
      stripe.parent = pivot;

      const shoe = MeshBuilder.CreateBox(`AVATAR_SHOE_${side}`, { width: 0.15, height: 0.10, depth: 0.24 }, scene);
      shoe.position.set(0, -0.73, 0.035);
      shoe.material = uniformWhite;
      shoe.isPickable = false;
      shoe.parent = pivot;

      const sole = MeshBuilder.CreateBox(`AVATAR_SOLE_${side}`, { width: 0.155, height: 0.032, depth: 0.25 }, scene);
      sole.position.set(0, -0.785, 0.035);
      sole.material = shoeSole;
      sole.isPickable = false;
      sole.parent = pivot;

      return pivot;
    };
    this.leftLegPivot = buildLeg(-1);
    this.rightLegPivot = buildLeg(1);

    // Torso (school uniform white chest & royal-blue lower jacket!)
    const lowerTorso = MeshBuilder.CreateBox("AVATAR_TORSO_LOWER", { width: 0.39, height: 0.30, depth: 0.22 }, scene);
    lowerTorso.position.y = 0.95;
    lowerTorso.material = uniformBlue;
    lowerTorso.isPickable = false;
    lowerTorso.parent = this.bodyTilt;

    const upperTorso = MeshBuilder.CreateBox("AVATAR_TORSO_UPPER", { width: 0.41, height: 0.28, depth: 0.23 }, scene);
    upperTorso.position.y = 1.21;
    upperTorso.material = uniformWhite;
    upperTorso.isPickable = false;
    upperTorso.parent = this.bodyTilt;

    const chestBand = MeshBuilder.CreateBox("AVATAR_CHEST_BAND", { width: 0.415, height: 0.045, depth: 0.236 }, scene);
    chestBand.position.y = 1.11;
    chestBand.material = navyMat;
    chestBand.isPickable = false;
    chestBand.parent = this.bodyTilt;

    const collar = MeshBuilder.CreateBox("AVATAR_COLLAR", { width: 0.21, height: 0.06, depth: 0.19 }, scene);
    collar.position.y = 1.37;
    collar.material = navyMat;
    collar.isPickable = false;
    collar.parent = this.bodyTilt;

    // Tiny school crest badge on front-left chest
    const crest = MeshBuilder.CreateDisc("AVATAR_CREST", { radius: 0.032, tessellation: 12 }, scene);
    crest.position.set(-0.10, 1.24, 0.12);
    crest.rotation.y = Math.PI;
    crest.material = uniformBlue;
    crest.isPickable = false;
    crest.parent = this.bodyTilt;

    // Backpack (seen clearly in third-person trailing camera!)
    const pack = MeshBuilder.CreateBox("AVATAR_BACKPACK", { width: 0.31, height: 0.40, depth: 0.16 }, scene);
    pack.position.set(0, 1.13, -0.18);
    pack.material = bagMat;
    pack.isPickable = false;
    pack.parent = this.bodyTilt;

    const pocket = MeshBuilder.CreateBox("AVATAR_BACKPACK_POCKET", { width: 0.25, height: 0.15, depth: 0.05 }, scene);
    pocket.position.set(0, 1.03, -0.27);
    pocket.material = navyMat;
    pocket.isPickable = false;
    pocket.parent = this.bodyTilt;

    const zipAccent = MeshBuilder.CreateBox("AVATAR_BACKPACK_TRIM", { width: 0.24, height: 0.025, depth: 0.02 }, scene);
    zipAccent.position.set(0, 1.20, -0.265);
    zipAccent.material = amberMat;
    zipAccent.isPickable = false;
    zipAccent.parent = this.bodyTilt;

    // Slim navy shoulder straps wrapping backpack onto school uniform jacket
    for (const side of [-1, 1] as const) {
      const strap = MeshBuilder.CreateBox(`AVATAR_STRAP_${side}`, { width: 0.042, height: 0.34, depth: 0.035 }, scene);
      strap.position.set(side * 0.11, 1.22, -0.105);
      strap.material = bagMat;
      strap.isPickable = false;
      strap.parent = this.bodyTilt;
    }

    // Soft shoulder caps rounding uniform silhouette
    for (const side of [-1, 1] as const) {
      const cap = MeshBuilder.CreateSphere(`AVATAR_SHOULDER_${side}`, { diameter: 0.145, segments: 8 }, scene);
      cap.position.set(side * 0.22, 1.30, 0);
      cap.material = uniformWhite;
      cap.isPickable = false;
      cap.parent = this.bodyTilt;
    }

    // Arms (shoulder pivot at y = 1.31)
    const buildArm = (side: -1 | 1): TransformNode => {
      const pivot = new TransformNode(`AVATAR_ARM_${side}`, scene);
      pivot.parent = this.bodyTilt;
      pivot.position.set(side * 0.26, 1.31, 0);

      const sleeve = MeshBuilder.CreateBox(`AVATAR_SLEEVE_${side}`, { width: 0.12, height: 0.28, depth: 0.13 }, scene);
      sleeve.position.y = -0.11;
      sleeve.material = uniformBlue;
      sleeve.isPickable = false;
      sleeve.parent = pivot;

      const cuff = MeshBuilder.CreateBox(`AVATAR_CUFF_${side}`, { width: 0.124, height: 0.04, depth: 0.134 }, scene);
      cuff.position.y = -0.25;
      cuff.material = uniformWhite;
      cuff.isPickable = false;
      cuff.parent = pivot;

      const forearm = MeshBuilder.CreateBox(`AVATAR_FOREARM_${side}`, { width: 0.098, height: 0.25, depth: 0.105 }, scene);
      forearm.position.y = -0.37;
      forearm.material = skinMat;
      forearm.isPickable = false;
      forearm.parent = pivot;

      return pivot;
    };
    this.leftArmPivot = buildArm(-1);
    this.rightArmPivot = buildArm(1);

    // Head + sculpted dark hair + eyes
    this.headGroup = new TransformNode("AVATAR_HEAD_GROUP", scene);
    this.headGroup.parent = this.bodyTilt;
    this.headGroup.position.set(0, 1.40, 0);

    const neck = MeshBuilder.CreateCylinder("AVATAR_NECK", { height: 0.09, diameter: 0.11, tessellation: 10 }, scene);
    neck.position.y = 0.02;
    neck.material = skinMat;
    neck.isPickable = false;
    neck.parent = this.headGroup;

    const head = MeshBuilder.CreateSphere("AVATAR_HEAD", { diameter: 0.28, segments: 12 }, scene);
    head.position.y = 0.17;
    head.material = skinMat;
    head.isPickable = false;
    head.parent = this.headGroup;

    const hairTop = MeshBuilder.CreateSphere("AVATAR_HAIR_TOP", { diameterX: 0.30, diameterY: 0.24, diameterZ: 0.30, segments: 12 }, scene);
    hairTop.position.set(0, 0.22, -0.02);
    hairTop.material = hairMat;
    hairTop.isPickable = false;
    hairTop.parent = this.headGroup;

    const hairBack = MeshBuilder.CreateBox("AVATAR_HAIR_BACK", { width: 0.27, height: 0.16, depth: 0.10 }, scene);
    hairBack.position.set(0, 0.13, -0.11);
    hairBack.material = hairMat;
    hairBack.isPickable = false;
    hairBack.parent = this.headGroup;

    for (const side of [-1, 1] as const) {
      const eye = MeshBuilder.CreateSphere(`AVATAR_EYE_${side}`, { diameter: 0.028, segments: 6 }, scene);
      eye.position.set(side * 0.055, 0.165, 0.125);
      eye.material = eyeMat;
      eye.isPickable = false;
      eye.parent = this.headGroup;
    }

    this.root.setEnabled(false);
  }

  getSource(): AvatarSource {
    return this.source;
  }

  setVisible(visible: boolean): void {
    this.visible = visible;
    this.root.setEnabled(visible);
    if (visible) this.ensureCustomAvatarLoaded();
  }

  private ensureCustomAvatarLoaded(): void {
    if (this.disposed || this.customLoadStarted || this.customHandle) return;
    const manifest = getAvatarSlotManifest();
    if (!manifest.hasCustomAvatar) return;
    this.customLoadStarted = true;
    const token = ++this.customLoadToken;
    void this.loadCustomAvatarAsync(manifest.avatarSlot, token);
  }

  private async loadCustomAvatarAsync(slot: AvatarSlotConfig, token: number): Promise<void> {
    try {
      const handle = await loadCustomAvatar(this.scene, { parent: this.customParent, slot });
      if (this.disposed || token !== this.customLoadToken) {
        handle.dispose();
        return;
      }
      this.customHandle = handle;
      this.source = "custom";
      setActiveAvatarSource("custom");
      // Hide the procedural body so 1P/3P switching can never show double avatars.
      this.bodyTilt.setEnabled(false);
      this.customParent.setEnabled(true);
      handle.setEnabled(true);
      // Re-check visibility after the async load completes.
      this.root.setEnabled(this.visible);
    } catch (err) {
      if (this.disposed || token !== this.customLoadToken) return;
      this.customHandle = null;
      this.source = "procedural";
      setActiveAvatarSource("procedural");
      this.bodyTilt.setEnabled(true);
      this.customParent.setEnabled(false);
      if (typeof console !== "undefined") {
        console.warn(
          "[avatar] custom avatar unavailable, keeping procedural avatar:",
          err instanceof Error ? err.message : String(err),
        );
      }
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.customLoadToken++;
    if (this.customHandle) {
      this.customHandle.dispose();
      this.customHandle = null;
    }
    if (this.source === "custom") {
      this.source = "procedural";
      setActiveAvatarSource("procedural");
    }
    this.root.dispose(false, true);
  }

  update(dt: number, x: number, y: number, z: number, groundY: number, state: AvatarAnimState): void {
    this.elapsed += Math.min(Math.max(dt, 0), 0.1);
    this.root.position.set(x, y, z);

    // Smooth yaw turn toward target facing direction
    let diff = state.facingYaw - this.currentYaw;
    while (diff > Math.PI) diff -= Math.PI * 2;
    while (diff < -Math.PI) diff += Math.PI * 2;
    this.currentYaw += diff * Math.min(1, dt * 14);
    this.root.rotation.y = this.currentYaw;

    // Ground contact shadow shrinks gently with altitude above terrain
    const alt = Math.max(0, y - groundY);
    const shScale = Math.max(0.28, 1.0 - alt * 0.06);
    this.shadowDisc.position.y = -alt + 0.03;
    this.shadowDisc.scaling.set(shScale, 1, shScale);
    this.shadowDisc.setEnabled(alt < 12.0);
    this.flightAura.setEnabled(state.flying);
    if (state.flying) {
      const p = 0.5 + 0.5 * Math.sin(this.elapsed * 5.2);
      const sc = 0.92 + p * 0.18;
      this.flightAura.scaling.set(sc, 1.0, sc);
      this.flightAuraMat.alpha = 0.25 + p * 0.30;
    }

    if (this.customHandle) {
      this.customHandle.update(Math.min(Math.max(dt, 0), 0.1), state);
      return;
    }

    if (state.flying) {
      const hover = Math.sin(this.elapsed * 3.6) * 0.04;
      const flyTilt = state.speed > 0.6 ? (state.sprinting ? 0.34 : 0.22) : 0.06;
      this.bodyTilt.rotation.x += (flyTilt - this.bodyTilt.rotation.x) * Math.min(1, dt * 9);
      this.bodyTilt.position.y = hover;
      this.leftArmPivot.rotation.x = -0.35 + Math.sin(this.elapsed * 4.2) * 0.08;
      this.rightArmPivot.rotation.x = -0.35 - Math.sin(this.elapsed * 4.2) * 0.08;
      this.leftArmPivot.rotation.z = -0.26;
      this.rightArmPivot.rotation.z = 0.26;
      this.leftLegPivot.rotation.x = 0.22 + Math.sin(this.elapsed * 3.2) * 0.07;
      this.rightLegPivot.rotation.x = 0.14 - Math.sin(this.elapsed * 3.2) * 0.07;
      return;
    }

    // Walking / sprinting / idle / jump pose
    this.bodyTilt.rotation.x += ((state.sprinting && state.speed > 0.5 ? 0.08 : 0) - this.bodyTilt.rotation.x) * Math.min(1, dt * 10);
    this.leftArmPivot.rotation.z = 0;
    this.rightArmPivot.rotation.z = 0;

    if (!state.grounded) {
      this.bodyTilt.position.y = 0;
      this.leftArmPivot.rotation.x = -0.55;
      this.rightArmPivot.rotation.x = 0.35;
      this.leftLegPivot.rotation.x = -0.30;
      this.rightLegPivot.rotation.x = 0.26;
      return;
    }

    if (state.speed > 0.25) {
      const freq = state.sprinting ? 12.0 : 8.4;
      this.walkPhase += dt * freq;
      const amp = state.sprinting ? 0.68 : 0.48;
      const swing = Math.sin(this.walkPhase) * amp;
      this.leftLegPivot.rotation.x = swing;
      this.rightLegPivot.rotation.x = -swing;
      this.leftArmPivot.rotation.x = -swing * 0.92;
      this.rightArmPivot.rotation.x = swing * 0.92;
      this.bodyTilt.position.y = Math.abs(Math.sin(this.walkPhase)) * (state.sprinting ? 0.055 : 0.032);
    } else {
      const breath = Math.sin(this.elapsed * 2.2) * 0.014;
      this.bodyTilt.position.y = breath;
      this.leftLegPivot.rotation.x *= Math.max(0, 1 - dt * 12);
      this.rightLegPivot.rotation.x *= Math.max(0, 1 - dt * 12);
      this.leftArmPivot.rotation.x *= Math.max(0, 1 - dt * 12);
      this.rightArmPivot.rotation.x *= Math.max(0, 1 - dt * 12);
    }
  }
}
