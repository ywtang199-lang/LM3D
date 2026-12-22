import type { InteriorDef } from "../systems/interiors";
import type { RoomHandle } from "../world/loadInterior";
import type {
  CampusModeId,
  CampusModeLifecycle,
  CampusServices,
  Disposable,
  KeyContextHandler,
  ModeHostPort,
  ModeSwitchResult,
  ResourceScope,
  WorldFrame,
} from "./contracts";

export class ResourceScopeImpl implements ResourceScope {
  private readonly controller = new AbortController();
  private readonly cleanups: Array<() => void> = [];
  private readonly children = new Set<ResourceScopeImpl>();
  private disposed = false;

  constructor(public readonly id: string) {}

  get signal(): AbortSignal {
    return this.controller.signal;
  }

  get active(): boolean {
    return !this.disposed;
  }

  child(name: string): ResourceScope {
    const sub = new ResourceScopeImpl(`${this.id}/${name}`);
    if (this.disposed) {
      sub.dispose();
      return sub;
    }
    this.children.add(sub);
    return sub;
  }

  own<T extends Disposable>(resource: T): T {
    if (this.disposed) {
      try {
        resource.dispose();
      } catch {
        // ignore
      }
      return resource;
    }
    this.cleanups.push(() => resource.dispose());
    return resource;
  }

  defer(cleanup: () => void): void {
    if (this.disposed) {
      try {
        cleanup();
      } catch {
        // ignore
      }
      return;
    }
    this.cleanups.push(cleanup);
  }

  addWindowListener<K extends keyof WindowEventMap>(
    type: K,
    listener: (ev: WindowEventMap[K]) => void,
    options?: boolean | AddEventListenerOptions,
  ): Disposable {
    if (this.disposed) return { dispose() {} };
    window.addEventListener(type, listener, options);
    let removed = false;
    const handle: Disposable = {
      dispose: () => {
        if (removed) return;
        removed = true;
        window.removeEventListener(type, listener, options);
      },
    };
    this.cleanups.push(() => handle.dispose());
    return handle;
  }

  timeout(callback: () => void, delayMs: number): Disposable {
    if (this.disposed) return { dispose() {} };
    let cleared = false;
    const tid = window.setTimeout(() => {
      if (cleared || this.disposed) return;
      cleared = true;
      callback();
    }, delayMs);
    const handle: Disposable = {
      dispose: () => {
        if (cleared) return;
        cleared = true;
        window.clearTimeout(tid);
      },
    };
    this.cleanups.push(() => handle.dispose());
    return handle;
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    try {
      this.controller.abort();
    } catch {
      // ignore
    }
    for (const child of [...this.children]) {
      this.children.delete(child);
      child.dispose();
    }
    for (let i = this.cleanups.length - 1; i >= 0; i--) {
      try {
        this.cleanups[i]();
      } catch (err) {
        console.warn(
          `[ResourceScope:${this.id}] cleanup error:`,
          err instanceof Error ? err.message : String(err),
        );
      }
    }
    this.cleanups.length = 0;
  }
}

export type ModeLoader = (id: CampusModeId) => Promise<CampusModeLifecycle | null>;

/**
 * Slim single-active-mode runtime host.
 * Dynamically loads Group B (src/sandbox/index.ts) and Group A (src/modes/catalog.ts)
 * so neither group ever edits main.ts and mode switches are atomic & leak-free.
 */
export class ModeHost implements ModeHostPort {
  private activeMode: CampusModeLifecycle | null = null;
  private activeScope: ResourceScopeImpl | null = null;
  private _activeModeId: CampusModeId = "free";
  private _pendingModeId: CampusModeId | null = null;
  private epoch = 0;
  private services: CampusServices | null = null;
  private readonly keyStack: KeyContextHandler[] = [];
  private readonly debugExtensions: Record<string, Record<string, unknown>> = {};
  private readonly knownModes: CampusModeId[] = ["free", "scenario/one_more_try"];

  constructor(private readonly loader: ModeLoader = defaultModeLoader) {}

  get activeModeId(): CampusModeId {
    return this._activeModeId;
  }

  get pendingModeId(): CampusModeId | null {
    return this._pendingModeId;
  }

  getDebugExtensions(): Record<string, Record<string, unknown>> {
    return this.debugExtensions;
  }

  bindServices(services: CampusServices): void {
    this.services = services;
    this.registerDebugExtension("runtime", {
      getActiveMode: () => this._activeModeId,
      getPendingMode: () => this._pendingModeId,
      listModes: () => this.listModeIds(),
      switchTo: (id: CampusModeId) => this.switchTo(id),
      getDiagnostics: () => this.getDiagnostics(),
    });
  }

  listModeIds(): readonly CampusModeId[] {
    return [...this.knownModes];
  }

  pushKeyContext(handler: KeyContextHandler): Disposable {
    this.keyStack.push(handler);
    let removed = false;
    return {
      dispose: () => {
        if (removed) return;
        removed = true;
        const idx = this.keyStack.lastIndexOf(handler);
        if (idx >= 0) this.keyStack.splice(idx, 1);
      },
    };
  }

  registerDebugExtension(namespace: string, handlers: Record<string, unknown>): Disposable {
    this.debugExtensions[namespace] = handlers;
    return {
      dispose: () => {
        if (this.debugExtensions[namespace] === handlers) {
          delete this.debugExtensions[namespace];
        }
      },
    };
  }

  getDiagnostics() {
    return {
      activeModeId: this._activeModeId,
      pendingModeId: this._pendingModeId,
      epoch: this.epoch,
      activeScreenOverrides: this.services?.screenBus.activeCount() ?? 0,
      activeBallBodies: this.services?.ballPhysics.count() ?? 0,
      keyContextStack: this.keyStack.map((k) => k.id),
    };
  }

  async switchTo(id: CampusModeId): Promise<ModeSwitchResult> {
    if (!this.services) {
      return { status: "failed", modeId: id, epoch: this.epoch, error: "services not bound" };
    }
    if (this.activeMode && this._activeModeId === id && this._pendingModeId === null) {
      return { status: "unchanged", modeId: id, epoch: this.epoch };
    }

    const myEpoch = ++this.epoch;
    this._pendingModeId = id;
    const candidateScope = new ResourceScopeImpl(`mode:${id}#${myEpoch}`);

    try {
      const nextMode = await this.loader(id);
      if (myEpoch !== this.epoch) {
        candidateScope.dispose();
        return { status: "superseded", modeId: id, epoch: myEpoch };
      }
      if (!nextMode) {
        candidateScope.dispose();
        this._pendingModeId = null;
        return { status: "failed", modeId: id, epoch: myEpoch, error: `Unknown mode: ${id}` };
      }

      // Tear down previous mode cleanly before mounting the new mode into the shared scene
      const prevMode = this.activeMode;
      const prevScope = this.activeScope;
      this.activeMode = null;
      this.activeScope = null;
      this.keyStack.length = 0;

      if (prevMode) {
        try {
          await prevMode.unmount("switch");
        } catch (err) {
          console.warn("[ModeHost] previous mode unmount failed:", err);
        }
      }
      prevScope?.dispose();
      this.services.screenBus.releaseAll();

      if (myEpoch !== this.epoch) {
        candidateScope.dispose();
        return { status: "superseded", modeId: id, epoch: myEpoch };
      }

      await nextMode.mount({
        modeId: id,
        epoch: myEpoch,
        scope: candidateScope,
        services: this.services,
      });

      if (myEpoch !== this.epoch) {
        try {
          await nextMode.unmount("superseded");
        } catch {
          // ignore
        }
        candidateScope.dispose();
        return { status: "superseded", modeId: id, epoch: myEpoch };
      }

      this.activeMode = nextMode;
      this.activeScope = candidateScope;
      this._activeModeId = id;
      this._pendingModeId = null;
      return { status: "committed", modeId: id, epoch: myEpoch };
    } catch (err) {
      candidateScope.dispose();
      if (myEpoch === this.epoch) this._pendingModeId = null;
      const message = err instanceof Error ? err.message : String(err);
      return { status: "failed", modeId: id, epoch: myEpoch, error: message };
    }
  }

  update(frame: WorldFrame): void {
    this.activeMode?.update(frame);
  }

  getPromptText(frame: WorldFrame): string | null {
    return this.activeMode?.getPromptText?.(frame) ?? null;
  }

  handleKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    if (this.keyStack.length > 0) {
      const top = this.keyStack[this.keyStack.length - 1];
      if (event.code === "Escape") {
        top.onEscape?.();
        return true;
      }
      if (top.onKeyDown(event)) return true;
    }
    return this.activeMode?.onKeyDown?.(event, frame) ?? false;
  }

  handleKeyUp(event: KeyboardEvent): boolean {
    if (this.keyStack.length > 0) {
      const top = this.keyStack[this.keyStack.length - 1];
      if (top.onKeyUp?.(event)) return true;
    }
    return false;
  }

  notifyInteriorEntered(def: InteriorDef, handle: RoomHandle): void {
    this.activeMode?.onInteriorEntered?.(def, handle);
  }

  notifyInteriorExited(def: InteriorDef): void {
    this.services?.screenBus.releaseByPrefix(`mat_int_`);
    this.services?.screenBus.releaseByPrefix(`${def.id}_`);
    this.activeMode?.onInteriorExited?.(def);
  }
}

async function defaultModeLoader(id: CampusModeId): Promise<CampusModeLifecycle | null> {
  if (id === "free") {
    const mod = await import("../sandbox/index");
    return mod.createFreeCampusMode();
  }
  const mod = await import("../modes/catalog");
  return mod.createScenarioMode(id);
}
