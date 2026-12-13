"""data/parts/bay.json içeriği (Türkçe). Doğrulanmamış değerler verified=false."""
import json, os

OB = "opelbook.ru Astra G"
F02 = "docs/02-foto-analiz-raporu.md"


def S(label, value, verified=False, source=""):
    return {"label": label, "value": value, "verified": verified, "source": source}


def P(id, name, system, loc, func, desc="", specs=None, pn=None, symptoms_tr=None, history_tr=None, related=None, sources=None, mesh=None):
    return {"id": id, "mesh": mesh or f"part_{id}", "name_tr": name, "system": system, "location_tr": loc,
            "function_tr": func, "description_tr": desc, "specs": specs or [], "part_numbers": pn or [],
            "symptoms_tr": symptoms_tr or [], "history_tr": history_tr or [], "related": related or [], "sources": sources or []}


SIDE_TR = {"left": "sol", "right": "sağ"}


def parts():
    L = []
    # ---------------- gövde yapısı ----------------
    L += [
        P("firewall", "Torpido duvarı (ön bölme saci)", "body", "Motor bölmesinin arkası, kabinle motor arasında",
          "Motor bölmesini kabinden ayırır; fren servosu, kablo demeti geçişi, vites seçici kablosu ve klima boruları buradan geçer.",
          "Gövde rengi (4AU) boyalı sac. Lastik geçiş tapaları ayrı modellenmiştir.", sources=["foto 4602", F02]),
        P("plenum", "Plenum (hava kutusu / ön cam altı kanal)", "body", "Ön cam dibinde, torpido duvarının üstünde",
          "Kabin havalandırmasına giden havayı toplar, silecek mekanizmasını barındırır, suyu yanlardan tahliye eder.",
          sources=["opelbook body/exterior korob-pod-vetrovym-steklom", "foto 4602"]),
        P("cowl_cover", "Ön cam altı plastik ızgara (kaporta kapağı)", "body", "Ön cam ile motor bölmesi arasında, plenumun üstünde",
          "Plenumu örter, havalandırma havasını ızgaralardan alır, kaput arka kenarı fitili üzerindedir.",
          "Siyah dokulu plastik; iki yanda havalandırma ızgaraları (foto 4602).", sources=["foto 4602", "foto 4603"]),
        P("front_crossmember", "Ön üst travers (kilit paneli)", "body", "Bölmenin en önü, iki farın üstünden çamurluk uçlarına kadar",
          "Radyatörü, kaput kilidini, VIN plakasını ve etiketleri taşır; farlara bağlanır.",
          "Üzerinde: ortada kaput kilidi deliği ve emniyet mandalı, sağ yarıda VIN plakası ve GM uyarı etiketi, sol yarıda mavi servis etiketi (fotoğraf ters çekildiği için 'solda' görünür). Boyalı, geniş ve basık panel; kesiti ters U, uçları far gövdelerinin üstünü örter (foto 4602, 4604).",
          sources=["foto 4602", "foto 4605"]),
        P("bonnet_lock", "Kaput kilidi", "body", "Ön travers ortası, x=0",
          "Kaputu kapalı tutar; kabindeki kolla çekilen tel ile açılır, emniyet mandalı elle itilerek kaput kaldırılır.",
          related=["bonnet_release_cable", "front_crossmember"], sources=["opelbook body/exterior detali-zamka-kapota", "foto 4602"]),
        P("bonnet_release_cable", "Kaput açma teli", "body", "Kaput kilidinden sol çamurluk kenarı boyunca torpido duvarına",
          "Kabindeki açma kolunun hareketini kilide iletir.", sources=["opelbook body/exterior tros-privoda-zamka-kapota"]),
        P("vin_plate", "VIN / tip plakası", "body", "Ön traversin üstü, ortanın sağı",
          "Aracın şasi numarası ve donanım (RPO) kodlarını taşır.",
          "Okunan satırlar (ters): 45CRH4 1E35 2L3 L91 KL4 / 3202621 4AU CT3 / AJ3 C60 W2N AP0 14 / AP1 VU3 / 24361. 4AU = renk (gümüş-mavi metalik), C60 = manuel klima.",
          specs=[S("VIN", "W0L0TGF3532202621", True, F02 + " §A"), S("Renk kodu", "4AU", True, "foto 4605"),
                 S("Klima RPO", "C60", True, "foto 4605")], sources=["foto 4605", F02]),
        P("caution_label", "GM uyarı etiketi (fan / yağ kontrolü / klima)", "body", "Ön traversin üstü, VIN plakasının yanında",
          "Fanın her an çalışabileceği, yağ seviyesi kontrolü ve klima gazı uyarılarını verir.",
          "Etikette: R134a = 600 g, PAG yağı; etiket no 13 119 262.",
          specs=[S("Soğutucu gaz", "R134a, 600 g", True, "foto 4605"), S("Etiket no", "13 119 262", True, "foto 4605")],
          sources=["foto 4605"]),
        P("service_label", "Mavi servis etiketi", "body", "Ön traversin sol yarısı", "Servis/bakım bilgisi etiketi (içerik okunamadı).",
          sources=["foto 4602"]),
    ]
    for s in ("left", "right"):
        t = SIDE_TR[s]
        L += [
            P(f"inner_fender_{s}", f"İç çamurluk ve dodik kulesi ({t})", "body", f"Bölmenin {t} kenarı",
              "Tekerlek davlumbazını kapatır, amortisör kulesini taşır, çamurluk üst flanşı kaput kenarını destekler.",
              sources=["foto 4602", "foto 4603", "foto 4604"]),
            P(f"strut_mount_{s}", f"Amortisör üst takozu ({t})", "suspension", f"{t.capitalize()} dodik kulesinin tepesi",
              "Amortisörün üst ucunu gövdeye bağlar, titreşimi sönümler; ortadaki somun amortisör milini tutar, 3 somun takozu kuleye bağlar.",
              specs=[S("Bağlantı", "Orta mil somunu + 3 saplama", False, "opelbook chassis/suspension stoyka-peredney-podveski (tork uydurulmadı)")],
              related=[f"inner_fender_{s}"], sources=["opelbook chassis/suspension stoyka-peredney-podveski", "foto 4602"]),
            P(f"chassis_leg_{s}", f"Ön şasi kolu ({t})", "body", f"Bölmenin {t} alt kenarı, boyuna: torpido duvarından tampona; aks bölgesinde aks mili ve şanzıman üstünden kıvrılarak geçer",
              "Ön gövdenin ana taşıyıcı kirişi; çarpışmada enerjiyi sönümler, alt travers ve tampon buna bağlanır.", sources=["genel yapı, doğrulanmadı"]),
        ]

    # ---------------- elektrik ----------------
    L += [
        P("battery", "Akü (ENERGY plus)", "electrical", "Motor bölmesi sol ön; uzun kenarı aracın boyuna, kutuplar dış (sol) kenarda",
          "Marş için akım verir, motor dururken tüm tüketicileri besler; alternatör çalışırken şarj olur.",
          "Marka ENERGY plus (yedek/sonradan takılmış). Artı kutup arkada, eksi kutup önde. Üstünde kâğıt bir etiket var.",
          specs=[S("Kapasite", "bilinmiyor (kullanıcı: yeni, önemli değil)", False, "kullanıcı"),
                 S("Gerilim", "12 V", True, "opelbook power/starter batareya"),
                 S("Kasa ölçüsü (model)", "≈242×175×190 mm (L2 sınıfı varsayımı)", False, "docs/05 §5")],
          symptoms_tr=["Marş yavaş dönüyor", "Kutup başlarında beyaz oksit", "Sabah çalışmıyor"],
          history_tr=["Belgelerde akü değişimi yok; şu anki ENERGY plus sonradan takılmış (foto 4602)",
                      "Kullanıcı: akü yeni"],
          related=["battery_terminal_pos", "battery_terminal_neg", "fuse_box_engine", "battery_tray"],
          sources=["foto 4602", "foto 4604", F02, "opelbook power/starter batareya-snyatie-i-ustanovka", "opelbook img astra_0739"]),
        P("battery_tray", "Akü tablası", "electrical", "Akünün altında, sol şasi kolunun üstünde", "Aküyü taşır; iki cıvatayla sol şasi koluna bağlanır. Akü alt kenardan bir kelepçeyle tutulur.",
          related=["battery"], sources=["foto 4604", "opelbook power/starter batareya-snyatie-i-ustanovka"]),
        P("battery_terminal_pos", "Akü artı kutup başı (+)", "electrical", "Akünün arka-dış köşesi",
          "Artı kabloyu aküye bağlar: bir kol sigorta kutusuna (Ef sigortaları), diğeri marş motoru ve alternatöre gider.",
          "Kablo siyah; pabuçtan çıkan kısımda kısa kırmızı makaron var (foto 4602, 4604).", specs=[S("Söküm sırası", "Önce eksi, sonra artı sökülür; takarken önce artı", True, "opelbook power/starter batareya-snyatie-i-ustanovka")],
          related=["battery", "fuse_box_engine"], sources=["foto 4602", "opelbook electrics/astra shema-2"]),
        P("battery_terminal_neg", "Akü eksi kutup başı (−)", "electrical", "Akünün ön-dış köşesi",
          "Eksi kabloyu aküye bağlar: gövde şasisine ve şanzıman/motor şasi noktasına (E1) gider.",
          related=["battery"], sources=["foto 4604", "opelbook electrics/astra shema-2"]),
        P("fuse_box_engine", "Motor bölmesi ana sigorta kutusu (maxi sigortalar)", "electrical", "Sol arka, sol dodik kulesinin yanında, röle kutusunun dışında",
          "Aküden gelen ana akımı yüksek amperli (maxi) sigortalarla dağıtır: kontak anahtarı, kabin sigorta kutusu, ABS, fan, motor yönetimi, direksiyon pompası.",
          "8 maxi sigorta (F1–F8; docs/06 F9'u da sayar, F9 boş yuva olarak işaretli), çıkarılabilir kapak. Konum fotoğraf + opelbook çizimi (astra_0648) ile eşleştirildi; hangi kutunun hangisi olduğu doğrulanmadı.",
          specs=[S("Yuva sayısı", "8", True, "opelbook electrics/device predohraniteli-i-rele")],
          related=["battery", "relay_box"] + [f"fuse_f{i}" for i in range(1, 9)],
          sources=["opelbook electrics/device predohraniteli-i-rele-obschie-svedeniya", "opelbook electrics/astra shema-2", "fuseandrelay.com/opel/astra-g.html", "foto 4602", "foto 4604"]),
        P("fuse_box_engine_lid", "Ana sigorta kutusu kapağı", "electrical", "Sigorta kutusunun üstü", "Sigortaları sudan ve tozdan korur; iki yan mandalla açılır."),
        P("relay_box", "Motor bölmesi röle kutusu", "electrical", "Sol arka, fren hidroliği haznesi ile sigorta kutusu arasında",
          "Fan, yakıt pompası gibi yüksek akımlı devrelerin rölelerini taşır.",
          "Kapağında 6 kare röle izi var (foto 4604). Hangi yuvada röle olduğu doğrulanmadı.",
          related=["fuse_box_engine", "relay_pos2", "relay_fuel_pump_relay", "relay_pos6"],
          sources=["foto 4604", "opelbook img astra_0647", "fuseandrelay.com/opel/astra-g.html"]),
        P("relay_box_lid", "Röle kutusu kapağı", "electrical", "Röle kutusunun üstü", "Röleleri korur; üstünde röle yerleşim kabartması var.", sources=["foto 4604"]),
        P("relay_pos2", "Röle yuva 2: soğutma fanı rölesi", "electrical", "Röle kutusu", "Fan motorunu (1. kademe) çalıştırır.",
          specs=[S("Görev", "Fan motoru rölesi", False, "fuseandrelay.com (Tip 1)")], related=["cooling_fan"], mesh="part_relay_pos2"),
        P("relay_fuel_pump_relay", "Röle yuva 3: yakıt pompası rölesi", "electrical", "Röle kutusu", "Yakıt pompasını ECU komutuyla besler.",
          specs=[S("Görev", "Yakıt pompası rölesi (Z22SE/Z20LET hariç)", False, "fuseandrelay.com (Tip 1)")], mesh="part_relay_fuel_pump_relay"),
        P("relay_pos6", "Röle yuva 6: soğutma fanı rölesi (2)", "electrical", "Röle kutusu", "Fanı 2. kademede (klima/yüksek sıcaklık) çalıştırır.",
          specs=[S("Görev", "Fan motoru rölesi", False, "fuseandrelay.com (Tip 1)")], related=["cooling_fan"], mesh="part_relay_pos6"),
        P("junction_box_front", "Akü önündeki küçük siyah kutu", "electrical", "Akünün ön-dış köşesinin altında",
          "Büyük olasılıkla ön aydınlatma / ön kablo demeti bağlantı (konnektör) kutusu.",
          "Fotoğrafta (4604) körüklü kablo demeti giriyor; kimliği kaynakla doğrulanmadı.", sources=["foto 4604"]),
        P("cooling_fan", "Radyatör soğutma fanı ve motoru", "cooling", "Radyatörün arkası, davlumbaz içinde",
          "Araç yavaşken ya da klima açıkken radyatörden hava çeker; termik şalter/ECU ve röle ile kademeli çalışır.",
          "Döner kanat nesnesi: rotor_cooling_fan (pivot = fan ekseni, Y). Ön resistör 2. kademe için.",
          specs=[S("Sigorta", "Ef8 40 A (klimalı benzinli) / Ef4 20 A", False, "fuseandrelay.com")],
          symptoms_tr=["Trafikte hararet", "Klima rölantide soğutmuyor"],
          related=["relay_pos2", "relay_pos6", "fan_shroud", "fan_resistor", "radiator"],
          sources=["opelbook power/cooling ventilyator-proverka-snyatie-i-ustanovka", "foto 4605"]),
        P("fan_shroud", "Fan davlumbazı", "cooling", "Radyatörün arka yüzü", "Fanın havayı tüm radyatör yüzeyinden çekmesini sağlar.", sources=["foto 4605"]),
        P("fan_resistor", "Fan ön direnci", "cooling", "Fan davlumbazı üstü sağ", "Fanın düşük kademede yavaş dönmesi için akımı sınırlar.",
          sources=["genel Astra G klimalı yapı, doğrulanmadı"]),
        P("fan_control_unit", "Fan kontrol ünitesi", "cooling", "Sol ön, tamponun arkası",
          "Klimalı modelde ECU isteğine göre fanı düşük/yüksek hızda sürer.", "Konum docs/06'dan; görünür değil, doğrulanmadı.",
          specs=[S("Besleme", "F8 40 A", False, "docs/06-sistemler.md")], related=["cooling_fan", "fuse_f8"], sources=["docs/06-sistemler.md"]),
        P("power_steering_pump", "Elektro-hidrolik direksiyon pompası", "steering", "Alt traverste (subframe), direksiyon kutusunun arkasında, sol körüğün yanında",
          "Direksiyon kutusuna hidrolik basınç verir; elektrik motoruyla çalışır, motor devrinden bağımsızdır.",
          "opelbook: pompa direksiyon kutusuna yerleşik, ayrılmaz bir ünite oluşturur (chassis/suspension obschie-svedeniya); direksiyon kutusu sökülürken pompa kutudan besleme deposu ve borularıyla birlikte ayrılır (chassis/steering rulevoy-mehanizm, madde 7); pompa, braketi ve deposuyla birlikte sökülür, önce alt travers (subframe) indirilir (elektronasos); şekil 21.8'de pompa bağlantı cıvatası kremayer körüğünün yanında. 2000 öncesi 2 pinli, sonra 3 pinli soket. Taraf (sol/pinyon tarafı) ve ölçüler doğrulanmadı.",
          specs=[S("Sigorta", "F7 80 A", False, "fuseandrelay.com"), S("Soket", "3 pin (2000 sonrası)", False, "opelbook chassis/steering elektronasos-gidrousilitelya")],
          related=["fuse_f7"], sources=["opelbook chassis/steering elektronasos-gidrousilitelya-snyatie-i-ustanovka", "opelbook chassis/steering rulevoy-mehanizm-snyatie-i-ustanovka", "opelbook chassis/suspension obschie-svedeniya", "opelbook img astra_1402"]),
        P("horn", "Korna", "electrical", "Ön tamponun arkası, sağ alt", "Sesli uyarı verir.",
          specs=[S("Konum", "Ön alt sağ (alttan görünüş öğe 12)", True, "opelbook img astra_0740")],
          sources=["opelbook electrics/device zvukovoy-signal", "opelbook img astra_0740"]),
        P("washer_pump", "Cam suyu pompası", "electrical", "Cam suyu deposunun alt iç yüzü (sol ön, tamponun arkası)",
          "Silecek kolu çekilince ön cama (ve ters dönüşte arka cama) yıkama suyu basar.",
          "İki çıkışlı: ön cam ve arka cam (Caravan). Tek pompanın iki yönlü çalıştığı varsayıldı, doğrulanmadı.",
          related=["washer_reservoir"], sources=["opelbook electrics/device detali-stekloomyvateley", "opelbook img astra_0740"]),
    ]
    for fid, amp, circ in (("f1", 60, "Kontak anahtarı"), ("f2", 60, "Kabin sigorta/röle kutusu: gösterge, kısa far, gündüz farı, immobilizer, motor yönetimi"),
                           ("f3", 60, "Elektrikli tüketicilerin çoğu (kabin sigorta kutusu)"), ("f4", 20, "Soğutma fanı (X12XE klimasız)"),
                           ("f5", 60, "ABS"), ("f6", 30, "Motor yönetimi"), ("f7", 80, "Elektro-hidrolik direksiyon pompası"),
                           ("f8", 40, "Soğutma fanı (benzinli, klimalı)")):
        L.append(P(f"fuse_{fid}", f"Maxi sigorta {fid.upper()} ({amp} A)", "electrical", "Motor bölmesi ana sigorta kutusu",
                   f"Koruduğu devre: {circ}." + (" docs/06 bu sigortayı farklı veriyor (F4 40 A klimasız fan / F6 20 A yakıt pompası rölesi); kaynaklar çelişkili." if fid in ("f4", "f6") else ""),
                   specs=[S("Akım", f"{amp} A", False, "fuseandrelay.com/opel/astra-g.html"),
                          S("Tip", "Maxi bıçak sigorta", False, "opelbook img astra_0648")],
                   related=["fuse_box_engine"], sources=["fuseandrelay.com/opel/astra-g.html", "opelbook electrics/astra shema-2 (F1)"]))

    # ---------------- soğutma ----------------
    L += [
        P("radiator", "Radyatör (ATF soğutuculu)", "cooling", "Ön traversin altında, kondenserin arkasında",
          "Motor soğutma sıvısının ısısını havaya verir; sol tankındaki ayrı soğutucu otomatik şanzıman yağını (ATF) soğutur.",
          "Giriş sağ üst (üst hortum Ajan B1'in: GM 24 413 975, TEKLAS — foto 4605), çıkış sağ alt (devirdaim pompasına), sol üstte hava alma nipeli, sol tankta ATF soğutucu bağlantıları.",
          specs=[S("ATF soğutucu", "Var (otomatik şanzımanlı modeller)", True, "opelbook power/cooling radiator-snyatie-i-ustanovka adım 8")],
          related=["upper_radiator_hose", "radiator_hose_lower", "coolant_tank", "cooling_fan", "transmission"],
          sources=["opelbook power/cooling radiator-snyatie-i-ustanovka", "foto 4602"]),
        P("radiator_hose_lower", "Radyatör alt hortumu", "cooling", "Radyatörün sol alt çıkışından motora",
          "Soğumuş sıvıyı devirdaim pompası emişine geri götürür.", "Radyatör sağ alt çıkışından devirdaim pompası girişine (Ajan B1 water_pump__in). Güzergâh yaklaşık.",
          sources=["opelbook power/cooling radiator-snyatie-i-ustanovka"]),
        P("coolant_tank", "Antifriz genleşme kabı", "cooling", "Sol ön, akünün dışında (çamurluk tarafı), dodik kulesinin önünde",
          "Soğutma sistemindeki ısıl genleşmeyi karşılar, havayı ayırır, seviye kontrolü yapılır.",
          "Yarı saydam; üstüne elle '-38°C 4/10' yazılmış. Seviye MIN-MAX arasında görülüyor.",
          specs=[S("Seviye", "Soğukken MIN ile MAX arası", True, "opelbook main/care proverka-urovnya-ohlazhdayuschey-zhidkosti")],
          history_tr=["Kabın üstüne elle '-38°C 4/10' notu yazılmış (antifriz ölçümü, foto 4604)"],
          related=["coolant_tank_cap", "radiator"], sources=["foto 4602", "foto 4604", F02]),
        P("coolant_tank_cap", "Genleşme kabı kapağı (sarı)", "cooling", "Genleşme kabının arka üstü",
          "Sistemi basınçlı tutar (basınç valfli). Motor sıcakken açılmaz.", sources=["foto 4604"]),
        P("ac_condenser", "Klima kondenseri", "hvac", "Radyatörün önü", "Kompresörden gelen sıcak gaz halindeki R134a'yı yoğuşturur.",
          specs=[S("Gaz", "R134a 600 g", True, "foto 4605 etiket")], sources=["foto 4605", "opelbook power/cooling sistema-kondicionirovaniya"]),
        P("ac_receiver_drier", "Klima kurutucu (filtre-kurutucu)", "hvac", "Kondenserin sağ yanı", "Soğutucudaki nemi tutar, sıvı hattını filtreler.",
          "Konumu doğrulanmadı.", sources=["opelbook power/cooling sistema-kondicionirovaniya"]),
    ]
    # ---------------- cam suyu ----------------
    L += [
        P("washer_reservoir", "Cam suyu deposu ve dolum boynu", "body", "Sol ön köşe; dolum boynu genleşme kabının önünde, depo tamponun arkasında aşağıda",
          "Ön ve arka cam yıkama suyunu depolar.", sources=["foto 4604", F02, "opelbook main/care proverka-urovnya-zhidkosti-v-bachke-stekloomyvatelya", "opelbook img astra_0740"]),
        P("washer_cap", "Cam suyu kapağı (sarı)", "body", "Sol ön köşe", "Dolum boynunu kapatır.", sources=["foto 4604"]),
    ]
    # ---------------- fren ----------------
    L += [
        P("brake_servo", "Fren servosu (vakum takviyesi)", "brakes", "Sol arka, torpido duvarına bağlı, ana merkezin arkasında",
          "Emme manifoldu vakumuyla pedal kuvvetini artırır.", related=["brake_vacuum_hose", "brake_master_cylinder"],
          sources=["opelbook chassis/brake vakuumnyy-usilitel-tormozov"]),
        P("brake_vacuum_hose", "Servo vakum hortumu ve çek valf", "brakes", "Servodan emme manifolduna",
          "Servoya vakum taşır; çek valf vakumun geri kaçmasını önler.",
          related=["brake_servo"], sources=["opelbook chassis/brake obratnyy-klapan-vakuumnogo-usilitelya"]),
        P("brake_master_cylinder", "Fren ana merkezi", "brakes", "Servonun önünde", "Pedal kuvvetini iki devreli hidrolik basınca çevirir.",
          related=["brake_fluid_reservoir", "abs_unit"], sources=["opelbook chassis/brake glavnyy-cilindr-tormozov"]),
        P("brake_fluid_reservoir", "Fren hidroliği haznesi (Lucas)", "brakes", "Sol arka, torpidoya yakın, ana merkezin üstünde",
          "Fren hidroliğini depolar; kapaktaki seviye sensörü düşük seviyede ikaz lambasını yakar.",
          "Yarı saydam, 'Lucas' yazılı.",
          specs=[S("Sıvı", "DOT 4", False, "opelbook main/manual zhidkost-gidroprivoda-tormozov"),
                 S("Değişim", "2 yılda bir", False, "opelbook main/service kazhdye-2-goda")],
          history_tr=["2004–2014 arası servislerde fren hidroliği birçok kez değişti (servis kitabı)", "2024 muayenesinde fren boruları korozyon kusuru; tekrar muayeneden geçti"],
          related=["brake_master_cylinder", "brake_fluid_cap"], sources=["foto 4602", F02]),
        P("brake_fluid_cap", "Fren hidroliği kapağı ve seviye sensörü", "brakes", "Haznenin üstü", "Haznenin kapağı; seviye şalteri bağlantısı üstünde."),
        P("brake_fluid_label", "Haznenin yanındaki siyah etiket/kapak", "brakes", "Haznenin sağı", "Fotoğrafta haznenin yanındaki siyah plaka (içeriği okunamadı).", sources=["foto 4602"]),
        P("abs_unit", "ABS hidrolik ünitesi (valf bloğu + pompa + beyin)", "brakes", "Sol arka, röle/sigorta paneli braketinin altında",
          "Tekerlek kilitlenmesini önlemek için fren basıncını tekerlek başına ayarlar.",
          "Konum: opelbook söküm talimatına göre akü, akü tablası ve röle paneli sökülerek erişilir; görünür değil, yaklaşık yerleştirildi.",
          specs=[S("Sigorta", "Ef5 60 A", False, "fuseandrelay.com")],
          sources=["opelbook chassis/brake uzly-i-agregaty-anti-blokirovochnyh-abs"]),
    ]
    # ---------------- emiş ----------------
    L += [
        P("air_box", "Hava filtresi kutusu (alt gövde)", "intake", "Sağ ön, farın arkası",
          "Motora giden havayı süzen filtreyi taşır.", "Büyük, siyah, nervürlü (foto 4602/4603). Sağ far ampulüne erişimi daraltır.",
          related=["air_box_lid", "air_filter_element", "intake_duct"], sources=["foto 4602", "foto 4603", "opelbook power/fuel vozdushnyy-filtr"]),
        P("air_box_lid", "Hava filtresi kapağı", "intake", "Filtre kutusunun üstü", "Kapak; 4 yaylı mandalla kutuya tutturulur, çıkışına körük bağlıdır.",
          sources=["foto 4603", "opelbook power/fuel vozdushnyy-filtr-snyatie-i-ustanovka"]),
        P("air_filter_element", "Hava filtresi elemanı (panel)", "intake", "Filtre kutusunun içi", "Havadaki tozu tutar.",
          specs=[S("Değişim aralığı", "2 yıl / 30 000 km", True, "servis planı foto 4515–4517")],
          history_tr=["2007 (28 996 km) ve 2012 (54 618 km) servislerinde değişti"], sources=[F02]),
        P("air_intake_snorkel", "Emiş ağzı (ön hava girişi)", "intake", "Filtre kutusunun ön altı, sağ farın arkası", "Soğuk havayı önden alır.",
          sources=["foto 4602"]),
        P("intake_duct", "Körüklü emiş hortumu", "intake", "Filtre kutusundan rezonatöre, triger kapağının dışından arka sağa",
          "Filtrelenmiş havayı gaz kelebeğine taşır.", "Yaklaşık 8 cm çaplı siyah kauçuk hortum, enine bölümü körüklü (foto 4602, 4603). Çap fotoğraftan tahmin, ölçülmedi.", sources=["foto 4602", "foto 4603"]),
        P("intake_resonator", "Emiş rezonatör kutusu", "intake", "Arka sağ-orta, torpido duvarının önünde, motorun üstünde",
          "Emiş gürültüsünü azaltır.", sources=["foto 4602", "opelbook power/cooling radiator (rezonatör)"]),
        P("intake_elbow", "Gaz kelebeği dirseği", "intake", "Rezonatörün altında", "Havayı gaz kelebeği gövdesine indirir (Ajan B1 bağlantısı).",
          sources=["foto 4602"]),
    ]
    # ---------------- farlar ----------------
    for s in ("left", "right"):
        t = SIDE_TR[s]
        hist = []
        if s == "right":
            hist = ["22.01.2024 muayene: sağ kısa far camı matlaşmış (ciddi kusur)", "22.01.2024 muayene: sağ far yükseklik ayarı çalışmıyor",
                    "15.02.2024 tekrar muayene kusursuz: far onarılmış ya da değişmiş olmalı"]
        L += [
            P(f"headlamp_{s}", f"Far ünitesi ({t})", "lighting", f"Ön {t} köşe, dış camın arkası",
              "Kısa far (dış hazne), uzun far (iç hazne), park ve sinyal lambalarını taşır.",
              "Ampuller arkadan, saat yönünün tersine çevrilen tutucularla çıkar (opelbook).",
              specs=[S("Kısa far", "H7 55 W", True, "opelbook main/manual zamena-lamp + cararac.com"),
                     S("Uzun far", "H1 55 W", False, "yaygın Astra G bilgisi, doğrulanmadı"),
                     S("Park", "W5W", False, "Hella 1EG 007 640-311 ürün sayfası"), S("Sinyal", "PY21W", False, "Hella 1EG 007 640-311 ürün sayfası")],
              pn=[{"number": "1EG 007 640-311 (sol)", "brand": "Hella", "verified": False, "source": "arnoldclarkautoparts.com"}],
              history_tr=hist, related=[f"bulb_low_{s}", f"bulb_high_{s}", f"headlamp_motor_{s}"],
              sources=["opelbook main/manual zamena-lamp-v-avtomobile", "opelbook electrics/astra shema-11", F02]),
            P(f"headlamp_cap_low_{s}", f"Kısa far tutucu kapağı ({t})", "lighting", "Far gövdesinin arkası, dış", "Saat yönünün tersine çevrilerek çıkar; H7 ampul bunun içindedir.",
              sources=["opelbook main/manual zamena-lamp (9377–9379)"]),
            P(f"headlamp_cap_high_{s}", f"Uzun far tutucu kapağı ({t})", "lighting", "Far gövdesinin arkası, iç", "Saat yönünün tersine çevrilerek çıkar; H1 ampul bunun içindedir.",
              sources=["opelbook main/manual zamena-lamp (9380–9382)"]),
            P(f"bulb_low_{s}", f"Kısa far ampulü H7 ({t})", "lighting", "Far ünitesi, dış hazne",
              "Kısa huzmeyi üretir.", "Kullanıcı tarafından değiştirildi: Philips RacingVision GT200 (H7).",
              specs=[S("Tip", "H7, PX26d", True, "opelbook + cararac.com"), S("Güç", "55 W, 12 V", True, "cararac.com"),
                     S("Takılı ürün", "Philips RacingVision GT200", True, "kullanıcı")],
              symptoms_tr=["Tek taraf kısa far yanmıyor", "Ampul kararmış"],
              history_tr=["Far ampulü kullanıcı tarafından değiştirildi (Philips RacingVision GT200 H7)"],
              related=[f"headlamp_{s}", f"headlamp_cap_low_{s}"], sources=["kullanıcı", "opelbook main/manual zamena-lamp"]),
            P(f"bulb_high_{s}", f"Uzun far ampulü H1 ({t})", "lighting", "Far ünitesi, iç hazne", "Uzun huzmeyi üretir.",
              specs=[S("Tip", "H1, P14.5s", False, "doğrulanmadı"), S("Güç", "55 W, 12 V", False, "doğrulanmadı")]),
            P(f"bulb_side_{s}", f"Park lambası ampulü W5W ({t})", "lighting", "Far ünitesi, kısa far reflektörü yanında", "Park/konum ışığı.",
              specs=[S("Tip", "W5W, W2.1x9.5d, 5 W", False, "cararac.com / Hella")]),
            P(f"bulb_indicator_{s}", f"Ön sinyal ampulü PY21W ({t})", "lighting", "Far ünitesi, dış köşe", "Dönüş sinyali (turuncu).",
              specs=[S("Tip", "PY21W, BAU15s, 21 W", False, "cararac.com / Hella")]),
            P(f"bulb_holder_side_{s}", f"Park lambası duyu ({t})", "lighting", "Far arkası", "Saat yönünün tersine çevrilerek çıkar.", sources=["opelbook zamena-lamp (9384)"]),
            P(f"bulb_holder_indicator_{s}", f"Sinyal lambası duyu ({t})", "lighting", "Far arkası, dış köşe", "Saat yönünün tersine çevrilerek çıkar.", sources=["opelbook zamena-lamp (9386–9387)"]),
            P(f"headlamp_plug_low_{s}", f"Kısa far soketi ({t})", "lighting", "Kısa far tutucusunun arkası", "Ampule akım getirir; ampul değişiminde önce çıkarılır."),
            P(f"headlamp_plug_high_{s}", f"Uzun far soketi ({t})", "lighting", "Uzun far tutucusunun arkası", "Ampule akım getirir."),
            P(f"headlamp_motor_{s}", f"Far yükseklik ayar motoru ({t})", "lighting", "Far gövdesinin arka alt kısmı",
              "Kabindeki ayar düğmesine göre reflektörü eğerek huzme yüksekliğini ayarlar.",
              history_tr=(["2024 muayenesi: sağ far yükseklik ayarı düzgün çalışmıyordu (kusur), sonra giderildi"] if s == "right" else []),
              sources=["opelbook electrics/device regulirovka-puchka-sveta-far", F02]),
        ]
    # ---------------- şanzıman ----------------
    L += [
        P("transmission", "Otomatik şanzıman AF13 (Aisin AW 50-40LE)", "transmission", "Motorun solunda, akünün altında",
          "4 ileri otomatik şanzıman + diferansiyel; tork konvertörüyle motora bağlı.",
          "Fotoğraflarda görünmüyor; şekil yaklaşık. Seçici mil kolu üstte, ATF soğutucu boruları radyatörün sol tankına gider.",
          specs=[S("Tip", "AF13, 4 ileri", True, F02 + " §A"), S("ATF değişimi", "ağır kullanımda 4 yıl / 60 000 km", True, "servis planı (docs/02 §F)")],
          symptoms_tr=["Geç ya da sert vites geçişi", "Alt kısımda yağ terlemesi"],
          history_tr=["01/2014 (64 817 km): şanzıman yağı değişti", "22.01.2024 muayene: şanzımanda yağ terlemesi (hafif kusur)"],
          related=["selector_lever", "selector_cable", "radiator", "atf_dipstick"], sources=[F02, "opelbook main/manual avtomaticheskaya-korobka-peredach"]),
        P("transmission_mount", "Şanzıman takozu (sol)", "transmission", "Şanzımanın sol ucu üstü, sol şasi kolunun üstünde", "Güç aktarma grubunu gövdeye bağlar.",
          sources=["opelbook power/engine-1 opory-silovogo-agregata"]),
        P("selector_lever", "Şanzıman seçici mil kolu", "transmission", "Şanzımanın üstü, arka",
          "Vites kolu konumunu (P-R-N-D-3-2-1) şanzımanın valf gövdesine iletir. Pivot = seçici mil (X ekseni).",
          related=["selector_cable", "selector_cable_bush"], sources=["docs/05 §5"]),
        P("selector_cable", "Vites seçici kablosu", "transmission", "Seçici kolundan torpido duvarından geçerek orta konsoldaki vites koluna",
          "Kabindeki vites kolunun hareketini şanzımana taşır.",
          specs=[S("Vites konumları", "P-R-N-D-3-2-1", True, "foto 4598/4599")],
          related=["selector_lever", "selector_cable_bush"], sources=["foto 4598", F02]),
        P("selector_cable_bush", "Seçici kablo ucu burcu", "transmission", "Kablo ucu gözü ile seçici kol pimi arası",
          "Kablo ucunu kol pimine boşluksuz bağlar; eskiyince vites konumu kayar, gösterge ile gerçek vites uyuşmaz.",
          symptoms_tr=["Vites kolu boşluklu", "P'de anahtar çıkmıyor / gösterge yanlış vites"],
          history_tr=["Kullanıcı burcu değiştirdi (2024 sonrası, Romanya)"], related=["selector_cable", "selector_lever"], sources=[F02, "kullanıcı"]),
        P("atf_dipstick", "ATF (şanzıman yağı) çubuğu", "transmission", "Akünün arka-iç köşesi yanında",
          "Şanzıman yağı seviyesini kontrol etmek ve doldurmak için.", "Konum ve renk doğrulanmadı.", sources=["doğrulanmadı"]),
        P("atf_dipstick_tube", "ATF çubuğu borusu", "transmission", "Şanzıman üstünden yukarı", "Çubuk kılavuzu ve dolum yolu.", sources=["doğrulanmadı"]),
    ]
    # driveshaft_left/right kayıtları data/parts/chassis.json'a taşındı (Ajan B3)
    return L


def write(root):
    p = os.path.join(root, "data", "parts", "bay.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    data = parts()
    json.dump(data, open(p, "w"), indent=1, ensure_ascii=False)
    print("PARTS", p, len(data))
    return data


if __name__ == "__main__":
    write(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
