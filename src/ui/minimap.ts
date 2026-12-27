import layoutJson from "../../data/campus-layout.json";
import buildingsJson from "../../data/buildings.json";
import interiorsJson from "../../data/interiors.json";

export interface MinimapCheckinDot {
  x: number;
  y: number;
  visited: boolean;
}

export interface MinimapState {
  x: number;
  y: number;
  yaw: number;
  freeMode: boolean;
  checkins?: MinimapCheckinDot[];
  ballPos?: [number, number] | null;
}

// Contract §1.4: 5# East Annex X80..96, Y45..53 is a solid brick block with no interior.
// Clicking it must drop the player safely on its west apron (ground probe Z=0.020).
const ANNEX_SOLID_RECT = { minX: 80.0, maxX: 96.0, minY: 45.0, maxY: 53.0 };
const ANNEX_SAFE_DROP: readonly [number, number] = [78.5, 49.0];

function resolveMinimapTeleportPoint(bx: number, by: number): [number, number] {
  if (
    bx >= ANNEX_SOLID_RECT.minX &&
    bx <= ANNEX_SOLID_RECT.maxX &&
    by >= ANNEX_SOLID_RECT.minY &&
    by <= ANNEX_SOLID_RECT.maxY
  ) {
    return [ANNEX_SAFE_DROP[0], ANNEX_SAFE_DROP[1]];
  }
  return [bx, by];
}

export function minimapClientToBlender(
  canvas: HTMLCanvasElement,
  clientX: number,
  clientY: number,
): [number, number] | null {
  const rect = canvas.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return null;
  const u = (clientX - rect.left) / rect.width;
  const v = (clientY - rect.top) / rect.height;
  if (u < 0 || u > 1 || v < 0 || v > 1) return null;
  const bx = MAP_MIN_X + u * (MAP_MAX_X - MAP_MIN_X);
  const by = MAP_MAX_Y - v * (MAP_MAX_Y - MAP_MIN_Y);
  return resolveMinimapTeleportPoint(bx, by);
}

const W = 480;
const H = 400;
const MAP_MIN_X = -117;
const MAP_MAX_X = 120;
const MAP_MIN_Y = -95;
const MAP_MAX_Y = 96;
const FONT = '"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", sans-serif';

const BUILDING_LABELS: Record<string, string> = {
  B6_SOUTH_MAIN: "麓山楼",
  B5_TEACHING: "麓学楼",
  B4_TEACHING: "麓问楼",
  B3_TEACHING: "麓思楼",
  B2_TEACHING: "麓辨楼",
  B1_NORTH_LONG: "麓知楼 · 寝室",
  NW_COMPLEX: "麓行楼",
  E_HALL: "麓艺楼",
};

const SX = W / (MAP_MAX_X - MAP_MIN_X);
const SY = H / (MAP_MAX_Y - MAP_MIN_Y);

function mapX(x: number): number {
  return (x - MAP_MIN_X) * SX;
}

function mapY(y: number): number {
  return (MAP_MAX_Y - y) * SY;
}

function roundRectPath(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  const radius = Math.max(0, Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2));
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.lineTo(x + w - radius, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
  ctx.lineTo(x + w, y + h - radius);
  ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
  ctx.lineTo(x + radius, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - radius);
  ctx.lineTo(x, y + radius);
  ctx.quadraticCurveTo(x, y, x + radius, y);
  ctx.closePath();
}

function fillRoundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
  fill: string,
): void {
  roundRectPath(ctx, x, y, w, h, r);
  ctx.fillStyle = fill;
  ctx.fill();
}

function stadiumPath(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cyTop: number,
  cyBottom: number,
  radius: number,
): void {
  ctx.beginPath();
  ctx.moveTo(cx - radius, cyTop);
  ctx.lineTo(cx - radius, cyBottom);
  ctx.arc(cx, cyBottom, radius, Math.PI, 0, true);
  ctx.lineTo(cx + radius, cyTop);
  ctx.arc(cx, cyTop, radius, 0, Math.PI, true);
  ctx.closePath();
}

function drawTrack(ctx: CanvasRenderingContext2D): void {
  const sports = layoutJson.sports;
  const track = sports.trackOval;
  const cx = mapX(track.center[0]);
  const cyMid = mapY(track.center[1]);
  // map is north-up: Blender +Y is up, so the two straight halves sit north/south of center.
  const halfStraight = (track.straightLength / 2) * SY;
  const cyTop = cyMid - halfStraight;
  const cyBottom = cyMid + halfStraight;
  const rX = SX;
  const rY = (SX + SY) / 2;

  const outerR = (track.innerRadius + track.trackWidth + track.apronWidth) * rX;
  const trackR = (track.innerRadius + track.trackWidth) * rX;
  const innerR = track.innerRadius * rX;

  stadiumPath(ctx, cx, cyTop, cyBottom, outerR);
  ctx.fillStyle = "#7db3ce";
  ctx.fill();

  stadiumPath(ctx, cx, cyTop, cyBottom, trackR);
  ctx.fillStyle = "#c9654f";
  ctx.fill();

  stadiumPath(ctx, cx, cyTop, cyBottom, innerR);
  ctx.fillStyle = "#84ac70";
  ctx.fill();

  ctx.save();
  stadiumPath(ctx, cx, cyTop, cyBottom, innerR);
  ctx.clip();

  const pitchW = 34 * SX;
  const pitchL = 46 * SY;
  const px = cx - pitchW / 2;
  const py = cyMid - pitchL / 2;
  ctx.fillStyle = "#7ba368";
  ctx.fillRect(px, py, pitchW, pitchL);
  for (let i = 0; i < 6; i++) {
    if (i % 2 === 0) {
      ctx.fillStyle = "rgba(255,255,255,0.055)";
      ctx.fillRect(px, py + (pitchL / 6) * i, pitchW, pitchL / 6);
    }
  }
  ctx.strokeStyle = "rgba(255,255,255,0.78)";
  ctx.lineWidth = 1.6;
  ctx.strokeRect(px, py, pitchW, pitchL);
  ctx.beginPath();
  ctx.moveTo(px, cyMid);
  ctx.lineTo(px + pitchW, cyMid);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(cx, cyMid, 5.2 * rX, 0, Math.PI * 2);
  ctx.stroke();
  ctx.strokeRect(cx - 10 * SX, py, 20 * SX, 7 * SY);
  ctx.strokeRect(cx - 10 * SX, py + pitchL - 7 * SY, 20 * SX, 7 * SY);
  ctx.restore();

  ctx.strokeStyle = "rgba(255,255,255,0.5)";
  ctx.lineWidth = 1.2;
  for (const lane of [26.4, 27.9, 29.4, 30.9, 31.9]) {
    stadiumPath(ctx, cx, cyTop, cyBottom, lane * rX);
    ctx.stroke();
  }

  ctx.fillStyle = "rgba(31,41,51,0.55)";
  ctx.font = `600 15px ${FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("田径场", cx, cyMid - 3 * SY);
  void rY;
}

// Contract §1.3: five continuous short courts at C = -63 + 26 * i inside yRange [-76, 54].
const OUTDOOR_COURT_CENTER_STEP_M = 26.0;
const OUTDOOR_COURT_STRIP_WIDTH_M = 15.0; // painted texture strip X -22.70..-7.70
const OUTDOOR_COURT_BASE_RECT = { minX: -23.2, maxX: -7.2, minY: -76.0, maxY: 54.0 };

function drawBasketball(ctx: CanvasRenderingContext2D): void {
  const bb = layoutJson.sports.basketballStrip;
  const cxB = bb.centerX;
  const halfW = bb.courtWidth / 2;
  const halfL = bb.courtLength / 2;
  const stripHalfW = OUTDOOR_COURT_STRIP_WIDTH_M / 2;

  // Continuous blue paving base X -23.20..-7.20, Y -76..54 (0.8 m blue seams between courts).
  ctx.fillStyle = "#356a94";
  ctx.fillRect(
    mapX(OUTDOOR_COURT_BASE_RECT.minX),
    mapY(OUTDOOR_COURT_BASE_RECT.maxY),
    (OUTDOOR_COURT_BASE_RECT.maxX - OUTDOOR_COURT_BASE_RECT.minX) * SX,
    (OUTDOOR_COURT_BASE_RECT.maxY - OUTDOOR_COURT_BASE_RECT.minY) * SY,
  );

  for (const group of bb.groups) {
    const y0 = group.yRange[0];
    const count = group.count;
    for (let i = 0; i < count; i++) {
      const cyB = y0 + OUTDOOR_COURT_CENTER_STEP_M / 2 + i * OUTDOOR_COURT_CENTER_STEP_M;

      // Outer 15.0 m texture strip (X -22.70..-7.70, Y C±12.60, Z .944).
      const tx = mapX(cxB - stripHalfW);
      const ty = mapY(cyB + halfL);
      const tw = OUTDOOR_COURT_STRIP_WIDTH_M * SX;
      const th = bb.courtLength * SY;
      ctx.save();
      ctx.shadowColor = "rgba(31,41,51,0.14)";
      ctx.shadowBlur = 4;
      ctx.shadowOffsetY = 1;
      fillRoundRect(ctx, tx, ty, tw, th, 2.5, "#4d82aa");
      ctx.restore();

      // Inner 13.4 × 25.2 m court lines (X -21.90..-8.50, Y C±12.60).
      const x = mapX(cxB - halfW);
      const y = mapY(cyB + halfL);
      const w = bb.courtWidth * SX;
      const h = bb.courtLength * SY;
      fillRoundRect(ctx, x, y, w, h, 2, "#3f74a0");

      ctx.strokeStyle = "#b3563f";
      ctx.lineWidth = 2.4;
      roundRectPath(ctx, x + 1.5, y + 1.5, w - 3, h - 3, 2);
      ctx.stroke();

      ctx.strokeStyle = "rgba(255,255,255,0.82)";
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(x + 3, y + h / 2);
      ctx.lineTo(x + w - 3, y + h / 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(x + w / 2, y + h / 2, Math.min(w, h) * 0.17, 0, Math.PI * 2);
      ctx.stroke();
      const keyW = w * 0.46;
      const keyH = h * 0.17;
      ctx.strokeRect(x + w / 2 - keyW / 2, y + 2, keyW, keyH);
      ctx.strokeRect(x + w / 2 - keyW / 2, y + h - 2 - keyH, keyW, keyH);
    }
  }
}

function drawPond(ctx: CanvasRenderingContext2D): void {
  const pond = layoutJson.landmarks.reflectingPond;
  const x = mapX(pond.center[0] - pond.size[0] / 2);
  const y = mapY(pond.center[1] + pond.size[1] / 2);
  const w = pond.size[0] * SX;
  const h = pond.size[1] * SY;

  ctx.save();
  ctx.shadowColor = "rgba(47,102,135,0.25)";
  ctx.shadowBlur = 6;
  fillRoundRect(ctx, x, y, w, h, 6, "#6fa7c4");
  ctx.restore();

  ctx.strokeStyle = "#c9e6f2";
  ctx.lineWidth = 1.6;
  roundRectPath(ctx, x + 3, y + 3, w - 6, h - 6, 4);
  ctx.stroke();
  ctx.fillStyle = "rgba(255,255,255,0.35)";
  ctx.fillRect(x + 7, y + 9, Math.max(3, w * 0.16), Math.max(1, h * 0.28));

  ctx.fillStyle = "#f4f8fb";
  ctx.font = `600 12px ${FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("水池", x + w / 2, y + h / 2);
}

function drawRoadsAndGrounds(ctx: CanvasRenderingContext2D): void {
  const roadColors: Record<string, string> = {
    asphalt: "#cbc5ba",
    paving: "#e6e1d6",
    plaza: "#e9e2d5",
  };
  for (const road of layoutJson.roads) {
    const [x0, y0, x1, y1] = road.rect;
    const px = mapX(x0);
    const py = mapY(y1);
    const w = (x1 - x0) * SX;
    const h = (y1 - y0) * SY;
    ctx.fillStyle = roadColors[road.material] ?? "#e2ddd2";
    ctx.fillRect(px, py, w, h);
  }

  const lawnZones: Array<[number, number, number, number]> = [
    [-112, 64, 108, 92],
    [-112, -90, -98, 64],
    [108, -90, 108, 92],
  ];
  void lawnZones;

  const flag = layoutJson.sports.flagpoles;
  const fx = mapX(flag.center[0] - flag.platformSize[0] / 2);
  const fy = mapY(flag.center[1] + flag.platformSize[1] / 2);
  fillRoundRect(
    ctx,
    fx,
    fy,
    flag.platformSize[0] * SX,
    flag.platformSize[1] * SY,
    2,
    "#dccbaa",
  );
  for (let i = -1; i <= 1; i++) {
    ctx.beginPath();
    ctx.arc(
      mapX(flag.center[0]),
      mapY(flag.center[1] + i * 3.2),
      2.2,
      0,
      Math.PI * 2,
    );
    ctx.fillStyle = "#a6402b";
    ctx.fill();
  }
}

function drawFence(ctx: CanvasRenderingContext2D): void {
  const fence = layoutJson.meta.worldBounds.fence;
  const gate = layoutJson.landmarks.mainGate.openingXRange;
  ctx.strokeStyle = "rgba(140,74,56,0.75)";
  ctx.lineWidth = 1.6;
  ctx.setLineDash([5, 3]);

  ctx.beginPath();
  ctx.moveTo(mapX(fence.minX), mapY(fence.minY));
  ctx.lineTo(mapX(gate[0]), mapY(fence.minY));
  ctx.moveTo(mapX(gate[1]), mapY(fence.minY));
  ctx.lineTo(mapX(fence.maxX), mapY(fence.minY));
  ctx.lineTo(mapX(fence.maxX), mapY(fence.maxY));
  ctx.lineTo(mapX(fence.minX), mapY(fence.maxY));
  ctx.lineTo(mapX(fence.minX), mapY(fence.minY));
  ctx.stroke();
  ctx.setLineDash([]);

  ctx.strokeStyle = "#a6402b";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(mapX(gate[0]), mapY(fence.minY));
  ctx.lineTo(mapX(gate[1]), mapY(fence.minY));
  ctx.stroke();

  const backGate = (layoutJson.landmarks as Record<string, { openingXRange?: number[]; fenceY?: number }>).backGate;
  if (backGate?.openingXRange && typeof backGate.fenceY === "number") {
    const [bx0, bx1] = backGate.openingXRange;
    const by = backGate.fenceY;
    ctx.strokeStyle = "#a6402b";
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.moveTo(mapX(bx0), mapY(by));
    ctx.lineTo(mapX(bx1), mapY(by));
    ctx.stroke();
    ctx.fillStyle = "#7c2d1e";
    ctx.font = `700 11px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillText("后门", mapX((bx0 + bx1) / 2), mapY(by) + 3);
  }
  ctx.fillStyle = "#7c2d1e";
  ctx.font = `700 13px ${FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("主校门", mapX((gate[0] + gate[1]) / 2), mapY(fence.minY) - 10);
}

function drawLandmarks(ctx: CanvasRenderingContext2D): void {
  const landmarks = layoutJson.landmarks as Record<string, { center?: number[]; size?: number[] }>;
  // Real Morning Pond / Sunken Rockery Pond (晨池) right of northernmost basketball court
  if (landmarks.morningPond?.center && landmarks.morningPond?.size) {
    const [mcx, mcy] = landmarks.morningPond.center;
    const [mw, md] = landmarks.morningPond.size;
    ctx.save();
    ctx.beginPath();
    ctx.ellipse(mapX(mcx), mapY(mcy), mw * 0.42 * SX, md * 0.4 * SY, 0.12, 0, Math.PI * 2);
    ctx.fillStyle = "#5f98b8";
    ctx.fill();
    ctx.strokeStyle = "#9d6248";
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.fillStyle = "#1f2933";
    ctx.font = `600 10px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("晨池", mapX(mcx), mapY(mcy));
    ctx.restore();
  }
  // East-south Deer Pavilion Garden (鹿苑花园) — NO pond here!
  if (landmarks.deerGarden?.center && landmarks.deerGarden?.size) {
    const [dcx, dcy] = landmarks.deerGarden.center;
    const [dw, dd] = landmarks.deerGarden.size;
    fillRoundRect(ctx, mapX(dcx - dw * 0.45), mapY(dcy + dd * 0.45), dw * 0.9 * SX, dd * 0.9 * SY, 6, "#87ad6e");
    // Tiny pavilion square marker
    fillRoundRect(ctx, mapX(dcx - 0.8), mapY(dcy + 5.8), 10, 10, 2, "#593d2f");
    ctx.fillStyle = "#2d3a28";
    ctx.font = `600 11px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("鹿苑花园", mapX(dcx), mapY(dcy - 2.5));
  }
  // Top-left garbage station (垃圾站)
  if (landmarks.garbageStation?.center && landmarks.garbageStation?.size) {
    const [gx, gy] = landmarks.garbageStation.center;
    const [gw, gd] = landmarks.garbageStation.size;
    fillRoundRect(ctx, mapX(gx - gw / 2), mapY(gy + gd / 2), gw * SX, gd * SY, 2, "#8f6150");
    ctx.fillStyle = "#4b382f";
    ctx.font = `600 10px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillText("垃圾站", mapX(gx), mapY(gy - gd / 2) + 2);
  }
  // Dual bicycle sheds east of main gate sign wall (inside & outside campus fence)
  const bikeSheds = (layoutJson.landmarks as Record<string, { inner?: { center: number[]; size: number[] }; outer?: { center: number[]; size: number[] } }>).bikeSheds;
  if (bikeSheds?.inner && bikeSheds?.outer) {
    for (const shed of [bikeSheds.inner, bikeSheds.outer]) {
      const [sx, sy] = shed.center;
      const [sw, sd] = shed.size;
      fillRoundRect(ctx, mapX(sx - sw / 2), mapY(sy + sd / 2), sw * SX, sd * SY, 2, "#5b89a6");
    }
    ctx.fillStyle = "#2b4d63";
    ctx.font = `600 10px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "bottom";
    ctx.fillText("单车棚", mapX(bikeSheds.inner.center[0]), mapY(bikeSheds.inner.center[1] + bikeSheds.inner.size[1] / 2) - 2);
  }
}

function drawBuildings(ctx: CanvasRenderingContext2D): void {
  for (const building of buildingsJson.buildings) {
    const cx = building.center[0];
    const cy = building.center[1];
    const wB = building.size[0];
    const hB = building.size[1];
    const x = mapX(cx - wB / 2);
    const y = mapY(cy + hB / 2);
    const w = wB * SX;
    const h = hB * SY;
    const fill = building.material === "brickDark" ? "#8b3623" : "#a6402b";

    ctx.save();
    ctx.shadowColor = "rgba(31,41,51,0.22)";
    ctx.shadowBlur = 5;
    ctx.shadowOffsetY = 1.5;
    fillRoundRect(ctx, x, y, w, h, 3, fill);
    ctx.restore();

    const grad = ctx.createLinearGradient(x, y, x, y + h);
    grad.addColorStop(0, "rgba(255,255,255,0.16)");
    grad.addColorStop(0.35, "rgba(255,255,255,0.02)");
    grad.addColorStop(1, "rgba(0,0,0,0.14)");
    roundRectPath(ctx, x, y, w, h, 3);
    ctx.fillStyle = grad;
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.4)";
    ctx.lineWidth = 1;
    roundRectPath(ctx, x + 0.5, y + 0.5, w - 1, h - 1, 3);
    ctx.stroke();

    const label = BUILDING_LABELS[building.id] ?? building.id;
    ctx.fillStyle = "#fff9f2";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.shadowColor = "rgba(60,20,10,0.35)";
    ctx.shadowBlur = 2;
    if (building.id === "E_HALL") {
      ctx.font = `700 13px ${FONT}`;
      ctx.fillText("麓艺楼", x + w / 2, y + h / 2 - 8);
      ctx.font = `600 10px ${FONT}`;
      ctx.fillText("报告厅", x + w / 2, y + h / 2 + 8);
    } else if (building.id === "NW_COMPLEX") {
      ctx.font = `700 14px ${FONT}`;
      ctx.fillText("麓行楼", x + w / 2, y + h / 2 - 6);
      ctx.font = `600 10.5px ${FONT}`;
      ctx.fillText("体育馆·食堂", x + w / 2, y + h / 2 + 9);
    } else if (building.id === "B1_NORTH_LONG") {
      ctx.font = `700 14px ${FONT}`;
      ctx.fillText(label, x + w / 2, y + h / 2 + 0.5);
    } else {
      const fSize = label.length > 2 ? 16 : 19;
      ctx.font = `700 ${fSize}px ${FONT}`;
      ctx.fillText(label, x + w / 2, y + h / 2 + 0.5);
    }
    ctx.shadowBlur = 0;
  }
}

interface InteriorDoorXY {
  id: string;
  exteriorDoor: number[];
}

function interiorDoorXY(id: string, fallback: [number, number]): [number, number] {
  const defs = (interiorsJson as { interiors: InteriorDoorXY[] }).interiors;
  const def = defs.find((item) => item.id === id);
  if (def && def.exteriorDoor.length >= 2) return [def.exteriorDoor[0], def.exteriorDoor[1]];
  return fallback;
}

// Contract §1.4: 2F bridges. Main east bridge X72.5..76.7, Y-54..64.5; four teaching-wing
// branch bridges X70..72.5 at Y=S+1..S+3.5; two 8# E_HALL branch bridges X76.7..80.
const TEACHING_WING_S_Y: readonly number[] = [-37.75, -12.75, 12.25, 37.25];
const E_HALL_BRANCH_Y_RANGES: ReadonlyArray<readonly [number, number]> = [
  [17.5, 20.5],
  [24.5, 27.5],
];

function drawBridgesAndAnnex(ctx: CanvasRenderingContext2D): void {
  const bridgeFill = "rgba(156, 199, 221, 0.92)";
  const bridgeStroke = "#3c6f8f";
  const drawDeck = (
    x0: number,
    y0: number,
    x1: number,
    y1: number,
    radius: number,
  ): void => {
    const x = mapX(x0);
    const y = mapY(y1);
    const w = (x1 - x0) * SX;
    const h = (y1 - y0) * SY;
    fillRoundRect(ctx, x, y, w, h, radius, bridgeFill);
    ctx.strokeStyle = bridgeStroke;
    ctx.lineWidth = 0.9;
    roundRectPath(ctx, x + 0.5, y + 0.5, Math.max(0.5, w - 1), Math.max(0.5, h - 1), radius);
    ctx.stroke();
  };

  // 5# East Annex: solid single-storey red-brick block X80..96, Y45..53 (no new interior).
  const annexX = mapX(80.0);
  const annexY = mapY(53.0);
  const annexW = 16.0 * SX;
  const annexH = 8.0 * SY;
  ctx.save();
  ctx.shadowColor = "rgba(31,41,51,0.2)";
  ctx.shadowBlur = 4;
  ctx.shadowOffsetY = 1;
  fillRoundRect(ctx, annexX, annexY, annexW, annexH, 2, "#b3543d");
  ctx.restore();
  ctx.strokeStyle = "rgba(255,255,255,0.42)";
  ctx.lineWidth = 0.9;
  roundRectPath(ctx, annexX + 0.5, annexY + 0.5, annexW - 1, annexH - 1, 2);
  ctx.stroke();
  ctx.fillStyle = "#fff9f2";
  ctx.font = `600 9px ${FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("5#附楼", annexX + annexW / 2, annexY + annexH / 2 + 0.5);

  // Continuous 2F east bridge X72.50..76.70, Y -54..64.50.
  drawDeck(72.5, -54.0, 76.7, 64.5, 2);
  // Four teaching-wing branch bridges X70..72.50, Y=S+1..S+3.50.
  for (const s of TEACHING_WING_S_Y) {
    drawDeck(70.0, s + 1.0, 72.5, s + 3.5, 1);
  }
  // Two 8# E_HALL branch bridges X76.70..80.
  for (const [y0, y1] of E_HALL_BRANCH_Y_RANGES) {
    drawDeck(76.7, y0, 80.0, y1, 1);
  }
  // Tiny bridge caption along the main deck (rotated to read along the strip).
  ctx.save();
  ctx.translate(mapX(74.6), mapY(5.0));
  ctx.rotate(-Math.PI / 2);
  ctx.fillStyle = "#24506d";
  ctx.font = `600 8px ${FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("二层连廊", 0, 0);
  ctx.restore();
}

function drawActivityPins(ctx: CanvasRenderingContext2D): void {
  const gymDoor = interiorDoorXY("gym", [-71.2, 64.8]);
  const canteenDoor = interiorDoorXY("canteen", [-44.0, 64.6]);
  const pins: Array<{ x: number; y: number; label: string; color: string }> = [
    { x: 86, y: 7, label: "琴", color: "#d99b38" },       // Auditorium piano (clear of building label)
    { x: gymDoor[0], y: gymDoor[1], label: "馆", color: "#c9582d" }, // Gym 2F basketball door
    { x: canteenDoor[0], y: canteenDoor[1], label: "食", color: "#4f8f5a" }, // 1F canteen door
    { x: -15.2, y: -37.0, label: "篮", color: "#2d7ab8" }, // Outdoor basketball (bb_south_1 center)
    { x: -94, y: -12, label: "播", color: "#a6402b" },    // Gull-wing rostrum broadcast
  ];
  for (const p of pins) {
    const px = mapX(p.x);
    const py = mapY(p.y);
    ctx.save();
    ctx.beginPath();
    ctx.arc(px, py, 9.5, 0, Math.PI * 2);
    ctx.fillStyle = p.color;
    ctx.fill();
    ctx.strokeStyle = "#fff9f1";
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.fillStyle = "#fff9f1";
    ctx.font = `700 10.5px ${FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(p.label, px, py + 0.5);
    ctx.restore();
  }
}

function buildBaseCanvas(): HTMLCanvasElement {
  const base = document.createElement("canvas");
  base.width = W;
  base.height = H;
  const ctx = base.getContext("2d");
  if (!ctx) return base;

  ctx.fillStyle = "#efeae0";
  ctx.fillRect(0, 0, W, H);

  ctx.strokeStyle = "rgba(31,41,51,0.045)";
  ctx.lineWidth = 1;
  for (let x = -120; x <= 120; x += 20) {
    ctx.beginPath();
    ctx.moveTo(mapX(x), 0);
    ctx.lineTo(mapX(x), H);
    ctx.stroke();
  }
  for (let y = -100; y <= 100; y += 20) {
    ctx.beginPath();
    ctx.moveTo(0, mapY(y));
    ctx.lineTo(W, mapY(y));
    ctx.stroke();
  }

  drawRoadsAndGrounds(ctx);
  drawFence(ctx);
  drawTrack(ctx);
  drawBasketball(ctx);
  drawPond(ctx);
  drawLandmarks(ctx);
  drawBuildings(ctx);
  drawBridgesAndAnnex(ctx);
  drawActivityPins(ctx);

  const border = ctx.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.78);
  border.addColorStop(0, "rgba(31,41,51,0)");
  border.addColorStop(1, "rgba(31,41,51,0.12)");
  ctx.fillStyle = border;
  ctx.fillRect(0, 0, W, H);

  return base;
}

export class MinimapRenderer {
  private base: HTMLCanvasElement | null = null;

  draw(canvas: HTMLCanvasElement | null, state: MinimapState): void {
    if (!canvas) return;
    if (!this.base) this.base = buildBaseCanvas();
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(this.base, 0, 0);

    if (state.checkins) {
      for (const dot of state.checkins) {
        const dx = mapX(dot.x);
        const dy = mapY(dot.y);
        ctx.beginPath();
        ctx.arc(dx, dy, dot.visited ? 4.5 : 5.5, 0, Math.PI * 2);
        ctx.fillStyle = dot.visited ? "rgba(42,148,100,0.92)" : "rgba(244,186,58,0.9)";
        ctx.fill();
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }
    }

    if (state.ballPos) {
      const bx = mapX(state.ballPos[0]);
      const by = mapY(state.ballPos[1]);
      ctx.beginPath();
      ctx.arc(bx, by, 5.2, 0, Math.PI * 2);
      ctx.fillStyle = "#ffffff";
      ctx.fill();
      ctx.strokeStyle = "#181d24";
      ctx.lineWidth = 1.8;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(bx, by, 1.9, 0, Math.PI * 2);
      ctx.fillStyle = "#181d24";
      ctx.fill();
    }

    const padding = 14;
    const px = Math.max(padding, Math.min(W - padding, mapX(state.x)));
    const py = Math.max(padding, Math.min(H - padding, mapY(state.y)));

    const headingX = -Math.sin(state.yaw);
    const headingY = Math.cos(state.yaw);
    const perpX = -headingY;
    const perpY = headingX;
    const markerColor = state.freeMode ? "#2f6f9f" : "#a6402b";
    const haloColor = state.freeMode ? "rgba(47,111,159,0.22)" : "rgba(166,64,43,0.22)";

    ctx.beginPath();
    ctx.arc(px, py, 17, 0, Math.PI * 2);
    ctx.fillStyle = haloColor;
    ctx.fill();

    ctx.save();
    ctx.translate(px, py);
    ctx.beginPath();
    ctx.moveTo(headingX * 27, headingY * 27);
    ctx.lineTo(headingX * 8 + perpX * 8, headingY * 8 + perpY * 8);
    ctx.lineTo(headingX * 2, headingY * 2);
    ctx.lineTo(headingX * 8 - perpX * 8, headingY * 8 - perpY * 8);
    ctx.closePath();
    ctx.fillStyle = "#1f2933";
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    ctx.stroke();
    ctx.fill();
    ctx.restore();

    ctx.beginPath();
    ctx.arc(px, py, 8.5, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.beginPath();
    ctx.arc(px, py, 5.5, 0, Math.PI * 2);
    ctx.fillStyle = markerColor;
    ctx.fill();

    if (px !== mapX(state.x) || py !== mapY(state.y)) {
      ctx.beginPath();
      ctx.arc(px, py, 13, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(255,255,255,0.85)";
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
  }
}
