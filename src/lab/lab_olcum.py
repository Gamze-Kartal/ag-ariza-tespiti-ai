#!/usr/bin/env python3
"""
lab_olcum.py - Laboratuvar icin olcum betigi (istemcide calisir)

Her olcumde 4 seyi olcer ve bir CSV satiri yazar:
  1) Ag gecidi  : Yonlendirme tablosundaki GERCEK ag gecidine ping
  2) Internet   : 8.8.8.8'e ping (gecikme, jitter, kayip, hata)
  3) DNS        : web.lab adini lab DNS sunucusuna sorar
  4) Web        : Sunucunun 80. portuna TCP baglantisi + HTTP istegi

Kullanim:
  python3 lab_olcum.py --etiket normal --tekrar 5
"""

import argparse
import csv
import os
import re
import socket
import subprocess
import time
import http.client
from datetime import datetime

import dns.resolver  # dnspython paketi

# ---------------- Laboratuvar ayarlari ----------------
SUNUCU_IP = "192.168.50.10"   # web + DNS sunucusu
DNS_IP = "192.168.50.10"
ALAN_ADI = "web.lab"
DIS_IP = "8.8.8.8"             # internet testi
WEB_PORT = 80
ZAMAN_ASIMI = 3.0             # saniye (TCP ve HTTP icin)

SUTUNLAR = [
    "zaman", "etiket", "gw_ip",
    "gw_ping_ok", "gw_rtt_ms", "gw_loss_pct",
    "ext_ping_ok", "ext_rtt_avg", "ext_rtt_std", "ext_loss_pct", "ext_hata",
    "dns_ok", "dns_ms",
    "tcp_sonuc", "tcp_ms",
    "http_kodu", "http_ms",
]


# ---------------- 1) Ag gecidini tablodan oku ----------------
def ag_gecidini_bul():
    """'ip route show default' ciktisindan 'default via X' adresini okur.
    (BULGU 5: ag gecidi sabit yazilirsa gateway_error gizleniyordu.)"""
    try:
        cikti = subprocess.run(["ip", "route", "show", "default"],
                               capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    eslesme = re.search(r"default via (\S+)", cikti)
    return eslesme.group(1) if eslesme else None


# ---------------- 2) Ping ----------------
def ping(hedef, adet):
    """Linux ping calistirir. Donus: (basarili_mi, ort_ms, std_ms, kayip_yuzde, hata_sayisi)"""
    if hedef is None:
        return 0, -1.0, -1.0, 100.0, adet
    komut = ["ping", "-c", str(adet), "-i", "0.2", "-W", "1", hedef]
    try:
        cikti = subprocess.run(komut, capture_output=True, text=True,
                               timeout=adet * 1.5 + 5).stdout
    except subprocess.TimeoutExpired:
        return 0, -1.0, -1.0, 100.0, adet

    # "10 packets transmitted, 7 received, +3 errors, 30% packet loss"
    kayip = 100.0
    m = re.search(r"([\d.]+)% packet loss", cikti)
    if m:
        kayip = float(m.group(1))
    hata = 0
    m = re.search(r"\+(\d+) errors", cikti)
    if m:
        hata = int(m.group(1))

    # "rtt min/avg/max/mdev = 1.3/1.6/1.9/0.2 ms"
    ort, std = -1.0, -1.0
    m = re.search(r"= ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms", cikti)
    if m:
        ort, std = float(m.group(2)), float(m.group(4))

    basarili = 1 if kayip < 100.0 else 0
    return basarili, ort, std, kayip, hata


# ---------------- 3) DNS ----------------
def dns_sorgula():
    """web.lab adini lab DNS sunucusuna sorar. Donus: (dns_ok, sure_ms)"""
    cozucu = dns.resolver.Resolver(configure=False)
    cozucu.nameservers = [DNS_IP]
    cozucu.lifetime = 2.0
    baslangic = time.perf_counter()
    try:
        cozucu.resolve(ALAN_ADI, "A")
        return 1, round((time.perf_counter() - baslangic) * 1000, 2)
    except Exception:
        return 0, -1.0


# ---------------- 4a) TCP ----------------
def tcp_dene():
    """80. porta TCP baglantisi dener.
    tcp_sonuc: 0 = basarili, 1 = reddedildi (RST), 2 = zaman asimi (DROP), 3 = diger
    (BULGU 1: service_down ile firewall_block'u bu ayirir.)"""
    baslangic = time.perf_counter()
    try:
        baglanti = socket.create_connection((SUNUCU_IP, WEB_PORT), timeout=ZAMAN_ASIMI)
        baglanti.close()
        sonuc = 0
    except ConnectionRefusedError:
        sonuc = 1
    except socket.timeout:
        sonuc = 2
    except OSError:
        sonuc = 3
    return sonuc, round((time.perf_counter() - baslangic) * 1000, 2)


# ---------------- 4b) HTTP ----------------
def http_dene():
    """Ana sayfayi ister. Donus: (http_kodu, sure_ms). Cevap yoksa kod 0.
    (BULGU 2: app_error'u normalden sadece HTTP kodu ayirir.)"""
    baslangic = time.perf_counter()
    try:
        baglanti = http.client.HTTPConnection(SUNUCU_IP, WEB_PORT, timeout=ZAMAN_ASIMI)
        baglanti.request("GET", "/")
        kod = baglanti.getresponse().status
        baglanti.close()
        return kod, round((time.perf_counter() - baslangic) * 1000, 2)
    except Exception:
        return 0, -1.0


# ---------------- Bir olcum ----------------
def bir_olcum(etiket, ping_adet):
    gw_ip = ag_gecidini_bul()
    gw_ok, gw_rtt, _, gw_kayip, _ = ping(gw_ip, 3)
    ext_ok, ext_ort, ext_std, ext_kayip, ext_hata = ping(DIS_IP, ping_adet)
    dns_ok, dns_ms = dns_sorgula()
    tcp_sonuc, tcp_ms = tcp_dene()
    http_kodu, http_ms = http_dene()
    return {
        "zaman": datetime.now().isoformat(timespec="seconds"),
        "etiket": etiket, "gw_ip": gw_ip or "yok",
        "gw_ping_ok": gw_ok, "gw_rtt_ms": gw_rtt, "gw_loss_pct": gw_kayip,
        "ext_ping_ok": ext_ok, "ext_rtt_avg": ext_ort, "ext_rtt_std": ext_std,
        "ext_loss_pct": ext_kayip, "ext_hata": ext_hata,
        "dns_ok": dns_ok, "dns_ms": dns_ms,
        "tcp_sonuc": tcp_sonuc, "tcp_ms": tcp_ms,
        "http_kodu": http_kodu, "http_ms": http_ms,
    }


def main():
    ap = argparse.ArgumentParser(description="Laboratuvar olcum betigi")
    ap.add_argument("--etiket", required=True, help="Sinif adi, or. normal, dns_error")
    ap.add_argument("--tekrar", type=int, default=1, help="Kac olcum alinacak")
    ap.add_argument("--ping-adet", type=int, default=20, help="Internete kac ping (BULGU 4)")
    ap.add_argument("--bekle", type=float, default=1.0, help="Olcumler arasi bekleme (sn)")
    ap.add_argument("--dosya", default=os.path.expanduser("~/veri/lab_veri.csv"))
    a = ap.parse_args()

    os.makedirs(os.path.dirname(a.dosya), exist_ok=True)
    yeni_dosya = not os.path.exists(a.dosya)

    with open(a.dosya, "a", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=SUTUNLAR)
        if yeni_dosya:
            yazici.writeheader()
        for i in range(1, a.tekrar + 1):
            s = bir_olcum(a.etiket, a.ping_adet)
            yazici.writerow(s)
            f.flush()
            print(f"[{i}/{a.tekrar}] {a.etiket:14s} gw={s['gw_ip']}:{s['gw_ping_ok']} "
                  f"ext={s['ext_rtt_avg']}ms std={s['ext_rtt_std']} kayip=%{s['ext_loss_pct']} "
                  f"hata={s['ext_hata']} dns={s['dns_ok']} tcp={s['tcp_sonuc']}({s['tcp_ms']}ms) "
                  f"http={s['http_kodu']}")
            if i < a.tekrar:
                time.sleep(a.bekle)


if __name__ == "__main__":
    main()
