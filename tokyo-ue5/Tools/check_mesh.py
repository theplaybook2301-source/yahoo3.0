"""Kiem tra cac o ban do .glb va file shibuya_world.json truoc khi nhap vao Unreal.

Cach dung:
    python check_mesh.py
    python check_mesh.py --khronos     # them buoc kiem tra bang gltf-validator chinh thuc (can Node.js:
                                       #   npm install gltf-validator  trong thu muc Tools)

Thoat voi ma 0 neu moi thu hop le, 1 neu co loi.
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
DEFAULT_WORLD = os.path.join(ROOT, "Unreal", "TokyoTrip", "Content", "MapData", "shibuya_world.json")
DEFAULT_MAPDATA = os.path.join(ROOT, "Unreal", "TokyoTrip", "MapData")
EXPECTED_MATERIALS = {"Facade", "Roof", "Road", "Sidewalk", "Curb", "Footway", "Park", "Rail", "Marking", "Bridge",
                      "Concrete", "Metal", "Sign", "Screen", "Wire", "Signal", "Tactile", "Manhole",
                      "CGBrick", "CGPaver", "CGSign", "CGShop"}
CTYPE = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67:
        raise ValueError("khong phai file glb")
    if version != 2:
        raise ValueError(f"glTF phien ban {version}")
    if length != len(data):
        raise ValueError(f"do dai ghi trong header ({length}) khac kich thuoc file ({len(data)})")
    off = 12
    js = binary = None
    while off < len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        off += 8
        chunk = data[off:off + clen]
        if clen % 4:
            raise ValueError("chunk khong can 4 byte")
        if ctype == 0x4E4F534A:
            js = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binary = chunk
        off += clen
    if js is None or binary is None:
        raise ValueError("thieu chunk JSON hoac BIN")
    return js, binary


def accessor_array(js, binary, idx):
    acc = js["accessors"][idx]
    view = js["bufferViews"][acc["bufferView"]]
    dtype = CTYPE[acc["componentType"]]
    n = NCOMP[acc["type"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    nbytes = acc["count"] * n * np.dtype(dtype).itemsize
    if start + nbytes > view.get("byteOffset", 0) + view["byteLength"] or start + nbytes > len(binary):
        raise ValueError(f"accessor {idx} vuot ra ngoai buffer")
    arr = np.frombuffer(binary, dtype=dtype, count=acc["count"] * n, offset=start)
    return arr.reshape(acc["count"], n) if n > 1 else arr


def check_tile(path, expect, rep):
    name = os.path.basename(path)
    try:
        js, binary = read_glb(path)
    except Exception as ex:
        rep.err(f"{name}: {ex}")
        return 0, {}
    tris = 0
    per_mat = {}
    all_min = np.array([np.inf] * 3)
    all_max = np.array([-np.inf] * 3)
    for mesh in js.get("meshes", []):
        for prim in mesh["primitives"]:
            if prim.get("mode", 4) != 4:
                rep.err(f"{name}: primitive khong phai tam giac")
            mat = js["materials"][prim["material"]]["name"] if "material" in prim else None
            if mat not in EXPECTED_MATERIALS:
                rep.err(f"{name}: vat lieu la '{mat}'")
            attrs = prim["attributes"]
            for key in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0"):
                if key not in attrs:
                    rep.err(f"{name}/{mat}: thieu {key}")
            try:
                pos = accessor_array(js, binary, attrs["POSITION"]).astype(np.float64)
                nrm = accessor_array(js, binary, attrs["NORMAL"]).astype(np.float64)
                uv = accessor_array(js, binary, attrs["TEXCOORD_0"])
                uv1 = accessor_array(js, binary, attrs["TEXCOORD_1"])
                idx = accessor_array(js, binary, prim["indices"]).astype(np.int64)
            except Exception as ex:
                rep.err(f"{name}/{mat}: {ex}")
                continue
            acc = js["accessors"][attrs["POSITION"]]
            if not np.allclose(acc["min"], pos.min(axis=0), atol=1e-4) or not np.allclose(acc["max"], pos.max(axis=0), atol=1e-4):
                rep.err(f"{name}/{mat}: min/max cua POSITION sai")
            for arr, label in ((pos, "POSITION"), (nrm, "NORMAL"), (uv, "TEXCOORD_0"), (uv1, "TEXCOORD_1")):
                if not np.all(np.isfinite(arr)):
                    rep.err(f"{name}/{mat}: {label} co gia tri NaN/vo cuc")
            if mat == "Facade" and (uv1[:, 0].min() < 0 or uv1[:, 0].max() > 7 or np.any(uv1 != np.round(uv1))):
                rep.err(f"{name}/{mat}: TEXCOORD_1 (kieu mat tien) phai la so nguyen 0..7")
            lens = np.linalg.norm(nrm, axis=1)
            if np.any(np.abs(lens - 1.0) > 1e-3):
                rep.err(f"{name}/{mat}: {int(np.sum(np.abs(lens - 1.0) > 1e-3))} phap tuyen khong don vi")
            if len(idx) % 3:
                rep.err(f"{name}/{mat}: so chi so khong chia het cho 3")
                continue
            if idx.max(initial=0) >= len(pos):
                rep.err(f"{name}/{mat}: chi so dinh vuot qua so dinh")
                continue
            t = idx.reshape(-1, 3)
            a, b, c = pos[t[:, 0]], pos[t[:, 1]], pos[t[:, 2]]
            area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
            degenerate = int(np.sum(area < 1e-8))
            if degenerate:
                rep.warn(f"{name}/{mat}: {degenerate} tam giac suy bien")
            # huong mat: phap tuyen hinh hoc phai cung chieu phap tuyen dinh
            fn = np.cross(b - a, c - a)
            vn = nrm[t[:, 0]] + nrm[t[:, 1]] + nrm[t[:, 2]]
            ok = area >= 1e-6
            flipped = int(np.sum(np.einsum("ij,ij->i", fn[ok], vn[ok]) < 0))
            if flipped:
                rep.err(f"{name}/{mat}: {flipped} tam giac bi lat mat")
            tris += len(t)
            per_mat[mat] = per_mat.get(mat, 0) + len(t)
            all_min = np.minimum(all_min, pos.min(axis=0))
            all_max = np.maximum(all_max, pos.max(axis=0))
    if expect is not None and tris:
        # glTF (x, len, nam) met -> Unreal (X, Y, Z) cm
        ue_min = [all_min[0] * 100, all_min[2] * 100, all_min[1] * 100]
        ue_max = [all_max[0] * 100, all_max[2] * 100, all_max[1] * 100]
        if not np.allclose(ue_min, expect["min"], atol=1.0) or not np.allclose(ue_max, expect["max"], atol=1.0):
            rep.err(f"{name}: khung bao khac shibuya_world.json ({ue_min} / {expect['min']})")
        if expect.get("tris") not in (None, tris):
            rep.err(f"{name}: so tam giac {tris} khac shibuya_world.json ({expect['tris']})")
    return tris, per_mat


def check_world(world, rep):
    b = world.get("bounds")
    if not b or len(b) != 4:
        rep.err("world: thieu 'bounds'")
        b = [-1e9, -1e9, 1e9, 1e9]

    def inside(x, y):
        return b[0] - 1 <= x <= b[2] + 1 and b[1] - 1 <= y <= b[3] + 1

    for key, n in (("doors", 8), ("lamps", 3), ("vending", 4), ("postboxes", 3), ("parking", 3), ("stamps", 4)):
        rows = world.get(key, [])
        if not rows:
            rep.err(f"world: '{key}' rong")
        for i, r in enumerate(rows):
            if len(r) < n:
                rep.err(f"world: {key}[{i}] co {len(r)} so, can {n}")
                break
            if not inside(r[0], r[1]):
                rep.err(f"world: {key}[{i}] nam ngoai ban do")
                break
            yaw = r[3] if key == "doors" else r[2]
            if not -180.01 <= yaw <= 180.01:
                rep.err(f"world: {key}[{i}] yaw = {yaw}")
                break
    for i, d in enumerate(world.get("doors", [])):
        if not 0 <= d[4] <= 10 or d[5] < 1 or not 0 <= d[7] <= 2:
            rep.err(f"world: cua {i} co loai/tang/kieu sai: {d}")
            break
    ids = sorted(s[3] for s in world.get("stamps", []))
    if ids != list(range(6)):
        rep.err(f"world: diem dong dau phai la 0..5, dang co {ids}")
    if len(world.get("spawn", [])) != 4:
        rep.err("world: 'spawn' phai co 4 so [x, y, z, yaw]")
    if len(world.get("car_spawn", [])) != 3:
        rep.err("world: 'car_spawn' phai co 3 so [x, y, yaw]")
    for key, n, yaw_i in (("trees", 6, None), ("buses", 6, 3), ("screens", 7, 3)):
        rows = world.get(key, [])
        if not rows:
            rep.warn(f"world: '{key}' rong")
        for i, r in enumerate(rows):
            if len(r) != n or not inside(r[0], r[1]) or (yaw_i is not None and not -180.01 <= r[yaw_i] <= 180.01):
                rep.err(f"world: {key}[{i}] sai: {r}")
                break
    if world.get("screens") and len(world.get("screen_frames", [])) != 16:
        rep.err("world: can 16 mau trung binh 'screen_frames' (chay make_textures.py roi build_tiles.py)")
    if "OpenStreetMap" not in world.get("attribution", ""):
        rep.err("world: thieu dong ghi cong OpenStreetMap")


def run_khronos(paths, rep):
    node = shutil.which("node")
    script = os.path.join(HERE, "node_modules", "gltf-validator")
    if not node or not os.path.isdir(script):
        rep.warn("bo qua gltf-validator (can Node.js va 'npm install gltf-validator' trong Tools)")
        return
    js = (
        "const v=require('gltf-validator');const fs=require('fs');(async()=>{let bad=0;"
        "for(const p of process.argv.slice(1)){const r=await v.validateBytes(new Uint8Array(fs.readFileSync(p)));"
        "const n=r.issues.numErrors,w=r.issues.numWarnings;if(n)bad++;"
        "console.log(p.split(/[\\\\/]/).pop()+': '+n+' loi, '+w+' canh bao');"
        "for(const m of r.issues.messages.filter(m=>m.severity===0).slice(0,5))console.log('   '+m.code+' '+m.message+' '+(m.pointer||''));}"
        "process.exit(bad?1:0);})();"
    )
    res = subprocess.run([node, "-e", js] + paths, cwd=HERE, capture_output=True, text=True)
    print(res.stdout.strip())
    if res.returncode != 0:
        rep.err("gltf-validator bao loi (xem o tren)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", default=DEFAULT_WORLD)
    ap.add_argument("--mapdata", default=DEFAULT_MAPDATA)
    ap.add_argument("--khronos", action="store_true")
    a = ap.parse_args()
    rep = Report()
    with open(a.world, encoding="utf-8") as f:
        world = json.load(f)
    check_world(world, rep)
    total = 0
    per_mat = {}
    paths = []
    for t in world.get("tiles", []):
        path = os.path.join(a.mapdata, t["file"])
        if not os.path.exists(path):
            rep.err(f"thieu file {t['file']}")
            continue
        paths.append(path)
        n, pm = check_tile(path, t, rep)
        total += n
        for k, v in pm.items():
            per_mat[k] = per_mat.get(k, 0) + v
    if a.khronos:
        run_khronos(paths, rep)
    s = world.get("stats", {})
    print(f"O ban do: {len(paths)}  tam giac: {total}  cua: {len(world.get('doors', []))}  den: {len(world.get('lamps', []))}  "
          f"may ban nuoc: {len(world.get('vending', []))}  hom thu: {len(world.get('postboxes', []))}  "
          f"cho dau xe: {len(world.get('parking', []))}  nha: {s.get('buildings', '?')}")
    print("Tam giac theo vat lieu:", ", ".join(f"{k} {v}" for k, v in sorted(per_mat.items())))
    for w in rep.warnings:
        print("CANH BAO:", w)
    for e in rep.errors:
        print("LOI:", e)
    print("KET QUA:", "OK" if not rep.errors else f"{len(rep.errors)} loi")
    sys.exit(0 if not rep.errors else 1)


if __name__ == "__main__":
    main()
