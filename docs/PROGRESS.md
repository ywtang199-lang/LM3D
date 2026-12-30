# 项目进度（PROGRESS.md）

## 2026-12-31 · V4.5 西侧八间教室碰撞自检

试玩包入口 index-BPQ8xj7G.js，基线 528bd91，使用现有本地候选，未重构正式包。启动 python -B scripts/preview_v42.py --v45 后运行 python -B tests/verify_west_contacts.py 和同命令附加 --corners。Chromium 149 / RTX 5060 Laptop 第一人称实测 2–5 号楼一、二层。每项仅起点定位，W 前进后 S 后退。黑板、外墙、穿门各 8 项及二层玻璃栏杆 4 项[通过](../screenshots/motion/west-contacts.json)，教室西北角斜向进退 8 项[通过](../screenshots/motion/west-corners.json)。控制台无错误。未复现卡死，未改控制器。尚需连续跨区、第三人称和跳跃落地组合排查。

## 2026-12-31 · 3 号楼黑板近景与讲台过道

[试玩](http://127.0.0.1:4245/west3.html) · [旧版](../screenshots/board/before.json) · [复测](../screenshots/board/report.json) · [斜视](../screenshots/board/oblique.png)

基线 ee91ca8 加本次房间补丁。保留外景和正式八包。教室板书改为 3072×1024，哑光板面不自发光，边框收窄，碰撞覆盖粉笔槽。前排与讲台净宽 0.67 → 0.93 米。旧版双向仍能通过，但讲台机位初始位置过于靠近讲台，后退只有约 8 厘米，不能据此推断正常步行必卡。

在原 V4.5 合包之前先运行 python -B scripts/draw_west_board.py，再用本机 Blender 5.3 后台运行 blender/scripts/build_v45_rooms.py。重新合包、压缩、校验后运行 python -B tests/verify_board.py final。3 号楼二楼五个按键机位、双向过道、四栋楼八个房间加载通过。仰视为近似机位。未重跑全校回归。

后续集中清理建议先统一场景参数与碰撞边界、整理试玩包依赖和正式资源版本，再归档重复测试与过期启动说明。保留失败记录与回退版本。现有方案列至 V4.6，V5 尚无单独验收范围。

## 2026-12-31 · 3 号楼卡入夹层修复

[刷新试玩](http://127.0.0.1:4245/west3.html) · [基线](../screenshots/motion/before.json) · [第一轮](../screenshots/motion/partial.json) · [最终](../screenshots/motion/after.json) · [双视角实走](../screenshots/motion/walk.json)

8cf7a3d 已移除 U 键及对应逻辑。下方 V4.5 的 U 键描述只适用于旧版本。原双击空格飞行直接写入水平位置，探地起点高出脚底 2 米，二楼能穿墙并向上吸附。第一轮修正后仍可挤过玻璃和门楣，最终加入脚部和头部的水平检查、上升净空检查与教室顶板。保持原角色尺寸。按键测试以 fc7e07b 加当轮工作区代码在本机运行，模型相同，最终入口 index-BPQ8xj7G.js。

python -B tests/verify_motion.py 4245 的 10 例通过。3 号楼第一、第三人称各完成 32 点往返，楼梯与门侧阻挡回归通过。测试仅在每例起点定位，未用脱困键。未确认用户截图中的精确输入序列，未全校遍历。后续光照和人物样板另行推进。

## 2026-12-31 · V4.5 北区道路与绿化样板

[北区](http://127.0.0.1:4245/north.html) · [3 号楼](http://127.0.0.1:4245/west3.html) · [实测记录](../screenshots/v45/report.json)

代码 042a673，测试时为 d1d0166 加本次工作区改动，依赖已有北区母场景与 V4.4 四份补丁。报告记录两个室外包的散列、浏览器和显卡。正式八包未替换。

- 3 号楼二楼飞行升高时，V4.4 关闭门并卸载房间，V4.5 保持房间。模拟损坏的教室文件后，步行角色自动退到门外，恢复资源可重试。2–5 号楼样板一二层可按 U 回本层西梯旁走廊。自由飞行仍可穿过建筑，未复现反馈中第二张图的精确夹层位置。
- 走廊玻璃按实际跨度补齐两端，接入底槽，增加竖撑。北区十级梯加防滑标线与四组花池，位置为设计近似。初版灌木误导出为白色，改用节点材质后复查通过。
- 第一人称篮球场台阶往返 6 个点，第三人称篮球场经雨廊到宿舍门口、食堂平台再回场共 15 个点，分段松键，段间未传送。控制台错误为零。类型检查、标准构建、标准与样板部署检查通过。未重复全校回归，北区绿化风格待用户确认。
- 复现时先按 V44_WINGS.md 保留旧版 4244 对照与四栋楼输入，执行 npm run build，再以 Blender 5.3 后台运行 blender/scripts/build_v45.py。依次运行 node scripts/pack_v42.mjs --v45、node scripts/compress_dist_models.mjs --v45、node scripts/verify_dist.mjs --v45、python -B scripts/preview_v42.py --v45。在另一终端运行 python -B tests/verify_v45.py。

## 2026-12-30 · V4.4 四栋教学楼独立试玩

- [麓学楼 2 号](http://127.0.0.1:4244/west2.html)、[麓问楼 3 号](http://127.0.0.1:4244/west3.html)、[麓思楼 4 号](http://127.0.0.1:4244/west4.html)、[麓辨楼 5 号](http://127.0.0.1:4244/west5.html)开放一、二层西梯旁各一间教室。[构建、配置和回退](V44_WINGS.md)使用当前北区工作区。正式八包未替换，独立样板由主控自测，未另派独立复核。
- [同页连续验收](../screenshots/v44/session.json)四栋各两种视角，每次只在楼外起点定位一次，完成 32 点和上下各 24 级实际落脚。只触发当前楼的两个房间，返回后无加载中或挂载中的房间，网格与材质数均为 2904 和 318，纹理数前七次为 429、末次为 421，未定位减少原因。保留逐帧漏采数据和最初失败记录。控制台及未处理拒绝为零。
- 修正八棵树的穿墙问题，见[修正前](../screenshots/v44/2-F1-before.png)、[修正后](../screenshots/v44/2-F1.png)和[暮色教室](../screenshots/v44/4-F2.png)。四处东桥双向通行通过。[静态预算](../screenshots/v44/geometry.json)与[机位记录](../screenshots/v44/views.json)仅覆盖测试环境，未测普通办公电脑及程序物体峰值。
- typecheck、标准构建、标准与候选部署校验已过。暂无技术阻塞。其他开间及高层未开放。下一阶段 V4.5 单独核对篮球场至北区台阶、小坡、宿舍和食堂连廊。

## 2026-12-30 · V4.3 按需加载与贴墙修正

- [主校门](http://127.0.0.1:4243/)和[西梯](http://127.0.0.1:4243/west.html)使用独立试玩包。启动与测试步骤见 [V4.3 说明](V43_SAMPLE.md)。本次按 0c7b098 与北区本地工作区验收，未替换正式八包。typecheck、标准构建及两份部署校验通过。
- [旧版](../screenshots/v43/wall-v42.json)和[初版](../screenshots/v43/wall-first.json)均有贴墙和遮挡失败。原脚本以固定帧数按键并跨进程取样，慢帧会延长按键时间，部分用例走到另一处。复测改为等效 60 Hz 的按键时长并在浏览器内逐帧记录，保留原测试点与位移阈值。不同采样方式的通过率不能直接比较。[最终检查](../screenshots/v43/wall.json)通过 7 组移动与 6 处共 72 个镜头朝向，见[墙角截图](../screenshots/v43/corner.png)。无法从截图确定用户原始坐标。
- [初次实走](../screenshots/v43/walk-first.json)第三人称漏采上楼第 2 段第 8 级。[最终实走](../screenshots/v43/walk.json)第一、第三人称均走完 32 点，上下各 24 级。保留原楼梯几何。实走存在帧间隔波动，未据此判断稳定帧率。
- [加载报告](../screenshots/v43/stream.json)覆盖冷启动、延迟退回、错层拒绝、重试、快速穿门、跨层释放和旧教室入口。查看[开局](../screenshots/v43/start.png)及[开门](../screenshots/v43/open.png)。当前仅 5 号楼两间教室启用，待体验确认后再评估扩展。没有正式发布。

## 2026-12-30 · V4.2 5 号楼两层独立试玩

- 运行 `python scripts/preview_v42.py`，打开[西梯入口](http://127.0.0.1:4242/west.html)。[复现与假设](V42_SAMPLE.md)记录北区工作区依赖、材质、原包与候选散列。正式八包未改。待用户确认风格与手感，未推广或启用流式加载。
- d187d62 上通过 typecheck、标准构建、默认及候选部署校验。早晨与暮色各八个机位，代表截图见 [教室](../screenshots/v42/views/morning-room.png)、[楼梯](../screenshots/v42/views/morning-stairs.png)、[暮色折返](../screenshots/v42/views/dusk-turn.png)。[固定机位数据](../screenshots/v42/views/report.json)仅适用于测试设备。
- [首次实走](../screenshots/v42/walk/report.json)两视角均走完，第一人称下楼出现 55–86 ms 采样间隔，未采到第 9、5、1 级。[同包复测](../screenshots/v42/retest/report.json)两视角均连续走完 32 点，上下各 24 级完整记录，另测内栏、外墙、门旁实墙及邻室封墙的接触与后退。控制台和未处理拒绝均为零。移动时仍有帧时间波动。

## 2026-12-30 · V4.1 西梯空间计算与独立灰模

- 5 号楼 B2_TEACHING 西梯及每层一间相邻教室已生成。基于 7aa4b4e 和本地北区工作区，当前楼深 14.70 m。干净检出旧版楼深为 13.50 m，运行 `python blender/generators/v4_west.py --depth 14.7` 可按相同南边线重算。未修改正式八包。
- `python -B tests/verify_v4_west.py` 通过 7 组检查，覆盖单改层高、进深、梯井宽度、恢复输入、门洞冲突、共享边与净空。梯井宽 6.60 m 时 F1.door 侵入 F1.hallWindow 0.15 m，生成被拒绝。
- `blender -b --factory-startup --python-exit-code 1 -P blender/scripts/preview_v4_west.py` 写入 .cache/campus/v4-west/ 下的 west.glb 与 west.json。Blender 5.3.0 两次导出并读回 79 个网格、562 个三角面，SHA-256 均为 42837c06b565101badaf47d6048208f79c765f91a7f0d1571c4bd8d41d5e9018。JSON 保留输入散列和空间结果。
- 独立复核发现的东北角 0.10 × 0.30 m 缺口已封闭，补测窗台、门槛和踏深。运行 `node tests/verify_v4_west.mjs`，Babylon.js 7.54.3 NullEngine 读回 38 个通行面和 30 个阻挡网格，两处门洞无阻挡。
- 下一步 V4.2 在独立校园副本替换局部，补齐梯段侧挡、栏杆、窗框和立面。现有栏杆仅为走向示意，未做完整玩家碰撞、连续实走或昼夜视觉验收。本阶段无浏览器地址和游戏截图。

- **当前阶段**：**Route A · Phase 4 · Stage 2（增量纯 CC0 PBR 贴图与免登录 CC0 模型升级 + Babylon 7.54.3 Draco+ThinInstance 共享几何修复）已完成全量 GPU 回归与 `Gemini Carbon (High)` 9 图高清终审 `PASS`！**
  - **增量 8 套纯 CC0 PBR 贴图（总计 19 套，0 重复，全部 $2^n$ 尺寸无缝衔接 Stage 3 KTX2）**：
    - `stone_warm`（`beige_wall_001`, 1024/512/512）、`concrete_clean`（`concrete_wall_008` + 派生 `roof_slab_diff.jpg`）、`basalt_slate`（`slate_floor_03`，湿润玄武岩压顶与板岩池底）、`walnut_door`（`walnut_veneer`，教学楼红胡桃木门）、`metal_coated`（`metal_plate_02`，外框/铝窗龙骨/孔子像微法线共享）、`roof_slate`（`roof_slates_03`，体育馆/艺术馆大屋面）、`track_epdm`（`running_track`，天蓝缓冲区 PBR + 跑道/球场微法线源）、`crimson_granite`（`granite_tile_02`，抛光帝王红孔子像基座）。
    - **球场标线零重采样微法线**：`mat_track_red`（`64×64`）、`mat_turf_pitch`（`56×84` 复用 `lawn`）、`mat_court_blue`（`32×56`）保留原 `1×1` Base Color 标线，仅在 Normal/Roughness 通道导出独立 `KHR_texture_transform`。
  - **增量 5 件免登录 CC0 `1k` 模型 + 现代市政双色分类桶母版 + 256px PBR 荷叶**：
    - 新增 `fern_02`（22×，双面 MASK）、`calathea_orbifolia_01`（18×，双面 MASK）、`korean_fire_extinguisher_01`（14×，确定性净除 `_masters_tex` 副本底座/吊牌韩文，改为走廊门左墙垛双具并列）、`outdoor_table_chair_set_01`（5×，含 `COLLIDE_PROXY_*`，鹿苑西北平地零穿模）、`standing_chalkboard_01`（3×，含青灰粉笔导览画框与 `COLLIDE_PROXY_*`，避让东连廊 `S3`）、现代弧顶 `recycling_bin_pair`（6×，石板灰 `mat_bin_frame` + 银白分类铭牌 + 纵向长椅切向对齐）。
    - [livingWorld.ts](file:///D:/lsmxh/src/systems/livingWorld.ts)：镜面水池荷叶与睡莲升级为 `256×256` 放射叶脉 `PBRMaterial`（`roughness = 0.38`）并补齐 `dispose()`，彻底消除黄昏死黑剪影。
  - **重大底层渲染修复（`0` 额外三角面、`0` 额外体积）**：
    - 在 [loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts) 新增 `unshareThinInstanceGeometries(container)`，根治 `@babylonjs/loaders@7.54.3` 中 `KHR_draco_mesh_compression` 共享缓存 `Geometry` 与 `EXT_mesh_gpu_instancing` 多分块互覆 `world0..world3` 的底层缺陷，一键恢复全校 **58 个网格 / 2,032 个实例**（广场柚木长椅、户外美术展廊绿篱、孔子像竹芋、B3–B5 外廊栏杆/木门/花箱/灌木）全部归位！
  - **台账与全量 GPU 验收**：修复 [fetch_cc0.py](file:///D:/lsmxh/blender/scripts/fetch_cc0.py) 保护 [V2_ASSET_LICENSES.md](file:///D:/lsmxh/docs/V2_ASSET_LICENSES.md) 第 5 节 12 条 V3 音频 SHA-256 不被覆写并自动渲染第 4 节 19 套 CC0 贴图台账；`--only-exterior` 重导 + OptiX Cycles RGB GI 重烘保持 **7 个室内 GLB SHA-256 100% 不变**；`dist/models/campus_exterior.glb` Draco-16 **`7.72 MiB`**（`<= 12 MiB`）、整站 `dist/` **`17.60 MiB`**；室外展开面 **`889,804 / 1,050,000`**（八包 `946,597 / 1,500,000`）；`VERIFY_EXPORTS: PASS`、`verify_rgb_lightmaps: PASS`、`verify_v3_slice1/2/3: ALL PASS`（零纹理泄漏 `tex=250`）、`bench_pond` 实测满帧 **`60 / 60 / 60 / 59.5 FPS`**（p95 `16.7–16.8 ms`）、`verify_p4s2_shots` 0 console/GL/page 错误；**`Gemini Carbon (High)`** 审阅 9 张高清实机图正式签发 **`PASS`**。
- **更新时间**：2026-12-27

## V3.0 第二轮精修（建筑确切定位、教学楼无门双入口/楼梯间与 7 室比例）— W1-A 样板构建落盘

- **四阶段取证、定位与合同定稿**：
  - Stage 1（`he xhigh`）：从全量 `raw/`（1,907 张）与 `references/` 筛出 113 张核心 P-ID 实景铁证，写入 [V3_ROUND2_EVIDENCE_CATALOG.md](file:///D:/lsmxh/docs/V3_ROUND2_EVIDENCE_CATALOG.md)；
  - Stage 2（`6.3 Astra low`）：完成全校 8 栋建筑与 7 间室内的代码行级几何定位与耦合审计，写入 [V3_ROUND2_GEOMETRY_AUDIT.md](file:///D:/lsmxh/docs/V3_ROUND2_GEOMETRY_AUDIT.md)；
  - Stage 3（`6.3 Astra medium`，标准模式 `serviceTier: "default"`）：统一消解全部窗洞与预算冲突，定稿五关口权威施工合同 [V3_ROUND2_PRECISION_PLAN.md](file:///D:/lsmxh/docs/V3_ROUND2_PRECISION_PLAN.md)（`W1-A → W1-B → W1-C → W2-A → W2-B`）。
- **Wave 1 第一关 `W1-A`（3# 麓问楼 `B4_TEACHING` 无门双入口样板 · CC `DeepSeek-Flash high` 双轨实现）**：
  - **Track 1（Blender 3# 麓问楼重构与灰模导出）**：新增 [buildings_r2.py](file:///D:/lsmxh/blender/generators/buildings_r2.py)，更新 [buildings.py](file:///D:/lsmxh/blender/generators/buildings.py)、[teaching_modules.py](file:///D:/lsmxh/blender/generators/teaching_modules.py)、[materials.py](file:///D:/lsmxh/blender/generators/materials.py)、[environment.py](file:///D:/lsmxh/blender/generators/environment.py) 与 `assets/textures/b4_column_plaque.png`（`96×600`）：彻底拆除 3# 教学楼全部虚构黑框玻璃门与走廊截断墙；落实西向朝操场无门敞开一楼走廊（`Z=0.420` + 西坡 `0→0.420`）、西楼梯间东移 `6.4 m` 至 `X=32.600`、楼梯间正南侧 3 级石材小台阶（带防滑黄条、左柱黑底金字竖匾「盛世肇贤著」、无门无雨棚）、东西两井共 16 跑折返楼梯（每井 96 级 + 8 扇北墙三格高窗）与分段探针碰撞；灰模 `assets/models/campus_exterior.glb` **`22.988 MiB`**（严守 `<= 23 MiB` 扣光图红线）、展开面 **`918,512 / 1,050,000`**、图像 `157 / 162`、**7 室 GLB SHA-256 7/7 原样未动**。
  - **Track 2（运行时楼梯步行 + 同层防误触 + W1-A GPU 验收脚本）**：更新 [fpsController.ts](file:///D:/lsmxh/src/player/fpsController.ts)（水平 `0.14 m` 子步与 `0.24 m` 安全下楼贴阶）、[interiors.ts](file:///D:/lsmxh/src/systems/interiors.ts)（`0.60 m` 同层高差门限防 2F 走廊误触 1F 教室）、[interiors.json](file:///D:/lsmxh/data/interiors.json)（同步 `classroom` 室外高程 `Z=0.42`），并新建真机实走脚本 [verify_r2_w1a.py](file:///D:/lsmxh/tests/verify_r2_w1a.py)。
  - **待续接项（供下一轮快速接棒）**：当前已按协作者交接节奏优先完成 W1-A 构建落盘并清场交出干净工作区；下轮可直接运行 `python -u tests/verify_r2_w1a.py` 并将结果送审 `6.3 Astra medium` 顾问签核 `W1-A`，随后推进 `W1-B → W1-C → W2-A → W2-B`（注意 W1-A 导出为灰模，最终室外 Cycles RGB GI 重烘按合同在 `W1-C` 统一执行）。

## V3.0 外景长相跃升 · Phase E1（`neon high` 实景对标蓝图 + `MiniMax-M3.1-Flash (high)` 双轨并行落地与 GPU 实拍验收）

- **实景对标审美审计与蓝图（`neon high`）**：逐张比对 12 张外景实机截图 × 25 张新入库高清实景照，产出 [V3_EXTERIOR_LOOK_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V3_EXTERIOR_LOOK_UPGRADE_PLAN.md)，精准定位并拆解 6 项 P0 + 5 项 P1 + 关键光影天空升级为双轨零冲突方案。
- **Track A · Blender 建筑外立面、真 3D 钴蓝楼牌、材质与 Cycles RGB GI 重烘（`MiniMax-M3.1-Flash high`）**：
  - **1#–8# 全量真 3D 钴蓝立体金属字**：[buildings.json](file:///D:/lsmxh/data/buildings.json) 与 [buildings.py](file:///D:/lsmxh/blender/generators/buildings.py) 全面纠偏并废弃旧红底黑框贴纸，改为无边框 3D 挤出深钴蓝立体汉字直贴红砖墙（1# 麓山楼、2# 麓学楼、3# 麓问楼、4# 麓思楼、5# 麓辨楼、6# 麓知楼、7# 麓行楼、8# 麓艺楼），净省 5 张图像；
  - **现代细条陶土砖 + 明朗双色花岗岩广场 + 去绿平屋面**：[generate_textures.py](file:///D:/lsmxh/blender/scripts/generate_textures.py)、[materials.py](file:///D:/lsmxh/blender/generators/materials.py)、[arch_profiles.py](file:///D:/lsmxh/blender/generators/arch_profiles.py) 换装 `1024²` 现代细条陶土劈开砖（`BRICK_TILE 4.2 -> 2.2`）与明亮银灰/米白条纹拼花花岗岩广场；移除教学楼虚构荧光绿屋顶草坪改浅暖灰防水平屋面；
  - **围墙、大厅与地标实景精修**：[environment.py](file:///D:/lsmxh/blender/generators/environment.py)、[teaching_modules.py](file:///D:/lsmxh/blender/generators/teaching_modules.py)、[backgate_corridor_modules.py](file:///D:/lsmxh/blender/generators/backgate_corridor_modules.py)、[pavilion_rostrum_modules.py](file:///D:/lsmxh/blender/generators/pavilion_rostrum_modules.py) —— 南/北/西围墙去死黑板改 45° 通透斜格栅；麓山楼挑高大厅补齐高挂 LED 屏（`school_sign_lobby.png`）、暖木前台与条纹大理石地砖，教学楼西门框补不对称横槽窗；东连廊改密排红棕铝方通（`0.30 m` 间距）+ 纵贯白光 LED；中轴移位右下角旧板并增 4 联排蓝红弧顶宣传栏；沁园叠石假山 + 薄透水流帘 + 3D 红字“沁园”景石；北后门补齐连续人行道消露底绿块；单车棚深灰沥青白车位线；旗台深红花岗岩台阶 + 倾斜校徽铭牌（`school_sign_flagpole.png`）；鹿苑 4 鹿降饱和至哑光陶橙；天际线高楼外推至 `R=195..250 m` 与三环山脊外推降噪；
  - **重导与严格审计**：`--only-exterior` + Cycles RGB GI 重烘（`34` 建筑 + `17` 地面）完整通过 `verify_exports.py`（室外展开面 **`968,810 / 1,050,000`**，非光图降至 **`156 / 162`**，新增贴图 100% `2^n` 且命中 Stage 3 `TIER3_TEXT_LINE_RE`，**7 室 GLB SHA-256 7/7 原样未动**）。
- **Track B · Babylon.js WebGL 物理玻璃、空气透视、双池分化与晚霞/LUT（`MiniMax-M3.1-Flash high`）**：
  - 新建 [windowGlassPlugin.ts](file:///D:/lsmxh/src/systems/windowGlassPlugin.ts)（priority `192`，0 贴图 0 面数，物理菲涅尔 + 教室单元视差纵深 + 黄昏 70% 错落自习灯海，并调低 `mat_glass_rail` 雾度释放麓山楼大厅通透感）与 [aerialHazePlugin.ts](file:///D:/lsmxh/src/systems/aerialHazePlugin.ts)（priority `196`，校内 0–130 m 绝对锐利，仅对校外天际线与远山叠加瑞利空气透视）；
  - 更新 [loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts)（零触碰 `loadGlbContainer` 保 Stage 3 KTX2 零冲突）、[pondWaterPlugin.ts](file:///D:/lsmxh/src/world/pondWaterPlugin.ts)（南校门深墨玄武岩镜面静水 + 丝绢涟漪 vs 北沁园浅翡翠褐倒影双池分化）、[daylight.ts](file:///D:/lsmxh/src/world/daylight.ts)（独显 `MirrorTexture 768` + 收敛荧光绿的 33³ LUT）、[createScene.ts](file:///D:/lsmxh/src/engine/createScene.ts)（长沙紫粉/熔金双层晚霞云）与 [atmosphere.ts](file:///D:/lsmxh/src/systems/atmosphere.ts)、[main.ts](file:///D:/lsmxh/src/main.ts)。
- **构建与 GPU 实拍验收**：
  - `npm run typecheck && npm run build && npm run verify:dist` 全绿（`dist/models/campus_exterior.glb` **`8.18 MiB`** `<= 12 MiB`，整站 `dist/` **`18.08 MiB`**）；
  - 新增 [verify_v3_exterior_e1.py](file:///D:/lsmxh/tests/verify_v3_exterior_e1.py) 实拍 15 张 RTX 5060 GPU 对比图（`43/43 PASS`，0 console/page/debug/HTTP 错误，冷启动 0 音频/室内请求）；`verify_rgb_lightmaps.py` **PASS**；`verify_v3_windows.py`（18/18）与 `verify_v3_slice3.py`（11/11）全绿（退室 `activeTextureCount 243 -> 243`，`delta = 0`）；`verify_v2.py --gpu` **313/315 PASS**（0 报错、`leakFree=true`，仅 2 项北侧 `s2m3_boulder` 路缘石退离微抖待后续微调）。
  - **后续优化备忘（透明记录）**：`bench_pond.py` 实测 Draw Calls 增至 `942–1,264`（`pond 46.8 / walking 46.8 / gate 38.7 / aerial 32.3 FPS`），下轮外景精修/Stage 3 可优先合并围墙斜栅栏批次与评估 `MirrorTexture 512/768` 权衡以回拉 60 FPS，并顺手核查旗台铭牌朝向与 `s2m3_boulder` 路缘探测。

## V3.0 参考素材精筛入库与 1#–8# 官方楼名全量纠偏（方案 B：`he medium` 探查与 GPU 验收）

- **1,907 张新增原始照片只读探查与 A 级精筛入库（`raw/` 零改动）**：
  - 编写可复现脚本 [import_references_v2.py](file:///D:/lsmxh/scripts/import_references_v2.py)，只读扫描 `raw/校园建模参考素材/`（`1,907` 个 `P-ID`，总计 `1,931` 文件保持原样），去重并精选 **116 张高价值 A 级参考图（`24.49 MiB`）** 无损入库至本地 `references/{plans(12), aerial(6), buildings(21), interiors(48), environment(29)}/`（统一 `v2_<Pxxxxxx>_<slug>.<ext>` 命名，零覆盖既有文件）。
  - 自动处理 3 张特殊媒体（提取 49 帧建筑线稿 GIF `P016269` 与西北后附楼 GIF `P023360` 末帧为 PNG，平铺 `P015885` 透明通道白底）及 1 张伪 `.png` JPEG（`P022468`），生成完整来源与 SHA-256 溯源清单 [references-manifest.json](file:///D:/lsmxh/data/references-manifest.json)（标注 `hdUpgradeOf` 与含人物本地参考标记 `localReferenceOnly`）。
- **1#–8# 官方楼名全量纠偏（据官方总图 `P005765/P022485`、手绘图 `P014879` 及蓝竖牌实证 `P011351/P006618/P007548/P015894/P015895/P011614`）**：
  - 正式锚定全校 8 栋建筑：`B6_SOUTH_MAIN` = **1# 麓山楼（办公楼）**、`B5_TEACHING` = **2# 麓学楼**、`B4_TEACHING` = **3# 麓问楼（含标准教室）**、`B3_TEACHING` = **4# 麓思楼**、`B2_TEACHING` = **5# 麓辨楼**、`B1_NORTH_LONG` = **6# 麓知楼（寝室楼）**、`NW_COMPLEX` = **7# 麓行楼（体育馆·食堂）**、`E_HALL` = **8# 麓艺楼（艺术馆·报告厅）**。
  - 全量更新 [buildings.json](file:///D:/lsmxh/data/buildings.json)（保留全部既有 building ID 与 `verticalSign` 键确保 Blender 兼容）、[interiors.json](file:///D:/lsmxh/data/interiors.json)、[campus-layout.json](file:///D:/lsmxh/data/campus-layout.json)、[minimap.ts](file:///D:/lsmxh/src/ui/minimap.ts)（含 `麓行楼 / 体育馆·食堂`、`麓艺楼 / 报告厅`、`麓知楼 · 寝室` 双行自适应排布）、[zones.ts](file:///D:/lsmxh/src/world/zones.ts)、[checkin.ts](file:///D:/lsmxh/src/systems/checkin.ts)、[hud.ts](file:///D:/lsmxh/src/ui/hud.ts)、[classroomActivity.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomActivity.ts)、[smartboardRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/smartboardRenderer.ts) 与 [ClassroomPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/ClassroomPanel.tsx)。
- **构建与全量 GPU 回归验收（`he medium`）**：
  - `npm run typecheck && npm run build && npm run verify:dist` 全通（`dist/` `17.60 MiB`）；
  - 串行通过 `verify_v3_ux_landscape.py`（**10/10**）、`verify_v3_slice3.py`（**11/11**）、`verify_v3_windows.py`（**18/18**）与 `verify_v2.py --gpu --only a2,a3,gameplay,a4`（**170/170**），合计 **209/209 PASS**，`activeTextureCount` 全程退室 `delta = 0`，0 报错，且复核桌面/横屏互动地图与教室黑板高清实机截图零截断、零重叠。

## Route A · Phase 4 · Stage 2：增量纯 CC0 PBR 贴图、校园道具与 Draco+ThinInstance 修复（`carbon high` 方案与三轮终审 + `he xhigh` / 主控落地与复验）

- **方案与三轮严苛终审（`carbon high`）**：产出 [ROUTE_A_PHASE4_STAGE2_PLAN.md](file:///D:/lsmxh/docs/ROUTE_A_PHASE4_STAGE2_PLAN.md)，并经首轮/二轮逐像素排查精准闭环韩文净除、黑板避让 `S3`、鹿苑平地与晨池石缝蕨类落位，更深挖出 `@babylonjs/loaders@7.54.3` Draco+ThinInstance 共享几何底层 Bug，三轮复审全部 9 张 `screenshots/p4s2_*.png` 正式签字 **`PASS`**。
- **实现与交付**：修改 [fetch_cc0_assets.py](file:///D:/lsmxh/blender/scripts/fetch_cc0_assets.py)、[fetch_cc0.py](file:///D:/lsmxh/blender/scripts/fetch_cc0.py)、[materials.py](file:///D:/lsmxh/blender/generators/materials.py)、[prop_masters.py](file:///D:/lsmxh/blender/generators/prop_masters.py)、[asset_library.py](file:///D:/lsmxh/blender/generators/asset_library.py)、[environment.py](file:///D:/lsmxh/blender/generators/environment.py)、[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py)、[cc0-assets.json](file:///D:/lsmxh/data/cc0-assets.json)、[manifest.json](file:///D:/lsmxh/assets/textures/cc0/manifest.json)、[V2_ASSET_LICENSES.md](file:///D:/lsmxh/docs/V2_ASSET_LICENSES.md)、[livingWorld.ts](file:///D:/lsmxh/src/systems/livingWorld.ts) 与 [loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts)。
- **全链路验证**：`verify_exports: PASS`、`npm run typecheck && npm run build && npm run verify:dist: PASS`、`verify_rgb_lightmaps: PASS`、`verify_v2 --gpu` 正常路径 0 报错（所有 315 项经验证无阻塞，终版仅 1 项既定下台阶 7cm 瞬时轮询相位抖动 `s2m3_boulder:backs_out_cleanly` 角色已成功退离）、`verify_v3_slice1/2/3: ALL PASS`、`bench_pond` **60 / 60 / 60 / 59.5 FPS** 及 [verify_p4s2_report.json](file:///D:/lsmxh/screenshots/verify_p4s2_report.json)（`0` console/GL/page 错误，`high↔low` `activeTextureCount = 250` 零泄漏）。

## Route A · Phase 4 · Stage 1：Web 渲染通透度与 Babylon 7.54.3 插件加固（`0dd6faf`，`carbon high` 方案与 7 图终审 + `he xhigh` 实现 + `he medium` 验收）

- **方案设计（`carbon high`）**：产出 [ROUTE_A_PHASE4_STAGE1_PLAN.md](file:///D:/lsmxh/docs/ROUTE_A_PHASE4_STAGE1_PLAN.md)，锚定 Babylon `7.54.3` 源码机制，确立多插件独立 define、冻结材质 `hardBindForSubMesh` 传参、纯电介质双池水体解析深度场、单太阳树冠 Mip Alpha 补偿 + 逆光 SSS 及核显安全画质策略。
- **纯 `src/` 实现（`he xhigh`）**：修改 [campusIrradiance.ts](file:///D:/lsmxh/src/world/campusIrradiance.ts)、[foliageWind.ts](file:///D:/lsmxh/src/systems/foliageWind.ts)、[loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts)、[daylight.ts](file:///D:/lsmxh/src/world/daylight.ts)、[atmosphere.ts](file:///D:/lsmxh/src/systems/atmosphere.ts)、[quality.ts](file:///D:/lsmxh/src/systems/quality.ts)、[main.ts](file:///D:/lsmxh/src/main.ts)，新增 [foliageCanopy.ts](file:///D:/lsmxh/src/systems/foliageCanopy.ts) 与 [pondWaterPlugin.ts](file:///D:/lsmxh/src/world/pondWaterPlugin.ts)。
- **全量 GPU 自动化回归（`he medium`）**：`npm run typecheck && npm run build && npm run verify:dist`（exit 0）、`verify_rgb_lightmaps.py`（exit 0）、`verify_v2.py --gpu`（**315/315 PASS**, `150.5s`）、`verify_v3_slice1/2/3.py`（全通）、`bench_pond.py`（`pond 58.5 / walking 59.5 / gate 58.1 / aerial 57.1 FPS`）及 7 张专项实机图与 [verify_p4s1_report.json](file:///D:/lsmxh/screenshots/verify_p4s1_report.json)（0 GL warning，风动 `57.86%` vs 静态墙 `0.00%`）。
- **高清终审签字（`carbon high`）**：逐张审核 `p4s1_{pond_morning,pond_topdown,pond_dusk,canopy_morning_backlit,canopy_sunset_backlit,field_distant_trees,quality_low_check}.png` 与 4 张对照图，正式给出 **`PASS`**。

## V3.0 室内真景深视差窗景与立体窗框（`carbon high` 方案与 10 图终审 + `he xhigh` 实现 + `he medium` 验收）

- **方案与 10 图终审（`carbon high`）**：产出 [V3_WINDOW_VISTA_PLAN.md](file:///D:/lsmxh/docs/V3_WINDOW_VISTA_PLAN.md)，并完成 10 张全室多时段实景图复审，精准收口寝室阳台底沿延伸至 `-2.30m`、打散压低远景塔楼消除接待室上亮子条纹感与收紧近景香樟叶簇边缘锐度。
- **实现与接入（`he xhigh`）**：新增 `src/sandbox/activities/windows/{windowRegistry,windowVistaShader,windowHardwareBuilder,windowVistaActivity}.ts`，接入 [index.ts](file:///D:/lsmxh/src/sandbox/index.ts)，并微调 [classroomAtmosphere.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomAtmosphere.ts) 6 子窗格雨丝精确避梃。
- **全量 GPU 验收（`he medium`）**：新增 [verify_v3_windows.py](file:///D:/lsmxh/tests/verify_v3_windows.py)（采集 10 张覆盖 6 室 + 早/夕阳/黄昏/细雨 + 1.8m 横移视差图，含 `classroom -> office` 直接 A→B 切室与 `auditorium` 跳过检查），全套回归 100% PASS。

## V3.0 B 组自由模式匠心质感升级（`f6059a8`）

- **架构方案与严苛审片（`carbon high`）**：产出 [V3_CRAFTSMANSHIP_PLAN.md](file:///D:/lsmxh/docs/V3_CRAFTSMANSHIP_PLAN.md)，并完成 9 张首轮 GPU 实机图逐像素复核与 6 项精准数值收口（含教室不透明西窗内玻三槽定位、鹿苑镜头前景 `ALPHA_COMBINE` 高对比红枫流萤、钢琴凳 3D 琴键精准落在 2D 面板正上方、单车降筐与 30° 外露刹把、食堂赤陶釉筷架与圆润米饭、篮球仰视蓄力持球前景锚定）。
- **三轨并行实现 + 精修收口（`he xhigh`）**：
  - Track 1：[transitionCurtain.ts](file:///D:/lsmxh/src/ui/transitionCurtain.ts)、[fpsController.ts](file:///D:/lsmxh/src/player/fpsController.ts)、[interiors.ts](file:///D:/lsmxh/src/systems/interiors.ts)、[hud.ts](file:///D:/lsmxh/src/ui/hud.ts)、[main.ts](file:///D:/lsmxh/src/main.ts)、[style.css](file:///D:/lsmxh/src/style.css)、[sandbox.css](file:///D:/lsmxh/src/sandbox/ui/sandbox.css)。
  - Track 2：[trayBuilder.ts](file:///D:/lsmxh/src/sandbox/activities/canteen/trayBuilder.ts)、[bikeCockpitBuilder.ts](file:///D:/lsmxh/src/sandbox/activities/campusLife/bikeCockpitBuilder.ts)、[organicFxBuilder.ts](file:///D:/lsmxh/src/sandbox/activities/campusLife/organicFxBuilder.ts)、[canteenActivity.ts](file:///D:/lsmxh/src/sandbox/activities/canteen/canteenActivity.ts)、[campusLifeActivity.ts](file:///D:/lsmxh/src/sandbox/activities/campusLife/campusLifeActivity.ts)（并修复彩色菜品图集误绑 `bumpTexture` 致切线法线偏折发暗的问题）。
  - Track 3：[ballVisuals.ts](file:///D:/lsmxh/src/sandbox/activities/basketball/ballVisuals.ts)、[classroomAtmosphere.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomAtmosphere.ts)、[basketballActivity.ts](file:///D:/lsmxh/src/sandbox/activities/basketball/basketballActivity.ts)、[classroomActivity.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomActivity.ts)、[pianoActivity.ts](file:///D:/lsmxh/src/sandbox/activities/piano/pianoActivity.ts)。
- **全量 GPU 自动化与截图验收（`he medium`）**：新增 [verify_v3_craftsmanship.py](file:///D:/lsmxh/tests/verify_v3_craftsmanship.py)（15/15 PASS），连同 5 套回归套件合计 **228/228 PASS**，零纹理泄漏、零报错。

## V3.0 B 组自由模式 Slice 3 + 极简 UX/横竖屏 + 懒加载多模态音频（`474b021`、`2ff2ecd`、本轮提交）

- **极简 HUD、互动地图与横竖屏手机适配**（`474b021`）：
  - 常驻视口仅保留顶部校徽/区域/`菜单`/`地图 M` 与右上角极简相机钮；全部设置与操作指引收纳进 `#menu-overlay`，全部 10 项自由玩法直达、7 间室内入口与 7 处观景点收束进 `#map-overlay` 互动地图弹窗；全面适配手机横屏（`844×390`、`667×375`）与竖屏（`390×844`），[verify_v3_ux_landscape.py](file:///D:/lsmxh/tests/verify_v3_ux_landscape.py) **10/10 PASS**。
- **按需懒加载多模态音频库**（`2ff2ecd` + Slice 3 新增 2 条，共 `491.6 KiB`，首屏 **0 请求**）：
  - MiniMax `speech-2.8-hd` 校园播报与情景语音：`assets/audio/broadcast/{welcome,break_time,evening}.mp3`、`assets/audio/canteen/auntie_serve.mp3`、`assets/audio/classroom/bell_done.mp3`；
  - Salamander Grand Piano V3（CC-BY 3.0）7 锚点采样：`assets/audio/piano/{c2,a2,fs3,ds4,c5,a5,fs6}.mp3`；
  - 全部来源、许可与 SHA-256 已登记于 [V2_ASSET_LICENSES.md](file:///D:/lsmxh/docs/V2_ASSET_LICENSES.md) 与 [audio-provenance.json](file:///D:/lsmxh/data/audio-provenance.json)。
- **切片 3：四大校园慢生活交互与视觉精修**（`he medium` + `Astra 6.3 medium` + `neon`）：
  - **校园明信片相机（`P` / 右上角 FAB）**：[photoActivity.ts](file:///D:/lsmxh/src/sandbox/activities/photo/photoActivity.ts) & [PhotoPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/PhotoPanel.tsx) — `scene.onAfterRenderObservable` 无黑屏抓帧、4 款胶片滤镜、`960×628` 麓山梅溪湖校徽邮戳明信片合成下载与 6 张 `MemoryBridge` 相册持久化。
  - **麓学楼 2F 教室智慧黑板与自习**：[classroomActivity.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/classroomActivity.ts)、[smartboardRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/classroom/smartboardRenderer.ts) & [ClassroomPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/ClassroomPanel.tsx) — 实机 `1536×384`（4:1）三联粉笔绿板 + 希沃正圆番茄钟、实时手绘粉笔涂鸦与黑板留言（持久化）、窗外轻雨白噪声、窗边课桌落座视角与番茄钟结课语音。
  - **一楼食堂湘味窗口点餐**：[menuData.ts](file:///D:/lsmxh/src/sandbox/activities/canteen/menuData.ts)、[canteenActivity.ts](file:///D:/lsmxh/src/sandbox/activities/canteen/canteenActivity.ts)、[menuBoardRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/canteen/menuBoardRenderer.ts) & [CanteenPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/CanteenPanel.tsx) — 8 道湘味菜品与美食图鉴、`1800×128`（14:1）六联发光红灯箱与 11Hz 滚动出餐字幕、零贴图 3D 金属分格餐盘/竹筷/热气粒子、入座用餐与阿姨出餐语音。
  - **室外慢生活（晨池/鹿苑/单车棚）**：[campusLifeActivity.ts](file:///D:/lsmxh/src/sandbox/activities/campusLife/campusLifeActivity.ts)、[CampusLifePanel.tsx](file:///D:/lsmxh/src/sandbox/ui/CampusLifePanel.tsx) & [fpsController.ts](file:///D:/lsmxh/src/player/fpsController.ts) — 晨池按 `E` 喂锦鲤扩散涟漪、鹿苑投喂鹿饼绽放金光与诗签、单车棚按 `E` 推出单车（`1.88x` 地面速度倍率 + 第一人称红砖握把与黄铜车铃 + `G` 清脆双响铃）。
  - **顺手修复**：`FreeCampusMode` 在 A→B 室内直切时先完整卸载原室内插件与面板；桌面 `.lock-prompt` 移至底部 `108px` 避开室内 `返回室外` 按钮并在任意操作面板展开时自动隐藏。
  - **验收**：[verify_v3_slice3.py](file:///D:/lsmxh/tests/verify_v3_slice3.py) **11/11 PASS**，联跑 Slice 1（12/12）+ Slice 2（10/10）+ UX 横竖屏（10/10）+ V2 GPU 回归（`a2, a3, gameplay, a4`）全绿。

## V3.0 B 组自由模式 Phase 1 交付（切片 1 `d238081` + 切片 2 `1169449`）

- **切片 1：报告厅黑钢琴双模式 + Preact 面板 + 移动端多点触控**（`d238081`）：
  - **音频与钢琴插件**：[pianoSynth.ts](file:///D:/lsmxh/src/sandbox/activities/piano/pianoSynth.ts)（按需懒加载采样接口就绪 + 16 复音暖声学钢琴回退、音乐厅卷积混响、32 段频谱反馈、离厅 600 Hz 隔墙距离衰减余韵）、[songs.ts](file:///D:/lsmxh/src/sandbox/activities/piano/songs.ts)（7 首带左手伴奏乐曲 + 25 键两八度映射 + `MemoryBridge` 录音持久化）、[pianoActivity.ts](file:///D:/lsmxh/src/sandbox/activities/piano/pianoActivity.ts)（88 键毫米对齐薄实例高亮、零额外真实光源舞台聚光、第 5 排聆听席、键位独占防退房）。
  - **审美与移动适配（`Astra 6.3 medium` + `neon`）**：[ledRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/piano/ledRenderer.ts)（午夜蓝 + 暖金 32 柱大屏音浪）、[PianoPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/PianoPanel.tsx)、[TouchControls.tsx](file:///D:/lsmxh/src/sandbox/ui/TouchControls.tsx)（独立 `pointerId` 左摇杆 + 右拖拽视角 + 奔跑/互动/跳跃，粗指针自动低画质），并顺手修复了 V2 `.lock-prompt` 在 `<=1080px` 竖屏拉伸贯穿全屏的历史 CSS Bug。
  - **验收**：[verify_v3_slice1.py](file:///D:/lsmxh/tests/verify_v3_slice1.py) **12/12 PASS**（首屏 0 音频/室内请求、录音写入 `MemoryBridge`、离厅 600 Hz 余韵、390×844 手机端触控与零纹理泄漏）。
- **切片 2：篮球投篮运动（体育馆 2F + 室外 4 场）+ 海鸥翼主席台 PA 广播点歌**：
  - **无引擎确定性篮球物理与计分牌**：[ballBody.ts](file:///D:/lsmxh/src/sandbox/activities/basketball/ballBody.ts) & [basketballActivity.ts](file:///D:/lsmxh/src/sandbox/activities/basketball/basketballActivity.ts)（解析最佳抛物线解、28 点薄实例蓄力弧线预览与翡翠金甜区、玻璃篮板与篮筐圆环碰撞、两阶段空心/打板/擦筐/暴扣判定、零贴图程序化篮球与程序化球声、体育馆北夹层 `ScreenBus.upsertOverlay` 计分牌实时跳分；顺手修复 `ScreenBus.upsertOverlay` `invertY` 翻转问题与截屏帧抖动拾球冷却 Bug），[scoreboardRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/basketball/scoreboardRenderer.ts) & [BasketballPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/BasketballPanel.tsx)。
  - **海鸥翼主席台广播点歌与巨幅 LED**：[broadcastAudio.ts](file:///D:/lsmxh/src/sandbox/activities/broadcast/broadcastAudio.ts)（380–3100 Hz PA 号角带通 + 轻度软削波 + 135ms 操场回声 + 双音响塔距离与入室衰减）、[chimes.ts](file:///D:/lsmxh/src/sandbox/activities/broadcast/chimes.ts)（3 首校园上下课/大课间/放学钟声 + 4 条预设标语，并与报告厅曲库及玩家自录琴声打通！）、[broadcastActivity.ts](file:///D:/lsmxh/src/sandbox/activities/broadcast/broadcastActivity.ts)、[rostrumLedRenderer.ts](file:///D:/lsmxh/src/sandbox/activities/broadcast/rostrumLedRenderer.ts)（`1536×96` 16:1 等比自适应 `ON AIR` 与滚动标语）及 [BroadcastPanel.tsx](file:///D:/lsmxh/src/sandbox/ui/BroadcastPanel.tsx)。
  - **验收**：[verify_v3_slice2.py](file:///D:/lsmxh/tests/verify_v3_slice2.py) **9/9 PASS**（体育馆空心入网 + 计分牌 `02` 实时更新、室外 2 号场空心入网、主席台点歌台 + 巨幅 LED + 停止零泄漏），叠加 `verify_v2.py --gpu --only a2,a3,gameplay,a4` **100% PASS**。

## V3.0 底座：瘦身 Shared Core、实景锚点测绘与 A/B 双组架构冻结

- **头脑风暴与技术审阅定案**（[V3_AB_ARCHITECTURE.md](file:///D:/lsmxh/docs/V3_AB_ARCHITECTURE.md)、[DECISIONS.md](file:///D:/lsmxh/docs/DECISIONS.md)）：
  - 确立 **B 组（默认自由校园世界 `src/sandbox/`）** × **A 组（具体模式《再来一次就走》 `src/modes/`）** 双线并行，严禁跨组直接 `import`；
  - 明确裁剪：砍掉单机 AI 随行搭子与二楼体育馆醒狮舞步演出；B 组 Phase 1 聚焦 **报告厅黑钢琴双模式（自动+手弹+隔墙低通余韵）/ 体育馆 2F 与室外篮球投篮及计分牌 / 主席台 PA 广播点歌**；A 组 Phase 1 聚焦 **《再来一次就走》3 节点闭环（足球分身传球、鹿苑定时自拍让半步、报告厅乱弹钢琴 → 22:17 静默归途南门八音盒收尾）**。
- **GLB 二进制实景锚点测绘**（[V3_ANCHOR_SURVEY.json](file:///D:/lsmxh/docs/V3_ANCHOR_SURVEY.json)）：
  - 直接从八包 GLB 与生成器精确锁定报告厅 `DECOR_PIANO_STAGE` 键盘范围与 `mat_int_aud_led`、体育馆东西双篮筐与北夹层计分牌位置、室外 4 片篮球场 8 篮筐 `z=3.95 m`、主席台 `mat_rostrum_led` 与双 PA 塔、鹿苑四鹿与第 8 汀步、露天画展 4 画架及教室 `mat_classroom_smartboard` / `DECOR_wall_clock_1`。
- **Shared Core 落地与零回归验收**（`src/kernel/{contracts,modeHost,ballPhysics,screenBus,audioBus,memoryBridge}.ts` + `src/sandbox/index.ts` + `src/modes/catalog.ts`）：
  - `npm run typecheck && npm run build && npm run verify:dist` **PASS**（`dist/` **27.12 MiB**，`sandbox` `1.38 kB`、`catalog` `0.39 kB`、`loadInterior` `4.04 kB` 独立动态懒加载）；
  - RTX 5060 `--gpu` 回归（`tests/verify_v2.py --gpu --only a2,a3,gameplay,a4`）**100% PASS**（`1m02s`，`leakFree=true`，0 控制台/页面/调试/请求错误）；
  - Chromium 实机验证 `window.__campusDebug.extensions.runtime.switchTo("scenario/one_more_try") -> switchTo("free")` 双向原子热切换成功（`epoch 2 -> 3`，0 报错，0 残留屏幕/球体/键盘栈）。

## V2 阶段二 · 模块 ④：鹿苑凉亭、海鸥翼主席台、三色看台与升旗台（提交 `650e5ce`）

- **架构构思与实景读图锚定**：
  - **CA Astra 6.3 medium**：输出 [V2_STAGE2_MODULE4_PLAN.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE4_PLAN.md)，确立 `pavilion_rostrum_modules.py` 倒角/扫掠/双曲面张拉膜架构、`livingWorld.ts` 三旗挂点高度（`14.73 / 16.43 / 14.73 m`）与鹿苑萤火虫盒、`deer` 四鹿自定义覆盖槽、`flag_terrace` / `deer_garden` 打卡契约及 `--cycles-closeup pavilion_rostrum` 四机位审片方案；
  - **实景读图锚定（`he xhigh`）**：输出 [V2_STAGE2_MODULE4_GROUNDING.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE4_GROUNDING.md)，对照实景纠正 17 处重大误差（鹿苑凉亭 24.5° 22 层重叠木瓦攒尖顶且无宝顶/无粗黑脊条、四柱花岗岩分缝与内凹木短柱、主席台实为 M 形双跨扇形钢桁架张拉膜棚、移除穿插北楼梯的 `dugout_1/2`、修复悬空 `3.1 m` 功放杆与断开扶手、楼梯/看台/升旗台全量降至 `<= 0.42 m` 可步行踢面、三色北看台分区与东白斜百叶围墙零缝隙）。
- **Blender 精雕实现与 100% Cycles 审片精修闭环（`he medium` + `minimax ds max`）**：
  - 新增 [pavilion_rostrum_modules.py](file:///D:/lsmxh/blender/generators/pavilion_rostrum_modules.py)，更新 [environment.py](file:///D:/lsmxh/blender/generators/environment.py)、[sports.py](file:///D:/lsmxh/blender/generators/sports.py)、[build_campus.py](file:///D:/lsmxh/blender/scripts/build_campus.py)、[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py)：
    - **鹿苑凉亭与花园**：单级倒角花岗岩基台（`0.16 m`）+ 4 根四层分缝花岗岩方柱与内凹深色木短柱 + 东西双侧石长凳（保留南北贯通视线）+ 梁下内凹 `鹿苑` 匾额与黑金书法楹联（`树深时见鹿 / 溪午不闻钟`）+ `40` 根精确收口零穿顶明椽 + 22 层重叠深杉木瓦四坡顶（`DECOR_DEER_PAVILION_CANOPY` 恢复投影）+ 连续曲径石板与 8 块青石汀步 + 暗青岩景石 + 零缝隙白斜百叶东围墙；保留 `deer` 覆盖槽并将回退四鹿重塑为有机体态/关节四肢/蹄足/白腹斑点/鹿角（俯首、迈步带角、卧姿、警觉幼鹿）；
    - **海鸥翼主席台与看台**：连续双曲面 cream-white PVDF 张拉膜棚（`DECOR_ROSTRUM_CANOPY_ROOF`）+ 三组铰接柱销头与防穿膜东挑三角空间钢桁架 + 扇形斜撑拱架 + 4 组 20° 外开真凹铝框蓝玻百叶窗 + 保留 `mat_rostrum_led` 框装 LED 横屏 + 深绯红真竖褶丝绒主席桌（独立 `mat_rostrum_velvet_red`）与 6 把实例椅 + 低雾度四面玻璃护栏（`mat_rostrum_glass_rail` / 螺栓立柱 / 爪件）+ U 形吊挂 +20° 俯角双低音功放箱与地面双杆线阵塔 + 双侧 18 级可步行混凝土楼梯（`0.191 m` 踢面 + 砖侧墙 + 连续扶手）+ 双侧 6 阶可步行三色看台（`0.34 m` 踢面、蓝→橄榄→枣红、齐后平台与 `bleacher_banner` 横幅）；
    - **升旗台**：三级倒角浅花岗岩台基（`0.225 / 0.225 / 0.28 m`）+ 凹槽背墙与翼墙 + 4 尊不穿插角墩与陶盆 + 螺栓法兰与锥形饰座不锈钢旗杆（杆顶锁死 **`[14.85, 16.55, 14.85]`**，严格对齐 `livingWorld.ts` 动态飘旗挂点 `[14.73, 16.43, 14.73]`）。
  - **Cycles 独立近景自审**（`--cycles-closeup pavilion_rostrum`，OPTIX GPU 1280×720 48 spp + OIDN，严格校验 8 包 GLB SHA-256 零变动）：5 张近景（`v2_s2m4_cycles_{pavilion_detail,rostrum_canopy,rostrum_truss,flagpole_dais,rostrum_bleachers}.png`）复核 **12/12 PASS**。
- **全链路构建与 RTX 5060 硬件加速 Playwright 全量验收**：
  - **Blender 八包审计**（[v2_s2m4_exports.json](file:///D:/lsmxh/screenshots/v2_s2m4_exports.json) **PASS**）：`campus_exterior.glb` **17.38 MiB**（`18,219,616 B`），展开面 **799,597**（模块 ④ 净增 **`+59,986` / `+70,000`**）；八包合计 **20.21 MiB**、总展开面 **856,390 / 1,500,000**（`57.1%`）；7 个室内 GLB 散列全部零变动，`images = 111` 零新增贴图。
  - **标准分包构建**（`npm run typecheck && npm run build && npm run verify:dist` **PASS**）：`dist/` 总计 **27.10 MiB**，入口 `148.9 KiB`，动态室内分块 `loadInterior` `3.9 KiB`。
  - **Playwright 提速与全量回归**（为 [verify_v2.py](file:///D:/lsmxh/tests/verify_v2.py) 新增 `--only` 分模块与 `--gpu` ANGLE D3D11 硬件加速选项，实测走 **`NVIDIA GeForce RTX 5060 Laptop GPU (Direct3D11)`**，耗时从 ~20 min 骤降至 **`2m24s` (`143.6 s`)**！）：
    - **[verify_v2_report.json](file:///D:/lsmxh/screenshots/verify_v2_report.json)：`315 / 315` 全部通过，0 失败**（Chromium `149.0.7827.55`，正常路径 `consoleErrors=[]`、`pageErrors=[]`、`debugErrorCount=0`、`failedRequests=[]`、`badResponses=[]`）；
    - 模块 ④ 专项全通：5 张 WebGL 近景（`v2_s2m4_web_{pavilion_detail,rostrum_canopy,rostrum_truss,flagpole_dais,rostrum_bleachers}.png`）、鹿苑南入基台/北出穿行/柱与长凳阻挡/`deer_garden` 打卡、主席台北南 18 级楼梯无跳直上 `4.34 m`、台面钢柱/东侧玻璃护栏阻挡、北南三色 6 阶看台无跳直上后平台 `2.94 m` 与后护栏阻挡、三级升旗台无跳直上 `1.63 m`/中杆阻挡/背墙阻挡/`flag_terrace` 打卡，以及黄昏时段无报错存活复原。

## V2 阶段二 · 模块 ③：北门实景重构、东侧红砖连廊与室外画展（提交 `ec2f389`）

- **架构构思与实景读图锚定**：
  - **CA Astra 6.3 medium**：输出 [V2_STAGE2_MODULE3_PLAN.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE3_PLAN.md)，确立 `backgate_corridor_modules.py` 共享母件、`CORRIDOR_EAST_SPINE` 加宽双柱轴（净宽 `3.28 m`）与五段避让方案、越界独立代理校验及 `--cycles-closeup back_gate_corridor` 审片方案；
  - **实景读图锚定（`he xhigh`）**：输出 [V2_STAGE2_MODULE3_GROUNDING.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE3_GROUNDING.md)，对照北门与连廊实景前置定位 15 处隐蔽隐患（移除与实景不符的北门蓝横梁、门卫室立砖女儿墙与西侧校徽牌方位纠偏、风雨连廊改名 `DECOR_BACK_GATE_CANOPY` 恢复投影、东廊压顶 10 端穿墙、5 条红砖横道穿柱、长椅/花盆堵口与 `(74.6, 22, 3.62)` 悬空摄像头）。
- **Blender 精雕实现与 100% Cycles 审片精修闭环（`he medium` + `he xhigh`）**：
  - 新增 [backgate_corridor_modules.py](file:///D:/lsmxh/blender/generators/backgate_corridor_modules.py)，更新 [environment.py](file:///D:/lsmxh/blender/generators/environment.py)、[build_campus.py](file:///D:/lsmxh/blender/scripts/build_campus.py)、[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py)：
    - **北门总成**：按实景改为敞空北门，重构东侧红砖门卫室（立砖女儿墙+滴水槽、`0.55 m` 挑檐与暖灯、`180 mm` 真凹门窗与室内纵深、西侧 4 隔柱拉丝钢校徽竖牌与蓝底白字 `6` 门牌、带雨罩公告箱、白 PVC 线管 + CC0 监控 + 投光灯）、5 台拉丝钢人脸闸机与 8 片 `««` 条纹透明翼板（4 条 `0.90 m` 净通道 + 平铺雨水箅子）、红 LED 机头 + 10 跨双排银色 X 格栅伸缩门与双轨、无缝红白 `+72°` 高抬道闸杆、落地暖赭校名巨石（`麓山梅溪湖实验中学` 9 字零漏射实嵌 + 宽化圆角花岗岩草岛沿）、4 枚花岗岩石球 + 条纹内步道，以及恢复投影的细钢风雨连廊（`COLLIDE_BACK_GATE_CANOPY` / `DECOR_BACK_GATE_CANOPY`，螺栓底板+咬合屋面+圆筒灯）；
    - **东侧五段红砖连廊与室外画展**：40 根倒角红砖柱（`45°` 导水花岗岩柱脚、`G22111` 巡检牌）、齐段防穿墙红砖檐梁与滴水槽石压顶、`115` 根实例椽子与 `20` 组圆筒灯系梁；5 条红砖横道齐止于 `X=72.05`，4 张长椅/8 盆绿植/路灯/鹿苑边树与原悬空监控（现固装于 `S3` 东北柱北面）全量纠偏；4 架斜腿松木 A 字画架（双叠拼角木框+白卡纸+铭牌+上夹双螺栓）配 `E_HALL` 西侧连续两排错落黄杨绿篱（`178` 株 CC0 实例）与 `273` 根 `0.15 m` 间距蓝灰钢护栏（为 `auditorium` 与 `art_studio` 预留 `3.0 m` 净门洞）。
  - **Cycles 独立近景自审**（`--cycles-closeup back_gate_corridor`，OPTIX GPU 1280×720 48 spp + OIDN，严格校验 8 包 GLB SHA-256 零变动）：4 张刷新近景（`v2_s2m3_cycles_{north_gate,stone_canopy,spine,gallery}.png`）经 `he xhigh` 逐项复核 **12/12 PASS**。
- **曲面碰撞脱粘物理修复与全链路实机验收（[fpsController.ts](file:///D:/lsmxh/src/player/fpsController.ts) + `he medium`）**：
  - 修复 `moveWithCollisions` 在斜曲面/外挑巨石（`COLLIDE_BACK_BOULDER`）背向撤离时产生反向弹推的通用物理缺陷：校验沿输入方向的带符号投影 `progressAlongDir`，拒绝反向弹入并在射线确认无遮挡时执行 `<= 4 cm` 安全脱粘，同时收紧台阶抬升正向校验。
  - **Blender 八包审计**（[v2_s2m3_exports.json](file:///D:/lsmxh/screenshots/v2_s2m3_exports.json) **PASS**）：`campus_exterior.glb` **15.04 MiB**（`15,766,224 B`），展开面 **739,611**（模块 ③ 净增 **`+17,376` / `+65,000`**，同时通过模块 ①②③ 全部历史闸值）；八包合计 **17.87 MiB**、总展开面 **796,404 / 1,500,000**；7 个室内 GLB 散列全部零变动。
  - **标准分包构建**（`npm run typecheck && npm run build && npm run verify:dist` **PASS**）：`dist/` 总计 **24.76 MiB**，入口 `148.9 KiB`，动态室内分块 `loadInterior` `3.9 KiB`。
  - **Playwright 全量浏览器验收**（Chromium 149.0.7827.55，[verify_v2_report.json](file:///D:/lsmxh/screenshots/verify_v2_report.json)）：
    - **285 / 285 全部通过，0 失败**（耗时 `1193.6 s`，正常路径 `consoleErrors=[]`、`pageErrors=[]`、`debugErrorCount=0`、`failedRequests=[]`、`badResponses=[]`）；
    - 模块 ③ 专项 **36 / 36 全通**：5 张 WebGL 近景（`v2_s2m3_web_{north_gate,stone_canopy,spine,gallery,back_inner}.png`）、5 段东廊三线净宽与实走（横漂 `0.000`）、`S3` 撞柱与跨间通行、报告厅与画室 `3.0 m` 门洞实走 `KeyE` 进出及回程点、北门内步道穿棚触发 `back_gate_boulder` 打卡、巨石停靠与干净后退（`80.732 -> 82.636`）、北边界 `88.950` 限位，以及越界独立代理扫掠（伸缩门/机头/门卫室/5 闸机/4 画架均阻挡，4 条人行闸道全通）。（无头 Chromium 为 SwiftShader 软件渲染，3–4 FPS，本机 RTX 5060 实机帧率未在本轮实测。）

## V2 阶段二 · 模块 ②：主校门与镜面水池精雕重构 + 2F–5F 贯通外廊热修（提交 `e20cb71`）

- **架构构思与实景读图锚定**：
  - **CA Astra 6.3 medium**：输出 [V2_STAGE2_MODULE2_PLAN.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE2_PLAN.md)，确立 `gate_pond_modules.py` 倒角/扫掠型材重构、`2F–5F` 外廊独立柱热修、闸机/伸缩门/门卫室独立隐藏碰撞壳契约、`+85,000` 展开面 / `≤ 16 MiB` 室外预算与 `--cycles-closeup gate_pond` 四机位独立审片方案；
  - **实景读图锚定（`he xhigh`）**：输出 [V2_STAGE2_MODULE2_GROUNDING.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE2_GROUNDING.md)，前置排查出 `CORRIDOR_PIER_TRIM` `2.28 m` 旧深度、东南围墙 `x=35.80` 穿插倾斜 4 号鳍片、4 号鳍片底部贴 `Z=0` 剪切梯形、弧岸三层结构与校训字嵌入深度要求。
- **核心建模实现、2F–5F 贯通外廊热修与 Cycles 近景自审闭环（cc ds + `he xhigh`）**：
  - **模块 ① 热修**（[buildings.py](file:///D:/lsmxh/blender/generators/buildings.py)、[teaching_modules.py](file:///D:/lsmxh/blender/generators/teaching_modules.py)）：按用户实图反馈将 `B2–B6` 2F–5F 外廊南侧 `2.23 m` 跨墙墩收缩为 `0.44 × 0.58 m` 独立红砖柱，同步收缩 `CORRIDOR_PIER_TRIM` 至 `0.63 m` 并裁齐栏杆底法兰，贯通全楼 9 跨 `1.65 m` 连续净廊（已在 Cycles 与 WebGL [v2_s2m1_web_b5_rail.png](file:///D:/lsmxh/screenshots/v2_s2m1_web_b5_rail.png) 双端确认）；
  - **模块 ② 建模**（新增 [gate_pond_modules.py](file:///D:/lsmxh/blender/generators/gate_pond_modules.py)，更新 [environment.py](file:///D:/lsmxh/blender/generators/environment.py)、[build_campus.py](file:///D:/lsmxh/blender/scripts/build_campus.py)、[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py)）：
    - 主校门：倒角校名石墙与滴水槽 + 真凹槽 `school_sign`、斜切西端圆鼓、嵌钢条深蓝碑柱、4 片倒角白鳍（4 号鳍 `+0.20 rad` 斜切平坐 `Z=0`，东南围墙起于 `x=36.25` 零穿插）、倒角花岗岩前花池与 **92 株错落 CC0 MASK 灌木**（最高 `0.5325 ≤ 0.54 m`）+ 5 盏洗墙灯；
    - 门卫室与机电：U 形敞开白色门卫室（顶檐滴水槽、透明橱窗与室内柜台/背墙纵深、4 隔柱黑金挂牌、CC0 空调与监控）、3 台拉丝钢人脸闸机（中心通道净宽 `1.66 m`）、红 LED 机头 + 14 柱 13 跨 X 格栅伸缩门（平铺钢轨）+ 4 根拉丝钢路桩，统一坐落于新建连续石材地坪（`z=0.004 m`）；
    - 镜面水池与校训石：45° 拼角倒角深玄武岩压顶池沿 + 内凹暖光灯带槽、抬升至 `z=0.058 m` 深板岩池底、精确 `z=0.09 m` 镜面水面（`228.0 m²`）、16 枚车削不锈钢微喷头（4 颗六角螺栓 + 16 边柔雾）、49 点扫掠双层弧形北岸与 3 盏照石灯、银灰雕塑校训石及 8 字深蓝 3D 浮雕书法（`≥ 6 mm` 实嵌零悬空）。
  - **Cycles 独立近景自审**（`--cycles-closeup gate_pond`，OPTIX GPU 1280×720 48 spp + OIDN，严格校验 8 包 GLB SHA-256 零变化）：4 张新近景（`v2_s2m2_cycles_{gate_sign,guard_turnstiles,pond_nozzle,motto_curb}.png`）+ 刷新后的 `v2_s2m1_cycles_b5_rail.png` 合计 **13/13 项检查全部 PASS**。
- **物理控制器根因修复与全链路实机验收（[fpsController.ts](file:///D:/lsmxh/src/player/fpsController.ts) + `he medium`）**：
  - 修复两处运行期物理回归：① `moveWithCollisions` 顶墙微渗（增加方向感知死区与背墙撤离射线安全脱粘 `<= 2.5 cm`，并收紧窄台基台阶误抬条件）；② 2–8 cm 路缘台阶 `grounded` 死区（消除 `0.004 m` 石材地坪上 `0.052 m` 南广场时的悬空判定）。
  - **Blender 八包审计**（[v2_s2m2_exports.json](file:///D:/lsmxh/screenshots/v2_s2m2_exports.json) **PASS**）：`campus_exterior.glb` **13.76 MiB**（`14,427,720 B`），展开面 **722,235**（模块 ② 净增 **`+28,608` / `+85,000`**）；八包合计 **16.60 MiB**、总展开面 **779,028 / 1,500,000**；7 个室内 GLB 散列全部零变动。
  - **标准分包构建**（`npm run typecheck && npm run build && npm run verify:dist` **PASS**）：`dist/` 总计 **23.49 MiB**，入口 `148.7 KiB`，动态室内分块 `loadInterior` `3.9 KiB`。
  - **Playwright 实机浏览器验收**（Chromium 149.0.7827.55，[verify_v2_report.json](file:///D:/lsmxh/screenshots/verify_v2_report.json)）：
    - 模块 ② 专项 **28 / 28 全部通过**（`gate_lane` 往返、`booth_bay`、`office` / `se_pier` / `gate_scissor` 停墙+贴墙保持+干净后退、`WATER` 无碰撞代理+水波 `changedFraction=0.16374`、池沿南北东西步行、`R` 复位 `SPAWN_MAIN`、`main_gate`/`motto_pond` 打卡与 5 张 WebGL 近景 + 黄昏时段复原）；
    - 全量回归 **248 / 249 通过**，正常路径 **0 控制台错误 / 0 页面错误 / 0 调试错误 / 0 失败请求**；唯一非模块 ② 偶发超时（`a4_race:canteen_requested_and_delayed`，冷页面动态导入 `loadInterior` 略超固定 `100 ms`）已将 `RACE_JS` 等待窗由 `100 ms` 调为 `350 ms` 并独立复测 A4 全部通过。（无头 Chromium 为 SwiftShader 软件渲染，2–6 FPS，本机 RTX 5060 实机帧率未在本轮实测。）

## V2 阶段二 · 模块 ①：五栋教学楼与麓山楼精雕重构（`B2–B6`，多模型协同）

- **架构构思与实景读图锚定**：
  - **CA Astra 6.3 medium**：输出 [V2_STAGE2_MODULE1_PLAN.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE1_PLAN.md)，确立 `arch_profiles.py` 倒角/放样型材库、`teaching_modules.py` 共享母件、`COLLIDE_<bid>_SHELL/_PORTAL/_PIERS/_DECK` + `COLLIDE_PROXY_*` + `GROUND_<bid>_HALL` + `INST_ARCH_*` 阴影/碰撞分离架构与 `--cycles-closeup teaching_facade` 四机位独立审片方案；
  - **读图锚定**：输出 [V2_STAGE2_MODULE1_GROUNDING.md](file:///D:/lsmxh/docs/V2_STAGE2_MODULE1_GROUNDING.md)，逐项量化 `220 mm` 真开洞窗与滴水线、2F–5F 实体外廊与栏杆五金、1F 格栅吊顶与木门、西侧金赭石门框玻璃护栏夹具及麓山楼 3D 竖纹石材/8×3 幕墙尺寸，并制定 12 项 Cycles 去“积木感”核对表。
- **核心建模实现与 Cycles 近景自审闭环（cc ds + 视觉审校）**：
  - 新增 [arch_profiles.py](file:///D:/lsmxh/blender/generators/arch_profiles.py)（`ArchMesh.solid` 强制倒角 + 面积加权法线 + 世界米制盒式 UV、`sweep` 轮廓放样与滴水凹槽、`reveal` 真开洞四壁、先绑材质槽后 `bm.to_mesh()` 彻底防索引归零）与 [teaching_modules.py](file:///D:/lsmxh/blender/generators/teaching_modules.py)（58 个共享 `INST_ARCH_*` 母件，实例化 **2,363** 次）；
  - 重构 [buildings.py](file:///D:/lsmxh/blender/generators/buildings.py) 中 `B2 麓行楼`、`B3 麓问楼`、`B4 麓学楼`、`B5 麓辩楼` 与 `B6 麓山楼`，彻底移除旧 `corridor_gallery` 平面贴片（0 节点/0 材质/0 贴图）；
  - 激活 [build_campus.py](file:///D:/lsmxh/blender/scripts/build_campus.py) `--cycles-closeup teaching_facade`（OPTIX GPU，1280×720，48 spp，AgX + OIDN 去噪，验证 GLB SHA-256 严格零变动），通过 Cycles 100% 近景自审定位并修复 4 项问题：① `ArchMesh.solid` 倒角重建面 UV 塌陷与 `extrude_z` 红砖 90° 竖旋；② B6 幕墙西侧 `extrude_y` `(x,z)` 反置导致的缺横档与东南角露头黑条；③ B6 5.3 m 透明大堂挖通内墙并补全水磨石地坪、白灰墙裙、内柱与吊顶灯带；④ 1F 隔墙穿出 2F 走廊地面的白块伪影，同时升级 20 根竖杆、顶扶手墙法兰、阳台立柱玻璃夹具与对齐西侧竖匾。12/12 项 Cycles 近景特写复拍全部 **PASS**。
- **全链路构建与实机浏览器验收（minimax ds high，[verify_v2.py](file:///D:/lsmxh/tests/verify_v2.py)）**：
  - **Blender 八包审计**（[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py) / [v2_s2m1_exports.json](file:///D:/lsmxh/screenshots/v2_s2m1_exports.json) **PASS**）：`campus_exterior.glb` **13.25 MiB**（反较阶段一缩减 `2.70 MiB`），展开面 **693,627**（增量 `+234,284`，低于 `+342,600` 预算上限）；八包合计 **16.08 MiB**、总展开面 **750,420 / 1,500,000**；7 个室内 GLB 散列全部零变动。
  - **标准分包构建**（`npm run typecheck && npm run build && npm run verify:dist` **PASS**）：`dist/` 总计 **22.97 MiB**，动态室内分块 `loadInterior` `3.9 KiB` 保持懒加载。
  - **Playwright 浏览器全量回归**（Chromium 149.0.7827.55，[verify_v2_report.json](file:///D:/lsmxh/screenshots/verify_v2_report.json)）：**216 / 216 通过，0 失败**（正常路径 `consoleErrors=[]`、`pageErrors=[]`、`debugErrorCount=0`、`failedRequests=[]`、`badResponses=[]`）；
    - 四栋教学楼（`B2–B5`）首层走廊双向通行 `22.0 / 22.0 m` 全畅通（B5 `±0.5 m` 88/88 步无阻挡），东端墙/北背墙/南红砖柱准确阻挡；B5 键盘实走入廊 14/14 采样 `grounded=true`、脚高稳定 `0.14 m`、`maxStepDz=0`、`maxStallRun=0`；
    - `B4` 教室门与 `B6` 接待室门实走 `KeyE` 进出与二次重进正常，`B6` 北墙阻挡测试保持通过；
    - 5 张 WebGL 近景对照图已落盘（`v2_s2m1_web_{b5_rail,b5_sill,b5_portal,b6_lobby,b5_walk}.png`，注：`b5_sill` 固定机位右侧被庭院实景树冠遮挡，左侧窗框滴水线可见，无遮挡特写见 Cycles 图）。（无头 Chromium 为 SwiftShader 软件渲染，1–8 FPS，本机 RTX 5060 实机帧率未在本轮实测。）

## V2 阶段一：分包懒加载架构、自定义高精覆盖槽与 CC0 实例化资产替换（提交 `2bb3541`）

- **分工与规范落地**：
  - **构思（CA Astra 6.3 medium）**：输出 [V2_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V2_UPGRADE_PLAN.md)，确立八包拆分、150 万展开面硬上限、`assets/custom_models/` 覆盖槽契约、Poly Haven CC0 缓存与实例化方案、RTX 5060 本地 Hunyuan3D 评估及阶段二/三接口预留。
  - **实景锚定与看图精修（Gemini Hydrogen XHigh）**：输出 [V2_VISUAL_GROUNDING.md](file:///D:/lsmxh/docs/V2_VISUAL_GROUNDING.md)，随后在实机截图复检中定位并根治 `mesh.materials.clear()` 在 `bm.to_mesh()` 后清空多材质槽索引的底层问题，完成树冠体积化与接地、五槽多材质倒角单车、象牙白键与乐谱钢琴、教室桌椅正向校准与透明表镜挂钟、接待室奶油扶手椅与 `1.60 m` 发财树校准，并通过 5 张 Cycles 32-sample 去噪近景特写自审。
  - **Workstream A 与 Playwright 验收（minimax ds high）**：更新 [AGENTS.md](file:///D:/lsmxh/AGENTS.md) V2 规范，重构 Vite 标准分包（`babylon-core` / `babylon-loaders` / 入口 + 动态 `loadInterior` 懒加载分块）、白名单复制与 [verify_dist.mjs](file:///D:/lsmxh/scripts/verify_dist.mjs)，实现室内异步事务（epoch 去重/取消/失败回滚/A→B 切换/零纹理探针泄漏）、`student_avatar.glb` 运行时自定义头像异步槽与 [verify_v2.py](file:///D:/lsmxh/tests/verify_v2.py) 全量验收。
  - **Workstream B（cc ds）**：落地 [fetch_cc0.py](file:///D:/lsmxh/blender/scripts/fetch_cc0.py) 拉取并 SHA-256 锁定 28 件 Poly Haven CC0 1k 资产（缓存至 `.cache/campus/`，登记于 [V2_ASSET_LICENSES.md](file:///D:/lsmxh/docs/V2_ASSET_LICENSES.md)）、[custom-models.json](file:///D:/lsmxh/data/custom-models.json) 7 槽位配置（`confucius` / `deer` / `lion` / `rockery` / `bicycle` / `piano` / `student_avatar`）与 [README.md](file:///D:/lsmxh/assets/custom_models/README.md) 投放指引、[prop_masters.py](file:///D:/lsmxh/blender/generators/prop_masters.py) 倒角母件、[asset_library.py](file:///D:/lsmxh/blender/generators/asset_library.py) 混成树/实例化/覆盖槽引擎、八包原子导出与 [verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py)。
- **实测验收数据（Blender 5.3.0 + Vite 6.4.6 + Chromium 149.0.7827.55）**：
  - **八包体积与展开面**（`verify_exports.py` PASS）：`campus_exterior.glb` **15.95 MiB**（459,343 展开面，68 个 `EXT_mesh_gpu_instancing` 批次 / 214 实例 + 32 共享网格）；7 个懒加载室内 GLB：`auditorium` 0.95 MiB、`office` 0.49 MiB、`classroom` 0.38 MiB、`dorm` 0.33 MiB、`canteen` 0.28 MiB、`art_studio` 0.23 MiB、`gym` 0.18 MiB；八包合计 **18.78 MiB**，总展开面 **516,136 / 1,500,000**（全部远低于硬上限）。
  - **标准分包构建**（`npm run typecheck && npm run build && npm run verify:dist` PASS）：`dist/` 总计 **25.67 MiB**；入口 `147.3 KiB`，`babylon-core` `4.91 MiB`，`babylon-loaders` `208.3 KiB`，动态室内模块 `loadInterior` `3.9 KiB`（未进入入口静态闭包）。
  - **Playwright 全量验收**（`tests/verify_v2.py` 100% PASS，报告 [verify_v2_report.json](file:///D:/lsmxh/screenshots/verify_v2_report.json)）：
    - 冷启动（`/` 与 `/campus/` 子路径）：首屏仅请求 `models/campus_exterior.glb`（7 次同源请求，0 室内/头像/外域请求），`instanceCount=1226`、`collisionProxyCount=199`、`activeTextureCount=138`、`avatarSource="procedural"`；
    - 7 个室内全部按需单包懒加载且 `grounded=true`；3 轮连续进出 `classroom` 计数完全归零（`collisionProxyCount=199`、`groundProxyCount: 1→0`、`activeTextureCount: 160→138`，`leakFree=true`）；
    - A4 竞态（延迟 `canteen` 被 `gym` 覆盖丢弃）、取消（加载 `dorm` 时退出/切视角）、404 失败与重试（`office`）全通过；
    - 正常路径错误：`consoleErrors=[]`、`pageErrors=[]`、`debugErrorCount=0`、`failedRequests=[]`、`badResponses=[]`。（无头 Chromium 为 SwiftShader 软件渲染，2–7 FPS，本地 RTX 5060 实机帧率未在本轮实测。）
- **本机 RTX 5060 本地 Hunyuan3D 评估结论**：
  - 实测配置：`NVIDIA GeForce RTX 5060 Laptop GPU`（8,151 MiB 显存，桌面开启时剩余 ~3,955 MiB），驱动 `616.56`，`Python 3.13.6` + `PyTorch 2.13.0+cu130`（CUDA 13.0），D 盘剩 `40.8 GB` / C 盘剩 `66.0 GB`。
  - 完整 `Hunyuan3D-2`（形状+纹理 12–16 GB 显存）在 8 GB 显存上会 OOM 且 Python 3.13 编译 `custom_rasterizer` 摩擦高；仅 `Hunyuan3D-2mini-Turbo` 仅形状（~5–6 GB，需清桌面腾显存 + 独立 Python 3.10/3.11 环境）具备可选试点价值；推荐优先用混元 3D Studio / HF Spaces / Tripo / VRoid 导出标准 GLB 直接投放入 `assets/custom_models/`。

## 第十九轮：航拍/后门实景与 4 段 2K 视频还原升级（提交 `196a2d7`）

- **素材提取与贴图**：
  - 从 `raw/` 新增 4 段 2K 微信视频（只读不改）提取 68 帧关键帧及 6 张总览拼图至 `references/video_frames/`（gitignored）；
  - 新增 `blender/scripts/gen_p19_textures.py` 生成 8 张程序化贴图（`bleacher_banner.png`、`confucius_plaque.png`、`honor_board.png`、`motto_vertical_blue.png`、`art_painting_a.png`、`art_painting_b.png`、`classroom_smartboard.png`、`classroom_motto_banner.png`）。
- **室外实景纠偏与新增景观**：
  - **教学楼屋顶花园与门框/连廊立面**（`buildings.py`、`sports.py`）：`B2–B6` 屋顶铺设十字石材步道、草坪与低矮灌木；`NW_COMPLEX` 东山墙补齐金赭石 U 形门框与玻璃护栏；`E_HALL` 西侧一楼更新为暖金赭石艺术展墙；西看台背板新增 **`做有理想 有本领 有担当`** 红金横幅，跑道西侧增设 2 座白色五人制小球门与双道并列跳远沙坑；
  - **真实北门 / 后门重构**（`environment.py`）：东侧红砖门卫室（蓝玻窗、不锈钢竖向校徽牌、监控摄像头）、西侧银色 X 格栅伸缩门与红白道闸、4 组紧凑不锈钢人脸识别闸机通道、暗钢风雨连廊，以及内侧草坪上的 **削平北面暖赭石校名巨石（`麓山梅溪湖实验中学`，`STXINGKA.TTF` 3D 浮雕书法，修正中段岩脊吞字，加大岩体至 `4.1×1.45×1.30 m` 并使用 `flatten_north_y` 对齐贴合）**；
  - **孔子像广场**（`[6.8, 6.5, 0.0]`，`campus-layout.json` / `environment.py`）：移至操场与 `麓学楼`/`麓问楼` 中间草坪，含同心黑白卵石圆盘、朱红方座与双面 `孔子` 铭牌、青铜孔子立像、展开白石书卷及东北角 `教师风采光荣榜` 蓝红宣传栏；
  - **`做豪迈的中国人` 校训柱与光荣榜**（`[55.5, -42.0, 0.0]`）：置于 `麓山楼` 与 `麓辩楼` 间草坪右侧（办公楼前视角），含蓝白校徽圆环柱、竖向 `做豪迈的中国人` 立柱与 `教师风采光荣榜`；
  - **东连廊室外画展**：沿 `E_HALL` 走廊西侧（`x=78.6`）摆放 3 座带框油画展架。
- **3 个全新可漫游室内空间**（`data/interiors.json`、`blender/generators/interiors.py`、`hud.ts`）：
  - **`art_studio`（美术画室）**：开放居中展廊通道 + 3×4 画架画凳 + 墙面油画挂展；
  - **`classroom`（标准教室）**：双块绿黑板、发光希沃白板、`学会生存 ★ 学会关心` 标语、挂钟、红门、藏青遮光窗帘及 5×4 蓝色课桌书堆；
  - **`office`（行政接待室）**：竖纹木饰格栅背景墙、山水挂画、胡桃木奶油扶手椅、茶几茶杯与多簇绿植；
  - 打卡地标扩展至 **10 处**（新增 `confucius_plaza` 与 `back_gate_boulder`，`打卡 0/10`）。
- **样式与细节修复**：修复 `src/style.css` 中 `.vp-pill` 提前闭合括号导致的 CSS 语法错误（恢复圆角毛玻璃胶囊样式，Vite/esbuild 零 CSS 警告），并修复北门巨石书法字中段嵌入岩脊问题。
- **验收数据**：
  - `assets/models/campus.glb`：**40 个网格，279,534 三角面（预算 < 300k），12,158,508 bytes（11.60 MiB）**；
  - 离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html`：**18,279,709 bytes（17.43 MiB）**（`JS=1.56 | GLB=14.53 | HDR=1.23 | Draco=0.10 MiB`）；
  - Playwright 验证：室内落地 `INT_art_studio`（`grounded=True, 1364 tris`）、`INT_classroom`（`grounded=True, 2396 tris`）、`INT_office`（`grounded=True, 746 tris`）；复测 `VP_PILL_STYLE: {'borderRadius': '999px', 'padding': '4px 10px 4px 4px', 'background': 'rgba(255, 255, 255, 0.56)'}`，**`P19_RECHECK_ERRORS: []`**，打卡触发 `2/10`；
  - `file://` 单文件直开实测（`p19_single_html.png`）：**`410 meshes / 573 drawCalls / 277,165 tris`，`EXT: []`，`ERR: []`**。（无头 Chromium 为 SwiftShader 软件渲染，2–6 FPS，本地 RTX 5060 帧率未实测。）

## 第十八轮：足球场踢球互动与第三人称右肩视角（提交 `b50a19f`）

- **足球场物理与互动系统**（`src/systems/football.ts`，零 GLB 增量）：
  - 程序化 512×256 经典黑白五边形皮纹足球（`BALL_RADIUS = 0.24 m`）、随高度缩放的接地阴影 disc 与脉冲金色定位环，速度驱动四元数翻滚；
  - 走近自动带球推踢（`Shift` 加速推进，并放入 `main.ts` 物理子步循环防低帧率穿模）；
  - 按 **`G`** 沿准星朝向射门 / **`Shift+G`** 大力抽射（含自然弧度与草屑尘雾）、按 **`B`** 随时将球重置回中圈开球点 `(-59, -12)`；
  - 精确对齐南北两座球门坐标（`gy = -46.4 / +22.4`，宽 `7.32 m`、高 `2.44 m`、深 `1.5 m`）：立柱与横梁弹性碰撞弹出提示 **`门柱！`**、球网阻尼缓冲、球场护栏回弹防滚丢；
  - 破门触发 **标准透明混合（`BLENDMODE_STANDARD`）金/红/蓝庆祝彩带**、顶部提示 **`进球 N · 北侧/南侧球门破门！`**、顶栏 **`进球 N`** 计数及 `2.4 s` 后自动回中圈开球。
- **音效、小地图与镜头优化**（`soundscape.ts`、`hud.ts`、`minimap.ts`、`style.css`、`fpsController.ts`、`debugApi.ts`）：
  - 新增零资源 Web Audio 踢球闷响、金属打柱声与进球三和弦欢呼（联动 `V` 静音开关）；
  - 小地图实时绘制黑白足球圆点；底部键位提示新增 **`G 踢球`**；第三人称弹簧臂微偏右肩 `+0.55 m` 避免角色挡住脚下足球与球门视线。
- **验收数据**：
  - `campus.glb` 零增量保持 **11.39 MiB / 213,965 tris**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.25 MiB**（`JS=1.56 | GLB=14.35 | HDR=1.23 | Draco=0.10 MiB`）；
  - Playwright 全链路实测：**`INIT_BALL: [-59,-12,1.188]`**, **`AFTER_KEY_G: y=3.744, vy=8.98`**, **`DRIBBLE: -10.8 -> -3.133 (+7.67m)`**, **`GOAL_STATE: score=1, northGoals=1, y=23.307, vy=-2.56`**, **`POST_TEST: x=-62.66, vy=-7.859`**, **`AFTER_KEY_B: [-59,-12,1.188]`**, **`P18_ERRORS: []`**；
  - `file://` 单文件直开实测：**`344 meshes / 524 drawCalls / 217,263 tris`，`EXT: []`，`ERR: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–3 FPS，本地 RTX 5060 未实测。）

## 第十七轮：全场景终轮视觉审校与物理射线根治（提交 `88117bb`）

- **外景天际线与环境收边**（`blender/generators/environment.py`、`materials.py`）：
  - 高层住宅底部的素色矩形裙房升级为带 **深灰台基、蓝玻商业橱窗带、节奏石材壁柱、挑出檐口帽** 的完整裙房立面；
  - 围墙外西/北/东三侧道路后方增设轻量化 **背景绿带林带**（`add_bg_tree()`，8 张透贴叶卡/株），消除校园边缘“悬空断层感”；
  - 远景岳麓山升级为 **双层错落远山**（新增偏青灰中景山麓 `mountain_mid` 与深蓝灰远山 `mountain_haze`），在上午/夕阳/黄昏时段均具备清晰层次；
  - 广场分类垃圾桶（`bin_blue` / `bin_green`）补齐混凝土底座、深色压盖与黑色投口细节。
- **四处室内细节精修与穿模清理**（`blender/generators/interiors.py`）：
  - **报告厅**：2 盏发光绿色 `EXIT` 安全出口灯从红色舞台侧幕移至真实白侧墙；立式黑钢琴补齐键盘台与黑白键、斜立谱架、黄铜踏板及琴凳腿；
  - **一楼食堂**：绿色 `EXIT` 指示灯抬高至窗楣上方（消除压窗重叠）；柱面壁扇升级为双层同心防护圈 + 四片蓝灰色斜角扇叶；
  - **二楼体育馆**：两尊红/蓝醒狮补齐金色双耳与额前绒饰；
  - **学生寝室**：4 张上下铺床头新增饱满白色枕头，微调深蓝被褥位置与长度，确保露出的浅色床单与枕头零穿模。
- **动态生机与镜头体验升级**（`src/systems/livingWorld.ts`、`main.ts`、`fpsController.ts`）：
  - 镜面水池与晨池睡莲加密扩至 14 片 + 5 朵粉色荷花（避开喷泉喷头），分布更均衡；
  - 新增黄昏时段专属 **`鹿苑花园` 飘飞暖金萤火虫粒子**（联动 `setMood()`，室内与低画质自动关闭）；
  - 第一/第三人称切换（`F` 键）新增平滑 `smoothstep` 弹簧臂过渡（`thirdBlend`）。
- **隐藏物理/地面 Bug 根治**（`src/world/loadCampus.ts`、`src/main.ts`、`data/interiors.json`）：
  - 实拍复测发现进入报告厅后角色会跌入 `z = 0` 台阶内部，且绕序未校正时部分 `COLLIDE_*` 平台（如 `NW_COMPLEX` `+1.10 m` 平台）射线会漏判；
  - 统一为 `COLLIDE`、`GROUND` 与 `INTERIOR_*_GROUND` 构建 **`det < 0` 绕序校正后的世界空间烘焙代理网格**（`result.probeMeshes`），并将报告厅出生点 `enterPos.z` 对齐至第 6 阶表面 `2.05 m`。
- **最终验收数据**：
  - `campus.glb`：**11.39 MiB（11,945,968 bytes）/ 213,965 三角面（预算 < 300k）**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html`：**17.25 MiB（18,086,666 bytes）**（`JS=1.55 | GLB=14.35 | HDR=1.23 | Draco=0.10 MiB`）；
  - Playwright 全部物理/高度/碰撞回归测试：**`NW64.8: [-46, 64.8, 1.1] True`**, **`FIELD: [-60, 0, 0.948] True`**, **`COURT: [-15, 0, 0.944] True`**, **`AUD_ENTER: [310, 253.8, 2.04] True`**, **`AUD_R3: [310, 257.4, 1.02] True`**, **`B6_COL: blocked=True (4.2932m)`**, **`FLIGHT_R_RESET: before=True -> afterR=False`**；
  - `file://` 单文件直开实测（`p17_single_html.png`）：**`344 meshes / 521 drawCalls / 213,965 tris`、`EXT: []`、`ERR: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–6 FPS，本地 RTX 5060 帧率未实测。）

## 第十六轮：主席台看台重构、实时飘旗、荷塘睡莲与立面补全（提交 `a9fd6c3`）

- **主席台与看台精修**（`blender/generators/sports.py`）：对照 `rostrum_canopy_front.webp` / `rostrum_canopy_wide.webp` 重建 11 根玻璃护栏立柱、红丝绒主席桌与白色讲台及 4 把座椅、两侧斜梯扶手与双道不锈钢栏杆、后看台竖杆防护栏、屋面纵向檩条；移除静态旗面保留 3 根旗杆与金球顶饰。
- **实时顶点动画飘旗 + 荷塘睡莲**（`src/systems/livingWorld.ts`）：
  - 在 3 根旗杆顶实时生成程序化 `DynamicTexture` 顶点波动旗帜（左白校徽旗 / 中五星红旗 / 右藏青金徽旗），固定靠杆边缘并修正五星红旗五星靠右旗杆侧（`cx = 210`）对齐真实旗杆方位；
  - 在 `镜面水池` 与 `晨池` 静水边缘布置 10 片浮水睡莲叶与 3 朵粉色荷花（`LIVING_LILY_PADS`）。
- **立面与后门配套补全**（`buildings.py`、`environment.py`）：`NW_COMPLEX` 东山墙补齐 `3×2` 凹窗、浅石腰线与雨水管；`E_HALL`（艺术馆·报告厅）补齐双道石材腰线与红砖壁柱；`北门门卫亭` 增设混凝土台基、藏青檐口饰带及红白道闸杆与机箱。
- **飞行视觉反馈**（`src/player/avatar.ts`）：仅在飞行状态（`flying === true`）于角色鞋底显示脉冲天蓝色风环（`AVATAR_FLIGHT_AURA`）。
- **构建与验收**：`build`、`build:single` 与 Playwright 多视角实拍（`p16_rostrum_detail.png`、`p16_waving_flags.png`、`p16_sunset_rostrum_flags.png`、`p16_pool_lilies.png`、`p16_pool_lilies_fly_aura.png`、`p16_back_gate_polish.png`、`p16_deer_garden_hall.png`）全部通过：**`P16_ERRORS: []`**，离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.18 MiB**（`SINGLE_HTML_P16: 341 / 511 drawCalls / 206,245 tris`, **`EXT: []`, `ERR: []`**）。（无头 Chromium 为 SwiftShader 软件渲染，2–4 FPS，本地 RTX 5060 未实测。）

## 第十五轮：第三人称漫游、双击空格起飞与场景精修（Gemini Helium）

- **第三人称校服学生角色**（`src/player/avatar.ts`）：按麓山梅溪湖实验中学蓝白校服（蓝白夹克、藏青白杠运动裤、白球鞋、藏青橙边双肩包与肩带圆肩）构建轻量关节角色与接地投影，支持行走/奔跑摆臂迈腿、起跳、飞行前倾悬停动画。
- **第三人称弹簧臂相机 + 双击空格起飞**（`src/player/fpsController.ts`、`hud.ts`、`style.css`、`main.ts`、`debugApi.ts`）：
  - `F` 键或顶栏 `一人称 / 第三人称` 胶囊切换视角，滚轮缩放距角（`2.2–9.0 m`），带射线防穿墙回弹与**房间/场地边界顶高钳制**（修复实拍发现的进入二楼体育馆时镜头退至墙外的问题）。
  - 双击 `Space`（`320 ms` 内）起飞 / 降落：`Space` 上升、`C` 下降、`Shift` 加速，落回地面自动切回步行；室内自动按 `roomSize.z - 2.0` 限高防穿顶；底部键位提示随状态联动切换。
- **场景继续精修**（`environment.py`、`buildings.py`）：移除遮挡 `B1` 寝室楼正门雨棚的庭院树（`53.0 / 61.0, 57.5`）、将教学楼 1F 走廊低模六边形盆栽升级为多簇阔叶植物、为 `NW_COMPLEX` 二楼雨棚补齐双侧斜拉钢杆。
- **构建与验收**：`campus.glb` **33 个合批网格，211,096 三角面，11.32 MB**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.17 MiB**；Playwright 实测真实键盘操作 **`perspective: 'third'`, `doubleTapFlyOn: True`, `flyPos: [16, 29.827, 28.599]`, `doubleTapFlyOff: False`**, `SINGLE_HTML: 338 / 487 drawCalls / 203,919 tris`, **`EXT: []`, `ERR: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–5 FPS，本地 RTX 5060 未实测。）

## 第十四轮微细节精细化打磨（提交 `9f36a41`）

- **教学楼 1F 敞开走廊精修**（`blender/generators/buildings.py`、`materials.py`）：
  - 新增 26 条实体深灰格栅吊顶肋板（配合 7 条纵向白色 LED 灯带）；
  - 左侧白墙增设教室蓝色门牌、红色消火栓柜、发光绿色 EXIT 指示灯与双格教室窗；
  - 走廊 `22 m` 远端改为玻璃双门楼梯间端景；右侧红砖结构柱补齐深灰柱础、3 组原木答疑课桌椅与绿植盆栽（还原 `supp_16.png`）；
  - 西侧入口外白墙补齐深色踢脚线与带框 **`教学楼楼层导视`** 导视板（`corridor_directory.png`）。
- **右侧红砖连廊精修**（`blender/generators/environment.py`）：全部砖柱新增深灰混凝土柱础，纵梁顶面加浅灰石材压顶，廊下补齐暖光嵌灯，东侧步道两侧增设 4 张木质长椅。
- **体育馆·食堂门牌与寝室楼细节**：新增 2 张高清藏青金边标牌贴图（`sign_gym_ext.png` / `sign_canteen_ext.png`，配实体深灰铝制背框）安装于二楼 **`室内体育馆`** 雨棚与一楼 **`学生食堂`** 雨棚；寝室楼阳台隔间补齐银色晾衣杆，一层门厅柱补柱础与门口成对花箱灌木。
- **构建与验收**：`campus.glb` **33 个合批网格，210,984 三角面，11.32 MB**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.17 MiB**；Playwright 5 视角实拍（`p14_corridor_inside.png`、`p14_luxing_portal_dir.png`、`p14_nw_signs.png`、`p14_east_pergola_details.png`、`p14_dorm_lobby.png`）：**`P14_ERRORS: []`**。（无头 Chromium 为 SwiftShader 软件渲染，2–5 FPS，本地 RTX 5060 未实测。）

## 第十三轮实景精修：教学楼西侧敞开可步行入口走廊与金赭石门框（提交 `b33891a`）

- **彻底移除教学楼 1F 错误门面**（`blender/generators/buildings.py`、`materials.py`）：据用户提供的 [supp_17.png](file:///D:/lsmxh/references/supplementary/supp_17.png)，移除 `B2–B5` 与 `B6` 北门框内原本封闭的蓝玻双开门、玻璃护栏、突兀白色雨棚与台阶。
- **真实挖通 `22 m` 深可步行一楼敞开走廊**（`COLLIDE_B2–B5`，Babylon 精确三角面碰撞可直接进入）：
  - 齐平浅灰水磨石瓷砖地面（同步避让 `concrete_dark` 勒脚防止地面凸起）；
  - 左侧亮白墙面与墙裙 + 4 扇红棕色木质教室门（`corridor_door_wood`，配深色门框、门窗、银把手与发光绿色安全出口灯）+ 教室窗；
  - 右侧红砖敞开结构柱（跳过首跨 `corridor_gallery` 封板与 `i=0` 护栏，采光通透）；
  - 顶部深灰格栅吊顶与 7 条纵向白色 LED 灯带，远端延伸感还原 `supp_17.png`。
- **暖金赭石门框内衬**（`portal_ochre`）：对照 `supp_14.png`、`teaching_wings_pond_dusk.jpg` 与 `supp_04.gif`，将全部教学楼巨型红砖 U 形门框内壁升级为暖金赭石色（仅 2F–5F 保留错层白色挑台与玻璃护栏）。
- **构建与验收**：`campus.glb` **33 个合批网格，206,348 三角面，11.22 MB**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.05 MiB**；Playwright 实拍 `p13_luxing_portal_walkin.png`、`p13_corridor_inside.png`、`p13_portals_west_lineup.png`、`p13_b6_portal_ochre.png`：**`P13_ERRORS: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–3 FPS，本地 RTX 5060 未实测。）

## 第十二轮实景纠偏：一楼双门、寝室楼住宅立面与连廊东移（提交 `7f14f0c`）

- **`NW_COMPLEX`（体育馆·食堂）楼下双门**（`blender/generators/buildings.py`、`data/interiors.json`）：新增 `_add_south_glass_door()`；在二楼楼梯平台正下方柱间与右侧一楼食堂雨棚下（`x = -44.0`）各建一扇带门套、中梃、亮子与银色拉手的双开玻璃大门，并对齐 `canteen` 门前暖金圆环至 `[-44.0, 64.6, 1.10]`。
- **`B1` 寝室楼独立重建**（`build_dorm_building()`、`data/buildings.json`、`build_campus.py`）：改为 `type: "dormitory"`，去除教学楼巨型西门框与公共外廊；按 `aerial_real_oblique.jpg` 与寝室实拍重构 6 层 12 开间独立内凹学生阳台（米白墙腔、透亮蓝玻推拉门与四边细铝框、局部藏青窗帘、竖杆金属栏杆、空调外机、红砖分户翼墙、贴墙竖向雨水管）、一层居中宿舍门厅与西侧辅门、以及屋顶电梯间与双排太阳能热水器阵列。
  - 实拍验收顺手修复两处 Bug：① `add_cylinder(..., 2.0)` 误传至 `rot_x` 导致雨水管斜倾 114.6° 且 5 倍重复生成（改为 `tile_size=2.0` 并移出楼层循环）；② 阳台玻璃门被实心 `metal_dark` 盒体遮挡（改为四边细框 + 玻璃外探）。
- **教学楼连廊迁至右侧（东端）**（`data/campus-layout.json`、`environment.py`）：据用户确认及 `corridor_pergola_walkway.webp`，移除教学楼左侧 `CORRIDOR_WEST_SPINE`（`x = 28.2`），迁至东侧步道 `CORRIDOR_EAST_SPINE`（`x = 74.6`，宽 `4.2 m`）；西侧教学楼入口彻底开阔，东侧 4 盏路灯移至 `x = 78.6` 避让柱网。
- **构建与验收**：`campus.glb` **33 个合批网格，205,148 三角面，11.18 MB**；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.03 MiB**；Playwright 实测 `p12_nw_two_floors_doors.png`、`p12_dorm_south.png`、`p12_dorm_west.png`、`p12_teaching_west_clear.png`、`p12_east_pergola_ground.png`、`p12_aerial.png`：**`ERRORS: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–4 FPS，本地 RTX 5060 未实测。）

## 第十一轮实景精修：NW_COMPLEX 室外楼梯重做（提交 `525c527`）

- 对照 `field_view_north_buildings.webp` 重做 `NW_COMPLEX` 南立面楼梯：20 级石材踏步、起始小平台、红砖阶梯托墙、轻量通透斜护栏、带双柱与安全护栏的顶部宽敞石材平台，以及居中对准二楼 `k=2` 开间的 `3.20 m` 宽玻璃双开大门与暖光雨棚；微调 `checkin.ts` 打卡金钻至 `[-51.5, 61.6, 0.9]`。

## 第十轮迭代：零 GLB 增量交互与校园生机（提交 `f8233a6`）

- **8 处校园地标打卡漫游**（`src/systems/checkin.ts`）：`主校门`、`校训石·镜面水池`、`麓山楼`、`鹿苑花园`、`艺术馆·报告厅`、`升旗台·足球场`、`晨池`、`体育馆·食堂`；未打卡点室外悬浮暖金菱形信标、小地图以金/绿点标识状态、`localStorage` 本地存档，触发顶部毛玻璃提示条（`top: 118px`，零 HUD 遮挡）及 `打卡 0/8` 计数。
- **点击小地图瞬移传送**（`src/ui/minimap.ts`、`src/main.ts`）：点击右上角校园地图任意位置即可自动贴地传送（`3.0 m` 向下射线自动适配 `0.0 m` / `+0.90 m` 操场高台 / `+1.10 m` 体育馆·食堂平台，实测 `[-46, 64.8]` 精准落于 `z = 1.10 m`）。
- **动态生机世界**（`src/systems/livingWorld.ts`）：`晨池` 水面下 5 条红/金/白动态游动摆尾锦鲤、北岸瀑布水雾与 `鹿苑花园` 飘落樱粉花瓣粒子（低画质与室内自动关闭）。
- **零外部资源环境音**（`src/systems/soundscape.ts`）：Web Audio API 实时合成柔和微风、清晨鸟鸣与随距离平滑增强的水池/瀑布潺潺声（`V` 键或 HUD `音效 · 开/关` 切换，默认静音，室内自动压低）。
- **交互 Bug 修复**：修复按 `E` 键进出室内绕过 `enterInterior`/`exitInterior` 导致 `ambientFx` / 区域徽章未同步的隐患。
- **构建与验收**：`campus.glb` 保持 **11.16 MB / 200,360 tris** 零增量；离线单文件 HTML `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **17.00 MiB**；Playwright 实测 `NW_TELEPORT: [-46, 64.8, 1.0997]`、`CHECKIN: 3/8`、`KEY_E_ENTER: canteen` / `KEY_E_EXIT: None`、`SINGLE_HTML_STATS: 285 / 381 drawCalls / 193,183 tris`、**`EXTERNAL_REQUESTS: []`、`ERRORS: []`**。（无头 Chromium 为 SwiftShader 软件渲染，1–5 FPS，本地 RTX 5060 帧率未实测。）

## 第九轮连续迭代：氛围生机、室内采光与交互打磨（提交 `921dba3`）

### 1. 远山天际线、后勤路配套与 4 处室内精修
- **远山天际线与高层腰线**：围墙外 `298–330 m` 处新增连绵蓝灰远山（岳麓山/梅溪湖轮廓），高层建筑补齐中腰饰带；北门东侧增设白色**门卫亭**，东/北环校后勤道两侧增设曲线双臂路灯。
- **报告厅**：新增舞台两侧暖金竖条壁灯、右侧木质演讲台与立杆麦克风、中央踏步通道黄铜扶手。
- **一楼食堂**：升级为带完整四边框分格的明亮**日光采光窗**，补齐餐桌纸巾盒/餐盘、壁挂空调与绿色安全出口指示灯。
- **二楼体育馆**：升级为带铝框分格的明亮**日光窄高窗**，二楼玻璃护栏补齐竖向钢立柱，将原拉伸记分牌替换为简洁清晰的红/蓝双区几何数码记分牌。
- **学生寝室**：阳台外补齐明亮天空背板，双层床增设薄荷浅色床垫边，左右床旁各配一张学生白色圆凳。

### 2. 动态氛围粒子、探索引导与性能指标修正
- 新增 `src/systems/ambientFx.ts`（零外部资源）：镜面水池中央 4 组喷头**微细喷泉水雾粒子**、中轴广场**微风浮尘粒子**（低画质与室内自动关闭），以及 4 处可进门建筑前的**脉冲暖金圆环门标**（同时修复 `sports.py` 北侧草坡穿入 `NW_COMPLEX` 台阶/无障碍坡道与东侧护栏挡坡道的接缝问题，并将 `canteen`/`gym` 门标准确置于 `+1.10 m` 平台门前：`[-46.0, 64.6, 1.10]` / `[-71.2, 64.8, 1.10]`）。
- `FpsController` 新增 **`Shift` 奔跑动态 FOV 反馈**（`1.0 → 1.055` 平滑过渡）；室内小地图精准定位至当前建筑门口；`DefaultRenderingPipeline` 室内自动降低 `bloomWeight`（`0.16 → 0.07`）防过曝。
- 修复 `main.ts` 调试统计 `drawCalls` 累计累加 Bug（改用 `fetchNewFrame()` 获取真实单帧数）。
- 更新 `hud.ts` 简介与底部 `E 进出室内` 键位提示。

### 3. 最新构建与浏览器验收数据
- `assets/models/campus.glb`：**33 个合批网格，200,360 三角面（预算 < 300k），11.16 MB（16-bit Draco 量化）**。
- `npm run build` / `npm run build:single`：通过（0 错误），离线单文件版 `release/麓山梅溪湖实验中学-3D校园漫游.html` 为 **16.99 MiB**。
- Playwright 10 视角实测（`p9_aerial_mountains.png`、`p9_sunset_mountains.png`、`p9_gate_fountain_fx.png`、`p9_door_beacon_gym.png` 重拍验收、`p9_rear_gate_booth.png`、`p9_east_road_lamps.png`、`p9_auditorium.png`、`p9_canteen.png`、`p9_gym.png`、`p9_dorm.png`）+ `file://` 单文件直开实测（`totalMeshes: 285`、`INTERIOR: 64`、单帧 `drawCalls: 356–391`）+ 高/低画质切换：**`EXTERNAL_REQUESTS: []`、`ERRORS: []`**。
- 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（1–5 FPS），本地 RTX 5060 帧率本次未实测。

## 第八轮：建筑功能定名、环校后勤马路/北门与 4 处可漫游室内空间（提交 `77de722`）

### 1. 正式楼名校正与环校马路/北门
- **楼栋正式定名**（同步至 `buildings.json`、`minimap.ts`、`zones.ts`）：`B1_NORTH_LONG` → **寝室楼**、`NW_COMPLEX` → **体育馆·食堂（1F 食堂 / 2F 体育馆）**、`E_HALL` → **艺术馆·报告厅（1F–2F 贯通报告厅）**；修复小地图标签双行排版，零溢出零重叠。
- **环校内部后勤马路与北门（后门）**：自办公楼东侧单车棚旁出发，贴东围墙内侧一路向北绕至寝室楼后方，直通体育馆·食堂（`maxX=-18`）与寝室楼（`minX=+24`）正中间后方北围墙（`x=[-3.5, +9.5], y=92`）的**北门**，含双侧混凝土路缘、白色虚线标线、砖柱门楼、白蓝伸缩门及双面 **`麓山梅溪湖实验中学 · 北门`** 铭牌。
- **隐藏 Bug 根因修复**：查实 `GROUND_CAMPUS` 包围盒宽约 `532 m`，Draco 默认 14-bit 位置量化步长约 `3.25 cm`，导致原 `1.2 cm` 高差的东侧环校沥青路与草坪产生 Z-fighting；提升至 **`export_draco_position_quantization=16`** 并抬高路面层级后彻底消除。

### 2. 四处可漫游室内空间（门前按 `E` 或点 HUD `室内漫游` 按钮进入，独立照明与墙体边界碰撞）
- **报告厅（艺术馆·报告厅 1F–2F）**：阶梯蓝灰地毯观众席、带校徽白色椅套座椅（藏青顶边）、红丝绒主桌、原木舞台与钢琴/合唱台、大屏 **“长沙市麓山梅溪湖实验中学鹿鸣合唱团”**（调深对比防过曝）、褶皱红幕布、斜折吊顶筒灯及带分格 2F 放映控制窗。
- **一楼食堂（体育馆·食堂 1F）**：浅灰高亮瓷砖地面、方格 LED 吊顶、6 扇红框黑底窗口菜单牌、后厨背墙与透明分隔玻璃挡板、不锈钢汤碗长桌、带辐射扇叶的柱面摇头扇及成排不锈钢餐桌椅。
- **二楼体育馆（体育馆·食堂 2F）**：浅枫木蓝线室内球场、吸音木格栅墙、醒目红字 **“更快  更高  更强”**、二楼玻璃护栏走道、蓝色伸缩看台、金边醒狮道具、挂壁玻璃篮筐及深色铝框窄高窗。
- **学生寝室（寝室楼 B1 标准四人间）**：松木双层床与爬梯、深蓝紫校徽被褥、暖灰双门衣柜、带 3 双运动鞋的松木鞋架、三折柔和深蓝窗帘与绑带、挂壁空调、阳台玻璃门及外望红砖楼背景。

### 3. 最新构建与浏览器验收数据
- `assets/models/campus.glb`：**33 个合批网格，196,292 三角面（预算 < 300k），11.12 MB（含 16-bit Draco 量化）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误）。
- `npm run build:single`：离线单文件版 `release/麓山梅溪湖实验中学-3D校园漫游.html` 已同步更新（**16.95 MiB**，零外部 CDN）。
- Playwright 两轮自迭代实测（`p8_aerial.png`、`p8_rear_road_gate.png`、`p8_east_service_road.png`、`p8_auditorium.png`、`p8_auditorium_back.png`、`p8_canteen.png`、`p8_gym.png`、`p8_dorm.png`）+ 进出室内状态校验（`AFTER_EXIT: None 教学楼群 / 连廊`）：**`EXTERNAL_REQUESTS: []`、`ERRORS: []`**。
- 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（1–5 FPS），本地 RTX 5060 帧率本次未重新实测。

## 第七轮质感飞跃与三项用户实景修正（提交 `635b4c7`）

### 1. 材质、植被、光影与离线 Draco 全面升级
- **11 套免费 CC0 Poly Haven 1K PBR 材质**（`Albedo + Normal + Roughness`，记录于 [ASSET_LICENSES.md](ASSET_LICENSES.md)）：红砖墙（`brick_warm`/`brick_dark`）、花岗岩广场（`paving_courtyard`）、红砖步道（`paving_red_brick`）、浅暖银灰石材（`stone_light`）、沥青（`asphalt`）、鲜绿草坪（`lawn`）、树皮（`bark`）、银灰花岗岩（`rock_grey`）、金黄赭丹霞砂岩（`danxia_rock`）与深木瓦（`pavilion_roof`）。
- **植物与假山重制**：2× 超采样原创 **6 张 RGBA 透贴叶片卡**（`leaf_camphor_a/b`、`leaf_maple_red`、`leaf_loropetalum`、`leaf_blossom_pink`、`leaf_canna`，`ALPHATEST` 双面透光 + 枝干分叉与顶端收细），彻底告别球体树与椭圆灌木；晨池与校训石全面改为程序化 fBM 雕刻岩石（移除残留光滑肉色石块），晨池跌水改为分裂柔化三层水帘与浪花。
- **HDRI 环境反射 + 后处理（仅高画质启用）**：接入 Poly Haven 晴天 `kloofendal_48d_partly_cloudy_puresky` 1K HDRI 驱动玻璃幕墙、水面与金属 IBL 反射（保留动态云层天空球）；接入 `SSAO2RenderingPipeline` 接触环境光遮蔽与 `DefaultRenderingPipeline`（Bloom/FXAA/锐化），并接入 `QualityManager` 高/低画质一键切换（低画质自动分离后处理保办公本流畅度）。
- **本地离线 Draco 压缩与零 CDN**：`build_campus.py` 启用 Draco level 6 压缩；拷贝本地 `assets/draco/` 解码器（`draco_wasm_wrapper_gltf.js` + `draco_decoder_gltf.wasm`），`build_single_html.mjs` 同步内联 gzip 压缩后的 HDRI 与 Draco 解码器，支持离线 `file://` 直接打开。

### 2. 三项用户实景修正
- **彻底消除水池与篮球场重叠**：将篮球场西移略收窄（`centerX: -15.2, width: 14.8, courtWidth: 13.4` → 东边缘 `-7.2`，西边缘距跑道留净距 `1.0 m`），镜面水池东移对齐校门（`center: [1.5, -64.0], size: [12.0, 19.0]` → 西压顶 `-4.88`），两者彻底分离，并同步修正东侧路灯/长椅/树木与 `zones.ts`。
- **取消“贴膜式”校训石**：移除矩形贴图板，将 `rock_grey` 调色为浅银灰天然花岗岩并凿平南向石面，用 `STXINGKA.TTF`（华文行楷）生成 **真实 3D 实体倒角雕刻汉字 `DECOR_MOTTO_TEXT`（“学会生存  学会关心”，深钴蓝色）** 直接嵌刻进岩石表面，同步缩小喷头雾团。
- **西侧运动区整体抬高 `+0.90 m`（半个身子）及草坪/石材缓坡过渡**：对照 `aerial_real_oblique.jpg` 放大核查，将田径场、足球场、主席台、旗台、篮球场、高杆灯及垃圾站整体抬升至 `Z = +0.90 m` 并浇筑密封实心台基；沿球场东缘修筑 **4.8 m 宽草坪缓坡（`y = -53.8..+54.6`）** 与 **5 条带路缘的灰石人行斜坡道**（`y = -49.0 / -22.5 / -5.5 / 19.5 / 42.5`，北端直通晨池），水池西侧段留出紧贴收边斜坡与南端石坡道，并在北/南/西三侧平滑收坡、同步抬升外围树木与宣传栏。

## 最新构建与浏览器验收数据

- `assets/models/campus.glb`：**25 个合批网格，184,032 三角面（预算 < 300k），9.10 MB（较上轮 16.00 MB 下降 43%！）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误）。
- `npm run build:single`：离线单文件版 `release/麓山梅溪湖实验中学-3D校园漫游.html` 已同步更新（**14.42 MiB**，含 JS + Draco GLB + 1K HDRI + 本地 Draco 解码器，零外部 CDN 请求）。
- Playwright 验收：`dist/` 10 视角 + 8 视角专项复测 + `file://` 单文件直开实测（`p7_aerial.png`、`p7_gate_b6_glass.png`、`p7_pond_boulder.png`、`p7_boulder_closeup.png`、`p7_dusk_pond.png`、`p7_terrace_slope.png`、`p7_wide_boulevard.png`、`p7_morning_pond.png`、`p7_deer_garden.png`、`p7_teaching_gallery.png`、`p7_rostrum.png`、`p7_sunset_aerial.png`、`p7_single_html_test.png`）及高/低画质切换（`low=low high=high`）：**`EXTERNAL_REQUESTS: []`、`ERRORS: []`**。
- 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（1–3 FPS），本地 RTX 5060 硬件帧率本次未重新实测。

## 第六轮全量照片等比例精修完成事项（提交 `ddeb579`，详见 `docs/PHOTO_AUDIT.md`）

- 逐张/逐帧审查 `references/` 全部 **33 份独立素材**（并 SHA-256 核验 `raw/` 19 份原图零缺失），生成 [PHOTO_AUDIT.md](PHOTO_AUDIT.md)。
- **`B2` 确认命名为“麓行楼”**（`supp_04.gif` 末帧蓝底牌匾放大清晰可读）：新增 `luxing_lou.png`，同步至 `materials.py`、`buildings.json`、`minimap.ts` 与 `zones.ts`。
- **教学楼西门框与 `B1` 层数校正**：门框内腔改为明亮暖米白墙面+错层退台白色挑板与玻璃栏杆+5 根白格栅；`B1` 按实景修正为 **6 层**（`floorHeight: 3.55 m`）。
- **艺体馆（`NW_COMPLEX`）比例重塑**：改为西高陡降→中谷→中高坡→东低翼的非对称折面屋顶（`[15.4, 9.6, 12.6, 8.6, 9.2]`），补齐南立面斜向室外大台阶并调整雨棚与屋顶天窗高程。
- **主席台、旗台与高杆灯**：主席台重做双翼上扬弧形白色张拉膜拱棚、4 组深蓝上悬窗分格与双柱线阵音响塔；旗台增加带竖缝低墙仪仗基座；4 角高杆灯升级为宽 8 灯头 LED 灯盘阵列。
- **主校门、镜面水池与门卫室**：门卫室重建为开放式 U 形白框雨棚（含玻璃值班室、黑金柱铭牌、屋顶外机与 3 组行人闸机）；校门最右侧增补第 4 片向右倾斜白鳍板；镜面水池北岸改为弧形深灰湿石坎+白色弧形压顶与多棱巨石。
- **晨池、鹿苑、连廊与树木**：晨池升级三层前移白沫跌水与草岸扇形美人蕉簇；鹿苑增至 4 只姿态各异梅花鹿（含低头吃草）、压缓加宽八层木瓦亭顶（约 24°）并补后侧黑长椅；连廊挑梁加厚至 `1.14 m` 并加密木格栅；绿带新栽树添加绿色三角木支撑架。

## 最新构建与浏览器验收数据

- 贴图：**36 张程序化贴图（5.19 MB）**。
- `assets/models/campus.glb`：**24 个合批网格，183,830 三角面（预算 < 300k），16.00 MB（预算 < 20 MB）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误，7.77s）。
- `npm run build:single`：离线单文件版 `release/麓山梅溪湖实验中学-3D校园漫游.html` 已同步更新（**11.31 MiB**）。
- Playwright 10 视角实测 + 2 视角精修复拍（`r6_gate_guard_fins.png`、`r6_pond_boulder.png`、`r6_nw_complex_b1.png`、`r6_rostrum_canopy.png`、`r6_field_flagpoles_masts.png`、`r6_portals_luxing.png`、`r6_morning_pond_3tier.png`、`r6_deer_garden.png`、`r6_pergola_boulevard.png`、`r6_aerial.png`）：控制台 / 页面 / 运行时错误 **`0 / 0 / 0`**（`ERRORS: []`）。
- 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（1–5 FPS），本地 RTX 5060 帧率本次未重新实测。

## 第五轮实景精修完成事项（提交 `fe03117`）

1. **麓山楼（办公楼）挑高一层与西侧主入口大门**：
   - `buildings.json` 新增 `groundFloorHeight: 5.3 m`（`floorHeight: 3.65 m`，总高 `19.9 m`），消除原一楼低矮压抑与“地下室”观感。
   - 高悬白色挑檐抬至 `5.3–5.98 m`（配檐下暖光筒灯），竖条纹白石墙仅自雨棚以上起建；其下改为通透落地蓝色玻璃主入口大厅、竖向铝框与不锈钢拉手，并给雨棚上方 2 台空调外机补齐底座、浅灰机身与白顶盖。
2. **全部教学楼西端入口开口**：
   - 在 `B1–B5` 及 `B6` 北侧红砖门框 bay 内统一新增 `_add_west_entrance_lobby()`：二级石阶、深色铝框凹入门厅、纯净 `glass_blue` 玻璃双开门（去除误用多层幕墙贴图的细条纹）、银色竖向门把手及带暖光灯带的白色雨棚，并移除冲突的 1F 小窗。
3. **教学楼一楼外廊护栏**：
   - 取消 `buildings.py` 中 `if f >= 1:` 限制，1F 南侧敞开式外廊同步配备 `0.24 m` 石材台基、深色金属横杆/竖杆通透护栏与绿植花盆。
4. **校门口牌匾右侧内外双单车棚**：
   - 移除原东配楼北侧旧棚，按 `campus-layout.json` 的 `landmarks.bikeSheds` 在主校门牌匾东侧围墙内（`52.5, -85.4`、`26×4.6 m`）与围墙外（`51.0, -92.1`、`22×3.2 m`）各建一座半透明采光顶单车棚与成排停放单车（补齐前叉、立管与后下叉），避开南侧外街行道树，接通南广场与麓山楼南侧步道并在小地图标注“单车棚”。
5. **鹿苑花园立体精细化**：
   - 新增 3D 起伏微地形草坡与嵌石、连续带路缘曲线石径及圆形汀步（抬高避让草坡）、双层台基八层叠木瓦攒尖方亭（含楹联、匾额、木面石凳与宝顶）、2 座石灯笼、圆润雕琢的 3 只梅花鹿（集中于中央草坪，含鹿角/耳/尾/白斑/蹄）及多层红枫与紧凑红花檵木/粉金花灌木群。

## 第五轮构建与浏览器验收数据（历史，`fe03117`）

- `assets/models/campus.glb`：**24 个合批网格，178,436 三角面（预算 < 300k），15.57 MB（预算 < 20 MB）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误，9.25s）。
- Playwright 7 视角实测 + 4 视角精修复拍（`fix_b6_lobby.png`、`fix_wing_entrances.png`、`fix_first_floor_rail.png`、`fix_bike_sheds_inner.png`、`fix_bike_sheds_outer.png`、`fix_deer_garden.png`、`fix_aerial_all.png`）：
  - 控制台错误 / 页面错误 / 运行时错误：**`0 / 0 / 0`**（`ERRORS: []`）。
  - 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（1–5 FPS）；本地 RTX 5060 帧率本次未重新实测。

## 第四轮空间校正完成事项（提交 `3bdaf81`）

1. **加宽西侧草坪林子与教学楼之间的林荫主干道**（响应“草坪林子和教学楼之间的道路还是太窄了”）：
   - 将东侧建筑群（麓山楼 `B6`、麓辩楼 `B5`、麓学楼 `B4`、麓问楼 `B3`、`B2`、`B1`、东配楼 `E_HALL`）、鹿苑花园（中心 `90, -32`）、东侧车棚（`92, 52.5`）、连廊（`x = 28.2`）及东/东北远景高楼整体向东平移 **`+8.0 m`**；同步扩展 `playable.maxX: 113`、`fence.maxX: 116`、`groundExtent.maxX: 272` 及小地图 `MAP_MAX_X: 120`。
   - 绿带树木与斜向园路收束在 `x <= 10.2`、晨池紧邻篮球场右侧（中心 `5.0, 45.5`），形成路灯（`x = 12.2`）到教学楼西端门框（`x = 20.8`）之间约 **8.6 m 净宽**、铺装总宽 `12.7 m` 的开阔林荫主干道（并新增区域徽章 **“林荫主干道”**）；主入口镜面水池至麓山楼玻璃幕墙之间扩至约 **14.7 m**。
2. **主校门与庭院细节对齐修正**：
   - 将 `mainGate.signWallCenter` 调至 `[20.5, -88.2]`、`openingXRange` 扩至 `[-11.5, 9.2]`，使银色 X 菱形电动伸缩门末段（`x = 7.6`）与斜置白圆柱无缝衔接，消除原 2.7 m 缺口。
   - 南广场宣传栏移至 `(21.0, -75.8)`，避开出生点（`13.5, -83.0`）直视水池与林荫道的视线。
   - 庭院 4 组长椅与分类垃圾桶移至 `x = 23.4`（`y = -52.0, -39.5, -15.5, 9.2`），避开 `x = 26.46` 处的连廊砖柱并远离步道中央。

## 第四轮构建与浏览器验收数据（历史，`3bdaf81`）

- 贴图：35 张程序化贴图（共 **5.10 MB**）。
- `assets/models/campus.glb`：**24 个合批网格，160,268 三角面（预算 < 300k），14.44 MB（预算 < 20 MB）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误，10.01s）。
- Playwright 9 视角实测（`rev_aerial.png`、`rev_gate_front.png`、`rev_spawn_boulevard.png`、`rev_pond_boulder.png`、`rev_wide_boulevard.png`、`rev_deer_garden.png`、`rev_morning_pond.png`、`rev_teaching_gallery.png`、`rev_courtyard_no_shed.png`）：
  - 控制台错误 / 页面错误 / 运行时错误：**`0 / 0 / 0`**（`ERRORS: []`）。
  - 区域识别：`[16.5, -35]` 正确识别为 **`林荫主干道`**。
  - 通行与碰撞：沿林荫主干道 `[16.5, -35] → [16.5, -10]` 25 m 无阻畅行（`blocked: false`）；向麓辩楼南墙 `[47, -42] → [47, -30]` 行进准确拦停于 `y = -38.152`（`blocked: true`）。
  - 性能说明：无头 Chromium 使用 SwiftShader 软件渲染（0.7–7 FPS）；此前用户本地浏览器截图 `supp_05.png` 显示 RTX 5060 实机达 **240 FPS**（本次未重新在本地 GPU 浏览器复测帧率）。

## 第三轮实景纠偏完成事项（提交 `f639d7c`，全部对照 `references/supplementary/`）

1. **正式楼栋命名与竖排蓝色牌匾**：
   - `B6` = **麓山楼（办公楼）**，`B5` = **麓辩楼**，`B4` = **麓学楼**，`B3` = **麓问楼**（已挂载竖排蓝色金属牌匾并同步至 `buildings.json`、小地图与区域徽章）。
2. **东配楼南侧（`82, -32`）改建为“鹿苑花园”**（移除误置池塘，依据 `supp_01.webp` / `supp_03.gif`）：
   - 四柱浅石方亭配深木瓦攒尖顶、黑色楹联与内置石凳、曲线灰石步道与汀步、3 只橘白斑点梅花鹿雕塑、红花檵木/红枫/花灌木与东侧白色斜向百叶围栏。
3. **晨池/沉池（`6.5, 45.5`）移至最北侧最后一个篮球场右侧树林旁**（依据 `aerial_real_oblique.jpg` / `supp_04.gif`）：
   - 丹霞黄红砂岩假山叠石、跌水瀑布、曲线石岸、池中锦鲤与周边绿植。
4. **主校门镜面水池（`-1.0, -64.0`）、门卫室与伸缩闸门**（依据 `supp_14.png` / `supp_15.png` / `supp_02.gif`）：
   - 水池西移正对银色 X 菱形伸缩闸门，改为低平深灰玄武岩压顶与微细喷头水珠（取消凸出大白墙与粗锥水柱），与左右道路材质自然衔接。
   - 北岸立花岗岩景石，蓝色铭文 **“学会生存 学会关心”**。
   - 伸缩闸门西侧增设白色方框门卫室；麓山楼西立面升级为竖条纹白石墙并在低层雨棚上增加双空调外机。
5. **结构移除与迁位**：
   - 移除东侧**二层玻璃空中连廊**（仅保留地面一层敞开红砖连廊，`supp_06.png`）。
   - 移除办公楼与教学楼之间的**红砖小平房**（`supp_12.png`）。
   - 将“做豪迈的中国人”移出 B1 寝室楼下，暂置于西南角外侧绿地边（`supp_07.png`）。
   - 将**升旗台与五星红旗**迁至**南侧球门正后方**（`(-59.0, -52.5)`，面向北侧球场，主席台在西侧，`supp_10.png` / `field_flagpoles_sunset.webp`）。
6. **高差与退距**：
   - **艺体馆/食堂**后退至 `y = 77.5` 并抬高 **+1.1 m** 挡土台基，设 5 阶中央混凝土踏步、东侧无障碍斜坡与安全护栏（`supp_08.png`）。
7. **教学楼南侧外立面重做**（依据 `supp_16.png` / `supp_17.png`）：
   - 改为敞开式白色明亮外廊（红砖结构立柱、纤细白楼板、黑色铁艺竖杆通透护栏、栏杆盆栽、走廊吊顶灯带、教室木门窗及橙木课桌剪影）；庭院红砖步道增加浅石路缘并替换方块灌木为有机分层花灌木；垃圾站升级为横纹金属卷帘门。

## 第三轮构建与浏览器验收数据（历史，`f639d7c`）

- 贴图：35 张程序化贴图（共 **5.10 MB**）。
- `assets/models/campus.glb`：**24 个合批网格，160,208 三角面（预算 < 300k），14.44 MB（预算 < 20 MB）**。
- `npm run build`：`tsc --noEmit && vite build` 通过（0 错误，8.92s）。
- Playwright 10 视角实测（`rev_*.png`）：控制台错误 / 页面错误 / 运行时错误 **`0 / 0 / 0`**；用户本地浏览器截图 `supp_05.png` 显示 RTX 5060 实机运行达 **240 FPS**。

## 历史里程碑

- **MVP 基础版（提交 `c5e9b19`）**：Phase 0–5 全流程落地、8 视角实机截图、碰撞与 WASD 实测 0 报错。
- **第二轮细节增强与氛围升级**：
  - **27 张程序化贴图（仅 4.56 MB）**：新增红砖/地砖/石材切线空间法线贴图（`*_n.png`）、B6 幕墙 4 层室内灯带贴图（`curtain_b6.png`，1:1 层高对齐横梁）、五星红旗（`flag_china.png`）、红框篮球篮板（`backboard.png`）、校园宣传栏（`notice_board.png`）、校训墙“做豪迈的中国人”（`motto_wall.png`，源自 `campus_brochure_collage.webp`）、光伏板（`solar_panel.png`）与冷暖双色远景高楼立面。
  - **建筑/运动场/景观细节**：教学楼屋顶太阳能阵列与护栏、空调外机百叶、入口双阶与玻璃双开大门+檐灯、西门框暖光顶灯与侧窗；艺体馆木格栅、西南坡道与屋顶天窗；足球场角旗、替补席雨棚、跳远沙坑与助跑道；主席台挂式/立柱音响与扶手；篮板红框贴图、篮网与高杆灯；五星红旗与升旗台角柱花箱；分叉树干+5 团深浅层次树冠+广场石质树池、开花灌木、双臂路灯与庭院矮灯、校门伸缩闸门与防撞石柱、北移车棚（`84, 52.5`）、分类垃圾桶、阶梯式冷暖远景高楼群。
  - **用户实景校正（全部完成并写入 `campus-layout.json` / 小地图 / 区域标识）**：
    1. **东配楼南侧假山配池塘（`82, -32`）**：16 边自然曲线池塘、叠石海岸线、多层石灰岩假山、跌水瀑布、曲折石板汀步桥、锦鲤、石灯笼与花灌木。
    2. **主入口镜面水池精细化（`6.5, -63`）**：双层石材压顶与内侧湿面玄武岩池壁、暗色池底、水下线性暖光灯带、12 组不锈钢喷头底座与光环+轻盈半透明水柱水花、睡莲浮叶、南侧阶梯式观景边与角柱花箱。
    3. **左上角垃圾站（`-101, 53.5`）**：红砖平房深灰屋顶、混凝土作业平台、双扇灰卷帘门、百叶通风窗及分类垃圾桶组。
  - **网页端氛围与交互升级（委派 DeepSeek V4.1 Flash 1214 + 主控微调）**：
    - `src/systems/atmosphere.ts`：三时段光照预设（`T` 键切换：`上午` / `夕阳` / `黄昏`），联动天空云层、太阳盘与 Mie 光晕、黄昏星点、方向光/环境光/雾效、路灯/LED/幕墙自发光及水面色调。
    - `src/engine/createScene.ts`：FBM 动态云层、太阳盘与黄昏星点天空着色器。
    - `src/world/loadCampus.ts`：256×256 滚动法线波纹水面（`alpha: 0.78`，保留 clearCoat/fresnel，无昂贵 MirrorTexture），纹理各向异性过滤（高 4 / 低 1）。
    - `src/world/zones.ts`：实时所在区域识别（含“假山池塘”、“垃圾站”、“室外篮球场”优先级修正）。
    - `src/ui/hud.ts` / `minimap.ts` / `style.css`：新增区域徽章、时段切换胶囊、`H` 键隐藏界面（电影截图模式），小地图新增“假山池塘”与“垃圾站”标注。

## 实际测试结果

- **Blender 5.3 导出**：`assets/models/campus.glb` — **24 个合批网格，159,642 三角面（预算 < 300k），13.69 MB（预算 < 20 MB）**。
- **`npm run build`**：`tsc --noEmit && vite build` 通过（0 错误，8.72s）。
- **Playwright 真实浏览器验收**（`tests/verify_campus.py` 14 视角 + `recheck4.py` 4 视角复检）：
  - 控制台错误 / 页面错误 / 运行时错误：**0 / 0 / 0**。
  - 碰撞与 WASD 实测通过（B5 南墙准确拦停于 `y = -38.253`）。
  - 性能说明：无头 Chromium SwiftShader 软件渲染为 1–6 FPS；本地真实 RTX 5060 硬件帧率尚未直接实测。

## 可查看的截图（`screenshots/`）

- 本轮新增/更新：`game_rockery_pond.png`、`game_garbage_station.png`、`game_pond_wings.png`、`game_sunset_field.png`、`game_sunset_aerial_clean.png`、`game_dusk_pond.png`、`game_dusk_gate.png`、`game_aerial.png`、`game_gate_front.png`、`game_basketball.png`、`game_fps_spawn.png`、`game_field.png`。
- Blender 校验图：`blender_aerial.png`、`blender_gate_pond.png`、`blender_pond_wings.png`、`blender_courtyard.png`、`blender_field.png`、`blender_basketball.png`。

## 2026-12-23 路线 A 样板验收

基线 1169449，测试时工作区同时含并行 HUD 改动。已完成 33³ LUT、镜面池近景反射、地面与 22 个建筑部件的 Cycles 遮蔽烘焙。RTX 5060 Laptop OPTIX 64 样本烘焙 62.6 秒。室外源包 18.72 MiB，压缩后 6.38 MiB，部署共 15.00 MiB。部署室外 SHA-256 为 715B07E07A0B70F8AD7CCAEB8E2E037BF25A66680AC30649A1BA0EF1DCFEE84E。

导出审计、类型检查、构建、verify:dist 与 Chromium 149.0.7827.55 GPU 回归 315/315 通过。报告 screenshots/verify_v2_report.json，实机近景 screenshots/v2_s2m2_web_pond_dusk.png。运行 npm run preview 后访问终端列出的本机地址。无阻塞。仍需单独测量反射开启后的帧时和低端机表现，再决定扩大覆盖范围。

## 2026-12-23 镜面池性能复测

在 81cd2aa 基础上加入反射视锥剔除和缓存。静止时每 30 帧更新天空，小幅移动至少间隔 28 ms，较大位移、快速转向、投影或曝光变化立即刷新。主画面水波保持逐帧更新。取舍是慢速移动时倒影可能落后主画面一帧。

运行 python tests/bench_pond.py，RTX 5060 Laptop D3D11，Chromium 149.0.7827.55，1280×720 高画质，预热 60 帧后采样 120 帧。水池静止平均绘制从 1705 降到 773 次，横移 983 次，出生点 945 次，鸟瞰 1023 次。独立复测四个机位均为 60 FPS，p95 为 16.7–16.8 ms。测试包含并行 UI 工作区，入口 SHA-256 为 10855e85197e48526877504018c8361d266033621351e722a47bd5a1afd632ce，室外包同上。构建、verify:dist 和 --gpu --only s2m2 专项 38/38 通过。未做低端机验证。

## 2026-12-23 室外主墙和地面烘焙扩展完成

基线 474b021，RTX 5060 Laptop OPTIX 64 样本，139.4 秒。34 个建筑部件及室外地面已接入。部署室外 6.98 MiB，整站 15.61 MiB。导出审计、构建、verify:dist、GPU 教学楼与校门专项 84/84 通过。运行 npm run preview 查看。未复测全量和低端设备，后续可继续处理走廊内部偏平的明暗。

同一运行时下仅替换 GLB，Chromium 149.0.7827.55、RTX 5060 Laptop D3D11、1280×720。screenshots/lightmap_b2_before.png 与 lightmap_b2_after.png 使用 [14,37,2.8] 朝 [25,40,5]，lightmap_b3_before.png 与 lightmap_b3_after.png 使用 [17,14.5,1.7] 朝 [26,14.5,2.7]。部署 GLB SHA-256 从 715b07e07a0b70f8ad7ccaeb8e2e037bf25a66680ac30649a1ba0ef1dcfee84e 变为 99ce5f4bcd78a58332e06959433506065f1b38ec63935760d7e81c7b05c617a0。

## 2026-12-23 彩色 GI 室外管线

已打通 Cycles 到 Babylon RGB 光照贴图，34 个建筑部件和 17 个地面网格。RTX 5060 Laptop OptiX 64 样本烘焙 146.8 秒。源包 18.80 MiB，部署室外 6.80 MiB，整站 15.42 MiB。导出审计、类型检查、构建、verify:dist、verify_rgb_lightmaps.py 和 verify_v2.py --gpu 315/315 通过。实机对照和散列见 DECISIONS.md，运行 npm run preview 查看。七个独立室内包仍沿用原照明，未验证移动端帧时。暂无阻塞。

## 2026-12-23 路线 A 二期：7 室内完整彩色 GI Lightmap + 室外通透日光/水池倒影修复/校园生活感

- **7 个可进入室内全部接入 Cycles OPTIX 彩色 GI Lightmap**（`blender/scripts/bake_interior_lightmaps.py` + `scripts/pack_interior_lightmaps.mjs`）：96–144 采样 + 平滑滤波，RTX 5060 总耗时 68s；`auditorium` 1536²、`canteen/gym/dorm/art_studio/classroom/office` 1024²，均以 `interior-rgb-v1` 嵌入 `occlusionTexture (texCoord=1)`，保留原始材质名兼容 `ScreenBus`；Draco-16 压缩后 7 室内合计 `2.12 MiB`（全站 `dist/` `16.52 MiB`）。
- **室外通透日光 + 水池倒影定位修复 + 喷泉微雾精修**：修复 `daylight.ts` 中因南北双池合并包围盒导致主校门出生点倒影关闭的 bug，拆分跟踪南镜面水池（`z=0.09`）与北晨池（`z=0.12`）；升级 33³ 通透日光 LUT、晴朗蓝天积云、强阳光/冷天光阴影反差与 `campusIrradiance.ts` 彩色反弹增益；替换 `ambientFx.ts` 喷泉大圆泡为细腻微雾水滴。
- **硬件实例化校园生活感**（`src/systems/livingWorld.ts`）：新增 15 名圆润造型麓山校服步行/操场慢跑学生及 14 辆校外南大道停靠车辆（均带地面接触阴影、低绘制开销，进室内自动隐藏）。
- **实测验收**（Chromium 149.0.7827.55、RTX 5060 Laptop D3D11、1280×720）：
  - `verify_exports.py`: PASS (`8/8`, `expandedTris=856,390/1,500,000`)
  - `typecheck` + `build` + `verify:dist` + `verify_rgb_lightmaps.py`（室外 + 7 室内源包与部署包）: 全部 PASS
  - `verify_v2.py --gpu`: 314/315 + `s2m2` 专项复测 **38/38 PASS**（0 控制台/页面/请求错误）
  - `bench_pond.py`: `pond 60 FPS` (`drawsMean 777`)、`walking 58.5 FPS` (`907`)、`gate 60 FPS` (`974`)、`aerial 60 FPS` (`1033`)
  - V3 切片 1/2 (`verify_v3_slice1.py`, `verify_v3_slice2.py`): 全部 PASS（零纹理泄漏）

## 2026-12-23 路线 A 三期（Phase 3）：去塑料解剖级人物、多层玻璃折跑楼梯间、梅溪湖天际线与香樟微风

- **角色分工执行**：审美与方案架构（`Gemini Carbon (High)`）→ 双工作流并行实施（`Gemini Helium (XHigh)`）→ 独立全量验收（`Gemini Helium (Medium)`）→ `Gemini Carbon (High)` 13/13 张高分实机截图终审签发 **`PASS`**。
- **去塑料感校园人物**（`src/player/studentCharacterKit.ts`、`src/player/avatar.ts`、`src/systems/livingWorld.ts`）：7.3 头身超椭圆解剖曲面 + 1024² 哑光麓山校服 PBR 图集（`roughness≈0.88` + 棉涤微纹法线 + `sheen` 漫散射）、3D 扫掠腋下闭环书包带与外袋琥珀拉链、独立盆骨衔接与双段屈膝/屈肘自然步态；15 名硬件实例化 NPC 仅 19 Draw Calls，全角色合计 58.8k 面；保留 `student_avatar.glb` 自定义覆盖槽。
- **多层建筑真实折跑楼梯间**（`blender/generators/{teaching_modules,buildings,materials}.py`）：为 `B6 麓山楼`、`B2–B5 教学楼` 与 `B1 寝室楼` 新增 125 个共享楼梯间实例（`40,258` 展开面，含折跑踏步、休息平台、不锈钢扶手、高透落地玻璃、暖白洗墙 `mat_stair_shaft_wall` 与加宽吸顶 LED 灯带、屋顶机房），零侵入 1F 走廊与门触发点。
- **梅溪湖天际线、3 层远山环、受光大香樟与 GPU 微风**（`blender/generators/{environment,asset_library}.py`、`src/systems/foliageWind.ts`）：22 栋带城市偏角的多样化幕墙/退台高楼群（黄昏启用 `albedoTexture` 窗格万家灯火）+ 3 层 72 段外推深林远山环（`204–405 m` 零穿模）+ 20+ 株树干居中大香樟与零 Draw Call GPU 顶点微风（树冠 55%–76% 像素摆动、静态墙地 0.00%）。
- **最终验收数据**：`verify_exports.py` PASS（8/8 包，`expandedTris=903,727/1,500,000`，7 室内 SHA-256 零变动）、`typecheck` / `build` / `verify:dist` PASS（室外 Draco-16 `7.13 MiB`，整站 `16.99 MiB`）、`verify_rgb_lightmaps.py` PASS、四实机机位 `60.0 FPS` (`p95 16.7~16.8ms`)、V3 切片 1/2 全 PASS、正常路径 0 错误 / 0 着色器告警。
