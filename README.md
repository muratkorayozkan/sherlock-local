# Sherlock Local

Bilgisayarında çalışan, **Türkçe kullanıcı adı arama uygulaması**. Bir kullanıcı adını platformlar arasında arar, sonuçları tarayıcıda gösterir ve CSV olarak dışa aktarır.

![Sherlock Local demosu: isimden kullanıcı adı seçimi, sonuçta kaynak etiketi ve tarama karşılaştırması](docs/images/sherlock-local-demo.gif)

## Sherlock hakkında

Bu uygulamanın arama motoru **[sherlock-project/sherlock](https://github.com/sherlock-project/sherlock)** projesidir. Sherlock Local, Sherlock'un resmi ürünü veya resmi web arayüzü değildir; bağımsız bir yerel arayüzdür. Sherlock kodunu yeniden yazmaz: `sherlock-project==0.16.0` Python paketini ve bu paketle gelen platform tanımlarını kullanır. Sherlock, katkıda bulunanların geliştirdiği **MIT lisanslı** açık kaynak projedir. Atıf ve lisans ayrıntıları [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) dosyasındadır.

## Özellikler

- Türkçe, mobil ekranlara uyumlu tarayıcı arayüzü.
- Popüler platformlar, tüm platformlar veya tek tek platform seçimi.
- Canlı ilerleme, platform başına durum ve yanıt süresi.
- Bulundu / bulunamadı / kontrol edilemedi filtreleri ve sonuçlarda arama.
- Taramayı gerçekten sonlandıran **Durdur** düğmesi.
- Excel ile uyumlu UTF-8 BOM içeren CSV indirme.
- Aynı tarayıcı sekmesi yenilendiğinde devam eden aramaya geri dönme.
- Yalnızca `127.0.0.1` üzerinde çalışma ve isteğe bağlı tarama kaydı.

## 0.2 yenilikleri

- **Gerekçe:** Her sonuç, eşleşme kararını veya zaman aşımı, istek sınırı ve bağlantı hatası gibi doğrulama sorunlarını açıklar. CSV, varsa HTTP durumunu ve satırın katalog sürümünü içerir.
- **Yeniden kontrol:** Sonuç satırlarını seçerek veya **Belirsiz sonuçları yeniden kontrol et** ile taramayı daralt. Yeni yanıtlar eski satırların yerini alır, diğer sonuçlar korunur.
- **Katalog:** **Kataloğu güncelle**, resmi Sherlock kaynağındaki mevcut platformlarla uyumlu metin eşleştirme kurallarını indirir. Paketle gelen platform adresleri, istek yöntemleri ve platform listesi korunur. Önceki sürüme dönülebilir.
- **Karşılaştırma:** **Taramayı kaydet** ile taramayı tarayıcıya kaydet. Aynı kullanıcı adına ait iki kaydı tarih sırasıyla seçerek durum değişikliklerini karşılaştır. Bir platform taramalardan birinde yer almıyorsa sonuç **Kontrol edilmedi** olarak gösterilir. En fazla 20 kayıt saklanır ve kayıtları silebilirsin. Tarayıcı profili veya yerel port değişirse mevcut kayıtlar o oturuma taşınmaz.

## Windows'ta başlatma

64 bit Windows için [en güncel sürümden](https://github.com/muratkorayozkan/sherlock-local/releases/latest) `SherlockLocal-0.4.0-Windows-x64-Setup.exe` dosyasını indir ve aç. Kurulum kendi Windows hesabına yapılır. Python kurulumu ve yönetici yetkisi gerekmez. Sonrasında Başlat menüsünden **Sherlock Local** uygulamasını açabilirsin.

Kurulum dosyası dijital olarak imzalanmamıştır. Sürümdeki SHA-256 dosyası ile indirdiğin dosyanın özetini karşılaştırabilirsin. Uygulamayı kaldırmak için aynı kurulum dosyasını PowerShell'de `--uninstall` ile çalıştır. Bu işlem tarayıcıdaki tarama kayıtlarını silmez.

### Kaynak koddan başlatma

Ön koşul: **Python 3.10 veya üzeri** ([python.org](https://www.python.org/downloads/)). Python kurulumunda Python launcher veya PATH seçeneğini etkinleştir.

```powershell
git clone https://github.com/muratkorayozkan/sherlock-local.git
cd sherlock-local
.\start.cmd
```

Alternatif olarak klasördeki **start.cmd** dosyasına çift tıkla. İlk çalıştırma proje içinde `.venv` oluşturur ve bağımlılıkları internetten kurar. Sonraki çalıştırmalarda mevcut ortam kullanılır. Tarayıcı otomatik açılır:

**http://127.0.0.1:8765**

Kapatmak için terminalde **Ctrl+C** kullan. Sunucu kapanırken çalışan tarama da durdurulur. PowerShell betiği yürütme kısıtlamaları için `start.cmd`, yalnızca kendi alt sürecinde `ExecutionPolicy Bypass` kullanır; sistem ayarını değiştirmez.

Başka port veya tarayıcı açmadan başlatma:

```powershell
.\start.cmd -Port 8766 -NoBrowser
```

### Elle kurulum / macOS / Linux

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate
python -m pip install .
python -m sherlock_local
```

Ortamı yenilemek için uygulama kapalıyken `.venv` içindeki Python ile `python -m pip install --upgrade .` çalıştır. Kaynak klasörün dışında çalıştırmak istiyorsan paketi yeniden kur; geliştirme sırasında `pip install -e ".[dev]"` kullanabilirsin.

## Kullanım

**Ad ve soyadla ara** bölümünde bir isim girerek olası kullanıcı adları oluşturabilirsin. Örneğin `Deniz Yılmaz` için `denizyilmaz`, `deniz.yilmaz` ve `dyilmaz` gibi öneriler çıkar. Öneriler yerel olarak üretilir. **GitHub’da ada göre ara** düğmesi adı GitHub’a gönderir ve herkese açık profil adlarından en fazla on olası eşleşme döndürür. Önerilen veya bulunan bir kullanıcı adını seçip platform aramasını başlatabilirsin.

Tarama, zaman aşımı veya geçici sunucu hatası alan en fazla sekiz platformu kısa bir beklemeden sonra birer kez yeniden kontrol eder. Bot engeli ve istek sınırı yanıtları belirsiz olarak kalır.

Sonuç başlığında kullanıcı adını elle mi girdiğini, isimden üretilen önerilerden mi seçtiğini, yoksa GitHub ad aramasında mı bulduğunu görebilirsin. Bu kaynak yeniden kontrol, kayıt ve CSV indirmede korunur. Eski taramalarda kaynak bilgisi bulunmayabilir.

**Araştırma kaynakları** bölümü, [cipher387 OSINT koleksiyonunun](https://github.com/cipher387/osint_stuff_tool_collection) kullanıcı adları, arama motorları, web arşivleri ve belge bölümlerine bağlantı verir. Bağlantılar GitHub’da açılır ve tarama girdilerini taşımaz.

- İsim önerileri, örneğin `deniz.yılmaz` ile `deniz.yilmaz` gibi özgün karakterli ve sadeleştirilmiş kullanıcı adlarını ayrı gösterir.
- **Arşivde ara**, bulunan profilin adresini Wayback Machine’de açar.
- **Web’de kontrol et**, doğrulanamayan sonuç için kullanıcı adı ve platform adıyla Google araması açar.

Bu iki sonuç bağlantısı yalnızca tıklandığında ilgili dış hizmeti açar.

- **İnceleme:** Tamamlanmış bir taramanın satırında değerlendirme, not ve kaynak bağlantısı kaydet. Tarama kayıtlıysa düzenlemeler tarayıcıya hemen yazılır. Kayıtlı taramayı **Önceki kaydı aç** ile tekrar açabilirsin. Uygulamanın CSV düğmesi otomatik tarama sonucunu ve inceleme alanlarını birlikte dışa aktarır.
- **Aday karşılaştırması:** Farklı kullanıcı adlarına ait iki veya üç taramayı kaydet ve **Adayları karşılaştır** ile platform tablosunu aç. Bir taramada yer almayan platform **Kontrol edilmedi** olarak görünür.
- **Biçim önizlemesi:** Aramadan önce **Platform biçimlerini kontrol et** düğmesiyle seçili platformların katalog kurallarını yerelde kontrol et. Biçime uymak profilin varlığını göstermez.

**Koleksiyonlar ve inceleme panosu** bölümünde kayıtlı taramalara koleksiyon adı ve virgülle ayrılmış etiketler ekleyebilirsin. Koleksiyon veya etikete göre filtrele, iki tarama seç ve açıklamalı bir bağlantı kur. Panodaki tarama düğmesi ilgili kaydı açar. Koleksiyonlar, etiketler ve elle eklenen bağlantılar aynı tarayıcıda saklanır. Tasarıma [Linkwarden](https://github.com/linkwarden/linkwarden) ve [draw.io](https://github.com/jgraph/drawio) ilham verdi.

1. Profil URL'si yerine kullanıcı adını yaz. Başındaki `@` işaretini ekleme.
2. Popüler platformları kullan veya **Platformları seç** bölümünden listeyi düzenle.
3. **Aramayı başlat** düğmesine bas. Başka arama başlatmadan önce mevcut aramayı tamamla veya durdur.
4. Sonuçları filtrele, bulunan profil bağlantılarını aç veya CSV indir.

Kullanıcı adı: 1–64 karakter; harf, rakam, alt çizgi, nokta ve tire. İlk karakter harf, rakam veya alt çizgi olmalıdır. Bazı platformların daha dar kuralları vardır; bu durumda sonuç **kontrol edilemedi** olarak görünür.

## Sonuçların anlamı ve sınırlar

- **Bulundu:** Sherlock'un platform tanımına göre profil var görünüyor; kaynakta doğrula.
- **Bulunamadı:** Sherlock bu platformda kullanıcı adı tespit etmedi.
- **Kontrol edilemedi:** Zaman aşımı, ağ hatası, bot engeli veya platforma uygun olmayan ad. Bu durum hesabın bulunmadığı anlamına gelmez.

Aynı kullanıcı adı, hesapların aynı kişiye ait olduğunu kanıtlamaz. Platform değişiklikleri yanlış pozitif veya yanlış negatif üretebilir. Bu sürüm, açılışta dış sunucudan veri indirmek yerine Sherlock **0.16.0 ile paketlenmiş 394 adet yetişkin içerik olarak işaretlenmemiş platform tanımını** kullanır. Tanımlar güncel platform davranışlarından geri kalabilir; Sherlock'un güncel çevrimiçi kataloğu ve dışlama listesi bu sürümde otomatik alınmaz. Paket yükseltmesi entegrasyon testlerinden geçirilmelidir.

Her istek için süre sınırı 3–60 saniye, bütün tarama için 10 dakikadır. Tek seferde bir tarama yürütülür. Sunucu, son 20 taramayı uygulama kapanana kadar bellekte tutar. Açıkça kaydettiğin taramalar tarayıcıda kalır. Sekmede devam eden aramanın rastgele kimliği `sessionStorage` içinde tutulur. İndirilen CSV dosyaları bilgisayarında kalır. Uygulama sorguları platformlara gönderir; platformlar normal ağ isteği bilgilerini görebilir.

## Geliştirme ve test

Windows kurulum dosyasını yeniden üretmek için 64 bit Windows üzerinde Python 3.11+ ile proje ve derleme bağımlılıklarını kur:

```powershell
python -m pip install . -r requirements-build.txt
.\scripts\build-windows.ps1
```

Kurulum dosyası `dist` klasöründe oluşur.
Bütün kurulum akışını geçici bir kullanıcı klasöründe doğrulamak için `python scripts/smoke-windows.py dist/SherlockLocal-0.4.0-Windows-x64-Setup.exe` komutunu çalıştır. Bu kontrol gerçek bir GitHub araması yapar ve internet bağlantısı gerektirir.

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
node --check sherlock_local/static/app.js
```

Node.js yalnızca isteğe bağlı JavaScript sözdizimi kontrolü içindir; uygulamayı çalıştırmak için gerekmez. Testler gerçek Sherlock motorunu kontrollü yerel HTTP sunucusuyla doğrular; normal test paketi sosyal ağlara istek göndermez.

### Yapı

| Dosya | İşlev |
| --- | --- |
| `sherlock_local/app.py` | FastAPI, doğrulama ve CSV |
| `sherlock_local/jobs.py` | Alt süreçler, ilerleme, iptal ve bellek sınırı |
| `sherlock_local/worker.py` | Gerçek Sherlock motoru ve JSON satır protokolü |
| `sherlock_local/catalog.py` | Paket içindeki platform tanımları |
| `sherlock_local/static/` | Derleme gerektirmeyen HTML, CSS, JavaScript |

## Lisans

Sherlock Local, [MIT](LICENSE) lisansı altındadır. Sherlock ve diğer bağımlılıkların lisansları kendilerine aittir.
