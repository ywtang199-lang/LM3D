"""Generate crisp, stylized semi-realistic procedural textures for the campus MVP.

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
    candidates = [
        "C:/Windows/Fonts/STXINGKA.TTF",  # fallback checked only for sign calligraphy option
    ]
    if bold:
        font_paths = [
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyh.ttc",
        ]
    else:
        font_paths = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
        ]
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


def make_brick_texture(filename: str, base_rgb: tuple[int, int, int], mortar_rgb: tuple[int, int, int],
                       size: int = 512, rows: int = 16, cols: int = 8, seed: int = 42,
                       variation: float = 16.0) -> None:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = mortar_rgb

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
            brick_col = np.array([
                base_rgb[0] + tone + r_shift,
                base_rgb[1] + tone * 0.7,
                base_rgb[2] + tone * 0.55,
            ], dtype=np.float32)
            cx0 = max(0, x0)
            cx1 = min(size, x1)
            if cx1 > cx0 and y1 > y0:
                patch = brick_col[None, None, :] + rng.normal(0, 3.2, (y1 - y0, cx1 - cx0, 3))
                img[y0:y1, cx0:cx1] = patch

    # Subtle vertical weathering gradient for architectural richness (seamless-ish wave)
    ys = np.linspace(0, 2 * math.pi, size, endpoint=False)
    wave = (np.sin(ys) * 3.0)[:, None, None]
    img = np.clip(img + wave, 0, 255).astype(np.uint8)
    Image.fromarray(img).save(OUT_DIR / filename, optimize=True)


def make_paving_texture(filename: str, base_rgb: tuple[int, int, int], grout_rgb: tuple[int, int, int],
                        size: int = 512, rows: int = 12, cols: int = 6, seed: int = 7,
                        herringbone_shift: bool = True) -> None:
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = grout_rgb
    rh = size // rows
    cw = size // cols
    gap = 2
    for r in range(rows):
        y0 = r * rh + gap
        y1 = min(size, (r + 1) * rh)
        off = (cw // 2) if (herringbone_shift and r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = max(0, c * cw + off + gap)
            x1 = min(size, (c + 1) * cw + off)
            if x1 <= x0 or y1 <= y0:
                continue
            tone = rng.uniform(-9, 9)
            col = np.array([base_rgb[0] + tone, base_rgb[1] + tone, base_rgb[2] + tone * 0.9])
            img[y0:y1, x0:x1] = col + rng.normal(0, 2.5, (y1 - y0, x1 - x0, 3))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_stone_panel_texture(filename: str, base_rgb: tuple[int, int, int], seam_rgb: tuple[int, int, int],
                             size: int = 512, seed: int = 11) -> None:
    rng = np.random.default_rng(seed)
    img = np.full((size, size, 3), base_rgb, dtype=np.float32)
    img += rng.normal(0, 3.0, img.shape)
    rows, cols = 4, 4
    rh, cw = size // rows, size // cols
    for r in range(rows):
        for c in range(cols):
            shift = rng.uniform(-4.5, 4.5)
            img[r * rh:(r + 1) * rh, c * cw:(c + 1) * cw] += shift
    for r in range(rows):
        y = r * rh
        img[y:y + 2, :] = seam_rgb
    for c in range(cols):
        x = c * cw
        img[:, x:x + 2] = seam_rgb
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_asphalt_texture(filename: str, size: int = 512, seed: int = 19) -> None:
    rng = np.random.default_rng(seed)
    base = np.full((size, size, 3), (62, 65, 70), dtype=np.float32)
    speck = rng.normal(0, 6.0, (size, size, 1))
    img = np.clip(base + speck, 0, 255).astype(np.uint8)
    Image.fromarray(img).save(OUT_DIR / filename, optimize=True)


def make_lawn_texture(filename: str, size: int = 512, seed: int = 23) -> None:
    """Natural smooth campus lawn without obvious periodic polka-dot tiling."""
    rng = np.random.default_rng(seed)
    # Multi-scale low-frequency noise blurred softly via down-up sampling for organic grass variation
    low_a = rng.normal(0.0, 1.0, (16, 16)).astype(np.float32)
    low_b = rng.normal(0.0, 1.0, (32, 32)).astype(np.float32)
    a_img = np.array(Image.fromarray(np.clip(low_a * 40 + 128, 0, 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), dtype=np.float32) - 128.0
    b_img = np.array(Image.fromarray(np.clip(low_b * 30 + 128, 0, 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), dtype=np.float32) - 128.0
    variation = a_img * 0.14 + b_img * 0.10
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 68 + variation * 0.65 + rng.normal(0, 2.2, (size, size))
    img[:, :, 1] = 116 + variation * 0.95 + rng.normal(0, 2.8, (size, size))
    img[:, :, 2] = 52 + variation * 0.45 + rng.normal(0, 1.8, (size, size))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def make_turf_pitch_texture(filename: str = "turf_pitch.png", w: int = 640, h: int = 960) -> None:
    """50m x 74m football pitch with 14 alternating mowed stripes + crisp white pitch lines (lean file size)."""
    rng = np.random.default_rng(31)
    img = np.zeros((h, w, 3), dtype=np.float32)
    stripes = 14
    stripe_h = h / stripes
    light = np.array([62, 134, 52], dtype=np.float32)
    dark = np.array([40, 100, 41], dtype=np.float32)
    for s in range(stripes):
        y0 = int(round(s * stripe_h))
        y1 = int(round((s + 1) * stripe_h))
        col = light if s % 2 == 0 else dark
        img[y0:y1, :] = col
    img += rng.normal(0, 1.1, img.shape)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    white = (242, 245, 242)
    mx = int(w * 0.055)
    my = int(h * 0.045)
    x0, y0, x1, y1 = mx, my, w - mx, h - my
    pw, ph = x1 - x0, y1 - y0
    lw = 4

    # Outer touchlines & goal lines
    d.rectangle([x0, y0, x1, y1], outline=white, width=lw)
    # Halfway line
    cy = (y0 + y1) // 2
    cx = (x0 + x1) // 2
    d.line([(x0, cy), (x1, cy)], fill=white, width=lw)
    # Center circle & spot
    r_center = int(pw * 0.165)
    d.ellipse([cx - r_center, cy - r_center, cx + r_center, cy + r_center], outline=white, width=lw)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=white)

    # Penalty areas (top & bottom)
    pen_w = int(pw * 0.58)
    pen_h = int(ph * 0.155)
    six_w = int(pw * 0.27)
    six_h = int(ph * 0.055)
    spot_off = int(ph * 0.105)
    arc_r = int(pw * 0.135)

    # Top goal
    d.rectangle([cx - pen_w // 2, y0, cx + pen_w // 2, y0 + pen_h], outline=white, width=lw)
    d.rectangle([cx - six_w // 2, y0, cx + six_w // 2, y0 + six_h], outline=white, width=lw)
    d.ellipse([cx - 4, y0 + spot_off - 4, cx + 4, y0 + spot_off + 4], fill=white)
    d.arc([cx - arc_r, y0 + spot_off - arc_r, cx + arc_r, y0 + spot_off + arc_r], start=36, end=144, fill=white, width=lw)

    # Bottom goal
    d.rectangle([cx - pen_w // 2, y1 - pen_h, cx + pen_w // 2, y1], outline=white, width=lw)
    d.rectangle([cx - six_w // 2, y1 - six_h, cx + six_w // 2, y1], outline=white, width=lw)
    d.ellipse([cx - 4, y1 - spot_off - 4, cx + 4, y1 - spot_off + 4], fill=white)
    d.arc([cx - arc_r, y1 - spot_off - arc_r, cx + arc_r, y1 - spot_off + arc_r], start=216, end=324, fill=white, width=lw)

    # Corner arcs
    cr = 16
    d.arc([x0 - cr, y0 - cr, x0 + cr, y0 + cr], start=0, end=90, fill=white, width=3)
    d.arc([x1 - cr, y0 - cr, x1 + cr, y0 + cr], start=90, end=180, fill=white, width=3)
    d.arc([x0 - cr, y1 - cr, x0 + cr, y1 + cr], start=270, end=360, fill=white, width=3)
    d.arc([x1 - cr, y1 - cr, x1 + cr, y1 + cr], start=180, end=270, fill=white, width=3)

    pil.save(OUT_DIR / filename, optimize=True)


def make_track_red_texture(filename: str = "track_red.png", w: int = 512, h: int = 512) -> None:
    rng = np.random.default_rng(37)
    base = np.full((h, w, 3), (186, 86, 70), dtype=np.float32)
    base += rng.normal(0, 4.2, base.shape)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    # 6 crisp lane lines along U (radial across width)
    lanes = 6
    for i in range(lanes + 1):
        x = int(i * (w - 4) / lanes) + 1
        d.line([(x, 0), (x, h)], fill=(238, 240, 240), width=4)
    pil.save(OUT_DIR / filename, optimize=True)


def make_basketball_court_texture(filename: str = "basketball_court.png", w: int = 640, h: int = 1024) -> None:
    """Single full outdoor court matching real reference photos: sky-blue court + terracotta-red outer/paint."""
    rng = np.random.default_rng(43)
    red_apron = np.array([178, 88, 70], dtype=np.float32)
    blue_court = np.array([62, 120, 168], dtype=np.float32)
    red_paint = np.array([182, 92, 74], dtype=np.float32)

    img = np.broadcast_to(red_apron, (h, w, 3)).copy()
    img += rng.normal(0, 2.8, img.shape)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    mx = int(w * 0.085)
    my = int(h * 0.06)
    x0, y0, x1, y1 = mx, my, w - mx, h - my
    cw, ch = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    white = (242, 245, 248)
    lw = 5

    # Playing floor sky blue
    d.rectangle([x0, y0, x1, y1], fill=tuple(int(v) for v in blue_court), outline=white, width=lw)

    # Keys (paint) in terracotta red
    key_w = int(cw * 0.34)
    key_h = int(ch * 0.21)
    ft_r = int(key_w * 0.38)
    # Top key
    d.rectangle([cx - key_w // 2, y0, cx + key_w // 2, y0 + key_h], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)
    d.ellipse([cx - ft_r, y0 + key_h - ft_r, cx + ft_r, y0 + key_h + ft_r], outline=white, width=lw)
    # Bottom key
    d.rectangle([cx - key_w // 2, y1 - key_h, cx + key_w // 2, y1], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)
    d.ellipse([cx - ft_r, y1 - key_h - ft_r, cx + ft_r, y1 - key_h + ft_r], outline=white, width=lw)

    # Three-point arcs
    tp_r = int(cw * 0.43)
    d.arc([cx - tp_r, y0 - int(tp_r * 0.35), cx + tp_r, y0 + int(tp_r * 1.45)], start=12, end=168, fill=white, width=lw)
    d.arc([cx - tp_r, y1 - int(tp_r * 1.45), cx + tp_r, y1 + int(tp_r * 0.35)], start=192, end=348, fill=white, width=lw)

    # Center line & circle
    d.line([(x0, cy), (x1, cy)], fill=white, width=lw)
    cr = int(cw * 0.13)
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=tuple(int(v) for v in red_paint), outline=white, width=lw)

    # Re-stroke outer border crisp
    d.rectangle([x0, y0, x1, y1], outline=white, width=lw)

    pil.save(OUT_DIR / filename, optimize=True)


def make_school_sign_texture(filename: str = "school_sign_wall.png", w: int = 1024, h: int = 256) -> None:
    """Iconic main gate stone sign wall: 麓山梅溪湖实验中学 / LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL."""
    rng = np.random.default_rng(53)
    base = np.full((h, w, 3), (206, 208, 212), dtype=np.float32)
    base += rng.normal(0, 2.5, base.shape)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)

    # Subtle precast vertical stone joints
    for x in range(128, w, 128):
        d.line([(x, 0), (x, h)], fill=(184, 187, 192), width=2)
    d.rectangle([0, 0, w - 1, h - 1], outline=(168, 171, 176), width=4)

    title = "麓山梅溪湖实验中学"
    sub = "LUSHAN MEIXIHU EXPERIMENTAL HIGH SCHOOL"
    f_cn = load_calligraphy_font(84)
    f_en = load_latin_font(23, bold=True)

    # Drop shadow + dark metallic navy-charcoal lettering
    bbox_cn = d.textbbox((0, 0), title, font=f_cn)
    tw_cn = bbox_cn[2] - bbox_cn[0]
    tx_cn = (w - tw_cn) // 2
    ty_cn = 48
    d.text((tx_cn + 3, ty_cn + 3), title, font=f_cn, fill=(130, 134, 140))
    d.text((tx_cn, ty_cn), title, font=f_cn, fill=(28, 36, 48))

    bbox_en = d.textbbox((0, 0), sub, font=f_en)
    tw_en = bbox_en[2] - bbox_en[0]
    tx_en = (w - tw_en) // 2
    ty_en = 158
    d.text((tx_en, ty_en), sub, font=f_en, fill=(36, 44, 58))

    pil.save(OUT_DIR / filename, optimize=True)


def make_rostrum_led_texture(filename: str = "rostrum_led.png", w: int = 1024, h: int = 128) -> None:
    """Dark LED display banner with crisp glowing amber-red text matching rostrum_canopy_front.webp."""
    pil = Image.new("RGB", (w, h), (22, 16, 16))
    d = ImageDraw.Draw(pil)
    # Subtle LED matrix grid
    for y in range(0, h, 8):
        d.line([(0, y), (w, y)], fill=(30, 22, 22), width=1)
    text = "长沙市麓山梅溪湖实验中学"
    f = load_cjk_font(54, bold=True)
    bbox = d.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w - tw) // 2
    ty = (h - th) // 2 - 4
    d.text((tx, ty), text, font=f, fill=(242, 92, 58))
    d.rectangle([2, 2, w - 3, h - 3], outline=(48, 34, 30), width=4)
    pil.save(OUT_DIR / filename, optimize=True)


def make_tower_facade_texture(filename: str = "tower_facade.png", w: int = 256, h: int = 512) -> None:
    """Muted beige/grey distant high-rise residential tower facade with subtle windows."""
    rng = np.random.default_rng(71)
    base = np.full((h, w, 3), (194, 184, 168), dtype=np.float32)
    pil = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    # Vertical recess bands
    for bx in (42, 128, 214):
        d.rectangle([bx - 12, 0, bx + 12, h], fill=(176, 166, 152))
    rows, cols = 22, 6
    rh, cw = h / rows, w / cols
    for r in range(rows):
        y0 = int(r * rh + 5)
        y1 = int((r + 1) * rh - 5)
        # Subtle floor slab line
        d.line([(0, int(r * rh)), (w, int(r * rh))], fill=(170, 162, 150), width=1)
        for c in range(cols):
            x0 = int(c * cw + 8)
            x1 = int((c + 1) * cw - 8)
            tone = int(rng.integers(-10, 14))
            win_col = (108 + tone, 124 + tone, 142 + tone)
            d.rectangle([x0, y0, x1, y1], fill=win_col)
    pil.save(OUT_DIR / filename, optimize=True)


def make_window_glass_texture(filename: str = "window_glass.png", size: int = 256) -> None:
    """Subtle sky-tinted reflective architectural glass pane with soft vertical gradient."""
    yy = np.linspace(0.0, 1.0, size)[:, None]
    xx = np.linspace(0.0, 1.0, size)[None, :]
    sheen = np.exp(-((xx - 0.35 + (yy - 0.4) * 0.45) ** 2) / 0.04) * 28.0
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 44 + (1 - yy) * 34 + sheen
    img[:, :, 1] = 88 + (1 - yy) * 48 + sheen
    img[:, :, 2] = 132 + (1 - yy) * 58 + sheen
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT_DIR / filename, optimize=True)


def main() -> None:
    make_brick_texture("brick_warm.png", base_rgb=(172, 74, 52), mortar_rgb=(126, 56, 42), seed=42, variation=16.0)
    make_brick_texture("brick_dark.png", base_rgb=(140, 58, 42), mortar_rgb=(104, 46, 34), seed=45, variation=14.0)
    make_paving_texture("paving_courtyard.png", base_rgb=(196, 192, 184), grout_rgb=(156, 152, 146), rows=10, cols=6, seed=7)
    make_paving_texture("paving_red_brick.png", base_rgb=(168, 108, 92), grout_rgb=(196, 190, 180), rows=14, cols=8, seed=9)
    make_stone_panel_texture("stone_light.png", base_rgb=(220, 218, 212), seam_rgb=(188, 186, 180), seed=11)
    make_stone_panel_texture("stone_warm.png", base_rgb=(210, 192, 160), seam_rgb=(176, 160, 134), seed=13)
    make_asphalt_texture("asphalt_road.png", seed=19)
    make_lawn_texture("lawn_green.png", seed=23)
    make_turf_pitch_texture("turf_pitch.png")
    make_track_red_texture("track_red.png")
    make_basketball_court_texture("basketball_court.png")
    make_school_sign_texture("school_sign_wall.png")
    make_rostrum_led_texture("rostrum_led.png")
    make_tower_facade_texture("tower_facade.png")
    make_window_glass_texture("window_glass.png")

    total = sum(p.stat().st_size for p in OUT_DIR.glob("*.png"))
    print(f"Generated {len(list(OUT_DIR.glob('*.png')))} textures in {OUT_DIR} ({total / 1024:.1f} KB total)")


if __name__ == "__main__":
    main()
