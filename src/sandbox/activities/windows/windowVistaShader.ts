import {
  Engine,
  ShaderMaterial,
  Vector2,
  Vector3,
  type Scene,
} from "@babylonjs/core";
import type { ResourceScope } from "../../../kernel/contracts";
import type { WindowWallGroup } from "./windowRegistry";

const VISTA_VERTEX_SRC = `
precision highp float;
attribute vec3 position;
attribute vec2 uv;
uniform mat4 world;
uniform mat4 worldViewProjection;
varying vec3 vWorldPos;
varying vec2 vUv;
void main(void) {
  vec4 wp = world * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  vUv = uv;
  gl_Position = worldViewProjection * vec4(position, 1.0);
}
`;

/**
 * Pure analytical 5-layer outdoor depth-parallax portal shader (0 textures).
 * WebGL1/WebGL2 safe: compile-time constant int loops, no fwidth(), highp float.
 */
const VISTA_FRAGMENT_SRC = `
precision highp float;

varying vec3 vWorldPos;
varying vec2 vUv;

uniform vec3 uCameraPos;
uniform vec3 uRight;
uniform vec3 uUp;
uniform vec3 uOutward;
uniform vec3 uWallOrigin;
uniform vec2 uPaneSize;
uniform vec3 uMullionLayout; // x: verticalCols (1|2|3), y: transomRatioY, z: glassStrength (0|1)
uniform float uMullionSplit; // normalized offset from pane center when verticalCols == 3
uniform float uTime;
uniform vec2 uMoodMix;       // x: sunsetWeight, y: duskWeight
uniform float uRain;         // 0..1 overcast rain shift
uniform float uVistaProfile; // 0=2F courtyard, 1=1F walkway, 2=2F gym high, 3=2F art garden, 4=dorm balcony
uniform float uVistaSeed;

float hash21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float valueNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm4(vec2 p) {
  float sum = 0.0;
  float amp = 0.5;
  mat2 rot = mat2(1.6, 1.2, -1.2, 1.6);
  for (int i = 0; i < 4; i++) {
    sum += amp * valueNoise(p);
    p = rot * p + vec2(1.7, 9.2);
    amp *= 0.5;
  }
  return sum;
}

float fbm3(vec2 p) {
  float sum = 0.0;
  float amp = 0.52;
  mat2 rot = mat2(1.5, 1.1, -1.1, 1.5);
  for (int i = 0; i < 3; i++) {
    sum += amp * valueNoise(p);
    p = rot * p + vec2(3.1, 7.4);
    amp *= 0.48;
  }
  return sum;
}

float sdRoundedBox(vec2 p, vec2 b, float r) {
  vec2 q = abs(p) - b + vec2(r);
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

// ---------- Layer 1: Sky, Cumulus Clouds & Sun Halo (z = inf) ----------
vec3 evalSky(float vRight, float vUp, float vOut, float sunsetW, float duskW, float rainW) {
  float morningW = max(0.0, 1.0 - sunsetW - duskW);
  float elev = clamp(vUp, -0.35, 1.0);
  float t = pow(clamp(elev * 1.15 + 0.06, 0.0, 1.0), 0.62);

  // Calibrated to match atmosphere.ts + ACES tonemapping cleanly without washing out
  vec3 zMorn = vec3(0.07, 0.27, 0.72);
  vec3 mMorn = vec3(0.24, 0.56, 0.90);
  vec3 hMorn = vec3(0.56, 0.80, 0.96);

  vec3 zSun  = vec3(0.11, 0.14, 0.36);
  vec3 mSun  = vec3(0.72, 0.34, 0.36);
  vec3 hSun  = vec3(1.02, 0.62, 0.28);

  vec3 zDusk = vec3(0.02, 0.05, 0.17);
  vec3 mDusk = vec3(0.07, 0.13, 0.31);
  vec3 hDusk = vec3(0.24, 0.23, 0.35);

  vec3 zenith  = zMorn * morningW + zSun * sunsetW + zDusk * duskW;
  vec3 mid     = mMorn * morningW + mSun * sunsetW + mDusk * duskW;
  vec3 horizon = hMorn * morningW + hSun * sunsetW + hDusk * duskW;

  // Misty Xiangjiang overcast shift when classroom rain is active
  vec3 rainZenith  = vec3(0.19, 0.27, 0.36);
  vec3 rainMid     = vec3(0.32, 0.40, 0.48);
  vec3 rainHorizon = vec3(0.49, 0.56, 0.64);
  zenith  = mix(zenith,  rainZenith,  rainW * 0.88);
  mid     = mix(mid,     rainMid,     rainW * 0.86);
  horizon = mix(horizon, rainHorizon, rainW * 0.82);

  vec3 col = mix(horizon, mid, smoothstep(0.0, 0.44, t));
  col = mix(col, zenith, smoothstep(0.30, 1.0, t));

  // Subtle below-horizon ground haze
  vec3 belowCol = mix(vec3(0.36, 0.42, 0.46), vec3(0.22, 0.18, 0.24), sunsetW);
  belowCol = mix(belowCol, vec3(0.05, 0.07, 0.13), duskW);
  belowCol = mix(belowCol, vec3(0.26, 0.31, 0.35), rainW * 0.7);
  col = mix(col, belowCol, smoothstep(0.0, -0.22, elev));

  // Soft directional sun glow in the upper off-center sky
  vec2 sunAngle = normalize(vec2(0.36 + 0.14 * sin(uVistaSeed), mix(0.34, 0.12, sunsetW)));
  vec3 sunDir = normalize(vec3(sunAngle.x, sunAngle.y, 0.88));
  vec3 rayDir = normalize(vec3(vRight, vUp, vOut));
  float sunCos = max(dot(rayDir, sunDir), 0.0);
  float sunVis = (1.0 - rainW * 0.92) * smoothstep(-0.05, 0.10, elev);
  vec3 sunCol = mix(vec3(1.0, 0.94, 0.78), vec3(1.0, 0.68, 0.30), sunsetW);
  sunCol = mix(sunCol, vec3(0.75, 0.48, 0.32), duskW);
  float glowStrength = morningW * 0.56 + sunsetW * 1.15 + duskW * 0.22;
  float halo = pow(sunCos, 6.0) * 0.28 + pow(sunCos, 38.0) * 0.46;
  col += sunCol * glowStrength * halo * sunVis;

  // 4-octave drifting sunlit cumulus clouds
  if (elev > -0.02) {
    float hPlane = max(elev + 0.20, 0.12);
    vec2 cloudUv = vec2(vRight, elev) / hPlane * 1.35 + vec2(uVistaSeed * 2.1, uVistaSeed * 0.7);
    float drift = uTime * (0.022 + rainW * 0.018);
    vec2 q = cloudUv * 1.08 + vec2(drift, drift * 0.25);
    float warp = fbm4(cloudUv * 0.62 + vec2(drift * 0.45, -drift * 0.22));
    float base = fbm4(q + warp * 0.44);
    float detail = fbm3(q * 2.35 - vec2(drift * 0.55, drift * 0.35));
    float n = base * 0.76 + detail * 0.24;

    float threshLo = mix(0.47, 0.30, rainW);
    float threshHi = mix(0.74, 0.62, rainW);
    float cover = smoothstep(threshLo, threshHi, n) * smoothstep(-0.01, 0.11, elev);
    float cloudAmt = morningW * 0.80 + sunsetW * 0.88 + duskW * 0.52;
    cover *= mix(cloudAmt, 0.94, rainW);

    float crown = smoothstep(0.46, 0.78, base + (detail - 0.5) * 0.34);
    vec3 cLit = vec3(1.0, 0.99, 0.96) * morningW + vec3(1.02, 0.74, 0.46) * sunsetW + vec3(0.24, 0.27, 0.40) * duskW;
    vec3 cShd = vec3(0.56, 0.70, 0.86) * morningW + vec3(0.38, 0.28, 0.40) * sunsetW + vec3(0.08, 0.10, 0.19) * duskW;
    cLit = mix(cLit, vec3(0.58, 0.63, 0.68), rainW * 0.88);
    cShd = mix(cShd, vec3(0.28, 0.33, 0.39), rainW * 0.90);

    vec3 cloudCol = mix(cShd, cLit, clamp(0.42 + 0.42 * crown + 0.22 * pow(sunCos, 2.0), 0.0, 1.05));
    cloudCol += sunCol * (1.0 - rainW) * 0.18 * pow(sunCos, 5.0) * (1.0 - duskW);
    col = mix(col, cloudCol, clamp(cover, 0.0, 0.88));
  }

  // Delicate twilight stars at dusk
  if (duskW > 0.05 && rainW < 0.85 && elev > 0.08) {
    vec2 starGrid = vec2(vRight / max(vOut, 0.25), elev) * 46.0 + vec2(uVistaSeed * 3.0, 1.4);
    vec2 cell = floor(starGrid);
    vec2 gv = fract(starGrid) - 0.5;
    float r = hash21(cell);
    float twinkle = 0.72 + 0.28 * sin(uTime * 2.1 + r * 40.0);
    float star = step(0.968, r) * smoothstep(0.18, 0.02, length(gv)) * twinkle;
    col += vec3(0.84, 0.90, 1.0) * star * duskW * (1.0 - rainW) * smoothstep(0.08, 0.28, elev) * 0.72;
  }

  return col;
}

// ---------- Layer 2: Distant Yuelu/Meixihu Hills & Lakeside Skyline (z = 55m) ----------
vec4 evalSkylineLayer(vec2 p55, float sunsetW, float duskW, float rainW, float horizonShift) {
  float x = p55.x + uVistaSeed * 19.0;
  float y = p55.y - horizonShift;

  vec3 fogBase = mix(vec3(0.58, 0.78, 0.93), vec3(0.86, 0.60, 0.46), sunsetW);
  fogBase = mix(fogBase, vec3(0.17, 0.22, 0.36), duskW);
  fogBase = mix(fogBase, vec3(0.45, 0.52, 0.59), rainW * 0.85);

  vec3 outCol = vec3(0.0);
  float alpha = 0.0;

  // Far gentle Yuelu/Meixihu ridge
  float hillFar = 5.6 + sin(x * 0.032 + 0.7) * 3.4 + sin(x * 0.075 - 1.2) * 1.6 + (fbm3(vec2(x * 0.028, 1.3)) - 0.5) * 4.2;
  if (y < hillFar) {
    float mask = smoothstep(hillFar + 0.45, hillFar - 0.45, y);
    vec3 hCol = mix(vec3(0.32, 0.48, 0.62), vec3(0.42, 0.31, 0.40), sunsetW);
    hCol = mix(hCol, vec3(0.07, 0.11, 0.22), duskW);
    hCol = mix(hCol, fogBase, 0.50 + 0.16 * rainW);
    outCol = hCol;
    alpha = mask;
  }

  // Stepped lakeside residential towers (varied silhouette with open lakeside sky gaps)
  float slotW = 9.2;
  float slotId = floor(x / slotW);
  float localX = x - (slotId + 0.5) * slotW;
  float seed = hash21(vec2(slotId, 7.13));
  float exists = step(0.36, seed);
  float tw = 3.4 + hash21(vec2(slotId, 11.4)) * 2.8;
  float th = 5.6 + pow(hash21(vec2(slotId, 2.7)), 1.35) * 9.6;
  // Architectural setback crown on taller towers
  float crownW = tw * 0.58;
  float crownH = th + 1.4 + hash21(vec2(slotId, 19.2)) * 1.6;
  float inMain = step(abs(localX), tw * 0.5) * step(y, th);
  float inCrown = step(abs(localX), crownW * 0.5) * step(y, crownH) * step(0.42, seed);
  float bMask = max(inMain, inCrown) * exists;

  if (bMask > 0.01) {
    // Subtle sunlit side face vs cool shaded face
    float sideLit = smoothstep(-tw * 0.15, tw * 0.5, localX);
    vec3 bDay = mix(vec3(0.40, 0.50, 0.62), vec3(0.64, 0.70, 0.76), sideLit);
    vec3 bSun = mix(vec3(0.36, 0.28, 0.38), vec3(0.84, 0.56, 0.40), sideLit);
    vec3 bDusk = mix(vec3(0.06, 0.09, 0.18), vec3(0.11, 0.15, 0.26), sideLit);
    vec3 bCol = mix(bDay, bSun, sunsetW);
    bCol = mix(bCol, bDusk, duskW);
    bCol = mix(bCol, fogBase, 0.36 + 0.22 * rainW);

    // Subtle glass curtain horizontal bands & dusk apartment lights
    float fx = (localX + tw * 0.5) / tw;
    float fy = y / 1.45;
    vec2 winCell = vec2(floor(fx * 5.0), floor(fy));
    vec2 winF = vec2(fract(fx * 5.0), fract(fy));
    float isWin = step(0.22, winF.x) * step(winF.x, 0.78) * step(0.28, winF.y) * step(winF.y, 0.76) * step(1.5, y) * step(y, th - 0.6);

    float wDay = smoothstep(0.0, 1.0, winF.y) * 0.07;
    bCol += vec3(0.55, 0.72, 0.90) * isWin * wDay * (1.0 - duskW);

    float litChance = hash21(vec2(slotId * 13.7 + winCell.x, winCell.y * 3.1));
    float litOn = step(0.56, litChance) * (duskW * 0.96 + sunsetW * 0.22);
    float breath = 0.88 + 0.12 * sin(uTime * 0.6 + litChance * 35.0);
    vec3 aptGlow = mix(vec3(1.0, 0.78, 0.42), vec3(1.0, 0.90, 0.68), hash21(winCell + slotId));
    bCol = mix(bCol, aptGlow * 1.18 * breath, isWin * litOn * (1.0 - rainW * 0.22));

    // Softer atmospheric fade near top base
    float aerial = smoothstep(0.0, 14.0, y);
    bCol = mix(fogBase, bCol, 0.58 + 0.30 * aerial);
    outCol = bCol;
    alpha = max(alpha, bMask);
  }

  // Soft near hillside in front of tower bases
  float hillNear = 2.6 + sin(x * 0.06 + 2.2) * 1.45 + (valueNoise(vec2(x * 0.09, 4.7)) - 0.5) * 1.6;
  if (y < hillNear) {
    float maskN = smoothstep(hillNear + 0.32, hillNear - 0.32, y);
    vec3 nCol = mix(vec3(0.24, 0.38, 0.34), vec3(0.32, 0.25, 0.29), sunsetW);
    nCol = mix(nCol, vec3(0.05, 0.08, 0.14), duskW);
    nCol = mix(nCol, fogBase, 0.30 + 0.22 * rainW);
    outCol = mix(outCol, nCol, maskN);
    alpha = max(alpha, maskN);
  }

  return vec4(outCol, alpha);
}

// ---------- Layer 3: Lushan Red-Brick Campus Wing (z = 16m) ----------
vec4 evalCampusWing(vec2 p16, float sunsetW, float duskW, float rainW) {
  float x = p16.x + uVistaSeed * 3.7;
  float y = p16.y;

  // Profile-calibrated roofline & ground elevation so building frames sky & skyline beautifully!
  // 0: 2F courtyard (classroom/office), 1: 1F walkway & arcade (canteen), 2: gym high sky, 3: art garden, 4: dorm balcony
  float roofY = 2.35;
  float floorStep = 3.2;
  float isArcade = 0.0;
  float gapCenter = 10.5;
  float gapHalf = 3.6;

  if (uVistaProfile > 0.5 && uVistaProfile < 1.5) {
    // 1F canteen: slightly taller facade relative to eye with shaded ground colonnade
    roofY = 2.65;
    floorStep = 3.4;
    isArcade = 1.0;
    gapCenter = 11.2;
    gapHalf = 3.2;
  } else if (uVistaProfile > 1.5 && uVistaProfile < 2.5) {
    // 2F gym high court windows: building sits low so sky & treetops dominate
    roofY = -0.35;
    gapCenter = 9.0;
    gapHalf = 4.5;
  } else if (uVistaProfile > 2.5 && uVistaProfile < 3.5) {
    // 2F art studio: softer stepped wing framing lush garden trees
    roofY = 1.85;
    gapCenter = 9.2;
    gapHalf = 3.9;
  } else if (uVistaProfile > 3.5) {
    // Dorm balcony: wallOrigin.y = 4.10m, eye height 1.45m => door top projects near y = -0.25m
    roofY = -0.85;
    floorStep = 2.85;
    gapCenter = 8.4;
    gapHalf = 3.1;
  }

  // Wing spans with periodic courtyard breeze gaps showing skyline & sky
  float period = 24.0;
  float pxMod = mod(x + gapCenter, period) - period * 0.5;
  float wingMaskX = smoothstep(period * 0.5 - gapHalf + 0.08, period * 0.5 - gapHalf - 0.08, abs(pxMod));
  // Architectural slight stepped gable bay variation
  float bayStep = step(abs(pxMod), 3.6) * 0.38;
  float localRoof = roofY + bayStep;

  float pitchedH = 0.52;
  float eaveY = localRoof;
  float ridgeY = localRoof + pitchedH;

  if (y > ridgeY + 0.1 || wingMaskX < 0.01) {
    return vec4(0.0);
  }

  float maskRoof = smoothstep(ridgeY + 0.08, ridgeY - 0.06, y);
  float alpha = maskRoof * wingMaskX;
  if (alpha < 0.01) return vec4(0.0);

  // Lushan terracotta red brick base
  vec3 brickDay = vec3(0.60, 0.25, 0.19);
  vec3 brickSun = vec3(0.76, 0.32, 0.20);
  vec3 brickDusk = vec3(0.14, 0.08, 0.10);
  vec3 brickCol = mix(brickDay, brickSun, sunsetW);
  brickCol = mix(brickCol, brickDusk, duskW);
  brickCol *= mix(1.0, 0.72, rainW);

  // Crisp subtle brick course masonry modulation (distance-safe)
  float rowIdx = floor(y / 0.13);
  float brickOff = mod(rowIdx, 2.0) * 0.17;
  float mortarY = smoothstep(0.06, 0.14, abs(fract(y / 0.13) - 0.5));
  float mortarX = smoothstep(0.05, 0.13, abs(fract((x + brickOff) / 0.34) - 0.5));
  float mortar = max(mortarY, mortarX);
  float brickVar = (hash21(vec2(floor((x + brickOff) / 0.34), rowIdx)) - 0.5) * 0.10;
  brickCol *= 1.0 + brickVar;
  vec3 mortarCol = mix(vec3(0.72, 0.67, 0.62), vec3(0.22, 0.20, 0.22), duskW);
  brickCol = mix(brickCol, mortarCol * mix(1.0, 0.78, rainW), mortar * 0.22);

  // Ivory-cream limestone cornices & floor string-courses
  vec3 stoneCol = mix(vec3(0.84, 0.80, 0.74), vec3(0.92, 0.75, 0.58), sunsetW);
  stoneCol = mix(stoneCol, vec3(0.20, 0.22, 0.29), duskW);
  stoneCol *= mix(1.0, 0.78, rainW);

  float topBand = step(eaveY - 0.28, y) * step(y, eaveY + 0.04);
  float floorLocalY = mod(eaveY - y, floorStep);
  float stringBand = step(floorLocalY, 0.20) * step(0.10, y - (eaveY - floorStep * 2.2));
  vec3 wallCol = mix(brickCol, stoneCol, max(topBand, stringBand * 0.88));

  // Subtle vertical pilaster strips dividing facade bays
  float bayW = 3.05;
  float bayCoord = fract((pxMod + bayW * 0.5) / bayW);
  float bayId = floor((pxMod + bayW * 0.5) / bayW);
  float pilaster = step(abs(bayCoord - 0.5), 0.5) * step(0.45, abs(bayCoord - 0.5));
  wallCol = mix(wallCol, stoneCol * 0.94, pilaster * 0.65);

  // Recessed rhythmic classroom windows with dark aluminum frames & mullions
  float floorIdx = floor((eaveY - 0.28 - y) / floorStep);
  float fyIn = (eaveY - 0.28 - y) - floorIdx * floorStep;
  float inWinZone = step(y, eaveY - 0.42) * step(floorIdx, 2.5);
  vec2 wPos = vec2((bayCoord - 0.5) * bayW, fyIn - floorStep * 0.48);
  vec2 wHalf = vec2(0.82, 0.76);
  float dWin = sdRoundedBox(wPos, wHalf, 0.02);

  if (dWin < 0.08 && inWinZone > 0.5) {
    // Ivory stone sill & lintel trim
    float isFrame = step(dWin, 0.07) * step(0.0, dWin);
    if (isFrame > 0.5) {
      vec3 frameTint = wPos.y > 0.5 ? stoneCol * 1.04 : mix(vec3(0.24, 0.26, 0.30), vec3(0.12, 0.14, 0.19), duskW);
      wallCol = mix(wallCol, frameTint, 0.92);
    }
    if (dWin < 0.0) {
      // Dark interior classroom glass reflection during day (brighter sky bounce toward top)
      float paneGrad = clamp((wPos.y + wHalf.y) / (wHalf.y * 2.0), 0.0, 1.0);
      vec3 gDay = mix(vec3(0.24, 0.38, 0.54), vec3(0.10, 0.15, 0.22), paneGrad);
      vec3 gSun = mix(vec3(0.68, 0.44, 0.30), vec3(0.18, 0.14, 0.18), paneGrad);
      vec3 gDusk = vec3(0.05, 0.07, 0.13);
      vec3 glassCol = mix(gDay, gSun, sunsetW);
      glassCol = mix(glassCol, gDusk, duskW);

      // Evening warm study room glow at dusk (and cozy trickle at sunset)
      float litHash = hash21(vec2(bayId * 7.3 + floorIdx * 19.1, uVistaSeed * 3.7));
      float litOn = step(0.40, litHash) * (duskW * 0.98 + sunsetW * 0.28);
      vec3 studyWarm = mix(vec3(1.0, 0.72, 0.34), vec3(1.0, 0.85, 0.56), hash21(vec2(bayId, floorIdx)));
      float ceilingGlow = 0.65 + 0.35 * smoothstep(0.4, -0.5, wPos.y);
      glassCol = mix(glassCol, studyWarm * (1.05 * ceilingGlow), litOn * (1.0 - rainW * 0.15));

      // Crisp dark cross mullions inside distant window
      float vMul = step(abs(wPos.x), 0.045);
      float hMul = step(abs(wPos.y + 0.26), 0.042);
      float mulMask = max(vMul, hMul);
      vec3 mulCol = mix(vec3(0.14, 0.16, 0.19), vec3(0.06, 0.07, 0.10), duskW);
      glassCol = mix(glassCol, mulCol, mulMask);

      // Inner top lintel overhang shadow
      glassCol *= smoothstep(-0.76, -0.52, wPos.y) * 0.35 + 0.65;
      wallCol = glassCol;
    }
  }

  // Ground-floor shaded colonnade arcade for 1F canteen view
  if (isArcade > 0.5 && y < eaveY - floorStep * 1.15) {
    float archX = (bayCoord - 0.5) * bayW;
    float archTop = eaveY - floorStep * 1.38;
    float inArch = step(abs(archX), 0.96) * step(y, archTop);
    if (inArch > 0.5) {
      vec3 shadeArch = mix(vec3(0.16, 0.17, 0.18), vec3(0.05, 0.06, 0.10), duskW);
      // Warm distant corridor sconce glow at dusk
      shadeArch += vec3(0.48, 0.32, 0.16) * duskW * smoothstep(0.95, 0.0, abs(archX)) * 0.55;
      wallCol = shadeArch;
    }
  }

  // Pitched grey-blue tiled campus roofline above cornice eave
  if (y > eaveY) {
    float roofT = clamp((y - eaveY) / pitchedH, 0.0, 1.0);
    vec3 roofDay = mix(vec3(0.24, 0.30, 0.38), vec3(0.34, 0.41, 0.50), roofT);
    vec3 roofSun = mix(vec3(0.26, 0.22, 0.30), vec3(0.56, 0.36, 0.32), roofT);
    vec3 roofDusk = mix(vec3(0.06, 0.08, 0.15), vec3(0.10, 0.13, 0.22), roofT);
    vec3 roofCol = mix(roofDay, roofSun, sunsetW);
    roofCol = mix(roofCol, roofDusk, duskW);
    // Subtle tile ribs
    roofCol *= 0.92 + 0.08 * sin(x * 16.0);
    wallCol = roofCol;
  }

  // Subtle aerial distance softening & overcast rain mist
  vec3 hazeCol = mix(vec3(0.62, 0.78, 0.92), vec3(0.86, 0.58, 0.40), sunsetW);
  hazeCol = mix(hazeCol, vec3(0.14, 0.18, 0.30), duskW);
  hazeCol = mix(hazeCol, vec3(0.46, 0.53, 0.60), rainW * 0.85);
  wallCol = mix(wallCol, hazeCol, 0.08 + 0.22 * rainW);

  return vec4(wallCol, alpha);
}

// ---------- Layer 4: Near Wind-Swaying Camphor Tree Canopy (z = 4.8m) ----------
float treeCrownField(vec2 p, vec2 c, vec2 rad, float phase) {
  float swayAmp = 0.045 + uRain * 0.035;
  float freq = 1.35 + uRain * 0.45;
  vec2 sp = p - c - vec2(sin(uTime * freq + phase) * swayAmp, cos(uTime * freq * 0.78 + phase * 1.4) * swayAmp * 0.42);
  vec2 q = sp / rad;
  float d = length(q);
  float edgeNoise = (fbm3(sp * 3.1 + vec2(phase * 1.7, phase * 0.9)) - 0.5) * 0.52;
  return 1.0 - (d + edgeNoise);
}

vec4 evalCamphorCanopy(vec2 p48, float sunsetW, float duskW, float rainW) {
  float x = p48.x + uVistaSeed * 1.3;
  float y = p48.y;

  // Profile-calibrated canopy height & placement so trees frame windows gracefully
  float baseY = -1.6;
  float treePeriod = 6.4;
  float crownScale = 1.0;
  float isArt = step(2.5, uVistaProfile) * step(uVistaProfile, 3.5);

  if (uVistaProfile > 0.5 && uVistaProfile < 1.5) {
    // 1F canteen: richer lower foliage + visible trunks
    baseY = -1.25;
    treePeriod = 5.8;
    crownScale = 1.12;
  } else if (uVistaProfile > 1.5 && uVistaProfile < 2.5) {
    // 2F gym: just airy treetops grazing bottom window edge
    baseY = -2.35;
    treePeriod = 6.2;
    crownScale = 0.88;
  } else if (uVistaProfile > 2.5 && uVistaProfile < 3.5) {
    // 2F art studio: lush camphor & warm ginkgo garden framing
    baseY = -1.35;
    treePeriod = 5.2;
    crownScale = 1.10;
  } else if (uVistaProfile > 3.5) {
    // Dorm balcony: tops peeking above railing line
    baseY = -3.65;
    treePeriod = 5.0;
    crownScale = 1.25;
  }

  float tId = floor(x / treePeriod);
  float tx = x - (tId + 0.5) * treePeriod;
  float seed = hash21(vec2(tId, 5.17 + uVistaSeed));
  // Keep occasional airy openings for unobstructed architectural sightlines
  if (seed < 0.22) return vec4(0.0);

  float offX = (seed - 0.5) * 1.25;
  float hOff = (hash21(vec2(tId, 9.4)) - 0.5) * 0.45;
  vec2 lp = vec2(tx - offX, y - (baseY + hOff));

  // Bark trunk visible underneath lower crown (especially canteen 1F)
  float trunkSway = sin(uTime * 1.0 + seed * 10.0) * 0.015 * clamp(lp.y + 1.5, 0.0, 2.0);
  float inTrunk = step(abs(lp.x - trunkSway), 0.13) * step(lp.y, 0.35) * step(-3.2, lp.y);

  // Branch forks peeking inside canopy gap
  float bLeft = step(abs((lp.x - lp.y * 0.52)), 0.055) * step(-0.2, lp.y) * step(lp.y, 0.9);
  float bRight = step(abs((lp.x + lp.y * 0.48)), 0.050) * step(-0.1, lp.y) * step(lp.y, 0.85);
  float woodMask = max(inTrunk, max(bLeft, bRight));

  // Layered camphor foliage puffs
  float p0 = seed * 6.2831;
  float f1 = treeCrownField(lp, vec2(-0.68, 0.55) * crownScale, vec2(0.95, 0.72) * crownScale, p0);
  float f2 = treeCrownField(lp, vec2(0.62, 0.62) * crownScale, vec2(1.02, 0.76) * crownScale, p0 + 1.8);
  float f3 = treeCrownField(lp, vec2(0.02, 1.08) * crownScale, vec2(0.92, 0.68) * crownScale, p0 + 3.4);
  float f4 = treeCrownField(lp, vec2(-0.15, 0.25) * crownScale, vec2(1.22, 0.72) * crownScale, p0 + 4.9);

  float field = max(max(f1, f2), max(f3, f4));
  float leafAlpha = smoothstep(0.05, 0.095, field);

  if (leafAlpha < 0.01 && woodMask < 0.01) return vec4(0.0);

  vec3 woodCol = mix(vec3(0.20, 0.16, 0.13), vec3(0.07, 0.06, 0.07), duskW);

  // Multi-tone sunlit camphor foliage shading (+ crisp leaf-clump detail & art studio ginkgo accents)
  float leafDetail = fbm3(lp * 7.2 + vec2(seed * 5.0, 2.3));
  float clump = smoothstep(0.36, 0.68, fbm3(lp * 12.5 + vec2(seed * 3.1, seed * 1.7)));
  float sunTop = clamp(
    (lp.y + 0.35) / (1.85 * crownScale) + (leafDetail - 0.5) * 0.42 + (clump - 0.5) * 0.28 + (lp.x * 0.18),
    0.0,
    1.0
  );
  float rimLight = smoothstep(0.02, 0.26, field) * (1.0 - smoothstep(0.26, 0.58, field));

  vec3 deepDay   = vec3(0.09, 0.23, 0.12);
  vec3 midDay    = vec3(0.18, 0.40, 0.18);
  vec3 tipDay    = vec3(0.42, 0.62, 0.24);
  vec3 ginkgoTip = vec3(0.76, 0.64, 0.18);
  float ginkgoMix = isArt * step(0.58, seed) * 0.65;
  tipDay = mix(tipDay, ginkgoTip, ginkgoMix);

  vec3 colDay = mix(deepDay, midDay, smoothstep(0.12, 0.55, sunTop));
  colDay = mix(colDay, tipDay, smoothstep(0.58, 0.96, sunTop));

  vec3 colSun = mix(vec3(0.14, 0.18, 0.12), vec3(0.36, 0.40, 0.18), sunTop);
  colSun += vec3(0.95, 0.58, 0.20) * (rimLight * 0.42 + smoothstep(0.72, 1.0, sunTop) * 0.32);

  vec3 colDusk = mix(vec3(0.03, 0.06, 0.07), vec3(0.06, 0.11, 0.12), sunTop);

  vec3 leafCol = mix(colDay, colSun, sunsetW);
  leafCol = mix(leafCol, colDusk, duskW);
  leafCol *= mix(1.0, 0.78, rainW);
  // Subtle damp sky-cool bounce on wet foliage
  leafCol = mix(leafCol, vec3(0.20, 0.28, 0.29), rainW * 0.22);

  vec3 finalCol = mix(woodCol, leafCol, leafAlpha);
  float finalAlpha = max(woodMask, leafAlpha);
  return vec4(finalCol, finalAlpha);
}

void main(void) {
  float sunsetW = clamp(uMoodMix.x, 0.0, 1.0);
  float duskW   = clamp(uMoodMix.y, 0.0, 1.0);
  float rainW   = clamp(uRain, 0.0, 1.0);

  vec3 viewRay = vWorldPos - uCameraPos;
  vec3 V = normalize(viewRay);

  float vRight = dot(V, uRight);
  float vUp    = dot(V, uUp);
  // Smooth grazing-angle guard so steep oblique views never stretch silhouettes infinitely
  float vOut   = max(dot(V, uOutward), 0.18);

  // Metric coordinate relative to shared wall anchor -> continuous vista across multiple windows!
  vec3 relWall = vWorldPos - uWallOrigin;
  vec2 wallXY  = vec2(dot(relWall, uRight), dot(relWall, uUp));
  vec2 raySlope = vec2(vRight, vUp) / vOut;

  // Layer 1: Sky & cumulus clouds (z = inf)
  vec3 col = evalSky(vRight, vUp, vOut, sunsetW, duskW, rainW);

  // Layer 2: Distant Yuelu hills & Meixihu skyline (z = 55m)
  vec2 p55 = wallXY + raySlope * 55.0;
  float skyHorizonShift = (uVistaProfile > 1.5 && uVistaProfile < 2.5) ? -1.8 : ((uVistaProfile > 3.5) ? -4.2 : 0.0);
  vec4 skyline = evalSkylineLayer(p55, sunsetW, duskW, rainW, skyHorizonShift);
  col = mix(col, skyline.rgb, skyline.a);

  // Layer 3: Midground Lushan red-brick campus wing (z = 16m)
  vec2 p16 = wallXY + raySlope * 16.0;
  vec4 wing = evalCampusWing(p16, sunsetW, duskW, rainW);
  col = mix(col, wing.rgb, wing.a);

  // Layer 4: Near wind-swaying camphor tree canopy (z = 4.8m)
  vec2 p48 = wallXY + raySlope * 4.8;
  vec4 canopy = evalCamphorCanopy(p48, sunsetW, duskW, rainW);
  col = mix(col, canopy.rgb, canopy.a);

  // Layer 5: Physical glass Fresnel reflection, subtle diagonal sheen & deep reveal/mullion AO
  float glassStr = uMullionLayout.z;
  if (glassStr > 0.001) {
    float ndv = clamp(dot(-V, uOutward), 0.0, 1.0);
    float fresnel = 0.04 + 0.34 * pow(1.0 - ndv, 4.2);
    vec3 reflSky = mix(vec3(0.72, 0.85, 0.98), vec3(1.0, 0.72, 0.44), sunsetW);
    reflSky = mix(reflSky, vec3(0.18, 0.24, 0.42), duskW);
    reflSky = mix(reflSky, vec3(0.56, 0.62, 0.68), rainW * 0.75);
    // Restrained warm interior fluorescent hint
    vec3 interiorHint = mix(vec3(0.95, 0.94, 0.88), vec3(1.0, 0.88, 0.68), duskW) * 0.14;
    col = mix(col, reflSky * 0.88 + interiorHint, fresnel * 0.48 * glassStr);

    // Subtle shifting diagonal clearcoat glass sheen
    float diag = vUv.x * 0.85 + vUv.y * 0.55 - (vRight * 0.18);
    float bandA = smoothstep(0.14, 0.0, abs(diag - 0.52));
    float bandB = smoothstep(0.055, 0.0, abs(diag - 0.74)) * 0.62;
    vec3 sheenTint = mix(vec3(0.88, 0.95, 1.0), vec3(1.0, 0.84, 0.62), sunsetW);
    sheenTint = mix(sheenTint, vec3(0.60, 0.70, 0.90), duskW);
    col += sheenTint * (bandA + bandB) * 0.045 * (1.0 - rainW * 0.45) * glassStr;

    // Reveal cavity contact AO (0..11cm from outer perimeter frame)
    vec2 distFromEdgeM = min(vUv, 1.0 - vUv) * uPaneSize;
    float edgeDist = min(distFromEdgeM.x, distFromEdgeM.y);
    float ao = 0.62 + 0.38 * smoothstep(0.0, 0.11, edgeDist);

    // Mullion & transom contact AO (0..4.5cm beside actual hardware bars)
    float cols = uMullionLayout.x;
    if (cols > 1.5 && cols < 2.5) {
      float dxCenter = abs(vUv.x - 0.5) * uPaneSize.x;
      ao *= 0.74 + 0.26 * smoothstep(0.0, 0.055, dxCenter);
    } else if (cols > 2.5) {
      float off = uMullionSplit > 0.01 ? uMullionSplit : (1.0 / 6.0);
      float dxL = abs(vUv.x - (0.5 - off)) * uPaneSize.x;
      float dxR = abs(vUv.x - (0.5 + off)) * uPaneSize.x;
      ao *= 0.76 + 0.24 * smoothstep(0.0, 0.050, min(dxL, dxR));
    }
    if (uMullionLayout.y > 0.05) {
      float dyT = abs(vUv.y - uMullionLayout.y) * uPaneSize.y;
      ao *= 0.74 + 0.26 * smoothstep(0.0, 0.052, dyT);
    }
    col *= mix(1.0, ao, glassStr);

    // Soft cool mist condensation along edges when classroom rain is active
    if (rainW > 0.01) {
      float edgeMist = (1.0 - smoothstep(0.0, 0.26, edgeDist)) * 0.26 * rainW;
      col = mix(col, vec3(0.58, 0.66, 0.74), edgeMist * glassStr);
    }
  }

  gl_FragColor = vec4(col, 1.0);
}
`;

const SHAFT_VERTEX_SRC = `
precision highp float;
attribute vec3 position;
attribute vec3 normal;
attribute vec2 uv;
uniform mat4 world;
uniform mat4 worldViewProjection;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;
varying vec2 vUv;
void main(void) {
  vec4 wp = world * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  vWorldNormal = normalize(mat3(world) * normal);
  vUv = uv;
  gl_Position = worldViewProjection * vec4(position, 1.0);
}
`;

const SHAFT_FRAGMENT_SRC = `
precision highp float;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;
varying vec2 vUv;
uniform vec3 uCameraPos;
uniform vec2 uMoodMix; // x: sunsetWeight, y: duskWeight
uniform float uRain;   // 0..1

void main(void) {
  float sunsetW = clamp(uMoodMix.x, 0.0, 1.0);
  float duskW   = clamp(uMoodMix.y, 0.0, 1.0);
  float morningW = max(0.0, 1.0 - sunsetW - duskW);

  // Smooth fade on all four edges (vUv.x across width, vUv.y along shaft travel into room)
  float edgeX = smoothstep(0.0, 0.28, vUv.x) * smoothstep(1.0, 0.72, vUv.x);
  float edgeNear = smoothstep(0.0, 0.16, vUv.y);
  float edgeFar  = pow(smoothstep(1.0, 0.04, vUv.y), 1.45);
  float uvFade = edgeX * edgeNear * edgeFar;

  // Grazing-angle fade so thin ribbons vanish cleanly when viewed edge-on
  vec3 viewVec = uCameraPos - vWorldPos;
  vec3 V = normalize(viewVec + vec3(1e-5, 0.0, 0.0));
  float viewFade = pow(abs(dot(normalize(vWorldNormal), V)), 1.35);

  vec3 col = vec3(1.00, 0.96, 0.86) * morningW
           + vec3(1.00, 0.72, 0.38) * sunsetW
           + vec3(0.42, 0.56, 0.88) * duskW;

  float peakAlpha = 0.075 * morningW + 0.105 * sunsetW + 0.015 * duskW;
  float alpha = uvFade * viewFade * peakAlpha * (1.0 - 0.85 * clamp(uRain, 0.0, 1.0));
  // Engine.ALPHA_ADD uses (SRC_ALPHA, ONE), so output unpremultiplied col with alpha
  gl_FragColor = vec4(col, alpha);
}
`;

export function createWindowVistaMaterial(
  scene: Scene,
  scope: ResourceScope,
  roomId: string,
  group: WindowWallGroup,
  wallOrigin: Vector3,
  right: Vector3,
  up: Vector3,
  outward: Vector3,
): ShaderMaterial {
  const first = group.windows[0];
  const mat = new ShaderMaterial(
    `V3_WIN_VISTA_MAT_${roomId}_${group.wallId}`,
    scene,
    { vertexSource: VISTA_VERTEX_SRC, fragmentSource: VISTA_FRAGMENT_SRC },
    {
      attributes: ["position", "uv"],
      uniforms: [
        "world",
        "worldViewProjection",
        "uCameraPos",
        "uRight",
        "uUp",
        "uOutward",
        "uWallOrigin",
        "uPaneSize",
        "uMullionLayout",
        "uMullionSplit",
        "uTime",
        "uMoodMix",
        "uRain",
        "uVistaProfile",
        "uVistaSeed",
      ],
      needAlphaBlending: false,
    },
  );
  mat.backFaceCulling = false;
  mat.disableDepthWrite = false;
  mat.setVector3("uCameraPos", scene.activeCamera?.globalPosition ?? Vector3.Zero());
  mat.setVector3("uRight", right);
  mat.setVector3("uUp", up);
  mat.setVector3("uOutward", outward);
  mat.setVector3("uWallOrigin", wallOrigin);
  mat.setVector2("uPaneSize", new Vector2(first.width, first.height));
  mat.setVector3(
    "uMullionLayout",
    new Vector3(first.verticalCols, first.transomRatioY, group.glassStrength),
  );
  mat.setFloat("uMullionSplit", first.mullionSplitNorm ?? 1 / 6);
  mat.setFloat("uTime", 0);
  mat.setVector2("uMoodMix", new Vector2(0, 0));
  mat.setFloat("uRain", 0);
  mat.setFloat("uVistaProfile", group.vistaProfile);
  mat.setFloat("uVistaSeed", group.vistaSeed);

  scope.own(mat);
  return mat;
}

export function createWindowShaftMaterial(
  scene: Scene,
  scope: ResourceScope,
  roomId: string,
): ShaderMaterial {
  const mat = new ShaderMaterial(
    `V3_WIN_SHAFT_MAT_${roomId}`,
    scene,
    { vertexSource: SHAFT_VERTEX_SRC, fragmentSource: SHAFT_FRAGMENT_SRC },
    {
      attributes: ["position", "normal", "uv"],
      uniforms: [
        "world",
        "worldViewProjection",
        "uCameraPos",
        "uMoodMix",
        "uRain",
      ],
      needAlphaBlending: true,
    },
  );
  mat.backFaceCulling = false;
  mat.disableDepthWrite = true;
  mat.alphaMode = Engine.ALPHA_ADD;
  mat.setVector3("uCameraPos", scene.activeCamera?.globalPosition ?? Vector3.Zero());
  mat.setVector2("uMoodMix", new Vector2(0, 0));
  mat.setFloat("uRain", 0);

  scope.own(mat);
  return mat;
}
