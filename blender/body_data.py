"""Ajan A — data/parts/body.json (sözleşme §4)."""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SRC_STL = "Ajan A v2 gövde: the-blueprints.com Astra G Caravan çizimi (dingil mesafesi 2611 mm, genişlik 1709 mm ile ölçeklendi) ve kullanıcı fotoğrafları 4602-4612 üzerinden sıfırdan tasarlandı (blender/body_shape.py)"
NV = "doğrulanmadı"
INSPECT = "TÜV muayene raporu 22.01.2024, 133 462 km (foto 4511)"
REINSPECT = "Tekrar muayene 15.02.2024: kusur yok (foto 4512)"

SIDE_TR = {"left": "sol", "right": "sağ"}
POS_TR = {"fl": "sol ön", "fr": "sağ ön", "rl": "sol arka", "rr": "sağ arka"}


def spec(label, value, verified=False, source=NV):
    return {"label": label, "value": value, "verified": verified, "source": source}


def entry(id, mesh, name, system, loc, func, desc, specs=(), symptoms=(), history=(), related=(), sources=()):
    return {"id": id, "mesh": mesh, "name_tr": name, "system": system, "location_tr": loc, "function_tr": func,
            "description_tr": desc, "specs": list(specs), "part_numbers": [], "symptoms_tr": list(symptoms),
            "history_tr": list(history), "related": list(related), "sources": list(sources) or [SRC_STL]}


def build(pivots):
    P = []
    def piv(name):
        p = pivots.get(name)
        if not p:
            return []
        loc, ax, deg = p
        return [spec("Menteşe ekseni (Blender)", f"nokta {list(loc)}, eksen {ax}", False, "model ölçümü"),
                spec("Açılma açısı", f"{deg}°", False, NV)]

    for d, nm in (("door_fl", "Sol ön kapı (sürücü)"), ("door_fr", "Sağ ön kapı (yolcu)"),
                  ("door_rl", "Sol arka kapı"), ("door_rr", "Sağ arka kapı")):
        hist = []
        if d == "door_fl":
            hist.append("Alt kenarında hafif çizik ve ezik var (foto 4607)")
        P.append(entry(d, d, nm, "body", POS_TR[d[-2:]] + " yan",
                       "Yolcu girişini sağlar; cam, kilit ve elektrikli cam mekanizmasını taşır.",
                       "Çerçeveli çelik kapı, gövde renginde dış kol, siyah sürtünme bandı"
                       + (" ve NJOY amblemi" if d in ("door_fl", "door_fr") else "") + ". Ön kenarındaki iki menteşeyle açılır.",
                       piv(d) + [spec("Cam", "Elektrikli" if d in ("door_fl", "door_fr") else "Manuel (kollu)", True,
                                      "foto 4598-4601, kullanıcı")],
                       ["Kapı düşmüşse kapanırken alt kenar eşiğe sürtünür", "Menteşe pimi aşınınca kapı sarkar",
                        "Fitil yıpranırsa rüzgâr sesi ve su sızıntısı"],
                       hist, ["window_motor_" + d[-2:], "mirror_left" if d == "door_fl" else "mirror_right"]
                       if d in ("door_fl", "door_fr") else [],
                       ["foto 4606", "foto 4607", SRC_STL]))
    P.append(entry("tailgate", "tailgate", "Bagaj kapağı", "body", "Arka",
                   "Bagaj bölümüne erişim; arka cam, arka silecek, plaka ve plaka lambalarını taşır.",
                   "Caravan bagaj kapağı tavanın arka kenarındaki menteşelerden yukarı açılır, gazlı amortisörlerle tutulur. "
                   "Plakanın üstünde gövde renginde tutamak şeridi ve ortasında kilit göbeği; solda ASTRA yazısı ve altında bayi etiketi, sağda 1.6 (foto 4609-4611).",
                   piv("tailgate") + [spec("Arka cam", "Isıtmalı, silecekli (foto 4609)", True, "foto 4609")],
                   ["Gazlı amortisörler zayıflayınca kapı açık durmaz", "Kilit/mikro şalter arızasında bagaj lambası yanık kalır"],
                   ["ASTRA yazısının sağında boya kabarması ve pas var (foto 4610)",
                    "Üzerinde ilk satıcı bayinin (Gieraths, Bensberg) amblemi var (foto 4609)"],
                   ["lamp_plate_left", "lamp_plate_right", "lamp_brake_high", "wiper_rear"], ["foto 4609", "foto 4610"]))
    P.append(entry("hood", "hood", "Motor kaputu", "body", "Ön, motor bölmesinin üstü",
                   "Motor bölmesini örter; ızgara kaputa bağlıdır.",
                   "Arka kenarındaki menteşelerle açılır, sağ taraftaki çubukla açık tutulur (foto 4602, 4603).",
                   piv("hood"), ["Kaput kilidi paslanırsa açma kolu çekilse de açılmaz"], [],
                   ["grille", "bumper_front"], ["foto 4602", "foto 4603", "docs/04"]))
    P.append(entry("fuel_flap", "fuel_flap", "Yakıt depo kapağı", "fuel", "Sağ arka çamurluk",
                   "Yakıt dolum ağzını örter.", "Yuvarlak, gövde renginde; ön kenarındaki menteşeyle dışa açılır; tutma girintisi arka kenarda (foto 4612).",
                   piv("fuel_flap"), [], [], ["fuel_tank"], ["foto 4612"]))
    for sd in ("left", "right"):
        P.append(entry("mirror_" + sd, "part_mirror_" + sd, f"Dış dikiz aynası ({SIDE_TR[sd]})", "body",
                       f"{SIDE_TR[sd].capitalize()} ön kapı, ayna üçgeni",
                       "Arka ve yan görüş.", "Ayna kapağı gövde renginde (4AU); alt gövde, kol ve kapı üçgenindeki taban siyah, dokulu plastik. Baş yatık damla biçimli, ~20×12 cm (foto 4606, 4607). Ön kapıyla birlikte hareket eder.",
                       [spec("Ayar", "elektrikli/manuel bilinmiyor")], ["Ayna camı titrer ya da ayar motoru çalışmaz"], [],
                       ["door_fl" if sd == "left" else "door_fr"], ["foto 4606", "foto 4607", SRC_STL]))
    P.append(entry("bumper_front", "part_bumper_front", "Ön tampon", "body", "Ön",
                   "Hafif çarpmaları karşılar; plaka ve hava girişlerini taşır.", "Gövde renginde boyalı plastik tampon.",
                   [], ["Tampon bağlantı klipsleri kırılırsa kenarda boşluk oluşur"], [], ["hood", "headlamp_left", "headlamp_right"]))
    P.append(entry("bumper_rear", "part_bumper_rear", "Arka tampon", "body", "Arka",
                   "Hafif çarpmaları karşılar.", "Gövde renginde boyalı plastik tampon (foto 4609).",
                   [], [], ["Sol arka tamponun üstünde koyu leke ve kabarma var (foto 4609)"], ["tailgate"], ["foto 4609"]))
    for sd in ("left", "right"):
        hist = []
        if sd == "right":
            hist = [f"{INSPECT}: sağ kısa far camı matlaşmış (ciddi kusur)",
                    f"{INSPECT}: sağ far yükseklik ayarı (manuel) düzgün çalışmıyor (ciddi kusur)",
                    f"{REINSPECT}: far camı ya da far grubu o arada onarılmış/değişmiş olmalı (docs/02 §G.5)"]
        P.append(entry("headlamp_lens_" + sd, "lens_headlamp_" + sd, f"Far camı ({SIDE_TR[sd]})", "lighting",
                       f"Ön, {SIDE_TR[sd]} köşe",
                       "Far grubunun dış camı; içte kısa/uzun far, park ve sinyal ampulleri (Ajan B2) bulunur.",
                       "Şeffaf plastik dış cam. İç gövde ve ampuller bay.glb içinde.",
                       [spec("Ampuller", "H7 kısa, H1 uzun (docs/05 §5)", False, "docs/05")],
                       ["Cam matlaşınca ışık dağılır, karşıdan gelenler kamaşır", "Nem girerse içte buğu"],
                       hist, ["bulb_low_" + sd, "bulb_high_" + sd], ["foto 4604", "foto 4511"]))
        rear_hist = []
        P.append(entry("tail_lamp_" + sd, "part_tail_lamp_" + sd, f"Stop lambası grubu ({SIDE_TR[sd]})", "lighting",
                       f"Arka {SIDE_TR[sd]} köşe (gövdede sabit)",
                       "Park, fren, sinyal, geri vites" + (" ve arka sis" if sd == "left" else "") + " ışıkları.",
                       "Dikey lamba: üstten alta kırmızı fren, turuncu sinyal, beyaz geri vites, kırmızı park"
                       + (" + arka sis" if sd == "left" else "") + " (foto 4609).",
                       [spec("Bölümler", "lamp_brake_*, lamp_indicator_rear_*, lamp_reverse_*, lamp_tail_*"
                             + (", lamp_fog_rear_left" if sd == "left" else ""), False, "foto 4609 + model")],
                       ["Ampul yanarsa gösterge uyarmaz; fren lambası kontrolü gerekir", "Duy oksitlenmesi"],
                       rear_hist, ["lamp_brake_" + sd, "lamp_tail_" + sd], ["foto 4609"]))
        P.append(entry("indicator_side_" + sd, "lamp_indicator_side_" + sd, f"Yan sinyal tekrarlayıcı ({SIDE_TR[sd]})",
                       "lighting", f"{SIDE_TR[sd].capitalize()} ön çamurluk", "Sinyal yanıp sönmesini yandan gösterir.",
                       "Şeffaf/beyaz oval cam; içindeki ampul turuncu yanar (foto 4606).", [], [], [], ["indicator_front_" + sd],
                       ["foto 4606", "foto 4607 (kısmen)"]))
        P.append(entry("plate_lamp_" + sd, "lamp_plate_" + sd, f"Plaka lambası ({SIDE_TR[sd]})", "lighting",
                       "Bagaj kapağı kolu altında", "Arka plakayı aydınlatır.", "Bagaj kapağı tutamak şeridinin altında.",
                       [], [], [], ["tailgate"], ["foto 4609"]))
    P.append(entry("brake_lamp_high", "lamp_brake_high", "Üçüncü stop lambası", "lighting", "Arka camın üst kenarı, içte",
                   "Yüksekte fren ışığı.", "Arka camın üstünde iç tarafta yatay şerit (foto 4609).", [], [], [],
                   ["tailgate"], ["foto 4609"]))
    for tag, nm, sw in (("front_left", "Ön silecek (sürücü)", 85), ("front_right", "Ön silecek (yolcu)", 95),
                        ("rear", "Arka silecek", 150)):
        P.append(entry("wiper_" + tag, "part_wiper_" + tag, nm, "body",
                       "Ön cam alt kenarı" if tag != "rear" else "Arka cam alt ortası",
                       "Camı temizler.", "Siyah kol ve lastik süpürgelik. Pivot = mil ekseni (empty 'axis', 'sweep_deg').",
                       [spec("Süpürme açısı", f"~{sw}°")], ["Süpürgelik sertleşince iz bırakır ve öter"], [],
                       ["wiper_motor_front" if tag != "rear" else "wiper_motor_rear"], ["foto 4602", "foto 4609"]))
    for t in ("fl", "fr", "rl", "rr"):
        hist = []
        if t == "rr":
            hist = [f"{INSPECT}: arka sağ amortisör kaçırıyor (ciddi kusur); {REINSPECT} — değiştirilmiş olmalı",
                    f"{INSPECT}: arka aks fren dengesizliği sol 192 / sağ 145 daN"]
        if t == "rl":
            hist = [f"{INSPECT}: arka sol fren borusu korozyonla zayıflamış (ciddi kusur)"]
        if t == "fl":
            hist = ["23.01.2020: sol ön fren borusu yeniden döşendi (foto 4546)"]
        P.append(entry("wheel_" + t, "part_wheel_" + t, f"Tekerlek ({POS_TR[t]})", "suspension", POS_TR[t],
                       "Aracı taşır; jant + lastik + fren " + ("diski" if t[0] == "f" else "kampanası") + ".",
                       "15\" 7 kollu alüminyum jant: geniş, düz yüzlü kollar, kol uçlarında V çentik, sığ çanak; göbekte Opel kapağı ve 4 bijon (foto 4606, 4612). 195/60R15 lastik. "
                       "Pivot X ekseninde döner (empty 'spin_axis').",
                       [spec("Lastik", "195/60R15", True, "docs/03"),
                        spec("Bijon düzeni", "4x100", False, NV),
                        spec("Fren", "ön havalandırmalı disk" if t[0] == "f" else "arka kampana", False, NV)],
                       ["Balans bozuksa 90-110 km/s'de direksiyon titrer"], hist,
                       ["brake_" + t], ["foto 4606", "foto 4612", "foto 4511"]))
    P.append(entry("roof_rails", "part_roof_rail_left", "Tavan rayları", "body", "Tavan, iki yan",
                   "Yük taşıma barları için bağlantı.", "Koyu antrasit, mat ray ve ayaklar (foto 4606, 4609). Sağ ray: part_roof_rail_right.",
                   [], [], [], [], ["foto 4606", "foto 4609"]))
    P.append(entry("exhaust_tail_pipe", "part_exhaust_tail_pipe", "Egzoz çıkış borusu (uç)", "exhaust", "Arka sol, tampon altı",
                   "Egzoz gazını aracın arkasından dışarı verir.",
                   "Düz kesimli çelik boru ucu, arka tamponun sol altından görünür (foto 4609). Arka susturucu ve ara boru modelde yok; "
                   "engine.glb egzozu katalizörde bitiyor.",
                   [spec("Konum", "x≈-0,40, z≈0,27 (foto 4609, çözülmüş kamera)", False, "foto 4609")],
                   ["Uçta yoğun is: zengin karışım ya da yağ yakma", "Boru delinirse egzoz sesi artar"], [],
                   ["catalytic_converter"], ["foto 4609"]))
    P.append(entry("windscreen", "part_windscreen", "Ön cam", "body", "Ön", "Görüş ve gövde rijitliği.",
                   "Lamine cam, Saint-Gobain Sekurit (foto 4608).",
                   [spec("Cam markası", "Saint-Gobain Sekurit, DOT 32 M13 AS2, E6 43R-00021", True, "foto 4608")],
                   ["Taş çatlağı büyürse muayeneden kalır"], [], ["wiper_front_left", "wiper_front_right"], ["foto 4608"]))
    P.append(entry("body_shell", "body", "Gövde (kaporta)", "body", "Tüm araç",
                   "Taşıyıcı gövde; renk 4AU gümüş-mavi metalik.",
                   "Astra G Caravan (T98 Kombi) çelik gövde. Kapı/kaput/bagaj açıklıkları gövde renginde, kauçuk fitilli.",
                   [spec("Renk kodu", "4AU (gümüş-mavi metalik)", True, "foto 4514, VIN plakası"),
                    spec("Ölçüler", "4288 x 1709 x 1465 mm, dingil 2611 mm", True, "docs/03")],
                   ["Alt takım ve fren borusu korozyonu (2020 ve 2024 kayıtları)"],
                   [f"{INSPECT}: orta fren borusu korozyonla zayıflamış (ciddi kusur)",
                    f"{INSPECT}: şanzıman ve karter yağ terlemesi (hafif kusur)",
                    "Arka kapıda pas başlangıcı (foto 4610), sol arka tamponda kabarma (foto 4609)"],
                   ["tailgate", "hood"], ["docs/02", SRC_STL]))
    return P


def write(objs):
    piv = objs.get('_pivots', {}) or {}
    data = build(piv)
    p = os.path.join(ROOT, "data", "parts", "body.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, ensure_ascii=False)
    print("PARTS", p, len(data))
