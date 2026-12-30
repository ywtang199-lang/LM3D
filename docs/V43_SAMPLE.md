# V4.3 西梯与两层教室按需加载

[5 号楼西梯](http://127.0.0.1:4243/west.html)从南侧石阶前进入。沿用 [V4.2 路线和北区工作区输入](V42_SAMPLE.md)。[主校门](http://127.0.0.1:4243/)用于检查冷启动。V4.2 的 4242 端口仍指向旧版。

## 设计与范围

- 主相机同一帧画出地面和实体网格后才允许进入。仅天空、人物、打卡点以及反射和阴影通道不能解除等待。60 秒内仍未完成时显示失败，允许重新加载。
- 样板的两间教室各有一份桌椅和对应碰撞。楼板、门槛、楼梯及栏杆保留在室外包。同层距门 6 米内预取，出房且超过 8 米、离层或进入旧室内时撤销请求并释放已挂载资源。仅独立试玩页声明这些教室，正式部署沿用原八包。
- 等待时木门有碰撞。校验层号、世界包围盒、可见件和碰撞件后在同帧开门并更新探针。迟到结果丢弃。失败后距门 2 米内每隔 1.5 秒重试，连续失败三次后须先远离再返回。楼层原点、门宽和位置来自西梯空间配置。
- 调试入口 `window.__campusDebug.extensions.west.state()` 查看两层加载状态，`resources()` 依次返回场景网格、纹理、材质数。数量回落只能检测持续驻留的对象，不代表 GPU 显存测量。

## 复现

使用 V4.2 所述北区工作区、Blender 5.3、Node 和 Playwright Chromium。先按 V4.2 生成西梯空间清单，再运行以下命令。正式资产和 V4.2 输出保持原样。

```powershell
npm run typecheck
npm run build
npm run verify:dist
blender -b --factory-startup --python-exit-code 1 -P blender/scripts/build_v42.py -- --v43
node scripts/pack_v42.mjs --v43
node scripts/compress_dist_models.mjs --v43
node scripts/verify_dist.mjs --v43
python -B tests/verify_v43_stream.py
python -B tests/verify_v43_wall.py --dist .cache/campus/v43/dist --out .cache/campus/v43/wall
python -B tests/verify_v42_walk.py --dist .cache/campus/v43/dist --out .cache/campus/v43/walk
python -B scripts/preview_v42.py --v43
```

故障测试只对本地临时服务器注入延迟和错层数据。测试记录使用实际工作区产物，提交号标注测试时的基线，北区模型和既有移动手感修订仍在工作区。
