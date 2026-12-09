# Sayonara Analiz sitesini yayınlama

Site ücretsiz olarak GitHub Pages'te çalışır. Her 30 dakikada bir Telegram kanalındaki en yeni 5 gönderiyi kendiliğinden bulur: en yenisi üstteki "Günün kuponu" kartında, diğerleri "Önceki gönderiler" bölümünde görünür.

## Dosyalar

- `index.html`: sitenin kendisi
- `posts.json`: gösterilecek gönderi numaraları (kendiliğinden güncellenir)
- `guncelle.sh`: kanaldaki yeni gönderileri bulan küçük program
- `favicon.svg`: tarayıcı sekmesinde ve Google sonuçlarında görünen simge
- `.github/workflows/yayinla.yml`: siteyi yayınlayan, gönderileri güncelleyen ve Google için site haritası üreten iş

## 0. Telegram'da tek bir ayar (önemli)

Kanalda **İçeriği kaydetmeyi kısıtla** açıkken Telegram gönderilerin başka sitelerde gösterilmesine izin vermez; kartta yalnızca "Please open Telegram to view this post" yazar.

Kapatmak için: Telegram'da kanalı aç → kanal adına dokun → **Düzenle** → **Kanal türü** → **İçeriği kaydetmeyi kısıtla** seçeneğini kapat → kaydet.

## 1. GitHub hesabı ve depo

1. github.com adresinden ücretsiz bir hesap aç.
2. Sağ üstteki **+ → New repository**. Adı `sayonara-analiz` olsun, **Public** seçili kalsın, **Create repository**.

## 2. Dosyaları yükle

1. **uploading an existing file** bağlantısına tıkla. `index.html`, `posts.json`, `guncelle.sh` ve `favicon.svg` dosyalarını sürükleyip bırak, **Commit changes**.
2. **Add file → Create new file**. Dosya adı kutusuna tam olarak `.github/workflows/yayinla.yml` yaz, `yayinla.yml` dosyasının tüm içeriğini yapıştır, **Commit changes**.

## 3. Yayını aç

1. **Settings → Pages → Source**: **GitHub Actions**.
2. **Settings → Actions → General → Workflow permissions**: **Read and write permissions** seç, kaydet. (Gönderi listesinin kaydedilebilmesi için.)
3. **Actions** sekmesi → **Siteyi yayınla** → **Run workflow**. 1–2 dakikada yeşil tik çıkar.
4. Site adresi: `https://KULLANICIADIN.github.io/sayonara-analiz/`

## 4. Google'da çıkması için

1. search.google.com/search-console adresine Google hesabınla gir.
2. **Mülk ekle → URL ön eki**, sitenin tam adresini yaz.
3. Doğrulama yöntemi olarak **HTML dosyası**'nı seç ve verilen `google....html` dosyasını indir.
4. Bu dosyayı GitHub'daki depoya yükle (**Add file → Upload files**). Yayın birkaç dakikada yenilenir; sonra Search Console'da **Doğrula**'ya bas.
5. Sol menüden **Site haritaları**'na git, `sitemap.xml` yaz ve gönder.
6. Üstteki arama kutusuna site adresini yaz, **Dizine eklenmesini iste**'ye bas.

Genelde birkaç gün ile iki hafta içinde "Sayonara Analiz" aramasında çıkmaya başlar. Hızlandırmak için site adresini Telegram kanalının açıklamasına ve sosyal medya profillerine ekle.

## 5. Kendi alan adı (isteğe bağlı, ör. sayonaraanaliz.com)

1. **Settings → Pages → Custom domain** kutusuna alan adını yaz, kaydet.
2. Alan adını aldığın firmanın DNS ayarlarına ekle:
   - `A` kaydı, ad `@`: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` (dört ayrı kayıt)
   - `CNAME` kaydı, ad `www`: `KULLANICIADIN.github.io`
3. Birkaç saat sonra **Enforce HTTPS** kutusunu işaretle.
4. Search Console'a yeni adresi de 4. adımdaki gibi ekle. Site haritası ve Google etiketleri yeni adrese kendiliğinden geçer.

## Bilmen gerekenler

- Yeni bir kupon attıktan sonra sitede görünmesi en fazla yarım saat sürer.
- Kanalda hiç gönderi bulunamazsa kartta örnek bir kupon görünür.
