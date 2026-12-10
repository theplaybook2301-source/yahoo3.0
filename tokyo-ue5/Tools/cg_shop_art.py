#!/usr/bin/env python3
"""Atlas T_CGShop_C/E cho mat tien cua hang pho Center Gai (make_textures.py --only cgshop).

Tat ca noi dung la hu cau: ten cua hang, menu, khau hieu tu dat, khong chep thuong hieu hay tac pham co ban quyen.
Bien bao giao thong ve theo kieu bien chuan cua Nhat (bien cong, khong phai thuong hieu).

Bo cuc atlas 4096 x 4096 (toa do anh, goc tren trai):
  y    0-2048  16 vach sau noi that (1024 x 512 = 6 m x 3 m), 4 cot x 4 hang, chi so = kieu cua hang (CG_KINDS)
  y 2048-3072  16 lop ke/ban phia truoc (1024 x 256 = 6 m x 1,5 m), nen den = trong suot
  y 3072-3584  8 co nobori (128 x 512) | 6 bang A-board (256 x 384) + 6 bien phu (512 x 64) | 12 decal kinh (256 x 256)
  y 3584-4096  bien hieu sach + 4 dai tang + danh ba doc | bien giao thong, bien so cot dien, bien bien ap |
               bang ban do khu pho (1024 x 512) | 4 bat mai hien (256 x 256) | o mau tron
Moi o duoc ve o do phan giai gap doi roi thu nho (chu va net sac, khong rang cua).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SS = 2  # ve gap doi roi thu nho

# kieu cua hang: (khoa, ten Nhat tren bien, mau anh sang trong phong (r,g,b), do sang tuong doi)
CG_KINDS = [
    ("drug", "ドラッグ", (1.00, 0.98, 0.95), 1.25),
    ("apparel", "古着", (1.00, 0.86, 0.68), 0.85),
    ("shoes", "スニーカー", (1.00, 0.95, 0.88), 1.0),
    ("cafe", "カフェ", (1.00, 0.80, 0.58), 0.75),
    ("ramen", "ラーメン", (1.00, 0.84, 0.62), 0.9),
    ("gyudon", "牛丼", (1.00, 0.96, 0.90), 1.15),
    ("game", "ゲーム", (0.85, 0.80, 1.00), 0.7),
    ("karaoke", "カラオケ", (0.95, 0.70, 1.00), 0.6),
    ("konbini", "コンビニ", (0.96, 0.99, 1.00), 1.35),
    ("izakaya", "居酒屋", (1.00, 0.70, 0.45), 0.6),
    ("sweets", "クレープ", (1.00, 0.92, 0.90), 1.0),
    ("books", "書店", (1.00, 0.95, 0.86), 1.0),
    ("sushi", "寿司", (1.00, 0.95, 0.88), 1.0),
    ("phone", "携帯", (0.95, 0.98, 1.00), 1.2),
    ("zakka", "雑貨", (1.00, 0.95, 0.90), 1.1),
    ("cosme", "化粧品", (1.00, 0.96, 0.96), 1.2),
]
# kieu cua hang -> (ETokyoPlace, Sub) cho cua vao duoc (TokyoData.h: 0 Konbini, 1 Restaurant, 2 Cafe, 3 Izakaya,
# 4 Karaoke, 5 Shop; Sub cua Restaurant: 0 com, 1 ramen, 2 sushi)
KIND_PLACE = {"drug": (5, 0), "apparel": (5, 0), "shoes": (5, 0), "cafe": (2, 0), "ramen": (1, 1), "gyudon": (1, 0),
              "game": (5, 0), "karaoke": (4, 0), "konbini": (0, 0), "izakaya": (3, 0), "sweets": (2, 0),
              "books": (5, 0), "sushi": (1, 2), "phone": (5, 0), "zakka": (5, 0), "cosme": (5, 0)}
# ten cua hang hu cau theo kieu (chu tren bien ngang tang tret)
SHOP_NAMES = {
    "drug": ["ドラッグ あおば", "くすりのミドリ", "DRUG HARUKA"], "apparel": ["古着屋 ネオン", "USED CLOTHING RAKU", "古着 ほしぞら"],
    "shoes": ["SNEAKER LAB 渋谷", "靴のツバメ", "KICKS TOKYO"], "cafe": ["喫茶 こもれび", "CAFE MOMIJI", "珈琲 しずく"],
    "ramen": ["らーめん 風来", "麺屋 いぶき", "ラーメン 夜鳴"], "gyudon": ["牛丼 まる八", "定食 ひなた", "丼 たちばな"],
    "game": ["ゲーム パラダイス", "GAME SPOT 99", "アミューズ ルナ"], "karaoke": ["カラオケ ステラ", "歌広場 ほたる", "KARAOKE NOVA"],
    "konbini": ["マチマート", "デイリー ハチ", "コンビニ ひかり"], "izakaya": ["居酒屋 とり蔵", "炉端 えん", "酒場 たぬき"],
    "sweets": ["クレープ ももいろ", "CREPE SORA", "スイーツ はちみつ"], "books": ["青葉堂書店", "本の森", "BOOKS AOBA"],
    "sushi": ["回転寿司 波", "寿司 いなせ", "すし 海の子"], "phone": ["携帯ショップ 空", "MOBILE PLAZA", "スマホ修理 速"],
    "zakka": ["100円ショップ にこ", "雑貨 ポケット", "ZAKKA 渋谷"], "cosme": ["コスメ ゆず", "COSME LILY", "化粧品 しずか"],
}


class Fonts:
    """Chon font theo vai tro (fetch_fonts.py); thieu font nao thi dung font mac dinh."""

    def __init__(self, roles, fallback):
        self.roles = roles
        self.fallback = fallback
        self.cache = {}

    def path(self, role):
        p = self.roles.get(role)
        return p if p and os.path.exists(p) else self.fallback

    def get(self, role, size):
        key = (self.path(role), int(size))
        if key not in self.cache:
            try:
                self.cache[key] = ImageFont.truetype(key[0], key[1]) if key[0] else ImageFont.load_default()
            except OSError:
                self.cache[key] = ImageFont.load_default()
        return self.cache[key]

    def fit(self, d, role, text, w, h, start):
        size = int(start)
        while size > 6:
            f = self.get(role, size)
            bb = d.textbbox((0, 0), text, font=f)
            if bb[2] - bb[0] <= w and bb[3] - bb[1] <= h:
                return f
            size = int(size * 0.92)
        return self.get(role, 6)


def text_c(d, box, text, font, fill, stroke=0, stroke_fill=None):
    x0, y0, x1, y1 = box
    bb = d.textbbox((0, 0), text, font=font, stroke_width=stroke)
    d.text((x0 + (x1 - x0 - (bb[2] - bb[0])) / 2 - bb[0], y0 + (y1 - y0 - (bb[3] - bb[1])) / 2 - bb[1]), text,
           font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def fit_text(d, F, role, box, text, fill, start=None, stroke=0, stroke_fill=None):
    w, h = box[2] - box[0], box[3] - box[1]
    f = F.fit(d, role, text, w, h, start or h)
    text_c(d, box, text, f, fill, stroke, stroke_fill)


def vtext(d, F, role, box, text, fill, pad=0.06):
    x0, y0, x1, y1 = box
    step = (y1 - y0) / max(1, len(text))
    for j, ch in enumerate(text):
        cb = (x0 + (x1 - x0) * pad, y0 + j * step, x1 - (x1 - x0) * pad, y0 + (j + 1) * step)
        if ch == "ー":
            # chu doc: dau keo dai la net thang dung (ve tay: nhieu font khong co dang doc cua "ー")
            cx, bw = (cb[0] + cb[2]) / 2, max(2, (cb[2] - cb[0]) * 0.09)
            d.rectangle([cx - bw / 2, cb[1] + step * 0.15, cx + bw / 2, cb[3] - step * 0.15], fill=fill)
            continue
        fit_text(d, F, role, cb, ch, fill, start=min(step, x1 - x0))


class Cell:
    """Mot o ve o do phan giai gap SS lan: c = anh mau, e = anh phat sang (L)."""

    def __init__(self, w, h, bg=(0, 0, 0), ebg=0):
        self.w, self.h = w * SS, h * SS
        self.c = Image.new("RGB", (self.w, self.h), bg)
        self.e = Image.new("L", (self.w, self.h), ebg)
        self.d = ImageDraw.Draw(self.c)
        self.de = ImageDraw.Draw(self.e)

    def S(self, *v):
        return [x * SS for x in v]

    def rect(self, x0, y0, x1, y1, fill, glow=None, outline=None, width=0, radius=0):
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        if x1 - x0 < 0.5 or y1 - y0 < 0.5:
            return
        b = self.S(x0, y0, x1, y1)
        if radius:
            self.d.rounded_rectangle(b, radius=radius * SS, fill=fill, outline=outline, width=width * SS)
            if glow is not None:
                self.de.rounded_rectangle(b, radius=radius * SS, fill=glow)
        else:
            self.d.rectangle(b, fill=fill, outline=outline, width=width * SS)
            if glow is not None:
                self.de.rectangle(b, fill=glow)

    def ellipse(self, x0, y0, x1, y1, fill, glow=None, outline=None, width=0):
        b = self.S(x0, y0, x1, y1)
        self.d.ellipse(b, fill=fill, outline=outline, width=width * SS)
        if glow is not None:
            self.de.ellipse(b, fill=glow)

    def poly(self, pts, fill, glow=None):
        p = [(x * SS, y * SS) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if glow is not None:
            self.de.polygon(p, fill=glow)

    def line(self, pts, fill, width, glow=None):
        p = [(x * SS, y * SS) for x, y in pts]
        self.d.line(p, fill=fill, width=max(1, int(width * SS)))
        if glow is not None:
            self.de.line(p, fill=glow, width=max(1, int(width * SS)))

    def text(self, F, role, box, text, fill, glow=None, start=None, stroke=0, stroke_fill=None):
        b = self.S(*box)
        fit_text(self.d, F, role, b, text, fill, start * SS if start else None, stroke * SS, stroke_fill)
        if glow is not None:
            fit_text(self.de, F, role, b, text, glow, start * SS if start else None, stroke * SS, glow)

    def vtext(self, F, role, box, text, fill, glow=None, pad=0.06):
        vtext(self.d, F, role, self.S(*box), text, fill, pad)
        if glow is not None:
            vtext(self.de, F, role, self.S(*box), text, glow, pad)

    def photo_finish(self, rng, lights=7, floor_dark=0.8):
        """Bot ve 'vector': anh sang tran giam dan xuong san, vung sang duoi den, bong o chan tuong, hat nhieu, nhoe nhe."""
        a = np.asarray(self.c).astype(np.float32) / 255.0
        h, w = a.shape[:2]
        yy = np.linspace(0.0, 1.0, h)[:, None]
        xx = np.linspace(0.0, 1.0, w)[None, :]
        light = 1.06 - (1.0 - floor_dark) * yy ** 1.6
        light = light + 0.10 * np.exp(-((yy - 0.08) / 0.18) ** 2) * (0.5 + 0.5 * np.cos(xx * lights * 2 * math.pi))
        light = light * (1.0 - 0.12 * ((xx - 0.5) * 2) ** 4)
        a = a * light[..., None]
        a = a + rng.normal(0.0, 0.012, a.shape[:2])[..., None]
        img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.7 * SS))
        self.c = img
        self.d = ImageDraw.Draw(self.c)

    def weather(self, rng, amount=0.18):
        """Bien ngoai troi da dung lau: bui bam mep duoi va hai goc, vet chay nuoc mo, phai mau nhe, hat nhieu."""
        a = np.asarray(self.c).astype(np.float32) / 255.0
        h, w = a.shape[:2]
        yy = np.linspace(0.0, 1.0, h)[:, None]
        xx = np.linspace(0.0, 1.0, w)[None, :]
        low = Image.fromarray((rng.random((max(2, h // 24), max(2, w // 24))) * 255).astype(np.uint8), "L")
        blot = np.asarray(low.resize((w, h), Image.BICUBIC)).astype(np.float32) / 255.0
        streak = np.asarray(Image.fromarray((rng.random((2, max(2, w // 6))) * 255).astype(np.uint8), "L")
                            .resize((w, h), Image.BICUBIC)).astype(np.float32) / 255.0
        edge = np.clip(1.0 - np.minimum(np.minimum(xx, 1.0 - xx) * 6.0, 1.0), 0.0, 1.0) * 0.5 + yy ** 3
        dirt = np.clip(edge * (0.5 + 0.5 * blot) + 0.35 * np.clip(streak - 0.6, 0.0, 1.0) * yy, 0.0, 1.0)
        tint = np.array([0.80, 0.76, 0.70], np.float32)
        a = a * (1.0 - amount * dirt[..., None]) + amount * 0.35 * dirt[..., None] * tint
        gray = a.mean(axis=2, keepdims=True)
        a = a * 0.93 + gray * 0.07
        a = a + rng.normal(0.0, 0.01, a.shape[:2])[..., None]
        self.c = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGB")
        self.d = ImageDraw.Draw(self.c)

    def paste_into(self, atlas, emi, x, y, size=None):
        w, h = size or (self.w // SS, self.h // SS)
        atlas.paste(self.c.resize((w, h), Image.LANCZOS), (x, y))
        emi.paste(self.e.resize((w, h), Image.LANCZOS), (x, y))


def col(rng, lo=40, hi=235):
    return tuple(int(v) for v in rng.integers(lo, hi, 3))


def vivid(rng):
    h = rng.random()
    s = 0.55 + 0.4 * rng.random()
    v = 0.55 + 0.4 * rng.random()
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    r, g, b = [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]
    return (int(r * 255), int(g * 255), int(b * 255))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ------------------------------------------------------------------------------------------------ noi that
# Vach sau: 1024 x 512 px = 6 m x 3 m, y = 0 o tran (3 m), y = 512 o san. 1 m = 170,7 px.
PX = 1024 / 6.0


def Y(m):
    """Do cao (m, tinh tu san) -> toa do y anh."""
    return 512 - m * PX


def shelves(c, rng, x0, x1, z0, z1, rows, lip=(235, 235, 232), prod=None, tags=True, deep=False):
    """Ke hang: cac tang, san pham hop/chai mau dau, ma gia o mep ke."""
    hrow = (z1 - z0) / rows
    for r in range(rows):
        zb = z0 + r * hrow
        c.rect(x0, Y(zb + hrow), x1, Y(zb), shade(lip, 0.55 if deep else 0.8))
        x = x0 + 3
        while x < x1 - 6:
            w = float(rng.uniform(8, 30))
            hh = float(rng.uniform(0.45, 0.85)) * hrow * PX
            cc = prod(rng) if prod else vivid(rng)
            c.rect(x, Y(zb) - 6 - hh, min(x1 - 3, x + w), Y(zb) - 6, cc)
            if rng.random() < 0.35:   # nhan sang tren bao bi
                c.rect(x + 2, Y(zb) - 6 - hh * 0.7, min(x1 - 5, x + w - 2), Y(zb) - 6 - hh * 0.45, (240, 240, 236))
            x += w + float(rng.uniform(1, 4))
        c.rect(x0, Y(zb) - 6, x1, Y(zb) + 2, lip)
        if tags:
            for tx in np.arange(x0 + 10, x1 - 20, 46):
                if rng.random() < 0.7:
                    c.rect(tx, Y(zb) - 5, tx + 18, Y(zb) + 1, (250, 220, 40) if rng.random() < 0.6 else (230, 40, 40))


def pop_band(c, F, rng, x0, x1, z, words, bg=(210, 30, 40), fg=(255, 255, 255), role="gothic_black", h=0.32):
    n = len(words)
    w = (x1 - x0) / n
    for i, word in enumerate(words):
        bx = x0 + i * w
        c.rect(bx + 6, Y(z + h), bx + w - 6, Y(z), bg, glow=90)
        c.text(F, role, (bx + 14, Y(z + h) + 6, bx + w - 14, Y(z) - 6), word, fg, glow=200)


def ceiling_lights(c, color=(255, 252, 240)):
    for x in range(40, 1024, 170):
        c.rect(x, Y(2.98), x + 110, Y(2.92), color, glow=255)


def draw_interior(kind, F, rng):
    c = Cell(1024, 512, (200, 200, 198))
    key = kind
    if key == "drug":
        c.rect(0, 0, 1024, 512, (236, 236, 232))
        shelves(c, rng, 10, 1014, 0.1, 2.1, 6)
        pop_band(c, F, rng, 20, 1004, 2.25, ["医薬品", "化粧品", "日用品", "SALE"], role="gothic_heavy")
        ceiling_lights(c)
    elif key == "apparel":
        c.rect(0, 0, 1024, 512, (196, 178, 150))
        c.rect(0, Y(0.9), 1024, 512, (120, 90, 64))
        for x0 in (20, 540):  # ke go voi ao gap
            for r in range(4):
                z = 1.0 + r * 0.38
                c.rect(x0, Y(z), x0 + 460, Y(z) + 6, (90, 64, 42))
                x = x0 + 8
                while x < x0 + 440:
                    cc = col(rng, 50, 200)
                    for k in range(int(rng.integers(2, 5))):
                        c.rect(x, Y(z) - 8 - k * 9, x + 44, Y(z) - 1 - k * 9, shade(cc, 0.9 + 0.05 * k))
                    x += 52
        c.rect(0, Y(2.55), 1024, Y(2.5), (60, 50, 40))  # thanh treo
        x = 10
        while x < 1010:  # ao treo
            cc = col(rng, 40, 210)
            w = float(rng.uniform(26, 44))
            c.rect(x, Y(2.5), x + w, Y(1.55 - rng.random() * 0.3), cc, radius=8)
            x += w + 3
        for x in (300, 720):
            c.rect(x, Y(2.9), x + 150, Y(2.6), (30, 28, 26))
            c.text(F, "latin_cond", (x + 8, Y(2.88), x + 142, Y(2.62)), "VINTAGE", (240, 230, 200))
    elif key == "shoes":
        c.rect(0, 0, 1024, 512, (52, 54, 58))
        for r in range(6):
            z = 0.3 + r * 0.36
            c.rect(10, Y(z), 1014, Y(z) + 5, (220, 220, 214), glow=120)
            for x in range(18, 1000, 66):
                cc = vivid(rng)
                sole = (240, 240, 236)
                c.poly([(x, Y(z) - 2), (x + 54, Y(z) - 2), (x + 54, Y(z) - 12), (x + 30, Y(z) - 30), (x + 6, Y(z) - 34),
                        (x, Y(z) - 22)], cc)
                c.rect(x, Y(z) - 8, x + 54, Y(z) - 2, sole)
        c.rect(380, Y(2.85), 640, Y(2.55), (230, 60, 30))
        c.text(F, "latin_black", (390, Y(2.83), 630, Y(2.57)), "KICKS", (255, 255, 255), glow=220)
    elif key == "cafe":
        c.rect(0, 0, 1024, 512, (150, 112, 78))
        for x in range(0, 1024, 24):
            c.rect(x, Y(1.0), x + 22, 512, (116, 80, 52))
        c.rect(0, Y(1.05), 1024, Y(0.95), (70, 48, 32))
        for i, x in enumerate((60, 380, 700)):  # bang menu phan
            c.rect(x, Y(2.75), x + 270, Y(1.85), (30, 34, 32), outline=(110, 80, 50), width=6)
            items = [["COFFEE", "LATTE", "MOCHA"], ["抹茶ラテ", "ほうじ茶", "ソーダ"], ["TOAST", "CAKE", "PUDDING"]][i]
            for k, it in enumerate(items):
                yy = Y(2.68) + k * 46
                c.text(F, "latin_script" if i != 1 else "round_soft", (x + 14, yy + 2, x + 168, yy + 38), it, (240, 236, 220))
                c.text(F, "latin_cond", (x + 192, yy + 2, x + 256, yy + 38), f"{int(rng.integers(38, 68)) * 10}", (250, 210, 120))
        for x in range(80, 1000, 180):  # den tha
            c.line([(x, 0), (x, Y(2.6))], (40, 40, 40), 2)
            c.ellipse(x - 22, Y(2.62), x + 22, Y(2.42), (255, 210, 140), glow=255)
        for x in range(30, 1000, 60):  # coc tren ke
            c.rect(x, Y(1.45), x + 30, Y(1.25), (240, 236, 228))
        c.rect(0, Y(1.5), 1024, Y(1.45), (90, 62, 40))
    elif key == "ramen":
        c.rect(0, 0, 1024, 512, (176, 136, 92))
        c.rect(0, Y(1.0), 1024, 512, (120, 82, 50))
        c.rect(0, Y(1.05), 1024, Y(0.98), (210, 170, 120))
        names = ["醤油", "味噌", "塩", "とんこつ", "つけ麺", "餃子", "チャーシュー", "ビール", "替玉", "ライス"]
        for i, x in enumerate(range(30, 1000, 98)):  # the go menu
            c.rect(x, Y(2.32), x + 80, Y(1.2), (228, 206, 160), outline=(90, 60, 30), width=3)
            c.vtext(F, "brush", (x + 8, Y(2.27), x + 72, Y(1.52)), names[i % len(names)], (30, 20, 12))
            c.text(F, "latin_cond", (x + 6, Y(1.5), x + 74, Y(1.25)), f"{int(rng.integers(5, 13)) * 100}", (160, 20, 10))
        c.rect(0, Y(2.95), 1024, Y(2.82), (30, 30, 34))
        for x in range(0, 1024, 128):  # rem noren
            c.rect(x + 4, Y(2.82), x + 124, Y(2.4), (34, 40, 70))
        c.text(F, "brush", (260, Y(2.8), 760, Y(2.45)), "らーめん", (240, 240, 240))
        ceiling_lights(c, (255, 230, 190))
    elif key == "gyudon":
        c.rect(0, 0, 1024, 512, (238, 232, 222))
        c.rect(0, Y(2.9), 1024, Y(2.55), (236, 120, 20), glow=120)
        c.text(F, "gothic_heavy", (300, Y(2.88), 724, Y(2.57)), "牛丼・定食", (255, 255, 255), glow=255)
        for i, x in enumerate(range(20, 1000, 200)):  # anh mon an
            c.rect(x, Y(2.45), x + 180, Y(1.7), (250, 248, 240), outline=(200, 120, 40), width=3)
            c.ellipse(x + 30, Y(2.3), x + 150, Y(1.85), (120, 70, 30))
            c.ellipse(x + 45, Y(2.25), x + 135, Y(1.95), (190, 120, 60))
            c.text(F, "gothic_black", (x + 10, Y(1.84), x + 170, Y(1.72)), f"¥{int(rng.integers(4, 9)) * 100 - 10}", (200, 30, 20))
        c.rect(0, Y(1.0), 1024, 512, (200, 110, 40))
        c.rect(0, Y(1.05), 1024, Y(0.95), (240, 230, 210))
        ceiling_lights(c)
    elif key == "game":
        c.rect(0, 0, 1024, 512, (24, 20, 40))
        for x in range(10, 1000, 170):  # may gap thu
            cc = vivid(rng)
            c.rect(x, Y(2.6), x + 150, 512, shade(cc, 0.7))
            c.rect(x + 12, Y(2.35), x + 138, Y(1.0), (60, 70, 90), glow=60)
            for k in range(14):
                px = x + 20 + float(rng.uniform(0, 100))
                py = Y(1.0) - float(rng.uniform(4, 40))
                c.ellipse(px, py - 22, px + 26, py, vivid(rng))
            c.rect(x, Y(2.6), x + 150, Y(2.4), cc, glow=230)
            c.text(F, "pop", (x + 8, Y(2.59), x + 142, Y(2.41)), "CATCH!", (255, 255, 255), glow=255)
        c.line([(0, Y(2.9)), (1024, Y(2.9))], (255, 60, 200), 5, glow=255)
    elif key == "karaoke":
        c.rect(0, 0, 1024, 512, (40, 18, 54))
        c.rect(260, Y(1.1), 760, 512, (70, 30, 90))  # quay tiep tan
        c.rect(260, Y(1.15), 760, Y(1.05), (230, 200, 255), glow=200)
        c.rect(300, Y(2.7), 720, Y(1.6), (20, 10, 30), outline=(255, 80, 220), width=5)
        c.text(F, "pop", (320, Y(2.65), 700, Y(2.3)), "30分 ¥390〜", (255, 240, 120), glow=255)
        c.text(F, "gothic_bold", (320, Y(2.25), 700, Y(1.95)), "フリータイム", (255, 255, 255), glow=200)
        c.text(F, "latin_cond", (320, Y(1.95), 700, Y(1.65)), "FREE DRINK", (120, 230, 255), glow=220)
        for x in (60, 820):
            c.rect(x, Y(2.6), x + 150, Y(1.4), (90, 40, 120))
            c.ellipse(x + 30, Y(2.4), x + 120, Y(1.6), (255, 120, 220), glow=180)
        c.line([(0, Y(2.92)), (1024, Y(2.92))], (120, 220, 255), 5, glow=255)
    elif key == "konbini":
        c.rect(0, 0, 1024, 512, (244, 246, 246))
        c.rect(0, Y(2.95), 1024, Y(2.75), (40, 150, 90), glow=60)
        c.rect(0, Y(2.75), 1024, Y(2.68), (250, 140, 40), glow=60)
        for x in range(10, 520, 102):  # tu lanh cua kinh
            c.rect(x, Y(2.6), x + 96, 512, (180, 190, 200))
            c.rect(x + 6, Y(2.52), x + 90, Y(0.15), (210, 230, 245), glow=90)
            for r in range(5):
                z = 0.3 + r * 0.45
                c.rect(x + 8, Y(z), x + 88, Y(z) + 3, (160, 170, 180))
                for bx in range(x + 10, x + 84, 12):
                    cc = vivid(rng)
                    c.rect(bx, Y(z) - 30, bx + 9, Y(z) - 1, cc)
        shelves(c, rng, 530, 1014, 0.1, 1.9, 5)
        c.text(F, "ud_bold", (560, Y(2.6), 1000, Y(2.15)), "おにぎり・お弁当", (40, 120, 80))
    elif key == "izakaya":
        c.rect(0, 0, 1024, 512, (70, 44, 28))
        for x in range(0, 1024, 40):
            c.rect(x, 0, x + 38, 512, (82, 52, 32))
        names = ["焼鳥", "刺身", "枝豆", "唐揚", "生ビール", "日本酒", "冷奴", "焼酎", "ハイボール"]
        for i, x in enumerate(range(20, 1000, 110)):
            c.rect(x, Y(2.8), x + 90, Y(1.7), (236, 224, 196))
            c.vtext(F, "brush", (x + 8, Y(2.75), x + 82, Y(1.75)), names[i % len(names)], (24, 16, 10))
        for x in range(80, 1000, 220):  # long den do
            c.ellipse(x - 34, Y(1.55), x + 34, Y(1.05), (220, 40, 30), glow=230)
            c.text(F, "brush", (x - 20, Y(1.5), x + 20, Y(1.1)), "酒", (20, 10, 10))
        for x in range(20, 1000, 30):  # chai ruou
            c.rect(x, Y(0.95), x + 18, Y(0.62), (30, 70 + int(rng.integers(0, 60)), 40))
        c.rect(0, Y(0.62), 1024, Y(0.58), (40, 26, 16))
    elif key == "sweets":
        c.rect(0, 0, 1024, 512, (252, 220, 228))
        c.rect(0, Y(1.0), 1024, 512, (250, 240, 236))
        c.rect(40, Y(2.8), 984, Y(1.55), (255, 248, 250), outline=(240, 120, 160), width=6)
        for i, x in enumerate(range(70, 960, 150)):  # anh crepe
            cc = vivid(rng)
            c.poly([(x, Y(2.6)), (x + 100, Y(2.6)), (x + 50, Y(1.9))], (232, 196, 140))
            c.ellipse(x - 6, Y(2.75), x + 106, Y(2.5), cc)
            c.text(F, "round_bold", (x - 10, Y(1.88), x + 112, Y(1.62)), f"¥{int(rng.integers(5, 9)) * 100}", (220, 60, 110))
        c.text(F, "round_bold", (300, Y(2.98), 724, Y(2.82)), "クレープ", (230, 80, 130), glow=200)
        ceiling_lights(c)
    elif key == "books":
        c.rect(0, 0, 1024, 512, (230, 224, 210))
        for x0 in (10, 520):
            for r in range(6):
                z = 0.15 + r * 0.38
                c.rect(x0, Y(z), x0 + 494, Y(z) + 5, (150, 120, 90))
                x = x0 + 4
                while x < x0 + 488:
                    w = float(rng.uniform(5, 12))
                    hh = float(rng.uniform(0.22, 0.33)) * PX
                    c.rect(x, Y(z) - hh, x + w, Y(z), col(rng, 30, 220))
                    x += w + 0.6
        for i, (x, t) in enumerate(((80, "文庫"), (420, "新刊"), (760, "コミック"))):
            c.rect(x, Y(2.9), x + 200, Y(2.62), (30, 80, 160), glow=60)
            c.text(F, "mincho_heavy" if i < 2 else "gothic_black", (x + 10, Y(2.88), x + 190, Y(2.64)), t, (255, 255, 255), glow=200)
    elif key == "sushi":
        c.rect(0, 0, 1024, 512, (214, 190, 150))
        c.rect(0, Y(1.0), 1024, 512, (150, 110, 70))
        c.rect(0, Y(1.0), 1024, Y(0.88), (180, 184, 188))  # bang chuyen
        for x in range(10, 1010, 56):
            c.ellipse(x, Y(1.02), x + 44, Y(0.92), (240, 240, 236) if rng.random() < 0.6 else (220, 60, 40))
        names = ["まぐろ", "サーモン", "えび", "いか", "たまご", "うに", "いくら", "あなご"]
        for i, x in enumerate(range(30, 1000, 124)):
            c.rect(x, Y(2.7), x + 104, Y(1.6), (246, 240, 224), outline=(60, 40, 20), width=3)
            c.vtext(F, "mincho_heavy", (x + 14, Y(2.62), x + 90, Y(1.9)), names[i % len(names)], (20, 20, 20))
            c.text(F, "latin_cond", (x + 10, Y(1.88), x + 94, Y(1.64)), f"{int(rng.integers(1, 5)) * 110}円", (180, 20, 20))
        ceiling_lights(c)
    elif key == "phone":
        c.rect(0, 0, 1024, 512, (246, 248, 250))
        for i, x in enumerate(range(40, 1000, 240)):
            c.rect(x, Y(2.75), x + 180, Y(1.5), col(rng, 60, 200), glow=110)
            c.rect(x + 50, Y(2.6), x + 130, Y(1.7), (30, 30, 34), radius=12)
            c.rect(x + 56, Y(2.55), x + 124, Y(1.78), vivid(rng), glow=200, radius=8)
        c.rect(0, Y(0.95), 1024, Y(0.88), (220, 222, 226))
        c.text(F, "ud_bold", (300, Y(2.97), 724, Y(2.8)), "修理・機種変更", (40, 90, 200))
        ceiling_lights(c)
    elif key == "zakka":
        c.rect(0, 0, 1024, 512, (250, 246, 236))
        shelves(c, rng, 10, 1014, 0.1, 2.2, 7, lip=(250, 220, 60))
        pop_band(c, F, rng, 20, 1004, 2.35, ["100円", "キッチン", "文具", "おもちゃ"], bg=(240, 70, 140), role="pop")
        ceiling_lights(c)
    else:  # cosme
        c.rect(0, 0, 1024, 512, (250, 238, 240))
        for x in range(30, 1000, 200):
            c.rect(x, Y(2.6), x + 160, Y(1.2), (255, 255, 255), outline=(230, 190, 200), width=4)
            c.ellipse(x + 30, Y(2.5), x + 130, Y(1.95), (230, 236, 240), glow=170)
            for r in range(3):
                for k in range(7):
                    c.rect(x + 12 + k * 20, Y(1.8 - r * 0.18), x + 26 + k * 20, Y(1.68 - r * 0.18), vivid(rng))
        c.text(F, "mincho_deco", (360, Y(2.95), 664, Y(2.75)), "COSMETICS", (190, 120, 140))
        ceiling_lights(c)
    return c


def draw_fore(kind, F, rng):
    """Lop ke/ban phia truoc (6 m x 1,5 m), nen den tuyet doi = trong suot (shader bo diem toi)."""
    c = Cell(1024, 256, (0, 0, 0))
    P = 256 / 1.5

    def YF(m):
        return 256 - m * P

    def gondola(x0, x1, h, prod=True):
        c.rect(x0, YF(h), x1, 256, (196, 198, 200))
        if prod:
            for r in range(int(h / 0.32)):
                z = 0.12 + r * 0.32
                x = x0 + 4
                while x < x1 - 6:
                    w = float(rng.uniform(8, 22))
                    c.rect(x, YF(z + 0.22), min(x1 - 4, x + w), YF(z), vivid(rng))
                    x += w + 2
        c.rect(x0, YF(h), x1, YF(h) + 6, (240, 240, 236))

    if kind in ("drug", "konbini", "zakka", "cosme"):
        for x in (60, 420, 780):
            gondola(x, x + 220, 1.35)
        if kind == "drug":
            for x in (330, 700):
                c.rect(x, YF(0.9), x + 60, 256, (250, 210, 40))
                c.text(F, "gothic_heavy", (x + 4, YF(0.88), x + 56, YF(0.55)), "特価", (210, 30, 30))
    elif kind in ("apparel",):
        for x in (40, 560):
            c.rect(x, YF(0.8), x + 360, YF(0.72), (110, 80, 54))
            c.rect(x + 20, YF(0.72), x + 34, 256, (90, 64, 42))
            c.rect(x + 326, YF(0.72), x + 340, 256, (90, 64, 42))
            for k in range(9):
                cc = col(rng, 50, 210)
                c.rect(x + 10 + k * 38, YF(0.92), x + 44 + k * 38, YF(0.8), cc)
        c.rect(430, YF(1.45), 520, YF(0.9), (60, 60, 64))
        for k in range(6):
            c.rect(426 + k * 2, YF(1.4) + k * 18, 524 - k * 2, YF(1.4) + k * 18 + 16, col(rng, 60, 220))
    elif kind == "shoes":
        for x in (80, 600):
            c.rect(x, YF(0.45), x + 340, 256, (230, 230, 226))
            for k in range(6):
                xx = x + 14 + k * 54
                c.poly([(xx, YF(0.47)), (xx + 46, YF(0.47)), (xx + 46, YF(0.55)), (xx + 24, YF(0.68)), (xx, YF(0.62))], vivid(rng))
    elif kind in ("cafe", "sweets"):
        for x in (90, 470, 820):
            c.rect(x, YF(0.74), x + 130, YF(0.7), (150, 110, 70) if kind == "cafe" else (250, 250, 250))
            c.rect(x + 60, YF(0.7), x + 70, 256, (60, 50, 40))
            for sx in (x - 40, x + 150):
                c.rect(sx, YF(0.46), sx + 36, YF(0.42), (90, 64, 42))
                c.rect(sx + 4, YF(0.95), sx + 8, 256, (70, 50, 34))
                c.rect(sx + 28, YF(0.95), sx + 32, 256, (70, 50, 34))
    elif kind in ("ramen", "gyudon", "sushi", "izakaya"):
        c.rect(0, YF(1.05), 1024, YF(0.98), (196, 160, 110) if kind != "gyudon" else (240, 120, 30))
        c.rect(0, YF(0.98), 1024, 256, (110, 76, 46) if kind != "gyudon" else (200, 96, 30))
        for x in range(40, 1000, 110):  # ghe dau
            c.ellipse(x, YF(0.72), x + 48, YF(0.64), (170, 30, 30) if kind == "ramen" else (60, 40, 30))
            c.rect(x + 20, YF(0.66), x + 28, 256, (120, 120, 124))
    elif kind == "game":
        for x in (40, 380, 720):
            c.rect(x, YF(1.45), x + 260, 256, vivid(rng))
            c.rect(x + 20, YF(1.3), x + 240, YF(0.55), (50, 60, 80))
            for k in range(8):
                px = x + 30 + float(rng.uniform(0, 180))
                c.ellipse(px, YF(0.75), px + 34, YF(0.55), vivid(rng))
    elif kind == "karaoke":
        for x in (120, 760):
            c.rect(x, YF(0.45), x + 160, YF(0.38), (120, 60, 160))
            c.rect(x + 10, YF(0.38), x + 150, 256, (80, 40, 110))
    elif kind == "books":
        for x in (60, 430, 800):
            c.rect(x, YF(0.85), x + 200, 256, (140, 110, 80))
            xx = x + 6
            while xx < x + 194:
                w = float(rng.uniform(20, 34))
                c.rect(xx, YF(0.95), xx + w - 3, YF(0.85), col(rng, 40, 230))
                xx += w
    else:  # phone
        for x in (100, 480, 840):
            c.rect(x, YF(0.92), x + 160, YF(0.86), (240, 240, 242))
            c.rect(x + 74, YF(0.86), x + 86, 256, (200, 200, 204))
            for k in range(4):
                c.rect(x + 12 + k * 38, YF(0.99), x + 34 + k * 38, YF(0.92), (30, 30, 34))
    return c


# ------------------------------------------------------------------------------------------------ do pho
def draw_nobori(F, rng, text, bg, fg, role):
    c = Cell(128, 512, bg)
    c.rect(0, 0, 128, 40, shade(bg, 0.75))
    c.rect(0, 472, 128, 512, shade(bg, 0.75))
    for y in range(52, 470, 26):  # khuyen treo o mep trai
        c.ellipse(4, y, 14, y + 10, (240, 240, 240))
    c.vtext(F, role, (18, 56, 120, 460), text, fg, pad=0.04)
    return c


def draw_aboard(F, rng, kind, name):
    """Bang A-board: bang phan den hoac bang in mau, menu hu cau."""
    chalk = kind in ("cafe", "izakaya", "ramen", "sushi")
    bg = (34, 40, 36) if chalk else (250, 248, 240)
    c = Cell(256, 384, bg)
    c.rect(0, 0, 256, 384, None, outline=(120, 86, 50) if chalk else (60, 60, 60), width=10)
    fg = (240, 236, 220) if chalk else (30, 30, 30)
    c.text(F, "brush" if chalk else "gothic_black", (18, 16, 238, 70), name.split(" ")[-1][:6], fg)
    items = {"cafe": ["ブレンド 450", "カフェラテ 500", "ケーキセット 900"], "ramen": ["醤油 780", "味噌 850", "餃子 350"],
             "izakaya": ["生ビール 390", "焼鳥 5本 680", "お通し なし"], "sushi": ["ランチ 1100", "まぐろ 2貫 220", "茶碗蒸し 300"],
             "gyudon": ["牛丼 並 430", "定食 680", "持ち帰りOK"], "karaoke": ["30分 390円", "フリータイム", "学割あり"],
             "sweets": ["いちご 580", "チョコバナナ 550", "抹茶 600"]}.get(kind, ["本日のおすすめ", "SALE 30%OFF", "免税 TAX FREE"])
    for k, it in enumerate(items):
        yy = 92 + k * 62
        c.text(F, "round_soft" if chalk else "gothic_bold", (18, yy, 238, yy + 50), it,
               [(240, 236, 220), (250, 210, 110), (150, 220, 250)][k] if chalk else [(20, 20, 20), (200, 30, 30), (30, 80, 170)][k])
    if chalk:
        c.ellipse(170, 290, 236, 356, (230, 170, 80))
    else:
        c.rect(20, 290, 236, 360, (230, 40, 40))
        c.text(F, "gothic_heavy", (28, 296, 228, 354), "おすすめ!", (255, 255, 255))
    return c


def draw_decal(F, rng, i):
    c = Cell(256, 256, (0, 0, 0))
    if i == 0:
        c.rect(8, 8, 248, 248, (230, 30, 40))
        c.text(F, "latin_black", (20, 40, 236, 160), "SALE", (255, 255, 255))
        c.text(F, "gothic_heavy", (20, 160, 236, 230), "最大50%OFF", (255, 240, 100))
    elif i == 1:
        c.ellipse(10, 10, 246, 246, (250, 250, 250))
        c.text(F, "gothic_black", (40, 50, 216, 140), "営業中", (210, 30, 30))
        c.text(F, "latin_cond", (40, 140, 216, 210), "OPEN", (30, 30, 30))
    elif i == 2:
        c.rect(8, 8, 248, 248, (250, 250, 250))
        c.rect(8, 8, 248, 90, (30, 90, 170))
        c.text(F, "latin_black", (20, 16, 236, 84), "TAX FREE", (255, 255, 255))
        c.text(F, "ud_bold", (20, 110, 236, 200), "免税", (30, 90, 170))
    elif i == 3:
        c.rect(8, 8, 248, 248, (250, 220, 40))
        c.text(F, "pop", (20, 30, 236, 130), "新商品", (220, 30, 30))
        c.text(F, "latin_cond", (20, 140, 236, 220), "NEW ARRIVAL", (30, 30, 30))
    elif i == 4:
        c.rect(8, 8, 248, 248, (250, 248, 240))
        for k in range(4):
            c.ellipse(20 + (k % 2) * 116, 20 + (k // 2) * 110, 120 + (k % 2) * 116, 110 + (k // 2) * 110, vivid(rng))
        c.rect(8, 214, 248, 248, (30, 30, 30))
        c.text(F, "gothic_bold", (16, 218, 240, 246), "おすすめメニュー", (255, 255, 255))
    elif i == 5:
        c.rect(8, 8, 248, 248, (30, 30, 34))
        c.text(F, "latin_script", (20, 40, 236, 150), "Welcome", (250, 230, 180))
        c.text(F, "round_soft", (20, 150, 236, 220), "いらっしゃいませ", (250, 250, 250))
    elif i == 6:
        c.rect(8, 8, 248, 248, (250, 250, 250))
        c.text(F, "ud_bold", (20, 30, 236, 110), "Cards OK", (30, 30, 30))
        for k in range(4):
            c.rect(24 + k * 54, 130, 70 + k * 54, 170, vivid(rng), radius=6)
        c.text(F, "ud_bold", (20, 180, 236, 230), "電子マネー", (60, 60, 60))
    elif i == 7:
        c.rect(8, 8, 248, 248, (220, 40, 120))
        c.text(F, "pop", (20, 30, 236, 120), "学割", (255, 255, 255))
        c.text(F, "gothic_heavy", (20, 130, 236, 220), "20%OFF", (255, 250, 120))
    elif i == 8:
        c.rect(8, 8, 248, 248, (255, 255, 255))
        c.text(F, "gothic_black", (20, 30, 236, 110), "スタッフ募集", (30, 120, 60))
        c.text(F, "gothic_bold", (20, 120, 236, 170), "時給1300円〜", (200, 30, 30))
        c.text(F, "gothic_bold", (20, 180, 236, 230), "未経験OK", (30, 30, 30))
    elif i == 9:
        c.rect(8, 8, 248, 248, (20, 20, 20))
        c.text(F, "dot", (20, 40, 236, 130), "24H", (255, 80, 60))
        c.text(F, "dot", (20, 140, 236, 220), "OPEN", (80, 255, 120))
    elif i == 10:
        c.rect(8, 8, 248, 248, (250, 250, 250))
        c.text(F, "mincho_heavy", (20, 30, 236, 140), "本日", (30, 30, 30))
        c.text(F, "mincho_heavy", (20, 140, 236, 230), "特売日", (200, 20, 20))
    else:
        c.rect(8, 8, 248, 248, (40, 130, 220))
        c.text(F, "round_bold", (20, 30, 236, 130), "Wi-Fi", (255, 255, 255))
        c.text(F, "ud_bold", (20, 140, 236, 220), "FREE", (255, 255, 255))
    return c


# Bien ten cua hang tren tang tret (hu cau): 2 kieu cho moi loai cua hang.
# (nen, chu, mau nhan, vai tro font, hop den?) - tranh to hop mau / bo cuc cua chuoi cua hang that
FASCIA_STYLE = {
    "drug": [((24, 84, 168), (255, 255, 255), (250, 214, 40), "gothic_black", True),
             ((250, 250, 248), (24, 84, 168), (230, 40, 40), "ud_bold", True)],
    "apparel": [((16, 16, 18), (244, 242, 236), None, "latin_black", False),
                ((118, 32, 42), (250, 240, 220), (240, 200, 120), "mincho_heavy", False)],
    "shoes": [((246, 246, 244), (20, 20, 22), (220, 40, 40), "latin_black", True),
              ((22, 22, 24), (250, 200, 40), None, "latin_cond", True)],
    "cafe": [((34, 62, 48), (240, 230, 200), None, "latin_script", False),
             ((92, 62, 40), (250, 240, 220), (220, 180, 110), "mincho_deco", False)],
    "ramen": [((22, 20, 20), (250, 250, 250), (200, 30, 30), "brush", False),
              ((196, 32, 28), (255, 255, 255), (250, 214, 60), "brush_pop", True)],
    "gyudon": [((150, 24, 22), (255, 230, 130), None, "gothic_heavy", True),
               ((250, 248, 240), (150, 24, 22), (40, 40, 40), "gothic_black", True)],
    "game": [((22, 12, 44), (90, 236, 255), (255, 70, 200), "reggae", True),
             ((12, 12, 14), (255, 222, 50), (60, 200, 255), "dot", True)],
    "karaoke": [((62, 14, 92), (255, 240, 120), (255, 90, 200), "pop", True),
                ((12, 12, 14), (255, 96, 200), (120, 220, 255), "rock", True)],
    "konbini": [((250, 250, 250), (96, 44, 146), (240, 190, 30), "round_bold", True),
                ((250, 250, 250), (20, 128, 140), (236, 90, 150), "round_bold", True)],
    "izakaya": [((62, 42, 26), (250, 240, 220), (200, 40, 30), "brush", False),
                ((22, 22, 22), (250, 204, 120), (200, 40, 30), "mincho_heavy", False)],
    "sweets": [((248, 188, 208), (255, 255, 255), (240, 120, 160), "round_bold", True),
               ((255, 250, 240), (230, 90, 140), (250, 200, 60), "latin_script", True)],
    "books": [((30, 62, 140), (255, 255, 255), None, "mincho_heavy", True),
              ((246, 246, 242), (30, 62, 140), (200, 40, 40), "mincho_heavy", True)],
    "sushi": [((22, 32, 72), (255, 255, 255), (200, 30, 30), "brush", True),
              ((240, 234, 218), (22, 32, 72), (200, 30, 30), "mincho_heavy", False)],
    "phone": [((250, 250, 250), (20, 150, 200), (20, 150, 200), "gothic_bold", True),
              ((20, 150, 200), (255, 255, 255), None, "ud_bold", True)],
    "zakka": [((250, 212, 40), (200, 30, 30), None, "pop", True),
              ((250, 250, 250), (40, 120, 70), (250, 200, 40), "round_bold", True)],
    "cosme": [((250, 244, 244), (200, 80, 120), (220, 180, 120), "mincho_deco", True),
              ((30, 30, 32), (240, 200, 210), None, "latin_cond", True)],
}


LATIN_FALLBACK = {"latin_black": "gothic_black", "latin_cond": "ud_bold", "latin_script": "mincho_deco"}


def safe_role(role, text):
    """Font Latin khong co chu Nhat: chu co kana/kanji thi doi sang font Nhat cung tinh than."""
    if role in LATIN_FALLBACK and any(ord(ch) > 0x2FF for ch in text):
        return LATIN_FALLBACK[role]
    return role


def draw_fascia(F, rng, kind, v):
    """Bien ngang 512 x 128 (4:1) mang ten cua hang hu cau; hop den thi ca mat bien phat sang."""
    bg, fg, acc, role, light = FASCIA_STYLE[kind][v]
    name = SHOP_NAMES[kind][v]
    c = Cell(512, 128, bg, 120 if light else 0)
    if acc is not None:
        if kind == "konbini":
            # dai mau ngang hai lop (khong giong chuoi that nao)
            c.rect(0, 92, 512, 104, acc, glow=150 if light else None)
            c.rect(0, 108, 512, 120, fg, glow=150 if light else None)
        elif kind in ("ramen", "izakaya", "sushi"):
            c.ellipse(14, 18, 106, 110, acc, glow=150 if light else None)
            c.text(F, "brush", (24, 26, 96, 102), {"ramen": "麺", "izakaya": "酒", "sushi": "鮨"}[kind], fg)
        else:
            c.rect(0, 114, 512, 128, acc, glow=150 if light else None)
    x0 = 120 if kind in ("ramen", "izakaya", "sushi") and acc is not None else 22
    c.text(F, safe_role(role, name), (x0, 14, 490, 100 if kind == "konbini" else 108), name, fg,
           glow=235 if light else 25)
    c.rect(0, 0, 512, 128, None, outline=shade(bg, 0.7), width=3)
    c.weather(rng, 0.22 if not light else 0.14)
    return c


def draw_sode(F, rng, kind, word):
    """Bien vay nho (袖看板) 256 x 256 nho ra vuong goc mat tien o tang tret: hop den, chu doc."""
    bg, fg, acc, role, light = FASCIA_STYLE[kind][0]
    c = Cell(256, 256, bg, 130)
    c.rect(6, 6, 250, 250, None, outline=acc or shade(bg, 0.6), width=8)
    if len(word) <= 3:
        c.vtext(F, role if role not in ("latin_black", "latin_cond", "latin_script") else "gothic_black",
                (40, 18, 216, 238), word, fg, glow=240)
    else:
        c.text(F, "gothic_black", (20, 30, 236, 120), word[:len(word) // 2], fg, glow=240)
        c.text(F, "gothic_black", (20, 136, 236, 226), word[len(word) // 2:], fg, glow=240)
    c.weather(rng, 0.16)
    return c


def draw_subsign(F, rng, i):
    txt = ["営業時間 11:00〜23:00", "OPEN 10:00 - 22:00", "年中無休", "TEL 03-0000-0000", "ランチ 11:00〜15:00",
           "深夜2時まで営業"][i]
    bg = [(30, 30, 30), (250, 250, 250), (200, 30, 30), (250, 250, 250), (30, 70, 140), (20, 20, 20)][i]
    fg = (30, 30, 30) if sum(bg) > 600 else (250, 250, 250)
    c = Cell(512, 64, bg)
    c.text(F, "ud_bold", (16, 6, 496, 58), txt, fg, glow=160)
    return c


def draw_book_main(F):
    c = Cell(1024, 192, (246, 246, 242))
    c.rect(0, 0, 1024, 192, None, outline=(40, 80, 160), width=8)
    c.text(F, "mincho_heavy", (40, 18, 760, 150), "青葉堂書店", (30, 70, 160), glow=200)
    c.text(F, "latin_cond", (40, 148, 760, 184), "AOBADO BOOKS  since 1951", (30, 70, 160), glow=150)
    c.rect(790, 24, 1000, 168, (30, 70, 160), glow=80)
    c.text(F, "ud_bold", (800, 34, 990, 100), "地下1階〜", (255, 255, 255), glow=200)
    c.text(F, "ud_bold", (800, 100, 990, 160), "6階", (255, 255, 255), glow=200)
    return c


def draw_book_band(F, i):
    rows = [("2F", "コミック・ライトノベル"), ("3F", "文芸・ビジネス書"), ("4F", "雑誌・写真集"), ("5F", "語学・地図・旅行")]
    fl, t = rows[i]
    c = Cell(1024, 80, (30, 70, 160))
    c.rect(0, 0, 140, 80, (250, 250, 250))
    c.text(F, "latin_black", (8, 6, 132, 74), fl, (30, 70, 160), glow=180)
    c.text(F, "gothic_bold", (160, 8, 1010, 72), t, (255, 255, 255), glow=200)
    return c


def draw_book_directory(F):
    c = Cell(192, 512, (250, 250, 248))
    rows = ["6F 学参", "5F 語学", "4F 雑誌", "3F 文芸", "2F コミック", "1F 新刊", "B1 文具"]
    h = 512 / len(rows)
    for k, t in enumerate(rows):
        y0 = k * h
        c.rect(4, y0 + 3, 188, y0 + h - 3, (30, 70, 160) if k % 2 == 0 else (60, 110, 190), glow=100)
        c.text(F, "ud_bold", (10, y0 + 8, 182, y0 + h - 8), t, (255, 255, 255), glow=220)
    return c


def draw_ped_only(F):
    """Bien 'duong danh cho nguoi di bo' (kieu bien quy dinh cua Nhat: tron xanh, hinh nguoi trang)."""
    c = Cell(256, 256, (0, 0, 0))
    c.ellipse(4, 4, 252, 252, (250, 250, 250))
    c.ellipse(14, 14, 242, 242, (20, 80, 170))
    for dx, s in ((-36, 0.9), (30, 1.0)):  # nguoi lon va tre em
        cx = 128 + dx
        c.ellipse(cx - 14 * s, 54, cx + 14 * s, 82 * s + 4, (250, 250, 250))
        c.poly([(cx - 16 * s, 92), (cx + 16 * s, 92), (cx + 22 * s, 160), (cx + 10 * s, 160), (cx + 18 * s, 210),
                (cx + 4 * s, 210), (cx, 168), (cx - 4 * s, 210), (cx - 18 * s, 210), (cx - 10 * s, 160), (cx - 22 * s, 160)],
               (250, 250, 250))
    return c


def draw_no_entry(F):
    c = Cell(256, 256, (0, 0, 0))
    c.ellipse(4, 4, 252, 252, (250, 250, 250))
    c.ellipse(12, 12, 244, 244, (210, 30, 30))
    c.rect(44, 108, 212, 148, (250, 250, 250))
    return c


def draw_aux_plate(F):
    c = Cell(256, 128, (250, 250, 250))
    c.rect(0, 0, 256, 128, None, outline=(30, 30, 30), width=5)
    c.text(F, "ud_bold", (14, 10, 242, 62), "歩行者用道路", (30, 30, 30))
    c.text(F, "ud_bold", (14, 64, 242, 118), "11 - 翌5", (30, 30, 30))
    return c


def draw_pole_plate(F):
    c = Cell(64, 256, (250, 250, 250))
    c.rect(0, 0, 64, 70, (30, 80, 160))
    c.text(F, "ud_bold", (4, 6, 60, 64), "渋", (255, 255, 255))
    c.vtext(F, "ud_bold", (6, 80, 58, 250), "宇田川12", (30, 30, 30))
    return c


def draw_transformer_plate(F):
    c = Cell(256, 128, (250, 210, 30))
    c.rect(0, 0, 256, 128, None, outline=(30, 30, 30), width=6)
    c.poly([(30, 100), (64, 30), (98, 100)], (30, 30, 30))
    c.text(F, "gothic_heavy", (110, 14, 246, 66), "危険", (30, 30, 30))
    c.text(F, "gothic_bold", (110, 70, 246, 116), "高電圧", (30, 30, 30))
    return c


def draw_no_bike(F):
    c = Cell(256, 128, (250, 250, 250))
    c.rect(0, 0, 256, 128, None, outline=(200, 30, 30), width=6)
    c.text(F, "ud_bold", (14, 10, 242, 66), "駐輪禁止", (200, 30, 30))
    c.text(F, "ud_bold", (14, 70, 242, 118), "撤去します 渋谷区", (40, 40, 40))
    return c


def draw_map_board(F, rng):
    """Bang huong dan khu pho (an nai ban): so do pho cong cong, ten cua hang hu cau, dau 'Vi tri hien tai'."""
    c = Cell(1024, 512, (244, 242, 236))
    c.rect(0, 0, 1024, 64, (30, 70, 140), glow=60)
    c.text(F, "ud_bold", (20, 8, 700, 58), "渋谷センター街 案内図", (255, 255, 255), glow=200)
    c.text(F, "latin_cond", (700, 12, 1004, 56), "AREA GUIDE MAP", (255, 255, 255), glow=150)
    c.rect(20, 80, 700, 492, (220, 226, 222))
    # pho chinh cong nhe va cac ngo
    pts = [(60, 440), (200, 380), (330, 330), (470, 270), (600, 200), (680, 130)]
    c.line(pts, (250, 250, 250), 44)
    c.line(pts, (240, 180, 160), 18)
    for a, b in (((200, 380), (160, 110)), ((470, 270), (420, 470)), ((330, 330), (560, 470)), ((600, 200), (420, 100))):
        c.line([a, b], (250, 250, 250), 22)
    for k in range(26):  # khoi nha
        x, y = float(rng.uniform(40, 660)), float(rng.uniform(96, 470))
        c.rect(x, y, x + float(rng.uniform(30, 70)), y + float(rng.uniform(20, 50)), (196, 204, 200))
    for k, (x, y) in enumerate(pts[:-1]):
        c.ellipse(x - 14, y - 34, x + 14, y - 6, (220, 60, 40))
        c.text(F, "latin_black", (x - 12, y - 32, x + 12, y - 8), str(k + 1), (255, 255, 255))
    c.ellipse(46, 424, 78, 456, (230, 30, 30), glow=120)
    c.text(F, "ud_bold", (84, 430, 250, 470), "現在地", (230, 30, 30))
    names = ["① 青葉堂書店", "② 麺屋 いぶき", "③ カラオケ ステラ", "④ ドラッグ あおば", "⑤ 古着屋 ネオン", "交番 / 公衆トイレ",
             "宇田川町方面 →", "井の頭通り →"]
    for k, t in enumerate(names):
        c.text(F, "ud_bold", (720, 90 + k * 50, 1004, 132 + k * 50), t, (30, 30, 30))
    c.rect(720, 494 - 4, 1004, 494, (30, 70, 140))
    return c


def draw_awning(rng, i):
    cols = [((200, 40, 40), (245, 245, 240)), ((40, 90, 60), (240, 236, 220)), ((30, 50, 110), (240, 240, 240)),
            ((236, 140, 30), (60, 40, 30))][i]
    c = Cell(256, 256, cols[0])
    for x in range(0, 256, 64):
        c.rect(x + 32, 0, x + 64, 256, cols[1])
    c.rect(0, 220, 256, 256, shade(cols[0], 0.7))
    return c


def make_cg_shop(out_dir, F, seed=7011):
    rng = np.random.default_rng(seed)
    W = 4096
    atlas = Image.new("RGB", (W, W), (0, 0, 0))
    emi = Image.new("L", (W, W), 0)
    meta = {"kinds": [k for k, _, _, _ in CG_KINDS], "kind_light": [list(c) + [g] for _, _, c, g in CG_KINDS],
            "interiors": [], "fore": [], "nobori": [], "aboard": [], "subsign": [], "decals": [], "awning": []}

    def R(x, y, w, h):
        return [x / W, y / W, w / W, h / W]

    for i, (kind, _, _, _) in enumerate(CG_KINDS):
        x, y = (i % 4) * 1024, (i // 4) * 512
        cell = draw_interior(kind, F, rng)
        cell.photo_finish(rng, floor_dark=0.7 if kind in ("game", "karaoke", "izakaya") else 0.82)
        cell.paste_into(atlas, emi, x, y)
        meta["interiors"].append(R(x, y, 1024, 512))
        # lop ke phia truoc: ve o 1024 x 256 roi thu ve 512 x 128 (nhin qua kinh o xa 1,8 m, du net)
        x2, y2 = (i % 4) * 512, 2048 + (i // 4) * 128
        draw_fore(kind, F, rng).paste_into(atlas, emi, x2, y2, (512, 128))
        meta["fore"].append(R(x2, y2, 512, 128))
    # bien ten cua hang (2 kieu / loai) o x 2048-4096, y 2048-3072; bien vay nho o x 0-2048, y 2560-3072
    meta["fascia"] = []
    for i, (kind, _, _, _) in enumerate(CG_KINDS):
        for v in range(2):
            j = i * 2 + v
            x, y = 2048 + (j % 4) * 512, 2048 + (j // 4) * 128
            draw_fascia(F, rng, kind, v).paste_into(atlas, emi, x, y)
            meta["fascia"].append({"rect": R(x, y, 512, 128), "kind": kind, "lit": bool(FASCIA_STYLE[kind][v][4]),
                                   "name": SHOP_NAMES[kind][v]})
    meta["sode"] = []
    for i, (kind, word, _, _) in enumerate(CG_KINDS):
        x, y = (i % 8) * 256, 2560 + (i // 8) * 256
        draw_sode(F, rng, kind, word).paste_into(atlas, emi, x, y)
        meta["sode"].append(R(x, y, 256, 256))
    meta["kind_place"] = {k: list(v) for k, v in KIND_PLACE.items()}

    nob = [("営業中", (200, 30, 30), (255, 255, 255), "brush"), ("ラーメン", (240, 200, 30), (180, 20, 10), "brush_pop"),
           ("セール", (220, 30, 60), (255, 250, 120), "gothic_heavy"), ("クレープ", (250, 160, 190), (255, 255, 255), "round_bold"),
           ("生ビール", (30, 60, 150), (255, 255, 255), "brush"), ("カラオケ", (120, 40, 160), (255, 240, 120), "pop"),
           ("免税店", (30, 120, 70), (255, 255, 255), "ud_bold"), ("焼鳥", (30, 30, 30), (240, 60, 40), "brush")]
    for i, (t, bg, fg, role) in enumerate(nob):
        draw_nobori(F, rng, t, bg, fg, role).paste_into(atlas, emi, i * 128, 3072)
        meta["nobori"].append({"rect": R(i * 128, 3072, 128, 512), "text": t})
    ab_kinds = ["cafe", "ramen", "izakaya", "karaoke", "drug", "sweets"]
    for i, k in enumerate(ab_kinds):
        draw_aboard(F, rng, k, SHOP_NAMES[k][0]).paste_into(atlas, emi, 1024 + i * 256, 3072)
        meta["aboard"].append({"rect": R(1024 + i * 256, 3072, 256, 384), "kind": k})
    for i in range(6):
        x, y = 1024 + (i % 3) * 512, 3456 + (i // 3) * 64
        draw_subsign(F, rng, i).paste_into(atlas, emi, x, y)
        meta["subsign"].append(R(x, y, 512, 64))
    for i in range(12):
        x, y = 2560 + (i % 6) * 256, 3072 + (i // 6) * 256
        draw_decal(F, rng, i).paste_into(atlas, emi, x, y)
        meta["decals"].append(R(x, y, 256, 256))

    draw_book_main(F).paste_into(atlas, emi, 0, 3584)
    meta["book_main"] = R(0, 3584, 1024, 192)
    meta["book_band"] = []
    for i in range(4):
        draw_book_band(F, i).paste_into(atlas, emi, 0, 3776 + i * 80)
        meta["book_band"].append(R(0, 3776 + i * 80, 1024, 80))
    draw_book_directory(F).paste_into(atlas, emi, 1024, 3584)
    meta["book_dir"] = R(1024, 3584, 192, 512)
    draw_ped_only(F).paste_into(atlas, emi, 1216, 3584)
    meta["sign_ped"] = R(1216, 3584, 256, 256)
    draw_no_entry(F).paste_into(atlas, emi, 1216, 3840)
    meta["sign_noentry"] = R(1216, 3840, 256, 256)
    draw_aux_plate(F).paste_into(atlas, emi, 1472, 3584)
    meta["sign_aux"] = R(1472, 3584, 256, 128)
    draw_transformer_plate(F).paste_into(atlas, emi, 1472, 3712)
    meta["sign_hv"] = R(1472, 3712, 256, 128)
    draw_no_bike(F).paste_into(atlas, emi, 1472, 3840)
    meta["sign_nobike"] = R(1472, 3840, 256, 128)
    draw_pole_plate(F).paste_into(atlas, emi, 1728, 3584)
    meta["pole_plate"] = R(1728, 3584, 64, 256)
    draw_map_board(F, rng).paste_into(atlas, emi, 1792, 3584)
    meta["map_board"] = R(1792, 3584, 1024, 512)
    for i in range(4):
        draw_awning(rng, i).paste_into(atlas, emi, 2816 + i * 256, 3584)
        meta["awning"].append(R(2816 + i * 256, 3584, 256, 256))
    # o mau tron (khong phat sang), lay giua o de tranh nhoe mipmap
    swatches = {"steel": (150, 152, 156), "dark": (40, 41, 44), "concrete": (150, 146, 138), "white": (232, 232, 228),
                "black": (20, 20, 22), "yellow": (236, 196, 40), "red": (190, 36, 32), "wood": (120, 84, 52),
                "pole": (168, 166, 158), "green": (40, 110, 70), "blue": (30, 80, 160), "glass": (60, 70, 76)}
    meta["swatch"] = {}
    for k, (name, cc) in enumerate(swatches.items()):
        x, y = 2816 + (k % 8) * 128, 3840 + (k // 8) * 128
        ImageDraw.Draw(atlas).rectangle([x, y, x + 127, y + 127], fill=cc)
        meta["swatch"][name] = R(x + 48, y + 48, 32, 32)
    # rui bui nhe tren toan atlas: bien ngoai troi khong bao gio sach tuyet doi
    a = np.asarray(atlas).astype(np.float32)
    n = rng.normal(0.0, 1.6, a.shape[:2])[..., None]
    a = np.clip(a + n, 0, 255).astype(np.uint8)
    Image.fromarray(a, "RGB").save(os.path.join(out_dir, "T_CGShop_C.jpg"), quality=92, subsampling=0, optimize=True)
    emi.filter(ImageFilter.GaussianBlur(1.0)).save(os.path.join(out_dir, "T_CGShop_E.jpg"), quality=90, optimize=True)
    return meta
