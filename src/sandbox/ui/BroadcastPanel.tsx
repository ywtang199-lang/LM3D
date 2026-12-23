import { useEffect, useState } from "preact/hooks";
import type {
  BroadcastActivity,
  BroadcastUiState,
} from "../activities/broadcast/broadcastActivity";
import { BROADCAST_PRESET_MESSAGES } from "../activities/broadcast/chimes";

export function BroadcastPanel({
  state,
  activity,
}: {
  state: BroadcastUiState;
  activity: BroadcastActivity;
}) {
  const [draft, setDraft] = useState(state.marqueeText);

  useEffect(() => {
    setDraft(state.marqueeText);
  }, [state.marqueeText]);

  const submitMarquee = () => {
    const trimmed = draft.trim();
    if (!trimmed) return;
    activity.setMarqueeText(trimmed);
  };

  if (!state.panelOpen) {
    if (!state.playing) return null;
    return (
      <div class="v3-broadcast-pill">
        <span class="v3-broadcast-pill-dot" aria-hidden="true" />
        <span class="v3-broadcast-pill-text">
          {state.inInterior ? "室内广播余声" : "校园广播"} ·《{state.activeTrackTitle}》
          {state.inInterior ? "" : ` (${Math.round(state.distanceToPaM)}m)`}
        </span>
        <button
          type="button"
          class="v3-broadcast-pill-btn"
          onClick={() => activity.stopBroadcast()}
        >
          停止
        </button>
      </div>
    );
  }

  const voices = state.tracks.filter((t) => t.kind === "voice");
  const chimes = state.tracks.filter((t) => t.kind === "chime");
  const musicTracks = state.tracks.filter((t) => t.kind === "song" || t.kind === "recording");

  return (
    <div class="v3-broadcast-dock">
      <div class="v3-broadcast-header">
        <span class={`v3-onair-badge${state.playing ? " is-live" : ""}`}>
          {state.playing ? "● ON AIR 播送中" : "校园广播站"}
        </span>
        <span class="v3-broadcast-title">海鸥翼主席台点歌台</span>
        <div class="v3-broadcast-actions">
          <button
            type="button"
            class="v3-btn is-primary"
            onClick={() =>
              state.playing ? activity.stopBroadcast() : activity.togglePlayPause()
            }
          >
            {state.playing ? "停止广播" : "开始播送"}
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.closePanel()}
          >
            收起 Esc
          </button>
        </div>
      </div>

      {voices.length > 0 ? (
        <>
          <div class="v3-broadcast-section-label">校园之声 · 真人语音广播</div>
          <div class="v3-broadcast-chimes">
            {voices.map((t) => (
              <button
                key={t.id}
                type="button"
                class={`v3-chime-btn${state.selectedTrackId === t.id ? " is-active" : ""}`}
                onClick={() => activity.playTrack(t.id)}
              >
                <span>{t.title}</span>
              </button>
            ))}
          </div>
        </>
      ) : null}

      <div class="v3-broadcast-section-label">校园钟声与铃声</div>
      <div class="v3-broadcast-chimes">
        {chimes.map((t) => (
          <button
            key={t.id}
            type="button"
            class={`v3-chime-btn${state.selectedTrackId === t.id ? " is-active" : ""}`}
            onClick={() => activity.playTrack(t.id)}
          >
            <span>{t.title}</span>
          </button>
        ))}
      </div>

      <div class="v3-broadcast-section-label">点播曲目与自录琴声</div>
      <div class="v3-broadcast-tracks">
        {musicTracks.map((t) => (
          <button
            key={t.id}
            type="button"
            class={`v3-btrack-chip${state.selectedTrackId === t.id ? " is-active" : ""}`}
            onClick={() => activity.playTrack(t.id)}
          >
            {t.title}
          </button>
        ))}
      </div>

      <div class="v3-broadcast-section-label">主席台巨幅 LED 滚动标语</div>
      <div class="v3-broadcast-marquee-row">
        <input
          class="v3-marquee-input"
          type="text"
          maxLength={64}
          value={draft}
          onInput={(e) => setDraft((e.currentTarget as HTMLInputElement).value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              submitMarquee();
            }
          }}
        />
        <button
          type="button"
          class="v3-btn is-accent"
          onClick={submitMarquee}
        >
          更新 LED
        </button>
      </div>
      <div class="v3-broadcast-tracks">
        {BROADCAST_PRESET_MESSAGES.map((m) => (
          <button
            key={m.id}
            type="button"
            class={`v3-btrack-chip${state.marqueeText === m.text ? " is-active" : ""}`}
            onClick={() => {
              setDraft(m.text);
              activity.setMarqueeText(m.text);
            }}
          >
            {m.label}
          </button>
        ))}
      </div>
    </div>
  );
}
