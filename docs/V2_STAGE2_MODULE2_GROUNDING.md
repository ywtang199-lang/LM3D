# V2 Stage 2 — Module ②: 主校门与镜面水池 Architectural Grounding Specification

> **Role**: Reference-to-3D Architectural Visual Specialist (`he xhigh`)  
> **Scope**:  
> - **Module ① Hotfix (`supp_16.png`)**: Convert `B2–B5` `2F–5F` full-depth brick corridor piers into freestanding outer columns (`~0.58 m` deep) so classrooms open onto a continuous `1.65 m` wide walkway.  
> - **Module ② — 主校门与镜面水池**: Main Gate Sculptural Sign Wall & 4 White Fins, Open U-Shaped White Concrete Guard Booth & 3 Turnstiles, Retractable X-Lattice Electric Gate & Entrance Bollards, Main Reflecting Pool & 16 Low-Profile Machined Fountain Nozzles, Curved North Retaining Band + Pale-Stone Walkway Curb + Motto Granite Boulder `学会生存 学会关心` ([campus-layout.json](file:///D:/lsmxh/data/campus-layout.json), [environment.py](file:///D:/lsmxh/blender/generators/environment.py)).  
> **Target Standard**: Zero un-beveled `add_box` stacking (`去积木感`). Every architectural form uses extruded profiles, chamfered arrises, recessed shadow reveals, drip edges (`滴水线`), bolted hardware, continuous spline sweeps, and ground-seated assets—verified via Blender Cycles close-up renders (`--cycles-closeup`).  
> **Primary Reference Photos & Baseline Renders Inspected**:  
> - `references/buildings/main_gate_day.jpg` (front sign wall, calligraphy proportions, planter bed, west drum)  
> - `references/buildings/main_gate_dusk.jpg` (sloped coping glow, west tilted drum taper, navy-blue accent reveal seam, 4 stepped white fins incl. tilted 4th fin, front shrub planter curb)  
> - `references/buildings/teaching_wings_pond_dusk.jpg` (16 pinpoint warm-glowing fountain nozzles barely breaking the waterline, curved north edge reflection, `B6`/`B5–B2` dusk framing)  
> - `references/buildings/teaching_wings_pond_day.jpg` (**Repo Note**: file currently contains a top-down/high-oblique campus overview, not a ground pond photo; use `references/aerial/aerial_topdown.jpg` for the low-oblique pond + sign-wall + `B6` view)  
> - `references/aerial/aerial_topdown.jpg` & `references/aerial/aerial_real_oblique.jpg` (main gate axial alignment with reflecting pool, east plaza width, basketball court clearance)  
> - `references/supplementary/supp_14.png` (close-up of double-pillar silver X-lattice gate arches, orange top reflectors, twin wheel forks, dense `~55°` scissor bars, west drum edge & `B6` backdrop)  
> - `references/supplementary/supp_15.png` (guard booth open U-frame white concrete overhang, vertical black-gold corner plaque, interior storefront glazing, pedestrian turnstile placement, electric gate span & alignment to reflecting pool)  
> - `references/supplementary/supp_16.png` (**Module ① Hotfix ground truth**: `2F–5F` freestanding outer brick columns with continuous wide-open walkway, desks, and students behind them)  
> - `references/supplementary/supp_02.gif` extracted keyframes (`f_000.png`, `f_006.png`, `f_012.png`, `f_018.png`, `f_023.png` — exact smooth curved dark-basalt wet retaining band with pale overhanging cap arch, separate straight granite lawn curb, silver-grey veined granite monolith, saturated cobalt `学会生存 学会关心` calligraphy, delicate daytime fountain jets)  
> - `assets/textures/school_sign_wall.png` (current 6-panel texture with baked painted drop shadow)  
> - Baseline screenshots inspected: `v2_s2m1_cycles_b5_rail.png`, `v2_s2m1_web_b5_rail.png`, `r6_gate_guard_fins.png`, `rev_gate_front.png`, `p7_gate_b6_glass.png`, `r6_pond_boulder.png`, `p7_boulder_closeup.png`, `p7_dusk_pond.png`, `p9_gate_fountain_fx.png`  
> - `references/video_frames/sheet_v1..v4*.jpg` reviewed (no closer main-gate/pool shots beyond `supp_14/15`, `supp_02.gif`, and `teaching_wings_pond_dusk.jpg`).

---

## 0. Cross-Cutting Engineering, Coordinate & Performance Contracts

1. **World Coordinates Locked (`campus-layout.json` — Read-Only)**:
   - `mainGate`: `openingXRange = [-11.5, 9.2]`, `fenceY = -90.0`, `signWallCenter = [20.5, -88.2]`, `signWallSize = [21.0, 0.9, 2.9]`, `guardBoothCenter = [-15.8, -86.2]`, `guardBoothSize = [7.0, 4.4, 3.4]`.
   - `reflectingPond`: `center = [1.5, -64.0]`, `size = [12.0, 19.0]` (`X: -4.5 .. +7.5`, `Y: -73.5 .. -54.5`).
   - `mottoBoulder`: `center = [1.5, -51.8]`, `size = [7.8, 2.3, 2.45]`.
   - `spawn`: `[13.5, -83.0, 0.0]` looking toward `[5.5, -44.0, 4.5]`. Plaza paving connector (`environment.py:331`) spans `X: -12.0 .. 24.0`, `Y: -76.0 .. -50.0`, `z_top = +0.048 m`.

2. **Runtime Tag, Shadow & Gameplay Contracts ([loadCampus.ts](file:///D:/lsmxh/src/world/loadCampus.ts#L575-L645), [ambientFx.ts](file:///D:/lsmxh/src/systems/ambientFx.ts#L41-L48), [livingWorld.ts](file:///D:/lsmxh/src/systems/livingWorld.ts#L199))**:
   - **`COLLIDE_*`**: `receiveShadows = true`, `alwaysCasters`, baked into world `COLLISION_PROXY_*`. Use for solid sign wall, navy block, 4 fins, west drum, guard booth frame/office/piers, gate drive motor cabinet, bollards, pond coping rim, curved north retaining band, straight lawn curb, and motto granite monolith.
   - **`INST_*`**: `receiveShadows = true`, `highOnlyCasters`, zero collision proxy overhead, `EXT_mesh_gpu_instancing`. Use for repeated turnstile pedestals, gate X-lattice upright bays (visual only!), fountain nozzles, bollards (if uncollided — prefer `COLLIDE_*` for bollards or paired thin proxy), and front planter shrubs.
   - **`DECOR_*`**: `receiveShadows = false` (except canopy/pergola names). **Never place architectural fascia, stone coping, sign panels, or guard booth walls under `DECOR_*`** or they stop receiving shadows!
   - **CRITICAL — Retractable Gate Walkability**: Legacy `environment.py:819` keeps the retractable X-lattice gate bars in `mb_decor` (non-blocking) so players can freely enter/exit the campus from `gate_front`. **Keep the retractable X-lattice gate bays non-blocking** (`INST_GATE_*` or `DECOR_*` — note `INST_*` receives crisp shadows without creating a `COLLISION_PROXY_*` wall!). Place `COLLIDE_*` only on the west drive motor cabinet (`x = -11.05`) and outer flanking bollards, keeping the center entrance corridor fully walkable.
   - **CRITICAL — Reflecting Pool Water Shader**: `loadCampus.ts:606` replaces `WATER_*` mesh material with Babylon's live animated `waterHandle.material`. Preserve exact mesh name `WATER_REFLECTING_POND` as a clean horizontal quad at **`z = +0.090 m`** covering `[-4.5 .. 7.5, -73.5 .. -54.5]`. Do not alter pool footprint or water height so `ambientFx.ts` micro-fountain mist particles and `livingWorld.ts` corner water lilies (`z = 0.098 m`) remain aligned.

3. **V2 Triangle & Size Budget Headroom** (Verified via [v2_s2m1_exports.json](file:///D:/lsmxh/screenshots/v2_s2m1_exports.json)):
   - Current 8-pack total: `750,420 / 1,500,000` expanded tris (`240,724` unique tris), `16.86 MiB` total.
   - Current `campus_exterior.glb`: `13.25 MiB / 32.0 MiB` (`13,890,140` bytes), `693,627` expanded tris (`215,720` unique), `2,552` `EXT_mesh_gpu_instancing` instances.
   - **Module ② Target Addition**: `≤ 14,000` unique tris / `≤ 45,000` expanded tris, `< 0.5 MiB` texture overhead (reuse existing PBR maps + 1 clean granite vein/plaque map if needed). Keeps 8-pack total around `~795k` expanded tris (`53%` of hard cap).

---

## 1. Module ① Hotfix — Freestanding `2F–5F` Corridor Columns (`supp_16.png`)

### 1.1 Diagnosed Bug (Verified in `v2_s2m1_cycles_b5_rail.png` & `v2_s2m1_web_b5_rail.png`)
- **Current Defect**: In [buildings.py](file:///D:/lsmxh/blender/generators/buildings.py#L664-L669), `2F–5F` gallery piers span `y0 - 1.38 .. y_cor_back (= y0 + 0.85)`, creating `0.44 m × 2.23 m` full-depth solid brick partition walls that **box off every classroom bay from its neighbor** like closed cubbies.
- **Hidden Secondary Trap (`CORRIDOR_PIER_TRIM`)**: In [teaching_modules.py](file:///D:/lsmxh/blender/generators/teaching_modules.py#L274-L280), `_make_corridor_pier_trim` creates a `0.49 m × 2.28 m × 0.18 m` granite base collar anchored at `(xp, y0 - 1.405, zf + 0.16)` ([buildings.py:898](file:///D:/lsmxh/blender/generators/buildings.py#L898)). Shrinking the brick column alone would leave **`1.48 m` of `0.18 m` high granite curb wall jutting across every bay's walkway!**

### 1.2 Exact Real-Photo Specification (`supp_16.png`)
In `supp_16.png`, the `2F–5F` red-brick structural columns stand strictly along the **outer railing edge** as slim freestanding piers. Behind them runs a **bright, wide-open, continuous gallery walkway** connecting all bays past the white plaster back wall, desks, doors, and green EXIT signs.

| Component | File & Line | Legacy Geometry | Hotfix V2 Geometry | Resulting Clearance |
|---|---|---|---|---|
| `2F–5F` outer brick column (`B2–B5`) | `buildings.py:665-669` | `_oct_rect(xp - 0.22, xp + 0.22, y0 - 1.38, y_cor_back, 0.014)` (`0.44 × 2.23 m`) | **`_oct_rect(xp - 0.22, xp + 0.22, y0 - 1.38, y0 - 0.80, 0.014)`** (`0.44 × 0.58 m`, all 4 vertical arrises chamfered `14 mm`) | **`1.65 m` wide continuous open walkway** (`y0 - 0.80 .. y0 + 0.85`) across all 9 bays (`~39.2 m` run) |
| Granite base collar `CORRIDOR_PIER_TRIM` | `teaching_modules.py:279` | `am.solid((-0.245, 0.0, 0.0), (0.245, 2.28, 0.18), conc, bevel=0.012)` | **`am.solid((-0.245, 0.0, 0.0), (0.245, 0.63, 0.18), conc, bevel=0.012, segments=1)`** (anchored at `y0 - 1.405` → spans `y0 - 1.405 .. y0 - 0.775`, uniform `25 mm` overhang all 4 sides) | Flush `25 mm` skirt around column; **0 mm** curb intrusion into walkway |
| Railing flange check `CORRIDOR_RAIL` | `buildings.py:890`, `teaching_modules.py:239-272` | Centerline `gal_y0 + 0.08 = y0 - 1.24`, flange `y ± 0.045` | **No change needed**: flange spans `y0 - 1.285 .. y0 - 1.195` (`95 mm` inside south face `-1.38`, `395 mm` inside north face `-0.80`) | Clean full-seat contact on column cheek |
| Desk/chair clearance `CORRIDOR_DESK` | `buildings.py:895` | Placed at `(xc, y_cor_back - 0.30, zf + 0.16)`, `yaw = math.pi` (`bays 0, 4, 8`) | Verify chair back reaches `y0 + 0.55 - 0.66 = y0 - 0.11`, leaving **`0.69 m` clear** behind the column rear face (`y0 - 0.80`) | Walkable unobstructed aisle matching `supp_16.png` |
| `1F` outer colonnade (`B2–B5`) | `buildings.py:660-663` | `y0 - 1.38 .. y0` (`1.38 m` deep) | **Keep unchanged** (matches deeper `1F` piers visible on right edge of `supp_17.png`; leaves `4.09 m` clear `1F` hall) | Zero regression to `1F` |

---

## 2. Element 1 — Main Gate Sculptural Sign Wall & 4 White Fins

**Photo Evidence**: `main_gate_day.jpg`, `main_gate_dusk.jpg`, `supp_14.png`, `supp_15.png`.  
**Legacy Defects (`rev_gate_front.png`, `r6_gate_guard_fins.png`)**: Un-beveled `add_box` wall; flat `school_sign_wall.png` panel floating `40 mm` proud with fake painted drop shadow; un-capped west drum; blocky separated domino fins whose tilted 4th fin sinks below `Z = 0.0`; solid flat green shrub box; **east perimeter fence overlaps Fin 4** (`31.0 + 4.8 = 35.8` vs Fin 4 at `35.95` in `environment.py:770,855`).

### 2.1 Sign Wall Masonry, Sloped Coping & Drip Edge (`COLLIDE_GATE_AND_FENCE`)
- **Envelope**: `swx = 20.5, swy = -88.2`, `X = 10.00 .. 31.00 m` (`21.0 m`), `Y = -88.65 .. -87.75 m` (`0.90 m`), `Z = 0.0 .. 2.90 m` main wall body.
- **Recessed Base Plinth Reveal**: `0.12 m` tall dark-granite recessed kick (`mats["concrete_dark"]`, `Z = 0.0 .. 0.12 m`, inset `25 mm` on south & north faces) behind the planter curb.
- **6 Ashlar Stone Panel Bays with Shadow Reveals**: Match `school_sign_wall.png`'s 5 faint vertical seams (`21.0 / 6 = 3.50 m` per bay). Cut real **`14 mm` wide × `12 mm` deep recessed vertical reveal grooves** at `x = 13.50, 17.00, 20.50, 24.00, 27.50 m` on both south & north faces (use `ArchMesh` segments with `10 mm` chamfered panel arrises, or recessed joint trim).
- **Overhanging Sloped Coping Cap + Drip Edge (`压顶与滴水线`)**:
  - Width: `X = 10.00 .. 31.00 m` (abutting west drum & east navy block cleanly).
  - Overhang: **`60 mm`** proud south & north (`Y = -88.71 .. -87.69 m`, total `1.02 m` deep).
  - Cross-section profile (extruded along X):
    - South front nose `Z = 2.86 .. 3.00 m` (`140 mm` fascia, **`10 mm` top & bottom chamfers**).
    - Top wash **slopes `~4°` north** (`Z = 3.00 m` south edge → `Z = 2.93 m` north edge) so rainwater drains away from the lettering.
    - **Underside Drip Groove (`滴水线`)**: `16 mm` wide × `12 mm` deep recessed rectangular channel inset **`24 mm`** behind both overhanging noses (`Y = -88.686 .. -88.670` and `-87.730 .. -87.714`).
- **School Sign Calligraphy Framing (`麓山梅溪湖实验中学` / `LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL`)**:
  - Keep authentic handwritten calligraphy artwork from `school_sign_wall.png` (do **not** substitute generic system fonts for the main sign).
  - **Eliminate floating gap**: Mount on a **flush `15 mm` proud chamfered stone fascia plane** (`Y = -88.665 m`, `X = 10.35 .. 30.65 m`, `Z = 0.56 .. 2.74 m`, `6` chamfered stone-joint alignment matches wall seams above) with crisp thin top/bottom/side chamfered stone border reveal — **no `40 mm` hovering quad**.
  - **Readability height**: English line sits cleanly at `Z ≈ 0.78 .. 0.98 m`, Chinese calligraphy centered at `Z ≈ 1.25 .. 2.28 m` — **100% unobstructed** above trimmed planter shrubs!

### 2.2 Tilted West Swept Stone Drum Pillar (`main_gate_dusk.jpg`, `supp_14.png`, `supp_15.png`)
- **Position**: Centered at `X = 9.25 m` (hugging/lapping the west end of the sign wall at `X = 10.00 m`, leaving `0.25 m` clear east of retractable gate stop `X = 8.85`!), `Y = -88.20 m`.
- **Exact Tapered & Tilted Silhouette**:
  - Build as an **oblique sheared frustum** (NOT a center-rotated cylinder whose base sinks underground!):
    - Base disc (`Z = 0.0` dead-flat on ground): center `(9.38, -88.20, 0.0)`, **`r_bot = 0.92 m`**, recessed `100 mm` dark-granite plinth band (`r = 0.89 m`, `Z = 0.0 .. 0.10 m`).
    - Top disc (`Z = 4.18 m`, rising `1.18 m` above sign wall coping): tilted **west (`-X`) by `~6.3°`** (`dx ≈ -0.46 m` → top center `(8.92, -88.20, 4.18)`), gently flaring outward **`r_top = 1.10 m`** (matches the unmistakable slight upward-flaring chalice profile in `main_gate_dusk.jpg`!).
    - `24` vertical segments with subtle **vertical fluted/ashlar stone panel seams** (2–3 horizontal stone rings + 12 faint vertical reveals, matching `main_gate_dusk.jpg`).
    - **Cap Coping**: `90 mm` thick beveled overhanging stone cap rim (`r + 0.04 m`, `12 mm` top bevel) with slight `12 mm` recessed roof drainage bowl inside so top never looks like a raw flat cylinder cap from elevated views.

### 2.3 Navy-Blue Accent Block & 4 Stepped White Architectural Fins (`main_gate_dusk.jpg`)
Look closely at `main_gate_dusk.jpg` right side: the navy block and 4 white slabs form a **tightly stepped, bookend sculptural cluster** rather than widely separated domino boxes!

| Piece | X Range / Center (m) | Y Depth (m) | Height Z (m) | Tilt (in X-Z) | Key Architectural Details |
|---|---|---|---|---|---|
| **Navy-Blue Accent Block** (`navy_accent`) | `X = 31.02 .. 32.30` (`W = 1.28 m`) | `Y = -88.83 .. -87.61` (`D = 1.22 m`, steps **`0.18 m` proud south** of sign wall!) | `0.0 .. 4.18 m` | `0°` vertical | `20 mm` vertical reveal gap/seam vs sign wall at `X = 31.00`; `16 mm` corner chamfers; **sloped top cap** (`Z = 4.18` W → `4.08` E) with subtle vertical recessed pale-stone side fillet (`80 mm` wide reveal on west face matching `main_gate_dusk.jpg`!). |
| **White Fin 1** (`stone_light`) | `X = 32.36 .. 33.14` (`W = 0.78 m`) | `Y = -88.78 .. -87.62` (`D = 1.16 m`) | `0.0 .. 4.06 m` | `0°` vertical | `60 mm` shadow reveal seam from navy block; `14 mm` chamfers on all exposed vertical/top arrises; subtle `100 mm` dark plinth base. |
| **White Fin 2** (`stone_light`) | `X = 33.20 .. 33.94` (`W = 0.74 m`) | `Y = -88.74 .. -87.64` (`D = 1.10 m`, stepped back `40 mm` in Y!) | `0.0 .. 3.90 m` | `0°` vertical | `60 mm` reveal seam from Fin 1; crisp stepped height drop (`-0.16 m`). |
| **White Fin 3** (`stone_light`) | `X = 34.00 .. 34.72` (`W = 0.72 m`) | `Y = -88.70 .. -87.66` (`D = 1.04 m`, stepped back `40 mm`!) | `0.0 .. 3.70 m` | `0°` vertical | `60 mm` reveal seam from Fin 2; crisp stepped height drop (`-0.20 m`). |
| **White Fin 4 (Tilted Bookend)** (`stone_light`) | Bottom `X = 34.80 .. 35.42` (`W = 0.62 m`), top shifted east `+0.65 m` (`X = 35.45 .. 36.05`) | `Y = -88.66 .. -87.68` (`D = 0.98 m`) | `0.0 .. 3.22 m` | **`+11.5°` East** (`sheared trapezoid profile`, **flat base flush at `Z = 0.0`!**) | Bookends the tilted west drum symmetrically; **zero buried corners** below `Z = 0.0`; `14 mm` chamfers + clean flat/perpendicular top cap. |

- **Fence Tie-In Fix (`environment.py:855`)**: Start the south-east brick perimeter fence run at **`X = 36.20 m`** (currently `35.80 m`, clipping into Fin 4!) so the fence terminates cleanly behind/east of Fin 4's base.

### 2.4 Front Shrub Planter Box & Subtle Ground Uplights (`main_gate_dusk.jpg`)
- **Curb**: Replace raw green box (`environment.py:771`) with chamfered dark-granite planter curb (`mats["concrete_dark"]` or `pebble_dark`), wrapping the **entire sign wall base from west drum (`X = 8.4`) to tilted Fin 4 (`X = 36.0`)**, front band `Y = -89.82 .. -88.65 m`:
  - Curb walls `0.15 m` thick × **`0.22 m` tall** (`10 mm` top bevels, mitered corners, expansion joints every `2.0 m`).
  - Recessed dark soil bed at `Z = 0.14 m`.
- **Foliage**: Populate using `_place_shrub_bed` (instanced CC0 alpha-cutout `shrub_01/02` trimmed low to **`0.42–0.56 m` max height** — never rising past `Z = 0.62 m` so `LUSHAN MEIXIHU...` stays 100% legible!).
- **Dusk Sign Grazing Lights**: Tuck `5` low-profile dark-metal linear grazing fixtures (`0.55 × 0.08 × 0.05 m`, `lamp_led_warm` lens) inside the planter bed at `Y = -89.20 m`, evenly spaced (`X = 12.5, 16.5, 20.5, 24.5, 28.5`), aimed up onto the calligraphy face.

---

## 3. Element 2 — Open U-Shaped White Concrete Guard Booth & Pedestrian Turnstiles

**Photo Evidence**: `supp_15.png`, `main_gate_day.jpg`.  
**Legacy Defects (`r6_gate_guard_fins.png`)**: Slab-and-pier `add_box` stacking with zero drip edge, flat blue glass box stuck onto a solid box with zero interior depth, unframed double-box corner plaque, stubby brick-shaped turnstiles — **AND turnstile #3 at `X = -9.85` collides straight into the retractable X-lattice electric gate starting at `X = -11.1`!**

### 3.1 Open U-Frame White Concrete Canopy, Parapet & Piers (`COLLIDE_GATE_AND_FENCE`)
- **Footprint (`campus-layout.json`)**: `guardBoothCenter = [-15.8, -86.2]`, `guardBoothSize = [7.0, 4.4, 3.4]` (`X = -19.30 .. -12.30`, `Y = -88.40 .. -84.00`, `Z = 0.0 .. 3.40`).
- **Open U-Shaped Plan**:
  - **West/Left Duty Office Volume**: `X = -19.30 .. -14.80` (`4.50 m` wide), recessed back from the front overhang to **`Y = -87.65 .. -84.00`** (`3.65 m` deep, creating a `0.75 m` shadowed front porch!). Left (west) exterior wall stays crisp white architectural concrete with subtle horizontal formwork tie-rod seams (`2.20 m` panel grid) and `120 mm` recessed dark granite plinth (`Z = 0.0 .. 0.12 m`).
  - **East/Right Open Pedestrian Pass-Through Bay**: **`1.94 m` clear width** (`X = -14.80` office east wall to **`X = -12.86`** SE/NE pier inner face), `Y = -88.40 .. -84.00`, **fully open front-to-back** beneath the canopy!
  - **East Corner Piers (`SE` & `NE`)**: `0.56 × 0.56 m` (`X = -12.86 .. -12.30`, `Y = -88.40 .. -87.84` and `-84.56 .. -84.00`), full height `Z = 0.0 .. 3.32 m`, `14 mm` vertical edge chamfers, `120 mm` recessed dark-granite plinth base collar (`Z = 0.0 .. 0.12 m`, `15 mm` chamfered lip).
  - **West Corner Pier Accent**: Match `0.48 m` wide side-wall return pilaster framing the west porch edge (`X = -19.30 .. -18.82`, `Y = -88.40 .. -87.65`), matching `supp_15.png`'s crisp deep white architectural frame!
- **Canopy Fascia, Drip Groove (`滴水线`) & Recessed Roof Parapet**:
  - **Fascia Slab**: Overhangs **`0.28 m`** beyond pier faces on all 4 sides (`X = -19.58 .. -12.02`, `Y = -88.68 .. -83.72`), **`0.36 m` thick** (`Z = 3.32 .. 3.68 m`), **`14 mm` top & bottom chamfered outer arrises**.
  - **Underside Drip Groove (`滴水线`)**: Continuous mitered perimeter recess (`16 mm` wide × `12 mm` deep) set **`28 mm` inward** from all 4 outer fascia edges on the soffit (`Z = 3.32 .. 3.332 m`).
  - **Recessed Roof Parapet & Coping**: Parapet rises **`0.36 m`** (`Z = 3.68 .. 4.04 m`, wall thickness `0.26 m` around perimeter), topped by **`0.32 m` wide × `0.06 m` thick chamfered sloped coping flashing** (`5°` inward slope, `6 mm` bevel). Recessed dark EPDM/concrete roof membrane at `Z = 3.64 m` (`mats["concrete_dark"]`), keeping rooftop CC0 split AC unit (`exterior_aircon_unit`) mounted on **twin `80 mm` raised concrete damper pads** (no standing-water contact!).
  - **Soffit Recessed Downlights (`Z = 3.32 m`)**: `4` circular beveled white trim housings (`Ø 160 mm × 10 mm` lip + recessed `Ø 115 mm` `lamp_led_warm` diffuser): `2` centered in the east pedestrian bay (`X = -13.83, Y = -87.1, -85.1`), `2` over the south porch overhang (`X = -17.8, -15.8, Y = -88.02`).
  - **CCTV Bracket**: Mount existing `security_camera_01` cleanly under the SE fascia corner (`X = -12.58, Y = -88.42, Z = 3.28 m`) via an L-plate so it never floats.

### 3.2 Duty Office Recessed Aluminum Storefront Glazing & Interior Depth (`supp_15.png`)
- **Opening on South Office Face (`Y = -87.65 m`)**: `X = -18.52 .. -15.16` (`3.36 m` wide) × `Z = 0.24 .. 2.86 m` (`2.62 m` tall).
- **True `180 mm` Masonry Reveal**: Punch real wall opening returning inward from `Y = -87.65` to `-87.47 m`, `10 mm` chamfered concrete jamb/head edges + `50 mm` overhanging sloped dark-granite sill (`Z = 0.20 .. 0.24 m`).
- **Dark-Charcoal Aluminum Frame & Mullions (`mats["metal_dark"]`)**:
  - Perimeter frame: `55 mm` face × `75 mm` deep (`4 mm` bevel), recessed `110 mm` inside outer fascia face.
  - **`2` Vertical Mullions** (`X = -17.40, -16.28`, `56 × 80 mm`) + **`1` Horizontal Transom** (`Z = 2.12 m`, `56 × 78 mm`), splitting glazing into 3 tall vertical bays + 3 upper transom lites.
  - **Sliding Guard Service Window**: Center bay (`X = -17.38 .. -16.30`, `Z = 1.00 .. 1.92 m`) carries a stepped inner sliding sash (`18 mm` setback) + subtle brushed-steel exterior pass-through tray shelf (`0.88 × 0.22 × 0.025 m` at `Z = 0.98 m`, chamfered front edge).
- **Interior Depth Room Backing** (behind glass plane at `Y = -87.49 m`):
  - Enclosed interior cavity `1.80 m` deep (`Y = -87.49 .. -85.69 m`, matte light-grey back wall, dark floor/ceiling), interior security desk counter (`Z = 0.86 m`, dark laminate top), and `1` ceiling LED tube (`Z = 2.82 m`) so dusk & close-up views reveal genuine depth instead of an opaque blue sticker!

### 3.3 Vertical Black-Gold Corner Plaque (`supp_15.png`)
- **Location**: Centered on **front-right (SE) pier south face** (`X = -12.58 m`, `Y = -88.40 m`, `Z = 0.82 .. 2.70 m`).
- **Exact Hardware Assembly**:
  - `4` cylindrical brushed-stainless standoffs (`Ø 24 mm × 32 mm` deep, `X = -12.58 ± 0.13`, `Z = 0.96, 2.56`), spanning flush from pier face `-88.40` to plaque back `-88.432`.
  - Beveled matte-black lacquered metal plate: **`0.36 m` W × `1.88 m` H × `0.020 m` thick** (`Y = -88.432 .. -88.452`, `4 mm` front edge chamfers, `mats["couplet_black"]`).
  - Recessed champagne-gold inner border (`0.29 × 1.81 m`, `12 mm` wide hairline bevel strip `2 mm` proud at `Y = -88.454`, `mats["int_brass"]`), framing a crisp dark crest circle + gold vertical text accent strip (`zero flat intersecting box Z-fighting!`).

### 3.4 Three Stainless Pedestrian Facial-Recognition Turnstiles (`INST_TURNSTILE_UNIT`, `supp_15.png`)
- **Collision-Free Placement Fix**: Legacy code placed turnstiles at `X = -11.65, -10.75, -9.85`, **slamming Turnstile #3 directly into the electric gate starting at `-11.1`!** Move all 3 turnstiles **inside the guard booth's open east pedestrian bay** (`Y = -86.20 m`, centered under the soffit, matching `supp_15.png`!):
  - Clear bay width: `X = -14.80` (office east wall) to `-12.86` (SE/NE pier west face) = **`1.94 m`**.
  - `3` pedestals (`0.16 m` wide each) centered at **`X = -14.66, -13.83, -13.00`** → creates **`2` clear `0.67 m` wide real-world speed-gate lanes** (zero overlap with piers OR retractable gate!).
- **Detailed Shared Master (`INST_TURNSTILE_UNIT`, ~260–340 tris × 3 instances)**:
  - **Body**: **`0.16 m` W × `1.36 m` D × `0.98 m` H**, brushed stainless steel (`mats["int_steel"]`), stadium/rounded-end front & rear noses (`80 mm` radius with `8` bevel facets or `35 mm` double-chamfer), `10 mm` top/side chamfers, recessed **`40 mm` dark plinth kick** (`Z = 0.0 .. 0.04 m`).
  - **Chamfered Top Cap Deck**: `32 mm` dark tempered-glass card-reader cap (`mats["metal_dark"]`, `6 mm` bevel, `Z = 0.96 .. 0.992 m`) + flush green/blue LED status arrow recess (`80 × 12 mm`).
  - **Dual Wing Barrier Gates**: `12 mm` thick tinted acrylic panels (`mats["glass_rail"]`, `0.26 m` protrusion into lanes with chamfered upper corner, `Z = 0.24 .. 0.88 m`), set partially retracted/open to read clearly as an active pass-through gate.
  - **Angled Facial-Recognition Screen Stalk**: Rising from south top end (`local y = -0.40 m`), brushed steel stalk (`Ø 34 mm × 0.25 m` tall, angled `15°` back) carrying beveled **`0.14 × 0.028 × 0.23 m`** terminal tablet (`metal_dark` bezel, recessed subtle luminous blue screen `int_daylight_win`, tiny upper camera lens boss).

---

## 4. Element 3 — Retractable X-Lattice Electric Gate & Entrance Bollards

**Photo Evidence**: `supp_14.png`, `supp_15.png`.  
**Legacy Defects (`p7_gate_b6_glass.png`, `r6_gate_guard_fins.png`)**: Flat floating plank Xs with **no drive motor cabinet**, **no LED ticker**, **no wheels**, **no floor guide track**, **no double-pillar tapered upright arches**, sparse `1.45 m` pitch (`~40°` stretched Xs), and **no flanking entrance bollards**.

### 4.1 Drive Motor Head Cabinet (`机头`, `COLLIDE_GATE_AND_FENCE`)
- **Position**: West end of main gate opening, centered at **`X = -11.05 m, Y = -90.00 m`** (clears guard booth SE pier `-12.30` and frames the start of the X-lattice at `X = -10.45 m` — zero overlap with turnstiles!).
- **Dimensions**: **`0.78 m` W × `0.62 m` D × `1.82 m` H** (brushed stainless `mats["int_steel"]`, `18 mm` chamfered vertical/top corners, dark-charcoal lower skirt panel + recessed side louver vents).
- **Glowing Red LED Ticker Bar**: Recessed `15 mm` into south (and north) upper fascia (`Z = 1.44 .. 1.66 m`, `0.64 × 0.20 m` dark smoked acrylic bezel housing a bright red LED ticker strip: `emission = (1.0, 0.14, 0.08)`, `emission_strength = 1.6`, zero floating box).
- **Drive Base Wheels & Top Warning Beacon**: `4` rubber-treaded steel-hub wheels (`Ø 180 mm × 55 mm`, `mats["bike_rubber"]` / `int_steel`) seated dead-flush on `Z = 0.0`; small chamfered orange beacon cap (`Ø 70 mm × 75 mm`, `mats["rim_orange"]`) centered on top canopy.

### 4.2 Silver X-Lattice Upright Bays (`INST_GATE_UPRIGHT_BAY` — Non-Blocking Visuals!)
- **Span & Pitch**: **`X = -10.45 .. +8.85 m`** (`19.30 m` clear run, terminating `0.20 m` clear of tilted west drum base!). Divide into **`20` crisp dense bays** → **`g_step = 0.965 m` pitch** (`~56°` steep diamond X-angles matching **`supp_14.png`** instead of sparse stretched `40°` legacy Xs!).
- **Exact Upright Arch Profile (per `supp_14.png`)**:
  - **Twin Tapered Silver Aluminum Struts**: Front (`y = fy - 0.28`) & rear (`y = fy + 0.28`) **beveled octagonal/tubular silver uprights (`48 × 52 mm`)** tapering smoothly inward toward the crown (`y = fy ± 0.21` at `Z = 1.70 m`), linked by `2` horizontal collar crossbars (`Z = 0.28, 1.68 m`) and a sleek chamfered crown cap!
  - **Base Cast-Aluminum Wheel Forks & Rubber Guide Wheels (`supp_14.png` bottom)**: Each strut terminates in a chamfered fork bracket (`0.12 × 0.09 × 0.14 m`) cradling a **`Ø 125 mm × 38 mm` black rubber guide wheel with bright silver hub** resting dead-flush on `Z = 0.0`!
  - **Orange Top Reflector Caps (`supp_14.png`!)**: Chamfered **`0.125 × 0.13 × 0.075 m` amber-orange reflector blocks** (`mats["rim_orange"]`, `roughness = 0.25`) crowning every front & rear upright strut top (`Z = 1.70 .. 1.775 m`)!
- **Double-Row Scissor X-Lattice (`supp_14.png`!)**:
  - **Both** front (`y = fy - 0.22`) AND rear (`y = fy + 0.22`) parallel scissor lattices!
  - `3` stacked vertical diamond tiers (or continuous 2-crossing full-height diagonal weave per bay: `Z = 0.22 .. 1.62 m`, `38 × 24 mm` chamfered aluminum tubular bars — never razor-thin planks!).
  - **`Ø 18 mm` dark rivet pivot caps** at scissor intersections for authentic hardware silhouette under Cycles close-up.
  - **Tri Budget**: `~220` tris per bay master × `20` instances = `~4,400` expanded tris (`~220` unique tris!).
- **KEEP NON-BLOCKING**: Tag as `INST_GATE_LATTICE` (not `COLLIDE_*`) so players retain free walk-in/walk-out access between `gate_front` and `spawn`.

### 4.3 Floor Guide Track & Flanking Anti-Ram Bollards (`COLLIDE_GATE_AND_FENCE`)
- **Floor Guide Track**: Two narrow flush chamfered dark-steel/stainless guide rails (`45 mm` wide × `18 mm` proud trapezoidal profile, `X = -11.40 .. +8.95 m` at `Y = fy ± 0.18 m`), seated flat on plaza/road plane (`Z = 0.048 m`) with `8 mm` angled side ramps (never a thick curb!).
- **Flanking Anti-Ram Bollards (`4` units, `Ø 220 mm × 0.85 m` tall)**:
  - Brushed stainless cylinder (`16` segments, `14 mm` chamfered top dome/bevel), **`2` recessed dark/reflective hazard bands** (`28 mm` tall at `Z = 0.60, 0.72 m`), flush bolted circular base flange (`Ø 290 mm × 22 mm`, `4` bolt heads).
  - Exact positions (100% clear of vehicle lane `-10.5 .. +8.9` and pedestrian gate aisle!):
    - Guard booth SW & SE apron flanks: `(-15.30, -89.45)` and `(-12.35, -89.45)`.
    - Drive-head outer flank & west sign-drum apron flank: `(-11.75, -91.10)` and `(9.55, -91.00)`.

---

## 5. Element 4 — Main Reflecting Pool & 16 Machined Fountain Nozzles

**Photo Evidence**: `teaching_wings_pond_dusk.jpg`, `supp_15.png`, `supp_02.gif` (`f_018.png`), `aerial_topdown.jpg`.  
**Legacy Defects (`r6_pond_boulder.png`, `p7_dusk_pond.png`, `p9_gate_fountain_fx.png`)**: Un-beveled 4-box coping with zero expansion joints or overhanging lip; exposed bare rectangular LED strips sitting on top of the water edge; **16 giant white marshmallow toadstools** (`Ø 150 mm` cylinders + solid `icosphere` mist hats!); dark basin floor risk if lowered below the plaza connector slab (`z_top = +0.048 m`!).

### 5.1 Flush Low Dark-Basalt Coping Profile & Cove LED (`COLLIDE_POND_RIM`)
- **Pool Envelope (Locked)**: Inner water edge `X = -4.50 .. +7.50 m` (`12.0 m`), `Y = -73.50 .. -54.50 m` (`19.0 m`). Water plane `WATER_REFLECTING_POND` stays at **`Z = +0.090 m`**.
- **Low Flush Coping Dimensions (S, E, W sides; N edge connects into Element 5 curved band!)**:
  - Top elevation: **`Z = +0.140 m`** (`~88 mm` sleek low architectural step above surrounding `+0.052 m` plaza paving — matching `supp_15.png`!).
  - Width: **`0.42 m`** (outer vertical face at `±6.42 m` from center, **overhanging inner bullnose lip** projecting `40 mm` inward to `±5.96 m` over inner basin wall at `±6.00 m`!).
  - **Extruded Cross-Section Profile (mitered corners)**:
    - Outer face vertical `Z = 0.04 .. 0.132 m` with **`8 mm` chamfered top-outer edge**.
    - Top tread gently slopes **`1.5°` outward** (`Z = 0.142 m` inner → `0.132 m` outer).
    - Inner overhanging nose `52 mm` thick (`Z = 0.088 .. 0.140 m`, `10 mm` top & bottom bevels) casting a crisp dark shadow line onto the water!
  - **Dark-Basalt Expansion Joints (`分缝`)**: Segment coping into **`~1.20 m` modular stone slabs** (`10` along S edge, `16` along E & W edges) separated by **`10 mm` wide × `8 mm` deep recessed dark joints** (visible clearly in `supp_02.gif f_000/f_012`!).
  - **Hidden Linear Warm LED Cove Channel (All 3 straight sides + N curve return)**: Tucked **underneath** the `40 mm` overhanging bullnose lip (`Z = 0.094 .. 0.110 m`, inset `26 mm` against the wet inner wall), `16 mm` tall continuous `lamp_led_warm` recessed diffuser — invisible from high daytime angles, grazing the dark ripples with warm golden light at dusk!
- **Wet Inner Basalt Wall & Slate Floor (Zero Plaza Z-Fighting!)**:
  - **CRITICAL Plaza Overlap Check**: `environment.py:331` places a solid plaza slab (`X = -12..24, Y = -76..-50, z_top = +0.048 m`). Do **not** drop the basin floor below `+0.048 m` unless splitting/cutting the plaza slab around the pool!
  - Safe zero-edit solution (recommended): Wet inner basalt wall (`Z = 0.048 .. 0.096 m`, low roughness `~0.24` glossy wet basalt variant) + **dark slate basin floor slab top at `Z = +0.058 m`** (`10 mm` above plaza, `32 mm` below water `0.090 m`). Zero z-fighting, deep dark reflecting look via dark basalt albedo + water shader! (Optional polish: cut opening in `mb_gnd` plaza slab so basin drops to `Z = -0.06 m` if true refraction depth is desired.)

### 5.2 16 Delicate Low-Profile Machined Stainless Fountain Nozzles (`INST_FOUNTAIN_NOZZLE`)
- **Exact Grid (`4 × 4`)**: `ix in (-3.6, -1.2, 1.2, 3.6)`, `iy in (-6.4, -2.15, 2.15, 6.4)` relative to pool center `[1.5, -64.0]`.
- **Replace Toadstools & Solid Icosphere Hats Completely!** Build 1 clean shared lathe/beveled master (~`140–180` tris × `16` = `~2,600` expanded tris):
  1. **Submerged Bolted Base Flange (`mats["int_steel"]`)**: `Ø 116 mm` (`r = 0.058 m`) × `10 mm` thick (`Z = 0.058 .. 0.068 m`), `4` hex bolt bosses (`Ø 9 mm × 5 mm` at `r = 0.044 m`).
  2. **Low-Profile Tapered Bezel & Underwater LED Ring**: Dark anodized brass/stainless housing (`Ø 88 mm` base → `Ø 68 mm` top, `Z = 0.068 .. 0.086 m`), framing a **thin recessed warm-white circular LED ring (`r_in = 0.022 m, r_out = 0.032 m`, `Z = 0.086 m`, `mats["lamp_led_warm"]`)** submerged `4 mm` beneath the `0.090 m` water surface so dusk renders show **16 crisp pinpoint glowing stars** matching `teaching_wings_pond_dusk.jpg`!
  3. **Precision Stainless Micro-Nozzle Tip**: Slender tapered barrel **`Ø 28 mm` base → `Ø 16 mm` top** (`Z = 0.068 .. 0.112 m`, barely **`22 mm` crisp steel** above waterline!) with recessed **`Ø 9 mm` dark bore aperture** on top. **NO baked opaque `icosphere` mist blobs!** Leave daytime water mist strictly to `ambientFx.ts`'s live particle emitters.

---

## 6. Element 5 — Curved North Retaining Band, Walkway Curb & Motto Granite Boulder

**Photo Evidence**: `supp_02.gif` (`f_000.png`, `f_012.png`, `f_018.png`), `aerial_topdown.jpg`, `teaching_wings_pond_dusk.jpg`.  
**Legacy Defects (`p7_boulder_closeup.png`, `r6_pond_boulder.png`)**: `9` disconnected rotated boxes creating a sawtooth staircase curve; curved curb jammed right onto the same line as the dark band (losing the layered photo terrace!); potato-blob multi-icosphere rock clipped flat with pastel-blue `motto_ink` text where right-edge glyph `心` floats away from the curved rock face.

### 6.1 Layered Smooth North Bank Architecture (`supp_02.gif f_000.png, f_012.png`)
Inspect `supp_02.gif f_000.png` carefully — there are **3 distinct horizontal architectural layers** stepping from the water to the motto boulder:

| Layer | Position (World Y / Z) | Material & Profile | Architectural Intent |
|---|---|---|---|
| **A. Smooth Curved Dark-Basalt Water-Edge Band** (`COLLIDE_POND_RIM` north edge replacement) | `X = -4.50 .. +7.50 m` (`12.0 m` span). Plan arch: **`y_inner(t) = -54.50 + sin(t·π) · 0.42`**, peaking slightly north at center! Top height arches smoothly from **`Z = 0.140 m`** (flush with E/W coping corners) up to **`Z = 0.280 m`** at center (`t = 0.5`)! | **Single continuous `32`-segment swept curve** (zero rotated box chunks!). Vertical wet dark-basalt ashlar face (`roughness ~0.24`, vertical recessed joint lines every `~1.0 m`), topped by an **overhanging `40 mm` beveled pale-stone arch cap (`46 mm` thick, `8 mm` chamfers, `mats["stone_light"]`)** matching the unmistakable crisp curved white lip in `supp_02.gif f_000.png`! | Replaces the jagged `9`-box sawtooth edge; meets E/W straight copings cleanly at `Z = 0.140 m`. |
| **B. Pale-Grey Stone Curved Walkway Terrace** | `X = -4.92 .. +7.92 m`, `Y` from Layer A rear face (`-54.22 .. -53.80`) back to Layer C (`-52.98 m`), top at **`Z = +0.140 m`** (connecting seamlessly down/flush with E/W plaza walkways!) | `mats["stone_light"]` or `paving_courtyard` (`tile = 3.5 m`). Clean curved south border matching Layer A spline — zero z-fighting with Layer A or plaza slab (`0.048 m`). | Restores the broad bright pedestrian terrace separating water arch from boulder curb in `supp_02.gif f_000.png`! |
| **C. Straight Pale-Granite Lawn Retaining Curb** | **`X = -4.92 .. +7.92 m`**, `Y = -52.98 .. -52.76 m` (`0.22 m` thick), **`Z = +0.05 .. +0.34 m`** (rising `0.20 m` above Terrace B!). | Straight architectural concrete/granite curb (`mats["stone_light"]`), `10 mm` chamfered top front/rear edges, subtle expansion joints every `1.50 m`. Retains the gently sloped green lawn berm (`Z = 0.34 m` front → `0.42 m` behind boulder, `Y = -52.76 .. -50.45 m`, keeping `ROAD_MAIN_SPINE` open to the flanks/north!). | Matches the crisp straight pale retaining wall behind the arched water band in `supp_02.gif f_000.png` & `f_012.png`! |

### 6.2 Silver-Grey Sculpted Granite Monolith (`MOTTO_BOULDER`, `COLLIDE_CAMPUS_PROPS`)
- **Anchor & Scale**: Center **`[1.5, -51.8]`** (`campus-layout.json`). Embed base cleanly **`80 mm` below the lawn mound** (`Z_base = 0.24 m`, zero floating bottom shadow gap!).
- **Overall Envelope**: Width **`~8.0 m`** (`X = -2.5 .. +5.5`), depth **`~2.3 m`**, peak height **`~2.68 m`** above ground (`~2.34 m` above `0.34 m` lawn curb — matching `~3.4:1` wide noble proportion in `supp_02.gif f_012.png`).
- **Unified Ridge Silhouette (No Overlapping Icosphere Puffs)**:
  - Build as a **single unified subdivided sculpted mesh (`~1,200–1,800` tris)** sculpted with multi-octave **ridged FBM noise** + crisp diagonal rock cleavage planes rather than 5 intersecting spheres.
  - Asymmetric craggy crest peaking **slightly east of center (`X ≈ 1.8 .. 2.2 m`)**, tapering steeply on the left (west) shoulder and stepping gently down via a secondary rocky buttress on the right (east) shoulder (`supp_02.gif f_012.png`).
  - Gently cleave the south inscription zone (`X = -1.4 .. +4.4, Z = 0.9 .. 2.0 m`, soft planar blend around `Y ≈ -52.86` — **never a razor vertical box cut!**).
- **Foliated Granite Material**: High-contrast **silver-grey gneiss/granite** (`rock_grey` PBR tightened to `tile ≈ 1.9 m`, cool light-quartz highlights + charcoal wavy foliation veins, `roughness ~0.80`) matching the dramatic natural stone veining of `supp_02.gif f_012.png`.

### 6.3 3D Beveled Cobalt Calligraphy `学会生存 学会关心` (`DECOR_MOTTO_TEXT`)
- **Exact Text & Font**: **`学会生存  学会关心`** (`2`-space central pause), authentic `STXINGKA.TTF` running-script (`Xingkai`).
- **Placement & Scale**: Centered at `X = 1.50 m`, baseline center raised to **`Z = 1.48 m`** (`size = 0.78 m`, `space_character = 1.05`, centered cleanly above the `0.34 m` lawn curb and well below the craggy peak).
- **Extrusion & Bevel**: **`extrude = 0.048 m`**, **`bevel_depth = 0.010 m`**, **`bevel_resolution = 2`**, `resolution_u = 4`.
- **Zero-Float Rock Surface Seating**: Project **each individual character's bounding center** backward onto the actual cleaved boulder surface mesh (`ray_cast` or analytical `Y_rock(x, z)`) and embed each character's back face **`20 mm` INTO the rock** so outer strokes (`学` on west, `心` on east) NEVER float off the curving flank like `p7_boulder_closeup.png`!
- **Cobalt Enamel Ink Material (`motto_ink`)**: Deepen from washed-out pastel blue `(0.05, 0.22, 0.56)` to rich saturated **cobalt royal blue** (linear **`(0.018, 0.10, 0.44)`**, `roughness = 0.28`, `metallic = 0.08`) matching **`supp_02.gif f_012.png`**!

### 6.4 Subtle In-Ground Stone Uplights (`INST_ROCK_UPLIGHT` / `DECOR_CAMPUS_PROPS`)
- Place **`3` flush low-profile angled hood uplights** inside the grass mound `0.95 m` south of the inscription (`X = -0.60, 1.50, 3.60`, `Y = -52.52`, `Z = 0.34 m`, height `≤ 45 mm` above turf!):
  - Dark-stainless beveled cylindrical housing (`Ø 110 mm × 45 mm`, `mats["metal_dark"]`) with subtle north-angled recessed glare hood and warm-white lens (`mats["lamp_led_warm"]`). Zero visual obstruction to the calligraphy in daylight; grazes the 3D carved blue characters softly at dusk!

---

## 7. Anti-Blockiness (`去积木感`) Cycles Close-Up Self-Audit Checklist (13 Pass/Fail Checks)

Run Blender Cycles close-up renders after implementing the Module ① hotfix + Module ② and verify **all 13 checks PASS** before merging or exporting GLB:

### Module ① Hotfix Render (`v2_s2m1_cycles_b5_rail.png` re-render)
- [ ] **Check 0 (`b5_rail` — Open Continuous `2F–5F` Walkway)**: Looking obliquely down `B5` `2F–5F` gallery (`supp_16.png` angle), the red-brick piers are slim freestanding outer columns (`0.44 × 0.58 m`, `y0 - 1.38 .. y0 - 0.80`) with matching trimmed granite base collars (`0.49 × 0.63 m`). A **wide-open, uninterrupted `1.65 m` walkway** runs visibly past the columns across multiple bays with zero blocking walls or leftover `2.28 m` curb lips.

### Sign Wall, Drum & 4 Fins (`v2_s2m2_cycles_sign_wall.png` — oblique south-west & south-east views)
- [ ] **Check 1 (Sign Wall Coping, Drip Edge & Ashlar Seams)**: Sign wall coping overhangs `60 mm` with visible chamfered fascia, slight rearward slope, **crisp recessed underside drip groove shadow line**, and `6` aligned vertical stone panel reveals (`3.5 m` bays). Calligraphy sits flush on a `15 mm` proud chamfered stone fascia with zero `40 mm` hovering drop gap.
- [ ] **Check 2 (West Swept Stone Drum)**: Drum pillar tapers slightly wider toward the top (`r_bot = 0.92 → r_top = 1.10 m`), tilts west `~6.3°` with its **recessed dark plinth seated dead-flat on `Z = 0.0`**, shows vertical fluted/ashlar seams, and finishes with a chamfered stone cap rim (no bare raw cylinder cap).
- [ ] **Check 3 (Navy Block + 4 Stepped Fins + Fence Clear)**: Navy block steps `0.18 m` proud south of sign wall with recessed reveal groove & sloped chamfered top. All 4 white fins sit tightly clustered (`60 mm` shadow reveals) with clear stepped heights and slight Y-stagger; **Fin 4 tilts `+11.5°` east as a sheared trapezoid seated flat on `Z = 0.0`** (zero buried corners) and clears the south-east brick fence starting at `X = 36.20 m`.
- [ ] **Check 4 (Front Planter Curb & Low Shrubs)**: Chamfered dark-granite curb (`0.22 m` tall) wraps the full wall/drum/fin base with dark soil and instanced CC0 alpha-cutout shrubs (`≤ 0.58 m` tall). **`LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL` is 100% unobstructed.** Zero solid green box shrubs.

### Guard Booth & Turnstiles (`v2_s2m2_cycles_guard_booth.png` — oblique front-east plaza angle)
- [ ] **Check 5 (Guard Booth Overhang, Drip Groove & Roof Parapet)**: White concrete canopy fascia (`0.36 m` thick, `0.28 m` overhang) shows `14 mm` chamfers, a continuous recessed underside **drip groove (`滴水线`)**, `4` recessed soffit downlights, chamfered parapet coping flashing, and rooftop AC unit seated on raised concrete pads (zero floating CCTV camera).
- [ ] **Check 6 (Recessed Glazing, Service Window & Interior Depth)**: Duty office south glazing sits inside a real `180 mm` concrete reveal with dark-charcoal mullions, upper transom, stepped sliding service window + brushed-steel pass tray, and **visible dark interior room depth/counter** behind glass (zero flat blue sticker).
- [ ] **Check 7 (Vertical Black-Gold Corner Plaque Hardware)**: Plaque on SE pier (`0.36 × 1.88 m`) shows **4 cylindrical stainless standoffs**, chamfered matte-black body, recessed champagne-gold frame line, and zero Z-fighting against the pier face.
- [ ] **Check 8 (3 Turnstiles Inside Bay, Zero Gate Collision)**: All 3 brushed-stainless speed-gate pedestals sit cleanly inside the guard booth's open east bay (`X = -14.66, -13.83, -13.00`, `2` open `0.67 m` lanes) with chamfered top glass decks, dual acrylic swing wings, and angled facial-recognition screen stalks. **Zero overlap with piers or electric gate.**

### Retractable X-Lattice Gate & Bollards (`v2_s2m2_cycles_gate_lattice.png` — low eye-level close-up)
- [ ] **Check 9 (Drive Motor Head, Double-Row Scissor Arch & Wheels)**: West motor cabinet (`X = -11.05`) shows chamfered stainless body, glowing red LED ticker recess, orange top beacon, and grounded wheels. Dense **`20`-bay (`0.965 m` pitch, `~56°` steep diamond)** silver double-row X-lattice features **tapered twin-strut upright arches, orange top reflector caps, rivet pivot pins, and rubber guide wheels seated dead-flush on the flush steel floor track** (zero floating bars).
- [ ] **Check 10 (Flanking Anti-Ram Bollards & Walkability)**: 4 chamfered stainless bollards (`Ø 220 × 850 mm`, dual hazard bands, bolted base flanges) guard the pedestrian & drum flanks while leaving the center vehicle gate lane unobstructed & non-blocking for player entry.

### Reflecting Pool & Fountain Nozzles (`v2_s2m2_cycles_pond_nozzle.png` — low corner grazing dusk/day angle)
- [ ] **Check 11 (Basalt Coping, Under-Lip LED Cove & Low-Profile Nozzles)**: Low `0.14 m` dark-basalt coping shows beveled `40 mm` inner overhanging bullnose lip, crisp `10 mm` expansion joints every `1.20 m`, and hidden warm linear LED cove tucked **under** the lip (never exposed rectangles on top). All 16 nozzles read as **delicate `Ø 116 mm` bolted stainless flanges with `22 mm` exposed micro-nozzle tips + submerged pinpoint warm LED rings** — **zero oversized marshmallow/toadstool cylinders or baked `icosphere` mist blobs**, and zero basin floor z-fighting.

### Curved North Edge & Motto Boulder (`v2_s2m2_cycles_motto_boulder.png` — south-to-north low eye-level view)
- [ ] **Check 12 (Smooth Curved Band, Layered Curb & Rock-Seated Cobalt Calligraphy)**: North pool edge forms a **single smooth `32`-segment arched dark-basalt wet band** capped by an overhanging pale beveled arch lip (zero rotated-box sawtooth facets!), backed by the flat pale-stone walkway terrace and a **separate straight `0.34 m` granite lawn curb**. Motto boulder reads as a **unified veined silver-grey sculpted granite monolith** seated cleanly into turf with `3` flush hood uplights. **`学会生存 学会关心`** renders in deep saturated cobalt-blue 3D beveled Xingkai with **zero floating edge strokes (`学`/`心` embedded `20 mm` into the rock face)**.

---

## 8. Companion Render Cameras Suggested for Stage 2 Module ② Verification

| Output Filename | Camera Pos `(X, Y, Z)` Blender | Target `(X, Y, Z)` Blender | Verifies |
|---|---|---|---|
| `v2_s2m1_cycles_b5_rail.png` (re-render) | `(38.0, -40.8, 6.2)` | `(46.5, -37.2, 5.5)` | Check 0 (open continuous `2F–5F` walkway behind freestanding columns) |
| `v2_s2m2_cycles_sign_wall.png` | `(24.0, -96.5, 2.2)` | `(22.0, -88.2, 2.0)` | Checks 1–4 (wall coping/drip edge, drum taper, navy block + 4 fins incl. tilted #4, planter shrubs) |
| `v2_s2m2_cycles_guard_booth.png` | `(-9.5, -94.5, 1.9)` | `(-15.5, -86.2, 1.8)` | Checks 5–8 (U-frame drip edge, storefront glazing + interior, black-gold plaque, 3 turnstiles inside bay) |
| `v2_s2m2_cycles_gate_lattice.png` | `(-8.0, -93.8, 1.15)` | `(-9.2, -90.0, 0.9)` | Checks 9–10 (drive cabinet LED ticker, double-row `56°` scissor arches, wheels, floor track, bollards) |
| `v2_s2m2_cycles_pond_nozzle.png` | `(-3.2, -74.6, 0.65)` | `(0.2, -67.5, 0.12)` | Check 11 (basalt coping bullnose/joints, under-lip cove LED, delicate bolted micro-nozzles) |
| `v2_s2m2_cycles_motto_boulder.png` | `(1.5, -58.8, 1.35)` | `(1.5, -51.8, 1.25)` | Check 12 (smooth arched basalt band, straight curb, veined monolith, rock-seated cobalt text, uplights) |
