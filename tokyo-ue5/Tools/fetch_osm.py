"""Tai du lieu OpenStreetMap cho mot khu cua Tokyo qua Overpass API.

Cach dung:
    python fetch_osm.py                      # Shibuya, 1,1 x 1,1 km quanh giao lo Scramble
    python fetch_osm.py --lat 35.6938 --lon 139.7034 --size 1100 --out ../Data/shinjuku_osm.json.gz

Ket qua la file JSON (nen gzip) dung nguyen dinh dang Overpass "out body",
build_tiles.py doc file nay de dung ban do.

Neu moi may chu Overpass deu loi, script tu chuyen sang API chinh cua OpenStreetMap
(/api/0.6/map), tai tung o nho roi gop lai (them --source osmapi de dung ngay cach nay).
Du lieu (c) OpenStreetMap contributors, giay phep ODbL.
"""
import argparse
import gzip
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "..", "Data", "shibuya_osm.json.gz")
ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.osm.jp/api/interpreter",
]
OSM_API = "https://api.openstreetmap.org/api/0.6/map"
USER_AGENT = "TokyoTrip-map-builder/1.0"


def bbox_around(lat, lon, size_m, margin_m=150.0):
    half = size_m / 2.0 + margin_m
    dlat = half / 111320.0
    dlon = half / (111320.0 * math.cos(math.radians(lat)))
    return (lat - dlat, lon - dlon, lat + dlat, lon + dlon)


def build_query(bb):
    s, w, n, e = bb
    b = f"({s:.6f},{w:.6f},{n:.6f},{e:.6f})"
    parts = [
        f'way["building"]{b};', f'relation["building"]{b};',
        f'way["building:part"]{b};', f'relation["building:part"]{b};',
        f'way["highway"]{b};', f'way["railway"]{b};',
        f'way["leisure"]{b};', f'relation["leisure"]{b};',
        f'way["landuse"]{b};', f'way["natural"]{b};', f'way["waterway"]{b};',
        f'way["amenity"]{b};', f'way["shop"]{b};', f'way["tourism"]{b};',
        f'node["shop"]{b};', f'node["amenity"]{b};', f'node["tourism"]{b};',
        f'node["historic"]{b};', f'node["railway"]{b};', f'node["public_transport"]{b};',
        f'node["highway"]{b};', f'node["leisure"]{b};', f'node["craft"]{b};', f'node["office"]{b};',
    ]
    return "[out:json][timeout:240];(" + "".join(parts) + ");(._;>;);out body;"


def fetch_overpass(query, rounds=2):
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for attempt in range(rounds):
        for url in ENDPOINTS:
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=300) as r:
                    osm = json.loads(r.read().decode("utf-8"))
                if "elements" not in osm:
                    raise ValueError("phan hoi khong co 'elements'")
                print("  Da tai tu", url)
                return osm
            except Exception as ex:  # thu may chu khac roi thu lai
                last = ex
                print(f"  {url}: {ex}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    print(f"Overpass khong dung duoc ({last}).", file=sys.stderr)
    return None


def _xml_to_elements(root):
    """Doi XML cua OSM API sang dang phan tu giong Overpass JSON."""
    out = []
    for el in root:
        kind = el.tag
        if kind not in ("node", "way", "relation") or el.get("visible") == "false":
            continue
        item = {"type": kind, "id": int(el.get("id"))}
        tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
        if kind == "node":
            item["lat"] = float(el.get("lat"))
            item["lon"] = float(el.get("lon"))
        elif kind == "way":
            item["nodes"] = [int(n.get("ref")) for n in el.findall("nd")]
        else:
            item["members"] = [{"type": m.get("type"), "ref": int(m.get("ref")), "role": m.get("role") or ""}
                               for m in el.findall("member")]
        if tags:
            item["tags"] = tags
        out.append(item)
    return out


def fetch_osmapi(bb, chunks=4):
    """Tai bang API chinh cua OSM, chia khung thanh chunks x chunks o (gioi han 50.000 diem moi lan)."""
    s, w, n, e = bb
    merged = {}
    total = chunks * chunks
    k = 0
    for i in range(chunks):
        for j in range(chunks):
            k += 1
            cs = s + (n - s) * i / chunks
            cn = s + (n - s) * (i + 1) / chunks
            cw = w + (e - w) * j / chunks
            ce = w + (e - w) * (j + 1) / chunks
            url = f"{OSM_API}?bbox={cw:.6f},{cs:.6f},{ce:.6f},{cn:.6f}"
            for attempt in range(4):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                    with urllib.request.urlopen(req, timeout=300) as r:
                        root = ET.fromstring(r.read())
                    break
                except Exception as ex:
                    print(f"  o {k}/{total}: {ex}", file=sys.stderr)
                    if attempt == 3:
                        raise SystemExit(f"Khong tai duoc o {k}/{total} tu OSM API: {ex}")
                    time.sleep(10 * (attempt + 1))
            got = _xml_to_elements(root)
            for item in got:
                merged[(item["type"], item["id"])] = item
            print(f"  o {k}/{total}: {len(got)} phan tu (tong {len(merged)})")
            time.sleep(1.5)  # nhe tay voi may chu chung cua OSM
    order = {"node": 0, "way": 1, "relation": 2}
    elements = sorted(merged.values(), key=lambda it: (order[it["type"]], it["id"]))
    return {"version": 0.6, "generator": "TokyoTrip fetch_osm.py (OSM API 0.6)", "elements": elements}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, default=35.6595)
    ap.add_argument("--lon", type=float, default=139.7005)
    ap.add_argument("--size", type=float, default=1100.0, help="canh vuong (m)")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--source", choices=["auto", "overpass", "osmapi"], default="auto",
                    help="auto: thu Overpass truoc, loi thi dung OSM API")
    a = ap.parse_args()
    bb = bbox_around(a.lat, a.lon, a.size)
    print("Khung toa do:", ", ".join(f"{v:.5f}" for v in bb))
    osm = None
    if a.source in ("auto", "overpass"):
        osm = fetch_overpass(build_query(bb), rounds=1 if a.source == "auto" else 4)
        if osm is None and a.source == "overpass":
            raise SystemExit("Khong tai duoc du lieu tu Overpass.")
    if osm is None:
        print("Dung OSM API /api/0.6/map ...")
        osm = fetch_osmapi(bb)
    osm["tokyo_trip"] = {"lat": a.lat, "lon": a.lon, "size_m": a.size, "bbox": bb,
                         "fetched": time.strftime("%Y-%m-%d"),
                         "attribution": "(c) OpenStreetMap contributors, ODbL"}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        json.dump(osm, f, ensure_ascii=False, separators=(",", ":"))
    kinds = {}
    for el in osm["elements"]:
        kinds[el["type"]] = kinds.get(el["type"], 0) + 1
    print("Da luu", a.out, kinds)


if __name__ == "__main__":
    main()
