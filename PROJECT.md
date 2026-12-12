# FaturaKalkan — Güvenli Fatura Takip ve Gelir-Gider Analiz Sistemi

> Bu dosya projenin ana spesifikasyonudur. Claude Code bu projeyi **baştan sona otonom olarak** geliştirir. Geliştiriciler proje bitene kadar koda dokunmaz. Çalışma kuralları için **Bölüm 12**, Git kuralları için **Bölüm 11**, ders raporu için hazırlanacak materyaller için **Bölüm 13**, öğrenme dokümanı için **Bölüm 14** okunmalıdır.

---

## 1. Proje Bilgileri

| | |
|---|---|
| **Ders** | Siber Güvenliğe Giriş — Dönem Projesi |
| **Proje başlığı** | Güvenli Fatura Takip ve Gelir-Gider Analiz Sistemi |
| **Uygulama adı** | FaturaKalkan |
| **Öğrenciler** | Kadir Kerim Çakay — 23010310020 · Yusuf Emre Ayhan — 24640310020 |

### Amaç
Kullanıcıların faturalarını (elektrik, su, doğalgaz, internet, telefon, kira vb.) ve gelir-gider işlemlerini **güvenli** şekilde takip ettiği bir web uygulaması. Proje, siber güvenlik dersi kapsamında iki eksende değerlendirilir:

1. **Güvenli uygulama tasarımı:** Güçlü parola saklama, iki faktörlü doğrulama, brute-force koruması, CSRF/XSS/SQL injection/IDOR korumaları, güvenli dosya yükleme, hassas verilerin şifrelenmesi, değiştirilemez denetim kaydı.
2. **Akıllı tespit sistemi:** 
   - **Finansal dolandırıcılık tespiti:** Kural tabanlı motor + makine öğrenmesi (Isolation Forest, Random Forest, Logistic Regression) ile şüpheli işlem ve anormal fatura tespiti. Accuracy, Precision, Recall, F1, ROC-AUC ve ROC eğrisi ile değerlendirilir.
   - **Giriş saldırısı tespiti:** Brute-force ve password spraying saldırılarını tespit eden, hesabı/IP'yi geçici olarak engelleyen bir izleme modülü.
3. **Saldırı simülasyonu:** Sisteme karşı gerçek saldırı senaryoları çalıştıran ve tespit/engelleme oranlarını raporlayan bir simülasyon betiği.

### Tasarım ilkesi: Basitlik
- **Docker yok. Ayrı veritabanı sunucusu yok. Frontend derleme adımı (npm) yok.**
- Tek bir Python uygulaması, tek bir SQLite dosyası.
- Kurulum ve çalıştırma: **`baslat.bat`** dosyasına çift tıklamak (Windows) veya `./baslat.sh` (macOS/Linux). İlk çalıştırmada sanal ortam kurulur, paketler yüklenir, veritabanı ve demo veriler oluşturulur, model eğitilir ve tarayıcı açılır.
- Mimari, iki öğrencinin rahatça okuyup sunabileceği kadar sade tutulur. Gereksiz soyutlama, katman veya tasarım kalıbı eklenmez.
- İnternet bağlantısı olmadan çalışır (kurulum hariç). CDN kullanılmaz.

---

## 2. Teknoloji Yığını

| Alan | Teknoloji | Neden |
|---|---|---|
| Dil | **Python 3.12+** | ML ve güvenlik kütüphaneleri en olgun, öğrenmesi en kolay |
| Web framework | **Flask 3** (Blueprint'ler ile) | Sade, tek dosyadan başlatılabilir |
| Veritabanı | **SQLite** + **Flask-SQLAlchemy** (ORM) | Kurulum gerektirmez, ORM SQL injection'a karşı parametreli sorgu üretir |
| Oturum yönetimi | **Flask-Login** | |
| Form ve CSRF | **Flask-WTF** | CSRF token'ları ve form doğrulama |
| Parola hashleme | **argon2-cffi** (Argon2id) | Güncel öneri (OWASP) |
| Şifreleme | **cryptography** (Fernet: AES-128-CBC + HMAC-SHA256) | Hassas alanlar ve fatura ekleri için |
| 2FA | **pyotp** + **qrcode[pil]** | TOTP (Google Authenticator uyumlu) |
| Arayüz | **Jinja2** şablonları + **Bootstrap 5** + **Chart.js** | Dosyalar `static/vendor/` altına indirilir, CDN yok |
| Veri ve ML | **pandas, numpy, scikit-learn, joblib** | |
| Grafik (rapor) | **matplotlib** | ROC eğrisi, confusion matrix, dağılım grafikleri |
| Test | **pytest** | |
| Ekran görüntüleri (geliştirme) | **Playwright for Python** | Rapor için ekran görüntülerini otomatik almak, sadece `requirements-dev.txt` |

> Bölüm 2'de olmayan bir paket ancak gerçekten gerekliyse eklenir ve gerekçesi `docs/PROGRESS.md`'ye yazılır. Windows'ta ek sistem kurulumu (DLL, derleyici) gerektiren paketler kullanılmaz (ör. `python-magic` yerine dosya imzası elle kontrol edilir).

---

## 3. Mimari

Tek bir Flask uygulaması (modüler monolit). Katmanlar sadedir: **route → servis fonksiyonu → model**.

```
 Tarayıcı ──HTTP──► Flask uygulaması
                     ├── Güvenlik katmanı (her istekte)
                     │     CSRF · oturum zaman aşımı · güvenlik başlıkları · IP/hesap engeli
                     ├── Blueprint'ler
                     │     auth · dashboard · invoices · transactions · reports · alerts · admin
                     ├── Tespit motoru
                     │     rules.py (kurallar) + model.py (ML) → Alert
                     │     login_monitor.py (brute-force / spraying) → Alert + engelleme
                     └── SQLite (instance/faturakalkan.db)
                           + şifreli ekler (instance/uploads/)
```

### Klasör yapısı
```
faturakalkan/
├── run.py                     # Uygulamayı başlatır
├── baslat.bat / baslat.sh     # Tek tıkla kurulum + çalıştırma
├── requirements.txt
├── requirements-dev.txt       # pytest, playwright
├── .env.example
├── app/
│   ├── __init__.py            # create_app(), ilk kurulum
│   ├── config.py
│   ├── extensions.py          # db, login_manager, csrf
│   ├── models.py              # Tüm modeller tek dosyada
│   ├── security/
│   │   ├── passwords.py       # Argon2id, parola politikası
│   │   ├── totp.py            # 2FA
│   │   ├── crypto.py          # Fernet şifreleme
│   │   ├── uploads.py         # Güvenli dosya yükleme
│   │   ├── audit.py           # Hash zincirli denetim kaydı
│   │   ├── headers.py         # Güvenlik başlıkları, CSP
│   │   └── decorators.py      # admin_required vb.
│   ├── detection/
│   │   ├── features.py        # Özellik çıkarımı
│   │   ├── rules.py           # Kural motoru
│   │   ├── model.py           # Model yükleme ve skorlama
│   │   └── login_monitor.py   # Giriş saldırısı tespiti
│   ├── blueprints/
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── invoices.py
│   │   ├── transactions.py
│   │   ├── reports.py
│   │   ├── alerts.py
│   │   └── admin.py
│   ├── templates/
│   └── static/
│       ├── css/  js/          # Satır içi (inline) JS yok, hepsi dosyada (CSP için)
│       └── vendor/            # bootstrap, chart.js (yerel kopya)
├── ml/
│   ├── generate_data.py       # Etiketli sentetik veri üreticisi
│   ├── train.py               # Modelleri eğitir, en iyisini kaydeder
│   └── evaluate.py            # Metrikler + grafikler → reports/
├── scripts/
│   ├── demo_verisi.py         # Demo kullanıcılar ve veriler
│   └── saldiri_simulasyonu.py # Saldırı senaryoları → reports/
├── models/                    # Eğitilmiş model (.joblib) — repoya eklenir
├── reports/                   # Metrikler, grafikler, simülasyon sonuçları — repoya eklenir
│   └── figures/
├── tests/
├── docs/
│   ├── PROGRESS.md
│   ├── mimari.md
│   ├── RAPOR_MATERYALLERI.md  # Bölüm 13
│   ├── LEARNING.md            # Bölüm 14
│   └── ekran_goruntuleri/
├── instance/                  # .gitignore'da: veritabanı, anahtar, yüklenen dosyalar
├── README.md                  # Türkçe
└── PROJECT.md                 # Bu dosya
```

---

## 4. Veri Modeli

Tüm modeller `app/models.py` içindedir.

**User**
- `id`, `username` (benzersiz), `email` (benzersiz), `password_hash` (Argon2id), `role` (`user` / `admin`)
- `totp_secret_encrypted` (null olabilir), `totp_enabled`
- `failed_login_count`, `locked_until` (null olabilir), `last_login_at`, `last_login_ip`, `created_at`, `is_active`

**Category**
- `id`, `user_id` (null = sistem kategorisi), `name`, `type` (`income` / `expense`)
- Sistem kategorileri: Maaş, Burs, Diğer Gelir, Market, Restoran, Ulaşım, Fatura, Kira, Sağlık, Eğitim, Eğlence, Giyim, Elektronik, Diğer Gider

**Invoice (fatura)**
- `id`, `user_id`, `invoice_type` (`electricity`, `water`, `natural_gas`, `internet`, `phone`, `rent`, `other`)
- `provider` (ör. "Örnek Elektrik Dağıtım A.Ş."), `subscriber_no_encrypted` (abone numarası, **şifreli**)
- `amount` (Decimal, 2 hane), `period` (yyyy-MM), `issue_date`, `due_date`
- `status` (`unpaid`, `paid`, `overdue` — vadesi geçmiş ödenmemiş faturalar otomatik `overdue` olur), `paid_at`
- `notes` (serbest metin; XSS testinde kullanılır)
- `attachment_path` (null olabilir; şifreli dosyanın rastgele adı), `attachment_original_name`, `attachment_mime`
- `risk_score` (0–1), `is_flagged`
- Fatura ödendi olarak işaretlenince otomatik olarak bir gider işlemi (`Fatura` kategorisi) oluşturulur.

**Transaction (gelir/gider işlemi)**
- `id`, `user_id`, `type` (`income` / `expense`), `category_id`, `amount`, `occurred_at` (tarih + saat)
- `description`, `merchant`, `channel` (`card`, `transfer`, `cash`, `online`), `city`
- `invoice_id` (null olabilir), `risk_score`, `is_flagged`, `source` (`manual`, `csv`, `invoice`)

**Alert (uyarı)**
- `id`, `user_id` (null olabilir: sistem geneli), `alert_type` (`suspicious_transaction`, `abnormal_invoice`, `duplicate_charge`, `brute_force`, `password_spraying`, `new_login_location`, `account_locked`)
- `severity` (`low`, `medium`, `high`), `title`, `reasons` (JSON: tetikleyen kurallar ve model skoru), `related_transaction_id`, `related_invoice_id`
- `status` (`open`, `confirmed_fraud`, `false_positive`), `created_at`
- Kullanıcı uyarıyı "Bu işlemi ben yaptım" (false positive) veya "Bu işlem bana ait değil" (confirmed fraud) olarak işaretler. Bu etiketler sonraki eğitimlerde kullanılabilir.

**LoginAttempt**
- `id`, `username_tried`, `user_id` (null olabilir), `ip_address`, `user_agent`, `success`, `failure_reason`, `created_at`

**BlockedIP**
- `ip_address`, `blocked_until`, `reason`

**AuditLog (denetim kaydı)**
- `id`, `user_id`, `action` (`login_success`, `login_failed`, `logout`, `2fa_enabled`, `invoice_created`, `invoice_deleted`, `attachment_downloaded`, `password_changed`, `user_locked`, `role_changed` …), `ip_address`, `details` (JSON), `created_at`
- `prev_hash`, `record_hash` = SHA-256(`prev_hash` + kaydın içeriği). **Hash zinciri:** Bir kayıt veritabanında elle değiştirilirse zincir bozulur ve admin panelindeki "Bütünlüğü doğrula" butonu hangi kayıttan itibaren bozulduğunu gösterir.

---

## 5. Güvenlik Gereksinimleri (dersin ana konusu)

Her gereksinim **test edilir** (Bölüm 9) ve rapor materyallerinde (Bölüm 13) "Tehdit → Önlem → Test" tablosunda yer alır.

| # | Tehdit (OWASP Top 10 ile ilişkisi) | Önlem |
|---|---|---|
| G1 | Parola sızıntısı / kırılması (A02, A07) | **Argon2id** hash. Parola politikası: en az 10 karakter, büyük/küçük harf, rakam, en sık kullanılan 1000 paroladan biri olamaz (liste repoda). |
| G2 | Brute-force (A07) | Aynı hesaba **10 dakikada 5 başarısız** deneme → hesap **15 dakika kilitlenir**, `brute_force` uyarısı. Başarısız denemelerde kullanıcı adının var olup olmadığı sızdırılmaz (aynı hata mesajı, sabit süreli cevap). |
| G3 | Password spraying / credential stuffing (A07) | Aynı IP'den **10 dakikada 5 farklı kullanıcı adı** için başarısız deneme → IP **30 dakika engellenir**, `password_spraying` uyarısı. |
| G4 | Hesap ele geçirme | İsteğe bağlı **TOTP 2FA** (QR kod ile kurulum). Daha önce görülmemiş bir IP'den başarılı girişte `new_login_location` bilgi uyarısı. |
| G5 | Oturum ele geçirme (A07) | Girişte oturum yenilenir (session fixation koruması). Cookie: `HttpOnly`, `SameSite=Lax` (HTTPS altında `Secure`). **30 dakika** hareketsizlikte oturum sonlanır. |
| G6 | CSRF (A01) | Tüm POST formlarında Flask-WTF CSRF token'ı. Token'sız istek → 400. Durum değiştiren hiçbir işlem GET ile yapılmaz. |
| G7 | SQL Injection (A03) | Sadece SQLAlchemy ORM / parametreli sorgu. String birleştirme ile SQL **yasak**. |
| G8 | XSS (A03) | Jinja2 otomatik kaçışlama (`|safe` yasak). **Content-Security-Policy:** `default-src 'self'`, inline script yok. |
| G9 | IDOR / yetkisiz erişim (A01) | Her kayıt sorgusu `user_id = current_user.id` ile filtrelenir. Başkasının kaydı → **404**. Admin sayfaları `admin_required` ile korunur → 403. |
| G10 | Zararlı dosya yükleme (A04, A05) | Sadece PDF/PNG/JPG. **Uzantı + dosya imzası (magic bytes)** birlikte kontrol edilir. En fazla 5 MB. Orijinal ad diske yazılmaz, rastgele ad (UUID) kullanılır (path traversal koruması). Dosyalar `static/` dışında, **Fernet ile şifreli** saklanır. Sadece sahibi indirebilir, `Content-Disposition: attachment` ile. |
| G11 | Hassas verinin açığa çıkması (A02) | Abone numarası ve 2FA secret **şifreli** saklanır. Şifreleme anahtarı ilk çalıştırmada üretilir, `instance/` altında tutulur, repoya girmez. Loglarda parola, token ve abone numarası bulunmaz. |
| G12 | Clickjacking ve diğer (A05) | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`. Debug modu kapalı, hata sayfaları iç detay göstermez. |
| G13 | İz kaybı / kayıt manipülasyonu (A09) | Güvenlik olayları **hash zincirli** denetim kaydına yazılır, bütünlük doğrulanabilir. |
| G14 | Yetki yükseltme (A01) | Rol değişikliği sadece admin tarafından, denetim kaydıyla. Kullanıcı kendi rolünü değiştiremez. |

---

## 6. Akıllı Tespit Sistemi

### 6.1 Sentetik veri üreticisi (`ml/generate_data.py`)
Gerçek banka/fatura verisi kişisel veri olduğu için **etiketli sentetik veri** üretilir. Sabit `--seed` ile tekrarlanabilir.

- **Kullanıcı profilleri:** Öğrenci, çalışan, aile. Her birinin gelir düzeni, tipik harcama kategorileri, alışveriş saatleri, yaşadığı şehir ve fatura büyüklükleri farklıdır.
- **Normal davranış:** Maaş/burs ayın belli gününde, faturalar her ay benzer tutarda (mevsimsellik: kışın doğalgaz yüksek, yazın elektrik biraz yüksek), market/restoran harcamaları gündüz/akşam saatlerinde, genelde kendi şehrinde.
- **Saldırı/dolandırıcılık senaryoları (etiketli, toplam verinin ~%3'ü):**
  | Senaryo | Açıklama |
  |---|---|
  | `card_theft_burst` | Çalınan kartla kısa sürede (1 saat içinde) art arda yüksek tutarlı harcamalar, genelde farklı şehirde ve gece |
  | `card_testing` | Kartın çalışıp çalışmadığını denemek için çok kısa sürede çok sayıda küçük tutarlı online işlem |
  | `account_takeover_transfer` | Yeni bir alıcıya, kullanıcının normalinin çok üstünde tutarlı transfer |
  | `duplicate_charge` | Aynı işyerinden aynı tutar dakikalar içinde iki kez |
  | `inflated_invoice` | Aynı sağlayıcının faturası son 6 ayın medyanının 2,5 katından fazla (sahte/hatalı fatura) |
  | `fake_provider_invoice` | Kullanıcının daha önce hiç kullanmadığı sağlayıcıdan beklenmedik fatura |
- Çıktı: `ml/data/transactions.csv`, `ml/data/invoices.csv` (etiket kolonu: `is_fraud`, `scenario`).

### 6.2 Özellikler (`app/detection/features.py`)
Aynı fonksiyon **hem eğitimde hem uygulamada** kullanılır (eğitim/çıkarım tutarlılığı).

İşlemler için:
- `amount`, `log_amount`, `hour`, `is_night` (00:00–06:00), `day_of_week`, `is_weekend`
- `amount_ratio_to_user_median` (kullanıcının son 90 gündeki medyan harcamasına oranı)
- `amount_zscore_in_category` (robust: medyan ve MAD ile)
- `tx_count_last_1h`, `tx_count_last_24h`, `amount_sum_last_1h`
- `minutes_since_prev_tx`
- `is_new_merchant`, `is_different_city`, `channel` (one-hot)
- `same_merchant_same_amount_last_10m`

Faturalar için:
- `amount_ratio_to_provider_median` (aynı sağlayıcının son 6 faturası), `is_new_provider`, `days_until_due`, `invoice_type` (one-hot), `season`

### 6.3 Kural motoru (`app/detection/rules.py`)
Açıklanabilir, deterministik kurallar. Her kural bir **gerekçe metni** döndürür (ör. "Son 1 saatte 6 işlem; normalde günde 2").
- R1 Gece + farklı şehir + normalin 5 katı tutar
- R2 1 saatte ≥ 5 işlem ve toplam tutar normalin 4 katı
- R3 10 dakikada ≥ 4 küçük (≤ 20 TL) online işlem (kart testi)
- R4 Aynı işyeri, aynı tutar, 10 dakika içinde (mükerrer çekim)
- R5 Fatura, sağlayıcı medyanının 2,5 katından fazla
- R6 Daha önce görülmemiş sağlayıcıdan fatura
- Eşikler `config.py`'de sabitler olarak tutulur (magic number yok).

### 6.4 Makine öğrenmesi modelleri (`ml/train.py`)
| Model | Tür | Amaç |
|---|---|---|
| **Logistic Regression** | Denetimli | Basit referans (baseline) |
| **Random Forest** | Denetimli | Ana model (`class_weight='balanced'`) |
| **Isolation Forest** | Denetimsiz | Etiket gerektirmeyen anomali tespiti, karşılaştırma için |

- **Veri bölme:** Stratified %70 eğitim / %30 test (`random_state=42`). Ayrıca eğitim setinde **5-fold stratified cross-validation**.
- **Hiperparametre ayarı:** Random Forest için küçük bir `GridSearchCV` (`n_estimators`, `max_depth`, `min_samples_leaf`), skor: F1. Seçilen parametreler raporlanır.
- **Dengesiz veri:** Accuracy'nin neden yanıltıcı olduğu raporda gösterilir. Bunun için "her şeye normal diyen" sahte bir model de accuracy değeriyle tabloya eklenir.
- **Hibrit karar:** Bir işlem, **herhangi bir kural** tetiklenirse **veya** Random Forest olasılığı eşiğin üstündeyse şüpheli sayılır. Eşik, test setinde değil **validation** üzerinde F1'i en üst düzeye çıkaracak şekilde seçilir.
- **Kalite eşikleri (testle korunur):** Hibrit sistem test setinde **F1 ≥ 0.80**, Random Forest **ROC-AUC ≥ 0.90**. Eşik testi başarısız olursa eşik düşürülmez; özellikler, veri üreticisi veya model iyileştirilir (bkz. Bölüm 12, madde 7).
- Eğitilen model ve özellik listesi `models/fraud_model.joblib` olarak kaydedilir. Uygulama başlarken yüklenir, yoksa `baslat` betiği eğitimi çalıştırır.

### 6.5 Değerlendirme (`ml/evaluate.py`)
`reports/` altına üretilir:
- `metrics.json` ve `metrics.md`: her model + kural motoru + hibrit için **Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC**
- `figures/roc_curves.png` (tüm modeller tek grafikte), `figures/pr_curves.png`
- `figures/confusion_matrix_<model>.png`
- `figures/feature_importance.png` (Random Forest)
- `figures/threshold_vs_f1.png` (eşik seçimi)
- `scenario_detection.md`: **senaryo bazında yakalama oranı** (ör. card_testing için recall %X)
- `figures/data_distribution.png`: normal ve dolandırıcılık işlemlerinin tutar/saat dağılımı

### 6.6 Uygulamada tespit
- Kullanıcı işlem eklediğinde, CSV içe aktardığında veya fatura girdiğinde: özellikler çıkarılır → kurallar + model çalışır → `risk_score` kaydedilir → şüpheliyse `Alert` oluşturulur.
- Uyarı ekranında **neden** şüpheli bulunduğu gösterilir: tetiklenen kuralların gerekçeleri + model olasılığı + en etkili özellikler.

### 6.7 Giriş saldırısı izleme (`app/detection/login_monitor.py`)
Her giriş denemesi `LoginAttempt`'e yazılır. Her başarısız denemeden sonra G2 ve G3 kuralları değerlendirilir. Engelleme ve uyarı aynı anda oluşturulur. Admin panelinde son 24 saatteki denemeler, engellenen IP'ler ve kilitli hesaplar görünür. Admin engeli elle kaldırabilir.

---

## 7. Uygulama Özellikleri ve Sayfalar

Arayüz **Türkçe**dir. Para birimi TL, format `1.234,56 ₺`. Responsive (Bootstrap).

### Kimlik
- Kayıt, giriş, çıkış, 2FA kurulumu (QR kod) ve 2FA ile giriş, parola değiştirme
- Giriş ekranında kalan deneme veya kilit süresi gösterilmez (bilgi sızdırmamak için). Sadece genel bir hata gösterilir.

### Kullanıcı sayfaları
- **Panel (dashboard):** Bu ayın gelir, gider ve net tutarı, son 12 ay gelir-gider grafiği, kategori dağılımı (pasta), **yaklaşan ve gecikmiş faturalar**, açık güvenlik uyarıları
- **Faturalar:** Liste (tür, sağlayıcı, dönem ve durum filtreleri), ekleme/düzenleme, ek yükleme ve indirme, "ödendi" işaretleme, fatura türüne göre son 12 ay tutar grafiği
- **İşlemler:** Liste ve filtreler, manuel ekleme, **CSV içe aktarma** (repoda örnek şablon dosyası), riskli işlemler kırmızı rozetle
- **Analiz:** Aylık özet, kategori bazında karşılaştırma, en çok harcama yapılan işyerleri, fatura türlerinin yıllık toplamı
- **Raporlar:** Seçilen ay için CSV dışa aktarma
- **Uyarılar:** Güvenlik ve dolandırıcılık uyarıları, gerekçeleri, "ben yaptım / bana ait değil" işaretleme
- **Güvenlik ayarları:** 2FA aç/kapat, parola değiştir, son 10 giriş (tarih, IP, tarayıcı)

### Admin sayfaları
- **Kullanıcılar:** Liste, kilitle/aç, rol değiştir
- **Güvenlik izleme:** Giriş denemeleri, engelli IP'ler, kilitli hesaplar, saldırı uyarıları
- **Denetim kaydı:** Filtrelenebilir liste + **"Bütünlüğü doğrula"** butonu
- **Model:** Aktif model, metrik tablosu ve ROC eğrisi görseli (`reports/figures`'tan), uyarılar üzerinden gerçek zamanlı istatistik (kaç uyarı, kaçı onaylanmış dolandırıcılık, kaçı yanlış alarm)

### Demo verisi
İlk çalıştırmada `scripts/demo_verisi.py` şunları oluşturur:
- `admin` / güçlü bir demo parolası (README'de yazar), rolü admin
- `demo` kullanıcısı: 12 aylık fatura ve işlem geçmişi, birkaç şüpheli işlem ve anormal fatura, böylece uyarı ekranı dolu görünür
- `demo2` kullanıcısı (IDOR testi ve sunum için)

---

## 8. Çalıştırma

### `baslat.bat` (Windows) ve `baslat.sh` (macOS/Linux)
1. Python kurulu değilse anlaşılır bir mesaj gösterir.
2. `.venv` yoksa oluşturur ve `requirements.txt`'yi yükler.
3. `instance/` yoksa oluşturur, gizli anahtar ve şifreleme anahtarını üretir.
4. Veritabanı yoksa oluşturur ve demo verisini yükler.
5. `models/fraud_model.joblib` yoksa veriyi üretir ve modeli eğitir.
6. Uygulamayı `http://127.0.0.1:5000` adresinde başlatır ve tarayıcıyı açar.

İkinci ve sonraki çalıştırmalarda 2–5. adımlar atlanır, uygulama birkaç saniyede açılır.

### Ek komutlar (README'de)
```
python -m ml.generate_data --seed 42
python -m ml.train
python -m ml.evaluate
python -m scripts.saldiri_simulasyonu
pytest
```

---

## 9. Testler ve Saldırı Simülasyonu

### 9.1 pytest testleri (`tests/`)
Flask test client ve **geçici bir SQLite veritabanı** ile çalışır.
- **Güvenlik testleri** (Bölüm 5'teki her G maddesi için en az bir test):
  - Argon2 hash'i doğrulanıyor, düz parola veritabanında yok
  - Parola politikası (zayıf parola reddediliyor)
  - 5 başarısız denemeden sonra hesap kilitleniyor, doğru parola da reddediliyor
  - Spraying: aynı IP'den 5 farklı kullanıcı → IP engelleniyor
  - CSRF token'sız POST → 400
  - SQL injection payload'ları (`' OR '1'='1`, `'; DROP TABLE users;--` vb.) giriş formunda ve arama kutusunda etkisiz
  - Stored XSS: fatura notuna `<script>` yazılıyor, sayfada kaçışlanmış görünüyor
  - IDOR: `demo2`, `demo`'nun faturasına, ekine, işlemine erişemiyor (404)
  - Admin olmayan kullanıcı admin sayfalarına 403 alıyor
  - Dosya yükleme: `.exe`'nin adı `.pdf` yapılmış → red. 6 MB → red. `../../etc/passwd.pdf` adı → diske rastgele adla yazılıyor. Diskteki dosya şifreli (PDF imzasıyla başlamıyor)
  - Güvenlik başlıkları her cevapta mevcut
  - Denetim kaydı: bir kayıt elle değiştirilince bütünlük doğrulaması bozulan kaydı buluyor
  - Oturum zaman aşımı
- **Tespit testleri:** Her kural için pozitif ve negatif örnek. Özellik çıkarımının doğru hesaplandığı. **Kalite eşiği testleri** (F1 ≥ 0.80, ROC-AUC ≥ 0.90).
- **Fonksiyonel testler:** Fatura ekleme/ödeme → otomatik gider işlemi, gecikmiş fatura durumu, CSV içe aktarma, dashboard toplamları.

### 9.2 Saldırı simülasyonu (`scripts/saldiri_simulasyonu.py`)
Rapordaki **"7.2 Gerçek Saldırı Simülasyonları"** bölümünün kaynağıdır. Uygulamayı Flask test client ile (ayrı bir sunucu gerekmeden) gerçek HTTP istekleriyle hedef alır. Farklı IP adresleri `REMOTE_ADDR` ortam değişkeniyle simüle edilir.

| Senaryo | Beklenen sonuç |
|---|---|
| Brute-force: tek hesaba 50 parola denemesi | 5. denemeden sonra hesap kilitli, uyarı oluşuyor |
| Password spraying: tek IP'den 20 kullanıcıya yaygın parolalar | 5. kullanıcıdan sonra IP engelli |
| Dağıtık brute-force: 10 IP'den tek hesaba | Hesap kilidi devreye giriyor |
| SQL injection: 15 payload, giriş ve arama | Hiçbiri başarılı değil, 500 hatası yok |
| Stored XSS: 10 payload fatura notunda | Hepsi kaçışlanmış |
| IDOR: ID tahmin ederek 100 istek | Tamamı 404 |
| CSRF: token'sız/yanlış token'lı form | Tamamı reddedildi |
| Zararlı dosya yükleme: 6 farklı dosya | Tamamı reddedildi veya güvenli saklandı |
| Dolandırıcılık: her senaryodan 50 yeni işlem (eğitimde görülmemiş seed) | Senaryo bazında tespit oranı |

Çıktı: `reports/saldiri_simulasyonu.md` (beklenen / gözlenen / sonuç tablosu, toplam engelleme ve tespit oranı) ve `reports/saldiri_simulasyonu.json`.

---

## 10. Geliştirme Fazları

Her faz ayrı bir branch'te geliştirilir, testler geçince `main`'e `--no-ff` ile merge edilir.

### Ortam Hazırlığı
- [ ] Araç kontrolü ve kurulumu (Bölüm 12)

### Faz 0 — Kurulum
- [ ] Git reposu, `.gitignore` (`.venv`, `instance/`, `__pycache__`, `ml/data/`), MIT lisansı
- [ ] Klasör yapısı, `create_app`, `config.py`, `run.py`
- [ ] Bootstrap ve Chart.js `static/vendor/`'a indirildi, temel şablon (layout)
- [ ] `baslat.bat` / `baslat.sh` ilk hali
- [ ] pytest çalışıyor, `docs/PROGRESS.md` oluşturuldu

### Faz 1 — Kimlik ve Güvenlik Çekirdeği
- [ ] User modeli, Argon2id, parola politikası
- [ ] Kayıt, giriş, çıkış, oturum güvenliği (G5), CSRF (G6), güvenlik başlıkları ve CSP (G8, G12)
- [ ] LoginAttempt, hesap kilitleme (G2), IP engelleme (G3), login_monitor
- [ ] TOTP 2FA (G4)
- [ ] Hash zincirli denetim kaydı (G13)
- [ ] Rol yönetimi ve `admin_required` (G9, G14)
- [ ] Güvenlik testleri

### Faz 2 — Faturalar ve İşlemler
- [ ] Category, Invoice, Transaction modelleri ve sistem kategorileri
- [ ] Fatura CRUD, ödendi işaretleme → gider işlemi, gecikmiş durum
- [ ] Şifreli alanlar (G11), güvenli dosya yükleme ve indirme (G10)
- [ ] İşlem CRUD, CSV içe aktarma (örnek şablon dosyası ile)
- [ ] IDOR korumaları ve testleri (G9), XSS testleri

### Faz 3 — Panel ve Analiz
- [ ] Dashboard, analiz sayfası, grafikler
- [ ] Yaklaşan/gecikmiş faturalar
- [ ] CSV dışa aktarma

### Faz 4 — Tespit Sistemi
- [ ] Sentetik veri üreticisi (senaryolar, seed, tekrarlanabilirlik testi)
- [ ] Özellik çıkarımı, kural motoru
- [ ] Model eğitimi (LR, RF, IF), CV, GridSearch, eşik seçimi
- [ ] Değerlendirme betiği ve tüm `reports/` çıktıları
- [ ] Uygulamaya entegrasyon: risk skoru, uyarılar, gerekçeler
- [ ] Kalite eşiği testleri

### Faz 5 — Uyarılar ve Admin Paneli
- [ ] Uyarı sayfası ve kullanıcı geri bildirimi
- [ ] Admin: kullanıcılar, güvenlik izleme, denetim kaydı + bütünlük doğrulama, model sayfası
- [ ] Demo verisi betiği

### Faz 6 — Saldırı Simülasyonu
- [ ] `scripts/saldiri_simulasyonu.py`, tüm senaryolar
- [ ] `reports/saldiri_simulasyonu.md`

### Faz 7 — Cila, Rapor Materyalleri ve Dokümantasyon
- [ ] `baslat` betiklerinin temiz bir klasörde sıfırdan denenmesi
- [ ] Playwright ile ekran görüntüleri → `docs/ekran_goruntuleri/`
- [ ] `README.md` (Türkçe)
- [ ] `docs/mimari.md` (Mermaid diyagramları)
- [ ] `docs/RAPOR_MATERYALLERI.md` (Bölüm 13)
- [ ] `docs/LEARNING.md` (Bölüm 14). Projenin son adımıdır.

---

## 11. Kod ve Git Standartları

### Kod
- Python: PEP 8, tip ipuçları (type hints), açıklayıcı isimler. Kod ve değişken adları **İngilizce**, arayüz metinleri **Türkçe**, kod içi yorumlar kısa ve **Türkçe** olabilir.
- Fonksiyonlar kısa ve tek iş yapan. Route'larda uzun iş mantığı yok, yardımcı fonksiyonlara taşınır.
- Para tutarları `Decimal` (float yasak).
- Sabitler ve eşikler `config.py`'de.
- Gizli anahtarlar koda yazılmaz.

### Git — ÖNEMLİ
- Commit'lerin tek yazarı geliştiricidir:
  - Commit mesajlarına **`Co-Authored-By` satırı eklenmez.**
  - Commit mesajlarına, koda ve dokümanlara "Generated with Claude Code" benzeri satırlar veya yapay zekâ imzaları eklenmez.
  - `git config user.name` / `user.email` **değiştirilmez.** Ayarlı değilse bu bir geliştirici işlemidir (Bölüm 12, madde 3).
- **Conventional Commits** (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`), küçük ve anlamlı commit'ler.
- Her faz kendi branch'inde. GitHub remote'u tanımlıysa her faz sonunda push edilir. `git push --force` yasak.

---

## 12. Claude Code İçin Çalışma Kuralları

### Çalışma modu: tam otonom
1. **Projeyi baştan sona sen geliştir.** Geliştiricilere yazmaları için parça bırakma.
2. **Onay bekleme, soru sorma.** Belirsiz konularda en makul kararı ver, gerekçesiyle `docs/PROGRESS.md`'deki "Kararlar" bölümüne yaz.
3. **Eksik araçları kendin kur.** Windows'ta `winget`, macOS'ta `brew`, Linux'ta `apt`. Python paketleri **yalnızca `.venv` içine** kurulur.
   - **İstisna:** Yönetici şifresi, GUI onayı, yeniden başlatma veya geliştiricinin kişisel bilgisi (Git kimliği) gerekiyorsa, `PROGRESS.md`'nin en üstüne **"⚠️ GELİŞTİRİCİ İŞLEMİ GEREKİYOR"** başlığıyla net bir talimat yaz, bağımsız işlere devam et ve sonra o adıma **mutlaka geri dön**.
4. **Sadelikten ödün verme.** Bölüm 1'deki "Basitlik" ilkesine aykırı bir şey (Docker, harici servis, npm derlemesi, ayrı veritabanı sunucusu) ekleme.

### Ortam Hazırlığı
| Araç | Minimum | Kontrol |
|---|---|---|
| Git | 2.40+ | `git --version` |
| Python | 3.12+ | `python --version` (Windows'ta `py --version` de denenir) |

### Kalite kuralları
5. Faz faz ilerle, sırayı koru.
6. Her anlamlı değişiklikten sonra `pytest` çalıştır. Kırmızı test varken ilerleme.
7. **Eşik testlerini gevşetme.** F1 veya ROC-AUC testi başarısız olursa eşiği düşürme. Önce özellikleri, veri üreticisini veya modeli iyileştir. Eşiğin gerçekçi olmadığına karar verirsen ölçülen değerlerle gerekçesini `PROGRESS.md`'ye yaz.
8. **Sonuçları uydurma.** Raporlara ve dokümanlara yazılan her metrik, `reports/` altındaki gerçek çıktılardan alınır.
9. Her faz sonunda Bölüm 5'teki güvenlik gereksinimlerinin ilgili olanlarının uygulandığını ve test edildiğini kontrol et.
10. Faz 7'de `baslat.bat`'ı (veya işletim sistemine uygun betiği) `instance/`, `.venv`, `models/` olmadan sıfırdan çalıştırıp uygulamanın açıldığını doğrula.

### Süreklilik
11. `docs/PROGRESS.md`'yi sürekli güncel tut: tamamlananlar, şu anki adım, sıradaki adım, kararlar, engeller, karşılaşılan hatalar ve çözümleri, ölçülen metrikler.
12. Yeni oturumda "devam et" denirse önce `PROJECT.md`'yi ve `docs/PROGRESS.md`'yi oku, kaldığın yerden devam et.
13. Faz bitince checkbox'ları `[x]` yap ve Bölüm 11'e uygun commit at.

---

## 13. Ders Raporu Materyalleri: `docs/RAPOR_MATERYALLERI.md`

Ders raporu, hocanın verdiği şablona göre öğrenciler tarafından ayrıca yazılacaktır. Bu doküman raporun **ham maddesidir**: Şablonun her bölümü için kullanılacak bilgileri, rakamları, tabloları ve görsellerin yollarını içerir. **Türkçe** yazılır.

Şablon bölümlerine göre:
1. **Özet için veriler:** Amaç, yöntemler, veri seti, çıktılar, başarı oranları (gerçek rakamlar), yenilikçi yönler. Ayrıca 200–250 kelimelik bir **özet taslağı** ve İngilizce **abstract taslağı**.
2. **Giriş için:** Problem tanımı (kart dolandırıcılığı, hesap ele geçirme, brute-force, fatura dolandırıcılığı), neden ciddi bir tehdit olduğu, amaç, kapsam ve sınırlılıklar (sentetik veri, yerel çalışma, HTTPS'in üretim ortamına bırakılması vb.).
3. **Kuramsal arka plan için:** IDS/anomali tespiti, dolandırıcılık tespiti, OWASP Top 10, kullanılan algoritmaların kısa ve anlaşılır açıklamaları.
4. **Literatür taraması için:** Konuyla ilgili **en az 8 aday bilimsel kaynak** (dolandırıcılık tespiti, Isolation Forest, Random Forest, dengesiz veri, kimlik doğrulama saldırıları) ve karşılaştırmalı tablo taslağı. **Sadece gerçekten var olduğundan emin olduğun kaynakları yaz**: yazar, başlık, yayın yeri, yıl ve mümkünse DOI ile, IEEE formatında. Emin olmadığın bir bilgiyi uydurma. Bunun yerine `[DOĞRULANMALI]` olarak işaretle. Öğrencilerin her kaynağı kendilerinin kontrol etmesi gerektiğini dokümanın başına not düş.
5. **Sistem mimarisi için:** Genel mimari diyagramı, veri akış diyagramı (Mermaid ve PNG), güvenlik mimarisi (katmanlar ve kontroller), model mimarisi (özellikler → modeller → hibrit karar).
6. **Veri seti için:** Üreticinin açıklaması, veri türleri, kolonlar, sınıf dağılımı, senaryo dağılımı, eğitim-test bölünmesi.
7. **Algoritmalar ve metrikler için:** Kullanılan algoritmalar, seçilen hiperparametreler, metrik tablosu (`reports/metrics.md`'den), ROC/PR eğrileri, confusion matrix'ler.
8. **Uygulama geliştirme için:** Geliştirme ortamı, arayüz tasarımı, ekran görüntüleri listesi (açıklamalarıyla), kullanıcı rolleri, sistem güvenliği (Bölüm 5'teki **Tehdit → Önlem → Test** tablosu).
9. **Testler için:** Test senaryoları, saldırı simülasyonu sonuçları, performans karşılaştırması, başarı oranı, **hata analizi** (yanlış alarm ve kaçırılan dolandırıcılık örnekleri ve nedenleri).
10. **Tartışma için:** Güçlü ve zayıf yönler, gerçek ortamda uygulanabilirlik, ölçeklenebilirlik, sürdürülebilirlik.
11. **Sonuç ve gelecek çalışmalar için:** Genel değerlendirme, gelecekte yapılabilecekler.
12. **Ekler için:** Veritabanı şeması (tablo ve ilişkiler), route/endpoint listesi, kısa kullanıcı kılavuzu.

---

## 14. Öğrenme Dokümanı: `docs/LEARNING.md`

> Projenin **son adımıdır.** İki öğrenci projeyi bu dokümanla öğrenecek, sunacak ve hocanın sorularını cevaplayacaktır. **Türkçe** yazılır.

### Yazım ilkeleri
- Okuyucu: Programlama temellerini bilen ama Flask, web güvenliği ve makine öğrenmesinde deneyimi az olan bir öğrenci.
- Her konuda **ne, neden, nasıl** sorularını cevapla. Projedeki gerçek dosyalara referans ver, kısa kod parçaları göster.
- Matematik ve istatistik kavramlarını sayısal örneklerle anlat (ör. precision ve recall'u 10 işlemlik bir örnek üzerinde elle hesapla).

### Zorunlu bölümler
1. **Genel bakış:** Ne yapıyor, nasıl çalıştırılır, klasör yapısı.
2. **Bir isteğin yolculuğu:** Kullanıcı giriş yapıp fatura eklediğinde tarayıcıdan veritabanına ve tespit motoruna kadar her adım.
3. **Güvenlik bölümü:** Bölüm 5'teki her tehdit için saldırının nasıl çalıştığı, projede nasıl önlendiği ve hangi testin doğruladığı. Argon2, TOTP, CSRF, XSS, SQL injection, IDOR, CSP, Fernet ve hash zinciri sıfırdan açıklanır.
4. **Tespit sistemi bölümü:** Sentetik veri, özellikler, kurallar, Logistic Regression / Random Forest / Isolation Forest'ın sezgisel açıklaması, eğitim-test ayrımı, cross-validation, dengesiz veri, accuracy/precision/recall/F1/ROC-AUC, ROC eğrisinin nasıl okunduğu, eşik seçimi.
5. **Saldırı simülasyonu:** Her senaryonun ne yaptığı ve sonucun nasıl yorumlanacağı.
6. **Kritik kodun incelemesi:** `login_monitor.py`, `uploads.py`, `audit.py`, `features.py`, `train.py`.
7. **Kavram sözlüğü.**
8. **Sunum için öneri:** 10–15 dakikalık bir proje sunumunun önerilen akışı ve canlı demo senaryosu (ör. brute-force yapıp hesabın kilitlendiğini göstermek, şüpheli işlem girip uyarıyı göstermek).
9. **Olası hoca soruları:** En az **25 soru** ve kısa örnek cevaplar. Örnekler: "Neden Argon2?", "Accuracy neden yanıltıcı?", "Isolation Forest ile Random Forest farkı ne?", "Sentetik veri sonuçları ne kadar güvenilir?", "IDOR nedir, nasıl önlediniz?", "Şifreleme anahtarı çalınırsa ne olur?", "Bu sistem gerçek bir bankada nasıl kullanılabilir?"
10. **Bilinen eksikler ve dürüst değerlendirme.**
