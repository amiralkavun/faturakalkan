# Senaryo Bazında Yakalama Oranı (test seti)

Her dolandırıcılık senaryosu için o senaryodaki kayıtların yüzde kaçının yakalandığı (recall). Son satır, normal kayıtlardaki yanlış alarm oranıdır.

## İşlemler

| Senaryo | Kayıt | Kural motoru | Random Forest | Isolation Forest | Hibrit |
|---|---|---|---|---|---|
| Çalıntı kartla ani harcama | 224 | 57.1% | 83.5% | 65.6% | 82.6% |
| Kart testi | 181 | 41.4% | 96.1% | 48.1% | 95.6% |
| Hesap ele geçirme transferi | 60 | 43.3% | 91.7% | 98.3% | 95.0% |
| Mükerrer çekim | 40 | 100.0% | 87.5% | 0.0% | 100.0% |
| Normal (yanlış alarm oranı) | 18515 | 0.4% | 0.3% | 1.3% | 0.5% |

## Faturalar

| Senaryo | Kayıt | Kural motoru | Random Forest | Isolation Forest | Hibrit |
|---|---|---|---|---|---|
| Şişirilmiş fatura | 14 | 92.9% | 100.0% | 100.0% | 100.0% |
| Sahte sağlayıcı faturası | 18 | 66.7% | 100.0% | 66.7% | 100.0% |
| Normal (yanlış alarm oranı) | 998 | 0.0% | 0.0% | 0.6% | 0.0% |

