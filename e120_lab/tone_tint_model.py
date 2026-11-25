"""Offline model: how much of a Fuji look's tone-dependent tint can each E120 stage carry?

SPDX-License-Identifier: MIT

Same target and data as fit_recipes.py: the official GFX ETERNA 55 F-Log2 LUTs on the two E120
reference RAWs, against the unchanged OM Workspace baseline renders. Candidate stages
(TONE-TINT.md has the firmware evidence for each):

* ``recipe``      today's chain: WB gains, the Y tone curve, the 12-colour H/S/L recipe
                  (fit_recipes.fit_look, unchanged).
* ``cbcr``        + a constant Cb/Cr offset after the tone curve: what a fixed-chroma word, the
                  Monotone toning bytes or the grain mixer's output offsets (+140) could add.
                  Not luminance dependent.
* ``rgb``         + three per-channel curves before the tone curve: the E120 RGB gamma stage
                  (selector 0x604B8098, packed 3 x 10-bit LUT), which Cross Process and Vintage use
                  with three different curves. Parametrised as 9-knot piecewise-linear deltas on the
                  display-encoded value, exactly as the plugin rebuilds them from the stock gamma.
* ``rgb_addon``   the shipped recipe (generated/recipes/<look>.json) kept as it is and only the
                  three curves fitted on top: what the fenykl prototype adds without refitting.

Two measures: CIEDE2000 on the image pixels (as fit_recipes) and the grey-axis tint: for neutral
greys, the model's a*/b* against the Fuji look's own a*/b* at the same L* (CN's split tone shows
there directly). Desktop model only, no camera, no firmware. Needs numpy, scipy, pillow, rawpy.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from e120_lab import fit_recipes as fr
from e120_lab import hsl12
from e120_lab import look_test as lt
from e120_lab.lab import require

KNOTS = np.linspace(0.0, 1.0, 9)
FREE = len(KNOTS) - 1          # the knot at 1.0 stays 0: white stays white (clipped highlights neutral)
VARIANTS = ('recipe', 'cbcr', 'rgb', 'rgb_addon')
GREY_L = (15, 25, 35, 50, 65, 80, 90)


# --- the candidate stages -------------------------------------------------------------------

def expand(free):
    """3 x FREE fitted knot deltas -> 3 x 9, the last knot 0."""
    return np.concatenate([np.asarray(free, float).reshape(3, FREE), np.zeros((3, 1))], 1)


def channel_curves(enc, deltas):
    """Per-channel curves enc -> enc + delta_c(enc), delta piecewise linear on KNOTS (3 x 9)."""
    d = np.asarray(deltas, float).reshape(3, len(KNOTS))
    return np.clip(np.stack([enc[..., c] + np.interp(enc[..., c], KNOTS, d[c]) for c in range(3)], -1), 0, 1)


def cbcr_offset(enc, cb, cr):
    y, b, r = hsl12.ycc(enc)
    return np.clip(hsl12.rgb_from_ycc(y, b + cb, r + cr), 0, 1)


def pre(rgb, tone_p, deltas=None, cbcr=None):
    """WB in linear, then (camera order) RGB gamma-stage curves, then the tone curve."""
    gr, gb, c, sh, hl = tone_p
    enc = lt.srgb_encode(lt.srgb_decode(rgb) * np.array([np.exp(gr), 1.0, np.exp(gb)]))
    if deltas is not None:
        enc = channel_curves(enc, deltas)
    out = lt.tone(enc, c, sh, hl)
    if cbcr is not None:
        out = cbcr_offset(out, *cbcr)
    return out


def curve_penalty(deltas, weight):
    d = np.asarray(deltas, float).reshape(3, len(KNOTS))
    rough = np.diff(d, 2, axis=1) * weight                       # smooth curves
    step = np.diff(KNOTS)[None, :]
    slope = np.minimum(0.0, 1.0 + np.diff(d, axis=1) / step) * 5  # keep each curve monotone
    return np.concatenate([rough.ravel(), slope.ravel(), 0.02 * d.ravel()])


def monotone(deltas):
    x = np.linspace(0, 1, 1024)
    return bool(all(np.all(np.diff(x + np.interp(x, KNOTS, d)) >= -1e-9)
                    for d in np.asarray(deltas).reshape(3, len(KNOTS))))


# --- fitting --------------------------------------------------------------------------------

def stage1(src, lab_t, extra):
    """WB, tone, temporary global chroma (as fit_recipes) plus the candidate's parameters."""
    n = {'recipe': 0, 'cbcr': 2, 'rgb': 3 * FREE}[extra]
    lo = [-1, -1, -1, -2, -2, -1.5] + ([-0.08] * 2 if extra == 'cbcr' else [-0.25] * n)
    hi = [1, 1, 1, 2, 2, 1.5] + ([0.08] * 2 if extra == 'cbcr' else [0.25] * n)

    def render(p):
        kw = dict(cbcr=p[6:8]) if extra == 'cbcr' else dict(deltas=expand(p[6:])) if extra == 'rgb' else {}
        lab = lt.lab_from_encoded(pre(src, p[:5], **kw))
        C, h = np.hypot(lab[..., 1], lab[..., 2]), np.arctan2(lab[..., 2], lab[..., 1])
        C = C * np.exp(p[5])
        return np.stack([lab[..., 0], C * np.cos(h), C * np.sin(h)], -1)

    def residual(p):
        r = ((render(p) - lab_t) / np.sqrt(len(src))).ravel()
        return np.concatenate([r, curve_penalty(expand(p[6:]), 0.3)]) if extra == 'rgb' else r

    p = least_squares(residual, np.zeros(6 + n), bounds=(lo, hi), loss='soft_l1', f_scale=0.05,
                      diff_step=1e-3).x
    return p[:5], (p[6:8] if extra == 'cbcr' else None), (expand(p[6:]) if extra == 'rgb' else None)


def stage2(model, base, lab_t):
    """fit_recipes' twelve-coefficient H/S/L fit, same regularisation."""
    h, s, y, _ = hsl12.to_hsy(base, fr.THETA, fr.K)
    D = model.penf.design(h, s, y, 0x0FFF)
    support = np.abs(D[:, :, 1, 1]).sum(0)
    weak = 1.0 / np.sqrt(1.0 + support / (0.02 * len(base)))
    scale = np.array([4000.0, 500.0, 300.0])
    wheel = np.array(fr.WHEEL)

    def residual(x):
        out = model.recipe(base, x, design=D)
        c = x.reshape(12, 3) / scale
        smooth = (c[wheel] - c[np.roll(wheel, -1)]) * 0.06
        shrink = c * (0.01 + 0.15 * weak[:, None])
        return np.concatenate([((lt.lab_from_encoded(out) - lab_t) / np.sqrt(len(base))).ravel(),
                               smooth.ravel(), shrink.ravel()])
    fit = least_squares(residual, np.zeros(36), bounds=fr.BOUNDS, loss='soft_l1', f_scale=0.05,
                        diff_step=1e-2, max_nfev=200)
    return np.round(fit.x).astype(int)


def addon(model, src, lab_t, rec):
    """Only the three curves, the shipped recipe (WB, tone, coefficients) fixed."""
    tone_p, coeffs = rec['tone_params'], np.array(rec['coefficients']).ravel()

    def residual(f):
        d = expand(f)
        out = model.recipe(model.neutral(pre(src, tone_p, deltas=d)), coeffs)
        return np.concatenate([((lt.lab_from_encoded(out) - lab_t) / np.sqrt(len(src))).ravel(),
                               curve_penalty(d, 0.3)])
    return expand(least_squares(residual, np.zeros(3 * FREE), bounds=(-0.25, 0.25), loss='soft_l1',
                                f_scale=0.05, diff_step=1e-3, max_nfev=60).x)


def de(lab, lab_t):
    d = lt.delta_e2000(lab, lab_t)
    return dict(median=round(float(np.median(d)), 2), p90=round(float(np.percentile(d, 90)), 2))


# --- grey axis ------------------------------------------------------------------------------

def target_grey(data, cube, look=None):
    """The look's a*/b* for neutral scene greys, as a function of its L*."""
    expo = float(np.mean([d['exposure'] for d in data]))
    x = np.geomspace(1e-4, 2.0, 400)
    enc = lt.fuji_render(np.repeat(x[:, None], 3, 1), cube, expo)
    if look == 'leiter':
        enc = fr.leiter_grade(enc)
    lab = lt.lab_from_encoded(enc)
    keep = np.r_[True, np.diff(lab[:, 0]) > 1e-3]
    return lab[keep]


def grey_tint(lab_t_grey, render):
    """Model on neutral greys vs the look's own grey tint at the model's L*."""
    v = np.linspace(0.03, 0.97, 200)
    lab = lt.lab_from_encoded(render(np.repeat(v[:, None], 3, 1)))
    ta = np.interp(lab[:, 0], lab_t_grey[:, 0], lab_t_grey[:, 1])
    tb = np.interp(lab[:, 0], lab_t_grey[:, 0], lab_t_grey[:, 2])
    err = np.hypot(lab[:, 1] - ta, lab[:, 2] - tb)
    sel = (lab[:, 0] > 10) & (lab[:, 0] < 92)
    at = {L: [round(float(np.interp(L, lab[:, 0], lab[:, k])), 2) for k in (1, 2)] for L in GREY_L}
    return dict(rms_ab_error=round(float(np.sqrt(np.mean(err[sel] ** 2))), 2), model_ab_at_L=at)


def grey_summary(lab_t_grey):
    a = {L: [round(float(np.interp(L, lab_t_grey[:, 0], lab_t_grey[:, k])), 2) for k in (1, 2)]
         for L in GREY_L}
    span = np.array(list(a.values()))
    return dict(look_ab_at_L=a, ab_span_L15_to_L90=[round(float(np.ptp(span[:, k])), 2) for k in (0, 1)])


# --- one look -------------------------------------------------------------------------------

def run_look(model, data, look, luts, shipped):
    cube = lt.read_cube(luts, fr.member(fr.lut_name(look)))
    src, tgt = [], []
    for d in data:
        target = fr.target_render(d, cube, look)
        m = d['mask'] & (target.max(-1) < 0.97)
        src.append(d['om'][m]); tgt.append(target[m])
    src, tgt = np.concatenate(src), np.concatenate(tgt)
    idx = np.random.default_rng(0).permutation(len(src))[:30000]
    src, lab_t = src[idx], lt.lab_from_encoded(tgt[idx])
    grey_t = target_grey(data, cube, look)
    out = dict(look=look, grey_axis=grey_summary(grey_t), variants={})

    for v in ('recipe', 'cbcr', 'rgb'):
        tone_p, cbcr, deltas = stage1(src, lab_t, v)
        base = model.neutral(pre(src, tone_p, deltas=deltas, cbcr=cbcr))
        coeffs = stage2(model, base, lab_t)
        final = model.recipe(base, coeffs)

        def render(rgb, tone_p=tone_p, deltas=deltas, cbcr=cbcr, coeffs=coeffs):
            return model.recipe(model.neutral(pre(rgb, tone_p, deltas=deltas, cbcr=cbcr)), coeffs)
        out['variants'][v] = dict(delta_e2000=de(lt.lab_from_encoded(final), lab_t),
                                  grey=grey_tint(grey_t, render),
                                  tone_params=[round(float(x), 4) for x in tone_p])
        if cbcr is not None:
            out['variants'][v]['cbcr'] = [round(float(x), 4) for x in cbcr]
        if deltas is not None:
            out['variants'][v]['deltas'] = np.round(deltas.reshape(3, -1), 4).tolist()
            out['variants'][v]['monotone'] = monotone(deltas)

    if shipped is not None:
        rec = json.loads(shipped.read_text())
        coeffs = np.array(rec['coefficients']).ravel()

        def as_shipped(rgb, d=None):
            return model.recipe(model.neutral(pre(rgb, rec['tone_params'], deltas=d)), coeffs)
        sub = np.random.default_rng(1).permutation(len(src))[:12000]
        d = addon(model, src[sub], lab_t[sub], rec)
        out['variants']['shipped_recipe'] = dict(delta_e2000=de(lt.lab_from_encoded(as_shipped(src)), lab_t),
                                                 grey=grey_tint(grey_t, as_shipped))
        out['variants']['rgb_addon'] = dict(
            delta_e2000=de(lt.lab_from_encoded(as_shipped(src, d)), lab_t),
            grey=grey_tint(grey_t, lambda rgb: as_shipped(rgb, d)),
            deltas=np.round(d.reshape(3, -1), 4).tolist(), monotone=monotone(d),
            knots_q10=knots_q10(d))
    return out


def knots_q10(deltas):
    """The curves for the plugin: delta at each knot in 1/1023 display units, R/G/B."""
    return np.round(np.asarray(deltas).reshape(3, len(KNOTS)) * 1023).astype(int).tolist()


def write_header(results, out):
    """fenykl look_tint.h: the rgb_addon knots per look, in export_look_header.py's order."""
    from e120_lab.export_look_header import ORDER, LABELS
    lines = ['/* GENERATED by olympus-e120-lab e120_lab/tone_tint_model.py --header: do not edit, do not commit.',
             ' * Per-channel tint for each "Muted look" recipe (LOOK_FUJI_NAMES order): delta at the knots',
             ' * k * 1023 / 8 in 1/1023 display units, R/G/B, fitted on top of the shipped recipe. */',
             '#ifndef _LOOK_TINT_H', '#define _LOOK_TINT_H', '', '#define LOOK_TINT_KNOTS \\']
    for look in ORDER:
        if look in fr.MONO:   # grey looks keep their neutral grey: a zero tint keeps the index order
            zero = ', '.join('{ ' + ', '.join('0' for _ in KNOTS) + ' }' for _ in range(3))
            lines.append(f'\t{{ "{LABELS[look]}", {{ {zero} }} }}, \\')
            continue
        res = json.loads((results / f'{look}.json').read_text())['variants']['rgb_addon']
        require(res['monotone'], f'{look}: tint curve not monotone')
        k = res['knots_q10']
        require(all(row[-1] == 0 for row in k), f'{look}: white not stock')
        rows = ', '.join('{ ' + ', '.join(str(v) for v in row) + ' }' for row in k)
        lines.append(f'\t{{ "{LABELS[look]}", {{ {rows} }} }}, \\')
    lines += ['', '#endif', '']
    out.write_text('\n'.join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--header', type=Path, help='only write fenykl look_tint.h from the results in --out')
    ap.add_argument('--luts', type=Path, default=Path('generated/fuji-references/gfx-eterna-55-3d-lut-v110.zip'))
    ap.add_argument('--recipes', type=Path, default=Path('generated/recipes'))
    ap.add_argument('--out', type=Path, default=Path('generated/tone-tint'))
    ap.add_argument('--looks', nargs='*', default=list(fr.LOOKS) + list(fr.GRADED))
    a = ap.parse_args()
    if a.header:
        write_header(a.out, a.header)
        print(f'wrote {a.header}')
        return
    a.out.mkdir(parents=True, exist_ok=True)
    model = fr.Model(hsl12.Basis('generated/hsl12/basis-shared.npz'), hsl12.Basis('generated/hsl12/basis-penf.npz'))
    provia = lt.read_cube(a.luts, fr.member('PROVIA'))
    data = [fr.prepare(r, b, a.luts, provia) for r, b in fr.REFS]
    for look in a.looks:
        shipped = a.recipes / f'{look}.json'
        res = run_look(model, data, look, a.luts, shipped if shipped.exists() else None)
        (a.out / f'{look}.json').write_text(json.dumps(res, indent=1) + '\n')
        print(look, {k: (v['delta_e2000'], v['grey']['rms_ab_error']) for k, v in res['variants'].items()},
              flush=True)


if __name__ == '__main__':
    main()
