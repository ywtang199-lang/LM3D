export function resolveCampusZone(x: number, y: number): string {
  if (x < -112 || x > 116 || y < -91 || y > 93) return "校外道路";

  if (x >= -6 && x <= 9 && y >= -75 && y <= -50) return "镜面水池";

  if (x >= -2 && x <= 12 && y >= 34 && y <= 57) return "晨池 / 假山";

  if (x >= -67 && x <= -51 && y >= -58 && y <= -47) return "升旗台";

  if (x >= -24 && x <= -7 && y >= -78 && y <= 57) return "室外篮球场";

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

  if (x >= 20 && x <= 74 && y >= -40 && y <= -22) return "麓学楼（2#）";

  if (x >= 20 && x <= 74 && y >= -15 && y <= 3) return "麓问楼（3#）";

  if (x >= 20 && x <= 74 && y >= 10 && y <= 28) return "麓思楼（4#）";

  if (x >= 20 && x <= 74 && y >= 35 && y <= 53) return "麓辨楼（5#）";

  if (x >= 20 && x <= 92 && y >= 62 && y <= 82) return "麓知楼（6# 寝室楼）";

  if (x >= 78 && x <= 110 && y >= -8 && y <= 46) return "麓艺楼（8# 艺术馆 / 报告厅）";

  if (x >= 76 && x <= 106 && y >= -50 && y <= -12) return "鹿苑花园";

  if (x >= -110 && x <= -92 && y >= 47 && y <= 60) return "垃圾站";

  if (x >= 12 && x <= 21 && y >= -54 && y <= 66) return "林荫主干道";

  if (x >= 20 && x <= 82 && y >= -54 && y <= 90) return "教学楼群 / 连廊";

  return "校园中轴广场";
}
