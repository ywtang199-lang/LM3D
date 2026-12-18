# 项目进度（PROGRESS.md）

- **当前阶段**：MVP 完成（Phase 0–5 全部通过真实构建与浏览器验收）
- **更新时间**：2026-12-19

## 已完成事项

- **Phase 0（环境与初始化）**：
  - 检查工具链：Node `v24.21.0`、npm `11.19.0`、Git `2.53.0`、Python `3.13.6`（`PIL`/`numpy`/`playwright`）、Blender `5.3.0`（`D:\modify\Blender-5.3.0\blender.exe`）、RTX 5060 Laptop GPU（8151 MiB VRAM）、Chrome/Edge。
  - Blender MCP：未检测到端口 9876 服务，已使用 Blender 5.3 CLI 无头 Python 流程。
  - `raw/`（19 张原始照片）完整保留未改动；去重后 16 张独立照片已归类至 `references/`，识别校园为**长沙市麓山梅溪湖实验中学**。
  - 完成配置化空间数据 `data/campus-layout.json`、`data/buildings.json` 及全部工程文档。
- **Phase 1（校园白模）**：
  - 生成 `blender/scenes/campus_blockout.blend`（324 tris）及 `screenshots/blockout_aerial.png`、`blockout_ground_gate.png`、`blockout_topdown.png`。
- **Phase 2 & 3（参数化建筑、材质、环境与 GLB 导出）**：
  - 生成 15 张程序化贴图（`assets/textures/`，共 4.59 MB，含校门铭牌与主席台 LED 横幅）。
  - 模块化生成器：`blender/generators/common.py`、`materials.py`、`buildings.py`、`sports.py`、`environment.py`。
  - 修复 B6 西南白框蓝幕墙与红砖门框穿插、校门砖柱与斜柱重叠、草坪低频波纹、球门网不透明度、树木平滑多层树冠及顶部格栅收口。
  - 导出 `blender/scenes/campus_mvp.blend` 与 `assets/models/campus.glb`：**23 个合批网格、139,676 三角面（预算 < 300k）、12.65 MB（预算 < 20 MB）**。
- **Phase 4（网页游戏实现，委派 DeepSeek V4.1 Flash 1214）**：
  - 完成 Vite + TypeScript + Babylon.js 工程（`src/engine/`, `src/world/`, `src/player/`, `src/systems/`, `src/ui/`）。
  - 关键工程处理：针对 glTF `__root__` 负行列式变换导致原生碰撞失效的问题，构建世界空间烘焙隐藏碰撞代理网格；支持 WASD/方向键、PointerLock 鼠标视角（含拖拽兜底）、ESC 释放、Shift 奔跑、Space 跳跃与重力、防穿墙、防掉出边界、R 出生点复位、Q 高/低画质切换、M 可折叠实时 2D 小地图及 1–7 预设观景点传送。
- **Phase 5（真实浏览器运行检查与视觉调优）**：
  - 调优线性雾距（`235–520m` 清爽浅蓝灰天际）、三角面统计（排除阴影 Pass 重复计数，实测约 109k–140k）、`teaching_front` 避让门卫亭机位、小地图“水池”标签与鼠标锁定提示布局。
  - 运行 `npm run build` 零报错；运行 `python tests/verify_campus.py`（Playwright 无头 Chromium 加载生产包 `dist/`）全通过。

## 正在进行事项

- 无（当前 MVP 阶段任务已收尾，待后续用户反馈迭代）。

## 未完成事项（后续可选扩展）

- 在真实桌面硬件 GPU（RTX 5060）上实测 1080p 帧率（本轮自动化验证为无头 Chromium SwiftShader 软件渲染，无法代表真实 GPU 帧率）。
- 后续玩法扩展：可交互建筑名牌/校史介绍点、昼夜/黄昏光照切换、校门与连廊细节进一步精细化、Draco/WebP 资产进一步瘦身（目前 12.65 MB 已低于 20 MB 预算）。

## 当前阻塞

- 无。

## 实际测试结果

- `npm run build`：`tsc --noEmit && vite build` 成功（0 错误，耗时 8.97s，JS gzip ~1.20 MB，CSS 13.76 kB）。
- `python tests/verify_campus.py`（生产包 `dist/`，Chromium SwiftShader WebGL，1280×720）：
  - 运行时错误 / 控制台错误 / 页面错误：**0 / 0 / 0**。
  - `SPAWN_MAIN` 对齐：`[2, -82, 0]`（与配置文件完全一致）。
  - 网格装载：126 个导出子网格（`COLLIDE: 81 / GROUND: 13 / WATER: 1 / INST: 5 / DECOR: 25`），渲染三角面 `138,716`（预算 < 300,000）。
  - 碰撞测试：从 `[39, -42, 0]` 向 B5 南墙 `[39, -32, 0]` 行走，**`blocked: true`**，准确阻挡于 `y = -38.253`（距墙面 `-37.75` 保留合理碰撞半径）。
  - WASD 实测：按 `W` 行走正常贴地前进（首轮 2.78m，二轮 0.54m 受软件渲染低帧率影响但均贴合地坪 `z = 0.022–0.030`）。
  - 性能说明：无头 SwiftShader 软解下为 1–5 FPS，**尚未在真实 RTX 5060 硬件浏览器上测得 FPS**，因此不对 60 FPS 目标做未经实测的宣称。
  - 完整 JSON 报告：[`screenshots/verify_report.json`](../screenshots/verify_report.json)。

## 可查看的截图及运行方式

- 启动方式：在 `D:\lsmxh` 运行 `npm run dev`，访问终端提示地址（默认 `http://localhost:5173`）。
- 真实浏览器运行截图（`screenshots/`）：
  - `game_fps_spawn.png` — 玩家第一人称出生点（主校门广场望镜面水池与教学楼）
  - `game_aerial.png` — 校园鸟瞰全景
  - `game_teaching_front.png` — B5 教学楼正面立面
  - `game_courtyard.png` — 教学楼西端红砖连廊道路
  - `game_field.png` — 足球场、跑道、艺体馆与升旗台
  - `game_basketball.png` — 室外蓝红篮球场
  - `game_gate_front.png` — 主校门“麓山梅溪湖实验中学”铭牌与 B6 玻璃幕墙
  - `game_pond_wings.png` — 镜面水池望教学楼群
- Blender 5.3 校验图：`blender_aerial.png`、`blender_gate_pond.png`、`blender_pond_wings.png`、`blender_courtyard.png`、`blender_field.png`、`blender_basketball.png`、`blockout_*.png`。

## 下一步行动

- 请用户在本地浏览器启动 `npm run dev` 实际漫游体验，反馈布局/尺寸修正（可直接修改 `data/*.json` 重新生成）或下一阶段玩法需求（如校史探索点、黄昏模式、建筑牌匾校正等）。
