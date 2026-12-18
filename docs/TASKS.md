# 任务清单（TASKS.md）

| 阶段 | 任务 | 负责人 | 状态 | 验收标准 |
| --- | --- | --- | --- | --- |
| Phase 0 | 检查工具链、GPU、Blender、参考照片 | Gemini Helium | 完成 | 环境与工具路径已验证 |
| Phase 0 | 初始化目录、Git、文档与去重 `references/` | Gemini Helium | 完成 | `raw/` 未改动，文档齐全 |
| Phase 0 | 撰写 `data/campus-layout.json` 与 `data/buildings.json` | Gemini Helium | 完成 | 布局参数配置化、无碰撞重叠 |
| Phase 1 | 生成白模脚本与 `campus_blockout.blend` + 截图 | Gemini Helium | 完成 | 324 tris，鸟瞰/地面白模符合照片相对位置 |
| Phase 2 | 参数化建筑/操场/主席台/篮球场/校门/连廊生成器 | Gemini Helium | 完成 | 立体窗户层次、Portal Frame、B6 玻璃体防穿插 |
| Phase 3 | 程序化贴图、植被、路灯、公共设施、远景天际线与 GLB 导出 | Gemini Helium | 完成 | `campus.glb` 12.65 MB（<20 MB），139,676 tris（<300k） |
| Phase 4 | Vite + TypeScript + Babylon.js 游戏工程与 FPS 控制器 | DeepSeek 1214 (opencode) | 完成 | `npm run build` 零错误，WASD/鼠标/跳跃/碰撞完整 |
| Phase 4 | 场景加载、光照阴影、天空、水面、UI、小地图、画质档位 | DeepSeek 1214 + Gemini | 完成 | 运行顺畅、控制台零报错 |
| Phase 5 | Playwright 真实浏览器运行检查与 ≥6 视角截图 | Gemini Helium | 完成 | 8 张真实截图齐全、0 报错、碰撞/WASD 实测通过 |
| Phase 5 | 更新 `PROGRESS.md` 与 Git 提交 | Gemini Helium | 完成 | MVP 验收清单全部通过 |
