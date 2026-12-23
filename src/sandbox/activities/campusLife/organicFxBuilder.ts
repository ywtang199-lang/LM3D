import {
  Color3,
  DynamicTexture,
  Engine,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  Scene,
  Texture,
  Vector3,
  VertexBuffer,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import { createScope } from "../../../kernel/modeHost";
import { blenderToBabylon, type Vec3Tuple } from "../../../world/coords";

interface RippleItem {
  mesh: Mesh;
  age: number;
  maxAge: number;
  startScale: number;
  endScale: number;
}

interface PelletItem {
  mesh: Mesh;
  startBab: Vector3;
  endBab: Vector3;
  arcH: number;
  age: number;
  maxAge: number;
  phase: number;
}

interface DropletItem {
  mesh: Mesh;
  originBab: Vector3;
  vx: number;
  vy: number;
  vz: number;
  age: number;
  maxAge: number;
}

interface FireflyItem {
  mesh: Mesh;
  baseBab: Vector3;
  velY: number;
  phase: number;
  age: number;
  maxAge: number;
}

interface PetalItem {
  mesh: Mesh;
  posBab: Vector3;
  velY: number;
  driftX: number;
  driftZ: number;
  rotSpeedX: number;
  rotSpeedY: number;
  rotSpeedZ: number;
  phase: number;
  age: number;
  maxAge: number;
}

function remapUvs(mesh: Mesh, u0: number, v0: number, u1: number, v1: number): void {
  const raw = mesh.getVerticesData(VertexBuffer.UVKind);
  if (!raw) return;
  const next = new Float32Array(raw.length);
  for (let i = 0; i < raw.length; i += 2) {
    next[i] = u0 + raw[i] * (u1 - u0);
    next[i + 1] = v0 + raw[i + 1] * (v1 - v0);
  }
  mesh.setVerticesData(VertexBuffer.UVKind, next);
}

/** 128x128 feathered concentric dual-crest radial water ripple texture (zero hard plastic edge). */
function createRippleTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const size = 128;
  const tex = new DynamicTexture("V3_FX_RIPPLE_TEX", { width: size, height: size }, scene, true);
  tex.hasAlpha = true;
  scope.own(tex);
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;
  const img = ctx.createImageData(size, size);
  const data = img.data;
  const half = (size - 1) * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const r = Math.hypot((x - half) / half, (y - half) / half);
      // Soft double-crest Gaussian ring: inner ring at r=0.52, outer crest at r=0.80, zero at r>=0.98
      const outer = Math.exp(-Math.pow((r - 0.80) / 0.085, 2));
      const inner = Math.exp(-Math.pow((r - 0.52) / 0.075, 2)) * 0.62;
      const edgeFade = r >= 0.96 ? 0 : Math.min(1, (0.96 - r) / 0.14);
      const alpha = Math.max(0, Math.min(1, (outer + inner) * edgeFade));
      const idx = (y * size + x) * 4;
      data[idx] = 224;
      data[idx + 1] = 242;
      data[idx + 2] = 255;
      data[idx + 3] = Math.round(alpha * 255);
    }
  }
  ctx.putImageData(img, 0, 0);
  tex.update(true);
  return tex;
}

/** 256x128 dual-cell alpha sprite: left = sunlit warm-gold firefly bokeh orb, right = bold 5-lobed autumn maple leaf. */
function createNatureSpriteTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const w = 256;
  const h = 128;
  const tex = new DynamicTexture("V3_FX_NATURE_TEX", { width: w, height: h }, scene, true);
  tex.hasAlpha = true;
  scope.own(tex);
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;
  ctx.clearRect(0, 0, w, h);

  // Left cell (0..128): sunlit warm-gold bokeh firefly orb
  const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 56);
  g.addColorStop(0.0, "rgba(255, 252, 220, 1.0)");
  g.addColorStop(12 / 56, "rgba(255, 252, 220, 1.0)");
  g.addColorStop(28 / 56, "rgba(245, 170, 34, 0.90)");
  g.addColorStop(44 / 56, "rgba(196, 108, 16, 0.38)");
  g.addColorStop(1.0, "rgba(196, 108, 16, 0.0)");
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(64, 64, 56, 0, Math.PI * 2);
  ctx.fill();

  // Right cell (128..256): bold 5-lobed autumn maple leaf silhouette (2.1x scaled)
  ctx.save();
  ctx.translate(192, 70);
  ctx.scale(2.1, 2.1);
  ctx.fillStyle = "rgba(255,255,255,0.98)";
  ctx.beginPath();
  ctx.moveTo(0, 19);
  ctx.lineTo(-2, 11);
  ctx.lineTo(-14, 13);
  ctx.lineTo(-10, 6);
  ctx.lineTo(-22, 1);
  ctx.lineTo(-15, -4);
  ctx.lineTo(-17, -11);
  ctx.lineTo(-8, -8);
  ctx.lineTo(-5, -17);
  ctx.lineTo(0, -25);
  ctx.lineTo(5, -17);
  ctx.lineTo(8, -8);
  ctx.lineTo(17, -11);
  ctx.lineTo(15, -4);
  ctx.lineTo(22, 1);
  ctx.lineTo(10, 6);
  ctx.lineTo(14, 13);
  ctx.lineTo(2, 11);
  ctx.closePath();
  ctx.fill();
  // Short delicate stem
  ctx.strokeStyle = "rgba(255,255,255,0.95)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, 12);
  ctx.lineTo(1, 23);
  ctx.stroke();
  // Subtle dark-crimson central veins
  ctx.strokeStyle = "rgba(115, 22, 16, 0.42)";
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(0, 12);
  ctx.lineTo(0, -18);
  ctx.moveTo(0, 4);
  ctx.lineTo(-14, -1);
  ctx.moveTo(0, 4);
  ctx.lineTo(14, -1);
  ctx.moveTo(0, 9);
  ctx.lineTo(-10, 11);
  ctx.moveTo(0, 9);
  ctx.lineTo(10, 11);
  ctx.stroke();
  ctx.restore();

  tex.update(true);
  return tex;
}

/**
 * Manages transient Morning Pond (ripples, golden fish pellets, splash droplets) and
 * Deer Garden (breathing bokeh fireflies, tumbling autumn maple leaves) organic FX.
 * Lazily allocates <= 2 micro textures inside an internal ResourceScope and disposes
 * immediately once all active FX drain empty (zero lingering textures during exterior roam).
 */
export class OrganicFxManager {
  private readonly scene: Scene;
  private fxScope: ResourceScope | null = null;
  private rippleMat: PBRMaterial | null = null;
  private pelletMat: PBRMaterial | null = null;
  private dropletMat: PBRMaterial | null = null;
  private fireflyMat: PBRMaterial | null = null;
  private petalRedMat: PBRMaterial | null = null;
  private petalGoldMat: PBRMaterial | null = null;

  private readonly ripples: RippleItem[] = [];
  private readonly pellets: PelletItem[] = [];
  private readonly droplets: DropletItem[] = [];
  private readonly fireflies: FireflyItem[] = [];
  private readonly petals: PetalItem[] = [];
  private spawnCounter = 0;

  constructor(scene: Scene) {
    this.scene = scene;
  }

  hasActiveFx(): boolean {
    return (
      this.ripples.length > 0 ||
      this.pellets.length > 0 ||
      this.droplets.length > 0 ||
      this.fireflies.length > 0 ||
      this.petals.length > 0
    );
  }

  private ensureResources(): ResourceScope {
    if (this.fxScope?.active) return this.fxScope;
    const scope = createScope("free/campus_life/organic_fx");
    this.fxScope = scope;

    // Register both micro textures FIRST so LIFO disposes meshes -> materials -> textures.
    const rippleTex = createRippleTexture(this.scene, scope);
    const natureTex = createNatureSpriteTexture(this.scene, scope);

    const rippleMat = new PBRMaterial("V3_FX_RIPPLE_MAT", this.scene);
    rippleMat.unlit = true;
    rippleMat.albedoTexture = rippleTex;
    rippleMat.useAlphaFromAlbedoTexture = true;
    rippleMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
    rippleMat.alphaMode = Engine.ALPHA_ADD;
    rippleMat.albedoColor = Color3.FromHexString("#D8EEFF");
    rippleMat.emissiveColor = Color3.FromHexString("#D8EEFF");
    rippleMat.alpha = 0.32;
    rippleMat.disableDepthWrite = true;
    rippleMat.backFaceCulling = false;
    scope.own(rippleMat);
    this.rippleMat = rippleMat;

    const pelletMat = new PBRMaterial("V3_FX_PELLET_MAT", this.scene);
    pelletMat.albedoColor = Color3.FromHexString("#C78A36");
    pelletMat.metallic = 0.02;
    pelletMat.roughness = 0.72;
    scope.own(pelletMat);
    this.pelletMat = pelletMat;

    const dropletMat = new PBRMaterial("V3_FX_DROPLET_MAT", this.scene);
    dropletMat.unlit = true;
    dropletMat.albedoColor = Color3.FromHexString("#E6F4FF");
    dropletMat.emissiveColor = Color3.FromHexString("#E6F4FF");
    dropletMat.alpha = 0.72;
    dropletMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
    dropletMat.disableDepthWrite = true;
    scope.own(dropletMat);
    this.dropletMat = dropletMat;

    const fireflyMat = new PBRMaterial("V3_FX_FIREFLY_MAT", this.scene);
    fireflyMat.unlit = true;
    fireflyMat.albedoTexture = natureTex;
    fireflyMat.useAlphaFromAlbedoTexture = true;
    fireflyMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
    fireflyMat.alphaMode = Engine.ALPHA_COMBINE;
    fireflyMat.albedoColor = Color3.White();
    fireflyMat.emissiveColor = Color3.White();
    fireflyMat.alpha = 0.94;
    fireflyMat.disableDepthWrite = true;
    fireflyMat.backFaceCulling = false;
    scope.own(fireflyMat);
    this.fireflyMat = fireflyMat;

    const petalRedMat = new PBRMaterial("V3_FX_PETAL_RED_MAT", this.scene);
    petalRedMat.unlit = true;
    petalRedMat.albedoTexture = natureTex;
    petalRedMat.useAlphaFromAlbedoTexture = true;
    petalRedMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
    petalRedMat.alphaMode = Engine.ALPHA_COMBINE;
    petalRedMat.albedoColor = Color3.FromHexString("#C22D1A");
    petalRedMat.emissiveColor = petalRedMat.albedoColor.scale(0.85);
    petalRedMat.alpha = 0.96;
    petalRedMat.disableDepthWrite = true;
    petalRedMat.backFaceCulling = false;
    scope.own(petalRedMat);
    this.petalRedMat = petalRedMat;

    const petalGoldMat = new PBRMaterial("V3_FX_PETAL_GOLD_MAT", this.scene);
    petalGoldMat.unlit = true;
    petalGoldMat.albedoTexture = natureTex;
    petalGoldMat.useAlphaFromAlbedoTexture = true;
    petalGoldMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
    petalGoldMat.alphaMode = Engine.ALPHA_COMBINE;
    petalGoldMat.albedoColor = Color3.FromHexString("#E47B20");
    petalGoldMat.emissiveColor = petalGoldMat.albedoColor.scale(0.85);
    petalGoldMat.alpha = 0.96;
    petalGoldMat.disableDepthWrite = true;
    petalGoldMat.backFaceCulling = false;
    scope.own(petalGoldMat);
    this.petalGoldMat = petalGoldMat;

    return scope;
  }

  /** Spawns 4 feathered ripple planes + 9 tossing golden fish pellets + 6 splashing water droplets. */
  spawnKoiFeedBurst(pondCenterB: Vec3Tuple, playerPosB?: Vec3Tuple): void {
    this.ensureResources();
    if (!this.rippleMat || !this.pelletMat || !this.dropletMat) return;
    const idBase = ++this.spawnCounter;

    // Precompute pellet landings so the first 2 ripple rings align with the first 2 pellets
    const pelletTargetsB: Array<[number, number]> = Array.from({ length: 9 }, () => [
      pondCenterB[0] + (Math.random() - 0.5) * 2.6,
      pondCenterB[1] + (Math.random() - 0.5) * 2.8,
    ]);

    // 4 soft horizontal radial-gradient ripple planes slightly above water at y = 0.138m
    for (let i = 0; i < 4; i++) {
      if (this.ripples.length >= 16) {
        this.ripples.shift()?.mesh.dispose(false, false);
      }
      const rx = i < 2 ? pelletTargetsB[i][0] : pondCenterB[0] + (Math.random() - 0.5) * 3.0;
      const ry = i < 2 ? pelletTargetsB[i][1] : pondCenterB[1] + (Math.random() - 0.5) * 3.4;
      const plane = MeshBuilder.CreateGround(
        `V3_KOI_RIPPLE_${idBase}_${i}`,
        { width: 1.0, height: 1.0 },
        this.scene,
      );
      plane.position.copyFrom(blenderToBabylon([rx, ry, 0.138]));
      plane.isPickable = false;
      plane.material = this.rippleMat;
      plane.visibility = 0;
      plane.scaling.set(0.35, 1, 0.35);
      this.ripples.push({
        mesh: plane,
        age: -i * 0.14,
        maxAge: 2.0,
        startScale: 0.35,
        endScale: 2.6 + Math.random() * 0.35,
      });
    }

    // 9 golden fish pellets tossing along a 0.30s parabolic arc, then floating & fading as koi eat them
    const throwOriginB: Vec3Tuple = playerPosB
      ? [
          playerPosB[0] + (pondCenterB[0] - playerPosB[0]) * 0.38,
          playerPosB[1] + (pondCenterB[1] - playerPosB[1]) * 0.38,
          1.15,
        ]
      : [pondCenterB[0] - 1.4, pondCenterB[1] - 0.9, 1.15];
    const originBab = blenderToBabylon(throwOriginB);

    for (let i = 0; i < 9; i++) {
      if (this.pellets.length >= 27) {
        this.pellets.shift()?.mesh.dispose(false, false);
      }
      const [tx, ty] = pelletTargetsB[i];
      const pellet = MeshBuilder.CreatePolyhedron(
        `V3_KOI_PELLET_${idBase}_${i}`,
        { type: 1, size: 0.013 },
        this.scene,
      );
      pellet.position.copyFrom(originBab);
      pellet.rotation.set(Math.random() * 3, Math.random() * 3, Math.random() * 3);
      pellet.isPickable = false;
      pellet.material = this.pelletMat;
      this.pellets.push({
        mesh: pellet,
        startBab: originBab.clone(),
        endBab: blenderToBabylon([tx, ty, 0.144]),
        arcH: 0.28 + Math.random() * 0.24,
        age: -i * 0.025,
        maxAge: 1.82 + Math.random() * 0.25,
        phase: Math.random() * Math.PI * 2,
      });
    }

    // 6 glistening splash water droplets jumping 0.10m above ripple impact
    const splashCenterBab = blenderToBabylon([pondCenterB[0], pondCenterB[1], 0.14]);
    for (let i = 0; i < 6; i++) {
      if (this.droplets.length >= 18) {
        this.droplets.shift()?.mesh.dispose(false, false);
      }
      const ang = (i / 6) * Math.PI * 2 + Math.random() * 0.5;
      const spd = 0.28 + Math.random() * 0.24;
      const ox = splashCenterBab.x + (Math.random() - 0.5) * 1.4;
      const oz = splashCenterBab.z + (Math.random() - 0.5) * 1.4;
      const drop = MeshBuilder.CreatePolyhedron(
        `V3_KOI_DROP_${idBase}_${i}`,
        { type: 1, size: 0.011 },
        this.scene,
      );
      drop.position.set(ox, 0.14, oz);
      drop.isPickable = false;
      drop.material = this.dropletMat;
      drop.visibility = 0;
      this.droplets.push({
        mesh: drop,
        originBab: new Vector3(ox, 0.14, oz),
        vx: Math.cos(ang) * spd,
        vy: 0.88 + Math.random() * 0.25,
        vz: Math.sin(ang) * spd,
        age: -0.24 - Math.random() * 0.10,
        maxAge: 0.44,
      });
    }
  }

  /** Spawns 14 breathing bokeh golden fireflies + 16 tumbling autumn maple-leaf petals. */
  spawnDeerBurst(deerCenterB: Vec3Tuple): void {
    this.ensureResources();
    if (!this.fireflyMat || !this.petalRedMat || !this.petalGoldMat) return;
    const idBase = ++this.spawnCounter;

    const deerBab = blenderToBabylon(deerCenterB);
    const cam = this.scene.activeCamera;
    const useCamForeground =
      cam !== null && Math.hypot(cam.position.x - deerBab.x, cam.position.z - deerBab.z) <= 16;
    let fwdXZ: Vector3 | null = null;
    let rightXZ: Vector3 | null = null;
    if (useCamForeground && cam) {
      const rawFwd = cam.getDirection(new Vector3(0, 0, 1));
      const fwdLen = Math.hypot(rawFwd.x, rawFwd.z);
      fwdXZ = fwdLen > 1e-4 ? new Vector3(rawFwd.x / fwdLen, 0, rawFwd.z / fwdLen) : new Vector3(0, 0, 1);
      rightXZ = new Vector3(fwdXZ.z, 0, -fwdXZ.x);
    }
    const fallbackBab = blenderToBabylon([90.4, -31.0, 0.0]);
    const samplePos = (yBab: number): Vector3 => {
      if (useCamForeground && cam && fwdXZ && rightXZ) {
        const fwdDist = 2.2 + Math.random() * 2.3;
        const sideDist = (Math.random() - 0.5) * 3.6;
        return new Vector3(
          cam.position.x + fwdXZ.x * fwdDist + rightXZ.x * sideDist,
          yBab,
          cam.position.z + fwdXZ.z * fwdDist + rightXZ.z * sideDist,
        );
      }
      return new Vector3(
        fallbackBab.x + (Math.random() - 0.5) * 4.8,
        yBab,
        fallbackBab.z + (Math.random() - 0.5) * 4.8,
      );
    };

    for (let i = 0; i < 14; i++) {
      if (this.fireflies.length >= 42) {
        this.fireflies.shift()?.mesh.dispose(false, false);
      }
      const baseBab = samplePos(0.68 + Math.random() * 1.15);
      const quad = MeshBuilder.CreatePlane(
        `V3_DEER_FIREFLY_${idBase}_${i}`,
        { size: 0.22 + Math.random() * 0.13 },
        this.scene,
      );
      quad.billboardMode = Mesh.BILLBOARDMODE_ALL;
      remapUvs(quad, 0.02, 0.04, 0.48, 0.96);
      quad.position.copyFrom(baseBab);
      quad.isPickable = false;
      quad.material = this.fireflyMat;
      quad.visibility = 0;
      this.fireflies.push({
        mesh: quad,
        baseBab,
        velY: 0.24 + Math.random() * 0.24,
        phase: Math.random() * Math.PI * 2,
        age: 0,
        maxAge: 2.8 + Math.random() * 1.2,
      });
    }

    for (let i = 0; i < 16; i++) {
      if (this.petals.length >= 48) {
        this.petals.shift()?.mesh.dispose(false, false);
      }
      const posBab = samplePos(1.05 + Math.random() * 1.15);
      const leaf = MeshBuilder.CreatePlane(
        `V3_DEER_MAPLE_${idBase}_${i}`,
        { size: 0.21 + Math.random() * 0.10 },
        this.scene,
      );
      remapUvs(leaf, 0.52, 0.04, 0.98, 0.96);
      leaf.position.copyFrom(posBab);
      leaf.rotation.set(
        (Math.random() - 0.5) * 0.7,
        Math.random() * Math.PI * 2,
        (Math.random() - 0.5) * 0.7,
      );
      leaf.isPickable = false;
      leaf.material = i % 2 === 0 ? this.petalRedMat : this.petalGoldMat;
      this.petals.push({
        mesh: leaf,
        posBab,
        velY: -0.36 - Math.random() * 0.22,
        driftX: (Math.random() - 0.5) * 0.32,
        driftZ: (Math.random() - 0.5) * 0.32,
        rotSpeedX: (Math.random() - 0.5) * 2.8,
        rotSpeedY: (Math.random() - 0.5) * 2.2,
        rotSpeedZ: (Math.random() - 0.5) * 3.1,
        phase: Math.random() * Math.PI * 2,
        age: i < 12 ? 0 : -0.04 * (i - 12),
        maxAge: 3.4 + Math.random() * 1.0,
      });
    }
  }

  update(dt: number): void {
    if (!this.fxScope?.active) return;

    // 1. Expanding feathered pond ripples
    for (let i = this.ripples.length - 1; i >= 0; i--) {
      const r = this.ripples[i];
      r.age += dt;
      if (r.age < 0) {
        r.mesh.isVisible = false;
        continue;
      }
      if (r.age >= r.maxAge) {
        r.mesh.dispose(false, false);
        this.ripples.splice(i, 1);
        continue;
      }
      r.mesh.isVisible = true;
      const p = r.age / r.maxAge;
      const eased = 1 - Math.pow(1 - p, 2);
      const s = r.startScale + eased * (r.endScale - r.startScale);
      r.mesh.scaling.set(s, 1, s);
      // Soft fade-in over first 12% then gentle fade-out
      const env = p < 0.12 ? p / 0.12 : 1 - (p - 0.12) / 0.88;
      r.mesh.visibility = Math.max(0, Math.min(1, env * env * 1.0));
    }

    // 2. Tossing & floating golden fish pellets
    for (let i = this.pellets.length - 1; i >= 0; i--) {
      const pl = this.pellets[i];
      pl.age += dt;
      if (pl.age < 0) {
        pl.mesh.isVisible = false;
        continue;
      }
      if (pl.age >= pl.maxAge) {
        pl.mesh.dispose(false, false);
        this.pellets.splice(i, 1);
        continue;
      }
      pl.mesh.isVisible = true;
      const flight = 0.30;
      if (pl.age <= flight) {
        const u = pl.age / flight;
        pl.mesh.position.set(
          pl.startBab.x + (pl.endBab.x - pl.startBab.x) * u,
          pl.startBab.y + (pl.endBab.y - pl.startBab.y) * u + Math.sin(u * Math.PI) * pl.arcH,
          pl.startBab.z + (pl.endBab.z - pl.startBab.z) * u,
        );
        pl.mesh.scaling.setAll(1);
      } else {
        const floatAge = pl.age - flight;
        const floatDur = Math.max(0.2, pl.maxAge - flight);
        const fp = floatAge / floatDur;
        pl.mesh.position.set(
          pl.endBab.x + Math.sin(floatAge * 2.2 + pl.phase) * 0.035,
          pl.endBab.y + Math.sin(floatAge * 5.0 + pl.phase) * 0.006,
          pl.endBab.z + Math.cos(floatAge * 1.8 + pl.phase) * 0.035,
        );
        const shrink = fp > 0.65 ? Math.max(0.05, 1 - (fp - 0.65) / 0.35) : 1;
        pl.mesh.scaling.setAll(shrink);
      }
    }

    // 3. Water splash droplets
    for (let i = this.droplets.length - 1; i >= 0; i--) {
      const dr = this.droplets[i];
      dr.age += dt;
      if (dr.age < 0) {
        dr.mesh.isVisible = false;
        continue;
      }
      if (dr.age >= dr.maxAge) {
        dr.mesh.dispose(false, false);
        this.droplets.splice(i, 1);
        continue;
      }
      dr.mesh.isVisible = true;
      const t = dr.age;
      const y = dr.originBab.y + dr.vy * t - 2.35 * t * t;
      dr.mesh.position.set(dr.originBab.x + dr.vx * t, Math.max(0.135, y), dr.originBab.z + dr.vz * t);
      dr.mesh.visibility = 1 - t / dr.maxAge;
    }

    // 4. Breathing warm golden firefly bokeh orbs
    for (let i = this.fireflies.length - 1; i >= 0; i--) {
      const ff = this.fireflies[i];
      ff.age += dt;
      if (ff.age >= ff.maxAge) {
        ff.mesh.dispose(false, false);
        this.fireflies.splice(i, 1);
        continue;
      }
      const p = ff.age / ff.maxAge;
      ff.mesh.position.set(
        ff.baseBab.x + Math.sin(ff.age * 2.1 + ff.phase) * 0.34,
        ff.baseBab.y + ff.velY * ff.age,
        ff.baseBab.z + Math.cos(ff.age * 1.7 + ff.phase) * 0.34,
      );
      const pulse = 0.68 + 0.32 * Math.sin(ff.age * 8.2 + ff.phase);
      const env = p < 0.07 ? p / 0.07 : p > 0.76 ? (1 - p) / 0.24 : 1;
      ff.mesh.visibility = Math.max(0, env * pulse);
      const sc = 0.8 + 0.35 * pulse;
      ff.mesh.scaling.set(sc, sc, 1);
    }

    // 5. Tumbling autumn maple leaves
    for (let i = this.petals.length - 1; i >= 0; i--) {
      const pt = this.petals[i];
      pt.age += dt;
      if (pt.age < 0) {
        pt.mesh.isVisible = false;
        continue;
      }
      if (pt.age >= pt.maxAge) {
        pt.mesh.dispose(false, false);
        this.petals.splice(i, 1);
        continue;
      }
      pt.mesh.isVisible = true;
      const p = pt.age / pt.maxAge;
      pt.mesh.position.set(
        pt.posBab.x + pt.driftX * pt.age + Math.sin(pt.age * 1.9 + pt.phase) * 0.28,
        Math.max(0.08, pt.posBab.y + pt.velY * pt.age),
        pt.posBab.z + pt.driftZ * pt.age + Math.cos(pt.age * 1.6 + pt.phase) * 0.24,
      );
      pt.mesh.rotation.x += pt.rotSpeedX * dt;
      pt.mesh.rotation.y += pt.rotSpeedY * dt;
      pt.mesh.rotation.z += pt.rotSpeedZ * dt;
      const env = p < 0.05 ? p / 0.05 : p > 0.78 ? (1 - p) / 0.22 : 1;
      pt.mesh.visibility = Math.max(0, env);
    }

    // Zero-texture-leak sweep: as soon as all active FX drain empty, dispose fxScope immediately!
    if (!this.hasActiveFx()) {
      this.clear();
    }
  }

  clear(): void {
    for (const r of this.ripples) r.mesh.dispose(false, false);
    for (const p of this.pellets) p.mesh.dispose(false, false);
    for (const d of this.droplets) d.mesh.dispose(false, false);
    for (const f of this.fireflies) f.mesh.dispose(false, false);
    for (const l of this.petals) l.mesh.dispose(false, false);
    this.ripples.length = 0;
    this.pellets.length = 0;
    this.droplets.length = 0;
    this.fireflies.length = 0;
    this.petals.length = 0;

    this.fxScope?.dispose();
    this.fxScope = null;
    this.rippleMat = null;
    this.pelletMat = null;
    this.dropletMat = null;
    this.fireflyMat = null;
    this.petalRedMat = null;
    this.petalGoldMat = null;
  }
}
