#!/usr/bin/env python3
"""Generate crisp, 4x-supersampled PWA PNG icons for Lookie Cubes using Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent.parent / "icons"
BG_COLOR = (223, 243, 255, 255)       # #dff3ff playroom sky
CUBE_TOP = (255, 134, 134, 255)       # #ff8686
CUBE_MAIN = (255, 107, 107, 255)      # #ff6b6b
CUBE_SHADE = (214, 69, 69, 255)       # #d64545
CUBE_EDGE = (143, 32, 32, 255)        # #8f2020
CAP_BLUE = (59, 130, 246, 255)        # #3b82f6
CAP_BLUE_EDGE = (30, 58, 138, 255)    # #1e3a8a
CAP_RED = (239, 68, 68, 255)          # #ef4444
CAP_RED_EDGE = (127, 29, 29, 255)     # #7f1d1d
EYE_OUTLINE = (30, 42, 68, 255)       # #1e2a44
PUPIL = (15, 23, 42, 255)             # #0f172a
WHITE = (255, 255, 255, 255)
DOT_COLOR = (59, 130, 246, 26)        # subtle sky dot pattern


def draw_icon(size: int, *, maskable: bool = False, opaque_bg: bool = True) -> Image.Image:
    scale = 4
    S = size * scale
    img = Image.new("RGBA", (S, S), BG_COLOR if opaque_bg else (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")

    if opaque_bg:
        # Subtle playroom polka dots for warmth
        step = int(S * 0.14)
        dot_r = max(2, int(S * 0.016))
        for y in range(step // 2, S, step):
            for x in range(step // 2, S, step):
                draw.ellipse([x - dot_r, y - dot_r, x + dot_r, y + dot_r], fill=DOT_COLOR)

    # Scale artwork down cleanly into the central safe zone for maskable icons
    art_ratio = 0.62 if maskable else 0.72
    body_w = S * art_ratio
    body_h = body_w * 0.78
    cx = S / 2
    cy = S / 2 - body_h * 0.02

    left = cx - body_w / 2
    right = cx + body_w / 2
    top = cy - body_h / 2
    bottom = cy + body_h / 2
    radius = body_h * 0.27
    stroke = max(2, int(body_h * 0.07))
    bevel = body_h * 0.10

    # Curved left (South / Blue) magnetic end-cap
    cap_w = body_w * 0.145
    cap_h = body_h * 0.56
    cap_overlap = cap_w * 0.36
    l_box = [left - cap_w + cap_overlap, cy - cap_h / 2, left + cap_overlap, cy + cap_h / 2]
    draw.rounded_rectangle(
        l_box,
        radius=cap_w * 0.52,
        fill=CAP_BLUE,
        outline=CAP_BLUE_EDGE,
        width=max(2, int(stroke * 0.82)),
    )
    # Blue cap highlight
    draw.rounded_rectangle(
        [l_box[0] + cap_w * 0.22, l_box[1] + cap_h * 0.16, l_box[0] + cap_w * 0.44, l_box[1] + cap_h * 0.54],
        radius=cap_w * 0.12,
        fill=(255, 255, 255, 135),
    )

    # Curved right (North / Red) magnetic end-cap
    r_box = [right - cap_overlap, cy - cap_h / 2, right + cap_w - cap_overlap, cy + cap_h / 2]
    draw.rounded_rectangle(
        r_box,
        radius=cap_w * 0.52,
        fill=CAP_RED,
        outline=CAP_RED_EDGE,
        width=max(2, int(stroke * 0.82)),
    )
    # Red cap highlight
    draw.rounded_rectangle(
        [r_box[0] + cap_w * 0.48, r_box[1] + cap_h * 0.16, r_box[0] + cap_w * 0.70, r_box[1] + cap_h * 0.54],
        radius=cap_w * 0.12,
        fill=(255, 255, 255, 135),
    )

    # Soft drop shadow under bevel
    shadow_pad = body_h * 0.04
    draw.rounded_rectangle(
        [left + shadow_pad * 0.5, top + bevel + shadow_pad * 1.4, right - shadow_pad * 0.5, bottom + bevel + shadow_pad * 1.8],
        radius=radius,
        fill=(30, 42, 68, 42),
    )

    # 3D bottom bevel lip
    draw.rounded_rectangle(
        [left, top + bevel, right, bottom + bevel],
        radius=radius,
        fill=CUBE_SHADE,
        outline=CUBE_EDGE,
        width=stroke,
    )

    # Main cube body
    draw.rounded_rectangle(
        [left, top, right, bottom],
        radius=radius,
        fill=CUBE_MAIN,
    )
    # Upper warm sheen band
    gloss_margin = body_w * 0.11
    draw.rounded_rectangle(
        [left + gloss_margin, top + body_h * 0.11, right - gloss_margin, top + body_h * 0.34],
        radius=body_h * 0.11,
        fill=(255, 255, 255, 96),
    )
    # Bold outer border on top
    draw.rounded_rectangle(
        [left, top, right, bottom],
        radius=radius,
        outline=CUBE_EDGE,
        width=stroke,
    )

    # Big expressive Lookie eyes
    eye_r = body_h * 0.23
    eye_gap = eye_r * 0.34
    eye_y = cy + body_h * 0.06
    for side in (-1, 1):
        ex = cx + side * (eye_r + eye_gap / 2)
        draw.ellipse(
            [ex - eye_r, eye_y - eye_r, ex + eye_r, eye_y + eye_r],
            fill=WHITE,
            outline=EYE_OUTLINE,
            width=max(2, int(stroke * 0.72)),
        )
        pupil_r = eye_r * 0.54
        px = ex + eye_r * 0.12
        py = eye_y + eye_r * 0.06
        draw.ellipse([px - pupil_r, py - pupil_r, px + pupil_r, py + pupil_r], fill=PUPIL)

        catch_r = pupil_r * 0.36
        cx1 = px + pupil_r * 0.34
        cy1 = py - pupil_r * 0.34
        draw.ellipse([cx1 - catch_r, cy1 - catch_r, cx1 + catch_r, cy1 + catch_r], fill=WHITE)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("icon-192.png", 192, False, True),
        ("icon-512.png", 512, False, True),
        ("icon-512-maskable.png", 512, True, True),
        ("apple-touch-icon.png", 180, False, True),
    ]
    for filename, dim, maskable, opaque in specs:
        out_path = OUT_DIR / filename
        icon = draw_icon(dim, maskable=maskable, opaque_bg=opaque)
        icon.save(out_path, format="PNG", optimize=True)
        print(f"Wrote {out_path} ({dim}x{dim}, {out_path.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
