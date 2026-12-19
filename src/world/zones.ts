export function resolveCampusZone(x: number, y: number): string {
  if (x < -112 || x > 108 || y < -91 || y > 93) return "校外道路";

  if (x >= -9 && x <= 7 && y >= -75 && y <= -50) return "镜面水池";

  if (x >= -2 && x <= 15 && y >= 34 && y <= 57) return "晨池 / 假山";

  if (x >= -67 && x <= -51 && y >= -58 && y <= -47) return "升旗台";

  if (x >= -22 && x <= -2 && y >= -78 && y <= 57) return "室外篮球场";

  if (y <= -70 && x >= -16 && x <= 42) return "主校门广场";

  const trackCenterX = -59;
  const trackCenterY = -12;
  const straightHalf = 37;
  const clampedY = Math.max(
    trackCenterY - straightHalf,
    Math.min(trackCenterY + straightHalf, y),
  );
  if (Math.hypot(x - trackCenterX, y - clampedY) <= 36) return "足球场与跑道";

  if (x >= -90 && x <= -14 && y >= 61 && y <= 90) return "艺体馆 / 食堂";

  if (x >= 12 && x <= 92 && y >= -74 && y <= -52) return "麓山楼（办公楼）";

  if (x >= 12 && x <= 66 && y >= -40 && y <= -22) return "麓辩楼";

  if (x >= 12 && x <= 66 && y >= -15 && y <= 3) return "麓学楼";

  if (x >= 12 && x <= 66 && y >= 10 && y <= 28) return "麓问楼";

  if (x >= 70 && x <= 102 && y >= -8 && y <= 46) return "东配楼";

  if (x >= 68 && x <= 98 && y >= -50 && y <= -12) return "鹿苑花园";

  if (x >= -110 && x <= -92 && y >= 47 && y <= 60) return "垃圾站";

  if (x >= 12 && x <= 74 && y >= -54 && y <= 90) return "教学楼群 / 连廊";

  return "校园中轴广场";
}
