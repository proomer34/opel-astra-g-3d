"""Ajan B1: data/parts/engine.json üretir (saf Python; engine_build.py sonunda da çağrılır).
Kural (docs/05): kaynağı olmayan değer verified:false + 'doğrulanmadı' notu.
"""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# ---------------------------------------------------------------- kaynaklar
OB_ENG2 = "opelbook: power/engine-2/tehnicheskie-dannye (DOHC 1.4/1.6/1.8, img astra_0990, 0991)"
OB_TQ = "opelbook: power/engine-2/tehnicheskie-dannye, tork tablosu (img astra_0994, 0995, 0997)"
OB_IGN = "opelbook: power/ignition/tehnicheskie-dannye (img astra_1318)"
OB_IGN_REM = "opelbook: power/ignition/blok-zazhiganiya-snyatie-i-ustanovka"
OB_IGN_GEN = "opelbook: power/ignition/sistema-zazhiganiya-obschie-svedeniya"
OB_CAP = "opelbook: main/service/tehnicheskie-dannye-avtomobilya"
OB_LAYOUT = "opelbook: main/service/raspolozhenie-uzlov-i-agregatov-v-motornom-otseke (img astra_0739, 0740)"
OB_GEN = "opelbook: power/engine-2/opisanie-dvigateley"
OB_TB = "opelbook: power/engine-2/zubchatyy-remen-privoda-raspredvala-snyatie-i-ustanovka"
OB_THERM = "opelbook: power/cooling/termostat-snyatie-i-ustanovka"
OB_ALT = "opelbook: power/starter/generator-snyatie-i-ustanovka"
OB_ATEN = "opelbook: power/starter/natyazhitel-remnya-privoda-generatora-snyatie-i-ustanovka"
OB_START = "opelbook: power/starter/starter-snyatie-i-ustanovka"
OB_INJ = "opelbook: power/fuel/sistemy-vpryska-obschie-svedeniya (Multec S şeması, img astra_1212)"
OB_PUMP = "opelbook: power/fuel/toplivnyy-nasos-snyatie-i-ustanovka"
OB_TANK = "opelbook: power/fuel/toplivnyy-bak-snyatie-i-ustanovka (foto 9.11: yakıt filtresi depo bağlama kayışında)"
OB_FF = "opelbook: main/service/obsluzhivanie-cherez-kazhdye-60000-km-ili-4-goda (yakıt filtresi değişimi)"
DOC02 = "docs/02-foto-analiz-raporu.md"
DOC03 = "docs/03-kaynaklar.md"
INV2015 = "fatura 4542 (Dresen, 25.06.2015, 72 224 km)"
INV2020 = "muayene + fatura 4546 (23.01.2020, 103 050 km)"
INV_OIL = "fatura 4547 (11.03.2020)"
AU2016 = "egzoz muayenesi 4545 (11.01.2016, 81 869 km)"
SERVPLAN = "servis kitapçığı 4515–4517 (docs/02 §F)"
FORUM = "forum (astra-g.de / motor-talk), docs/03"
VB_TIS_IGN = "Vectra-B TIS (koordinatör notu; aynı kaset tipi)"
VB_COOL = "TIS Vectra-B: Coolant Flange, Remove and Install (X16XEL w/o secondary air, Y16XE, Z16XE)"
TIS_KNOCK = "TIS Astra-G: Knock Sensor, Remove and Install"
TIS_FP = "TIS Astra-G: Check fuel pressure (X14XE, Z14XE, X16XEL, Z16XE, Z16YNG)"
TIS_VB_FPR = "TIS Vectra-B (başlık): Fuel pressure regulator remove and install (Y16XE, X18XE1, Z16XE, Z18XE, Z18XEL, Z22SE) — 'electric fuel pump' bölümü altında"
TIS_ECU = "TIS Astra-G: Engine Control Unit, Remove and Install"
TIS_INJ = "TIS Astra-G: Injection valves remove and install (X14XE, Z14XE, X16XEL, Z16XE, Z16YNG) — başlık"
MULTEC = "perfectpower.com kablo şeması 'Astra-G 1.6 (Z16XE) 2000-2006 – GM MULTEC-S (F)'; mhhauto.com 'Astra G 1.6 Z16XE … EGR Opel multec ECU'"
SCRIBD = "scribd.com 'z16xe' bileşen listesi (arama özeti: MAP sensörü, gaz kelebeği kontrol ünitesi + motoru, EGR valf aktüatörü Y151 ve konum sensörü B149)"
PHOTO = "foto 4602 / 4603 / 4604"
NOTE_UNVER = "doğrulanmadı"


def S(label, value, verified, source):
    return {"label": label, "value": value, "verified": verified, "source": source}


def PN(number, brand, verified, source):
    return {"number": number, "brand": brand, "verified": verified, "source": source}


def P(id, name, system, loc, func, desc, specs=(), pns=(), symptoms=(), history=(), related=(), sources=(), anchors=(), mesh=None):
    return {"id": id, "mesh": mesh or f"part_{id}", "name_tr": name, "system": system,
            "location_tr": loc, "function_tr": func, "description_tr": desc,
            "specs": list(specs), "part_numbers": list(pns), "symptoms_tr": list(symptoms),
            "history_tr": list(history), "related": list(related), "sources": list(sources),
            "anchors": list(anchors)}


HG = "Silindir kapak contası tamir edildi (kullanıcı bildirimi; tarih belgede yok, büyük olasılıkla 2024 sonrası)"
TB_HIST = ["25.06.2015, 72 224 km: triger seti, gergi, avara ve devirdaim pompası değişti (Dresen, orijinal parça, fatura 4542)",
           "Kullanıcıya göre silindir kapak contası tamirinde triger seti ve devirdaim tekrar değişti (tarih ve km belgesiz)"]

PARTS = []
add = PARTS.append

# ================================================================ MOTOR MEKANİĞİ
add(P("engine_block", "Silindir bloğu (Z16XE)", "engine_mech",
      "Motor bölmesi ortası; motor enine, 1. silindir sağda (triger tarafı), şanzıman solda",
      "Silindirleri, krank milini ve yağ/soğutma kanallarını taşıyan ana gövde.",
      "Opel/GM Family 1 serisi 1.6 litre 16 supaplı (DOHC) Ecotec motor. 4 silindir sıralı, 5 ana yataklı krank. "
      "Motor kodu Z16XE, motor no 20AY9229 (araç belgesi). Blok malzemesi: opelbook alüminyum alaşım diyor; Family 1 bloğu genelde dökme demir bilinir, çelişki var, doğrulanmadı.",
      [S("Motor kodu", "Z16XE (motor no 20AY9229)", True, "teslim damgası 4514, faturalar 4542/4544 (docs/02 §A)"),
       S("Silindir hacmi", "1598 cm³", True, "opelbook DOHC tablosu (1.6 l) + resmi veri"),
       S("Çap × strok", "79,0 × 81,5 mm", True, OB_ENG2 + " (1.6 l satırı X16XEL; Z16XE aynı blok ölçüsü — hacimle tutarlı)"),
       S("Güç", "74 kW (101 PS)", True, OB_ENG2 + "; Z16XE 74 kW (web: proxyparts/autodoc listeleri)"),
       S("Maks. tork", "150 Nm (devri kaynakta 3200 d/dk, X16XEL satırı)", False, OB_ENG2 + " — Z16XE için ayrıca doğrulanmadı"),
       S("Sıkıştırma oranı", "10,5:1", False, OB_ENG2 + " (X16XEL satırı; Z16XE için doğrulanmadı)"),
       S("Kompresyon basıncı", "12–15 kgf/cm², silindirler arası fark en çok 1,0 kgf/cm²", True, OB_ENG2),
       S("Ateşleme sırası", "1-3-4-2 (1. silindir triger kayışı tarafında)", True, OB_IGN),
       S("Krank dönüş yönü", "Triger tarafından bakınca saat yönünde", False, "opelbook engine-1 (SOHC X16SZR) tablosu; DOHC için aynı kabul edildi, doğrulanmadı"),
       S("Silindir aralığı", "86 mm (model: x = +0,200 / +0,114 / +0,028 / −0,058)", False, "docs/05 §5 yerleşim haritası"),
       S("Ana yatak kapağı cıvataları", "50 Nm + 45° + 15° (cıvata değişir)", True, OB_TQ),
       S("Şanzıman–motor cıvataları (M12)", "60 Nm", True, OB_TQ)],
      [], ["Karter ve blok birleşiminden yağ terlemesi (2024 muayenesinde karterde terleme, hafif kusur)",
           "Düşük kompresyon: conta, segman veya supap sorunu"],
      ["22.01.2024 HU: motor yağ karterinde terleme (GM, hafif kusur) — 4511", HG],
      ["cylinder_head", "oil_pan", "oil_pump", "crank_pulley", "knock_sensor", "crank_sensor", "starter"],
      [OB_GEN, OB_ENG2, DOC02, PHOTO], ["anchor__engine__gnd_strap", "anchor__engine__gnd_e2", "anchor__engine_block__main_gallery", "anchor__engine_block__coolant_jacket"]))

add(P("cylinder_head", "Silindir kapağı (16 supap, çift eksantrik)", "engine_mech",
      "Bloğun üstünde; egzoz tarafı öne (radyatöre), emme tarafı arkaya (torpido duvarına)",
      "Supapları, eksantrik millerini, buji yuvalarını ve yanma odalarını taşır.",
      "Alüminyum silindir kapağı, hidrolik itecekli çift üstten eksantrik (DOHC). Bujiler ortada, iki kam kapağı arasındaki kanalda. "
      "Kafa contası kullanıcı tarafından tamir ettirildi.",
      [S("Silindir kapak cıvataları", "25 Nm + 90° + 90° + 90° + 45° (cıvatalar değişir)", True, OB_TQ + " (1.4/1.6/1.8 satırı)"),
       S("Kam yatak kapağı cıvataları", "8 Nm", True, OB_TQ),
       S("Supap kalkması (emme/egzoz)", "8,5 / 8,0 mm", True, OB_ENG2),
       S("Eksantrik eksenel boşluğu", "0,04–0,15 mm", True, OB_ENG2)],
      [], ["Kafa contası kaçağı: antifriz eksilmesi, egzozdan beyaz duman, yağda köpük, hararet",
           "Supap sesi (hidrolik itecek)"],
      [HG], ["engine_block", "cam_cover_intake", "cam_cover_exhaust", "timing_belt", "thermostat_housing", "coolant_flange"],
      [OB_GEN, OB_TQ, DOC02],
      ["anchor__cylinder_head__oil_feed", "anchor__camshaft_intake__oil", "anchor__camshaft_exhaust__oil", "anchor__cylinder_head_cover__breather"] + [f"anchor__intake_port_{i}__valve" for i in range(1, 5)]
      + [f"anchor__exhaust_port_{i}__valve" for i in range(1, 5)]))

for cid, nm, side, desc in [("cam_cover_intake", "Kam kapağı, emme tarafı (arka)", "Motorun üstü, arka (torpido) tarafı",
                             "Nervürlü düz üstlü alüminyum kapak; ortasında 'ECOTEC' yazı alanı. Fotoğraflarda arka kapak bu düz, nervürlü olan."),
                            ("cam_cover_exhaust", "Kam kapağı, egzoz tarafı (ön)", "Motorun üstü, ön (radyatör) tarafı",
                             "Yuvarlak üstlü alüminyum kapak; sağ ucunda sarı yağ doldurma kapağı var (foto 4602).")]:
    add(P(cid, nm, "engine_mech", side, "Eksantrik milini örter, yağın dışarı sızmasını önler.",
          desc + " İki kapağın arasında ateşleme kaseti oturur.",
          [S("Kapak cıvataları", "8 Nm", True, OB_TQ)],
          [], ["Kapak contasından yağ sızıntısı (buji kuyularına yağ dolarsa ateşleme kaseti arızalanabilir)"],
          [], ["cylinder_head", "ignition_module", "oil_filler_cap"], [OB_TQ, PHOTO]))

add(P("oil_filler_cap", "Yağ doldurma kapağı (sarı)", "lubrication",
      "Ön (egzoz) kam kapağının sağ ucu, triger tarafı",
      "Motor yağı ekleme ağzını kapatır.",
      "Sarı plastik, çeyrek tur kilitli kapak. Kapak altındaki contanın sağlam olması gerekir.",
      [S("Yağ kalitesi", "ACEA A3/B3 ya da GM-LL-A-025; 0W-30, 5W-30, 10W-30 veya daha kalın", True, SERVPLAN),
       S("Son kullanılan yağ", "Liqui Moly Super Tronic 5W-30 (LM1309), 3,5 L", True, INV_OIL)],
      [], ["Kapak altında beyaz-krem tortu: kısa mesafe kullanımı veya kafa contası belirtisi"],
      ["11.03.2020: yağ ve filtre değişimi (fatura 4547)"], ["dipstick", "oil_filter", "cam_cover_exhaust"], [PHOTO, DOC02]))

add(P("dipstick", "Yağ seviye çubuğu (sarı tutamak) ve borusu", "lubrication",
      "Motorun önü, şanzıman ucu, egzoz manifoldunun sol yanında",
      "Motor yağı seviyesini ölçmeye yarar.",
      "Sarı halkalı tutamak, çelik boru bloğa iner. Konum fotoğraftan çıkarıldı (4602/4604'te egzoz tarafında sarı tutamak); ±3 cm.",
      [S("Yağ miktarı (filtre dahil)", "3,25 L (1.6 DOHC, klimasız 'diğer' satırı); servis kayıtlarında 3,5 L dolduruldu", True, OB_CAP + "; " + DOC02 + " §F"),
       S("Ölçüm", "Motor sıcak, düz zeminde, kapattıktan birkaç dakika sonra; MIN–MAX arası", False, "genel uygulama, doğrulanmadı")],
      [], ["Seviye hızla düşüyor: yağ yakma veya sızıntı", "Seviye yükseliyor ve yağ sütlü: antifriz karışması (kafa contası)"],
      [], ["oil_pan", "oil_filler_cap"], [PHOTO, OB_CAP, OB_LAYOUT]))

add(P("oil_pan", "Yağ karteri (alüminyum)", "lubrication", "Motorun en altı",
      "Motor yağını toplar; yağ pompası buradan emer.",
      "Klimalı modellerde alüminyum karter, şanzımana da M10 cıvatalarla bağlanır (bu araçta klima var: RPO C60).",
      [S("Karter–blok cıvataları", "20 Nm (DOHC tablosu); opelbook diğer tabloda 10 Nm", False, OB_TQ + " — iki farklı değer, doğrulanmadı"),
       S("Karter flanşı–şanzıman cıvataları (M10)", "40 Nm", True, OB_TQ),
       S("Boşaltma tapası", "45 Nm (alüminyum karter, engine-1 tablosu)", False, "opelbook engine-1 img astra_1085 — DOHC için doğrulanmadı")],
      [], ["Karter contasından yağ terlemesi (2024 muayenesinde bulundu)", "Çarpma sonrası karter çatlağı: hızlı yağ kaybı"],
      ["22.01.2024 HU: motor yağ karterinde terleme (GM, hafif kusur) — 4511"],
      ["oil_pump", "dipstick", "engine_block"], [OB_TQ, DOC02], ["anchor__oil_sump__pickup"]))

add(P("oil_pump", "Yağ pompası (ön kapakta, krank tahrikli)", "lubrication",
      "Motorun sağ ucu, triger kayışının arkasında, krank milinin etrafında",
      "Yağı karterden emip filtreye ve yataklara basınçla gönderir.",
      "Dişli tip pompa, krank milinden doğrudan döner; gövdesi aynı zamanda ön krank keçesini ve yağ filtresi bağlantısını taşır.",
      [S("Pompa cıvataları", "8 Nm", True, OB_TQ),
       S("Basınç tahliye valfi tapası", "50 Nm", True, OB_TQ),
       S("Emme süzgeci cıvataları", "8 Nm (blok/pompa), 20 Nm (yatak çerçevesi)", True, OB_TQ)],
      [], ["Yağ basınç lambası yanıyor", "Ön krank keçesinden sızıntı (triger kayışını yağlar)"],
      [], ["oil_filter", "oil_pressure_switch", "oil_pan", "crank_pulley"], [OB_GEN, OB_TQ],
      ["anchor__oil_pump__in", "anchor__oil_pump__out"]))

add(P("oil_pressure_switch", "Yağ basınç müşiri", "lubrication", "Yağ pompası gövdesi önü, alternatör desteğinin yanında",
      "Yağ basıncı düşünce gösterge panelindeki yağ lambasını yakar.",
      "Tek uçlu basınç anahtarı. Vectra-B TIS'te alternatör desteğinin yanındaki kablo braketiyle birlikte anılıyor.",
      [S("Sıkma torku", "30 Nm", True, OB_TQ)],
      [], ["Motor çalışırken yağ lambası yanıyor: yağ az, pompa veya müşir arızası — motoru hemen durdur"],
      [], ["oil_pump"], [OB_TQ, VB_COOL], ["anchor__oil_pressure_switch__conn"]))

add(P("oil_filter", "Yağ filtresi (Mann W 712/75)", "lubrication",
      "Motorun önü, sağ altta, krank kasnağına yakın; alttan erişilir",
      "Motor yağındaki partikülleri süzer.",
      "Vidalı (spin-on) kartuş filtre. Bu araçta 2020'de Mann W 712/75 takılmış.",
      [S("Filtre", "Mann W 712/75", True, INV_OIL),
       S("Alternatif (kılavuz)", "Champion G102", True, OB_CAP),
       S("Sıkma", "Elle, conta oturduktan sonra yaklaşık 3/4 tur", False, "genel uygulama, doğrulanmadı")],
      [PN("W 712/75", "Mann-Filter", True, INV_OIL)],
      ["Filtre contasından sızıntı", "Uzun süre değişmezse yağ basıncı düşer"],
      ["11.03.2020: Mann W 712/75 + 3,5 L Liqui Moly 5W-30 (fatura 4547)"],
      ["oil_pump", "oil_pan"], [INV_OIL, OB_LAYOUT], ["anchor__oil_filter__in", "anchor__oil_filter__out"]))

add(P("crank_pulley", "Krank kasnağı (aksesuar kayışı)", "engine_mech",
      "Motorun sağ ucu, en dışta, alt", "Krank milinin dönüşünü aksesuar kayışıyla alternatöre ve klima kompresörüne aktarır.",
      "Titreşim sönümleyicili kasnak. Arkasında triger kayışını süren krank dişlisi var (aynı milde).",
      [S("Krank kasnak/dişli cıvatası", "95 Nm + 30° + 15° (cıvata değişir)", True, OB_TQ + " (1.4/1.6/1.8)"),
       S("Rölanti devri", "828 d/dk (ölçülen)", True, AU2016)],
      [], ["Sönümleyici kauçuğu ayrılırsa titreşim ve kayış atlaması"],
      [], ["aux_belt", "timing_belt", "crank_sensor"], [OB_TQ, AU2016], []))

add(P("crank_sensor", "Krank mili konum (devir) sensörü", "ignition",
      "Motorun sağ ön alt tarafı, krank kasnağının yanında (yaklaşık konum)",
      "Krank milinin konumunu ve devrini motor beynine bildirir; ateşleme ve enjeksiyon zamanlaması buna göre yapılır.",
      "Endüktif sensör. Arızalanırsa motor marşa basınca dönüyor ama çalışmıyor. Model konumu yaklaşık, doğrulanmadı.",
      [S("Sensör braketi cıvatası", "8 Nm", False, "opelbook engine-1 (SOHC) tablosu img astra_0922 — DOHC için doğrulanmadı")],
      [], ["Motor marşta dönüyor ama hiç çalışmıyor", "Sıcakken aniden stop etme", "Devir saati ibresi düşüyor"],
      [], ["ecu", "ignition_module", "crank_pulley"], [OB_INJ], ["anchor__crank_sensor__conn"]))

add(P("cam_sensor", "Eksantrik konum sensörü", "ignition",
      "Silindir kapağının triger ucu, eksantrik dişlisinin yanında (yaklaşık)",
      "Hangi silindirin sıkıştırma zamanında olduğunu belirler (sıralı enjeksiyon için).",
      "Triger kayışı sökülürken 2 cıvatası sökülen sensör (opelbook 7.6б).",
      [S("Cıvatalar", "8 Nm", True, OB_TQ)],
      [], ["Arıza lambası, zor ilk çalışma"], [], ["ecu", "cam_pulley_exhaust"], [OB_TB, OB_INJ, OB_TQ], ["anchor__cam_sensor__conn"]))

# ---------------------------------------------------------------- triger
add(P("timing_belt", "Triger kayışı", "engine_mech", "Motorun sağ ucu, plastik triger kapaklarının içinde",
      "Krank milini iki eksantrik miline 2:1 oranında bağlar; devirdaim pompasını da döndürür.",
      "Dişli kauçuk kayış. Z16XE'de kayış koparsa supaplar pistonlara çarpar (motor hasarı). Değişim aralığı 4 yıl / 60 000 km.",
      [S("Değişim aralığı", "4 yıl / 60 000 km (hangisi önce gelirse)", True, SERVPLAN),
       S("Gergi cıvatası", "20 Nm", True, OB_TQ),
       S("Avara (yönlendirme makarası) cıvatası", "25 Nm", True, OB_TQ),
       S("Eksantrik dişli cıvatası", "50 Nm + 60° + 15° (cıvata değişir)", True, OB_TQ),
       S("Ayar işaretleri", "Eksantrik dişli işaretleri kafa üst yüzeyi hizasında; krank işareti yağ pompası gövdesindeki işarette", True, OB_TB)],
      [PN("95518060", "Opel/GM (triger seti)", True, INV2015)],
      ["Kayış sesi, çatlak veya diş kaybı", "Koparsa motor anında durur ve supaplar hasar görür"],
      TB_HIST + ["Uyarı: belgeli son değişim 2015 — aralık aşılmış olabilir (docs/02 §G1)"],
      ["timing_belt_tensioner", "timing_belt_idler", "cam_pulley_intake", "cam_pulley_exhaust", "water_pump", "crank_pulley"],
      [OB_TB, OB_TQ, INV2015, SERVPLAN]))

add(P("timing_belt_tensioner", "Triger kayışı gergisi (otomatik)", "engine_mech", "Triger kapağı içinde, emme tarafı",
      "Kayışın doğru gerginlikte kalmasını sağlar.",
      "Otomatik gergi; yeni kayışta ibre plakadaki çentikle, eski kayışta çentiğin 4 mm solunda ayarlanır.",
      [S("Cıvata", "20 Nm", True, OB_TQ)], [PN("95518060", "Opel/GM (triger seti içinde)", True, INV2015)],
      ["Gergi rulmanından uğultu"], TB_HIST, ["timing_belt"], [OB_TB, OB_TQ, INV2015]))

add(P("timing_belt_idler", "Triger avara makarası", "engine_mech", "Triger kapağı içinde, egzoz tarafı",
      "Kayışı yönlendirir.", "Rulmanlı düz makara; konumu yaklaşık.",
      [S("Cıvata", "25 Nm", True, OB_TQ)], [PN("95518060", "Opel/GM (triger seti içinde)", True, INV2015)],
      ["Rulman sesi"], TB_HIST, ["timing_belt"], [OB_TQ, INV2015]))

for cid, nm in [("cam_pulley_intake", "Emme eksantrik dişlisi"), ("cam_pulley_exhaust", "Egzoz eksantrik dişlisi")]:
    add(P(cid, nm, "engine_mech", "Triger üst kapağının içinde (gizli, modellendi)",
          "Triger kayışından gelen dönüşü eksantrik miline verir (krankın yarı devri).",
          "Dişli kasnak; ayar işareti kafa üst yüzeyiyle hizalanır.",
          [S("Cıvata", "50 Nm + 60° + 15° (cıvata değişir)", True, OB_TQ), S("Devir oranı", "Krank devrinin 1/2'si", True, "4 zamanlı motor ilkesi")],
          [], ["Kayış atlamışsa işaretler kayar: güç kaybı, çalışmama"], [], ["timing_belt", "cam_sensor"], [OB_TB, OB_TQ]))

add(P("timing_cover_upper", "Triger kapağı (üst)", "engine_mech", "Motorun sağ ucu, üstte",
      "Eksantrik dişlilerini ve kayışın üst kısmını tozdan korur.", "Plastik kapak.",
      [S("Kapak cıvataları", "3 Nm (üst ve alt), arka kapak 6 Nm", False, OB_TQ + " — tablo bölümü kesin seçilemedi, doğrulanmadı")],
      [], [], [], ["timing_belt", "timing_cover_lower"], [OB_TQ, PHOTO]))
add(P("timing_cover_lower", "Triger kapağı (alt)", "engine_mech", "Motorun sağ ucu, altta, krank kasnağının arkasında",
      "Krank dişlisi, devirdaim ve kayışın alt kısmını korur.", "Plastik kapak; sökmek için krank kasnağı sökülür.",
      [S("Kapak cıvataları", "3 Nm", False, OB_TQ + " — doğrulanmadı")], [], [], [], ["timing_belt", "timing_cover_upper", "crank_pulley"], [OB_TQ]))

add(P("water_pump", "Devirdaim (su) pompası", "cooling", "Motorun sağ ucu, triger kayışıyla tahrikli, arka-alt",
      "Antifrizi motor, radyatör ve kalorifer peteği arasında dolaştırır.",
      "Triger kayışıyla döner; bu yüzden triger değişiminde birlikte değişir.",
      [S("Pompa cıvataları", "8 Nm", False, "opelbook engine-1 (SOHC) tablosu img astra_0922 — DOHC için doğrulanmadı"),
       S("Soğutma sıvısı kapasitesi", "6,3 L (1.6 DOHC)", True, OB_CAP)],
      [PN("93182038", "Opel/GM", True, INV2015), PN("93169256", "Opel/GM (conta)", True, INV2015), PN("24447224", "Opel/GM (cıvata)", True, INV2015)],
      ["Pompa keçesinden damlama", "Rulman sesi", "Hararet"], TB_HIST,
      ["timing_belt", "thermostat_housing", "upper_radiator_hose"], [OB_GEN, INV2015, OB_CAP],
      ["anchor__water_pump__in", "anchor__water_pump__out"]))

# ---------------------------------------------------------------- aksesuar kayışı
add(P("aux_belt", "Aksesuar (V-kanallı) kayış", "electrical", "Motorun sağ ucu, en dışta",
      "Krank kasnağından alternatöre ve klima kompresörüne güç aktarır.",
      "Kanallı (poly-V) kayış, otomatik gergili. Yönlendirme tam doğrulanmadı (alternatör ve kompresör konumu yaklaşık).",
      [S("Gergi–alternatör desteği cıvatası", "35 Nm", True, OB_TQ)],
      [], ["Soğuk çalışmada ötme", "Kayış çatlakları", "Akü şarj lambası (kayış koparsa)"], [],
      ["crank_pulley", "alternator", "ac_compressor", "aux_belt_tensioner"], [OB_ATEN, OB_TQ, OB_ALT]))
add(P("aux_belt_tensioner", "Aksesuar kayışı gergisi", "electrical", "Alternatör desteği üzerinde",
      "Kayışı yay kuvvetiyle gergin tutar.",
      "Sökmek için sağ ön tekerlek ve hava filtresi sökülür; pimleri destek deliklerine oturur.",
      [S("Cıvata", "35 Nm", True, OB_TQ)], [], ["Gergi yayı zayıflarsa kayış öter"], [], ["aux_belt", "alternator_bracket"], [OB_ATEN, OB_TQ]))

add(P("alternator", "Alternatör (şarj dinamosu)", "electrical",
      "Motorun sağ önü, alt kısımda, krank kasnağının önünde (konum yaklaşık, doğrulanmadı)",
      "Motor çalışırken elektrik üretir, aküyü şarj eder.",
      "Aksesuar kayışıyla döner. Arkada B+ kalın kablo ucu ve şarj lambası (D+) bağlantısı var. "
      "Konum: opelbook sökme adımları (üst cıvata + bloğa bağlı destek, klimalı modelde aşağı doğru çıkarılır) ve docs/05 haritasına göre; fotoğraflarda görünmüyor.",
      [S("Alt bağlantı cıvatası", "35 Nm", True, VB_COOL + " (Vectra-B Z16XE)"),
       S("Üst bağlantı cıvatası", "20 Nm", True, VB_COOL + " (Vectra-B Z16XE)"),
       S("Destek (support) cıvataları", "35 Nm", True, VB_COOL)],
      [], ["Şarj lambası yanıyor", "Akü sürekli boşalıyor", "Rulman uğultusu"], [],
      ["aux_belt", "alternator_bracket", "battery"], [OB_ALT, VB_COOL],
      ["anchor__alternator__b_plus", "anchor__alternator__d_plus", "anchor__alternator__gnd"]))
add(P("alternator_bracket", "Alternatör ve kompresör desteği", "electrical", "Blok önü, sağ",
      "Alternatörü, kayış gergisini ve klima kompresörünü bloğa bağlar.", "Döküm alüminyum destek; şekli yaklaşık.",
      [S("Destek cıvataları", "35 Nm", True, VB_COOL)], [], [], [], ["alternator", "ac_compressor", "aux_belt_tensioner"], [OB_ALT, VB_COOL]))
add(P("ac_compressor", "Klima kompresörü", "hvac", "Motorun önü, sağ alt (konum yaklaşık, doğrulanmadı)",
      "Klima gazını (R134a) sıkıştırıp devrede dolaştırır.",
      "Elektromanyetik kavramalı; klima açılınca kavrama çeker. Araçta RPO C60 manuel klima var, etiket: R134a 600 g.",
      [S("Soğutucu", "R134a, 600 g", True, "foto 4605 etiket (docs/02 §A)")],
      [], ["Klima soğutmuyor: gaz eksik veya kavrama arızası", "Kavrama çekince ses"], [],
      ["aux_belt", "alternator_bracket"], [DOC02, "foto 4605"],
      ["anchor__ac_compressor__clutch", "anchor__ac_compressor__suction", "anchor__ac_compressor__discharge"]))

add(P("starter", "Marş motoru", "electrical", "Motorun arkası, şanzıman tarafı, emme manifoldunun altında",
      "Kontak III konumunda motoru döndürüp çalıştırır.",
      "Solenoid (otomatik şalter) üstünde. Sökmek için emme manifoldu altındaki braket sökülür.",
      [], [], ["Tık sesi gelip dönmüyor: solenoid veya akü", "Yavaş dönüyor: akü/kablo"], [],
      ["battery", "engine_block"], [OB_START, TIS_KNOCK],
      ["anchor__starter__b_plus", "anchor__starter__solenoid", "anchor__starter__gnd"]))

add(P("knock_sensor", "Vuruntu sensörü", "ignition", "Blok arkası, emme manifoldunun altında, marş motorunun üstü",
      "Vuruntuyu (erken patlama) algılar; motor beyni ateşleme avansını geri çeker.",
      "Piezoelektrik sensör. Montajda pul kullanılmaz, temas yüzeyi temiz olmalı.",
      [S("Sıkma torku", "20 Nm", True, TIS_KNOCK)], [], ["Arıza lambası, güç kaybı"], [], ["ecu", "starter"], [TIS_KNOCK],
      ["anchor__knock_sensor__conn"]))

# ================================================================ ATEŞLEME
add(P("ignition_module", "Ateşleme kaseti (DIS, 4 bobinli modül)", "ignition",
      "Motorun tam üstü, iki kam kapağının arasında, doğrudan bujilerin üzerinde",
      "Motor beyninden gelen sinyalle her buji için yüksek gerilim üretir. Buji kablosu yoktur.",
      "4 bobin tek gövdede, doğrudan bujilere oturur. Soket sol uçta (şanzıman tarafı). Sökerken üst taraftaki dişli deliklere M8 cıvata takılıp çekilir. "
      "Z16XE'nin bilinen zayıf noktası.",
      [S("Bağlantı cıvataları", "8 Nm", True, OB_IGN + "; " + FORUM + "; " + VB_TIS_IGN),
       S("Ateşleme sırası", "1-3-4-2", True, OB_IGN),
       S("Sistem", "Dağıtıcısız; bobinleri motor beyni sürer", True, OB_IGN + "; " + OB_IGN_GEN)],
      [], ["Tekleme, özellikle yağmurlu/nemli havada", "Arıza lambası yanıp sönüyor (ateşleme kaçırma)", "Kaset gövdesinde çatlak veya yanık izi"],
      ["23.01.2020, 103 050 km: ateşleme bobini (kaset) değişti, hata kaydı silindi (4546)"],
      ["spark_plug_1", "spark_plug_2", "spark_plug_3", "spark_plug_4", "ecu", "cam_cover_intake", "cam_cover_exhaust"],
      [OB_IGN, OB_IGN_REM, OB_IGN_GEN, INV2020, PHOTO], ["anchor__ignition_module__conn", "anchor__ignition_module__gnd_e3"]))

for i in range(1, 5):
    add(P(f"spark_plug_{i}", f"Buji, {i}. silindir", "ignition",
          f"Ateşleme kasetinin altında, kafanın ortasında; {i}. silindir ({'triger tarafı, en sağ' if i == 1 else 'şanzıman tarafı, en sol' if i == 4 else 'ortada'})",
          "Yanma odasındaki hava-yakıt karışımını kıvılcımla ateşler.",
          "Ateşleme kaseti söküldükten sonra 16 mm buji lokmasıyla sökülür.",
          [S("Sıkma torku", "25 Nm", True, FORUM + "; " + VB_TIS_IGN),
           S("Tip", "Champion RC10DMC (kılavuzun genel Astra G satırı)", False, OB_CAP + " — Z16XE'ye özgü olduğu doğrulanmadı"),
           S("Tırnak aralığı", "Ayarlanmaz (çok elektrotlu)", False, OB_CAP),
           S("Değişim aralığı", "4 yıl / 60 000 km", True, SERVPLAN),
           S("Ateşleme sırası", "1-3-4-2", True, OB_IGN)],
          [], ["Tekleme", "Zor çalışma", "Yakıt tüketiminde artış"],
          ["23.01.2020, 103 050 km: buji seti değişti (4546)", "22.10.2007 ve 20.04.2012 servislerinde buji değişimi (4520/4521)"],
          ["ignition_module"], [OB_CAP, FORUM, INV2020, SERVPLAN],
          [f"anchor__spark_plug_{i}__tip", f"anchor__spark_plug_{i}__top"]))

# ================================================================ SOĞUTMA
add(P("thermostat_housing", "Termostat yuvası", "cooling",
      "Silindir kapağının ön-sağ ucu (egzoz tarafı, triger ucu), yağ kapağının altında; üst radyatör hortumu buradan çıkar",
      "Motor ısınınca termostat açılır ve sıcak sıvıyı radyatöre gönderir.",
      "1.4/1.6 DOHC'de termostat kapağı, kafaya bağlı termostat yuvası parçasının üstüne takılır (opelbook). "
      "Fotoğrafta (4602) kalın üst radyatör hortumu (GM 24 413 975 yazılı) kafanın ön-sağ ucundaki bu flanştan çıkıyor.",
      [S("Konum", "Kafa ön-sağ ucu (foto 4602 + opelbook)", True, PHOTO + "; " + OB_THERM),
       S("Açılma sıcaklığı", "—", False, "kaynak yok, doğrulanmadı")],
      [], ["Termostat açık kalırsa motor geç ısınır, kalorifer zayıf", "Kapalı kalırsa hararet", "Flanş contasından sızıntı"],
      [], ["water_pump", "upper_radiator_hose", "coolant_temp_sensor"], [OB_THERM, PHOTO],
      ["anchor__thermostat_housing__in", "anchor__thermostat_housing__to_radiator", "anchor__thermostat_housing__to_heater", "anchor__thermostat_housing__bypass"]))
add(P("coolant_temp_sensor", "Soğutma sıvısı sıcaklık sensörü", "cooling",
      "Termostat yuvası üzerinde, kafanın ön-sağ ucu (yaklaşık)",
      "Motor sıcaklığını motor beynine bildirir (karışım, rölanti, fan).",
      "NTC sensör. opelbook Multec S şemasında (no. 10) motorun ön-sağında gösteriliyor; 1.4/1.6'da termostat yuvasından sökülür.",
      [], [], ["Soğukta zor çalışma, yüksek tüketim", "Fan zamansız çalışması", "Arıza lambası"], [],
      ["ecu", "thermostat_housing"], [OB_INJ, OB_THERM], ["anchor__coolant_temp_sensor__conn"]))
add(P("coolant_flange", "Soğutma sıvısı flanşı (şanzıman tarafı)", "cooling",
      "Silindir kapağının sol (şanzıman) ucu, emme tarafına yakın",
      "Kafadan kalorifer peteğine ve geri dönüşe giden sıvı bağlantısı.",
      "Contası emme manifoldu flanşıyla ortak (eski tip tek parça, yeni tip delikli/kesilebilir).",
      [S("Cıvatalar", "20 Nm", True, VB_COOL)], [], ["Conta sızıntısı: sol uçta antifriz izi"], [HG],
      ["cylinder_head", "intake_manifold"], [VB_COOL, PHOTO], ["anchor__coolant_flange__heater_out", "anchor__coolant_flange__in"]))
add(P("upper_radiator_hose", "Üst radyatör hortumu", "cooling",
      "Termostat yuvasından radyatörün sağ üst ucuna, S kıvrımlı",
      "Sıcak antifrizi motordan radyatöre taşır.",
      "Hortum üzerinde 'GM 24 413 975' yazısı okunuyor (foto 4602/4605). Radyatör tarafı Ajan B2'nin radyatörüne bağlanır.",
      [S("Yazı", "GM 24 413 975 (TEKLAS)", True, "foto 4602, 4605")],
      [PN("24413975", "GM (hortum üzerindeki baskı)", False, "foto 4605 — parça numarası olduğu doğrulanmadı")],
      ["Hortum şişmesi, çatlak", "Kelepçeden sızıntı"], [], ["thermostat_housing", "radiator"], [PHOTO],
      ["anchor__upper_radiator_hose__radiator_end"]))

# ================================================================ EMME / YAKIT (motor)
add(P("intake_manifold", "Emme manifoldu", "intake", "Motorun arkası (torpido tarafı), alçak hazneli",
      "Gaz kelebeğinden gelen havayı 4 silindire dağıtır.",
      "Hazne (plenum) + 4 kanal. Z16XE'de plastik olduğu düşünülüyor, doğrulanmadı. Fotoğraflarda rezonatör kutusunun altında kalıyor, görünmüyor.",
      [S("Malzeme", "Plastik (tahmin)", False, "doğrulanmadı")], [], ["Vakum kaçağı: düzensiz rölanti", "Conta kaçağı"], [],
      ["throttle_body", "map_sensor", "fuel_rail", "egr_valve", "coolant_flange"], [OB_INJ, PHOTO],
      [f"anchor__intake_manifold__runner_{i}" for i in range(1, 5)] + ["anchor__intake_manifold__plenum", "anchor__intake_manifold__vacuum"]))
add(P("throttle_body", "Gaz kelebeği gövdesi (elektronik)", "intake",
      "Emme manifoldu haznesinin sağ ucu (konum yaklaşık; hava kanalı rezonatörden gelir)",
      "Motora giren hava miktarını ayarlar; rölantiyi de bu kelebek yönetir.",
      "Z16XE'de elektronik gaz kelebeği (drive-by-wire): kelebek motoru ve konum sensörü gövdede, gaz pedalında ayrı sensör var. "
      "Bu yüzden ayrı rölanti valfi (IAC) yok; IAC eski X16XEL Multec-S'te vardı.",
      [S("Tip", "Elektronik kelebek modülü, entegre kelebek konum sensörü (TPS)", True, SCRIBD + "; " + MULTEC),
       S("Hortum kelepçesi torku", "3,5 Nm", True, VB_COOL)],
      [], ["Rölanti dalgalanması, motor stop", "Acil mod: güç kısıtlı, arıza lambası", "Kirli kelebek: soğukta düzensiz rölanti"], [],
      ["intake_manifold", "ecu", "air_intake_duct"], [SCRIBD, MULTEC, VB_COOL],
      ["anchor__throttle_body__in", "anchor__throttle_body__out", "anchor__throttle_body__conn"]))
add(P("map_sensor", "Emme manifoldu basınç sensörü (MAP)", "intake", "Emme manifoldu haznesinin üstü (yaklaşık)",
      "Manifold basıncından motorun çektiği hava miktarını hesaplatır (Z16XE'de hava kütle ölçer yok).",
      "Multec-S sistemi MAP sensörü kullanır; hava kütle ölçer (MAF) Simtec 70 (1.8/2.0) sistemlerinde var.",
      [S("Yük ölçümü", "MAP (manifold basıncı); MAF yok", True, OB_INJ + "; " + SCRIBD)],
      [], ["Siyah duman, yüksek tüketim", "Rölanti sorunu", "Arıza lambası"], [], ["ecu", "intake_manifold"], [OB_INJ, SCRIBD],
      ["anchor__map_sensor__conn"]))
add(P("egr_valve", "EGR (egzoz gazı geri dönüş) valfi", "exhaust",
      "Silindir kapağının sol (şanzıman) ucu, ön tarafta; borusu emme manifolduna gider (konum fotoğraftan tahmin)",
      "Egzoz gazının bir kısmını emmeye geri vererek NOx emisyonunu düşürür.",
      "Elektrikli EGR valfi, konum sensörlü. Z16XE'de sık kurumlanır.",
      [S("Tip", "Elektrikli aktüatör + konum sensörü", True, SCRIBD + "; " + MULTEC)],
      [], ["Kurumlanma: rölantide tekleme, stop etme", "P0400/P1405 tipi EGR hata kodları", "Arıza lambası"], [],
      ["intake_manifold", "exhaust_manifold", "ecu"], [SCRIBD, MULTEC, OB_INJ, PHOTO],
      ["anchor__egr_valve__in", "anchor__egr_valve__out", "anchor__egr_valve__conn"]))

add(P("fuel_rail", "Yakıt rampası (enjektör borusu)", "fuel", "Emme manifoldu kanallarının üstü, kafanın arka yüzüne yakın",
      "Basınçlı yakıtı dört enjektöre dağıtır.",
      "Z16XE dönüşsüz (returnless) sistem: rampada basınç regülatörü ve dönüş hattı yok; üzerinde basınç ölçme ventili (test port) var.",
      [S("Sistem", "Dönüşsüz; yakıt basınç regülatörü depoda (pompa modülünde)", True, TIS_FP + " (vakum hortumu yalnız X14XE/X16XEL için); " + TIS_VB_FPR),
       S("Basınç ölçümü", "Test portuna KM-J-34730-91 basınç ölçer, rölantide", True, TIS_FP),
       S("Nominal basınç", "—", False, "kaynak yok, doğrulanmadı")],
      [], ["Benzin kokusu, bağlantıdan sızıntı (yangın riski)", "Basınç düşük: zor çalışma, güç kaybı"], [],
      ["injector_1", "injector_2", "injector_3", "injector_4", "fuel_line_feed", "fuel_pressure_regulator"], [TIS_FP, TIS_VB_FPR, TIS_INJ],
      ["anchor__fuel_rail__in", "anchor__fuel_rail__test_port"]))
for i in range(1, 5):
    add(P(f"injector_{i}", f"Enjektör, {i}. silindir", "fuel", f"Yakıt rampası ile {i}. emme kanalı arasında",
          "Motor beyninin açtığı süre boyunca yakıtı emme supabının önüne püskürtür (sıralı enjeksiyon).",
          "Elektromanyetik enjektör, O-ringli. Ateşleme sırasıyla (1-3-4-2) püskürtür.",
          [S("Enjeksiyon", "Sıralı çok noktalı (Multec-S)", True, OB_INJ + "; " + MULTEC)],
          [], ["Tıkalı enjektör: tekleme", "Damlatma: sıcak motorda zor çalışma", "O-ring sızıntısı"], [],
          ["fuel_rail", "ecu"], [OB_INJ, TIS_INJ],
          [f"anchor__injector_{i}__tip", f"anchor__injector_{i}__conn", f"anchor__injector_{i}__in"]))
add(P("purge_valve", "Karbon kutusu boşaltma (purge) valfi", "fuel", "Emme manifoldunun sağ arka tarafı, gaz kelebeğine yakın (yaklaşık)",
      "Karbon kutusunda biriken benzin buharını motor çalışırken emmeye çektirir.",
      "Motor beyninin sürdüğü elektromanyetik valf (Multec S şemasında no. 7).",
      [], [], ["Takılı kalırsa: yakıt doldurduktan sonra zor çalışma, rölanti sorunu", "Tıkırtı sesi normaldir"], [],
      ["evap_canister", "intake_manifold", "ecu"], [OB_INJ], ["anchor__purge_valve__in", "anchor__purge_valve__out", "anchor__purge_valve__conn"]))

# ================================================================ EGZOZ
add(P("exhaust_manifold", "Egzoz manifoldu", "exhaust", "Motorun önü (radyatör tarafı), ısı kalkanının arkasında",
      "Dört silindirin egzoz gazını toplayıp ön boruya verir.",
      "Dökme manifold; üstü alüminyum ısı kalkanıyla kapalı (foto 4602).",
      [S("Manifold somunları", "22 Nm", False, FORUM + " — Haynes ile çapraz kontrol bekliyor")],
      [], ["Çatlak veya conta kaçağı: soğukta tıkırtı", "Lambda okumasında sapma"], [],
      ["exhaust_heat_shield", "lambda_sensor_front", "downpipe", "egr_valve"], [PHOTO, FORUM],
      [f"anchor__exhaust_manifold__in_{i}" for i in range(1, 5)] + ["anchor__exhaust_manifold__out"]))
add(P("exhaust_heat_shield", "Egzoz manifoldu ısı kalkanı", "exhaust", "Motorun önü, manifoldun üstü ve önü",
      "Manifold ısısının çevredeki parçalara yayılmasını önler.", "Preslenmiş büyük sac kalkan; egzoz kam kapağının altından lambda sondasının üstüne kadar manifoldun önünü sarar (foto 4602, 4604).",
      [], [], ["Gevşek kalkan: tıkırtı/çınlama sesi"], [], ["exhaust_manifold"], [PHOTO]))
add(P("lambda_sensor_front", "Ön lambda (oksijen) sensörü", "exhaust", "Egzoz manifoldu toplayıcısı, motor önü alt (foto 4602'de görünür)",
      "Egzozdaki oksijeni ölçer; motor beyni karışımı buna göre ayarlar.",
      "Isıtıcılı sensör. 2016 egzoz muayenesinde lambda 1,002 ölçüldü (normal).",
      [S("Ölçülen lambda", "1,002 (CO %0,00, rölanti 828 d/dk)", True, AU2016)],
      [], ["Yüksek yakıt tüketimi", "Arıza lambası", "Egzoz muayenesinden kalma"], [],
      ["ecu", "exhaust_manifold"], [PHOTO, AU2016, OB_INJ],
      ["anchor__lambda_sensor_front__tip", "anchor__lambda_sensor_front__conn"]))
add(P("lambda_sensor_rear", "Arka lambda sensörü (katalizör sonrası)", "exhaust", "Katalizörün çıkışı, gövde altı",
      "Katalizörün verimini izler (OBD).",
      "G-Kat mit OBD belgeli (4545); katalizör sonrası sensörün varlığı ve konumu doğrulanmadı.",
      [S("Varlık", "OBD'li araçta beklenir", False, "4545 'G-Kat mit OBD'; konum doğrulanmadı")],
      [], ["Katalizör verim hatası (P0420)"], [], ["catalytic_converter", "ecu"], ["4545"], ["anchor__lambda_sensor_rear__conn"]))
add(P("downpipe", "Ön egzoz borusu (esnek bağlantılı)", "exhaust", "Manifolddan aşağı, motorun altından geriye",
      "Egzoz gazını manifolddan katalizöre taşır.",
      "Örgülü esnek bağlantı (körük) motor sallantısını emer (opelbook alt görünüm 16V: 'ön egzoz borusu körüklü bağlantılı').",
      [], [], ["Körük çatlarsa egzoz sesi ve koku"], [], ["exhaust_manifold", "catalytic_converter"], [OB_LAYOUT]))
add(P("catalytic_converter", "Katalitik konvertör (başlangıcı)", "exhaust", "Gövde altı, orta tünelin önü",
      "Zararlı egzoz gazlarını (CO, HC, NOx) dönüştürür.",
      "Konum ve şekil yaklaşık; egzozun devamı (orta ve arka susturucu) bu modelde yok.",
      [], [], ["Tıkanma: güç kaybı", "Verim düşüklüğü: arıza lambası"], [],
      ["downpipe", "lambda_sensor_rear"], [OB_LAYOUT, "4545"], ["anchor__catalytic_converter__in", "anchor__catalytic_converter__out"]))

# ================================================================ BEYİN, TAKOZLAR
add(P("ecu", "Motor beyni (ECU, GM Multec-S(F))", "electrical",
      "Motorun sol (şanzıman) ucunda, kafa ucundaki braket üzerinde dik (fotoğraftan tahmin, doğrulanmadı)",
      "Sensörleri okuyup enjeksiyonu, ateşlemeyi, elektronik gaz kelebeğini, EGR'yi ve yakıt pompası rölesini yönetir.",
      "Delco/Delphi Multec-S(F). İki soket ve bir şase kablosu var (TIS). Değiştirilirse güvenlik kodu TECH 2 ile sıfırlanmalı (immobilizer).",
      [S("Sistem", "GM Multec-S (F)", True, MULTEC),
       S("Konum", "Motorun şanzıman ucu (foto 4602'de DIS soketinin yanında şase kablolu gri kutu)", False, PHOTO + " — doğrulanmadı"),
       S("Teşhis soketi", "El freni kolunun yanında, kapağın altında", True, OB_INJ)],
      [], ["Motor hiç çalışmıyor (immobilizer/ECU)", "Rastgele arıza kodları, nemlenme"], ["11.01.2016: hata kaydı 0 (4545)", "23.01.2020: hata kaydı silindi (4546)"],
      ["ignition_module", "injector_1", "throttle_body", "map_sensor", "crank_sensor", "coolant_temp_sensor", "lambda_sensor_front", "egr_valve"],
      [TIS_ECU, MULTEC, PHOTO], ["anchor__ecu__conn", "anchor__ecu__conn_b", "anchor__ecu__gnd"]))
for mid, nm, loc in [("engine_mount_right", "Motor takozu, sağ (triger tarafı)", "Motorun sağ ucu; sağ dodik kulesinin önünde, sağ şasi kolunun üstünde"),
                     ("engine_mount_left", "Motor/şanzıman takozu, sol", "Şanzımanın üstü, sol şasi koluna"),
                     ("engine_mount_front", "Ön motor takozu (tork kolu)", "Motorun önü, alt travers (subframe)"),
                     ("engine_mount_rear", "Arka motor takozu (tork kolu)", "Motorun arkası, alt travers (subframe)")]:
    add(P(mid, nm, "engine_mech", loc, "Motoru gövdeye bağlar, titreşimi sönümler.",
          "Kauçuk takoz. Şekil ve konum yaklaşık. Sağ takoz triger kayışı değişiminde sökülür (3+3 cıvata).",
          [], [], ["Vites değişiminde/kalkışta vuruntu", "Rölantide kabinde titreşim"], [], ["engine_block"], [OB_TB, OB_LAYOUT]))

# ================================================================ YAKIT SİSTEMİ (gövde altı)
add(P("fuel_tank", "Yakıt deposu", "fuel", "Gövde altı, arka koltuğun altı, arka aksın önü",
      "Benzini depolar.", "Plastik depo, iki bağlama kayışıyla gövdeye bağlı; boşaltma tapası yok. Şekil yaklaşık (ortadan egzoz geçişi için tünelli).",
      [S("Kapasite", "52 L (Astra)", True, OB_CAP)], [], ["Benzin kokusu", "Depo havalandırma sorunu: kapak açınca 'fıss' ve yakıt doldururken taşma"], [],
      ["fuel_pump", "fuel_level_sender", "filler_neck", "fuel_filter", "evap_line"], [OB_TANK, OB_CAP],
      ["anchor__fuel_tank__pump_out", "anchor__fuel_tank__vent_out", "anchor__fuel_tank__pump_conn", "anchor__fuel_tank__filler_bottom", "anchor__fuel_tank__filler_top", "anchor__fuel_tank__level"]))
add(P("fuel_pump", "Yakıt pompası (depo içi modül)", "fuel", "Depo içinde, sağ yarıda; arka koltuk altındaki servis kapağından erişilir",
      "Benzini depodan rampaya basınçla gönderir. Kontak açılınca 1–2 saniye ön basınç verir.",
      "Elektrikli pompa, süzgeç ve hazneli modül; 3 mandalla gövdeden çıkar. Depo seviye göstergesi ve basınç regülatörü aynı modülde.",
      [S("Erişim", "Arka koltuk katlanır, halı kaldırılır, plastik servis kapağı açılır", True, OB_PUMP),
       S("Ön basınç süresi", "~1–2 sn (docs/05 §7)", False, "docs/05 — doğrulanmadı")],
      [], ["Kontak açınca vızıltı yok: röle/sigorta/pompa", "Yüksek devirde güç kaybı", "Marşta uzun dönme"], [],
      ["fuel_tank", "fuel_filter", "fuel_pressure_regulator", "fuel_level_sender", "ecu"], [OB_PUMP],
      ["anchor__fuel_pump__in", "anchor__fuel_pump__out", "anchor__fuel_pump__conn"]))
add(P("fuel_level_sender", "Yakıt seviye şamandırası (gösterge vericisi)", "instruments", "Depo içinde, pompa modülüne bağlı",
      "Depodaki yakıt seviyesini gösterge paneline bildirir.", "Şamandıralı direnç (potansiyometre).",
      [], [], ["Gösterge yanlış veya oynak"], [], ["fuel_pump", "fuel_tank"], [OB_PUMP, "opelbook: power/fuel/datchik-urovnya-topliva-snyatie-i-ustanovka"],
      ["anchor__fuel_level_sender__conn"]))
add(P("fuel_pressure_regulator", "Yakıt basınç regülatörü (depoda)", "fuel", "Depo içi pompa modülünde",
      "Rampa basıncını sabit tutar, fazla yakıtı doğrudan depoya bırakır.",
      "Z16XE'de rampada vakumlu regülatör yok (dönüşsüz sistem). Regülatör pompa modülünde kabul edildi; Vectra-B TIS başlığı Z16XE'yi 'electric fuel pump' bölümünde sayıyor. Astra G için tam doğrulanmadı.",
      [S("Konum", "Depo/pompa modülü", False, TIS_VB_FPR + "; " + TIS_FP)],
      [], ["Basınç düşük: zor çalışma, güç kaybı", "Basınç yüksek: zengin karışım"], [],
      ["fuel_pump", "fuel_rail"], [TIS_VB_FPR, TIS_FP], ["anchor__fuel_pressure_regulator__return_to_tank"]))
add(P("fuel_filter", "Yakıt filtresi", "fuel", "Gövde altı, deponun önü, depo bağlama kayışına tutturulmuş",
      "Benzindeki parçacıkları süzer.",
      "Metal gövdeli hat filtresi; üzerindeki ok akış yönünü gösterir.",
      [S("Değişim", "Bir kez, 30 000 km'de (servis planı); 2007 ve 2012 servislerinde de değişmiş görünüyor", True, SERVPLAN + "; 4520/4521"),
       S("Montaj", "Depo bağlama kayışında", True, OB_TANK)],
      [], ["Tıkanma: yüksek devirde güç kaybı, zor çalışma"],
      ["22.10.2007 (28 996 km) ve 20.04.2012 (54 618 km) servislerinde yakıt filtresi 'Ja' (4520/4521)"],
      ["fuel_pump", "fuel_line_feed"], [OB_TANK, OB_FF, SERVPLAN], ["anchor__fuel_filter__in", "anchor__fuel_filter__out"]))
add(P("fuel_line_feed", "Yakıt besleme hattı", "fuel", "Depodan filtreye, oradan gövde altı boyunca motor bölmesine ve rampaya",
      "Basınçlı benzini taşır.", "Tek hat (dönüş hattı yok, dönüşsüz sistem). Güzergâh yaklaşık.",
      [], [], ["Korozyon/sürtünme ile delinme: benzin kokusu, damlama"], [],
      ["fuel_filter", "fuel_rail", "fuel_pump"], [TIS_FP, OB_TANK], ["anchor__fuel_line_feed__underbody_mid", "anchor__fuel_line_feed__bay_entry"]))
add(P("evap_line", "Yakıt buharı (EVAP) hattı", "fuel", "Depodan karbon kutusuna, gövde altı",
      "Depodaki benzin buharını karbon kutusuna taşır.", "Güzergâh ve karbon kutusu konumu doğrulanmadı.",
      [], [], ["Benzin kokusu"], [], ["fuel_tank", "evap_canister"], [OB_INJ]))
add(P("filler_neck", "Yakıt doldurma borusu", "fuel", "Sağ arka çamurluk içinden depoya",
      "Yakıtı dolum ağzından depoya iletir; yanındaki ince hortum havalandırmadır.",
      "Kapak (flap) Ajan A'nın gövde parçası; boru ve tapa bu sette.",
      [], [], ["Boru bağlantısından sızıntı (dolu depoda koku)"], [],
      ["fuel_tank", "fuel_cap"], [OB_TANK, "foto 4612 (yakıt kapağı sağ arkada)"]))
add(P("fuel_cap", "Depo tapası", "fuel", "Sağ arka, yakıt kapağının (flap) arkasında",
      "Doldurma ağzını kapatır.", "Plastik, çevirmeli tapa.", [], [], ["Tapa contası bozuksa benzin kokusu, EVAP hatası"], [], ["filler_neck"], ["foto 4612"]))
add(P("evap_canister", "Karbon (aktif kömür) kutusu", "fuel", "Motor bölmesi sağ ön alt, hava filtresi kutusunun altı (tahmin, doğrulanmadı)",
      "Benzin buharını tutar; purge valfi açılınca motor bu buharı yakar.",
      "Konum doğrulanmadı.", [], [], ["Benzin kokusu, doldururken pompanın sık atması"], [],
      ["purge_valve", "evap_line"], [OB_INJ], ["anchor__evap_canister__in", "anchor__evap_canister__out", "anchor__evap_canister__atm"]))


def write(root=ROOT):
    p = os.path.join(root, "data", "parts", "engine.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(PARTS, open(p, "w"), indent=1, ensure_ascii=False)
    print("PARTS", p, len(PARTS))
    return p


if __name__ == "__main__":
    write()
