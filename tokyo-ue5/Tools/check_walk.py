"""Kiem tra di lai tren pho Center Gai bang chinh hinh hoc va cham cua cac o ban do.

O ban do dung va cham "complex as simple" (moi tam giac deu chan nhan vat), nen kiem tra o day lay
tung tam giac trong cac file .glb, cat lay phan nam trong dai cao than nguoi (tren bac buoc duoc,
duoi dinh dau), chieu xuong mat phang thanh luoi 10 cm, noi rong theo ban kinh capsule nhan vat
(TokyoCharacter: InitCapsuleSize(34, 90)) roi loang tu cong vom de xem:
  * mat pho thong tu cong vao toi cuoi pho (khong bi cot dien, coc chan, bien bao, non giao thong chan kin);
  * moi cua hang vao duoc (diem dung truoc cua 0,6 m) va diem ra cua (Location + huong ra 1,5 m) deu toi duoc;
  * moi diem xem thong tin ("infos") co cho dung de nhin vao.
Chay sau build_tiles.py:  python3 check_walk.py [--png anh.png]
Tra ve ma loi 1 neu co cua / diem xem khong toi duoc hoac pho bi chan.
"""
import argparse
import json
import math
import os
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

from check_mesh import accessor_array, read_glb

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "..", "Unreal", "TokyoTrip")
CELL = 0.1            # m
CAPSULE_R = 0.34      # m (TokyoCharacter.cpp: InitCapsuleSize(34.f, 90.f))
STEP_H = 0.45         # m: UCharacterMovementComponent::MaxStepHeight mac dinh 45 cm
BODY_TOP = 1.85       # m: dinh capsule (cao 1,8 m) + 5 cm
SURFACES = {"Road", "Sidewalk", "Curb", "Footway", "Park", "Rail", "Marking", "Tactile", "Manhole", "CGBrick", "CGPaver"}


def clip_band(tri, z0, z1):
    """Cat tam giac (3 diem x, y, z) theo dai z0 <= z <= z1 (Sutherland-Hodgman), tra ve da giac xy."""
    poly = list(tri)
    for zc, keep_above in ((z0, True), (z1, False)):
        out = []
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            ina = a[2] >= zc if keep_above else a[2] <= zc
            inb = b[2] >= zc if keep_above else b[2] <= zc
            if ina:
                out.append(a)
            if ina != inb:
                t = (zc - a[2]) / (b[2] - a[2])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, zc))
        poly = out
        if not poly:
            return []
    return [(p[0], p[1]) for p in poly]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", default=os.path.join(PROJ, "Content", "MapData", "shibuya_world.json"))
    ap.add_argument("--png", default=None, help="ghi anh ban do di lai (xanh = di duoc, do = vat can)")
    ap.add_argument("--bbox", default=None, help="vung kiem tra x0,y0,x1,y1 (m, toa do dia phuong); mac dinh: "
                    "bao quanh cac cua hang + cot den Center Gai them 8 m")
    a = ap.parse_args()

    world = json.load(open(a.world, encoding="utf-8"))
    if a.bbox:
        x0, y0, x1, y1 = [float(v) for v in a.bbox.split(",")]
    else:
        pts = [(d[0] / 100.0, -d[1] / 100.0) for d in world["doors"] if len(d) > 8 and d[8] == 1]
        pts += [(l[0] / 100.0, -l[1] / 100.0) for l in world["lamps"] if len(l) > 3 and l[3] == 1]
        if not pts:
            print("Khong co cua hang / cot den Center Gai trong file the gioi")
            return 1
        x0, x1 = min(p[0] for p in pts) - 8.0, max(p[0] for p in pts) + 8.0
        y0, y1 = min(p[1] for p in pts) - 8.0, max(p[1] for p in pts) + 8.0
    W, H = int((x1 - x0) / CELL), int((y1 - y0) / CELL)

    def px(x, y):
        return ((x - x0) / CELL, (y1 - y) / CELL)

    img = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(img)
    n_tri = n_hit = 0
    tiles_dir = os.path.join(PROJ, "MapData")
    for t in world["tiles"]:
        mn, mx = t["min"], t["max"]
        # min/max la cm toa do UE (Y = -bac)
        tx0, tx1 = mn[0] / 100.0, mx[0] / 100.0
        ty0, ty1 = -mx[1] / 100.0, -mn[1] / 100.0
        if tx1 < x0 or tx0 > x1 or ty1 < y0 or ty0 > y1:
            continue
        js, binary = read_glb(os.path.join(tiles_dir, t["file"]))
        mats = [m.get("name", "") for m in js.get("materials", [])]
        for mesh in js["meshes"]:
            for prim in mesh["primitives"]:
                mat = mats[prim["material"]] if "material" in prim else ""
                name = mat.split("_")[-1] if mat else ""
                if name in SURFACES:
                    continue
                P = accessor_array(js, binary, prim["attributes"]["POSITION"]).astype(np.float64)
                I = accessor_array(js, binary, prim["indices"]).astype(np.int64).reshape(-1, 3)
                # glTF (x, y len, z) -> dia phuong (x dong, y bac, z len): x = gx, y = -gz, z = gy
                X, Y, Z = P[:, 0], -P[:, 2], P[:, 1]
                tz = Z[I]
                txs, tys = X[I], Y[I]
                sel = (tz.max(axis=1) > STEP_H) & (tz.min(axis=1) < BODY_TOP) & \
                      (txs.max(axis=1) > x0) & (txs.min(axis=1) < x1) & (tys.max(axis=1) > y0) & (tys.min(axis=1) < y1)
                n_tri += len(I)
                for k in np.nonzero(sel)[0]:
                    tri = [(txs[k, j], tys[k, j], tz[k, j]) for j in range(3)]
                    poly = clip_band(tri, STEP_H, BODY_TOP)
                    if len(poly) >= 2:
                        pts = [px(*p) for p in poly]
                        if len(pts) >= 3:
                            dr.polygon(pts, fill=255, outline=255)
                        else:
                            dr.line(pts, fill=255, width=1)
                        n_hit += 1
    blocked = np.array(img) > 0
    # noi rong vat can theo ban kinh capsule (dia tron)
    r = int(math.ceil(CAPSULE_R / CELL))
    grown = blocked.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy > (CAPSULE_R / CELL) ** 2 or (dx == 0 and dy == 0):
                continue
            sh = np.zeros_like(blocked)
            ys0, ys1 = max(0, dy), H + min(0, dy)
            xs0, xs1 = max(0, dx), W + min(0, dx)
            sh[ys0:ys1, xs0:xs1] = blocked[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
            grown |= sh
    free = ~grown

    def cell(x, y):
        cx, cy = px(x, y)
        return int(cy), int(cx)

    # diem goc: giua pho ngay sau cong vom (diem dong dau #3 nam o day)
    seed = None
    for st in world.get("stamps", []):
        if st[3] == 3:
            seed = (st[0] / 100.0, -st[1] / 100.0)
    if seed is None:
        seed = (-27.0, 31.0)
    sr, sc = cell(*seed)
    if not free[sr, sc]:
        # tim o trong gan nhat
        best = None
        for dr_ in range(-30, 31):
            for dc in range(-30, 31):
                rr, cc = sr + dr_, sc + dc
                if 0 <= rr < H and 0 <= cc < W and free[rr, cc]:
                    d = dr_ * dr_ + dc * dc
                    if best is None or d < best[0]:
                        best = (d, rr, cc)
        if best is None:
            print("LOI: diem goc khong co cho dung")
            return 1
        sr, sc = best[1], best[2]
    reach = np.zeros_like(free)
    q = deque([(sr, sc)])
    reach[sr, sc] = True
    while q:
        rr, cc = q.popleft()
        for nr, nc in ((rr + 1, cc), (rr - 1, cc), (rr, cc + 1), (rr, cc - 1)):
            if 0 <= nr < H and 0 <= nc < W and free[nr, nc] and not reach[nr, nc]:
                reach[nr, nc] = True
                q.append((nr, nc))

    def ok_near(x, y, rad=0.25):
        """Co o toi duoc trong ban kinh rad quanh (x, y)?"""
        rr, cc = cell(x, y)
        k = int(rad / CELL)
        r0, r1, c0, c1 = max(0, rr - k), min(H, rr + k + 1), max(0, cc - k), min(W, cc + k + 1)
        return bool(reach[r0:r1, c0:c1].any()) if r0 < r1 and c0 < c1 else False

    errors = []
    n_door = n_door_ok = 0
    for d in world["doors"]:
        if len(d) < 9 or d[8] != 1:
            continue
        n_door += 1
        x, y = d[0] / 100.0, -d[1] / 100.0
        yaw = math.radians(d[3])
        ox, oy = math.cos(yaw), -math.sin(yaw)    # yaw UE (Y nam) -> huong dia phuong
        stand = (x + ox * 0.6, y + oy * 0.6)
        exit_ = (x + ox * 1.5, y + oy * 1.5)
        if ok_near(*stand, 0.35) and ok_near(*exit_, 0.35):
            n_door_ok += 1
        else:
            errors.append(f"cua hang tai ({x:.1f}, {y:.1f}) m: khong toi duoc diem dung truoc cua / diem ra")
    n_info = n_info_ok = 0
    for inf in world.get("infos", []):
        n_info += 1
        x, y = inf["p"][0] / 100.0, -inf["p"][1] / 100.0
        yaw = math.radians(inf["yaw"])
        ox, oy = math.cos(yaw), -math.sin(yaw)
        if any(ok_near(x + ox * d, y + oy * d, 0.4) for d in (0.8, 1.2, 1.8)):
            n_info_ok += 1
        else:
            errors.append(f"diem xem '{inf['name']}' tai ({x:.1f}, {y:.1f}) m: khong co cho dung truoc mat bien")
    # thong suot doc pho: diem dau va cuoi Center Gai (cot den dau / cuoi) phai cung vung voi cong
    lamps = [l for l in world["lamps"] if len(l) > 3 and l[3] == 1]
    far = max(lamps, key=lambda l: math.hypot(l[0] / 100.0 - seed[0], -l[1] / 100.0 - seed[1])) if lamps else None
    through = True
    if far is not None:
        fx, fy = far[0] / 100.0, -far[1] / 100.0
        through = any(ok_near(fx + math.cos(a) * 1.2, fy + math.sin(a) * 1.2, 0.4) for a in np.linspace(0, 2 * math.pi, 12))
        if not through:
            errors.append(f"pho bi chan: khong di duoc tu cong toi cot den cuoi pho ({fx:.1f}, {fy:.1f}) m")
    print(f"Tam giac: {n_tri}, cat vao dai than nguoi: {n_hit}; luoi {W} x {H} o {CELL * 100:.0f} cm, capsule r {CAPSULE_R} m")
    print(f"Cua hang Center Gai toi duoc: {n_door_ok}/{n_door}; diem xem thong tin: {n_info_ok}/{n_info}; "
          f"thong suot doc pho: {'co' if through else 'KHONG'}")
    print(f"Dien tich toi duoc tu cong: {reach.sum() * CELL * CELL:.0f} m2")
    if a.png:
        rgb = np.zeros((H, W, 3), dtype=np.uint8)
        rgb[free] = (60, 60, 60)
        rgb[reach] = (90, 200, 110)
        rgb[blocked] = (230, 60, 50)
        Image.fromarray(rgb).save(a.png)
        print("Da ghi", a.png)
    for e in errors:
        print("LOI:", e)
    print("KET QUA:", "OK" if not errors else f"{len(errors)} LOI")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
