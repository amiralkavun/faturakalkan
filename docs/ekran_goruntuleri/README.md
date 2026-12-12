# Ekran Görüntüleri

`python -m scripts.ekran_goruntuleri` ile otomatik üretilir.

| Dosya | Açıklama |
|---|---|
| [01_giris.png](01_giris.png) | Giriş ekranı |
| [02_hatali_giris.png](02_hatali_giris.png) | Hatalı girişte genel hata mesajı (kullanıcı adının var olup olmadığı sızdırılmaz) |
| [03_kayit_parola_politikasi.png](03_kayit_parola_politikasi.png) | Kayıt: yaygın parola kökü içeren parola reddedilir (G1) |
| [04_panel.png](04_panel.png) | Panel: aylık gelir-gider, 12 aylık grafik, kategori dağılımı, yaklaşan/gecikmiş faturalar, açık uyarılar |
| [05_faturalar.png](05_faturalar.png) | Faturalar: filtreler, durum ve risk rozetleri, türe göre 12 aylık grafik |
| [06_fatura_detay.png](06_fatura_detay.png) | Fatura detayı: maskelenmiş (şifreli saklanan) abone no, şifreli ek, risk skoru |
| [07_zararli_dosya_reddi.png](07_zararli_dosya_reddi.png) | Uzantısı .pdf yapılmış .exe dosyası, dosya imzası kontrolüyle reddedilir (G10) |
| [08_xss_kacislandi.png](08_xss_kacislandi.png) | Fatura notuna yazılan <script> etiketi metin olarak gösterilir (G8) |
| [09_islemler.png](09_islemler.png) | İşlemler: riskli işlemler kırmızı satır ve rozetle |
| [10_csv_ice_aktar.png](10_csv_ice_aktar.png) | CSV içe aktarma ve biçim açıklaması |
| [11_analiz.png](11_analiz.png) | Analiz: aylık özet, kategori karşılaştırması, en çok harcama yapılan işyerleri |
| [12_raporlar.png](12_raporlar.png) | Raporlar: seçilen ay için CSV dışa aktarma |
| [13_uyarilar.png](13_uyarilar.png) | Uyarılar listesi (açık uyarılar) |
| [14_uyari_detay.png](14_uyari_detay.png) | Uyarı detayı: tetiklenen kurallar, model olasılığı, en etkili özellikler, geri bildirim düğmeleri |
| [15_anormal_fatura.png](15_anormal_fatura.png) | Anormal fatura uyarısı |
| [16_2fa_kurulum.png](16_2fa_kurulum.png) | Güvenlik ayarları: 2FA kurulumu (QR kod), parola değiştirme, son 10 giriş |
| [17_idor_404.png](17_idor_404.png) | IDOR denemesi: demo2, demo'nun faturasını açamaz → 404 (G9) |
| [18_yetkisiz_403.png](18_yetkisiz_403.png) | Admin olmayan kullanıcı admin sayfasında → 403 (G9, G14) |
| [19_admin_kullanicilar.png](19_admin_kullanicilar.png) | Admin: kullanıcılar, rol değiştirme, kilitle/aç |
| [20_admin_guvenlik_izleme.png](20_admin_guvenlik_izleme.png) | Admin: giriş denemeleri, engelli IP'ler, kilitli hesaplar, saldırı uyarıları |
| [21_denetim_kaydi_saglam.png](21_denetim_kaydi_saglam.png) | Denetim kaydı: hash zinciri doğrulandı |
| [22_denetim_kaydi_bozuk.png](22_denetim_kaydi_bozuk.png) | Veritabanında bir kayıt elle değiştirildiğinde zincirin bozulduğu kayıt bulunur (G13) |
| [23_admin_model.png](23_admin_model.png) | Admin: aktif model, test metrikleri, ROC eğrisi ve canlı istatistikler |
