"""
seed_data.py — Synthetic ATM Transaction Dataset Generator
ATM Fraud Detection & Prevention System

Generates 10,000 realistic ATM transactions with authentic fraud patterns:
  - Card Skimming
  - PIN Compromise
  - Velocity Fraud (rapid successive withdrawals)
  - Unauthorised Withdrawal
  - Anomalous Location

Run once: python api/seed_data.py
"""
import random
import string
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.database import execute_many, execute_query

# ── Config ────────────────────────────────────────────────────
TOTAL_RECORDS  = 10_000
FRAUD_RATE     = 0.08          # 8% fraud (realistic imbalance)
START_DATE     = datetime(2024, 1, 1)
END_DATE       = datetime(2025, 6, 30)

ATM_LOCATIONS = [
    ("ATM001", "Lagos Island Branch", 0.1),
    ("ATM002", "Ikeja Shopping Mall", 0.15),
    ("ATM003", "Abuja Central", 0.05),
    ("ATM004", "Port Harcourt GRA", 0.12),
    ("ATM005", "Kano Business Hub", 0.08),
    ("ATM006", "Ibadan University", 0.06),
    ("ATM007", "Lagos Airport", 0.30),      # higher risk
    ("ATM008", "Oshodi Market", 0.35),       # high risk
    ("ATM009", "Victoria Island", 0.07),
    ("ATM010", "Yaba Tech Cluster", 0.09),
]

FRAUD_TYPES = [
    "Card Skimming",
    "PIN Compromise",
    "Velocity Fraud",
    "Unauthorised Withdrawal",
    "Card Trapping",
]

TX_TYPES = ["Withdrawal", "Balance Inquiry", "Transfer", "Deposit"]
TX_WEIGHTS = [0.65, 0.15, 0.15, 0.05]

def rand_ref():
    return "TXN" + "".join(random.choices(string.digits, k=10))

def rand_card():
    return "**** **** **** " + "".join(random.choices(string.digits, k=4))

def rand_date_between(start, end):
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))

def generate_legitimate():
    atm = random.choice(ATM_LOCATIONS)
    dt  = rand_date_between(START_DATE, END_DATE)
    tx_type = random.choices(TX_TYPES, TX_WEIGHTS)[0]
    amount  = round(random.uniform(1_000, 150_000), 2) if tx_type in ("Withdrawal","Transfer","Deposit") else 0.0
    # Normal pattern: business hours, moderate amounts
    hour = dt.hour
    return {
        "transaction_ref":     rand_ref(),
        "card_number":         rand_card(),
        "card_type":           random.choice(["Debit", "Credit"]),
        "atm_id":              atm[0],
        "atm_location":        atm[1],
        "transaction_type":    tx_type,
        "amount":              amount,
        "transaction_time":    dt.strftime("%Y-%m-%d %H:%M:%S"),
        "hour_of_day":         hour,
        "day_of_week":         dt.weekday(),
        "is_weekend":          int(dt.weekday() >= 5),
        "transaction_count_1h":  random.randint(1, 3),
        "transaction_count_24h": random.randint(1, 8),
        "amount_deviation":    round(random.uniform(-0.3, 0.3), 4),
        "location_risk_score": round(atm[2], 4),
        "velocity_flag":       0,
        "is_fraud":            0,
        "fraud_type":          None,
    }

def generate_fraudulent():
    atm = random.choices(ATM_LOCATIONS, weights=[a[2] for a in ATM_LOCATIONS])[0]
    fraud_type = random.choice(FRAUD_TYPES)
    dt  = rand_date_between(START_DATE, END_DATE)

    # Fraud patterns
    if fraud_type == "Velocity Fraud":
        hour = random.choice([0,1,2,3,22,23])   # late night
        tx_count_1h = random.randint(5, 15)
        amount = round(random.uniform(50_000, 300_000), 2)
        velocity_flag = 1
    elif fraud_type == "Card Skimming":
        hour = dt.hour
        tx_count_1h = random.randint(1, 4)
        amount = round(random.uniform(100_000, 500_000), 2)   # large withdrawals
        velocity_flag = random.choice([0, 1])
    elif fraud_type == "PIN Compromise":
        hour = random.choice(list(range(0,6)) + list(range(21,24)))
        tx_count_1h = random.randint(2, 6)
        amount = round(random.uniform(80_000, 400_000), 2)
        velocity_flag = 0
    elif fraud_type == "Card Trapping":
        hour = random.choice([12,13,14,15,16])
        tx_count_1h = random.randint(1, 3)
        amount = 0.0
        velocity_flag = 0
    else:  # Unauthorised Withdrawal
        hour = random.choice([1,2,3,4,5])
        tx_count_1h = random.randint(1, 5)
        amount = round(random.uniform(150_000, 600_000), 2)
        velocity_flag = 1

    return {
        "transaction_ref":     rand_ref(),
        "card_number":         rand_card(),
        "card_type":           random.choice(["Debit", "Credit"]),
        "atm_id":              atm[0],
        "atm_location":        atm[1],
        "transaction_type":    "Withdrawal",
        "amount":              amount,
        "transaction_time":    dt.replace(hour=hour).strftime("%Y-%m-%d %H:%M:%S"),
        "hour_of_day":         hour,
        "day_of_week":         dt.weekday(),
        "is_weekend":          int(dt.weekday() >= 5),
        "transaction_count_1h":  tx_count_1h,
        "transaction_count_24h": tx_count_1h + random.randint(0, 5),
        "amount_deviation":    round(random.uniform(0.5, 3.0), 4),
        "location_risk_score": round(min(atm[2] + random.uniform(0.1, 0.4), 1.0), 4),
        "velocity_flag":       velocity_flag,
        "is_fraud":            1,
        "fraud_type":          fraud_type,
    }

def seed():
    print("🔄  Generating synthetic ATM transaction dataset...")
    random.seed(42)

    n_fraud  = int(TOTAL_RECORDS * FRAUD_RATE)
    n_legit  = TOTAL_RECORDS - n_fraud

    records  = [generate_legitimate() for _ in range(n_legit)]
    records += [generate_fraudulent() for _ in range(n_fraud)]
    random.shuffle(records)

    # Clear existing data
    execute_query("DELETE FROM fraud_alerts")
    execute_query("DELETE FROM transactions")

    sql = """
        INSERT INTO transactions
            (transaction_ref, card_number, card_type, atm_id, atm_location,
             transaction_type, amount, transaction_time, hour_of_day, day_of_week,
             is_weekend, transaction_count_1h, transaction_count_24h,
             amount_deviation, location_risk_score, velocity_flag, is_fraud, fraud_type)
        VALUES
            (%(transaction_ref)s, %(card_number)s, %(card_type)s, %(atm_id)s, %(atm_location)s,
             %(transaction_type)s, %(amount)s, %(transaction_time)s, %(hour_of_day)s, %(day_of_week)s,
             %(is_weekend)s, %(transaction_count_1h)s, %(transaction_count_24h)s,
             %(amount_deviation)s, %(location_risk_score)s, %(velocity_flag)s, %(is_fraud)s, %(fraud_type)s)
    """
    # Insert in batches
    batch_size = 500
    total_inserted = 0
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        conn_import = __import__("api.database", fromlist=["get_connection"]).get_connection()
        try:
            cur = conn_import.cursor()
            cur.executemany(sql, batch)
            conn_import.commit()
            total_inserted += cur.rowcount
            print(f"  ✔  Inserted {total_inserted}/{TOTAL_RECORDS} records...")
        finally:
            cur.close()
            conn_import.close()

    fraud_count = sum(1 for r in records if r["is_fraud"])
    print(f"\n✅  Seeding complete!")
    print(f"   Total records : {TOTAL_RECORDS:,}")
    print(f"   Legitimate    : {TOTAL_RECORDS - fraud_count:,}")
    print(f"   Fraudulent    : {fraud_count:,} ({fraud_count/TOTAL_RECORDS*100:.1f}%)")


if __name__ == "__main__":
    seed()
