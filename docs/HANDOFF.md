# 跨开发者 & AI Agents 接棒指南（HANDOFF.md）

> **最后更新**：2026-12-28（第二轮精修 `Round 2` 全量完结：`W1-A/B/C` + 60 FPS 性能优化 + `W2-A/B` 7 室比例重塑与 Cycles RGB GI 终验全部通过）
> **面向读者**：接手本项目的下一任开发者及其 AI Agents（不绑定特定模型、编辑器或操作系统）。
> **环境说明**：历史文档（如 `PROGRESS.md`、`V3_ROUND2_*`）中若出现过往会话使用的模型名或旧机本地路径，仅作历史记录，请直接替换为本机可用的模型、工作目录与 Blender 路径。

---

## 1. 先领离线照片包：`raw/` 与 `references/` 恢复步骤（必做！）

由于原始校园实景照片体积大且包含需本地保密的素材，`.gitignore` 已将 **`raw/`** 与 **`references/`** 排除出 Git 仓库与 PR——**这两份目录不会随 Git clone/PR 自动出现，将由项目负责人单独离线发给你**。

收到 `raw/` 照片包后，请按以下 3 步落盘（**全程对 `raw/` 严格只读，严禁修改、重命名、删除或上传含可识别学生照片到外部生成服务**）：

1. **原样放至仓库根目录 `<repo>/raw/`**，核对以下两个路径存在：
   - `<repo>/raw/校园建模参考素材/`（内含 1,907 个 `P-ID` 照片目录，连同根目录文件共 `1,931` 个文件）
   - `<repo>/raw/照片索引.xlsx`
2. **一键只读重建 116 张高清 A 级 `references/` 精选库**：
   ```powershell
   python scripts/import_references_v2.py
   ```
   该脚本不会修改 `raw/`，会自动校验并按 [data/references-manifest.json](../data/references-manifest.json) 无损生成 `references/{plans(12), aerial(6), buildings(21), interiors(48), environment(29)}/`（含建筑线稿 GIF 末帧提取、白底合成与扩展名校正）。
3. **直接核对第二轮 113 张实景铁证**：
   - [docs/V3_ROUND2_EVIDENCE_CATALOG.md](V3_ROUND2_EVIDENCE_CATALOG.md) 已完成全部 1,907 张原图的逐张目检筛选：41 张已映射到 `references/`，另 72 张标记为 `RAW_ONLY`（如教学楼西向无门敞开走廊 `P013876/P013863`、南向 3 级小台阶 `P013888/P013875/P013900`、操场西北→食堂 12 级大台阶 `P008049`、行政接待室唯一全景 `P000327` 等），放好 `raw/` 后所有相对/同构路径即可直接读取查看。
   - **路径小提示**：历史实景目录里若出现旧机器的绝对路径前缀，替换为当前仓库根目录即可（所有照片均按 `raw/校园建模参考素材/...` 与 `references/...` 组织）。
   - 如另需历史早期 15 张无 P-ID 参考图（如 `aerial_real_oblique.jpg`、`supp_01.webp`、`supp_15.png`），可一并向负责人索取放入 `references/`。

---

## 2. 本地工具链与环境准备

- **Node.js (v20+)**：`npm install`
- **Python (3.11+)**：用于纹理生成、导出审计与 Playwright 真机 GPU 验收：
  - `pip install playwright pillow openpyxl`（如使用 Playwright 需 `playwright install chromium`）
- **Blender 5.x**（推荐 5.3+，用于后台可复现建模、导出 GLB 与 Cycles RGB GI 光照图烘焙；将下方 `blender` 替换为本机可执行文件路径或加入 `PATH`）：
  ```bash
  blender --background --python-exit-code 1 --python blender/scripts/build_campus.py -- --only-exterior --no-render
  ```
- **CC0 材质与模型缓存**（`.cache/campus/` 也不入 Git）：
  - 当前仓内 `assets/textures/cc0/` 与 `assets/models/*.glb` 均已就绪，直接开发/构建前端无需重新下载；
  - 仅在需要重跑 Blender 全量资产构建且提示缺 `.cache/campus/` CC0 母版时，先运行 `python blender/scripts/fetch_cc0.py` 与 `python blender/scripts/fetch_cc0_assets.py`（注意 `fetch_cc0.py` 已做保护，不会覆写 `docs/V2_ASSET_LICENSES.md` 第 5 节音频台账）。
- **常用工程验证命令**：
  ```powershell
  npm run typecheck           # tsc --noEmit（必须 0 错误）
  npm run build               # tsc + vite build + Draco-16 压缩 dist/models/**
  npm run verify:dist         # 校验 chunk 拆分、懒加载室内、8 包 GLB + HDR + Draco 与禁用文件
  npm run preview             # 本地预览 dist/
  python blender/scripts/verify_exports.py   # 纯 Python 8 包 GLB 体积/面数/节点/SHA 严格审计
  ```

---

## 3. 当前仓库精确状态快照

### 已稳定合入 `master` 的基线（`444f6b7`）
- **V2 8 包拆包架构 + Cycles RGB GI**：室外包 `assets/models/campus_exterior.glb` + 7 间独立按需懒加载室内包 `assets/models/interiors/{auditorium,canteen,gym,dorm,art_studio,classroom,office}.glb`。
- **V3 自由校园模式（Slice 1–3 + 反塑料感精修 + 6 室 0 纹理视差窗景）**：报告厅黑钢琴双模式/录音/离厅余韵、体育馆与室外篮球投篮+计分牌、海鸥翼主席台广播点歌+巨幅 LED、明信片相机、教室 4:1 智慧黑板/番茄钟/细雨、食堂 14:1 菜单灯箱/PBR 五格餐盘/语音、晨池喂锦鲤/鹿苑/单车骑行、极简 HUD/互动地图/横竖屏手机适配、6 室真景深视差窗景与立体窗框。
- **1#–8# 官方楼名全量纠偏（`007a152`）**：`1# 麓山楼`、`2# 麓学楼`、`3# 麓问楼（含标准教室）`、`4# 麓思楼`、`5# 麓辨楼`、`6# 麓知楼（寝室）`、`7# 麓行楼（体育馆·食堂）`、`8# 麓艺楼（艺术馆·报告厅）`。
- **Phase E1 外景视觉大换代（`444f6b7`）**：1#–8# 无边框 3D 钴蓝立体字楼牌、1024² 现代细条陶土砖、明亮双色花岗岩广场、教学楼浅灰防水平屋面、45° 镂空斜栅栏围墙、麓山楼挑高大厅 LED/前台、东连廊密排红棕铝方通+灯带、中轴 4 联宣传栏、沁园叠石+“沁园”红字景石、WebGL 物理玻璃视差与黄昏自习灯海（`windowGlassPlugin.ts`）、校外空气透视雾化（`aerialHazePlugin.ts`）、双水池分化反射、长沙双层晚霞云与建筑摄影级 33³ LUT。

### 本 PR 最新进度（Round 2 全量完结：`W1-A/B/C` + 60 FPS 性能优化 + `W2-A/B` 7 室比例重塑与 Cycles RGB GI 终验全绿！）
第二轮精修已按合同 [docs/V3_ROUND2_PRECISION_PLAN.md](V3_ROUND2_PRECISION_PLAN.md) **完整收官全部五道关口（W1-A → W1-B → W1-C → W2-A → W2-B）**，并完成运行时渲染性能大优化，实机 60 FPS 锁满。

**已落地并全量验通的核心交付**：
1. **Wave 1 全室外精确重构与 Cycles RGB GI 烘焙冻结（`W1-A` + `W1-B` + `W1-C`）**：
   - 4 栋教学楼（2#–5# `B5/B4/B3/B2_TEACHING`）共型重构：拆除全部虚构玻璃大门与截断墙，落实西向操场无门敞开一楼走廊（`Z=0.420` + 西坡）、西楼梯间东移 `6.4 m` 至 `X=32.600`、正南 3 级带黄条石台阶与左柱竖匾（2#/4#「於斯悟道」、3#/5#「盛世肇贤著」）、东西双井 `4×8=32` 组折返梯与 2F 东口接通连桥；
   - 1#/6#/7#/8# 与 5# 附楼纠偏：1# 四层东翼 + 五层齐平西门框 + 四排玻璃体（15 组折返梯，全校 47/47 组）；7# 台地抬升 `2.725 m` + 12 级操场宽大石台阶 + 1:12 东坡 + 东缘折返梯 + 体育馆斜梯 + 东山墙玻璃门；8# 西墙内凹双开玻璃门与 2 级台阶；5# 东侧单层红砖附楼；
   - 5 片连续短版室外篮球场（`C=-63+26i`）+ 连续二层玻璃护栏东连桥与 6 条支桥 + 分区/打卡/小地图/同层门控联动；
   - 室外 Cycles RGB GI 多层隔离烘焙（62 建筑/桥梯 + 22 地表接收体零叠光），源包 **`20.03 MiB` / 25 MiB**（扣光图 `18.60 MiB / 23 MiB`，余 +4.40 MiB），部署 Draco-16 **`7.57 MiB` / 12 MiB**（SHA-256 `acb54469...` / `d615c0f2...` 全程冻结未变）。
2. **运行时 60 FPS 性能大优化（全程保留 SSAO2 / 水池镜面反射 / Cycles GI / 高画质后处理）**：
   - 运行时 `batchExterior` 合批同几何/同材质 `EXT_mesh_gpu_instancing` 与静态单子网格、`scene.getActiveMeshCandidates` 排除隐藏/碰撞代理且进室内跳过室外冻结网格（零阴影采样器警告）、水池镜面视锥与反射边界解析裁剪、AMD/Intel 核显识别与高分屏 DPR 像素预算封顶、`proxy.surroundingMeshes` 精准绑定碰撞组 1；
   - `tests/bench_pond.py` 四景全部锁死 **`60.0 FPS` / `p95 16.7–16.8 ms`**（`pond` `470` / `walking` `517` / `gate` `587` max `674` / `aerial` `630` draws，Draw Calls 下降 47%–60%）；1080p DPR 1.5/2.0 锁鼠标实走由 `38–40 FPS (p95 50 ms)` 跃升至 **`59.6–60.0 FPS (p95 16.8 ms)`**。
3. **Wave 2 全 7 间室内真实比例重塑与 Cycles RGB GI 终烘（`W2-A` 三批 + `W2-B`）**：
   - **批次 ①**：`dorm`（`4.0×6.4×3.15` 8 人标准寝室 4 组上下铺 + 8 组翻板桌柜 + 编号储物柜 + 敞开阳台，3,060 面）、`office`（`7.6×9.0×3.45` 纵深布局 + 北墙双三格窗 `OFFICE_NORTH_WINDOWS` 无镜像视差，10,935 面）、`art_studio`（`8.4×10.8×4.30` 东 3 窗 + 西双门蓝板 + 南石膏格架 + 4×3 画架与圆凳 + 西风管，9,896 面）；
   - **批次 ②**：`canteen`（`30×32×4.20` 6 北窗 + 3 东窗 + 22.5 m 连续菜单灯箱 + 5×4 餐桌 + 新餐盘/就座锚点，8,906 面）、`gym`（`36×24×10.50` 8 榀桁架 + 独立 28×15 比赛线 + `5.50 m` 墙架解耦悬臂篮架 + 蓝帘高窗 + 计分牌/西大屏，5,860 面）；
   - **批次 ③**：`classroom`（`8.4×10.8×3.65` 西墙 2 扇三等格大窗 `W1/W2` + 6 段零穿框细雨 + 7×6 课桌椅 + 9 灯 4 扇，17,848 面）、`auditorium`（`20×26×9.20` 18 排 × 28 座共 504 把 60 面 GPU 实例化座椅 + 中央净道 + 双侧 4 级登台台阶 + 后排 `Z=3.06` 出生 + 第 5 排与琴凳/88 键精确联动，35,922 面）；
   - **W2-B 7 室 Cycles RGB GI 烘焙与锁定**：7 室合计展开面 **`92,427 / 150,000`**，八包总展开面 **`806,881 / 1,200,000`**，整站 `dist/` **`17.73 MiB`**（7 室部署总计仅 `2.43 MiB`）；[verify_rgb_lightmaps.py](file:///D:/lsmxh/tests/verify_rgb_lightmaps.py) 16/16 通过，[verify_exports.py](file:///D:/lsmxh/blender/scripts/verify_exports.py) 更新全部 7 室 SHA-256 锁表后 **`VERIFY_EXPORTS: PASS`**。
4. **W2-B 最终全量回归（全部 `EXIT 0`，481/481 全绿，0 错误，0 纹理泄漏 `244 → 244`）**：
   - `verify_exports.py`、`typecheck`、`build`、`verify:dist`、`verify_rgb_lightmaps.py`：**ALL PASS**
   - `verify_v2.py --gpu`（**323/323**）、`verify_v3_exterior_e1.py`（**45/45**）、`verify_v3_windows.py`（**34/34**）、`verify_v3_slice1.py`（**26/26**）、`verify_v3_craftsmanship.py`（**17/17**）、`verify_v3_slice3.py`（**14/14**）、`verify_v3_slice2.py`（**12/12**）、`verify_v3_ux_landscape.py`（**10/10**）、`bench_pond.py`（**四景 60 FPS**）：**9/9 全部 ALL PASS**。

---

## 4. 下一任 Agent 后续演进建议

Round 2 五道关口与 60 FPS 性能优化均已全部完结，后续可按需直接开展下一阶段迭代：
- **合入主干与部署上线**：复核 [PR #1](https://github.com/ywtang199-lang/LM3D/pull/1) 合并至 `master`，通过 `npm run build && npm run verify:dist` 输出标准静态包部署至根路径或 `/campus/` 子路径。
- **可选进一步扩展**：
  - 故事模式 / 校园任务剧情线与更多 NPC 互动；
  - 资产 KTX2 纹理压缩（如接续 `ROUTE_A_PHASE4_STAGE3` 计划，注意保持 `loadGlbContainer` 扩展口与全贴图 4 的倍数约束）；
  - 补充实测水准/激光测距数据后，按独立变更单微调建筑细节。

---

## 5. 必须死守的工程红线与避坑备忘

1. **预算红线（`verify_exports.py` 硬门禁）**：
   - 室外展开三角面 `<= 1,050,000`；八包展开面 `<= 1,200,000`（含运行时烘焙代理与头像峰值 `<= 1,500,000`）；
   - **预算水位**：扣除光照图后的室外源包上限 `23 MiB`，经 W1-B 围墙/楼牌/四楼共享母版优化后当前为 `18.60 MiB`（净余 **`+4.40 MiB`**，完整含光图源包 `20.03 MiB / 25 MiB`）；后续进入 Wave 2 时**严禁再改动室外包**，单室源/部署包严守 `<= 8 MiB`、七室合计展开面 `<= 150,000`；
   - 完整室外源包 `<= 25 MiB`、`dist` Draco-16 室外 `<= 12 MiB`、每室 GLB `<= 8 MiB`、室外非光图 `<= 162`（当前 `157`）；
   - 所有新增贴图宽高必须是 **`4` 的倍数（优先 `2^n`）**，文字/标线图命名遵循 `TIER3_TEXT_LINE_RE`（`school_sign*`、`notice_board*`、`window_glass*` 等），保持与后续 KTX2 压缩阶段 100% 兼容。
2. **坐标系与渲染安全**：
   - Blender 右手 Z-up `(x, y, z)` 仅经 `src/world/coords.ts` 映射为 Babylon `(-x, z, -y)`；
   - 室外材质在 `src/world/loadCampus.ts` 冻结（`mat.freeze()`），任何新 `MaterialPluginBase` 必须在冻结前挂载并沿用 `PondWaterPlugin` / `WindowGlassPlugin` / `AerialHazePlugin` 的 `hardBindForSubMesh` 写法；
   - 切勿修改 `loadGlbContainer`（保护后续 Stage 3 KTX2 扩展点）。
3. **零回归契约**：
   - 冷启动首屏严禁请求 `/audio/`、`/models/interiors/` 或任何外域 CDN；
   - 退室后 `activeTextureCount` 相对基线必须精确归零（`delta === 0`），绝不销毁共享 HDRI 或室外材质；
   - `raw/` 与 `assets/custom_models/*` 严禁覆写或删除。

---

## 历史归档 · 交接 1：网页游戏 MVP 前端架构（2026-12-19，已完结）

- **目标**：在 `D:\lsmxh` 中搭建基于 **Vite + TypeScript + Babylon.js** 的第一人称校园探索网页游戏，直接加载 `assets/models/campus.glb`（Vite `publicDir: "assets"` → `/models/campus.glb`）。
- **允许修改范围**：`package.json`、`tsconfig.json`、`vite.config.ts`、`index.html`、`src/**/*`。
- **禁止修改范围**：`raw/`、`references/`、`blender/`、`assets/`、`data/`、`docs/`。
- **输入契约**：
  - `assets/models/campus.glb`（可能稍后由主控生成完成，前端需具备优雅加载态与加载失败提示）
  - 网格命名前缀：`COLLIDE_*`（启用碰撞与 `checkCollisions = true`）、`GROUND_*`（地面支持）、`WATER_*`（镜面水池材质强化）、`DECOR_*`（无碰撞）、`INST_*`（植被/灯具）
  - `data/campus-layout.json`（可选运行时读取预设观景点/小地图建筑轮廓，建议直接从 `/data` 或静态 import `../data/campus-layout.json` 读取，确保 Vite 打包可用！）
- **验收标准**：
  - `npm run build` 成功（零 TypeScript/Vite 错误）
  - WASD 移动、鼠标视角（PointerLock）、ESC 释放鼠标、Shift 奔跑、Space 跳跃、重力、建筑/地面碰撞、防掉出边界
  - 窗口自适应、简洁青春校园风格 HUD（操作提示、小地图、画质切换、预设视角传送、出生点复位、FPS/性能指示）
  - 暴露 `window.__campusDebug` 以便 Playwright 自动化视觉回归测试（移动相机/玩家到指定位置与朝向、获取加载状态/三角面数/FPS/控制台错误计数）
