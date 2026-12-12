"""Eğitilmiş modeli yükler ve skorlar. Model yoksa sistem sadece kurallarla çalışır."""
from __future__ import annotations

import threading
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ..config import MODEL_PATH
from .features import FEATURE_LABELS

_lock = threading.Lock()
_cache: dict = {"path": None, "mtime": None, "bundle": None}


def load_bundle(path: Path = MODEL_PATH) -> dict | None:
    """Modeli bir kez yükler; dosya değişirse yeniden yükler."""
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    with _lock:
        if _cache["path"] != path or _cache["mtime"] != mtime:
            _cache.update(path=path, mtime=mtime, bundle=joblib.load(path))
        return _cache["bundle"]


def score(kind: str, features: pd.DataFrame) -> tuple[np.ndarray | None, float | None]:
    """Random Forest olasılıkları ve hibrit eşik. kind: 'transactions' / 'invoices'."""
    bundle = load_bundle()
    if bundle is None or features.empty:
        return None, None
    part = bundle[kind]
    proba = part["rf"].predict_proba(features[part["features"]])[:, 1]
    return proba, float(part["threshold"])


def top_features(kind: str, row: pd.Series, limit: int = 3) -> list[dict]:
    """Bu kaydı en çok 'anormal' gösteren özellikler.

    Basit ve açıklanabilir yaklaşım: önem(RF) × |normal sınıfa göre z-skoru|.
    """
    bundle = load_bundle()
    if bundle is None:
        return []
    part = bundle[kind]
    contributions = []
    for name, importance in part["importances"].items():
        mean, std = part["feature_means"][name], part["feature_stds"][name] or 1.0
        z = (float(row[name]) - mean) / std
        contributions.append((importance * abs(z), name, float(row[name])))
    contributions.sort(reverse=True)
    return [{"feature": n, "label": FEATURE_LABELS.get(n, n), "value": round(v, 2)}
            for c, n, v in contributions[:limit] if c > 0]


def get_model_info() -> dict | None:
    bundle = load_bundle()
    if bundle is None:
        return None
    return {
        "version": bundle["version"],
        "trained_at": bundle["trained_at"],
        "path": str(MODEL_PATH.name),
        "transactions": {"threshold": bundle["transactions"]["threshold"],
                         "best_params": bundle["transactions"]["best_params"],
                         "n_features": len(bundle["transactions"]["features"])},
        "invoices": {"threshold": bundle["invoices"]["threshold"],
                     "best_params": bundle["invoices"]["best_params"],
                     "n_features": len(bundle["invoices"]["features"])},
    }
