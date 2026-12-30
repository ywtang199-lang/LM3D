# V4.4 四栋教学楼西梯试玩

[主校门](http://127.0.0.1:4244/)保持原出生点。快捷入口从各楼南面石阶前开始，向前上台阶，右手边进一楼教室。出门走西梯，左侧上楼，半平台向右折返。二楼同一位置也能进门。F 切换视角。

| 楼栋 | 配置 ID | 南墙 Y（米） | 东侧连桥接缝 Y（米） |
| --- | --- | ---: | --- |
| [麓学楼 2 号](http://127.0.0.1:4244/west2.html) | B5_TEACHING | -37.75 | -36.75 至 -34.25 |
| [麓问楼 3 号](http://127.0.0.1:4244/west3.html) | B4_TEACHING | -12.75 | -11.75 至 -9.25 |
| [麓思楼 4 号](http://127.0.0.1:4244/west4.html) | B3_TEACHING | 12.25 | 13.25 至 15.75 |
| [麓辨楼 5 号](http://127.0.0.1:4244/west5.html) | B2_TEACHING | 37.25 | 38.25 至 40.75 |

## 范围和回退

四栋楼在当前北区工作区内均为 46 × 14.7 米、五层、层高 3.85 米，东侧接缝 X 为 70 米，二楼地面高 4.27 米。使用各自的模型锚点和同一套西梯设计。仅开放每栋西梯旁一、二层各一间教室，沿用同一套家具，未核实真实班级编号和布置。三至五层和其他开间保持原状。参考输入及本地北区依赖见 [V4.2](V42_SAMPLE.md)，流式加载策略见 [V4.3](V43_SAMPLE.md)。

启用列表在 [wings.json](../data/v4/wings.json)。单栋回退时移除对应 ID，保留至少一项，从合包步骤开始重建并重启试玩服务。每次都从原室外包开始，跳过的楼保留原门窗、围护和楼梯，清除对应的试玩教室文件。完整回退可直接使用标准构建，或用 `python -B scripts/preview_v42.py --v43` 查看此前保留的单栋版本。

## 复现

从仓库根目录执行，使用本机 Blender 5.3 和已有 Playwright Chromium 环境。四份补丁分别读取同一母场景，不回写 .blend 或正式 GLB。

```powershell
npm run typecheck
npm run build
npm run verify:dist
$wings = Get-Content -Raw data/v4/wings.json | ConvertFrom-Json
foreach ($id in $wings) {
    blender -b --factory-startup --python-exit-code 1 -P blender/scripts/build_v42.py -- --wing $id
    if ($LASTEXITCODE) { throw $id }
}
node scripts/pack_v42.mjs --v44
node scripts/compress_dist_models.mjs --v44
node scripts/verify_dist.mjs --v44
node tests/verify_v44.mjs
python -B scripts/preview_v42.py --v44
```

试玩服务启动后，在另一个 PowerShell 运行下列测试。串行执行避免多个浏览器同时占用显卡。

```powershell
python -B tests/verify_v44_views.py
python -B tests/verify_v44_session.py
foreach ($id in (Get-Content -Raw data/v4/wings.json | ConvertFrom-Json)) {
    $dir = ".cache/campus/v44/$id"
    python -B tests/verify_v42_walk.py --dist .cache/campus/v44/dist --west-json "$dir/west.json" --out "$dir/contacts"
    if ($LASTEXITCODE) { throw $id }
}
```

## 证据说明

- 实走以楼外起点定位一次，用键盘连续走完两间教室、折返梯与返回室外的路线。墙、护栏和桥接检查另行定位。开局不应请求教室，实走只请求当前楼对应的楼层包，返回后检查卸载。
- 旧的帧采样在慢帧下可能漏掉 0.30 米的踏面。保留每帧的记录和漏采列表，另由控制器在每次物理分步着地时记录实际坐标。两个来源均按相同踏面矩形和高度阈值判定，不补插值，移动速度、角色尺寸和台阶几何不变。
- 静态预算按实例展开所有模型并估计烘焙代理。运行时人物、粒子及其他程序网格的峰值仍需独立核算。固定机位记录为高画质 1440 × 810，每个机位取 60 个帧间隔，不能外推到所有设备。
- 树冠检查从树模型顶点、旋转和缩放计算南北范围，仅移动试玩包中靠近样板的树。按外墙预留 0.30 米，压缩后复查至少 0.20 米。树位为局部近似，未对正式模型重新烘焙。

## 2026-12-30 验证结果

首次按画面帧记录时，2、3、4 号楼各有部分踏面没有采到，5 号楼通过。启用实际落脚记录后，四栋楼分别通过了双视角检查及门侧墙、相邻封墙、内栏和外墙的阻挡与退回检查。记录保留在 [截图目录](../screenshots/v44/)，楼号后的 walk 为首次结果，contacts 为增加落脚采样后的复测。两次的代码基线、模型散列和设备信息见各自报告。

初次查看 [2 号楼一楼](../screenshots/v44/2-F1-before.png) 时发现树冠越过墙面。将[八棵树](../screenshots/v44/trees.json)沿南北方向移动约 0.25 至 1.84 米后，[同机位](../screenshots/v44/2-F1.png)窗框及室内墙角已露出。修订前后解码得到的地面和碰撞网格散列一致。最终版本复查了四处东桥，均从二楼走到主桥再退回，桥面高 4.274 米，室内高 4.270 米。

[静态检查](../screenshots/v44/geometry.json)统计 3,430 个 GPU 实例，模型展开 851,601 面，按命名估计烘焙代理 101,450 面。室外包为 7.74 MiB，八份桌椅及碰撞包分别为 207 至 209 KiB。独立回退试验在临时目录禁用 4 号楼，验证旧楼壳仍在、该楼新墙和教室包移除、其余三栋的六个教室包保留。

[最终机位报告](../screenshots/v44/views.json)取自 RTX 5060 Laptop 和 Chromium 149。八个教室机位帧间隔中位数约 16.7 毫秒，P95 为 16.7 至 16.8 毫秒，绘制调用 306 至 562 次。这些是静止机位短测。位置切换和模型加载时的流畅度仍需单独评估。
