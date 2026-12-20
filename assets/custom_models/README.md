# `assets/custom_models/` — 静态覆盖件投放指南（V2）

本目录用于**可选**替换校园中的 7 个重点资产槽位（见 `data/custom-models.json`）。
`build_campus.py` 只读取本目录中的 `.glb` 文件作为输入，**永不覆盖或删除**你投放的文件。
没有文件时，构建自动使用指定 CC0 / 程序化倒角母版 / 原几何回退，不影响八包导出与验收。

> 投放后需重新运行 Blender 构建以写入导出包：
> ```bash
> D:\modify\Blender-5.3.0\blender.exe -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render
> python blender/scripts/verify_exports.py
> ```
> 若投放了存在但无效的 GLB（损坏、外链、空几何、静态槽含骨架/动画等），构建会明确报错并中止（发布审计要求）；删除或修复该文件即可恢复。`student_avatar.glb` 不经过 Blender，仅由网页运行时按需加载。

## 1. 槽位清单与硬性要求

所有 GLB 必须为 **自包含 glTF 2.0 二进制（`.glb`）**：不能引用外部 `.bin` / 贴图 URL，不能含 `NaN/Infinity` 顶点；贴图（PNG/JPEG/WebP）打包在 GLB 内即可。
构建时只将对齐方向、底心归零与目标高度**一次性烘焙进共享母版**，场景中的多实例共享同一网格数据块。

| 槽位 ID / 文件名 | 作用域 | 目标高度 `heightM` | 正面 `forward`（模型在 Blender 中应朝向） | 单份面上限 `maxTris` | 摆放锚点（Blender 世界坐标 m） | 说明 |
| --- | --- | ---: | --- | ---: | --- | --- |
| `confucius.glb` | `exterior` | 2.65 | `-Y`（南） | 30,000 | 孔子广场基座顶 `(6.80, 6.85, 1.75)`，场景偏航 `-90°`（面向西 `-X`） | 仅替换铜像；红色基座、`孔子` 题牌、汉白玉书卷保留。建议深古铜做旧质感（基色约 `[0.18,0.14,0.10]`，金属度 0.72，粗糙度 0.36），含作揖双手、长须、儒冠发髻 |
| `deer.glb` | `exterior` | 1.25 | `-Y`（南） | 6,000 | 鹿苑 4 处原鹿位：`(87.8,-36.0)`、`(89.8,-35.4)`、`(91.7,-36.9)`、`(93.5,-35.0)`，`Z=0.0` | 单一站立姿态模型由 4 个实例共享（接地尺度 `1.02/1.08/0.98/0.82`）。模型正面按 `-Y` 朝向制作，环境脚本会转换为原 `+X` 正面约定（`+90°`）。建议暖橙陶 `[0.82,0.42,0.16]` + 白色腹部/梅花斑 |
| `lion.glb` | `gym` | 2.25 | `-Y`（南） | 10,000 | 体育馆北侧看台前 `(420.60, 269.20, 0.0)` 与 `(429.40, 269.20, 0.0)`，面向球场（南 `-Y`） | 替换两套舞狮吉祥物；红/蓝配色可做在同一模型内或统一风格。建议保留白色绒球、金绣披风褶、圆耳、额镜 |
| `rockery.glb` | `exterior` | 3.64 | `-Y`（南） | 20,000 | 晨池假山 `(6.80, 50.30, 0.0)`，场景偏航 `-25°` | 仅替换 6 块主峰假山；14 块岸石、三级叠水瀑布水带、锦鲤、美人蕉与水池全部保留，请让山体与水带自然贴合。建议丹霞赭黄砂岩质感 `[0.76,0.52,0.28]` |
| `bicycle.glb` | `exterior` | 1.08 | `-Y`（南） | 1,800 | 车棚内 `Z=0.07 m` 停车垫，原 `(bx, cy+0.01)` 车位，场景偏航 `180°`（车头朝北 `+Y` 推入车架），含 ±0.08 rad 侧倾 | 替换全部车棚自行车（共享同一网格）。请保留轮辐镂空与两轮间隙，避免实心轮盘；不替换车棚钢结构与轮架导轨 |
| `piano.glb` | `auditorium` | 1.32 | `-Y`（南，键盘朝向观众席） | 12,000 | 报告厅舞台左前 `(304.80, 268.00, 0.92)` | 替换立式钢琴；琴凳 `(304.80, 267.20, 0.92)` 与三层合唱台保留。建议倒角琴黑箱体、52 白键 + 36 黑键、斜置谱架/乐谱、3 黄铜踏板、黄铜合页 |
| `student_avatar.glb` | `runtime` | 1.72 | `-Y`（Blender 约定，映射到网页 `+Z` 角色前方） | 35,000 | 由网页运行时加载（`custom_models/student_avatar.glb`），**禁止导入 Blender** | 必须自包含 GLB；脚底中心在 `Y=0`（Blender 底心 `(0,0,0)`）；可含骨架与 `idle`/`walk`/`run`/`jump`/`sit`（大小写不敏感）原地动画，关闭根运动。无文件/解析失败/超面上限时网页继续使用程序化校服角色 |

> 摆放坐标/朝向汇总自 `docs/V2_VISUAL_GROUNDING.md` 第 5 节；高度归一化不会做非等比压扁，始终等比缩放到 `heightM`，底心（X/Y 包围盒中心 + Z 最低点）对齐锚点。

## 2. 建模与导出建议（免费/常见工具）

### Hunyuan3D / Tripo 等图生 3D（`confucius`、`deer`、`lion`、`rockery`）
1. **先裁切参考图**：仅使用获得授权的裁切参考图；禁止上传含可识别学生或无授权的原始校园照片。
2. 生成单视角/多视角网格后导出 **GLB**（勾选内嵌贴图、不导出相机/灯光；静态槽不要保留骨骼与动画）。
3. 在 Blender 中导入后检查并清理：
   - 删除隐藏面/内部面与游离顶点；
   - 若超过 `maxTris`，在母版阶段减面（保留 UV 与轮廓；也可直接按上表上限控制导出）；
   - 确认模型正面朝 **`-Y`**（Blender 前视图方向），底部落在 `Z=0`；
   - 检查所有坐标/UV 为有限数值，贴图尺寸建议 ≤1024px（小件 ≤512px），整体 GLB 尽量 < 4–8 MB；
   - 导出 glTF 2.0 Binary (`.glb`)，勾选 `+Y Up`（Blender 默认），取消相机/灯光/动画（除非确有必要）。
4. 核对导出/再分发许可，并在 `data/custom-models.json` 对应槽位的 `licenseRef` 填写授权说明/链接（例如 `"CC-BY-4.0: ..."` 或 `"project-owned"`）。未投放时保持 `null` 即可。

### 角色：VRoid Studio（`student_avatar`）
1. 在 VRoid Studio 制作穿麓山梅溪湖校服的角色并导出为 **`.vrm`**。
2. VRM 不能仅改后缀当成 GLB 使用；请用 Blender 的 VRM 插件或 VRM 转换工具转换为标准 **glTF 2.0 GLB**（保留骨骼、蒙皮与动画），或直接用 Blender 重定向标准骨骼并导出 GLB。
3. 动画命名：`idle`、`walk`、`run`、`jump`、`sit`（大小写不敏感），原地循环，禁用根运动/自动播放。缺片时网页会回退 `idle` 或静态姿势。
4. 高度统一 1.72 m（脚底中心为原点），面数 ≤35,000，贴图内嵌。放入 `assets/custom_models/student_avatar.glb` 后刷新网页即可试用；头像不会进入任何 Blender 导出包，也不会被构建脚本修改或上传。

### Blender 手工建模（`bicycle`、`piano` 或自行精修其它槽位）
- 倒角/减面/曲线转网格全部在母版完成；导出时保持对象变换为原始位置前先 **Apply Rotation & Scale**（`Ctrl+A`），只保留平移（或直接放置到原点）。
- 正面统一朝 `-Y`，底部放在 `Z=0`，X/Y 居中；高 2,000 面以内的模型建议 `export_apply=False` 并确认无未应用修改器。
- 导出命令（示例）：
  ```python
  bpy.ops.export_scene.gltf(
      filepath="assets/custom_models/piano.glb",
      export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
      export_materials="EXPORT", export_texcoords=True, export_normals=True,
      export_lights=False, export_cameras=False, export_animations=False,
  )
  ```
- 模型放置后可用 `python blender/scripts/verify_exports.py` 复核八包结构、面数与体积预算。

## 3. 目录状态说明

- 仓库默认**不包含**任何 `.glb` 覆盖件（本目录仅保留本说明）；投放的 GLB 是否纳入版本管理由你自行决定，并请同步登记 `data/custom-models.json` 的 `licenseRef`。
- 本目录不应存放与槽位同名的临时损坏文件——存在但无法解析的覆盖件会导致构建报错（这是有意的发布防呆）。
