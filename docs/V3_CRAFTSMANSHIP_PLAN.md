# V3 匠心质感与丝滑体验升级蓝图（Craftsmanship & Experience Upgrade Blueprint）

> **文档定位**：面向 3 个并行 `he xhigh` 实现子代理与 `he medium` 验收子代理的**零文件重叠、反过度设计（Anti-Over-Engineering）工程执行规范**。
> **核心目标**：落实用户指令——**“继续打磨各自实际体验感，减少塑料感，各个场景切换丝滑，玩法中的建模精细化”**。

---

## 0. 真实 GPU 截图诊断与根因审计（Grounded Visual Audit）

基于 `screenshots/` 中 11 张真实运行截图与 `src/` 源码逐行核查，当前“塑料感”与“切换生硬”并非引擎能力不足，而是以下 **5 处具体工程短板**：

1. **食堂餐盘积木感（`v3_slice3_canteen_tray.png` + `canteenActivity.ts:311-434`）**
   - **现状**：全部使用无纹理 `StandardMaterial`；餐盘只是两块扁平灰方盒叠加（无冲压凹槽、无卷边倒角、无底槽接触阴影），菜品仅用纯绿圆柱体与橙/红光滑球体冒充，蒸汽为 4 个实心感白球；且 `sitAndEat()` 按 `1.26m` 坐姿眼高计算俯仰角，却调用固定 `1.70m` 站姿眼高的 `teleportFeet()`，导致视角居高临下、餐盘被底部提示条遮挡。
2. **第一人称单车直杆占位件（`v3_slice3_bike_ride.png` + `campusLifeActivity.ts:363-432`）**
   - **现状**：仅由 1 根水平笔直灰圆柱、2 个亮橙圆柱套筒、1 根竖杆和 1 颗悬浮黄扁球（车铃）拼成（约 90 面 `StandardMaterial`），完全缺少弯把弧度、把立夹器、刹把、刹车线管、拨锤车铃机械动作与前铁丝车筐，且转向时相机无倾角（`rotation.z === 0`）。
3. **晨池硬边白圆环与单调粒子（`v3_slice3_koi_pond.png` + `campusLifeActivity.ts:443-496`）**
   - **现状**：喂锦鲤生成 4 个不柔和的 `CreateTorus` 白色实心塑料圈浮在镜面水池上，无鱼食颗粒抛洒与水花微滴；鹿苑投喂仅有单调纯黄小球，缺少呼吸萤火晕与飘落红枫叶层次。
4. **篮球纯色漫反射、外凸塑料接缝环与无篮网反馈（`v3_slice2_*.png` + `basketballActivity.ts:171-244`）**
   - **现状**：球体用 `StandardMaterial` 纯橘色 14 段球体 + 3 个凸出球面的黑色 `CreateTorus`（直径 `2.012R`）充当接缝，缺乏荔枝皮颗粒凹凸（PBR Roughness/Bump）与经典 8 瓣凹槽皮纹；进球（空心/打板/暴扣）与打铁时篮筐与篮网完全静止，缺少物理刷网形变反馈。
5. **场景切换瞬切闪白、落座瞬移与舞台琴键缺少真实下沉（`interiors.ts` + `fpsController.ts` + `pianoActivity.ts:911-957`）**
   - **现状**：进出室内与 A→B 切室在同一帧硬切天空盒、`clearColor` 与光照，产生 1 帧刺眼跳变；落座（食堂餐桌、教室窗边、报告厅第 5 排/琴凳）与同区观景点均为 0ms 瞬移；舞台 3D 钢琴仅在按键时显示 4mm 平移薄片，缺少绕后轴的真实前缘 `~8.5mm` 倾角下沉及琴键上方金色音符微光；教室开启雨声时窗外无细雨视觉呼应。

---

## 1. 全局刚性工程红线（Hard Constraints — 所有子代理必读）

### 1.1 兄弟会话保护边界（严禁触碰）
另一会话正在并行改造场景光照贴图、昼夜与静态 GLB。**3 条轨道严禁修改以下任何文件**：
- `assets/models/**`、`blender/**`
- `src/engine/createScene.ts`
- `src/world/daylight.ts`、`src/world/campusIrradiance.ts`、`src/world/loadCampus.ts`、`src/world/loadInterior.ts`
- `src/systems/ambientFx.ts`、`src/systems/atmosphere.ts`、`src/systems/livingWorld.ts`

### 1.2 零纹理泄漏铁律（Zero Texture Leak）
> **Babylon.js 陷阱警示**：调用 `pbrMaterial.dispose(false, false)` **不会**销毁其挂载的 `albedoTexture` / `bumpTexture` / `metallicTexture` / `opacityTexture`！
- 凡运行时为玩法道具或特效创建的每一个 `DynamicTexture`、`PBRMaterial`、`StandardMaterial`、`Mesh`、`TransformNode`，**必须逐一显式注册到当前活动/房间的 `ResourceScope`**（`scope.own(tex); scope.own(mat); scope.own(mesh);`）。
- 退出任何室内（`exitInterior()`）后，`scene.textures.length` 与 `window.__campusDebug.getStats().activeTextureCount` **必须 100% 精确回到进入前基线（差值 = 0）**。
- 冷启动首屏保持 **0 个 `/audio/` 请求**、**0 个室内 GLB 请求**、**0 个外部贴图请求**（所有程序化纹理均在玩法激活或进入对应区域时惰性通过内存 Canvas 生成）。

### 1.3 V2 回归测试确定性（`verify_v2.py` 100% 兼容）
- `enterInteriorAsync(id)` 必须在 GLB 加载校验完成后**立即同步提交 `commitEnter()`**，**严禁**在 `commitEnter()` 前插入任何 `await sleep(...)` 阻塞等待幕布动画！
- `FpsController.teleportFeet()`、`teleportFromEye()`、`setFreeCamera()` 以及 `window.__campusDebug` 下的 `setCameraBlender()`、`teleportPlayerBlender()`、`setViewpoint()`、`teleportMinimap()` **必须保持第 0 帧 100% 瞬时确定性**（调用即取消任何进行中的视觉滑行）。
- 新增平滑相机过渡方法 `glideToFeet(...)` 采用**“逻辑物理坐标第 0 帧立即落位 + 渲染相机视觉偏移弹簧收敛”**架构（详见 Track 1），既保证 `classroom`（`dDesk <= 1.8m`）与 `piano`（`dRow5 <= 2.2m`）邻近判定第 0 帧生效、绝不穿墙，又实现丝滑落座视角与坐姿眼高过渡。

### 1.4 三轨零文件重叠与独立编译契约（Zero File Overlap）
3 条轨道的文件集合**两两交集严格为空（`∅`）**，以便 3 个 `he xhigh` 子代理在独立工作区并行开发、各自独立通过 `npm run typecheck`：

| 轨道 | 独占新建文件（CREATE） | 独占修改文件（EDIT） |
| :--- | :--- | :--- |
| **Track 1**<br>丝滑转场与相机触感 | `src/ui/transitionCurtain.ts` | `src/player/fpsController.ts`<br>`src/systems/interiors.ts`<br>`src/ui/hud.ts`<br>`src/main.ts`<br>`src/style.css`<br>`src/sandbox/ui/sandbox.css` |
| **Track 2**<br>食堂餐盘、单车驾驶舱与慢生活特效 | `src/sandbox/activities/canteen/trayBuilder.ts`<br>`src/sandbox/activities/campusLife/bikeCockpitBuilder.ts`<br>`src/sandbox/activities/campusLife/organicFxBuilder.ts` | `src/sandbox/activities/canteen/canteenActivity.ts`<br>`src/sandbox/activities/campusLife/campusLifeActivity.ts` |
| **Track 3**<br>皮纹旋转篮球+篮网反馈、教室雨景微尘、舞台琴键下沉 | `src/sandbox/activities/basketball/ballVisuals.ts`<br>`src/sandbox/activities/classroom/classroomAtmosphere.ts` | `src/sandbox/activities/basketball/basketballActivity.ts`<br>`src/sandbox/activities/classroom/classroomActivity.ts`<br>`src/sandbox/activities/piano/pianoActivity.ts` |

> **跨轨解耦调用约定（保证 Track 2 / Track 3 未合并 Track 1 时也能 `tsc --noEmit` 0 错误）**：
> Track 2（`canteenActivity.ts`、`campusLifeActivity.ts`）与 Track 3（`classroomActivity.ts`、`pianoActivity.ts`）通过窄结构可选签名调用 Track 1 新增的控制器能力，缺失时平滑回退 `teleportFeet`：
> ```ts
> type GlideCapableController = FpsController & {
>   glideToFeet?: (
>     feet: Vector3,
>     yaw?: number,
>     pitch?: number,
>     opts?: { durationMs?: number; seatedEyeHeight?: number },
>   ) => void;
>   setRideFeel?: (active: boolean) => void;
> };
> const ctrl = this.services.controller as GlideCapableController;
> if (typeof ctrl.glideToFeet === "function") {
>   ctrl.glideToFeet(feetBab, yaw, pitch, { durationMs: 420, seatedEyeHeight: 1.28 });
> } else {
>   this.services.controller.teleportFeet(feetBab, yaw, pitch);
> }
> ```

---

## 2. 四大核心支柱与三轨详细实施规范

---

### Track 1：丝滑建筑转场幕布、阻尼相机滑行与 UI 微交互打磨

#### 2.1.1 文件清单（仅限以下 7 个文件）
- **新建**：`src/ui/transitionCurtain.ts`
- **修改**：`src/player/fpsController.ts`、`src/systems/interiors.ts`、`src/ui/hud.ts`、`src/main.ts`、`src/style.css`、`src/sandbox/ui/sandbox.css`

#### 2.1.2 支柱一：麓山暖石水墨转场幕布（`src/ui/transitionCurtain.ts` + `src/style.css`）
1. **视觉与美学参数**：
   - 挂载于 `#hud-root` 内（DOM 节点 `.campus-transition-veil`，`position: fixed; inset: 0; z-index: 23; pointer-events: none;`——**永远不拦截鼠标/触屏事件**，低于开场页 `z-index: 30` 与弹窗 `28`）。
   - **色调**：杜绝生硬纯黑或纯白，采用麓山建筑暖石与松烟墨渐晕：
     ```css
     background:
       radial-gradient(circle at 50% 46%, rgba(42, 35, 31, 0.84) 0%, rgba(24, 22, 23, 0.96) 100%);
     backdrop-filter: blur(5px) saturate(1.06);
     ```
     中心偏下配极克制的暖金砂细线与徽章提示胶囊（仅在慢加载 `> 120ms` 时显现）。
2. **非阻塞状态机与精确时间曲线（0ms 阻塞事务）**：
   - **`beginPending(label: string)`**（绑定 `InteriorManager` 的 `onPendingChange(def)` 当 `def !== null`）：
     - 立即启动预渐隐：`opacity` 在 `110ms` 内按 `cubic-bezier(0.32, 0, 0.67, 0)` 升至 `0.90`（若已在 A→B 切换中则从当前不透明度平滑衔接，零跳变）。
     - 启动 `120ms` 延迟定时器：若 `120ms` 后仍处于 `pending`，柔和浮现加载微光条（`"正在推门进入 · ${label}"`，底部 `2px` 赤陶暖金流光进度条），同时取消原 `main.ts` 中 `onPendingChange` 弹出的冗余 Toast，避免与落地 Toast 叠字闪烁。
   - **`commitReveal(label?: string)`**（绑定 `onEnterCommitted` 及同步退室 `onExitCommitted`）：
     - 清除 `120ms` 加载微光定时器。
     - **关键消闪机制**：在提交的当帧（同步执行时）立即通过 `style.transition = "none"; style.opacity = "0.94"; void el.offsetWidth;` 锁住遮罩峰值，彻底掩盖天空盒开关、`clearColor` 切换与探针替换的那 1 帧跳变；随后在下一帧 `requestAnimationFrame` 切回 `transition: opacity 240ms cubic-bezier(0.22, 1, 0.36, 1)` 平滑揭幕至 `0`！
   - **`pulseMask(peakAlpha = 0.82, fadeOutMs = 210)`**：
     - 用于室外跨区小地图传送（距离 `> 22m`）与 `exitInterior()`，当帧瞬时遮罩峰值，下一帧 `210ms` 丝滑散开，彻底消除跨场硬切感。
   - **`abort()`**（绑定 `cancelPending` / `onPendingChange(null)` 且未发生 commit，或 `onError`）：
     - 清除微光定时器，`140ms ease-out` 迅速退回 `opacity: 0`。
   - 支持 `prefers-reduced-motion: reduce`（缩短为 `80ms` 纯透明度淡出，关闭模糊动画）。

#### 2.1.3 支柱二：可打断阻尼相机滑行与骑行倾角体感（`src/player/fpsController.ts`）
1. **新增公开方法（保持既有签名 100% 不变）**：
   - `glideToFeet(feet: Vector3, yaw?: number, pitch?: number, opts?: { durationMs?: number; seatedEyeHeight?: number }): void`
   - `glideFreeCamera(position: Vector3, yaw: number, pitch: number, durationMs?: number): void`
   - `cancelGlide(): void`
   - `setRideFeel(active: boolean): void`
2. **核心实现机制（零穿墙 + 第 0 帧逻辑落位）**：
   - 调用 `glideToFeet` 时：
     1. 先记录调用前渲染相机世界坐标 `fromCamPos = this.camera.position.clone()` 与 `(fromYaw, fromPitch)`。
     2. **立即调用既有逻辑落位**更新 `this.feet`、`this.yaw`、`this.pitch`、`this.proxy`（注意：原生 `teleportFeet` 内部应调用 `this.cancelGlide()` 并重置 `activeEyeHeight = this.options.eyeHeight`，而 `glideToFeet` 在调用内部落位后设置 `activeEyeHeight = opts?.seatedEyeHeight ?? this.options.eyeHeight`）。
     3. 计算目标眼位 `toCamPos`（第一人称为 `feet + (0, activeEyeHeight, 0)`）。
     4. **距离自适应策略**：
        - 若水平距离 `<= 22m`（室内落座：食堂餐桌、教室窗边、报告厅第 5 排/琴凳、起身、近距观景点）：直接从 `fromCamPos` 插值到 `toCamPos`，时长 `durationMs ?? clamp(280, 500, 260 + dist * 22)`，缓动曲线 `easeOutCubic(t) = 1 - Math.pow(1 - t, 3)`，并叠加微小的弧形坐姿俯身曲线 `+0.045 * Math.sin(Math.PI * t)`；角度采用最短弧插值 `shortestAngleDelta(fromYaw, toYaw)`。
        - 若水平距离 `> 22m`（跨校园地图快捷直达 / 远距观景点）：避免相机横穿教学楼墙体，自动截取目标视线后方 `2.2m` 处作为 `fromCamPos`（`toCamPos - forwardXZ * 2.2 + (0, 0.25, 0)`），在 `260ms` 内做柔和推进落地（配合 `TransitionCurtain.pulseMask()`）。
   - **坐姿眼高与零延迟输入打断**：
     - 当玩家处于 `glide` 或 `activeEyeHeight !== this.options.eyeHeight`（坐姿）时，一旦检测到任何主动移动输入（`WASD` / `Arrow` / `Space` / 触屏摇杆 `|virtualForward| + |virtualRight| > 0.05`）：立即终止水平位置偏移（`glideElapsed = glideDuration`），并在 `240ms` 内将 `activeEyeHeight` 平滑升回站姿 `this.options.eyeHeight`（自然起身感！）。
     - 若滑行途中玩家晃动鼠标（`applyLook` 累计 `> 3px`）：立即释放旋转插值，将旋转控制权 100% 交给鼠标，不抢手！
     - 即使 `this.paused === true`（如打开手动弹琴面板 `enterManualBenchMode`），`update(dt)` 中也继续推进视觉 `glide` 收敛直至结束！
3. **单车骑行转向倾角与踏频呼吸感（`setRideFeel` / 高倍率骑行态）**：
   - 当 `rideFeelActive`（或 `this.speedMultiplier > 1.35` 且处于地面第一人称 `fps` 模式）时：
     - 追踪平滑转向角速度 `yawRate = normalizeAngle(this.yaw - this.prevYaw) / dt`（一阶低通滤波 `1 - exp(-dt * 10)`）。
     - 计算目标车身侧倾角 `targetRoll = clamp(-yawRate * 0.032 * speedNorm, -0.052, 0.052)`（约 `±3.0°` 自然压弯倾角），阻尼收敛至 `this.cameraRoll`，写入 `this.camera.rotation.z = this.cameraRoll`；在非骑行态、`teleportFeet`、`setFreeCamera` 或第三人称下迅速归零 `0`。
     - 叠加细腻踏频 8 字微律动（`cadencePhase += dt * (7.5 + speedNorm * 4.5)`：垂直 `sin(cadencePhase * 2) * 0.011 * speedNorm` 米，横向 `sin(cadencePhase) * 0.007 * speedNorm` 米）及骑行冲刺速度感微广角（`fov` 平滑至 `1.072`）。

#### 2.1.4 `src/systems/interiors.ts`、`src/main.ts`、`src/ui/hud.ts` 与 CSS 微交互连接
- **`src/systems/interiors.ts`**：在 `InteriorManagerHooks` 增加可选 `onBeforeExit?: (def: InteriorDef) => void`（在 `exit()` 同步切光前触发，便于幕布当帧锁住峰值遮罩），其余事务逻辑一字不改。
- **`src/main.ts`**：
  - 实例化 `TransitionCurtain(hudRoot)` 并接入 `interiors` 的 `onPendingChange`、`onEnterCommitted`、`onBeforeExit`、`onExitCommitted`、`onError`。
  - 新增内部辅助参数：`applyViewpointById(idOrIndex, smooth = false)`。**`exposeDebugApi` 传入的 `setViewpoint: (id) => applyViewpointById(id, false)` 保持 100% 瞬时**；而键盘数字键 `1-7` 与 HUD 观景点按钮点击调用 `applyViewpointById(id, true)`（配合 `pulseMask` + `glideToFeet` / `glideFreeCamera`）；`navigateQuickDestination` 中的室外目标同样触发 `pulseMask(0.76, 200)` + `glideToFeet(..., { durationMs: 300 })`。
- **`src/ui/hud.ts`、`src/style.css`、`src/sandbox/ui/sandbox.css`**：
  - 为菜单抽屉 `.menu-drawer`、地图弹窗 `.map-modal` 以及 V3 玩法面板（`.v3-piano-dock`、`.v3-canteen-dock`、`.v3-class-dock`、`.v3-broadcast-dock`、`.v3-photo-bar`、`.v3-photo-modal` 及右下角情境卡片 `.v3-*-chip`）统一注入 `220ms cubic-bezier(0.22, 1, 0.36, 1)` 弹性入场动画与柔和背景渐显。
  - 优化按钮悬浮微抬升（`translateY(-1px)`）与按压回弹（`scale(0.965)`，`90ms`）。
  - 调整 `.portal-prompt` 在低高度/坐姿下的底边距（`bottom: 34px`，字号紧凑清爽），防止遮挡食堂餐桌上的精细不锈钢餐盘与单车车筐前景。

---

### Track 2：去塑料感 PBR 与精细道具（一）—— 湘味不锈钢分格餐盘、第一人称单车驾驶舱、晨池与鹿苑自然特效

#### 2.2.1 文件清单（仅限以下 5 个文件，与 Track 1 / Track 3 零交集）
- **新建**：
  - `src/sandbox/activities/canteen/trayBuilder.ts`
  - `src/sandbox/activities/campusLife/bikeCockpitBuilder.ts`
  - `src/sandbox/activities/campusLife/organicFxBuilder.ts`
- **修改**：
  - `src/sandbox/activities/canteen/canteenActivity.ts`
  - `src/sandbox/activities/campusLife/campusLifeActivity.ts`

#### 2.2.2 支柱三（上）：湘味食堂拉丝不锈钢五格凹槽餐盘套组（`trayBuilder.ts` + `canteenActivity.ts`）
彻底替换原有的 130 面 `StandardMaterial` 方块球体，构建真正有金属冲压光泽、青白瓷釉面与湘菜油润食欲感的套组：

1. **真实凹槽五格餐盘几何（拒绝布尔运算，采用模块化薄壁拼装，约 480 tris）**：
   - 外尺寸 `0.44m × 0.32m × 0.026m`：
     - **四周卷边圆角外沿（Rolled Rim）**：4 段圆管边条（`CreateCylinder`，`diameter = 0.013m`，`tessellation = 10`）+ 4 角圆润转接球，捕捉食堂顶灯高光带。
     - **下沉底板与十字冲压隔梁**：底板位于 `y = 0.003m`，外框斜壁与内部圆顶隔梁高 `y = 0.023m`，自然围合出 **5 个真实下凹格槽**（上排左/中/右 3 个菜格，下排左侧宽米饭格 `[-0.10, +0.072]`、下排右侧例汤/第四菜格 `[+0.115, +0.072]`）。
     - **格槽内壁环境光遮蔽（Inner Well AO） & 桌面接触阴影**：每个凹槽底部铺 1 片略暗的圆角软阴影贴片，餐盘底部铺 `0.48m × 0.36m` 桌面柔和接触阴影（`alpha = 0.32`，`depthWrite = false`）。
   - **304 拉丝不锈钢 `PBRMaterial` 参数**：
     - `albedoColor = new Color3(0.79, 0.81, 0.84)`
     - `metallic = 0.88`，`roughness = 0.30`，`environmentIntensity = 0.95`
     - **程序化 `256×256` 拉丝金属 `DynamicTexture`**（横向微米级金属拉丝噪点 + 冲压圆角明暗过渡，同时赋给 `bumpTexture`（`level = 0.20`）与 `metallicTexture` 粗糙度微扰）。

2. **青白釉陶瓷汤粉碗（`CreateLathe` 旋转体，18 段 × 6 点剖面，约 180 tris/只）**：
   - 用于 `category === "汤饮"` 与 `"粉面"`：带圈足、弧腹、微撇碗口与真实下凹碗腔（液面低于碗口 `8mm`）。
   - **陶瓷釉面 `PBRMaterial`**：`albedoColor = new Color3(0.95, 0.94, 0.90)`，`metallic = 0.04`，`roughness = 0.16`，开启清漆层 `clearCoat.isEnabled = true`，`clearCoat.intensity = 0.68`，`clearCoat.roughness = 0.10`，碗口外沿带一圈麓山赭红细釉线。

3. **8 道湘味菜品专属纹理图集 + 多层立体配菜模型（共享 1 张 `512×512` 3×3 九宫格菜品 `DynamicTexture`，总菜品几何 <= 820 tris）**：
   - **粒粒分明白米饭**（固定左下格，`roughness = 0.74`，`metallic = 0.02`）：九宫格第 0 格绘制细密米粒凹凸肌理 + 顶部点缀黑芝麻微粒。
   - **热炒油亮釉感 `PBRMaterial`**（`metallic = 0.03`，`roughness = 0.25`，`clearCoat.isEnabled = true`，`clearCoat.intensity = 0.48` 表现红油/芡汁光泽）配合各菜专属立体浇头：
     - `chili_pork`（辣椒炒肉）：酱色肉片基底 + 5~6 片立体斜切青螺丝椒圈（`#3A7D2C`）与鲜红朝天椒片（`#C92A1D`）。
     - `sweet_sour_ribs`（糖醋排骨）：5 块带浅白骨端（`#EFE5D4`）的琥珀红亮排骨段（`clearCoat.intensity = 0.72`）+ 白芝麻粒。
     - `tomato_egg`（番茄炒蛋）：蓬松金黄炒蛋块（`#F2B72E`）与鲜红番茄角（`#D63522`）交错 + 翠绿葱花碎。
     - `dry_pot_potato`（干锅土豆片）：6 片微翘焦边金黄土豆圆薄片叠放 + 干红椒段与葱花。
     - `chopped_chili_noodles`（剁椒肉丝粉）：青白瓷碗盛装红油高汤面底 + 盘绕米粉条肌理 + 顶部鲜红剁椒簇、肉丝与青葱。
     - `pan_fried_chicken`（香煎鸡排）：金黄酥脆面包糠肌理（`roughness = 0.52`），切分为 4 条斜排鸡柳块展现层次。
     - `seaweed_egg_soup`（紫菜蛋花汤）：瓷碗内高光泽清亮琥珀汤面（`roughness = 0.08`，`clearCoat.intensity = 0.85`）+ 漂浮墨绿紫菜丝与金黄蛋花薄片。
     - `iced_mung_bean`（冰镇绿豆沙）：瓷碗内绵密豆沙绿肌理（`#6E8F58`）+ 2 颗半透明晶莹冰块（斜角小方盒 `alpha = 0.56`，`roughness = 0.06`）。

4. **白瓷筷架 + 渐变细尖竹筷 + 柔和羽化蒸汽薄片**：
   - 餐盘前缘放置弧形青白瓷筷架，上架一双**锥度修长竹筷**（`diameterTop = 0.0044`，`diameterBottom = 0.0076`，`height = 0.235`，温润竹木 PBR `albedoColor = #C79B5E`，`roughness = 0.46`）。
   - 将原 4 个实心白球蒸汽替换为 **5 片 `BILLBOARDMODE_Y` 羽化蒸汽薄片**（共享 `128×128` 高斯柔边云雾 `DynamicTexture`，`hasAlpha = true`，`depthWrite = false`，随正弦曲线袅袅上升并按 `sin(cyc * Math.PI) * 0.20` 呼吸消散）。
   - **`sitAndEat()` 体验升级**：将餐盘锚点微调至餐桌最佳近景，调用 `glideToFeet(feetBab, yaw, pitch, { durationMs: 420, seatedEyeHeight: 1.26 })` 平滑落座，使玩家视线与热气腾腾的餐盘形成自然的 `24°` 就餐俯视角！

#### 2.2.3 支柱三（中）：第一人称通勤单车精细驾驶舱（`bikeCockpitBuilder.ts` + `campusLifeActivity.ts`）
彻底替换直管占位件，打造金属机械质感十足、可交互按铃的第一人称单车车把总成（挂载于 `camera` 子节点，第三人称自动隐藏）：

1. **人体工学后掠燕把（Swept Commuter Handlebar）**：
   - 使用 `MeshBuilder.CreateTube` 沿 13 点对称三次样条路径生成：中心夹持段水平，向两侧微抬 `+0.032m` 并优雅后掠 `18°`（总宽 `0.58m`，管径 `0.023m`，`tessellation = 12`）。
   - **阳极氧化银灰铝合金 `PBRMaterial`**：`albedoColor = new Color3(0.77, 0.80, 0.84)`，`metallic = 0.86`，`roughness = 0.27`。
2. **鹅颈把立（Quill Stem）+ 锁紧抱箍 + 顶盖内六角螺栓**：
   - 中心加粗锻造抱箍套筒、前倾鹅颈连杆与竖直立管，立管顶端设深灰金属碗组盖与高光银色六角螺母（`tessellation = 6`），细节正对骑行者下方视野。
3. **防滑压纹赤陶皮质握把 + 铝合金锁死把堵**：
   - 严格对齐左右 `18°` 后掠角！采用 `256×128` 环形防滑肋纹 + 皮革细纹 `DynamicTexture`（同时作 `albedoTexture` 与 `bumpTexture`），麓山复古鞍棕红 `albedo = #8E3C27`，`metallic = 0.06`，`roughness = 0.62`；内外两端配深灰锁紧金属环与拉丝银端盖。
4. **双侧铝合金刹把 + 弧形黑色刹车线管**：
   - 左右握把前方各伸出流线型银色三指刹把与深铁灰固定座（`#252930`，`metallic = 0.55`，`roughness = 0.42`），并由刹把引出两根柔顺下垂汇入车头的黑色刹车线管（`CreateTube`，`radius = 0.0028m`，`tessellation = 6`，哑光黑护套 `roughness = 0.44`）。
5. **黄铜圆顶机械车铃 + 弹簧拇指拨锤（按 `G` 真实物理敲击！）**：
   - 右侧内把安装抛光黄铜铃盖（`PBRMaterial`：`albedoColor = new Color3(0.94, 0.77, 0.36)`，`metallic = 0.92`，`roughness = 0.18`）+ 黑色底座 + **独立轴心可旋转的拇指拨杆与敲击小铜锤**。
   - **按 `G` 联动动画**：`ringBell()` 触发 `cockpit.triggerBellStrike()`，在 `0ms` 与 `140ms`（精确同步双声清脆 `"叮铃！"` 音频节拍）驱动拇指拨杆下压 `24°` 弹回，同时黄铜铃盖产生 `180ms` 高频微振！
6. **前编织铁丝车筐 + 露角帆布书袋与麓山练习本**：
   - 在把立前下方（视野下缘约 10%~12% 处，绝不遮挡前方道路）探出深灰烤漆铁丝车筐上沿（圆角矩形框管 + 7 根纵横细铁丝，`#2D333C`，`metallic = 0.74`，`roughness = 0.36`），筐内斜倚米白帆布书袋一角（`#ECE3D2`，`roughness = 0.86`）与一卷深蓝书脊校园笔记本（`#2A4B7C`），随骑行轻盈起伏！
7. **动态转向联动与控制器倾角挂钩**：
   - `update(frame)` 根据 `frame.yawBabylon` 角速度驱动车把轻微转向偏摆（`±0.10 rad`）与压弯反向平衡微倾，随车速驱动踏频起伏；并在 `setRidingBike(next)` 中同步调用 `(ctrl as { setRideFeel?: (on: boolean) => void }).setRideFeel?.(next)`。

#### 2.2.4 支柱三（下）：晨池锦鲤涟漪鱼食与鹿苑萤火红枫特效（`organicFxBuilder.ts` + `campusLifeActivity.ts`）
1. **晨池喂锦鲤（`feedKoi()`）**：
   - **彻底移除白色 `CreateTorus` 塑料圈**：改为贴合水面的水平羽化波纹薄片（`y = 0.138m`，共享 `128×128` 双波峰径向高斯衰减透明 `DynamicTexture`，`ALPHA_ADD`，`depthWrite = false`，柔和天青白 `#D8EEFF`，峰值 `alpha = 0.40` 随半径从 `0.35m` 扩散至 `2.8m` 自然消隐）。
   - **金色漂浮鱼食颗粒 + 微水花飞沫**：每次按 `E` 从玩家前方抛洒 `9` 颗金褐色鱼食小颗粒（`diameter = 0.025m`，PBR `#C78A36`，`roughness = 0.72`），沿 `0.30s` 抛物线落入池面后轻浮摇晃并在 `1.5s` 内被锦鲤抢食缩小消失；落水瞬间激起 `6` 颗晶莹微水珠向上轻跳 `0.10m` 落回涟漪中心。
2. **鹿苑投喂（`feedDeer()`）**：
   - 共享 1 张 `128×64` 双格透明 `DynamicTexture`（左格：中心明亮边缘柔晕的暖金萤火虫光斑；右格：五裂秋日红枫叶剪影）：
     - **10 颗呼吸暖金萤火微光**：`BILLBOARDMODE_ALL` 柔光片（`ALPHA_ADD`，`#FFE596`），带高频轻柔明暗呼吸脉冲缓缓升起。
     - **8 片飘落秋枫叶**：双面半透明赤金/丹红枫叶薄片（`#C84628` / `#DF7A35`），伴随三维翻滚角速度在鹿苑微风中优雅盘旋飘落。

#### 2.2.5 Track 2 面数/纹理预算与 `ResourceScope` 零泄漏清单
- **三角面预算**：
  - 食堂餐盘套组峰值：**`<= 1,750 tris`**（硬上限 `1,800 tris`）。
  - 单车第一人称驾驶舱峰值：**`<= 2,050 tris`**（硬上限 `2,200 tris`）。
  - 晨池/鹿苑瞬时特效峰值：**`<= 220 tris`**。
- **程序化纹理预算与销毁核对表**：
  - 食堂 `trayScope`：仅 3 张纹理（`256×256` 拉丝钢、`512×512` 九宫格菜品图集、`128×128` 蒸汽+阴影）——**全部通过 `trayScope.own(tex)` 登记**；`onInteriorExited("canteen")` 调用 `clearTrayVisuals()` 后纹理残留 = **0**。
  - 单车 `bikeScope`：仅 1 张纹理（`256×128` 握把肋纹）——**通过 `bikeScope.own(tex)` 登记**；下车或进入任何室内调用 `disposeBikeRig()` 后纹理残留 = **0**。
  - 慢生活 `fxScope`：最多 2 张微型纹理（`128×128` 水波纹、`128×64` 萤火枫叶）——特效队列排空或 `onInteriorEntered` / `unmount` 调用 `clearTempFx()` 时立即 `fxScope.dispose()`，纹理残留 = **0**。

---

### Track 3：去塑料感 PBR 与沉浸手感（二）—— 荔枝皮纹旋转篮球+篮网反馈、教室窗外细雨与微尘、报告厅琴键物理下沉与金色音尘

#### 2.3.1 文件清单（仅限以下 5 个文件，与 Track 1 / Track 2 零交集）
- **新建**：
  - `src/sandbox/activities/basketball/ballVisuals.ts`
  - `src/sandbox/activities/classroom/classroomAtmosphere.ts`
- **修改**：
  - `src/sandbox/activities/basketball/basketballActivity.ts`
  - `src/sandbox/activities/classroom/classroomActivity.ts`
  - `src/sandbox/activities/piano/pianoActivity.ts`

#### 2.3.2 支柱四（上）：8 瓣荔枝皮纹 PBR 旋转篮球 + 动态编织篮网与刷网反馈（`ballVisuals.ts` + `basketballActivity.ts`）
1. **8 瓣凹槽荔枝皮 `PBRMaterial` 篮球（移除原外凸塑料黑环，单球约 480 tris，`segments = 20`）**：
   - 在 `ballVisuals.ts` 中通过球面经纬度 `(lon, lat)` 解析生成 **`512×256` 等距柱状投影 Albedo + Bump 双 `DynamicTexture`**：
     - **Albedo（`512×256`）**：复合真皮暖棕橘（`#C6511A`，叠加细微皮革色差 `#B64513`..`#D45E24`）+ **精确的 8 瓣哑光炭黑凹槽筋线**（`#171413`：赤道环线、本初子午环线及两条经典马蹄形双曲球缝线）。
     - **Bump（`512×256`）**：皮面布满高频圆润荔枝颗粒凸起（Pebbled Leather Dimples），黑色接缝处呈平滑下凹沟槽剖面。
     - **`PBRMaterial` 参数**：`metallic = 0.04`，`roughness = 0.68`，`bumpTexture.level = 0.55`，`environmentIntensity = 0.85`。
   - **清晰后旋飞行（Backspin）与柔边落地阴影**：
     - 投篮出手时赋予清晰的绕水平垂直轴后旋角速度（跳投 `14.5 rad/s`，暴扣 `8.5 rad/s`；持球瞄准时手指轻拨微转 `0.7 rad/s`），8 瓣黑色皮缝在空中旋转轨迹一目了然。
     - 球底阴影升级为 `128×128` 径向高斯羽化阴影圆片（`depthWrite = false`，贴地时深实清晰 `alpha = 0.36`，升空时柔和淡化）。
     - 蓄力瞄准弧线珠升级为温润象牙金→甜区翡翠绿（`#3CE09B`）紧凑渐变微珠。
2. **动态尼龙编织篮网与命中/打铁物理反馈（每座激活球场 2 个球筐，共约 360 tris，零 GLB 修改）**：
   - 在当前激活球场（体育馆 `GYM_COURT` 的东西两筐，或室外当前所在球场的南北两筐）的 `hoop.rimCenterB` 下方挂载**程序化锥形菱格尼龙篮网（Procedural Deformable Nylon Net）**：
     - 12 扣环上口（半径 `0.225m`，`z = rimZ - 0.015m`）收束至中腰（半径 `0.132m`）再微张至下摆（半径 `0.144m`，`z = rimZ - 0.42m`），编织乳白尼龙绳材质（`PBRMaterial`：`albedoColor = new Color3(0.94, 0.93, 0.90)`，`metallic = 0.0`，`roughness = 0.82`，`backFaceCulling = false`，`updatable = true`）。
   - **分类型物理触感反馈**：
     - **空心/打板/擦筐命中（`onScore`）**：触发目标篮网 `560ms` 阻尼弹簧刷网形变——中下摆向外鼓胀 `+0.075m` 并向上翻卷 `+0.095m`（经典空心刷网翻花！），同时篮筐处亮起一道 `360ms` 暖金扩散光环（三分/空心 `#FFC45C`）。
     - **篮下暴扣（`kind === "dunk"`）**：篮网先猛烈下拽拉伸 `-0.065m` 再强力上甩，篮筐迸发赤陶烈焰脉冲环（`#EA552B`）。
     - **打铁擦筐（`onRim`）**：篮网产生短促高频微颤（`240ms`）与冷银白撞击微光闪。

#### 2.3.3 支柱四（中）：麓学楼 2F 教室窗外斜织细雨、阳光浮尘与丝滑落座（`classroomAtmosphere.ts` + `classroomActivity.ts`）
依据 `data/interiors.json` 中 `classroom` 精确空间边界（中心 `[560, 260, 0]`，西侧外窗位于 `X ≈ 555.7`，`Y = 256.4..264.0`，窗边自习座位于 `[557.55, 260.2, 0]`）：
1. **窗外半透明斜织雨丝（当 `rainOn === true` 时平滑浮现）**：
   - 在西窗玻璃外侧（`X = 555.38..555.56`，`Y = 256.3..264.1`，`Z = 0.80..3.10`）构建单批次 **44 根 Thin-Instance 斜雨丝薄片**（仅 1 个基础 Plane = `88 tris`，共享 1 张 `64×128` 两端渐隐银蓝雨丝 `DynamicTexture`，`ALPHA_ADD`，`depthWrite = false`，`backFaceCulling = false`）。
   - 雨丝呈 `11°` 微风斜角，以 `7.0~9.4 m/s` 交错下落循环；开启雨声时雨丝不透明度在 `450ms` 内柔和渐显至 `0.36`，关闭雨声时柔和渐隐至 `0`（空闲时 `isVisible = false` 零开销）。
2. **窗畔光束浮动金色微尘（Golden Sunlight Dust Motes）**：
   - 在西窗至课桌区斜射阳光带（`X = 556.2..560.4`，`Y = 256.6..263.8`，`Z = 0.85..2.75`）布置单批次 **28 颗 Thin-Instance 柔光浮尘**（仅 `56 tris`，共享 `64×64` 径向暖金柔光 `DynamicTexture`，`ALPHA_ADD`，`depthWrite = false`），以 `0.03~0.08 m/s` 缓慢布朗漂浮（晴天暖金 `alpha = 0.32`，雨天转为静谧微光 `alpha = 0.14`）。
3. **窗边课桌丝滑落座（`sitAtWindowDesk()`）**：
   - 调用可选 `ctrl.glideToFeet(feetBab, yaw, pitch, { durationMs: 440, seatedEyeHeight: 1.28 })`（回退 `teleportFeet`），以真实课桌坐姿高度同时将智慧黑板与左侧窗外雨丝/微尘纳入余光视野。

#### 2.3.4 支柱四（下）：报告厅舞台黑钢琴真实物理琴键下沉、金色音尘与第 5 排丝滑入座（`pianoActivity.ts`）
1. **舞台 3D 钢琴真实 `~8.5mm` 绕轴倾角下沉（`writeKeyInstance` 矩阵升级）**：
   - 升级 88 键 Thin-Instance 矩阵写入逻辑：不再仅做 `-4mm` 纯垂直平移，而是模拟三角/立式钢琴琴键绕后方支点（Rear Fulcrum）的**真实前倾旋转矩阵（绕 Babylon X 轴下倾约 `3.6° / 0.063 rad` + 前端下沉 `-0.0085m`）**！
   - 赋予按下 `16ms` 敏捷触底与松键 `120ms` 呢毡阻尼回弹过渡，并在下沉琴键两侧/底部呈现高对比暖琥珀金键面高光（白键香槟暖金、黑键檀金渐变），使画面底部露出的 3D 琴键（如 `v3_slice1_piano_manual.png` 所示）具备肉眼可见的机械键程起伏感。
2. **琴键上方袅袅升起的暖金音符微光（Stage Sound Motes）**：
   - 在 `roomScope` 内构建零 GC 分配的 **32 槽位 Thin-Instance 音尘环形缓冲池**（`V3_PIANO_SOUND_MOTES`，单基础薄片最多 `64 tris`，共享 1 张 `64×64` 星芒暖金柔光 `DynamicTexture`，`ALPHA_ADD`，`depthWrite = false`）。
   - 无论玩家手动按键（`pressKey`）还是舞台自动演奏（`advanceAutoPlay`），每次发声即在对应 MIDI 琴键正上方 `3.5cm` 处唤醒一颗暖金微光（高音区清透香槟金 `#FFE7A8`，中低音区醇厚琥珀金 `#FFB866`，尺寸随力度 `velocity` 微调），在 `1.05s` 内伴随轻柔正弦曲线上升 `0.32m~0.50m` 并自然消散——近弹时浮于指尖琴键之上，第 5 排远观时如舞台聚光灯下的金色乐韵星尘！
3. **第 5 排观众席与舞台琴凳丝滑滑行**：
   - `sitInRow5()` 调用 `ctrl.glideToFeet?.(feetBab, yaw, pitch, { durationMs: 520, seatedEyeHeight: 1.35 }) ?? teleportFeet(...)`。
   - `enterManualBenchMode()` 与 `closeManual(true)` 均通过 `glideToFeet`（时长 `360ms`，琴凳眼高 `1.42m`）平滑往返琴凳与站立位。

#### 2.3.5 Track 3 面数/纹理预算与 `ResourceScope` 零泄漏清单
- **三角面预算**：
  - 篮球 + 柔边阴影 + 瞄准弧 + 2 个动态尼龙篮网 + 筐环脉冲：**`<= 1,020 tris`**（硬上限 `1,200 tris`）。
  - 教室窗外斜雨丝 + 阳光金色浮尘：**`144 tris`**。
  - 报告厅 88 键倾角实例 + 32 颗金色音尘实例 + 聚光灯锥：**`~160 tris`**。
- **程序化纹理预算与销毁核对表**：
  - 体育馆 `gymScope`：3 张纹理（`512×256` 篮球皮纹 Albedo、`512×256` 荔枝纹 Bump、`128×128` 球底柔影）——**全部通过 `gymScope.own(tex)` 登记**；退出 `gym` 时 `teardownGymVisuals()` 销毁干净，室内纹理残留 = **0**（室外球场 `outdoorRig` 同样由主 `scope` 托管并在模式卸载时完整释放，可提取室外网架按所在球场复用 2 个网实例）。
  - 教室 `classroomScope`（在 `enterClassroom` 创建、`onInteriorExited("classroom")` 销毁）：2 张微型纹理（`64×128` 雨丝、`64×64` 浮尘）——退室后纹理残留 = **0**。
  - 报告厅 `roomScope`：仅新增 1 张 `64×64` 音尘柔光 `DynamicTexture`——**通过 `roomScope.own(tex)` 登记**；退出 `auditorium` 时 `teardownAuditoriumVisuals()` 销毁干净，纹理残留 = **0**。

---

## 3. 全局性能汇总与 `he medium` 自动化 + GPU 截图验收标准

### 3.1 峰值预算核算（远低于 80,000 运行时三角面预算）
| 场景区域 | 运行时新增三角面（实测上限） | 运行时新增程序化纹理（驻留期） | 退出室内/模式后纹理残留 |
| :--- | :---: | :---: | :---: |
| 校园室外（含篮球+双篮网+单车驾驶舱+晨池特效） | `~3,150 tris` | `4~6` 张（均为 `64px~512px` 内存 Canvas） | 下车/进室后驾驶舱与特效纹理归 **0** |
| 一楼食堂（五格不锈钢餐盘+瓷碗+湘菜+蒸汽） | `~1,680 tris` | `3` 张（`256px` / `512px` / `128px`） | **0** |
| 二楼体育馆（皮纹篮球+双动态篮网+柔影） | `~980 tris` | `3` 张（`512×256` ×2 / `128px`） | **0** |
| 麓学楼 2F 教室（窗外细雨+阳光微尘） | `144 tris` | `2` 张（`64×128` / `64×64`） | **0** |
| 艺术馆报告厅（88 键物理下沉+32 音尘+光束） | `~160 tris` | `1` 张（`64×64`） | **0** |

### 3.2 `he medium` 工程与视觉验收清单（Acceptance Checklist）
1. **构建与静态检查**：
   - `npm run typecheck` **0 错误**。
   - `npm run build` 与 `npm run verify:dist` **100% 通过**（首屏 chunk 不含 `loadInterior`，冷启动 0 `/audio/` 请求、0 室内 GLB 请求）。
2. **V2 确定性与零泄漏回归（Playwright 自动化断言）**：
   - 连续进出 `canteen` → 选菜出餐入座 → 退回室外、`gym` → 投篮命中 → 退回室外、`classroom` → 开雨声落座 → 退回室外、`auditorium` → 弹琴/第 5 排 → 退回室外：每次退回室外后 `scene.textures.length` 与 `window.__campusDebug.getStats().activeTextureCount` **严格等于进入前基线**，控制台错误与 `unhandledrejection` 均为 **0**。
   - `enterInteriorAsync`、A→B 快速连切、`cancelPending()`、`setCameraBlender()`、`teleportPlayerBlender()` 全部保持原有确定性通过。
3. **真实 GPU 截图视觉验收（对比旧版 `v3_slice*` 截图）**：
   - **食堂就餐图**：清晰可见拉丝不锈钢卷边五格凹槽、格底暗部层次、青白瓷汤碗釉面高光、辣椒炒肉/番茄炒蛋/紫菜蛋花汤/米饭的真实立体浇头与光泽、瓷筷架上的细尖竹筷与羽化轻烟，且坐姿视角平顺自然、无提示条遮挡餐盘。
   - **单车骑行图**：清晰可见优雅后掠银色铝合金弯把、鹅颈把立与顶盖螺栓、压纹赤陶握把、双侧刹把与弧形黑线管、右侧高光黄铜车铃及下缘探出的铁丝车筐与书本；按 `G` 可见拨锤敲击动作，转弯时画面带柔和压弯倾角。
   - **晨池与鹿苑图**：水池彻底告别生硬白塑料圈，呈现柔和羽化水波纹与金色鱼食微粒；鹿苑呈现暖金呼吸萤火与飘落红枫叶。
   - **篮球投篮图**：球面呈现真实 8 瓣凹槽黑缝与荔枝皮颗粒凹凸质感（无外凸黑环），飞行后旋清晰，球筐下悬挂立体尼龙编织篮网并在进球时翻花刷网。
   - **教室与报告厅图**：教室开启雨声后西窗外可见晶莹斜雨丝、室内光束中有金色微尘浮动；报告厅弹奏时底部 3D 琴键可见真实前倾下沉位移，琴键上方飘起细腻暖金音尘。
