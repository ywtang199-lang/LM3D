# V2 资源来源与许可台账（V2_ASSET_LICENSES.md）

> 本文件由 `blender/scripts/fetch_cc0.py` 自动维护（`--lock`）。
> 基线为 Phase 19 旧资源台账（见 `docs/ASSET_LICENSES.md`），V2 新增资源逐件登记如下。
> 获取日期为 UTC 日期；组合 SHA-256 算法见 `docs/V2_UPGRADE_PLAN.md`（相对 POSIX 路径排序后 `路径\t文件SHA256\n` 整体 SHA-256）。

## 1. Poly Haven CC0 3D 模型（1K glTF，缓存于 `.cache/campus/`）

| Asset ID | 作者 | 来源（Poly Haven, CC0 1.0） | 分辨率 | 获取日期 (UTC) | 组合 SHA-256 | 状态 | 加工 / 调色说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `tree_small_02` | Rico Cilliers | [tree_small_02](https://polyhaven.com/a/tree_small_02) · CC0 1.0 | 1k | 2026-12-20 | `11625cc610282cbd8337a5baff9c245470c1837de6e7a5d7228421b0fae8332e` | 已锁定 / 启用 | 长沙香樟主景树；Poly Haven 树干/枝干骨架减面保留 + 项目自有 α 镂空叶簇卡片（MASK 双面，香樟绿）；另派生红枫变体（[0.58,0.16,0.14] 叶色）用于鹿苑；底心归一 6.2m；≤2200 面 |
| `jacaranda_tree` | Rob Tuytel, Rico Cilliers | [jacaranda_tree](https://polyhaven.com/a/jacaranda_tree) · CC0 1.0 | 1k | 2026-12-20 | `3f40b2709d0f3dcda196afd5137168425082a6c87482a122ff7553da838df75e` | 已锁定 / 启用 | 去除蓝花楹紫色花簇：Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片校色为常绿香樟绿 [0.18,0.40,0.16]；底心归一 7.6m；≤2200 面；叶片 MASK 双面 |
| `island_tree_01` | Rob Tuytel, Rico Cilliers | [island_tree_01](https://polyhaven.com/a/island_tree_01) · CC0 1.0 | 1k | 2026-12-20 | `d26ddea8d207ca96ea1b8ab204ba1d7ff2d2823eace17b93be72e91337f8a226` | 已锁定 / 启用 | 西侧绿带/晨池滨水阔叶树；Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片调色 [0.24,0.45,0.19]；底心归一 5.0m；≤2200 面；叶片 MASK 双面 |
| `island_tree_02` | Rob Tuytel, Rico Cilliers | [island_tree_02](https://polyhaven.com/a/island_tree_02) · CC0 1.0 | 1k | 2026-12-20 | `b09ecee47a631ed31a54048bda8ab8403b9f25853fa8ee3884c945000d33bc44` | 已锁定 / 启用 | 西侧绿带/晨池滨水阔叶树；Poly Haven 树干骨架减面保留 + 项目自有 α 镂空叶簇卡片调色 [0.24,0.45,0.19]；底心归一 5.0m；≤2200 面；叶片 MASK 双面 |
| `fir_tree_01` | Rob Tuytel, Rico Cilliers | [fir_tree_01](https://polyhaven.com/a/fir_tree_01) · CC0 1.0 | 1k | 2026-12-20 | `9f81240a2003d491590ab1b26599d38ba961192e13b321b5715e8d4039626520` | 已锁定 / 启用 | 校园外围/鹿苑雪松针叶树；Poly Haven 树干骨架（c LOD0）减面保留 + 项目自有 α 镂空针叶簇卡片（深雪松绿 [0.14,0.30,0.14]，圆锥分层）；底心归一 8.2m；≤2200 面；叶片 MASK 双面 |
| `shrub_01` | Rico Cilliers | [shrub_01](https://polyhaven.com/a/shrub_01) · CC0 1.0 | 1k | 2026-12-20 | `add6eb8dcac38604d1b1b2c8747cee079b291c1976f4f6e34a20f15539bc0d73` | 已锁定 / 启用 | 庭院花境灌木球：因 Poly Haven 原始灌木为稀疏野枝/百万面真叶，母版采用项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + 鹿苑 Plum Loropetalum 红花檵木变体 [0.30,0.14,0.22]；底心归一 0.85m；≤350 面 |
| `shrub_02` | Rico Cilliers | [shrub_02](https://polyhaven.com/a/shrub_02) · CC0 1.0 | 1k | 2026-12-20 | `78492f3c24ccc0b33f8ee1b0b68385ac8df80b300ac494fe682dcb4cb2d4ce49` | 已锁定 / 启用 | 庭院花境灌木球：项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + Loropetalum/花簇变体；底心归一 0.85m；≤350 面 |
| `shrub_03` | Rico Cilliers | [shrub_03](https://polyhaven.com/a/shrub_03) · CC0 1.0 | 1k | 2026-12-20 | `bf414c3eccaf88e4be201f44c50017972276aa77f61c256f1e4a213a0fffb508` | 已锁定 / 启用 | 庭院花境灌木球：项目自有 α 镂空叶簇卡片簇（MASK 双面）；自然绿 + 粉花变体；底心归一 0.85m；≤350 面 |
| `pachira_aquatica_01` | Rob Tuytel, Rico Cilliers | [pachira_aquatica_01](https://polyhaven.com/a/pachira_aquatica_01) · CC0 1.0 | 1k | 2026-12-20 | `d4c7c13833f363a5a197b0b142012243afe6ce3146d9deb97e5d5336b76f0d7d` | 已锁定 / 启用 | 接待室发财树（编织树干+掌状叶）；底心归一 1.32m；≤800 面；叶片 MASK 双面 |
| `potted_plant_01` | Rico Cilliers | [potted_plant_01](https://polyhaven.com/a/potted_plant_01) · CC0 1.0 | 1k | 2026-12-20 | `921b13026cbf02e3242b8fdad8e440bcc3ea89069d7b3c37a87c2f38c1d575d5` | 已锁定 / 启用 | 入口/台阶陶盆绿植；Poly Haven 陶盆+茎干减面保留（陶土色覆盖）+ 项目自有 α 镂空叶簇卡片；底心归一 0.92m；≤800 面；叶片 MASK 双面 |
| `potted_plant_02` | Rico Cilliers | [potted_plant_02](https://polyhaven.com/a/potted_plant_02) · CC0 1.0 | 1k | 2026-12-20 | `3c9594a28bd19b4157c04a2fd436009679d493fa3e4b5a2524cea0b3345749f4` | 已锁定 / 启用 | 连廊栏杆小盆栽；底心归一 0.55m；≤800 面 |
| `potted_plant_04` | James Ray Cock | [potted_plant_04](https://polyhaven.com/a/potted_plant_04) · CC0 1.0 | 1k | 2026-12-20 | `e89ddee40b11414068465386e58d0a9b6593a2743290a78e0cca3296a1b327c0` | 已锁定 / 启用 | 连廊栏杆小盆栽；底心归一 0.55m；≤800 面 |
| `planter_box_01` | James Ray Cock | [planter_box_01](https://polyhaven.com/a/planter_box_01) · CC0 1.0 | 1k | 2026-12-20 | `60ec7fe774188e741a0e0a75fc25287d430d55d544f70b1c7b98c41db05e6bfe` | 已锁定 / 启用 | 广场/寝室箱式花箱；外观校色为深石板灰/深雪松；底心归一 0.68m；≤800 面 |
| `modular_street_seating` | Stuart Attenborrow | [modular_street_seating](https://polyhaven.com/a/modular_street_seating) · CC0 1.0 | 1k | 2026-12-20 | `8c514be57d999d963dc03a1f89ec8724d8aa25be106d98275c2a34f505f3b01a` | 已锁定 / 启用 | 庭院/广场/鹿苑座椅（直段模块）；深炭灰金属腿 + 暖柚木条；底心归一 0.78m；≤1200 面 |
| `security_camera_01` | Alexander Otterbeck, Yann Kervran | [security_camera_01](https://polyhaven.com/a/security_camera_01) · CC0 1.0 | 1k | 2026-12-20 | `96d99c25d2ffeeca4a03c9db6749dbe5045570e4a7394b2e3a4001aa0d5eac76` | 已锁定 / 启用 | 校园监控摄像头（后门门卫室/东连廊/主门卫室）；清洁白/银外壳；底心归一 0.18m；≤600 面 |
| `exterior_aircon_unit` | Monsta3D | [exterior_aircon_unit](https://polyhaven.com/a/exterior_aircon_unit) · CC0 1.0 | 1k | 2026-12-20 | `6a44f4380a1f3603c13084d37fb315c79625b4091c96fc3a3ef49919a01b14ee` | 已锁定 / 启用 | 室外分体空调外机；浅灰喷涂钢板；底心归一 0.60m；≤600 面 |
| `fire_hydrant` | Gonçalo Felício | [fire_hydrant](https://polyhaven.com/a/fire_hydrant) · CC0 1.0 | 1k | 2026-12-20 | `30f63b8fee12057a1414ec894ce6107d753f2e0e45c8b35015924fffa5bf7f4b` | 已锁定 / 启用 | 校园消防栓；市政猩红 [0.78,0.12,0.10]；底心归一 0.82m；≤600 面 |
| `SchoolDesk_01` | Ethan Place | [SchoolDesk_01](https://polyhaven.com/a/SchoolDesk_01) · CC0 1.0 | 1k | 2026-12-20 | `1907d9770971d98b270940ca7b50ea4c6e871d5f2ca1579b9c6c2d981734ad0c` | 已锁定 / 启用 | 教室课桌（20 张实例化共享网格）；桌面覆盖为石板天蓝 [0.24,0.46,0.66]；底心归一 0.74m；≤300 面 |
| `SchoolChair_01` | Ethan Place | [SchoolChair_01](https://polyhaven.com/a/SchoolChair_01) · CC0 1.0 | 1k | 2026-12-20 | `3a57b5a3528dea87ed5465fcfe2fc26621dbb12d244f0ad4f20a0f09816f0d91` | 已锁定 / 启用 | 教室学生椅（20 把实例化共享网格）；椅壳校色至 desk_blue [0.24,0.46,0.66]；底心归一 0.76m；≤300 面 |
| `wooden_stool_01` | Kuutti Siitonen | [wooden_stool_01](https://polyhaven.com/a/wooden_stool_01) · CC0 1.0 | 1k | 2026-12-20 | `21589625fb32e046c6120449647c80efeb0f44dc107ec593f8c0294a81c3563e` | 已锁定 / 启用 | 画室画架后学生木凳（12 张实例化共享网格）；浅蜜松木色调 [0.74,0.56,0.36]；底心归一 0.44m；≤600 面 |
| `modern_arm_chair_01` | Vibrant Nordic | [modern_arm_chair_01](https://polyhaven.com/a/modern_arm_chair_01) · CC0 1.0 | 1k | 2026-12-20 | `ae91cb5ef4bb8809404256be80ca2c933d4ad35a07dae32637b239905b555720` | 已锁定 / 启用 | 接待室扶手椅（3 把实例化共享网格）；软垫覆盖为奶油象牙白 [0.90,0.88,0.83]，扶手校色为红胡桃木 [0.36,0.17,0.11]；底心归一 0.88m；≤600 面 |
| `chinese_tea_table` | Kirill Sannikov | [chinese_tea_table](https://polyhaven.com/a/chinese_tea_table) · CC0 1.0 | 1k | 2026-12-20 | `f701e1f6cc6bd3b4dc5bc2f50766e6768a9472d6a636b94a9b1d6573535c5477` | 已锁定 / 启用 | 接待室茶几（2 张）；深胡桃木漆面 [0.34,0.16,0.10]；底心归一 0.62m；≤600 面 |
| `modern_coffee_table_01` | Amin | [modern_coffee_table_01](https://polyhaven.com/a/modern_coffee_table_01) · CC0 1.0 | 1k | 2026-12-20 | `3edbcd8a98ebd34d02b276459f63cb00bebcaffaef44e6fb31399c9ecb87ce3c` | 已锁定 / 启用 | 接待室中央茶几；深胡桃木框 + 烟灰玻璃/石材台面；底心归一 0.48m；≤600 面 |
| `tea_set_01` | James Ray Cock, Rico Cilliers, Jurita Burger | [tea_set_01](https://polyhaven.com/a/tea_set_01) · CC0 1.0 | 1k | 2026-12-20 | `b1bf20b094246dfe3c7ca8db141a7cc085eb34697be147328e0345eeff1ff941` | 已锁定 / 启用 | 接待室白瓷茶具；覆盖为洁净白瓷（roughness 0.18）；底心归一 0.12m；≤600 面 |
| `wall_clock` | PierreB3D | [wall_clock](https://polyhaven.com/a/wall_clock) · CC0 1.0 | 1k | 2026-12-20 | `60d5e8cb67f85b7c2719caa1ffc1477a08151893815403be07ff20a66cbe4fba` | 已锁定 / 启用 | 教室挂钟（智慧黑板右侧）；白盘深框；底心归一 0.42m；≤600 面 |
| `book_encyclopedia_set_01` | John Malcolm | [book_encyclopedia_set_01](https://polyhaven.com/a/book_encyclopedia_set_01) · CC0 1.0 | 1k | 2026-12-20 | `8851e9e846e73c5d1e9ada2fc4f4fa242ca4fcbfabbcd0cd02f877b48f2cb932` | 已锁定 / 启用 | 教室课本/百科书堆（课桌桌面）；底心归一 0.13m；≤600 面 |
| `boulder_01` | Rico Cilliers | [boulder_01](https://polyhaven.com/a/boulder_01) · CC0 1.0 | 1k | 2026-12-20 | `85c9a16846f4ce9539fb2e283c709d9b28912c6fc5e681c402df4014d4515040` | 已锁定 / 启用 | 晨池滨岸/假山石块；丹霞赭黄砂岩校色 [0.76,0.52,0.28]；底心归一 0.62m；≤500 面 |
| `rock_moss_set_01` | Kless Gyzen | [rock_moss_set_01](https://polyhaven.com/a/rock_moss_set_01) · CC0 1.0 | 1k | 2026-12-20 | `03c623ff01912253b831321c18f05a37f638bc5017e0e3e389289cb96ae36af9` | 已锁定 / 启用 | 鹿苑/岸线苔石；冷银灰花岗岩 + 苔藓顶；底心归一 0.65m；≤500 面 |
| `fern_02` | Rob Tuytel, Rico Cilliers | [fern_02](https://polyhaven.com/a/fern_02) · CC0 1.0 | 1k | 2026-12-23 | `e6a9a0020928f5a78a31d3a28211ee3e91faabaac58381553a950c1f5b495ed9` | 已锁定 / 启用 | 晨池/鹿苑/树池背阴蕨类（精选节点 `fern_02_a`）；512px 烘焙贴图，双面 α 镂空 `MASK`（cutoff 0.42）；底心归一 0.46m；≤600 面 |
| `calathea_orbifolia_01` | Rob Tuytel, Rico Cilliers | [calathea_orbifolia_01](https://polyhaven.com/a/calathea_orbifolia_01) · CC0 1.0 | 1k | 2026-12-23 | `f7bd750d820606ba53a0d78975e97d096e83724fae2c5895309c1f4818689af4` | 已锁定 / 启用 | 主门花坛/孔子像背侧/南草坪阔叶地被（精选节点 `calathea_orbifolia_01_d`）；512px 烘焙贴图，双面 α 镂空 `MASK`（cutoff 0.42）；底心归一 0.48m；≤650 面 |
| `korean_fire_extinguisher_01` | UM JOORIN | [korean_fire_extinguisher_01](https://polyhaven.com/a/korean_fire_extinguisher_01) · CC0 1.0 | 1k | 2026-12-23 | `03fbc752c6a6fe23cad03a6c6f00768c0b6cdf2fa1300e9c8d1ec1043f011959` | 已锁定 / 启用 | B2–B6 走廊/门卫室/车棚与垃圾站灭火器；512px 烘焙红罐贴图；底心归一 0.54m；≤550 面 |
| `outdoor_table_chair_set_01` | James Ray Cock | [outdoor_table_chair_set_01](https://polyhaven.com/a/outdoor_table_chair_set_01) · CC0 1.0 | 1k | 2026-12-23 | `bcd11af2e13f21a612228d384c198c64596e7cb34df9e9a954839d5d056174f0` | 已锁定 / 启用 | 鹿苑读书角/院落/艺术馆草坪户外折叠桌椅（全 3 节点合并）；变体 `campus_teak_charcoal`（暖柚木条 + 深炭灰钢架）；512px 贴图；底心归一 0.76m；≤1400 面 |
| `standing_chalkboard_01` | ParzivalCG | [standing_chalkboard_01](https://polyhaven.com/a/standing_chalkboard_01) · CC0 1.0 | 1k | 2026-12-23 | `f233e832b42e52df93863d679e8f2f7418ce4a104009d5cbd3242c984e37a935` | 已锁定 / 启用 | 户外美术展廊/食堂外侧/B6 宣传角立式黑板导览牌；变体 `campus_walnut_board`（暖胡桃木框 + 深石板黑板）；512px 贴图；底心归一 1.16m；≤600 面 |

## 2. 程序化倒角母版（项目自有，Blender 5.3 Python 生成）

| 母版 | 文件 | 来源 | 许可证 | 说明 |
| --- | --- | --- | --- | --- |
| 自行车 `bicycle` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（5 色车架材质变体共享网格） | 项目自有 | 倒角轮胎 Ø0.66m、轮毂/辐条、菱形管车架、弯把、坐垫、牙盘/脚踏、脚撑；≤1,800 面；由 `build_campus.py` 复现 |
| 立式钢琴 `piano` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模 | 项目自有 | 1.54×0.62×1.32m 倒角箱体、52 白键+36 黑键、斜置谱架与乐谱、3 黄铜踏板、黄铜合页；≤5,000 面 |
| 双臂现代路灯 `street_lamp_double` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（照片校准：现代深炭灰 #24282C 市政路灯） | 项目自有 | 4.9m 锥形灯杆、双臂弧臂、斜置 LED 灯头与自发光灯罩；≤700 面 |
| 庭院矮柱灯 `street_lamp_bollard` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模 | 项目自有 | 0.72m 深炭灰圆柱矮柱灯 + 暖光百叶环；≤250 面 |
| 现代双分类垃圾桶 `recycling_bin_pair` | `blender/generators/prop_masters.py` | 项目原创程序化倒角建模（替换主广场与庭院旧纯色方块） | 项目自有 | 0.94m 深炭灰喷涂钢外框 + 弧形防雨顶盖 + 蓝/绿双内胆与不锈钢投口；复用 `metal_coated` PBR；≤460 面 |

> 照片校准结论：Poly Haven `street_lamp_01`/`02` 为维多利亚铸铁灯笼，与本校园现代路灯不符，故灯杆类全部采用上述程序化母版，未启用 `street_lamp_01`/`02`。

## 3. 自定义覆盖件槽位（用户/本地提供 GLB，不随仓库分发）

| 槽位 | 文件（投放路径） | 要求 | 许可证 |
| --- | --- | --- | --- |
| `confucius` | `assets/custom_models/confucius.glb` | 静态自包含 GLB，高度 2.65m，≤30,000 面 | 投放者须在 `data/custom-models.json` 的 `licenseRef` 登记可追溯授权 |
| `deer` | `assets/custom_models/deer.glb` | 静态自包含 GLB，高度 1.25m，≤6,000 面 | 同上 |
| `lion` | `assets/custom_models/lion.glb` | 静态自包含 GLB，高度 2.25m，≤10,000 面 | 同上 |
| `rockery` | `assets/custom_models/rockery.glb` | 静态自包含 GLB，高度 3.64m，≤20,000 面 | 同上 |
| `bicycle` | `assets/custom_models/bicycle.glb` | 静态自包含 GLB，高度 1.08m，≤1,800 面 | 同上 |
| `piano` | `assets/custom_models/piano.glb` | 静态自包含 GLB，高度 1.32m，≤12,000 面 | 同上 |
| `student_avatar` | `assets/custom_models/student_avatar.glb` | 自包含 GLB（可含骨架/动画 idle/walk/run/jump/sit），高度 1.72m，≤35,000 面，运行时不导入 Blender | 同上 |

## 4. Poly Haven CC0 PBR 贴图（`assets/textures/cc0/`，共 19 套）

> 既有 V1 晴空 HDRI 与程序化贴图/植物透贴来源另见 [ASSET_LICENSES.md](ASSET_LICENSES.md)。

| Local Key | Poly Haven Slug | 许可证 | 通道与分辨率 | 文件 SHA-256（diff / nor / rough） | 调色 / 派生说明 |
| --- | --- | --- | --- | --- | --- |
| `brick_warm` | [red_brick](https://polyhaven.com/a/red_brick) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`4ac9a0d9a56a3bdd…`<br>nor:`f77d318f18934035…`<br>rough:`5e49bb6ca7ea9abb…` | R×1.18, G×0.96, B×0.88 |
| `brick_dark` | [red_bricks_04](https://polyhaven.com/a/red_bricks_04) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`59bc9ca8cf6ae1dc…`<br>nor:`2f399bd5806cb683…`<br>rough:`c4382f7f8d611021…` | R×1.08, G×0.92, B×0.86 |
| `paving_courtyard` | [concrete_tiles_02](https://polyhaven.com/a/concrete_tiles_02) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`9b203d1a3da19dd8…`<br>nor:`2d41fe49d7fe6f9c…`<br>rough:`cac669599cacc15d…` | lum×1.14 + [2,2,0] |
| `paving_red_brick` | [red_brick_pavers](https://polyhaven.com/a/red_brick_pavers) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`2da2a6f425f0caa5…`<br>nor:`199e7005f6a0949a…`<br>rough:`fe653fe65a0669a1…` | 原色直用 |
| `stone_light` | [brushed_concrete](https://polyhaven.com/a/brushed_concrete) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`6e0e6fda3f9c4a82…`<br>nor:`99d1a04ac1efdfc1…`<br>rough:`f39aa82a48b0af5a…` | 212 + (lum-mean)×0.38 + [4,2,-2] |
| `asphalt` | [clean_asphalt](https://polyhaven.com/a/clean_asphalt) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`68493616172a713b…`<br>nor:`7fa1764716f41085…`<br>rough:`2322b27c3a43da29…` | 原色直用 |
| `lawn` | [grass_ground](https://polyhaven.com/a/grass_ground) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`d70bd7d47dd60578…`<br>nor:`06bc9b9cac24f6f3…`<br>rough:`146e489f00a80b38…` | R×0.82, G×1.14+8, B×0.72 |
| `bark` | [bark_brown_02](https://polyhaven.com/a/bark_brown_02) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`b53c61daf120bbc0…`<br>nor:`9f713dc555714fa0…`<br>rough:`95c29dcc6c4a78a6…` | 原色直用 |
| `rock_grey` | [rock_face_03](https://polyhaven.com/a/rock_face_03) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`dc8cc8bea185dcfa…`<br>nor:`b3b58f93cc8a8ccf…`<br>rough:`bd4818a3eebaa9f8…` | 162 + (lum-mean)×1.18 + [-3,0,5] |
| `danxia_rock` | [rock_boulder_dry](https://polyhaven.com/a/rock_boulder_dry) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`fc7aafd5f0e05e09…`<br>nor:`28658f420a868184…`<br>rough:`b839edb44fca461f…` | R×1.24+14, G×0.95+4, B×0.68 |
| `pavilion_roof` | [dark_wooden_planks](https://polyhaven.com/a/dark_wooden_planks) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`1c082a5f7d94d52d…`<br>nor:`bb35dac78377d61a…`<br>rough:`19fae0bccb317882…` | 原色直用 |
| `stone_warm` | [beige_wall_001](https://polyhaven.com/a/beige_wall_001) | CC0 1.0 | diff:1024x1024 / nor:512x512 / rough:512x512 | diff:`7f79556920bb9645…`<br>nor:`02701b3fb140ad1c…`<br>rough:`a1db00989425fddb…` | 210 + (lum-mean)×0.62 + [12,5,-14] |
| `concrete_clean` | [concrete_wall_008](https://polyhaven.com/a/concrete_wall_008) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 / roof_slab_diff:512x512 | diff:`339b84f006f89167…`<br>nor:`1a62e8262f3e0c7b…`<br>rough:`28d24e61fd3d6322…`<br>roof_slab_diff:`0c0df822a87e5cf4…` | 98 + (lum-mean)×0.40 + [-2,0,4]；派生 roof_slab_diff: 154 + (lum-mean)×0.36 + [1,1,-2] |
| `basalt_slate` | [slate_floor_03](https://polyhaven.com/a/slate_floor_03) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`bf35eee2fadbcc53…`<br>nor:`15163f73c39345e7…`<br>rough:`ad49778fce95d9a8…` | 48 + (lum-mean)×0.42 + [-4,2,10]；rough 压至 [72,118] |
| `walnut_door` | [walnut_veneer](https://polyhaven.com/a/walnut_veneer) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`064fe32c8a3fe5d8…`<br>nor:`3fafb81b91cdcec9…`<br>rough:`2661c96251ae4fd5…` | R×0.95+28, G×0.62, B×0.50 |
| `metal_coated` | [metal_plate_02](https://polyhaven.com/a/metal_plate_02) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`52185ab6758d1b6b…`<br>nor:`bd47c6c7aaa31269…`<br>rough:`462df04ca319de65…` | 50 + (lum-mean)×0.18 + [-4,1,7]；rough 压至 [82,112] |
| `roof_slate` | [roof_slates_03](https://polyhaven.com/a/roof_slates_03) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`905f3db9c6706cd2…`<br>nor:`c13afc5749f62bef…`<br>rough:`6fdc6ccfa9fb4728…` | 68 + (lum-mean)×0.45 + [-4,2,10]；rough 重建自 diff 亮度至 [96,128] |
| `track_epdm` | [running_track](https://polyhaven.com/a/running_track) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`1914793bdd64628b…`<br>nor:`d757dbba58c1ddbf…`<br>rough:`32f7c2a37c0ef662…` | 132 + (lum-mean)×0.30 + [-68,26,60]（nor/rough 复用于红跑道与篮球场） |
| `crimson_granite` | [granite_tile_02](https://polyhaven.com/a/granite_tile_02) | CC0 1.0 | diff:512x512 / nor:512x512 / rough:512x512 | diff:`e5ad8650d1cc92a0…`<br>nor:`7d8c931a026e974a…`<br>rough:`46a0b8942d6265ef…` | 78 + (lum-mean)×0.72 + [78,-22,-22]；rough 压至 [42,82] |

## 5. V3 按需懒加载音频资源（`assets/audio/` → `dist/audio/`，首屏 0 请求）

> 生成与拉取脚本见 `scripts/generate_minimax_audio.py`，原始元数据清单见 `data/audio-provenance.json`。

| 资源路径 | 来源 / 作者 | 许可 / 权利说明 | 获取日期 (UTC) | 体积 | SHA-256 | 加工说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `assets/audio/broadcast/welcome.mp3` | MiniMax Multimodal API (`speech-2.8-hd`, `female-shaonv`) | 项目自有文案由用户自有 MiniMax API Key 离线合成 | 2026-12-23 | 99.5 KiB | `295fd35dfe38b33b540b19f336eadb3622417d72bb35f1695f07e4feaeb251ef` | ffmpeg loudnorm (-16 LUFS), 24 kHz 单声道 64 kbps MP3；运行时经 PA 380–3100 Hz 带通 + 135ms 操场回声播放 |
| `assets/audio/broadcast/break_time.mp3` | MiniMax Multimodal API (`speech-2.8-hd`, `female-shaonv`) | 同上 | 2026-12-23 | 79.5 KiB | `853235045bda1f305029f637a724792cbdb19892c06ccc6116557e6ca5c7f1be` | 同上（阳光大课间广播） |
| `assets/audio/broadcast/evening.mp3` | MiniMax Multimodal API (`speech-2.8-hd`, `female-shaonv`) | 同上 | 2026-12-23 | 76.5 KiB | `744be90524960e896640964fc82a682eb0d816a86bf9eac5e46a571c23f1aec3` | 同上（晚风放学播报） |
| `assets/audio/piano/c2.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/C2.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `ee35d3567bd5a0097dbaef2a479b18f8c962c3ad7f2a1ac2e61879a76c0dcb3a` | Yamaha C5 采样锚点 MIDI 36；ffmpeg 裁切 2.5s + 淡出 + 32 kHz 单声道 64 kbps MP3 |
| `assets/audio/piano/a2.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/A2.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `b4bd213d60855199a52fe44cd4171f90c4d693eef7bd4f17441621a8af0d1911` | Yamaha C5 采样锚点 MIDI 45；同上 |
| `assets/audio/piano/fs3.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/Fs3.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `331b8b763a080317a818922a862297acfc77f43ab2f6d7c59c8b4dd1a9f3d2e9` | Yamaha C5 采样锚点 MIDI 54；同上 |
| `assets/audio/piano/ds4.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/Ds4.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `774018f0ca2824d9046126cfb8cb4fd4a0d96f5ef6f6c963057ec57b353fb1bd` | Yamaha C5 采样锚点 MIDI 63；同上 |
| `assets/audio/piano/c5.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/C5.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `5053f0686a63217fb69445fa512202442c9b88af44b19dba57059b211f3a38b3` | Yamaha C5 采样锚点 MIDI 72；同上 |
| `assets/audio/piano/a5.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/A5.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `8b532796b5338f669ac6ec21000e5d1cd6a4bd9346133fd9728c76c27a63e224` | Yamaha C5 采样锚点 MIDI 81；同上 |
| `assets/audio/piano/fs6.mp3` | Alexander Holm · [Salamander Grand Piano V3](https://tonejs.github.io/audio/salamander/Fs6.mp3) | CC-BY 3.0 | 2026-12-23 | 20.3 KiB | `9aa57fd3e3b34f4784931987ec53d4f2eaec0a5504287add50ca7c1380bd7a02` | Yamaha C5 采样锚点 MIDI 90；同上 |
| `assets/audio/canteen/auntie_serve.mp3` | MiniMax Multimodal API (`speech-2.8-hd`, `female-yujie`) | 项目自有文案由用户自有 MiniMax API Key 离线合成 | 2026-12-23 | 51.2 KiB | `cd2e381f5a4405d091f1f6a3ed86bdbff7dde26796863e0c357c0351881ec33c` | ffmpeg loudnorm (-16 LUFS), 24 kHz 单声道 64 kbps MP3；仅在食堂窗口点击端上餐盘时按需加载播放 |
| `assets/audio/classroom/bell_done.mp3` | MiniMax Multimodal API (`speech-2.8-hd`, `female-shaonv`) | 同上 | 2026-12-23 | 42.7 KiB | `4a6d250025bcb61faf3bcd09d5a3b413bc9868f3b11e34715ac3b59ac6bea113` | ffmpeg loudnorm (-16 LUFS), 24 kHz 单声道 64 kbps MP3；仅在教室番茄钟倒计时结束时按需加载播放 |
