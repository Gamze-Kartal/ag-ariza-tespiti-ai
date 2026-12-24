#!/usr/bin/env python3
# simulasyon.py: Senaryoya göre arızaları otomatik açıp kapatır,
# ağı sürekli ölçer, modelle canlı teşhis koyar ve başarıyı puanlar.
import csv
import os
import subprocess
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import joblib
import pandas as pd

import lab_olcum

# ---------------- Ayarlar ----------------
# Senaryo: (arıza türü, kaç saniye sürecek). Sırayı ve süreleri istediğin gibi değiştirebilirsin.
SENARYO = [
    ("normal", 20),
    ("dns_error", 30),      ("normal", 20),
    ("congestion", 30),     ("normal", 20),
    ("service_down", 30),   ("normal", 20),
    ("firewall_block", 30), ("normal", 20),
    ("app_error", 30),      ("normal", 20),
    ("packet_loss", 30),    ("normal", 20),
    ("gateway_error", 30),  ("normal", 20),
]
GUVEN_ESIGI = 70          # bunun altındaki teşhislere "emin değil" diyeceğiz
TR = ZoneInfo("Europe/Istanbul")   # sanal makine saati UTC; ekranda Türkiye saati göstereceğiz
KAYIT_KLASORU = os.path.expanduser("~/sim")

# Hangi arıza hangi makinede açılır? (topla.sh'taki tablonun aynısı)
MAKINE = {
    "dns_error": "192.168.50.10", "service_down": "192.168.50.10",
    "firewall_block": "192.168.50.10", "app_error": "192.168.50.10",
    "congestion": "192.168.50.1", "packet_loss": "192.168.50.1",
    "gateway_error": "yerel",
}


def ariza(islem, tur):
    """Arızayı aç ya da kapat. islem: 'ac' veya 'kapat'. Başarılıysa True döner."""
    hedef = MAKINE.get(tur)
    if hedef is None:                       # normal: açılacak arıza yok
        return True
    if hedef == "yerel":
        komut = ["sudo", "-n", "ariza", islem, tur]
    else:
        komut = ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes",
                 f"gamze@{hedef}", "sudo", "-n", "ariza", islem, tur]
    return subprocess.run(komut, capture_output=True).returncode == 0


def tum_arizalari_kapat():
    for tur in MAKINE:
        ariza("kapat", tur)


def saat():
    return datetime.now(TR).strftime("%H:%M:%S")


# ---------------- Hazırlık ----------------
paket = joblib.load(os.path.expanduser("~/modeller/random_forest.joblib"))
model, ozellikler = paket["model"], paket["ozellikler"]

os.makedirs(KAYIT_KLASORU, exist_ok=True)
kayit_dosyasi = f"{KAYIT_KLASORU}/sim_{datetime.now(TR):%Y%m%d_%H%M}.csv"
kayitlar = []          # her ölçümün sonucu
atlanan = 0            # ⭐ internet yokken puanlanmayan ölçüm sayısı
gecikmeler = []        # her arızanın tespit gecikmesi

toplam_sure = sum(s for _, s in SENARYO)
print(f"Senaryo: {len(SENARYO)} aşama, yaklaşık {toplam_sure // 60} dk {toplam_sure % 60} sn")
print("Başlangıç temizliği (açık kalmış arıza varsa kapatılıyor)...")
tum_arizalari_kapat()
print("Isınma ölçümü (sonucu atılıyor)...")
lab_olcum.bir_olcum("?", 20)
print("Durdurmak için Ctrl+C (arızalar otomatik kapatılır)\n")

# ---------------- Ana döngü ----------------
try:
    for asama_no, (gercek, sure) in enumerate(SENARYO, start=1):
        print(f"===== Aşama {asama_no}/{len(SENARYO)}: {gercek.upper()} ({sure} sn) =====")
        if not ariza("ac", gercek):
            print(f"!!! {gercek} açılamadı, aşama atlanıyor")
            continue
        asama_basi = time.time()
        tespit_edildi = False

        while time.time() - asama_basi < sure:
            # ÖLÇ
            olcum = lab_olcum.bir_olcum(gercek, 20)
            gecen = time.time() - asama_basi

            # ⭐ BEKÇİ: Ağ geçidi cevap veriyor ama internete HİÇ ping gitmiyorsa
            # sorun laboratuvarın dışında (hotspot/Wi-Fi). Modelin bilmediği bir durum,
            # bu yüzden bu ölçümü puanlamıyoruz.
            if olcum["gw_ping_ok"] == 1 and olcum["ext_loss_pct"] == 100:
                atlanan += 1
                print(f"  {saat()}  +{gecen:4.0f}s  ⚠️  İNTERNET YOK (sorun lab dışında), ölçüm puanlanmadı")
                continue

            # TEŞHİS ET
            satir = pd.DataFrame([olcum])[ozellikler]
            tahmin = model.predict(satir)[0]
            guven = model.predict_proba(satir)[0].max() * 100
            dogru = (tahmin == gercek)

            # Tespit gecikmesi: arıza açıldıktan sonra İLK doğru teşhise kadar geçen süre
            if dogru and not tespit_edildi and gercek != "normal":
                tespit_edildi = True
                gecikmeler.append((gercek, round(gecen, 1)))

            # GÖSTER
            isaret = "✅" if dogru else "❌"
            not_ = "  (emin değil)" if guven < GUVEN_ESIGI else ""
            print(f"  {saat()}  +{gecen:4.0f}s  gerçek={gercek:14s} teşhis={tahmin:14s} "
                  f"%{guven:3.0f} {isaret}{not_}")

            kayitlar.append({"zaman": saat(), "asama": asama_no, "gercek": gercek,
                             "tahmin": tahmin, "guven": round(guven, 1),
                             "dogru": int(dogru), "asama_saniye": round(gecen, 1)})

        if gercek != "normal" and not tespit_edildi:
            gecikmeler.append((gercek, None))       # hiç tespit edilemedi
        ariza("kapat", gercek)

except KeyboardInterrupt:
    print("\n>>> Durduruldu.")
finally:
    # Program nasıl biterse bitsin (normal, Ctrl+C ya da hata) arızaları kapat
    print(">>> Arızalar kapatılıyor...")
    tum_arizalari_kapat()

# ---------------- Sonuç ----------------
if kayitlar:
    with open(kayit_dosyasi, "w", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=kayitlar[0].keys())
        yazici.writeheader()
        yazici.writerows(kayitlar)

    dogru_sayisi = sum(k["dogru"] for k in kayitlar)
    print("\n================ SONUÇ ================")
    print(f"Doğruluk: {dogru_sayisi}/{len(kayitlar)} ölçüm "
          f"(%{100 * dogru_sayisi / len(kayitlar):.1f})")
    if atlanan:
        print(f"⚠️  İnternet yokken puanlanmayan ölçüm: {atlanan}")
    print("Tespit gecikmeleri (arıza açıldıktan sonra ilk doğru teşhis):")
    for tur, sn in gecikmeler:
        print(f"  {tur:14s} {'TESPİT EDİLEMEDİ' if sn is None else f'{sn} sn'}")
    print(f"Kayıt: {kayit_dosyasi}")
