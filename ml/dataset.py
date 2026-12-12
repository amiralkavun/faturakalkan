"""Eğitim ve değerlendirme için ortak veri hazırlama: özellikler, etiketler, kural bayrakları, bölme."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from app.detection.features import INVOICE_FEATURES, TX_FEATURES, invoice_features, transaction_features
from app.detection.rules import evaluate_invoice, evaluate_transaction

from .generate_data import DATA_DIR, generate

RANDOM_STATE = 42
TEST_SIZE = 0.30


@dataclass
class Dataset:
    kind: str                  # "transactions" / "invoices"
    X: pd.DataFrame
    y: np.ndarray
    scenario: np.ndarray
    rules: np.ndarray          # her satırda tetiklenen kural sayısı
    rule_codes: list[list[str]]
    raw: pd.DataFrame

    def split(self):
        """Stratified %70 eğitim / %30 test (random_state=42)."""
        idx = np.arange(len(self.y))
        train_idx, test_idx = train_test_split(idx, test_size=TEST_SIZE, stratify=self.y, random_state=RANDOM_STATE)
        return np.sort(train_idx), np.sort(test_idx)


def load_raw(seed: int = 42, data_dir: Path = DATA_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """CSV varsa okur, yoksa aynı seed ile bellekte üretir (sonuç birebir aynıdır)."""
    tx_path, inv_path = data_dir / "transactions.csv", data_dir / "invoices.csv"
    if tx_path.exists() and inv_path.exists():
        tx = pd.read_csv(tx_path, parse_dates=["occurred_at"])
        inv = pd.read_csv(inv_path, parse_dates=["issue_date", "due_date"])
        return tx, inv
    return generate(seed=seed)


def _apply_rules(features: pd.DataFrame, evaluator) -> tuple[np.ndarray, list[list[str]]]:
    codes = [[h.code for h in evaluator(row)] for row in features.to_dict("records")]
    return np.array([len(c) for c in codes]), codes


def build_datasets(tx: pd.DataFrame, inv: pd.DataFrame) -> dict[str, Dataset]:
    # Modeller yalnızca gider işlemlerinde çalışır (gelir işlemleri skorlanmaz)
    expenses = tx[tx["type"] == "expense"].reset_index(drop=True)
    tx_X = transaction_features(expenses)[TX_FEATURES]
    tx_rules, tx_codes = _apply_rules(tx_X, evaluate_transaction)

    inv = inv.reset_index(drop=True)
    inv_X = invoice_features(inv)[INVOICE_FEATURES]
    inv_rules, inv_codes = _apply_rules(inv_X, evaluate_invoice)
    return {
        "transactions": Dataset("transactions", tx_X, expenses["is_fraud"].to_numpy(),
                                expenses["scenario"].to_numpy(), tx_rules, tx_codes, expenses),
        "invoices": Dataset("invoices", inv_X, inv["is_fraud"].to_numpy(), inv["scenario"].to_numpy(),
                            inv_rules, inv_codes, inv),
    }


def load_datasets(seed: int = 42) -> dict[str, Dataset]:
    return build_datasets(*load_raw(seed))
