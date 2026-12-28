# AGENTS.md — 校园 3D 探索游戏协作规范（V2 / V3）

> **新接手本仓库的 AI Agents 必读**：
> 1. 开工前请先通读 **[docs/HANDOFF.md](docs/HANDOFF.md)**（环境准备、当前精确进度 `Round 2 全量完结（W1-A/B/C + 60 FPS 性能优化 + W2-A/B 7 室重构与 GI 终验全部通过）`与工程红线）与历史施工合同 **[docs/V3_ROUND2_PRECISION_PLAN.md](docs/V3_ROUND2_PRECISION_PLAN.md)**。
> 2. **重要：`raw/` 与 `references/` 不在 Git 仓库内**（见 `.gitignore`），原始照片包 `raw/` 由项目负责人单独离线发送。将其原样放到仓库根目录 `raw/` 后，运行 `python scripts/import_references_v2.py` 即可按 `data/references-manifest.json` 一键只读重建 116 张高清 `references/`；`docs/V3_ROUND2_EVIDENCE_CATALOG.md` 中的 `RAW_ONLY` 铁证图也将自动可用。**严禁修改、删除、提交或外传 `raw/` 中任何含可识别人物的照片。**
> 3. **模型与本机环境解耦**：本仓库不绑定任何特定 AI 模型、代理工具或固定盘符路径；历史文档中出现的模型名或旧机路径仅作过程记录，请一律使用当前开发机上的模型、工具链与本机 Blender 5.x 路径。

## 协作角色与执行方式（模型无关）

- **主控 / 架构与验收角色**：负责空间布局与比例把关、建模策略、代码审查、视觉与真机验收、跨模块集成与提交。
- **实施与测试角色**：负责按明确输入/输出/验收标准完成 Web 前端、玩家控制器、UI 组件、Blender 生成器脚本、自动化测试与 Bug 修复（单代理或多代理协作均可，按当前环境自由选用模型）。
- **Blender 执行方式**：使用本机安装的 Blender 5.x（推荐 5.3+）后台命令行（`blender --background --python-exit-code 1 --python <script> -- <args>`），全部场景与 GLB 均由可复现 Python 脚本批量生成并导出，不依赖特定本地路径或 Blender MCP 插件。
- **V2 双工作流边界**：A（Web 与工程规则）只改前端、构建、脚本、规则与测试；B（Blender 与资源）只改生成器、数据清单、缓存与导出包。并行开发时双方只读 `data/interiors.json` 与 `data/campus-layout.json`，由主控统一落表，禁止越界覆盖对方交付物。

## 目录职责与边界

- `raw/`：原始参考照片，**严禁修改或删除**（已由 `.gitignore` 排除出提交）。
- `references/`：去重分类后的参考照片副本（`aerial/`、`buildings/`、`environment/`）。
- `data/`：配置驱动的校园布局、室内参数与资源清单（`campus-layout.json`、`buildings.json`、`interiors.json`、`custom-models.json`、`cc0-assets.json`）。
- `blender/`：可复现的 Blender Python 生成器、构建脚本、渲染脚本与 `.blend` 源文件。
- `assets/`：构建期源资源目录（Vite 开发模式作为 `publicDir`），**不等于完整部署集**。
  - `assets/models/campus_exterior.glb`：室外包（唯一包含 `SPAWN_MAIN`、水面与室外阴影清单）。
  - `assets/models/interiors/<id>.glb`：七个室内包，id 精确为 `auditorium, canteen, gym, dorm, art_studio, classroom, office`。
  - `assets/models/campus.glb`：历史单包，仅作对照，**禁止进入 `dist/`**。
  - `assets/custom_models/<slot>.glb`：用户提供的覆盖件输入，**构建过程禁止覆盖或删除**；仅 `student_avatar.glb` 可在运行时/部署中出现。
  - `assets/env/campus_sky.hdr`、`assets/draco/*`：HDRI 与同源 Draco 解码器。
  - `assets/textures/`：程序化/CC0 贴图源，仅供 Blender 制作或开发对照，**不打入 `dist/`**。
  - `.cache/`：CC0 下载与母版缓存，**不打入 `dist/`**。
- `src/`：Babylon.js + TypeScript + Vite 网页游戏源码。
- `screenshots/`：真实 Blender 渲染图与真实浏览器运行截图（**禁止用 AI 生成图冒充**）。
- `docs/`：项目状态、决策、交接与资源许可记录；`docs/V2_ASSET_LICENSES.md` 逐件记录 CC0/第三方资源的作者、来源、授权、获取日、SHA-256 与加工过程。

## 关键工程契约（V2）

1. **坐标系**：Blender 为右手 Z-up（X=东，Y=北，Z=上）；导出 glTF 启用 `export_yup=True`；八包均保留世界米制坐标与 glTF 根转换，逻辑点仅通过现有 `coords.ts` 转为 Babylon `(-x, z, -y)`。Babylon.js 碰撞由导出的 `COLLIDE_*` / `GROUND_*` 网格烘焙独立代理生成，确保与几何体严格同步。

2. **命名约定**：
   - `COLLIDE_*`：静态实体建筑/墙体/看台/柱体，原网格 `collisionGroup=2, collisionMask=0`，世界烘焙阻挡代理 `group=1, mask=0`。
   - `COLLIDE_PROXY_*`：纯碰撞壳，隐藏渲染（`isVisible=false`）、保留代理、不投影、不参与阴影贴图。
   - `GROUND_*` 与 `INTERIOR_*_GROUND`：地面/道路/草坪/跑道/球场/室内地板；地面探测代理 `group=2`。每个室内包必须含可查父链的 `INTERIOR_*_GROUND`。
   - `WATER_*`：镜面水池水面（视觉反射/透明，仅室外包）。
   - `INST_*`：可复用/实例化植被与灯具对象，支持 glTF 共享 Mesh、`InstancedMesh` 与 `EXT_mesh_gpu_instancing` thin instances。
   - `DECOR_*`：非碰撞装饰物与远景天际线塔楼。
   - `SPAWN_MAIN`：空标记，仅存在于室外包（初始出生点参考）。
   - 室内包不得依赖 `AUD/ART/CLASS` 等历史缩写作运行时 id 推断，必须使用上述七个精确 id。

3. **拆包部署（标准交付）**：
   - 默认 `npm run build` 生成可部署到子目录（如 `/campus/`）的 `dist/`，通过 HTTP(S) 访问；所有运行依赖同源，禁止运行时 CDN（Draco 解码器本地化），网络获取只发生在显式准备步骤（如 CC0 下载脚本）。
   - 首屏只加载 `models/campus_exterior.glb`，**不得在首屏请求七个室内包、头像或外域资源**。室内模块 `src/world/loadInterior.ts` 必须由 `import("../world/loadInterior")` 动态引入并生成独立懒加载 chunk。
   - Vite 插件白名单复制到 `dist/` 的仅限：`models/campus_exterior.glb`、`models/interiors/<7 id>.glb`、`env/campus_sky.hdr`、`draco/*`，以及存在时的 `custom_models/student_avatar.glb`。**禁止复制** `campus.glb`、原始静态覆盖件（`custom_models/` 下除头像外的槽位）、`textures/`、`.cache/`、`raw/`、`references/`。缺件时标准构建必须报清晰错误并列出缺失路径。
   - 构建产物开启 Vite manifest；JS 至少拆分 `babylon-core`、`babylon-loaders` 与应用入口，入口静态依赖闭包不得包含室内加载模块。`npm run verify:dist` 校验上述约束、八包/HDR/Draco 存在性、禁用文件与精确体积。
   - 旧 `npm run build:single` 为可选离线单文件：继续 `inlineDynamicImports`、禁用 `manualChunks`，将八个 GLB 以相对部署路径为键压缩为 gzip 数据表，通过 `window.__CAMPUS_INLINE_ASSET_RESOLVER__` 按需解压并缓存 Blob URL（页面卸载时释放），保留 HDR 与本地 Draco 解码器内联。

4. **性能预算（V2 放宽后）**：
   - 取消旧版 20 MB 总包、30 万面与外部 CC0 / 图生 3D 的绝对禁令。
   - **硬上限**：八包总和含烘焙代理、头像及运行时程序模型峰值不超过 **1,500,000 展开三角面**（按实际实例计数；即使七室不同时驻留也按总和保守核算）。目标总计 1,280,000 面：室外基础与碰撞 320k、树灌 360k、车灯椅花箱等 160k、雕塑与山石 100k、七室合计 260k、头像及运行时其余 80k。
   - 传输体积目标：室外 GLB ≤ 32 MiB，各室内 GLB ≤ 8 MiB；冷启动首屏只传输室外包。超目标须先排查最重纹理与批次，**禁止回退到首屏加载七室**。
   - 保持 glTF loader `createInstances = true`，注册 `EXT_mesh_gpu_instancing`；按实际 `InstancedMesh` 与 thin instance 数量统计实例，禁止用一个实例批次的大包围盒参与碰撞。
   - 叶片材质导出 `MASK` + doubleSided：运行时保留源 `alphaCutOff`（缺失时 0.42），设置 `PBRMATERIAL_ALPHATEST`、`backFaceCulling=false`、`twoSidedLighting=true`、`useAlphaFromAlbedoTexture=true`、`albedoTexture.hasAlpha=true`；仅作用于明确叶片/植被材质，不得破坏 UV 平铺、玻璃混合与水面材质。材质规则只处理当前容器材质，禁止遍历改写全场 `scene.materials`。

5. **室内运行时事务**：
   - 先离场解析校验（`LoadAssetContainerAsync`，检查 `INTERIOR_*_GROUND`、有限世界包围盒、入口下方可探测表面），再在单帧内同步挂载、启用代理、切换 `groundProbeMeshes` / `controller.setProbeMeshes`、应用房间边界/灯光/出生朝向，最后更新 HUD、ambientFx、livingWorld、football、checkins。
   - `enterInterior(id): boolean` 同步返回请求是否获接纳；`enterInteriorAsync(id): Promise<boolean>` 在落地后完成；重复目标共用 Promise。每次新目标递增 epoch；退出、传送、复位、视点切换即使 active 为空也撤销 pending。过期结果只释放，不得清空新状态；失败清理半成品并允许重试。active 始终只指已落地房间。
   - 退出先恢复室外探针，再恢复室外灯光/边界并返回 `exteriorReturnPos/LookAt`；A→B 直接切换成功后释放旧房间。仅销毁房间自有代理、容器、材质与纹理，**绝不销毁共享 HDRI 或室外材质**。室外常驻。
   - 玩家碰撞保持 `group=1, mask=1`；室内 `COLLIDE_*` 原网格 `group=2, mask=0`，烘焙阻挡代理 `group=1`；室内地面探测代理 `group=2`。

6. **运行时自定义头像**：
   - 头像槽 `assets/custom_models/student_avatar.glb` 仅在虚拟清单 `virtual:campus-v2-manifest` 检测到文件存在且角色首次进入第三人称可见时异步加载；逐帧检查可见性，避免第一人称/飞行出现双人或穿模。
   - 归一化底心与 `avatarSlot.heightM`，按 `forward` 经坐标映射后旋至控制器前方并叠加 `yawDeg`；保留骨架根与蒙皮，禁用自动播放与根运动；按大小写无关的 `idle/walk/run/jump/sit` 切换原地动画，缺片回 `idle` 或静态姿态；任何无文件、解析失败、超面数预算均回退程序角色。
   - VRoid 导出的 VRM 必须先转换为标准 GLB 并核对材质与授权，仅改文件后缀无效。开发时新增模型文件需重启 Vite，替换已有文件刷新页面，生产环境需重新构建并更新缓存版本。
   - 静态覆盖件（孔子像、鹿、舞狮、假山、自行车、钢琴）由 B 在 Blender 导入阶段替换并重新导出，运行时不为它们发起源 GLB 请求，A 不修改 B 的交付物。

7. **资源来源与授权追踪**：
   - CC0 资源通过 `data/cc0-assets.json` 登记，缓存目录 `.cache/campus/`，发布启用的资源必须有可追溯散列并记录于 `docs/V2_ASSET_LICENSES.md`（作者、来源 URL、授权、获取日期、SHA-256、加工步骤）。
   - 覆盖件由 `data/custom-models.json` 登记，用户投放的 `assets/custom_models/` 原件只读；`licenseRef` 仅未投放的本地预览可为空，正式发布使用的文件必须能追溯授权。
   - 发布不得上传含可识别学生或未授权校园照片到外部生成服务。

8. **玩法与接口兼容**：保留第一/第三人称、飞行、足球（G 射门 / Shift+G 抽射 / B 复位）、10 打卡点、7 室内、3 时段、小地图传送、Web Audio、HUD 与 `window.__campusDebug` 全部既有方法签名；新增 `getInteriorLoadState()`、`enterInteriorAsync(id)`，`getStats()` 增加 `packageName`、`collisionProxyCount`、`instanceCount`、`avatarSource`、`activeTextureCount`。

9. **连续失败上限**：同一问题连续失败 3 次后必须记录根因与替代方案，不无限循环重试。

10. **构建与验收命令**：
    - `npm run typecheck`（`tsc --noEmit`，必须 0 错误）
    - `npm run build`（标准拆包到 `dist/`）
    - `npm run verify:dist`（校验 chunk 拆分、懒加载、八包/HDR/Draco 与禁用文件）
    - `npm run preview`（本地预览，含子路径部署验证）
    - `npm run build:single`（可选单文件 HTML，输出到 `release/`）
    - 所有截图与报告绑定 commit、资源散列、设备与浏览器版本；正常路径控制台错误和未处理拒绝均需为 0。
