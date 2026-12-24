#!/usr/bin/env python3
# canli.py: Ağı sürekli ölçer ve her ölçümde modelle anlık teşhis koyar.
import os
import time
from datetime import datetime

import joblib
import pandas as pd

import lab_olcum   # kendi ölçüm kodumuz: bir_olcum() fonksiyonunu tekrar kullanıyoruz

# 1) Kaydedilmiş modeli yükle (egit.py'nin ürettiği dosya)
paket = joblib.load(os.path.expanduser("~/modeller/random_forest.joblib"))
model = paket["model"]
ozellikler = paket["ozellikler"]
print("Model yüklendi. Sınıflar:", ", ".join(model.classes_))
print("Durdurmak için Ctrl+C\n")

sayac = 0
try:
    while True:                                   # sonsuz döngü
        sayac += 1

        # 2) ÖLÇ: tek bir ölçüm al (etiketi bilmiyoruz, "?" yazıyoruz)
        olcum = lab_olcum.bir_olcum("?", 20)

        # 3) TEŞHİS ET: ölçümü modelin beklediği tabloya çevir ve sor
        satir = pd.DataFrame([olcum])[ozellikler]
        tahmin = model.predict(satir)[0]
        guven = model.predict_proba(satir)[0].max() * 100

        # 4) GÖSTER
        saat = datetime.now().strftime("%H:%M:%S")
        print(f"[{sayac:3d}] {saat}  gw={olcum['gw_rtt_ms']:6.1f}ms  "
              f"kayip=%{olcum['ext_loss_pct']:<4.0f} dns={olcum['dns_ok']}  "
              f"tcp={olcum['tcp_sonuc']}  http={olcum['http_kodu']:3d}  "
              f"==>  TEŞHİS: {tahmin:14s} (güven %{guven:.0f})")
except KeyboardInterrupt:                         # Ctrl+C'ye basılınca
    print("\nDurduruldu.")
