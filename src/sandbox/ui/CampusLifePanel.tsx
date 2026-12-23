import type {
  CampusLifeActivity,
  CampusLifeUiState,
} from "../activities/campusLife/campusLifeActivity";

export function CampusLifePanel({
  state,
  activity,
}: {
  state: CampusLifeUiState;
  activity: CampusLifeActivity;
}) {
  if (state.ridingBike) {
    return (
      <div class="v3-bike-hud">
        <span class="v3-bike-title">🚲 校园骑行</span>
        <span class="v3-bike-speed">{Math.round(state.bikeSpeedKmh)} km/h</span>
        <button
          type="button"
          class="v3-btn is-accent"
          onClick={() => activity.ringBell()}
        >
          按铃 (G)
        </button>
        <button
          type="button"
          class="v3-btn is-ghost"
          onClick={() => activity.toggleBike()}
        >
          下车 (E)
        </button>
      </div>
    );
  }

  if (!state.nearSpot) return null;

  if (state.nearSpot === "koi") {
    return (
      <div class="v3-life-chip">
        <div class="v3-chip-copy">
          <strong>晨池锦鲤</strong>
          <span>已投喂 {state.koiFeeds} 次</span>
        </div>
        <button
          type="button"
          class="v3-btn is-accent"
          onClick={() => activity.feedKoi()}
        >
          撒一把鱼食 (E)
        </button>
      </div>
    );
  }

  if (state.nearSpot === "deer") {
    return (
      <div class="v3-life-chip">
        <div class="v3-chip-copy">
          <strong>鹿苑梅花鹿</strong>
          <span>{state.lastFortune || "树深时见鹿，溪午不闻钟"}</span>
        </div>
        <button
          type="button"
          class="v3-btn is-accent"
          onClick={() => activity.feedDeer()}
        >
          投喂鹿饼 (E)
        </button>
      </div>
    );
  }

  return (
    <div class="v3-life-chip">
      <div class="v3-chip-copy">
        <strong>校园单车棚</strong>
        <span>沿红砖林荫道自由骑行</span>
      </div>
      <button
        type="button"
        class="v3-btn is-accent"
        onClick={() => activity.toggleBike()}
      >
        推车上路 (E)
      </button>
    </div>
  );
}
