import type {
  CampusModeContext,
  CampusModeLifecycle,
  FreeActivityPlugin,
  ModeUnmountReason,
  ResourceScope,
  WorldFrame,
} from "../kernel/contracts";
import type { InteriorDef } from "../systems/interiors";
import type { RoomHandle } from "../world/loadInterior";

/**
 * Group B exclusive entrypoint (src/sandbox/).
 * Hosts decoupled free-roam campus activity plugins (piano, basketball, rostrum broadcast...).
 */
export class FreeCampusMode implements CampusModeLifecycle {
  readonly id = "free" as const;
  readonly label = "自由校园";

  private readonly plugins: FreeActivityPlugin[];
  private readonly mounted = new Map<string, { plugin: FreeActivityPlugin; scope: ResourceScope }>();

  constructor(plugins: FreeActivityPlugin[] = []) {
    this.plugins = plugins;
  }

  async mount(ctx: CampusModeContext): Promise<void> {
    for (const plugin of this.plugins) {
      const subScope = ctx.scope.child(plugin.id);
      await plugin.mount({ scope: subScope, services: ctx.services });
      this.mounted.set(plugin.id, { plugin, scope: subScope });
    }
  }

  update(frame: WorldFrame): void {
    const activeZone = frame.activeInterior?.id ?? "exterior";
    for (const { plugin } of this.mounted.values()) {
      if (plugin.zones.includes(activeZone) || plugin.zones.includes("all")) {
        plugin.update(frame);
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
    for (const { plugin } of this.mounted.values()) {
      plugin.onInteriorEntered?.(def, handle);
    }
  }

  onInteriorExited(def: InteriorDef): void {
    for (const { plugin } of this.mounted.values()) {
      plugin.onInteriorExited?.(def);
    }
  }

  unmount(_reason: ModeUnmountReason): void {
    for (const { scope } of this.mounted.values()) {
      scope.dispose();
    }
    this.mounted.clear();
  }
}

export function createFreeCampusMode(): CampusModeLifecycle {
  // Phase 1 B-group plugins (piano, basketball, rostrum broadcast) register here.
  return new FreeCampusMode([]);
}
