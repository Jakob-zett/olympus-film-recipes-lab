"""Find which hues each E120 H/S/L record moves, from camera JPEGs of a hue chart.

SPDX-License-Identifier: MIT

``chart``   writes a test chart: 36 hue sectors x 3 chroma rings around a grey
            centre, plus a grey step wedge, to show full screen on a monitor.
``analyse`` compares JPEGs shot with the fenykl option "Muted look" = CalRn
            against the "Stock" shot of the same chart (same framing, exposure,
            WB) and reports, per hue sector of the chart, how much chroma and hue
            changed. The sector with the largest change is where record n acts.

Shots: Picture Mode Muted, fixed manual exposure and fixed WB, tripod, chart
filling most of the frame, focus slightly off to blur the monitor's pixel grid.
File names must contain Stock / CalR2 ... CalR10. Needs numpy and pillow.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw

from e120_lab.look_test import lab_from_encoded

HUES = 36
RINGS = (0.45, 0.7, 0.95)   # outer radius of each ring (fraction of the chart radius)


def chart(path, size=2160):
    """Hue wheel in CIELAB: constant L*=60, three chroma rings, sRGB-clipped."""
    from e120_lab.look_test import encoded_from_lab
    w = size * 16 // 9
    img = Image.new('RGB', (w, size), (119, 119, 119))
    draw = ImageDraw.Draw(img)
    cx, cy, R = w // 2, size // 2, size * 0.45
    # Outermost ring first: each pie slice covers the rings inside it, which are drawn after.
    for outer, chroma in reversed(list(zip(RINGS, (20, 35, 50)))):
        for k in range(HUES):
            h = np.radians((k + 0.5) * 360 / HUES)
            rgb = encoded_from_lab(np.array([60.0, chroma * np.cos(h), chroma * np.sin(h)]))
            col = tuple(int(v * 255 + 0.5) for v in rgb)
            a0, a1 = k * 360 / HUES, (k + 1) * 360 / HUES
            # PIL angles run clockwise from +x; draw as pie slice then cover the inner part.
            draw.pieslice([cx - outer * R, cy - outer * R, cx + outer * R, cy + outer * R],
                          -a1, -a0, fill=col)
    inner = 0.2
    draw.ellipse([cx - inner * R, cy - inner * R, cx + inner * R, cy + inner * R], fill=(119, 119, 119))
    # grey wedge on the left
    for i in range(11):
        v = int(round(255 * (i / 10)))
        draw.rectangle([w * 0.03, size * (0.05 + i * 0.08), w * 0.12, size * (0.12 + i * 0.08)],
                       fill=(v, v, v))
    img.save(path)
    return dict(path=str(path), width=w, height=size, hue_sectors=HUES, rings=len(RINGS))


def load(path, size=(960, 540)):
    with Image.open(path) as im:
        return np.asarray(im.convert('RGB').resize(size, Image.BOX), dtype=np.float64) / 255


def sector_stats(lab, centre, radius):
    h, w = lab.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    dx, dy = xx - centre[0], -(yy - centre[1])
    r = np.hypot(dx, dy) / radius
    ang = np.degrees(np.arctan2(dy, dx)) % 360
    rows = []
    for ring, outer in enumerate(RINGS):
        inner = 0.2 if ring == 0 else RINGS[ring - 1]
        for k in range(HUES):
            m = (r > inner + 0.03) & (r < outer - 0.03) & \
                (ang > k * 360 / HUES + 2) & (ang < (k + 1) * 360 / HUES - 2)
            if m.sum() < 20:
                rows.append(None)
                continue
            a, b = lab[..., 1][m].mean(), lab[..., 2][m].mean()
            rows.append((ring, k, lab[..., 0][m].mean(), np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360))
    return rows


def analyse(files, centre, radius):
    named = {}
    for f in files:
        m = re.search(r'(Stock|CalR\d+)', f.name)
        if m:
            named[m.group(1)] = f
    require_stock = named.get('Stock')
    if not require_stock:
        raise SystemExit('Need a file named ...Stock...')
    stock = lab_from_encoded(load(require_stock))
    h, w = stock.shape[:2]
    c = centre or (w / 2, h / 2)
    rad = radius or h * 0.45
    base = sector_stats(stock, c, rad)
    report = {}
    for name, path in sorted(named.items()):
        if name == 'Stock':
            continue
        rows = sector_stats(lab_from_encoded(load(path)), c, rad)
        per_hue = np.zeros(HUES)
        hue_shift = np.zeros(HUES)
        for b0, r0 in zip(base, rows):
            if b0 and r0:
                per_hue[b0[1]] += r0[3] - b0[3]
                hue_shift[b0[1]] += ((r0[4] - b0[4] + 180) % 360) - 180
        per_hue /= len(RINGS)
        hue_shift /= len(RINGS)
        peak = int(np.argmax(np.abs(per_hue)))
        report[name] = dict(peak_chart_hue_deg=round((peak + 0.5) * 360 / HUES, 1),
                            peak_chroma_change=round(float(per_hue[peak]), 2),
                            chroma_change_by_hue=[round(float(v), 2) for v in per_hue],
                            hue_shift_by_hue=[round(float(v), 2) for v in hue_shift])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('chart')
    c.add_argument('--out', type=Path, required=True)
    a = sub.add_parser('analyse')
    a.add_argument('files', type=Path, nargs='+')
    a.add_argument('--centre', type=float, nargs=2, help='chart centre in the 960x540 analysis image')
    a.add_argument('--radius', type=float, help='chart radius in the 960x540 analysis image')
    a.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.cmd == 'chart':
        print(json.dumps(chart(args.out)))
        return
    report = analyse(args.files, args.centre, args.radius)
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text + '\n')
    print(json.dumps({k: (v['peak_chart_hue_deg'], v['peak_chroma_change']) for k, v in report.items()}))


if __name__ == '__main__':
    main()
