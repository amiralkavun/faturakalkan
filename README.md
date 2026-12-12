# 🛡️ FaturaKalkan — Güvenli Fatura Takip ve Gelir-Gider Analiz Sistemi

**Siber Güvenliğe Giriş — Dönem Projesi**
Kadir Kerim Çakay (23010310020) · Yusuf Emre Ayhan (24640310020)

FaturaKalkan; elektrik, su, doğalgaz, internet, telefon ve kira faturalarınızı ve gelir-gider işlemlerinizi **güvenli** biçimde takip eden bir web uygulamasıdır. İki eksende değerlendirilir:

1. **Güvenli uygulama tasarımı:** Argon2id parola saklama, TOTP 2FA, brute-force ve password spraying koruması, CSRF / XSS / SQL injection / IDOR korumaları, güvenli ve şifreli dosya yükleme, hassas alanların şifrelenmesi, hash zincirli değiştirilemez denetim kaydı.
2. **Akıllı tespit sistemi:** Kural motoru + makine öğrenmesi (Logistic Regression, Random Forest, Isolation Forest) ile şüpheli işlem ve anormal fatura tespiti; giriş saldırılarını tespit edip hesabı/IP'yi geçici olarak engelleyen izleme modülü.

Ayrıca sisteme karşı gerçek saldırı senaryoları çalıştıran bir **saldırı simülasyonu** vardır.

![Panel](docs/ekran_goruntuleri/05_ana_panel.png)

## Hızlı başlangıç

| İşletim sistemi | Ne yapılır? |
|---|---|
| **Windows** | `baslat.bat` dosyasına çift tıklayın. |
| **macOS / Linux** | Terminalde `./baslat.sh` |

Tek gereksinim **Python 3.12 veya üstü**dür (Windows'ta kurulumda "Add python.exe to PATH" işaretlenmelidir). Docker, ayrı veritabanı sunucusu veya npm gerekmez; uygulama kurulumdan sonra internet bağlantısı olmadan çalışır.

İlk çalıştırmada betik sırasıyla: sanal ortamı (`.venv`) kurar ve paketleri yükler → model yoksa sentetik veriyi üretip modeli eğitir → anahtarları, veritabanını ve demo verisini oluşturur → uygulamayı **http://127.0.0.1:5000** adresinde başlatıp tarayıcıyı açar. İlk kurulum internet hızına göre birkaç dakika sürer; sonraki açılışlar birkaç saniyedir.

### Demo hesaplar

| Kullanıcı | Parola | Rol | İçerik |
|---|---|---|---|
| `admin` | `Kalkan!Yonetim2026` | admin | Yönetim paneli: kullanıcılar, güvenlik izleme, denetim kaydı, model |
| `demo` | `Fatura!Takip2026` | user | 12 aylık fatura ve işlem geçmişi, şüpheli işlemler, anormal faturalar |
| `demo2` | `Butce!Plan2026` | user | İkinci kullanıcı (IDOR denemeleri ve sunum için) |

> Bu parolalar yalnızca yerel demo içindir. Demo verisini sıfırlamak için uygulamayı kapatıp `instance/` klasörünü silin ve `baslat` betiğini tekrar çalıştırın.

## Özellikler

- **Panel:** Bu ayın gelir/gider/net tutarı, son 12 ay grafiği, kategori dağılımı, yaklaşan ve gecikmiş faturalar, açık güvenlik uyarıları
- **Faturalar:** Filtreleme, ekleme/düzenleme, şifreli ek yükleme/indirme, "ödendi" işaretleme (otomatik gider işlemi oluşur), gecikmiş durum, türe göre 12 aylık grafik
- **İşlemler:** Filtreler, manuel ekleme, CSV içe aktarma ([örnek şablon](app/static/ornek/islem_sablonu.csv)), riskli işlemler kırmızı rozetle
- **Analiz ve raporlar:** Aylık özet, kategori karşılaştırması, en çok harcama yapılan işyerleri, fatura türlerinin yıllık toplamı, aylık CSV dışa aktarma
- **Uyarılar:** Neden şüpheli bulunduğu (kurallar + model olasılığı + en etkili özellikler), "Bu işlemi ben yaptım / Bu işlem bana ait değil" geri bildirimi
- **Güvenlik ayarları:** 2FA (QR kod), parola değiştirme, son 10 giriş
- **Admin:** Kullanıcılar (kilitle/aç, rol), güvenlik izleme (giriş denemeleri, engelli IP'ler, kilitli hesaplar), denetim kaydı + **Bütünlüğü doğrula**, model metrikleri ve ROC eğrisi

## Güvenlik önlemleri (özet)

| # | Tehdit | Önlem |
|---|---|---|
| G1 | Parola sızıntısı | Argon2id; en az 10 karakter, büyük/küçük harf, rakam, en yaygın 1000 paroladan biri olamaz |
| G2 | Brute-force | 10 dk'da 5 başarısız deneme → hesap 15 dk kilit; aynı hata mesajı ve sabit süreli cevap |
| G3 | Password spraying | Aynı IP'den 10 dk'da 5 farklı kullanıcı adı → IP 30 dk engel |
| G4 | Hesap ele geçirme | TOTP 2FA, yeni IP'den girişte uyarı |
| G5 | Oturum ele geçirme | Girişte oturum yenileme, HttpOnly + SameSite çerez, 30 dk hareketsizlik zaman aşımı |
| G6 | CSRF | Tüm POST formlarında token; durum değiştiren işlem GET ile yapılamaz |
| G7 | SQL injection | Sadece ORM / parametreli sorgu |
| G8 | XSS | Jinja2 otomatik kaçışlama + Content-Security-Policy (satır içi script yok) |
| G9 | IDOR | Her sorgu `user_id = current_user.id` ile filtrelenir → başkasının kaydı 404 |
| G10 | Zararlı dosya | Uzantı + dosya imzası, 5 MB, rastgele dosya adı, Fernet ile şifreli saklama |
| G11 | Hassas veri | Abone no ve 2FA secret şifreli; anahtarlar `instance/` altında, repoda değil |
| G12 | Clickjacking vb. | `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, debug kapalı |
| G13 | Kayıt manipülasyonu | SHA-256 hash zincirli denetim kaydı |
| G14 | Yetki yükseltme | Rol değişikliği sadece admin tarafından, denetim kaydıyla |

Ayrıntılar: [docs/mimari.md](docs/mimari.md) ve [docs/LEARNING.md](docs/LEARNING.md).

## Sonuçlar

Değerler `reports/` altındaki gerçek çıktılardan alınmıştır (test seti: %30, stratified, seed 42).

| İşlem tespiti (19.020 işlem, 505 dolandırıcılık) | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| Sahte model (her şeye "normal") — accuracy 0,9734 | 0,0000 | 0,0000 | 0,0000 | 0,5000 |
| Logistic Regression | 0,3842 | 0,9267 | 0,5432 | 0,9858 |
| Random Forest | 0,8966 | 0,8931 | 0,8948 | 0,9919 |
| Isolation Forest | 0,5581 | 0,5802 | 0,5689 | 0,9555 |
| Kural motoru | 0,7959 | 0,5327 | 0,6382 | 0,7646 |
| **Hibrit (kural VEYA RF)** | **0,8333** | **0,9010** | **0,8658** | **0,9897** |

- Kalite eşikleri (testle korunur): hibrit F1 ≥ 0,80 ✔, Random Forest ROC-AUC ≥ 0,90 ✔
- **Saldırı simülasyonu:** 9/9 güvenlik senaryosu engellendi; eğitimde görülmemiş veriyle üretilen 300 sahte işlem/faturanın 281'i (%93,7) tespit edildi. Ayrıntı: [reports/saldiri_simulasyonu.md](reports/saldiri_simulasyonu.md)
- Tüm metrikler: [reports/metrics.md](reports/metrics.md) · senaryo bazında: [reports/scenario_detection.md](reports/scenario_detection.md) · hata analizi: [reports/error_analysis.md](reports/error_analysis.md)

## Komutlar

Komutlar proje klasöründe, sanal ortamın Python'u ile çalıştırılır (Windows: `.venv\Scripts\python`, macOS/Linux: `.venv/bin/python`).

```
python -m ml.generate_data --seed 42      # etiketli sentetik veri → ml/data/
python -m ml.train                        # modelleri eğitir → models/fraud_model.joblib
python -m ml.evaluate                     # metrikler ve grafikler → reports/
python -m scripts.saldiri_simulasyonu     # saldırı simülasyonu → reports/saldiri_simulasyonu.md
python -m scripts.demo_verisi             # demo kullanıcıları (veritabanı boşsa)
pytest                                    # tüm testler (önce: pip install -r requirements-dev.txt)
python run.py --no-browser                # uygulamayı tarayıcı açmadan başlat
```

Ekran görüntülerini yeniden üretmek için (geliştirme aracı): `pip install -r requirements-dev.txt`, `python -m playwright install chromium`, `python -m scripts.ekran_goruntuleri`.

## Klasör yapısı

```
app/                 Flask uygulaması
  security/          parola, 2FA, şifreleme, dosya yükleme, denetim kaydı, başlıklar, yetki
  detection/         özellikler, kurallar, model, tespit motoru, giriş saldırısı izleme
  blueprints/        auth, dashboard, invoices, transactions, reports, alerts, admin
  templates/ static/ arayüz (Bootstrap 5 ve Chart.js yerel kopya, CDN yok)
ml/                  veri üreticisi, eğitim, değerlendirme
scripts/             demo verisi, saldırı simülasyonu, ekran görüntüleri
models/              eğitilmiş model (repoda)
reports/             metrikler, grafikler, simülasyon sonuçları (repoda)
tests/               pytest testleri
docs/                mimari, öğrenme dokümanı, rapor materyalleri, ekran görüntüleri
instance/            veritabanı, anahtarlar, şifreli ekler (repoda DEĞİL)
```

## Sınırlılıklar

- Veri **sentetiktir**; gerçek banka verisi kişisel veri olduğu için kullanılmadı. Sonuçlar, gerçek dolandırıcılık davranışına göre iyimser olabilir.
- Uygulama yerel çalışmak için tasarlandı; üretim ortamında HTTPS (ters vekil sunucu) ve `SESSION_COOKIE_SECURE=1` gerekir.
- Geliştirme sunucusu (Flask) kullanılır; çok kullanıcılı üretim için WSGI sunucusu (ör. waitress, gunicorn) önerilir.

## Dokümanlar

- [docs/mimari.md](docs/mimari.md) — mimari ve veri akışı diyagramları
- [docs/LEARNING.md](docs/LEARNING.md) — projeyi öğrenme ve sunum rehberi
- [docs/RAPOR_MATERYALLERI.md](docs/RAPOR_MATERYALLERI.md) — ders raporu için ham madde
- [docs/ekran_goruntuleri/](docs/ekran_goruntuleri/README.md) — ekran görüntüleri
- [docs/PROGRESS.md](docs/PROGRESS.md) — geliştirme kaydı ve kararlar

Lisans: [MIT](LICENSE)
