# Baseline Anomaly Detection - Evaluation Results

Evaluation set: 3770 rows (1100 attack rows, 2670 held-out normal rows)

## Overall metrics

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| IsolationForest | 0.6613 | 0.5218 | 0.5833 | 0.8417 |
| Autoencoder(MLP) | 0.8994 | 1.0 | 0.9471 | 1.0 |

## Recall by attack type (fraction of that attack's rows flagged as anomalous)

| Model | SPOOFING | DOS | JAMMING |
|---|---|---|---|
| IsolationForest | 0.1867 | 0.7 | 0.56 |
| Autoencoder(MLP) | 1.0 | 1.0 | 1.0 |

## Confusion matrices ([[TN, FP], [FN, TP]])

- **IsolationForest**: [[2376, 294], [526, 574]]
- **Autoencoder(MLP)**: [[2547, 123], [0, 1100]]
