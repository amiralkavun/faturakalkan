"""Açıklanabilir, deterministik kural motoru (Bölüm 6.3).

Her kural, tetiklendiğinde insanın okuyabileceği bir gerekçe metni döndürür.
Eşikler config.py'dedir (magic number yok).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .. import config


@dataclass(frozen=True)
class RuleHit:
    code: str
    text: str


def _fmt(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def evaluate_transaction(f: Mapping[str, float]) -> list[RuleHit]:
    hits: list[RuleHit] = []
    ratio = f["amount_ratio_to_user_median"]

    # R1: Gece + farklı şehir + normalin 5 katı tutar
    if f["is_night"] and f["is_different_city"] and ratio >= config.R1_AMOUNT_RATIO:
        hits.append(RuleHit("R1", f"Gece saatinde ({int(f['hour']):02d}:00), farklı bir şehirde, normal harcamanızın "
                                  f"{ratio:.1f} katı tutarında işlem."))

    # R2: 1 saatte ≥ 5 işlem ve toplam tutar normalin 4 katı
    if f["tx_count_last_1h"] >= config.R2_MIN_TX_1H and f["amount_sum_ratio_1h"] >= config.R2_SUM_RATIO:
        hits.append(RuleHit("R2", f"Son 1 saatte {int(f['tx_count_last_1h'])} işlem, toplam "
                                  f"{_fmt(f['amount_sum_last_1h'])} ₺ (günlük normalinizin "
                                  f"{f['amount_sum_ratio_1h']:.1f} katı)."))

    # R3: 10 dakikada ≥ 4 küçük online işlem (kart testi)
    if f["small_online_count_last_10m"] >= config.R3_MIN_SMALL_ONLINE_10M:
        hits.append(RuleHit("R3", f"10 dakika içinde {int(f['small_online_count_last_10m'])} adet "
                                  f"{config.R3_SMALL_AMOUNT:.0f} ₺ altı online işlem (kart testi belirtisi)."))

    # R4: Aynı işyeri, aynı tutar, 10 dakika içinde (mükerrer çekim)
    if f["same_merchant_same_amount_last_10m"] >= 1:
        hits.append(RuleHit("R4", f"Aynı işyerinden aynı tutar {config.R4_WINDOW_MINUTES} dakika içinde "
                                  "tekrar çekilmiş (mükerrer çekim)."))

    # R7 (ek kural): Yeni alıcıya, normalin çok üstünde havale (hesap ele geçirme belirtisi)
    if (f["channel_transfer"] and f["is_new_merchant"] and ratio >= config.TRANSFER_NEW_PAYEE_RATIO
            and f["amount"] >= config.TRANSFER_NEW_PAYEE_MIN_AMOUNT):
        hits.append(RuleHit("R7", f"Daha önce para gönderilmemiş bir alıcıya {_fmt(f['amount'])} ₺ havale "
                                  f"(normal harcamanızın {ratio:.1f} katı)."))
    return hits


def evaluate_invoice(f: Mapping[str, float]) -> list[RuleHit]:
    hits: list[RuleHit] = []
    # R5: Fatura, sağlayıcı medyanının 2,5 katından fazla
    if f["amount_ratio_to_provider_median"] > config.R5_INVOICE_RATIO:
        hits.append(RuleHit("R5", f"Fatura tutarı bu sağlayıcının son {config.PROVIDER_HISTORY_COUNT} fatura "
                                  f"medyanının {f['amount_ratio_to_provider_median']:.1f} katı."))
    # R6: Daha önce görülmemiş sağlayıcıdan fatura
    if f["is_new_provider"]:
        hits.append(RuleHit("R6", "Bu türde düzenli faturalarınız varken, daha önce hiç fatura gelmemiş "
                                  "bir sağlayıcıdan fatura geldi."))
    return hits
