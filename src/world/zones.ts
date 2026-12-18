export function resolveCampusZone(x: number, y: number): string {
  if (x < -112 || x > 108 || y < -91 || y > 93) return "校外道路";

  if (x >= -4 && x <= 17.5 && y >= -77.5 && y <= -48.5) return "镜面水池";

  if (x >= -22 && x <= -2 && y >= -78 && y <= 57) return "室外篮球场";

  if (y <= -70 && x >= -6 && x <= 42) return "主校门广场";

  if (x >= -33 && x <= -19 && y >= -24 && y <= 3) return "升旗广场";

  const trackCenterX = -59;
  const trackCenterY = -12;
  const straightHalf = 37;
  const clampedY = Math.max(
    trackCenterY - straightHalf,
    Math.min(trackCenterY + straightHalf, y),
  );
  if (Math.hypot(x - trackCenterX, y - clampedY) <= 36) return "足球场与跑道";

  if (x >= -90 && x <= -14 && y >= 61 && y <= 90) return "艺体馆";

  if (x >= 12 && x <= 92 && y >= -74 && y <= -52) return "B6 综合楼";

  if (x >= 70 && x <= 102 && y >= -8 && y <= 46) return "东配楼";

  if (x >= 68 && x <= 98 && y >= -50 && y <= -12) return "假山池塘";

  if (x >= -110 && x <= -92 && y >= 47 && y <= 60) return "垃圾站";

  if (x >= 12 && x <= 74 && y >= -54 && y <= 90) return "教学楼群 / 连廊";

  return "校园中轴广场";
}
