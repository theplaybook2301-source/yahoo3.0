"""Tai texture quet tu anh chup that (CC0, Poly Haven) va dong goi theo quy uoc cua TokyoTrip.

Thay cac bo texture sinh bang code (make_textures.py) bang ban quet vat lieu that:
  Asphalt   <- asphalt_01               nhua duong xam, hat da min (mat duong, vach son, da balat)
  Paver     <- concrete_pavement        gach be tong chu nhat lat via he
  Concrete  <- concrete_floor_worn_001  be tong xam (bo via, cau vuot, mai, cot)
  WallTile  <- rectangular_facade_tiles gach op mat tien chu nhat (xoay ngang kieu Nhat)
  Plaster   <- white_stucco_02          vua phun mat tien
  Grass     <- leafy_grass              co lan la rung (mua thu)
  Bark      <- japanese_zelkova_bark    vo cay keyaki (zelkova Nhat)
Cac bo dac thu Tokyo van sinh bang code: gach dan nguoi khiem thi, nap cong, bien hieu, man hinh LED,
tam op mat tien (WallPanel), atlas la, vet ban, nhieu chong lap.

Dong goi (giong make_textures.py de vat lieu khong phai sua):
  T_X_C  mau sRGB (bo mat tien: do sang tuong doi xam, trung binh 0.5 = x1, tuyen tinh)
  T_X_N  normal map DirectX (nor_dx cua Poly Haven, giu nguyen)
  T_X_M  R = AO, G = roughness, B = do cao (tuyen tinh)
Chinh sua de khop he vat lieu va anh sang vat ly cua du an:
  - lam phang bien thien sang/toi tam lon (tranh lap lai khi lat), vat lieu tu them bien thien rieng
  - giam bao hoa (Tint cua vat lieu quyet dinh mau), dua do sang trung binh (albedo) ve muc vat ly
  - roughness giu chi tiet quet, dich trung binh ve giua ban quet va muc da chinh cho vu nuoc
  - do cao dua ve cung trung binh / do lech voi ban code de logic vung nuoc mua van dung
Kich thuoc that cua moi tam quet (met) ghi vao MapData/Textures/sources.json; tokyo_import.py doc file
nay de dat ti le UV dung kich thuoc that.

Chay:  python fetch_scans.py                 (can numpy, Pillow; mang toi api.polyhaven.com va dl.polyhaven.org)
       python fetch_scans.py --res 4k        (net hon, nang hon: 4k ~ 4 lan dung luong)
       python fetch_scans.py --only asphalt,bark
Sau do trong Unreal: Output Log, o lenh de che do Cmd, go  py tokyo_import.py --reimport  (xem README).
Quay ve ban sinh bang code: python make_textures.py --procedural
"""
import argparse
import datetime
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np
from PIL import Image, ImageFile

ImageFile.MAXBLOCK = 1 << 26
Image.MAX_IMAGE_PIXELS = 1 << 28

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Textures")
SOURCES = os.path.join(OUT_DIR, "sources.json")
CACHE_DIR = os.path.join(HERE, "_scan_cache")

API = "https://api.polyhaven.com"
DL = "https://dl.polyhaven.org/file/ph-assets/Textures"
USER_AGENT = "TokyoTrip-texture-fetch/1.0"

# kind: color = mau sRGB; gray = do sang tuong doi (bo mat tien, vat lieu nhan mau theo toa nha)
# luma: do sang tuyen tinh trung binh (albedo) muc tieu; sat: giu bao nhieu bao hoa (0 = xam);
# flatten: muc lam phang sang/toi tam lon (0..1); rough: roughness trung binh muc da chinh;
# height: (trung binh, do lech) cua kenh do cao; base_m: so met ma vat lieu dang phu cho 1 lan lap
# texture (UV hien tai trong tokyo_import.py), dung de tinh ti le UV moi = base_m / kich thuoc that;
# rotate: xoay 90 do (gach op ban quet xep doc -> nam ngang nhu gach nhi dinh-gake mat tien Nhat).
SETS = {
    "Asphalt": dict(asset="asphalt_01", kind="color", luma=0.102, sat=0.30, flatten=0.85, rough=0.55,
                    height=(0.68, 0.22), base_m=4.0),
    "Paver": dict(asset="concrete_pavement", kind="color", luma=0.311, sat=0.25, flatten=0.70, rough=0.79,
                  height=(0.79, 0.28), base_m=3.0),
    "Concrete": dict(asset="concrete_floor_worn_001", kind="color", luma=0.388, sat=0.35, flatten=0.75, rough=0.82,
                     height=(0.52, 0.19), base_m=2.0),
    "WallTile": dict(asset="rectangular_facade_tiles", kind="gray", luma=0.46, flatten=0.85, rough=0.48,
                     height=(0.75, 0.34), base_m=0.9, rotate=True),
    "Plaster": dict(asset="white_stucco_02", kind="gray", luma=0.50, flatten=0.85, rough=0.86,
                    height=(0.52, 0.20), base_m=1.0),
    "Grass": dict(asset="leafy_grass", kind="color", luma=0.128, sat=1.0, flatten=0.70, rough=0.84,
                  height=(0.60, 0.23), base_m=2.0),
    "Bark": dict(asset="japanese_zelkova_bark", kind="color", luma=0.173, sat=0.90, flatten=0.50, rough=0.90,
                 height=(0.50, 0.19), base_m=1.0),
    # Pho Center Gai (center_gai.py): giua pho lat gach nung xep xuong ca 45 do (do nau xen xam),
    # hai ben lat gach chu nhat xam be xep so le doc pho (doi chieu anh chup that, xem docs/CENTER_GAI.md).
    "Herring": dict(asset="herringbone_pavement", kind="color", luma=0.150, sat=0.55, flatten=0.75, rough=0.80,
                    height=(0.62, 0.22), base_m=1.0),
    "BrickPave": dict(asset="pavement_04", kind="color", luma=0.290, sat=0.20, flatten=0.75, rough=0.78,
                      height=(0.70, 0.25), base_m=1.0),
}

# ban do Poly Haven: khoa trong /files -> ten ngan trong ten file
MAPS = {"Diffuse": "diff", "nor_dx": "nor_dx", "arm": "arm", "Displacement": "disp", "AO": "ao", "Rough": "rough"}
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


# ------------------------------------------------------------------------------------------
# Tai ve
# ------------------------------------------------------------------------------------------

def http_get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                raise RuntimeError(f"{url}: HTTP {e.code}") from e
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
        time.sleep(2.0 * (2 ** i))
    raise RuntimeError(f"Khong tai duoc {url}: {last}")


def get_json(url):
    return json.loads(http_get(url).decode("utf-8"))


def file_urls(asset, res):
    """URL cac ban do can thiet; dung API, neu loi thi doan theo mau ten file cua Poly Haven."""
    want = {"Diffuse": "jpg", "nor_dx": "jpg", "arm": "jpg", "Displacement": "png"}
    urls = {}
    try:
        files = get_json(f"{API}/files/{asset}")
        for key, fmt in want.items():
            entry = files.get(key, {}).get(res, {})
            pick = entry.get(fmt) or entry.get("jpg") or entry.get("png")
            if pick:
                urls[key] = pick["url"]
        if "arm" not in urls:
            for key in ("AO", "Rough"):
                entry = files.get(key, {}).get(res, {})
                pick = entry.get("jpg") or entry.get("png")
                if pick:
                    urls[key] = pick["url"]
    except RuntimeError as e:
        print(f"    API loi ({e}); doan URL theo mau")
    for key, fmt in want.items():
        if key not in urls and not (key == "arm" and "AO" in urls):
            urls[key] = f"{DL}/{fmt}/{res}/{asset}/{asset}_{MAPS[key]}_{res}.{fmt}"
    return urls


def fetch(url, cache):
    name = url.rsplit("/", 1)[-1]
    path = os.path.join(cache, name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    data = http_get(url)
    Image.open(io.BytesIO(data)).verify()          # chi nhan anh hop le
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    return path


# ------------------------------------------------------------------------------------------
# Xu ly
# ------------------------------------------------------------------------------------------

def load(path, mode):
    """Anh -> float32 0..1 (mode RGB hoac L). Anh 16 bit (PNG) giu do chinh xac."""
    img = Image.open(path)
    if mode == "L" and img.mode in ("I;16", "I;16B", "I;16L", "I"):
        a = np.asarray(img, np.float32)
        return a / (65535.0 if a.max() > 255.5 else 255.0)
    if mode == "L" and img.mode not in ("L", "RGB", "RGBA"):
        img = img.convert("I")
        a = np.asarray(img, np.float32)
        return a / (65535.0 if a.max() > 255.5 else 255.0)
    return np.asarray(img.convert(mode), np.float32) / 255.0


def to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def blur(a, sigma):
    """Gauss tuan hoan (texture lat khit) bang FFT; sigma tinh bang diem anh."""
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    g = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape).astype(np.float32)


def resize(a, size):
    if a.shape[0] == size and a.shape[1] == size:
        return a
    if a.ndim == 2:
        img = Image.fromarray(a.astype(np.float32), "F").resize((size, size), Image.LANCZOS)
        return np.asarray(img, np.float32)
    return np.stack([resize(a[..., i], size) for i in range(a.shape[-1])], axis=-1)


def flatten_macro(lin_rgb, amount):
    """Bo bien thien sang/toi lon hon ~1/6 tam (anh sang luc chup, vet loang lon de lo lap lai)."""
    if amount <= 0.0:
        return lin_rgb
    L = np.maximum(lin_rgb @ LUMA, 1e-4)
    low = np.maximum(blur(L, lin_rgb.shape[0] / 6.0), 1e-4)
    gain = np.power(low.mean() / low, amount)
    return lin_rgb * gain[..., None]


def match_mean(lin_rgb, target):
    L = lin_rgb @ LUMA
    # trung binh co trong so nho cho diem qua sang (dom phan quang) de muc chung khong bi keo len
    m = float(np.mean(np.minimum(L, np.percentile(L, 99.5))))
    return lin_rgb * (target / max(m, 1e-5))


def remap_stats(a, mean, std, lo=0.0, hi=1.0):
    s = float(a.std())
    out = (a - float(a.mean())) / max(s, 1e-5) * std + mean
    return np.clip(out, lo, hi)


def rot90(a):
    return np.ascontiguousarray(np.rot90(a, 1, axes=(0, 1)))


def rot90_normal(n):
    """Xoay normal map DirectX (0..1) 90 do nguoc chieu kim dong ho: R' = G, G' = 1 - R."""
    r = rot90(n)
    return np.stack([r[..., 1], 1.0 - r[..., 0], r[..., 2]], axis=-1)


def save_rgb(path, arr, quality):
    img = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGB")
    img.save(path, quality=quality, subsampling=0, optimize=True)


def process(name, cfg, paths, size, quality):
    col = load(paths["Diffuse"], "RGB")
    if col.shape[0] != size:
        col = resize(col, size)
    lin = flatten_macro(to_linear(col), cfg["flatten"])
    stats = {}
    if cfg["kind"] == "color":
        L = (lin @ LUMA)[..., None]
        lin = L + (lin - L) * cfg["sat"]
        lin = np.maximum(match_mean(lin, cfg["luma"]), 0.0)
        out_c = to_srgb(lin)
        stats["albedo"] = round(float((np.clip(lin, 0, 1) @ LUMA).mean()), 3)
    else:
        L = lin @ LUMA
        L = L / max(float(np.mean(np.minimum(L, np.percentile(L, 99.5)))), 1e-5) * cfg["luma"]
        out_c = np.repeat(np.clip(L, 0.0, 1.0)[..., None], 3, axis=-1)
        stats["bright"] = round(float(np.clip(L, 0, 1).mean()), 3)
    turn = cfg.get("rotate", False)
    if turn:
        out_c = rot90(out_c)
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_C.jpg"), out_c, quality)

    nrm = load(paths["nor_dx"], "RGB")
    if nrm.shape[0] != size:
        nrm = resize(nrm * 2.0 - 1.0, size)
        nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5
    if turn:
        nrm = rot90_normal(nrm)
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_N.jpg"), nrm, min(quality + 3, 95))

    if "arm" in paths:
        arm = load(paths["arm"], "RGB")
        ao, rough = arm[..., 0], arm[..., 1]
    else:
        ao, rough = load(paths["AO"], "L"), load(paths["Rough"], "L")
    ao, rough = resize(ao, size), resize(rough, size)
    r_mean = float(rough.mean())
    target = 0.5 * r_mean + 0.5 * cfg["rough"]
    rough = np.clip(rough - r_mean + target, 0.04, 1.0)
    h = resize(load(paths["Displacement"], "L"), size)
    h = remap_stats(h, *cfg["height"])
    m = np.stack([ao, rough, h], axis=-1)
    save_rgb(os.path.join(OUT_DIR, f"T_{name}_M.jpg"), rot90(m) if turn else m, min(quality + 3, 95))
    stats.update(ao=round(float(ao.mean()), 3), rough=round(float(rough.mean()), 3),
                 rough_scan=round(r_mean, 3), height=round(float(h.mean()), 3))
    return stats


# ------------------------------------------------------------------------------------------

def load_sources():
    if os.path.exists(SOURCES):
        with open(SOURCES, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data.get("sets"), dict):
            return data
    return {"sets": {}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--res", default="2k", choices=("1k", "2k", "4k"), help="do phan giai tai ve (mac dinh 2k)")
    ap.add_argument("--only", default="", help="vi du: asphalt,bark (ten bo, khong phan biet hoa thuong)")
    ap.add_argument("--quality", type=int, default=90, help="chat luong JPEG khi ghi (mac dinh 90)")
    ap.add_argument("--cache", default=CACHE_DIR, help="thu muc luu file goc tai ve")
    a = ap.parse_args()
    only = {s.strip().lower() for s in a.only.split(",") if s.strip()}
    unknown = only - {k.lower() for k in SETS}
    if unknown:
        sys.exit(f"Khong co bo texture: {', '.join(sorted(unknown))}. Co: {', '.join(SETS)}")
    size = {"1k": 1024, "2k": 2048, "4k": 4096}[a.res]
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(a.cache, exist_ok=True)
    sources = load_sources()
    failed = []
    for name, cfg in SETS.items():
        if only and name.lower() not in only:
            continue
        asset = cfg["asset"]
        t0 = time.time()
        print(f"  {name:9s} <- {asset}")
        try:
            info = get_json(f"{API}/info/{asset}")
            dims = info.get("dimensions") or [2000, 2000]
            size_m = round(float(dims[0]) / 1000.0, 3)
            paths = {k: fetch(u, a.cache) for k, u in file_urls(asset, a.res).items()}
            stats = process(name, cfg, paths, size, a.quality)
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            print(f"    LOI: {e} -> giu nguyen texture cu cua bo {name}")
            failed.append(name)
            continue
        sources["sets"][name] = {
            "asset": asset,
            "title": info.get("name", asset),
            "source": "Poly Haven",
            "page": f"https://polyhaven.com/a/{asset}",
            "authors": sorted((info.get("authors") or {}).keys()),
            "license": "CC0 1.0 (public domain)",
            "size_m": size_m,
            "base_m": cfg["base_m"],
            "res": a.res,
            "rotated_90": bool(cfg.get("rotate", False)),
            "stats": stats,
        }
        print(f"    {size_m:.2f} m/tam, {stats}  ({time.time() - t0:.1f} s)")
    sources["note"] = ("Bo texture quet tu anh that (Poly Haven, CC0). tokyo_import.py nhan UV voi base_m / size_m "
                       "de texture dung kich thuoc that. Bo nao khong co o day la ban sinh bang code (make_textures.py).")
    sources["updated"] = datetime.date.today().isoformat()
    with open(SOURCES, "w", encoding="utf-8") as f:
        json.dump(sources, f, ensure_ascii=False, indent=1)
    print(f"Da ghi {SOURCES} ({len(sources['sets'])} bo quet)")
    if failed:
        print(f"Chua lay duoc: {', '.join(failed)}. Kiem tra mang toi api.polyhaven.com / dl.polyhaven.org roi chay lai "
              f"(file da tai nam trong {a.cache}).")
        sys.exit(1)


if __name__ == "__main__":
    main()
