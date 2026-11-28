from pathlib import Path
p = Path.home() / 'auto_drawing_web.py'
s = p.read_text(encoding='utf-8')
if 'OVERLAY_PATCH_V1' in s:
    print('Yama zaten uygulanmis.'); raise SystemExit(0)
s = s.replace('calisiyor = False\n', 'calisiyor = False\n# OVERLAY_PATCH_V1\ndurdur_istegi = threading.Event()\nson_cizgiler = []\nson_mod = "vektor"\naktif_adb = None\n')
start = s.index('def cizim_yap(cizgiler, mod="vektor"):')
end = s.index('\nHTML = ', start)
new_func = '''def cizim_yap(cizgiler, mod="vektor"):
    global calisiyor, aktif_adb
    if calisiyor or not adb_kontrol(): return
    if not cizgiler:
        durum["mesaj"] = "HATA: Once resim sec veya ara."; return
    calisiyor = True
    durdur_istegi.clear()
    cihaz = durum["cihaz"]
    try:
        for kalan in range(int(durum["bekleme"]), 0, -1):
            if durdur_istegi.is_set():
                durum["mesaj"] = "DURDURULDU"; return
            durum["mesaj"] = f"UYGULAMAYA GEC! {kalan} sn sonra basliyor..."
            time.sleep(1)
        ax, ay = int(durum["alan_x"]), int(durum["alan_y"])
        ag, ayuks, hiz = int(durum["alan_g"]), int(durum["alan_yuks"]), int(durum["hiz_ms"])
        p = subprocess.Popen(["adb", "-s", cihaz, "shell"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        aktif_adb = p
        durum["mesaj"] = "CIZIM YAPILIYOR..."
        sayac = 0
        for yol in cizgiler:
            if durdur_istegi.is_set(): break
            if len(yol) < 2: continue
            if mod == "yazici" and len(yol) == 2 and yol[0] == yol[1]:
                px, py = int(ax+yol[0][0]*ag), int(ay+yol[0][1]*ayuks)
                komut = f"input swipe {px} {py} {px} {py} 12"
                p.stdin.write(komut + "\\n"); p.stdin.flush(); sayac += 1
                continue
            for i in range(len(yol)-1):
                if durdur_istegi.is_set(): break
                x1, y1 = int(ax+yol[i][0]*ag), int(ay+yol[i][1]*ayuks)
                x2, y2 = int(ax+yol[i+1][0]*ag), int(ay+yol[i+1][1]*ayuks)
                mesafe = math.hypot(x2-x1, y2-y1)
                sure = max(10, int(hiz*(1+mesafe/350.0))) if mod == "yazici" else hiz
                p.stdin.write(f"input swipe {x1} {y1} {x2} {y2} {sure}\\n"); p.stdin.flush(); sayac += 1
            if mod != "yazici" and not durdur_istegi.is_set():
                p.stdin.write("sleep 0.02\\n"); p.stdin.flush()
        try:
            if p.poll() is None:
                p.stdin.write("exit\\n"); p.stdin.flush(); p.wait(timeout=2)
        except Exception:
            p.terminate()
        durum["mesaj"] = "DURDURULDU" if durdur_istegi.is_set() else f"TAMAMLANDI! ({sayac} vurus)"
    except Exception as e:
        durum["mesaj"] = f"HATA: {str(e)[:55]}"
    finally:
        aktif_adb = None
        calisiyor = False
'''
s = s[:start] + new_func + s[end:]
s = s.replace('''        if path == "/ciz":
            mod = veri.get("mod", "vektor")
            threading.Thread(target=cizim_yap, args=(veri.get("cizgiler", []), mod), daemon=True).start()
            self.send_response(200); self.end_headers()
''','''        global son_cizgiler, son_mod
        if path == "/ciz":
            son_mod = veri.get("mod", "vektor")
            son_cizgiler = veri.get("cizgiler", [])
            threading.Thread(target=cizim_yap, args=(son_cizgiler, son_mod), daemon=True).start()
            self.send_response(200); self.end_headers()
        elif path == "/overlay/start":
            if son_cizgiler and not calisiyor:
                threading.Thread(target=cizim_yap, args=(son_cizgiler, son_mod), daemon=True).start()
                self.send_response(200)
            else:
                self.send_response(409 if calisiyor else 400)
            self.end_headers()
        elif path == "/overlay/stop":
            durdur_istegi.set()
            if aktif_adb and aktif_adb.poll() is None:
                try: aktif_adb.terminate()
                except Exception: pass
            self.send_response(200); self.end_headers()
''')
p.write_text(s, encoding='utf-8')
print('Yama uygulandi:', p)
