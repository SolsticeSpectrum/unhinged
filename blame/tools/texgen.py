"""Procedural tileable concrete albedo (greyscale, tinted by the material factor)."""
import numpy as np
from PIL import Image
import io


def _noise(n, rng, p, aniso=1.0):
    f = np.fft.fftfreq(n)
    fx, fy = f[None, :], f[:, None]
    w = 1.0 / (1e-4 + fx ** 2 + (fy * aniso) ** 2) ** (p / 2)
    w[0, 0] = 0
    img = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * w))
    return (img - img.mean()) / (img.std() + 1e-9)


def concrete(n=512, seed=1):
    rng = np.random.default_rng(seed)
    t = 0.90 + 0.035 * _noise(n, rng, 1.8) + 0.025 * _noise(n, rng, 0.9)
    t += 0.03 * _noise(n, rng, 1.3, aniso=7.0)               # vertical rain streaks
    pits = rng.random((n, n)) > 0.9985
    t[pits] -= 0.10
    pit_soft = np.real(np.fft.ifft2(np.fft.fft2(pits.astype(float)) * np.exp(-((np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None, :] ** 2) * 900))))
    t -= pit_soft * 4
    for k in range(0, n, n // 2):                             # 4 m panel seams (tile = 8 m)
        t[k:k + 2, :] -= 0.14
        t[:, k:k + 2] -= 0.14
    for k in range(n // 8, n, n // 8):                        # formwork lines
        t[k, :] -= 0.025
    t = np.clip(t, 0.5, 1.0)
    return (t * 255).astype(np.uint8)


def png_bytes(seed=1):
    buf = io.BytesIO()
    Image.fromarray(concrete(seed=seed), "L").convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()
