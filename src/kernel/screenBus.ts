import {
  Color3,
  DynamicTexture,
  Material,
  Mesh,
  MeshBuilder,
  PBRMaterial,
  Scene,
  StandardMaterial,
  type BaseTexture,
} from "@babylonjs/core";
import { blenderToBabylon, type Vec3Tuple } from "../world/coords";
import type { Disposable } from "./contracts";

export type ScreenDrawFn = (ctx: CanvasRenderingContext2D, width: number, height: number) => void;

interface MaterialSnapshot {
  material: Material;
  albedoTexture?: BaseTexture | null;
  emissiveTexture?: BaseTexture | null;
  diffuseTexture?: BaseTexture | null;
  emissiveColor?: Color3;
  emissiveIntensity?: number;
}

interface ActiveMaterialOverride {
  materialName: string;
  texture: DynamicTexture;
  snapshot: MaterialSnapshot;
  width: number;
  height: number;
  disposed: boolean;
}

interface ActiveOverlay {
  id: string;
  mesh: Mesh;
  material: StandardMaterial;
  texture: DynamicTexture;
  width: number;
  height: number;
  disposed: boolean;
}

/**
 * Zero-leak DynamicTexture manager for campus LED screens, smartboards, paintings
 * and overlay scoreboards. Restores original GLB textures and disposes created
 * textures on release or room exit so activeTextureCount returns cleanly to baseline.
 */
export class ScreenBus {
  private readonly materialOverrides = new Map<string, ActiveMaterialOverride>();
  private readonly overlays = new Map<string, ActiveOverlay>();

  constructor(private readonly scene: Scene) {}

  activeCount(): number {
    return this.materialOverrides.size + this.overlays.size;
  }

  /**
   * Override a unique GLB material (e.g. `mat_int_aud_led`, `mat_rostrum_led`,
   * `mat_classroom_smartboard`) with a managed DynamicTexture.
   */
  overrideMaterial(
    materialName: string,
    width: number,
    height: number,
    draw: ScreenDrawFn,
    emissiveBoost = 1.0,
  ): Disposable | null {
    const existing = this.materialOverrides.get(materialName);
    if (existing && !existing.disposed && this.scene.materials.includes(existing.snapshot.material)) {
      const ctx = existing.texture.getContext() as unknown as CanvasRenderingContext2D;
      draw(ctx, existing.width, existing.height);
      existing.texture.update(false);
      return { dispose: () => this.releaseMaterial(materialName) };
    }
    if (existing) {
      this.releaseMaterial(materialName);
    }

    const mat = this.scene.materials.find((m) => m.name === materialName);
    if (!mat) return null;

    const tex = new DynamicTexture(
      `V3_SCREEN_${materialName}`,
      { width, height },
      this.scene,
      false,
    );
    const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
    draw(ctx, width, height);
    tex.update(false);

    const snapshot: MaterialSnapshot = { material: mat };
    if (mat instanceof PBRMaterial) {
      snapshot.albedoTexture = mat.albedoTexture;
      snapshot.emissiveTexture = mat.emissiveTexture;
      snapshot.emissiveColor = mat.emissiveColor.clone();
      snapshot.emissiveIntensity = mat.emissiveIntensity;
      mat.albedoTexture = tex;
      mat.emissiveTexture = tex;
      mat.emissiveColor = new Color3(1, 1, 1);
      mat.emissiveIntensity = Math.max(0.85, emissiveBoost);
    } else if (mat instanceof StandardMaterial) {
      snapshot.diffuseTexture = mat.diffuseTexture;
      snapshot.emissiveTexture = mat.emissiveTexture;
      snapshot.emissiveColor = mat.emissiveColor.clone();
      mat.diffuseTexture = tex;
      mat.emissiveTexture = tex;
      mat.emissiveColor = new Color3(emissiveBoost, emissiveBoost, emissiveBoost);
    } else {
      tex.dispose();
      return null;
    }

    this.materialOverrides.set(materialName, {
      materialName,
      texture: tex,
      snapshot,
      width,
      height,
      disposed: false,
    });
    return { dispose: () => this.releaseMaterial(materialName) };
  }

  /**
   * Create or update a thin self-lit overlay screen plane in Blender coordinates
   * (used where the target board is merged without a dedicated material, e.g. gym scoreboard).
   */
  upsertOverlay(
    id: string,
    opts: {
      centerB: Vec3Tuple;
      widthM: number;
      heightM: number;
      facing: "+X" | "-X" | "+Y" | "-Y";
      texWidth?: number;
      texHeight?: number;
    },
    draw: ScreenDrawFn,
  ): Disposable {
    const existing = this.overlays.get(id);
    if (existing && !existing.disposed && !existing.mesh.isDisposed()) {
      const ctx = existing.texture.getContext() as unknown as CanvasRenderingContext2D;
      draw(ctx, existing.width, existing.height);
      existing.texture.update(false);
      return { dispose: () => this.releaseOverlay(id) };
    }
    if (existing) this.releaseOverlay(id);

    const w = opts.texWidth ?? 512;
    const h = opts.texHeight ?? 256;
    const mesh = MeshBuilder.CreatePlane(
      `V3_OVERLAY_${id}`,
      { width: opts.widthM, height: opts.heightM },
      this.scene,
    );
    mesh.position.copyFrom(blenderToBabylon(opts.centerB));
    mesh.isPickable = false;
    mesh.checkCollisions = false;
    // Babylon CreatePlane faces -Z (which corresponds to Blender +Y!)
    // Blender (-x, z, -y): +Y -> -Z (yaw 0), -Y -> +Z (yaw PI), +X -> -X (yaw +PI/2), -X -> +X (yaw -PI/2)
    switch (opts.facing) {
      case "+Y":
        mesh.rotation.y = 0;
        break;
      case "-Y":
        mesh.rotation.y = Math.PI;
        break;
      case "+X":
        mesh.rotation.y = Math.PI * 0.5;
        break;
      case "-X":
        mesh.rotation.y = -Math.PI * 0.5;
        break;
    }

    const tex = new DynamicTexture(`V3_OVERLAY_TEX_${id}`, { width: w, height: h }, this.scene, false);
    const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
    draw(ctx, w, h);
    tex.update(false);

    const mat = new StandardMaterial(`V3_OVERLAY_MAT_${id}`, this.scene);
    mat.diffuseTexture = tex;
    mat.emissiveTexture = tex;
    mat.emissiveColor = new Color3(1, 1, 1);
    mat.specularColor = Color3.Black();
    mat.disableLighting = true;
    mesh.material = mat;

    this.overlays.set(id, { id, mesh, material: mat, texture: tex, width: w, height: h, disposed: false });
    return { dispose: () => this.releaseOverlay(id) };
  }

  releaseMaterial(materialName: string): void {
    const entry = this.materialOverrides.get(materialName);
    if (!entry) return;
    this.materialOverrides.delete(materialName);
    entry.disposed = true;
    const { snapshot, texture } = entry;
    if (this.scene.materials.includes(snapshot.material)) {
      if (snapshot.material instanceof PBRMaterial) {
        snapshot.material.albedoTexture = snapshot.albedoTexture ?? null;
        snapshot.material.emissiveTexture = snapshot.emissiveTexture ?? null;
        if (snapshot.emissiveColor) snapshot.material.emissiveColor.copyFrom(snapshot.emissiveColor);
        if (typeof snapshot.emissiveIntensity === "number") {
          snapshot.material.emissiveIntensity = snapshot.emissiveIntensity;
        }
      } else if (snapshot.material instanceof StandardMaterial) {
        snapshot.material.diffuseTexture = snapshot.diffuseTexture ?? null;
        snapshot.material.emissiveTexture = snapshot.emissiveTexture ?? null;
        if (snapshot.emissiveColor) snapshot.material.emissiveColor.copyFrom(snapshot.emissiveColor);
      }
    }
    try {
      texture.dispose();
    } catch {
      // ignore
    }
  }

  releaseOverlay(id: string): void {
    const entry = this.overlays.get(id);
    if (!entry) return;
    this.overlays.delete(id);
    entry.disposed = true;
    try {
      if (!entry.mesh.isDisposed()) entry.mesh.dispose(false, false);
    } catch {
      // ignore
    }
    try {
      entry.material.dispose(false, false);
    } catch {
      // ignore
    }
    try {
      entry.texture.dispose();
    } catch {
      // ignore
    }
  }

  /** Clean up any room-scoped material overrides or overlays before interior unload. */
  releaseByPrefix(prefix: string): void {
    for (const key of [...this.materialOverrides.keys()]) {
      if (key.startsWith(prefix)) this.releaseMaterial(key);
    }
    for (const key of [...this.overlays.keys()]) {
      if (key.startsWith(prefix)) this.releaseOverlay(key);
    }
  }

  releaseAll(): void {
    for (const key of [...this.materialOverrides.keys()]) this.releaseMaterial(key);
    for (const key of [...this.overlays.keys()]) this.releaseOverlay(key);
  }
}
