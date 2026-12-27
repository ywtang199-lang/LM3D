# 跨开发者 & AI Agents 接棒指南（HANDOFF.md）

> **最后更新**：2026-12-27（第二轮精修 `Round 2 · W1-A` 样板落盘节点）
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

### 本 PR 最新进度（Round 2 · `W1-A` 样板已过 259/259 GPU 验收，剩 3 项审校收口待进 `W1-B`）
第二轮精修核心解决 **「每个建筑确切位置与教学楼无门双入口/楼梯间重构」** 及 **「7 间室内真实比例重塑」**。

**开工前必读三份接棒文档（已定稿，请直接按合同执行，不要推倒重来）**：
1. **[docs/V3_ROUND2_PRECISION_PLAN.md](V3_ROUND2_PRECISION_PLAN.md)** — **唯一权威施工与验收合同**（261 行，全部坐标、窗洞、V3 活动联动、灯光、五道审查关口与预算红线已统一锁定）。
2. **[docs/V3_ROUND2_GEOMETRY_AUDIT.md](V3_ROUND2_GEOMETRY_AUDIT.md)** — 代码行级建筑/室内偏差与耦合审计。
3. **[docs/V3_ROUND2_EVIDENCE_CATALOG.md](V3_ROUND2_EVIDENCE_CATALOG.md)** — 113 张核心 P-ID 实景证据目录。

**本 PR 已落地并实测通过的 `W1-A` 改动**：
- **仅对 `3# 麓问楼 (B4_TEACHING)` 启用样板开关**（`blender/generators/buildings.py:is_r2_teaching_wing` → `blender/generators/buildings_r2.py`），其余楼保持原状：
  - 彻底拆除 3# 教学楼所有虚构黑框双开玻璃大门与走廊截断墙；
  - 落实**朝操场（西向）无门敞开一楼走廊**（`Z = 0.420` + 西坡 `0 → 0.420`）、**西楼梯间东移 `6.4 m` 至 `X = 32.600`**、**西楼梯间正南侧 3 级石材小台阶**（带防滑黄条、左柱黑底金字竖匾「盛世肇贤著」、无门无雨棚）、东西双井共 16 跑折返楼梯（每井 96 级 + 8 扇北三格窗）、分段朝上 `GROUND_*` 探针，以及封严的闭门/窗台阻挡代理（`COLLIDE_PROXY_B4_TEACHING_INFILL` 覆盖至 `v = 4.14..4.64`）；
  - 更新 `blender/generators/{teaching_modules,materials,environment}.py` 与 `assets/textures/b4_column_plaque.png`（`96×600`）；
  - **关键实测**：导出灰模 `assets/models/campus_exterior.glb` **`24,111,904 B`（`22.995 MiB`）**（严守 `<= 23 MiB` 扣光图源包红线，余 `5,344 B`）、展开面 **`918,512 / 1,050,000`**（八包合计 `975,305 / 1,200,000`）、室外图像 `157 / 162`、**7 室 GLB SHA-256 7/7 原样未动**；
  - **注意**：当前 `campus_exterior.glb` 为 **W1-A 灰模导出，尚未执行最终室外 Cycles RGB GI 烘焙**（按合同留待 `W1-C` 统一重烘，避免中途白跑 3.5 分钟 Cycles）。
- **运行时楼梯步行与二层防误触**：
  - `src/player/fpsController.ts`：水平移动 `0.14 m` 子步推进 + `0.24 m` 下楼贴阶 + 收紧 `tryStepUp`（`g > prevFeetY + 0.012` 防止平地沿窗台渗入窗洞）；
  - `src/systems/interiors.ts`：门口触发新增同层高差门限 `|playerFeetZ - exteriorDoor[2]| <= 0.60`，杜绝在 2F 走廊正上方误触 1F 教室；
  - `data/interiors.json`：已同步 `classroom` 的 `exteriorDoor`/`exteriorReturnPos`/`exteriorReturnLookAt` 至 `Z = 0.42`。
- **W1-A 实机 GPU 验收已跑通**：已通过 `npm run typecheck && npm run build && npm run verify:dist`（`dist/models/campus_exterior.glb` **`7,461,736 B` / `7.12 MiB`**）以及 `python -u tests/verify_r2_w1a.py`（**259/259 PASS**，0 错误、0 纹理泄漏 `191 → 191`，4 张真机截图与报告保存在 `screenshots/r2_w1a/`）。

---

## 4. 下一任 Agent 建议接棒顺序（直接照做）

严格遵循 [V3_ROUND2_PRECISION_PLAN.md](V3_ROUND2_PRECISION_PLAN.md) 的五关口节奏：

1. **关口 1 · 完成 `W1-A` 最终审校 3 项收口（无需重跑 Blender 导出）**
   当前 3# 样板几何、4 张实机截图与 259/259 实走均已认可，关口 1 仅剩以下 3 项代码/测试收口即可正式放行 `W1-B`：
   - **P0-1 (`blender/scripts/verify_exports.py` ~L1874)**：为 `B4_TEACHING` 单独核验 8 组折返梯（16 跑）、8 扇北三格窗、2 处顶封及 0 旧门/旧幕墙，保留 `B5/B3/B2/B6` 原有断言，确保 `python blender/scripts/verify_exports.py` 全绿 PASS（当前因 B4 已拆旧门/改新梯，旧楼梯与旧幕墙 2 条断言会报错）。
   - **P0-2 (`src/player/fpsController.ts` ~L1248)**：把 `STEP_DOWN_MAX = 0.24` 下楼贴阶收紧为**仅限楼梯/台阶踏面及其相邻同楼平台**（不可对普通马路牙子等任意较低地面吸附），并补普通路缘、跳跃与自由落体负向回归。
   - **P1-3 (`tests/verify_r2_w1a.py` ~L669+)**：增加扣光图后 `<= 23 MiB`（`24,117,248 B`）独立字节断言；补测东坡 `X=70..72.50` 双向、2F 东口护栏防坠、西侧办公室木门与梯井北窗负向阻挡、双井奔跑（Shift）与第三人称上下楼、路缘/跳跃/自由落体不贴阶回归，以及四楼复制预算预估。
   - 收口后重跑确认全绿：
     ```powershell
     python blender/scripts/verify_exports.py
     npm run typecheck && npm run build && npm run verify:dist
     python -u tests/verify_r2_w1a.py
     ```
2. **关口 2 · 执行 `W1-B`（全室外建筑与场地落地）**
   - 将 `is_r2_teaching_wing` 放开至全部 4 栋教学楼（`B5_TEACHING / B4_TEACHING / B3_TEACHING / B2_TEACHING`），注意同步各栋南口道具避让与竖匾文字；
   - 按合同 `§1.2–§1.4` 依次完成：`1#` 东翼 4 层（西框保 5 层齐平）、`6#` 6 层、`7#` 西北台地抬升 `2.725 m` + 操场北弧外 12 级宽大石台阶（`X=-75..-65, Y=59.33..63.05`）+ 东坡/折返梯 + 东山墙玻璃门、`8#` 西侧玻璃双门、**5 片短版连续篮球场**（联动 `sports.py`、`data/campus-layout.json`、`src/sandbox/activities/basketball/basketballActivity.ts`、`src/ui/minimap.ts`、`src/ui/hud.ts`）、**二层玻璃护栏东连桥**、`5#` 东侧单层附楼占位，以及 `src/world/zones.ts` / `src/systems/checkin.ts` / `data/interiors.json` 全部外部字段；
   - 同步排查 Phase E1 留档的 `bench_pond.py` Draw Calls 偏高问题（`942–1,264` draws → 详见合同 `§4.2`，实测围墙批次与镜像反射后合并优化，力争回拉近 60 FPS）。
3. **关口 3 · 执行 `W1-C`（室外 Cycles RGB GI 重烘与冻结）**
   ```bash
   blender --background --python-exit-code 1 --python blender/scripts/build_campus.py -- --only-exterior --no-render
   blender --background --python-exit-code 1 --python blender/scripts/bake_lightmaps.py
   node scripts/pack_lightmaps.mjs
   python blender/scripts/verify_exports.py
   npm run typecheck && npm run build && npm run verify:dist
   python -u tests/verify_rgb_lightmaps.py
   python -u tests/bench_pond.py
   python -u tests/verify_v2.py --gpu
   ```
   - 室外全套验收通过后冻结室外包（后续 Wave 2 严禁再动室外包！）。
4. **关口 4–5 · 执行 `W2-A` & `W2-B`（7 间室内真实比例重塑与 GI 重烘终验）**
   - 按合同 `§2` 分三批改造 `blender/generators/interiors.py`：`dorm (8人间) / office (7.6×9 纵深+北双窗) / art_studio (8.4×10.8×4.3)` → `canteen (30×32×4.2) / gym (36×24×10.5 篮架与墙解耦)` → `classroom (8.4×10.8×3.65, 2扇三格西窗) / auditorium (18排×28座)`；
   - **同步联动（缺一不可）**：`data/interiors.json`、`src/sandbox/activities/windows/windowRegistry.ts`（含 `OFFICE_NORTH_WINDOWS`）、`classroomAtmosphere.ts`（6 段净雨区）、`classroomActivity.ts`、`canteenActivity.ts`、`basketballActivity.ts`、`pianoActivity.ts`、`blender/scripts/bake_interior_lightmaps.py`（重排室内灯位）；
   - 7 室全部重导并执行 `bake_interior_lightmaps.py` + `node scripts/pack_interior_lightmaps.mjs`，核验无误后按新打包 GLB 更新 `blender/scripts/verify_exports.py` 中的 `MODULE2_INTERIOR_SHA256`，跑通全套 `verify_v2 --gpu` + `verify_v3_*` 回归收官！

---

## 5. 必须死守的工程红线与避坑备忘

1. **预算红线（`verify_exports.py` 硬门禁）**：
   - 室外展开三角面 `<= 1,050,000`；八包展开面 `<= 1,200,000`（含运行时烘焙代理与头像峰值 `<= 1,500,000`）；
   - **极易踩坑**：扣除光照图后的室外源包上限 `23 MiB`，当前 `W1-A` 仅余 **`5,344 B`**！W1-B 新增楼梯/连桥/栏杆务必沿用 `buildings_r2.py` 与 `teaching_modules.py` 的**共享 `bpy.types.Mesh` 母版 + `EXT_mesh_gpu_instancing` 实例化 + 去不可见端盖**策略（B5/B3/B2 切入 R2 后预计可回吐约 3–4 MiB，围墙与 6# 窗护栏实例化可进一步回吐 5+ MiB）；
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
