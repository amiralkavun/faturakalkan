"""Modelleri eğitir ve en iyisini kaydeder (Bölüm 6.4).

Adımlar (işlemler ve faturalar için ayrı ayrı):
  1. Stratified %70 eğitim / %30 test bölmesi (random_state=42). Test seti burada HİÇ kullanılmaz.
  2. Eğitim setinde 5-fold stratified cross-validation (LR, RF).
  3. Random Forest için küçük GridSearchCV (skor: F1).
  4. Hibrit karar eşiği: eğitim setindeki out-of-fold (validation) olasılıkları üzerinde
     "kural VEYA RF olasılığı ≥ eşik" kararının F1'ini en üst düzeye çıkaran eşik.
  5. Son modeller tüm eğitim setiyle eğitilir ve models/fraud_model.joblib olarak kaydedilir.

Kullanım:  python -m ml.train
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import MODEL_PATH, REPORTS_DIR

from .dataset import RANDOM_STATE, Dataset, load_datasets

MODEL_VERSION = "1.0"
RF_PARAM_GRID = {
    "n_estimators": [100, 200],
    "max_depth": [None, 16],
    "min_samples_leaf": [1, 3],
}
THRESHOLDS = np.round(np.arange(0.05, 0.96, 0.01), 2)


def make_lr():
    return make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000,
                                                              random_state=RANDOM_STATE))


def make_rf(**params):
    return RandomForestClassifier(class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE, **params)


def choose_threshold(y: np.ndarray, proba: np.ndarray, rule_flags: np.ndarray) -> tuple[float, list[dict]]:
    """Validation (out-of-fold) olasılıkları üzerinde hibrit F1'i maksimize eden eşik."""
    curve = []
    for threshold in THRESHOLDS:
        hybrid = (rule_flags > 0) | (proba >= threshold)
        rf_only = proba >= threshold
        curve.append({"threshold": float(threshold), "hybrid_f1": float(f1_score(y, hybrid, zero_division=0)),
                      "rf_f1": float(f1_score(y, rf_only, zero_division=0))})
    best = max(curve, key=lambda c: (c["hybrid_f1"], c["threshold"]))
    return best["threshold"], curve


def train_kind(ds: Dataset, log) -> dict:
    train_idx, test_idx = ds.split()
    X, y, rules = ds.X.iloc[train_idx], ds.y[train_idx], ds.rules[train_idx]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    log(f"\n=== {ds.kind}: eğitim {len(train_idx)} / test {len(test_idx)} satır, "
        f"dolandırıcılık oranı %{y.mean() * 100:.2f}")

    # 1) Cross-validation (eğitim seti içinde)
    cv_results = {}
    for name, estimator in [("logistic_regression", make_lr()), ("random_forest", make_rf(n_estimators=100))]:
        scores = cross_validate(estimator, X, y, cv=cv, scoring=["f1", "roc_auc", "precision", "recall"], n_jobs=1)
        cv_results[name] = {m: {"mean": float(scores[f"test_{m}"].mean()), "std": float(scores[f"test_{m}"].std())}
                            for m in ["f1", "roc_auc", "precision", "recall"]}
        log(f"  CV {name}: F1 {cv_results[name]['f1']['mean']:.3f} ± {cv_results[name]['f1']['std']:.3f}, "
            f"ROC-AUC {cv_results[name]['roc_auc']['mean']:.3f}")

    # 2) GridSearchCV (Random Forest, skor: F1)
    started = time.time()
    grid = GridSearchCV(make_rf(), RF_PARAM_GRID, scoring="f1", cv=cv, n_jobs=1)
    grid.fit(X, y)
    best_params = grid.best_params_
    log(f"  GridSearch en iyi parametreler: {best_params} (CV F1 {grid.best_score_:.3f}, {time.time() - started:.0f} sn)")
    grid_table = [{"params": {k: (v if v is not None else "None") for k, v in p.items()},
                   "mean_f1": float(m), "std_f1": float(s)}
                  for p, m, s in zip(grid.cv_results_["params"], grid.cv_results_["mean_test_score"],
                                     grid.cv_results_["std_test_score"])]

    # 3) Hibrit eşik seçimi: out-of-fold (validation) olasılıklar üzerinde
    oof = cross_val_predict(make_rf(**best_params), X, y, cv=cv, method="predict_proba")[:, 1]
    threshold, curve = choose_threshold(y, oof, rules)
    best_point = next(c for c in curve if c["threshold"] == threshold)
    log(f"  Seçilen eşik: {threshold:.2f} (validation hibrit F1 {best_point['hybrid_f1']:.3f})")

    # 4) Son modeller tüm eğitim setiyle
    rf = make_rf(**best_params).fit(X, y)
    lr = make_lr().fit(X, y)
    iforest = IsolationForest(n_estimators=200, contamination=float(y.mean()), random_state=RANDOM_STATE)
    iforest.fit(X)
    normal = X[y == 0]
    return {
        "features": list(ds.X.columns),
        "rf": rf, "lr": lr, "iforest": iforest,
        "threshold": threshold,
        "best_params": {k: (v if v is not None else "None") for k, v in best_params.items()},
        "grid_best_f1": float(grid.best_score_),
        "grid_table": grid_table,
        "cv": cv_results,
        "threshold_curve": curve,
        "feature_means": normal.mean().to_dict(),
        "feature_stds": normal.std().replace(0, 1).to_dict(),
        "importances": dict(zip(ds.X.columns, rf.feature_importances_.tolist())),
        "n_train": int(len(train_idx)), "n_test": int(len(test_idx)),
        "fraud_rate_train": float(y.mean()),
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    started = time.time()
    datasets = load_datasets(seed=42)
    print(f"Özellikler çıkarıldı ({time.time() - started:.0f} sn).")
    bundle = {"version": MODEL_VERSION, "trained_at": datetime.now().isoformat(timespec="seconds"),
              "data_seed": 42, "random_state": RANDOM_STATE}
    for kind, ds in datasets.items():
        bundle[kind] = train_kind(ds, print)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_PATH, compress=3)
    summary = {kind: {k: v for k, v in bundle[kind].items() if k not in ("rf", "lr", "iforest")}
               for kind in datasets}
    summary.update({k: bundle[k] for k in ("version", "trained_at", "data_seed", "random_state")})
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                                       encoding="utf-8")
    size_mb = MODEL_PATH.stat().st_size / 1024 / 1024
    print(f"\nModel kaydedildi: {MODEL_PATH} ({size_mb:.1f} MB), toplam süre {time.time() - started:.0f} sn")


if __name__ == "__main__":
    main()
