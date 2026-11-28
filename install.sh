#!/data/data/com.termux/files/usr/bin/bash
set -e

REPO="https://raw.githubusercontent.com/hsnonr2331-ctrl/AutoDrawingAssistant/main"
APP="$HOME/AutoDrawingAssistant"

echo "======================================"
echo "       AUTO DRAWING KURULUMU"
echo "======================================"

pkg update -y
pkg install -y python android-tools curl

# Pillow: Termux paketini tercih et; bulunamazsa pip ile dene.
if ! python -c "from PIL import Image" >/dev/null 2>&1; then
    if ! pkg install -y python-pillow; then
        pkg install -y clang libjpeg-turbo libpng freetype
        pip install --upgrade pip
        pip install pillow
    fi
fi

mkdir -p "$APP"
echo
echo "Program dosyasi indiriliyor..."
curl -fL "$REPO/auto_drawing_web.py" -o "$APP/auto_drawing_web.py"
curl -fL "$REPO/start.sh" -o "$APP/start.sh"
chmod +x "$APP/start.sh"

echo
echo "ADB sunucusu baslatiliyor..."
adb start-server >/dev/null

echo
echo "TELEFONDA: Ayarlar > Gelistirici secenekleri > Kablosuz hata ayiklama"
echo "'Cihaz eslestir' ekranini ac."
echo

read -r -p "Eslestirme IP adresi (orn. 192.168.1.20): " PAIR_IP
read -r -p "Eslestirme portu: " PAIR_PORT
read -r -p "6 haneli eslestirme kodu: " PAIR_CODE

echo
echo "ADB eslestirmesi yapiliyor..."
if ! adb pair "${PAIR_IP}:${PAIR_PORT}" "$PAIR_CODE"; then
    echo "Eslestirme basarisiz. IP, port ve kodu kontrol et."
    exit 1
fi

echo
echo "Simdi Kablosuz hata ayiklama ana ekranina geri don."
echo "Oradaki IP adresini ve baglanti portunu gir."
read -r -p "Baglanti IP adresi: " CONNECT_IP
read -r -p "Baglanti portu: " CONNECT_PORT

echo
echo "ADB baglantisi yapiliyor..."
if ! adb connect "${CONNECT_IP}:${CONNECT_PORT}"; then
    echo "ADB baglantisi basarisiz."
    exit 1
fi

if ! adb devices | grep -F "${CONNECT_IP}:${CONNECT_PORT}" | grep -q "device"; then
    echo "Cihaz dogrulanamadi. Telefonda izin penceresi ciktiysa izin verip tekrar dene."
    exit 1
fi

printf '%s\n' "${CONNECT_IP}:${CONNECT_PORT}" > "$APP/device.txt"

echo
echo "Kurulum tamamlandi!"
echo "Auto Drawing baslatiliyor..."
bash "$APP/start.sh"
