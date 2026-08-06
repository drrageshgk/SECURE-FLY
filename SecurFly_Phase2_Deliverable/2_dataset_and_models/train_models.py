"""
Trains and evaluates the two baseline anomaly-detection models from the
Phase 1 report's design-choice comparison (Section 6.2.1): Isolation Forest
vs an Autoencoder. Both are unsupervised - they only see NORMAL telemetry
at training time, then get scored against the full dataset (including
attacks) to see how well reconstruction/isolation error separates attacks
from normal flight.

Deliberately trained ONLY on the five continuous behavioural metrics
(battery_level, signal_strength, packet_loss_rate, gps_deviation,
response_time) - NOT on spoofing_detected/dos_detected/true_label, since
in the real system those flags don't exist yet; producing them is the
model's job.

Autoencoder note: implemented here as a bottleneck MLPRegressor
(scikit-learn) rather than a PyTorch LSTM-Autoencoder. This is a
deliberate scope decision for this sprint - it needs no heavy GPU/torch
install, trains in seconds, and is a fair proxy for a dense (non-temporal)
autoencoder. The LSTM variant proposed in Phase 1 for capturing *sequential*
drift is the natural next iteration once temporal windowing is added to
the data pipeline; see Tool_Justification.md for the trade-off.

Run:
    python train_models.py --data dataset.csv --out-dir models
"""
import argparse
import json
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
)

FEATURES = [
    "battery_level", "signal_strength", "packet_loss_rate",
    "gps_deviation", "response_time",
]


def load_data(path):
    df = pd.read_csv(path)
    df["is_attack"] = (df["true_label"] != "NORMAL").astype(int)
    return df


def evaluate(y_true, scores, y_pred, name):
    return {
        "model": name,
        "precision": round(precision_score(y_true, y_pred, zero_division=0), 4),
        "recall": round(recall_score(y_true, y_pred, zero_division=0), 4),
        "f1": round(f1_score(y_true, y_pred, zero_division=0), 4),
        "roc_auc": round(roc_auc_score(y_true, scores), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),  # [[TN,FP],[FN,TP]]
    }


def per_attack_recall(df, y_pred):
    out = {}
    for label in sorted(df["true_label"].unique()):
        if label == "NORMAL":
            continue
        mask = df["true_label"] == label
        out[label] = round(float(y_pred[mask].mean()), 4)  # fraction of that attack caught
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="dataset.csv")
    parser.add_argument("--out-dir", default="models")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    df = load_data(args.data)

    normal_df = df[df["true_label"] == "NORMAL"]
    train_normal, holdout_normal = train_test_split(
        normal_df, test_size=0.3, random_state=args.seed
    )
    attack_df = df[df["true_label"] != "NORMAL"]
    eval_df = pd.concat([holdout_normal, attack_df]).sample(
        frac=1, random_state=args.seed
    ).reset_index(drop=True)

    scaler = StandardScaler().fit(train_normal[FEATURES])
    X_train = scaler.transform(train_normal[FEATURES])
    X_eval = scaler.transform(eval_df[FEATURES])
    y_eval = eval_df["is_attack"].values

    results = []

    # ---------------- Isolation Forest ----------------
    contamination = max(attack_df.shape[0] / df.shape[0], 0.01)
    iso = IsolationForest(
        n_estimators=200, contamination=contamination, random_state=args.seed
    )
    iso.fit(X_train)
    iso_scores = -iso.decision_function(X_eval)          # higher = more anomalous
    iso_pred = (iso.predict(X_eval) == -1).astype(int)   # -1 = anomaly
    results.append(evaluate(y_eval, iso_scores, iso_pred, "IsolationForest"))
    joblib.dump({"model": iso, "scaler": scaler}, os.path.join(args.out_dir, "isolation_forest.joblib"))

    # ---------------- Autoencoder (bottleneck MLPRegressor) ----------------
    ae = MLPRegressor(
        hidden_layer_sizes=(8, 3, 8), activation="relu",
        max_iter=500, random_state=args.seed,
    )
    ae.fit(X_train, X_train)  # learns to reconstruct normal telemetry
    recon_train = ae.predict(X_train)
    train_err = np.mean((X_train - recon_train) ** 2, axis=1)
    threshold = np.percentile(train_err, 95)  # 95th percentile of normal reconstruction error

    recon_eval = ae.predict(X_eval)
    ae_scores = np.mean((X_eval - recon_eval) ** 2, axis=1)
    ae_pred = (ae_scores > threshold).astype(int)
    results.append(evaluate(y_eval, ae_scores, ae_pred, "Autoencoder(MLP)"))
    joblib.dump(
        {"model": ae, "scaler": scaler, "threshold": threshold},
        os.path.join(args.out_dir, "autoencoder.joblib"),
    )

    # ---------------- Per-attack-type breakdown ----------------
    breakdown = {
        "IsolationForest": per_attack_recall(eval_df, iso_pred),
        "Autoencoder(MLP)": per_attack_recall(eval_df, ae_pred),
    }

    report = {"overall_metrics": results, "per_attack_recall": breakdown,
              "eval_set_size": int(len(eval_df)),
              "eval_set_attack_rows": int(attack_df.shape[0])}

    with open(os.path.join(args.out_dir, "metrics.json"), "w") as f:
        json.dump(report, f, indent=2)

    # ---------------- Human-readable markdown report ----------------
    lines = ["# Baseline Anomaly Detection - Evaluation Results\n",
             f"Evaluation set: {len(eval_df)} rows "
             f"({attack_df.shape[0]} attack rows, {len(holdout_normal)} held-out normal rows)\n",
             "## Overall metrics\n",
             "| Model | Precision | Recall | F1 | ROC-AUC |",
             "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['model']} | {r['precision']} | {r['recall']} | {r['f1']} | {r['roc_auc']} |")

    lines.append("\n## Recall by attack type (fraction of that attack's rows flagged as anomalous)\n")
    lines.append("| Model | SPOOFING | DOS | JAMMING |")
    lines.append("|---|---|---|---|")
    for model_name, per_type in breakdown.items():
        lines.append(
            f"| {model_name} | {per_type.get('SPOOFING', 'n/a')} "
            f"| {per_type.get('DOS', 'n/a')} | {per_type.get('JAMMING', 'n/a')} |"
        )

    lines.append("\n## Confusion matrices ([[TN, FP], [FN, TP]])\n")
    for r in results:
        lines.append(f"- **{r['model']}**: {r['confusion_matrix']}")

    with open(os.path.join(args.out_dir, "metrics_report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
