# Model Değerlendirme Sonuçları

Üretim: `python -m ml.evaluate` · 2026-12-12 22:09 · model sürümü 1.0 (eğitim 2026-12-12T22:07:49) · veri seed 42

Tüm değerler **test seti** (%30, stratified, `random_state=42`) üzerindedir; test seti eğitimde ve eşik seçiminde hiç kullanılmamıştır.

## İşlemler

Test seti: 19020 kayıt, 505 dolandırıcılık (%2.66). Hibrit eşik: **0.54**. RF parametreleri: `{'max_depth': 'None', 'min_samples_leaf': 1, 'n_estimators': 200}`.

| Yöntem | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | TP | FP | FN |
|---|---|---|---|---|---|---|---|---|---|
| Sahte model (hep 'normal') | 0.9734 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0.0266 | 0 | 0 | 505 |
| Logistic Regression | 0.9586 | 0.3842 | 0.9267 | 0.5432 | 0.9858 | 0.8198 | 468 | 750 | 37 |
| Random Forest | 0.9944 | 0.8966 | 0.8931 | 0.8948 | 0.9919 | 0.9458 | 451 | 52 | 54 |
| Isolation Forest | 0.9767 | 0.5581 | 0.5802 | 0.5689 | 0.9555 | 0.4856 | 293 | 232 | 212 |
| Kural motoru | 0.9840 | 0.7959 | 0.5327 | 0.6382 | 0.7646 | 0.4473 | 269 | 69 | 236 |
| Hibrit (kural VEYA RF) | 0.9926 | 0.8333 | 0.9010 | 0.8658 | 0.9897 | 0.7887 | 455 | 91 | 50 |

> **Accuracy neden yanıltıcı?** Her şeye 'normal' diyen sahte model hiçbir dolandırıcılığı yakalamadığı halde accuracy = 0.9734. Dengesiz veride F1, recall ve PR-AUC kullanılmalıdır.

**5-fold cross-validation (eğitim seti):** Logistic Regression F1 0.541 ± 0.005, ROC-AUC 0.986, Random Forest F1 0.882 ± 0.008, ROC-AUC 0.992

## Faturalar

Test seti: 1030 kayıt, 32 dolandırıcılık (%3.11). Hibrit eşik: **0.40**. RF parametreleri: `{'max_depth': 'None', 'min_samples_leaf': 1, 'n_estimators': 100}`.

| Yöntem | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | TP | FP | FN |
|---|---|---|---|---|---|---|---|---|---|
| Sahte model (hep 'normal') | 0.9689 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0.0311 | 0 | 0 | 32 |
| Logistic Regression | 0.9942 | 0.8611 | 0.9688 | 0.9118 | 0.9979 | 0.9789 | 31 | 5 | 1 |
| Random Forest | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 32 | 0 | 0 |
| Isolation Forest | 0.9883 | 0.8125 | 0.8125 | 0.8125 | 0.9903 | 0.8807 | 26 | 6 | 6 |
| Kural motoru | 0.9932 | 1.0000 | 0.7812 | 0.8772 | 0.8906 | 0.7880 | 25 | 0 | 7 |
| Hibrit (kural VEYA RF) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 32 | 0 | 0 |

> **Accuracy neden yanıltıcı?** Her şeye 'normal' diyen sahte model hiçbir dolandırıcılığı yakalamadığı halde accuracy = 0.9689. Dengesiz veride F1, recall ve PR-AUC kullanılmalıdır.

**5-fold cross-validation (eğitim seti):** Logistic Regression F1 0.986 ± 0.017, ROC-AUC 0.998, Random Forest F1 0.971 ± 0.027, ROC-AUC 1.000

