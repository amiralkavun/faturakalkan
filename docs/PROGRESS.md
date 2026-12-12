# FaturaKalkan — İlerleme Kaydı

## Durum
- **Şu anki adım:** Tüm fazlar (0–7) tamamlandı.
- **Sıradaki adım:** Yok. Depo: https://github.com/amiralkavun/faturakalkan (özel/private; `main` ve tüm faz dalları gönderildi). Öğrenciler: `docs/RAPOR_MATERYALLERI.md` içindeki kaynakları tek tek doğrulamalı.

## Tamamlananlar
- Ortam: Git 2.51, Python 3.14.3 (≥ 3.12 şartını sağlıyor), GitHub CLI (winget ile kuruldu).
- **Faz 0:** Repo, klasör yapısı, `create_app`, temel şablon, Bootstrap 5.3.3 + Chart.js 4.4.4 yerel kopya, `baslat.bat/.sh`.
- **Faz 1:** Argon2id + parola politikası (G1), hesap kilitleme (G2), IP engelleme (G3), TOTP 2FA + yeni konum uyarısı (G4), oturum güvenliği ve 30 dk zaman aşımı (G5), CSRF (G6), güvenlik başlıkları + CSP (G8, G12), hash zincirli denetim kaydı (G13), `admin_required` ve rol yönetimi (G9, G14). 30 test.
- **Faz 2:** Category/Invoice/Transaction modelleri, fatura CRUD + ödendi → otomatik gider işlemi, gecikmiş durum, Fernet ile şifreli abone no (G11), uzantı + imza + boyut kontrollü şifreli ek yükleme (G10), işlem CRUD, CSV içe aktarma (örnek şablonla), IDOR/XSS/SQLi testleri. Toplam 52 test.
- **Faz 3:** Panel (aylık gelir/gider/net, 12 aylık grafik, kategori pastası, yaklaşan/gecikmiş faturalar, açık uyarılar), analiz sayfası, aylık CSV dışa aktarma (formül enjeksiyonu korumalı). Toplam 57 test.
- **Faz 4:** Sentetik veri üreticisi (80 kullanıcı, 3 profil, 6 senaryo, zor negatifler), ortak özellik çıkarımı, kural motoru (R1–R7), LR/RF/IF eğitimi + 5-fold CV + GridSearch + validation üzerinde eşik seçimi, değerlendirme betiği ve tüm `reports/` çıktıları, uygulamaya entegrasyon (risk skoru, uyarı, gerekçe, en etkili özellikler), kalite eşiği testleri. Toplam 76 test.
- **Faz 5:** Uyarı listesi/detayı (kurallar, model olasılığı, en etkili özellikler) ve "ben yaptım / bana ait değil" geri bildirimi, admin model sayfası (metrik tablosu, grafikler, canlı istatistik), demo verisi betiği (admin, demo, demo2). Toplam 82 test.
- **Faz 6:** `scripts/saldiri_simulasyonu.py`: 9 güvenlik senaryosu + 6 dolandırıcılık senaryosu + 2 yanlış alarm ölçümü, CSRF açıkken gerçek HTTP istekleriyle. Sonuç: güvenlik 9/9, dolandırıcılık tespiti 281/300 (%93.7).
- **Faz 7:** `baslat.bat` temiz bir klasörde (`.venv`, `instance/`, `models/` olmadan; yolunda boşluk ve `ü` bulunan klasörde) sıfırdan çalıştırıldı: paketler kuruldu, veri üretildi, model eğitildi (aynı metrikler: hibrit F1 0.8658, RF ROC-AUC 0.9919), demo veritabanı oluşturuldu, `/login` 200 döndü. Playwright ile ekran görüntüleri (sonradan 33 görüntü, 1920x1080 tam sayfa) (`docs/ekran_goruntuleri/`, `python -m scripts.ekran_goruntuleri`). `README.md`, `docs/mimari.md`, `docs/RAPOR_MATERYALLERI.md`, `docs/LEARNING.md` yazıldı. `run.py`'ye `--no-browser` / `FATURAKALKAN_NO_BROWSER` seçeneği eklendi.

## Kararlar
| # | Karar | Gerekçe |
|---|---|---|
| K1 | Proje kökü, `PROJECT.md`'nin bulunduğu klasördür (ayrı bir `faturakalkan/` alt klasörü açılmadı). | Spesifikasyon dosyası zaten proje kökünde. |
| K2 | Commit kimliği repo-yerel olarak `amiralkavun` yapıldı (global Git ayarı değiştirilmedi). | Geliştiricinin açık talimatı: "kullanman gereken github accountu amiralkavun". |
| K3 | `baslat` betiklerinde model eğitimi, demo verisinden **önce** çalışır. | Demo verisi eklenirken işlemler modelle skorlanır; böylece uyarı ekranı ilk açılışta gerçek model skorlarıyla dolu olur. Model repoya eklendiği için normalde bu adım zaten atlanır. |
| K5 | Formlar tek dosyada: `app/forms.py` (Bölüm 3'teki ağaçta yoktu). | Blueprint dosyalarını kısa tutar; tüm doğrulama kuralları tek yerde. |
| K6 | E-posta doğrulaması regex ile yapıldı (`email-validator` paketi eklenmedi). | Bölüm 2 dışı paket eklememek için; e-posta gönderimi olmadığından format kontrolü yeterli. |
| K7 | Yaygın parola listesi: SecLists `xato-net-10-million-passwords-1000.txt` (1000 parola). Parolanın kendisi **veya** sonundaki rakam/semboller atılmış kökü listedeyse reddedilir (ör. `Password2026!`). | Listedeki parolaların neredeyse hiçbiri diğer kuralları geçemeyeceğinden, kök kontrolü olmadan liste kontrolü etkisiz kalırdı. |
| K8 | IP engeli sadece kimlik doğrulama uç noktalarını (giriş, 2FA) etkiler; engelli IP 429 alır. | Yerel demo sırasında 127.0.0.1 engellenirse adminin paneli açıp engeli kaldırabilmesi için. |
| K9 | Admin'in "kilitle" işlemi hesabı süresiz devre dışı bırakır (`is_active=False`); otomatik brute-force kilidi `locked_until` ile 15 dakikadır. "Kilidi aç" ikisini de sıfırlar. | Spesifikasyondaki iki farklı kilit kavramını ayırmak için. |
| K10 | Başarısız deneme sayacı = min(sayaç+1, son 10 dk'daki başarısız deneme sayısı). Başarılı giriş ve admin kilit açması sayacı sıfırlar. | Admin kilidi açtıktan sonra eski denemeler yüzünden hesabın hemen tekrar kilitlenmemesi için. |
| K11 | 2FA kurulumunda secret, kod doğrulanana kadar şifreli olarak veritabanında (etkin değil) bekletilir. | Secret'ı imzalı ama şifresiz Flask oturum çerezine koymamak için. |
| K12 | İş mantığı `app/services.py` dosyasında; tespit orkestrasyonu `app/detection/engine.py` dosyasında (Bölüm 3 ağacında yoktu). | "route → servis fonksiyonu → model" katmanlamasını ağaçtaki dosyaları şişirmeden uygulamak için. |
| K13 | CSV içe aktarma "ya hep ya hiç": tek bir hatalı satır varsa hiçbir satır eklenmez, ilk 20 hata gösterilir. Sınır: 2 MB / 5000 satır. | Kısmi içe aktarmanın yol açacağı mükerrer kayıtları önlemek için. |
| K14 | Fatura silinince bağlı otomatik gider işlemi silinmez, sadece bağlantısı (`invoice_id`) kaldırılır. | Ödeme gerçekten yapılmıştır; gelir-gider geçmişi bozulmamalı. |
| K15 | `WTForms<3.4` sabitlendi. | 3.4'te SelectField tuple seçenekleri kaldırılacak (uyarı veriyor). |
| K16 | Grafik verileri `<script type="application/json">` bloklarında `tojson` ile taşınır, `static/js/charts.js` çizer. | CSP `script-src 'self'` altında satır içi çalıştırılabilir script olmadan grafik çizmek için. JSON bloğu çalıştırılmaz. |
| K17 | CSV dışa aktarmada `= + - @` ile başlayan hücrelerin başına `'` eklenir (CSV/formula injection). | Kullanıcı verisi (ör. işyeri adı) Excel'de formül olarak çalışmasın. |
| K18 | Fatura ve işlemler için **ayrı** modeller eğitilir (ikisi de aynı `fraud_model.joblib` paketinde). | Özellik kümeleri tamamen farklı; tek modelde birleştirmek anlamsız olurdu. Kalite eşikleri işlem modeli için test edilir (ana model). |
| K19 | Modeller yalnızca **gider** işlemlerini skorlar; gelir işlemleri ve fatura ödemesinden otomatik oluşan gider işlemleri skorlanmaz (fatura zaten ayrıca skorlanır). | Dolandırıcılık senaryolarının hepsi para çıkışıdır. |
| K20 | Ek kural **R7**: yeni alıcıya, normalin ≥ 8 katı ve ≥ 5.000 TL havale. R6 tanımı: aynı türde ≥ 2 geçmiş faturası olan kullanıcıya hiç görülmemiş sağlayıcıdan fatura. | R1–R6 hesap ele geçirme transferini kapsamıyordu. R6'nın ilk hâli kullanıcının ilk ayındaki her yeni fatura türünde yanlış alarm veriyordu (114 FP → 0). R7'deki mutlak alt sınır yanlış alarmları 123'ten 29'a indirdi. |
| K21 | Veri üreticisine "zor negatifler" (AVM turu, uygulama içi küçük alımlar, seyahatte gece harcaması, yeni alıcıya meşru büyük havale, meşru çift alım) ve "sinsi" dolandırıcılık varyantları eklendi. | İlk sürümde test F1 ≈ 0,98 / ROC-AUC ≈ 1,000 çıkıyordu; bu, verinin gerçekçi olmayacak kadar kolay olduğunu gösteriyordu. Zorlaştırma sonrası sonuçlar daha anlamlı. |
| K22 | Eşik, eğitim setindeki 5-fold **out-of-fold** olasılıklar (validation) üzerinde seçilir; test seti eşik seçiminde kullanılmaz. | Bölüm 6.4'teki "eşik test setinde değil validation üzerinde seçilir" şartı; ayrı bir validation bölmesine göre veriyi daha verimli kullanır. |
| K23 | Uyarıdaki "en etkili özellikler" = RF özellik önemi × normal sınıfa göre |z-skoru|. | SHAP gibi ek paket gerektirmeyen, sunumda anlatılabilir bir açıklama yöntemi. |
| K24 | Demo parolaları: `Kalkan!Yonetim2026`, `Fatura!Takip2026`, `Butce!Plan2026`. | İlk seçilen parolalar (`Demo!Fatura2026` vb.) kullanıcı adını içerdiği için uygulamanın kendi parola politikasına takılıyordu (test yakaladı). |
| K25 | Demo kullanıcısının 30 günden eski uyarılarına gerçek etikete göre örnek geri bildirim (onaylandı / yanlış alarm) verilir, yenileri açık bırakılır. | Uyarı ekranı ve admin model sayfasındaki canlı istatistikler ilk açılışta boş görünmesin. |
| K26 | "Bu işlemi ben yaptım" geri bildirimi ilgili kaydın kırmızı işaretini kaldırır; "bana ait değil" işareti korur. | Kullanıcının listede gereksiz kırmızı rozet görmemesi için; risk skoru ve uyarı kaydı silinmez. |
| K27 | Simülasyon ayrı, geçici bir veritabanında ve **CSRF açıkken** çalışır; saldırgan token'ı sayfadan alır. Giriş zaman eşitleme (0,35 sn) açık bırakıldı. | Gerçek `instance/` verisini kirletmemek ve gerçekçi olmak için. |
| K28 | SQL injection payload'ları her biri farklı IP'den gönderilir. | Aynı IP'den gönderilirse 5. denemede IP engeli (G3) devreye girer ve sorgu katmanı test edilemezdi; bu durum raporda yorum olarak belirtildi. |
| K29 | Simülasyondaki "kullanıcı adı numaralandırma (zamanlama)" senaryosu spesifikasyondaki tabloya ek olarak eklendi. Dolandırıcılık senaryolarında "geçti" ölçütü ≥ %70 tespit, yanlış alarmda ≤ %2. | G2'deki "sabit süreli cevap" şartını ölçmek için. Spesifikasyon dolandırıcılık için sadece "oran raporlanır" diyordu; ölçüt tabloyu okunur kılmak için seçildi. |
| K30 | Sahte faturalar simülasyonda tek tek eklenip değerlendirildikten sonra silinir. | Art arda eklenen şişirilmiş faturalar sağlayıcı medyanını yükseltip sonraki denemeleri etkilemesin (her deneme bağımsız). |
| K31 | Ekran görüntüleri geçici bir `instance` klasöründe, demo verisi + simüle saldırılarla (brute-force, spraying, elle bozulan denetim kaydı) oluşturulur. | Gerçek `instance/` verisini kirletmeden güvenlik ekranlarını dolu göstermek için. |
| K32 | Rapor materyallerinde yalnızca var olduğundan emin olunan kaynaklar kullanıldı; sayfa/DOI'si kesin olmayan (PaySim) `[DOĞRULANMALI]` işaretli. Güncel istatistik uydurulmadı; öğrencilerin resmi kaynaklardan eklemesi önerildi. | Bölüm 13 kuralı. |
| K33 | GitHub deposu **özel (private)** olarak oluşturuldu. | Spesifikasyon görünürlük belirtmiyordu; herkese açmak geri alınması zor bir işlem olduğu için karar geliştiriciye bırakıldı (GitHub ayarlarından tek tıkla açılabilir). |
| K34 | Ekran görüntüleri 1920x1080 tam sayfa, açıklayıcı adlarla yeniden alındı; 2FA kurulum ekranındaki elle giriş anahtarı bulanıklaştırıldı. Saldırı simülasyonu CSRF kapalı ayrı bir uygulama nesnesiyle aynı geçici veritabanında yapılıyor. | Önceki sürümde simülasyon istekleri CSRF kontrolüne takıldığı için admin güvenlik izleme ekranı boş çıkıyordu. |
| K4 | Kurulumun tamamlandığı `.venv/.kurulum_tamam` işaret dosyasıyla izlenir. | Paket yüklemesi yarıda kesilirse bir sonraki çalıştırmada tekrar denenir. |

## Engeller
- Yok.

## Karşılaşılan hatalar ve çözümleri
- `email-validator` paketi gerekmesi → e-posta regex ile doğrulandı (K6).
- SecLists'teki ilk denenen dosya adresi 404 → `xato-net-10-million-passwords-1000.txt` kullanıldı.
- R6/R7 çok yanlış alarm üretti → tanımlar daraltıldı (K20).
- Veri fazla kolaydı (F1 0,98) → zor negatifler ve sinsi senaryolar (K21).
- Demo parolaları politika testine takıldı → değiştirildi (K24).
- Testlerde kapanmamış SQLite bağlantısı uyarıları → her testten sonra motorlar `dispose` ediliyor.
- pandas `dayofweek` kullanımdan kaldırma uyarısı → `day_of_week`.
- Git Bash'ten `baslat.bat` çağrısı Unicode yolda başarısız → PowerShell/cmd üzerinden çalıştırıldı (betiğin kendisinde sorun yok).

## Ölçülen metrikler
Kaynak: `reports/metrics.json` (test seti, %30, seed 42). Veri: 63398 gider işlemi (%2.66 dolandırıcılık), 3433 fatura.

| İşlemler | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| Sahte (hep normal) | 0.9734 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |
| LR | 0.9586 | 0.3842 | 0.9267 | 0.5432 | 0.9858 |
| RF | 0.9944 | 0.8966 | 0.8931 | 0.8948 | 0.9919 |
| IF | 0.9767 | 0.5581 | 0.5802 | 0.5689 | 0.9555 |
| Kurallar | 0.9840 | 0.7959 | 0.5327 | 0.6382 | 0.7646 |
| Hibrit | 0.9926 | 0.8333 | 0.9010 | 0.8658 | 0.9897 |

- Kalite eşikleri: hibrit F1 = **0.8658** (≥ 0,80 ✔), RF ROC-AUC = **0.9919** (≥ 0,90 ✔).
- Faturalar: hibrit F1 = 1.0000, RF ROC-AUC = 1.0000 (fatura senaryoları sentetik veride kolay ayrışıyor; raporda sınırlılık olarak belirtilmeli).
