# V2 Stage 2 — Module ①: 教学楼标准立面与走廊母件 Architectural Grounding Specification

> **Role**: Reference-to-3D Architectural Visual Specialist (`hy xigh`)  
> **Scope**: Module ① — Standard Teaching Wing Facades, Open-Air Corridors, West Giant U-Portals & `B6 麓山楼` Landmark Glass Cube across **`B2 麓行楼`**, **`B3 麓问楼`**, **`B4 麓学楼`**, **`B5 麓辩楼`**, and **`B6 麓山楼`** ([buildings.json](file:///D:/lsmxh/data/buildings.json), [buildings.py](file:///D:/lsmxh/blender/generators/buildings.py)).  
> **Target Standard**: Zero un-beveled `add_box` stacking (`去积木感`). Every architectural element MUST use real beveled chamfers, extruded profiles, recessed reveals, drip edges (`滴水线`), hardware fittings (`五金/夹具`), and solid wall/slab thickness, verified under Blender Cycles close-up renders (`--cycles-closeup`).  
> **Primary Reference Photos Inspected**:  
> - `references/supplementary/supp_14.png` (`B6` SW glass cube, vertical fluted stone cheek, 5.3 m lobby, high canopy, AC units, west U-portal)  
> - `references/supplementary/supp_15.png` (`B6` south entrance & facade overview)  
> - `references/supplementary/supp_16.png` (2F–5F south open-air gallery corridor, piers, open black metal picket railing, potted plants, oak study desks, classroom back wall)  
> - `references/supplementary/supp_17.png` (1F walkable open-air corridor, terrazzo floor, dark louver ceiling + linear LEDs, wooden doors, hydrant, right brick piers & plinths)  
> - `references/buildings/teaching_facade_sunset.webp` (north facade recessed windows, mullions, transoms, brick pilasters, downspouts, gable slits)  
> - `references/buildings/teaching_wings_pond_day.jpg` & `teaching_wings_pond_dusk.jpg` (west U-portal rhythm, white louver rafters, staggered balconies, `B6` reflections)  
> - `references/buildings/corridor_pergola_walkway.webp` (east ground-level masonry & facade massing)  
> - `references/aerial/aerial_real_oblique.jpg` (rooftop gardens, mechanical enclosures, parapet proportions)  
> - `references/supplementary/supp_04.gif` (`B2 麓行楼` west portal golden-ochre ceramic panels & plaque)  
> - `references/video_frames/v3_013128/v3_013128_03.jpg` (`B3/B4` staggered U-portal glass balconies), `v3_013128_08.jpg` (facing south corridor railing + casement window hardware), `v3_013128_10.jpg` (brick pier chamfer + golden-ochre mosaic tile grid + metal railing)  
> - `references/buildings/main_gate_day.jpg` & `main_gate_dusk.jpg` (`B6` curtain wall spandrels, operable awning windows, lobby transparency, canopy downlights)

---

## 0. Cross-Cutting Engineering & Scene Graph Rules (Read Before Building)

1. **World Coordinates & Footprint Lock** ([buildings.json](file:///D:/lsmxh/data/buildings.json) & [interiors.json](file:///D:/lsmxh/data/interiors.json)):
   - Preserve exact world centers, sizes, floor counts, and story heights:
     - `B2–B5` (`麓行楼`, `麓问楼`, `麓学楼`, `麓辩楼`): `46.0 × 13.5 m`, `floors = 5`, `floorHeight = 3.85 m` (`total_h = 19.25 m`), `windowBaysX = 9` (`usable_x0 = x0 + 3.2`, `usable_x1 = x1 - 3.6`, `bay_span = 4.356 m`).
     - `B6_SOUTH_MAIN` (`麓山楼`): `72.0 × 16.0 m`, `floors = 5`, `gfh = 5.30 m`, `fh = 3.65 m` (`total_h = 19.90 m`), `windowBaysX = 14` (`bay_span = 4.657 m`), `glassCubeWest = 10.5 × 11.2 × 16.5 m` (`protrudeX = 3.2`, `offsetY = -1.8`).
   - Preserve unobstructed `1F` west walk-in entry into `B2–B5` (`x0 - 3.6 .. hall_end_x`, `y0 .. y_cor_n`) — in particular **`B4 麓学楼`** (`classroom.exteriorDoor = [25.5, -10.5, 0.0]`) and **`B6 麓山楼`** north foyer (`office.exteriorDoor = [36.0, -54.0, 0.0]`).

2. **Shadow-Receiving & Collision-Proxy Rule (`loadCampus.ts` Contract)**:
   - Inspection of [loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts#L579-L633) shows three critical tag behaviors:
     - `COLLIDE_*` (non-proxy): `receiveShadows = true`, `alwaysCasters`, **AND** every triangle is baked into a world `COLLISION_PROXY_*` mesh for `moveWithCollisions`.
     - `INST_*`: `receiveShadows = true`, `highOnlyCasters`, **zero collision proxy overhead**, supports `EXT_mesh_gpu_instancing`.
     - `DECOR_*`: `receiveShadows = false` (except canopy/pergola names). **Never put facade trim, window frames, or stone panels under `DECOR_*`** or they will fail to receive architectural shadows!
   - **Recommended Architecture Split**:
     - Keep `COLLIDE_B2_TEACHING` .. `COLLIDE_B6_SOUTH_MAIN` as clean, 1-segment chamfered **structural masonry shells** (main walls, piers, slabs, U-portal frames, roof parapets, steps — ~`4k–10k` tris per building) plus `COLLIDE_PROXY_*` invisible thin guard shells along `2F–5F` open corridor railings (`1.05 m` high).
     - Build repeated modular sub-assemblies (standard recessed window units, `2F–5F` gallery back-wall bays, `2F–5F` open metal railing bays, `1F` ceiling louver bays, molded classroom doors, corridor oak study desks/chairs, potted plants, balcony glass balustrade bays, rooftop louver screens) **ONCE** as clean beveled bmesh masters and place them as **shared-mesh `INST_*` instances** grouped per building/zone!

3. **V2 Triangle & Size Headroom** (Verified Baseline via `verify_exports.py`):
   - Baseline V2 total: `516,136 / 1,500,000` expanded tris (`campus_exterior.glb = 15.95 MiB / 32 MiB`, `459,343` expanded tris).
   - **Module ① Budget Target**: Keep expanded tris across all 5 teaching buildings `≤ 300,000` tris (`+~230k` expanded tris over legacy, keeping full campus around `~750k`, far below `1,280k` target) and unique added tris `≤ 25,000` via shared `INST_*` masters. Keep added texture overhead `< 0.5 MiB` (mostly reusing existing PBR materials + 1–2 tile/sign normal/albedo maps).

---

## 1. Element 1 — Standard Recessed Classroom Window (North / South / Gable)

**Photo Evidence**: `teaching_facade_sunset.webp` (`sunset_windows.png`), `v3_013128_08.jpg`, `supp_14.png`, `teaching_wings_pond_day.jpg`.

### 1.1 Exact Masonry Reveal & Wall Geometry
- **Deficiency in Legacy `buildings.py`**: `_add_recessed_window_y` placed `y_glass` at `y_wall + side * 0.03` and frames at `side * 0.01..0.13` — projecting **outward** from an uncut wall box with zero recessed shadow pocket.
- **Required V2 Construction (True `220 mm` Masonry Reveal)**:
  - Pier & spandrel wall structure (or recessed bay alcove): outer brick wythe face sits at `y_wall`, while the recessed window reveal returns inward by **`220 mm` (`0.22 m`)** to the inner backing wall (`y_wall - side * 0.22`).
  - **Brick Jamb & Head Reveal Chamfers**: `10 mm` (`0.01 m`, 1-segment) bevel along the left/right brick opening jambs and lintel soffit so sunlight catches a soft masonry edge instead of a razor-sharp 90° box edge.
  - **Dimensions (`buildings.json` calibrated)**:
    - Standard `2F–5F` Bay Window (`B2–B5`, `B6` North & South): `win_w = 2.45 m`, `win_h = 1.85 m`, `sill_z = zf + 0.95 m`. (`B6` 1F tall `5.30 m` floor: `win_h = 2.50 m`, `sill_z = zf + 0.95 m`).
    - East Gable Stair Windows: Twin openings `win_w = 2.10 m`, `win_h = 1.85 m` (`2.50 m` on `B6` 1F) + **paired horizontal stairwell slit louvers** (`1.40 m × 0.36 m` with `4` angled `45°` aluminum louver blades `15 mm` thick + beveled `45 mm` dark frame, as clearly seen on the right end of `teaching_facade_sunset.webp`!).
    - **Skip B6 South `i=0` Overlap**: On `B6`, skip south masonry window at `i=0` (`xc ≈ 29.53 m`) where `glassCubeWest` attaches (`x = 20.8..31.3 m`).

### 1.2 Profiled Dark Charcoal Aluminum Frame & Stepped Sash Hierarchy (`mat_metal_dark`)
- **Outer Perimeter Frame (`框料`)**:
  - Setback from outer brick face: outer face at `135 mm` (`0.135 m`) recessed behind `y_wall`; frame depth `75 mm` (`0.135` to `0.210 m` inward); face width `55 mm` (`0.055 m`), `4 mm` outer bevel.
- **Primary Mullion & Transom Grid (`中梃与横梁`, matches `teaching_facade_sunset.webp`)**:
  - **Primary Center Vertical Mullion**: `64 mm` wide × `80 mm` deep (protrudes `8 mm` proud of outer frame face for clean shadow catch), centered at `xc`.
  - **Primary Horizontal Transom Bar**: At `z_sill + 0.68 * win_h` (`~1.26 m` above sill on `1.85 m` window, leaving `~0.59 m` upper transom lite), `60 mm` high × `78 mm` deep (`8 mm` proud nose, `4 mm` chamfer).
- **Inner Stepped Casement/Awning Sashes (`扇料`, matches `sunset_windows.png` 4-pane split & `v3_013128_08.jpg`)**:
  - Each left & right lower bay (`~1.14 m` wide) is subdivided by a **`38 mm` wide × `48 mm` deep secondary vertical sash stile** (splitting the window cleanly into **4 vertical glazed columns** across the lower tier, while the upper transom keeps **2 wide panes** split by the center mullion, matching `teaching_facade_sunset.webp`!).
  - Inner sash profile sits stepped **`18 mm` recessed** behind the outer frame face (`153 mm` to `201 mm` behind `y_wall`), creating a genuine 2-step window reveal (`brick -> outer frame -> inner sash -> glass`).
  - **Interior Window Safety Rails (`防护横杆`, visible in `v3_013128_08.jpg` & `teaching_facade_sunset.webp`)**: 3 slim horizontal cylindrical/square dark-metal safety bars (`16 × 16 mm`, spaced at `z_sill + 0.28 m, 0.54 m, 0.80 m`) positioned `35 mm` behind the inner sash in the lower opening.

### 1.3 Sloped Stone Windowsill (`窗台板`) & Underside Drip Groove (`滴水线`)
- **Material**: `mat_stone_light` (pale grey granite).
- **Envelope**: Width `win_w + 0.16 m` (`80 mm` side stone horns embedded beyond jambs); projects **`60 mm` (`0.060 m`) proud** of outer brick face (`y_wall + side * 0.060`) and extends back `210 mm` under the aluminum sill.
- **Extruded Cross-Section Profile (along X)**:
  - Top wash slopes outward **`8°`** (`14 mm` vertical drop from `z_sill + 0.015 m` at frame line to `z_sill + 0.001 m` at front nose).
  - Front fascia nose thickness: **`78 mm`**, with **`6 mm` chamfered top & bottom front edges**.
  - **Underside Drip Groove (`滴水线`)**: Recessed rectangular/V channel **`14 mm` wide × `12 mm` deep**, located **`22 mm` inward from the outer nose** (`y_wall + side * 0.038` to `side * 0.024`) along the underside of the sill (`z_sill - 0.077` to `-0.065 m`).

### 1.4 Dark Brick Soldier-Course Lintel Reveal & Facade Details
- **Lintel Band (`过梁`)**: Height **`210 mm`** (`z_sill + win_h` to `z_sill + win_h + 0.210 m`), width `win_w + 0.14 m`, `mat_brick_dark`, recessed **`18 mm` shadow reveal joint** along top & side borders + `8 mm` chamfer on the underside lintel soffit (`z_sill + win_h`).
- **Glass Plane Setback & Reflectivity**: Placed **`190 mm` (`0.190 m`)** behind outer brick face (clean `10 mm` thick box/plane `190..200 mm` inward, zero z-fighting with brick backing), `mat_glass_blue` (`roughness 0.05–0.07`, `metallic 0.52`, `environmentIntensity 1.25`).
- **North Brick Pilasters & Rainwater Downpipes (`teaching_facade_sunset.webp`)**:
  - Brick pilasters (`0.34 m` wide × `0.18 m` proud) get `10 mm` edge chamfers + **sloped stone cap flashing** at parapet top.
  - Replace bare floating cylinders with **`Ø 85 mm` dark/brick-toned vertical downpipes** seated `40 mm` off the wall beside pilasters, tied back by **`4` U-shaped dark-metal pipe wall-clamps** per floor (`25 mm` band width) + bottom curved discharge shoe (`150 mm` above plinth).
  - Replace blocky wall-mounted AC boxes on North ends (`buildings.py` L284–285) with **shared beveled AC condenser instances** mounted on **twin L-shaped steel wall brackets**.

---

## 2. Element 2 — 2F–5F Open-Air South Corridor Gallery Bay (`supp_16.png`, `v3_013128_08.jpg`)

**Deficiency in Legacy `buildings.py`**: Pasted a 2D quad `corridor_gallery.png` at `y0 - 0.04` onto a flat brick wall.  
**Required V2 Construction**: True 3D open-air shadowed corridor gallery across `2F–5F` on `B2`, `B3`, `B4`, `B5`.

### 2.1 True 3D Gallery Envelope & Depth (`2.17 m` Clear Corridor Walkable Depth)
- **Outer Slab Edge**: `gal_y0 = y0 - 1.32 m` (identical outer footprint so courtyard walkways remain unchanged).
- **Recessed Classroom Back Wall (`y_cor_back`)**: Recess the `2F–5F` South classroom masonry back wall inward to **`y_cor_back = y0 + 0.85 m`** (aligning cleanly with the inner faces of the `1F` brick piers!).
  - Total 3D clear gallery depth = **`2.17 m`** (`y0 - 1.32` to `y0 + 0.85`), matching the real corridor depth in `supp_16.png` that comfortably holds oak study desks (`0.50 m`), chairs (`0.42 m`), walking aisle (`~0.95 m`), and railing pots (`0.26 m`).
- **Deck Slab & Recessed Ceiling Soffit**:
  - Concrete gallery slab (`zf - 0.16` to `zf + 0.14 m`, `300 mm` thick), `mat_stone_light` (top deck `int_tile_floor` or `stone_light` pale concrete; outer fascia & soffit `stone_light`).
  - **Outer Fascia Profile**: `10 mm` top & bottom chamfered edge; **underside drip groove (`滴水线`)** `16 mm` wide × `12 mm` deep recessed at `y = gal_y0 + 0.028 m` along the full bay width!
  - **Flush Ceiling LED Fixtures (`supp_16.png`)**: Centered in each bay soffit at `y_mid = 0.5 * (gal_y0 + y_cor_back)` (`z = zf + fh - 0.18 m`), **beveled white bezel trim** (`1.48 × 0.24 × 0.025 m`, `4 mm` chamfer) + recessed `mat_int_led_panel` (`1.38 × 0.18 m`).

### 2.2 Real 3D Classroom Back Wall Bay (`INST_CORRIDOR_BAY_2F5F` Shared Module)
Each `4.356 m` bay (`bay_span - 0.44 = 3.916 m` clear between piers) contains:
- **Wall Finish**: Matte cream-white plaster (`mat_int_wall_white`) above `1.20 m`; **chamfered pale-stone wainscot dado (`z_deck .. z_deck + 1.20 m`, `15 mm` proud with `8 mm` beveled cap molding)**; `100 mm` dark granite baseboard (`mat_concrete_dark`).
- **Twin Sliding/Casement Classroom Windows (`supp_16.png`, `v3_013128_08.jpg`)**:
  - Placed at `z_deck + 1.05 .. 2.40 m`, width `2.20 m` (offset toward one side of the bay so the door fits cleanly beside it), recessed `80 mm` into back wall.
  - Profiled `50 × 65 mm` dark charcoal frame (`4 mm` bevel), center vertical mullion, 2 intermediate sliding sash stiles, upper transom bar at `z_deck + 1.98 m`, `40 mm` projecting interior stone sill (`6 mm` bevel), `mat_glass_blue`.
- **Wooden Classroom Door with Transom & Dark Frame (`supp_16.png`, `supp_17.png`)**:
  - `1.05 m` wide × `2.45 m` high (wood leaf `2.08 m` + dark-framed glass transom `0.37 m` above, or `2.42 m` full molded door matching `1F`), set inside **`70 × 45 mm` chamfered dark-wood/charcoal architrave trim (`门套`)**.
  - Leaf (`mat_corridor_door_wood`): `12 mm` recessed central panel, vertical vision lite (`0.26 × 0.60 m` glass + `22 mm` beveled bezel), brushed stainless lever handle (`mat_int_steel`, `z_deck + 1.02 m`), dark-blue class plaque above door (`0.42 × 0.16 m`), and low glowing green EXIT sign (`mat_int_exit_green`, `0.26 × 0.16 m`) beside jamb.
- **Projecting Pipe Chase Pilaster & Recessed Fire Hydrant Box (`supp_16.png`)**:
  - Beside the pier edge: clean `0.42 × 0.30 m` chamfered white plaster utility/column chase (`10 mm` edge bevel) + flush-framed fire hydrant cabinet (`0.68 × 1.08 m`, `25 mm` proud stainless/white bezel frame, glass door panel over `mat_hydrant_red` cavity, vertical latch handle).
- **Corridor Oak Study Desks & Chairs (`supp_16.png`)**:
  - Place `1–2` oak study desk+chair assemblies per bay (on alternating bays matching `supp_16.png` rhythm) using a shared beveled master (`0.72 × 0.50 m` honey-oak `mat_int_pine_wood` top with `4 mm` rounded edge at `z_deck + 0.74 m`, tubular steel sled legs `Ø 24 mm`, under-top wire book rack + contoured oak/tan chair).

### 2.3 Chamfered Red-Brick Structural Piers (`0.44 m` Wide)
- Placed at `xp = usable_x0 + i * bay_span` (`i = 0..bays`), spanning `y = y0 - 1.38 m` (`60 mm` proud of slab nose!) to `y_cor_back = y0 + 0.85 m`.
- **Width**: `0.44 m` (`xp - 0.22 .. xp + 0.22`), full height `cz + 0.24 .. cz + total_h`.
- **Bevels & Collars**:
  - **`14 mm` vertical edge chamfers** along both outer South corners (`y0 - 1.38 m`).
  - **Dark-Granite Base Collar** at every floor level (`z_deck` to `z_deck + 0.18 m`): `25 mm` proud skirt (`0.49 m` wide) with `10 mm` 45° chamfered top wash.
  - **Upper Capital Shadow Reveal**: `18 mm` deep inset horizontal mortar/shadow groove (`40 mm` tall) directly beneath each floor beam soffit (`zf + fh - 0.20 m`).
  - Small blue/white building bay ID / QR plaque (`0.18 × 0.14 m`, `6 mm` proud, visible in `v3_10_pier_ochre.jpg`) on selected `1F` piers.

### 2.4 Real 3D Open Metal Picket Railing & Corner Planters (`supp_16.png`, `v3_013128_08.jpg`)
Shared **`INST_CORRIDOR_RAILING_BAY`** (`3.916 m` clear span between brick piers, positioned at `y = gal_y0 + 0.08 m`):
- **Profiled Top Handrail (`z_deck + 1.02 .. 1.07 m`)**: Oval/chamfered-flat dark charcoal metal profile (`64 mm` wide × `42 mm` high, `10 mm` edge bevels).
- **Upper Sub-Rail (`z_deck + 0.90 m`) & Lower Shoe Rail (`z_deck + 0.10 m`)**: `36 × 26 mm` chamfered horizontal bars (`4 mm` bevel) framing the vertical pickets cleanly.
- **Stanchion Posts & Anchors (`立柱与五金`)**:
  - `2` intermediate vertical structural stanchions (`45 × 45 mm` chamfered steel tube dividing the bay into 3 sub-spans `~1.30 m` apart), sitting on **`110 × 110 × 12 mm` square bolted steel base anchor plates** (with `4` corner hex bolt heads) flush on `z_deck`.
  - **Side Wall-Mount Brackets**: `90 × 90 × 12 mm` steel flange plates with `4` bolt bosses anchoring the top, sub-rail, and bottom shoe rail directly into the left and right brick pier cheeks (`xp ± 0.22 m`)!
- **Vertical Pickets (`竖杆`)**: `20 × 20 mm` chamfered square (or `Ø 20 mm` 6-sided) vertical pickets between lower shoe rail and upper sub-rail at **`~120 mm` OC (`~28` pickets per bay)** — completely eliminating the unrealistic wide 60 cm gaps of legacy `buildings.py`. (Plus `COLLIDE_PROXY_B*_GAL_RAIL` invisible `1.05 m` collision shell if needed).
- **Neatly Seated Railing-Corner / Edge Planters (`supp_16.png`)**:
  - Replace the `icosphere` + un-beveled boxes (`buildings.py` L273–276) with shared beveled pot masters (`0.34 × 0.24 × 0.26 m` dark-terracotta chamfered pot + `25 mm` flared top rim + dark soil plane + alpha-masked `fern_02`/`shrub` leaf tufts) seated flush on `z_deck` at `y = gal_y0 + 0.26 m` (lines of `4–6` pots per bay tucked against the railing inside corners, clear of pickets and piers!).

---

## 3. Element 3 — 1F Walkable Open-Air Corridor & West Entry (`supp_17.png`)

**Scope**: `1F` open-air walk-in ground hall (`x0 - pf_d - 0.6` to `x0 + 22.0 m`, `y0 - 1.32` to `y_cor_n = y0 + 4.15 m`) on `B2`, `B3`, `B4`, `B5`.  
**Critical Gameplay Note**: Keep the west portal entry (`x = x0 - pf_d .. x0`) and corridor floor **100% open & unobstructed** (`zero glass barrier across the walkway`) so players walk seamlessly from the west courtyard to `B4 麓学楼` (`exteriorDoor = [25.5, -10.5, 0.0]`) and all corridor bays.

### 3.1 Terrazzo Floor, Threshold & Interior Wall Finish (`supp_17.png`)
- **Terrazzo Deck (`Z = +0.14 m`)**: `mat_int_tile_floor` (`roughness 0.24`, crisp `600 × 600 mm` stone tile grid), bordered at the West portal apron entry (`x0 - pf_d - 0.6`) by a **`250 mm` wide beveled granite threshold strip with 3 anti-slip drainage grooves**.
- **North Interior Wall (`y = y_cor_n`)**:
  - Smooth matte white plaster (`mat_int_wall_white`) above `1.25 m`.
  - Glossy cream/pale-stone ceramic tile wainscot (`mat_stone_light`, `Z = 0.14 .. 1.25 m`, projecting `15 mm` proud with a `10 mm` chamfered top bullnose trim).
  - `120 mm` dark-granite baseboard (`mat_concrete_dark`, `8 mm` top chamfer).
- **Back Stairwell Vista Alcove (`x = hall_end_x = x0 + 22.0 m`)**:
  - Double-leaf dark-framed glazed vestibule doors (`2.10 × 2.48 m`) with `55 × 70 mm` beveled jambs, central mullion, upper transom, twin brushed stainless tubular push handles (`Ø 28 mm`), and overhanging white structural beam bulkhead (`supp_17.png`).

### 3.2 Ribbed Dark Aluminum Louver Ceiling + Flush White LED Housings (`supp_17.png`)
- **White Plaster Perimeter Coffer Bulkheads (`边吊`)**: Along both North (`y_cor_n - 0.32 .. y_cor_n`) and South (`y0 .. y0 + 0.28`) corridor edges, dropping `80 mm` below the ceiling plane with a crisp `15 mm` shadow-reveal gap (`Z = z_f1 - 0.30 .. z_f1 - 0.18`).
- **Transverse Structural Beam Bulkheads (`supp_17.png` mid-corridor white soffit drop)**: White plaster transverse beams (`0.38 m` wide × `0.32 m` deep, `8 mm` beveled arrises) dropping neatly across the corridor at structural bay intervals (`x0 + 5.8, 11.4, 17.0 m`).
- **Dark Charcoal Aluminum U-Baffle Louver Ceiling (`INST_CEIL_LOUVER_BAY`)**:
  - Running North-South (`y0 + 0.28` to `y_cor_n - 0.32`), ceiling backing void painted matte dark charcoal (`mat_concrete_dark`) at `Z = z_f1 - 0.20 m`.
  - Extruded **`40 mm` wide × `80 mm` tall chamfered U-baffle louver ribs** (`mat_metal_dark`, `3 mm` bottom edge bevel) spaced uniformly at **`150 mm` centers** (`~140` ribs over `22 m`, instanced as `2.0 m` shared modules!).
- **7 Flush Linear White LED Light Housings (`supp_17.png`)**:
  - Centered transversely across the louver field at `sx_l = x0 + 1.6 + lx_s * 3.05 m` (`lx_s = 0..6`), spanning `1.95 m` along Y × `0.20 m` wide along X.
  - Each housing features a **recessed beveled brushed-white aluminum bezel trim (`25 mm` wide × `20 mm` deep flange, `3 mm` bevel)** seated flush with the louver bottom (`Z = z_f1 - 0.28 m`) around a crisp `mat_int_led_panel` diffuser.
- **Ceiling CCTV Camera (`supp_17.png` top-right pier)**: Mount `1` beveled security camera (`security_camera_01` or beveled bullet housing on L-bracket) on the upper corner of the `1F` entry pier.

### 3.3 Molded Wooden Classroom Doors, Class Windows & Fire Hydrant Cabinet (`supp_17.png`)
Place along the `1F` north interior wall (`x0 + 3.2, 9.0, 14.8, 19.6 m`) using shared **`INST_CLASS_DOOR_1F`** and **`INST_CLASS_WIN_1F`** masters:
- **Molded Wooden Classroom Door (`1.14 × 2.42 m`)**:
  - **Architrave Trim (`门套线`)**: `75 mm` wide × `40 mm` proud beveled dark-mahogany/charcoal frame wrapping left, top, and right jambs.
  - **Leaf (`mat_corridor_door_wood`)**: `45 mm` thick solid door with a **`12 mm` recessed vertical molded center panel** and **`0.28 × 0.62 m` rectangular vision lite** (`mat_glass_blue` framed by `24 mm` beveled wood glazing beads).
  - **Hardware**: Stainless steel lever handle + escutcheon plate (`mat_int_steel`, `Z = 1.04 m`, `135 mm` horizontal lever + keyhole rose) + top door closer arm (`180 × 45 mm` anodized dark bar).
  - **Signage (`supp_17.png`)**: Blue/silver-framed class nameplate (`0.46 × 0.16 m`, `15 mm` bevel) centered above lintel at `Z = 2.74 m`; glowing green EXIT sign (`mat_int_exit_green`, `0.26 × 0.16 m` with `15 mm` white frame) mounted low beside hinge jamb (`Z = 0.50 m`).
- **1F Classroom Corridor Windows (`2.70 × 1.38 m`, between doors)**:
  - `120 mm` recessed reveal into white wall, projecting `45 mm` beveled stone interior sill (`Z = 1.00 m`), `50 × 65 mm` beveled dark charcoal frame, central vertical mullion + upper transom rail, `mat_glass_blue`.
- **Recessed Fire Hydrant Cabinet (`x0 + 1.70 m`, `supp_17.png` left)**:
  - Flush recessed aluminum/stainless outer frame (`0.70 × 1.12 × 0.03 m` proud beveled bezel, `Z = 0.36..1.48 m`), upper tempered glass viewing pane (`0.48 × 0.54 m`) backed by red hydrant valve & hose reel (`mat_hydrant_red`), brushed silver vertical pull handle (`Ø 16 mm`), and crimson lower band.

### 3.4 Right-Side Brick Piers, Granite Plinths, Directory Board & Corridor Study Furniture
- **Right-Side Chamfered Red-Brick Piers (`x0 + 5.8, 11.4, 17.0 m`)**:
  - `0.84 × 1.07 m` (`x0+5.8 ± 0.42`, `y0 - 0.22 .. y0 + 0.85`), **`14 mm` chamfered vertical corners**.
  - **Beveled Dark-Granite Plinth Collar (`Z = 0.14 .. 0.36 m`)**: `50 mm` outward projection (`0.94 × 1.17 m`) with **`14 mm` 45° chamfered top wash**, plus a vertical dark downspout with U-clamps tucked cleanly in the inner corner (`supp_17.png` right!).
  - **White Courtyard Half-Wall / Planter Ledge (`supp_17.png` mid-right)**: Between `1F` piers along the south edge (`y0 .. y0 + 0.12 m`), add a `1.15 m` tall white plaster spandrel/half-wall capped with a `40 mm` beveled stone sill (`Z = 1.25 m`, keeping `i=0` bay `x0..x0+5.8` open or low-curbed!).
- **Beveled Campus Floor Directory Board (`x0 - 0.12, y_cor_n + 1.35 m`)**:
  - `1.44 × 1.94 × 0.08 m` **mitered/chamfered dark-charcoal aluminum cabinet frame (`60 mm` perimeter bezel, `12 mm` front bevel)** + glass cover plate `12 mm` proud of `mat_corridor_directory` poster graphic.
- **Corridor Study Desk, Chair & Potted Plants (`supp_16.png`)**:
  - Replace blocky boxes at `sx_p + 1.15 m` and `sx_p - 0.78 m` with the shared beveled **Corridor Oak Study Desk + Chair Master** (`0.72 × 0.50 × 0.74 m` honey-oak top with `4 mm` edge bevel, under-desk book basket, `Ø 24 mm` steel sled legs + matching contoured chair) and shared **Beveled Terracotta Planter Pot + Botanical Leaf-Tuft Master** (`0.40 × 0.36 × 0.52 m` chamfered pot with `25 mm` rim + alpha-cutout foliage), seated flush on `Z = +0.14 m` terrazzo.

---

## 4. Element 4 — Giant West Red-Brick U-Portal & Staggered Balconies (`teaching_wings_pond_dusk.jpg`, `supp_04.gif`, `supp_14.png`, `v3_013128_03.jpg`, `v3_013128_10.jpg`)

**Scope**: West U-portal frames on all 5 buildings (`B2–B5` full-width `y0 - 0.25 .. y1 + 0.25`; `B6` north bay `pf_y0 .. pf_y1` clear of `glassCubeWest`).

### 4.1 Outer Red-Brick Portal Frame & Chamfered Arrises
- **Dimensions**: Projection `pf_d = 3.60 m` west of `x0`, pier thickness `pf_t = 1.05 m`, top header beam height `1.15 m` (`pf_h = total_h + parapet_h + 1.35 m`).
- **Bevels & Coping**:
  - **`18 mm` chamfered arrises** along all exposed outer vertical and soffit corners of the giant U-portal so dusk/sunlit shots (`teaching_wings_pond_dusk.jpg`) capture soft masonry edge highlights.
  - **Top Parapet Stone/Metal Coping**: `140 mm` high cap (`80 mm` overhang with `10 mm` chamfered nose and `14 × 12 mm` underside drip groove) wrapping the entire top U-portal crown (`cz + pf_h`).
  - **South Flank Accent Window Slits (`teaching_wings_pond_dusk.jpg`, `v3_013128_03.jpg`)**: On `2F–5F`, each slender horizontal window slit (`1.94 × 0.56 m`) MUST sit **`160 mm` recessed** inside the red-brick flank wall with a **`50 mm` sloped stone sill (`滴水线` included)** and **`45 mm` beveled dark aluminum perimeter frame** (never a flat `9 cm` slab pasted onto brick!).

### 4.2 Recessed Golden-Ochre Ceramic Inner Reveal (`portal_ochre`)
- **Photo Evidence (`supp_04_000.png`, `v3_10_pier_ochre.jpg`, `supp14_portal.png`)**:
  - The inner U-portal faces (south cheek, north cheek, top soffit, and `B2–B5` upper back return wall) are clad in **warm golden-ochre glazed ceramic grid tiles (`~600 × 300 mm` courses with crisp horizontal & vertical mortar seams)**.
  - **Geometry & Setback**:
    - Recess the `portal_ochre` lining **`100 mm` inward** from the outer west face of the red-brick piers (`x0 - pf_d + 0.10`), creating an authentic **`100 mm` brick-to-tile shadow reveal step** around the front edge of the U-portal!
    - **Texture & Relief Seams**: Upgrade `mat_portal_ochre` in `materials.py` from a flat solid color to a **clean procedural ceramic tile grid texture + normal map** (`600 × 300 mm` warm golden-ochre glazed ceramic tiles with subtle tone variation + crisp dark-ochre mortar grooves) AND add subtle **`12 mm` recessed expansion joint reveals every `2.4 m` / floor level**!

### 4.3 Beveled White Cantilevered Balcony Slabs + Drip-Edge Soffit & Cove Lights (`v3_013128_03.jpg`, `teaching_wings_pond_dusk.jpg`)
- **Staggered Layout (`2F–5F` on `B2–B5`; symmetrical slabs on `B6` north bay)**:
  - Cantilevered white slab decks projecting `2.60 m` (`pf_d * 0.72`) west on alternating `sl_a..sl_b` spans + continuous `1.30 m` inner bridge slab.
- **Slab Profile (`300 mm` thick, `zf - 0.18 .. zf + 0.12 m`)**:
  - `mat_stone_light`, **`12 mm` beveled top & bottom outer edges**.
  - **Underside Drip Groove (`滴水线`)**: `16 mm` wide × `12 mm` deep recessed channel `30 mm` back from the west & side edges along the entire soffit perimeter.
- **Recessed Linear Soffit Cove Light**:
  - Under each balcony slab (`z = zf - 0.18 m`), carve a **`160 mm` wide × `24 mm` deep recessed cove channel** (`5.2 m` span on `B2–B5`, centered in `B6` bay) lined with slim dark-metal side trim and flush `mat_lamp_glow` linear emitter.

### 4.4 Tempered Glass Balustrade with Clamp Standoffs, Top Handrail & Base Shoe (`supp14_portal.png`, `supp17_lower_railing.png`, `v3_013128_03.jpg`)
Replace the single solid floating glass rectangle + boxy top bar (`buildings.py` L361–362) with a **true hardware-mounted modular balustrade**:
- **Base Shoe Channel (`底座槽`)**: Anodized dark-charcoal/stainless aluminum U-channel (`55 mm` wide × `60 mm` tall, `5 mm` chamfer) anchored along the balcony perimeter (`100 mm` inset from slab nose).
- **Segmented Tempered Glass Panels (`mat_glass_rail`)**: Individual `1.20–1.40 m` wide × `0.86 m` tall × `16 mm` thick glass panels separated by **`18 mm` vertical air gaps** between panels (never one monolithic unbroken sheet!).
- **Vertical Stanchion Posts & Metallic Clamp Standoffs (`立柱与玻璃夹具/驳接爪`)**:
  - Slender stainless/dark-charcoal stanchion posts (`40 × 40 mm` chamfered square, spaced at every `1.20–1.40 m` panel joint, with `90 × 90 × 10 mm` bolted base flanges).
  - At each panel vertical seam (bottom `z_deck + 0.24 m` and top `z_deck + 0.80 m`), place **paired metallic oval/pill-shaped clamp standoffs (`76 × 34 × 28 mm`, `mat_int_steel` or `mat_metal_dark`)** pinching the adjacent glass sheets!
- **Top Handrail (`扶手`)**: Continuous brushed stainless or dark-bronze cylindrical/oval handrail (`Ø 48 mm`, `z_deck + 1.04 m`), returning cleanly into the ochre portal walls with **`80 × 80 × 10 mm` wall-mount rosettes**.

### 4.5 Upper White Louver Pergola Rafters & Framed Building Name Plaques
- **Upper White Pergola Rafters (`5` beams spanning North-South at `cz + pf_h - 1.0 .. -0.68 m`)**:
  - `200 mm` wide × `320 mm` tall `mat_metal_white` beams with **`12 mm` beveled long edges**, subtle underside shadow kerf, and **`240 × 360 × 30 mm` chamfered steel mounting end-caps (`端头封板`)** anchored directly into the ochre portal cheeks!
- **Framed Vertical Building Name Plaques (`麓行楼` / `麓问楼` / `麓学楼` / `麓辩楼` / `麓山楼`)**:
  - Positioned near top of West portal pier (`cz + pf_h - 4.9 .. cz + pf_h - 1.15 m`) on BOTH `-Y` (south flank) and `-X` (west front).
  - Replace the single 2-tri floating quad (`add_textured_panel_*`) with a **solid 3D framed plaque assembly (`1.30 × 3.75 m`)**:
    - Outer chamfered metallic bezel frame (`45 mm` wide × `40 mm` deep, `8 mm` front bevel, `mat_metal_dark` or `mat_navy_accent`) mounted on `4` recessed standoff spacers (`25 mm` off the brick face so it casts a crisp drop shadow onto the masonry!).
    - Raised inner plaque panel (`25 mm` proud) displaying `mat_<building>_lou` (`lushan_lou`, `lubian_lou`, `luxue_lou`, `luwen_lou`, `luxing_lou`).

---

## 5. Element 5 — `B6 麓山楼` SW Fluted-Stone Frame, 5.3 m Lobby & Curtain Wall (`supp_14.png`, `supp_15.png`, `main_gate_dusk.jpg`)

**Scope**: `B6_SOUTH_MAIN` `glassCubeWest` (`gx0..gx1 = 20.8..31.3 m`, `gy0..gy1 = -71.8..-60.6 m`, `ch = 16.5 m`, `lob_h = 5.30 m`).

### 5.1 Real 3D Vertical Fluted Stone Cheek (`竖向凹槽干挂白石`)
- **Deficiency in Legacy `buildings.py`**: Line 409 used a flat box with `stone_fluted.png` painted texture.
- **Required V2 Geometry (West Solid Cheek Above Canopy, `gy0 + cd * 0.40 .. gy1 + 0.25`, `up_z0 .. cz + ch + 0.42`)**:
  - Replace the flat cheek with an **extruded 3D vertical fluted stone profile** (`mat_stone_light` or `mat_stone_fluted` paired with real geometry):
    - Flute pitch: **`140 mm` center-to-center** (`~48` vertical flutes across the `6.70 m` cheek width).
    - Cross-section per flute: **`85 mm` proud flat rib nose** + **`20 mm` angled chamfered shoulders (`35°`)** + **`35 mm` deep recessed shadow trough** (`35 mm` width at root) — depth `30 mm` (`0.030 m`).
    - **Horizontal Panel Bed-Joints**: Break the fluted cladding vertically into **4 horizontal panel courses** aligned with the floor slab/spandrel levels (`~2.8 m` per course) separated by crisp **`16 mm` tall × `25 mm` deep horizontal shadow reveal joints**!
    - Total tri budget for full 3D fluted cheek: only **`~1,600–2,000` tris** — tiny cost, massive close-up impact!
  - **Vertical Utility Cover Channels (`supp14_cube_top.png`)**: Model the `2` slim vertical chamfered white steel/stone pipe-cover channels (`130 × 110 mm`, `6 mm` bevel) rising along the lower-right section of the fluted cheek directly behind the AC units.
  - **White Stone Wraparound Crown & South-West Corner Pier**: `15 mm` chamfered stone arrises + horizontal panel seam grooves (`2.8 m` vertical / `1.4 m` horizontal grid) + subtle top coping flashing (`35 mm` proud metal trim).

### 5.2 Chamfered High Cantilevered White Canopy & 3 AC Units (`supp14_canopy_lobby.png`, `main_gate_dusk.jpg`)
- **Canopy Envelope (`z = 5.30 .. 5.98 m`, `680 mm` thick)**:
  - Cantilevered `1.15 m` West (`gx0 - 1.15`) and `1.55 m` South (`gy0 - 1.55`).
  - **Beveled Fascia & Drip Lip**: `12 mm` top/bottom fascia chamfers, `1.20 m` vertical stone panel joint reveals around the fascia perimeter, **`45 mm` inward-sloped metal flashing cap** along top fascia edge, and an **`80 mm` wide × `35 mm` deep recessed underside soffit lip** forming a continuous perimeter drip edge (`滴水檐口`)!
- **Recessed Soffit Downlights (`main_gate_dusk.jpg`)**:
  - `6` circular recessed downlights under the West overhang + `4` under the South overhang: each has a **`Ø 220 mm` chamfered white bezel ring (`15 mm` proud rim)** surrounding a **`Ø 160 mm` recessed `mat_lamp_glow` lens** (`20 mm` recessed up into the soffit!).
- **Three Detailed Outdoor AC Condenser Units on Canopy Ledge (`supp14_cube_top.png`)**:
  - Place `3` beveled AC units matching `supp14_cube_top.png` (1 near the NW pier + 2 side-by-side near the SW corner): concrete plinth pads (`40 mm`), chamfered light-grey steel casing (`0.78 × 0.36 × 0.58 m`, `8 mm` bevel), **recessed circular fan cavity (`Ø 0.38 m` dark bezel + fan hub + protective louver grille)** facing `-X`, and insulated pipe stub connecting back to the white utility cover channels.

### 5.3 Stepped Dark Aluminum Curtain Wall (`8` Bays South + `3` Bays West) & 5.3 m Lobby (`supp14_cube_top.png`, `main_gate_dusk.jpg`)
- **Upper 3-Floor Curtain Wall (`up_z0 = 5.98 m .. up_z1 = 15.88 m`)**:
  - **True Grid Subdivision (Matches `supp_14.png` & `main_gate_dusk.jpg`)**:
    - South Curtain Face (`gx0 + 0.62 .. gx1 - 0.15`): **`8` vertical glass bays** (`~1.20 m` center-to-center; `7` intermediate mullions + edge jambs) instead of `5`!
    - West Exposed Glass Corner (`gy0 + 0.25 .. gy0 + cd * 0.40`): **`3` vertical glass bays** (`~1.35 m` OC).
    - **Floor Spandrel Bands**: At the 2 inter-floor slabs (`3F/4F` and `4F/5F`), place **`320 mm` tall matte charcoal/metallic-grey composite spandrel fascia beams (`层间铝板封边`)** with `10 mm` top/bottom shadow kerfs, PLUS **`1` horizontal awning transom bar per floor** (`720 mm` below spandrel) — optionally tilt `2–3` upper awning glass sashes slightly outward (`12°`) on the middle floor to capture the exact realism of `main_gate_dusk.jpg`!
  - **Stepped Mullion & Pressure-Cap Profile (`外扣盖`)**:
    - Inner box mullion (`70 × 120 mm`) + **projecting chamfered outer pressure-cap nose (`52 mm` wide × `42 mm` proud of the glass plane, `5 mm` chamfer)**, glass plane recessed `65 mm` behind the cap nose (`mat_curtain_b6` with crisp bright interior ceiling hints + HDRI reflection!).
- **1F 5.3 m Lobby & Entrance Doors (`supp14_canopy_lobby.png`, `main_gate_dusk.jpg`)**:
  - **Slender Pale-Stone Lobby Columns (`440 × 440 mm`, `12 mm` bevel + horizontal `1.3 m` stone panel seams)** at SW/NW corners and mid-west bay.
  - **Recessed Lobby Glazing (`Z = 0.16 .. 5.30 m`)**: Stepped dark charcoal curtain mullions (`6` bays West, `6` bays South) + heavy horizontal door transom beam at `Z = 3.10 m`.
  - **Twin Framed Double-Leaf Glass Entrance Doors (`West center bays`)**:
    - `2.05 m` wide × `2.92 m` tall double doors per entry, each leaf framed by **`80 mm` wide perimeter aluminum stiles + `140 mm` deep bottom kick rail** (`mat_metal_dark`).
    - **Tubular Stainless Steel Pull Bars (`拉手`)**: `Ø 32 mm` cylindrical vertical D-pull bars (`0.90 m` tall, `Z = 1.00 .. 1.90 m`, `65 mm` clear standoff on `2` cylindrical mounting bosses per handle, `mat_int_steel`), NOT flat rectangular blocks!

### 5.4 Rooftop Parapet Coping, Drip Edge & Mechanical Louvre Enclosures (`aerial_real_oblique.jpg`, `teaching_facade_sunset.webp`)
Upgrade `_add_rooftop_details` (`B2–B6`):
- **Sloped Parapet Coping (`女儿墙压顶`)**:
  - Profiled `mat_stone_light` cap (`180 mm` inner height sloping `5°` outward to `145 mm` outer height, `80 mm` overhang beyond brick parapet face, `10 mm` chamfered outer nose, **`14 × 12 mm` recessed underside drip groove (`滴水线`) `25 mm` back from outer nose**), broken into `3.0 m` expansion joint segments (`10 mm` reveal seam).
- **Louvered Mechanical Screens (`屋顶设备百叶围挡`)**:
  - Replace the plain raw concrete boxes (`buildings.py` L112) with **chamfered dark-metal louvered equipment enclosures (`2.20 m` tall)**: `80 × 80 mm` corner posts, top & bottom channel rails, `45°` slanted horizontal aluminum louver blades (`120 mm` pitch), enclosing beveled HVAC condenser units inside!
- **Staircase Penthouse Overhangs**: Add `120 mm` overhang + `10 mm` bevel + underside drip groove to the west/east stair penthouse stone roof caps (`buildings.py` L108–110), and upgrade rooftop garden shrub rows (`L105–107`) from raw cubes to beveled planting curbs (`150 mm` chamfered stone border) + shared `INST_ROOF_SHRUB` alpha-masked shrubs!

---

## 6. Anti-Blockiness ("去积木感") Cycles Close-Up Self-Audit Checklist

After `cc ds` implements Module ① and runs `--cycles-closeup` renders on `B2–B6` & `B6_SW_CUBE`, `hy xigh` will inspect the real Cycles close-up images and enforce **all 12 pass/fail visual gates**:

1. **Zero Knife-Sharp 90° CG Edges**: Every brick pier, U-portal corner, concrete floor fascia, canopy edge, parapet coping, and aluminum mullion shows crisp specular bevel highlights (`8–18 mm` stone/brick chamfers; `3–6 mm` metal/wood bevels) — zero infinitely sharp 90° cube intersections.
2. **Genuine Masonry Reveal Shadows (`220 mm`)**: Standard `North/South/Gable` windows sit cleanly *inside* brick wall openings (`135–190 mm` recessed) casting real diagonal sunlight/sky shadows from the upper brick lintel and side jambs onto the window frame and glass (zero proud "sticker frames" protruding outside the brick wall!).
3. **2-Step Window Mullion/Sash & Drip Sill**: Close-ups clearly resolve `outer frame -> stepped inner sash -> 4-column glass split + upper transom + interior safety bars`, plus the sloped pale-stone sill with a distinct underside **`滴水线` shadow line** and dark brick soldier lintel above.
4. **Zero Flat 2D `corridor_gallery` Stickers**: `B2–B5` `2F–5F` south galleries show genuine `2.17 m` deep shadowed 3D walkways with recessed white plaster classroom back walls, real 3D twin classroom windows, wooden classroom doors with vision lites & transoms, fire hydrant cabinets, flush ceiling LED bezels, and corridor oak study desks.
5. **Authentic Open-Air Gallery Railing Hardware**: Every `2F–5F` gallery railing displays profiled top handrail, upper sub-rail, lower shoe rail, `~120 mm` OC vertical pickets (zero giant walk-through gaps), bolted base anchor plates on `z_deck`, side wall-mount flanges into the `0.44 m` chamfered brick piers, and grounded terracotta pots tucked neatly along the inside corner.
6. **1F Walk-In Corridor Ceiling & Doors (`supp_17.png`)**: `1F` open-air halls show clean transverse dark U-baffle ceiling louvers framed by white perimeter coffers & transverse structural beams, `7` flush recessed white-bezel LED light housings, molded wooden classroom doors (architrave + vision lite + stainless lever handle + blue class plaque + green EXIT sign), flush glass-fronted fire hydrant box, and beveled dark-granite pier plinths — while keeping the `1F` west entrance (`B4` `classroom` route!) 100% open and walkable.
7. **U-Portal `100 mm` Setback & Golden-Ochre Ceramic Seam Grid**: `B2–B6` giant west U-portals show a clear `100 mm` shadow step from outer chamfered red brick back to the recessed golden-ochre ceramic tile grid (`portal_ochre` mortar seams + expansion reveals), plus crisp `5`-beam white pergola rafters with mounting end-caps and shadow-spaced framed vertical building plaques (`麓行楼`–`麓山楼`).
8. **Balcony Glass Balustrade Spider Clamps & Drip Soffits**: Staggered white balconies inside the west U-portals show `16 mm` segmented glass panels with `18 mm` gaps, stainless/dark stanchion posts, **paired metallic clamp standoffs (`玻璃夹具`)**, aluminum base shoe channels, cylindrical top handrails, recessed soffit linear cove lights, and crisp underside `滴水线` drip grooves.
9. **`B6` Real 3D Fluted White Stone Cheek (`supp_14.png`)**: `B6`'s NW stone cheek above the canopy exhibits **real 3D vertical stone flutes** (`140 mm` pitch, `30 mm` depth) broken by 4 crisp horizontal panel seam reveals and 2 vertical pipe-cover channels — throwing real raking-light ribs instead of flat painted stripes!
10. **`B6` 5.3 m Lobby, 8-Bay Curtain Wall & Canopy Detail**: `B6` displays `8` vertical curtain bays South + `3` West with stepped outer pressure caps, composite floor spandrel bands (and tilted awning lites), chamfered high white canopy with recessed circular soffit downlights, `3` beveled fan-grille AC units on top, and `5.3 m` lobby doors with tubular D-shaped stainless pull handles.
11. **Rooftop Coping, Drip Edges & Louver Screens**: Parapets show overhanging sloped stone coping with underside `滴水线` and `3.0 m` expansion seams; HVAC condensers sit inside `45°` louvered dark-metal equipment enclosures rather than bare concrete blocks; downpipes sit cleanly strapped with metal wall-clamps.
12. **Clean Geometry, Shadow & Collision Budgets**: Zero z-fighting, zero coplanar flicker, zero floating hardware (`gap <= 2 mm`), `INST_*` / `COLLIDE_*` properly tagged (`receiveShadows=true`, zero fine-detail collision bloat via `COLLIDE_PROXY_*`), `verify_exports.py` passes `8/8` GLBs with zero cross-bundle leaks and total expanded triangles well under `1,500,000` (target `<= 1,280,000`).
