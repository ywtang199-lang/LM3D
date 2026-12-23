"""Fetch curated CC0 1K PBR textures + sunny outdoor HDRI from Poly Haven (zero paid assets)."""
from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets" / "textures" / "cc0"
HDR_DIR = ROOT / "assets" / "env"
OUT_DIR.mkdir(parents=True, exist_ok=True)
HDR_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "LM3D-Campus-MVP/1.0 (+https://github.com/ywtang199-lang/LM3D)"}

# (local_key, polyhaven_slug, fallback_slugs, diff_dim, nor_dim, rough_dim)
TEXTURES: list[tuple[str, str, list[str], int, int, int]] = [
    # Existing 11 sets (kept untouched on disk if already cached)
    ("brick_warm", "red_brick", ["red_bricks_02", "brick_wall_001"], 1024, 512, 512),
    ("brick_dark", "red_bricks_04", ["medieval_red_brick", "brick_wall_02"], 1024, 512, 512),
    ("paving_courtyard", "concrete_tiles_02", ["concrete_pavement_02", "concrete_pavers"], 1024, 512, 512),
    ("paving_red_brick", "red_brick_pavers", ["brick_pavement_02", "brick_floor_02"], 1024, 512, 512),
    ("stone_light", "brushed_concrete", ["concrete_floor_01", "concrete"], 1024, 512, 512),
    ("asphalt", "clean_asphalt", ["asphalt_01", "asphalt_03"], 1024, 512, 512),
    ("lawn", "grass_ground", ["sparse_grass", "leafy_grass"], 1024, 512, 512),
    ("bark", "bark_brown_02", ["bark_brown_01", "bark_willow"], 1024, 512, 512),
    ("rock_grey", "rock_face_03", ["rock_face", "gray_rocks"], 1024, 512, 512),
    ("danxia_rock", "rock_boulder_dry", ["cliff_side", "rock_face_04"], 1024, 512, 512),
    ("pavilion_roof", "dark_wooden_planks", ["brown_planks_04", "roof_slates_02"], 1024, 512, 512),
    # Route A Phase 4 Stage 2: 8 incremental pure CC0 PBR sets
    ("stone_warm", "beige_wall_001", ["plastered_wall_02"], 1024, 512, 512),
    ("concrete_clean", "concrete_floor_01", ["concrete_wall_008"], 512, 512, 512),
    ("basalt_slate", "slate_floor_03", ["slate_floor"], 512, 512, 512),
    ("walnut_door", "walnut_veneer", ["natural_walnut_veneer"], 512, 512, 512),
    ("metal_coated", "metal_plate_02", ["metal_plate"], 512, 512, 512),
    ("roof_slate", "roof_slates_03", ["roof_slates_02"], 512, 512, 512),
    ("track_epdm", "running_track", ["rubberized_track"], 512, 512, 512),
    ("crimson_granite", "granite_tile_02", ["marble_01"], 512, 512, 512),
]

GRADING_NOTES: dict[str, str] = {
    "brick_warm": "R×1.18, G×0.96, B×0.88",
    "brick_dark": "R×1.08, G×0.92, B×0.86",
    "paving_courtyard": "lum×1.14 + [2,2,0]",
    "paving_red_brick": "原色直用",
    "stone_light": "212 + (lum-mean)×0.38 + [4,2,-2]",
    "asphalt": "原色直用",
    "lawn": "R×0.82, G×1.14+8, B×0.72",
    "bark": "原色直用",
    "rock_grey": "162 + (lum-mean)×1.18 + [-3,0,5]",
    "danxia_rock": "R×1.24+14, G×0.95+4, B×0.68",
    "pavilion_roof": "原色直用",
    "stone_warm": "210 + (lum-mean)×0.62 + [12,5,-14]",
    "concrete_clean": "98 + (lum-mean)×0.40 + [-2,0,4]；派生 roof_slab_diff: 154 + (lum-mean)×0.36 + [1,1,-2]",
    "basalt_slate": "48 + (lum-mean)×0.42 + [-4,2,10]；rough 压至 [72,118]",
    "walnut_door": "R×0.95+28, G×0.62, B×0.50",
    "metal_coated": "50 + (lum-mean)×0.18 + [-4,1,7]；rough 压至 [82,112]",
    "roof_slate": "68 + (lum-mean)×0.45 + [-4,2,10]；rough 重建自 diff 亮度至 [96,128]",
    "track_epdm": "132 + (lum-mean)×0.30 + [-68,26,60]（nor/rough 复用于红跑道与篮球场）",
    "crimson_granite": "78 + (lum-mean)×0.72 + [78,-22,-22]；rough 压至 [42,82]",
}

ROUGH_RANGE: dict[str, tuple[float, float]] = {
    "basalt_slate": (72.0, 118.0),
    "crimson_granite": (42.0, 82.0),
    "metal_coated": (82.0, 112.0),
    "roof_slate": (96.0, 128.0),
}

HDRI_SLUG = "kloofendal_48d_partly_cloudy_puresky"


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1024:
        return
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())


def optimize_jpg(path: Path, max_dim: int, quality: int) -> None:
    im = Image.open(path)
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    if max(im.size) > max_dim:
        im = im.resize((max_dim, max_dim), Image.Resampling.LANCZOS)
    im.save(path, format="JPEG", quality=quality, optimize=True)


def pick_url(files_json: dict, map_key: str, prefer_res: str = "1k") -> str | None:
    node = files_json.get(map_key)
    if not isinstance(node, dict):
        return None
    res_node = node.get(prefer_res) or node.get("2k") or node.get("512")
    if not isinstance(res_node, dict):
        return None
    for fmt in ("jpg", "png"):
        if fmt in res_node and "url" in res_node[fmt]:
            return res_node[fmt]["url"]
    return None


def grade_texture(local_key: str, path: Path) -> None:
    """Gentle color grading so real CC0 photos match Lushan Meixihu HS's actual palette."""
    import numpy as np
    arr = np.array(Image.open(path).convert("RGB"), dtype=np.float32)
    lum = arr.mean(axis=2, keepdims=True)
    if local_key == "brick_warm":
        arr[:, :, 0] *= 1.18
        arr[:, :, 1] *= 0.96
        arr[:, :, 2] *= 0.88
    elif local_key == "brick_dark":
        arr[:, :, 0] *= 1.08
        arr[:, :, 1] *= 0.92
        arr[:, :, 2] *= 0.86
    elif local_key == "danxia_rock":
        # Warm golden-ochre terracotta Danxia sandstone (supp_04.gif!)
        arr[:, :, 0] = arr[:, :, 0] * 1.24 + 14
        arr[:, :, 1] = arr[:, :, 1] * 0.95 + 4
        arr[:, :, 2] = arr[:, :, 2] * 0.68
    elif local_key == "lawn":
        # Vibrant fresh sunlit campus green
        arr[:, :, 0] *= 0.82
        arr[:, :, 1] = arr[:, :, 1] * 1.14 + 8
        arr[:, :, 2] *= 0.72
    elif local_key == "paving_courtyard":
        # Clean bright cool-grey plaza granite
        arr = lum * 1.14 + np.array([2, 2, 0], dtype=np.float32)
    elif local_key == "stone_light":
        # Sleek warm-ivory/silver-grey architectural facade cladding (matches B6 & gate!)
        arr = 212.0 + (lum - lum.mean()) * 0.38
        arr = arr + np.array([4.0, 2.0, -2.0], dtype=np.float32)
    elif local_key == "rock_grey":
        # Cool pale silver-grey natural granite matching motto boulder (supp_02.gif!) & garden rocks
        arr = 162.0 + (lum - lum.mean()) * 1.18
        arr = arr + np.array([-3.0, 0.0, 5.0], dtype=np.float32)
    # --- Route A Phase 4 Stage 2 grading formulas (P1-1 & P1-3 calibrated) ---
    elif local_key == "stone_warm":
        arr = 210.0 + (lum - lum.mean()) * 0.62 + np.array([12.0, 5.0, -14.0], dtype=np.float32)
    elif local_key == "concrete_clean":
        arr = 98.0 + (lum - lum.mean()) * 0.40 + np.array([-2.0, 0.0, 4.0], dtype=np.float32)
    elif local_key == "roof_slab":
        arr = 154.0 + (lum - lum.mean()) * 0.36 + np.array([1.0, 1.0, -2.0], dtype=np.float32)
    elif local_key == "basalt_slate":
        arr = 48.0 + (lum - lum.mean()) * 0.42 + np.array([-4.0, 2.0, 10.0], dtype=np.float32)
    elif local_key == "walnut_door":
        arr[:, :, 0] = arr[:, :, 0] * 0.95 + 28.0
        arr[:, :, 1] *= 0.62
        arr[:, :, 2] *= 0.50
    elif local_key == "metal_coated":
        arr = 50.0 + (lum - lum.mean()) * 0.18 + np.array([-4.0, 1.0, 7.0], dtype=np.float32)
    elif local_key == "roof_slate":
        arr = 68.0 + (lum - lum.mean()) * 0.45 + np.array([-4.0, 2.0, 10.0], dtype=np.float32)
    elif local_key == "track_epdm":
        arr = 132.0 + (lum - lum.mean()) * 0.30 + np.array([-68.0, 26.0, 60.0], dtype=np.float32)
    elif local_key == "crimson_granite":
        arr = 78.0 + (lum - lum.mean()) * 0.72 + np.array([78.0, -22.0, -22.0], dtype=np.float32)
    else:
        return
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, format="JPEG", quality=86, optimize=True)


def compress_roughness(path: Path, lo: float, hi: float, diff_fallback: Path | None = None) -> None:
    """Map roughness map grayscale values into calibrated [lo, hi] (0..255)."""
    import numpy as np
    arr = np.array(Image.open(path).convert("L"), dtype=np.float32)
    amin, amax = float(arr.min()), float(arr.max())
    if amax - amin > 1.0:
        norm = (arr - amin) / (amax - amin)
    elif diff_fallback is not None and diff_fallback.exists():
        # Constant roughness map (e.g. roof_slates_03 ships 255): derive subtle variation from diffuse luminance.
        d = np.array(Image.open(diff_fallback).convert("L"), dtype=np.float32)
        dmin, dmax = float(d.min()), float(d.max())
        norm = (d - dmin) / max(dmax - dmin, 1.0)
    else:
        norm = arr / 255.0
    out = np.clip(lo + norm * (hi - lo), 0.0, 255.0).astype(np.uint8)
    Image.fromarray(out, mode="L").save(path, format="JPEG", quality=84, optimize=True)


def file_meta(path: Path) -> dict:
    data = path.read_bytes()
    with Image.open(path) as im:
        w, h = im.size
    return {
        "file": path.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "dim": f"{w}x{h}",
    }


def main() -> None:
    manifest: dict[str, dict] = {}
    for local_key, slug, fallbacks, diff_dim, nor_dim, rough_dim in TEXTURES:
        candidates = [slug] + fallbacks
        files_json = None
        chosen = None
        cached_all = all((OUT_DIR / f"{local_key}_{t}.jpg").exists() for t in ("diff", "nor", "rough"))
        if cached_all:
            chosen = slug
        else:
            for cand in candidates:
                try:
                    files_json = fetch_json(f"https://api.polyhaven.com/files/{cand}")
                    chosen = cand
                    break
                except Exception as exc:
                    print(f"[warn] {local_key} slug '{cand}' failed: {exc}")
            if not files_json or not chosen:
                print(f"[ERR] Skipping {local_key} — no valid slug!")
                continue

        diff_url = pick_url(files_json, "Diffuse", "1k") if files_json else None
        nor_url = pick_url(files_json, "nor_gl", "1k") if files_json else None
        rough_url = pick_url(files_json, "Rough", "1k") if files_json else None

        entry: dict = {
            "slug": chosen,
            "source": f"https://polyhaven.com/a/{chosen}",
            "license": "CC0",
            "grading": GRADING_NOTES.get(local_key, "原色直用"),
            "files": {},
        }
        roof_slab_final = OUT_DIR / "roof_slab_diff.jpg"
        for tag, url, dim, q in [
            ("diff", diff_url, diff_dim, 86),
            ("nor", nor_url, nor_dim, 85),
            ("rough", rough_url, rough_dim, 82),
        ]:
            final = OUT_DIR / f"{local_key}_{tag}.jpg"
            if not final.exists():
                if not url:
                    continue
                ext = ".jpg" if url.lower().endswith((".jpg", ".jpeg")) else ".png"
                tmp = OUT_DIR / f"{local_key}_{tag}{ext}"
                download_file(url, tmp)
                optimize_jpg(tmp, dim, q)
                if tmp != final and tmp.exists():
                    tmp.unlink()
                if tag == "diff":
                    # Derive roof_slab_diff.jpg from RAW ungraded concrete_clean diffuse before grading!
                    if local_key == "concrete_clean" and not roof_slab_final.exists():
                        roof_slab_final.write_bytes(final.read_bytes())
                        grade_texture("roof_slab", roof_slab_final)
                    grade_texture(local_key, final)
                elif tag == "rough" and local_key in ROUGH_RANGE:
                    lo, hi = ROUGH_RANGE[local_key]
                    compress_roughness(final, lo, hi, diff_fallback=OUT_DIR / f"{local_key}_diff.jpg")
            if final.exists():
                entry[tag] = final.name
                entry["files"][tag] = file_meta(final)
        if local_key == "concrete_clean" and roof_slab_final.exists():
            entry["derived"] = {"roof_slab_diff": file_meta(roof_slab_final)}
        manifest[local_key] = entry
        sizes = {k: f"{entry['files'][k]['bytes']/1024:.0f}K({entry['files'][k]['dim']})" for k in entry["files"]}
        if "derived" in entry:
            for dk, dm in entry["derived"].items():
                sizes[dk] = f"{dm['bytes']/1024:.0f}K({dm['dim']})"
        print(f"[OK] {local_key} <- {chosen} {sizes}", flush=True)

    # Fetch 1K sunny outdoor HDRI for crisp real sky glass & water reflections
    hdr_dest = HDR_DIR / "campus_sky.hdr"
    if not hdr_dest.exists():
        hdri_json = fetch_json(f"https://api.polyhaven.com/files/{HDRI_SLUG}")
        hdr_url = hdri_json.get("hdri", {}).get("1k", {}).get("hdr", {}).get("url")
        if hdr_url:
            download_file(hdr_url, hdr_dest)
            print(f"[OK] HDRI <- {HDRI_SLUG} ({hdr_dest.stat().st_size/1024:.0f}K)", flush=True)
    else:
        print(f"[OK] HDRI cached ({hdr_dest.stat().st_size/1024:.0f}K)", flush=True)

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    total_kb = sum(p.stat().st_size for p in OUT_DIR.glob("*.jpg")) / 1024.0
    print(f"TOTAL CC0 TEXTURES: {total_kb/1024:.2f} MiB ({len(manifest)} sets) in {OUT_DIR}")


if __name__ == "__main__":
    main()
