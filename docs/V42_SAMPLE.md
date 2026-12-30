# 5 号楼西梯与相邻教室试玩

本机运行 `python scripts/preview_v42.py` 后打开 [南侧起点](http://127.0.0.1:4242/west.html)。向前走上三级石阶，右侧木门进入一楼教室。出门后回到西梯，走左侧梯段，到半平台右转折返。二楼同一开间的教室也可直接进入。用 WASD 移动，点击画面控制视角，Esc 释放鼠标。根地址继续使用原出生点。

## 复现

使用当前北区修订版工作区，Blender 5.3、项目 Node 依赖和项目现有的 Python Playwright Chromium 环境。以下命令从仓库根目录运行。若 Blender 未加入 PATH，可用本机可执行文件替换命令中的 blender。

```powershell
npm run typecheck
npm run build
npm run verify:dist
python -B tests/verify_v4_west.py
blender -b --factory-startup --python-exit-code 1 -P blender/scripts/preview_v4_west.py
node tests/verify_v4_west.mjs
blender -b --factory-startup --python-exit-code 1 -P blender/scripts/build_v42.py
node scripts/pack_v42.mjs
node scripts/compress_dist_models.mjs --v42
node scripts/verify_dist.mjs --v42
python -B tests/verify_v42_walk.py
python -B tests/verify_v42_views.py --before
python -B tests/verify_v42_views.py
python scripts/preview_v42.py
```

基于 d187d62 加本地未提交北区修订，输入 SHA-256 如下。旧提交中的楼深只有 13.50 m，单独检出提交无法重建此版母场景。生成器会检查门窗与原场景锚点，遇到不匹配停止。

- blender/scenes/campus_v2.blend 为 6262ac60f4d8ec9e686567afdf18e2867af709c9d7b2855d83d24fb68c034451
- data/buildings.json 为 6044530495ad0a76ee0e72182eda593c0fb9e7f4a275057d9a56600830caf16e
- assets/models/campus_exterior.glb 为 8a2193f9fc56003ab1f8318a110d6e6499022ae83331eaf3951d46d11970b24c
- 候选压缩室外包为 d7a66e7432c68b8b3a3f8e2cf49d10e710ddeae16b85681d7cb0cbef5683fd5f

## 范围与假设

沿用 P013876、P013863 对应的敞开走廊与 P013888、P013875、P013900 对应的三级南阶。楼深 14.70 m、单跑扶手内缘间距 2.741 m 为当前建模假设。西墙授课、每室 16 张双人桌、木门常开、栏杆细部和照明为试验设计，未按现场测绘确认。

复用原楼体、梯板、墙体洞口与踏面。独立构建移除两扇关门及原长条封墙，保留相邻教室与高层的阻挡。GN 在两层排列局部窗母版，沿两跑的路径生成横栏。仅在独立导出前对这些局部求值。将 13 个节点合入已烘焙室外包的内存副本，保留原节点名、SPAWN_MAIN 及 244 个带 UV2 的图元。对 B2 西梯旧玻璃和压顶逐三角面裁切，修正上层玻璃下沿。新陈设没有独立重烘焙。正式七室仍按原入口加载，试验教室随室外包加载。

最初 Blender 内置 Draco 编码抛出 Windows 0xe06d7363。改用项目现有 Node 压缩步骤，限定为候选室外包。直接整包重导会损失现有烘焙光照，因此只合入变化的节点。开发期间发现的梯下露草、上层玻璃悬垂、靠墙扶手缺支架已在最终截图中复核。

## 验收口径

测试输出在 .cache/campus/v42 下。before 和 views 为同机位基线与样板，每组含早晨和暮色各八张。项目最暗预设为 dusk。两种视角分别只在路线起点定位一次，持续按 W，测试程序经调试接口控制朝向。完整路线结束后单独定位测试实墙、邻室、内栏和外墙，按 S 后退。报告与轨迹记录实际脚下网格，不把瞬移到检查点计入路线。

固定机位使用 RTX 5060 Laptop、Chromium 149.0.7827.55、1440×810 高画质。每处预热 60 帧，采 120 个帧间隔。清晨梯下和教室均约 60 FPS，暮色梯下 60 FPS、教室 59.5 FPS，四处 p95 在 16.7–16.8 ms。该结果仅覆盖静止机位。八包展开共 814110 三角面，未计运行时动态角色与碰撞代理峰值。独立样板未做全校推广、按需流式加载或低配硬件验收。
