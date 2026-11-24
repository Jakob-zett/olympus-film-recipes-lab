"""Fit 12-colour H/S/L recipes (plus tone/WB) to Fuji film-simulation targets.

SPDX-License-Identifier: MIT

For every look the target is the official GFX ETERNA 55 F-Log2 LUT applied to the
same E120 RAWs (look_test.py). The model applies, to the unchanged OM Workspace
baseline renders:

1. white-balance gains and a contrast/shadow/highlight tone curve (look_test.tone),
2. removal of the stock Natural H/S/L table the baseline was rendered with,
3. the recipe: twelve H/S/L coefficients on the PEN-F 12-colour table geometry,
   evaluated with Olympus' own ColorCorrect responses (hsl12.py, basis-penf.npz).

Output per look: raw coefficients for the plugin's table copy, the tone/WB part,
colour differences, and a preview sheet. Desktop model only: camera JPEGs, the
Muted base tuning and grain are not represented.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from e120_lab import look_test as lt
from e120_lab import hsl12
from e120_lab.orf_render_compare import pixels

LOOKS = {
    'classic-chrome': 'CLASSIC-CHROME', 'classic-neg': 'CLASSIC-Neg.', 'provia': 'PROVIA',
    'astia': 'ASTIA', 'velvia': 'Velvia', 'pro-neg-std': 'PRO-Neg.Std', 'eterna': 'ETERNA',
    'reala-ace': 'REALA-ACE', 'eterna-bb': 'ETERNA-BB',
}
REFS = [('photos/e120-daylight-reference/P9290438.orf', 'photos/e120-daylight-reference/P9290438-om-baseline.tif'),
        ('photos/e120-reference/P9240371.ORF', 'photos/e120-reference/exports/P9240371-om-baseline.tif')]
THETA, K = -4.0, 1700.0
# PEN-F COLOR records in colour-wheel order (docs/color/pen-f/HSL_TABLES.md):
# yellow, orange, red, rose, magenta, violet, blue, azure, cyan, teal, green, lime.
WHEEL = [0, 6, 1, 7, 2, 8, 3, 9, 4, 10, 5, 11]
NAMES = {0: 'yellow', 6: 'orange', 1: 'red', 7: 'rose', 2: 'magenta', 8: 'violet', 3: 'blue',
         9: 'azure', 4: 'cyan', 10: 'teal', 5: 'green', 11: 'lime'}
SIZE = (384, 288)
BOUNDS = (np.array([-4000, -500, -300] * 12, float), np.array([4000, 500, 300] * 12, float))


def member(name):
    return f'gfx-eterna-55-3d-lut-v110/65Grid/F-Log2/FLog2_to_{name}_65grid_V.1.00.cube'


def prepare(raw, baseline, luts, provia):
    om, _ = pixels(Path(baseline))
    om = om.astype(np.float32) / 65535
    lin = lt.scene_linear(raw)
    om_a, lin_a = lt.resize(om, SIZE), lt.resize(np.clip(lin, 0, 1), SIZE)
    (scale, k1), warp = lt.align(om_a, lin_a)
    lin_a = np.stack([warp((scale, k1), c) for c in np.moveaxis(lin_a, -1, 0)], -1)
    exposure = lt.match_exposure(lin_a, provia, om_a)
    lum = lt.luminance(om_a)
    from scipy.ndimage import gaussian_filter, sobel
    grad = np.hypot(sobel(gaussian_filter(lum, 1), 0), sobel(gaussian_filter(lum, 1), 1))
    mask = (om_a.max(-1) < 0.97) & (lin_a.max(-1) * exposure < 4) & (grad < np.percentile(grad, 70))
    mask[:6], mask[-6:], mask[:, :6], mask[:, -6:] = False, False, False, False
    return dict(om=om_a, lin=lin_a, exposure=exposure, mask=mask)


def tone_wb(rgb, p):
    gr, gb, c, sh, hl = p
    lin = lt.srgb_decode(rgb) * np.array([np.exp(gr), 1.0, np.exp(gb)])
    return lt.tone(lt.srgb_encode(lin), c, sh, hl)


class Model:
    def __init__(self, shared, penf):
        self.shared, self.penf = shared, penf

    def neutral(self, rgb):
        """Baseline with the stock Natural table removed (first-order inverse)."""
        h, s, y, _ = hsl12.to_hsy(rgb, THETA, K)
        D = self.shared.design(h, s, y, self.shared.mask)
        return hsl12.apply(self.shared, rgb, -self.shared.stock.astype(np.float32), THETA, K,
                           self.shared.mask, design=D)

    def recipe(self, rgb, coeffs, design=None):
        return hsl12.apply(self.penf, rgb, np.asarray(coeffs).reshape(12, 3), THETA, K, 0x0FFF,
                           design=design)


def fit_look(model, data, look, luts):
    cube = lt.read_cube(luts, member(LOOKS[look]))
    src, tgt, lab_t = [], [], []
    for d in data:
        target = lt.fuji_render(d['lin'], cube, d['exposure'])
        m = d['mask'] & (target.max(-1) < 0.97)
        src.append(d['om'][m]); tgt.append(target[m])
    src, tgt = np.concatenate(src), np.concatenate(tgt)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(src))[:30000]
    src, tgt = src[idx], tgt[idx]
    lab_t = lt.lab_from_encoded(tgt)

    # Stage 1: tone/WB (plus a temporary global chroma that the table will take over).
    p_stock = lt.fit_model(src, lab_t, 'stock')
    tone_p = p_stock[:5]
    base = model.neutral(np.clip(tone_wb(src, tone_p), 0, 1))
    h, s, y, _ = hsl12.to_hsy(base, THETA, K)
    D = model.penf.design(h, s, y, 0x0FFF)

    # Stage 2: the twelve H/S/L coefficients with Olympus' own responses. Regularised:
    # each coefficient is pulled towards zero in proportion to how few pixels it acts on,
    # and neighbouring wheel sectors are pulled towards each other (sparse hues in two
    # photos must not get extreme values).
    support = np.abs(D[:, :, 1, 1]).sum(0)                       # S response mass per record
    weak = 1.0 / np.sqrt(1.0 + support / (0.02 * len(src)))       # ~1 for unused records
    scale = np.array([4000.0, 500.0, 300.0])
    wheel = np.array(WHEEL)

    def residual(x):
        out = model.recipe(base, x, design=D)
        c = x.reshape(12, 3) / scale
        smooth = (c[wheel] - c[np.roll(wheel, -1)]) * 0.06
        shrink = c * (0.01 + 0.15 * weak[:, None])
        return np.concatenate([((lt.lab_from_encoded(out) - lab_t) / np.sqrt(len(src))).ravel(),
                               smooth.ravel(), shrink.ravel()])
    x0 = np.zeros(36)
    fit = least_squares(residual, x0, bounds=BOUNDS, loss='soft_l1', f_scale=0.05,
                        diff_step=1e-2, max_nfev=200)
    coeffs = np.round(fit.x).astype(int).reshape(12, 3)

    def de(rgb):
        d = lt.delta_e2000(lt.lab_from_encoded(rgb), lab_t)
        return dict(median=round(float(np.median(d)), 2), p90=round(float(np.percentile(d, 90)), 2))
    return dict(
        look=look, tone_wb=dict(wb_red_gain=round(float(np.exp(tone_p[0])), 3),
                                wb_blue_gain=round(float(np.exp(tone_p[1])), 3),
                                contrast=round(float(tone_p[2]), 3), shadow=round(float(tone_p[3]), 3),
                                highlight=round(float(tone_p[4]), 3)),
        tone_params=[float(v) for v in tone_p],
        coefficients=coeffs.tolist(),
        delta_e2000=dict(baseline=de(src), tone_wb_only=de(model.neutral(np.clip(tone_wb(src, tone_p), 0, 1))),
                         full_recipe=de(model.recipe(base, coeffs.ravel(), design=D))),
        optimiser=dict(nfev=int(fit.nfev), status=int(fit.status)))


def render(model, rgb, rec):
    small = rgb.reshape(-1, 3)
    base = model.neutral(np.clip(tone_wb(small, rec['tone_params']), 0, 1))
    return model.recipe(base, np.array(rec['coefficients']).ravel()).reshape(rgb.shape)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--luts', type=Path, default=Path('generated/fuji-references/gfx-eterna-55-3d-lut-v110.zip'))
    ap.add_argument('--out', type=Path, default=Path('generated/recipes'))
    ap.add_argument('--looks', nargs='*', default=list(LOOKS))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    model = Model(hsl12.Basis('generated/hsl12/basis-shared.npz'), hsl12.Basis('generated/hsl12/basis-penf.npz'))
    provia = lt.read_cube(a.luts, member('PROVIA'))
    data = [prepare(r, b, a.luts, provia) for r, b in REFS]
    for look in a.looks:
        rec = fit_look(model, data, look, a.luts)
        (a.out / f'{look}.json').write_text(json.dumps(rec, indent=1) + '\n')
        cube = lt.read_cube(a.luts, member(LOOKS[look]))
        frames = []
        for i, d in enumerate(data):
            frames += [(f'Olympus baseline {i + 1}', d['om']),
                       (f'{look} recipe (model)', render(model, d['om'], rec)),
                       (f'Fuji {look} target', lt.fuji_render(d['lin'], cube, d['exposure']))]
        sheet(frames, a.out / f'{look}.jpg')
        print(look, rec['delta_e2000'], flush=True)


def sheet(frames, path, tw=384, th=288):
    from PIL import Image, ImageDraw
    cols = 3
    rows = (len(frames) + cols - 1) // cols
    img = Image.new('RGB', (tw * cols, (th + 22) * rows), '#f3f1ec')
    dr = ImageDraw.Draw(img)
    for i, (label, f) in enumerate(frames):
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        img.paste(Image.fromarray((np.clip(f, 0, 1) * 255 + .5).astype(np.uint8)).resize((tw, th)), (x, y + 22))
        dr.text((x + 6, y + 5), label, fill='black')
    img.save(path, quality=90)


if __name__ == '__main__':
    main()
