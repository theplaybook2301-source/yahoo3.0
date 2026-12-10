"""Atlas poster giay dan tuong (tu ve bang code, khong thuong hieu, font OFL trong Tools/fonts).

  MapData/Textures/T_Posters_C.png  1024 x 1024, 4 cot x 2 hang, moi o 256 x 512 (poster dung 0,52 x 0,73 m)

Noi dung chung chung kieu pho Tokyo: le hoi mua he, buoi dien nhac, trien lam, giam gia, thong bao khu pho,
du lich, kich, cho phien. M_TokyoPoster chon o theo PerInstanceRandom; thot giay, nep nhan, mep rach, phai mau
nang va gio lay o vat lieu.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "Unreal", "TokyoTrip", "MapData", "Textures", "T_Posters_C.png")
FONTS = os.path.join(HERE, "fonts")
CW, CH = 256, 512


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def grad(w, h, top, bottom):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3)))
    return im


def text_c(d, y, s, f, fill, w=CW, stroke=0, sfill=None):
    bb = d.textbbox((0, 0), s, font=f, stroke_width=stroke)
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def lines(d, x0, y0, n, w, gap, col, rnd):
    for k in range(n):
        ww = w * rnd.uniform(0.55, 1.0)
        d.rounded_rectangle([x0, y0 + k * gap, x0 + ww, y0 + k * gap + 5], 2, fill=col)


def p_festival(rnd):
    im = grad(CW, CH, (18, 24, 70), (60, 20, 80))
    d = ImageDraw.Draw(im)
    for _ in range(5):  # phao hoa
        cx, cy, r = rnd.randint(30, 226), rnd.randint(40, 230), rnd.randint(30, 60)
        col = rnd.choice([(255, 200, 80), (255, 110, 150), (120, 220, 255), (255, 255, 220)])
        for k in range(28):
            a = 2 * math.pi * k / 28
            d.line([(cx + math.cos(a) * r * 0.3, cy + math.sin(a) * r * 0.3), (cx + math.cos(a) * r, cy + math.sin(a) * r)], fill=col, width=2)
    text_c(d, 250, "夏祭り", font("ShipporiMinchoB1-ExtraBold.ttf", 74), (255, 245, 230), stroke=3, sfill=(150, 30, 40))
    text_c(d, 350, "8月 土・日 18:00〜", font("ZenKakuGothicNew-Bold.ttf", 22), (255, 220, 120))
    d.rectangle([0, 440, CW, 512], fill=(150, 30, 40))
    text_c(d, 456, "盆踊り・屋台・花火", font("ZenKakuGothicNew-Bold.ttf", 24), (255, 255, 255))
    return im


def p_live(rnd):
    im = grad(CW, CH, (230, 40, 120), (255, 150, 40))
    d = ImageDraw.Draw(im)
    for k in range(-6, 12):
        d.polygon([(k * 40, 0), (k * 40 + 18, 0), (k * 40 - 182, CH), (k * 40 - 200, CH)], fill=(255, 255, 255, 40) if False else (245, 90, 130))
    text_c(d, 70, "LIVE", font("ArchivoBlack-Regular.ttf", 88), (20, 10, 40))
    text_c(d, 190, "ライブ", font("DelaGothicOne-Regular.ttf", 54), (255, 255, 255), stroke=2, sfill=(20, 10, 40))
    d.ellipse([58, 270, 198, 410], fill=(20, 10, 40))
    d.ellipse([88, 300, 168, 380], fill=(255, 220, 90))
    text_c(d, 440, "TOUR 2026  渋谷", font("ZenKakuGothicNew-Black.ttf", 22), (20, 10, 40))
    return im


def p_exhibit(rnd):
    im = Image.new("RGB", (CW, CH), (242, 234, 214))
    d = ImageDraw.Draw(im)
    d.ellipse([60, 70, 196, 206], fill=(200, 40, 35))
    for k, col in enumerate(((70, 90, 110), (40, 60, 80), (25, 35, 50))):
        base = 270 + k * 28
        pts = [(0, CH)] + [(x, base - 60 * abs(math.sin(x * 0.012 + k * 1.3)) - 20 * math.sin(x * 0.05 + k)) for x in range(0, CW + 8, 8)] + [(CW, CH)]
        d.polygon(pts, fill=col)
    text_c(d, 360, "展覧会", font("ShipporiMinchoB1-ExtraBold.ttf", 64), (242, 234, 214))
    text_c(d, 450, "浮世と山 ・ 美術館", font("ZenKakuGothicNew-Bold.ttf", 20), (242, 234, 214))
    return im


def p_sale(rnd):
    im = Image.new("RGB", (CW, CH), (255, 214, 40))
    d = ImageDraw.Draw(im)
    cx, cy = 128, 200
    pts = []
    for k in range(32):
        r = 120 if k % 2 == 0 else 92
        a = 2 * math.pi * k / 32
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=(225, 30, 30))
    text_c(d, 145, "SALE", font("ArchivoBlack-Regular.ttf", 60), (255, 255, 255))
    text_c(d, 225, "50%", font("ArchivoBlack-Regular.ttf", 40), (255, 230, 80))
    text_c(d, 350, "セール", font("DelaGothicOne-Regular.ttf", 58), (225, 30, 30))
    d.rectangle([0, 450, CW, 512], fill=(30, 30, 30))
    text_c(d, 466, "本日より 期間限定", font("ZenKakuGothicNew-Bold.ttf", 22), (255, 214, 40))
    return im


def p_notice(rnd):
    im = Image.new("RGB", (CW, CH), (248, 248, 244))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, CW, 90], fill=(30, 80, 160))
    text_c(d, 18, "お知らせ", font("ZenKakuGothicNew-Black.ttf", 44), (255, 255, 255))
    text_c(d, 110, "町内会 清掃のご案内", font("ZenKakuGothicNew-Bold.ttf", 22), (30, 30, 30))
    lines(d, 24, 160, 9, 208, 22, (90, 90, 90), rnd)
    d.rounded_rectangle([24, 380, 232, 470], 8, outline=(30, 80, 160), width=3)
    text_c(d, 400, "日曜 9:00 集合", font("ZenKakuGothicNew-Bold.ttf", 24), (30, 80, 160))
    text_c(d, 432, "公園前", font("ZenKakuGothicNew-Bold.ttf", 22), (30, 30, 30))
    return im


def p_travel(rnd):
    im = grad(CW, CH, (60, 170, 190), (230, 240, 230))
    d = ImageDraw.Draw(im)
    for row in range(8):  # song kieu seigaiha
        y = 300 + row * 26
        for k in range(-1, 8):
            x = k * 40 + (20 if row % 2 else 0)
            for rr, col in ((24, (20, 70, 130)), (17, (240, 245, 250)), (10, (20, 70, 130))):
                d.pieslice([x - rr, y - rr, x + rr, y + rr], 180, 360, fill=col)
    d.ellipse([150, 60, 220, 130], fill=(255, 245, 210))
    text_c(d, 150, "旅", font("ShipporiMinchoB1-ExtraBold.ttf", 120), (20, 50, 90))
    return im


def p_theater(rnd):
    im = Image.new("RGB", (CW, CH), (110, 14, 24))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, CW - 12, CH - 12], outline=(220, 180, 90), width=3)
    d.rectangle([20, 20, CW - 20, CH - 20], outline=(220, 180, 90), width=1)
    for k in range(7):  # man nhung
        x = 20 + k * 32
        d.pieslice([x - 6, 20, x + 38, 110], 0, 180, fill=(150, 30, 40))
    text_c(d, 150, "演劇", font("ShipporiMinchoB1-ExtraBold.ttf", 82), (235, 200, 110))
    text_c(d, 270, "春の夜の夢", font("ZenKakuGothicNew-Bold.ttf", 28), (250, 240, 220))
    lines(d, 50, 340, 4, 156, 20, (220, 180, 90), rnd)
    text_c(d, 440, "全席指定", font("ZenKakuGothicNew-Bold.ttf", 22), (235, 200, 110))
    return im


def p_market(rnd):
    im = Image.new("RGB", (CW, CH), (60, 150, 90))
    d = ImageDraw.Draw(im)
    for y in range(0, CH, 32):
        for x in range(0, CW, 32):
            d.ellipse([x + (16 if (y // 32) % 2 else 0) - 5, y - 5, x + (16 if (y // 32) % 2 else 0) + 5, y + 5], fill=(90, 175, 115))
    d.rounded_rectangle([20, 140, 236, 300], 20, fill=(250, 245, 230))
    text_c(d, 160, "フリマ", font("MochiyPopOne-Regular.ttf", 54), (220, 90, 40))
    text_c(d, 240, "手作り・古着・雑貨", font("ZenMaruGothic-Bold.ttf", 20), (60, 120, 70))
    text_c(d, 380, "毎月 第1日曜", font("MPLUSRounded1c-ExtraBold.ttf", 28), (250, 245, 230))
    return im


def main():
    rnd = random.Random(7)
    makers = (p_festival, p_live, p_exhibit, p_sale, p_notice, p_travel, p_theater, p_market)
    atlas = Image.new("RGB", (CW * 4, CH * 2))
    for k, fn in enumerate(makers):
        cell = fn(rnd)
        # in gia offset: hat nho + mep trang 6 px
        cell = cell.filter(ImageFilter.GaussianBlur(0.35))
        framed = Image.new("RGB", (CW, CH), (246, 244, 236))
        framed.paste(cell.resize((CW - 12, CH - 12), Image.LANCZOS), (6, 6))
        atlas.paste(framed, ((k % 4) * CW, (k // 4) * CH))
    atlas.save(OUT, optimize=True)
    print(f"  {os.path.basename(OUT)} {atlas.size[0]} x {atlas.size[1]}, {os.path.getsize(OUT) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
