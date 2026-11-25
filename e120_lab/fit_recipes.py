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

# Graded looks: no Fuji LUT of their own; the target is a Fuji LUT render with a CIELAB grade on top
# (LEITER.md). Fitted like the Fuji looks (fit_look).
GRADED = {'leiter': 'CLASSIC-CHROME'}


def _bump(h, centre, width):
    d = (h - centre + 180.0) % 360.0 - 180.0
    return np.exp(-0.5 * (d / width) ** 2)


def leiter_grade(rgb):
    """Saul Leiter's 1950s colour (Kodachrome/Ektachrome, often past date) on top of Classic Chrome:
    a quiet, muted, slightly warm world with deep shadows and soft highlights, in which reds and
    oranges (umbrellas, signs, coats) still glow. Greens go olive and pale, blues towards a dull teal.
    CIELAB LCh, hue in degrees (red ~35, orange ~60, yellow ~90, green ~140, blue ~260)."""
    lab = lt.lab_from_encoded(np.clip(rgb, 0, 1))
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C, h = np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360.0
    gain = (0.80 + 0.55 * _bump(h, 35, 22) + 0.35 * _bump(h, 62, 14)
            - 0.25 * _bump(h, 140, 40) - 0.15 * _bump(h, 245, 40))
    h2 = h - 8.0 * _bump(h, 140, 40) - 12.0 * _bump(h, 260, 35)
    C2 = C * gain
    red = _bump(h, 35, 22) * np.clip(C / 60.0, 0, 1)
    x = np.clip(L / 100.0, 0, 1)
    t = np.clip((x - 0.75) / 0.25, 0, 1)
    L2 = 100.0 * (x ** 1.12 - 0.05 * t * t * (3 - 2 * t)) - 4.0 * red
    a2 = C2 * np.cos(np.radians(h2)) + 1.0
    b2 = C2 * np.sin(np.radians(h2)) + 3.0 * x
    return np.clip(lt.encoded_from_lab(np.stack([L2, a2, b2], -1)), 0, 1)


def target_render(d, cube, look):
    out = lt.fuji_render(d['lin'], cube, d['exposure'])
    return leiter_grade(out) if look == 'leiter' else out


def lut_name(look):
    return GRADED.get(look) or LOOKS[look]


# Monochrome looks (MONO-VIGNETTE.md). The Fuji LUT pack has ACROS only: filter variants put an
# idealised colour filter (transmission per Rec.2020-linear channel, applied as a channel mixer with
# the LUT's own weights, mono_target) in front of the ACROS LUT; "monochrome" is the luminance of PROVIA (Fuji's plain
# Monochrome has no LUT). Target: CIELAB L* only.
MONO = {
    'acros': ('ACROS', None),
    'acros-ye': ('ACROS', (1.0, 0.85, 0.35)),
    'acros-r': ('ACROS', (1.0, 0.30, 0.15)),
    'acros-g': ('ACROS', (0.45, 1.0, 0.40)),
    'monochrome': ('PROVIA', None),
}
# Saturation of every record. ColorCorrect's S change is coefficient x weight(S, H), the weight is
# ~0.0024 x S up to S 384 and falls to 0 at S 680; the caller clamps S + dS to 0..1023, so -1000
# takes every pixel up to S ~520 to exactly grey (native check in MONO-VIGNETTE.md).
S_MONO = -1000
L_MONO = 1000             # |L| bound, kept within +-1000 like S_MONO (editor +-7 is +-300)
# Rec.709/sRGB linear -> Rec.2020 linear (ITU-R BT.2087).
SRGB_TO_2020 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])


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
    cube = lt.read_cube(luts, member(lut_name(look)))
    src, tgt, lab_t = [], [], []
    for d in data:
        target = target_render(d, cube, look)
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


def mono_weights(cube):
    """The LUT's own channel weights around 18 % grey (dL*/dln c per channel, normalised).
    ACROS: about R 0.22, G 0.56, B 0.22."""
    def lstar(lin):
        return lt.lab_from_encoded(lt.apply_cube(cube, lt.flog2(np.asarray(lin, np.float32)[None])))[0, 0]
    w = []
    for c in range(3):
        up, dn = np.full(3, 0.18), np.full(3, 0.18)
        up[c] *= 1.1; dn[c] /= 1.1
        w.append(lstar(up) - lstar(dn))
    return np.array(w) / sum(w)


def mono_target(d, cube, transmission):
    """Fuji render of the scene. A filter adds, in L*, what it changes in a channel mixer built
    from the LUT's own weights (normalised, so grey stays grey at the same exposure): ACROS keeps
    its own colour rendering, and a filtered, strongly coloured pixel does not run into the LUT's
    per-channel shoulders (through the LUT directly most of the filter effect is lost)."""
    out = lt.fuji_render(d['lin'], cube, d['exposure'])
    if transmission is None:
        return out
    w = mono_weights(cube)

    def mixed(wt):
        y = d['lin'] @ (wt / wt.sum())
        g = lt.fuji_render(np.repeat(y[..., None], 3, -1).astype(np.float32), cube, d['exposure'])
        return lt.lab_from_encoded(g)[..., 0]
    lab = lt.lab_from_encoded(out)
    lab[..., 0] += mixed(w * np.asarray(transmission)) - mixed(w)
    lab[..., 1:] = 0
    return np.clip(lt.encoded_from_lab(lab), 0, 1)


def grey(rgb):
    """What a fixed-neutral-chroma pipeline (stock Grainy Film) shows: the BT.601 Y only."""
    y = hsl12.ycc(rgb)[0]
    return np.repeat(np.clip(y, 0, 1)[..., None], 3, -1)


def residual_chroma(rgb):
    lab = lt.lab_from_encoded(rgb)
    c = np.hypot(lab[..., 1], lab[..., 2])
    return dict(median=round(float(np.median(c)), 2), p99=round(float(np.percentile(c, 99)), 2),
                share_above_3=round(float((c > 3).mean()), 4))


def patches(provia):
    """Synthetic colour patches (the two photos hold few saturated colours, a filter needs them):
    24 hues x Olympus S 100..500 x Y 0.3/0.5/0.7, as sRGB-encoded 'baseline' and Rec.2020 linear
    'scene' with the exposure at which Provia renders 18 % grey like sRGB 18 % grey."""
    h, sat, y = np.meshgrid(np.arange(24) * 32768 / 24, [100, 200, 300, 400, 500], [0.3, 0.5, 0.7])
    rgb = hsl12.from_hsy(h.ravel(), sat.ravel(), y.ravel() * 1023, THETA, K)
    ok = (rgb.min(-1) > 0.02) & (rgb.max(-1) < 0.97)
    rgb = rgb[ok].astype(np.float32)
    lin = lt.srgb_decode(rgb) @ SRGB_TO_2020.T
    want = lt.lab_from_encoded(np.full((1, 3), lt.srgb_encode(np.array(0.18))))[0, 0]
    lo, hi = -4.0, 8.0
    for _ in range(40):
        mid = (lo + hi) / 2
        got = lt.lab_from_encoded(lt.fuji_render(np.full((1, 3), 0.18), provia, 2 ** mid))[0, 0]
        lo, hi = (mid, hi) if got < want else (lo, mid)
    return dict(om=rgb, lin=lin.astype(np.float32), exposure=2 ** ((lo + hi) / 2))


def fit_mono(model, data, look, luts, synth):
    """L-only recipe: S at S_MONO in all records, H 0, twelve L and the tone curve fitted to L*
    of the two photos plus the synthetic patches (a third of the samples)."""
    name, transmission = MONO[look]
    cube = lt.read_cube(luts, member(name))
    src, tgt = [], []
    for d in data:
        target = mono_target(d, cube, transmission)
        m = d['mask'] & (target.max(-1) < 0.97)
        src.append(d['om'][m]); tgt.append(target[m])
    src, tgt = np.concatenate(src), np.concatenate(tgt)
    idx = np.random.default_rng(0).permutation(len(src))[:20000]
    rep = int(np.ceil(10000 / len(synth['om'])))
    src = np.concatenate([src[idx], np.tile(synth['om'], (rep, 1))])
    tgt = np.concatenate([tgt[idx], np.tile(mono_target(synth, cube, transmission), (rep, 1))])
    l_t = lt.lab_from_encoded(tgt)[:, 0]

    def lstar(rgb):
        return lt.lab_from_encoded(grey(rgb))[:, 0]

    def base_of(t):
        return model.neutral(np.clip(tone_wb(src, [0.0, 0.0, *t]), 0, 1))

    # Stage 1: tone only, on near-grey pixels (a colour filter leaves grey alone, so the filter's
    # effect must not leak into the curve). The S coefficient never changes Y: grey output = base Y.
    flat = hsl12.to_hsy(src, THETA, K)[1] < 60

    def r_tone(t):
        return (lstar(base_of(t))[flat] - l_t[flat]) / np.sqrt(flat.sum())
    tone_p = least_squares(r_tone, np.zeros(3), bounds=([-1, -2, -2], [1, 2, 2]), loss='soft_l1',
                           f_scale=2.0).x
    base = base_of(tone_p)
    h, s, y, _ = hsl12.to_hsy(base, THETA, K)
    D = model.penf.design(h, s, y, 0x0FFF)
    support = np.abs(D[:, :, 2, 2]).sum(0)
    weak = 1.0 / np.sqrt(1.0 + support / (0.02 * len(src)))
    wheel = np.array(WHEEL)

    def coeffs_of(lv):
        c = np.zeros((12, 3)); c[:, 1] = S_MONO; c[:, 2] = lv
        return c

    # Stage 2: twelve L coefficients with Olympus' responses (same regularisation as fit_look).
    def r_l(c):                                  # c = L / 300 (one editor range per unit)
        out = model.recipe(base, coeffs_of(c * 300).ravel(), design=D)
        return np.concatenate([(lstar(out) - l_t) / np.sqrt(len(src)),
                               (c[wheel] - c[np.roll(wheel, -1)]) * 0.06, c * (0.01 + 0.15 * weak)])
    fit = least_squares(r_l, np.zeros(12), bounds=(-L_MONO / 300, L_MONO / 300), loss='soft_l1',
                        f_scale=0.05, max_nfev=400)
    coeffs = np.round(coeffs_of(fit.x * 300)).astype(int)
    out = model.recipe(base, coeffs.ravel(), design=D)

    def dl(rgb):
        d = np.abs(lstar(rgb) - l_t)
        return dict(median=round(float(np.median(d)), 2), p90=round(float(np.percentile(d, 90)), 2))
    return dict(
        look=look, mono=True, fuji_lut=name, filter_transmission=transmission,
        tone_wb=dict(wb_red_gain=None, wb_blue_gain=None, contrast=round(float(tone_p[0]), 3),
                     shadow=round(float(tone_p[1]), 3), highlight=round(float(tone_p[2]), 3)),
        tone_params=[0.0, 0.0] + [float(v) for v in tone_p],
        coefficients=coeffs.tolist(),
        delta_lstar=dict(baseline=dl(src), tone_only=dl(base), full_recipe=dl(out)),
        residual_chroma_colour_route=residual_chroma(out),
        optimiser=dict(nfev=int(fit.nfev), status=int(fit.status)))


def render(model, rgb, rec):
    small = rgb.reshape(-1, 3)
    base = model.neutral(np.clip(tone_wb(small, rec['tone_params']), 0, 1))
    return model.recipe(base, np.array(rec['coefficients']).ravel()).reshape(rgb.shape)


def colour_wheel(n=240):
    """sRGB-encoded test disc: hue around, Olympus S 0..1023 outwards, Y 0.55."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx - n / 2) / (n / 2), (yy - n / 2) / (n / 2)
    r = np.hypot(u, v)
    h = (np.degrees(np.arctan2(v, u)) % 360) * 32768 / 360
    rgb = hsl12.from_hsy(h, np.minimum(r, 1) * 1023, np.full_like(r, 0.55 * 1023), THETA, K)
    rgb = np.clip(rgb, 0, 1)
    rgb[r > 1] = 0.953, 0.945, 0.925
    return rgb, r <= 1


def mono_sheets(model, data, recs, luts, out):
    """Per look: test photo and colour disc as stock Grainy Film would show them (grey Y), as the
    colour route shows them (Muted look / Grain colour: residual chroma) and the Fuji target."""
    from PIL import Image, ImageDraw
    tw, th, wd = 320, 240, 240
    wheel, inside = colour_wheel(wd)
    img = Image.new('RGB', (150 + 3 * tw + 2 * wd + 40, (th + 6) * len(recs) + 30), '#f3f1ec')
    dr = ImageDraw.Draw(img)
    heads = ['Grau-Pfad (Modell)', 'Farbpfad: Rest-Chroma', 'Fuji-Ziel (offizielle LUT)',
             'Farbscheibe grau', 'Farbscheibe Farbpfad']
    xs = [150, 150 + tw, 150 + 2 * tw, 160 + 3 * tw, 170 + 3 * tw + wd]
    for x, t in zip(xs, heads):
        dr.text((x + 6, 8), t, fill='black')
    d = data[0]
    for i, rec in enumerate(recs):
        name, transmission = MONO[rec['look']]
        cube = lt.read_cube(luts, member(name))
        colour = render(model, d['om'], rec)
        wcol = render(model, wheel, rec)
        wcol[~inside] = wheel[~inside]
        wgrey = grey(wcol)
        wgrey[~inside] = wheel[~inside]
        tiles = [grey(colour), colour, grey(mono_target(d, cube, transmission)), wgrey, wcol]
        y = 30 + i * (th + 6)
        for j, (x, f) in enumerate(zip(xs, tiles)):
            size = (tw, th) if j < 3 else (wd, wd)
            img.paste(Image.fromarray((np.clip(f, 0, 1) * 255 + .5).astype(np.uint8)).resize(size), (x, y))
        dr.text((8, y + th // 2 - 14), rec['look'], fill='black')
        dr.text((8, y + th // 2 + 2), 'dL* %.1f' % rec['delta_lstar']['full_recipe']['median'], fill='#555')
    img.save(out, quality=88)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--luts', type=Path, default=Path('generated/fuji-references/gfx-eterna-55-3d-lut-v110.zip'))
    ap.add_argument('--out', type=Path, default=Path('generated/recipes'))
    ap.add_argument('--looks', nargs='*', default=list(LOOKS) + list(MONO) + list(GRADED))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    model = Model(hsl12.Basis('generated/hsl12/basis-shared.npz'), hsl12.Basis('generated/hsl12/basis-penf.npz'))
    provia = lt.read_cube(a.luts, member('PROVIA'))
    data = [prepare(r, b, a.luts, provia) for r, b in REFS]
    synth = patches(provia)
    for look in a.looks:
        if look in MONO:
            rec = fit_mono(model, data, look, a.luts, synth)
            name, transmission = MONO[look]
            cube = lt.read_cube(a.luts, member(name))
            target = lambda d: grey(mono_target(d, cube, transmission))
            shown = lambda d: grey(render(model, d['om'], rec))
            score = rec['delta_lstar']
        else:
            rec = fit_look(model, data, look, a.luts)
            cube = lt.read_cube(a.luts, member(lut_name(look)))
            target = lambda d, look=look, cube=cube: target_render(d, cube, look)
            shown = lambda d: render(model, d['om'], rec)
            score = rec['delta_e2000']
        (a.out / f'{look}.json').write_text(json.dumps(rec, indent=1) + '\n')
        frames = []
        for i, d in enumerate(data):
            frames += [(f'Olympus baseline {i + 1}', d['om']), (f'{look} recipe (model)', shown(d)),
                       (f'Fuji {look} target', target(d))]
        sheet(frames, a.out / f'{look}.jpg')
        print(look, score, flush=True)
    mono = [json.loads((a.out / f'{m}.json').read_text()) for m in MONO if (a.out / f'{m}.json').exists()]
    if mono:
        mono_sheets(model, data, mono, a.luts, a.out / 'overview-mono.jpg')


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
