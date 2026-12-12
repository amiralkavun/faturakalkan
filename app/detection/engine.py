"""Tespit motoru: yeni işlem ve faturaları kurallar + ML modeli ile değerlendirir (Bölüm 6.6).

Akış:  kayıt → özellik çıkarımı (features.py) → kurallar (rules.py) + model (model.py)
       → risk_score kaydedilir → şüpheliyse Alert (gerekçeleriyle) oluşturulur.
Hibrit karar: herhangi bir kural tetiklenirse VEYA RF olasılığı ≥ eşik ise şüpheli.
"""
from __future__ import annotations

import json
from datetime import timedelta

import pandas as pd

from .. import config
from ..extensions import db
from ..models import Alert, Category, Invoice, Transaction
from . import model, rules
from .features import invoice_features, transaction_features

RULE_ONLY_BASE_SCORE = 0.6
RULE_STEP = 0.15


def combined_risk(probability: float | None, rule_count: int) -> float:
    """Model olasılığı ile kural sayısını tek bir 0–1 risk skoruna çevirir."""
    rule_score = min(RULE_ONLY_BASE_SCORE + RULE_STEP * (rule_count - 1), 0.99) if rule_count else 0.0
    return round(max(probability or 0.0, rule_score), 4)


def severity_for(risk: float, rule_count: int) -> str:
    if risk >= config.HIGH_RISK_SCORE or rule_count >= 2:
        return "high"
    return "medium"


def _reasons(hits, probability, threshold, kind, feature_row) -> dict:
    return {
        "rules": [h.text for h in hits],
        "rule_codes": [h.code for h in hits],
        "model_probability": None if probability is None else round(float(probability), 4),
        "threshold": threshold,
        "top_features": model.top_features(kind, feature_row) if probability is not None else [],
    }


# ---------------------------------------------------------------- İşlemler

def _history_frame(user_id: int, targets: list[Transaction]) -> pd.DataFrame:
    start = min(t.occurred_at for t in targets) - timedelta(days=config.USER_HISTORY_DAYS)
    end = max(t.occurred_at for t in targets)
    rows = (db.session.query(Transaction.id, Transaction.occurred_at, Transaction.amount, Category.name,
                             Transaction.merchant, Transaction.channel, Transaction.city)
            .join(Category, Category.id == Transaction.category_id)
            .filter(Transaction.user_id == user_id, Transaction.type == "expense",
                    Transaction.occurred_at >= start, Transaction.occurred_at <= end)
            .all())
    frame = pd.DataFrame(rows, columns=["id", "occurred_at", "amount", "category", "merchant", "channel", "city"])
    frame["user_id"] = user_id
    frame["amount"] = frame["amount"].astype(float)
    return frame.set_index("id")


def analyze_transactions(user_id: int, transactions: list[Transaction]) -> int:
    """İşlemleri skorlar; şüpheli bulunan sayısını döndürür. (Commit çağıran tarafta yapılır.)"""
    targets = [t for t in transactions if t.type == "expense" and t.source != "invoice" and t.id is not None]
    for t in transactions:
        if t not in targets:
            t.risk_score, t.is_flagged = 0.0, False
    if not targets:
        return 0
    features = transaction_features(_history_frame(user_id, targets))
    target_features = features.loc[[t.id for t in targets]]
    probabilities, threshold = model.score("transactions", target_features)

    flagged = 0
    for position, transaction in enumerate(targets):
        row = target_features.loc[transaction.id]
        hits = rules.evaluate_transaction(row)
        probability = None if probabilities is None else float(probabilities[position])
        model_flag = probability is not None and probability >= threshold
        transaction.risk_score = combined_risk(probability, len(hits))
        transaction.is_flagged = bool(hits) or model_flag
        if not transaction.is_flagged:
            continue
        flagged += 1
        is_duplicate = any(h.code == "R4" for h in hits)
        db.session.add(Alert(
            user_id=user_id,
            alert_type="duplicate_charge" if is_duplicate else "suspicious_transaction",
            severity=severity_for(transaction.risk_score, len(hits)),
            title=(f"Mükerrer çekim şüphesi: {transaction.merchant or 'işyeri'} "
                   if is_duplicate else f"Şüpheli işlem: {transaction.merchant or 'bilinmeyen işyeri'} ")
            + f"({float(transaction.amount):,.2f} ₺)".replace(",", "X").replace(".", ",").replace("X", "."),
            reasons=json.dumps(_reasons(hits, probability, threshold, "transactions", row), ensure_ascii=False),
            related_transaction_id=transaction.id,
        ))
    return flagged


# ---------------------------------------------------------------- Faturalar

def analyze_invoice(invoice: Invoice) -> bool:
    """Faturayı geçmiş faturalarla karşılaştırır. Şüpheliyse uyarı oluşturur/günceller."""
    history = (Invoice.query.filter(Invoice.user_id == invoice.user_id).all())
    frame = pd.DataFrame([{
        "id": inv.id, "user_id": inv.user_id, "invoice_type": inv.invoice_type, "provider": inv.provider,
        "amount": float(inv.amount), "period": inv.period, "issue_date": inv.issue_date, "due_date": inv.due_date,
    } for inv in history]).set_index("id")
    features = invoice_features(frame)
    row = features.loc[invoice.id]
    hits = rules.evaluate_invoice(row)
    probabilities, threshold = model.score("invoices", features.loc[[invoice.id]])
    probability = None if probabilities is None else float(probabilities[0])
    invoice.risk_score = combined_risk(probability, len(hits))
    invoice.is_flagged = bool(hits) or (probability is not None and probability >= threshold)

    existing = Alert.query.filter_by(related_invoice_id=invoice.id, status="open").first()
    if not invoice.is_flagged:
        if existing:
            db.session.delete(existing)
        return False
    reasons = json.dumps(_reasons(hits, probability, threshold, "invoices", row), ensure_ascii=False)
    alert = existing or Alert(user_id=invoice.user_id, alert_type="abnormal_invoice", related_invoice_id=invoice.id)
    alert.severity = severity_for(invoice.risk_score, len(hits))
    alert.title = f"Anormal fatura: {invoice.provider} ({invoice.period})"
    alert.reasons = reasons
    if existing is None:
        db.session.add(alert)
    return True
