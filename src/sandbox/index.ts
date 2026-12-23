import { h, render } from "preact";
import type {
  CampusModeLifecycle,
  CampusServices,
  FreeActivityPlugin,
  ResourceScope,
  WorldFrame,
} from "../kernel/contracts";
import { createScope } from "../kernel/modeHost";
import type { InteriorDef } from "../systems/interiors";
import type { RoomHandle } from "../world/loadInterior";
import { BasketballActivity } from "./activities/basketball/basketballActivity";
import { BroadcastActivity } from "./activities/broadcast/broadcastActivity";
import { CampusLifeActivity } from "./activities/campusLife/campusLifeActivity";
import { CanteenActivity } from "./activities/canteen/canteenActivity";
import { ClassroomActivity } from "./activities/classroom/classroomActivity";
import { PhotoActivity } from "./activities/photo/photoActivity";
import { AuditoriumPianoActivity } from "./activities/piano/pianoActivity";
import { WindowVistaActivity } from "./activities/windows/windowVistaActivity";
import { SandboxRoot } from "./ui/SandboxRoot";
import "./ui/sandbox.css";

/**
 * Group B exclusive entrypoint (src/sandbox/).
 * Hosts decoupled free-roam campus activity plugins (piano, basketball, rostrum broadcast,
 * postcard camera, classroom smartboard, canteen window, pond/deer/bike slow life)
 * and mounts the isolated Preact V3 UI root (#v3-ui-root) without touching V2 core runtime.
 */
export class FreeCampusMode implements CampusModeLifecycle {
  readonly id = "free" as const;
  readonly label = "自由校园";

  private readonly piano = new AuditoriumPianoActivity();
  private readonly basketball = new BasketballActivity();
  private readonly broadcast = new BroadcastActivity();
  private readonly photo = new PhotoActivity();
  private readonly classroom = new ClassroomActivity();
  private readonly canteen = new CanteenActivity();
  private readonly campusLife = new CampusLifeActivity();
  private readonly windows = new WindowVistaActivity(() => this.classroom.getUiState().rainOn);
  private readonly plugins: FreeActivityPlugin[];
  private readonly mounted = new Map<string, { plugin: FreeActivityPlugin; scope: ResourceScope }>();
  private readonly hudCtxListeners = new Set<() => void>();
  private introVisible = true;
  private hasInteractPrompt = false;
  private activeInteriorDef: InteriorDef | null = null;
  private services: CampusServices | null = null;

  constructor(extraPlugins: FreeActivityPlugin[] = []) {
    this.plugins = [
      this.piano,
      this.basketball,
      this.broadcast,
      this.photo,
      this.classroom,
      this.canteen,
      this.campusLife,
      this.windows,
      ...extraPlugins,
    ];
  }

  async mount(scope: ResourceScope, services: CampusServices): Promise<void> {
    this.services = services;
    for (const plugin of this.plugins) {
      const sub = createScope(plugin.id);
      await plugin.mount(sub, services);
      this.mounted.set(plugin.id, { plugin, scope: sub });
    }

    const mountContainer = document.createElement("div");
    mountContainer.className = "v3-sandbox-host";
    services.uiRoot.appendChild(mountContainer);

    const getHudContext = () => ({
      introVisible: this.introVisible,
      hasInteractPrompt: this.hasInteractPrompt,
    });
    const subscribeHudContext = (fn: () => void) => {
      this.hudCtxListeners.add(fn);
      return () => {
        this.hudCtxListeners.delete(fn);
      };
    };

    render(
      h(SandboxRoot, {
        services,
        piano: this.piano,
        basketball: this.basketball,
        broadcast: this.broadcast,
        photo: this.photo,
        classroom: this.classroom,
        canteen: this.canteen,
        campusLife: this.campusLife,
        getHudContext,
        subscribeHudContext,
      }),
      mountContainer,
    );

    scope.defer(() => {
      render(null, mountContainer);
      mountContainer.remove();
      this.hudCtxListeners.clear();
      this.services = null;
    });
  }

  update(frame: WorldFrame): void {
    const activeZone = frame.activeInterior?.id ?? "exterior";
    for (const { plugin } of this.mounted.values()) {
      if (plugin.zones.includes(activeZone) || plugin.zones.includes("all")) {
        plugin.update(frame);
      }
    }

    const nextHasPrompt = Boolean(
      this.getPromptText(frame) ||
        this.services?.interiors.getActive() ||
        this.services?.interiors.getNearby(),
    );
    if (frame.introVisible !== this.introVisible || nextHasPrompt !== this.hasInteractPrompt) {
      this.introVisible = frame.introVisible;
      this.hasInteractPrompt = nextHasPrompt;
      for (const fn of this.hudCtxListeners) {
        try {
          fn();
        } catch {
          // ignore
        }
      }
    }
  }

  getPromptText(frame: WorldFrame): string | null {
    const activeZone = frame.activeInterior?.id ?? "exterior";
    for (const { plugin } of this.mounted.values()) {
      if (!plugin.zones.includes(activeZone) && !plugin.zones.includes("all")) continue;
      const prompt = plugin.getPromptText?.(frame);
      if (prompt) return prompt;
    }
    return null;
  }

  onKeyDown(event: KeyboardEvent, frame: WorldFrame): boolean {
    const activeZone = frame.activeInterior?.id ?? "exterior";
    for (const { plugin } of this.mounted.values()) {
      if (!plugin.zones.includes(activeZone) && !plugin.zones.includes("all")) continue;
      if (plugin.onKeyDown?.(event, frame)) return true;
    }
    return false;
  }

  onInteriorEntered(def: InteriorDef, handle: RoomHandle): void {
    // On direct A -> B interior switches, ensure room A plugins tear down panels, overrides, and audio first.
    if (this.activeInteriorDef && this.activeInteriorDef.id !== def.id) {
      const prev = this.activeInteriorDef;
      this.activeInteriorDef = null;
      for (const { plugin } of this.mounted.values()) {
        plugin.onInteriorExited?.(prev);
      }
    }
    this.activeInteriorDef = def;
    for (const { plugin } of this.mounted.values()) {
      plugin.onInteriorEntered?.(def, handle);
    }
  }

  onInteriorExited(def: InteriorDef): void {
    this.activeInteriorDef = null;
    for (const { plugin } of this.mounted.values()) {
      plugin.onInteriorExited?.(def);
    }
  }

  unmount(): void {
    for (const { scope } of this.mounted.values()) {
      scope.dispose();
    }
    this.mounted.clear();
  }
}

export function createFreeCampusMode(): CampusModeLifecycle {
  return new FreeCampusMode();
}
