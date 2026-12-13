"""Ajan C — iç mekan ana betiği.
    "/Applications/Blender.app/Contents/MacOS/Blender" --background --python blender/interior_build.py [-- norender]
Üretir: app/public/models/interior.glb, data/manifest/interior.json, data/parts/interior.json, data/controls.json,
        work/renders/agentC_*.png
"""
import sys, os, json, subprocess, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from common import reset_scene, new_collection, export_glb, write_manifest, ROOT, MODELS, RENDERS
import interior_lib as L
from interior_lib import *

NORENDER = "norender" in sys.argv

# 1) dokular (sistem python3 + PIL)
try:
    subprocess.run(["python3", os.path.join(ROOT, "blender", "interior_textures.py")], check=True)
except Exception as ex:
    print("UYARI: doku üretimi başarısız, mevcut dokular kullanılacak:", ex)
L.ATLAS.update(json.load(open(os.path.join(L.TEX, "atlas.json"))))

reset_scene()

# 2) gövdeden tavan yüzeyi (yalnız okuma; içe aktarılan nesneler sonra silinir)
roof_cache = {}
try:
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS, "astra.glb"))
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(bpy.data.objects[n], dg) for n in ("body", "glass") if n in bpy.data.objects]
    def _ray(x, y):
        best = None
        for t in trees:
            loc, nor, idx, dist = t.ray_cast(Vector((x, y, 2.2)), Vector((0, 0, -1)), 1.2)
            if loc is not None and (best is None or loc.z > best):
                best = loc.z
        return best
    for i in range(-70, 71, 2):
        for j in range(-205, 31, 2):
            x, y = i / 100, j / 100
            roof_cache[(i, j)] = _ray(x, y)
except Exception as ex:
    print("UYARI: astra.glb okunamadı:", ex)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
    for d in list(coll):
        if d.users == 0:
            coll.remove(d)


def roof_z(x, y):
    """İç tavan (döşeme) yüksekliği: dış tavan - 0.045 m; bulunamazsa analitik yaklaşık."""
    def an(x, y):
        z = 1.415 - 0.30 * x * x
        if y > -0.2:
            z -= max(0.0, y + 0.2) ** 2 * 0.25
        if y < -1.85:
            z -= (-1.85 - y) * 0.4
        return z
    i, j = int(round(x * 50)) * 2, int(round(y * 50)) * 2
    v = roof_cache.get((i, j))
    if v is None or v < 1.25 or v > 1.47:
        return an(x, y)
    return min(v - 0.045, an(x, y) + 0.03)


# 3) inşa
col = new_collection("interior")
L.set_col(col)
root = empty("interior", Matrix.Identity(4), None, 0.1)
import interior_dash as D
import interior_cabin as C

dash = D.build_dash(root)
cluster, gauges = D.build_cluster(root)
D.build_steering(root)
D.build_left_pod(root, dash)
D.build_stack(root)
D.build_glovebox(root)
D.build_pedals(root)
C.build_floor(root)
C.build_console(root)
C.build_front_seat(root, "l")
C.build_front_seat(root, "r")
C.build_rear_bench(root)
for t in ("fl", "fr", "rl", "rr"):
    C.build_doorcard(root, t)
C.build_door_contacts(root)
C.build_roof(root, roof_z)
C.build_boot(root, roof_z)

# 4) controls.json — Ajan E devre kimlikleriyle eşleştir
elec_p = os.path.join(ROOT, "data", "systems", "electrical.json")
e_by_ctl = {}
if os.path.exists(elec_p):
    E = json.load(open(elec_p))
    for c in E.get("circuits", []):
        tr = c.get("trigger") or {}
        if tr.get("control"):
            e_by_ctl.setdefault(tr["control"], []).append((c["id"], tr.get("states", [])))
controls = []
for rec in L.CONTROLS:
    prop = rec.pop("circuits")
    emap = e_by_ctl.get(rec["id"], [])
    rec["circuits"] = sorted({cid for cid, _ in emap}) if emap else prop
    if emap:
        rec["circuits_by_state"] = {}
        for cid, sts in emap:
            for s_ in sts:
                rec["circuits_by_state"].setdefault(s_, []).append(cid)
        rec["circuits_proposed_C"] = prop
    rec.pop("circuit_map", None) if emap else None
    controls.append(rec)
for g in gauges:
    g.setdefault("circuits", ["instrument_cluster"])
    controls.append(g)
controls.append({"id": "tid", "mesh": "display_tid", "type": "display", "name_tr": "Triple-Info-Display (saat, dış sıcaklık, radyo)",
                 "size_m": [0.075, 0.025], "uv": "0..1", "circuits": ["tid_display"],
                 "note_tr": "Web canvas doku basar. CAR 300 radyo istasyon/frekans bilgisini burada gösterir."})
controls.append({"id": "odometer", "mesh": "display_odometer", "type": "display", "name_tr": "Km sayacı / günlük km / saat LCD",
                 "size_m": [0.028, 0.011], "uv": "0..1", "circuits": ["cluster"], "note_tr": "2024-02 muayenesinde 133 773 km (docs/02)."})
cp = os.path.join(ROOT, "data", "controls.json")
json.dump(controls, open(cp, "w"), indent=1, ensure_ascii=False)
print("CONTROLS", len(controls))

# 5) parts/interior.json
lamps = D.LAMPS + L.LAMPS_EXTRA
def P(id_, mesh, name, system, loc, func, desc="", specs=None, symptoms=None, related=None, sources=None, history=None, pn=None):
    return {"id": id_, "mesh": mesh, "name_tr": name, "system": system, "location_tr": loc, "function_tr": func,
            "description_tr": desc, "specs": specs or [], "part_numbers": pn or [], "symptoms_tr": symptoms or [],
            "history_tr": history or [], "related": related or [], "sources": sources or []}
fuse_specs = [{"label": f"F{n}", "value": (f"{a} A — {d}" if a else f"Boş — {d}"), "verified": False,
               "source": "opelbook predohraniteli-i-zaschischaemye-cepi (astra_0645/0646), genel Astra G tablosu"} for n, (a, d) in D.FUSES.items()]
parts = [
    P("instrument_cluster", "part_instrument_cluster", "Gösterge paneli", "instruments", "Direksiyonun arkası, torpido siperinin altında",
      "Devir, hız, hararet, yakıt göstergeleri; ikaz lambaları; km/saat LCD.",
      "Analog VDO tipi panel: solda hararet, ortada devir (0-7000) ve hız (0-220 km/s), sağda yakıt. Gövde, yüz, cam (lens), çerçeve, ibreler ve PCB ayrı nesnelerdir; panel sürücüye doğru (yerel +Z) çekilerek çıkar.",
      specs=[{"label": "Devir ölçeği", "value": "0-7000 d/d, ibre 270°", "verified": False, "source": "foto 4598/4600, el kitabı 13161 T"},
             {"label": "Hız ölçeği", "value": "0-220 km/s, ibre 270°", "verified": False, "source": "foto 4598"}],
      symptoms=["Soğuk lehim (kullanıcı): ibreler takılır/sıfıra düşer, ikaz lambaları titrer, LCD kaybolur — darbe/sıcaklıkla değişir.",
                "Kilometre LCD'sinde segment kaybı"],
      history=["Soğuk lehim sorunu bildirildi (kullanıcı); PCB faz 7'de modellenecek."],
      related=["cluster_pcb", "fuse_box_cabin", "tid"], sources=["foto 4598, 4600", "El kitabı 4560-4563", "opelbook kontrolnye-pribory-na-paneli"]),
    P("cluster_pcb", "part_cluster_pcb", "Gösterge paneli devre kartı (yer tutucu)", "instruments", "Gösterge gövdesinin içinde, yüzün arkası",
      "İbre motorları, lambalar ve LCD'yi taşıyan baskı devre.", "Yer tutucu; soğuk lehim noktaları faz 7'de eklenecek.",
      symptoms=["Konnektör pinlerinde ve ibre motoru lehimlerinde halka çatlak (soğuk lehim)"], related=["instrument_cluster"],
      sources=["kullanıcı bildirimi"]),
    P("tid", "part_tid", "Triple-Info-Display (TID)", "instruments", "Orta konsolun en üstü, siper altında",
      "Saat, tarih, dış sıcaklık ve radyo (CAR 300) bilgisini gösterir.", "Sağında iki ayar düğmesi (foto 4598).",
      symptoms=["Piksel/segment kaybı (yaygın Astra G arızası: LCD flex kablosu)"], related=["radio", "fuse_box_cabin"],
      sources=["foto 4598, 4599", "opelbook kontrolnye-pribory-na-paneli", "El kitabı 4551 no.10"]),
    P("radio", "part_radio", "Radyo Opel CAR 300 (Blaupunkt, kasetli)", "electrical", "Orta konsol, havalandırmaların altı (1 DIN)",
      "FM/MW/LW RDS radyo + kaset; istasyon bilgisi TID'de görünür.",
      "Tuşlar foto 4599'dan: sol üstte balans ve ton (çekip çevirmeli), OI ses/güç düğmesi, UML, AS, ◄ ►, TP, RDS, 1-6 hafıza, kaset kapağı, << >> sarma, CODE LED.",
      specs=[{"label": "Radyo kodu", "value": "Radyo pasaportunda (foto 4509) — burada yazılmadı", "verified": True, "source": "foto 4509"}],
      symptoms=["Akü ayrılınca 'CODE' ister", "Kaset mekanizması kayışı"], related=["tid", "fuse_box_cabin"],
      sources=["foto 4599, 4509, 4510"], pn=[{"number": "90533422 (CAR 300 bir varyantı)", "brand": "Opel/GM", "verified": False, "source": "ebay ilanı (web arama)"}]),
    P("hvac_panel", "part_hvac_panel", "Kalorifer / klima kumanda paneli", "hvac", "Orta konsol, radyonun altı",
      "Sıcaklık, fan (0-4) ve hava dağıtım düğmeleri; MAX devirdaim, A/C ve arka cam ısıtma tuşları.",
      "Manuel klima (RPO C60). Düğme simgeleri ve açılar foto 4599'dan.", related=["blower_motor", "blower_resistor"],
      sources=["foto 4599, 4605 (C60)", "El kitabı 4555"]),
    P("blower_motor", "part_blower_motor", "Kalorifer fanı motoru", "hvac", "Yolcu tarafı torpido altı (yaklaşık)", "İç hava fanı.",
      symptoms=["Sadece 4. kademe çalışıyorsa: fan rezistansı arızalı"], related=["blower_resistor", "hvac_panel"], sources=["genel bilgi, konum doğrulanmadı"]),
    P("blower_resistor", "part_blower_resistor", "Fan rezistansı", "hvac", "Fan motorunun yanında (yaklaşık)", "Fan kademeleri 1-3 için ön direnç.",
      symptoms=["1-3 kademe çalışmaz, 4 çalışır"], related=["blower_motor"], sources=["genel bilgi, konum doğrulanmadı"]),
    P("light_switch", "part_light_switch", "Far anahtarı modülü", "lighting", "Torpido sol, havalandırmanın altı",
      "Döner far anahtarı (0/park/kısa far), çekince iç lamba sürekli; far yükseklik tekeri, ön/arka sis tuşları, gösterge aydınlatma tekeri.",
      "Sol tuş sembolsüz (ön sis farı muhtemelen yok), sağ tuş arka sis (foto 4600).",
      history=["2024 muayene: sağ far yükseklik ayarı çalışmıyordu (docs/02)"], related=["fuse_box_cabin"],
      sources=["foto 4600", "El kitabı 4584-4585"]),
    P("ignition_switch", "part_ignition_switch", "Kontak kilidi ve direksiyon kilidi", "ignition", "Direksiyon kolonunun sağı",
      "0 / I / II / III konumları.", related=["steering_column", "fuse_box_cabin"], sources=["opelbook zamok-zazhiganiya"]),
    P("steering_column", "part_steering_column", "Direksiyon kolonu ve kaplaması", "steering", "Torpido altı, sürücü önü",
      "Simidi taşır; sinyal/far ve silecek kolları ile kontak kilidi üzerindedir.", related=["ignition_switch", "airbag_driver"], sources=["foto 4598"]),
    P("airbag_driver", "part_airbag_driver", "Sürücü hava yastığı (direksiyon göbeği)", "body", "Direksiyon simidi ortası",
      "Önden çarpmada açılır; kornalar göbeğin iki üst köşesinde.", "Üzerinde Opel logosu ve AIRBAG yazısı (foto 4598).",
      related=["steering_column"], sources=["foto 4598", "El kitabı 4554"]),
    P("fuse_box_cabin", "part_fuse_box_cabin", "Kabin sigorta kutusu", "electrical", "Torpido sol altında, saklama gözünün arkasında (direksiyonun solu)",
      "41 sigorta yuvası (1-5 büyük, 6-41 mini) ve röleler.",
      "Erişim: sol saklama gözünü (ctl_storage_left) aç, yan dilleri bastırıp geri katla. Sigorta numaraları kapağın arkasında.",
      specs=fuse_specs, related=["instrument_cluster", "radio", "light_switch"], sources=["opelbook predohraniteli-i-zaschischaemye-cepi", "El kitabı 4551 no.27"]),
    P("center_stack", "part_center_stack", "Orta konsol ön paneli", "interior", "Torpido ortası", "TID, orta menfezler, dörtlü, radyo, klima, tepsi, küllük, çakmak.",
      sources=["foto 4599"]),
    P("center_console", "part_center_console", "Orta konsol (tünel üstü)", "interior", "Ön koltuklar arası", "Vites seçici ve el freni.", sources=["foto 4598, 4599"]),
    P("selector_cable_cabin", "part_selector_cable_cabin", "Vites seçici kablosu (kabin tarafı)", "transmission",
      "Vites kolu tabanından torpido duvarı geçişine", "Seçici kolu hareketini şanzımana iletir.",
      "Motor bölmesi tarafı Ajan B2'de; buluşma noktası anchor__selector_cable__cabin_end.",
      history=["Vites seçici kablo burcu değiştirildi (kullanıcı, belgede yok)"], related=["gear_selector"], sources=["docs/02 §B"]),
    P("pedal_box", "part_pedal_box", "Pedal grubu (fren + gaz)", "brakes", "Sürücü ayak boşluğu", "Otomatik: debriyaj yok, geniş fren pedalı.",
      related=["brake_light_switch"], sources=["foto 4600, el kitabı 4551"]),
    P("floor_carpet", "part_floor_carpet", "Taban halısı", "interior", "Kabin tabanı", "", sources=["foto 4598"]),
    P("headliner", "part_headliner", "Tavan döşemesi", "interior", "Tavan", "Gövdeden ışın izleme ile çıkarılmış tavan yüzeyi.", sources=["astra.glb"]),
    P("rear_view_mirror", "part_rear_view_mirror", "İç dikiz aynası", "interior", "Ön cam üst ortası", "Gece/gündüz tırnaklı.", sources=["opelbook zerkalo-zadnego-vida"]),
    P("rear_seat", "part_rear_seat", "Arka koltuk (2/3-1/3 katlanır)", "interior", "Arka", "Minder öne kalkar, sırtlıklar katlanır.",
      sources=["opelbook zadnie-sidenya"]),
    P("load_area", "part_load_area", "Yük alanı (Caravan bagajı)", "interior", "Arka koltuğun arkası", "Taban kapağı (stepne yuvası), yan döşemeler, sarmal örtü, bagaj lambası.",
      sources=["foto 4606, 4609"]),
    P("seatbelt_fl", "part_seatbelt_fl", "Sürücü emniyet kemeri", "body", "Sol B direği", "", related=["seatbelt_fr"], sources=["opelbook remni-bezopasnosti"]),
    P("seatbelt_fr", "part_seatbelt_fr", "Yolcu emniyet kemeri", "body", "Sağ B direği", "", sources=["opelbook remni-bezopasnosti"]),
    P("dashboard", "part_dashboard", "Torpido (ön konsol gövdesi)", "interior", "Ön", "", sources=["foto 4598"]),
]
for v in ("left", "right", "center_left", "center_right"):
    parts.append(P(f"vent_{v}", f"part_vent_{v}", f"Havalandırma menfezi ({v})", "hvac", "Torpido", "Tekerlek: aç/kapa, ızgara: yön.", sources=["foto 4598-4600"]))
pp = os.path.join(ROOT, "data", "parts", "interior.json")
os.makedirs(os.path.dirname(pp), exist_ok=True)
json.dump({"parts": parts, "lamps": lamps} if False else parts + [{"id": "lamp_" + l["id"], "mesh": l["mesh"], "name_tr": "İkaz/lamba: " + l["meaning_tr"],
           "system": "instruments" if l["location_tr"] == "Gösterge paneli" else "lighting", "location_tr": l["location_tr"],
           "function_tr": l["meaning_tr"], "description_tr": f"Simge: {l['symbol']}, renk: {l['color']}", "specs": [], "part_numbers": [],
           "symptoms_tr": [], "history_tr": [], "related": ["instrument_cluster"] if l["location_tr"] == "Gösterge paneli" else [],
           "sources": [l["source"]]} for l in lamps], open(pp, "w"), indent=1, ensure_ascii=False)
print("PARTS", len(parts), "LAMPS", len(lamps))

# 6) dışa aktar
write_manifest(col, "interior.json")
export_glb(col, "interior.glb")
print("GLB size MB", os.path.getsize(os.path.join(MODELS, "interior.glb")) / 1e6)

# 7) kontrol renderları
if not NORENDER:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.75, 0.78, 0.82, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.0
    sun.rotation_euler = (0.9, 0.1, 0.6); sc.collection.objects.link(sun)
    for i, (pos, en) in enumerate((((-0.37, -0.3, 1.3), 60), ((0.3, -0.2, 1.3), 40), ((0, 0.2, 1.3), 30), ((0, -1.6, 1.3), 40))):
        l = bpy.data.objects.new(f'pt{i}', bpy.data.lights.new(f'pt{i}', 'POINT')); l.data.energy = en; l.location = pos
        sc.collection.objects.link(l)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    hide_top = [o for o in col.all_objects if o.name.startswith(("part_headliner", "grab_", "sunvisor", "interior_light", "pillar_", "lamp_interior",
                                                                   "mirror_", "part_rear_view", "ctl_sunvisor", "ctl_interior_light", "ctl_mirror_dip"))]
    views = {
        "driver_eye": ((-0.37, -0.07, 1.17), (-0.20, 0.62, 0.90), 20, (1200, 800), False),
        "stack": ((0.05, 0.05, 1.02), (0.0, 0.55, 0.82), 32, (900, 1100), False),
        "cluster": ((-0.37, 0.25, 1.06), (-0.37, 0.66, 0.99), 40, (1000, 600), False),
        "left_pod": ((-0.45, 0.30, 0.92), (-0.60, 0.57, 0.84), 32, (800, 800), False),
        "top": ((0.0, -0.75, 4.2), (0.0, -0.75, 0.0), 30, (700, 1300), True),
        "side": ((2.6, -0.5, 1.0), (0.0, -0.5, 0.8), 30, (1300, 700), True),
        "rear_view": ((0.0, -2.4, 1.15), (0.0, 0.2, 0.85), 30, (1000, 800), True),
    }
    only = [a for a in sys.argv if a.startswith("view=")]
    for n, (pos, tgt, lens, res, hide) in views.items():
        if only and ("view=" + n) not in only:
            continue
        for o in hide_top:
            o.hide_render = hide
        sc.render.resolution_x, sc.render.resolution_y = res
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens; cam.data.clip_start = 0.01
        sc.render.filepath = os.path.join(RENDERS, f"agentC_{n}.png")
        bpy.ops.render.render(write_still=True)
    print("RENDERS OK")
