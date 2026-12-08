"""Dung ban do Shibuya trong Unreal Engine 5.7 (chay ben trong Unreal Editor).

Viec script lam:
  1. Tao Material Parameter Collection MPC_TokyoTime (Night, Hour) ma ATokyoDayNight cap nhat.
  2. Tao vat lieu: M_TokyoPaint (vat lieu son dung cho noi that, cua, den...) va 10 vat lieu cho ban do
     (Facade, Roof, Road, Sidewalk, Curb, Footway, Park, Rail, Marking, Bridge). Tat ca deu ve bang
     node Custom HLSL nen khong can texture nao.
  3. Nhap 36 o ban do MapData/Tiles/*.glb: bat Nanite, va cham "complex as simple", UV do chinh xac
     cao, gan vat lieu theo ten slot, kiem tra khung bao voi shibuya_world.json (tu xu ly truc bi dao).
  4. Tao (hoac mo) level /Game/Shibuya, dat cac o ban do, TokyoCity, TokyoDayNight, PlayerStart,
     mat troi, bau troi, suong mu, may, Post Process roi luu lai.

Cach chay (sau khi da build C++ va mo duoc du an):
  - Trong Editor: Tools > Execute Python Script... > chon file nay, hoac
  - Output Log, o lenh chuyen sang "Python":  py "Content/Python/tokyo_import.py"
  - Hoac dong lenh:  UnrealEditor.exe TokyoTrip.uproject -ExecutePythonScript="Content/Python/tokyo_import.py"

Tuy chon (them sau ten file khi chay bang 'py'):
  --reimport        nhap lai tat ca o ban do ke ca khi da co
  --materials-only  chi tao lai MPC va vat lieu
  --no-level        khong dung level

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
TILE_DIR = ROOT + "/Tiles"
LEVEL = "/Game/Shibuya"
TAG = "TokyoImport"
SLOTS = ("Facade", "Roof", "Road", "Sidewalk", "Curb", "Footway", "Park", "Rail", "Marking", "Bridge")

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log("[TokyoTrip] " + msg)


def warn(msg):
    unreal.log_warning("[TokyoTrip] " + msg)


def try_set(obj, name, value):
    """Dat thuoc tinh neu phien ban engine co thuoc tinh do."""
    try:
        obj.set_editor_property(name, value)
        return True
    except Exception as ex:  # noqa: BLE001 - ten thuoc tinh co the doi giua cac ban engine
        warn(f"khong dat duoc {type(obj).__name__}.{name}: {ex}")
        return False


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
# 1. Material Parameter Collection
# ------------------------------------------------------------------------------------------

def make_mpc():
    mpc, created = load_or_create("MPC_TokyoTime", MAT_DIR, unreal.MaterialParameterCollection,
                                  unreal.MaterialParameterCollectionFactoryNew())
    params = list(mpc.get_editor_property("scalar_parameters"))
    have = {str(p.get_editor_property("parameter_name")) for p in params}
    changed = False
    for name, default in (("Night", 0.0), ("Hour", 9.5)):
        if name in have:
            continue
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", default)
        params.append(p)
        changed = True
    if changed:
        mpc.set_editor_property("scalar_parameters", params)
    eal.save_loaded_asset(mpc)
    log(f"MPC_TokyoTime {'da tao' if created else 'da co'}: Night, Hour")
    return mpc


# ------------------------------------------------------------------------------------------
# 2. Vat lieu
# ------------------------------------------------------------------------------------------

HASH = "frac(sin(dot({p}, float2(12.9898, 78.233))) * 43758.5453)"


def h2(p):
    return HASH.format(p=p)


class MatBuilder:
    """Ghep node vat lieu bang MaterialEditingLibrary."""

    def __init__(self, name, mpc):
        self.mat, _ = load_or_create(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.mat)
        self.mpc = mpc
        self.name = name
        self.row = 0
        self._cache = {}

    def _pos(self, col):
        self.row += 1
        return col, self.row * 140

    def node(self, cls, col=-900):
        x, y = self._pos(col)
        return mel.create_material_expression(self.mat, cls, x, y)

    def uv(self, index=0):
        key = ("uv", index)
        if key not in self._cache:
            n = self.node(unreal.MaterialExpressionTextureCoordinate)
            n.set_editor_property("coordinate_index", index)
            self._cache[key] = (n, "")
        return self._cache[key]

    def vertex_color(self):
        if "vc" not in self._cache:
            self._cache["vc"] = (self.node(unreal.MaterialExpressionVertexColor), "")
        return self._cache["vc"]

    def night(self):
        if "night" not in self._cache:
            n = self.node(unreal.MaterialExpressionCollectionParameter)
            n.set_editor_property("collection", self.mpc)
            n.set_editor_property("parameter_name", "Night")
            self._cache["night"] = (n, "")
        return self._cache["night"]

    def scalar(self, name, value):
        if name not in self._cache:
            n = self.node(unreal.MaterialExpressionScalarParameter)
            n.set_editor_property("parameter_name", name)
            n.set_editor_property("default_value", float(value))
            self._cache[name] = (n, "")
        return self._cache[name]

    def vector(self, name, rgb):
        if name not in self._cache:
            n = self.node(unreal.MaterialExpressionVectorParameter)
            n.set_editor_property("parameter_name", name)
            n.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
            self._cache[name] = (n, "")
        return self._cache[name]

    def custom(self, desc, code, inputs, float3=True):
        """inputs: danh sach (ten, (node, ten_dau_ra))."""
        n = self.node(unreal.MaterialExpressionCustom, -400)
        n.set_editor_property("description", desc)
        n.set_editor_property("code", code)
        n.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3 if float3
                              else unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        ins = []
        for name, _ in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", name)
            ins.append(ci)
        n.set_editor_property("inputs", ins)
        for name, (src, out) in inputs:
            if not mel.connect_material_expressions(src, out, n, name):
                raise RuntimeError(f"{self.name}: khong noi duoc dau vao {name} cua node {desc}")
        return n

    def out(self, node, prop, output=""):
        if not mel.connect_material_property(node, output, prop):
            raise RuntimeError(f"{self.name}: khong noi duoc {prop}")

    def finish(self, usages=()):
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


def make_paint(mpc):
    """M_TokyoPaint: Color, Roughness, Metallic, Glow, GlowAtNight (dung cho ATokyoCity/ATokyoInterior)."""
    b = MatBuilder("M_TokyoPaint", mpc)
    color = b.vector("Color", (0.5, 0.5, 0.5))
    b.out(color[0], unreal.MaterialProperty.MP_BASE_COLOR)
    b.out(b.scalar("Roughness", 0.6)[0], unreal.MaterialProperty.MP_ROUGHNESS)
    b.out(b.scalar("Metallic", 0.0)[0], unreal.MaterialProperty.MP_METALLIC)
    glow = b.custom("Glow", "return Glow * lerp(1.0, Night, saturate(GlowAtNight));",
                    [("Glow", b.vector("Glow", (0.0, 0.0, 0.0))), ("GlowAtNight", b.scalar("GlowAtNight", 0.0)),
                     ("Night", b.night())])
    b.out(glow, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return b.finish(("used_with_instanced_static_meshes", "used_with_skeletal_mesh"))


# Mat tien: UV0 = (met theo chu vi, -do cao met), UV1 = (kieu 0..7, cua hang 0/1), mau dinh R = so ngau nhien.
# Kieu: 0 nha rieng, 1 chung cu, 2 nha pho, 3 van phong, 4 thap kinh, 5 den chua, 6 nha ga, 7 trung tam mua sam.
FACADE_CODE = """
float h = abs(UV.y);
float u = UV.x;
int si = (int)clamp(floor(UV1.x + 0.5), 0.0, 7.0);
float shopF = step(0.5, UV1.y);
float seed = VC.r;
float3 wallA[8] = { float3(0.62, 0.58, 0.52), float3(0.56, 0.53, 0.49), float3(0.46, 0.44, 0.42), float3(0.40, 0.41, 0.43),
                    float3(0.28, 0.31, 0.34), float3(0.42, 0.08, 0.04), float3(0.50, 0.50, 0.48), float3(0.60, 0.57, 0.52) };
float3 wallB[8] = { float3(0.72, 0.70, 0.66), float3(0.44, 0.37, 0.31), float3(0.34, 0.30, 0.27), float3(0.52, 0.52, 0.52),
                    float3(0.20, 0.25, 0.30), float3(0.28, 0.16, 0.09), float3(0.40, 0.42, 0.45), float3(0.32, 0.31, 0.35) };
float spacing[8] = { 3.0, 3.2, 2.6, 1.8, 1.5, 4.0, 4.0, 6.0 };
float wFrac[8]   = { 0.45, 0.62, 0.62, 0.86, 0.94, 0.0, 0.90, 0.30 };
float zLo[8]     = { 0.30, 0.12, 0.30, 0.28, 0.05, 0.0, 0.25, 0.40 };
float zHi[8]     = { 0.75, 0.80, 0.80, 0.86, 0.97, 0.0, 0.90, 0.70 };
float wRough[8]  = { 0.85, 0.80, 0.75, 0.55, 0.35, 0.70, 0.60, 0.65 };
float3 wall = lerp(wallA[si], wallB[si], frac(seed * 7.31)) * (0.85 + 0.3 * frac(seed * 3.17));
float lv = floor(h / 3.4);
float fz = frac(h / 3.4);
float sp = spacing[si];
float colI = floor(u / sp);
float fx = frac(u / sp);
float hw = 0.5 * wFrac[si];
float win = step(0.5 - hw, fx) * step(fx, 0.5 + hw) * step(zLo[si], fz) * step(fz, zHi[si]) * step(0.01, hw);
float isApt = (si == 1) ? 1.0 : 0.0;
float isMall = (si == 7) ? 1.0 : 0.0;
float isShrine = (si == 5) ? 1.0 : 0.0;
float railM = isApt * step(0.06, fz) * step(fz, 0.34) * step(1.0, lv);
float bandM = isMall * step(0.84, fz) * step(fz, 0.98);
float bandHue = frac(seed * 13.7);
float3 bandCol = saturate(abs(frac(bandHue + float3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0);
float sf = shopF * (1.0 - step(1.0, lv)) * step(0.16, h);
float sfGlass = sf * step(0.04, fz) * step(fz, 0.74) * step(0.04, frac(u / 2.2));
float signM = sf * step(0.77, fz) * step(fz, 0.97);
float vSign = shopF * step(1.0, lv) * step(0.08, frac(u / 11.0)) * step(frac(u / 11.0), 0.16) * step(0.06, fz) * step(fz, 0.94)
            * step(lv, 7.0);
float signSeg = floor(u / 7.0) + lv * 3.0 * vSign;
float signHue = """ + HASH.format(p="float2(signSeg, seed * 91.7)") + """;
float3 signCol = lerp(float3(1.0, 1.0, 1.0), saturate(abs(frac(signHue + float3(0.0, 0.6667, 0.3333)) * 6.0 - 3.0) - 1.0), 0.8);
float rnd = """ + HASH.format(p="float2(colI, lv) + seed * 57.3") + """;
float isLit = step(rnd, LitFraction) * (1.0 - isShrine);
float3 lightCol = lerp(float3(1.0, 0.74, 0.45), float3(0.85, 0.92, 1.0), step(0.55, frac(rnd * 17.0)));
float3 glass = lerp(float3(0.035, 0.045, 0.055), float3(0.07, 0.10, 0.12), frac(seed * 5.0)) * (0.8 + 0.4 * rnd);
float wMask = saturate(win * (1.0 - sf) + sfGlass);
float3 baseC = lerp(wall, glass, wMask);
baseC = lerp(baseC, float3(0.62, 0.63, 0.64), railM * 0.7);
baseC = lerp(baseC, bandCol * 0.6, bandM);
baseC = lerp(baseC, signCol * 0.7, saturate(signM + vSign));
float roughV = lerp(wRough[si], 0.06, wMask);
roughV = lerp(roughV, 0.4, saturate(signM + vSign + bandM));
float3 em = win * (1.0 - sf) * isLit * lightCol * WindowGlow + sfGlass * float3(1.0, 0.93, 0.82) * ShopGlow;
em *= Night;
em += saturate(signM + vSign) * signCol * SignGlow * lerp(0.03, 1.0, Night);
em += bandM * bandCol * SignGlow * 0.35 * Night;
"""


def make_facade(mpc):
    b = MatBuilder("M_TokyoFacade", mpc)
    ins = [("UV", b.uv(0)), ("UV1", b.uv(1)), ("VC", b.vertex_color()), ("Night", b.night()),
           ("LitFraction", b.scalar("LitFraction", 0.55)), ("WindowGlow", b.scalar("WindowGlow", 3.0)),
           ("ShopGlow", b.scalar("ShopGlow", 8.0)), ("SignGlow", b.scalar("SignGlow", 14.0))]
    b.out(b.custom("FacadeColor", FACADE_CODE + "return baseC;", ins), unreal.MaterialProperty.MP_BASE_COLOR)
    b.out(b.custom("FacadeRough", FACADE_CODE + "return roughV;", ins, float3=False), unreal.MaterialProperty.MP_ROUGHNESS)
    b.out(b.custom("FacadeGlow", FACADE_CODE + "return em;", ins), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return b.finish(("used_with_nanite",))


# Vat lieu mat phang: UV0 tinh bang met trong he toa do ban do. Moi muc: (mau, do nham, emissive ve dem).
SURFACES = {
    "Roof": ("""
float2 g = frac(UV / 1.2);
float seam = 1.0 - step(0.03, g.x) * step(0.03, g.y);
float n = """ + h2("floor(UV / 1.2)") + """;
float3 c = float3(0.24, 0.24, 0.25) * (0.75 + 0.5 * VC.r) * (0.92 + 0.16 * n);
return lerp(c, c * 0.7, seam);""", 0.85),
    "Road": ("""
float n1 = """ + h2("floor(UV * 4.0)") + """;
float n2 = """ + h2("floor(UV * 0.35) + 7.0") + """;
return float3(0.040, 0.041, 0.045) * (0.85 + 0.15 * n1 + 0.25 * n2);""", 0.8),
    "Sidewalk": ("""
float2 g = frac(UV / 0.3);
float grout = 1.0 - step(0.05, g.x) * step(0.05, g.y);
float n = """ + h2("floor(UV / 0.3)") + """;
float3 c = float3(0.30, 0.29, 0.27) * (0.9 + 0.2 * n);
return lerp(c, c * 0.6, grout);""", 0.75),
    "Curb": ("""
float seam = 1.0 - step(0.02, frac(UV.x));
float n = """ + h2("floor(UV * 8.0)") + """;
float3 c = float3(0.42, 0.42, 0.40) * (0.93 + 0.14 * n);
return lerp(c, c * 0.6, seam);""", 0.7),
    "Footway": ("""
float2 q = UV / float2(0.2, 0.1);
q.x += 0.5 * step(0.5, frac(q.y * 0.5));
float2 f = frac(q);
float grout = 1.0 - step(0.06, f.x) * step(0.06, f.y);
float n = """ + h2("floor(q)") + """;
float3 c = lerp(float3(0.30, 0.19, 0.13), float3(0.40, 0.34, 0.27), n);
return lerp(c, float3(0.15, 0.14, 0.13), grout);""", 0.75),
    "Park": ("""
float n1 = """ + h2("floor(UV * 3.0)") + """;
float n2 = """ + h2("floor(UV * 0.4) + 3.0") + """;
return lerp(float3(0.05, 0.11, 0.025), float3(0.09, 0.16, 0.04), n2) * (0.85 + 0.3 * n1);""", 0.95),
    "Rail": ("""
float n = """ + h2("floor(UV * 14.0)") + """;
float sleeper = step(0.75, frac(UV.x / 0.6)) * step(0.75, frac(UV.y / 0.6));
float3 c = float3(0.16, 0.14, 0.12) * (0.7 + 0.6 * n);
return lerp(c, float3(0.10, 0.08, 0.07), sleeper * 0.5);""", 0.9),
    "Marking": ("""
float n = """ + h2("floor(UV * 10.0)") + """;
return float3(0.78, 0.78, 0.76) * (0.92 + 0.08 * n);""", 0.6),
    "Bridge": ("""
float2 g = frac(UV / float2(1.8, 0.9));
float seam = 1.0 - step(0.015, g.x) * step(0.03, g.y);
float n = """ + h2("floor(UV / float2(1.8, 0.9))") + """;
float3 c = float3(0.36, 0.36, 0.35) * (0.9 + 0.2 * n);
return lerp(c, c * 0.7, seam);""", 0.8),
}


def make_surface(name, mpc):
    code, rough = SURFACES[name]
    b = MatBuilder("M_Tokyo" + name, mpc)
    ins = [("UV", b.uv(0)), ("VC", b.vertex_color())]
    b.out(b.custom(name + "Color", code, ins), unreal.MaterialProperty.MP_BASE_COLOR)
    b.out(b.scalar("Roughness", rough)[0], unreal.MaterialProperty.MP_ROUGHNESS)
    return b.finish(("used_with_nanite",))


def make_materials(mpc):
    mats = {"Paint": make_paint(mpc), "Facade": make_facade(mpc)}
    for name in SURFACES:
        mats[name] = make_surface(name, mpc)
    return mats


# ------------------------------------------------------------------------------------------
# 3. Nhap o ban do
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


def setup_mesh(mesh, mats):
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
    # Nanite, giu 100% tam giac cho mesh du phong (va cham phuc tap duoc tao tu mesh nay)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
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
    # Va cham: dung chinh luoi tam giac (di bo len via he, cau thang doc, cau can)
    body = mesh.get_editor_property("body_setup")
    if body is not None:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    else:
        warn(f"{mesh.get_name()}: chua co BodySetup, kiem tra va cham trong Static Mesh Editor")
    # Vat lieu theo ten slot
    missing = []
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name"))
        key = next((k for k in SLOTS if k.lower() == slot.lower()), None) or \
            next((k for k in SLOTS if k.lower() in slot.lower()), None)
        if key is None:
            imported = sm.get_editor_property("material_interface")
            iname = imported.get_name() if imported else ""
            key = next((k for k in SLOTS if k.lower() in iname.lower()), None)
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
                for m in meshes:
                    setup_mesh(m, mats)
                cleanup_imported_materials(folder)
            tiles.append((t, meshes))
    return tiles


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
# 4. Level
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


def build_level(world, tiles, xf):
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

    # Mat troi (ATokyoDayNight quay theo gio Tokyo), bau troi, anh sang troi, suong mu, may
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 5000), unreal.Rotator(0, -40, 0))
    tag_actor(sun, "Sun", "Tokyo/Sky")
    sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    try_set(sun_c, "atmosphere_sun_light", True)
    try_set(sun_c, "intensity", 10.0)
    try_set(sun_c, "use_temperature", True)
    try_set(sun_c, "temperature", 5800.0)
    tag_actor(eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)), "SkyAtmosphere", "Tokyo/Sky")
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 3000))
    tag_actor(sky, "SkyLight", "Tokyo/Sky")
    sky_c = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    try_set(sky_c, "real_time_capture", True)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    tag_actor(fog, "HeightFog", "Tokyo/Sky")
    fog_c = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    try_set(fog_c, "fog_density", 0.012)
    try_set(fog_c, "fog_height_falloff", 0.08)
    tag_actor(eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0)), "Clouds", "Tokyo/Sky")
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    tag_actor(ppv, "PostProcess", "Tokyo/Sky")
    try_set(ppv, "unbound", True)
    try:
        st = ppv.get_editor_property("settings")
        for prop, value in (("override_auto_exposure_min_brightness", True), ("auto_exposure_min_brightness", -3.0),
                            ("override_auto_exposure_max_brightness", True), ("auto_exposure_max_brightness", 15.0),
                            ("override_auto_exposure_bias", True), ("auto_exposure_bias", 0.5)):
            st.set_editor_property(prop, value)
        ppv.set_editor_property("settings", st)
    except Exception as ex:  # noqa: BLE001
        warn(f"khong dat duoc phoi sang: {ex}")

    # Actor cua game
    city_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoCity")
    dn_cls = unreal.load_class(None, "/Script/TokyoTrip.TokyoDayNight")
    if city_cls is None or dn_cls is None:
        raise RuntimeError("Chua build module C++ TokyoTrip (khong tim thay TokyoCity/TokyoDayNight)")
    tag_actor(eas.spawn_actor_from_class(dn_cls, unreal.Vector(0, 0, 0)), "TokyoDayNight", "Tokyo")
    city = tag_actor(eas.spawn_actor_from_class(city_cls, unreal.Vector(0, 0, 0)), "TokyoCity", "Tokyo")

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
    world_path = os.path.join(content_dir, "MapData", "shibuya_world.json")
    with open(world_path, encoding="utf-8") as f:
        world = json.load(f)
    log(f"Ban do: {len(world['tiles'])} o, {len(world['doors'])} cua, {len(world['lamps'])} den duong")
    mpc = make_mpc()
    mats = make_materials(mpc)
    if "--materials-only" in argv:
        return
    tiles = import_tiles(world, project_dir, mats, reimport)
    xf = choose_transform(tiles)
    if "--no-level" not in argv:
        build_level(world, tiles, xf)
    eal.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
    log("Xong. Bam Play de bat dau o tuong Hachiko. " + world.get("attribution", ""))


main(sys.argv[1:])
