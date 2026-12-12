# Süper Lig oyuncularının bu sezonki istatistiklerini API-Football'dan çekip af_oyuncular.json'a yazar.
# Anahtar GitHub Secrets'taki API_FOOTBALL_KEY'den gelir; dosyaya ya da çıktıya hiç yazılmaz.
# Ayrıca her takımın transfer listesi (tarih, nereden, nereye, bedel) alınır.
# Her takım için tüm turnuvalar (lig, kupa, Avrupa) ayrı ayrı kaydedilir: maç, ilk 11, yedek, dakika, gol, asist, kart.
import json, os, sys, time, datetime, urllib.request, urllib.parse

KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
API = os.environ.get("AF_TEST_API") or "https://v3.football.api-sports.io"
LIGLER = {203: "Süper Lig"}  # API-Football lig numaraları; ücretsiz plan sınırı için şimdilik yalnızca Süper Lig
CIKTI = sys.argv[1] if len(sys.argv) > 1 else "af_oyuncular.json"
BEKLE = 0 if os.environ.get("AF_TEST_API") else 7  # saniye; dakikada 10 isteği aşmamak için
istek = 0


class HakBitti(Exception):
    pass


def get(yol, **q):
    global istek
    if istek:
        time.sleep(BEKLE)
    istek += 1
    url = API + yol + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"x-apisports-key": KEY, "User-Agent": "SayonaraAnaliz"})
    with urllib.request.urlopen(req, timeout=30) as r:
        kalan = r.headers.get("x-ratelimit-requests-remaining")
        d = json.load(r)
    hata = d.get("errors")
    if hata:
        metin = json.dumps(hata, ensure_ascii=False)
        print(f"API-Football hata verdi ({yol} {q}): {metin}")
        if any(k in metin.lower() for k in ("plan", "season", "subscription")):
            print("Ücretsiz plan bu sezonun verisine izin vermiyor olabilir. Dosya değiştirilmedi.")
            sys.exit(0)
        sys.exit(1)
    if kalan is not None and int(kalan) < 3:
        print(f"Günlük istek hakkı bitmek üzere (kalan {kalan}); toplananlar yazılacak.")
        raise HakBitti()
    return d


def main():
    if not KEY:
        print("API_FOOTBALL_KEY bulunamadı. GitHub > Settings > Secrets and variables > Actions bölümüne ekleyin.")
        sys.exit(1)
    bugun = datetime.date.today()
    sezon = bugun.year if bugun.month >= 7 else bugun.year - 1
    oyuncular = {}
    try:
        topla(sezon, oyuncular)
    except HakBitti:
        pass
    yaz(sezon, oyuncular)


def topla(sezon, oyuncular):
    for lig, lig_ad in LIGLER.items():
        takimlar = get("/teams", league=lig, season=sezon).get("response", [])
        print(f"{lig_ad}: {len(takimlar)} takım")
        for t in takimlar:
            tid = t["team"]["id"]
            sayfa, toplam = 1, 1
            while sayfa <= toplam:
                d = get("/players", team=tid, season=sezon, page=sayfa)
                toplam = d.get("paging", {}).get("total", 1) or 1
                for x in d.get("response", []):
                    p = x.get("player", {})
                    ist = []
                    for s in x.get("statistics", []):
                        if s.get("team", {}).get("id") != tid:
                            continue
                        g, gl, c, sb = s.get("games", {}), s.get("goals", {}), s.get("cards", {}), s.get("substitutes", {})
                        mac = g.get("appearences") or 0
                        if not mac:
                            continue
                        ist.append({"lig": s.get("league", {}).get("name") or "", "lig_id": s.get("league", {}).get("id"),
                                    "mac": mac, "ilk11": g.get("lineups") or 0, "yedek": sb.get("in") or 0, "dk": g.get("minutes") or 0,
                                    "gol": gl.get("total") or 0, "asist": gl.get("assists") or 0,
                                    "sk": c.get("yellow") or 0, "kk": (c.get("red") or 0) + (c.get("yellowred") or 0)})
                    if not ist:
                        continue
                    k = p.get("id")
                    o = oyuncular.setdefault(k, {"id": k, "ad": p.get("name") or "", "tam": f"{p.get('firstname') or ''} {p.get('lastname') or ''}".strip(),
                                                 "dogum": (p.get("birth") or {}).get("date") or "", "takim": t["team"]["name"], "ist": []})
                    o["ist"].extend(ist)
                sayfa += 1
        # Transferler: takım başına tek istek; oyuncu listesindekiler yazılır
        for t in takimlar:
            for x in get("/transfers", team=t["team"]["id"]).get("response", []):
                pid = (x.get("player") or {}).get("id")
                if pid is None:
                    continue
                lst = TRANSFER.setdefault(pid, {})
                for tr in x.get("transfers", []):
                    te = tr.get("teams") or {}
                    kay = {"tarih": tr.get("date") or "", "tur": tr.get("type") or "",
                           "nereden": (te.get("out") or {}).get("name") or "", "nereye": (te.get("in") or {}).get("name") or ""}
                    lst[(kay["tarih"], kay["nereden"], kay["nereye"])] = kay


TRANSFER = {}


def yaz(sezon, oyuncular):
    if not oyuncular:
        print("Hiç oyuncu verisi gelmedi; dosya değiştirilmedi.")
        return
    out = {"kaynak": "API-Football", "sezon": f"{sezon}-{str(sezon + 1)[2:]}", "guncelleme": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"),
           "oyuncular": sorted(oyuncular.values(), key=lambda o: (o["takim"], o["ad"]))}
    for o in out["oyuncular"]:
        tr = sorted(TRANSFER.get(o["id"], {}).values(), key=lambda k: k["tarih"])
        if tr:
            o["transferler"] = tr
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(oyuncular)} oyuncu yazıldı, {istek} istek kullanıldı.")


main()
