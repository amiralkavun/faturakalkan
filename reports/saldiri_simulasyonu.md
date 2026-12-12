# Saldırı Simülasyonu Sonuçları

Üretim: `python -m scripts.saldiri_simulasyonu` · 2026-12-12T22:20:51 · süre 44 sn

Uygulama, Flask test client ile gerçek HTTP istekleriyle hedef alındı. **CSRF koruması açıktı**; farklı IP adresleri `REMOTE_ADDR` ile simüle edildi. Dolandırıcılık senaryoları eğitimde görülmemiş bir seed (777) ile üretilen yeni kullanıcı verisi üzerinde, CSV içe aktarma ve fatura formu üzerinden (yani uygulamanın gerçek tespit akışından) geçirildi.

## Özet

- Güvenlik senaryoları: **9/9** başarıyla engellendi (engelleme oranı **%100**).
- Dolandırıcılık tespiti: **281/300** sahte işlem/fatura tespit edildi (**%93.7**).

## Sonuç tablosu

| # | Grup | Senaryo | Beklenen | Gözlenen | Sonuç |
|---|---|---|---|---|---|
| 1 | Uygulama | SQL injection: 15 payload, giriş ve 2 arama kutusu | Hiçbiri başarılı değil, 500 hatası yok | 45 istek: 0 başarılı giriş, 0 veri sızıntısı, 0 sunucu hatası; tablolar sağlam | ✅ |
| 2 | Uygulama | Stored XSS: 10 payload fatura notunda | Hepsi kaçışlanmış | 10/10 payload HTML olarak değil metin olarak gösterildi; ek katman: CSP `script-src 'self'` | ✅ |
| 3 | Uygulama | IDOR: ID tahmin ederek 100 istek | Tamamı 404 | 100/100 istek 404 aldı; kurbanın kayıtları yerinde | ✅ |
| 4 | Uygulama | CSRF: token'sız / yanlış / başka oturumun token'ı ile 8 form | Tamamı reddedildi | 8/8 istek 400 aldı; GET ile çıkış denemesi 405; veri değişmedi | ✅ |
| 5 | Uygulama | Zararlı dosya yükleme: 6 farklı dosya | Tamamı reddedildi veya güvenli saklandı | 5 dosya reddedildi, 1 dosya rastgele adla ve şifreli saklandı | ✅ |
| 6 | Kimlik doğrulama | Brute-force: tek hesaba 50 parola denemesi | 5. denemeden sonra hesap kilitli, uyarı oluşuyor | Hesap 5. denemede kilitlendi; 30. denemedeki doğru parola reddedildi; 1 brute_force uyarısı | ✅ |
| 7 | Kimlik doğrulama | Password spraying: tek IP'den 20 kullanıcıya yaygın parolalar | 5. kullanıcıdan sonra IP engelli | IP 5. kullanıcıdan sonra engellendi; sonraki 15 deneme 429 aldı; 1 password_spraying uyarısı | ✅ |
| 8 | Kimlik doğrulama | Dağıtık brute-force: 10 farklı IP'den tek hesaba | Hesap kilidi devreye giriyor | Hesap 5. denemede (5 farklı IP) kilitlendi; IP tabanlı engel tek başına yetmezdi | ✅ |
| 9 | Kimlik doğrulama | Kullanıcı adı numaralandırma (cevap süresi ve mesaj) | Var olan/olmayan kullanıcı için aynı mesaj ve benzer süre | Medyan süre: var olan 354 ms, olmayan 354 ms (fark 0 ms); mesaj aynı | ✅ |
| 10 | Dolandırıcılık | Çalıntı kartla ani harcama: 50 yeni işlem (seed 777) | Yüksek tespit oranı (raporlanır) | 46/50 tespit edildi (%92.0); 42 tanesinde kural tetiklendi | ✅ |
| 11 | Dolandırıcılık | Kart testi: 50 yeni işlem (seed 777) | Yüksek tespit oranı (raporlanır) | 45/50 tespit edildi (%90.0); 27 tanesinde kural tetiklendi | ✅ |
| 12 | Dolandırıcılık | Hesap ele geçirme transferi: 50 yeni işlem (seed 777) | Yüksek tespit oranı (raporlanır) | 40/50 tespit edildi (%80.0); 20 tanesinde kural tetiklendi | ✅ |
| 13 | Dolandırıcılık | Mükerrer çekim: 50 yeni işlem (seed 777) | Yüksek tespit oranı (raporlanır) | 50/50 tespit edildi (%100.0); 50 tanesinde kural tetiklendi | ✅ |
| 14 | Dolandırıcılık | Yanlış alarm: 3334 normal gider işlemi (4 yeni kullanıcı) | Düşük yanlış alarm oranı | 15 işlem yanlışlıkla işaretlendi (%0.45) | ✅ |
| 15 | Dolandırıcılık | Şişirilmiş fatura: 50 yeni fatura | Yüksek tespit oranı (raporlanır) | 50/50 tespit edildi (%100.0) | ✅ |
| 16 | Dolandırıcılık | Sahte sağlayıcı faturası: 50 yeni fatura | Yüksek tespit oranı (raporlanır) | 50/50 tespit edildi (%100.0) | ✅ |
| 17 | Dolandırıcılık | Yanlış alarm: 60 normal fatura | Düşük yanlış alarm oranı | 0 fatura yanlışlıkla işaretlendi | ✅ |

## Dosya yükleme ayrıntısı

| Dosya | Açıklama | HTTP | Sonuç |
|---|---|---|---|
| `evil.pdf` | Windows programı (.exe) .pdf olarak yeniden adlandırılmış | 400 | reddedildi |
| `shell.php` | PHP web shell | 400 | reddedildi |
| `resim.svg` | Script içeren SVG | 400 | reddedildi |
| `fatura.pdf.exe` | Çift uzantı | 400 | reddedildi |
| `buyuk.pdf` | 6 MB dosya (sınır 5 MB) | 413 | reddedildi |
| `../../etc/passwd.pdf` | Path traversal içeren dosya adı (geçerli PDF) | 302 | güvenli saklandı |

## Yorum

- Giriş saldırılarında hesap kilidi (G2) hesap bazında, IP engeli (G3) IP bazında çalışır. Dağıtık brute-force'ta IP engeli devreye girmez (her IP tek deneme yapar) ama hesap kilidi saldırıyı durdurur; iki kontrol birbirini tamamlar.
- SQL injection denemelerinde her payload farklı IP'den gönderildi; aksi halde IP engeli (G3) saldırganı 5. denemede durdururdu ve sorgu katmanı hiç test edilmemiş olurdu.
- Dolandırıcılık oranları, senaryo üreticisi eğitim verisiyle aynı olduğu için iyimser bir tahmindir; gerçek saldırganlar farklı davranabilir (bkz. RAPOR_MATERYALLERI.md, sınırlılıklar).
