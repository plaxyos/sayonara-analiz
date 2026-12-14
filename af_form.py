# Bekleyen kupon maçlarındaki iki takımın son 5 maçını ve eksik oyuncularını (sakat/cezalı)
# API-Football'dan çekip form.json'a yazar. Form günde bir kez, eksikler her çalışmada yenilenir.
# Site "Günün kuponu" kartında bu veriyi gösterir; günlük bulut görevi de analizi buna dayandırır.
# Anahtar GitHub Secrets'taki API_FOOTBALL_KEY'den gelir; dosyaya ya da çıktıya hiç yazılmaz.
# Ücretsiz plan: günde 100, dakikada 10 istek. Bir çalışma: gün başına 1 + takım başına 1 + maç başına 1 istek.
import json, os, sys, time, datetime, unicodedata, re, urllib.request, urllib.parse, urllib.error

KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
GERCEK_API = "https://v3.football.api-sports.io"
# Test sunucusu yalnızca bu bilgisayarın kendisi (localhost) olabilir; anahtar başka bir adrese asla gitmez.
_TEST = os.environ.get("AF_TEST_API", "")
API = _TEST if _TEST.startswith(("http://127.0.0.1:", "http://localhost:")) else GERCEK_API
# Anahtar RapidAPI'den alındıysa yalnızca bu adreste çalışır; doğrudan adres anahtarı reddederse buna geçilir.
RAPID_HOST = "api-football-v1.p.rapidapi.com"
RAPID_API = "https://" + RAPID_HOST + "/v3"
rapid = False
KUPON = sys.argv[1] if len(sys.argv) > 1 else "coupons.json"
CIKTI = sys.argv[2] if len(sys.argv) > 2 else "form.json"
BEKLE = 0 if API != GERCEK_API else 7  # saniye; dakikada 10 isteği aşmamak için
TZ = "Europe/Istanbul"
istek = 0


class Dur(Exception):
    pass


class AnahtarHata(Exception):
    pass


class YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    # Yönlendirmeleri izleme: anahtar başlığı başka bir sunucuya taşınmasın.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Yönlendirme reddedildi", headers, fp)


ACICI = urllib.request.build_opener(YonlendirmeYok)


def sayi(v):
    try:
        return max(0, int(float(v)))
    except (TypeError, ValueError):
        return 0


def metin(v, n=60):
    return str(v or "")[:n]


def get(yol, **q):
    global istek, rapid
    if istek:
        time.sleep(BEKLE)
    istek += 1
    taban = RAPID_API if rapid else API
    url = taban + yol + "?" + urllib.parse.urlencode(q)
    if not url.startswith(taban + "/"):
        sys.exit("Geçersiz istek adresi.")
    bas = {"x-rapidapi-key": KEY, "x-rapidapi-host": RAPID_HOST} if rapid else {"x-apisports-key": KEY}
    req = urllib.request.Request(url, headers={**bas, "User-Agent": "SayonaraAnaliz"})
    try:
        r = ACICI.open(req, timeout=30)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            if not rapid and API == GERCEK_API:
                print("Doğrudan adres anahtarı kabul etmedi; RapidAPI adresi deneniyor.")
                rapid = True
                return get(yol, **q)
            raise AnahtarHata()
        raise
    with r:
        kalan = r.headers.get("x-ratelimit-requests-remaining")
        d = json.load(r)
    hata = d.get("errors")
    if hata:
        m = json.dumps(hata, ensure_ascii=False)
        if any(k in m.lower() for k in ("token", "application key", "api key")):
            if not rapid and API == GERCEK_API:
                print("Doğrudan adres anahtarı kabul etmedi; RapidAPI adresi deneniyor.")
                rapid = True
                return get(yol, **q)
            raise AnahtarHata()
        print(f"API-Football hata verdi ({yol}): {m}")
        if any(k in m.lower() for k in ("plan", "season", "subscription")):
            print("Ücretsiz plan bu veriye izin vermiyor olabilir.")
        raise Dur()
    if kalan is not None and kalan.strip().isdigit() and int(kalan) < 3:
        print(f"Günlük istek hakkı bitmek üzere (kalan {kalan}); toplananlar yazılacak.")
        raise Dur()
    return d


STOP = {"fc", "cf", "sc", "ac", "as", "cd", "ud", "sd", "rc", "club", "de", "afc", "sk", "fk", "bk", "sv", "calcio", "us", "ssc", "city", "united"}


def toks(s):
    s = str(s).replace("ı", "i").replace("İ", "i").lower()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", s).split() if len(w) > 2 and w not in STOP}


def ayni(a, b):
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return False
    return bool(ta & tb) or any(x.startswith(y) or y.startswith(x) for x in ta for y in tb if min(len(x), len(y)) >= 4)


def bekleyenler(kup):
    bugun = datetime.date.today()
    for k in kup.get("kuponlar", []):
        if k.get("sonuc") != "bekliyor":
            continue
        try:
            t = datetime.date.fromisoformat(k.get("tarih", ""))
        except ValueError:
            continue
        if not (bugun - datetime.timedelta(days=1) <= t <= bugun + datetime.timedelta(days=2)):
            continue
        for m in k.get("maclar", []):
            parca = re.split(r"\s*–\s*|\s+-\s+", m.get("mac", ""))
            if len(parca) == 2:
                yield k["tarih"], m["mac"], parca[0], parca[1]


def son5(tid, once, sezon):
    # Ücretsiz plan "last" parametresine izin vermiyor: takımın sezondaki tüm maçları tek istekte alınır, en yeni 5'i seçilir.
    d = get("/fixtures", team=tid, season=sezon, timezone=TZ)
    out = []
    for f in d.get("response", []):
        fx, te, go = f.get("fixture") or {}, f.get("teams") or {}, f.get("goals") or {}
        if (fx.get("status") or {}).get("short") not in ("FT", "AET", "PEN"):
            continue
        if fx.get("date", "") >= once:
            continue
        ev = (te.get("home") or {}).get("id") == tid
        g, y = sayi(go.get("home")), sayi(go.get("away"))
        if not ev:
            g, y = y, g
        rakip = te.get("away" if ev else "home") or {}
        out.append({"r": "G" if g > y else "M" if g < y else "B", "g": g, "y": y, "op": metin(rakip.get("name")),
                    "ev": ev, "d": metin(fx.get("date"), 30), "lig": metin((f.get("league") or {}).get("name"))})
    out.sort(key=lambda x: x["d"], reverse=True)
    return out[:5]


def durum(oy):
    # API metnini Türkçe kısa duruma çevir: cezalı / sakat / şüpheli
    tur, neden = str(oy.get("type") or "").lower(), str(oy.get("reason") or "").lower()
    if any(k in neden for k in ("suspen", "card", "ban")):
        return "cezalı"
    if "question" in tur or "doubt" in tur:
        return "şüpheli"
    return "sakat" if neden or tur else ""


def eksikler(fid, ev_id, dep_id):
    out = {"ev": [], "dep": []}
    for x in get("/injuries", fixture=fid, timezone=TZ).get("response", []):
        oy, tid = x.get("player") or {}, sayi((x.get("team") or {}).get("id"))
        taraf = "ev" if tid == ev_id else "dep" if tid == dep_id else None
        ad, d = metin(oy.get("name")), durum(oy)
        if taraf and ad and d and not any(e["ad"] == ad for e in out[taraf]):
            out[taraf].append({"ad": ad, "durum": d, "neden": metin(oy.get("reason"), 40)})
    return out


def main():
    if not KEY:
        print("API_FOOTBALL_KEY bulunamadı. GitHub > Settings > Secrets and variables > Actions bölümüne ekleyin.")
        sys.exit(1)
    with open(KUPON, encoding="utf-8") as f:
        kup = json.load(f)
    try:
        with open(CIKTI, encoding="utf-8") as f:
            eski = json.load(f).get("maclar", {})
    except (OSError, ValueError):
        eski = {}
    bugun = datetime.date.today().isoformat()
    istenen = list(bekleyenler(kup))
    yeni, gunler = {}, {}
    try:
        for tarih, mac, ev_ad, dep_ad in istenen:
            anahtar = f"{tarih}|{mac}"
            e = eski.get(anahtar, {})
            if e.get("alindi") == bugun and e.get("fid"):
                yeni[anahtar] = dict(e)
                yeni[anahtar]["eksik"] = eksikler(e["fid"], e["ev"].get("id"), e["dep"].get("id"))
                yeni[anahtar]["eksik_saat"] = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")
                continue
            if tarih not in gunler:
                gunler[tarih] = get("/fixtures", date=tarih, timezone=TZ).get("response", [])
            fx = next((f for f in gunler[tarih] if ayni(ev_ad, (f.get("teams") or {}).get("home", {}).get("name"))
                       and ayni(dep_ad, (f.get("teams") or {}).get("away", {}).get("name"))), None)
            if not fx:
                print(f"Bulunamadı: {mac} ({tarih})")
                continue
            H, A = fx["teams"]["home"], fx["teams"]["away"]
            once = (fx.get("fixture") or {}).get("date", "")
            fid, hid, aid = sayi((fx.get("fixture") or {}).get("id")), sayi(H.get("id")), sayi(A.get("id"))
            sezon = sayi((fx.get("league") or {}).get("season")) or (datetime.date.today().year if datetime.date.today().month >= 7 else datetime.date.today().year - 1)
            yeni[anahtar] = {"lig": metin((fx.get("league") or {}).get("name")), "saat": metin(once, 30), "alindi": bugun, "fid": fid,
                             "ev": {"id": hid, "ad": metin(H.get("name")), "son": son5(hid, once, sezon)},
                             "dep": {"id": aid, "ad": metin(A.get("name")), "son": son5(aid, once, sezon)}}
            if fid:
                yeni[anahtar]["eksik"] = eksikler(fid, hid, aid)
                yeni[anahtar]["eksik_saat"] = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")
            print(f"Alındı: {mac}")
    except Dur:
        for a, v in eski.items():
            yeni.setdefault(a, v)
    except AnahtarHata:
        print("API_FOOTBALL_KEY ne API-Football'da ne RapidAPI'de kabul edildi. Anahtarı kontrol edin "
              "(dashboard.api-football.com > Account ya da RapidAPI > Apps). Dosya değiştirilmedi.")
        sys.exit(1)
    yeni = {a: v for a, v in yeni.items() if a.split("|")[0] >= (datetime.date.today() - datetime.timedelta(days=3)).isoformat()}
    sade = lambda d: {a: {k: v for k, v in x.items() if k != "eksik_saat"} for a, x in d.items()}
    if sade(yeni) == sade(eski):
        print(f"Değişiklik yok ({istek} istek).")
        return
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump({"kaynak": "API-Football", "guncelleme": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "maclar": yeni},
                  f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(yeni)} maç yazıldı, {istek} istek kullanıldı.")


main()
