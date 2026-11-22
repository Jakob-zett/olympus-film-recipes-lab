"""Desktop look test: how close can Olympus-reachable controls get to a Fuji look?

SPDX-License-Identifier: MIT

Builds a Fuji film-simulation target from the *same* E120 RAW (scene-linear
LibRaw development -> F-Gamut/BT.2020 -> F-Log2 -> official GFX ETERNA 55 LUT)
and fits two idealised edit models to the unchanged OM Workspace baseline:

* ``stock``: white-balance gains, contrast/shadow/highlight tone curve and global
  saturation -- roughly what the camera already offers without firmware work.
* ``hsl``: ``stock`` plus per-hue hue/chroma/lightness sectors -- roughly what the
  E120 H/S/L records could add if their visible hue regions turn out usable.
* ``split``: ``stock`` plus red/blue shadow/highlight curve offsets -- a
  tone-dependent tint (e.g. separate channel tone curves); ``hsl+split`` both.

The residual colour difference of each model answers whether the firmware HSL
work can matter for the look at all. Models are idealised upper bounds; they
are not OM Workspace renders, not camera values and not a recipe. Photos and
outputs stay local (``generated/`` is git-ignored). Needs numpy, pillow, rawpy
and scipy. No camera access, no firmware export.
"""
import argparse
import json
from pathlib import Path
import zipfile

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, sobel
from scipy.optimize import least_squares

from e120_lab.lab import require, sha
from e120_lab.orf_render_compare import pixels

LUT_ZIP_SHA = 'febfc7050999620651ca0cf162bf8b499970ef270b4da632765b61b958cf7940'
LUT_MEMBERS = {
    'classic-chrome': 'gfx-eterna-55-3d-lut-v110/65Grid/F-Log2/FLog2_to_CLASSIC-CHROME_65grid_V.1.00.cube',
    'classic-neg': 'gfx-eterna-55-3d-lut-v110/65Grid/F-Log2/FLog2_to_CLASSIC-Neg._65grid_V.1.00.cube',
    'provia': 'gfx-eterna-55-3d-lut-v110/65Grid/F-Log2/FLog2_to_PROVIA_65grid_V.1.00.cube',
}
SECTORS = 12
ANALYSIS = (288, 216)
PREVIEW = (1152, 864)

# --- colour maths -----------------------------------------------------------

SRGB_TO_XYZ = np.array([[0.4124564, 0.3575761, 0.1804375],
                        [0.2126729, 0.7151522, 0.0721750],
                        [0.0193339, 0.1191920, 0.9503041]])
WHITE = SRGB_TO_XYZ.sum(axis=1)


def srgb_decode(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def srgb_encode(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


def lab_from_encoded(rgb):
    xyz = srgb_decode(rgb) @ SRGB_TO_XYZ.T / WHITE
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def encoded_from_lab(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29)) * WHITE
    return srgb_encode(xyz @ np.linalg.inv(SRGB_TO_XYZ).T)


def delta_e2000(a, b):
    L1, a1, b1 = a[..., 0], a[..., 1], a[..., 2]
    L2, a2, b2 = b[..., 0], b[..., 1], b[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(C1p * C2p == 0, 0, np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh)))
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lpm, Cpm = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hpm = np.where(C1p * C2p == 0, hs, np.where(np.abs(h1p - h2p) > 180, np.where(hs < 360, hs + 360, hs - 360), hs)) / 2
    T = (1 - 0.17 * np.cos(np.radians(hpm - 30)) + 0.24 * np.cos(np.radians(2 * hpm))
         + 0.32 * np.cos(np.radians(3 * hpm + 6)) - 0.20 * np.cos(np.radians(4 * hpm - 63)))
    dth = 30 * np.exp(-((hpm - 275) / 25) ** 2)
    Rc = 2 * np.sqrt(Cpm ** 7 / (Cpm ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lpm - 50) ** 2 / np.sqrt(20 + (Lpm - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cpm, 1 + 0.015 * Cpm * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


# --- Fuji target ------------------------------------------------------------

def flog2(x):
    """Fujifilm F-Log2 encoding (data sheet constants), scene reflectance in."""
    x = np.maximum(x, 0)
    return np.where(x >= 0.000889, 0.245281 * np.log10(5.555556 * x + 0.064829) + 0.384316,
                    8.799461 * x + 0.092864)


def read_cube(zip_path, member):
    with zipfile.ZipFile(zip_path) as z:
        text = z.read(member).decode('ascii')
    size, rows = None, []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('LUT_3D_SIZE'):
            size = int(line.split()[1])
        elif line and (line[0].isdigit() or line[0] == '-'):
            rows.append([float(v) for v in line.split()])
    require(size and len(rows) == size ** 3, 'Unexpected cube layout')
    return np.asarray(rows, dtype=np.float32).reshape(size, size, size, 3)  # [b, g, r]


def apply_cube(cube, rgb):
    n = cube.shape[0]
    p = np.clip(rgb, 0, 1) * (n - 1)
    i0 = np.minimum(p.astype(int), n - 2)
    f = p - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    out = 0
    for db, wb in ((0, 1 - fb), (1, fb)):
        for dg, wg in ((0, 1 - fg), (1, fg)):
            for dr, wr in ((0, 1 - fr), (1, fr)):
                out = out + cube[b0 + db, g0 + dg, r0 + dr] * (wb * wg * wr)
    return out


def scene_linear(raw_path):
    import rawpy
    with rawpy.imread(str(raw_path)) as r:
        s = r.sizes
        lin = r.postprocess(use_camera_wb=True, output_color=rawpy.ColorSpace.Rec2020, gamma=(1, 1),
                            no_auto_bright=True, output_bps=16, half_size=True, user_flip=0,
                            highlight_mode=rawpy.HighlightMode.Blend)
    top, left = s.crop_top_margin // 2, s.crop_left_margin // 2
    lin = lin[top:top + s.crop_height // 2, left:left + s.crop_width // 2]
    return lin.astype(np.float32) / 65535


def resize(rgb, size):
    """Area resize of float images through 16-bit channels (no 8-bit loss)."""
    chans = [Image.fromarray((np.clip(rgb[..., c], 0, 1) * 65535).astype(np.uint16).astype(np.int32), 'I')
             .resize(size, Image.BOX) for c in range(3)]
    return np.stack([np.asarray(c, dtype=np.float32) / 65535 for c in chans], -1)


def luminance(enc):
    return srgb_decode(enc) @ SRGB_TO_XYZ[1]


def fuji_render(lin, cube, exposure):
    return np.clip(apply_cube(cube, flog2(lin * exposure)), 0, 1)


def match_exposure(lin_small, cube_provia, om_small):
    """Exposure so that the Provia render matches the OM baseline's median luminance."""
    goal = np.median(luminance(om_small))
    lo, hi = -4.0, 8.0
    for _ in range(40):
        mid = (lo + hi) / 2
        got = np.median(luminance(fuji_render(lin_small, cube_provia, 2 ** mid)))
        lo, hi = (mid, hi) if got < goal else (lo, mid)
    return 2 ** ((lo + hi) / 2)


def align(om_small, lin_small):
    """Fit a small radial scale (OM lens correction) between the two developments."""
    a = gaussian_filter(np.log(luminance(om_small) + 1e-3), 1.5)
    b0 = np.log(lin_small @ np.array([0.2627, 0.6780, 0.0593]) + 1e-4)
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cy, cx = (h - 1) / 2, (w - 1) / 2

    def warp(params, img):
        s, k1 = params
        u, v = (xx - cx) / cx, (yy - cy) / cx
        r2 = u * u + v * v
        m = s * (1 + k1 * r2)
        from scipy.ndimage import map_coordinates
        return map_coordinates(img, [cy + v * m * cx, cx + u * m * cx], order=1, mode='nearest')

    def loss(params):
        bb = gaussian_filter(warp(params, b0), 1.5)
        aa, bb = a[8:-8, 8:-8], bb[8:-8, 8:-8]
        aa, bb = (aa - aa.mean()) / aa.std(), (bb - bb.mean()) / bb.std()
        return (aa - bb).ravel()

    fit = least_squares(loss, [1.0, 0.0], diff_step=1e-3)
    return fit.x, warp


# --- edit models ------------------------------------------------------------

def tone(v, c, sh, hl):
    bump = lambda x, m, w: np.exp(-((x - m) / w) ** 2)
    y = v + c * (v - 0.5) * 4 * v * (1 - v) + sh * 0.25 * bump(v, 0.18, 0.15) + hl * 0.25 * bump(v, 0.82, 0.15)
    return np.clip(y, 0, 1)


MODELS = {  # name: (per-channel shadow/highlight tint, per-hue sectors)
    'stock': (False, False),
    'split': (True, False),
    'hsl': (False, True),
    'hsl+split': (True, True),
}


def model_size(kind):
    split, sectors = MODELS[kind]
    return 6 + 4 * split + SECTORS * 3 * sectors


def apply_model(params, enc, kind):
    """Idealised edit chain on an sRGB-encoded image; returns CIELAB.

    stock: WB gains, contrast/shadow/highlight curve, global chroma.
    split: + red/blue shadow and highlight curve offsets (tone-dependent tint).
    hsl:   + per-hue hue/chroma/lightness sectors.
    """
    split, sectors = MODELS[kind]
    gr, gb, c, sh, hl, sat = params[:6]
    lin = srgb_decode(enc) * np.array([np.exp(gr), 1.0, np.exp(gb)])
    v = srgb_encode(lin)
    if split:
        rs, rh, bs, bh = params[6:10]
        offsets = np.array([[rs, 0, bs], [rh, 0, bh]])
        curves = np.stack([tone(v[..., i], c, sh + offsets[0, i], hl + offsets[1, i]) for i in range(3)], -1)
    else:
        curves = tone(v, c, sh, hl)
    lab = lab_from_encoded(curves)
    C, h = np.hypot(lab[..., 1], lab[..., 2]), np.arctan2(lab[..., 2], lab[..., 1])
    C = C * np.exp(sat)
    L = lab[..., 0]
    if sectors:
        p = params[-SECTORS * 3:].reshape(SECTORS, 3)
        pos = (np.degrees(h) % 360) / (360 / SECTORS)
        i0 = pos.astype(int) % SECTORS
        f = pos - np.floor(pos)
        pick = lambda k: p[i0, k] * (1 - f) + p[(i0 + 1) % SECTORS, k] * f
        weight = np.clip(C / 20, 0, 1)  # neutral pixels have no hue to steer
        h = h + np.radians(pick(0)) * weight
        C = C * np.exp(pick(1) * weight)
        L = L + pick(2) * weight
    return np.stack([L, C * np.cos(h), C * np.sin(h)], -1)


def fit_model(src, target_lab, kind, start=None):
    split, sectors = MODELS[kind]
    lo = [-1, -1, -1, -2, -2, -1.5] + [-1] * 4 * split + [-45, -1.5, -25] * SECTORS * sectors
    hi = [1, 1, 1, 2, 2, 1.5] + [1] * 4 * split + [45, 1.5, 25] * SECTORS * sectors
    reg = np.array([0] * 6 + [0] * 4 * split + [0.05, 2.0, 0.2] * SECTORS * sectors)
    x0 = np.zeros(len(lo))
    if start is not None:
        x0[:6] = start[:6]

    def residual(p):
        d = apply_model(p, src, kind) - target_lab
        return np.concatenate([d.ravel() / np.sqrt(len(d)), reg * p / 10])

    return least_squares(residual, x0, bounds=(lo, hi), loss='soft_l1', f_scale=0.05).x


def stats(a, b, mask):
    d = delta_e2000(a, b)[mask]
    return dict(mean=round(float(d.mean()), 2), median=round(float(np.median(d)), 2),
                p90=round(float(np.percentile(d, 90)), 2), share_below_3=round(float((d < 3).mean()), 3))


def hue_requirements(params):
    names = ['magenta-red', 'red', 'orange/skin', 'yellow', 'yellow-green', 'green',
             'green-cyan', 'cyan', 'sky blue', 'blue', 'violet', 'purple']
    p = params[-SECTORS * 3:].reshape(SECTORS, 3)
    return [dict(lab_hue_deg=int(i * 360 / SECTORS), approx=names[i], hue_shift_deg=round(float(r[0]), 1),
                 chroma_factor=round(float(np.exp(r[1])), 2), lightness_delta=round(float(r[2]), 1))
            for i, r in enumerate(p)]


def contact_sheet(frames, path, tw=576, th=432):
    sheet = Image.new('RGB', (tw * 2, (th + 28) * 2), '#f3f1ec')
    draw = ImageDraw.Draw(sheet)
    for i, (label, img) in enumerate(frames):
        x, y = (i % 2) * tw, (i // 2) * (th + 28)
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y + 28))
        draw.text((x + 8, y + 8), label, fill='black')
    sheet.save(path)


# --- main -------------------------------------------------------------------

def run(raw, baseline, lut_zip, look, out):
    require(sha(Path(lut_zip).read_bytes()) == LUT_ZIP_SHA, 'Unexpected Fuji LUT archive')
    require(not out.exists(), 'Choose a new output directory')
    om, meta = pixels(baseline)
    om = om.astype(np.float32) / 65535
    lin = scene_linear(raw)
    require(lin.shape[0] * 2 == om.shape[0] and lin.shape[1] * 2 == om.shape[1], 'Geometry mismatch')

    om_a, lin_a = resize(om, ANALYSIS), resize(np.clip(lin, 0, 1), ANALYSIS)
    (scale, k1), _ = align(om_a, lin_a)

    def warped(img, size):
        small = resize(np.clip(img, 0, 1), size)
        h, w = small.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cy, cx = (h - 1) / 2, (w - 1) / 2
        u, v = (xx - cx) / cx, (yy - cy) / cx
        m = scale * (1 + k1 * (u * u + v * v))
        from scipy.ndimage import map_coordinates
        return np.stack([map_coordinates(small[..., c], [cy + v * m * cx, cx + u * m * cx], order=1, mode='nearest')
                         for c in range(3)], -1)

    lin_a, lin_p = warped(lin, ANALYSIS), warped(lin, PREVIEW)
    om_p = resize(om, PREVIEW)
    provia = read_cube(lut_zip, LUT_MEMBERS['provia'])
    cube = read_cube(lut_zip, LUT_MEMBERS[look])
    exposure = match_exposure(lin_a, provia, om_a)
    target_a, target_p = fuji_render(lin_a, cube, exposure), fuji_render(lin_p, cube, exposure)
    provia_a = fuji_render(lin_a, provia, exposure)

    # Fit only where both developments are unclipped and locally smooth (alignment-robust).
    lum = luminance(om_a)
    grad = np.hypot(sobel(gaussian_filter(lum, 1), 0), sobel(gaussian_filter(lum, 1), 1))
    mask = (om_a.max(-1) < 0.97) & (target_a.max(-1) < 0.97) & (lin_a.max(-1) * exposure < 4) & \
        (grad < np.percentile(grad, 70))
    mask[:6], mask[-6:], mask[:, :6], mask[:, -6:] = False, False, False, False
    tgt_lab = lab_from_encoded(target_a)
    out.mkdir(parents=True)

    def fit_pair(source_a, source_p, fit_mask, label, stem):
        rng = np.random.default_rng(0)
        idx = rng.permutation(np.flatnonzero(fit_mask))[:25000]
        src, tgt = source_a.reshape(-1, 3)[idx], tgt_lab.reshape(-1, 3)[idx]
        fits = {'stock': fit_model(src, tgt, 'stock')}
        for kind in ('split', 'hsl', 'hsl+split'):
            fits[kind] = fit_model(src, tgt, kind, fits['stock'])
        best = 'hsl+split'
        frames = [(label, source_p),
                  ('Stock controls fit', encoded_from_lab(apply_model(fits['stock'], source_p, 'stock'))),
                  ('Stock + per-hue HSL fit', encoded_from_lab(apply_model(fits['hsl'], source_p, 'hsl'))),
                  (f'Fuji {look} target (same RAW)', target_p)]
        contact_sheet(frames, out / f'{stem}.png')
        contact_sheet([(label, source_p),
                       ('Stock + tone-dependent tint fit', encoded_from_lab(apply_model(fits['split'], source_p, 'split'))),
                       ('Stock + tint + per-hue HSL fit', encoded_from_lab(apply_model(fits[best], source_p, best))),
                       (f'Fuji {look} target (same RAW)', target_p)], out / f'{stem}-tint.png')
        gr, gb, c, sh, hl, sat = fits['stock'][:6]
        return dict(
            fitted_pixels=int(len(idx)),
            delta_e2000=dict(source=stats(lab_from_encoded(source_a), tgt_lab, fit_mask),
                             **{kind: stats(apply_model(p, source_a, kind), tgt_lab, fit_mask)
                                for kind, p in fits.items()}),
            split_tint_fit=dict(zip(('red_shadow', 'red_highlight', 'blue_shadow', 'blue_highlight'),
                                    [round(float(v), 3) for v in fits['split'][6:10]])),
            stock_fit=dict(wb_red_gain=round(float(np.exp(gr)), 3), wb_blue_gain=round(float(np.exp(gb)), 3),
                           contrast=round(float(c), 3), shadow=round(float(sh), 3), highlight=round(float(hl), 3),
                           chroma_factor=round(float(np.exp(sat)), 3)),
            hsl_fit_sectors=hue_requirements(fits['hsl']))

    # 1) Olympus rendering -> Fuji look (includes base colour-science differences).
    olympus = fit_pair(om_a, om_p, mask, 'OM Workspace baseline', 'olympus-to-look')
    # 2) Fuji Provia -> Fuji look: identical geometry/base, isolates the look's own character.
    provia_p = fuji_render(lin_p, provia, exposure)
    pmask = (provia_a.max(-1) < 0.97) & (target_a.max(-1) < 0.97)
    character = fit_pair(provia_a, provia_p, pmask, 'Fuji Provia (same RAW)', 'provia-to-look')
    baseline_vs_provia = stats(lab_from_encoded(om_a), lab_from_encoded(provia_a), mask)

    report = dict(
        look=look, raw_sha256=sha(Path(raw).read_bytes()), baseline=meta, lut_member=LUT_MEMBERS[look],
        exposure_scale=round(float(exposure), 4), alignment=dict(scale=round(float(scale), 5), k1=round(float(k1), 5)),
        olympus_to_look=olympus, provia_to_look=character, olympus_baseline_vs_fuji_provia=baseline_vs_provia,
        assumptions=['Target uses LibRaw camera matrix + as-shot WB, F-Gamut=BT.2020, F-Log2 data-sheet curve.',
                     'LUT output (BT.709) is displayed as sRGB code values, as photo viewers would show it.',
                     'Exposure matches the Provia render median luminance to the OM baseline.',
                     'Edit models are idealised; they are not OM Workspace renders, camera values or recipes.',
                     'Sector hue names are rough CIELAB labels, not E120 record identities.'],
        camera_accessed=False, firmware_exported=False)
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--luts', type=Path, required=True)
    parser.add_argument('--look', choices=sorted(LUT_MEMBERS), default='classic-chrome')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = run(args.raw, args.baseline, args.luts, args.look, args.out)
    print(json.dumps(dict(look=report['look'], olympus_to_look=report['olympus_to_look']['delta_e2000'],
                          provia_to_look=report['provia_to_look']['delta_e2000'],
                          olympus_vs_provia=report['olympus_baseline_vs_fuji_provia'],
                          alignment=report['alignment'], exposure=report['exposure_scale']), indent=1))


if __name__ == '__main__':
    main()
