import {
  Color3,
  Color4,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  ParticleSystem,
  PBRMaterial,
  Scene,
  StandardMaterial,
  Texture,
  TransformNode,
  Vector3,
  VertexBuffer,
} from "@babylonjs/core";
import { blenderToBabylon } from "../world/coords";
import {
  evaluateStudentGait,
  getStudentCharacterKit,
  type HairStyle,
  type StudentCharacterRig,
  type UniformVariant,
} from "../player/studentCharacterKit";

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

interface WavingFlag {
  mesh: Mesh;
  basePositions: Float32Array;
  width: number;
  phase: number;
  speed: number;
  amp: number;
}

interface WalkingStudent {
  rig: StudentCharacterRig;
  mode: "line" | "oval";
  // Line patrol: (x0, y0) <-> (x1, y1) at ground z
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  z: number;
  // Oval jogging: center (x0, y0), straight half-len x1, radius y1
  speed: number;
  phase: number;
  strideFreq: number;
  runBlend: number;
}

function createLilyPadTexture(scene: Scene): DynamicTexture {
  const S = 256;
  const cx = S * 0.5;
  const cy = S * 0.5;
  const tex = new DynamicTexture("TEX_LILY_PAD_PBR", { width: S, height: S }, scene, true);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;

  // Center-to-edge fresh natural lotus-leaf emerald radial gradient with moist rim
  const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, cx);
  grad.addColorStop(0.0, "#639246");
  grad.addColorStop(0.20, "#477c3e");
  grad.addColorStop(0.65, "#366835");
  grad.addColorStop(0.90, "#28522a");
  grad.addColorStop(1.0, "#1e3f21");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, S, S);

  // Subtle organic mottling so the leaf surface never reads as a flat vector disc
  for (let i = 0; i < 18; i++) {
    const a = i * 2.39996;
    const dist = 20 + ((i * 38) % 84);
    const px = cx + Math.cos(a) * dist;
    const py = cy + Math.sin(a) * dist;
    const r = 20 + (i % 4) * 10;
    const blob = ctx.createRadialGradient(px, py, 2, px, py, r);
    blob.addColorStop(0, i % 2 === 0 ? "rgba(128,176,92,0.11)" : "rgba(22,48,24,0.12)");
    blob.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = blob;
    ctx.fillRect(px - r, py - r, r * 2, r * 2);
  }

  // Soft curved radial veins with subtle outer bifurcation (natural, anti-aliased, zero harsh spokes)
  ctx.lineCap = "round";
  const veinCount = 15;
  for (let i = 0; i < veinCount; i++) {
    const baseAngle = (i / veinCount) * Math.PI * 2 + Math.sin(i * 3.1) * 0.08;
    const bend = Math.sin(i * 1.9) * 0.14;
    const midR = cx * 0.50;
    const endR = cx * 0.90;
    const mx = cx + Math.cos(baseAngle + bend) * midR;
    const my = cy + Math.sin(baseAngle + bend) * midR;
    const ex = cx + Math.cos(baseAngle + bend * 0.45) * endR;
    const ey = cy + Math.sin(baseAngle + bend * 0.45) * endR;

    ctx.strokeStyle = i % 3 === 0 ? "rgba(148,192,108,0.34)" : "rgba(136,180,98,0.24)";
    ctx.lineWidth = i % 3 === 0 ? 2.6 : 1.9;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.quadraticCurveTo(mx, my, ex, ey);
    ctx.stroke();

    // Gentle Y-fork near outer margin
    const branchAngle = baseAngle + bend * 0.5 + (i % 2 === 0 ? 0.18 : -0.18);
    ctx.strokeStyle = "rgba(130,174,94,0.20)";
    ctx.lineWidth = 1.45;
    ctx.beginPath();
    ctx.moveTo(mx * 0.65 + ex * 0.35, my * 0.65 + ey * 0.35);
    ctx.lineTo(cx + Math.cos(branchAngle) * (cx * 0.93), cy + Math.sin(branchAngle) * (cx * 0.93));
    ctx.stroke();
  }

  // Tiny warm-sage petiole dimple at center
  const navel = ctx.createRadialGradient(cx, cy, 1, cx, cy, 11);
  navel.addColorStop(0, "rgba(162,198,112,0.44)");
  navel.addColorStop(1, "rgba(70,114,58,0)");
  ctx.fillStyle = navel;
  ctx.fillRect(cx - 12, cy - 12, 24, 24);

  tex.update(true);
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  return tex;
}

function createSoftShadowTex(scene: Scene): DynamicTexture {
  const tex = new DynamicTexture("FX_GROUND_SHADOW_DISC", { width: 32, height: 32 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  const grad = ctx.createRadialGradient(16, 16, 2, 16, 16, 15);
  grad.addColorStop(0, "rgba(10,14,22,0.52)");
  grad.addColorStop(0.55, "rgba(10,14,22,0.28)");
  grad.addColorStop(1, "rgba(10,14,22,0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 32, 32);
  tex.update(false);
  tex.hasAlpha = true;
  return tex;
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

function createStarPath(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  outerR: number,
  innerR: number,
  rotRad: number,
): void {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? outerR : innerR;
    const a = rotRad + (i * Math.PI) / 5 - Math.PI * 0.5;
    const x = cx + Math.cos(a) * r;
    const y = cy + Math.sin(a) * r;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
}

function makeFlagTexture(scene: Scene, kind: "china" | "blue" | "white"): DynamicTexture {
  const tex = new DynamicTexture(`TEX_FLAG_${kind}`, { width: 256, height: 170 }, scene, false);
  const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
  if (kind === "china") {
    ctx.fillStyle = "#c81d1d";
    ctx.fillRect(0, 0, 256, 170);
    ctx.fillStyle = "#ffda3b";
    // Hoist sits at u=1 (x=256) in Babylon ground coords looking north; pin 5 stars cleanly at the hoist edge!
    createStarPath(ctx, 210, 46, 22, 8.5, 0);
    ctx.fill();
    for (const [sx, sy, rot] of [
      [172, 22, -0.35],
      [158, 42, -0.65],
      [160, 68, -0.95],
      [176, 86, -1.25],
    ]) {
      createStarPath(ctx, sx, sy, 7.5, 3.0, rot);
      ctx.fill();
    }
  } else if (kind === "blue") {
    ctx.fillStyle = "#143764";
    ctx.fillRect(0, 0, 256, 170);
    ctx.strokeStyle = "#e8c468";
    ctx.lineWidth = 5;
    ctx.strokeRect(10, 10, 236, 150);
    ctx.beginPath();
    ctx.arc(128, 85, 36, 0, Math.PI * 2);
    ctx.strokeStyle = "#f4f7fb";
    ctx.lineWidth = 6;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(128, 85, 16, 0, Math.PI * 2);
    ctx.fillStyle = "#e8c468";
    ctx.fill();
  } else {
    ctx.fillStyle = "#f5f7fa";
    ctx.fillRect(0, 0, 256, 170);
    ctx.strokeStyle = "#1c4a82";
    ctx.lineWidth = 6;
    ctx.strokeRect(8, 8, 240, 154);
    ctx.beginPath();
    ctx.arc(128, 85, 38, 0, Math.PI * 2);
    ctx.fillStyle = "#1e5aa0";
    ctx.fill();
    ctx.beginPath();
    ctx.arc(128, 85, 22, 0, Math.PI * 2);
    ctx.fillStyle = "#f5f7fa";
    ctx.fill();
  }
  tex.update(false);
  return tex;
}

export class LivingWorldFx {
  private readonly koi: KoiAgent[] = [];
  private readonly flags: WavingFlag[] = [];
  private readonly students: WalkingStudent[] = [];
  private readonly particles: ParticleSystem[] = [];
  private readonly fireflies: ParticleSystem;
  private readonly koiGroup: TransformNode;
  private readonly flagGroup: TransformNode;
  private readonly lilyGroup: TransformNode;
  private readonly crowdGroup: TransformNode;
  private readonly vehicleGroup: TransformNode;
  private readonly lilyPadTex: DynamicTexture;
  private readonly lilyPadMat: PBRMaterial;
  private readonly lotusBlossomMat: PBRMaterial;
  private disposed = false;
  private particlesEnabled = true;
  private inInterior = false;
  private isDusk = false;
  private elapsed = 0;

  constructor(scene: Scene) {
    this.koiGroup = new TransformNode("LIVING_MORNING_POND_KOI", scene);
    this.flagGroup = new TransformNode("LIVING_WAVING_FLAGS", scene);
    this.lilyGroup = new TransformNode("LIVING_LILY_PADS", scene);
    this.crowdGroup = new TransformNode("LIVING_CAMPUS_STUDENTS", scene);
    this.vehicleGroup = new TransformNode("LIVING_ROADSIDE_VEHICLES", scene);

    // 1. Real-time vertex-animated waving flags atop the 3 south terrace flagpoles (field_flagpoles_sunset.webp!)
    const flagDefs: Array<{
      kind: "china" | "blue" | "white";
      polePos: [number, number, number];
      w: number;
      h: number;
      phase: number;
      speed: number;
    }> = [
      { kind: "blue", polePos: [-61.8, -52.5, 14.73], w: 1.85, h: 1.22, phase: 0.4, speed: 4.1 },
      { kind: "china", polePos: [-59.0, -52.5, 16.43], w: 2.35, h: 1.56, phase: 0.0, speed: 4.5 },
      { kind: "white", polePos: [-56.2, -52.5, 14.73], w: 1.85, h: 1.22, phase: 1.1, speed: 3.9 },
    ];

    for (const def of flagDefs) {
      const cloth = MeshBuilder.CreateGround(
        `WAVING_FLAG_${def.kind}`,
        { width: def.w, height: def.h, subdivisionsX: 14, subdivisionsY: 6, updatable: true },
        scene,
      );
      // Orient upright with hoist pinned at local x = 0, flying eastward (+X in Blender = -X in Babylon)
      cloth.rotation.x = Math.PI * 0.5;
      cloth.position.copyFrom(blenderToBabylon([def.polePos[0] + def.w * 0.5, def.polePos[1], def.polePos[2] - def.h * 0.5]));
      cloth.parent = this.flagGroup;
      cloth.isPickable = false;

      const mat = new StandardMaterial(`MAT_WAVING_FLAG_${def.kind}`, scene);
      mat.diffuseTexture = makeFlagTexture(scene, def.kind);
      mat.specularColor = new Color3(0.08, 0.08, 0.08);
      mat.emissiveColor = new Color3(0.10, 0.10, 0.10);
      mat.backFaceCulling = false;
      cloth.material = mat;

      const rawPos = cloth.getVerticesData(VertexBuffer.PositionKind);
      if (rawPos) {
        this.flags.push({
          mesh: cloth,
          basePositions: new Float32Array(rawPos),
          width: def.w,
          phase: def.phase,
          speed: def.speed,
          amp: def.kind === "china" ? 0.24 : 0.19,
        });
      }
    }

    // 2. Delicate floating lotus lily pads & pale-pink blossoms on Reflecting Pool & Morning Pond edges
    // PBR + shared veined DynamicTexture + restrained emissive floor keeps pads rich emerald at dusk
    // without black silhouettes or daytime flat-green washes.
    this.lilyPadTex = createLilyPadTexture(scene);
    const padMat = new PBRMaterial("MAT_LILY_PAD", scene);
    padMat.albedoTexture = this.lilyPadTex;
    padMat.albedoColor = Color3.White();
    padMat.metallic = 0.0;
    padMat.roughness = 0.38;
    padMat.environmentIntensity = 0.82;
    padMat.emissiveColor = new Color3(0.012, 0.026, 0.014);
    padMat.backFaceCulling = true;
    this.lilyPadMat = padMat;

    const blossomMat = new PBRMaterial("MAT_LOTUS_BLOSSOM", scene);
    blossomMat.albedoColor = new Color3(0.92, 0.72, 0.78);
    blossomMat.metallic = 0.0;
    blossomMat.roughness = 0.52;
    blossomMat.environmentIntensity = 0.78;
    blossomMat.emissiveColor = new Color3(0.020, 0.014, 0.016);
    this.lotusBlossomMat = blossomMat;

    const lilyCoords: Array<[number, number, number, number, boolean]> = [
      // Reflecting pool quiet corner & edge clusters (z=0.098, clear of fountain nozzles!)
      [-2.8, -56.4, 0.098, 0.44, true],
      [-2.0, -55.8, 0.098, 0.34, false],
      [-3.2, -57.2, 0.098, 0.30, false],
      [-3.0, -64.2, 0.098, 0.42, true],
      [-2.5, -65.0, 0.098, 0.30, false],
      [5.4, -56.2, 0.098, 0.42, false],
      [6.1, -57.0, 0.098, 0.32, true],
      [5.6, -63.6, 0.098, 0.38, false],
      [-3.1, -71.2, 0.098, 0.40, false],
      [5.8, -71.4, 0.098, 0.36, true],
      // Morning pond edges (z=0.128)
      [1.8, 41.2, 0.128, 0.38, true],
      [2.6, 40.6, 0.128, 0.28, false],
      [8.0, 42.0, 0.128, 0.36, false],
      [7.4, 48.2, 0.128, 0.34, true],
    ];
    lilyCoords.forEach(([lx, ly, lz, rad, hasFlower], idx) => {
      const pad = MeshBuilder.CreateDisc(`LILY_PAD_${idx}`, { radius: rad, tessellation: 12, arc: 0.90 }, scene);
      pad.rotation.x = Math.PI * 0.5;
      pad.rotation.y = idx * 1.1;
      pad.position.copyFrom(blenderToBabylon([lx, ly, lz]));
      pad.material = padMat;
      pad.isPickable = false;
      pad.parent = this.lilyGroup;
      if (hasFlower) {
        const fl = MeshBuilder.CreateSphere(`LOTUS_${idx}`, { diameterX: 0.16, diameterY: 0.09, diameterZ: 0.16, segments: 6 }, scene);
        fl.position.copyFrom(blenderToBabylon([lx, ly, lz + 0.045]));
        fl.material = blossomMat;
        fl.isPickable = false;
        fl.parent = this.lilyGroup;
      }
    });

    // 3. Swimming colorful koi inside Morning Pond (晨池)
    const palette = [
      new Color3(0.92, 0.30, 0.14),
      new Color3(0.96, 0.62, 0.18),
      new Color3(0.95, 0.91, 0.84),
      new Color3(0.86, 0.22, 0.16),
      new Color3(0.94, 0.44, 0.18),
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
      mat.backFaceCulling = false;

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

    // 4. Blossom petals drifting across Deer Pavilion Garden (鹿苑花园)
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

    // 5. Fine waterfall splash mist at Morning Pond (晨池) north rockery edge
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

    // 6. Gentle warm-amber fireflies glowing in Deer Pavilion Garden during dusk mood
    const fireflies = new ParticleSystem("FX_DEER_GARDEN_FIREFLIES", 24, scene);
    fireflies.particleTexture = tex;
    fireflies.emitter = blenderToBabylon([90.0, -32.0, 1.5]);
    fireflies.minEmitBox = new Vector3(-6.5, -0.4, -7.5);
    fireflies.maxEmitBox = new Vector3(6.5, 1.8, 7.5);
    fireflies.color1 = new Color4(1.0, 0.86, 0.42, 0.90);
    fireflies.color2 = new Color4(0.95, 0.96, 0.56, 0.72);
    fireflies.colorDead = new Color4(1.0, 0.82, 0.32, 0.0);
    fireflies.minSize = 0.07;
    fireflies.maxSize = 0.14;
    fireflies.minLifeTime = 2.6;
    fireflies.maxLifeTime = 5.2;
    fireflies.emitRate = 6;
    fireflies.gravity = new Vector3(0, 0.02, 0);
    fireflies.direction1 = new Vector3(-0.28, -0.10, -0.28);
    fireflies.direction2 = new Vector3(0.28, 0.18, 0.28);
    fireflies.minEmitPower = 0.18;
    fireflies.maxEmitPower = 0.42;
    fireflies.stop();
    this.fireflies = fireflies;

    // 7. Hardware-instanced walking & jogging students in authentic Lushan Meixihu uniforms
    this.buildCampusStudents(scene);

    // 8. Hardware-instanced sleek parked roadside vehicles along the south external avenue
    this.buildRoadsideVehicles(scene);

    this.update(0);
  }

  private buildCampusStudents(scene: Scene): void {
    const kit = getStudentCharacterKit(scene);
    const factory = kit.createNpcCrowdFactory(this.crowdGroup);

    // Safe walkway routes verified against data/campus-layout.json; kept north of y=-69 so
    // no student photobombs the immediate spawn camera foreground at [13.5, -83].
    // Uses 18 shared hardware-instanced master meshes (<= 18 draw calls across all 15 NPCs).
    const specs: Array<{
      mode: "line" | "oval";
      x0: number; y0: number; x1: number; y1: number; z: number;
      speed: number; phase: number;
      uniform: UniformVariant; hair: HairStyle; scale: number; pack: boolean;
    }> = [
      // Mid-ground Plaza & B6 entry walk (clear of spawn foreground)
      { mode: "line", x0: 11.4, y0: -67.0, x1: 12.2, y1: -48.0, z: 0.052, speed: 1.22, phase: 0.28, uniform: "A", hair: "short", scale: 0.99, pack: true },
      { mode: "line", x0: 15.6, y0: -49.0, x1: 15.0, y1: -66.0, z: 0.052, speed: 1.15, phase: 0.58, uniform: "B", hair: "ponytail", scale: 0.95, pack: true },
      // Central teaching boulevard (ROAD_WEST_COURTYARD)
      { mode: "line", x0: 15.2, y0: -46.0, x1: 15.6, y1: 42.0, z: 0.050, speed: 1.30, phase: 0.08, uniform: "A", hair: "fringe", scale: 1.01, pack: true },
      { mode: "line", x0: 18.4, y0: 46.0, x1: 18.0, y1: -44.0, z: 0.050, speed: 1.20, phase: 0.34, uniform: "B", hair: "short", scale: 0.97, pack: true },
      { mode: "line", x0: 16.8, y0: -32.0, x1: 17.2, y1: 28.0, z: 0.050, speed: 1.14, phase: 0.62, uniform: "C", hair: "ponytail", scale: 0.94, pack: false },
      { mode: "line", x0: 14.4, y0: 52.0, x1: 14.8, y1: -10.0, z: 0.050, speed: 1.26, phase: 0.84, uniform: "A", hair: "short", scale: 1.00, pack: true },
      // Main central spine north of Motto Boulder
      { mode: "line", x0: -0.6, y0: -46.0, x1: -0.4, y1: 24.0, z: 0.050, speed: 1.18, phase: 0.22, uniform: "A", hair: "ponytail", scale: 0.96, pack: true },
      { mode: "line", x0: 1.0, y0: 26.0, x1: 0.8, y1: -44.0, z: 0.050, speed: 1.14, phase: 0.69, uniform: "C", hair: "fringe", scale: 0.93, pack: false },
      // East pergola spine walkway
      { mode: "line", x0: 74.0, y0: -46.0, x1: 74.2, y1: 48.0, z: 0.050, speed: 1.22, phase: 0.18, uniform: "A", hair: "short", scale: 0.98, pack: true },
      { mode: "line", x0: 75.3, y0: 50.0, x1: 75.1, y1: -42.0, z: 0.050, speed: 1.16, phase: 0.56, uniform: "B", hair: "ponytail", scale: 0.95, pack: true },
      // North promenade between gym/canteen and dorm
      { mode: "line", x0: -12.0, y0: 60.2, x1: 58.0, y1: 60.4, z: 0.050, speed: 1.24, phase: 0.14, uniform: "A", hair: "fringe", scale: 0.99, pack: true },
      { mode: "line", x0: 62.0, y0: 61.8, x1: -10.0, y1: 61.6, z: 0.050, speed: 1.18, phase: 0.52, uniform: "B", hair: "short", scale: 0.95, pack: false },
      // Track east walkway
      { mode: "line", x0: -23.5, y0: -64.0, x1: -23.5, y1: 48.0, z: 0.050, speed: 1.20, phase: 0.37, uniform: "C", hair: "short", scale: 0.97, pack: false },
      // Running track joggers (oval center [-59, -12], straight half-len 37m, radius 27.6m / 29.6m, z=0.90)
      { mode: "oval", x0: -59.0, y0: -12.0, x1: 37.0, y1: 27.6, z: 0.90, speed: 2.85, phase: 0.05, uniform: "A", hair: "short", scale: 1.00, pack: false },
      { mode: "oval", x0: -59.0, y0: -12.0, x1: 37.0, y1: 29.6, z: 0.90, speed: 2.65, phase: 0.55, uniform: "B", hair: "ponytail", scale: 0.96, pack: false },
    ];

    specs.forEach((sp, idx) => {
      const rig = factory.spawn({
        namePrefix: `STU_AGENT_${idx}`,
        uniform: sp.uniform,
        hair: sp.hair,
        backpack: sp.pack,
        scale: sp.scale,
      });

      this.students.push({
        rig,
        mode: sp.mode,
        x0: sp.x0,
        y0: sp.y0,
        x1: sp.x1,
        y1: sp.y1,
        z: sp.z,
        speed: sp.speed,
        phase: sp.phase,
        strideFreq: sp.mode === "oval" ? 8.6 : 5.4,
        runBlend: sp.mode === "oval" ? 1.0 : 0.0,
      });
    });
  }

  private buildRoadsideVehicles(scene: Scene): void {
    const mkCarPaint = (name: string, color: Color3, metallic: number, roughness: number): PBRMaterial => {
      const m = new PBRMaterial(name, scene);
      m.albedoColor = color;
      m.metallic = metallic;
      m.roughness = roughness;
      m.specularIntensity = 0.55;
      m.environmentIntensity = 0.95;
      m.clearCoat.isEnabled = true;
      m.clearCoat.intensity = 0.72;
      m.clearCoat.roughness = 0.10;
      return m;
    };
    const bodyMats = [
      mkCarPaint("MAT_CAR_PEARL_WHITE", new Color3(0.86, 0.87, 0.89), 0.12, 0.28),
      mkCarPaint("MAT_CAR_SILVER", new Color3(0.64, 0.67, 0.71), 0.78, 0.24),
      mkCarPaint("MAT_CAR_OBSIDIAN", new Color3(0.11, 0.13, 0.16), 0.55, 0.22),
      mkCarPaint("MAT_CAR_DEEP_NAVY", new Color3(0.11, 0.20, 0.34), 0.60, 0.24),
      mkCarPaint("MAT_CAR_CHAMPAGNE", new Color3(0.64, 0.59, 0.52), 0.65, 0.26),
    ];
    const matGlass = new PBRMaterial("MAT_CAR_GLASS", scene);
    matGlass.albedoColor = new Color3(0.06, 0.11, 0.16);
    matGlass.metallic = 0.15;
    matGlass.roughness = 0.08;
    matGlass.specularIntensity = 0.85;
    matGlass.environmentIntensity = 1.25;
    matGlass.clearCoat.isEnabled = true;
    matGlass.clearCoat.intensity = 0.80;
    matGlass.clearCoat.roughness = 0.05;

    const matTire = new PBRMaterial("MAT_CAR_TIRE", scene);
    matTire.albedoColor = new Color3(0.08, 0.08, 0.09);
    matTire.metallic = 0.0;
    matTire.roughness = 0.88;
    matTire.specularIntensity = 0.18;

    const matHead = new PBRMaterial("MAT_CAR_HEADLIGHT", scene);
    matHead.albedoColor = new Color3(0.92, 0.94, 0.98);
    matHead.emissiveColor = new Color3(0.55, 0.58, 0.65);
    matHead.roughness = 0.20;
    matHead.metallic = 0.0;

    const matTail = new PBRMaterial("MAT_CAR_TAILLIGHT", scene);
    matTail.albedoColor = new Color3(0.68, 0.10, 0.10);
    matTail.emissiveColor = new Color3(0.42, 0.05, 0.05);
    matTail.roughness = 0.24;
    matTail.metallic = 0.0;

    const shadowMat = new StandardMaterial("MAT_CAR_SHADOW", scene);
    shadowMat.diffuseTexture = createSoftShadowTex(scene);
    shadowMat.diffuseTexture.hasAlpha = true;
    shadowMat.useAlphaFromDiffuseTexture = true;
    shadowMat.disableLighting = true;
    shadowMat.emissiveColor = new Color3(1, 1, 1);
    shadowMat.backFaceCulling = false;

    const mkMaster = (name: string, mesh: Mesh, mat: PBRMaterial | StandardMaterial): Mesh => {
      mesh.name = name;
      mesh.material = mat;
      mesh.isVisible = false;
      mesh.isPickable = false;
      mesh.checkCollisions = false;
      mesh.parent = this.vehicleGroup;
      return mesh;
    };

    const bodyMasters = bodyMats.map((m, idx) =>
      mkMaster(`M_CAR_BODY_${idx}`, MeshBuilder.CreateBox(`cb${idx}`, { width: 4.45, height: 0.68, depth: 1.82 }, scene), m),
    );
    const cabinMasters = bodyMats.map((m, idx) =>
      mkMaster(`M_CAR_ROOF_${idx}`, MeshBuilder.CreateBox(`cr${idx}`, { width: 2.15, height: 0.10, depth: 1.48 }, scene), m),
    );
    const mGlass = mkMaster("M_CAR_GLASS", MeshBuilder.CreateBox("cg", { width: 2.35, height: 0.50, depth: 1.54 }, scene), matGlass);
    const mWheel = mkMaster("M_CAR_WHEEL", MeshBuilder.CreateCylinder("cw", { diameter: 0.64, height: 0.24, tessellation: 12 }, scene), matTire);
    const mHead = mkMaster("M_CAR_HEAD", MeshBuilder.CreateBox("ch", { width: 0.08, height: 0.16, depth: 1.42 }, scene), matHead);
    const mTail = mkMaster("M_CAR_TAIL", MeshBuilder.CreateBox("ct", { width: 0.08, height: 0.15, depth: 1.46 }, scene), matTail);
    const mShadow = mkMaster("M_CAR_SHADOW", MeshBuilder.CreateGround("cs", { width: 4.9, height: 2.25 }, scene), shadowMat);

    // Placed strictly on ROAD_OUTER_SOUTH asphalt (Y in [-110, -94], z=0.04), well clear of
    // main gate opening [-11.5..9.2], guard booth, outer bike shed [40..62, -93.7..-90.5], and viewpoints.
    const cars: Array<{ bx: number; by: number; yaw: number; colorIdx: number; suv?: boolean }> = [
      // North curb of outer south road (facing East)
      { bx: -78, by: -95.9, yaw: 0, colorIdx: 0 },
      { bx: -66, by: -95.9, yaw: 0, colorIdx: 2, suv: true },
      { bx: -54, by: -95.9, yaw: 0, colorIdx: 1 },
      { bx: -42, by: -95.9, yaw: 0, colorIdx: 3, suv: true },
      { bx: -30, by: -95.9, yaw: 0, colorIdx: 0 },
      { bx: 44, by: -95.9, yaw: 0, colorIdx: 1 },
      { bx: 56, by: -95.9, yaw: 0, colorIdx: 0, suv: true },
      { bx: 68, by: -95.9, yaw: 0, colorIdx: 4 },
      { bx: 82, by: -95.9, yaw: 0, colorIdx: 2 },
      // South curb of outer south road (facing West)
      { bx: -68, by: -107.4, yaw: Math.PI, colorIdx: 1, suv: true },
      { bx: -50, by: -107.4, yaw: Math.PI, colorIdx: 0 },
      { bx: -32, by: -107.4, yaw: Math.PI, colorIdx: 3 },
      { bx: 52, by: -107.4, yaw: Math.PI, colorIdx: 2, suv: true },
      { bx: 74, by: -107.4, yaw: Math.PI, colorIdx: 0 },
    ];

    cars.forEach((car, idx) => {
      const root = new TransformNode(`PARKED_CAR_${idx}`, scene);
      root.parent = this.vehicleGroup;
      root.position.copyFrom(blenderToBabylon([car.bx, car.by, 0.04]));
      root.rotation.y = car.yaw;
      if (car.suv) root.scaling.set(1.04, 1.14, 1.05);

      const b = bodyMasters[car.colorIdx].createInstance(`CAR_B_${idx}`);
      b.position.set(0, 0.56, 0);
      b.parent = root;

      const g = mGlass.createInstance(`CAR_G_${idx}`);
      g.position.set(-0.18, 1.12, 0);
      g.parent = root;

      const r = cabinMasters[car.colorIdx].createInstance(`CAR_R_${idx}`);
      r.position.set(-0.20, 1.38, 0);
      r.parent = root;

      const hl = mHead.createInstance(`CAR_HL_${idx}`);
      hl.position.set(2.22, 0.62, 0);
      hl.parent = root;

      const tl = mTail.createInstance(`CAR_TL_${idx}`);
      tl.position.set(-2.22, 0.64, 0);
      tl.parent = root;

      const sh = mShadow.createInstance(`CAR_SH_${idx}`);
      sh.position.set(0, 0.02, 0);
      sh.parent = root;

      for (const [wx, wz, wi] of [
        [1.36, 0.86, 0],
        [1.36, -0.86, 1],
        [-1.36, 0.86, 2],
        [-1.36, -0.86, 3],
      ] as const) {
        const w = mWheel.createInstance(`CAR_W_${idx}_${wi}`);
        w.rotation.x = Math.PI * 0.5;
        w.position.set(wx, 0.32, wz);
        w.parent = root;
      }

      root.computeWorldMatrix(true);
      for (const child of root.getChildMeshes()) {
        child.isPickable = false;
        child.checkCollisions = false;
        child.freezeWorldMatrix();
      }
    });
  }

  setMood(mood: "morning" | "sunset" | "dusk"): void {
    this.isDusk = mood === "dusk";
    this.syncVisibility();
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
    this.flagGroup.setEnabled(!this.inInterior);
    this.lilyGroup.setEnabled(!this.inInterior);
    this.crowdGroup.setEnabled(this.particlesEnabled && !this.inInterior);
    this.vehicleGroup.setEnabled(!this.inInterior);
    const showPs = this.particlesEnabled && !this.inInterior;
    for (const ps of this.particles) {
      if (showPs) ps.start();
      else ps.stop();
    }
    if (showPs && this.isDusk) this.fireflies.start();
    else this.fireflies.stop();
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.lilyGroup.dispose(false, false);
    this.lilyPadMat.dispose(false, false);
    this.lotusBlossomMat.dispose(false, false);
    this.lilyPadTex.dispose();
  }

  update(dt: number): void {
    if (this.disposed || this.inInterior) return;
    this.elapsed += Math.min(Math.max(dt, 0), 0.1);

    // Animate waving cloth vertices smoothly (hoist edge pinned at u = 0!)
    for (const f of this.flags) {
      const pos = f.mesh.getVerticesData(VertexBuffer.PositionKind);
      if (!pos) continue;
      const base = f.basePositions;
      for (let i = 0; i < pos.length; i += 3) {
        const bx = base[i];
        const bz = base[i + 2];
        // Note: blenderToBabylon maps +X (east) -> -X (Babylon), so hoist sits at bx = +width/2
        const u = Math.max(0, Math.min(1, (f.width * 0.5 - bx) / f.width));
        const wave = Math.sin(u * 6.2 - this.elapsed * f.speed + f.phase + bz * 1.4);
        const ripple = Math.sin(u * 11.5 - this.elapsed * f.speed * 1.45 + f.phase) * 0.25;
        pos[i + 1] = base[i + 1] + (wave + ripple) * f.amp * (u * u * 0.8 + u * 0.2);
      }
      f.mesh.updateVerticesData(VertexBuffer.PositionKind, pos, false, false);
    }

    // Animate koi orbits & tail wag
    for (const k of this.koi) {
      const a = this.elapsed * k.speed + k.phase;
      const bx = k.cx + Math.cos(a) * k.rx;
      const by = k.cy + Math.sin(a) * k.ry + Math.sin(a * 2.0) * 0.35;
      const vx = -Math.sin(a) * k.rx * k.speed;
      const vy = (Math.cos(a) * k.ry + 0.7 * Math.cos(a * 2.0)) * k.speed;

      const pos = blenderToBabylon([bx, by, 0.115]);
      const ahead = blenderToBabylon([bx + vx * 0.1, by + vy * 0.1, 0.115]);
      k.root.position.copyFrom(pos);
      k.root.rotation.y = Math.atan2(ahead.x - pos.x, ahead.z - pos.z);
      k.tail.rotation.y = Math.PI * 0.5 + Math.sin(this.elapsed * 8.5 + k.wobble) * 0.38;
    }

    // Animate walking & jogging students along campus walkways and running track
    if (this.particlesEnabled) {
      for (const s of this.students) {
        let bx: number;
        let by: number;
        let vx: number;
        let vy: number;
        if (s.mode === "line") {
          const dx = s.x1 - s.x0;
          const dy = s.y1 - s.y0;
          const len = Math.hypot(dx, dy) || 1;
          const cycle = ((this.elapsed * s.speed) / (len * 2) + s.phase) % 1;
          const forward = cycle < 0.5;
          const u = forward ? cycle * 2 : (1 - cycle) * 2;
          bx = s.x0 + dx * u;
          by = s.y0 + dy * u;
          const sign = forward ? 1 : -1;
          vx = (dx / len) * sign;
          vy = (dy / len) * sign;
        } else {
          // Stadium oval: 2 straight segments of length 2*x1 + 2 semicircles of radius y1
          const halfS = s.x1;
          const R = s.y1;
          const straightLen = halfS * 2;
          const arcLen = Math.PI * R;
          const perim = straightLen * 2 + arcLen * 2;
          const dist = ((this.elapsed * s.speed + s.phase * perim) % perim + perim) % perim;
          if (dist < straightLen) {
            bx = s.x0 + R;
            by = s.y0 - halfS + dist;
            vx = 0;
            vy = 1;
          } else if (dist < straightLen + arcLen) {
            const a = (dist - straightLen) / R; // 0 .. pi (CCW north curve)
            bx = s.x0 + R * Math.cos(a);
            by = s.y0 + halfS + R * Math.sin(a);
            vx = -Math.sin(a);
            vy = Math.cos(a);
          } else if (dist < straightLen * 2 + arcLen) {
            const d2 = dist - straightLen - arcLen;
            bx = s.x0 - R;
            by = s.y0 + halfS - d2;
            vx = 0;
            vy = -1;
          } else {
            const a = Math.PI + (dist - straightLen * 2 - arcLen) / R;
            bx = s.x0 + R * Math.cos(a);
            by = s.y0 - halfS + R * Math.sin(a);
            vx = -Math.sin(a);
            vy = Math.cos(a);
          }
        }
        const pos = blenderToBabylon([bx, by, s.z]);
        const ahead = blenderToBabylon([bx + vx * 0.5, by + vy * 0.5, s.z]);
        const stride = this.elapsed * s.strideFreq + s.phase * Math.PI * 2;
        s.rig.root.position.set(pos.x, pos.y, pos.z);
        s.rig.root.rotation.y = Math.atan2(ahead.x - pos.x, ahead.z - pos.z);
        s.rig.applyPose(evaluateStudentGait(stride, s.runBlend));
      }
    }
  }
}
