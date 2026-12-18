# 跨 Agent 交接记录（HANDOFF.md）

## 交接 1：网页游戏 MVP 前端架构（Gemini Helium → DeepSeek via OpenCode）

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
