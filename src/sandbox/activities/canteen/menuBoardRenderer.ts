import { CANTEEN_DISHES } from "./menuData";

export interface CanteenMenuBoardState {
  readonly selectedNames: readonly string[];
  readonly totalPrice: number;
  readonly servedCount: number;
  readonly lastOrderTitle: string;
  readonly nowMs: number;
}

const windows = [
  ["① 湘味小炒", "chili_pork", "sweet_sour_ribs"],
  ["② 特色盖码", "pan_fried_chicken", "tomato_egg"],
  ["③ 营养面粉", "chopped_chili_noodles", "pan_fried_chicken"],
  ["④ 现熬例汤", "seaweed_egg_soup", "iced_mung_bean"],
  ["⑤ 清爽小菜", "dry_pot_potato", "tomato_egg"],
  ["⑥ 今日人气榜", "chili_pork", "chopped_chili_noodles"],
].map(([title, ...ids]) => ({
  title, dishes: ids.map(id => CANTEEN_DISHES.find(d => d.id === id)!),
}));

export function drawCanteenMenuBoard(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  state: CanteenMenuBoardState,
): void {
  ctx.save();
  ctx.scale(width / 1800, height / 128);
  ctx.textBaseline = "middle";
  const red = "#721c13", ivory = "#fff6d9", gold = "#ffda79";
  const base = ctx.createLinearGradient(0, 24, 0, 104);
  base.addColorStop(0, "#8a1916");
  base.addColorStop(.45, "#b4281e");
  base.addColorStop(1, "#711012");
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 1800, 128);
  const band = ctx.createLinearGradient(0, 0, 0, 24);
  band.addColorStop(0, "#ffedac");
  band.addColorStop(1, "#f4b647");
  ctx.fillStyle = band;
  ctx.fillRect(0, 0, 1800, 24);
  function text(value: string, x: number, y: number, size: number, color: string, align: CanvasTextAlign = "center") {
    ctx.textAlign = align;
    ctx.fillStyle = color;
    ctx.font = 'bold ' + size + 'px "Microsoft YaHei", sans-serif';
    ctx.fillText(value, x, y);
  }
  const current = state.selectedNames.length > 0;
  const order = current ? state.selectedNames.join(" + ") : state.lastOrderTitle.trim();
  const status = current ? "正在出餐" : "最近点单";
  const price = "¥" + state.totalPrice.toFixed(1);
  windows.forEach(({ title, dishes }, i) => {
    const x = i * 300;
    text(title, x + 150, 12, 20, red);
    ctx.fillStyle = "#ffdc8145";
    ctx.fillRect(x + 18, 63, 264, 1);
    if (i === 5 && order) {
      text(status, x + 20, 44, 25, gold, "left");
      text(current ? price : "已出餐 " + state.servedCount + " 份", x + 280, 44, 21, ivory, "right");
      ctx.font = 'bold 23px "Microsoft YaHei", sans-serif';
      let summary = order;
      if (ctx.measureText(order).width > 264) {
        const chars = Array.from(order);
        while (chars.length && ctx.measureText(chars.join("") + "…").width > 264) chars.pop();
        summary = chars.join("").replace(/\s*\+[^+]*$/, "") + "…";
      }
      text(summary, x + 150, 83, 23, ivory);
      return;
    }
    dishes.forEach((dish, row) => {
      const y = 44 + row * 39;
      const selected = state.selectedNames.includes(dish.name);
      if (selected) {
        ctx.fillStyle = "#ffb73229";
        ctx.fillRect(x + 3, y - 19, 294, 38);
        ctx.fillStyle = gold;
        ctx.fillRect(x + 7, y - 11, 4, 22);
      }
      text(dish.name, x + 22, y, 28, selected ? gold : ivory, "left");
      text("¥" + dish.price.toFixed(1), x + 278, y, 27, selected ? gold : ivory, "right");
    });
  });
  for (let i = 1; i < 6; i++) {
    ctx.fillStyle = "#773420";
    ctx.fillRect(i * 300 - 2, 0, 4, 104);
    ctx.fillStyle = "#ffe59e";
    ctx.fillRect(i * 300, 0, 1, 104);
  }
  ctx.fillStyle = gold;
  ctx.fillRect(0, 104, 1800, 24);
  const message = order ? status + "：" + order + (current ? " · " + price : "")
    : "麓山梅溪湖   ·   湘味食堂     一粥一饭，来之不易     今日已出餐 " + state.servedCount + " 份";
  ctx.font = 'bold 19px "Microsoft YaHei", sans-serif';
  const span = Math.ceil(ctx.measureText(message).width) + 96;
  const offset = Math.floor(state.nowMs * .04) % span;
  for (let x = -offset; x < 1800; x += span) text(message, x, 116, 19, red, "left");
  ctx.restore();
}
