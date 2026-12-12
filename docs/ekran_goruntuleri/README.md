# Ekran Görüntüleri

Sunum ve rapor için hazırlanmıştır. Tüm görüntüler `python -m scripts.ekran_goruntuleri` komutuyla, **1920x1080** çözünürlükte ve **tam sayfa** olarak otomatik üretilir.

- Veriler tamamen **sahtedir**: demo kullanıcılar (`admin`, `demo`, `demo2`) ve sentetik işlemler/faturalar; e-posta adresleri `@faturakalkan.local` uzantılı sahte adreslerdir.
- Görüntüler geçici bir veritabanında alınır; çekimden sonra bu veritabanı ve anahtarları silinir.
- Parolalar ekranda maskelidir; 2FA kurulum ekranındaki elle giriş anahtarı bulanıklaştırılmıştır.
- Güvenlik ekranlarındaki saldırılar, belgeleme için ayrılmış IP aralıklarından (203.0.113.x, 198.51.100.x, 192.0.2.x) simüle edilmiştir.

## Uygulama ekranları

### 01_giris_sayfasi.png

![Giriş sayfası](01_giris_sayfasi.png)

**Giriş sayfası.** Kullanıcı adı ve parola ile giriş ekranı. Tüm formlar gizli CSRF token'ı içerir.

### 02_hatali_giris_genel_mesaj.png

![Hatalı giriş](02_hatali_giris_genel_mesaj.png)

**Hatalı giriş.** Yanlış parolada genel hata mesajı gösterilir; kullanıcı adının var olup olmadığı mesajdan veya cevap süresinden anlaşılamaz (G2).

### 03_kayit_sayfasi.png

![Kayıt sayfası](03_kayit_sayfasi.png)

**Kayıt sayfası.** Yeni hesap oluşturma formu ve parola politikası açıklaması.

### 04_kayit_zayif_parola_reddi.png

![Zayıf parola reddi](04_kayit_zayif_parola_reddi.png)

**Zayıf parola reddi.** "Password2026" gibi yaygın bir parolanın türevi reddedilir; en yaygın 1000 parola ve kökleri yasaktır (G1).

### 05_ana_panel.png

![Ana panel](05_ana_panel.png)

**Ana panel.** Bu ayın gelir, gider ve neti; 12 aylık gelir-gider grafiği; kategori dağılımı; yaklaşan ve gecikmiş faturalar; açık güvenlik uyarıları.

### 06_fatura_listesi.png

![Fatura listesi](06_fatura_listesi.png)

**Fatura listesi.** Tür, sağlayıcı, dönem ve duruma göre filtreleme; durum ve risk rozetleri; fatura türlerine göre 12 aylık grafik.

### 07_fatura_ekleme_formu.png

![Fatura ekleme formu](07_fatura_ekleme_formu.png)

**Fatura ekleme formu.** Fatura türü, sağlayıcı, abone numarası (şifreli saklanır), tutar, dönem, tarihler ve PDF/PNG/JPG ek.

### 08_fatura_detay_sifreli_veri.png

![Fatura detayı](08_fatura_detay_sifreli_veri.png)

**Fatura detayı.** Abone numarası veritabanında Fernet ile şifreli durur, ekranda maskelenir (****). Ek dosya diskte şifreli ve rastgele adla saklanır (G10, G11).

### 09_zararli_dosya_reddi.png

![Zararlı dosya reddi](09_zararli_dosya_reddi.png)

**Zararlı dosya reddi.** Uzantısı .pdf yapılmış bir .exe dosyası, dosya imzası (magic bytes) kontrolüyle reddedilir (G10).

### 10_xss_kacislama.png

![XSS koruması](10_xss_kacislama.png)

**XSS koruması.** Fatura notuna yazılan <script> etiketi çalıştırılmaz, düz metin olarak gösterilir (G8). Yeni sağlayıcı olduğu için fatura ayrıca şüpheli olarak işaretlendi.

### 11_islem_listesi.png

![İşlem listesi](11_islem_listesi.png)

**İşlem listesi.** Gelir-gider işlemleri; tespit sisteminin şüpheli bulduğu işlemler kırmızı satır ve risk rozetiyle gösterilir.

### 12_supheli_islem_girisi.png

![Şüpheli işlem girişi](12_supheli_islem_girisi.png)

**Şüpheli işlem girişi.** Gece 03:00'te, başka bir şehirde, normal harcamanın çok üstünde (35.000 TL) bir kart işlemi giriliyor.

### 13_supheli_islem_sonucu.png

![Şüpheli işlem sonucu](13_supheli_islem_sonucu.png)

**Şüpheli işlem sonucu.** İşlem kaydedildiği anda kural motoru ve Random Forest tarafından skorlanır ve şüpheli olarak işaretlenir.

### 14_csv_ice_aktarma.png

![CSV içe aktarma](14_csv_ice_aktarma.png)

**CSV içe aktarma.** Toplu işlem yükleme; biçim açıklaması ve örnek şablon. Hatalı satır varsa hiçbir satır eklenmez.

### 15_analiz_sayfasi.png

![Analiz](15_analiz_sayfasi.png)

**Analiz.** Aylık gelir-gider özeti, kategori karşılaştırması ve en çok harcama yapılan işyerleri.

### 16_raporlar_csv_disa_aktarma.png

![Raporlar](16_raporlar_csv_disa_aktarma.png)

**Raporlar.** Seçilen ayın işlem ve fatura dökümünü CSV olarak indirme (formül enjeksiyonuna karşı korumalı).

### 17_uyari_listesi.png

![Uyarı listesi](17_uyari_listesi.png)

**Uyarı listesi.** Şüpheli işlem, anormal fatura ve giriş uyarıları; ciddiyet ve durum bilgisiyle.

### 18_uyari_detay_supheli_islem.png

![Uyarı detayı: şüpheli işlem](18_uyari_detay_supheli_islem.png)

**Uyarı detayı: şüpheli işlem.** Neden şüpheli bulunduğu: tetiklenen kural (R1: gece + farklı şehir + yüksek tutar), Random Forest olasılığı ve karar eşiği, en etkili özellikler.

### 19_uyari_geri_bildirim.png

![Kullanıcı geri bildirimi](19_uyari_geri_bildirim.png)

**Kullanıcı geri bildirimi.** Kullanıcı "Bu işlem bana ait değil" dedi; uyarı "dolandırıcılık onaylandı" olarak kapanır. Bu etiketler canlı precision hesabında kullanılır.

### 20_uyari_detay_anormal_fatura.png

![Uyarı detayı: anormal fatura](20_uyari_detay_anormal_fatura.png)

**Uyarı detayı: anormal fatura.** Elektrik faturası, aynı sağlayıcının son 6 fatura medyanının yaklaşık 3 katı (R5); model olasılığı ve en etkili özellikler.

### 21_guvenlik_ayarlari.png

![Güvenlik ayarları](21_guvenlik_ayarlari.png)

**Güvenlik ayarları.** 2FA durumu, parola değiştirme ve son 10 giriş (tarih, IP, tarayıcı, sonuç).

### 22_parola_degistirme_hatasi.png

![Parola değiştirme](22_parola_degistirme_hatasi.png)

**Parola değiştirme.** Mevcut parola doğrulanmadan parola değiştirilemez; parolalar ekranda maskelenir.

### 23_2fa_kurulum_qr_kod.png

![2FA kurulumu](23_2fa_kurulum_qr_kod.png)

**2FA kurulumu.** Google Authenticator gibi bir uygulamayla okutulacak QR kod (TOTP, RFC 6238). Elle giriş anahtarı gizlilik için bulanıklaştırıldı; QR kod silinmiş geçici bir demo hesabına aittir.

### 24_2fa_etkin.png

![2FA etkin](24_2fa_etkin.png)

**2FA etkin.** Kod doğrulandıktan sonra iki faktörlü doğrulama etkinleşir; gizli anahtar veritabanında şifreli saklanır (G4, G11).

### 25_2fa_giris_kodu.png

![2FA ile giriş](25_2fa_giris_kodu.png)

**2FA ile giriş.** 2FA açık hesapta parola doğru olsa bile 6 haneli doğrulama kodu girilmeden oturum açılmaz.

### 26_idor_denemesi_404.png

![IDOR denemesi](26_idor_denemesi_404.png)

**IDOR denemesi.** demo2 kullanıcısı adres çubuğundan demo'nun faturasını açmaya çalışır; kaydın var olduğu bile sızdırılmadan 404 döner (G9).

### 27_yetkisiz_erisim_403.png

![Yetkisiz erişim](27_yetkisiz_erisim_403.png)

**Yetkisiz erişim.** Admin olmayan kullanıcı yönetim sayfasına giremez: 403 (G9, G14).

### 28_admin_kullanici_yonetimi.png

![Admin: kullanıcı yönetimi](28_admin_kullanici_yonetimi.png)

**Admin: kullanıcı yönetimi.** Kullanıcılar, roller, 2FA durumu, son giriş; rol değiştirme ve kilitleme/açma (admin kendi rolünü değiştiremez).

### 29_admin_guvenlik_izleme.png

![Admin: güvenlik izleme](29_admin_guvenlik_izleme.png)

**Admin: güvenlik izleme.** Son 24 saatteki giriş denemeleri, password spraying nedeniyle engellenen IP, dağıtık brute-force nedeniyle kilitlenen hesap ve gerekçeli saldırı uyarıları (G2, G3).

### 30_admin_denetim_kaydi_saglam.png

![Admin: denetim kaydı](30_admin_denetim_kaydi_saglam.png)

**Admin: denetim kaydı.** Hash zincirli denetim kaydı; "Bütünlüğü doğrula" tüm zinciri yeniden hesaplar: zincir sağlam (G13).

### 31_admin_denetim_kaydi_bozuk.png

![Admin: değiştirilmiş kayıt tespiti](31_admin_denetim_kaydi_bozuk.png)

**Admin: değiştirilmiş kayıt tespiti.** Veritabanında bir kayıt elle değiştirildiğinde doğrulama, zincirin bozulduğu ilk kaydı bulur ve işaretler (G13).

### 32_admin_model_metrikleri.png

![Admin: model ve tespit sonuçları](32_admin_model_metrikleri.png)

**Admin: model ve tespit sonuçları.** Aktif model bilgisi, test seti metrik tablosu (LR, RF, IF, kurallar, hibrit), ROC/PR eğrileri, karışıklık matrisi, özellik önemi ve kullanıcı geri bildirimlerinden canlı istatistikler.

### 33_ip_engeli_429.png

![IP engeli (password spraying)](33_ip_engeli_429.png)

**IP engeli (password spraying).** Aynı IP'den 10 dakikada 5 farklı kullanıcı adına başarısız giriş denendiğinde IP 30 dakika engellenir; sonraki giriş denemeleri 429 alır (G3).

## Model ve değerlendirme grafikleri (`reports/figures/`)

`python -m ml.evaluate` ile test seti üzerinde üretilir. Sayısal sonuçlar: `reports/metrics.md`.

### roc_curves.png

![ROC eğrileri (işlemler)](../../reports/figures/roc_curves.png)

**ROC eğrileri (işlemler).** Logistic Regression, Random Forest, Isolation Forest, kural motoru ve hibrit sistemin test setindeki ROC eğrileri. Sol üst köşeye yakın eğri daha iyi ayırma gücü demektir.

### pr_curves.png

![Precision-Recall eğrileri (işlemler)](../../reports/figures/pr_curves.png)

**Precision-Recall eğrileri (işlemler).** Dengesiz veride ROC'tan daha bilgilendirici olan PR eğrileri; her modelin PR-AUC değeri lejantta.

### confusion_matrix_hybrid.png

![Karışıklık matrisi — hibrit sistem](../../reports/figures/confusion_matrix_hybrid.png)

**Karışıklık matrisi — hibrit sistem.** Hibrit sistemin test setindeki doğru/yanlış pozitif ve negatif sayıları.

### confusion_matrix_random_forest.png

![Karışıklık matrisi — Random Forest](../../reports/figures/confusion_matrix_random_forest.png)

**Karışıklık matrisi — Random Forest.** Ana modelin test sonuçları.

### confusion_matrix_logistic_regression.png

![Karışıklık matrisi — Logistic Regression](../../reports/figures/confusion_matrix_logistic_regression.png)

**Karışıklık matrisi — Logistic Regression.** Yüksek recall, çok sayıda yanlış alarm.

### confusion_matrix_isolation_forest.png

![Karışıklık matrisi — Isolation Forest](../../reports/figures/confusion_matrix_isolation_forest.png)

**Karışıklık matrisi — Isolation Forest.** Etiket kullanmayan anomali tespitinin sonuçları.

### confusion_matrix_rules.png

![Karışıklık matrisi — kural motoru](../../reports/figures/confusion_matrix_rules.png)

**Karışıklık matrisi — kural motoru.** R1–R7 kurallarının tek başına sonuçları.

### confusion_matrix_dummy.png

![Karışıklık matrisi — sahte model](../../reports/figures/confusion_matrix_dummy.png)

**Karışıklık matrisi — sahte model.** Her şeye "normal" diyen model: %97,3 accuracy ama sıfır tespit (accuracy tuzağı).

### feature_importance.png

![Özellik önemi](../../reports/figures/feature_importance.png)

**Özellik önemi.** Random Forest'a göre en etkili özellikler (önceki işlemden geçen süre, son 1 saatteki işlem sayısı vb.).

### threshold_vs_f1.png

![Eşik seçimi](../../reports/figures/threshold_vs_f1.png)

**Eşik seçimi.** Validation (out-of-fold) olasılıklarında eşiğe göre F1; seçilen eşik işaretli.

### data_distribution.png

![Veri dağılımı](../../reports/figures/data_distribution.png)

**Veri dağılımı.** Normal ve dolandırıcılık işlemlerinin tutar ve saat dağılımlarının karşılaştırması.

### roc_curves_invoices.png

![ROC eğrileri (faturalar)](../../reports/figures/roc_curves_invoices.png)

**ROC eğrileri (faturalar).** Fatura modellerinin ROC eğrileri.

### pr_curves_invoices.png

![Precision-Recall eğrileri (faturalar)](../../reports/figures/pr_curves_invoices.png)

**Precision-Recall eğrileri (faturalar).** Fatura modellerinin PR eğrileri.

### confusion_matrix_hybrid_invoices.png

![Karışıklık matrisi — hibrit (faturalar)](../../reports/figures/confusion_matrix_hybrid_invoices.png)

**Karışıklık matrisi — hibrit (faturalar).** Fatura tespitinde hibrit sistemin sonuçları.

### confusion_matrix_random_forest_invoices.png

![Karışıklık matrisi — Random Forest (faturalar)](../../reports/figures/confusion_matrix_random_forest_invoices.png)

**Karışıklık matrisi — Random Forest (faturalar).**

### confusion_matrix_logistic_regression_invoices.png

![Karışıklık matrisi — Logistic Regression (faturalar)](../../reports/figures/confusion_matrix_logistic_regression_invoices.png)

**Karışıklık matrisi — Logistic Regression (faturalar).**

### confusion_matrix_isolation_forest_invoices.png

![Karışıklık matrisi — Isolation Forest (faturalar)](../../reports/figures/confusion_matrix_isolation_forest_invoices.png)

**Karışıklık matrisi — Isolation Forest (faturalar).**

### confusion_matrix_rules_invoices.png

![Karışıklık matrisi — kurallar (faturalar)](../../reports/figures/confusion_matrix_rules_invoices.png)

**Karışıklık matrisi — kurallar (faturalar).**

### confusion_matrix_dummy_invoices.png

![Karışıklık matrisi — sahte model (faturalar)](../../reports/figures/confusion_matrix_dummy_invoices.png)

**Karışıklık matrisi — sahte model (faturalar).**
