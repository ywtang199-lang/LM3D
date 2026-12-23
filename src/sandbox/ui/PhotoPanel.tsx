import type {
  PhotoActivity,
  PhotoFilterId,
  PhotoUiState,
} from "../activities/photo/photoActivity";

const FILTER_OPTIONS: readonly { readonly id: PhotoFilterId; readonly label: string }[] = [
  { id: "natural", label: "原片晴空" },
  { id: "warm_film", label: "暖秋胶片" },
  { id: "sunset_cinema", label: "暮色电影" },
  { id: "vintage_card", label: "复古明信片" },
];

export function PhotoPanel({
  state,
  activity,
  hiddenFab,
}: {
  state: PhotoUiState;
  activity: PhotoActivity;
  hiddenFab: boolean;
}) {
  if (!state.viewfinderOpen && !state.previewCard && !state.albumOpen) {
    if (hiddenFab) return null;
    return (
      <>
        {state.flashActive && <div class="v3-photo-flash" />}
        <button
          type="button"
          class="v3-photo-fab"
          onClick={() => activity.openViewfinder()}
          title="校园明信片相机 (P)"
        >
          📷
        </button>
      </>
    );
  }

  return (
    <>
      {state.flashActive && <div class="v3-photo-flash" />}

      {state.viewfinderOpen && (
        <div class="v3-photo-viewfinder">
          <div class="v3-photo-grid" />
          <div class="v3-photo-corners" />
          <div class="v3-photo-bar">
            <div class="v3-photo-filters">
              {FILTER_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  class={`v3-filter-chip${state.filter === opt.id ? " is-active" : ""}`}
                  onClick={() => activity.setFilter(opt.id)}
                >
                  {opt.label}
                </button>
              ))}
            </div>
            <button
              type="button"
              class="v3-photo-shutter"
              onClick={() => activity.capture()}
              title="拍摄明信片"
              aria-label="拍摄明信片"
            />
            <div class="v3-photo-actions">
              <button
                type="button"
                class="v3-btn is-ghost"
                onClick={() => activity.toggleAlbum()}
              >
                相册 ({state.album.length})
              </button>
              <button
                type="button"
                class="v3-btn is-ghost"
                onClick={() => activity.closeViewfinder()}
              >
                退出 Esc
              </button>
            </div>
          </div>
        </div>
      )}

      {(state.previewCard || state.albumOpen) && (
        <div class="v3-photo-modal">
          {state.previewCard ? (
            <div class="v3-photo-preview">
              <div class="v3-photo-modal-head">
                <div>
                  <strong>{state.previewCard.zone || "校园明信片"}</strong>
                  <span class="v3-photo-meta">
                    {" · "}
                    {state.previewCard.filterLabel}
                    {" · "}
                    {state.previewCard.takenAt}
                  </span>
                </div>
                <button
                  type="button"
                  class="v3-btn is-ghost"
                  onClick={() => activity.closePreview()}
                >
                  关闭
                </button>
              </div>
              <img
                class="v3-photo-img"
                src={state.previewCard.dataUrl}
                alt="校园明信片"
              />
              <div class="v3-photo-modal-actions">
                <button
                  type="button"
                  class="v3-btn is-accent"
                  onClick={() => {
                    if (state.previewCard) {
                      activity.downloadCard(state.previewCard);
                    }
                  }}
                >
                  下载明信片
                </button>
                <button
                  type="button"
                  class="v3-btn is-ghost"
                  onClick={() => activity.openViewfinder()}
                >
                  继续拍摄
                </button>
                <button
                  type="button"
                  class="v3-btn is-ghost"
                  onClick={() => activity.closePreview()}
                >
                  关闭
                </button>
              </div>
            </div>
          ) : (
            <div class="v3-photo-modal-head">
              <strong>校园相册 ({state.album.length})</strong>
              <button
                type="button"
                class="v3-btn is-ghost"
                onClick={() => activity.toggleAlbum()}
              >
                关闭
              </button>
            </div>
          )}

          <div class="v3-photo-album">
            {state.album.length === 0 ? (
              <div class="v3-photo-empty">还没有明信片，按 P 或点快门留下一张吧。</div>
            ) : (
              state.album.map((card) => (
                <div
                  key={card.id}
                  class={`v3-photo-thumb${state.previewCard?.id === card.id ? " is-active" : ""}`}
                  onClick={() => activity.openPreview(card)}
                >
                  <img src={card.dataUrl} alt={card.zone || "明信片缩略图"} />
                  <button
                    type="button"
                    class="v3-photo-thumb-del"
                    title="删除"
                    onClick={(e) => {
                      e.stopPropagation();
                      activity.deleteCard(card.id);
                    }}
                  >
                    ×
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </>
  );
}
