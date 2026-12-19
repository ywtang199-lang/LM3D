# 麓山梅溪湖实验中学 3D 校园探索 MVP

基于真实校园参考照片（`raw/`）构建的轻量化、风格化半写实网页版 3D 探索游戏。采用 **Blender 5.3 + Python 参数化建模 → GLB → Babylon.js + TypeScript + Vite** 技术路线，支持第一人称自由探索、奔跑、跳跃、碰撞检测与实时光影。

> 说明：本项目为轻量级校园探索 MVP，而非专业测量级数字孪生。无法从参考照片精确测量的尺寸、楼名与部分细节均基于合理近似，并完整记录于 [`data/campus-layout.json`](data/campus-layout.json) 与 [`docs/DECISIONS.md`](docs/DECISIONS.md)，可通过配置文件直接调整并重新生成模型。

## 快速启动

```bash
npm install
npm run dev
```

浏览器打开终端提示的地址（默认 `http://localhost:5173`），点击画面进入第一人称漫游：

- `WASD` / 方向键：移动
- `鼠标`：转动视角（`ESC` 释放鼠标）
- `Shift`：奔跑
- `Space`：跳跃
- `R`：返回出生点
- `Q`：切换画质档位（高 / 低）
- `T`：切换时段光照（上午 / 夕阳 / 黄昏）
- `H`：隐藏 / 显示界面
- `M`：展开/收起校园小地图
- `1-7`：快速传送至预设观景点

## 打包成可直接发送的单文件 HTML

```bash
npm run build:single
```

输出文件：`release/麓山梅溪湖实验中学-3D校园漫游.html`（约 **11.1 MiB**，gzip 内嵌 JS/CSS 与 `campus.glb`，离线双击即可运行；若通过微信/QQ接收，请选择“用浏览器打开”）。

## 构建与重新生成 3D 场景

```bash
# 1. 生成程序化贴图（校门铭牌、主席台 LED、跑道草坪、红砖、外立面窗、天际线等）
python blender/scripts/generate_textures.py

# 2. 在 Blender 5.3 无头模式下构建参数化校园并导出 campus.glb 与 .blend 源文件
& "D:\modify\Blender-5.3.0\blender.exe" --background --python blender/scripts/build_campus.py

# 3. 生产构建
npm run build
```

## 文档索引

- [`docs/PROJECT.md`](docs/PROJECT.md) — 项目范围与视觉/性能目标
- [`docs/PROGRESS.md`](docs/PROGRESS.md) — 当前进度、测试结果与截图地址
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — 空间假设与关键技术决策
- [`docs/TASKS.md`](docs/TASKS.md) — 阶段任务清单
- [`docs/HANDOFF.md`](docs/HANDOFF.md) — 跨 Agent 任务交接记录
- [`docs/ASSET_LICENSES.md`](docs/ASSET_LICENSES.md) — 资源来源与许可声明
