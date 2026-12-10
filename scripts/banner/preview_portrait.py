#!/usr/bin/env python3
"""Preview the dithered portrait for the banner.

Run after placing your photo at assets/source/portrait.png:
    python scripts/banner/preview_portrait.py

Outputs preview images to /tmp/portrait-dark.png and /tmp/portrait-light.png
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageEnhance, ImageFilter


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "assets/source/portrait.png"


def floyd_steinberg(gray: np.ndarray) -> np.ndarray:
    work = gray.astype(np.float32) / 255.0
    out = np.zeros_like(work, dtype=bool)
    height, width = work.shape
    for y in range(height):
        left_to_right = y % 2 == 0
        xs = range(width) if left_to_right else range(width - 1, -1, -1)
        direction = 1 if left_to_right else -1
        for x in xs:
            old = work[y, x]
            new = 1.0 if old >= 0.5 else 0.0
            out[y, x] = bool(new)
            err = old - new
            nx = x + direction
            if 0 <= nx < width:
                work[y, nx] += err * 7 / 16
            if y + 1 < height:
                if 0 <= x - direction < width:
                    work[y + 1, x - direction] += err * 3 / 16
                work[y + 1, x] += err * 5 / 16
                if 0 <= nx < width:
                    work[y + 1, nx] += err * 1 / 16
    return out


def process_portrait(theme: str) -> np.ndarray:
    img = Image.open(SOURCE).convert("RGBA")
    w, h = img.size
    # Wider crop + start lower to catch the face (source has empty space at top).
    CROP_W_FRAC = 0.90    # wider = face smaller, more head visible
    CENTER_X_FRAC = 0.54
    TOP_FRAC = 0.23       # start lower in source image to skip empty top space
    crop_w = int(w * CROP_W_FRAC)
    crop_h = int(crop_w * (340 / 300))
    left = int(w * CENTER_X_FRAC - crop_w / 2)
    top = int(h * TOP_FRAC)
    crop = img.crop((left, top, left + crop_w, top + crop_h)).resize((300, 340), Image.Resampling.LANCZOS)
    alpha = np.asarray(crop.getchannel("A"), dtype=np.float32) / 255.0

    if theme == "dark":
        bg = Image.new("RGBA", crop.size, "black")
        bg.alpha_composite(crop)
        prepared = ImageOps.grayscale(bg.convert("RGB"))
        prepared = ImageOps.autocontrast(prepared, cutoff=2)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.15)
        prepared = ImageEnhance.Brightness(prepared).enhance(1.0)
        prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=2))
        bits = floyd_steinberg(np.asarray(prepared))
        active = bits & (alpha > 0.05)
    else:
        bg = Image.new("RGBA", crop.size, "white")
        bg.alpha_composite(crop)
        prepared = ImageOps.grayscale(bg.convert("RGB"))
        prepared = ImageOps.autocontrast(prepared, cutoff=2)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.1)
        prepared = ImageEnhance.Brightness(prepared).enhance(1.0)
        prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=110, threshold=2))
        bits = floyd_steinberg(np.asarray(prepared))
        active = ~bits & (alpha > 0.05)

    return active


def save_preview(active: np.ndarray, theme: str, label: str):
    if theme == "dark":
        bg_color = (10, 15, 30)
        dot_color = (247, 140, 160)
    else:
        bg_color = (253, 240, 243)
        dot_color = (224, 95, 128)
    h, w = active.shape
    preview = np.full((h, w, 3), bg_color, dtype=np.uint8)
    preview[active] = dot_color
    preview_img = Image.fromarray(preview, "RGB").resize((w * 3, h * 3), Image.Resampling.NEAREST)
    out = Path(f"/tmp/portrait-{theme}-{label}.png")
    preview_img.save(out)
    return out


def main():
    if not SOURCE.exists():
        raise SystemExit(f"Missing source portrait: {SOURCE}")

    img = Image.open(SOURCE).convert("RGBA")
    w, h = img.size
    # Wider crop + start lower to catch the face (source has empty space at top).
    CROP_W_FRAC = 0.90
    TOP_FRAC = 0.23
    crop_w = int(w * CROP_W_FRAC)
    crop_h = int(crop_w * (340 / 300))
    left = int(w * 0.54 - crop_w / 2)
    top = int(h * TOP_FRAC)
    crop = img.crop((left, top, left + crop_w, top + crop_h)).resize((300, 340), Image.Resampling.LANCZOS)

    # Save the cropped color version for reference
    crop.save("/tmp/portrait-crop.png")
    print(f"Cropped reference: /tmp/portrait-crop.png")

    for theme in ("dark", "light"):
        if theme == "dark":
            bg = Image.new("RGBA", crop.size, "black")
        else:
            bg = Image.new("RGBA", crop.size, "white")
        bg.alpha_composite(crop)
        prepared = ImageOps.grayscale(bg.convert("RGB"))
        # Save grayscale intermediate
        prepared.save(f"/tmp/portrait-{theme}-gray.png")
        print(f"Grayscale ({theme}): /tmp/portrait-{theme}-gray.png")

        prepared = ImageOps.autocontrast(prepared, cutoff=2)
        if theme == "dark":
            prepared = ImageEnhance.Contrast(prepared).enhance(1.15)
            prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=2))
        else:
            prepared = ImageEnhance.Contrast(prepared).enhance(1.1)
            prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=110, threshold=2))
        prepared.save(f"/tmp/portrait-{theme}-enhanced.png")
        print(f"Enhanced ({theme}): /tmp/portrait-{theme}-enhanced.png")

        bits = floyd_steinberg(np.asarray(prepared))
        alpha = np.asarray(crop.getchannel("A"), dtype=np.float32) / 255.0
        if theme == "dark":
            active = bits & (alpha > 0.05)
        else:
            active = ~bits & (alpha > 0.05)

        out = save_preview(active, theme, "final")
        print(f"Dithered ({theme}): {active.sum():,} / {active.size} pixels ({100*active.sum()/active.size:.1f}%) -> {out}")

    print("\n=== PREVIEW FILES IN /tmp ===")
    print("Check these to see how your photo processes:")
    print("  /tmp/portrait-crop.png          - cropped face region")
    print("  /tmp/portrait-dark-gray.png     - grayscale on black")
    print("  /tmp/portrait-dark-enhanced.png - after contrast/sharpen")
    print("  /tmp/portrait-dark-final.png    - final dithered (dark theme)")
    print("  /tmp/portrait-light-gray.png    - grayscale on white")
    print("  /tmp/portrait-light-enhanced.png - after contrast/sharpen")
    print("  /tmp/portrait-light-final.png   - final dithered (light theme)")
    print("\nTips for better results:")
    print("  - Use a well-lit, front-facing photo")
    print("  - Simple background works best")
    print("  - Face should fill ~60% of frame height")
    print("  - Avoid heavy shadows or blown highlights")
    print("  - If too dark: increase Brightness in enhance()")
    print("  - If too contrasty: decrease Contrast in enhance()")


if __name__ == "__main__":
    main()