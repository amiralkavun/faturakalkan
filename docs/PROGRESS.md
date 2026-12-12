# FaturaKalkan — İlerleme Kaydı

## ⚠️ GELİŞTİRİCİ İŞLEMİ GEREKİYOR
- **GitHub'a push için oturum açma:** GitHub CLI (`gh`) kuruldu ancak hesap oturumu açılmadı. `amiralkavun` hesabıyla bir terminalde `gh auth login` komutunu çalıştırın (tarayıcıda onay gerekir). Ardından depo oluşturma ve push işlemi yapılabilir (bkz. "Sıradaki adım").

## Durum
- **Şu anki adım:** Faz 2 — Faturalar ve İşlemler
- **Sıradaki adım:** Faz 3 — Panel ve Analiz

## Tamamlananlar
- Ortam: Git 2.51, Python 3.14.3 (≥ 3.12 şartını sağlıyor), GitHub CLI (winget ile kuruldu).
- **Faz 0:** Repo, klasör yapısı, `create_app`, temel şablon, Bootstrap 5.3.3 + Chart.js 4.4.4 yerel kopya, `baslat.bat/.sh`.
- **Faz 1:** Argon2id + parola politikası (G1), hesap kilitleme (G2), IP engelleme (G3), TOTP 2FA + yeni konum uyarısı (G4), oturum güvenliği ve 30 dk zaman aşımı (G5), CSRF (G6), güvenlik başlıkları + CSP (G8, G12), hash zincirli denetim kaydı (G13), `admin_required` ve rol yönetimi (G9, G14). 30 test.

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
| K4 | Kurulumun tamamlandığı `.venv/.kurulum_tamam` işaret dosyasıyla izlenir. | Paket yüklemesi yarıda kesilirse bir sonraki çalıştırmada tekrar denenir. |

## Engeller
- Yok.

## Karşılaşılan hatalar ve çözümleri
- Yok.

## Ölçülen metrikler
- Henüz yok (Faz 4'te doldurulacak).
