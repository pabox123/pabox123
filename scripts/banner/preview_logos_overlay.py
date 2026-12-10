#!/usr/bin/env python3
"""Preview logo silhouettes OVERLAID on the portrait crop to check positioning."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "assets/source/portrait.png"
LOGOS_DIR = Path(__file__).resolve().parent / "logos"

# Current params from generate.py
PORTRAIT_CROP_W_FRAC = 0.90
PORTRAIT_CENTER_X_FRAC = 0.54
PORTRAIT_TOP_FRAC = 0.23

# TEST PARAMS - adjust these to center logos in 300x340 frame
LOGO_SCALE = 0.65
LOGO_OFFSET_X = 20   # (300 - 400*0.65) / 2 = 20
LOGO_OFFSET_Y = 40   # (340 - 400*0.65) / 2 = 40

# Portrait frame in banner coordinates
FRAME_W, FRAME_H = 300, 340


def normalize_logo(image: Image.Image) -> Image.Image:
    icon = image.convert("RGBA")
    alpha = icon.getchannel("A")
    if alpha.getextrema() == (255, 255):
        gray = np.asarray(ImageOps.grayscale(icon))
        from collections import deque
        def edge_connected(mask: np.ndarray) -> np.ndarray:
            connected = np.zeros(mask.shape, dtype=bool)
            queue: deque[tuple[int, int]] = deque()
            height, width = mask.shape
            for x in range(width):
                queue.extend(((0, x), (height - 1, x)))
            for y in range(height):
                queue.extend(((y, 0), (y, width - 1)))
            while queue:
                y, x = queue.popleft()
                if connected[y, x] or not mask[y, x]:
                    continue
                connected[y, x] = True
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < height and 0 <= nx < width:
                        queue.append((ny, nx))
            return connected
        background = edge_connected(gray >= 220)
        visible = ~background
        visible = np.asarray(
            Image.fromarray((visible * 255).astype("uint8"))
            .filter(ImageFilter.MaxFilter(3))
        ) > 0
        exterior = edge_connected(~visible)
        icon.putalpha(Image.fromarray(np.where(exterior, 0, 255).astype("uint8")))
    icon.thumbnail((320, 320), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    offset = ((400 - icon.width) // 2, (400 - icon.height) // 2)
    canvas.alpha_composite(icon, offset)
    return canvas


def load_portrait_crop():
    img = Image.open(SOURCE).convert("RGBA")
    w, h = img.size
    crop_w = int(w * PORTRAIT_CROP_W_FRAC)
    crop_h = int(crop_w * (FRAME_H / FRAME_W))
    left = int(w * PORTRAIT_CENTER_X_FRAC - crop_w / 2)
    top = int(h * PORTRAIT_TOP_FRAC)
    crop = img.crop((left, top, left + crop_w, top + crop_h)).resize((FRAME_W, FRAME_H), Image.Resampling.LANCZOS)
    return crop


def logo_silhouette_points(image: Image.Image, scale=LOGO_SCALE, offset_x=LOGO_OFFSET_X, offset_y=LOGO_OFFSET_Y) -> np.ndarray:
    alpha = np.asarray(image.getchannel("A"))
    ys, xs = np.where(alpha > 127)
    return np.column_stack((offset_x + xs * scale, offset_y + ys * scale)).astype(np.float32)


def draw_overlay(portrait_crop: Image.Image, logo_points: dict[str, np.ndarray], scale, offset_x, offset_y, theme: str):
    """Draw portrait crop + logo points overlaid."""
    if theme == "dark":
        bg = (10, 15, 30)
        portrait_color = (247, 140, 160, 180)
        logo_colors = {"linux": (100, 200, 255, 220), "fedora": (255, 150, 50, 220)}
    else:
        bg = (253, 240, 243)
        portrait_color = (224, 95, 128, 180)
        logo_colors = {"linux": (50, 100, 200, 220), "fedora": (200, 80, 20, 220)}

    # Process portrait to dithered points (same as generate.py)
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

    alpha = np.asarray(portrait_crop.getchannel("A"), dtype=np.float32) / 255.0
    if theme == "dark":
        bg_img = Image.new("RGBA", portrait_crop.size, "black")
        bg_img.alpha_composite(portrait_crop)
        prepared = ImageOps.grayscale(bg_img.convert("RGB"))
        prepared = ImageOps.autocontrast(prepared, cutoff=2)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.15)
        prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=2))
        bits = floyd_steinberg(np.asarray(prepared))
        active = bits & (alpha > 0.05)
    else:
        bg_img = Image.new("RGBA", portrait_crop.size, "white")
        bg_img.alpha_composite(portrait_crop)
        prepared = ImageOps.grayscale(bg_img.convert("RGB"))
        prepared = ImageOps.autocontrast(prepared, cutoff=2)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.1)
        prepared = prepared.filter(ImageFilter.UnsharpMask(radius=1.5, percent=110, threshold=2))
        bits = floyd_steinberg(np.asarray(prepared))
        active = ~bits & (alpha > 0.05)

    # Create overlay image
    overlay = Image.new("RGBA", (FRAME_W, FRAME_H), bg + (255,))
    overlay_arr = np.array(overlay)

    # Draw portrait points
    py, px = np.where(active)
    overlay_arr[py, px] = portrait_color

    # Draw logo points
    for name, points in logo_points.items():
        if len(points) == 0:
            continue
        pts = np.rint(points).astype(int)
        valid = (pts[:, 0] >= 0) & (pts[:, 0] < FRAME_W) & (pts[:, 1] >= 0) & (pts[:, 1] < FRAME_H)
        pts = pts[valid]
        if len(pts):
            color = logo_colors.get(name, (255, 255, 255, 255))
            overlay_arr[pts[:, 1], pts[:, 0]] = color

    # Draw frame border
    draw = ImageDraw.Draw(Image.fromarray(overlay_arr, "RGBA"))
    draw.rectangle([0, 0, FRAME_W-1, FRAME_H-1], outline=(255, 255, 255, 100), width=2)

    return Image.fromarray(overlay_arr, "RGBA")


def main():
    portrait_crop = load_portrait_crop()
    portrait_crop.save("/tmp/portrait-crop-raw.png")
    print(f"Portrait crop saved: /tmp/portrait-crop-raw.png ({portrait_crop.size})")

    logos = {}
    for logo_file in sorted(LOGOS_DIR.iterdir()):
        if logo_file.suffix.lower() not in (".png", ".webp"):
            continue
        name = logo_file.stem.lower()
        with Image.open(logo_file) as img:
            norm = normalize_logo(img)
            norm.save(f"/tmp/logo-{name}-normalized.png")
            points = logo_silhouette_points(norm)
            logos[name] = points
            print(f"{name}: {len(points)} points, X:{points[:,0].min():.1f}-{points[:,0].max():.1f} Y:{points[:,1].min():.1f}-{points[:,1].max():.1f}")

    for theme in ("dark", "light"):
        overlay = draw_overlay(portrait_crop, logos, LOGO_SCALE, LOGO_OFFSET_X, LOGO_OFFSET_Y, theme)
        overlay = overlay.resize((FRAME_W * 3, FRAME_H * 3), Image.Resampling.NEAREST)
        out = Path(f"/tmp/logo-overlay-{theme}.png")
        overlay.save(out)
        print(f"Overlay ({theme}): {out}")

    print("\n=== PREVIEW FILES IN /tmp ===")
    print("  /tmp/portrait-crop-raw.png      - raw portrait crop (300x340)")
    print("  /tmp/logo-linux-normalized.png  - normalized linux (400x400)")
    print("  /tmp/logo-fedora-normalized.png - normalized fedora (400x400)")
    print("  /tmp/logo-overlay-dark.png      - portrait + logos overlay (dark)")
    print("  /tmp/logo-overlay-light.png     - portrait + logos overlay (light)")
    print("\nCurrent params:")
    print(f"  LOGO_SCALE = {LOGO_SCALE}")
    print(f"  LOGO_OFFSET_X = {LOGO_OFFSET_X}")
    print(f"  LOGO_OFFSET_Y = {LOGO_OFFSET_Y}")
    print(f"  Frame: {FRAME_W}x{FRAME_H}")


if __name__ == "__main__":
    from PIL import ImageEnhance
    main()