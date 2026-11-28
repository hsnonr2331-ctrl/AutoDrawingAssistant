# AutoDrawingOverlay (temiz derleme projesi)

- JDK: 17
- Kotlin JVM target: 17
- Android Gradle Plugin: 8.7.3
- Gradle: 8.9 (GitHub Actions içinde özellikle sabitlendi)

GitHub Actions, Gradle 9.x'in otomatik seçilmesini önlemek için Gradle 8.9 kullanır.

Derleme: `gradle assembleDebug`

APK: `app/build/outputs/apk/debug/app-debug.apk`

Not: Bu proje yüzen kontrol panelinin temelini oluşturur. Başlat/Durdur düğmeleri `127.0.0.1:8080` adresindeki Python kontrol sunucusuna istek gönderir. Panelin çizim motoruna tam bağlanması ayrıca doğrulanmalıdır.
