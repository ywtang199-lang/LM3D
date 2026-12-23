# Route A · Phase 4 · Stage 2 实施方案
## 增量纯 CC0 真实 PBR 材质升级与现代校园 CC0 模型精装

- **文档版本**：v1.0（基于本地仓库实况与 Poly Haven Live API 实测核验）
- **方案架构师**：Gemini Carbon High
- **合规铁律**：**100% 纯 CC0（Poly Haven 免登录 HTTPS 直链）+ 项目自有程序化母版**；严禁引入任何需登录、受限许可、维多利亚复古或欧美废土风资产；严禁破坏既有校名、楼名、宣传栏与球场标线贴图。

---

## 1. 本地现状盘点与核心范围决策

### 1.1 已启用基线资产核实（严禁重复引入）
- **既有 11 套 Poly Haven CC0 PBR 贴图**（`assets/textures/cc0/manifest.json`）：
  `brick_warm (red_brick)`、`brick_dark (red_bricks_04)`、`paving_courtyard (concrete_tiles_02)`、`paving_red_brick (red_brick_pavers)`、`stone_light (brushed_concrete)`、`asphalt (clean_asphalt)`、`lawn (grass_ground)`、`bark (bark_brown_02)`、`rock_grey (rock_face_03)`、`danxia_rock (rock_boulder_dry)`、`pavilion_roof (dark_wooden_planks)`。
- **既有 28 件 Poly Haven CC0 `1k` glTF 模型**（`data/cc0-assets.json`）：
  5 乔木（`tree_small_02`, `jacaranda_tree`, `island_tree_01/02`, `fir_tree_01`）、4 灌木（`shrub_01/02/03`, `pachira_aquatica_01`）、4 盆栽花箱（`potted_plant_01/02/04`, `planter_box_01`）、4 室外市政（`modular_street_seating`, `security_camera_01`, `exterior_aircon_unit`, `fire_hydrant`）、9 室内家具陈设（`SchoolDesk_01`, `SchoolChair_01`, `wooden_stool_01`, `modern_arm_chair_01`, `chinese_tea_table`, `modern_coffee_table_01`, `tea_set_01`, `wall_clock`, `book_encyclopedia_set_01`）、2 景石（`boulder_01`, `rock_moss_set_01`）。
- **当前八包体积与面数基线**：
  - `assets/models/campus_exterior.glb`：原始 `19.14 MiB`（`dist/` Draco-16 压缩后 **`7.13 MiB`**，远低于 `32 MiB` 上限），`images = 113`，`expandedTris = 846,934`；
  - 八包总计 `expandedTris = 903,727 / 1,500,000`（距硬上限尚余 **`596,273`** 面）。

### 1.2 战略范围拍板：**聚焦室外主包（`--only-exterior`）+ Web 荷叶 PBR 修复，7 个室内包 SHA-256 保持零变动**

| 评估维度 | 方案 A（拍板推荐）：纯室外主包升级 + 7 室 SHA-256 锁定 | 方案 B（备选不采用）：室外 + 室内同步重导重烘 |
| :--- | :--- | :--- |
| **首屏与漫游视觉覆盖率** | **~95% 核心漫游时长与 100% 首屏宣传机位**（校门、水池、B1–B6 立面与一层敞开走廊、操场跑道、院落花园、鹿苑、晨池、艺术馆外展廊） | 仅对按 `E` 懒加载的局部房间增加 <5% 边际细节（7 室已有 9 件 CC0 家具 + 专属地板/吸音板贴图 + 96~144 采样 Cycles 4 弹射 RGB GI） |
| **构建与烘焙耗时 / 风险** | `build_campus.py --only-exterior` + `bake_lightmaps.py` + `pack_lightmaps.mjs` 仅约 **3~4 分钟**；`verify_exports.py` 中 7 室 `MODULE2_INTERIOR_SHA256` **零改动零回归风险** | 须重跑全部 7 室 `bake_interior_lightmaps.py`（额外 15+ 分钟 Cycles 烘焙），重置 7 个 SHA-256 基线并承担室内探针/材质复测风险 |
| **总包体积控制** | 7 室 `dist` 包维持既有 `~9.8 MiB` 不涨；仅室外压缩包由 `7.13 MiB` 温和增至 **`~9.1 MiB`**（`<= 12 MiB` 目标） | 共享材质贴图打入 7 室会导致整站总体积额外膨胀 `1.5~2.4 MiB` |

> **实施准则**：`materials.py` 中升级的通用材质（如 `stone_warm`、`corridor_door_wood`、`concrete_dark`、`metal_dark`）天然具备向下兼容性，但 Stage 2 导出严格执行 `build_campus.py -- --no-render --only-exterior`，**100% 保持 7 个 `assets/models/interiors/<id>.glb` 字节与 SHA-256 不变**。

---

## 2. 增量纯 CC0 PBR 贴图方案（精选 8 套高 ROI 材质 + 零重采样微法线叠加）

### 2.1 现有薄弱材质痛点与 8 套新增 Poly Haven CC0 贴图映射表
以下 8 个 Poly Haven slug 均已通过 `https://api.polyhaven.com/files/<slug>` 实时校验 **100% 具备 `1k` `Diffuse` + `nor_gl` + `Rough` 三通道直链**，且与既有 11 套完全不重叠：

| 序号 | 本地 `cc0_key` | Poly Haven `slug`（备选） | 升级目标材质 (`materials.py`) | 分辨率策略 (Diff / Nor / Rough) | `grade_texture` 精确调色公式与麓山色板对齐目标 |
| :---: | :--- | :--- | :--- | :---: | :--- |
| 1 | `stone_warm` | **`beige_wall_001`**<br>(`plastered_wall_02`) | `mat_stone_warm`<br>（B1–B6 浅暖米白墙面、门框内衬、走廊墙） | `1024 / 512 / 512` | 消除旧版 256px 无纹理纸板感；锁定麓山暖米白乳胶漆/真石漆色 `sRGB ≈ (216, 198, 168)`（严禁偏土黄脏污）：<br>`lum = arr.mean(axis=2, keepdims=True)`<br>`arr = 198.0 + (lum - lum.mean()) * 0.34 + [18.0, 2.0, -28.0]`，`normal_strength=0.42` |
| 2 | `concrete_clean` | **`concrete_floor_01`**<br>(`concrete_wall_008`) | `mat_concrete_dark`（建筑勒脚/楼梯踏步/基座）<br>`mat_roof_slab`（教学楼平屋面层） | `512 / 512 / 512`<br>（另派生 `512` `roof_slab_diff.jpg` 共享同套法线/粗糙度） | 告别纯色块且严禁发脏：<br>• `concrete_dark`：克制深灰清水混凝土 `arr = 98.0 + (lum - lum.mean()) * 0.40 + [-2.0, 0.0, 4.0]`，`normal_strength=0.50`<br>• `roof_slab`：洁净浅灰屋面水泥 `arr = 154.0 + (lum - lum.mean()) * 0.36 + [1.0, 1.0, -2.0]` |
| 3 | `basalt_slate` | **`slate_floor_03`**<br>(`slate_floor`) | `mat_gate_basalt_wet`（镜面水池压顶石与北挡墙）<br>`mat_gate_slate`（水池石板池底） | `512 / 512 / 512` | 近景水池（`p4s1_pond_morning`）最高频石材！校色为湿润深青黑玄武岩板岩 `sRGB ≈ (44, 50, 58)`：<br>`arr = 48.0 + (lum - lum.mean()) * 0.42 + [-4.0, 2.0, 10.0]`；Roughness 映射压缩至 `[72, 118]`（`0.28~0.46` 柔润石材光泽），`normal_strength=0.48` |
| 4 | `walnut_door` | **`walnut_veneer`**<br>(`natural_walnut_veneer`) | `mat_corridor_door_wood`<br>（B2–B6 一层及多层外廊全部教室木门） | `512 / 512 / 512` | 替换原纯色 `(0.46,0.21,0.14)`；对标实景图 `v4_013350_06.jpg` 暖红胡桃木烤漆门 `sRGB ≈ (126, 64, 45)`：<br>`arr[...,0] = arr[...,0]*0.95 + 28; arr[...,1] *= 0.62; arr[...,2] *= 0.50`，`normal_strength=0.38` |
| 5 | `metal_coated` | **`metal_plate_02`**<br>(`metal_plate`) | `mat_metal_dark`（全校深灰铝窗框/幕墙龙骨/车棚钢柱/宣传栏框） | `512 / 512 / 512`<br>（`mat_statue_bronze` 同步共享其微法线/微粗糙度） | 严禁带卷帘门横槽或铁锈！校色为现代建筑深炭灰氟碳喷涂铝材 `sRGB ≈ (46, 51, 57)`，极低对比度 `0.18` 保留细腻微拉丝高光变化：<br>`arr = 50.0 + (lum - lum.mean()) * 0.18 + [-4.0, 1.0, 7.0]`，`metallic=0.74, normal_strength=0.22` |
| 6 | `roof_slate` | **`roof_slates_03`**<br>(`roof_slates_02`) | `mat_roof_dark`<br>（体育馆·食堂折板大屋顶 + 艺术馆坡屋顶） | `512 / 512 / 512` | 解决鸟瞰与水池远景中两栋大场馆屋顶纯灰单调感；校色为现代深蓝灰金属/石板屋面 `sRGB ≈ (64, 70, 78)`：<br>`arr = 68.0 + (lum - lum.mean()) * 0.45 + [-4.0, 2.0, 10.0]`，`metallic=0.35, normal_strength=0.65` |
| 7 | `track_epdm` | **`running_track`**<br>(`rubberized_track`) | `mat_apron_blue`（完整 PBR）<br>+ **`mat_track_red` / `mat_court_blue` 微法线/微粗糙度叠加** | `512 / 512 / 512` | • `apron_blue` Diffuse 校色为清新天蓝塑胶缓冲区 `arr = 132.0 + (lum - lum.mean()) * 0.30 + [-68.0, 26.0, 60.0]`<br>• 其 `512` EPDM 橡胶颗粒 `nor` + `rough` 同时平铺复用于红跑道与篮球场（见 2.2 节，**绝不覆盖标线 Base Color**） |
| 8 | `crimson_granite` | **`granite_tile_02`**<br>(`marble_01`) | `mat_crimson_pedestal`<br>（孔子铜像红花岗岩基座、光荣榜石材底座） | `512 / 512 / 512` | 替换原纯色 `(0.48,0.10,0.09)` 为抛光印度红花岗岩晶斑质感 `sRGB ≈ (132, 38, 36)`：<br>`arr = 62.0 + (lum - lum.mean()) * 0.46 + [70.0, -24.0, -26.0]`；Roughness 压至 `[52, 92]`（`0.20~0.36` 温润抛光石材），`normal_strength=0.32` |

### 2.2 标志性球场与铭文材质“保底色 + `KHR_texture_transform` 微法线/粗糙度叠加”实证契约
已在本地 **`Blender 5.3.0` (`02f0899d78e3`)** 实测导出验证：
- 当 `Base Color` 直连原有 `1×1` 贴图（无 `Mapping` 节点），而 `Normal` 与 `Roughness` 共享 `ShaderNodeTexCoord(UV) -> ShaderNodeMapping(Scale=(Su, Sv, 1))` 时，Blender 5.3 glTF 导出器会在 `normalTexture` 与 `metallicRoughnessTexture` 上独立生成 `extensions.KHR_texture_transform.scale = [Su, Sv]`，**`baseColorTexture` 保持 `1×1` 零重采样、零模糊**；`@gltf-transform`（`pack_lightmaps.mjs` / `compress_dist_models.mjs` 均已注册 `ALL_EXTENSIONS`）与 Babylon `7.54.3` glTF Loader 原生解析为独立 `bumpMatrix / reflectivityMatrix`！
- **精确接入清单（仅新增 `make_textured_detail_pbr_mat` 辅助函数，0 额外贴图字节）**：
  1. `mat_track_red`：保留 `track_red.png`（6 条白色跑道分道线 100% 原样），叠加 `track_epdm_nor.jpg` + `track_epdm_rough.jpg`，`uv_scale = (24.0, 24.0)`，`normal_strength = 0.52`；
  2. `mat_court_blue`：保留 `basketball_court.png`（三分线/罚球区标线 100% 原样），共享叠加 `track_epdm_nor.jpg` + `track_epdm_rough.jpg`，`uv_scale = (14.0, 26.0)`，`normal_strength = 0.32`；
  3. `mat_turf_pitch`：保留 `turf_pitch.png`（足球场白线与深浅草坪条纹 100% 原样），**零新增字节复用既有 `lawn_nor.jpg` + `lawn_rough.jpg`**，`uv_scale = (28.0, 42.0)`，`normal_strength = 0.45`；
  4. **严禁触碰清单**：`school_sign`、`motto_wall`、`motto_vertical_blue`、`honor_board`、`notice_board`、`lushan_lou`、`lubian_lou`、`luxue_lou`、`luwen_lou`、`luxing_lou`、`rostrum_led` 保持现状，绝不叠加高频凹凸干扰文字笔画清晰度；所有叠加贴图节点必须保持 `tex_node.extension = "REPEAT"`。

### 2.3 顺带闭环：镜面水池荷叶黄昏偏黑与平涂感修复（`src/systems/livingWorld.ts:229-275`）
- **根因核实**：水池荷叶并非 `gate_pond_modules.py` 的 GLB 网格，而是 `src/systems/livingWorld.ts` 运行时创建的 `MeshBuilder.CreateDisc("LILY_PAD_*")` + 旧版 `StandardMaterial("MAT_LILY_PAD")`。`StandardMaterial` 完全不采样 `campus_sky.hdr` IBL 环境光，在黄昏（`sun.intensity = 0.46, sun.direction.y = -0.156`）下漫反射趋近 `0.02` 线性值，经 ACES + LUT 后压成死黑剪影；白天又呈无叶脉纯绿扇形平涂片。
- **Stage 2 同步微调（~25 行 TS，0 外部资源）**：在 `livingWorld.ts` 将 `MAT_LILY_PAD` 与 `MAT_LOTUS_BLOSSOM` 升级为 `PBRMaterial`（荷叶配一张 `128×128` 柔和放射叶脉与深浅绿边缘渐变的共享 `DynamicTexture`，`roughness = 0.44, metallic = 0.0, environmentIntensity = 0.82`，黄昏借由 HDRI 环境辐照与微弱环境底色 `(0.012, 0.026, 0.014)` 呈现自然墨绿浮叶，彻底消除死黑剪影与白天平涂感）。

---

## 3. 增量免登录 CC0 3D 模型与校园近景道具升级方案

### 3.1 审美筛查与反违和准则
- **明确剔除 `metal_trash_can`**：经 `task-326` 实查其 glTF 节点（`collection: hidden_alley`，带铁锈节点 `metal_trash_can_rust*` 的美式后巷波纹镀锌圆铁桶），与中国现代中学极简市政设施严重违和，**严禁引入**。
- **主广场/庭院双色分类垃圾桶升级策略**：针对 `environment.py:1068-1074` 目前用 4 个未倒角纯色方块拼出的双色垃圾桶（在出生点 `v2_spawn_trees_lamps.png` 中央偏左非常显眼），在 **`blender/generators/prop_masters.py`**（与既有现代深炭灰路灯、自行车同源）新增现代校园市政双分类垃圾桶倒角母版 **`recycling_bin_pair`**（深炭灰喷涂钢外框 + 弧形防雨顶盖 + 蓝色“可回收”/绿色“其他垃圾”双内胆与不锈钢投口压条，底心归一 `0.94 m`，`≤ 460` 面，6 处共享网格实例化，复用新 `metal_coated` PBR 材质）。

### 3.2 精选 5 件纯 CC0 `1k` glTF 模型规格清单（全部经 Poly Haven Live API 实测验证 `1k` glTF 可用）

| Asset ID | Poly Haven 实测 `1k` 元数据 | `data/cc0-assets.json` 配置 (`heightM` / `maxTris` / `alpha`) | 子节点筛选 (`SELECT_EXACT_NAMES`) & 调色 (`MATERIAL_VARIANTS`) | 校园投放位置、实例数与零阻挡碰撞契约 |
| :--- | :--- | :--- | :--- | :--- |
| **`fern_02`** | `1k glTF = True`<br>`fern_02.bin = 172 KB`<br>4 变体节点 (`784~2384` 面) | `family: "shrub"`<br>`heightM: 0.46`<br>`maxTris: 600`<br>`alpha: "leaf_mask"` | 选取原生低面精巧簇 `{"fern_02_a"}`（原生仅 `784` 面，轻度减面至 `≤600` 面）；`configure_leaf_mask_material(cutoff=0.42)` 自动获 WebGL 微风与逆光 SSS | **22 处 `INST`（无碰撞）**：晨池丹霞假山石缝岸线（8 簇）、鹿苑花园景石与方亭石阶边（8 簇）、教学楼院落大香樟树池背阴花境（6 簇），全部退入绿化土坪 `≥0.35 m` |
| **`calathea_orbifolia_01`** | `1k glTF = True`<br>`.bin = 398 KB`<br>5 变体节点 (`1802~5904` 面) | `family: "shrub"`<br>`heightM: 0.48`<br>`maxTris: 650`<br>`alpha: "leaf_mask"` | 选取紧凑圆润株型 `{"calathea_orbifolia_01_d"}`（原生 `1,802` 面 → `≤650` 面）；双面 `MASK` 阔叶地被 | **18 处 `INST`（无碰撞）**：主校门牌匾花坛前缘（4 簇）、孔子像广场背侧花境（4 簇）、B6 麓山楼南侧绿带与院落花坛转角（10 簇），彻底丰富近景地被层次 |
| **`korean_fire_extinguisher_01`** | `1k glTF = True`<br>`.bin = 273 KB`<br>单节点 `9,913` 面 | `family: "prop"`<br>`heightM: 0.54`<br>`maxTris: 550`<br>`alpha: "opaque"` | 单主体保留原厂红罐/压力表/喷管 UV 贴图（`512px` 烘焙缩放，减面至 `≤550` 面） | **14 处 `INST`（紧贴墙根 `≤0.18 m`，无阻挡代理）**：`B2–B6` 一层敞开走廊楼梯间/消火栓旁成对摆放（5×2=10 具，距 `verify_v2.py` 走廊测试轴线 `>1.1 m` 绝对不挡路！）、主/后门卫室门口内侧（2 具）、内单车棚与垃圾站旁（2 具） |
| **`outdoor_table_chair_set_01`** | `1k glTF = True`<br>`.bin = 446 KB`<br>1 桌 + 2 折叠椅 (`9,828` 面) | `family: "bench"`<br>`heightM: 0.76`<br>`maxTris: 1400`<br>`alpha: "opaque"` | 全选 3 节点合并减面至 `≤1,400` 面；新增变体 `"campus_teak_charcoal"`（木条校色暖柚木 `[0.34,0.19,0.10], r=0.58`，钢架深炭灰 `[0.055,0.062,0.070], m=0.45`） | **5 套 `INST` + 紧凑 `COLLIDE_PROXY_*` 包围盒**：鹿苑花园东南读书草坪角 `(95.5,-38.5)` 与 `(95.5,-25.5)`、院落休闲草坪角 `(64.5,-22.5)` 与 `(64.5, 2.5)`（避开 `Y=-18.5/6.5` 红砖路与 `X=74.6` 东连廊）、艺术馆户外展廊北草坪角 `(71.8, 22.2)`（完全避开 `Y=19.0/26.0` 室内门步行测试线！） |
| **`standing_chalkboard_01`** | `1k glTF = True`<br>`.bin = 98 KB`<br>单节点 `2,372` 面 | `family: "prop"`<br>`heightM: 1.16`<br>`maxTris: 600`<br>`alpha: "opaque"` | 保留木框+黑板双材质槽，新增变体 `"campus_walnut_board"`（木框暖胡桃木 `[0.36,0.19,0.12]`，板面深石板黑 `[0.06,0.07,0.08], r=0.78`） | **3 处 `INST` + `COLLIDE_PROXY_*`**：① 东配楼户外美术展廊南端导览牌 `(76.3, 12.8)`（正入 `v2_s2m3_web_gallery` 镜头，绝不挡 `X=74.6` 连廊）；② 食堂一层入口外侧菜单导示 `( -15.4, 56.5 )`；③ B6 门厅东南宣传角 `(32.0, -73.8)` |

*(注：景石细节继续深化复用已锁定的 `rock_moss_set_01` 六个子石节点 `rock01..rock06` 与 `boulder_01`，无需重复下载冗余大体积岩石包，把贴图槽位留给上述高辨识度植物与校园道具。)*

---

## 4. 体积/显存预算、台账防覆盖修复与全链路验收矩阵

### 4.1 贴图分辨率、包体与面数预算表（衔接 Stage 3 KTX2）
- **贴图尺寸硬约束**：仅 `stone_warm_diff.jpg`（覆盖全校教学楼大面积墙面）使用 `1024×1024`，其余全部新增 CC0 法线、粗糙度、次级漫反射及新增 CC0 模型烘焙贴图一律限制为 **`512×512`**（Blender 导出 WebP `quality=78`）。这使所有新增贴图边长均为标准 $2^n$（`512` / `1024`），为 **Stage 3 一键转码 `ETC1S / UASTC KTX2` 显存直降 75%** 奠定零对齐损耗基础。
- **Stage 2 预算红线（同步写入 `blender/scripts/verify_exports.py` `audit_phase4_stage2_exterior`）**：
  - 展开三角面：新增 5 件 CC0 模型 + 市政分类桶共约 `+43,500` 展开面（唯一网格仅 `+3,760` 面）；室外包 `expandedTris` 预计 **`~890,500`**（门禁上限 `PHASE4_STAGE2_MAX_EXTERIOR_EXPANDED_TRIS = 1_050_000`），八包总计 **`~947,300`**（门禁上限 `1,200_000`，远低于 `1,500,000` 硬上限）；
  - GLB 图像数：`113 -> ~144`（门禁上限 `PHASE4_STAGE2_MAX_IMAGES = 162`，同时将 `audit_phase3_exterior` 的图像上限平滑承接至 Stage 2 常量）；
  - 包体大小：原始 `assets/models/campus_exterior.glb` 预计 **`~21.1 MiB`**（门禁上限 `≤ 25.0 MiB` 含烘焙图），生产构建 `dist/models/campus_exterior.glb`（Draco-16）预计 **`~9.0 MiB`**（门禁上限 **`≤ 12.0 MiB`**）；
  - 7 个室内包 SHA-256：**必须 100% 匹配既有 `MODULE2_INTERIOR_SHA256` 字典**。

### 4.2 【关键防坑】`docs/V2_ASSET_LICENSES.md` 第 5 节 V3 音频台账防覆盖修复
经核查 `blender/scripts/fetch_cc0.py:107-141, 615`：
- **现存隐患**：`fetch_cc0.py` 的 `STATIC_SECTIONS` 常量只写到了 `## 4. 现有 V1 资源（沿用）`，一旦运行 `python blender/scripts/fetch_cc0.py --lock`，`render_licenses()` 会直接整文件覆写 `docs/V2_ASSET_LICENSES.md`，**导致第 68–84 行的 `## 5. V3 按需懒加载音频资源`（12 条音频 SHA-256 台账）被清空丢失！**
- **强制修复要求**：
  1. 在 `fetch_cc0_assets.py` 下载并校色全部 `19` 套（11 旧 + 8 新）CC0 PBR 贴图后，对 `assets/textures/cc0/*.jpg` 逐文件计算 `sha256` 与字节数写入 `assets/textures/cc0/manifest.json`；
  2. 修改 `blender/scripts/fetch_cc0.py` 的 `render_licenses()`：
     - 读取现有 `docs/V2_ASSET_LICENSES.md` 中从 `\n## 5. V3 按需懒加载音频资源` 开始的尾部音频章节原样保留（或将完整第 5 节固化并动态拼接）；
     - 将 `## 4.` 升级为基于 `assets/textures/cc0/manifest.json` 自动渲染的 **Poly Haven CC0 PBR 贴图逐件 SHA-256 台账表**（含全部 19 套贴图的 Slug、来源 URL、CC0 1.0、通道尺寸、SHA-256 与 `grade_texture` 调色说明），并为新增 5 件 CC0 3D 模型补齐 `PROCESS_NOTES`！

### 4.3 标准执行流水线（供执行代理严格按序运行）
```powershell
# 1. 拉取并校色 8 套增量 CC0 PBR 贴图（含 SHA-256 写入 manifest.json）
python blender/scripts/fetch_cc0_assets.py

# 2. 拉取并锁定 5 件增量 CC0 1K glTF 模型（保护第 5 节 V3 音频表并刷新第 1/4 节台账）
python blender/scripts/fetch_cc0.py --lock
python blender/scripts/fetch_cc0.py --verify-cache

# 3. 仅重导室外包（7 个室内 GLB 保持字节与 SHA-256 零改动！）
D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render --only-exterior

# 4. OptiX Cycles 重烘室外地面 + 英雄建筑多弹射 RGB GI 光照贴图（吸收新石材/木门/板岩真实色溢）并封包
D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/bake_lightmaps.py
node scripts/pack_lightmaps.mjs

# 5. GLB 离线契约与八包预算/室内 SHA-256 审计
python blender/scripts/verify_exports.py --json .cache/campus/export_audit.json

# 6. Web 构建（含 Draco-16 压缩）与产物白名单校验
npm run typecheck
npm run build
npm run verify:dist

# 7. 全量 GPU 自动化回归、V3 切片回归与 60 FPS 性能压测
python -u tests/verify_rgb_lightmaps.py
python -u tests/verify_v2.py --gpu
python -u tests/verify_v3_slice1.py
python -u tests/verify_v3_slice2.py
python -u tests/verify_v3_slice3.py
python -u tests/bench_pond.py
```

### 4.4 Stage 2 专项高对比 WebGL 实机审片矩阵（8 机位 `screenshots/p4s2_*.png`）
新建或扩展截图验证脚本生成以下 **8 张 `1280×720` 真实 GPU 截图**，逐张对照 Stage 1 / Phase 3：
1. `screenshots/p4s2_pond_basalt_and_lilies_morning.png`（近景斜俯镜面水池压顶石 `[3.2, -73.9, 0.75] -> [1.5, -62.0, 0.10]`：核验 `slate_floor_03` 湿润深玄武岩板岩法线微光泽、水下板岩池底与 PBR 叶脉荷叶质感）；
2. `screenshots/p4s2_pond_lilies_dusk.png`（同水池黄昏机位：核验 `livingWorld.ts` PBR 荷叶与睡莲在黄昏天光下彻底告别死黑剪影）；
3. `screenshots/p4s2_b5_corridor_stucco_door_extinguisher.png`（B5 一层敞开外廊近景 `[27.5, -31.8, 1.65] -> [36.5, -33.2, 1.45]`：同框核验 `stone_warm` 细腻米白真石漆墙面法线、`walnut_door` 红胡桃木教室门木纹、`concrete_clean` 地面勒脚与墙根成对 `korean_fire_extinguisher_01`）；
4. `screenshots/p4s2_plaza_bench_recycling_bins_planter.png`（主广场西侧休息区 `[13.2, -62.2, 1.45] -> [10.4, -59.5, 0.65]`：核验新市政双色分类垃圾桶倒角母版 + `metal_coated` 喷涂金属质感 + 树池/花境 `calathea_orbifolia_01` 阔叶地被）；
5. `screenshots/p4s2_track_turf_court_micro_pbr.png`（操场跑道与足球场交界低机位 `[-31.5, -26.0, 1.85] -> [-44.0, -14.0, 0.92]`：核验 `KHR_texture_transform` 叠加后红跑道 EPDM 橡胶颗粒高光/凹凸、天蓝缓冲区 PBR、足球场草丝微法线，且白色分道线/边线 100% 锐利无重采样模糊）；
6. `screenshots/p4s2_deer_garden_study_nook_ferns.png`（鹿苑花园读书角与景石 `[91.5, -42.5, 1.75] -> [94.2, -31.5, 1.15]`：核验 `outdoor_table_chair_set_01` 柚木折叠桌椅、方亭暗木屋瓦与景石边 `fern_02` 蕨类丛落）；
7. `screenshots/p4s2_morning_pond_danxia_ferns.png`（北侧晨池假山岸线 `[1.2, 37.8, 1.75] -> [5.4, 46.2, 1.10]`：核验丹霞景石缝隙间 `fern_02` 蕨类微风摆动与晨池水面反射）；
8. `screenshots/p4s2_gallery_chalkboard_and_confucius_pedestal.png`（户外美术展廊或孔子像基座近景 `[75.2, 10.6, 1.55] -> [77.2, 15.8, 1.20]`：核验 `standing_chalkboard_01` 展廊导览黑板与东配楼 `roof_slate` 屋面质感，并在 `verify_p4s2` 报告中附孔子像 `crimson_granite` 抛光红花岗岩基座特写核验）。
