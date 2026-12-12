# -*- coding: utf-8 -*-
"""
Her analiz edilen maç için ayrı bir sayfa üretir (Google'da tek tek çıkması için).

Kullanım:  python3 sayfalar.py <çıktı klasörü> <site adresi>
  - coupons.json'daki analizli kupon maçlarını ve günün maçlarını okur.
  - Günün maçları her gün yenilendiği için eski günlerin analizlerini maclar.json'da saklar
    (yayın işi bu dosyayı depoya kaydeder).
  - <çıktı>/mac/<tarih>-<ev>-<deplasman>/index.html sayfalarını, <çıktı>/mac/index.html
    listesini, ortak mac.css / mac.js dosyalarını ve sitemap.xml'i yazar.
"""
import html, json, os, re, sys, unicodedata
from datetime import date

OUT = sys.argv[1] if len(sys.argv) > 1 else "_site"
SITE = (sys.argv[2] if len(sys.argv) > 2 else "https://plaxyos.github.io/sayonara-analiz").rstrip("/")
KANAL = "https://t.me/SayonaraAnaliz"
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)


def slug(s):
    s = str(s).replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("çğıöşü", "cgiosu"))
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def takimlar(mac):
    p = re.split(r"\s*–\s*|\s+-\s+", str(mac))
    return (p[0].strip(), p[1].strip()) if len(p) > 1 else (p[0].strip(), "")


def tr_tarih(t):
    try:
        y, m, d = map(int, t.split("-"))
        return f"{d} {AYLAR[m - 1]} {y}"
    except Exception:
        return t


def oran(v):
    try:
        return f"{float(v):.2f}".replace(".", ",")
    except Exception:
        return ""


def https(u):
    return isinstance(u, str) and u.startswith("https://")


# ---------------------------------------------------------------- veriler
d = json.load(open("coupons.json", encoding="utf-8"))
try:
    arsiv = json.load(open("maclar.json", encoding="utf-8"))
except Exception:
    arsiv = {"maclar": []}

g = d.get("gunun_maclari") or {}
bilinen = {(m["tarih"], m["mac"]) for m in arsiv["maclar"]}
for m in g.get("maclar", []):
    if g.get("tarih") and m.get("mac") and (m.get("notlar") or m.get("yorum")):
        kayit = {"tarih": g["tarih"], **m}
        if (g["tarih"], m["mac"]) in bilinen:
            arsiv["maclar"] = [kayit if (x["tarih"], x["mac"]) == (g["tarih"], m["mac"]) else x for x in arsiv["maclar"]]
        else:
            arsiv["maclar"].append(kayit)
arsiv["maclar"].sort(key=lambda x: (x["tarih"], x.get("saat", "")), reverse=True)
with open("maclar.json", "w", encoding="utf-8") as f:
    json.dump(arsiv, f, ensure_ascii=False, indent=2)
    f.write("\n")

sayfalar = {}
for m in arsiv["maclar"]:
    s = f"{m['tarih']}-{slug(m['mac'])}"
    sayfalar[s] = {"tarih": m["tarih"], "saat": m.get("saat", ""), "mac": m["mac"], "lig": m.get("lig", ""),
                   "notlar": m.get("notlar") or [], "yorum": m.get("yorum", ""), "kaynak": m.get("kaynak") or []}
for k in d.get("kuponlar", []):
    for m in k.get("maclar", []):
        if not m.get("detay"):
            continue
        s = f"{k['tarih']}-{slug(m['mac'])}"
        p = sayfalar.setdefault(s, {"tarih": k["tarih"], "saat": m.get("saat") or k.get("saat", ""), "mac": m["mac"],
                                    "lig": m.get("lig", ""), "notlar": [], "yorum": "", "kaynak": []})
        p["lig"] = p["lig"] or m.get("lig", "")
        p["kupon"] = {"tahmin": m.get("tahmin", ""), "oran": m.get("oran"), "sonuc": m.get("sonuc") or k.get("sonuc", "bekliyor"),
                      "skor": m.get("skor", ""), "kaynak": k.get("kaynak", ""), "kombine": len(k["maclar"]) > 1,
                      "notlar": m["detay"].get("notlar") or [], "uyari": m["detay"].get("uyari", "")}
        if not p["kaynak"]:
            p["kaynak"] = m["detay"].get("kaynak") or []

# ---------------------------------------------------------------- ortak dosyalar
idx = open("index.html", encoding="utf-8").read()
fontlar = "\n".join(re.findall(r"@font-face\{[^}]*\}", idx))
temalar = "\n".join(re.findall(r":root(?:\[data-theme=\"light\"\])?\{[^}]*\}", idx)[:2])

CSS = fontlar + "\n" + temalar + """
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;-webkit-text-size-adjust:100%}
a{color:var(--blue2)}
.wrap{max-width:860px;margin:0 auto;padding:0 20px}
header{border-bottom:1px solid var(--line);background:var(--top);position:sticky;top:0;backdrop-filter:blur(8px);z-index:5}
header .wrap{display:flex;align-items:center;justify-content:space-between;gap:12px;height:62px}
.brand{font-family:Saira,sans-serif;font-weight:700;letter-spacing:.14em;color:var(--ink);text-decoration:none;font-size:17px}
.brand small{display:block;font-size:10px;letter-spacing:.42em;color:var(--blue2);margin-top:-3px}
.btn{display:inline-flex;align-items:center;gap:8px;background:var(--blue);color:#fff;border-radius:10px;padding:9px 16px;font-weight:700;text-decoration:none;font-size:15px}
.btn:hover{background:var(--blue-h)}
.crumb{font-size:14px;color:var(--mute);margin:22px 0 8px}
.crumb a{color:var(--mute);text-decoration:none}.crumb a:hover{color:var(--ink)}
h1{font-family:Saira,sans-serif;font-size:clamp(28px,5vw,40px);line-height:1.15;margin:0 0 10px}
h2{font-family:Saira,sans-serif;font-size:22px;margin:34px 0 12px}
.meta{color:var(--mute);font-size:15px}
.board{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:14px;margin:24px 0 6px;padding:22px;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
.board .t{font-family:Saira,sans-serif;font-weight:700;font-size:clamp(17px,3.4vw,22px)}
.board .t:last-child{text-align:right}
.board .s{text-align:center;font-family:Saira,sans-serif}
.board .s b{display:block;font-size:clamp(30px,7vw,44px);line-height:1;font-variant-numeric:tabular-nums}
.board .s small{display:block;margin-top:6px;font-size:13px;font-weight:700;letter-spacing:.04em;color:var(--mute)}
.board .s small.on{color:var(--loss)}
.evs{list-style:none;padding:0;margin:0 0 6px;font-size:14px;color:var(--mute)}
.evs li{padding:3px 0}.evs b{color:var(--ink);font-variant-numeric:tabular-nums;margin-right:6px}
.ticket{--tp:#141413;--ti:#f3ead0;--tg:#e3cf8c;--tb:#2e2816;--tw:#5fe0a0;--tl:#ff7d8e}
:root[data-theme="light"] .ticket{--tp:#fbf7ea;--ti:#2a2410;--tg:#7d6a2b;--tb:#f0e7c8;--tw:#14834c;--tl:#c4243a}
:root[data-theme="light"] .pick.w{background:#dff1e6;color:#14834c}:root[data-theme="light"] .pick.l{background:#fbe1e4;color:#c4243a}
:root[data-theme="light"] .ticket ul{color:#4a4230}:root[data-theme="light"] .ticket .warn{background:#f6e7c2;color:#6b4e0e}
.ticket{margin-top:22px;border:1px solid #c9b46f;border-radius:16px;background:var(--tp);color:var(--ti);padding:20px 22px}
.ticket h2{margin:0 0 12px;color:var(--tg);font-size:20px}
.ticket .row{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px}
.pick{background:var(--tb);color:var(--tg);font-weight:700;border-radius:8px;padding:6px 12px}
.pick.w{background:#123d2a;color:#5fe0a0}.pick.l{background:#45161f;color:#ff7d8e}
.odd{font-family:Saira,sans-serif;font-size:24px;font-weight:700;color:var(--tg)}
.res{font-weight:700;font-size:14px;border:2px solid currentColor;border-radius:6px;padding:2px 8px}
.res.w{color:var(--tw)}.res.l{color:var(--tl)}.res.p{color:#c9b46f}
.ticket ul{margin:14px 0 0;padding-left:1.1em;color:#ddd3b8}
.ticket .warn{background:#3d2f12;color:#ffd88a;border-radius:8px;padding:8px 10px;font-weight:600}
.ticket a{color:var(--tg)}
.notes{padding-left:1.1em;margin:0;display:grid;gap:8px}
.yorum{margin-top:14px;padding:14px 16px;border-left:3px solid var(--sakura);background:var(--panel);border-radius:0 10px 10px 0}
.yorum b{display:block;font-size:13px;color:var(--sakura);letter-spacing:.04em;margin-bottom:4px}
.srcs{display:flex;flex-wrap:wrap;gap:8px 18px;margin-top:14px;font-size:15px}
.list{list-style:none;padding:0;margin:0;border-top:1px solid var(--line)}
.list a{display:flex;justify-content:space-between;gap:12px;padding:13px 4px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.list a:hover span{text-decoration:underline}
.list small{color:var(--mute);white-space:nowrap}
.day{margin:26px 0 10px;font-size:15px;color:var(--mute);font-weight:700}
.cta{margin:38px 0;padding:22px;border-radius:16px;background:var(--panel2);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px}
.cta p{margin:0;font-weight:600}
footer{border-top:1px solid var(--line);margin-top:40px;padding:24px 0 40px;font-size:13px;color:var(--mute)}
footer p{margin:6px 0}
@media(max-width:560px){.board{padding:16px;gap:8px}.cta{padding:18px}}
"""

JS = r"""(function(){try{var t=localStorage.getItem("tema");if(t==="acik"||(t==="cihaz"&&matchMedia("(prefers-color-scheme: light)").matches))document.documentElement.dataset.theme="light"}catch(e){}})();
document.addEventListener("DOMContentLoaded",function(){
var b=document.getElementById("board");if(!b)return;
var SLUG={"şampiyonlar ligi":"uefa.champions","avrupa ligi":"uefa.europa","konferans ligi":"uefa.europa.conf","premier lig":"eng.1","la liga":"esp.1","segunda división":"esp.2","serie a":"ita.1","bundesliga":"ger.1","ligue 1":"fra.1","süper lig":"tur.1","eredivisie":"ned.1","liga portugal":"por.1"};
var ALL=["uefa.champions","uefa.europa","uefa.europa.conf","tur.1","eng.1","esp.1","ita.1","ger.1","fra.1","esp.2","ned.1","por.1"];
var STOP={fc:1,cf:1,vfb:1,sc:1,ac:1,as:1,cd:1,ud:1,sd:1,rc:1,club:1,de:1,afc:1,sk:1,fk:1,bk:1,sv:1,rcd:1,ca:1};
var AL={munih:"munich",rennes:"rennais",marsilya:"marseille",lizbon:"lisbon",inter:"internazionale",milano:"milan"};
function toks(s){return String(s).toLocaleLowerCase("tr").replace(/ı/g,"i").normalize("NFD").replace(/[̀-ͯ]/g,"").replace(/[^a-z0-9 ]/g," ").split(/\s+/).filter(function(w){return w.length>2&&!STOP[w]}).map(function(w){return AL[w]||w})}
function same(a,c){var x=toks(a),y=toks(c);return x.some(function(p){return y.some(function(q){return p.indexOf(q)===0||q.indexOf(p)===0})})}
var H=b.dataset.ev,A=b.dataset.dep,ymd=b.dataset.tarih.replace(/-/g,""),sl=SLUG[(b.dataset.lig||"").toLocaleLowerCase("tr")];
var hs=b.querySelector("[data-h]"),as=b.querySelector("[data-a]"),st=b.querySelector("[data-st]"),ev=document.getElementById("evs");
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function load(){Promise.all((sl?[sl]:ALL).map(function(s){return fetch("https://site.web.api.espn.com/apis/site/v2/sports/soccer/"+s+"/scoreboard?dates="+ymd).then(function(r){return r.ok?r.json():{}}).catch(function(){return{}})}))
.then(function(bs){var e=null;bs.forEach(function(x){(x.events||[]).forEach(function(v){var c=v.competitions[0].competitors,h=c.filter(function(t){return t.homeAway==="home"})[0],a=c.filter(function(t){return t.homeAway==="away"})[0];if(h&&a&&same(H,h.team.displayName)&&same(A,a.team.displayName))e=v})});
if(!e)return;var c=e.competitions[0],h=c.competitors.filter(function(t){return t.homeAway==="home"})[0],a=c.competitors.filter(function(t){return t.homeAway==="away"})[0],s=e.status.type;
if(s.state!=="pre"){hs.textContent=h.score;as.textContent=a.score}
st.className=s.state==="in"?"on":"";
st.textContent=s.state==="in"?(s.name==="STATUS_HALFTIME"?"DEVRE ARASI":"CANLI · "+String(e.status.displayClock||"").replace(/'/g,"")+"'"):s.state==="post"?"MAÇ SONU":/POSTPONED|CANCELED/.test(s.name)?"ERTELENDİ":new Date(e.date).toLocaleTimeString("tr-TR",{hour:"2-digit",minute:"2-digit",timeZone:"Europe/Istanbul"});
var g=(c.details||[]).filter(function(x){return x.scoringPlay||/Red/.test((x.type||{}).text||"")});
ev.innerHTML=g.map(function(x){var tm=(x.team||{}).id===h.team.id?h.team.shortDisplayName:a.team.shortDisplayName,ty=(x.type||{}).text||"",ic=x.scoringPlay?"⚽":"🟥",who=((x.athletesInvolved||[])[0]||{}).displayName||"";return"<li><b>"+esc((x.clock||{}).displayValue||"")+"</b>"+ic+" "+esc(who)+" <span>"+esc(tm)+"</span></li>"}).join("");
if(s.state==="in"||(s.state==="pre"&&Date.parse(e.date)-Date.now()<9e5))setTimeout(load,60000)})}
load()});
"""

os.makedirs(f"{OUT}/mac", exist_ok=True)
open(f"{OUT}/mac/mac.css", "w", encoding="utf-8").write(CSS)
open(f"{OUT}/mac/mac.js", "w", encoding="utf-8").write(JS)

CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\'; style-src \'self\'; '
       'font-src data:; img-src \'self\' data:; connect-src https://site.web.api.espn.com; object-src \'none\'; '
       'base-uri \'none\'; form-action \'none\'; upgrade-insecure-requests">')


def sablon(baslik, aciklama, yol, govde, kok, ek_head=""):
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
{CSP}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(baslik)}</title>
<meta name="description" content="{e(aciklama)}">
<link rel="canonical" href="{e(SITE + '/' + yol)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{e(baslik)}">
<meta property="og:description" content="{e(aciklama)}">
<meta property="og:url" content="{e(SITE + '/' + yol)}">
<meta property="og:image" content="{e(SITE + '/logo.png')}">
<meta name="theme-color" content="#0c0c0d">
<link rel="icon" href="{kok}icon.png">
<link rel="stylesheet" href="{kok}mac/mac.css">
<script src="{kok}mac/mac.js"></script>
{ek_head}</head>
<body>
<header><div class="wrap"><a class="brand" href="{kok}">SAYONARA<small>ANALİZ</small></a><a class="btn" href="{KANAL}" target="_blank" rel="noopener">Kanala katıl</a></div></header>
<main class="wrap">
{govde}
<div class="cta"><p><b>Yeni ve daha detaylı analizler Telegram'da.</b> Her kupon gerekçesiyle önce kanala düşer.</p><a class="btn" href="{KANAL}" target="_blank" rel="noopener">Telegram kanalına katıl</a></div>
</main>
<footer><div class="wrap">
<p><b>18 yaşından küçükler bahis oynayamaz.</b> Paylaşılan analiz ve tahminler bilgilendirme ve kişisel görüş niteliğindedir; kesin değildir, kazanç tavsiyesi değildir.</p>
<p>Sayonara Analiz bahis kabul etmez ve hiçbir bahis sitesine yönlendirmez. Kumar bağımlılık yapabilir; destek için Yeşilay Danışmanlık Hattı: <b>115</b>.</p>
<p><a href="{kok}">Ana sayfa</a> · <a href="{kok}mac/">Tüm maç analizleri</a> · <a href="{kok}#gecmis">Geçmiş kuponlar</a></p>
</div></footer>
</body>
</html>
"""


SONUC = {"tuttu": ("Tuttu", "w"), "yatti": ("Yattı", "l"), "bekliyor": ("Bekliyor", "p")}
gunler = {}
for s, p in sayfalar.items():
    gunler.setdefault(p["tarih"], []).append((s, p))

for s, p in sayfalar.items():
    ev, dep = takimlar(p["mac"])
    tarih = tr_tarih(p["tarih"])
    baslik = f"{p['mac']} tahmini ve maç analizi · {tarih}"
    ozet = (p["kupon"]["notlar"][0] if p.get("kupon") and p["kupon"]["notlar"] else (p["notlar"][0] if p["notlar"] else ""))
    aciklama = f"{p['mac']} ({p['lig'] or 'futbol'}, {tarih}{' ' + p['saat'] if p['saat'] else ''}) maç önü analizi: iki takımın son maçları, form ve gol sayıları. {ozet}"[:300]
    govde = [f'<p class="crumb"><a href="../../">Ana sayfa</a> › <a href="../">Maç analizleri</a> › {e(p["mac"])}</p>',
             f"<h1>{e(p['mac'])} tahmini ve analizi</h1>",
             f'<p class="meta">{e(tarih)}{" · " + e(p["saat"]) if p["saat"] else ""}{" · " + e(p["lig"]) if p["lig"] else ""}</p>',
             f'<div class="board" id="board" data-ev="{e(ev)}" data-dep="{e(dep)}" data-tarih="{e(p["tarih"])}" data-lig="{e(p["lig"])}">'
             f'<span class="t">{e(ev)}</span><span class="s"><b><span data-h></span> – <span data-a></span></b><small data-st>{e(p["saat"] or "")}</small></span><span class="t">{e(dep)}</span></div>',
             '<ul class="evs" id="evs"></ul>']
    k = p.get("kupon")
    if k:
        t, c = SONUC.get(k["sonuc"], SONUC["bekliyor"])
        pc = " w" if k["sonuc"] == "tuttu" else " l" if k["sonuc"] == "yatti" else ""
        govde.append('<section class="ticket"><h2>Kupondaki tahmin</h2><div class="row">'
                     f'<span class="pick{pc}">{e(k["tahmin"])}</span><span class="odd">{e(oran(k["oran"]))}</span>'
                     f'<span class="res {c}">{t}</span>{" <span>Skor: " + e(k["skor"]) + "</span>" if k["skor"] else ""}</div>'
                     + (f'<p class="warn">{e(k["uyari"])}</p>' if k["uyari"] else "")
                     + ("<ul>" + "".join(f"<li>{e(n)}</li>" for n in k["notlar"]) + "</ul>" if k["notlar"] else "")
                     + (f'<p>{"Kombine kuponun parçası. " if k["kombine"] else ""}<a href="{e(k["kaynak"])}" target="_blank" rel="noopener">Kuponu kaynağında aç →</a></p>' if https(k["kaynak"]) else "")
                     + "</section>")
    if p["notlar"] or p["yorum"]:
        govde.append("<h2>Maç önü analiz</h2>")
        if p["notlar"]:
            govde.append('<ul class="notes">' + "".join(f"<li>{e(n)}</li>" for n in p["notlar"]) + "</ul>")
        if p["yorum"]:
            govde.append(f'<div class="yorum"><b>YORUM</b>{e(p["yorum"])}</div>')
    kay = [u for u in (p["kaynak"] if isinstance(p["kaynak"], list) else [p["kaynak"]]) if https(u)]
    if kay:
        ad = [ev, dep]
        govde.append('<div class="srcs">' + "".join(
            f'<a href="{e(u)}" target="_blank" rel="noopener nofollow">{e((ad[i] + " maçları") if len(kay) > 1 and i < 2 else "Kaynak")} →</a>'
            for i, u in enumerate(kay)) + "</div>")
    diger = [(s2, p2) for s2, p2 in gunler.get(p["tarih"], []) if s2 != s]
    if diger:
        govde.append(f"<h2>{e(tarih)} diğer maçlar</h2><ul class=\"list\">" + "".join(
            f'<li><a href="../{e(s2)}/"><span>{e(p2["mac"])}</span><small>{e(p2["saat"])}{" · " + e(p2["lig"]) if p2["lig"] else ""}</small></a></li>'
            for s2, p2 in sorted(diger, key=lambda x: x[1]["saat"])) + "</ul>")
    ld = {"@context": "https://schema.org", "@type": "SportsEvent", "name": p["mac"],
          "startDate": f"{p['tarih']}T{p['saat'] or '20:00'}:00+03:00", "sport": "Futbol",
          "homeTeam": {"@type": "SportsTeam", "name": ev}, "awayTeam": {"@type": "SportsTeam", "name": dep},
          "description": aciklama}
    if p["lig"]:
        ld["superEvent"] = {"@type": "SportsEvent", "name": p["lig"]}
    ek = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    os.makedirs(f"{OUT}/mac/{s}", exist_ok=True)
    open(f"{OUT}/mac/{s}/index.html", "w", encoding="utf-8").write(
        sablon(baslik, aciklama, f"mac/{s}/", "\n".join(govde), "../../", ek))

# Liste sayfası
liste = ['<p class="crumb"><a href="../">Ana sayfa</a> › Maç analizleri</p>', "<h1>Maç analizleri</h1>",
         '<p class="meta">Her maç için iki takımın son maçlarına, gol sayılarına ve forma dayanan maç önü analiz.</p>']
for t in sorted(gunler, reverse=True):
    liste.append(f'<p class="day">{e(tr_tarih(t))}</p><ul class="list">' + "".join(
        f'<li><a href="{e(s)}/"><span>{e(p["mac"])}{" · <b>Kupon</b>" if p.get("kupon") else ""}</span><small>{e(p["saat"])}{" · " + e(p["lig"]) if p["lig"] else ""}</small></a></li>'
        for s, p in sorted(gunler[t], key=lambda x: x[1]["saat"])) + "</ul>")
open(f"{OUT}/mac/index.html", "w", encoding="utf-8").write(
    sablon("Maç analizleri ve tahminler · Sayonara Analiz", "Günün maçları için form, gol sayıları ve son maçlara dayanan maç önü analizler ve kupon tahminleri.",
           "mac/", "\n".join(liste), "../"))

# Site haritası
bugun = date.today().isoformat()
urls = [(SITE + "/", bugun), (SITE + "/mac/", bugun)] + [(f"{SITE}/mac/{s}/", p["tarih"]) for s, p in sayfalar.items()]
with open(f"{OUT}/sitemap.xml", "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for u, t in urls:
        f.write(f"  <url><loc>{e(u)}</loc><lastmod>{t}</lastmod></url>\n")
    f.write("</urlset>\n")
print(f"{len(sayfalar)} maç sayfası yazıldı.")
