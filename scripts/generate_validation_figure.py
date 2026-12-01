#!/usr/bin/env python3
"""Helloworld validation figure generator using Pillow (PIL).

Renders a multi-panel PNG comparing observed reference data against
nowcast/forecast predictions and 95% intervals, highlighting any targets
that fell back to data-as-is.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int = 14) -> ImageFont.ImageFont:
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _draw_panel(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    target: str,
    obs_points: list[dict],
    nowcast_result: dict,
    font: ImageFont.ImageFont,
    font_sm: ImageFont.ImageFont,
) -> None:
    x0, y0, x1, y1 = box
    draw.rectangle([x0, y0, x1, y1], fill=(255, 255, 255), outline=(210, 214, 220), width=1)

    is_fallback = bool(nowcast_result.get("fallback_to_data_as_is"))
    title_color = (180, 60, 20) if is_fallback else (30, 41, 59)
    badge = " [FALLBACK]" if is_fallback else ""
    draw.text((x0 + 12, y0 + 8), f"{target}{badge}", fill=title_color, font=font)

    pad_l, pad_r, pad_t, pad_b = 46, 16, 32, 26
    px0, py0 = x0 + pad_l, y0 + pad_t
    px1, py1 = x1 - pad_r, y1 - pad_b

    obs_vals = [float(p["observed"]) for p in obs_points]
    preds = nowcast_result["predictions"]
    pred_pts = [float(p["point"]) for p in preds]
    pred_low = [float(p["lower_95"]) for p in preds]
    pred_high = [float(p["upper_95"]) for p in preds]

    all_vals = obs_vals + pred_low + pred_high
    vmin = min(all_vals) - 5.0
    vmax = max(all_vals) + 5.0
    if vmax <= vmin:
        vmax = vmin + 10.0

    n_obs = len(obs_vals)
    # Predictions start at last observed index (horizon 0 = nowcast)
    total_x = max(1, n_obs + len(preds) - 2)

    def to_xy(idx: float, val: float) -> tuple[float, float]:
        sx = px0 + (idx / total_x) * (px1 - px0)
        sy = py1 - ((val - vmin) / (vmax - vmin)) * (py1 - py0)
        return sx, sy

    # Grid & axes
    for frac in (0.0, 0.5, 1.0):
        gy = py1 - frac * (py1 - py0)
        draw.line([(px0, gy), (px1, gy)], fill=(235, 238, 242), width=1)
        gval = vmin + frac * (vmax - vmin)
        draw.text((x0 + 6, gy - 6), f"{gval:.0f}", fill=(110, 118, 129), font=font_sm)
    draw.line([(px0, py0), (px0, py1), (px1, py1)], fill=(150, 158, 168), width=1)

    # 95% uncertainty polygon
    band_top = [to_xy(n_obs - 1 + i, pred_high[i]) for i in range(len(preds))]
    band_bot = [to_xy(n_obs - 1 + i, pred_low[i]) for i in range(len(preds) - 1, -1, -1)]
    if len(band_top) >= 2:
        draw.polygon(band_top + band_bot, fill=(254, 226, 200))

    # Observed line
    obs_coords = [to_xy(i, v) for i, v in enumerate(obs_vals)]
    if len(obs_coords) >= 2:
        draw.line(obs_coords, fill=(37, 99, 235), width=2)
    for cx, cy in obs_coords:
        draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(37, 99, 235))

    # Nowcast / forecast line
    pred_coords = [to_xy(n_obs - 1 + i, pred_pts[i]) for i in range(len(preds))]
    if len(pred_coords) >= 2:
        draw.line(pred_coords, fill=(234, 88, 12), width=2)
    for cx, cy in pred_coords:
        draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(234, 88, 12))

    # X-axis labels
    draw.text((px0, py1 + 6), obs_points[0]["date"], fill=(110, 118, 129), font=font_sm)
    draw.text((px1 - 68, py1 + 6), preds[-1]["date"], fill=(110, 118, 129), font=font_sm)


def generate_figure(run_dir: Path, output_path: Path) -> Path:
    ref_data = json.loads((run_dir / "reference_data.json").read_text(encoding="utf-8"))
    summary = json.loads((run_dir / "nowcast_summary.json").read_text(encoding="utf-8"))

    results = summary["results"]
    n = len(results)
    cols = 2 if n > 1 else 1
    rows = math.ceil(n / cols)

    panel_w, panel_h = 460, 230
    margin, header_h = 20, 68
    width = cols * panel_w + (cols + 1) * margin
    height = header_h + rows * panel_h + (rows + 1) * margin

    img = Image.new("RGB", (width, height), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    font_lg = _load_font(18)
    font_md = _load_font(13)
    font_sm = _load_font(11)

    draw.text(
        (margin, 14),
        f"Validation Figure — Run {summary['run_id']}",
        fill=(15, 23, 42),
        font=font_lg,
    )
    draw.text(
        (margin, 40),
        (
            f"Targets: {summary['total_targets']}  |  "
            f"Fallbacks-to-data-as-is: {summary['fallback_count']}  |  "
            f"Blue = Observed, Orange = Nowcast/Forecast (95% band)"
        ),
        fill=(71, 85, 105),
        font=font_md,
    )

    for idx, res in enumerate(results):
        r = idx // cols
        c = idx % cols
        x0 = margin + c * (panel_w + margin)
        y0 = header_h + margin + r * (panel_h + margin)
        target = res["target"]
        _draw_panel(
            draw,
            (x0, y0, x0 + panel_w, y0 + panel_h),
            target,
            ref_data["series"][target],
            res,
            font_md,
            font_sm,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")
    print(f"[generate_validation_figure] Saved {output_path} ({width}x{height})")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation PNG figure.")
    parser.add_argument("--run-dir", required=True, help="Workflow run directory")
    parser.add_argument("--output", required=True, help="Output PNG path")
    args = parser.parse_args()
    generate_figure(Path(args.run_dir), Path(args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
