import {
  Color3,
  CreateSphereVertexData,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  Scene,
  Texture,
  TransformNode,
  Vector3,
  VertexBuffer,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import type { CanteenDish } from "./menuData";

export interface SteamPuffHandle {
  readonly mesh: Mesh;
  readonly baseLocal: Vector3;
  readonly phase: number;
  readonly riseHeight: number;
  readonly speed: number;
  readonly swayAmp: number;
}

export interface MealTrayHandle {
  readonly root: TransformNode;
  readonly steamPuffs: readonly SteamPuffHandle[];
  readonly steamMaterial: PBRMaterial;
  readonly triangleCount: number;
}

type CellCoord = readonly [col: number, row: number];

const DISH_ATLAS_CELL: Readonly<Record<string, CellCoord>> = {
  rice: [0, 0],
  chili_pork: [1, 0],
  sweet_sour_ribs: [2, 0],
  tomato_egg: [0, 1],
  dry_pot_potato: [1, 1],
  chopped_chili_noodles: [2, 1],
  pan_fried_chicken: [0, 2],
  seaweed_egg_soup: [1, 2],
  iced_mung_bean: [2, 2],
};

function seededRng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function meshTris(mesh: Mesh): number {
  return Math.round(mesh.getTotalIndices() / 3);
}

/** Remap standard [0, 1] UVs on a mesh into a sub-rectangle of an atlas with bilinear gutter padding. */
function remapUvsToRect(
  mesh: Mesh,
  u0: number,
  v0: number,
  u1: number,
  v1: number,
  padU = 0,
  padV = 0,
): void {
  const raw = mesh.getVerticesData(VertexBuffer.UVKind);
  if (!raw) return;
  const minU = u0 + padU;
  const spanU = Math.max(0.001, u1 - padU - minU);
  const minV = v0 + padV;
  const spanV = Math.max(0.001, v1 - padV - minV);
  const next = new Float32Array(raw.length);
  for (let i = 0; i < raw.length; i += 2) {
    next[i] = minU + raw[i] * spanU;
    next[i + 1] = minV + raw[i + 1] * spanV;
  }
  mesh.setVerticesData(VertexBuffer.UVKind, next);
}

/** Remap planar top-down UVs for dome/mound meshes into a 3x3 dish atlas cell (invertY = true). */
function remapTopDownToAtlasCell(mesh: Mesh, col: number, row: number, radiusX: number, radiusZ: number): void {
  const pos = mesh.getVerticesData(VertexBuffer.PositionKind);
  const uv = mesh.getVerticesData(VertexBuffer.UVKind);
  if (!pos || !uv) return;
  const cell = 1 / 3;
  const inset = 0.016;
  const u0 = col * cell + inset;
  const u1 = (col + 1) * cell - inset;
  // With DynamicTexture.update(true), canvas row 0 (top) maps to Babylon v ∈ [2/3, 1].
  const v0 = 1 - (row + 1) * cell + inset;
  const v1 = 1 - row * cell - inset;
  const next = new Float32Array(uv.length);
  const invX = 1 / Math.max(0.001, radiusX * 2);
  const invZ = 1 / Math.max(0.001, radiusZ * 2);
  for (let i = 0; i < uv.length; i += 2) {
    const vi = (i / 2) * 3;
    const nu = Math.max(0, Math.min(1, 0.5 + pos[vi] * invX));
    const nv = Math.max(0, Math.min(1, 0.5 + pos[vi + 2] * invZ));
    next[i] = u0 + nu * (u1 - u0);
    next[i + 1] = v0 + nv * (v1 - v0);
  }
  mesh.setVerticesData(VertexBuffer.UVKind, next);
}

/** Remap a 2D disc/lathe surface directly to one 3x3 atlas cell. */
function remapUnitUvsToAtlasCell(mesh: Mesh, col: number, row: number): void {
  const cell = 1 / 3;
  const inset = 0.018;
  remapUvsToRect(
    mesh,
    col * cell,
    1 - (row + 1) * cell,
    (col + 1) * cell,
    1 - row * cell,
    inset,
    inset,
  );
}

/** 1) 256x256 brushed 304 stainless steel map: R=AO/cavity, G=roughness (~0.26-0.37), B=metalness (~0.85-0.93). */
function createBrushedSteelTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const size = 256;
  const tex = new DynamicTexture("V3_CANTEEN_STEEL_TEX", { width: size, height: size }, scene, true);
  scope.own(tex);
  tex.wrapU = Texture.WRAP_ADDRESSMODE;
  tex.wrapV = Texture.WRAP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;
  const img = ctx.createImageData(size, size);
  const data = img.data;
  const rng = seededRng(3042026);

  // Per-row directional brush streak offsets for crisp stainless anisotropy
  const rowBias = new Float32Array(size);
  for (let y = 0; y < size; y++) {
    rowBias[y] = (rng() - 0.5) * 18 + Math.sin((y / size) * Math.PI * 10) * 5;
  }

  for (let y = 0; y < size; y++) {
    // Subtle pressed edge vignette mimicking stamped stainless tray rim falloff
    const dy = Math.abs(y / (size - 1) - 0.5) * 2;
    const edge = Math.pow(dy, 3.0) * 14;
    let streak = rowBias[y];
    for (let x = 0; x < size; x++) {
      const dx = Math.abs(x / (size - 1) - 0.5) * 2;
      const corner = Math.pow(Math.max(dx, dy), 4.0) * 10;
      streak = streak * 0.9 + (rng() - 0.5) * 12;
      const glossWave = Math.sin((x * 0.045 + y * 0.008) * Math.PI) * 7;
      // R channel serves subtle bump height variation; G controls PBR roughness; B controls metallic.
      const height = Math.max(90, Math.min(220, 148 + streak * 1.4 - edge * 0.6));
      const roughG = Math.max(58, Math.min(104, 77 - glossWave * 0.65 + streak * 0.35 + corner));
      const metalB = Math.max(212, Math.min(240, 226 - corner * 0.5 + glossWave * 0.35));
      const idx = (y * size + x) * 4;
      data[idx] = height;
      data[idx + 1] = roughG;
      data[idx + 2] = metalB;
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  tex.update(true);
  return tex;
}

/** 2) 512x512 shared 3x3 dish atlas: crisp appetizing Hunan dishes, rice, noodles, soup, iced mung bean. */
function createDishAtlasTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const size = 512;
  const tex = new DynamicTexture("V3_CANTEEN_DISH_ATLAS_TEX", { width: size, height: size }, scene, true);
  scope.own(tex);
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;
  const rng = seededRng(884812);
  const c = size / 3;

  const cellOrigin = (col: number, row: number): [number, number] => [col * c, row * c];
  const fillCell = (col: number, row: number, base: string, inner: string, outer: string) => {
    const [x, y] = cellOrigin(col, row);
    ctx.fillStyle = base;
    ctx.fillRect(x, y, c + 1, c + 1);
    const g = ctx.createRadialGradient(x + c * 0.45, y + c * 0.42, c * 0.06, x + c * 0.5, y + c * 0.5, c * 0.58);
    g.addColorStop(0, inner);
    g.addColorStop(1, outer);
    ctx.fillStyle = g;
    ctx.fillRect(x, y, c + 1, c + 1);
  };

  // (0,0) Fluffy steamed white rice + delicate black sesame specks
  {
    const [x, y] = cellOrigin(0, 0);
    fillCell(0, 0, "#efeae0", "#fffdf7", "#ded5c4");
    for (let i = 0; i < 420; i++) {
      const gx = x + 6 + rng() * (c - 12);
      const gy = y + 6 + rng() * (c - 12);
      const ang = rng() * Math.PI;
      ctx.save();
      ctx.translate(gx, gy);
      ctx.rotate(ang);
      ctx.fillStyle = rng() > 0.35 ? "rgba(255,253,246,0.92)" : "rgba(222,213,196,0.85)";
      ctx.beginPath();
      ctx.ellipse(0, 0, 5.2, 2.5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgba(182,170,150,0.28)";
      ctx.lineWidth = 0.7;
      ctx.stroke();
      ctx.restore();
    }
    // Delicate roasted black sesame near center crown
    for (let i = 0; i < 18; i++) {
      const r = rng() * c * 0.28;
      const a = rng() * Math.PI * 2;
      ctx.save();
      ctx.translate(x + c * 0.5 + Math.cos(a) * r, y + c * 0.5 + Math.sin(a) * r);
      ctx.rotate(rng() * Math.PI);
      ctx.fillStyle = "#221e1c";
      ctx.beginPath();
      ctx.ellipse(0, 0, 2.8, 1.5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  // (1,0) chili_pork — 辣椒炒肉: soy-braised pork slices + glossy chili oil + green & red peppers
  {
    const [x, y] = cellOrigin(1, 0);
    fillCell(1, 0, "#5c2716", "#7a341c", "#3e170b");
    for (let i = 0; i < 55; i++) {
      const px = x + 10 + rng() * (c - 20);
      const py = y + 10 + rng() * (c - 20);
      ctx.save();
      ctx.translate(px, py);
      ctx.rotate(rng() * Math.PI);
      const kind = rng();
      if (kind < 0.48) {
        ctx.fillStyle = rng() > 0.4 ? "#8b4227" : "#6c311a";
        ctx.beginPath();
        ctx.ellipse(0, 0, 14 + rng() * 6, 7 + rng() * 3, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(235,190,145,0.28)";
        ctx.fillRect(-6, -2, 12, 3);
      } else if (kind < 0.84) {
        ctx.fillStyle = rng() > 0.35 ? "#3a7d2c" : "#2b6320";
        ctx.beginPath();
        ctx.ellipse(0, 0, 12 + rng() * 4, 5.5, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(165,220,120,0.3)";
        ctx.fillRect(-5, -1.5, 8, 2);
      } else {
        ctx.fillStyle = "#c92a1d";
        ctx.beginPath();
        ctx.ellipse(0, 0, 8.5, 4.2, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
    // Red oil specular pools
    for (let i = 0; i < 16; i++) {
      ctx.fillStyle = "rgba(240,120,45,0.22)";
      ctx.beginPath();
      ctx.arc(x + 18 + rng() * (c - 36), y + 18 + rng() * (c - 36), 4 + rng() * 8, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // (2,0) sweet_sour_ribs — 糖醋排骨: amber caramelized ribs + white bone highlights + sesame
  {
    const [x, y] = cellOrigin(2, 0);
    fillCell(2, 0, "#5c1f10", "#8e3315", "#431208");
    for (let i = 0; i < 30; i++) {
      ctx.save();
      ctx.translate(x + 18 + rng() * (c - 36), y + 18 + rng() * (c - 36));
      ctx.rotate(rng() * Math.PI);
      ctx.fillStyle = rng() > 0.3 ? "#a63d17" : "#802910";
      ctx.beginPath();
      ctx.roundRect(-16, -9, 32, 18, 6);
      ctx.fill();
      ctx.fillStyle = "rgba(255,195,120,0.38)";
      ctx.beginPath();
      ctx.ellipse(-4, -3, 9, 3, 0, 0, Math.PI * 2);
      ctx.fill();
      if (rng() > 0.55) {
        ctx.fillStyle = "#efe5d4";
        ctx.beginPath();
        ctx.arc(14, 0, 3.5, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
    for (let i = 0; i < 28; i++) {
      ctx.fillStyle = "#f4e6c9";
      ctx.beginPath();
      ctx.ellipse(x + 14 + rng() * (c - 28), y + 14 + rng() * (c - 28), 2.3, 1.3, rng() * Math.PI, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // (0,1) tomato_egg — 番茄炒蛋: fluffy golden scrambled egg + vivid tomato chunks + green scallions
  {
    const [x, y] = cellOrigin(0, 1);
    fillCell(0, 1, "#be3a22", "#d94f28", "#982614");
    for (let i = 0; i < 48; i++) {
      ctx.save();
      ctx.translate(x + 14 + rng() * (c - 28), y + 14 + rng() * (c - 28));
      ctx.rotate(rng() * Math.PI);
      if (rng() > 0.44) {
        ctx.fillStyle = rng() > 0.35 ? "#f2b72e" : "#f7cb4f";
        ctx.beginPath();
        ctx.ellipse(0, 0, 15 + rng() * 6, 9 + rng() * 4, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(255,244,185,0.4)";
        ctx.beginPath();
        ctx.ellipse(-3, -2, 7, 3, 0, 0, Math.PI * 2);
        ctx.fill();
      } else {
        ctx.fillStyle = rng() > 0.4 ? "#d63522" : "#b82819";
        ctx.beginPath();
        ctx.ellipse(0, 0, 12 + rng() * 5, 8 + rng() * 3, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
    for (let i = 0; i < 24; i++) {
      ctx.strokeStyle = "#3f8d38";
      ctx.lineWidth = 2.6;
      ctx.beginPath();
      ctx.arc(x + 16 + rng() * (c - 32), y + 16 + rng() * (c - 32), 2.5, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  // (1,1) dry_pot_potato — 干锅土豆片: crisp seared golden potato discs + chili bits
  {
    const [x, y] = cellOrigin(1, 1);
    fillCell(1, 1, "#7a4319", "#9d5b20", "#552b0d");
    for (let i = 0; i < 28; i++) {
      const px = x + 22 + rng() * (c - 44);
      const py = y + 22 + rng() * (c - 44);
      const rad = 13 + rng() * 7;
      ctx.fillStyle = "#5c2c0e";
      ctx.beginPath();
      ctx.arc(px, py, rad + 1.5, 0, Math.PI * 2);
      ctx.fill();
      const pg = ctx.createRadialGradient(px - 3, py - 3, 2, px, py, rad);
      pg.addColorStop(0, "#e9be58");
      pg.addColorStop(0.76, "#cf9635");
      pg.addColorStop(1, "#8d4e18");
      ctx.fillStyle = pg;
      ctx.beginPath();
      ctx.arc(px, py, rad, 0, Math.PI * 2);
      ctx.fill();
    }
    for (let i = 0; i < 16; i++) {
      ctx.save();
      ctx.translate(x + 14 + rng() * (c - 28), y + 14 + rng() * (c - 28));
      ctx.rotate(rng() * Math.PI);
      ctx.fillStyle = rng() > 0.35 ? "#a82418" : "#448a34";
      ctx.fillRect(-5, -2.5, 10, 5);
      ctx.restore();
    }
  }

  // (2,1) chopped_chili_noodles — 剁椒肉丝粉: red oil Hunan broth + coiled white rice noodles + chopped chili
  {
    const [x, y] = cellOrigin(2, 1);
    fillCell(2, 1, "#9a2d18", "#bf4620", "#701d0e");
    // Coiled silky rice noodle ribbons
    for (let i = 0; i < 26; i++) {
      ctx.strokeStyle = rng() > 0.25 ? "rgba(248,238,218,0.88)" : "rgba(235,198,162,0.82)";
      ctx.lineWidth = 4.2;
      ctx.lineCap = "round";
      const sx = x + c * (0.2 + rng() * 0.6);
      const sy = y + c * (0.2 + rng() * 0.6);
      const r = 18 + rng() * 24;
      const a0 = rng() * Math.PI * 2;
      ctx.beginPath();
      ctx.arc(sx, sy, r, a0, a0 + 1.4 + rng() * 1.1);
      ctx.stroke();
    }
    // Fermented red chopped chili cluster at center
    for (let i = 0; i < 38; i++) {
      const r = rng() * 34;
      const a = rng() * Math.PI * 2;
      ctx.fillStyle = rng() > 0.35 ? "#c92718" : "#e34a27";
      ctx.beginPath();
      ctx.arc(x + c * 0.5 + Math.cos(a) * r, y + c * 0.5 + Math.sin(a) * r, 3.2 + rng() * 2.5, 0, Math.PI * 2);
      ctx.fill();
    }
    for (let i = 0; i < 20; i++) {
      ctx.strokeStyle = "#48993b";
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.arc(x + 22 + rng() * (c - 44), y + 22 + rng() * (c - 44), 2.8, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  // (0,2) pan_fried_chicken — 香煎鸡排: golden crispy panko cutlet + seared crust striations
  {
    const [x, y] = cellOrigin(0, 2);
    fillCell(0, 2, "#b57429", "#d99a3e", "#874f16");
    for (let i = 0; i < 360; i++) {
      ctx.fillStyle =
        rng() > 0.5
          ? `rgba(242,196,102,${0.45 + rng() * 0.4})`
          : `rgba(138,76,20,${0.35 + rng() * 0.35})`;
      ctx.beginPath();
      ctx.arc(x + 6 + rng() * (c - 12), y + 6 + rng() * (c - 12), 2.2 + rng() * 3.8, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.strokeStyle = "rgba(104,48,12,0.34)";
    ctx.lineWidth = 7;
    for (let k = -1; k <= 2; k++) {
      ctx.beginPath();
      ctx.moveTo(x + 12, y + c * (0.25 + k * 0.22));
      ctx.lineTo(x + c - 12, y + c * (0.12 + k * 0.22));
      ctx.stroke();
    }
  }

  // (1,2) seaweed_egg_soup — 紫菜蛋花汤: luminous clear amber broth + ruffled dark seaweed + silky egg wisps
  {
    const [x, y] = cellOrigin(1, 2);
    fillCell(1, 2, "#8f7a3e", "#b9a356", "#6c5d2c");
    // Wispy golden egg-drop flowers
    for (let i = 0; i < 24; i++) {
      ctx.strokeStyle = "rgba(250,224,116,0.72)";
      ctx.lineWidth = 3.5 + rng() * 2.5;
      ctx.lineCap = "round";
      const ex = x + 22 + rng() * (c - 44);
      const ey = y + 22 + rng() * (c - 44);
      ctx.beginPath();
      ctx.moveTo(ex, ey);
      ctx.quadraticCurveTo(ex + (rng() - 0.5) * 32, ey + (rng() - 0.5) * 32, ex + (rng() - 0.5) * 44, ey + (rng() - 0.5) * 44);
      ctx.stroke();
    }
    // Dark emerald ruffled seaweed shreds
    for (let i = 0; i < 28; i++) {
      ctx.fillStyle = rng() > 0.35 ? "rgba(31,58,34,0.86)" : "rgba(44,77,42,0.78)";
      ctx.save();
      ctx.translate(x + 18 + rng() * (c - 36), y + 18 + rng() * (c - 36));
      ctx.rotate(rng() * Math.PI);
      ctx.beginPath();
      ctx.ellipse(0, 0, 12 + rng() * 9, 4 + rng() * 3, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    // Tiny sesame oil pearls
    for (let i = 0; i < 18; i++) {
      ctx.fillStyle = "rgba(255,244,185,0.48)";
      ctx.beginPath();
      ctx.arc(x + 20 + rng() * (c - 40), y + 20 + rng() * (c - 40), 1.8 + rng() * 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // (2,2) iced_mung_bean — 冰镇绿豆沙: cool velvety sage green + soft mung bean specks
  {
    const [x, y] = cellOrigin(2, 2);
    fillCell(2, 2, "#6e8f58", "#89ad6d", "#557242");
    for (let i = 0; i < 160; i++) {
      ctx.fillStyle =
        rng() > 0.5
          ? `rgba(74,98,55,${0.32 + rng() * 0.32})`
          : `rgba(176,204,148,${0.28 + rng() * 0.25})`;
      ctx.beginPath();
      ctx.arc(x + 8 + rng() * (c - 16), y + 8 + rng() * (c - 16), 1.5 + rng() * 2.8, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  tex.update(true);
  return tex;
}

/** 3) 128x128 dual-region alpha texture: left half = feathered steam wisp, right half = soft rounded AO shadow. */
function createSteamAndShadowTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const size = 128;
  const tex = new DynamicTexture("V3_CANTEEN_SOFT_TEX", { width: size, height: size }, scene, true);
  tex.hasAlpha = true;
  scope.own(tex);
  tex.wrapU = Texture.CLAMP_ADDRESSMODE;
  tex.wrapV = Texture.CLAMP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;
  ctx.clearRect(0, 0, size, size);

  // Left half (x: 0..64): soft billowing vertical Gaussian steam plume with wide clear border
  const drawLobe = (cx: number, cy: number, rx: number, ry: number, alpha: number) => {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry / rx);
    const g = ctx.createRadialGradient(0, 0, 1, 0, 0, rx);
    g.addColorStop(0, `rgba(255,252,246,${alpha})`);
    g.addColorStop(0.45, `rgba(255,250,242,${alpha * 0.55})`);
    g.addColorStop(1, "rgba(255,250,242,0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(0, 0, rx, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  };
  drawLobe(32, 74, 18, 30, 0.72);
  drawLobe(25, 52, 14, 24, 0.55);
  drawLobe(39, 44, 13, 22, 0.45);
  drawLobe(32, 28, 12, 18, 0.32);

  // Right half (x: 64..128): soft rounded-rectangle AO / table contact shadow
  ctx.save();
  ctx.filter = "blur(5px)";
  ctx.fillStyle = "rgba(18,16,14,0.92)";
  ctx.beginPath();
  ctx.roundRect(74, 20, 44, 88, 14);
  ctx.fill();
  ctx.restore();

  tex.update(true);
  return tex;
}

/** Smooth closed ellipsoid (segments=2 + dedupTopBottomIndices = 48 tris vs segments=6 = 256 tris). */
function createRoundedSphere(name: string, scene: Scene, segments = 2): Mesh {
  const mesh = new Mesh(name, scene);
  CreateSphereVertexData({
    diameter: 1,
    segments,
    dedupTopBottomIndices: true,
    sideOrientation: Mesh.FRONTSIDE,
  }).applyToMesh(mesh, false);
  return mesh;
}

/** Smooth 3-ring rounded dish mound with planar top-down UVs (exact 48 tris, zero pole pinching). */
function createDishMound(
  name: string,
  scene: Scene,
  radiusX: number,
  radiusZ: number,
  height: number,
  atlasCell: CellCoord,
  tessellation = 12,
): Mesh {
  const profile = [
    new Vector3(0.98, 0.0, 0),
    new Vector3(0.84, height * 0.62, 0),
    new Vector3(0.46, height * 0.96, 0),
    new Vector3(0.002, height, 0),
  ];
  const mesh = MeshBuilder.CreateLathe(
    name,
    { shape: profile, tessellation, sideOrientation: Mesh.FRONTSIDE },
    scene,
  );
  mesh.scaling.set(radiusX, 1, radiusZ);
  mesh.bakeCurrentTransformIntoVertices();
  remapTopDownToAtlasCell(mesh, atlasCell[0], atlasCell[1], radiusX, radiusZ);
  mesh.isPickable = false;
  return mesh;
}

/** Glazed porcelain bowl via CreateLathe: single-sided hollow profile with foot ring, lip & inner basin (~182 tris). */
function createPorcelainBowl(name: string, scene: Scene, outerRadius = 0.068, height = 0.056): Mesh {
  // Outside foot -> flared belly -> outer lip -> inner rim -> inner wall -> inner floor (FRONTSIDE normals face out & up!)
  const profile = [
    new Vector3(outerRadius * 0.50, 0.0, 0),
    new Vector3(outerRadius * 0.56, height * 0.14, 0),
    new Vector3(outerRadius * 0.88, height * 0.48, 0),
    new Vector3(outerRadius * 1.00, height * 0.94, 0),
    new Vector3(outerRadius * 0.95, height * 1.00, 0),
    new Vector3(outerRadius * 0.84, height * 0.58, 0),
    new Vector3(outerRadius * 0.48, height * 0.24, 0),
  ];
  const mesh = MeshBuilder.CreateLathe(
    name,
    { shape: profile, tessellation: 14, sideOrientation: Mesh.FRONTSIDE },
    scene,
  );
  // Paint subtle warm ochre-red glaze band around the outer lip ring (profile index 3)
  const pos = mesh.getVerticesData(VertexBuffer.PositionKind);
  if (pos) {
    const vCount = pos.length / 3;
    const colors = new Float32Array(vCount * 4);
    for (let i = 0; i < vCount; i++) {
      const py = pos[i * 3 + 1];
      const pr = Math.hypot(pos[i * 3], pos[i * 3 + 2]);
      const isRimLine = py > height * 0.87 && py < height * 0.985 && pr > outerRadius * 0.965;
      if (isRimLine) {
        colors[i * 4] = 0.66;
        colors[i * 4 + 1] = 0.24;
        colors[i * 4 + 2] = 0.16;
      } else {
        colors[i * 4] = 0.96;
        colors[i * 4 + 1] = 0.95;
        colors[i * 4 + 2] = 0.91;
      }
      colors[i * 4 + 3] = 1.0;
    }
    mesh.setVerticesData(VertexBuffer.ColorKind, colors);
  }
  mesh.isPickable = false;
  return mesh;
}

/**
 * Builds the V3 brushed 304 stainless steel 5-compartment canteen tray, glazed porcelain bowls,
 * layered 3D Hunan dishes, ceramic chopstick rest, tapered bamboo chopsticks, and 7 feathered steam wisps.
 * Local coordinates assume root.rotation.y = Math.PI so +X = player right, -X = player left,
 * +Z = far (top row), -Z = near (bottom row).
 */
export function buildCanteenMealTray(
  scene: Scene,
  scope: ResourceScope,
  dishes: readonly CanteenDish[],
  worldPos: Vector3,
): MealTrayHandle {
  let triCount = 0;
  const track = <T extends Mesh>(m: T): T => {
    m.isPickable = false;
    scope.own(m);
    triCount += meshTris(m);
    return m;
  };

  // Register the 3 procedural textures first so LIFO scope teardown disposes meshes -> materials -> textures.
  const steelTex = createBrushedSteelTexture(scene, scope);
  const dishAtlasTex = createDishAtlasTexture(scene, scope);
  const softTex = createSteamAndShadowTexture(scene, scope);

  const root = new TransformNode("V3_CANTEEN_TRAY_ROOT", scene);
  root.position.copyFrom(worldPos);
  // Orient so local -X is player left, +X is player right, +Z is away/top row, -Z is near/bottom row.
  root.rotation.y = Math.PI;
  scope.own(root);

  // ---------------- Shared PBR Materials ----------------
  const steelMat = new PBRMaterial("V3_CANTEEN_STEEL_MAT", scene);
  steelMat.albedoColor = new Color3(0.79, 0.81, 0.84);
  steelMat.metallic = 1.0;
  steelMat.roughness = 1.0;
  steelMat.metallicTexture = steelTex;
  steelMat.useRoughnessFromMetallicTextureAlpha = false;
  steelMat.useRoughnessFromMetallicTextureGreen = true;
  steelMat.useMetallnessFromMetallicTextureBlue = true;
  steelMat.bumpTexture = steelTex;
  steelMat.bumpTexture.level = 0.2;
  steelMat.environmentIntensity = 0.95;
  scope.own(steelMat);

  const porcelainMat = new PBRMaterial("V3_CANTEEN_PORCELAIN_MAT", scene);
  porcelainMat.albedoColor = Color3.White();
  porcelainMat.metallic = 0.04;
  porcelainMat.roughness = 0.16;
  porcelainMat.clearCoat.isEnabled = true;
  porcelainMat.clearCoat.intensity = 0.68;
  porcelainMat.clearCoat.roughness = 0.1;
  porcelainMat.environmentIntensity = 0.95;
  scope.own(porcelainMat);

  const riceMat = new PBRMaterial("V3_CANTEEN_RICE_MAT", scene);
  riceMat.albedoTexture = dishAtlasTex;
  riceMat.albedoColor = new Color3(1.0, 0.985, 0.945);
  riceMat.emissiveColor = new Color3(0.065, 0.060, 0.050);
  riceMat.metallic = 0.02;
  riceMat.roughness = 0.62;
  scope.own(riceMat);

  const glazeDishMat = new PBRMaterial("V3_CANTEEN_GLAZE_DISH_MAT", scene);
  glazeDishMat.albedoTexture = dishAtlasTex;
  glazeDishMat.metallic = 0.03;
  glazeDishMat.roughness = 0.25;
  glazeDishMat.clearCoat.isEnabled = true;
  glazeDishMat.clearCoat.intensity = 0.48;
  glazeDishMat.clearCoat.roughness = 0.14;
  scope.own(glazeDishMat);

  const ribGlazeMat = new PBRMaterial("V3_CANTEEN_RIB_GLAZE_MAT", scene);
  ribGlazeMat.albedoColor = new Color3(0.68, 0.22, 0.09);
  ribGlazeMat.metallic = 0.04;
  ribGlazeMat.roughness = 0.2;
  ribGlazeMat.clearCoat.isEnabled = true;
  ribGlazeMat.clearCoat.intensity = 0.72;
  ribGlazeMat.clearCoat.roughness = 0.1;
  scope.own(ribGlazeMat);

  const crispyMat = new PBRMaterial("V3_CANTEEN_CRISPY_MAT", scene);
  crispyMat.albedoTexture = dishAtlasTex;
  crispyMat.metallic = 0.02;
  crispyMat.roughness = 0.52;
  scope.own(crispyMat);

  const soupMat = new PBRMaterial("V3_CANTEEN_SOUP_MAT", scene);
  soupMat.albedoTexture = dishAtlasTex;
  soupMat.metallic = 0.02;
  soupMat.roughness = 0.08;
  soupMat.clearCoat.isEnabled = true;
  soupMat.clearCoat.intensity = 0.85;
  soupMat.clearCoat.roughness = 0.06;
  scope.own(soupMat);

  const accentPalette = new Map<string, PBRMaterial>();
  const accentMat = (hex: string, roughness = 0.34, clearCoat = 0.32): PBRMaterial => {
    const key = `${hex}_${roughness}_${clearCoat}`;
    const cached = accentPalette.get(key);
    if (cached) return cached;
    const m = new PBRMaterial(`V3_CANTEEN_ACC_${accentPalette.size}`, scene);
    m.albedoColor = Color3.FromHexString(hex);
    m.metallic = 0.02;
    m.roughness = roughness;
    if (clearCoat > 0) {
      m.clearCoat.isEnabled = true;
      m.clearCoat.intensity = clearCoat;
      m.clearCoat.roughness = 0.14;
    }
    scope.own(m);
    accentPalette.set(key, m);
    return m;
  };

  const iceMat = new PBRMaterial("V3_CANTEEN_ICE_MAT", scene);
  iceMat.albedoColor = new Color3(0.88, 0.96, 0.98);
  iceMat.metallic = 0.0;
  iceMat.roughness = 0.06;
  iceMat.alpha = 0.56;
  iceMat.clearCoat.isEnabled = true;
  iceMat.clearCoat.intensity = 0.9;
  iceMat.clearCoat.roughness = 0.04;
  scope.own(iceMat);

  const woodMat = new PBRMaterial("V3_CANTEEN_WOOD_MAT", scene);
  woodMat.albedoColor = Color3.FromHexString("#B88346");
  woodMat.metallic = 0.02;
  woodMat.roughness = 0.46;
  scope.own(woodMat);

  const shadowMat = new PBRMaterial("V3_CANTEEN_AO_MAT", scene);
  shadowMat.unlit = true;
  shadowMat.albedoTexture = softTex;
  shadowMat.useAlphaFromAlbedoTexture = true;
  shadowMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
  shadowMat.albedoColor = new Color3(0.18, 0.16, 0.14);
  shadowMat.alpha = 0.34;
  shadowMat.disableDepthWrite = true;
  scope.own(shadowMat);

  const wellAoMat = new PBRMaterial("V3_CANTEEN_WELL_AO_MAT", scene);
  wellAoMat.unlit = true;
  wellAoMat.albedoTexture = softTex;
  wellAoMat.useAlphaFromAlbedoTexture = true;
  wellAoMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
  wellAoMat.albedoColor = new Color3(0.24, 0.27, 0.31);
  wellAoMat.alpha = 0.28;
  wellAoMat.disableDepthWrite = true;
  scope.own(wellAoMat);

  const steamMat = new PBRMaterial("V3_CANTEEN_STEAM_MAT", scene);
  steamMat.unlit = true;
  steamMat.albedoTexture = softTex;
  steamMat.useAlphaFromAlbedoTexture = true;
  steamMat.transparencyMode = PBRMaterial.PBRMATERIAL_ALPHABLEND;
  steamMat.albedoColor = new Color3(0.99, 0.97, 0.93);
  steamMat.emissiveColor = new Color3(0.98, 0.96, 0.92);
  steamMat.alpha = 0.27;
  steamMat.disableDepthWrite = true;
  steamMat.backFaceCulling = false;
  scope.own(steamMat);

  // ---------------- 1. Brushed 304 Stainless Steel 5-Compartment Tray ----------------
  const trayW = 0.44;
  const trayD = 0.32;
  const hx = trayW * 0.5;
  const hz = trayD * 0.5;

  // Table contact shadow under tray (0.48m x 0.36m)
  const tableShadow = track(
    MeshBuilder.CreateGround("V3_CANTEEN_TABLE_SHADOW", { width: 0.48, height: 0.36 }, scene),
  );
  tableShadow.parent = root;
  tableShadow.position.set(0, 0.0012, 0);
  remapUvsToRect(tableShadow, 0.52, 0.04, 0.98, 0.96);
  tableShadow.material = shadowMat;

  // Recessed floor plate at y = 0.003m
  const floorPlate = track(
    MeshBuilder.CreateBox("V3_CANTEEN_TRAY_FLOOR", { width: trayW - 0.008, height: 0.006, depth: trayD - 0.008 }, scene),
  );
  floorPlate.parent = root;
  floorPlate.position.y = 0.004;
  floorPlate.material = steelMat;

  // 4 outer canted walls rising to y = 0.023m
  const wallSpecs: Array<[string, number, number, number, number, number, number]> = [
    ["N", 0, hz - 0.005, trayW - 0.004, 0.011, -0.18, 0],
    ["S", 0, -hz + 0.005, trayW - 0.004, 0.011, 0.18, 0],
    ["W", -hx + 0.005, 0, 0.011, trayD - 0.004, 0, -0.18],
    ["E", hx - 0.005, 0, 0.011, trayD - 0.004, 0, 0.18],
  ];
  for (const [id, x, z, w, d, rx, rz] of wallSpecs) {
    const wall = track(MeshBuilder.CreateBox(`V3_CANTEEN_WALL_${id}`, { width: w, height: 0.022, depth: d }, scene));
    wall.parent = root;
    wall.position.set(x, 0.014, z);
    wall.rotation.set(rx, 0, rz);
    wall.material = steelMat;
  }

  // 4 rolled tubular rim edges catching canteen ceiling highlights
  const rimDiam = 0.013;
  const addRimTube = (name: string, length: number, px: number, pz: number, horiz: boolean) => {
    const tube = track(
      MeshBuilder.CreateCylinder(
        name,
        { diameter: rimDiam, height: length, tessellation: 8, cap: Mesh.NO_CAP },
        scene,
      ),
    );
    tube.parent = root;
    tube.position.set(px, 0.024, pz);
    if (horiz) tube.rotation.z = Math.PI * 0.5;
    else tube.rotation.x = Math.PI * 0.5;
    tube.material = steelMat;
  };
  addRimTube("V3_CANTEEN_RIM_N", trayW - 0.012, 0, hz, true);
  addRimTube("V3_CANTEEN_RIM_S", trayW - 0.012, 0, -hz, true);
  addRimTube("V3_CANTEEN_RIM_W", trayD - 0.012, -hx, 0, false);
  addRimTube("V3_CANTEEN_RIM_E", trayD - 0.012, hx, 0, false);

  // 4 rounded corner balls sealing the rolled rim joints
  const cornerPts: Array<[string, number, number]> = [
    ["NW", -hx + 0.002, hz - 0.002],
    ["NE", hx - 0.002, hz - 0.002],
    ["SW", -hx + 0.002, -hz + 0.002],
    ["SE", hx - 0.002, -hz + 0.002],
  ];
  for (const [id, cx, cz] of cornerPts) {
    const corner = track(
      MeshBuilder.CreatePolyhedron(
        `V3_CANTEEN_CORNER_${id}`,
        { type: 3, size: rimDiam * 0.54 },
        scene,
      ),
    );
    corner.parent = root;
    corner.position.set(cx, 0.024, cz);
    corner.material = steelMat;
  }

  // Internal stamped rounded divider ribs forming 5 recessed compartments:
  // Top row (z ∈ [+0.004, +0.152]): 3 dish wells at x = -0.140, 0.000, +0.140
  // Bottom row (z ∈ [-0.152, -0.004]): wide rice well x = -0.098, soup/4th dish well x = +0.115
  const addDivider = (name: string, length: number, px: number, pz: number, horiz: boolean) => {
    const base = track(
      MeshBuilder.CreateBox(
        `${name}_BASE`,
        { width: horiz ? length : 0.011, height: 0.017, depth: horiz ? 0.011 : length },
        scene,
      ),
    );
    base.parent = root;
    base.position.set(px, 0.013, pz);
    base.material = steelMat;

    const crest = track(
      MeshBuilder.CreateCylinder(
        `${name}_TOP`,
        { diameter: 0.011, height: length, tessellation: 6, cap: Mesh.NO_CAP },
        scene,
      ),
    );
    crest.parent = root;
    crest.position.set(px, 0.0215, pz);
    if (horiz) crest.rotation.z = Math.PI * 0.5;
    else crest.rotation.x = Math.PI * 0.5;
    crest.material = steelMat;
  };
  addDivider("V3_CANTEEN_DIV_H", trayW - 0.016, 0, 0.0, true);
  addDivider("V3_CANTEEN_DIV_TOP_L", 0.146, -0.072, 0.076, false);
  addDivider("V3_CANTEEN_DIV_TOP_R", 0.146, 0.072, 0.076, false);
  addDivider("V3_CANTEEN_DIV_BOT", 0.146, 0.016, -0.076, false);

  // Inner well soft AO patches inside all 5 recessed wells
  const wellRects: Array<[string, number, number, number, number]> = [
    ["UL", -0.142, 0.076, 0.122, 0.132],
    ["UC", 0.0, 0.076, 0.124, 0.132],
    ["UR", 0.142, 0.076, 0.122, 0.132],
    ["BL", -0.098, -0.076, 0.205, 0.132],
    ["BR", 0.115, -0.076, 0.172, 0.132],
  ];
  for (const [id, wx, wz, ww, wd] of wellRects) {
    const ao = track(MeshBuilder.CreateGround(`V3_CANTEEN_WELL_AO_${id}`, { width: ww, height: wd }, scene));
    ao.parent = root;
    ao.position.set(wx, 0.0076, wz);
    remapUvsToRect(ao, 0.52, 0.04, 0.98, 0.96);
    ao.material = wellAoMat;
  }

  // ---------------- 2. Steaming Rice Mound (Lower-Left Wide Well) ----------------
  const riceMound = track(
    createDishMound("V3_CANTEEN_RICE", scene, 0.076, 0.056, 0.046, DISH_ATLAS_CELL.rice, 20),
  );
  riceMound.parent = root;
  riceMound.position.set(-0.098, 0.0075, -0.076);
  riceMound.material = riceMat;

  const ricePuffCoords: Array<[number, number, number]> = [
    [-0.112, 0.038, -0.072],
    [-0.084, 0.037, -0.080],
    [-0.098, 0.043, -0.068],
  ];
  ricePuffCoords.forEach(([px, py, pz], idx) => {
    const puff = track(createRoundedSphere(`V3_CANTEEN_RICE_PUFF_${idx}`, scene, 2));
    remapTopDownToAtlasCell(puff, DISH_ATLAS_CELL.rice[0], DISH_ATLAS_CELL.rice[1], 0.5, 0.5);
    puff.parent = root;
    puff.position.set(px, py, pz);
    puff.scaling.set(0.052, 0.022, 0.044);
    puff.material = riceMat;
  });

  // 4 subtle black sesame specks perched on crown
  const sesameMat = accentMat("#1E1A18", 0.55, 0.1);
  const sesamePos: Array<[number, number, number, number]> = [
    [-0.106, 0.052, -0.070, 0.5],
    [-0.088, 0.051, -0.082, 1.3],
    [-0.095, 0.053, -0.068, 2.2],
    [-0.111, 0.049, -0.084, 0.9],
  ];
  sesamePos.forEach(([sx, sy, sz, rot], idx) => {
    const s = track(
      MeshBuilder.CreateBox(`V3_CANTEEN_SESAME_${idx}`, { width: 0.0055, height: 0.0018, depth: 0.0028 }, scene),
    );
    s.parent = root;
    s.position.set(sx, sy, sz);
    s.rotation.y = rot;
    s.material = sesameMat;
  });

  // ---------------- 3. 4-Slot Dish Placement (Soup/Noodle smartly prefer bottom-right well) ----------------
  const topLeft: [number, number] = [-0.142, 0.076];
  const topCenter: [number, number] = [0.0, 0.076];
  const topRight: [number, number] = [0.142, 0.076];
  const botRight: [number, number] = [0.115, -0.076];

  const picked = dishes.slice(0, 4);
  const bowlIdx = picked.findIndex((d) => d.category === "汤饮" || d.category === "粉面");
  const ordered: Array<{ dish: CanteenDish; slot: [number, number] }> = [];
  if (bowlIdx >= 0) {
    const remaining = picked.filter((_, i) => i !== bowlIdx);
    const upperSlots: Array<[number, number]> = [topLeft, topCenter, topRight];
    remaining.forEach((dish, i) => ordered.push({ dish, slot: upperSlots[i] }));
    ordered.push({ dish: picked[bowlIdx], slot: botRight });
  } else {
    const slots: Array<[number, number]> = [topLeft, topCenter, topRight, botRight];
    picked.forEach((dish, i) => ordered.push({ dish, slot: slots[i] }));
  }

  const hotAnchors: Vector3[] = [];
  const addBoxGarnish = (
    name: string,
    parent: TransformNode,
    w: number,
    h: number,
    d: number,
    x: number,
    y: number,
    z: number,
    rx: number,
    ry: number,
    rz: number,
    mat: PBRMaterial,
  ) => {
    const m = track(MeshBuilder.CreateBox(name, { width: w, height: h, depth: d }, scene));
    m.parent = parent;
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    m.material = mat;
  };

  const addMorselGarnish = (
    name: string,
    parent: TransformNode,
    sx: number,
    sy: number,
    sz: number,
    x: number,
    y: number,
    z: number,
    rx: number,
    ry: number,
    rz: number,
    mat: PBRMaterial,
  ) => {
    const m = track(createRoundedSphere(name, scene, 2));
    m.parent = parent;
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    m.scaling.set(sx, sy, sz);
    m.material = mat;
  };

  ordered.forEach(({ dish, slot: [ox, oz] }, idx) => {
    const cell = DISH_ATLAS_CELL[dish.id] ?? [1, 0];
    const dishRoot = new TransformNode(`V3_CANTEEN_DISH_ROOT_${idx}`, scene);
    dishRoot.parent = root;
    dishRoot.position.set(ox, 0.008, oz);
    scope.own(dishRoot);

    const isBowl = dish.category === "汤饮" || dish.category === "粉面";
    if (isBowl) {
      const bowl = track(createPorcelainBowl(`V3_CANTEEN_BOWL_${idx}`, scene, 0.068, 0.056));
      bowl.parent = dishRoot;
      bowl.material = porcelainMat;

      // Liquid/noodle surface seated 8mm below bowl rim lip
      const fillHeight = 0.048;
      const surface = track(
        MeshBuilder.CreateDisc(`V3_CANTEEN_FILL_${idx}`, { radius: 0.062, tessellation: 14 }, scene),
      );
      surface.parent = dishRoot;
      surface.rotation.x = Math.PI * 0.5;
      surface.position.y = fillHeight;
      remapUnitUvsToAtlasCell(surface, cell[0], cell[1]);
      surface.material = dish.id === "chopped_chili_noodles" ? glazeDishMat : soupMat;

      if (dish.id === "chopped_chili_noodles") {
        // Chopped red chili cluster + green scallions on noodle crown
        const chiliMat = accentMat("#C92718", 0.24, 0.55);
        const greenMat = accentMat("#428D38", 0.42, 0.16);
        addBoxGarnish(`V3_N_CHILI_0_${idx}`, dishRoot, 0.022, 0.009, 0.014, -0.008, fillHeight + 0.004, 0.004, 0.2, 0.4, 0.1, chiliMat);
        addBoxGarnish(`V3_N_CHILI_1_${idx}`, dishRoot, 0.018, 0.008, 0.013, 0.012, fillHeight + 0.004, -0.007, -0.1, 1.1, 0.2, chiliMat);
        addBoxGarnish(`V3_N_CHILI_2_${idx}`, dishRoot, 0.015, 0.007, 0.012, 0.002, fillHeight + 0.006, 0.010, 0.15, -0.5, 0, chiliMat);
        addBoxGarnish(`V3_N_SCAL_0_${idx}`, dishRoot, 0.008, 0.004, 0.008, -0.022, fillHeight + 0.003, -0.012, 0.1, 0.6, 0.1, greenMat);
        addBoxGarnish(`V3_N_SCAL_1_${idx}`, dishRoot, 0.007, 0.004, 0.007, 0.022, fillHeight + 0.003, 0.014, 0.0, 1.3, 0.2, greenMat);
        hotAnchors.push(new Vector3(ox, 0.072, oz));
      } else if (dish.id === "seaweed_egg_soup") {
        // Floating dark emerald seaweed ribbons & silky egg-drop flakes
        const seaweedMat = accentMat("#1E3C22", 0.28, 0.55);
        const eggMat = accentMat("#F2C94C", 0.36, 0.25);
        const seaOffsets: Array<[number, number, number]> = [
          [-0.018, 0.010, 0.5],
          [0.014, -0.012, 1.7],
          [0.002, 0.022, -0.4],
        ];
        seaOffsets.forEach(([sx, sz, ry], si) => {
          const ribbon = track(
            MeshBuilder.CreatePlane(`V3_SEAWEED_${idx}_${si}`, { width: 0.028, height: 0.013 }, scene),
          );
          ribbon.parent = dishRoot;
          ribbon.position.set(sx, fillHeight + 0.0014, sz);
          ribbon.rotation.set(Math.PI * 0.5, ry, 0);
          ribbon.material = seaweedMat;
        });
        const eggOffsets: Array<[number, number, number]> = [
          [-0.004, -0.018, 0.9],
          [0.022, 0.008, 2.2],
        ];
        eggOffsets.forEach(([ex, ez, ry], ei) => {
          const wisp = track(MeshBuilder.CreatePlane(`V3_EGG_${idx}_${ei}`, { width: 0.024, height: 0.011 }, scene));
          wisp.parent = dishRoot;
          wisp.position.set(ex, fillHeight + 0.0016, ez);
          wisp.rotation.set(Math.PI * 0.5, ry, 0);
          wisp.material = eggMat;
        });
        hotAnchors.push(new Vector3(ox, 0.068, oz));
      } else if (dish.id === "iced_mung_bean") {
        // Two tilted translucent ice cubes bobbing in chilled mung bean soup
        addBoxGarnish(`V3_ICE_0_${idx}`, dishRoot, 0.021, 0.016, 0.021, -0.014, fillHeight + 0.003, 0.006, 0.24, 0.45, -0.18, iceMat);
        addBoxGarnish(`V3_ICE_1_${idx}`, dishRoot, 0.018, 0.014, 0.018, 0.017, fillHeight + 0.002, -0.010, -0.18, 1.12, 0.26, iceMat);
      }
      return;
    }

    // Solid Hunan stir-fry mound + distinct 3D layered garnishes
    const rx = 0.061;
    const rz = 0.055;
    const moundH = dish.id === "pan_fried_chicken" ? 0.018 : 0.026;
    const mound = track(createDishMound(`V3_CANTEEN_DISH_BASE_${idx}`, scene, rx, rz, moundH, cell, 12));
    mound.parent = dishRoot;
    mound.material = dish.id === "pan_fried_chicken" ? crispyMat : glazeDishMat;
    hotAnchors.push(new Vector3(ox, 0.045, oz));

    if (dish.id === "chili_pork") {
      const greenPep = accentMat("#3A7D2C", 0.28, 0.45);
      const redPep = accentMat("#C92A1D", 0.26, 0.5);
      const greens: Array<[number, number, number, number, number]> = [
        [-0.022, 0.023, 0.010, 0.35, 0.4],
        [0.016, 0.025, 0.008, -0.25, 1.2],
        [0.002, 0.027, -0.016, 0.2, -0.6],
      ];
      greens.forEach(([x, y, z, rxRot, ryRot], gi) => {
        addMorselGarnish(`V3_PORK_GP_${idx}_${gi}`, dishRoot, 0.024, 0.007, 0.016, x, y, z, rxRot, ryRot, 0.15, greenPep);
      });
      addMorselGarnish(`V3_PORK_RP_0_${idx}`, dishRoot, 0.020, 0.007, 0.010, 0.024, 0.021, -0.014, 0.18, 0.65, -0.2, redPep);
      addMorselGarnish(`V3_PORK_RP_1_${idx}`, dishRoot, 0.019, 0.007, 0.010, -0.014, 0.026, -0.008, -0.2, 1.8, 0.14, redPep);
      addMorselGarnish(`V3_PORK_RP_2_${idx}`, dishRoot, 0.018, 0.007, 0.009, 0.005, 0.026, 0.018, 0.22, -0.5, 0.1, redPep);
    } else if (dish.id === "sweet_sour_ribs") {
      const boneMat = accentMat("#EFE5D4", 0.48, 0.08);
      const pieces: Array<[number, number, number, number, number, number]> = [
        [-0.024, 0.024, 0.010, 0.18, 0.35, -0.15],
        [0.018, 0.025, 0.012, -0.15, -0.6, 0.18],
        [0.000, 0.031, -0.002, 0.22, 0.95, 0.12],
        [-0.018, 0.022, -0.020, -0.1, 1.4, -0.2],
        [0.022, 0.022, -0.016, 0.14, 0.2, 0.16],
      ];
      pieces.forEach(([x, y, z, rxR, ryR, rzR], pi) => {
        addBoxGarnish(`V3_RIB_${idx}_${pi}`, dishRoot, 0.030, 0.016, 0.017, x, y, z, rxR, ryR, rzR, ribGlazeMat);
        if (pi < 3) {
          addBoxGarnish(
            `V3_RIB_BONE_${idx}_${pi}`,
            dishRoot,
            0.010,
            0.009,
            0.010,
            x + Math.cos(ryR) * 0.017,
            y,
            z - Math.sin(ryR) * 0.017,
            rxR,
            ryR,
            rzR,
            boneMat,
          );
        }
      });
    } else if (dish.id === "tomato_egg") {
      const eggMat = accentMat("#F2B72E", 0.34, 0.36);
      const tomMat = accentMat("#D63522", 0.24, 0.56);
      const scalMat = accentMat("#3E8F36", 0.42, 0.12);
      addMorselGarnish(`V3_TE_EGG_0_${idx}`, dishRoot, 0.026, 0.014, 0.022, -0.018, 0.025, 0.008, 0.2, 0.45, -0.1, eggMat);
      addMorselGarnish(`V3_TE_EGG_1_${idx}`, dishRoot, 0.025, 0.015, 0.020, 0.016, 0.027, -0.005, -0.18, 1.1, 0.2, eggMat);
      addMorselGarnish(`V3_TE_EGG_2_${idx}`, dishRoot, 0.022, 0.013, 0.019, -0.002, 0.024, -0.019, 0.14, -0.7, 0.12, eggMat);
      const tomPos: Array<[number, number, number, number]> = [
        [0.018, 0.024, 0.016, 0.3],
        [-0.020, 0.023, -0.014, 1.5],
        [0.002, 0.030, 0.004, 2.4],
      ];
      tomPos.forEach(([x, y, z, ry], ti) => {
        addMorselGarnish(`V3_TE_TOM_${idx}_${ti}`, dishRoot, 0.026, 0.012, 0.022, x, y, z, 0.32, ry, -0.2, tomMat);
      });
      addBoxGarnish(`V3_TE_SC_0_${idx}`, dishRoot, 0.009, 0.004, 0.009, 0.005, 0.032, -0.008, 0.1, 0.5, 0.1, scalMat);
      addBoxGarnish(`V3_TE_SC_1_${idx}`, dishRoot, 0.008, 0.004, 0.008, -0.012, 0.031, 0.013, -0.1, 1.4, 0.1, scalMat);
    } else if (dish.id === "dry_pot_potato") {
      const potMat = accentMat("#DAA43A", 0.36, 0.38);
      const chiliMat = accentMat("#A82418", 0.30, 0.42);
      const slices: Array<[number, number, number, number, number]> = [
        [-0.022, 0.020, 0.012, 0.25, 0.2],
        [0.018, 0.022, 0.010, -0.28, 0.8],
        [-0.016, 0.024, -0.015, 0.32, 1.5],
        [0.020, 0.021, -0.014, -0.22, -0.5],
        [0.000, 0.029, 0.000, 0.18, 0.9],
        [-0.003, 0.025, 0.021, -0.35, 2.0],
      ];
      slices.forEach(([x, y, z, rxR, rzR], si) => {
        const disc = track(
          MeshBuilder.CreateCylinder(`V3_POT_${idx}_${si}`, { diameter: 0.032, height: 0.005, tessellation: 6 }, scene),
        );
        disc.parent = dishRoot;
        disc.position.set(x, y, z);
        disc.rotation.set(rxR, si * 0.7, rzR);
        disc.material = potMat;
      });
      addBoxGarnish(`V3_POT_CH0_${idx}`, dishRoot, 0.022, 0.005, 0.007, 0.010, 0.032, 0.008, 0.1, 0.5, -0.1, chiliMat);
      addBoxGarnish(`V3_POT_CH1_${idx}`, dishRoot, 0.020, 0.005, 0.007, -0.014, 0.028, 0.004, -0.15, 1.6, 0.1, chiliMat);
    } else if (dish.id === "pan_fried_chicken") {
      const stripMat = accentMat("#D39138", 0.50, 0.14);
      const greenMat = accentMat("#4A923A", 0.44, 0.12);
      for (let si = 0; si < 4; si++) {
        const oxS = (si - 1.5) * 0.021;
        addBoxGarnish(
          `V3_CHK_${idx}_${si}`,
          dishRoot,
          0.018,
          0.015,
          0.068 - Math.abs(si - 1.5) * 0.008,
          oxS,
          0.020 + (si === 1 || si === 2 ? 0.003 : 0),
          0.0,
          0.06,
          0.18,
          si < 2 ? 0.08 : -0.08,
          stripMat,
        );
      }
      addBoxGarnish(`V3_CHK_G0_${idx}`, dishRoot, 0.008, 0.004, 0.008, -0.006, 0.030, 0.008, 0.1, 0.4, 0, greenMat);
      addBoxGarnish(`V3_CHK_G1_${idx}`, dishRoot, 0.008, 0.004, 0.008, 0.014, 0.029, -0.010, -0.1, 1.2, 0.1, greenMat);
    }
  });

  // ---------------- 4. Terracotta Chopstick Rest + Tapered Roasted Bamboo Chopsticks ----------------
  const restMat = new PBRMaterial("V3_CANTEEN_REST_MAT", scene);
  restMat.albedoColor = Color3.FromHexString("#9A3B26");
  restMat.metallic = 0.04;
  restMat.roughness = 0.18;
  restMat.clearCoat.isEnabled = true;
  restMat.clearCoat.intensity = 0.78;
  restMat.clearCoat.roughness = 0.1;
  scope.own(restMat);

  const restShadow = track(
    MeshBuilder.CreateGround("V3_CANTEEN_REST_SHADOW", { width: 0.030, height: 0.058 }, scene),
  );
  restShadow.parent = root;
  restShadow.position.set(0.088, 0.0012, -0.178);
  remapUvsToRect(restShadow, 0.52, 0.04, 0.98, 0.96);
  restShadow.material = shadowMat;

  const rest = track(
    MeshBuilder.CreateCylinder("V3_CANTEEN_CHOP_REST", { diameter: 0.016, height: 0.050, tessellation: 8 }, scene),
  );
  rest.parent = root;
  rest.rotation.x = Math.PI * 0.5;
  rest.scaling.set(1.0, 1.0, 0.68);
  rest.position.set(0.088, 0.0065, -0.178);
  rest.material = restMat;

  for (let i = 0; i < 2; i++) {
    const stick = track(
      MeshBuilder.CreateCylinder(
        `V3_CANTEEN_STICK_${i}`,
        { diameterTop: 0.0044, diameterBottom: 0.0076, height: 0.235, tessellation: 6 },
        scene,
      ),
    );
    stick.parent = root;
    // Tip points slightly left toward the rice well while butt rests smoothly across the porcelain bridge
    stick.rotation.set(0, i === 0 ? 0.035 : -0.018, Math.PI * 0.5);
    stick.position.set(0.012, 0.0135, -0.178 + (i === 0 ? -0.009 : 0.009));
    stick.material = woodMat;
  }

  // ---------------- 5. Soft Feathered BILLBOARDMODE_Y Steam Wisps ----------------
  const steamAnchors: Vector3[] =
    hotAnchors.length > 0
      ? hotAnchors
      : [new Vector3(-0.098, 0.056, -0.076), new Vector3(0.0, 0.048, 0.076)];
  // Include rice mound in steaming targets
  steamAnchors.push(new Vector3(-0.098, 0.056, -0.076));

  const steamPuffs: SteamPuffHandle[] = [];
  for (let i = 0; i < 7; i++) {
    const anchor = steamAnchors[i % steamAnchors.length];
    const puff = track(MeshBuilder.CreatePlane(`V3_CANTEEN_STEAM_${i}`, { width: 0.125, height: 0.165 }, scene));
    puff.parent = root;
    puff.billboardMode = Mesh.BILLBOARDMODE_Y;
    remapUvsToRect(puff, 0.04, 0.04, 0.46, 0.96);
    puff.material = steamMat;
    const baseLocal = new Vector3(
      anchor.x + (i % 2 === 0 ? -0.016 : 0.016),
      anchor.y + 0.018,
      anchor.z + ((i % 3) - 1) * 0.012,
    );
    puff.position.copyFrom(baseLocal);
    steamPuffs.push({
      mesh: puff,
      baseLocal,
      phase: i * 0.2,
      riseHeight: 0.24 + (i % 3) * 0.04,
      speed: 0.42 + (i % 2) * 0.12,
      swayAmp: 0.018 + (i % 3) * 0.006,
    });
  }

  return {
    root,
    steamPuffs,
    steamMaterial: steamMat,
    triangleCount: triCount,
  };
}
