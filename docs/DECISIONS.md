# 技术决策与空间假设（DECISIONS.md）

## 2026-12-30 · V4.4 同型楼与踏面采样

楼号与内部 ID 顺序相反，按 [楼栋清单](../data/v4/wings.json)加载对应建筑参数，在母场景中逐栋检查锚点。每栋输出独立补丁，按楼栋和楼层选择桌椅包。合并时从正式室外包重新开始，保留原有桥面与烘焙 UV。单栋回退无需改动其他楼。树冠越界按实例顶点投影调整，仅影响独立试玩包。

帧间隔超过跨过一级踏面的时间时，画面抽样可能漏级。验收同时记录渲染帧和控制器分步落脚点。只有着地且在踏面范围和高度容差内的真实坐标才计入，保留两种记录各自未覆盖的踏面。正常游玩不注册采样回调。见 [复现与范围](V44_WINGS.md)。

## 2026-12-30 · V4.3 首帧、贴墙与教室加载

进入按钮等待主相机在同一帧画出地面和实体。首帧条件无法证明每种材质都已渲染，另用主校门截图验收。贴墙时从烘焙碰撞面的三角形求法线，按切向分量滑行，仍由角色碰撞体检查路径。肩后镜头同时检查射线与有体积的路径，狭窄处允许收回到角色头部。保留原角色半径和楼梯踏面。

仅[独立样板](V43_SAMPLE.md)分层加载桌椅及其碰撞。楼梯、平台和地面常驻，未就绪的教室以实体门封闭。加载与释放距离分别为 6 米和 8 米，防止门口往返反复发请求。两层的预取范围、失败重试和释放策略都属于本次试验，推广前需要在其他开间复测。

## 2026-12-30 · 5 号楼西梯试验

独立样板读取 buildings.json 的 B2_TEACHING，保留西端和南立面基准。改变进深只移动北墙，梯井加宽向东占用本开间，教室门随隔墙移动，走廊窗从东端定位，下一开间分界不动。楼深、梯宽与门窗尺寸为建模假设，见 [样板参数](../data/v4/west-stair.json)。门洞两侧墙段与过梁兼作阻挡几何，门槛单独提供水平探测面。二层楼板绕开梯井。通行面共享边按角色直径 0.72 m 和贴阶下落 0.24 m 筛查，无法据此判断相机遮挡或实际操控。

## 1. 技术与协作决策

- **D-001 替代主控模型**：由于 GPT/Codex 限额，本会话由 Gemini Helium (Antigravity) 担任主控与技术/视觉负责人，并将边界清晰的编码任务委派给 DeepSeek (`opencode`)。
- **D-002 Blender CLI 替代 MCP**：未检测到运行中的 Blender MCP 端口 9876 服务，使用 `D:\modify\Blender-5.3.0\blender.exe --background --python` 执行可复现 Python 脚本，完全避免低效的细粒度 MCP 逐件建模。
- **D-003 资产与引擎分工**：`assets/` 直接作为 Vite `publicDir`，避免 GLB/贴图多份拷贝。碰撞检测优先基于导出网格名称前缀（`COLLIDE_*` / `GROUND_*`）结合 Babylon.js 真实包围盒与地面高度检测，保证几何体与碰撞体零偏差。
- **D-004 程序化贴图**：所有贴图均由 `PIL + numpy` 脚本确定性生成，无外部版权风险，体积轻巧（单张 256–1024px，总资源可控在 < 10 MB）。
- **D-005 坐标系**：Blender 使用 X=东、Y=北、Z=上（米为单位）；导出 glTF 启用 `export_yup=True`；`campus-layout.json` 统一保存 Blender 世界坐标并注明尺寸假设。
- **D-006 远景天际线**：根据航拍与地面照片（`640.jpg`、`0 (4).webp`、`3.webp`、`0 (5).webp`），在围墙外围 145–210 m 处布置低模淡化高楼剪影（无碰撞、远雾融合），显著增强真实校园的围合感与青春都市氛围。
- **D-007 放宽原始 20 MB 限制并引入本地 Draco + CC0 1K PBR + HDRI/SSAO2**：原未压缩 `campus.glb` 中 67% 为裸几何体，开启 Blender 5.3 原生 Draco level 6 压缩后，即便加入 11 套 Poly Haven CC0 1K PBR 贴图与 6 张透贴植物叶片，`campus.glb` 反而由 16.00 MB 降至 **9.10 MB**；离线单文件 HTML 内联本地 Draco WASM 与 1K HDRI（总计 14.42 MiB，零外部 CDN）。`SSAO2RenderingPipeline` 与 `DefaultRenderingPipeline`（Bloom/FXAA/锐化）仅在高画质下挂载，低画质自动卸载以确保普通办公电脑流畅运行。
- **D-008 室内外解耦的传送式可漫游室内架构（Phase 8）**：将 4 处高还原度室内场景（报告厅 / 一楼食堂 / 二楼体育馆 / 学生寝室）集中构建于独立世界坐标偏移区（`X = 310..480, Y = 260`，命名 `INTERIOR_*`），通过 `data/interiors.json` 统一驱动 Blender 建模与前端 `InteriorManager`。进入室内时关闭室外太阳阴影/天空球/雾效，启用各空间专属 `HemisphericLight` + `PointLight` 与墙体边界限制，彻底杜绝室外阳光漏入、阴影污染及远景高楼穿墙。
- **D-009 Draco 位置量化提升至 16-bit**：`GROUND_CAMPUS` 包围盒跨度达 `532 m`，默认 14-bit 量化步长（`3.25 cm`）会导致 `1.2 cm` 高差的路面与草坪产生 Z-fighting；改为 `export_draco_position_quantization=16`（步长约 `0.8 cm`）并抬高各道路层级解决。

## 2. 无法从照片精确确认的空间与外观假设（供后续调整）

- **A-001 比例标定**：未取得 CAD 平面图或比例尺。以标准 5 层中学教学楼层高 `3.85 m`、单栋中段教学楼约 `46 m × 13.5 m`、室外标准篮球场 `28 m × 15 m` 为参照标定全校尺寸（围墙内约 `220 m × 182 m`）。
- **A-002 跑道规格**：照片中足球场 mowed 条纹约 14 条，结合城市校园紧凑用地，采用 `50 m × 74 m` 足球场与 `R_in = 25 m`、7.4 m 宽红跑道（周长约 320 m，介于 300 m 与 400 m 校内标准之间）。
- **A-003 篮球场布置**：`aerial_real_oblique.jpg` 与 `basketball_courts.jpg` 显示跑道东侧为蓝红配色的室外篮球场长条区。采用 **2 北 + 中心升旗广场 + 2 南** 共 4 片完整标准场地（28 m × 15 m），以便留出主席台正对升旗台的视觉中轴。实际照片中可能为 4–5 片或紧凑排列。
- **A-004 升旗台位置**：`field_flagpoles_sunset.jpg` 中三根旗杆位于球场附近，`aerial_render_overview.jpg` 中位于跑道东侧中部。本项目放置于跑道东侧与南北篮球场之间的中央升旗广场 `(-23.5, -12)`，正对西侧主席台。
- **A-005 楼栋命名与外墙立字**：地面照片（`field_view_north_buildings.webp` 等）可见红砖山墙有竖排楼名，但分辨率不足以逐字核实全部 6 栋楼名，因此配置文件暂用 `B1–B6` 编号与功能推测名称（如“北楼/教学楼1-4/南综合楼”），不宣称精确对应真实牌匾文字。
- **A-006 东配楼功能与高度**：`aerial_real_oblique.jpg` 右侧深色屋顶低层楼（`E_HALL`）推测为食堂/报告厅，约 3 层 `12.5 m` 高，立面细节参考红砖主色调合理近似。
- **A-007 校门与周边道路**：主校门铭牌文字“麓山梅溪湖实验中学 / LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL”依据 `main_gate_day.jpg` 与 `main_gate_dusk.jpg` 确认；门口铁闸门及周边人行道长度、路灯间距为合理近似。
- **A-008 东侧与北侧次要出入口、树木精确树种/位置**：主要绿带与庭院位置对照航拍图还原，单棵树木位置采用规则化与随机种子混合生成以保持美观且可复现。
- **A-009 假山池塘与左上角垃圾站（历史记录，已在 A-010 进一步校正）**：早期误将假山池塘置于东配楼南侧，后续经用户补充 17 张实景图于 A-010 修正。
- **A-010 第三轮用户实景图纠偏（`references/supplementary/`）**：
  - 东配楼南侧（`82, -32`）确认为“鹿苑花园”（木瓦方亭、楹联、梅花鹿雕塑、红花檵木/红枫、白色斜百叶东围栏）。
  - 真正的“晨池/沉池”（丹霞黄红假山+跌水瀑布+池塘）位于最北侧最后一个篮球场右侧树林旁（`6.5, 45.5`）。
  - 主校门镜面水池（`-1.0, -64.0`）对齐电动伸缩门，低平深灰压顶，北岸立“学会生存 学会关心”景石；西侧补白色门卫室。
  - 删除东侧二层玻璃空中连廊与 B5–B6 间红砖小平房；“做豪迈的中国人”移出 B1 寝室楼下（暂置于西南角外侧绿地边 `(-32.0, -86.8)`，具体精准位置待后续如用户提供可再微调）。
  - 升旗台迁至南侧球门正后方（`-59.0, -52.5`）；艺体馆/食堂退距并抬高 `+1.1m` 挡土台基配踏步与坡道。
  - 正式确认楼名：`B6` 麓山楼（办公楼）、`B5` 麓辩楼、`B4` 麓学楼、`B3` 麓问楼（`B1`/`B2` 未确认前保留临时编号）。
- **A-011 西侧林荫主干道加宽（响应用户反馈）**：
  - 东侧建筑群、连廊（`x = 28.2`）、鹿苑花园（`90, -32`）、东侧车棚（`92, 52.5`）及围墙东界（`116`）整体东移 `+8.0 m`，绿带树木收束至 `x <= 10.2`、晨池位于 `5.0, 45.5`，留出路灯到教学楼西端门框间约 `8.6 m` 净宽的林荫主干道与约 `14.7 m` 宽的主校门迎宾步道。
  - 主校门 `signWallCenter` 同步微调至 `[20.5, -88.2]`、`openingXRange` 为 `[-11.5, 9.2]` 以保证电动伸缩门与斜置白圆柱无缝拼接；宣传栏移至 `(21.0, -75.8)`，庭院长椅与垃圾桶移至 `x = 23.4`。
- **A-012 第五轮用户实景反馈修正**：
  - 麓山楼（`B6`）一层挑高设 `groundFloorHeight: 5.3 m`，白色悬挑雨棚抬至 `5.3–5.98 m`，竖条纹白石墙仅自雨棚以上起建；其下设通透双面落地玻璃主入口大厅；`B1–B5` 与 `B6` 北侧门框 bay 均补齐凹入式玻璃双开门与二级踏步；1F 南侧敞开外廊同步增加金属竖杆护栏与花盆。
  - 单车棚由东配楼北侧迁至主校门牌匾东侧，围墙内（`52.5, -85.4`）与围墙外（`51.0, -92.1`）各建一座（长度、采光顶棚与单车造型为合理近似）；外街南侧 `x ∈ [-22, 68]` 留空避免树木穿棚。
  - 鹿苑花园新增微地形草坡、石径路缘、八层叠木瓦凉亭、石灯笼、圆润梅花鹿雕塑及多层红枫灌木。
- **A-013 第六轮全量 33 份素材等比例核查（详见 `docs/PHOTO_AUDIT.md`）**：
  - 由 `supp_04.gif` 末帧蓝牌匾放大确认 `B2` 楼名为 **“麓行楼”**；`B1` 由 `field_view_north_buildings.webp` 校正为 **6 层**（楼名因远景仅 3 模糊像素仍保留临时编号 `B1`）。
  - 校正 `NW_COMPLEX` 非对称折面屋顶与南立面斜向室外大台阶、主席台双翼上扬弧形张拉膜与 4 组上悬窗、开放式 U 形门卫室与 3 组行人闸机、教学楼西门框暖米白内腔错层挑板与 5 根白格栅、晨池三层跌水与岸边美人蕉、鹿苑 4 只梅花鹿（含吃草姿态）与低缓宽檐木瓦亭顶。
- **A-014 第七轮地形高差与实景修正**：
  - 依据 `aerial_real_oblique.jpg` 确认整个西侧运动区（田径场、足球场、主席台、旗台、篮球场与西北垃圾站）高出东侧教学广场约 `0.90 m`（半个身子），经 4.8 m 草坪缓坡与 5 条灰石人行斜坡道（含北端通向晨池）平滑过渡；具体坡度与高差按目测比例合理近似。
  - 篮球场（`centerX: -15.2, width: 14.8`）与镜面水池（`center: [1.5, -64.0], size: [12.0, 19.0]`）彻底解耦，留出干净间隔与西侧收边斜坡。
  - 校训石彻底取消矩形贴图板，改用浅银灰 fBM 雕刻花岗岩配合 `STXINGKA.TTF` 静态烘焙的 3D 倒角雕刻汉字。


## V3.0 玩法架构决策（2026-12-22，头脑风暴部门 + 技术审阅冻结）

- **双模式并行结构**：以 **B 组 · 自由校园世界**（`src/sandbox/`）为默认落地入口，以 **A 组 · 具体模式**（`src/modes/`，首发《再来一次就走》）为整活与情怀主线，两者通过瘦身版 **Shared Core（`src/kernel/`）** 热切换与共享底座，严禁跨组直接 `import`。
- **明确裁剪范围**：
  - 砍掉单机 AI 随行搭子（未来仅通过真联机或 1.3 KB 异步胶囊实现朋友同游）；
  - 砍掉二楼体育馆醒狮舞步演出（醒狮保持精模展示，聚焦篮球与计分牌）；
  - B 组 Phase 1 聚焦 3 大招牌：报告厅黑钢琴（自动演奏 + 手弹 + 隔墙低通余韵）、体育馆 2F + 室外球场篮球投篮与计分牌、海鸥翼主席台 PA 广播点歌；
  - A 组 Phase 1 聚焦《再来一次就走》3 节点高光闭环（足球分身传球、鹿苑定时自拍让半步、报告厅乱弹钢琴 → 22:17 静默归途南门八音盒收尾），同时活跃分身硬上限 ≤ 5。
- **拒绝过度设计**：Shared Core 仅保留 6 个轻量核心模块（`contracts`、`modeHost`、`ballPhysics`、`screenBus`、`audioBus`、`memoryBridge`），实景锚点统一固化至 `docs/V3_ANCHOR_SURVEY.json`，严格保留 V2 八包拆包、七室懒加载与 `window.__campusDebug` 全量旧签名。

## 2026-12-23 路线 A 光照样板

保留 Babylon.js 和分包部署。Cycles 使用中性天空漫反射烘焙，把结果作为 glTF 遮蔽贴图使用，太阳方向、阴影和三时段仍由运行时控制。地面使用世界坐标映射，校门、池沿、校训石及 B4–B6 共 22 个部件使用独立 UV2 图集。地面强度 0.55，建筑强度 0.42。源包原 18 MiB / 111 张图预算单独扣除两张指定 WebP 与关联 UV2 的实际载荷，额外额度最多 1.5 MiB。保留 32 MiB 传输目标。

重新生成时先确保 campus_v2.blend 与当前生成器相符。在仓库根目录执行以下 PowerShell 命令。第二步会替换室外源包，先检查第一步的缓存结果。系统 Python 需要 NumPy 和 Pillow。

```powershell
& D:/modify/Blender-5.3.0/blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/bake_lightmaps.py
node scripts/pack_lightmaps.mjs
python blender/scripts/verify_exports.py
npm run build
npm run verify:dist
python -u tests/verify_v2.py --gpu
```

缓存位置为 .cache/campus/lightmap_preview/。高画质室外距池心 55 米内使用 512 像素平面反射，反射列表限天空与池心 95 米内相交的室外网格。33³ 调色表由本地生成，无外部请求。

## 2026-12-23 室外烘焙扩展

沿用上节命令，建筑由 22 个部件扩到 34 个，新增 B1、B2/B3 的主墙、柱、入口和走廊平台、东侧大厅、西北建筑群与后门岗亭墙。建筑用 3072² 灰度 WebP 和归一化 16 位 UV2。地面 2048²，UV 保留浮点以便在插值后进行边界采样。Cycles 基于中性天空、多次漫反射计算亮度，作为 glTF 遮蔽通道传入。对使用 UV2 的室外不透明静态 PBR 材质，直接光遮蔽影响系数为 0.48。保留动态时段和太阳阴影，未烘入固定方向的彩色日照。首次扩展导出为 20.62 MiB，调整数据格式后为 18.99 MiB，原预算不变。

## 2026-12-23 室外 RGB GI Lightmap

沿用上节 Blender、打包和导出命令，构建完成后追加 python tests/verify_rgb_lightmaps.py。Cycles 使用中性天空，开启直接天空光与三次漫反射，排除固定太阳和接收面自身底色。保留原 Principled Base Color 连接作为反弹面的颜色，玻璃透光、植被继续使用遮罩。每张图单独归一化并压缩动态范围，保存 RGB WebP。该结果是相对天空照度，无法作为绝对 HDR 辐照度使用。

保留历史图片名和 glTF occlusionTexture 槽以兼容旧资源。仅在材质 extras.campusIrradiance 为 rgb-linear-v1 时，将同一张 UV2 纹理转交 PBR lightmapTexture。插件用 RGB 调制环境漫反射及部分半球补光，保留动态时段、太阳阴影和高光。Babylon 的半球光与太阳光共用 finalDiffuse，故其中 48% 参与调制。禁止再次相加或重复乘以灰度 AO。其他 glTF 查看器可能仅使用红通道作为 AO。

同机位 WebGL 对照采用基线 6cc759e 和本次运行时代码。Chromium 149.0.7827.55，RTX 5060 Laptop D3D11，1280×720。screenshots/gi_b2_before.png、gi_b2_after.png、gi_b3_before.png、gi_b3_after.png 沿用上次 B2/B3 机位。灰度包 SHA-256 为 99ce5f4bcd78a58332e06959433506065f1b38ec63935760d7e81c7b05c617a0，彩色包为 5d675f16cf5a2b409fa679f7c31965e3cf19193eeea190609bc37634d234eda6。浏览器捕获的 RGB 插件着色器源码提交次数分别为 0 和 11。

## 2026-12-23 7 室内彩色 GI Lightmap 与室外镜面双池定位决策

1. **7 室内统一接入 `interior-rgb-v1` 彩色 GI**：每个室内将 `INTERIOR_*_GROUND` 与 `INTERIOR_*_DECOR` 合并打包为无重叠 `UV_LIGHTMAP (TEXCOORD_1)`，CC0 实例化课桌椅、钢琴、床铺、沙发作为 Cycles 光追遮挡与色彩反弹源，使用 `96–144` 采样 + `1.2–1.8 px` 平滑消除白墙降噪斑驳，打包时保留原材质名且跳过 `led_stage/smartboard/glass/window`，确保 `ScreenBus` 动态屏幕覆盖零回归。
2. **双水池独立中心定位**：`WATER_REFLECTING_POND` 同时承载南镜面水池（`[1.5,-64.0,0.09]`）与北晨池（`[5.0,45.5,0.12]`），`daylight.ts` 按相机距离切换活动水池的 `mirrorPlane.d` 与剔除候选集，解决此前出生点距离合并包围盒中心 `73 m > 55 m` 导致倒影关闭的问题，并以 `512` 反射图 + `SSAO2 12` 采样维持 60 FPS。

## 2026-12-23 Phase 3 人物解剖建模、楼梯间内透光与天际线远山分离决策

1. **参数化超椭圆解剖 PBR 套件替代外部角色 GLB**：在不破坏 `verify_dist` 八包白名单与冷启动零头像请求契约的前提下，通过 `src/player/studentCharacterKit.ts` 共享内存 PBR 图集与 19 个硬件实例化母版同时驱动第三人称主角与 15 名校园 NPC，并经 `Carbon High` 三轮逐帧审查闭环双肩、腋下书包带、盆骨裤腰、膝肘衔接与五官细节。
2. **远山环与天际线半径严格解耦**：城市高楼群锁定 `R = 146..196 m` 且零 `mat_glass_blue`，3 层 72 段远山环外推至 `204..405 m` 并压暗深林色，彻底消除斜切穿模与塑料山坡；楼梯间统一接入 `mat_stair_shaft_wall` 在黄昏呈暖白洗墙剪影，天际线幕墙夜景复用 `albedoTexture` 保留暗色龙骨窗格。

## 2026-12-23 Route A Phase 4 Stage 1 — Babylon 7.54.3 多插件共存、电介质水体、树冠光学与核显画质决策

1. **Babylon 7.54.3 多插件与冻结材质硬契约**：每个自定义 `MaterialPluginBase` 子类必须覆写唯一 `getClassName()` 并在构造中注册永久 `*_ATTACHED: true` define（防止 `materialPluginManager` 覆写同名宏表）；冻结材质动态 uniform 采用 `super(..., false)` → `registerForExtraEvents = true` → `_enable(true)`、`getUniforms()` 省略 `size/type`、`CUSTOM_*_DEFINITIONS` 显式声明并在 `hardBindForSubMesh` 中经 `subMesh.effect` 绑定。
2. **叶片 Mip Alpha 补偿挂点位置**：在 Babylon `pbrBlockAlbedoOpacity` 中 `ALPHATEST` 的 `discard` 早于 `CUSTOM_FRAGMENT_UPDATE_ALPHA`，因此 `FoliageCanopyPlugin` 必须将基于 `dFdx/dFdy(vAlbedoUV)` 的远景 Alpha 补偿注入 `CUSTOM_FRAGMENT_UPDATE_ALBEDO`（严禁引用尚未计算的 `normalW`），再于 `CUSTOM_FRAGMENT_BEFORE_FINALCOLORCOMPOSITION` 叠加三时段单太阳逆光 SSS 与包裹漫反射。
3. **纯电介质水体零 `DepthRenderer` 方案**：`PondWaterPlugin` 通过独立 `uPondMirrorSampler` 解耦平面反射与 `material.reflectionTexture`，保持 `campus_sky.hdr` IBL 常驻零重编译；采用物理电介质 `IOR = 1.333 (F0 = 0.02)` Schlick Fresnel 与南北双池解析世界坐标边缘距离场，同时将法线图调整为非整数双频（`uScale = 3.6, vScale = 4.9, slope = 0.022`）消除斜向棋盘格波纹。
4. **高低画质色调统一与无 GL 告警切换**：保持 `CAMPUS_POSTFX`（ACES + `33³` 日光 LUT + FXAA）永久挂载在主相机上，高低画质仅切换 `SSAO2 + PrePass MRT`、Bloom、Sharpen、实时阴影与平面镜刷新；切换阴影时同步 `scene.shadowsEnabled` 并重置材质/SubMesh 缓存与延迟热替换，根除 WebGL2 `GL_INVALID_OPERATION` 阴影采样器错配告警；核显高档自动收敛 DPR 至 `1.35`、关闭 SSAO2 并放宽反射节流至 `42 ms`，且不调用 `freezeActiveMeshes()` 以保护动态交互网格。

## 2026-12-23 Route A Phase 4 Stage 2 — 室外增量 CC0 PBR、`KHR_texture_transform` 运动场微法线与 Draco+ThinInstance 共享几何修复决策

1. **室外优先与 7 室 SHA-256 锁定**：Stage 2 严格以 `--only-exterior` 升级室外主包，保持 7 个已烘焙 Cycles RGB GI 的室内 GLB 字节与 `MODULE2_INTERIOR_SHA256` 100% 不变；全部新增 CC0 贴图约束为标准 $2^n$ 尺寸（仅 `stone_warm_diff` 为 `1024`，其余全为 `512`），为 Stage 3 KTX2 压缩保留零重采样对齐基础。
2. **标线保真微法线方案**：运动场（`mat_track_red` / `mat_court_blue` / `mat_turf_pitch`）保留原有 `1×1` Base Color 标线贴图，仅在 Normal/Roughness 分支接入平铺 `ShaderNodeMapping` 生成独立 `KHR_texture_transform`（`64×64 / 32×56 / 56×84`），校名/楼名/宣传栏文字材质禁止叠加凹凸。
3. **CC0 文化本土化与台账防覆写契约**：对 CC0 模型中含外文文字或暗黑板面的局部贴图（`korean_fire_extinguisher_01`、`standing_chalkboard_01`），仅在 `.cache/campus/_masters_tex/` 512px 烘焙副本执行确定性像素清理，严禁篡改 `.cache/campus/<asset>/1k/<sha>/` 锁定原件；`fetch_cc0.py --lock` 必须完整保留 `docs/V2_ASSET_LICENSES.md` 既有第 5 节 V3 音频台账并动态渲染第 4 节 19 套 CC0 PBR 贴图 SHA-256。
4. **Babylon `7.54.3` `KHR_draco_mesh_compression` + `EXT_mesh_gpu_instancing` 共享几何修复**：`KHR_draco_mesh_compression` 按 `bufferView._dracoBabylonGeometry` 在多个空间分块网格间共享同一 `Geometry`，导致 `EXT_mesh_gpu_instancing` 写 `world0..world3` 时释放前分块缓冲并塌缩全校 58 个网格 / 2,032 个实例。在 `loadCampus.ts` 的 `loadGlbContainer` 返回前执行 `unshareThinInstanceGeometries(container)`（快照 CPU `matrixData` → 剥离共享几何 `world0..world3` → `makeGeometryUnique()` 并登记至 `container.geometries` → 独立回绑 `thinInstanceSetBuffer`），以 0 额外三角面、0 额外体积和 0 纹理泄漏彻底修复室外与室内全部实例化网格。


