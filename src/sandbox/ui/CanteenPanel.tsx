import type {
  CanteenActivity,
  CanteenUiState,
} from "../activities/canteen/canteenActivity";
import { CANTEEN_DISHES } from "../activities/canteen/menuData";

export function CanteenPanel({
  state,
  activity,
}: {
  state: CanteenUiState;
  activity: CanteenActivity;
}) {
  if (!state.inCanteen) return null;

  if (!state.panelOpen) {
    const subtitle = state.lastOrderTitle
      ? `最近点单：${state.lastOrderTitle} · 已尝 ${state.tastedCount}/${state.totalDishes}`
      : `已品尝 ${state.tastedCount}/${state.totalDishes} 道菜`;

    return (
      <div class="v3-canteen-chip">
        <div class="v3-chip-copy">
          <strong>一楼食堂 · 湘味窗口</strong>
          <span>{subtitle}</span>
        </div>
        <div class="v3-chip-actions">
          <button
            type="button"
            class="v3-btn is-accent"
            onClick={() => activity.openPanel()}
          >
            窗口打饭
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => {
              activity.pickRandom();
              activity.serveTray();
            }}
          >
            随机套餐
          </button>
        </div>
      </div>
    );
  }

  return (
    <div class="v3-canteen-dock">
      <div class="v3-dock-head">
        <strong>一楼食堂 · 湘味窗口</strong>
        <span class="v3-canteen-progress">
          已尝 {state.tastedCount}/{state.totalDishes}
        </span>
        <button
          type="button"
          class="v3-btn is-ghost"
          onClick={() => activity.closePanel()}
        >
          收起 Esc
        </button>
      </div>

      <div class="v3-dish-grid">
        {CANTEEN_DISHES.map((dish) => {
          const selected = state.selectedIds.includes(dish.id);
          return (
            <button
              key={dish.id}
              type="button"
              class={`v3-dish-card${selected ? " is-selected" : ""}`}
              onClick={() => activity.toggleDish(dish.id)}
            >
              <span
                class="v3-dish-swatch"
                style={{ background: dish.colorHex }}
              />
              <span class="v3-dish-info">
                <strong>{dish.name}</strong>
                <span>
                  {dish.category} · {dish.tag}
                </span>
              </span>
              <span class="v3-dish-price">¥{dish.price.toFixed(1)}</span>
            </button>
          );
        })}
      </div>

      <div class="v3-tray-bar">
        <div class="v3-tray-summary">
          <span>已选 {state.selectedIds.length} 道</span>
          <strong>¥{state.totalPrice.toFixed(1)}</strong>
        </div>
        <div class="v3-tray-actions">
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.pickRandom()}
          >
            今日盲盒
          </button>
          <button
            type="button"
            class="v3-btn is-accent"
            disabled={state.selectedIds.length === 0}
            onClick={() => activity.serveTray()}
          >
            端上餐桌开吃
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.sitAndEat()}
          >
            入座用餐
          </button>
        </div>
      </div>
    </div>
  );
}
