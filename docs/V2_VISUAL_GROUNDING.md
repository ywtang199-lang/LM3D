# V2 High-Detail Modeling Upgrade — Visual Grounding & Slot Specification

> **Document Owner**: Reference-to-3D Visual Grounding & Modeling Specialist (`hy xigh`)  
> **Project**: 长沙市麓山梅溪湖实验中学 3D 校园漫游 (`D:\lsmxh`)  
> **Aligned Plan**: Synchronized with [V2_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V2_UPGRADE_PLAN.md) (8-bundle V2 split: `campus_exterior.glb` + 7 `interiors/<id>.glb` + runtime `student_avatar.glb`, `custom-models.json`, `cc0-assets.json`).  
> **Reference Corpus Inspected**: `references/aerial/` (4), `references/buildings/` (6), `references/environment/` (6), `references/supplementary/` (`supp_01.webp`, `supp_02–04.gif` extracted keyframes, `supp_05–17.png`), and `references/video_frames/` (6 contact sheets + full-res key frames); `raw/` untouched.

---

## 1. Coordinate, Pivot & Engine Contracts

1. **Blender World Space**: Right-handed Z-up in meters (`+X = East`, `+Y = North`, `+Z = Up`).
2. **glTF / Babylon Export**: `export_yup=True` maps Blender `(x, y, z)` to Babylon `(-x, z, -y)` via `blenderToBabylon()` ([coords.ts](file:///D:/lsmxh/src/world/coords.ts)). Keep `export_apply=False` on instanced leaves and share `Mesh` datablocks across `bpy.data.objects` (or `EXT_mesh_gpu_instancing` per [V2_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V2_UPGRADE_PLAN.md)).
3. **Pivot & Normalization Convention**: Every V2 CC0 master, beveled custom master, and static hero override normalizes to **`bottom-center (0, 0, 0)`** (`p = ((xmin+xmax)/2, (ymin+ymax)/2, zmin)`, uniformly scaled to `heightM`) so props seat flush on their local ground Z:
   - Main campus ground / plaza / courtyard / Deer Garden / Confucius disc: **`Z = 0.0 m`** (paved walkways `+0.048..0.064 m`, bike shed pads `+0.07 m`, cobblestone disc `+0.072–0.09 m`, 1F teaching open corridor `+0.14 m`).
   - West sports terrace (track, pitch, grandstand, flagpoles, basketball courts, NW garbage station): **`Z = +0.90 m`**.
   - `NW_COMPLEX` retaining terrace (canteen/gym exterior approach): **`Z = +1.10 m`**.
   - Walkable interiors (`data/interiors.json`): floor **`Z = 0.0 m`** (except `auditorium` stage deck **`Z = +0.92 m`**).
4. **Yaw Convention Disambiguation**:
   - Standard Blender / `custom-models.json` default `forward = "-Y"` (`0° = -Y South`, `+90° = +X East`, `180° = +Y North`, `-90° = -X West`).
   - Legacy `_add_sika_deer()` in [environment.py](file:///D:/lsmxh/blender/generators/environment.py) constructs geometry facing local `+X` (`rot_z = 0°` -> East `+X`). Both conventions are given explicitly in Section 5.
5. **Foliage Alpha-Mask Rule**: All botanical leaf/needle materials (`alpha = "leaf_mask"` in `cc0-assets.json`) MUST export glTF `alphaMode = "MASK"`, `doubleSided = True`, cutoff `0.42` (or source cutoff), and register cleanly under Babylon `PBRMATERIAL_ALPHATEST` + `twoSidedLighting = true`.

---

## 2. V2 Polycount & Asset Budget Alignment (per `V2_UPGRADE_PLAN.md`)

- **Total Expanded Triangle Hard Ceiling**: **`1,500,000 tris`** across all 8 bundles + `student_avatar` + runtime meshes; **Target**: **`1,280,000 tris`** (`exterior base+collision 320k`, `trees/shrubs 360k`, `bikes/lamps/benches/planters/props 160k`, `sculptures/rocks 100k`, `7 interiors 260k`, `avatar+runtime 80k`).
- **Bundle Size Targets**: `campus_exterior.glb <= 32 MiB`; each `interiors/<id>.glb <= 8 MiB`.
- **Master Decimation & Texture Ceilings**:
  - Decimate raw Poly Haven downloads in master cache (`maxTris` in `cc0-assets.json`): `tree <= 2,200`, `shrub <= 350`, `planter <= 800`, `bench <= 1,200`, `lamp <= 700`, `prop <= 600`, `interior <= 600` (`SchoolDesk_01` & `SchoolChair_01 <= 300` each!), `rock <= 500`.
  - Downscale Poly Haven textures to **`512×512`** (common props/furniture) or **`1024×1024`** (trees/hero close-ups) before GLB packing; reserve `2k` only if close-up inspection requires it.

---

## 3. Photo-Grounded Prop Audit & Poly Haven CC0 Mapping (Step 1)

### 3.1 Trees, Shrubs & Botanical Palette

**Real Photo Observations (`references/`)**:
- **Relative Height & Canopy Silhouette** (`teaching_wings_pond_day.jpg`, `teaching_wings_pond_dusk.jpg`, `supp_14.png`, `corridor_pergola_walkway.webp`):
  - Mature courtyard & Reflecting Pool **Changsha camphor (`香樟`) & osmanthus (`桂花`)** trees stand **`5.5–7.5 m`** tall (~1.3–1.8× the `4.1 m` 1F pergola height; canopies reaching Floor 2–2.5 of `19.25 m` 5F teaching buildings), with dense rounded dome crowns (`4.2–5.8 m` spread).
  - Young west greenbelt & Confucius Plaza trees (`teaching_facade_sunset.webp`, `supp_02.gif`, `v3_013128_03.jpg`) stand **`4.5–6.2 m`** tall with slender open trunks braced by **3-legged green-painted wooden tripod stakes** (`~1.6 m` high).
  - **Tree Pits & Spacing**: Square pale-granite tree pits (`1.65 × 1.65 × 0.16 m`) around Reflecting Pool / `B6` plaza (`teaching_wings_pond_day.jpg`); perimeter street spacing `~12–14 m`, west greenbelt `~8–12 m`, courtyards `~7–9 m`.
- **Zone-Specific Botanical Accents**:
  - **Deer Garden (`[90.0, -32.0]`, `supp_01.webp`, `supp_03.gif`)**: Tall green camphors (`5.5–7.5 m`), **3 crimson Japanese Red Maples (`红枫`, `2.8–3.5 m`)** flanking the pavilion, **compact plum-purple loropetalum mounds (`红花檵木`, `0.65–0.90 m`)**, emerald shrubs, and **conifer/cedar (`雪松`)** edge accents.
  - **Morning Pond (`[5.0, 45.5]`, `supp_04.gif`)**: Sculpted **garden pine (`pine_tree_01`)**, **3 slender coastal/palm-silhouette trees** in front of `麓行楼`, lush broadleaf shrubs, **ferns**, and **Canna lilies (`美人蕉`)** along the grassy bank.

| Campus Role | Poly Haven Asset | Target `heightM` / `W×D×H` (m) | Material / Tint Adjustment | Master Ceiling (`maxTris`) | Placement Scope |
|---|---|---|---|---|---|
| Mature Camphor / Plaza Canopy | `tree_small_02` | `heightM: 6.2` (`4.6×4.6×6.2`) | Natural broadleaf green shifted toward Changsha camphor `[0.22, 0.43, 0.18]` | `≤ 2,200` (target `1,200–1,800`) | Reflecting Pool stone pits, `B6` south plaza, courtyards |
| Large Boulevard Shade Tree | `jacaranda_tree` | `heightM: 7.6` (`5.8×5.8×7.6`) | **CRITICAL TINT**: Strip or hue-shift any purple/violet jacaranda blossoms to deep evergreen camphor green (`[0.18, 0.40, 0.16]`); warm brown bark | `≤ 2,200` (target `1,400–2,000`) | West greenbelt mature anchors, Deer Garden outer canopy, perimeter belt |
| Young Greenbelt / Waterside Broadleaf | `island_tree_01`, `02`, `03` | `heightM: 5.0` (`3.6×3.6×5.0`) | Deepen tropical yellow-green slightly (`[0.24, 0.45, 0.19]`); keep green wooden tripod stakes at `x=2.5..11.0`; curved silhouettes fit Morning Pond | `≤ 2,200` (target `1,000–1,600`) | West greenbelt (`0.8–1.1×`), courtyards, Morning Pond bank |
| Japanese Red Maple (`红枫`) | `tree_small_02` (tinted variant) | `heightM: 3.2` (`2.8×2.8×3.2`) | **Material override**: `mat_leaf_maple_v2` crimson-burgundy tint (`[0.58, 0.16, 0.14]`) | shares mesh (`0` extra) | 3 trees around Deer Garden pavilion (`[93.8, -28.6]`, `[86.1, -30.2]`, `[94.8, -25.6]`) |
| Perimeter Conifer / Cedar (`雪松`) | `fir_tree_01` | `heightM: 8.2` (`3.8×3.8×8.2`) | Deep evergreen cedar green (`[0.14, 0.30, 0.14]`) | `≤ 2,200` (target `1,200–1,800`) | Campus outer greenbelt, fence corners, Deer Garden SW edge |
| Garden Pine (`罗汉松`) | `pine_tree_01` | `heightM: 4.6` (`3.4×3.4×4.6`) | Natural pine needle green (`[0.17, 0.34, 0.15]`) | `≤ 2,200` (target `1,200–1,800`) | Morning Pond shore (`supp_04.gif`), Confucius Plaza lawn edge |
| Young Conifer Sapling | `fir_sapling_medium` | `heightM: 3.0` (`1.8×1.8×3.0`) | Fresh evergreen needle green | `≤ 2,200` (target `800–1,200`) | Deer Garden & greenbelt mid-story layering |
| Evergreen / Flowering Shrubs | `shrub_01`, `02`, `03`, `04` | `heightM: 0.85` (`1.1×1.1×0.85`) | Keep natural green on `03/04`; create **loropetalum plum variant** (`[0.30, 0.14, 0.22]`) on `shrub_01`/`02` for Deer Garden & beds | `≤ 350` each | Courtyard beds, Deer Garden borders, Morning Pond, Sign Wall base |
| Waterside & Shade Ferns | `fern_02` | `heightM: 0.55` (`0.85×0.85×0.55`) | Fresh chartreuse-green `[0.28, 0.50, 0.20]` | `≤ 350` | Morning Pond boulders, Deer Garden under-canopy |
| Office Money Tree (`发财树`) | `pachira_aquatica_01` | `heightM: 1.32` (`0.78×0.78×1.32`) | Braided trunk + glossy emerald palmate leaves; seat inside off-white ceramic pot (`v3_013128_07.jpg`) | `≤ 350` (or `≤ 800` as planter) | Reception Office NE corner `[603.4, 262.4, 0.0]` |

---

### 3.2 Street Lamps & Bollards

**Real Photo Findings (`teaching_facade_sunset.webp`, `v3_013128_01.jpg`, `v3_013128_03.jpg`, `corridor_pergola_walkway.webp`)**:
- Campus exterior lighting is **sleek modern dark-charcoal (`#24282C`) 2020s Chinese municipal style**:
  1. **Double-Arm Boulevard Lamp**: Tapered circular pole **`4.8–5.2 m`** tall (`Ø 0.17 m` base flange -> `Ø 0.10 m` top), `1.30 m` crossarm, twin flat rectangular LED heads (`0.36 × 0.22 × 0.08 m`) with warm emissive underside lens.
  2. **Single-Pole Modern Disc Pathway Lamp** (`teaching_facade_sunset.webp`, `v3_013128_03.jpg`): Slim dark pole **`3.4–3.8 m`** tall topped with a thin flat circular/square LED disc luminaire (`0.44 m` diameter).
  3. **Courtyard Mushroom Bollard** (`teaching_facade_sunset.webp`): **`0.72 m`** tall dark cylindrical stem (`Ø 0.14 m`) with flat mushroom cap (`Ø 0.24 m`) & warm under-cap LED ring.
- **Poly Haven Asset Audit (`street_lamp_01`, `street_lamp_02`)**:
  - Verified `street_lamp_01` is an ornate **Victorian cast-iron standing lantern** and `street_lamp_02` is a **Victorian wall-mounted bracket lantern**.
  - **Visual Grounding Rule**: Do **NOT** place Victorian `street_lamp_01`/`02` along the modern red-brick/glass boulevard or service roads (would severely clash with real photos). Upgrade the campus boulevard, pathway disc, and bollard lamps using **beveled modern Blender master meshes** (`lamp_boulevard_double`, `lamp_pathway_disc`, `lamp_bollard_modern`, `≤ 450 tris` each) at the exact positions in [environment.py](file:///D:/lsmxh/blender/generators/environment.py#L698-L716) (use `lamp_pathway_disc` for garden walkway poles `(1.0, -36/-10/18)` seen in `v3_013128_03.jpg`; reserve `street_lamp_01`/`02` disabled or strictly excluded in `cc0-assets.json` unless a classical garden corner is explicitly requested).

---

### 3.3 Courtyard Benches, Planters & Potted Plants

**Real Photo Findings**:
- **Park Benches (`corridor_pergola_walkway.webp`, `supp_03.gif`)**: `1.70 × 0.58 × 0.80 m` outdoor benches with **black powder-coated metal end frames/armrests** and **warm dark-stained timber/slat seat & backrest**.
- **Corridor Gallery Pots (`supp_16.png`)**: Small round terracotta/dark-slate pots (`Ø 0.34 m`, total height `0.55 m`) seated in pairs along `B2–B5` south open-air gallery railings (`1F–5F`, `z_deck`) and beside `1F` open corridor brick piers (`sx_p - 0.78`).
- **Entrance Step Pots (`v3_013128_01.jpg`)**: Rows of `Ø 0.55 m` terracotta ceramic pots (`0.92 m` total height with bushy camellia/osmanthus) flanking plaza ramps and building entrances.

| Campus Role | Poly Haven Asset | Target `heightM` / `W×D×H` (m) | Material / Tint Adjustment | Master Ceiling (`maxTris`) | Placement Scope |
|---|---|---|---|---|---|
| Courtyard & Garden Bench | `modular_street_seating` (straight module) | `heightM: 0.78` (`1.75×0.58×0.78`) | Dark charcoal metal legs (`#1E2226`), warm teak/walnut slats (`#6B442A`); add backrest slat assembly if straight module is backless | `≤ 1,200` (target `550–800`) | `x=23.4` courtyard (`4`), `x=9.6/1.8` plaza (`2`), `x=71.4/77.8` pergola (`4`), Deer Garden `[89.8, -32.8]` |
| Secondary Timber Bench | `painted_wooden_bench` | `heightM: 0.76` (`1.65×0.54×0.76`) | **Override worn red paint** to matte dark charcoal-brown or dark park green | `≤ 1,200` (target `550–800`) | Optional secondary variation along outer pergola / service lawn |
| Corridor Gallery Small Pot | `potted_plant_02`, `potted_plant_04` | `heightM: 0.55` (`0.36×0.36×0.55`) | Clean dark terracotta/slate pot tint; vibrant indoor/corridor leaf green | `≤ 800` (target `300–450`) | `B2–B5` `1F–5F` south outer gallery railings (`buildings.py`) & `1F` open corridor piers |
| Entrance / Step Planter | `potted_plant_01` | `heightM: 0.92` (`0.56×0.56×0.92`) | Warm terracotta ceramic pot (`v3_013128_01.jpg`) + lush green shrub foliage | `≤ 800` (target `450–650`) | Plaza step edges (`v3_013128_01.jpg`), `B6`/`B1` entrance flankers, flagpole platform corners |
| Plaza / Dorm Box Planter | `planter_box_01`, `02`, `03` | `heightM: 0.68` (`0.90×0.65×0.68`) | **Override rustic weathered wood** to clean architectural dark-slate concrete (`#4A4E52`) or dark cedar + green shrub top | `≤ 800` (target `400–600`) | `B1` dorm south lobby (`[51.15/60.85, 62.95, 0.0]`), `B6` south entrance, notice board flankers |

---

### 3.4 Classroom, Office, Art Studio & Utility Props

| Campus Role | Poly Haven Asset | Target `heightM` / `W×D×H` (m) | Photo-Grounded Adjustment (`references/`) | Master Ceiling (`maxTris`) | Placement Scope |
|---|---|---|---|---|---|
| Classroom Student Desk | `SchoolDesk_01` | `heightM: 0.74` (`0.68×0.46×0.74`) | **Override wood top -> slate-sky-blue laminate** (`[0.24, 0.46, 0.66]`, `roughness 0.45`); clean steel frame & book basket (`v4_013350_06.jpg`). Use oak-top variant for `B2–B5` `1F` corridor study desks (`supp_16.png`) | `≤ 300` | 20 desks (`5×4`) in `classroom` (`[560, 260, 0]`) + `1F` corridor study bays |
| Classroom Student Chair | `SchoolChair_01` | `heightM: 0.76` (`0.44×0.44×0.76`, seat `0.43`) | Brighten navy plastic shell to match `desk_blue` (`[0.24, 0.46, 0.66]`); reduce scuff grunge (`v4_013350_06.jpg`) | `≤ 300` | 20 chairs in `classroom` (`y_desk - 0.46`) + `1F` corridor study bays |
| Desk Textbook Stacks | `book_encyclopedia_set_01` | `heightM: 0.13` (`0.26×0.19×0.13`) | Scale to modern A4/16K textbook stack (`Z = 0.74 m` on desks); brighten covers slightly | `≤ 600` (target `200–300`) | On classroom desks (`[dx+0.18, ry+0.08, 0.74]`, varied yaw `±10°`) |
| Classroom Wall Clock | `wall_clock` | `heightM: 0.42` (`0.42×0.07×0.42`) | White dial, dark frame (`v4_013350_06.jpg` right of smartboard) | `≤ 600` (target `250–350`) | `[563.45, 265.34, 2.55]`, facing `-Y` |
| Art Studio Student Stool | `wooden_stool_01` | `heightM: 0.44` (`0.36×0.36×0.44`) | Light honey-pine tint (`[0.74, 0.56, 0.36]`) matching cabinet-easels (`v3_013128_12.jpg`) | `≤ 600` (target `250–350`) | 12 stools (`3×4`) behind easels in `art_studio` (`[520, 260, 0]`) |
| Reception Armchair | `modern_arm_chair_01` | `heightM: 0.88` (`0.98×0.84×0.88`) | **Override black cushions -> cream-ivory fabric** (`[0.90, 0.88, 0.83]`) & **oak -> reddish walnut** (`[0.36, 0.17, 0.11]`); add thin white lace headrest drape (`v3_013128_07.jpg`) | `≤ 600` | 3 armchairs in `office` (`[597.6/600.0/602.4, 262.65, 0.0]`, facing `-Y`) |
| Reception Side Tea Table | `chinese_tea_table` | `heightM: 0.62` (`0.60×0.60×0.62`) | Dark walnut lacquer (`[0.34, 0.16, 0.10]`, `roughness 0.32`) | `≤ 600` (target `350–500`) | 2 side tables in `office` (`[598.8/601.2, 262.65, 0.0]`) |
| Reception Coffee Table | `modern_coffee_table_01` | `heightM: 0.48` (`1.75×0.85×0.48`) | Dark walnut frame + smoked glass/stone top | `≤ 600` (target `350–450`) | `[600.0, 259.25, 0.0]` |
| Reception Porcelain Tea Set | `tea_set_01` | `heightM: 0.12` (`0.28×0.20×0.12`) | Override ornate floral glaze to clean white porcelain (`roughness 0.18`) | `≤ 600` (target `300–450`) | On both `chinese_tea_table` tops (`Z = 0.62 m`) |
| Campus CCTV Camera | `security_camera_01` | `heightM: 0.18` (`0.16×0.36×0.18`) | Clean white/silver weatherproof housing (`corridor_pergola_walkway.webp`, Back Gate booth) | `≤ 600` (target `250–350`) | Back Gate booth `[12.3, 90.45, 2.75]`, East pergola poles, Main Gate guard booth |
| Outdoor Split AC Unit | `exterior_aircon_unit` | `heightM: 0.60` (`0.82×0.36×0.60`) | Clean light-grey painted steel (`supp_14.png`, `supp_15.png`, `v3_013128_10.jpg`) | `≤ 600` (target `350–500`) | `B6` canopy (`2`), Main Gate guard booth roof (`1`), `B1` dorm balconies/north wall, `E_HALL` west wall |
| Campus Fire Hydrant | `fire_hydrant` | `heightM: 0.82` (`0.38×0.38×0.82`) | Chinese municipal crimson-red (`[0.78, 0.12, 0.10]`); keep indoor wall cabinets in `B2–B5` `1F` corridors | `≤ 600` (target `350–500`) | Service roads (`[104.3, -48.0, 0]`, `[104.3, 35.0, 0]`, `[28.0, 81.4, 0]`) |

---

### 3.5 Rocks & Natural Stonework

- **Morning Pond Shoreline & Waterfall (`[5.0, 45.5, 0.0]`, `supp_04.gif`)**: Real boulders are warm golden-ochre **Danxia / yellow-wax sandstone (`黄蜡石`)**. Map `boulder_01`, `rock_moss_set_01`, `rock_moss_set_02` (`≤ 500 tris` each) with **Danxia ochre-terracotta color grading** (`danxia_rock` `[0.76, 0.52, 0.28]`, normal strength `1.0`) for the 14 shoreline boulders (`0.42–0.70 m` high) and supporting rockery base (while reserving the 6 main waterfall peak boulders for hero slot `rockery`!).
- **Deer Garden Boulders (`[90.0, -32.0, 0.0]`, `supp_01.webp`)**: Map `rock_moss_set_01` & `rock_moss_set_02` with **cool silver-grey mossy granite** (`rock_grey` + green moss top blend) nested along the grassy berm slopes (`6` clusters, `0.45–0.95 m` high).
- **Inscribed Landmark Boulders**: Preserve `add_sculpted_rock(..., flatten_south_y=-52.86)` on **Motto Boulder** (`[1.5, -51.8, 0.0]`) and `flatten_north_y=80.36` on **Back Gate Boulder** (`[-6.2, 79.4, 0.0]`) so `DECOR_MOTTO_TEXT` and `DECOR_BACK_BOULDER_TEXT` remain flush and readable.

---

## 4. Custom Beveled Blender Master Mesh Blueprints (No Poly Haven Match)

### 4.1 `bicycle` (`data/custom-models.json` master fallback, `heightM: 1.08`, `maxTris: 1,800`)

- **Dimensions**: `W = 0.56 m` (handlebar), `L = 1.72 m` (wheelbase `1.06 m` + `0.66 m` tire OD), `H = 1.08 m` (handlebar grips).
- **Pivot**: `bottom-center (0, 0, 0)` at tire-ground contact plane (`Z = 0.0`).
- **Orientation (`forward = "-Y"`)**: Front wheel at `(0, -0.53, 0.33)`, rear wheel at `(0, +0.53, 0.33)`. Rotated `180°` around Z in bike sheds so front wheels roll North (`+Y`) into the wheel rack (`cy + hy*0.38`) at `Z = +0.07 m`.
- **Beveled Geometry (`900–1,400 tris`)**:
  - **2 Wheels (`Ø 0.66 m`)**: `24`-segment beveled torus tire (`r_minor = 0.026 m`), metallic alloy rim (`r = 0.285 m`), hub cylinder (`Ø 0.04 m`), and `8–10` radial spoke struts (`8 mm` thick) per wheel so wheel centers read transparently!
  - **Swept Tubular Diamond Frame (`Ø 0.032–0.038 m`, `6`-sided smooth)**: Head tube (`Z=0.68..0.86`), sloping top tube, down tube to bottom bracket (`Z=0.29`), seat tube (`17°` rake), twin chainstays & seatstays (`Ø 0.018 m`), twin front fork blades (`18°` rake).
  - **Handlebar, Saddle & Crankset**: Swept commuter/MTB handlebar (`0.56 m` span, `Z=1.00–1.08 m`) with dark rubber grips, beveled contoured saddle (`0.14 × 0.26 m` at `Z=0.92 m`), chainring + crank arms + pedals, kickstand (`Z=0.0..0.28 m` leaning `6°`).
- **Material Variants**: Share geometry across 5 frame color materials (`navy_accent`, `metal_dark`, `metal_white`, `rim_orange`, `brick_dark`) matching [environment.py](file:///D:/lsmxh/blender/generators/environment.py#L104).

### 4.2 `piano` (`data/custom-models.json` master fallback, `heightM: 1.32`, `maxTris: 12,000`)

- **Dimensions**: Upright Piano `W = 1.54 m`, `D = 0.62 m`, `H = 1.32 m` (132 cm concert upright); preserve existing `piano_bench` (`0.88 × 0.38 × 0.44 m` at `[304.8, 267.2, 0.92]`) and 3-tier choir risers (`st_y0 + 4.4`).
- **Pivot**: `bottom-center (0, 0, 0)` on stage deck (`Z = +0.92 m`), facing **`-Y` (South, toward auditorium seats)**.
- **Beveled Geometry (`2,200–3,800 tris`)**:
  - **Case (`piano_black`, `roughness 0.10, metallic 0.05`)**: Chamfered vertical upper case (`1.52 × 0.36 × 1.30 m`), recessed beveled upper & lower decorative front molding panels, curved/scrolled side cheek consoles (`y = -0.31..-0.18, Z = 0.66..0.82 m`), toe blocks with `4` brass casters (`Z = 0.0..0.04 m`).
  - **Keyboard & Fallboard**: Projecting keybed (`1.50 × 0.28 × 0.07 m`, `Z = 0.69–0.76 m`), hinged open fallboard exposing `1.24 m` keyboard span: white ivory-tone key bed with subtle grooved divisions (`52` white keys) + **`36` distinct raised beveled ebony black keys** grouped in `2+3` octave pattern!
  - **Music Desk, Hinges & Pedals**: Sloped beveled music shelf (`0.72 × 0.05 × 0.26 m`, `Z = 1.00 m`) with open sheet-music pages, tiny brass fallboard/top hinges (`int_brass`), and **3 beveled brass foot pedals** (`[−0.08, 0.0, +0.08]`, `Z = 0.06 m`) inside recessed lyre bay.

---

## 5. Exact Slot Alignment Table (Hero Overrides & Custom Masters)

> **Synchronized with [V2_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V2_UPGRADE_PLAN.md) (`data/custom-models.json` Contract)**.  
> **Yaw Convention**: `Yaw (-Y Front)` uses standard asset front = `-Y` (`0° = South -Y`, `+90° = East +X`, `180° = North +Y`, `-90° = West -X`). `Yaw (+X Front)` matches legacy `_add_sika_deer` local `+X` forward.

| Slot ID | Bundle Scope | Blender World `(X, Y, Z)` | World Facing | Yaw (`-Y` Front) | Yaw (`+X` Front) | Target `heightM` / `W×D×H` (m) | Pivot & Anchor Notes | Tag / Collision / Fallback | `maxTris` | Visual Ref |
|---|---|---|---|---|---|---|---|---|---|---|
| `confucius` | `exterior` | `[6.80, 6.85, 1.75]` | West (`-X`) | `-90.0°` | `180.0°` | `heightM: 2.65` (`~1.25×1.05×2.65`) | `bottom-center` at pedestal top (`confuciusPlaza.center + (0, 0.35, 1.75)`). **Preserve** crimson pedestal, `孔子` plaques, and marble scroll at `[5.25, 5.65, 0.08]` (`rot_z=0.35 rad`) | `DECOR` / `existing` / `legacy` | `30,000` (target `4k–8k`) | `v3_013128_03.jpg`, `p19_confucius_plaza.png` |
| `deer` (1: grazing) | `exterior` | `[87.80, -36.00, 0.00]` | ENE (`+X, +Y`) | `+102.6°` | `+12.6°` (`0.22 rad`) | `heightM: 1.25` (site scale `1.02`) | `bottom-center` (hooves flush `Z=0.0`). Legacy grazing pose | `INST` / `none` / `legacy` | `6,000` | `supp_03.gif` (left doe) |
| `deer` (2: buck) | `exterior` | `[89.80, -35.40, 0.00]` | NE (`+X, +Y`) | `+127.2°` | `+37.2°` (`0.65 rad`) | `heightM: 1.25` (site scale `1.08` -> `~1.35 m` w/ antlers) | `bottom-center` (hooves flush `Z=0.0`). Standing antlered buck | `INST` / `none` / `legacy` | shares master | `supp_01.webp`, `supp_03.gif` |
| `deer` (3: lying) | `exterior` | `[91.70, -36.90, 0.00]` | ESE (`+X, -Y`) | `+60.2°` | `-29.8°` (`-0.52 rad`) | `heightM: 1.25` (site scale `0.98`) | `bottom-center` (`Z=0.0`). Note: single custom GLB override does not auto-generate lying pose unless legacy fallback or pose-variant is kept | `INST` / `none` / `legacy` | shares master | `supp_03.gif` (right lying) |
| `deer` (4: young) | `exterior` | `[93.50, -35.00, 0.00]` | NW (`-X, +Y`) | `-133.6°` | `+136.4°` (`2.38 rad`) | `heightM: 1.25` (site scale `0.82` -> `~1.03 m`) | `bottom-center` (`Z=0.0`). Standing young doe/fawn | `INST` / `none` / `legacy` | shares master | `supp_03.gif` (far right) |
| `lion` (1: red/west) | `gym` | `[420.60, 269.20, 0.00]` | South (`-Y`) | `0.0°` | `-90.0°` | `heightM: 2.25` (`~1.02×1.08×2.25`) | `bottom-center` on gym floor `Z=0.0` (`ox - 4.4, oy + 9.2, oz`) | `INST` / `none` / `legacy` | `10,000` (target `3k–5k`) | `p17_gym.png`, `interiors.py` |
| `lion` (2: blue/east) | `gym` | `[429.40, 269.20, 0.00]` | South (`-Y`) | `0.0°` | `-90.0°` | `heightM: 2.25` (`~1.02×1.08×2.25`) | `bottom-center` on gym floor `Z=0.0` (`ox + 4.4, oy + 9.2, oz`) | `INST` / `none` / `legacy` | shares master | `p17_gym.png`, `interiors.py` |
| `rockery` | `exterior` | `[6.80, 50.30, 0.00]` | SSW (`-Y, -X`) | `-25.0°` | `-115.0°` | `heightM: 3.64` (`~5.20×3.80×3.64`) | `bottom-center` (`mcx+1.8, mcy+4.8, 0`). Replaces 6 main waterfall peak rocks; **preserve** 14 shoreline boulders, koi, Canna lilies & 3-tier waterfall cascade ribbons | `DECOR` / `none` / `legacy` | `20,000` (target `4k–6k`) | `supp_04.gif` |
| `bicycle` (inner 19×) | `exterior` | `X=40.95..64.05` (step `1.05`, skip `(k*7)%5==2`), `Y=-85.40`, `Z=0.07` | North (`+Y`) | `180.0°` | `+90.0°` | `heightM: 1.08` (`0.56×1.72×1.08`) | `bottom-center` on inner shed pad `Z=0.07 m`, slight lean tilt `±0.08 rad`, clear of steel shed columns & rack | `INST` / `none` / `master` | `1,800` (target `950–1,400`) | `campus-layout.json`, `fix_bike_sheds_inner.png` |
| `bicycle` (outer 15×) | `exterior` | `X=41.55..60.45` (step `1.05`, skip `(k*7)%5==2`), `Y=-92.10`, `Z=0.07` | North (`+Y`) | `180.0°` | `+90.0°` | `heightM: 1.08` (`0.56×1.72×1.08`) | `bottom-center` on outer shed pad `Z=0.07 m` | `INST` / `none` / `master` | shares master | `campus-layout.json`, `environment.py` |
| `piano` | `auditorium` | `[304.80, 268.00, 0.92]` | South (`-Y`) | `0.0°` | `-90.0°` | `heightM: 1.32` (`1.54×0.62×1.32`) | `bottom-center` on stage deck `Z=0.92` (`ox-5.2, st_y0+2.2, st_z`). **Preserve** piano bench at `[304.8, 267.2, 0.92]` & choir risers | `DECOR` / `none` / `master` | `12,000` (target `2.5k–4k`) | `p17_auditorium.png`, `interiors.py` |
| `student_avatar` | `runtime` | Player feet (`SPAWN_MAIN` `[13.5, -83.0, 0.0]`) | Babylon `+Z` (`-Y` Blender) | `0.0°` | `-90.0°` | `heightM: 1.72` (`0.54×0.38×1.72`) | `bottom-center` at feet `Y=0.0` (matches `PLAYER_HALF_HEIGHT=0.86`). **Never import into Blender**; load runtime GLB (`custom_models/student_avatar.glb`) or TS procedural fallback | `AVATAR` / `none` / `procedural` | `35,000` (target `4k–8k`) | `field_turf_twilight.webp`, `v2_011926_18.jpg`, `v3_013128_25.jpg`, `avatar.ts` |

### 5.1 Hero Visual Styling Briefs (`confucius`, `deer`, `lion`, `student_avatar`)

- **`confucius`**: Patinated dark antique bronze (`[0.18, 0.14, 0.10]`, `metallic 0.72, roughness 0.36`); dignified scholar face, flowing beard, traditional scholar topknot/cap, hands clasped respectfully in bow (`作揖`) at mid-chest, wide vertical-folded sleeves draping past knees, seated flush on octagonal bronze plinth at `Z = 1.75 m` above the crimson pedestal (`v3_013128_03.jpg`).
- **`deer`**: Vivid warm orange-terracotta park resin (`deer_orange` `[0.82, 0.42, 0.16]`, satin `roughness 0.38`) with **crisp white inner belly, chest bib, underside of tail, and white sika flank spots** (`supp_01.webp`, `supp_03.gif`), dark snout & hooves at `Z = 0.0`.
- **`lion`**: Sculpted southern lion-dance (`南狮`) festival mascot stands in crimson-red (`int_velvet_red`) & royal-blue (`bleacher_blue`) with gold-embroidered cape pleats (`blossom_gold`), white fur facial ruff, upright round ears, forehead mirror/horn pom-pom, and reflective eyes (`p17_gym.png`).
- **`student_avatar`**: Authentic Lushan Meixihu HS uniform (`field_turf_twilight.webp`, `v2_011926_18.jpg`, `v3_013128_25.jpg`): white upper shoulders/yoke (`#F0F2F6`), royal-blue chest/sleeve panels (`#1B61BC`), deep navy lower jacket & collar (`#1C2945`), left-chest school crest, navy trousers with twin crisp white side stripes, white-and-navy sneakers, and dark slate backpack with amber accent. Runtime GLB must expose case-insensitive `idle`/`walk`/`run`/`jump`/`sit` animations (root motion disabled) or matching articulated hierarchy (`avatar.ts`).

---

## 6. Cycles Close-Up Self-Review Checklist (Post-Step-2 Verification)

Inspect Cycles close-up renders (via `--cycles-closeup <module>` per [V2_UPGRADE_PLAN.md](file:///D:/lsmxh/docs/V2_UPGRADE_PLAN.md)) and verify Babylon runtime renders against every gate below:

- [ ] **Botanical Species & Color Fidelity**: Zero purple jacaranda blossoms on campus camphors; evergreen broadleaf canopies read dense Changsha camphor green (`#386E2E`–`#578033`); Deer Garden preserves **3 crimson red maples (`红枫`)** and **plum loropetalum (`红花檵木`)** mounds; Morning Pond preserves golden-ochre Danxia stones + ferns/pine/Canna lilies.
- [ ] **Alpha-Cutout Cleanliness**: `alphaMode = "MASK"` (`alphaCutOff = 0.42`, `doubleSided = true`) cleanly cuts leaf edges with zero solid opaque cards, zero bright alpha fringes, and double-sided shading in both Cycles and Babylon.
- [ ] **Ground Flush Contact**: Zero floating trunks, planters, benches, bicycles (`Z = 0.07 m` pad), or deer hooves (`Z = 0.0 m`); west sports terrace props (`Z = +0.90 m`) and `NW_COMPLEX` terrace props (`Z = +1.10 m`) sit firmly on raised ground.
- [ ] **Modern Street Lamp Cohesion**: Boulevard, pathway disc, and bollard lamps match modern dark-charcoal (`#24282C`) 2020s Chinese campus fixtures (zero mismatched Victorian scrollwork).
- [ ] **Bike Sheds Close-Up**: Tires show hollow spoke/rim clearance (no solid discs), beveled diamond tubes/handlebars clear adjacent `1.05 m` bikes cleanly, and bikes align inside shed roof columns without clipping.
- [ ] **Confucius & Stone Scroll**: Statue rests flush on `Z = 1.75 m` crimson pedestal facing `-X` with readable robe folds, clasped hands, beard, and unobstructed `孔子` plaques; white marble scroll (`[5.25, 5.65, 0.08]`) sits clean on cobblestone disc.
- [ ] **Deer Garden Herd**: All 4 deer sit inside central meadow lawn clear of curved stone path, stepping stones, bench, and lantern; orange-and-white spot contrast pops clearly under canopy shade.
- [ ] **Auditorium Piano & Gym Lions**: Upright piano (`[304.8, 268.0, 0.92]`) shows chamfered piano-black case, `2+3` black/white key clusters, open score, 3 brass pedals, and flush bench; gym lions (`[420.6/429.4, 269.2, 0.0]`) face `-Y` court cleanly.
- [ ] **Classroom, Office & Art Studio**: Classroom desks display slate-sky-blue tops (`[0.24, 0.46, 0.66]`) with book stacks + blue chairs + readable wall clock; reception office shows cream-ivory armchairs with dark walnut arms, side tea tables with white porcelain tea sets, and `pachira_aquatica_01` money tree; art studio stools sit neatly behind wooden easels.
- [ ] **Bundle & Triangle Audit**: `verify_exports.py` confirms all 8 GLBs parse cleanly with zero cross-bundle leaks, shared mesh instancing / `EXT_mesh_gpu_instancing` active, expanded scene triangles `≤ 1,500,000` (target `≤ 1,280,000`), `campus_exterior.glb ≤ 32 MiB`, and each `interiors/<id>.glb ≤ 8 MiB`.
