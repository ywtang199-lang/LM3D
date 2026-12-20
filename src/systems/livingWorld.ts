import {
  Color3,
  Color4,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  ParticleSystem,
  Scene,
  StandardMaterial,
  TransformNode,
  Vector3,
} from "@babylonjs/core";
import { blenderToBabylon } from "../world/coords";

interface KoiAgent {
  root: TransformNode;
  tail: Mesh;
  cx: number;
  cy: number;
  rx: number;
  ry: number;
  speed: number;
  phase: number;
  wobble: number;
}

function createSoftParticleTex(scene: Scene): DynamicTexture {
  const tex = new DynamicTexture("FX_LIVING_DOT", { width: 32, height: 32 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const grad = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.55, "rgba(255,255,255,0.55)");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 32, 32);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
}

export class LivingWorldFx {
  private readonly koi: KoiAgent[] = [];
  private readonly particles: ParticleSystem[] = [];
  private readonly koiGroup: TransformNode;
  private particlesEnabled = true;
  private inInterior = false;
  private elapsed = 0;

  constructor(scene: Scene) {
    this.koiGroup = new TransformNode("LIVING_MORNING_POND_KOI", scene);

    const palette = [
      new Color3(0.92, 0.30, 0.14), // vermilion koi
      new Color3(0.96, 0.62, 0.18), // golden koi
      new Color3(0.95, 0.91, 0.84), // pearl-white kohaku
      new Color3(0.86, 0.22, 0.16), // crimson koi
      new Color3(0.94, 0.44, 0.18), // tangerine koi
    ];

    const configs = [
      { cx: 4.8, cy: 43.8, rx: 2.3, ry: 3.1, speed: 0.38, phase: 0.2, scale: 1.05 },
      { cx: 5.5, cy: 46.2, rx: 2.0, ry: 2.4, speed: -0.32, phase: 2.1, scale: 0.92 },
      { cx: 3.8, cy: 45.2, rx: 1.6, ry: 3.3, speed: 0.44, phase: 3.9, scale: 0.88 },
      { cx: 6.1, cy: 42.6, rx: 1.7, ry: 2.0, speed: -0.41, phase: 5.0, scale: 0.96 },
      { cx: 4.4, cy: 47.4, rx: 1.9, ry: 1.8, speed: 0.35, phase: 1.4, scale: 0.84 },
    ];

    configs.forEach((cfg, i) => {
      const mat = new StandardMaterial(`MAT_KOI_${i}`, scene);
      mat.diffuseColor = palette[i % palette.length];
      mat.emissiveColor = palette[i % palette.length].scale(0.18);
      mat.specularColor = new Color3(0.35, 0.35, 0.35);

      const root = new TransformNode(`KOI_${i}`, scene);
      root.parent = this.koiGroup;

      const body = MeshBuilder.CreateSphere(
        `KOI_BODY_${i}`,
        { diameterX: 0.16 * cfg.scale, diameterY: 0.08 * cfg.scale, diameterZ: 0.48 * cfg.scale, segments: 6 },
        scene,
      );
      body.material = mat;
      body.isPickable = false;
      body.parent = root;

      const tail = MeshBuilder.CreateDisc(
        `KOI_TAIL_${i}`,
        { radius: 0.13 * cfg.scale, tessellation: 3 },
        scene,
      );
      tail.scaling.set(0.55, 1.25, 1.0);
      tail.rotation.y = Math.PI * 0.5;
      tail.position.z = -0.25 * cfg.scale;
      tail.material = mat;
      tail.isPickable = false;
      tail.parent = root;
      const tailMat = mat;
      tailMat.backFaceCulling = false;

      this.koi.push({
        root,
        tail,
        cx: cfg.cx,
        cy: cfg.cy,
        rx: cfg.rx,
        ry: cfg.ry,
        speed: cfg.speed,
        phase: cfg.phase,
        wobble: i * 1.17,
      });
    });

    const tex = createSoftParticleTex(scene);

    // Subtle blossom petals drifting across Deer Pavilion Garden (鹿苑花园)
    const petals = new ParticleSystem("FX_DEER_GARDEN_PETALS", 48, scene);
    petals.particleTexture = tex;
    petals.emitter = blenderToBabylon([90.0, -32.0, 3.8]);
    petals.minEmitBox = new Vector3(-7.5, -0.5, -9.0);
    petals.maxEmitBox = new Vector3(7.5, 2.5, 9.0);
    petals.color1 = new Color4(0.98, 0.72, 0.78, 0.55);
    petals.color2 = new Color4(0.95, 0.88, 0.74, 0.45);
    petals.colorDead = new Color4(0.98, 0.76, 0.80, 0.0);
    petals.minSize = 0.05;
    petals.maxSize = 0.11;
    petals.minLifeTime = 4.2;
    petals.maxLifeTime = 7.4;
    petals.emitRate = 7;
    petals.gravity = new Vector3(0, -0.08, 0);
    petals.direction1 = new Vector3(-0.35, -0.25, 0.25);
    petals.direction2 = new Vector3(0.30, -0.08, -0.25);
    petals.minEmitPower = 0.3;
    petals.maxEmitPower = 0.7;
    petals.start();
    this.particles.push(petals);

    // Fine waterfall splash mist at Morning Pond (晨池) north rockery edge
    const wfMist = new ParticleSystem("FX_MORNING_POND_MIST", 32, scene);
    wfMist.particleTexture = tex;
    wfMist.emitter = blenderToBabylon([5.0, 50.6, 0.35]);
    wfMist.minEmitBox = new Vector3(-1.3, 0, -0.25);
    wfMist.maxEmitBox = new Vector3(1.3, 0.45, 0.25);
    wfMist.color1 = new Color4(0.92, 0.97, 1.0, 0.34);
    wfMist.color2 = new Color4(0.84, 0.94, 0.98, 0.20);
    wfMist.colorDead = new Color4(0.9, 0.95, 1.0, 0.0);
    wfMist.minSize = 0.16;
    wfMist.maxSize = 0.42;
    wfMist.minLifeTime = 0.9;
    wfMist.maxLifeTime = 1.6;
    wfMist.emitRate = 18;
    wfMist.gravity = new Vector3(0, -0.35, 0);
    wfMist.direction1 = new Vector3(-0.25, 0.35, 0.15);
    wfMist.direction2 = new Vector3(0.25, 0.65, 0.45);
    wfMist.minEmitPower = 0.35;
    wfMist.maxEmitPower = 0.65;
    wfMist.start();
    this.particles.push(wfMist);

    this.update(0);
  }

  setEnabled(enabled: boolean): void {
    this.particlesEnabled = enabled;
    this.syncVisibility();
  }

  setInInterior(inInterior: boolean): void {
    this.inInterior = inInterior;
    this.syncVisibility();
  }

  private syncVisibility(): void {
    this.koiGroup.setEnabled(!this.inInterior);
    const showPs = this.particlesEnabled && !this.inInterior;
    for (const ps of this.particles) {
      if (showPs) ps.start();
      else ps.stop();
    }
  }

  update(dt: number): void {
    if (this.inInterior) return;
    this.elapsed += Math.min(Math.max(dt, 0), 0.1);

    for (const k of this.koi) {
      const a = this.elapsed * k.speed + k.phase;
      const bx = k.cx + Math.cos(a) * k.rx;
      const by = k.cy + Math.sin(a) * k.ry + Math.sin(a * 2.0) * 0.35;
      const vx = -Math.sin(a) * k.rx * k.speed;
      const vy = (Math.cos(a) * k.ry + 0.7 * Math.cos(a * 2.0)) * k.speed;

      // Water surface of morningPond is z=0.12; float koi cleanly just beneath surface ripple
      const pos = blenderToBabylon([bx, by, 0.115]);
      const ahead = blenderToBabylon([bx + vx * 0.1, by + vy * 0.1, 0.115]);
      k.root.position.copyFrom(pos);
      k.root.rotation.y = Math.atan2(ahead.x - pos.x, ahead.z - pos.z);
      k.tail.rotation.y = Math.PI * 0.5 + Math.sin(this.elapsed * 8.5 + k.wobble) * 0.38;
    }
  }
}
