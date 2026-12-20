import {
  Color4,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  ParticleSystem,
  Scene,
  StandardMaterial,
  Color3,
  Vector3,
} from "@babylonjs/core";
import { INTERIORS } from "./interiors";
import { blenderToBabylon } from "../world/coords";

function createSoftDotTexture(scene: Scene): DynamicTexture {
  const size = 32;
  const tex = new DynamicTexture("FX_SOFT_DOT", { width: size, height: size }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const grad = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.45, "rgba(255,255,255,0.55)");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
}

export class AmbientCampusFx {
  private readonly particles: ParticleSystem[] = [];
  private readonly beacons: Mesh[] = [];
  private readonly beaconMat: StandardMaterial;
  private enabled = true;
  private inInterior = false;
  private elapsed = 0;

  constructor(scene: Scene) {
    const dotTex = createSoftDotTexture(scene);

    // 1. Subtle micro-fountain mist rising from 4 central reflecting pool nozzles (1.5 +/- 1.2, -64.0 +/- 2.15)
    for (const [bx, by] of [
      [0.3, -66.15],
      [2.7, -66.15],
      [0.3, -61.85],
      [2.7, -61.85],
    ]) {
      const ps = new ParticleSystem(`FX_FOUNTAIN_${bx}_${by}`, 28, scene);
      ps.particleTexture = dotTex;
      ps.emitter = blenderToBabylon([bx, by, 0.14]);
      ps.minEmitBox = new Vector3(-0.04, 0, -0.04);
      ps.maxEmitBox = new Vector3(0.04, 0, 0.04);
      ps.color1 = new Color4(0.92, 0.97, 1.0, 0.42);
      ps.color2 = new Color4(0.84, 0.94, 1.0, 0.25);
      ps.colorDead = new Color4(0.9, 0.95, 1.0, 0.0);
      ps.minSize = 0.06;
      ps.maxSize = 0.18;
      ps.minLifeTime = 0.55;
      ps.maxLifeTime = 0.95;
      ps.emitRate = 24;
      ps.gravity = new Vector3(0, -3.2, 0);
      ps.direction1 = new Vector3(-0.18, 1.9, -0.18);
      ps.direction2 = new Vector3(0.18, 2.35, 0.18);
      ps.minEmitPower = 0.9;
      ps.maxEmitPower = 1.2;
      ps.updateSpeed = 0.016;
      ps.start();
      this.particles.push(ps);
    }

    // 2. Soft sunlit floating breeze motes across campus plaza & boulevard
    const breeze = new ParticleSystem("FX_CAMPUS_BREEZE", 90, scene);
    breeze.particleTexture = dotTex;
    breeze.emitter = blenderToBabylon([8.0, -24.0, 2.8]);
    breeze.minEmitBox = new Vector3(-34, -1.8, -42);
    breeze.maxEmitBox = new Vector3(34, 4.5, 42);
    breeze.color1 = new Color4(1.0, 0.98, 0.88, 0.28);
    breeze.color2 = new Color4(0.88, 0.96, 0.82, 0.20);
    breeze.colorDead = new Color4(1.0, 0.98, 0.90, 0.0);
    breeze.minSize = 0.05;
    breeze.maxSize = 0.12;
    breeze.minLifeTime = 4.5;
    breeze.maxLifeTime = 8.0;
    breeze.emitRate = 12;
    breeze.direction1 = new Vector3(-0.45, -0.05, 0.25);
    breeze.direction2 = new Vector3(0.25, 0.20, -0.25);
    breeze.minEmitPower = 0.35;
    breeze.maxEmitPower = 0.85;
    breeze.start();
    this.particles.push(breeze);

    // 3. Soft pulsing warm-gold ground beacons at the 4 enterable interior doors!
    this.beaconMat = new StandardMaterial("MAT_DOOR_BEACON", scene);
    this.beaconMat.disableLighting = true;
    this.beaconMat.emissiveColor = new Color3(0.95, 0.68, 0.28);
    this.beaconMat.alpha = 0.48;
    this.beaconMat.backFaceCulling = false;

    for (const def of INTERIORS) {
      const ring = MeshBuilder.CreateTorus(
        `DOOR_MARKER_${def.id}`,
        { diameter: 2.1, thickness: 0.09, tessellation: 32 },
        scene,
      );
      const pos = blenderToBabylon([def.exteriorDoor[0], def.exteriorDoor[1], def.exteriorDoor[2] + 0.09]);
      ring.position.copyFrom(pos);
      ring.material = this.beaconMat;
      ring.isPickable = false;
      ring.checkCollisions = false;
      this.beacons.push(ring);
    }
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
    this.syncVisibility();
  }

  setInInterior(inInterior: boolean): void {
    this.inInterior = inInterior;
    this.syncVisibility();
  }

  private syncVisibility(): void {
    const showParticles = this.enabled && !this.inInterior;
    for (const ps of this.particles) {
      if (showParticles) ps.start();
      else ps.stop();
    }
    for (const ring of this.beacons) {
      ring.setEnabled(!this.inInterior);
    }
  }

  update(dt: number): void {
    if (this.inInterior) return;
    this.elapsed += Math.min(Math.max(dt, 0), 0.1);
    const pulse = 0.5 + 0.5 * Math.sin(this.elapsed * 3.0);
    this.beaconMat.alpha = 0.28 + pulse * 0.34;
    const sc = 0.94 + pulse * 0.12;
    for (const ring of this.beacons) {
      ring.scaling.set(sc, 1.0, sc);
    }
  }
}
