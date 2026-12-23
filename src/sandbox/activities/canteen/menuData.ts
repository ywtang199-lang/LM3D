import type { MemoryBridge } from "../../../kernel/memoryBridge";

export interface CanteenDish {
  readonly id: string;
  readonly name: string;
  readonly category: "主荤" | "素菜" | "粉面" | "汤饮";
  readonly price: number;
  readonly tag: string;
  readonly colorHex: string; // 3D tray visual dish color
}

const TASTED_KEY = "canteen.tasted";

export const CANTEEN_DISHES: readonly CanteenDish[] = [
  {
    id: "chili_pork",
    name: "辣椒炒肉",
    category: "主荤",
    price: 6.5,
    tag: "湘菜招牌",
    colorHex: "#b83b2a",
  },
  {
    id: "sweet_sour_ribs",
    name: "糖醋排骨",
    category: "主荤",
    price: 7.5,
    tag: "下饭王者",
    colorHex: "#a84c28",
  },
  {
    id: "tomato_egg",
    name: "番茄炒蛋",
    category: "素菜",
    price: 3.5,
    tag: "经典家常",
    colorHex: "#d95b38",
  },
  {
    id: "dry_pot_potato",
    name: "干锅土豆片",
    category: "素菜",
    price: 4.0,
    tag: "焦香微辣",
    colorHex: "#c9963a",
  },
  {
    id: "chopped_chili_noodles",
    name: "剁椒肉丝粉",
    category: "粉面",
    price: 6.0,
    tag: "晨间暖胃",
    colorHex: "#cf4a36",
  },
  {
    id: "pan_fried_chicken",
    name: "香煎鸡排",
    category: "主荤",
    price: 6.5,
    tag: "外酥里嫩",
    colorHex: "#d18f3d",
  },
  {
    id: "seaweed_egg_soup",
    name: "紫菜蛋花汤",
    category: "汤饮",
    price: 1.5,
    tag: "清鲜解腻",
    colorHex: "#4d6b47",
  },
  {
    id: "iced_mung_bean",
    name: "冰镇绿豆沙",
    category: "汤饮",
    price: 2.5,
    tag: "夏日消暑",
    colorHex: "#7fa870",
  },
] as const;

const VALID_IDS = new Set<string>(CANTEEN_DISHES.map((d) => d.id));

function pickOne<T>(items: readonly T[]): T {
  return items[Math.floor(Math.random() * items.length)];
}

export function pickRandomCombo(): string[] {
  const mains = CANTEEN_DISHES.filter((d) => d.category === "主荤");
  const sides = CANTEEN_DISHES.filter(
    (d) => d.category === "素菜" || d.category === "粉面"
  );
  const drinks = CANTEEN_DISHES.filter((d) => d.category === "汤饮");
  return [pickOne(mains).id, pickOne(sides).id, pickOne(drinks).id];
}

export function loadTastedDishes(memory: MemoryBridge): string[] {
  const raw = memory.get<unknown>(TASTED_KEY, []);
  if (!Array.isArray(raw)) return [];
  const unique = new Set<string>();
  for (const item of raw) {
    if (typeof item === "string" && VALID_IDS.has(item)) {
      unique.add(item);
    }
  }
  return Array.from(unique);
}

export function recordTastedDishes(
  memory: MemoryBridge,
  ids: readonly string[]
): string[] {
  const merged = new Set<string>(loadTastedDishes(memory));
  for (const id of ids) {
    if (VALID_IDS.has(id)) {
      merged.add(id);
    }
  }
  const result = Array.from(merged);
  memory.set(TASTED_KEY, result);
  return result;
}
