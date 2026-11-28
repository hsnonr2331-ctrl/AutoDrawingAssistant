#!/data/data/com.termux/files/usr/bin/bash
# AutoDrawingAssistant - tekrar deneyebilen kurulum sihirbazi

APP="$HOME/AutoDrawingAssistant"
REPO="https://raw.githubusercontent.com/hsnonr2331-ctrl/AutoDrawingAssistant/main"

duraklat() {
    echo
    read -r -p "Devam etmek icin Enter'a bas..."
}

paket_kur() {
    while true; do
        echo
        echo "Paket listesi guncelleniyor..."
        if pkg update -y && pkg install -y python android-tools curl; then
            break
        fi
        echo
        echo "Paket kurulumu basarisiz. Internetini kontrol et."
        read -r -p "Ayni adimi tekrar deneyeyim mi? (E/h): " cevap
        case "$cevap" in h|H) return 1 ;; esac
    done

    while ! python -c "from PIL import Image" >/dev/null 2>&1; do
        echo
        echo "Pillow kutuphanesi kuruluyor..."
        if pkg install -y python-pillow; then
            continue
        fi
        echo "Termux paketi bulunamadi, pip ile deneniyor..."
        if pkg install -y clang libjpeg-turbo libpng freetype && pip install pillow; then
            continue
        fi
        echo "Pillow kurulumu basarisiz."
        read -r -p "Pillow kurulumunu tekrar deneyeyim mi? (E/h): " cevap
        case "$cevap" in h|H) return 1 ;; esac
    done
    return 0
}

dosyalari_indir() {
    mkdir -p "$APP"
    while true; do
        echo
        echo "Cizim programi indiriliyor..."
        if curl --connect-timeout 15 --max-time 180 -fL "$REPO/auto_drawing_web.py" -o "$APP/auto_drawing_web.py" &&
           [ -s "$APP/auto_drawing_web.py" ]; then
            break
        fi
        echo "Dosya indirilemedi. Internetini ve GitHub deposunu kontrol et."
        read -r -p "Indirmeyi tekrar deneyeyim mi? (E/h): " cevap
        case "$cevap" in h|H) return 1 ;; esac
    done

    curl -fL "$REPO/start.sh" -o "$APP/start.sh" || {
        echo "start.sh indirilemedi."
        while ! curl -fL "$REPO/start.sh" -o "$APP/start.sh"; do
            read -r -p "start.sh indirmeyi tekrar deneyeyim mi? (E/h): " cevap
            case "$cevap" in h|H) return 1 ;; esac
        done
    }
    chmod +x "$APP/start.sh"
    return 0
}

adb_hazirla() {
    while ! adb start-server >/dev/null 2>&1; do
        echo "ADB baslatilamadi."
        read -r -p "Tekrar deneyeyim mi? (E/h): " cevap
        case "$cevap" in h|H) return 1 ;; esac
    done
    return 0
}

eslestir() {
    echo
    echo "Telefonda: Ayarlar > Gelistirici secenekleri > Kablosuz hata ayiklama"
    echo "'Cihaz eslestir' ekranini ac."
    while true; do
        echo
        read -r -p "Eslestirme IP adresi: " PAIR_IP
        read -r -p "Eslestirme portu: " PAIR_PORT
        read -r -p "6 haneli eslestirme kodu: " PAIR_CODE

        if [ -z "$PAIR_IP" ] || [ -z "$PAIR_PORT" ] || [ -z "$PAIR_CODE" ]; then
            echo "Bilgiler bos birakilamaz. Tekrar gir."
            continue
        fi

        echo
        echo "ADB eslestirmesi deneniyor..."
        if adb pair "${PAIR_IP}:${PAIR_PORT}" "$PAIR_CODE"; then
            echo "Eslestirme basarili."
            return 0
        fi

        echo
        echo "Eslestirme basarisiz. Yalnizca eslestirme bilgilerini yeniden gir."
        echo "Not: Esleme kodu degistiyse telefondan yeni kod al."
    done
}

baglan() {
    echo
    echo "Simdi Kablosuz hata ayiklama ana ekranina don."
    while true; do
        read -r -p "Baglanti IP adresi: " CONNECT_IP
        read -r -p "Baglanti portu: " CONNECT_PORT

        if [ -z "$CONNECT_IP" ] || [ -z "$CONNECT_PORT" ]; then
            echo "IP ve port bos birakilamaz."
            continue
        fi

        echo
        echo "ADB baglantisi deneniyor..."
        adb disconnect "${CONNECT_IP}:${CONNECT_PORT}" >/dev/null 2>&1 || true
        if adb connect "${CONNECT_IP}:${CONNECT_PORT}" >/dev/null 2>&1 &&
           adb devices | grep -F "${CONNECT_IP}:${CONNECT_PORT}" | grep -q '[[:space:]]device$'; then
            printf '%s\n' "${CONNECT_IP}:${CONNECT_PORT}" > "$APP/device.txt"
            echo "Cihaz baglandi."
            return 0
        fi

        echo
        echo "Baglanti basarisiz."
        echo "Telefonda Kablosuz hata ayiklama acik mi? IP ve portu kontrol et."
        echo "Yalnizca baglanti IP ve portunu yeniden girebilirsin."
    done
}

echo "======================================"
echo "       AUTO DRAWING KURULUMU"
echo "======================================"

if ! paket_kur; then
    echo "Kurulum durduruldu. Yeniden baslatmak icin kurulum komutunu kullanabilirsin."
    exit 1
fi

if ! dosyalari_indir; then
    echo "Dosya indirme adimi tamamlanamadi."
    exit 1
fi

if ! adb_hazirla; then
    echo "ADB baslatilamadi."
    exit 1
fi

eslestir
baglan

echo
echo "Kurulum tamamlandi. Auto Drawing baslatiliyor..."
bash "$APP/start.sh"

echo
echo "Auto Drawing kapatildi. Tekrar acmak icin:"
echo "bash ~/AutoDrawingAssistant/start.sh"
