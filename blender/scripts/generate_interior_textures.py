"""Generate lightweight, crisp, photo-accurate textures for Phase 8 walkable campus interiors."""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2] / "assets" / "textures" / "interiors"
OUT.mkdir(parents=True, exist_ok=True)


def load_font(size: int, bold: bool = False):
    cands = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\STZHONGS.TTF"]
        if bold
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\STKAITI.TTF"]
    )
    for p in cands:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def make_aud_led_stage() -> None:
    w, h = 1024, 512
    arr = np.zeros((h, w, 3), dtype=np.float32)
    y = np.linspace(0, 1, h)[:, None]
    arr[:, :, 0] = 246 - y * 14
    arr[:, :, 1] = 250 - y * 8
    arr[:, :, 2] = 255
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)

    # Top-left mini emblem + school name
    d.ellipse((34, 24, 72, 62), fill=(36, 118, 198))
    d.ellipse((46, 32, 66, 52), fill=(235, 245, 255))
    f_sm = load_font(22, bold=True)
    d.text((84, 30), "长沙市麓山梅溪湖实验中学", fill=(42, 92, 152), font=f_sm)

    # Main banner title (crisp deep blue so it never washes out under auditorium LEDs!)
    f_title = load_font(44, bold=True)
    title = "长沙市麓山梅溪湖实验中学鹿鸣合唱团"
    bb = d.textbbox((0, 0), title, font=f_title)
    d.text(((w - (bb[2] - bb[0])) // 2, 74), title, fill=(36, 98, 168), font=f_title)

    # Large sky-blue choir crest emblem (exact visual anchor from f3c4d9af!)
    cx, cy, r = w // 2, 318, 156
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(42, 132, 206))
    d.ellipse((cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14), outline=(235, 248, 255), width=4)
    # Stylized piano keys + musical treble sweep inside crest
    for k in range(7):
        kx = cx - 96 + k * 28
        d.rectangle((kx, cy + 16, kx + 22, cy + 92), fill=(242, 250, 255), outline=(72, 150, 210), width=2)
    d.arc((cx - 98, cy - 86, cx + 98, cy + 56), 192, 348, fill=(255, 255, 255), width=10)
    d.line([(cx - 46, cy + 10), (cx - 12, cy - 66), (cx + 38, cy - 12), (cx + 80, cy - 72)], fill=(255, 255, 255), width=9)
    f_crest = load_font(22, bold=True)
    c_txt = "鹿鸣合唱团"
    cbb = d.textbbox((0, 0), c_txt, font=f_crest)
    d.text((cx - (cbb[2] - cbb[0]) // 2, cy - 118), c_txt, fill=(245, 252, 255), font=f_crest)
    im.save(OUT / "aud_led_stage.png", optimize=True)


def make_canteen_menu() -> None:
    w, h = 1024, 192
    im = Image.new("RGB", (w, h), (18, 14, 16))
    d = ImageDraw.Draw(im)
    labels = ["营养早餐", "特色小炒", "湘味粉面", "自选套餐", "滋补汤粥", "鲜食果饮"]
    bw = w // len(labels)
    f_hdr = load_font(30, bold=True)
    f_sub = load_font(15, bold=False)
    for i, lab in enumerate(labels):
        x0 = i * bw + 10
        x1 = (i + 1) * bw - 10
        d.rounded_rectangle((x0, 14, x1, h - 14), radius=8, fill=(22, 10, 12), outline=(218, 42, 34), width=5)
        bb = d.textbbox((0, 0), lab, font=f_hdr)
        d.text(((x0 + x1 - (bb[2] - bb[0])) // 2, 40), lab, fill=(255, 76, 56), font=f_hdr)
        sub = f"窗口 0{i + 1} · 刷卡取餐"
        sb = d.textbbox((0, 0), sub, font=f_sub)
        d.text(((x0 + x1 - (sb[2] - sb[0])) // 2, 106), sub, fill=(255, 190, 140), font=f_sub)
    im.save(OUT / "canteen_menu.png", optimize=True)


def make_gym_floor() -> None:
    w, h = 1024, 1024
    rng = np.random.default_rng(77)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    # Pale honey-maple wood planks running horizontally
    plank_h = 16
    for py in range(0, h, plank_h):
        shade = rng.uniform(-7, 7)
        arr[py:py + plank_h, :, 0] = 228 + shade
        arr[py:py + plank_h, :, 1] = 212 + shade * 0.9
        arr[py:py + plank_h, :, 2] = 182 + shade * 0.75
        arr[py:py + 1, :, :] -= 18
    # Subtle grain shimmer
    xs = np.linspace(0, 18 * math.pi, w)[None, :]
    grain = np.sin(xs) * 2.5 + rng.normal(0, 2.0, (h, w))
    arr += grain[:, :, None]
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)

    # Crisp royal-blue indoor court markings matching d3dc41d6 & 0c0f8c6a!
    line_c = (48, 92, 168)
    m = 68
    d.rectangle((m, m, w - m, h - m), outline=line_c, width=10)
    d.line([(m, h // 2), (w - m, h // 2)], fill=line_c, width=8)
    # Center circle
    cr = 92
    d.ellipse((w // 2 - cr, h // 2 - cr, w // 2 + cr, h // 2 + cr), outline=line_c, width=9)
    d.ellipse((w // 2 - 22, h // 2 - 22, w // 2 + 22, h // 2 + 22), outline=line_c, width=6)
    # North & South painted keys + free-throw circles + 3-point arcs
    kw, kh = 196, 200
    d.rectangle((w // 2 - kw // 2, m, w // 2 + kw // 2, m + kh), outline=line_c, width=8)
    d.ellipse((w // 2 - 74, m + kh - 74, w // 2 + 74, m + kh + 74), outline=line_c, width=7)
    d.arc((w // 2 - 290, m - 210, w // 2 + 290, m + 360), 0, 180, fill=line_c, width=8)
    d.rectangle((w // 2 - kw // 2, h - m - kh, w // 2 + kw // 2, h - m), outline=line_c, width=8)
    d.ellipse((w // 2 - 74, h - m - kh - 74, w // 2 + 74, h - m - kh + 74), outline=line_c, width=7)
    d.arc((w // 2 - 290, h - m - 360, w // 2 + 290, h - m + 210), 180, 360, fill=line_c, width=8)
    im.save(OUT / "gym_floor.png", optimize=True)


def make_acoustic_slat(path: Path, slogan: bool = False) -> None:
    w, h = (1024, 192) if slogan else (512, 512)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    x = np.arange(w)[None, :]
    rib = (np.sin(x * 0.95) * 6.0)
    arr[:, :, 0] = 224 + rib
    arr[:, :, 1] = 217 + rib
    arr[:, :, 2] = 204 + rib * 0.9
    if not slogan:
        for sy in (128, 256, 384):
            arr[sy:sy + 3, :, :] -= 28
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if slogan:
        d = ImageDraw.Draw(im)
        f = load_font(86, bold=True)
        txt = "更快     更高     更强"
        bb = d.textbbox((0, 0), txt, font=f)
        d.text(((w - (bb[2] - bb[0])) // 2, (h - (bb[3] - bb[1])) // 2 - 12), txt, fill=(182, 34, 30), font=f)
        # Subtle grey vent grilles under slogan (matches 0c0f8c6a!)
        for vx in (210, 480, 740):
            d.rectangle((vx, h - 30, vx + 130, h - 10), fill=(166, 166, 162), outline=(120, 120, 118), width=2)
    im.save(path, optimize=True)


def make_dorm_quilt() -> None:
    w, h = 512, 512
    rng = np.random.default_rng(12)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    # Deep navy-indigo school bedding matching 2914de86!
    arr[:, :, 0] = 52
    arr[:, :, 1] = 50
    arr[:, :, 2] = 104
    noise = rng.normal(0, 6.0, (h, w, 1))
    arr += noise
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y in range(28, h, 56):
        d.line([(0, y), (w, y)], fill=(86, 84, 152), width=3)
    d.ellipse((190, 200, 322, 332), outline=(218, 224, 248), width=4)
    d.text((208, 252), "麓山梅溪", fill=(224, 232, 252), font=load_font(22, bold=True))
    im.save(OUT / "dorm_quilt.png", optimize=True)


def make_tile_floor() -> None:
    w, h = 512, 512
    rng = np.random.default_rng(33)
    arr = np.full((h, w, 3), 218.0, dtype=np.float32) + rng.normal(0, 3.2, (h, w, 1))
    for g in range(0, w, 128):
        arr[g:g + 2, :, :] = 178
        arr[:, g:g + 2, :] = 178
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(OUT / "tile_floor_light.png", optimize=True)


def make_ceiling_grid() -> None:
    w, h = 512, 512
    im = Image.new("RGB", (w, h), (236, 239, 242))
    d = ImageDraw.Draw(im)
    for g in range(0, w, 64):
        d.line([(g, 0), (g, h)], fill=(204, 209, 214), width=2)
        d.line([(0, g), (w, g)], fill=(204, 209, 214), width=2)
    # Recessed glowing bright white square LED panel lights
    for py in (64, 320):
        for px in (64, 320):
            d.rectangle((px + 4, py + 4, px + 124, py + 124), fill=(255, 255, 255), outline=(210, 220, 228), width=3)
    im.save(OUT / "ceiling_grid.png", optimize=True)


def make_stage_curtain() -> None:
    w, h = 512, 512
    x = np.linspace(0, 12 * math.pi, w)[None, :]
    fold = 0.55 + 0.45 * np.sin(x)
    y = np.linspace(1.0, 0.72, h)[:, None]
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 165 * fold * y
    arr[:, :, 1] = 18 * fold * y
    arr[:, :, 2] = 24 * fold * y
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(OUT / "stage_curtain.png", optimize=True)


def make_chair_cover() -> None:
    w, h = 256, 256
    im = Image.new("RGB", (w, h), (238, 240, 246))
    d = ImageDraw.Draw(im)
    d.ellipse((92, 66, 164, 138), fill=(36, 72, 132))
    d.ellipse((106, 78, 152, 124), fill=(238, 240, 246))
    d.text((66, 152), "麓山梅溪湖", fill=(42, 74, 126), font=load_font(22, bold=True))
    im.save(OUT / "chair_cover.png", optimize=True)


def make_pine_wood() -> None:
    w, h = 512, 512
    rng = np.random.default_rng(91)
    y = np.linspace(0, 22 * math.pi, h)[:, None]
    x = np.linspace(0, 4 * math.pi, w)[None, :]
    wave = np.sin(y + np.sin(x) * 1.4) * 10.0 + rng.normal(0, 2.5, (h, w))
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = 216 + wave
    arr[:, :, 1] = 172 + wave * 0.85
    arr[:, :, 2] = 112 + wave * 0.65
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(OUT / "pine_wood.png", optimize=True)


def make_back_gate_sign() -> None:
    w, h = 768, 128
    im = Image.new("RGB", (w, h), (22, 54, 92))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, w - 6, h - 6), outline=(228, 212, 174), width=3)
    f = load_font(44, bold=True)
    txt = "麓山梅溪湖实验中学 · 北门"
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((w - (bb[2] - bb[0])) // 2, (h - (bb[3] - bb[1])) // 2 - 8), txt, fill=(248, 246, 240), font=f)
    im.save(OUT / "back_gate_sign.png", optimize=True)


def main() -> None:
    make_aud_led_stage()
    make_canteen_menu()
    make_gym_floor()
    make_acoustic_slat(OUT / "acoustic_slat.png", slogan=False)
    make_acoustic_slat(OUT / "gym_slogan_wall.png", slogan=True)
    make_dorm_quilt()
    make_tile_floor()
    make_ceiling_grid()
    make_stage_curtain()
    make_chair_cover()
    make_pine_wood()
    make_back_gate_sign()
    total = sum(p.stat().st_size for p in OUT.glob("*.png"))
    print(f"Generated {len(list(OUT.glob('*.png')))} interior textures ({total/1024:.1f} KiB) in {OUT}")


if __name__ == "__main__":
    main()
