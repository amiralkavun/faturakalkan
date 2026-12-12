# FaturaKalkan — Ders Raporu Materyalleri

> **Bu doküman raporun kendisi değil, ham maddesidir.** Hocanın verdiği şablona göre raporu öğrenciler yazacaktır. Her bölüm, şablondaki ilgili başlık için kullanılabilecek bilgileri, rakamları, tabloları ve görsel yollarını içerir.
>
> **⚠️ Kaynaklar hakkında önemli not:** Bölüm 4'teki kaynaklar, var olduğundan emin olunan çalışmalardan seçilmiştir; ancak **her kaynağı (yazar, başlık, yayın yeri, yıl, sayfa, DOI) raporda kullanmadan önce kendiniz kontrol edin** (Google Scholar, IEEE Xplore, DOI çözümleyici: `https://doi.org/<DOI>`). Emin olunamayan ayrıntılar `[DOĞRULANMALI]` ile işaretlenmiştir.
>
> **Rakamlar:** Buradaki tüm metrikler `reports/` klasöründeki gerçek çıktılardan alınmıştır (`metrics.json`, `metrics.md`, `scenario_detection.md`, `error_analysis.md`, `saldiri_simulasyonu.md`). Model yeniden eğitilirse rakamlar değişebilir; raporu yazarken bu dosyalardan son değerleri kontrol edin.

---

## 1. Özet için veriler

**Amaç:** Kişisel fatura ve gelir-gider verilerini güvenli biçimde saklayan bir web uygulaması geliştirmek; bu uygulamada (1) OWASP Top 10 tehditlerine karşı katmanlı güvenlik kontrolleri uygulamak ve (2) kural tabanlı motor ile makine öğrenmesini birleştiren hibrit bir sistemle şüpheli işlem, anormal fatura ve giriş saldırılarını tespit etmek.

**Yöntemler:**
- Python 3 / Flask, SQLite, Jinja2 + Bootstrap 5; Argon2id, Fernet (AES-128-CBC + HMAC-SHA256), TOTP (RFC 6238)
- 14 güvenlik gereksinimi (G1–G14), her biri otomatik testle doğrulandı (toplam 82 pytest testi)
- 80 kullanıcı profilinden üretilen **etiketli sentetik veri** (seed 42)
- 7 açıklanabilir kural (R1–R7) + Logistic Regression, Random Forest, Isolation Forest
- Stratified %70/%30 bölme, 5-fold cross-validation, GridSearchCV, validation üzerinde eşik seçimi
- Gerçek HTTP istekleriyle 17 senaryoluk saldırı simülasyonu

**Veri seti:** 64.481 işlem (63.398 gider + 1.083 gelir), 3.433 fatura; gider işlemlerinin %2,66'sı (1.684), faturaların %3,06'sı (105) dolandırıcılık. 4 işlem + 2 fatura dolandırıcılık senaryosu.

**Başarı oranları (test seti, 19.020 işlem / 505 dolandırıcılık):**
- Hibrit sistem (kural VEYA Random Forest): **Precision 0,8333 · Recall 0,9010 · F1 0,8658 · ROC-AUC 0,9897**
- Random Forest: F1 0,8948 · ROC-AUC 0,9919 · PR-AUC 0,9458
- Faturalar: hibrit F1 1,0000 (32/32; sentetik fatura senaryoları kolay ayrışıyor)
- "Her şeye normal diyen" sahte model accuracy 0,9734 alıp hiçbir dolandırıcılığı yakalamadı → accuracy'nin yanıltıcılığı gösterildi
- Saldırı simülasyonu: 9/9 güvenlik senaryosu engellendi (%100); eğitimde görülmemiş veriyle (seed 777) üretilen 300 sahte işlem/faturanın 281'i tespit edildi (%93,7); normal işlemlerde yanlış alarm %0,45

**Yenilikçi yönler:**
- Kural motoru ile ML'in "VEYA" ile birleştirildiği, her uyarıda **gerekçe** (kural metni + model olasılığı + en etkili özellikler) gösteren açıklanabilir hibrit tespit
- Eğitim ve uygulamada **aynı** özellik fonksiyonlarının kullanılması (eğitim/çıkarım tutarlılığı), özelliklerin yalnızca geçmişe bakması (gerçek zamanlı koşullar)
- Değiştirilemez, **hash zincirli** denetim kaydı ve bozulan kaydı bulan doğrulama
- Brute-force (hesap bazlı) ve password spraying (IP bazlı) tespitinin birlikte çalışması; dağıtık brute-force'un hesap kilidiyle durdurulması
- Kullanıcı geri bildirimi ("ben yaptım / bana ait değil") ile canlı precision ölçümü
- Tek tıkla kurulum, internetsiz çalışma

### Özet taslağı (≈230 kelime)

Kişisel finans verileri; parola kırma, hesap ele geçirme, kart dolandırıcılığı ve sahte fatura gibi tehditlerle karşı karşıyadır. Bu çalışmada, faturaların ve gelir-gider işlemlerinin güvenli biçimde takip edildiği FaturaKalkan adlı bir web uygulaması geliştirilmiştir. Uygulama iki eksende tasarlanmıştır. Birinci eksende OWASP Top 10 kapsamındaki tehditlere karşı katmanlı önlemler uygulanmıştır: Argon2id ile parola saklama, TOTP tabanlı iki faktörlü doğrulama, hesap ve IP bazlı giriş saldırısı tespiti, CSRF, XSS, SQL enjeksiyonu ve IDOR korumaları, dosya imzası denetimli ve şifreli dosya yükleme, hassas alanların Fernet ile şifrelenmesi ve hash zincirli değiştirilemez denetim kaydı. On dört güvenlik gereksiniminin her biri otomatik testlerle doğrulanmıştır. İkinci eksende, açıklanabilir kurallar ile Random Forest modelini birleştiren hibrit bir dolandırıcılık tespit sistemi geliştirilmiştir. Gerçek finansal veri kişisel veri olduğundan, üç kullanıcı profili ve altı dolandırıcılık senaryosu içeren etiketli sentetik bir veri seti üretilmiştir. Logistic Regression, Random Forest ve Isolation Forest modelleri stratified bölme, beş katlı çapraz doğrulama ve ızgara araması ile karşılaştırılmıştır. Test setinde hibrit sistem 0,866 F1 ve 0,990 ROC-AUC, Random Forest 0,992 ROC-AUC değerine ulaşmıştır; her işlemi normal sayan bir modelin 0,973 accuracy elde etmesi, dengesiz veride accuracy ölçütünün yanıltıcılığını göstermiştir. Gerçek HTTP istekleriyle yürütülen saldırı simülasyonunda dokuz güvenlik senaryosunun tamamı engellenmiş, eğitimde görülmemiş verilerle üretilen sahte işlem ve faturaların %93,7'si tespit edilmiştir. Sonuçlar, güvenli tasarım ile açıklanabilir anomali tespitinin küçük ölçekli finans uygulamalarında birlikte uygulanabileceğini göstermektedir.

**Anahtar kelimeler:** web uygulaması güvenliği, dolandırıcılık tespiti, anomali tespiti, Random Forest, brute-force, OWASP

### Abstract draft (≈220 words)

Personal financial data is exposed to threats such as password cracking, account takeover, card fraud and fake invoices. This study presents FaturaKalkan, a web application for securely tracking utility bills and income-expense transactions, designed along two axes. First, layered countermeasures against OWASP Top 10 threats were implemented: Argon2id password hashing, TOTP-based two-factor authentication, account- and IP-based login attack detection, protection against CSRF, XSS, SQL injection and IDOR, signature-checked encrypted file uploads, Fernet encryption of sensitive fields, and a tamper-evident hash-chained audit log. Each of the fourteen security requirements is verified by automated tests. Second, a hybrid fraud detection system combining explainable rules with a Random Forest model was developed. Because real financial data is personal data, a labelled synthetic dataset with three user profiles and six fraud scenarios was generated. Logistic Regression, Random Forest and Isolation Forest were compared using a stratified split, five-fold cross-validation and grid search. On the test set, the hybrid system achieved an F1 score of 0.866 and a ROC-AUC of 0.990, while Random Forest reached a ROC-AUC of 0.992; a model labelling every transaction as normal obtained 0.973 accuracy, illustrating why accuracy is misleading on imbalanced data. In an attack simulation using real HTTP requests, all nine security scenarios were blocked and 93.7% of fraudulent transactions and invoices generated from unseen data were detected. The results indicate that secure design and explainable anomaly detection can be combined effectively in small-scale financial applications.

**Keywords:** web application security, fraud detection, anomaly detection, random forest, brute-force attacks, OWASP

---

## 2. Giriş için

**Problem tanımı:**
- **Kart dolandırıcılığı:** Çalınan kart bilgileriyle kısa sürede yüksek tutarlı harcama; kartın geçerliliğini anlamak için küçük tutarlı "kart testi" işlemleri.
- **Hesap ele geçirme (ATO):** Ele geçirilen hesaptan saldırganın kendi kontrolündeki yeni bir alıcıya para transferi.
- **Kimlik doğrulama saldırıları:** Tek hesaba çok sayıda parola denenmesi (brute-force), çok sayıda hesaba az sayıda yaygın parola denenmesi (password spraying), sızdırılmış kullanıcı adı/parola çiftlerinin denenmesi (credential stuffing).
- **Fatura dolandırıcılığı:** Sahte kurum adına düzenlenmiş fatura (fake provider), olağandışı yüksek / hatalı fatura, mükerrer tahsilat.

**Neden ciddi bir tehdit?** Finansal veriler hem doğrudan maddi kayba hem de kişisel veri ihlaline yol açar. Kullanıcılar parolalarını birden çok sitede tekrar kullandığı için tek bir sızıntı başka hesapları da tehlikeye atar. Web uygulamalarındaki erişim kontrolü hataları ve enjeksiyon açıkları OWASP Top 10 listesinin üst sıralarındadır. (Güncel istatistikler için resmi kaynaklardan — ör. ulusal CERT/USOM duyuruları, bankacılık birlikleri raporları — **güncel** ve **doğrulanmış** rakam kullanın; bu dokümanda rakam uydurulmamıştır.)

**Amaç:** (1) Güvenlik gereksinimleri test edilmiş bir finans takip uygulaması geliştirmek, (2) açıklanabilir hibrit tespit sistemi kurmak ve standart metriklerle değerlendirmek, (3) sistemi gerçek saldırı senaryolarıyla sınamak.

**Kapsam:** Tek kullanıcılı/küçük ölçekli yerel web uygulaması; fatura ve işlem yönetimi; 14 güvenlik gereksinimi; 6 dolandırıcılık senaryosu; 2 giriş saldırısı türü.

**Sınırlılıklar:**
- Veri **sentetiktir**: senaryolar araştırmacılar tarafından tanımlandığı için model bu senaryoları "öğrenmiştir"; gerçek saldırganların davranışı farklı olabilir. Saldırı simülasyonu farklı bir seed kullansa da aynı üretici mantığını kullanır → sonuçlar iyimser bir üst sınırdır.
- Fatura senaryoları sentetik veride çok kolay ayrışmıştır (F1 = 1,0); gerçek dünyada bu kadar net olması beklenmez.
- Uygulama yerelde HTTP üzerinden çalışır; HTTPS, üretim ortamında ters vekil sunucuya bırakılmıştır (`SESSION_COOKIE_SECURE=1` desteklenir).
- Flask geliştirme sunucusu ve SQLite tek sunuculu küçük ölçek içindir.
- Şifreleme anahtarı uygulama ile aynı makinede (`instance/`) tutulur; anahtar yönetimi (HSM/KMS) kapsam dışıdır.
- TOTP kodlarının 30 sn'lik pencere içinde tekrar kullanımı (replay) engellenmez.
- IP adresine dayalı engel; NAT arkasındaki kullanıcıları birlikte etkileyebilir, botnet ile atlatılabilir (hesap kilidi bunu kısmen telafi eder).

---

## 3. Kuramsal arka plan için

**Saldırı tespit sistemleri (IDS) ve anomali tespiti:** IDS'ler imza tabanlı (bilinen saldırı kalıpları) ve anomali tabanlı (normal davranıştan sapma) olarak ikiye ayrılır. Bu projede kural motoru imza/kural tabanlı yaklaşıma, Isolation Forest anomali tabanlı yaklaşıma, Random Forest ise etiketli veriden öğrenen denetimli sınıflandırmaya karşılık gelir. `login_monitor.py` küçük, uygulama düzeyinde bir IDS gibi çalışır (giriş olaylarını izler, eşik aşılınca engeller ve uyarır).

**Dolandırıcılık tespiti:** Davranışsal özellikler (kişinin normal harcamasına oran, saat, konum, hız/sıklık — "velocity" özellikleri, yeni işyeri) ile çalışılır. Temel zorluklar: aşırı dengesiz sınıflar, kavram kayması (dolandırıcıların davranış değiştirmesi), etiket gecikmesi, açıklanabilirlik ihtiyacı.

**OWASP Top 10 (2021):** A01 Broken Access Control (IDOR, CSRF, yetki yükseltme), A02 Cryptographic Failures (parola/veri şifreleme), A03 Injection (SQLi, XSS), A04 Insecure Design, A05 Security Misconfiguration (başlıklar, debug), A07 Identification and Authentication Failures (brute-force, oturum), A09 Security Logging and Monitoring Failures (denetim kaydı).

**Kullanılan algoritmalar (kısa ve anlaşılır):**
- **Argon2id:** Bellek-yoğun (memory-hard) parola özetleme fonksiyonu; GPU/ASIC ile toplu tahmin maliyetini artırır. Her parolaya rastgele salt eklenir.
- **Fernet:** AES-128-CBC ile şifreleme + HMAC-SHA256 ile bütünlük; değiştirilmiş şifreli veri çözülemez.
- **TOTP:** Paylaşılan gizli anahtar ve zamandan (30 sn adım) HMAC ile türetilen 6 haneli kod.
- **SHA-256 hash zinciri:** Her kayıt bir öncekinin hash'ini içerir; bir halka değişirse zincir kırılır (blok zincirindeki fikrin basit hâli).
- **Logistic Regression:** Özelliklerin ağırlıklı toplamını sigmoid ile 0–1 olasılığa çeviren doğrusal model; doğrusal olmayan ilişkileri yakalayamaz.
- **Random Forest:** Verinin ve özelliklerin rastgele alt kümeleriyle eğitilmiş çok sayıda karar ağacının oylaması; doğrusal olmayan etkileşimleri yakalar, aşırı öğrenmeye tek ağaçtan daha dayanıklıdır.
- **Isolation Forest:** Rastgele bölmelerle veriyi ayırır; anormal noktalar daha az bölmeyle "yalıtılır". Etiket gerektirmez.
- **Metrikler:** Precision = TP/(TP+FP), Recall = TP/(TP+FN), F1 = harmonik ortalama, ROC-AUC = eşikten bağımsız ayırma gücü, PR-AUC = dengesiz veride daha bilgilendirici özet.

---

## 4. Literatür taraması için

> **Her kaynağı kendiniz doğrulayın.** Aşağıdaki kaynaklar IEEE biçimindedir. DOI'leri `https://doi.org/` önekiyle açarak kontrol edebilirsiniz.

[1] F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation Forest," in *Proc. 8th IEEE Int. Conf. Data Mining (ICDM)*, Pisa, Italy, 2008, pp. 413–422, doi: 10.1109/ICDM.2008.17.

[2] L. Breiman, "Random Forests," *Machine Learning*, vol. 45, no. 1, pp. 5–32, 2001, doi: 10.1023/A:1010933404324.

[3] R. J. Bolton and D. J. Hand, "Statistical fraud detection: A review," *Statistical Science*, vol. 17, no. 3, pp. 235–255, 2002, doi: 10.1214/ss/1042727940.

[4] S. Bhattacharyya, S. Jha, K. Tharakunnel, and J. C. Westland, "Data mining for credit card fraud: A comparative study," *Decision Support Systems*, vol. 50, no. 3, pp. 602–613, 2011, doi: 10.1016/j.dss.2010.08.008.

[5] A. Dal Pozzolo, G. Boracchi, O. Caelen, C. Alippi, and G. Bontempi, "Credit card fraud detection: A realistic modeling and a novel learning strategy," *IEEE Trans. Neural Netw. Learn. Syst.*, vol. 29, no. 8, pp. 3784–3797, 2018, doi: 10.1109/TNNLS.2017.2736643.

[6] H. He and E. A. Garcia, "Learning from imbalanced data," *IEEE Trans. Knowl. Data Eng.*, vol. 21, no. 9, pp. 1263–1284, 2009, doi: 10.1109/TKDE.2008.239.

[7] N. V. Chawla, K. W. Bowyer, L. O. Hall, and W. P. Kegelmeyer, "SMOTE: Synthetic minority over-sampling technique," *J. Artif. Intell. Res.*, vol. 16, pp. 321–357, 2002, doi: 10.1613/jair.953.

[8] V. Chandola, A. Banerjee, and V. Kumar, "Anomaly detection: A survey," *ACM Comput. Surv.*, vol. 41, no. 3, Art. no. 15, 2009, doi: 10.1145/1541880.1541882.

[9] T. Saito and M. Rehmsmeier, "The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets," *PLoS ONE*, vol. 10, no. 3, Art. no. e0118432, 2015, doi: 10.1371/journal.pone.0118432.

[10] T. Fawcett, "An introduction to ROC analysis," *Pattern Recognit. Lett.*, vol. 27, no. 8, pp. 861–874, 2006, doi: 10.1016/j.patrec.2005.10.010.

[11] J. Bonneau, "The science of guessing: Analyzing an anonymized corpus of 70 million passwords," in *Proc. IEEE Symp. Security and Privacy (S&P)*, 2012, pp. 538–552, doi: 10.1109/SP.2012.49.

[12] D. Wang, Z. Zhang, P. Wang, J. Yan, and X. Huang, "Targeted online password guessing: An underestimated threat," in *Proc. ACM Conf. Computer and Communications Security (CCS)*, 2016, pp. 1242–1254, doi: 10.1145/2976749.2978339.

[13] A. Biryukov, D. Dinu, and D. Khovratovich, "Argon2: New generation of memory-hard functions for password hashing and other applications," in *Proc. IEEE European Symp. Security and Privacy (EuroS&P)*, 2016, pp. 292–302, doi: 10.1109/EuroSP.2016.31.

[14] D. M'Raihi, S. Machani, M. Pei, and J. Rydell, "TOTP: Time-Based One-Time Password Algorithm," IETF RFC 6238, May 2011, doi: 10.17487/RFC6238.

[15] E. A. Lopez-Rojas, A. Elmir, and S. Axelsson, "PaySim: A financial mobile money simulator for fraud detection," in *Proc. 28th European Modeling and Simulation Symp. (EMSS)*, Larnaca, Cyprus, 2016 [DOĞRULANMALI: sayfa numaraları ve DOI].

[16] F. Pedregosa *et al.*, "Scikit-learn: Machine learning in Python," *J. Mach. Learn. Res.*, vol. 12, pp. 2825–2830, 2011.

[17] OWASP Foundation, "OWASP Top 10:2021," 2021. [Çevrimiçi]. Erişim: https://owasp.org/Top10/ [erişim tarihini ekleyin].

[18] OWASP Foundation, "Password Storage Cheat Sheet," OWASP Cheat Sheet Series. [Çevrimiçi]. Erişim: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html [erişim tarihini ekleyin].

### Karşılaştırmalı tablo taslağı

| Kaynak | Problem | Yöntem | Veri | Bu projeyle ilişkisi |
|---|---|---|---|---|
| [1] Liu vd. 2008 | Anomali tespiti | Isolation Forest | Çeşitli kıyas veri setleri | Denetimsiz karşılaştırma modeli olarak kullanıldı |
| [2] Breiman 2001 | Sınıflandırma | Random Forest | Çeşitli | Ana model |
| [3] Bolton & Hand 2002 | Dolandırıcılık tespiti (derleme) | İstatistiksel ve ML yöntemleri | Derleme | Denetimli/denetimsiz ayrımı, davranış profili fikri |
| [4] Bhattacharyya vd. 2011 | Kredi kartı dolandırıcılığı | LR, SVM, RF karşılaştırması | Gerçek kart işlemleri | RF'nin LR'ye üstünlüğü bu projede de gözlendi |
| [5] Dal Pozzolo vd. 2018 | Kart dolandırıcılığı | Gerçekçi değerlendirme, geri bildirim | Gerçek işlemler | Kullanıcı geri bildirimi ve kavram kayması tartışması |
| [6] He & Garcia 2009 | Dengesiz veri | Yeniden örnekleme, maliyet duyarlı öğrenme | Derleme | `class_weight='balanced'` seçimi |
| [7] Chawla vd. 2002 | Dengesiz veri | SMOTE | Çeşitli | Alternatif (kullanılmadı, gelecek çalışma) |
| [9] Saito & Rehmsmeier 2015 | Değerlendirme | PR eğrisi vs ROC | Simülasyon + gerçek | PR-AUC'nin raporlanma gerekçesi |
| [11] Bonneau 2012 | Parola güvenliği | Parola dağılımı analizi | 70 milyon parola | Yaygın parola listesi (G1) gerekçesi |
| [12] Wang vd. 2016 | Çevrimiçi parola tahmini | Hedefli tahmin | Sızdırılmış parolalar | Brute-force / spraying korumasının (G2, G3) gerekçesi |
| [13] Biryukov vd. 2016 | Parola özetleme | Argon2 | — | G1'de Argon2id seçimi |
| [15] Lopez-Rojas vd. 2016 | Finansal sentetik veri | Ajan tabanlı simülasyon | Sentetik | Sentetik veri yaklaşımının literatürdeki karşılığı |

---

## 5. Sistem mimarisi için

- Genel mimari, veri akışı, güvenlik katmanları, giriş akışı, hash zinciri, model mimarisi ve ER diyagramı: **[docs/mimari.md](mimari.md)** (Mermaid).
- Mermaid diyagramlarını PNG'ye çevirmek için: diyagram kodunu https://mermaid.live adresine yapıştırıp "PNG" olarak indirin (veya VS Code "Markdown Preview Mermaid Support" eklentisi). Rapora eklenecek önerilen diyagramlar: *Genel mimari*, *Veri akışı (fatura ekleme)*, *Giriş akışı ve saldırı tespiti*, *Tespit sistemi*.

**Güvenlik mimarisi (katmanlar ve kontroller):**

| Katman | Kontroller | Dosyalar |
|---|---|---|
| HTTP | CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, Cache-Control | `app/security/headers.py` |
| Kimlik doğrulama | Argon2id, parola politikası, TOTP, hesap kilidi, IP engeli, sabit süreli cevap | `passwords.py`, `totp.py`, `login_monitor.py`, `blueprints/auth.py` |
| Oturum | Oturum yenileme, HttpOnly/SameSite, 30 dk zaman aşımı, CSRF | `headers.py`, `extensions.py`, `forms.py` |
| Yetkilendirme | `user_id` filtresi (404), `admin_required` (403) | `blueprints/*.py`, `decorators.py` |
| Veri | ORM, otomatik kaçışlama, Fernet, Decimal, CSV formül kaçışlama | `models.py`, `crypto.py`, `uploads.py`, `services.py` |
| İzleme | LoginAttempt, hash zincirli AuditLog, Alert, admin paneli | `audit.py`, `blueprints/admin.py` |

**Model mimarisi:** Özellikler (21 işlem / 18 fatura) → kural motoru (R1–R7) ve Random Forest → hibrit karar (herhangi bir kural **VEYA** RF olasılığı ≥ eşik; işlemler için eşik 0,54, faturalar için 0,40) → risk skoru + uyarı (gerekçe).

---

## 6. Veri seti için

**Neden sentetik?** Gerçek banka ve fatura verisi kişisel veridir (KVKK); erişim ve paylaşım mümkün değildir. Etiketli sentetik veri, her kaydın gerçek sınıfının bilinmesini ve sonuçların tekrarlanabilmesini (sabit seed) sağlar.

**Üretici:** `ml/generate_data.py` · `python -m ml.generate_data --seed 42` · Dönem: 01.01.2025–31.12.2025

**Kullanıcı profilleri (80 kullanıcı):** öğrenci 31, çalışan 32, aile 17. Profiller; gelir düzeni (burs/maaş günü ve tutarı), günlük işlem sıklığı (1,3 / 1,8 / 2,4), harcama ölçeği, kategori ağırlıkları, kira olasılığı ve fatura türleri bakımından farklıdır. Her kullanıcının bir yaşadığı şehri, kategori başına favori işyerleri ve tanıdık alıcıları vardır; yılda 1–3 seyahati olur (seyahatte harcamalar başka şehirdedir).

**Normal davranış:** Kategoriye özgü saat dağılımları (öğle/akşam yemeği, işe gidiş-dönüş vb.), log-normal tutarlar, mevsimsel faturalar (doğalgaz kışın ~1,6×, yazın ~0,65×; elektrik yazın ~1,25×), fatura son ödeme tarihleri arasında ödeme.

**Zor negatifler (meşru ama şüpheli görünen):** büyük alışveriş, AVM turu (1–2 saatte 3–6 işlem), uygulama içi küçük online alımlar, seyahatte gece harcaması, yeni alıcıya meşru büyük havale, aynı işyerinden aynı tutarda iki meşru alım.

**Dolandırıcılık senaryoları:**

| Senaryo | Açıklama | Satır (tüm veri) |
|---|---|---|
| `card_theft_burst` | 1 saatte 3–7 yüksek tutarlı harcama, çoğunlukla gece ve başka şehirde; %30'u "sinsi" (kendi şehrinde, gündüz, 1,5–5× tutar) | 768 |
| `card_testing` | 10 dk içinde 4–10 adet ≤20 TL online işlem; %25'i eşiğin biraz üstünde (20–60 TL) | 599 |
| `account_takeover_transfer` | Yeni alıcıya normalin 10–30 katı transfer; %30'u daha düşük (4–10×) | 184 |
| `duplicate_charge` | Aynı işyeri ve tutar 1–8 dk içinde tekrar | 133 |
| `inflated_invoice` | Fatura, aynı sağlayıcının normalinin 2,8–5 katı | 49 |
| `fake_provider_invoice` | Daha önce hiç görülmemiş sağlayıcıdan fatura | 56 |

**Kolonlar:**
- `transactions.csv` (64.481 satır): `tx_id, user_id, profile, home_city, occurred_at, type, category, amount, merchant, channel, city, is_fraud, scenario`
- `invoices.csv` (3.433 satır): `invoice_id, user_id, invoice_type, provider, amount, period, issue_date, due_date, is_fraud, scenario`

**Veri türleri:** sayısal (tutar), zaman (tarih-saat), kategorik (kategori, kanal, şehir, işyeri, fatura türü, sağlayıcı), ikili etiket (`is_fraud`), çok sınıflı senaryo etiketi.

**Sınıf dağılımı:** Gider işlemleri 61.714 normal / 1.684 dolandırıcılık (%2,66). Faturalar 3.328 normal / 105 dolandırıcılık (%3,06). Kanallar: kart 44.956, online 11.062, nakit 5.049, havale 3.414.

**Eğitim-test bölünmesi:** Stratified %70 / %30, `random_state=42` → işlemler 44.378 eğitim / 19.020 test (505 dolandırıcılık); faturalar 2.403 / 1.030 (32 dolandırıcılık). Test seti eğitimde, hiperparametre seçiminde ve eşik seçiminde kullanılmadı.

**Görsel:** `reports/figures/data_distribution.png` (normal ve dolandırıcılık işlemlerinin tutar ve saat dağılımı).

---

## 7. Algoritmalar ve metrikler için

**Özellikler (`app/detection/features.py`):** tutar, log(tutar), saat, gece (00–06), haftanın günü, hafta sonu, kişisel 90 günlük medyana oran, kategoride robust z-skoru (medyan ve MAD), son 1 saat/24 saat işlem sayısı, son 1 saat toplam tutar ve günlük normale oranı, önceki işlemden geçen dakika, yeni işyeri, farklı şehir, 10 dk içinde aynı işyeri+tutar, 10 dk içinde küçük online işlem sayısı, kanal (one-hot). Faturalar: sağlayıcının son 6 faturasının medyanına oran, aynı türün medyanına oran, yeni sağlayıcı, son ödemeye kalan gün, sağlayıcı geçmişi, tür ve mevsim (one-hot).

**Kurallar:** R1 gece + farklı şehir + ≥5× · R2 1 saatte ≥5 işlem ve toplam ≥4× günlük normal · R3 10 dk'da ≥4 küçük online işlem · R4 aynı işyeri+tutar 10 dk içinde · R5 fatura > 2,5× sağlayıcı medyanı · R6 aynı türde düzenli faturası olan kullanıcıya yeni sağlayıcı · R7 (ek) yeni alıcıya ≥8× ve ≥5.000 TL havale.

**Seçilen hiperparametreler (GridSearchCV, 5-fold, skor F1):**
- Izgara: `n_estimators ∈ {100, 200}`, `max_depth ∈ {None, 16}`, `min_samples_leaf ∈ {1, 3}`
- İşlemler: `n_estimators=200, max_depth=None, min_samples_leaf=1` (CV F1 0,884 ± 0,005); fatura: `n_estimators=100, max_depth=None, min_samples_leaf=1` (CV F1 0,971)
- Tüm modellerde `class_weight='balanced'`; LR öncesi `StandardScaler`; Isolation Forest `n_estimators=200`, `contamination` = eğitimdeki dolandırıcılık oranı
- Eşik: eğitim setinin 5-fold out-of-fold olasılıkları üzerinde hibrit F1'i en üst düzeye çıkaran değer → **0,54** (işlem), **0,40** (fatura). Grafik: `reports/figures/threshold_vs_f1.png`

**5-fold cross-validation (eğitim seti, işlemler):** LR F1 0,541 ± 0,005, ROC-AUC 0,986 · RF F1 0,882 ± 0,008, ROC-AUC 0,992

**Test seti metrikleri — işlemler (19.020 kayıt, 505 dolandırıcılık):**

| Yöntem | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | TP | FP | FN |
|---|---|---|---|---|---|---|---|---|---|
| Sahte model (hep "normal") | 0,9734 | 0,0000 | 0,0000 | 0,0000 | 0,5000 | 0,0266 | 0 | 0 | 505 |
| Logistic Regression | 0,9586 | 0,3842 | 0,9267 | 0,5432 | 0,9858 | 0,8198 | 468 | 750 | 37 |
| Random Forest | 0,9944 | 0,8966 | 0,8931 | 0,8948 | 0,9919 | 0,9458 | 451 | 52 | 54 |
| Isolation Forest | 0,9767 | 0,5581 | 0,5802 | 0,5689 | 0,9555 | 0,4856 | 293 | 232 | 212 |
| Kural motoru | 0,9840 | 0,7959 | 0,5327 | 0,6382 | 0,7646 | 0,4473 | 269 | 69 | 236 |
| **Hibrit** | **0,9926** | **0,8333** | **0,9010** | **0,8658** | **0,9897** | 0,7887 | 455 | 91 | 50 |

**Faturalar (1.030 kayıt, 32 dolandırıcılık):** RF ve hibrit F1 1,0000; LR F1 0,9118; IF F1 0,8125; kurallar F1 0,8772 (precision 1,0, recall 0,7812).

**Görseller:**
- ROC eğrileri: `reports/figures/roc_curves.png` (faturalar: `roc_curves_invoices.png`)
- PR eğrileri: `reports/figures/pr_curves.png`
- Confusion matrix: `reports/figures/confusion_matrix_<dummy|logistic_regression|random_forest|isolation_forest|rules|hybrid>.png`
- Özellik önemi: `reports/figures/feature_importance.png` (en önemli: önceki işlemden geçen dakika, son 1 saatteki işlem sayısı, saat, tutar)
- Eşik seçimi: `reports/figures/threshold_vs_f1.png`

**Yorum notları:**
- Hibritin F1'i RF'den biraz düşük (0,866 < 0,895) ama recall'u yüksek (0,901 > 0,893): kurallar birkaç ek dolandırıcılığı yakalarken yanlış alarm da ekliyor (R4 ve R7 kaynaklı). Kuralların asıl katkısı **açıklanabilirlik** ve modelin olmadığı/yanıldığı durumlarda güvenlik ağıdır.
- LR'nin recall'u yüksek, precision'ı düşük: doğrusal model, özellik etkileşimlerini (ör. "küçük tutar **ve** online **ve** kısa aralık") yakalayamıyor; `class_weight='balanced'` eşiği dolandırıcılık lehine kaydırıyor.
- Isolation Forest etiket kullanmadan ROC-AUC 0,956'ya ulaştı; ancak "mükerrer çekim" gibi tek başına anormal görünmeyen dolandırıcılığı hiç yakalayamadı (%0).

---

## 8. Uygulama geliştirme için

**Geliştirme ortamı:** Windows 11, Python 3.14.3, Git 2.51, VS Code. Paketler: Flask 3.1, Flask-SQLAlchemy, Flask-Login, Flask-WTF, argon2-cffi, cryptography, pyotp, qrcode, pandas, numpy, scikit-learn 1.10, joblib, matplotlib; test: pytest; ekran görüntüleri: Playwright.

**Arayüz tasarımı:** Türkçe, Bootstrap 5 ile duyarlı (responsive), Chart.js grafikleri; tüm statik dosyalar yerel (`app/static/vendor/`), CDN yok; satır içi script/stil yok (CSP uyumlu). Para birimi `1.234,56 ₺` biçiminde.

**Kullanıcı rolleri:**
- **Ziyaretçi:** kayıt, giriş
- **Kullanıcı (`user`):** kendi faturaları, işlemleri, analiz, rapor, uyarılar, güvenlik ayarları
- **Yönetici (`admin`):** kullanıcı yönetimi (kilitle/aç, rol), güvenlik izleme, denetim kaydı ve bütünlük doğrulama, model sayfası. Admin kendi rolünü değiştiremez ve kendini kilitleyemez.

**Ekran görüntüleri** (`docs/ekran_goruntuleri/`, `python -m scripts.ekran_goruntuleri` ile otomatik, 1920x1080 tam sayfa; açıklamalar ve `reports/figures/` grafik listesi `docs/ekran_goruntuleri/README.md` dosyasında):

| Dosya | İçerik |
|---|---|
| `01_giris_sayfasi.png` | Giriş sayfası |
| `02_hatali_giris_genel_mesaj.png` | Hatalı giriş |
| `03_kayit_sayfasi.png` | Kayıt sayfası |
| `04_kayit_zayif_parola_reddi.png` | Zayıf parola reddi |
| `05_ana_panel.png` | Ana panel |
| `06_fatura_listesi.png` | Fatura listesi |
| `07_fatura_ekleme_formu.png` | Fatura ekleme formu |
| `08_fatura_detay_sifreli_veri.png` | Fatura detayı |
| `09_zararli_dosya_reddi.png` | Zararlı dosya reddi |
| `10_xss_kacislama.png` | XSS koruması |
| `11_islem_listesi.png` | İşlem listesi |
| `12_supheli_islem_girisi.png` | Şüpheli işlem girişi |
| `13_supheli_islem_sonucu.png` | Şüpheli işlem sonucu |
| `14_csv_ice_aktarma.png` | CSV içe aktarma |
| `15_analiz_sayfasi.png` | Analiz |
| `16_raporlar_csv_disa_aktarma.png` | Raporlar |
| `17_uyari_listesi.png` | Uyarı listesi |
| `18_uyari_detay_supheli_islem.png` | Uyarı detayı: şüpheli işlem |
| `19_uyari_geri_bildirim.png` | Kullanıcı geri bildirimi |
| `20_uyari_detay_anormal_fatura.png` | Uyarı detayı: anormal fatura |
| `21_guvenlik_ayarlari.png` | Güvenlik ayarları |
| `22_parola_degistirme_hatasi.png` | Parola değiştirme |
| `23_2fa_kurulum_qr_kod.png` | 2FA kurulumu |
| `24_2fa_etkin.png` | 2FA etkin |
| `25_2fa_giris_kodu.png` | 2FA ile giriş |
| `26_idor_denemesi_404.png` | IDOR denemesi |
| `27_yetkisiz_erisim_403.png` | Yetkisiz erişim |
| `28_admin_kullanici_yonetimi.png` | Admin: kullanıcı yönetimi |
| `29_admin_guvenlik_izleme.png` | Admin: güvenlik izleme |
| `30_admin_denetim_kaydi_saglam.png` | Admin: denetim kaydı |
| `31_admin_denetim_kaydi_bozuk.png` | Admin: değiştirilmiş kayıt tespiti |
| `32_admin_model_metrikleri.png` | Admin: model ve tespit sonuçları |
| `33_ip_engeli_429.png` | IP engeli (password spraying) |

### Tehdit → Önlem → Test tablosu

| # | Tehdit (OWASP) | Önlem | Doğrulayan test(ler) (`tests/`) |
|---|---|---|---|
| G1 | Parola sızıntısı/kırılması (A02, A07) | Argon2id; ≥10 karakter, büyük/küçük harf, rakam; en yaygın 1000 parola (ve kökleri) yasak; kullanıcı adını içeremez | `test_password_stored_as_argon2id_not_plaintext`, `test_password_policy_rejects_weak_passwords`, `test_register_rejects_weak_password_and_accepts_strong` |
| G2 | Brute-force (A07) | 10 dk'da 5 hata → 15 dk kilit + uyarı; aynı mesaj; sahte hash + sabit süre | `test_account_locked_after_five_failures_even_with_correct_password`, `test_unknown_and_wrong_password_give_same_message`, `test_constant_response_time`, `test_distributed_brute_force_locks_account`, `test_successful_login_resets_counter` |
| G3 | Password spraying (A07) | IP'den 10 dk'da 5 farklı kullanıcı → 30 dk engel + uyarı | `test_password_spraying_blocks_ip`, `test_admin_unblock_ip` |
| G4 | Hesap ele geçirme | TOTP 2FA; yeni IP uyarısı | `test_totp_setup_and_login`, `test_new_login_location_alert` |
| G5 | Oturum ele geçirme (A07) | Oturum yenileme, HttpOnly, SameSite=Lax, 30 dk zaman aşımı | `test_session_cookie_flags`, `test_session_regenerated_on_login`, `test_idle_timeout_logs_out` |
| G6 | CSRF (A01) | Flask-WTF token; GET ile durum değişmez | `test_post_without_csrf_token_rejected`, `test_post_with_csrf_token_accepted_and_logout_requires_token` |
| G7 | SQL injection (A03) | Sadece ORM / parametreli sorgu | `test_sql_injection_in_login_has_no_effect`, `test_sql_injection_in_search_boxes`, `test_no_string_formatted_sql_in_code` |
| G8 | XSS (A03) | Otomatik kaçışlama, `|safe` yok, CSP | `test_stored_xss_in_notes_is_escaped`, `test_no_safe_filter_in_templates`, `test_no_inline_scripts_in_pages` |
| G9 | IDOR (A01) | `user_id` filtresi → 404; `admin_required` → 403 | `test_idor_other_users_invoice_returns_404`, `test_idor_other_users_transaction_returns_404`, `test_alert_idor`, `test_non_admin_gets_403_on_admin_pages` |
| G10 | Zararlı dosya (A04, A05) | Uzantı + imza, 5 MB, UUID ad, `static/` dışında Fernet ile şifreli, `attachment` ile indirme | `test_exe_renamed_to_pdf_rejected`, `test_disallowed_extension_rejected`, `test_extension_signature_mismatch_rejected`, `test_oversized_file_rejected`, `test_path_traversal_name_not_used_on_disk`, `test_valid_pdf_upload_is_encrypted_on_disk_and_downloadable` |
| G11 | Hassas veri (A02) | Abone no + 2FA secret şifreli; anahtar `instance/`'da; loglarda parola yok | `test_subscriber_number_encrypted_at_rest`, `test_keys_live_in_instance_folder`, `test_audit_log_never_contains_passwords` |
| G12 | Clickjacking vb. (A05) | X-Frame-Options, nosniff, Referrer-Policy; debug kapalı; iç detay gösterilmez | `test_security_headers_present_on_every_response`, `test_error_pages_hide_internals` |
| G13 | Kayıt manipülasyonu (A09) | SHA-256 hash zinciri + doğrulama | `test_audit_chain_detects_tampering`, `test_audit_chain_detects_deletion`, `test_admin_verify_button` |
| G14 | Yetki yükseltme (A01) | Rol değişikliği sadece admin, kendi rolü değişemez, denetim kaydı | `test_admin_can_change_role_but_not_own`, `test_non_admin_gets_403_on_admin_pages` |

---

## 9. Testler için

**Otomatik testler:** 82 pytest testi (`pytest` ile ~30 sn): güvenlik (G1–G14), tespit (her kural için pozitif/negatif, özellik hesapları, geleceğe bakmama, üretici tekrarlanabilirliği, uygulama entegrasyonu), kalite eşikleri (hibrit F1 ≥ 0,80, RF ROC-AUC ≥ 0,90), fonksiyonel (fatura ödeme → gider, gecikmiş durum, CSV, panel toplamları, demo verisi).

**Saldırı simülasyonu (rapor bölümü 7.2):** `reports/saldiri_simulasyonu.md`

| Senaryo | Beklenen | Gözlenen | Sonuç |
|---|---|---|---|
| SQL injection: 15 payload, giriş + 2 arama kutusu (45 istek) | Hiçbiri başarılı değil, 500 yok | 0 başarılı giriş, 0 sızıntı, 0 sunucu hatası | ✅ |
| Stored XSS: 10 payload | Hepsi kaçışlanmış | 10/10 | ✅ |
| IDOR: 100 istek | Tamamı 404 | 100/100 | ✅ |
| CSRF: 8 form (token'sız / sahte / başka oturumun token'ı) | Tamamı reddedildi | 8/8 → 400; GET ile çıkış 405 | ✅ |
| Zararlı dosya: 6 dosya | Reddedildi veya güvenli saklandı | 5 reddedildi, 1 (path traversal adlı geçerli PDF) rastgele adla şifreli saklandı | ✅ |
| Brute-force: 50 deneme | 5. denemeden sonra kilit | 5. denemede kilit; 30. denemedeki doğru parola reddedildi | ✅ |
| Password spraying: 20 kullanıcı | 5. kullanıcıdan sonra IP engeli | 5. kullanıcıdan sonra engel; sonraki 15 deneme 429 | ✅ |
| Dağıtık brute-force: 10 IP | Hesap kilidi | 5. denemede (5 farklı IP) kilit | ✅ |
| Kullanıcı adı numaralandırma | Aynı mesaj, benzer süre | Medyan 354 ms / 354 ms | ✅ |
| Çalıntı kartla ani harcama (50) | Yüksek tespit | 46/50 (%92,0) | ✅ |
| Kart testi (50) | Yüksek tespit | 45/50 (%90,0) | ✅ |
| Hesap ele geçirme transferi (50) | Yüksek tespit | 40/50 (%80,0) | ✅ |
| Mükerrer çekim (50) | Yüksek tespit | 50/50 (%100) | ✅ |
| Şişirilmiş fatura (50) | Yüksek tespit | 50/50 (%100) | ✅ |
| Sahte sağlayıcı faturası (50) | Yüksek tespit | 50/50 (%100) | ✅ |
| Yanlış alarm: 3.334 normal gider | Düşük | 15 (%0,45) | ✅ |
| Yanlış alarm: 60 normal fatura | Düşük | 0 | ✅ |

**Toplam:** Güvenlik engelleme oranı **9/9 (%100)**; dolandırıcılık tespit oranı **281/300 (%93,7)**.

**Senaryo bazında yakalama (test seti, `reports/scenario_detection.md`):**

| Senaryo | Kayıt | Kurallar | RF | IF | Hibrit |
|---|---|---|---|---|---|
| Çalıntı kartla ani harcama | 224 | %57,1 | %83,5 | %65,6 | %82,6 |
| Kart testi | 181 | %41,4 | %96,1 | %48,1 | %95,6 |
| Hesap ele geçirme transferi | 60 | %43,3 | %91,7 | %98,3 | %95,0 |
| Mükerrer çekim | 40 | %100 | %87,5 | %0,0 | %100 |
| Normal (yanlış alarm oranı) | 18.515 | %0,4 | %0,3 | %1,3 | %0,5 |

**Hata analizi** (`reports/error_analysis.md`):
- **Yanlış alarmlar (FP):** (1) Aynı işyerinden aynı tutarda iki meşru alım (ör. tiyatroda iki bilet, 5,6 dk arayla) → R4 tetiklendi; kural "iki bilet" ile "mükerrer çekim"i ayırt edemez. (2) Yeni bir kişiye meşru büyük havale (kapora, eşya alımı; ör. 9.655 TL, normalin 35 katı) → R7 ve RF tetiklendi; ATO transferinden yalnızca tutar/alıcıyla ayırt etmek mümkün değil — gerçek sistemlerde ek doğrulama (SMS onayı) kullanılır.
- **Kaçırılanlar (FN):** Neredeyse tamamı `card_theft_burst` senaryosunun **"sinsi" varyantı**: kullanıcının kendi şehrinde, gündüz, normalin 1,8–3,6 katı tutarda, kullanıcının zaten bildiği türden işyerlerinde yapılan harcamalar (RF olasılığı ≈ 0). Bu işlemler davranış olarak normalden ayırt edilemez; tespit için cihaz parmak izi, konum doğrulaması gibi ek sinyaller gerekir.
- İlk kart testi işlemleri: R3 en az 4 küçük işlem ister; dizinin ilk 1–3 işlemi kural tarafından yakalanamaz (model bir kısmını yakalar). Gerçek zamanlı sistem geleceği bilemez.

**Performans karşılaştırması:** RF tüm metriklerde LR ve IF'den üstün; hibrit en yüksek recall'u verir. Eğitim süresi ~50 sn (özellik çıkarımı ~6 sn, GridSearch ~24 sn), değerlendirme ~12 sn, simülasyon ~45 sn, uygulamada tek işlem skorlama < 1 sn.

---

## 10. Tartışma için

**Güçlü yönler:** Her güvenlik gereksinimi otomatik testle korunuyor; saldırı simülasyonu gerçek HTTP akışını (CSRF dahil) kullanıyor; hibrit sistem açıklanabilir; özellikler gerçek zamanlı koşulları yansıtıyor (yalnızca geçmiş); tekrarlanabilir (seed, sabit `random_state`); tek tıkla kurulum; katmanlı savunma (ör. XSS'e karşı hem kaçışlama hem CSP; brute-force'a karşı hem hesap kilidi hem IP engeli).

**Zayıf yönler:** Sentetik veri (senaryolar araştırmacı tanımlı; model "kendi yazdığımız dolandırıcılığı" öğreniyor); fatura modeli aşırı kolay bir problemle karşılaştı; IP engeli NAT/botnet karşısında sınırlı; hesap kilidi, saldırganın kasıtlı olarak meşru kullanıcıyı kilitlemesine (DoS) açık; TOTP tekrar kullanımı engellenmiyor; şifreleme anahtarı aynı makinede; model sürüklenmesi (concept drift) için otomatik yeniden eğitim yok.

**Gerçek ortamda uygulanabilirlik:** Mimarideki bileşenlerin (Argon2id, 2FA, CSRF, CSP, hash zinciri, hız/velocity özellikleri, hibrit kural+ML) hepsi endüstride kullanılan yaklaşımlardır. Gerçek bir bankada: gerçek etiketli veriyle yeniden eğitim, kullanıcı geri bildirimlerinin eğitim döngüsüne alınması, eşiklerin maliyet analiziyle (kaçırılan dolandırıcılık maliyeti vs. yanlış alarm maliyeti) seçilmesi, şüpheli işlemde ek doğrulama (step-up authentication), anahtarların HSM/KMS'de tutulması gerekir.

**Ölçeklenebilirlik:** SQLite ve geliştirme sunucusu tek kullanıcı/küçük ekip içindir. Ölçeklemek için PostgreSQL, WSGI sunucusu (gunicorn/waitress) + ters vekil (HTTPS), oturum ve engel bilgisi için Redis, skorlamanın kuyruk (ör. Celery) üzerinden asenkron yapılması gerekir. Özellik hesabı kullanıcı başına son 90 günle sınırlı olduğu için kullanıcı sayısı arttıkça doğrusal ölçeklenir.

**Sürdürülebilirlik:** Sabitler tek dosyada (`config.py`), modüller küçük ve tek işlevli, 82 test regresyonları yakalar, model sürümü ve eğitim tarihi model paketinde saklanır, `ml.train` + `ml.evaluate` tek komutla yeniden eğitim ve rapor üretir.

---

## 11. Sonuç ve gelecek çalışmalar için

**Genel değerlendirme:** Proje hedeflerinin tamamına ulaşıldı: 14 güvenlik gereksinimi uygulandı ve test edildi; hibrit tespit sistemi kalite eşiklerini aştı (F1 0,866 ≥ 0,80; ROC-AUC 0,992 ≥ 0,90); saldırı simülasyonunda güvenlik senaryolarının %100'ü engellendi ve sahte işlem/faturaların %93,7'si tespit edildi. Accuracy'nin dengesiz veride yanıltıcı olduğu (0,973 accuracy ile sıfır tespit) somut olarak gösterildi.

**Gelecek çalışmalar:**
- Gerçek ve anonimleştirilmiş veri setleriyle (ör. kamuya açık kart işlem veri setleri) doğrulama
- Kullanıcı geri bildirimleriyle periyodik yeniden eğitim ve kavram kayması izleme
- SMOTE / maliyet duyarlı öğrenme, gradient boosting (XGBoost/LightGBM) karşılaştırması
- SHAP ile model açıklamaları
- WebAuthn/passkey desteği, TOTP tekrar kullanım (replay) koruması, kurtarma kodları
- Risk tabanlı kimlik doğrulama (yeni cihaz/konumda ek doğrulama), CAPTCHA
- E-posta/SMS bildirimleri, anahtar rotasyonu, HTTPS ile dağıtım, PostgreSQL

---

## 12. Ekler için

**Veritabanı şeması:** [docs/mimari.md — Bölüm 5](mimari.md#5-veritabanı-şeması) (ER diyagramı). Tablolar: `users`, `categories`, `invoices`, `transactions`, `alerts`, `login_attempts`, `blocked_ips`, `audit_logs`. İlişkiler: kullanıcı 1–N fatura/işlem/uyarı/giriş denemesi; kategori 1–N işlem; fatura 1–0..1 ödeme işlemi.

**Route / endpoint listesi:** [docs/mimari.md — Bölüm 6](mimari.md#6-route--endpoint-listesi).

**Kısa kullanıcı kılavuzu:**
1. `baslat.bat` (Windows) veya `./baslat.sh` ile uygulamayı açın; tarayıcı http://127.0.0.1:5000 adresinde açılır.
2. `demo` / `Fatura!Takip2026` ile giriş yapın (veya **Kayıt ol** ile yeni hesap açın; parola en az 10 karakter, büyük/küçük harf ve rakam içermeli).
3. **Panel**'de bu ayın özetini, yaklaşan/gecikmiş faturaları ve açık uyarıları görün.
4. **Faturalar → Fatura ekle:** tür, sağlayıcı, abone no, tutar, dönem, tarihler ve isteğe bağlı PDF/PNG/JPG ek. Faturayı ödediğinizde **Ödendi** düğmesine basın; gider işlemi otomatik oluşur.
5. **İşlemler:** manuel ekleyin veya **CSV içe aktar** ile toplu yükleyin (örnek şablon sayfada). Riskli işlemler kırmızı görünür.
6. **Uyarılar:** her uyarının nedenini okuyun; işlemi siz yaptıysanız **Bu işlemi ben yaptım**, yapmadıysanız **Bu işlem bana ait değil** seçin.
7. **Analiz / Raporlar:** aylık özet ve kategori karşılaştırması; seçilen ayın CSV dökümü.
8. **Kullanıcı adınız → Güvenlik ayarları:** 2FA'yı açın (Google Authenticator ile QR okutun), parolanızı değiştirin, son girişleri kontrol edin.
9. **Admin** (`admin` / `Kalkan!Yonetim2026`): **Yönetim** menüsünden kullanıcılar, güvenlik izleme, denetim kaydı (**Bütünlüğü doğrula**) ve model sayfası.
