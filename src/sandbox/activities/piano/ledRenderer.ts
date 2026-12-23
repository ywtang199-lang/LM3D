export interface PianoLedState {
  mode: "idle" | "auto" | "manual";
  playing: boolean;
  recording: boolean;
  title: string;
  subtitle: string;
  progress: number;
  activeNoteLabel: string;
  bars: readonly number[];
  peaks: readonly number[];
  nowMs: number;
}

const unit = (n: number) => Math.max(0, Math.min(1, n || 0));
const sans = '"PingFang SC", "Microsoft YaHei", sans-serif';
const serif = 'Georgia, "Songti SC", "Noto Serif SC", SimSun, serif';

function staff(ctx: CanvasRenderingContext2D, t: number) {
  const y = (x: number) => 177 + 12 * Math.sin(x * .015 + t * .48)
    + 5 * Math.sin(x * .029 - t * .31);
  const ink = ctx.createLinearGradient(40, 0, 472, 0);
  ink.addColorStop(0, "transparent");
  ink.addColorStop(.5, "#f2cd88");
  ink.addColorStop(1, "transparent");
  ctx.strokeStyle = ink;
  ctx.lineWidth = .95;
  ctx.beginPath();
  for (let i = -2; i <= 2; i++) {
    for (let x = 40; x <= 472; x += 6) {
      const h = y(x) + i * (6 + Math.sin(x * .023 + t * .4));
      if (x === 40) ctx.moveTo(x, h);
      else ctx.lineTo(x, h);
    }
  }
  ctx.stroke();
  ctx.fillStyle = "#ffe4a7";
  for (let i = 0; i < 22; i++) {
    const x = 65 + (i * 137 % 380) + 5 * Math.sin(t * .4 + i);
    const h = y(x) + (i * 19 % 47) - 23;
    const pulse = .5 + .5 * Math.sin(t * 1.6 + i * 4);
    for (const halo of [true, false]) {
      ctx.globalAlpha = (.25 + pulse * .75) * (halo ? .12 : 1);
      ctx.beginPath();
      ctx.arc(x, h, (halo ? 3 : .8) + pulse, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}

function spectrum(ctx: CanvasRenderingContext2D, state: PianoLedState) {
  const gold = ctx.createLinearGradient(0, 205, 0, 135);
  gold.addColorStop(0, "#ba8040");
  gold.addColorStop(.5, "#ebc27d");
  gold.addColorStop(1, "#fff7da");
  const reflection = ctx.createLinearGradient(0, 208, 0, 223);
  reflection.addColorStop(0, "rgba(236,189,112,.24)");
  reflection.addColorStop(1, "rgba(236,189,112,0)");
  for (let i = 0; i < 32; i++) {
    const x = 51 + i * 13;
    const level = unit(state.bars[i]);
    const h = 3 + 65 * level;
    ctx.fillStyle = gold;
    ctx.beginPath();
    ctx.roundRect(x, 205 - h, 7, h, 3.5);
    ctx.fill();
    ctx.fillStyle = reflection;
    ctx.fillRect(x, 208, 7, h * .22);
    ctx.fillStyle = "#f8d795";
    ctx.fillRect(x, 197 - 65 * Math.max(level, unit(state.peaks[i])), 7, 1.5);
  }
}

export function drawAuditoriumLed(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  state: PianoLedState,
): void {
  ctx.save();
  ctx.setTransform(width / 512, 0, 0, height / 256, 0, 0);
  const t = state.nowMs / 1000;
  const idle = state.mode === "idle";
  const bg = ctx.createLinearGradient(0, 0, 0, 256);
  bg.addColorStop(0, "#0c1628");
  bg.addColorStop(.48, "#16243d");
  bg.addColorStop(1, "#0b1322");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 512, 256);
  let bass = 0;
  for (let i = 0; i < 6; i++) bass += unit(state.bars[i]) / 6;
  const glow = ctx.createRadialGradient(256, 208, 0, 256, 208, 232);
  glow.addColorStop(0, `rgba(245,183,92,${.1 + .018 * Math.sin(t * 1.4) + (state.playing ? bass * .09 : 0)})`);
  glow.addColorStop(1, "rgba(245,183,92,0)");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 512, 256);

  ctx.strokeStyle = "rgba(230,193,126,.4)";
  ctx.lineWidth = 1;
  ctx.strokeRect(10.5, 10.5, 491, 235);
  ctx.strokeStyle = "#c8a265";
  ctx.beginPath();
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) {
    const x = 256 - sx * 240.5;
    const y = 128 - sy * 112.5;
    ctx.moveTo(x, y + sy * 19);
    ctx.lineTo(x, y + sy * 5);
    ctx.lineTo(x + sx * 5, y + sy * 5);
    ctx.lineTo(x + sx * 5, y);
    ctx.lineTo(x + sx * 27, y);
  }
  ctx.stroke();

  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  ctx.font = `600 13px ${sans}`;
  if (idle) {
    ctx.fillStyle = "#e7c58e";
    ctx.fillText("麓山梅溪湖 · 报告厅音乐会", 32, 36);
  } else {
    const auto = state.mode === "auto";
    ctx.fillStyle = auto ? "#e5bf80" : "#a74730";
    ctx.beginPath();
    ctx.roundRect(30, 24, 78, 24, 12);
    ctx.fill();
    ctx.fillStyle = auto ? "#201c19" : "#fff3de";
    ctx.fillText(auto ? "自动演奏" : "现场演奏", 43, 36);
  }
  if (state.recording) {
    const x = idle ? 212 : 125;
    ctx.fillStyle = "#ff796a";
    ctx.globalAlpha = .7 + .3 * Math.sin(t * 4);
    ctx.beginPath();
    ctx.arc(x, 36, 4, 0, Math.PI * 2);
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.fillStyle = "#ffaea0";
    ctx.fillText("录音中", x + 10, 36);
  }
  ctx.textAlign = "right";
  ctx.font = "bold 18px Consolas, monospace";
  ctx.fillStyle = "#ffe4a9";
  ctx.fillText(state.activeNoteLabel, 478, 36, 180);
  ctx.textAlign = "center";
  ctx.fillStyle = "#fff6e3";
  ctx.font = `bold 30px ${serif}`;
  ctx.fillText(state.title, 256, 80, 446);
  ctx.font = `14px ${sans}`;
  ctx.fillStyle = "#d5c9b3";
  ctx.fillText(state.subtitle, 256, 111, 434);
  if (idle) staff(ctx, t);
  else spectrum(ctx, state);
  ctx.fillStyle = "rgba(230,193,126,.22)";
  ctx.fillRect(34, 230, 444, 1);
  ctx.fillStyle = "#edc784";
  ctx.fillRect(34, 230, 444 * unit(state.progress), 1.5);
  ctx.restore();
}
