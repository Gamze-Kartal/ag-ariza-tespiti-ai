#!/bin/bash
# topla.sh - Laboratuvarda otomatik veri toplama (istemcide calisir)
# Kullanim: ./topla.sh <sinif_basina_olcum> <blok_boyu> <cikti.csv>
# Ornek   : ./topla.sh 200 10 ~/veri/egitim.csv
#
# Yontem (bloklu rastgele siralama):
#   Her turda 8 sinifin sirasi KARISTIRILIR. Her sinif icin:
#   ariza ac -> 3 sn bekle -> 1 isinma olcumu (atilir) -> <blok_boyu> olcum -> ariza kapat
#   Sinif basina <sinif_basina_olcum> olcume ulasilinca biter.

N=${1:-200}
BLOK=${2:-10}
CIKTI=${3:-$HOME/veri/lab_veri.csv}
OLCUM="python3 $HOME/lab_olcum.py"
SINIFLAR=(normal dns_error service_down firewall_block app_error congestion packet_loss gateway_error)

# Hangi ariza hangi makinede?
makine() {
  case "$1" in
    dns_error|service_down|firewall_block|app_error) echo 192.168.50.10 ;;
    congestion|packet_loss) echo 192.168.50.1 ;;
    gateway_error) echo yerel ;;
    *) echo yok ;;
  esac
}

# Arizayi ac/kapat (islem, tur)
ariza() {
  local h
  h=$(makine "$2")
  case "$h" in
    yok)   return 0 ;;
    yerel) sudo -n ariza "$1" "$2" ;;
    *)     ssh -o ConnectTimeout=5 -o BatchMode=yes "gamze@$h" sudo -n ariza "$1" "$2" ;;
  esac
}

# BEKCI: Internet yoksa (ornegin hotspot kapandiysa) gelene kadar bekle
internet_bekle() {
  until ping -c 3 -W 2 -q 8.8.8.8 >/dev/null 2>&1; do
    echo ">>> $(date +%H:%M) internet yok, 30 sn sonra tekrar denenecek..."
    sleep 30
  done
}

# Butun arizalari kapat (baslangicta ve cikarken)
temizlik() {
  for t in "${SINIFLAR[@]}"; do ariza kapat "$t" >/dev/null 2>&1 || true; done
}
trap 'echo; echo ">>> Durduruldu, arizalar kapatiliyor..."; temizlik; exit 1' INT TERM

echo ">>> Baslangic temizligi"; temizlik
mkdir -p "$(dirname "$CIKTI")"
TUR_SAYISI=$(( (N + BLOK - 1) / BLOK ))
BASLA=$(date +%s)

for (( tur=1; tur<=TUR_SAYISI; tur++ )); do
  kalan=$(( N - (tur-1)*BLOK ))
  adet=$(( kalan < BLOK ? kalan : BLOK ))
  sira=$(printf "%s\n" "${SINIFLAR[@]}" | shuf)
  echo "===== Tur $tur/$TUR_SAYISI  (sira: $(echo $sira)) ====="
  for s in $sira; do
    internet_bekle
    ariza ac "$s" || { echo "!!! $s acilamadi, atlaniyor"; continue; }
    sleep 3
    $OLCUM --etiket "$s" --tekrar 1 --dosya /dev/null > /dev/null 2>&1   # isinma olcumu
    $OLCUM --etiket "$s" --tekrar "$adet" --dosya "$CIKTI"
    ariza kapat "$s" || echo "!!! $s kapatilamadi"
    sleep 3
    ping -c 3 -W 2 -q 8.8.8.8 >/dev/null 2>&1 || echo "!!! UYARI: $s blogu sonunda internet yoktu, bu blok supheli ($(date -u +%H:%M) UTC)"
  done
  gecen=$(( $(date +%s) - BASLA ))
  echo ">>> Gecen sure: $((gecen/60)) dk"
done

temizlik
echo ">>> BITTI. Dosya: $CIKTI  ($(( $(wc -l < "$CIKTI") - 1 )) satir)"
