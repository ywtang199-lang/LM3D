# 资源来源与许可记录（ASSET_LICENSES.md）

| 资源 | 来源 | 许可证 | 备注 |
| --- | --- | --- | --- |
| 校园参考照片 (`raw/`, `references/`) | 用户本地提供 | 仅用于个人开发参考，不随构建产物对外分发 | 原始文件未修改 |
| 3D 模型 (`assets/models/campus.glb`) | 项目内 Blender 5.3 Python 程序化脚本原创生成（启用 Draco level 6 压缩） | 项目自有 | 可由 `blender/scripts/build_campus.py` 完整复现 |
| 程序化贴图 (`assets/textures/*.png`) | 项目内 `PIL + numpy` 脚本原创生成 | 项目自有 | 可由 `blender/scripts/generate_textures.py` 完整复现 |
| 植物透贴叶片 (`assets/textures/foliage/*.png`) | 项目内 `PIL + numpy` 脚本 2× 超采样原创生成（香樟/红枫/红花檵木/粉花/美人蕉） | 项目自有 | 可由 `blender/scripts/generate_foliage_cards.py` 完整复现 |
| 室内场景贴图与北门铭牌 (`assets/textures/interiors/*.png`) | 项目内 `PIL + numpy` 脚本原创生成（12 张） | 项目自有 | 可由 `blender/scripts/generate_interior_textures.py` 完整复现 |
| `brick_warm` 贴图套（Diff/Nor/Rough） | [Poly Haven `red_brick`](https://polyhaven.com/a/red_brick) | CC0 1.0 | 经 `fetch_cc0_assets.py` 暖陶砖调色 |
| `brick_dark` 贴图套（Diff/Nor/Rough） | [Poly Haven `red_bricks_04`](https://polyhaven.com/a/red_bricks_04) | CC0 1.0 | 经 `fetch_cc0_assets.py` 深红砖调色 |
| `paving_courtyard` 贴图套（Diff/Nor/Rough） | [Poly Haven `concrete_tiles_02`](https://polyhaven.com/a/concrete_tiles_02) | CC0 1.0 | 经 `fetch_cc0_assets.py` 浅冷灰花岗岩调色 |
| `paving_red_brick` 贴图套（Diff/Nor/Rough） | [Poly Haven `red_brick_pavers`](https://polyhaven.com/a/red_brick_pavers) | CC0 1.0 | 庭院红砖步道 |
| `stone_light` 贴图套（Diff/Nor/Rough） | [Poly Haven `brushed_concrete`](https://polyhaven.com/a/brushed_concrete) | CC0 1.0 | 经 `fetch_cc0_assets.py` 浅暖银灰立面石材调色 |
| `asphalt` 贴图套（Diff/Nor/Rough） | [Poly Haven `clean_asphalt`](https://polyhaven.com/a/clean_asphalt) | CC0 1.0 | 外围柏油道路 |
| `lawn` 贴图套（Diff/Nor/Rough） | [Poly Haven `grass_ground`](https://polyhaven.com/a/grass_ground) | CC0 1.0 | 经 `fetch_cc0_assets.py` 鲜绿草坪调色 |
| `bark` 贴图套（Diff/Nor/Rough） | [Poly Haven `bark_brown_02`](https://polyhaven.com/a/bark_brown_02) | CC0 1.0 | 树木主干与分叉树皮 |
| `rock_grey` 贴图套（Diff/Nor/Rough） | [Poly Haven `rock_face_03`](https://polyhaven.com/a/rock_face_03) | CC0 1.0 | 经 `fetch_cc0_assets.py` 浅银灰花岗岩调色（校训石与园石） |
| `danxia_rock` 贴图套（Diff/Nor/Rough） | [Poly Haven `rock_boulder_dry`](https://polyhaven.com/a/rock_boulder_dry) | CC0 1.0 | 经 `fetch_cc0_assets.py` 金黄赭丹霞砂岩调色（晨池假山） |
| `pavilion_roof` 贴图套（Diff/Nor/Rough） | [Poly Haven `dark_wooden_planks`](https://polyhaven.com/a/dark_wooden_planks) | CC0 1.0 | 鹿苑木瓦凉亭与深木构件 |
| 晴天 HDRI 环境贴图 (`assets/env/campus_sky.hdr`) | [Poly Haven `kloofendal_48d_partly_cloudy_puresky`](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) (1K) | CC0 1.0 | 驱动 PBR 玻璃、水面与金属 IBL 环境反射；单文件 HTML 内置 gzip 离线加载 |
| 本地 Draco WASM 解码器 (`assets/draco/*`) | Google Draco (随 `@babylonjs/core` 本地拷贝) | Apache-2.0 | 零外网 CDN 依赖，支持离线 `file://` 打开 |
| 校训石 3D 雕刻文字轮廓 | 本机 Windows 系统字体 `STXINGKA.TTF`（华文行楷） | 仅烘焙为静态 3D 网格几何体（不随项目分发字体文件） | `DECOR_MOTTO_TEXT` |
| Babylon.js (`@babylonjs/core`, `@babylonjs/loaders`) | npm 官方开源包 | Apache-2.0 | 无商业资产 |
| Vite / TypeScript | npm 官方开源包 | MIT / Apache-2.0 | 开发构建工具 |

未调用任何付费 3D 生成服务、未租用云 GPU、未引入未授权商业资产。
