# V3 室内真景深视差窗景与立体窗框升级蓝图（Anti-Wall True-Depth Parallax Window Vista Blueprint）

> **文档定位**：面向 `he xhigh` 实现代理与 `he medium` 视觉/零泄漏验收代理的**毫米级对齐、零 GLB 改动、零纹理泄漏工程规范**。
> **核心目标**：彻底根治用户一针见血指出的视觉痛点——**“能不能不要让窗户只是像一堵墙一样的啊”**。

---

## 0. 真实 GPU 截图诊断与根因审计（Grounded Visual Audit）

逐帧复核 `screenshots/` 现网真实截图与 `blender/generators/interiors.py` 源码后，当前室内窗户“像贴在墙上的纯色塑料板/白墙”由以下 **4 个具体根因** 叠加造成：

1. **`mat_int_daylight_win` 完全不透明且无景深（全 6 个有窗室内共性）**
   - 在 `interiors.py` 中，所有窗户玻璃均为厚度 `6cm` 的实心不透明浅青白方块（`int_daylight_win`）。由于 7 个室内包位于 `X = 310..600` 的独立世界坐标区（远离室外主校园且已烘焙 Cycles RGB GI 光照贴图），窗面既无室外校园建筑/香樟树/梅溪湖天际线，玩家走动时也**完全没有真实三维视差（0 Parallax）**。
2. **严重缺失立体窗套内凹阴影槽（Reveal Cavity）、窗台石（Sill）、推拉窗扇中梃（Mullions）与执手五金**
   - **教室 `classroom`（`v3_craft_classroom_rain.png`）**：西墙 3 扇窗无任何外框、无中梃、无突出窗台板，2 根深蓝窗帘圆柱甚至无顶杆悬空贴墙，整扇窗宛如贴在米色护墙板上的浅青色白板。
   - **接待室 `office`（`v2_int_office_furniture.png`）**：东墙 `3.60m × 1.90m` 巨幅窗完全无框无台，像一块挂在发财树旁的白色投影幕布。
   - **美术画室 `art_studio`（`v2_int_art_studio_stools.png`）**：东墙 3 扇高窗仅有上下两根孤立黑横条，无左右竖框、无画室宽窗台、无推拉窗扇分割。
   - **食堂 `canteen`（`v3_craft_canteen_tray.png`）**：北墙 6 扇窗虽有粗黑外框，但内部是死白平面、无上亮子横梁与窗台石；东墙 3 扇 `3.60m × 2.30m` 大窗则**完全无框**。
   - **体育馆 `gym`（`v3_craft_basketball_gym.png`）**：东西两侧高窗上部为纯青色平面方块卷帘（`apron_blue`，缺少卷帘底杆与拉珠细节），下部为死白方块；且需注意**西墙南端第 1 扇窗（`wy = -7.2`）已被西侧黑色舞台大屏墙体（`X ∈ [411.05, 411.19], Y ∈ [249.70, 255.10]`）完全遮挡**，绝不可盲目外凸窗框穿出大屏！
   - **寝室 `dorm`**：北侧已有真实敞开式推拉玻璃阳台门与铁艺栏杆，但栏杆外 `Y = 269.50` 处是一块毫无窗户细节的纯砖红平板，其上方 `Y = 270.25` 叠着一块刺眼的浅青色 `int_daylight_win` 方块。
3. **零玻璃物理菲涅尔反射（Fresnel）与窗框环境光遮蔽暗角（Reveal AO）**
   - 掠射角看窗户时毫无玻璃高光与天空反射，窗框交界处无内凹暗部过渡，进一步强化了“发光贴纸感”。
4. **与时段情绪（`morning` / `sunset` / `dusk`）及教室细雨（`rainOn`）脱节**
   - 切换夕阳/黄昏或开启教室雨声时，窗面保持恒定死白浅青色，无晚霞金光、无黄昏对楼亮灯、无阴雨银灰云层与柔和体积光束变化。

---

## 1. 刚性工程红线（Hard Constraints）

1. **严禁触碰任何 `.glb` 与 `blender/` 文件**：所有 7 个室内 GLB 刚完成 Cycles RGB GI 烘焙，窗景与立体窗框必须在运行时由 `src/sandbox/` 按需挂载，同时禁止修改 `src/world/`、`src/engine/`、`src/systems/`。
2. **零纹理泄漏（`activeTextureCount` & `scene.textures.length` 退室 `delta === 0`）**：
   - 本方案采用 **100% 纯解析式 GLSL `ShaderMaterial`（0 张外部贴图、0 张 `DynamicTexture`）** 驱动五层真视差窗景门户与体积阳光束，配合微粗糙度 `PBRMaterial` 塑造深炭灰阳极氧化铝窗框与暖白窗台石。
   - 即使在室内激活期间，`activeTextureCount` 与 `scene.textures.length` 增量均为 **`0`**；所有 `Mesh`、`PBRMaterial`、`ShaderMaterial` 均逐一注册至房间级 `ResourceScope`（`roomScope.own(...)`），并在 `onInteriorExited` 时干净销毁。
   - **共享 HDRI 保护铁律**：销毁房间自建 `PBRMaterial` 时必须调用 `mat.dispose(false, false)`（`forceDisposeTextures = false`），**严禁**销毁场景共享 `CAMPUS_SUNNY_HDRI` 或遍历 `scene.materials`。
3. **零冷启动开销**：仅当 `onInteriorEntered` 进入 6 个有窗室内（`classroom`, `canteen`, `gym`, `art_studio`, `office`, `dorm`；`auditorium` 为封闭声学报告厅，直接跳过）时惰性构建，首屏冷启动 0 请求、0 额外网格。
4. **极致轻量预算**：任意单室内新增窗框建筑构件 + 视差门户平面 + 柔和阳光束总面数严格控制在 **`<= 1,100 tris`**（远低于 `1,500 tris` 上限），同材质静态窗框/窗台采用 `Mesh.MergeMeshes(parts, true, true)` 合并，单房间总新增 Draw Calls **`<= 5`**，新增纹理数 **`0`**。

---

## 2. 六大有窗室内逐窗毫米级坐标清单（Blender World → Babylon World）

> **坐标映射契约（`src/world/coords.ts`）**：
> - Blender 右手系 Z-up `(bx, by, bz)`（`+X` 东、`+Y` 北、`+Z` 上） $\longrightarrow$ Babylon 左手系 Y-up `(-bx, bz, -by)`。
> - 站在室内向窗外观察的正交局部基 `(uRight, uUp, uOutward)`（Babylon 世界空间单位向量，满足 `uRight = cross(uUp, uOutward)`）：
>   - **朝西窗（Blender `-X` 外法线）**：`uOutward = (+1, 0, 0)`，`uUp = (0, +1, 0)`，`uRight = (0, 0, -1)`
>   - **朝东窗（Blender `+X` 外法线）**：`uOutward = (-1, 0, 0)`，`uUp = (0, +1, 0)`，`uRight = (0, 0, +1)`
>   - **朝北窗（Blender `+Y` 外法线）**：`uOutward = (0, 0, -1)`，`uUp = (0, +1, 0)`，`uRight = (-1, 0, 0)`
> - **零 Z-Fighting 铁律**：所有视差玻璃门户平面统一向室内方向精确内移 **`+8mm`（`0.008m`）**（`dorm` 远景天幕在砖墙前内移 **`40mm`**），完全覆盖原 `int_daylight_win` 浅青色表面且与已有深色窗框、窗帘、护墙板、舞台大屏 **0 共面冲突**。

### 2.1 全量窗口几何与深度对齐总表

| 房间 ID | 墙面 / 数量 | 原 `int_daylight_win` 内表面 (Blender) | 新视差玻璃平面中心 (Blender `[bx, by, bz]`) | 新视差玻璃平面中心 (Babylon `[x, y, z]`) | 门户尺寸 `W × H` (m) | 已有构件避让与硬件升级策略 | 窗外景深朝向主题 (`uVistaProfile`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`classroom`**<br>麓学楼 2F<br>`origin=[560,260,0]`<br>`size=[8.6,10.8,3.55]` | 西墙 (`-X`)<br>**3 扇** | `bx = 555.780`<br>`by ∈ {257.4, 260.8, 263.6} ± 1.075`<br>`bz ∈ [1.025, 2.975]` | W1: `[555.788, 257.40, 2.00]`<br>W2: `[555.788, 260.80, 2.00]`<br>W3: `[555.788, 263.60, 2.00]` | W1: `[-555.788, 2.00, -257.40]`<br>W2: `[-555.788, 2.00, -260.80]`<br>W3: `[-555.788, 2.00, -263.60]` | `2.16 × 1.96` | 避让 `cy ± 0.98` 深蓝窗帘圆柱（`bx ∈ [555.75, 555.97]`）及 `bz ≤ 1.15` 护墙板；补齐 **`7.8cm` 深外框 + `14.5cm` 暖白窗台石 + 双扇推拉中梃/上亮子横梁/月牙锁 + 顶部窗帘横杆** | **教学楼内庭（Profile 0）**：对面麓山红砖教学翼楼 + 操场香樟树冠 + 远景梅溪湖高楼 |
| **`canteen`**<br>一楼食堂<br>`origin=[365,260,0]`<br>`size=[28.0,22.0,4.4]` | 北墙 (`+Y`)<br>**6 扇** | `by = 270.920`<br>`cx ∈ {356,360,364,368,372,376} ± 1.46`<br>`bz ∈ [1.20, 3.50]` | N1..N6 (`cx = 356..376`, 步长 `4.0`):<br>`[cx, 270.912, 2.35]` | N1..N6:<br>`[-cx, 2.35, -270.912]` | `2.92 × 2.30` | **保留原黑框**（原竖梃内表面 `by = 270.870` 自然凸出玻璃 `4.2cm`！）；避让 `bz ≥ 3.64` 空调与安全出口灯；增补**底框下 `14cm` 窗台石 (`bz ∈ [1.075, 1.132]`) + 内加深窗套 + `bz = 2.92` 上亮子横梃 + 推拉内扇框与执手** | **一层林荫步道（Profile 1）**：近景低矮香樟枝叶与树干 + 阳光步道草坪 + 红砖连廊 |
| **`canteen`**<br>一楼食堂 | 东墙 (`+X`)<br>**3 扇** | `bx = 378.920`<br>`cy ∈ {254.0, 259.0, 264.0} ± 1.80`<br>`bz ∈ [1.20, 3.50]` | E1: `[378.912, 254.00, 2.35]`<br>E2: `[378.912, 259.00, 2.35]`<br>E3: `[378.912, 264.00, 2.35]` | E1: `[-378.912, 2.35, -254.00]`<br>E2: `[-378.912, 2.35, -259.00]`<br>E3: `[-378.912, 2.35, -264.00]` | `3.62 × 2.32` | 原窗**完全无框**；新建 **`8.8cm` 深炭灰外窗套 + `15cm` 倒角暖白窗台石 + 三联推拉窗扇双竖梃 (`cy ± 0.60`) + `bz = 2.92` 上亮子横梁 + 双执手** | **一层林荫步道（Profile 1）**：与北墙同源一楼绿荫庭院视角 |
| **`gym`**<br>二楼体育馆<br>`origin=[425,260,0]`<br>`size=[28.0,24.0,10.5]` | 西墙 (`-X`)<br>**3 扇外露**<br>*(跳过 `cy=252.8`)* | `bx = 411.080`<br>`cy ∈ {256.4, 263.6, 267.2} ± 0.675`<br>下部透光区 `bz ∈ [1.32, 3.84]` | GW1: `[411.088, 256.40, 2.58]`<br>GW2: `[411.088, 263.60, 2.58]`<br>GW3: `[411.088, 267.20, 2.58]` | GW1: `[-411.088, 2.58, -256.40]`<br>GW2: `[-411.088, 2.58, -263.60]`<br>GW3: `[-411.088, 2.58, -267.20]` | `1.33 × 2.53` | **关键避让**：跳过 `wy = -7.2 (cy = 252.8)`（被西侧黑色舞台大屏 `by ∈ [249.7, 255.1], bx ≤ 411.19` 遮挡）；**保留原黑框 (`bx = 411.110`) 与上部蓝卷帘 (`bz ∈ [3.88, 5.08]`)**；增补**内凹窗套沿、下部 `bz = 2.32` 护栏横梃、`bz = 3.90` 卷帘铝合金配重底杆、底部倒角窗台石** | **二楼高空场馆（Profile 2）**：高远开阔晴空流云 + 底部高处香樟树梢 + 远眺梅溪湖塔楼群 |
| **`gym`**<br>二楼体育馆 | 东墙 (`+X`)<br>**4 扇外露** | `bx = 438.920`<br>`cy ∈ {252.8, 256.4, 263.6, 267.2} ± 0.675`<br>下部透光区 `bz ∈ [1.32, 3.84]` | GE1: `[438.912, 252.80, 2.58]`<br>GE2: `[438.912, 256.40, 2.58]`<br>GE3: `[438.912, 263.60, 2.58]`<br>GE4: `[438.912, 267.20, 2.58]` | GE1: `[-438.912, 2.58, -252.80]`<br>GE2: `[-438.912, 2.58, -256.40]`<br>GE3: `[-438.912, 2.58, -263.60]`<br>GE4: `[-438.912, 2.58, -267.20]` | `1.33 × 2.53` | 同西墙：**保留原黑框 (`bx = 438.890`) 与上部天蓝卷帘**，玻璃退后框面 `2.2cm`，补齐内套沿、`bz = 3.90` 卷帘金属底杆、`bz = 2.32` 安全横梃与 `bz = 1.21` 窗台石 | **二楼高空场馆（Profile 2）**：开阔天空 + 树冠顶层 + 远山天际线 |
| **`art_studio`**<br>2F 美术画室<br>`origin=[520,260,0]`<br>`size=[11.0,12.0,3.8]` | 东墙 (`+X`)<br>**3 扇** | `bx = 525.420`<br>`cy ∈ {256.8, 260.2, 263.6} ± 1.15`<br>`bz ∈ [0.975, 3.125]` | A1: `[525.412, 256.80, 2.05]`<br>A2: `[525.412, 260.20, 2.05]`<br>A3: `[525.412, 263.60, 2.05]` | A1: `[-525.412, 2.05, -256.80]`<br>A2: `[-525.412, 2.05, -260.20]`<br>A3: `[-525.412, 2.05, -263.60]` | `2.31 × 2.10` | 包覆原孤立上下黑条（`bz = 0.96 / 3.14, bx ∈ [525.37, 525.47]`，外包 `5mm` 消除共面），补齐**左右竖向深窗套 (`8.5cm` 深) + `14.5cm` 画室宽窗台石 (`bz ∈ [0.855, 0.915]`) + 双扇推拉中梃 + `bz = 2.62` 采光上亮子 + 执手** | **艺术馆花园（Profile 3）**：2F 东向柔光庭院、茂密香樟/银杏树冠与红砖艺术馆侧翼 |
| **`office`**<br>2F 行政接待室<br>`origin=[600,260,0]`<br>`size=[9.0,7.6,3.45]` | 东墙 (`+X`)<br>**1 扇宽景窗** | `bx = 604.420`<br>`by ∈ [258.20, 261.80]`<br>`bz ∈ [0.95, 2.85]` | O1: `[604.412, 260.00, 1.90]` | O1: `[-604.412, 1.90, -260.00]` | `3.62 × 1.92` | 原窗**完全无框**；避让东北角发财树花盆（`by ≥ 262.36`，余量 `0.44m`）；新建 **`9.0cm` 深炭灰外窗套 + `15cm` 暖米白大理石质感窗台板 (`bz ∈ [0.855, 0.912]`) + 三分格行政观景窗梃 (`by = 259.30 / 260.70` 中央大景窗 + 两侧平开扇) + `bz = 2.42` 上横梁 + 双执手** | **麓山楼红砖礼仪院落（Profile 0）**：庄重麓山红砖教学翼楼白石腰线 + 庭院桂花/香樟树冠 + 梅溪湖远景 |
| **`dorm`**<br>B1 学生寝室<br>`origin=[480,260,0]`<br>`size=[4.2,6.4,3.15]` | 北阳台外远景 (`+Y`)<br>**1 幅天幕景深面** | 阳台门已真开敞 (`by = 263.20`)；栏杆外假砖墙 `by = 269.50`、假青块 `by = 270.25` | D1: `[480.00, 269.460, 4.10]` | D1: `[-480.00, 4.10, -269.460]` | `16.00 × 9.40`<br>(`bz ∈ [-0.6, 8.8]`) | **完全保留原有敞开阳台门、真透明推拉门扇 (`glass_rail`)、深蓝褶皱窗帘与 `by = 264.92` 铁艺栏杆**；仅在栏杆外 `4.54m`（假砖墙前 `4cm`）挂设**无玻璃暗角模式 (`uGlassStrength = 0.0`)** 的全幅视差校园红砖翼楼+树冠+动态流云天幕，一举遮盖无窗死砖块与青色方块！ | **寝室阳台开敞远景（Profile 4）**：对面红砖公寓/教学楼立面（黄昏亮暖灯）+ 楼下摇曳香樟树顶 + 动态天空 |

---

## 3. 三维建筑窗框与五金构造设计（彻底消除“墙面贴纸感”）

为什么真窗户一眼就能看出不是墙？因为人类视觉通过 **① 墙厚方向 `7–10cm` 的内凹阴影腔（Window Reveal Cavity）、② 底部挑出墙面 `14–15cm` 接住顶光的窗台石（Window Sill Ledge）、③ 错层叠合的铝合金推拉窗扇中梃与月牙锁五金** 来感知“墙体被凿穿了”。

### 3.1 双核心 PBR 建筑材质（每室仅 2 个材质实例，0 贴图）

```ts
// 1. 中国校园经典深炭灰阳极氧化铝合金窗框 / 窗梃 / 月牙锁五金
const frameMat = new PBRMaterial(`V3_WIN_FRAME_MAT_${roomId}`, scene);
frameMat.albedoColor = new Color3(0.19, 0.21, 0.24);
frameMat.metallic = 0.68;
frameMat.roughness = 0.38;
frameMat.environmentIntensity = 1.65; // 补偿室内 scene.environmentIntensity=0.25，赋予真实金属冷冽折光
scope.defer(() => frameMat.dispose(false, false)); // 严禁销毁共享 HDRI!

// 2. 暖白微倒角人造石 / 水磨石窗台板（接住室内顶灯与窗外天光漫反射）
const sillMat = new PBRMaterial(`V3_WIN_SILL_MAT_${roomId}`, scene);
sillMat.albedoColor = new Color3(0.90, 0.89, 0.86);
sillMat.metallic = 0.04;
sillMat.roughness = 0.42;
sillMat.environmentIntensity = 1.15;
scope.defer(() => sillMat.dispose(false, false));
```

### 3.2 模块化三维窗套剖面结构（从窗外玻璃面 `d = 0` 向室内 `+inward` 推进）

以单扇新建全套铝合金窗（`classroom`、`art_studio`、`office`、`canteen` 东墙）为例，沿室内法线 `inward` 的精确空间层次如下：

1. **`d = 0.000m`（离原 `int_daylight_win` 内表面 `+8mm`）**：**视差玻璃门户平面（Portal Glass Quad）**
   - `2 tris`，`needAlphaBlending = false` 不透明深度写入，彻底屏蔽原青白色块。
2. **`d = 0.000m .. +0.034m`**：**铝合金推拉内窗扇梃与上亮子横梁（Inner Sliding Sash & Transom Mullions）**
   - 上亮子横梁（Transom Bar）：位于窗高约 `74%` 处（如教室 `bz = 2.52m`），截面 `4.8cm（高）× 3.4cm（深）`，将窗户分为上部固定采光亮子与下部主推拉窗扇。
   - 推拉窗扇双错层竖梃（Meeting Stiles）：在两扇/三扇交界处做 `5.4cm（宽）× 3.4cm（深）` 竖梃 + 细微高低错缝框线，还原国内中学标准国标 90 系列铝合金推拉窗比例。
   - 金属月牙锁/执手（Casement / Sliding Latch Handle）：在主中梃 `bz ≈ 1.55–1.72m` 人手高度处，布置 `2.2cm × 8.5cm × 1.6cm` 底座 + 微倾锁柄（2 个微型盒体 = `24 tris`），近距离（如教室窗边自习座位 `X = 557.55`）侧看立体感极强！
3. **`d = -0.068m .. +0.082m`**：**深内凹外窗套（`8.2cm` Deep Shadow Reveal Outer Frame）**
   - 顶框（Lintel）、底框（Base Track，带双滑轨微阶梯）、左右竖框（Jambs）环绕玻璃四周，向室内挑出玻璃面 **`7.8–8.8cm`**，同时向墙体方向回包覆盖原 `int_daylight_win` 侧面厚度（`6cm`），杜绝任何斜视角漏青边，并在玻璃四周形成真实的立体深窗洞折影。
4. **`d = -0.068m .. +0.142m`**：**挑出式微倒角暖石窗台板（Beveled Protruding Window Sill Ledge）**
   - 位于底框正下方，左右各伸出外竖框外侧 **`6–8cm`（俗称“窗台耳朵”）**，向室内挑出墙面 **`13.5–15.0cm`**，厚度 `4.8cm` + 前缘上沿 `1.2cm` 倒角压条（2 个盒体叠合模拟斜切前鼻）。
5. **房间专属精细件**：
   - **`classroom`**：在 3 扇窗上方 `bz = 3.21m, bx = 555.86m` 处增设深灰铝合金**窗帘横杆 + 两端墙托支架**，让原本悬空的 6 根深蓝窗帘圆柱真正“挂在杆上”。
   - **`canteen` 北墙 & `gym` 东西墙**：不重复包覆已有粗黑外框，仅在框内侧增加深套内沿、底部窗台石、内层上亮子/安全横梃；`gym` 在既有天蓝卷帘下沿（`bz = 3.90m`）增设**铝合金圆柱/方管卷帘底坠杆 + 右侧垂落拉珠细杆**，瞬间把死板蓝方块变成真实防眩遮阳卷帘！
6. **网格合并与零孤儿节点**：
   - 构建期所有临时子盒体放入 `frameParts[]` 与 `sillParts[]`，末尾调用 `Mesh.MergeMeshes(frameParts, true, true)`（`disposeSource = true` 立即销毁临时散件），最终整个房间仅生成 **1 个 `V3_WIN_FRAMES_<id>` 网格** 与 **1 个 `V3_WIN_SILLS_<id>` 网格**，均设 `isPickable = false; checkCollisions = false;`，交由 `roomScope.own(...)` 托管。

---

## 4. 自定义 GLSL 五层真景深视差窗外门户（`windowVistaShader.ts`）

### 4.1 连续全景视差射线数学模型（同墙多窗共享同一片真实窗外世界！）

同一面墙上的多扇窗户（如教室西墙 3 扇窗、食堂北墙 6 扇窗、画室东墙 3 扇窗）**绝不能各自重复克隆同一棵树同一栋楼**！
在 `windowVistaShader.ts` 中，我们将坐标拆分为两个正交尺度：
1. **单窗局部 UV `vUv ∈ [0, 1]²`**（配合 `uPaneSize = vec2(widthM, heightM)`）：用于计算 `z = 0m` 玻璃表面的**窗框内凹 AO 暗角、中梃投影、斜向玻璃冷高光带**。
2. **同墙共享世界锚点 `uWallOrigin`**：计算像素在墙面切平面上的真实米制坐标 `wallPosM`，再沿视线向量 `V = normalize(vWorldPos - uCameraPos)` 投射到窗外距离 `depthM` 的虚拟景深层：

```glsl
vec3 viewRay = vWorldPos - uCameraPos;
vec3 V = normalize(viewRay);

// 在窗户局部正交基 (uRight, uUp, uOutward) 下分解视线方向
float vRight = dot(V, uRight);
float vUp    = dot(V, uUp);
// 掠射角平滑保护：防止玩家贴墙极斜视时远处剪影无限拉伸
float vOut   = max(dot(V, uOutward), 0.18);

// 相对于整面墙中心锚点的真实米制坐标 (同墙 3~6 扇窗连续拼接同一幅校园长卷!)
vec3 relWall = vWorldPos - uWallOrigin;
vec2 wallXY  = vec2(dot(relWall, uRight), dot(relWall, uUp));

// 距离玻璃后方 depthM (米) 处的真实三维射线交点 (米制平面坐标)
vec2 projectOutdoor(float depthM) {
  return wallXY + (vec2(vRight, vUp) / vOut) * depthM;
}
```

**物理效果验证**：
- 当玩家在教室内**左右走动**（改变 `uCameraPos` 沿 `uRight` 分量）：`z = 4.8m` 的近景香樟枝叶相对窗梃产生大幅度位移，`z = 16m` 的对面红砖教学楼产生中幅立体滑移，`z = 55m` 的梅溪湖高楼缓慢移动，`z = ∞` 的天空云层与太阳光晕仅随视线角度变化——**站在窗前晃动视角即可获得肉眼可见的真实窗外三维空间纵深**！
- 当玩家**走近窗户**（减小 `|vWorldPos - uCameraPos|`）：视野张角自然变宽，原本藏在左右窗框后的香樟树冠与教学楼侧翼自然滑入视野，与真实开洞玻璃窗的几何光学完全一致！

### 4.2 五层程序化景深合成管线（纯 GLSL，0 贴图，无限清晰度）

| 景深层 | 虚拟距离 | 视觉内容与麓山梅溪湖校园特征 | 时段（`uMoodMix`）与细雨（`uRain`）动态响应 |
| :--- | :--- | :--- | :--- |
| **Layer 1**<br>天空、流云与太阳光晕 | `z = ∞`<br>（纯射线方向 `V`） | 严格对齐室外 `atmosphere.ts` 三时段天顶/中天/地平线三段渐变；4 阶旋转 FBM 立体层积云（随 `uTime` 缓慢飘移，含向阳亮顶与背光云底体积明暗）；方向性太阳柔光晕（Halo）。 | **`morning`**：清透蔚蓝天 + 洁白阳光云；<br>**`sunset`**：鎏金橘粉晚霞 + 琥珀金边云；<br>**`dusk`**：深邃靛蓝暮色 + 稀疏微星；<br>**`uRain -> 1`**：天光平滑转为潇湘烟雨银灰青色，云量加厚、直射日晕消隐。 |
| **Layer 2**<br>梅溪湖远山与湖畔天际线 | `z = 55.0m` | 柔和起伏的岳麓/梅溪湖远山轮廓线 + 错落有致的梅溪湖现代高层住宅/塔楼剪影（分段哈希高度与退台屋顶）+ 大气透视空气雾（Aerial Perspective Haze）。 | 白天融入淡蓝远雾；`sunset` 染暖紫霞雾；**`dusk` 时段高楼立面点亮星星点点的暖黄万家灯火（`hash21` 栅格化随机亮窗 + 微弱呼吸闪烁）**！ |
| **Layer 3**<br>中景麓山红砖教学楼/院落 | `z = 16.0m`<br>*(Profile 2 高空体育馆降权下移)* | 标志性**麓山梅溪湖暖红砖教学翼楼立面**（`rgb(0.66, 0.31, 0.24)` 红砖墙体 + 象牙白石材水平腰线/檐口压顶 + 灰蓝坡屋顶天际线 + 规整阵列式深灰铝合金凹窗格与底层走廊拱廊）；按 `uVistaProfile` 区分一楼平视（`canteen`）、二楼标准平视（`classroom`/`office`/`art_studio`/`dorm`）与体育馆高空俯视（`gym`）。 | `morning` 受清朗天光漫射；`sunset` 红砖立面披上浓郁暖金斜阳；**`dusk` 时段对面教学楼教室窗户透出柔和温暖的晚自习橘黄灯光**；`uRain` 下红砖湿润微暗并笼罩薄雨雾。 |
| **Layer 4**<br>近景摇曳香樟树冠枝叶 | `z = 4.8m` | 从窗洞左右两侧及下沿探入视野的**多层有机香樟树冠团簇与斜伸枝干**（多层带风摆相位的圆润叶丛 SDF + 边缘碎叶 FBM 镂空，向阳叶尖透亮嫩绿、树冠内侧冷绿背光），随 `sin(uTime * 1.35 + phase)` 轻柔微风摇曳（雨天风摆频率略增）。 | 提供**最强烈的近距视差参照物**！`sunset` 叶缘镶金边；`dusk` 化作静谧深青剪影；`canteen`（1F）可见树干分叉与茂密中下冠，`gym`（2F 高窗）仅在窗底掠过树梢顶冠。 |
| **Layer 5**<br>物理玻璃菲涅尔反射与深框 AO | `z = 0.0m`<br>*(门户平面 `vUv`)*<br>*(`dorm` 设 `uGlassStrength = 0`)* | 1. **Schlick Fresnel 掠射反射**：`F = 0.04 + 0.34 * pow(1.0 - clamp(dot(-V, uOutward), 0.0, 1.0), 4.2)`，混合室外天空漫反射与极克制的室内顶灯暖白虚影，侧看玻璃油润通透；<br>2. **斜向玻璃清漆高光带**：随视角微移的柔和双斜线玻璃折光带（强度 `0.045`）；<br>3. **窗套内凹环境光遮蔽（Reveal & Mullion AO Vignette）**：距四周边框 `0..11cm` 及中梃/上亮子两侧 `0..4.5cm` 处施加平滑接触暗影，让玻璃在视觉上真正“深嵌进金属框槽里”；<br>4. **雨天窗面微雾冷泽（`uRain`）**：开启细雨时玻璃边缘泛起轻微湿冷雾气凝结感。 | `needAlphaBlending = false`（纯不透明输出），**0 半透明排序伪影**，与教室前景半透明雨丝/微尘完美硬件深度融合！ |

### 4.3 Babylon.js 7 `ShaderMaterial` 精确 Uniform 与安全契约

- **顶点属性（Attributes）**：`["position", "uv"]`
- **Uniform 列表**：
  ```ts
  uniforms: [
    "world",
    "worldViewProjection",
    "uCameraPos",      // Vector3: scene.activeCamera.globalPosition
    "uRight",          // Vector3: 窗户局部右向单位向量 (Babylon)
    "uUp",             // Vector3: (0, 1, 0)
    "uOutward",        // Vector3: 指向窗外的单位法向量 (Babylon)
    "uWallOrigin",     // Vector3: 同墙共享世界中心锚点 (Babylon)
    "uPaneSize",       // Vector2: 单扇窗宽高 (meters)
    "uMullionLayout",  // Vector3: (verticalCols: 1|2|3, transomRatioY: 0..1, glassStrength: 0|1)
    "uTime",           // float: 秒级累计时间
    "uMoodMix",        // Vector2: (sunsetWeight 0..1, duskWeight 0..1) 平滑插值!
    "uRain",           // float: 0..1 (教室细雨平滑过渡权重，其余房间恒为 0)
    "uVistaProfile",   // float: 0=教学院落, 1=一楼林荫, 2=二楼高空场馆, 3=艺术花园, 4=寝室开敞远景
    "uVistaSeed",      // float: 墙面确定性随机种子，确保同房间不同墙窗景自然错落
  ]
  ```
- **Babylon 7 / ANGLE D3D11 渲染安全要点**：
  1. `needAlphaBlending: false`，`backFaceCulling: false`（彻底杜绝左手系负缩放/法线翻转导致的单面隐形风险！）。
  2. 所有 GLSL 循环边界必须为编译期整型常量（如 `for (int i = 0; i < 4; i++)`），不使用依赖 `GL_OES_standard_derivatives` 的 `fwidth`，兼容 WebGL1/WebGL2 全后端。
  3. 色彩亮度区间严格对齐 `createScene.ts` 的 `SKY_FRAGMENT`（`0.03 .. 1.32`），在场景全局 `TONEMAPPING_ACES` 与室内 `bloomWeight = 0.07` 下既通透自然，又绝不过曝刺眼。
  4. `uMoodMix` 在 `WindowVistaActivity.update(frame)` 中按 `1 - exp(-dt * 3.2)` 对目标时段（`morning -> (0,0)`, `sunset -> (1,0)`, `dusk -> (0,1)`）做阻尼收敛，切换时段时窗外天色、云彩与万家灯火丝滑渐变！

---

## 5. 柔和体积阳光束（Volumetric Daylight Shafts）与教室雨景微尘协同

### 5.1 超轻量体积斜射天光束（`windowShaftShader` in `windowVistaShader.ts`）

为了让窗户真正成为“向室内倾泻自然光的开口”而非仅仅是墙上的显示屏：
- **几何构造**：在每扇主采光窗内侧（距玻璃向室内 `0.18m .. 1.65m`），布置 **2 片交叉微倾的梯形光束薄片（`4 tris / 窗`）**，沿斜下方 `~28°` 柔和投向室内课桌、画架、餐桌或木地板，所有光束薄片合并为单房间唯一网格 `V3_WIN_SHAFTS_<roomId>`（仅 **1 个 Draw Call**）。
- **解析式消边着色器（0 贴图，永不露硬边）**：
  - `needAlphaBlending: true`，`alphaMode = Engine.ALPHA_ADD`，`disableDepthWrite = true`，`backFaceCulling = false`。
  - 片元着色器同时乘以 **四边 UV 羽化（`smoothstep`）** + **视线掠射角法线衰减 `pow(abs(dot(N, V)), 1.35)`**（当玩家穿行光束或正对薄片边缘时自动消隐，绝不出现纸片穿帮！）。
  - **情绪与天气联动**：
    - `morning`：清透暖象牙晨光 `rgb(1.00, 0.96, 0.86)`，峰值不透明度 `0.075`；
    - `sunset`：浓郁琥珀金斜阳 `rgb(1.00, 0.72, 0.38)`，峰值不透明度 `0.105`；
    - `dusk`：静谧暮蓝微光 `rgb(0.42, 0.56, 0.88)`，峰值不透明度降至 `0.015`；
    - `uRain`：乘以 `(1.0 - 0.85 * uRain)`，开启阴雨时直射光束柔和隐退，与窗外阴云完全自洽！

### 5.2 与 `classroomAtmosphere.ts` 雨丝及微尘的毫米级协同规范

在 `classroom` 西墙（3 扇窗）中，各层沿 Blender `X` 轴（从西侧窗外向东侧室内推进）的深度次序经过严格物理排布，实现**硬件深度缓冲天然遮挡 + 子窗格无穿插**：

```text
Blender X (West -> East into classroom):
  555.720 .. 555.780 : 原 GLB 不透明 int_daylight_win 方块
  555.788            : [不透明] 新视差窗景玻璃平面 (V3_WIN_PORTAL_classroom_west, +8mm 零 Z-fighting)
  555.800 .. 555.806 : [半透明] 教室窗面斜落靛青雨丝 (离玻璃内表面仅 +1.2~1.8cm，均值 ~1.5cm!)
  555.788 .. 555.822 : [不透明] 推拉窗扇中央竖梃 (by = cy) 与上亮子横梁 (bz = 2.52m)
  555.715 .. 555.866 : [不透明] 7.8cm 深炭灰阳极氧化铝外窗套
  555.715 .. 555.925 : [不透明] 14.5cm 挑出暖白倒角窗台石 (bz ∈ [0.945, 1.000])
  555.750 .. 555.970 : [不透明] 原 GLB 左右两侧深蓝窗帘褶皱圆柱 (by = cy ± 0.98)
  555.920 .. 559.100 : [半透明] 课桌区浮动暖金阳光微尘 + 柔和斜射体积光束
```

对 [`src/sandbox/activities/classroom/classroomAtmosphere.ts`](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomAtmosphere.ts) 做以下 **3 处精准微调（约 15 行）**：
1. **`RAIN_MIN_X / RAIN_MAX_X` 收束至玻璃内侧 `~1.5cm`**：
   - 由 `555.794 .. 555.812` 调整为 **`555.800 .. 555.806`**（紧贴 `555.788` 玻璃表面内侧 `1.2–1.8cm`，且严格位于中梃前表面 `555.822` 与窗台前缘 `555.925` 后方）。
2. **`WINDOW_PANES_Y` 细分为 6 个净玻璃子窗格，避开中央推拉竖梃与上亮子横梁**：
   - 原 3 个大区间拆为绕开每扇窗中央竖梃 `cy ± 0.055m`（`cy ∈ {257.4, 260.8, 263.6}`）与两侧窗帘的 **6 个净玻璃子区间**：
     ```ts
     const WINDOW_PANES_Y = [
       [256.58, 257.33], [257.47, 258.22],
       [259.98, 260.73], [260.87, 261.62],
       [262.78, 263.53], [263.67, 264.42],
     ] as const;
     ```
   - `RAIN_MIN_Z` 设为 **`1.12`**（高于窗台底框 `1.06`），`RAIN_MAX_Z` 设为 **`2.46`**（低于上亮子横梁下沿 `2.496`），`54` 条雨丝均匀分布在 6 扇主推拉玻璃净面上（每扇 9 条），**从任何角度观看都绝不切割铝合金窗梃或窗台石**！
3. **微尘情绪联动**：保留琥珀微尘在 `morning` / `sunset` 下的温暖透亮感，在 `dusk` 时段柔和降低 `dustAlpha` 至 `0.42`，避免黄昏室内微尘过亮突兀。

---

## 6. 反过度设计文件架构与执行轨道规划（Implementation Track Plan）

### 6.1 轨道切分决策：推荐 **单轨内聚实现（1 Cohesive `he xhigh` Track）+ 独立验收轨（1 `he medium` Track）**

> **架构师裁决（Anti-Over-Engineering）**：
> 全部新增代码仅 **4 个高内聚模块（合计约 `780 LOC`）+ 2 个既有文件共 `~20 LOC` 微调**。由于 `windowRegistry.ts` 的窗洞坐标、`windowHardwareBuilder.ts` 的中梃/窗台厚度、`windowVistaShader.ts` 的中梃 AO 阴影槽与 `classroomAtmosphere.ts` 的雨丝平面存在**亚厘米级（毫米级）空间耦合**，强行拆成 2 个并行编码子代理反而引入跨轨常量同步风险。由 **1 个 `he xhigh` 子代理端到端一气呵成实现并跑通构建**，再交由 **1 个 `he medium` 子代理执行多房间多时段 GPU 截图与零泄漏自动化验收**，是最快、最稳、零返工的工程路径。
> *(注：若主控确实希望双轨并发，亦可按 `Track A: windowRegistry.ts + windowVistaShader.ts + windowHardwareBuilder.ts` 与 `Track B: windowVistaActivity.ts + index.ts + classroomAtmosphere.ts` 无重叠切分，两者文件交集严格为 `∅`。)*

### 6.2 精确文件清单（Exact File Manifest）

| 操作 | 文件路径 | 职责与行数预算 |
| :--- | :--- | :--- |
| **CREATE** | `src/sandbox/activities/windows/windowRegistry.ts` | 六大有窗室内（`classroom`, `canteen`, `gym`, `art_studio`, `office`, `dorm`）的精确 Blender 坐标、墙面分组、硬件样式枚举（`full` / `inner_upgrade` / `gym_roller` / `open_backdrop`）与 `uVistaProfile` 配置表（~160 LOC）。 |
| **CREATE** | `src/sandbox/activities/windows/windowVistaShader.ts` | 五层真景深视差门户 `ShaderMaterial` 工厂（天空流云 + 梅溪湖天际线万家灯火 + 麓山红砖教学楼 + 摇曳香樟树冠 + Schlick 菲涅尔玻璃反射与深框 AO）+ 柔和体积阳光束 `ShaderMaterial` 工厂（~270 LOC，**0 纹理**）。 |
| **CREATE** | `src/sandbox/activities/windows/windowHardwareBuilder.ts` | 生成 `7.8–9.0cm` 深阳极氧化铝外窗套、挑出 `14–15cm` 倒角暖石窗台板、推拉窗扇中梃/上亮子横梁/月牙锁执手、教室窗帘杆、体育馆卷帘金属配重底杆、门户平面与斜射光束薄片，按材质合并为 `<= 5` 个网格并全部注册入 `ResourceScope`（~250 LOC）。 |
| **CREATE** | `src/sandbox/activities/windows/windowVistaActivity.ts` | 实现 `FreeActivityPlugin`（`id: "free/window-vista"`, `zones: ["canteen", "gym", "dorm", "art_studio", "classroom", "office"]`）：管理房间级 `roomScope` 生命周期、每帧更新 `uCameraPos / uTime / uMoodMix / uRain`，并挂载 `window.__campusDebug.extensions.windows` 诊断接口（~140 LOC）。 |
| **EDIT** | `src/sandbox/index.ts` | 在 `FreeCampusMode` 中实例化并注册 `WindowVistaActivity`，通过窄闭包 `() => this.classroom.getUiState().rainOn` 注入教室细雨状态（仅 +5 行）。 |
| **EDIT** | `src/sandbox/activities/classroom/classroomAtmosphere.ts` | 将西窗雨丝对齐至新玻璃内侧 `X ∈ [555.800, 555.806]` 与 6 个净推拉窗格 `WINDOW_PANES_Y`、`Z ∈ [1.12, 2.46]`，确保零穿插窗梃与窗台（约 15 行微调）。 |
| **CREATE** *(he medium)* | `tests/verify_v3_windows.py` | Playwright + ANGLE D3D11 真实 GPU 自动化测试与多视角/多时段截图验收套件。 |

### 6.3 调试与自动化自检扩展接口（`window.__campusDebug.extensions.windows`）

`WindowVistaActivity` 必须在 `mount()` 时向 `window.__campusDebug.extensions.windows` 注册只读诊断对象（并在 `scope.defer` 中清理），供 `verify_v3_windows.py` 精确断言：

```ts
interface WindowVistaDebugState {
  activeRoomId: string | null;
  windowCount: number;        // 当前房间激活的视差窗总扇数 (classroom=3, canteen=9, gym=7, art_studio=3, office=1, dorm=1)
  portalMeshCount: number;    // 合并后的视差门户网格数 (1 或 2)
  hardwareTriangles: number;  // 当前房间新增窗框+窗台+门户+光束总三角面数 (必须 <= 1500)
  addedTextures: number;      // 新增纹理数 (必须恒为 0)
  mood: MoodMode;
  moodMix: [number, number];  // [sunsetWeight, duskWeight]
  rainWeight: number;         // 0..1
}
```

---

## 7. 零泄漏检查表与 `he medium` 视觉验收标准（`tests/verify_v3_windows.py`）

### 7.1 零泄漏与性能硬指标检查表（Zero-Leak & Budget Checklist）

- [ ] **构建与分包门禁**：`npm run typecheck` 0 错误、`npm run build` 成功、`npm run verify:dist` 全绿（入口静态闭包不含 `loadInterior.ts`，无禁用文件打入 `dist/`）。
- [ ] **冷启动零负担**：首屏室外加载完成后，`0` 个 `/models/interiors/` 请求、`0` 个 `/audio/` 请求，`extensions.windows.getState().activeRoomId === null`。
- [ ] **单室面数与纹理硬上限**：遍历全部 6 个有窗室内，每个房间的 `hardwareTriangles <= 1500` 且 `addedTextures === 0`。
- [ ] **进出全循环零纹理泄漏**：依次进入并退出 `classroom -> canteen -> gym -> art_studio -> office -> dorm`（含 `classroom -> office` 直接 A→B 切室），每次 `exitInterior()` 后断言：
  - `window.__campusDebug.getStats().activeTextureCount === baseTex`（**`delta === 0`**）
  - `scene.textures.length === baseSceneTexLen`（**`delta === 0`**）
  - 房间内所有 `V3_WIN_*` 网格均已 `isDisposed() === true`，无任何残留网格。
- [ ] **既有回归套件 100% 全绿**：`python tests/verify_v2.py` 与 `python tests/verify_v3_craftsmanship.py` 全部 PASS，控制台错误、页面异常、HTTP `>= 400` 均为 `0`。

### 7.2 `tests/verify_v3_windows.py` 必拍真实 GPU 截图矩阵与视觉验收判据

脚本须在 `1280×720` ANGLE D3D11 真实 GPU 模式下运行 `dist/`，采集以下 **9 张高信息量对比验证截图** 输出至 `screenshots/`：

1. **`screenshots/v3_win_classroom_morning.png` & `screenshots/v3_win_classroom_parallax_shift.png`**
   - **机位**：`classroom` 内先在课桌旁 `[558.2, 259.6, 1.42]` 朝西窗 `[555.7, 260.8, 1.95]` 拍摄，再横移 `1.8m` 至 `[558.2, 261.4, 1.42]` 朝同一扇中窗拍摄。
   - **判据**：彻底告别浅青平板！清晰可见深炭灰外窗套内凹阴影、`14.5cm` 暖白窗台石、双扇推拉中梃+月牙锁、顶部窗帘横杆；窗外呈现蔚蓝天空流云、麓山红砖对面教学楼与近景翠绿香樟枝叶，且两张横移截图中**窗外红砖楼与香樟树相对中央窗梃发生明显真三维视差位移**，室内投下柔和晨光束。
2. **`screenshots/v3_win_classroom_sunset.png`**
   - **机位**：同机位切换 `setMood('sunset', true)`。
   - **判据**：窗外天空转为橘金晚霞，对面红砖楼披上琥珀夕照，射入教室的体积光束转为温暖金琥珀色，玻璃边缘泛出暖色菲涅尔折光。
3. **`screenshots/v3_win_classroom_dusk.png`**
   - **机位**：同机位切换 `setMood('dusk', true)`。
   - **判据**：窗外转为深靛蓝暮色，**远处梅溪湖高楼与对面麓山教学楼点亮温暖的晚自习/万家灯火窗户**，直射光束自然消隐。
4. **`screenshots/v3_win_classroom_rain.png`**
   - **机位**：切回 `morning` 并开启 `extensions.classroom.toggleRain()`，窗边近景视角。
   - **判据**：窗外天色化作潇湘烟雨银灰云层，直射阳光束柔和隐退；靛青雨丝紧贴玻璃内表面（`~1.5cm`）在 6 个净玻璃窗格内自然滑落，**0 穿插中央铝合金竖梃、上亮子横梁或底部窗台石**。
5. **`screenshots/v3_win_canteen.png`**
   - **机位**：`canteen` 内 `[368.5, 261.5, 1.55]` 同时囊括北墙与东墙大窗（`lookAt [378.9, 267.5, 2.25]`）。
   - **判据**：东墙大窗补齐完整深炭灰三联推拉窗框与暖白窗台石，北墙保留原黑框并补齐上亮子横梃与窗台石；两面墙窗外均呈现一楼阳光林荫步道、近景香樟枝叶与红砖连廊。
6. **`screenshots/v3_win_gym.png`**
   - **机位**：`gym` 内 `[431.5, 258.5, 1.70]` 朝东侧篮架与高窗 `[438.9, 262.0, 3.0]` 拍摄（并验证西侧舞台大屏 `[411.2, 252.4, 3.2]` 无任何窗框穿模）。
   - **判据**：保留原深色窗框与上部天蓝遮阳卷帘，卷帘下沿新增真实金属配重底杆；下部窗洞展现二楼高空开阔蓝天白云、树梢顶冠与远景塔楼，彻底消除死白贴纸感。
7. **`screenshots/v3_win_art_studio.png`**
   - **机位**：`art_studio` 内 `[521.2, 258.2, 1.52]` 朝东墙画架与三联高窗 `[525.4, 261.0, 2.0]` 拍摄。
   - **判据**：原孤立上下黑条升级为完整 `8.5cm` 深外窗套 + 画室宽窗台板 + 推拉中梃与采光上亮子，窗外阳光绿树与柔和光束洒向木画架。
8. **`screenshots/v3_win_office.png`**
   - **机位**：`office` 内 `[600.2, 258.4, 1.48]` 朝接待沙发、发财树与东墙宽景窗 `[604.4, 260.4, 1.85]` 拍摄（兼顾 `dorm` 阳台天幕自动化检查）。
   - **判据**：原本像白投影幕布的无框白块升级为庄重的三分格深炭灰行政宽景窗 + 大理石质感暖白窗台板，窗外麓山红砖院落、香樟绿意与玻璃菲涅尔斜向清漆光泽层次分明。
