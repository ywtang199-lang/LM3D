import {
  Camera,
  Color3,
  DynamicTexture,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  Quaternion,
  Scene,
  Texture,
  TransformNode,
  Vector3,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import { normalizeAngle } from "../../../world/coords";

export interface BikeCockpitHandle {
  readonly root: TransformNode;
  readonly triangleCount: number;
  triggerBellStrike(nowMs?: number): void;
  update(opts: {
    nowMs: number;
    dt: number;
    yawBabylon: number;
    speedKmh: number;
    visible: boolean;
  }): void;
}

const BASE_POS_Y = -0.195;
const BASE_POS_Z = 0.56;
const BASE_ROT_X = 0.14;
const STRIKE_OFFSETS_MS = [0, 140] as const;

function meshTris(mesh: Mesh): number {
  return Math.round(mesh.getTotalIndices() / 3);
}

function alignAlongDir(mesh: Mesh, dir: Vector3): void {
  const unit = dir.clone().normalize();
  mesh.rotationQuaternion = Quaternion.FromUnitVectorsToRef(
    new Vector3(0, 1, 0),
    unit,
    new Quaternion(),
  );
}

/** 256x128 ribbed saddle-brick leather/rubber handlebar grip texture (shared albedo + bump). */
function createRibbedGripTexture(scene: Scene, scope: ResourceScope): DynamicTexture {
  const w = 256;
  const h = 128;
  const tex = new DynamicTexture("V3_BIKE_GRIP_TEX", { width: w, height: h }, scene, true);
  scope.own(tex);
  tex.wrapU = Texture.WRAP_ADDRESSMODE;
  tex.wrapV = Texture.WRAP_ADDRESSMODE;
  const ctx = tex.getContext() as CanvasRenderingContext2D;

  // Base saddle-brick red-brown leather
  ctx.fillStyle = "#8e3c27";
  ctx.fillRect(0, 0, w, h);

  // Subtle vertical circumferential ribs along grip length (v axis wraps around cylinder height)
  const ribCount = 16;
  for (let i = 0; i < ribCount; i++) {
    const y = (i / ribCount) * h;
    const rh = h / ribCount;
    const g = ctx.createLinearGradient(0, y, 0, y + rh);
    g.addColorStop(0.0, "#662819");
    g.addColorStop(0.28, "#9c442c");
    g.addColorStop(0.55, "#b15035");
    g.addColorStop(0.84, "#772e1d");
    g.addColorStop(1.0, "#5e2315");
    ctx.fillStyle = g;
    ctx.fillRect(0, y, w, rh + 1);
  }

  // Fine stitched diamond leather grain for close-up anti-plastic micro detail
  ctx.strokeStyle = "rgba(62,22,12,0.22)";
  ctx.lineWidth = 1;
  for (let x = -h; x < w + h; x += 12) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x + h * 0.45, h);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(x + h * 0.45, 0);
    ctx.lineTo(x, h);
    ctx.stroke();
  }

  // Tiny warm leather pore flecks
  let seed = 197805;
  const rng = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < 360; i++) {
    ctx.fillStyle = rng() > 0.5 ? "rgba(225,145,105,0.12)" : "rgba(45,16,9,0.16)";
    ctx.fillRect(rng() * w, rng() * h, 2, 2);
  }

  tex.update(true);
  return tex;
}

/**
 * Builds the first-person commuter bicycle cockpit parented to the camera:
 * swept 18° brushed aluminum handlebar, forged quill stem + hex bolt, ribbed saddle-brick grips,
 * dual brake levers + matte black cables, brass dome bell with animated thumb striker,
 * and front dark-steel wire basket with canvas tote corner & rolled navy notebook.
 */
export function createBikeCockpit(
  scene: Scene,
  camera: Camera,
  scope: ResourceScope,
): BikeCockpitHandle {
  let triCount = 0;
  const track = <T extends Mesh>(m: T): T => {
    m.isPickable = false;
    scope.own(m);
    triCount += meshTris(m);
    return m;
  };

  // Register texture FIRST so LIFO dispose tears down meshes -> materials -> texture.
  const gripTex = createRibbedGripTexture(scene, scope);

  const root = new TransformNode("V3_BIKE_HANDLEBAR", scene);
  root.parent = camera;
  root.position.set(0, BASE_POS_Y, BASE_POS_Z);
  root.rotation.set(BASE_ROT_X, 0, 0);
  scope.own(root);

  // ---------------- PBR Materials ----------------
  const alloyMat = new PBRMaterial("V3_BIKE_ALLOY_MAT", scene);
  alloyMat.albedoColor = new Color3(0.77, 0.80, 0.84);
  alloyMat.metallic = 0.86;
  alloyMat.roughness = 0.27;
  alloyMat.environmentIntensity = 0.95;
  scope.own(alloyMat);

  const darkAlloyMat = new PBRMaterial("V3_BIKE_DARK_ALLOY_MAT", scene);
  darkAlloyMat.albedoColor = Color3.FromHexString("#252930");
  darkAlloyMat.metallic = 0.55;
  darkAlloyMat.roughness = 0.42;
  scope.own(darkAlloyMat);

  const cableMat = new PBRMaterial("V3_BIKE_CABLE_MAT", scene);
  cableMat.albedoColor = new Color3(0.11, 0.12, 0.14);
  cableMat.metallic = 0.12;
  cableMat.roughness = 0.44;
  scope.own(cableMat);

  const gripMat = new PBRMaterial("V3_BIKE_GRIP_MAT", scene);
  gripMat.albedoTexture = gripTex;
  gripMat.bumpTexture = gripTex;
  gripMat.bumpTexture.level = 0.42;
  gripMat.metallic = 0.06;
  gripMat.roughness = 0.62;
  scope.own(gripMat);

  const brassMat = new PBRMaterial("V3_BIKE_BRASS_MAT", scene);
  brassMat.albedoColor = new Color3(0.94, 0.77, 0.36);
  brassMat.metallic = 0.92;
  brassMat.roughness = 0.18;
  brassMat.environmentIntensity = 1.05;
  scope.own(brassMat);

  const basketMat = new PBRMaterial("V3_BIKE_BASKET_MAT", scene);
  basketMat.albedoColor = Color3.FromHexString("#2D333C");
  basketMat.metallic = 0.74;
  basketMat.roughness = 0.36;
  scope.own(basketMat);

  const toteMat = new PBRMaterial("V3_BIKE_TOTE_MAT", scene);
  toteMat.albedoColor = Color3.FromHexString("#ECE3D2");
  toteMat.metallic = 0.0;
  toteMat.roughness = 0.86;
  scope.own(toteMat);

  const notebookMat = new PBRMaterial("V3_BIKE_NOTEBOOK_MAT", scene);
  notebookMat.albedoColor = Color3.FromHexString("#2A4B7C");
  notebookMat.metallic = 0.02;
  notebookMat.roughness = 0.72;
  scope.own(notebookMat);

  const paperMat = new PBRMaterial("V3_BIKE_PAPER_MAT", scene);
  paperMat.albedoColor = new Color3(0.95, 0.93, 0.88);
  paperMat.metallic = 0.0;
  paperMat.roughness = 0.88;
  scope.own(paperMat);

  // ---------------- 1. 18° Swept Cruiser Handlebar (13-point symmetric spline) ----------------
  const sweepRad = (18 * Math.PI) / 180;
  const dirR = new Vector3(Math.cos(sweepRad), 0.036, -Math.sin(sweepRad)).normalize();
  const dirL = new Vector3(-dirR.x, dirR.y, dirR.z);
  const gripStartR = new Vector3(0.186, 0.025, -0.031);
  const gripLen = 0.116;
  const gripEndR = gripStartR.add(dirR.scale(gripLen));
  const gripMidR = gripStartR.add(dirR.scale(gripLen * 0.5));
  const gripStartL = new Vector3(-gripStartR.x, gripStartR.y, gripStartR.z);
  const gripEndL = new Vector3(-gripEndR.x, gripEndR.y, gripEndR.z);
  const gripMidL = new Vector3(-gripMidR.x, gripMidR.y, gripMidR.z);

  const barPath: Vector3[] = [
    gripEndL,
    gripMidL,
    gripStartL,
    new Vector3(-0.145, 0.019, -0.018),
    new Vector3(-0.100, 0.008, -0.006),
    new Vector3(-0.052, 0.0, 0.0),
    new Vector3(0.0, 0.0, 0.0),
    new Vector3(0.052, 0.0, 0.0),
    new Vector3(0.100, 0.008, -0.006),
    new Vector3(0.145, 0.019, -0.018),
    gripStartR,
    gripMidR,
    gripEndR,
  ];
  const bar = track(
    MeshBuilder.CreateTube(
      "V3_BIKE_BAR",
      { path: barPath, radius: 0.0115, tessellation: 10, cap: Mesh.NO_CAP },
      scene,
    ),
  );
  bar.parent = root;
  bar.material = alloyMat;

  // ---------------- 2. Forged Quill Stem + Clamp Sleeve + Top Cap Hex Bolt ----------------
  const clamp = track(
    MeshBuilder.CreateCylinder("V3_BIKE_CLAMP", { diameter: 0.031, height: 0.054, tessellation: 12 }, scene),
  );
  clamp.parent = root;
  clamp.rotation.z = Math.PI * 0.5;
  clamp.material = darkAlloyMat;

  const stemNeck = track(
    MeshBuilder.CreateTube(
      "V3_BIKE_STEM_NECK",
      {
        path: [
          new Vector3(0, 0, 0),
          new Vector3(0, -0.004, 0.036),
          new Vector3(0, -0.010, 0.064),
          new Vector3(0, -0.024, 0.072),
        ],
        radius: 0.014,
        tessellation: 8,
        cap: Mesh.NO_CAP,
      },
      scene,
    ),
  );
  stemNeck.parent = root;
  stemNeck.material = alloyMat;

  const quill = track(
    MeshBuilder.CreateCylinder("V3_BIKE_QUILL", { diameter: 0.026, height: 0.16, tessellation: 10 }, scene),
  );
  quill.parent = root;
  quill.position.set(0, -0.10, 0.072);
  quill.material = darkAlloyMat;

  const topCap = track(
    MeshBuilder.CreateCylinder("V3_BIKE_TOP_CAP", { diameter: 0.032, height: 0.008, tessellation: 12 }, scene),
  );
  topCap.parent = root;
  topCap.position.set(0, -0.014, 0.072);
  topCap.material = darkAlloyMat;

  const hexBolt = track(
    MeshBuilder.CreateCylinder("V3_BIKE_HEX_BOLT", { diameter: 0.012, height: 0.006, tessellation: 6 }, scene),
  );
  hexBolt.parent = root;
  hexBolt.position.set(0, -0.008, 0.072);
  hexBolt.material = alloyMat;

  // ---------------- 3. Coaxial Ribbed Saddle-Brick Grips + Lock Collars + End Plugs ----------------
  const addGripAssembly = (side: "L" | "R", start: Vector3, dir: Vector3) => {
    const grip = track(
      MeshBuilder.CreateCylinder(
        `V3_BIKE_GRIP_${side}`,
        { diameter: 0.031, height: gripLen, tessellation: 12 },
        scene,
      ),
    );
    grip.parent = root;
    grip.position.copyFrom(start.add(dir.scale(gripLen * 0.5)));
    alignAlongDir(grip, dir);
    grip.material = gripMat;

    const innerRing = track(
      MeshBuilder.CreateCylinder(
        `V3_BIKE_COLLAR_IN_${side}`,
        { diameter: 0.034, height: 0.010, tessellation: 10 },
        scene,
      ),
    );
    innerRing.parent = root;
    innerRing.position.copyFrom(start.add(dir.scale(0.004)));
    alignAlongDir(innerRing, dir);
    innerRing.material = darkAlloyMat;

    const outerRing = track(
      MeshBuilder.CreateCylinder(
        `V3_BIKE_COLLAR_OUT_${side}`,
        { diameter: 0.034, height: 0.010, tessellation: 10 },
        scene,
      ),
    );
    outerRing.parent = root;
    outerRing.position.copyFrom(start.add(dir.scale(gripLen - 0.003)));
    alignAlongDir(outerRing, dir);
    outerRing.material = darkAlloyMat;

    const endPlug = track(
      MeshBuilder.CreateCylinder(
        `V3_BIKE_PLUG_${side}`,
        { diameter: 0.029, height: 0.008, tessellation: 10 },
        scene,
      ),
    );
    endPlug.parent = root;
    endPlug.position.copyFrom(start.add(dir.scale(gripLen + 0.003)));
    alignAlongDir(endPlug, dir);
    endPlug.material = alloyMat;
  };
  addGripAssembly("L", gripStartL, dirL);
  addGripAssembly("R", gripStartR, dirR);

  // ---------------- 4. Dual Silver Brake Levers + Curved Matte-Black Brake Cables ----------------
  const addBrakeSide = (side: "L" | "R", sign: -1 | 1, start: Vector3, dir: Vector3) => {
    const mountPos = start.add(dir.scale(-0.022));
    const mount = track(
      MeshBuilder.CreateCylinder(
        `V3_BIKE_BRAKE_MOUNT_${side}`,
        { diameter: 0.028, height: 0.022, tessellation: 8 },
        scene,
      ),
    );
    mount.parent = root;
    mount.position.copyFrom(mountPos);
    alignAlongDir(mount, dir);
    mount.material = darkAlloyMat;

    const leverBase = mountPos.add(new Vector3(0.008 * sign, -0.011, 0.016));
    const leverPath = [
      leverBase,
      leverBase.add(dir.scale(0.026)).add(new Vector3(0, -0.010, 0.022)),
      leverBase.add(dir.scale(0.062)).add(new Vector3(0, -0.020, 0.028)),
      leverBase.add(dir.scale(0.098)).add(new Vector3(0, -0.027, 0.020)),
      leverBase.add(dir.scale(0.114)).add(new Vector3(0, -0.031, 0.006)),
    ];
    const lever = track(
      MeshBuilder.CreateTube(
        `V3_BIKE_LEVER_${side}`,
        { path: leverPath, radius: 0.0056, tessellation: 5, cap: Mesh.CAP_ALL },
        scene,
      ),
    );
    lever.parent = root;
    lever.material = alloyMat;

    const leverTip = track(
      MeshBuilder.CreateSphere(
        `V3_BIKE_LEVER_TIP_${side}`,
        { diameter: 0.013, segments: 5 },
        scene,
      ),
    );
    leverTip.parent = root;
    leverTip.position.copyFrom(leverPath[leverPath.length - 1]);
    leverTip.material = alloyMat;

    // Gracefully drooping brake cable tube routing inward toward fork headtube
    const cablePath = [
      mountPos.add(new Vector3(-0.012 * sign, -0.008, 0.018)),
      new Vector3(0.125 * sign, -0.025, 0.055),
      new Vector3(0.088 * sign, -0.068, 0.092),
      new Vector3(0.048 * sign, -0.112, 0.106),
      new Vector3(0.022 * sign, -0.155, 0.096),
      new Vector3(0.012 * sign, -0.195, 0.082),
    ];
    const cable = track(
      MeshBuilder.CreateTube(
        `V3_BIKE_CABLE_${side}`,
        { path: cablePath, radius: 0.0028, tessellation: 5, cap: Mesh.NO_CAP },
        scene,
      ),
    );
    cable.parent = root;
    cable.material = cableMat;
  };
  addBrakeSide("L", -1, gripStartL, dirL);
  addBrakeSide("R", 1, gripStartR, dirR);

  // ---------------- 5. Polished Brass Dome Bell + Animated Thumb Striker ----------------
  const bellBase = new Vector3(0.118, 0.012, -0.010);
  const bellGroup = new TransformNode("V3_BIKE_BELL_GROUP", scene);
  bellGroup.parent = root;
  bellGroup.position.copyFrom(bellBase);
  scope.own(bellGroup);

  const bellClamp = track(
    MeshBuilder.CreateCylinder("V3_BIKE_BELL_CLAMP", { diameter: 0.026, height: 0.022, tessellation: 10 }, scene),
  );
  bellClamp.parent = bellGroup;
  bellClamp.position.set(0, 0.002, 0);
  bellClamp.material = darkAlloyMat;

  const domeProfile = [
    new Vector3(0.024, 0.0, 0),
    new Vector3(0.024, 0.009, 0),
    new Vector3(0.020, 0.018, 0),
    new Vector3(0.011, 0.024, 0),
    new Vector3(0.001, 0.026, 0),
  ];
  const bellDome = track(
    MeshBuilder.CreateLathe(
      "V3_BIKE_BELL_DOME",
      { shape: domeProfile, tessellation: 14, sideOrientation: Mesh.FRONTSIDE },
      scene,
    ),
  );
  bellDome.parent = bellGroup;
  bellDome.position.set(0, 0.012, 0);
  bellDome.material = brassMat;

  const bellFinial = track(
    MeshBuilder.CreateCylinder("V3_BIKE_BELL_NUT", { diameter: 0.009, height: 0.006, tessellation: 6 }, scene),
  );
  bellFinial.parent = bellGroup;
  bellFinial.position.set(0, 0.039, 0);
  bellFinial.material = brassMat;

  // Pivoting thumb striker lever + brass hammer head
  const strikerPivot = new TransformNode("V3_BIKE_BELL_STRIKER_PIVOT", scene);
  strikerPivot.parent = bellGroup;
  strikerPivot.position.set(-0.021, 0.011, -0.014);
  scope.own(strikerPivot);

  const strikerArm = track(
    MeshBuilder.CreateBox("V3_BIKE_STRIKER_ARM", { width: 0.006, height: 0.005, depth: 0.028 }, scene),
  );
  strikerArm.parent = strikerPivot;
  strikerArm.position.set(-0.004, 0.002, -0.012);
  strikerArm.material = darkAlloyMat;

  const strikerThumb = track(
    MeshBuilder.CreateCylinder("V3_BIKE_STRIKER_THUMB", { diameter: 0.012, height: 0.006, tessellation: 6 }, scene),
  );
  strikerThumb.parent = strikerPivot;
  strikerThumb.position.set(-0.006, 0.005, -0.026);
  strikerThumb.material = brassMat;

  // ---------------- 6. Dark-Steel Front Wire Basket + Canvas Tote + Navy Notebook ----------------
  const basketGroup = new TransformNode("V3_BIKE_BASKET_GROUP", scene);
  basketGroup.parent = root;
  basketGroup.position.set(0, -0.024, 0);
  scope.own(basketGroup);

  const makeRoundedRectLoop = (halfW: number, zNear: number, zFar: number, y: number, r: number): Vector3[] => [
    new Vector3(-halfW + r, y, zNear),
    new Vector3(halfW - r, y, zNear),
    new Vector3(halfW, y, zNear + r),
    new Vector3(halfW, y, zFar - r),
    new Vector3(halfW - r, y, zFar),
    new Vector3(-halfW + r, y, zFar),
    new Vector3(-halfW, y, zFar - r),
    new Vector3(-halfW, y, zNear + r),
    new Vector3(-halfW + r, y, zNear),
  ];

  const topRim = track(
    MeshBuilder.CreateTube(
      "V3_BIKE_BASKET_TOP",
      { path: makeRoundedRectLoop(0.155, 0.125, 0.308, -0.048, 0.026), radius: 0.0042, tessellation: 6 },
      scene,
    ),
  );
  topRim.parent = basketGroup;
  topRim.material = basketMat;

  const midRim = track(
    MeshBuilder.CreateTube(
      "V3_BIKE_BASKET_MID",
      { path: makeRoundedRectLoop(0.145, 0.130, 0.298, -0.105, 0.024), radius: 0.0023, tessellation: 5 },
      scene,
    ),
  );
  midRim.parent = basketGroup;
  midRim.material = basketMat;

  // Helper wire connecting two 3D endpoints
  const addWire = (name: string, a: Vector3, b: Vector3, diam: number) => {
    const diff = b.subtract(a);
    const wire = track(
      MeshBuilder.CreateCylinder(name, { diameter: diam, height: diff.length(), tessellation: 5, cap: Mesh.NO_CAP }, scene),
    );
    wire.parent = basketGroup;
    wire.position.copyFrom(a.add(b).scale(0.5));
    alignAlongDir(wire, diff);
    wire.material = basketMat;
  };

  // 8 vertical tapered wire struts (front/sides/back)
  const frontXs = [-0.115, -0.040, 0.040, 0.115];
  frontXs.forEach((x, idx) => {
    addWire(`V3_BIKE_WIRE_F_${idx}`, new Vector3(x * 0.90, -0.185, 0.285), new Vector3(x, -0.048, 0.308), 0.0034);
  });
  addWire("V3_BIKE_WIRE_SL", new Vector3(-0.136, -0.185, 0.210), new Vector3(-0.155, -0.048, 0.216), 0.0034);
  addWire("V3_BIKE_WIRE_SR", new Vector3(0.136, -0.185, 0.210), new Vector3(0.155, -0.048, 0.216), 0.0034);
  addWire("V3_BIKE_WIRE_BL", new Vector3(-0.110, -0.185, 0.136), new Vector3(-0.125, -0.048, 0.125), 0.0034);
  addWire("V3_BIKE_WIRE_BR", new Vector3(0.110, -0.185, 0.136), new Vector3(0.125, -0.048, 0.125), 0.0034);

  // 3 front horizontal cross wires for woven basket silhouette
  for (let i = 0; i < 3; i++) {
    const t = (i + 1) / 4;
    const wy = -0.185 + t * (0.185 - 0.048);
    const wz = 0.285 + t * (0.308 - 0.285);
    const hw = 0.132 + t * 0.018;
    addWire(`V3_BIKE_WIRE_H_${i}`, new Vector3(-hw, wy, wz), new Vector3(hw, wy, wz), 0.0028);
  }

  // Twin steel stem mounting brackets
  addWire("V3_BIKE_BRACKET_L", new Vector3(-0.042, -0.064, 0.072), new Vector3(-0.056, -0.068, 0.128), 0.006);
  addWire("V3_BIKE_BRACKET_R", new Vector3(0.042, -0.064, 0.072), new Vector3(0.056, -0.068, 0.128), 0.006);

  // Cream canvas tote bag corner leaning gently inside left basket edge
  const tote = track(
    MeshBuilder.CreateBox("V3_BIKE_TOTE", { width: 0.16, height: 0.125, depth: 0.11 }, scene),
  );
  tote.parent = basketGroup;
  tote.position.set(-0.044, -0.108, 0.214);
  tote.rotation.set(-0.18, 0.22, -0.14);
  tote.material = toteMat;

  const toteStrap = track(
    MeshBuilder.CreateTube(
      "V3_BIKE_TOTE_STRAP",
      {
        path: [
          new Vector3(-0.088, -0.062, 0.188),
          new Vector3(-0.072, -0.040, 0.218),
          new Vector3(-0.022, -0.044, 0.236),
          new Vector3(0.010, -0.072, 0.228),
        ],
        radius: 0.0046,
        tessellation: 6,
      },
      scene,
    ),
  );
  toteStrap.parent = basketGroup;
  toteStrap.material = toteMat;

  // Rolled navy Lushan notebook tucked on the right side of the basket
  const notebook = track(
    MeshBuilder.CreateCylinder("V3_BIKE_NOTEBOOK", { diameter: 0.036, height: 0.140, tessellation: 10 }, scene),
  );
  notebook.parent = basketGroup;
  notebook.position.set(0.074, -0.088, 0.226);
  notebook.rotation.set(0.66, -0.24, 0.36);
  notebook.material = notebookMat;

  const notebookCore = track(
    MeshBuilder.CreateCylinder("V3_BIKE_NOTEBOOK_CORE", { diameter: 0.029, height: 0.142, tessellation: 8 }, scene),
  );
  notebookCore.parent = basketGroup;
  notebookCore.position.copyFrom(notebook.position);
  notebookCore.rotation.copyFrom(notebook.rotation);
  notebookCore.material = paperMat;

  // ---------------- Animation State ----------------
  let prevYaw: number | null = null;
  let steerYaw = 0;
  let leanRoll = 0;
  let cadence = 0;
  const bellStrikes: number[] = [];

  return {
    root,
    triangleCount: triCount,
    triggerBellStrike(nowMs: number = performance.now()): void {
      for (const offset of STRIKE_OFFSETS_MS) {
        bellStrikes.push(nowMs + offset);
      }
      // Cap queued strikes in case player spams G rapidly
      while (bellStrikes.length > 6) bellStrikes.shift();
    },
    update({ nowMs, dt, yawBabylon, speedKmh, visible }): void {
      root.setEnabled(visible);
      if (!visible) {
        prevYaw = yawBabylon;
        return;
      }

      const speedNorm = Math.min(1, speedKmh / 24);
      let yawRate = 0;
      if (prevYaw !== null && dt > 0.001) {
        const dy = normalizeAngle(yawBabylon - prevYaw);
        // Ignore teleports / large instant snaps
        if (Math.abs(dy) < 1.0) {
          yawRate = Math.max(-4, Math.min(4, dy / dt));
        }
      }
      prevYaw = yawBabylon;

      const damp = 1 - Math.exp(-dt * 9.5);
      const targetSteer = Math.max(-0.10, Math.min(0.10, yawRate * 0.042));
      const targetLean = Math.max(-0.045, Math.min(0.045, -yawRate * 0.024 * (0.4 + 0.6 * speedNorm)));
      steerYaw += (targetSteer - steerYaw) * damp;
      leanRoll += (targetLean - leanRoll) * damp;

      cadence += dt * (4.2 + speedNorm * 6.5);
      const bobY = Math.sin(cadence * 2) * 0.0065 * speedNorm;
      const swayX = Math.sin(cadence) * 0.0035 * speedNorm;

      root.position.set(swayX, BASE_POS_Y + bobY, BASE_POS_Z);
      root.rotation.set(BASE_ROT_X + speedNorm * 0.015, steerYaw, leanRoll);

      // Process active double-ding bell striker impulses (0ms & 140ms)
      let strikeAngle = 0;
      let ringVib = 0;
      for (let i = bellStrikes.length - 1; i >= 0; i--) {
        const elapsed = nowMs - bellStrikes[i];
        if (elapsed > 220) {
          bellStrikes.splice(i, 1);
          continue;
        }
        if (elapsed < 0) continue;
        // Lever presses down 24° (0.42 rad) in first 25ms and springs back cleanly
        if (elapsed <= 25) {
          strikeAngle = Math.max(strikeAngle, (elapsed / 25) * 0.42);
        } else if (elapsed <= 130) {
          const r = 1 - (elapsed - 25) / 105;
          strikeAngle = Math.max(strikeAngle, r * r * 0.42);
        }
        // Brass dome high-frequency ring shiver for 180ms after impact
        if (elapsed >= 18 && elapsed <= 198) {
          const env = 1 - (elapsed - 18) / 180;
          ringVib += Math.sin(elapsed * 0.42) * env * 0.0018;
        }
      }
      strikerPivot.rotation.x = -strikeAngle;
      bellDome.position.x = ringVib;
      bellDome.rotation.z = ringVib * 22;
    },
  };
}
