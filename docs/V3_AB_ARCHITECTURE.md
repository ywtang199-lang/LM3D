# V3.0 A/B 双组并行开发架构规范（瘦身定稿版）

> **状态**：已确认并冻结（基于干净 V2 Stage 2 基线 `650e5ce`，Playwright `--gpu` `315 / 315` PASS）。
> **核心定位**：同一张实景 3D 校园地图（长沙市麓山梅溪湖实验中学），**默认落地自由模式（B 组）**，随时可从世界内具身锚点或顶部极简模式切换器无损进入**具体模式（A 组：《再来一次就走》）**，两者通过极薄的 **Shared Core（`src/kernel/`）** 共享底座、严守目录隔离、绝不破坏 V2 既有一切契约。

---

## 一、明确的产品裁剪与范围冻结（已确认）

| 维度 | 纳入首期（Phase 1 最小高光切片） | 明确砍掉 / 暂缓 |
| :--- | :--- | :--- |
| **B 组 · 自由校园世界**（`src/sandbox/`） | ① **报告厅黑钢琴双模式**（自动演奏 10 首公版/原创曲 + 键盘自己动手弹 + 88 键高亮贴片 + LED 音浪 + **离厅隔墙 600 Hz 低通余韵**）<br>② **篮球投篮运动**（二楼体育馆东西双筐 + 数字计分牌实时跳分 + 室外示范蓝红球场，蓄力条 + 60 步弧线预览 + 两阶段穿网判定）<br>③ **海鸥翼主席台广播点歌**（PA 带通大喇叭滤镜 + 按距离/入室自动衰减 + 主席台 LED 横屏滚动） | ❌ **永久砍掉**：单机 AI 随行搭子（不做假 AI 陪逛）、二楼体育馆醒狮舞步演出（醒狮保持精模展示）<br>⏸ **Phase 2 顺延**：单车棚骑行、教室晚自习希沃涂鸦与番茄钟、鹿苑喂鹿萤火虫、晨池喂锦鲤、轻量真实好友联机 |
| **A 组 · 具体模式**（`src/modes/oneMoreTry/`） | **《再来一次就走》3 节点高光闭环**：<br>① 抬高足球场时间分身传球接力（同时活跃分身硬上限 ≤ 5，超轻程序化半透明剪影）<br>② 鹿苑定时自拍与防穿模“让半步”（+ 东侧露天画展留存展画）<br>③ 报告厅乱弹黑钢琴录制音符 → **22:17 静默归途**重访现场 → 南门人脸闸机亮祝福 + 旧收音机慢放八音盒版自己的走调琴声（零鸡汤旁白，终局允许不走） | ⏸ **Phase 2 顺延**：完整 6 主题自动审核器、北门外卖盒/盒盖物理接力、第 40 只汤碗跨室流转、1.3 KB URL Hash 黑历史胶囊分享码、长按 T 十年后褪色层 |
| **A ↔ B 双向记忆桥**（`MemoryBridge`） | A 组录制的走调琴声自动柔化为专属曲目《那晚的〈鹿鸣〉》入驻 B 组报告厅自动演奏与广播单；A 组鹿苑合影可作为 B 组露天画展一键切换纪念品；B 组教室/练琴解锁彩蛋同步至 A 组 | 严禁跨组直接 `import`，只经 `lsmxh_v3_shared_memory_v1` 读写纯 JSON 数据（单键 < 100 KB） |

---

## 二、目录所有权硬边界（防 Git 冲突）

> 注：本规范中的 A 组与 B 组均为 **Web 玩法开发线**；`AGENTS.md` 原有的 Blender 资产工作流独立维护，Web 线禁止修改 `blender/`、`assets/`、`data/`、`raw/`。

| 目录 / 文件 | Shared Core（主控） | A 组（具体模式） | B 组（自由世界） |
| :--- | :--- | :--- | :--- |
| `src/main.ts`、`src/engine/`、`src/world/`、`src/player/`、`src/systems/`、`src/ui/` | **独占写入**（严守 V2 契约） | 只读 | 只读 |
| `src/kernel/`（5 个极简共享文件） | **独占写入** | 只读接口 | 只读接口 |
| `src/modes/`（`catalog.ts` + `oneMoreTry/`） | 集成审查 | **绝对独占写入** | 禁止写入 / 禁止 `import` |
| `src/sandbox/`（`index.ts` + `activities/`） | 集成审查 | 禁止写入 / 禁止 `import` | **绝对独占写入** |
| `docs/V3_ANCHOR_SURVEY.json` | 测绘维护 | 只读 | 只读 |

### 三条零冲突铁律
1. **固定懒加载入口**：`src/kernel/modeHost.ts` 仅通过动态导入 `() => import("../sandbox/index")` 与 `() => import("../modes/catalog")` 加载 B/A 两组代码；首屏静态依赖闭包严禁引入室内加载器或大型剧本代码。
2. **禁止跨组 `import`**：`src/modes/` 与 `src/sandbox/` 之间零相互依赖，避免互相破坏编译与构建。
3. **统一逻辑坐标系**：A/B 组统一使用 **Blender 右手米制坐标 `[X东, Y北, Z上]`**，转换一律调用 `src/world/coords.ts`，实景锚点统一读取 `docs/V3_ANCHOR_SURVEY.json`。

---

## 三、瘦身 Shared Core（5 文件极简内核，拒绝过度设计）

摒弃 25 文件微内核过度抽象，仅保留 5 个真正解决资源泄漏、物理复用与屏幕/音频冲突的精简文件：

1. **`src/kernel/contracts.ts`**：统一定义 `CampusModeId`、`ResourceScope`、`CampusModeLifecycle`、`FreeActivityPlugin`、`CampusServices` 与 `KeyContext`（按键上下文栈，避免弹琴 `Z-I`/`WASD` 冲突，`Escape` 永远最高优先级退出当前活动）。
2. **`src/kernel/modeHost.ts`**：单时刻只允许 1 个 `activeMode`，带单调 `epoch` 防止异步切模竞态；切模自动销毁旧模式 `ResourceScope` 树（递归卸载临时网格/粒子/监听/定时器/屏幕覆写/音频声源，**绝不销毁共享 HDRI 或室外底材**）；挂在 `window.__campusDebug.extensions.runtime` 提供诊断与切模方法，原有 `window.__campusDebug` 签名 100% 不动。
3. **`src/kernel/ballPhysics.ts`**：从 `football.ts` 提炼的通用无引擎球体物理积分器（`BallBody` + `BoxCollider` + `HoopCollider` 两阶段穿网防假阳性判定 + `previewTrajectory()` 60 步前向弧线预览），`football.ts` 本身 100% 原样保留零回归风险。
4. **`src/kernel/screenBus.ts`**：管理 `DynamicTexture` 屏幕/画布覆写（直接匹配实景唯一材质：`mat_int_aud_led` 报告厅大屏、`mat_rostrum_led` 主席台 LED、`mat_classroom_smartboard` 希沃屏、`mat_int_canteen_menu` 菜单牌，及体育馆 2F 计分牌 2 cm 前置贴片）；首次覆写自动快照原贴图，释放或离室时 100% 还原并 `dispose()`，保证 `activeTextureCount` 完整回落。
5. **`src/kernel/audioBus.ts` + `src/kernel/memoryBridge.ts`**：
   - `audioBus.ts`：复接 `CampusSoundscape` 的唯一 `AudioContext` 与 `masterGain`（遵守 `V` 键静音开关），提供 `music` / `sports` / `broadcast` 三条总线、零体积 `PeriodicWave` 钢琴合成器（16 并发声部上限 + 1.9 s 厅堂混响 + 离厅 600 Hz 隔墙低通模式）及 PA 大喇叭滤镜链（380–3100 Hz 带通 + 距离/入室衰减）；
   - `memoryBridge.ts`：薄封装 `localStorage['lsmxh_v3_shared_memory_v1']`，承载 A↔B 纪念品数据（单键 < 100 KB，绝不含真实照片与隐私数据）。

---

## 四、实景锚点测绘摘要（全部已从 GLB 二进制实测锁定）

完整坐标表见 [V3_ANCHOR_SURVEY.json](file:///D:/lsmxh/docs/V3_ANCHOR_SURVEY.json)，核心实测结论：
- **报告厅钢琴**：独立节点 `DECOR_PIANO_STAGE`（`[304.03..305.57, 267.677..268.323, 0.92..2.24]`），键盘沿 `+X` 跨度 `1.22 m`（`304.19..305.41`）、朝向 `-Y`、台面 `z = 1.69`，舞台 LED 唯一材质 `mat_int_aud_led`；
- **体育馆 2F 篮球场**：`gym` 原点 `[425, 260, 0]`，西筐 `[412.78, 260.0, 3.05]` / 东筐 `[437.22, 260.0, 3.05]`（半径 `0.24 m`），北墙夹层数字计分牌前置贴片中心 `[433.6, 271.71, 7.95]`（`3.4 × 1.45 m`，朝 `-Y`）；
- **室外 4 片篮球场**：台地 `z = 0.944 m`，中心 `X = -15.2`，4 场中心 `Y ∈ {-62, -34, +12, +40}`，8 个篮筐精确 `z = 3.95 m`；
- **海鸥翼主席台广播站**：台面 `z = 4.34 m`，讲台 `[-94.88, -17.8, 4.34]`，LED 唯一材质 `mat_rostrum_led`，双 PA 塔 `[-93.2, -23.35, 5.5]` 与 `[-93.2, -0.65, 5.5]`；
- **A 组鹿苑与南门**：4 只鹿坐标与第 8 块汀步 `[92.0, -32.8, 0.055]`、露天画展 4 画架 `x = 77.96`、南门校训石纸条锚点 `[3.8, -53.2, 0.0]`。

---

## 五、质量与回归红线（每次合流必跑）

1. `npm run typecheck`（0 错误）、`npm run build`、`npm run verify:dist` 全绿；
2. `python tests/verify_v2.py --gpu` 保持 V2 全部既有 **315 / 315** 项零回归（`consoleErrors=[]`、`pageErrors=[]`、`debugErrorCount=0`）；
3. 性能预算：首屏仅请求 `campus_exterior.glb`，`loadInterior` 保持独立动态 chunk，B 组程序化几何增量 ≤ `6,000` 面，A 组同时活跃分身 ≤ `5`（每分身 ≤ `600` 面），八包+运行时总峰值严格低于 `1,500,000` 展开面硬上限；
4. 切模与离室后 `activeTextureCount`、`collisionProxyCount` 与音频节点计数必须回落基线。
