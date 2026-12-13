"""Ajan B3: data/parts/chassis.json ve data/systems/drivetrain.json üreticisi (chassis_build.py çağırır)."""
import os, json, math

OB = "opelbook"
SRC_SEMI = "opelbook transmission/semiaxis (tehnicheskie-dannye, obschie-svedeniya)"
SRC_SUSP = "opelbook chassis/suspension tehnicheskie-dannye (img astra_0859-0861)"
SRC_STEER = "opelbook chassis/suspension obschie-svedeniya; chassis/steering"
SRC_AT = "opelbook transmission/automatic (obschie-svedeniya, tehnicheskie-dannye img astra_1350)"
D09 = "docs/09-aktarma-organlari.md"
NV = "doğrulanmadı"


def S(label, value, verified=False, source=NV):
    return {"label": label, "value": value, "verified": verified, "source": source}


def P(id_, name, system, loc, func, desc="", specs=None, related=None, sources=None, symptoms=None):
    return {"id": id_, "mesh": f"part_{id_}", "name_tr": name, "system": system, "location_tr": loc,
            "function_tr": func, "description_tr": desc, "specs": specs or [], "part_numbers": [],
            "symptoms_tr": symptoms or [], "history_tr": [], "related": related or [], "sources": sources or [NV]}


def r(v, n=4):
    return [round(float(x), n) for x in v]


def parts(g):
    cal = g["cal"]
    L = []
    SIDE = {"left": "sol", "right": "sağ", "fl": "sol ön", "fr": "sağ ön", "rl": "sol arka", "rr": "sağ arka"}
    L += [
        P("flexplate", "Flexplate (marş dişli çemberli tahrik sacı)", "transmission", "Motor bloğu ile şanzıman çan muhafazası arası",
          "Krank milini tork konvertörüne bağlar; dış çemberine marş motoru pinyonu geçer.",
          "Diş sayısı görseldir, kaynaktan alınmadı.", [S("Görsel diş sayısı", "118 (görsel)")], ["torque_converter", "starter"], [D09]),
        P("torque_converter", "Tork konvertörü (pompa gövdesi)", "transmission", "Çan muhafazasının içinde, krank ekseninde",
          "Pompa çarkı motorla döner, yağ ile türbini çevirir; duruşta torku yaklaşık 2 kat artırır, kaymaya izin verir.",
          "Ölçüler yaklaşık (Ø 236 mm varsayıldı).",
          [S("Yapı", "Tork konvertörü + planet dişli + hidrolik kavramalar", True, SRC_AT), S("Çap", "~236 mm")], ["tc_turbine", "flexplate"], [SRC_AT, D09]),
        P("tc_turbine", "Tork konvertörü türbini", "transmission", "Konvertör gövdesinin içinde",
          "Pompanın yağ akışıyla döner ve giriş milini çevirir. Röntgen modunda görünür.", "Kanat sayısı görsel.", [], ["torque_converter", "trans_input_shaft"], [SRC_AT]),
        P("trans_input_shaft", "Şanzıman giriş mili", "transmission", "Konvertör türbininden planet dişli setine",
          "Türbin torkunu planet dişli setine taşır.", "", [], ["tc_turbine", "planetary_set"], [SRC_AT]),
        P("planetary_set", "Planet dişli seti (şematik)", "transmission", "Şanzıman ana gövdesinin içinde",
          "4 ileri ve 1 geri oranı, hidrolik kavrama ve frenlerle üretir.",
          "İç yapısı için kaynak yok; bilerek tek şematik silindir olarak gösterildi, diş sayısı verilmedi.",
          [S("Vites sayısı", "4 ileri + 1 geri", True, "opelbook img astra_1350"),
           S("Sürüş modları", "Ekonomi, Sport, Kış (3. vitesten kalkış)", True, SRC_AT)], ["trans_input_shaft", "trans_output_gear"], [SRC_AT]),
        P("trans_output_gear", "Şanzıman çıkış dişlisi", "transmission", "Ana eksen, planet setinin yanında",
          "Seçili vitesin çıkışı; ara mil üzerinden diferansiyel çanak dişlisini sürer (ara mil modellenmedi).",
          "Diş sayısı görsel.", [], ["planetary_set", "diff_ring_gear"], [D09]),
        P("diff_ring_gear", "Diferansiyel çanak dişlisi", "transmission", "Diferansiyel kutusuna bağlı, aks ekseninde",
          "Son dişli oranını uygular, diferansiyel kutusunu döndürür.", "Diş sayısı görsel; son oran uygulamada kalibre edilir.",
          [S("Son dişli oranı", "uygulamada kalibre edilir (D2: 4,40)")], ["diff_case", "trans_output_gear"], [D09]),
        P("diff_case", "Diferansiyel kutusu", "transmission", "Şanzımanın alt arka kısmı, aks ekseninde",
          "Çanak dişliyle döner; uydu milini taşır. Virajda iki tekerin farklı hızda dönmesine izin verir.", "", [],
          ["diff_ring_gear", "diff_spider_gear_1", "diff_spider_gear_2"], [D09]),
    ]
    for k in (1, 2):
        L.append(P(f"diff_spider_gear_{k}", f"Diferansiyel uydu dişlisi {k}", "transmission", "Diferansiyel kutusunun içinde, uydu milinde",
                   "Düz giderken kutuyla birlikte döner ama kendi ekseninde durur; virajda sol ve sağ yan dişli farkıyla döner.",
                   "Konik dişli basitleştirildi, diş sayısı görsel.", [S("Görsel yan/uydu oranı", str(g["gearbox"]["side_spider"]))],
                   ["diff_case", "diff_side_gear_left", "diff_side_gear_right"], [D09]))
    for sn in ("left", "right"):
        L.append(P(f"diff_side_gear_{sn}", f"Diferansiyel yan dişlisi ({SIDE[sn]})", "transmission", "Diferansiyel kutusunun içinde",
                   "Aks milinin iç mafsalına bağlıdır, tekerle aynı hızda döner.", "", [], [f"driveshaft_{sn}", "diff_case"], [D09]))
    for sn in ("left", "right"):
        sh = g["SHAFT"][sn]
        specs = [S("Tip", "Çelik mil, iç ve dış homokinetik mafsallı", True, "opelbook img astra_1366"),
                 S("Mafsallar arası (model)", f"{sh['L']*1000:.0f} mm")]
        desc = "İç mafsal tripod tipindedir (opelbook: 2000 sonrası 1.8'de kesin; 1.6 AF13 için doğrulanmadı)."
        if sn == "right":
            specs.append(S("Titreşim sönümleyici konumu", "dış mafsaldan 332,0 mm (1.4 ve 1.6)", True, "opelbook img astra_1366"))
            desc += " Sağ milde titreşim sönümleyici vardır."
        else:
            desc += " Sol mil, şanzımanın sol çıkışı (B2 modeli x=-0,48) ile göbek arasında çok kısa kaldı."
        L.append(P(f"driveshaft_{sn}", f"Aks mili ({SIDE[sn]})", "transmission", "Diferansiyelden ön göbeğe",
                   "Diferansiyel yan dişlisinin torkunu tekere taşır; iki ucundaki mafsallar süspansiyon ve direksiyon hareketine izin verir.",
                   desc, specs, [f"tripod_joint_{sn}", f"cv_joint_outer_{sn}", f"diff_side_gear_{sn}"], [SRC_SEMI],
                   ["Dönüşte tıkırtı (dış mafsal)", "Körükten gres sızıntısı"]))
        L.append(P(f"tripod_joint_{sn}", f"İç homokinetik mafsal, tripod ({SIDE[sn]})", "transmission", "Aks milinin şanzıman ucu",
                   "Mil boyunun kısalıp uzamasına ve açılanmasına izin verir; diferansiyel yan dişlisine kilit halkasıyla takılır.",
                   "", [S("Bağlantı", "Diferansiyele kilit halkasıyla", True, SRC_SEMI)], [f"driveshaft_{sn}"], [SRC_SEMI]))
        L.append(P(f"cv_joint_outer_{sn}", f"Dış homokinetik mafsal ({SIDE[sn]})", "transmission", "Aks milinin teker ucu, göbeğin içinde",
                   "Teker dönerken ve direksiyon kırılırken sabit hızla tork iletir; kanallı ucu göbeğe geçer.", "",
                   [S("Gres", "Opel P/N 90094176", True, "opelbook img astra_1366")], [f"driveshaft_{sn}"], [SRC_SEMI],
                   ["Tam kırıkken dönüşte tıkırtı"]))
    stg = [S("Tip", "Kremayer-pinyon, hidrolik (elektrik pompalı) yardımlı", True, SRC_STEER),
           S("Direksiyon oranı", "17:1", True, "opelbook img astra_0861"),
           S("Kremayer stroku (model)", f"±{cal['umax']*1000:.1f} mm (10,1 m dönüş çapına kalibre)"),
           S("Pinyon etkin yarıçapı (model)", f"{cal['rp']*1000:.2f} mm (17:1'den)"),
           S("Simit kilitten kilide (model)", f"±{cal['sw_lock_deg']:.0f}° (Ajan C: ±520°)")]
    L += [
        P("steering_rack", "Kremayer (dişli çubuk)", "steering", "Motorun arkasında, ön aksın gerisinde",
          "Pinyonun dönüşünü sağa-sola kaymaya çevirir; uçlarındaki rotları iter-çeker.", "Yerleşim yaklaşık; pinyon sol tarafta (LHD).",
          stg, ["steering_pinion", "tierod_left", "tierod_right"], [SRC_STEER]),
        P("steering_rack_housing", "Direksiyon kutusu gövdesi ve körükleri", "steering", "Ön aks gerisinde, motorun arkasında",
          "Kremayeri taşır ve korur; körükler rot iç mafsallarını kirden korur.",
          "Opelbook'a göre direksiyon kutusu ön traverse bağlıdır; elektrikli hidrolik pompa kutuyla tek ünitedir (bay.glb'deki pompa konumu bununla çelişebilir).",
          [S("Yerleşim", "Ön traverse (podramnik) bağlı", True, SRC_STEER)], ["steering_rack", "steering_pinion_housing"], [SRC_STEER],
          ["Körük yırtığı", "Hidrolik sızıntı"]),
        P("steering_pinion_housing", "Pinyon ve valf gövdesi", "steering", "Kremayer gövdesinin sol ucu, sürücü tarafı",
          "Pinyonu yataklar; hidrolik valfi taşır.", "", [], ["steering_pinion", "steering_rack_housing"], [SRC_STEER]),
        P("steering_pinion", "Direksiyon pinyonu", "steering", "Pinyon gövdesinin içinde",
          "Ara milden gelen dönüşü kremayere iletir.", "7 diş görsel; hatve yarıçapı kinematik değerle aynı.",
          [S("Etkin yarıçap (model)", f"{cal['rp']*1000:.2f} mm")], ["steering_rack", "steering_intermediate_shaft"], [SRC_STEER]),
        P("steering_intermediate_shaft", "Direksiyon ara mili (iki kardanlı)", "steering", "Sürücü ayak boşluğundan torpido duvarından geçerek pinyona",
          "Kolonu pinyona bağlar; iki kardan mafsalı açı farkını karşılar. Sökülemez, arızada komple değişir.",
          "", [S("Mafsal", "2 kardan mafsal", True, "opelbook chassis/steering promezhutochnyy-val")], ["steering_column_lower_shaft", "steering_pinion"],
          ["opelbook chassis/steering promezhutochnyy-val-rulevoy-kolonki"]),
        P("steering_column_lower_shaft", "Direksiyon kolonu alt mili", "steering", "Kolon borusunun ucu, ilk kardan mafsalı",
          "Simidin dönüşünü ara mile aktarır.", "Kolon gövdesi interior.glb'dedir.", [], ["steering_intermediate_shaft"], [SRC_STEER]),
    ]
    for sn in ("left", "right"):
        t = g["TIEROD"][sn]
        L.append(P(f"tierod_{sn}", f"Rot kolu ve rot başı ({SIDE[sn]})", "steering", "Kremayer ucundan aks taşıyıcısının koluna",
                   "Kremayerin kaymasını aks taşıyıcısına iletir; boyu çevrilerek ön düzlük (toe) ayarlanır.",
                   "Rot kremayere vidalıdır, rot başı rota vidalıdır.",
                   [S("Boy, mafsal merkezleri (model)", f"{t['L']*1000:.1f} mm"),
                    S("Ön düzlük (toe)", "+0°00' ±20' (2000+)", True, SRC_SUSP)], ["steering_rack", f"front_knuckle_{'fl' if sn=='left' else 'fr'}"],
                   ["opelbook chassis/steering rulevye-tyagi, nakonechniki"], ["Direksiyonda boşluk", "Lastik iç kenarı aşınması"]))
    for fx, sn in (("fl", "left"), ("fr", "right")):
        F = g["FRONT"][fx]
        L.append(P(f"front_knuckle_{fx}", f"Aks taşıyıcısı / porya ({SIDE[fx]})", "suspension", "Ön tekerin içinde",
                   "Göbek rulmanını, fren kaliperini ve rot kolunu taşır; amortisöre iki cıvatayla, salıncağa rotille bağlanır, pivot ekseni etrafında döner.",
                   "Amortisör bağlantı cıvataları kamber ayarını da belirler (opelbook).",
                   [S("Kaster", "3°30' ±30' (2000+, standart)", True, SRC_SUSP),
                    S("Kamber", "-1°00' ±30' (2000+, standart)", True, SRC_SUSP),
                    S("Viraj ön açıklığı", "iç teker 20°'de 1°20' ±45'", True, SRC_SUSP),
                    S("Pivot eğimi KPI (model)", f"{math.degrees(math.atan2(abs(F['a'][0]), F['a'][2])):.1f}°"),
                    S("Rot kolu boyu (model)", f"{g['P']['LARM']*1000:.0f} mm, içe açı {math.degrees(cal['phi']):.2f}° (Ackermann kalibrasyonu)")],
                   [f"front_strut_{fx}", f"lower_control_arm_{fx}", f"wheel_hub_{fx}", f"tierod_{sn}"],
                   ["opelbook chassis/suspension kronshteyn-stupicy", SRC_SUSP]))
        L.append(P(f"front_strut_{fx}", f"McPherson amortisör ve helezon yay ({SIDE[fx]})", "suspension", "Dodik kulesinden aks taşıyıcısına",
                   "Aracı taşır ve salınımı söndürür; üst yatağı sayesinde direksiyonla birlikte döner.",
                   "Üst yatak modelde y≈1,26'da (kaster 3,5° gereği); bay.glb'deki dodik kulesi y=1,05'te, aradaki fark raporda.",
                   [S("Amortisör", "Gazlı (pnömatik)", True, SRC_SUSP), S("Değişim", "Çift olarak değiştirilir", True, "opelbook stoyka-peredney-podveski")],
                   [f"front_knuckle_{fx}", "strut_mount_left" if fx == "fl" else "strut_mount_right"], ["opelbook chassis/suspension stoyka-peredney-podveski", SRC_SUSP],
                   ["Tümseklerde vuruntu", "Yağ sızıntısı"]))
        L.append(P(f"lower_control_arm_{fx}", f"Alt salıncak ve rotil ({SIDE[fx]})", "suspension", "Ön traversten aks taşıyıcısına",
                   "Tekerin alt ucunu konumlar; rotil taşıyıcının pivot ekseninin alt noktasıdır.",
                   "Rotil salıncağa cıvatalı, taşıyıcıya kelepçeli (opelbook). Ön traverse ve viraj demiri modellenmedi.",
                   [S("Rotil bağlantısı", "Salıncağa cıvatalı, taşıyıcıya sıkma cıvatalı kelepçe", True, "opelbook chassis/suspension sharovaya-opora")],
                   [f"front_knuckle_{fx}"], ["opelbook chassis/suspension rychag-podveski, sharovaya-opora"], ["Rotil boşluğu: tıkırtı"]))
        L.append(P(f"wheel_hub_{fx}", f"Ön teker göbeği ({SIDE[fx]})", "suspension", "Aks taşıyıcısında, fren diskinin arkasında",
                   "Disk ve jant buna bağlanır; dış homokinetik mafsalın kanallı ucu göbeğe geçer.", "Rulman boşluğu ayarlanmaz (opelbook).",
                   [S("Bijon düzeni", "4 delik (model)")], [f"front_knuckle_{fx}", f"cv_joint_outer_{sn}"], ["opelbook chassis/suspension podshipniki-perednego-kolesa"],
                   ["Uğultu (rulman)"]))
    L.append(P("rear_twist_beam", "Arka burulma kirişi ve arka kollar", "suspension", "Arka aks, yakıt deposunun arkası",
               "İki arka kolu birbirine bağlayan burulma kirişi; yarı bağımsız arka süspansiyon.",
               "Kiriş kesiti ve kol yerleşimi yaklaşık.",
               [S("Tip", "Yarı bağımsız, burulma kirişli, arka kollu", True, SRC_SUSP),
                S("Arka kamber", "-1°45' ±30' (Caravan, 2000+)", True, SRC_SUSP),
                S("Arka toe", "0°12' +30'/-20' (Caravan, standart)", True, SRC_SUSP)],
               ["rear_spring_rl", "rear_spring_rr", "rear_shock_rl", "rear_shock_rr"], ["opelbook chassis/suspension torsionnaya-balka", SRC_SUSP]))
    for rx in ("rl", "rr"):
        L.append(P(f"rear_spring_{rx}", f"Arka helezon yay ({SIDE[rx]})", "suspension", "Arka kol ile gövde altı arası",
                   "Arka aksı taşır.", "Konik/fıçı biçimli yay.",
                   [S("Yay tablası - gövde arası (montaj)", "168 ±1 mm (sedan/hatchback); Caravan için verilmedi", False, "opelbook torsionnaya-balka adım B")],
                   ["rear_twist_beam"], ["opelbook chassis/suspension pruzhiny-zadney-podveski", "opelbook torsionnaya-balka"]))
        hist = ["2024 muayenesi: arka sağ amortisör kaçırıyordu; sonra onarılmış olmalı (docs/02)"] if rx == "rr" else []
        p = P(f"rear_shock_{rx}", f"Arka amortisör ({SIDE[rx]})", "suspension", "Arka kolun ucundan gövdeye",
              "Arka aksın salınımını söndürür.", "", [S("Tip", "Teleskopik", True, SRC_SUSP)], ["rear_twist_beam"],
              ["opelbook chassis/suspension zadnie-amortizatory", "docs/02-foto-analiz-raporu.md"], ["Yağ sızıntısı", "Arka sallanma"])
        p["history_tr"] = hist
        L.append(p)
        L.append(P(f"wheel_hub_{rx}", f"Arka teker göbeği ({SIDE[rx]})", "suspension", "Arka kolun ucundaki taşıyıcıda",
                   "Arka kampana ve jant buna bağlanır; rulmanla tek parça, sökülmez.", "",
                   [S("Rulman eksenel/radyal salgı", "≤ 0,05 mm", True, "opelbook img astra_0861")], ["rear_twist_beam"],
                   ["opelbook chassis/suspension podshipniki-zadnih-koles"]))
    return L


def write(root, g, piv):
    data = parts(g)
    p = os.path.join(root, "data", "parts", "chassis.json")
    json.dump(data, open(p, "w"), indent=1, ensure_ascii=False)
    print("PARTS", p, len(data))
    cal = g["cal"]
    nv = lambda v, note=NV: {"value": v, "verified": False, "note": note}
    sysd = {
        "_note": "Ajan B3 (chassis_build.py) üretir. Koordinatlar Blender metre (docs/05). verified:false değerler uygulamanın "
                 "kalibrasyonunu ezmez (D2). Geometri her zaman GLB anchor/extras'tan okunmalı; buradaki sayılar aynı modelin kopyasıdır.",
        "engine": {"power_kw": {"value": 74, "rpm": 6000, "verified": True, "source": "ADAC"},
                   "torque_nm": {"value": 150, "rpm": 3600, "verified": True, "source": "ADAC"}},
        "transmission": {
            "type": {"value": "AF13 (Aisin AW 50-40LE), 4 ileri + 1 geri, tork konvertörlü", "verified": True, "source": "opelbook img astra_1350; docs/09"},
            "gear_ratios": {k: nv(v, "docs/09 §1 başlangıç değeri, doğrulanmadı") for k, v in
                            (("1", 2.875), ("2", 1.568), ("3", 1.000), ("4", 0.697), ("R", 2.300))},
            "final_drive": nv(None, "uygulamada kalibre edilir (D2: 4,40); kaynak yok"),
            "diff_side_to_spider_ratio": nv(g["gearbox"]["side_spider"], "görsel diş oranı 15/10"),
        },
        "steering": {
            "ratio": {"value": 17.0, "verified": True, "source": "opelbook img astra_0861"},
            "turning_circle_m": {"value": 10.1, "verified": True, "source": "ADAC"},
            "steering_wheel_lock_deg": nv(round(cal["sw_lock_deg"], 1), "geometriden: stroke / pinyon yarıçapı; Ajan C ±520°"),
            "rack_travel_m": nv(round(cal["umax"], 5), "10,1 m dönüş çapı için (dış teker = asin(L/R))"),
            "pinion_radius_m_per_rad": nv(round(cal["rp"], 6), "merkezde 17:1 oranından"),
            "lock_inner_deg": nv(round(cal["d_in"], 2)), "lock_outer_deg": nv(round(cal["d_out"], 2)),
            "toe_out_on_turn_deg_at_inner_20": {"value": round(cal["toe20"], 4), "target": 1.3333, "verified": True,
                                                "source": "opelbook img astra_0860 (1°20' ±45')"},
            "sign": "simit + = sola (sürücüden bakınca saat yönü tersi); kremayer + = +X; taşıyıcı + = sola",
        },
        "geometry": {
            "wheelbase_m": {"value": g["P"]["WB"], "verified": False, "note": "common.py (ADAC 2,606)"},
            "caster_deg": {"value": g["CASTER"], "verified": True, "source": SRC_SUSP},
            "rack_center": nv(r(g["rack"]["center"])),
            "rack_inner_joint_x_m": nv(g["P"]["XI"]),
            "pinion_center": nv(r(g["rack"]["pinion"])), "pinion_axis": nv(r(g["rack"]["pinion_axis"])),
            "ujoint_upper": nv(r(g["rack"]["u1"])), "ujoint_lower": nv(r(g["rack"]["u2"])),
            "knuckle_arm_length_m": nv(g["P"]["LARM"]),
            "knuckle_arm_inward_deg": nv(round(math.degrees(cal["phi"]), 4), "Ackermann: iç 20° -> dış 18°40' kalibrasyonu"),
            "corners": {}, "driveshafts": {}, "rear": {},
        },
        "pivots": piv,
    }
    for fx in ("fl", "fr"):
        F = g["FRONT"][fx]; sn = "left" if fx == "fl" else "right"; t = g["TIEROD"][sn]
        sysd["geometry"]["corners"][fx] = {
            "ball_joint": r(F["BJ"]), "strut_top": r(F["TOP"]), "steer_axis": r(F["a"], 5), "tierod_outer": r(F["O"]),
            "tierod_inner_rest": r(t["I0"]), "tierod_length_m": round(t["L"], 5), "cv_outer_center": r(F["J_out"]), "verified": False}
    for sn in ("left", "right"):
        s = g["SHAFT"][sn]
        sysd["geometry"]["driveshafts"][sn] = {"inner": r(s["J_in"]), "outer": r(s["J_out"]), "length_m": round(s["L"], 4),
                                               "spin_axis": r(s["axis"], 5), "verified": False}
    for rx in ("rl", "rr"):
        R = g["REAR"][rx]
        sysd["geometry"]["rear"][rx] = {"arm_pivot": r(R["Pf"]), "spring_seat": r(R["spring"]), "shock_lower": r(R["shock"][0]),
                                        "shock_upper": r(R["shock"][1]), "verified": False}
    q = os.path.join(root, "data", "systems", "drivetrain.json")
    json.dump(sysd, open(q, "w"), indent=1, ensure_ascii=False)
    print("SYSTEMS", q)
    return data
