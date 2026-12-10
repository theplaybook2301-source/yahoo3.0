"""Chi tiet mat tien bang hinh khoi that (khong ve bang texture), dat bang instancing.

build_tiles.py goi FacadeBuilder.building() cho tung toa trong vung choi va ghi
Unreal/TokyoTrip/Content/MapData/shibuya_facade.json (+ shibuya_facade.bin). ATokyoFacadeDetail (C++) doc hai
file nay va dung moi loai mo-dun thanh mot Instanced Static Mesh rieng (mesh Nanite, co khoang cat theo loai).

  shibuya_facade.json  "modules": [[ten mesh, khoang cat (cm)], ...]  mesh o /Game/Tokyo/Facade/<ten>/<ten>
                       (make_props.py sinh MapData/Facade/<ten>.glb), "rows_file": ten file nhi phan
  shibuya_facade.bin   moi hang 8 so float32 little-endian: X, Y, Z, yaw, sx, sy, sz, loai
      X, Y, Z: cm Unreal (X = dong, Y = nam, Z = len); yaw: do, huong doc tuong (p0 -> p1 cua canh)
      sx, sy, sz: ty le theo truc mo-dun (x doc tuong, y ra ngoai tuong, z len); loai = chi so trong "modules"

Moi mo-dun co goc toa do nam TREN mat tuong va khong co mat sau, nen dat sat tuong khong bi z-fighting.

Luoi cua so o day PHAI trung voi shader M_TokyoFacade (chuoi FACADE trong Content/Python/tokyo_import.py):
spacingT, wFracT, zLoT, zHiT, floorT; tang tret cua hang cao 4,2 m; u = met doc chu vi, moi vong tuong bat dau
tu 0. Kieu 0..2 (nha o) bo bot cua so theo so ngau nhien tinh tren GPU, nen voi cac kieu nay chi dat do vat
tren tru tuong giua hai cot cua so (cuc nong may lanh, ong thoat nuoc, chup thong gio), khong dat khung cua.
"""
import math

from shapely.geometry import Polygon

# ---- luoi cua so cua shader (theo kieu mat tien 0..7)
SPACING = (3.0, 3.4, 2.7, 1.8, 1.5, 4.0, 4.0, 6.0)
WFRAC = (0.42, 0.66, 0.60, 0.80, 0.94, 0.0, 0.88, 0.30)
ZLO = (0.30, 0.06, 0.30, 0.22, 0.04, 0.0, 0.22, 0.40)
ZHI = (0.76, 0.80, 0.80, 0.86, 0.97, 0.0, 0.90, 0.72)
FLOOR = (2.9, 2.95, 3.0, 3.8, 3.9, 4.0, 5.0, 4.6)
SHOP_G0 = 4.2            # tang tret cua hang
SHOP_MULL = 2.4          # shader: mull = Pulse(u / 2.4, 0.0, 0.03)
SHOP_GLASS = (0.03, 0.74)  # phan kinh cua tang tret (ti le cua 4,2 m)
SHOP_FASCIA = 0.78       # bang bien hieu tu 0,78 * 4,2 m tro len


def window_size(style):
    """(rong, cao) lo cua so (m) cua mot kieu mat tien."""
    return WFRAC[style] * SPACING[style], (ZHI[style] - ZLO[style]) * FLOOR[style]


# Vien quanh cua so (m): be rong vien, do nho ra khoi tuong, bau cua nho them, day bau
WIN_TRIM = {
    3: (0.07, 0.10, 0.05, 0.05),   # van phong: khung nhom nho ra, mang nuoc (mizukiri) duoi bau
    6: (0.12, 0.22, 0.00, 0.00),   # nha ga / thuong mai lon: hop khung kim loai sau
    7: (0.20, 0.16, 0.08, 0.08),   # trung tam thuong mai: vien be tong duc san day, bau be tong
}

# (ten mesh, khoang cat cm). Thu tu = chi so "loai" trong file JSON.
MODULES = (
    ("Facade_Win3_Dark", 35000),
    ("Facade_Win3_Silver", 35000),
    ("Facade_Win6_Dark", 45000),
    ("Facade_Win6_Silver", 45000),
    ("Facade_Win7", 45000),
    ("Facade_Bar_Dark", 80000),
    ("Facade_Bar_Silver", 80000),
    ("Facade_Bar_White", 80000),
    ("Facade_AC", 14000),
    ("Facade_Pipe", 16000),
    ("Facade_Vent", 9000),
    ("Facade_Awning", 30000),
)
K = {name: i for i, (name, _) in enumerate(MODULES)}

# Kich thuoc mo-dun co dinh (m) - make_props.py dung cung so lieu
AC_SIZE = (0.80, 0.29, 0.60)      # dan nong may lanh: rong, sau, cao
AWNING_DROP = 0.35                # mai che vai doc xuong 0,35 m tren 1 m nho ra
AWNING_VALANCE = 0.25             # diem rem phia truoc
PIPE_LEN = 3.0                    # moi doan ong thoat nuoc mua (co mot dai kep)
PIPE_OFF = 0.10                   # truc ong cach tuong


class Seg:
    """Mot canh tuong: p0 -> p1, mat ngoai o ben phai, u0 = u (m) cua p0 tren vong tuong."""
    __slots__ = ("p0", "p1", "L", "u0", "t", "n", "hs")

    def __init__(self, p0, p1, L, u0):
        self.p0, self.p1, self.L, self.u0 = p0, p1, L, u0
        self.t = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        self.n = (self.t[1], -self.t[0])
        self.hs = None

    def at(self, s, out=0.0):
        return (self.p0[0] + self.t[0] * s + self.n[0] * out, self.p0[1] + self.t[1] * s + self.n[1] * out)

    def probe(self, a, c, d0=0.08, d1=0.6):
        return Polygon([self.at(a, d0), self.at(c, d0), self.at(c, d1), self.at(a, d1)])


class FacadeBuilder:
    CHUNK = 1.5   # m: do phan giai khi do nha ben canh che tuong

    def __init__(self, ue_xy, ue_yaw, hash01, neighbor_height, near_road, in_road, skip_shop=None):
        self.ue_xy, self.ue_yaw, self.hash01 = ue_xy, ue_yaw, hash01
        # (x, y) -> diem truoc mat tuong nam tren pho co mat tien cua hang dung rieng (Center Gai): tang tret
        # cua canh tuong do khong dat mo-dun nao (tru op, kinh, bien hieu da nam trong o ban do)
        self.skip_shop = skip_shop
        self.skipped = 0
        self.neighbor_height = neighbor_height   # (polygon, building) -> do cao nha khac de len (-1: khong co)
        self.near_road = near_road               # (x, y) -> diem gan long duong / pho di bo
        self.in_road = in_road                   # (x, y) -> diem nam tren long duong xe chay
        self.rows = []
        self.count = [0] * len(MODULES)
        self.buildings = 0

    # ------------------------------------------------------------------ tien ich
    def emit(self, kind, p, z, t, sx=1.0, sy=1.0, sz=1.0):
        if self.skip_shop is not None and z < 4.3:
            # t = huong doc tuong (mat ngoai o ben phai: n = (t.y, -t.x)), mo-dun cach tuong vai cm
            if self.skip_shop(p[0] + t[1] * 0.8, p[1] - t[0] * 0.8):
                if kind.startswith("Facade_Bar") and sz > 1.5 and z + sz > 5.0:
                    # song dung cao (tuong kinh): bat dau tren mat tien cua hang
                    sz -= 4.3 - z
                    z = 4.3
                else:
                    self.skipped += 1
                    return
        X, Y = self.ue_xy(p[0], p[1])
        k = K[kind]
        self.rows.append([X, Y, round(z * 100.0, 1), self.ue_yaw(t[0], t[1]),
                          round(sx, 3), round(sy, 3), round(sz, 3), k])
        self.count[k] += 1

    def heights(self, b, seg):
        """Do cao nha ben canh che tung doan CHUNK m cua canh (-1: tuong lo thien)."""
        if seg.hs is None:
            n = max(1, int(math.ceil(seg.L / self.CHUNK)))
            if self.neighbor_height(seg.probe(0.0, seg.L), b) < 0.0:
                seg.hs = [-1.0] * n
            else:
                seg.hs = [self.neighbor_height(seg.probe(i * seg.L / n, (i + 1) * seg.L / n), b) for i in range(n)]
        return seg.hs

    def blocked(self, b, seg, a, c):
        """Do cao che lon nhat tren doan s in [a, c] cua canh."""
        hs = self.heights(b, seg)
        n = len(hs)
        i0 = max(0, min(n - 1, int(a / seg.L * n)))
        i1 = max(0, min(n - 1, int(c / seg.L * n)))
        return max(hs[i0:i1 + 1])

    @staticmethod
    def floors(b, z0, z1):
        """Cac tang co cua so (giong winGate cua shader): (tang, day tang, cao tang, day cua so, dinh cua so)."""
        st = b.style
        fh = FLOOR[st]
        hw = 0.5 * WFRAC[st]
        g0 = SHOP_G0 if b.shop else fh
        out = []
        lv = 0
        while True:
            fb = 0.0 if lv == 0 else g0 + (lv - 1) * fh
            if fb > z1:
                break
            cf = g0 if lv == 0 else fh
            zb, zt = fb + ZLO[st] * cf, fb + ZHI[st] * cf
            if hw > 0.005 and zt <= z1 - 0.3 and zb >= z0 + 0.3 and not (b.shop and lv == 0):
                out.append((lv, fb, cf, zb, zt))
            lv += 1
        return out

    @staticmethod
    def segments(poly):
        """Cac canh theo dung thu tu va u cua add_wall trong build_tiles.draw_building."""
        out = []
        for ri, ring in enumerate([poly.exterior] + list(poly.interiors)):
            c = list(ring.coords)
            u = 0.0
            for p0, p1 in zip(c[:-1], c[1:]):
                L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                if L >= 1e-3:
                    if L > 0.5:
                        out.append((ri, Seg(p0, p1, L, u)))
                    u += L
        return out

    # ------------------------------------------------------------------ mot toa nha
    def building(self, b, poly, z0, z1, top, skip_edges=()):
        """poly: da orient + simplify giong draw_building; z0/z1: chan/mai; top: dinh tuong chan mai."""
        st = b.style
        if st == 5 or z1 - z0 < 2.5:
            return
        self.buildings += 1
        fl = self.floors(b, z0, z1)
        segs = self.segments(poly)
        h = lambda *k: self.hash01(*k, b.id)   # noqa: E731
        if st in (3, 6, 7):
            self.punched_windows(b, st, segs, fl, h)
        elif st == 4:
            self.curtain_wall(b, segs, fl, h)
        else:
            self.residential(b, st, segs, fl, h, z0, top, skip_edges)
        if b.shop and z0 < 0.5:
            self.storefront(b, st, segs, h)

    def punched_windows(self, b, st, segs, fl, h):
        sp = SPACING[st]
        hw = 0.5 * WFRAC[st]
        band = WIN_TRIM[st][0]
        if st == 7:
            kind = "Facade_Win7"
        else:
            kind = f"Facade_Win{st}_" + ("Dark" if h("wcol") < 0.5 else "Silver")
        ledges = st == 3 and h("ledge") < 0.35 and fl
        for _, s in segs:
            k0 = int(math.floor(s.u0 / sp))
            k1 = int(math.ceil((s.u0 + s.L) / sp))
            for ci in range(k0, k1 + 1):
                uc = (ci + 0.5) * sp
                a, c = uc - hw * sp - band - s.u0, uc + hw * sp + band - s.u0
                if a < 0.05 or c > s.L - 0.05:
                    continue
                nh = self.blocked(b, s, a, c)
                p = s.at(uc - s.u0)
                for lv, fb, cf, zb, zt in fl:
                    if zb - band < nh + 0.2:
                        continue
                    self.emit(kind, p, 0.5 * (zb + zt), s.t)
            # o van phong: mai hat nang (hisashi) nhom chay het canh tren dau moi hang cua so
            if ledges and s.L > 3.0:
                nh = max(self.heights(b, s))
                mid = s.at(0.5 * s.L)
                for lv, fb, cf, zb, zt in fl:
                    if zt + band > nh + 0.3:
                        self.emit("Facade_Bar_Silver", mid, zt + band + 0.02, s.t, s.L - 0.3, 0.55, 0.05)

    def curtain_wall(self, b, segs, fl, h):
        """Tuong kinh: nep dung nhom o moi mach kinh, dai ngang o tam spandrel, lam dung (fin) cho thap cao."""
        if not fl:
            return
        sp = SPACING[4]
        pal = "Facade_Bar_Dark" if h("cwpal") < 0.5 else "Facade_Bar_Silver"
        fins = b.height >= 150.0 or h("fins") < 0.35
        fin_kind = "Facade_Bar_White" if (b.height >= 150.0 or h("finc") < 0.5) else pal
        fin_every = 2 if b.height >= 150.0 else 3
        z_lo = fl[0][3] - 0.15
        z_hi = fl[-1][4] + 0.15
        spand = FLOOR[4] * (1.0 - ZHI[4] + ZLO[4])     # dai dac giua hai hang kinh
        for _, s in segs:
            k0 = int(math.ceil(s.u0 / sp))
            k1 = int(math.floor((s.u0 + s.L) / sp))
            for k in range(k0, k1 + 1):
                sl = k * sp - s.u0
                if sl < 0.25 or sl > s.L - 0.25:
                    continue
                nh = self.blocked(b, s, sl - 0.1, sl + 0.1)
                za = max(z_lo, nh + 0.1)
                if z_hi - za < 1.0:
                    continue
                p = s.at(sl)
                if fins and k % fin_every == 0:
                    self.emit(fin_kind, p, za, s.t, 0.06, 0.42, z_hi - za)
                else:
                    self.emit(pal, p, za, s.t, 0.07, 0.09, z_hi - za)
            if s.L < 1.0:
                continue
            nh = max(self.heights(b, s))
            mid = s.at(0.5 * s.L)
            bands = [fl[0][3] - spand] + [zt for (_, _, _, _, zt) in fl]
            for zb in bands:
                if zb > nh + 0.1:
                    self.emit(pal, mid, zb, s.t, s.L - 0.08, 0.06, spand)

    def residential(self, b, st, segs, fl, h, z0, top, skip_edges):
        sp = SPACING[st]
        hw = 0.5 * WFRAC[st]
        pier = sp * (1.0 - WFRAC[st])
        p_ac = (0.20, 0.30, 0.22)[st]
        p_vent = 0.18
        n_ac = 0
        max_ac = 6 + 2 * len(fl)
        upper = [f for f in fl if f[0] >= 1]
        for ri, s in segs:
            if (round(s.p0[0], 2), round(s.p0[1], 2)) in skip_edges:
                continue
            # cuc nong may lanh treo tuong tren tru giua hai cua so, de tren gia do ma kem
            if pier >= AC_SIZE[0] + 0.15:
                k0 = int(math.ceil(s.u0 / sp))
                k1 = int(math.floor((s.u0 + s.L) / sp))
                for k in range(k0, k1 + 1):
                    sl = k * sp - s.u0
                    if sl < 0.55 or sl > s.L - 0.55:
                        continue
                    nh = self.blocked(b, s, sl - 0.45, sl + 0.45)
                    p = s.at(sl)
                    for lv, fb, cf, zb, zt in upper:
                        za = fb + 0.10
                        if n_ac >= max_ac or za < nh + 0.3 or za + AC_SIZE[2] > top - 0.5:
                            continue
                        if h("ac", k, lv, ri) < p_ac:
                            self.emit("Facade_AC", p, za, s.t)
                            n_ac += 1
            # chup thong gio nho canh mep tren cua so
            k0 = int(math.floor(s.u0 / sp))
            k1 = int(math.ceil((s.u0 + s.L) / sp))
            for ci in range(k0, k1 + 1):
                sl = (ci + 0.5) * sp + hw * sp + 0.22 - s.u0
                if sl < 0.3 or sl > s.L - 0.3 or pier < 0.5:
                    continue
                nh = self.blocked(b, s, sl - 0.1, sl + 0.1)
                p = s.at(sl)
                for lv, fb, cf, zb, zt in upper:
                    if zt - 0.2 > nh + 0.3 and h("vent", ci, lv, ri) < p_vent:
                        self.emit("Facade_Vent", p, zt - 0.2, s.t)
        # ong thoat nuoc mua o cuoi hai canh lo thien dai nhat cua vong ngoai
        if top - z0 < 5.0:
            return
        cands = [s for ri, s in segs if ri == 0 and s.L >= 4.0 and max(self.heights(b, s)) < z0 + 0.5]
        cands.sort(key=lambda s: -s.L)
        for s in cands[:2]:
            p = s.at(s.L - 0.14)
            zz = z0
            while zz < top - 0.25:
                seg_h = min(PIPE_LEN, top - 0.1 - zz)
                self.emit("Facade_Pipe", p, zz, s.t, 1.0, 1.0, seg_h / PIPE_LEN)
                zz += PIPE_LEN

    def storefront(self, b, st, segs, h):
        """Tang tret cua hang: nep kinh dung, dam dau cua, mai che vai (cua hang nho) hoac mai dua (toa lon)."""
        pal = "Facade_Bar_Dark" if h("sfcol") < 0.6 else "Facade_Bar_Silver"
        z_glass = SHOP_GLASS[0] * SHOP_G0
        glass_h = (SHOP_GLASS[1] - SHOP_GLASS[0]) * SHOP_G0
        z_head = SHOP_GLASS[1] * SHOP_G0
        z_fascia = SHOP_FASCIA * SHOP_G0
        for ri, s in segs:
            if s.L < 2.0:
                continue
            mid = s.at(0.5 * s.L)
            if not self.near_road(*s.at(0.5 * s.L, 1.0)):
                continue
            if max(self.heights(b, s)) > 0.5:
                continue
            k0 = int(math.ceil(s.u0 / SHOP_MULL))
            k1 = int(math.floor((s.u0 + s.L) / SHOP_MULL))
            for k in range(k0, k1 + 1):
                sl = k * SHOP_MULL + 0.036 - s.u0
                if 0.15 < sl < s.L - 0.15:
                    self.emit(pal, s.at(sl), z_glass, s.t, 0.07, 0.06, glass_h)
            self.emit(pal, mid, z_head, s.t, s.L - 0.1, 0.07, 0.1)
            if st in (4, 6):
                # toa lon: mai dua kim loai lien tuc tren loi vao cac cua hang
                depth = 1.6 if not self.in_road(*s.at(0.5 * s.L, 1.7)) else (0.8 if not self.in_road(*s.at(0.5 * s.L, 0.9)) else 0.0)
                if depth > 0.0:
                    self.emit("Facade_Bar_Dark", mid, z_fascia - 0.25, s.t, s.L - 0.2, depth, 0.18)
                continue
            # cua hang nho: mai che vai theo tung o 7 m (cung o voi cua cuon cua shader)
            for ci in range(int(math.floor(s.u0 / 7.0)), int(math.ceil((s.u0 + s.L) / 7.0))):
                a = max(0.3, ci * 7.0 + 0.25 - s.u0)
                c = min(s.L - 0.3, (ci + 1) * 7.0 - 0.25 - s.u0)
                if c - a < 1.8 or h("awn", ci, ri) > 0.5:
                    continue
                cm = 0.5 * (a + c)
                proj = 1.0
                if self.in_road(*s.at(cm, 1.05)):
                    proj = 0.6
                    if self.in_road(*s.at(cm, 0.65)):
                        continue
                self.emit("Facade_Awning", s.at(cm), z_fascia - 0.06, s.t, c - a, proj, 1.0)

    # ------------------------------------------------------------------ loi vao
    def entrances(self, door_spots, sidewalk_h):
        """Mai dua phang tren loi vao chinh cua toa van phong / nha ga (khong phai cua hang)."""
        n = 0
        for x, y, nx, ny, b in door_spots:
            if b.style not in (3, 4, 6, 7) or b.shop or b.floors < 5:
                continue
            t = (-ny, nx)
            if self.in_road(x + nx * 2.1, y + ny * 2.1):
                continue
            z = 0.0 if self.in_road(x, y) else sidewalk_h
            self.emit("Facade_Bar_Dark", (x, y), z + 3.0, t, 4.0, 2.0, 0.22)
            n += 1
        return n

    def write(self, json_path):
        """Ghi phan dau JSON (danh sach mo-dun) va file nhi phan cac hang (8 float32 little-endian moi hang)."""
        import json
        import os
        import struct
        bin_name = os.path.splitext(os.path.basename(json_path))[0] + ".bin"
        with open(os.path.join(os.path.dirname(json_path), bin_name), "wb") as f:
            pack = struct.Struct("<8f").pack
            for r in self.rows:
                f.write(pack(*r))
        head = {"version": 1, "units": "cm; X = east, Y = south, Z = up; yaw 0 = east, 90 = south",
                "row": ["X", "Y", "Z", "yaw", "sx", "sy", "sz", "kind"], "rows_file": bin_name,
                "count": len(self.rows), "modules": [[name, cull] for name, cull in MODULES]}
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(head, f, indent=1)
        return bin_name

    def summary(self):
        return ", ".join(f"{name[7:]} {c}" for (name, _), c in zip(MODULES, self.count) if c)
