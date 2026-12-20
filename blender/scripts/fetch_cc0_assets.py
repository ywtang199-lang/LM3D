"""Fetch curated CC0 1K PBR textures + sunny outdoor HDRI from Poly Haven (zero paid assets)."""
from __future__ import annotations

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

# (local_key, polyhaven_slug, fallback_slugs)
TEXTURES: list[tuple[str, str, list[str]]] = [
    ("brick_warm", "red_brick", ["red_bricks_02", "brick_wall_001"]),
    ("brick_dark", "red_bricks_04", ["medieval_red_brick", "brick_wall_02"]),
    ("paving_courtyard", "concrete_tiles_02", ["concrete_pavement_02", "concrete_pavers"]),
    ("paving_red_brick", "red_brick_pavers", ["brick_pavement_02", "brick_floor_02"]),
    ("stone_light", "brushed_concrete", ["concrete_floor_01", "concrete"]),
    ("asphalt", "clean_asphalt", ["asphalt_01", "asphalt_03"]),
    ("lawn", "grass_ground", ["sparse_grass", "leafy_grass"]),
    ("bark", "bark_brown_02", ["bark_brown_01", "bark_willow"]),
    ("rock_grey", "rock_face_03", ["rock_face", "gray_rocks"]),
    ("danxia_rock", "rock_boulder_dry", ["cliff_side", "rock_face_04"]),
    ("pavilion_roof", "dark_wooden_planks", ["brown_planks_04", "roof_slates_02"]),
]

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
    if local_key not in ("brick_warm", "brick_dark", "danxia_rock", "lawn", "paving_courtyard", "stone_light", "rock_grey"):
        return
    arr = np.array(Image.open(path).convert("RGB"), dtype=np.float32)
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
        lum = arr.mean(axis=2, keepdims=True)
        arr = lum * 1.14 + np.array([2, 2, 0], dtype=np.float32)
    elif local_key == "stone_light":
        # Sleek warm-ivory/silver-grey architectural facade cladding (matches B6 & gate!)
        lum = arr.mean(axis=2, keepdims=True)
        arr = 212.0 + (lum - lum.mean()) * 0.38
        arr = arr + np.array([4.0, 2.0, -2.0], dtype=np.float32)
    elif local_key == "rock_grey":
        # Cool pale silver-grey natural granite matching motto boulder (supp_02.gif!) & garden rocks
        lum = arr.mean(axis=2, keepdims=True)
        arr = 162.0 + (lum - lum.mean()) * 1.18
        arr = arr + np.array([-3.0, 0.0, 5.0], dtype=np.float32)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, format="JPEG", quality=86, optimize=True)


def main() -> None:
    manifest: dict[str, dict[str, str]] = {}
    for local_key, slug, fallbacks in TEXTURES:
        candidates = [slug] + fallbacks
        files_json = None
        chosen = None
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

        diff_url = pick_url(files_json, "Diffuse", "1k")
        nor_url = pick_url(files_json, "nor_gl", "1k")
        rough_url = pick_url(files_json, "Rough", "1k")

        entry: dict[str, str] = {"slug": chosen, "source": f"https://polyhaven.com/a/{chosen}", "license": "CC0"}
        for tag, url, dim, q in [
            ("diff", diff_url, 1024, 86),
            ("nor", nor_url, 512, 85),
            ("rough", rough_url, 512, 82),
        ]:
            if not url:
                continue
            ext = ".jpg" if url.lower().endswith((".jpg", ".jpeg")) else ".png"
            tmp = OUT_DIR / f"{local_key}_{tag}{ext}"
            final = OUT_DIR / f"{local_key}_{tag}.jpg"
            if not final.exists():
                download_file(url, tmp)
                optimize_jpg(tmp, dim, q)
                if tmp != final and tmp.exists():
                    tmp.unlink()
                if tag == "diff":
                    grade_texture(local_key, final)
            entry[tag] = final.name
        manifest[local_key] = entry
        sizes = {k: f"{(OUT_DIR / v).stat().st_size/1024:.0f}K" for k, v in entry.items() if k in ("diff", "nor", "rough")}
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
    print(f"TOTAL CC0 TEXTURES: {total_kb/1024:.2f} MiB in {OUT_DIR}")


if __name__ == "__main__":
    main()
