# V2 第二阶段 · 模块④ 鹿苑凉亭、海鸥翼主席台、看台与升旗台

设计基线 e20cb71，数量基线 screenshots/v2_s2m3_exports.json。Blender 世界米，X 东、Y 北、Z 上。按 supp_01.webp、supp_03.gif、rostrum_canopy_wide.webp、rostrum_canopy_front.webp、field_flagpoles_sunset.webp 对图签核。曲面、构造及视点为拟建控制值，尚未建模、实景射线验收或实走。下列三项优先于旧模型外观。

* 园心 D=(90,−32)，旧亭心 P=(91.2,−28)。本次亭移到 D，保留 P 作为原三株红枫的计算基准。旧独立长椅在新亭内，须随园建调整。鹿和植物不随亭平移。
* 杆身顶、旗布上角和金球中心有三个标高。锁定原杆长及 livingWorld.ts 的 polePos，见 §5。禁止把旗布抬高 120 mm。
* checkin.ts 实际 ID 为 deer_garden 和 **flag_terrace**，没有 rostrum_flagpoles。保留十点及原半径，不为主席台虚构触发器。

## 1　施工范围与接线

B 新建 blender/generators/pavilion_rostrum_modules.py。PavilionRostrumKit(mats) 按 GatePondKit、BackGateCorridorKit 实现 master(key,builder)、place_grouped(node_name,mesh,col,instances)、summary_lines()。环境和体育各自构造一次，体育两入口共用同一 kit。build_deer_garden_pavilion(layout,mats,col,asset_lib,kit)、build_gullwing_rostrum(layout,mats,col,kit,*,terrace_z)、build_flagpole_plaza(layout,mats,col,kit,*,terrace_z) 返回新对象列表，调用方 objs.extend，一次登记。A 仅扩 tests/verify_v2.py。布局、覆盖清单、运行时和七室只读。

|现文件行段与锚点|替换边界|
|---|---|
|environment.py 469–502，if dg 至石组回退|保留 dcx,dcy、Random(707)、四草丘、六石及顺序。石组让路见 §2。|
|503–568，Continuous smooth 至 4 sika deer 前|原 18 段路、六汀步、基台、柱、座、匾、八层盒顶、灯全换为亭入口。调用前保留 pvx,pvy=D+(1.2,4) 供后文红枫使用。|
|569–599，deer_specs 至独立椅回退|原鹿分支原地保留。将独立椅调用及回退移进新入口，删旧椅，避免双放。|
|600 起至围栏|七丛灌木、红枫、旧冠卡随机消耗、mb_water.build、build_east_spine、东墙 add_fence_run(...,white_diag=True) 和外圈树灯原样保留。|
|sports.py 216–277，gs 至 mini-goals 前|保留 gs、gx,gy、pd,pl,ph 供后续引用。移除 mb_gs、mb_canopy 和旧主席台看台，调用新主席台入口。|
|278–295，mini-goals、PA|两小球门原位原材质。保留两组 PA 的高位声箱和横梁，将悬空双杆改为由新屋面吊挂，见 §3。|
|296–344，旧双翼至角墩末|删旧棚及挂箱、台墙、杆球和角墩，换升旗台入口。345 至 return 只对 mb_hoops、mb_nets 旧件 translate_z(tz) 并 build，删除失效引用。|

tz=float(tr.get("terraceHeight",0.90))，两入口传 terrace_z=tz。新几何直接写世界高，只加一次。保留 GROUND 运动平台、坡道、跑道椭圆、球场、大小球门、篮架、灯塔及其原变换。不得覆写 raw、用户模型、历史单包或复用室内导出流程。

## 2　A 鹿苑园路与方亭

以下 (u,v) 相对 D，z 为绝对高。南为匾额正面，西接 ROAD_EAST_AVENUE 的东沿 x=80，北、东设美人靠。动线如下，括号为世界平面坐标。

~~~text
                       北靠背
大道 (80,−33) ↝ (85,−32) → 西阶 (87.4,−32) → 亭心 (90,−32) │ 东靠背
                                             ↓ 南阶
                                  鹿群以西绕行，禁穿鹿体
~~~

* 石径用三次 Bézier 世界控制点 (80,−33)、(82,−33)、(83,−32)、(85,−32)，续直至 (87.4,−32)。等弧长分 14 块，沿切线法向各 .80，缝 .008，下设连续深灰缝底。首 .8 m 从路面 .050 顺降至 .012，其余齐草微抬 .012，厚 .065，边倒 .006。GROUND_DEER_PATH 顶面连续，外侧 .10 宽浅石收边齐平，无阻挡。六石沿用原 rock_moss_set_01 变体、旋角、尺度和 seed，前两石改至 D+(−4.2,1.65)、D+(−3.1,1.55)，其余四石原位。按实际石底贴丘，检查净路宽 ≥1.50。两盏 INST_ARCH_PAVILION_LANTERN 在 (−3.35,−2.45)、(3.65,1.60)，六棱脚径 .56、收腰柱径 .22、灯室 .32 方、挑盖径 .72，总高 1.28，rock_grey、stone_light、lamp_glow，脚设独立壳。原 charcoal_teak 的 modular_street_seating 移至 (90,−24.7,.02)，yaw=0、scale=1、DECOR，失效以 1.75×.50 座板、.40 高靠背和双弯腿回退，座高 .44。
* GROUND_DEER_PAVILION 两级同心切角方台，边长 5.20/4.40，切角 .20/.14，顶 .16/.32。stone_light 外缘 .055 厚，45° 拼角，鼻倒 .012，距边 .09 嵌 .025 宽、.008 深排水槽，槽底 concrete_dark。仅暴露环带及上台面作探针，立面 DECOR，无整台阻挡壳。南、西中央各留净宽 2.40，南侧到阶缘为止，不把靠近卧鹿的草地当作直通路。
* 四柱 (±1.72,±1.72)，COLLIDE_PAVILION_COLUMNS 用 .36 方切角 .045 的 wood_trim 柱，自 .66 至 2.92。十二边柱础从 .32/.38/.54/.63/.66 对应半径 .29/.31/.25/.23/.24，rock_grey，顶底 .025 铜环，实体同柱合并。北 v=1.78、东 u=1.78 各一段 2.60×.48 美人靠，石脚、五条木座板顶 .77、靠背外倾 9° 至 1.25、上下穿枋，独立 COLLIDE_PROXY_PAVILION_BENCH 贴座脚和靠背。四边环梁轴距 3.44，截面 .22×.26，底 2.92。每柱两向共八雀替，长 .58、高 .30、厚 .11，三折弧腹、挑头榫及金色端箍，最低 2.62。
* 南匾中心 (0,−1.89,2.86)，1.42×.10×.44，木框宽 .05，黑底金线。楹联中心 (±1.72,−1.955,1.70)，.22×.05×1.38，背留 .03 双垫块。couplet_black、blossom_gold，面层前移 .004。无现成鹿苑字图时用净框，不生成新图或伪字。
* DECOR_DEER_PAVILION_CANOPY 用四片连续深瓦坡，檐半宽 3.08，正脊沿 X 半长 .45。每边 16 等分，檐参数 s∈[−1,1]，檐高 3.20+.26s⁴。南北边对应脊点 (.45s,0)，东西边收至各自脊端。平面从檐到脊线性插值，t=i/8，z=(1−t)z檐+4.36t−.40t(1−t)。末端扇形三角收尖，四角共边，封 .095 厚底和滴檐。pavilion_roof 八行瓦口，正脊及四垂脊沿实际采样线扫 .15×.13 切角脊瓦。每坡 10 根 .065×.085 明椽沿底坡，尖端前截短防重合。中心宝顶十二棱铜座、收颈、金珠至 4.70。梁内悬灯半径 .19，底 2.68，顶以吊杆接脊底，暖芯内缩 .035。

### 鹿与暮景的冻结项

data/custom-models.json 的 deer 为 exterior、anchor=deer、heightM=1.25、forward=−Y、yawDeg=0、tag=INST、collision=none、fallback=legacy、maxTris=6000。按原序 (x,y,z,yaw_l,sc_l) 为 (87.8,−36,0,.22,1.02)、(89.8,−35.4,0,.65,1.08)、(91.7,−36.9,0,−.52,.98)、(93.5,−35,0,2.38,.82)。保留 has_valid_custom_slot 检查及 `asset_lib.place_custom_slot("deer", (dx_d, dy_d, dz_d), yaw_l + math.pi * 0.5, sc_l, col)`。无效走 _add_sika_deer，依次低头、带角、卧姿、幼鹿。部分成功须先回收本次已放副本再全量回退，最终恰四只。不得改原件、联网取鹿或把原件发到前端。

新 kit 不读 rng_dg。保留三枫 (95,−28.6)、(87.3,−30.2)、(96,−25.6) 的独立种子及 14 卡消耗。第二株距新西北柱较近，实测树干与檐、柱、路的交集，禁止挪树，必要时局部调整西北挑檐并回报。FX_DEER_GARDEN_FIREFLIES 发射点 (90,−32,1.5)，Babylon 局部盒 (−6.5,−.4,−7.5)…(6.5,1.8,7.5)，对应世界 X=83.5…96.5、Y=−39.5…−24.5、Z=1.1…3.3。保留 24 容量、6/s、花瓣与开关，禁止整园加盖或扩碰撞。

## 3　B 东向主席台与双翼

局部 u=x+96.5、v=y+12、h=z−.90，东为 +u。主体 6.50×18×3.20，顶 Z=4.10，石面厚度计在 3.20 内。原额外 .24 帽板不叠加。

* **双翼**　DECOR_ROSTRUM_CANOPY_ROOF，u=−4.45…5.45，v=−9.60…9.60。取 q=|v|/9.60、r=(u+4.45)/9.90，顶 h=7.60−.85+1.15q²+.42sin²(πq)+.18sin(πr)。每半跨 16 站、进深 8 格，中谷共线，底沿 Z 下移 .14，封边、平滑内法线、硬折檐边，canopy_white。周边 .10×.21 切角包铝，下翻 .045 滴水。u=−3.5,−1.5,.5,2.5,4.5 五道顺 Y 弯檩 .09×.14。v=0,±2.4,±4.8,±7.2,±9.6 九榀横肋贴底，根高 .32、梢 .12、宽 .12。u=1.50,3.50 与 v=±1.2,±3.6,±6.0,±8.4 交点做 16 个 Ø.16 暖灯，环下露 .015、芯退 .02，禁穿顶。
* **承重**　COLLIDE_ROSTRUM_COLUMNS 四根，u=−2.10,+1.80 与 v=±7.20，h 从 3.20 至 5.70，十六边 metal_dark 管半径 .17→.13，.54 方倒角法兰厚 .055，四 M24 螺栓。每柱从 h=5.55 分叉到同 u、同侧 |v|=4.8,9.6 的肋底，半径 .105→.075，.018 厚三角节点板。两 PA 中心 u=3.83、v=±10.05，旧箱中心 h=5.22，双吊杆 v 偏 ±.24，底接 h=5.95 横梁，顶用伸臂回接 |v|=9.60 边肋，禁止落脚封梯。
* **台口**　GROUND_ROSTRUM_DECK 石面倒角 .018，砖台 brick_warm，东面四蓝窗 v=±1.90,±5.70，宽 3.05、高 .72、窗心 h=1.82，压边 .055。COLLIDE_PROXY_ROSTRUM_BASE 仅封台身四侧，侧面扣去梯顶通道。东栏 u=3.12，v=−8.64+1.728i，i=0…10，Ø.064 不锈钢柱、两层点夹、十片 .016 厚 glass_rail，片间让柱 .09，h=3.29…4.22，顶扶手 .07×.06 倒角至 4.30。COLLIDE_PROXY_ROSTRUM_GLASS 沿全栏厚 .08，从台面封到扶手。无重复透明背片。
* **侧梯**　两侧 9≤|v|≤10.8，从 u=3.25 向西，18 级，深 .29、高 3.2/18=.17778。第 i 级 i=1…18，东沿 3.25−.29(i−1)，顶 h=3.2i/18。u=−1.97…−3.25 为齐平台，向内转上台。GROUND_ROSTRUM_STAIRS 两段，前鼻倒 .009、嵌 .04 防滑条。两侧 |v|=9.06,10.74，Ø.05 斜扶手高 .98，每三级一柱，内侧止于 u=−1.97，外侧延至平台末端。用沿坡分段薄壳挡侧穿，平台后缘封栏，开口净宽 ≥1.15。柱脚不得落入转身圆。
* **陈设**　以下高从台面量。桌心 (1.10,0)，1.05×8.80×.82，int_pine_wood 圆边桌面、int_velvet_red 前裙离地 .04，每 .22 一浅褶，包两端。白讲台 (1.40,−5.80)，底 .62×.72、腰 .40×.52、斜面高 1.10。四把 INST_ARCH_ROSTRUM_CHAIR 朝东，u=−.52、v=−3.2,−1.1,1.1,3.2，.50×.48、座高 .46、总高 .92，弯背、软垫、钢脚。桌椅讲台各贴独立简壳。西背墙 u=−3.25…−3.05、|v|≤8.96、高 2.85，COLLIDE_ROSTRUM_BACK。LED 净面 u=−3.01，宽 12、高 1.50、底 1.12，外框前缘 −2.97，四边 .075 拉丝铝，mats["rostrum_led"] 即 mat_rostrum_led，+X 正读。禁保留东面旧屏。

## 4　双侧六阶看台

两翼中心世界 y=5.8,−29.8，长度各 14，10.8≤|v|≤24.8。每翼 j=0…5，从 u=3.125−.95j 向西进深 .95，顶 h=.48(j+1)。concrete_dark 阶体、.025 切角，bleacher_blue 座条深 .64、高 .12，东西留出踏面。各翼 |v|=17.8 中分净宽 1.50 通道，完全切断座条和大阶，每排分三小步 .95/3×.16，GROUND_ROSTRUM_AISLE 连续 18 级，浅石鼻 .035。两侧 GROUND_ROSTRUM_TIERS 顶面接齐，座条用独立壳，禁止整排跨通道封堵。

背缘 u=−2.575，后栏每翼 10 跨×1.40，INST_ARCH_ROSTRUM_RAIL，每跨高 1.10，双横杆、十根 .022 竖杆。两端阶形颊墙宽 .14，顶高出本级 .18，.18 宽石帽倒 .015，侧栏按 .95 跨另建母件，后侧及端侧逐段 COLLIDE_PROXY_ROSTRUM_RAIL。两幅 bleacher_banner 面向 +X，u=−2.465，中心 |v|=17.8，宽 12.32，h=3.04…3.90，铝框宽 .045，字面与支承净离 ≥.012。屏与横幅均以 quad 单面 UV，沿 +Y 从左到右、+Z 向上，核读“做有理想  有本领  有担当”，禁镜像、重叠闪烁。

## 5　C 升旗台与动态旗

F=(−59,−52.5)。GROUND_FLAG_PLATFORM 上台 10×4，总升高 .45，世界顶 1.35。下阶 10.80×4.80 顶 1.125，上阶顶 1.35，两踢面各 .225，小于 fpsController 的 STEP_HEIGHT=.42，主席台楼梯仍执行 .18 上限。切角 .16、浅花岗岩鼻 .045、倒角 .012，取消旧 .28 附加台与贯穿背墙。四角 (±4.4,±1.6) 方墩 .42×.42×.62，侧缘低收边宽 .09，中央南北通道不设坎。三杆自 1.35 起，不从球心倒推。杆脚 .48 方×.045 法兰、八栓、向西 .12×.10×.24 系索盒中心离台 1.10，杆径 .20→.11，十六边不锈钢，金球中心比杆端高 .12，半径 .13，分纬圈收口。每杆下段和墩独立 COLLIDE_PROXY_FLAG_*，不做横贯三杆的壳。

|旗 / x，公共 y=−52.5|杆长|钢杆顶 Z|polePos 上角 Z|球心 Z|布宽×高|
|---|---:|---:|---:|---:|---|
|blue / −61.8|13.50|14.85|14.73|14.97|1.85×1.22|
|china / −59.0|15.20|16.55|16.43|16.67|2.35×1.56|
|white / −56.2|13.50|14.85|14.73|14.97|1.85×1.22|

每杆在 Z顶−.12 做同轴挂环。livingWorld.ts 旗中心为 (x+w/2,y,Z挂−h/2)，转 Babylon (−x,z,−y)，局部 bx=+w/2 的整条升旗边 u=0，向世界东飘。只由 LIVING_WAVING_FLAGS 创建 14×6 细分旗布，GLB 和 Cycles 都不加静态旗。杆身独立命名 DECOR_FLAG_SHAFT_BLUE/CHINA/WHITE，环、球分网，避免用金球包围盒误验杆高。

## 6　几何、运行时与配额

* 新建筑全部 ArchMesh(name,materials)。solid(lo,hi,mat,bevel=…,segments=1) 做切角构件，sweep(path,section,up,mat) 做闭截面线脚，变截面用分站 quad 共边封口，柱杆用 cylinder(p0,p1,r0,r1,mat,segments=…)。禁止 add_box 堆叠。所有槽在 bm.to_mesh 前绑定，finish(tri_limit=…) 后查材质索引、退化面、UV、法线。既有 CC0、鹿及场地回退沿原链。只复用 mats，缺金属时仅加纯色 PBR 不锈钢 (metallic .85, roughness .27)、铜 (.78,.34)。不新增图片或图像引用，室外 images≤111，按内容散列查新增。
* 母件局部原点落脚，place_grouped 传 [((x,y,z),(rx,ry,rz)),…]，单位缩放。INST_ARCH_PAVILION_* 与 INST_ARCH_ROSTRUM_* 分组，旗台重复五金用 INST_ARCH_ROSTRUM_FLAG_*。重复同形件共享 mesh，验证 EXT_mesh_gpu_instancing 及实际变换数。禁对 COLLIDE、GROUND 或其祖先做 EXT 或共享实例。proxy_box(lo,hi,mat) 仅作隐藏简壳，曲折部位分段。实体与壳不可重复烘焙同一阻挡面。
* loadCampus.ts 按父链分类。COLLIDE_* 原件 group=2/mask=0，烘焙阻挡 1/0，PLAYER 1/1，GROUND_* 探针组 2。COLLIDE_PROXY_* 不可见、不收投影，Cycles 同样排除纯壳。两顶必须在 DECOR 分支命中 /(CANOPY|PERGOLA|ROSTRUM.*ROOF|ROOF.*ROSTRUM)/，入 alwaysCasters 且收影，普通 DECOR 不保证收影，INST 仅高档投影。避免家具挂在 CANOPY 父链下。
* ③室外 15,766,224 B，唯一 215,282 面、展开 739,611 面。八包 18,739,932 B、796,404 面，七室 56,793 面。④净增 ≤70,000，暂分亭路 19k、双翼钢构 15k、台梯家具 12k、看台 15k、旗台 5k、壳及余量 4k。实例逐个展开，覆盖鹿若启用同样计入。名义 810,000 / 867,000，联立净增后执行 **809,611 / 866,404**。室外 ≤18 MiB 即 18,874,368 B，绝对 32 MiB。七室各 ≤8 MiB，逐件与③冻结散列及 MODULE2_INTERIOR_SHA256 一致。八包加额外烘焙副本、头像及程序峰值 ≤1,500,000。
* 优先满足③旧闸 787,235 / 844,028 及 16.5 MiB。若超出，旧全场阈值保留作历史快照对照，显式报告差值，当前全场按④判定。①②③局部几何、贴图、实例及散列断言全部保留，旧宽泛 INST_ARCH_ 计数排除本模块两前缀。

## 7　独立 Cycles 近景

build_campus.py 在 CYCLES_CLOSEUP_MODULES 增 pavilion_rostrum，独占分派 run_cycles_closeup_pavilion_rostrum()。渲染前 _snapshot_glb_sha256() 核实室外及指定七室均在。try 内同生成器建完整邻景，不保存、不导出、不隐藏真实遮挡。finally 重读路径集合及每件 SHA-256，缺失、增删、变化均列出并非零退出，保留原异常。1280×720、100%、48 spp、OIDN，OPTIX 优先，不可用或单帧失败转 CPU 并记录。水平传感器 36 mm，−Z 看目标、Y 向上，太阳方位 +X 向 +Y。

|后缀|location → target|mm|太阳方位/仰角 °|验收视线|
|---|---|---:|---|---|
|pavilion_detail|(90,−40,2.1) → (90,−32,2.25)|20|285/36|南向北，两柱间看匾、灯、雀替，含阶鼻和宝顶。|
|pavilion_garden|(78,−44,9) → (87,−33,1.7)|19|225/40|西南俯看大道接缝、曲径、西阶、鹿群与亭顶。|
|rostrum_canopy|(−76,−15,4.8) → (−96,−12,5)|26|335/28|东偏南看双翼全宽、中谷、斜撑、玻璃和屏。|
|rostrum_bleachers_flags|(−31,−65,11) → (−74,−34,7)|24|35/32|东南高位看近景三杆与台角、远景双侧看台和后栏。|

输出 screenshots/v2_s2m4_cycles_<后缀>.png。已按针孔投影核算代表点，半幅归一化绝对值横/纵最大约 .66/.81（南檐角、宝顶、南阶）、.45/.52（路头、脊顶、鹿区、弯点）、.82/.65（两翼前角及台脚）、.43/.76（中挂点、台前角、看台两端和主席台）。这只验证取景。施工后逐机用 evaluated scene 对每个关键面中心及四内缩角作首交检测，细杆取上中下三点。中心及至少三角可见，杆挂点全可见，透明玻璃另记穿透链。记录像素、距离、首交名，尤其检查西北枫、连廊、球门网和灯塔。失败先报遮挡再修订机位，双端同步重拍，不得以投影通过代替可见性通过。

## 8　验收矩阵

1. B 在 verify_exports.py 接 audit_module4_exterior(doc,nbytes,expanded_tris,bin_data,layout) → report,errors，写室外分项、顶层 module4 和退出码。解析索引、POSITION、UV、父链矩阵和每个 EXT 变换，逆 glTF Y-up，源容差 .0001 m、导出 .001 m。无可用 Draco 解码即失败。检查旧合并网残片、材质槽、有限坐标、正面积、无重面、无悬柱、无重复壳和新图。按组件核四柱八雀替两靠、两屋面、四钢柱八叉、双十八梯、十一柱十玻璃、四椅一屏两横幅、两组六排及两条十八步通道、三杆四墩，按共享 mesh 和变换计数，禁止按材质 primitive 重计。
2. 从 livingWorld.ts 逐 kind 提取三组 polePos、w、h，解析失败或缺项即报错。分别拟合杆端环心、挂环、球心，对照 §5 固定表、layout 和 TS 三方，核实无旗布。核对覆盖清单与四次放置记录，回退按合并网四处局部几何及生成日志验证，另测无件、有效、途中失败。核植物变换、鹿距台缘、道路扫掠及树干交集。顶层逐件哈希、字节、净增和总量独立硬判，七室为 auditorium、canteen、gym、dorm、art_studio、classroom、office。
3. A 在 tests/verify_v2.py 增 run_stage2_module4，沿用自由相机和 HUD 复位，四机同表，坐标 (−x,z,−y)，垂直 FOV=2 atan(36×9/(32×lens_mm))。输出 screenshots/v2_s2m4_web_<后缀>.png，补台上 (−94,−12,5.8) 看西屏、北看台 (−84,5.8,4) 看横幅。查双档投影名单、玻璃混合、字向、掠角闪烁和阴影。记录相机恢复。
4. 清进度，FPS 禁飞、禁跳，只在起点落位。按曲线切线从 (79,−33) 经西阶至 D，再走回。另从 D 向南下至 (90,−34.8) 回转。两梯分别 y=−2.1,−21.9，自 x=−92.5 向西至 −99.1，向内转到 |v|=8.4 再原路返回。看台 y=5.8,−29.8，从 x=−92.7 西行至 −98.9。旗台 x=−57.6，从 y=−64 北行至 −49 再回。逐帧存脚位、探针、接地、横漂和台阶序号，核各顶高 ±.03、横漂 ≤.15、无穿落卡滞，不得中途传送。分别触发 deer_garden (90,−32,0) 半径 9.5 和 flag_terrace (−59,−52.5,.9) 半径 10，各新增一次。
5. 从亭心斜撞东北柱、正北撞靠背，从台上 (−94.4,−12) 向东撞玻璃、(−96.5,−4.8) 向东撞钢柱，从 (−59,−54) 北撞中杆。记录真实 group 1 命中、停距与半径 .36 椭球扫掠预测差 ≤.05，持续按键 .5 s 不穿，松开可退，相邻开口可走。测试不得依赖场界限位。
6. 采三面 WAVING_FLAG_* 在至少 1 s 内十帧世界顶点，七个升旗边点水平贴轴且顶点对表误差 ≤.001，自由端位移峰峰值 >.01。入室隐藏、退出恢复。高画质粒子开启切 dusk，等 2 s 检查萤火 started、活粒子 >0、发射盒及发射率；白天、关粒子或入室停止发射，允许存量按寿命消退，返回黄昏复启。检查发射边界时不以漂移后的粒子位置判错。
7. 先存 HEAD、工作树、八包 SHA。下列仅为实施后命令。保留①至③、足球、首屏同源懒载、七室事务、两部署路径及故障注入全回归。正常路径零控制台错误与未处理拒绝。图和报告绑定提交、SHA、设备、Blender、后端、浏览器与 WebGL 版本。同因连续三次失败记录根因及替代方案。

~~~powershell
$blender = 'D:\modify\Blender-5.3.0\blender.exe'
& $blender --background --python-exit-code 1 --python blender/scripts/build_campus.py -- --no-render --only-exterior
python blender/scripts/verify_exports.py --json screenshots/v2_s2m4_exports.json
& $blender --background --python-exit-code 1 --python blender/scripts/build_campus.py -- --cycles-closeup pavilion_rostrum
npm run typecheck
npm run build
npm run verify:dist
npm run preview
# 另开终端，确认预览后运行
python tests/verify_v2.py
~~~
