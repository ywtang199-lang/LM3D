export interface ChalkStroke {
  readonly color: string;
  readonly points: readonly (readonly [number, number])[];
}

export interface ClassroomSmartboardState {
  readonly nowMs: number;
  readonly clockText: string;
  readonly pomoRunning: boolean;
  readonly pomoLabel: string;
  readonly pomoProgress: number;
  readonly rainOn: boolean;
  readonly blackboardNote: string;
  readonly strokes: readonly ChalkStroke[];
}

export function drawClassroomSmartboard(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  state: ClassroomSmartboardState,
): void {
  ctx.save();
  ctx.scale(width / 1536, height / 384);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineCap = ctx.lineJoin = "round";
  const sans = '"Microsoft YaHei", sans-serif';
  const chalk = '"KaiTi", "STKaiti", cursive';
  const digits = 'Consolas, monospace';
  function label(text: string, x: number, y: number, size: number, color: string, face = chalk) {
    ctx.font = '600 ' + size + 'px ' + face;
    ctx.fillStyle = color;
    ctx.fillText(text, x, y);
  }
  const metal = ctx.createLinearGradient(0, 368, 0, 384);
  metal.addColorStop(0, "#aab6b5");
  metal.addColorStop(.25, "#435156");
  metal.addColorStop(.65, "#e6e9df");
  metal.addColorStop(1, "#687579");
  ctx.fillStyle = metal;
  ctx.fillRect(0, 0, 1536, 384);
  const green = ctx.createLinearGradient(0, 0, 0, 368);
  green.addColorStop(0, "#143931");
  green.addColorStop(.48, "#275349");
  green.addColorStop(1, "#153b35");
  const cream = "#f5f4df", gold = "#ffdc8b", mint = "#a0efda";
  for (const x of [233, 1303]) {
    ctx.fillStyle = green;
    ctx.fillRect(x - 229, 5, 458, 363);
    ctx.fillStyle = "#fbe2a59c";
    ctx.fillRect(x - 108, 81, 216, 2);
    ctx.fillStyle = "#ffffff1c";
    for (let y = 140; y < 360; y += 49) ctx.fillRect(x - 196, y, 392, 1);
  }
  label("今日自习", 233, 48, 42, gold);
  label("值日生", 1303, 48, 42, gold);
  label("擦黑板 · 关灯关窗", 1303, 117, 31, cream);
  label("学会生存 · 学会关心", 1303, 264, 34, cream);
  label("麓问楼 2F", 1303, 313, 32, mint);
  ctx.font = '600 31px ' + chalk;
  const lines = [""];
  for (const char of state.blackboardNote.replace(/\r/g, "")) {
    const i = lines.length - 1;
    if (char === "\n" || ctx.measureText(lines[i] + char).width > 392) {
      if (lines.length === 5) {
        const last = Array.from(lines[i]);
        while (ctx.measureText(last.join("") + "…").width > 392) last.pop();
        lines[i] = last.join("") + "…";
        break;
      }
      lines.push(char === "\n" ? "" : char);
    } else lines[i] += char;
  }
  lines.forEach((line, i) => label(line, 233, 117 + i * 49, 31, cream));
  [cream, gold, mint].forEach((color, i) => {
    ctx.fillStyle = color;
    ctx.fillRect(65 + i * 46, 365, 36, 7);
  });

  ctx.fillStyle = "#101a22";
  ctx.fillRect(470, 0, 596, 372);
  const screen = ctx.createRadialGradient(768, 166, 28, 768, 166, 320);
  screen.addColorStop(0, "#21475a");
  screen.addColorStop(1, "#0d1c31");
  ctx.fillStyle = screen;
  ctx.fillRect(479, 9, 578, 350);
  label("希沃 / 自习室", 568, 40, 21, "#bed8e4", sans);
  label(state.clockText, 974, 42, 36, cream, digits);
  const start = -Math.PI / 2, turn = Math.PI * 2;
  function arc(radius: number, fraction: number, color: string, weight: number) {
    ctx.beginPath();
    ctx.arc(768, 166, radius, start, start + turn * fraction);
    ctx.lineWidth = weight;
    ctx.strokeStyle = color;
    ctx.stroke();
  }
  arc(127, 1, "#93c5d54d", 1);
  arc(116, 1, "#385e70", 10);
  ctx.save();
  ctx.shadowColor = mint;
  ctx.shadowBlur = 9;
  arc(116, Math.max(0, Math.min(1, state.pomoProgress)), mint, 10);
  ctx.restore();
  label("专  注  时  间", 768, 111, 19, mint, sans);
  label(state.pomoLabel, 768, 170, 68, "#f6ffff", digits);
  label(state.rainOn && state.pomoRunning ? "轻雨白噪声" : "梅溪湖 · 2F", 768, 224, 18, "#bfd9e6", sans);
  ctx.fillStyle = "#8fe8d421";
  ctx.beginPath();
  ctx.roundRect(652, 302, 232, 44, 22);
  ctx.fill();
  label(state.pomoRunning ? "自习专注中" : state.rainOn ? "轻雨白噪声" : "随时开始番茄钟", 768, 324, 23, mint, sans);

  for (const { color, points } of state.strokes) {
    if (!points.length) continue;
    if (points.length === 1) {
      ctx.fillStyle = color;
      ctx.globalAlpha = .86;
      ctx.beginPath();
      ctx.arc(points[0][0] * 1536, points[0][1] * 384, 2, 0, turn);
      ctx.fill();
      continue;
    }
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.moveTo(points[0][0] * 1536, points[0][1] * 384);
    for (const [x, y] of points) ctx.lineTo(x * 1536, y * 384);
    ctx.globalAlpha = .24;
    ctx.lineWidth = 6;
    ctx.stroke();
    ctx.globalAlpha = .82;
    ctx.lineWidth = 3.5;
    ctx.stroke();
  }
  // Stable grain over the chalk keeps strokes textured without flickering.
  ctx.globalAlpha = 1;
  for (let i = 0; i < 3200; i++) {
    const x = (i * 137) % 916;
    ctx.fillStyle = i % 2 ? "#f8ffde13" : "#082d293d";
    ctx.fillRect(x + (x < 458 ? 4 : 616), 5 + (i * i * 17 + i * 41) % 360, 1, 1);
  }
  ctx.restore();
}
