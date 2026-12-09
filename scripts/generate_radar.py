#!/usr/bin/env python3
"""
Generate radar chart SVGs from radar-data.json.
Creates light and dark versions for both skills and languages charts.
"""
import json
import math
import os
import html
from pathlib import Path

# Palette
DARK_BG = "#17171c"
DARK_GRID = "#2a2a3e"
DARK_AXIS = "#3a3a4e"
DARK_TEXT = "#e4e4e7"
DARK_ACCENT = "#f78ca0"
DARK_ACCENT_FILL = "#f78ca033"
DARK_SECONDARY = "#c7a4f5"
DARK_SECONDARY_FILL = "#c7a4f533"

LIGHT_BG = "#fafafa"
LIGHT_GRID = "#e4e4e7"
LIGHT_AXIS = "#d4d4d8"
LIGHT_TEXT = "#18181b"
LIGHT_ACCENT = "#e8798f"
LIGHT_ACCENT_FILL = "#e8798f33"
LIGHT_SECONDARY = "#b08ef0"
LIGHT_SECONDARY_FILL = "#b08ef033"

FONTS = 'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"'

def polar_to_cartesian(cx, cy, radius, angle_deg):
    """Convert polar to cartesian coordinates."""
    angle_rad = math.radians(angle_deg - 90)  # Start from top
    x = cx + radius * math.cos(angle_rad)
    y = cy + radius * math.sin(angle_rad)
    return x, y

def generate_radar_svg(chart_data, theme="dark", width=400, height=400):
    """Generate a single radar chart SVG."""
    axes = chart_data["axes"]
    values = chart_data["values"]
    max_val = chart_data.get("max_value", 10)
    title = chart_data.get("title", "Radar")
    n = len(axes)

    cx, cy = width // 2, height // 2
    max_radius = min(width, height) // 2 - 60

    if theme == "dark":
        bg = DARK_BG
        grid_color = DARK_GRID
        axis_color = DARK_AXIS
        text_color = DARK_TEXT
        accent = DARK_ACCENT
        accent_fill = DARK_ACCENT_FILL
        secondary = DARK_SECONDARY
        secondary_fill = DARK_SECONDARY_FILL
    else:
        bg = LIGHT_BG
        grid_color = LIGHT_GRID
        axis_color = LIGHT_AXIS
        text_color = LIGHT_TEXT
        accent = LIGHT_ACCENT
        accent_fill = LIGHT_ACCENT_FILL
        secondary = LIGHT_SECONDARY
        secondary_fill = LIGHT_SECONDARY_FILL

    # Build SVG
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'  <title id="title">{title} - {theme} theme</title>',
        f'  <desc id="desc">Radar chart showing {title.lower()} proficiency levels</desc>',
        f'  <defs>',
        f'    <linearGradient id="fillGradient" x1="0%" y1="0%" x2="100%" y2="100%">',
        f'      <stop offset="0%" stop-color="{accent}" stop-opacity="0.4"/>',
        f'      <stop offset="100%" stop-color="{secondary}" stop-opacity="0.1"/>',
        f'    </linearGradient>',
        f'    <linearGradient id="strokeGradient" x1="0%" y1="0%" x2="100%" y2="100%">',
        f'      <stop offset="0%" stop-color="{accent}"/>',
        f'      <stop offset="100%" stop-color="{secondary}"/>',
        f'    </linearGradient>',
        f'  </defs>',
        f'  <rect width="{width}" height="{height}" rx="12" fill="{bg}"/>',
    ]

    # Grid circles (concentric)
    levels = 5
    for level in range(1, levels + 1):
        r = max_radius * level / levels
        svg_parts.append(f'  <circle cx="{cx}" cy="{cy}" r="{r:.1f}" fill="none" stroke="{grid_color}" stroke-width="1" stroke-dasharray="4,4"/>')

    # Axis lines
    for i in range(n):
        angle = 360 * i / n
        x, y = polar_to_cartesian(cx, cy, max_radius, angle)
        svg_parts.append(f'  <line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{axis_color}" stroke-width="1"/>')

    # Data polygon
    points = []
    for i, val in enumerate(values):
        angle = 360 * i / n
        r = max_radius * val / max_val
        x, y = polar_to_cartesian(cx, cy, r, angle)
        points.append(f"{x:.1f},{y:.1f}")

    points_str = " ".join(points)
    svg_parts.append(f'  <polygon points="{points_str}" fill="url(#fillGradient)" stroke="url(#strokeGradient)" stroke-width="2"/>')

    # Data points
    for i, val in enumerate(values):
        angle = 360 * i / n
        r = max_radius * val / max_val
        x, y = polar_to_cartesian(cx, cy, r, angle)
        svg_parts.append(f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{accent}" stroke="{bg}" stroke-width="2"/>')

    # Axis labels
    label_radius = max_radius + 35
    for i, axis in enumerate(axes):
        angle = 360 * i / n
        x, y = polar_to_cartesian(cx, cy, label_radius, angle)
        # Adjust text anchor based on angle
        if angle == 0 or angle == 360:
            anchor = "middle"
            dx = 0
        elif angle < 180:
            anchor = "start"
            dx = 5
        else:
            anchor = "end"
            dx = -5
        svg_parts.append(f'  <text x="{x:.1f}" y="{y:.1f}" {FONTS} font-size="11" fill="{text_color}" text-anchor="{anchor}" dominant-baseline="middle" dx="{dx}">{html.escape(axis)}</text>')

    # Value labels (on the polygon points)
    for i, val in enumerate(values):
        angle = 360 * i / n
        r = max_radius * val / max_val + 18
        x, y = polar_to_cartesian(cx, cy, r, angle)
        if angle == 0 or angle == 360:
            anchor = "middle"
        elif angle < 180:
            anchor = "start"
        else:
            anchor = "end"
        svg_parts.append(f'  <text x="{x:.1f}" y="{y:.1f}" {FONTS} font-size="10" fill="{accent}" text-anchor="{anchor}" dominant-baseline="middle" font-weight="600">{val}</text>')

    # Title
    svg_parts.append(f'  <text x="{cx}" y="30" {FONTS} font-size="14" fill="{text_color}" text-anchor="middle" font-weight="600">{title}</text>')

    # Max value indicator
    svg_parts.append(f'  <text x="{cx}" y="{height - 20}" {FONTS} font-size="10" fill="{text_color}" text-anchor="middle" opacity="0.6">Scale: 1–{max_val}</text>')

    svg_parts.append('</svg>')
    return "\n".join(svg_parts)

def main():
    script_dir = Path(__file__).parent
    assets_dir = script_dir.parent / "assets"
    data_file = assets_dir / "radar-data.json"

    with open(data_file) as f:
        data = json.load(f)

    # Generate all 4 SVGs
    for chart_name in ["skills", "languages"]:
        for theme in ["dark", "light"]:
            svg = generate_radar_svg(data[chart_name], theme=theme)
            out_file = assets_dir / f"{chart_name}-radar-{theme}.svg"
            out_file.write_text(svg)
            print(f"Generated: {out_file}")

    print("Done!")

if __name__ == "__main__":
    main()