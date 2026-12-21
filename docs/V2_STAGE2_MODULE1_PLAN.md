# V2 第二阶段 ① ｜五栋教学办公楼立面与近景验收

设计基线 `2bb3541`，单位为 Blender 世界米、Z 向上。以下均为实施规格和验收上限，尚未生成新包或审片。B 负责生成器、审片及导出审计，A 负责浏览器回归。保持布局、室内配置、运行时和其他建筑不变。

## 1　先固定空间与碰撞

读取 `data/buildings.json`，沿用 `floor_z`。B2 麓行、B3 麓问、B4 麓学、B5 麓辩的中心 Y 依次为 44、19、−6、−31，X 范围 [24,70]，南北边 y0/y1 = cy ± 6.75（南取负）。五层高 3.85。九跨中心 x = 27.2 + (i+0.5)×39.2/9，i 从 0 开始。B6 麓山范围 [24,96]×[−70,−54]，14 跨步长 65.2/14，首层 5.30，以上四层 3.65。屋面分别为 19.25、19.90，女儿墙另加 1.15。

**每栋由同一份洞口、楼板和柱位表派生可见实体与阻挡面。** 按 `loadCampus.ts` 的父链标签分流，禁止把整栋细节并入旧 `COLLIDE_<bid>`。下表的 bid 使用完整配置 id。

| 对象名 | 几何与运行时职责 |
|---|---|
| `COLLIDE_<bid>_SHELL`、`_PORTAL`、`_PIERS`、`_DECK`（均带 COLLIDE 前缀） | 每楼独立世界网格。真正开洞的砖墙窗间带、梁、门架、粗柱、屋盖和悬挑板主体，保留主要外缘倒角。常规及高画质均投射并接收阴影。每个三角面也会被烘焙，严格限额。 |
| `COLLIDE_PROXY_<bid>_INFILL`、`COLLIDE_PROXY_<bid>_LOBBY` | 只补窗门洞后的封闭挡板、玻璃大堂边界和必要的柱脚空隙。按楼、按连续墙合并，单材质、无重复外皮，不跨走道。隐藏、无投影、无接收。两种 COLLIDE 原件 group 2/mask 0，烘焙体 1/0。禁止 GPU 实例化任何阻挡或探地件。 |
| `GROUND_<bid>_HALL` | 西门铺地与走道合成一块向上表面，探地组 2。移除旧 COLLIDE 地砖及重叠顶面，避免裸露竖边卡脚。 |
| `INST_ARCH_*` | 门窗、栏杆、灯、滴水、柱饰、压顶、百叶等接收阴影，仅高画质投影，无代理。 |
| `DECOR_<bid>_CANOPY`、`DECOR_<bid>_SIGN` | 实际雨棚由 CANOPY 匹配常驻投影和接收，标牌无投影也不接收。雨棚落地柱单独归实体。 |

构件不挂在异类标签父级下。检查导出后各 primitive 的实际名称链。常规画质关闭细节投影后仍应有门架、窗洞侧壁、板底、柱列和屋顶轮廓阴影。B6 玻璃后用可见实体楼板、侧墙、石框与内核投影，透明面不充当整面遮光墙。无需改 src。

### 首层禁入几何的范围

- B2–B5 西段从 x=24 到 46，北墙基准 y0+4.15，内饰面 y0+4.09，端墙 x=45.92。地坪沿用 x=19.8…46.05、y0−1.32…y0+4.17、顶 z=.14，合并门下原铺地，入口平顺接现有地面。保留后部与东段 L 形基座，禁止整楼实心底座、跨入口踢脚、栏杆或玻璃。上层底板从 z=3.85 起，吊顶下缘约 3.53。
- 内柱中心 x=29.8/35.4/41，柱身 x±.42、y0−.22…y0+.85，柱脚 x±.47、y0−.27…y0+.90。外柱沿 27.2+i×39.2/9，i=0…9，x±.22、y0−1.38…y0。保持两列独立。桌椅花盆收在柱边，保留原大件占地阻挡，中心通道 y0+1.6…y0+3.4 全长无凸件。首层门中心 x=27.2/33/38.8/43.6，前三门东侧 2.9 处各一窗。东段从 46 单独收口，不能按整跨回填西段。
- B5 北墙 y=−24.25，南墙基准 −37.75，走道背墙 −33.60。**classroom 实际在 B4**，入口 [25.5,−10.5,0]，返回 [23.2,−10.5,0]。B6 office 入口 [36,−54,0]，返回 [36,−51.6,0]。保留触发和朝向。B6 测试撞的是北墙 y=−54，南雨棚在 y=−70。

## 2　几何工具与母件

`blender/generators/arch_profiles.py` 新增以下接口。Vec2/Vec3 是浮点元组，Mat 是现有库中的 Material，截面单位米。每个 Part 保存本次生成的面和可倒角边。

```python
class ArchMesh:
    def __init__(self, name: str, materials: tuple[Mat, ...]): ...
    def solid(self, lo: Vec3, hi: Vec3, mat: Mat, *, bevel: float,
              segments: int = 1, edges: str = "exposed") -> Part: ...
    def sweep(self, path: list[Vec3], section: list[Vec2], up: Vec3,
              mat: Mat, *, closed=False, caps=True, tile=1.0) -> Part: ...
    def reveal(self, origin: Vec3, outward: Vec3, width: float, height: float,
               depth: float, mat: Mat, *, bevel=.012) -> Part: ...
    def finish(self, *, tri_limit: int) -> bpy.types.Mesh: ...
```

1. 仅对五楼新路径禁用裸 add_box、add_box_bounds、corridor_gallery，含旧屋顶及窗辅助函数。隐藏挡板用独立简化封闭棱柱。实体以 bmesh 分件创建，禁止整个装配统一焊接。solid 强制正倒角，选外露凸边，`bmesh.ops.bevel` 用 affect='EDGES'、profile=.5、clamp_overlap=True。石材/砖 12–25 mm，板与门架 20–35 mm，木门 4–8 mm，金属 1–3 mm。限短边 1/4，默认一段，近景门架和扶手最多两段。重复细件在截面直接切角。
2. sweep 用路径切向 T、横向 normalize(T×up)、重算正交上向，拒绝零段和共线 up。截面不重复首点，相邻环桥接，转角用角平分面斜接，闭框首尾相连且不封端，开口凹截面端盖三角化。reveal 原点为洞口底中，向内沿 −outward 形成四壁，墙在洞口处留空，禁止背后穿出砖面。连续窗带共用上下墙带和窗间墙，洞壁只建一次。
3. 倒角后重算法线，平面保持平直，倒角带平滑，保留型材折线锐边。用相邻大面面积加权的自定义 loop 法线稳定高光，导出前写入 Mesh，不能依赖未应用修改器。砖墙按主轴米制投影、统一起点及 4.2 m 平铺，石材 3.5 m。放样 UV 为路径累计长、截面累计周长各除 tile，接缝拆 loop，端盖平投，新增倒角补 UV。检查退化面、翻面、非有限 UV。
4. 仿照 prop_masters._MasterBM 和 asset_library._bind_mesh_materials，按材质对象去重并固定槽序，生成面即时赋 material_index，检查倒角继承。先向新 mesh.materials 逐个 append，再 bm.to_mesh(mesh)、update、free，禁止事后 clear 或重绑。逐槽比较写入前后面数，测试砖、铝、玻璃三材质未归零。calc_loop_triangles 后超限报母件名、实数及上限。

### teaching_modules.py 的装配表

`TeachingKit(mats).master(key, variant) -> Mesh` 缓存键为模块、毫米尺寸、材质组合和左右型。`kit.place(key, variant, bid, index, origin, yaw, col) -> Object` 调用 common.place_instance，命名 INST_ARCH_<模块>_<bid>_<index>。build_campus 每次构建只创建一个 kit，传入 buildings.build_teaching_building 的关键字参数，返回本楼全部对象。母网格不挂场景，不复制 data，不做负缩放。Y 母件朝 −Y，北向旋转 π，东向 +π/2，西向 −π/2。保留 export_apply=False、shared_accessors、GPU instances、WEBP 78、Draco 关闭。相同母件允许普通共享节点回退，核验每种高频件实际 mesh 索引和 EXT 数量。不要把五栋整体做成一批碰撞物。

| 母件（均以 ARCH_ 开头） | 施工规格 |
|---|---|
| WIN_STD_Y、WIN_TALL_Y、WIN_GABLE_X | 标准 2.45×1.85，B6 首层高 2.50，东山墙宽 2.10，西按原洞宽 2.20/2.80 分型。窗台高 .95。洞深 .28，外框、扇、玻璃分别退 .12/.19/.23。闭环阶梯铝型材、竖梃及上亮横档，玻璃厚 .008。下框两端排水口、折边泛水、外挑 .075 的斜窗台，底面距唇 .025 留 .012×.008 连续凹槽。 |
| CORRIDOR_BAY_UPPER、CORRIDOR_RAIL、CORRIDOR_PIER | 2–5F 每层九跨。南后墙在 y0，走廊外沿 y0−1.32，板顶 zf+.16。后墙每跨一窗，奇数跨附窄门，门窗组合缩窗至 2.10 并错位。外柱之间净跨约 3.916，栏高 1.10，八边扁圆扶手、下槽、每跨两立柱含底板夹座、中间 16 根切角竖杆。柱芯属 SHELL，母件只做石脚饰边。板鼻下放样滴槽，吊顶开凹口嵌灯。 |
| CORRIDOR_BAY_1F_OPEN、CORRIDOR_DOOR_1F、SOFFIT_SLAT | 西段按上述门位独立定位，门套斜接、凹芯门板、执手、门楣，端部玻璃门。26 条格栅 x=24.35+.84i，七灯 x=25.6+3.05i。东段另做封闭教室窗和外廊收边。 |
| PORTAL_LINER、BALCONY_NOSE、BALCONY_GLASS、BALCONY_GLASS_CLAMP、BALCONY_CAP | 门架 x=20.4…24，腿厚 1.05，顶梁厚 1.15，顶高屋面+2.50，金赭内衬厚 .14。2–5F 挑板 x=21.408…24、zf−.18…zf+.12，奇层 y0+1.2…cy+2.8，偶层 cy−2.8…y1−1.2（以 f=1 表示二层）。每板六片 12 mm 玻璃，片间 12 mm，每片四个不锈钢短轴夹头，连续压顶，首层保持洞开。 |
| PARAPET_COPING_SEG、AC_LOUVER_UNIT、DOWNSPOUT | 压顶分直段、角部及余长，双坡挑边和底槽。保留屋顶设备及北墙排水管，百叶用倾斜薄折板。 |
| B6_FLUTED_JAMB、B6_LOBBY_GLASS、B6_CURTAIN_GRID、B6_CANOPY_TRIM | 西南体块 [20.8,31.3]×[−71.8,−60.6]，高 16.5。裁掉重叠墙窗，石框竖向凹槽截面与实心门架相接。5.30 高大堂用透明玻璃，西七竖梃、南六竖梃，上部 5.98…15.88 三等分横档。西门头与南入口 x=70、底高 4.95、厚 .38 的雨棚分别倒角收边。 |

## 3　按展开次数验算

以下为**分配上限**。每行含其子件，跨内五金即使独立实例也归入该跨。按最终索引数/3 乘实际节点或 EXT accessor.count，不能按母件只算一次。

| 项目 | 算式 | 三角面 |
|---|---:|---:|
| 非走廊窗，含西侧及被遮挡候选的保守余量 | (4×(45北+10东+5西)+140南北+10东+4西)×300 | 118,200 |
| 上层走廊 | 4×4×9×850 | 122,400 |
| 四翼其余 | 4×(实体与补洞 4,000 + 首层 5,000 + 门架阳台 5,000 + 屋面管线等 3,000) | 68,000 |
| B6 其余 | 实体与补洞 6,000 + 大堂幕墙石框 11,000 + 雨棚屋面等 5,000 | 22,000 |
| 运行时新增烘焙复制上限 | 四翼各 2,000 + B6 4,000 | 12,000 |
| 合计 | 导出 330,600 + 复制 12,000 | **342,600** |

单窗 300 分为框扇 128、梃档玻璃 52、洞壁 32、窗台泛水排水 88。单跨 850 分为窗 300、门平均 70、栏杆 320、板鼻柱饰灯 160。栏杆 16 根六边杆仅保留侧壁 192 面，端头埋入上下槽，余 128 面给扶手、底槽、立柱和夹座。每板夹头 24×≤28 面。所有 COLLIDE 和 GROUND 的合计另受复制上限约束，优先把细收边拆到 INST。

不扣旧楼，室外 ≤459,343+330,600=789,943，八包 ≤846,736，另计本模块代理后 ≤858,736。原八包数不含原有运行时开销。发布须单列未替换的代理、头像、程序模型峰值，加总 ≤1,500,000。若要求全运行时也低于 900,000，保守剩余仅 41,264，需实测并扣除拆掉的旧楼，不能由 GLB 推断。

室外基线实长 16,719,740 B。复用 brick_warm、stone_light、portal_ochre、metal_dark、glass_blue、glass_rail 等，透明栏板与大堂用 glass_rail，新增图像 0 B。给新增唯一几何 110,000 个导出顶点×40 B（位置/法线/UV 加余量）+ 70,000 个唯一三角×12 B 索引 + 2 MiB 节点、实例变换、JSON、对齐及其他增量，共 7,337,152 B。合计 **24,056,892 B ≈22.94 MiB**。以实际 bufferView 去重字节和文件长度复核，超过 25,165,824 B 或增量 350k 停止合入，先查材质分裂、重复 accessor、重复贴图，再减不可见端盖和倒角段数，禁止取消实体洞口。32 MiB 为最终硬线。

## 4　独立 Cycles 审片

替换 build_campus.main 的占位打印。参数校验后若指定 teaching_facade，清场、读取同一配置和材质，用同一 kit 只建 B5/B6、局部中性地面，隐藏代理，更新视图层，渲染后立即 return。必须在常规建场、保存 blend、临时导出、写报告之前分支。未知模块、与 no-render 或 only-* 混用均报错。保持建筑全部可见，禁止为镜头删除遮挡建筑构件。

固定 36 mm 水平传感器，look_at 用 −Z/Y，clip .03…500，1280×720、100%、PNG RGB、AgX、曝光 0、48 samples、seed 21、OIDN 去噪（albedo+normal）、总反弹 6、透明 8。优先探测 OPTIX 并启用可用 GPU，初始化或渲染失败记录异常并切 CPU 重渲同帧。天空环境强度 .65，太阳强度 3、角直径 2°，场景指向太阳向量 (−.6,−.7,.65)，北窗镜头改 (−.6,.7,.45)。保持材质与导出一致。

文件均为 `screenshots/v2_s2m1_cycles_<后缀>.png`。参数为首轮锁定值，实拍后如有遮挡须记录修订并重拍。

| 后缀 | 位置 → 目标 | mm | 100% 放大判据 |
|---|---|---:|---|
| b5_rail | (44.6,−45.2,6.0) → (46.8,−38.8,6.4) | 27 | 2F 扶手、底板、夹座、3F 板鼻与灯清晰，杆件落槽，能看进后墙 |
| b5_sill | (45.6,−21.0,4.08) → (46.8,−24.25,4.99) | 48 | 从下方看见滴槽暗线、外挑、铝框台阶、玻璃后退，砖纹不过角拉伸 |
| b5_portal | (1,−42,6.2) → (22.5,−31.8,10.4) | 20 | 门架完整，四板错层，夹头贴玻璃，首层西口通透，门下无横杆 |
| b6_lobby | (1,−87,6.3) → (24,−66,9.6) | 23 | 石框凹槽有明暗，首层通高可读，幕墙转角横档齐平、门头有厚度 |

每轮逐张记录通过/缺陷、像素位置、对应母件、修改和复拍结果。任何直角积木边、悬空、穿插、摩尔纹、漏光、噪点糊掉五金或视角未覆盖均退回。修改母件后复拍四张交 hy xigh 审片，通过再合入。连续三次同问题失败记录根因和替代方案。

## 5　执行与回归顺序

在仓库根目录使用 PowerShell，每条原生命令退出码非零即停。以下为实现后执行的命令。

```powershell
$blender = 'D:\modify\Blender-5.3.0\blender.exe'
$before = Get-ChildItem assets/models -Recurse -Filter *.glb | Get-FileHash -Algorithm SHA256
& $blender -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --cycles-closeup teaching_facade
$after = Get-ChildItem assets/models -Recurse -Filter *.glb | Get-FileHash -Algorithm SHA256
if (Compare-Object $before $after -Property Path,Hash) { throw '审片改动了 GLB' }
# 四图验收后
& $blender -b --factory-startup --python-exit-code 1 -P blender/scripts/build_campus.py -- --no-render --only-exterior
python blender/scripts/verify_exports.py --json screenshots/v2_s2m1_exports.json
npm run typecheck
npm run build
npm run verify:dist
python tests/verify_v2.py
```

- [ ] 导出审计另加本模块逐类计数、槽位、真实共享、代理复制预算、纹理和 24 MiB 检查。检查八包、唯一 SPAWN_MAIN、七室哈希不变、无旧走廊贴片。保存 commit、工作树差异、资源 SHA-256、Blender 版本、硬件、渲染设备、浏览器版本与相机清单。
- [ ] A 在 verify_v2.py 正常室外阶段用 capture_screenshot/setCameraBlender 复用四组位置目标，另取 (23.2,−35.5,1.75) → (41,−35.5,1.75)。保存 v2_s2m1_web_<后缀>.png，最后一张用 b5_walk。断言相机设置成功、图片非空，检查常规/高画质阴影、玻璃排序、贴图和穿模。浏览器视场独立记录。截图后复位退出飞行再做通行测试。
- [ ] B5 调 testCollisionStep 从 [23.2,−35.5,.14] 至 [45.2,−35.5,.14] 双向及每 .5 m 分步，blocked=false、位移误差 ≤.02。向东延至 47、向北撞背墙、向南撞 x=29.8 柱均须 blocked。其余三翼平移 Y +25/+50/+75 重测。该 API 仅测水平位移并恢复位置，另以步行模式从西侧地面按键入廊、走完全程并返回，采样实际脚高与 grounded，平段 .14±.03、无持续离地、无卡顿或跳跃过坎。
- [ ] 保留 B6 原断言 `testCollisionStep([60,-48,0],[60,-60,0])`，blocked=true 且 actualDistance < requestedDistance−.02，同时检查停在北墙外。实走到 B4 classroom 与 B6 office 触发区，进入、落地、退出和返回再走均正常。
- [ ] 保留 tests/verify_v2.py 自建 HTTP 根路径和 /campus/、首屏仅室外包、七室切换及释放、故障重试、足球与打卡回归。正常路径控制台错误与未处理拒绝均为零，故障注入单列。任一缺证项标待验。
