import {
  type AbstractMesh,
  BoundingBox,
  Constants,
  Frustum,
  Matrix,
  MirrorTexture,
  Plane,
  RawTexture3D,
  Scene,
  Texture,
  Vector3,
} from "@babylonjs/core";
import { blenderToBabylon } from "./coords";
import type { CampusLoadResult } from "./loadCampus";

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

/**
 * Build a 33x33x33 "通透日光" (Clear Architectural Daylight) 3D LUT in sRGB space.
 * - Clean photographic S-curve micro-contrast with airy highlights and anchored shadows.
 * - Crisp azure sky blues, rich terracotta brick warmth, natural fresh emerald foliage.
 * - Preserves pure black (0,0,0), pure white (1,1,1) and balanced dusk shadow legibility.
 */
function buildClearDaylightLut(scene: Scene): RawTexture3D {
  const n = 33;
  const data = new Uint8ClampedArray(n * n * n * 4);
  let i = 0;

  for (let z = 0; z < n; z++) {
    const b0 = z / (n - 1);
    for (let y = 0; y < n; y++) {
      const g0 = y / (n - 1);
      for (let x = 0; x < n; x++) {
        const r0 = x / (n - 1);

        // 1. Filmic micro S-curve around neutral midpoint (crisp daylight clarity, no crushed blacks)
        const sCurve = (v: number): number => {
          const smooth = v * v * (3 - 2 * v);
          // Slight highlight openness + gentle shadow contrast.
          // V3 Track B: 0.22 -> 0.18, a softer photographic S-curve that keeps the
          // cool blue shadow separation without crushing the terracotta brick.
          return clamp01(v + (smooth - v) * 0.18);
        };
        let r = sCurve(r0);
        let g = sCurve(g0);
        let b = sCurve(b0);

        // 2. Selective natural vibrance (stronger in midtones, gentle near highlights/blacks)
        const luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        const midMask = 4.0 * luma * (1.0 - luma); // peaks at 1.0 around luma=0.5, 0 at 0 & 1
        const maxC = Math.max(r, g, b);
        const minC = Math.min(r, g, b);
        const sat = maxC > 1e-4 ? (maxC - minC) / maxC : 0;
        const vibrance = (0.14 * (1.0 - 0.55 * sat)) * midMask;
        r = luma + (r - luma) * (1.0 + vibrance);
        g = luma + (g - luma) * (1.0 + vibrance * 0.95);
        b = luma + (b - luma) * (1.0 + vibrance * 1.08);

        // 3. Architectural split-tone: subtle crisp cool-azure shadow clarity + clean warm sunlight
        const shadowWeight = Math.pow(1.0 - luma, 2.2) * Math.min(1.0, luma * 5.0);
        const highWeight = Math.pow(luma, 1.8) * Math.min(1.0, (1.0 - luma) * 5.0);
        r += highWeight * 0.022 - shadowWeight * 0.014;
        g += highWeight * 0.010 - shadowWeight * 0.002;
        b -= highWeight * 0.010;
        b += shadowWeight * 0.024;

        // 4. Clean foliage & sky separation.
        // V3 Track B: the old +0.06 green boost turned lawns and camphor crowns into
        // fluorescent toy green. Compress the pure green saturation instead and add
        // a touch of sunlit warm yellow, giving a deep southern evergreen tone.
        const greenDom = Math.max(0, g - Math.max(r, b));
        if (greenDom > 0.01) {
          g -= greenDom * 0.035 * midMask;
          b -= greenDom * 0.012 * midMask;
          r += greenDom * 0.022 * midMask;
        }
        const blueDom = Math.max(0, b - Math.max(r, g));
        if (blueDom > 0.01) {
          b += blueDom * 0.05 * midMask;
          g += blueDom * 0.02 * midMask;
        }

        data[i++] = Math.round(clamp01(r) * 255);
        data[i++] = Math.round(clamp01(g) * 255);
        data[i++] = Math.round(clamp01(b) * 255);
        data[i++] = 255;
      }
    }
  }

  const lut = new RawTexture3D(
    new Uint8Array(data.buffer),
    n,
    n,
    n,
    Constants.TEXTUREFORMAT_RGBA,
    scene,
    false,
    false,
    Texture.BILINEAR_SAMPLINGMODE,
  );
  lut.name = "CAMPUS_DAYLIGHT_LUT_33";
  lut.wrapU = lut.wrapV = lut.wrapR = Texture.CLAMP_ADDRESSMODE;
  lut.anisotropicFilteringLevel = 1;
  return lut;
}

interface PondMirrorZone {
  center: Vector3;
  bounds: BoundingBox;
  waterY: number;
  maxDistSq: number;
  candidates: AbstractMesh[];
}

function clampMirrorSize(value: number): number {
  if (!Number.isFinite(value)) return 512;
  return Math.max(256, Math.min(1024, Math.round(value)));
}

export function installDaylight(
  scene: Scene,
  campus: CampusLoadResult,
  sky: AbstractMesh,
  enabled: () => boolean,
  getMinRefreshMs: () => number = () => 28,
  /**
   * V3 Track B: discrete GPUs render the pond mirror at 768 px for a visibly
   * sharper architectural reflection; low quality and integrated GPUs stay at
   * 512 px to keep the 60 FPS budget safe.
   */
  getMirrorResolution: () => number = () => 512,
) {
  if (scene.getEngine().version < 2) return;

  const lut = buildClearDaylightLut(scene);
  const ipc = scene.imageProcessingConfiguration;
  ipc.colorGradingTexture = lut;
  ipc.colorGradingEnabled = true;

  const water = campus.water?.material;
  const pond = campus.meshes.find((info) => info.tag === "WATER");
  if (!pond || !water) return;

  // WATER_REFLECTING_POND combines BOTH the south Main Gate Reflecting Pool (z=0.09)
  // and the north Morning Pond (z=0.12). Track each real pond center independently so
  // reflections work immediately at main gate spawn (22m away) AND at the north pond!
  const southCenter = blenderToBabylon([1.5, -64.0, 0.09]);
  const northCenter = blenderToBabylon([5.0, 45.5, 0.12]);

  const buildCandidates = (center: Vector3, waterY: number, radius: number): AbstractMesh[] => {
    const list = campus.renderMeshes
      .filter(
        mesh =>
          !/^(GROUND_|INST_GROUP_(prop|shrub|potted|modular)|INST_ARCH_(STAIR_|AC_|CORRIDOR_PLANTER)|INST_recycling)/i.test(mesh.name) &&
          mesh.isVisible &&
          mesh.material !== water &&
          mesh.getBoundingInfo().boundingBox.maximumWorld.y > waterY + 0.18 &&
          BoundingBox.IntersectsSphere(
            mesh.getBoundingInfo().boundingBox.minimumWorld,
            mesh.getBoundingInfo().boundingBox.maximumWorld,
            center,
            radius,
          ),
      );
    list.push(sky);
    return list;
  };

  // Both pools are 12 x 19 m. Include a margin for ripple displacement.
  const extent = new Vector3(6.3, 0.1, 9.8);
  const bounds = (center: Vector3) => new BoundingBox(center.subtract(extent), center.add(extent));
  const zones: PondMirrorZone[] = [
    {
      center: southCenter,
      bounds: bounds(southCenter),
      waterY: 0.09,
      maxDistSq: 60 * 60,
      candidates: buildCandidates(southCenter, 0.09, 98),
    },
    {
      center: northCenter,
      bounds: bounds(northCenter),
      waterY: 0.12,
      maxDistSq: 55 * 55,
      candidates: buildCandidates(northCenter, 0.12, 85),
    },
  ];

  let currentMirrorSize = clampMirrorSize(getMirrorResolution());
  const mirror = new MirrorTexture("GatePondReflection", currentMirrorSize, scene, false);
  mirror.mirrorPlane = new Plane(0, -1, 0, zones[0].waterY);
  mirror.level = 1.15;
  mirror.renderList = zones[0].candidates;

  // Babylon installs the mirrored view before requesting the custom list.
  const planes = Frustum.GetPlanes(Matrix.Identity());
  const visible: AbstractMesh[] = [];
  mirror.getCustomRenderList = (_, list, count) => {
    if (!list) return null;
    Frustum.GetPlanesToRef(scene.getTransformMatrix(), planes);
    visible.length = 0;
    const zone = zones[activeZoneIndex];
    const eye = scene.activeCamera!.globalPosition;
    const h = Math.max(0, eye.y - zone.waterY);
    const lo = zone.bounds.minimumWorld;
    const hi = zone.bounds.maximumWorld;
    // Clip to rays from the reflected eye through the four pool edges.
    // Intersection at water level is (h * objectXZ + y * eyeXZ) / (h + y).
    const outside = (dx: number, de: number, bottom: number, top: number) =>
      h * dx + de * (de > 0 ? top : bottom) < 0;
    for (let idx = 0; idx < count; idx++) {
      const mesh = list[idx];
      if (mesh !== sky) {
        const box = mesh.getBoundingInfo().boundingBox;
        if (!box.isInFrustum(planes)) continue;
        const a = box.minimumWorld, b = box.maximumWorld;
        const bottom = Math.max(0, a.y - zone.waterY), top = b.y - zone.waterY;
        if (outside(b.x - lo.x, eye.x - lo.x, bottom, top) ||
            outside(hi.x - a.x, hi.x - eye.x, bottom, top) ||
            outside(b.z - lo.z, eye.z - lo.z, bottom, top) ||
            outside(hi.z - a.z, hi.z - eye.z, bottom, top)) continue;
      }
      visible.push(mesh);
    }
    return visible;
  };

  // Reflection contains static scenery and slowly drifting sky; water normal animation
  // runs every frame in the main pass independently of this render target.
  // Keep water.reflectionTexture permanently null so campus_sky.hdr IBL stays bound;
  // PondWaterPlugin manages MirrorTexture scheduling and projection sampling.
  mirror.refreshRate = 30;
  water.reflectionTexture = null;
  campus.water!.setMirror(mirror, false);
  const lastView = Matrix.Zero();
  const lastProjection = Matrix.Zero();
  let lastExposure = NaN;
  let lastRefresh = -Infinity;
  let activeZoneIndex = 0;
  let mirrorWasActive = false;
  const lastEye = Vector3.Zero();
  const lastForward = Vector3.Zero();

  scene.onBeforeRenderObservable.add(() => {
    const camera = scene.activeCamera;

    // V3 Track B: follow the quality manager - discrete GPUs get the 768 px
    // mirror, low quality / integrated GPUs fall back to 512 px.
    const desiredMirrorSize = clampMirrorSize(getMirrorResolution());
    if (desiredMirrorSize !== currentMirrorSize) {
      try {
        mirror.resize(desiredMirrorSize);
        currentMirrorSize = mirror.getSize().width;
        mirror.resetRefreshCounter();
      } catch {
        currentMirrorSize = desiredMirrorSize;
      }
    }

    let chosenIdx = -1;
    if (enabled() && camera) {
      camera.getViewMatrix();
      camera.getProjectionMatrix();
      const camPos = camera.globalPosition;
      const d0 = Vector3.DistanceSquared(camPos, zones[0].center);
      const d1 = Vector3.DistanceSquared(camPos, zones[1].center);
      if (d0 <= d1 && d0 < zones[0].maxDistSq) chosenIdx = 0;
      else if (d1 < zones[1].maxDistSq) chosenIdx = 1;
      if (chosenIdx >= 0) {
        Frustum.GetPlanesToRef(camera.getTransformationMatrix(), planes);
        if (!zones[chosenIdx].bounds.isInFrustum(planes)) chosenIdx = -1;
      }
    }

    const near = chosenIdx >= 0;
    if (near && camera) {
      const zoneChanged = chosenIdx !== activeZoneIndex;
      if (zoneChanged) {
        activeZoneIndex = chosenIdx;
        const zone = zones[chosenIdx];
        mirror.mirrorPlane.d = zone.waterY;
        mirror.renderList = zone.candidates;
      }
      const view = camera.getViewMatrix();
      const projection = camera.getProjectionMatrix();
      const now = performance.now();
      const minRefresh = getMinRefreshMs();
      const alignment =
        view.m[2] * lastForward.x + view.m[6] * lastForward.y + view.m[10] * lastForward.z;
      const moved =
        !lastView.equals(view) &&
        (alignment < 0.998 || Vector3.DistanceSquared(lastEye, camera.globalPosition) > 0.25 ||
          (now - lastRefresh >= minRefresh &&
            (alignment < 0.99999 || Vector3.DistanceSquared(lastEye, camera.globalPosition) > 0.0025)));
      if (
        zoneChanged ||
        !mirrorWasActive ||
        moved ||
        !lastProjection.equals(projection) ||
        lastExposure !== ipc.exposure
      ) {
        mirror.resetRefreshCounter();
        lastRefresh = now;
        lastEye.copyFrom(camera.globalPosition);
        lastForward.set(view.m[2], view.m[6], view.m[10]);
        lastView.copyFrom(view);
        lastProjection.copyFrom(projection);
        lastExposure = ipc.exposure;
      }
    }

    if (mirrorWasActive !== near) {
      mirrorWasActive = near;
      campus.water!.setMirror(mirror, near);
      // V3 Track B: a much gentler normal amplitude keeps the south gate pool a
      // razor sharp mirror while the analytic silk ripple keeps it alive.
      campus.water!.normalMap.level = near ? 0.24 : 0.18;
    }
  });
}
