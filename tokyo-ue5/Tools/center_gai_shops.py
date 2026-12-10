"""Mat tien cua hang tang tret pho Center Gai (goi tu center_gai.py).

Moi canh tuong nhin ra pho (CenterGai.frontages) duoc chia thanh cac o cua hang rong 3,2 - 7 m giua cac tru op
(pilaster). Moi o: tam chan, mat kinh (hoac mat tien mo cho hang tran ra ngoai), cua kinh co khung nhom, hop cua
cuon, dai bien phu, bang bien ten cua hang (ten hu cau theo loai cua hang), go tren; mot so o co mai bat soc, bien
vay nho (袖看板), decal dan kinh, va do vat via he (bang A, co nobori, xe hang).

Mat kinh dung slot CGShop (atlas T_CGShop): shader ve noi that bang interior mapping (phong sau 6 m, anh tuong sau
theo loai cua hang, lop ke phia truoc), phan xa kinh, cua cuon. Quy uoc dinh cua mat kinh (phai khop
M_TokyoCGShop trong tokyo_import.py va vat lieu CGShop cua trinh xem):
  UV0 = (met doc o cua hang tinh tu mep trai o, do cao so voi mat pho (m))
  UV1 = (100 + loai cua hang, be rong o (m))
  UV2 = (ti le cua cuon keo xuong tinh tu dinh kinh, 1 = mat tien mo khong kinh)
  mau dinh R = so ngau nhien cua o
Cac mat phang khac trong slot CGShop la bien / vai / decal lay mau atlas tai UV0:
  UV1 = (che do: >= 0 sang ca ngay, -1 chi sang ve dem, -2 khong sang, -3 decal dan kinh: diem den = kinh, do nham)

Cua vao duoc: moi o con mo cua cho mot hang "doors" kieu 1 (C++ khong ve khung / bien chung, chi dat hop
va cham an de tuong tac), loai noi that lay theo loai cua hang (atlas cg_shop.kind_place).
"""
import math

import shapely
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

import street_props as sp

Z_KICK = 0.25         # dinh tam chan
Z_HEAD = 2.70         # dinh kinh = day hop cua cuon (shader: SHUT_TOP)
Z_BOX = 2.98          # dinh hop cua cuon
Z_SUB = (3.02, 3.24)  # dai bien phu
Z_FAS = (3.30, 4.02)  # bang bien ten
Z_TOP = 4.16          # go tren (tang tret cua hang cua shader mat tien cao 4,2 m)
PIL_W = 0.36          # be rong tru op
PIL_D = 0.16          # tru nho ra khoi tuong
GLASS_D = 0.10        # mat kinh cach tuong
BAY_MIN, BAY_MAX, BAY_TYP = 3.2, 7.0, 5.2
UNLIT, STICKER = -2.0, -3.0

# Ti trong loai cua hang doc pho (anh that: quan ao, my pham, thuoc, an uong, giai tri day dac)
KIND_WEIGHT = {"drug": 2.0, "apparel": 3.0, "shoes": 1.5, "cafe": 1.5, "ramen": 1.5, "gyudon": 1.0, "game": 1.0,
               "karaoke": 1.0, "konbini": 0.7, "izakaya": 1.0, "sweets": 1.2, "books": 0.0, "sushi": 1.0,
               "phone": 1.0, "zakka": 1.2, "cosme": 1.5}
# xac suat mat tien mo (khong kinh, hang hoa tran ra cua)
OPEN_FRONT = {"drug": 0.9, "apparel": 0.5, "shoes": 0.8, "game": 0.7, "zakka": 0.8, "sweets": 0.6, "cosme": 0.5,
              "phone": 0.3}
AWNING_KINDS = {"cafe": 0.6, "sweets": 0.5, "zakka": 0.4, "cosme": 0.3, "izakaya": 0.35, "apparel": 0.15}
NOBORI_OF = {"ramen": [1, 0], "sweets": [3], "izakaya": [4, 7], "karaoke": [5], "drug": [6, 2], "apparel": [2],
             "gyudon": [0], "sushi": [0], "game": [0], "cosme": [2]}
WAGON_KINDS = ("drug", "zakka", "cosme", "shoes")
BOOKSTORE_ID = 136690966  # way OSM toa goc ben trai cong vao (anh that: hieu sach nhieu tang o goc)
BOOKSTORE_R = 13.0        # chi cac o trong ban kinh nay quanh cong la hieu sach (toa OSM dai ~38 m doc pho)


def _seed_col(r):
    return (int(r * 255.0) & 255, 255, 255, 255)


def cg_gate_s(cg):
    """Quang duong s cua cong vom (center_gai.GATE_S), doc qua module de tranh import vong."""
    import center_gai
    return center_gai.GATE_S


class Bay:
    __slots__ = ("b", "e", "a", "c", "W", "kind", "ki", "open", "shut", "door", "dw", "seed", "key", "awning",
                 "fascia", "s", "near_gate")


class ShopFronts:
    def __init__(self, cg):
        self.cg = cg
        self.h01 = cg.h01
        self.art = cg.shop_atlas or {}
        self.kinds = self.art.get("kinds", [])
        self.bays = []
        self.piers = []        # (frontage, u) cac tru op
        self.fronts = []
        self.zb = {}           # id(canh) -> do cao chan mat tien (0 tren mat pho, 0,15 tren via he loi vao)
        self.strips = []       # dai 0 - 1,2 m truoc cac mat tien (bo cua chung / mo-dun mat tien trung cho)

    # ------------------------------------------------------------------ chia o, chon loai cua hang
    def plan(self, keep_out):
        if not self.kinds:
            print("Center Gai: atlas cg_shop chua co (chay make_textures.py --only cgshop) - bo qua mat tien cua hang")
            return
        cg, h = self.cg, self.h01
        names = list(KIND_WEIGHT)
        weights = [KIND_WEIGHT[k] for k in names]
        tot = sum(weights)
        last = None
        n_konbini = 0
        for (b, e, s, zb) in sorted(cg.shop_faces, key=lambda f: f[2]):
            p0, p1, L, et, en = e
            usable = L - 0.3
            if usable < 2.2:
                continue
            n = max(1, int(round(usable / BAY_TYP)))
            while usable / n > BAY_MAX:
                n += 1
            while n > 1 and usable / n < BAY_MIN:
                n -= 1
            step = usable / n
            self.fronts.append((b, e, s))
            self.zb[id(e)] = zb
            self.strips.append(Polygon([p0, p1, (p1[0] + en[0] * 1.2, p1[1] + en[1] * 1.2),
                                        (p0[0] + en[0] * 1.2, p0[1] + en[1] * 1.2)]))
            for k in range(n + 1):
                self.piers.append((b, e, 0.15 + k * step))
            for k in range(n):
                bay = Bay()
                bay.b, bay.e = b, e
                bay.a = 0.15 + k * step + PIL_W / 2.0
                bay.c = 0.15 + (k + 1) * step - PIL_W / 2.0
                bay.W = bay.c - bay.a
                bay.key = (b.id, round(p0[0], 1), round(p0[1], 1), k)
                bay.seed = h("cgbay", *bay.key)
                bay.s = s
                um = (bay.a + bay.c) / 2.0
                gq = cg.frame_at(cg_gate_s(cg))[0]
                mx0, my0 = p0[0] + et[0] * um, p0[1] + et[1] * um
                if b.id == BOOKSTORE_ID and math.hypot(mx0 - gq[0], my0 - gq[1]) < BOOKSTORE_R:
                    kind = "books"
                else:
                    r = h("cgkind", *bay.key) * tot
                    kind = names[-1]
                    for nm, w in zip(names, weights):
                        if r < w:
                            kind = nm
                            break
                        r -= w
                    if kind == last or (kind == "konbini" and n_konbini >= 2):
                        kind = names[(names.index(kind) + 1 + int(h("cgk2", *bay.key) * 5)) % len(names)]
                        if kind == "books":
                            kind = "apparel"
                n_konbini += kind == "konbini"
                last = kind
                bay.kind = kind
                bay.ki = self.kinds.index(kind)
                bay.open = h("cgopen", *bay.key) < OPEN_FRONT.get(kind, 0.0) and b.height <= 40.0 and zb == 0.0
                r = h("cgshut", *bay.key)
                bay.shut = 1.0 if r < 0.06 else (0.12 + 0.25 * h("cgsh2", *bay.key) if r < 0.16 else 0.0)
                if bay.shut >= 1.0:
                    bay.open = False
                bay.dw = 1.7 if bay.W >= 4.6 else 1.0
                pick = 0.5 if bay.W < 3.8 else [0.3, 0.5, 0.7][int(h("cgdoor", *bay.key) * 3)]
                bay.door = min(max(bay.W * pick, bay.dw / 2.0 + 0.55), bay.W - bay.dw / 2.0 - 0.55)
                mx, my = p0[0] + et[0] * um, p0[1] + et[1] * um
                bay.near_gate = any(math.hypot(mx - gx, my - gy) < bay.W / 2.0 + 1.6 for gx, gy in cg.gate_posts)
                aw = AWNING_KINDS.get(kind, 0.0)
                bay.awning = (h("cgawn", *bay.key) < aw and not bay.near_gate and b.height <= 40.0 and zb == 0.0
                              and self._clear_strip(bay, 1.0, keep_out))
                fl = [f for f in self.art.get("fascia", []) if f["kind"] == kind]
                bay.fascia = fl[int(h("cgfv", *bay.key) * len(fl)) % len(fl)] if fl else None
                self.bays.append(bay)
        self.strip_union = unary_union(self.strips) if self.strips else Polygon()
        shapely.prepare(self.strip_union)
        print(f"Center Gai: {len(self.bays)} o cua hang tren {len(self.fronts)} mat tien, "
              f"{sum(1 for x in self.bays if x.open)} mat tien mo, {sum(1 for x in self.bays if x.shut >= 1.0)} dong cua cuon")

    def _P(self, e, u, d, z=0.0):
        p0, _, _, et, en = e
        return (p0[0] + et[0] * u + en[0] * d, p0[1] + et[1] * u + en[1] * d, z + self.zb.get(id(e), 0.0))

    def covers(self, x, y):
        """Diem nam trong dai 1,2 m truoc mot mat tien cua hang da dung."""
        return bool(self.strips) and self.strip_union.contains(Point(x, y))

    def _clear_strip(self, bay, depth, keep_out, r=0.45):
        """Dai tu mep o ra 'depth' m truoc mat tien khong cham cot den / cot cong."""
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            x, y, _ = self._P(bay.e, bay.a + (bay.c - bay.a) * t, depth)
            for (kx, ky) in keep_out:
                if math.hypot(x - kx, y - ky) < r + 0.35:
                    return False
        return True

    def door_rows(self, ue_xy, ue_yaw):
        """Hang "doors" kieu 1 cho cac o con mo cua: [X, Y, Z, yaw, place, floors, seed, sub, 1]."""
        kp = self.art.get("kind_place", {})
        rows, spots = [], []
        for bay in self.bays:
            if bay.shut >= 1.0:
                continue
            x, y, _ = self._P(bay.e, bay.a + bay.door, GLASS_D + 0.03)
            en = bay.e[4]
            place, sub = kp.get(bay.kind, (5, 0))
            floors = max(1, bay.b.floors) if bay.kind == "books" else 1
            rows.append([*ue_xy(x, y), round(self.zb.get(id(bay.e), 0.0) * 100.0, 1), ue_yaw(en[0], en[1]), int(place), int(floors),
                         int(bay.seed * 2147483646), int(sub), 1])
            spots.append((x, y, en[0], en[1], bay.b, bay.kind))
        return rows, spots

    # ------------------------------------------------------------------ hinh hoc
    def _glass(self, mesh, bay, u0, u1, z0, z1):
        """Mat kinh / mat tien mo cua o (slot CGShop, interior mapping)."""
        e = bay.e
        n = (e[4][0], e[4][1], 0.0)
        pts = [self._P(e, bay.a + u0, GLASS_D, z0), self._P(e, bay.a + u1, GLASS_D, z0),
               self._P(e, bay.a + u1, GLASS_D, z1), self._P(e, bay.a + u0, GLASS_D, z1)]
        uvs = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
        uv1 = (100.0 + bay.ki, round(bay.W, 3))
        uv2 = (round(bay.shut, 3), 1.0 if bay.open else 0.0)
        col = _seed_col(bay.seed)
        gn = sp.G(*n)
        ids = [mesh.vert(sp.G(*p), gn, uv, col, uv1, uv2) for p, uv in zip(pts, uvs)]
        # thu tu dinh: mat truoc quay ra pho (n)
        a, b2, c = pts[0], pts[1], pts[2]
        cr = sp._cross(sp._sub(b2, a), sp._sub(c, a))
        if sp._dot(cr, n) >= 0.0:
            mesh.idx.extend((ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]))
        else:
            mesh.idx.extend((ids[0], ids[2], ids[1], ids[0], ids[3], ids[2]))

    def _box(self, mesh, e, u0, u1, d0, d1, z0, z1, uv1, faces="all"):
        """Hop theo truc mat tien: u0..u1 doc tuong, d0..d1 tinh tu tuong ra pho."""
        cx, cy, zb = self._P(e, (u0 + u1) / 2.0, (d0 + d1) / 2.0)
        sp.obox(mesh, cx, cy, z0 + zb, z1 + zb, e[3], abs(u1 - u0) / 2.0, abs(d1 - d0) / 2.0, uv1=uv1, faces=faces)

    def _face(self, mesh, e, u0, u1, d, z0, z1, rect, uv1, flip=False):
        """Mat phang song song tuong o do sau d, UV theo o atlas rect (u, v, du, dv)."""
        n = (e[4][0], e[4][1], 0.0)
        if flip:
            n = (-n[0], -n[1], 0.0)
        right = (e[3][0], e[3][1], 0.0) if not flip else (-e[3][0], -e[3][1], 0.0)
        cx, cy, zb = self._P(e, (u0 + u1) / 2.0, d)
        sp.face(mesh, (cx, cy, (z0 + z1) / 2.0 + zb), right, (0.0, 0.0, 1.0), abs(u1 - u0), z1 - z0, rect, n, uv1)

    def build(self, ctx, keep_out):
        if not self.bays:
            return {}
        cg, h = self.cg, self.h01
        art = self.art
        st = {"cg_shop_bays": len(self.bays), "cg_shop_doors": 0, "cg_awnings": 0, "cg_sode": 0, "cg_aboards": 0,
              "cg_nobori": 0, "cg_wagons": 0, "cg_decals": 0}
        props = []   # (x, y, r) do vat via he da dat

        def clear(x, y, r):
            if not cg.area.contains(Point(x, y).buffer(r)):
                return False
            if any(math.hypot(x - kx, y - ky) < r + 0.55 for kx, ky in keep_out):
                return False
            return all(math.hypot(x - px, y - py) > r + pr + 0.15 for px, py, pr in props)

        # ---- tru op va go tren theo tung mat tien (vat lieu thong nhat theo toa nha)
        for (b, e, s) in self.fronts:
            p0, p1, L, et, en = e
            m = ctx.meshes_at(((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0))
            r = h("cgpier", b.id)
            if r < 0.4:
                slot, uv1 = "Concrete", (float(sp.CONC_LIGHT if r < 0.2 else sp.CONC_MID), 0.0)
            else:
                slot, uv1 = "Metal", ((sp.METAL_GALV, 0.0) if r < 0.7 else ((sp.METAL_DARK, 0.0) if r < 0.88 else (sp.METAL_WHITE, 0.0)))
            ztop = min(Z_TOP, b.height - 0.02)
            for (pb, pe, u) in self.piers:
                if pe is not e:
                    continue
                u0, u1 = max(0.0, u - PIL_W / 2.0), min(L, u + PIL_W / 2.0)
                self._box(m[slot], e, u0, u1, 0.0, PIL_D, 0.0, ztop, uv1)
                # chan tru toi mau (bui, nuoc mua ban len)
                self._box(m["Metal"], e, u0 - 0.01, u1 + 0.01, 0.0, PIL_D + 0.015, 0.0, 0.22, (sp.METAL_DARK, 0.0), faces="top")
            # go tren lien tuc ca mat tien (nha thap hon tang tret cua hang: khong co bang bien / go tren)
            if b.height >= Z_TOP + 0.1:
                self._box(m[slot], e, 0.05, L - 0.05, 0.0, 0.11, Z_FAS[1], Z_TOP, uv1)

        for bay in self.bays:
            b, e = bay.b, bay.e
            p0, p1, L, et, en = e
            mid = self._P(e, (bay.a + bay.c) / 2.0, 0.5)
            m = ctx.meshes_at(mid[:2])
            shop, metal = m["CGShop"], m["Metal"]
            W = bay.W
            closed = bay.shut >= 1.0
            frame = (sp.METAL_GALV, 0.0) if h("cgfrm", *bay.key) < 0.6 else (sp.METAL_DARK, 0.0)
            d0, d1 = bay.door - bay.dw / 2.0, bay.door + bay.dw / 2.0
            # ---- mat kinh / mat tien mo
            if closed or bay.open:
                self._glass(shop, bay, 0.0, W, 0.0, Z_HEAD)
            else:
                self._glass(shop, bay, 0.0, d0, Z_KICK, Z_HEAD)
                self._glass(shop, bay, d1, W, Z_KICK, Z_HEAD)
                self._glass(shop, bay, d0, d1, 0.02, Z_HEAD)
                # tam chan (hai ben cua)
                kick = (sp.METAL_DARK, 0.0) if h("cgkick", *bay.key) < 0.5 else (sp.METAL_GALV, 0.0)
                for (u0, u1) in ((0.0, d0), (d1, W)):
                    if u1 - u0 > 0.05:
                        self._box(metal, e, bay.a + u0, bay.a + u1, 0.0, GLASS_D + 0.035, 0.0, Z_KICK, kick)
                # khung nhom: song dung, nep tren, nep duoi
                for (u0, u1) in ((0.0, d0), (d1, W)):
                    seg = u1 - u0
                    if seg < 0.3:
                        continue
                    k = max(0, int(math.ceil(seg / 1.8)) - 1)
                    for j in range(1, k + 1):
                        uu = bay.a + u0 + seg * j / (k + 1)
                        self._box(metal, e, uu - 0.025, uu + 0.025, GLASS_D - 0.03, GLASS_D + 0.05, Z_KICK, Z_HEAD, frame)
                    self._box(metal, e, bay.a + u0, bay.a + u1, GLASS_D - 0.03, GLASS_D + 0.05, Z_KICK, Z_KICK + 0.05, frame)
                self._box(metal, e, bay.a, bay.c, GLASS_D - 0.03, GLASS_D + 0.05, Z_HEAD - 0.07, Z_HEAD, frame)
                for uu in (bay.a, bay.c):
                    self._box(metal, e, uu - 0.03, uu + 0.03, GLASS_D - 0.03, GLASS_D + 0.05, 0.0, Z_HEAD, frame)
                # cua: hai thanh dung, nep ngang tren cua, khung canh cua, tay nam, nguong cua
                for uu in (d0, d1):
                    self._box(metal, e, bay.a + uu - 0.035, bay.a + uu + 0.035, GLASS_D - 0.04, GLASS_D + 0.06, 0.0, Z_HEAD, frame)
                self._box(metal, e, bay.a + d0, bay.a + d1, GLASS_D - 0.04, GLASS_D + 0.06, 2.18, 2.26, frame)
                self._box(metal, e, bay.a + d0, bay.a + d1, GLASS_D - 0.02, GLASS_D + 0.04, 0.0, 0.11, frame)
                leaves = [(d0, d1)] if bay.dw < 1.5 else [(d0, bay.door), (bay.door, d1)]
                for (l0, l1) in leaves:
                    for uu in (l0 + 0.03, l1 - 0.03):
                        self._box(metal, e, bay.a + uu - 0.025, bay.a + uu + 0.025, GLASS_D - 0.02, GLASS_D + 0.04,
                                  0.11, 2.18, frame)
                hx = [bay.door - 0.13, bay.door + 0.13] if bay.dw >= 1.5 else [d1 - 0.14]
                for uu in hx:
                    self._box(metal, e, bay.a + uu - 0.014, bay.a + uu + 0.014, GLASS_D + 0.07, GLASS_D + 0.098,
                              0.82, 1.48, (sp.METAL_GALV, 0.0))
                    for zz in (0.86, 1.44):
                        self._box(metal, e, bay.a + uu - 0.01, bay.a + uu + 0.01, GLASS_D + 0.04, GLASS_D + 0.07,
                                  zz - 0.01, zz + 0.01, (sp.METAL_GALV, 0.0))
                cx, cy, _ = self._P(e, bay.a + bay.door, GLASS_D + 0.2)
                P4 = [self._P(e, bay.a + d0, 0.0, 0.004), self._P(e, bay.a + d1, 0.0, 0.004),
                      self._P(e, bay.a + d1, GLASS_D + 0.35, 0.004), self._P(e, bay.a + d0, GLASS_D + 0.35, 0.004)]
                sp.quad(metal, P4, [(0.0, 0.0), (bay.dw, 0.0), (bay.dw, 0.45), (0.0, 0.45)], (0.0, 0.0, 1.0),
                        (sp.METAL_GALV, 1.0))
                # decal dan kinh (khong dan tren cua, tru bien "営業中 OPEN" / "Welcome")
                decals = art.get("decals", [])
                if decals:
                    nd = 1 + int(h("cgnd", *bay.key) * 3)
                    for j in range(nd):
                        segs = [(u0, u1) for (u0, u1) in ((0.0, d0), (d1, W)) if u1 - u0 > 0.8]
                        if not segs:
                            break
                        u0, u1 = segs[j % len(segs)]
                        sz = 0.34 + 0.12 * h("cgdsz", *bay.key, j)
                        uc = u0 + 0.15 + sz / 2.0 + (u1 - u0 - 0.3 - sz) * h("cgdu", *bay.key, j)
                        zc = 1.15 + 0.45 * h("cgdz", *bay.key, j)
                        di = int(h("cgdi", *bay.key, j) * len(decals)) % len(decals)
                        self._face(shop, e, bay.a + uc - sz / 2.0, bay.a + uc + sz / 2.0, GLASS_D + 0.006,
                                   zc - sz / 2.0, zc + sz / 2.0, decals[di], (STICKER, 0.3))
                        st["cg_decals"] += 1
                    if len(decals) > 5 and h("cgdd", *bay.key) < 0.5:
                        lc = bay.door - bay.dw / 4.0 if bay.dw >= 1.5 else bay.door
                        di = 1 if h("cgdd2", *bay.key) < 0.6 else 5
                        self._face(shop, e, bay.a + lc - 0.16, bay.a + lc + 0.16, GLASS_D + 0.045, 1.34, 1.66,
                                   decals[di], (STICKER, 0.3))
                        st["cg_decals"] += 1
            # ---- ray va hop cua cuon
            for uu in (bay.a + 0.03, bay.c - 0.03):
                self._box(metal, e, uu - 0.03, uu + 0.03, GLASS_D + 0.02, GLASS_D + 0.09, 0.0, Z_HEAD, (sp.METAL_LIGHT, 0.0))
            self._box(metal, e, bay.a, bay.c, 0.0, GLASS_D + 0.17, Z_HEAD, Z_BOX, (sp.METAL_LIGHT, 0.0))
            # ---- dai bien phu hoac mai bat
            subs = art.get("subsign", [])
            if bay.awning and art.get("awning"):
                self._awning(m, bay, art["awning"][int(h("cgaw", *bay.key) * len(art["awning"])) % len(art["awning"])])
                st["cg_awnings"] += 1
            elif subs and h("cgsub", *bay.key) < 0.7 and not closed:
                self._box(metal, e, bay.a, bay.c, 0.0, 0.07, Z_SUB[0], Z_SUB[1], (sp.METAL_DARK, 0.0))
                sw = min(W - 0.2, (Z_SUB[1] - Z_SUB[0] - 0.02) * 8.0)
                uc = min(max(bay.door, sw / 2.0 + 0.1), W - sw / 2.0 - 0.1)
                rect = subs[int(h("cgsubi", *bay.key) * len(subs)) % len(subs)]
                self._face(shop, e, bay.a + uc - sw / 2.0, bay.a + uc + sw / 2.0, 0.073, Z_SUB[0] + 0.01, Z_SUB[1] - 0.01,
                           rect, (0.0, 0.35))
            # ---- bang bien ten cua hang
            self._fascia(m, bay)
            # ---- bien vay nho tren tru op (khong o canh cong, khong cham cot den)
            sode = art.get("sode", [])
            if sode and not closed and not bay.awning and not bay.near_gate and b.height <= 40.0 and \
                    h("cgsode", *bay.key) < 0.45:
                uu = bay.a - PIL_W / 2.0 if h("cgsode2", *bay.key) < 0.5 else bay.c + PIL_W / 2.0
                x, y, _ = self._P(e, uu, 0.55)
                if all(math.hypot(x - kx, y - ky) > 1.1 for kx, ky in keep_out):
                    self._sode(m, e, uu, sode[bay.ki])
                    st["cg_sode"] += 1
            if not closed:
                st["cg_shop_doors"] += 1
                self._street_props(ctx, bay, clear, props, st)
        return st

    def _fascia(self, m, bay):
        e, W = bay.e, bay.W
        metal, shop = m["Metal"], m["CGShop"]
        if bay.b.height < Z_TOP + 0.1:
            return
        self._box(metal, e, bay.a - 0.02, bay.c + 0.02, 0.0, 0.2, Z_FAS[0], Z_FAS[1], (sp.METAL_DARK, 0.0))
        f = bay.fascia
        if f is None or bay.b.height > 40.0:
            return
        u0, v0, du, dv = f["rect"]
        z0, z1 = Z_FAS[0] + 0.03, Z_FAS[1] - 0.03
        hh = z1 - z0
        sw = min(W - 0.06, hh * 4.0)
        uc = min(max(bay.door, sw / 2.0 + 0.03), W - sw / 2.0 - 0.03) if W > sw + 0.4 else W / 2.0
        d = 0.203
        mode = (0.0, 0.3) if f.get("lit") else (UNLIT, 0.45)
        self._face(shop, e, bay.a + uc - sw / 2.0, bay.a + uc + sw / 2.0, d, z0, z1, f["rect"], mode)
        # hai ben bien: keo dai cot mau nen sat mep o bien (giu dai mau nhan) cho kin ca o cua hang
        strip = (u0 + du * 6.0 / 512.0, v0, du * 4.0 / 512.0, dv)
        for (a0, a1) in ((0.03, uc - sw / 2.0), (uc + sw / 2.0, W - 0.03)):
            if a1 - a0 > 0.04:
                self._face(shop, e, bay.a + a0, bay.a + a1, d, z0, z1, strip, mode)

    def _awning(self, m, bay, rect):
        """Mai bat soc: mat nghieng tu hop cua cuon ra 0,9 m, rem diem phia truoc; soc chay vuong goc tuong."""
        e = bay.e
        shop, metal = m["CGShop"], m["Metal"]
        a, c = bay.a + 0.04, bay.c - 0.04
        n_seg = max(1, int(round((c - a) / 1.1)))
        zt, zb, out, val = Z_BOX + 0.02, Z_BOX - 0.38, 0.9, 0.22
        u0, v0, du, dv = rect
        for k in range(n_seg):
            s0 = a + (c - a) * k / n_seg
            s1 = a + (c - a) * (k + 1) / n_seg
            P = [self._P(e, s0, 0.0, zt), self._P(e, s1, 0.0, zt), self._P(e, s1, out, zb), self._P(e, s0, out, zb)]
            uv = [(u0, -v0), (u0 + du, -v0), (u0 + du, -(v0 + dv * 0.8)), (u0, -(v0 + dv * 0.8))]
            up = (e[4][0] * 0.4, e[4][1] * 0.4, 1.0)
            sp.quad(shop, P, uv, up, (UNLIT, 0.85))
            sp.quad(shop, P, uv, (-up[0], -up[1], -1.0), (UNLIT, 0.85))
            V = [self._P(e, s0, out, zb), self._P(e, s1, out, zb), self._P(e, s1, out, zb - val), self._P(e, s0, out, zb - val)]
            vuv = [(u0, -(v0 + dv * 0.8)), (u0 + du, -(v0 + dv * 0.8)), (u0 + du, -(v0 + dv)), (u0, -(v0 + dv))]
            sp.quad(shop, V, vuv, (e[4][0], e[4][1], 0.0), (UNLIT, 0.85))
            sp.quad(shop, V, vuv, (-e[4][0], -e[4][1], 0.0), (UNLIT, 0.85))
        for uu in (a + 0.02, c - 0.02):
            sp.beam(metal, self._P(e, uu, 0.0, zt - 0.03), self._P(e, uu, out - 0.02, zb - 0.03), 0.025,
                    uv1=(sp.METAL_DARK, 0.0))

    def _sode(self, m, e, u, rect):
        """Bien vay vuong 0,56 m nho ra 0,2 - 0,8 m o do cao 2,3 - 2,9 m, hai mat nhin doc pho."""
        metal, shop = m["Metal"], m["CGShop"]
        et, en = e[3], e[4]
        cx, cy, zb = self._P(e, u, 0.5)
        z0, z1 = 2.28 + zb, 2.88 + zb
        sp.obox(metal, cx, cy, z0, z1, en, 0.3, 0.06, uv1=(sp.METAL_DARK, 0.0))
        for side in (1.0, -1.0):
            o = (et[0] * side, et[1] * side, 0.0)
            right = (-o[1], o[0], 0.0)
            sp.face(shop, (cx + et[0] * side * 0.064, cy + et[1] * side * 0.064, (z0 + z1) / 2.0), right, (0.0, 0.0, 1.0),
                    0.54, 0.54, rect, o, (0.0, 0.3))
        for zz in (z0 + 0.08 - zb, z1 - 0.08 - zb):
            sp.beam(metal, self._P(e, u, PIL_D, zz), self._P(e, u, 0.2, zz), 0.04, uv1=(sp.METAL_DARK, 0.0))

    # ------------------------------------------------------------------ do vat via he
    def _street_props(self, ctx, bay, clear, props, st):
        art, h, e = self.art, self.h01, bay.e
        et, en = e[3], e[4]
        dl, dr = bay.door - bay.dw / 2.0 - 0.35, bay.door + bay.dw / 2.0 + 0.35   # vung truoc cua de trong
        slots = [u for u in (0.45, 0.95, bay.W - 0.95, bay.W - 0.45) if (u < dl or u > dr) and 0.3 < u < bay.W - 0.3]
        if bay.near_gate or not slots:
            return
        used = []

        def take(r, depth):
            for u in sorted(slots, key=lambda q: h("cgslot", *bay.key, round(q, 2))):
                if any(abs(u - q) < 0.75 for q in used):
                    continue
                x, y, _ = self._P(e, bay.a + u, depth)
                if clear(x, y, r):
                    used.append(u)
                    props.append((x, y, r))
                    return u
            return None

        # bang A truoc quan an / karaoke / thuoc
        boards = art.get("aboard", [])
        bk = [bd for bd in boards if bd["kind"] == bay.kind]
        if boards and (bk or h("cgab", *bay.key) < 0.25) and h("cgab2", *bay.key) < 0.8:
            u = take(0.35, GLASS_D + 0.45)
            if u is not None:
                rect = (bk[0] if bk else boards[4])["rect"]
                self._aboard(ctx, e, bay.a + u, GLASS_D + 0.45, rect)
                st["cg_aboards"] += 1
        # co nobori
        nob = art.get("nobori", [])
        if nob and bay.kind in NOBORI_OF and h("cgnob", *bay.key) < 0.55:
            choices = NOBORI_OF[bay.kind]
            k = 1 + (bay.W > 4.5 and h("cgnob2", *bay.key) < 0.5)
            for j in range(k):
                u = take(0.25, PIL_D + 0.25)
                if u is None:
                    break
                ni = choices[int(h("cgnobi", *bay.key, j) * len(choices)) % len(choices)]
                self._nobori(ctx, e, bay.a + u, PIL_D + 0.25, nob[ni]["rect"])
                st["cg_nobori"] += 1
        # xe hang / gian hang truoc cua hang thuoc, tap hoa, my pham, giay
        if bay.kind in WAGON_KINDS and h("cgwag", *bay.key) < (0.85 if bay.open else 0.35):
            u = take(0.5, GLASS_D + 0.5)
            if u is not None:
                self._wagon(ctx, e, bay.a + u, GLASS_D + 0.5, art["interiors"][bay.ki], h("cgwc", *bay.key))
                st["cg_wagons"] += 1

    def _aboard(self, ctx, e, u, depth, rect):
        """Bang chu A 0,46 x 0,69 m: mat truoc nhin ra pho, mat sau nhin vao tuong; chan cach nhau 0,34 m."""
        et, en = e[3], e[4]
        x, y, _ = self._P(e, u, depth)
        m = ctx.meshes_at((x, y))
        shop, metal = m["CGShop"], m["Metal"]
        w, hgt, spread = 0.46, 0.72, 0.17
        top = (x, y, hgt)
        for side in (1.0, -1.0):
            fx, fy = x + en[0] * spread * side, y + en[1] * spread * side
            P = [(fx - et[0] * w / 2.0, fy - et[1] * w / 2.0, 0.0), (fx + et[0] * w / 2.0, fy + et[1] * w / 2.0, 0.0),
                 (top[0] + et[0] * w / 2.0, top[1] + et[1] * w / 2.0, hgt),
                 (top[0] - et[0] * w / 2.0, top[1] - et[1] * w / 2.0, hgt)]
            u0, v0, du, dv = rect
            if side < 0:
                P = [P[1], P[0], P[3], P[2]]
            uvs = [(u0 + 0.02 * du, -(v0 + dv * 0.98)), (u0 + du * 0.98, -(v0 + dv * 0.98)), (u0 + du * 0.98, -(v0 + 0.02 * dv)),
                   (u0 + 0.02 * du, -(v0 + 0.02 * dv))]
            out = (en[0] * side, en[1] * side, 0.35)
            sp.quad(shop, P, uvs, out, (UNLIT, 0.45))
            # mat trong (go toi)
            wood = self.art.get("swatch", {}).get("wood")
            if wood:
                wu = [(wood[0], -wood[1])] * 4
                sp.quad(shop, P, wu, (-out[0], -out[1], -0.35), (UNLIT, 0.7))
        sp.beam(metal, (x - et[0] * w / 2.0, y - et[1] * w / 2.0, hgt), (x + et[0] * w / 2.0, y + et[1] * w / 2.0, hgt), 0.03,
                uv1=(sp.METAL_BROWN, 0.0))

    def _nobori(self, ctx, e, u, depth, rect):
        """Co nobori 0,45 x 1,8 m tren cot nhua trang, de nuoc; mat co vuong goc tuong (doc tu doc pho)."""
        et, en = e[3], e[4]
        x, y, _ = self._P(e, u, depth)
        m = ctx.meshes_at((x, y))
        shop, metal = m["CGShop"], m["Metal"]
        sp.cylinder(metal, x, y, 0.0, 0.14, 0.2, 0.17, 12, uv1=(sp.METAL_DARK, 0.0))
        sp.cylinder(metal, x, y, 0.14, 2.45, 0.016, 0.014, 6, uv1=(sp.METAL_WHITE, 0.0))
        sp.beam(metal, (x, y, 2.33), (x + en[0] * 0.47, y + en[1] * 0.47, 2.33), 0.02, uv1=(sp.METAL_WHITE, 0.0))
        cx, cy = x + en[0] * 0.245, y + en[1] * 0.245
        for side in (1.0, -1.0):
            o = (et[0] * side, et[1] * side, 0.0)
            right = (-o[1], o[0], 0.0)
            sp.face(shop, (cx + et[0] * side * 0.003, cy + et[1] * side * 0.003, 1.42), right, (0.0, 0.0, 1.0), 0.45, 1.8,
                    rect, o, (UNLIT, 0.85))

    def _wagon(self, ctx, e, u, depth, interior_rect, r):
        """Xe / ke hang tran ra via he: than kim loai trang, mat truoc va mat tren la hang hoa (lay tu anh noi that)."""
        et, en = e[3], e[4]
        x, y, _ = self._P(e, u, depth)
        m = ctx.meshes_at((x, y))
        shop, metal = m["CGShop"], m["Metal"]
        w, d, hgt = 0.95, 0.5, 0.92
        sp.obox(metal, x, y, 0.1, hgt, et, w / 2.0, d / 2.0, uv1=(sp.METAL_WHITE, 0.0), faces="top")
        for (a, b2) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            wx = x + et[0] * a * (w / 2.0 - 0.06) + en[0] * b2 * (d / 2.0 - 0.06)
            wy = y + et[1] * a * (w / 2.0 - 0.06) + en[1] * b2 * (d / 2.0 - 0.06)
            sp.cylinder(metal, wx, wy, 0.0, 0.1, 0.04, 0.04, 6, uv1=(sp.METAL_DARK, 0.0))
        u0, v0, du, dv = interior_rect
        prod = (u0 + du * (0.15 + 0.5 * r), v0 + dv * 0.3, du * 0.16, dv * 0.25)
        # hang xep tren mat (hop / chai), mat truoc
        sp.face(shop, (x + en[0] * (d / 2.0 + 0.004), y + en[1] * (d / 2.0 + 0.004), (0.3 + hgt) / 2.0),
                (et[0], et[1], 0.0), (0.0, 0.0, 1.0), w - 0.04, hgt - 0.34, prod, (en[0], en[1], 0.0), (UNLIT, 0.5))
        top = [(x - et[0] * w / 2.0 - en[0] * d / 2.0, y - et[1] * w / 2.0 - en[1] * d / 2.0, hgt + 0.18),
               (x + et[0] * w / 2.0 - en[0] * d / 2.0, y + et[1] * w / 2.0 - en[1] * d / 2.0, hgt + 0.18),
               (x + et[0] * w / 2.0 + en[0] * d / 2.0, y + et[1] * w / 2.0 + en[1] * d / 2.0, hgt + 0.02),
               (x - et[0] * w / 2.0 + en[0] * d / 2.0, y - et[1] * w / 2.0 + en[1] * d / 2.0, hgt + 0.02)]
        pu0, pv0, pdu, pdv = prod
        sp.quad(shop, top, [(pu0, -pv0), (pu0 + pdu, -pv0), (pu0 + pdu, -(pv0 + pdv)), (pu0, -(pv0 + pdv))],
                (en[0] * 0.3, en[1] * 0.3, 1.0), (UNLIT, 0.5))
        for sgn in (-1.0, 1.0):
            ex, ey = x + et[0] * sgn * w / 2.0, y + et[1] * sgn * w / 2.0
            sp.quad(metal, [(ex - en[0] * d / 2.0, ey - en[1] * d / 2.0, hgt), (ex + en[0] * d / 2.0, ey + en[1] * d / 2.0, hgt),
                            (ex + en[0] * d / 2.0, ey + en[1] * d / 2.0, hgt + 0.02),
                            (ex - en[0] * d / 2.0, ey - en[1] * d / 2.0, hgt + 0.18)],
                    [(0, 0), (d, 0), (d, 0.02), (0, 0.18)], (et[0] * sgn, et[1] * sgn, 0.0), (sp.METAL_WHITE, 0.0))
