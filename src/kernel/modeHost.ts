import type { InteriorDef } from "../systems/interiors";
import type { RoomHandle } from "../world/loadInterior";
import type {
  CampusModeId,
  CampusModeLifecycle,
  CampusServices,
  Disposable,
  KeyCapture,
  ResourceScope,
  WorldFrame,
} from "./contracts";

export function createScope(id: string): ResourceScope {
  const cleanups: Array<() => void> = [];
  let disposed = false;

  const scope: ResourceScope = {
    id,
    get active() {
      return !disposed;
    },
    own<T extends Disposable>(resource: T): T {
      if (disposed) {
        try {
          resource.dispose();
        } catch {
          // ignore
        }
        return resource;
      }
      cleanups.push(() => resource.dispose());
      return resource;
    },
    defer(cleanup: () => void): void {
      if (disposed) {
        try {
          cleanup();
        } catch {
          // ignore
        }
        return;
      }
      cleanups.push(cleanup);
    },
    addWindowListener(type, listener, options) {
      if (disposed) return { dispose() {} };
      window.addEventListener(type, listener, options);
      let removed = false;
      const d: Disposable = {
        dispose() {
          if (removed) return;
          removed = true;
          window.removeEventListener(type, listener, options);
        },
      };
      cleanups.push(() => d.dispose());
      return d;
    },
    timeout(callback: () => void, delayMs: number): Disposable {
      if (disposed) return { dispose() {} };
      let cleared = false;
      const tid = window.setTimeout(() => {
        if (cleared || disposed) return;
        cleared = true;
        callback();
      }, delayMs);
      const d: Disposable = {
        dispose() {
          if (cleared) return;
          cleared = true;
          window.clearTimeout(tid);
        },
      };
      cleanups.push(() => d.dispose());
      return d;
    },
    dispose(): void {
      if (disposed) return;
      disposed = true;
      for (let i = cleanups.length - 1; i >= 0; i--) {
        try {
          cleanups[i]();
        } catch (err) {
          console.warn(`[scope:${id}] cleanup error:`, err);
        }
      }
      cleanups.length = 0;
    },
  };
  return scope;
}

/**
 * Minimal single-active-mode host.
 * Keeps A (src/modes/catalog.ts) and B (src/sandbox/index.ts) dynamically split,
 * guards async mode switches with a monotonic epoch, and guarantees clean teardown.
 */
export class ModeHost {
  private activeMode: CampusModeLifecycle | null = null;
  private activeScope: ResourceScope | null = null;
  private activeId: CampusModeId = "free";
  private pendingId: CampusModeId | null = null;
  private epoch = 0;
  private services: CampusServices | null = null;
  private keyCapture: KeyCapture | null = null;

  getActiveModeId(): CampusModeId {
    return this.activeId;
  }

  bindServices(services: CampusServices): void {
    this.services = services;
  }

  captureKeys(handler: KeyCapture): Disposable {
    this.keyCapture = handler;
    return {
      dispose: () => {
        if (this.keyCapture === handler) this.keyCapture = null;
      },
    };
  }

  getDebugExtension(): Record<string, unknown> {
    return {
      getActiveMode: () => this.activeId,
      getPendingMode: () => this.pendingId,
      listModes: (): CampusModeId[] => ["free", "scenario/one_more_try"],
      switchTo: (id: CampusModeId) => this.switchTo(id),
      getDiagnostics: () => ({
        activeModeId: this.activeId,
        pendingModeId: this.pendingId,
        epoch: this.epoch,
        activeScreenOverrides: this.services?.screenBus.activeCount() ?? 0,
        keyCapture: this.keyCapture?.id ?? null,
      }),
    };
  }

  async switchTo(id: CampusModeId): Promise<boolean> {
    if (!this.services) return false;
    if (this.activeMode && this.activeId === id && this.pendingId === null) return true;

    const myEpoch = ++this.epoch;
    this.pendingId = id;
    const nextScope = createScope(`mode:${id}#${myEpoch}`);

    try {
      const nextMode = await loadMode(id);
      if (!nextMode || myEpoch !== this.epoch) {
        nextScope.dispose();
        if (myEpoch === this.epoch) this.pendingId = null;
        return false;
      }

      const prevMode = this.activeMode;
      const prevScope = this.activeScope;
      this.activeMode = null;
      this.activeScope = null;
      this.keyCapture = null;

      if (prevMode) {
        try {
          await prevMode.unmount();
        } catch (err) {
          console.warn("[ModeHost] unmount failed:", err);
        }
      }
      prevScope?.dispose();
      this.services.screenBus.releaseAll();

      if (myEpoch !== this.epoch) {
        nextScope.dispose();
        return false;
      }

      await nextMode.mount(nextScope, this.services);
      if (myEpoch !== this.epoch) {
        try {
          await nextMode.unmount();
        } catch {
          // ignore
        }
        nextScope.dispose();
        return false;
      }

      this.activeMode = nextMode;
      this.activeScope = nextScope;
      this.activeId = id;
      this.pendingId = null;
      return true;
    } catch (err) {
      nextScope.dispose();
      if (myEpoch === this.epoch) this.pendingId = null;
      console.warn("[ModeHost] switch failed:", err);
      return false;
    }
  }

  update(frame: WorldFrame): void {
    this.activeMode?.update(frame);
  }

  getPromptText(frame: WorldFrame): string | null {
    return this.activeMode?.getPromptText?.(frame) ?? null;
  }

  handleKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (this.keyCapture) {
      if (event.code === "Escape") {
        this.keyCapture.onEscape?.();
        return true;
      }
      if (this.keyCapture.onKeyDown(event)) return true;
    }
    return this.activeMode?.onKeyDown?.(event, frame) ?? false;
  }

  handleKeyUp(event: KeyboardEvent): boolean {
    return this.keyCapture?.onKeyUp?.(event) ?? false;
  }

  notifyInteriorEntered(def: InteriorDef, handle: RoomHandle): void {
    this.activeMode?.onInteriorEntered?.(def, handle);
  }

  notifyInteriorExited(def: InteriorDef): void {
    this.services?.screenBus.releaseByPrefix("mat_int_");
    this.services?.screenBus.releaseByPrefix(`${def.id}_`);
    this.activeMode?.onInteriorExited?.(def);
  }
}

async function loadMode(id: CampusModeId): Promise<CampusModeLifecycle | null> {
  if (id === "free") {
    const mod = await import("../sandbox/index");
    return mod.createFreeCampusMode();
  }
  const mod = await import("../modes/catalog");
  return mod.createScenarioMode(id);
}
