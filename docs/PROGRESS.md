# 项目进度（PROGRESS.md）

- **当前阶段**：第二轮细节增强与实景校正完成（含假山配池塘、精细化主入口水池、左上角垃圾站、法线贴图、三时段光影与动态波纹水面）
- **更新时间**：2026-12-19

## 已完成事项

- **MVP 基础版（提交 `c5e9b19`）**：Phase 0–5 全流程落地、8 视角实机截图、碰撞与 WASD 实测 0 报错。
- **第二轮细节增强与氛围升级**：
  - **27 张程序化贴图（仅 4.56 MB）**：新增红砖/地砖/石材切线空间法线贴图（`*_n.png`）、B6 幕墙 4 层室内灯带贴图（`curtain_b6.png`，1:1 层高对齐横梁）、五星红旗（`flag_china.png`）、红框篮球篮板（`backboard.png`）、校园宣传栏（`notice_board.png`）、校训墙“做豪迈的中国人”（`motto_wall.png`，源自 `campus_brochure_collage.webp`）、光伏板（`solar_panel.png`）与冷暖双色远景高楼立面。
  - **建筑/运动场/景观细节**：教学楼屋顶太阳能阵列与护栏、空调外机百叶、入口双阶与玻璃双开大门+檐灯、西门框暖光顶灯与侧窗；艺体馆木格栅、西南坡道与屋顶天窗；足球场角旗、替补席雨棚、跳远沙坑与助跑道；主席台挂式/立柱音响与扶手；篮板红框贴图、篮网与高杆灯；五星红旗与升旗台角柱花箱；分叉树干+5 团深浅层次树冠+广场石质树池、开花灌木、双臂路灯与庭院矮灯、校门伸缩闸门与防撞石柱、北移车棚（`84, 52.5`）、分类垃圾桶、阶梯式冷暖远景高楼群。
  - **用户实景校正（全部完成并写入 `campus-layout.json` / 小地图 / 区域标识）**：
    1. **东配楼南侧假山配池塘（`82, -32`）**：16 边自然曲线池塘、叠石海岸线、多层石灰岩假山、跌水瀑布、曲折石板汀步桥、锦鲤、石灯笼与花灌木。
    2. **主入口镜面水池精细化（`6.5, -63`）**：双层石材压顶与内侧湿面玄武岩池壁、暗色池底、水下线性暖光灯带、12 组不锈钢喷头底座与光环+轻盈半透明水柱水花、睡莲浮叶、南侧阶梯式观景边与角柱花箱。
    3. **左上角垃圾站（`-101, 53.5`）**：红砖平房深灰屋顶、混凝土作业平台、双扇灰卷帘门、百叶通风窗及分类垃圾桶组。
  - **网页端氛围与交互升级（委派 DeepSeek V4.1 Flash 1214 + 主控微调）**：
    - `src/systems/atmosphere.ts`：三时段光照预设（`T` 键切换：`上午` / `夕阳` / `黄昏`），联动天空云层、太阳盘与 Mie 光晕、黄昏星点、方向光/环境光/雾效、路灯/LED/幕墙自发光及水面色调。
    - `src/engine/createScene.ts`：FBM 动态云层、太阳盘与黄昏星点天空着色器。
    - `src/world/loadCampus.ts`：256×256 滚动法线波纹水面（`alpha: 0.78`，保留 clearCoat/fresnel，无昂贵 MirrorTexture），纹理各向异性过滤（高 4 / 低 1）。
    - `src/world/zones.ts`：实时所在区域识别（含“假山池塘”、“垃圾站”、“室外篮球场”优先级修正）。
    - `src/ui/hud.ts` / `minimap.ts` / `style.css`：新增区域徽章、时段切换胶囊、`H` 键隐藏界面（电影截图模式），小地图新增“假山池塘”与“垃圾站”标注。

## 实际测试结果

- **Blender 5.3 导出**：`assets/models/campus.glb` — **24 个合批网格，159,642 三角面（预算 < 300k），13.69 MB（预算 < 20 MB）**。
- **`npm run build`**：`tsc --noEmit && vite build` 通过（0 错误，8.72s）。
- **Playwright 真实浏览器验收**（`tests/verify_campus.py` 14 视角 + `recheck4.py` 4 视角复检）：
  - 控制台错误 / 页面错误 / 运行时错误：**0 / 0 / 0**。
  - 碰撞与 WASD 实测通过（B5 南墙准确拦停于 `y = -38.253`）。
  - 性能说明：无头 Chromium SwiftShader 软件渲染为 1–6 FPS；本地真实 RTX 5060 硬件帧率尚未直接实测。

## 可查看的截图（`screenshots/`）

- 本轮新增/更新：`game_rockery_pond.png`、`game_garbage_station.png`、`game_pond_wings.png`、`game_sunset_field.png`、`game_sunset_aerial_clean.png`、`game_dusk_pond.png`、`game_dusk_gate.png`、`game_aerial.png`、`game_gate_front.png`、`game_basketball.png`、`game_fps_spawn.png`、`game_field.png`。
- Blender 校验图：`blender_aerial.png`、`blender_gate_pond.png`、`blender_pond_wings.png`、`blender_courtyard.png`、`blender_field.png`、`blender_basketball.png`。
