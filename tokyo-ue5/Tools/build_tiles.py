"""Dung ban do 3D Shibuya tu du lieu OpenStreetMap cho Unreal Engine 5.

Doc Data/shibuya_osm.json.gz (tai bang fetch_osm.py) va tao ra:
  * Unreal/TokyoTrip/MapData/Tiles/T_<cot>_<hang>.glb  - cac o 250 x 250 m (nha, duong, via he, vach ke, cau can)
  * Unreal/TokyoTrip/Content/MapData/shibuya_world.json - cua vao nha, den duong, may ban nuoc, hom thu,
    cho dau xe, diem dong dau, diem xuat phat (don vi cm, toa do Unreal: X = dong, Y = nam, Z = len)

Cach dung:
    pip install -r requirements.txt
    python build_tiles.py
    python check_mesh.py

Toa do trong glTF (met): x = dong, y = len, z = nam. Trinh nhap glTF cua Unreal doi truc Y/Z va
nhan 100, nen o trong Unreal nam dung cho, khong can xoay.
Du lieu ban do (c) OpenStreetMap contributors, giay phep ODbL - phai giu dong ghi cong trong game.
"""
import argparse
import gzip
import json
import math
import os
import struct
import time
from collections import defaultdict

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, nearest_points, unary_union

import center_gai
import facade_details
import street_props as props

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
DEFAULT_IN = os.path.join(ROOT, "Data", "shibuya_osm.json.gz")
DEFAULT_TILES = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Tiles")
DEFAULT_WORLD = os.path.join(ROOT, "Unreal", "TokyoTrip", "Content", "MapData", "shibuya_world.json")
DEFAULT_FACADE = os.path.join(ROOT, "Unreal", "TokyoTrip", "Content", "MapData", "shibuya_facade.json")
DEFAULT_ATLAS = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Textures", "atlas.json")

TILE = 250.0          # canh o (m)
CORE = 550.0          # nua canh vung choi chinh (1,1 km): nha trong vung nay co cua vao
SIDEWALK_H = 0.15     # via he cao hon mat duong (m)
FLOOR_H = 3.4         # chieu cao mot tang (m)
LAYER_H = 6.0         # moi "layer" cua cau can cao them (m)
LAMP_STEP = 30.0      # khoang cach den duong (m)

# Ten vat lieu = ten "material slot" trong Unreal (tokyo_import.py gan vat lieu theo ten nay)
MATERIALS = {
    "Facade":   (0.72, 0.70, 0.66, 1.0),
    "Roof":     (0.45, 0.45, 0.46, 1.0),
    "Road":     (0.16, 0.16, 0.17, 1.0),
    "Sidewalk": (0.62, 0.60, 0.57, 1.0),
    "Curb":     (0.70, 0.70, 0.68, 1.0),
    "Footway":  (0.55, 0.47, 0.40, 1.0),
    "Park":     (0.25, 0.42, 0.20, 1.0),
    "Rail":     (0.36, 0.33, 0.30, 1.0),
    "Marking":  (0.95, 0.95, 0.93, 1.0),
    "Bridge":   (0.58, 0.58, 0.58, 1.0),
    # do vat (street_props.py); UV1 cua cac slot nay do street_props ghi truc tiep
    "Concrete": (0.55, 0.55, 0.53, 1.0),   # UV1.x = tong mau (0 sang, 1 vua, 2 toi)
    "Metal":    (0.60, 0.60, 0.62, 1.0),   # UV1.x = mau son (xem METAL_PALETTE trong tokyo_import.py)
    "Sign":     (0.90, 0.20, 0.20, 1.0),   # UV0 = toa do trong atlas bien hieu, UV1 = (o atlas, so ngau nhien)
    "Screen":   (0.10, 0.10, 0.12, 1.0),   # UV0 = 0..1 tren man hinh, UV1.x = so hieu man hinh
    "Wire":     (0.05, 0.05, 0.05, 1.0),
    "Signal":   (0.10, 0.60, 0.30, 1.0),   # UV1 = (loai den, pha)
    "Tactile":  (0.80, 0.60, 0.05, 1.0),
    "Manhole":  (0.15, 0.15, 0.15, 1.0),
    # pho Center Gai (center_gai.py): UV0 chay doc pho (met); CGSign: UV0 = atlas T_CGSigns,
    # UV1 = (o atlas hoac che do sang: -1 chi sang ve dem, -2 khong sang; so ngau nhien)
    "CGBrick":  (0.45, 0.28, 0.22, 1.0),
    "CGPaver":  (0.66, 0.64, 0.61, 1.0),
    "CGSign":   (0.90, 0.90, 0.88, 1.0),
    # mat tien cua hang tang tret Center Gai (center_gai_shops.py): kinh co noi that (UV1.x >= 100) hoac bien /
    # vai / decal lay mau atlas T_CGShop tai UV0 (UV1.x < 0 hoac 0)
    "CGShop":   (0.30, 0.32, 0.34, 1.0),
}

# Loai noi that - thu tu khop voi ETokyoPlace trong TokyoData.h
KONBINI, RESTAURANT, CAFE, IZAKAYA, KARAOKE, SHOP, BANK, SHRINE, STATION, OFFICE, HOME = range(11)
PLACE_NAMES = ["konbini", "restaurant", "cafe", "izakaya", "karaoke", "shop", "bank", "shrine", "station", "office", "home"]
SHOPFRONT = {KONBINI, RESTAURANT, CAFE, IZAKAYA, KARAOKE, SHOP, BANK}

CAR_WIDTH = {
    "motorway": 7.0, "motorway_link": 5.0, "trunk": 10.0, "trunk_link": 5.0,
    "primary": 9.0, "primary_link": 5.0, "secondary": 8.0, "secondary_link": 5.0,
    "tertiary": 7.0, "tertiary_link": 5.0, "unclassified": 5.5, "residential": 4.5,
    "living_street": 4.0, "service": 3.5, "road": 5.0,
}
PED_WIDTH = {"pedestrian": 5.0, "footway": 2.5, "path": 2.0, "steps": 2.5, "cycleway": 2.0, "bridleway": 2.0, "track": 3.0}
RAIL_KINDS = {"rail", "light_rail", "subway", "monorail", "narrow_gauge", "tram"}

# 6 diem dong dau (thu tu khop voi TokyoData::StampNames)
STAMPS = [
    # id, cach tim trong OSM, toa do du phong (lat, lon)
    (0, {"node_name": ["渋谷駅前"], "tag": ("highway", "crossing")}, (35.659482, 139.700560)),
    (1, {"node_name": ["忠犬ハチ公像", "ハチ公像"]}, (35.659061, 139.700632)),
    (2, {"node_name": ["モヤイ像"]}, (35.657290, 139.699970)),
    (3, {"way_name": ["渋谷センター街"]}, (35.659850, 139.699850)),
    (4, {"node_name": ["道玄坂"], "way_name": ["道玄坂"]}, (35.657700, 139.697600)),
    (5, {"node_name": ["金王八幡宮 鳥居"], "way_name": ["金王八幡宮"]}, (35.657360, 139.707010)),
]


# ------------------------------------------------------------------------------------------
# Tien ich
# ------------------------------------------------------------------------------------------

def num(value, default=None):
    """Doc so tu the OSM ("12 m", "12,5", "3;4")."""
    if value is None:
        return default
    s = str(value).strip().lower().replace(",", ".").split(";")[0].strip()
    for suffix in ("meters", "metres", "meter", "metre", "m"):
        if s.endswith(suffix):
            s = s[: -len(suffix)].strip()
            break
    try:
        v = float(s)
    except ValueError:
        return default
    return v if math.isfinite(v) else default


def layer_of(tags):
    v = num(tags.get("layer"), 0.0)
    return int(round(v))


def hash01(*keys):
    """So gia ngau nhien on dinh trong [0, 1)."""
    h = 2166136261
    for k in keys:
        for ch in str(k):
            h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / float(0x1000000)


def make_projection(lat0, lon0):
    phi = math.radians(lat0)
    m_lat = 111132.954 - 559.822 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
    m_lon = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi) + 0.118 * math.cos(5 * phi)

    def proj(lat, lon):
        return ((lon - lon0) * m_lon, (lat - lat0) * m_lat)

    return proj


def ue_xy(x, y):
    """Met (dong, bac) -> cm Unreal (X = dong, Y = nam)."""
    return round(x * 100.0, 1), round(-y * 100.0, 1)


def ue_yaw(dx, dy):
    """Huong (dong, bac) -> yaw Unreal (do): 0 = dong, 90 = nam."""
    return round(math.degrees(math.atan2(-dy, dx)), 2)


def polys_of(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if hasattr(geom, "geoms"):
        out = []
        for g in geom.geoms:
            out.extend(polys_of(g))
        return out
    return []


def assemble_rings(node_lists):
    """Noi cac way thanh vong kin (cho multipolygon)."""
    pending = [list(w) for w in node_lists if len(w) >= 2]
    rings = []
    while pending:
        cur = pending.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for i, w in enumerate(pending):
                if w[0] == cur[-1]:
                    cur = cur + w[1:]
                elif w[-1] == cur[-1]:
                    cur = cur + w[-2::-1]
                elif w[-1] == cur[0]:
                    cur = w[:-1] + cur
                elif w[0] == cur[0]:
                    cur = w[::-1][:-1] + cur
                else:
                    continue
                pending.pop(i)
                changed = True
                break
        if cur[0] == cur[-1] and len(cur) >= 4:
            rings.append(cur)
    return rings


def densify(coords, step):
    out = [coords[0]]
    for (x0, y0), (x1, y1) in zip(coords[:-1], coords[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(math.ceil(d / step)))
        for k in range(1, n + 1):
            t = k / n
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    return out


def cumulative(coords):
    s = [0.0]
    for (x0, y0), (x1, y1) in zip(coords[:-1], coords[1:]):
        s.append(s[-1] + math.hypot(x1 - x0, y1 - y0))
    return s


# ------------------------------------------------------------------------------------------
# Luoi tam giac (toa do glTF: x = dong, y = len, z = nam)
# ------------------------------------------------------------------------------------------

def G(x, y, z):
    return (x, z, -y)


class Mesh:
    """Luoi tam giac cua mot slot vat lieu. uv1/uv2 = None: UV1 lay tu mau dinh (kieu mat tien, cua hang)."""
    __slots__ = ("pos", "nrm", "uv", "col", "idx", "uv1", "uv2")

    def __init__(self):
        self.pos, self.nrm, self.uv, self.col, self.idx, self.uv1, self.uv2 = [], [], [], [], [], [], []

    def vert(self, p, n, uv, c, uv1=None, uv2=None):
        self.pos.append(p)
        self.nrm.append(n)
        self.uv.append(uv)
        self.col.append(c)
        self.uv1.append(uv1)
        self.uv2.append(uv2)
        return len(self.pos) - 1

    def tris(self):
        return len(self.idx) // 3


WHITE = (255, 255, 255, 255)


def tri_ccw(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


def add_flat(mesh, poly, z, color=WHITE, up=True, min_area=1e-4, uv1=None, uv1_fn=None, uv_fn=None):
    """Mat phang nam ngang (co the co lo) o do cao z. uv1_fn(x, y) -> UV1 rieng tung dinh;
    uv_fn(x, y) -> UV0 rieng (mac dinh UV0 = toa do met (x, y))."""
    if poly.is_empty or poly.area < min_area:
        return
    try:
        tris = shapely.constrained_delaunay_triangles(poly)
    except Exception:
        tris = shapely.delaunay_triangles(poly)
    n = (0.0, 1.0, 0.0) if up else (0.0, -1.0, 0.0)
    index = {}

    def vid(p):
        key = (round(p[0], 4), round(p[1], 4))
        v = index.get(key)
        if v is None:
            v = mesh.vert(G(p[0], p[1], z), n, uv_fn(p[0], p[1]) if uv_fn else (p[0], p[1]), color,
                          uv1_fn(p[0], p[1]) if uv1_fn else uv1)
            index[key] = v
        return v

    for t in getattr(tris, "geoms", []):
        c = list(t.exterior.coords)[:3]
        if len(c) < 3:
            continue
        area = tri_ccw(c[0], c[1], c[2])
        if abs(area) < 1e-6:
            continue
        if (area < 0) == up:
            c = [c[0], c[2], c[1]]
        i0, i1, i2 = vid(c[0]), vid(c[1]), vid(c[2])
        if i0 != i1 and i1 != i2 and i0 != i2:
            mesh.idx.extend((i0, i1, i2))


def add_wall(mesh, p0, p1, z0a, z1a, z0b=None, z1b=None, u0=0.0, color=WHITE, uv1=None, uv2=None):
    """Tuong dung tu p0 den p1, mat quay sang ben phai huong p0->p1.
    z0a/z1a: day/dinh tai p0; z0b/z1b: day/dinh tai p1 (mac dinh bang p0)."""
    if z0b is None:
        z0b = z0a
    if z1b is None:
        z1b = z1a
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1e-3 or (z1a - z0a) < 1e-3 and (z1b - z0b) < 1e-3:
        return u0
    n = G(dy / length, -dx / length, 0.0)
    u1 = u0 + length
    a = mesh.vert(G(p0[0], p0[1], z0a), n, (u0, z0a), color, uv1, uv2)
    b = mesh.vert(G(p1[0], p1[1], z0b), n, (u1, z0b), color, uv1, uv2)
    c = mesh.vert(G(p1[0], p1[1], z1b), n, (u1, z1b), color, uv1, uv2)
    d = mesh.vert(G(p0[0], p0[1], z1a), n, (u0, z1a), color, uv1, uv2)
    mesh.idx.extend((a, b, c, a, c, d))
    return u1


def add_quad(mesh, a, b, c, d, uvs, color=WHITE):
    """Tu giac 3D (toa do met dong/bac/len), mat truoc theo thu tu nguoc chieu kim dong ho.
    Tu giac bi xoan (o goc cua rat gat) duoc chia theo duong cheo con lai hoac bo qua."""
    P = [np.array(G(*p)) for p in (a, b, c, d)]

    def normal(i, j, k):
        return np.cross(P[j] - P[i], P[k] - P[i])

    for t1, t2 in (((0, 1, 2), (0, 2, 3)), ((0, 1, 3), (1, 2, 3))):
        n1, n2 = normal(*t1), normal(*t2)
        l1, l2 = float(np.linalg.norm(n1)), float(np.linalg.norm(n2))
        if l1 < 1e-9 or l2 < 1e-9 or float(np.dot(n1, n2)) <= 0.0:
            continue
        n = n1 + n2
        n = tuple((n / np.linalg.norm(n)).tolist())
        ids = [mesh.vert(tuple(P[i].tolist()), n, uv, color) for i, uv in zip(range(4), uvs)]
        mesh.idx.extend([ids[i] for i in t1] + [ids[i] for i in t2])
        return


def add_box(mesh, cx, cy, z0, z1, sx, sy, yaw_rad=0.0, color=WHITE):
    """Hop dung (tru cau), xoay quanh truc dung."""
    ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)

    def P(lx, ly):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)

    hx, hy = sx / 2.0, sy / 2.0
    ring = [P(-hx, -hy), P(hx, -hy), P(hx, hy), P(-hx, hy)]
    u = 0.0
    for i in range(4):
        u = add_wall(mesh, ring[i], ring[(i + 1) % 4], z0, z1, u0=u, color=color)
    add_flat(mesh, Polygon(ring), z1, color)


# ------------------------------------------------------------------------------------------
# Doc OSM
# ------------------------------------------------------------------------------------------

class OSM:
    def __init__(self, data, proj):
        self.nodes = {}
        self.node_tags = {}
        self.ways = {}
        self.rels = []
        for el in data["elements"]:
            t = el["type"]
            if t == "node":
                self.nodes[el["id"]] = proj(el["lat"], el["lon"])
                if el.get("tags"):
                    self.node_tags[el["id"]] = el["tags"]
            elif t == "way":
                self.ways[el["id"]] = el
            elif t == "relation":
                self.rels.append(el)

    def coords(self, node_ids):
        return [self.nodes[n] for n in node_ids if n in self.nodes]


def way_polygon(osm, way):
    nds = way.get("nodes", [])
    if len(nds) < 4 or nds[0] != nds[-1]:
        return None
    pts = osm.coords(nds)
    if len(pts) < 4:
        return None
    poly = Polygon(pts)
    if not poly.is_valid:
        poly = poly.buffer(0)
    return poly if not poly.is_empty else None


def relation_polygons(osm, rel):
    outers, inners = [], []
    for m in rel.get("members", []):
        if m["type"] != "way" or m["ref"] not in osm.ways:
            continue
        (inners if m.get("role") == "inner" else outers).append(osm.ways[m["ref"]].get("nodes", []))
    out_polys = []
    for ring in assemble_rings(outers):
        pts = osm.coords(ring)
        if len(pts) >= 4:
            out_polys.append(Polygon(pts))
    holes = [Polygon(osm.coords(r)) for r in assemble_rings(inners) if len(osm.coords(r)) >= 4]
    result = []
    for p in out_polys:
        for h in holes:
            if p.contains(h.representative_point()):
                p = p.difference(h)
        if not p.is_valid:
            p = p.buffer(0)
        result.extend(polys_of(p))
    return result


# ------------------------------------------------------------------------------------------
# Nha
# ------------------------------------------------------------------------------------------

class Building:
    __slots__ = ("id", "poly", "tags", "height", "min_height", "floors", "seed", "style", "shop", "place",
                 "sub", "is_part", "has_parts", "core", "parent")

    def __init__(self, bid, poly, tags, is_part=False):
        self.id = bid
        self.poly = poly
        self.tags = tags
        self.is_part = is_part
        self.has_parts = False
        self.parent = None
        self.place = HOME
        self.sub = 0
        self.shop = 0
        self.style = 0
        self.core = False
        self.seed = int(hash01("seed", bid) * 2147483647)
        h = num(tags.get("height"))
        levels = num(tags.get("building:levels"))
        roof_levels = num(tags.get("roof:levels"), 0.0) or 0.0
        if h is None and levels is not None:
            h = (levels + roof_levels) * FLOOR_H + 0.6
        if h is None:
            kind = tags.get("building", tags.get("building:part", "yes"))
            r = hash01("h", bid)
            if kind in ("house", "detached", "terrace", "residential", "semidetached_house"):
                lv = 2 + int(r * 2)
            elif kind in ("apartments", "dormitory"):
                lv = 3 + int(r * 6)
            elif kind in ("commercial", "retail", "office", "hotel"):
                lv = 4 + int(r * 6)
            elif kind in ("shrine", "temple", "church", "religious"):
                lv = 1
            elif kind in ("roof", "carport", "garage", "garages", "shed", "kiosk", "hut"):
                lv = 1
            else:
                lv = 2 + int(r * r * 7)
            h = lv * FLOOR_H + 0.6
        mh = num(tags.get("min_height"))
        if mh is None:
            ml = num(tags.get("building:min_level"), num(tags.get("min_level")))
            mh = ml * FLOOR_H if ml is not None else 0.0
        if tags.get("building") == "roof" and mh <= 0.0:
            mh = max(0.0, h - 0.6) if h > 3.0 else 2.6
            h = max(h, mh + 0.4)
        self.height = max(3.0, min(h, 400.0)) if mh <= 0.0 else max(mh + 0.3, min(h, 400.0))
        self.min_height = max(0.0, mh)
        self.floors = max(1, min(60, int(round((self.height - 0.6) / FLOOR_H))))


def collect_buildings(osm):
    blds, parts = [], []
    for wid, w in osm.ways.items():
        tags = w.get("tags", {})
        if tags.get("location") == "underground" or tags.get("building") in ("no", "construction_site"):
            continue
        is_b = "building" in tags
        is_p = "building:part" in tags and tags.get("building:part") != "no"
        if not (is_b or is_p):
            continue
        poly = way_polygon(osm, w)
        if poly is None:
            continue
        for p in polys_of(poly):
            if p.area < 6.0:
                continue
            (parts if (is_p and not is_b) else blds).append(Building(wid, p, tags, is_part=is_p and not is_b))
    for rel in osm.rels:
        tags = rel.get("tags", {})
        if "building" not in tags or tags.get("type") not in ("multipolygon", "building"):
            continue
        for p in relation_polygons(osm, rel):
            if p.area >= 6.0:
                blds.append(Building(-rel["id"], p, tags))
    # Nha co "building:part" ben trong: ve cac phan, bo khoi bao ngoai (nhung van giu de dat cua).
    if parts:
        tree = STRtree([b.poly for b in blds])
        for part in parts:
            rp = part.poly.representative_point()
            for i in tree.query(rp, predicate="within"):
                b = blds[int(i)]
                if part.parent is None:
                    part.parent = b
                b.has_parts = True
                b.height = max(b.height, part.height)
                b.floors = max(b.floors, part.floors)
    return blds, parts


# ------------------------------------------------------------------------------------------
# Duong, cau can, duong ray
# ------------------------------------------------------------------------------------------

class Way:
    __slots__ = ("id", "nodes", "coords", "tags", "kind", "cls", "width", "elevated", "level", "oneway", "steps", "elev")

    def __init__(self, wid, nodes, coords, tags, kind, cls, width):
        self.id = wid
        self.nodes = nodes
        self.coords = coords
        self.tags = tags
        self.kind = kind          # "car", "ped", "rail"
        self.cls = cls
        self.width = width
        self.steps = cls == "steps"
        self.oneway = tags.get("oneway") in ("yes", "1", "true") or cls in ("motorway", "motorway_link")
        lay = layer_of(tags)
        bridge = tags.get("bridge") not in (None, "no")
        passage = tags.get("tunnel") == "building_passage" or tags.get("covered") == "yes"
        self.elevated = (bridge or lay >= 1) and not passage
        self.level = max(1, lay) * LAYER_H if self.elevated else 0.0
        self.elev = None


def classify_ways(osm):
    ways = []
    for wid, w in osm.ways.items():
        tags = w.get("tags", {})
        nds = w.get("nodes", [])
        if len(nds) < 2:
            continue
        if tags.get("area") == "yes" or tags.get("indoor") not in (None, "no"):
            continue
        tunnel = tags.get("tunnel")
        if tunnel not in (None, "no", "building_passage") or layer_of(tags) < 0 and tunnel != "building_passage":
            continue
        if tags.get("location") == "underground" or tags.get("level", "0").startswith("-"):
            continue
        hw = tags.get("highway")
        rw = tags.get("railway")
        kind = cls = None
        width = None
        if hw in CAR_WIDTH:
            kind, cls = "car", hw
            width = CAR_WIDTH[hw]
            if hw == "service" and tags.get("service") == "parking_aisle":
                width = 5.0
            lanes = num(tags.get("lanes"))
            if lanes:
                width = max(width * 0.6, lanes * 3.1)
            if hw in ("trunk", "primary") and tags.get("oneway") in ("yes", "1"):
                width = min(width, 7.5 if lanes is None else width)
        elif hw in PED_WIDTH:
            kind, cls = "ped", hw
            width = PED_WIDTH[hw]
            if tags.get("footway") == "crossing" or tags.get("crossing"):
                cls = "crossing"
                width = 4.0
        elif rw in RAIL_KINDS:
            kind, cls = "rail", rw
            width = 3.4
        if kind is None:
            continue
        wv = num(tags.get("width"))
        if wv is not None and 1.0 <= wv <= 40.0 and kind != "rail":
            width = wv
        coords = osm.coords(nds)
        if len(coords) < 2:
            continue
        ways.append(Way(wid, [n for n in nds if n in osm.nodes], coords, tags, kind, cls, width))
    return ways


def compute_elevations(ways):
    """Gan do cao cho tung dinh cua duong (0 = mat dat). Cau can co doc len xuong o dau noi voi duong mat dat."""
    ground_nodes = defaultdict(set)   # node -> cac loai duong mat dat di qua ("car", "ped", "rail")
    for w in ways:
        if not w.elevated:
            for n in w.nodes:
                ground_nodes[n].add(w.kind)
    node_elev = {}
    grades = {"car": 0.07, "rail": 0.035, "ped": 0.12}
    for w in ways:
        if not w.elevated:
            continue
        s = cumulative(w.coords)
        total = s[-1]
        a0 = w.kind != "ped" and w.kind in ground_nodes.get(w.nodes[0], ())
        a1 = w.kind != "ped" and w.kind in ground_nodes.get(w.nodes[-1], ())
        g = grades[w.kind]
        e = []
        for si in s:
            v = w.level
            if a0:
                v = min(v, g * si)
            if a1:
                v = min(v, g * (total - si))
            e.append(v)
        w.elev = e
        for n, v in zip(w.nodes, e):
            node_elev[n] = max(node_elev.get(n, 0.0), v)
    # Duong mat dat (thuong la cau thang) cham vao cau can: thanh doc len cau.
    for w in ways:
        if w.elevated:
            continue
        e0 = node_elev.get(w.nodes[0], 0.0)
        e1 = node_elev.get(w.nodes[-1], 0.0)
        if w.kind == "ped" and (e0 > 0.5 or e1 > 0.5):
            s = cumulative(w.coords)
            total = max(s[-1], 1e-3)
            w.elev = [e0 + (e1 - e0) * si / total for si in s]
            w.elevated = True
            w.level = max(e0, e1)
        else:
            w.elev = [0.0] * len(w.coords)
    return node_elev


def offset_line(coords, half):
    """Hai mep trai/phai cua dai duong (noi goc kieu mitre co gioi han)."""
    n = len(coords)
    left, right = [], []
    for i in range(n):
        if i == 0:
            dx, dy = coords[1][0] - coords[0][0], coords[1][1] - coords[0][1]
        elif i == n - 1:
            dx, dy = coords[i][0] - coords[i - 1][0], coords[i][1] - coords[i - 1][1]
        else:
            ax, ay = coords[i][0] - coords[i - 1][0], coords[i][1] - coords[i - 1][1]
            bx, by = coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1]
            la, lb = math.hypot(ax, ay) or 1.0, math.hypot(bx, by) or 1.0
            dx, dy = ax / la + bx / lb, ay / la + by / lb
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        scale = 1.0
        if 0 < i < n - 1:
            ax, ay = coords[i][0] - coords[i - 1][0], coords[i][1] - coords[i - 1][1]
            la = math.hypot(ax, ay) or 1.0
            cosang = abs(nx * (-ay / la) + ny * (ax / la))
            scale = 1.0 / max(cosang, 0.5)
        left.append((coords[i][0] + nx * half * scale, coords[i][1] + ny * half * scale))
        right.append((coords[i][0] - nx * half * scale, coords[i][1] - ny * half * scale))
    return left, right


def build_elevated(way, meshes_for, zbias, limit=1e9):
    """Cau can / doc len cau: mat tren, thanh, day, lan can va tru do.
    Chi dung phan nam trong hinh vuong |x|, |y| <= limit (vung du lieu)."""
    ramp = max(way.elev) - min(way.elev) > 0.05
    pts = densify(way.coords, 4.0) if ramp else list(way.coords)
    s_orig = cumulative(way.coords)
    s_new = cumulative(pts)
    e = np.interp(s_new, s_orig, way.elev).tolist()
    e = [v + zbias for v in e]
    half = way.width / 2.0
    left, right = offset_line(pts, half)
    top_mat = {"car": "Road", "ped": "Footway", "rail": "Rail"}[way.kind]
    thick = 0.8 if way.kind != "ped" else 0.5
    rail_h = 1.0 if way.kind == "car" else 1.15
    n_seg = len(pts) - 1
    keep = []
    for i in range(n_seg):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2.0, (pts[i][1] + pts[i + 1][1]) / 2.0
        keep.append(abs(mx) <= limit and abs(my) <= limit and max(e[i], e[i + 1]) >= 0.05)
    for i in range(n_seg):
        if not keep[i]:
            continue
        mid = ((pts[i][0] + pts[i + 1][0]) / 2.0, (pts[i][1] + pts[i + 1][1]) / 2.0)
        m = meshes_for(mid)
        za, zb = e[i], e[i + 1]
        L0, L1, R0, R1 = left[i], left[i + 1], right[i], right[i + 1]
        u0, u1 = s_new[i], s_new[i + 1]
        # mat tren (nguoc chieu kim dong ho nhin tu tren: R0, R1, L1, L0)
        add_quad(m[top_mat], (R0[0], R0[1], za), (R1[0], R1[1], zb), (L1[0], L1[1], zb), (L0[0], L0[1], za),
                 [(u0, -half), (u1, -half), (u1, half), (u0, half)])
        if way.kind == "rail":
            for off in (-0.75, 0.75):
                c0 = (pts[i][0] + (L0[0] - pts[i][0]) * off / half, pts[i][1] + (L0[1] - pts[i][1]) * off / half)
                c1 = (pts[i + 1][0] + (L1[0] - pts[i + 1][0]) * off / half, pts[i + 1][1] + (L1[1] - pts[i + 1][1]) * off / half)
                add_wall(m["Bridge"], c0, c1, za, za + 0.18, zb, zb + 0.18, u0)
                add_wall(m["Bridge"], c1, c0, zb, zb + 0.18, za, za + 0.18, u0)
        # thanh hai ben va mat day
        add_wall(m["Bridge"], R0, R1, za - thick, za, zb - thick, zb, u0)
        add_wall(m["Bridge"], L1, L0, zb - thick, zb, za - thick, za, u0)
        add_quad(m["Bridge"], (L0[0], L0[1], za - thick), (L1[0], L1[1], zb - thick),
                 (R1[0], R1[1], zb - thick), (R0[0], R0[1], za - thick),
                 [(u0, half), (u1, half), (u1, -half), (u0, -half)])
        # lan can (hai mat)
        for A, B in ((R0, R1), (L0, L1)):
            add_wall(m["Bridge"], A, B, za, za + rail_h, zb, zb + rail_h, u0)
            add_wall(m["Bridge"], B, A, zb, zb + rail_h, za, za + rail_h, u0)
    # nap o moi dau doan dang o tren cao (ca cho bi cat o ria vung du lieu)
    ends = []
    for i in range(n_seg):
        if keep[i] and (i == 0 or not keep[i - 1]):
            ends.append((i, 1))
        if keep[i] and (i == n_seg - 1 or not keep[i + 1]):
            ends.append((i + 1, -1))
    for idx, sgn in ends:
        z = e[idx]
        if z > 0.5:
            m = meshes_for(pts[idx])
            A, B = (left[idx], right[idx]) if sgn > 0 else (right[idx], left[idx])
            add_wall(m["Bridge"], A, B, z - thick, z)
    # tru do moi ~20 m
    s = 10.0
    total = s_new[-1]
    size = 0.9 if way.kind == "ped" else 1.6
    while s < total - 5.0:
        z = float(np.interp(s, s_new, e))
        x = float(np.interp(s, s_new, [p[0] for p in pts]))
        y = float(np.interp(s, s_new, [p[1] for p in pts]))
        if z - thick > 2.5 and abs(x) <= limit and abs(y) <= limit:
            k = min(range(len(pts) - 1), key=lambda j: abs(s_new[j] - s))
            dx, dy = pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]
            add_box(meshes_for((x, y))["Bridge"], x, y, 0.0, z - thick, size, size * 1.6, math.atan2(dy, dx))
        s += 20.0


# ------------------------------------------------------------------------------------------
# Dat cua, phan loai nha
# ------------------------------------------------------------------------------------------

def poi_place(tags):
    """Doi the OSM cua diem POI -> (do uu tien, loai noi that, kieu quan an)."""
    shop = tags.get("shop")
    amenity = tags.get("amenity")
    cuisine = (tags.get("cuisine") or "").lower()
    if shop == "convenience":
        return (10, KONBINI, 0)
    if tags.get("railway") == "station" or tags.get("public_transport") == "station" or tags.get("building") == "train_station":
        return (9, STATION, 0)
    if amenity == "place_of_worship" or tags.get("building") in ("shrine", "temple"):
        return (8, SHRINE, 0)
    if amenity == "karaoke_box" or tags.get("leisure") == "karaoke" or "karaoke" in (tags.get("name:en") or "").lower():
        return (7, KARAOKE, 0)
    if amenity in ("bar", "pub", "biergarten") or "izakaya" in cuisine or "yakitori" in cuisine:
        return (6, IZAKAYA, 0)
    if amenity in ("restaurant", "fast_food", "food_court"):
        sub = 1 if any(k in cuisine for k in ("ramen", "noodle", "soba", "udon")) else (2 if "sushi" in cuisine else 0)
        return (5, RESTAURANT, sub)
    if amenity in ("cafe", "ice_cream") or shop in ("coffee", "tea", "bakery", "confectionery", "pastry"):
        return (4, CAFE, 0)
    if amenity in ("bank", "atm", "bureau_de_change"):
        return (3, BANK, 0)
    if shop:
        return (2, SHOP, 0)
    if tags.get("office"):
        return (1, OFFICE, 0)
    return None


def default_place(b):
    kind = b.tags.get("building", "yes")
    r = hash01("place", b.id)
    if kind in ("train_station", "transportation"):
        return STATION, 0
    if kind in ("shrine", "temple") or b.tags.get("religion") in ("shinto", "buddhist"):
        return SHRINE, 0
    if kind in ("house", "detached", "residential", "apartments", "terrace", "dormitory", "semidetached_house"):
        return HOME, 0
    if kind in ("office",) or b.floors >= 8:
        return (OFFICE, 0) if r < 0.75 else (SHOP, 0)
    if kind in ("retail", "commercial", "yes", "mixed_use", "hotel"):
        pick = [(SHOP, 0), (RESTAURANT, 0), (RESTAURANT, 1), (CAFE, 0), (IZAKAYA, 0), (KARAOKE, 0),
                (OFFICE, 0), (HOME, 0), (HOME, 0), (RESTAURANT, 2), (SHOP, 0), (OFFICE, 0)]
        return pick[int(r * len(pick)) % len(pick)]
    return HOME, 0


STYLE_OF = {HOME: 1, OFFICE: 3, STATION: 6, SHRINE: 5}


def assign_places(blds, osm):
    pois = []
    for nid, tags in osm.node_tags.items():
        pp = poi_place(tags)
        if pp:
            pois.append((Point(osm.nodes[nid]), pp))
    # POI la way (vi du den, ga) cung tinh
    for w in osm.ways.values():
        tags = w.get("tags", {})
        pp = poi_place(tags)
        if pp and "building" not in tags:
            poly = way_polygon(osm, w)
            if poly is not None:
                pois.append((poly.representative_point(), pp))
    tree = STRtree([b.poly for b in blds])
    best = {}
    for pt, pp in pois:
        cands = tree.query(pt, predicate="within")
        if len(cands) == 0:
            near = tree.query(pt.buffer(4.0), predicate="intersects")
            cands = near[:1]
        for i in cands:
            i = int(i)
            if i not in best or pp[0] > best[i][0]:
                best[i] = pp
    for i, b in enumerate(blds):
        if i in best:
            _, b.place, b.sub = best[i]
        else:
            b.place, b.sub = default_place(b)
        if b.tags.get("religion") in ("shinto", "buddhist") or b.tags.get("amenity") == "place_of_worship":
            b.place, b.sub = SHRINE, 0
        kind = b.tags.get("building", "yes")
        if kind in ("house", "detached", "residential", "terrace"):
            b.style = 0
        elif kind in ("apartments", "dormitory"):
            b.style = 1
        elif b.place in STYLE_OF:
            b.style = STYLE_OF[b.place]
        elif b.floors >= 12:
            b.style = 4
        elif kind in ("retail",) and b.poly.area > 2500:
            b.style = 7
        else:
            b.style = 2
        b.shop = 1 if b.place in SHOPFRONT else 0


def place_door(b, bld_tree, bld_polys, road_tree, road_lines, road_area):
    """Chon canh tuong nhin ra duong gan nhat de dat cua."""
    poly = orient(b.poly, 1.0)
    ring = list(poly.exterior.coords)
    best = None
    for p0, p1 in zip(ring[:-1], ring[1:]):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        if L < 2.2:
            continue
        nx, ny = dy / L, -dx / L      # phap tuyen ra ngoai (vong nguoc chieu kim dong ho)
        mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
        probe = Point(mx + nx * 2.0, my + ny * 2.0)
        blocked = False
        for j in bld_tree.query(probe, predicate="intersects"):
            if bld_polys[int(j)] is not b.poly:
                blocked = True
                break
        if blocked:
            continue
        j = road_tree.nearest(probe)
        road = road_lines[int(j)]
        d = road.distance(probe)
        # canh dai mot chut duoc uu tien; tuong ap sat duong cung tot
        score = d - min(L, 20.0) * 0.15
        if best is None or score < best[0]:
            best = (score, p0, p1, nx, ny, road, L)
    if best is None:
        return None
    _, p0, p1, nx, ny, road, L = best
    edge = LineString([p0, p1])
    if L > 8.0:
        target = nearest_points(edge, road)[0]
        t = edge.project(target)
        t = min(max(t, 1.3), L - 1.3)
        q = edge.interpolate(t)
        x, y = q.x, q.y
    else:
        x, y = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
    x += nx * 0.02
    y += ny * 0.02
    on_road = road_area.contains(Point(x + nx * 0.3, y + ny * 0.3))
    z = 0.0 if on_road else SIDEWALK_H
    return (x, y, z, nx, ny)


# ------------------------------------------------------------------------------------------
# Ghi glb
# ------------------------------------------------------------------------------------------

def write_glb(path, name, meshes):
    binary = bytearray()
    views, accessors, prims, materials = [], [], [], []

    def add_view(data, target):
        while len(binary) % 4:
            binary.append(0)
        off = len(binary)
        binary.extend(data)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        return len(views) - 1

    def add_acc(view, ctype, count, atype, **extra):
        a = {"bufferView": view, "componentType": ctype, "count": count, "type": atype}
        a.update(extra)
        accessors.append(a)
        return len(accessors) - 1

    for mat in MATERIALS:
        m = meshes.get(mat)
        if m is None or not m.idx:
            continue
        pos = np.asarray(m.pos, dtype=np.float32)
        nrm = np.asarray(m.nrm, dtype=np.float32)
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm = (nrm / np.where(ln > 0, ln, 1.0)).astype(np.float32)
        uv = np.asarray(m.uv, dtype=np.float32)
        uv[:, 1] = -uv[:, 1]  # V huong xuong trong glTF: dao lai de "len" la +V trong Unreal
        col = np.asarray(m.col, dtype=np.uint8)
        # Unreal co the doi mau dinh sang sRGB khi nhap, nen kieu mat tien (G) va co cua hang (B)
        # duoc ghi them vao UV1 duoi dang so nguyen: u = kieu 0..7, v = 1 neu tang tret la cua hang.
        uv1 = np.stack([np.floor(col[:, 1].astype(np.float32) / 255.0 * 8.0),
                        (col[:, 2] > 127).astype(np.float32)], axis=1).astype(np.float32)
        own = [i for i, v in enumerate(m.uv1) if v is not None]
        if own:
            uv1[own] = np.asarray([m.uv1[i] for i in own], dtype=np.float32)
        has_uv2 = any(v is not None for v in m.uv2)
        if has_uv2:
            uv2 = np.asarray([v if v is not None else (0.0, 0.0) for v in m.uv2], dtype=np.float32)
        idx = np.asarray(m.idx, dtype=np.uint32)
        if idx.max() < 65535:
            idx_bytes, ictype = idx.astype(np.uint16).tobytes(), 5123
        else:
            idx_bytes, ictype = idx.tobytes(), 5125
        a_pos = add_acc(add_view(pos.tobytes(), 34962), 5126, len(pos), "VEC3",
                        min=pos.min(axis=0).tolist(), max=pos.max(axis=0).tolist())
        a_nrm = add_acc(add_view(nrm.tobytes(), 34962), 5126, len(nrm), "VEC3")
        a_uv = add_acc(add_view(uv.tobytes(), 34962), 5126, len(uv), "VEC2")
        a_col = add_acc(add_view(col.tobytes(), 34962), 5121, len(col), "VEC4", normalized=True)
        a_uv1 = add_acc(add_view(uv1.tobytes(), 34962), 5126, len(uv1), "VEC2")
        a_uv2 = add_acc(add_view(uv2.tobytes(), 34962), 5126, len(uv2), "VEC2") if has_uv2 else None
        a_idx = add_acc(add_view(idx_bytes, 34963), ictype, len(idx), "SCALAR")
        materials.append({
            "name": mat,
            "pbrMetallicRoughness": {"baseColorFactor": list(MATERIALS[mat]), "metallicFactor": 0.0, "roughnessFactor": 0.85},
        })
        attrs = {"POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv, "TEXCOORD_1": a_uv1, "COLOR_0": a_col}
        if a_uv2 is not None:
            attrs["TEXCOORD_2"] = a_uv2
        prims.append({"attributes": attrs, "indices": a_idx, "material": len(materials) - 1, "mode": 4})
    if not prims:
        return False
    gltf = {
        "asset": {"version": "2.0", "generator": "TokyoTrip build_tiles.py",
                  "copyright": "Map data (c) OpenStreetMap contributors, ODbL"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": prims}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": 0}],
    }
    while len(binary) % 4:
        binary.append(0)
    gltf["buffers"][0]["byteLength"] = len(binary)
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(binary), 0x004E4942))
        f.write(binary)
    return True


# ------------------------------------------------------------------------------------------
# Chuong trinh chinh
# ------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=DEFAULT_IN)
    ap.add_argument("--tiles", default=DEFAULT_TILES)
    ap.add_argument("--world", default=DEFAULT_WORLD)
    ap.add_argument("--facade", default=DEFAULT_FACADE, help="chi tiet mat tien (ATokyoFacadeDetail doc)")
    ap.add_argument("--atlas", default=DEFAULT_ATLAS, help="atlas.json do make_textures.py tao")
    a = ap.parse_args()
    atlas = {}
    if os.path.exists(a.atlas):
        with open(a.atlas, encoding="utf-8") as f:
            atlas = json.load(f)
    else:
        print(f"Chua co {a.atlas}: chay make_textures.py truoc de co bien hieu va man hinh.")
    t_start = time.time()

    with gzip.open(a.input, "rt", encoding="utf-8") as f:
        data = json.load(f)
    meta = data.get("tokyo_trip", {})
    lat0, lon0 = meta.get("lat", 35.6595), meta.get("lon", 139.7005)
    size = meta.get("size_m", 2 * CORE)
    core = size / 2.0
    extent = core + 150.0
    proj = make_projection(lat0, lon0)
    osm = OSM(data, proj)
    print(f"OSM: {len(osm.nodes)} diem, {len(osm.ways)} way, {len(osm.rels)} relation")

    n_tiles = int(math.ceil(extent / TILE))
    world_box = box(-extent, -extent, extent, extent)

    # ---- nha
    blds, parts = collect_buildings(osm)
    blds = [b for b in blds if world_box.contains(b.poly.representative_point())]
    parts = [p for p in parts if world_box.contains(p.poly.representative_point())]
    for b in blds + parts:
        c = b.poly.representative_point()
        b.core = abs(c.x) <= core and abs(c.y) <= core and b.tags.get("building") not in ("roof", "carport")
    assign_places(blds, osm)
    print(f"Nha: {len(blds)} (trong vung choi {sum(b.core for b in blds)}), phan nha: {len(parts)}")

    # ---- duong
    ways = classify_ways(osm)
    compute_elevations(ways)
    car_ground = [w for w in ways if w.kind == "car" and not w.elevated]
    ped_ground = [w for w in ways if w.kind == "ped" and not w.elevated]
    rail_ground = [w for w in ways if w.kind == "rail" and not w.elevated]
    elevated = [w for w in ways if w.elevated]

    def buf(w, extra=0.0):
        return LineString(w.coords).buffer(w.width / 2.0 + extra, quad_segs=4)

    parking_polys = []
    parking_spots = []
    for w in osm.ways.values():
        tags = w.get("tags", {})
        if tags.get("amenity") == "parking" and tags.get("parking", "surface") in ("surface", "lane") and \
                tags.get("location") != "underground" and layer_of(tags) >= 0 and "building" not in tags:
            poly = way_polygon(osm, w)
            if poly is not None and world_box.contains(poly.representative_point()):
                parking_polys.append(poly)

    car_area = unary_union([buf(w) for w in car_ground] + parking_polys).intersection(world_box)
    ped_streets = [w for w in ped_ground if w.cls == "pedestrian"]
    ped_area = unary_union([buf(w) for w in ped_streets]).intersection(world_box) if ped_streets else Polygon()
    road_area = unary_union([car_area, ped_area])
    # road_geo: hinh hoc dung de VE via he / bo via / loi di bo (giu nguyen nhu truoc khi co Center Gai, de cac o
    # khong cham pho giong het tung byte); road_area (da gop mat pho Center Gai) chi dung cho cac phep hoi vi tri.
    road_geo = road_area
    # pho Center Gai: mat lat bang phang tu tuong sang tuong (khong via he, khong bo via), tinh nhu long duong
    scramble_xy0 = next((osm.nodes[nid] for nid, tags in osm.node_tags.items()
                         if tags.get("name") == "渋谷駅前" and tags.get("highway") == "crossing"), None) \
        or proj(35.659482, 139.700560)
    cg = center_gai.CenterGai(osm, car_ground, blds, scramble_xy0, atlas.get("cg_signs"), hash01,
                              shop_atlas=atlas.get("cg_shop"))
    if cg.ok:
        road_area = unary_union([road_area, cg.area])
    shapely.prepare(car_area)
    shapely.prepare(road_area)
    print(f"Duong: {len(car_ground)} duong xe, {len(ped_ground)} loi di bo, {len(rail_ground)} duong ray, {len(elevated)} cau can/doc")

    bld_polys = [b.poly for b in blds]
    bld_tree = STRtree(bld_polys)
    bld_union = unary_union([b.poly for b in blds])
    shapely.prepare(bld_union)

    # ---- chia o
    tiles = {}

    def tile_key(x, y):
        ix = min(n_tiles - 1, max(-n_tiles, int(math.floor(x / TILE))))
        iy = min(n_tiles - 1, max(-n_tiles, int(math.floor(y / TILE))))
        return ix, iy

    def meshes_at(pt):
        k = tile_key(pt[0], pt[1])
        if k not in tiles:
            tiles[k] = {m: Mesh() for m in MATERIALS}
        return tiles[k]

    for ix in range(-n_tiles, n_tiles):
        for iy in range(-n_tiles, n_tiles):
            tiles[(ix, iy)] = {m: Mesh() for m in MATERIALS}

    # ---- mat duong, via he, cong vien theo tung o
    park_polys = []
    for w in osm.ways.values():
        tags = w.get("tags", {})
        if tags.get("leisure") in ("park", "garden", "playground", "dog_park") or \
                tags.get("landuse") in ("grass", "forest", "recreation_ground", "village_green", "flowerbed", "meadow") or \
                tags.get("natural") in ("wood", "scrub", "grassland", "heath"):
            poly = way_polygon(osm, w)
            if poly is not None:
                park_polys.append(poly)
    for rel in osm.rels:
        tags = rel.get("tags", {})
        if tags.get("leisure") in ("park", "garden") or tags.get("landuse") in ("grass", "forest") or tags.get("natural") == "wood":
            park_polys.extend(relation_polygons(osm, rel))
    park_area = unary_union(park_polys).intersection(world_box).difference(road_geo).difference(bld_union) \
        if park_polys else Polygon()

    foot_overlay = [w for w in ped_ground if w.cls in ("footway", "path", "steps", "cycleway", "bridleway", "track")
                    and w.tags.get("footway") != "sidewalk"]
    foot_area = unary_union([buf(w) for w in foot_overlay]).difference(road_geo).difference(bld_union) \
        if foot_overlay else Polygon()
    rail_area = unary_union([buf(w) for w in rail_ground]).difference(road_geo) if rail_ground else Polygon()

    car_lines = [LineString(w.coords) for w in car_ground]
    car_tree = STRtree(car_lines)

    def road_uv1(x, y):
        """Toa do lan duong: (lech sang trai so voi tim duong (m), quang duong doc duong (m))."""
        pt = Point(x, y)
        j = int(car_tree.nearest(pt))
        line = car_lines[j]
        s = line.project(pt)
        q = line.interpolate(s)
        q2 = line.interpolate(min(line.length, s + 0.5))
        q1 = line.interpolate(max(0.0, s - 0.5))
        tx, ty = q2.x - q1.x, q2.y - q1.y
        L = math.hypot(tx, ty) or 1.0
        off = (tx * (y - q.y) - ty * (x - q.x)) / L
        return (round(off, 3), round(s, 2))

    for (ix, iy), m in tiles.items():
        tb = box(ix * TILE, iy * TILE, (ix + 1) * TILE, (iy + 1) * TILE)
        has_cg = cg.ok and cg.area.intersects(tb)

        def cut(g):
            # chi cat mat pho Center Gai o cac o cham pho
            return g.difference(cg.area) if has_cg else g

        if has_cg:
            cg.ground(m, tb, add_flat)
        for p in polys_of(cut(car_area.intersection(tb))):
            add_flat(m["Road"], p, 0.0, uv1_fn=road_uv1)
        for p in polys_of(cut(ped_area.difference(car_area).intersection(tb))):
            add_flat(m["Footway"], p, 0.0)
        for p in polys_of(cut(tb.difference(road_geo))):
            add_flat(m["Sidewalk"], p, SIDEWALK_H)
        for p in polys_of(cut(park_area.intersection(tb))):
            add_flat(m["Park"], p, SIDEWALK_H + 0.012)
        for p in polys_of(cut(foot_area.intersection(tb))):
            add_flat(m["Footway"], p, SIDEWALK_H + 0.006)
        for p in polys_of(cut(rail_area.intersection(tb))):
            add_flat(m["Rail"], p, SIDEWALK_H + 0.02)

    # bo via (mat dung quay ve phia long duong)
    n_curb = 0
    for p in polys_of(road_geo):
        p = orient(p, 1.0)
        for ring in [p.exterior] + list(p.interiors):
            c = list(ring.coords)
            for p0, p1 in zip(c[:-1], c[1:]):
                if (abs(p0[0]) > extent - 0.01 and abs(p1[0]) > extent - 0.01) or \
                        (abs(p0[1]) > extent - 0.01 and abs(p1[1]) > extent - 0.01):
                    continue
                mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                if cg.covers(*mid):
                    continue     # mep loi di bo / duong cu nam trong mat pho Center Gai (bang phang)
                add_wall(meshes_at(mid)["Curb"], p1, p0, 0.0, SIDEWALK_H, u0=0.0)
                n_curb += 1
    # bo via quanh mat pho Center Gai: chi o cho mat pho gap via he (khong o chan tuong, khong o cho gap long duong)
    for p0, p1 in cg.curb_edges(road_geo):
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        add_wall(meshes_at(mid)["Curb"], p1, p0, 0.0, SIDEWALK_H, u0=0.0)
        n_curb += 1

    # vach ke: vach qua duong (zebra) kieu Nhat (thanh 45 cm song song voi duong xe, cach nhau 45 cm),
    # vach dung 45 cm truoc vach qua duong 2 m cho moi chieu xe (giao thong ben trai), va vach giua duong.
    # UV1 cua thanh zebra = (lech khoi giua long duong (m), 2): M_TokyoMarking lam mon son theo vet banh xe.
    n_zebra = 0
    n_stop = 0
    crossing_segs = []
    for w in ped_ground:
        if w.cls != "crossing":
            continue
        pts = w.coords
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            if L >= 1.5:
                crossing_segs.append((x0, y0, x1, y1, L, w))
    cross_lines = [LineString([(c[0], c[1]), (c[2], c[3])]) for c in crossing_segs]
    cross_tree = STRtree(cross_lines) if cross_lines else None
    for ci, (x0, y0, x1, y1, L, w) in enumerate(crossing_segs):
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        half_len = w.width / 2.0
        hw = 0.225
        ks = []
        k = 0.6
        while k < L - 0.4:
            if car_area.contains(Point(x0 + ux * k, y0 + uy * k)):
                ks.append(k)
            k += 0.9
        if not ks:
            continue
        mid = 0.5 * (ks[0] + ks[-1])
        for k in ks:
            cx, cy = x0 + ux * k, y0 + uy * k
            bar = Polygon([
                (cx - ux * hw - uy * half_len, cy - uy * hw + ux * half_len),
                (cx + ux * hw - uy * half_len, cy + uy * hw + ux * half_len),
                (cx + ux * hw + uy * half_len, cy + uy * hw - ux * half_len),
                (cx - ux * hw + uy * half_len, cy - uy * hw - ux * half_len),
            ])
            add_flat(meshes_at((cx, cy))["Marking"], orient(bar, 1.0), 0.012, uv1=(round(k - mid, 2), 2.0))
            n_zebra += 1
        # ---- vach dung: chi o duong du rong, duong xe gan nhat phai cat ngang vach qua duong
        lo, hi = ks[0] - hw, ks[-1] + hw
        if hi - lo < 5.0:
            continue
        tx, ty = -uy, ux                      # huong xe chay (vuong goc huong di bo)
        mx, my = x0 + ux * mid, y0 + uy * mid
        j = int(car_tree.nearest(Point(mx, my)))
        cw, line = car_ground[j], car_lines[j]
        sproj = line.project(Point(mx, my))
        q1 = line.interpolate(max(0.0, sproj - 1.0))
        q2 = line.interpolate(min(line.length, sproj + 1.0))
        dx, dy = q2.x - q1.x, q2.y - q1.y
        dl = math.hypot(dx, dy)
        if dl < 1e-6 or abs(dx * tx + dy * ty) / dl < 0.6:
            continue
        along = dx * tx + dy * ty
        if cw.oneway or cw.tags.get("oneway") == "-1":
            plus = (along >= 0.0) != (cw.tags.get("oneway") == "-1")
            # xe chay theo +t dung truoc vach o phia -t, va nguoc lai
            spans = [(-1.0 if plus else 1.0, lo + 0.3, hi - 0.3)]
        else:
            # giao thong ben trai: xe chay +t o nua phia -u (k < giua), xe chay -t o nua phia +u
            spans = [(-1.0, lo + 0.3, mid - 0.15), (1.0, mid + 0.15, hi - 0.3)]
        off = half_len + 2.0
        for side, a_, b_ in spans:
            if b_ - a_ < 2.0:
                continue
            ox, oy = tx * side * off, ty * side * off
            strip = LineString([(x0 + ux * a_ + ox, y0 + uy * a_ + oy),
                                (x0 + ux * b_ + ox, y0 + uy * b_ + oy)]).buffer(0.225, cap_style="flat")
            near = [int(i) for i in cross_tree.query(strip.buffer(1.0))]
            if any(crossing_segs[i][5] is not w and cross_lines[i].distance(strip) < 1.0 for i in near):
                continue
            for pp in polys_of(strip.intersection(car_area)):
                if pp.area > 0.3:
                    c = pp.representative_point()
                    add_flat(meshes_at((c.x, c.y))["Marking"], orient(pp, 1.0), 0.011)
            n_stop += 1
    print(f"Vach qua duong: {n_zebra} thanh, vach dung: {n_stop}")
    junction = defaultdict(int)
    for w in car_ground:
        for n in w.nodes:
            junction[n] += 1
    for w in car_ground:
        if w.oneway or w.width < 5.5 or w.cls in ("service", "living_street", "residential"):
            continue
        pts = densify(w.coords, 1.0)
        s = cumulative(pts)
        jpts = [Point(osm.nodes[n]) for n in w.nodes if junction[n] > 1 and n in osm.nodes]
        k = 0
        while k < len(pts) - 3:
            seg_end = min(len(pts) - 1, k + 3)
            p0, p1 = pts[k], pts[seg_end]
            mid = Point((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
            if car_area.contains(mid) and all(mid.distance(j) > 9.0 for j in jpts):
                line = LineString([p0, p1]).buffer(0.075, cap_style="flat")
                add_flat(meshes_at((mid.x, mid.y))["Marking"], orient(line, 1.0), 0.011)
            k += 8

    # cau can, doc len cau, duong ray tren cao
    for i, w in enumerate(elevated):
        build_elevated(w, meshes_at, zbias=(w.id % 7) * 0.004, limit=extent)

    # ---- nha: tuong + mai (+ tuong chan mai, may moc tren mai, ban cong)
    class Ctx:
        pass

    ctx = Ctx()
    ctx.hash01 = hash01
    ctx.meshes_at = meshes_at
    ctx.extent = extent
    ctx.ue_xy = ue_xy
    ctx.ue_yaw = ue_yaw
    sign_cells = atlas.get("signs", [])
    ctx.sign_h = [(i, c["rect"]) for i, c in enumerate(sign_cells) if c.get("horizontal")] or [(0, [0.0, 0.0, 0.25, 0.0625])]
    ctx.sign_v = [(i, c["rect"]) for i, c in enumerate(sign_cells) if not c.get("horizontal")] or [(32, [0.0, 0.5, 0.0625, 0.25])]

    def other_building(probe, b):
        for i in bld_tree.query(probe, predicate="intersects"):
            o = blds[int(i)]
            if o is not b and o.poly.intersection(probe).area > 0.3:
                return True
        return False

    ctx.other_building = other_building
    ctx.in_road = lambda x, y: car_area.contains(Point(x, y))
    ctx.faces_road = lambda x, y: road_area.distance(Point(x, y)) < 2.0

    # ---- chi tiet mat tien hinh hoc (facade_details.py): nha ben canh che tuong thi khong dat.
    # Chi tinh khoi thuc su duoc ve (vo ngoai cua nha co building:part khong ve).
    solids = [o for o in blds if not o.has_parts] + parts
    solid_tree = STRtree([o.poly for o in solids])

    def neighbor_height(probe, b):
        hmax = -1.0
        for i in solid_tree.query(probe, predicate="intersects"):
            o = solids[int(i)]
            if o is not b and o.poly.intersection(probe).area > 0.05:
                hmax = max(hmax, o.height)
        return hmax

    facade = facade_details.FacadeBuilder(
        ue_xy, ue_yaw, hash01, neighbor_height,
        near_road=lambda x, y: road_area.distance(Point(x, y)) < 3.0,
        in_road=lambda x, y: car_area.contains(Point(x, y)),
        # mat tien cua hang Center Gai dung rieng (center_gai_shops.py): khong dat nep kinh / mai che chung
        skip_shop=lambda x, y: cg.ok and cg.shops is not None and cg.shops.covers(x, y))

    def draw_building(b):
        m = meshes_at((b.poly.representative_point().x, b.poly.representative_point().y))
        color = (int(hash01("c", b.id) * 255), int((b.style + 0.5) / 8.0 * 255), 255 if b.shop else 0, 255)
        poly = orient(b.poly.simplify(0.1, preserve_topology=True), 1.0)
        if poly.is_empty or not isinstance(poly, Polygon):
            return
        z0, z1 = b.min_height, b.height
        top = props.building_top(ctx, m, b, poly, z1, color, add_wall, add_flat)
        info = (round(z1, 2), round(z0, 2))      # UV2: shader biet mai o dau (khong ve cua so tren tuong chan)
        for ring in [poly.exterior] + list(poly.interiors):
            c = list(ring.coords)
            u = 0.0
            for p0, p1 in zip(c[:-1], c[1:]):
                u = add_wall(m["Facade"], p0, p1, z0, top, u0=u, color=color, uv2=info)
        if z0 > 0.05:
            add_flat(m["Roof"], poly, z0, color, up=False)
        props.balconies(ctx, m, b, poly)
        if b.core:
            # cuc nong may lanh khong dat tren canh da co ban cong (street_props.balconies chon 1-2 canh dai nhat)
            skip = set()
            if b.style == 1 and b.floors >= 3 and b.min_height <= 0.5:
                es = sorted(props.edges_ccw(poly), key=lambda e: -e[2])[:1 + (b.floors >= 8)]
                skip = {(round(e[0][0], 2), round(e[0][1], 2)) for e in es if e[2] >= 6.0}
            facade.building(b, poly, z0, z1, top, skip)

    for b in blds:
        if not b.has_parts:
            draw_building(b)
    # Phan nha (building:part) theo kieu mat tien cua toa me; phan cao (thap tren khoi de) cua nha ga /
    # nha chung chung thanh tuong kinh. Truoc day moi phan nha deu la kieu 2 (vua trat) ke ca thap 150 m.
    for p in parts:
        par = p.parent
        p.style = par.style if par is not None else 2
        p.shop = par.shop if (par is not None and p.min_height < 0.5) else 0
        if p.height >= 45.0 and p.style in (2, 6, 7):
            p.style = 4
        draw_building(p)
    print(f"Chi tiet mat tien: {facade.buildings} toa, {len(facade.rows)} mo-dun ({facade.summary()}); "
          f"bo {facade.skipped} mo-dun tang tret Center Gai")

    # ---- cua vao nha
    road_lines = [LineString(w.coords) for w in car_ground + ped_ground]
    road_tree = STRtree(road_lines)
    doors = []
    door_spots = []
    skipped = 0
    # Center Gai: moi o cua hang tang tret co cua vao rieng (kieu 1, loai noi that theo loai cua hang);
    # cua chung cua toa nha do neu nam tren mat pho Center Gai thi bo (trung mat kinh cua hang)
    cg_rows, cg_spots = cg.shop_doors(ue_xy, ue_yaw)
    cg_door_bids = {sp_[4].id for sp_ in cg_spots}
    n_cg_replaced = 0
    for b in blds:
        if not b.core or b.poly.area < 20.0:
            continue
        d = place_door(b, bld_tree, bld_polys, road_tree, road_lines, road_area)
        if d is None:
            skipped += 1
            continue
        x, y, z, nx, ny = d
        if b.id in cg_door_bids and cg.shops.covers(x + nx * 0.3, y + ny * 0.3):
            n_cg_replaced += 1
            continue
        X, Y = ue_xy(x, y)
        # cot 9: kieu cua (0 = cua chung co khung + bien do C++ dung, 1 = cua hang Center Gai da dung trong o ban do)
        doors.append([X, Y, round(z * 100.0, 1), ue_yaw(nx, ny), b.place, b.floors, b.seed % 2147483647, b.sub, 0])
        door_spots.append((x, y, nx, ny, b))
    doors.extend(cg_rows)
    print(f"Cua: {len(doors)} (bo qua {skipped} nha bi cac nha khac bao kin; Center Gai {len(cg_rows)} cua hang, "
          f"thay {n_cg_replaced} cua chung)")
    n_canopy = facade.entrances(door_spots, SIDEWALK_H)

    # ---- poster giay dan tuong canh cua (ATokyoCity dat City_Poster, M_TokyoPoster: giay, nep nhan, goc bay theo gio)
    # Chi dan tren doan tuong lien (ca hai mep poster deu nam tren canh tuong cua chinh toa do, phia ngoai khong co nha),
    # cach cua 0,95 - 2,2 m, tam cao 1,42 m; nghieng nhe +-2,5 do nhu dan tay. So ngau nhien rieng: khong doi du lieu cu.
    posters = []
    prnd = np.random.default_rng(2026)
    poster_rate = {1: 0.5, 2: 0.45, 3: 0.65, 4: 0.6, 5: 0.5, 10: 0.18}
    for (x, y, nx, ny, b) in door_spots:
        if prnd.random() > poster_rate.get(b.place, 0.0):
            continue
        tx, ty = -ny, nx
        edge_ring = orient(b.poly, 1.0).exterior
        first = int(prnd.choice([-1, 1]))

        def wall_ok(s, side):
            for ds in (-0.26, 0.0, 0.26):
                px, py = x + tx * (s + ds) * side, y + ty * (s + ds) * side
                if edge_ring.distance(Point(px, py)) > 0.06 or not b.poly.contains(Point(px - nx * 0.08, py - ny * 0.08)):
                    return False
                for j in bld_tree.query(Point(px + nx * 0.25, py + ny * 0.25), predicate="intersects"):
                    if bld_polys[int(j)] is not b.poly:
                        return False
            return True

        def add_poster(s, side):
            px, py = x + tx * s * side, y + ty * s * side
            X, Y = ue_xy(px - nx * 0.02, py - ny * 0.02)
            z = 0.0 if road_area.contains(Point(px + nx * 0.3, py + ny * 0.3)) else SIDEWALK_H
            posters.append([X, Y, round((z + 1.42) * 100.0, 1), ue_yaw(nx, ny), int(prnd.integers(0, 8)),
                            round(float(prnd.uniform(-2.5, 2.5)), 2)])

        s1 = 0.95 + prnd.random() * 0.45
        s2 = 1.62 + prnd.random() * 0.4
        want2 = prnd.random() < 0.35
        for side in (first, -first):
            if wall_ok(s1, side):
                add_poster(s1, side)
                if want2 and wall_ok(s2, side):
                    add_poster(s2, side)
                break
    print(f"Poster dan tuong: {len(posters)}")
    print(f"Mai dua loi vao van phong / nha ga: {n_canopy}")

    # ---- khong gian trong (via he) de dat do vat
    free_area = world_box.difference(road_area).difference(bld_union)
    free_inner = free_area.buffer(-0.7)
    free_tree_polys = polys_of(free_inner)
    free_tree = STRtree(free_tree_polys) if free_tree_polys else None
    road_tree_all = STRtree(road_lines)

    def is_free(x, y):
        if free_tree is None:
            return False
        pt = Point(x, y)
        return len(free_tree.query(pt, predicate="within")) > 0

    def to_free(x, y, max_move=40.0):
        if is_free(x, y):
            return x, y
        pt = Point(x, y)
        best = None
        for i in free_tree.query(pt.buffer(max_move), predicate="intersects"):
            q = nearest_points(free_tree_polys[int(i)], pt)[0]
            d = q.distance(pt)
            if best is None or d < best[0]:
                best = (d, q.x, q.y)
        return (best[1], best[2]) if best else (x, y)

    def face_road(x, y):
        pt = Point(x, y)
        j = road_tree_all.nearest(pt)
        q = nearest_points(road_lines[int(j)], pt)[0]
        return q.x - x, q.y - y

    # ---- den duong
    lamps = []
    lamp_pts = []
    lamp_grid = defaultdict(list)

    def near_lamp(x, y, r):
        gx, gy = int(x // 20), int(y // 20)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (lx, ly) in lamp_grid[(gx + dx, gy + dy)]:
                    if (lx - x) ** 2 + (ly - y) ** 2 < r * r:
                        return True
        return False

    for w in sorted(car_ground + [p for p in ped_ground if p.cls == "pedestrian"], key=lambda w: -w.width):
        if w.width < 3.4:
            continue
        pts = w.coords
        s = cumulative(pts)
        total = s[-1]
        k = 6.0
        side = 1 if hash01("lampside", w.id) < 0.5 else -1
        while k < total:
            x = float(np.interp(k, s, [p[0] for p in pts]))
            y = float(np.interp(k, s, [p[1] for p in pts]))
            j = min(len(pts) - 2, max(0, int(np.searchsorted(s, k)) - 1))
            dx, dy = pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            for sgn in ((side, -side) if w.width >= 7.0 else (side,)):
                off = w.width / 2.0 + 0.8
                lx, ly = x + nx * off * sgn, y + ny * off * sgn
                if abs(lx) > extent or abs(ly) > extent:
                    continue
                if not is_free(lx, ly) or near_lamp(lx, ly, 14.0):
                    continue
                X, Y = ue_xy(lx, ly)
                lamps.append([X, Y, ue_yaw(-nx * sgn, -ny * sgn)])
                lamp_grid[(int(lx // 20), int(ly // 20))].append((lx, ly))
                lamp_pts.append((lx, ly))
            k += LAMP_STEP
    if cg.ok:
        # cot den rieng cua Center Gai (kieu 1: hinh hoc nam trong o ban do, C++ chi bat den diem)
        lamps.extend(cg.lamp_rows(ue_xy, ue_yaw))
        for (lx, ly, _, _, _) in cg.lamps:
            lamp_grid[(int(lx // 20), int(ly // 20))].append((lx, ly))
            lamp_pts.append((lx, ly))
    print(f"Den duong: {len(lamps)} (Center Gai {len(cg.lamps)})")

    # ---- may ban nuoc, hom thu
    vending, postboxes = [], []
    taken = []

    def spot_ok(x, y, r=2.5):
        return is_free(x, y) and all((x - a) ** 2 + (y - b) ** 2 > r * r for a, b in taken) and not near_lamp(x, y, 1.5)

    for nid, tags in osm.node_tags.items():
        x, y = osm.nodes[nid]
        if abs(x) > core or abs(y) > core:
            continue
        if tags.get("amenity") == "vending_machine" and tags.get("vending", "drinks") in ("drinks", "food", "ice_cream", "coffee"):
            x, y = to_free(x, y, 6.0)
            if spot_ok(x, y, 1.2):
                fx, fy = face_road(x, y)
                vending.append([*ue_xy(x, y), ue_yaw(fx, fy), int(hash01("v", nid) * 4)])
                taken.append((x, y))
        elif tags.get("amenity") == "post_box":
            x, y = to_free(x, y, 6.0)
            if spot_ok(x, y, 1.2):
                fx, fy = face_road(x, y)
                postboxes.append([*ue_xy(x, y), ue_yaw(fx, fy)])
                taken.append((x, y))
    # them may ban nuoc canh cua nha (o Nhat gan nhu goc pho nao cung co)
    for (x, y, nx, ny, b) in door_spots:
        r = hash01("vend", b.id)
        if r > 0.16:
            continue
        tx, ty = -ny, nx
        side = 1.0 if r < 0.08 else -1.0
        vx, vy = x + tx * 1.7 * side + nx * 0.5, y + ty * 1.7 * side + ny * 0.5
        # mat truoc may (cach tuong ~1 m) phai nam tren via he trong
        if spot_ok(vx + nx * 0.6, vy + ny * 0.6) and not bld_union.contains(Point(vx, vy)):
            vending.append([*ue_xy(vx, vy), ue_yaw(nx, ny), int(hash01("vc", b.id) * 4)])
            taken.append((vx, vy))
    # them hom thu de moi ~150 m co mot cai
    for (x, y, nx, ny, b) in door_spots:
        if hash01("post", b.id) > 0.05:
            continue
        px, py = x + nx * 1.5 - ny * 2.6, y + ny * 1.5 + nx * 2.6
        far = all((px * 100 - q[0]) ** 2 + (-py * 100 - q[1]) ** 2 > 12000.0 ** 2 for q in postboxes)
        if far and spot_ok(px, py):
            fx, fy = face_road(px, py)
            postboxes.append([*ue_xy(px, py), ue_yaw(fx, fy)])
            taken.append((px, py))
    print(f"May ban nuoc: {len(vending)}, hom thu: {len(postboxes)}")

    # ---- do vat duong pho (street_props.py)
    scramble_pt = None
    for nid, tags in osm.node_tags.items():
        if tags.get("name") == "渋谷駅前" and tags.get("highway") == "crossing":
            scramble_pt = osm.nodes[nid]
            break
    ctx.scramble = scramble_pt or proj(35.659482, 139.700560)
    ctx.is_free = is_free
    ctx.near_lamp = near_lamp
    door_grid = defaultdict(list)
    for (dx_, dy_, _, _, _) in door_spots:
        door_grid[(int(dx_ // 10), int(dy_ // 10))].append((dx_, dy_))

    def near_door(x, y, r):
        gx, gy = int(x // 10), int(y // 10)
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                for (qx, qy) in door_grid[(gx + ox, gy + oy)]:
                    if (qx - x) ** 2 + (qy - y) ** 2 < r * r:
                        return True
        return False

    ctx.near_door = near_door

    def pole_ok(x, y):
        pt = Point(x, y)
        return not car_area.contains(pt) and not bld_union.intersects(pt.buffer(0.25)) and not near_lamp(x, y, 1.0) \
            and not cg.contains(x, y)

    ctx.pole_ok = pole_ok

    def on_road(x, y):
        return car_area.contains(Point(x, y))

    def ground_z(x, y):
        """Do cao mat dat: long duong va mat pho Center Gai = 0, con lai la via he."""
        return 0.0 if (cg.contains(x, y) or on_road(x, y)) else SIDEWALK_H

    ctx.on_road = on_road
    ctx.ground_z = ground_z

    def blocked(x0, y0, x1, y1):
        ln = LineString([(x0, y0), (x1, y1)])
        for i in bld_tree.query(ln, predicate="intersects"):
            if blds[int(i)].poly.intersection(ln).length > 0.4:
                return True
        return False

    ctx.blocked = blocked
    crossings = [w for w in ped_ground if w.cls == "crossing"]
    crossing_lines = [LineString(w.coords) for w in crossings] or [LineString([(1e6, 1e6), (1e6 + 1, 1e6)])]
    crossing_tree = STRtree(crossing_lines)
    junction_pts = defaultdict(list)
    for w in car_ground:
        for n in w.nodes:
            if junction[n] > 1 and n in osm.nodes:
                jx, jy = osm.nodes[n]
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        junction_pts[(int(jx // 30) + ox, int(jy // 30) + oy)].append((jx, jy))
    # nha mat pho Center Gai da co bien hieu rieng day dac (center_gai.py)
    n_blade, n_wsign, n_rsign = props.shop_signs(ctx, [d for d in door_spots if d[4].id not in cg.front_ids], None)
    screen_rows = props.screens(ctx, [b for b in blds if b.core])
    cg_stats = cg.dress(ctx, screen_rows)
    n_poles, n_spans = props.utility_poles(ctx, car_ground)
    n_heads = props.traffic_signals(ctx, osm, car_ground)
    n_rails = props.guard_rails(ctx, car_ground, crossing_tree, crossing_lines, junction_pts)
    n_tactile = props.tactile_strips(ctx, crossings)
    n_manhole = props.manholes(ctx, car_ground, crossing_tree)
    tree_rows = props.trees(ctx, osm, car_ground, park_area, crossing_tree)
    bus_rows = props.buses(ctx, osm, car_ground, car_tree, car_lines)
    print(f"Bien hieu: {n_blade} bien dung, {n_wsign} bien ngang, {n_rsign} bien tren mai; man hinh LED: {len(screen_rows)}")
    print(f"Cot dien: {n_poles} ({n_spans} nhip day), den giao thong: {n_heads}, rao: {n_rails} doan, "
          f"gach dan duong: {n_tactile}, nap cong: {n_manhole}, cay: {len(tree_rows)}, xe buyt: {len(bus_rows)}")

    # ---- cho dau xe (bai do mat dat)
    for poly in parking_polys:
        if poly.area < 25.0:
            continue
        rect = poly.minimum_rotated_rectangle
        c = list(rect.exterior.coords)
        e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
        e2 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
        long_e = e1 if math.hypot(*e1) >= math.hypot(*e2) else e2
        short_len = min(math.hypot(*e1), math.hypot(*e2))
        long_len = max(math.hypot(*e1), math.hypot(*e2))
        ux, uy = long_e[0] / long_len, long_e[1] / long_len
        rp = poly.representative_point()
        # xe dat ngang theo canh ngan neu bai hep va dai
        if short_len < 7.0:
            n = max(1, min(6, int(long_len // 3.0)))
            for i in range(n):
                t = (i + 0.5) / n - 0.5
                x, y = rp.x + ux * t * long_len * 0.8, rp.y + uy * t * long_len * 0.8
                if poly.contains(Point(x, y)):
                    parking_spots.append([*ue_xy(x, y), ue_yaw(-uy, ux)])
        else:
            parking_spots.append([*ue_xy(rp.x, rp.y), ue_yaw(ux, uy)])
    print(f"Cho dau xe: {len(parking_spots)} (tu {len(parking_polys)} bai do)")

    # ---- diem dong dau
    def find_node(names, tag=None):
        for nid, tags in osm.node_tags.items():
            if tags.get("name") in names and (tag is None or tags.get(tag[0]) == tag[1]):
                return osm.nodes[nid]
        return None

    def find_way(names, near=None):
        found = None
        for w in osm.ways.values():
            if w.get("tags", {}).get("name") in names:
                c = osm.coords(w.get("nodes", []))
                if not c:
                    continue
                if near is None:
                    return c
                d = min(math.hypot(p[0] - near[0], p[1] - near[1]) for p in (c[0], c[-1]))
                if found is None or d < found[0]:
                    found = (d, c)
        return found[1] if found else None

    scramble_xy = find_node(["渋谷駅前"], ("highway", "crossing")) or proj(35.659482, 139.700560)
    stamps = []
    spawn = None
    for sid, how, (flat, flon) in STAMPS:
        pos = None
        way_pts = None
        if "node_name" in how:
            pos = find_node(how["node_name"], how.get("tag"))
        if pos is None and "way_name" in how:
            way_pts = find_way(how["way_name"], scramble_xy if sid == 3 else None)
            if sid == 3:
                # Pho co the bi chia nhieu way: noi lai roi lay diem cach dau pho (phia giao lo) ~50 m.
                segs = [LineString(osm.coords(w["nodes"])) for w in osm.ways.values()
                        if w.get("tags", {}).get("name") in how["way_name"] and len(osm.coords(w.get("nodes", []))) >= 2]
                merged = linemerge(segs) if segs else None
                lines = list(getattr(merged, "geoms", [merged])) if merged is not None and not merged.is_empty else []
                if lines:
                    sp = Point(scramble_xy)
                    line = min(lines, key=lambda ln: min(Point(ln.coords[0]).distance(sp), Point(ln.coords[-1]).distance(sp)))
                    if Point(line.coords[-1]).distance(sp) < Point(line.coords[0]).distance(sp):
                        line = LineString(list(line.coords)[::-1])
                    way_pts = list(line.coords)
            if way_pts:
                if sid == 3:
                    line = LineString(way_pts)
                    q = line.interpolate(min(50.0, line.length * 0.5))
                    q2 = line.interpolate(min(52.0, line.length * 0.55))
                    pos = (q.x, q.y)
                    tx, ty = q2.x - q.x, q2.y - q.y
                    L = math.hypot(tx, ty) or 1.0
                    stamps.append([*ue_xy(q.x, q.y), ue_yaw(-ty / L, tx / L), sid])
                    continue
                pos = Polygon(way_pts).representative_point().coords[0] if len(way_pts) >= 4 and way_pts[0] == way_pts[-1] \
                    else LineString(way_pts).interpolate(0.5, normalized=True).coords[0]
        if pos is None:
            pos = proj(flat, flon)
        x, y = pos
        if sid == 0:
            x, y = to_free(x, y, 60.0)
            yaw = ue_yaw(scramble_xy[0] - x, scramble_xy[1] - y)
        elif sid in (1, 2):
            # tuong dung sau ban dong dau 2,3 m: chon huong thoang, uu tien nhin ve giao lo
            dist = 2.3 if sid == 1 else 2.5
            best = None
            for k in range(24):
                ang = k * math.pi / 12.0
                dx, dy = math.cos(ang), math.sin(ang)
                sx, sy = x + dx * dist, y + dy * dist
                if not is_free(sx, sy) or not is_free(sx + dx, sy + dy):
                    continue
                vx, vy = scramble_xy[0] - x, scramble_xy[1] - y
                vl = math.hypot(vx, vy) or 1.0
                score = dx * vx / vl + dy * vy / vl
                if best is None or score > best[0]:
                    best = (score, sx, sy, dx, dy)
            if best is None:
                sx, sy = to_free(x + dist, y, 20.0)
                best = (0, sx, sy, 1.0, 0.0)
            _, x, y, dx, dy = best
            yaw = ue_yaw(dx, dy)
            if sid == 1:
                spawn = (x + dx * 3.0, y + dy * 3.0, scramble_xy)
        else:
            x, y = to_free(x, y, 60.0)
            fx, fy = face_road(x, y)
            yaw = ue_yaw(fx, fy)
        stamps.append([*ue_xy(x, y), yaw, sid])
    stamps.sort(key=lambda s: s[3])
    for st in stamps:
        # ban dong dau dat tren mat pho Center Gai (bang mat duong) thay vi do cao via he: cot 5 = Z (cm)
        if cg.contains(st[0] / 100.0, -st[1] / 100.0):
            st.append(0.0)
    print("Diem dong dau:", ", ".join(f"#{s[3]} ({s[0] / 100:.0f}, {-s[1] / 100:.0f}) m" for s in stamps))

    if spawn is None:
        spawn = (scramble_xy[0] + 15.0, scramble_xy[1] - 15.0, scramble_xy)
    sx, sy = to_free(spawn[0], spawn[1], 20.0)
    spawn_row = [*ue_xy(sx, sy), round((SIDEWALK_H + 1.2) * 100.0, 1), ue_yaw(scramble_xy[0] - sx, scramble_xy[1] - sy)]

    # ---- xe xuat phat: lan trai cua duong lon gan diem xuat phat (Nhat di ben trai)
    car_spawn = None
    best = None
    for w in car_ground:
        if w.width < 6.0 or w.cls in ("service",):
            continue
        line = LineString(w.coords)
        d = line.distance(Point(sx, sy))
        if d < 12.0 or d > 200.0:
            continue
        t = line.project(Point(sx, sy))
        t = min(max(t, 8.0), max(8.0, line.length - 8.0))
        q = line.interpolate(t)
        q2 = line.interpolate(min(line.length, t + 2.0))
        dx, dy = q2.x - q.x, q2.y - q.y
        L = math.hypot(dx, dy) or 1.0
        dx, dy = dx / L, dy / L
        off = 0.0 if w.oneway else w.width / 4.0
        cx, cy = q.x - dy * off, q.y + dx * off   # lech sang trai huong chay
        if not car_area.contains(Point(cx, cy)) or bld_union.contains(Point(cx, cy)):
            continue
        if best is None or d < best[0]:
            best = (d, cx, cy, dx, dy)
    if best:
        car_spawn = [*ue_xy(best[1], best[2]), ue_yaw(best[3], best[4])]

    # ---- ghi o
    os.makedirs(a.tiles, exist_ok=True)
    for f in os.listdir(a.tiles):
        if f.endswith(".glb"):
            os.remove(os.path.join(a.tiles, f))
    tile_rows = []
    total_tris = 0
    per_mat = defaultdict(int)
    for (ix, iy) in sorted(tiles):
        m = tiles[(ix, iy)]
        col, row = ix + n_tiles, n_tiles - 1 - iy     # hang 0 o phia bac
        name = f"T_{col:02d}_{row:02d}"
        path = os.path.join(a.tiles, name + ".glb")
        if not write_glb(path, name, m):
            continue
        tris = sum(mm.tris() for mm in m.values())
        total_tris += tris
        for k, mm in m.items():
            per_mat[k] += mm.tris()
        allp = [p for mm in m.values() for p in mm.pos]
        arr = np.asarray(allp, dtype=np.float64)
        # glTF (x, len, nam) -> Unreal cm (X = dong, Y = nam, Z = len)
        mn = [arr[:, 0].min() * 100.0, arr[:, 2].min() * 100.0, arr[:, 1].min() * 100.0]
        mx = [arr[:, 0].max() * 100.0, arr[:, 2].max() * 100.0, arr[:, 1].max() * 100.0]
        tile_rows.append({"name": name, "file": "Tiles/" + name + ".glb", "tris": tris,
                          "min": [round(v, 1) for v in mn], "max": [round(v, 1) for v in mx]})
    print(f"O ban do: {len(tile_rows)} file .glb, {total_tris} tam giac")
    print("  theo vat lieu:", ", ".join(f"{k} {v}" for k, v in per_mat.items() if v))

    place_count = defaultdict(int)
    for d in doors:
        place_count[PLACE_NAMES[d[4]]] += 1
    world = {
        "version": 1,
        "attribution": "Map data (c) OpenStreetMap contributors, ODbL 1.0 - https://www.openstreetmap.org/copyright",
        "origin": {"lat": lat0, "lon": lon0},
        "units": "cm; X = east, Y = south, Z = up; yaw 0 = east, 90 = south",
        "sidewalk_cm": round(SIDEWALK_H * 100.0, 1),
        "bounds": [round(-extent * 100.0), round(-extent * 100.0), round(extent * 100.0), round(extent * 100.0)],
        "core_m": core,
        "tile_size_m": TILE,
        "tiles": tile_rows,
        "doors": doors,
        "lamps": lamps,
        "vending": vending,
        "postboxes": postboxes,
        "parking": parking_spots,
        "stamps": stamps,
        "spawn": spawn_row,
        "car_spawn": car_spawn or [*ue_xy(scramble_xy[0] + 20.0, scramble_xy[1]), 0.0],
        "scramble": [*ue_xy(*scramble_xy)],
        "trees": tree_rows,
        "posters": posters,
        "buses": bus_rows,
        "screens": screen_rows,
        "infos": cg.info_rows(ue_xy, ue_yaw),
        "screen_frames": [f["avg"] for f in atlas.get("screens", [])],
        "stats": {
            "buildings": len(blds), "buildings_core": sum(b.core for b in blds), "doors": len(doors),
            "places": dict(place_count), "triangles": total_tris, "tiles": len(tile_rows),
            "lamps": len(lamps), "vending": len(vending), "postboxes": len(postboxes), "parking": len(parking_spots),
            "curb_segments": n_curb, "zebra_bars": n_zebra, "stop_lines": n_stop,
            "facade_modules": len(facade.rows), "blade_signs": n_blade, "wall_signs": n_wsign,
            "roof_signs": n_rsign, "screens": len(screen_rows), "poles": n_poles, "wire_spans": n_spans,
            "signal_heads": n_heads, "guard_rails": n_rails, "tactile": n_tactile, "manholes": n_manhole,
            "trees": len(tree_rows), "buses": len(bus_rows), "posters": len(posters), **cg_stats,
        },
    }
    os.makedirs(os.path.dirname(a.world), exist_ok=True)
    with open(a.world, "w", encoding="utf-8") as f:
        json.dump(world, f, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.dirname(a.facade), exist_ok=True)
    bin_name = facade.write(a.facade)
    bin_path = os.path.join(os.path.dirname(a.facade), bin_name)
    print(f"Da ghi {a.facade} + {bin_name}: {len(facade.rows)} mo-dun mat tien ({os.path.getsize(bin_path) / 1e6:.1f} MB)")
    print("Cua theo loai:", dict(place_count))
    print(f"Da ghi {a.world} ({time.time() - t_start:.1f} s)")


if __name__ == "__main__":
    main()
