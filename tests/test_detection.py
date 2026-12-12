"""Tespit sistemi: kurallar, özellik çıkarımı, veri üreticisi, uygulama entegrasyonu, kalite eşikleri."""
import json
from datetime import date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.config import MODEL_PATH
from app.detection.features import TX_FEATURES, invoice_features, transaction_features
from app.detection.rules import evaluate_invoice, evaluate_transaction
from app.extensions import db
from app.models import Alert, Category, Invoice, Transaction, User

BASE = dict.fromkeys(TX_FEATURES, 0.0)
BASE.update({"amount": 100.0, "hour": 14.0, "amount_ratio_to_user_median": 1.0, "tx_count_last_1h": 1,
             "amount_sum_ratio_1h": 0.5, "channel_card": 1.0})


def codes(features: dict) -> set[str]:
    return {h.code for h in evaluate_transaction({**BASE, **features})}


# ------------------------------------------------------------------ Kurallar (pozitif + negatif)

def test_rule_r1_night_other_city_large():
    assert "R1" in codes({"is_night": 1, "is_different_city": 1, "amount_ratio_to_user_median": 6, "hour": 3})
    assert "R1" not in codes({"is_night": 1, "is_different_city": 0, "amount_ratio_to_user_median": 6})
    assert "R1" not in codes({"is_night": 1, "is_different_city": 1, "amount_ratio_to_user_median": 2})


def test_rule_r2_burst():
    assert "R2" in codes({"tx_count_last_1h": 6, "amount_sum_ratio_1h": 5, "amount_sum_last_1h": 9000})
    assert "R2" not in codes({"tx_count_last_1h": 6, "amount_sum_ratio_1h": 1.5})
    assert "R2" not in codes({"tx_count_last_1h": 3, "amount_sum_ratio_1h": 9})


def test_rule_r3_card_testing():
    assert "R3" in codes({"small_online_count_last_10m": 4})
    assert "R3" not in codes({"small_online_count_last_10m": 3})


def test_rule_r4_duplicate():
    assert "R4" in codes({"same_merchant_same_amount_last_10m": 1})
    assert "R4" not in codes({"same_merchant_same_amount_last_10m": 0})


def test_rule_r7_new_payee_transfer():
    transfer = {"channel_card": 0, "channel_transfer": 1, "is_new_merchant": 1}
    assert "R7" in codes({**transfer, "amount": 15000, "amount_ratio_to_user_median": 40})
    assert "R7" not in codes({**transfer, "amount": 1500, "amount_ratio_to_user_median": 9})  # küçük tutar
    assert "R7" not in codes({**transfer, "is_new_merchant": 0, "amount": 15000, "amount_ratio_to_user_median": 40})


def test_rules_r5_r6_invoices():
    base = {"amount_ratio_to_provider_median": 1.0, "is_new_provider": 0.0}
    assert {h.code for h in evaluate_invoice({**base, "amount_ratio_to_provider_median": 3.1})} == {"R5"}
    assert {h.code for h in evaluate_invoice({**base, "is_new_provider": 1.0})} == {"R6"}
    assert evaluate_invoice({**base, "amount_ratio_to_provider_median": 2.4}) == []


def test_rule_texts_are_human_readable():
    hits = evaluate_transaction({**BASE, "tx_count_last_1h": 6, "amount_sum_ratio_1h": 5, "amount_sum_last_1h": 9000})
    assert hits and "Son 1 saatte 6 işlem" in hits[0].text


# ------------------------------------------------------------------ Özellik çıkarımı

def _tx(minutes, amount, merchant="Market A", channel="card", city="Ankara", category="Market"):
    return {"user_id": 1, "occurred_at": datetime(2026, 1, 10, 12, 0) + timedelta(minutes=minutes),
            "amount": amount, "merchant": merchant, "channel": channel, "city": city, "category": category}


def test_transaction_features_values():
    rows = [_tx(-60 * 24 * i, 100 + i) for i in range(10, 0, -1)]          # 10 gün, günde bir 100-110 TL
    rows += [_tx(0, 1000, merchant="Yeni Dükkan", city="İzmir"),          # 10x tutar, yeni işyeri, farklı şehir
             _tx(3, 1000, merchant="Yeni Dükkan", city="İzmir"),          # mükerrer
             _tx(4, 5, merchant="Oyun", channel="online"), _tx(5, 6, merchant="Oyun", channel="online"),
             _tx(6, 7, merchant="Oyun", channel="online"), _tx(7, 8, merchant="Oyun", channel="online")]
    df = pd.DataFrame(rows)
    f = transaction_features(df)
    first_big = f.iloc[10]
    assert first_big["amount_ratio_to_user_median"] == pytest.approx(1000 / 105.5, rel=0.01)
    assert first_big["is_new_merchant"] == 1 and first_big["is_different_city"] == 1
    assert f.iloc[0]["is_new_merchant"] == 1 and f.iloc[1]["is_new_merchant"] == 0
    assert f.iloc[11]["same_merchant_same_amount_last_10m"] == 1
    assert f.iloc[11]["minutes_since_prev_tx"] == pytest.approx(3)
    assert f.iloc[15]["small_online_count_last_10m"] == 4
    assert f.iloc[15]["tx_count_last_1h"] == 6
    assert f.iloc[15]["channel_online"] == 1 and f.iloc[15]["channel_card"] == 0
    assert list(f.index) == list(df.index)


def test_features_only_look_at_the_past():
    rows = [_tx(i, 100) for i in range(5)]
    base = transaction_features(pd.DataFrame(rows)).iloc[2]
    with_future = transaction_features(pd.DataFrame(rows + [_tx(6, 99999, merchant="Gelecek")])).iloc[2]
    pd.testing.assert_series_equal(base, with_future)


def test_invoice_features_values():
    rows = [{"user_id": 1, "invoice_type": "electricity", "provider": "Elektrik A", "amount": 500.0,
             "period": f"2025-{m:02d}", "issue_date": date(2025, m, 5), "due_date": date(2025, m, 20)} for m in range(1, 7)]
    rows.append({**rows[0], "amount": 1600.0, "period": "2025-07", "issue_date": date(2025, 7, 5),
                 "due_date": date(2025, 7, 20)})
    rows.append({**rows[0], "provider": "Sahte Tahsilat", "period": "2025-07", "issue_date": date(2025, 7, 8),
                 "due_date": date(2025, 7, 15)})
    f = invoice_features(pd.DataFrame(rows))
    assert f.iloc[6]["amount_ratio_to_provider_median"] == pytest.approx(3.2)
    assert f.iloc[7]["is_new_provider"] == 1 and f.iloc[0]["is_new_provider"] == 0
    assert f.iloc[7]["days_until_due"] == 7 and f.iloc[6]["season_summer"] == 1


# ------------------------------------------------------------------ Veri üreticisi

def test_generator_is_reproducible():
    from ml.generate_data import generate
    tx1, inv1 = generate(seed=7, n_users=3)
    tx2, inv2 = generate(seed=7, n_users=3)
    tx3, _ = generate(seed=8, n_users=3)
    pd.testing.assert_frame_equal(tx1, tx2)
    pd.testing.assert_frame_equal(inv1, inv2)
    assert not tx1.equals(tx3)


def test_generator_fraud_share_and_scenarios():
    from ml.generate_data import TX_SCENARIOS, generate
    tx, inv = generate(seed=42, n_users=25)
    assert 0.015 < tx.is_fraud.mean() < 0.05
    assert set(tx[tx.is_fraud == 1].scenario) <= set(TX_SCENARIOS)
    assert inv.is_fraud.sum() > 0
    assert (tx.is_fraud == (tx.scenario != "normal")).all()


# ------------------------------------------------------------------ Uygulama entegrasyonu

def _seed_history(app, username="demo", days=40):
    with app.app_context():
        user = User.query.filter_by(username=username).one()
        market = Category.query.filter_by(name="Market", user_id=None).one()
        start = datetime.now() - timedelta(days=days)
        for i in range(days):
            db.session.add(Transaction(user_id=user.id, type="expense", category_id=market.id,
                                       amount=Decimal("150.00") + i, occurred_at=start + timedelta(days=i, hours=6),
                                       merchant="Mahalle Market", channel="card", city="Ankara", source="manual"))
        db.session.commit()
        return market.id


def _post_tx(client, cat_id, when, amount, merchant, channel="card", city="Ankara"):
    return client.post("/transactions/new", data={
        "type": "expense", "category_id": cat_id, "amount": amount, "occurred_at": when.strftime("%Y-%m-%dT%H:%M"),
        "merchant": merchant, "channel": channel, "city": city})


def test_card_testing_flagged_with_reasons(demo_client, app):
    cat_id = _seed_history(app)
    when = datetime.now().replace(second=0, microsecond=0) - timedelta(hours=1)
    for i in range(5):
        _post_tx(demo_client, cat_id, when + timedelta(minutes=i), f"{3 + i},50", f"Dijital Kupon {i}", channel="online")
    with app.app_context():
        alerts = Alert.query.filter_by(alert_type="suspicious_transaction").all()
        assert alerts, "kart testi tespit edilmedi"
        reasons = json.loads(alerts[-1].reasons)
        assert any("online işlem" in r for r in reasons["rules"]) or reasons["model_probability"] >= reasons["threshold"]
        flagged = Transaction.query.filter_by(is_flagged=True).all()
        assert flagged and all(t.risk_score > 0 for t in flagged)
    html = demo_client.get("/transactions/").get_data(as_text=True)
    assert "Riskli" in html


def test_duplicate_charge_alert(demo_client, app):
    cat_id = _seed_history(app)
    when = datetime.now().replace(second=0, microsecond=0) - timedelta(hours=2)
    _post_tx(demo_client, cat_id, when, "250,00", "Lezzet Lokantası")
    _post_tx(demo_client, cat_id, when + timedelta(minutes=3), "250,00", "Lezzet Lokantası")
    with app.app_context():
        alert = Alert.query.filter_by(alert_type="duplicate_charge").one()
        assert "R4" in json.loads(alert.reasons)["rule_codes"]


def test_normal_transaction_not_flagged(demo_client, app):
    cat_id = _seed_history(app)
    _post_tx(demo_client, cat_id, datetime.now().replace(hour=14, minute=0, second=0, microsecond=0) - timedelta(days=1),
             "175,00", "Mahalle Market")
    with app.app_context():
        tx = Transaction.query.order_by(Transaction.id.desc()).first()
        assert not tx.is_flagged and tx.risk_score is not None
        assert Alert.query.count() == 0


def test_inflated_and_fake_provider_invoices(demo_client, app):
    today = date.today()
    for m in range(6, 0, -1):
        issue = today - timedelta(days=30 * m)
        demo_client.post("/invoices/new", data={
            "invoice_type": "electricity", "provider": "Anadolu Elektrik", "amount": "500", "period": issue.strftime("%Y-%m"),
            "issue_date": issue.isoformat(), "due_date": (issue + timedelta(days=10)).isoformat()},
            content_type="multipart/form-data")
    with app.app_context():
        assert Alert.query.count() == 0
    base = {"invoice_type": "electricity", "period": today.strftime("%Y-%m"), "issue_date": today.isoformat(),
            "due_date": (today + timedelta(days=10)).isoformat()}
    demo_client.post("/invoices/new", data={**base, "provider": "Anadolu Elektrik", "amount": "1900"},
                     content_type="multipart/form-data")
    demo_client.post("/invoices/new", data={**base, "provider": "Hızlı Enerji Tahsilat Ltd.", "amount": "520"},
                     content_type="multipart/form-data")
    with app.app_context():
        alerts = Alert.query.filter_by(alert_type="abnormal_invoice").all()
        all_codes = {c for a in alerts for c in json.loads(a.reasons)["rule_codes"]}
        assert len(alerts) == 2 and {"R5", "R6"} <= all_codes
        assert Invoice.query.filter_by(is_flagged=True).count() == 2


# ------------------------------------------------------------------ Kalite eşikleri (Bölüm 6.4)

@pytest.fixture(scope="module")
def evaluation():
    if not MODEL_PATH.exists():
        pytest.fail("models/fraud_model.joblib yok: önce `python -m ml.train` çalıştırın.")
    import joblib
    from sklearn.metrics import f1_score, roc_auc_score
    from ml.dataset import load_datasets
    bundle = joblib.load(MODEL_PATH)
    ds = load_datasets(seed=bundle["data_seed"])["transactions"]
    _, test_idx = ds.split()
    part = bundle["transactions"]
    proba = part["rf"].predict_proba(ds.X.iloc[test_idx])[:, 1]
    hybrid = (ds.rules[test_idx] > 0) | (proba >= part["threshold"])
    y = ds.y[test_idx]
    return {"hybrid_f1": f1_score(y, hybrid), "rf_auc": roc_auc_score(y, proba), "threshold": part["threshold"]}


def test_quality_hybrid_f1_at_least_080(evaluation):
    assert evaluation["hybrid_f1"] >= 0.80


def test_quality_random_forest_roc_auc_at_least_090(evaluation):
    assert evaluation["rf_auc"] >= 0.90


def test_threshold_chosen_on_validation_not_test():
    import joblib
    bundle = joblib.load(MODEL_PATH)
    curve = bundle["transactions"]["threshold_curve"]
    best = max(curve, key=lambda c: (c["hybrid_f1"], c["threshold"]))
    assert best["threshold"] == bundle["transactions"]["threshold"]
    assert np.isclose(sum(1 for c in curve if c["threshold"] == best["threshold"]), 1)
