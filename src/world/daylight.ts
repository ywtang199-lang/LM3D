import { type AbstractMesh, BoundingBox, Constants, MirrorTexture, Plane, RawTexture3D, Scene, Texture, Vector3 } from "@babylonjs/core";
import type { CampusLoadResult } from "./loadCampus";

export function installDaylight(scene: Scene, campus: CampusLoadResult, sky: AbstractMesh, enabled: () => boolean) {
  if (scene.getEngine().version < 2) return;
  // RGB cube, red varies fastest. Keep neutral black and white fixed.
  const n = 33;
  const data = new Uint8ClampedArray(n ** 3 * 4);
  let i = 0;
  for (let z = 0; z < n; z++) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const r = x / 32, g = y / 32, b = z / 32;
    const l = .2126 * r + .7152 * g + .0722 * b;
    const mid = 4 * l * (1 - l);
    data[i++] = 255 * (r + mid * (.04 * (r - l) + .024 * (l - .5)));
    data[i++] = 255 * (g + mid * (.035 * (g - l) + .006));
    data[i++] = 255 * (b + mid * (.04 * (b - l) + .028 * (.55 - l)));
    data[i++] = 255;
  }
  const lut = new RawTexture3D(new Uint8Array(data.buffer), n, n, n,
    Constants.TEXTUREFORMAT_RGBA, scene, false, false, Texture.BILINEAR_SAMPLINGMODE);
  lut.wrapU = lut.wrapV = lut.wrapR = Texture.CLAMP_ADDRESSMODE;
  const ipc = scene.imageProcessingConfiguration;
  ipc.colorGradingTexture = lut;
  ipc.colorGradingEnabled = true;

  const water = campus.water?.material;
  const pond = campus.meshes.find(info => info.tag === "WATER");
  if (!pond || !water) return;
  const center = pond.mesh.getBoundingInfo().boundingBox.centerWorld;
  const mirror = new MirrorTexture("GatePondReflection", 512, scene, false);
  mirror.mirrorPlane = new Plane(0, -1, 0, center.y);
  mirror.renderList = campus.meshes.filter(({ mesh, tag }) =>
    tag !== "WATER" && mesh.isVisible && mesh.material !== water &&
    mesh.getBoundingInfo().boundingBox.maximumWorld.y > center.y &&
    BoundingBox.IntersectsSphere(mesh.getBoundingInfo().boundingBox.minimumWorld,
      mesh.getBoundingInfo().boundingBox.maximumWorld, center, 95)
  ).map(info => info.mesh);
  mirror.renderList.push(sky);
  scene.onBeforeRenderObservable.add(() => {
    const camera = scene.activeCamera;
    const near = enabled() && camera && Vector3.DistanceSquared(camera.globalPosition, center) < 55 ** 2;
    const target = near ? mirror : null;
    if (water.reflectionTexture !== target) {
      water.reflectionTexture = target;
      // The local reflection needs more surface variation than the distant HDR sky.
      campus.water!.normalMap.level = target ? 1.15 : .55;
    }
  });
}
