#!/usr/bin/env python3
"""Tai cac font tieng Nhat (va vai font Latin) giay phep SIL Open Font License tu kho google/fonts tren GitHub.

Font chi dung de VE chu vao texture bien hieu (make_textures.py). Bien hieu that o Shibuya dung rat nhieu kieu chu:
gothic dam, minh trieu (mincho) cho quan truyen thong, chu tron cho quan ngot, chu co but long cho izakaya,
chu cham LED... Mot font mac dinh duy nhat lam bien hieu trong "CG". Font khong nam trong game va khong commit vao
repo (Tools/fonts/ nam trong .gitignore); OFL cho phep dung font de tao hinh anh, khong rang buoc hinh anh tao ra.

Chay:  python fetch_fonts.py            -> Tools/fonts/*.ttf + Tools/fonts/SOURCES.txt
       python make_textures.py --only cgsigns,cgshop   (tu dong dung Tools/fonts/ neu co)
"""
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fonts")
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

# vai tro -> (thu muc trong ofl/, ten file). Vai tro duoc make_textures.py dung de chon font theo loai bien.
FONTS = {
    "gothic_heavy": ("delagothicone", "DelaGothicOne-Regular.ttf"),       # gothic cuc dam (bien quang cao)
    "gothic_black": ("zenkakugothicnew", "ZenKakuGothicNew-Black.ttf"),   # gothic den (bien cua hang)
    "gothic_bold": ("zenkakugothicnew", "ZenKakuGothicNew-Bold.ttf"),
    "ud_bold": ("bizudpgothic", "BIZUDPGothic-Bold.ttf"),                 # chu UD de doc (bien chi duong, bien bao)
    "mincho_heavy": ("shipporiminchob1", "ShipporiMinchoB1-ExtraBold.ttf"),  # minh trieu (sach, quan truyen thong)
    "mincho_deco": ("kaiseidecol", "KaiseiDecol-Bold.ttf"),
    "round_bold": ("mplusrounded1c", "MPLUSRounded1c-ExtraBold.ttf"),     # chu tron (do ngot, crepe)
    "round_soft": ("zenmarugothic", "ZenMaruGothic-Bold.ttf"),
    "pop": ("mochiypopone", "MochiyPopOne-Regular.ttf"),                  # chu pop (karaoke, game)
    "rock": ("rocknrollone", "RocknRollOne-Regular.ttf"),
    "brush": ("yujisyuku", "YujiSyuku-Regular.ttf"),                      # chu but long (izakaya, ramen)
    "brush_pop": ("pottaone", "PottaOne-Regular.ttf"),
    "reggae": ("reggaeone", "ReggaeOne-Regular.ttf"),
    "dot": ("dotgothic16", "DotGothic16-Regular.ttf"),                    # chu cham LED
    "latin_cond": ("oswald", "Oswald[wght].ttf"),                         # Latin hep (SALE, OPEN)
    "latin_black": ("archivoblack", "ArchivoBlack-Regular.ttf"),
    "latin_script": ("pacifico", "Pacifico-Regular.ttf"),                 # chu viet tay (cafe)
}


def fetch(url, path, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            with open(path, "wb") as f:
                f.write(data)
            return len(data)
        except Exception as ex:  # mang chap chon: thu lai
            if i == tries - 1:
                raise
            print(f"  loi {ex}, thu lai...")
            time.sleep(2 ** (i + 1))


def main():
    os.makedirs(OUT, exist_ok=True)
    lines = ["Font tai tu https://github.com/google/fonts (thu muc ofl/), giay phep SIL Open Font License 1.1.",
             "Chi dung de ve chu vao texture; khong phan phoi kem game.", ""]
    bad = 0
    for role, (folder, name) in FONTS.items():
        path = os.path.join(OUT, name)
        url = BASE + folder + "/" + urllib.request.quote(name)
        if not os.path.exists(path) or os.path.getsize(path) < 10000:
            try:
                n = fetch(url, path)
                print(f"{role:14s} {name} ({n // 1024} KB)")
            except Exception as ex:
                print(f"{role:14s} KHONG TAI DUOC {name}: {ex}")
                bad += 1
                continue
        lines.append(f"{role}: {name}  <- {url}")
    with open(os.path.join(OUT, "SOURCES.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Xong: {len(FONTS) - bad}/{len(FONTS)} font trong {OUT}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
