import type {
  CampusModeContext,
  CampusModeId,
  CampusModeLifecycle,
  ModeUnmountReason,
  WorldFrame,
} from "../kernel/contracts";

/**
 * Group A exclusive entrypoint (src/modes/).
 * Dynamically loads scenario modes (starting with "再来一次就走").
 */
class OneMoreTryPlaceholderMode implements CampusModeLifecycle {
  readonly id = "scenario/one_more_try" as const;
  readonly label = "再来一次就走";

  mount(_ctx: CampusModeContext): void {
    // Group A Phase 1 implementation mounts inside src/modes/oneMoreTry/.
  }

  update(_frame: WorldFrame): void {}

  unmount(_reason: ModeUnmountReason): void {}
}

export async function createScenarioMode(id: CampusModeId): Promise<CampusModeLifecycle | null> {
  if (id === "scenario/one_more_try") {
    return new OneMoreTryPlaceholderMode();
  }
  return null;
}
