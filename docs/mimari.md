# FaturaKalkan — Mimari

FaturaKalkan tek bir Flask uygulamasıdır (modüler monolit). Ayrı veritabanı sunucusu, Docker, npm veya CDN yoktur. Katmanlar sadedir: **route → servis fonksiyonu → model**.

## 1. Genel mimari

```mermaid
flowchart LR
    B[Tarayıcı] -- HTTP --> SEC
    subgraph APP[Flask uygulaması]
        SEC[Güvenlik katmanı<br/>CSRF · oturum zaman aşımı<br/>güvenlik başlıkları + CSP · IP engeli]
        SEC --> BP[Blueprint'ler<br/>auth · dashboard · invoices · transactions<br/>reports · alerts · admin]
        BP --> SV[services.py<br/>iş mantığı]
        BP --> DET[Tespit motoru<br/>engine.py]
        DET --> F[features.py]
        DET --> R[rules.py]
        DET --> M[model.py]
        BP --> LM[login_monitor.py<br/>brute-force / spraying]
        BP --> AU[audit.py<br/>hash zincirli denetim kaydı]
    end
    SV --> DB[(SQLite<br/>instance/faturakalkan.db)]
    DET --> DB
    LM --> DB
    AU --> DB
    BP --> UP[(Şifreli ekler<br/>instance/uploads/*.bin)]
    M --> MF[[models/fraud_model.joblib]]
```

| Klasör / dosya | Görev |
|---|---|
| `app/__init__.py` | `create_app()`: ayarlar, eklentiler, güvenlik kancaları, blueprint'ler, tablolar ve sistem kategorileri |
| `app/config.py` | Tüm sabitler ve eşikler; anahtarların ilk çalıştırmada `instance/` altında üretilmesi |
| `app/models.py` | Tüm veritabanı modelleri |
| `app/forms.py` | Flask-WTF formları (CSRF token'ı otomatik) |
| `app/services.py` | Fatura/işlem iş mantığı, CSV içe/dışa aktarma, panel ve analiz hesapları |
| `app/security/` | `passwords` (Argon2id), `totp` (2FA), `crypto` (Fernet), `uploads`, `audit`, `headers` (CSP + zaman aşımı), `decorators` |
| `app/detection/` | `features`, `rules`, `model`, `engine` (orkestrasyon), `login_monitor` |
| `app/blueprints/` | HTTP uç noktaları |
| `ml/` | Veri üreticisi, eğitim, değerlendirme |
| `scripts/` | Demo verisi, saldırı simülasyonu, ekran görüntüleri |

## 2. Veri akışı: fatura veya işlem eklenmesi

```mermaid
sequenceDiagram
    actor K as Kullanıcı
    participant T as Tarayıcı
    participant G as Güvenlik katmanı
    participant R as invoices / transactions
    participant S as services.py
    participant E as engine.py
    participant DB as SQLite
    K->>T: Formu doldurur (ek dosya ile)
    T->>G: POST /invoices/new + csrf_token + oturum çerezi
    G->>G: CSRF doğrula · oturum zaman aşımı · giriş kontrolü
    G->>R: create()
    R->>R: Form doğrulama (tutar Decimal, dönem, tarih)
    R->>S: fill_invoice() · abone no Fernet ile şifrelenir
    R->>S: attach_file() · uzantı + imza + boyut → UUID adla şifreli kayıt
    R->>E: analyze_invoice()
    E->>DB: Kullanıcının geçmiş faturaları
    E->>E: features → rules (R5, R6) + RF olasılığı
    E->>DB: risk_score, is_flagged, (şüpheliyse) Alert
    R->>DB: audit_log (hash zinciri) + commit
    R-->>T: 302 → fatura detay sayfası
```

## 3. Güvenlik mimarisi (katmanlar)

```mermaid
flowchart TB
    subgraph L1[1. Ağ / HTTP]
        H1[Güvenlik başlıkları: CSP, X-Frame-Options, nosniff, Referrer-Policy]
        H2[Cache-Control: no-store]
    end
    subgraph L2[2. Kimlik doğrulama]
        A1[Argon2id + parola politikası]
        A2[TOTP 2FA]
        A3[Hesap kilidi G2 · IP engeli G3]
        A4[Sabit süreli, tek tip hata mesajı]
    end
    subgraph L3[3. Oturum]
        S1[Girişte oturum yenileme]
        S2[HttpOnly + SameSite=Lax çerez]
        S3[30 dk hareketsizlik zaman aşımı]
        S4[CSRF token]
    end
    subgraph L4[4. Yetkilendirme]
        Z1[Her sorguda user_id filtresi → 404]
        Z2[admin_required → 403]
    end
    subgraph L5[5. Veri]
        V1[ORM / parametreli sorgu]
        V2[Jinja2 otomatik kaçışlama]
        V3[Fernet: abone no, 2FA secret, ekler]
        V4[Decimal para tutarları]
    end
    subgraph L6[6. İzleme]
        I1[LoginAttempt kayıtları]
        I2[Hash zincirli AuditLog]
        I3[Uyarılar + admin paneli]
    end
    L1 --> L2 --> L3 --> L4 --> L5 --> L6
```

### Giriş akışı ve saldırı tespiti

```mermaid
flowchart TD
    P[POST /login] --> IP{IP engelli mi?}
    IP -- evet --> X429[429 · deneme 'ip_blocked' olarak kaydedilir]
    IP -- hayır --> U[Kullanıcıyı bul · Argon2 doğrula<br/>kullanıcı yoksa sahte hash ile aynı süre]
    U --> C{Sonuç}
    C -- kullanıcı yok / parola yanlış / kilitli --> F[LoginAttempt başarısız]
    F --> BF{Bu hesaba 10 dk'da ≥5 hata?}
    BF -- evet --> LOCK[Hesap 15 dk kilit + brute_force uyarısı + audit]
    F --> SP{Bu IP'den 10 dk'da ≥5 farklı kullanıcı adı?}
    SP -- evet --> BLOCK[IP 30 dk engel + password_spraying uyarısı + audit]
    F --> MSG[Her durumda: 'Kullanıcı adı veya parola hatalı.' + sabit süre]
    C -- doğru --> TF{2FA açık mı?}
    TF -- evet --> CODE[TOTP kodu sor · yanlış kod da başarısız deneme sayılır]
    TF -- hayır --> OK
    CODE --> OK[Oturum yenile · login · yeni IP ise uyarı · audit]
```

### Hash zincirli denetim kaydı

```mermaid
flowchart LR
    G0["GENESIS<br/>000…0"] --> R1["Kayıt 1<br/>record_hash = SHA256(prev + içerik)"]
    R1 --> R2["Kayıt 2<br/>prev_hash = hash(1)"]
    R2 --> R3["Kayıt 3<br/>prev_hash = hash(2)"]
    R3 --> R4["…"]
```

Bir kaydın içeriği değiştirilirse o kaydın yeniden hesaplanan hash'i saklanan değerle uyuşmaz; bir kayıt silinirse sonraki kaydın `prev_hash` bağlantısı kopar. "Bütünlüğü doğrula" zinciri baştan yeniden hesaplar ve bozulan ilk kaydı gösterir.

## 4. Tespit sistemi (model mimarisi)

```mermaid
flowchart LR
    TX[Yeni işlem / fatura] --> H[Kullanıcının son 90 günlük geçmişi]
    H --> FE[features.py<br/>21 işlem özelliği · 18 fatura özelliği<br/>yalnızca geçmişe bakar]
    FE --> RU[rules.py<br/>R1–R7, gerekçe metniyle]
    FE --> RF[Random Forest<br/>olasılık p]
    RU --> HY{Hibrit karar<br/>kural tetiklendi VEYA p ≥ eşik}
    RF --> HY
    HY -- evet --> AL[Alert<br/>kurallar + p + en etkili özellikler]
    HY --> RS[risk_score = max p, kural skoru]
```

Eğitim tarafı:

```mermaid
flowchart LR
    GD[generate_data.py<br/>seed 42 · 80 kullanıcı · 3 profil<br/>6 dolandırıcılık senaryosu] --> DS[dataset.py<br/>özellik + kural bayrakları]
    DS --> SPL[Stratified %70 / %30]
    SPL -- eğitim --> CV[5-fold CV · GridSearchCV RF<br/>out-of-fold olasılıklar → eşik]
    CV --> FIT[LR · RF · IF eğit]
    FIT --> J[[models/fraud_model.joblib]]
    SPL -- test --> EV[evaluate.py → reports/]
    J --> EV
```

Aynı `features.py` fonksiyonları hem eğitimde hem uygulamada kullanıldığı için eğitim/çıkarım tutarsızlığı oluşmaz.

## 5. Veritabanı şeması

```mermaid
erDiagram
    USERS ||--o{ INVOICES : sahip
    USERS ||--o{ TRANSACTIONS : sahip
    USERS ||--o{ CATEGORIES : "özel kategori"
    USERS ||--o{ ALERTS : alır
    USERS ||--o{ LOGIN_ATTEMPTS : "deneme"
    CATEGORIES ||--o{ TRANSACTIONS : sınıflar
    INVOICES ||--o| TRANSACTIONS : "ödeme işlemi"
    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash "Argon2id"
        string role "user/admin"
        text totp_secret_encrypted "Fernet"
        bool totp_enabled
        int failed_login_count
        datetime locked_until
        bool is_active
    }
    INVOICES {
        int id PK
        int user_id FK
        string invoice_type
        string provider
        text subscriber_no_encrypted "Fernet"
        numeric amount
        string period "YYYY-MM"
        date due_date
        string status "unpaid/paid/overdue"
        string attachment_path "UUID.bin"
        float risk_score
        bool is_flagged
    }
    TRANSACTIONS {
        int id PK
        int user_id FK
        string type "income/expense"
        int category_id FK
        numeric amount
        datetime occurred_at
        string merchant
        string channel
        string city
        int invoice_id FK
        float risk_score
        bool is_flagged
        string source "manual/csv/invoice"
    }
    CATEGORIES {
        int id PK
        int user_id FK "null=sistem"
        string name
        string type
    }
    ALERTS {
        int id PK
        int user_id FK
        string alert_type
        string severity
        text reasons "JSON"
        string status "open/confirmed_fraud/false_positive"
    }
    LOGIN_ATTEMPTS {
        int id PK
        string username_tried
        int user_id FK
        string ip_address
        bool success
        string failure_reason
    }
    BLOCKED_IPS {
        string ip_address PK
        datetime blocked_until
        string reason
    }
    AUDIT_LOGS {
        int id PK
        int user_id
        string action
        text details "JSON"
        string prev_hash
        string record_hash
    }
```

## 6. Route / endpoint listesi

| Yöntem | Yol | Açıklama | Yetki |
|---|---|---|---|
| GET/POST | `/login` | Giriş | Herkes (IP engeli kontrolü) |
| GET/POST | `/login/2fa` | 2FA kodu | Bekleyen giriş |
| GET/POST | `/register` | Kayıt | Herkes |
| POST | `/logout` | Çıkış | Giriş yapmış |
| GET | `/security` | Güvenlik ayarları, son 10 giriş | Giriş yapmış |
| POST | `/security/2fa/setup`, `/enable`, `/disable` | 2FA kurulumu / açma / kapama | Giriş yapmış |
| POST | `/security/password` | Parola değiştirme | Giriş yapmış |
| GET | `/` | Panel | Giriş yapmış |
| GET | `/invoices/` | Fatura listesi ve filtreler | Sahip |
| GET/POST | `/invoices/new`, `/invoices/<id>/edit` | Ekle / düzenle | Sahip |
| GET | `/invoices/<id>` | Detay | Sahip (aksi 404) |
| POST | `/invoices/<id>/pay`, `/invoices/<id>/delete` | Ödendi / sil | Sahip |
| GET | `/invoices/<id>/attachment` | Şifresi çözülmüş eki indir | Sahip |
| GET | `/transactions/` | İşlem listesi | Sahip |
| GET/POST | `/transactions/new`, `/transactions/<id>/edit` | Ekle / düzenle | Sahip |
| POST | `/transactions/<id>/delete` | Sil | Sahip |
| GET/POST | `/transactions/import` | CSV içe aktarma | Giriş yapmış |
| GET | `/analysis` | Analiz | Giriş yapmış |
| GET | `/reports`, `/reports/export` | Rapor sayfası, aylık CSV | Giriş yapmış |
| GET | `/alerts/`, `/alerts/<id>` | Uyarılar | Sahip |
| POST | `/alerts/<id>/feedback` | Ben yaptım / bana ait değil | Sahip |
| GET | `/admin/users` | Kullanıcılar | Admin |
| POST | `/admin/users/<id>/role`, `/lock`, `/unlock` | Rol / kilit | Admin |
| GET | `/admin/security` | Güvenlik izleme | Admin |
| POST | `/admin/blocked-ips/<ip>/unblock` | IP engelini kaldır | Admin |
| GET | `/admin/audit` | Denetim kaydı | Admin |
| POST | `/admin/audit/verify` | Bütünlüğü doğrula | Admin |
| GET | `/admin/model`, `/admin/model/figures/<ad>` | Model sayfası, grafikler | Admin |
