# 跨开发者 & AI Agents 接棒指南（HANDOFF.md）

> **最后更新**：2026-12-28（第二轮精修 `Round 2 · W1-C` 全室外 + Cycles RGB GI 烘焙落地节点）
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

### 本 PR 最新进度（Round 2 · `W1-A` 签核通过 + `W1-B` 全室外改造完成 + `W1-C` 室外 Cycles RGB GI 烘焙与主力 GPU 回归全绿）
第二轮精修核心解决 **「每个建筑确切位置与教学楼无门双入口/楼梯间重构」** 及 **「7 间室内真实比例重塑」**。

**开工前必读三份接棒文档（已定稿，请直接按合同执行，不要推倒重来）**：
1. **[docs/V3_ROUND2_PRECISION_PLAN.md](V3_ROUND2_PRECISION_PLAN.md)** — **唯一权威施工与验收合同**（261 行，全部坐标、窗洞、V3 活动联动、灯光、五道审查关口与预算红线已统一锁定）。
2. **[docs/V3_ROUND2_GEOMETRY_AUDIT.md](V3_ROUND2_GEOMETRY_AUDIT.md)** — 代码行级建筑/室内偏差与耦合审计。
3. **[docs/V3_ROUND2_EVIDENCE_CATALOG.md](V3_ROUND2_EVIDENCE_CATALOG.md)** — 113 张核心 P-ID 实景证据目录。

**本 PR 已落地并实测通过的 Wave 1 全部交付（`W1-A` + `W1-B` + `W1-C` 烘焙）**：
- **关口 1（`W1-A` 已正式签核通过，434/434 PASS）**：
  - `src/player/fpsController.ts`：`0.14 m` 水平子步推进、严格限定为同楼梯/同楼相邻平台及合法台阶底面的 `0.24 m` 下楼贴阶（普通马路牙子/跨结构/跳跃/自由落体走真实重力）、显式 `GROUND_*`（group 2）优先于 `<= 6 mm` 防滑黄条压条、`tryStepUp` 收紧防窗台渗入。
  - `src/systems/interiors.ts`：门口触发新增同层垂直高差门限 `<= 0.60 m` 与 `secondaryDoors` 支持。
- **关口 2（`W1-B` 全室外建筑/场地/运行时联动全部落地，751/751 PASS）**：
  - **4 栋教学楼（2#–5# `B5/B4/B3/B2_TEACHING`）共型重构**（`buildings_r2.py`、`buildings.py`、`teaching_modules.py`、`materials.py`、`assets/textures/b5_column_plaque.png`）：全部拆除虚构黑框玻璃门与截断墙，落实西向操场无门敞开一楼走廊（`Z=0.420` + 西坡）+ 西楼梯间东移 `6.4 m` 至 `X=32.600` + 正南 3 级带黄条石台阶 + 左柱黑底金字竖匾（2#/4#「於斯悟道」、3#/5#「盛世肇贤著」）+ 东西双井 4×8=32 组折返梯 + 2F 东口接通连桥。
  - **1#/6#/7#/8# 与 5# 附楼纠偏**（`buildings.py`、`data/buildings.json`、`data/interiors.json`）：1# 麓山楼东翼改 4 层并保留 5 层西门框齐平与 4 排玻璃体（15 组折返梯，全校合计 47/47 组）；7# 麓行楼台地抬升至 `2.725 m` + 操场北弧外 12 级宽大石台阶（`GROUND_NW_STEPS`）+ 1:12 东坡 + 东缘折返梯（`GROUND_NW_STAIR_E`，南出口避让北钢廊）+ 体育馆斜梯（`GROUND_NW_STAIR_GYM`）+ 东山墙玻璃门；8# 麓艺楼西墙内凹双开玻璃大门与 2 级台阶（`GROUND_E_HALL_STEPS`）；5# 东侧单层红砖附楼占位（`COLLIDE_ANNEX_B2`，保留北侧 `Y=53..56` 通路）。
  - **5 片连续短版室外篮球场**（`sports.py`、`data/campus-layout.json`、`src/sandbox/activities/basketball/basketballActivity.ts`、`src/ui/minimap.ts`、`src/ui/hud.ts`）：按 `C = -63 + 26i` 连续排布 5 场 10 圈，新增 `findNearestOutdoorCourt` 与出手飞行期 `shotLockCourt` 锁场。
  - **二层玻璃护栏连续东连桥 + 6 条支桥**（`backgate_corridor_modules.py`、`environment.py`）：沿 `X=72.50..76.70, Y=-54..64.50` 连续贯通 1#（`5.30 m`）→ 2#–5#（`4.27 m`）→ 6#（`3.55 m`）与 8# 双支桥，顶面独立 `GROUND_BRIDGE_EAST / GROUND_BRIDGE_BRANCHES` 与连续玻璃栏/防坠代理。
  - **Stage 0 体积大幅回收**：3D 楼牌去不可见倒角 + 123 跨 45° 围墙斜栅栏 GPU 实例化（`INST_ARCH_FENCE_GRILLE_DARK/LIGHT`）+ 四教学楼共享母版复用，让扣光图净体积直降 **`4.41 MiB`**！
  - **分区、打卡与审计同步**：同步 `src/world/zones.ts`、`src/systems/checkin.ts`（第 5/8 点）、`src/ui/minimap.ts`、`blender/scripts/verify_exports.py` 与全套室外验证脚本（新增 `tests/verify_r2_w1b.py`）。
- **关口 3（`W1-C` 室外 Cycles RGB GI 多层隔离烘焙与打包完成）**：
  - `blender/scripts/bake_lightmaps.py` 已升级多层隔离：地形俯射排除桥面/楼梯/多层走廊顶面，62 个建筑与多层桥梯接收体独立 UV2（`sample_arch_ao`）+ 2048² 地面 22 接收体（`campus_ground_ao`），零叠光串色。
  - **实测资产指标（全部宽裕达标，7 室 GLB SHA-256 7/7 未变）**：
    - 源包 `assets/models/campus_exterior.glb`：**`20.03 MiB`**（`20,997,984 B` / `25 MiB`；扣光图净体积 **`18.60 MiB` / `23 MiB`**，净余 **+4.40 MiB**；SHA-256：`acb544696a9761bb4fabc4ce16cae589720aa2471a7f692ba495b34045ba87ac`）
    - 部署包 `dist/models/campus_exterior.glb`（Draco-16）：**`7.57 MiB`**（`7,932,676 B` / `12 MiB`；`dist/` 总计 `17.47 MiB`；SHA-256：`d615c0f2684321b76185a1c1c00877512162e73232121702c4d1c03914ace255`）
    - 展开三角面：**`714,454 / 1,050,000`**（八包合计 **`771,247 / 1,200,000`**）；非光图 **`157 / 162`**。
  - **本烘焙版已跑通的实测结果**：
    - `python blender/scripts/verify_exports.py`：**PASS**
    - `npm run typecheck && npm run build && npm run verify:dist`：**PASS**
    - `python tests/verify_rgb_lightmaps.py`：**PASS**（`assets/` + `dist/` 全部 8 包 RGB GI 验证通过）
    - `python -u tests/verify_r2_w1b.py`：**751/751 PASS**（8 张最新烘焙图见 `screenshots/r2_w1b/`）
    - `python -u tests/verify_v3_exterior_e1.py`：**45/45 PASS**
    - `python -u tests/verify_v2.py --gpu`：**323/323 PASS**（根路径 + `/campus/` 子路径、7 室懒加载、0 控制台错误、退室纹理 `244 → 244` 零泄漏）
    - `python -u tests/verify_v3_slice1.py`（12/12）、`verify_v3_slice2.py`（10/10）、`verify_v3_slice3.py`（11/11）、`verify_v3_craftsmanship.py`（15/15）、`verify_v3_ux_landscape.py`（10/10）：**全部 ALL PASS**。

---

## 4. 下一任 Agent 建议接棒顺序（直接照做）

严格遵循 [V3_ROUND2_PRECISION_PLAN.md](V3_ROUND2_PRECISION_PLAN.md) 的剩余关口节奏：

1. **关口 3 尾段 · 补齐 W1-C 最后两项验收并正式冻结室外**
   当前室外 Cycles RGB GI 已烘焙并跑通 8 套主力 GPU 套件，仅需补跑最后两项即完成关口 3 签核并冻结 `campus_exterior.glb`（后续 Wave 2 严禁再写室外包）：
   ```powershell
   python -u tests/verify_v3_windows.py
   1..3 | ForEach-Object { python -u tests/bench_pond.py }
   ```
   - 核对 `bench_pond.py` 四景（`pond`/`walking`/`gate`/`aerial`）3 次中位 `drawsMean`、`FPS`、`p95`；如 drawCalls 仍偏高，按合同 `§4.3` 检查剩余多材质/镜像反射批次后再冻结。
2. **关口 4 · 执行 `W2-A`（7 间室内真实比例重塑，分 3 批逐室 `--only-interior <id>` 导出）**
   按合同 `§2`、`§2.1`、`§2.2` 与 `§4.2(3)` 分批改造，每批同步更新 `blender/generators/interiors.py`、`data/interiors.json`（只改室内字段，室外门/返回点冻结不动）、`src/sandbox/activities/windows/windowRegistry.ts`、对应玩法模块与 `blender/scripts/bake_interior_lightmaps.py` 灯位：
   - **批次 ①（`dorm`、`office`、`art_studio`）**：
     - `dorm`（`4×6.4×3.15`，标准八人间 4 组上下铺 + 8 组翻板桌柜 + 4 格储物柜 + 阳台保留真敞开与 `D1` 远景，标题改「麓知楼 · 寝室（6# 标准八人间）」）；
     - `office`（`7.6×9×3.45`，纵深布局 + **北墙双窗 `OFFICE_NORTH_WINDOWS`** `X=598.45/601.55, Y=264.412, Z=1.90, 2.40×1.92`，拆除旧东窗与北挡墙）；
     - `art_studio`（`8.4×10.8×4.30`，东墙 3 窗 `A1..3` + 西墙 2 门 + 南墙石膏格架 + 4×3 画架与圆凳 + 西风管）。
   - **批次 ②（`canteen`、`gym`）**：
     - `canteen`（`30×32×4.20`，北 6 窗 `N1..6` + 东 3 窗 `E1..3` + 5×4 餐桌 + 西 6 售餐口与 `22.5×1.6` 菜单灯箱，同步 `canteenActivity.ts` `TRAY_TABLE_B=(362.20,257,0.770)` / `DINING_SEAT_B=(362.20,256.15,0)` / 排队点 `(355,258,0)`）；
     - `gym`（`36×24×10.50`，满铺地板 + 独立 `28×15` 比赛线、篮架与墙解耦 `5.50 m` 悬臂、北夹层 `Y=269.5..272`、8 榀梁、计分牌 `(433.6,271.71,7.95)`、西大屏 `Y=250..255`、保留 `GW1..3`/`GE1..4` 蓝帘高窗，同步 `basketballActivity.ts` `GYM_COURT` 边界 `407.4..442.6 / 248.4..271.6`）。
   - **批次 ③（`classroom`、`auditorium`）**：
     - `classroom`（`8.4×10.8×3.65`，**西墙 2 扇三等格窗 `W1/W2`** `X=555.888, Y=257.60/262.40, Z=1.85, 3.60×1.80` + 7×6 课桌 + 9 灯 4 扇，同步 `classroomAtmosphere.ts` 六段净雨区与 `classroomActivity.ts`）；
     - `auditorium`（`20×26×9.20`，**18 排 × 28 座 = 504 座** `<=72` 面/座 + 中央净道 `309.2..310.8` + 舞台 `Y=267..273, Z=0.920` 双侧 4 级台阶，同步 `pianoActivity.ts` `ROW5_SEAT_B`/`PIANO_BENCH_APPROACH_B`/88 键坐标）。
3. **关口 5 · 执行 `W2-B`（7 室 Cycles RGB GI 重烘、SHA 锁定与全套终验）**
   ```bash
   blender --background --factory-startup --python-exit-code 1 --python blender/scripts/bake_interior_lightmaps.py
   node scripts/pack_interior_lightmaps.mjs
   ```
   - 核验新 7 室 GI 效果与预算（七室合计 `<= 150,000` 面、单室 `<= 8 MiB`）无误后，用新打包的 `assets/models/interiors/*.glb` 实际 SHA-256 更新 `blender/scripts/verify_exports.py` 的 `MODULE2_INTERIOR_SHA256`；
   - 同步 `§4.4` 室内验证断言，跑通 `verify_exports.py`、`npm run typecheck && npm run build && npm run verify:dist`、`verify_rgb_lightmaps.py` 与全套 GPU 回归（`verify_v2 --gpu`、`verify_v3_*`、`verify_r2_w1b`、`bench_pond ×3`），签核收官！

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
