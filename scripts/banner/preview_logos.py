#!/usr/bin/env python3
"""Preview the logo silhouettes (linux, fedora) as they appear in the banner."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter

LOGOS_DIR = Path(__file__).resolve().parent / "logos"

def normalize_logo(image: Image.Image) -> Image.Image:
    """Same as generate.py"""
    icon = image.convert("RGBA")
    alpha = icon.getchannel("A")
    if alpha.getextrema() == (255, 255):
        gray = np.asarray(ImageOps.grayscale(icon))
        # Edge-connected background removal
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


def logo_silhouette_points(image: Image.Image) -> np.ndarray:
    """Map logo pixels to portrait frame coordinates (same as generate.py)."""
    alpha = np.asarray(image.getchannel("A"))
    ys, xs = np.where(alpha > 127)
    return np.column_stack((89 + xs * 0.675, 188 + ys * 0.675)).astype(np.float32)


def save_silhouette_preview(points: np.ndarray, name: str, theme: str):
    """Render logo silhouette in the 300x340 portrait frame."""
    if theme == "dark":
        bg_color = (10, 15, 30)
        dot_color = (247, 140, 160)
    else:
        bg_color = (253, 240, 243)
        dot_color = (224, 95, 128)
    h, w = 340, 300
    preview = np.full((h, w, 3), bg_color, dtype=np.uint8)
    if len(points):
        pts_int = np.rint(points).astype(int)
        valid = (pts_int[:, 0] >= 0) & (pts_int[:, 0] < w) & (pts_int[:, 1] >= 0) & (pts_int[:, 1] < h)
        pts_valid = pts_int[valid]
        preview[pts_valid[:, 1], pts_valid[:, 0]] = dot_color
    preview_img = Image.fromarray(preview, "RGB").resize((w * 3, h * 3), Image.Resampling.NEAREST)
    out = Path(f"/tmp/logo-{name}-{theme}.png")
    preview_img.save(out)
    return out


def main():
    for logo_file in sorted(LOGOS_DIR.iterdir()):
        if logo_file.suffix.lower() not in (".png", ".webp"):
            continue
        name = logo_file.stem.lower()
        print(f"\n=== {name} ===")
        with Image.open(logo_file) as img:
            print(f"  Original: {img.size}, mode={img.mode}")
            norm = normalize_logo(img)
            print(f"  Normalized: {norm.size}")
            # Save normalized for inspection
            norm.save(f"/tmp/logo-{name}-normalized.png")
            print(f"  Saved: /tmp/logo-{name}-normalized.png")

            points = logo_silhouette_points(norm)
            print(f"  Silhouette points: {len(points)}")
            if len(points):
                print(f"  X range: {points[:,0].min():.1f} - {points[:,0].max():.1f}")
                print(f"  Y range: {points[:,1].min():.1f} - {points[:,1].max():.1f}")

            for theme in ("dark", "light"):
                out = save_silhouette_preview(points, name, theme)
                print(f"  {theme}: {out}")

    print("\n=== PREVIEW FILES IN /tmp ===")
    print("  /tmp/logo-linux-normalized.png   - normalized linux (400x400)")
    print("  /tmp/logo-fedora-normalized.png  - normalized fedora (400x400)")
    print("  /tmp/logo-linux-dark.png         - silhouette in portrait frame (dark)")
    print("  /tmp/logo-linux-light.png        - silhouette in portrait frame (light)")
    print("  /tmp/logo-fedora-dark.png        - silhouette in portrait frame (dark)")
    print("  /tmp/logo-fedora-light.png       - silhouette in portrait frame (light)")


if __name__ == "__main__":
    main()