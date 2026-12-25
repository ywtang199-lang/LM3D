import { useEffect, useRef, useState } from "preact/hooks";
import type {
  ClassroomActivity,
  ClassroomUiState,
} from "../activities/classroom/classroomActivity";

const CHALK_COLORS: readonly { readonly hex: string; readonly label: string }[] = [
  { hex: "#f5f4ec", label: "粉笔白" },
  { hex: "#f5d26b", label: "暖黄" },
  { hex: "#f09ea7", label: "粉红" },
  { hex: "#8ed6fb", label: "天蓝" },
];

export function ClassroomPanel({
  state,
  activity,
}: {
  state: ClassroomUiState;
  activity: ClassroomActivity;
}) {
  const [chalkColor, setChalkColor] = useState<string>(CHALK_COLORS[0].hex);
  const [noteDraft, setNoteDraft] = useState<string>(state.blackboardNote);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef<boolean>(false);
  const pointsRef = useRef<Array<[number, number]>>([]);

  useEffect(() => {
    setNoteDraft(state.blackboardNote);
  }, [state.blackboardNote]);

  useEffect(() => {
    if (state.strokeCount === 0 && canvasRef.current) {
      const ctx = canvasRef.current.getContext("2d");
      if (ctx) {
        ctx.clearRect(0, 0, canvasRef.current.width, canvasRef.current.height);
      }
    }
  }, [state.strokeCount]);

  if (!state.inClassroom) return null;

  if (!state.panelOpen) {
    const subtitle = state.pomoRunning
      ? `专注中 · ${state.pomoLabel}`
      : state.nearPodium
        ? "靠近讲台 · 可在黑板留言涂鸦"
        : "黑板留言 · 番茄钟自习";

    return (
      <div class="v3-class-chip">
        <div class="v3-chip-copy">
          <strong>麓问楼 2F 教室</strong>
          <span>{subtitle}</span>
        </div>
        <div class="v3-chip-actions">
          <button
            type="button"
            class="v3-btn is-accent"
            onClick={() => activity.openPanel()}
          >
            黑板与自习
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.sitAtWindowDesk()}
          >
            窗边自习
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.toggleRain()}
          >
            {state.rainOn ? "关闭雨声" : "窗外细雨"}
          </button>
        </div>
      </div>
    );
  }

  const getNormalizedPoint = (
    e: PointerEvent
  ): [number, number] | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const x = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    const y = Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height));
    return [x, y];
  };

  const handlePointerDown = (e: PointerEvent) => {
    const pt = getNormalizedPoint(e);
    const canvas = canvasRef.current;
    if (!pt || !canvas) return;
    drawingRef.current = true;
    pointsRef.current = [pt];
    canvas.setPointerCapture(e.pointerId);
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.fillStyle = chalkColor;
      ctx.beginPath();
      ctx.arc(pt[0] * canvas.width, pt[1] * canvas.height, 2, 0, Math.PI * 2);
      ctx.fill();
    }
  };

  const handlePointerMove = (e: PointerEvent) => {
    if (!drawingRef.current) return;
    const pt = getNormalizedPoint(e);
    const canvas = canvasRef.current;
    if (!pt || !canvas) return;
    const pts = pointsRef.current;
    const prev = pts[pts.length - 1];
    pts.push(pt);
    const ctx = canvas.getContext("2d");
    if (ctx && prev) {
      ctx.strokeStyle = chalkColor;
      ctx.lineWidth = 3.2;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(prev[0] * canvas.width, prev[1] * canvas.height);
      ctx.lineTo(pt[0] * canvas.width, pt[1] * canvas.height);
      ctx.stroke();
    }
  };

  const finishStroke = (e: PointerEvent) => {
    if (!drawingRef.current) return;
    drawingRef.current = false;
    const canvas = canvasRef.current;
    if (canvas && canvas.hasPointerCapture(e.pointerId)) {
      canvas.releasePointerCapture(e.pointerId);
    }
    const pts = pointsRef.current;
    pointsRef.current = [];
    if (pts.length >= 2) {
      activity.addStroke(chalkColor, pts);
    }
  };

  const handleClear = () => {
    const canvas = canvasRef.current;
    if (canvas) {
      const ctx = canvas.getContext("2d");
      if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
    activity.clearStrokes();
  };

  return (
    <div class="v3-class-dock">
      <div class="v3-dock-head">
        <strong>麓问楼 2F 教室 · 黑板与自习</strong>
        <button
          type="button"
          class="v3-btn is-ghost"
          onClick={() => activity.closePanel()}
        >
          收起 Esc
        </button>
      </div>

      <canvas
        ref={canvasRef}
        class="v3-chalk-pad"
        width={360}
        height={180}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={finishStroke}
        onPointerCancel={finishStroke}
      />

      <div class="v3-chalk-tools">
        <div class="v3-chalk-colors">
          {CHALK_COLORS.map((c) => (
            <button
              key={c.hex}
              type="button"
              class={`v3-chalk-dot${chalkColor === c.hex ? " is-active" : ""}`}
              style={{ background: c.hex }}
              title={c.label}
              aria-label={c.label}
              onClick={() => setChalkColor(c.hex)}
            />
          ))}
        </div>
        <button
          type="button"
          class="v3-btn is-ghost"
          onClick={handleClear}
        >
          清空涂鸦
        </button>
      </div>

      <div class="v3-chalk-note-row">
        <input
          type="text"
          class="v3-chalk-input"
          value={noteDraft}
          placeholder="写一句想留在黑板上的话..."
          maxLength={60}
          onInput={(e) => setNoteDraft((e.currentTarget as HTMLInputElement).value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              activity.setBlackboardNote(noteDraft.trim());
            }
          }}
        />
        <button
          type="button"
          class="v3-btn is-accent"
          onClick={() => activity.setBlackboardNote(noteDraft.trim())}
        >
          写上黑板
        </button>
      </div>

      <div class="v3-pomo-box">
        <div class="v3-pomo-time">{state.pomoLabel}</div>
        <div class="v3-pomo-actions">
          <button
            type="button"
            class={`v3-btn ${state.pomoMinutes === 5 ? "is-accent" : "is-ghost"}`}
            onClick={() => activity.setPomoPreset(5)}
          >
            5分
          </button>
          <button
            type="button"
            class={`v3-btn ${state.pomoMinutes === 25 ? "is-accent" : "is-ghost"}`}
            onClick={() => activity.setPomoPreset(25)}
          >
            25分
          </button>
          <button
            type="button"
            class="v3-btn is-accent"
            onClick={() => activity.togglePomo()}
          >
            {state.pomoRunning ? "暂停" : "开始"}
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.resetPomo()}
          >
            重置
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.toggleRain()}
          >
            {state.rainOn ? "关闭雨声" : "窗外细雨"}
          </button>
          <button
            type="button"
            class="v3-btn is-ghost"
            onClick={() => activity.sitAtWindowDesk()}
          >
            坐到窗边
          </button>
        </div>
      </div>
    </div>
  );
}
