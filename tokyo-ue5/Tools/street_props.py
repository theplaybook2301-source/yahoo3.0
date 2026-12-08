"""Do vat duong pho cho build_tiles.py: dung hinh hoc, khong can asset.

Toa do vao: met (x = dong, y = bac, z = len). Mesh nhan dinh qua mesh.vert(...) cua build_tiles.Mesh.
Moi ham chi them tam giac vao mesh cua o ban do chua do vat (ctx.meshes_at).

Do vat:
  * nha: tuong chan mai, may lanh / phong may / bon nuoc tren mai, ban cong chung cu
  * bien hieu dung (nhieu tang, hai mat), bien ngang tren mat tien, bien tren mai
  * man hinh LED lon quanh nga tu Scramble (UV1.x = so hieu man hinh)
  * cot dien be tong + xa + day dien vong, bien ap
  * den giao thong kieu Nhat (ngang 3 den) + den di bo; UV1 = (loai den, pha)
  * rao ong trang ven duong lon, gach vang dan duong o dau vach qua duong, nap cong
  * vi tri cay (keyaki, ginkgo, phong) va xe buyt cho shibuya_world.json
"""
import math

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

SIDEWALK_H = 0.15
FLOOR_H = 3.4
WHITE = (255, 255, 255, 255)

# Bang mau kim loai (UV1.x cua slot Metal) - khop voi METAL_PALETTE trong tokyo_import.py
METAL_WHITE, METAL_LIGHT, METAL_DARK, METAL_GALV, METAL_BROWN = 0, 1, 2, 3, 4
# Bang mau be tong (UV1.x cua slot Concrete)
CONC_LIGHT, CONC_MID, CONC_DARK = 0, 1, 2
# Loai den giao thong (UV1.x cua slot Signal)
LAMP_GREEN, LAMP_YELLOW, LAMP_RED, LAMP_PED_RED, LAMP_PED_GREEN = 0, 1, 2, 3, 4


def G(x, y, z):
    return (x, z, -y)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    ln = math.sqrt(_dot(v, v))
    return (v[0] / ln, v[1] / ln, v[2] / ln) if ln > 1e-12 else (0.0, 0.0, 0.0)


def quad(mesh, pts, uvs, outward=None, uv1=None, uv2=None):
    """Tu giac phang (4 dinh 3D). Neu cho 'outward', tu dao thu tu dinh de mat truoc quay ra phia do."""
    a, b, c, d = pts
    n = _cross(_sub(b, a), _sub(c, a))
    if _dot(n, n) < 1e-16:
        n = _cross(_sub(c, a), _sub(d, a))
        if _dot(n, n) < 1e-16:
            return
    if outward is not None and _dot(n, outward) < 0:
        pts = [a, d, c, b]
        uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
        n = (-n[0], -n[1], -n[2])
    gn = G(*_unit(n))
    ids = [mesh.vert(G(*p), gn, uv, WHITE, uv1, uv2) for p, uv in zip(pts, uvs)]
    mesh.idx.extend((ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]))


def obox(mesh, cx, cy, z0, z1, t, ht, hn, uv1=None, faces="all"):
    """Hop xoay: tam day (cx, cy), truc ngang t (don vi), nua chieu dai ht theo t, nua chieu sau hn
    theo n = trai cua t. UV tinh bang met."""
    tx, ty = t
    nx, ny = -ty, tx

    def P(st, sn, z):
        return (cx + tx * st * ht + nx * sn * hn, cy + ty * st * ht + ny * sn * hn, z)

    H = z1 - z0
    sides = [
        ((1, 0, 0), (+1, -1), (+1, +1), (tx, ty, 0.0), 2 * hn),
        ((-1, 0, 0), (-1, +1), (-1, -1), (-tx, -ty, 0.0), 2 * hn),
        ((0, 1, 0), (+1, +1), (-1, +1), (nx, ny, 0.0), 2 * ht),
        ((0, -1, 0), (-1, -1), (+1, -1), (-nx, -ny, 0.0), 2 * ht),
    ]
    for _, A, B, out, w in sides:
        quad(mesh, [P(A[0], A[1], z0), P(B[0], B[1], z0), P(B[0], B[1], z1), P(A[0], A[1], z1)],
             [(0.0, z0), (w, z0), (w, z1), (0.0, z1)], out, uv1)
    if faces == "all" or faces == "top":
        pts = [P(-1, -1, z1), P(1, -1, z1), P(1, 1, z1), P(-1, 1, z1)]
        quad(mesh, pts, [(p[0], p[1]) for p in pts], (0, 0, 1), uv1)
    if faces == "all":
        if z0 > 0.02:
            pts = [P(-1, -1, z0), P(1, -1, z0), P(1, 1, z0), P(-1, 1, z0)]
            quad(mesh, pts, [(p[0], p[1]) for p in pts], (0, 0, -1), uv1)
    del H


def beam(mesh, a, b, size, uv1=None, up=(0.0, 0.0, 1.0)):
    """Thanh tiet dien vuong tu diem 3D a den b."""
    d = _sub(b, a)
    L = math.sqrt(_dot(d, d))
    if L < 1e-4:
        return
    f = (d[0] / L, d[1] / L, d[2] / L)
    s = _cross(f, up)
    if _dot(s, s) < 1e-6:
        s = _cross(f, (1.0, 0.0, 0.0))
    s = _unit(s)
    u = _unit(_cross(s, f))
    h = size / 2.0
    corners = [(+1, +1), (-1, +1), (-1, -1), (+1, -1)]

    def C(p, cs, cu):
        return (p[0] + s[0] * cs * h + u[0] * cu * h, p[1] + s[1] * cs * h + u[1] * cu * h, p[2] + s[2] * cs * h + u[2] * cu * h)

    for i in range(4):
        c0, c1 = corners[i], corners[(i + 1) % 4]
        mid = ((c0[0] + c1[0]) / 2.0, (c0[1] + c1[1]) / 2.0)
        out = (s[0] * mid[0] + u[0] * mid[1], s[1] * mid[0] + u[1] * mid[1], s[2] * mid[0] + u[2] * mid[1])
        quad(mesh, [C(a, *c0), C(a, *c1), C(b, *c1), C(b, *c0)], [(0.0, 0.0), (size, 0.0), (size, L), (0.0, L)], out, uv1)


def tube(mesh, pts, radius, sides=4, uv1=None):
    """Ong tron (dau day dien, ong rao) qua cac diem 3D."""
    if len(pts) < 2:
        return
    rings = []
    s_acc = 0.0
    for i, p in enumerate(pts):
        if i == 0:
            d = _sub(pts[1], pts[0])
        elif i == len(pts) - 1:
            d = _sub(pts[i], pts[i - 1])
        else:
            d = _sub(pts[i + 1], pts[i - 1])
        f = _unit(d)
        s = _cross(f, (0.0, 0.0, 1.0))
        if _dot(s, s) < 1e-6:
            s = (1.0, 0.0, 0.0)
        s = _unit(s)
        u = _unit(_cross(s, f))
        if i > 0:
            s_acc += math.sqrt(_dot(_sub(p, pts[i - 1]), _sub(p, pts[i - 1])))
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ca, sa = math.cos(a), math.sin(a)
            off = (s[0] * ca + u[0] * sa, s[1] * ca + u[1] * sa, s[2] * ca + u[2] * sa)
            pos = (p[0] + off[0] * radius, p[1] + off[1] * radius, p[2] + off[2] * radius)
            ring.append(mesh.vert(G(*pos), G(*off), (k / sides * 2 * math.pi * radius, s_acc), WHITE, uv1, None))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(sides):
            k1 = (k + 1) % sides
            mesh.idx.extend((r0[k], r1[k1], r0[k1], r0[k], r1[k], r1[k1]))


def cylinder(mesh, x, y, z0, z1, r0, r1, sides=10, uv1=None, cap=True):
    """Tru tron (co the thon) dung thang."""
    ring0, ring1 = [], []
    slope = (r0 - r1) / max(z1 - z0, 1e-3)
    for k in range(sides + 1):
        a = 2 * math.pi * k / sides
        ca, sa = math.cos(a), math.sin(a)
        n = _unit((ca, sa, slope))
        u = a * (r0 + r1) / 2.0
        ring0.append(mesh.vert(G(x + ca * r0, y + sa * r0, z0), G(*n), (u, z0), WHITE, uv1, None))
        ring1.append(mesh.vert(G(x + ca * r1, y + sa * r1, z1), G(*n), (u, z1), WHITE, uv1, None))
    for k in range(sides):
        mesh.idx.extend((ring0[k], ring0[k + 1], ring1[k + 1], ring0[k], ring1[k + 1], ring1[k]))
    if cap:
        c = mesh.vert(G(x, y, z1), G(0, 0, 1), (x, y), WHITE, uv1, None)
        top = [mesh.vert(G(x + math.cos(2 * math.pi * k / sides) * r1, y + math.sin(2 * math.pi * k / sides) * r1, z1),
                         G(0, 0, 1), (x + math.cos(2 * math.pi * k / sides) * r1, y + math.sin(2 * math.pi * k / sides) * r1),
                         WHITE, uv1, None) for k in range(sides)]
        for k in range(sides):
            mesh.idx.extend((c, top[k], top[(k + 1) % sides]))


def disc(mesh, x, y, z, r, sides=20, uv1=None):
    """Dia nam ngang (nap cong); UV 0..1 phu kin dia."""
    c = mesh.vert(G(x, y, z), G(0, 0, 1), (0.5, -0.5), WHITE, uv1, None)
    ring = []
    for k in range(sides):
        a = 2 * math.pi * k / sides
        ca, sa = math.cos(a), math.sin(a)
        ring.append(mesh.vert(G(x + ca * r, y + sa * r, z), G(0, 0, 1), (0.5 + 0.5 * ca, -(0.5 - 0.5 * sa)), WHITE, uv1, None))
    for k in range(sides):
        mesh.idx.extend((c, ring[k], ring[(k + 1) % sides]))


def face(mesh, center, right, up, w, h, uv_rect, outward, uv1):
    """Mat bien / man hinh: hinh chu nhat w x h quanh 'center', UV theo o atlas (u, v, du, dv, toa do anh)."""
    cx, cy, cz = center
    rx, ry, rz = right
    ux, uy, uz = up
    hw, hh = w / 2.0, h / 2.0

    def P(sr, su):
        return (cx + rx * sr * hw + ux * su * hh, cy + ry * sr * hw + uy * su * hh, cz + rz * sr * hw + uz * su * hh)

    u0, v0, du, dv = uv_rect
    # write_glb dao dau V, nen truyen -v de V cuoi cung = toa do anh
    uvs = [(u0, -(v0 + dv)), (u0 + du, -(v0 + dv)), (u0 + du, -v0), (u0, -v0)]
    quad(mesh, [P(-1, -1), P(1, -1), P(1, 1), P(-1, 1)], uvs, outward, uv1)


# ------------------------------------------------------------------------------------------
# Tien ich hinh hoc
# ------------------------------------------------------------------------------------------

def edges_ccw(poly):
    """Cac canh vong ngoai (nguoc chieu kim dong ho): (p0, p1, do dai, t, n_ngoai)."""
    p = orient(poly, 1.0)
    c = list(p.exterior.coords)
    out = []
    for a, b in zip(c[:-1], c[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 0.5:
            continue
        t = (dx / L, dy / L)
        out.append((a, b, L, t, (t[1], -t[0])))
    return out


def edge_near(poly, x, y):
    best = None
    for e in edges_ccw(poly):
        d = LineString([e[0], e[1]]).distance(Point(x, y))
        if best is None or d < best[0]:
            best = (d, e)
    return best[1] if best else None


# ------------------------------------------------------------------------------------------
# Nha: tuong chan mai, do tren mai, ban cong
# ------------------------------------------------------------------------------------------

def building_top(ctx, m, b, poly, z1, color, add_wall, add_flat):
    """Ve mai co tuong chan (parapet) va may moc tren mai. Tra ve do cao dinh tuong ngoai."""
    h01 = ctx.hash01
    flat = b.tags.get("roof:shape", "flat") in ("flat", None) and b.tags.get("building") not in ("roof", "carport")
    if not flat or z1 < 6.5 or poly.area < 30.0:
        add_flat(m["Roof"], poly, z1, color)
        return z1
    par = 0.9 if z1 > 12.0 else 0.6
    inner = poly.buffer(-0.22, join_style="mitre")
    inner_polys = [g for g in getattr(inner, "geoms", [inner]) if isinstance(g, Polygon) and not g.is_empty and g.area > 4.0]
    if not inner_polys:
        add_flat(m["Roof"], poly, z1, color)
        return z1
    for ip in inner_polys:
        ip = orient(ip, 1.0)
        add_flat(m["Roof"], ip, z1, color)
        # mat trong cua tuong chan: dao chieu vong de mat quay vao trong
        c = list(ip.exterior.coords)[::-1]
        u = 0.0
        for p0, p1 in zip(c[:-1], c[1:]):
            u = add_wall(m["Concrete"], p0, p1, z1, z1 + par, u0=u, uv1=(CONC_LIGHT, 0.0))
    rim = poly.difference(inner)
    for rp in getattr(rim, "geoms", [rim]):
        if isinstance(rp, Polygon) and not rp.is_empty:
            add_flat(m["Concrete"], orient(rp, 1.0), z1 + par, uv1=(CONC_LIGHT, 0.0))

    # may lanh, phong may thang may, bon nuoc
    core = inner_polys[0].buffer(-1.0)
    if core.is_empty or core.area < 4.0:
        return z1 + par
    minx, miny, maxx, maxy = core.bounds
    n_ac = int(min(8, core.area / 90.0 + 1))
    placed = []
    for k in range(n_ac * 3):
        if len(placed) >= n_ac:
            break
        x = minx + (maxx - minx) * h01("acx", b.id, k)
        y = miny + (maxy - miny) * h01("acy", b.id, k)
        if not core.contains(Point(x, y)) or any((x - a) ** 2 + (y - c2) ** 2 < 2.0 for a, c2 in placed):
            continue
        placed.append((x, y))
        yaw = (0.0, math.pi / 2)[int(h01("acr", b.id, k) * 2)]
        obox(m["Metal"], x, y, z1, z1 + 0.75, (math.cos(yaw), math.sin(yaw)), 0.45, 0.17, uv1=(METAL_LIGHT, 1.0),
             faces="top")
    if b.floors >= 4 and core.area > 40.0:
        c = core.representative_point()
        e = edges_ccw(poly)[0]
        sx = 2.0 + 2.0 * h01("mrx", b.id)
        sy = 2.0 + 1.5 * h01("mry", b.id)
        obox(m["Concrete"], c.x, c.y, z1, z1 + 2.8, e[3], sx / 2.0, sy / 2.0, uv1=(CONC_MID, 0.0))
        if h01("tank", b.id) < 0.4:
            tx, ty = c.x + e[3][0] * (sx / 2.0 + 1.6), c.y + e[3][1] * (sx / 2.0 + 1.6)
            if core.contains(Point(tx, ty)):
                for ox, oy in ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)):
                    beam(m["Metal"], (tx + ox, ty + oy, z1), (tx + ox, ty + oy, z1 + 1.4), 0.08, uv1=(METAL_GALV, 0.0))
                cylinder(m["Metal"], tx, ty, z1 + 1.4, z1 + 3.2, 0.95, 0.95, 14, uv1=(METAL_LIGHT, 0.0))
    return z1 + par


def balconies(ctx, m, b, poly):
    """Ban cong chung cu (san be tong + lan can) tren canh dai nhat nhin ra ngoai."""
    if b.style != 1 or b.floors < 3 or b.min_height > 0.5:
        return
    edges = sorted(edges_ccw(poly), key=lambda e: -e[2])
    for e in edges[:1 + (b.floors >= 8)]:
        p0, p1, L, t, n = e
        if L < 6.0:
            continue
        # ban cong khong duoc lan vao nha khac
        probe = Polygon([p0, p1, (p1[0] + n[0] * 1.3, p1[1] + n[1] * 1.3), (p0[0] + n[0] * 1.3, p0[1] + n[1] * 1.3)])
        if ctx.other_building(probe, b):
            continue
        a, c = 0.25, L - 0.25
        mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
        half = (c - a) / 2.0
        top = min(b.floors - 1, 14)
        for f in range(1, top + 1):
            z = f * FLOOR_H
            if z + 1.2 > b.height - 0.3:
                break
            cx, cy = mx + n[0] * 0.55, my + n[1] * 0.55
            obox(m["Concrete"], cx, cy, z - 0.18, z, t, half, 0.55, uv1=(CONC_LIGHT, 0.0))
            fx, fy = mx + n[0] * 1.07, my + n[1] * 1.07
            obox(m["Concrete"], fx, fy, z, z + 1.1, t, half, 0.04, uv1=(CONC_MID, 0.0), faces="top")
            for s in (-1, 1):
                ex, ey = mx + t[0] * s * (half - 0.03) + n[0] * 0.55, my + t[1] * s * (half - 0.03) + n[1] * 0.55
                obox(m["Concrete"], ex, ey, z, z + 1.1, t, 0.03, 0.5, uv1=(CONC_MID, 0.0), faces="top")
            # vach ngan giua cac can ho
            k = 7.2
            while k < c - a - 1.0:
                px = mx + t[0] * (-half + k) + n[0] * 0.55
                py = my + t[1] * (-half + k) + n[1] * 0.55
                obox(m["Concrete"], px, py, z, z + FLOOR_H - 0.2, t, 0.03, 0.5, uv1=(CONC_LIGHT, 0.0), faces="none")
                k += 7.2


# ------------------------------------------------------------------------------------------
# Bien hieu
# ------------------------------------------------------------------------------------------

def _pick_sign(ctx, key, vertical):
    cells = ctx.sign_v if vertical else ctx.sign_h
    i = int(ctx.hash01("sign", key) * len(cells)) % len(cells)
    return cells[i]


def blade_sign(ctx, x, y, t, n, z0, n_seg, key):
    """Bien dung nho ra khoi tuong (hai mat nhin doc pho), nhieu o chong len nhau."""
    m = ctx.meshes_at((x, y))
    width, thick, seg_h = 0.85, 0.22, 3.4
    cx, cy = x + n[0] * (0.15 + width / 2.0), y + n[1] * (0.15 + width / 2.0)
    z1 = z0 + seg_h * n_seg
    # khung (n la chieu rong, t la be day)
    obox(m["Metal"], cx, cy, z0 - 0.05, z1 + 0.05, n, width / 2.0 + 0.03, thick / 2.0, uv1=(METAL_DARK, 0.0))
    for s in range(n_seg):
        cell_idx, rect = _pick_sign(ctx, (key, s), True)
        zc = z0 + seg_h * (s + 0.5)
        for side in (1, -1):
            outward = (t[0] * side, t[1] * side, 0.0)
            right = (-outward[1], outward[0], 0.0)  # phai cua nguoi dung nhin vao mat bien
            center = (cx + t[0] * side * (thick / 2.0 + 0.004), cy + t[1] * side * (thick / 2.0 + 0.004), zc)
            face(m["Sign"], center, right, (0, 0, 1), width - 0.04, seg_h - 0.06, rect, outward,
                 (float(cell_idx), ctx.hash01("flick", key, s, side)))
    # gia do
    for zz in (z0 + 0.3, z1 - 0.3):
        beam(m["Metal"], (x, y, zz), (x + n[0] * 0.18, y + n[1] * 0.18, zz), 0.06, uv1=(METAL_DARK, 0.0))


def wall_sign(ctx, x, y, t, n, zc, w, key):
    """Bien ngang ap vao mat tien."""
    m = ctx.meshes_at((x, y))
    h = w / 4.0
    obox(m["Metal"], x + n[0] * 0.06, y + n[1] * 0.06, zc - h / 2.0 - 0.04, zc + h / 2.0 + 0.04, t, w / 2.0 + 0.04, 0.06,
         uv1=(METAL_DARK, 0.0))
    cell_idx, rect = _pick_sign(ctx, key, False)
    outward = (n[0], n[1], 0.0)
    right = (-n[1], n[0], 0.0)
    face(m["Sign"], (x + n[0] * 0.125, y + n[1] * 0.125, zc), right, (0, 0, 1), w, h, rect, outward,
         (float(cell_idx), ctx.hash01("flick", key)))


def roof_sign(ctx, b, e, z_roof, key):
    """Bien quang cao tren mai (khung thep + mat bien), quay ra duong."""
    p0, p1, L, t, n = e
    w = min(L * 0.8, 12.0)
    if w < 4.0:
        return
    h = w / 4.0
    mx, my = (p0[0] + p1[0]) / 2.0 - n[0] * 0.8, (p0[1] + p1[1]) / 2.0 - n[1] * 0.8
    m = ctx.meshes_at((mx, my))
    zb = z_roof + 1.0
    for k in (-1, 0, 1):
        px, py = mx + t[0] * k * (w / 2.0 - 0.3) - n[0] * 0.5, my + t[1] * k * (w / 2.0 - 0.3) - n[1] * 0.5
        beam(m["Metal"], (px, py, z_roof), (px, py, zb + h), 0.15, uv1=(METAL_BROWN, 0.0))
        beam(m["Metal"], (px - n[0] * 1.2, py - n[1] * 1.2, z_roof), (px, py, zb + h * 0.7), 0.1, uv1=(METAL_BROWN, 0.0))
    obox(m["Metal"], mx - n[0] * 0.15, my - n[1] * 0.15, zb - 0.1, zb + h + 0.1, t, w / 2.0 + 0.1, 0.12, uv1=(METAL_DARK, 0.0))
    cell_idx, rect = _pick_sign(ctx, key, False)
    face(m["Sign"], (mx - n[0] * 0.02, my - n[1] * 0.02, zb + h / 2.0), (-n[1], n[0], 0.0), (0, 0, 1), w, h, rect,
         (n[0], n[1], 0.0), (float(cell_idx), ctx.hash01("flick", key)))


def shop_signs(ctx, door_spots, blds_by_id):
    h01 = ctx.hash01
    n_blade = n_wall = n_roof = 0
    for (x, y, nx, ny, b) in door_spots:
        if not b.shop and b.style not in (2, 7):
            continue
        e = edge_near(b.poly, x, y)
        if e is None:
            continue
        p0, p1, L, t, n = e
        if n[0] * nx + n[1] * ny < 0.5:
            continue
        s_door = (x - p0[0]) * t[0] + (y - p0[1]) * t[1]
        busy = math.exp(-math.hypot(x - ctx.scramble[0], y - ctx.scramble[1]) / 350.0)
        # bien dung
        if b.floors >= 3 and h01("blade", b.id) < 0.55 + 0.4 * busy and L > 2.5:
            n_seg = max(1, min(6, int((b.height - 4.4) / 3.4)))
            ends = [0.5] if L < 9.0 or h01("blade2", b.id) < 0.5 else [0.5, L - 0.5]
            if L >= 9.0 and len(ends) == 1 and h01("bladeside", b.id) < 0.5:
                ends = [L - 0.5]
            for k, s in enumerate(ends):
                bx, by = p0[0] + t[0] * s, p0[1] + t[1] * s
                blade_sign(ctx, bx, by, t, n, 3.7, n_seg, (b.id, k))
                n_blade += 1
        # bien ngang moi tang
        for f in range(1, min(b.floors, 6)):
            if f * FLOOR_H + FLOOR_H > b.height - 0.4:
                break
            if h01("wsign", b.id, f) > 0.45 + 0.4 * busy:
                continue
            w = [2.4, 3.2, 4.0, 4.8][int(h01("ww", b.id, f) * 4)]
            w = min(w, L - 1.4)
            if w < 1.6:
                continue
            lo, hi = w / 2.0 + 0.9, L - w / 2.0 - 0.9
            if hi < lo:
                s = L / 2.0
            else:
                s = lo + (hi - lo) * h01("ws", b.id, f)
            sx, sy = p0[0] + t[0] * s, p0[1] + t[1] * s
            wall_sign(ctx, sx, sy, t, n, f * FLOOR_H + 2.1, w, (b.id, f))
            n_wall += 1
        # bien tren mai
        if 9.0 < b.height < 50.0 and busy > 0.3 and b.poly.area > 120.0 and h01("roofsign", b.id) < 0.3:
            roof_sign(ctx, b, e, b.height + 0.9, (b.id, "roof"))
            n_roof += 1
    return n_blade, n_wall, n_roof


# ------------------------------------------------------------------------------------------
# Man hinh LED quanh nga tu
# ------------------------------------------------------------------------------------------

def screens(ctx, blds, max_big=9, max_small=8):
    sx, sy = ctx.scramble
    cands = []
    for b in blds:
        if b.height < 14.0 or b.min_height > 0.5:
            continue
        c = b.poly.representative_point()
        dist = math.hypot(c.x - sx, c.y - sy)
        if dist > 420.0:
            continue
        best = None
        for e in edges_ccw(b.poly):
            p0, p1, L, t, n = e
            if L < 8.0:
                continue
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            dx, dy = sx - mx, sy - my
            dl = math.hypot(dx, dy) or 1.0
            facing = (n[0] * dx + n[1] * dy) / dl
            if dist < 200.0 and facing < 0.45:
                continue
            if dist >= 200.0:
                facing = max(facing, 0.6 if ctx.faces_road(mx + n[0] * 3.0, my + n[1] * 3.0) else 0.0)
                if facing < 0.5:
                    continue
            score = min(L, 30.0) * facing * min(b.height, 60.0) / (1.0 + dl / 50.0)
            if best is None or score > best[0]:
                best = (score, e, dl)
        if best:
            cands.append((best[0], b, best[1], best[2]))
    cands.sort(key=lambda c: -c[0])
    out = []
    used = set()
    for score, b, e, dl in cands:
        if b.id in used:
            continue
        big = len(out) < max_big and dl < 220.0
        if not big and len(out) >= max_big + max_small:
            break
        p0, p1, L, t, n = e
        W = min(0.85 * L, 26.0 if big else 10.0)
        H = W / 2.0
        top = b.height - (1.2 if big else 2.5)
        if H > 0.55 * (top - 5.0):
            H = 0.55 * (top - 5.0)
            W = 2.0 * H
        if W < 5.0:
            continue
        used.add(b.id)
        zc = top - H / 2.0
        mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
        m = ctx.meshes_at((mx, my))
        obox(m["Metal"], mx + n[0] * 0.22, my + n[1] * 0.22, zc - H / 2.0 - 0.35, zc + H / 2.0 + 0.35, t, W / 2.0 + 0.35, 0.22,
             uv1=(METAL_DARK, 0.0))
        sid = len(out)
        face(m["Screen"], (mx + n[0] * 0.445, my + n[1] * 0.445, zc), (-n[1], n[0], 0.0), (0, 0, 1), W, H, (0.0, 0.0, 1.0, 1.0),
             (n[0], n[1], 0.0), (float(sid), 0.0))
        X, Y = ctx.ue_xy(mx + n[0] * 0.45, my + n[1] * 0.45)
        out.append([X, Y, round(zc * 100.0, 1), ctx.ue_yaw(n[0], n[1]), round(W * 100.0, 1), round(H * 100.0, 1), sid])
    return out


# ------------------------------------------------------------------------------------------
# Cot dien va day dien (pho nho)
# ------------------------------------------------------------------------------------------

POLE_CLASSES = ("residential", "unclassified", "living_street", "service")


def utility_poles(ctx, car_ground):
    h01 = ctx.hash01
    n_poles = n_spans = 0
    for w in car_ground:
        narrow = w.cls in POLE_CLASSES or (w.cls == "tertiary" and w.width < 7.5)
        if not narrow or w.elevated or w.tags.get("service") in ("parking_aisle", "drive-through"):
            continue
        line = LineString(w.coords)
        if line.length < 25.0:
            continue
        side = 1 if h01("poleside", w.id) < 0.5 else -1
        off = w.width / 2.0 + 0.3
        poles = []
        s = 4.0 + 6.0 * h01("pole0", w.id)
        while s < line.length - 2.0:
            q = line.interpolate(s)
            q2 = line.interpolate(min(line.length, s + 1.0))
            q1 = line.interpolate(max(0.0, s - 1.0))
            dx, dy = q2.x - q1.x, q2.y - q1.y
            L = math.hypot(dx, dy) or 1.0
            tx, ty = dx / L, dy / L
            lx, ly = -ty * side, tx * side
            px, py = q.x + lx * off, q.y + ly * off
            if abs(px) < ctx.extent - 2 and abs(py) < ctx.extent - 2 and ctx.pole_ok(px, py) and \
                    math.hypot(px - ctx.scramble[0], py - ctx.scramble[1]) > 60.0:
                poles.append((px, py, tx, ty, lx, ly, s))
            s += 27.0 + 6.0 * h01("polestep", w.id, int(s))
        prev = None
        for (px, py, tx, ty, lx, ly, s) in poles:
            m = ctx.meshes_at((px, py))
            H = 12.0
            cylinder(m["Concrete"], px, py, 0.0, H, 0.19, 0.12, 10, uv1=(CONC_MID, 0.0), cap=True)
            arms = []
            for za, half, ks in ((H - 0.5, 0.9, (-1, 0, 1)), (H - 1.4, 0.8, ())):
                a = (px - lx * half, py - ly * half, za)
                b = (px + lx * half, py + ly * half, za)
                beam(m["Metal"], a, b, 0.09, uv1=(METAL_GALV, 0.0))
                for k in ks:
                    ix, iy = px + lx * half * 0.9 * k, py + ly * half * 0.9 * k
                    cylinder(m["Metal"], ix, iy, za + 0.045, za + 0.2, 0.045, 0.035, 4, uv1=(METAL_WHITE, 0.0), cap=False)
                    arms.append((ix, iy, za + 0.2))
            if h01("trans", w.id, int(s)) < 0.3:
                cylinder(m["Metal"], px + lx * 0.5, py + ly * 0.5, 7.3, 8.4, 0.3, 0.3, 10, uv1=(METAL_LIGHT, 0.0))
                beam(m["Metal"], (px, py, 8.0), (px + lx * 0.4, py + ly * 0.4, 8.0), 0.07, uv1=(METAL_GALV, 0.0))
            # bang ten cot (mau vang/den)
            obox(m["Metal"], px + lx * 0.2, py + ly * 0.2, 2.0, 2.45, (tx, ty), 0.13, 0.01, uv1=(METAL_WHITE, 1.0))
            low = [(px - lx * 0.25, py - ly * 0.25, 7.0), (px - lx * 0.25, py - ly * 0.25, 6.2)]
            n_poles += 1
            if prev is not None:
                ox, oy, o_arms, o_low = prev
                span = math.hypot(px - ox, py - oy)
                if 10.0 < span < 40.0 and not ctx.blocked(ox, oy, px, py):
                    mid = ((ox + px) / 2.0, (oy + py) / 2.0)
                    mm = ctx.meshes_at(mid)["Wire"]
                    for a, b2 in zip(o_arms, arms):
                        catenary(mm, a, b2, 0.25 + 0.012 * span, 0.011)
                    for a, b2 in zip(o_low, low):
                        catenary(mm, a, b2, 0.4 + 0.015 * span, 0.022)
                    n_spans += 1
            prev = (px, py, arms, low)
    return n_poles, n_spans


def catenary(mesh, a, b, sag, radius, n=8):
    pts = []
    for k in range(n + 1):
        t = k / n
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - 4.0 * sag * t * (1 - t)))
    tube(mesh, pts, radius, 3, uv1=(0.0, 0.0))


# ------------------------------------------------------------------------------------------
# Den giao thong
# ------------------------------------------------------------------------------------------

def traffic_signals(ctx, osm, car_ground):
    by_node = {}
    for w in car_ground:
        for i, nid in enumerate(w.nodes):
            by_node.setdefault(nid, []).append((w, i))
    n_heads = 0
    done = []
    for nid, tags in osm.node_tags.items():
        if tags.get("highway") != "traffic_signals" or nid not in osm.nodes:
            continue
        nx0, ny0 = osm.nodes[nid]
        if abs(nx0) > ctx.extent - 5 or abs(ny0) > ctx.extent - 5:
            continue
        if any((nx0 - a) ** 2 + (ny0 - b) ** 2 < 64.0 for a, b in done):
            continue
        done.append((nx0, ny0))
        ways = by_node.get(nid, [])
        if not ways:
            continue
        cross_half = max(w.width for w, _ in ways) / 2.0
        phase0 = ctx.hash01("sigphase", nid) * 0.1
        for w, i in ways:
            for j in (i - 1, i + 1):
                if j < 0 or j >= len(w.nodes) or w.nodes[j] not in osm.nodes:
                    continue
                qx, qy = osm.nodes[w.nodes[j]]
                dx, dy = nx0 - qx, ny0 - qy
                L = math.hypot(dx, dy)
                if L < 3.0:
                    continue
                if w.oneway and j == i + 1:
                    continue       # duong mot chieu: chi co den cho chieu duoc phep
                ax, ay = dx / L, dy / L            # huong xe chay vao nut
                lx, ly = -ay, ax                    # ben trai (Nhat di ben trai)
                rx, ry = ay, -ax
                group = 0 if abs(ax) >= abs(ay) else 1
                phase = phase0 + group * 0.5
                px = nx0 + ax * (cross_half + 1.5) + lx * (w.width / 2.0 + 0.7)
                py = ny0 + ay * (cross_half + 1.5) + ly * (w.width / 2.0 + 0.7)
                ok = False
                for extra in (0.0, 1.0, 2.0, 3.0):
                    tx, ty = px + lx * extra, py + ly * extra
                    if ctx.pole_ok(tx, ty):
                        px, py, ok = tx, ty, True
                        break
                if not ok:
                    continue
                signal_head(ctx, px, py, (ax, ay), (lx, ly), (rx, ry), min(w.width * 0.5 + 0.7, 6.0), phase)
                n_heads += 1
    return n_heads


def signal_head(ctx, px, py, a, left, right, arm, phase):
    m = ctx.meshes_at((px, py))
    H = 5.4
    cylinder(m["Metal"], px, py, SIDEWALK_H, H + 0.3, 0.11, 0.09, 10, uv1=(METAL_GALV, 0.0))
    ex, ey = px + right[0] * arm, py + right[1] * arm
    beam(m["Metal"], (px, py, H), (ex, ey, H), 0.12, uv1=(METAL_GALV, 0.0))
    beam(m["Metal"], (px, py, H - 0.9), (px + right[0] * arm * 0.5, py + right[1] * arm * 0.5, H), 0.06, uv1=(METAL_GALV, 0.0))
    # vo den ngang 3 den, quay ve phia xe toi (-a)
    hx, hy = ex - a[0] * 0.05, ey - a[1] * 0.05
    obox(m["Metal"], hx, hy, H - 0.22, H + 0.22, right, 0.68, 0.13, uv1=(METAL_GALV, 0.0))
    out = (-a[0], -a[1], 0.0)
    rgt = (left[0], left[1], 0.0)    # phai cua nguoi nhin vao mat den (nguoi lai xe) la ben trai cua 'a'... dao lai
    view_right = (-out[1], out[0], 0.0)
    for k, kind in ((-1, LAMP_GREEN), (0, LAMP_YELLOW), (1, LAMP_RED)):
        # nguoi lai thay: xanh ben trai, do ben phai
        cx = hx + view_right[0] * 0.42 * k - a[0] * 0.135
        cy = hy + view_right[1] * 0.42 * k - a[1] * 0.135
        face(m["Signal"], (cx, cy, H), view_right, (0, 0, 1), 0.32, 0.32, (0.0, 0.0, 1.0, 1.0), out, (float(kind), phase))
        # loa che nang
        beam(m["Metal"], (cx - view_right[0] * 0.17 - a[0] * 0.02, cy - view_right[1] * 0.17 - a[1] * 0.02, H + 0.19),
             (cx + view_right[0] * 0.17 - a[0] * 0.02, cy + view_right[1] * 0.17 - a[1] * 0.02, H + 0.19), 0.04,
             uv1=(METAL_GALV, 0.0))
    del rgt
    # den di bo tren cot, quay ve phia nguoi qua duong (sang phai cua 'a')
    zb = 2.6
    bx, by = px + right[0] * 0.2, py + right[1] * 0.2
    obox(m["Metal"], bx, by, zb, zb + 0.75, (a[0], a[1]), 0.17, 0.12, uv1=(METAL_GALV, 0.0))
    pout = (right[0], right[1], 0.0)
    pr = (-pout[1], pout[0], 0.0)
    for zc, kind in ((zb + 0.56, LAMP_PED_RED), (zb + 0.2, LAMP_PED_GREEN)):
        face(m["Signal"], (bx + right[0] * 0.125, by + right[1] * 0.125, zc), pr, (0, 0, 1), 0.28, 0.3, (0.0, 0.0, 1.0, 1.0),
             pout, (float(kind), phase + 0.5))


# ------------------------------------------------------------------------------------------
# Rao ong, gach dan duong, nap cong
# ------------------------------------------------------------------------------------------

def guard_rails(ctx, car_ground, crossing_lines_tree, crossing_lines, junction_pts):
    n_runs = 0
    for w in car_ground:
        if w.cls not in ("primary", "secondary", "tertiary", "trunk") or w.width < 7.0 or w.elevated:
            continue
        line = LineString(w.coords)
        if line.length < 12.0:
            continue
        for side in (1, -1):
            run = []

            def flush():
                nonlocal run, n_runs
                if len(run) >= 3:
                    m = ctx.meshes_at(run[len(run) // 2][:2])
                    for (x, y, _) in run:
                        obox(m["Metal"], x, y, SIDEWALK_H, SIDEWALK_H + 0.82, (1.0, 0.0), 0.03, 0.03, uv1=(METAL_WHITE, 0.0),
                             faces="top")
                    for zz in (0.55, 0.8):
                        tube(m["Metal"], [(x, y, SIDEWALK_H + zz) for (x, y, _) in run], 0.024, 4, uv1=(METAL_WHITE, 0.0))
                    n_runs += 1
                run = []

            s = 1.0
            while s < line.length - 1.0:
                q = line.interpolate(s)
                q2 = line.interpolate(min(line.length, s + 0.5))
                q1 = line.interpolate(max(0.0, s - 0.5))
                dx, dy = q2.x - q1.x, q2.y - q1.y
                L = math.hypot(dx, dy) or 1.0
                lx, ly = -dy / L * side, dx / L * side
                x, y = q.x + lx * (w.width / 2.0 + 0.45), q.y + ly * (w.width / 2.0 + 0.45)
                ix, iy = q.x + lx * (w.width / 2.0 + 1.0), q.y + ly * (w.width / 2.0 + 1.0)
                pt = Point(x, y)
                near_cross = len(crossing_lines_tree.query(pt.buffer(3.5), predicate="intersects")) > 0
                near_j = any((x - jx) ** 2 + (y - jy) ** 2 < 100.0 for jx, jy in junction_pts.get((int(x // 30), int(y // 30)), []))
                ok = ctx.is_free(ix, iy) and not ctx.in_road(x, y) and not near_cross and not near_j and \
                    not ctx.near_door(x, y, 2.5) and not ctx.near_lamp(x, y, 0.4) and \
                    abs(x) < ctx.extent - 1 and abs(y) < ctx.extent - 1
                if ok:
                    if run and math.hypot(x - run[-1][0], y - run[-1][1]) > 3.0:
                        flush()
                    run.append((x, y, s))
                else:
                    flush()
                s += 2.0
            flush()
    return n_runs


def tactile_strips(ctx, crossings):
    n = 0
    for w in crossings:
        pts = w.coords
        for end, other in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            dx, dy = end[0] - other[0], end[1] - other[1]
            L = math.hypot(dx, dy)
            if L < 0.5:
                continue
            dx, dy = dx / L, dy / L
            placed = False
            for push in (0.45, 0.9, 1.4):
                cx, cy = end[0] + dx * push, end[1] + dy * push
                if ctx.is_free(cx, cy):
                    placed = True
                    break
            if not placed:
                continue
            half_w = min(w.width, 4.0) / 2.0
            tx, ty = -dy, dx
            m = ctx.meshes_at((cx, cy))
            z = SIDEWALK_H + 0.005
            P = [(cx - tx * half_w - dx * 0.3, cy - ty * half_w - dy * 0.3, z), (cx + tx * half_w - dx * 0.3, cy + ty * half_w - dy * 0.3, z),
                 (cx + tx * half_w + dx * 0.3, cy + ty * half_w + dy * 0.3, z), (cx - tx * half_w + dx * 0.3, cy - ty * half_w + dy * 0.3, z)]
            quad(m["Tactile"], P, [(0.0, 0.0), (2 * half_w, 0.0), (2 * half_w, 0.6), (0.0, 0.6)], (0, 0, 1), uv1=(0.0, 0.0))
            n += 1
    return n


def manholes(ctx, car_ground, crossing_lines_tree):
    n = 0
    for w in car_ground:
        if w.elevated or w.width < 4.5:
            continue
        line = LineString(w.coords)
        s = 8.0 + 20.0 * ctx.hash01("mh0", w.id)
        while s < line.length - 4.0:
            q = line.interpolate(s)
            q2 = line.interpolate(min(line.length, s + 0.5))
            dx, dy = q2.x - q.x, q2.y - q.y
            L = math.hypot(dx, dy) or 1.0
            off = (ctx.hash01("mhoff", w.id, int(s)) - 0.5) * w.width * 0.5
            x, y = q.x - dy / L * off, q.y + dx / L * off
            pt = Point(x, y)
            if ctx.in_road(x, y) and len(crossing_lines_tree.query(pt.buffer(3.0), predicate="intersects")) == 0:
                disc(ctx.meshes_at((x, y))["Manhole"], x, y, 0.008, 0.31, 20, uv1=(0.0, 0.0))
                n += 1
            s += 32.0 + 25.0 * ctx.hash01("mhstep", w.id, int(s))
    return n


# ------------------------------------------------------------------------------------------
# Cay va xe buyt (chi luu vi tri; mesh do make_props.py tao)
# ------------------------------------------------------------------------------------------

TREE_KEYAKI, TREE_GINKGO, TREE_MAPLE = 0, 1, 2


def trees(ctx, osm, car_ground, park_area, crossing_lines_tree):
    out = []
    grid = {}

    def free_spot(x, y, r):
        if not ctx.is_free(x, y):
            return False
        for a in range(4):
            if not ctx.is_free(x + math.cos(a * 1.57) * r, y + math.sin(a * 1.57) * r):
                return False
        gx, gy = int(x // 10), int(y // 10)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (ox, oy) in grid.get((gx + dx, gy + dy), []):
                    if (ox - x) ** 2 + (oy - y) ** 2 < 25.0:
                        return False
        return not ctx.near_lamp(x, y, 2.2) and not ctx.near_door(x, y, 3.0) and \
            len(crossing_lines_tree.query(Point(x, y).buffer(3.0), predicate="intersects")) == 0

    def add(x, y, z, kind, key):
        if abs(x) > ctx.extent - 3 or abs(y) > ctx.extent - 3:
            return
        X, Y = ctx.ue_xy(x, y)
        scale = round(0.8 + 0.45 * ctx.hash01("tscale", key), 3)
        yaw = round(360.0 * ctx.hash01("tyaw", key), 1)
        out.append([X, Y, round(z * 100.0, 1), kind, scale, yaw])
        grid.setdefault((int(x // 10), int(y // 10)), []).append((x, y))

    # cay trong OSM
    for nid, tags in osm.node_tags.items():
        if tags.get("natural") == "tree" and nid in osm.nodes:
            x, y = osm.nodes[nid]
            if free_spot(x, y, 0.5):
                kind = TREE_GINKGO if "ginkgo" in tags.get("species", "").lower() or "イチョウ" in tags.get("species:ja", "") \
                    else (TREE_KEYAKI if ctx.hash01("tk", nid) < 0.6 else TREE_MAPLE)
                add(x, y, SIDEWALK_H, kind, nid)
    for wid, wv in osm.ways.items():
        if wv.get("tags", {}).get("natural") != "tree_row":
            continue
        c = osm.coords(wv.get("nodes", []))
        if len(c) < 2:
            continue
        line = LineString(c)
        s = 2.0
        while s < line.length:
            q = line.interpolate(s)
            if free_spot(q.x, q.y, 0.5):
                add(q.x, q.y, SIDEWALK_H, TREE_KEYAKI if ctx.hash01("trk", wid) < 0.5 else TREE_GINKGO, (wid, int(s)))
            s += 8.0
    # cay ven duong lon
    for w in car_ground:
        if w.elevated or w.width < 7.0 or w.cls not in ("primary", "secondary", "tertiary", "trunk"):
            continue
        line = LineString(w.coords)
        kind = TREE_GINKGO if w.cls in ("primary", "trunk") else TREE_KEYAKI
        for side in (1, -1):
            s = 5.0 + 6.0 * ctx.hash01("ts0", w.id, side)
            while s < line.length - 3.0:
                q = line.interpolate(s)
                q2 = line.interpolate(min(line.length, s + 0.5))
                q1 = line.interpolate(max(0.0, s - 0.5))
                dx, dy = q2.x - q1.x, q2.y - q1.y
                L = math.hypot(dx, dy) or 1.0
                lx, ly = -dy / L * side, dx / L * side
                x, y = q.x + lx * (w.width / 2.0 + 1.4), q.y + ly * (w.width / 2.0 + 1.4)
                if math.hypot(x - ctx.scramble[0], y - ctx.scramble[1]) > 28.0 and free_spot(x, y, 0.5):
                    add(x, y, SIDEWALK_H, kind, (w.id, side, int(s)))
                s += 10.0 + 3.0 * ctx.hash01("tstep", w.id, side, int(s))
    # cong vien
    for p in getattr(park_area, "geoms", [park_area]):
        if not isinstance(p, Polygon) or p.is_empty or p.area < 20.0:
            continue
        minx, miny, maxx, maxy = p.bounds
        inner = p.buffer(-1.2)
        if inner.is_empty:
            continue
        gx = minx
        while gx < maxx:
            gy = miny
            while gy < maxy:
                jx = gx + 6.0 * ctx.hash01("pjx", int(gx * 10), int(gy * 10))
                jy = gy + 6.0 * ctx.hash01("pjy", int(gx * 10), int(gy * 10))
                if inner.contains(Point(jx, jy)) and ctx.hash01("pk", int(jx), int(jy)) < 0.75 and free_spot(jx, jy, 0.6):
                    r = ctx.hash01("pkind", int(jx), int(jy))
                    add(jx, jy, SIDEWALK_H + 0.012, TREE_KEYAKI if r < 0.45 else (TREE_MAPLE if r < 0.8 else TREE_GINKGO),
                        ("park", int(jx * 10), int(jy * 10)))
                gy += 8.0
            gx += 8.0
    return out


def buses(ctx, osm, car_ground, car_tree, car_lines, limit=10):
    out = []
    sx, sy = ctx.scramble
    stops = []
    for nid, tags in osm.node_tags.items():
        if nid not in osm.nodes:
            continue
        if tags.get("highway") == "bus_stop" or (tags.get("public_transport") == "platform" and tags.get("bus") == "yes"):
            x, y = osm.nodes[nid]
            d = math.hypot(x - sx, y - sy)
            if d < 450.0:
                stops.append((d, x, y))
    stops.sort()
    for d, x, y in stops:
        if len(out) >= limit:
            break
        pt = Point(x, y)
        j = int(car_tree.nearest(pt))
        w = car_ground[j]
        if w.width < 6.0 or w.elevated:
            continue
        line = car_lines[j]
        s = line.project(pt)
        q = line.interpolate(s)
        q2 = line.interpolate(min(line.length, s + 1.0))
        q1 = line.interpolate(max(0.0, s - 1.0))
        dx, dy = q2.x - q1.x, q2.y - q1.y
        L = math.hypot(dx, dy) or 1.0
        tx, ty = dx / L, dy / L
        cross = tx * (y - q.y) - ty * (x - q.x)
        if cross < 0:        # tram phai nam ben trai huong chay
            tx, ty = -tx, -ty
        lx, ly = -ty, tx
        off = w.width / 2.0 - 1.6
        bx, by = q.x + lx * off, q.y + ly * off
        ok = all(ctx.in_road(bx + tx * k, by + ty * k) for k in (-5.0, 0.0, 5.0))
        if not ok or any((bx - ox) ** 2 + (by - oy) ** 2 < 225.0 for ox, oy in [(o[6], o[7]) for o in out]):
            continue
        X, Y = ctx.ue_xy(bx, by)
        out.append([X, Y, 0.0, ctx.ue_yaw(tx, ty), int(ctx.hash01("busc", int(x), int(y)) * 3), 0, bx, by])
    return [o[:6] for o in out]
