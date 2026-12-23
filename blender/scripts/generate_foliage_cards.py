"""Generate lush 2x-supersampled RGBA alpha-cutout botanical leaf-spray cards (zero floating leaves)."""
from __future__ import annotations

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parents[2] / "assets" / "textures" / "foliage"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _draw_leaf(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    length: float,
    width: float,
    angle: float,
    base_rgb: tuple[int, int, int],
    tip_rgb: tuple[int, int, int],
    vein_rgb: tuple[int, int, int],
    petiole: bool = True,
) -> None:
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    def rot(lx: float, ly: float) -> tuple[float, float]:
        return (cx + lx * cos_a - ly * sin_a, cy + lx * sin_a + ly * cos_a)

    if petiole:
        draw.line([rot(-0.14 * length, 0.0), rot(0.05 * length, 0.0)], fill=(*vein_rgb, 255), width=max(2, int(width * 0.10)))

    # Smooth 16-vertex botanical ovate-lanceolate leaf contour
    pts = []
    for k in range(16):
        u = k / 8.0 if k <= 8 else (16 - k) / 8.0
        side = 1.0 if k < 8 else -1.0
        # Natural bell-taper profile peaking around 38% length
        w_env = math.sin(math.pi * (u ** 0.78)) * 0.50
        pts.append(rot(u * length, side * w_env * width))

    draw.polygon(pts, fill=(*base_rgb, 255))
    # Soft sunlit upper half highlight along blade
    hi_pts = [
        rot(0.18 * length, 0.0),
        rot(0.45 * length, 0.36 * width),
        rot(0.76 * length, 0.24 * width),
        rot(1.0 * length, 0.0),
        rot(0.55 * length, -0.06 * width),
    ]
    draw.polygon(hi_pts, fill=(*tip_rgb, 255))
    # Central midrib + 2 subtle lateral veins
    draw.line([rot(0.04 * length, 0.0), rot(0.88 * length, 0.0)], fill=(*vein_rgb, 255), width=max(2, int(width * 0.06)))
    for v_pos in (0.32, 0.56):
        draw.line([rot(v_pos * length, 0.0), rot((v_pos + 0.18) * length, 0.28 * width)], fill=(*vein_rgb, 255), width=max(1, int(width * 0.035)))
        draw.line([rot(v_pos * length, 0.0), rot((v_pos + 0.18) * length, -0.28 * width)], fill=(*vein_rgb, 255), width=max(1, int(width * 0.035)))


def _bleed_rgb_into_alpha0(img: Image.Image, fill_rgb: tuple[int, int, int]) -> Image.Image:
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 16:
                px[x, y] = (*fill_rgb, 0)
    return img


def _make_dense_spray(
    filename: str,
    seed: int,
    palette_base: list[tuple[int, int, int]],
    palette_tip: list[tuple[int, int, int]],
    vein_rgb: tuple[int, int, int],
    twig_rgb: tuple[int, int, int],
    n_branches: int = 7,
    leaves_per_branch: int = 22,
    leaf_len_range: tuple[float, float] = (92, 148),
    leaf_aspect: float = 0.56,
    blossoms: tuple[tuple[int, int, int], int] | None = None,
    out_size: int = 512,
) -> None:
    """Render at 2x (1024px) with every single leaf physically attached along curved branching twigs!"""
    size = out_size * 2
    rng = random.Random(seed)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    root_x, root_y = size * 0.5, size * 0.72
    anchor_points: list[tuple[float, float, float, float]] = []

    # Draw branching curved woody twigs radiating into a lush natural dome
    for b in range(n_branches):
        t_b = (b / max(1, n_branches - 1)) - 0.5
        base_ang = -math.pi * 0.5 + t_b * 1.95 + rng.uniform(-0.14, 0.14)
        b_len = size * rng.uniform(0.36, 0.52)
        px, py = root_x, root_y
        segs = 6
        cur_ang = base_ang
        for s in range(segs):
            step = b_len / segs
            nx = px + math.cos(cur_ang) * step
            ny = py + math.sin(cur_ang) * step
            w_twig = max(3, int(11 - s * 1.3))
            draw.line([(px, py), (nx, ny)], fill=(*twig_rgb, 255), width=w_twig)
            # Register real attachment nodes along twig + branch tip!
            n_here = max(2, int(leaves_per_branch / segs) + (2 if s == segs - 1 else 0))
            for k in range(n_here):
                f = (k + 0.5) / n_here
                ax = px + (nx - px) * f
                ay = py + (ny - py) * f
                dist_norm = (s + f) / segs
                side_ang = cur_ang + rng.choice([-1, 1]) * rng.uniform(0.35, 1.05)
                if s == segs - 1 and k == n_here - 1:
                    side_ang = cur_ang + rng.uniform(-0.25, 0.25)
                anchor_points.append((dist_norm, ax, ay, side_ang))
            px, py = nx, ny
            cur_ang += rng.uniform(-0.22, 0.22)

    # Extra lush inner crown fill leaves anchored close to main fork so center is rich & solid
    for _ in range(36):
        ax = root_x + rng.uniform(-size * 0.18, size * 0.18)
        ay = root_y - rng.uniform(size * 0.04, size * 0.28)
        ang = -math.pi * 0.5 + rng.uniform(-1.35, 1.35)
        anchor_points.append((0.18, ax, ay, ang))

    # Paint dark inner leaves first -> sunlit bright outer leaves last!
    anchor_points.sort(key=lambda item: item[0])
    for dist_norm, ax, ay, ang in anchor_points:
        ci = rng.randrange(len(palette_base))
        br = palette_base[ci]
        tp = palette_tip[ci]
        occ = 0.62 + 0.48 * dist_norm
        b_col = tuple(max(0, min(255, int(c * occ))) for c in br)
        t_col = tuple(max(0, min(255, int(c * (occ + 0.09)))) for c in tp)
        ln = rng.uniform(*leaf_len_range) * (1.08 - 0.22 * dist_norm)
        wd = ln * leaf_aspect * rng.uniform(0.88, 1.15)
        _draw_leaf(draw, ax, ay, ln, wd, ang, b_col, t_col, vein_rgb, petiole=True)

    if blossoms:
        b_rgb, count = blossoms
        outer = [p for p in anchor_points if p[0] >= 0.42]
        for _ in range(count):
            _, bx, by, _ = rng.choice(outer)
            bx += rng.uniform(-22, 22)
            by += rng.uniform(-22, 22)
            r_p = rng.uniform(18, 30)
            for p in range(5):
                pa = (2.0 * math.pi * p) / 5.0 + rng.uniform(-0.1, 0.1)
                px = bx + math.cos(pa) * r_p * 0.62
                py = by + math.sin(pa) * r_p * 0.62
                draw.ellipse([px - r_p * 0.48, py - r_p * 0.48, px + r_p * 0.48, py + r_p * 0.48], fill=(*b_rgb, 255))
            draw.ellipse([bx - 8, by - 8, bx + 8, by + 8], fill=(248, 224, 140, 255))

    final = img.resize((out_size, out_size), Image.Resampling.LANCZOS)
    avg_rgb = tuple(sum(c[i] for c in palette_base) // len(palette_base) for i in range(3))
    _bleed_rgb_into_alpha0(final, avg_rgb)
    final.save(OUT_DIR / filename, optimize=True)


def _make_canna_fan(filename: str = "leaf_canna.png", out_size: int = 512) -> None:
    size = out_size * 2
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = size * 0.5, size * 0.94
    for ang_deg, ln, wd, br, tp in [
        (-132, 650, 220, (44, 102, 38), (74, 140, 52)),
        (-112, 770, 236, (54, 118, 44), (88, 156, 60)),
        (-92, 830, 248, (46, 106, 40), (80, 148, 56)),
        (-70, 760, 232, (58, 126, 48), (96, 166, 62)),
        (-50, 620, 210, (48, 108, 40), (82, 150, 56)),
    ]:
        _draw_leaf(draw, cx, cy, ln, wd, math.radians(ang_deg), br, tp, (116, 178, 80), petiole=False)
    final = img.resize((out_size, out_size), Image.Resampling.LANCZOS)
    _bleed_rgb_into_alpha0(final, (50, 112, 42))
    final.save(OUT_DIR / filename, optimize=True)


def main() -> None:
    _make_dense_spray(
        "leaf_camphor_a.png", seed=101,
        palette_base=[(38, 88, 32), (46, 102, 36), (34, 78, 28)],
        palette_tip=[(68, 128, 48), (82, 146, 56), (56, 112, 42)],
        vein_rgb=(96, 148, 64), twig_rgb=(74, 52, 36),
        n_branches=7, leaves_per_branch=24, leaf_len_range=(96, 152), leaf_aspect=0.58,
    )
    _make_dense_spray(
        "leaf_camphor_b.png", seed=202,
        palette_base=[(48, 102, 32), (62, 118, 38), (40, 88, 28)],
        palette_tip=[(88, 148, 50), (106, 164, 58), (72, 130, 44)],
        vein_rgb=(118, 166, 68), twig_rgb=(76, 54, 38),
        n_branches=7, leaves_per_branch=24, leaf_len_range=(98, 154), leaf_aspect=0.58,
    )
    _make_dense_spray(
        "leaf_camphor_sunlit.png", seed=209,
        palette_base=[(68, 128, 42), (82, 144, 48), (60, 118, 38)],
        palette_tip=[(116, 178, 62), (136, 196, 72), (102, 164, 56)],
        vein_rgb=(148, 202, 92), twig_rgb=(86, 62, 42),
        n_branches=7, leaves_per_branch=24, leaf_len_range=(96, 150), leaf_aspect=0.58,
    )
    _make_dense_spray(
        "leaf_maple_red.png", seed=303,
        palette_base=[(128, 34, 28), (152, 44, 34), (102, 26, 24)],
        palette_tip=[(184, 62, 44), (206, 80, 52), (152, 48, 36)],
        vein_rgb=(196, 96, 68), twig_rgb=(64, 36, 30),
        n_branches=7, leaves_per_branch=26, leaf_len_range=(82, 128), leaf_aspect=0.50,
    )
    _make_dense_spray(
        "leaf_loropetalum.png", seed=404,
        palette_base=[(74, 28, 50), (88, 36, 62), (58, 22, 42)],
        palette_tip=[(116, 44, 80), (132, 54, 92), (92, 34, 64)],
        vein_rgb=(140, 66, 98), twig_rgb=(54, 32, 36),
        n_branches=7, leaves_per_branch=24, leaf_len_range=(80, 126), leaf_aspect=0.60,
        blossoms=((196, 68, 124), 22),
    )
    _make_dense_spray(
        "leaf_blossom_pink.png", seed=505,
        palette_base=[(40, 92, 32), (50, 108, 38), (34, 80, 28)],
        palette_tip=[(76, 134, 50), (90, 150, 56), (62, 118, 42)],
        vein_rgb=(104, 152, 66), twig_rgb=(70, 50, 36),
        n_branches=7, leaves_per_branch=22, leaf_len_range=(86, 134), leaf_aspect=0.56,
        blossoms=((240, 162, 182), 28),
    )
    _make_canna_fan("leaf_canna.png")

    files = list(OUT_DIR.glob("*.png"))
    total_kb = sum(p.stat().st_size for p in files) / 1024.0
    print(f"Generated {len(files)} lush botanical cutout cards in {OUT_DIR} ({total_kb:.1f} KiB total)")


if __name__ == "__main__":
    main()
