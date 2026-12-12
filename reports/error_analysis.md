# Hata Analizi Örnekleri (hibrit sistem, test seti)

Yanlış alarmlar en yüksek RF olasılığına, kaçırılanlar en düşük RF olasılığına göre sıralıdır.

## İşlemler — Yanlış alarmlar (FP)

| occurred_at | category | amount | merchant | channel | city | scenario | rf_probability | rules | amount_ratio_to_user_median | is_night | is_different_city | is_new_merchant | tx_count_last_1h | small_online_count_last_10m | minutes_since_prev_tx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025-08-31 18:13:16 | Eğlence | 171.76 | Tiyatro | card | Bursa | normal | 0.865 | ['R4'] | 0.61 | 0.0 | 0.0 | 0.0 | 2.0 | 0.0 | 5.58 |
| 2025-03-09 12:36:45 | Diğer Gider | 9654.92 | Havale: Hüseyin Yılmaz | transfer | Eskişehir | normal | 0.855 | ['R7'] | 35.06 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 1052.47 |
| 2025-03-23 18:12:02 | Diğer Gider | 17439.07 | Havale: Ece Aydın | transfer | Kayseri | normal | 0.855 | ['R7'] | 52.03 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 126.98 |
| 2025-06-29 17:08:43 | Diğer Gider | 9465.92 | Havale: Elif Şahin | transfer | İstanbul | normal | 0.82 | ['R7'] | 58.54 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 344.42 |
| 2025-12-25 19:40:47 | Restoran | 348.97 | Usta Dönerci | card | Samsun | normal | 0.82 | ['R4'] | 1.08 | 0.0 | 0.0 | 0.0 | 2.0 | 0.0 | 2.7 |
| 2025-09-11 12:06:01 | Diğer Gider | 15149.43 | Havale: Selin Kaya | transfer | Trabzon | normal | 0.815 | ['R7'] | 32.44 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 126.13 |

## İşlemler — Kaçırılanlar (FN)

| occurred_at | category | amount | merchant | channel | city | scenario | rf_probability | rules | amount_ratio_to_user_median | is_night | is_different_city | is_new_merchant | tx_count_last_1h | small_online_count_last_10m | minutes_since_prev_tx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025-01-07 17:13:51 | Diğer Gider | 893.5 | Çiçekçi | card | Ankara | card_theft_burst | 0.0 | [] | 3.2 | 0.0 | 0.0 | 1.0 | 2.0 | 0.0 | 56.75 |
| 2025-12-19 15:44:29 | Diğer Gider | 514.09 | Çiçekçi | card | İstanbul | card_theft_burst | 0.0 | [] | 1.97 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 356.03 |
| 2025-07-12 19:26:05 | Diğer Gider | 587.91 | Pet Shop | card | Kayseri | card_theft_burst | 0.0 | [] | 1.81 | 0.0 | 0.0 | 1.0 | 2.0 | 0.0 | 39.52 |
| 2025-02-05 22:16:48 | Diğer Gider | 667.8 | Berber | card | Bursa | card_theft_burst | 0.0 | [] | 3.59 | 0.0 | 0.0 | 0.0 | 1.0 | 0.0 | 646.23 |
| 2025-11-21 15:58:14 | Elektronik | 531.81 | Teknoloji Mağazası | card | İstanbul | card_theft_burst | 0.005 | [] | 2.99 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 | 1658.02 |
| 2025-12-22 17:32:26 | Giyim | 1089.92 | Spor Giyim | card | Ankara | card_theft_burst | 0.005 | [] | 2.86 | 0.0 | 0.0 | 0.0 | 1.0 | 0.0 | 90.4 |

## Faturalar — Yanlış alarmlar (FP)

Yok.

## Faturalar — Kaçırılanlar (FN)

Yok.

