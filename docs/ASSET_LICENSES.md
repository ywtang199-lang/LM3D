# 资源来源与许可记录（ASSET_LICENSES.md）

| 资源 | 来源 | 许可证 | 备注 |
| --- | --- | --- | --- |
| 校园参考照片 (`raw/`, `references/`) | 用户本地提供 | 仅用于个人开发参考，不随构建产物对外分发 | 原始文件未修改 |
| 3D 模型 (`assets/models/campus.glb`) | 项目内 Blender 5.3 Python 程序化脚本原创生成 | 项目自有 | 可由 `blender/scripts/build_campus.py` 完整复现 |
| 程序化贴图 (`assets/textures/*.png`) | 项目内 `PIL + numpy` 脚本原创生成 | 项目自有 | 可由 `blender/scripts/generate_textures.py` 完整复现 |
| Babylon.js (`@babylonjs/core`, `@babylonjs/loaders`) | npm 官方开源包 | Apache-2.0 | 无商业资产 |
| Vite / TypeScript | npm 官方开源包 | MIT / Apache-2.0 | 开发构建工具 |

未调用任何付费 3D 生成服务、未租用云 GPU、未引入未授权商业资产。
