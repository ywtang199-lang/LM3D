#!/usr/bin/env python3
"""Curated read-only import of high-value A-tier campus reference photos from raw/ into references/.

Guarantees:
- 100% READ-ONLY on D:/lsmxh/raw (never modifies, moves, or deletes any raw file)
- Non-destructive on existing D:/lsmxh/references files (all new files use v2_<Pxxxxxx>_* naming)
- Detects real image format by magic/Pillow (fixes disguised .png-named JPEGs)
- Extracts final frame for architectural GIFs (e.g. P016269 gate+Lushan facade line art)
- Composites transparent LA/RGBA chart PNGs onto crisp white backgrounds
- Records complete provenance + SHA-256 in data/references-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
RAW_PACK = ROOT / "raw" / "校园建模参考素材"
REF_ROOT = ROOT / "references"
MANIFEST_PATH = ROOT / "data" / "references-manifest.json"

# (P-ID, target_subdir, slug, note, flags)
# flags: dict with optional "gif_last_frame": True, "white_bg": True, "has_people": True, "hd_upgrade_of": str
CURATED_WHITELIST: list[tuple[str, str, str, str, dict[str, Any]]] = [
    # ---- plans/ (Official maps, layouts, architectural line drawings & directory charts) ----
    ("P005765", "plans", "official_campus_map_1_to_8", "官方 1#-8# 校园总图（权威楼名与连廊关系）", {}),
    ("P022485", "plans", "official_campus_map_2026", "2026 版官方 1#-8# 校园总图复核", {}),
    ("P014879", "plans", "illustrated_campus_landmarks_map", "特长生手绘校园总图（鹿苑双亭/沁园/孔子像/麓辨楼/麓艺楼）", {}),
    ("P016269", "plans", "main_gate_lushan_elevation_lineart", "主校门+门卫室+书卷墙+麓山楼正立面建筑线稿（GIF末帧）", {"gif_last_frame": True}),
    ("P021432", "plans", "six_wings_perspective_lineart", "教学楼群六栋连排透视线稿", {}),
    ("P000332", "plans", "campus_overall_plan_alt", "校园整体平面参考图", {}),
    ("P005766", "plans", "luwen_lou_floor_guide", "3# 麓问楼平面/导览图", {}),
    ("P005767", "plans", "luxue_lou_floor_guide", "2# 麓学楼平面/导览图", {}),
    ("P000334", "plans", "luzhi_dorm_room_layout", "6# 麓知楼寝室房号平面图", {}),
    ("P017620", "plans", "campus_offices_directory_2025", "2025 校园处室楼层位置表", {}),
    ("P014878", "plans", "specialty_venues_directory", "校园场馆与测试场地分布表", {}),
    ("P015885", "plans", "campus_checkin_guide_chart", "新生报到路线与功能点表（证实麓行楼校园超市）", {"white_bg": True}),

    # ---- aerial/ (High-angle campus vistas, twilight overview & 4x HD upgrades) ----
    ("P012108", "aerial", "twilight_sports_field_overview", "蓝调夜景高位全景（操场/4篮球场/泛光灯/膜棚看台）", {}),
    ("P010482", "aerial", "campus_high_angle_day", "晴朗高位校园全景", {}),
    ("P022468", "aerial", "campus_overview_cover_hd", "校园高位全景（修正伪png后缀为jpg）", {}),
    ("P004301", "aerial", "campus_aerial_angle", "校园高位斜拍全景", {}),
    ("P000151", "aerial", "campus_brochure_collage_4x", "校园宣传拼图 4x 高清原图", {"hd_upgrade_of": "aerial/campus_brochure_collage.webp"}),
    ("P023360", "aerial", "nw_wall_and_rear_annex_frame", "西北围墙外与看台后红砖副楼参考（GIF末帧）", {"gif_last_frame": True}),

    # ---- buildings/ (Facades, official plaques, corridors, skybridges & gates) ----
    ("P011351", "buildings", "luxing_lou_gym_plaque_proof", "7# 麓行楼（体育馆·食堂）蓝竖牌实证", {"has_people": True}),
    ("P006618", "buildings", "luxue_lou_plaque_snow", "2# 麓学楼雪景与蓝竖牌", {}),
    ("P007548", "buildings", "luwen_lou_plaque_and_top", "3# 麓问楼顶部架空与蓝竖牌", {}),
    ("P015894", "buildings", "bldg3_luwen_lou_sign", "3栋麓问楼楼牌实证", {}),
    ("P015895", "buildings", "bldg4_lusi_lou_sign", "4栋麓思楼楼牌实证", {}),
    ("P011614", "buildings", "luyi_lou_art_plaque", "8# 麓艺楼蓝竖牌实证", {}),
    ("P015429", "buildings", "teaching_wing_night_corridors_a", "夜间亮灯 5 层教学楼外廊立面 A", {}),
    ("P015498", "buildings", "teaching_wing_night_corridors_b", "夜间亮灯 5 层教学楼外廊立面 B", {}),
    ("P012105", "buildings", "teaching_roof_windows_sunset", "夕阳红砖教学楼顶与窗列", {}),
    ("P003536", "buildings", "teaching_facade_sunset_4x", "教学楼夕阳外立面 4x 高清升级", {"hd_upgrade_of": "buildings/teaching_facade_sunset.webp"}),
    ("P003563", "buildings", "corridor_pergola_walkway_4x", "红砖连廊步道 4x 高清升级", {"hd_upgrade_of": "buildings/corridor_pergola_walkway.webp"}),
    ("P020224", "buildings", "east_brick_corridor_red_grille", "空场红砖东连廊与红色格栅吊顶", {}),
    ("P015915", "buildings", "steel_column_dark_canopy_corridor", "灰圆钢柱深色顶第二类连廊", {}),
    ("P021792", "buildings", "elevated_brick_skybridge", "架空红砖栏杆人行天桥", {}),
    ("P005516", "buildings", "back_gate_brick_booth_a", "北门红砖门卫室与闸机 A", {}),
    ("P007109", "buildings", "back_gate_brick_booth_b", "北门红砖门卫室与闸机 B", {}),
    ("P022479", "buildings", "main_gate_sign_wall_clear_day", "南主校门校名墙晴天完整原图", {}),
    ("P006614", "buildings", "main_gate_sign_wall_snow", "南主校门雪景立面", {}),
    ("P014968", "buildings", "double_height_lobby_led", "空场挑高大堂与大屏", {}),
    ("P013882", "buildings", "stairwell_structure_a", "教学楼楼梯间结构 A", {}),
    ("P013886", "buildings", "stairwell_structure_b", "教学楼楼梯间结构 B", {}),

    # ---- interiors/ (Empty high-craft rooms: library, theater, 301 hall, canteen, gym, dorm, shops, labs) ----
    ("P014657", "interiors", "library_curved_shelves_empty", "图书馆空场全景（白弧形书架+S形阅读岛）", {}),
    ("P014658", "interiors", "luyi_theater_auditorium_empty", "麓艺楼剧场舞台反拍全空座区", {}),
    ("P015372", "interiors", "luyi_theater_side_angle", "麓艺楼剧场侧视角度", {}),
    ("P016853", "interiors", "lushan_301_lecture_hall_a", "麓山楼 301 报告厅 A（金格栅声学墙）", {}),
    ("P017036", "interiors", "lushan_301_lecture_hall_b", "麓山楼 301 报告厅 B", {}),
    ("P014766", "interiors", "lushan_301_lecture_hall_c", "麓山楼 301 报告厅 C", {}),
    ("P014870", "interiors", "lushan_301_lecture_hall_d", "麓山楼 301 报告厅 D（几何黑白吊顶）", {}),
    ("P014668", "interiors", "canteen_dining_hall_empty_a", "麓行楼 1F 食堂空场 A", {}),
    ("P015170", "interiors", "canteen_dining_hall_empty_b", "麓行楼 1F 食堂空场 B", {}),
    ("P015172", "interiors", "canteen_dining_hall_empty_c", "麓行楼 1F 食堂空场 C", {}),
    ("P015161", "interiors", "canteen_handwash_sinks", "食堂洗手槽区细节", {}),
    ("P015678", "interiors", "luxing_gym_court_a", "麓行楼 2F 室内体育馆 A", {}),
    ("P017594", "interiors", "luxing_gym_court_b", "麓行楼 2F 室内体育馆 B", {}),
    ("P015106", "interiors", "luxing_badminton_hall_a", "体育馆绿胶羽毛球区 A", {}),
    ("P024083", "interiors", "luxing_badminton_hall_b", "体育馆绿胶羽毛球区 B", {}),
    ("P015271", "interiors", "luzhi_dorm_empty_a", "麓知楼学生寝室空房 A", {}),
    ("P015272", "interiors", "luzhi_dorm_empty_b", "麓知楼学生寝室空房 B", {}),
    ("P004403", "interiors", "luzhi_dorm_empty_c", "麓知楼学生寝室空房 C", {}),
    ("P004521", "interiors", "luzhi_dorm_empty_d", "麓知楼学生寝室空房 D", {}),
    ("P000486", "interiors", "luzhi_dorm_bunk_detail", "麓知楼寝室床柜细节", {}),
    ("P015239", "interiors", "luzhi_dorm_shower_room", "麓知楼宿舍淋浴间", {}),
    ("P015275", "interiors", "luzhi_dorm_washbasins", "麓知楼宿舍双台盆", {}),
    ("P015242", "interiors", "luzhi_dorm_corridor", "麓知楼宿舍长廊", {}),
    ("P015247", "interiors", "campus_supermarket_empty", "麓行楼空场校园超市", {}),
    ("P015251", "interiors", "campus_bakery_exterior", "校园烘焙坊入口立面", {}),
    ("P015252", "interiors", "campus_bakery_interior", "校园烘焙坊内饰", {}),
    ("P006532", "interiors", "curved_wood_exhibition_hall_a", "空场弧形木质荣誉展厅 A", {}),
    ("P006533", "interiors", "curved_wood_exhibition_hall_b", "空场弧形木质荣誉展厅 B", {}),
    ("P006534", "interiors", "curved_wood_exhibition_hall_c", "空场弧形木质荣誉展厅 C", {}),
    ("P006906", "interiors", "underground_parking_garage", "校园地下车库", {}),
    ("P023617", "interiors", "double_height_piano_atrium_a", "双层挑高白墙钢琴大厅 A", {}),
    ("P024432", "interiors", "double_height_piano_atrium_b", "双层挑高白墙钢琴大厅 B", {}),
    ("P000821", "interiors", "standard_classroom_a", "标准教室空场 A", {}),
    ("P004268", "interiors", "standard_classroom_b", "标准教室空场 B", {}),
    ("P004298", "interiors", "standard_classroom_c", "标准教室空场 C", {}),
    ("P016128", "interiors", "standard_classroom_d", "标准教室近空视角 D", {}),
    ("P004021", "interiors", "lushan_reception_room", "麓山楼正式行政接待室", {}),
    ("P002953", "interiors", "conference_hall_empty", "空场大型会议室", {}),
    ("P003879", "interiors", "admin_meeting_room", "行政办公会议室", {}),
    ("P002618", "interiors", "science_lab_a", "理科实验室 A", {}),
    ("P014503", "interiors", "science_lab_b", "理科实验室 B", {}),
    ("P021593", "interiors", "special_classroom_a", "特色功能教室 A", {}),
    ("P006928", "interiors", "music_or_arts_room_a", "艺术/音乐功能室 A", {}),
    ("P010379", "interiors", "music_or_arts_room_b", "艺术/音乐功能室 B", {}),
    ("P013670", "interiors", "dance_or_activity_room", "舞蹈/形体功能室", {}),
    ("P018445", "interiors", "computer_or_maker_lab", "信息/创客机房", {}),
    ("P022708", "interiors", "recording_or_media_room", "录播/多功能教室", {}),
    ("P023675", "interiors", "counseling_or_special_room", "心理/特色教室", {}),

    # ---- environment/ (Bike shed, Qinyuan rockery, hexagonal pavilion, deer pen, motto/flag, 4x-15x HD upgrades) ----
    ("P020498", "environment", "bike_shed_sloped_polycarbonate", "单车棚实景（深灰方钢直斜顶半透阳光板）", {}),
    ("P003287", "environment", "qinyuan_rockery_pond_a", "沁园丹霞假山铭石与跌水池 A", {}),
    ("P003541", "environment", "qinyuan_rockery_pond_b", "沁园假山池与球场跑道关系 B", {}),
    ("P003554", "environment", "qinyuan_rockery_pond_c", "沁园假山跌水细节 C", {}),
    ("P013183", "environment", "hexagonal_wooden_pavilion_a", "木瓦六角攒尖亭 A（独立于方亭）", {}),
    ("P022027", "environment", "hexagonal_wooden_pavilion_b", "木瓦六角攒尖亭 B", {}),
    ("P022014", "environment", "live_deer_enclosure_a", "活体梅花鹿舍围栏草坪 A", {}),
    ("P022016", "environment", "live_deer_enclosure_b", "活体梅花鹿舍围栏草坪 B", {}),
    ("P011603", "environment", "deer_garden_statues_a", "鹿苑梅花鹿雕塑 A", {}),
    ("P018430", "environment", "deer_garden_statues_b", "鹿苑梅花鹿雕塑 B", {}),
    ("P011147", "environment", "culture_wall_haomai", "做豪迈的中国人文化墙", {}),
    ("P011154", "environment", "courtyard_school_name_boulder", "楼间大校名景石", {}),
    ("P011149", "environment", "flagpole_terrace_empty_front", "0 人国旗台正面实景", {}),
    ("P010244", "environment", "motto_boulder_empty_a", "0 人校训石实景 A", {}),
    ("P011146", "environment", "motto_boulder_empty_b", "0 人校训石实景 B", {}),
    ("P000130", "environment", "reflecting_pond_dusk_15x", "黄昏镜面水池 15.4x 超清升级", {"hd_upgrade_of": "buildings/teaching_wings_pond_dusk.jpg"}),
    ("P000092", "environment", "reflecting_pond_night_lights", "镜面水池夜间环灯与喷泉", {}),
    ("P011867", "environment", "reflecting_pond_water_lights", "镜面水池夜景实拍", {}),
    ("P016589", "environment", "reflecting_pond_fountain_low", "镜面水池低机位喷泉实拍", {}),
    ("P003544", "environment", "sports_field_twilight_a", "暮色球场与泛光灯 A", {}),
    ("P003545", "environment", "sports_field_twilight_b", "暮色球场与泛光灯 B", {}),
    ("P023205", "environment", "confucius_statue_clear", "孔子像广场清晰实拍", {}),
    ("P018498", "environment", "boulevard_boards_walkway", "宣传栏林荫主干道", {}),
    ("P015090", "environment", "outdoor_pingpong_tables", "室外乒乓球台区", {}),
    ("P015103", "environment", "outdoor_badminton_courts", "室外羽毛球场", {}),
    ("P017357", "environment", "long_jump_sandpit", "田径场跳远沙坑", {}),
    ("P001164", "environment", "field_view_north_buildings_4x", "操场望北楼群 4x 高清升级", {"hd_upgrade_of": "environment/field_view_north_buildings.webp"}),
    ("P013400", "environment", "rostrum_canopy_wide_4x", "海鸥翼主席台广角 4x 高清升级", {"hd_upgrade_of": "environment/rostrum_canopy_wide.webp"}),
    ("P014979", "environment", "rostrum_canopy_front_4x", "海鸥翼主席台正面 4x 高清升级", {"hd_upgrade_of": "environment/rostrum_canopy_front.webp"}),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_p_index() -> dict[str, Path]:
    idx: dict[str, Path] = {}
    for p in RAW_PACK.rglob("*"):
        if p.is_file() and p.parent.name.startswith("P") and p.parent.name[1:].isdigit():
            idx[p.parent.name] = p
    return idx


def main() -> int:
    if not RAW_PACK.exists():
        print(f"[ERROR] Missing raw pack dir: {RAW_PACK}")
        return 1

    raw_before = sum(1 for p in (ROOT / "raw").rglob("*") if p.is_file())
    p_index = build_p_index()
    print(f"[info] Indexed {len(p_index)} P-IDs under {RAW_PACK} (raw total files: {raw_before})")

    entries: list[dict[str, Any]] = []
    missing: list[str] = []
    converted = 0
    ext_fixed = 0
    total_bytes = 0

    for pid, subdir, slug, note, flags in CURATED_WHITELIST:
        src = p_index.get(pid)
        if src is None:
            missing.append(pid)
            continue

        out_dir = REF_ROOT / subdir
        out_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(src) as im:
            fmt = (im.format or "PNG").upper()
            width, height = im.size
            transform = "copy"

            if flags.get("gif_last_frame"):
                n_frames = getattr(im, "n_frames", 1)
                im.seek(max(0, n_frames - 1))
                frame = im.convert("RGBA")
                bg = Image.new("RGBA", frame.size, (255, 255, 255, 255))
                bg.alpha_composite(frame)
                dst = out_dir / f"v2_{pid}_{slug}.png"
                bg.convert("RGB").save(dst, format="PNG", optimize=True)
                width, height = dst_size = bg.size
                transform = f"gif_last_frame({n_frames})"
                converted += 1
            elif flags.get("white_bg") and im.mode in ("RGBA", "LA", "P"):
                frame = im.convert("RGBA")
                bg = Image.new("RGBA", frame.size, (255, 255, 255, 255))
                bg.alpha_composite(frame)
                dst = out_dir / f"v2_{pid}_{slug}.png"
                bg.convert("RGB").save(dst, format="PNG", optimize=True)
                width, height = bg.size
                transform = f"white_bg_flatten({im.mode})"
                converted += 1
            else:
                real_ext = {"JPEG": ".jpg", "JPG": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(fmt, src.suffix.lower())
                if real_ext != src.suffix.lower():
                    ext_fixed += 1
                    transform = f"copy_fix_ext({src.suffix.lower()}->{real_ext})"
                dst = out_dir / f"v2_{pid}_{slug}{real_ext}"
                shutil.copy2(src, dst)

        fsize = dst.stat().st_size
        total_bytes += fsize
        entry: dict[str, Any] = {
            "id": pid,
            "category": subdir,
            "dest": dst.relative_to(ROOT).as_posix(),
            "source": src.relative_to(ROOT).as_posix(),
            "note": note,
            "width": width,
            "height": height,
            "sizeBytes": fsize,
            "sha256": sha256_file(dst),
            "transform": transform,
        }
        if flags.get("has_people"):
            entry["hasPeople"] = True
            entry["localReferenceOnly"] = True
        if flags.get("hd_upgrade_of"):
            entry["hdUpgradeOf"] = flags["hd_upgrade_of"]
        entries.append(entry)

    raw_after = sum(1 for p in (ROOT / "raw").rglob("*") if p.is_file())
    assert raw_before == raw_after, f"raw/ file count changed ({raw_before} -> {raw_after})!"

    by_cat: dict[str, int] = {}
    for e in entries:
        by_cat[e["category"]] = by_cat.get(e["category"], 0) + 1

    manifest = {
        "generatedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sourcePack": "raw/校园建模参考素材",
        "rawTotalFiles": raw_after,
        "importedCount": len(entries),
        "totalSizeMiB": round(total_bytes / (1024 * 1024), 2),
        "byCategory": by_cat,
        "buildingNameCorrection": {
            "sourceRefs": ["P005765", "P022485", "P014879", "P011351", "P006618", "P007548", "P015894", "P015895", "P011614"],
            "mapping": {
                "B6_SOUTH_MAIN": "1# 麓山楼（办公楼）",
                "B5_TEACHING": "2# 麓学楼（教学楼）",
                "B4_TEACHING": "3# 麓问楼（教学楼）",
                "B3_TEACHING": "4# 麓思楼（教学楼）",
                "B2_TEACHING": "5# 麓辨楼（教学楼）",
                "B1_NORTH_LONG": "6# 麓知楼（寝室楼）",
                "NW_COMPLEX": "7# 麓行楼（1F食堂 / 2F体育馆）",
                "E_HALL": "8# 麓艺楼（艺术馆·报告厅）",
            },
        },
        "entries": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"[DONE] Imported {len(entries)} curated A-tier refs ({manifest['totalSizeMiB']} MiB) into references/")
    print(f"       By category: {by_cat}")
    print(f"       Converted (GIF/white_bg): {converted}, Fixed disguised extensions: {ext_fixed}, Missing: {missing}")
    print(f"       raw/ integrity verified: {raw_after} files (unchanged)")
    print(f"       Manifest written: {MANIFEST_PATH}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
