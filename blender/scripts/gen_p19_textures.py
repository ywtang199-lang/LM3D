"""Generate reproducible Phase 19 real-photo-referenced textures for campus landmarks & new interiors."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(r"D:\lsmxh\assets\textures\interiors")
OUT.mkdir(parents=True, exist_ok=True)


def load_font(candidates: tuple[str, ...], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for c in candidates:
        p = Path(c)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


BOLD = (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\msyh.ttc")
KAI = (r"C:\Windows\Fonts\STXINGKA.TTF", r"C:\Windows\Fonts\STKAITI.TTF", r"C:\Windows\Fonts\simkai.ttf")


def make_bleacher_banner() -> None:
    im = Image.new("RGB", (1024, 160), (178, 22, 28))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 1018, 154], outline=(238, 198, 92), width=4)
    f = load_font(BOLD, 66)
    txt = "做有理想  有本领  有担当"
    bbox = d.textbbox((0, 0), txt, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((1024 - tw) // 2, (160 - th) // 2 - 6), txt, fill=(252, 224, 102), font=f)
    im.save(OUT / "bleacher_banner.png", optimize=True)


def make_confucius_plaque() -> None:
    im = Image.new("RGB", (512, 360), (24, 24, 26))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 502, 350], outline=(218, 182, 92), width=6)
    d.rectangle([20, 20, 492, 340], outline=(168, 134, 62), width=2)
    ft = load_font(KAI, 72)
    title = "孔  子"
    b = d.textbbox((0, 0), title, font=ft)
    d.text(((512 - (b[2] - b[0])) // 2, 42), title, fill=(236, 202, 112), font=ft)
    fb = load_font(BOLD, 24)
    lines = [
        "学而时习之，不亦说乎。",
        "有教无类，因材施教。",
        "温故而知新，可以为师矣。",
        "学会生存 · 学会关心",
    ]
    for i, ln in enumerate(lines):
        bl = d.textbbox((0, 0), ln, font=fb)
        d.text(((512 - (bl[2] - bl[0])) // 2, 152 + i * 42), ln, fill=(224, 210, 168), font=fb)
    im.save(OUT / "confucius_plaque.png", optimize=True)


def make_honor_board() -> None:
    im = Image.new("RGB", (1024, 512), (242, 212, 128))
    d = ImageDraw.Draw(im)
    # Crimson header ribbon + outer frame (v3_013128_17.jpg!)
    d.rectangle([0, 0, 1024, 98], fill=(176, 30, 34))
    d.rectangle([8, 8, 1016, 504], outline=(166, 26, 30), width=14)
    fh = load_font(BOLD, 42)
    hdr = "麓山梅溪湖实验中学 · 教师风采光荣榜"
    b = d.textbbox((0, 0), hdr, font=fh)
    d.text(((1024 - (b[2] - b[0])) // 2, 24), hdr, fill=(255, 240, 192), font=fh)
    # 3 crisp rows of stylized campus showcase portrait cards
    pal = [(72, 112, 156), (168, 92, 74), (82, 134, 96), (118, 96, 146)]
    for r in range(3):
        for c in range(6):
            x0 = 42 + c * 158
            y0 = 122 + r * 124
            d.rectangle([x0, y0, x0 + 138, y0 + 102], fill=(250, 246, 232), outline=(188, 146, 76), width=3)
            d.rectangle([x0 + 8, y0 + 8, x0 + 130, y0 + 74], fill=pal[(r * 3 + c) % len(pal)])
            # Abstract silhouette bust + light sky strip
            d.ellipse([x0 + 52, y0 + 16, x0 + 86, y0 + 50], fill=(242, 224, 206))
            d.chord([x0 + 34, y0 + 48, x0 + 104, y0 + 96], 180, 360, fill=(242, 244, 248))
            d.rectangle([x0 + 18, y0 + 82, x0 + 120, y0 + 92], fill=(166, 128, 72))
    im.save(OUT / "honor_board.png", optimize=True)


def make_motto_vertical_blue() -> None:
    im = Image.new("RGB", (256, 1024), (244, 245, 242))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 248, 1016], outline=(22, 68, 148), width=10)
    chars = list("做豪迈的中国人")
    f = load_font(KAI, 108)
    for i, ch in enumerate(chars):
        b = d.textbbox((0, 0), ch, font=f)
        tw = b[2] - b[0]
        d.text(((256 - tw) // 2, 48 + i * 132), ch, fill=(18, 62, 144), font=f)
    im.save(OUT / "motto_vertical_blue.png", optimize=True)


def make_art_paintings() -> None:
    # A: Lush Changsha lakeside watercolor landscape
    im = Image.new("RGB", (384, 288), (156, 198, 228))
    d = ImageDraw.Draw(im)
    d.ellipse([268, 28, 336, 96], fill=(252, 232, 168))
    d.polygon([(0, 178), (92, 106), (186, 152), (288, 92), (384, 168), (384, 288), (0, 288)], fill=(86, 134, 118))
    d.polygon([(0, 206), (124, 142), (248, 186), (384, 146), (384, 288), (0, 288)], fill=(104, 156, 78))
    d.rectangle([0, 212, 384, 288], fill=(82, 148, 186))
    for i in range(6):
        y = 224 + i * 10
        d.line([(20 + i * 18, y), (168 + i * 24, y)], fill=(212, 236, 248), width=3)
    d.ellipse([36, 148, 118, 218], fill=(64, 128, 52))
    d.ellipse([66, 162, 146, 224], fill=(208, 92, 82))
    d.rectangle([0, 0, 383, 287], outline=(238, 232, 218), width=14)
    im.save(OUT / "art_painting_a.png", optimize=True)

    # B: Warm sunlit still-life fruit & ceramic vase
    im2 = Image.new("RGB", (384, 288), (226, 192, 138))
    d2 = ImageDraw.Draw(im2)
    d2.rectangle([0, 182, 384, 288], fill=(164, 108, 72))
    d2.polygon([(142, 72), (206, 72), (228, 196), (124, 196)], fill=(64, 108, 152))
    d2.ellipse([136, 120, 218, 208], fill=(78, 126, 174))
    d2.ellipse([162, 42, 214, 96], fill=(238, 184, 62))
    d2.ellipse([122, 54, 174, 104], fill=(214, 78, 74))
    d2.ellipse([212, 168, 274, 226], fill=(228, 72, 54))
    d2.ellipse([256, 180, 314, 232], fill=(238, 162, 44))
    d2.ellipse([82, 178, 142, 230], fill=(138, 178, 66))
    d2.rectangle([0, 0, 383, 287], outline=(238, 232, 218), width=14)
    im2.save(OUT / "art_painting_b.png", optimize=True)


def make_classroom_textures() -> None:
    # Smartboard + dual green chalkboards (v4_013350_05.jpg!)
    im = Image.new("RGB", (1024, 340), (38, 86, 60))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1024, 340], outline=(168, 174, 178), width=10)
    # Center glowing Seewo smartboard panel
    d.rectangle([292, 22, 732, 318], fill=(236, 240, 246), outline=(54, 60, 68), width=10)
    d.rectangle([310, 40, 714, 90], fill=(28, 78, 148))
    fs = load_font(BOLD, 28)
    d.text((334, 48), "高二晚自习 · 学习任务看板", fill=(250, 252, 255), font=fs)
    for row in range(5):
        y = 112 + row * 36
        d.rectangle([322, y, 698, y + 22], fill=(208, 220, 236) if row % 2 == 0 else (226, 234, 244))
        d.rectangle([332, y + 6, 488 + (row % 3) * 40, y + 16], fill=(56, 98, 152))
    # Subtle chalk equations/notes on left & right boards
    fc = load_font(BOLD, 22)
    for i, ln in enumerate(["数学：解析几何", "P124  1-6题", "晚自习保持安静"]):
        d.text((34, 72 + i * 56), ln, fill=(224, 238, 224), font=fc)
    for i, ln in enumerate(["语文：文言复习", "背诵《劝学》", "英语听力 21:00"]):
        d.text((766, 72 + i * 56), ln, fill=(224, 238, 224), font=fc)
    im.save(OUT / "classroom_smartboard.png", optimize=True)

    # White motto banner above blackboard: 学会生存 ★ 学会关心
    im2 = Image.new("RGB", (1024, 160), (242, 242, 238))
    d2 = ImageDraw.Draw(im2)
    # Center red national flag box
    d2.rectangle([450, 32, 574, 128], fill=(206, 28, 28))
    d2.ellipse([468, 48, 494, 74], fill=(252, 218, 56))
    fk = load_font(KAI, 72)
    d2.text((76, 40), "学会生存", fill=(26, 46, 86), font=fk)
    d2.text((642, 40), "学会关心", fill=(26, 46, 86), font=fk)
    im2.save(OUT / "classroom_motto_banner.png", optimize=True)


if __name__ == "__main__":
    make_bleacher_banner()
    make_confucius_plaque()
    make_honor_board()
    make_motto_vertical_blue()
    make_art_paintings()
    make_classroom_textures()
    print("Generated Phase 19 textures in", OUT)
