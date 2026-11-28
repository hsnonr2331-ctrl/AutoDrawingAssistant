#!/data/data/com.termux/files/usr/bin/bash
APP="$HOME/AutoDrawingAssistant"
cd "$APP" || exit 1

# Telefon ekran kapaliyken de sunucuyu calistir
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock || true

if ! command -v adb >/dev/null 2>&1; then
    echo "ADB bulunamadi. Kurulum komutunu yeniden calistir."
    exit 1
fi

adb start-server >/dev/null 2>&1

DEVICE=""
if [ -f "$APP/device.txt" ]; then
    DEVICE="$(cat "$APP/device.txt")"
fi

if [ -n "$DEVICE" ]; then
    adb connect "$DEVICE" >/dev/null 2>&1 || true
fi

if ! adb devices | awk 'NR>1 && $2=="device" {found=1} END {exit !found}'; then
    echo "Kablosuz ADB baglantisi yok."
    echo "Telefonda Kablosuz hata ayiklama ekranini ac."
    read -r -p "Baglanti IP adresi: " IP
    read -r -p "Baglanti portu: " PORT
    DEVICE="${IP}:${PORT}"
    adb connect "$DEVICE" || exit 1
    printf '%s\n' "$DEVICE" > "$APP/device.txt"
fi

if ! python -c "from PIL import Image" >/dev/null 2>&1; then
    echo "Pillow eksik. Kuruluyor..."
    pkg install -y python-pillow || pip install pillow
fi

# Ayni portta eski sunucu varsa ikinci kez baslatma.
if ! curl -fsS http://127.0.0.1:8080/durum >/dev/null 2>&1; then
    nohup python "$APP/auto_drawing_web.py" > "$APP/server.log" 2>&1 &
    for i in $(seq 1 20); do
        curl -fsS http://127.0.0.1:8080/durum >/dev/null 2>&1 && break
        sleep 1
    done
fi

echo "Auto Drawing aciliyor: http://127.0.0.1:8080"
am start -n com.infinitystudio.autodrawingoverlay/.MainActivity >/dev/null 2>&1 || true
