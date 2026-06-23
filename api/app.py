"""
app.py — Flask REST API
ATM Fraud Detection & Prevention System

Endpoints:
  GET  /api/dashboard-stats       Dashboard KPI summary
  GET  /api/transactions          Paginated transaction list
  GET  /api/alerts                Fraud alerts log
  GET  /api/metrics               Model performance metrics
  GET  /api/results               Full results JSON (ROC / confusion matrix)
  GET  /api/feature-importance    Feature importance scores
  POST /api/predict               Real-time fraud prediction
  POST /api/train                 Trigger model retraining
  PATCH /api/alerts/<id>          Update alert status
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify
from flask_cors import CORS
from api.database import execute_query
from api import model as ml
from api.preprocessor import transform_single
import random, string
from datetime import datetime

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# ── Helpers ──────────────────────────────────────────────────
def rand_ref():
    return "TXN" + "".join(random.choices(string.digits, k=10))

def jsonify_rows(rows):
    """Convert MySQL dict rows (Decimal/date) to JSON-safe."""
    import decimal
    cleaned = []
    for row in (rows or []):
        c = {}
        for k, v in row.items():
            if isinstance(v, decimal.Decimal):
                c[k] = float(v)
            elif isinstance(v, datetime):
                c[k] = v.strftime("%Y-%m-%d %H:%M:%S")
            else:
                c[k] = v
        cleaned.append(c)
    return cleaned


# ── Dashboard Stats ──────────────────────────────────────────
@app.route("/api/dashboard-stats")
def dashboard_stats():
    total  = execute_query("SELECT COUNT(*) as c FROM transactions", fetchone=True)["c"]
    fraud  = execute_query("SELECT COUNT(*) as c FROM transactions WHERE is_fraud=1", fetchone=True)["c"]
    alerts = execute_query("SELECT COUNT(*) as c FROM fraud_alerts WHERE alert_status='Open'", fetchone=True)["c"]
    blocked = execute_query("SELECT COUNT(*) as c FROM fraud_alerts WHERE action_taken='Blocked'", fetchone=True)["c"]

    # Fraud by type
    by_type = execute_query(
        "SELECT fraud_type, COUNT(*) as count FROM transactions WHERE is_fraud=1 AND fraud_type IS NOT NULL GROUP BY fraud_type",
        fetchall=True
    )

    # Monthly trend (last 6 months)
    trend = execute_query(
        """SELECT DATE_FORMAT(transaction_time,'%Y-%m') as month,
                  COUNT(*) as total,
                  SUM(is_fraud) as fraud
           FROM transactions
           GROUP BY month ORDER BY month DESC LIMIT 12""",
        fetchall=True
    )

    # Best model
    best = execute_query(
        "SELECT algorithm, accuracy, f1_score FROM model_performance ORDER BY f1_score DESC LIMIT 1",
        fetchone=True
    )

    return jsonify({
        "total_transactions": total,
        "fraud_detected":     fraud,
        "open_alerts":        alerts,
        "transactions_blocked": blocked,
        "fraud_rate":         round(fraud / total * 100, 2) if total else 0,
        "fraud_by_type":      by_type,
        "monthly_trend":      list(reversed(trend)) if trend else [],
        "best_model":         best or {},
    })


# ── Transactions ─────────────────────────────────────────────
@app.route("/api/transactions")
def get_transactions():
    page  = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 50))
    fraud_only = request.args.get("fraud_only", "false").lower() == "true"
    offset = (page - 1) * limit

    where = "WHERE is_fraud=1" if fraud_only else ""
    total = execute_query(f"SELECT COUNT(*) as c FROM transactions {where}", fetchone=True)["c"]
    rows  = execute_query(
        f"""SELECT id, transaction_ref, card_number, atm_id, atm_location,
                   transaction_type, amount, transaction_time, hour_of_day,
                   location_risk_score, velocity_flag, is_fraud, fraud_type,
                   transaction_count_1h, amount_deviation
            FROM transactions {where}
            ORDER BY transaction_time DESC
            LIMIT %s OFFSET %s""",
        (limit, offset), fetchall=True
    )
    return jsonify({"total": total, "page": page, "limit": limit, "data": jsonify_rows(rows)})


# ── Alerts ───────────────────────────────────────────────────
@app.route("/api/alerts")
def get_alerts():
    page  = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 50))
    offset = (page - 1) * limit

    total = execute_query("SELECT COUNT(*) as c FROM fraud_alerts", fetchone=True)["c"]
    rows  = execute_query(
        """SELECT fa.id, fa.transaction_ref, fa.model_used, fa.fraud_probability,
                  fa.confidence_level, fa.fraud_type_predicted, fa.action_taken,
                  fa.alert_status, fa.created_at,
                  t.amount, t.atm_location, t.card_number
           FROM fraud_alerts fa
           JOIN transactions t ON t.id = fa.transaction_id
           ORDER BY fa.created_at DESC
           LIMIT %s OFFSET %s""",
        (limit, offset), fetchall=True
    )
    return jsonify({"total": total, "page": page, "limit": limit, "data": jsonify_rows(rows)})


@app.route("/api/alerts/<int:alert_id>", methods=["PATCH"])
def update_alert(alert_id):
    data   = request.json or {}
    status = data.get("alert_status")
    notes  = data.get("notes", "")
    if status not in ("Open", "Reviewed", "Resolved", "False Positive"):
        return jsonify({"error": "Invalid status"}), 400
    execute_query(
        "UPDATE fraud_alerts SET alert_status=%s, notes=%s, reviewed_at=NOW() WHERE id=%s",
        (status, notes, alert_id)
    )
    return jsonify({"success": True})


# ── Model Metrics ─────────────────────────────────────────────
@app.route("/api/metrics")
def get_metrics():
    import decimal
    rows = ml.get_metrics()
    clean = []
    for row in rows:
        c = {}
        for k, v in row.items():
            c[k] = float(v) if isinstance(v, decimal.Decimal) else v
            if isinstance(c[k], datetime):
                c[k] = v.strftime("%Y-%m-%d %H:%M:%S")
        clean.append(c)
    return jsonify(clean)


@app.route("/api/results")
def get_results():
    return jsonify(ml.get_results_json())


@app.route("/api/feature-importance")
def feature_importance():
    return jsonify(ml.get_feature_importance())


# ── Predict ──────────────────────────────────────────────────
@app.route("/api/predict", methods=["POST"])
def predict():
    data      = request.json or {}
    algorithm = data.get("algorithm", "Random Forest")

    required = ["amount", "hour_of_day", "day_of_week", "transaction_type"]
    for f in required:
        if f not in data:
            return jsonify({"error": f"Missing field: {f}"}), 400

    # Defaults
    data.setdefault("is_weekend", int(data.get("day_of_week", 0) >= 5))
    data.setdefault("transaction_count_1h", 1)
    data.setdefault("transaction_count_24h", 1)
    data.setdefault("amount_deviation", 0.0)
    data.setdefault("location_risk_score", 0.1)
    data.setdefault("velocity_flag", 0)
    data.setdefault("card_type", "Debit")

    features = transform_single(data)
    result   = ml.predict(features, algorithm=algorithm)

    # Log to DB if fraud detected
    if result["is_fraud"] or result["probability"] >= 0.20:
        # Insert a transaction record
        tx_ref = rand_ref()
        tx_id = execute_query(
            """INSERT INTO transactions
               (transaction_ref, card_number, card_type, atm_id, atm_location,
                transaction_type, amount, transaction_time, hour_of_day, day_of_week,
                is_weekend, transaction_count_1h, transaction_count_24h,
                amount_deviation, location_risk_score, velocity_flag, is_fraud)
               VALUES (%s,%s,%s,%s,%s,%s,%s,NOW(),%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (tx_ref,
             data.get("card_number", "**** **** **** 0000"),
             data.get("card_type", "Debit"),
             data.get("atm_id", "ATM001"),
             data.get("atm_location", "Unknown"),
             data.get("transaction_type", "Withdrawal"),
             float(data.get("amount", 0)),
             int(data.get("hour_of_day", 12)),
             int(data.get("day_of_week", 0)),
             int(data.get("is_weekend", 0)),
             int(data.get("transaction_count_1h", 1)),
             int(data.get("transaction_count_24h", 1)),
             float(data.get("amount_deviation", 0.0)),
             float(data.get("location_risk_score", 0.1)),
             int(data.get("velocity_flag", 0)),
             int(result["is_fraud"]))
        )

        execute_query(
            """INSERT INTO fraud_alerts
               (transaction_id, transaction_ref, model_used, fraud_probability,
                confidence_level, action_taken)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (tx_id, tx_ref, algorithm, result["probability"],
             result["confidence_level"], result["action"])
        )

    result["algorithm"] = algorithm
    return jsonify(result)


# ── Train ────────────────────────────────────────────────────
@app.route("/api/train", methods=["POST"])
def train():
    try:
        results = ml.train_all()
        summary = {k: {m: v for m, v in v.items() if m != "confusion_matrix"}
                   for k, v in results.items()}
        return jsonify({"success": True, "results": summary})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── Health ────────────────────────────────────────────────────
@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


if __name__ == "__main__":
    print("🛡  ATM Fraud Detection API starting on http://127.0.0.1:5000")
    app.run(debug=True, port=5000, host="0.0.0.0")
