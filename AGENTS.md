# AGENTS.md — 校园 3D 探索游戏协作规范

## 角色分工（当前会话状态）

- **主控与技术负责人（替代 GPT/Codex 限额）**：Gemini Helium（Antigravity）
  - 负责架构设计、空间布局解析、建模策略、代码审查、视觉与体验验收、跨模块集成与提交。
- **主要执行模型（DeepSeek via OpenCode）**：`opencode` (`deepseek/deepseek-v4-pro` / `deepseek/deepseek-flash`)
  - 负责已明确输入/输出/验收范围的常规开发任务：Web 游戏脚手架、玩家控制器、UI 组件、工具脚本与常规 Bug 修复。
- **Blender 执行方式**：Blender 5.3.0 后台命令行 (`D:\modify\Blender-5.3.0\blender.exe --background --python ...`)
  - 当前环境未运行端口 9876 的 Blender MCP 服务（仅检测到 BlenderAI 扩展），按计划自动采用 Blender CLI + 可复现 Python 脚本批量生成并导出 GLB。

## 目录职责与边界

- `raw/`：原始参考照片，**严禁修改或删除**。
- `references/`：去重分类后的参考照片副本（`aerial/`、`buildings/`、`environment/`）。
- `data/`：配置驱动的校园布局与建筑参数（`campus-layout.json`、`buildings.json`）。
- `blender/`：可复现的 Blender Python 生成器、构建脚本、渲染脚本与 `.blend` 源文件。
- `assets/`：生成的程序化贴图（`textures/`）与导出模型（`models/campus.glb`），同时作为 Vite `publicDir`。
- `src/`：Babylon.js + TypeScript + Vite 网页游戏源码。
- `screenshots/`：真实 Blender 渲染图与真实浏览器运行截图（禁止用 AI 生成图冒充）。
- `docs/`：项目状态、决策、交接与资源许可记录。

## 关键工程契约

1. **坐标系**：Blender 为右手 Z-up（X=东，Y=北，Z=上）；导出 glTF 启用 `export_yup=True`；Babylon.js 碰撞直接从导出的 `COLLIDE_*` 网格包围盒与地面高度检测生成，确保与几何体严格同步。
2. **命名约定**：
   - `COLLIDE_*`：静态实体建筑/墙体/看台/柱体，参与玩家水平/垂直碰撞。
   - `GROUND_*`：地面、道路、草坪、跑道、球场表面。
   - `WATER_*`：镜面水池水面（视觉反射/透明，不作为可穿过建筑）。
   - `INST_*`：可复用/低模植被与灯具对象。
   - `DECOR_*`：非碰撞远景天际线塔楼与装饰物。
   - `SPAWN_MAIN`：空物体（标记初始出生点参考）。
3. **性能预算**：首次加载资源 < 20 MB，MVP 三角面 < 30 万，优先实例化/合批，避免昂贵实时反射与高分辨率贴图。
4. **连续失败上限**：同一问题连续失败 3 次后记录根因与替代方案，不无限循环。
