export interface GymScoreboardState {
  readonly score: number;
  readonly makes: number;
  readonly attempts: number;
  readonly streak: number;
  readonly bestStreak: number;
  readonly lastShotLabel: string;
  readonly lastShotFlash: number;
  readonly nowMs: number;
}

const sans = '"Microsoft YaHei", "PingFang SC", sans-serif';

let grid: Path2D | undefined;
function ledGrid(): Path2D {
  if (grid) return grid;
  const dots = new Path2D();
  for (let y = 14; y < 245; y += 5) {
    for (let x = 14; x < 501; x += 5) dots.rect(x, y, 1, 1);
  }
  grid = dots;
  return dots;
}

export function drawGymScoreboard(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  state: GymScoreboardState,
): void {
  ctx.save();
  ctx.scale(width / 512, height / 256);
  const rim = ctx.createLinearGradient(0, 0, 0, 256);
  rim.addColorStop(0, "#71808c");
  rim.addColorStop(.05, "#353b41");
  rim.addColorStop(.92, "#191e24");
  rim.addColorStop(1, "#4a5159");
  ctx.fillStyle = rim;
  ctx.fillRect(0, 0, 512, 256);
  ctx.fillStyle = "#05080c";
  ctx.fillRect(8, 8, 496, 240);
  ctx.fillStyle = "#0c121b";
  ctx.fillRect(11, 11, 490, 234);
  ctx.fillStyle = "#b6d2ed18";
  ctx.fill(ledGrid());
  ctx.fillStyle = "#384552";
  ctx.fillRect(24, 57, 464, 1);
  for (const x of [179, 318]) ctx.fillRect(x, 77, 1, 145);
  ctx.fillStyle = "#ff9858";
  ctx.fillRect(25, 25, 4, 19);
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  ctx.font = `bold 19px ${sans}`;
  ctx.fillStyle = "#e5edf3";
  ctx.fillText("麓山梅溪湖 · 体育馆 2F", 39, 35);
  ctx.textAlign = "right";
  ctx.fillStyle = "#ffdb99";
  ctx.fillText(`命中 ${state.makes}/${state.attempts}`, 486, 35, 205);

  ctx.textAlign = "center";
  ctx.fillStyle = "#bfccda";
  ctx.fillText("得分", 96, 90);
  ctx.fillText("连中", 249, 90);
  ctx.font = `bold 18px ${sans}`;
  ctx.fillText(`最高连中 ${state.bestStreak}`, 249, 210, 119);
  const flash = state.lastShotLabel ? Math.min(1, Math.max(0, state.lastShotFlash)) : 0;
  ctx.font = "bold 88px Consolas, monospace";
  ctx.shadowBlur = 6 + flash * 5;
  ctx.shadowColor = "#ff551abd";
  ctx.fillStyle = "#ffad62";
  ctx.fillText(String(state.score).padStart(2, "0"), 96, 155, 147);
  ctx.font = "bold 72px Consolas, monospace";
  ctx.shadowColor = "#ffab32a6";
  ctx.fillStyle = "#ffda83";
  ctx.fillText(String(state.streak), 249, 153, 117);

  const hit = flash ? state.lastShotLabel.match(/^(.+) (\+\d+)$/) : null;
  const capsule = new Path2D();
  capsule.roundRect(330, hit ? 80 : 117, 159, hit ? 138 : 56, 28);
  ctx.shadowBlur = flash * 20;
  ctx.shadowColor = "#ff8237";
  ctx.fillStyle = "#18222d";
  ctx.fill(capsule);
  ctx.fillStyle = `rgba(157, 54, 28, ${flash})`;
  ctx.fill(capsule);
  ctx.shadowBlur = 0;
  ctx.strokeStyle = flash ? "#ffcb72" : "#58616a";
  ctx.stroke(capsule);
  ctx.fillStyle = flash ? "#fff1bc" : "#f5dfb4";
  if (hit) {
    ctx.font = `bold 33px ${sans}`;
    ctx.fillText(hit[1], 410, 115, 143);
    ctx.font = "bold 68px Consolas, monospace";
    ctx.fillText(hit[2], 410, 176, 143);
  } else {
    ctx.font = `bold 23px ${sans}`;
    ctx.fillText(flash ? state.lastShotLabel : "自由投篮训练", 410, 146, 143);
    ctx.fillStyle = "#a6b6c6";
    ctx.font = "bold 14px monospace";
    ctx.fillText("FREE SHOOT", 410, 201);
  }
  ctx.restore();
}
