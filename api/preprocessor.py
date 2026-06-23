"""
preprocessor.py — Feature Engineering & Data Preparation
ATM Fraud Detection & Prevention System

Handles:
  - Loading transactional data from MySQL
  - Feature selection & encoding
  - Class imbalance correction via SMOTE
  - Train/Test split
  - StandardScaler normalisation
"""
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from imblearn.over_sampling import SMOTE
import joblib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.database import execute_query

# ── Paths ─────────────────────────────────────────────────────
MODEL_DIR  = os.path.join(os.path.dirname(__file__), "models")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
os.makedirs(MODEL_DIR, exist_ok=True)

# ── Feature columns used for ML ──────────────────────────────
FEATURE_COLS = [
    "amount",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "transaction_count_1h",
    "transaction_count_24h",
    "amount_deviation",
    "location_risk_score",
    "velocity_flag",
    "tx_type_encoded",
    "card_type_encoded",
]

TX_TYPE_MAP   = {"Withdrawal": 0, "Transfer": 1, "Deposit": 2, "Balance Inquiry": 3}
CARD_TYPE_MAP = {"Debit": 0, "Credit": 1}


def load_data() -> pd.DataFrame:
    """Load all transactions from MySQL into a DataFrame."""
    rows = execute_query(
        """SELECT amount, hour_of_day, day_of_week, is_weekend,
                  transaction_count_1h, transaction_count_24h,
                  amount_deviation, location_risk_score, velocity_flag,
                  transaction_type, card_type, is_fraud
           FROM transactions
           ORDER BY id""",
        fetchall=True
    )
    df = pd.DataFrame(rows)
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Encode categorical columns and add derived features."""
    df = df.copy()
    df["tx_type_encoded"]   = df["transaction_type"].map(TX_TYPE_MAP).fillna(3)
    df["card_type_encoded"] = df["card_type"].map(CARD_TYPE_MAP).fillna(0)
    # Normalise amount to log-scale to reduce skew
    df["amount"] = np.log1p(df["amount"].astype(float))
    return df


def prepare(test_size: float = 0.2, random_state: int = 42):
    """
    Full preprocessing pipeline.
    Returns (X_train, X_test, y_train, y_test, feature_names).
    """
    df = load_data()
    df = engineer_features(df)

    X = df[FEATURE_COLS].values.astype(float)
    y = df["is_fraud"].values.astype(int)

    # Train/Test split (stratified to preserve fraud ratio)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y
    )

    # SMOTE oversampling on training set only
    smote = SMOTE(random_state=random_state)
    X_train_res, y_train_res = smote.fit_resample(X_train, y_train)

    # StandardScaler
    scaler = StandardScaler()
    X_train_res = scaler.fit_transform(X_train_res)
    X_test      = scaler.transform(X_test)

    # Persist scaler
    joblib.dump(scaler, SCALER_PATH)

    print(f"  Training set  : {X_train_res.shape[0]:,} samples (after SMOTE)")
    print(f"  Test set      : {X_test.shape[0]:,} samples")
    print(f"  Fraud ratio (test) : {y_test.mean()*100:.1f}%")

    return X_train_res, X_test, y_train_res, y_test, FEATURE_COLS


def transform_single(record: dict) -> np.ndarray:
    """Transform a single transaction dict for real-time prediction."""
    scaler = joblib.load(SCALER_PATH)
    row = [
        np.log1p(float(record.get("amount", 0))),
        int(record.get("hour_of_day", 12)),
        int(record.get("day_of_week", 0)),
        int(record.get("is_weekend", 0)),
        int(record.get("transaction_count_1h", 1)),
        int(record.get("transaction_count_24h", 1)),
        float(record.get("amount_deviation", 0.0)),
        float(record.get("location_risk_score", 0.0)),
        int(record.get("velocity_flag", 0)),
        TX_TYPE_MAP.get(record.get("transaction_type", "Withdrawal"), 0),
        CARD_TYPE_MAP.get(record.get("card_type", "Debit"), 0),
    ]
    return scaler.transform([row])
