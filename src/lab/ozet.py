import csv, sys, statistics as st
from collections import defaultdict, Counter
dosya = sys.argv[1] if len(sys.argv) > 1 else "/home/gamze/veri/egitim.csv"
g = defaultdict(list)
for r in csv.DictReader(open(dosya)):
    g[r["etiket"]].append(r)
ort = lambda rs, k: st.mean(float(r[k]) for r in rs)
print(f"{'sinif':15s}{'n':>4s}{'gw_ok':>7s}{'gw_ms':>8s}{'ext_ms':>8s}{'jitter':>8s}{'kayip%':>8s}{'dns_ok':>8s}  tcp_sonuc     http_kodu")
for s in sorted(g):
    rs = g[s]
    tcp = dict(Counter(r["tcp_sonuc"] for r in rs))
    http = dict(Counter(r["http_kodu"] for r in rs))
    print(f"{s:15s}{len(rs):4d}{ort(rs,'gw_ping_ok'):7.2f}{ort(rs,'gw_rtt_ms'):8.1f}"
          f"{ort(rs,'ext_rtt_avg'):8.1f}{ort(rs,'ext_rtt_std'):8.1f}{ort(rs,'ext_loss_pct'):8.1f}"
          f"{ort(rs,'dns_ok'):8.2f}  {str(tcp):13s} {http}")
