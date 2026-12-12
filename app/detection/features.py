"""Özellik çıkarımı (Bölüm 6.2).

Aynı fonksiyonlar HEM eğitimde (ml/train.py) HEM uygulamada (engine.py) kullanılır;
böylece eğitim/çıkarım tutarsızlığı (training-serving skew) oluşmaz.

Her satırın özellikleri yalnızca O satırdan ÖNCEKİ işlemlere bakılarak hesaplanır
(geleceğe bakmak yok → gerçek zamanlı tespitle aynı koşullar).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config

CHANNEL_VALUES = ["card", "transfer", "cash", "online"]
INVOICE_TYPE_VALUES = ["electricity", "water", "natural_gas", "internet", "phone", "rent", "other"]
SEASONS = ["winter", "spring", "summer", "autumn"]

TX_FEATURES = [
    "amount", "log_amount", "hour", "is_night", "day_of_week", "is_weekend",
    "amount_ratio_to_user_median", "amount_zscore_in_category",
    "tx_count_last_1h", "tx_count_last_24h", "amount_sum_last_1h", "amount_sum_ratio_1h",
    "minutes_since_prev_tx", "is_new_merchant", "is_different_city",
    "same_merchant_same_amount_last_10m", "small_online_count_last_10m",
    *[f"channel_{c}" for c in CHANNEL_VALUES],
]

INVOICE_FEATURES = [
    "amount", "log_amount", "amount_ratio_to_provider_median", "amount_ratio_to_type_median",
    "is_new_provider", "days_until_due", "provider_history_count",
    *[f"type_{t}" for t in INVOICE_TYPE_VALUES],
    *[f"season_{s}" for s in SEASONS],
]

FEATURE_LABELS = {
    "amount": "Tutar", "log_amount": "Tutar (log)", "hour": "Saat", "is_night": "Gece saati (00-06)",
    "day_of_week": "Haftanın günü", "is_weekend": "Hafta sonu",
    "amount_ratio_to_user_median": "Tutar / kişisel medyan harcama",
    "amount_zscore_in_category": "Kategoride sapma (robust z)",
    "tx_count_last_1h": "Son 1 saatteki işlem sayısı", "tx_count_last_24h": "Son 24 saatteki işlem sayısı",
    "amount_sum_last_1h": "Son 1 saatteki toplam tutar", "amount_sum_ratio_1h": "Son 1 saat toplamı / günlük normal",
    "minutes_since_prev_tx": "Önceki işlemden geçen dakika", "is_new_merchant": "Yeni işyeri/alıcı",
    "is_different_city": "Farklı şehir", "same_merchant_same_amount_last_10m": "10 dk içinde aynı işyeri+tutar",
    "small_online_count_last_10m": "10 dk içinde küçük online işlem sayısı",
    "channel_card": "Kanal: kart", "channel_transfer": "Kanal: havale", "channel_cash": "Kanal: nakit",
    "channel_online": "Kanal: online",
    "amount_ratio_to_provider_median": "Tutar / sağlayıcının son 6 fatura medyanı",
    "amount_ratio_to_type_median": "Tutar / aynı türdeki faturaların medyanı",
    "is_new_provider": "Daha önce görülmemiş sağlayıcı", "days_until_due": "Son ödemeye kalan gün",
    "provider_history_count": "Sağlayıcıdan önceki fatura sayısı",
}

_SECONDS_90D = 90 * 86400
_MAX_GAP_MINUTES = 7 * 24 * 60.0
_MIN_HISTORY = 5


def _robust_z(value: float, history: np.ndarray) -> float:
    if len(history) < _MIN_HISTORY:
        return 0.0
    median = float(np.median(history))
    mad = float(np.median(np.abs(history - median)))
    return (value - median) / (1.4826 * mad + 0.05 * median + 1.0)


def _user_transaction_features(g: pd.DataFrame) -> np.ndarray:
    t = g["occurred_at"].to_numpy(dtype="datetime64[s]").astype(np.int64)
    amount = g["amount"].to_numpy(dtype=float)
    category = g["category"].fillna("").to_numpy(dtype=object)
    merchant = g["merchant"].fillna("").to_numpy(dtype=object)
    channel = g["channel"].fillna("card").to_numpy(dtype=object)
    city = g["city"].fillna("").to_numpy(dtype=object)
    cities = pd.Series(city[city != ""])
    home = cities.mode().iloc[0] if len(cities) else ""

    days = t // 86400
    day_values, day_index = np.unique(days, return_inverse=True)
    day_totals = np.bincount(day_index, weights=amount)

    n = len(g)
    out = np.zeros((n, len(TX_FEATURES)))
    merchant_last_seen: dict[str, int] = {}
    hours = g["occurred_at"].dt.hour.to_numpy() + g["occurred_at"].dt.minute.to_numpy() / 60.0
    dows = g["occurred_at"].dt.day_of_week.to_numpy()

    for i in range(n):
        ti = t[i]
        j90 = np.searchsorted(t, ti - _SECONDS_90D, "left")
        prior = amount[j90:i]
        user_median = float(np.median(prior)) if len(prior) >= 3 else amount[i]
        ratio = amount[i] / max(user_median, 1.0)

        cat_hist = prior[category[j90:i] == category[i]]
        zscore = _robust_z(amount[i], cat_hist)

        j1h = np.searchsorted(t, ti - 3600, "left")
        j24 = np.searchsorted(t, ti - 86400, "left")
        j10 = np.searchsorted(t, ti - config.R4_WINDOW_MINUTES * 60, "left")
        count_1h = i - j1h + 1
        count_24h = i - j24 + 1
        sum_1h = float(amount[j1h:i + 1].sum())

        d0 = np.searchsorted(day_values, days[i] - 90, "left")
        d1 = np.searchsorted(day_values, days[i], "left")
        prior_days = day_totals[d0:d1]
        daily_normal = float(np.median(prior_days)) if len(prior_days) >= 3 else max(user_median * 2, 1.0)
        sum_ratio = sum_1h / max(daily_normal, 1.0)

        gap = (ti - t[i - 1]) / 60.0 if i > 0 else _MAX_GAP_MINUTES
        last_seen = merchant_last_seen.get(merchant[i])
        is_new_merchant = float(merchant[i] != "" and (last_seen is None or last_seen < ti - _SECONDS_90D))
        merchant_last_seen[merchant[i]] = ti

        window = slice(j10, i)
        same_dup = int(np.sum((merchant[window] == merchant[i]) & (np.abs(amount[window] - amount[i]) < 0.005))) \
            if merchant[i] else 0
        small_online = int(np.sum((channel[j10:i + 1] == "online") & (amount[j10:i + 1] <= config.R3_SMALL_AMOUNT)))

        hour = hours[i]
        out[i] = [
            amount[i], np.log1p(amount[i]), hour,
            float(config.NIGHT_START_HOUR <= hour < config.NIGHT_END_HOUR), dows[i], float(dows[i] >= 5),
            ratio, zscore, count_1h, count_24h, sum_1h, sum_ratio, min(gap, _MAX_GAP_MINUTES),
            is_new_merchant, float(city[i] != "" and home != "" and city[i] != home), same_dup, small_online,
            *[float(channel[i] == c) for c in CHANNEL_VALUES],
        ]
    return out


def transaction_features(df: pd.DataFrame) -> pd.DataFrame:
    """Gider işlemleri için özellik tablosu.

    Girdi kolonları: user_id, occurred_at, amount, category, merchant, channel, city
    Çıktı: aynı index ile TX_FEATURES kolonları.
    """
    if df.empty:
        return pd.DataFrame(columns=TX_FEATURES)
    data = df.copy()
    data["occurred_at"] = pd.to_datetime(data["occurred_at"])
    data["amount"] = data["amount"].astype(float)
    data = data.sort_values(["user_id", "occurred_at"], kind="stable")
    parts = []
    for _, g in data.groupby("user_id", sort=False):
        parts.append(pd.DataFrame(_user_transaction_features(g), index=g.index, columns=TX_FEATURES))
    return pd.concat(parts).loc[df.index]


def _season(month: int) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(month, "autumn")


def invoice_features(df: pd.DataFrame) -> pd.DataFrame:
    """Faturalar için özellik tablosu.

    Girdi kolonları: user_id, invoice_type, provider, amount, period (YYYY-MM), issue_date, due_date
    """
    if df.empty:
        return pd.DataFrame(columns=INVOICE_FEATURES)
    data = df.copy()
    data["issue_date"] = pd.to_datetime(data["issue_date"])
    data["due_date"] = pd.to_datetime(data["due_date"])
    data["amount"] = data["amount"].astype(float)
    data = data.sort_values(["user_id", "issue_date"], kind="stable")
    rows = {}
    for _, g in data.groupby("user_id", sort=False):
        history: list[tuple[str, str, float]] = []  # (provider, type, amount)
        for idx, row in g.iterrows():
            same_provider = [a for p, _, a in history if p == row.provider][-config.PROVIDER_HISTORY_COUNT:]
            same_type = [a for _, t, a in history if t == row.invoice_type][-config.PROVIDER_HISTORY_COUNT:]
            provider_ratio = row.amount / max(np.median(same_provider), 1.0) if len(same_provider) >= 2 else 1.0
            type_ratio = row.amount / max(np.median(same_type), 1.0) if len(same_type) >= 2 else 1.0
            is_new_provider = float(len(same_type) >= config.R6_MIN_SAME_TYPE_HISTORY and not same_provider)
            month = int(str(row.period)[5:7]) if isinstance(row.period, str) and len(row.period) >= 7 \
                else row.issue_date.month
            season = _season(month)
            rows[idx] = [
                row.amount, np.log1p(row.amount), provider_ratio, type_ratio, is_new_provider,
                (row.due_date - row.issue_date).days, len(same_provider),
                *[float(row.invoice_type == t) for t in INVOICE_TYPE_VALUES],
                *[float(season == s) for s in SEASONS],
            ]
            history.append((row.provider, row.invoice_type, row.amount))
    return pd.DataFrame.from_dict(rows, orient="index", columns=INVOICE_FEATURES).loc[df.index]
