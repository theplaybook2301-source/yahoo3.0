"""Sinh toan bo texture PBR cho TokyoTrip bang code (khong tai asset ngoai).

Moi texture duoc tao tu nhieu lop nhieu (noise) tuan hoan nen lat khit (tileable):
  - Mat duong nhua: hat da, nhua dinh, vet nut, mieng va, vet dau          (T_Asphalt_*, T_RoadWear)
  - Gach lat via he Tokyo (gach bloc be tong xam, mach vua)                (T_Paver_*)
  - Gach dan duong cho nguoi khiem thi mau vang (cham va vach)             (T_Tactile_*)
  - Be tong (bo via, cau, cot, mai)                                       (T_Concrete_*)
  - Mat tien: gach men nho, tam op, vua phun; vet ban chay doc            (T_WallTile_*, T_WallPanel_*, T_Plaster_*, T_Grime)
  - Co, vo cay, atlas la (keyaki / ginkgo / phong)                         (T_Grass_*, T_Bark_*, T_Leaves_*)
  - Nap cong gang                                                          (T_Manhole_*)
  - Nhieu tong hop chong lap texture                                       (T_Noise)
  - Atlas bien hieu chu Nhat (ten cua hang chung chung, khong thuong hieu) (T_Signs_C, T_Signs_E)
  - Atlas noi dung man hinh LED (quang cao hu cau, khong nguoi that)       (T_Screens)

Quy uoc kenh:
  *_C  mau (sRGB)          *_N  normal map kieu DirectX (Unreal)
  *_M  R = AO, G = do nham (roughness), B = do cao     (tuyen tinh, khong sRGB)
Atlas bien hieu/man hinh duoc mo ta trong MapData/Textures/atlas.json (build_tiles.py va C++ doc file nay).

Bo nao da thay bang texture quet that (Tools/fetch_scans.py, ghi trong MapData/Textures/sources.json) se duoc
bo qua de khong ghi de; --procedural sinh lai tat ca bang code va xoa cac bo do khoi sources.json.

Chay:  python make_textures.py            (can numpy, Pillow; font tieng Nhat de ve chu: IPAGothic/Noto CJK)
       python make_textures.py --font /duong/dan/font.ttf --only asphalt,signs
       python make_textures.py --procedural  (bo ban quet, quay ve toan bo texture sinh bang code)
"""
import argparse
import json
import math
import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFile, ImageFilter, ImageFont

ImageFile.MAXBLOCK = 1 << 26   # JPEG optimize=True can bo dem lon voi anh nhieu chi tiet
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Textures")

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "C:/Windows/Fonts/meiryob.ttc",
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/YuGothB.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
]


# ------------------------------------------------------------------------------------------
# Nhieu tuan hoan
# ------------------------------------------------------------------------------------------

class Gen:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def fbm(self, n, lo=2.0, hi=None, beta=2.0, aspect=(1.0, 1.0)):
        """Nhieu fractal tuan hoan bang tong hop pho: bien do ~ f^(-beta/2), giu tan so trong [lo, hi]
        (don vi: so chu ky tren canh texture). aspect keo gian theo truc (x, y) de tao vet doc/ngang."""
        hi = hi or n / 2.0
        w = self.rng.standard_normal((n, n))
        F = np.fft.fft2(w)
        fy = np.fft.fftfreq(n)[:, None] * n * aspect[1]
        fx = np.fft.fftfreq(n)[None, :] * n * aspect[0]
        f = np.sqrt(fx * fx + fy * fy)
        f[0, 0] = 1.0
        amp = f ** (-beta / 2.0)
        amp *= np.clip((f - lo * 0.5) / (lo * 0.5), 0.0, 1.0) * np.clip((hi * 1.5 - f) / (hi * 0.5), 0.0, 1.0)
        amp[0, 0] = 0.0
        r = np.real(np.fft.ifft2(F * amp))
        r -= r.mean()
        s = r.std() or 1.0
        return r / s  # trung binh 0, do lech 1

    def voronoi(self, n, cells, jitter=0.9):
        """Voronoi tuan hoan tren luoi cells x cells. Tra ve F1, F2 (theo don vi o) va id o."""
        pts = (self.rng.random((cells, cells, 2)) - 0.5) * jitter + 0.5
        ids = self.rng.permutation(cells * cells).reshape(cells, cells)
        c = (np.arange(n) + 0.5) / n * cells
        X, Y = np.meshgrid(c, c)
        ix, iy = np.floor(X).astype(int), np.floor(Y).astype(int)
        f1 = np.full((n, n), 1e9)
        f2 = np.full((n, n), 1e9)
        best = np.zeros((n, n), dtype=np.int64)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx, cy = ix + dx, iy + dy
                wx, wy = cx % cells, cy % cells
                px = cx + pts[wy, wx, 0]
                py = cy + pts[wy, wx, 1]
                d = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
                closer = d < f1
                f2 = np.where(closer, f1, np.minimum(f2, d))
                best = np.where(closer, ids[wy, wx], best)
                f1 = np.where(closer, d, f1)
        return f1, f2, best

    def cell_rand(self, ids, count):
        table = self.rng.random(count)
        return table[ids % count]


def norm01(a):
    lo, hi = np.percentile(a, 0.5), np.percentile(a, 99.5)
    return np.clip((a - lo) / max(hi - lo, 1e-6), 0.0, 1.0)


def blur(a, radius):
    """Lam mo tuan hoan (Gauss) bang FFT."""
    n = a.shape[0]
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(a.shape[1])[None, :]
    g = np.exp(-2.0 * (math.pi * radius) ** 2 * (fx * fx + fy * fy))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def normal_from_height(h, strength):
    """Normal map kieu DirectX tu do cao (0..1). strength = do doc tuong doi."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dx * strength
    ny = -dy * strength       # DirectX (Unreal): truc G = chieu xuong cua hang anh, nen G = -dh/d(hang)
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / ln, ny / ln, nz / ln], axis=-1) * 0.5 + 0.5


def ao_from_height(h, radius, strength):
    occ = blur(h, radius) - h
    return np.clip(1.0 - np.maximum(occ, 0.0) * strength, 0.0, 1.0)


def save_rgb(path, arr, quality=92):
    img = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGB")
    img.save(path, quality=quality, subsampling=0, optimize=True)


def save_l(path, arr, quality=92):
    img = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "L")
    img.save(path, quality=quality, optimize=True)


def shrink(arr, size):
    """Thu nho anh (0..1, HxWxC) ve size x size (giu dung trung binh, tranh rang cua)."""
    if size is None or arr.shape[0] <= size:
        return arr
    k = arr.shape[0] // size
    h, w = arr.shape[0] // k * k, arr.shape[1] // k * k
    a = arr[:h, :w]
    return a.reshape(h // k, k, w // k, k, -1).mean(axis=(1, 3))


def save_set(name, color, normal, ao, rough, height, detail_size=None):
    """detail_size: do phan giai cua normal va M (nho hon mau de giam dung luong)."""
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_C.jpg"), color)
    nrm = shrink(normal * 2.0 - 1.0, detail_size)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_N.jpg"), nrm, quality=94)
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_M.jpg"), shrink(np.stack([ao, rough, height], axis=-1), detail_size), quality=94)


def srgb(c):
    """Mau tuyen tinh -> sRGB (de luu texture mau)."""
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


# ------------------------------------------------------------------------------------------
# Mat duong nhua (4 m moi canh, 2048 px ~ 2 mm/px)
# ------------------------------------------------------------------------------------------

def make_asphalt(g):
    n = 2048
    height = np.zeros((n, n))
    stone_tone = np.zeros((n, n))
    stone_mask = np.zeros((n, n))
    # 3 co da: 2,2 cm / 1,2 cm / 0,6 cm
    for cells, radius, weight in ((180, 0.62, 1.0), (330, 0.55, 0.7), (640, 0.5, 0.45)):
        f1, _, ids = g.voronoi(n, cells, 0.95)
        r = radius * (0.65 + 0.5 * g.cell_rand(ids, cells * cells))
        inside = np.clip(1.0 - f1 / r, 0.0, 1.0)
        dome = np.sqrt(np.clip(1.0 - (f1 / r) ** 2, 0.0, 1.0)) * (inside > 0)
        keep = g.cell_rand(ids + 17, cells * cells) < 0.78  # khong phai o nao cung co da
        dome *= keep
        tone = g.cell_rand(ids + 31, cells * cells)
        newer = dome * weight > height
        stone_tone = np.where(newer, tone, stone_tone)
        stone_mask = np.maximum(stone_mask, (dome > 0.02) * keep)
        height = np.maximum(height, dome * weight)
    fine = g.fbm(n, lo=200, hi=1024, beta=1.0)
    mid = g.fbm(n, lo=8, hi=64, beta=2.2)
    binder = 0.18 + 0.06 * fine + 0.05 * mid
    h = np.where(stone_mask > 0, 0.35 + 0.65 * height, binder)
    h = norm01(h + 0.02 * fine)

    # mau: da xam/nau nhat (bao mon nen sang hon), nhua dinh gan den
    t = stone_tone
    # da bi phu mot lop nhua mong: chi dinh da (bi lop xe mai) moi lo mau xam sang
    stone_col = np.stack([0.07 + 0.10 * t, 0.068 + 0.095 * t, 0.065 + 0.09 * t], axis=-1)
    warm = (g.cell_rand((t * 9973).astype(np.int64), 997) < 0.25)[..., None]
    stone_col = np.where(warm, stone_col * np.array([1.12, 1.0, 0.86]), stone_col)
    stone_col *= (0.55 + 0.9 * np.clip(height, 0, 1) ** 2)[..., None]   # dinh da bi mai sang
    binder_col = np.stack([0.030, 0.031, 0.034], axis=-1) * (1.0 + 0.25 * fine)[..., None]
    col = np.where((stone_mask > 0)[..., None], stone_col, binder_col)
    col *= (1.0 + 0.10 * mid)[..., None]
    col = np.clip(col, 0.0, 1.0)

    rough = np.where(stone_mask > 0, 0.62 - 0.18 * np.clip(height, 0, 1), 0.88) + 0.04 * fine
    ao = ao_from_height(h, 3.0, 2.5) * ao_from_height(h, 12.0, 1.2)
    save_set("Asphalt", srgb(col), normal_from_height(h, 9.0), ao, np.clip(rough, 0.3, 1.0), h, detail_size=1024)


def make_road_wear(g):
    """16 m moi canh. R = vet nut, G = mieng va (nhua moi hon), B = vet dau/vet ban."""
    n = 2048
    warp_x = g.fbm(n, lo=3, hi=40, beta=2.0) * 0.08
    warp_y = g.fbm(n, lo=3, hi=40, beta=2.0) * 0.08
    cells = 7
    f1, f2, ids = g.voronoi(n, cells, 0.9)
    # meo toa do de duong nut ngoan ngoeo: lay lai mau qua dich chuyen
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    sx = (xx + warp_x * n) % n
    sy = (yy + warp_y * n) % n
    e = (f2 - f1)
    e = e[sy.astype(int), sx.astype(int)]
    ids_w = ids[sy.astype(int), sx.astype(int)]
    keep = g.cell_rand(ids_w, cells * cells) < 0.45
    crack = np.clip(1.0 - e / 0.035, 0.0, 1.0) ** 2 * keep
    fine = g.fbm(n, lo=60, hi=400, beta=1.3)
    crack *= np.clip(0.6 + 0.6 * fine, 0, 1)
    # vet nut nho phan nhanh
    f1b, f2b, idb = g.voronoi(n, 23, 0.9)
    eb = (f2b - f1b)[sy.astype(int), sx.astype(int)]
    keep_b = g.cell_rand(idb[sy.astype(int), sx.astype(int)], 23 * 23) < 0.18
    crack = np.maximum(crack, np.clip(1.0 - eb / 0.05, 0, 1) ** 3 * keep_b * 0.7)

    # mieng va hinh chu nhat (duong ong, cap ngam): mep hoi loang
    patch = np.zeros((n, n))
    rng = g.rng
    for _ in range(5):
        w, hgt = rng.uniform(0.06, 0.25) * n, rng.uniform(0.04, 0.5) * n
        if rng.random() < 0.5:
            w, hgt = hgt, w
        x0, y0 = rng.uniform(0, n), rng.uniform(0, n)
        dx = np.abs(((xx - x0 + n / 2) % n) - n / 2)
        dy = np.abs(((yy - y0 + n / 2) % n) - n / 2)
        patch = np.maximum(patch, ((dx < w / 2) & (dy < hgt / 2)).astype(np.float64))
    patch = np.clip(blur(patch, 1.2), 0, 1)
    patch *= np.clip(0.85 + 0.3 * g.fbm(n, lo=20, hi=200, beta=1.5), 0, 1)

    stain = np.clip(g.fbm(n, lo=2, hi=30, beta=2.4) * 0.6 - 0.35, 0, 1)
    spots = np.clip(g.fbm(n, lo=30, hi=200, beta=1.8) - 1.6, 0, 1)
    stain = np.clip(stain + spots, 0, 1)
    save_rgb(os.path.join(OUT_DIR, "T_RoadWear.jpg"), np.stack([crack, patch, stain], axis=-1), quality=94)


# ------------------------------------------------------------------------------------------
# Gach lat via he (3 m moi canh): vien 20 x 10 cm xep so le, mach vua, vat canh
# ------------------------------------------------------------------------------------------

def make_paver(g):
    n = 2048
    size = 3.0
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    X, Y = (xx + 0.5) / n * size, (yy + 0.5) / n * size
    bh, bw = 0.10, 0.20
    row = np.floor(Y / bh)
    off = (row % 2) * bw * 0.5
    col = np.floor((X + off) / bw)
    fx = (X + off) / bw - col
    fy = Y / bh - row
    ex = np.minimum(fx, 1 - fx) * bw
    ey = np.minimum(fy, 1 - fy) * bh
    edge = np.minimum(ex, ey)                      # m den mep vien
    grout = 0.0025
    bevel = 0.006
    top = np.clip((edge - grout) / bevel, 0.0, 1.0)
    top = np.sin(top * math.pi / 2)
    brick_id = (row.astype(np.int64) * 977 + (col.astype(np.int64) % int(size / bw * 2 + 2)) * 131) % 100003
    r1 = g.cell_rand(brick_id, 100003)
    r2 = g.cell_rand(brick_id + 7, 100003)
    fine = g.fbm(n, lo=150, hi=1024, beta=0.8)
    mid = g.fbm(n, lo=10, hi=80, beta=2.0)
    pits = np.clip(g.fbm(n, lo=300, hi=1024, beta=0.5) - 2.0, 0, 1)
    h = top * (0.85 + 0.05 * r1) + 0.03 * fine * top - 0.25 * pits * top
    h = norm01(h)
    base = 0.30 + 0.08 * r1 + 0.03 * mid
    tint = np.stack([1.0 + 0.04 * (r2 - 0.5), np.ones_like(r2), 1.0 - 0.05 * (r2 - 0.5)], axis=-1)
    dark_brick = (g.cell_rand(brick_id + 3, 100003) < 0.08)[..., None]
    col = base[..., None] * tint * (1.0 + 0.12 * fine)[..., None]
    col = np.where(dark_brick, col * 0.72, col)
    grime = np.clip(1.0 - top, 0, 1)[..., None]
    col = col * (1.0 - 0.55 * grime) + np.array([0.05, 0.045, 0.04]) * grime * 0.55
    col *= (1.0 - 0.5 * pits)[..., None]
    rough = 0.78 + 0.08 * (1 - top) + 0.05 * fine
    ao = ao_from_height(h, 4.0, 3.0)
    save_set("Paver", srgb(col), normal_from_height(h, 6.0), ao, np.clip(rough, 0.4, 1.0), h, detail_size=1024)


def make_tactile(g):
    """1024 x 512: trai = gach cham (canh bao), phai = gach vach (chi huong). Moi o 30 cm."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    X, Y = (xx + 0.5) / n, (yy + 0.5) / n
    # cham: luoi 5 x 5
    cx = (np.floor(X * 5) + 0.5) / 5
    cy = (np.floor(Y * 5) + 0.5) / 5
    d = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / 0.075
    dots = np.sqrt(np.clip(1 - d * d, 0, 1))
    # vach: 4 vach doc
    lx = np.abs(((X * 4) % 1.0) - 0.5) / 0.22
    lines = np.sqrt(np.clip(1 - lx * lx, 0, 1)) * (np.abs(Y - 0.5) < 0.47)
    edge = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y))
    groove = np.clip(edge / 0.01, 0, 1)
    fine = g.fbm(n, lo=60, hi=256, beta=0.8)
    out_c, out_h = [], []
    for bump in (dots, lines):
        h = norm01(bump * 0.8 + 0.2 * groove + 0.02 * fine)
        h = h * groove
        col = np.stack([0.78, 0.56, 0.06], axis=-1) * (0.92 + 0.1 * fine)[..., None]
        col = col * (0.55 + 0.45 * groove)[..., None] * (0.85 + 0.2 * bump)[..., None]
        out_c.append(col)
        out_h.append(h)
    col = np.concatenate(out_c, axis=1)
    h = np.concatenate(out_h, axis=1)
    rough = 0.55 + 0.25 * (1 - h)
    ao = ao_from_height(h, 3.0, 2.0)
    save_set("Tactile", srgb(col), normal_from_height(h, 5.0), ao, rough, h)


# ------------------------------------------------------------------------------------------
# Be tong (2 m)
# ------------------------------------------------------------------------------------------

def make_concrete(g):
    n = 1024
    large = g.fbm(n, lo=2, hi=20, beta=2.4)
    mid = g.fbm(n, lo=16, hi=120, beta=1.8)
    fine = g.fbm(n, lo=120, hi=512, beta=0.9)
    pores = np.clip(g.fbm(n, lo=200, hi=512, beta=0.3) - 2.2, 0, 1)
    h = norm01(0.4 * mid + 0.3 * fine - 2.0 * pores)
    base = 0.40 + 0.035 * large + 0.02 * mid
    col = np.stack([base * 1.01, base, base * 0.97], axis=-1) * (1 + 0.08 * fine)[..., None]
    col *= (1 - 0.6 * pores)[..., None]
    stains = np.clip(g.fbm(n, lo=2, hi=12, beta=2.6, aspect=(1.0, 0.25)) * 0.5 - 0.2, 0, 1)
    col *= (1 - 0.25 * stains)[..., None]
    rough = 0.82 + 0.06 * fine + 0.08 * pores
    ao = ao_from_height(h, 3.0, 1.5)
    save_set("Concrete", srgb(col), normal_from_height(h, 2.5), ao, np.clip(rough, 0, 1), h)


# ------------------------------------------------------------------------------------------
# Mat tien
# ------------------------------------------------------------------------------------------

def make_wall_tile(g):
    """Gach men nho 95 x 45 mm (rat pho bien o nha Nhat). Chu ky 0,9 m. C la do sang tuong doi (0,5 = 1,0)."""
    n = 1024
    size = 0.9
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    X, Y = (xx + 0.5) / n * size, (yy + 0.5) / n * size
    tw, th = 0.1, 0.05
    row = np.floor(Y / th)
    off = (row % 2) * tw * 0.5
    col = np.floor((X + off) / tw)
    fx, fy = (X + off) / tw - col, Y / th - row
    edge = np.minimum(np.minimum(fx, 1 - fx) * tw, np.minimum(fy, 1 - fy) * th)
    top = np.sin(np.clip((edge - 0.0025) / 0.003, 0, 1) * math.pi / 2)
    tid = (row.astype(np.int64) * 7919 + (col.astype(np.int64) % 10) * 104729) % 100003
    r1 = g.cell_rand(tid, 100003)
    r2 = g.cell_rand(tid + 5, 100003)
    fine = g.fbm(n, lo=100, hi=512, beta=0.8)
    h = norm01(top * (0.9 + 0.08 * r2) + 0.015 * fine)
    bright = (0.5 + 0.12 * (r1 - 0.5) + 0.02 * fine) * (0.55 + 0.45 * top)
    rough = np.where(top > 0.5, 0.28 + 0.2 * r2, 0.9)
    ao = ao_from_height(h, 2.0, 2.0)
    save_set("WallTile", np.stack([bright] * 3, axis=-1), normal_from_height(h, 4.0), ao, rough, h)


def make_wall_panel(g):
    """Tam op 1,8 x 0,9 m (kim loai son / be tong duc san), chu ky 3,6 m."""
    n = 1024
    size = 3.6
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    X, Y = (xx + 0.5) / n * size, (yy + 0.5) / n * size
    pw, ph = 1.8, 0.9
    fx, fy = X / pw - np.floor(X / pw), Y / ph - np.floor(Y / ph)
    edge = np.minimum(np.minimum(fx, 1 - fx) * pw, np.minimum(fy, 1 - fy) * ph)
    seam = np.clip((edge - 0.004) / 0.004, 0, 1)
    pid = (np.floor(X / pw).astype(np.int64) * 31 + np.floor(Y / ph).astype(np.int64) * 7) % 997
    r1 = g.cell_rand(pid, 997)
    # dinh vit o goc
    bx = np.minimum(fx * pw, (1 - fx) * pw) - 0.04
    by = np.minimum(fy * ph, (1 - fy) * ph) - 0.04
    bolt = np.sqrt(np.clip(1 - (bx * bx + by * by) / 0.006 ** 2, 0, 1))
    brushed = g.fbm(n, lo=40, hi=512, beta=1.0, aspect=(0.08, 1.0))
    h = norm01(seam * 0.9 + 0.08 * bolt + 0.01 * brushed)
    bright = (0.5 + 0.06 * (r1 - 0.5) + 0.015 * brushed) * (0.5 + 0.5 * seam)
    rough = 0.42 + 0.1 * r1 + 0.05 * brushed + 0.4 * (1 - seam)
    ao = ao_from_height(h, 2.0, 2.0)
    save_set("WallPanel", np.stack([bright] * 3, axis=-1), normal_from_height(h, 3.0), ao, np.clip(rough, 0, 1), h)


def make_plaster(g):
    """Vua phun san (fukitsuke) cua chung cu / nha pho. Chu ky 1 m."""
    n = 1024
    f1, _, ids = g.voronoi(n, 90, 1.0)
    blobs = np.sqrt(np.clip(1 - (f1 / (0.45 + 0.3 * g.cell_rand(ids, 8100))) ** 2, 0, 1))
    fine = g.fbm(n, lo=80, hi=512, beta=0.9)
    mid = g.fbm(n, lo=6, hi=60, beta=2.0)
    h = norm01(0.6 * blobs + 0.3 * fine + 0.1 * mid)
    bright = 0.5 + 0.05 * mid + 0.03 * fine
    rough = 0.86 + 0.06 * fine
    ao = ao_from_height(h, 2.5, 1.8)
    save_set("Plaster", np.stack([bright] * 3, axis=-1), normal_from_height(h, 3.5), ao, np.clip(rough, 0, 1), h)


def make_grime(g):
    """8 m moi canh. R = vet chay doc (nuoc mua), G = mang ban, B = bui min."""
    n = 1024
    streak = g.fbm(n, lo=4, hi=200, beta=1.6, aspect=(1.0, 0.04))
    streak = np.clip(streak * 0.5 + 0.1, 0, 1) ** 1.5
    fade = np.clip(g.fbm(n, lo=1, hi=6, beta=2.0) * 0.5 + 0.5, 0, 1)
    streak *= fade
    blotch = np.clip(g.fbm(n, lo=2, hi=24, beta=2.2) * 0.45 + 0.35, 0, 1)
    dust = np.clip(g.fbm(n, lo=60, hi=512, beta=0.9) * 0.25 + 0.5, 0, 1)
    save_rgb(os.path.join(OUT_DIR, "T_Grime.jpg"), np.stack([streak, blotch, dust], axis=-1), quality=93)


def make_noise(g):
    n = 1024
    a = norm01(g.fbm(n, lo=1, hi=8, beta=2.2))
    b = norm01(g.fbm(n, lo=6, hi=64, beta=1.8))
    _, _, ids = g.voronoi(n, 24, 1.0)
    c = g.cell_rand(ids, 576)
    save_rgb(os.path.join(OUT_DIR, "T_Noise.jpg"), np.stack([a, b, c], axis=-1), quality=94)


# ------------------------------------------------------------------------------------------
# Thien nhien
# ------------------------------------------------------------------------------------------

def make_grass(g):
    """Co cat ngan nhin tu tren (2 m). Ve hang chuc nghin la co bang net ve."""
    n = 1024
    ss = 2
    N = n * ss
    img = Image.new("RGB", (N, N), (0, 0, 0))
    hgt = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(img)
    dh = ImageDraw.Draw(hgt)
    rng = g.rng
    for _ in range(60000):
        x, y = rng.uniform(0, N), rng.uniform(0, N)
        ang = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(10, 34) * ss
        x2, y2 = x + math.cos(ang) * L, y + math.sin(ang) * L
        t = rng.random()
        c = (int(40 + 60 * t), int(80 + 70 * t), int(20 + 30 * t))
        if rng.random() < 0.12:
            c = (int(110 + 40 * t), int(105 + 40 * t), int(50 + 20 * t))   # la kho
        hv = int(80 + 175 * rng.random())
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                if -40 < x + ox < N + 40 and -40 < y + oy < N + 40:
                    d.line([(x + ox, y + oy), (x2 + ox, y2 + oy)], fill=c, width=2 * ss)
                    dh.line([(x + ox, y + oy), (x2 + ox, y2 + oy)], fill=hv, width=2 * ss)
    img = img.resize((n, n), Image.LANCZOS)
    hgt = hgt.resize((n, n), Image.LANCZOS)
    c = np.asarray(img).astype(np.float64) / 255.0
    h = np.asarray(hgt).astype(np.float64) / 255.0
    soil = np.stack([0.10, 0.08, 0.05], axis=-1) * np.ones((n, n, 1))
    cov = np.clip(h * 3.0, 0, 1)[..., None]
    lin = np.power(c, 2.2)
    col = lin * cov + soil ** 2.2 * (1 - cov) * 0.5
    patch = (0.85 + 0.25 * norm01(g.fbm(n, lo=2, hi=10, beta=2.0)))[..., None]
    col *= patch
    rough = 0.9 - 0.1 * h
    ao = ao_from_height(h, 3.0, 2.5)
    save_set("Grass", srgb(col), normal_from_height(h, 3.0), ao, rough, h)


def make_bark(g):
    """Vo cay (keyaki xam bong vay + ranh doc). 1 x 1 m quanh than."""
    n = 1024
    ridges = g.fbm(n, lo=3, hi=80, beta=1.7, aspect=(1.0, 0.12))
    f1, f2, ids = g.voronoi(n, 14, 1.0)
    plates = np.clip((f2 - f1) / 0.25, 0, 1)
    fine = g.fbm(n, lo=80, hi=512, beta=1.0)
    h = norm01(0.6 * ridges + 0.3 * plates + 0.1 * fine)
    tone = g.cell_rand(ids, 196)
    base = np.stack([0.24 + 0.06 * tone, 0.21 + 0.05 * tone, 0.18 + 0.04 * tone], axis=-1)
    fissure = np.clip((0.45 - h) / 0.25, 0, 1)
    col = base * (0.35 + 0.9 * h)[..., None] * (1 - 0.6 * fissure)[..., None]
    moss = np.clip(g.fbm(n, lo=2, hi=16, beta=2.0) - 0.8, 0, 1)[..., None] * (1 - h)[..., None]
    col = col * (1 - moss) + np.array([0.12, 0.16, 0.06]) * moss
    rough = 0.85 + 0.1 * (1 - h)
    ao = ao_from_height(h, 4.0, 2.5)
    save_set("Bark", srgb(col), normal_from_height(h, 6.0), ao, np.clip(rough, 0, 1), h)


def leaf_outline(kind, L, rng):
    """Duong vien la (toa do: goc o (0,0), dau la o (0, -L)). kind: 0 keyaki, 1 ginkgo, 2 phong."""
    pts = []
    if kind == 0:
        for i in range(41):
            t = i / 40.0
            w = math.sin(t * math.pi) ** 0.8 * (1 - 0.35 * t) * 0.32 * L
            serr = 1.0 + 0.08 * (1 if i % 2 else -1) * (0.3 < t < 0.95)
            pts.append((w * serr, -t * L))
        right = pts
        left = [(-x, y) for (x, y) in reversed(right)]
        return right + left
    if kind == 1:
        out = [(0.0, 0.0)]
        for i in range(31):
            a = math.radians(-60 + 120 * i / 30)
            r = L * (0.95 + 0.06 * math.sin(i * 1.3)) * (0.85 if 13 <= i <= 17 else 1.0)
            out.append((math.sin(a) * r, -math.cos(a) * r * 0.85 - 0.15 * L))
        return out
    out = []
    lobes = 5
    for i in range(101):
        a = math.radians(-150 + 300 * i / 100)
        phase = (i / 100.0) * lobes
        lobe = abs(math.sin(phase * math.pi)) ** 0.6
        r = L * (0.35 + 0.65 * lobe)
        out.append((math.sin(a) * r, -math.cos(a) * r * 0.9 - 0.25 * L))
    return out


def make_leaves(g):
    """Atlas 4 x 4 o, moi o mot canh nho co nhieu la tren nen trong suot.
    0-5: keyaki (zelkova), 6-10: ginkgo, 11-15: phong. Mau xanh trung tinh, shader to mau theo mua.
    Kenh M: R = so ngau nhien tung la, G = do day (cho tan xa), B = AO."""
    cell = 512
    ss = 2
    N = cell * 4 * ss
    col = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    hgt = Image.new("L", (N, N), 0)
    rnd = Image.new("L", (N, N), 0)
    thick = Image.new("L", (N, N), 0)
    dc, dh, dr, dt = ImageDraw.Draw(col), ImageDraw.Draw(hgt), ImageDraw.Draw(rnd), ImageDraw.Draw(thick)
    rng = g.rng
    for ci in range(16):
        kind = 0 if ci < 6 else (1 if ci < 11 else 2)
        ox, oy = (ci % 4) * cell * ss, (ci // 4) * cell * ss
        S = cell * ss
        # canh: tu day o len giua
        bx, by = ox + S * 0.5, oy + S * 0.97
        tip = (ox + S * (0.5 + rng.uniform(-0.12, 0.12)), oy + S * 0.08)
        dc.line([(bx, by), tip], fill=(70, 55, 40, 255), width=int(6 * ss))
        dt.line([(bx, by), tip], fill=255, width=int(6 * ss))
        n_leaves = {0: 11, 1: 9, 2: 6}[kind]
        for k in range(n_leaves):
            t = 0.12 + 0.85 * k / max(1, n_leaves - 1)
            px = bx + (tip[0] - bx) * t
            py = by + (tip[1] - by) * t
            side = 1 if k % 2 else -1
            ang = math.radians(side * rng.uniform(35, 75) + rng.uniform(-10, 10))
            L = S * {0: 0.30, 1: 0.26, 2: 0.36}[kind] * rng.uniform(0.75, 1.1) * (1.15 - 0.3 * t)
            if kind == 1:
                L *= 0.9
            pet = L * (0.18 if kind != 1 else 0.45)
            sx = px + math.sin(ang) * pet
            sy = py - math.cos(ang) * pet
            dc.line([(px, py), (sx, sy)], fill=(80, 90, 40, 255), width=int(3 * ss))
            outline = leaf_outline(kind, L, rng)
            ca, sa = math.cos(ang), math.sin(ang)
            poly = [(sx + x * ca - y * sa, sy + x * sa + y * ca) for (x, y) in outline]
            v = rng.uniform(0.75, 1.05)
            base = (int(70 * v), int(118 * v), int(38 * v), 255)
            dc.polygon(poly, fill=base)
            dh.polygon(poly, fill=180)
            r_leaf = int(rng.uniform(10, 245))
            dr.polygon(poly, fill=r_leaf)
            dt.polygon(poly, fill=90)
            # gan la
            tipx = sx + (0 * ca - (-L) * sa)
            tipy = sy + (0 * sa + (-L) * ca)
            if kind == 1:
                for j in range(-6, 7):
                    a2 = ang + math.radians(j * 9)
                    ex = sx + math.sin(a2) * L * 0.95
                    ey = sy - math.cos(a2) * L * 0.9
                    dc.line([(sx, sy), (ex, ey)], fill=(int(60 * v), int(100 * v), int(32 * v), 255), width=ss)
            else:
                dc.line([(sx, sy), (tipx, tipy)], fill=(int(95 * v), int(140 * v), int(60 * v), 255), width=int(2 * ss))
                dh.line([(sx, sy), (tipx, tipy)], fill=255, width=int(3 * ss))
                dt.line([(sx, sy), (tipx, tipy)], fill=220, width=int(2 * ss))
                for j in range(1, 7):
                    q = j / 7.0
                    mx, my = sx + (tipx - sx) * q, sy + (tipy - sy) * q
                    for s2 in (-1, 1):
                        a2 = ang + s2 * math.radians(50)
                        ex = mx + math.sin(a2) * L * 0.22 * (1 - q * 0.5)
                        ey = my - math.cos(a2) * L * 0.22 * (1 - q * 0.5)
                        dc.line([(mx, my), (ex, ey)], fill=(int(62 * v), int(104 * v), int(34 * v), 255), width=ss)
                        dh.line([(mx, my), (ex, ey)], fill=215, width=ss)
    size = cell * 4
    col = col.resize((size, size), Image.LANCZOS)
    hgt = hgt.resize((size, size), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.0))
    rnd = rnd.resize((size, size), Image.NEAREST)
    thick = thick.resize((size, size), Image.LANCZOS)
    a = np.asarray(col).astype(np.float64) / 255.0
    rgb, alpha = a[..., :3], a[..., 3]
    # lan mau ra vung trong suot (tranh vien den khi mip)
    rgb_f = rgb * alpha[..., None]
    for r in (2, 6, 16):
        bl = np.stack([blur(rgb_f[..., i], r) for i in range(3)], axis=-1)
        bw = blur(alpha, r)[..., None]
        fill = bl / np.maximum(bw, 1e-4)
        rgb = np.where(alpha[..., None] > 0.02, rgb, np.where(bw > 1e-3, fill, rgb))
    out = np.concatenate([np.clip(rgb, 0, 1), alpha[..., None]], axis=-1)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT_DIR, "T_Leaves_C.png"), optimize=True)
    h = np.asarray(hgt).astype(np.float64) / 255.0
    save_rgb(os.path.join(OUT_DIR, "T_Leaves_N.jpg"), normal_from_height(h, 4.0), quality=94)
    ao = np.clip(0.6 + 0.4 * h, 0, 1)
    m = np.stack([np.asarray(rnd).astype(np.float64) / 255.0, np.asarray(thick).astype(np.float64) / 255.0, ao], axis=-1)
    save_rgb(os.path.join(OUT_DIR, "T_Leaves_M.jpg"), m, quality=95)


# ------------------------------------------------------------------------------------------
# Nap cong (60 cm)
# ------------------------------------------------------------------------------------------

def make_manhole(g):
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    X, Y = (xx + 0.5) / n * 2 - 1, (yy + 0.5) / n * 2 - 1
    r = np.sqrt(X * X + Y * Y)
    a = np.arctan2(Y, X)
    rim = (r > 0.9) & (r < 1.0)
    ring = (np.abs(r - 0.62) < 0.035) | (np.abs(r - 0.3) < 0.03)
    # hoa van: luoi luc giac noi trong vanh ngoai, cac nan toa tam ben trong
    hx = X * 9.0
    hy = Y * 9.0 * 1.1547
    hx2 = hx + (np.floor(hy) % 2) * 0.5
    cell = np.sqrt((hx2 - np.floor(hx2) - 0.5) ** 2 + (hy - np.floor(hy) - 0.5) ** 2)
    hexes = (cell < 0.33) & (r > 0.66) & (r < 0.88)
    rays = (np.abs(np.sin(a * 8)) < 0.18) & (r > 0.34) & (r < 0.58)
    center = r < 0.22
    letters = (np.abs(np.sin(a * 24 + r * 30)) < 0.25) & (r < 0.2)
    h = 0.2 + 0.6 * (rim | ring | hexes | rays | center).astype(np.float64) - 0.2 * letters
    h = np.where(r > 1.0, 0.0, h)
    fine = g.fbm(n, lo=40, hi=256, beta=1.0)
    h = norm01(blur(h, 0.8) + 0.03 * fine)
    worn = np.clip(h - 0.5, 0, 1) * 2
    iron = np.stack([0.06, 0.06, 0.065], axis=-1) * (1 + 0.3 * fine)[..., None]
    shiny = np.stack([0.22, 0.21, 0.2], axis=-1)
    rust = np.stack([0.18, 0.08, 0.03], axis=-1)
    col = iron * (1 - worn[..., None]) + shiny * worn[..., None]
    rusty = np.clip(blur((r > 0.95).astype(np.float64), 6) * 1.5 + 0.2 * np.clip(fine, 0, 1), 0, 1)[..., None] * 0.6
    col = col * (1 - rusty) + rust * rusty
    col = np.where((r > 1.0)[..., None], np.array([0.05, 0.05, 0.05]), col)
    rough = np.clip(0.75 - 0.4 * worn + 0.1 * fine, 0.2, 1.0)
    ao = ao_from_height(h, 3.0, 2.0)
    save_set("Manhole", srgb(col), normal_from_height(h, 6.0), ao, rough, h)


# ------------------------------------------------------------------------------------------
# Bien hieu va man hinh (chu Nhat hu cau, khong thuong hieu that)
# ------------------------------------------------------------------------------------------

SHOP_WORDS = [
    "ラーメン", "カラオケ", "居酒屋", "焼肉", "寿司", "ドラッグ", "歯科", "カフェ", "書店", "ゲーム", "古着",
    "不動産", "中華料理", "牛丼", "美容室", "整体", "英会話", "漫画喫茶", "バー", "ホテル", "駐車場", "眼鏡",
    "靴", "花屋", "酒", "天ぷら", "うどん", "そば", "餃子", "焼き鳥", "たこ焼き", "パン", "ケーキ", "薬局",
    "ネイル", "ボウリング", "映画館", "古本", "楽器", "時計", "質屋", "洋食", "定食", "食堂", "喫茶",
    "クリニック", "内科", "眼科", "学習塾", "ジム", "サウナ", "銭湯", "雑貨", "文具", "電気", "携帯",
]
SUB_WORDS = ["営業中", "2F", "3F", "B1F", "4F", "5F", "24時間", "OPEN", "ランチ", "飲み放題", "予約受付",
             "新装開店", "駅前店", "本店", "11:00-23:00", "年中無休", "禁煙", "テイクアウト"]
AD_WORDS = ["新登場", "期間限定", "今だけ", "ライブ配信中", "セール開催中", "新作", "まもなく公開", "夜景を見に行こう",
            "冬の新色", "東京の夜", "はじめよう", "おいしい季節", "ニュース", "天気 晴れ", "ありがとう", "あたらしい毎日"]
AD_LATIN = ["NEW", "SALE", "LIVE", "50% OFF", "COMING SOON", "WINTER", "MUSIC", "NIGHT", "SPECIAL", "GAME"]
AD_BRANDS = ["MIKAN", "HOSHI", "KUMO DRINK", "TOKIWA", "AOZORA", "NAMI", "KIRAMEKI", "YUZU"]  # ten hu cau

SIGN_STYLES = [
    # (nen, chu, vien, kieu phat sang): lightbox = ca mat sang, neon = chi chu sang
    ((245, 245, 240), (200, 20, 25), (200, 20, 25), "lightbox"),
    ((210, 25, 30), (255, 255, 255), (255, 230, 120), "lightbox"),
    ((250, 210, 30), (20, 20, 20), (20, 20, 20), "lightbox"),
    ((20, 60, 150), (255, 255, 255), (255, 255, 255), "lightbox"),
    ((15, 120, 60), (255, 255, 255), (255, 255, 255), "lightbox"),
    ((250, 250, 250), (20, 50, 140), (20, 50, 140), "lightbox"),
    ((255, 120, 20), (255, 255, 255), (255, 255, 255), "lightbox"),
    ((18, 18, 22), (255, 70, 160), (255, 70, 160), "neon"),
    ((15, 15, 20), (60, 220, 255), (60, 220, 255), "neon"),
    ((20, 16, 14), (255, 200, 60), (255, 200, 60), "neon"),
    ((12, 12, 12), (120, 255, 120), (120, 255, 120), "neon"),
    ((120, 20, 120), (255, 240, 255), (255, 200, 255), "lightbox"),
]


def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:  # noqa: BLE001
        return None


def fit_font(path, text, max_w, max_h, start):
    size = start
    while size > 8:
        f = load_font(path, size)
        if f is None:
            return None
        bb = f.getbbox(text)
        if bb[2] - bb[0] <= max_w and bb[3] - bb[1] <= max_h:
            return f
        size = int(size * 0.9)
    return load_font(path, 8)


def draw_text_center(d, box, text, font, fill, stroke=0, stroke_fill=None):
    x0, y0, x1, y1 = box
    bb = d.textbbox((0, 0), text, font=font, stroke_width=stroke)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    d.text((x0 + (x1 - x0 - w) / 2 - bb[0], y0 + (y1 - y0 - h) / 2 - bb[1]), text, font=font, fill=fill,
           stroke_width=stroke, stroke_fill=stroke_fill)


def pseudo_glyphs(d, box, fill, rng, vertical=False, count=4):
    """Du phong khi khong co font tieng Nhat: ve 'chu' bang net."""
    x0, y0, x1, y1 = box
    for i in range(count):
        if vertical:
            cy0 = y0 + (y1 - y0) * i / count
            cell = (x0, cy0, x1, cy0 + (y1 - y0) / count)
        else:
            cx0 = x0 + (x1 - x0) * i / count
            cell = (cx0, y0, cx0 + (x1 - x0) / count, y1)
        cx0, cy0, cx1, cy1 = cell
        pad = 0.18 * min(cx1 - cx0, cy1 - cy0)
        for _ in range(int(rng.integers(3, 7))):
            ax, ay = rng.uniform(cx0 + pad, cx1 - pad), rng.uniform(cy0 + pad, cy1 - pad)
            if rng.random() < 0.5:
                bx, by = rng.uniform(cx0 + pad, cx1 - pad), ay
            else:
                bx, by = ax, rng.uniform(cy0 + pad, cy1 - pad)
            d.line([(ax, ay), (bx, by)], fill=fill, width=max(2, int((cx1 - cx0) * 0.08)))


def make_signs(g, font_path):
    """Atlas 4096 x 4096: nua tren 32 bien ngang (1024 x 256), nua duoi 32 bien doc (256 x 1024).
    T_Signs_C = mat bien, T_Signs_E = muc phat sang (0..1)."""
    W = 4096
    img = Image.new("RGB", (W, W), (0, 0, 0))
    emi = Image.new("L", (W, W), 0)
    d, de = ImageDraw.Draw(img), ImageDraw.Draw(emi)
    rng = g.rng
    words = list(SHOP_WORDS)
    rng.shuffle(words)
    cells = []
    for i in range(64):
        horizontal = i < 32
        if horizontal:
            x0, y0 = (i % 4) * 1024, (i // 4) * 256
            w, h = 1024, 256
        else:
            k = i - 32
            x0, y0 = (k % 16) * 256, 2048 + (k // 16) * 1024
            w, h = 256, 1024
        bg, fg, border, kind = SIGN_STYLES[int(rng.integers(0, len(SIGN_STYLES)))]
        word = words[i % len(words)]
        sub = SUB_WORDS[int(rng.integers(0, len(SUB_WORDS)))]
        d.rectangle([x0, y0, x0 + w - 1, y0 + h - 1], fill=bg)
        de.rectangle([x0, y0, x0 + w - 1, y0 + h - 1], fill=150 if kind == "lightbox" else 6)
        bw = max(6, int(min(w, h) * 0.05))
        d.rectangle([x0 + bw, y0 + bw, x0 + w - 1 - bw, y0 + h - 1 - bw], outline=border, width=max(3, bw // 2))
        if kind == "neon":
            de.rectangle([x0 + bw, y0 + bw, x0 + w - 1 - bw, y0 + h - 1 - bw], outline=200, width=max(3, bw // 2))
        if horizontal:
            main_box = (x0 + 40, y0 + 22, x0 + w - 220, y0 + h - 22)
            sub_box = (x0 + w - 210, y0 + 40, x0 + w - 30, y0 + h - 40)
            font = fit_font(font_path, word, main_box[2] - main_box[0], main_box[3] - main_box[1], 190) if font_path else None
            if font:
                draw_text_center(d, main_box, word, font, fg)
                draw_text_center(de, main_box, word, font, 255)
            else:
                pseudo_glyphs(d, main_box, fg, rng, False, 4)
                pseudo_glyphs(de, main_box, 255, rng, False, 4)
            sf = fit_font(font_path, sub, sub_box[2] - sub_box[0], sub_box[3] - sub_box[1], 70) if font_path else None
            if sf:
                draw_text_center(d, sub_box, sub, sf, fg)
                draw_text_center(de, sub_box, sub, sf, 230)
        else:
            chars = list(word)[:6]
            box_h = (h - 220) / max(1, len(chars))
            for j, ch in enumerate(chars):
                cb = (x0 + 30, y0 + 40 + j * box_h, x0 + w - 30, y0 + 40 + (j + 1) * box_h)
                f = fit_font(font_path, ch, cb[2] - cb[0], cb[3] - cb[1], 200) if font_path else None
                if f:
                    draw_text_center(d, cb, ch, f, fg)
                    draw_text_center(de, cb, ch, f, 255)
                else:
                    pseudo_glyphs(d, cb, fg, rng, True, 1)
                    pseudo_glyphs(de, cb, 255, rng, True, 1)
            fb = (x0 + 24, y0 + h - 170, x0 + w - 24, y0 + h - 40)
            sub2 = SUB_WORDS[int(rng.integers(1, 5))]
            sf = fit_font(font_path, sub2, fb[2] - fb[0], fb[3] - fb[1], 90) if font_path else None
            if sf:
                d.rectangle(fb, fill=fg)
                draw_text_center(d, fb, sub2, sf, bg)
                draw_text_center(de, fb, sub2, sf, 180)
        cells.append({"rect": [x0 / W, y0 / W, w / W, h / W], "horizontal": horizontal, "kind": kind,
                      "color": [round(c / 255.0, 3) for c in (fg if kind == "neon" else bg)]})
    img.save(os.path.join(OUT_DIR, "T_Signs_C.jpg"), quality=90, subsampling=0, optimize=True)
    emi = emi.filter(ImageFilter.GaussianBlur(1.2))
    emi.save(os.path.join(OUT_DIR, "T_Signs_E.jpg"), quality=90, optimize=True)
    return cells


def gradient(w, h, c0, c1, vertical=True):
    t = np.linspace(0, 1, h if vertical else w)
    t = t[:, None] if vertical else t[None, :]
    t = np.broadcast_to(t, (h, w))
    c0, c1 = np.array(c0, dtype=np.float64), np.array(c1, dtype=np.float64)
    return (c0[None, None, :] * (1 - t[..., None]) + c1[None, None, :] * t[..., None]).astype(np.uint8)


def make_screens(g, font_path):
    """16 khung quang cao 1024 x 512 (4 x 4) cho man hinh LED lon. Tra ve mau trung binh tung khung
    (C++ dung de to mau den chieu hat ra duong)."""
    W, H = 4096, 2048
    atlas = Image.new("RGB", (W, H))
    rng = g.rng
    palettes = [
        ((255, 90, 40), (120, 10, 90)), ((20, 160, 255), (10, 20, 80)), ((255, 220, 60), (255, 80, 20)),
        ((40, 230, 160), (10, 60, 90)), ((250, 250, 255), (160, 200, 255)), ((255, 60, 120), (40, 0, 60)),
        ((10, 10, 20), (60, 70, 120)), ((255, 160, 0), (255, 255, 200)),
    ]
    frames = []
    for i in range(16):
        fx, fy = (i % 4) * 1024, (i // 4) * 512
        c0, c1 = palettes[(i + int(rng.integers(0, 8))) % len(palettes)]
        frame = Image.fromarray(gradient(1024, 512, c0, c1, vertical=bool(i % 2)), "RGB")
        d = ImageDraw.Draw(frame)
        motif = i % 6
        if motif == 0:      # chai nuoc
            x = int(rng.integers(560, 820))
            d.rounded_rectangle([x, 120, x + 150, 470], radius=40, fill=(240, 250, 255))
            d.rectangle([x + 45, 70, x + 105, 125], fill=(30, 120, 220))
            d.rectangle([x + 10, 250, x + 140, 330], fill=c0)
        elif motif == 1:    # dien thoai
            x = int(rng.integers(600, 820))
            d.rounded_rectangle([x, 60, x + 200, 470], radius=34, fill=(20, 20, 24))
            d.rounded_rectangle([x + 12, 74, x + 188, 456], radius=26, fill=c1)
            d.ellipse([x + 50, 180, x + 150, 280], fill=c0)
        elif motif == 2:    # duong chan troi thanh pho
            for k in range(30):
                bw = int(rng.integers(20, 60))
                bh = int(rng.integers(60, 300))
                bx = int(rng.integers(0, 1024))
                d.rectangle([bx, 512 - bh, bx + bw, 512], fill=(15, 15, 35))
                for wy in range(512 - bh + 10, 500, 18):
                    if rng.random() < 0.6:
                        d.rectangle([bx + 5, wy, bx + bw - 5, wy + 6], fill=(255, 220, 140))
        elif motif == 3:    # vong tron sang
            for k in range(6):
                r = int(rng.integers(40, 200))
                cx, cy = int(rng.integers(0, 1024)), int(rng.integers(0, 512))
                col = tuple(int(v) for v in rng.integers(120, 256, 3))
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=int(rng.integers(6, 22)))
        elif motif == 4:    # giay the thao (hinh khoi cach dieu)
            x = int(rng.integers(520, 700))
            d.polygon([(x, 380), (x + 330, 390), (x + 380, 330), (x + 300, 300), (x + 200, 230), (x + 80, 240),
                       (x + 20, 320)], fill=(250, 250, 250))
            d.line([(x + 40, 360), (x + 340, 370)], fill=c0, width=18)
        else:               # bat mi
            x = int(rng.integers(560, 760))
            d.ellipse([x, 220, x + 360, 470], fill=(180, 30, 20))
            d.rectangle([x, 220, x + 360, 330], fill=c1)
            d.ellipse([x, 180, x + 360, 300], fill=(250, 210, 140))
            for k in range(7):
                d.line([(x + 60 + k * 35, 150), (x + 40 + k * 38, 250)], fill=(250, 240, 220), width=6)
        txt = AD_WORDS[i % len(AD_WORDS)]
        lat = AD_LATIN[int(rng.integers(0, len(AD_LATIN)))]
        brand = AD_BRANDS[int(rng.integers(0, len(AD_BRANDS)))]
        if font_path:
            f = fit_font(font_path, txt, 520, 170, 150)
            if f:
                d.text((48, 120), txt, font=f, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
            f2 = fit_font(font_path, lat, 420, 80, 80)
            if f2:
                d.text((52, 320), lat, font=f2, fill=(255, 240, 80), stroke_width=3, stroke_fill=(0, 0, 0))
            f3 = fit_font(font_path, brand, 300, 50, 50)
            if f3:
                d.text((52, 430), brand, font=f3, fill=(255, 255, 255))
        else:
            pseudo_glyphs(d, (48, 120, 560, 290), (255, 255, 255), rng, False, 4)
        atlas.paste(frame, (fx, fy))
        a = np.asarray(frame).astype(np.float64) / 255.0
        lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        frames.append({"rect": [fx / W, fy / H, 1024 / W, 512 / H],
                       "avg": [round(float(v), 4) for v in lin.reshape(-1, 3).mean(axis=0)]})
    atlas.save(os.path.join(OUT_DIR, "T_Screens.jpg"), quality=90, subsampling=0, optimize=True)
    return frames


# ------------------------------------------------------------------------------------------
# Atlas rieng cua pho Center Gai (center_gai.py), doi chieu anh chup that:
#  - bien ten pho tren cot den: nen trang, chu den "渋谷センター街", sang tu ben trong ve dem
#  - chu doc tren hai canh cong vom dau pho: nen trang, chu den
#  - bien doc cao nhieu tang (danh ba toa nha): moi doan mot cua hang + tang (B1F, 2F, 5·6F, 受付2F)
#  - bien ngang tren cua hang, bang ron tron tren cot den, tranh quang cao lon tren tuong (hu cau)
# Ten pho la dia danh, khong phai thuong hieu; ten cua hang la tu chung chung (khong ten hieu that).
# ------------------------------------------------------------------------------------------

# Font theo vai tro (fetch_fonts.py tai ve Tools/fonts/); thieu thi dung font mac dinh --font
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
CG_FONT_ROLES = {}


def load_font_roles():
    import fetch_fonts
    roles = {}
    for role, (_, name) in fetch_fonts.FONTS.items():
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            roles[role] = p
    CG_FONT_ROLES.clear()
    CG_FONT_ROLES.update(roles)
    return roles


def cg_font(role, fallback):
    return CG_FONT_ROLES.get(role, fallback) if role else fallback


# kieu chu theo loai quan: bien that o Shibuya dung but long cho izakaya/ramen, minh trieu cho quan truyen thong,
# chu tron cho do ngot, chu pop cho giai tri
CG_WORD_ROLE = {}
for _w in ("居酒屋", "焼鳥", "酒場", "立ち飲み", "串カツ", "もつ鍋", "ラーメン", "焼肉", "餃子", "うどん", "もんじゃ", "お好み焼", "たこ焼"):
    CG_WORD_ROLE[_w] = "brush"
for _w in ("寿司", "天ぷら", "そば", "定食", "牛タン", "質", "鍼灸", "歯科", "両替", "金券", "中華"):
    CG_WORD_ROLE[_w] = "mincho_heavy"
for _w in ("スイーツ", "クレープ", "カフェ", "パスタ", "ネイル", "美容室", "化粧品", "雑貨", "占い"):
    CG_WORD_ROLE[_w] = "round_bold"
for _w in ("カラオケ", "ゲーム", "ダーツ", "漫画喫茶", "麻雀"):
    CG_WORD_ROLE[_w] = "pop"


def cg_word_role(word, k=0):
    for key, role in CG_WORD_ROLE.items():
        if word.startswith(key) or key in word:
            return role
    return ("gothic_black", "gothic_heavy", "gothic_bold", "rock")[k % 4]


CG_STREET = "渋谷センター街"
CG_SHOPS = ["カラオケ", "居酒屋", "焼肉", "寿司", "ラーメン", "お好み焼", "もんじゃ", "麻雀", "漫画喫茶", "ダーツ", "古着",
            "靴", "ドラッグ", "カフェ", "牛タン", "焼鳥", "餃子", "天ぷら", "中華", "定食", "酒場", "占い", "ネイル",
            "美容室", "眼鏡", "金券", "ゲーム", "歯科", "英会話", "携帯", "雑貨", "化粧品", "クレープ", "たこ焼", "もつ鍋",
            "立ち飲み", "串カツ", "スイーツ", "パスタ", "うどん", "そば", "整体", "脱毛", "鍼灸", "両替", "質"]
CG_FLOORS = ["B1F", "2F", "3F", "4F", "5F", "6F", "7F", "2·3F", "5·6F", "受付2F", "受付3F", "1F/2F", "8F", "B2F"]
CG_WIDE = ["カラオケ 全室禁煙", "居酒屋 飲み放題", "焼肉 食べ放題", "回転寿司", "ドラッグストア", "古着 買取",
           "ゲームセンター", "ラーメン 深夜営業", "靴 SALE", "カフェ&バー", "漫画喫茶 24H", "牛丼 定食"]


def make_cg_signs(g, font_path):
    """Atlas 4096 x 4096 cho Center Gai. T_CGSigns_C = mat bien, T_CGSigns_E = muc phat sang (0..1).
    Bo cuc:  y 0-1024: bien ten pho (1024x256) + 2 bien ngang + bang ron cong vom (1024x256) | o trang (256x256)
             | 2 bang ron (512x512) | chu cong vom (256x1024) | 2 tranh quang cao (1024x1024)
             y 1024-4096: 32 bien doc cao (256x1536), 2 hang x 16."""
    W = 4096
    img = Image.new("RGB", (W, W), (0, 0, 0))
    emi = Image.new("L", (W, W), 0)
    d, de = ImageDraw.Draw(img), ImageDraw.Draw(emi)
    rng = g.rng
    out = {"wide": [], "tall": [], "banners": [], "posters": []}

    def rect(x0, y0, w, h):
        return [x0 / W, y0 / W, w / W, h / W]

    def text_or_glyphs(box, text, fill, efill, start, vertical=False, role=None):
        fp = cg_font(role, font_path)
        f = fit_font(fp, text, box[2] - box[0], box[3] - box[1], start) if fp else None
        if f:
            draw_text_center(d, box, text, f, fill)
            if efill is not None:
                draw_text_center(de, box, text, f, efill)
        else:
            pseudo_glyphs(d, box, fill, rng, vertical, max(1, len(text)))

    def vertical_text(x0, y0, x1, y1, text, fill, efill, pad=0.08, role=None):
        # viet doc: dau keo dai "ー" la net thang dung, ve tay (nhieu font khong co dang doc cua no)
        step = (y1 - y0) / max(1, len(text))
        for j, ch in enumerate(text):
            cb = (x0 + (x1 - x0) * pad, y0 + j * step + step * 0.04, x1 - (x1 - x0) * pad, y0 + (j + 1) * step - step * 0.04)
            if ch == "ー":
                cx, bw = (cb[0] + cb[2]) / 2, max(2, (cb[2] - cb[0]) * 0.09)
                d.rectangle([cx - bw / 2, cb[1] + step * 0.12, cx + bw / 2, cb[3] - step * 0.12], fill=fill)
                if efill is not None:
                    de.rectangle([cx - bw / 2, cb[1] + step * 0.12, cx + bw / 2, cb[3] - step * 0.12], fill=efill)
                continue
            text_or_glyphs(cb, ch, fill, efill, int(step * 1.1), vertical=True, role=role)

    # ---- bien ten pho (hai mat cua bien tren cot den dung chung o nay)
    # nen ngoai goc bo tron = mau vo hop den xam (bien la hop den co vien tron, khong phai tam trong suot)
    d.rectangle([0, 0, 1023, 255], fill=(88, 90, 94))
    d.rounded_rectangle([0, 0, 1023, 255], radius=110, fill=(236, 236, 230))
    de.rounded_rectangle([0, 0, 1023, 255], radius=110, fill=170)
    d.rounded_rectangle([10, 10, 1013, 245], radius=100, outline=(70, 70, 72), width=8)
    text_or_glyphs((90, 40, 934, 216), CG_STREET, (18, 18, 18), 0, 170, role="gothic_bold")
    out["plate"] = rect(0, 0, 1024, 256)

    # ---- 2 bien ngang dai tren mat cua hang (chu khac nhau)
    words = list(rng.choice(len(CG_WIDE), size=2, replace=False))
    for k in range(2):
        y0 = 256 + k * 256
        bg, fg, border, kind = SIGN_STYLES[int(rng.integers(0, len(SIGN_STYLES)))]
        d.rectangle([0, y0, 1023, y0 + 255], fill=bg)
        de.rectangle([0, y0, 1023, y0 + 255], fill=150 if kind == "lightbox" else 6)
        d.rectangle([12, y0 + 12, 1011, y0 + 243], outline=border, width=6)
        text_or_glyphs((50, y0 + 36, 974, y0 + 220), CG_WIDE[int(words[k])], fg, 255, 160,
                       role=cg_word_role(CG_WIDE[int(words[k])], k))
        out["wide"].append({"rect": rect(0, y0, 1024, 256), "kind": kind})

    # ---- bang ron treo giua hai canh cong vom (anh that: bang ron su kien vang / den).
    # Chi dung ten dia danh (ten pho, ten goi khac "Basketball Street"), khong co thuong hieu.
    y0 = 768
    d.rectangle([0, y0, 1023, y0 + 255], fill=(18, 18, 20))
    d.polygon([(0, y0), (600, y0), (520, y0 + 255), (0, y0 + 255)], fill=(250, 214, 40))
    de.rectangle([0, y0, 1023, y0 + 255], fill=40)
    text_or_glyphs((30, y0 + 22, 500, y0 + 92), "バスケットボールストリート", (20, 20, 22), None, 70, role="gothic_black")
    text_or_glyphs((30, y0 + 100, 470, y0 + 236), "SHIBUYA", (20, 20, 22), None, 130, role="latin_black")
    text_or_glyphs((585, y0 + 30, 1000, y0 + 150), "Center-gai", (250, 110, 30), None, 120, role="latin_script")
    text_or_glyphs((600, y0 + 160, 990, y0 + 230), CG_STREET, (245, 245, 240), None, 64, role="gothic_black")
    d.rectangle([6, y0 + 6, 1017, y0 + 249], outline=(250, 250, 250), width=4)
    out["gate_banner"] = rect(0, y0, 1024, 256)

    # ---- o trang (bong den cau tren cot den), sang toan phan
    d.rectangle([1024, 0, 1279, 255], fill=(250, 248, 240))
    de.rectangle([1024, 0, 1279, 255], fill=255)
    out["white"] = rect(1024, 0, 256, 256)
    # o xam toi khong sang (mat sau bien, nap)
    d.rectangle([1024, 256, 1279, 511], fill=(62, 63, 66))
    out["dark"] = rect(1024, 256, 256, 256)
    # o mau tron khong phat sang (dai son tren cot den, vo hop...): 4 x 8 o 64 px o goc x 1024-1280, y 512-1024
    swatches = {"green": (38, 132, 66), "white": (232, 232, 226), "black": (22, 22, 24), "red": (180, 32, 30),
                "blue": (30, 78, 160), "yellow": (236, 196, 40), "grey": (118, 120, 124), "orange": (232, 118, 30)}
    out["swatch"] = {}
    for k, (name, col) in enumerate(swatches.items()):
        x0, y0 = 1024 + (k % 4) * 64, 512 + (k // 4) * 64
        d.rectangle([x0, y0, x0 + 63, y0 + 63], fill=col)
        # lay giua o (tranh vien bi nhoe khi nen texture / mipmap)
        out["swatch"][name] = rect(x0 + 24, y0 + 24, 16, 16)

    # ---- 2 bang ron tron quanh cot den (cuon quanh than cot): nen sang, chu mau
    banner_text = [("Welcome", "SHIBUYA"), ("Enjoy", "渋谷")]
    for k, (t1, t2) in enumerate(banner_text):
        x0, y0 = 1280, k * 512
        d.rectangle([x0, y0, x0 + 511, y0 + 511], fill=(250, 248, 236) if k == 0 else (255, 236, 120))
        de.rectangle([x0, y0, x0 + 511, y0 + 511], fill=60)
        for s in range(6):
            col = [(230, 60, 80), (60, 150, 230), (90, 190, 90), (250, 170, 30), (160, 90, 200), (30, 180, 190)][s]
            cx = x0 + 40 + s * 85
            d.ellipse([cx - 26, y0 + 20, cx + 26, y0 + 72], fill=col)
            d.ellipse([cx - 26, y0 + 440, cx + 26, y0 + 492], fill=col)
        text_or_glyphs((x0 + 30, y0 + 110, x0 + 482, y0 + 280), t1, (200, 40, 110), 120, 150, role="latin_script")
        text_or_glyphs((x0 + 60, y0 + 290, x0 + 452, y0 + 420), t2, (40, 90, 170), 120, 110, role="round_bold")
        out["banners"].append(rect(x0, y0, 512, 512))

    # ---- chu doc tren canh cong vom: nen trang, chu den, ca canh sang ve dem
    d.rectangle([1792, 0, 2047, 1023], fill=(238, 238, 234))
    de.rectangle([1792, 0, 2047, 1023], fill=150)
    vertical_text(1792, 40, 2047, 984, CG_STREET, (16, 16, 16), 0, pad=0.12, role="gothic_black")
    out["gate"] = rect(1792, 0, 256, 1024)

    # ---- 2 tranh quang cao lon tren tuong (hu cau, khong thuong hieu that)
    poster_cols = [((30, 30, 34), (200, 200, 205)), ((250, 120, 40), (255, 235, 200))]
    for k in range(2):
        x0 = 2048 + k * 1024
        c0, c1 = poster_cols[k]
        frame = Image.fromarray(gradient(1024, 1024, c0, c1, vertical=True), "RGB")
        fd = ImageDraw.Draw(frame)
        if k == 0:
            # anh den trang kieu nhiep anh: duong chan troi thanh pho
            for s in range(40):
                bw = int(rng.integers(30, 110))
                bh = int(rng.integers(120, 560))
                bx = int(rng.integers(-40, 1024))
                tone = int(rng.integers(20, 70))
                fd.rectangle([bx, 640 - bh, bx + bw, 640], fill=(tone, tone, tone + 4))
                for wy in range(640 - bh + 14, 630, 22):
                    if rng.random() < 0.5:
                        fd.rectangle([bx + 6, wy, bx + bw - 6, wy + 7], fill=(210, 210, 214))
            fd.rectangle([0, 640, 1023, 1023], fill=(26, 26, 30))
        else:
            for s in range(9):
                r = int(rng.integers(60, 260))
                cx, cy = int(rng.integers(0, 1024)), int(rng.integers(0, 700))
                fd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255), width=int(rng.integers(8, 24)))
        if font_path:
            # chu can giua trong x 170-854: tranh co the cat bot hai ben de thanh kho dung (center_gai._poster)
            for text, size, y, fill, stroke in ((AD_BRANDS[k * 3 % len(AD_BRANDS)], 200, 790, (255, 255, 255), 5),
                                                (AD_WORDS[k + 4], 110, 660, (255, 240, 90), 3)):
                f = fit_font(cg_font("latin_black" if size > 150 else "gothic_heavy", font_path), text, 684, size, size + 20)
                if f:
                    x0b, _, x1b, _ = fd.textbbox((0, 0), text, font=f, stroke_width=stroke)
                    fd.text((512 - (x1b - x0b) / 2 - x0b, y), text, font=f, fill=fill, stroke_width=stroke,
                            stroke_fill=(0, 0, 0))
        img.paste(frame, (x0, 0))
        de.rectangle([x0, 0, x0 + 1023, 1023], fill=70)
        out["posters"].append(rect(x0, 0, 1024, 1024))

    # ---- 32 bien doc cao: 2-4 doan, moi doan mot cua hang + o ghi tang
    shops = list(CG_SHOPS)
    rng.shuffle(shops)
    si = 0
    for i in range(32):
        x0, y0 = (i % 16) * 256, 1024 + (i // 16) * 1536
        n = int(rng.choice([1, 2, 2, 3, 3, 4]))
        seg_h = 1536 // n
        for s in range(n):
            sy0 = y0 + s * seg_h
            bg, fg, border, kind = SIGN_STYLES[int(rng.integers(0, len(SIGN_STYLES)))]
            word = shops[si % len(shops)]
            si += 1
            d.rectangle([x0, sy0, x0 + 255, sy0 + seg_h - 1], fill=bg)
            de.rectangle([x0, sy0, x0 + 255, sy0 + seg_h - 1], fill=150 if kind == "lightbox" else 6)
            d.rectangle([x0 + 6, sy0 + 6, x0 + 249, sy0 + seg_h - 7], outline=border, width=5)
            if kind == "neon":
                de.rectangle([x0 + 6, sy0 + 6, x0 + 249, sy0 + seg_h - 7], outline=210, width=5)
            label_h = min(150, int(seg_h * 0.2))
            chars_h = seg_h - label_h - 40
            per = min(220, chars_h / max(1, len(word)))
            top = sy0 + 20 + (chars_h - per * len(word)) / 2
            vertical_text(x0, top, x0 + 256, top + per * len(word), word, fg, 255, pad=0.1, role=cg_word_role(word, si))
            fb = (x0 + 18, sy0 + seg_h - label_h - 14, x0 + 238, sy0 + seg_h - 18)
            d.rectangle(fb, fill=fg)
            label = CG_FLOORS[int(rng.integers(0, len(CG_FLOORS)))]
            text_or_glyphs((fb[0] + 8, fb[1] + 6, fb[2] - 8, fb[3] - 6), label, bg, 200, 90,
                           role="latin_cond" if label.isascii() or set(label) <= set("0123456789BF·/") else "ud_bold")
        out["tall"].append({"rect": rect(x0, y0, 256, 1536), "segments": n})

    img.save(os.path.join(OUT_DIR, "T_CGSigns_C.jpg"), quality=90, subsampling=0, optimize=True)
    emi = emi.filter(ImageFilter.GaussianBlur(1.2))
    emi.save(os.path.join(OUT_DIR, "T_CGSigns_E.jpg"), quality=90, optimize=True)
    return out


# ------------------------------------------------------------------------------------------

# ten buoc -> ten bo texture (T_<bo>_C/N/M) co the thay bang ban quet that
SCANNABLE = {"asphalt": "Asphalt", "paver": "Paver", "concrete": "Concrete", "walltile": "WallTile",
             "wallpanel": "WallPanel", "plaster": "Plaster", "grass": "Grass", "bark": "Bark"}

STEPS = {
    "asphalt": make_asphalt, "roadwear": make_road_wear, "paver": make_paver, "tactile": make_tactile,
    "concrete": make_concrete, "walltile": make_wall_tile, "wallpanel": make_wall_panel, "plaster": make_plaster,
    "grime": make_grime, "noise": make_noise, "grass": make_grass, "bark": make_bark, "leaves": make_leaves,
    "manhole": make_manhole,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--font", default=None, help="font co chu Nhat (.ttf/.otf/.ttc)")
    ap.add_argument("--only", default="", help="vi du: asphalt,signs,screens")
    ap.add_argument("--seed", type=int, default=20251208)
    ap.add_argument("--procedural", action="store_true",
                    help="sinh lai ca cac bo da thay bang texture quet (fetch_scans.py) va xoa chung khoi sources.json")
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    font = a.font or next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
    if font is None:
        print("Khong tim thay font tieng Nhat: bien hieu se dung 'chu' gia lap. Dung --font de chi dinh.")
    only = {s.strip() for s in a.only.split(",") if s.strip()}
    atlas_path = os.path.join(OUT_DIR, "atlas.json")
    atlas = {}
    if os.path.exists(atlas_path):
        with open(atlas_path, encoding="utf-8") as f:
            atlas = json.load(f)
    sources_path = os.path.join(OUT_DIR, "sources.json")
    sources = {}
    if os.path.exists(sources_path):
        with open(sources_path, encoding="utf-8") as f:
            sources = json.load(f)
    scanned = sources.get("sets", {}) if isinstance(sources.get("sets"), dict) else {}
    replaced = []
    for i, (name, fn) in enumerate(STEPS.items()):
        if only and name not in only:
            continue
        set_name = SCANNABLE.get(name)
        if set_name in scanned:
            if not a.procedural:
                print(f"  {name:10s} bo qua: dang dung ban quet {scanned[set_name].get('asset', '?')} "
                      f"(them --procedural de sinh lai bang code)")
                continue
            replaced.append(set_name)
        t0 = time.time()
        fn(Gen(a.seed + i * 101))
        print(f"  {name:10s} {time.time() - t0:5.1f} s")
    if replaced:
        for set_name in replaced:
            scanned.pop(set_name, None)
        with open(sources_path, "w", encoding="utf-8") as f:
            json.dump(sources, f, ensure_ascii=False, indent=1)
        print(f"  sources.json: bo {', '.join(replaced)} quay ve ban sinh bang code")
    if not only or "signs" in only:
        atlas["signs"] = make_signs(Gen(a.seed + 7001), font)
        print(f"  signs      {len(atlas['signs'])} o")
    if not only or "screens" in only:
        atlas["screens"] = make_screens(Gen(a.seed + 7002), font)
        print(f"  screens    {len(atlas['screens'])} khung")
    roles = load_font_roles()
    if only & {"cgsigns", "cgshop"} or not only:
        print(f"  font theo vai tro: {len(roles)} font trong {FONT_DIR}" if roles else
              "  (chua co Tools/fonts: chay fetch_fonts.py de bien hieu Center Gai co nhieu kieu chu)")
    if not only or "cgsigns" in only:
        atlas["cg_signs"] = make_cg_signs(Gen(a.seed + 7003), font)
        print(f"  cgsigns    {len(atlas['cg_signs']['tall'])} bien doc, {len(atlas['cg_signs']['wide'])} bien ngang")
    if not only or "cgshop" in only:
        import cg_shop_art
        atlas["cg_shop"] = cg_shop_art.make_cg_shop(OUT_DIR, cg_shop_art.Fonts(roles, font))
        print(f"  cgshop     {len(atlas['cg_shop']['interiors'])} noi that cua hang, {len(atlas['cg_shop']['decals'])} decal")
    atlas["note"] = "Sinh boi Tools/make_textures.py. Chu tren bien hieu/quang cao la tu chung chung, ten hieu hu cau."
    with open(atlas_path, "w", encoding="utf-8") as f:
        json.dump(atlas, f, ensure_ascii=False, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT_DIR, f)) for f in os.listdir(OUT_DIR))
    print(f"Da ghi {OUT_DIR} ({total / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
