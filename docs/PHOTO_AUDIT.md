# 全量 33 张参考照片等比例精修核查表（PHOTO_AUDIT.md）

> 核查日期：2026-12-20｜执行模型：Gemini Helium (XHigh)
> 覆盖范围：`references/` 下全部 **33 份独立素材**（`aerial/` 4 + `buildings/` 6 + `environment/` 6 + `supplementary/` 17，含 3 个 GIF 的 6 帧抽样拼图）；已用 SHA-256 校验 `raw/` 全部 19 个原文件均已在 `references/` 中覆盖（缺失 **0**）。

## 1. 关键新发现与等比例精修清单

| 来源照片 | 发现的实景特征与比例偏差 | 本轮精修动作 |
|---|---|---|
| `supp_04.gif`（末帧放大） | **`B2` 教学楼竖排蓝色牌匾清晰可读为“麓行楼”**；晨池为**三层金黄砂岩叠水瀑布**配宽阔池面与美人蕉/灌木丛 | 新增 `luxing_lou.png` 并同步 `B2` 楼名至配置/小地图/区域；升级晨池为三层跌水白沫瀑布与美人蕉丛 |
| `supp_15.png`（左下裁切） | **门卫室并非封闭白方块**，而是白色 U 形门框雨棚（平顶含 1 台空调外机）+ 左侧深色玻璃值班室 + 柱面竖排黑金牌匾 + 右侧开放式行人闸机通道（含 3 组不锈钢闸机） | 重建 `guardBooth` 为开放式框架门卫室、值班室玻璃幕墙、柱面铭牌、屋顶外机与 3 组行人通道闸机 |
| `field_view_north_buildings.webp`、`field_turf_twilight.webp` | **`NW_COMPLEX`（艺体馆）屋顶并非对称锯齿**，而是西高陡降→中谷→中高坡→东侧明显低矮平缓翼楼；南立面有**斜向室外大台阶坡道**；**`B1` 北长楼为 6 层**且南侧为深砖内凹阳台 | 修正 `NW_COMPLEX` `ridgeHeights` 精确比例并补东侧低翼与斜向坡道；`B1` 改为 `6` 层并强化西侧楼梯塔 |
| `field_view_north_buildings.webp`（`B2` 裁切）、`teaching_wings_pond_dusk.jpg` | 教学楼巨型红砖西门框内部并非深暗红砖面，而是**明亮暖米白墙面配错层退台飘板与通透栏杆**，门框顶为 5 根清晰白色格栅梁；右侧砖柱有细窄横窗 | 改造 `portalFrameWest` 内腔为暖米白底墙 + 错层退台白色挑板与玻璃/细铁栏杆 + 加密 5 根白色采光格栅 |
| `rostrum_canopy_front.webp`、`rostrum_canopy_wide.webp` | 主席台砖台含 4 组横长深蓝外开窗 + LED 横幅；顶部为**双翼上扬弧形白色张拉膜拱棚**（中脊立柱支撑、向外挑翼）、左右独立双排黑音响塔、玻璃护栏 | 重做主席台张拉膜双翼曲面拱棚比例、细化立柱斜撑与 4 组上悬窗分格，升级左右双排线阵音响架 |
| `supp_02.gif`（拼图） | 镜面水池北岸为**弧形深灰湿石挡水坎 + 白色弧形压顶步道**，“学会生存 学会关心”花岗岩景石为宽厚多棱浅银灰巨石 | 升级北岸弧形石坎与白色弧形收边，重塑多棱粗犷山石轮廓的校训巨石 |
| `supp_03.gif`（拼图）、`supp_01.webp` | 鹿苑花园实有 **4 只梅花鹿**（低头吃草/行走/卧息/后方站立）；木瓦方亭屋顶**更宽阔低缓（约 24°）**，前方有弧形红花檵木花境与石板弯径通往长椅 | 鹿苑增至 4 只不同姿态梅花鹿（新增低头吃草姿态）；压缓并加宽八层叠木瓦亭顶；补齐花园后侧黑色休闲长椅与石径收边 |
| `main_gate_dusk.jpg`、`main_gate_day.jpg`、`supp_14.png` | 主校门右侧 3 片阶梯白墙最外侧有 **1 片向右倾斜的收尾白板**（与左侧斜白圆柱呼应）；后方为深色斜格围栏 | 校门右侧增补倾斜白鳍收尾板与深色斜格衔接栏；确保麓山楼挑高大厅与白墙对齐 |
| `corridor_pergola_walkway.webp` | 一层红砖连廊水平**挑梁更厚重（约 1.18 m）**，内部木格栅细腻，主步道宽敞通透 | 加厚地面红砖连廊水平压梁，加密内顶木色格栅 |
| `teaching_facade_sunset.webp` | 北立面双联窗配垂直砖柱雨水管、西端楼梯核心竖窗与斜百叶；新建行道树配有**绿色木质三角支撑架**；草坪边缘配极简矮蘑菇灯 | 在绿带及庭院新栽树木添加简约三角木支撑架；完善教学楼西侧楼梯通风横窗细节 |
| `field_flagpoles_sunset.webp`、`basketball_courts.jpg` | 球场南端旗台为白色带竖缝低墙仪仗基座；4 角**高杆投光灯架**配横向 LED 大灯盘；篮球架为深绿方管臂+银边透明板 | 细化旗台基座竖缝与白色护栏感；升级 4 角高杆灯为多灯珠宽灯盘阵列；微调篮球架悬臂比例 |

## 2. 全部 33 份素材核对状态

- **`aerial/` (4/4)**：`aerial_real_oblique.jpg`、`aerial_render_overview.jpg`、`aerial_topdown.jpg`、`campus_brochure_collage.webp` — 全部已逐张审查。
- **`buildings/` (6/6)**：`corridor_pergola_walkway.webp`、`main_gate_day.jpg`、`main_gate_dusk.jpg`、`teaching_facade_sunset.webp`、`teaching_wings_pond_day.jpg`、`teaching_wings_pond_dusk.jpg` — 全部已逐张审查。
- **`environment/` (6/6)**：`basketball_courts.jpg`、`field_flagpoles_sunset.webp`、`field_turf_twilight.webp`、`field_view_north_buildings.webp`、`rostrum_canopy_front.webp`、`rostrum_canopy_wide.webp` — 全部已逐张审查。
- **`supplementary/` (17/17)**：`supp_01.webp`、`supp_02.gif`、`supp_03.gif`、`supp_04.gif`、`supp_05.png`–`supp_17.png` — 全部已逐张/逐帧审查。

## 3. 保留的未确认项

- **`B1` 北长楼正式楼名**：`plaque_b1.png` 放大后仅 3 个模糊像素点，无法可靠辨识汉字，继续保留临时编号 `B1`。
- **`NW_COMPLEX` 东侧低翼精确进深与 `B1` 南侧具体房间开窗尺寸**：按照片相对比例近似。
- **园内细小灌木/花草物种及确切株数**：程序化分层群落再现色彩与体量层次。
