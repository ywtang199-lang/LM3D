# V2 高细节升级实施规范

基线为 Phase 19，提交 `196a2d7`。本文件是设计和验收约定，尚未实施。优先打通拆包和替换，再按同机实测分批提高细节。原始照片只读，截图只用真实导出、渲染与运行结果。

## 交付边界

默认 `npm run build` 生成可部署到子目录的 `dist/`，通过 HTTP(S) 使用。取消 20 MB、30 万面及外部 CC0、图生 3D 禁令。保留第一/第三人称、飞行、足球、10 打卡、7 室内、3 时段、小地图传送、Web Audio、调试 API 与 HUD。所有运行依赖同源，网络获取资产只发生在显式准备步骤。旧 `build:single` 可选。

```mermaid
flowchart LR
  C[CC0 缓存 / 程序母版 / 静态覆盖件] --> B[Blender 按集合导出]
  B --> E[campus_exterior.glb]
  B --> R[interiors 下七个 GLB]
  E --> W[Vite 首屏]
  W -->|请求进入| L[加载并校验目标房间]
  R --> L
  L -->|成功| A[切换探测、灯光、玩家和 HUD]
  L -->|失败或取消| P[保持原场景]
  V[student_avatar.glb] -->|首次第三人称| W
```

**固定交接面**。B 交付 `assets/models/campus_exterior.glb` 和 `assets/models/interiors/<id>.glb`。id 精确取 `auditorium,canteen,gym,dorm,art_studio,classroom,office`。双方只读 `data/interiors.json` 与 `data/campus-layout.json`，不移动离场房间，不根据 AUD、ART、CLASS 等历史网格缩写推断 id。保留世界米制坐标和 glTF 根转换，逻辑点仅通过现有 coords 转为 Babylon `(-x,z,-y)`。首轮 B 先交无新增资产的八包，A 可先用测试夹具并行验证。第二轮逐族替换，禁止 A 改 B 的交付物。

## A · Web 与工程规则（minimax ds high / cc ds）

下表为 A 独占写集。B 不改 npm 配置、前端或规则。

| 文件 | 必须完成 |
|---|---|
| AGENTS.md | 替换旧预算、单包路径和资源限制，写入八包、合法来源记录、150 万展开面、白名单部署和可选单文件。保留 raw、命名、真实截图、连续三次失败记录根因和替代方案等约束。 |
| package.json、package-lock.json | 更新 MVP 描述，保留 typecheck、build、preview、build:single，加入 @playwright/test、test:v2 与 verify:dist。 |
| vite.config.ts | 保留 base='./'、dev publicDir=assets。标准构建关闭 copyPublicDir，插件仅复制八包、env/campus_sky.hdr、draco/ 及存在的 custom_models/student_avatar.glb，检查缺件。JS 分 Babylon core、loaders 与应用，室内加载模块动态 import，开启 manifest。单文件分支继续 inlineDynamicImports，禁用 manualChunks。 |
| scripts/verify_dist.mjs、scripts/build_single_html.mjs | 前者检查白名单、动态依赖与尺寸。后者将旧 campus.glb 注入改为按部署相对路径索引的 gzip 数据表，按需创建并复用 Blob URL，保留 HDR、Draco 注入，卸载时释放。单文件含七室字节，只延迟解码。 |
| src/world/modelUrls.ts、src/world/loadCampus.ts | 新增统一 URL 解析器，优先内嵌表，否则基于 BASE_URL 和 document.baseURI。Vite 虚拟模块在 dev 启动与构建时检测头像是否存在。提取共用容器加载、材质处理、标签解析、代理登记和释放。室外独占 SPAWN_MAIN、水、阴影清单。保持 CampusLoadResult 兼容。 |
| src/world/loadInterior.ts | 动态模块导出 loadInterior(scene,id): Promise<RoomHandle>，仅加载允许的 id。RoomHandle 持有 container、probes、proxies、textures、activate、dispose。先离场解析，再同步激活，绝不遍历修改全场材质。 |
| src/systems/interiors.ts、src/main.ts | 实现下述事务，统一 E、菜单、传送、复位、视点和调试入口，替换旧报错路径。复用已有 HUD 提示显示目标、加载、失败与重试。 |
| src/systems/debugApi.ts | 保留 window.__campusDebug 全部原签名，新增 getInteriorLoadState() → {active,pending,epoch,error}、enterInteriorAsync(id):Promise<boolean>，getStats 增加包名、代理数、实例数、头像来源、活动纹理数。 |
| src/player/avatar.ts、src/player/loadAvatar.ts | 保持 StudentAvatar 构造、setVisible 和 update，新增异步加载适配器与销毁。无需修改 fpsController。 |
| playwright.config.ts、tests/v2.spec.ts、tests/fixtures/v2/ | 独立 HTTP 测试和可辨识 GLB 夹具，用临时副本测试覆盖件，禁止改动用户的原件。 |

### 室内事务与运行时

1. `enterInterior(id):boolean` 同步返回请求是否获接纳，无效 id 为 false。旧调用方若立即读取 active，须改为等待异步成功或轮询 active。重复目标共用 Promise。active 始终只指已落地房间。允许 A→B 直接切换，首次入室才保存室外环境。
2. 每次新目标递增 epoch。加载期间维持原场景和交互，显示提示。退出、传送、复位、视点切换即使 active 为空也撤销 pending。过期结果只释放，旧请求 finally 不得清空新状态。失败清理半成品并允许重试。
3. 确认包含 INTERIOR_*_GROUND（查父链）、有限世界包围盒及入口下方可探测表面。激活前构建独立代理并保持禁用。单帧内挂载、启用、同步 main.groundProbeMeshes 与 controller.setProbeMeshes、应用既有 bounds/灯光/出生朝向，最后更新 HUD、ambientFx、livingWorld、football、checkins。提交异常恢复旧探针、姿态与环境。室外常驻，房间仅保留活动包，切换成功后移除旧代理、容器和专属资源。退出先恢复室外探针，再按 exteriorReturnPos/LookAt 返回。不得销毁共享 HDR 或室外材质。
4. 保持玩家 group/mask=1/1，COLLIDE 原网格 group=2、mask=0，世界烘焙阻挡代理 group=1，GROUND 与室内地面探测代理 group=2。新增纯碰撞壳名为 COLLIDE_PROXY_*，隐藏渲染且保留代理，不投影。INST/DECOR 不参与碰撞。不可用一个实例批次的大包围盒挡路。
5. 保持 Babylon glTF loader 实例策略 createInstances=true，注册 EXT_mesh_gpu_instancing，支持 InstancedMesh 与 thin instances。按源材质处理一次，刷新批次边界，按实际实例数统计。叶片导出 MASK、doubleSided，优先保留源 cutoff，缺失时用 0.42。PBRMATERIAL_ALPHATEST、backFaceCulling=false、twoSidedLighting=true、useAlphaFromAlbedoTexture=true、albedoTexture.hasAlpha=true，仅对明确叶片使用，保留 UV 平铺、玻璃混合和水材质。
6. 头像首次可见时异步加载自包含 GLB。沿用程序角色的脚点、yaw、可见性和坐姿偏移，单独父节点校正朝向与静止姿势高度，保留骨架根与蒙皮。按大小写无关 idle/walk/run/jump/sit 切换原地动画，缺片回 idle 或静态姿态，禁用根运动和自动播放。无文件、解析失败或超预算继续程序角色。加载完成重新检查可见性，避免双人或第一人称穿模。VRoid 导出 VRM 须先转换为标准 GLB 并核对材质与授权，改后缀无效。开发时新增文件重启 Vite，替换已有文件刷新，生产重新构建并更新缓存版本。静态物件替换需重新跑 Blender。

## B · Blender 与资源（cc ds / minimax ds high，hy xigh 校准）

| 独占文件 | 必须完成 |
|---|---|
| blender/scripts/build_campus.py | 初始化清单和母版库，按集合递归白名单选择，逐包清空选择并包含所需父链。室外仅 Buildings、Sports、Environment、Meta，唯一空标记 SPAWN_MAIN，另允许实例分组父节点。室内每 id 独立子集合。排除预览灯、母版和暂存对象。保留 --no-render，临时目录验完八包再发布。 |
| blender/generators/common.py、blender/generators/asset_library.py | 保留 MeshBuilder 旧接口，新增按集合放置共享 Mesh、静态 GLB 导入隔离、归一化、LOD 缓存和碰撞壳。 |
| blender/generators/environment.py | 在写入合批 MeshBuilder 前分支替换树灌、花箱、座椅、灯、岸石、雕像、鹿和车棚自行车。保持原位置、空位、随机序列和基础设施。 |
| blender/generators/interiors.py | 七个 builder 按 cfg.id 生成子集合，保留地面、墙、台阶，切换报告厅钢琴、体育馆舞狮、课桌椅和办公陈设。 |
| blender/generators/prop_masters.py、blender/generators/materials.py | 自行车、钢琴和复用材质，叶片透明遮罩与纹理去重。 |
| data/custom-models.json、data/cc0-assets.json、assets/custom_models/README.md | 按下述规范登记并说明投放方法。用户 GLB 为输入，禁止构建覆盖。 |
| blender/scripts/fetch_cc0.py、blender/scripts/verify_exports.py、.gitignore、docs/V2_ASSET_LICENSES.md | 下载与校验、导出审计、忽略 .cache/campus/ 和临时报告，记录作者、来源、授权、获取日、散列和加工过程。 |
| assets/models/campus_exterior.glb、assets/models/interiors/<id>.glb、blender/scenes/campus_v2.blend | B 独占生成，旧包保留作历史对照，不进入 dist。 |

### 数据契约

以下为两个独立的 JSON Schema Draft 2020-12。运行时另校验跨字段约束。清单由 B 维护，A 只读头像项。

#### data/custom-models.json

```json
{
 "$schema":"https://json-schema.org/draft/2020-12/schema",
 "type":"object","additionalProperties":false,"required":["version","slots"],
 "properties":{"version":{"const":1},"slots":{
  "type":"object","required":["confucius","deer","lion","rockery","student_avatar","bicycle","piano"],
  "propertyNames":{"pattern":"^[a-z][a-z0-9_]*$"},
  "additionalProperties":{"$ref":"#/$defs/slot"}}},
 "$defs":{"slot":{
  "type":"object","additionalProperties":false,
  "required":["scope","anchor","heightM","forward","yawDeg","tag","collision","fallback","maxTris","licenseRef"],
  "properties":{
   "scope":{"enum":["exterior","auditorium","canteen","gym","dorm","art_studio","classroom","office","runtime"]},
   "anchor":{"type":"string","pattern":"^[a-z][a-z0-9_]*$"},
   "heightM":{"type":"number","exclusiveMinimum":0},
   "forward":{"enum":["+X","-X","+Y","-Y"]},
   "yawDeg":{"type":"number","minimum":-180,"maximum":180},
   "tag":{"enum":["INST","DECOR","COLLIDE","AVATAR"]},
   "collision":{"enum":["none","existing","proxy"]},
   "fallback":{"enum":["legacy","master","procedural"]},
   "maxTris":{"type":"integer","minimum":1,"maximum":1500000},
   "licenseRef":{"type":["string","null"],"minLength":1}
  }
 }}
}
```

键唯一决定 `assets/custom_models/<slot>.glb`。anchor 为注册的放置函数名，首批同键。仅 student_avatar 使用 runtime/AVATAR/none/procedural。COLLIDE 必须为 proxy，输出独立低模壳和 DECOR 视觉件。existing 复用旧碰撞。licenseRef 可在未投放或本地预览时为空，发布使用的文件须能追溯授权。以下为首版校准值，默认 forward=-Y、yawDeg=0。高度单位米，面数为单份上限。

| slot | scope / tag / collision / fallback | 高度 / 面数 | 锚点及替换边界 |
|---|---|---|---|
| confucius | exterior / DECOR / existing / legacy | 2.65 / 30000 | confuciusPlaza.center 加 (0,0.35,1.75)，只换铜像，保留基座与题牌 |
| deer | exterior / INST / none / legacy | 1.25 / 6000 | 四处 _add_sika_deer 原 xyz、yaw、scale，模型正面转向局部 +X 再绕 Z 转原 yaw。单模型不自动生成卧姿 |
| lion | gym / INST / none / legacy | 2.25 / 10000 | (ox±4.4,oy+d/2−2.8,oz)，各替换一整套舞狮 |
| rockery | exterior / DECOR / none / legacy | 3.64 / 20000 | (mcx+1.8,mcy+4.8,0)，只换六块主峰，保留岸石与瀑布，检查水带贴合 |
| bicycle | exterior / INST / none / master | 1.08 / 1800 | 原车位 bx、棚内轮轴中点投地、原方向及倾角，保持车架与车棚分离 |
| piano | auditorium / DECOR / none / master | 1.32 / 12000 | (ox−5.2,st_y0+2.2,st_z)，键盘朝 −Y，保留琴凳和合唱台 |
| student_avatar | runtime / AVATAR / none / procedural | 1.72 / 35000 | 控制器脚点，朝角色局部前方，禁止 Blender 导入 |

**规范化算法**。只接受自包含 GLB，拒绝外链、空几何、非有限值及静态槽中的骨架或动画。导入至临时集合，对每个子网格顶点计算 `q=R_align·M_world·v`。forward 指导入 Blender 后的水平正面，R_align 将其旋至锚点约定正面并叠加 yawDeg。求所有 q 的联合 min/max，`p=((xmin+xmax)/2,(ymin+ymax)/2,zmin)`，`s=heightM/(zmax-zmin)`，高度小于 1e−5 m 拒绝。最终点 `a + R_site·(siteScale·s·(q−p))`。仅把对齐、去中心和目标高度烘入母版一次，场地变换留给对象，负行列式修正绕序和法线。头像按同一逻辑在 Y-up 父空间求底心，先将配置正面经坐标映射，再旋至控制器前方。禁止二次轴转换。按占地边界检查通道，越界报告，禁止非等比压扁。

优先级为有效覆盖件 → 指定 CC0 → 程序母版或原几何。先验证再调用唯一发射分支，失败清理暂存并告警回退，发布审计对存在但失败的覆盖件报错。保留随机数消费顺序。每次输出 slot、来源散列、锚点、TRS、包、实例数和回退原因。新增槽须同时注册锚点和旧几何分支。

#### data/cc0-assets.json

```json
{
 "$schema":"https://json-schema.org/draft/2020-12/schema",
 "type":"object","additionalProperties":false,"required":["version","assets"],
 "properties":{"version":{"const":1},"assets":{
  "type":"object","propertyNames":{"pattern":"^[A-Za-z0-9_]+$"},
  "additionalProperties":{"type":"object","additionalProperties":false,
   "required":["enabled","family","resolution","heightM","yawDeg","maxTris","alpha","sha256"],
   "properties":{
    "enabled":{"type":"boolean"},
    "family":{"enum":["tree","shrub","planter","bench","lamp","prop","interior","rock"]},
    "resolution":{"enum":["1k","2k"]},
    "heightM":{"type":"number","exclusiveMinimum":0},
    "yawDeg":{"type":"number","minimum":-180,"maximum":180},
    "maxTris":{"type":"integer","minimum":1,"maximum":30000},
    "alpha":{"enum":["source","leaf_mask","opaque"]},
    "sha256":{"type":["string","null"],"pattern":"^[0-9a-f]{64}$"}
   }
  }
 }}
}
```

键为大小写敏感的 Poly Haven id。按 [API 指引](https://polyhaven.com/our-api) 带可识别 User-Agent 请求 `https://api.polyhaven.com/files/<id>`，选 `gltf[resolution].gltf` 的 url 与 include，递归核对 glTF 实际 buffers/images URI，保留相对目录。只允许可信 Poly Haven HTTPS 主机，拒绝目录逃逸。校验服务端提供的散列与大小，按相对 POSIX 路径排序，对每个文件拼接 UTF-8 的 `路径 + TAB + 文件SHA256小写hex + LF` 后整体 SHA256。首次 --lock 写入，发布 enabled 项禁止 null 或漂移。缓存至 `.cache/campus/<id>/<resolution>/<sha256>/`，母版缓存另含 Blender 版本、参数和处理脚本散列。普通构建离线，缺件预览回退、发布失败。按 [资产许可](https://polyhaven.com/license) 登记 CC0，其他来源逐件核验。

首批按树灌 → 灯椅及花箱 → 室内家具和岸石推进。候选表来自任务交接，未逐个重新下载。每族先启用匹配照片的一至两种，缺失格式停用并记原因。

| 族 | 候选 id | 单份面数上限 |
|---|---|---:|
| tree | jacaranda_tree, tree_small_02, island_tree_01/02/03, fir_tree_01, pine_tree_01, fir_sapling_medium | 2200 |
| shrub | shrub_01/02/03/04, fern_02, pachira_aquatica_01 | 350 |
| planter | potted_plant_01/02/04, planter_box_01/02/03 | 800 |
| bench | painted_wooden_bench, modular_street_seating | 1200 |
| lamp | street_lamp_01/02 | 700 |
| prop | security_camera_01, exterior_aircon_unit, fire_hydrant | 600 |
| interior | SchoolDesk_01, SchoolChair_01, wooden_stool_01, modern_arm_chair_01, chinese_tea_table, modern_coffee_table_01, tea_set_01, wall_clock, book_encyclopedia_set_01, hanging_picture_frame_01 | 600，重复课桌椅各 300 |
| rock | boulder_01, rock_moss_set_01/02 | 500 |

斜线表示同前缀的独立 id。自行车和钢琴直接制作母版。自行车用截面扫掠车架、轮胎双圈、辐条、链盘、把手和圆角坐垫，颜色限定现有五种，按材质变体共享。立式钢琴用倒角箱体、轮廓线脚、52 白键与 36 黑键、三踏板、谱架和黄铜合页。按材质合并母版，避免逐键节点，近景核对轮胎接地和琴键间隙。

## Blender 5.3.0 导出与性能门槛

本机 `--factory-startup` 查询 `bpy.ops.export_scene.gltf.get_rna_type().properties` 已确认 export_apply、export_gpu_instances、export_draco_mesh_compression_enable 默认 False，export_yup、export_texcoords 默认 True，use_selection、export_extras 默认 False。现有脚本显式打开 apply 和 Draco。旧 campus.glb 实读 12,158,508 字节，按节点索引数计算室外 260,164、室内 19,370 三角面。以下为 V2 目标，尚无实测成绩。

- [ ] 显式设置 export_format='GLB', use_selection=True, export_yup=True, export_apply=False, export_materials='EXPORT', export_texcoords=True, export_normals=True, export_lights=False, export_cameras=False。需要导出审计元数据时只写白名单 extras。构建开始断言 RNA 字段存在。
- [ ] 倒角、减面、曲线转网格、法线修复全部在母版完成一次。用 bpy.data.objects.new(name, master.data) 或 obj.copy() 共享 Mesh，材质绑定 DATA。禁用逐实例 data.copy、应用变换、独立修改器、材质副本与合并所有实例。按同父、同网格、同材质、同空间分区放置无子节点的 TRS 叶对象，约 32 m 一组。碰撞壳、地面、水、身份节点不可参与 GPU 合并。
- [ ] 基准包 export_gpu_instances=False 用 glTF 多 node 引用一个 mesh。发布候选 True 用 EXT_mesh_gpu_instancing。该开关按包生效，5.3 导出器会重组节点。只让可合并装饰共享数据，保留有名 INST_* 分组父节点，逐包核对标签与变换。扩展路径失败时显式回用共享 mesh + Babylon 常规实例，并实测 draw calls。不得将 mesh 共享本身当作 GPU 合批成功。
- [ ] 先关 Draco 验证共享，再分别以开关组合做 2×2 小样。Draco 压缩 primitive，不压实例矩阵，不保证去重。仅在 mesh 复用、实例数、形状、法线、UV、标签和本地解码均通过且传输收益成立时启用，沿用 level=6、position_quantization=16 作为起点。若组合异常优先关闭 Draco。禁止依赖 CDN 解码器。
- [ ] 统计活动 scene 可达节点。TRIANGLES 每 primitive 取 indices.count/3，无索引取 POSITION.count/3，其他拓扑先三角化。普通节点乘 1，EXT 节点乘 TRS accessor.count，三个通道存在时计数须相同，禁止再加母版。另报每个 mesh 唯一面数、纹理字节、按族展开数和实例数。八包总和含代理加头像及运行时程序模型峰值，**硬上限 1,500,000**，即使七室不同时驻留也按总和保守核算。
- [ ] 目标总计 1,280,000。室外基础与碰撞 320k、树灌 360k、车灯椅花箱等 160k、雕塑与山石 100k、七室合计 260k、头像及运行时其余 80k。单份取表中上限与族分配余额除以预计数量的较小值。先数点位再投放。预留 220k，超目标须列出原因，超硬限拒发。
- [ ] 默认下载 1k，发布常见道具 512、植物 1k，2k 只用于近景特写并实测。复用图像，ORM 合通道，保留颜色空间。先清内部面、细碎件，分材质分轮减面，保护 UV 缝、叶卡边缘、硬边和轮廓。不得减碰撞壳或蒙皮。高度误差 ≤1%，接地误差 ≤2 cm，2 m 与 10 m 两档检查黑边、破洞和闪烁。超标换低模母版或减少非关键装饰密度，禁止静默超额。
- [ ] 初版性能目标为室外 GLB ≤32 MiB、各室 ≤8 MiB。固定 1080p、同机同浏览器、50 Mbps/40 ms、冷缓存 5 次，中位可操作 ≤9 s，单室 ≤3 s。记录传输量、解析时间、首帧、峰值内存、帧时间 p95 和 draw calls。超目标先按最重纹理和批次排查，不能回退到首屏加载七室。

## 本地混元决策

任务提供的快照为 RTX 5060 Laptop 8,151 MiB，桌面和浏览器开启时空闲约 3,955 MiB，驱动 616.56，Python 3.13.6、torch 2.13.0+cu130、CUDA 13.0 可用，D 盘剩 40.8 GB、C 盘 66.0 GB。未在本轮安装或推理。[腾讯官方仓库](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) 给出形状 6 GB、形状加纹理 16 GB。

| 路径 | 判断与操作 |
|---|---|
| Hunyuan3D-2mini-Turbo 仅形状 | CPU offload 后约 5–6 GB 为估算，当前空闲仍差约 1–2 GiB。仅作可选试点，独立 Python 3.10/3.11 环境，核对 GPU 架构、torch 与卸载支持。空闲 ≥6.5 GiB 再单张、batch=1、低分辨率试鹿或雕像，记录峰值、耗时和网格质量。OOM 即停止，材质在 Blender 完成。 |
| 完整 Hunyuan3D-2 | 12–16 GB 规划区间整体超出显存。Python 3.13 下 custom_rasterizer、编译工具与 CUDA ABI 另有风险。磁盘余量不能抵消显存缺口，避免下载整套权重、构建缓存和多份环境。 |
| 首选交付 | 经授权的裁切参考图可用 [混元 Studio](https://3d.hunyuan.tencent.com/)、HF Spaces 或 Tripo，角色用 VRoid。核对当时免费额度、导出权限与再分发条款，不承诺免费。禁止上传含可识别学生或无授权的校园照片。清理、减面、检查方向与授权后投放 GLB，远端不可用时保留本地母版。 |

## 验收矩阵

建议按表执行，所有截图与报告绑定 commit、资源散列、设备和浏览器版本。失败连续三次记录根因和替代方案。带故障注入的用例独立执行，正常路径控制台错误和未处理拒绝均为零。

| 责任 / 用例 | 操作 | 通过条件 |
|---|---|---|
| B1 无界面导出 | 项目根运行 `D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render`，再运行 `python blender/scripts/verify_exports.py` | 八包可解析、无外链、外包无室内、七室各自地面和陈设齐全，无跨包泄漏。唯一 SPAWN_MAIN 还原为 (13.5,−83,0)，误差 ≤2 cm。相同输入两次统计和锚点一致。 |
| B2 共享与预算 | 100 个相同母版做四组合导出，检查 JSON/BIN、加载后实例矩阵与同视角 draw calls | 共享版 100 节点引用同一 mesh，EXT 版实例数总计 100，按材质 primitive 分批，无 100 份顶点流。浏览器显示 100 个且单批单材质单通道只需一次实例绘制。全量统计满足硬限。 |
| B3 覆盖件 | 临时副本逐一测试六个静态槽的缺件、偏心带父变换夹具、损坏、移除，另测 CC0 缓存断网和散列漂移 | 仅目标旧几何消失，保留基座、水带、琴凳等，锚点误差 ≤2 cm，方向误差 ≤1°，实例数不变。坏件预览回退且发布失败。恢复后和基线相同。 |
| A1 构建 | `npm ci`、`npm run build`、`npm run verify:dist`、`npm run preview`，另测子路径 /campus/ | manifest 有独立 vendor 和动态室内 chunk，入口静态依赖闭包不含室内模块。八包存在，无旧包、原始静态覆盖件或缓存。单独运行 build:single，断网 file:// 测进入、七室和返回。 |
| A2 冷启动 | 安装 Playwright Chromium 后运行 `npm run test:v2`，导航前记录请求，等待 isLoaded()、dismissIntro() | 仅室外模型启动，无室内、头像或外域请求。出生、HUD、水面、叶片正反面和阴影正常，截图存证。 |
| A3 七室 | 遍历配置，门口 E 和菜单各走一次，用 enterInteriorAsync 和 getActiveInterior 复核，退出再进 | 每次冷进入只取目标包，无重复并发请求，落脚和返回误差 ≤0.15 m，房间边界、灯光、地面生效。退出恢复时段，循环三轮后代理、房间灯、纹理无持续增长。 |
| A4 竞态 | route 延迟 A，连点 A、B，先放 B 后放 A。再测加载中退出、小地图、复位、404、坏 GLB 和重试 | 最后意图生效，无迟到传送或幽灵代理。失败原场景可操作，HUD 可重试。 |
| A5 头像与静态热替换 | 首次第三人称加载临时头像，延迟时切回第一人称。替换、损坏、移除后重建刷新。另加载 B3 导出包拍同机位对照 | 脚点、方向、坐走跑跳、第一人称与飞行隐藏正确，无双人，无文件不发请求。静态替换不产生源 GLB 网络请求。 |
| A6 玩法 | setPerspective、setFlying 升降着陆，testCollisionStep 穿墙与通道成对测，操控穿过球场并用 placeBallBlender、kickBall、resetBall | 两视角可控，墙阻挡、空路畅通、落地无穿透，足球移动、进球计分、复位和室内暂停均有效。 |
| A7 状态 | resetCheckins 后走完 10 点并重复，三时段各进出一次，切高低画质、地图传送、真实点击音频与 HUD | 计数 10/10 且去重，地图点同步，时段恢复，音频有用户手势后可开关，HUD 和原调试方法可用，getErrorCount()=0。 |

## 后续接口（本轮仅预留）

- Step 3 / Stage 2 在 Blender 参数分隔符后预留 `--cycles-closeup <module>`。module 为布局或建筑稳定 id，使用对应相机、米制锚点和独立剔除集合输出真实 Cycles 近景及参数记录，不改生产包或碰撞。
- Step 4 / Stage 3 保留 UV0 → TEXCOORD_0、UV2 → TEXCOORD_1 → Babylon uv2。静态光照图用无重叠第二套 UV，另表按包和节点记录 atlas、通道、强度，AO 与时段光照分离。实例优先共享局部 AO，独立烘焙须显式提供每实例 atlas 变换。
- A 后续在 `src/systems/quality.ts` 预留水面镜像开关，默认关，仅高画质室外按水面高度建立 MirrorTexture，排除自身，降档或入室释放并恢复原 WaterHandle。KTX2 后处理保留原图回退、自托管转码器，验收 UV2、MASK、色彩空间和实例扩展未丢失。
