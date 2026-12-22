import csv, sys
from collections import Counter
giris = sys.argv[1] if len(sys.argv) > 1 else "/home/gamze/veri/egitim.csv"
cikis = sys.argv[2] if len(sys.argv) > 2 else "/home/gamze/veri/egitim_temiz.csv"

satirlar = list(csv.DictReader(open(giris)))
alanlar = list(satirlar[0].keys())

# 1) Kesinti belirtisi: gateway_error DISINDA internete %100 kayip
kesik = [r["zaman"] for r in satirlar
         if float(r["ext_loss_pct"]) == 100.0 and r["etiket"] != "gateway_error"]
bas, son = min(kesik), max(kesik)
print(f"Kesinti penceresi (UTC): {bas}  ->  {son}   ({len(kesik)} belirti satiri)")

# 2) Pencere icindeki TUM satirlari (her sinif) cikar
temiz = [r for r in satirlar if not (bas <= r["zaman"] <= son)]
atilan = len(satirlar) - len(temiz)

with open(cikis, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=alanlar)
    w.writeheader()
    w.writerows(temiz)

# 3) Kontrol: pencere disinda kalan supheli satir var mi?
supheli = sum(1 for r in temiz
              if float(r["ext_loss_pct"]) == 100.0 and r["etiket"] != "gateway_error")
print(f"Toplam {len(satirlar)}, atilan {atilan}, kalan {len(temiz)}, pencere disi supheli: {supheli}")
print("Sinif basina kalan:", dict(sorted(Counter(r['etiket'] for r in temiz).items())))
print("Yazildi:", cikis)
