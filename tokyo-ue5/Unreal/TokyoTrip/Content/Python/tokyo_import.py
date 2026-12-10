"""Dung ban do Shibuya trong Unreal Engine 5 (chay ben trong Unreal Editor).

Viec script lam:
  1. Nhap texture PBR sinh bang code (MapData/Textures, tu Tools/make_textures.py) voi dung che do nen/sRGB.
  2. Tao Material Parameter Collection MPC_TokyoTime: Night, Hour, Wetness, Rain, Clock, Season, Wind
     (ATokyoDayNight cap nhat khi choi).
  3. Tao vat lieu PBR cho moi slot cua ban do. Phan tinh toan nam trong node Custom HLSL, phan lay mau texture
     dung node TextureSample chuan (dao ham giai tich, an toan voi Nanite):
       - Mat tien: gach/vua/tam op theo kieu nha, vet ban chay doc, cua so kinh phan chieu + noi that gia lap
         (interior mapping: tran, san, tuong, ban ghe, rem, den bat/tat), mat tien cua hang, cua cuon.
       - Mat duong nhua: hat da, vet nut, mieng va, vet banh xe, vach son mon, nap cong, uot + vung nuoc + gon song mua.
       - Via he, gach dan duong, be tong, kim loai son/ma kem, day dien, bien hieu phat sang (nhap nhay neon),
         man hinh LED (doi quang cao theo dong ho, luoi diem LED), den giao thong chay theo chu ky.
       - Cay: vo cay, la hai mat (Two Sided Foliage) doi mau theo mua, gio lay; xe buyt son clear coat;
         son xe nhieu lop (clear coat + vay kim loai + giot mua).
  4. Nhap 36 o ban do MapData/Tiles/*.glb (Nanite, va cham "complex as simple") va do vat MapData/Props/*.glb
     (cay, xe buyt, ong mua).
  5. Tao (hoac mo) level /Game/Shibuya: o ban do, TokyoCity, TokyoStreetDressing (cay, xe buyt, den man hinh),
     TokyoDayNight (preset gio: ngay/chieu vang/gio xanh/dem, thoi tiet), MOT den mat troi (cung la trang ve dem),
     khi quyen, suong mu the tich, may, Post Process kieu anh chup.

Cach chay (sau khi da build C++ va mo duoc du an):
  - Output Log, o lenh de che do "Cmd" (mac dinh):  py tokyo_import.py --reimport
    (Unreal tim file trong Content/Python; o che do "Python" lenh py khong chay)
  - Hoac: Tools > Execute Python Script... > chon file nay

Tuy chon (them sau ten file khi chay bang 'py'):
  --reimport        nhap lai texture, o ban do va do vat ke ca khi da co
  --materials-only  chi tao lai MPC va vat lieu
  --no-level        khong dung level
  --stamp           khi xong, chep Saved/TokyoImport.pending sang Saved/TokyoImport.ok (dung boi
                    Tools/win/cap_nhat.ps1 de biet lan nhap tu dong da xong)

Chay lai bao nhieu lan cung duoc: vat lieu duoc dung lai tu dau, actor do script dat (tag TokyoImport)
duoc xoa roi dat lai.
"""
import json
import math
import os
import sys

import unreal

ROOT = "/Game/Tokyo"
MAT_DIR = ROOT + "/Materials"
TEX_DIR = ROOT + "/Textures"
TILE_DIR = ROOT + "/Tiles"
PROP_DIR = ROOT + "/Props"
LEVEL = "/Game/Shibuya"
TAG = "TokyoImport"
SLOTS = ("Facade", "Roof", "Road", "Sidewalk", "Curb", "Footway", "Park", "Rail", "Marking", "Bridge",
         "Concrete", "Metal", "Sign", "Screen", "Wire", "Signal", "Tactile", "Manhole",
         "CGBrick", "CGPaver", "CGSign", "CGShop")   # 4 slot cuoi: pho Center Gai (Tools/center_gai*.py)
PROP_SLOTS = ("Bark", "Leaves", "CarPaint", "Glass", "Tire", "Trim", "Light", "Rain")
PROPS = ("Tree_Keyaki", "Tree_Ginkgo", "Tree_Maple", "Bus", "RainCylinder")
# Do vat thanh pho bo tron (Tools/make_city_props.py) thay khoi co ban cua ATokyoCity; thieu file thi C++ dung khoi cu.
CITY_PROPS = ("City_Lamp", "City_Vending", "City_PostBox", "City_Lantern", "City_Torii", "City_Door", "City_Sign",
              "City_StampStand", "City_Hachiko", "City_Moyai", "City_Poster", "City_Noren")
CITY_SLOTS = ("Pole", "Lamp", "Glow", "Body", "Panel", "Trim", "Metal", "Sample", "Frame", "Door", "Sign", "Wood",
              "Bronze", "Stone", "Plinth", "Tape", "Poster", "Cloth")
# Mo-dun chi tiet mat tien (Tools/make_props.py -> MapData/Facade/*.glb, danh sach trong shibuya_facade.json)
FACADE_DIR = ROOT + "/Facade"
FACADE_SLOTS = ("Metal", "Concrete", "Trim", "Awning")

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
# Dau vao ClearCoat / ClearCoatRoughness (MP_CUSTOM_DATA0/1) bi danh dau Hidden trong engine nen UE 5.8 khong
# dua ra Python. Khi do bo qua viec noi: engine dung gia tri mac dinh ClearCoat = 1, ClearCoatRoughness = 0.1.
MP_COAT = getattr(MP, "MP_CUSTOM_DATA0", None)
MP_COAT_ROUGH = getattr(MP, "MP_CUSTOM_DATA1", None)


def log(msg):
    unreal.log("[TokyoTrip] " + msg)


def warn(msg):
    unreal.log_warning("[TokyoTrip] " + msg)


def wait_asset_registry():
    """Doi Asset Registry quet xong. Khi script chay ngay luc mo Editor (-ExecutePythonScript, do
    Tools/win/cap_nhat.ps1 goi), lan quet dau co the chua xong va does_asset_exist bao sai."""
    try:
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        fn = getattr(ar, "wait_for_completion", None)
        if fn is not None:
            fn()
        else:
            ar.search_all_assets(True)
    except Exception as ex:  # noqa: BLE001
        warn(f"khong doi duoc Asset Registry quet xong: {ex}")


def write_stamp(project_dir):
    """--stamp: chep ma phien ban trong Saved/TokyoImport.pending (cap_nhat.ps1 ghi) sang Saved/TokyoImport.ok."""
    saved = os.path.join(project_dir, "Saved")
    os.makedirs(saved, exist_ok=True)
    try:
        with open(os.path.join(saved, "TokyoImport.pending"), encoding="utf-8-sig") as f:
            ver = f.read().strip() or "unknown"
    except OSError:
        ver = "unknown"
    with open(os.path.join(saved, "TokyoImport.ok"), "w", encoding="utf-8") as f:
        f.write(ver + "\n")
    log(f"Da ghi dau nhap xong: {ver[:12]}")


def try_set(obj, name, value, quiet=False):
    """Dat thuoc tinh neu phien ban engine co thuoc tinh do."""
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception as ex:  # noqa: BLE001 - ten thuoc tinh co the doi giua cac ban engine
        if not quiet:
            warn(f"khong dat duoc {type(obj).__name__}.{name}: {ex}")
        return False


def enum_value(enum_cls, *names):
    for n in names:
        v = getattr(enum_cls, n, None)
        if v is not None:
            return v
    return None


def project_paths():
    project = os.path.abspath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
    content = os.path.abspath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    return project, content


def load_or_create(name, folder, cls, factory):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        asset = eal.load_asset(path)
        if isinstance(asset, cls):
            return asset, False
        raise RuntimeError(f"{path} da ton tai nhung khong phai {cls.__name__}")
    if not eal.does_directory_exist(folder):
        eal.make_directory(folder)
    asset = asset_tools.create_asset(name, folder, cls, factory)
    if asset is None:
        raise RuntimeError(f"khong tao duoc {path}")
    return asset, True


# ------------------------------------------------------------------------------------------
# 1. Texture
# ------------------------------------------------------------------------------------------

# kieu: color = mau sRGB, gray = do sang tuyen tinh 1 kenh, normal = normal map DirectX,
#       masks = cac kenh du lieu tuyen tinh (AO / roughness / do cao ...)
TEXTURES = {
    "T_Asphalt_C": "color", "T_Asphalt_N": "normal", "T_Asphalt_M": "masks", "T_RoadWear": "masks",
    "T_Paver_C": "color", "T_Paver_N": "normal", "T_Paver_M": "masks",
    "T_Tactile_C": "color", "T_Tactile_N": "normal", "T_Tactile_M": "masks",
    "T_Concrete_C": "color", "T_Concrete_N": "normal", "T_Concrete_M": "masks",
    "T_WallTile_C": "gray", "T_WallTile_N": "normal", "T_WallTile_M": "masks",
    "T_WallPanel_C": "gray", "T_WallPanel_N": "normal", "T_WallPanel_M": "masks",
    "T_Plaster_C": "gray", "T_Plaster_N": "normal", "T_Plaster_M": "masks",
    "T_Grime": "masks", "T_Noise": "masks",
    "T_Grass_C": "color", "T_Grass_N": "normal", "T_Grass_M": "masks",
    "T_Bark_C": "color", "T_Bark_N": "normal", "T_Bark_M": "masks",
    "T_Leaves_C": "color", "T_Leaves_N": "normal", "T_Leaves_M": "masks",
    "T_Manhole_C": "color", "T_Manhole_N": "normal", "T_Manhole_M": "masks",
    "T_Signs_C": "color", "T_Signs_E": "gray", "T_Screens": "color",
    # pho Center Gai: gach nung xuong ca (giua pho), gach so le xam be (hai ben), atlas bien hieu rieng
    "T_Herring_C": "color", "T_Herring_N": "normal", "T_Herring_M": "masks",
    "T_BrickPave_C": "color", "T_BrickPave_N": "normal", "T_BrickPave_M": "masks",
    "T_CGSigns_C": "color", "T_CGSigns_E": "gray",
    # mat tien cua hang Center Gai: noi that theo loai cua hang, lop ke truoc, bien ten, vai, decal (Tools/cg_shop_art.py)
    "T_CGShop_C": "color", "T_CGShop_E": "gray",
    # poster giay dan tuong tu ve (Tools/make_posters.py)
    "T_Posters_C": "color",
}

TC = unreal.TextureCompressionSettings
TG = unreal.TextureGroup
ST = unreal.MaterialSamplerType
TEX_KIND = {
    #          sRGB   nen                   nhom LOD                                  sampler
    "color": (True, TC.TC_DEFAULT, "TEXTUREGROUP_WORLD", ST.SAMPLERTYPE_COLOR),
    "gray": (False, TC.TC_GRAYSCALE, "TEXTUREGROUP_WORLD", ST.SAMPLERTYPE_LINEAR_GRAYSCALE),
    "normal": (False, TC.TC_NORMALMAP, "TEXTUREGROUP_WORLD_NORMAL_MAP", ST.SAMPLERTYPE_NORMAL),
    "masks": (False, TC.TC_MASKS, "TEXTUREGROUP_WORLD_SPECULAR", ST.SAMPLERTYPE_MASKS),
}


# Ti le UV cho cac bo texture quet tu anh that (Tools/fetch_scans.py -> MapData/Textures/sources.json):
# vat lieu viet UV cho ban sinh bang code (base_m met / lan lap); ban quet co kich thuoc that size_m,
# nen UV nhan base_m / size_m de vien gach, hat da, vet nut co dung kich co ngoai doi.
TEX_SCALE = {}


def tile(set_name, tiling):
    return tiling * TEX_SCALE.get(set_name, 1.0)


def load_scan_scales(src):
    TEX_SCALE.clear()
    path = os.path.join(src, "sources.json")
    if not os.path.exists(path):
        log("texture: chi dung ban sinh bang code (khong co sources.json)")
        return
    try:
        with open(path, encoding="utf-8") as f:
            sets = json.load(f).get("sets", {})
    except (OSError, ValueError) as e:
        unreal.log_warning(f"[TokyoTrip] doc {path} loi ({e}); dung ti le UV mac dinh")
        return
    parts = []
    for name, info in sets.items():
        try:
            size_m, base_m = float(info["size_m"]), float(info["base_m"])
        except (KeyError, TypeError, ValueError):
            continue
        if size_m > 0.01 and base_m > 0.01:
            TEX_SCALE[name] = base_m / size_m
            parts.append(f"{name}={info.get('asset', '?')} ({size_m:.2f} m)")
    if parts:
        log("texture quet CC0 (Poly Haven): " + ", ".join(parts))


def import_textures(project_dir, reimport):
    src = os.path.join(project_dir, "MapData", "Textures")
    if not os.path.isdir(src):
        raise RuntimeError(f"Thieu {src}. Chay Tools/make_textures.py truoc.")
    load_scan_scales(src)
    files = {os.path.splitext(f)[0]: os.path.join(src, f) for f in os.listdir(src)
             if f.lower().endswith((".jpg", ".jpeg", ".png"))}
    out = {}
    tasks = []
    for name in TEXTURES:
        path = f"{TEX_DIR}/{name}"
        if name not in files:
            raise RuntimeError(f"Thieu texture {name} trong {src}. Chay lai Tools/make_textures.py.")
        if eal.does_asset_exist(path) and not reimport:
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", files[name])
        t.set_editor_property("destination_path", TEX_DIR)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", False)
        tasks.append(t)
    if tasks:
        log(f"nhap {len(tasks)} texture...")
        asset_tools.import_asset_tasks(tasks)
    for name, kind in TEXTURES.items():
        tex = eal.load_asset(f"{TEX_DIR}/{name}")
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f"Nhap texture {name} that bai")
        srgb, comp, group, _ = TEX_KIND[kind]
        changed = False
        if tex.get_editor_property("srgb") != srgb:
            tex.set_editor_property("srgb", srgb)
            changed = True
        if tex.get_editor_property("compression_settings") != comp:
            tex.set_editor_property("compression_settings", comp)
            changed = True
        g = getattr(TG, group, None)
        if g is not None and tex.get_editor_property("lod_group") != g:
            tex.set_editor_property("lod_group", g)
            changed = True
        if kind == "normal":
            try_set(tex, "flip_green_channel", False, quiet=True)
        if changed or name in [str(t.get_editor_property("destination_name")) for t in tasks]:
            eal.save_loaded_asset(tex)
        out[name] = tex
    log(f"texture: {len(out)} san sang trong {TEX_DIR}")
    return out


# ------------------------------------------------------------------------------------------
# 2. Material Parameter Collection
# ------------------------------------------------------------------------------------------

MPC_PARAMS = (("Night", 0.75), ("Hour", 16.75), ("Wetness", 0.0), ("Rain", 0.0), ("Clock", 0.0),
              ("Season", 0.9), ("Wind", 0.35))


def make_mpc():
    mpc, created = load_or_create("MPC_TokyoTime", MAT_DIR, unreal.MaterialParameterCollection,
                                  unreal.MaterialParameterCollectionFactoryNew())
    params = list(mpc.get_editor_property("scalar_parameters"))
    have = {str(p.get_editor_property("parameter_name")): p for p in params}
    for name, default in MPC_PARAMS:
        p = have.get(name)
        if p is None:
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", name)
            params.append(p)
        p.set_editor_property("default_value", default)
    mpc.set_editor_property("scalar_parameters", params)
    eal.save_loaded_asset(mpc)
    log(f"MPC_TokyoTime {'da tao' if created else 'cap nhat'}: " + ", ".join(n for n, _ in MPC_PARAMS))
    return mpc


# ------------------------------------------------------------------------------------------
# 3. Bo dung vat lieu
# ------------------------------------------------------------------------------------------

OUT_TYPE = {1: "CMOT_FLOAT1", 2: "CMOT_FLOAT2", 3: "CMOT_FLOAT3", 4: "CMOT_FLOAT4"}
_EXTRA_OUTPUTS_OK = [None]   # None = chua thu, True/False sau lan dau


def _out_type(size):
    return getattr(unreal.CustomMaterialOutputType, OUT_TYPE[size])


def _connect(src, out_names, dst, in_names):
    for o in out_names:
        for i in in_names:
            try:
                if mel.connect_material_expressions(src, o, dst, i):
                    return True
            except Exception:  # noqa: BLE001
                pass
    return False


class MatBuilder:
    """Ghep node vat lieu bang MaterialEditingLibrary."""

    def __init__(self, name, mpc, textures):
        self.mat, _ = load_or_create(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.mat)
        self.mpc = mpc
        self.textures = textures
        self.name = name
        self.row = 0
        self._cache = {}

    # -- nut co ban
    def node(self, cls, col=-1100):
        self.row += 1
        return mel.create_material_expression(self.mat, cls, col, self.row * 120)

    def cached(self, key, make):
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def uv(self, index=0, tiling=1.0):
        def make():
            n = self.node(unreal.MaterialExpressionTextureCoordinate)
            n.set_editor_property("coordinate_index", index)
            n.set_editor_property("u_tiling", float(tiling))
            n.set_editor_property("v_tiling", float(tiling))
            return (n, "")
        return self.cached(("uv", index, tiling), make)

    def vertex_color(self):
        return self.simple("vc", unreal.MaterialExpressionVertexColor)

    def mpc_param(self, name):
        def make():
            n = self.node(unreal.MaterialExpressionCollectionParameter)
            n.set_editor_property("collection", self.mpc)
            n.set_editor_property("parameter_name", name)
            return (n, "")
        return self.cached(("mpc", name), make)

    def scalar(self, name, value):
        def make():
            n = self.node(unreal.MaterialExpressionScalarParameter)
            n.set_editor_property("parameter_name", name)
            n.set_editor_property("default_value", float(value))
            return (n, "")
        return self.cached(("s", name), make)

    def vector(self, name, rgb):
        def make():
            n = self.node(unreal.MaterialExpressionVectorParameter)
            n.set_editor_property("parameter_name", name)
            n.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
            return (n, "")
        return self.cached(("v", name), make)

    def const3(self, rgb):
        def make():
            n = self.node(unreal.MaterialExpressionConstant3Vector)
            n.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
            return (n, "")
        return self.cached(("c3", tuple(rgb)), make)

    def simple(self, key, cls):
        return self.cached(key, lambda: (self.node(cls), ""))

    def camera_vector(self):
        return self.simple("camvec", unreal.MaterialExpressionCameraVectorWS)

    def vertex_normal(self):
        return self.simple("vnorm", unreal.MaterialExpressionVertexNormalWS)

    def time(self):
        return self.simple("time", unreal.MaterialExpressionTime)

    def instance_random(self):
        return self.simple("pir", unreal.MaterialExpressionPerInstanceRandom)

    def instance_data(self, index, default=0.0):
        def make():
            n = self.node(unreal.MaterialExpressionPerInstanceCustomData)
            try_set(n, "data_index", index)
            try_set(n, "const_default_value", float(default), quiet=True)
            return (n, "")
        return self.cached(("picd", index), make)

    def local_position(self):
        return self.simple("prepos", unreal.MaterialExpressionPreSkinnedPosition)

    def camera_relative_position(self):
        """Vi tri the gioi tru vi tri camera (cm) - kieu float thuong, khong phai LWC."""
        def make():
            n = self.node(unreal.MaterialExpressionWorldPosition)
            v = enum_value(unreal.WorldPositionIncludedOffsets, "WPT_CAMERA_RELATIVE", "WPT_CameraRelative")
            if v is None or not try_set(n, "world_position_shader_offset", v):
                raise RuntimeError("Ban engine nay khong co WorldPosition 'Camera Relative'")
            return (n, "")
        return self.cached("campos", make)

    def tangent_ws(self):
        """Huong tang tuyen (chieu tang cua U) trong khong gian the gioi."""
        def make():
            c = self.node(unreal.MaterialExpressionConstant3Vector)
            c.set_editor_property("constant", unreal.LinearColor(1.0, 0.0, 0.0, 1.0))
            n = self.node(unreal.MaterialExpressionTransform)
            n.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
            n.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
            if not _connect(c, [""], n, ["", "Input"]):
                raise RuntimeError(f"{self.name}: khong noi duoc node Transform")
            return (n, "")
        return self.cached("tangent", make)

    def bitangent_ws(self):
        """Huong truc V cua khong gian tiep tuyen trong the gioi (biet "len" o UV la +V hay -V)."""
        def make():
            c = self.node(unreal.MaterialExpressionConstant3Vector)
            c.set_editor_property("constant", unreal.LinearColor(0.0, 1.0, 0.0, 1.0))
            n = self.node(unreal.MaterialExpressionTransform)
            n.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
            n.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
            if not _connect(c, [""], n, ["", "Input"]):
                raise RuntimeError(f"{self.name}: khong noi duoc node Transform")
            return (n, "")
        return self.cached("bitangent", make)

    def tex(self, name, uv=None):
        """TextureSample chuan; uv = (node, output) hoac None (UV0)."""
        kind = TEXTURES[name]
        n = self.node(unreal.MaterialExpressionTextureSample, -800)
        n.set_editor_property("texture", self.textures[name])
        n.set_editor_property("sampler_type", TEX_KIND[kind][3])
        mode = enum_value(unreal.SamplerSourceMode, "SSM_WRAP_WORLD_GROUP_SETTINGS")
        if mode is not None:
            try_set(n, "sampler_source", mode, quiet=True)
        src = uv or self.uv(0)
        if not _connect(src[0], [src[1]], n, ["UVs", "Coordinates"]):
            raise RuntimeError(f"{self.name}: khong noi duoc UV vao {name}")
        return n

    def math2(self, cls, a, b):
        n = self.node(cls, -950)
        if not _connect(a[0], [a[1]], n, ["A"]) or not _connect(b[0], [b[1]], n, ["B"]):
            raise RuntimeError(f"{self.name}: khong noi duoc node {cls.__name__}")
        return (n, "")

    # -- node Custom
    def custom(self, desc, code, inputs, size=3, extra=()):
        n = self.node(unreal.MaterialExpressionCustom, -400)
        n.set_editor_property("description", desc)
        n.set_editor_property("code", code)
        n.set_editor_property("output_type", _out_type(size))
        ins = []
        for name, _ in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", name)
            ins.append(ci)
        n.set_editor_property("inputs", ins)
        if extra:
            outs = []
            for name, sz in extra:
                co = unreal.CustomOutput()
                co.set_editor_property("output_name", name)
                co.set_editor_property("output_type", _out_type(sz))
                outs.append(co)
            n.set_editor_property("additional_outputs", outs)
        for name, (src, out) in inputs:
            if not _connect(src, [out] + ([""] if out == "RGB" else []), n, [name]):
                raise RuntimeError(f"{self.name}: khong noi duoc dau vao {name} cua node {desc}")
        return n

    def shade(self, desc, body, inputs, outputs):
        """body: HLSL gan cac bien trong 'outputs' = [(bien, MaterialProperty, so kenh), ...].
        Mot node Custom nhieu dau ra (Additional Outputs); engine khong ho tro thi tach thanh nhieu node.
        Dau ra co MaterialProperty = None (engine khong cho Python noi) duoc bo qua."""
        skipped = [v for v, prop, _ in outputs if prop is None]
        if skipped:
            log(f"{self.name}: dung gia tri mac dinh cua engine cho {', '.join(skipped)}")
        outputs = [o for o in outputs if o[1] is not None]
        first_var, first_prop, first_size = outputs[0]
        rest = outputs[1:]
        if _EXTRA_OUTPUTS_OK[0] is not False:
            try:
                code = body + "".join(f"\nOut_{v} = {v};" for v, _, _ in rest) + f"\nreturn {first_var};"
                n = self.custom(desc, code, inputs, first_size, [(f"Out_{v}", s) for v, _, s in rest])
                ok = self._out(n, ["", "return"], first_prop)
                for v, prop, _ in rest:
                    ok = ok and self._out(n, [f"Out_{v}"], prop)
                if ok:
                    _EXTRA_OUTPUTS_OK[0] = True
                    return
                mel.delete_material_expression(self.mat, n)
            except Exception as ex:  # noqa: BLE001
                warn(f"{self.name}: node Custom nhieu dau ra khong dung duoc ({ex}), tach node")
            _EXTRA_OUTPUTS_OK[0] = False
        for v, prop, size in outputs:
            n = self.custom(f"{desc}_{v}", body + f"\nreturn {v};", inputs, size)
            if not self._out(n, [""], prop):
                raise RuntimeError(f"{self.name}: khong noi duoc {prop}")

    def _out(self, node, names, prop):
        for nm in names:
            try:
                if mel.connect_material_property(node, nm, prop):
                    return True
            except Exception:  # noqa: BLE001
                pass
        return False

    def out(self, src, prop):
        if not self._out(src[0], [src[1], ""], prop):
            raise RuntimeError(f"{self.name}: khong noi duoc {prop}")

    def finish(self, usages=(), **props):
        for k, v in props.items():
            try_set(self.mat, k, v)
        for flag in usages:
            try_set(self.mat, flag, True)
        try:
            mel.layout_material_expressions(self.mat)
        except Exception:  # noqa: BLE001 - chi de sap xep cho dep
            pass
        mel.recompile_material(self.mat)
        eal.save_loaded_asset(self.mat)
        log(f"vat lieu {self.name}")
        return self.mat


# ------------------------------------------------------------------------------------------
# 4. Thu vien HLSL dung chung (struct trong node Custom: ham bam khong dung sin, xung da loc chong
#    rang cua, gon song mua, be mat uot)
# ------------------------------------------------------------------------------------------

LIB = r"""
struct TKLib
{
    float H12(float2 p)
    {
        float3 p3 = frac(float3(p.xyx) * 0.1031);
        p3 += dot(p3, p3.yzx + 33.33);
        return frac((p3.x + p3.y) * p3.z);
    }
    float2 H22(float2 p)
    {
        float3 p3 = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973));
        p3 += dot(p3, p3.yzx + 33.33);
        return frac((p3.xx + p3.yz) * p3.zy);
    }
    float3 H33(float3 p3)
    {
        p3 = frac(p3 * float3(0.1031, 0.1030, 0.0973));
        p3 += dot(p3, p3.yxz + 33.33);
        return frac((p3.xxy + p3.yxx) * p3.zyx);
    }
    float3 Hue(float h)
    {
        return saturate(abs(frac(h + float3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0);
    }
    float Luma(float3 c)
    {
        return dot(c, float3(0.2126, 0.7152, 0.0722));
    }
    float PulseInt(float x, float a, float b)
    {
        return floor(x) * (b - a) + clamp(frac(x), a, b) - a;
    }
    // Xung tuan hoan [a, b] (chu ky 1) loc theo do rong diem anh w: o xa tu thanh gia tri trung binh.
    float Pulse(float x, float a, float b, float w)
    {
        w = max(w, 1e-4);
        return saturate((PulseInt(x + 0.5 * w, a, b) - PulseInt(x - 0.5 * w, a, b)) / w);
    }
    float3 ScaleN(float3 n, float s)
    {
        return normalize(float3(n.xy * s, max(n.z, 1e-3)));
    }
    float Dots(float2 x, float radius, float w)
    {
        float2 f = frac(x) - 0.5;
        float sharp = saturate((radius - length(f)) / max(w, 1e-3) + 0.5);
        return lerp(sharp, 3.14159 * radius * radius, saturate(w * 2.0 - 0.3));
    }
    float2 Ripples(float2 p, float t, float amount)
    {
        float2 acc = float2(0.0, 0.0);
        [unroll] for (int layer = 0; layer < 2; layer++)
        {
            float2 q = p * 2.3 + layer * float2(0.37, 0.71);
            float2 c = floor(q);
            [unroll] for (int j = -1; j <= 1; j++)
            {
                [unroll] for (int i = -1; i <= 1; i++)
                {
                    float2 cell = c + float2(i, j);
                    float2 r = H22(cell + layer * 19.0);
                    float cyc = t * (0.9 + 0.5 * r.y) + r.x;
                    float life = frac(cyc);
                    float on = step(H12(cell + floor(cyc) * 3.7 + layer * 5.0), amount);
                    float2 d = q - (cell + 0.15 + 0.7 * r);
                    float dist = length(d);
                    float x = dist - life * 0.8;
                    float fade = (1.0 - life) * (1.0 - life);
                    acc += d / max(dist, 1e-4) * (sin(x * 38.0) * exp(-x * x * 80.0) * fade * on);
                }
            }
        }
        return acc * 0.3;
    }
    void Wet(inout float3 albedo, inout float rough, inout float3 n, inout float spec, float porosity, float wet,
             float puddle, float2 ripple)
    {
        float w = saturate(wet);
        albedo *= lerp(1.0, 1.0 - 0.55 * porosity, w);
        rough = lerp(rough, rough * 0.25 + 0.05, w);
        n = normalize(lerp(n, float3(0.0, 0.0, 1.0), w * 0.4));
        float p = saturate(puddle);
        albedo *= lerp(1.0, 0.8, p);
        rough = lerp(rough, 0.015, p);
        spec = lerp(spec, 0.25, p);
        n = normalize(lerp(n, normalize(float3(ripple, 1.0)), p));
    }
    // Vet xuoc mat kim loai son: moi o luoi (hai co: 4 va 11 o / m) co the co mot vet thang ngan, huong ngau
    // nhien. p = toa do met tren be mat, w = kich thuoc diem anh (m): o xa vet xuoc mo dan ve 0 (khong rang cua).
    float Scratches(float2 p, float w)
    {
        float acc = 0.0;
        [unroll] for (int k = 0; k < 2; k++)
        {
            float cells = k == 0 ? 4.0 : 11.0;
            float2 q = p * cells + k * 17.3;
            float2 c = floor(q);
            float2 f = q - c;
            float2 r = H22(c + k * 7.0);
            float ang = r.x * 3.14159;
            float2 d = float2(cos(ang), sin(ang));
            float2 o = f - (0.3 + 0.4 * H22(c + 3.1));
            float along = dot(o, d);
            float across = abs(o.x * d.y - o.y * d.x);
            float len = 0.15 + 0.3 * r.y;
            float m = saturate(1.0 - across / 0.012) * step(abs(along), len) * step(0.55, H12(c + 9.7));
            acc = max(acc, m * saturate(1.0 - w * cells / 0.05));
        }
        return acc;
    }
};
TKLib tk;
"""


# ------------------------------------------------------------------------------------------
# 5. Vat lieu
# ------------------------------------------------------------------------------------------

def make_paint(mpc, tx):
    """M_TokyoPaint: Color, Roughness, Metallic, Glow, GlowAtNight (dung cho ATokyoCity/ATokyoInterior)."""
    b = MatBuilder("M_TokyoPaint", mpc, tx)
    b.out(b.vector("Color", (0.5, 0.5, 0.5)), MP.MP_BASE_COLOR)
    b.out(b.scalar("Roughness", 0.6), MP.MP_ROUGHNESS)
    b.out(b.scalar("Metallic", 0.0), MP.MP_METALLIC)
    glow = b.custom("Glow", "return Glow * GlowScale * lerp(1.0, Night, saturate(GlowAtNight));",
                    [("Glow", b.vector("Glow", (0.0, 0.0, 0.0))), ("GlowAtNight", b.scalar("GlowAtNight", 0.0)),
                     ("Night", b.mpc_param("Night")), ("GlowScale", b.scalar("GlowScale", 50.0))])
    b.out((glow, ""), MP.MP_EMISSIVE_COLOR)
    return b.finish(("used_with_instanced_static_meshes", "used_with_skeletal_mesh"))


# ---- Do vat thanh pho bo tron (Tools/make_city_props.py): vat lieu co van that, khong phang ---------------
# M_TokyoProp: Color/Color2 (tron theo UV1.y, >= 2: bang 8 mau chai nuoc), Roughness, Metallic, Kind, Glow, GlowAtNight.
# UV0 = met tren be mat, UV1.x = AO nuong san. Kind: 0 son tren kim loai (vo cam, vet xuoc lo kim loai, vet chay ban),
# 1 nhua, 2 kim loai chai xuoc / nhom, 3 go (van go, lo tho), 4 da (hat, ro, loang), 5 dong (gi xanh trong khe va mat
# tren, cho hay so vao bong), 6 tam tan sang (den), 7 giay / vai (soi, det). Van nho tat dan ngoai ~14 m (khong nhieu).
PROPLIB = r"""
struct TKProp
{
    float H(float2 p)
    {
        float3 p3 = frac(float3(p.xyx) * 0.1031);
        p3 += dot(p3, p3.yzx + 33.33);
        return frac((p3.x + p3.y) * p3.z);
    }
    float VN(float2 p)
    {
        float2 i = floor(p);
        float2 f = frac(p);
        float2 u = f * f * (3.0 - 2.0 * f);
        float a = H(i);
        float b = H(i + float2(1.0, 0.0));
        float c = H(i + float2(0.0, 1.0));
        float d = H(i + float2(1.0, 1.0));
        return lerp(lerp(a, b, u.x), lerp(c, d, u.x), u.y);
    }
    float FBM(float2 p)
    {
        float s = 0.0;
        float a = 0.5;
        for (int k = 0; k < 4; k++)
        {
            s += a * VN(p);
            p = p * 2.03 + float2(17.1, 9.7);
            a *= 0.5;
        }
        return s;
    }
    float Ridge(float2 p)
    {
        return 1.0 - abs(VN(p) * 2.0 - 1.0);
    }
    // Do cao van be mat: hai lop nhieu (ty le theo truc rieng) + vong van go + soi det; trong so theo Kind
    float Height(float2 p, float4 sc, float4 w)
    {
        float r = w.x * VN(p * sc.xy) + w.y * VN(p * sc.zw);
        float g = frac((p.y * 0.6 + VN(p * float2(2.0, 0.5)) * 0.8) * 26.0);
        r += w.z * smoothstep(0.0, 0.5, g) * smoothstep(1.0, 0.6, g);
        r += w.w * (0.5 + 0.5 * sin(p.x * 691.15) * sin(p.y * 691.15));
        return r;
    }
};
TKProp tp;
"""

PROPPAINT = LIB + PROPLIB + r"""
float ao = saturate(UV1.x);
float t = UV1.y;
float k = clamp(floor(Kind + 0.5), 0.0, 7.0);
float3 PAL[8] = { float3(0.80, 0.10, 0.06), float3(0.95, 0.62, 0.08), float3(0.10, 0.42, 0.80), float3(0.18, 0.55, 0.20),
                  float3(0.92, 0.92, 0.88), float3(0.55, 0.20, 0.62), float3(0.06, 0.06, 0.07), float3(0.85, 0.40, 0.55) };
float3 c = t >= 1.5 ? PAL[(int)clamp(floor(t) - 2.0, 0.0, 7.0)] * (0.85 + 0.3 * frac(t)) : lerp(Color.rgb, Color2.rgb, saturate(t));
float dist = length(Pc) * 0.01;
float fine = saturate(1.0 - dist / 14.0);
float2 p = UV + InstRnd * 13.7;
float e = 0.0015;
float4 KS[8] = { float4(90.0, 90.0, 31.0, 31.0), float4(140.0, 140.0, 45.0, 45.0), float4(900.0, 6.0, 300.0, 3.0),
                 float4(260.0, 12.0, 40.0, 3.0), float4(9.0, 9.0, 80.0, 80.0), float4(14.0, 14.0, 37.0, 37.0),
                 float4(220.0, 220.0, 60.0, 60.0), float4(380.0, 70.0, 60.0, 60.0) };
float4 KW[8] = { float4(0.6, 0.4, 0.0, 0.0), float4(0.5, 0.5, 0.0, 0.0), float4(0.8, 0.2, 0.0, 0.0), float4(0.2, 0.1, 0.7, 0.0),
                 float4(0.6, 0.4, 0.0, 0.0), float4(0.65, 0.35, 0.0, 0.0), float4(0.7, 0.3, 0.0, 0.0), float4(0.25, 0.25, 0.0, 0.5) };
float4 ksc = KS[(int)k];
float4 kw = KW[(int)k];
float h0 = tp.Height(p, ksc, kw);
float hx = tp.Height(p + float2(e, 0.0), ksc, kw);
float hy = tp.Height(p + float2(0.0, e), ksc, kw);
float SK[8] = { 0.8, 0.4, 0.35, 2.5, 4.0, 3.0, 0.3, 1.0 };
float str = SK[(int)k] * fine;
float3 n = normalize(float3(-(hx - h0) * str, -(hy - h0) * str, 1.0));
float n1 = tp.VN(p * 3.0);
float n2 = tp.VN(p * 23.0);
float3 alb = c * (0.95 + 0.1 * n1);
float rough = Roughness;
float metal = Metallic;
float up = saturate(Nw.z);
if (k < 0.5)
{
    float scr = step(0.93, tp.VN(float2(p.x * 260.0, p.y * 9.0))) * fine * (0.4 + 0.6 * n1);
    float streak = smoothstep(0.55, 0.9, tp.VN(float2(p.x * 16.0, p.y * 1.2))) * (1.0 - up) * 0.5;
    alb = lerp(alb, float3(0.32, 0.31, 0.30), scr * 0.6);
    metal = lerp(metal, 1.0, scr * 0.6);
    alb *= 1.0 - 0.18 * streak;
    rough = rough + 0.1 * (n2 - 0.5) + 0.12 * streak;
}
else if (k < 1.5)
{
    rough = rough + 0.08 * (n2 - 0.5) + 0.1 * (1.0 - ao);
}
else if (k < 2.5)
{
    float br = lerp(0.5, tp.VN(float2(p.x * 600.0, p.y * 4.0)), fine);
    alb *= 0.9 + 0.2 * br;
    rough = rough + 0.12 * (br - 0.5) + 0.06 * n1;
}
else if (k < 3.5)
{
    alb = lerp(alb * 0.62, alb * 1.08, h0);
    rough = rough + 0.15 * (1.0 - h0);
}
else if (k < 4.5)
{
    float fl = tp.H(floor(p * 260.0));
    alb *= 0.82 + 0.3 * n1 + 0.25 * (fl - 0.5) * fine;
    alb = lerp(alb, alb * float3(1.05, 0.98, 0.9), tp.VN(p * 1.3));
    rough = rough + 0.1 * (fl - 0.5);
}
else if (k < 5.5)
{
    float pat = saturate((1.0 - ao) * 1.6 + up * 0.5 * tp.FBM(p * 6.0)
                         + smoothstep(0.6, 0.9, tp.VN(float2(p.x * 12.0, p.y * 1.5))) * 0.35 - 0.25);
    pat = saturate(pat * (0.7 + 0.6 * tp.FBM(p * 11.0)));
    float3 verd = lerp(float3(0.16, 0.36, 0.30), float3(0.30, 0.48, 0.40), n2);
    float polish = smoothstep(0.9, 1.0, ao) * (1.0 - up) * 0.35;
    alb = lerp(alb, Color2.rgb * 1.35, polish);
    alb = lerp(alb, verd, pat);
    metal = lerp(metal, 0.0, pat);
    rough = lerp(rough, 0.75, pat);
}
else if (k < 6.5)
{
    rough = rough + 0.05 * n2;
}
else
{
    float fib = lerp(0.5, tp.VN(float2(p.x * 380.0, p.y * 70.0)), fine);
    alb *= 0.93 + 0.1 * fib + 0.05 * n1;
    rough = rough + 0.15;
}
alb *= lerp(0.38, 1.0, ao);
float dustK = (k > 5.5 && k < 6.5) ? 0.0 : 1.0;
alb = lerp(alb, float3(0.42, 0.40, 0.36), up * up * 0.16 * tp.FBM(p * 4.0) * dustK);
rough = saturate(rough);
float spec = 0.5;
float poro = (k > 2.5 && k < 4.5) ? 0.6 : ((k > 6.5) ? 0.8 : 0.1);
tk.Wet(alb, rough, n, spec, poro, Wetness, 0.0, float2(0.0, 0.0));
float3 glow = Glow.rgb * GlowScale * lerp(1.0, Night, saturate(GlowAtNight)) * lerp(0.6, 1.0, ao);
if (k > 5.5 && k < 6.5) glow *= 0.85 + 0.3 * tp.VN(p * 30.0);
if (k > 6.5) glow *= 0.8 + 0.4 * lerp(0.5, tp.VN(float2(p.x * 380.0, p.y * 70.0)), fine);
float3 oBase = saturate(alb);
float oRough = rough;
float oMetal = saturate(metal);
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
float3 oEmissive = glow;
"""


def make_prop(mpc, tx):
    b = MatBuilder("M_TokyoProp", mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Nw", b.vertex_normal()), ("Pc", b.camera_relative_position()),
           ("InstRnd", b.instance_random()), ("Color", b.vector("Color", (0.5, 0.5, 0.5))),
           ("Color2", b.vector("Color2", (0.4, 0.4, 0.4))), ("Roughness", b.scalar("Roughness", 0.5)),
           ("Metallic", b.scalar("Metallic", 0.0)), ("Kind", b.scalar("Kind", 0.0)),
           ("Glow", b.vector("Glow", (0.0, 0.0, 0.0))), ("GlowAtNight", b.scalar("GlowAtNight", 0.0)),
           ("GlowScale", b.scalar("GlowScale", 50.0)), ("Night", b.mpc_param("Night")), ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Prop", PROPPAINT, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                     ("oMetal", MP.MP_METALLIC, 1), ("oNormal", MP.MP_NORMAL, 3),
                                     ("oAO", MP.MP_AMBIENT_OCCLUSION, 1), ("oSpec", MP.MP_SPECULAR, 1),
                                     ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_instanced_static_meshes", "used_with_nanite"))


# ---- Poster giay dan tuong: o atlas theo PerInstanceCustomData 0 (C++ dat tu "posters"; am/thieu = PerInstanceRandom), soi giay, nep nhan, phai nang, ban, mep rach (masked),
# goc duoi bay phan phat theo gio (WPO doc phap tuyen, UV1.x = do tu do cua giay: 0 o mep dan bang dinh)
POSTER_UV = r"""
float cell = CellData >= -0.5 ? clamp(floor(CellData + 0.5), 0.0, 7.0) : floor(InstRnd * 7.999);
float2 c = float2(fmod(cell, 4.0), floor(cell / 4.0));
float2 uv = saturate(UV) * 0.985 + 0.0075;
return (c + uv) * float2(0.25, 0.5);
"""

POSTER = LIB + PROPLIB + r"""
float dist = length(Pc) * 0.01;
float fine = saturate(1.0 - dist / 10.0);
float2 p = UV * float2(0.45, 0.90) + InstRnd * 7.3;
float fade = 0.25 + 0.6 * frac(InstRnd * 13.1);
float age = frac(InstRnd * 5.7);
float3 col = PC;
float l = tk.Luma(col);
col = lerp(col, lerp(float3(l, l, l), float3(0.85, 0.80, 0.68) * (0.5 + 0.5 * l), 0.5), fade * 0.55);
col = lerp(col, float3(0.93, 0.91, 0.85), fade * 0.18);
float fib = tp.VN(float2(p.x * 420.0, p.y * 90.0));
float cr = tp.Ridge(p * 11.0) * 0.6 + tp.Ridge(p * 23.0 + 3.1) * 0.4;
float crease = smoothstep(0.82, 0.98, cr) * (0.3 + 0.7 * age);
col *= 0.94 + 0.08 * lerp(0.5, fib, fine);
col *= 1.0 - 0.10 * crease;
float2 d2 = min(UV, 1.0 - UV);
float edge = min(d2.x, d2.y);
float dirt = (1.0 - smoothstep(0.0, 0.08, edge)) * 0.25 + smoothstep(0.6, 0.95, tp.VN(float2(p.x * 9.0, p.y * 0.8))) * 0.18 * age;
col *= 1.0 - dirt;
float torn = 0.004 + (0.012 + 0.03 * age * age) * tp.FBM(UV * float2(22.0, 11.0) + InstRnd * 31.0);
float mask = step(torn, edge);
float corner = length((UV - float2(1.0, 1.0)) * float2(1.0, 0.5));
mask *= step(0.12 * age * age + 0.02 * tp.VN(UV * 40.0), corner);
float e = 0.002;
float2 px = p + float2(e, 0.0);
float2 py = p + float2(0.0, e);
float hx = tp.Ridge(px * 11.0) * 0.6 + tp.Ridge(px * 23.0 + 3.1) * 0.4;
float hy = tp.Ridge(py * 11.0) * 0.6 + tp.Ridge(py * 23.0 + 3.1) * 0.4;
float str = (0.6 + 1.4 * age) * fine * 8.0;
float3 n = normalize(float3(-(hx - cr) * str, -(hy - cr) * str, 1.0));
float rough = 0.72 + 0.1 * fib;
float spec = 0.4;
tk.Wet(col, rough, n, spec, 0.9, Wetness * 1.2, 0.0, float2(0.0, 0.0));
float3 oBase = col;
float oRough = rough;
float3 oNormal = n;
float oSpec = spec;
float oMask = mask;
"""

POSTER_WPO = r"""
float w = UV1.x;
float ph = InstRnd * 6.2832;
float gust = 0.5 + 0.5 * sin(TimeS * 0.43 + ph) * sin(TimeS * 0.29 + ph * 1.7);
float wind = max(Wind, 0.12);
float flap = sin(TimeS * (5.0 + 2.0 * InstRnd) + ph + UV.x * 2.5 - UV.y * 3.0) * 0.6 + sin(TimeS * 11.3 + ph * 2.0 + UV.x * 7.0) * 0.25;
float amt = clamp(w * wind * (1.0 + 2.5 * gust) * (2.2 + 1.6 * flap), -4.0, 15.0);
return Nw * amt;
"""


def make_poster(mpc, tx):
    b = MatBuilder("M_TokyoPoster", mpc, tx)
    uvn = b.custom("PosterUV", POSTER_UV, [("UV", b.uv(0)), ("InstRnd", b.instance_random()),
                                           ("CellData", b.instance_data(0, -1.0))], 2)
    pc = b.tex("T_Posters_C", (uvn, ""))
    ins = [("UV", b.uv(0)), ("Pc", b.camera_relative_position()), ("InstRnd", b.instance_random()), ("PC", (pc, "RGB")),
           ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Poster", POSTER, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                    ("oNormal", MP.MP_NORMAL, 3), ("oSpec", MP.MP_SPECULAR, 1),
                                    ("oMask", MP.MP_OPACITY_MASK, 1)])
    w = b.custom("PosterWind", POSTER_WPO, [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Nw", b.vertex_normal()),
                                             ("InstRnd", b.instance_random()), ("TimeS", b.time()),
                                             ("Wind", b.mpc_param("Wind"))])
    b.out((w, ""), MP.MP_WORLD_POSITION_OFFSET)
    return b.finish(("used_with_instanced_static_meshes", "used_with_nanite"), blend_mode=unreal.BlendMode.BLEND_MASKED,
                    two_sided=True, opacity_mask_clip_value=0.5, max_world_position_offset_displacement=20.0)


# ---- Rem vai noren: vai canvas (det, soi to), 5 mau nhuom theo PerInstanceRandom, hoa van tron + vien (khong chu),
# vai mong xuyen sang (two sided foliage); lay theo gio (WPO, UV1.x = do tu do: 0 o thanh treo)
CLOTH = LIB + PROPLIB + r"""
float dist = length(Pc) * 0.01;
float fine = saturate(1.0 - dist / 10.0);
float pick = floor(InstRnd * 4.999);
float3 base = pick < 0.5 ? float3(0.035, 0.06, 0.16) : (pick < 1.5 ? float3(0.30, 0.04, 0.03)
            : (pick < 2.5 ? float3(0.80, 0.78, 0.72) : (pick < 3.5 ? float3(0.14, 0.09, 0.06) : float3(0.03, 0.03, 0.035))));
float3 ink = (pick > 1.5 && pick < 2.5) ? float3(0.05, 0.08, 0.20) : float3(0.88, 0.86, 0.80);
float2 q = float2(UV.x * 1.2, UV.y * 0.6);
float rr = length(q - float2(0.6, 0.30));
float emb = smoothstep(0.155, 0.15, rr) * smoothstep(0.105, 0.11, rr) + smoothstep(0.06, 0.055, rr) * step(frac(InstRnd * 7.0), 0.5);
float band = step(0.52, q.y) * step(q.y, 0.555);
float pm = saturate(emb + band);
float2 wv = q * 160.0;
float sx = sin(wv.x * 6.2832);
float sy = sin(wv.y * 6.2832);
float weave = 0.5 + 0.5 * sx * sy;
float slub = tp.VN(float2(q.x * 30.0, q.y * 300.0));
float3 col = lerp(base, ink, pm);
col *= 0.9 + 0.12 * lerp(0.5, weave, fine) + 0.06 * slub;
col *= 0.82 + 0.18 * saturate(UV.y * 8.0);
float l = tk.Luma(col);
col = lerp(col, float3(l, l, l) * float3(1.0, 0.97, 0.9), frac(InstRnd * 3.3) * 0.25);
float3 n = normalize(float3(cos(wv.x * 6.2832) * sy * 0.25 * fine, sx * cos(wv.y * 6.2832) * 0.25 * fine, 1.0));
float rough = 0.85;
float spec = 0.35;
tk.Wet(col, rough, n, spec, 1.0, Wetness * 1.3, 0.0, float2(0.0, 0.0));
float3 oBase = col;
float oRough = rough;
float3 oNormal = n;
float oSpec = spec;
float3 oSSS = col * 0.6;
"""

CLOTH_WPO = r"""
float w = UV1.x;
float ph = InstRnd * 6.2832 + UV1.y * 2.1;
float wind = max(Wind, 0.1);
float gust = 0.55 + 0.45 * sin(TimeS * 0.37 + ph) * sin(TimeS * 0.21 + ph * 0.7);
float sw = sin(TimeS * 1.6 + ph) * 0.7 + sin(TimeS * 3.7 + ph * 1.3 + UV.x * 5.0) * 0.3;
float amt = clamp(w * wind * gust * (6.0 + 10.0 * sw), -25.0, 25.0);
return Nw * amt + float3(0.0, 0.0, abs(amt) * 0.15 * w);
"""


def make_cloth(mpc, tx):
    b = MatBuilder("M_TokyoCloth", mpc, tx)
    ins = [("UV", b.uv(0)), ("Pc", b.camera_relative_position()), ("InstRnd", b.instance_random()),
           ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Cloth", CLOTH, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                  ("oNormal", MP.MP_NORMAL, 3), ("oSpec", MP.MP_SPECULAR, 1),
                                  ("oSSS", MP.MP_SUBSURFACE_COLOR, 3)])
    w = b.custom("ClothWind", CLOTH_WPO, [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Nw", b.vertex_normal()),
                                           ("InstRnd", b.instance_random()), ("TimeS", b.time()),
                                           ("Wind", b.mpc_param("Wind"))])
    b.out((w, ""), MP.MP_WORLD_POSITION_OFFSET)
    return b.finish(("used_with_instanced_static_meshes", "used_with_nanite"),
                    shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True,
                    max_world_position_offset_displacement=30.0)


# ---- Mat tien -----------------------------------------------------------------------------
# UV0 = (met theo chu vi, -do cao), UV1 = (kieu 0..7, cua hang 0/1), UV2 = (do cao mai, do cao chan), VC.r = so ngau nhien
# Kieu: 0 nha rieng, 1 chung cu, 2 nha pho, 3 van phong, 4 thap kinh, 5 den chua, 6 nha ga, 7 trung tam mua sam.
# Kinh: moi toa mot loai (trong low-e, phan quang xanh, dong/xam, guong bac, kinh thuong), phan xa kieu kim loai
# voi F0 cua lop phu. Kinh nam lui vao tuong (do sau theo kieu nha) nen nhin xien thay ma cua. Noi that (interior
# mapping) chi tinh o diem anh kinh du gan; ty le phong bat den doi theo gio. Khung cua hinh hoc that (mullion,
# khung, bau cua) do ATokyoFacadeDetail dat bang instance, khop luoi cua so nay (build_tiles.py tinh cung cong thuc).
FACADE = LIB + r"""
float h = abs(UV.y);
float u = UV.x;
int si = (int)clamp(floor(UV1.x + 0.5), 0.0, 7.0);
float shop = step(0.5, UV1.y);
float roofZ = UV2.x;
float baseZ = UV2.y;
// Mau dinh la so 8 bit, giong nhau o moi dinh cua toa; noi suy qua tam giac co the lech ~1e-7 ma ham bam H12 khuech
// dai thanh nhieu lap lanh theo diem anh (TSR thanh nhap nhay): lam tron ve buoc 1/255 de moi diem anh cung mot so.
float seedV = floor(Seed.r * 255.0 + 0.5) / 255.0;
float r1 = frac(seedV * 7.31);
float r2 = frac(seedV * 3.17);
float r3 = frac(seedV * 13.7);
float dist = length(Pc) * 0.01;
float ndv = saturate(abs(dot(Nw, Vw)));
float fw = max(dist * PixelAngle / max(ndv, 0.25), 1e-4);
// Huong "len" cua the gioi trong khong gian tiep tuyen (dau cua truc V tuy cach nhap UV)
float sY = Bw.z >= 0.0 ? 1.0 : -1.0;

float3 colA[8] = { float3(0.56, 0.53, 0.47), float3(0.62, 0.58, 0.50), float3(0.36, 0.29, 0.22), float3(0.42, 0.43, 0.45),
                   float3(0.16, 0.18, 0.20), float3(0.45, 0.07, 0.03), float3(0.47, 0.47, 0.46), float3(0.58, 0.56, 0.52) };
float3 colB[8] = { float3(0.40, 0.37, 0.33), float3(0.44, 0.35, 0.27), float3(0.52, 0.48, 0.42), float3(0.24, 0.25, 0.27),
                   float3(0.30, 0.32, 0.34), float3(0.30, 0.17, 0.09), float3(0.38, 0.40, 0.42), float3(0.27, 0.27, 0.29) };
float spacingT[8] = { 3.0, 3.4, 2.7, 1.8, 1.5, 4.0, 4.0, 6.0 };
float wFracT[8]   = { 0.42, 0.66, 0.60, 0.80, 0.94, 0.0, 0.88, 0.30 };
float zLoT[8]     = { 0.30, 0.06, 0.30, 0.22, 0.04, 0.0, 0.22, 0.40 };
float zHiT[8]     = { 0.76, 0.80, 0.80, 0.86, 0.97, 0.0, 0.90, 0.72 };
float floorT[8]   = { 2.9, 2.95, 3.0, 3.8, 3.9, 4.0, 5.0, 4.6 };
float roomWT[8]   = { 1.0, 1.0, 1.0, 3.0, 4.0, 1.0, 2.0, 2.0 };
float roomDT[8]   = { 3.5, 4.5, 4.0, 7.0, 9.0, 4.0, 8.0, 9.0 };
float wallKT[8]   = { 0.0, 1.0, 1.0, 2.0, 2.0, 0.0, 2.0, 2.0 };
// Ti le phong dung den trang/lanh (nha o Nhat dung nhieu den LED trang), ti le phong bat den ban ngay / ban dem
float coolT[8]    = { 0.35, 0.45, 0.40, 0.90, 0.92, 0.0, 0.92, 0.85 };
float litDayT[8]  = { 0.10, 0.12, 0.15, 0.85, 0.88, 0.0, 0.95, 0.92 };
float litNightT[8] = { 0.60, 0.65, 0.70, 0.55, 0.50, 0.0, 0.90, 0.80 };
// Do sau kinh lui vao trong mat tuong (m)
float recessT[8]  = { 0.14, 0.12, 0.14, 0.10, 0.03, 0.0, 0.10, 0.10 };
bool office = (si == 3 || si == 4 || si == 6 || si == 7);

// ---- tuong: gach men / tam op / vua phun
float wk = wallKT[si];
if (si == 0 && r3 > 0.75) wk = 2.0;
if (si == 1 && r3 > 0.70) wk = 0.0;
if (si == 2 && r3 > 0.60) wk = 0.0;
float wS = wk < 0.5 ? 1.0 : 0.0;
float wT = (wk > 0.5 && wk < 1.5) ? 1.0 : 0.0;
float wP = wk > 1.5 ? 1.0 : 0.0;
float bright = (TileC * wT + PanelC * wP + PlasC * wS) * 2.0;
float3 wN = normalize(TileN * wT + PanelN * wP + PlasN * wS);
float3 wM = TileM * wT + PanelM * wP + PlasM * wS;
float3 tint = lerp(colA[si], colB[si], r1) * (0.88 + 0.24 * r2);
// ---- pha mau theo toa (them vao mau goc, khong thay): mau nhan hai hoa - gach nung, kem am, xanh xam la, xanh bui,
// hong dat, vang mu tat, tim khoi, nga; giu do sang cua mau goc, nha o pha dam hon van phong
float3 accT[8] = { float3(0.66, 0.42, 0.32), float3(0.70, 0.62, 0.46), float3(0.44, 0.52, 0.47), float3(0.42, 0.48, 0.58),
                   float3(0.68, 0.50, 0.47), float3(0.66, 0.55, 0.32), float3(0.55, 0.47, 0.58), float3(0.74, 0.70, 0.64) };
int ai = (int)clamp(floor(frac(seedV * 29.3) * 8.0), 0.0, 7.0);
float accAmt = si == 5 ? 0.0 : (si <= 2 ? 0.5 + 0.35 * r2 : 0.18 + 0.2 * r2);
float3 accC = accT[ai] * lerp(tk.Luma(tint) / max(tk.Luma(accT[ai]), 1e-3), 1.0, 0.45);
float3 tint0 = tint;
tint = lerp(tint, accC * 1.08, accAmt);
float3 podC = accT[(ai + 3) % 8] * (tk.Luma(tint0) / max(tk.Luma(accT[(ai + 3) % 8]), 1e-3)) * 0.78;
float podOn = si == 5 ? 0.0 : step(0.4, frac(seedV * 17.9));
float slabOn = si == 5 ? 0.0 : step(0.35, r3) * (si <= 2 ? 1.0 : step(0.7, r1));
float3 wall = tint * bright * (0.9 + 0.2 * Nz.r);
float wallR = wM.g;
float wallAO = wM.r;
float nearGround = saturate(1.0 - (h - baseZ) / 1.2);
float nearTop = saturate(1.0 - (roofZ - h) / 2.5);
float dirt = saturate(Grime.r * (0.5 + 0.9 * nearTop) + Grime.g * 0.3 + nearGround * 0.6 * Grime.b) * (0.3 + 0.55 * r2);
wall *= lerp(1.0, 0.6, dirt);
wallR = saturate(wallR + 0.12 * dirt);
wall *= lerp(0.7, 1.0, saturate((h - baseZ) / 0.5));

// ---- tang va cua so
float fh = floorT[si];
float g0 = shop > 0.5 ? 4.2 : fh;
float lvF = h < g0 ? h / g0 : 1.0 + (h - g0) / fh;
float lv = floor(lvF);
float curFH = lv < 1.0 ? g0 : fh;
float floorBase = lv < 1.0 ? 0.0 : g0 + (lv - 1.0) * fh;
// dai chan de tang tret (mau bo tro toi hon) + go san / lan can ban cong sang mau be tong tung tang
float podium = podOn * (1.0 - step(1.0, lvF)) * step(baseZ + 0.05, h);
float slab = slabOn * step(1.0, lvF) * step(h, roofZ - 0.25) * tk.Pulse(h - floorBase, 0.0, 0.2, fw);
float3 wallUnit = wall / max(tint, 0.02);
wall = lerp(wall, wallUnit * podC, podium);
wall = lerp(wall, wallUnit * lerp(tint, float3(0.80, 0.79, 0.76), 0.75), slab);
float wy = fw / curFH;
float sp = spacingT[si];
float xw = u / sp;
float colI = floor(xw);
float wx = fw / sp;
float hw = 0.5 * wFracT[si];
float zLo = zLoT[si];
float zHi = zHiT[si];
float isShopFloor = shop * (1.0 - step(1.0, lvF));
float wr = tk.H12(float2(colI, lv) + seedV * 57.3);
float keepW = (si <= 2) ? step(0.12, frac(wr * 7.7)) : 1.0;
float winGate = step(0.01, hw) * step(floorBase + zHi * curFH, roofZ - 0.3) * step(baseZ + 0.3, floorBase + zLo * curFH)
              * keepW * (1.0 - isShopFloor);
float frameW = 0.06;
// lo cua o mat tuong (gom ca khung)
float winOuter = tk.Pulse(xw, 0.5 - hw, 0.5 + hw, wx) * tk.Pulse(lvF, zLo, zHi, wy) * winGate;

// ---- vet nuoc mua chay xuong tu bau cua so (vet ban doc duoi moi cua so)
float wBot = floorBase + zLo * curFH;
float underW = winGate * step(h, wBot) * exp(-max(wBot - h, 0.0) / 1.1) * tk.Pulse(xw, 0.5 - hw * 0.9, 0.5 + hw * 0.9, wx);
float streak = saturate(Grime.r * 1.6) * underW * (0.35 + 0.65 * r2);
wall *= lerp(1.0, 0.62, streak);
wallR = saturate(wallR + 0.08 * streak);

// ---- mat tien cua hang tang tret
float sy = h / g0;
float swy = fw / g0;
float shopV = tk.Pulse(sy, 0.03, 0.74, swy);
float mull = tk.Pulse(u / 2.4, 0.0, 0.03, fw / 2.4);
float shut = step(0.86, tk.H12(float2(floor(u / 7.0), seedV * 31.0)));
float shopGlass = isShopFloor * shopV * (1.0 - mull) * (1.0 - shut);
float shopShutter = isShopFloor * shopV * shut;
float shopMull = isShopFloor * shopV * mull * (1.0 - shut);
float fascia = isShopFloor * tk.Pulse(sy, 0.78, 0.999, swy);
float fasciaLed = isShopFloor * tk.Pulse(sy, 0.775, 0.79, swy) * (1.0 - shut);

// ---- huong nhin trong khong gian mat tuong: x doc tuong, y len, z ra ngoai (tia nhin vao tuong co z am)
float3 Tt = Tw - Nw * dot(Tw, Nw);
Tt = Tt / max(length(Tt), 1e-4);
float3 rdW = -Vw;
float3 rd = float3(dot(rdW, Tt), rdW.z, dot(rdW, Nw));
rd.z = min(rd.z, -0.03);

// ---- do sau cua so: kinh nam lui vao trong tuong; nhin xien thay ma cua (ban le) che mot phan kinh
float recessD = recessT[si];
float2 pOff = clamp(rd.xy * (recessD / max(-rd.z, 0.05)), -1.5, 1.5);
float2 wC = float2((colI + 0.5) * sp, floorBase + 0.5 * (zLo + zHi) * curFH);
float2 wH = float2(hw * sp, 0.5 * (zHi - zLo) * curFH);
float2 q1 = float2(u, h) - wC + pOff;
float2 inR2 = saturate((wH - abs(q1)) / fw + 0.5);
float inRecess = inR2.x * inR2.y * winOuter;
float2 wHin = max(wH - frameW, 0.0);
float2 inG2 = saturate((wHin - abs(q1)) / fw + 0.5);
float glassR = inG2.x * inG2.y;
float muntin = (si <= 2) ? saturate((0.4 * frameW - abs(q1.x)) / fw + 0.5) : 0.0;
float glassW = glassR * (1.0 - muntin) * inRecess;
float frameM = saturate(inRecess - glassW);
float reveal = saturate(winOuter - inRecess);
float2 over = max(abs(q1) - wH, 0.0);
float3 revealN = over.x >= over.y ? normalize(float3(-sign(q1.x), 0.0, 0.35)) : normalize(float3(0.0, -sign(q1.y) * sY, 0.35));

// ---- phong sau kinh: kich thuoc, den (tinh truoc de dung ca o gan lan o xa)
bool shopRoom = isShopFloor > 0.5;
float RW = shopRoom ? 7.0 : sp * roomWT[si];
float RH = curFH;
float RD = shopRoom ? 9.0 : roomDT[si];
float u2 = u + pOff.x;
float h2 = h + pOff.y;
float roomI = floor(u2 / RW);
float roomId = roomI * 1.37 + lv * 131.0 + seedV * 977.0;
float rr = tk.H12(float2(roomId, seedV * 13.1));
float rr2 = tk.H12(float2(roomId * 1.7, 3.3));
float rr3 = tk.H12(float2(roomId, 7.9));
float litChance = saturate(lerp(litDayT[si], litNightT[si], Night) * LitFraction / 0.6);
float isLit = shopRoom ? (1.0 - shut) : step(rr, litChance);
float3 lampWarm = float3(1.0, 0.74, 0.48);
float3 lampNeutral = float3(1.0, 0.94, 0.86);
float3 lampCool = float3(0.86, 0.93, 1.0);
float3 lampC = shopRoom ? float3(1.0, 0.96, 0.90) : (rr2 < coolT[si] ? lerp(lampNeutral, lampCool, step(0.5, rr3)) : lampWarm);
float roomGain = shopRoom ? 1.0 : lerp(0.55, 1.25, frac(rr3 * 3.7));
float glowK = (shopRoom ? ShopGlow : WindowGlow) * roomGain;
float3 dayL = DayInterior * (1.0 - Night) * float3(0.8, 0.85, 0.95);
float3 avgAlb = shopRoom ? float3(0.50, 0.50, 0.49) : (office ? float3(0.36, 0.36, 0.37) : float3(0.42, 0.38, 0.33));
float3 avgIn = avgAlb * (isLit * lampC * glowK * (shopRoom ? 1.4 : 1.0) + dayL * 0.45);

float gm = saturate(glassW + shopGlass);
float3 interior = avgIn;
// Noi that chi tinh o diem anh la kinh va du gan; xa hon dung mau trung binh cua phong (nhe GPU, ca Lumen hit lighting)
[branch] if (gm > 0.001 && fw < 0.17)
{
    float rx = u2 - roomI * RW;
    float ry = h2 - floorBase;
    float tx = rd.x >= 0.0 ? (RW - rx) / max(rd.x, 1e-4) : rx / max(-rd.x, 1e-4);
    float ty = rd.y >= 0.0 ? (RH - ry) / max(rd.y, 1e-4) : ry / max(-rd.y, 1e-4);
    float tz = RD / max(-rd.z, 1e-4);
    float t = min(tx, min(ty, tz));
    float3 hp = float3(rx, ry, 0.0) + rd * t;
    float isBack = step(tz, t + 1e-4);
    float isSide = (1.0 - isBack) * step(tx, t + 1e-4);
    float isFlat = saturate(1.0 - isBack - isSide);
    float isCeil = isFlat * step(0.0, rd.y);
    float isFloor = isFlat - isCeil;
    float3 wallIn;
    float3 floorIn;
    float3 ceilIn;
    if (shopRoom)
    {
        wallIn = float3(0.72, 0.71, 0.69); floorIn = float3(0.52, 0.52, 0.50); ceilIn = float3(0.80, 0.80, 0.80);
    }
    else if (office)
    {
        wallIn = lerp(float3(0.62, 0.62, 0.60), float3(0.50, 0.52, 0.55), rr2);
        floorIn = lerp(float3(0.08, 0.085, 0.09), float3(0.15, 0.15, 0.16), rr3);
        ceilIn = float3(0.72, 0.72, 0.72);
    }
    else
    {
        wallIn = lerp(float3(0.66, 0.60, 0.52), float3(0.55, 0.60, 0.62), step(0.7, rr2));
        floorIn = rr3 > 0.6 ? float3(0.36, 0.32, 0.17) : float3(0.24, 0.14, 0.07);
        ceilIn = float3(0.70, 0.68, 0.64);
    }
    float3 ic = wallIn * (isBack + isSide) + floorIn * isFloor + ceilIn * isCeil;
    float2 wuv = isBack > 0.5 ? hp.xy : float2(-hp.z, hp.y);
    if (shopRoom)
    {
        // ke hang: mau hang hoa diu (bao bi that phan lon trang, xam, mau nhat), khong phai o mau sac so
        float shelf = step(hp.y, 2.0) * (isBack + isSide);
        float row = floor(hp.y / 0.45);
        float pr = tk.H12(float2(floor(wuv.x / 0.22), row) + roomId);
        float3 prod = lerp(float3(0.55, 0.54, 0.52) * (0.6 + 0.6 * frac(pr * 5.1)), tk.Hue(pr) * 0.5 + 0.2, 0.35);
        float lip = step(frac(hp.y / 0.45), 0.12);
        ic = lerp(ic, lerp(prod, float3(0.82, 0.82, 0.82), lip), shelf);
    }
    else
    {
        float pic = isBack * step(0.25 * RW, hp.x) * step(hp.x, 0.5 * RW) * step(1.2, hp.y) * step(hp.y, 1.75) * step(0.4, rr3);
        ic = lerp(ic, lerp(float3(0.3, 0.3, 0.3), tk.Hue(rr3 * 3.0), 0.4) * 0.5 + 0.05, pic);
        float door = isBack * step(0.78 * RW, hp.x) * step(hp.x, 0.92 * RW) * step(hp.y, 2.05);
        ic = lerp(ic, office ? float3(0.25, 0.25, 0.27) : float3(0.30, 0.20, 0.12), door);
    }
    // ban ghe / ke hang o giua phong (che bot tuong sau, tao chieu sau)
    float zf = RD * (office ? 0.45 : 0.6);
    float tf = zf / max(-rd.z, 1e-4);
    float3 fp = float3(rx, ry, 0.0) + rd * tf;
    float fH = office ? 1.15 : (shopRoom ? 1.0 : 0.5 + 1.2 * rr3);
    float fMask = step(tf, t) * step(0.0, fp.x) * step(fp.x, RW) * step(fp.y, fH) * step(0.0, fp.y);
    fMask *= shopRoom ? step(0.2, frac(fp.x / 2.2)) : (office ? step(0.15, frac(fp.x / 1.6)) : step(abs(fp.x / RW - (0.3 + 0.4 * rr)), 0.25));
    float3 furn = office ? float3(0.12, 0.12, 0.13) : (shopRoom ? float3(0.68, 0.68, 0.66) : float3(0.18, 0.12, 0.08));
    ic = lerp(ic, furn, fMask);
    float3 hpF = lerp(hp, fp, fMask);
    // den trong phong: tam den tran (van phong, cua hang) hoac den tron (nha o), sang ro ca ban ngay
    float shadeIn = lerp(0.45, 1.0, saturate(hpF.y / RH)) * exp(-0.08 * (-hpF.z));
    float fix = 0.0;
    if (isCeil * (1.0 - fMask) > 0.5)
    {
        if (office || shopRoom)
        {
            fix = tk.Pulse(hp.x / 1.8, 0.2, 0.8, 0.02) * tk.Pulse(-hp.z / 1.8, 0.35, 0.65, 0.02);
        }
        else
        {
            fix = step(length(float2(hp.x - RW * 0.5, -hp.z - RD * 0.5)), 0.22);
        }
    }
    // anh sang ban ngay vao phong giam nhanh theo chieu sau
    float3 dayIn = dayL * exp(-0.22 * (-hpF.z));
    float3 full = ic * shadeIn * (isLit * lampC * glowK + dayIn) + fix * isLit * lampC * glowK * 18.0;
    float tv = (1.0 - isLit) * (office ? 0.0 : step(0.86, rr2)) * (1.0 - fMask);
    full += tv * float3(0.35, 0.45, 0.9) * WindowGlow * 0.12 * (0.6 + 0.4 * sin(TimeS * 11.0 + roomId)) * Night;
    // rem cua (nha o), rem la sach (mot phan van phong, keo xuong vua phai)
    if (!shopRoom)
    {
        float wv = saturate((ry - zLo * RH) / max((zHi - zLo) * RH, 0.1));
        float blindF = office ? step(0.7, rr3) * (0.15 + 0.45 * frac(rr3 * 5.3)) : 0.0;
        float blind = step(1.0 - blindF, wv) * step(0.001, blindF);
        float slats = 0.7 + 0.3 * tk.Pulse(ry / 0.05, 0.0, 0.7, fw / 0.05);
        float across = saturate((q1.x + wH.x) / max(2.0 * wH.x, 0.01));
        float curtain = office ? 0.0 : step((0.15 + 0.7 * rr3) * 0.5, abs(across - 0.5));
        float lace = office ? 0.0 : step(0.5, frac(rr3 * 7.1)) * 0.55;
        float3 curtC = lerp(float3(0.72, 0.68, 0.60), lerp(float3(0.5, 0.5, 0.5), tk.Hue(rr2 * 2.0), 0.35) * 0.5 + 0.2, step(0.6, rr));
        float cover = saturate(blind + curtain);
        float3 coverC = blind > 0.5 ? float3(0.50, 0.50, 0.48) * slats : curtC;
        float3 coverLight = isLit * lampC * glowK * 0.55 + dayL * 0.6;
        full = lerp(full, coverC * coverLight, cover);
        full = lerp(full, curtC * coverLight, lace * (1.0 - cover));
    }
    interior = lerp(full, avgIn, saturate((fw - 0.04) * 8.0));
}

// ---- kinh theo toa: 0 trong low-e, 1 phan quang xanh, 2 dong/xam, 3 guong bac, 4 kinh thuong (nha o)
float gr = frac(seedV * 5.77 + 0.13);
int gType = 4;
if (si == 4)
{
    gType = gr < 0.35 ? 1 : (gr < 0.6 ? 3 : (gr < 0.8 ? 2 : 0));
}
else if (si == 3 || si == 7)
{
    gType = gr < 0.55 ? 0 : (gr < 0.8 ? 2 : 1);
}
else if (si == 6)
{
    gType = 0;
}
float3 gF0T[5] = { float3(0.050, 0.055, 0.055), float3(0.13, 0.18, 0.24), float3(0.090, 0.075, 0.060),
                   float3(0.30, 0.31, 0.32), float3(0.045, 0.050, 0.047) };
float gTransT[5] = { 0.70, 0.30, 0.38, 0.12, 0.85 };
float3 gTintT[5] = { float3(0.90, 0.96, 0.95), float3(0.70, 0.84, 0.92), float3(0.85, 0.78, 0.70),
                     float3(0.80, 0.82, 0.84), float3(0.93, 0.98, 0.95) };
float shopW = saturate(shopGlass / max(gm, 1e-4));
float3 gF0 = lerp(gF0T[gType], gF0T[4], shopW);
float gTrans = lerp(gTransT[gType], 0.88, shopW);
float3 gTint = lerp(gTintT[gType], float3(0.95, 0.98, 0.96), shopW);
float gF0L = tk.Luma(gF0);
float F = gF0L + (1.0 - gF0L) * pow(1.0 - ndv, 5.0);
float2 paneR = tk.H22(float2(shopRoom ? floor(u / 2.4) : colI, lv) + seedV * 9.1);
float tiltK = (gType == 1 || gType == 3) ? 0.05 : 0.03;
float2 tilt = (paneR - 0.5) * tiltK;
float3 em = interior * gTint * gTrans * (1.0 - F) * gm;
em += fasciaLed * float3(1.0, 0.96, 0.90) * ShopGlow * 0.8;

float3 base = wall;
float rough = wallR;
float metal = 0.0;
float spec = 0.5;
float3 n = wN;
float ao = wallAO;
// ma cua (ban le): cung vat lieu tuong, trong bong nen toi hon
base = lerp(base, tint * bright * 0.75, reveal);
rough = lerp(rough, saturate(wallR + 0.05), reveal);
n = normalize(lerp(n, revealN, reveal));
ao = lerp(ao, 0.6, reveal);
// khung nhom: van phong den hoac bac theo toa, nha o bac hoac nau dong
float3 frameC = office ? (r3 > 0.45 ? float3(0.06, 0.06, 0.065) : float3(0.56, 0.57, 0.58))
                       : (r3 > 0.6 ? float3(0.16, 0.12, 0.09) : float3(0.55, 0.56, 0.57));
float fm = saturate(frameM + shopMull);
base = lerp(base, frameC, fm);
rough = lerp(rough, 0.35, fm);
metal = lerp(metal, 0.85, fm);
n = normalize(lerp(n, float3(0.0, 0.0, 1.0), fm));
ao = lerp(ao, 1.0, fm);
float corr = 0.5 + 0.5 * sin(h * 6.2832 / 0.08);
float3 shN = normalize(float3(0.0, (corr - 0.5) * 0.8 * saturate(1.0 - fw / 0.03), 1.0));
base = lerp(base, float3(0.42, 0.43, 0.44) * (0.85 + 0.3 * corr), shopShutter);
rough = lerp(rough, 0.5, shopShutter);
metal = lerp(metal, 0.7, shopShutter);
n = normalize(lerp(n, shN, shopShutter));
base = lerp(base, float3(0.05, 0.05, 0.055), fascia);
rough = lerp(rough, 0.4, fascia);
metal = lerp(metal, 0.3, fascia);
// kinh: phan xa kieu kim loai voi F0 cua lop phu (0,045 kinh thuong .. 0,3 kinh guong), khong co khuech tan;
// noi that hien qua phan emissive theo do truyen sang cua kinh
base = lerp(base, gF0, gm);
rough = lerp(rough, 0.02 + 0.03 * paneR.x, gm);
metal = lerp(metal, 1.0, gm);
n = normalize(lerp(n, normalize(float3(tilt, 1.0)), gm));
ao = lerp(ao, 1.0, gm);
float wetF = Wetness * (0.35 + 0.65 * saturate(Grime.r + nearGround));
base *= lerp(1.0, 0.82, wetF * (1.0 - gm) * (1.0 - fm));
rough = lerp(rough, rough * 0.6, wetF);
float3 oBase = base;
float oRough = rough;
float oMetal = metal;
float oSpec = spec;
float3 oNormal = n;
float oAO = ao;
float3 oEmissive = em;
"""

STD_OUT = [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oNormal", MP.MP_NORMAL, 3),
           ("oAO", MP.MP_AMBIENT_OCCLUSION, 1), ("oSpec", MP.MP_SPECULAR, 1)]


def view_inputs(b):
    return [("Pc", b.camera_relative_position()), ("Vw", b.camera_vector()), ("Nw", b.vertex_normal()),
            ("PixelAngle", b.scalar("PixelAngle", 0.0012))]


def make_facade(mpc, tx):
    b = MatBuilder("M_TokyoFacade", mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("UV2", b.uv(2)), ("Seed", b.vertex_color()),
           ("Tw", b.tangent_ws()), ("Bw", b.bitangent_ws())] + view_inputs(b) + [
        ("TileC", (b.tex("T_WallTile_C", b.uv(0, tile("WallTile", 1 / 0.9))), "R")),
        ("TileN", (b.tex("T_WallTile_N", b.uv(0, tile("WallTile", 1 / 0.9))), "RGB")),
        ("TileM", (b.tex("T_WallTile_M", b.uv(0, tile("WallTile", 1 / 0.9))), "RGB")),
        ("PanelC", (b.tex("T_WallPanel_C", b.uv(0, tile("WallPanel", 1 / 3.6))), "R")),
        ("PanelN", (b.tex("T_WallPanel_N", b.uv(0, tile("WallPanel", 1 / 3.6))), "RGB")),
        ("PanelM", (b.tex("T_WallPanel_M", b.uv(0, tile("WallPanel", 1 / 3.6))), "RGB")),
        ("PlasC", (b.tex("T_Plaster_C", b.uv(0, tile("Plaster", 1.0))), "R")),
        ("PlasN", (b.tex("T_Plaster_N", b.uv(0, tile("Plaster", 1.0))), "RGB")),
        ("PlasM", (b.tex("T_Plaster_M", b.uv(0, tile("Plaster", 1.0))), "RGB")),
        ("Grime", (b.tex("T_Grime", b.uv(0, 1 / 8.0)), "RGB")),
        ("Nz", (b.tex("T_Noise", b.uv(0, 1 / 23.0)), "RGB")),
        ("Night", b.mpc_param("Night")), ("Wetness", b.mpc_param("Wetness")), ("TimeS", b.time()),
        ("LitFraction", b.scalar("LitFraction", 0.6)), ("WindowGlow", b.scalar("WindowGlow", 45.0)),
        ("ShopGlow", b.scalar("ShopGlow", 140.0)), ("DayInterior", b.scalar("DayInterior", 110.0)),
    ]
    b.shade("Facade", FACADE, ins, STD_OUT + [("oMetal", MP.MP_METALLIC, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_nanite",))


# ---- Mat duong ----------------------------------------------------------------------------
# UV0 = toa do met, UV1 = (lech khoi tim duong (m), quang duong doc duong (m))
ROAD = LIB + r"""
float macro = NzL.r;
float mid = NzM.g;
float3 albedo = lerp(AC, AC2, 0.35 * smoothstep(0.3, 0.7, NzL.g)) * (0.82 + 0.36 * macro);
float rough = AM.g;
float height = AM.b;
float ao = AM.r;
float3 n = AN;
float lat = abs(UV1.x);
float lane = frac(lat / 3.2);
float dW = min(abs(lane - 0.27), abs(lane - 0.73));
float track = exp(-dW * dW * 160.0) * (0.55 + 0.45 * mid) * saturate(1.5 - lat / 10.0);
float crack = RW.r;
float patchM = RW.g;
float stain = RW.b;
albedo *= lerp(1.0, 0.62, patchM);
rough = lerp(rough, rough * 0.85, patchM);
n = normalize(lerp(n, tk.ScaleN(n, 0.5), patchM));
albedo *= 1.0 - 0.4 * stain;
rough = lerp(rough, rough * 0.8, stain);
albedo *= lerp(1.0, 0.35, crack);
rough = lerp(rough, 1.0, crack * 0.6);
ao *= 1.0 - 0.5 * crack;
albedo *= 1.0 - 0.15 * track;
rough = lerp(rough, rough * 0.72, track);
float depthF = macro * 0.62 + height * 0.28 + mid * 0.1 - track * 0.12 - crack * 0.2;
float puddle = saturate((Wetness * 0.62 - 0.17 - depthF) * 9.0);
float wet = saturate(Wetness * 1.6 + crack * Wetness);
float2 rip = float2(0.0, 0.0);
[branch] if (Rain > 0.01 && puddle > 0.001)
{
    rip = tk.Ripples(UV, TimeS, Rain);
}
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.7, wet, puddle, rip);
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""

MARKING = LIB + r"""
float macro = NzL.r;
float mid = NzM.g;
float height = AM.b;
// Vach qua duong kieu Nhat (UV1.y = 2, UV1.x = lech khoi tim duong): son day mon theo vet banh xe cua tung lan
float zebra = step(1.5, UV1.y);
float lane = frac(abs(UV1.x) / 3.2);
float dW = min(abs(lane - 0.27), abs(lane - 0.73));
float track = zebra * exp(-dW * dW * 160.0) * (0.6 + 0.4 * mid);
float wear = smoothstep(0.55, 0.8, mid * 0.6 + height * 0.4 + NzL.g * 0.2 - 0.1 + track * 0.45);
float3 paint = float3(0.80, 0.80, 0.77) * (0.92 + 0.08 * mid) * (1.0 - 0.25 * track);
float3 asph = AC * (0.82 + 0.36 * macro);
float3 albedo = lerp(paint, asph, wear * 0.85);
float rough = lerp(0.55, AM.g, wear);
float3 n = tk.ScaleN(AN, lerp(0.35, 1.0, wear));
float ao = lerp(1.0, AM.r, wear);
float depthF = macro * 0.62 + height * 0.28 + mid * 0.1 + 0.02;
float puddle = saturate((Wetness * 0.62 - 0.17 - depthF) * 9.0);
float2 rip = float2(0.0, 0.0);
[branch] if (Rain > 0.01 && puddle > 0.001)
{
    rip = tk.Ripples(UV, TimeS, Rain);
}
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.15, saturate(Wetness * 1.6), puddle, rip);
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def ground_inputs(b):
    return [("UV", b.uv(0)), ("NzL", (b.tex("T_Noise", b.uv(0, 1 / 37.0)), "RGB")),
            ("NzM", (b.tex("T_Noise", b.uv(0, 1 / 5.3)), "RGB")), ("Wetness", b.mpc_param("Wetness")),
            ("Rain", b.mpc_param("Rain")), ("TimeS", b.time())]


def make_road(mpc, tx):
    b = MatBuilder("M_TokyoRoad", mpc, tx)
    ins = ground_inputs(b) + [
        ("UV1", b.uv(1)),
        ("AC", (b.tex("T_Asphalt_C", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
        ("AC2", (b.tex("T_Asphalt_C", b.uv(0, tile("Asphalt", 1 / 10.7))), "RGB")),
        ("AN", (b.tex("T_Asphalt_N", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
        ("AM", (b.tex("T_Asphalt_M", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
        ("RW", (b.tex("T_RoadWear", b.uv(0, 1 / 16.0)), "RGB")),
    ]
    b.shade("Road", ROAD, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


def make_marking(mpc, tx):
    b = MatBuilder("M_TokyoMarking", mpc, tx)
    ins = ground_inputs(b) + [("UV1", b.uv(1)),
        ("AC", (b.tex("T_Asphalt_C", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
        ("AN", (b.tex("T_Asphalt_N", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
        ("AM", (b.tex("T_Asphalt_M", b.uv(0, tile("Asphalt", 0.25))), "RGB")),
    ]
    b.shade("Marking", MARKING, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


# ---- Via he / duong di bo (gach lat 20 x 10 cm, chu ky 3 m) ----------------------------------
PAVER = LIB + r"""
float3 albedo = PC * Tint.rgb * (0.88 + 0.24 * NzL.r);
albedo *= 1.0 - 0.3 * (Grime.g * 0.35 + Grime.b * 0.2);
float rough = PM.g;
float height = PM.b;
float ao = PM.r;
float3 n = PN;
float depthF = NzL.r * 0.6 + height * 0.4;
float puddle = saturate((Wetness * 0.5 - 0.2 - depthF) * 10.0);
float2 rip = float2(0.0, 0.0);
[branch] if (Rain > 0.01 && puddle > 0.001)
{
    rip = tk.Ripples(UV, TimeS, Rain);
}
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.8, saturate(Wetness * 1.5), puddle, rip);
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def make_paver(name, tint, mpc, tx, tex="Paver", tiling=1 / 3.0):
    """Mat lat gach. tex = bo texture T_<tex>_C/N/M; tiling = lan lap / met cua ban sinh bang code
    (ban quet that duoc nhan ti le base_m / size_m qua tile())."""
    b = MatBuilder(name, mpc, tx)
    uv = tile(tex, tiling)
    ins = ground_inputs(b) + [
        ("PC", (b.tex(f"T_{tex}_C", b.uv(0, uv)), "RGB")),
        ("PN", (b.tex(f"T_{tex}_N", b.uv(0, uv)), "RGB")),
        ("PM", (b.tex(f"T_{tex}_M", b.uv(0, uv)), "RGB")),
        ("Grime", (b.tex("T_Grime", b.uv(0, 1 / 8.0)), "RGB")),
        ("Tint", b.vector("Tint", tint)),
    ]
    b.shade("Paver", PAVER, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


# ---- Be tong (bo via, cau, mai, tuong chan mai, do vat) ---------------------------------------
CONCRETE = LIB + r"""
float tone = UseUV1 > 0.5 ? (UV1.x < 0.5 ? 1.0 : (UV1.x < 1.5 ? 0.78 : 0.55)) : 1.0;
float3 albedo = CC * Tint.rgb * tone * (0.9 + 0.2 * NzL.r) * lerp(1.0, 0.85 + 0.3 * Seed.r, UseSeed);
float dirt = saturate(Grime.r * 0.8 + Grime.g * 0.35) * GrimeAmount;
albedo *= lerp(1.0, 0.6, dirt);
float rough = saturate(CM.g + 0.1 * dirt);
// Phong hoa theo vi tri: ban bam chan tuong / chan cot (mat dung, UV.y = do cao met o do vat ban do;
// mo-dun mat tien instance: day mo-dun), bui dong tren mat huong len, do nham bien thien theo vung.
float vert = 1.0 - abs(Nw.z);
float foot = vert * (1.0 - smoothstep(0.02, 0.9, UV.y)) * step(-0.01, UV.y) * step(UV.y, 3.0) * GrimeAmount;
albedo *= lerp(1.0, 0.55, foot * 0.75 * (0.6 + 0.4 * Grime.b));
float up = saturate(Nw.z);
albedo = lerp(albedo, float3(0.40, 0.38, 0.34), up * up * 0.3 * (0.4 + 0.6 * Grime.b) * GrimeAmount);
rough = saturate(rough * (0.85 + 0.3 * NzL.g) + 0.12 * foot + 0.15 * up * up * Grime.b);
float ao = CM.r * (1.0 - 0.25 * foot);
float3 n = CN;
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.8, Wetness * 1.2, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def make_concrete(name, mpc, tx, tint, grime, use_uv1=False, use_seed=False, scale=2.0):
    b = MatBuilder(name, mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Seed", b.vertex_color()), ("Nw", b.vertex_normal()),
           ("CC", (b.tex("T_Concrete_C", b.uv(0, tile("Concrete", 1 / scale))), "RGB")),
           ("CN", (b.tex("T_Concrete_N", b.uv(0, tile("Concrete", 1 / scale))), "RGB")),
           ("CM", (b.tex("T_Concrete_M", b.uv(0, tile("Concrete", 1 / scale))), "RGB")),
           ("Grime", (b.tex("T_Grime", b.uv(0, 1 / 8.0)), "RGB")),
           ("NzL", (b.tex("T_Noise", b.uv(0, 1 / 37.0)), "RGB")),
           ("Wetness", b.mpc_param("Wetness")), ("Tint", b.vector("Tint", tint)),
           ("GrimeAmount", b.scalar("GrimeAmount", grime)), ("UseUV1", b.scalar("UseUV1", 1.0 if use_uv1 else 0.0)),
           ("UseSeed", b.scalar("UseSeed", 1.0 if use_seed else 0.0))]
    b.shade("Concrete", CONCRETE, ins, STD_OUT)
    # M_TokyoConcrete con dung cho mo-dun mat tien dat bang Instanced Static Mesh
    return b.finish(TREE_USAGE)


# ---- Co cong vien ---------------------------------------------------------------------------
GRASS = LIB + r"""
float3 albedo = GC * (0.85 + 0.3 * NzL.r);
float dry = smoothstep(0.45, 0.75, NzL.g * 0.7 + NzM.r * 0.3);
albedo = lerp(albedo, float3(0.20, 0.15, 0.07) * (0.8 + 0.4 * NzM.g), dry * (0.35 + 0.5 * Season));
albedo = lerp(albedo, tk.Luma(albedo) * float3(1.25, 1.0, 0.55), Season * 0.35);
float rough = GM.g;
float ao = GM.r;
float3 n = GN;
float spec = 0.35;
tk.Wet(albedo, rough, n, spec, 0.5, Wetness * 0.8, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def make_park(mpc, tx):
    b = MatBuilder("M_TokyoPark", mpc, tx)
    ins = ground_inputs(b) + [
        ("GC", (b.tex("T_Grass_C", b.uv(0, tile("Grass", 0.5))), "RGB")),
        ("GN", (b.tex("T_Grass_N", b.uv(0, tile("Grass", 0.5))), "RGB")),
        ("GM", (b.tex("T_Grass_M", b.uv(0, tile("Grass", 0.5))), "RGB")),
        ("Season", b.mpc_param("Season")),
    ]
    b.shade("Grass", GRASS, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


# ---- Da balat duong ray ---------------------------------------------------------------------
RAIL = LIB + r"""
float3 albedo = AC * float3(1.35, 1.2, 1.0) * 1.3;
albedo = lerp(albedo, float3(0.16, 0.09, 0.05), smoothstep(0.5, 0.8, NzM.r) * 0.5);
float rough = saturate(AM.g + 0.1);
float ao = AM.r;
float3 n = tk.ScaleN(AN, 1.6);
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.4, Wetness * 1.2, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def make_rail(mpc, tx):
    b = MatBuilder("M_TokyoRail", mpc, tx)
    ins = ground_inputs(b) + [
        ("AC", (b.tex("T_Asphalt_C", b.uv(0, tile("Asphalt", 0.5))), "RGB")),
        ("AN", (b.tex("T_Asphalt_N", b.uv(0, tile("Asphalt", 0.5))), "RGB")),
        ("AM", (b.tex("T_Asphalt_M", b.uv(0, tile("Asphalt", 0.5))), "RGB")),
    ]
    b.shade("Rail", RAIL, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


# ---- Gach dan duong cho nguoi khiem thi (o 30 cm, nua trai texture = gach cham) ------------------
TACTILE = LIB + r"""
float3 albedo = TC * (0.9 + 0.2 * NzL.r);
float rough = TM.g;
float ao = TM.r;
float3 n = TN;
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.3, saturate(Wetness * 1.4), 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
"""


def make_tactile(mpc, tx):
    b = MatBuilder("M_TokyoTactile", mpc, tx)
    # uv = (frac(u / 0.3) * 0.5, v / 0.3): chi lay nua "gach cham" cua texture
    frac_n = b.node(unreal.MaterialExpressionFrac, -950)
    _connect(b.uv(0, 1 / 0.3)[0], [""], frac_n, ["", "Input"])
    half = b.const3((0.5, 1.0, 0.0))
    mask = b.node(unreal.MaterialExpressionComponentMask, -950)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    mask.set_editor_property("b", False)
    mask.set_editor_property("a", False)
    _connect(half[0], [""], mask, ["", "Input"])
    tuv = b.math2(unreal.MaterialExpressionMultiply, (frac_n, ""), (mask, ""))
    ins = ground_inputs(b) + [
        ("TC", (b.tex("T_Tactile_C", tuv), "RGB")),
        ("TN", (b.tex("T_Tactile_N", tuv), "RGB")),
        ("TM", (b.tex("T_Tactile_M", tuv), "RGB")),
    ]
    b.shade("Tactile", TACTILE, ins, STD_OUT)
    return b.finish(("used_with_nanite",))


# ---- Nap cong gang ---------------------------------------------------------------------------
MANHOLE = LIB + r"""
float3 albedo = MC;
float raised = smoothstep(0.5, 0.8, MM.b);
float rough = lerp(MM.g, MM.g * 0.55, raised);
float metal = lerp(0.55, 0.95, raised);
float ao = MM.r;
float3 n = MN;
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.2, saturate(Wetness * 1.5), 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao;
float oSpec = spec;
float oMetal = metal;
"""


def make_manhole(mpc, tx):
    b = MatBuilder("M_TokyoManhole", mpc, tx)
    ins = [("MC", (b.tex("T_Manhole_C"), "RGB")), ("MN", (b.tex("T_Manhole_N"), "RGB")),
           ("MM", (b.tex("T_Manhole_M"), "RGB")), ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Manhole", MANHOLE, ins, STD_OUT + [("oMetal", MP.MP_METALLIC, 1)])
    return b.finish(("used_with_nanite",))


# ---- Kim loai (cot, rao, hop den, dan nong dieu hoa...) ----------------------------------------
# UV1.x = mau: 0 trang, 1 xam sang, 2 xam toi, 3 ma kem, 4 nau; UV1.y = 1: cua gio dan nong dieu hoa
METAL = LIB + r"""
int pi = (int)clamp(floor(UV1.x + 0.5), 0.0, 4.0);
float3 palC[5] = { float3(0.70, 0.70, 0.68), float3(0.50, 0.51, 0.50), float3(0.055, 0.06, 0.065),
                   float3(0.60, 0.61, 0.62), float3(0.16, 0.10, 0.065) };
float palR[5] = { 0.42, 0.45, 0.42, 0.42, 0.5 };
float palM[5] = { 0.0, 0.0, 0.0, 1.0, 0.0 };
float3 albedo = palC[pi];
float rough = palR[pi];
float metal = palM[pi];
if (pi == 3)
{
    albedo *= 0.9 + 0.18 * NzS.b;
    rough = lerp(0.3, 0.6, NzS.b * 0.6 + NzS.g * 0.4);
}
float dirt = saturate(Grime.g * 0.5 + Grime.r * 0.4) * 0.5;
albedo *= lerp(1.0, 0.65, dirt);
rough = saturate(rough + 0.2 * dirt);
// ban bam chan cot / chan do vat (nuoc mua bat len), bui dong mat tren, do nham bien thien theo vung
float vert = 1.0 - abs(Nw.z);
float foot = vert * (1.0 - smoothstep(0.02, 0.7, UV.y)) * step(-0.01, UV.y) * step(UV.y, 3.0);
albedo *= lerp(1.0, 0.6, foot * 0.7 * (0.5 + 0.5 * Grime.b));
float up = saturate(Nw.z);
float dust = up * up * (0.3 + 0.7 * Grime.b) * 0.35;
albedo = lerp(albedo, float3(0.42, 0.40, 0.36), dust);
rough = saturate(rough * (0.85 + 0.3 * NzS.g) + 0.15 * foot + 0.4 * dust);
metal *= 1.0 - dust;
float dist = length(Pc) * 0.01;
float fw = dist * PixelAngle / max(saturate(abs(dot(Nw, Vw))), 0.2);
// Vet xuoc: son tray lo lop lot xam / kim loai sang hon; ma kem xuoc sang va nhan hon
float scr = tk.Scratches(UV, fw) * (0.5 + 0.5 * NzS.r);
if (pi == 3)
{
    albedo = lerp(albedo, albedo * 1.25, scr);
    rough = lerp(rough, 0.22, scr);
}
else
{
    albedo = lerp(albedo, float3(0.46, 0.46, 0.45), scr * 0.7);
    rough = lerp(rough, 0.3, scr * 0.8);
    metal = lerp(metal, 0.6, scr * 0.5);
}
float3 n = float3(0.0, 0.0, 1.0);
if (UV1.y > 0.5)
{
    float sl = sin(UV.y * 6.2832 / 0.03);
    n = normalize(float3(0.0, sl * 0.6 * saturate(1.0 - fw / 0.012), 1.0));
    albedo *= 0.9 + 0.1 * sl * saturate(1.0 - fw / 0.012);
}
float spec = 0.5;
tk.Wet(albedo, rough, n, spec, 0.05, Wetness * 0.9, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = 1.0;
float oSpec = spec;
float oMetal = metal;
"""


def make_metal(mpc, tx):
    b = MatBuilder("M_TokyoMetal", mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("NzS", (b.tex("T_Noise", b.uv(0, 2.0)), "RGB")),
           ("Grime", (b.tex("T_Grime", b.uv(0, 1 / 8.0)), "RGB")), ("Wetness", b.mpc_param("Wetness"))] + view_inputs(b)
    b.shade("Metal", METAL, ins, STD_OUT + [("oMetal", MP.MP_METALLIC, 1)])
    # cung dung cho mo-dun mat tien (Instanced Static Mesh)
    return b.finish(TREE_USAGE)


WIRE = r"""
float3 oBase = float3(0.02, 0.02, 0.022);
float oRough = lerp(0.45, 0.15, saturate(Wetness));
float oSpec = 0.4;
"""


def make_wire(mpc, tx):
    b = MatBuilder("M_TokyoWire", mpc, tx)
    b.shade("Wire", WIRE, [("Wetness", b.mpc_param("Wetness"))],
            [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oSpec", MP.MP_SPECULAR, 1)])
    return b.finish(("used_with_nanite",))


# ---- Bien hieu (atlas chu Nhat) ---------------------------------------------------------------
# UV0 = toa do atlas, UV1 = (o atlas, so ngau nhien).
# UV1.x < 0 (chi atlas Center Gai dung): -1 = chi sang ve dem (bong den cau, bien ten pho, chu cong vom),
# -2 = khong bao gio sang (dai son, bang ron vai, tranh quang cao). Bien thuong (UV1.x >= 0) giu nguyen nhu cu.
SIGN = LIB + PROPLIB + r"""
float rnd = UV1.y;
float mode = UV1.x;
float flick = 1.0;
if (rnd > 0.92)
{
    float tt = TimeS * 7.0 + rnd * 97.0;
    float k = tk.H12(float2(floor(tt), rnd * 53.0));
    flick = k > 0.8 ? 0.1 + 0.6 * frac(k * 9.1) : 1.0;
}
float dead = step(rnd, 0.03) * step(-0.5, mode);
float dayK = mode < -0.5 ? 0.0 : SignDay;
float lit = mode < -1.5 ? 0.0 : 1.0;
float glow = SignGlow * lerp(dayK, 1.0, Night) * flick * (1.0 - dead) * lit;
// be mat that (them, khong doi mau/sang co ban): mat hop den = mica/bat in sang khong deu (den LED phia sau),
// bien son / bang ron vai (-2) = vai canvas det: soi det (phap tuyen, chi gan), nham cao, bac mau va ban nhe
float dist = length(Pc) * 0.01;
float fine = saturate(1.0 - dist / 6.0);
float canvas = mode < -1.5 ? 1.0 : 0.0;
float uneven = tp.VN(UV * 60.0 + rnd * 17.0);
float2 wv = UV * 2400.0;
float sx = sin(wv.x * 6.2832);
float sy = sin(wv.y * 6.2832);
float wAmp = (0.06 + 0.22 * canvas) * fine;
float3 oNormal = normalize(float3(cos(wv.x * 6.2832) * sy * wAmp, sx * cos(wv.y * 6.2832) * wAmp, 1.0));
float3 oEmissive = SC * SE * glow * (0.9 + 0.2 * uneven);
float3 oBase = SC * 0.85 * (0.95 + 0.1 * uneven) * (1.0 - 0.06 * canvas * (0.5 + 0.5 * sx * sy) * fine);
float l = tk.Luma(oBase);
oBase = lerp(oBase, float3(l, l, l) * float3(1.0, 0.97, 0.9), canvas * 0.18);
float oRough = lerp(0.28 + 0.08 * uneven, 0.78, canvas);
float oSpec = lerp(0.5, 0.35, canvas);
"""


def make_sign(mpc, tx, name="M_TokyoSign", color="T_Signs_C", emissive="T_Signs_E"):
    b = MatBuilder(name, mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Pc", b.camera_relative_position()), ("SC", (b.tex(color), "RGB")),
           ("SE", (b.tex(emissive), "R")), ("Night", b.mpc_param("Night")), ("TimeS", b.time()),
           ("SignGlow", b.scalar("SignGlow", 350.0)), ("SignDay", b.scalar("SignDay", 0.6))]
    b.shade("Sign", SIGN, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oNormal", MP.MP_NORMAL, 3),
                                ("oSpec", MP.MP_SPECULAR, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_nanite",))


# ---- Mat tien cua hang Center Gai (slot CGShop, Tools/center_gai_shops.py) --------------------------
# Mat kinh (UV1.x >= 100): UV0 = (met doc o cua hang, do cao so voi mat pho), UV1 = (100 + loai cua hang, be rong o),
# UV2 = (ti le cua cuon keo xuong tu dinh kinh 2,7 m, 1 = mat tien mo khong kinh), VC.r = so ngau nhien.
# Noi that bang interior mapping: phong rong = o cua hang, cao 3,3 m, sau 6 m; tuong sau / tuong ben lay anh noi that
# cua loai cua hang (o 1024 x 512 = 6 m x 3,2 m trong atlas), lop ke/quay phia truoc la mat phang o do sau 1,8 m
# (o 512 x 128 = 6 m x 1,5 m; diem den = trong suot); san va tran tinh bang code (tran co tam den).
# Hai buoc: node Custom tinh toa do atlas cho tung mat (TextureSample can UV), roi node shade to mau.
# Cac mat khac (UV1.x < 99): bien / vai / decal lay mau atlas tai UV0; UV1 = (che do sang, do nham):
# >= 0 sang ca ngay, -1 chi ve dem, -2 khong sang, -3 decal dan kinh (diem den = kinh).
CGSHOP_RAY = r"""
float W = max(UV1.y, 0.5);
float k = clamp(floor(UV1.x - 100.0 + 0.5), 0.0, 15.0);
float2 p = float2(clamp(UV.x, 0.0, W), max(abs(UV.y), 0.02));
float3 Tt = Tw - Nw * dot(Tw, Nw);
Tt = Tt / max(length(Tt), 1e-4);
float3 rdW = -Vw;
float3 rd = float3(dot(rdW, Tt), rdW.z, min(dot(rdW, Nw), -0.03));
float RH = 3.3;
float RD = 6.0;
float tz = RD / -rd.z;
float tx = rd.x >= 0.0 ? (W - p.x) / max(rd.x, 1e-4) : p.x / max(-rd.x, 1e-4);
float ty = rd.y >= 0.0 ? (RH - p.y) / max(rd.y, 1e-4) : p.y / max(-rd.y, 1e-4);
float t = min(tz, min(tx, ty));
float3 hp = float3(p, 0.0) + rd * t;
float2 cellI = float2(k - 4.0 * floor(k / 4.0), floor(k / 4.0));
"""
CGSHOP_BACK_UV = CGSHOP_RAY + r"""
float ub = frac((hp.x - 0.5 * W) / 6.0 + 0.5);
float vb = 1.0 - saturate(hp.y / 3.2);
return (cellI + float2(clamp(ub, 0.002, 0.998), clamp(vb, 0.004, 0.996))) * float2(0.25, 0.125);
"""
CGSHOP_SIDE_UV = CGSHOP_RAY + r"""
float us = frac(-hp.z / 6.0 + (rd.x >= 0.0 ? 0.37 : 0.71));
float vs = 1.0 - saturate(hp.y / 3.2);
return (cellI + float2(clamp(us, 0.002, 0.998), clamp(vs, 0.004, 0.996))) * float2(0.25, 0.125);
"""
CGSHOP_FORE_UV = CGSHOP_RAY + r"""
float tf = 1.8 / -rd.z;
float3 fp = float3(p, 0.0) + rd * tf;
float uf = frac((fp.x - 0.5 * W) / 6.0 + 0.5);
float vf = 1.0 - saturate(fp.y / 1.5);
return (cellI + float2(clamp(uf, 0.002, 0.998), clamp(vf, 0.01, 0.99))) * float2(0.125, 0.03125) + float2(0.0, 0.5);
"""
# Mau / do sang den theo loai cua hang (khop CG_KINDS trong Tools/cg_shop_art.py; thu tu = atlas cg_shop.kinds)
CGSHOP_KINDS = r"""
float4 KL[16] = { float4(1.00, 0.98, 0.95, 1.25), float4(1.00, 0.86, 0.68, 0.85), float4(1.00, 0.95, 0.88, 1.00),
                  float4(1.00, 0.80, 0.58, 0.75), float4(1.00, 0.84, 0.62, 0.90), float4(1.00, 0.96, 0.90, 1.15),
                  float4(0.85, 0.80, 1.00, 0.70), float4(0.95, 0.70, 1.00, 0.60), float4(0.96, 0.99, 1.00, 1.35),
                  float4(1.00, 0.70, 0.45, 0.60), float4(1.00, 0.92, 0.90, 1.00), float4(1.00, 0.95, 0.86, 1.00),
                  float4(1.00, 0.95, 0.88, 1.00), float4(0.95, 0.98, 1.00, 1.20), float4(1.00, 0.95, 0.90, 1.10),
                  float4(1.00, 0.96, 0.96, 1.20) };
float3 FL[16] = { float3(0.72, 0.72, 0.70), float3(0.42, 0.30, 0.19), float3(0.50, 0.50, 0.49), float3(0.30, 0.20, 0.12),
                  float3(0.24, 0.23, 0.22), float3(0.60, 0.55, 0.48), float3(0.12, 0.08, 0.18), float3(0.10, 0.08, 0.12),
                  float3(0.75, 0.75, 0.74), float3(0.28, 0.18, 0.10), float3(0.85, 0.80, 0.80), float3(0.55, 0.42, 0.30),
                  float3(0.50, 0.38, 0.25), float3(0.85, 0.85, 0.85), float3(0.60, 0.48, 0.32), float3(0.88, 0.86, 0.86) };
"""
CGSHOP = LIB + r"""
float mode = UV1.x;
float dist = length(Pc) * 0.01;
float ndv = saturate(abs(dot(Nw, Vw)));
float fw = max(dist * PixelAngle / max(ndv, 0.25), 1e-4);
float3 base = SC * 0.85;
float rough = 0.4;
float metal = 0.0;
float spec = 0.5;
float3 n = float3(0.0, 0.0, 1.0);
float3 em = float3(0.0, 0.0, 0.0);
if (mode < 99.5)
{
    // bien / vai / decal: do nham theo UV1.y, bien thien nhe theo vet bui
    float lit = mode < -1.5 ? 0.0 : 1.0;
    float dayK = mode < -0.5 ? 0.0 : SignDay;
    float glow = SignGlow * lerp(dayK, 1.0, Night) * lit;
    rough = saturate(UV1.y + (NzS.r - 0.5) * 0.18);
    base *= 0.92 + 0.16 * NzS.g;
    em = SC * SE * glow;
    if (mode < -2.5)
    {
        // decal dan kinh: phan nen den cua o atlas la kinh (phan xa, sau kinh la cua hang sang den)
        float hole = 1.0 - saturate((tk.Luma(SC) - 0.03) / 0.03);
        base = lerp(base, float3(0.045, 0.05, 0.047), hole);
        metal = hole;
        rough = lerp(rough, 0.05, hole);
        em = lerp(em, float3(1.0, 0.95, 0.88) * ShopGlow * 0.3, hole);
    }
}
else
{
""" + CGSHOP_RAY.replace("\n", "\n    ") + CGSHOP_KINDS.replace("\n", "\n    ") + r"""
    int ki = (int)k;
    float shut = UV2.x;
    float openF = step(0.5, UV2.y);
    float seedV = floor(Seed.r * 255.0 + 0.5) / 255.0;
    float3 lampC = KL[ki].rgb;
    float gain = KL[ki].a;
    float isBack = step(tz, t + 1e-4);
    float isSide = (1.0 - isBack) * step(tx, t + 1e-4);
    float isFlat = saturate(1.0 - isBack - isSide);
    float isCeil = isFlat * step(0.0, rd.y);
    float isFloor = isFlat - isCeil;
    // san gach / go: mach gach loc theo kich thuoc diem anh
    float2 fq = float2(hp.x, -hp.z) / 0.6;
    float fwq = fw * 2.0 / 0.6;
    float tileM = tk.Pulse(fq.x, 0.03, 1.0, fwq) * tk.Pulse(fq.y, 0.03, 1.0, fwq);
    float3 floorC = FL[ki] * lerp(0.75, 1.0, tileM) * (0.9 + 0.2 * tk.H12(floor(fq) + seedV * 17.0));
    float panel = isCeil * tk.Pulse(hp.x / 1.5, 0.15, 0.85, fw / 1.5) * tk.Pulse(-hp.z / 1.5, 0.4, 0.6, fw / 1.5);
    float3 ic = BackC * isBack + SideC * 0.8 * isSide + floorC * isFloor + float3(0.82, 0.82, 0.80) * isCeil;
    float depth = -hp.z;
    float hy = hp.y;
    // lop ke / quay phia truoc (mat phang sau 1,8 m; diem den trong suot)
    float tf = 1.8 / -rd.z;
    float3 fp = float3(p, 0.0) + rd * tf;
    float foreM = step(tf, t) * step(0.0, fp.x) * step(fp.x, W) * step(0.0, fp.y) * step(fp.y, 1.5)
                * step(0.06, max(ForeC.r, max(ForeC.g, ForeC.b)));
    ic = lerp(ic, ForeC, foreM);
    depth = lerp(depth, 1.8, foreM);
    hy = lerp(hy, fp.y, foreM);
    float shadeIn = lerp(0.5, 1.0, saturate(hy / RH)) * exp(-0.07 * depth);
    float3 light = lampC * ShopGlow * gain;
    float3 dayIn = DayInterior * (1.0 - Night) * float3(0.8, 0.85, 0.95) * exp(-0.35 * depth);
    float3 full = ic * shadeIn * (light + dayIn * 0.5) + panel * (1.0 - foreM) * light * 10.0
                + BackE * BackC * isBack * (1.0 - foreM) * light * 2.0;
    float3 avgIn = 0.42 * (light * 0.85 + dayIn * 0.2);
    float3 interior = lerp(full, avgIn, saturate((fw - 0.04) * 8.0));
    // kinh: phan xa F0 0,04 (Lumen), noi that qua phan emissive theo (1 - Fresnel); vet tay / bui o phan duoi kinh
    float F = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
    float2 tilt = (tk.H22(float2(seedV * 31.0, floor(p.x / 1.8))) - 0.5) * 0.02;
    float smudge = saturate(NzS.b * 1.4 - 0.4) * saturate(1.2 - p.y / 1.8);
    if (openF > 0.5)
    {
        base = float3(0.0, 0.0, 0.0);
        spec = 0.0;
        rough = 1.0;
        em = interior;
    }
    else
    {
        base = float3(0.045, 0.05, 0.047);
        metal = 1.0;
        rough = 0.03 + 0.14 * smudge + 0.02 * NzS.r;
        n = normalize(float3(tilt, 1.0));
        em = interior * float3(0.94, 0.97, 0.95) * 0.88 * (1.0 - F);
    }
    // cua cuon thep gon song (keo xuong tu dinh kinh 2,7 m), ban dan o phan duoi
    float shTop = 2.70;
    float sh = step(0.001, shut) * step(shTop * (1.0 - shut), p.y);
    float aa = saturate(1.0 - fw / 0.02);
    float corr = sin(p.y * 6.2832 / 0.075);
    float grimeS = saturate(1.0 - p.y / 1.2) * (0.4 + 0.6 * NzS.g) + 0.25 * saturate(NzS.r * 2.0 - 1.2);
    float3 shC = float3(0.56, 0.57, 0.57) * (0.88 + 0.12 * corr * aa) * lerp(1.0, 0.62, grimeS);
    base = lerp(base, shC, sh);
    metal = lerp(metal, 0.55, sh);
    rough = lerp(rough, 0.42 + 0.25 * grimeS, sh);
    spec = lerp(spec, 0.5, sh);
    em *= 1.0 - sh;
    n = normalize(lerp(n, normalize(float3(0.0, corr * 0.35 * aa, 1.0)), sh));
}
rough = lerp(rough, rough * 0.45, saturate(Wetness));
float3 oBase = base;
float oRough = rough;
float oMetal = metal;
float oSpec = spec;
float3 oNormal = n;
float oAO = 1.0;
float3 oEmissive = em;
"""


def make_cg_shop(mpc, tx):
    b = MatBuilder("M_TokyoCGShop", mpc, tx)
    geo = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Tw", b.tangent_ws()), ("Vw", b.camera_vector()),
           ("Nw", b.vertex_normal())]
    back = b.custom("CGShopBackUV", CGSHOP_BACK_UV, geo, size=2)
    side = b.custom("CGShopSideUV", CGSHOP_SIDE_UV, geo, size=2)
    fore = b.custom("CGShopForeUV", CGSHOP_FORE_UV, geo, size=2)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("UV2", b.uv(2)), ("Seed", b.vertex_color()), ("Tw", b.tangent_ws())] + \
        view_inputs(b) + [
        ("BackC", (b.tex("T_CGShop_C", (back, "")), "RGB")), ("BackE", (b.tex("T_CGShop_E", (back, "")), "R")),
        ("SideC", (b.tex("T_CGShop_C", (side, "")), "RGB")), ("ForeC", (b.tex("T_CGShop_C", (fore, "")), "RGB")),
        ("SC", (b.tex("T_CGShop_C"), "RGB")), ("SE", (b.tex("T_CGShop_E"), "R")),
        ("NzS", (b.tex("T_Noise", b.uv(0, 1.7)), "RGB")),
        ("Night", b.mpc_param("Night")), ("Wetness", b.mpc_param("Wetness")),
        ("ShopGlow", b.scalar("ShopGlow", 140.0)), ("DayInterior", b.scalar("DayInterior", 110.0)),
        ("SignGlow", b.scalar("SignGlow", 350.0)), ("SignDay", b.scalar("SignDay", 0.6))]
    b.shade("CGShop", CGSHOP, ins, STD_OUT + [("oMetal", MP.MP_METALLIC, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_nanite",))


# ---- Man hinh LED lon -------------------------------------------------------------------------
# UV0 = 0..1 tren mat man hinh, UV1.x = so hieu man hinh. Cong thuc chon khung phai khop
# ATokyoStreetDressing::ScreenFrame (C++ to mau den chieu xuong duong theo khung dang chieu).
SCREEN_UV = r"""
float id = floor(UV1.x + 0.5);
float tt = Clock / ScreenPeriod + id * 0.37;
float frame = floor(tt) * 7.0 + id * 3.0;
frame = frame - floor(frame / 16.0) * 16.0;
float2 cell = float2(frame - floor(frame / 4.0) * 4.0, floor(frame / 4.0));
return (cell + 0.004 + saturate(UV) * 0.992) * 0.25;
"""

SCREEN = LIB + r"""
float id = floor(UV1.x + 0.5);
float tt = Clock / ScreenPeriod + id * 0.37;
float ph = frac(tt) * ScreenPeriod;
float fade = saturate(ph / 0.3) * saturate((ScreenPeriod - ph) / 0.3);
float dist = length(Pc) * 0.01;
float fw = dist * PixelAngle / max(saturate(abs(dot(Nw, Vw))), 0.2);
float led = tk.Dots(UV * float2(1920.0, 960.0), 0.36, fw / (22.0 / 1920.0)) / 0.407;
float3 oEmissive = SCol * ScreenGlow * lerp(ScreenDay, 1.0, Night) * fade * led;
float3 oBase = float3(0.01, 0.01, 0.012);
float oRough = 0.35;
float oSpec = 0.5;
"""


def make_screen(mpc, tx):
    b = MatBuilder("M_TokyoScreen", mpc, tx)
    clock = b.mpc_param("Clock")
    period = b.scalar("ScreenPeriod", 8.0)
    uvn = b.custom("ScreenUV", SCREEN_UV, [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Clock", clock), ("ScreenPeriod", period)],
                   size=2)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("SCol", (b.tex("T_Screens", (uvn, "")), "RGB")), ("Clock", clock),
           ("ScreenPeriod", period), ("Night", b.mpc_param("Night")), ("ScreenGlow", b.scalar("ScreenGlow", 600.0)),
           ("ScreenDay", b.scalar("ScreenDay", 5.0))] + view_inputs(b)
    b.shade("Screen", SCREEN, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                    ("oSpec", MP.MP_SPECULAR, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_nanite",))


# ---- Den giao thong ---------------------------------------------------------------------------
# UV0 = 0..1 tren mat den; UV1 = (loai: 0 xanh, 1 vang, 2 do, 3 nguoi di bo do, 4 nguoi di bo xanh; pha 0..1)
SIGNAL = LIB + r"""
int kind = (int)clamp(floor(UV1.x + 0.5), 0.0, 4.0);
float t = frac(Clock / SignalPeriod + UV1.y);
float blink = step(0.5, frac(Clock * 2.0));
float on = 0.0;
if (kind == 0) on = step(t, 0.42);
else if (kind == 1) on = step(0.42, t) * step(t, 0.48);
else if (kind == 2) on = step(0.48, t);
else if (kind == 4) on = step(t, 0.36) + step(0.36, t) * step(t, 0.44) * blink;
else on = step(0.44, t);
float3 lampCols[5] = { float3(0.0, 0.85, 0.55), float3(1.0, 0.5, 0.02), float3(1.0, 0.04, 0.02),
                       float3(1.0, 0.06, 0.03), float3(0.05, 0.85, 0.6) };
float3 lc = lampCols[kind];
float2 q = UV - 0.5;
float dist = length(Pc) * 0.01;
float fw = dist * PixelAngle / max(saturate(abs(dot(Nw, Vw))), 0.2) / 0.32;
float lens;
float figure = 1.0;
if (kind <= 2)
{
    lens = saturate((0.46 - length(q)) / max(fw, 1e-3) + 0.5);
}
else
{
    lens = saturate((0.46 - max(abs(q.x), abs(q.y))) / max(fw, 1e-3) + 0.5);
    float head = step(length(q - float2(0.0, -0.27)), 0.075);
    float body = step(abs(q.x), 0.09) * step(-0.18, q.y) * step(q.y, 0.08);
    float limbs;
    if (kind == 4)
    {
        float l1 = step(abs(q.x - (q.y - 0.08) * 0.6 - 0.02), 0.04) * step(0.08, q.y) * step(q.y, 0.36);
        float l2 = step(abs(q.x + (q.y - 0.08) * 0.6 + 0.02), 0.04) * step(0.08, q.y) * step(q.y, 0.36);
        float a1 = step(abs(q.x - 0.13 - (q.y + 0.12) * 0.5), 0.03) * step(-0.14, q.y) * step(q.y, 0.05);
        limbs = max(max(l1, l2), a1);
    }
    else
    {
        limbs = step(abs(abs(q.x) - 0.05), 0.035) * step(0.08, q.y) * step(q.y, 0.36);
        limbs = max(limbs, step(abs(abs(q.x) - 0.13), 0.03) * step(-0.16, q.y) * step(q.y, 0.06));
    }
    figure = lerp(saturate(head + body + limbs), 0.25, saturate(fw * 6.0 - 0.5));
}
float leds = tk.Dots(UV * 16.0, 0.38, fw * 16.0) / (3.14159 * 0.38 * 0.38);
float3 oEmissive = lc * on * lens * figure * leds * SignalGlow;
float3 oBase = lerp(float3(0.015, 0.015, 0.017), lc * 0.04, lens);
float oRough = lerp(0.6, 0.15, lens);
float oSpec = 0.5;
"""


def make_signal(mpc, tx):
    b = MatBuilder("M_TokyoSignal", mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Clock", b.mpc_param("Clock")),
           ("SignalPeriod", b.scalar("SignalPeriod", 40.0)), ("SignalGlow", b.scalar("SignalGlow", 1800.0))] + view_inputs(b)
    b.shade("Signal", SIGNAL, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                    ("oSpec", MP.MP_SPECULAR, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    return b.finish(("used_with_nanite",))


# ---- Cay: vo cay, la (Two Sided Foliage), gio ---------------------------------------------------
# UV1.x = muc lay (0 goc than .. 1 dau canh), UV1.y = so ngau nhien tung chum la
# UV2 (Tools/make_props.py, tan tron) = (AO trong tan, 1 = co du lieu); mesh cu khong co UV2 -> doc 0 -> bo qua
WIND = r"""
float sway = UV1.x;
float ph = InstRnd * 6.2832;
float gust = 0.55 + 0.45 * sin(TimeS * 0.37 + ph * 0.5) * sin(TimeS * 0.23 + ph);
float bend = sway * sway * Wind * gust;
float swing = sin(TimeS * 1.2 + ph) * 0.6 + 0.4;
float3 off = float3(float2(0.94, 0.34) * bend * swing * 38.0, -bend * swing * 6.0);
off += IsLeaf * float3(sin(TimeS * 6.5 + UV1.y * 40.0 + ph), cos(TimeS * 5.3 + UV1.y * 31.0), sin(TimeS * 7.1 + UV1.y * 23.0))
     * Wind * 3.0 * sway;
return off;
"""

BARK = LIB + r"""
float cao = lerp(1.0, saturate(UV2.x), step(0.5, UV2.y));
float3 albedo = BC * (0.85 + 0.3 * InstRnd) * lerp(0.7, 1.0, cao);
float moss = saturate(1.0 - UV.y / 1.5) * step(UV1.x, 0.06) * smoothstep(0.4, 0.8, BM.b) * 0.5;
albedo = lerp(albedo, float3(0.08, 0.11, 0.04), moss);
float rough = BM.g;
float ao = BM.r;
float3 n = BN;
float spec = 0.4;
tk.Wet(albedo, rough, n, spec, 0.7, Wetness * 1.2, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = ao * cao;
float oSpec = spec;
"""

LEAVES = LIB + r"""
float cellIdx = floor(saturate(UV.x) * 3.999) + floor(saturate(UV.y) * 3.999) * 4.0;
float leafR = LM.r;
float lum = tk.Luma(LC) / 0.115;
float prog = saturate(Season * 1.5 - 0.05 - leafR * 0.35 - InstRnd * 0.25);
float3 autumn;
if (cellIdx < 5.5)
    autumn = lerp(float3(0.30, 0.09, 0.02), float3(0.36, 0.20, 0.035), leafR);
else if (cellIdx < 10.5)
    autumn = lerp(float3(0.52, 0.36, 0.015), float3(0.42, 0.38, 0.04), leafR * 0.6);
else
    autumn = lerp(float3(0.36, 0.022, 0.012), float3(0.42, 0.11, 0.015), leafR);
float3 albedo = lerp(LC, autumn * lum, prog);
albedo *= 0.85 + 0.3 * InstRnd;
// tan tron: pha mau theo chum (vang chanh <-> xanh reu), ngoai nang am sang, ruot tan xanh lam toi
float cao = lerp(1.0, saturate(UV2.x), step(0.5, UV2.y));
float clump = frac(UV1.y);
albedo *= lerp(float3(0.86, 1.0, 0.82), float3(1.10, 1.03, 0.76), clump);
albedo *= lerp(float3(0.62, 0.74, 0.80), float3(1.05, 1.03, 0.92), cao);
float rough = 0.5;
float3 n = LN;
float spec = 0.35;
tk.Wet(albedo, rough, n, spec, 0.2, Wetness * 1.3, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = n;
float oAO = LM.b * cao;
float oSpec = spec;
float3 oSSS = albedo * (0.6 + 0.6 * LM.g) * lerp(0.45, 1.0, cao);
float oMask = LA;
"""


def tree_wpo(b, is_leaf):
    n = b.custom("Wind", WIND, [("UV1", b.uv(1)), ("InstRnd", b.instance_random()), ("TimeS", b.time()),
                                ("Wind", b.mpc_param("Wind")), ("IsLeaf", b.scalar("IsLeaf", 1.0 if is_leaf else 0.0))])
    b.out((n, ""), MP.MP_WORLD_POSITION_OFFSET)


TREE_USAGE = ("used_with_instanced_static_meshes", "used_with_nanite")


def make_bark(mpc, tx):
    b = MatBuilder("M_TokyoBark", mpc, tx)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("UV2", b.uv(2)), ("InstRnd", b.instance_random()),
           ("BC", (b.tex("T_Bark_C", b.uv(0, tile("Bark", 1.0))), "RGB")),
           ("BN", (b.tex("T_Bark_N", b.uv(0, tile("Bark", 1.0))), "RGB")),
           ("BM", (b.tex("T_Bark_M", b.uv(0, tile("Bark", 1.0))), "RGB")),
           ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Bark", BARK, ins, STD_OUT)
    tree_wpo(b, False)
    return b.finish(TREE_USAGE, max_world_position_offset_displacement=60.0)


def make_leaves(mpc, tx):
    b = MatBuilder("M_TokyoLeaves", mpc, tx)
    lc = b.tex("T_Leaves_C")
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("UV2", b.uv(2)), ("InstRnd", b.instance_random()), ("LC", (lc, "RGB")), ("LA", (lc, "A")),
           ("LN", (b.tex("T_Leaves_N"), "RGB")), ("LM", (b.tex("T_Leaves_M"), "RGB")),
           ("Season", b.mpc_param("Season")), ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Leaves", LEAVES, ins, STD_OUT + [("oSSS", MP.MP_SUBSURFACE_COLOR, 3), ("oMask", MP.MP_OPACITY_MASK, 1)])
    tree_wpo(b, True)
    return b.finish(TREE_USAGE, blend_mode=unreal.BlendMode.BLEND_MASKED,
                    shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True,
                    opacity_mask_clip_value=0.4, max_world_position_offset_displacement=60.0)


# ---- Xe: son nhieu lop (clear coat + vay kim loai + giot mua), xe buyt -------------------------
CARPAINT = LIB + r"""
float dist = length(Pc) * 0.01;
float3 cellP = floor(LP / 0.25);
float3 rnd = tk.H33(cellP);
float fwF = dist * PixelAngle / 0.0025;
float flakeVis = saturate(1.5 - fwF * 0.25) * FlakeAmount;
float3 flakeN = normalize(rnd * 2.0 - 1.0 + float3(0.0, 0.0, 2.5));
float3 oBottomN = normalize(lerp(float3(0.0, 0.0, 1.0), flakeN, flakeVis * 0.35));
float3 oBase = PaintColor.rgb * (0.92 + 0.16 * rnd.x * flakeVis);
float oRough = saturate(PaintRough + 0.15 * FlakeAmount * (1.0 - saturate(1.5 - fwF * 0.25)));
float oMetal = Metallic;
float up = saturate((Nw.z - 0.35) / 0.4);
float3 dp = LP / 1.2;
float3 dr = tk.H33(floor(dp) + 7.0);
float3 df = frac(dp) - 0.5 - (dr - 0.5) * 0.5;
float drop = saturate(1.0 - length(df) / (0.12 + 0.25 * dr.z)) * step(dr.x, Wetness * 0.8) * up;
float3 oNormal = normalize(float3(df.xy * drop * 4.0, 1.0));
float oCoat = ClearCoat;
float oCoatRough = lerp(CoatRough, 0.02, saturate(Wetness));
"""


def make_carpaint(mpc, tx):
    b = MatBuilder("M_TokyoCarPaint", mpc, tx)
    ins = [("LP", b.local_position()), ("Pc", b.camera_relative_position()), ("Nw", b.vertex_normal()),
           ("PixelAngle", b.scalar("PixelAngle", 0.0012)), ("Wetness", b.mpc_param("Wetness")),
           ("PaintColor", b.vector("PaintColor", (0.6, 0.02, 0.02))), ("Metallic", b.scalar("Metallic", 0.6)),
           ("PaintRough", b.scalar("PaintRough", 0.38)), ("FlakeAmount", b.scalar("FlakeAmount", 0.6)),
           ("ClearCoat", b.scalar("ClearCoat", 1.0)), ("CoatRough", b.scalar("CoatRough", 0.03))]
    outs = [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oMetal", MP.MP_METALLIC, 1),
            ("oNormal", MP.MP_NORMAL, 3), ("oCoat", MP_COAT, 1), ("oCoatRough", MP_COAT_ROUGH, 1)]
    b.shade("CarPaint", CARPAINT, ins, outs)
    # phap tuyen lop son duoi (vay kim loai) - can r.ClearCoatNormal=True (DefaultEngine.ini)
    try:
        bottom = b.node(unreal.MaterialExpressionClearCoatNormalCustomOutput, -200)
        bn = b.custom("CarPaintFlakeNormal", CARPAINT + "\nreturn oBottomN;", ins, 3)
        if not _connect(bn, [""], bottom, ["", "Input"]):
            raise RuntimeError("khong noi duoc")
    except Exception as ex:  # noqa: BLE001
        warn(f"M_TokyoCarPaint: bo qua phap tuyen lop duoi ({ex})")
    return b.finish(("used_with_skeletal_mesh", "used_with_instanced_static_meshes", "used_with_nanite"),
                    shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT)


BUSPAINT = r"""
int v = (int)clamp(floor(Variant + 0.5), 0.0, 2.0);
float3 stripeCols[3] = { float3(0.02, 0.16, 0.42), float3(0.42, 0.03, 0.02), float3(0.03, 0.22, 0.08) };
float3 oBase = lerp(float3(0.74, 0.73, 0.69), stripeCols[v], step(0.5, UV1.x));
float oRough = 0.32;
float oCoat = 1.0;
float oCoatRough = lerp(0.06, 0.02, saturate(Wetness));
"""


def make_bus_paint(mpc, tx):
    b = MatBuilder("M_TokyoBusPaint", mpc, tx)
    ins = [("UV1", b.uv(1)), ("Variant", b.instance_data(0)), ("Wetness", b.mpc_param("Wetness"))]
    b.shade("BusPaint", BUSPAINT, ins, [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1),
                                        ("oCoat", MP_COAT, 1), ("oCoatRough", MP_COAT_ROUGH, 1)])
    return b.finish(TREE_USAGE, shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT)


VGLASS = r"""
float3 oBase = float3(0.006, 0.007, 0.008);
float oRough = 0.04;
float3 oEmissive = float3(0.85, 0.92, 1.0) * (0.02 + Night) * Interior;
"""

VLIGHT = LIB + r"""
int k = (int)clamp(floor(UV1.x + 0.5), 0.0, 3.0);
float3 cols[4] = { float3(1.0, 0.95, 0.85), float3(1.0, 0.03, 0.01), float3(1.0, 0.45, 0.04), float3(0.9, 0.95, 1.0) };
float gains[4] = { 1.0, 0.45, 0.35, 0.25 };
float dayK[4] = { 0.25, 0.4, 0.6, 0.0 };
float3 c = cols[k];
float pattern = 1.0;
if (k == 2)
{
    float2 cellP = floor(UV / 0.012);
    float ch = floor(cellP.x / 6.0);
    float inChar = step(frac(cellP.x / 6.0), 0.8) * step(2.0, cellP.y) * step(cellP.y, 18.0);
    pattern = inChar * step(0.45, tk.H12(cellP + ch * 3.1)) * step(0.15, tk.H12(float2(ch, 1.7)));
    pattern *= tk.Dots(UV / 0.012, 0.4, 0.2) / 0.5;
}
float3 oEmissive = c * LightGlow * gains[k] * lerp(dayK[k], 1.0, Night) * pattern;
float3 oBase = c * 0.2;
float oRough = 0.1;
"""

SIMPLE = r"""
float3 oBase = BaseC.rgb;
float oRough = lerp(Rough, Rough * 0.4, saturate(Wetness));
float oMetal = Metal;
"""


def make_vehicle_parts(mpc, tx):
    mats = {}
    b = MatBuilder("M_TokyoVehicleGlass", mpc, tx)
    b.shade("VGlass", VGLASS, [("Night", b.mpc_param("Night")), ("Interior", b.scalar("Interior", 60.0))],
            [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    mats["Glass"] = b.finish(TREE_USAGE)
    b = MatBuilder("M_TokyoVehicleLight", mpc, tx)
    b.shade("VLight", VLIGHT, [("UV", b.uv(0)), ("UV1", b.uv(1)), ("Night", b.mpc_param("Night")),
                               ("LightGlow", b.scalar("LightGlow", 2500.0))],
            [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oEmissive", MP.MP_EMISSIVE_COLOR, 3)])
    mats["Light"] = b.finish(TREE_USAGE)
    for slot, name, col, rough, metal in (("Tire", "M_TokyoTire", (0.025, 0.025, 0.027), 0.85, 0.0),
                                          ("Trim", "M_TokyoTrim", (0.04, 0.04, 0.045), 0.45, 0.2)):
        b = MatBuilder(name, mpc, tx)
        b.shade("Simple", SIMPLE, [("BaseC", b.vector("BaseColor", col)), ("Rough", b.scalar("Roughness", rough)),
                                   ("Metal", b.scalar("Metallic", metal)), ("Wetness", b.mpc_param("Wetness"))],
                [("oBase", MP.MP_BASE_COLOR, 3), ("oRough", MP.MP_ROUGHNESS, 1), ("oMetal", MP.MP_METALLIC, 1)])
        mats[slot] = b.finish(TREE_USAGE)
    return mats


# ---- Mua: vet mua tren ong tru quanh camera ----------------------------------------------------
RAIN = LIB + r"""
float x = UV.x * Density;
float col = floor(x);
float fx = frac(x);
float r = tk.H12(float2(col, Layer * 7.0));
float r2 = tk.H12(float2(col, Layer * 7.0 + 3.0));
// UV.y = 0 o dinh ong, 1 o day: giot mua di xuong khi UV.y tang theo thoi gian; dau giot o duoi, vet keo len tren.
float y = frac(UV.y * 2.0 - TimeS * Speed * (0.8 + 0.4 * r) + r2 * 10.0);
float streak = smoothstep(0.0, 0.07, y) * (1.0 - smoothstep(0.07, 0.08, y));
float width = exp(-pow((fx - 0.5) / 0.12, 2.0));
float m = streak * width * step(r2, 0.55);
// Do sang co dinh tren man hinh bat ke phoi sang (ngay 80.000 lux hay dem duoi den duong): chia cho EyeAdaptation.
float3 tint = lerp(float3(0.70, 0.74, 0.80), float3(0.85, 0.72, 0.60), Night);
float3 oEmissive = tint * Bright * lerp(1.0, 0.55, Night) * m / max(EyeAdapt, 1e-8);
float oOpacity = saturate(m * Rain * 0.45);
"""


def make_rain(mpc, tx):
    b = MatBuilder("M_TokyoRain", mpc, tx)
    ins = [("UV", b.uv(0)), ("TimeS", b.time()), ("Rain", b.mpc_param("Rain")), ("Night", b.mpc_param("Night")),
           ("Density", b.scalar("Density", 220.0)), ("Speed", b.scalar("Speed", 2.6)), ("Layer", b.scalar("Layer", 0.0)),
           ("Bright", b.scalar("Bright", 0.6)), ("EyeAdapt", b.simple("eyeadapt", unreal.MaterialExpressionEyeAdaptation))]
    b.shade("Rain", RAIN, ins, [("oEmissive", MP.MP_EMISSIVE_COLOR, 3), ("oOpacity", MP.MP_OPACITY, 1)])
    return b.finish((), blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT,
                    shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)


# ---- Mai che vai cua hang (mo-dun Facade_Awning): vai bat phu nhua, mau theo tung instance ------
AWNING = LIB + r"""
float3 pal[6] = { float3(0.05, 0.16, 0.09), float3(0.24, 0.035, 0.045), float3(0.035, 0.055, 0.14),
                  float3(0.55, 0.50, 0.40), float3(0.18, 0.10, 0.06), float3(0.42, 0.16, 0.04) };
int k = (int)clamp(floor(InstRnd * 6.0), 0.0, 5.0);
float3 albedo = pal[k] * (0.92 + 0.16 * NzS.r);
// bac mau theo nang va bui: phan tren doc sang hon, mep duoi ban hon
float dirt = saturate(Grime.r * 0.7 + Grime.g * 0.3) * 0.45;
albedo *= lerp(1.0, 0.72, dirt);
float rough = 0.74 + 0.12 * dirt;
float3 n = float3((NzS.g - 0.5) * 0.08, (NzS.b - 0.5) * 0.08, 1.0);
float spec = 0.45;
tk.Wet(albedo, rough, n, spec, 0.25, Wetness, 0.0, float2(0.0, 0.0));
float3 oBase = albedo;
float oRough = rough;
float3 oNormal = normalize(n);
float oAO = 1.0;
float oSpec = spec;
"""


def make_awning(mpc, tx):
    b = MatBuilder("M_TokyoAwning", mpc, tx)
    ins = [("InstRnd", b.instance_random()), ("NzS", (b.tex("T_Noise", b.uv(0, 0.7)), "RGB")),
           ("Grime", (b.tex("T_Grime", b.uv(0, 1 / 3.0)), "RGB")), ("Wetness", b.mpc_param("Wetness"))]
    b.shade("Awning", AWNING, ins, STD_OUT)
    return b.finish(TREE_USAGE)


def make_materials(mpc, tx):
    m = {"Paint": make_paint(mpc, tx), "Facade": make_facade(mpc, tx), "Road": make_road(mpc, tx),
         "Marking": make_marking(mpc, tx)}
    m["Sidewalk"] = make_paver("M_TokyoSidewalk", (0.95, 0.95, 0.97), mpc, tx)
    m["Footway"] = make_paver("M_TokyoFootway", (1.05, 0.80, 0.68), mpc, tx)
    # Center Gai: tint lay tu do mau anh chup that (docs/CENTER_GAI.md): gach xuong ca ~ 0.5 lan do sang
    # dai gach hai ben, am (do/luc ~ 1.2); dai hai ben xam be am
    m["CGBrick"] = make_paver("M_TokyoCGBrick", (1.28, 1.16, 1.18), mpc, tx, "Herring", 1.0)
    m["CGPaver"] = make_paver("M_TokyoCGPaver", (1.32, 1.24, 1.16), mpc, tx, "BrickPave", 1.0)
    m["Curb"] = make_concrete("M_TokyoCurb", mpc, tx, (0.85, 0.85, 0.83), 0.6, scale=1.0)
    m["Bridge"] = make_concrete("M_TokyoBridge", mpc, tx, (0.72, 0.72, 0.70), 0.9)
    m["Roof"] = make_concrete("M_TokyoRoof", mpc, tx, (0.42, 0.44, 0.42), 1.0, use_seed=True, scale=3.0)
    m["Concrete"] = make_concrete("M_TokyoConcrete", mpc, tx, (0.82, 0.81, 0.78), 0.8, use_uv1=True)
    m["Park"] = make_park(mpc, tx)
    m["Rail"] = make_rail(mpc, tx)
    m["Tactile"] = make_tactile(mpc, tx)
    m["Manhole"] = make_manhole(mpc, tx)
    m["Metal"] = make_metal(mpc, tx)
    m["Wire"] = make_wire(mpc, tx)
    m["Sign"] = make_sign(mpc, tx)
    m["CGSign"] = make_sign(mpc, tx, "M_TokyoCGSign", "T_CGSigns_C", "T_CGSigns_E")
    m["CGShop"] = make_cg_shop(mpc, tx)
    m["Screen"] = make_screen(mpc, tx)
    m["Signal"] = make_signal(mpc, tx)
    m["Awning"] = make_awning(mpc, tx)
    props = {"Bark": make_bark(mpc, tx), "Leaves": make_leaves(mpc, tx), "CarPaint": make_bus_paint(mpc, tx),
             "Rain": make_rain(mpc, tx)}
    props.update(make_vehicle_parts(mpc, tx))
    m["_CarPaint"] = make_carpaint(mpc, tx)
    # do vat thanh pho bo tron: moi slot dung M_TokyoProp (ATokyoCity dat mau tung slot), poster va rem vai rieng
    m["_Prop"] = make_prop(mpc, tx)
    m["_Poster"] = make_poster(mpc, tx)
    m["_Cloth"] = make_cloth(mpc, tx)
    return m, props


# ------------------------------------------------------------------------------------------
# 6. Nhap o ban do va do vat
# ------------------------------------------------------------------------------------------

def assets_in(folder, cls):
    out = []
    if not eal.does_directory_exist(folder):
        return out
    for path in eal.list_assets(folder, recursive=True, include_folder=False):
        obj = eal.load_asset(path)
        if isinstance(obj, cls):
            out.append(obj)
    return out


def import_glb(path, dest):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", dest)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    asset_tools.import_asset_tasks([task])


def match_slot(slot, imported_name, names):
    """Ten slot -> khoa vat lieu: khop chinh xac truoc, sau do ten dai truoc (Signal truoc Sign)."""
    s = slot.lower()
    for k in names:
        if k.lower() == s:
            return k
    by_len = sorted(names, key=len, reverse=True)
    for text in (s, imported_name.lower()):
        for k in by_len:
            if k.lower() in text:
                return k
    return None


def setup_mesh(mesh, mats, names, nanite=True, collision=True):
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    # UV tinh bang met (toi vai tram met): can do chinh xac 32 bit de luoi cua so khong bi rung.
    try:
        bs = sub.get_lod_build_settings(mesh, 0)
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", True)
        sub.set_lod_build_settings(mesh, 0, bs)
    except Exception as ex:  # noqa: BLE001
        warn(f"{mesh.get_name()}: khong dat duoc build settings ({ex})")
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(nanite))
    for prop, value in (("fallback_target", getattr(unreal.NaniteFallbackTarget, "PERCENT_TRIANGLES", None)),
                        ("fallback_percent_triangles", 1.0), ("keep_percent_triangles", 1.0)):
        if value is not None:
            try:
                ns.set_editor_property(prop, value)
            except Exception:  # noqa: BLE001 - thuoc tinh khong co o ban engine nay
                pass
    try:
        sub.set_nanite_settings(mesh, ns, apply_changes=True)
    except Exception:  # noqa: BLE001
        mesh.set_editor_property("nanite_settings", ns)
    body = mesh.get_editor_property("body_setup")
    if body is not None:
        flag = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collision else unreal.CollisionTraceFlag.CTF_USE_DEFAULT
        body.set_editor_property("collision_trace_flag", flag)
    elif collision:
        warn(f"{mesh.get_name()}: chua co BodySetup, kiem tra va cham trong Static Mesh Editor")
    missing = []
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name"))
        imported = sm.get_editor_property("material_interface")
        key = match_slot(slot, imported.get_name() if imported else "", names)
        if key is None:
            missing.append(slot)
            continue
        mesh.set_material(i, mats[key])
    if missing:
        warn(f"{mesh.get_name()}: khong nhan ra slot {missing}")
    eal.save_loaded_asset(mesh)


def cleanup_imported_materials(folder):
    for path in eal.list_assets(folder, recursive=True, include_folder=False):
        obj = eal.load_asset(path)
        if isinstance(obj, (unreal.MaterialInterface, unreal.Texture)):
            try:
                eal.delete_asset(path)
            except Exception:  # noqa: BLE001 - con duoc tham chieu thi de nguyen
                pass


def import_tiles(world, project_dir, mats, reimport):
    tiles = []
    with unreal.ScopedSlowTask(len(world["tiles"]), "Nhap o ban do Shibuya") as slow:
        slow.make_dialog(True)
        for t in world["tiles"]:
            if slow.should_cancel():
                raise RuntimeError("Da huy")
            slow.enter_progress_frame(1, f"Nhap {t['name']}")
            folder = f"{TILE_DIR}/{t['name']}"
            meshes = [] if reimport else assets_in(folder, unreal.StaticMesh)
            if not meshes:
                glb = os.path.join(project_dir, "MapData", *t["file"].split("/"))
                if not os.path.exists(glb):
                    raise RuntimeError(f"Thieu {glb}. Chay Tools/build_tiles.py truoc.")
                import_glb(glb, folder)
                meshes = assets_in(folder, unreal.StaticMesh)
                if not meshes:
                    raise RuntimeError(f"Nhap {glb} khong tao ra Static Mesh nao (plugin Interchange/glTF co bat?)")
                if len(meshes) > 1:
                    warn(f"{t['name']}: nhap ra {len(meshes)} mesh, dung tat ca")
                cleanup_imported_materials(folder)
            for m in meshes:
                setup_mesh(m, mats, SLOTS)
            tiles.append((t, meshes))
    return tiles


def import_facade_modules(project_dir, content_dir, mats, reimport):
    """Nhap cac mo-dun chi tiet mat tien theo danh sach "modules" trong shibuya_facade.json (dung thu tu)."""
    head_path = os.path.join(content_dir, "MapData", "shibuya_facade.json")
    if not os.path.exists(head_path):
        warn("Chua co MapData/shibuya_facade.json: chay Tools/build_tiles.py ban moi de co chi tiet mat tien")
        return [], []
    with open(head_path, encoding="utf-8") as f:
        names = [m[0] for m in json.load(f).get("modules", [])]
    out = []
    for name in names:
        folder = f"{FACADE_DIR}/{name}"
        meshes = [] if reimport else assets_in(folder, unreal.StaticMesh)
        if not meshes:
            glb = os.path.join(project_dir, "MapData", "Facade", name + ".glb")
            if not os.path.exists(glb):
                warn(f"Thieu {glb}. Chay Tools/make_props.py ban moi.")
                out.append(None)
                continue
            import_glb(glb, folder)
            meshes = assets_in(folder, unreal.StaticMesh)
            if not meshes:
                warn(f"Nhap {glb} khong tao ra Static Mesh nao")
                out.append(None)
                continue
            cleanup_imported_materials(folder)
        mesh = meshes[0]
        # Nanite: hang tram nghin instance, bong VSM duoc cache; khong va cham (tuong nha da chan nguoi choi)
        setup_mesh(mesh, mats, FACADE_SLOTS, nanite=True, collision=False)
        out.append(mesh)
    log(f"mo-dun mat tien: {sum(1 for m in out if m)}/{len(names)}")
    return names, out


def import_props(project_dir, prop_mats, reimport):
    out = {}
    for name in PROPS:
        folder = f"{PROP_DIR}/{name}"
        meshes = [] if reimport else assets_in(folder, unreal.StaticMesh)
        if not meshes:
            glb = os.path.join(project_dir, "MapData", "Props", name + ".glb")
            if not os.path.exists(glb):
                raise RuntimeError(f"Thieu {glb}. Chay Tools/make_props.py truoc.")
            import_glb(glb, folder)
            meshes = assets_in(folder, unreal.StaticMesh)
            if not meshes:
                raise RuntimeError(f"Nhap {glb} khong tao ra Static Mesh nao")
            cleanup_imported_materials(folder)
        mesh = meshes[0]
        setup_mesh(mesh, prop_mats, PROP_SLOTS, nanite=name != "RainCylinder", collision=False)
        out[name] = mesh
    log("do vat: " + ", ".join(f"{k} = {v.get_path_name()}" for k, v in out.items()))
    return out



def import_city_props(project_dir, mats, reimport):
    """Do vat thanh pho bo tron: thieu glb thi bo qua (ATokyoCity van dung khoi co ban cu, khong mat gi)."""
    slot_mats = {k: mats["_Prop"] for k in CITY_SLOTS}
    slot_mats["Poster"] = mats["_Poster"]
    slot_mats["Cloth"] = mats["_Cloth"]
    out = {}
    for name in CITY_PROPS:
        folder = f"{PROP_DIR}/{name}"
        meshes = [] if reimport else assets_in(folder, unreal.StaticMesh)
        if not meshes:
            glb = os.path.join(project_dir, "MapData", "Props", name + ".glb")
            if not os.path.exists(glb):
                warn(f"Thieu {glb} (chay Tools/make_city_props.py): {name} dung khoi co ban cu")
                continue
            import_glb(glb, folder)
            meshes = assets_in(folder, unreal.StaticMesh)
            if not meshes:
                warn(f"Nhap {glb} khong tao ra Static Mesh nao: {name} dung khoi co ban cu")
                continue
            cleanup_imported_materials(folder)
        mesh = meshes[0]
        setup_mesh(mesh, slot_mats, CITY_SLOTS, nanite=True, collision=False)
        out[name] = mesh
    log(f"do vat thanh pho bo tron: {len(out)}/{len(CITY_PROPS)}")
    return out


ROTATIONS = []
for _yaw in (0, 90, 180, 270):
    for _mirror in (1, -1):
        for _scale in (1.0, 100.0, 0.01):
            ROTATIONS.append((_yaw, _mirror, _scale))


def transform_box(bmin, bmax, yaw, mirror, scale):
    c, s = round(math.cos(math.radians(yaw))), round(math.sin(math.radians(yaw)))
    xs, ys = [], []
    zs = [bmin[2] * scale, bmax[2] * scale]
    for x in (bmin[0], bmax[0]):
        for y in (bmin[1], bmax[1]):
            x1, y1 = x * scale, y * mirror * scale
            xs.append(x1 * c - y1 * s)
            ys.append(x1 * s + y1 * c)
    return [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]


def choose_transform(tiles):
    """Tim phep quay/doi xung/ty le dua khung bao cua mesh khop shibuya_world.json (truc glTF -> Unreal)."""
    boxes = []
    for t, meshes in tiles:
        lo, hi = [1e18] * 3, [-1e18] * 3
        for m in meshes:
            bb = m.get_bounding_box()
            mn, mx = bb.get_editor_property("min"), bb.get_editor_property("max")
            lo = [min(lo[0], mn.x), min(lo[1], mn.y), min(lo[2], mn.z)]
            hi = [max(hi[0], mx.x), max(hi[1], mx.y), max(hi[2], mx.z)]
        boxes.append((t, lo, hi))
    best, best_err = (0, 1, 1.0), float("inf")
    for cand in ROTATIONS:
        err = 0.0
        for t, lo, hi in boxes:
            a, b = transform_box(lo, hi, *cand)
            err = max(err, max(abs(a[i] - t["min"][i]) for i in range(3)), max(abs(b[i] - t["max"][i]) for i in range(3)))
        if err < best_err - 1e-6:
            best, best_err = cand, err
    if best_err > 50.0:
        warn(f"Khung bao o ban do lech {best_err:.0f} cm so voi shibuya_world.json - kiem tra lai truc khi nhap glTF")
    else:
        log(f"Truc nhap glTF: quay {best[0]} do, doi xung Y {best[1]}, ty le {best[2]} (sai lech {best_err:.1f} cm)")
    return best


# ------------------------------------------------------------------------------------------
# 7. Level: anh sang, khi quyen, suong mu the tich, hau ky
# ------------------------------------------------------------------------------------------

def tag_actor(actor, label, folder):
    tags = list(actor.get_editor_property("tags"))
    tags.append(TAG)
    actor.set_editor_property("tags", tags)
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    return actor


def set_soft(obj, prop, value, path, is_class=False):
    """Gan TSoftObjectPtr/TSoftClassPtr: Python nhan truc tiep doi tuong, neu khong thi dung duong dan."""
    try:
        obj.set_editor_property(prop, value)
    except Exception:  # noqa: BLE001
        obj.set_editor_property(prop, unreal.SoftClassPath(path) if is_class else unreal.SoftObjectPath(path))


def find_asset(class_name, preferred, keywords):
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    assets = ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", class_name), True)
    names = [(str(a.asset_name), str(a.package_name)) for a in assets]
    for want in preferred:
        for n, pkg in names:
            if n == want:
                return f"{pkg}.{n}"
    for n, pkg in names:
        if any(k.lower() in n.lower() for k in keywords) and not pkg.startswith("/Engine"):
            return f"{pkg}.{n}"
    return None


def E(enum_name, *values):
    """Gia tri enum theo ten; None neu ban engine khong co."""
    cls = getattr(unreal, enum_name, None)
    return enum_value(cls, *values) if cls is not None else None


def set_pp(st, name, value):
    """Dat mot muc Post Process kem co override_<ten>. Bo qua neu ban engine khong co."""
    if value is None:
        warn(f"Post Process: bo qua {name}")
        return False
    ok = try_set(st, name, value, quiet=True)
    if ok:
        try_set(st, "override_" + name, True, quiet=True)
    else:
        warn(f"Post Process: bo qua {name}")
    return ok


def setup_post(ppv):
    st = ppv.get_editor_property("settings")
    # Hau ky kieu anh chup that (may anh/dien thoai tot), khong phai kieu phim: hat nhieu cam bien rat nhe (manh hon
    # mot chut ve dem nhu ISO cao, ATokyoDayNight doi), quang sai mau chi o mep khung, khong lens flare gia,
    # vignette va motion blur rat nhe, lam net nhe nhu anh may anh. Tonemapper Filmic mac dinh cua UE5, mau trung
    # tinh. ATokyoDayNight doi khoang phoi sang, bloom, can bang trang, hat nhieu theo gio khi choi.
    # Phoi sang tu dong (histogram) trong khoang EV100 hep; local exposure nhe nhu che do HDR cua dien thoai.
    set_pp(st, "auto_exposure_method", E("AutoExposureMethod", "AEM_HISTOGRAM"))
    set_pp(st, "auto_exposure_min_brightness", 9.0)
    set_pp(st, "auto_exposure_max_brightness", 15.5)
    set_pp(st, "auto_exposure_bias", 0.3)
    set_pp(st, "auto_exposure_speed_up", 2.0)
    set_pp(st, "auto_exposure_speed_down", 1.2)
    set_pp(st, "local_exposure_highlight_contrast_scale", 0.8)
    set_pp(st, "local_exposure_shadow_contrast_scale", 0.9)
    set_pp(st, "local_exposure_detail_strength", 1.0)
    set_pp(st, "bloom_method", E("BloomMethod", "BM_SOG"))
    set_pp(st, "bloom_intensity", 0.35)
    set_pp(st, "bloom_threshold", -1.0)
    set_pp(st, "lens_flare_intensity", 0.0)
    set_pp(st, "vignette_intensity", 0.18)
    set_pp(st, "scene_fringe_intensity", 0.12)
    set_pp(st, "chromatic_aberration_start_offset", 0.45)
    # hat nhieu cam bien: min (1 diem anh), it o vung sang, nhieu hon o vung toi nhu cam bien that
    set_pp(st, "film_grain_intensity", 0.1)
    set_pp(st, "film_grain_texel_size", 1.0)
    set_pp(st, "film_grain_intensity_shadows", 1.0)
    set_pp(st, "film_grain_intensity_midtones", 0.8)
    set_pp(st, "film_grain_intensity_highlights", 0.35)
    set_pp(st, "motion_blur_amount", 0.2)
    set_pp(st, "motion_blur_max", 1.0)
    set_pp(st, "white_temp", 6500.0)
    # Tonemapper: dung gia tri mac dinh cua UE5 (khong pha mau xanh-cam kieu phim)
    set_pp(st, "film_slope", 0.88)
    set_pp(st, "film_toe", 0.55)
    set_pp(st, "film_shoulder", 0.26)
    set_pp(st, "film_black_clip", 0.0)
    set_pp(st, "film_white_clip", 0.04)
    # Pha mau nhe cho thanh pho "lung linh" hon (khong kieu phim xanh-cam): bao hoa +8%, tuong phan +4%,
    # vung sang hoi am, vung toi hoi lanh (tach tong rat nhe) - ATokyoDayNight khong dong vao cac muc nay
    V4 = getattr(unreal, "Vector4", None)
    if V4 is not None:
        set_pp(st, "color_saturation", V4(1.08, 1.08, 1.08, 1.0))
        set_pp(st, "color_contrast", V4(1.04, 1.04, 1.04, 1.0))
        set_pp(st, "color_gain_highlights", V4(1.03, 1.01, 0.97, 1.0))
        set_pp(st, "color_gain_shadows", V4(0.97, 0.99, 1.03, 1.0))
        set_pp(st, "color_saturation_highlights", V4(0.97, 0.97, 0.97, 1.0))
    # Lumen. Gia tri o day de xem trong editor (tuong duong muc Rat cao); khi choi TokyoGraphics dat lai theo
    # muc chat luong (phim G) de may yeu van chay duoc.
    set_pp(st, "dynamic_global_illumination_method", E("DynamicGlobalIlluminationMethod", "LUMEN"))
    set_pp(st, "reflection_method", E("ReflectionMethod", "LUMEN"))
    set_pp(st, "lumen_scene_lighting_quality", 1.0)
    set_pp(st, "lumen_scene_detail", 1.0)
    set_pp(st, "lumen_scene_view_distance", 25000.0)
    set_pp(st, "lumen_final_gather_quality", 1.5)
    set_pp(st, "lumen_final_gather_lighting_update_speed", 1.5)
    set_pp(st, "lumen_reflection_quality", 1.5)
    set_pp(st, "lumen_max_trace_distance", 25000.0)
    set_pp(st, "lumen_max_roughness_to_trace_reflections", 0.45)
    set_pp(st, "lumen_surface_cache_resolution", 1.0)
    set_pp(st, "lumen_front_layer_translucency_reflections", True)
    hit = E("LumenRayLightingModeOverride", "HIT_LIGHTING_FOR_REFLECTIONS", "HIT_LIGHTING") or \
        E("LumenRayLightingMode", "HIT_LIGHTING_FOR_REFLECTIONS", "HIT_LIGHTING")
    set_pp(st, "lumen_ray_lighting_mode", hit)
    ppv.set_editor_property("settings", st)


def build_level(world, tiles, xf, props, mats, facade=None, city_props=None):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if eal.does_asset_exist(LEVEL):
        les.load_level(LEVEL)
    else:
        try:
            ok = les.new_level(LEVEL, False)
        except TypeError:
            ok = les.new_level(LEVEL)
        if not ok:
            raise RuntimeError(f"khong tao duoc level {LEVEL}")
    for a in eas.get_all_level_actors():
        if a.actor_has_tag(TAG):
            eas.destroy_actor(a)

    yaw, mirror, scale = xf
    rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=float(yaw))
    for t, meshes in tiles:
        for m in meshes:
            a = eas.spawn_actor_from_object(m, unreal.Vector(0, 0, 0), rot)
            a.set_actor_scale3d(unreal.Vector(scale, scale * mirror, scale))
            tag_actor(a, f"Tile_{t['name']}", "Tokyo/Tiles")

    # Don vi vat ly that: mat troi 110.000 lux ngoai khi quyen, den duong 4.000 lm, emissive tinh bang nit (cd/m2).
    # Nho vay ti le giua bau troi, den duong, bien hieu va man hinh LED dung nhu ngoai doi.
    # MOT DirectionalLight duy nhat: ATokyoDayNight quay no theo mat troi Tokyo, ban dem chuyen thanh mat trang.
    # Mau do/cam luc hoang hon do khi quyen tu tinh.
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 5000), unreal.Rotator(0, -40, 0))
    tag_actor(sun, "Sun", "Tokyo/Sky")
    sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    try_set(sun_c, "atmosphere_sun_light", True)
    try_set(sun_c, "intensity", 110000.0)
    # Den chinh cho forward shading / vat trong suot / may: uu tien cao hon moi DirectionalLight khac
    try_set(sun_c, "forward_shading_priority", 10, quiet=True)
    try_set(sun_c, "use_temperature", False)
    try_set(sun_c, "light_source_angle", 0.6)
    try_set(sun_c, "contact_shadow_length", 0.03)
    try_set(sun_c, "cast_cloud_shadows", True, quiet=True)
    try_set(sun_c, "per_pixel_atmosphere_transmittance", True, quiet=True)
    try_set(sun_c, "volumetric_scattering_intensity", 1.5)

    sky_atm = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    tag_actor(sky_atm, "SkyAtmosphere", "Tokyo/Sky")
    atm = sky_atm.get_component_by_class(unreal.SkyAtmosphereComponent)
    if atm is not None:
        # Khong khi do thi: nhieu hat Mie hon (troi hoang hon cam dam, xa mo suong), Rayleigh mac dinh cua Trai Dat
        try_set(atm, "mie_scattering_scale", 0.0065)
        try_set(atm, "mie_absorption_scale", 0.0009)
        try_set(atm, "mie_anisotropy", 0.82)
        try_set(atm, "mie_exponential_distribution", 1.6)
        try_set(atm, "aerial_pespective_view_distance_scale", 1.6, quiet=True) or \
            try_set(atm, "aerial_perspective_view_distance_scale", 1.6, quiet=True)
        try_set(atm, "multi_scattering_factor", 1.0)
        try_set(atm, "height_fog_contribution", 1.0, quiet=True)

    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 3000))
    tag_actor(sky, "SkyLight", "Tokyo/Sky")
    sky_c = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    try_set(sky_c, "real_time_capture", True)

    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    tag_actor(fog, "HeightFog", "Tokyo/Sky")
    fog_c = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    try_set(fog_c, "fog_density", 0.01)
    try_set(fog_c, "fog_height_falloff", 0.06)
    try_set(fog_c, "start_distance", 800.0)
    try_set(fog_c, "fog_max_opacity", 0.95)
    # Mau suong la do sang tuyet doi (nit): de 0 cho bau troi/khi quyen tu tinh; ATokyoDayNight them anh sang
    # o nhiem do thi (cam xam) ve dem.
    black = unreal.LinearColor(r=0.0, g=0.0, b=0.0, a=1.0)
    try_set(fog_c, "fog_inscattering_luminance", black, quiet=True) or try_set(fog_c, "fog_inscattering_color", black, quiet=True)
    try_set(fog_c, "directional_inscattering_luminance", black, quiet=True) or \
        try_set(fog_c, "directional_inscattering_color", black, quiet=True)
    # Suong mu the tich: quang sang quanh den, bien hieu, man hinh luc chang vang / mua
    try_set(fog_c, "volumetric_fog", True)
    try_set(fog_c, "volumetric_fog_scattering_distribution", 0.65)
    try_set(fog_c, "volumetric_fog_albedo", unreal.Color(r=230, g=232, b=235, a=255))
    try_set(fog_c, "volumetric_fog_extinction_scale", 1.2)
    try_set(fog_c, "volumetric_fog_distance", 9000.0)
    try_set(fog_c, "volumetric_fog_start_distance", 0.0, quiet=True)

    tag_actor(eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0)), "Clouds", "Tokyo/Sky")
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    tag_actor(ppv, "PostProcess", "Tokyo/Sky")
    try_set(ppv, "unbound", True)
    try:
        setup_post(ppv)
    except Exception as ex:  # noqa: BLE001
        warn(f"khong dat duoc Post Process: {ex}")

    # Actor cua game
    city_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoCity")
    dn_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoDayNight")
    dress_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoStreetDressing")
    if city_cls is None or dn_cls is None or dress_cls is None:
        raise RuntimeError("Chua build module C++ TokyoTrip ban moi (thieu TokyoCity/TokyoDayNight/TokyoStreetDressing)")
    dn = tag_actor(eas.spawn_actor_from_class(dn_cls, unreal.Vector(0, 0, 0)), "TokyoDayNight", "Tokyo")
    # Mo man ban ngay nhu anh chup Shibuya that; phim N doi Ngay / Chieu vang / Gio xanh / Dem.
    # Nang mua he gan trua (19/7, 10:30): mat troi cao ~68 do, sang gat, bong toa nha van cat ngang mat pho.
    try_set(dn, "day_of_year", 200)
    try_set(dn, "day_hour", 10.5)
    try_set(dn, "hour", 13.0)
    try_set(dn, "start_at_blue_hour", False)
    try_set(dn, "start_preset", E("TokyoTimePreset", "DAY"), quiet=True)
    rain = props.get("RainCylinder")
    if rain is not None:
        set_soft(dn, "rain_mesh", rain, rain.get_path_name())
    set_soft(dn, "rain_material", mats["_Rain"], mats["_Rain"].get_path_name())

    dress = tag_actor(eas.spawn_actor_from_class(dress_cls, unreal.Vector(0, 0, 0)), "TokyoStreetDressing", "Tokyo")
    # Do vat glb dung cung phep quay/doi xung/ty le nhu o ban do
    try_set(dress, "mesh_yaw", float(yaw))
    try_set(dress, "mesh_mirror_y", float(mirror))
    try_set(dress, "mesh_scale", float(scale))
    for prop, key in (("tree_keyaki", "Tree_Keyaki"), ("tree_ginkgo", "Tree_Ginkgo"), ("tree_maple", "Tree_Maple"),
                      ("bus_mesh", "Bus")):
        mesh = props.get(key)
        if mesh is not None:
            set_soft(dress, prop, mesh, mesh.get_path_name())
    try:
        dress.rebuild()
    except Exception:  # noqa: BLE001 - OnConstruction cung tu dung lai
        pass

    # Chi tiet mat tien hinh hoc (khung cua so, lam nhom, cuc nong may lanh, ong nuoc, mai che...) bang instancing
    facade_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoFacadeDetail")
    names, fmeshes = facade or ([], [])
    if facade_cls is None:
        warn("Chua build module C++ ban moi (thieu TokyoFacadeDetail): bo qua chi tiet mat tien")
    elif names:
        fda = tag_actor(eas.spawn_actor_from_class(facade_cls, unreal.Vector(0, 0, 0)), "TokyoFacadeDetail", "Tokyo")
        try_set(fda, "mesh_yaw", float(yaw))
        try_set(fda, "mesh_mirror_y", float(mirror))
        try_set(fda, "mesh_scale", float(scale))
        try:
            if not all(fmeshes):
                raise ValueError("thieu mesh")
            fda.set_editor_property("module_meshes", list(fmeshes))
        except Exception:  # noqa: BLE001 - mang TSoftObjectPtr: thu bang duong dan
            try:
                fda.set_editor_property("module_meshes",
                                        [unreal.SoftObjectPath(m.get_path_name() if m else "") for m in fmeshes])
            except Exception as ex:  # noqa: BLE001
                warn(f"khong gan duoc ModuleMeshes ({ex}); TokyoFacadeDetail se tim mesh theo ten trong {FACADE_DIR}")
        try:
            fda.rebuild()
        except Exception:  # noqa: BLE001 - OnConstruction cung tu dung lai
            pass

    city = tag_actor(eas.spawn_actor_from_class(city_cls, unreal.Vector(0, 0, 0)), "TokyoCity", "Tokyo")
    set_soft(city, "car_paint_material", mats["_CarPaint"], mats["_CarPaint"].get_path_name())
    # Do vat bo tron (cot den, may ban nuoc, hom thu, cua, bien, den long, torii, tuong, poster, rem vai): cung phep
    # quay/doi xung/ty le nhu o ban do; khoi co ban cu van giu va cham + tuong tac (an di khi co mesh moi)
    try_set(city, "mesh_yaw", float(yaw))
    try_set(city, "mesh_mirror_y", float(mirror))
    try_set(city, "mesh_scale", float(scale))
    set_soft(city, "prop_material", mats["_Prop"], mats["_Prop"].get_path_name())
    for key, mesh in (city_props or {}).items():
        prop = {"City_Lamp": "lamp_mesh", "City_Vending": "vending_mesh", "City_PostBox": "post_box_mesh",
                "City_Lantern": "lantern_mesh", "City_Torii": "torii_mesh", "City_Door": "door_mesh", "City_Sign": "sign_mesh",
                "City_StampStand": "stamp_stand_mesh", "City_Hachiko": "hachiko_mesh", "City_Moyai": "moyai_mesh",
                "City_Poster": "poster_mesh", "City_Noren": "noren_mesh"}[key]
        try:
            set_soft(city, prop, mesh, mesh.get_path_name())
        except Exception as ex:  # noqa: BLE001 - module C++ cu chua co thuoc tinh nay
            warn(f"TokyoCity chua co {prop} (build lai C++): {ex}")
    car_mesh = find_asset("SkeletalMesh", ("SKM_SportsCar", "SK_SportsCar"), ("SportsCar", "OffroadCar"))
    car_anim = find_asset("AnimBlueprint", ("ABP_SportsCar", "ABP_Sportscar"), ("SportsCar", "OffroadCar"))
    if car_mesh:
        set_soft(city, "car_mesh", eal.load_asset(car_mesh), car_mesh)
        if car_anim:
            cls = unreal.load_class(None, car_anim + "_C")
            if cls:
                set_soft(city, "car_anim_class", cls, car_anim + "_C", is_class=True)
        log(f"Xe: {car_mesh} / {car_anim}")
    else:
        warn("Chua co mo hinh xe. Them goi Vehicle (Add > Add Feature or Content Pack > Vehicle) roi chay lai script.")

    sx, sy, sz, syaw = world["spawn"]
    start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(sx, sy, sz + 100.0),
                                       unreal.Rotator(roll=0.0, pitch=0.0, yaw=float(syaw)))
    tag_actor(start, "PlayerStart_Hachiko", "Tokyo")

    # Noi that nam 1 km duoi mat duong: KillZ phai thap hon nhieu
    try:
        ws = unreal.EditorLevelLibrary.get_editor_world().get_world_settings()
        ws.set_editor_property("kill_z", -300000.0)
    except Exception as ex:  # noqa: BLE001
        warn(f"khong dat duoc KillZ: {ex}")

    les.save_current_level()
    log(f"Da luu level {LEVEL}")


# ------------------------------------------------------------------------------------------

def main(argv):
    reimport = "--reimport" in argv
    project_dir, content_dir = project_paths()
    wait_asset_registry()
    world_path = os.path.join(content_dir, "MapData", "shibuya_world.json")
    with open(world_path, encoding="utf-8") as f:
        world = json.load(f)
    log(f"Ban do: {len(world['tiles'])} o, {len(world['doors'])} cua, {len(world.get('trees', []))} cay, "
        f"{len(world.get('screens', []))} man hinh LED")
    textures = import_textures(project_dir, reimport)
    mpc = make_mpc()
    mats, prop_mats = make_materials(mpc, textures)
    mats["_Rain"] = prop_mats["Rain"]
    if "--materials-only" in argv:
        return
    tiles = import_tiles(world, project_dir, mats, reimport)
    props = import_props(project_dir, prop_mats, reimport)
    city_props = import_city_props(project_dir, mats, reimport)
    facade_mats = {"Metal": mats["Metal"], "Concrete": mats["Concrete"], "Trim": prop_mats["Trim"],
                   "Awning": mats["Awning"]}
    facade = import_facade_modules(project_dir, content_dir, facade_mats, reimport)
    xf = choose_transform(tiles)
    if "--no-level" not in argv:
        build_level(world, tiles, xf, props, mats, facade, city_props)
    eal.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
    if "--stamp" in argv:
        write_stamp(project_dir)
    log("Xong. Bam Play de bat dau o tuong Hachiko luc ban ngay. Phim N: doi gio, R: thoi tiet, G: chat luong do hoa. "
        + world.get("attribution", ""))


main(sys.argv[1:])
