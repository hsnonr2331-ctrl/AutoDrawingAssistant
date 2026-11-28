import time, threading, subprocess, json, math, io, re, random, base64, urllib.request, urllib.parse, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from PIL import Image, ImageOps, ImageFilter

durum = {
    "mesaj": "Kontrol ediliyor...",
    "adb_ok": False,
    "cihaz": "",
    "bekleme": 6,
    "hiz_ms": 14,
    "alan_x": 150,
    "alan_y": 550,
    "alan_g": 920,
    "alan_yuks": 920
}
calisiyor = False
hazir_cizgiler = []
hazir_mod = "vektor"
durdur_event = threading.Event()
calisma_lock = threading.Lock()
son_sorgu = ""
son_urller = []
son_gorsel_bytes = None

def turkce_cevir(metin):
    s = metin.strip()
    try:
        q = urllib.parse.quote(s)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=tr&tl=en&dt=t&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            veri = json.loads(r.read().decode("utf-8"))
            ceviri = "".join([parca[0] for parca in veri[0] if parca[0]]).strip()
            if ceviri:
                return ceviri
    except Exception:
        pass
    return s

def gorsel_hazirla(img_bytes, boyut):
    img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
    beyaz = Image.new("RGBA", img.size, (255, 255, 255, 255))
    img = Image.alpha_composite(beyaz, img).convert("L")
    img = img.resize((boyut, boyut), Image.Resampling.LANCZOS)
    return ImageOps.autocontrast(img, cutoff=3)

# ==============================================================================
# MOD 1: YAZICI (PRINTER / SCANLINE + DITHERING) MOTORU
# Resmi satir satir tarar, yan yana koyu alanlari yatay cizgi, tonlari nokta basar
# ==============================================================================
def yazici_modu_uret(img_bytes, satir_sayisi=135, tonlama=True):
    img = gorsel_hazirla(img_bytes, satir_sayisi)
    # Hafif keskinlestirme ile detaylari netlestir
    img = img.filter(ImageFilter.SHARPEN)

    if tonlama:
        # Floyd-Steinberg Dithering (Fotograf gercekliginde tonlama)
        bw = img.convert("1")
    else:
        bw = img.point(lambda p: 0 if p < 145 else 255, mode="1")

    yollar = []
    for y in range(satir_sayisi):
        x = 0
        ny = round(0.05 + 0.90 * (y / (satir_sayisi - 1)), 4)
        while x < satir_sayisi:
            if bw.getpixel((x, y)) == 0:  # Siyah piksel
                bas_x = x
                while x < satir_sayisi and bw.getpixel((x, y)) == 0:
                    x += 1
                bit_x = x - 1
                nx1 = round(0.05 + 0.90 * (bas_x / (satir_sayisi - 1)), 4)
                nx2 = round(0.05 + 0.90 * (bit_x / (satir_sayisi - 1)), 4)
                if bit_x == bas_x:
                    # Tekil nokta vurusu
                    yollar.append([[nx1, ny], [nx1, ny]])
                else:
                    # Kesintisiz yatay tarama cizgisi
                    yollar.append([[nx1, ny], [nx2, ny]])
            else:
                x += 1
    return yollar

# ==============================================================================
# MOD 2: YUKSEK KALITELI KARAKALEM ESKIZ / HD VEKTOR MOTORU
# Golgeleri eler, en ince cizikleri ve konturlari kayipsiz cizgi yoluna cevirir
# ==============================================================================
def hd_vektor_uret(img_bytes, cozunurluk=240):
    img = gorsel_hazirla(img_bytes, cozunurluk)
    pikseller = list(img.getdata())
    koyu_orani = sum(1 for p in pikseller if p < 130) / len(pikseller)

    # Renkli veya golgeli bir gorselse Sobel / Contour ile sadece gercek cizikleri cikar
    if koyu_orani > 0.32:
        # Cift katmanli kenar tespiti (ince cizikleri kaybetmez, golgeyi atar)
        kenar1 = img.filter(ImageFilter.FIND_EDGES)
        kenar2 = img.filter(ImageFilter.CONTOUR)
        # Iki haritayi birlestir
        birlesik = Image.new("L", (cozunurluk, cozunurluk), 255)
        for y in range(2, cozunurluk - 2):
            for x in range(2, cozunurluk - 2):
                k1 = kenar1.getpixel((x, y))
                k2 = 255 - kenar2.getpixel((x, y))
                deger = max(k1, k2)
                birlesik.putpixel((x, y), 255 - deger)
        img = ImageOps.autocontrast(birlesik, cutoff=2)
        esik = 175
    else:
        # Zaten beyaz zemin uzeri karakalem/cizgi sanati ise ince gri cizgileri bile koru
        esik = 195

    grid = [[0]*cozunurluk for _ in range(cozunurluk)]
    for y in range(2, cozunurluk - 2):
        for x in range(2, cozunurluk - 2):
            if img.getpixel((x, y)) < esik:
                grid[y][x] = 1

    # Sadece kalin bloklarin icini bosalt, ince detay ciziklere dokunma
    silinecek = []
    for y in range(2, cozunurluk - 2):
        for x in range(2, cozunurluk - 2):
            if grid[y][x] == 1:
                if (grid[y-1][x] and grid[y+1][x] and grid[y][x-1] and grid[y][x+1] and
                    grid[y-1][x-1] and grid[y+1][x+1]):
                    silinecek.append((x, y))
    for x, y in silinecek:
        grid[y][x] = 0

    ziyaret = [[False]*cozunurluk for _ in range(cozunurluk)]
    yollar = []
    # Oncelik duz komsularda, sonra caprazlarda (puruzsuz egri takibi)
    yonler = [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)]

    for y in range(2, cozunurluk - 2):
        for x in range(2, cozunurluk - 2):
            if grid[y][x] == 1 and not ziyaret[y][x]:
                yol = []
                cx, cy = x, y
                son_dx, son_dy = 0, 0
                while True:
                    ziyaret[cy][cx] = True
                    yol.append((cx, cy))
                    sonraki = None
                    # Ayni yonde devam eden cizgiye oncelik ver (titremeyi onler)
                    sirali_yonler = sorted(
                        yonler,
                        key=lambda d: 0 if (d[0] == son_dx and d[1] == son_dy) else 1
                    )
                    for dx, dy in sirali_yonler:
                        nx, ny = cx + dx, cy + dy
                        if 1 <= nx < cozunurluk - 1 and 1 <= ny < cozunurluk - 1:
                            if grid[ny][nx] == 1 and not ziyaret[ny][nx]:
                                sonraki = (nx, ny, dx, dy)
                                break
                    if sonraki:
                        cx, cy, son_dx, son_dy = sonraki
                    else:
                        break
                # Kucuk goz bebegi, kirpik, burun deligi gibi detaylari (len >= 3) koru!
                if len(yol) >= 3:
                    yollar.append(yol)

    # En detayli 220 cizgi yoluna kadar izin ver (yuksek kalite)
    yollar.sort(key=len, reverse=True)
    yollar = yollar[:220]

    normalize_yollar = []
    for yol in yollar:
        # Yuksek hassasiyetli ornekleme (her 2 pikselde bir)
        secili = [yol[0]] + [yol[i] for i in range(2, len(yol)-1, 2)] + [yol[-1]]
        norm = []
        for px, py in secili:
            nx = round(0.05 + 0.90 * (px / (cozunurluk - 1)), 4)
            ny = round(0.05 + 0.90 * (py / (cozunurluk - 1)), 4)
            if not norm or math.hypot(nx - norm[-1][0], ny - norm[-1][1]) > 0.008:
                norm.append([nx, ny])
        if len(norm) >= 2:
            normalize_yollar.append(norm)

    return normalize_yollar


def kaliteye_gore_uret(img_bytes, mod, kalite):
    if mod == 'yazici':
        satir = 95 if kalite == 'dusuk' else (130 if kalite == 'orta' else 175)
        yollar = yazici_modu_uret(img_bytes, satir_sayisi=satir, tonlama=True)
        return yollar, 'YAZICI'
    coz = 180 if kalite == 'dusuk' else (240 if kalite == 'orta' else 310)
    yollar = hd_vektor_uret(img_bytes, cozunurluk=coz)
    return yollar, 'HD ESKIZ'


def internetten_gorsel_cek(sorgu, mod, kalite='orta'):
    import html
    global son_sorgu, son_urller, son_gorsel_bytes

    sorgu=sorgu.strip()
    if not sorgu:
        return None,"Arama kelimesi bos."

    son_gorsel_bytes = None
    ingilizce=turkce_cevir(sorgu)
    ekler=[
        "",
        "game asset",
        "in game model",
        "3d render",
        "concept art",
        "isolated object",
        "high detail reference",
        "icon"
    ]
    if mod=="vektor":
        ekler += ["pencil sketch","line art","black white drawing"]

    adaylar=[]
    gorulen=set()

    def ekle(u):
        u=html.unescape(str(u or "")).replace("\\/","/")
        if u.startswith("http") and u not in gorulen:
            gorulen.add(u)
            adaylar.append(u)

    # OPENVERSE - acik lisansli genis gorsel arsivi
    for ek in ekler[:6]:
        try:
            q=urllib.parse.quote((ingilizce+" "+ek).strip())
            url=f"https://api.openverse.org/v1/images/?q={q}&page_size=20"
            req=urllib.request.Request(url,headers={"User-Agent":"AutoDrawingAssistant/2.0"})
            with urllib.request.urlopen(req,timeout=12) as r:
                data=json.loads(r.read().decode("utf-8"))
            for item in data.get("results",[]):
                ekle(item.get("url"))
                ekle(item.get("thumbnail"))
        except Exception:
            pass

    # WIKIMEDIA COMMONS
    for ek in ekler[:5]:
        try:
            q=urllib.parse.quote((ingilizce+" "+ek).strip())
            url=("https://commons.wikimedia.org/w/api.php?action=query"
                 "&generator=search&gsrnamespace=6&gsrlimit=20"
                 "&prop=imageinfo&iiprop=url&iiurlwidth=900&format=json"
                 "&origin=*&gsrsearch="+q)
            req=urllib.request.Request(url,headers={"User-Agent":"AutoDrawingAssistant/2.0"})
            with urllib.request.urlopen(req,timeout=12) as r:
                data=json.loads(r.read().decode("utf-8"))
            for item in data.get("query",{}).get("pages",{}).values():
                info=(item.get("imageinfo") or [{}])[0]
                ekle(info.get("thumburl") or info.get("url"))
        except Exception:
            pass

    # BING IMAGES - genel internet aramasi
    bing_terms=[ingilizce]
    if mod=="vektor":
        bing_terms += [ingilizce+" pencil sketch",ingilizce+" line drawing"]
    else:
        bing_terms += [ingilizce+" game asset",ingilizce+" detailed object"]

    for term in bing_terms:
        try:
            q=urllib.parse.quote_plus(term)
            url=f"https://www.bing.com/images/search?q={q}&form=HDRSC3&first=1"
            req=urllib.request.Request(url,headers={
                "User-Agent":"Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
            })
            with urllib.request.urlopen(req,timeout=12) as r:
                page=r.read().decode("utf-8",errors="ignore")
            for raw in re.findall(r'"murl"\s*:\s*"([^"]+)"',page,re.I):
                ekle(urllib.parse.unquote(raw.replace("\\/","/")))
        except Exception:
            pass

    son_sorgu=f"{sorgu}_{mod}"
    son_urller=adaylar[:]

    if not adaylar:
        return None,f"'{sorgu}' icin kaynaklarda gorsel bulunamadi."

    # Ayni nesne icin farkli kaynaklardan gelen gorselleri sirayla dene.
    denenmis=0
    for img_url in adaylar[:45]:
        try:
            req=urllib.request.Request(img_url,headers={
                "User-Agent":"Mozilla/5.0",
                "Referer":"https://commons.wikimedia.org/"
            })
            with urllib.request.urlopen(req,timeout=9) as r:
                veri=r.read(12*1024*1024+1)
            if len(veri)>12*1024*1024:
                continue

            im=Image.open(io.BytesIO(veri))
            im.verify()
            denenmis+=1

            yollar, etiket = kaliteye_gore_uret(veri, mod, kalite)

            if yollar and len(yollar)>=6:
                son_gorsel_bytes = veri
                return yollar,f"{etiket}: {sorgu.upper()} | {len(yollar)} cizgi | {kalite.upper()} | {denenmis}. kaynak"

        except Exception:
            continue

    return None,f"'{sorgu}' icin {len(adaylar)} aday bulundu ancak uygun gorsel islenemedi."

def adb_kontrol():
    try:
        out = subprocess.check_output(["adb", "devices"], text=True, timeout=3)
        satirlar = [s.split()[0] for s in out.splitlines()[1:] if s.strip() and "\tdevice" in s]
        secili = next((c for c in satirlar if ":" in c), satirlar[0] if satirlar else "")
        durum["adb_ok"] = bool(secili)
        durum["cihaz"] = secili
        if secili and "HATA" not in durum["mesaj"] and "CIZILIYOR" not in durum["mesaj"] and "BASILIYOR" not in durum["mesaj"]:
            durum["mesaj"] = f"Hazir ({secili})"
        elif not secili:
            durum["mesaj"] = "ADB Bagli Degil!"
        return bool(secili)
    except Exception:
        durum["adb_ok"] = False
        return False

adb_kontrol()


def cizim_yap(cizgiler, mod="vektor"):
    global calisiyor
    proc = None
    vurus = 0
    try:
        if not adb_kontrol():
            durum["mesaj"] = "HATA: ADB bagli degil."
            return

        cihaz = durum["cihaz"]
        for kalan in range(int(durum["bekleme"]), 0, -1):
            if durdur_event.wait(1):
                durum["mesaj"] = "DURDURULDU"
                return
            durum["mesaj"] = f"UYGULAMAYA GEC! {kalan} sn..."

        ax = int(durum["alan_x"])
        ay = int(durum["alan_y"])
        gen = int(durum["alan_g"])
        yuk = int(durum["alan_yuks"])
        hiz = int(durum["hiz_ms"])

        durum["mesaj"] = "CIZIM BASLADI..."
        for yol in cizgiler:
            if durdur_event.is_set():
                break
            if len(yol) < 2:
                continue

            komutlar = []
            if mod == "yazici":
                # Yazici: tek dokunus, ilk noktadan son noktaya tek hareket.
                if len(yol) == 2 and yol[0] == yol[1]:
                    x = int(ax + yol[0][0] * gen)
                    y = int(ay + yol[0][1] * yuk)
                    komutlar.append((x, y, x, y, 12))
                else:
                    x1 = int(ax + yol[0][0] * gen)
                    y1 = int(ay + yol[0][1] * yuk)
                    x2 = int(ax + yol[-1][0] * gen)
                    y2 = int(ay + yol[-1][1] * yuk)
                    mesafe = math.hypot(x2-x1, y2-y1)
                    sure = max(10, int(hiz * (1 + mesafe/350)))
                    komutlar.append((x1, y1, x2, y2, sure))
            else:
                # HD vektor: tum ara noktalar korunur.
                for i in range(len(yol) - 1):
                    x1 = int(ax + yol[i][0] * gen)
                    y1 = int(ay + yol[i][1] * yuk)
                    x2 = int(ax + yol[i+1][0] * gen)
                    y2 = int(ay + yol[i+1][1] * yuk)
                    komutlar.append((x1, y1, x2, y2, max(10, hiz)))

            for x1, y1, x2, y2, sure in komutlar:
                if durdur_event.is_set():
                    break
                proc = subprocess.Popen(
                    ["adb", "-s", cihaz, "shell", "input", "swipe",
                     str(x1), str(y1), str(x2), str(y2), str(sure)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                while proc.poll() is None:
                    if durdur_event.wait(0.02):
                        proc.terminate()
                        try:
                            proc.wait(timeout=0.5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        break
                if durdur_event.is_set():
                    break
                vurus += 1

            if durdur_event.wait(0.02):
                break

        if durdur_event.is_set():
            durum["mesaj"] = f"DURDURULDU ({vurus} vurus)"
        else:
            durum["mesaj"] = f"TAMAMLANDI ({vurus} vurus)"

    except Exception as e:
        durum["mesaj"] = f"HATA: {str(e)[:70]}"
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
        with calisma_lock:
            calisiyor = False
HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<style>
  body { background:#0d1015; color:#fff; font-family:sans-serif; margin:8px; text-align:center; }
  .ust { background:#182c25; padding:8px; border-radius:10px; margin-bottom:7px; border:1px solid #27ae60; }
  .uyari { background:#3b1414; border-color:#c0392b; }
  .sayim { background:#3b2e0a; border-color:#f1c40f; }
  #durum { color:#00ffcc; font-weight:bold; font-size:12px; }

  /* IKI SECENEKLI MOD SEKMELERI */
  .mod-sekmeler { display:flex; gap:6px; margin-bottom:8px; }
  .sekme { flex:1; padding:10px 6px; border-radius:9px; border:2px solid #2c3e50; background:#161b22; color:#aaa; font-weight:bold; font-size:12px; cursor:pointer; }
  .sekme.aktif-yazici { background:#1b3a4b; border-color:#00d2ff; color:#fff; box-shadow:0 0 10px rgba(0,210,255,0.25); }
  .sekme.aktif-vektor { background:#2d1b4b; border-color:#a55eea; color:#fff; box-shadow:0 0 10px rgba(165,94,234,0.25); }
  .sekme span { display:block; font-size:10px; font-weight:normal; opacity:0.8; margin-top:2px; }

  .arama-bar { display:flex; gap:5px; margin-bottom:7px; }
  .arama-bar input { flex:1; background:#1c2026; color:#fff; border:1px solid #3498db; border-radius:8px; padding:9px; font-size:13px; }
  .btn-getir { background:#2980b9; color:#fff; border:none; border-radius:8px; padding:0 12px; font-weight:bold; font-size:12px; }

  canvas { background:#ffffff; border:2px solid #3498db; border-radius:10px; touch-action:none; width:100%; max-width:320px; aspect-ratio:1/1; display:block; margin:0 auto 7px auto; }
  .satir { display:flex; gap:5px; justify-content:center; margin-bottom:7px; flex-wrap:wrap; }
  button, select, label.btn-galeri { background:#222730; color:#fff; border:1px solid #444; border-radius:8px; padding:8px 9px; font-size:12px; font-weight:bold; cursor:pointer; }
  .btn-baslat { background:#27ae60; border:none; flex:1; font-size:13px; }
  .btn-temizle { background:#c0392b; border:none; }
  label.btn-galeri { background:#d35400; border:none; font-size:11px; padding:8px 10px; }
  .ayar-kutu { background:#161920; padding:6px; border-radius:8px; font-size:11px; color:#bbb; }
  .ayar-kutu input { width:46px; padding:4px; text-align:center; background:#222730; color:#fff; border:1px solid #444; border-radius:6px; }
</style>
</head>
<body>
  <div class="ust" id="ustKutu">
    <div id="durum">Kontrol ediliyor...</div>
  </div>

  <!-- 1. VE 2. SECENEK SEKMELERI -->
  <div class="mod-sekmeler">
    <div class="sekme aktif-yazici" id="tabYazici" onclick="modSec('yazici')">
      1. YAZICI MODU
      <span>Nokta Vurus & Gercekci Baski</span>
    </div>
    <div class="sekme" id="tabVektor" onclick="modSec('vektor')">
      2. HD VEKTOR ESKIZ
      <span>Karakalem & Ince Cizikler</span>
    </div>
  </div>

  <div class="satir">
    <button onclick="window.location.href='/spiralist/autodrawing.html'"
      style="background:#7139a8;border-color:#a55eea;width:100%;padding:12px">
      SPIRALIST AI ÇİZİM MOTORU
    </button>
  </div>

  <div class="arama-bar">
    <input type="text" id="istek" placeholder="Ne basilsin/cizilsin? (orn: biyikli cocuk, aslan)" onkeydown="if(event.key==='Enter') internetGetir()">
    <button class="btn-getir" id="btnGetir" onclick="internetGetir()">YAZICI ICIN BUL</button>
  </div>

  <canvas id="tuval" width="320" height="320"></canvas>

  <div class="satir">
    <label class="btn-galeri">Galeriden Resim Sec
      <input type="file" accept="image/*" style="display:none" onchange="galeriYukle(this)">
    </label>
    <select id="kaliteSelect" onchange="kaliteDegis()">
      <option value="dusuk">Hizli / Seyrek</option>
      <option value="orta" selected>Normal Kalite</option>
      <option value="yuksek">Ultra HD Detay</option>
    </select>
  </div>

  <div class="satir">
    <button class="btn-temizle" onclick="temizle()">Temizle</button>
    <button class="btn-baslat" id="btnBaslat" onclick="gonder()">UYGULAMAYI AÇ</button>
  </div>

  <div class="ayar-kutu">
    <div class="satir" style="margin-bottom:4px;">
      <span>Bekle:
        <select id="bekle" onchange="ayarKaydet()">
          <option value="3">3s</option>
          <option value="6" selected>6s</option>
          <option value="8">8s</option>
        </select>
      </span>
      <span>Vurus Hizi(ms):
        <select id="hiz" onchange="ayarKaydet()">
          <option value="8">Cok Hizli(8)</option>
          <option value="14" selected>Normal(14)</option>
          <option value="25">Yavas(25)</option>
        </select>
      </span>
    </div>
    <div>
      Alan X:<input id="ax" type="number" value="150" onchange="ayarKaydet()">
      Y:<input id="ay" type="number" value="550" onchange="ayarKaydet()">
      Boyut:<input id="ag" type="number" value="920" onchange="ayarKaydet()">
    </div>
  </div>

<script>
  const cv = document.getElementById('tuval');
  const ctx = cv.getContext('2d');
  ctx.strokeStyle = '#111111';
  ctx.fillStyle = '#111111';
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  let aktifMod = 'yazici';
  let ciziyor = false;
  let cizgiler = [];
  let aktifYol = [];
  let sonNokta = null;
  let sonYuklenenImgData = null;
  let aramaNo = 0;
  let aramaGorseliVar = false;

  function modSec(mod) {
    aktifMod = mod;
    const tY = document.getElementById('tabYazici');
    const tV = document.getElementById('tabVektor');
    const bG = document.getElementById('btnGetir');
    const bB = document.getElementById('btnBaslat');

    if (mod === 'yazici') {
      tY.className = 'sekme aktif-yazici';
      tV.className = 'sekme';
      bG.innerText = 'YAZICI ICIN BUL';
      bG.style.background = '#0097e6';
      bB.innerText = 'UYGULAMAYI AÇ';
      cv.style.borderColor = '#00d2ff';
    } else {
      tY.className = 'sekme';
      tV.className = 'sekme aktif-vektor';
      bG.innerText = 'HD ESKIZ BUL';
      bG.style.background = '#8e44ad';
      bB.innerText = 'HD ESKIZI CIZDIR (6 SN)';
      cv.style.borderColor = '#a55eea';
    }
    if (sonYuklenenImgData) {
      sonResmiYenidenIsle();
    } else if (aramaGorseliVar) {
      kaliteDegis();
    }
  }

  function posAl(e) {
    const r = cv.getBoundingClientRect();
    const t = e.touches ? e.touches[0] : e;
    const x = (t.clientX - r.left) / r.width;
    const y = (t.clientY - r.top) / r.height;
    return [Math.max(0, Math.min(1, x)), Math.max(0, Math.min(1, y))];
  }

  cv.addEventListener('pointerdown', e => {
    ciziyor = true;
    const p = posAl(e);
    aktifYol = [p];
    sonNokta = p;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(p[0]*cv.width, p[1]*cv.height);
  });

  cv.addEventListener('pointermove', e => {
    if (!ciziyor) return;
    const p = posAl(e);
    if (Math.hypot(p[0]-sonNokta[0], p[1]-sonNokta[1]) > 0.012) {
      aktifYol.push(p);
      ctx.lineTo(p[0]*cv.width, p[1]*cv.height);
      ctx.stroke();
      sonNokta = p;
    }
  });

  window.addEventListener('pointerup', () => {
    if (ciziyor) {
      ciziyor = false;
      if (aktifYol.length > 0) cizgiler.push(aktifYol);
      aktifYol = [];
    }
  });

  function yenidenCiz() {
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.lineWidth = aktifMod === 'yazici' ? 1.4 : 1.7;
    for (const yol of cizgiler) {
      if (yol.length === 0) continue;
      if (yol.length === 2 && yol[0][0] === yol[1][0] && yol[0][1] === yol[1][1]) {
        ctx.fillRect(yol[0][0]*cv.width, yol[0][1]*cv.height, 1.6, 1.6);
        continue;
      }
      ctx.beginPath();
      ctx.moveTo(yol[0][0]*cv.width, yol[0][1]*cv.height);
      for (let i = 1; i < yol.length; i++) {
        ctx.lineTo(yol[i][0]*cv.width, yol[i][1]*cv.height);
      }
      ctx.stroke();
    }
  }

  function temizle() {
    cizgiler = [];
    sonYuklenenImgData = null;
    aramaGorseliVar = false;
    ctx.clearRect(0, 0, cv.width, cv.height);
  }

  function internetGetir() {
    const q = document.getElementById('istek').value.trim();
    if (!q) return;

    const no = ++aramaNo;
    const btn = document.getElementById('btnGetir');

    sonYuklenenImgData = null;
    aramaGorseliVar = false;
    cizgiler = [];
    aktifYol = [];
    ctx.clearRect(0, 0, cv.width, cv.height);

    btn.disabled = true;
    document.getElementById('durum').innerText =
      (aktifMod === 'yazici' ? 'Yazici icin yeni gorsel araniyor: ' : 'HD eskiz icin yeni gorsel araniyor: ') + q;

    fetch(`/gorsel_bul?q=${encodeURIComponent(q)}&mod=${aktifMod}&kalite=${document.getElementById('kaliteSelect').value}&t=${Date.now()}`, {
      cache: 'no-store'
    })
    .then(r => {
      if (!r.ok) throw new Error('Arama sunucusu HTTP ' + r.status);
      return r.json();
    })
    .then(d => {
      if (no !== aramaNo) return;
      document.getElementById('durum').innerText = d.mesaj;
      if (d.ok && Array.isArray(d.cizgiler) && d.cizgiler.length) {
        cizgiler = d.cizgiler;
        aramaGorseliVar = true;
        yenidenCiz();
      } else {
        cizgiler = [];
        ctx.clearRect(0, 0, cv.width, cv.height);
      }
    })
    .catch(e => {
      if (no === aramaNo) {
        cizgiler = [];
        ctx.clearRect(0, 0, cv.width, cv.height);
        document.getElementById('durum').innerText = 'Arama hatasi: ' + e.message;
      }
    })
    .finally(() => {
      if (no === aramaNo) btn.disabled = false;
    });
  }

  function kaliteDegis() {
    if (sonYuklenenImgData) {
      sonResmiYenidenIsle();
      return;
    }
    if (!aramaGorseliVar) return;
    document.getElementById('durum').innerText = 'Yeni kalite seviyesi uygulanıyor...';
    fetch('/kalite', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        mod: aktifMod,
        kalite: document.getElementById('kaliteSelect').value
      })
    })
    .then(r => r.json())
    .then(d => {
      document.getElementById('durum').innerText = d.mesaj;
      if (d.ok && d.cizgiler) {
        cizgiler = d.cizgiler;
        yenidenCiz();
      }
    })
    .catch(e => document.getElementById('durum').innerText = 'Kalite hatası: ' + e.message);
  }

  function galeriYukle(input) {
    if (!input.files || !input.files[0]) return;
    aramaGorseliVar = false;
    const reader = new FileReader();
    reader.onload = e => {
      sonYuklenenImgData = e.target.result;
      sonResmiYenidenIsle();
    };
    reader.readAsDataURL(input.files[0]);
  }

  function sonResmiYenidenIsle() {
    if (!sonYuklenenImgData) return;
    const kalite = document.getElementById('kaliteSelect').value;
    document.getElementById('durum').innerText = 'Resim isleniyor (' + aktifMod.toUpperCase() + ')...';
    fetch('/galeri_isle', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({img: sonYuklenenImgData, mod: aktifMod, kalite: kalite})
    })
    .then(r => r.json())
    .then(d => {
      document.getElementById('durum').innerText = d.mesaj;
      if (d.ok && d.cizgiler) {
        cizgiler = d.cizgiler;
        yenidenCiz();
      }
    });
  }

  function ayarKaydet() {
    const b = document.getElementById('bekle').value;
    const h = document.getElementById('hiz').value;
    const ax = document.getElementById('ax').value;
    const ay = document.getElementById('ay').value;
    const ag = document.getElementById('ag').value;
    fetch(`/ayar?bekle=${b}&hiz=${h}&ax=${ax}&ay=${ay}&ag=${ag}`);
  }

  function gonder() {
    fetch('/ciz', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({cizgiler: cizgiler, mod: aktifMod})
    }).then(r => {
      if (!r.ok) throw new Error('Çizim hazırlanamadı');
      document.getElementById('durum').innerText = 'Çizim hazır. Uygulama açılıyor...';
      window.location.href = 'autodrawing://open';
    }).catch(e => {
      document.getElementById('durum').innerText = e.message;
    });
  }

  setInterval(() => {
    fetch('/durum').then(r => r.json()).then(d => {
      const txt = document.getElementById('durum').innerText;
      if (!txt.includes('hazirlaniyor') && !txt.includes('araniyor') && !txt.includes('isleniyor')) {
        document.getElementById('durum').innerText = d.mesaj;
      }
      const kutu = document.getElementById('ustKutu');
      if (!d.adb_ok || d.mesaj.includes('HATA') || d.mesaj.includes('Hatasi') || d.mesaj.includes('bulunamadi')) kutu.className = 'ust uyari';
      else if (d.mesaj.includes('UYGULAMAYA GEC')) kutu.className = 'ust sayim';
      else kutu.className = 'ust';
    });
  }, 500);
</script>
</body>
</html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args): pass
    def do_GET(self):
        p = urlparse(self.path)
        qs = parse_qs(p.query)
        # SPIRALIST_STATIC_ROUTE
        if p.path.startswith("/spiralist/"):
            from pathlib import Path
            root = (Path(__file__).resolve().parent / "spiralist_engine").resolve()
            rel = unquote(p.path[len("/spiralist/"):])
            target = (root / rel).resolve()
            if target != root and root not in target.parents:
                self.send_error(403)
                return
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                self.send_error(404)
                return
            types = {
                ".mjs": "application/javascript",
                ".js": "application/javascript",
                ".wasm": "application/wasm",
                ".html": "text/html; charset=utf-8",
                ".css": "text/css; charset=utf-8"
            }
            mime = types.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(target.stat().st_size))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            with target.open("rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            return

        if p.path == "/":
            self.send_response(200); self.send_header("Content-type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(HTML.encode("utf-8"))
        elif p.path == "/durum":
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(durum).encode("utf-8"))
        elif p.path == "/gorsel_bul":
            q = qs.get("q", [""])[0]
            mod = qs.get("mod", ["yazici"])[0]
            kalite = qs.get("kalite", ["orta"])[0]
            cizgiler, mesaj = internetten_gorsel_cek(q, mod, kalite)
            durum["mesaj"] = mesaj
            self.send_response(200); self.send_header("Content-type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"ok": bool(cizgiler), "mesaj": mesaj, "cizgiler": cizgiler}).encode("utf-8"))
        elif p.path == "/ayar":
            durum["bekleme"] = int(qs.get("bekle", ["6"])[0])
            durum["hiz_ms"] = int(qs.get("hiz", ["14"])[0])
            durum["alan_x"] = int(qs.get("ax", ["150"])[0])
            durum["alan_y"] = int(qs.get("ay", ["550"])[0])
            durum["alan_g"] = int(qs.get("ag", ["920"])[0])
            durum["alan_yuks"] = int(qs.get("ayuks", [qs.get("ag", ["920"])[0]])[0])
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()


    def do_POST(self):
        global hazir_cizgiler, hazir_mod, calisiyor

        path = urlparse(self.path).path

        if path == "/overlay/stop":
            durdur_event.set()
            durum["mesaj"] = "Durdurma istendi..."
            self.send_response(200)
            self.end_headers()
            return

        if path == "/overlay/start":
            with calisma_lock:
                if calisiyor:
                    durum["mesaj"] = "Cizim zaten devam ediyor."
                elif not hazir_cizgiler:
                    durum["mesaj"] = "Once uygulamada resim hazirla."
                else:
                    durdur_event.clear()
                    calisiyor = True
                    threading.Thread(
                        target=cizim_yap,
                        args=(hazir_cizgiler[:], hazir_mod),
                        daemon=True
                    ).start()
            self.send_response(200)
            self.end_headers()
            return

        uzunluk = int(self.headers.get("Content-Length", 0))
        try:
            veri = json.loads(self.rfile.read(uzunluk).decode("utf-8")) if uzunluk else {}
        except Exception:
            veri = {}

        if path == "/ciz":
            hazir_cizgiler = veri.get("cizgiler", [])
            hazir_mod = veri.get("mod", "vektor")
            durum["mesaj"] = (
                "Cizim hazir. Baslat dugmesine bas."
                if hazir_cizgiler else "HATA: Cizilecek cizgi yok."
            )
            self.send_response(200)
            self.end_headers()
            return

        if path == "/kalite":
            try:
                if not son_gorsel_bytes:
                    raise ValueError("Yeniden islenecek arama gorseli bulunamadi.")
                mod = veri.get("mod", "vektor")
                kalite = veri.get("kalite", "orta")
                cizgiler, etiket = kaliteye_gore_uret(son_gorsel_bytes, mod, kalite)
                hazir_cizgiler = cizgiler
                hazir_mod = mod
                mesaj = f"{etiket}: {kalite.upper()} | {len(cizgiler)} cizgi"
                durum["mesaj"] = mesaj
                sonuc = {"ok": bool(cizgiler), "mesaj": mesaj, "cizgiler": cizgiler}
            except Exception as e:
                sonuc = {"ok": False, "mesaj": f"Kalite isleme hatasi: {str(e)[:100]}"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(sonuc).encode("utf-8"))
            return

        if path == "/galeri_isle":
            try:
                b64 = veri.get("img", "").split(",", 1)[1]
                ham_bytes = base64.b64decode(b64)
                mod = veri.get("mod", "yazici")
                kalite = veri.get("kalite", "orta")

                cizgiler, etiket = kaliteye_gore_uret(ham_bytes, mod, kalite)
                mesaj = f"{etiket} hazir: {len(cizgiler)} cizgi | {kalite.upper()}"

                hazir_cizgiler = cizgiler
                hazir_mod = mod
                durum["mesaj"] = mesaj
                sonuc = {"ok": bool(cizgiler), "mesaj": mesaj, "cizgiler": cizgiler}
            except Exception as e:
                sonuc = {"ok": False, "mesaj": f"Resim isleme hatasi: {str(e)[:100]}"}

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(sonuc).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()
print("Cift Modlu (1: Yazici Baski | 2: HD Vektor Eskiz) Auto Drawing Aktif -> http://127.0.0.1:8080")
ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
