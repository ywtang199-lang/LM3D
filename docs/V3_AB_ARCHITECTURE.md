# V3.0 A/B 双组并行开发架构与技术选型规范（终版）

> **状态**：已通过防过度工程化复审并冻结（基于已含 Draco-16 压缩与静态材质冻结的 `b8c7e22` 基线）。
> **核心原则**：**严格区分「真正需要的基础设施」与「过度工程化」**——底座只保零泄漏清理、切模防竞态、材质解冻覆写与跨组数据桥 4 个极简文件（~420 行），绝不提前造多余框架；所有具体玩法按垂直切片逐个打穿、每一步立即可玩。

---

## 一、最终冻结的技术选型

| 层级 | 最终选定方案 | 防过度工程约束 |
| :--- | :--- | :--- |
| **1. 3D 引擎** | **保留 Babylon.js 7**（暂不换引擎/升主版本） | 后续单独推进 KTX2 纹理压缩与移动端画质优化 |
| **2. UI 层** | **Preact（仅此 1 个新依赖，~4 KiB）** | 零重写现有 `src/ui/hud.ts`；仅挂独立 `#v3-ui-root` 写 V3 新交互面板与手机触控；原生 CSS，零 Tailwind/状态库 |
| **3. 物理方案** | **自研无引擎球体物理**（`football.ts` 保留，篮球物理随篮球切片就地实现） | 零 WASM 体积、100% 确定性；不提前塞进全局 `kernel/` |
| **4. 钢琴与音乐音色** | **按需懒加载轻量真实钢琴采样**（~1–2 MB 同源本地，可利用开源 CC0 或离线 MiniMax 多模态音频 API 制备） | 置于 `assets/audio/`（Vite 白名单复制到 `dist/audio/`），**首屏 0 请求**；原生 `AudioBufferSourceNode.playbackRate` 变调覆盖 88 键，零 `Tone.js`；加载前/离线自动回退极简 Web Audio 合成 |
| **5. 联机与存储** | **L0 · 纯静态零后端**（`localStorage` + Phase 2 原生 `CompressionStream("gzip")` URL Hash 胶囊） | 0 服务器费用、0 隐私风险；Phase 1 绝不提前手搓二进制位编码器 |
| **6. 终端与部署** | **PC + 手机端触控兼顾；标准 HTTP 拆包（`dist/`）为主** | 移动端仅按需挂载 1 个轻量触控组件（`pointer: coarse`），不再受 `build:single` 单文件限制 |

---

## 二、产品范围冻结（已确认裁剪）

- **❌ 永久砍掉**：单机 AI 随行搭子、二楼体育馆醒狮舞步演出（醒狮保持精模展示）。
- **✅ B 组 · 自由校园世界（默认入口，`src/sandbox/`）Phase 1 首发 3 件套**：
  1. **报告厅黑钢琴双模式**：真实懒加载采样 + 自动演奏 + 键盘/触屏自己动手弹 + 88 键贴片高亮 + LED 音浪 + **离厅 600 Hz 隔墙余韵**；
  2. **篮球投篮运动**：二楼体育馆东西双筐 + 北夹层数字计分牌实时跳分 + 室外示范蓝红球场（蓄力弧线预览 + 两阶段穿网判定）；
  3. **海鸥翼主席台广播点歌**：PA 带通滤镜 + 按距离/入室衰减 + 主席台 `mat_rostrum_led` 滚动显示。
- **✅ A 组 · 具体模式（`src/modes/oneMoreTry/`）Phase 1 首发《再来一次就走》3 节点闭环**：
  - 足球分身传球（同屏分身硬上限 ≤ 5，超轻程序化剪影）+ 鹿苑定时自拍（含让半步）+ 报告厅乱弹钢琴 → **22:17 静默归途**重访现场 → 南门闸机祝福 + 旧收音机慢放八音盒版自己的走调琴声（零鸡汤旁白，终局允许不走）。

---

## 三、瘦身后的真正必要基础设施（`src/kernel/` 4 文件，~420 行）

| 文件 | 为什么是真刚需（砍掉会出真 Bug） | 故意砍掉的过度工程 |
| :--- | :--- | :--- |
| [contracts.ts](file:///D:/lsmxh/src/kernel/contracts.ts) | 冻结 A/B 共享接口，防止两组互踩 `main.ts` | 无多级嵌套作用域与复杂枚举 |
| [modeHost.ts](file:///D:/lsmxh/src/kernel/modeHost.ts) | 异步动态导入 `sandbox/index` & `modes/catalog`（保首屏轻量）+ 单调 `epoch` 防止双击切模竞态 + 扁平 `ResourceScope` 零泄漏清场 + 单槽 `captureKeys`（`Escape` 退出） | 砍掉 `AbortController`、多级 Scope 树、自定义 `ModeLoader`、多键栈与动态扩展注册表 |
| [screenBus.ts](file:///D:/lsmxh/src/kernel/screenBus.ts) | 统一管理 `DynamicTexture` 创建/还原/销毁保 `activeTextureCount` 零泄漏，**并在覆写静态冻结材质（`b8c7e22`）前自动 `unfreeze()`、释放时恢复贴图与冻结态** | 仅保留覆写与前置贴片两个最小原语 |
| [memoryBridge.ts](file:///D:/lsmxh/src/kernel/memoryBridge.ts) | A/B 禁止互相 `import`，需要 1 个极简 `localStorage` JSON 键值桥传递跨模式纪念品 | 砍掉 9 字段预定义 Schema、深拷贝草稿与 96 KB 守卫 |

- **已从 `src/kernel/` 删除**：`audioBus.ts`（271 行）与 `ballPhysics.ts`（396 行）——共享音频仅保留 `CampusServices.getAudioContext()` / `isAudioMuted()` 挂在既有 `soundscape.ts` 上；具体钢琴采样与篮球物理归各自垂直模块，遵循“两处真用到再抽共享”。

---

## 四、目录所有权与回归门槛

- **目录隔离**：`src/modes/` 归 A 组独占；`src/sandbox/` 归 B 组独占；两组禁止互相 `import`，严禁修改 `blender/`、`assets/`（除约定 `assets/audio/`）、`data/`、`raw/`；实景坐标统一参照 [V3_ANCHOR_SURVEY.json](file:///D:/lsmxh/docs/V3_ANCHOR_SURVEY.json)。
- **回归红线**：每次交付必过 `npm run typecheck`、`npm run build`、`npm run verify:dist` 及 `python tests/verify_v2.py --gpu`，保持首屏仅请求 `campus_exterior.glb`、`loadInterior` 独立懒加载、`window.__campusDebug` 旧签名全兼容、0 报错、零纹理泄漏。
