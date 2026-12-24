#!/usr/bin/env python3
# egit.py: Canlı simülasyonda kullanılacak modelleri eğitir ve kaydeder.
# (Windows'taki model_egitimi.ipynb defterinin kısa hâli; aynı veri, aynı ayarlar.)
import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import f1_score

VERI = os.path.expanduser("~/veri")
MODEL_KLASORU = os.path.expanduser("~/modeller")

# 1) Veriyi oku: iki eğitim günü birleşik, test ayrı gün
egitim = pd.concat([pd.read_csv(f"{VERI}/egitim_temiz.csv"),
                    pd.read_csv(f"{VERI}/egitim2.csv")], ignore_index=True)
test = pd.read_csv(f"{VERI}/test.csv")

ozellikler = [s for s in egitim.columns if s not in ["zaman", "etiket", "gw_ip"]]
X, y = egitim[ozellikler], egitim["etiket"]
print(f"Eğitim: {len(X)} satır, {len(ozellikler)} özellik | Test: {len(test)} satır")

# 2) Modelleri eğit (dünkü ayarlarla)
modeller = {
    "random_forest": RandomForestClassifier(n_estimators=200, random_state=42),
    "karar_agaci":   DecisionTreeClassifier(max_depth=7, random_state=42),
}
os.makedirs(MODEL_KLASORU, exist_ok=True)

for ad, model in modeller.items():
    model.fit(X, y)
    # 3) Hızlı kontrol: ayrı gün testinde macro F1 dünküyle aynı mı?
    f1 = f1_score(test["etiket"], model.predict(test[ozellikler]), average="macro")
    # 4) Modeli ve beklediği sütun sırasını birlikte kaydet
    dosya = f"{MODEL_KLASORU}/{ad}.joblib"
    joblib.dump({"model": model, "ozellikler": ozellikler}, dosya)
    print(f"{ad:14s} test macro F1 = {f1:.3f}  -> kaydedildi: {dosya}")
