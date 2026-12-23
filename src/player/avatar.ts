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
import {
  evaluateStudentGait,
  evaluateStudentIdlePose,
  getStudentCharacterKit,
  type StudentCharacterRig,
  type StudentGaitPose,
} from "./studentCharacterKit";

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

function lerpPose(a: StudentGaitPose, b: StudentGaitPose, t: number): StudentGaitPose {
  const k = Math.max(0, Math.min(1, t));
  const l = (x: number, y: number): number => x + (y - x) * k;
  return {
    bobY: l(a.bobY, b.bobY),
    torsoPitch: l(a.torsoPitch, b.torsoPitch),
    torsoTwist: l(a.torsoTwist, b.torsoTwist),
    headPitch: l(a.headPitch, b.headPitch),
    hipL: l(a.hipL, b.hipL),
    hipR: l(a.hipR, b.hipR),
    kneeL: l(a.kneeL, b.kneeL),
    kneeR: l(a.kneeR, b.kneeR),
    armPitchL: l(a.armPitchL, b.armPitchL),
    armPitchR: l(a.armPitchR, b.armPitchR),
    armAbductL: l(a.armAbductL, b.armAbductL),
    armAbductR: l(a.armAbductR, b.armAbductR),
    elbowL: l(a.elbowL, b.elbowL),
    elbowR: l(a.elbowR, b.elbowR),
    ponytailPitch: l(a.ponytailPitch, b.ponytailPitch),
  };
}

/**
 * Anatomically sculpted student avatar dressed in authentic Lushan Meixihu HS uniform:
 * matte warm-white raglan upper + deep navy 16° V-stripe jacket with sky-blue twin piping,
 * embroidered left-chest school crest, twin-striped navy tracksuit trousers, EVA running shoes,
 * and a contoured canvas backpack using shared PBR fabric/skin/hair materials.
 *
 * Optionally swaps to a user-supplied runtime GLB (custom_models/student_avatar.glb)
 * on first third-person visibility while keeping the procedural character as fallback.
 */
export class StudentAvatar {
  readonly root: TransformNode;
  private readonly scene: Scene;
  private readonly proceduralParent: TransformNode;
  private readonly rig: StudentCharacterRig;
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
  private runBlend = 0;
  private moveBlend = 0;
  private wasGrounded = true;
  private landTimer = 0;
  private currentPose: StudentGaitPose;

  constructor(scene: Scene) {
    this.scene = scene;
    this.root = new TransformNode("PLAYER_AVATAR_ROOT", scene);
    this.proceduralParent = new TransformNode("PLAYER_AVATAR_PROCEDURAL_PARENT", scene);
    this.proceduralParent.parent = this.root;
    this.customParent = new TransformNode("PLAYER_AVATAR_CUSTOM_PARENT", scene);
    this.customParent.parent = this.root;
    this.customParent.setEnabled(false);
    setActiveAvatarSource("procedural");

    const kit = getStudentCharacterKit(scene);
    this.rig = kit.buildHeroRig(this.proceduralParent, {
      namePrefix: "PLAYER_AVATAR",
      uniform: "A",
      hair: "short",
      backpack: true,
      scale: 1.0,
    });
    this.currentPose = evaluateStudentIdlePose(0);
    this.rig.applyPose(this.currentPose);

    // Subtle pulsing sky-blue wind ring beneath sneakers ONLY during flight mode!
    this.flightAuraMat = makeMat(scene, "AVATAR_FLIGHT_AURA_MAT", new Color3(0.45, 0.80, 1.0), 1.0, 0.45);
    this.flightAura = MeshBuilder.CreateTorus(
      "AVATAR_FLIGHT_AURA",
      { diameter: 0.72, thickness: 0.04, tessellation: 24 },
      scene,
    );
    this.flightAura.position.y = -0.02;
    this.flightAura.material = this.flightAuraMat;
    this.flightAura.isPickable = false;
    this.flightAura.checkCollisions = false;
    this.flightAura.setEnabled(false);
    this.flightAura.parent = this.root;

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
      this.proceduralParent.setEnabled(false);
      this.customParent.setEnabled(true);
      handle.setEnabled(true);
      // Re-check visibility after the async load completes.
      this.root.setEnabled(this.visible);
    } catch (err) {
      if (this.disposed || token !== this.customLoadToken) return;
      this.customHandle = null;
      this.source = "procedural";
      setActiveAvatarSource("procedural");
      this.proceduralParent.setEnabled(true);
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
    // Keep shared StudentCharacterKit PBR materials/textures alive for livingWorld NPCs.
    this.flightAuraMat.dispose();
    this.root.dispose(false, false);
  }

  update(dt: number, x: number, y: number, z: number, groundY: number, state: AvatarAnimState): void {
    const step = Math.min(Math.max(dt, 0), 0.1);
    this.elapsed += step;
    this.root.position.set(x, y, z);

    // Smooth yaw turn toward target facing direction
    let diff = state.facingYaw - this.currentYaw;
    while (diff > Math.PI) diff -= Math.PI * 2;
    while (diff < -Math.PI) diff += Math.PI * 2;
    this.currentYaw += diff * Math.min(1, step * 14);
    this.root.rotation.y = this.currentYaw;

    // Ground contact shadow shrinks gently with altitude above terrain
    const alt = Math.max(0, y - groundY);
    const shScale = Math.max(0.28, 1.0 - alt * 0.06);
    if (this.rig.shadowDisc) {
      this.rig.shadowDisc.position.y = -alt + 0.03;
      this.rig.shadowDisc.scaling.set(shScale, 1, shScale);
      this.rig.shadowDisc.setEnabled(alt < 12.0 && !this.customHandle);
    }
    this.flightAura.setEnabled(state.flying);
    if (state.flying) {
      const p = 0.5 + 0.5 * Math.sin(this.elapsed * 5.2);
      const sc = 0.92 + p * 0.18;
      this.flightAura.scaling.set(sc, 1.0, sc);
      this.flightAuraMat.alpha = 0.25 + p * 0.30;
    }

    if (this.customHandle) {
      this.customHandle.update(step, state);
      return;
    }

    let targetPose: StudentGaitPose;

    if (state.flying) {
      const hover = Math.sin(this.elapsed * 3.4) * 0.035;
      const cruising = state.speed > 0.6;
      const flyTilt = cruising ? (state.sprinting ? 0.34 : 0.22) : 0.06;
      targetPose = {
        bobY: hover,
        torsoPitch: flyTilt,
        torsoTwist: Math.sin(this.elapsed * 1.4) * 0.02,
        headPitch: -flyTilt * 0.62,
        hipL: cruising ? 0.16 + Math.sin(this.elapsed * 3.2) * 0.06 : -0.08,
        hipR: cruising ? 0.28 - Math.sin(this.elapsed * 3.2) * 0.06 : 0.12,
        kneeL: cruising ? 0.44 : 0.24,
        kneeR: cruising ? 0.26 : 0.38,
        armPitchL: cruising ? 0.42 + Math.sin(this.elapsed * 4.0) * 0.06 : -0.18,
        armPitchR: cruising ? 0.42 - Math.sin(this.elapsed * 4.0) * 0.06 : -0.18,
        armAbductL: -0.26,
        armAbductR: 0.26,
        elbowL: -0.32,
        elbowR: -0.32,
        ponytailPitch: 0.38,
      };
      this.wasGrounded = false;
      this.landTimer = 0;
      this.currentPose = lerpPose(this.currentPose, targetPose, step * 9.0);
      this.rig.applyPose(this.currentPose);
      return;
    }

    if (!this.wasGrounded && state.grounded) {
      this.landTimer = 0.22;
    }
    this.wasGrounded = state.grounded;
    if (this.landTimer > 0) {
      this.landTimer = Math.max(0, this.landTimer - step);
    }

    if (!state.grounded) {
      targetPose = {
        bobY: 0.02,
        torsoPitch: 0.10,
        torsoTwist: 0.04,
        headPitch: -0.06,
        hipL: -0.58,
        hipR: 0.28,
        kneeL: 0.92,
        kneeR: 0.56,
        armPitchL: 0.28,
        armPitchR: -0.62,
        armAbductL: -0.18,
        armAbductR: 0.18,
        elbowL: -0.82,
        elbowR: -0.68,
        ponytailPitch: 0.28,
      };
      this.currentPose = lerpPose(this.currentPose, targetPose, step * 11.0);
      this.rig.applyPose(this.currentPose);
      return;
    }

    const moving = state.speed > 0.25;
    const moveTarget = moving ? 1.0 : 0.0;
    this.moveBlend += (moveTarget - this.moveBlend) * Math.min(1, step * 11.0);
    const runTarget = moving && state.sprinting ? 1.0 : 0.0;
    this.runBlend += (runTarget - this.runBlend) * Math.min(1, step * 8.0);

    if (moving) {
      const freq = 8.2 + this.runBlend * 3.2;
      this.walkPhase += step * freq;
    }
    const idlePose = evaluateStudentIdlePose(this.elapsed);
    const gaitPose = evaluateStudentGait(this.walkPhase, this.runBlend);
    targetPose = lerpPose(idlePose, gaitPose, this.moveBlend);

    // Subtle knee cushion on landing
    if (this.landTimer > 0) {
      const c = Math.sin((this.landTimer / 0.22) * Math.PI);
      targetPose = {
        ...targetPose,
        bobY: targetPose.bobY - c * 0.085,
        torsoPitch: targetPose.torsoPitch + c * 0.10,
        kneeL: Math.max(targetPose.kneeL, targetPose.kneeL + c * 0.34),
        kneeR: Math.max(targetPose.kneeR, targetPose.kneeR + c * 0.34),
      };
    }

    this.currentPose = lerpPose(this.currentPose, targetPose, step * 14.0);
    this.rig.applyPose(this.currentPose);
  }
}
