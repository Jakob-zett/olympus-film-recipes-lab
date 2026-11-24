"""Fast model of the Olympus H/S/L colour-correction stage on real images.

SPDX-License-Identifier: MIT

Olympus' own CYC16Bit::ColorCorrect (OM Workspace 2.5.0.2, OlyPomegranate) is
linear and additive in the twelve records' H/S/L coefficients (checked to one
rounding unit). Its response to each single coefficient is precomputed on an
H/S/Y grid (``generated/hsl12/basis-*.npz``, made by the native worker); this
module interpolates that basis, so any recipe can be applied to an image in
milliseconds.

Colour space: the native CbCr2HS is H = atan2(Cr, Cb) on 0..32768 and S = |CbCr|
for |Cb|,|Cr| <= 1023. The image-to-CbCr step of the desktop/camera pipeline is
approximated by BT.601 YCbCr of the sRGB-encoded image, rotated by ``theta`` and
scaled by ``k`` (calibrated against an OM Workspace render, see calibrate()).
"""
import numpy as np


class Basis:
    def __init__(self, path):
        d = np.load(path)
        self.b = d['basis'].astype(np.float32)          # [rec, axis, H, S, Y, out(h,s,y)]
        self.H, self.S, self.Y = d['H'], d['S'], d['Y']
        self.stock = d['stock']
        self.mask = int(d['mask'])

    def weights(self, h, s, y):
        """Trilinear interpolation indices/weights for arrays h (0..32768), s, y (0..1023)."""
        nh = len(self.H)
        hp = (h % 32768) / 256.0
        h0 = np.floor(hp).astype(int) % nh
        fh = hp - np.floor(hp)
        sp = np.interp(s, self.S, np.arange(len(self.S)))
        s0 = np.minimum(np.floor(sp).astype(int), len(self.S) - 2)
        fs = sp - s0
        yp = np.interp(y, self.Y, np.arange(len(self.Y)))
        y0 = np.minimum(np.floor(yp).astype(int), len(self.Y) - 2)
        fy = yp - y0
        return h0, fh, s0, fs, y0, fy

    def design(self, h, s, y, active=None):
        """Per-pixel response to a unit coefficient: array [n, 12, 3(axis), 3(out)]."""
        h0, fh, s0, fs, y0, fy = self.weights(h, s, y)
        nh = len(self.H)
        out = 0
        for dh, wh in ((0, 1 - fh), (1, fh)):
            hi = (h0 + dh) % nh
            for ds, ws in ((0, 1 - fs), (1, fs)):
                for dy, wy in ((0, 1 - fy), (1, fy)):
                    w = (wh * ws * wy)[:, None, None, None]
                    out = out + w * np.moveaxis(self.b[:, :, hi, s0 + ds, y0 + dy, :], 2, 0)
        if active is not None:
            m = np.array([(active >> r) & 1 for r in range(12)], dtype=np.float32)
            out = out * m[None, :, None, None]
        return out


def ycc(rgb):
    y = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    return y, (rgb[..., 2] - y) / 1.772, (rgb[..., 0] - y) / 1.402


def rgb_from_ycc(y, cb, cr):
    r = y + 1.402 * cr
    b = y + 1.772 * cb
    g = (y - 0.299 * r - 0.114 * b) / 0.587
    return np.stack([r, g, b], -1)


def to_hsy(rgb, theta, k):
    y, cb, cr = ycc(rgb)
    ang = np.arctan2(cr, cb) + np.radians(theta)
    c = np.hypot(cb, cr) * k
    h = (np.degrees(ang) % 360) * 32768 / 360
    return h, np.clip(c, 0, 1023), np.clip(y * 1023, 0, 1023), c


def from_hsy(h, c, y10, theta, k):
    ang = np.radians(h * 360 / 32768) - np.radians(theta)
    c = c / k
    return rgb_from_ycc(y10 / 1023, c * np.cos(ang), c * np.sin(ang))


def apply(basis, rgb, coeffs, theta, k, active=0x0FFF, design=None):
    """rgb: [n,3] sRGB-encoded 0..1; coeffs: [12,3] raw H/S/L coefficients."""
    h, s, y, c = to_hsy(rgb, theta, k)
    D = basis.design(h, s, y, active) if design is None else design
    d = np.einsum('nrao,ra->no', D, np.asarray(coeffs, dtype=np.float32))
    # S is clipped to the native domain for the lookup only; keep true chroma for the output.
    # The native caller (CYC16Bit::YCC16) clamps S + dS at 0 (bic w9, w9, w9, asr #31 after the
    # two ColorCorrect calls), so an over-driven negative S gives grey, never the opposite hue.
    scale = np.where(s > 0, np.maximum(s + d[:, 1], 0) / np.maximum(s, 1e-6), 1.0)
    return np.clip(from_hsy(h + d[:, 0], c * scale, y + d[:, 2], theta, k), 0, 1)
