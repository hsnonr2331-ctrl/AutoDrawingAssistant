# Auto Drawing yüzen kontrol APK kaynağı

Bu proje Android'de diğer uygulamaların üzerinde açılan küçük kontrol penceresini üretir. GitHub Actions ile APK derlenir.

## GitHub'a ekleme
Bu klasörün içindekilerin tamamını mevcut `AutoDrawingAssistant` deposunun köküne yükleyin. `.github/workflows/build.yml` dahil.

## APK alma
GitHub deposu > Actions > Build overlay APK > Run workflow. İşlem bitince çalışmanın altındaki Artifacts bölümünden `AutoDrawingOverlay-debug-apk` dosyasını indirin, ZIP'i açıp APK'yı kurun.

## Önemli
Şu an yüzen pencere, izin ekranı ve sürükleme çalışır. Başlat/Durdur düğmeleri Termux'taki `127.0.0.1:8080/overlay/start` ve `/overlay/stop` adreslerine istek gönderir. Mevcut Python çizim motoruna bu iki endpoint henüz bağlanmadı; bu nedenle mevcut çizimi durdurma/başlatma entegrasyonu tamamlanmış değildir. Çerçevenin konum/boyutunu çizim koordinatlarına aktarma da sonraki entegrasyon adımıdır.

## Termux Python kodunu bağlama
Mevcut `auto_drawing_web.py` dosyasını Termux ana klasörüne koyduktan sonra bu projedeki `patch_existing.py` dosyasını da Termux ana klasörüne koyup çalıştırın:

```bash
python patch_existing.py
```

Bu yama çizim motoruna `/overlay/start` ve `/overlay/stop` uçlarını ekler ve çizim komutlarını durdurulabilir şekilde gönderir. Önce mevcut dosyanın yedeğini alın: `cp auto_drawing_web.py auto_drawing_web_yedek.py`.
