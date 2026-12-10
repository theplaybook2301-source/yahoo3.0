"""Ha tang pho Center Gai (goi tu center_gai.py, sau khi da chia o cua hang).

Anh that (docs/CENTER_GAI.md) cho thay doan pho chinh di ngam day dien: cot cua pho la cot den co bang ron.
Cot dien be tong, tram bien ap tren cot va day dien chang chit nam o MIENG CAC NGO NGANG (khu Udagawa),
noi do cung co bien cam xe, coc chan, non giao thong. Module nay dung:
  * cot dien be tong o goc mieng ngo: xa ngang + su cach dien, may bien ap tren cot, gia day ha the,
    hop noi cap vien thong, ong luon cap, bu-long leo, den duong canh tay, bien so cot, bien "危険 高電圧",
    bien "駐輪禁止", ao bao ve soc vang den o chan; day dien noi cac cot + day xuong nha (vong theo trong luc);
  * bien giao thong tron tren cot thep ma kem: "歩行者用道路" (xanh, bien phu gio) o cong vao,
    "車両進入禁止" (do) o mieng ngo; non giao thong canh bien;
  * coc chan (bollard) thep o mieng pho phia nga tu;
  * bang ban do "渋谷センター街 案内図" o gan cong (diem tuong tac).
Noi dung chu tren bien la tu che (ten cua hang hu cau, khong thuong hieu that), xem cg_shop_art.py.
Tat ca la hinh hoc trong o ban do (va cham theo tam giac). Diem tuong tac ghi vao "infos" cua file the gioi.

Quy uoc slot CGShop (xem center_gai_shops.py): UV0 = toa do anh trong atlas T_CGShop (truyen (u, -v)),
UV1 = (che do, do nham): -2 khong bao gio sang, -1 chi sang ve dem.
"""
import math

from shapely.geometry import LineString, Point

import street_props as sp

UNLIT, LIT_NIGHT = -2.0, -1.0
POLE_H = 12.0          # cot dien be tong 12 m (loai thong dung trong pho Tokyo)
SIGN_POLE_R = 0.03     # cot bien bao thep ma kem phi 60,5 mm
MAX_POLES = 9


def _unit(v):
    L = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / L for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _swatch_uv(rect):
    u0, v0, du, dv = rect
    return (u0 + du / 2.0, -(v0 + dv / 2.0))


def disc_v(mesh, c, up, r, rect, outward, uv1, sides=24, uv=None):
    """Dia dung (mat bien tron): mat truoc quay ra 'outward', anh o atlas 'rect' phu vua dia.
    uv = (u, v) co dinh thi ca dia lay mot mau (mat sau bien)."""
    right = _unit(_cross(up, outward))
    gn = sp.G(*outward)
    if uv is None:
        u0, v0, du, dv = rect
        cuv = (u0 + du / 2.0, -(v0 + dv / 2.0))
    else:
        cuv = uv
    ci = mesh.vert(sp.G(*c), gn, cuv, sp.WHITE, uv1, None)
    ring = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides
        ca, sa = math.cos(a), math.sin(a)
        p = (c[0] + (right[0] * ca + up[0] * sa) * r, c[1] + (right[1] * ca + up[1] * sa) * r,
             c[2] + (right[2] * ca + up[2] * sa) * r)
        t = cuv if uv is not None else (u0 + du * (0.5 + 0.5 * ca), -(v0 + dv * (0.5 - 0.5 * sa)))
        ring.append(mesh.vert(sp.G(*p), gn, t, sp.WHITE, uv1, None))
    for k in range(sides):
        mesh.idx.extend((ci, ring[k], ring[(k + 1) % sides]))


def cyl_uv(mesh, x, y, z0, z1, r, uv, uv1, sides=12, cap=True):
    """Tru tron dung, ca be mat lay mot diem atlas 'uv' (o mau tron cua T_CGShop)."""
    r0, r1 = [], []
    for k in range(sides + 1):
        a = 2.0 * math.pi * k / sides
        ca, sa = math.cos(a), math.sin(a)
        n = sp.G(ca, sa, 0.0)
        r0.append(mesh.vert(sp.G(x + ca * r, y + sa * r, z0), n, uv, sp.WHITE, uv1, None))
        r1.append(mesh.vert(sp.G(x + ca * r, y + sa * r, z1), n, uv, sp.WHITE, uv1, None))
    for k in range(sides):
        mesh.idx.extend((r0[k], r0[k + 1], r1[k + 1], r0[k], r1[k + 1], r1[k]))
    if cap:
        up = sp.G(0.0, 0.0, 1.0)
        c = mesh.vert(sp.G(x, y, z1), up, uv, sp.WHITE, uv1, None)
        top = [mesh.vert(sp.G(x + math.cos(2 * math.pi * k / sides) * r, y + math.sin(2 * math.pi * k / sides) * r, z1),
                         up, uv, sp.WHITE, uv1, None) for k in range(sides)]
        for k in range(sides):
            mesh.idx.extend((c, top[k], top[(k + 1) % sides]))


class StreetInfra:
    def __init__(self, cg):
        self.cg = cg
        self.h01 = cg.h01
        self.art = cg.shop_atlas or {}
        self.infos = []          # (x, y, z_tam, huong (fx, fy), (day, rong, cao) m, ten, noi dung)
        self.taken = []          # (x, y, r) da dat do vat
        self.stats = {}

    # ------------------------------------------------------------------ tien ich
    def _sw(self, name):
        return _swatch_uv(self.art["swatch"][name])

    def _door_pts(self):
        if not hasattr(self, "_doors"):
            pts = []
            if self.cg.shops is not None:
                for bay in self.cg.shops.bays:
                    x, y, _ = self.cg.shops._P(bay.e, bay.a + bay.door, 0.0)
                    pts.append((x, y))
            self._doors = pts
        return self._doors

    def free(self, x, y, r, keep_out=(), door_r=1.9, need_area=True):
        """Cho trong de dat do vat ban kinh r: tren mat pho (neu need_area), khong de len dai truoc mat tien
        cua hang, cach cua vao, cot den / cot cong va do vat da dat."""
        cg = self.cg
        if need_area and not cg.area.contains(Point(x, y).buffer(r + 0.1)):
            return False
        if cg.bu.intersects(Point(x, y).buffer(r + 0.25)):
            return False
        if cg.shops is not None and cg.shops.covers(x, y):
            return False
        for (a, b) in keep_out:
            if math.hypot(x - a, y - b) < r + 0.9:
                return False
        for (a, b) in self._door_pts():
            if math.hypot(x - a, y - b) < door_r:
                return False
        for (a, b, rr) in self.taken:
            if math.hypot(x - a, y - b) < r + rr + 0.3:
                return False
        return True

    def _take(self, x, y, r):
        self.taken.append((x, y, r))

    def _info(self, x, y, zc, f, box, name, text):
        self.infos.append((x, y, zc, f, box, name, text))

    # ------------------------------------------------------------------ bien bao tron / chu nhat
    def sign_disc(self, ctx, x, y, zc, f, r, rect):
        """Bien tron phan quang: mat truoc (CGShop, do nham 0,32), mat sau va vanh nhom, 2 dai kep vao cot."""
        m = ctx.meshes_at((x, y))
        shop, metal = m["CGShop"], m["Metal"]
        fo = (f[0], f[1], 0.0)
        d = SIGN_POLE_R + 0.025
        c = (x + f[0] * d, y + f[1] * d, zc)
        disc_v(shop, (c[0] + f[0] * 0.004, c[1] + f[1] * 0.004, zc), (0.0, 0.0, 1.0), r, self.art[rect] if isinstance(rect, str) else rect,
               fo, (UNLIT, 0.32))
        disc_v(metal, (c[0] - f[0] * 0.004, c[1] - f[1] * 0.004, zc), (0.0, 0.0, 1.0), r, None, (-f[0], -f[1], 0.0),
               (sp.METAL_GALV, 0.0), uv=(0.0, 0.0))
        # vanh mep (nhom gap) va gia kep
        side = (-f[1], f[0])
        for zz in (zc - r * 0.55, zc + r * 0.55):
            sp.beam(metal, (x - side[0] * 0.05, y - side[1] * 0.05, zz), (x + side[0] * 0.05, y + side[1] * 0.05, zz), 0.035,
                    uv1=(sp.METAL_GALV, 0.0))
            sp.beam(metal, (x, y, zz), (c[0] - f[0] * 0.004, c[1] - f[1] * 0.004, zz), 0.03, uv1=(sp.METAL_GALV, 0.0))

    def sign_plate(self, ctx, x, y, zc, f, w, h, rect, standoff=None):
        """Bien chu nhat (bien phu, bien canh bao) ap vao cot tron / tuong: mat truoc CGShop, khung nhom."""
        m = ctx.meshes_at((x, y))
        d = SIGN_POLE_R + 0.025 if standoff is None else standoff
        c = (x + f[0] * d, y + f[1] * d, zc)
        fo = (f[0], f[1], 0.0)
        right = (-f[1], f[0], 0.0)
        sp.face(m["CGShop"], (c[0] + f[0] * 0.006, c[1] + f[1] * 0.006, zc), right, (0.0, 0.0, 1.0), w, h,
                self.art[rect] if isinstance(rect, str) else rect, fo, (UNLIT, 0.34))
        sp.obox(m["Metal"], c[0], c[1], zc - h / 2.0 - 0.006, zc + h / 2.0 + 0.006, (-f[1], f[0]),
                w / 2.0 + 0.006, 0.005, uv1=(sp.METAL_GALV, 0.0))

    def sign_post(self, ctx, x, y, z0, top):
        m = ctx.meshes_at((x, y))
        sp.cylinder(m["Metal"], x, y, z0 - 0.15, top, SIGN_POLE_R, SIGN_POLE_R, 10, uv1=(sp.METAL_GALV, 0.0))
        sp.cylinder(m["Metal"], x, y, top, top + 0.03, SIGN_POLE_R + 0.004, 0.012, 10, uv1=(sp.METAL_GALV, 0.0))

    def cone(self, ctx, x, y, z0, key):
        """Non giao thong do 70 cm: de vuong den, hai dai phan quang trang."""
        m = ctx.meshes_at((x, y))
        shop = m["CGShop"]
        red, white = self._sw("red"), self._sw("white")
        a = self.h01("cgcone", *key) * math.pi
        t = (math.cos(a), math.sin(a))
        sp.obox(m["Metal"], x, y, z0, z0 + 0.04, t, 0.19, 0.19, uv1=(sp.METAL_DARK, 0.0))
        # than non: 4 doan thon xen mau do / trang
        segs = [(0.04, 0.30, 0.15, 0.11, red), (0.30, 0.40, 0.11, 0.095, white), (0.40, 0.50, 0.095, 0.08, red),
                (0.50, 0.58, 0.08, 0.068, white), (0.58, 0.70, 0.068, 0.03, red)]
        for (za, zb, ra, rb, col) in segs:
            self._cone_seg(shop, x, y, z0 + za, z0 + zb, ra, rb, col)

    @staticmethod
    def _cone_seg(mesh, x, y, z0, z1, r0, r1, uv, sides=12):
        slope = (r0 - r1) / max(z1 - z0, 1e-3)
        a0, a1 = [], []
        for k in range(sides + 1):
            a = 2.0 * math.pi * k / sides
            ca, sa = math.cos(a), math.sin(a)
            n = sp.G(*_unit((ca, sa, slope)))
            a0.append(mesh.vert(sp.G(x + ca * r0, y + sa * r0, z0), n, uv, sp.WHITE, (UNLIT, 0.55), None))
            a1.append(mesh.vert(sp.G(x + ca * r1, y + sa * r1, z1), n, uv, sp.WHITE, (UNLIT, 0.55), None))
        for k in range(sides):
            mesh.idx.extend((a0[k], a0[k + 1], a1[k + 1], a0[k], a1[k + 1], a1[k]))

    # ------------------------------------------------------------------ mieng ngo
    def side_gaps(self, s_from, s_to):
        """Cac khoang ho tren hai day tuong (mieng ngo ngang, loi di giua hai nha): (s_dau, s_cuoi, ben).
        Tim bang cach do khoang cach toi tuong moi 0,5 m doc pho."""
        cg = self.cg
        out = []
        for sg in (1, -1):
            run = None
            s = s_from
            while s <= s_to:
                q, t, n = cg.frame_at(s)
                d = cg.wall_dist(q[0], q[1], n[0] * sg, n[1] * sg)
                open_ = d is None or d > 7.5 + 1.5
                if open_ and run is None:
                    run = s
                elif not open_ and run is not None:
                    if s - run >= 2.5:
                        out.append((run, s, sg))
                    run = None
                s += 0.5
        return sorted(out)

    def _corner(self, s, sg, toward):
        """Goc nha o mep khoang ho: diem tren tuong mat pho gan s (lui 'toward' * 0,3 m vao phia co tuong:
        toward = -1 o mep dau khoang ho, +1 o mep cuoi)."""
        cg = self.cg
        for k in range(1, 6):
            ss = s + toward * 0.3 * k
            q, t, n = cg.frame_at(ss)
            d = cg.wall_dist(q[0], q[1], n[0] * sg, n[1] * sg)
            if d is not None and d <= 9.0:
                return (q[0] + n[0] * sg * d, q[1] + n[1] * sg * d), t, (n[0] * sg, n[1] * sg), d
        return None

    # ------------------------------------------------------------------ cot dien
    def utility_pole(self, ctx, x, y, z0, along, key):
        """Cot dien be tong 12 m kieu Tokyo. along = huong day dien chay (don vi). Tra ve diem treo day
        (cao the 3 pha, ha the 2 day, cap vien thong) de noi nhip va day xuong nha."""
        m = ctx.meshes_at((x, y))
        conc, metal, shop = m["Concrete"], m["Metal"], m["CGShop"]
        galv, light, dark = (sp.METAL_GALV, 0.0), (sp.METAL_LIGHT, 0.0), (sp.METAL_DARK, 0.0)
        ax, ay = along
        lx, ly = -ay, ax                     # ngang day
        H = POLE_H
        R0, R1 = 0.19, 0.12

        def r_at(z):
            return R0 + (R1 - R0) * max(0.0, min(1.0, (z - z0) / H))

        sp.cylinder(conc, x, y, z0 - 0.2, z0 + H, R0, R1, 14, uv1=(sp.CONC_LIGHT, 0.0), cap=False)
        sp.cylinder(metal, x, y, z0 + H, z0 + H + 0.12, R1 + 0.005, 0.03, 10, uv1=dark)     # mu chup dau cot
        # ao bao ve chan cot (soc vang den, nhua phan quang)
        yel, blk = self._sw("yellow"), self._sw("black")
        zz = z0 + 0.25
        k = 0
        while zz < z0 + 1.95:
            h = 0.22 if k % 2 == 0 else 0.12
            cyl_uv(shop, x, y, zz, zz + h, r_at(zz) + 0.012, yel if k % 2 == 0 else blk, (UNLIT, 0.5), 14, cap=False)
            zz += h
            k += 1
        # ong luon cap (ong thep ma kem) chay doc cot len hop noi, phia trong ngo
        rx, ry = x + ax * (R0 + 0.035), y + ay * (R0 + 0.035)
        sp.cylinder(metal, rx, ry, z0, z0 + 5.2, 0.035, 0.035, 8, uv1=galv)
        for zb in (z0 + 1.0, z0 + 2.6, z0 + 4.2):
            sp.cylinder(metal, x, y, zb, zb + 0.05, r_at(zb) + 0.008, r_at(zb) + 0.008, 14, uv1=galv, cap=False)
        # bu-long leo (bat dau 2,6 m, so le hai ben, vuong goc huong day)
        zz, k = z0 + 2.6, 0
        while zz < z0 + H - 1.8:
            sg = 1 if k % 2 == 0 else -1
            r = r_at(zz)
            a = (x + lx * sg * r, y + ly * sg * r, zz)
            b = (x + lx * sg * (r + 0.24), y + ly * sg * (r + 0.24), zz + 0.02)
            sp.beam(metal, a, b, 0.024, uv1=galv)
            zz += 0.45
            k += 1
        # bien so cot (doc, trang chu den), bien canh bao cao the, bien cam do xe dap: nhin ra pho
        f = (-ax, -ay)
        pr = r_at(z0 + 2.4)
        self.sign_plate(ctx, x, y, z0 + 2.55, f, 0.14, 0.56, "pole_plate", standoff=pr + 0.005)
        self.sign_plate(ctx, x, y, z0 + 3.25, f, 0.40, 0.20, "sign_hv", standoff=r_at(z0 + 3.2) + 0.005)
        self._info(x + f[0] * (pr + 0.05), y + f[1] * (pr + 0.05), z0 + 2.75, f, (0.3, 0.6, 1.3),
                   "Biển số cột điện",
                   "Biển số cột điện (渋 宇田川 12): cột nào ở Nhật cũng có mã số để báo hỏng hay sự cố. "
                   "Biển vàng 危険 高電圧 = nguy hiểm, điện cao thế: không trèo, không chạm dây.")
        if self.h01("cgnobike", *key) < 0.6:
            self.sign_plate(ctx, x, y, z0 + 1.75, f, 0.46, 0.23, "sign_nobike",
                            standoff=r_at(z0 + 1.7) + 0.005)
        # den duong canh tay (LED) nho ra ngo, cao 6 m
        za = z0 + 6.0
        tip = (x + lx * 1.15, y + ly * 1.15, za + 0.35)
        sp.beam(metal, (x + lx * r_at(za), y + ly * r_at(za), za), tip, 0.045, uv1=light)
        sp.cylinder(metal, x, y, za - 0.06, za + 0.06, r_at(za) + 0.01, r_at(za) + 0.01, 14, uv1=light, cap=False)
        sp.obox(metal, tip[0] + lx * 0.18, tip[1] + ly * 0.18, tip[2] - 0.06, tip[2], (lx, ly), 0.24, 0.1, uv1=light)
        sp.face(shop, (tip[0] + lx * 0.18, tip[1] + ly * 0.18, tip[2] - 0.062), (lx, ly, 0.0), (ax, ay, 0.0), 0.4, 0.14,
                self.art["swatch"]["white"], (0.0, 0.0, -1.0), (LIT_NIGHT, 0.2))
        # hop noi cap vien thong (den) va cap vien thong chinh
        zt = z0 + 6.6
        sp.beam(metal, (x, y, zt), (x - lx * 0.45, y - ly * 0.45, zt), 0.05, uv1=galv)
        cl = (x - lx * 0.45, y - ly * 0.45)
        sp.beam(metal, (cl[0] - ax * 0.3, cl[1] - ay * 0.3, zt - 0.12), (cl[0] + ax * 0.3, cl[1] + ay * 0.3, zt - 0.12), 0.16,
                uv1=dark)
        tel = [(cl[0], cl[1], zt - 0.12)]
        # gia ha the (3 su ong xep doc) va may bien ap tren cot
        zl = z0 + 8.4
        rack = (x + lx * (r_at(zl) + 0.08), y + ly * (r_at(zl) + 0.08))
        sp.beam(metal, (rack[0], rack[1], zl - 0.25), (rack[0], rack[1], zl + 0.45), 0.04, uv1=galv)
        low = []
        for k in range(3):
            zz = zl - 0.15 + 0.28 * k
            sp.cylinder(metal, rack[0] + lx * 0.04, rack[1] + ly * 0.04, zz - 0.05, zz + 0.05, 0.045, 0.045, 8,
                        uv1=(sp.METAL_WHITE, 0.0))
            low.append((rack[0] + lx * 0.09, rack[1] + ly * 0.09, zz))
        if self.h01("cgtrans", *key) < 0.75:
            tz = z0 + 7.3
            tx, ty = x - lx * (r_at(tz) + 0.32), y - ly * (r_at(tz) + 0.32)
            sp.beam(metal, (x, y, tz + 0.15), (tx, ty, tz + 0.15), 0.07, uv1=galv)
            sp.beam(metal, (x, y, tz + 0.75), (tx, ty, tz + 0.75), 0.07, uv1=galv)
            for j, o in enumerate((-0.34, 0.34) if self.h01("cgtr2", *key) < 0.5 else (0.0,)):
                cx, cy = tx + ax * o, ty + ay * o
                sp.cylinder(metal, cx, cy, tz, tz + 0.88, 0.27, 0.27, 14, uv1=light)
                sp.cylinder(metal, cx, cy, tz + 0.88, tz + 0.94, 0.29, 0.29, 14, uv1=light)
                for bo in (-0.12, 0.12):
                    sp.cylinder(metal, cx + ax * bo, cy + ay * bo, tz + 0.94, tz + 1.12, 0.035, 0.025, 8,
                                uv1=(sp.METAL_WHITE, 0.0))
                # ca vat lam mat (gan doc)
                for k in range(5):
                    a = 2.0 * math.pi * k / 5.0 + j
                    px, py = cx + math.cos(a) * 0.27, cy + math.sin(a) * 0.27
                    sp.beam(metal, (px, py, tz + 0.1), (px, py, tz + 0.75), 0.02, uv1=light)
            self.stats["cg_transformers"] = self.stats.get("cg_transformers", 0) + 1
        # xa ngang cao the (thep goc ma kem) + su cach dien
        high = []
        for za, half, ks in ((z0 + H - 0.45, 0.95, (-1.0, 0.0, 1.0)), (z0 + H - 1.35, 0.8, (-1.0, 1.0))):
            r = r_at(za)
            a = (x - lx * half, y - ly * half, za)
            b = (x + lx * half, y + ly * half, za)
            sp.beam(metal, a, b, 0.08, uv1=galv)
            # thanh chong cheo
            for sg in (-1.0, 1.0):
                sp.beam(metal, (x + lx * sg * r, y + ly * sg * r, za - 0.55),
                        (x + lx * sg * half * 0.6, y + ly * sg * half * 0.6, za - 0.04), 0.035, uv1=galv)
            for k in ks:
                ix, iy = x + lx * half * 0.88 * k, y + ly * half * 0.88 * k
                if k == 0.0:
                    ix, iy = x + ax * (r + 0.1), y + ay * (r + 0.1)
                sp.cylinder(metal, ix, iy, za + 0.04, za + 0.24, 0.05, 0.04, 8, uv1=(sp.METAL_WHITE, 0.0), cap=False)
                for zr in (za + 0.09, za + 0.16):
                    sp.cylinder(metal, ix, iy, zr, zr + 0.025, 0.07, 0.07, 8, uv1=(sp.METAL_WHITE, 0.0))
                high.append((ix, iy, za + 0.25))
        return {"high": high[:3], "low": low[:2], "tel": tel, "xy": (x, y)}

    def poles(self, ctx, keep_out):
        """Cot dien o mieng cac ngo ngang (tranh cua vao, mat tien cua hang). Tra ve danh sach cot da dung."""
        cg = self.cg
        gaps = self.side_gaps(cg.s0 + 12.0, cg.s1 - 3.0)
        out = []
        for (sa, sb, sg) in gaps:
            if len(out) >= MAX_POLES:
                break
            key = (round(sa), sg)
            # goc dau hoac goc cuoi cua mieng ngo
            first = self.h01("cgpolecorner", *key) < 0.5
            ends = [(sa, -1.0), (sb, 1.0)] if first else [(sb, 1.0), (sa, -1.0)]
            placed = None
            for (s_edge, toward) in ends:
                c = self._corner(s_edge, sg, toward)
                if c is None:
                    continue
                (wx, wy), t, nn, d = c
                # vao trong ngo ~1 m tu day tuong mat pho, cach tuong ben ngo ~0,6 m
                gx, gy = t[0] * -toward, t[1] * -toward          # tu goc huong vao giua khoang ho
                for depth, side in ((1.1, 0.6), (0.7, 0.6), (1.1, 0.9), (1.6, 0.8), (0.5, 0.9), (2.2, 1.0)):
                    px, py = wx + nn[0] * depth + gx * side, wy + nn[1] * depth + gy * side
                    deep = (px + nn[0] * 3.0, py + nn[1] * 3.0)
                    if cg.bu.intersects(Point(px, py).buffer(0.35)) or cg.bu.contains(Point(*deep)):
                        continue
                    if not self.free(px, py, 0.25, keep_out, need_area=False):
                        continue
                    placed = (px, py, t, nn, toward, (wx, wy), d)
                    break
                if placed is not None:
                    break
            if placed is None:
                continue
            px, py, t, nn, toward, wall, d = placed
            z0 = ctx.ground_z(px, py) if hasattr(ctx, "ground_z") else 0.0
            # day chay doc theo ngo (vao trong khu dan cu) va ngang qua pho
            pts = self.utility_pole(ctx, px, py, z0, (nn[0], nn[1]), key)
            pts["s"], pts["sg"], pts["t"], pts["n"], pts["wall"] = (sa + sb) / 2.0, sg, t, nn, wall
            self._take(px, py, 0.35)
            out.append(pts)
            # bien cam xe vao ngo o goc doi dien + non giao thong
            self._noentry(ctx, sa, sb, sg, toward, keep_out, key)
        self.stats["cg_utility_poles"] = len(out)
        return out

    def _noentry(self, ctx, sa, sb, sg, pole_toward, keep_out, key):
        cg = self.cg
        s_edge, toward = (sa, -1.0) if pole_toward > 0 else (sb, 1.0)
        c = self._corner(s_edge, sg, toward)
        if c is None:
            return
        (wx, wy), t, nn, d = c
        gx, gy = t[0] * -toward, t[1] * -toward
        cands = [(dp, sd) for sd in (0.45, 0.75, 1.1) for dp in (0.6, 0.2, 1.2, 1.8)]
        for depth, sd in cands:
            px, py = wx + nn[0] * depth + gx * sd, wy + nn[1] * depth + gy * sd
            if cg.bu.intersects(Point(px, py).buffer(0.2)) or not self.free(px, py, 0.15, keep_out, door_r=1.5,
                                                                              need_area=False):
                continue
            z0 = ctx.ground_z(px, py) if hasattr(ctx, "ground_z") else 0.0
            f = (-nn[0], -nn[1])                       # mat bien nhin ra pho (xe tu pho re vao ngo)
            self.sign_post(ctx, px, py, z0, z0 + 2.75)
            self.sign_disc(ctx, px, py, z0 + 2.35, f, 0.3, "sign_noentry")
            self._info(px + f[0] * 0.06, py + f[1] * 0.06, z0 + 2.2, f, (0.3, 0.7, 1.1), "Biển cấm xe",
                       "Biển 車両進入禁止 (tròn đỏ, vạch trắng): cấm mọi xe đi vào ngõ từ phía này. "
                       "Người đi bộ vẫn vào được.")
            self._take(px, py, 0.2)
            self.stats["cg_signs"] = self.stats.get("cg_signs", 0) + 1
            # 1-2 non giao thong canh chan bien
            n_c = 0
            for j in range(4):
                if n_c >= 1 + (self.h01("cgcone2", *key) < 0.5):
                    break
                cx, cy = px + gx * (0.5 + 0.45 * j) + nn[0] * 0.2, py + gy * (0.5 + 0.45 * j) + nn[1] * 0.2
                if self.free(cx, cy, 0.2, keep_out, door_r=1.5, need_area=False) and \
                        not cg.bu.intersects(Point(cx, cy).buffer(0.25)):
                    n_c += 1
                    self.cone(ctx, cx, cy, ctx.ground_z(cx, cy) if hasattr(ctx, "ground_z") else 0.0, key + (j,))
                    self._take(cx, cy, 0.2)
                    self.stats["cg_cones"] = self.stats.get("cg_cones", 0) + 1
            return

    def wires(self, ctx, poles):
        """Day dien giua cac cot (vong theo trong luc) va day xuong nha, day qua pho."""
        cg = self.cg
        n = 0
        done = set()
        for i, a in enumerate(poles):
            best = None
            for j, b in enumerate(poles):
                if i == j or (min(i, j), max(i, j)) in done:
                    continue
                dist = math.hypot(a["xy"][0] - b["xy"][0], a["xy"][1] - b["xy"][1])
                if 8.0 < dist < 48.0 and (best is None or dist < best[0]):
                    ln = LineString([a["xy"], b["xy"]])
                    if ln.intersection(cg.bu).length > 0.6:
                        continue
                    best = (dist, j, b)
            if best is not None:
                dist, j, b = best
                done.add((min(i, j), max(i, j)))
                mid = ((a["xy"][0] + b["xy"][0]) / 2.0, (a["xy"][1] + b["xy"][1]) / 2.0)
                w = ctx.meshes_at(mid)["Wire"]
                for p, q in zip(a["high"], b["high"]):
                    sp.catenary(w, p, q, 0.22 + 0.011 * dist, 0.009, n=10)
                for p, q in zip(a["low"], b["low"]):
                    sp.catenary(w, p, q, 0.35 + 0.014 * dist, 0.014, n=10)
                for p, q in zip(a["tel"], b["tel"]):
                    sp.catenary(w, p, q, 0.45 + 0.016 * dist, 0.022, n=10)
                n += 1
            # day xuong nha: hai nha hai ben mieng ngo + mot day cheo qua pho sang nha doi dien
            px, py = a["xy"]
            t, nn = a["t"], a["n"]
            targets = []
            for sgn in (1.0, -1.0):
                # tuong ben ngo (song song nn) o hai phia cot
                ray = LineString([(px, py), (px + t[0] * sgn * 6.0, py + t[1] * sgn * 6.0)])
                hit = ray.intersection(cg.bu)
                if not hit.is_empty:
                    dd = Point(px, py).distance(hit)
                    targets.append((px + t[0] * sgn * (dd - 0.05) - nn[0] * 0.6, py + t[1] * sgn * (dd - 0.05) - nn[1] * 0.6))
            q, tt, n2 = cg.frame_at(a["s"])
            d_op = cg.wall_dist(q[0], q[1], -n2[0] * a["sg"], -n2[1] * a["sg"])
            if d_op is not None:
                targets.append((q[0] - n2[0] * a["sg"] * (d_op - 0.05), q[1] - n2[1] * a["sg"] * (d_op - 0.05)))
            for k, (tx, ty) in enumerate(targets[:3]):
                hb = cg._height_at(tx, ty)
                if hb < 6.0:
                    continue
                src = a["low"][k % len(a["low"])] if k < 2 else a["tel"][0]
                zt = min(hb - 0.6, (7.4 if k < 2 else 8.2) + 0.5 * self.h01("cgdrop", round(px), k))
                # day qua pho cao hon dau cot den (7,1 m)
                if k >= 2:
                    zt = max(zt, 7.6)
                    src = (src[0], src[1], max(src[2], 7.6)) if src[2] < 7.6 else src
                dist = math.hypot(tx - px, ty - py)
                w = ctx.meshes_at(((tx + px) / 2.0, (ty + py) / 2.0))["Wire"]
                sp.catenary(w, src, (tx, ty, zt), 0.12 + 0.02 * dist, 0.008, n=8)
                # gia do day tren tuong
                sp.beam(ctx.meshes_at((tx, ty))["Metal"], (tx, ty, zt - 0.05), (tx, ty, zt + 0.08), 0.05,
                        uv1=(sp.METAL_DARK, 0.0))
                n += 1
        self.stats["cg_pole_wires"] = n
        return n

    # ------------------------------------------------------------------ cong vao: bien di bo, coc chan, ban do
    def entrance_sign(self, ctx, keep_out):
        """Bien tron xanh "歩行者用道路" + bien phu gio (11 - 翌5) tren cot thep canh cot cong ben phai."""
        cg = self.cg
        q, t, n = cg.frame_at(50.0)
        posts = sorted(cg.gate_posts, key=lambda p: (p[0] - q[0]) * n[0] + (p[1] - q[1]) * n[1])  # phai truoc
        for (gx, gy) in posts:
            sg = 1.0 if (gx - q[0]) * n[0] + (gy - q[1]) * n[1] > 0 else -1.0
            for dt in (-1.3, -1.8, -2.4, -0.9):
                for dn in (0.0, 0.35, -0.35):
                    px, py = gx + t[0] * dt + n[0] * sg * dn, gy + t[1] * dt + n[1] * sg * dn
                    if not self.free(px, py, 0.15, [p for p in keep_out if math.hypot(p[0] - gx, p[1] - gy) > 0.1],
                                     door_r=1.5, need_area=False):
                        continue
                    if cg.bu.intersects(Point(px, py).buffer(0.3)):
                        continue
                    z0 = ctx.ground_z(px, py) if hasattr(ctx, "ground_z") else 0.0
                    f = (-t[0], -t[1])                   # nhin ve phia nga tu (nguoi buoc vao pho)
                    self.sign_post(ctx, px, py, z0, z0 + 2.75)
                    self.sign_disc(ctx, px, py, z0 + 2.38, f, 0.3, "sign_ped")
                    self.sign_plate(ctx, px, py, z0 + 1.88, f, 0.6, 0.3, "sign_aux")
                    self._info(px + f[0] * 0.06, py + f[1] * 0.06, z0 + 2.1, f, (0.3, 0.75, 1.2), "Biển đường đi bộ",
                               "Biển 歩行者用道路 (tròn xanh, hai người đi bộ): đường dành cho người đi bộ. "
                               "Biển phụ: 11 giờ trưa đến 5 giờ sáng hôm sau (11 - 翌5) cấm xe; ngoài giờ đó "
                               "xe chở hàng được vào giao hàng cho cửa hàng.")
                    self._take(px, py, 0.2)
                    self.stats["cg_signs"] = self.stats.get("cg_signs", 0) + 1
                    return True
        return False

    def bollards(self, ctx, keep_out):
        """Coc chan thep son den, dai phan quang vang, o mieng pho phia nga tu (hai ben, giua de trong cho xe giao hang)."""
        cg = self.cg
        n_b = 0
        s = cg.s0 + 0.7
        q, t, n = cg.frame_at(s)
        black = (sp.METAL_DARK, 0.0)
        yel = self._sw("yellow")
        for sg in (1, -1):
            d = cg.wall_dist(q[0], q[1], n[0] * sg, n[1] * sg) or 7.5
            off = 2.8 + 0.3 + 0.9
            while off < min(d, 7.3) - 0.9:
                x, y = q[0] + n[0] * sg * off, q[1] + n[1] * sg * off
                if self.free(x, y, 0.1, keep_out, door_r=1.4):
                    m = ctx.meshes_at((x, y))
                    sp.cylinder(m["Metal"], x, y, -0.05, 0.86, 0.076, 0.076, 12, uv1=black, cap=False)
                    sp.cylinder(m["Metal"], x, y, 0.86, 0.9, 0.076, 0.05, 12, uv1=black)
                    sp.cylinder(m["Metal"], x, y, 0.0, 0.04, 0.11, 0.1, 12, uv1=(sp.METAL_GALV, 0.0))
                    cyl_uv(m["CGShop"], x, y, 0.70, 0.76, 0.079, yel, (UNLIT, 0.3), 12, cap=False)
                    self._take(x, y, 0.1)
                    n_b += 1
                off += 1.5
        self.stats["cg_bollards"] = n_b
        return n_b

    def map_board(self, ctx, keep_out):
        """Bang ban do khu pho (dung tren 2 cot, mai che nho) gan cong; mat bang nhin ve nga tu."""
        cg = self.cg
        rect = self.art.get("map_board")
        if not rect:
            return False
        W, H, Z0 = 1.7, 0.85, 0.85
        gq, gt, gn = cg.frame_at(50.0)
        best = None
        for ds in (-3.0, -4.5, -6.0, -2.0, -7.5, 3.5, 5.5):
            for sg in (1, -1):
                for off in (4.6, 5.2, 4.0, 5.8, 6.4, 3.6):
                    q, t, n = cg.frame_at(50.0 + ds)
                    cx, cy = q[0] + n[0] * sg * off, q[1] + n[1] * sg * off
                    ends = [(cx + n[0] * k * (W / 2.0 + 0.1), cy + n[1] * k * (W / 2.0 + 0.1)) for k in (-1.0, 0.0, 1.0)]
                    front = (cx - t[0] * 1.0, cy - t[1] * 1.0)
                    pts = ends + [front]
                    if any(cg.bu.intersects(Point(*p).buffer(0.45)) for p in pts):
                        continue
                    if any(getattr(ctx, "on_road", lambda a, b: False)(*p) for p in pts):
                        continue
                    if cg.area.contains(Point(cx, cy)) and off - W / 2.0 < 2.8 + 0.3 + 0.2:
                        continue
                    if not all(self.free(p[0], p[1], 0.15, keep_out, door_r=2.2, need_area=False) for p in pts):
                        continue
                    # con loi di >= 1,3 m giua bang va mat tien cua hang / tuong
                    out_end = (cx + n[0] * sg * (W / 2.0 + 1.3), cy + n[1] * sg * (W / 2.0 + 1.3))
                    if cg.bu.contains(Point(*out_end)) or (cg.shops is not None and cg.shops.covers(*out_end)):
                        continue
                    score = abs(ds + 3.0) + 0.3 * abs(off - 4.6) + (0.5 if sg < 0 else 0.0)
                    if best is None or score < best[0]:
                        best = (score, cx, cy, t, n)
        if best is None:
            return False
        _, cx, cy, t, n = best
        f = (-t[0], -t[1])
        z0 = ctx.ground_z(cx, cy) if hasattr(ctx, "ground_z") else 0.0
        m = ctx.meshes_at((cx, cy))
        metal, shop = m["Metal"], m["CGShop"]
        across = (n[0], n[1])
        for k in (-1.0, 1.0):
            px, py = cx + across[0] * k * (W / 2.0 - 0.08), cy + across[1] * k * (W / 2.0 - 0.08)
            sp.obox(metal, px, py, z0 - 0.05, z0 + Z0 + H + 0.32, across, 0.04, 0.04, uv1=(sp.METAL_DARK, 0.0))
            sp.obox(metal, px, py, z0, z0 + 0.03, across, 0.1, 0.1, uv1=(sp.METAL_GALV, 0.0))
        # khung bang (hop mong) + mat ban do + mai che
        sp.obox(metal, cx, cy, z0 + Z0 - 0.05, z0 + Z0 + H + 0.05, across, W / 2.0, 0.035, uv1=(sp.METAL_DARK, 0.0))
        sp.face(shop, (cx + f[0] * 0.037, cy + f[1] * 0.037, z0 + Z0 + H / 2.0), (-f[1], f[0], 0.0), (0.0, 0.0, 1.0),
                W - 0.06, H - 0.06, rect, (f[0], f[1], 0.0), (LIT_NIGHT, 0.25))
        sp.face(shop, (cx - f[0] * 0.037, cy - f[1] * 0.037, z0 + Z0 + H / 2.0), (f[1], -f[0], 0.0), (0.0, 0.0, 1.0),
                W - 0.06, H - 0.06, self.art["swatch"]["blue"], (-f[0], -f[1], 0.0), (UNLIT, 0.4))
        zr = z0 + Z0 + H + 0.32
        sp.quad(metal, [(cx - across[0] * (W / 2.0 + 0.08) + f[0] * 0.28, cy - across[1] * (W / 2.0 + 0.08) + f[1] * 0.28, zr - 0.1),
                        (cx + across[0] * (W / 2.0 + 0.08) + f[0] * 0.28, cy + across[1] * (W / 2.0 + 0.08) + f[1] * 0.28, zr - 0.1),
                        (cx + across[0] * (W / 2.0 + 0.08) - f[0] * 0.1, cy + across[1] * (W / 2.0 + 0.08) - f[1] * 0.1, zr),
                        (cx - across[0] * (W / 2.0 + 0.08) - f[0] * 0.1, cy - across[1] * (W / 2.0 + 0.08) - f[1] * 0.1, zr)],
                [(0, 0), (W, 0), (W, 0.4), (0, 0.4)], (0.0, 0.0, 1.0), (sp.METAL_DARK, 0.0))
        sp.quad(metal, [(cx - across[0] * (W / 2.0 + 0.08) + f[0] * 0.28, cy - across[1] * (W / 2.0 + 0.08) + f[1] * 0.28, zr - 0.1),
                        (cx + across[0] * (W / 2.0 + 0.08) + f[0] * 0.28, cy + across[1] * (W / 2.0 + 0.08) + f[1] * 0.28, zr - 0.1),
                        (cx + across[0] * (W / 2.0 + 0.08) - f[0] * 0.1, cy + across[1] * (W / 2.0 + 0.08) - f[1] * 0.1, zr),
                        (cx - across[0] * (W / 2.0 + 0.08) - f[0] * 0.1, cy - across[1] * (W / 2.0 + 0.08) - f[1] * 0.1, zr)],
                [(0, 0), (W, 0), (W, 0.4), (0, 0.4)], (0.0, 0.0, -1.0), (sp.METAL_DARK, 0.0))
        # den chieu bang (duoi mai)
        sp.face(shop, (cx + f[0] * 0.12, cy + f[1] * 0.12, zr - 0.075), (-f[1], f[0], 0.0), (f[0], f[1], 0.0), W - 0.3, 0.05,
                self.art["swatch"]["white"], (0.0, 0.0, -1.0), (LIT_NIGHT, 0.2))
        self._info(cx + f[0] * 0.06, cy + f[1] * 0.06, z0 + Z0 + H / 2.0, f, (0.3, W, H + 0.3), "Bản đồ phố Center Gai",
                   "渋谷センター街 案内図 (bản đồ khu phố): chấm đỏ 現在地 = bạn đang ở cổng vào. Phố đi bộ dài khoảng "
                   "260 m, chạy về phía khu Udagawa (宇田川町方面) và đường Inokashira (井の頭通り). "
                   "① Hiệu sách Aobado ② Mì Ibuki ③ Karaoke Stella ④ Drug Aoba ⑤ Đồ cũ Neon; có đồn cảnh sát (交番) "
                   "và nhà vệ sinh công cộng (公衆トイレ). Tên cửa hàng là hư cấu.")
        self._take(cx, cy, W / 2.0)
        self.stats["cg_map_boards"] = 1
        return True

    # ------------------------------------------------------------------ hieu sach nhieu tang (toa goc trai)
    def book_main(self, ctx, b, e, zc_max):
        """Bien ten hieu sach lon (nen xanh, chu trang) duoi tranh quang cao, tren mat tien tang tret."""
        rect = self.art.get("book_main")
        if not rect:
            return False
        p0, p1, L, et, en = e
        u0, v0, du, dv = rect
        w = min(0.92 * L, 7.8)
        h = w * dv / du
        zc = min(4.45 + h / 2.0, zc_max - h / 2.0)
        if zc - h / 2.0 < 4.2:
            return False
        mx, my = p0[0] + et[0] * L / 2.0, p0[1] + et[1] * L / 2.0
        m = ctx.meshes_at((mx, my))
        sp.obox(m["Metal"], mx + en[0] * 0.12, my + en[1] * 0.12, zc - h / 2.0 - 0.08, zc + h / 2.0 + 0.08, et,
                w / 2.0 + 0.08, 0.12, uv1=(sp.METAL_WHITE, 0.0))
        sp.face(m["CGShop"], (mx + en[0] * 0.245, my + en[1] * 0.245, zc), (-en[1], en[0], 0.0), (0.0, 0.0, 1.0), w, h,
                rect, (en[0], en[1], 0.0), (0.0, 0.35))
        # den pha nho tren dinh bien
        for k in (-0.35, 0.0, 0.35):
            bx, by = mx + et[0] * w * k, my + et[1] * w * k
            zz = zc + h / 2.0 + 0.12
            sp.beam(m["Metal"], (bx + en[0] * 0.24, by + en[1] * 0.24, zz), (bx + en[0] * 0.7, by + en[1] * 0.7, zz + 0.12), 0.03,
                    uv1=(sp.METAL_DARK, 0.0))
            sp.obox(m["Metal"], bx + en[0] * 0.74, by + en[1] * 0.74, zz + 0.05, zz + 0.16, et, 0.12, 0.06, uv1=(sp.METAL_DARK, 0.0))
        self.stats["cg_book_signs"] = self.stats.get("cg_book_signs", 0) + 1
        return True

    def book_bands(self, ctx, b, e, u0=1.3, width=7.2):
        """Bien ngang tung tang (2F-5F) cua hieu sach tren mat nha doc pho, gan goc cong vao."""
        bands = self.art.get("book_band") or []
        p0, p1, L, et, en = e
        w = min(width, L - u0 - 0.6)
        if w < 3.0:
            return 0
        n_b = 0
        uc = u0 + w / 2.0
        mx, my = p0[0] + et[0] * uc, p0[1] + et[1] * uc
        m = ctx.meshes_at((mx, my))
        for f, rect in zip(range(1, 5), bands):
            zc = f * sp.FLOOR_H + 2.95
            _, _, du, dv = rect
            h = w * dv / du
            if zc + h / 2.0 > b.height - 1.0:
                break
            sp.obox(m["Metal"], mx + en[0] * 0.07, my + en[1] * 0.07, zc - h / 2.0 - 0.04, zc + h / 2.0 + 0.04, et,
                    w / 2.0 + 0.04, 0.07, uv1=(sp.METAL_WHITE, 0.0))
            sp.face(m["CGShop"], (mx + en[0] * 0.145, my + en[1] * 0.145, zc), (-en[1], en[0], 0.0), (0.0, 0.0, 1.0), w, h,
                    rect, (en[0], en[1], 0.0), (LIT_NIGHT, 0.4))
            n_b += 1
        self.stats["cg_book_signs"] = self.stats.get("cg_book_signs", 0) + n_b
        return n_b

    def book_dir(self, ctx, x, y, et, en, z0):
        """Bien doc chi dan tang (B1-6F) nho ra o goc nha, hai mat nhin doc pho. Tra ve do cao dinh bien."""
        rect = self.art.get("book_dir")
        if not rect:
            return z0
        W, TH = 0.9, 0.22
        _, _, du, dv = rect
        H = W * dv / du
        m = ctx.meshes_at((x, y))
        cx, cy = x + en[0] * (0.15 + W / 2.0), y + en[1] * (0.15 + W / 2.0)
        sp.obox(m["Metal"], cx, cy, z0 - 0.05, z0 + H + 0.05, en, W / 2.0 + 0.03, TH / 2.0, uv1=(sp.METAL_WHITE, 0.0))
        for side in (1, -1):
            o = (et[0] * side, et[1] * side, 0.0)
            c = (cx + et[0] * side * (TH / 2.0 + 0.004), cy + et[1] * side * (TH / 2.0 + 0.004), z0 + H / 2.0)
            sp.face(m["CGShop"], c, (-o[1], o[0], 0.0), (0.0, 0.0, 1.0), W - 0.04, H - 0.04, rect, o, (LIT_NIGHT, 0.4))
        for zz in (z0 + 0.3, z0 + H - 0.3):
            sp.beam(m["Metal"], (x, y, zz), (x + en[0] * 0.17, y + en[1] * 0.17, zz), 0.06, uv1=(sp.METAL_DARK, 0.0))
        self.stats["cg_book_signs"] = self.stats.get("cg_book_signs", 0) + 1
        return z0 + H + 0.05

    # ------------------------------------------------------------------ tong hop
    def build(self, ctx, keep_out):
        self.entrance_sign(ctx, keep_out)
        self.map_board(ctx, keep_out)
        self.bollards(ctx, keep_out)
        poles = self.poles(ctx, keep_out)
        self.wires(ctx, poles)
        return dict(self.stats)

    def info_rows(self, ue_xy, ue_yaw):
        """Diem xem thong tin (C++ ETokyoUseKind::Look): hop an chan tia nhin, hien chu khi bam E."""
        rows = []
        for (x, y, zc, f, box, name, text) in self.infos:
            if not text:
                continue
            rows.append({"p": [*ue_xy(x, y), round(zc * 100.0, 1)], "yaw": ue_yaw(f[0], f[1]),
                         "box": [round(box[0] * 100.0, 1), round(box[1] * 100.0, 1), round(box[2] * 100.0, 1)],
                         "name": name, "text": text})
        return rows
