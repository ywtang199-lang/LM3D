import {
  Color3,
  Matrix,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  VertexData,
  type Scene,
  type ShaderMaterial,
  type Vector3,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import {
  getWallBasis,
  getWallOriginBabylon,
  getWindowCenterBabylon,
  type RoomWindowConfig,
  type WindowSpec,
  type WindowWallGroup,
} from "./windowRegistry";
import { createWindowShaftMaterial, createWindowVistaMaterial } from "./windowVistaShader";

export interface BuiltRoomWindows {
  readonly roomId: string;
  readonly windowCount: number;
  readonly portalMaterials: readonly ShaderMaterial[];
  readonly shaftMaterial: ShaderMaterial | null;
  readonly meshes: readonly Mesh[];
  readonly portalMeshCount: number;
  readonly triangleCount: number;
}

function triCount(mesh: Mesh | null): number {
  if (!mesh) return 0;
  return Math.round(mesh.getTotalIndices() / 3);
}

/**
 * Right-handed orthonormal basis transform (`det([right, up, outward]) === +1`)
 * into Babylon world coordinates. Row-major convention matches `Vector3.TransformCoordinates`.
 */
function wallFrameMatrix(
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  center: Vector3,
): Matrix {
  return Matrix.FromValues(
    right.x,
    right.y,
    right.z,
    0,
    up.x,
    up.y,
    up.z,
    0,
    outward.x,
    outward.y,
    outward.z,
    0,
    center.x,
    center.y,
    center.z,
    1,
  );
}

function addLocalBox(
  parts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  localR: number,
  localU: number,
  localOut: number,
  sizeR: number,
  sizeU: number,
  sizeOut: number,
): void {
  const m = MeshBuilder.CreateBox(
    "v3_win_tmp_box",
    { width: sizeR, height: sizeU, depth: sizeOut },
    scene,
  );
  const worldCenter = paneCenter
    .add(right.scale(localR))
    .add(up.scale(localU))
    .add(outward.scale(localOut));
  m.bakeTransformIntoVertices(wallFrameMatrix(right, up, outward, worldCenter));
  parts.push(m);
}

function addLocalCylinder(
  parts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  localR: number,
  localU: number,
  localOut: number,
  lengthR: number,
  diameter: number,
  tessellation = 8,
): void {
  // Babylon CreateCylinder aligns along local Y; rotate so local Y maps onto `right`!
  const c = MeshBuilder.CreateCylinder(
    "v3_win_tmp_cyl",
    { height: lengthR, diameter, tessellation },
    scene,
  );
  const worldCenter = paneCenter
    .add(right.scale(localR))
    .add(up.scale(localU))
    .add(outward.scale(localOut));
  // Local (x, y, z) -> (up, right, -outward) keeps det = +1 while aligning cylinder axis with `right`!
  const mat = wallFrameMatrix(up, right, outward.scale(-1), worldCenter);
  c.bakeTransformIntoVertices(mat);
  parts.push(c);
}

function addLatchHandle(
  parts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  localR: number,
  localU: number,
  frontInwardDist: number,
): void {
  // Base plate flush against sash stile + slightly angled latch lever
  addLocalBox(
    parts,
    scene,
    right,
    up,
    outward,
    paneCenter,
    localR,
    localU,
    -(frontInwardDist + 0.008),
    0.022,
    0.088,
    0.016,
  );
  addLocalBox(
    parts,
    scene,
    right,
    up,
    outward,
    paneCenter,
    localR + 0.012,
    localU - 0.012,
    -(frontInwardDist + 0.02),
    0.014,
    0.056,
    0.014,
  );
}

function addSill(
  sillParts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  spec: WindowSpec,
  earWidth: number,
): void {
  const halfH = spec.height * 0.5;
  const sillThick = 0.048;
  const topY = -halfH - (spec.sillOffsetBelowBottom ?? 0.02);
  const depthOut = Math.max(0.068, spec.frameDepthOutward);
  const depthIn = spec.sillProtrusionInward;
  const totalDepth = depthOut + depthIn;
  const midOut = (depthOut - depthIn) * 0.5;
  const sillW = spec.width + earWidth * 2;

  // Main warm-stone sill slab
  addLocalBox(
    sillParts,
    scene,
    right,
    up,
    outward,
    paneCenter,
    0,
    topY - sillThick * 0.5,
    midOut,
    sillW,
    sillThick,
    totalDepth,
  );
  // Subtle protruding beveled nose strip along upper front lip to catch overhead ceiling light
  addLocalBox(
    sillParts,
    scene,
    right,
    up,
    outward,
    paneCenter,
    0,
    topY - 0.007,
    -depthIn - 0.006,
    sillW + 0.008,
    0.014,
    0.014,
  );
}

function buildFullWindowHardware(
  frameParts: Mesh[],
  sillParts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  spec: WindowSpec,
): void {
  const hw = spec.width * 0.5;
  const hh = spec.height * 0.5;
  const dOut = spec.frameDepthOutward;
  const dIn = spec.frameDepthInward;
  const outerDepth = dOut + dIn;
  const outerMidOut = (dOut - dIn) * 0.5;
  const jambT = 0.056;

  // Wrap art_studio's existing isolated top/bottom black bars (height 0.08, width 2.42) by +5mm
  const lintelT = spec.wrapExistingTopBottomBars ? 0.094 : 0.058;
  const baseT = spec.wrapExistingTopBottomBars ? 0.09 : 0.054;
  const lintelW = spec.wrapExistingTopBottomBars ? spec.width + 0.14 : spec.width + jambT * 2;

  const topCenterU = spec.wrapExistingTopBottomBars ? hh + 0.042 : hh + lintelT * 0.5 - 0.008;
  const botCenterU = spec.wrapExistingTopBottomBars ? -hh - 0.04 : -hh - baseT * 0.5 + 0.008;
  const fullHeight = topCenterU + lintelT * 0.5 - (botCenterU - baseT * 0.5);
  const fullMidU = (topCenterU + lintelT * 0.5 + (botCenterU - baseT * 0.5)) * 0.5;

  // Outer deep reveal frame (top lintel, bottom track, left/right jambs)
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, topCenterU, outerMidOut, lintelW, lintelT, outerDepth);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, botCenterU, outerMidOut, lintelW, baseT, outerDepth);
  const jambX = hw + jambT * 0.5 - 0.006;
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, -jambX, fullMidU, outerMidOut, jambT, fullHeight, outerDepth);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, jambX, fullMidU, outerMidOut, jambT, fullHeight, outerDepth);

  // Inner sliding transom horizontal bar (d ∈ [0, 0.034] inward from glass)
  if (spec.transomRatioY > 0.05) {
    const transU = -hh + spec.height * spec.transomRatioY;
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, transU, -0.017, spec.width - 0.004, 0.048, 0.034);
  }

  // Inner vertical mullions (staggered double meeting stile for 2-pane, two stiles for 3-pane)
  const latchU = -hh + spec.height * 0.31;
  if (spec.verticalCols === 2) {
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, -0.014, 0, -0.014, 0.036, spec.height - 0.004, 0.028);
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0.018, 0, -0.024, 0.032, spec.height - 0.004, 0.022);
    addLatchHandle(frameParts, scene, right, up, outward, paneCenter, 0.02, latchU, 0.035);
  } else if (spec.verticalCols === 3) {
    const split = (spec.mullionSplitNorm ?? 1 / 6) * spec.width;
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, -split, 0, -0.017, 0.052, spec.height - 0.004, 0.034);
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, split, 0, -0.017, 0.052, spec.height - 0.004, 0.034);
    addLatchHandle(frameParts, scene, right, up, outward, paneCenter, -split, latchU, 0.034);
    addLatchHandle(frameParts, scene, right, up, outward, paneCenter, split, latchU, 0.034);
  }

  // Classroom top curtain rail rod & two end wall brackets supporting the GLB navy curtain cylinders
  if (spec.hasCurtainRod && spec.curtainRodBlenderZ !== undefined) {
    const rodU = spec.curtainRodBlenderZ - spec.centerBlender[2];
    const rodIn = spec.curtainRodInward ?? 0.072;
    const rodLen = spec.width + 0.34;
    addLocalCylinder(frameParts, scene, right, up, outward, paneCenter, 0, rodU, -rodIn, rodLen, 0.028, 8);
    const brSpan = rodIn + 0.088;
    const brMid = -rodIn + brSpan * 0.5;
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, -rodLen * 0.44, rodU, brMid, 0.026, 0.044, brSpan);
    addLocalBox(frameParts, scene, right, up, outward, paneCenter, rodLen * 0.44, rodU, brMid, 0.026, 0.044, brSpan);
  }

  // Beveled warm-stone protruding sill ledge with slight ear overhang
  addSill(sillParts, scene, right, up, outward, paneCenter, spec, spec.wrapExistingTopBottomBars ? 0.11 : 0.08);
}

function buildInnerUpgradeHardware(
  frameParts: Mesh[],
  sillParts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  spec: WindowSpec,
): void {
  // Canteen north wall keeps existing dark outer frame (proud 4.2cm..5.2cm from glass) — zero coplanar overlap!
  const hw = spec.width * 0.5;
  const hh = spec.height * 0.5;
  const transU = -hh + spec.height * spec.transomRatioY;

  // Inner transom bar recessed behind existing outer mullions (depth d ∈ [0.000, 0.032])
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, transU, -0.016, spec.width - 0.01, 0.046, 0.032);
  // Subtle recessed inner side reveal jamb liners (2mm clear of existing mullions at ±1.440)
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, -hw + 0.034, 0, -0.014, 0.024, spec.height - 0.01, 0.028);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, hw - 0.034, 0, -0.014, 0.024, spec.height - 0.01, 0.028);
  // Compact latch handles on either side of the existing central mullion (at bz ≈ 1.72m)
  const latchU = -hh + spec.height * 0.23;
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, -0.068, latchU, -0.018, 0.02, 0.08, 0.022);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0.068, latchU, -0.018, 0.02, 0.08, 0.022);

  // Warm-stone protruding sill cleanly below existing bottom dark bar (bz ∈ [1.075, 1.132])
  addSill(sillParts, scene, right, up, outward, paneCenter, spec, 0.12);
}

function buildGymRollerHardware(
  frameParts: Mesh[],
  sillParts: Mesh[],
  scene: Scene,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
  paneCenter: Vector3,
  spec: WindowSpec,
): void {
  const hw = spec.width * 0.5;
  // Recessed inner jamb liners clear of existing dark outer frame (proud 2.2cm)
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, -hw + 0.019, 0, -0.01, 0.022, spec.height - 0.008, 0.02);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, hw - 0.019, 0, -0.01, 0.022, spec.height - 0.008, 0.02);

  // Lower horizontal safety transom at bz = 2.32m
  const safeU = (spec.safetyTransomBlenderZ ?? 2.32) - spec.centerBlender[2];
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, safeU, -0.014, spec.width - 0.016, 0.044, 0.028);

  // Aluminum weighted roller shade bottom bar sitting cleanly proud (2mm clear) of blue apron_blue shade & bar
  const rollerU = (spec.rollerBarBlenderZ ?? 3.9) - spec.centerBlender[2];
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, 0, rollerU, -0.041, spec.width + 0.05, 0.036, 0.034);
  // Right-side pull cord bead rod + weight knob hanging down from roller shade bottom bar
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, hw - 0.09, rollerU - 0.52, -0.044, 0.012, 1.04, 0.012);
  addLocalBox(frameParts, scene, right, up, outward, paneCenter, hw - 0.09, rollerU - 1.06, -0.044, 0.026, 0.042, 0.026);

  // Protruding warm-stone sill below existing bottom dark frame bar (bz = 1.24..1.32)
  addSill(sillParts, scene, right, up, outward, paneCenter, spec, 0.12);
}

/**
 * Construct a single merged portal mesh per wall group with per-pane local UVs (0..1 along right & up)
 * while retaining continuous world-space positions for shared-origin parallax.
 */
function buildWallPortalMesh(
  scene: Scene,
  roomId: string,
  group: WindowWallGroup,
  right: Vector3,
  up: Vector3,
  material: ShaderMaterial,
): Mesh {
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  for (let i = 0; i < group.windows.length; i++) {
    const spec = group.windows[i];
    const c = getWindowCenterBabylon(spec);
    const hw = spec.width * 0.5;
    const hh = spec.height * 0.5;
    const base = i * 4;

    const p0 = c.subtract(right.scale(hw)).subtract(up.scale(hh)); // (0, 0)
    const p1 = c.add(right.scale(hw)).subtract(up.scale(hh)); // (1, 0)
    const p2 = c.add(right.scale(hw)).add(up.scale(hh)); // (1, 1)
    const p3 = c.subtract(right.scale(hw)).add(up.scale(hh)); // (0, 1)

    positions.push(
      p0.x, p0.y, p0.z,
      p1.x, p1.y, p1.z,
      p2.x, p2.y, p2.z,
      p3.x, p3.y, p3.z,
    );
    uvs.push(0, 0, 1, 0, 1, 1, 0, 1);
    indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }

  const mesh = new Mesh(`V3_WIN_PORTAL_${roomId}_${group.wallId}`, scene);
  const vd = new VertexData();
  vd.positions = positions;
  vd.uvs = uvs;
  vd.indices = indices;
  vd.applyToMesh(mesh);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.checkCollisions = false;
  mesh.alwaysSelectAsActiveMesh = true;
  return mesh;
}

/**
 * Add two crossed soft volumetric daylight shaft ribbons per window (4 tris / window),
 * angled ~28° downward inward toward desks, easels, or floor.
 */
function appendWindowShaftQuads(
  positions: number[],
  normals: number[],
  uvs: number[],
  indices: number[],
  spec: WindowSpec,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
): void {
  const c = getWindowCenterBabylon(spec);
  const inward = outward.scale(-1);
  // Shaft axis travels inward and ~28° downward
  const cos28 = 0.8829;
  const sin28 = 0.4695;
  const axis = inward.scale(cos28).subtract(up.scale(sin28)).normalize();
  // Perpendicular up within the shaft's vertical plane
  const upPerp = up.scale(cos28).add(inward.scale(sin28)).normalize();

  const startDist = 0.18;
  const endDist = 1.65;
  const nearOrigin = c.add(inward.scale(startDist)).add(up.scale(spec.height * 0.08));
  const farOrigin = c.add(inward.scale(startDist)).add(up.scale(spec.height * 0.08)).add(axis.scale(endDist - startDist));

  const addRibbon = (spanDir: Vector3, nearHalf: number, farHalf: number, nDir: Vector3) => {
    const base = positions.length / 3;
    const p0 = nearOrigin.subtract(spanDir.scale(nearHalf));
    const p1 = nearOrigin.add(spanDir.scale(nearHalf));
    const p2 = farOrigin.add(spanDir.scale(farHalf));
    const p3 = farOrigin.subtract(spanDir.scale(farHalf));
    positions.push(
      p0.x, p0.y, p0.z,
      p1.x, p1.y, p1.z,
      p2.x, p2.y, p2.z,
      p3.x, p3.y, p3.z,
    );
    for (let k = 0; k < 4; k++) {
      normals.push(nDir.x, nDir.y, nDir.z);
    }
    uvs.push(0, 0, 1, 0, 1, 1, 0, 1);
    indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
  };

  // Ribbon A: wide horizontal-ish sheet facing mostly upward/perpendicular to sightlines
  const hw = spec.width * 0.46;
  const hh = spec.height * 0.42;
  addRibbon(right, hw, hw * 1.16, upPerp);
  // Ribbon B: crossed vertical-ish sheet tilted slightly so oblique views still catch soft haze
  addRibbon(upPerp, hh, hh * 1.14, right);
}

/**
 * Build all parallax portals, architectural frames, beveled sills, hardware details,
 * and volumetric shafts for a single interior room. Zero textures created.
 */
export function buildRoomWindows(
  scene: Scene,
  scope: ResourceScope,
  config: RoomWindowConfig,
): BuiltRoomWindows {
  const { roomId, wallGroups } = config;
  const needsHardware = wallGroups.some((g) => g.hardwareStyle !== "open_backdrop");
  const frameParts: Mesh[] = [];
  const sillParts: Mesh[] = [];
  const meshes: Mesh[] = [];
  const portalMaterials: ShaderMaterial[] = [];

  const shaftPos: number[] = [];
  const shaftNrm: number[] = [];
  const shaftUv: number[] = [];
  const shaftIdx: number[] = [];

  let windowCount = 0;
  let portalMeshCount = 0;
  let totalTris = 0;

  let frameMat: PBRMaterial | null = null;
  let sillMat: PBRMaterial | null = null;

  if (needsHardware) {
    // 1. Anodized dark charcoal aluminum frame / mullion / latch hardware (0 textures)
    frameMat = new PBRMaterial(`V3_WIN_FRAME_MAT_${roomId}`, scene);
    frameMat.albedoColor = new Color3(0.19, 0.21, 0.24);
    frameMat.metallic = 0.68;
    frameMat.roughness = 0.38;
    frameMat.environmentIntensity = 1.65;
    scope.defer(() => frameMat!.dispose(false, false));

    // 2. Warm white beveled terrazzo / engineered-stone window sill ledge (0 textures)
    sillMat = new PBRMaterial(`V3_WIN_SILL_MAT_${roomId}`, scene);
    sillMat.albedoColor = new Color3(0.9, 0.89, 0.86);
    sillMat.metallic = 0.04;
    sillMat.roughness = 0.42;
    sillMat.environmentIntensity = 1.15;
    scope.defer(() => sillMat!.dispose(false, false));
  }

  for (const group of wallGroups) {
    const basis = getWallBasis(group.side);
    const wallOrigin = getWallOriginBabylon(group);
    const vistaMat = createWindowVistaMaterial(
      scene,
      scope,
      roomId,
      group,
      wallOrigin,
      basis.right,
      basis.up,
      basis.outward,
    );
    portalMaterials.push(vistaMat);

    const portalMesh = buildWallPortalMesh(
      scene,
      roomId,
      group,
      basis.right,
      basis.up,
      vistaMat,
    );
    scope.own(portalMesh);
    meshes.push(portalMesh);
    portalMeshCount++;
    totalTris += triCount(portalMesh);

    for (const spec of group.windows) {
      windowCount++;
      const paneCenter = getWindowCenterBabylon(spec);

      if (group.hardwareStyle === "full") {
        buildFullWindowHardware(frameParts, sillParts, scene, basis.right, basis.up, basis.outward, paneCenter, spec);
      } else if (group.hardwareStyle === "inner_upgrade") {
        buildInnerUpgradeHardware(frameParts, sillParts, scene, basis.right, basis.up, basis.outward, paneCenter, spec);
      } else if (group.hardwareStyle === "gym_roller") {
        buildGymRollerHardware(frameParts, sillParts, scene, basis.right, basis.up, basis.outward, paneCenter, spec);
      }

      if (spec.hasShafts) {
        appendWindowShaftQuads(shaftPos, shaftNrm, shaftUv, shaftIdx, spec, basis.right, basis.up, basis.outward);
      }
    }
  }

  if (frameParts.length > 0 && frameMat) {
    const mergedFrames = Mesh.MergeMeshes(frameParts, true, true);
    if (mergedFrames) {
      mergedFrames.name = `V3_WIN_FRAMES_${roomId}`;
      mergedFrames.material = frameMat;
      mergedFrames.isPickable = false;
      mergedFrames.checkCollisions = false;
      mergedFrames.alwaysSelectAsActiveMesh = false;
      scope.own(mergedFrames);
      meshes.push(mergedFrames);
      totalTris += triCount(mergedFrames);
    }
  }

  if (sillParts.length > 0 && sillMat) {
    const mergedSills = Mesh.MergeMeshes(sillParts, true, true);
    if (mergedSills) {
      mergedSills.name = `V3_WIN_SILLS_${roomId}`;
      mergedSills.material = sillMat;
      mergedSills.isPickable = false;
      mergedSills.checkCollisions = false;
      mergedSills.alwaysSelectAsActiveMesh = false;
      scope.own(mergedSills);
      meshes.push(mergedSills);
      totalTris += triCount(mergedSills);
    }
  }

  let shaftMaterial: ShaderMaterial | null = null;
  if (shaftIdx.length > 0) {
    shaftMaterial = createWindowShaftMaterial(scene, scope, roomId);
    const shaftMesh = new Mesh(`V3_WIN_SHAFTS_${roomId}`, scene);
    const vd = new VertexData();
    vd.positions = shaftPos;
    vd.normals = shaftNrm;
    vd.uvs = shaftUv;
    vd.indices = shaftIdx;
    vd.applyToMesh(shaftMesh);
    shaftMesh.material = shaftMaterial;
    shaftMesh.isPickable = false;
    shaftMesh.checkCollisions = false;
    shaftMesh.alwaysSelectAsActiveMesh = true;
    scope.own(shaftMesh);
    meshes.push(shaftMesh);
    totalTris += triCount(shaftMesh);
  }

  return {
    roomId,
    windowCount,
    portalMaterials,
    shaftMaterial,
    meshes,
    portalMeshCount,
    triangleCount: totalTris,
  };
}
