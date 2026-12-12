"""Test seti üzerinde değerlendirme (Bölüm 6.5). Tüm çıktılar reports/ altına yazılır.

Kullanım:  python -m ml.evaluate
"""
from __future__ import annotations

import json
import sys
from datetime import datetime

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,  # noqa: E402
                             precision_recall_curve, precision_score, recall_score, roc_auc_score, roc_curve)

from app.config import MODEL_PATH, REPORTS_DIR  # noqa: E402
from app.detection.features import FEATURE_LABELS  # noqa: E402

from .dataset import Dataset, load_datasets  # noqa: E402

FIG_DIR = REPORTS_DIR / "figures"
MODEL_NAMES = {
    "dummy": "Sahte model (hep 'normal')",
    "logistic_regression": "Logistic Regression",
    "random_forest": "Random Forest",
    "isolation_forest": "Isolation Forest",
    "rules": "Kural motoru",
    "hybrid": "Hibrit (kural VEYA RF)",
}
SCENARIO_LABELS = {
    "card_theft_burst": "Çalıntı kartla ani harcama",
    "card_testing": "Kart testi",
    "account_takeover_transfer": "Hesap ele geçirme transferi",
    "duplicate_charge": "Mükerrer çekim",
    "inflated_invoice": "Şişirilmiş fatura",
    "fake_provider_invoice": "Sahte sağlayıcı faturası",
}


def predictions(ds: Dataset, part: dict, train_idx, test_idx) -> dict[str, dict]:
    """Her yöntem için test setinde (tahmin, skor) üretir."""
    X_test = ds.X.iloc[test_idx]
    dummy = DummyClassifier(strategy="most_frequent").fit(ds.X.iloc[train_idx], ds.y[train_idx])
    rf_score = part["rf"].predict_proba(X_test)[:, 1]
    lr_score = part["lr"].predict_proba(X_test)[:, 1]
    if_score = -part["iforest"].score_samples(X_test)  # yüksek = daha anormal
    rule_count = ds.rules[test_idx]
    hybrid_pred = (rule_count > 0) | (rf_score >= part["threshold"])
    # Hibrit skor: kural tetiklendiyse 1, değilse RF olasılığı (ROC eğrisi için)
    hybrid_score = np.where(rule_count > 0, 1.0, rf_score)
    return {
        "dummy": {"pred": dummy.predict(X_test), "score": dummy.predict_proba(X_test)[:, 1]},
        "logistic_regression": {"pred": (lr_score >= 0.5).astype(int), "score": lr_score},
        "random_forest": {"pred": (rf_score >= 0.5).astype(int), "score": rf_score},
        "isolation_forest": {"pred": (part["iforest"].predict(X_test) == -1).astype(int), "score": if_score},
        "rules": {"pred": (rule_count > 0).astype(int), "score": rule_count.astype(float)},
        "hybrid": {"pred": hybrid_pred.astype(int), "score": hybrid_score},
    }


def metric_row(y, pred, score) -> dict:
    single_class_score = len(np.unique(score)) <= 1
    return {
        "accuracy": float(accuracy_score(y, pred)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "roc_auc": 0.5 if single_class_score else float(roc_auc_score(y, score)),
        "pr_auc": float(y.mean()) if single_class_score else float(average_precision_score(y, score)),
        "tp": int(((pred == 1) & (y == 1)).sum()), "fp": int(((pred == 1) & (y == 0)).sum()),
        "fn": int(((pred == 0) & (y == 1)).sum()), "tn": int(((pred == 0) & (y == 0)).sum()),
    }


def plot_curves(y, preds: dict, kind: str, suffix: str) -> None:
    fig, axes = plt.subplots(1, 1, figsize=(6.5, 5.5))
    for name in ["logistic_regression", "random_forest", "isolation_forest", "rules", "hybrid"]:
        fpr, tpr, _ = roc_curve(y, preds[name]["score"])
        auc = roc_auc_score(y, preds[name]["score"])
        axes.plot(fpr, tpr, label=f"{MODEL_NAMES[name]} (AUC={auc:.3f})")
    axes.plot([0, 1], [0, 1], "k--", lw=0.8, label="Rastgele tahmin (AUC=0.5)")
    axes.set(xlabel="Yanlış pozitif oranı (FPR)", ylabel="Doğru pozitif oranı (TPR / Recall)",
             title=f"ROC eğrileri — {kind}")
    axes.legend(loc="lower right", fontsize=8)
    axes.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"roc_curves{suffix}.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(1, 1, figsize=(6.5, 5.5))
    for name in ["logistic_regression", "random_forest", "isolation_forest", "rules", "hybrid"]:
        precision, recall, _ = precision_recall_curve(y, preds[name]["score"])
        ap = average_precision_score(y, preds[name]["score"])
        axes.plot(recall, precision, label=f"{MODEL_NAMES[name]} (AP={ap:.3f})")
    axes.axhline(y.mean(), color="k", ls="--", lw=0.8, label=f"Rastgele (={y.mean():.3f})")
    axes.set(xlabel="Recall", ylabel="Precision", title=f"Precision-Recall eğrileri — {kind}")
    axes.legend(loc="lower left", fontsize=8)
    axes.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"pr_curves{suffix}.png", dpi=130)
    plt.close(fig)


def plot_confusion(y, pred, name: str, suffix: str) -> None:
    cm = confusion_matrix(y, pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(4.2, 3.8))
    ax.imshow(cm, cmap="Blues")
    for (i, j), value in np.ndenumerate(cm):
        ax.text(j, i, f"{value}", ha="center", va="center",
                color="white" if value > cm.max() / 2 else "black", fontsize=12)
    ax.set_xticks([0, 1], ["Normal", "Dolandırıcılık"])
    ax.set_yticks([0, 1], ["Normal", "Dolandırıcılık"])
    ax.set(xlabel="Tahmin", ylabel="Gerçek", title=MODEL_NAMES[name])
    fig.tight_layout()
    fig.savefig(FIG_DIR / f"confusion_matrix_{name}{suffix}.png", dpi=130)
    plt.close(fig)


def plot_feature_importance(part: dict) -> None:
    items = sorted(part["importances"].items(), key=lambda kv: kv[1])[-15:]
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    ax.barh([FEATURE_LABELS.get(k, k) for k, _ in items], [v for _, v in items], color="#12355b")
    ax.set(xlabel="Önem (Gini azalışı)", title="Random Forest — en önemli 15 özellik (işlemler)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "feature_importance.png", dpi=130)
    plt.close(fig)


def plot_threshold(part: dict) -> None:
    curve = pd.DataFrame(part["threshold_curve"])
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.plot(curve.threshold, curve.hybrid_f1, label="Hibrit (kural VEYA RF ≥ eşik)")
    ax.plot(curve.threshold, curve.rf_f1, label="Sadece RF ≥ eşik", ls="--")
    ax.axvline(part["threshold"], color="red", lw=1, label=f"Seçilen eşik = {part['threshold']:.2f}")
    ax.set(xlabel="RF olasılık eşiği", ylabel="F1 (validation, out-of-fold)",
           title="Eşik seçimi (eğitim setinde 5-fold validation)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "threshold_vs_f1.png", dpi=130)
    plt.close(fig)


def plot_distribution(ds: Dataset) -> None:
    data = ds.raw.assign(hour=pd.to_datetime(ds.raw.occurred_at).dt.hour)
    normal, fraud = data[data.is_fraud == 0], data[data.is_fraud == 1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    bins = np.logspace(0, np.log10(data.amount.max() + 1), 40)
    axes[0].hist(normal.amount, bins=bins, alpha=0.6, density=True, label=f"Normal (n={len(normal)})")
    axes[0].hist(fraud.amount, bins=bins, alpha=0.6, density=True, label=f"Dolandırıcılık (n={len(fraud)})")
    axes[0].set(xscale="log", xlabel="Tutar (TL, log ölçek)", ylabel="Yoğunluk", title="Tutar dağılımı")
    axes[0].legend()
    axes[1].hist(normal.hour, bins=range(25), alpha=0.6, density=True, label="Normal")
    axes[1].hist(fraud.hour, bins=range(25), alpha=0.6, density=True, label="Dolandırıcılık")
    axes[1].set(xlabel="Saat", ylabel="Yoğunluk", title="Saat dağılımı")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "data_distribution.png", dpi=130)
    plt.close(fig)


def scenario_table(ds: Dataset, preds: dict, test_idx) -> list[dict]:
    scen = ds.scenario[test_idx]
    rows = []
    for scenario in [s for s in SCENARIO_LABELS if s in set(scen)]:
        mask = scen == scenario
        rows.append({
            "scenario": scenario, "label": SCENARIO_LABELS[scenario], "count": int(mask.sum()),
            **{f"recall_{m}": float(preds[m]["pred"][mask].mean())
               for m in ["rules", "random_forest", "isolation_forest", "hybrid"]},
        })
    normal = scen == "normal"
    rows.append({"scenario": "normal", "label": "Normal (yanlış alarm oranı)", "count": int(normal.sum()),
                 **{f"recall_{m}": float(preds[m]["pred"][normal].mean())
                    for m in ["rules", "random_forest", "isolation_forest", "hybrid"]}})
    return rows


def error_examples(ds: Dataset, part: dict, preds: dict, test_idx, limit: int = 6) -> dict:
    """Hata analizi için: yanlış alarm (FP) ve kaçırılan dolandırıcılık (FN) örnekleri."""
    y = ds.y[test_idx]
    pred, score = preds["hybrid"]["pred"], preds["random_forest"]["score"]
    raw = ds.raw.iloc[test_idx].reset_index(drop=True)
    X = ds.X.iloc[test_idx].reset_index(drop=True)
    codes = [ds.rule_codes[i] for i in test_idx]
    columns = (["occurred_at", "category", "amount", "merchant", "channel", "city", "scenario"]
               if ds.kind == "transactions" else ["issue_date", "invoice_type", "provider", "amount", "scenario"])
    key_features = (["amount_ratio_to_user_median", "is_night", "is_different_city", "is_new_merchant",
                     "tx_count_last_1h", "small_online_count_last_10m", "minutes_since_prev_tx"]
                    if ds.kind == "transactions" else ["amount_ratio_to_provider_median", "is_new_provider"])

    def pick(mask, order):
        idx = np.where(mask)[0]
        idx = idx[np.argsort(order[idx])][:limit]
        return [{**{c: str(raw.loc[i, c]) for c in columns}, "rf_probability": round(float(score[i]), 3),
                 "rules": codes[i], **{f: round(float(X.loc[i, f]), 2) for f in key_features}} for i in idx]

    return {"false_positives": pick((pred == 1) & (y == 0), -score),
            "false_negatives": pick((pred == 0) & (y == 1), score)}


def evaluate_kind(ds: Dataset, part: dict, suffix: str) -> dict:
    train_idx, test_idx = ds.split()
    y = ds.y[test_idx]
    preds = predictions(ds, part, train_idx, test_idx)
    metrics = {name: metric_row(y, p["pred"], p["score"]) for name, p in preds.items()}
    plot_curves(y, preds, "işlemler" if ds.kind == "transactions" else "faturalar", suffix)
    for name in preds:
        plot_confusion(y, preds[name]["pred"], name, suffix)
    return {"metrics": metrics, "scenarios": scenario_table(ds, preds, test_idx),
            "errors": error_examples(ds, part, preds, test_idx),
            "n_test": int(len(test_idx)), "n_test_fraud": int(y.sum()), "threshold": part["threshold"]}


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def write_markdown(results: dict, bundle: dict) -> None:
    lines = ["# Model Değerlendirme Sonuçları", "",
             f"Üretim: `python -m ml.evaluate` · {datetime.now():%Y-%m-%d %H:%M} · model sürümü {bundle['version']} "
             f"(eğitim {bundle['trained_at']}) · veri seed {bundle['data_seed']}", "",
             "Tüm değerler **test seti** (%30, stratified, `random_state=42`) üzerindedir; test seti eğitimde ve "
             "eşik seçiminde hiç kullanılmamıştır.", ""]
    for kind, title in [("transactions", "İşlemler"), ("invoices", "Faturalar")]:
        r = results[kind]
        part = bundle[kind]
        lines += [f"## {title}", "",
                  f"Test seti: {r['n_test']} kayıt, {r['n_test_fraud']} dolandırıcılık "
                  f"(%{r['n_test_fraud'] / r['n_test'] * 100:.2f}). Hibrit eşik: **{r['threshold']:.2f}**. "
                  f"RF parametreleri: `{part['best_params']}`.", "",
                  "| Yöntem | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | TP | FP | FN |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for name, m in r["metrics"].items():
            lines.append(f"| {MODEL_NAMES[name]} | {m['accuracy']:.4f} | {m['precision']:.4f} | {m['recall']:.4f} | "
                         f"{m['f1']:.4f} | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['tp']} | {m['fp']} | {m['fn']} |")
        dummy = r["metrics"]["dummy"]
        lines += ["", f"> **Accuracy neden yanıltıcı?** Her şeye 'normal' diyen sahte model hiçbir dolandırıcılığı "
                      f"yakalamadığı halde accuracy = {dummy['accuracy']:.4f}. Dengesiz veride F1, recall ve PR-AUC "
                      "kullanılmalıdır.", ""]
        cv = part["cv"]
        lines += ["**5-fold cross-validation (eğitim seti):** " + ", ".join(
            f"{MODEL_NAMES[n]} F1 {v['f1']['mean']:.3f} ± {v['f1']['std']:.3f}, ROC-AUC {v['roc_auc']['mean']:.3f}"
            for n, v in cv.items()), ""]
    (REPORTS_DIR / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# Senaryo Bazında Yakalama Oranı (test seti)", "",
             "Her dolandırıcılık senaryosu için o senaryodaki kayıtların yüzde kaçının yakalandığı (recall). "
             "Son satır, normal kayıtlardaki yanlış alarm oranıdır.", ""]
    for kind, title in [("transactions", "İşlemler"), ("invoices", "Faturalar")]:
        lines += [f"## {title}", "", "| Senaryo | Kayıt | Kural motoru | Random Forest | Isolation Forest | Hibrit |",
                  "|---|---|---|---|---|---|"]
        for row in results[kind]["scenarios"]:
            lines.append(f"| {row['label']} | {row['count']} | {_pct(row['recall_rules'])} | "
                         f"{_pct(row['recall_random_forest'])} | {_pct(row['recall_isolation_forest'])} | "
                         f"{_pct(row['recall_hybrid'])} |")
        lines.append("")
    (REPORTS_DIR / "scenario_detection.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# Hata Analizi Örnekleri (hibrit sistem, test seti)", "",
             "Yanlış alarmlar en yüksek RF olasılığına, kaçırılanlar en düşük RF olasılığına göre sıralıdır.", ""]
    for kind, title in [("transactions", "İşlemler"), ("invoices", "Faturalar")]:
        for key, label in [("false_positives", "Yanlış alarmlar (FP)"), ("false_negatives", "Kaçırılanlar (FN)")]:
            examples = results[kind]["errors"][key]
            lines += [f"## {title} — {label}", ""]
            if not examples:
                lines += ["Yok.", ""]
                continue
            headers = list(examples[0].keys())
            lines += ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
            lines += ["| " + " | ".join(str(e[h]) for h in headers) + " |" for e in examples]
            lines.append("")
    (REPORTS_DIR / "error_analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    bundle = joblib.load(MODEL_PATH)
    datasets = load_datasets(seed=bundle["data_seed"])
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    results = {
        "transactions": evaluate_kind(datasets["transactions"], bundle["transactions"], ""),
        "invoices": evaluate_kind(datasets["invoices"], bundle["invoices"], "_invoices"),
    }
    plot_feature_importance(bundle["transactions"])
    plot_threshold(bundle["transactions"])
    plot_distribution(datasets["transactions"])

    tx = datasets["transactions"]
    dataset_info = {
        kind: {"rows": int(len(d.y)), "fraud": int(d.y.sum()), "fraud_rate": float(d.y.mean()),
               "scenarios": pd.Series(d.scenario).value_counts().to_dict(),
               "n_train": bundle[kind]["n_train"], "n_test": bundle[kind]["n_test"]}
        for kind, d in datasets.items()
    }
    dataset_info["transactions"]["users"] = int(tx.raw.user_id.nunique())
    dataset_info["transactions"]["profiles"] = tx.raw.drop_duplicates("user_id").profile.value_counts().to_dict()
    output = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model_version": bundle["version"], "trained_at": bundle["trained_at"],
        "dataset": dataset_info,
        **{kind: {k: v for k, v in r.items() if k != "errors"} for kind, r in results.items()},
        "best_params": {k: bundle[k]["best_params"] for k in ("transactions", "invoices")},
        "cv": {k: bundle[k]["cv"] for k in ("transactions", "invoices")},
    }
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown(results, bundle)

    for kind in ("transactions", "invoices"):
        m = results[kind]["metrics"]
        print(f"[{kind}] hibrit F1={m['hybrid']['f1']:.4f}  RF ROC-AUC={m['random_forest']['roc_auc']:.4f}  "
              f"RF F1={m['random_forest']['f1']:.4f}  kural F1={m['rules']['f1']:.4f}")
    print(f"Çıktılar: {REPORTS_DIR}")


if __name__ == "__main__":
    main()
