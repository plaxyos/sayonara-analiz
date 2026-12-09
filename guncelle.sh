#!/usr/bin/env bash
# posts.json dosyasını kanaldaki en yeni gönderilerle günceller.
# GitHub'daki iş bunu her 30 dakikada bir çalıştırır.
# Kanalın önizleme sayfası kapalı olduğu için gönderiler numara numara kontrol edilir.
set -u
KANAL="${KANAL:-SayonaraAnaliz}"
ADET=5      # kaç gönderi gösterilecek
BOSLUK=40   # en son gönderiden sonra art arda bu kadar boş numara görülünce arama biter

# 0: gönderi var, 1: yok ya da silinmiş, 2: Telegram'a ulaşılamadı
durum() {
  local r
  r=$(curl -s --max-time 15 -A "Mozilla/5.0" "https://t.me/$KANAL/$1?embed=1") || return 2
  case "$r" in
    *tgme_widget_message_error*) return 1 ;;
    *tgme_widget_message_author*) return 0 ;;
    *) return 2 ;;
  esac
}
vazgec() { echo "Telegram'a ulaşılamadı; posts.json değiştirilmedi."; exit 0; }

eski=$(tr -d ' \n\r\t' < posts.json 2>/dev/null | grep -o '"posts":\[[0-9,]*\]' | grep -o '[0-9][0-9]*' || true)
en_buyuk=$(printf '%s\n' $eski 0 | sort -n | tail -1)

# 1) En büyük bilinen numaradan yukarı doğru yeni gönderileri ara
yeni=""; n=$en_buyuk; bos=0
while [ "$bos" -lt "$BOSLUK" ]; do
  n=$((n + 1))
  durum "$n"; d=$?
  [ "$d" -eq 2 ] && vazgec
  if [ "$d" -eq 0 ]; then yeni="$yeni $n"; bos=0; else bos=$((bos + 1)); fi
done

# 2) Adaylardan büyükten küçüğe, hâlâ duranları seç
secilen=""; say=0
for n in $(printf '%s\n' $yeni $eski | sort -rnu); do
  [ "$say" -ge "$ADET" ] && break
  durum "$n"; d=$?
  [ "$d" -eq 2 ] && vazgec
  [ "$d" -eq 0 ] && { secilen="$secilen $n"; say=$((say + 1)); }
done

# 3) Eksik kaldıysa (silinen gönderi vb.) aşağı doğru tamamla
alt=$(printf '%s\n' $secilen | sort -n | head -1)
[ -z "$alt" ] && alt=$((en_buyuk + 1))
n=$((alt - 1)); adim=0
while [ "$say" -lt "$ADET" ] && [ "$n" -ge 1 ] && [ "$adim" -lt 100 ]; do
  durum "$n"; d=$?
  [ "$d" -eq 2 ] && vazgec
  [ "$d" -eq 0 ] && { secilen="$secilen $n"; say=$((say + 1)); }
  n=$((n - 1)); adim=$((adim + 1))
done

if [ -z "$secilen" ]; then echo "Gönderi bulunamadı; posts.json değiştirilmedi."; exit 0; fi
liste=$(printf '%s\n' $secilen | sort -rn | paste -sd, -)
printf '{"channel":"%s","posts":[%s]}\n' "$KANAL" "$liste" > posts.json
echo "Gösterilecek gönderiler: $liste"
