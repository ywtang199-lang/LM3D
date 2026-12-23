# Route A · Phase 4 · Stage 1 实施方案
## Web 渲染通透感进阶 · Babylon `7.54.3` 多插件加固 · 核显稳帧

- **文档版本**：v1.0（Phase 3 终审 `PASS` 后即刻启动）
- **目标执行角色**：`Workstream A — Gemini Helium (XHigh)`（编码实施） + `Verification — Gemini Helium (Medium)`（全链路回归与实机验收）
- **严格写集边界**：**仅允许修改 `src/**` 与 `tests/**`**（外加本文档记录）。**严禁修改 `blender/**`、`assets/**`、`data/**`、`raw/**`**，8 个 GLB 与 7 个室内包 SHA-256 保持 100% 零改动。

---

## 1. 核心诊断与源码级依据（基于本地 `@babylonjs/core@7.54.3` 实测核对）

1. **多插件宏丢失与类名冲突隐患（`materialPluginManager.js:41-59`）**：
   - `MaterialPluginManager._addPlugin` 每次向同一材质挂载第 $N$ 个插件时，会新建空对象 `defineNamesFromPlugins = {}`，**仅写入最新插件**的 `MATERIALPLUGIN_<counter>` 主宏，随后遍历 `this._plugins` 调用 `collectDefines`。
   - 现有 `CampusIrradiance` 未覆写 `getClassName()`（退化为基类 `"MaterialPluginBase"`）且 `defines` 传了空对象 `{}`。一旦同一材质挂载 ≥2 个插件，前序插件若无显式永久 `true` 的 `defines` 键，其宏定义会在 `MaterialDefines` 重建时丢失。
2. **`mat.freeze()` 下动态 Uniform 更新机制（`7.54.3` 无 `externalUniforms`！）**：
   - 核查 `materialPluginManager.js:73-80, 203-228` 与 `pbrBaseMaterial.js:1703, 1938`：
     - `pbrBaseMaterial.bindForSubMesh` 在 `this.isFrozen === true` 时会跳过常规 `bindForSubMesh` 插件回调，但**每帧无条件执行 `this._callbackPluginEventHardBindForSubMesh`**。
     - `_activatePlugin` **仅在被调用当下检查 `if (plugin.registerForExtraEvents)`** 才将插件加入 `_activePluginsForExtraEvents`；而基类 `MaterialPluginBase` 构造函数会在子类字段赋值前立即执行 `if (enable) this._enable(true)`。
     - 在 `PrepareUniformBuffer` 中，若 `getUniforms()` 返回 `{ ubo: [{ name: "uXxx" }] }`（**刻意省略 `size` 与 `type`**），Babylon 会跳过将其打入冻结的 `Material` UBO，但仍执行 `this._uniformList.push(uniform.name)` 将其注册到 `Effect` 的独立 WebGL Uniform 列表！
3. **树叶远景变薄发黑与逆光死板（`pbrBlockAlbedoOpacity.js:55-76` & `pbr.fragment.js:585`）**：
   - `ALPHATEST` 的 `if (alpha < ALPHATESTVALUE) discard;` 位于 `albedoOpacityBlock` 函数内部（第 `73` 行），早于 `main()` 中的 `CUSTOM_FRAGMENT_UPDATE_ALPHA`（第 `158` 行，此时像素已被丢弃且 `alpha` 已被置为 `1.0`）。因此 **Mip Alpha 补偿必须注入在 `CUSTOM_FRAGMENT_UPDATE_ALBEDO`**（第 `55` 行，此时局部 `alpha` 已乘完 `albedoTexture.a`、全局 `varying vec2 vAlbedoUV` 在作用域内，而 `normalW` **不在**作用域内）。
   - 叶片逆光透射（SSS）与包裹漫反射依赖 `normalW`、`viewDirectionW`、`surfaceAlbedo`、`finalDiffuse`，必须注入在 `main()` 末尾合成前的 **`CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION`**（`priority = 195`，排在 `CampusIrradiance` `180` 之后）。
4. **镜面水池“硬银镜”与丢失 HDRI 环境光（`daylight.ts:249` & `pbrBaseMaterial.js:1726`）**：
   - `PBRBaseMaterial._getReflectionTexture()` 返回 `this._reflectionTexture || scene.environmentTexture`。当 `daylight.ts` 直接令 `water.reflectionTexture = mirror` 时，水体材质彻底断开了 `campus_sky.hdr` 的 IBL 漫反射辐照（`finalIrradiance`）与掠射角环境反射，且进出 `60 m / 55 m` 半径切换 `mirror / null` 时会触发 PBR 材质宏脏标记重编译。
5. **高低画质切换与核显负载瓶颈（`quality.ts:75-97` & `createScene.ts:390-421`）**：
   - `DefaultRenderingPipeline`（`CAMPUS_POSTFX`）开启后会将 `scene.autoClear = false` 且 `imageProcessingConfiguration.applyByPostProcess = true`；`SSAO2RenderingPipeline` 会开启全场景 `PrePassRenderer`（MRT 深度/法线多目标渲染）。
   - 现有 `QualityManager` 切到 `low` 时直接 `detachCamerasFromRenderPipeline` 卸下 `SSAO2` 与 `CAMPUS_POSTFX`，不仅可能遗留 `autoClear = false` / `applyByPostProcess = true` 导致色调映射与 `33³` 日光 LUT 失效或残影，而且在 `Intel UHD / Iris Xe` 核显高分屏（DPR `1.5~2.0`）默认 `high` 档下，`SSAO2 + PrePass MRT + DPR 2.0` 是造成帧时间波动的头号填充率瓶颈。

---

## 2. 四大实施模块精确技术规格

### 模块 A：修复 Babylon `7.54.3` 多插件碰撞并安全解锁树叶 `mat.freeze()`

1. **四大材质插件统一身份与永久宏契约**：
   所有插件**必须**覆写唯一 `getClassName()`，并在 `super(..., defines)` 中声明永久为 `true` 的专属标记宏：
   | 插件类名 (`getClassName()`) | `name` | `priority` | `defines`（永久 `true`） | 挂载范围 |
   | :--- | :--- | :---: | :--- | :--- |
   | `CampusIrradiance` | `"CampusIrradiance"` | `180` | `{ CAMPUS_IRRADIANCE_ATTACHED: true }` | 含有效 UV2 `campusIrradiance` 元数据的室外/室内 PBR 材质（**严禁改动既有线性 RGB GI 公式**） |
   | `FoliageWindPlugin` | `"FoliageWind"` | `190` | `{ FOLIAGE_WIND_ATTACHED: true, FOLIAGE_WIND: true }` | 仅室外 `isLeafLikeMaterial` 且 `ALPHATEST` 的叶片材质 |
   | `FoliageCanopyPlugin` | `"FoliageCanopy"` | `195` | `{ FOLIAGE_CANOPY_ATTACHED: true }` | 同上（与 `FoliageWindPlugin`、`CampusIrradiance` 同材质零冲突共存） |
   | `PondWaterPlugin` | `"PondWater"` | `198` | `{ POND_WATER_ATTACHED: true }` | 仅室外 `WATER_PBR_ENHANCED` 水体材质 |

2. **`7.54.3` 冻结材质动态 Uniform 标准写法（适用于 `FoliageWindPlugin`、`FoliageCanopyPlugin`、`PondWaterPlugin`）**：
   - **构造顺序（严格不可颠倒）**：
     ```ts
     super(material, "FoliageWind", 190, { FOLIAGE_WIND_ATTACHED: true, FOLIAGE_WIND: true }, true, false);
     this.registerForExtraEvents = true;
     this._enable(true);
     ```
   - **跳过冻结 Material UBO、仅注册 Effect Uniform**：
     ```ts
     override getUniforms(): { ubo: Array<{ name: string; size?: number; type?: string }> } {
       return {
         ubo: [{ name: "uWindTime" }, { name: "uWindAmp" }],
       };
     }
     ```
     *注：绝不传 `size` 和 `type`，避免打入 `Material` UBO 块导致与下方 GLSL `uniform` 声明重名报错！*
   - **Shader 显式声明 + `hardBindForSubMesh` 直绑 Effect**：
     - 在 `CUSTOM_VERTEX_DEFINITIONS`（或 `CUSTOM_FRAGMENT_DEFINITIONS`）中显式声明：
       ```glsl
       #ifdef FOLIAGE_WIND_ATTACHED
         uniform float uWindTime;
         uniform float uWindAmp;
       #endif
       ```
     - 删除原 `bindForSubMesh` 中的 `uniformBuffer.updateFloat(...)`，改为：
       ```ts
       override hardBindForSubMesh(
         _uniformBuffer: UniformBuffer,
         _scene: Scene,
         _engine: AbstractEngine,
         subMesh: SubMesh,
       ): void {
         const effect = subMesh.effect;
         if (!effect) return;
         effect.setFloat("uWindTime", this.state.time);
         effect.setFloat("uWindAmp", this.state.enabled ? this.state.amplitude : 0.0);
       }
       ```
   - **解锁 `loadCampus.ts` 树叶材质冻结**：
     - 在 `src/world/loadCampus.ts` 中先挂载 `attachFoliageWind(exteriorLeafMaterials, 1.0)`、`attachFoliageCanopy(exteriorLeafMaterials)` 及 `bindCampusIrradiance(mat)`，随后**移除 `if (foliageWind?.materials.has(mat)) continue;`**，让所有室外 `ALPHATEST` 树叶材质正常执行 `mat.freeze()` 并进入 `staticMaterials`！
   - **【强制 Gate 1 单步门禁】**：
     在编写 `FoliageCanopyPlugin` 与 `PondWaterPlugin` 之前，**必须先单独完成 `CampusIrradiance` + `FoliageWindPlugin` 改造并开启树叶 `mat.freeze()`**，在实机/无头浏览器验证：① `mat.isFrozen === true`；② 树冠微风顶点摆动依然连续生效；③ WebGL 控制台 `0` 编译错误 / `0` uniform 警告。确认 Gate 1 通过后再接入后两个插件。

---

### 模块 B：新增 `FoliageCanopyPlugin`（`src/systems/foliageCanopy.ts`）

1. **挂载边界与抗锯齿加固**：
   - 仅挂载到 `loadCampus.ts` 筛选出的 `exteriorLeafMaterials`（`isLeafLikeMaterial(mat)` 且非 `ALPHABLEND`）；绝不触碰建筑墙体、玻璃、水面或任何室内包材质。
   - 对挂载材质开启 `mat.enableSpecularAntiAliasing = true`（抑制远景叶片法线高光闪烁，同时确保 Babylon 自动开启 `SPECULARAA` 与 `GL_OES_standard_derivatives` 以支持 `fwidth`）。

2. **Shader 注入点 1 — 远景 Mip Alpha 补偿（防树冠远看变秃、发黑）**：
   - **注入点**：`CUSTOM_FRAGMENT_UPDATE_ALBEDO`（位于 `albedoOpacityBlock` 内 `if (alpha < ALPHATESTVALUE) discard;` **之前**；**严禁在此处引用 `normalW`**）。
   - **算法（0 额外贴图采样）**：
     ```glsl
     #if defined(FOLIAGE_CANOPY_ATTACHED) && defined(ALBEDO) && defined(ALPHATEST)
       vec2 canopyDx = dFdx(vAlbedoUV) * uCanopyParams.z;
       vec2 canopyDy = dFdy(vAlbedoUV) * uCanopyParams.z;
       float canopyFootprint = max(dot(canopyDx, canopyDx), dot(canopyDy, canopyDy));
       float canopyMip = clamp(0.5 * log2(max(canopyFootprint, 1.0)), 0.0, 4.0);
       alpha *= 1.0 + canopyMip * uCanopyParams.w;
     #endif
     ```
     其中 `uCanopyParams.z` 为贴图基准边长（默认 `256.0`），`uCanopyParams.w` 为温和 Mip 补偿系数（默认 `0.11`，4 级 Mip 最多提升 `~1.44×`，既保持树冠远景丰满度，又不会糊成方块边）。

3. **Shader 注入点 2 — 单太阳方向逆光透射 SSS + 柔和树冠包裹漫反射**：
   - **注入点**：`CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION`（`priority = 195`，`normalW`、`viewDirectionW`、`surfaceAlbedo`、`finalDiffuse`、`finalAmbient` 均已就绪；0 额外贴图采样、0 额外 Pass）。
   - **动态 Uniform（经 `hardBindForSubMesh` 更新）**：
     - `uCanopySunDir: vec3`（指向太阳的单位向量 `= -sun.direction.normalize()`）；
     - `uCanopySssColor: vec3`（叶绿素透射暖光色，随三时段插值）；
     - `uCanopyParams: vec4`（`x = sssIntensity`, `y = wrapStrength`, `z = texSize`, `w = mipAlphaBoost`）。
   - **着色公式**：
     ```glsl
     #if defined(FOLIAGE_CANOPY_ATTACHED) && !defined(UNLIT)
       if (uCanopyParams.x > 0.0001 || uCanopyParams.y > 0.0001) {
         vec3 L = normalize(uCanopySunDir);
         vec3 V = normalize(viewDirectionW);
         vec3 N = normalize(normalW);
         // 1) 逆光叶片薄层透射 (View 对准太阳逆光方向 + 叶片法线掠射补偿)
         float backAlign = pow(clamp(dot(V, -L), 0.0, 1.0), 3.0);
         float leafThin = 0.35 + 0.65 * clamp(1.0 - abs(dot(N, L)), 0.0, 1.0);
         float skyOpen = clamp((N.y + 0.65) * 0.75, 0.25, 1.0);
         vec3 leafTint = surfaceAlbedo * vec3(1.18, 1.28, 0.58);
         vec3 sssTerm = leafTint * uCanopySssColor * (backAlign * leafThin * skyOpen * uCanopyParams.x);
         // 2) 柔和包裹漫反射，消除双面叶片背光面死黑硬折痕
         float wrapLit = clamp((dot(N, L) + 0.48) / 1.48, 0.0, 1.0);
         vec3 wrapTerm = surfaceAlbedo * uCanopySssColor * (wrapLit * skyOpen * uCanopyParams.y);
         finalDiffuse += sssTerm + wrapTerm;
       }
     #endif
     ```
   - **三时段联动（`AtmosphereController` 同步驱动）**：
     - `morning`：`sssColor = (1.00, 0.96, 0.74)`，`sssIntensity = 0.52`，`wrapStrength = 0.14`；
     - `sunset`：`sssColor = (1.00, 0.68, 0.32)`，`sssIntensity = 0.78`，`wrapStrength = 0.18`（金边夕阳透叶感）；
     - `dusk`：`sssColor = (0.36, 0.46, 0.68)`，`sssIntensity = 0.03`，`wrapStrength = 0.04`（夜晚自然收敛，绝不自发光违和）；
     - 进入室内时 `setEnabled(false)`（或随室外树叶隐藏零开销），低画质档可将 `sssIntensity` / `mipAlphaBoost` 保持轻量开启（纯算术仅 ~12 条 ALU 指令，核显几乎零负担）。

---

### 模块 C：新增 `PondWaterPlugin`（`src/world/pondWaterPlugin.ts` + 重构 `daylight.ts` 水面绑定）

1. **彻底解耦 `water.reflectionTexture`，恢复 HDRI IBL 共存**：
   - `water.reflectionTexture` **永久保持 `null`**！使 `WATER_PBR_ENHANCED` 始终保有 `campus_sky.hdr` 的环境辐照与全视角 IBL 高光，进出镜面水池激活半径时**零 Shader 重编译**。
   - 调整 `createWaterMaterial`（`src/world/loadCampus.ts`）基础物理参数以消除“金属硬银片”观感：`water.metallic = 0.0`（水是纯粹电介质，严禁设 `0.22` 金属度！），`water.roughness = 0.035`，`water.alpha = 0.88`。

2. **`PondWaterPlugin` 接管 `512×512` `MirrorTexture` 采样与浅水/深水光学合成（0 `DepthRenderer`、0 额外场景 Pass）**：
   - **RTT 生命周期挂钩（`registerForExtraEvents = true`）**：
     - `override hasRenderTargetTextures(): boolean`：当 `mirrorActive && mirrorTexture !== null` 时返回 `true`；
     - `override fillRenderTargetTextures(renderTargets)`：当激活时推入 `mirrorTexture`（使 Babylon 主循环仅在玩家处于南/北池激活半径且高画质开启时才渲染该 `512×512` `MirrorTexture`）；
     - `override getSamplers(samplers)`：注册 `"uPondMirrorSampler"`；
     - `override isReadyForSubMesh()`：当 `!mirrorActive || !mirrorTexture || mirrorTexture.isReady()` 时返回 `true`。
   - **投影采样 + 法线波纹扰动 + 电介质 Schlick Fresnel（`IOR = 1.333, F0 = 0.02`）+ 池缘距离场吸收**：
     - 严格采用 Babylon 原生 `REFLECTIONMAP_PROJECTION` 矩阵公式（核对自 `reflectionFunction.js:24` + `pbrBlockReflection.js:43-48`）：
       `uPondMirrorMatrix = mirror.getReflectionTextureMatrix()`；
       ```glsl
       vec3 proj = vec3(uPondMirrorMatrix * (view * vec4(vPositionW, 1.0)));
       vec2 mirrorUV = proj.xy / max(proj.z, 1e-4);
       mirrorUV.y = 1.0 - mirrorUV.y;
       mirrorUV = clamp(mirrorUV + normalW.xz * uPondParams.y, vec2(0.003), vec2(0.997));
       ```
     - 注意色彩空间同步：传入 `uPondParams.z = mirror.gammaSpace ? 1.0 : 0.0`，当 `uPondParams.z > 0.5` 时对 `texture2D(uPondMirrorSampler, mirrorUV).rgb` 执行 `toLinearSpace(...)`，确保开启或关闭后处理管线时线性亮度 100% 一致。
     - **零 `DepthRenderer` 的世界坐标池缘解析浅水/深水场**：
       - 南主校门镜面水池（Blender 中心 `[1.5, -64.0]` → Babylon `[-1.5, 0.09, 64.0]`，半宽 `6.0 m`、半长 `9.5 m`）：计算点到池壁矩形内边距 `edgeDist = min(6.0 - abs(vPositionW.x - (-1.5)), 9.5 - abs(vPositionW.z - 64.0))`；
       - 北晨池（Blender 中心 `[5.0, 45.5]` → Babylon `[-5.0, 0.12, -45.5]`，椭圆近似半轴 `5.1 m × 7.9 m`）：按归一化椭圆半径折算 `edgeDist`（在 Shader 中用 `vPositionW.z > 0.0` 自动区分南池/北池，仅 6 行算术，0 纹理查询！）；
       - `depthFactor = smoothstep(0.0, 1.65, max(edgeDist, 0.0))`：
         - 池岸浅水带（`0..1.65 m`）：微透深灰花岗岩/青碧池底色 `uPondShallowColor` + 紧贴池壁 `0..0.35 m` 的柔和接触暗角（`rimAO = mix(0.76, 1.0, smoothstep(0.0, 0.35, max(edgeDist, 0.0)))`）；
         - 池心深水区：过渡到深邃通透的青蓝水体吸收色 `uPondDeepColor`；
         - **俯视波纹折射微光（兼顾 `verify_v2.py` `s2m2_water:normal_map_ripple_animates` 契约！）**：
           利用已在滚动的 `normalW.xz` 法线扰动叠加细腻的水底焦散/天光折射律动 `float rippleShimmer = dot(normalW.xz, vec2(0.78, 0.62));`，使正上方 `90°` 垂直俯视水面（`NdotV ≈ 1.0`、Fresnel 降至 `F0 = 0.02~0.035`）时，水体内部依然有清晰自然的清澈水波光影流动（确保 `s2m2` 俯视帧差 `changedFraction >> 0.03`、`strongChangedPixels >> 800`）。
         - **电介质 Schlick Fresnel 混合平面反射与 IBL**：
           `float fresnel = 0.02 + 0.98 * pow(clamp(1.0 - max(dot(normalW, viewDirectionW), 0.0), 0.0, 1.0), 5.0);`
           当 `uPondParams.x > 0.5`（近池激活 `MirrorTexture`）时，按 `clamp(fresnel * 1.35 + 0.10, 0.10, 0.94)` 将扰动后的 `mirrorCol` 平滑融入反射项并适度衰减原始 `finalRadianceScaled` 防止双重叠加；远距或低画质关闭 `MirrorTexture` 时自动无缝回退到 `campus_sky.hdr` IBL + 浅深水吸收与波纹折射！

3. **100% 保留既有 `daylight.ts` 性能与状态契约**：
   - 完整保留南北双池（`z = 0.09` / `z = 0.12`）距离判定（`60 m` / `55 m`）、`getCustomRenderList` 视锥剔除、`refreshRate = 30` + 相机静止阈值节流、低画质关闭平面反射，以及 `AtmosphereController` 三时段 `water.setPalette(albedo, emissive, envIntensity)` 对 `uPondShallowColor / uPondDeepColor` 的同步平滑过渡。

---

### 模块 D：普通核显稳帧优化与 `QualityManager` 管线安全加固（`src/systems/quality.ts`）

1. **修复 `high <-> low` 切换 `SSAO2` / `DefaultRenderingPipeline` 潜在花屏与色调断层**：
   - **保持 `CAMPUS_POSTFX`（`DefaultRenderingPipeline`）常驻挂载于主相机**，确保 `scene.imageProcessingConfiguration.applyByPostProcess`、`ACES` 色调映射、`CAMPUS_DAYLIGHT_LUT_33` 与 `scene.autoClear` 行为在高低档切换时 **100% 连续一致，绝不回退成未色调映射的线性灰白画面或未清屏残影**！
   - 在 `QualityManager.applyPipelines()` 中按档位精细开关子特效：
     - **完整高档（离散独显 `high`）**：挂载 `SSAO2` + 开启 `postFx.fxaaEnabled = true`、`postFx.bloomEnabled = true`、`postFx.sharpenEnabled = true`；
     - **低档（`low`）**：仅从相机卸下 `SSAO2`（`detachCamerasFromRenderPipeline(ssao.name, camera)`），并同步关闭 `postFx.bloomEnabled = false`、`postFx.sharpenEnabled = false`（保留极轻量的 `imageProcessingEnabled = true` 与 `fxaaEnabled = true`），同时显式确保 `scene.autoClear = true`；
     - **PrePass 与冻结材质安全同步**：当 `SSAO2` 挂载状态发生变化时，同步切换 `scene.prePassRenderer.enabled`（或 `disablePrePassRenderer` / 跳过 MRT 写入），并通过回调通知 `atmosphere.refresh()`（触发既有的 2 帧静态材质解冻→重绑→重冻结机制），确保所有冻结 PBR 材质的 `PREPASS` 宏干净同步，切换 `Q` 键 `high -> low -> high` 零闪烁、零黑屏、零 GL 报错！

2. **核显识别与温和滞回稳帧（100% 兼容既有 `QualityLevel = "high" | "low"` 接口）**：
   - **严禁修改对外类型签名**：`getLevel(): "high" | "low"`、`setLevel("high" | "low")`、`toggle()`、`HUD` 画质按钮与 `window.__campusDebug` 全部保持原有 `"high" | "low"` 契约。
   - **WebGL 核显渲染器识别（`detectIntegratedGpu(engine)`）**：
     - 读取 `engine.getGlInfo().renderer`：若匹配 `/Intel.*(UHD|Iris|HD Graphics)|Mali-|Adreno|Apple GPU/i`（**明确排除 `SwiftShader` / `llvmpipe`**，避免干扰无头 CI 测试对高档特性的确定性断言），标记 `isIntegratedGpu = true`。
   - **核显专属 `"high"` 档智能预算（既保留高画质光影/水池反射/微风/阴影，又砍掉核显填充率杀手）**：
     - 当 `level === "high"` 且 `isIntegratedGpu === true` 时：
       1. `getDprCap()` 从 `2.0` 温和收紧至 **`1.35`**（在 2K/4K 轻薄本 Retina 屏上直接减少 **54%+** 像素填充量，肉眼依然清晰锐利）；
       2. 默认不挂载高带宽 `SSAO2 + PrePass MRT`（仅保留 `ShadowGenerator` 缓存阴影 + `CampusIrradiance` 烘焙 GI + `CAMPUS_POSTFX` 的 `FXAA / Bloom / Sharpen / LUT` + 水面 `512` 反射 + 树叶微风与透射 SSS）；
       3. `daylight.ts` 水池 `MirrorTexture` 最小刷新间隔在核显上放宽至 `42 ms`（约 24 Hz 反射更新，主画面仍稳跑 60 FPS）。
   - **运行时温和滞回动态分辨率保护（防抖动）**：
     - 在 `QualityManager` 增加可选 `updateFrameBudget(dt)`（仅在 `level === "high"` 且页面可见、非加载期生效）：
       - 若连续 `1.8 s` 滑动平均帧耗时 `> 21.5 ms`（`< 46.5 FPS`）：先卸下 `SSAO2`（若仍开启），若仍超标则将动态 DPR 上限平滑下调至 `1.0`；
       - 仅当连续 `4.0 s` 滑动平均帧耗时 `< 13.8 ms`（`> 72 FPS` 余量）时才恢复 DPR 上限（滞回死区宽达 `7.7 ms`，彻底杜绝分辨率反复横跳！）；
       - 手动调用 `setLevel("high")` 或 `setLevel("low")` 时立即重置自适应缩放因子。
   - **红线禁令**：**严禁**调用 `scene.freezeActiveMeshes()`（会导致第三人称角色、步行学生 NPC、足球、旗帜与懒加载室内切换卡死或消失）。

---

## 3. 推荐施工顺序与验收测试清单（供 `Helium XHigh` & `Helium Medium` 执行）

### 施工顺序（`Helium XHigh`）
1. **Step 1（Gate 1 单步验证）**：升级 `src/world/campusIrradiance.ts` 与 `src/systems/foliageWind.ts` 为永久专属宏 + `registerForExtraEvents` + `hardBindForSubMesh` 模式，并在 `src/world/loadCampus.ts` 放开树叶材质 `mat.freeze()`；立即验证冻结后微风动画正常且 `0` GL 错误。
2. **Step 2**：新建 `src/systems/foliageCanopy.ts`（`FoliageCanopyPlugin`），接入 `src/world/loadCampus.ts` 与 `src/systems/atmosphere.ts` 三时段太阳透射参数同步。
3. **Step 3**：新建 `src/world/pondWaterPlugin.ts`（`PondWaterPlugin`），更新 `src/world/loadCampus.ts`（`water.metallic = 0`）与 `src/world/daylight.ts`（`water.reflectionTexture = null`，插件接管 `MirrorTexture` 投影采样、电介质 Fresnel 与无深度图浅深水池缘场）。
4. **Step 4**：升级 `src/systems/quality.ts` 与 `src/main.ts`（`CAMPUS_POSTFX` 常驻防断层、`SSAO2` 启停同步 `PrePass` 与 2 帧材质刷新、核显识别与滞回 DPR 保护）。

### 必跑自动化与实机 GPU 验收清单（`Helium Medium`）
1. **构建与分包门禁**：
   - `npm run typecheck`（`0` 错误）
   - `npm run build` && `npm run verify:dist`（验证入口 chunk 拆分、室内懒加载闭包、8 包与 HDR/Draco 完整性完全未受影响）
2. **全量功能与水波回归**：
   - `python tests/verify_v2.py` 全绿通过（重点核查 `s2m2_water:normal_map_ripple_animates` 俯视波纹动画、`A3` 七室内进出无材质泄漏、主路径 `errorCount === 0`）。
3. **Stage 1 专项实机 GPU 核验（`--use-angle=d3d11`）**：
   - **插件冻结与宏共存断言**：运行时检查所有室外树叶材质 `mat.isFrozen === true`，且同时拥有 `FoliageWind`、`FoliageCanopy`（及含 UV2 时的 `CampusIrradiance`）插件，切换 `morning -> sunset -> dusk -> morning` 零 WebGL 编译错误/警告；
   - **画质切换无损断言**：连续执行 `high -> low -> high -> low -> high` 切换 3 轮，截图对比前后高档画面无残影、无过曝/发灰、无 FXAA/MRT 花屏；
   - **4 机位实机截图与 60 FPS 压测**：
     1. `screenshots/p4s1_canopy_sunlit_sss_morning.png`（上午逆光仰视主干道大香樟：叶片金绿透射与远景树冠饱满度）
     2. `screenshots/p4s1_canopy_sunset_rim.png`（夕阳逆光大香樟金边透叶质感）
     3. `screenshots/p4s1_pond_fresnel_shallow_deep.png`（镜面水池斜俯视：池岸浅水透底暗角、池心深水吸收、柔和波纹平面倒影与 HDRI 天光融合，无硬银镜感）
     4. `screenshots/p4s1_north_morning_pond.png`（北侧晨池假山跌水池面反射与岸线过渡）
