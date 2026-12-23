export interface RostrumLedState {
  readonly playing: boolean;
  readonly trackTitle: string;
  readonly marqueeText: string;
  readonly energy: number;
  readonly nowMs: number;
}

export function drawRostrumLed(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  state: RostrumLedState,
): void {
  if (width <= 0 || height <= 0) return;
  // Keep the same scale on both axes. Extra width belongs to the marquee.
  const scale = height / 96;
  const span = width / scale;
  const badge = Math.round(height * 2.55) / scale;
  const center = badge / 2;
  ctx.save();
  ctx.scale(scale, scale);
  const red = ctx.createLinearGradient(0, 0, 0, 96);
  red.addColorStop(0, "#240d0a");
  red.addColorStop(.5, "#3d140e");
  red.addColorStop(1, "#1f0c0a");
  ctx.fillStyle = red;
  ctx.fillRect(0, 0, span, 96);
  ctx.fillStyle = "#751e1666";
  ctx.fillRect(0, 7, badge, 82);
  ctx.fillStyle = "#e6ae64";
  for (const y of [2, 92]) ctx.fillRect(0, y, span, 2);
  ctx.fillStyle = "#df995c99";
  for (const y of [6, 89]) ctx.fillRect(0, y, span, 1);
  ctx.fillRect(badge - 1, 15, 1, 66);

  const time = state.nowMs / 1000;
  const energy = state.playing ? Math.min(1, Math.max(0, state.energy)) : 0;
  const sans = '"Microsoft YaHei", "PingFang SC", sans-serif';
  ctx.textBaseline = "middle";
  ctx.textAlign = "center";
  ctx.font = `bold 24px ${sans}`;
  const label = state.playing ? "ON AIR" : "校园广播站";
  if (state.playing) {
    const dot = new Path2D();
    dot.arc(center - ctx.measureText(label).width / 2 - 5, 35, 6, 0, Math.PI * 2);
    ctx.shadowBlur = (10 + 4 * Math.sin(time * 4)) * scale;
    ctx.shadowColor = "#ff4c33";
    ctx.fillStyle = "#ff6049";
    ctx.fill(dot);
    ctx.shadowBlur = 0;
  }
  ctx.fillStyle = "#ffe2a5";
  ctx.fillText(label, center + (state.playing ? 11 : 0), 35);
  for (let i = 0; i < 8; i++) {
    const h = 4 + energy * (12 + 9 * Math.sin(time * 10 + i * 2.3));
    ctx.fillRect(Math.round(center + (i - 3.5) * 16 - 5), 76 - h, 10, h);
  }

  const left = badge + 18;
  const right = span - 18;
  const windowPath = new Path2D();
  windowPath.rect(left, 8, Math.max(0, right - left), 80);
  ctx.clip(windowPath);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.font = `bold 48px ${sans}`;
  ctx.fillStyle = "#fff2ca";
  ctx.shadowColor = "#ff9c4a99";
  ctx.shadowBlur = 4 * scale;
  const title = state.trackTitle.trim();
  const message = state.marqueeText + (title ? `  ♪ 正在播送：《${title}》  ` : "");
  const metrics = ctx.measureText(message);
  const baseline = 48 + (metrics.actualBoundingBoxAscent - metrics.actualBoundingBoxDescent) / 2;
  const period = metrics.width + 80;
  for (let x = left - (time * 76) % period; x < right; x += period) {
    ctx.fillText(message, x, baseline);
  }
  ctx.restore();
}
