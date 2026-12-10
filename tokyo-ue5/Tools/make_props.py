"""Sinh mesh cay va xe buyt bang code (glTF .glb) cho TokyoTrip.

  MapData/Props/Tree_Keyaki.glb   cay zelkova (keyaki) tan hinh binh, cao ~11 m
  MapData/Props/Tree_Ginkgo.glb   cay bach qua (ginkgo) dang thap, cao ~12 m - la vang ruc vao thang 11-12
  MapData/Props/Tree_Maple.glb    cay phong tan tron, cao ~7 m - do vao mua thu
  MapData/Props/Bus.glb           xe buyt thanh pho 10,5 m (son hu cau, khong thuong hieu)
  MapData/Props/RainCylinder.glb  ong tru ho (ban kinh 1 m, cao 1 m, mat huong vao trong) cho vet mua quanh camera
  MapData/Facade/Facade_*.glb     mo-dun chi tiet mat tien (khung cua so, thanh nhom, cuc nong may lanh, ong nuoc,
                                  chup thong gio, mai che vai) - ATokyoFacadeDetail dat theo shibuya_facade.json

Slot vat lieu (tokyo_import.py gan theo ten):
  Bark   UV0 = met (vong quanh than, doc than)   UV1 = (do lac theo gio 0..1, 0)
  Leaves UV0 = o trong atlas T_Leaves_C          UV1 = (do lac theo gio, so ngau nhien tung chum la)
  CarPaint (UV1.x: 0 than trang, 1 soc mau), Glass, Tire, Trim, Light (UV1.x: 0 den pha, 1 den hau, 2 bang tuyen, 3 den trong xe)
  Rain   UV0 = (vong quanh 0..1, chieu cao 0..1)
  Metal / Concrete (mo-dun mat tien, dung chung vat lieu voi o ban do): UV0 = met, UV1.x = mau (xem street_props)
  Awning UV0 = met, mau vai chon theo PerInstanceRandom trong M_TokyoAwning

Toa do giong build_tiles.py: glTF x = truoc (dong), y = len, z = phai (nam). Goc o chan cay / giua gam xe.
Mo-dun mat tien: x = doc tuong, -y = ra ngoai tuong, z = len; goc nam tren mat tuong (khong co mat ap vao tuong).
"""
import json
import math
import os
import random
import struct

import numpy as np

import facade_details as fd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Props")
OUT_FACADE = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData", "Facade")


class Mesh:
    def __init__(self):
        self.pos, self.nrm, self.uv, self.uv1, self.idx = [], [], [], [], []
        self.uv2 = None  # tuy chon: list (u, v) -> TEXCOORD_2 (cay: AO trong tan, co du lieu)

    def v(self, p, n, uv, uv1=(0.0, 0.0)):
        # p, n theo (x truoc, y trai->phai?, z len) cua script: doi sang glTF (x, z, -y)
        self.pos.append((p[0], p[2], -p[1]))
        self.nrm.append((n[0], n[2], -n[1]))
        self.uv.append(uv)
        self.uv1.append(uv1)
        return len(self.pos) - 1

    def tri(self, a, b, c):
        self.idx.extend((a, b, c))


def write_glb(path, name, meshes):
    """meshes: dict slot -> Mesh."""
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

    for slot, m in meshes.items():
        if not m.idx:
            continue
        pos = np.asarray(m.pos, dtype=np.float32)
        nrm = np.asarray(m.nrm, dtype=np.float32)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-8)
        uv = np.asarray(m.uv, dtype=np.float32)
        uv1 = np.asarray(m.uv1, dtype=np.float32)
        idx = np.asarray(m.idx, dtype=np.uint32)
        a_pos = add_acc(add_view(pos.tobytes(), 34962), 5126, len(pos), "VEC3", min=pos.min(0).tolist(), max=pos.max(0).tolist())
        a_nrm = add_acc(add_view(nrm.tobytes(), 34962), 5126, len(nrm), "VEC3")
        a_uv = add_acc(add_view(uv.tobytes(), 34962), 5126, len(uv), "VEC2")
        a_uv1 = add_acc(add_view(uv1.tobytes(), 34962), 5126, len(uv1), "VEC2")
        a_uv2 = None
        if m.uv2 is not None and len(m.uv2) == len(m.pos):
            uv2 = np.asarray(m.uv2, dtype=np.float32)
            a_uv2 = add_acc(add_view(uv2.tobytes(), 34962), 5126, len(uv2), "VEC2")
        a_idx = add_acc(add_view(idx.tobytes(), 34963), 5125, len(idx), "SCALAR")
        materials.append({"name": slot, "doubleSided": slot in ("Leaves", "Rain"),
                          "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.8}})
        attrs = {"POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv, "TEXCOORD_1": a_uv1}
        if a_uv2 is not None:
            attrs["TEXCOORD_2"] = a_uv2
        prims.append({"attributes": attrs, "indices": a_idx, "material": len(materials) - 1, "mode": 4})
    gltf = {"asset": {"version": "2.0", "generator": "TokyoTrip make_props.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"name": name, "mesh": 0}], "meshes": [{"name": name, "primitives": prims}], "materials": materials,
            "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": 0}]}
    while len(binary) % 4:
        binary.append(0)
    gltf["buffers"][0]["byteLength"] = len(binary)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binary)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(binary), 0x004E4942))
        f.write(binary)
    tris = sum(len(m.idx) // 3 for m in meshes.values())
    print(f"  {os.path.basename(path):18s} {tris:6d} tam giac, {os.path.getsize(path) / 1e6:.2f} MB")


# ------------------------------------------------------------------------------------------
# Vec-to
# ------------------------------------------------------------------------------------------

def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    ln = math.sqrt(dot(a, a))
    return mul(a, 1.0 / ln) if ln > 1e-9 else (0.0, 0.0, 1.0)


def perp(d):
    s = cross(d, (0.0, 0.0, 1.0))
    if dot(s, s) < 1e-6:
        s = cross(d, (1.0, 0.0, 0.0))
    s = unit(s)
    return s, unit(cross(s, d))


def rotate_toward(d, rnd, angle_deg):
    """Quay huong d mot goc angle quanh mot truc vuong goc ngau nhien."""
    s, u = perp(d)
    a = rnd.uniform(0, 2 * math.pi)
    axis = add(mul(s, math.cos(a)), mul(u, math.sin(a)))
    t = math.radians(angle_deg)
    return unit(add(mul(d, math.cos(t)), mul(axis, math.sin(t))))


# ------------------------------------------------------------------------------------------
# Cay
# ------------------------------------------------------------------------------------------

LEAF_CELLS = {"keyaki": range(0, 6), "ginkgo": range(6, 11), "maple": range(11, 16)}


class Tree:
    def __init__(self, species, seed, height):
        self.sp = species
        self.rnd = random.Random(seed)
        self.height = height
        self.bark = Mesh()
        self.leaves = Mesh()
        self.tips = []

    def limb(self, p, d, length, r0, r1, sides, sway0, sway1, bend=0.0, segs=4):
        """Canh cong nhe (nhieu doan ong thon). Tra ve danh sach diem doc canh."""
        pts = [p]
        dirs = [d]
        cur = d
        seg = length / segs
        for k in range(segs):
            cur = unit(add(cur, (self.rnd.uniform(-0.12, 0.12), self.rnd.uniform(-0.12, 0.12), bend)))
            pts.append(add(pts[-1], mul(cur, seg)))
            dirs.append(cur)
        rings = []
        vacc = 0.0
        for k, q in enumerate(pts):
            t = k / segs
            r = r0 + (r1 - r0) * t
            sw = sway0 + (sway1 - sway0) * t
            dd = unit(add(dirs[max(0, k - 1)], dirs[min(segs, k)]))
            s, u = perp(dd)
            if k:
                vacc += seg
            ring = []
            for j in range(sides + 1):
                a = 2 * math.pi * j / sides
                n = add(mul(s, math.cos(a)), mul(u, math.sin(a)))
                ring.append(self.bark.v(add(q, mul(n, r)), n, (a * max(r0, 0.05), vacc), (sw, 0.0)))
            rings.append(ring)
        for k in range(segs):
            r0_, r1_ = rings[k], rings[k + 1]
            for j in range(sides):
                self.bark.tri(r0_[j], r1_[j + 1], r0_[j + 1])
                self.bark.tri(r0_[j], r1_[j], r1_[j + 1])
        return pts

    def cards(self, p, d, count, size, sway, spread=0.6):
        """Chum la: the tu giac hai mat, chan the gan vao canh, UV la mot o atlas."""
        cells = list(LEAF_CELLS[self.sp])
        center = (0.0, 0.0, self.height * 0.62)
        for _ in range(count):
            q = add(p, (self.rnd.uniform(-spread, spread), self.rnd.uniform(-spread, spread), self.rnd.uniform(-spread * 0.6, spread * 0.6)))
            up = rotate_toward(unit(add(d, (0.0, 0.0, 0.35))), self.rnd, self.rnd.uniform(10, 60))
            right, _ = perp(up)
            a = self.rnd.uniform(0, 2 * math.pi)
            nrm0 = cross(up, right)
            right = unit(add(mul(right, math.cos(a)), mul(nrm0, math.sin(a))))
            sz = size * self.rnd.uniform(0.75, 1.25)
            hw = sz * 0.5
            cell = cells[self.rnd.randrange(len(cells))]
            cu, cv = (cell % 4) * 0.25, (cell // 4) * 0.25
            # phap tuyen kieu "tan cay": huong ra ngoai tu tam tan, tron voi mat the
            out = unit(add(mul(unit(add(q, mul(center, -1.0))), 0.75), mul(unit(cross(right, up)), 0.25)))
            rnd_leaf = self.rnd.random()
            P = [add(q, mul(right, -hw)), add(q, mul(right, hw)), add(add(q, mul(right, hw)), mul(up, sz)),
                 add(add(q, mul(right, -hw)), mul(up, sz))]
            uvs = [(cu, cv + 0.25), (cu + 0.25, cv + 0.25), (cu + 0.25, cv), (cu, cv)]
            ids = [self.leaves.v(P[k], out, uvs[k], (min(1.0, sway + 0.25 * (k >= 2)), rnd_leaf)) for k in range(4)]
            self.leaves.tri(ids[0], ids[1], ids[2])
            self.leaves.tri(ids[0], ids[2], ids[3])

    def branch(self, p, d, length, radius, level, max_level, angles, child_count, len_ratio, sway, leaf_count, leaf_size):
        end_r = radius * 0.55
        pts = self.limb(p, d, length, radius, end_r, max(4, 8 - level * 2), sway, min(1.0, sway + 0.25), bend=0.04 if level else 0.0,
                        segs=4 if level < 2 else 2)
        if level >= max_level:
            self.tips.append(pts[-1])
            self.cards(pts[-1], d, leaf_count, leaf_size, min(1.0, sway + 0.3))
            self.cards(pts[len(pts) // 2], d, max(1, leaf_count // 2), leaf_size * 0.85, min(1.0, sway + 0.2))
            return
        n = child_count[level]
        for k in range(n):
            t = 0.35 + 0.6 * (k + self.rnd.random() * 0.5) / n
            i = min(len(pts) - 2, int(t * (len(pts) - 1)))
            q = add(pts[i], mul(add(pts[i + 1], mul(pts[i], -1.0)), self.rnd.random()))
            nd = rotate_toward(d, self.rnd, self.rnd.uniform(*angles[level]))
            if nd[2] < -0.2:
                nd = unit(add(nd, (0.0, 0.0, 0.5)))
            self.branch(q, nd, length * len_ratio[level] * self.rnd.uniform(0.8, 1.15), radius * 0.5, level + 1, max_level,
                        angles, child_count, len_ratio, min(1.0, sway + 0.25), leaf_count, leaf_size)
        if level >= 1:
            self.cards(pts[-1], d, max(1, leaf_count // 2), leaf_size, min(1.0, sway + 0.3))

    # ---------------------------------------------------------------- tan tron (khoi tan + la day)
    def lobes(self, k, margin, min_r, squash=0.8, seed=0):
        """Gom dau canh (self.tips) thanh k khoi tan hinh elip (k-means co dinh hat giong)."""
        tips = np.asarray(self.tips, dtype=np.float64)
        rng = np.random.default_rng(seed)
        k = min(k, len(tips))
        cen = tips[rng.choice(len(tips), k, replace=False)]
        for _ in range(25):
            lab = np.argmin(((tips[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
            for i in range(k):
                if np.any(lab == i):
                    cen[i] = tips[lab == i].mean(0)
        out = []
        for i in range(k):
            pts = tips[lab == i]
            if len(pts) == 0:
                continue
            spread = np.sqrt(((pts - cen[i]) ** 2).sum(-1).mean()) if len(pts) > 1 else 0.0
            r = max(min_r, spread * 1.15 + margin)
            out.append((cen[i].copy(), np.array([r, r, r * squash]), float(rng.random())))
        return out

    def canopy(self, lobes, density, size, sway_lo=0.45):
        """La day tren vo cac khoi tan (ruot tan rong de nhe mesh): the nho, xoay ngau nhien, huong ra ngoai."""
        cells = list(LEAF_CELLS[self.sp])
        self.lobe_list = lobes
        areas = []
        for c, R, _ in lobes:
            a, b, cc = R
            areas.append(4 * math.pi * (((a * b) ** 1.6 + (a * cc) ** 1.6 + (b * cc) ** 1.6) / 3) ** (1 / 1.6))
        total = sum(areas)
        n_cards = int(total * density)
        trunk_r = max(max(math.hypot(c[0], c[1]) + R[0] for c, R, _ in lobes), 1.0)
        placed = 0
        tries = 0
        while placed < n_cards and tries < n_cards * 4:
            tries += 1
            i = self.rnd.choices(range(len(lobes)), weights=areas)[0]
            c, R, lr = lobes[i]
            z = self.rnd.uniform(-1, 1)
            ph = self.rnd.uniform(0, 2 * math.pi)
            d = (math.sqrt(1 - z * z) * math.cos(ph), math.sqrt(1 - z * z) * math.sin(ph), z)
            t = 1.0 - 0.33 * self.rnd.random() ** 1.6
            q = (c[0] + R[0] * d[0] * t, c[1] + R[1] * d[1] * t, c[2] + R[2] * d[2] * t)
            # bo the nam sau trong khoi khac (khong nhin thay)
            hidden = False
            for j, (c2, R2, _) in enumerate(lobes):
                if j != i:
                    e = math.sqrt(sum(((q[a_] - c2[a_]) / R2[a_]) ** 2 for a_ in range(3)))
                    if e < 0.72:
                        hidden = True
                        break
            if hidden or q[2] < 1.2:
                continue
            nrm_e = unit((d[0] / R[0], d[1] / R[1], d[2] / R[2]))
            face = rotate_toward(unit(add(nrm_e, (0.0, 0.0, 0.25))), self.rnd, self.rnd.uniform(15, 65))
            up0 = unit(add((0.0, 0.0, 1.0), mul(face, -face[2])) if abs(face[2]) < 0.95 else (1.0, 0.0, 0.0))
            side = unit(cross(face, up0))
            a = self.rnd.uniform(-1.2, 1.2)
            up = unit(add(mul(up0, math.cos(a)), mul(side, math.sin(a))))
            right = unit(cross(up, face))
            sz = size * self.rnd.uniform(0.75, 1.15)
            hw = sz * 0.5
            base = add(q, mul(up, -sz * 0.45))
            cell = cells[self.rnd.randrange(len(cells))]
            cu, cv = (cell % 4) * 0.25, (cell // 4) * 0.25
            radial = min(1.0, math.hypot(q[0], q[1]) / trunk_r)
            sway = min(1.0, sway_lo + (1.0 - sway_lo) * radial + 0.15 * max(0.0, d[2]))
            rnd_leaf = min(0.999, lr * 0.6 + self.rnd.random() * 0.4)
            P = [add(base, mul(right, -hw)), add(base, mul(right, hw)), add(add(base, mul(right, hw)), mul(up, sz)),
                 add(add(base, mul(right, -hw)), mul(up, sz))]
            uvs = [(cu, cv + 0.25), (cu + 0.25, cv + 0.25), (cu + 0.25, cv), (cu, cv)]
            ids = [self.leaves.v(P[k_], nrm_e, uvs[k_], (min(1.0, sway + 0.12 * (k_ >= 2)), rnd_leaf)) for k_ in range(4)]
            self.leaves.tri(ids[0], ids[1], ids[2])
            self.leaves.tri(ids[0], ids[2], ids[3])
            placed += 1
        return placed

    def shade_canopy(self, round_mix=0.8):
        """Hau xu ly: phap tuyen la theo truong tron cua hop cac khoi tan (bong tron, mem nhu tan cay that),
        UV2 = (AO trong tan, 1 = co du lieu) cho ca la va vo cay (canh trong tan toi hon)."""
        lobes = getattr(self, "lobe_list", None)
        if not lobes:
            return
        # khoi tan sang he glTF (x, z, -y) giong Mesh.v
        C = np.array([(c[0], c[2], -c[1]) for c, _, _ in lobes])
        R = np.array([(r[0], r[2], r[1]) for _, r, _ in lobes])
        k = 0.1

        def field(P):
            e = np.sqrt((((P[:, None, :] - C[None]) / R[None]) ** 2).sum(-1))
            return -k * np.log(np.exp(-e / k).sum(1) + 1e-12)

        lo = C[:, 1].min() - R[:, 1].max()
        hi = C[:, 1].max() + R[:, 1].max()
        gc = (C * (R.prod(1)[:, None])).sum(0) / R.prod(1).sum()
        for mesh, is_leaf in ((self.leaves, True), (self.bark, False)):
            if not mesh.pos:
                continue
            P = np.asarray(mesh.pos, dtype=np.float64)
            s = field(P)
            h = 0.02
            g = np.stack([(field(P + np.eye(3)[a] * h) - field(P - np.eye(3)[a] * h)) / (2 * h) for a in range(3)], 1)
            g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-8)
            hgt = np.clip((P[:, 1] - lo) / max(hi - lo, 1e-3), 0, 1)
            if is_leaf:
                out = P - gc
                out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-8)
                n = g * round_mix + out * (1 - round_mix)
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
                mesh.nrm = [tuple(v) for v in n]
                outer = np.clip((s - 0.4) / 0.6, 0, 1)
                ao = 0.32 + 0.68 * outer * (0.7 + 0.3 * hgt) * (0.85 + 0.15 * n[:, 1])
            else:
                inside = np.clip((1.05 - s) / 0.6, 0, 1)
                ao = 1.0 - 0.6 * inside * (1.0 - 0.4 * hgt)
            ao = np.clip(ao, 0.15, 1.0)
            mesh.uv2 = [(float(a), 1.0) for a in ao]


def make_keyaki(seed=11):
    t = Tree("keyaki", seed, 11.0)
    base = (0.0, 0.0, 0.0)
    top = t.limb(base, (0.0, 0.0, 1.0), 2.6, 0.24, 0.2, 10, 0.0, 0.05)[-1]
    n = 6
    for k in range(n):
        a = 2 * math.pi * k / n + t.rnd.uniform(-0.3, 0.3)
        tilt = math.radians(t.rnd.uniform(22, 38))
        d = (math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt))
        t.branch(top, d, t.rnd.uniform(4.3, 5.1), 0.13, 1, 3, {1: (30, 50), 2: (30, 60)}, {1: 6, 2: 5}, {1: 0.48, 2: 0.5},
                 0.1, 5, 1.2)
    # tan hinh binh: nhieu khoi tron chong nhau, la nho day tren vo
    t.canopy(t.lobes(11, 0.9, 1.5, squash=0.78, seed=seed), 4.2, 0.72)
    t.shade_canopy()
    return t


def make_ginkgo(seed=23):
    t = Tree("ginkgo", seed, 12.0)
    pts = t.limb((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 11.5, 0.22, 0.05, 10, 0.0, 0.5, segs=8)
    z = 2.4
    k = 0
    while z < 11.2:
        a = k * 2.4 + t.rnd.uniform(-0.3, 0.3)
        tilt = math.radians(t.rnd.uniform(55, 75))
        d = (math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt))
        frac = (z - 2.4) / 9.0
        L = 3.3 * (1.0 - frac) + 0.7
        p = (0.0, 0.0, z)
        t.branch(p, d, L, 0.07 * (1.0 - frac) + 0.025, 2, 3, {2: (25, 55)}, {2: 5}, {2: 0.45}, 0.2 + 0.4 * frac, 6, 1.0)
        z += t.rnd.uniform(0.45, 0.8)
        k += 1
    del pts
    # dang thap: cac khoi nho dan len ngon
    t.canopy(t.lobes(9, 0.75, 1.1, squash=0.9, seed=seed), 4.4, 0.62)
    t.shade_canopy()
    return t


def make_maple(seed=37):
    t = Tree("maple", seed, 7.0)
    top = t.limb((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 1.8, 0.17, 0.14, 10, 0.0, 0.05)[-1]
    n = 4
    for k in range(n):
        a = 2 * math.pi * k / n + t.rnd.uniform(-0.4, 0.4)
        tilt = math.radians(t.rnd.uniform(35, 55))
        d = (math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt))
        t.branch(top, d, t.rnd.uniform(3.4, 4.2), 0.09, 1, 3, {1: (30, 60), 2: (30, 70)}, {1: 5, 2: 5}, {1: 0.55, 2: 0.5},
                 0.15, 5, 1.05)
    # tan tron: it khoi lon, la phong nho
    t.canopy(t.lobes(8, 0.85, 1.3, squash=0.82, seed=seed), 4.6, 0.6)
    t.shade_canopy()
    return t


# ------------------------------------------------------------------------------------------
# Xe buyt
# ------------------------------------------------------------------------------------------

def box(m, c, size, uv1=(0.0, 0.0), bevel=0.0):
    """Hop truc thang (tam c, kich thuoc size). bevel > 0: vat canh doc (than xe bo tron)."""
    cx, cy, cz = c
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    faces = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),
             ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (1, 0, 0), (0, -1, 0))]
    for n, r, u in faces:
        ext_n = abs(n[0]) * hx + abs(n[1]) * hy + abs(n[2]) * hz
        ext_r = abs(r[0]) * hx + abs(r[1]) * hy + abs(r[2]) * hz
        ext_u = abs(u[0]) * hx + abs(u[1]) * hy + abs(u[2]) * hz
        fc = add(c, mul(n, ext_n))
        P = [add(fc, add(mul(r, -ext_r), mul(u, -ext_u))), add(fc, add(mul(r, ext_r), mul(u, -ext_u))),
             add(fc, add(mul(r, ext_r), mul(u, ext_u))), add(fc, add(mul(r, -ext_r), mul(u, ext_u)))]
        uvs = [(0.0, 0.0), (2 * ext_r, 0.0), (2 * ext_r, 2 * ext_u), (0.0, 2 * ext_u)]
        ids = [m.v(P[k], n, uvs[k], uv1) for k in range(4)]
        m.tri(ids[0], ids[1], ids[2])
        m.tri(ids[0], ids[2], ids[3])
    del cx, cy, cz, bevel


def rounded_body(m, length, width, z0, z1, radius, uv1_fn, segs=4):
    """Than xe: mat cat ngang la hinh chu nhat bo goc (xet theo truc y-z), keo doc theo x. Hai dau phang."""
    prof = []
    hy = width / 2
    for corner, (cy, cz, a0) in enumerate(((hy - radius, z1 - radius, 0.0), (-hy + radius, z1 - radius, math.pi / 2),
                                            (-hy + radius, z0 + radius, math.pi), (hy - radius, z0 + radius, 1.5 * math.pi))):
        for k in range(segs + 1):
            a = a0 + (math.pi / 2) * k / segs
            prof.append((cy + math.cos(a) * radius, cz + math.sin(a) * radius, math.cos(a), math.sin(a)))
    x0, x1 = -length / 2, length / 2
    perim = 0.0
    rings = []
    for i, (y, z, ny, nz) in enumerate(prof):
        if i:
            perim += math.hypot(y - prof[i - 1][0], z - prof[i - 1][1])
        rings.append((m.v((x0, y, z), (0.0, ny, nz), (0.0, perim), uv1_fn(z)), m.v((x1, y, z), (0.0, ny, nz), (length, perim), uv1_fn(z))))
    n = len(rings)
    for i in range(n):
        a0, a1 = rings[i]
        b0, b1 = rings[(i + 1) % n]
        m.tri(a0, b1, a1)
        m.tri(a0, b0, b1)
    for sx in (-1, 1):
        cxp = (sx * length / 2, 0.0, (z0 + z1) / 2)
        c = m.v(cxp, (sx, 0.0, 0.0), (0.0, 0.0), uv1_fn((z0 + z1) / 2))
        ring = [m.v((sx * length / 2, y, z), (sx, 0.0, 0.0), (y, z), uv1_fn(z)) for (y, z, _, _) in prof]
        for i in range(n):
            j = (i + 1) % n
            if sx > 0:
                m.tri(c, ring[i], ring[j])
            else:
                m.tri(c, ring[j], ring[i])


def wheel(m, x, y, r, w, sides=16):
    sy = 1 if y > 0 else -1
    rings = []
    for side in (-1, 1):
        ring = []
        for k in range(sides + 1):
            a = 2 * math.pi * k / sides
            p = (x + math.cos(a) * r, y + side * w / 2, r + math.sin(a) * r)
            ring.append(m.v(p, (math.cos(a), 0.0, math.sin(a)), (a * r, side * w / 2)))
        rings.append(ring)
    for k in range(sides):
        m.tri(rings[0][k], rings[1][k + 1], rings[0][k + 1])
        m.tri(rings[0][k], rings[1][k], rings[1][k + 1])
    for side, ring in ((-1, rings[0]), (1, rings[1])):
        c = m.v((x, y + side * w / 2, r), (0.0, float(side), 0.0), (0.5, 0.5))
        for k in range(sides):
            if side > 0:
                m.tri(c, ring[k + 1], ring[k])
            else:
                m.tri(c, ring[k], ring[k + 1])
    del sy


def make_bus():
    paint, glass, tire, trim, light = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()
    L, W = 10.5, 2.49
    z0, z1 = 0.32, 3.05
    # than: soc mau quanh vung 0,75..1,05 m va vien tren
    rounded_body(paint, L, W, z0, z1, 0.22, lambda z: (1.0 if 0.75 < z < 1.05 or z > 2.95 else 0.0, 0.0))
    hx = L / 2
    hy = W / 2
    # cua so hai ben (dai kinh lien), kinh chan gio truoc/sau
    for sy in (-1, 1):
        y = sy * (hy + 0.003)
        P = [(-hx + 0.5, y, 1.25), (hx - 0.4, y, 1.25), (hx - 0.4, y, 2.55), (-hx + 0.5, y, 2.55)]
        n = (0.0, float(sy), 0.0)
        ids = [glass.v(p, n, (p[0], p[2])) for p in P]
        if sy > 0:
            glass.tri(ids[0], ids[2], ids[1]); glass.tri(ids[0], ids[3], ids[2])
        else:
            glass.tri(ids[0], ids[1], ids[2]); glass.tri(ids[0], ids[2], ids[3])
        # cua len xuong
        for dx in (hx - 1.6, -0.4):
            P2 = [(dx - 0.5, y * 1.0005, 0.4), (dx + 0.5, y * 1.0005, 0.4), (dx + 0.5, y * 1.0005, 2.55), (dx - 0.5, y * 1.0005, 2.55)]
            ids = [glass.v(p, n, (p[0], p[2])) for p in P2]
            if sy > 0:
                glass.tri(ids[0], ids[2], ids[1]); glass.tri(ids[0], ids[3], ids[2])
            else:
                glass.tri(ids[0], ids[1], ids[2]); glass.tri(ids[0], ids[2], ids[3])
    for sx, zlo in ((1, 0.95), (-1, 1.6)):
        x = sx * (hx + 0.003)
        P = [(x, -hy + 0.12, zlo), (x, hy - 0.12, zlo), (x, hy - 0.12, 2.55), (x, -hy + 0.12, 2.55)]
        n = (float(sx), 0.0, 0.0)
        ids = [glass.v(p, n, (p[1], p[2])) for p in P]
        if sx > 0:
            glass.tri(ids[0], ids[1], ids[2]); glass.tri(ids[0], ids[2], ids[3])
        else:
            glass.tri(ids[0], ids[2], ids[1]); glass.tri(ids[0], ids[3], ids[2])
    # bang tuyen LED truoc va ben
    box(light, (hx + 0.01, 0.0, 2.78), (0.02, 1.7, 0.28), uv1=(2.0, 0.0))
    box(light, (-hx - 0.01, 0.0, 2.78), (0.02, 1.0, 0.25), uv1=(2.0, 0.0))
    box(light, (hx - 2.2, hy + 0.01, 2.72), (1.6, 0.02, 0.25), uv1=(2.0, 0.0))
    # den pha / den hau
    for sy in (-1, 1):
        box(light, (hx + 0.01, sy * 0.95, 0.68), (0.03, 0.32, 0.16), uv1=(0.0, 0.0))
        box(light, (-hx - 0.01, sy * 1.0, 0.9), (0.03, 0.22, 0.42), uv1=(1.0, 0.0))
    # den trong xe (dai tran)
    box(light, (0.0, 0.0, 2.98), (L - 1.0, 0.5, 0.02), uv1=(3.0, 0.0))
    # can truoc/sau, guong
    box(trim, (hx + 0.06, 0.0, 0.48), (0.14, W + 0.02, 0.32))
    box(trim, (-hx - 0.06, 0.0, 0.48), (0.14, W + 0.02, 0.32))
    for sy in (-1, 1):
        box(trim, (hx + 0.25, sy * (hy + 0.15), 2.2), (0.06, 0.06, 0.5))
        box(trim, (hx + 0.32, sy * (hy + 0.15), 1.9), (0.08, 0.2, 0.35))
        # vom banh xe (toi)
        for x in (hx - 2.3, -hx + 2.6):
            box(trim, (x, sy * (hy - 0.02), 0.62), (1.25, 0.05, 0.6))
    for x in (hx - 2.3, -hx + 2.6):
        for sy in (-1, 1):
            wheel(tire, x, sy * (hy - 0.32), 0.5, 0.3)
    return {"CarPaint": paint, "Glass": glass, "Tire": tire, "Trim": trim, "Light": light}


def make_rain_cylinder(sides=48):
    """Ong tru ho, phap tuyen huong vao truc (nhin tu ben trong). Vat lieu mua trong suot hai mat."""
    m = Mesh()
    ring = []
    for k in range(sides + 1):
        a = 2 * math.pi * k / sides
        c, s = math.cos(a), math.sin(a)
        n = (-c, -s, 0.0)
        ring.append((m.v((c, s, 0.0), n, (k / sides, 1.0)), m.v((c, s, 1.0), n, (k / sides, 0.0))))
    for k in range(sides):
        a0, a1 = ring[k]
        b0, b1 = ring[k + 1]
        # nhin tu trong ra: thu tu nguoc so voi mat ngoai
        m.tri(a0, a1, b1)
        m.tri(a0, b1, b0)
    return {"Rain": m}


# ------------------------------------------------------------------------------------------
# Mo-dun chi tiet mat tien (facade_details.py dat chung bang instancing)
# ------------------------------------------------------------------------------------------

# Mau trong M_TokyoMetal (UV1.x) va M_TokyoConcrete (UV1.x khi UseUV1) - giong street_props.py
METAL_WHITE, METAL_LIGHT, METAL_DARK, METAL_GALV = 0, 1, 2, 3
CONC_MID = 1


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def poly_face(m, pts, n, uvs, uv1):
    """Mat phang loi (3 hoac 4 dinh), tu dao thu tu dinh de mat truoc quay theo phap tuyen n."""
    if dot(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])), n) < 0.0:
        pts, uvs = pts[::-1], uvs[::-1]
    ids = [m.v(p, n, uv, uv1) for p, uv in zip(pts, uvs)]
    for k in range(1, len(ids) - 1):
        m.tri(ids[0], ids[k], ids[k + 1])


def slab(m, x0, x1, y0, y1, z0, z1, uv1, skip=("back",)):
    """Hop truc thang [x0,x1] x [y0,y1] x [z0,z1] (y am = ra ngoai tuong). UV0 = met tren tung mat.
    skip: cac mat bo di ("back" = mat +y ap vao tuong, "front", "left", "right", "top", "bottom")."""
    faces = (
        ("left", (-1.0, 0.0, 0.0), [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (1, 2)),
        ("right", (1.0, 0.0, 0.0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 2)),
        ("front", (0.0, -1.0, 0.0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, 2)),
        ("back", (0.0, 1.0, 0.0), [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 2)),
        ("bottom", (0.0, 0.0, -1.0), [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 1)),
        ("top", (0.0, 0.0, 1.0), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 1)),
    )
    for name, n, pts, (iu, iv) in faces:
        if name not in skip:
            poly_face(m, pts, n, [(p[iu], p[iv]) for p in pts], uv1)


def strut(m, a, b, size, uv1):
    """Thanh vuong canh size noi a -> b (gia do cheo)."""
    d = unit(sub(b, a))
    s, u = perp(d)
    h = size / 2.0
    corners = [add(mul(s, cs * h), mul(u, cu * h)) for cs, cu in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    length = math.sqrt(dot(sub(b, a), sub(b, a)))
    for k in range(4):
        c0, c1 = corners[k], corners[(k + 1) % 4]
        n = unit(add(c0, c1))
        poly_face(m, [add(a, c0), add(a, c1), add(b, c1), add(b, c0)], n,
                  [(0.0, 0.0), (size, 0.0), (size, length), (0.0, length)], uv1)


def tube_z(m, cx, cy, z0, z1, r, sides, uv1):
    """Ong tron dung (khong nap) truc (cx, cy)."""
    ring = []
    for k in range(sides + 1):
        a = 2 * math.pi * k / sides
        n = (math.cos(a), math.sin(a), 0.0)
        ring.append((m.v((cx + n[0] * r, cy + n[1] * r, z0), n, (a * r, z0), uv1),
                     m.v((cx + n[0] * r, cy + n[1] * r, z1), n, (a * r, z1), uv1)))
    for k in range(sides):
        a0, a1 = ring[k]
        b0, b1 = ring[k + 1]
        m.tri(a0, b0, b1)
        m.tri(a0, b1, a1)


def disc_front(m, cx, y, cz, r, sides, uv1):
    """Dia tron quay ra ngoai tuong (-y) tai do sau y."""
    c = m.v((cx, y, cz), (0.0, -1.0, 0.0), (0.0, 0.0), uv1)
    ring = [m.v((cx + math.cos(2 * math.pi * k / sides) * r, y, cz + math.sin(2 * math.pi * k / sides) * r),
                (0.0, -1.0, 0.0), (math.cos(2 * math.pi * k / sides) * r, math.sin(2 * math.pi * k / sides) * r), uv1)
            for k in range(sides + 1)]
    for k in range(sides):
        # nhin tu -y: x sang phai, z len -> (c, k, k+1) theo chieu nguoc kim dong ho khi goc tang
        poly_ids = (c, ring[k], ring[k + 1])
        p0, p1, p2 = (m.pos[i] for i in poly_ids)
        nn = cross(sub(p1, p0), sub(p2, p0))
        # m.pos da o truc glTF (x, z, -y): phap tuyen -y cua script = +z cua glTF
        if nn[2] >= 0.0:
            m.tri(*poly_ids)
        else:
            m.tri(c, ring[k + 1], ring[k])


def window_trim(style, uv1):
    """Vien quanh mot lo cua so dung kich thuoc luoi shader (goc = tam lo cua so tren mat tuong)."""
    w, hh = fd.window_size(style)
    band, depth, sill_x, sill_t = fd.WIN_TRIM[style]
    W, H = w / 2.0, hh / 2.0
    m = Mesh()
    y0 = -depth
    slab(m, -W - band, W + band, y0, 0.0, H, H + band, uv1)                                   # dau cua
    slab(m, -W - band, -W, y0, 0.0, -H, H, uv1, skip=("back", "top", "bottom"))              # ma trai
    slab(m, W, W + band, y0, 0.0, -H, H, uv1, skip=("back", "top", "bottom"))                # ma phai
    if sill_x > 0.0:
        # bau / mang nuoc nho ra them de nuoc mua roi xa tuong (vet ban duoi cua so cua shader nam ngay duoi)
        slab(m, -W - band - 0.03, W + band + 0.03, y0 - sill_x, 0.0, -H - sill_t, -H, uv1)
        if band > sill_t + 0.005:
            slab(m, -W - band, W + band, y0, 0.0, -H - band, -H - sill_t, uv1, skip=("back", "top"))
    else:
        slab(m, -W - band, W + band, y0, 0.0, -H - band, -H, uv1)
    if style == 3:
        slab(m, -0.02, 0.02, -0.05, 0.0, -H, H, uv1, skip=("back", "top", "bottom"))          # nep giua
    elif style == 6:
        slab(m, -0.03, 0.03, -0.10, 0.0, -H, H, uv1, skip=("back", "top", "bottom"))
        slab(m, -W, W, -0.08, 0.0, H - 0.95, H - 0.90, uv1, skip=("back",))                  # khung cua lat tren
    return m


def make_ac():
    """Dan nong may lanh Nhat (800 x 600 x 290 mm) tren gia do ma kem, co ong bao ve duong ong len tuong."""
    body, fan = Mesh(), Mesh()
    w, d, h = fd.AC_SIZE
    gap = 0.07
    y0, y1 = -(gap + d), -gap
    ivory = (METAL_WHITE, 0.0)
    slab(body, -w / 2, w / 2, y0, y1, 0.0, h, ivory, skip=())
    # khe gio ben phai (UV1.y = 1: M_TokyoMetal ve la sach ngang)
    poly_face(body, [(w / 2 + 0.002, y0 + 0.03, 0.05), (w / 2 + 0.002, y1 - 0.03, 0.05),
                     (w / 2 + 0.002, y1 - 0.03, h - 0.05), (w / 2 + 0.002, y0 + 0.03, h - 0.05)],
              (1.0, 0.0, 0.0), [(0.0, 0.05), (d - 0.06, 0.05), (d - 0.06, h - 0.05), (0.0, h - 0.05)], (METAL_WHITE, 1.0))
    # quat: dia toi sau luoi nan trang
    cx, cz, r = -0.12, h * 0.5, 0.215
    disc_front(fan, cx, y0 - 0.002, cz, r, 28, (0.0, 0.0))
    for k in range(-2, 3):
        zz = cz + k * 0.075
        half = math.sqrt(max(r * r - (zz - cz) ** 2, 0.0))
        slab(body, cx - half, cx + half, y0 - 0.012, y0 - 0.003, zz - 0.006, zz + 0.006, ivory, skip=("back",))
    slab(body, cx - 0.006, cx + 0.006, y0 - 0.014, y0 - 0.003, cz - r, cz + r, ivory, skip=("back",))
    # gia do: tay ngang duoi may, ban ap tuong, thanh cheo
    galv = (METAL_GALV, 0.0)
    for sx in (-0.28, 0.28):
        slab(body, sx - 0.02, sx + 0.02, y0 - 0.04, 0.0, -0.04, 0.0, galv)
        slab(body, sx - 0.025, sx + 0.025, -0.012, 0.0, -0.40, 0.0, galv)
        strut(body, (sx, -0.015, -0.37), (sx, y0 + 0.02, -0.035), 0.025, galv)
    # ong bao ve duong ong ga lanh: tu canh phai may sang tuong roi di len lo xuyen tuong
    slab(body, w / 2, w / 2 + 0.13, -gap - 0.11, -gap + 0.07, 0.30, 0.38, ivory, skip=("left",))
    slab(body, w / 2 + 0.05, w / 2 + 0.13, -0.08, 0.0, 0.38, 1.25, ivory, skip=("back", "bottom"))
    return {"Metal": body, "Trim": fan}


def make_pipe():
    """Doan ong thoat nuoc mua 3 m (PVC xam, phi 70 mm) voi mot dai kep ma kem bat vao tuong."""
    m = Mesh()
    oy = -fd.PIPE_OFF
    tube_z(m, 0.0, oy, 0.0, fd.PIPE_LEN, 0.035, 10, (METAL_LIGHT, 0.0))
    galv = (METAL_GALV, 0.0)
    zc = fd.PIPE_LEN * 0.5
    tube_z(m, 0.0, oy, zc - 0.02, zc + 0.02, 0.043, 10, galv)
    slab(m, -0.008, 0.008, oy + 0.04, 0.0, zc - 0.018, zc + 0.018, galv)
    return {"Metal": m}


def make_vent():
    """Chup thong gio (hood) inox canh cua so: hop nho, mat truoc la sach (UV1.y = 1)."""
    m = Mesh()
    slab(m, -0.09, 0.09, -0.13, 0.0, -0.09, 0.09, (METAL_GALV, 0.0))
    poly_face(m, [(-0.08, -0.132, -0.08), (0.08, -0.132, -0.08), (0.08, -0.132, 0.06), (-0.08, -0.132, 0.06)],
              (0.0, -1.0, 0.0), [(0.0, -0.08), (0.16, -0.08), (0.16, 0.06), (0.0, 0.06)], (METAL_GALV, 1.0))
    return {"Metal": m}


def make_awning():
    """Mai che vai cua hang: rong 1 m (keo theo x), nho ra 1 m, doc xuong AWNING_DROP, diem rem phia truoc,
    hai canh ben. Hai mat (vai mong, nhin tu duoi phai thay mat duoi). Goc = mep tren ap tuong."""
    m = Mesh()
    D, V = fd.AWNING_DROP, fd.AWNING_VALANCE
    s_len = math.hypot(1.0, D)
    n_top = unit((0.0, -D, 1.0))
    top = [(-0.5, 0.0, 0.0), (0.5, 0.0, 0.0), (0.5, -1.0, -D), (-0.5, -1.0, -D)]
    uvs = [(-0.5, 0.0), (0.5, 0.0), (0.5, s_len), (-0.5, s_len)]
    poly_face(m, top, n_top, uvs, (0.0, 0.0))
    poly_face(m, [(p[0], p[1], p[2] - 0.004) for p in top], mul(n_top, -1.0), uvs, (0.0, 0.0))
    val = [(-0.5, -1.0, -D), (0.5, -1.0, -D), (0.5, -1.0, -D - V), (-0.5, -1.0, -D - V)]
    vuv = [(-0.5, s_len), (0.5, s_len), (0.5, s_len + V), (-0.5, s_len + V)]
    poly_face(m, val, (0.0, -1.0, 0.0), vuv, (0.0, 0.0))
    poly_face(m, [(p[0], p[1] + 0.004, p[2]) for p in val], (0.0, 1.0, 0.0), vuv, (0.0, 0.0))
    for x, nx in ((-0.5, -1.0), (0.5, 1.0)):
        tri = [(x, 0.0, 0.0), (x, -1.0, -D), (x, -1.0, -D - V)]
        tuv = [(0.0, 0.0), (1.0, -D), (1.0, -D - V)]
        poly_face(m, tri, (nx, 0.0, 0.0), tuv, (0.0, 0.0))
        poly_face(m, [(x - nx * 0.004, p[1], p[2]) for p in tri], (-nx, 0.0, 0.0), tuv, (0.0, 0.0))
    return {"Awning": m}


def make_bar(color):
    """Thanh hop don vi: x -0.5..0.5, ra ngoai 0..1, z 0..1 - keo theo ty le instance thanh nep, lam, dai, mai dua."""
    m = Mesh()
    slab(m, -0.5, 0.5, -1.0, 0.0, 0.0, 1.0, (color, 0.0))
    return {"Metal": m}


def make_facade_modules():
    out = {
        "Facade_Win3_Dark": {"Metal": window_trim(3, (METAL_DARK, 0.0))},
        "Facade_Win3_Silver": {"Metal": window_trim(3, (METAL_GALV, 0.0))},
        "Facade_Win6_Dark": {"Metal": window_trim(6, (METAL_DARK, 0.0))},
        "Facade_Win6_Silver": {"Metal": window_trim(6, (METAL_GALV, 0.0))},
        "Facade_Win7": {"Concrete": window_trim(7, (CONC_MID, 0.0))},
        "Facade_Bar_Dark": make_bar(METAL_DARK),
        "Facade_Bar_Silver": make_bar(METAL_GALV),
        "Facade_Bar_White": make_bar(METAL_WHITE),
        "Facade_AC": make_ac(),
        "Facade_Pipe": make_pipe(),
        "Facade_Vent": make_vent(),
        "Facade_Awning": make_awning(),
    }
    names = [n for n, _ in fd.MODULES]
    assert sorted(out) == sorted(names), "make_facade_modules phai khop facade_details.MODULES"
    return {n: out[n] for n in names}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("Tree_Keyaki", make_keyaki), ("Tree_Ginkgo", make_ginkgo), ("Tree_Maple", make_maple)):
        t = fn()
        write_glb(os.path.join(OUT, name + ".glb"), name, {"Bark": t.bark, "Leaves": t.leaves})
    write_glb(os.path.join(OUT, "Bus.glb"), "Bus", make_bus())
    write_glb(os.path.join(OUT, "RainCylinder.glb"), "RainCylinder", make_rain_cylinder())
    os.makedirs(OUT_FACADE, exist_ok=True)
    for name, meshes in make_facade_modules().items():
        write_glb(os.path.join(OUT_FACADE, name + ".glb"), name, meshes)


if __name__ == "__main__":
    main()
