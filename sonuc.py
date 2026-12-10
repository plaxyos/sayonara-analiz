# -*- coding: utf-8 -*-
"""
Bekleyen kuponların maç sonuçlarını ESPN'den kontrol edip coupons.json'a yazar.

Zamanlama (GitHub her 5 dakikada bir çalıştırır):
  - Maç başladıktan 1 saat 40 dakika sonra (en erken bitiş) bakmaya başlar.
  - Maç sürüyorsa 4. saate kadar her çalışmada (5 dk), sonra yarım saatte bir
    (başlangıçtan 48 saat sonrasına kadar). Uzayan devre arası/uzatmalar fark etmez.
  - Maç ertelendiyse işaretlenir ve yarım saatte bir yeniden bakılır.
Yazılan sonuçlar "sonuc_kaynak": "ESPN (otomatik)" ile işaretlenir; günlük görev
ikinci bir kaynaktan doğrulayıp "dogrulandi": true yapar.

Çıkış kodu: 0 = değişiklik yok, 10 = coupons.json değişti.
"""
import json, os, re, sys, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone

TR = timezone(timedelta(hours=3))
DOSYA = sys.argv[1] if len(sys.argv) > 1 else "coupons.json"
SIMDI = datetime.fromisoformat(os.environ["SIMDI"]) if os.environ.get("SIMDI") else datetime.now(TR)

SLUG = {"şampiyonlar ligi": "uefa.champions", "avrupa ligi": "uefa.europa", "konferans ligi": "uefa.europa.conf",
        "premier lig": "eng.1", "premier league": "eng.1", "la liga": "esp.1", "laliga": "esp.1",
        "segunda división": "esp.2", "serie a": "ita.1", "bundesliga": "ger.1", "ligue 1": "fra.1",
        "süper lig": "tur.1", "eredivisie": "ned.1", "liga portugal": "por.1"}
ALL_SLUGS = ["uefa.champions", "uefa.europa", "uefa.europa.conf", "tur.1", "eng.1", "esp.1", "ita.1",
             "ger.1", "fra.1", "esp.2", "ned.1", "por.1"]
STOP = {"fc", "cf", "vfb", "sc", "ac", "as", "cd", "ud", "sd", "rc", "club", "de", "afc", "sk", "fk", "bk", "sv", "rcd", "ca"}
ALIAS = {"munih": "munich", "rennes": "rennais", "marsilya": "marseille", "lizbon": "lisbon",
         "inter": "internazionale", "milano": "milan"}
ERTELENDI = re.compile(r"POSTPONED|CANCELED|CANCELLED|SUSPENDED|ABANDONED|DELAYED")


def toks(s):
    s = str(s).replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return [ALIAS.get(w, w) for w in s.split() if len(w) > 2 and w not in STOP]


def same(a, b):
    x, y = toks(a), toks(b)
    return any(p.startswith(q) or q.startswith(p) for p in x for q in y)


def takimlar(mac):
    p = re.split(r"\s*–\s*|\s+-\s+", str(mac))
    return (p[0], p[1]) if len(p) > 1 else (p[0], "")


def sonuc_harf(x, y):
    return "1" if x > y else "2" if x < y else "X"


def degerlendir(tahmin, h, a, ih, ia):
    """Tahmin bu skorla tuttu mu? True / False / None (anlaşılamadı)."""
    T = re.sub(r"\s+", " ", str(tahmin).replace("i", "İ").upper())
    # Takım golü, yarı bazlı, korner, kart, handikap gibi türleri tahmin etme: günlük görev bakar
    if re.search(r"\bEV\b|DEPLASMAN|\bDEP\b|YARI|HER İKİ|KORNER|KART|HANDİKAP|\bHND\b|TAKIM|ATAR|GOL ?ATAN|İLK GOL|SON GOL|SKOR|TAM|ÇİFTE|TEK\b", T):
        return None
    hf = re.search(r"İY\s*/\s*MS\s*([12X])\s*/\s*([12X])", T)
    if hf:
        return None if ih is None else (sonuc_harf(ih, ia) == hf.group(1) and sonuc_harf(h, a) == hf.group(2))
    out = True
    for p in (x.strip() for x in re.split(r"\s*[&+]\s*", T)):
        if not p:
            continue
        iy = bool(re.match(r"^(İY|IY|1\.Y)", p))
        x, y = (ih, ia) if iy else (h, a)
        if x is None:
            out = None
            continue
        ok = None
        m = re.search(r"(\d+)[,.]5\s*(ÜST|ALT)", p)
        if m:
            ok = (x + y > int(m.group(1)) + .5) if m.group(2) == "ÜST" else (x + y < int(m.group(1)) + .5)
        elif (m := re.search(r"KG\s*(VAR|YOK)", p)):
            ok = (x > 0 and y > 0) if m.group(1) == "VAR" else not (x > 0 and y > 0)
        elif (m := re.search(r"\b(1X|X2|12)\b", p)):
            ok = sonuc_harf(x, y) in m.group(1)
        elif (m := re.search(r"(?:MS|İY|IY|SONUCU?)\s*([12X])\b", p) or re.match(r"^([12X])$", p)):
            ok = sonuc_harf(x, y) == m.group(1)
        if ok is False:
            return False
        if ok is None:
            out = None
    return out


def dakika(d):
    m = re.match(r"(\d+)", str((d.get("clock") or {}).get("displayValue", "")))
    return int(m.group(1)) if m else None


def skorlar(ev):
    """90 dakika skoru ve ilk yarı skoru (uzatma/penaltı golleri sayılmaz)."""
    c = ev["competitions"][0]
    H = next(t for t in c["competitors"] if t["homeAway"] == "home")
    A = next(t for t in c["competitors"] if t["homeAway"] == "away")
    goller = [d for d in c.get("details", []) if d.get("scoringPlay")]
    uzatma = bool(re.search(r"AET|PEN|EXTRA", ev["status"]["type"]["name"]))
    h, a = int(H.get("score") or 0), int(A.get("score") or 0)
    if uzatma:
        if not goller:
            return None
        h = sum(1 for d in goller if d.get("team", {}).get("id") == H["team"]["id"] and (dakika(d) or 999) <= 90)
        a = sum(1 for d in goller if d.get("team", {}).get("id") == A["team"]["id"] and (dakika(d) or 999) <= 90)
    ih = ia = None
    if goller or (h == 0 and a == 0):
        ih = sum(1 for d in goller if d.get("team", {}).get("id") == H["team"]["id"] and (dakika(d) or 999) <= 45)
        ia = sum(1 for d in goller if d.get("team", {}).get("id") == A["team"]["id"] and (dakika(d) or 999) <= 45)
        if ih + ia > h + a:
            ih = ia = None
    return h, a, ih, ia


ONBELLEK = {}


def espn(slug, ymd):
    k = (slug, ymd)
    if k not in ONBELLEK:
        url = f"https://site.web.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={ymd}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                ONBELLEK[k] = json.load(r).get("events", [])
        except Exception as e:
            print(f"ESPN'e ulaşılamadı ({slug}): {e}")
            ONBELLEK[k] = None
    return ONBELLEK[k]


def bul(m, tarih):
    hn, an = takimlar(m["mac"])
    slug = SLUG.get(str(m.get("lig", "")).lower())
    gunler = {tarih.strftime("%Y%m%d"), (tarih - timedelta(days=1)).strftime("%Y%m%d")}
    for s in ([slug] if slug else ALL_SLUGS):
        for g in sorted(gunler):
            for ev in espn(s, g) or []:
                c = ev["competitions"][0]["competitors"]
                H = next((t for t in c if t["homeAway"] == "home"), None)
                A = next((t for t in c if t["homeAway"] == "away"), None)
                if H and A and same(hn, H["team"]["displayName"]) and same(an, A["team"]["displayName"]):
                    return ev
    return None


def zamani_geldi(baslangic):
    """Maç en erken ~1 saat 45 dakikada biter (45 + 15 devre arası + 45).
    O andan itibaren her çalışmada (5 dakikada bir) ESPN'e 'bitti mi' diye sorulur;
    böylece uzayan devre arası, uzatma dakikaları ya da geç başlama fark etmez:
    maç biter bitmez (en geç ~5 dakika içinde) sonuç yazılır.
    4 saatten sonra (ertelenen/yarıda kalan maç) yarım saatte bir bakılır."""
    gecen = (SIMDI - baslangic).total_seconds() / 60
    if gecen < 100 or gecen > 48 * 60:
        return False
    if gecen < 240:
        return True
    return SIMDI.minute % 30 < 5


def tahmini_bitis(ev):
    """Maçın o anki durumuna göre tahmini bitiş saati (yalnızca kayıt için)."""
    st = ev["status"]
    ad = st["type"]["name"]
    dk = (st.get("clock") or 0) / 60
    p = st.get("period") or 0
    if "HALFTIME" in ad:
        kalan = 10 + 50                      # devre arasının kalanı + ikinci yarı ve uzatma dakikaları
    elif p == 1:
        kalan = max(45 - dk, 0) + 3 + 15 + 50
    elif p == 2:
        kalan = max(90 - dk, 0) + 5
    elif p in (3, 4):
        kalan = max(120 - dk, 0) + 3 + 15    # uzatmalar + olası penaltılar
    else:
        kalan = 110                          # henüz başlamadı / gecikti
    return (SIMDI + timedelta(minutes=kalan)).strftime("%H:%M")


def main():
    d = json.load(open(DOSYA, encoding="utf-8"))
    degisti = False
    for k in d.get("kuponlar", []):
        if k.get("sonuc") != "bekliyor":
            continue
        for m in k["maclar"]:
            if m.get("sonuc") in ("tuttu", "yatti"):
                continue
            saat = m.get("saat") or k.get("saat") or "20:00"
            try:
                bas = datetime.fromisoformat(f"{k['tarih']}T{saat}:00+03:00")
            except ValueError:
                continue
            if not zamani_geldi(bas):
                continue
            ev = bul(m, bas)
            if not ev:
                print(f"{m['mac']}: ESPN'de bulunamadı")
                continue
            st = ev["status"]["type"]
            if ERTELENDI.search(st["name"]):
                if m.get("durum") != "ertelendi":
                    m["durum"] = "ertelendi"; degisti = True
                print(f"{m['mac']}: ertelendi/iptal ({st['name']})")
                continue
            if st.get("state") != "post" or not st.get("completed", True):
                print(f"{m['mac']}: devam ediyor ({st['name']}), tahmini bitiş {tahmini_bitis(ev)}")
                continue
            sk = skorlar(ev)
            if not sk:
                print(f"{m['mac']}: skor okunamadı"); continue
            h, a, ih, ia = sk
            ok = degerlendir(m["tahmin"], h, a, ih, ia)
            if ok is None:
                print(f"{m['mac']}: '{m['tahmin']}' otomatik değerlendirilemedi ({h}-{a})")
                continue
            m["sonuc"] = "tuttu" if ok else "yatti"
            m["skor"] = f"{h}-{a}" + (f" (İY {ih}-{ia})" if ih is not None else "")
            m["sonuc_kaynak"] = "ESPN (otomatik)"
            m.pop("durum", None)
            degisti = True
            print(f"{m['mac']}: {m['skor']} → {m['tahmin']} {m['sonuc'].upper()}")
        sonuclar = [m.get("sonuc") for m in k["maclar"]]
        yeni = "yatti" if "yatti" in sonuclar else "tuttu" if all(s == "tuttu" for s in sonuclar) else None
        if yeni:
            k["sonuc"] = yeni
            k["sonuc_kaynak"] = "ESPN (otomatik)"
            if not k.get("skor"):
                k["skor"] = "; ".join(re.sub(r"\s*–\s*", "–", m["mac"]) + " " + m["skor"]
                                      for m in k["maclar"] if m.get("skor"))
            degisti = True
            print(f"KUPON {k['tarih']} {k.get('saat', '')}: {yeni.upper()}")
    if degisti:
        with open(DOSYA, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.write("\n")
        sys.exit(10)


if __name__ == "__main__":
    main()
