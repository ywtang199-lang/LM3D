import type {
  BasketballActivity,
  BasketballUiState,
} from "../activities/basketball/basketballActivity";

export function BasketballPanel({
  state,
  activity,
}: {
  state: BasketballUiState;
  activity: BasketballActivity;
}) {
  if (!state.active) return null;

  const chargePct = Math.round(Math.max(0, Math.min(1, state.charge01)) * 100);

  return (
    <div class="v3-bball-hud">
      <div class="v3-bball-head">
        <span class="v3-bball-title">
          {state.isGym ? "体育馆投篮" : "室外球场投篮"}
        </span>
        <span class="v3-bball-court">{state.courtLabel}</span>
      </div>

      <div class="v3-bball-stats">
        <span class="v3-bball-stat">{`得分 ${state.score}`}</span>
        <span class="v3-bball-stat">{`连中 ${state.streak}`}</span>
        <span class="v3-bball-stat">{`距筐 ${state.distanceToHoopM.toFixed(1)}m`}</span>
      </div>

      {state.lastShotActive && state.lastShotLabel ? (
        <div class="v3-bball-flash">{state.lastShotLabel}</div>
      ) : null}

      {state.holdingBall || state.charging ? (
        <div class="v3-charge-wrap">
          <div class="v3-charge-track">
            <div class="v3-charge-sweet" />
            <div class="v3-charge-fill" style={{ width: `${chargePct}%` }} />
            <div class="v3-charge-marker" style={{ left: `${chargePct}%` }} />
          </div>
          <div class="v3-charge-label">
            {state.canDunk
              ? "篮下暴扣区 · 点按 G 或按钮直接扣篮！"
              : state.charging
                ? "松开出手 · 对准绿色甜区空心入网"
                : "按住 G 键或下方按钮蓄力投篮"}
          </div>
        </div>
      ) : null}

      <div class="v3-bball-actions">
        {state.holdingBall ? (
          <button
            type="button"
            class={`v3-btn is-primary${state.charging ? " is-charging" : ""}`}
            onPointerDown={(e) => {
              e.preventDefault();
              activity.beginCharge();
            }}
            onPointerUp={() => activity.releaseShot()}
            onPointerCancel={() => activity.releaseShot()}
          >
            {state.canDunk
              ? "一键暴扣 (G)"
              : state.charging
                ? "松开出手!"
                : "按住投篮 (G)"}
          </button>
        ) : null}
        <button
          type="button"
          class="v3-btn is-ghost"
          onClick={() => activity.pickupOrReset()}
        >
          {state.holdingBall ? "重摆球 (B)" : "捡球 (B)"}
        </button>
      </div>
    </div>
  );
}
