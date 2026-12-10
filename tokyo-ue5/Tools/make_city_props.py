"""Sinh mo hinh do vat thanh pho BO TRON (glTF .glb) thay cho khoi lap phuong / tru co ban cua ATokyoCity.

  MapData/Props/City_Lamp.glb        cot den duong: chan de bo tron, than thon, canh tay cong, choa den hinh giot
  MapData/Props/City_Vending.glb     may ban nuoc: than bo goc, o kinh sang co 3 hang chai nhieu mau, nut bam, khay lay
  MapData/Props/City_PostBox.glb     hom thu tru tron mai vom, hai khe thu co mai che, bang trang cong theo than
  MapData/Props/City_Lantern.glb     den long do (chochin) co gan tre, nap den tren/duoi, moc treo (goc o tam den)
  MapData/Props/City_Torii.glb       cong torii: cot tron co de den, xa nuki, xa tren cong vut hai dau (sori)
  MapData/Props/City_Door.glb        cua kinh hai canh: khung nhom bo canh, tay day, tam chan
  MapData/Props/City_Sign.glb        hop den bien hieu bo goc: vien toi + mat sang (goc o chan cua, giong C++ cu)
  MapData/Props/City_StampStand.glb  ban dong dau go, cot, bang bo goc hai mat, con dau va hop muc
  MapData/Props/City_Hachiko.glb     tuong cho ngoi CACH DIEU (khong sao chep tac pham that) tren be da vat canh
  MapData/Props/City_Moyai.glb       tuong dau da kieu Moyai CACH DIEU tren be
  MapData/Props/City_Poster.glb      poster giay dan tuong 0,45 x 0,9 m (luoi 9 x 17 cho gio lay goc duoi), 2 mieng bang dinh
  MapData/Props/City_Noren.glb       rem vai noren 3 tam tren thanh tre truoc cua quan (luoi cho gio lay)

Hinh tron/cong that: be mat tron xoay (lathe), ong quet theo duong cong (sweep), hop bo goc deu (rounded box),
tuong dieu khac bang ham khoang cach (SDF) + surface nets (luoi muot, phap tuyen tu gradient). Phap tuyen muot,
khong con canh khoi kieu game cu.

Truc va slot giong make_props.py: x = truoc (huong yaw cua diem dat), y = trai, z = len, met; goc o chan / mat dat
(rieng City_Lantern: goc o tam den). Kich thuoc trung khoi cu trong TokyoCity.cpp nen va cham cu (an di) van khop.
  UV0 = met (vong quanh / doc be mat)
  UV1 = (AO 0..1 nuong san, t): t 0..1 tron Color -> Color2 cua vat lieu M_TokyoProp (pha mau theo chieu cao,
        theo phan); t >= 2: bang 8 mau nho trong vat lieu (chai nuoc), frac(t) = do sang.
Slot: Pole, Lamp, Glow, Body, Panel, Trim, Metal, Sample, Frame, Door, Sign, Wood, Bronze, Stone, Plinth, Tape (M_TokyoProp,
ATokyoCity gan mau tung slot bang ten slot); Poster (M_TokyoPoster), Cloth (M_TokyoCloth) do tokyo_import.py gan.
"""
import math
import os

import numpy as np

import make_props as mp

OUT = mp.OUT
EPS = 1e-9


# ------------------------------------------------------------------------------------------
# Luoi tham so (u, v): vi tri (nu, nv, 3) -> tam giac, phap tuyen muot, UV met
# ------------------------------------------------------------------------------------------

def _unit(a):
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.maximum(n, EPS)


def _tangent(P, axis, closed):
    """Tiep tuyen theo mot truc cua luoi. Hai diem trung nhau (net gap) -> lay mot phia, giu canh sac."""
    Q = np.moveaxis(P, axis, 0)
    n = Q.shape[0]
    if closed:
        U = Q[:-1]  # cot cuoi trung cot dau
        a = U - np.roll(U, 1, axis=0)
        b = np.roll(U, -1, axis=0) - U
        T = _unit(a) + _unit(b)
        T = np.concatenate([T, T[:1]], axis=0)
        return np.moveaxis(T, 0, axis)
    a = np.zeros_like(Q)
    b = np.zeros_like(Q)
    a[1:] = Q[1:] - Q[:-1]
    b[:-1] = Q[1:] - Q[:-1]
    la = np.linalg.norm(a, axis=-1, keepdims=True)
    lb = np.linalg.norm(b, axis=-1, keepdims=True)
    T = np.where(la > 1e-7, a / np.maximum(la, EPS), 0.0) + np.where(lb > 1e-7, b / np.maximum(lb, EPS), 0.0)
    ga = (la > 1e-7)[..., 0]
    gb = (lb > 1e-7)[..., 0]
    # o diem trung (net gap): dung mot phia theo thu tu hang de hai hang trung nhau co hai phap tuyen khac nhau
    for i in range(n):
        if i + 1 < n and not gb[i].any() and i > 0:
            T[i] = a[i]
        if i > 0 and not ga[i].any() and i + 1 < n:
            T[i] = b[i]
    del ga, gb
    return np.moveaxis(T, 0, axis)


def _arclen(P, axis):
    Q = np.moveaxis(P, axis, 0)
    d = np.linalg.norm(Q[1:] - Q[:-1], axis=-1)
    s = np.concatenate([np.zeros((1,) + d.shape[1:]), np.cumsum(d, axis=0)], axis=0)
    return np.moveaxis(s, 0, axis)


class Prop:
    """Gom luoi theo slot vat lieu -> make_props.write_glb."""

    def __init__(self, name):
        self.name = name
        self.meshes = {}

    def mesh(self, slot):
        if slot not in self.meshes:
            self.meshes[slot] = mp.Mesh()
        return self.meshes[slot]

    def emit(self, slot, P, N, UV, UV1, tris):
        """P, N (k,3) theo truc script; UV, UV1 (k,2); tris (t,3) chi so cuc bo."""
        m = self.mesh(slot)
        base = len(m.pos)
        m.pos.extend((float(p[0]), float(p[2]), float(-p[1])) for p in P)
        m.nrm.extend((float(n[0]), float(n[2]), float(-n[1])) for n in N)
        m.uv.extend((float(a), float(b)) for a, b in UV)
        m.uv1.extend((float(a), float(b)) for a, b in UV1)
        T = np.asarray(tris, dtype=np.int64).reshape(-1, 3)
        if len(T):
            # bo tam giac suy bien (vong ban kinh 0 o dinh mat tron xoay / nap): khong anh huong hinh dang
            Pa = np.asarray(P, dtype=np.float64)
            area = np.linalg.norm(np.cross(Pa[T[:, 1]] - Pa[T[:, 0]], Pa[T[:, 2]] - Pa[T[:, 0]]), axis=1)
            T = T[area > 1e-10]
        m.idx.extend(int(i) + base for i in T.reshape(-1))

    def grid(self, slot, P, closed_u=False, ao=None, tint=0.0, N=None, slot_fn=None, flip=False):
        """P (nu, nv, 3). Mat ngoai: cross(dP/du, dP/dv). slot_fn(i, j) -> slot cua o (i, j) (tuy chon)."""
        P = np.asarray(P, dtype=np.float64)
        nu, nv = P.shape[:2]
        if N is None:
            Tu = _tangent(P, 0, closed_u)
            Tv = _tangent(P, 1, False)
            N = np.cross(Tu, Tv)
            if flip:
                N = -N
            bad = np.linalg.norm(N, axis=-1) < 1e-8
            if bad.any():
                # diem cuc (hang suy bien): trung binh phap tuyen hang ben canh
                for j in range(nv):
                    if bad[:, j].all():
                        jj = j + 1 if j + 1 < nv else j - 1
                        avg = _unit(N[:, jj]).mean(axis=0)
                        N[:, j] = avg
                    elif bad[:, j].any():
                        N[bad[:, j], j] = _unit(N[~bad[:, j], j]).mean(axis=0)
            N = _unit(N)
        UV = np.stack([_arclen(P, 0), _arclen(P, 1)], axis=-1)
        AO = ao(P, N) if callable(ao) else np.full((nu, nv), 1.0 if ao is None else float(ao))
        TT = tint(P) if callable(tint) else np.full((nu, nv), float(tint))
        UV1 = np.stack([np.clip(AO, 0.0, 1.0), TT], axis=-1)
        ids = np.arange(nu * nv).reshape(nu, nv)
        quads = {}
        for i in range(nu - 1):
            for j in range(nv - 1):
                s = slot_fn(i, j) if slot_fn else slot
                if s is None:
                    continue
                a, b, c, d = ids[i, j], ids[i + 1, j], ids[i, j + 1], ids[i + 1, j + 1]
                q = quads.setdefault(s, [])
                if flip:
                    q.extend(((a, c, b), (b, c, d)))
                else:
                    q.extend(((a, b, c), (b, d, c)))
        Pf, Nf, UVf, UV1f = P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), UV1.reshape(-1, 2)
        for s, tris in quads.items():
            tris = np.asarray(tris)
            used = np.unique(tris)
            remap = -np.ones(nu * nv, dtype=np.int64)
            remap[used] = np.arange(len(used))
            self.emit(s, Pf[used], Nf[used], UVf[used], UV1f[used], remap[tris])

    def write(self):
        path = os.path.join(OUT, self.name + ".glb")
        mp.write_glb(path, self.name, self.meshes)
        return path


# ------------------------------------------------------------------------------------------
# Hinh co ban
# ------------------------------------------------------------------------------------------

def lathe(prop, slot, prof, sides=24, c=(0.0, 0.0), a0=0.0, a1=2 * math.pi, ao=None, tint=0.0, slot_fn=None):
    """Mat tron xoay quanh truc z qua c. prof: [(r, z)] tu duoi len; lap lai mot diem de co canh sac."""
    closed = abs(a1 - a0 - 2 * math.pi) < 1e-6
    A = np.linspace(a0, a1, sides + 1)
    pr = np.asarray(prof, dtype=np.float64)
    P = np.zeros((sides + 1, len(pr), 3))
    P[..., 0] = c[0] + np.cos(A)[:, None] * pr[None, :, 0]
    P[..., 1] = c[1] + np.sin(A)[:, None] * pr[None, :, 0]
    P[..., 2] = pr[None, :, 1]
    prop.grid(slot, P, closed_u=closed, ao=ao, tint=tint, slot_fn=slot_fn)


def frames(pts):
    """Khung truot song song (parallel transport) doc duong cong."""
    pts = np.asarray(pts, dtype=np.float64)
    T = _tangent(pts[:, None, :], 0, False)[:, 0]
    T = _unit(T)
    ref = np.array([0.0, 0.0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    Nn = [_unit(np.cross(np.cross(T[0], ref), T[0]))]
    for k in range(1, len(pts)):
        v = Nn[-1] - np.dot(Nn[-1], T[k]) * T[k]
        Nn.append(_unit(v))
    Nn = np.asarray(Nn)
    B = np.cross(T, Nn)
    return T, Nn, B


def sweep(prop, slot, pts, radius, sides=12, cap0=True, cap1=True, ao=None, tint=0.0, section=None):
    """Ong quet theo duong cong pts; radius: so hoac ham t(0..1) -> r. Hai dau bo tron (nua cau)."""
    pts = np.asarray(pts, dtype=np.float64)
    T, Nn, B = frames(pts)
    n = len(pts)
    rr = np.array([radius(k / (n - 1)) if callable(radius) else radius for k in range(n)], dtype=np.float64)
    rows_p, rows_r, rows_T, rows_N, rows_B = [], [], [], [], []
    caps = 4

    def push(p, r, t, nn, bb):
        rows_p.append(p)
        rows_r.append(r)
        rows_T.append(t)
        rows_N.append(nn)
        rows_B.append(bb)

    if cap0:
        for k in range(caps, 0, -1):
            ph = (math.pi / 2) * k / caps
            push(pts[0] - T[0] * rr[0] * math.sin(ph), rr[0] * math.cos(ph), T[0], Nn[0], B[0])
    for k in range(n):
        push(pts[k], rr[k], T[k], Nn[k], B[k])
    if cap1:
        for k in range(1, caps + 1):
            ph = (math.pi / 2) * k / caps
            push(pts[-1] + T[-1] * rr[-1] * math.sin(ph), rr[-1] * math.cos(ph), T[-1], Nn[-1], B[-1])
    A = np.linspace(0, 2 * math.pi, sides + 1)
    m = len(rows_p)
    P = np.zeros((sides + 1, m, 3))
    for j in range(m):
        if section:
            sx, sy = section(A)
        else:
            sx, sy = np.cos(A), np.sin(A)
        P[:, j] = rows_p[j][None] + rows_r[j] * (sx[:, None] * rows_N[j][None] + sy[:, None] * rows_B[j][None])
    # u = vong quanh, v = doc ong: cross(dP/du, dP/dv) = cross(e_a, T) -> huong ra ngoai
    prop.grid(slot, P, closed_u=True, ao=ao, tint=tint)


def rbox(prop, slot, c, half, r, segs=3, ao=None, tint=0.0, flat=0.35, faces="xXyYzZ"):
    """Hop bo tron deu ban kinh r (tam c, nua kich thuoc half). Phap tuyen chinh xac tren goc bo."""
    c = np.asarray(c, dtype=np.float64)
    H = np.asarray(half, dtype=np.float64)
    r = float(min(r, *(H * 0.999)))
    inner = H - r

    def coords(h, inn):
        ph = np.linspace(0.0, math.pi / 4, segs + 1)
        edge = inn + r * np.tan(ph)  # inn .. h
        nflat = max(1, int(math.ceil(2 * inn / flat)))
        mid = np.linspace(-inn, inn, nflat + 1)
        return np.concatenate([-edge[::-1], mid[1:-1], edge])

    C = [coords(H[k], inner[k]) for k in range(3)]
    spec = {"x": (0, -1), "X": (0, 1), "y": (1, -1), "Y": (1, 1), "z": (2, -1), "Z": (2, 1)}
    for f in faces:
        ax, sg = spec[f]
        i, j = [k for k in range(3) if k != ax]
        U, V = np.meshgrid(C[i], C[j], indexing="ij")
        Q = np.zeros(U.shape + (3,))
        Q[..., ax] = sg * H[ax]
        Q[..., i] = U
        Q[..., j] = V
        cl = np.clip(Q, -inner, inner)
        d = Q - cl
        ln = np.linalg.norm(d, axis=-1, keepdims=True)
        N = np.where(ln > 1e-9, d / np.maximum(ln, EPS), 0.0)
        face_n = np.zeros(3)
        face_n[ax] = sg
        N = np.where(ln > 1e-9, N, face_n)
        Pp = c + cl + N * r
        # chieu quay: (dP/du x dP/dv) . n phai duong
        du = Pp[1, 0] - Pp[0, 0]
        dv = Pp[0, 1] - Pp[0, 0]
        flip = np.dot(np.cross(du, dv), face_n) < 0
        prop.grid(slot, Pp, ao=ao, tint=tint, N=N, flip=flip)


def ellipse_section(a, b, n=4.0):
    """Mat cat sieu elip (n = 2: elip, n lon: chu nhat bo goc)."""
    def f(A):
        cs, sn = np.cos(A), np.sin(A)
        return (a * np.sign(cs) * np.abs(cs) ** (2 / n), b * np.sign(sn) * np.abs(sn) ** (2 / n))
    return f


def beam_y(prop, slot, y0, y1, zfun, a, b, n=4.0, nu=24, sides=24, ao=None, tint=0.0, x=0.0):
    """Xa ngang doc truc y, mat cat sieu elip (nua day a theo x, nua cao b theo z), tam z = zfun(y); hai dau phang."""
    ys = np.linspace(y0, y1, nu)
    A = np.linspace(0, 2 * math.pi, sides + 1)
    sx, sz = ellipse_section(a, b, n)(A)
    rows = []
    scales = [0.0, 0.6, 1.0, 1.0] + [1.0] * (nu - 2) + [1.0, 1.0, 0.6, 0.0]
    yy = [ys[0]] * 4 + list(ys[1:-1]) + [ys[-1]] * 4
    for y, s in zip(yy, scales):
        rows.append((y, s))
    P = np.zeros((sides + 1, len(rows), 3))
    for j, (y, s) in enumerate(rows):
        P[:, j, 0] = x + sx * s
        P[:, j, 1] = y
        P[:, j, 2] = zfun(y) + sz * s
    # u = vong quanh (x -> z), v = doc +y: cross(e_a, e_y) huong vao trong -> dao chieu
    prop.grid(slot, P, closed_u=True, ao=ao, tint=tint, flip=True)


# ------------------------------------------------------------------------------------------
# SDF + surface nets (tuong)
# ------------------------------------------------------------------------------------------

def sd_ellipsoid(p, c, r):
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, EPS)


def sd_round_cone(p, a, b, r1, r2):
    """Doan thon tron dau (capsule hai ban kinh)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    pa = p - a
    h = np.clip((pa @ ba) / np.dot(ba, ba), 0.0, 1.0)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - (r1 + (r2 - r1) * h)


def sd_round_box(p, c, half, r):
    q = np.abs(p - c) - (np.asarray(half) - r)
    return np.linalg.norm(np.maximum(q, 0.0), axis=-1) + np.minimum(np.max(q, axis=-1), 0.0) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def surface_nets(f, lo, hi, h):
    """Luoi muot tu ham khoang cach f (am = ben trong). Tra ve (P, N, quads)."""
    xs = [np.arange(lo[k], hi[k] + h * 0.5, h) for k in range(3)]
    X, Y, Z = np.meshgrid(*xs, indexing="ij")
    G = np.stack([X, Y, Z], axis=-1)
    V = f(G)
    nx, ny, nz = V.shape
    inside = V < 0
    # dinh moi o = trung binh diem cat tren 12 canh
    acc = np.zeros((nx - 1, ny - 1, nz - 1, 3))
    cnt = np.zeros((nx - 1, ny - 1, nz - 1))
    corners = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
    sl = lambda o: (slice(o[0], nx - 1 + o[0]), slice(o[1], ny - 1 + o[1]), slice(o[2], nz - 1 + o[2]))
    for e0, e1 in edges:
        v0, v1 = V[sl(corners[e0])], V[sl(corners[e1])]
        p0, p1 = G[sl(corners[e0])], G[sl(corners[e1])]
        m = (v0 < 0) != (v1 < 0)
        t = np.where(m, v0 / np.where(m, v0 - v1, 1.0), 0.0)
        acc += np.where(m[..., None], p0 + (p1 - p0) * t[..., None], 0.0)
        cnt += m
    has = cnt > 0
    vid = -np.ones(cnt.shape, dtype=np.int64)
    vid[has] = np.arange(int(has.sum()))
    P = acc[has] / cnt[has][:, None]
    quads = []
    # canh theo truc a: (i,j,k)->(i+1,j,k) co doi dau; 4 o quanh canh
    for ax in range(3):
        o = [0, 0, 0]
        o[ax] = 1
        b1, b2 = [(1, 2), (2, 0), (0, 1)][ax]
        a0 = inside[: nx - o[0], : ny - o[1], : nz - o[2]]
        a1 = inside[o[0]:, o[1]:, o[2]:]
        m = a0 != a1
        idx = np.argwhere(m)
        for (i, j, k) in idx:
            base = [i, j, k]
            cells = []
            ok = True
            for d1, d2 in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
                cc = list(base)
                cc[b1] += d1
                cc[b2] += d2
                if min(cc) < 0 or cc[0] >= nx - 1 or cc[1] >= ny - 1 or cc[2] >= nz - 1:
                    ok = False
                    break
                vv = vid[cc[0], cc[1], cc[2]]
                if vv < 0:
                    ok = False
                    break
                cells.append(vv)
            if not ok:
                continue
            if a0[i, j, k]:  # ben trong o dau thap -> phap tuyen +truc
                quads.append(cells)
            else:
                quads.append(cells[::-1])
    quads = np.asarray(quads, dtype=np.int64)
    # day dinh ve dung mat (2 buoc Newton) va phap tuyen tu gradient
    def grad(Q):
        e = h * 0.25
        g = np.zeros_like(Q)
        for k in range(3):
            d = np.zeros(3)
            d[k] = e
            g[:, k] = (f(Q + d) - f(Q - d)) / (2 * e)
        return g
    for _ in range(2):
        g = grad(P)
        P = P - (f(P) / np.maximum(np.sum(g * g, axis=1), EPS))[:, None] * g
    N = _unit(grad(P))
    return P, N, quads


def sdf_ao(f, P, N, step=0.035, k=0.9):
    occ = np.zeros(len(P))
    w = 1.0
    for i in range(1, 6):
        d = step * i
        occ += w * np.maximum(d - f(P + N * d), 0.0) / d
        w *= 0.5
    return np.clip(1.0 - k * occ, 0.0, 1.0)


def emit_sdf(prop, slot_of, f, lo, hi, h, tint=0.0, ao_k=0.9, ground_z=None):
    P, N, Q = surface_nets(f, lo, hi, h)
    ao = sdf_ao(f, P, N, k=ao_k)
    if ground_z is not None:
        ao *= 0.6 + 0.4 * np.clip((P[:, 2] - ground_z) / 0.25, 0.0, 1.0)
    T = tint(P) if callable(tint) else np.full(len(P), float(tint))
    UV = np.stack([P[:, 0] + P[:, 1], P[:, 2]], axis=1)
    UV1 = np.stack([ao, T], axis=1)
    tris = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]], axis=0)
    slots = slot_of(P[tris].mean(axis=1)) if callable(slot_of) else np.array([slot_of] * len(tris))
    for s in np.unique(slots):
        t = tris[slots == s]
        used = np.unique(t)
        remap = -np.ones(len(P), dtype=np.int64)
        remap[used] = np.arange(len(used))
        prop.emit(str(s), P[used], N[used], UV[used], UV1[used], remap[t])


# ------------------------------------------------------------------------------------------
# AO / pha mau chung
# ------------------------------------------------------------------------------------------

def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def ground_ao(z0=0.0, span=0.35, lo=0.55):
    """Toi dan khi gan mat dat (tiep xuc), tinh theo z cua dinh."""
    return lambda P, N: lo + (1 - lo) * smooth01((P[..., 2] - z0) / span)


def height_tint(z0, z1):
    return lambda P: smooth01((P[..., 2] - z0) / (z1 - z0))


# ------------------------------------------------------------------------------------------
# 1. Cot den duong (thay tru 14 cm + hop tay + hop dau den)
# ------------------------------------------------------------------------------------------

def make_lamp():
    p = Prop("City_Lamp")
    gao = ground_ao(0.0, 0.5, 0.5)
    tint = height_tint(0.0, 6.0)
    prof = [(0.0, 0.0), (0.155, 0.0), (0.155, 0.0), (0.158, 0.02), (0.15, 0.045), (0.13, 0.065), (0.112, 0.085), (0.108, 0.10),
            (0.104, 0.55), (0.100, 0.96), (0.100, 0.96), (0.112, 0.975), (0.114, 1.0), (0.108, 1.025), (0.086, 1.05), (0.077, 1.08),
            (0.074, 2.0), (0.066, 3.6), (0.058, 5.2), (0.055, 5.52), (0.062, 5.55), (0.062, 5.58), (0.050, 5.61), (0.030, 5.635), (0.0, 5.645)]
    lathe(p, "Pole", prof, sides=20, ao=gao, tint=tint)
    # vong trang tri giua than (bang mau sang hon)
    lathe(p, "Lamp", [(0.074, 2.38), (0.081, 2.39), (0.083, 2.42), (0.081, 2.45), (0.074, 2.46)], sides=20, ao=0.85, tint=0.3)
    # canh tay cong (co thien nga) tu than ra phia duong
    ctrl = np.array([(0.0, 0.0, 5.30), (0.0, 0.0, 5.95), (0.34, 0.0, 6.06), (1.02, 0.0, 5.93)])
    t = np.linspace(0, 1, 22)[:, None]
    bez = ((1 - t) ** 3) * ctrl[0] + 3 * ((1 - t) ** 2) * t * ctrl[1] + 3 * (1 - t) * t * t * ctrl[2] + t ** 3 * ctrl[3]
    sweep(p, "Pole", bez, lambda s: 0.045 - 0.012 * s, sides=12, cap0=False, cap1=True, ao=0.95, tint=0.95)
    # choa den hinh giot: vo tren (Lamp), mat duoi phat sang (Glow)
    L, x0, zc = 0.66, 0.90, 5.86
    nu, nv = 20, 24
    U = np.linspace(0, 1, nu)
    A = np.linspace(0, 2 * math.pi, nv + 1)
    P = np.zeros((nu, nv + 1, 3))
    for i, u in enumerate(U):
        x = x0 + L * u
        prof_w = 0.15 * (np.sin(math.pi * u) ** 0.55) * (1.0 - 0.25 * u)
        prof_h = 0.085 * (np.sin(math.pi * u) ** 0.5) * (1.0 - 0.15 * u)
        cs, sn = np.cos(A), np.sin(A)
        P[i, :, 0] = x
        P[i, :, 1] = prof_w * cs
        P[i, :, 2] = zc + 0.01 * (1 - u) + np.where(sn > 0, prof_h * sn, prof_h * 0.42 * sn)

    def head_slot(i, j):
        a = (A[j] + A[j + 1]) * 0.5
        return "Glow" if (math.sin(a) < -0.55 and 2 <= i <= nu - 4) else "Lamp"

    # u doc chieu dai (+x), v quanh truc x tu +y len +z: cross(e_x, e_a) huong ra ngoai
    p.grid("Lamp", P, ao=lambda P_, N_: 0.75 + 0.25 * np.clip(N_[..., 2] + 0.6, 0, 1), tint=0.15, slot_fn=head_slot)
    # mu nhom tren dinh canh tay (noi tay vao choa)
    lathe(p, "Lamp", [(0.0, 5.985), (0.03, 5.985), (0.046, 5.97), (0.05, 5.94), (0.046, 5.91), (0.0, 5.905)], sides=16,
          c=(0.93, 0.0), ao=0.9, tint=0.4)
    return p


# ------------------------------------------------------------------------------------------
# 2. May ban nuoc (than 72 x 100 x 182 cm)
# ------------------------------------------------------------------------------------------

def make_vending():
    p = Prop("City_Vending")
    gao = ground_ao(0.0, 0.4, 0.45)
    rbox(p, "Body", (0.0, 0.0, 0.93), (0.35, 0.50, 0.87), 0.045, ao=gao, tint=height_tint(0.0, 1.8))
    rbox(p, "Trim", (0.0, 0.0, 0.035), (0.345, 0.495, 0.035), 0.012, ao=0.5, tint=0.0)  # chan de
    rbox(p, "Panel", (0.345, 0.0, 1.70), (0.03, 0.47, 0.085), 0.025, ao=0.95, tint=height_tint(1.6, 1.8))  # dai dau may
    # o trung bay: nen sang + khung toi bo tron
    y0, y1, z0, z1 = -0.44, 0.27, 0.97, 1.60
    rbox(p, "Glow", (0.352, (y0 + y1) / 2, (z0 + z1) / 2), (0.006, (y1 - y0) / 2, (z1 - z0) / 2), 0.004, ao=0.9, tint=0.0, faces="X")
    fr = 0.022
    for (cy, cz, hy, hz) in (((y0 + y1) / 2, z1 + fr, (y1 - y0) / 2 + 2 * fr, fr), ((y0 + y1) / 2, z0 - fr, (y1 - y0) / 2 + 2 * fr, fr),
                             (y0 - fr, (z0 + z1) / 2, fr, (z1 - z0) / 2), (y1 + fr, (z0 + z1) / 2, fr, (z1 - z0) / 2)):
        rbox(p, "Trim", (0.365, cy, cz), (0.022, hy, hz), 0.012, ao=0.8, segs=2)
    # 3 hang chai/lon nhieu mau tren ke, moi chai mot nut bam sang
    cols = 7
    for row, zr in enumerate((1.005, 1.215, 1.425)):
        rbox(p, "Trim", (0.372, (y0 + y1) / 2, zr - 0.008), (0.016, (y1 - y0) / 2 - 0.01, 0.008), 0.004, ao=0.7, segs=1)
        for k in range(cols):
            cy = y0 + (y1 - y0) * (k + 0.5) / cols
            pal = 2.0 + float((k * 3 + row * 5) % 8) + 0.5 * ((k + row) % 2)
            if (k + row) % 3 == 0:  # lon nhom
                prof = [(0.0, zr), (0.024, zr), (0.026, zr + 0.008), (0.026, zr + 0.105), (0.02, zr + 0.118), (0.0, zr + 0.12)]
            else:  # chai nhua
                prof = [(0.0, zr), (0.024, zr), (0.027, zr + 0.01), (0.027, zr + 0.085), (0.02, zr + 0.12), (0.011, zr + 0.14),
                        (0.011, zr + 0.155), (0.0, zr + 0.157)]
            lathe(p, "Sample", prof, sides=8, c=(0.385, cy), ao=0.9, tint=pal)
            rbox(p, "Glow", (0.388, cy, zr - 0.026), (0.006, 0.014, 0.008), 0.004, ao=1.0, segs=1, faces="XyYzZ")
    # bang tien kim loai ben phai: khe xu, khe tien giay, man so
    rbox(p, "Metal", (0.358, 0.385, 1.20), (0.012, 0.07, 0.20), 0.01, ao=0.85, tint=0.5, segs=2)
    rbox(p, "Trim", (0.372, 0.385, 1.30), (0.006, 0.03, 0.006), 0.003, ao=0.6, segs=1)
    rbox(p, "Trim", (0.372, 0.385, 1.18), (0.006, 0.045, 0.01), 0.004, ao=0.6, segs=1)
    rbox(p, "Glow", (0.372, 0.385, 1.08), (0.005, 0.04, 0.018), 0.004, ao=0.9, segs=1, faces="XyYzZ")
    # khay lay hang: hoc toi + nap lat
    rbox(p, "Trim", (0.352, -0.09, 0.24), (0.012, 0.33, 0.11), 0.03, ao=0.35, segs=2)
    rbox(p, "Panel", (0.362, -0.09, 0.25), (0.008, 0.30, 0.075), 0.02, ao=0.7, tint=0.2, segs=2)
    rbox(p, "Metal", (0.372, -0.09, 0.29), (0.008, 0.12, 0.012), 0.008, ao=0.8, tint=0.6, segs=2)
    # tam quang cao/ sticker mat duoi (khoi mau phu, khong chu)
    rbox(p, "Panel", (0.352, -0.09, 0.66), (0.006, 0.40, 0.17), 0.02, ao=0.9, tint=height_tint(0.5, 0.85), faces="XyYzZ")
    return p


# ------------------------------------------------------------------------------------------
# 3. Hom thu (tru 55 cm, cao ~1,3 m)
# ------------------------------------------------------------------------------------------

def make_postbox():
    p = Prop("City_PostBox")
    lathe(p, "Trim", [(0.0, 0.0), (0.30, 0.0), (0.30, 0.0), (0.302, 0.03), (0.29, 0.055), (0.268, 0.065)], sides=36, ao=0.5)
    prof = [(0.268, 0.065), (0.274, 0.20), (0.276, 0.62), (0.272, 1.10), (0.272, 1.10), (0.30, 1.115), (0.305, 1.14), (0.30, 1.165),
            (0.285, 1.19), (0.25, 1.225), (0.19, 1.26), (0.11, 1.285), (0.0, 1.295)]
    lathe(p, "Body", prof, sides=40, ao=ground_ao(0.06, 0.35, 0.5), tint=height_tint(0.1, 1.3))
    # hai khe thu (cong theo than) co mai che
    for ang in (-0.42, 0.42):
        lathe(p, "Trim", [(0.272, 0.93), (0.279, 0.932), (0.279, 0.968), (0.272, 0.97)], sides=6, a0=ang - 0.33, a1=ang + 0.33, ao=0.4)
        lathe(p, "Body", [(0.272, 0.975), (0.30, 0.985), (0.305, 1.0), (0.296, 1.012), (0.272, 1.016)], sides=8, a0=ang - 0.36,
              a1=ang + 0.36, ao=0.85, tint=0.85)
    # bang trang (gio lay thu) cong theo than
    lathe(p, "Panel", [(0.274, 0.70), (0.281, 0.703), (0.282, 0.71), (0.282, 0.85), (0.281, 0.857), (0.274, 0.86)], sides=10,
          a0=-0.48, a1=0.48, ao=0.95, tint=0.0)
    return p


# ------------------------------------------------------------------------------------------
# 4. Den long do (chochin) - goc o tam den, cao 62 cm, rong 42 cm
# ------------------------------------------------------------------------------------------

def make_lantern():
    p = Prop("City_Lantern")
    zs = np.linspace(-0.255, 0.255, 37)
    prof = []
    for z in zs:
        e = math.sqrt(max(0.0, 1.0 - (z / 0.30) ** 2)) ** 0.75
        rib = 1.0 - 0.018 * (0.5 + 0.5 * math.cos(z * 2 * math.pi / 0.0283))
        prof.append((0.205 * e * rib + 0.004, z))
    lathe(p, "Glow", prof, sides=18, ao=lambda P, N: 0.8 + 0.2 * np.cos(P[..., 2] / 0.3 * 1.4), tint=lambda P: smooth01(0.5 - P[..., 2] / 0.5))
    cap = [(0.0, 0.30), (0.10, 0.30), (0.112, 0.29), (0.112, 0.25), (0.09, 0.235), (0.09, 0.235)]
    lathe(p, "Trim", cap, sides=18, ao=0.8)
    lathe(p, "Trim", [(0.09, -0.235), (0.09, -0.235), (0.112, -0.25), (0.112, -0.29), (0.10, -0.30), (0.0, -0.30)], sides=18, ao=0.8)
    sweep(p, "Trim", [(0.0, 0.0, 0.30), (0.0, 0.0, 0.40), (0.0, 0.03, 0.44)], 0.006, sides=6)
    return p


# ------------------------------------------------------------------------------------------
# 5. Cong torii (goc o giua chan cong, cot o y = +-1,7 m)
# ------------------------------------------------------------------------------------------

def make_torii():
    p = Prop("City_Torii")
    gao = ground_ao(0.0, 0.6, 0.5)
    for cy in (-1.70, 1.70):
        lathe(p, "Trim", [(0.0, 0.0), (0.215, 0.0), (0.215, 0.0), (0.218, 0.03), (0.212, 0.25), (0.20, 0.30), (0.17, 0.32), (0.165, 0.33)],
              sides=28, c=(0.0, cy), ao=gao)
        lathe(p, "Body", [(0.165, 0.33), (0.165, 0.33), (0.168, 0.34), (0.165, 1.5), (0.155, 4.20), (0.155, 4.20), (0.0, 4.21)], sides=28,
              c=(0.0, cy), ao=ground_ao(0.25, 0.6, 0.6), tint=height_tint(0.3, 4.3))
    beam_y(p, "Body", -2.06, 2.06, lambda y: 3.60, 0.10, 0.125, n=5, nu=12, ao=0.85, tint=0.6)
    rbox(p, "Body", (0.0, 0.0, 3.93), (0.085, 0.13, 0.21), 0.03, ao=0.8, tint=0.7)  # gakuzuka
    sori = lambda k, w: (lambda y: k * (abs(y) / w) ** 2.4)
    s1 = sori(0.10, 2.45)
    beam_y(p, "Body", -2.45, 2.45, lambda y: 4.22 + s1(y), 0.16, 0.10, n=5, nu=28, ao=0.9, tint=0.85)
    s2 = sori(0.17, 2.68)
    beam_y(p, "Trim", -2.68, 2.68, lambda y: 4.40 + s2(y), 0.22, 0.085, n=4.5, nu=32, ao=0.95)
    return p


# ------------------------------------------------------------------------------------------
# 6. Cua kinh hai canh + 7. hop den bien hieu (goc o chan cua, mat cua huong +x)
# ------------------------------------------------------------------------------------------

def make_door():
    p = Prop("City_Door")
    fr = ground_ao(0.0, 0.3, 0.6)
    rbox(p, "Frame", (0.05, 0.0, 2.36), (0.05, 0.65, 0.06), 0.02, ao=0.9, tint=0.7, segs=2, flat=1.5)
    for sy in (-1, 1):
        rbox(p, "Frame", (0.05, sy * 0.60, 1.17), (0.05, 0.05, 1.17), 0.02, ao=fr, tint=height_tint(0, 2.4), segs=2, flat=0.6)
    rbox(p, "Trim", (0.05, 0.0, 0.012), (0.07, 0.62, 0.012), 0.008, ao=0.6, segs=1, flat=2.0)
    for sy in (-1, 1):
        cy = sy * 0.2775
        rbox(p, "Door", (0.035, cy, 1.155), (0.008, 0.262, 1.135), 0.004, ao=0.95, faces="xX", segs=1, flat=0.6)
        for (dy, dz, hy, hz) in ((0.0, 2.275, 0.2775, 0.025), (0.0, 0.11, 0.2775, 0.09), (-0.2525, 1.155, 0.025, 1.12),
                                 (0.2525, 1.155, 0.025, 1.12)):
            rbox(p, "Frame", (0.035, cy + dy, dz), (0.022, hy, hz), 0.01, ao=0.9 if dz > 0.5 else 0.7, segs=2, tint=0.4, flat=0.8)
        # tay day ngang bo tron
        ys = np.linspace(cy - sy * 0.04, cy - sy * 0.22, 6)
        pts = [(0.095, y, 1.02) for y in ys]
        sweep(p, "Metal", pts, 0.014, sides=10)
        for y in (ys[0], ys[-1]):
            sweep(p, "Metal", [(0.055, y, 1.02), (0.095, y, 1.02)], 0.009, sides=8, cap0=False)
    return p


def make_sign():
    p = Prop("City_Sign")
    rbox(p, "Trim", (0.13, 0.0, 2.85), (0.11, 0.86, 0.245), 0.06, ao=0.85, tint=0.3)
    rbox(p, "Sign", (0.245, 0.0, 2.85), (0.012, 0.80, 0.20), 0.03, ao=1.0, tint=height_tint(2.66, 3.04), faces="XyYzZ")
    for sy in (-1, 1):  # gia do
        sweep(p, "Trim", [(0.0, sy * 0.55, 3.0), (0.06, sy * 0.55, 3.0)], 0.015, sides=8, cap0=False)
    return p


# ------------------------------------------------------------------------------------------
# 8. Ban dong dau (ban 60 x 70 x 90 cm, cot + bang phia sau)
# ------------------------------------------------------------------------------------------

def make_stamp_stand():
    p = Prop("City_StampStand")
    rbox(p, "Wood", (0.0, 0.0, 0.46), (0.29, 0.34, 0.42), 0.035, ao=ground_ao(0.04, 0.3, 0.55), tint=height_tint(0.0, 0.9))
    rbox(p, "Trim", (0.0, 0.0, 0.02), (0.28, 0.33, 0.02), 0.01, ao=0.5)
    rbox(p, "Wood", (0.0, 0.0, 0.895), (0.32, 0.37, 0.018), 0.012, ao=0.95, tint=1.0, segs=2)
    # tam ngan ngang trang tri mat ban
    for zz in (0.36, 0.62):
        rbox(p, "Trim", (0.29, 0.0, zz), (0.006, 0.30, 0.006), 0.004, ao=0.8, segs=1)
    lathe(p, "Pole", [(0.0, 0.91), (0.05, 0.91), (0.05, 0.91), (0.05, 0.93), (0.042, 0.95), (0.04, 2.0), (0.04, 2.0), (0.0, 2.0)],
          sides=16, c=(-0.22, 0.0), ao=0.85, tint=height_tint(0.9, 2.0))
    rbox(p, "Trim", (-0.22, 0.0, 2.30), (0.035, 0.42, 0.29), 0.04, ao=0.9, tint=0.2)
    rbox(p, "Glow", (-0.183, 0.0, 2.30), (0.006, 0.375, 0.245), 0.025, ao=1.0, tint=height_tint(2.06, 2.55), faces="XyYzZ")
    rbox(p, "Glow", (-0.257, 0.0, 2.30), (0.006, 0.375, 0.245), 0.025, ao=1.0, tint=height_tint(2.06, 2.55), faces="xyYzZ")
    # con dau go + hop muc
    lathe(p, "Trim", [(0.0, 0.913), (0.034, 0.913), (0.036, 0.93), (0.03, 0.94), (0.016, 0.95), (0.016, 0.95)], sides=14, c=(0.08, 0.15), ao=0.7)
    lathe(p, "Wood", [(0.016, 0.95), (0.016, 0.95), (0.019, 1.0), (0.024, 1.02), (0.026, 1.035), (0.02, 1.05), (0.0, 1.055)], sides=14,
          c=(0.08, 0.15), ao=0.9, tint=1.0)
    rbox(p, "Trim", (0.08, -0.12, 0.925), (0.06, 0.045, 0.014), 0.01, ao=0.7, segs=2)
    return p


# ------------------------------------------------------------------------------------------
# 9. Tuong cho ngoi cach dieu tren be da (goc o chan be; cho nhin huong +x)
# ------------------------------------------------------------------------------------------

def make_hachiko():
    p = Prop("City_Hachiko")
    z0 = 1.40
    rbox(p, "Stone", (0.0, 0.0, 0.10), (0.90, 0.60, 0.10), 0.03, ao=ground_ao(0.0, 0.2, 0.5), tint=0.0)
    rbox(p, "Stone", (0.0, 0.0, 0.79), (0.82, 0.53, 0.59), 0.05, ao=ground_ao(0.15, 0.5, 0.65), tint=height_tint(0.2, 1.4))
    rbox(p, "Stone", (0.0, 0.0, z0 - 0.025), (0.87, 0.58, 0.025), 0.012, ao=0.95, tint=1.0, segs=2)

    def dog(Pp):
        q = Pp - np.array([0.0, 0.0, z0])
        qm = q.copy()
        qm[..., 1] = np.abs(q[..., 1])  # doi xung trai/phai
        d = sd_ellipsoid(q, np.array([-0.20, 0.0, 0.23]), np.array([0.30, 0.235, 0.245]))
        d = smin(d, sd_round_cone(q, (-0.16, 0.0, 0.26), (0.12, 0.0, 0.52), 0.19, 0.15), 0.08)
        d = smin(d, sd_ellipsoid(q, np.array([0.15, 0.0, 0.47]), np.array([0.15, 0.145, 0.22])), 0.07)
        d = smin(d, sd_round_cone(q, (0.15, 0.0, 0.58), (0.27, 0.0, 0.83), 0.115, 0.10), 0.07)
        d = smin(d, sd_ellipsoid(q, np.array([0.32, 0.0, 0.93]), np.array([0.155, 0.135, 0.135])), 0.06)
        d = smin(d, sd_round_cone(q, (0.38, 0.0, 0.895), (0.545, 0.0, 0.855), 0.082, 0.052), 0.05)
        d = smin(d, sd_ellipsoid(q, np.array([0.565, 0.0, 0.862]), np.array([0.032, 0.036, 0.028])), 0.015)
        d = smin(d, sd_round_cone(qm, (0.28, 0.085, 1.00), (0.255, 0.115, 1.16), 0.05, 0.012), 0.03)
        d = smin(d, sd_round_cone(qm, (0.22, 0.09, 0.44), (0.31, 0.10, 0.06), 0.058, 0.05), 0.05)
        d = smin(d, sd_ellipsoid(qm, np.array([0.345, 0.10, 0.035]), np.array([0.085, 0.052, 0.036])), 0.03)
        d = smin(d, sd_ellipsoid(qm, np.array([-0.13, 0.165, 0.19]), np.array([0.23, 0.085, 0.175])), 0.05)
        d = smin(d, sd_ellipsoid(qm, np.array([0.05, 0.17, 0.036]), np.array([0.10, 0.05, 0.036])), 0.03)
        tail = [(-0.44, 0.0, 0.30), (-0.49, 0.0, 0.44), (-0.42, 0.0, 0.55), (-0.31, 0.03, 0.55), (-0.28, 0.06, 0.47)]
        for a, b in zip(tail[:-1], tail[1:]):
            d = smin(d, sd_round_cone(q, a, b, 0.055, 0.045), 0.03)
        # mat (hoc nong) va mieng (ranh)
        d = smax(d, -sd_ellipsoid(qm, np.array([0.43, 0.075, 0.955]), np.array([0.03, 0.03, 0.022])), 0.02)
        d = smax(d, -sd_round_cone(qm, (0.50, 0.03, 0.825), (0.44, 0.07, 0.83), 0.008, 0.008), 0.01)
        return np.maximum(d, -q[..., 2])  # day phang tren be

    emit_sdf(p, "Bronze", dog, (-0.62, -0.32, z0 - 0.02), (0.66, 0.32, z0 + 1.20), 0.016,
             tint=lambda P: smooth01((P[:, 2] - z0) / 1.1), ao_k=1.1, ground_z=z0)
    return p


# ------------------------------------------------------------------------------------------
# 10. Tuong dau da kieu Moyai cach dieu (goc o chan be; mat huong +x)
# ------------------------------------------------------------------------------------------

def make_moyai():
    p = Prop("City_Moyai")
    rbox(p, "Plinth", (0.0, 0.0, 0.20), (0.70, 0.75, 0.20), 0.04, ao=ground_ao(0.0, 0.25, 0.5), tint=height_tint(0.0, 0.4))

    def head(Pp):
        q = Pp
        qm = q.copy()
        qm[..., 1] = np.abs(q[..., 1])
        d = sd_round_box(q, np.array([-0.02, 0.0, 1.62]), np.array([0.42, 0.52, 1.18]), 0.22)
        d = smin(d, sd_ellipsoid(q, np.array([0.0, 0.0, 1.70]), np.array([0.50, 0.58, 1.10])), 0.12)
        d = smin(d, sd_round_cone(q, (0.40, -0.40, 2.26), (0.40, 0.40, 2.26), 0.11, 0.11), 0.10)  # may
        d = smax(d, -sd_ellipsoid(qm, np.array([0.50, 0.24, 2.08]), np.array([0.14, 0.13, 0.10])), 0.06)  # hoc mat
        d = smin(d, sd_round_cone(q, (0.50, 0.0, 2.16), (0.66, 0.0, 1.56), 0.06, 0.13), 0.08)  # mui
        d = smax(d, -sd_ellipsoid(qm, np.array([0.70, 0.07, 1.50]), np.array([0.04, 0.035, 0.03])), 0.02)  # lo mui
        d = smin(d, sd_round_cone(q, (0.50, -0.20, 1.24), (0.50, 0.20, 1.24), 0.045, 0.045), 0.04)  # moi tren
        d = smax(d, -sd_round_cone(q, (0.555, -0.21, 1.17), (0.555, 0.21, 1.17), 0.03, 0.03), 0.02)  # ranh mieng
        d = smin(d, sd_round_cone(q, (0.48, -0.17, 1.10), (0.48, 0.17, 1.10), 0.05, 0.05), 0.04)  # moi duoi
        d = smin(d, sd_ellipsoid(q, np.array([0.26, 0.0, 0.80]), np.array([0.28, 0.42, 0.25])), 0.10)  # cam
        d = smin(d, sd_ellipsoid(qm, np.array([0.02, 0.58, 1.78]), np.array([0.10, 0.07, 0.40])), 0.06)  # tai
        return np.maximum(d, 0.40 - q[..., 2])

    emit_sdf(p, "Stone", head, (-0.60, -0.72, 0.38), (0.82, 0.72, 2.86), 0.026,
             tint=lambda P: smooth01((P[:, 2] - 0.4) / 2.4), ao_k=1.0, ground_z=0.40)
    return p


# ------------------------------------------------------------------------------------------
# 11. Poster giay dan tuong (goc o tam poster tren mat tuong, mat huong +x) - M_TokyoPoster
#     UV0 = (0..1 ngang, 0..1 tu tren xuong) trong mot o atlas; UV1 = (do bay theo gio 0..1, do cong mep)
# ------------------------------------------------------------------------------------------

def make_poster():
    p = Prop("City_Poster")
    W, H = 0.45, 0.90
    nu, nv = 9, 17
    U = np.linspace(0.0, 1.0, nu)
    V = np.linspace(0.0, 1.0, nv)
    P = np.zeros((nu, nv, 3))
    F = np.zeros((nu, nv))
    for i, u in enumerate(U):
        for j, v in enumerate(V):
            # mep tren dan bang dinh: khong bay; goc duoi phai bung keo nhieu nhat (mot mau bang dinh da bong)
            w = smooth01((v - 0.12) / 0.88) ** 1.6 * (0.55 + 0.45 * u)
            P[i, j] = (0.008 + 0.018 * w * w, (u - 0.5) * W, (0.5 - v) * H)
            F[i, j] = w
    UV1 = np.stack([F, F * F], axis=-1)
    # u ngang (+y), v xuong (-z): cross(e_y, -e_z) = -e_x -> lat lai de mat huong +x
    Tu = _tangent(P, 0, False)
    Tv = _tangent(P, 1, False)
    N = -_unit(np.cross(Tu, Tv))
    ids = np.arange(nu * nv).reshape(nu, nv)
    tris = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = ids[i, j], ids[i + 1, j], ids[i, j + 1], ids[i + 1, j + 1]
            tris.extend(((a, c, b), (b, c, d)))
    UVg = np.stack(np.meshgrid(U, V, indexing="ij"), axis=-1)
    p.emit("Poster", P.reshape(-1, 3), N.reshape(-1, 3), UVg.reshape(-1, 2), UV1.reshape(-1, 2), np.asarray(tris))
    # bang dinh trong hai goc tren (mau giay ngam vang)
    for sy in (-1, 1):
        c = np.array([0.0105, sy * (W / 2 - 0.01), H / 2 - 0.01])
        a = math.radians(45.0 * sy)
        du = np.array([0.0, math.cos(a), math.sin(a)]) * 0.045
        dv = np.array([0.0, -math.sin(a), math.cos(a)]) * 0.012
        Q = np.array([c - du - dv, c + du - dv, c + du + dv, c - du + dv])
        n = np.tile([1.0, 0.0, 0.0], (4, 1))
        uv = np.array([(0, 0), (0.09, 0), (0.09, 0.024), (0, 0.024)])
        tri = np.array([(0, 1, 2), (0, 2, 3)]) if np.dot(np.cross(Q[1] - Q[0], Q[2] - Q[0]), [1, 0, 0]) > 0 else np.array([(0, 2, 1), (0, 3, 2)])
        p.emit("Tape", Q, n, uv, np.tile([0.95, 0.4], (4, 1)), tri)
    return p


# ------------------------------------------------------------------------------------------
# 12. Rem vai noren truoc cua quan (goc o chan cua, mat huong +x) - M_TokyoCloth
#     3 tam vai rong ~0,4 m, dai 0,6 m treo tren thanh tre; UV0 = (0..1 ca rem, 0..1 tu tren xuong);
#     UV1 = (do lac theo gio 0..1, so thu tu tam / 3)
# ------------------------------------------------------------------------------------------

def make_noren():
    p = Prop("City_Noren")
    x0, ztop, Hc = 0.17, 2.17, 0.60
    y0, y1, gap = -0.60, 0.60, 0.016
    panels = 3
    pw = (y1 - y0 - gap * (panels - 1)) / panels
    nu, nv = 6, 11
    for k in range(panels):
        ya = y0 + k * (pw + gap)
        P = np.zeros((nu, nv, 3))
        UVg = np.zeros((nu, nv, 2))
        UV1 = np.zeros((nu, nv, 2))
        for i in range(nu):
            u = i / (nu - 1)
            for j in range(nv):
                v = j / (nv - 1)
                w = v ** 1.3
                # nep gon song nhe theo chieu ngang (vai treo tu nhien), phong ra o mep duoi
                fold = 0.012 * math.sin(u * math.pi * 2.0 + k * 1.3) * (0.4 + 0.6 * w)
                P[i, j] = (x0 + fold + 0.02 * w, ya + u * pw, ztop - v * Hc)
                UVg[i, j] = ((ya + u * pw - y0) / (y1 - y0), v)
                UV1[i, j] = (w, (k + 0.5) / panels)
        Tu = _tangent(P, 0, False)
        Tv = _tangent(P, 1, False)
        N = -_unit(np.cross(Tu, Tv))  # u: +y, v: -z -> lat lai de mat huong +x
        ids = np.arange(nu * nv).reshape(nu, nv)
        tris = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a, b, c, d = ids[i, j], ids[i + 1, j], ids[i, j + 1], ids[i + 1, j + 1]
                tris.extend(((a, c, b), (b, c, d)))
        p.emit("Cloth", P.reshape(-1, 3), N.reshape(-1, 3), UVg.reshape(-1, 2), UV1.reshape(-1, 2), np.asarray(tris))
    # thanh tre + hai moc treo vao tuong
    sweep(p, "Wood", [(x0 - 0.01, y0 - 0.06, ztop + 0.025), (x0 - 0.01, y1 + 0.06, ztop + 0.025)], 0.016, sides=10, ao=0.9, tint=0.7)
    for yy in (y0 - 0.03, y1 + 0.03):
        sweep(p, "Trim", [(0.0, yy, ztop + 0.025), (x0 - 0.01, yy, ztop + 0.025)], 0.006, sides=6, cap0=False)
    return p


MAKERS = (make_lamp, make_vending, make_postbox, make_lantern, make_torii, make_door, make_sign, make_stamp_stand,
          make_hachiko, make_moyai, make_poster, make_noren)


def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in MAKERS:
        fn().write()


if __name__ == "__main__":
    main()
