"""
model.py — ML Model Training, Evaluation & Inference
ATM Fraud Detection & Prevention System

Algorithms trained (as per Chapter 1 objectives):
  1. Logistic Regression       — Baseline benchmark
  2. Decision Tree             — Interpretable classifier
  3. Random Forest             — Ensemble method (expected top performer)
  4. ANN / MLP Classifier      — Neural network approach

Evaluation metrics: Accuracy, Precision, Recall, F1-score, AUC-ROC
"""
import os
import sys
import json
import joblib
import numpy as np
from datetime import datetime

from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, confusion_matrix
)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.preprocessor import prepare
from api.database import execute_query

MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODEL_DIR, exist_ok=True)

# ── Algorithm definitions ─────────────────────────────────────
ALGORITHMS = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000, class_weight="balanced", random_state=42
    ),
    "Decision Tree": DecisionTreeClassifier(
        max_depth=10, min_samples_split=20, class_weight="balanced", random_state=42
    ),
    "Random Forest": RandomForestClassifier(
        n_estimators=100, max_depth=15, class_weight="balanced",
        n_jobs=-1, random_state=42
    ),
    "ANN (MLP)": MLPClassifier(
        hidden_layer_sizes=(64, 32, 16),
        activation="relu",
        max_iter=300,
        early_stopping=True,
        random_state=42
    ),
}

# ── Training ─────────────────────────────────────────────────
def train_all():
    print("\n🚀  Starting model training pipeline...\n")
    X_train, X_test, y_train, y_test, feature_names = prepare()

    results = {}

    for name, clf in ALGORITHMS.items():
        print(f"  ⚙  Training: {name} ...")
        clf.fit(X_train, y_train)

        y_pred = clf.predict(X_test)
        y_prob = clf.predict_proba(X_test)[:, 1] if hasattr(clf, "predict_proba") else y_pred

        acc   = accuracy_score(y_test, y_pred)
        prec  = precision_score(y_test, y_pred, zero_division=0)
        rec   = recall_score(y_test, y_pred, zero_division=0)
        f1    = f1_score(y_test, y_pred, zero_division=0)
        auc   = roc_auc_score(y_test, y_prob)
        cm    = confusion_matrix(y_test, y_pred).tolist()

        results[name] = {
            "accuracy":  round(acc,  4),
            "precision": round(prec, 4),
            "recall":    round(rec,  4),
            "f1_score":  round(f1,   4),
            "auc_roc":   round(auc,  4),
            "confusion_matrix": cm,
            "train_size": len(X_train),
            "test_size":  len(X_test),
        }

        # Persist model
        safe_name = name.replace(" ", "_").replace("(", "").replace(")", "")
        joblib.dump(clf, os.path.join(MODEL_DIR, f"{safe_name}.pkl"))
        print(f"     ✔  Accuracy={acc:.4f}  Precision={prec:.4f}  Recall={rec:.4f}  F1={f1:.4f}  AUC={auc:.4f}")

        # Feature importance (Random Forest only)
        if hasattr(clf, "feature_importances_"):
            importances = {
                feature_names[i]: round(float(clf.feature_importances_[i]), 4)
                for i in range(len(feature_names))
            }
            with open(os.path.join(MODEL_DIR, "feature_importance.json"), "w") as fp:
                json.dump(importances, fp, indent=2)

        # Store metrics in DB (clear then insert)
        execute_query(
            "DELETE FROM model_performance WHERE algorithm = %s", (name,)
        )
        execute_query(
            """INSERT INTO model_performance
               (algorithm, accuracy, precision_score, recall, f1_score, auc_roc, train_size, test_size)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (name, acc, prec, rec, f1, auc, len(X_train), len(X_test))
        )

    # Save full results JSON for ROC / confusion matrix API
    with open(os.path.join(MODEL_DIR, "results.json"), "w") as fp:
        json.dump(results, fp, indent=2)

    print("\n✅  All models trained and saved to api/models/")
    _print_summary(results)
    return results


def _print_summary(results: dict):
    print("\n" + "─" * 70)
    print(f"{'Algorithm':<22} {'Accuracy':>9} {'Precision':>10} {'Recall':>7} {'F1':>7} {'AUC-ROC':>9}")
    print("─" * 70)
    for name, m in results.items():
        print(f"{name:<22} {m['accuracy']:>9.4f} {m['precision']:>10.4f} {m['recall']:>7.4f} {m['f1_score']:>7.4f} {m['auc_roc']:>9.4f}")
    print("─" * 70)


# ── Inference ────────────────────────────────────────────────
_model_cache = {}

def load_model(algorithm: str = "Random Forest"):
    if algorithm not in _model_cache:
        safe_name = algorithm.replace(" ", "_").replace("(", "").replace(")", "")
        path = os.path.join(MODEL_DIR, f"{safe_name}.pkl")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model not found: {path}. Run train_all() first.")
        _model_cache[algorithm] = joblib.load(path)
    return _model_cache[algorithm]


def predict(features: np.ndarray, algorithm: str = "Random Forest") -> dict:
    """
    Predict fraud for a single preprocessed feature vector.
    Returns: { is_fraud, probability, confidence_level, action }
    """
    clf = load_model(algorithm)
    pred  = int(clf.predict(features)[0])
    prob  = float(clf.predict_proba(features)[0][1]) if hasattr(clf, "predict_proba") else float(pred)

    if prob >= 0.85:
        confidence = "Critical"
        action = "Blocked"
    elif prob >= 0.65:
        confidence = "High"
        action = "Blocked"
    elif prob >= 0.40:
        confidence = "Medium"
        action = "Flagged"
    elif prob >= 0.20:
        confidence = "Low"
        action = "Alerted"
    else:
        confidence = "Low"
        action = "Allowed"

    return {
        "is_fraud":         bool(pred),
        "probability":      round(prob, 4),
        "confidence_level": confidence,
        "action":           action,
    }


def get_metrics() -> list:
    """Load metrics from DB."""
    rows = execute_query(
        "SELECT * FROM model_performance ORDER BY f1_score DESC",
        fetchall=True
    )
    return rows


def get_results_json() -> dict:
    path = os.path.join(MODEL_DIR, "results.json")
    if os.path.exists(path):
        with open(path) as fp:
            return json.load(fp)
    return {}


def get_feature_importance() -> dict:
    path = os.path.join(MODEL_DIR, "feature_importance.json")
    if os.path.exists(path):
        with open(path) as fp:
            return json.load(fp)
    return {}


if __name__ == "__main__":
    train_all()
