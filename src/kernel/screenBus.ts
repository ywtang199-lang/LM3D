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

interface MaterialOverride {
  material: Material;
  wasFrozen: boolean;
  texture: DynamicTexture;
  width: number;
  height: number;
  albedoTexture?: BaseTexture | null;
  emissiveTexture?: BaseTexture | null;
  diffuseTexture?: BaseTexture | null;
  emissiveColor?: Color3;
  emissiveIntensity?: number;
}

interface OverlayEntry {
  mesh: Mesh;
  material: StandardMaterial;
  texture: DynamicTexture;
  width: number;
  height: number;
}

/**
 * Zero-leak DynamicTexture helper for campus screens, paintings and overlay scoreboards.
 * Automatically unfreezes static PBR materials (introduced in b8c7e22) before swapping
 * textures, and cleanly restores original textures + freeze state + disposes on release.
 */
export class ScreenBus {
  private readonly overrides = new Map<string, MaterialOverride>();
  private readonly overlays = new Map<string, OverlayEntry>();

  constructor(private readonly scene: Scene) {}

  activeCount(): number {
    return this.overrides.size + this.overlays.size;
  }

  overrideMaterial(
    materialName: string,
    width: number,
    height: number,
    draw: ScreenDrawFn,
    emissiveBoost = 1.0,
  ): Disposable | null {
    const prev = this.overrides.get(materialName);
    if (prev && this.scene.materials.includes(prev.material)) {
      const ctx = prev.texture.getContext() as unknown as CanvasRenderingContext2D;
      draw(ctx, prev.width, prev.height);
      prev.texture.update(false);
      return { dispose: () => this.releaseMaterial(materialName) };
    }
    if (prev) this.releaseMaterial(materialName);

    const mat = this.scene.materials.find((m) => m.name === materialName);
    if (!mat) return null;

    const wasFrozen = mat.isFrozen;
    if (wasFrozen) mat.unfreeze();

    const tex = new DynamicTexture(`V3_SCREEN_${materialName}`, { width, height }, this.scene, false);
    const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
    draw(ctx, width, height);
    tex.update(false);

    const entry: MaterialOverride = { material: mat, wasFrozen, texture: tex, width, height };
    if (mat instanceof PBRMaterial) {
      entry.albedoTexture = mat.albedoTexture;
      entry.emissiveTexture = mat.emissiveTexture;
      entry.emissiveColor = mat.emissiveColor.clone();
      entry.emissiveIntensity = mat.emissiveIntensity;
      mat.albedoTexture = tex;
      mat.emissiveTexture = tex;
      mat.emissiveColor = new Color3(1, 1, 1);
      mat.emissiveIntensity = Math.max(0.85, emissiveBoost);
    } else if (mat instanceof StandardMaterial) {
      entry.diffuseTexture = mat.diffuseTexture;
      entry.emissiveTexture = mat.emissiveTexture;
      entry.emissiveColor = mat.emissiveColor.clone();
      mat.diffuseTexture = tex;
      mat.emissiveTexture = tex;
      mat.emissiveColor = new Color3(emissiveBoost, emissiveBoost, emissiveBoost);
    } else {
      if (wasFrozen) mat.freeze();
      tex.dispose();
      return null;
    }

    this.overrides.set(materialName, entry);
    return { dispose: () => this.releaseMaterial(materialName) };
  }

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
    const prev = this.overlays.get(id);
    if (prev && !prev.mesh.isDisposed()) {
      const ctx = prev.texture.getContext() as unknown as CanvasRenderingContext2D;
      draw(ctx, prev.width, prev.height);
      prev.texture.update(false);
      return { dispose: () => this.releaseOverlay(id) };
    }
    if (prev) this.releaseOverlay(id);

    const w = opts.texWidth ?? 512;
    const h = opts.texHeight ?? 256;
    const mesh = MeshBuilder.CreatePlane(`V3_OVERLAY_${id}`, { width: opts.widthM, height: opts.heightM }, this.scene);
    mesh.position.copyFrom(blenderToBabylon(opts.centerB));
    mesh.isPickable = false;
    mesh.checkCollisions = false;
    mesh.rotation.y =
      opts.facing === "+Y" ? 0 : opts.facing === "-Y" ? Math.PI : opts.facing === "+X" ? Math.PI * 0.5 : -Math.PI * 0.5;

    const tex = new DynamicTexture(`V3_OVERLAY_TEX_${id}`, { width: w, height: h }, this.scene, false);
    const ctx = tex.getContext() as unknown as CanvasRenderingContext2D;
    draw(ctx, w, h);
    tex.update(false);

    const mat = new StandardMaterial(`V3_OVERLAY_MAT_${id}`, this.scene);
    mat.diffuseTexture = tex;
    mat.emissiveTexture = tex;
    mat.emissiveColor = Color3.White();
    mat.specularColor = Color3.Black();
    mat.disableLighting = true;
    mesh.material = mat;

    this.overlays.set(id, { mesh, material: mat, texture: tex, width: w, height: h });
    return { dispose: () => this.releaseOverlay(id) };
  }

  releaseMaterial(materialName: string): void {
    const entry = this.overrides.get(materialName);
    if (!entry) return;
    this.overrides.delete(materialName);
    const { material: mat, texture, wasFrozen } = entry;
    if (this.scene.materials.includes(mat)) {
      if (mat.isFrozen) mat.unfreeze();
      if (mat instanceof PBRMaterial) {
        mat.albedoTexture = entry.albedoTexture ?? null;
        mat.emissiveTexture = entry.emissiveTexture ?? null;
        if (entry.emissiveColor) mat.emissiveColor.copyFrom(entry.emissiveColor);
        if (typeof entry.emissiveIntensity === "number") mat.emissiveIntensity = entry.emissiveIntensity;
      } else if (mat instanceof StandardMaterial) {
        mat.diffuseTexture = entry.diffuseTexture ?? null;
        mat.emissiveTexture = entry.emissiveTexture ?? null;
        if (entry.emissiveColor) mat.emissiveColor.copyFrom(entry.emissiveColor);
      }
      if (wasFrozen) mat.freeze();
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
    try {
      if (!entry.mesh.isDisposed()) entry.mesh.dispose(false, false);
      entry.material.dispose(false, false);
      entry.texture.dispose();
    } catch {
      // ignore
    }
  }

  releaseByPrefix(prefix: string): void {
    for (const key of [...this.overrides.keys()]) {
      if (key.startsWith(prefix)) this.releaseMaterial(key);
    }
    for (const key of [...this.overlays.keys()]) {
      if (key.startsWith(prefix)) this.releaseOverlay(key);
    }
  }

  releaseAll(): void {
    for (const key of [...this.overrides.keys()]) this.releaseMaterial(key);
    for (const key of [...this.overlays.keys()]) this.releaseOverlay(key);
  }
}
