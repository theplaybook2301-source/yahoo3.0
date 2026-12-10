"""Pho Center Gai (渋谷センター街) dung lai theo anh chup that, goi tu build_tiles.py.

Anh doi chieu (Wikimedia Commons, chi dung de so sanh, khong dua vao game): xem docs/CENTER_GAI.md.
Toa do vao: met (x = dong, y = bac, z = len). s = quang duong doc pho tinh tu dau pho phia nga tu
Scramble, cung cach tinh voi diem dong dau #3 trong build_tiles.py.

Nhung gi anh that cho thay va duoc dung lai o day:
  * mat pho bang phang tu tuong nha ben nay sang tuong nha ben kia, khong co bo via:
    giua pho la dai gach nung xep xuong ca 45 do rong ~5.6 m (slot CGBrick), hai ben lat gach chu nhat
    xam be xep so le doc pho (slot CGPaver), ngan cach bang dai da trang rong 30 cm (slot Curb);
    song thoat nuoc bang gang nam sat dai da;
  * cong vom o dau pho: hai cot xam, canh vom trang to uon cong vao trong pho, chu doc "渋谷センター街"
    tren canh (sang ve dem), bang ron treo giua hai canh;
  * cot den rieng cua pho, so le hai ben, sat mat nha: cot xam, dai son xanh la, bang ron tron "Welcome",
    bien ten pho trang bo tron (sang ve dem), 4 bong den cau; den diem cua cot nay do C++ bat
    (hang "lamps" kieu 1 trong shibuya_world.json);
  * bien doc nhieu tang day dac o hai dau moi mat nha, bien ngang tren cua hang va tren cac tang,
    tranh quang cao lon, den pha gan tuong, day dien cheo qua pho.
Mat do bien hieu va vi tri cot den lay tu ty le trong anh, vi tri tuong nha lay tu OpenStreetMap.
"""
import math

import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, substring, unary_union

import center_gai_infra
import center_gai_shops
import street_props as sp

NAME = "渋谷センター街"
PAVED = ("paving_stones", "sett", "unhewn_cobblestone", "bricks", "paved")
S_START = 40.0        # mat lat bat dau o goc toa QFRONT (truoc do la quang truong nga tu)
GATE_S = 50.0         # cong vom (giua goc QFRONT va mui toa doi dien)
HALF = 7.5            # nua be rong toi da cua mat pho (tuong nha gan hon thi dung o tuong)
STRIP = 2.8           # nua be rong dai gach xuong ca o giua
BAND = 0.30           # be rong dai da trang
LAMP_STEP = 19.0      # khoang cach cot den doc pho (so le hai ben)
LAMP_FROM_WALL = 1.3  # cot den cach mat nha
WIRE_STEP = 23.0      # khoang cach cac nhip day dien qua pho
BLADE_Z0 = 4.35       # bien doc bat dau tren mat tien cua hang tang tret (go tren 4,16 m)

# Che do phat sang cua slot CGSign (UV1.x): >= 0 bien thuong (sang ca ngay lan dem),
# -1 = chi sang ve dem (bong den, bien ten pho, chu cong vom), -2 = khong bao gio sang (son, vai)
LIT_NIGHT, UNLIT = -1.0, -2.0


def _polys(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon) and not g.is_empty]


def _norm(v):
    ln = math.sqrt(sum(c * c for c in v))
    return tuple(c / ln for c in v) if ln > 1e-12 else tuple(0.0 for _ in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _flipv(rect):
    """O atlas (u, v, du, dv; v tinh tu dinh anh) -> 4 goc UV theo quy uoc cua street_props.face
    (truyen -v vi write_glb dao dau V): duoi trai, duoi phai, tren phai, tren trai."""
    u0, v0, du, dv = rect
    return [(u0, -(v0 + dv)), (u0 + du, -(v0 + dv)), (u0 + du, -v0), (u0, -v0)]


class CenterGai:
    def __init__(self, osm, car_ground, blds, scramble_xy, atlas, hash01, shop_atlas=None):
        self.ok = False
        self.atlas = atlas or {}
        self.shop_atlas = shop_atlas or {}
        self.gate_posts = []
        self.shops = None
        self.infra = None
        self.h01 = hash01
        self.lamps = []
        self.front_ids = set()
        self.area = Polygon()
        segs, paved, self.way_ids = [], [], set()
        for wid, w in osm.ways.items():
            tags = w.get("tags", {})
            if tags.get("name") != NAME:
                continue
            c = osm.coords(w.get("nodes", []))
            if len(c) < 2:
                continue
            ln = LineString(c)
            segs.append(ln)
            self.way_ids.add(wid)
            if tags.get("surface") in PAVED:
                paved.append(ln)
        if not segs or not paved:
            print(f"Center Gai: khong tim thay way '{NAME}' lat gach trong OSM - bo qua")
            return
        merged = linemerge(segs)
        lines = [g for g in getattr(merged, "geoms", [merged]) if isinstance(g, LineString)]
        spt = Point(scramble_xy)
        line = min(lines, key=lambda g: min(Point(g.coords[0]).distance(spt), Point(g.coords[-1]).distance(spt)))
        if Point(line.coords[-1]).distance(spt) < Point(line.coords[0]).distance(spt):
            line = LineString(list(line.coords)[::-1])
        self.line = line
        s_vals = [line.project(Point(p)) for ln in paved if ln.distance(line) < 0.5 for p in (ln.coords[0], ln.coords[-1])]
        if not s_vals:
            return
        self.s0 = max(S_START, min(s_vals))
        self.s1 = max(s_vals)
        if self.s1 - self.s0 < 40.0:
            return
        self.axis = substring(line, self.s0, self.s1)

        # ---- mat pho: dai quanh truc, tru nha va cac duong xe khac cat ngang (giu nhua)
        raw = self.axis.buffer(HALF, cap_style="flat", quad_segs=6)
        self.near_blds = [b for b in blds if b.poly.intersects(raw.buffer(1.0))]
        # chi nha cham dat moi chan mat pho (mai che, cau noi tren cao thi mat pho van chay ben duoi)
        walls = [b.poly for b in self.near_blds
                 if b.min_height <= 0.5 and b.tags.get("building") not in ("roof", "carport")]
        self.bu = unary_union(walls) if walls else Polygon()
        shapely.prepare(self.bu)
        # duong xe cat ngang qua pho giu mat nhua; duong cut / ngo chi cham vao pho thi mat lat chay qua
        # (khong de lai "vet can" tron cua dau duong tren nen gach)
        others = []
        for w in car_ground:
            if w.id in self.way_ids:
                continue
            ln = LineString(w.coords)
            if ln.distance(self.axis) < HALF + w.width and self._crosses(ln, raw):
                others.append(ln.buffer(w.width / 2.0, quad_segs=4))
        area = raw.difference(self.bu)
        if others:
            area = area.difference(unary_union(others))
        touch = self.axis.buffer(STRIP)
        keep = [p for p in _polys(area) if p.intersects(touch) and p.area > 1.0]
        if not keep:
            return
        self.area = unary_union(keep)
        shapely.prepare(self.area)
        self.near_area = self.area.buffer(0.15)
        shapely.prepare(self.near_area)
        c_buf = self.axis.buffer(STRIP, cap_style="flat", quad_segs=6)
        b_buf = self.axis.buffer(STRIP + BAND, cap_style="flat", quad_segs=6)
        self.centre = self.area.intersection(c_buf)
        self.band = self.area.intersection(b_buf).difference(c_buf)
        self.sides = self.area.difference(b_buf)
        self._make_frames()
        self._place_lamps()
        self.fronts = self.frontages()
        # nha mat pho: build_tiles bo bien hieu chung cua cac nha nay (pho co bo bien hieu rieng day dac)
        self.front_ids = {b.id for (b, _, _) in self.fronts}
        q, t, n = self.frame_at(GATE_S)
        self.gate_posts = [(q[0] + n[0] * sg * off, q[1] + n[1] * sg * off) for sg, off in self._gate_offsets().items()]
        # mat tien cua hang tang tret (center_gai_shops.py): chia o truoc de build_tiles biet vi tri cua vao
        self.shop_faces = self._shop_faces(car_ground)
        self.shops = center_gai_shops.ShopFronts(self)
        self.shops.plan([(x, y) for (x, y, _, _, _) in self.lamps] + self.gate_posts)
        # ha tang: cot dien mieng ngo, bien giao thong, coc chan, bang ban do, bien hieu sach (center_gai_infra.py)
        self.infra = center_gai_infra.StreetInfra(self)
        self.ok = True
        print(f"Center Gai: s {self.s0:.0f}-{self.s1:.0f} m, mat pho {self.area.area:.0f} m2 "
              f"(gach xuong ca {self.centre.area:.0f} m2), {len(self.lamps)} cot den")

    # ------------------------------------------------------------------------------------------
    # Hinh hoc doc pho
    # ------------------------------------------------------------------------------------------

    def _crosses(self, ln, raw):
        """Duong ln di xuyen qua mat pho (co doan nam ca hai ben truc pho)?"""
        outside = ln.difference(raw.buffer(0.5))
        sides = set()
        for g in getattr(outside, "geoms", [outside]):
            if g.is_empty or g.length < 1.0:
                continue
            p = g.interpolate(0.5, normalized=True)
            s = self.line.project(p)
            if s < self.s0 - 1.0 or s > self.s1 + 1.0:
                continue
            q, t, n = self.frame_at(s)
            sides.add((p.x - q[0]) * n[0] + (p.y - q[1]) * n[1] > 0.0)
        return len(sides) == 2

    def frame_at(self, s):
        """Diem tren truc pho, huong doc pho t va phap tuyen trai n tai quang duong s."""
        L = self.line.length
        s = min(max(s, 0.0), L)
        q = self.line.interpolate(s)
        a = self.line.interpolate(max(0.0, s - 1.0))
        b = self.line.interpolate(min(L, s + 1.0))
        t = _norm((b.x - a.x, b.y - a.y))
        return (q.x, q.y), t, (-t[1], t[0])

    def wall_dist(self, x, y, dx, dy, max_d=12.0):
        """Khoang cach tu (x, y) theo huong (dx, dy) toi tuong nha gan nhat (None neu khong cham)."""
        ray = LineString([(x, y), (x + dx * max_d, y + dy * max_d)])
        hit = ray.intersection(self.bu)
        if hit.is_empty:
            return None
        return Point(x, y).distance(hit)

    def contains(self, x, y):
        return self.ok and self.area.contains(Point(x, y))

    def covers(self, x, y):
        """Diem nam trong (hoac sat mep trong 15 cm) mat pho."""
        return self.ok and self.near_area.contains(Point(x, y))

    def curb_edges(self, road_geo):
        """Cac canh vong ngoai mat pho (nguoc chieu kim dong ho) can bo via: phia ngoai la via he cao 15 cm,
        khong phai tuong nha (chan tuong khong ve bo via de khong trung mat voi tuong) va khong phai long duong."""
        if not self.ok:
            return []
        out = []
        for p in _polys(self.area):
            p = orient(p, 1.0)
            for ring in [p.exterior] + list(p.interiors):
                c = list(ring.coords)
                for p0, p1 in zip(c[:-1], c[1:]):
                    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                    L = math.hypot(dx, dy)
                    if L < 1e-3:
                        continue
                    mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
                    probe = Point(mx + dy / L * 0.1, my - dx / L * 0.1)   # ben phai = phia ngoai vong CCW
                    if self.bu.intersects(Point(mx, my).buffer(0.05)) or road_geo.contains(probe):
                        continue
                    out.append((p0, p1))
        return out

    def _make_frames(self):
        """Chia mat pho theo tung doan truc (duong phan giac o cho re): UV0 cua moi phan chay doc pho
        (u = doc pho, v = ngang pho, tinh bang met) de gach xuong ca va gach so le xep dung huong."""
        pts = list(self.axis.simplify(1.0).coords)
        W = HALF + 3.0
        segs = []
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            t = _norm((b[0] - a[0], b[1] - a[1]))
            segs.append((a, b, t, (-t[1], t[0])))
        miters = []
        for k in range(len(pts)):
            if k == 0 or k == len(pts) - 1:
                n = segs[0][3] if k == 0 else segs[-1][3]
                miters.append(n)
                continue
            n0, n1 = segs[k - 1][3], segs[k][3]
            m = _norm((n0[0] + n1[0], n0[1] + n1[1]))
            c = max(0.5, m[0] * n1[0] + m[1] * n1[1])
            miters.append((m[0] / c, m[1] / c))
        self.frames = []
        covered = Polygon()
        acc = 0.0
        for i, (a, b, t, n) in enumerate(segs):
            ext0 = 2.0 if i == 0 else 0.0
            ext1 = 2.0 if i == len(segs) - 1 else 0.0
            a2 = (a[0] - t[0] * ext0, a[1] - t[1] * ext0)
            b2 = (b[0] + t[0] * ext1, b[1] + t[1] * ext1)
            ma, mb = miters[i], miters[i + 1]
            quad = Polygon([(a2[0] + ma[0] * W, a2[1] + ma[1] * W), (a2[0] - ma[0] * W, a2[1] - ma[1] * W),
                            (b2[0] - mb[0] * W, b2[1] - mb[1] * W), (b2[0] + mb[0] * W, b2[1] + mb[1] * W)]).buffer(0)
            region = quad.difference(covered) if not covered.is_empty else quad
            covered = covered.union(quad)
            self.frames.append([region, a, t, n, acc])
            acc += math.hypot(b[0] - a[0], b[1] - a[1])
        # phan mat pho con sot (so hoc): gan cho doan truc gan nhat
        rest = self.area.difference(covered)
        for p in _polys(rest):
            c = p.representative_point()
            j = min(range(len(segs)), key=lambda i: LineString([segs[i][0], segs[i][1]]).distance(c))
            self.frames[j][0] = self.frames[j][0].union(p)

    @staticmethod
    def _uv_fn(a, t, n, s_a):
        def uv(x, y):
            dx, dy = x - a[0], y - a[1]
            return (round(dx * t[0] + dy * t[1] + s_a, 4), round(dx * n[0] + dy * n[1], 4))
        return uv

    def ground(self, m, tb, add_flat):
        """Ve mat pho trong o ban do tb (moi phan theo huong doc pho cua doan truc chua no)."""
        if not self.ok or not self.area.intersects(tb):
            return
        for region, a, t, n, s_a in self.frames:
            reg = region.intersection(tb)
            if reg.is_empty:
                continue
            uv = self._uv_fn(a, t, n, s_a)
            for geom, slot in ((self.centre, "CGBrick"), (self.sides, "CGPaver"), (self.band, "Curb")):
                for p in _polys(geom.intersection(reg)):
                    add_flat(m[slot], p, 0.0, uv_fn=uv)

    # ------------------------------------------------------------------------------------------
    # Cot den (vi tri)
    # ------------------------------------------------------------------------------------------

    def _place_lamps(self):
        """So le hai ben moi LAMP_STEP m; o cho giao duong / ngo (khong co tuong) thi dich doc pho vai met.
        Doan pho hep (cuoi pho) cot dung sat tuong hon (0.8 m) nhu anh that."""
        s = GATE_S + 9.0
        side = 1
        min_off = STRIP + BAND + 0.35
        while s < self.s1 - 4.0:
            done = False
            for ds in (0.0, 4.0, -4.0, 8.0):
                if done or not (self.s0 + 2.0 < s + ds < self.s1 - 2.0):
                    continue
                q, t, n = self.frame_at(s + ds)
                for sg in (side, -side):
                    d = self.wall_dist(q[0], q[1], n[0] * sg, n[1] * sg)
                    if d is None or d > HALF + 0.3:
                        continue
                    off = d - LAMP_FROM_WALL
                    if off < min_off:
                        off = d - 0.8
                    if off < STRIP - 0.3:
                        continue
                    x, y = q[0] + n[0] * sg * off, q[1] + n[1] * sg * off
                    if not self.area.contains(Point(x, y).buffer(0.35)):
                        continue
                    self.lamps.append((x, y, t, (n[0] * sg, n[1] * sg), s + ds))
                    done = True
                    break
            side = -side
            s += LAMP_STEP

    def lamp_rows(self, ue_xy, ue_yaw):
        """Hang "lamps" kieu 1 (C++ chi dat den diem, khong dung cot den chung)."""
        return [[*ue_xy(x, y), ue_yaw(-w[0], -w[1]), 1] for (x, y, t, w, s) in self.lamps]

    # ------------------------------------------------------------------------------------------
    # Hinh hoc phu tro dung atlas T_CGSigns
    # ------------------------------------------------------------------------------------------

    def _rect(self, *keys):
        v = self.atlas
        for k in keys:
            v = v[k]
        return v

    @staticmethod
    def _wrap_cyl(mesh, x, y, z0, z1, r, rect, uv1, back, sides=14):
        """Ong tru dung boc o atlas mot vong; mep noi o phia 'back' (huong (x, y)), giua o nhin ra phia doi dien."""
        u0, v0, du, dv = rect
        a0 = math.atan2(back[1], back[0])
        ring0, ring1 = [], []
        for k in range(sides + 1):
            a = a0 + 2.0 * math.pi * k / sides
            ca, sa = math.cos(a), math.sin(a)
            nrm = sp.G(ca, sa, 0.0)
            u = u0 + du * k / sides
            ring0.append(mesh.vert(sp.G(x + ca * r, y + sa * r, z0), nrm, (u, -(v0 + dv)), sp.WHITE, uv1, None))
            ring1.append(mesh.vert(sp.G(x + ca * r, y + sa * r, z1), nrm, (u, -v0), sp.WHITE, uv1, None))
        for k in range(sides):
            mesh.idx.extend((ring0[k], ring0[k + 1], ring1[k + 1], ring0[k], ring1[k + 1], ring1[k]))

    @staticmethod
    def _sphere(mesh, c, r, rect, uv1, n_lon=10, n_lat=6):
        u0, v0, du, dv = rect
        rows = []
        for i in range(n_lat + 1):
            th = math.pi * i / n_lat
            row = []
            for j in range(n_lon + 1):
                ph = 2.0 * math.pi * j / n_lon
                d = (math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))
                p = (c[0] + d[0] * r, c[1] + d[1] * r, c[2] + d[2] * r)
                row.append(mesh.vert(sp.G(*p), sp.G(*d), (u0 + du * j / n_lon, -(v0 + dv * i / n_lat)), sp.WHITE, uv1, None))
            rows.append(row)
        for i in range(n_lat):
            for j in range(n_lon):
                a, b, c2, d2 = rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]
                # hang 0 la cuc tren (a trung b), hang cuoi la cuc duoi (d2 trung c2): bo tam giac suy bien
                if i < n_lat - 1:
                    mesh.idx.extend((a, d2, c2))
                if i > 0:
                    mesh.idx.extend((a, c2, b))

    @staticmethod
    def _tube_plane(mesh, pts, r, side, uv1, sides=14):
        """Ong tron theo duong cong nam trong mot mat phang dung (phap tuyen 'side' co dinh): khong bi xoan."""
        rings = []
        acc = 0.0
        for i, p in enumerate(pts):
            if i == 0:
                f = _norm(sp._sub(pts[1], pts[0]))
            elif i == len(pts) - 1:
                f = _norm(sp._sub(pts[i], pts[i - 1]))
            else:
                f = _norm(sp._sub(pts[i + 1], pts[i - 1]))
            u = _norm(_cross(side, f))
            if i > 0:
                acc += math.dist(p, pts[i - 1])
            ring = []
            for k in range(sides + 1):
                a = 2.0 * math.pi * k / sides
                ca, sa = math.cos(a), math.sin(a)
                off = (side[0] * ca + u[0] * sa, side[1] * ca + u[1] * sa, side[2] * ca + u[2] * sa)
                pos = (p[0] + off[0] * r, p[1] + off[1] * r, p[2] + off[2] * r)
                ring.append(mesh.vert(sp.G(*pos), sp.G(*off), (a * r, acc), sp.WHITE, uv1, None))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(sides):
                mesh.idx.extend((r0[k], r1[k + 1], r0[k + 1], r0[k], r1[k], r1[k + 1]))

    @staticmethod
    def _strip(mesh, pts, half_w, outward, rect, uv1, lift):
        """Dai phang di theo duong cong (chu tren canh cong vom): be rong vuong goc duong cong,
        dat ngoai be mat ong mot doan 'lift' theo huong outward; chu doc tu cuoi duong (tren) xuong dau (duoi)."""
        u0, v0, du, dv = rect
        L = [0.0]
        for i in range(1, len(pts)):
            L.append(L[-1] + math.dist(pts[i], pts[i - 1]))
        total = L[-1] or 1.0
        left, right = [], []
        for i, p in enumerate(pts):
            if i == 0:
                f = _norm(sp._sub(pts[1], pts[0]))
            elif i == len(pts) - 1:
                f = _norm(sp._sub(pts[i], pts[i - 1]))
            else:
                f = _norm(sp._sub(pts[i + 1], pts[i - 1]))
            w = _norm(_cross(f, outward))
            base = (p[0] + outward[0] * lift, p[1] + outward[1] * lift, p[2] + outward[2] * lift)
            left.append((base[0] - w[0] * half_w, base[1] - w[1] * half_w, base[2] - w[2] * half_w))
            right.append((base[0] + w[0] * half_w, base[1] + w[1] * half_w, base[2] + w[2] * half_w))
        for i in range(len(pts) - 1):
            va, vb = v0 + dv * (1.0 - L[i] / total), v0 + dv * (1.0 - L[i + 1] / total)
            sp.quad(mesh, [left[i], right[i], right[i + 1], left[i + 1]],
                    [(u0, -va), (u0 + du, -va), (u0 + du, -vb), (u0, -vb)], outward, uv1)

    @staticmethod
    def _fan(mesh, c, f, side, r, uv1, sides=18):
        """Dia tron phang tam c, phap tuyen f (nap mieng loa)."""
        u = _norm(_cross(side, f))
        nrm = sp.G(*f)
        ci = mesh.vert(sp.G(*c), nrm, (0.0, 0.0), sp.WHITE, uv1, None)
        ring = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            d = (side[0] * math.cos(a) + u[0] * math.sin(a), side[1] * math.cos(a) + u[1] * math.sin(a),
                 side[2] * math.cos(a) + u[2] * math.sin(a))
            ring.append(mesh.vert(sp.G(c[0] + d[0] * r, c[1] + d[1] * r, c[2] + d[2] * r), nrm,
                                  (d[0] * r, d[1] * r), sp.WHITE, uv1, None))
        # thu tu dinh sao cho mat truoc quay theo f
        for k in range(sides):
            a, b = ring[k], ring[(k + 1) % sides]
            p0, p1 = mesh.pos[a], mesh.pos[b]
            pc = mesh.pos[ci]
            e1 = (p0[0] - pc[0], p0[1] - pc[1], p0[2] - pc[2])
            e2 = (p1[0] - pc[0], p1[1] - pc[1], p1[2] - pc[2])
            n = _cross(e1, e2)
            if n[0] * nrm[0] + n[1] * nrm[1] + n[2] * nrm[2] >= 0.0:
                mesh.idx.extend((ci, a, b))
            else:
                mesh.idx.extend((ci, b, a))

    def _panel(self, mesh, center, right, w, h, rect, outward, uv1):
        sp.face(mesh, center, right, (0.0, 0.0, 1.0), w, h, rect, outward, uv1)

    # ------------------------------------------------------------------------------------------
    # Cong vom dau pho
    # ------------------------------------------------------------------------------------------

    def _gate_offsets(self):
        """Khoang cach tu truc pho toi hai cot cong (cach tuong 0,7 m, toi da 5,3 m)."""
        q, t, n = self.frame_at(GATE_S)
        offs = {}
        for sg in (1, -1):
            ds = [self.wall_dist(*self.frame_at(GATE_S + k)[0], n[0] * sg, n[1] * sg) for k in (-1.5, 0.0, 1.5)]
            ds = [d for d in ds if d is not None]
            d = min(ds) if ds else 6.0
            offs[sg] = max(STRIP + BAND + 0.6, min(5.3, d - 0.7))
        return offs

    def info_rows(self, ue_xy, ue_yaw):
        """Diem xem thong tin tren pho (bang ban do, bien bao, cong): muc "infos" cua file the gioi."""
        if not self.ok or self.infra is None:
            return []
        return self.infra.info_rows(ue_xy, ue_yaw)

    def shop_doors(self, ue_xy, ue_yaw):
        """Cua vao duoc cua cac o cua hang: (hang "doors" kieu 1, (x, y, nx, ny, nha, loai))."""
        if not self.ok or self.shops is None:
            return [], []
        return self.shops.door_rows(ue_xy, ue_yaw)

    def _gate(self, ctx):
        q, t, n = self.frame_at(GATE_S)
        offs = self._gate_offsets()
        m = ctx.meshes_at(q)
        sign, metal, wire = m["CGSign"], m["Metal"], m["Wire"]
        # so do tu anh cong (ti le theo cot cao ~6 m): ong canh phi ~0.9 m, cao hon vong noi ~2.8 m,
        # vuon vao trong ~2.7 m tinh ca be day ong, dau ong thap hon dinh ~0.7 m
        R_ARC, Z_TOP_V, R_ARM, Z_COLLAR, END_DEG = 1.05, 7.3, 0.45, 6.0, 20.0
        tips = {}
        for sg in (1, -1):
            px, py = q[0] + n[0] * sg * offs[sg], q[1] + n[1] * sg * offs[sg]
            inward = (-n[0] * sg, -n[1] * sg)
            # cot xam, de, vong noi trang
            sp.cylinder(metal, px, py, 0.0, Z_COLLAR, 0.21, 0.19, 16, uv1=(sp.METAL_LIGHT, 0.0))
            sp.cylinder(metal, px, py, 0.0, 0.45, 0.27, 0.27, 16, uv1=(sp.METAL_LIGHT, 0.0))
            sp.cylinder(metal, px, py, Z_COLLAR - 0.35, Z_COLLAR + 0.2, 0.33, 0.33, 16, uv1=(sp.METAL_WHITE, 0.0))
            sp.cylinder(metal, px, py, Z_COLLAR - 0.42, Z_COLLAR - 0.35, 0.36, 0.36, 16, uv1=(sp.METAL_LIGHT, 0.0))
            self._gate_post_details(metal, px, py, t, inward, Z_COLLAR)
            self._wrap_cyl(sign, px, py, 3.3, 4.5, 0.225, self._rect("banners")[0], (UNLIT, 0.5), (-inward[0], -inward[1]))
            # canh vom: thang dung roi uon vao trong, dau loe ra (mieng loa toi)
            path = [(px, py, Z_COLLAR + 0.2), (px, py, Z_TOP_V - 0.3)]
            for k in range(15):
                th = math.pi - (math.pi - math.radians(END_DEG)) * k / 14.0
                lat = R_ARC + R_ARC * math.cos(th)
                path.append((px + inward[0] * lat, py + inward[1] * lat, Z_TOP_V + R_ARC * math.sin(th)))
            side = (t[0], t[1], 0.0)
            self._tube_plane(metal, path, R_ARM, side, (sp.METAL_WHITE, 0.0), sides=18)
            # mat bich noi cac doan ong vom (cap vanh + bu-long), bat sang o mep
            for k in (1, 6, 11):
                a, b = path[k], path[k + 1]
                f = _norm(sp._sub(b, a))
                for o in (-0.035, 0.035):
                    c0 = (a[0] + f[0] * (o - 0.012), a[1] + f[1] * (o - 0.012), a[2] + f[2] * (o - 0.012))
                    c1 = (a[0] + f[0] * (o + 0.012), a[1] + f[1] * (o + 0.012), a[2] + f[2] * (o + 0.012))
                    self._tube_plane(metal, [c0, c1], R_ARM + 0.032, side, (sp.METAL_LIGHT, 0.0), sides=18)
            end, prev = path[-1], path[-2]
            f = _norm(sp._sub(end, prev))
            mouth = (end[0] + f[0] * 0.22, end[1] + f[1] * 0.22, end[2] + f[2] * 0.22)
            self._tube_plane(metal, [end, mouth], R_ARM + 0.04, side, (sp.METAL_WHITE, 0.0), sides=18)
            self._fan(metal, (mouth[0] + f[0] * 0.01, mouth[1] + f[1] * 0.01, mouth[2] + f[2] * 0.01), f, side,
                      R_ARM + 0.03, (sp.METAL_DARK, 0.0))
            # chu doc "渋谷センター街" tren hai mat canh vom (nhin tu nga tu va tu trong pho)
            text_path = path[0:12]
            for o in ((-t[0], -t[1], 0.0), (t[0], t[1], 0.0)):
                self._strip(sign, text_path, 0.22, o, self._rect("gate"), (LIT_NIGHT, 0.5), R_ARM + 0.012)
            # hang den LED trang mat duoi / mat trong canh vom (anh dem)
            arc_c = (px + inward[0] * R_ARC, py + inward[1] * R_ARC, Z_TOP_V)
            white = self._rect("white")
            for k, pnt in enumerate(path[1:]):
                if k % 2:
                    continue
                if pnt[2] <= Z_TOP_V + 1e-6 and k == 0:
                    inner = (inward[0], inward[1], 0.0)
                else:
                    inner = _norm(sp._sub(arc_c, pnt))
                self._sphere(sign, (pnt[0] + inner[0] * (R_ARM + 0.02), pnt[1] + inner[1] * (R_ARM + 0.02),
                                    pnt[2] + inner[2] * (R_ARM + 0.02)), 0.055, white, (LIT_NIGHT, 0.5), 6, 4)
            # hop den doc tren than cot (anh dem: hop den chu sang o giua cot)
            tall = self._rect("tall")
            cell = tall[int(self.h01("cggatebox", sg) * len(tall)) % len(tall)]
            u0, v0, du, dv = cell["rect"]
            box_rect = (u0, v0, du, dv / max(1, cell["segments"]))
            bxc, byc = px + inward[0] * 0.36, py + inward[1] * 0.36
            sp.obox(metal, bxc, byc, 2.3, 3.6, (inward[1], -inward[0]), 0.16, 0.3, uv1=(sp.METAL_DARK, 0.0))
            for so in (1.0, -1.0):
                o = (t[0] * so, t[1] * so, 0.0)
                self._panel(sign, (bxc + t[0] * so * 0.165, byc + t[1] * so * 0.165, 2.95), (-o[1], o[0], 0.0), 0.56, 1.26,
                            box_rect, o, (float(sg + 50), 0.5))
            tips[sg] = (px, py)
            if sg == 1 and self.infra is not None:
                o = (-t[0], -t[1])
                self.infra._info(px + o[0] * 0.3, py + o[1] * 0.3, 1.3, o, (0.25, 0.8, 1.8), "Cổng Center Gai",
                                 "Cổng vòm 渋谷センター街 (Shibuya Center Gai): phố mua sắm và ăn uống đông nhất Shibuya, "
                                 "ngay cạnh giao lộ Scramble. Băng rôn giữa cổng ghi 'バスケットボールストリート': "
                                 "đoạn đầu phố còn có tên phụ là Basketball Street. Chữ trên hai cánh vòm sáng đèn về đêm.")
        # bang ron giua hai canh (mep tren buoc vao doan thang dung cua canh)
        (lx, ly), (rx, ry) = tips[1], tips[-1]
        cx, cy = (lx + rx) / 2.0, (ly + ry) / 2.0
        span = math.hypot(lx - rx, ly - ry)
        bw = min(6.4, span - 2.0 * R_ARM - 0.6)
        bh = bw / 4.0
        zc = Z_TOP_V + 0.2 - bh / 2.0
        across = _norm((lx - rx, ly - ry))
        for sgn in (1.0, -1.0):
            o = (t[0] * sgn, t[1] * sgn, 0.0)
            right = (-o[1], o[0], 0.0)
            self._panel(sign, (cx + t[0] * sgn * 0.012, cy + t[1] * sgn * 0.012, zc), right, bw, bh,
                        self._rect("gate_banner"), o, (LIT_NIGHT, 0.5))
        sp.obox(metal, cx, cy, zc - bh / 2.0, zc + bh / 2.0, across, bw / 2.0, 0.01, uv1=(sp.METAL_DARK, 0.0))
        for k in (1.0, -1.0):
            ex, ey = cx + across[0] * k * bw / 2.0, cy + across[1] * k * bw / 2.0
            px, py = (lx, ly) if k > 0 else (rx, ry)
            for zz in (zc + bh / 2.0, zc - bh / 2.0):
                sp.tube(wire, [(ex, ey, zz), (px - across[0] * k * R_ARM, py - across[1] * k * R_ARM, zz)], 0.012, 3,
                        uv1=(0.0, 0.0))
        return [tips[1], tips[-1]]

    def _gate_post_details(self, metal, px, py, t, inward, z_collar):
        """Chi tiet co khi chan / than cot cong: tam de vuong + 8 bu-long, nap kiem tra, moi han, hop dien."""
        dark, galv = (sp.METAL_DARK, 0.0), (sp.METAL_GALV, 0.0)

        def r_at(z):
            return 0.21 - 0.02 * z / z_collar

        sp.obox(metal, px, py, 0.0, 0.035, (t[0], t[1]), 0.4, 0.4, uv1=dark)
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0 + math.pi / 8.0
            bx, by = px + math.cos(a) * 0.335, py + math.sin(a) * 0.335
            sp.cylinder(metal, bx, by, 0.035, 0.07, 0.024, 0.024, 6, uv1=galv)     # dai oc luc giac
            sp.cylinder(metal, bx, by, 0.07, 0.1, 0.012, 0.012, 6, uv1=galv)       # dau bu-long
        for zz in (1.95, 5.05):                                                       # moi han noi doan ong
            sp.cylinder(metal, px, py, zz, zz + 0.025, r_at(zz) + 0.007, r_at(zz) + 0.007, 16, uv1=(sp.METAL_LIGHT, 0.0), cap=False)
        # nap kiem tra day dien (phia nga tu), 4 vit
        o = (-t[0], -t[1])
        r = r_at(0.9)
        hx, hy = px + o[0] * (r + 0.004), py + o[1] * (r + 0.004)
        sp.obox(metal, hx, hy, 0.7, 1.12, (o[1], -o[0]), 0.075, 0.006, uv1=(sp.METAL_LIGHT, 0.0))
        for (dz, dl) in ((0.73, -0.055), (0.73, 0.055), (1.09, -0.055), (1.09, 0.055)):
            sp.cylinder(metal, hx + o[1] * dl + o[0] * 0.006, hy - o[0] * dl + o[1] * 0.006, dz, dz + 0.012, 0.008, 0.008, 6,
                        uv1=galv)
        # hop dien phia tuong (cap cho den LED tren canh vom) va ong cap xuong dat
        b = (-inward[0], -inward[1])
        rb = r_at(2.4)
        bx, by = px + b[0] * (rb + 0.08), py + b[1] * (rb + 0.08)
        sp.obox(metal, bx, by, 2.2, 2.62, (b[1], -b[0]), 0.13, 0.08, uv1=(sp.METAL_LIGHT, 0.0))
        cx, cy = px + b[0] * (rb + 0.03) + b[1] * 0.08, py + b[1] * (rb + 0.03) - b[0] * 0.08
        sp.cylinder(metal, cx, cy, 0.0, 2.2, 0.022, 0.022, 8, uv1=galv)

    # ------------------------------------------------------------------------------------------
    # Cot den cua pho
    # ------------------------------------------------------------------------------------------

    def _lamp(self, ctx, x, y, t, wall, key):
        m = ctx.meshes_at((x, y))
        metal, sign = m["Metal"], m["CGSign"]
        grey = (sp.METAL_LIGHT, 0.0)
        sp.cylinder(metal, x, y, 0.0, 6.35, 0.13, 0.105, 12, uv1=grey)
        sp.cylinder(metal, x, y, 0.0, 0.55, 0.17, 0.16, 12, uv1=grey)
        # dai son xanh la va bang ron tron "Welcome" / "Enjoy"
        self._wrap_cyl(sign, x, y, 2.55, 3.25, 0.128, self._rect("swatch", "green"), (UNLIT, 0.5), wall, sides=12)
        banners = self._rect("banners")
        b = banners[int(self.h01("cgban", key) * len(banners)) % len(banners)]
        self._wrap_cyl(sign, x, y, 3.55, 4.75, 0.2, b, (UNLIT, 0.5), wall, sides=14)
        sp.cylinder(metal, x, y, 3.5, 3.56, 0.21, 0.21, 14, uv1=grey)
        sp.cylinder(metal, x, y, 4.74, 4.8, 0.21, 0.21, 14, uv1=grey)
        # bien ten pho: hop den bo tron 1.5 x 0.38 m, hai mat nhin doc pho, sang ve dem
        n_across = (-t[1], t[0])
        zc, pw, ph, th = 5.45, 1.5, 0.38, 0.26     # hop den day hon than cot: cot khong lo ra truoc mat bien
        sp.obox(metal, x, y, zc - ph / 2.0, zc + ph / 2.0, n_across, pw / 2.0, th / 2.0, uv1=(sp.METAL_LIGHT, 0.0))
        for sgn in (1.0, -1.0):
            o = (t[0] * sgn, t[1] * sgn, 0.0)
            right = (-o[1], o[0], 0.0)
            self._panel(sign, (x + t[0] * sgn * (th / 2.0 + 0.004), y + t[1] * sgn * (th / 2.0 + 0.004), zc), right,
                        pw - 0.02, ph - 0.02, self._rect("plate"), o, (LIT_NIGHT, 0.5))
        # dau den: chu thap 4 bong cau
        zb = 6.45
        sp.cylinder(metal, x, y, 6.35, 6.75, 0.07, 0.05, 8, uv1=grey)
        white = self._rect("white")
        d = 0.36
        for (a, b2) in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            gx = x + (t[0] * a + n_across[0] * b2) * d / math.sqrt(2.0)
            gy = y + (t[1] * a + n_across[1] * b2) * d / math.sqrt(2.0)
            sp.beam(metal, (x, y, zb), (gx, gy, zb), 0.05, uv1=grey)
            sp.cylinder(metal, gx, gy, zb - 0.02, zb + 0.07, 0.07, 0.06, 8, uv1=grey, cap=False)
            self._sphere(sign, (gx, gy, zb + 0.24), 0.19, white, (LIT_NIGHT, 0.5))
        self._sphere(sign, (x, y, 6.95), 0.17, white, (LIT_NIGHT, 0.5))

    # ------------------------------------------------------------------------------------------
    # Mat nha doc pho: bien doc, bien ngang, tranh quang cao, den pha, day dien
    # ------------------------------------------------------------------------------------------

    def frontages(self):
        """Cac canh tuong nhin ra mat pho: (nha, canh, s)."""
        out = []
        for b in self.near_blds:
            if b.min_height > 0.5:
                continue
            for e in sp.edges_ccw(b.poly):
                p0, p1, L, et, en = e
                if L < 2.0:
                    continue
                mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
                probe = Point(mx + en[0] * 0.8, my + en[1] * 0.8)
                if not self.area.contains(probe):
                    continue
                s = self.line.project(probe)
                _, t, _ = self.frame_at(s)
                if abs(en[0] * t[0] + en[1] * t[1]) > 0.6:
                    continue
                out.append((b, e, s))
        return out

    def _shop_faces(self, car_ground):
        """Canh tuong co mat tien cua hang tang tret: (nha, canh, s, do cao chan).
        Gom cac mat nha nhin ra pho (ke ca mat nhin doc pho o cho re / cuoi pho) va cac mat nha hai ben loi vao
        nhin ve phia nga tu (anh that: hieu sach ben trai, toa kinh ben phai) - nhung mat nay dung tren via he
        cao SIDEWALK_H nen mat tien nang len theo."""
        q, gt, _ = self.frame_at(GATE_S)
        near_roads = [LineString(w.coords).buffer(w.width / 2.0) for w in car_ground
                      if LineString(w.coords).distance(Point(q)) < 45.0]
        roads = unary_union(near_roads) if near_roads else Polygon()
        out = []

        def roomy(p0, et, en, L):
            """Truoc mat tien con >= 2,5 m trong (khong mo cua hang ra khe hep giua hai nha: khong co cho dung truoc cua)."""
            for f in (0.2, 0.5, 0.8):
                x, y = p0[0] + et[0] * L * f + en[0] * 2.2, p0[1] + et[1] * L * f + en[1] * 2.2
                if self.bu.intersects(Point(x, y).buffer(0.3)):
                    return False
            return True

        for b in self.near_blds:
            if b.min_height > 0.5 or b.tags.get("building") in ("roof", "carport"):
                continue
            for e in sp.edges_ccw(b.poly):
                p0, p1, L, et, en = e
                if L < 2.5 or not roomy(p0, et, en, L):
                    continue
                mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
                probe = Point(mx + en[0] * 0.8, my + en[1] * 0.8)
                if self.area.contains(probe):
                    out.append((b, e, self.line.project(probe), 0.0))
                    continue
                if math.hypot(mx - q[0], my - q[1]) > 32.0 or en[0] * -gt[0] + en[1] * -gt[1] < 0.3:
                    continue
                if roads.contains(probe) or self.bu.contains(probe) or b.height < 3.4:
                    continue
                out.append((b, e, self.line.project(probe), sp.SIDEWALK_H))
        return out

    def _blade(self, ctx, x, y, et, en, z0, n_cells, top_h, key):
        """Bien doc cao nho ra khoi tuong: khung toi, hai mat nhin doc pho, xep chong cac o bien doc atlas."""
        tall = self._rect("tall")
        m = ctx.meshes_at((x, y))
        W, TH = 0.78, 0.24
        cx, cy = x + en[0] * (0.15 + W / 2.0), y + en[1] * (0.15 + W / 2.0)
        cell_h = (W - 0.04) * 6.0
        heights = [cell_h] * n_cells if n_cells > 0 else [top_h]
        z1 = z0 + sum(heights)
        sp.obox(m["Metal"], cx, cy, z0 - 0.06, z1 + 0.06, en, W / 2.0 + 0.03, TH / 2.0, uv1=(sp.METAL_DARK, 0.0))
        z = z0
        for k, h in enumerate(heights):
            i = int(self.h01("cgtall", key, k) * len(tall)) % len(tall)
            u0, v0, du, dv = tall[i]["rect"]
            rect = (u0, v0, du, dv * min(1.0, h / cell_h))
            for side in (1, -1):
                o = (et[0] * side, et[1] * side, 0.0)
                right = (-o[1], o[0], 0.0)
                c = (cx + et[0] * side * (TH / 2.0 + 0.004), cy + et[1] * side * (TH / 2.0 + 0.004), z + h / 2.0)
                self._panel(m["CGSign"], c, right, W - 0.04, h - 0.04, rect, o, (float(i), self.h01("cgflick", key, k, side)))
            z += h
        for zz in (z0 + 0.3, (z0 + z1) / 2.0, z1 - 0.3):
            sp.beam(m["Metal"], (x, y, zz), (x + en[0] * 0.17, y + en[1] * 0.17, zz), 0.06, uv1=(sp.METAL_DARK, 0.0))
        return z1

    def _fascia(self, ctx, x, y, et, en, zc, w, rect, uv1):
        m = ctx.meshes_at((x, y))
        h = w / 4.0
        sp.obox(m["Metal"], x + en[0] * 0.07, y + en[1] * 0.07, zc - h / 2.0 - 0.05, zc + h / 2.0 + 0.05, et,
                w / 2.0 + 0.05, 0.07, uv1=(sp.METAL_DARK, 0.0))
        o = (en[0], en[1], 0.0)
        self._panel(m["CGSign"], (x + en[0] * 0.145, y + en[1] * 0.145, zc), (-en[1], en[0], 0.0), w, h, rect, o, uv1)

    def _poster(self, ctx, b, e, rect, key, portrait=1.0, under_sign=False, book_sign=False):
        """Tranh quang cao lon tren tuong. portrait > 1: kho dung (cat bot hai ben o tranh vuong, chu nam giua)."""
        p0, p1, L, et, en = e
        W = min(0.88 * L, 11.0)
        top = b.height - 1.2
        H = W * portrait
        if top - H < 6.5:
            H = top - 6.5
            W = min(W, H)
        if W < 4.0:
            return False
        if H > W:
            u0, v0, du, dv = rect
            k = W / H
            rect = (u0 + du * (1.0 - k) / 2.0, v0, du * k, dv)
        mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
        zc = top - H / 2.0
        m = ctx.meshes_at((mx, my))
        sp.obox(m["Metal"], mx + en[0] * 0.1, my + en[1] * 0.1, zc - H / 2.0 - 0.15, zc + H / 2.0 + 0.15, et,
                W / 2.0 + 0.15, 0.1, uv1=(sp.METAL_DARK, 0.0))
        self._panel(m["CGSign"], (mx + en[0] * 0.205, my + en[1] * 0.205, zc), (-en[1], en[0], 0.0), W, H, rect,
                    (en[0], en[1], 0.0), (UNLIT, 0.5))
        # 3 den pha chieu len tranh
        for k in (-0.33, 0.0, 0.33):
            bx, by = mx + et[0] * W * k, my + et[1] * W * k
            zz = zc + H / 2.0 + 0.3
            sp.beam(m["Metal"], (bx + en[0] * 0.2, by + en[1] * 0.2, zz), (bx + en[0] * 1.1, by + en[1] * 1.1, zz + 0.15), 0.05,
                    uv1=(sp.METAL_DARK, 0.0))
            sp.obox(m["Metal"], bx + en[0] * 1.15, by + en[1] * 1.15, zz + 0.05, zz + 0.25, et, 0.18, 0.1,
                    uv1=(sp.METAL_DARK, 0.0))
        if under_sign:
            # bien ngang lon duoi tranh (anh that: bien cua hang sach rong ca mat nha o tang 2)
            sp.wall_sign(ctx, mx, my, et, en, min(5.2, zc - H / 2.0 - 1.4), min(0.9 * L, 8.4), (key, "under"))
        if book_sign:
            # toa hieu sach: bien ten hieu sach nen xanh chu trang (tu che, center_gai_infra.book_main)
            self.infra.book_main(ctx, b, e, zc - H / 2.0 - 0.6)
        return True

    def _bookstore_faces(self):
        """Toa hieu sach goc cong vao: (mat vat nhin ve nga tu, mat doc pho chung goc), moi cai (s, nha, canh)."""
        b = next((x for x in self.near_blds if x.id == center_gai_shops.BOOKSTORE_ID), None)
        if b is None or not self.shop_atlas.get("book_main"):
            return None, None
        gq, gt, _ = self.frame_at(GATE_S)
        best = None
        edges = sp.edges_ccw(b.poly)
        for e in edges:
            p0, p1, L, et, en = e
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            if L < 6.0 or en[0] * -gt[0] + en[1] * -gt[1] < 0.85 or math.hypot(mx - gq[0], my - gq[1]) > 30.0:
                continue
            d = math.hypot(mx - gq[0], my - gq[1])
            if best is None or d < best[0]:
                best = (d, b, e)
        if best is None:
            return None, None
        corner = best[2][1]
        long_e = next((e for e in edges if math.hypot(e[0][0] - corner[0], e[0][1] - corner[1]) < 0.05 and e[2] > 8.0), None)
        return best, ((0.0, b, long_e) if long_e is not None else None)

    def _floodlight(self, ctx, x, y, en, z):
        m = ctx.meshes_at((x, y))
        a = (x, y, z)
        b = (x + en[0] * 0.75, y + en[1] * 0.75, z + 0.1)
        sp.beam(m["Metal"], a, b, 0.05, uv1=(sp.METAL_DARK, 0.0))
        sp.obox(m["Metal"], b[0] + en[0] * 0.1, b[1] + en[1] * 0.1, b[2] - 0.2, b[2] + 0.02, (en[1], -en[0]), 0.11, 0.09,
                uv1=(sp.METAL_DARK, 0.0))

    def _grates(self, ctx):
        """Song thoat nuoc bang gang (0.9 x 0.4 m) dat sat dai da hai ben, so le moi ~12 m."""
        n = 0
        s = self.s0 + 6.0
        k = 0
        while s < self.s1 - 3.0:
            q, t, nn = self.frame_at(s)
            sg = 1 if k % 2 == 0 else -1
            off = STRIP - 0.22
            x, y = q[0] + nn[0] * sg * off, q[1] + nn[1] * sg * off
            if self.area.contains(Point(x, y).buffer(0.5)):
                m = ctx.meshes_at((x, y))["Metal"]
                hl, hw = 0.45, 0.2
                P = [(x + t[0] * a * hl + nn[0] * b * hw, y + t[1] * a * hl + nn[1] * b * hw, 0.008)
                     for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                # UV.y doc theo chieu dai song: M_TokyoMetal ke khe ngang moi 3 cm khi UV1.y > 0.5
                sp.quad(m, P, [(0.0, 0.0), (0.0, 0.9), (0.4, 0.9), (0.4, 0.0)], (0.0, 0.0, 1.0), (sp.METAL_DARK, 1.0))
                for i in range(4):
                    a, b = P[i], P[(i + 1) % 4]
                    out = ((a[0] + b[0]) / 2.0 - x, (a[1] + b[1]) / 2.0 - y, 0.0)
                    sp.quad(m, [(a[0], a[1], 0.0), (b[0], b[1], 0.0), (b[0], b[1], 0.008), (a[0], a[1], 0.008)],
                            [(0, 0), (1, 0), (1, 0.008), (0, 0.008)], out, (sp.METAL_DARK, 0.0))
                n += 1
            k += 1
            s += 12.0
        return n

    def _wires(self, ctx):
        n = 0
        s = GATE_S + 14.0
        while s < self.s1 - 5.0:
            ends = []
            for sg, ds in ((1, -2.5 + 5.0 * self.h01("cgw", int(s))), (-1, -2.5 + 5.0 * self.h01("cgw2", int(s)))):
                q, t, nn = self.frame_at(s + ds)
                d = self.wall_dist(q[0], q[1], nn[0] * sg, nn[1] * sg)
                if d is None or d > HALF + 0.3:
                    break
                wx, wy = q[0] + nn[0] * sg * (d - 0.05), q[1] + nn[1] * sg * (d - 0.05)
                ends.append((wx, wy))
            if len(ends) == 2:
                hmin = min(self._height_at(*ends[0]), self._height_at(*ends[1]))
                z = min(10.5, hmin - 0.6)
                if z > 7.5:
                    (ax, ay), (bx, by) = ends
                    span = math.hypot(ax - bx, ay - by)
                    m = ctx.meshes_at(((ax + bx) / 2.0, (ay + by) / 2.0))["Wire"]
                    za = z - 0.4 * self.h01("cgwz", int(s))
                    sp.catenary(m, (ax, ay, za), (bx, by, z), 0.25 + 0.015 * span, 0.012)
                    if self.h01("cgw3", int(s)) < 0.6:
                        sp.catenary(m, (ax, ay, za - 0.5), (bx, by, z - 0.45), 0.3 + 0.02 * span, 0.01)
                    n += 1
            s += WIRE_STEP * (0.8 + 0.4 * self.h01("cgwstep", int(s)))
        return n

    def _height_at(self, x, y):
        pt = Point(x, y).buffer(0.3)
        hs = [b.height for b in self.near_blds if b.poly.intersects(pt)]
        return max(hs) if hs else 0.0

    def dress(self, ctx, screen_rows):
        """Dung tat ca do vat cua pho vao cac o ban do. screen_rows: man hinh LED da dat (tranh trung tranh)."""
        if not self.ok:
            return {}
        gate_pts = self._gate(ctx)
        for (x, y, t, w, s) in self.lamps:
            self._lamp(ctx, x, y, t, w, (round(x, 1), round(y, 1)))
        keep_out = [(x, y) for (x, y, _, _, _) in self.lamps] + gate_pts
        screens = [(r[0] / 100.0, -r[1] / 100.0, r[4] / 200.0) for r in screen_rows]

        def clear(x, y, r):
            return all((x - a) ** 2 + (y - b) ** 2 > r * r for a, b in keep_out)

        n_blade = n_fascia = n_wall = n_flood = 0
        fronts = self.fronts
        shop_fronts = ({(fb.id, round(fe[0][0], 2), round(fe[0][1], 2)) for (fb, fe, _) in self.shops.fronts}
                       if self.shops else set())
        wide = self._rect("wide")
        book_poster, book_long = self._bookstore_faces()
        book_corner = book_poster[2][1] if book_poster else None
        for (b, e, s) in fronts:
            p0, p1, L, et, en = e
            if b.height > 40.0:
                # thap kinh (QFRONT): khong treo bien doc / bien ngang
                continue
            key = (b.id, round(p0[0], 1), round(p0[1], 1))
            # bien doc o hai dau mat nha
            ends = [0.55] if L < 7.0 else [0.55, L - 0.55]
            if L > 16.0 and self.h01("cgmid", key) < 0.5:
                ends.append(L / 2.0)
            avail = b.height - 0.8 - BLADE_Z0
            is_book = book_corner is not None and b.id == center_gai_shops.BOOKSTORE_ID
            if b.height >= 8.5 and avail >= 2.0:
                n_cells = min(4, int(avail / ((0.78 - 0.04) * 6.0)))
                for k, sb in enumerate(ends):
                    bx, by = p0[0] + et[0] * sb, p0[1] + et[1] * sb
                    if not clear(bx + en[0] * 0.6, by + en[1] * 0.6, 1.9):
                        continue
                    at_corner = is_book and math.hypot(bx - book_corner[0], by - book_corner[1]) < 1.5
                    if at_corner and book_long is not None and e[0] == book_long[2][0]:
                        # goc hieu sach: bien doc chi dan tang (B1-6F) roi bien doc thuong phia tren
                        z_top = self.infra.book_dir(ctx, bx, by, et, en, BLADE_Z0 + 0.25)
                        avail2 = b.height - 0.8 - (z_top + 0.15)
                        if avail2 >= 4.5:
                            self._blade(ctx, bx, by, et, en, z_top + 0.15, min(3, int(avail2 / ((0.78 - 0.04) * 6.0))),
                                        avail2, key + (k,))
                        n_blade += 1
                        continue
                    if at_corner:
                        continue      # mat vat goc: nhuong cho bien chi dan tang o mat doc pho
                    self._blade(ctx, bx, by, et, en, BLADE_Z0, n_cells, avail, key + (k,))
                    n_blade += 1
            # bien ngang tang tret: nay nam trong mat tien cua hang (center_gai_shops.py); mat nha khong du dai
            # de chia o cua hang van giu mot bien ngang tren tuong
            if 3.2 <= L and (b.id, round(p0[0], 2), round(p0[1], 2)) not in shop_fronts:
                w = min(L - 1.6, 4.2)
                mx, my = p0[0] + et[0] * L / 2.0, p0[1] + et[1] * L / 2.0
                r = self.h01("cgfas", key)
                if r < 0.4 and wide:
                    cell = wide[int(r / 0.4 * len(wide)) % len(wide)]
                    self._fascia(ctx, mx, my, et, en, 3.6, w, cell["rect"], (100.0, self.h01("cgff", key)))
                else:
                    sp.wall_sign(ctx, mx, my, et, en, 3.6, w, key + ("f",))
                n_fascia += 1
            # bien ngang cac tang tren (giua mat nha, chua cho hai bien doc); hieu sach co bien tang rieng
            for f in range(1, min(b.floors, 6) if not is_book else 1):
                if f * sp.FLOOR_H + sp.FLOOR_H > b.height - 0.4:
                    break
                if self.h01("cgws", key, f) > 0.55:
                    continue
                w = [2.4, 3.2, 4.0][int(self.h01("cgww", key, f) * 3)]
                w = min(w, L - 3.4)
                if w < 1.6:
                    continue
                lo, hi = 1.7 + w / 2.0, L - 1.7 - w / 2.0
                sc = (lo + hi) / 2.0 if hi < lo else lo + (hi - lo) * self.h01("cgwsp", key, f)
                sp.wall_sign(ctx, p0[0] + et[0] * sc, p0[1] + et[1] * sc, et, en, f * sp.FLOOR_H + 2.1, w, key + (f,))
                n_wall += 1
            # den pha nho tren tuong (chieu xuong pho va bien hieu)
            if b.height >= 9.0 and self.h01("cgflood", key) < 0.6:
                for k in range(1 + (L > 10.0)):
                    sf = L * (0.3 + 0.4 * k) if L > 10.0 else L / 2.0
                    fx, fy = p0[0] + et[0] * sf, p0[1] + et[1] * sf
                    self._floodlight(ctx, fx, fy, en, min(b.height - 1.0, 7.6 + 0.6 * self.h01("cgfz", key, k)))
                    n_flood += 1

        # tranh quang cao lon: (1) mat nha dau pho quay ve phia nga tu, (2) mat nha cao trong pho
        posters = self._rect("posters")
        n_poster = 0
        gq, gt, _ = self.frame_at(GATE_S)

        def screen_free(x, y, r):
            return all((x - sx) ** 2 + (y - sy) ** 2 > (r + sw) ** 2 for sx, sy, sw in screens)

        best = None
        for b in self.near_blds:
            if b.height < 15.0 or b.height > 40.0:
                continue
            for e in sp.edges_ccw(b.poly):
                p0, p1, L, et, en = e
                mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
                dist = math.hypot(mx - gq[0], my - gq[1])
                if L < 7.0 or dist > 30.0:
                    continue
                if en[0] * -gt[0] + en[1] * -gt[1] < 0.85:
                    continue
                if best is None or dist < best[0]:
                    best = (dist, b, e)
        if best and posters:
            p0, p1 = best[2][0], best[2][1]
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            free = screen_free(mx, my, min(0.44 * best[2][2], 5.5))
            book = best[1].id == center_gai_shops.BOOKSTORE_ID and self.infra is not None
            if free and self._poster(ctx, best[1], best[2], posters[0], "p0", portrait=1.45, under_sign=not book,
                                     book_sign=book):
                n_poster += 1
        best = None
        for (b, e, s) in fronts:
            p0, p1, L, et, en = e
            if L < 7.0 or b.height < 18.0 or b.height > 40.0 or not (70.0 < s < 220.0):
                continue
            score = L * b.height
            if best is None or score > best[0]:
                best = (score, b, e)
        if best and len(posters) > 1:
            p0, p1 = best[2][0], best[2][1]
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            if screen_free(mx, my, 4.0) and self._poster(ctx, best[1], best[2], posters[1], "p1"):
                n_poster += 1
        n_grate = self._grates(ctx)
        n_wire = self._wires(ctx)
        shop_stats = self.shops.build(ctx, keep_out) if self.shops else {}
        if self.infra is not None:
            if book_long is not None:
                self.infra.book_bands(ctx, book_long[1], book_long[2])
            shop_stats.update(self.infra.build(ctx, keep_out))
        stats = {"cg_lamps": len(self.lamps), "cg_blades": n_blade, "cg_fascias": n_fascia, "cg_wall_signs": n_wall,
                 "cg_floodlights": n_flood, "cg_posters": n_poster, "cg_grates": n_grate, "cg_wires": n_wire,
                 "cg_frontages": len(fronts)}
        stats.update(shop_stats)
        print("Center Gai: " + ", ".join(f"{k[3:]} {v}" for k, v in stats.items()))
        return stats
