# FaturaKalkan — İlerleme Kaydı

## ⚠️ GELİŞTİRİCİ İŞLEMİ GEREKİYOR
- **GitHub'a push için oturum açma:** GitHub CLI (`gh`) kuruldu ancak hesap oturumu açılmadı. `amiralkavun` hesabıyla bir terminalde `gh auth login` komutunu çalıştırın (tarayıcıda onay gerekir). Ardından depo oluşturma ve push işlemi yapılabilir (bkz. "Sıradaki adım").

## Durum
- **Şu anki adım:** Faz 0 — Kurulum
- **Sıradaki adım:** Faz 1 — Kimlik ve Güvenlik Çekirdeği

## Tamamlananlar
- Ortam: Git 2.51, Python 3.14.3 (≥ 3.12 şartını sağlıyor), GitHub CLI (winget ile kuruldu).

## Kararlar
| # | Karar | Gerekçe |
|---|---|---|
| K1 | Proje kökü, `PROJECT.md`'nin bulunduğu klasördür (ayrı bir `faturakalkan/` alt klasörü açılmadı). | Spesifikasyon dosyası zaten proje kökünde. |
| K2 | Commit kimliği repo-yerel olarak `amiralkavun` yapıldı (global Git ayarı değiştirilmedi). | Geliştiricinin açık talimatı: "kullanman gereken github accountu amiralkavun". |
| K3 | `baslat` betiklerinde model eğitimi, demo verisinden **önce** çalışır. | Demo verisi eklenirken işlemler modelle skorlanır; böylece uyarı ekranı ilk açılışta gerçek model skorlarıyla dolu olur. Model repoya eklendiği için normalde bu adım zaten atlanır. |
| K4 | Kurulumun tamamlandığı `.venv/.kurulum_tamam` işaret dosyasıyla izlenir. | Paket yüklemesi yarıda kesilirse bir sonraki çalıştırmada tekrar denenir. |

## Engeller
- Yok.

## Karşılaşılan hatalar ve çözümleri
- Yok.

## Ölçülen metrikler
- Henüz yok (Faz 4'te doldurulacak).
