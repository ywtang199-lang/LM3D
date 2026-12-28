const TEACHING_WINGS: ReadonlyArray<{ s: number; name: string }> = [
  { s: -37.75, name: "麓学楼（2#）" },
  { s: -12.75, name: "麓问楼（3#）" },
  { s: 12.25, name: "麓思楼（4#）" },
  { s: 37.25, name: "麓辨楼（5#）" },
];

const WING_MAIN_MIN_X = 19.8;
const WING_MAIN_MAX_X = 72.5;
const WING_MAIN_SOUTH_OFFSET = -2.37;
const WING_MAIN_NORTH_OFFSET = 15.75;
const WING_RAMP_MIN_X = 14.76;
const WING_RAMP_MAX_X = 19.8;
const WING_RAMP_MIN_OFFSET = 1.0;
const WING_RAMP_MAX_OFFSET = 3.8;

export function resolveCampusZone(x: number, y: number): string {
  if (x < -112 || x > 116 || y < -91 || y > 93) return "校外道路";

  if (x >= -6 && x <= 9 && y >= -75 && y <= -50) return "镜面水池";

  if (x >= -2 && x <= 12 && y >= 34 && y <= 57) return "晨池 / 假山";

  if (x >= -67 && x <= -51 && y >= -58 && y <= -47) return "升旗台";

  // Contract §1.4: 7# grand stairs (X -75.20..-64.80, Y 59.33..63.05) and east ramp
  // (X -64..-38.10, Y 60.25..63.05) must win before the track-oval radius test.
  if (x >= -75.2 && x <= -64.8 && y >= 59.33 && y <= 63.05) {
    return "麓行楼（7# 体育馆 / 食堂）";
  }
  if (x >= -64.0 && x <= -38.1 && y >= 60.25 && y <= 63.05) {
    return "麓行楼（7# 体育馆 / 食堂）";
  }

  // Contract §1.4: continuous basketball strip X -23.20..-7.20, Y -76..54.
  if (x >= -23.2 && x <= -7.2 && y >= -76.0 && y <= 54.0) return "室外篮球场";

  if (y <= -70 && x >= -16 && x <= 48) return "主校门广场";

  const trackCenterX = -59;
  const trackCenterY = -12;
  const straightHalf = 37;
  const clampedY = Math.max(
    trackCenterY - straightHalf,
    Math.min(trackCenterY + straightHalf, y),
  );
  if (Math.hypot(x - trackCenterX, y - clampedY) <= 36) return "足球场与跑道";

  if (x >= -10 && x <= 14 && y >= 81 && y <= 92) return "后门";

  if ((x >= 104 && x <= 113 && y >= -84 && y <= 89) || (x >= -10 && x <= 113 && y >= 81 && y <= 89)) {
    return "环校后勤道";
  }

  if (x >= -90 && x <= -14 && y >= 61 && y <= 90) return "麓行楼（7# 体育馆 / 食堂）";

  if (x >= 20 && x <= 98 && y >= -74 && y <= -52) return "麓山楼（1# 办公楼）";

  // Contract §1.4: four teaching wings share X19.80..72.50, Y S-2.37..S+15.75 plus the
  // west ramp X14.76..19.80, v=Y-S in 1..3.80 for 2#..5#.
  for (const wing of TEACHING_WINGS) {
    if (
      x >= WING_MAIN_MIN_X &&
      x <= WING_MAIN_MAX_X &&
      y >= wing.s + WING_MAIN_SOUTH_OFFSET &&
      y <= wing.s + WING_MAIN_NORTH_OFFSET
    ) {
      return wing.name;
    }
    if (
      x >= WING_RAMP_MIN_X &&
      x <= WING_RAMP_MAX_X &&
      y >= wing.s + WING_RAMP_MIN_OFFSET &&
      y <= wing.s + WING_RAMP_MAX_OFFSET
    ) {
      return wing.name;
    }
  }

  if (x >= 20 && x <= 92 && y >= 62 && y <= 82) return "麓知楼（6# 寝室楼）";

  // Contract §1.4: 5# East Annex (X80..96, Y45..53) takes precedence over 8#.
  if (x >= 80.0 && x <= 96.0 && y >= 45.0 && y <= 53.0) return "麓辨楼附楼（5# 东）";

  // Contract §1.4: two 8# branch bridges X76.70..80, Y17.50..20.50 / 24.50..27.50.
  if (
    x >= 76.7 &&
    x <= 80.0 &&
    ((y >= 17.5 && y <= 20.5) || (y >= 24.5 && y <= 27.5))
  ) {
    return "麓艺楼（8# 艺术馆 / 报告厅）";
  }

  if (x >= 78 && x <= 110 && y >= -8 && y <= 46) return "麓艺楼（8# 艺术馆 / 报告厅）";

  if (x >= 76 && x <= 106 && y >= -50 && y <= -12) return "鹿苑花园";

  if (x >= -110 && x <= -92 && y >= 47 && y <= 60) return "垃圾站";

  if (x >= 12 && x <= 21 && y >= -54 && y <= 66) return "林荫主干道";

  // Contract §1.4: main east 2F bridge X72.50..76.70, Y-54..64.50 wins over generic campus.
  if (x >= 72.5 && x <= 76.7 && y >= -54.0 && y <= 64.5) return "东侧二层连廊";

  if (x >= 20 && x <= 82 && y >= -54 && y <= 90) return "教学楼群 / 连廊";

  return "校园中轴广场";
}
