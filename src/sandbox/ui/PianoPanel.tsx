import type { AuditoriumPianoActivity, PianoUiState } from "../activities/piano/pianoActivity";
import { PIANO_KEY_BINDINGS, type KeyBinding } from "../activities/piano/songs";

interface PositionedBlackKey {
  readonly key: KeyBinding;
  readonly leftPct: number;
}

const WHITE_KEYS: readonly KeyBinding[] = PIANO_KEY_BINDINGS.filter((k) => !k.isBlack);
const BLACK_KEYS: readonly PositionedBlackKey[] = (() => {
  const list: PositionedBlackKey[] = [];
  let whiteCount = 0;
  for (const key of PIANO_KEY_BINDINGS) {
    if (!key.isBlack) {
      whiteCount += 1;
    } else {
      list.push({
        key,
        leftPct: (whiteCount / WHITE_KEYS.length) * 100,
      });
    }
  }
  return list;
})();

export function PianoPanel({
  state,
  activity,
}: {
  state: PianoUiState;
  activity: AuditoriumPianoActivity;
}) {
  if (!state.inAuditorium) {
    if (state.exteriorBleedActive && state.exteriorBleedDist < 55) {
      return (
        <div class="v3-bleed-pill">
          <div class="v3-bleed-waves" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <span class="v3-bleed-text">
            报告厅余韵 ·《{state.activeTrackTitle}》({Math.round(state.exteriorBleedDist)}m)
          </span>
          <button
            type="button"
            class="v3-bleed-stop"
            onClick={() => activity.stopPlayback()}
          >
            停止
          </button>
        </div>
      );
    }
    return null;
  }

  if (!state.panelOpen) {
    return (
      <div class="v3-aud-chip">
        <div class="v3-aud-chip-head">
          <span class={`v3-aud-dot${state.playing ? " is-playing" : ""}`} />
          <div>
            <div class="v3-aud-title">报告厅黑钢琴</div>
            <div class="v3-aud-sub">
              {state.playing
                ? `正在演奏《${state.activeTrackTitle}》`
                : "可自动演奏或坐上琴凳弹奏"}
            </div>
          </div>
        </div>
        <div class="v3-aud-actions">
          <button
            type="button"
            class="v3-btn is-primary"
            onClick={() =>
              state.playing ? activity.togglePlayPause() : activity.startAutoPlay()
            }
          >
            {state.playing ? "暂停演奏" : "自动演奏"}
          </button>
          <button
            type="button"
            class="v3-btn is-accent"
            onClick={() => activity.openPanel("manual")}
          >
            自己弹奏
          </button>
          <button
            type="button"
            class={`v3-btn is-ghost${state.seatedRow5 ? " is-active" : ""}`}
            onClick={() => activity.sitInRow5()}
          >
            第 5 排聆听
          </button>
        </div>
      </div>
    );
  }

  const isManual = state.mode === "manual";
  const progressPct = Math.round(Math.max(0, Math.min(1, state.progress)) * 100);

  return (
    <div class="v3-piano-dock">
      <div class="v3-piano-header">
        <div class="v3-piano-brand">
          <span class="v3-piano-badge">88 键舞台黑钢琴</span>
          <span class="v3-piano-title">{state.activeTrackTitle}</span>
          {state.lastNoteLabel ? (
            <span class="v3-piano-note-pill">{state.lastNoteLabel}</span>
          ) : null}
        </div>

        <div class="v3-piano-tabs">
          <button
            type="button"
            class={`v3-tab${!isManual ? " is-active" : ""}`}
            onClick={() => activity.switchPlayMode("auto")}
          >
            自动演奏
          </button>
          <button
            type="button"
            class={`v3-tab${isManual ? " is-active" : ""}`}
            onClick={() => activity.switchPlayMode("manual")}
          >
            自己弹奏
          </button>
        </div>

        <div class="v3-piano-actions">
          {!isManual ? (
            <button
              type="button"
              class="v3-btn is-primary"
              onClick={() => activity.togglePlayPause()}
            >
              {state.playing ? "暂停" : "播放"}
            </button>
          ) : (
            <button
              type="button"
              class={`v3-btn${state.recording ? " is-recording" : ""}`}
              onClick={() => activity.toggleRecord()}
            >
              {state.recording ? "停止并保存" : "录制琴声"}
            </button>
          )}
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.sitInRow5()}
          >
            第 5 排聆听
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.closeManual(true)}
          >
            收起 Esc
          </button>
        </div>
      </div>

      <div class="v3-piano-tracks">
        {state.tracks.map((t) => {
          const isActive = t.id === state.selectedTrackId;
          return (
            <button
              key={t.id}
              type="button"
              class={`v3-track-chip${isActive ? " is-active" : ""}${t.isRecording ? " is-recording-track" : ""}`}
              onClick={() => activity.selectTrack(t.id)}
            >
              <span>{t.title}</span>
              {t.isRecording ? (
                <span
                  class="v3-track-del"
                  role="button"
                  aria-label={`删除 ${t.title}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    activity.deleteRecording(t.id);
                  }}
                >
                  ×
                </span>
              ) : null}
            </button>
          );
        })}
      </div>

      <div class="v3-piano-progress">
        <div
          class="v3-piano-progress-fill"
          style={{ width: `${progressPct}%` }}
        />
      </div>

      <div class="v3-piano-meta">
        <div class="v3-octave-group">
          <button
            type="button"
            class="v3-octave-btn"
            onClick={() => activity.shiftOctave(-1)}
          >
            [
          </button>
          <span class="v3-octave-val">
            八度 {state.octaveShift >= 0 ? "+" : ""}
            {state.octaveShift}
          </span>
          <button
            type="button"
            class="v3-octave-btn"
            onClick={() => activity.shiftOctave(1)}
          >
            ]
          </button>
        </div>
        <div class="v3-hint-strip">
          {isManual
            ? "键盘 Z-M / Q-I 弹奏两八度 · [ ] 移调 · 支持鼠标与触屏点按"
            : "点击上方曲目即时切换 · 离开报告厅后仍有隔墙余韵"}
        </div>
      </div>

      <div class="v3-keyboard-wrap">
        <div class="v3-keyboard">
          {WHITE_KEYS.map((key) => {
            const midi = key.midi + state.octaveShift * 12;
            const active = state.activeMidis.includes(midi);
            const hint = state.nextHintMidis.includes(midi);
            return (
              <button
                key={key.code}
                type="button"
                class={`v3-key-white${active ? " is-active" : ""}${hint ? " is-hint" : ""}`}
                onPointerDown={(e) => {
                  e.preventDefault();
                  activity.pressKey(midi);
                }}
                onPointerUp={() => activity.releaseKey(midi)}
                onPointerLeave={() => activity.releaseKey(midi)}
                onPointerCancel={() => activity.releaseKey(midi)}
              >
                <span class="v3-key-jianpu">{key.jianpu}</span>
                <span class="v3-key-bind">{key.label}</span>
              </button>
            );
          })}

          {BLACK_KEYS.map(({ key, leftPct }) => {
            const midi = key.midi + state.octaveShift * 12;
            const active = state.activeMidis.includes(midi);
            const hint = state.nextHintMidis.includes(midi);
            return (
              <button
                key={key.code}
                type="button"
                class={`v3-key-black${active ? " is-active" : ""}${hint ? " is-hint" : ""}`}
                style={{ left: `${leftPct}%` }}
                onPointerDown={(e) => {
                  e.preventDefault();
                  activity.pressKey(midi);
                }}
                onPointerUp={() => activity.releaseKey(midi)}
                onPointerLeave={() => activity.releaseKey(midi)}
                onPointerCancel={() => activity.releaseKey(midi)}
              >
                <span class="v3-key-bind">{key.label}</span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
