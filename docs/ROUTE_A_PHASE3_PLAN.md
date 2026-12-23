# ROUTE A · PHASE 3 审美诊断与并行工程实施蓝图
**（写实校园人物重塑 · 多层透光折跑楼梯间 · 梅溪湖城市天际线与香樟林荫大道）**

> **文档角色**：首席美术审美总监与方案架构师（Carbon High）签发  
> **目标对齐**：深圳大学 3D 校园宣传片级通透建筑写实审美 × 长沙市麓山梅溪湖实验中学真实照片考据  
> **并行调度结构**：**Workstream B（Blender 建筑与室外资产，`Helium XHigh`）** ∥ **Workstream A（Web 写实角色、步态、微风与大气，`Helium XHigh`）** → **Verification Pack（全链路审计与 GPU 视觉验收，`Helium Medium`）**  
> **写集隔离铁律**：`WriteSet(Workstream B) ∩ WriteSet(Workstream A) = ∅`（零文件重叠，可同时在独立分支/共享工作区并行施工、无冲突合入）。

---

## 0. 实机截图与实景照片审美诊断（Grounded Visual Audit）

对照最新实机渲染截图（`screenshots/v2_spawn_trees_lamps.png`、`v2_s2m2_web_gate_sign.png`、`v2_s2m1_web_b5_portal.png`、`v2_s2m1_web_b6_lobby.png`、`v2_aerial_overview.png`）与校方实景照片（`references/environment/field_view_north_buildings.webp`、`references/buildings/teaching_facade_sunset.webp`、`references/aerial/aerial_real_oblique.jpg`、`references/buildings/main_gate_day.jpg`）及源码逐行核查，当前画面距离“深大 3D 宣传片级质感”的 **4 大视觉短板与工程根因** 如下：

### 0.1 短板一：「人物建模太塑料了」（`src/player/avatar.ts` + `src/systems/livingWorld.ts`）
1. **着色器代差（Blinn-Phong `StandardMaterial` 混入 PBR + IBL + ACES 场景）**：
   - 全校建筑与地面均采用基于物理的 `PBRMaterial`，受 `campus_sky.hdr` 环境光、`SUN_DIR_KEY`（上午强度 `3.05`）与 `ClearDaylightLut` 驱动。
   - 但 `avatar.ts:25-35` 与 `livingWorld.ts:432-447` 的全部学生材质均使用旧式无纹理 `StandardMaterial` 纯色漫反射 + 固定 `specularColor`。在 `3.05` 强阳光下缺乏能量守恒、菲涅尔边缘散射（Cloth Sheen）与环境漫反射包裹，高光呈蜡质/塑料玩具反光，暗部死板发灰，且织物无任何微针织法线凹凸或衣缝 AO。
2. **几何积木感与比例失真**：
   - **第三人称玩家（`avatar.ts:108-259`）**：全身由 **18 个未倒角 `MeshBuilder.CreateBox` 方盒** 硬拼（方盒裤腿、方盒鞋、上下两截方盒躯干、方盒衣领、方盒袖管、方盒后发），搭配直径 `0.28m` 的大圆球头（约 `1:6` Q 版大头积木人）和两颗贴面小黑球眼睛，近看完全像乐高/Roblox 塑料人偶。
   - **校园步行/慢跑学生 NPC（`livingWorld.ts:467-481`）**：躯干为压扁的 10 段直筒圆柱（顶底平盖外露），四肢为 **8 段单截刚性圆棍**（无膝盖、无手肘、无手掌、无脚踝过渡），头发为半截光滑黑球壳，远近观感均像廉价塑料棋子。
3. **校服考据偏差与玩具兵钟摆步态**：
   - 实景照 `field_view_north_buildings.webp` 前景数百名麓山梅溪湖学子身穿的是极具辨识度的 **「纯净哑光白上胸连肩衣领 + 深藏青 V 字拼色运动校服外套 + 袖侧白/天蓝双滚边 + 深藏青直筒微收口运动长裤 + 白色运动跑鞋」**（辅以夏秋季浅灰蓝拼白立领款）。
   - 现行动画仅绕髋/肩做单棍正弦摆动（`leg.rotation.x = ±swing`），**膝盖弯曲角恒为 `0°`、手肘弯曲角恒为 `0°`**，呈僵硬的“直腿木偶迈步”。

### 0.2 短板二：「楼层缺少真实楼梯间」（`blender/generators/buildings.py` + `teaching_modules.py`）
1. **门框阳台悬空、端头楼梯核全盲**：
   - 在 `v2_s2m1_web_b5_portal.png` 与 `v2_s2m1_web_b6_lobby.png` 中，`B2–B5` 与 `B6 麓山楼` 西侧巨型红砖 U 型门框内悬挑了 4 层玻璃栏板阳台（2F–5F），但背后墙体仅有一扇孤立小平窗，**完全看不到上下楼连接楼梯**。
   - `buildings.py:410-412` 虽在 `B2–B5` 外廊两端预留了楼梯核体块（西端 `x0+0.30..bx_a` 即 `X=24.30..26.76`，东端 `bx_b..x1-0.30` 即 `X=66.84..69.70`），并在 `B2–B6` 屋顶放置了两个出屋面楼梯间方盒（`buildings.py:486-489`），但它们目前是 **100% 无窗、无门、无内部梯段的全封闭红砖盲盒**！
   - 对照实景照 `teaching_facade_sunset.webp` 与 `field_view_north_buildings.webp`：真实教学楼与寝室楼端头拥有清晰的 **竖向通高楼梯间采光玻璃幕墙/错层休息平台采光窗 + 屋顶出屋面楼梯间机房高窗与检修门**，透过玻璃可清晰看见内部折跑梯段与不锈钢扶手。

### 0.3 短板三：校外天际线「4 栋雷同纯白方块高楼」与生硬远山（`environment.py:969-1007`）
- 在 `v2_spawn_trees_lamps.png`、`v2_s2m2_web_gate_sign.png` 与 `v2_aerial_overview.png` 中，校外背景 `DECOR_SKYLINE_TOWERS` 的 15 栋高楼全部是 **朝向 `0°` 完全一致、无退台、无裙房层次、无立面分格差异的纯白/浅灰扁方盒**；主校门正北视线并排矗立 4 个一模一样的白色方块，且后方远山由 40 个分离的 `icosphere` 灰白球包拼成，球包接缝处直接漏出扁平地面边缘。
- 对照实景航拍 `aerial_real_oblique.jpg` 与 `field_view_north_buildings.webp`：校园周边真实环境是 **长沙梅溪湖国际新城现代蓝银玻璃幕墙写字楼地标 + 错落旋转的暖米黄/香槟石材双翼住宅高楼群 + 连续葱郁的城市森林绿带与岳麓山/象鼻窝连绵远山轮廓**。

### 0.4 短板四：主校门广场、镜面水池与中央大道乔木稀疏暗沉（`environment.py:815-895` + `asset_library.py`）
- 在 `v2_spawn_trees_lamps.png` 中，玩家出生点放眼望去，宽阔的南广场与水池东侧步道几乎空无一树（`X=-12..24, Y=-85..-50` 区间仅 `(11.6, -52.5)` 一棵小树），西绿带大量使用 `5.0m` 矮小幼树（`island_tree_01`），且叶片贴图 `leaf_camphor_a.png` 底色过暗（sRGB `24..30`，PBR 线性空间仅 `~0.01`，背光面发黑结块），缺乏南方成熟香樟大乔木的 **舒展多朵伞状树冠、阳光嫩绿顶叶层次与微风轻摆生命力**。

---

## 1. 全局刚性契约、性能预算与双工作流零冲突矩阵

### 1.1 实测基线与 Phase 3 性能/体积硬预算
基于当前 commit `c8d2628a` 实测（`verify_exports.py` & `verify_v2_report.json`）：

| 指标 | 当前实测基线 | Phase 3 目标区间 | Phase 3 硬上限（红线） |
| :--- | ---: | ---: | ---: |
| `assets/models/campus_exterior.glb`（未压缩，含 UV2 GI 贴图） | `18.80 MiB` | `19.8 – 22.4 MiB` | **≤ `24.5 MiB`**（V2 总上限 `32 MiB`） |
| `dist/models/campus_exterior.glb`（Draco-16 压缩交付包） | `6.80 MiB` | `7.6 – 8.9 MiB` | **≤ `10.0 MiB`**（`10,485,760 B`） |
| 室外包展开三角面（`campus_exterior.glb` expanded tris） | `799,597` | `960,000 – 1,045,000` | **≤ `1,100,000`** |
| 7 个室内包（`assets/models/interiors/*.glb`）展开面 / SHA-256 | `56,793` tris | **0 改动（100% 锁定）** | **SHA-256 与基线 100% 一致** |
| 运行时角色总面数（15 名学生 NPC + 1 名 3P 玩家角色） | `~14,500` tris | `~33,000 – 38,000` tris | **≤ `55,000`**（V2 预算 `80,000`） |
| 八包 + 运行时程序角色/道具峰值总展开三角面 | `~871,000` tris | `~1,050,000 – 1,140,000` | **≤ `1,500,000`** |
| 15 名学生 NPC 总硬件实例化绘制批次（Draw Calls） | `10` batches | `13 – 15` batches | **≤ `18` instanced batches** |
| 独立显卡（RTX 5060 Laptop ANGLE D3D11, `1280×720` High）帧率 | `60 FPS` | **`60 FPS` 满帧稳定** | **`p50 ≥ 58 FPS`**, 0 控制台错误 |

### 1.2 并行双工作流零冲突写集矩阵（`WriteSet_B ∩ WriteSet_A = ∅`）

| 工作包 | 执行模型 | 独占新建文件（CREATE） | 独占修改文件 / 产物（EDIT） | 严禁触碰边界（READ-ONLY / FORBIDDEN） |
| :--- | :--- | :--- | :--- | :--- |
| **Workstream B**<br>Blender 楼梯间、梅溪湖天际线与香樟大乔木 | `Gemini Helium (XHigh)` | `assets/textures/skyline_curtain_blue.png`<br>`assets/textures/skyline_curtain_champagne.png`<br>`assets/textures/foliage/leaf_camphor_sunlit.png` | `blender/generators/teaching_modules.py`<br>`blender/generators/buildings.py`<br>`blender/generators/materials.py`<br>`blender/generators/asset_library.py`<br>`blender/generators/environment.py`<br>`blender/scripts/generate_textures.py`<br>`blender/scripts/generate_foliage_cards.py`<br>`blender/scripts/verify_exports.py`<br>`blender/scripts/bake_lightmaps.py`（仅必要适配）<br>`blender/scenes/campus_v2.blend`<br>`assets/textures/tower_facade.png`<br>`assets/textures/tower_facade_cool.png`<br>`assets/textures/foliage/leaf_camphor_a.png`<br>`assets/models/campus_exterior.glb` | **严禁修改** `src/**`、`scripts/**`、`tests/**`、`data/interiors.json`、`data/campus-layout.json`、`assets/models/interiors/*.glb`、`raw/**` |
| **Workstream A**<br>Web 写实角色、双段关节步态、树冠微风与天际线大气 | `Gemini Helium (XHigh)` | `src/player/studentCharacterKit.ts`<br>`src/systems/foliageWind.ts` | `src/player/avatar.ts`<br>`src/systems/livingWorld.ts`<br>`src/world/loadCampus.ts`<br>`src/systems/atmosphere.ts` | **严禁修改** `blender/**`、`assets/**`、`data/**`、`src/world/loadInterior.ts`、`src/player/loadAvatar.ts`、`src/player/fpsController.ts`、`raw/**` |
| **Verification Pack**<br>全量构建、审计、GPU 回归与 10 机位实机验收 | `Gemini Helium (Medium)` | `tests/verify_route_a_phase3.py`<br>`screenshots/p3_*.png`<br>`screenshots/verify_phase3_report.json` | `dist/**`（通过 `npm run build` 生成） | **严禁修改** `raw/**`、`assets/models/interiors/*.glb`；发现回归缺陷时定位并最小修复或上报主控 |

---

## 2. Workstream B 详细工程方案（Blender 建筑楼梯间 · 梅溪湖天际线 · 香樟大乔木）

### 2.1 多层教学楼与寝室楼透光折跑楼梯间（`teaching_modules.py` + `buildings.py`）

#### 2.1.1 核心设计原则与碰撞/通行零回归保证
1. **外透内实、折跑可见**：所有新增楼梯间立面采光带均采用 **真实开洞砌体墙（`_wall_along_x` / `_wall_along_y`）+ 20 mm 超薄高透建筑玻璃（`mat_glass_rail`，`alpha=0.24`）+ 深灰断桥铝竖向明框/层间横梁（`mat_metal_dark`）+ 浅灰花岗岩竖向壁柱套框（`mat_stone_light`）**，绝不使用不透明贴图假窗，确保日间、夕阳与黄昏从校外/广场/连廊均可清晰透视内部折跑楼梯踏步、休息平台与不锈钢栏杆！
2. **GPU 硬件实例化复用（`TeachingKit` `INST_ARCH_STAIR_*`）**：折跑梯段、半层休息平台、拉丝不锈钢双道扶手栏杆、幕墙框格与楼梯间吸顶 LED 灯带全部注册为 `TeachingKit` 共享母版，自动归组于 `INST_ARCH_STAIR_*_<bid>` 父节点下，由 Blender 导出为 `EXT_mesh_gpu_instancing` 批次（**零 `COLLIDE_*` 实例化违规**，内部梯段属于视觉透视结构，外围玻璃面由既有 `COLLIDE_PROXY_<bid>_INFILL` 统一密封，玩家碰撞代理面数增加 = `0`！）。
3. **既有测试通道 100% 避让核对表（绝对安全区）**：
   - **`B2–B5` 1F 架空走廊双向通行包络（`verify_v2.py` `s2m1_corridor_*` & `s2m1_walk_b5`）**：`X ∈ [21.2, 45.92]`，`Y ∈ [y0 - 1.32, y_cor_n_fin]`（即 `[cy - 8.07, cy - 2.66]`），`Z ∈ [0.0, 3.63]` —— **保持 100% 零侵入**！1F 西楼梯间入口严格布置在走廊北墙以北 `Y ∈ [y0 + 8.70, y0 + 11.50]`，且避开 `Y ∈ [y0 + 4.72, y0 + 6.16]` 的 `DIRECTORY_BOARD`（留有 `2.54 m` 净白墙间距）。
   - **`B4 classroom` 触发门点**：`[25.5, -10.5, 0.0]`（位于 B4 1F 西走廊敞口内）—— **零阻挡**。
   - **`B6 office` 触发门点**：`[36.0, -54.0, 0.0]` 及返回点 `[36.0, -51.6, 0.0]`（位于 B6 北立面 Bay `i=1..2`）—— B6 北立面楼梯间设于 **Bay `i=3`（`xc = 43.50, X ∈ [41.85, 45.15]`，距门点东侧 `5.85 m`）** 与 **Bay `i=12`（`xc = 85.41, X ∈ [83.76, 87.06]`）**，**零阻挡**。
   - **`B6` 西南玻璃门厅与南入口**：西门厅体块 `gx0..gx1 = 20.8..31.3, gy0..gy1 = -71.8..-60.6`、南侧主入口 `X = 70.0 ± 4.4`、南立面空调机位 `X = 40.0 / 80.0` 及花箱 `X = 54.6..65.4` —— **全部精准避开**！
   - **`B1 dorm` 南侧大堂入口**：`[56.0, 63.0, 0.0]`（中央 `cx = 56.0 ± 4.6`）—— B1 楼梯间位于东西两端山墙核 `X = 24.0..26.8` 与 `X = 85.2..88.0`，**零阻挡**。

#### 2.1.2 `blender/generators/teaching_modules.py` 新增共享母版规格
在 `TeachingKit`（`_BUILDERS`）中新增以下 5 个高精度倒角建筑母版（遵循 `-Y` 朝向契约）：

1. **`STAIR_FLIGHT_DOGLEG(variant="<fh>x<depth>")`**（单层双跑折跑楼梯总成，`tri_limit = 680`）：
   - 参数支持 `3.85x3.60`（`B2–B5` 标准层）、`3.65x3.80`（`B6` 2F–5F）、`5.30x4.20`（`B6` 1F 高挑空双折跑）。
   - **几何构成（`ArchMesh`）**：
     - **下跑斜梁与 9 级锯齿踏步**（左半幅 `x ∈ [-1.32, -0.10]`，从楼面 `(y_front, z=0)` 升至半层休息平台 `(y_back, z=0.5*fh)`）：斜向混凝土梯梁（`mat_stone_light`）+ 逐级 `28 mm` 浅灰花岗岩踏面悬挑鼻（`mat_int_tile_floor`）与防滑暗槽边条（`mat_concrete_dark`）。
     - **半层中间休息平台（Half-Landing Slab）**：紧贴采光幕墙内侧或背墙（预留 `0.18 m` 采光挑空缝隙，使外立面能直接看到平台厚度侧面与栏杆！），厚 `0.16 m`（`mat_stone_light`）。
     - **上跑折返斜梁与 9 级锯齿踏步**（右半幅 `x ∈ [+0.10, +1.32]`，从半层平台 `z=0.5*fh` 折返升至上层楼面 `z=fh`）。
     - **拉丝不锈钢井道内侧双跑扶手栏杆（`mat_int_steel`）**：中央梯井（宽 `0.20 m`）两侧设 `Ø42 mm` 8 边形连续斜向顶扶手（高 `0.92 m`）、中横杆（高 `0.48 m`）、休息平台水平转折扶手，以及每跑 4 根 `32×32 mm` 不锈钢方立柱与底法兰盘。
     - **层间暖白吸顶 LED 灯条（`mat_int_led_panel` + `mat_metal_white` 边框）**：嵌入休息平台底面 `z = 0.5*fh - 0.17`，使黄昏/夕阳模式下楼梯间内部自带柔和建筑内透光！
2. **`STAIR_CURTAIN_BAY(variant="<W>x<H>x<floors>")`**（竖向通高楼梯间落地玻璃幕墙总成，`tri_limit = 560`）：
   - 适用于 `B6` 南/北立面楼梯间（`3.30×19.00×5`）、`B6` 西门框内楼梯间（`3.60×14.10×4`）、`B2–B5` 西门框内北半跨楼梯间（`3.80×15.05×4`）及 `B2–B5` 东南端楼梯间（`2.10×18.45×5`）。
   - **几何构成**：
     - 两侧外凸 `0.16 m` 倒角浅色石材竖向壁柱套框（`mat_stone_light`, `bevel=0.014`）+ 顶部石材压顶过梁。
     - 深灰断桥铝外框、中央双竖梃（间距 `1.10 m`）及每层楼板标高 `zf` 与半层平台标高 `zf + 0.5*fh` 处的水平明框横梁（`mat_metal_dark`，带 `6 mm` 倒角鼻线）。
     - 单层 `20 mm` 薄高透建筑玻璃板（`mat_glass_rail`），绝不遮挡内部折跑梯段视线。
3. **`STAIR_1F_ENTRANCE(variant="<W>x<H>")`**（首层楼梯间玻璃门厅入口，`tri_limit = 260`）：
   - 含两级浅灰花岗岩踏步门槛、深灰铝框双扇玻璃推拉/平开门（`mat_glass_rail` + `mat_metal_dark`）、拉丝不锈钢长拉手（`mat_int_steel`）、上方玻璃高亮窗及门楣绿色发光 `EXIT` 安全出口指示牌（`mat_int_exit_green`）。
4. **`STAIR_HALF_SLIT_WIN`**（山墙错层休息平台横长条采光窗，`2.20×0.95 m`，`tri_limit = 180`）：
   - 还原 `teaching_facade_sunset.webp` 与 `field_view_north_buildings.webp` 端头红砖山墙上的错层采光窗：石材滴水窗台、深砖过梁、深灰铝框与高透玻璃。
5. **`STAIR_PENTHOUSE_TRIM`**（屋顶出屋面楼梯间机房门窗套组，`tri_limit = 240`）：
   - 含单扇深灰钢质防火检修门（带不锈钢把手与观察小窗、`0.15 m` 混凝土门槛踏步）及机房上部 `2.80×0.72 m` 横向百叶高采光窗带（`mat_glass_blue` + `mat_metal_dark`）。

#### 2.1.3 各楼栋精确坐标与施工表（`blender/generators/buildings.py`）

1. **`B6_SOUTH_MAIN`（麓山楼，`x0=24.0, x1=96.0, y0=-70.0, y1=-54.0, gfh=5.30, fh=3.65, roof_z=19.90`）**：
   - **① 西门框高透折跑楼梯间（主校门与门厅机位核心视觉：`X ∈ [24.0, 27.30], Y ∈ [-59.55, -54.80]`）**：
     - 在西墙 `X = 24.0`：1F 敞开门厅背墙（`Y ∈ [-58.90, -55.45], Z ∈ [0.14, 5.10]`）开洞替换为 `STAIR_1F_ENTRANCE("3.45x4.85")`；2F–5F（`Z ∈ [5.42, 19.48]`）取消原孤立小窗 `WIN_WEST_X`，开洞嵌入 `STAIR_CURTAIN_BAY("3.60x14.06x4")`（朝 `-X`）。
     - 在 `COLLIDE_B6_SOUTH_MAIN_SHELL` 内增设楼梯井白色内衬背墙/侧墙（`X ∈ [24.06, 27.25], Y ∈ [-59.45, -54.90], Z ∈ [0.14, 19.85]`，`mat_int_wall_white` + 底部 `mat_stone_warm` 墙裙），并在 `z = 0.14, 5.30, 8.95, 12.60` 逐层放置 `STAIR_FLIGHT_DOGLEG`（1F 用 `5.30x4.20`，2F–4F 用 `3.65x3.80`）！
   - **② 南/北立面对称双竖向落地玻璃楼梯间（Bay `i=3` 中心 `xc = 43.50` 与 Bay `i=12` 中心 `xc = 85.41`）**：
     - 在南墙 `Y = -70.0` 与北墙 `Y = -54.0`：跳过 `i in (3, 12)` 的常规教室窗，分别开凿通高洞口 `[xc - 1.65, xc + 1.65] × [0.14, 19.42]`。
     - 首层嵌入 `STAIR_1F_ENTRANCE("3.30x3.10")`，二至五层连贯嵌入 `STAIR_CURTAIN_BAY("3.30x16.32x5")`。
     - 井道内部（南侧井深 `Y ∈ [-69.92, -65.70]`，北侧井深 `Y ∈ [-58.30, -54.08]`）由 `shell` 生成白灰井壁，每层各放置 1 组 `STAIR_FLIGHT_DOGLEG`（透过南/北立面通高玻璃幕墙，5 层 Z 字折跑梯段与休息平台一览无余！）。
   - **③ 屋顶双出屋面楼梯间机房升级（`Z = 19.90 .. 22.65`）**：
     - 将 B6 屋顶东西两座楼梯间机房位置对齐至 `X ∈ [41.2, 46.2]` 与 `X ∈ [83.2, 88.2]`（`Y ∈ [-65.2, -58.8]`），南向/内向安装 `STAIR_PENTHOUSE_TRIM` 钢质出屋面门与顶部高采光玻璃窗带。

2. **`B2_TEACHING .. B5_TEACHING`（四栋标准教学楼，`x0=24.0, x1=70.0, d=13.5, fh=3.85, roof_z=19.25`）**：
   - **① 西门框及西南楼梯核（`X ∈ [24.0, 26.76]`）**：
     - **1F 西侧楼梯间门厅**（`X = 24.0, Y ∈ [y0 + 8.70, y0 + 11.50], Z ∈ [0.14, 3.34]`，完全位于 1F 走廊北墙 `y_cor_n_fin = y0 + 4.09` 以北且避开 `DIRECTORY_BOARD`）：开洞安装 `STAIR_1F_ENTRANCE("2.80x3.10")`，内设白灰梯井与 1F→2F `STAIR_FLIGHT_DOGLEG("3.85x3.60")`。
     - **2F–5F 西门框内北半跨通高玻璃楼梯间**（`X = 24.0, Y ∈ [y0 + 7.80, y0 + 11.60], Z ∈ [z_f1 + 0.12, roof_z - 0.35]`）：在 `west_ops_up` 开凿通高幕墙洞（保留南半跨奇偶层阳台窗与奶油色墙面对比），安装 `STAIR_CURTAIN_BAY("3.80x15.00x4")` 及 2F–5F 四层 `STAIR_FLIGHT_DOGLEG("3.85x3.60")`，使 `v2_s2m1_web_b5_portal.png` 机位直接看到 5 层折跑楼梯与悬挑玻璃阳台相通！
     - **2F–5F 西端南立面楼梯核采光带**（原盲砖块 `X ∈ [24.30, 26.76], Y = y0`）：开凿 `X ∈ [24.72, 26.38], Z ∈ [z_f1 + 0.38, roof_z - 0.38]` 竖向采光槽，嵌入 `STAIR_CURTAIN_BAY("1.66x14.65x4")`。
   - **② 东端采光折跑楼梯间（面向东红砖连廊主轴：`X ∈ [66.84, 70.0]`）**：
     - **南立面东楼梯核（`X ∈ [67.25, 69.35], Y = y0, Z ∈ [0.35, roof_z - 0.38]`）**：打通 1F–5F 原盲砖段，嵌入 `STAIR_CURTAIN_BAY("2.10x18.52x5")` + 内置白灰梯井与 4 跑 `STAIR_FLIGHT_DOGLEG("3.85x3.60")`。
     - **东山墙错层采光窗与 1F 疏散门（`X = 70.0`）**：在 `cy + 2.4` 一列将原齐平窗升级为 `z = floor_z(f) + 0.5 * fh` 错层半平台采光窗 `STAIR_HALF_SLIT_WIN`（`f=0..4`），并在 1F `cy - 2.4` 处增设面向东连廊步道的 `STAIR_1F_ENTRANCE("2.10x2.95")`（`COLLIDE_PROXY_<bid>_INFILL` 东端 `x1-0.45..x1-0.30` 保持密封不变）。
   - **③ 屋顶东西双出屋面楼梯间机房**：在既有东西两座屋顶机房（`x0+4.0..10.5` 与 `x1-11.5..-5.5`）加装 `STAIR_PENTHOUSE_TRIM` 检修门与高采光窗带。

3. **`B1_NORTH_LONG`（6 层学生寝室楼，`x0=24.0, x1=88.0, y0=64.5, y1=79.5, floors=6, fh=3.55`）**：
   - 在东西两端山墙（`X = 24.0` 与 `X = 88.0`）将北半侧窗列升级为半层标高（`zf + 1.78 m`）错层楼梯间玻璃采光带 + 竖向明框压条（完美复刻 `field_view_north_buildings.webp` 中寝室楼西端错层楼梯窗阵列！），并在屋顶中央楼梯机房（`cx ± 5.2`）南立面增加钢质屋面检修门与横向采光高窗。

---

### 2.2 外围长沙梅溪湖城市天际线与连绵绿丘背景升级（`generate_textures.py` + `materials.py` + `environment.py`）

#### 2.2.1 新增/升级 4 套建筑立面 PBR 贴图（`blender/scripts/generate_textures.py` + `materials.py`）
1. **`skyline_curtain_blue.png`（`256×512`，新增材质 `mat_skyline_curtain_blue`：`roughness=0.14, metallic=0.48`）**：
   - 现代梅溪湖 CBD 蓝银色 Low-E 单元式玻璃幕墙：深天青蓝反射玻璃底色、冷银铝竖向明框、每层深灰蓝层间梁暗带，以及随机柔和的室内百叶窗/冷暖微光层次。
2. **`skyline_curtain_champagne.png`（`256×512`，新增材质 `mat_skyline_curtain_champagne`：`roughness=0.20, metallic=0.38`）**：
   - 现代香槟银灰与浅灰蓝公建公寓混合玻璃幕墙，丰富东/东北天际线冷暖对比。
3. **`tower_facade.png`（`256×512` 原位升级，`mat_tower_facade`：`roughness=0.68, metallic=0.04`）**：
   - 考据 `field_view_north_buildings.webp` 校后真实住宅群：暖米黄/浅赭砂岩真石漆墙面（`#C9B89E`）、深灰蓝内凹竖向窗槽、精细双联阳台玻璃栏板与每 2 层一道的米白水平挑檐腰线（彻底告别惨白纯色方格！）。
4. **`tower_facade_cool.png`（`256×512` 原位升级，`mat_tower_facade_cool`：`roughness=0.64, metallic=0.06`）**：
   - 现代高级冷灰白与炭灰竖向凹槽高层住宅立面（`#B8C0C8` + `#3A4654` 玻璃窗带）。
5. **`mat_hill_forest`（`materials.py` 新增纯色材质 `(0.21, 0.33, 0.20), roughness=0.94`）**：
   - 近景城市森林绿丘，衔接围墙外道路与中景青黛山脊 `mountain_mid`。

#### 2.2.2 22 栋错落梅溪湖高楼群与 4 类建筑母型（替换 `DECOR_SKYLINE_TOWERS` 单一方盒）
在 `environment.py` 第 7 节中，彻底重写 `DECOR_SKYLINE_TOWERS`，采用 **4 类现代建筑体量（全部带 `8°–34°` 真实城市路网旋转角 `rot_z`、绝不平行呆板排列）**，布局覆盖 `R = 148..235 m` 环带（避开所有校外道路路面 `ROAD_OUTER_*`）：

- **A 型 · 梅溪湖现代退台玻璃幕墙写字楼地标（4 栋，高 `96–132 m`，置于北偏东、西北远景及东 CBD 轴线 `R = 185..225 m`）**：
  - 切角/折面主塔身（`mat_skyline_curtain_blue` / `champagne`）+ `0.68H` 处非对称退台副塔 + 4 道竖向银白金属装饰肋条（`mat_metal_white`）+ 2 层通透商业玻璃裙房与悬挑雨棚 + 顶部斜切构架冠顶与微发光天际轮廓灯带（`mat_lamp_glow` 极细暗槽，黄昏自动亮起！）。
- **B 型 · 长沙经典双翼/十字形香槟石材高层住宅（8 栋，高 `68–94 m`，置于校北、西北、东北组团，还原实景照北侧住宅群）**：
  - 中央核心筒 + 左右微错位双翼板楼体量（`mat_tower_facade`，消除正方盒感！）+ 竖向深色凹槽连廊窗带（`mat_glass_blue`）+ 每隔 6 层一道浅石材水平腰线 + 屋顶镂空装饰女儿墙构架与电梯机房（2~3 栋成组围合，带 `12°..26°` 组团偏角）。
- **C 型 · 现代灰白退台板式公寓高楼（6 栋，高 `54–82 m`，置于西侧、西南与东南远景）**：
  - 主副高低双拼板楼（`mat_tower_facade_cool`）+ 顶层退台花园露台 + 底部架空石材柱廊商业裙房。
- **D 型 · 中低层城市文体/商业配套裙楼（4 栋，高 `22–36 m`，穿插于高塔间距前景 `R = 146..165 m`）**：
  - 形成 **「超高层地标（120m）— 高层住宅组团（75-90m）— 中层公建（28m）— 城市森林绿丘（14m）」** 四级天际线韵律，彻底终结“4 栋孤立白方块”！

#### 2.2.3 三层闭合连续绿丘与岳麓远山环（消除 `icosphere` 鼓包与地平线漏缝）
删除原 `environment.py:994-1007` 的 40 个 `add_icosphere` 球包，改为在 `mb_sky` 中生成 **3 圈 72 段平滑闭合山脊环网格（Continuous Sculpted Ridge Rings）**：
1. **近景城市森林绿带丘陵环（`R = 152..192 m`，顶高 `7.5..16.5 m`，底埋 `z = -2.0 m`，`mat_hill_forest`）**：无缝遮蔽 `groundExtent` 平地边缘，并在南/北/西外侧道路以外增补 `18` 株远景高大香樟/雪松实例林带。
2. **中景象鼻窝/岳麓山支脉山脊环（`R = 235..285 m`，顶高 `18.0..36.0 m`，底埋 `z = -4.0 m`，`mat_mountain_mid`）**：多谐波自然起伏山脊线（西/西北岳麓山方向主峰抬升至 `36 m`）。
3. **远景湘江/岳麓烟岚天际山脉环（`R = 315..375 m`，顶高 `28.0..54.0 m`，底埋 `z = -5.0 m`，`mat_mountain_haze`）**：柔和融入 `scene.fogColor`（`fogStart=260..300m`），面数仅 `~2,160 tris`（比原 40 颗细分球体 **反省 ~6,000 面**！）。

---

### 2.3 主校门广场、镜面水池与中央林荫大道高精度香樟大乔木升级（`generate_foliage_cards.py` + `asset_library.py` + `environment.py`）

1. **三阶自然叶色光照层次（`generate_foliage_cards.py` + `materials.py`）**：
   - 新增 `leaf_camphor_sunlit.png`（`512×512` 2x 超采样 alpha-cutout，春日嫩绿与暖黄绿受光叶尖 `palette_base=[(68,128,42),(82,144,48)], palette_tip=[(116,178,62),(136,196,72)]`），在 `materials.py` 注册为 `mat_leaf_camphor_sunlit`（`MASK`, `alpha_cutoff=0.42`, `roughness=0.56`）。
   - 将 `leaf_camphor_a.png` 的最暗底叶从 `(24,64,22)` 温和提亮至 `(38,88,32)`，彻底消除树冠背光面死黑团块。
2. **多朵伞状分层大香樟母版（`asset_library.py`）**：
   - 在 `TREE_STYLES` 新增 `"camphor_hero"`（目标树高 `8.2 m`、冠幅 `6.6 m`，面数严格控制在 `≤ 1,350 tris/master`）：
     - 保留 Poly Haven `tree_small_02` / `jacaranda_tree` 真实分叉木质主干与一级侧枝（`woody_tris = 520`）。
     - 树冠采用 **「1 个主中央拱冠 + 3 个错落外展侧枝副冠团（Sub-crown Lobes）+ 顶部受光嫩绿冠尖」** 三维团簇结构：下层内膛使用 `mat_leaf_camphor_a`（深翠玉绿），中层外展使用 `mat_leaf_camphor_b`（鲜樟绿），上层顶冠 35% 叶片使用 `mat_leaf_camphor_sunlit`（阳光嫩绿），无需逐实例改色即可在阳光下呈现极其逼真的体积受光感！
   - 在 `TREE_RULES["tree_small_02"]["variants"]` 新增 `"camphor_hero"`，在 `TREE_RULES["jacaranda_tree"]["variants"]` 新增 `"camphor_boulevard"`。
3. **主校门广场、水池与中央大道乔木精修落位（`environment.py`）**：
   - **严格保留既有 `rng` 随机数消费流**（零下游偏移），将西绿带及晨池周边的幼树升级为饱满的 `"camphor_hero"` / `"camphor_boulevard"`，并在追加列表末尾新增 **16 株视线与碰撞 100% 净空的标志性大香樟列阵**：
     - **镜面水池西岸草坪列阵（3 株）**：`(-7.2, -71.0, 1.06)`、`(-7.2, -62.0, 1.12)`、`(-7.2, -53.2, 1.04)` —— 完美框住 `v2_spawn_trees_lamps.png` 左侧视野并在镜面水池投下翠绿倒影，完全避开南岸 `[1.5, -76..-71.5]` 与东岸 `[5.5..9.0, -64.0]` 水池岸线步行测试！
     - **主广场至教学楼前导林荫树池（4 株，带浅灰花岗岩树池压顶 `with_pit=True`）**：`(10.2, -71.5, 1.04)`、`(10.2, -58.5, 1.08)`、`(21.6, -68.5, 1.05)`、`(21.6, -56.5, 1.10)` —— 夹道迎宾，既不遮挡 `[13.5, -83] -> [5.5, -44]` 校训石轴线，也不遮挡 `[1.0, -87] -> [24.0, -66]` 的 B6 玻璃门厅与西门框楼梯间特写，且避开 `X=11.4..15.6` 学生步道！
     - **中央教学林荫大道（`ROAD_WEST_COURTYARD` 西侧草坪缘 9 株行道大香樟）**：`(10.4, -45.5, 1.10)`、`(10.4, -27.0, 1.14)`、`(10.4, -18.0, 1.08)`、`(10.4, -8.5, 1.12)`、`(10.4, 17.5, 1.10)`、`(10.4, 27.5, 1.15)`、`(10.4, 37.5, 1.08)`、`(22.8, -23.0, 1.02)`、`(22.8, 2.0, 1.04)` —— 特意空出 `Y ∈ [-38.5, -30.5]`（保卫 `v2_s2m1_web_b5_portal.png` 相机视线 `[1,-42]->[22.5,-31.8]` 100% 无树叶遮挡！）与 `Y ∈ [-2.0, +15.5]`（保卫孔子像广场开敞视线！）。

---

### 2.4 `verify_exports.py` 与 `bake_lightmaps.py` 更新规范

1. **`blender/scripts/verify_exports.py` 预算滚动升级与 Phase 3 专项审计**：
   - **关键历史阈值解锁（必改，否则旧阶段窄上限会误杀新增楼梯间）**：
     - 新增常量：
       ```python
       PHASE3_BASELINE_EXTERIOR_EXPANDED_TRIS = 799_597
       PHASE3_MAX_DELTA_EXPANDED_TRIS = 300_403
       PHASE3_MAX_EXTERIOR_EXPANDED_TRIS = 1_100_000
       PHASE3_MAX_EXTERIOR_BYTES = 23 * 1024 * 1024   # 未压缩裸包上限（+ lightmap_payload <= 24.5 MiB）
       PHASE3_MAX_TOTAL_EXPANDED_TRIS = 1_200_000     # 远低于 V2 硬红线 1,500,000
       PHASE3_MAX_IMAGES = 120                        # 基线 111 + 新增幕墙与受光叶贴图 <= 120
       ```
     - 将 `audit_module1_exterior` 中的 `MODULE1_MAX_DELTA_EXPANDED_TRIS` 校验、以及 `audit_module2/3/4_exterior` 和 `main()` 中引用 `MODULE4_MAX_EXTERIOR_EXPANDED_TRIS` / `MODULE4_MAX_EXTERIOR_BYTES` / `MODULE4_MAX_TOTAL_EXPANDED_TRIS` / `MODULE4_MAX_IMAGES` 的封顶判断统一上卷对齐到 `PHASE3_MAX_*`（与此前 Module 2/3 上卷至 Module 4 的惯例完全一致），**严禁放宽 `MODULE2_INTERIOR_SHA256` 校验与所有碰撞/通道几何断言**！
   - **新增 `audit_phase3_exterior(doc, records, nbytes, expanded_tris)`**：
     - 断言 `INST_ARCH_STAIR_*` 节点存在、全部采用共享 Mesh / `EXT_mesh_gpu_instancing`、且覆盖 `B6_SOUTH_MAIN` 与 `B2..B5_TEACHING`（折跑梯段总实例数 `≥ 36`）。
     - 断言 `DECOR_SKYLINE_TOWERS` 包含至少 `4` 种天际线建筑材质（含 `mat_skyline_curtain_blue`、`mat_skyline_curtain_champagne`、`mat_tower_facade`、`mat_tower_facade_cool`）及山脊材质 `mat_hill_forest` / `mat_mountain_mid` / `mat_mountain_haze`。
     - 断言 `mat_leaf_camphor_sunlit` 导出为 `alphaMode == "MASK"` 且 `doubleSided == True`。
2. **`blender/scripts/bake_lightmaps.py` + `scripts/pack_lightmaps.mjs` 光照贴图重烘焙**：
   - `SAMPLE_ARCH_NAMES` 已包含 `COLLIDE_B6_SOUTH_MAIN_SHELL`、`COLLIDE_B2..B5_TEACHING_SHELL` 与 `COLLIDE_B1_NORTH_LONG`，无需删减任何名称。
   - Workstream B 在完成几何生成后，**必须完整执行**：
     1. `python blender/scripts/generate_textures.py`
     2. `python blender/scripts/generate_foliage_cards.py`
     3. `D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render --only-exterior`（**严禁不带 `--only-exterior`，确保 7 个室内 GLB 字节与 SHA-256 纹丝不动！**）
     4. `D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/bake_lightmaps.py`
     5. `node scripts/pack_lightmaps.mjs`
     6. `python blender/scripts/verify_exports.py`（确认 `VERIFY_EXPORTS: PASS`）

---

## 3. Workstream A 详细工程方案（Web 写实角色重塑 · 双段关节步态 · 树冠微风 · 天际线大气）

### 3.1 技术路线拍板：参数化解剖曲面放样网格 + 程序化 PBR 织物微纹图集（`src/player/studentCharacterKit.ts`）

#### 3.1.1 为什么拍板「共享参数化曲面放样 + PBR 微纹图集」而非新增外部角色 GLB？
1. **零构建白名单破坏、零冷启动额外请求**：`scripts/verify_dist.mjs` 与 `tests/verify_v2.py`（`a2_root:exterior_glb_requested`、`a6:avatar_source_procedural`、`a6:no_avatar_network_request`）严格断言冷启动仅请求 `campus_exterior.glb`，且在未投放 `custom_models/student_avatar.glb` 时 `avatarSource === "procedural"`、网络请求为 `0`。
2. **彻底告别方盒与直筒圆棍**：通过超椭圆解剖截面放样函数 `buildAnatomicalLoftMesh(...)`（约 75 行纯数学平滑顶点/UV/焊接法线生成器），用 `14–16` 段连续有机回转/放样曲面塑造出 **圆润溜肩、立体胸背、收腰运动衣摆、翻折立领、饱满大腿/膝盖球头衔接、微收口裤脚、流线型运动跑鞋、带大拇指轮廓的自然手掌与分层发型** —— 视觉圆润度媲美 Blender 细分建模，且与 Workstream B **零文件耦合**！
3. **极致渲染性能**：15 名校园 NPC 共享同一套隐藏 Master `Mesh` 与 `PBRMaterial`，通过 `createInstance(...)` 挂载于各自的双段骨骼 `TransformNode`（髋→膝→踝、肩→肘），全校 15 名高细节双段关节学生合计仅 **`14` 个硬件实例化 Draw Calls**、总展开面仅 **`~32,500 tris`**！

#### 3.1.2 `src/player/studentCharacterKit.ts` 精确几何、材质与贴图规格

1. **人体工学黄金比例（总高 `1.70 m`，7.3 头身高中生真实比例，脚底锚定 `y = 0.0`）**：
   - **运动跑鞋（`y = 0.00 .. 0.095 m`，单只 `~130 tris`）**：流线型微翘鞋头、加厚缓震 EVA 中底（`#E2E6EC`）、炭灰橡胶防滑外底（`#252930`）、鞋舌与深藏青侧翼流线装饰条。
   - **双段铰接运动长裤（髋枢轴 `y = 0.86 m`，膝枢轴 `y = 0.47 m`）**：
     - **大腿段（`M_STU_THIGH`，长 `0.41 m` + 上下球冠封口，单侧 `~120 tris`）**：顶底自带光滑半球过渡头（弯曲 `0°..65°` 绝不露缝或折扁！），椭圆截面从臀腿根 `0.155×0.170 m` 自然收至膝部 `0.118×0.124 m`。
     - **小腿段（`M_STU_CALF`，长 `0.39 m`，单侧 `~110 tris`）**：带腓肠肌微弧度，至脚踝处做运动束脚微收口（`0.096×0.104 m`），外侧贯穿实景同款 `14 mm` 象牙白+天蓝双色侧边织带！
   - **立体运动校服外套躯干与翻折立领（`y = 0.78 .. 1.40 m`，`~440 tris`）**：
     - 11 层超椭圆截面连续放样：弹性罗纹下摆（`y=0.78..0.83`）→ 自然腰线微收（`y=0.94`）→ 饱满胸廓与肩胛微拱（`y=1.16`）→ 柔和斜方肌溜肩过渡（`y=1.32`，彻底消灭方块直角肩！）→ 微微外翻的运动立领圈（`y=1.34..1.40`）。
   - **双段铰接衣袖与自然手掌（肩枢轴 `(±0.195, 1.295, 0)`，肘枢轴距肩 `-0.255 m`）**：
     - **上臂袖段（`M_STU_UPPER_ARM`，单侧 `~96 tris`）**：顶部圆润肩头球冠无缝嵌入躯干肩窝，向下微收至肘关节球头。
     - **前臂+袖口+手掌一体段（`M_STU_FOREARM_HAND`，单侧 `~116 tris`）**：前 `0.21 m` 为带罗纹收口（`y=-0.21`）的校服下袖管，袖口探出 `0.095 m` 温润肤色手腕与微微自然内扣的立体手掌轮廓（含虎口/拇指微凸，告别断腕圆棍！）。
   - **修长颈部、立体鹅蛋脸头型与 3 款精雕发型（头颈枢轴 `y = 1.38 m`）**：
     - **头颈一体网格（`M_STU_HEAD`，`~280 tris`）**：圆柱斜接修长颈部（`y=1.38..1.47`）+ 下颌线清晰、带柔和鼻梁/眉弓微起伏与两侧耳廓的东方青年头型（宽 `0.176 m` × 高 `0.225 m` × 深 `0.198 m`，绝非 `0.28m` 巨型圆球！），面部采用温和低对比五官阴影柔绘（眉眼柔和自然，删除突兀的外凸黑塑料珠子眼！）。
     - **3 款分层雕塑感哑光发型（每款 `~240–280 tris`）**：
       - `HAIR_SHORT_LAYERED`（清爽少年碎发：饱满颅顶弧度、自然斜刘海层次、耳侧鬓角与修剪干净的后颈发际渐变）；
       - `HAIR_BOB_FRINGE`（清秀女生内扣齐肩短发：轻盈空气感眉上刘海 + 包裹脸颊两侧的柔顺弧形发尾）；
       - `HAIR_SPORT_PONYTAIL`（活力高马尾：饱满束发发圈 + 独立可随步伐轻盈上下摆动的弧形马尾辫！）。
   - **人体工学帆布双肩书包（`M_STU_PACK`，`~160 tris`）**：上窄下宽圆角梯形包身、立体外置拉链前袋、贴合胸肩弧度的双肩背带（彻底消除悬空方砖包）。

2. **程序化 PBR 织物/皮肤图集与反塑料材质标定（全场景共享仅 3 张内存 `DynamicTexture`）**：
   - **`TEX_STU_UNIFORM_ALBEDO`（`512×512` sRGB）**：分象限高精度绘制：
     - **A 款（实景主力：麓山经典白拼深藏青 V 字运动校服，`field_view_north_buildings.webp` 同款）**：上胸与连肩采用柔和哑光暖白（`#E8ECF2`，严禁 `>0.93` 过曝死白），胸前以 `16°` 经典运动 V 字折线衔接深藏青下摆（`#17243D`），交界镶嵌天蓝+白双细滚边，正中绘制拉链暗缝与衣褶环境光遮蔽（Fold AO），左胸绘制清晰精致的圆形「麓山梅溪湖」蓝底金白校徽纹章；裤腿区为深藏青底（`#151E33`）配双白侧条纹；鞋面区为哑光白网布配藏青侧标与深灰橡胶底边。
     - **B 款（校园青春浅灰蓝拼白款）**：雅致雾霾天蓝（`#3B628E`）与柔白（`#EAEFF5`）拼色立领设计 + 左胸校徽，使人群层次自然丰富而不杂乱。
     - **书包区**：炭灰海军蓝粗纺帆布纹理（`#232B3A`）+ 暗琥珀色织物拉链头细节点缀。
   - **`TEX_STU_UNIFORM_BUMP`（`256×256` 法线贴图 `bumpTexture`）**：程序化生成高频双面棉涤针织微网格肌理（Interlock Knit Micro-Weave）+ 拉链沟槽、V 字拼缝、口袋压线与裤侧条纹凹凸法线（`bumpTexture.level = 0.28`）。
   - **`TEX_STU_SKIN_HAIR`（`256×256` sRGB）**：左半幅为自然东亚青年暖象牙肤色（`#E4BCA0`，含颈窝衣领阴影、脸颊与鼻尖微暖血色、柔和眉眼阴影与手指关节微调）；右半幅为深黑褐发丝纵向明暗纹理（`#18171B`..`#2A262C`）。
   - **去塑料感 `PBRMaterial` 刚性参数表（严禁退回 `StandardMaterial`！）**：

     | 材质名 | `metallic` | `roughness` | `specularIntensity` | `environmentIntensity` | 特殊物理通道 |
     | :--- | :---: | :---: | :---: | :---: | :--- |
     | `MAT_PBR_STU_UNIFORM` | `0.00` | `0.87` | `0.20` | `0.62` | `sheen.isEnabled = true; sheen.intensity = 0.14; sheen.roughness = 0.84`（织物边缘柔绒感，零塑料高光点） |
     | `MAT_PBR_STU_SKIN` | `0.00` | `0.66` | `0.25` | `0.68` | `subSurface` 不开启重开销折射，靠柔化 `specularIntensity=0.25` 实现温润哑光肤质 |
     | `MAT_PBR_STU_HAIR` | `0.00` | `0.74` | `0.28` | `0.60` | 纵向发丝 Albedo + 微法线（`bump.level = 0.18`） |

#### 3.1.3 生物力学双段步态/慢跑动画模型（`evaluateStudentGait`）
供 `livingWorld.ts`（15 名步行与操场慢跑学生）和 `avatar.ts`（第三人称玩家闲置/步行/奔跑/跳跃/飞行）统一调用：
- 给定步态相位 $\phi$ 与速度归一化系数 $s \in [0, 1]$（区分 `walk` 与 `run/jog`）：
  - **髋关节前后摆（Hip Pitch）**：$\theta_{\text{hip}}(\phi) = A_{\text{hip}} \sin(\phi) - 0.06 A_{\text{hip}} \cos(2\phi)$（步行 $A_{\text{hip}} = 0.42\text{ rad}$，慢跑/冲刺 $A_{\text{hip}} = 0.68\text{ rad}$）。
  - **膝关节单向自然屈曲（Knee Flexion，始终向后屈膝，绝不反向折腿！）**：
    $$\theta_{\text{knee}}(\phi) = A_{\text{knee}} \cdot \max\left(0,\ \sin(\phi - 0.68)\right)^{1.35} + 0.10 A_{\text{knee}} \cdot \max(0,\ -\sin(\phi))^{2}$$
    （步行峰值屈膝 $A_{\text{knee}} = 0.72\text{ rad} \approx 41^\circ$，慢跑/冲刺峰值屈膝 $A_{\text{knee}} = 1.12\text{ rad} \approx 64^\circ$ —— 迈腿腾空时自然提膝收小腿，前脚掌/脚跟落地瞬间自然伸展承重！）。
  - **肩关节摆臂与手肘自然前屈（Shoulder & Elbow Flexion）**：
    - 肩前后摆：$\theta_{\text{sh}}(\phi) = -0.76 A_{\text{arm}} \sin(\phi) + \theta_{\text{shBias}}$，微外展角 $\theta_{\text{shZ}} = \pm 0.075\text{ rad}$（避免袖管擦碰衣摆）。
    - 手肘前屈（**仅向前弯曲**）：步行基础微弯 $\theta_{\text{elbow}} = 0.20 + 0.24 \max(0, \sin(-\phi + 0.25))\text{ rad}$；操场慢跑/玩家冲刺时手肘自然提起弯曲至 $\theta_{\text{elbow}} = 0.78 + 0.32 \max(0, \sin(-\phi + 0.25))\text{ rad}$（极其真实的田径跑姿！）。
  - **躯干前倾、胸腰反向微扭与重心双频起伏**：
    - 躯干前倾角：`walk = 0.035 rad`，`jog/sprint = 0.12 rad`；躯干随迈步产生 `±0.045 rad` 的自然肩胯反向微扭（Counter-Twist）；重心高度 `bob = |cos(φ)| * amp` 平滑起伏；高马尾辫随 `sin(2φ - 0.6)` 轻盈弹动。

#### 3.1.4 `src/player/avatar.ts` 与 `src/systems/livingWorld.ts` 改造约束
- **`src/player/avatar.ts`**：
  - 保留 `StudentAvatar` 全部公开签名（`root`、`getSource()`、`setVisible()`、`dispose()`、`update()`）以及 `loadCustomAvatar` 自定义 `student_avatar.glb` 热切换逻辑一字不改！
  - 将内部方块网格整体替换为 `studentCharacterKit` 生成的第三人称主角实例（采用实景主力 A 款白拼藏青校服 + 精致立体书包 + 清爽分层发型），支持 `idle`（自然呼吸与微转头）、`walk`、`sprinting`（提肘屈膝奔跑）、`!grounded`（起跳屈膝收臂滞空姿态）与 `flying`（流线前倾御风姿态 + 脚下柔和天青气旋光环）。
- **`src/systems/livingWorld.ts`**：
  - `buildCampusStudents` 升级为 `studentCharacterKit` 硬件实例化集群（保留现有 15 条经安全验证的步道与跑道椭圆路线 `specs`，赋予不同学生 A/B 款校服、3 款发型、书包有无及 `0.94..1.03` 真实身高差；其中跑道上 2 名慢跑学生启用高提肘慢跑步态且不背书包）。
  - 顺带将 `buildRoadsideVehicles` 中路边停放车辆的 `StandardMaterial` 升级为低高光真实车漆/玻璃/橡胶轮胎 `PBRMaterial`，彻底清零室外动态系统的塑料感。

---

### 3.2 树冠微风轻摆 GPU 顶点插件与天际线大气融合（`foliageWind.ts` + `loadCampus.ts` + `atmosphere.ts`）

1. **零 CPU 开销树冠微风着色器插件（新建 `src/systems/foliageWind.ts`，接入 `src/world/loadCampus.ts`）**：
   - 基于 Babylon.js `MaterialPluginBase` 实现 `FoliageWindPlugin`（优先级 `190`），仅挂载于 `loadCampus.ts` 中通过 `isLeafLikeMaterial(material)` 判定的室外植被叶片 `PBRMaterial`（约 8~10 个叶片材质，**绝不触碰建筑、玻璃、水面或室内材质**）。
   - **顶点着色器位移公式（兼容 `EXT_mesh_gpu_instancing` Thin Instances 与深度阴影贴图）**：
     - 读取模型局部高度 `positionUpdated.y`（Blender Z-up 导出 glTF Y-up 后，树干根部与花盆底座位于局部 `y <= 0.45 m`）与实例世界偏移（`worldPos`）：
     - 高度权重 `w = clamp((positionUpdated.y - 0.45) * 0.45, 0.0, 1.4)`（**树根与花箱底部位移严格 = `0`，绝不脱离树池！**）。
     - 双频自然微风：`swayX = sin(uWindTime * 1.35 + phase) * 0.032 + sin(uWindTime * 2.9 + phase * 1.7) * 0.011`，`swayZ = cos(uWindTime * 1.15 + phase * 0.8) * 0.024`，叠加至 `positionUpdated.xz += vec2(swayX, swayZ) * w * uWindAmp`。
   - **性能保护**：挂载了 `FoliageWindPlugin` 的 ~9 个叶片 `PBRMaterial` 不加入 `staticMaterials` 的 `mat.freeze()` 列表（或通过统一 Uniform 更新 `uWindTime`），其余 ~65 个建筑/地面材质继续 `mat.freeze()`；当进入室内或 `quality === "low"` 时置 `uWindAmp = 0.0`。注意：室外静态 `shadowGenerator` 维持 `REFRESHRATE_RENDER_ONCE` 绝不每帧重绘阴影贴图，确保 **60 FPS 零掉帧**！
2. **天际线幕墙反射与大气透视融合（`src/world/loadCampus.ts` + `src/systems/atmosphere.ts`）**：
   - 在 `loadCampus.ts` 的 `applyV2MaterialRules` 中识别 `mat_skyline_curtain_blue` 与 `mat_skyline_curtain_champagne`：开启 `environmentIntensity = 1.25`、`clearCoat.isEnabled = true`（`intensity = 0.55, roughness = 0.08`），使远景梅溪湖 CBD 玻璃幕墙真实反射晴空/晚霞云层。
   - 在 `atmosphere.ts` 中将 `mat_skyline_curtain_` 纳入黄昏/夕阳微自发光调控（上午 `intensity = 0.02`，夕阳暖金微光 `0.10`，黄昏城市万家灯火柔和内透 `0.26`），并将各时段线性雾起止距离微调至 `morning: 280..720`、`sunset: 245..620`、`dusk: 205..540`，让 150–360m 处的梅溪湖塔楼群与岳麓远山呈现温润通透的空气透视层次（Aerial Perspective）。

---

## 4. Verification Pack 验收规格书（`Gemini Helium (Medium)`）

Workstream A 与 Workstream B 全部合并后，由验收子代理按顺序执行以下 **6 道自动化硬门禁 + 10 大实机 GPU 视觉机位验收**：

### 4.1 自动化构建、包体、光照与端到端回归门禁
1. **TypeScript 类型零错误**：
   - `npm run typecheck` → **0 errors**。
2. **八包结构、面数、实例化与室内锁审计**：
   - `python blender/scripts/verify_exports.py --json .cache/campus/export_audit.json` → **`VERIFY_EXPORTS: PASS`**（确认室外展开面 `≤ 1,100,000`，8 包总展开面 `≤ 1,200,000`，7 个室内包 SHA-256 零变动，`INST_ARCH_STAIR_*` 全部共享实例化）。
3. **生产拆包构建、Draco 压缩与分发白名单审计**：
   - `npm run build` && `npm run verify:dist` → **PASS**，且核验 `dist/models/campus_exterior.glb` 压缩后文件体积 **严格 `≤ 10.0 MiB`（`10,485,760 B`）**。
4. **Cycles RGB GI 光照贴图存活校验**：
   - `python tests/verify_rgb_lightmaps.py` → **PASS**（验证 `assets/` 与 `dist/` 中 `campus_ground_ao`、`sample_arch_ao` 及 7 个室内 GI 贴图全部完好）。
5. **全量 V2/Stage2 端到端 GPU 回归测试（碰撞、走廊双向步行、7 室内、门触发、泄漏、竞态）**：
   - `python tests/verify_v2.py --gpu` → **100% checks PASS，正常路径 `consoleErrors == []`、`pageErrors == []`、`debugErrorCount == 0`**（重点核对 `s2m1` 四栋教学楼 1F 走廊通行、B5 步行穿过、B4 教室与 B6 接待室按 `E` 进出、`a6:avatar_source_procedural` 与 `a6:no_avatar_network_request` 全部绿灯！）。
6. **60 FPS 硬件 GPU 性能压测（RTX D3D11 WebGL2，`1280×720` High Quality）**：
   - 在 `spawn`（主校门广场含大香樟微风+天际线）、`courtyard`（中央林荫大道含多名双段关节运动学生 NPC + B5 楼梯间）、`b6_lobby`（B6 幕墙+楼梯间+水池平面反射）三个重负载机位各连续采样 `180` 帧：要求 **`p50 FPS ≥ 58`（目标稳定 `60.0 FPS`）**，记录 `triangles`、`drawCalls`、`instanceCount`、`activeTextureCount` 至 `screenshots/verify_phase3_report.json`。

### 4.2 新增 Phase 3 十大必查实机 GPU 截图清单（`tests/verify_route_a_phase3.py`）
所有截图必须在真实硬件 GPU WebGL2（`--use-angle=d3d11`）下实机渲染输出至 `screenshots/`，并逐张人工/多模态自检确认无穿模、无浮空、无塑料高光过曝：

| 序号 | 输出文件名 | Blender 相机坐标 `pos` → `target` / 模式 | 必查审美验收标准 |
| :---: | :--- | :--- | :--- |
| 1 | `p3_avatar_3p_closeup_front.png` | 玩家传送 `[13.5, -76.0, 0.0]` 朝南，切 `third` 视角，自由相机 `[13.5, -78.3, 1.32] -> [13.5, -76.0, 1.18]`（`morning`） | 近景 2.3m 检视 3P 主角正面：白拼深藏青 V 字运动校服、天蓝滚边、左胸校徽、立领、温润肤色、分层碎发与运动跑鞋比例自然，**完全无方块棱角与塑料反光** |
| 2 | `p3_avatar_3p_stride_side.png` | 玩家于 `[15.5, -62.0, 0.0]` 持续 `KeyW` 迈步/奔跑中侧拍 `[17.9, -61.2, 1.15] -> [15.5, -61.2, 0.98]`（`morning`） | 清晰捕捉迈步瞬间 **膝盖自然弯曲、手肘前屈、跑鞋后跟抬起** 及背部立体帆布书包贴合度 |
| 3 | `p3_npc_boulevard_students.png` | `[16.8, -38.5, 1.65] -> [15.6, -24.0, 1.25]`（`morning`） | 中央林荫大道多名步行学生 NPC：A/B 两款校服与 3 款发型层次自然，双腿双臂关节弯曲流畅，香樟树影斑驳 |
| 4 | `p3_b6_west_portal_stairwell.png` | `[8.5, -74.0, 5.2] -> [24.2, -57.2, 10.2]`（`morning`） | `B6 麓山楼` 西侧红砖门框内 5 层通高玻璃楼梯间：透过高透玻璃清晰可见内部 **Z 字双跑折跑梯段、半层休息平台与不锈钢扶手** |
| 5 | `p3_b6_south_facade_stairwells.png` | `[48.0, -96.0, 6.8] -> [56.0, -70.0, 10.5]`（`morning`） | `B6` 南立面两列竖向通高玻璃幕墙楼梯间（Bay `i=3` 与 `i=12`）打破红砖单调重复，顶部与屋面楼梯间机房门窗精准对位 |
| 6 | `p3_b5_portal_and_stairwell.png` | `[4.0, -41.5, 5.8] -> [24.5, -30.5, 10.2]`（`morning`） | `B5 麓辩楼` 西门框悬挑玻璃阳台后方通高折跑楼梯间、1F 楼梯间玻璃门厅与西南侧采光槽细节清晰 |
| 7 | `p3_stairwells_dusk_glow.png` | `[3.5, -83.0, 6.0] -> [26.0, -56.0, 10.5]`（`dusk`） | 黄昏模式下 `B6` 与 `B5` 玻璃楼梯间内部吸顶 LED 亮起暖白内透光，折跑楼梯剪影极具建筑大片感染力 |
| 8 | `p3_skyline_meixihu_panorama.png` | `[13.5, -84.0, 4.8] -> [4.0, 40.0, 24.0]`（`sunset`） | 校外背景彻底告别“4 栋纯白方块”，呈现错落旋转的梅溪湖蓝银玻璃幕墙地标、香槟石材双翼住宅群、连续森林绿丘与岳麓山远山空气透视 |
| 9 | `p3_boulevard_hero_camphors.png` | `[13.5, -81.5, 1.72] -> [8.5, -48.0, 4.2]`（`morning`） | 主校门广场与镜面水池两侧大香樟树冠饱满舒展，顶层嫩绿受光叶与中下层翠绿叶片层次通透，水池倒影丰富，不遮挡校训石与麓山楼 |
| 10 | `p3_aerial_full_campus.png` | `[38.0, -120.0, 58.0] -> [42.0, 8.0, 14.0]`（`morning`） | 全校鸟瞰全局和谐：教学楼屋顶楼梯间机房、林荫大道浓密绿冠、360° 梅溪湖城市群与连绵远山浑然一体 |
