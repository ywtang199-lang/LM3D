"""Generate crisp stylized semi-realistic procedural albedo & normal textures for the campus MVP.

All textures are deterministically generated with numpy + Pillow (zero external assets,
zero license restrictions) and saved under D:/lsmxh/assets/textures/.
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets" / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_cjk_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_paths = (
        [
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyh.ttc",
        ]
        if bold
        else [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
        ]
    )
    for fp in font_paths:
        p = Path(fp)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def load_calligraphy_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for fp in [
        "C:/Windows/Fonts/STXINGKA.TTF",
        "C:/Windows/Fonts/STKAITI.TTF",
        "C:/Windows/Fonts/simkai.ttf",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ]:
        p = Path(fp)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                continue
    return load_cjk_font(size, bold=True)


def load_latin_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    paths = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for fp in paths:
        p = Path(fp)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def height_to_normal(height: np.ndarray, strength: float = 2.4) -> Image.Image:
    """Convert a tileable 2D float height map [0..1] into an OpenGL tangent-space normal map."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -dx
    ny = dy  # OpenGL +Y up
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    rgb = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8))


def make_brick_texture(
    filename: str,
    normal_filename: str | None,
    base_rgb: tuple[int, int, int],
    mortar_rgb: tuple[int, int, int],
    size: int = 512,
    rows: int = 16,
    cols: int = 8,
    seed: int = 42,
    variation: float = 16.0,
) -> None:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = mortar_rgb
    hmap = np.full((size, size), 0.16, dtype=np.float32)

    row_h = size // rows
    col_w = size // cols
    mortar_y = max(2, row_h // 11)
    mortar_x = max(2, col_w // 18)

    for r in range(rows):
        y0 = r * row_h + mortar_y
        y1 = min(size, (r + 1) * row_h)
        offset = (col_w // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = c * col_w + offset + mortar_x
            x1 = (c + 1) * col_w + offset
            tone = rng.uniform(-variation, variation)
            r_shift = rng.uniform(-6, 7)
            brick_col = np.array(
                [base_rgb[0] + tone + r_shift, base_rgb[1] + tone * 0.7, base_rgb[2] + tone * 0.55],
                dtype=np.float32,
            )
            bh = float(rng.uniform(0.76, 0.94))
            cx0 = max(0, x0)
            cx1 = min(size, x1)
            if cx1 > cx0 and y1 > y0:
                img[y0:y1, cx0:cx1] = brick_col[None, None, :] + rng.normal(0, 2.2, (y1 - y0, cx1 - cx0, 3))
                hmap[y0:y1, cx0:cx1] = bh + rng.normal(0, 0.025, (y1 - y0, cx1 - cx0))

    ys = np.linspace(0, 2 * math.pi, size, endpoint=False)
    wave = (np.sin(ys) * 2.5)[:, None, None]
    img = np.clip(img + wave, 0, 255).astype(np.uint8)
    Image.fromarray(img).save(OUT_DIR / filename, optimize=True)
    if normal_filename:
        height_to_normal(np.clip(hmap, 0, 1), strength=2.6).resize((256, 256), Image.BILINEAR).save(
            OUT_DIR / normal_filename, optimize=True
        )


def make_modern_split_brick_texture(
    filename: str,
    normal_filename: str | None,
    base_rgb: tuple[int, int, int],
    mortar_rgb: tuple[int, int, int],
    size: int = 1024,
    normal_size: int = 512,
    rows: int = 32,
    cols: int = 8,
    seed: int = 42,
    variation: float = 7.0,
) -> None:
    """Modern slim split-face terracotta facing brick (245 x 60 mm module).

    One tile covers 2.0 m x 2.0 m of wall: 32 courses of 62.5 mm and 8 stretchers of
    250 mm, so a single brick reads as a refined slender unit instead of the old
    52 cm European farm-shed block.  Joints stay a hairline warm 2 px (never a fat
    black mortar), colour drift stays inside +/-7 levels and the split face carries a
    faint vertical striation plus a soft per-course rain-wash gradient.
    """
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = mortar_rgb
    hmap = np.full((size, size), 0.12, dtype=np.float32)

    row_h = size // rows
    col_w = size // cols
    mortar_y = 2
    mortar_x = 2

    for r in range(rows):
        y0 = r * row_h + mortar_y
        y1 = min(size, (r + 1) * row_h)
        offset = (col_w // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = c * col_w + offset + mortar_x
            x1 = (c + 1) * col_w + offset
            tone = float(rng.uniform(-variation, variation))
            warm = float(rng.uniform(-4.0, 4.0))
            brick_col = np.array(
                [base_rgb[0] + tone + warm, base_rgb[1] + tone * 0.72, base_rgb[2] + tone * 0.58],
                dtype=np.float32,
            )
            cx0, cx1 = max(0, x0), min(size, x1)
            if cx1 > cx0 and y1 > y0:
                img[y0:y1, cx0:cx1] = brick_col[None, None, :] + rng.normal(0, 1.5, (y1 - y0, cx1 - cx0, 3))
                # Slightly recessed split face with a soft arris bevel around every brick.
                hmap[y0:y1, cx0:cx1] = 0.80 + rng.normal(0, 0.018, (y1 - y0, cx1 - cx0))
                hmap[y0:y1, cx0:cx1] += 0.018 * np.sin(np.linspace(0.0, math.pi, cx1 - cx0))[None, :]

    hmap = hmap + rng.normal(0.0, 0.010, (size, size))
    # Gentle per-course rain wash (a couple of levels, never a stripe pattern).
    ys = np.linspace(0.0, 1.0, size, endpoint=False)
    img = img + (np.sin(ys * 2 * math.pi * rows) * 1.5)[:, None, None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)
    if normal_filename:
        height_to_normal(np.clip(hmap, 0, 1), strength=2.1).resize(
            (normal_size, normal_size), Image.BILINEAR
        ).save(OUT_DIR / normal_filename, optimize=True)


def make_granite_paving_texture(
    filename: str,
    normal_filename: str | None,
    base_rgb: tuple[int, int, int],
    alt_rgb: tuple[int, int, int],
    grout_rgb: tuple[int, int, int],
    size: int = 1024,
    normal_size: int = 512,
    cols: int = 16,
    rows: int = 16,
    seed: int = 7,
) -> None:
    """Bright two-tone light-granite striped pavement (v2_P022479 / v2_P018498).

    125 mm granite slabs laid in clean running-bond stripes: four cool silver-grey
    bands alternating with four warm ivory bands, separated by a hairline 2 px grey
    joint so the plaza never reads as a dark concrete grid again.
    """
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = grout_rgb
    hmap = np.full((size, size), 0.22, dtype=np.float32)
    cw = size // cols
    rh = size // rows
    band = 4  # four slabs per tone band

    for r in range(rows):
        y0 = r * rh
        y1 = min(size, (r + 1) * rh)
        for c in range(cols):
            x0 = c * cw
            x1 = min(size, (c + 1) * cw)
            tone_rgb = base_rgb if ((c // band) % 2 == 0) else alt_rgb
            tone = float(rng.uniform(-4.0, 4.0))
            slab = np.array(
                [tone_rgb[0] + tone, tone_rgb[1] + tone * 0.95, tone_rgb[2] + tone * 0.88],
                dtype=np.float32,
            )
            img[y0 + 2:y1, x0 + 2:x1] = slab[None, None, :] + rng.normal(0, 1.4, (y1 - y0 - 2, x1 - x0 - 2, 3))
            hmap[y0 + 2:y1, x0 + 2:x1] = 0.84 + rng.normal(0, 0.012, (y1 - y0 - 2, x1 - x0 - 2))

    # Fine granite speckle over the whole slab field.
    img = img + rng.normal(0.0, 1.1, img.shape)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)
    if normal_filename:
        height_to_normal(np.clip(hmap, 0, 1), strength=1.9).resize(
            (normal_size, normal_size), Image.BILINEAR
        ).save(OUT_DIR / normal_filename, optimize=True)


def make_paving_texture(
    filename: str,
    normal_filename: str | None,
    base_rgb: tuple[int, int, int],
    grout_rgb: tuple[int, int, int],
    size: int = 512,
    rows: int = 12,
    cols: int = 6,
    seed: int = 7,
) -> None:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = grout_rgb
    hmap = np.full((size, size), 0.25, dtype=np.float32)
    rh = size // rows
    cw = size // cols
    gap = 2
    for r in range(rows):
        y0 = r * rh + gap
        y1 = min(size, (r + 1) * rh)
        off = (cw // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = max(0, c * cw + off + gap)
            x1 = min(size, (c + 1) * cw + off)
            if x1 <= x0 or y1 <= y0:
                continue
            tone = rng.uniform(-8, 8)
            col = np.array([base_rgb[0] + tone, base_rgb[1] + tone, base_rgb[2] + tone * 0.9])
            img[y0:y1, x0:x1] = col + rng.normal(0, 1.8, (y1 - y0, x1 - x0, 3))
            hmap[y0:y1, x0:x1] = float(rng.uniform(0.80, 0.92))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)
    if normal_filename:
        height_to_normal(hmap, strength=2.2).resize((256, 256), Image.BILINEAR).save(OUT_DIR / normal_filename, optimize=True)


def make_stone_panel_texture(
    filename: str,
    normal_filename: str | None,
    base_rgb: tuple[int, int, int],
    seam_rgb: tuple[int, int, int],
    size: int = 512,
    seed: int = 11,
) -> None:
    rng = np.random.default_rng(seed)
    img = np.full((size, size, 3), base_rgb, dtype=np.float32)
    img += rng.normal(0, 1.8, img.shape)
    hmap = np.full((size, size), 0.85, dtype=np.float32)
    rows, cols = 4, 4
    rh, cw = size // rows, size // cols
    for r in range(rows):
        for c in range(cols):
            shift = rng.uniform(-4.0, 4.0)
            img[r * rh:(r + 1) * rh, c * cw:(c + 1) * cw] += shift
            hmap[r * rh:(r + 1) * rh, c * cw:(c + 1) * cw] += float(rng.uniform(-0.04, 0.04))
    for r in range(rows):
        y = r * rh
        img[y:y + 2, :] = seam_rgb
        hmap[y:y + 2, :] = 0.25
    for c in range(cols):
        x = c * cw
        img[:, x:x + 2] = seam_rgb
        hmap[:, x:x + 2] = 0.25
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)
    if normal_filename:
        height_to_normal(np.clip(hmap, 0, 1), strength=2.0).resize((256, 256), Image.BILINEAR).save(OUT_DIR / normal_filename, optimize=True)


def make_asphalt_texture(filename: str, size: int = 512, seed: int = 19) -> None:
    rng = np.random.default_rng(seed)
    base = np.full((size, size, 3), (60, 64, 69), dtype=np.float32)
    speck = rng.normal(0, 4.2, (size, size, 1))
    Image.fromarray(np.clip(base + speck, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_lawn_texture(filename: str, size: int = 512, seed: int = 23) -> None:
    rng = np.random.default_rng(seed)
    low_a = rng.normal(0.0, 1.0, (16, 16)).astype(np.float32)
    low_b = rng.normal(0.0, 1.0, (32, 32)).astype(np.float32)
    a_img = np.array(Image.fromarray(np.clip(low_a * 40 + 128, 0, 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), dtype=np.float32) - 128.0
    b_img = np.array(Image.fromarray(np.clip(low_b * 30 + 128, 0, 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), dtype=np.float32) - 128.0
    variation = a_img * 0.14 + b_img * 0.10
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 68 + variation * 0.65 + rng.normal(0, 2.0, (size, size))
    img[:, :, 1] = 118 + variation * 0.95 + rng.normal(0, 2.4, (size, size))
    img[:, :, 2] = 52 + variation * 0.45 + rng.normal(0, 1.6, (size, size))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_turf_pitch_texture(filename: str = "turf_pitch.png", w: int = 640, h: int = 960) -> None:
    rng = np.random.default_rng(31)
    img = np.zeros((h, w, 3), dtype=np.float32)
    stripes = 14
    stripe_h = h / stripes
    light = np.array([62, 134, 52], dtype=np.float32)
    dark = np.array([40, 100, 41], dtype=np.float32)
    for s in range(stripes):
        y0 = int(round(s * stripe_h))
        y1 = int(round((s + 1) * stripe_h))
        img[y0:y1, :] = light if s % 2 == 0 else dark
    img += rng.normal(0, 1.0, img.shape)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    white = (242, 245, 242)
    mx, my = int(w * 0.055), int(h * 0.045)
    x0, y0, x1, y1 = mx, my, w - mx, h - my
    pw, ph = x1 - x0, y1 - y0
    lw = 4
    d.rectangle([x0, y0, x1, y1], outline=white, width=lw)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    d.line([(x0, cy), (x1, cy)], fill=white, width=lw)
    r_center = int(pw * 0.165)
    d.ellipse([cx - r_center, cy - r_center, cx + r_center, cy + r_center], outline=white, width=lw)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=white)

    pen_w, pen_h = int(pw * 0.58), int(ph * 0.155)
    six_w, six_h = int(pw * 0.27), int(ph * 0.055)
    spot_off = int(ph * 0.105)
    arc_r = int(pw * 0.135)
    d.rectangle([cx - pen_w // 2, y0, cx + pen_w // 2, y0 + pen_h], outline=white, width=lw)
    d.rectangle([cx - six_w // 2, y0, cx + six_w // 2, y0 + six_h], outline=white, width=lw)
    d.ellipse([cx - 4, y0 + spot_off - 4, cx + 4, y0 + spot_off + 4], fill=white)
    d.arc([cx - arc_r, y0 + spot_off - arc_r, cx + arc_r, y0 + spot_off + arc_r], start=36, end=144, fill=white, width=lw)
    d.rectangle([cx - pen_w // 2, y1 - pen_h, cx + pen_w // 2, y1], outline=white, width=lw)
    d.rectangle([cx - six_w // 2, y1 - six_h, cx + six_w // 2, y1], outline=white, width=lw)
    d.ellipse([cx - 4, y1 - spot_off - 4, cx + 4, y1 - spot_off + 4], fill=white)
    d.arc([cx - arc_r, y1 - spot_off - arc_r, cx + arc_r, y1 - spot_off + arc_r], start=216, end=324, fill=white, width=lw)
    cr = 16
    d.arc([x0 - cr, y0 - cr, x0 + cr, y0 + cr], start=0, end=90, fill=white, width=3)
    d.arc([x1 - cr, y0 - cr, x1 + cr, y0 + cr], start=90, end=180, fill=white, width=3)
    d.arc([x0 - cr, y1 - cr, x0 + cr, y1 + cr], start=270, end=360, fill=white, width=3)
    d.arc([x1 - cr, y1 - cr, x1 + cr, y1 + cr], start=180, end=270, fill=white, width=3)
    pil.save(OUT_DIR / filename, optimize=True)


def make_track_red_texture(filename: str = "track_red.png", w: int = 512, h: int = 512) -> None:
    rng = np.random.default_rng(37)
    base = np.full((h, w, 3), (186, 86, 70), dtype=np.float32)
    base += rng.normal(0, 2.5, base.shape)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    lanes = 6
    for i in range(lanes + 1):
        x = int(i * (w - 4) / lanes) + 1
        d.line([(x, 0), (x, h)], fill=(238, 240, 240), width=4)
    pil.save(OUT_DIR / filename, optimize=True)


def make_basketball_court_texture(filename: str = "basketball_court.png", w: int = 640, h: int = 1024) -> None:
    rng = np.random.default_rng(43)
    red_apron = np.array([178, 88, 70], dtype=np.float32)
    blue_court = np.array([62, 120, 168], dtype=np.float32)
    red_paint = np.array([182, 92, 74], dtype=np.float32)

    img = np.broadcast_to(red_apron, (h, w, 3)).copy()
    img += rng.normal(0, 1.8, img.shape)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    mx, my = int(w * 0.085), int(h * 0.06)
    x0, y0, x1, y1 = mx, my, w - mx, h - my
    cw, ch = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    white = (242, 245, 248)
    lw = 5
    d.rectangle([x0, y0, x1, y1], fill=tuple(int(v) for v in blue_court), outline=white, width=lw)
    key_w, key_h = int(cw * 0.34), int(ch * 0.21)
    ft_r = int(key_w * 0.38)
    d.rectangle([cx - key_w // 2, y0, cx + key_w // 2, y0 + key_h], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)
    d.ellipse([cx - ft_r, y0 + key_h - ft_r, cx + ft_r, y0 + key_h + ft_r], outline=white, width=lw)
    d.rectangle([cx - key_w // 2, y1 - key_h, cx + key_w // 2, y1], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)
    d.ellipse([cx - ft_r, y1 - key_h - ft_r, cx + ft_r, y1 - key_h + ft_r], outline=white, width=lw)
    tp_r = int(cw * 0.43)
    d.arc([cx - tp_r, y0 - int(tp_r * 0.35), cx + tp_r, y0 + int(tp_r * 1.45)], start=12, end=168, fill=white, width=lw)
    d.arc([cx - tp_r, y1 - int(tp_r * 1.45), cx + tp_r, y1 + int(tp_r * 0.35)], start=192, end=348, fill=white, width=lw)
    d.line([(x0, cy), (x1, cy)], fill=white, width=lw)
    cr = int(cw * 0.13)
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)
    d.rectangle([x0, y0, x1, y1], outline=white, width=lw)
    pil.save(OUT_DIR / filename, optimize=True)


def make_backboard_texture(filename: str = "backboard.png", w: int = 256, h: int = 160) -> None:
    pil = Image.new("RGB", (w, h), (222, 236, 244))
    d = ImageDraw.Draw(pil)
    d.rectangle([4, 4, w - 5, h - 5], outline=(235, 240, 244), width=8)
    d.rectangle([8, 8, w - 9, h - 9], outline=(196, 48, 38), width=4)
    # Shooter's target box
    tw, th = 72, 52
    cx = w // 2
    by = h - 22
    d.rectangle([cx - tw // 2, by - th, cx + tw // 2, by], outline=(196, 48, 38), width=5)
    pil.save(OUT_DIR / filename, optimize=True)


def make_school_sign_texture(filename: str = "school_sign_wall.png", w: int = 1024, h: int = 256) -> None:
    rng = np.random.default_rng(53)
    base = np.full((h, w, 3), (206, 208, 212), dtype=np.float32)
    base += rng.normal(0, 1.8, base.shape)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    for x in range(128, w, 128):
        d.line([(x, 0), (x, h)], fill=(184, 187, 192), width=2)
    d.rectangle([0, 0, w - 1, h - 1], outline=(168, 171, 176), width=4)
    title = "麓山梅溪湖实验中学"
    sub = "LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL"
    f_cn = load_calligraphy_font(84)
    f_en = load_latin_font(23, bold=True)
    bbox_cn = d.textbbox((0, 0), title, font=f_cn)
    tx_cn = (w - (bbox_cn[2] - bbox_cn[0])) // 2
    d.text((tx_cn + 3, 51), title, font=f_cn, fill=(130, 134, 140))
    d.text((tx_cn, 48), title, font=f_cn, fill=(28, 36, 48))
    bbox_en = d.textbbox((0, 0), sub, font=f_en)
    tx_en = (w - (bbox_en[2] - bbox_en[0])) // 2
    d.text((tx_en, 158), sub, font=f_en, fill=(36, 44, 58))
    pil.save(OUT_DIR / filename, optimize=True)


def make_motto_wall_texture(filename: str = "motto_wall.png", w: int = 768, h: int = 200) -> None:
    """Verified motto from campus_brochure_collage.webp: 做豪迈的中国人."""
    rng = np.random.default_rng(61)
    base = np.full((h, w, 3), (44, 62, 86), dtype=np.float32)
    base += rng.normal(0, 1.5, base.shape)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    d.rectangle([6, 6, w - 7, h - 7], outline=(196, 176, 132), width=3)
    text = "做豪迈的中国人"
    f = load_calligraphy_font(76)
    bbox = d.textbbox((0, 0), text, font=f)
    tx = (w - (bbox[2] - bbox[0])) // 2
    ty = (h - (bbox[3] - bbox[1])) // 2 - 6
    d.text((tx + 2, ty + 2), text, font=f, fill=(22, 32, 46))
    d.text((tx, ty), text, font=f, fill=(238, 224, 188))
    pil.save(OUT_DIR / filename, optimize=True)


def make_notice_board_texture(filename: str = "notice_board.png", w: int = 1024, h: int = 512) -> None:
    """Campus boulevard notice board face (v2_P018498): deep-blue header, warm red-orange frame."""
    rng = np.random.default_rng(311)
    pil = Image.new("RGB", (w, h), (238, 240, 244))
    d = ImageDraw.Draw(pil)
    # Deep marine-blue header band with the school motto line.
    d.rectangle([0, 0, w, 96], fill=(23, 59, 120))
    d.rectangle([0, 96, w, 104], fill=(200, 76, 40))
    f_h = load_cjk_font(52, bold=True)
    bbox_h = d.textbbox((0, 0), "校园宣传栏", font=f_h)
    d.text(((w - (bbox_h[2] - bbox_h[0])) // 2, 18), "校园宣传栏", font=f_h, fill=(246, 248, 252))
    f_s = load_cjk_font(24, bold=True)
    bbox_s = d.textbbox((0, 0), "青春芳华 · 与时代同行", font=f_s)
    d.text(((w - (bbox_s[2] - bbox_s[0])) // 2, 66), "青春芳华 · 与时代同行", font=f_s, fill=(186, 206, 234))
    # Four clean poster cards inside the warm red-orange inner frame.
    cards = [
        (28, 128, 268, 486, (64, 118, 164), "田径运动会", "青春向阳"),
        (282, 128, 522, 486, (86, 142, 82), "校园艺术节", "美美与共"),
        (536, 128, 776, 486, (194, 130, 62), "社团风采", "百舸争流"),
        (790, 128, 996, 486, (150, 78, 96), "志愿服务", "温暖同行"),
    ]
    f_p = load_cjk_font(26, bold=True)
    f_q = load_cjk_font(19, bold=True)
    for x0, y0, x1, y1, col, label, sub in cards:
        d.rectangle([x0, y0, x1, y1], fill=(252, 250, 246), outline=(206, 204, 198), width=2)
        d.rectangle([x0 + 10, y0 + 10, x1 - 10, y0 + 176], fill=col)
        for i in range(5):
            d.line(
                [(x0 + 26, y0 + 40 + i * 28), (x1 - 34 - i * 16, y0 + 40 + i * 28)],
                fill=tuple(min(255, c + 46) for c in col),
                width=5,
            )
        d.text((x0 + 20, y0 + 196), label, font=f_p, fill=(38, 48, 58))
        d.text((x0 + 20, y0 + 238), sub, font=f_q, fill=(146, 86, 58))
        for ly in (292, 312, 332):
            d.line([(x0 + 18, y0 + ly), (x1 - 22, y0 + ly)], fill=(198, 200, 204), width=4)
    # Warm red-orange outer frame band.
    d.rectangle([0, 0, w - 1, 10], fill=(200, 76, 40))
    d.rectangle([0, h - 11, w - 1, h - 1], fill=(200, 76, 40))
    d.rectangle([0, 0, 10, h - 1], fill=(200, 76, 40))
    d.rectangle([w - 11, 0, w - 1, h - 1], fill=(200, 76, 40))
    arr = np.asarray(pil, dtype=np.float32) + rng.normal(0, 1.0, (h, w, 3))
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_school_sign_lobby_texture(filename: str = "school_sign_lobby.png", w: int = 512, h: int = 256) -> None:
    """Double-height B6 lobby LED wall: school emblem + motto on a deep-blue gradient."""
    rng = np.random.default_rng(313)
    yy = np.linspace(0.0, 1.0, h)[:, None, None]
    xx = np.linspace(0.0, 1.0, w)[None, :, None]
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :, 0] = 14 + (1 - yy[:, :, 0]) * 26
    img[:, :, 1] = 44 + (1 - yy[:, :, 0]) * 52
    img[:, :, 2] = 104 + (1 - yy[:, :, 0]) * 96
    glow = np.exp(-(((xx[:, :, 0] - 0.30) ** 2) / 0.09 + ((yy[:, :, 0] - 0.34) ** 2) / 0.05)) * 30.0
    img = img + glow[:, :, None]
    img = img + rng.normal(0, 1.2, img.shape)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    # Blue-and-white school emblem disc on the left.
    cx, cy, r = 96, 128, 58
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(246, 248, 252), outline=(206, 214, 228), width=4)
    d.ellipse([cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10], outline=(23, 59, 120), width=5)
    for a in range(0, 360, 45):
        import math as _m
        ax = cx + _m.cos(_m.radians(a)) * 32
        ay = cy + _m.sin(_m.radians(a)) * 32
        d.ellipse([ax - 6, ay - 6, ax + 6, ay + 6], fill=(23, 59, 120))
    d.rectangle([cx - 26, cy + 6, cx + 26, cy + 20], fill=(200, 76, 40))
    # School name + motto.
    f_title = load_cjk_font(42, bold=True)
    f_sub = load_cjk_font(28, bold=True)
    d.text((186, 62), "麓山梅溪湖实验中学", font=f_title, fill=(246, 248, 252))
    d.text((188, 122), "学会生存  学会关心", font=f_sub, fill=(176, 206, 244))
    d.text((188, 164), "LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL", font=load_latin_font(15, bold=True),
           fill=(132, 166, 212))
    d.rectangle([2, 2, w - 3, h - 3], outline=(12, 22, 40), width=4)
    pil.save(OUT_DIR / filename, optimize=True)


def make_school_sign_flagpole_texture(filename: str = "school_sign_flagpole.png", w: int = 512, h: int = 128) -> None:
    """Flagpole dais plaque: blue-and-white emblem plus gilded school name."""
    rng = np.random.default_rng(317)
    base = np.full((h, w, 3), (26, 30, 38), dtype=np.float32) + rng.normal(0, 1.6, (h, w, 3))
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    cx, cy, r = 58, 64, 42
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(244, 246, 250), outline=(198, 176, 118), width=3)
    d.ellipse([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], outline=(23, 59, 120), width=4)
    for a in range(0, 360, 45):
        import math as _m
        ax = cx + _m.cos(_m.radians(a)) * 23
        ay = cy + _m.sin(_m.radians(a)) * 23
        d.ellipse([ax - 4, ay - 4, ax + 4, ay + 4], fill=(23, 59, 120))
    f = load_cjk_font(38, bold=True)
    d.text((118, 26), "麓山梅溪湖实验中学", font=f, fill=(226, 200, 138))
    d.text((120, 76), "LU SHAN MEI XI HU", font=load_latin_font(17, bold=True), fill=(168, 178, 196))
    d.rectangle([2, 2, w - 3, h - 3], outline=(198, 176, 118), width=3)
    pil.save(OUT_DIR / filename, optimize=True)


def make_rostrum_led_texture(filename: str = "rostrum_led.png", w: int = 1024, h: int = 128) -> None:
    pil = Image.new("RGB", (w, h), (22, 16, 16))
    d = ImageDraw.Draw(pil)
    for y in range(0, h, 8):
        d.line([(0, y), (w, y)], fill=(30, 22, 22), width=1)
    text = "长沙市麓山梅溪湖实验中学"
    f = load_cjk_font(54, bold=True)
    bbox = d.textbbox((0, 0), text, font=f)
    tx = (w - (bbox[2] - bbox[0])) // 2
    ty = (h - (bbox[3] - bbox[1])) // 2 - 4
    d.text((tx, ty), text, font=f, fill=(246, 98, 56))
    d.rectangle([2, 2, w - 3, h - 3], outline=(48, 34, 30), width=4)
    pil.save(OUT_DIR / filename, optimize=True)


def make_china_flag_texture(filename: str = "flag_china.png", w: int = 384, h: int = 256) -> None:
    pil = Image.new("RGB", (w, h), (218, 36, 30))
    d = ImageDraw.Draw(pil)
    gold = (250, 218, 42)

    def star(cx: float, cy: float, r_out: float, angle_off: float = -math.pi / 2) -> None:
        r_in = r_out * 0.382
        pts = []
        for i in range(10):
            a = angle_off + i * math.pi / 5
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        d.polygon(pts, fill=gold)

    star(64, 64, 34)
    for (sx, sy, ang) in [(128, 28, -0.4), (154, 56, 0.05), (154, 96, 0.45), (128, 124, 0.85)]:
        star(sx, sy, 12, ang)
    pil.save(OUT_DIR / filename, optimize=True)


def make_tower_facade_texture(
    filename: str,
    base_rgb: tuple[int, int, int],
    win_rgb: tuple[int, int, int],
    band_rgb: tuple[int, int, int] | None = None,
    balcony_rgb: tuple[int, int, int] | None = None,
    w: int = 256,
    h: int = 512,
    seed: int = 71,
) -> None:
    """Rich Changsha residential high-rise facade: stone-paint plaster, recessed window slots, balconies & belt courses."""
    rng = np.random.default_rng(seed)
    base = np.full((h, w, 3), base_rgb, dtype=np.float32)
    # Subtle vertical stone-paint weathering & plaster micro-grain
    grain = rng.normal(0.0, 2.8, (h, w, 1))
    yy = np.linspace(0.0, 1.0, h)[:, None, None]
    ao_grad = 1.0 - 0.08 * np.abs(yy - 0.45)
    base = base * ao_grad + grain
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    darker = tuple(max(0, c - 28) for c in base_rgb)
    slot_bg = tuple(max(0, c - 46) for c in base_rgb)
    belt = band_rgb or tuple(min(255, c + 24) for c in base_rgb)
    bal_col = balcony_rgb or tuple(min(255, int(c * 0.72 + 48)) for c in win_rgb)

    # Vertical architectural recessed piers / shadow grooves
    for bx in (42, 128, 214):
        d.rectangle([bx - 16, 0, bx + 16, h], fill=darker)
        d.rectangle([bx - 18, 0, bx - 16, h], fill=slot_bg)
        d.rectangle([bx + 16, 0, bx + 18, h], fill=slot_bg)

    rows, cols = 22, 6
    rh, cw = h / rows, w / cols
    for r in range(rows):
        yr0 = int(round(r * rh))
        yr1 = int(round((r + 1) * rh))
        y0 = yr0 + 4
        y1 = yr1 - 4
        # Crisp horizontal projecting stone belt course every 2 floors
        if r % 2 == 0:
            d.rectangle([0, yr0, w, yr0 + 2], fill=belt)
            d.line([(0, yr0 + 3), (w, yr0 + 3)], fill=darker, width=1)
        else:
            d.line([(0, yr0), (w, yr0)], fill=darker, width=1)

        for c in range(cols):
            x0 = int(round(c * cw + 6))
            x1 = int(round((c + 1) * cw - 6))
            # Dark recessed window reveal surround
            d.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], fill=slot_bg)
            tone = int(rng.integers(-14, 16))
            wc = tuple(max(0, min(255, ch + tone)) for ch in win_rgb)
            # Subtle warm interior curtain/lit room hint on ~22% of apartments
            if rng.random() < 0.22:
                wc = (
                    min(255, wc[0] + int(rng.integers(26, 58))),
                    min(255, wc[1] + int(rng.integers(18, 42))),
                    min(255, wc[2] + int(rng.integers(2, 18))),
                )
            d.rectangle([x0, y0, x1, y1], fill=wc)
            # Paired mullion / sliding frame divider
            xm = (x0 + x1) // 2
            d.line([(xm, y0), (xm, y1)], fill=slot_bg, width=2)
            # Twin-bay glass balcony balustrade on outer/middle bays
            if c in (0, 2, 3, 5) and (y1 - y0) >= 10:
                yb = y1 - max(4, (y1 - y0) // 2 - 1)
                d.rectangle([x0, yb, x1, y1], fill=bal_col)
                d.line([(x0, yb), (x1, yb)], fill=belt, width=1)
    pil.save(OUT_DIR / filename, optimize=True)


def make_skyline_curtain_texture(
    filename: str,
    glass_rgb: tuple[int, int, int],
    spandrel_rgb: tuple[int, int, int],
    mullion_rgb: tuple[int, int, int],
    glow_rgb: tuple[int, int, int],
    w: int = 256,
    h: int = 512,
    seed: int = 191,
) -> None:
    """Modern Meixihu CBD unitized Low-E glass curtain wall texture (crisp mullions, spandrels & blinds)."""
    rng = np.random.default_rng(seed)
    yy = np.linspace(0.0, 1.0, h)[:, None]
    xx = np.linspace(0.0, 1.0, w)[None, :]
    # Diagonal sky sheen band
    sheen = np.exp(-((xx - 0.30 + (yy - 0.36) * 0.44) ** 2) / 0.045) * 32.0
    grad = (1.0 - yy) * 28.0
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :, 0] = glass_rgb[0] + grad * 0.65 + sheen * 0.85
    img[:, :, 1] = glass_rgb[1] + grad * 0.85 + sheen * 0.95
    img[:, :, 2] = glass_rgb[2] + grad * 1.15 + sheen * 1.05
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    rows, cols = 28, 12
    rh, cw = h / rows, w / cols
    for r in range(rows):
        yr0 = int(round(r * rh))
        yr1 = int(round((r + 1) * rh))
        sp_h = max(3, int(round(rh * 0.28)))
        # Deep inter-floor spandrel shadow band
        d.rectangle([0, yr0, w, yr0 + sp_h], fill=spandrel_rgb)
        d.line([(0, yr0 + sp_h), (w, yr0 + sp_h)], fill=mullion_rgb, width=1)
        # Subtle office interior blinds / warm-cool daylight pockets
        for c in range(cols):
            xc0 = int(round(c * cw))
            xc1 = int(round((c + 1) * cw))
            roll = rng.random()
            if roll < 0.16:
                lit = tuple(min(255, int(glass_rgb[i] * 0.45 + glow_rgb[i] * 0.55 + rng.integers(-8, 10))) for i in range(3))
                d.rectangle([xc0 + 1, yr0 + sp_h + 1, xc1 - 1, yr1 - 1], fill=lit)
            elif roll < 0.34:
                # Half-lowered venetian blind accent
                bh = max(3, int((yr1 - yr0 - sp_h) * rng.uniform(0.30, 0.65)))
                blind = tuple(min(255, c_v + 24) for c_v in glass_rgb)
                d.rectangle([xc0 + 1, yr0 + sp_h + 1, xc1 - 1, yr0 + sp_h + bh], fill=blind)
    # Crisp silver aluminum vertical mullions & every 4th structural fin
    for c in range(cols):
        xm = int(round(c * cw))
        w_m = 2 if (c % 4 == 0) else 1
        d.rectangle([xm, 0, xm + w_m - 1, h], fill=mullion_rgb)
    # Fine horizontal shadow line on spandrel midpoint
    for r in range(rows):
        yr0 = int(round(r * rh))
        d.line([(0, yr0), (w, yr0)], fill=mullion_rgb, width=1)
    pil.save(OUT_DIR / filename, optimize=True)


def make_window_glass_texture(filename: str = "window_glass.png", size: int = 256) -> None:
    """Rich architectural classroom glass with subtle interior ceiling hint, blind slats & sky reflection."""
    yy = np.linspace(0.0, 1.0, size)[:, None]
    xx = np.linspace(0.0, 1.0, size)[None, :]
    sheen = np.exp(-((xx - 0.32 + (yy - 0.38) * 0.48) ** 2) / 0.032) * 34.0
    # Faint horizontal interior ceiling/blind depth cues
    blind = (np.sin(yy * 56.0) * 0.5 + 0.5) * np.where(yy < 0.28, 8.0, 0.0)
    lower_dark = np.where(yy > 0.62, -16.0 * ((yy - 0.62) / 0.38), 0.0)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 36 + (1 - yy) * 32 + sheen + blind + lower_dark * 0.5
    img[:, :, 1] = 74 + (1 - yy) * 48 + sheen + blind + lower_dark * 0.7
    img[:, :, 2] = 114 + (1 - yy) * 62 + sheen + blind * 0.8 + lower_dark
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_curtain_wall_b6_texture(filename: str = "curtain_b6.png", w: int = 512, h: int = 512) -> None:
    """B6 clear blue-green Low-E curtain wall (v2_P022479): bright classroom ceilings read through the glass."""
    img = np.zeros((h, w, 3), dtype=np.float32)
    yy = np.linspace(0.0, 1.0, h)[:, None]
    xx = np.linspace(0.0, 1.0, w)[None, :]
    sheen = np.exp(-((xx - 0.26 + (yy - 0.38) * 0.42) ** 2) / 0.045) * 30.0
    # Clear cool blue-green Low-E tint, not the old heavy azure.
    img[:, :, 0] = 52 + (1 - yy) * 26 + sheen
    img[:, :, 1] = 104 + (1 - yy) * 44 + sheen
    img[:, :, 2] = 124 + (1 - yy) * 54 + sheen
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    # 4 floor interior hints: crisp white ceiling grid + bright linear luminaires behind the glass.
    fh = h // 4
    for f in range(4):
        y_top = f * fh
        # Thin structural spandrel shadow at the slab edge.
        d.rectangle([0, y_top, w, y_top + 10], fill=(48, 84, 116))
        # Bright white classroom ceiling field seen through the glass.
        d.rectangle([0, y_top + 10, w, y_top + fh - 22], fill=(150, 186, 206))
        for lx in range(20, w - 20, 76):
            d.rectangle([lx, y_top + 26, lx + 52, y_top + 34], fill=(232, 242, 248))
        for lx in range(56, w - 20, 76):
            d.rectangle([lx, y_top + 26, lx + 52, y_top + 34], fill=(214, 232, 242))
        # Faint interior window frame transom bar.
        d.line([(0, y_top + fh - 46), (w, y_top + fh - 46)], fill=(110, 142, 166), width=2)
        # Deep blue-grey floor slab occlusion band at the bottom of each storey.
        d.rectangle([0, y_top + fh - 22, w, y_top + fh], fill=(34, 62, 92))
    pil.save(OUT_DIR / filename, optimize=True)


def make_motto_boulder_texture(filename: str = "motto_boulder.png", w: int = 768, h: int = 256) -> None:
    """Pale grey mottled granite landscape boulder inscribed '学会生存 学会关心' in crisp blue (supp_02.gif)."""
    rng = np.random.default_rng(101)
    # Multi-scale granite mottling
    low = np.array(
        Image.fromarray(np.clip(rng.normal(0, 1, (16, 48)) * 35 + 188, 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC),
        dtype=np.float32,
    )
    img = np.zeros((h, w, 3), dtype=np.float32)
    speck = rng.normal(0, 8.5, (h, w))
    img[:, :, 0] = low + speck
    img[:, :, 1] = low + 1 + speck
    img[:, :, 2] = low + 2 + speck
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    text = "学会生存  学会关心"
    f = load_calligraphy_font(74)
    bbox = d.textbbox((0, 0), text, font=f)
    tx = (w - (bbox[2] - bbox[0])) // 2
    ty = (h - (bbox[3] - bbox[1])) // 2 - 4
    d.text((tx + 2, ty + 2), text, font=f, fill=(235, 240, 245))
    d.text((tx, ty), text, font=f, fill=(24, 72, 168))
    pil.save(OUT_DIR / filename, optimize=True)


def make_shutter_door_texture(filename: str = "shutter_door.png", w: int = 256, h: int = 256) -> None:
    """Horizontal ribbed metallic rolling shutter door for garbage station."""
    img = np.full((h, w, 3), (134, 140, 146), dtype=np.float32)
    for y in range(h):
        rib = math.sin(y * (2 * math.pi / 12.0)) * 18.0
        img[y, :] += rib
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    d.rectangle([0, 0, w - 1, h - 1], outline=(72, 78, 84), width=8)
    d.rectangle([8, h - 22, w - 9, h - 8], fill=(96, 102, 108))
    pil.save(OUT_DIR / filename, optimize=True)


def make_stone_fluted_texture(filename: str = "stone_fluted.png", size: int = 256) -> None:
    """Vertical fluted cream-white precast panels on B6 white cube (supp_14.png)."""
    img = np.full((size, size, 3), (232, 228, 218), dtype=np.float32)
    for x in range(size):
        flute = math.sin(x * (2 * math.pi / 16.0)) * 7.5
        img[:, x] += flute
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    for y in (0, 128):
        d.line([(0, y), (size, y)], fill=(202, 198, 188), width=2)
    pil.save(OUT_DIR / filename, optimize=True)


def make_corridor_gallery_texture(filename: str = "corridor_gallery.png", w: int = 512, h: int = 256) -> None:
    """Bright white open-air corridor back wall with classroom door, blue transom & window (supp_16.png, supp_17.png)."""
    pil = Image.new("RGB", (w, h), (232, 232, 228))
    d = ImageDraw.Draw(pil)
    # Dark slatted ceiling overhang strip
    d.rectangle([0, 0, w, 34], fill=(64, 58, 56))
    for lx in (56, 220, 384):
        d.rectangle([lx, 12, lx + 72, 22], fill=(244, 248, 255))
    # Pale tile dado band along lower wall
    d.rectangle([0, h - 78, w, h], fill=(214, 212, 206))
    d.line([(0, h - 78), (w, h - 78)], fill=(182, 180, 174), width=3)
    # Brown wooden classroom door with upper glass window
    d.rectangle([58, 72, 132, h], fill=(122, 62, 42), outline=(82, 40, 28), width=3)
    d.rectangle([72, 92, 118, 152], fill=(42, 86, 128))
    # Large classroom corridor blue window bay
    d.rectangle([176, 86, 462, 186], fill=(38, 84, 126), outline=(52, 56, 62), width=5)
    for mx in (270, 366):
        d.line([(mx, 86), (mx, 186)], fill=(52, 56, 62), width=4)
    # Small warm orange-wood student desk silhouettes tucked beside window wall (supp_16.png!)
    for dx in (210, 310, 410):
        d.rectangle([dx, 198, dx + 52, 210], fill=(208, 146, 72))
        d.rectangle([dx + 6, 210, dx + 12, 248], fill=(116, 118, 122))
        d.rectangle([dx + 40, 210, dx + 46, 248], fill=(116, 118, 122))
    pil.save(OUT_DIR / filename, optimize=True)


def make_solar_panel_texture(filename: str = "solar_panel.png", size: int = 256) -> None:
    pil = Image.new("RGB", (size, size), (24, 40, 74))
    d = ImageDraw.Draw(pil)
    for x in range(0, size, 32):
        d.line([(x, 0), (x, size)], fill=(158, 178, 202), width=2)
    for y in range(0, size, 64):
        d.line([(0, y), (size, y)], fill=(180, 196, 214), width=3)
    d.rectangle([2, 2, size - 3, size - 3], outline=(212, 218, 224), width=5)
    pil.save(OUT_DIR / filename, optimize=True)


def main() -> None:
    # V3 Phase E1: modern slim split-face terracotta brick (2.0 m tile, 245 x 60 mm unit).
    make_modern_split_brick_texture(
        "brick_lushan_warm.png", "brick_lushan_warm_n.png", (182, 77, 52), (148, 72, 56), seed=421, variation=7.0,
    )
    make_modern_split_brick_texture(
        "brick_lushan_dark.png", "brick_lushan_dark_n.png", (143, 59, 41), (117, 52, 39), seed=451, variation=6.0,
    )
    # V3 Phase E1: bright two-tone light-granite striped courtyard paving.
    make_granite_paving_texture(
        "paving_courtyard.png", "paving_courtyard_n.png", (201, 205, 208), (219, 220, 216), (158, 163, 168),
        size=1024, normal_size=512, cols=16, rows=16, seed=77,
    )
    make_paving_texture("paving_red_brick.png", "paving_red_brick_n.png", (168, 108, 92), (196, 190, 180), rows=14, cols=8, seed=9)
    make_stone_panel_texture("stone_light.png", "stone_light_n.png", (222, 220, 214), (188, 186, 180), seed=11)
    make_stone_panel_texture("stone_warm.png", None, (212, 194, 162), (176, 160, 134), seed=13)
    make_asphalt_texture("asphalt_road.png", seed=19)
    make_lawn_texture("lawn_green.png", seed=23)
    make_turf_pitch_texture("turf_pitch.png")
    make_track_red_texture("track_red.png")
    make_basketball_court_texture("basketball_court.png")
    make_backboard_texture("backboard.png")
    make_school_sign_texture("school_sign_wall.png")
    make_motto_wall_texture("motto_wall.png")
    make_notice_board_texture("notice_board.png")
    make_rostrum_led_texture("rostrum_led.png")
    make_china_flag_texture("flag_china.png")
    # V3 Phase E1: desaturated, low-contrast Meixihu towers so they never fight the campus.
    make_tower_facade_texture(
        "tower_facade.png",
        (214, 206, 191),  # Soft warm Meixihu limestone #D6CEBF
        (78, 92, 110),
        band_rgb=(228, 224, 214),
        balcony_rgb=(138, 150, 162),
        seed=71,
    )
    make_tower_facade_texture(
        "tower_facade_cool.png",
        (196, 204, 212),  # Pale cool grey #C4CCD4
        (74, 86, 100),    # Low-saturation blue-grey glazing
        band_rgb=(222, 228, 232),
        balcony_rgb=(124, 138, 152),
        seed=79,
    )
    make_skyline_curtain_texture(
        "skyline_curtain_blue.png",
        glass_rgb=(88, 112, 136),
        spandrel_rgb=(54, 70, 88),
        mullion_rgb=(172, 184, 196),
        glow_rgb=(236, 226, 200),
        seed=191,
    )
    make_skyline_curtain_texture(
        "skyline_curtain_champagne.png",
        glass_rgb=(104, 114, 126),
        spandrel_rgb=(64, 62, 58),
        mullion_rgb=(196, 184, 162),
        glow_rgb=(246, 220, 172),
        seed=211,
    )
    make_window_glass_texture("window_glass.png")
    make_curtain_wall_b6_texture("curtain_b6.png")
    make_solar_panel_texture("solar_panel.png")
    make_motto_boulder_texture("motto_boulder.png")
    make_shutter_door_texture("shutter_door.png")
    # V3 Phase E1: double-height lobby LED wall + flagpole dais plaque (both hit TIER3_TEXT_LINE_RE).
    make_school_sign_lobby_texture("school_sign_lobby.png")
    make_school_sign_flagpole_texture("school_sign_flagpole.png")
    make_stone_fluted_texture("stone_fluted.png")
    make_corridor_gallery_texture("corridor_gallery.png")

    files = list(OUT_DIR.glob("*.png"))
    total = sum(p.stat().st_size for p in files)
    print(f"Generated {len(files)} textures in {OUT_DIR} ({total / 1024:.1f} KB total)")


if __name__ == "__main__":
    main()
