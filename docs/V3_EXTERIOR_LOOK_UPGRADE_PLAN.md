# 《外景长相跃升蓝图》（V3 Exterior Look Upgrade Plan）
## 长沙市麓山梅溪湖实验中学 3D 校园探索游戏 · 实景对标与视觉换代工程方案

- **文档版本**：v1.0（基于 12 张当前 GPU 实机截图 × 25 张新入库高清实景照片逐帧对照 + 全链路源码实证审计）
- **主责架构师**：首席美术与建筑视觉架构师（Aesthetics & Visual Fidelity Lead）
- **核心优先级**：**先彻底换代外景长相（Exterior First）**，在不破坏任何玩法、碰撞、锚点与 7 间室内 GLB 的前提下，通过 **Blender 真建模/真材质（Track A） × WebGL 运行时物理着色/光影氛围（Track B）** 双轨并行，实现“一眼换代”的建筑摄影级实景跃升。
- **硬性协同边界与红线**：
  1. **7 个室内 GLB 零改动**：所有 Blender 重建必须使用 `--only-exterior` + `bake_lightmaps.py` + `pack_lightmaps.mjs`，7 间室内 GLB 的 `MODULE2_INTERIOR_SHA256` 保持 100% 不变。
  2. **性能与体积红线**：室外展开三角面 `<= 1,050,000`（当前 `889,804`，余量 `160,196`），8 包合计 `<= 1,200,000`（硬上限 `1,500,000`）；`assets/models/campus_exterior.glb <= 25 MiB`（当前 `19.86 MiB`）；`dist/models/campus_exterior.glb`（Draco-16）`<= 12.0 MiB`（当前 `7.72 MiB`）；室外非光图图像数 `<= 162`（当前 `162`，总图像 `164`）。
  3. **100% 兼容 Stage 3 混合 KTX2 管线**（参见 `docs/ROUTE_A_PHASE4_STAGE3_PLAN.md`）：所有新增/修改贴图严格 **4 像素对齐（`2^n`）**；带中文文字/精细线条的贴图命名严格命中 `TIER3_TEXT_LINE_RE`（如 `school_sign*`、`notice_board*`、`curtain_b6*`、`window_glass*`、`tower_facade*`）。
  4. **零破坏锚点与玩法契约**：严禁修改 `SPAWN_MAIN` 位置（公差 `<= 2 cm`）、`COLLIDE_*` 通行体验、`V3_ANCHOR_SURVEY.json` 所有交互点（4 篮球场 8 篮筐、`mat_rostrum_led`、鹿苑 4 鹿、晨池水面、单车棚、10 处打卡点与 7 处室内门口触发区）。

---

## 1. 实景 vs 现状逐项视觉诊断表（按第一眼破坏力排序）

> **总评**：当前 V2 外景在空间布局与建筑体量上已打下极好底子（尤其是 Stage 2 精修的校门书卷墙、海鸥翼主席台、东连廊柱列与 Cycles RGB GI 基础），但**第一眼观感仍被 6 个 P0 级“廉价感/错位感痛点”严重拖累**：① 欧式老旧粗黑缝红砖替代了细腻的现代陶土面砖；② 错名且带黑框红底的假楼牌；③ 像塑料片一样死蓝且千窗一面的窗户；④ 零雾化贴脸压境的低模天际线高楼墙；⑤ 像监狱铁板一样的死黑实心围墙；⑥ 第一帧暗沉灰水泥地 + 简陋宣传栏 + 卡通泳池蓝水池 + 鸟瞰荧光绿屋顶。逐项拆解如下：

| 级别 | 编号 | 视觉痛点（直言不讳） | 当前 GPU 截图证据 (`screenshots/`) | 实景高清照片证据 (`references/`) | 根因源码定位 | 最优解决策略 |
| :---: | :---: | :--- | :--- | :--- | :--- | :--- |
| **P0** | **P0-1** | **1#–8# 外墙楼牌全线错名 + 假红底黑框贴纸**<br>B5 标成错别字“麓辩楼”、B4 标成“麓学楼”、B3 标成“麓问楼”、B2 标成“麓行楼”，B1/NW/E_HALL 缺牌；造型竟是黑金属框+暗红贴纸块，像廉价挂牌 | `v2_s2m1_web_b5_portal.png`<br>`v2_s2m1_web_b6_lobby.png`<br>`v2_spawn_trees_lamps.png` | `aerial/v2_P004301_campus_aerial_angle.jpg`<br>`aerial/v2_P010482_campus_high_angle_day.jpg`<br>`buildings/v2_P006618_luxue_lou_plaque_snow.jpg`<br>`buildings/v2_P007548_luwen_lou_plaque_and_top.jpg`<br>`buildings/v2_P011351_luxing_lou_gym_plaque_proof.jpg`<br>`buildings/v2_P011614_luyi_lou_art_plaque.jpg` | `data/buildings.json` 旧 `verticalSign`<br>`blender/generators/buildings.py:_add_sign_panel`<br>`blender/scripts/generate_textures.py:make_vertical_building_plaque` | **Track A**：按官方 1#–8# 全面纠偏；废除底板贴纸，改用 **无边框 3D 挤出深钴蓝金属立体字**（正面 `#1B57B2` + 侧面深藏蓝 `#0D1C30`）直贴红砖墙，反倒净省 5 张贴图且全距离刀锋锐利 |
| **P0** | **P0-2** | **红砖外墙过于粗犷老旧（“欧式农舍仓库砖”）**<br>单砖被拉伸到 ~52 cm 巨宽，粗黑灰缝 + `normal_strength=0.92` 导致东连廊柱仅容 1.5 块砖，全校建筑显脏显糙 | `v2_aerial_overview.png`<br>`v2_s2m2_web_gate_sign.png`<br>`v2_s2m1_web_b5_portal.png`<br>`v2_east_pergola_benches.png` | `buildings/v2_P003536_teaching_facade_sunset_4x.jpg`<br>`aerial/v2_P004301_campus_aerial_angle.jpg`<br>`buildings/v2_P011614_luyi_lou_art_plaque.jpg`<br>`buildings/v2_P020224_east_brick_corridor_red_grille.jpg` | `blender/generators/materials.py` (`brick_warm` 加载欧式 CC0 粗老砖)<br>`blender/generators/arch_profiles.py` (`BRICK_TILE=4.2`) | **Track A**：用程序化高精度 1024² **现代细长条陶土劈开砖**（温润赭红 `#B44B31`、细暖同色勾缝、细腻哑光微凹凸 `normal_strength=0.42`）+ 修正比例，覆盖全校 45%+ 视觉面积，一举提纯建筑高级感 |
| **P0** | **P0-3** | **建筑窗户“死蓝塑料片” & 麓山楼大厅发白失真**<br>所有窗户 `metallic=0.55` 呈廉价宝蓝塑料片，毫无室内深度与黄昏自习灯火；第一帧右侧麓山楼一层大厅像空荡荡惨白纸盒，与上方刺眼蓝幕墙断层 | `v2_spawn_trees_lamps.png`<br>`v2_s2m2_web_gate_sign.png`<br>`v2_s2m1_web_b6_lobby.png`<br>`v2_s2m3_web_north_gate.png` | `buildings/v2_P022479_main_gate_sign_wall_clear_day.jpg`<br>`buildings/v2_P014968_double_height_lobby_led.jpg`<br>`buildings/v2_P003536_teaching_facade_sunset_4x.jpg`<br>`buildings/v2_P015429_teaching_wing_night_corridors_a.jpg` | `src/world/loadCampus.ts:applyV2MaterialRules`<br>`blender/generators/teaching_modules.py:_make_b6_lobby_interior`<br>`blender/scripts/generate_textures.py:make_curtain_wall_b6_texture` | **Track B（核弹级）**：新增 `CampusWindowGlassPlugin`，以物理菲涅尔 + 世界坐标程序化室内视差纵深/日光灯/窗帘 + 三时段动态晚自习灯火彻底换代；<br>**Track A**：升级 `curtain_b6.png` 透视吊顶灯层 + 补齐 B6 挑高大厅高挂 LED 大屏、暖木校徽背景墙与拼花大理石地砖 |
| **P0** | **P0-4** | **天际线高楼“0 雾化贴脸压境”+ 刺眼深蓝方块楼**<br>`R=146..196 m` 紧贴校园，`fogStart=280 m` 导致高楼 0% 雾化、对比度爆炸，在第一帧/鸟瞰/鹿苑直接抢镜压迫 | `v2_spawn_trees_lamps.png`<br>`v2_aerial_overview.png`<br>`v2_s2m4_web_pavilion_detail.png`<br>`v2_s2m4_web_rostrum_canopy.png` | `aerial/v2_P010482_campus_high_angle_day.jpg`<br>`buildings/v2_P003536_teaching_facade_sunset_4x.jpg`<br>`buildings/v2_P012105_teaching_roof_windows_sunset.jpg`<br>`environment/v2_P013400_rostrum_canopy_wide_4x.jpg` | `src/systems/atmosphere.ts` (`fogStart=280..720`)<br>`blender/generators/environment.py:skyline_specs` | **Track B**：新增 `SkylineAerialHazePlugin` 仅对校外 `R > 135 m` 建筑与远山施加瑞利空气透视+地雾融合（校内 0–130 m 绝对清晰）；<br>**Track A**：高楼外推至 `R=195..248 m`、降矮过近楼栋、去除鹿苑东侧贴脸蓝黑方块，改为柔和浅暖米灰住宅立面 |
| **P0** | **P0-5** | **南/北/西三面校园围墙“死黑实心铁板”**<br>红砖柱间夹着 1.25 m 高纯黑不透光厚板，北后门与单车棚背景像监狱黑墙 | `v2_s2m3_web_north_gate.png`<br>`v2_bike_shed_closeup.png`<br>`v2_s2m2_web_gate_sign.png` | `buildings/v2_P005516_back_gate_brick_booth_a.jpg`<br>`buildings/v2_P022479_main_gate_sign_wall_clear_day.jpg`<br>`environment/v2_P020498_bike_shed_sloped_polycarbonate.jpg` | `blender/generators/environment.py:669` (`white_diag=False` 分支直接放实心 `metal_dark` 盒) | **Track A**：新建共享实例化 `INST_ARCH_FENCE_BAY` 45° 斜格栅通透金属围栏（砖柱加石压顶帽 + 隐藏碰撞盒），全校南/北/西围墙彻底通透见树见光 |
| **P0** | **P0-6** | **第一帧暗灰水泥网格地 + 粗白高树池 + 半截简陋宣传栏 + 泳池蓝水池**<br>玩家进入游戏第 1 秒地砖过灰沉闷、右下角怼着简陋红盖宣传栏、水池蓝得像塑料泳池、中轴缺成排蓝红雨棚宣传栏 | `v2_spawn_trees_lamps.png`<br>`p4s2_plaza_bench_recycling_bins_planter.png` | `aerial/v2_P004301_campus_aerial_angle.jpg`<br>`buildings/v2_P022479_main_gate_sign_wall_clear_day.jpg`<br>`environment/v2_P018498_boulevard_boards_walkway.jpg` | `blender/generators/materials.py` (`paving_courtyard`)<br>`blender/generators/environment.py` (`notice_board` / 树池)<br>`src/world/pondWaterPlugin.ts` & `atmosphere.ts` | **Track A**：升级 `paving_courtyard` 为明亮清爽浅银灰/米白条纹花岗岩拼花；修低树池边框并精修中轴 4 联排蓝立柱弧顶红框宣传栏、将挡住第一帧右下角的旧板移位升级；<br>**Track B**：将校门镜面水池调为深墨黑石静水+高清晰建筑倒影 |
| **P1** | **P1-1** | **鸟瞰 5 栋楼屋顶全铺虚构“荧光绿草坪屋顶”**<br>高空视角 5 个大屋顶一片刺眼荧光绿 + 块状假灌木，像低幼塑料沙盘 | `v2_aerial_overview.png` | `aerial/v2_P010482_campus_high_angle_day.jpg`<br>`aerial/v2_P022468_campus_overview_cover_hd.jpg`<br>`buildings/v2_P012105_teaching_roof_windows_sunset.jpg` | `blender/generators/buildings.py:617-624` (`mats["lawn"]` 铺满教学楼屋面) | **Track A**：移除虚构屋顶绿草坪与方块灌木，替换为真实浅暖灰防水混凝土分格屋面 + 女儿墙细压顶与有序空调设备，鸟瞰立刻真实且**净减三角面** |
| **P1** | **P1-2** | **教学楼西门框横条窗缺失 + 东连廊缺密排红棕格栅顶与灯带**<br>西门框南红砖面仅简单小窗洞；东连廊顶棚为稀疏灰木条，失去实景红棕铝方通长廊韵律 | `v2_s2m1_web_b5_portal.png`<br>`v2_east_pergola_benches.png` | `aerial/v2_P004301_campus_aerial_angle.jpg`<br>`buildings/v2_P006618_luxue_lou_plaque_snow.jpg`<br>`buildings/v2_P020224_east_brick_corridor_red_grille.jpg` | `blender/generators/buildings.py:800-820`<br>`blender/generators/backgate_corridor_modules.py:1219-1231` | **Track A**：教学楼西门框南立面补齐特征性不对称长横槽窗；东连廊 `INST_ARCH_PERGOLA_RAFTER` 改为暖红棕烤漆密排铝方通（pitch `0.50 -> 0.28 m`）+ 纵贯嵌入式白光条形 LED |
| **P1** | **P1-3** | **沁园（晨池）假山如圆球馒头 + 瀑布为乳白塑料柱 + 缺“沁园”红字石**<br>3 根发白半透明柱体充当瀑布，扁平三角充当锦鲤，假山圆钝且无标志性题字石 | `p4s2_morning_pond_danxia_ferns.png` | `environment/v2_P003287_qinyuan_rockery_pond_a.jpg` | `blender/generators/environment.py:517-552` | **Track A**：重构叠石假山为阶梯错落棱角山石 + 薄透分层跌水帘（低透明度贴石弧面）+ 岸边立自然黄石 3D 红字 **“沁园”** 景石；<br>**Track B**：`PondWaterPlugin` 为北晨池赋予清澈浅绿褐倒影水色 |
| **P1** | **P1-4** | **北后门外露诡异淡绿地坪 + 伸缩门机头巨大荧光红块**<br>左侧马路旁 `outer_ground` 露出一大块死绿平地；伸缩门机头顶部一整块刺眼红方片 | `v2_s2m3_web_north_gate.png` | `buildings/v2_P005516_back_gate_brick_booth_a.jpg`<br>`buildings/v2_P007109_back_gate_brick_booth_b.jpg` | `blender/generators/environment.py` (人行道缺段)<br>`blender/generators/backgate_corridor_modules.py:1098-1102` | **Track A**：补齐北后门外侧连续花岗岩人行道与路缘石消除露底绿块；将机头大红块缩小为精致暗灰箱体 + 细长 LED 滚动灯条 + 后门岗亭补树与警示锥 |
| **P1** | **P1-5** | **单车棚无地面车位白线；旗台缺深红花岗岩铭牌台阶；鹿苑 4 鹿像荧光橙塑料**<br>单车棚地面空灰；旗台纯白无校徽铭牌；梅花鹿高光太强发荧光塑料橙 | `v2_bike_shed_closeup.png`<br>`v2_s2m4_web_pavilion_detail.png` | `environment/v2_P020498_bike_shed_sloped_polycarbonate.jpg`<br>`environment/v2_P011149_flagpole_terrace_empty_front.jpg` | `blender/generators/environment.py:_add_bike_shed`<br>`blender/generators/pavilion_rostrum_modules.py` | **Track A**：单车棚地面改深灰沥青+白色网格车位线+不锈钢顶棚爪件；旗台底阶改深红花岗岩+倾斜校徽金字铭牌；鹿苑 4 鹿 `mat_deer_tangerine` 降饱和/提粗糙度至温润雕塑哑光陶橙 |
| **P2** | **P2-1** | **三时段光照反差偏平 + 晚霞天空缺少火烧云层次 + 绿植微偏荧光**<br>上午投影过浅显平，夕阳云层单调缺乏实景紫粉/熔金火烧云韵味，草坪与树叶绿得略冲 | `v2_spawn_trees_lamps.png`<br>`v2_aerial_overview.png`<br>`v2_s2m4_web_rostrum_canopy.png` | `buildings/v2_P003536_teaching_facade_sunset_4x.jpg`<br>`buildings/v2_P012105_teaching_roof_windows_sunset.jpg` | `src/world/daylight.ts`<br>`src/systems/atmosphere.ts`<br>`src/engine/createScene.ts:SKY_FRAGMENT` | **Track B**：升级 `SKY_FRAGMENT` 双层高空拉丝晚霞云；精修 33³ 建筑摄影级 LUT（收敛荧光菜绿、提纯陶土砖与冷蓝阴影反差）；强化主席台膜棚通透感 |
| **P2** | **P2-2** | **二层砖砌天桥、圆钢柱深灰雨棚连廊、六角飞檐木亭待补完**<br>实景中另有 3 处标志性校园景观细部尚未建入 | 全校鸟瞰与东/北连接区 | `buildings/v2_P021792_elevated_brick_skybridge.jpg`<br>`buildings/v2_P015915_steel_column_dark_canopy_corridor.jpg`<br>`environment/v2_P013183_hexagonal_wooden_pavilion_a.jpg` | — | **Phase E2 深度精修**：避免首波范围膨胀，待 Phase E1 验收通过后再按剩余 `~108k tris` 预算精建 |

---

## 2. 分阶段路线图（Phase E1 首波换代 vs Phase E2 深度精修）

### 2.1 总体节奏
- **Phase E1（首波“一眼换代”外景大改 · 立刻并行开工）**：
  - 聚焦消灭 **全部 6 项 P0 + 全部 5 项 P1 + 关键 P2 光影天空升级**。
  - 拆分为 **Track A（Blender 建筑/材质/地标与 Cycles GI 重烘）** 与 **Track B（Babylon.js WebGL 玻璃视差/大气雾化/镜面水池/光影天空升级）** 两条 **100% 零文件冲突轨道**，可立刻并行派工给 `he xhigh`！
  - 合并验证后，直接衔接入库 Stage 3 混合 KTX2 压缩管线。
- **Phase E2（次波校园景观深度精修 · 视 E1 验收后按需启动）**：
  - 消耗 E1 剩余的 `~108k tris` 室外余量，补建：① 教学楼间 **二层红砖天桥**（`v2_P021792`，玻璃栏板+不锈钢圆管扶手）；② 寝室/食堂侧 **圆形灰钢柱深灰平顶雨棚连廊**（`v2_P015915`）；③ 校园绿地 **六角飞檐翘角原木古亭**（`v2_P013183`，不替换鹿苑原有方亭，保护 Module 4 锚点与验收合约）；④ 春樱/秋枫季节彩叶乔木点缀与教学楼外廊 2F–5F 夜晚透亮百叶吊顶实景补强。

### 2.2 Phase E1 双轨零文件冲突契约矩阵

| 维度 | **Track A（Blender 几何/贴图/Cycles GI）** | **Track B（Babylon.js WebGL 材质/着色器/氛围）** | 交叉接口契约（严格只读约定） |
| :--- | :--- | :--- | :--- |
| **独占修改文件** | • `data/buildings.json`（仅 `verticalSign` 字段）<br>• `blender/scripts/generate_textures.py`<br>• `blender/generators/materials.py`<br>• `blender/generators/arch_profiles.py`<br>• `blender/generators/buildings.py`<br>• `blender/generators/teaching_modules.py`<br>• `blender/generators/environment.py`<br>• `blender/generators/backgate_corridor_modules.py`<br>• `blender/generators/pavilion_rostrum_modules.py`<br>• `blender/scripts/bake_lightmaps.py`<br>• `blender/scripts/verify_exports.py`（仅按需微调注释/新实例白名单）<br>• 输出：`assets/textures/*.png`、`blender/scenes/campus_v2.blend`、`assets/models/campus_exterior.glb` | • **新建** `src/systems/windowGlassPlugin.ts`<br>• **新建** `src/systems/aerialHazePlugin.ts`<br>• `src/world/loadCampus.ts`（严禁动 `loadGlbContainer` 以保 Stage 3 零冲突）<br>• `src/systems/atmosphere.ts`<br>• `src/world/daylight.ts`<br>• `src/world/pondWaterPlugin.ts`<br>• `src/engine/createScene.ts`<br>• `src/main.ts`（仅绑定两个新控制器句柄） | **共享材质名契约（严禁改名！）**：<br>• 窗户：`mat_glass_blue`、`mat_curtain_b6`、`mat_glass_rail`<br>• 天际线与远山：`mat_tower_facade`、`mat_tower_facade_cool`、`mat_skyline_curtain_blue`、`mat_skyline_curtain_champagne`、`mat_tower_roof`、`mat_hill_forest`、`mat_mountain_mid`、`mat_mountain_haze`、`mat_outer_ground`<br>• 水池与活动：`WATER_REFLECTING_POND`、`mat_rostrum_led`、`mat_lamp_glow`、`mat_canopy_white` |
| **禁碰边界** | 严禁碰 `src/**`、`assets/models/interiors/**`、`assets/textures/cc0/**` 原件、`raw/**` | 严禁碰 `blender/**`、`assets/**`、`data/**`、`scripts/**` | **交集文件数 = `0`**，支持完全并行开发、各自独立测试、零合并冲突 |

---

## 3. Phase E1 · Track A 详细施工规格（Blender 建筑外立面、真蓝字竖牌、材质与地标精修）

### A1. 官方 1#–8# 建筑楼名全量纠偏 + 无边框 3D 钴蓝立体金属字（消灭 P0-1）

1. **`data/buildings.json` 精确纠偏**（**严禁改动任何 `center`/`size`/`floors`**，仅修正 `verticalSign` 并为 B1/NW/E_HALL 补充）：
   - `B6_SOUTH_MAIN` → `"verticalSign": "lushan_lou"`（**麓山楼** · 1# 办公楼）
   - `B5_TEACHING` → `"verticalSign": "luxue_lou"`（**麓学楼** · 2# 教学楼，纠正旧错牌 `lubian_lou`）
   - `B4_TEACHING` → `"verticalSign": "luwen_lou"`（**麓问楼** · 3# 教学楼，纠正旧错牌 `luxue_lou`）
   - `B3_TEACHING` → `"verticalSign": "lusi_lou"`（**麓思楼** · 4# 教学楼，纠正旧错牌 `luwen_lou`）
   - `B2_TEACHING` → `"verticalSign": "lubian_lou"`（**麓辨楼** · 5# 教学楼，官牌用字“**辨**”，纠正旧错牌 `luxing_lou` 与错别字“辩”）
   - `B1_NORTH_LONG` → `"verticalSign": "luzhi_lou"`（**麓知楼** · 6# 寝室楼）
   - `NW_COMPLEX` → `"verticalSign": "luxing_lou"`（**麓行楼** · 7# 1F食堂/2F体育馆）
   - `E_HALL` → `"verticalSign": "luyi_lou"`（**麓艺楼** · 8# 艺术馆·报告厅）
2. **材质与 3D 立体字几何规格**（对标 `v2_P006618`、`v2_P007548`、`v2_P011351`、`v2_P011614`）：
   - 在 `blender/generators/materials.py` 新增两个**纯色 PBR 材质**（0 新增贴图！同时从 `create_material_library()` 移除旧 `lushan_lou`/`lubian_lou`/`luxue_lou`/`luwen_lou`/`luxing_lou` 贴图加载，**净省 5 张图像**）：
     - `plaque_blue_face` (`mat_plaque_blue_face`)：线性 Base Color 对应 sRGB **`#1C58B8`**（线性 `(0.012, 0.098, 0.485)`），`roughness=0.26`，`metallic=0.35`（日光下呈现鲜明高雅的烤漆金属钴蓝色）；
     - `plaque_blue_side` (`mat_plaque_blue_side`)：线性 Base Color 对应 sRGB **`#0D1D33`**（线性 `(0.004, 0.013, 0.034)`），`roughness=0.45`，`metallic=0.45`（侧边厚实深藏蓝阴影折边，赋予极强立体浮雕感）。
   - 在 `blender/generators/buildings.py` 新增 `_build_3d_vertical_sign(col, obj_name, text, face, anchor_xyz, char_size, mats)`：
     - 字体优先 `STXINGKA.TTF` / `msyhbd.ttc` / `simhei.ttf`（**对标实景 `v2_P011614` 与 `v2_P006618`，实景为厚重楷体/行楷/粗魏碑体，`simkai.ttf` 或 `STKAITI.TTF` 搭配 `extrude=0.045`、`bevel_depth=0.006`、`bevel_resolution=0`、`resolution_u=2` 兼具轮廓辨识度与极低面数**）；
     - 彻底移除旧 `_add_sign_panel()` 的黑金属框与砖红底板，直接将 3 个竖排 3D 汉字贴装在红砖墙外表面（背面嵌入墙面 `8 mm` 防浮空，正面突出墙面 `82 mm`）：
       - **1#–5#（`B6`–`B2`）**：对象名严格保留 **`DECOR_<bid>_SIGN`**（满足 `verify_exports.py` Module 1 契约！），安装于西门框南侧高处红砖面上（facing `-Y`：`x = x0 - pf_d + 0.92`, `y = (pf_y0_s if has_cube else y0 - 0.25)`, `z_top = cz + pf_h - 1.55`，字高 `1.05 m`，行距 `1.22 m`）；**仅南面单侧安装**（符合实景 `v2_P004301`、`v2_P006618`、`v2_P007548`，西窄棱面不重复挂贴纸，清爽干净！）；
       - **6# 麓知楼（`B1_NORTH_LONG`）**：对象名 `DECOR_B1_NORTH_LONG_SIGN`，安装于南立面西端高层实心砖墙（`x = x0 + 1.45, y = y0, z_top = cz + total_h - 1.4`，facing `-Y`，字高 `0.95 m`）；
       - **7# 麓行楼（`NW_COMPLEX`）**：对象名 `DECOR_NW_COMPLEX_SIGN`，精确对标 `v2_P011351` 与 `v2_P003287`，安装于**东山墙南端顶部三角斜檐下方的红砖墙上**（`x = x1, y = y0 + 2.4, z_top = cz + 8.15`，facing `+X`，字高 `0.92 m`），从沁园池畔与篮球场望去一眼锁定“麓行楼”！
       - **8# 麓艺楼（`E_HALL`）**：对象名 `DECOR_E_HALL_SIGN`，精确对标 `v2_P011614`，安装于**西立面南端上沿红砖墙**（`x = x0, y = y0 + 3.0, z_top = cz + h - 1.15`，facing `-X`，字高 `0.95 m`），正对东连廊与艺术长廊！
     - **面数预算**：每字 `~550–750 tris`，8 栋 × 3 字总计 **`~14,000 tris`**；**贴图净减 5 张**。

### A2. 现代细条陶土面砖 + 明朗浅灰花岗岩拼花广场 + 屋顶去绿改防水平屋面（消灭 P0-2、P0-6、P1-1）

1. **现代细长条陶土劈开砖贴图（`brick_lushan_warm` / `brick_lushan_dark`）**：
   - 在 `blender/scripts/generate_textures.py` 新增 `make_modern_split_brick_texture()`，生成 `1024×1024`（`2^n`）无接缝现代细条陶土面砖纹理（`rows=32, cols=8`，每块贴图代表现实中 **`2.0 m × 2.0 m`**，对应真实单砖 `245 × 60 mm` 细长条比例！）：
     - `brick_lushan_warm.png` + `brick_lushan_warm_n.png`（`512×512` 切线法线，供 KTX2 Tier 1 UASTC 压缩）：主色 sRGB **`#B64D34`**（RGB `182, 77, 52`），同色细暖灰缝 **`#944838`**（缝宽仅 2–3 px，绝不用黑粗缝！），砖间色差控制在温柔的 `±7` 级内，加微弱竖向劈开砖拉丝肌理与轻微雨水垂向渐变；
     - `brick_lushan_dark.png` + `brick_lushan_dark_n.png`（`512×512`）：用于 8# 麓艺楼与过梁点缀，主色 sRGB **`#8F3B29`**（RGB `143, 59, 41`），细暖缝 `#753427`。
   - 在 `blender/generators/materials.py` 中，将 `"brick_warm"` 与 `"brick_dark"` 改用 `make_textured_mat(..., roughness=0.78, normal_strength=0.42)`（保留原材质名 `mat_brick_warm` / `mat_brick_dark`！）；在 `blender/generators/arch_profiles.py` 将 `BRICK_TILE` 从 `4.2` 调整为 **`2.2`**（同步在 `buildings.py`、`backgate_corridor_modules.py` 的砖柱/砖墙保持 `tile=2.2`），让 50 cm 宽的东连廊砖柱上清晰呈现 **2 整块精细小条砖 × 64 层砖缝**，彻底告别 52 cm 欧式大粗砖！
   - **图像数净变化**：替代原 CC0 `brick_warm_{diff,nor,rough}` + `brick_dark_{diff,nor,rough}` 共 6 张图 → 新 4 张图，**净省 2 张图像 & 省 10 MiB 原始 VRAM**！
2. **明朗浅灰/米白条纹拼花花岗岩广场（`paving_courtyard`）**：
   - 升级 `generate_textures.py:make_paving_texture("paving_courtyard.png", "paving_courtyard_n.png")` 为 `1024×1024`（法线 `512×512`）：对标 `v2_P022479`、`v2_P004301`、`v2_P018498`，改为明亮干爽的**双色浅花岗岩错缝条带拼花**——浅银灰 **`#C9CDD0`**（RGB `201, 205, 208`）与清雅米白 **`#DBDCD8`**（RGB `219, 220, 216`）每隔 3 列交替成条纹韵律，细灰缝 **`#9EA3A8`**（2 px 细缝，消灭宽黑网格感！），`roughness=0.66`，`normal_strength=0.35`。
   - 在 `materials.py` 将 `"paving_courtyard"` 切换为上述清爽花岗岩贴图（替代过暗的 CC0 `paving_courtyard_{diff,nor,rough}`，再**净省 1 张图像**！），瞬间把第一帧、主校门广场、林荫大道、东连廊地面全部点亮！
3. **教学楼屋顶去荧光绿草坪改浅灰防水平屋面（消灭 P1-1）**：
   - 修改 `blender/generators/buildings.py` 中 `build_teaching_building()`（L616-625）与 `_add_rooftop_details()`：
     - **彻底删除**屋顶上的 `mats["lawn"]` 铺面与方块 `mats["shrub"]`/`mats["foliage_b"]` 假灌木；
     - 改为浅暖灰防水混凝土平屋面 `mats["roof_slab"]`（辅以浅灰分隔伸缩缝条带 `mats["stone_light"]` 与有序排列的 `AC_LOUVER_UNIT`）；女儿墙内侧加细金属避雷压顶条。
     - **面数变化**：**净减 `~4,000 tris`**，鸟瞰 `v2_aerial_overview.png` 屋面瞬间回归现代建筑实景！

### A3. 校园南/北/西三面围墙去死黑板改 45° 通透斜格栅（消灭 P0-5）

- 在 `blender/generators/environment.py` 重构 `add_fence_run()`（L626-674）：
  - 新建 1 个 6.0 m 标准跨共享 Master `ARCH_FENCE_BAY_DIAG`（经 `EXT_mesh_gpu_instancing` 实例化为 `INST_ARCH_FENCE_BAY_DARK`（南/西围墙深炭灰铁艺 `mat_metal_dark`）与 `INST_ARCH_FENCE_BAY_LIGHT`（北后门及东围墙浅银白/亮灰 `mat_metal_white`，对标 `v2_P005516`））：
    - 底座保持 `0.84 m` 高细红砖矮墙 + `0.06 m` 厚浅石材压顶条（`mat_stone_light`）；
    - 上部 `0.90..2.12 m` 由上下横梁 + 左右竖框 + **14 根 45° 斜向镂空扁铁条**组成（对标 `v2_P022479`、`v2_P020498`、`v2_P005516`），单跨约 `96 tris`，全校约 85 跨共 **`~8,200 tris`**；
    - 砖柱顶部统一加 `0.56×0.56×0.08 m` 斜坡浅石材柱帽（`mat_stone_light`）；
    - 碰撞由不可见的薄盒 `COLLIDE_PROXY_FENCE_UPPER` 接管（`isVisible=false`、不投影），防止玩家穿栅栏越界。

### A4. 麓山楼（1#）挑高大厅内景与幕墙精修 + 教学楼西门框横槽窗（协同解决 P0-3、P1-2）

1. **麓山楼一层挑高大厅内景升级（`blender/generators/teaching_modules.py:_make_b6_lobby_interior`）**：
   - 对标 `v2_P014968_double_height_lobby_led.jpg`（全部在现有玻璃幕墙内，严守 `COLLIDE_PROXY_B6_SOUTH_MAIN_LOBBY` 零碰撞改动）：
     - 在大厅东内墙（`x = 10.22`）上方 `z = 2.65..4.65 m` 增设标志性**黑框高挂宽幅大厅 LED 屏**（贴图 `school_sign_lobby.png`，`512×256`、`2^n`，自动命中 `TIER3_TEXT_LINE_RE` 中的 `school_sign`，画面绘以校徽 + “麓山梅溪湖实验中学 · 学会生存 学会关心”深蓝渐变高质感海报，`emission_strength=0.65`）；
     - 东内墙下方设**暖胡桃木色接待背景墙 + 白色前台服务台 + 蓝白校徽浮雕**；
     - 地面改用**深浅灰条纹拼花抛光大理石**（消除单调惨白感），并在大厅内柱旁放 2 盆已有 CC0 `potted_plant_01` 绿植，透过一层清透玻璃一眼望见高端气派的现代办公大厅！
2. **麓山楼上层幕墙贴图升级（`generate_textures.py:make_curtain_wall_b6_texture`）**：
   - 对标 `v2_P022479_main_gate_sign_wall_clear_day.jpg`：将 `curtain_b6.png` (`512×512`) 从浓重宝蓝底改为**清透蓝绿 Low-E 幕墙底色**（上部透出清晰明亮的白色教室天花板格栅与整齐发光灯管、中部可见微弱室内窗框横杆、下部深蓝灰楼板遮挡带），配合 Track B 的 `CampusWindowGlassPlugin` 物理菲涅尔反射，还原实景晶莹剔透的标志性玻璃方盒！
3. **教学楼（2#–5#）西门框横条窗 + 2F–5F 外廊洁白百叶吊顶强化（`buildings.py` & `teaching_modules.py`）**：
   - 在 `buildings.py` 中，为 2#–5# 教学楼西门框南侧红砖面（`PORTAL_SLIT`）优化为实景 `v2_P004301`、`v2_P006618` 标志性的**不对称长短错落横长条窄窗带**（每层 1 长 `3.2 m × 0.56 m` 或 1 长 + 1 短横槽窗，深凹黑框）；
   - 强化 2F–5F 外廊顶棚洁白格栅明度与夜晚发光感（使外廊 `mat_int_led_panel` 在黄昏能照亮外廊白吊顶，呼应 `v2_P015429`）。

### A5. 东连廊密排红棕铝方通格栅 + 中轴林荫宣传栏长廊 + 单车棚/沁园/北后门/旗台/鹿苑精修（消灭 P0-6、P1-2~P1-5）

1. **东连廊密排红棕烤漆铝方通顶棚 + 纵贯线性 LED（`backgate_corridor_modules.py`）**：
   - 对标 `v2_P020224_east_brick_corridor_red_grille.jpg`：新增纯色烤漆材质 `pergola_red_grille`（sRGB **`#6E2C1E`**，`roughness=0.34`，`metallic=0.38`），将 `INST_ARCH_PERGOLA_RAFTER` 截面精修为利落铝方通（`50 × 120 mm`）并将间距从 `0.50 m` 加密至 **`0.30 m`**（约 200 根实例化，仅展开 `+7,000 tris`）；在走廊中轴顶面每段嵌入细长白色线性 LED 灯带（`mat_int_led_panel`），砖柱因 A2 细砖升级后瞬间呈现照片级红砖长廊纵深！
2. **第一帧右下角去噪 + 中轴林荫大道 4 联排蓝红带顶宣传栏长廊（`environment.py`）**：
   - 对标 `v2_P018498_boulevard_boards_walkway.jpg`：
     - 将挡在第一帧右下角半截的旧宣传栏 `(21.0, -75.8)` 移至广场东南侧绿地边缘 `(26.2, -74.2)`，还玩家第一帧干爽开阔的麓山楼大厅入口与前景；
     - 新建共享 Master `ARCH_BOULEVARD_BOARD`（深海蓝立柱 `#173B78` + 斜坡弧顶蓝雨棚 + 暖橙红内框 `#C84C28` + 升级版高精图文 `notice_board.png` `1024×512`，单座 `~280 tris`），沿中轴林荫大道东侧（`X = 10.6, Y = -42, -32, -22, -12`，facing `+X`）实例化 4 联排（仅 `+1,120 tris`），并配套升级广场树池为**低平倒角浅花岗岩树箅边框（高出地面仅 `5 cm`，内填深灰砾石/碎树皮而非突兀绿草方块）**！
3. **沁园（晨池）叠石假山重构 + 3D 红字“沁园”景石（`environment.py`）**：
   - 对标 `v2_P003287_qinyuan_rockery_pond_a.jpg`：
     - 用多块不同尺寸的 `rock_moss_set_01`（`danxia_ochre`）错落阶梯叠建假山主峰，替换原来光滑球状假山；
     - 删除 3 根乳白塑料冰柱状 `add_icosphere` 瀑布，改用贴合山石阶梯的**薄曲面低透明度半透水流片**（`alpha=0.28`，低自发光 `0.08`）+ 落水处极细白浪圈；
     - 在池南西侧草坡 `(0.6, 39.2, 0.0)` 增设自然黄褐立石 + 3D 雕刻深红书法字 **“沁园”**（`DECOR_QINYUAN_SIGN`，facing 南/西南，sRGB `#B81D18`，仅 `~1,800 tris`）；
     - 扁平三角形锦鲤升级为 3 节光滑流线梭形小锦鲤（红白/金橙配色，仅 `+360 tris`）。
4. **北后门露底绿地修复 + 机头 LED 精致化（`environment.py` & `backgate_corridor_modules.py`）**：
   - 在 `environment.py` 补齐北后门外侧 `X = -32..116, Y = 92.0..96.0, z_top = 0.042` 连续浅灰花岗岩人行道及路缘石，彻底消灭 `v2_s2m3_web_north_gate.png` 左侧难看的淡绿露底色块；
   - 在 `backgate_corridor_modules.py` 将伸缩门机头大荧光红块收窄为暗灰边框内嵌的细长条 LED（高 `0.08 m`、低饱和暗红发光），并在岗亭西侧人行道补置 2 只红白警示锥与 1 棵行道树。
5. **单车棚地面白色停车位标线 + 旗台深红花岗岩铭牌 + 鹿苑雕塑去塑料感（`environment.py` & `pavilion_rostrum_modules.py`）**：
   - 单车棚（`_add_bike_shed`）：底垫改为深灰细沥青 `mats["asphalt"]` + 整齐的白色网格车位标线（`mats["road_line"]`，间距 `1.05 m`），棚顶加不锈钢驳接爪小件，配合 A3 镂空斜栅栏围墙，直接还原 `v2_P020498`；
   - 旗台（`build_flagpole_plaza`）：三级台阶改深红抛光花岗岩 `mats["crimson_pedestal"]`，正中阶梯嵌入倾斜 `35°` 校徽校名铭牌（贴图 `school_sign_flagpole.png` `512×128`，自动命中 `school_sign`！，绘有蓝白校徽 + 金字“麓山梅溪湖实验中学”），直接还原 `v2_P011149`；
   - 鹿苑 4 鹿与亭檐（`ensure_module4_materials`）：将 `mat_deer_tangerine` 从刺眼荧光橙 `(0.76, 0.12, 0.012), roughness=0.30` 校准为**温润哑光暖陶橙 `(0.48, 0.115, 0.025), roughness=0.58`**，将 `mat_pavilion_cedar` 提亮微暖 `(0.11, 0.055, 0.036)` 避免亭顶发死黑；将 `mat_canopy_white`（主席台张拉膜）提亮为洁净暖白 `(0.96, 0.95, 0.91)` + 微弱透光自发光 `(0.96, 0.95, 0.92), strength=0.06` 还原实景阳光透膜轻盈感。

### A6. 22 栋天际线高楼外推降噪 + 三环山脊外推（协同解决 P0-4）

- 在 `blender/generators/environment.py`：
  - 将 22 栋天际线高楼半径由 `R = 146..196 m` 整体舒展外推至 **`R = 195..250 m`**，并**移除/外推东侧鹿苑紧贴的巨型深蓝写字楼**（`(148, 26)`、`(174, 56)`、`(164, -64)` 全部外推至 `X >= 215 m` 并改为浅暖米灰住宅），同时将过高过密的 128 m 摩天楼适当收敛至 `68..108 m`；
  - 将三环连续山脊外推至 Ring 1 `262..320 m`、Ring 2 `315..390 m`、Ring 3 `380..465 m`，避免高楼插进山体；
  - 在 `generate_textures.py` 降低 `tower_facade.png`、`tower_facade_cool.png`、`skyline_curtain_blue.png` 的对比度与饱和度（改为柔和的长沙梅溪湖浅米白 `#D6CEBF` / 淡青灰 `#C4CCD4` / 低饱和灰蓝玻璃 `#587088`），与 Track B 的 `SkylineAerialHazePlugin` 形成天作之合！

### A7. Track A 预算汇总、Cycles GI 重烘与验证命令

- **展开三角面预算**：`889,804 (基线) + 52,000 (E1 净增) ≈ 941,800 tris`（**余量 `108,200 tris`** `< 1,050,000` 上限）。
- **图像数预算**：`162 (基线非光图) - 5 (旧楼牌) - 3 (细砖/铺装精简) + 2 (大厅LED/旗台铭牌) = 156` 张（`<= 162` 零超标，且 100% 4px 对齐 + 文字图全命中 `TIER3_TEXT_LINE_RE`）。
- **GLB 体积预算**：`assets/models/campus_exterior.glb ≈ 20.4 MiB <= 25 MiB`；`dist/models/campus_exterior.glb`（Draco-16）`≈ 8.1 MiB <= 12.0 MiB`；7 室 SHA-256 **0 变动**。
- **Cycles RGB GI 重烘**：确保 `bake_lightmaps.py` 的 `SAMPLE_ARCH_NAMES` 继续覆盖全部建筑壳体（无需增加额外 lightmap 张数），按标准 5 步管线执行：
```powershell
python blender/scripts/generate_textures.py
D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render --only-exterior
D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/bake_lightmaps.py
node scripts/pack_lightmaps.mjs
python blender/scripts/verify_exports.py --json .cache/campus/export_audit.json
```

---

## 4. Phase E1 · Track B 详细施工规格（Babylon.js WebGL 外景渲染质感与氛围跃升）

> **设计哲学**：Track B 全程 **0 新增贴图、0 新增三角面、0 额外渲染 Pass、100% 兼容 `mat.freeze()` 与 WebGL2 60 FPS 稳帧**！所有着色彩蛋均封装为标准 Babylon `MaterialPluginBase`（严格复用 `FoliageCanopyPlugin` / `PondWaterPlugin` 已验证的冻结安全模式：永久 Define、省略 `size/type` 的 `getUniforms()`、`registerForExtraEvents = true` 在 `_enable(true)` 之前、`hardBindForSubMesh -> subMesh.effect`）。

### B1. `CampusWindowGlassPlugin`：室外建筑窗户拟真物理反射 + 室内视差纵深 + 三时段动态灯火（消灭 P0-3 核心痛点）

- **新建文件**：`src/systems/windowGlassPlugin.ts`（priority `192`，位于 `CampusIrradiance 180` 之后、`FoliageCanopy 195` 之前）。
- **目标材质**：仅作用于室外容器的 `mat_glass_blue`（教学楼/寝室楼/体育馆/报告厅所有教室窗）与 `mat_curtain_b6`（麓山楼 2F–4F 玻璃幕墙）；**严禁作用于 `mat_glass_rail`（半透明栏板/大厅透视玻璃）或任何室内材质**。
- **前置 PBR 校正（`src/world/loadCampus.ts:applyV2MaterialRules`）**：
  - 将 `mat_glass_blue` 与 `mat_curtain_b6` 的 `metallic` 从错误高值 `0.55 / 0.50` 降至物理真实玻璃电介质值 **`0.08`**（立即彻底消除假宝蓝金属塑料感！），`roughness = 0.055`，`environmentIntensity = 1.35`，保留 `clearCoat.isEnabled = true`（`intensity = 0.85, roughness = 0.03`）。
  - 将 `mat_glass_rail`（麓山楼一层大厅透明玻璃与错层阳台栏板）设为清透低铁玻璃：`albedoColor = #C8DCE8`，`alpha = 0.16`（原 `0.24` 略发灰白雾），`roughness = 0.04`，`metallic = 0.05`，`environmentIntensity = 1.25`，让玩家在第一帧能清晰看见麓山楼大厅内景（LED 大屏与木质前台），同时在斜视角捕捉到清脆天光反光！
- **核心着色器逻辑（`CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION`）**：
  1. **世界空间教室单元哈希（Room Cell Hash）**：
     - 根据 `vPositionW` 按教学楼标准开间与层高切分单元：`vec3 roomId = floor(vec3(vPositionW.x / 3.6, vPositionW.y / 3.75, vPositionW.z / 3.6))`，生成确定性伪随机 `roomSeed = hash(roomId)`，使相邻两扇窗呈现不同室内明暗、百叶帘高低与灯光状态，彻底终结“千窗一面贴图重复感”！
  2. **轻量视差假室内深度（Analytical Parallax Interior）**：
     - 利用视角向量 `V = normalize(viewDirectionW)` 与表面法线 `N = normalize(normalW)` 计算室内虚拟切面 UV 偏移，模拟纵深 `2.4 m` 处的室内天花板、暖灰墙面与两道发光日光灯管条带，视角移动时产生真实的轻微透视错动！
  3. **物理电介质 Schlick 菲涅尔（IOR = 1.52 → `F0 = 0.04`）**：
     - `float fresnel = clamp(0.04 + 0.96 * pow(1.0 - max(dot(N, V), 0.0), 4.2), 0.04, 0.95);`
     - 正面看窗（`N·V` 大）→ 深邃通透的冷蓝灰玻璃底色 + 隐约透出室内天花板/日光灯/窗帘层次；
     - 斜视角看窗（`N·V` 小）→ 清晰反射真实天空 HDRI 蓝天白云与夕阳晚霞金辉！
  4. **三时段动态灯火联动（经 `AtmosphereController` 平滑插值）**：
     - **`morning`（上午）**：`litThreshold = 0.82`（约 18% 教室开启清凉白日光灯 `5600K`, `#EDF4FF`，强度 `0.22`），主打清透天光反射与冷暖深度对比；
     - **`sunset`（夕阳）**：`litThreshold = 0.58`（约 42% 教室亮起暖白灯 `4200K`, `#FFE2B0`，强度 `0.62`），斜视角玻璃叠加灿烂熔金夕阳反射；
     - **`dusk`（黄昏）**：`litThreshold = 0.30`（约 70% 教室亮起晚自习温暖灯火，3600K 暖橙 `#FFBE70` 与 4800K 暖白 `#FFE7C2` 按 `roomSeed` 随机错落，强度 `1.15`），全校教学楼群瞬间化作极具电影感与校园回忆杀的璀璨自习灯海！
  - 注：将 `mat_glass_blue` 和 `mat_curtain_b6` 保留冻结安全（通过 `hardBindForSubMesh` 更新 `uWinMoodParams`、`uWinWarmColor`、`uWinCoolColor`、`uWinSkyTint`），且将 `mat_glass_blue` / `mat_curtain_b6` 的旧 `AtmosphereController.applyGlows` 僵硬整片发光降为 `0.0`，改由 `CampusWindowGlassPlugin` 全权接管逐窗智能灯火！

### B2. `SkylineAerialHazePlugin`：校外天际线高楼与远山大气透视融合（消灭 P0-4 核心痛点）

- **新建文件**：`src/systems/aerialHazePlugin.ts`（priority `196`）。
- **为什么不直接把全局 `scene.fogStart` 拉近到 `100 m`？**
  - 如果把全局线性雾拉近，站在主校门看北侧教学楼/操场主席台（约 110–150 m）会整体发灰蒙蒙、损失校园通透度！
  - 因此最优雅的方案是**分层大气透视**：保持校内 `0..135 m` 绝对锐利通透，仅对校外背景材质（`mat_tower_facade`、`mat_tower_facade_cool`、`mat_skyline_curtain_blue`、`mat_skyline_curtain_champagne`、`mat_tower_roof`、`mat_hill_forest`、`mat_mountain_mid`、`mat_mountain_haze`、`mat_outer_ground`）挂载 `SkylineAerialHazePlugin`！
- **核心着色器逻辑（`CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION`）**：
  - 计算像素到校园中心的水平径向距离 `rCampus = length(vPositionW.xz)`（Babylon 坐标系下校园核心在 `|x| < 115, |z| < 95`）与到相机的距离 `dCam = length(vPositionW - vEyePosition.xyz)`；
  - 结合**距离瑞利散射雾** `distHaze = smoothstep(130.0, 340.0, max(rCampus, dCam * 0.78))` 与 **低空薄地雾** `heightHaze = exp(-max(vPositionW.y, 0.0) * 0.032) * smoothstep(120.0, 210.0, rCampus)`；
  - 在 `morning` 下将远景高楼与远山柔和融进淡天青薄霭 **`#C6DDF0`**（高楼主体保留 `55%–70%` 淡雅轮廓，远山融合 `75%–90%` 成连绵青黛水墨山影），在 `sunset` 下融进暖金玫瑰霞雾 **`#E4B494`**（还原 `v2_P012105` 绝美金色薄雾高楼剪影！），在 `dusk` 下融进深邃蓝调暮色 **`#2A3956`**（同时保留高楼窗户点点暖灯穿透薄雾！）。
  - 同时对 `mat_outer_ground` 在 `rCampus > 125 m` 平滑压暗融雾，彻底消灭鸟瞰视野边缘生硬的塑料灰绿平地断层！

### B3. 镜面玄武岩校门水池 × 清澈浅绿沁园双池分化（消灭 P0-6、P1-3 水体痛点）

- **修改文件**：`src/world/pondWaterPlugin.ts`、`src/systems/atmosphere.ts`、`src/world/loadCampus.ts`。
- **精确数值升级**：
  - `PondWaterPlugin` 已在着色器中用 `vPositionW.z > 0.0` 区分南校门镜面水池（Babylon `z ≈ +64`）与北沁园晨池（Babylon `z ≈ -45.5`）！充分利用这一原生区分：
    - **南校门镜面水池（对标 `v2_P004301`、`v2_P010482`）**：
      - `morning` 水体基色从泳池亮蓝改为高端深墨玄武岩静水：**`shallowColor = (0.018, 0.034, 0.042)`、`deepColor = (0.008, 0.014, 0.020)`**；
      - `rippleDistort` 从 `0.016` 收敛至 **`0.0075`**，`normalMap.level` 从 `0.48` 收敛至 **`0.24`**，让水面对教学楼群、校训石与蓝天形成如高端建筑镜面水池般清晰的倒影（`reflMix = clamp(pondFresnel * 1.55 + 0.30, 0.30, 0.96)`）；
      - 保留微微晃动的丝绸细纹与池沿深沉接触 AO（`rimAO: 0.62 -> 1.0`）。
    - **北沁园（晨池，对标 `v2_P003287`）**：
      - 赋予自然清澈的**浅翡翠褐池水色偏**（`shallowColor = (0.045, 0.072, 0.042)`、`deepColor = (0.022, 0.040, 0.028)`），`rippleDistort = 0.012`，自然倒映丹霞叠石与麓行楼红砖！
  - `src/world/daylight.ts`：`MirrorTexture` 分辨率在独显 `high` 画质下可由 `512` 提升至 **`768`**（仅增 `~1.3 MiB` 渲染目标，集显/low 保持 `512`，维持 60 FPS），第一帧池面倒影锐度肉眼飞跃！

### B4. 建筑摄影级 3D LUT + 长沙晚霞双层云天空 + 三时段光照精修（消灭 P2-1）

1. **`src/engine/createScene.ts`（`SKY_FRAGMENT` 天空与云层升级）**：
   - 在现有 4-octave 蓬松积云基础上，叠加一层轻量的**高空拉伸卷云/晚霞带（Cirrus / Altocumulus Streaks）**（仅 +3 次 `valueNoise`，几乎零 GPU 开销）：
     - 上午呈通透晴空淡白丝云；
     - 夕阳下（`uSunGlow > 1.0`）呈现 `v2_P003536` 与 `v2_P012105` 中极具长沙特色的**紫粉云底（`#7A5672`）+ 熔金橘红云冠（`#FFA858`）火烧云层**！
   - 微调后处理：`defaultPipeline.bloomThreshold = 0.94`、`bloomWeight = 0.14`（防白墙/大厅泛白溢光），`sharpen.edgeAmount = 0.14`（保细砖纹理不过度锐化起噪点）。
2. **`src/world/daylight.ts`（33³ 建筑摄影级“通透日光”LUT 精调）**：
   - **收敛荧光菜绿（关键！）**：当前第 4 步 `greenDom` 把绿色额外抬高 `+0.06` 导致草坪与树冠像荧光绿玩具！将其修正为**微暖橄榄自然绿校正**（略压过冲的纯绿饱和度 `g -= greenDom * 0.035 * midMask`，微补一丝阳光暖黄 `r += greenDom * 0.022 * midMask`），让香樟树冠与草坪呈现真实南方常绿乔木的沉稳青翠；
   - **提纯陶土红砖与清透阴影分离**：适度柔化 S-curve 避免砖墙暗部发焦（`0.22 -> 0.18`），保留冷青阴影（`shadowWeight` 偏清透浅蓝）与温润暖白高光。
3. **`src/systems/atmosphere.ts`（三时段光照反差微调）**：
   - **`morning`（上午）**：`sunIntensity: 3.05 -> 3.18`、`sunDiffuse: (1.0, 0.965, 0.90)`、`hemiIntensity: 0.56 -> 0.52`、`shadowDarkness: 0.08 -> 0.14`（拉开阳光面与阴影面的建筑体块立体感，不再发灰发平！）、`exposure: 1.04 -> 1.02`、`contrast: 1.08 -> 1.07`；
   - **`sunset`（夕阳）**：强化金色低角度斜射阳光 `sunIntensity: 2.85 -> 3.05`、`sunDiffuse: (1.0, 0.64, 0.36)`、`fogColor: (0.89, 0.71, 0.58)`，并驱动 `windowGlass` 与 `aerialHaze` 进入晚霞模式；
   - **`dusk`（黄昏）**：微抬深蓝暮色清澈度 `hemiDiffuse: (0.30, 0.42, 0.78)`、`exposure: 1.12 -> 1.14`，驱动 `windowGlass` 点亮 70% 教室温暖自习灯海，同时保持 `mat_lamp_glow` / `mat_stair_ceiling_glow` 温暖柔和！

### B5. Track B 性能与兼容断言

- **新增显存**：`0 MiB`（纯解析着色器，无任何新增纹理；独显高画质 `MirrorTexture 768` 仅约 `+1.3 MiB` RTT）。
- **新增三角面**：`0 tris`。
- **编译与冻结安全**：所有新插件严格在 `mat.freeze()` **之前**挂载；`npm run typecheck`、`npm run build`、`npm run verify:dist` 全 0 错误；`tests/bench_pond.py` 4 机位维持 **60 FPS**；`window.__campusDebug` 所有既有接口签名 100% 兼容。

---

## 5. GPU 视觉验收矩阵（10 个必拍对比机位 & 美学 PASS 标准）

在 Track A + Track B 合龙并完成 `npm run build` 后，在真实桌面 GPU（`--use-angle=d3d11`、`1280×720`、`quality=high`）下执行新旧同机位抓拍，对照实景照片逐项审片：

| # | 验收机位命名 | 时段 | 精确相机机位（Blender `pos -> target`） | 对标实景照片 | 核心美学 PASS 判定标准（缺一即打回） |
| :-: | :--- | :---: | :--- | :--- | :--- |
| **1** | `v3_e1_01_spawn_first_frame.png` | `morning` | `[13.5, -83.0, 1.68] -> [5.5, -44.0, 4.5]` *(严格匹配玩家出生第一帧)* | `v2_P004301`、`v2_P022479` | ① 脚下为明亮清爽浅灰/米白拼花花岗岩，非死灰水泥网格；② 右下角无半截简陋宣传栏遮挡；③ 左侧水池呈深墨玄武岩镜面清晰倒映蓝天红砖，非亮蓝泳池；④ 右侧麓山楼一层清透可见高挂大厅 LED 屏与木墙；⑤ 远处高楼柔和雾化退后，绝不贴脸抢镜 |
| **2** | `v3_e1_02_main_gate_lushan.png` | `morning` | `[10.0, -108.0, 1.9] -> [18.5, -72.0, 6.2]` | `v2_P022479`、`v2_P016269` | ① 麓山楼细密现代陶土红砖温润无黑粗缝；② 白框内蓝绿 Low-E 幕墙清透有室内纵深与菲涅尔天光反射；③ 麓山楼西侧顶部立体 3D 钴蓝“麓山楼”无边框锐利清晰；④ 校门右侧围墙通透斜栅栏无黑板 |
| **3** | `v3_e1_03_teaching_plaques_windows.png` | `morning` | `[8.0, -48.0, 5.8] -> [32.0, -18.0, 11.5]` | `v2_P004301`、`v2_P006618`、`v2_P007548` | ① B5→B4→B3→B2 依次精确显示 **麓学楼 / 麓问楼 / 麓思楼 / 麓辨楼** 3D 钴蓝立体字（无红底黑框、无错名错别字）；② 西门框南红砖面可见不对称横槽窄窗；③ 教室窗户呈现物理反射+深邃玻璃感，相邻窗明暗各异无塑料片感 |
| **4** | `v3_e1_04_b6_lobby_closeup.png` | `morning` | `[14.8, -76.5, 2.2] -> [26.8, -66.8, 3.6]` | `v2_P014968`、`v2_P022479` | ① 透过低铁清透玻璃清晰看见麓山楼挑高大厅内高挂 LED 大屏、暖木校徽前台与条纹抛光石地砖；② 大厅外无穿模或泛白死亮；③ 上层竖向凹槽白墙与蓝幕墙材质过渡高级 |
| **5** | `v3_e1_05_aerial_roofs_skyline.png` | `morning` | `[-115.0, -135.0, 92.0] -> [8.0, -2.0, 4.0]` | `v2_P010482`、`v2_P022468` | ① 1#–5# 教学楼屋顶彻底告别荧光绿草坪，呈真实浅灰防水分格平屋面；② 全校红砖色彩统一温润；③ 周围天际线高楼退距舒展、呈淡雅浅米灰且自然融入青蓝空气透视，与远山连成柔和层次，无塑料绿露底 |
| **6** | `v3_e1_06_north_gate_fence.png` | `morning` | `[3.0, 99.0, 2.05] -> [8.5, 91.0, 1.6]` | `v2_P005516`、`v2_P007109` | ① 岗亭两侧与北围墙彻底消灭死黑板，呈通透浅灰 45° 斜格栅围栏；② 外侧为连续花岗岩人行道，无淡绿露底色块；③ 伸缩门机头 LED 精致克制，岗亭细红砖质感真实 |
| **7** | `v3_e1_07_east_corridor_boulevard.png` | `morning` | `[74.6, -51.5, 1.85] -> [74.6, -15.0, 2.6]` *(加拍中轴 `[14.2, -46.0, 1.7] -> [11.5, -18.0, 1.9]`)* | `v2_P020224`、`v2_P018498` | ① 东连廊砖柱呈精细小条砖（非 1.5 块粗大砖），顶棚为密排暖红棕烤漆铝方通+嵌入式白光灯带，纵深韵律极强；② 中轴林荫大道一侧成排 4 联蓝红弧顶宣传栏整齐精致，树池低平自然 |
| **8** | `v3_e1_08_qinyuan_bikeshed_flagpole.png` | `morning` | 沁园 `[0.5, 35.8, 1.85] -> [5.8, 47.2, 1.35]` *(辅检单车棚/旗台/鹿苑)* | `v2_P003287`、`v2_P020498`、`v2_P011149` | ① 沁园丹霞叠石自然错落、水流薄透无乳白塑料柱、岸边“沁园”红字景石清晰、远处 7# 东墙可见 3D 蓝字“麓行楼”；② 单车棚深灰地面带白停车位线+通透斜栅栏；③ 旗台深红花岗岩铭牌清晰；④ 鹿苑 4 鹿温润哑光陶橙、东侧无压迫蓝方块楼 |
| **9** | `v3_e1_09_sunset_glow_clouds.png` | `sunset` | `[-28.0, -52.0, 4.8] -> [36.0, -18.0, 10.5]` | `v2_P003536`、`v2_P012105` | ① 天空呈现紫粉+熔金拉丝晚霞火烧云；② 教学楼红砖沐浴暖金夕阳余晖，窗户掠射金红霞光且约 40% 教室亮起暖白灯；③ 远景天际线融在淡金晚霞雾霭中 |
| **10** | `v3_e1_10_dusk_study_lights.png` | `dusk` | `[8.5, -62.0, 3.2] -> [34.0, -16.0, 9.5]` | `v2_P015429`、`v2_P012108` | ① 教学楼群 65–70% 教室亮起温暖错落的自习灯火（非死蓝一片或均匀涂色）；② 镜面水池倒映点点暖灯与深蓝夜空；③ 东连廊与校门地灯、外廊白吊顶灯光温暖层次丰富 |

### 强制工程验收门禁（合并前必须全绿）
1. `python blender/scripts/verify_exports.py --json .cache/campus/export_audit.json` → **PASS**（室外展开三角面 `<= 1,050,000`、非光图 `<= 162`、raw GLB `<= 25 MiB`、**7 室 SHA-256 100% 锁定未变**）；
2. `npm run typecheck && npm run build && npm run verify:dist` → **0 错误**（`dist/models/campus_exterior.glb <= 12.0 MiB`）；
3. `python -u tests/verify_rgb_lightmaps.py` → **PASS**；
4. `python -u tests/verify_v2.py --gpu` → **PASS**（正常路径 `0 console errors`、`0 pageErrors`、`0 外域请求`）；
5. `python -u tests/bench_pond.py` → 4 机位维持 **60 FPS** 稳帧无性能回退；
6. 所有 10 张验收截图均须经人工/主控视觉审片与实景照片并排核对，**逐项满足上表美学 PASS 判定标准**方可宣布 Phase E1 完成！
