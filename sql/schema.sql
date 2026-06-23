-- ============================================================
-- ATM Fraud Detection & Prevention System
-- Database Schema
-- ============================================================

CREATE DATABASE IF NOT EXISTS atm_fraud_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE atm_fraud_db;

-- ------------------------------------------------------------
-- Users (System Administrators / Analysts)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    username    VARCHAR(100) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,
    role        ENUM('admin', 'analyst') NOT NULL DEFAULT 'analyst',
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Default admin (password: admin123)
INSERT IGNORE INTO users (username, password, role) VALUES
('admin', '$2b$12$KIXtUjR3E.eHOEjgpHnIxOuYE5e4hGxXgaxSu6X3E9hM8N/EJNi36', 'admin'),
('analyst', '$2b$12$KIXtUjR3E.eHOEjgpHnIxOuYE5e4hGxXgaxSu6X3E9hM8N/EJNi36', 'analyst');

-- ------------------------------------------------------------
-- ATM Transactions
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    transaction_ref     VARCHAR(20) NOT NULL UNIQUE,
    card_number         VARCHAR(20) NOT NULL,        -- last 4 digits stored
    card_type           ENUM('Debit','Credit') NOT NULL DEFAULT 'Debit',
    atm_id              VARCHAR(20) NOT NULL,
    atm_location        VARCHAR(100) NOT NULL,
    transaction_type    ENUM('Withdrawal','Balance Inquiry','Transfer','Deposit') NOT NULL,
    amount              DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    transaction_time    DATETIME NOT NULL,
    hour_of_day         TINYINT NOT NULL,            -- 0-23
    day_of_week         TINYINT NOT NULL,            -- 0=Mon, 6=Sun
    is_weekend          TINYINT(1) NOT NULL DEFAULT 0,
    transaction_count_1h INT NOT NULL DEFAULT 1,     -- transactions in last 1 hr
    transaction_count_24h INT NOT NULL DEFAULT 1,    -- transactions in last 24 hrs
    amount_deviation    FLOAT NOT NULL DEFAULT 0.0,  -- deviation from avg amount
    location_risk_score FLOAT NOT NULL DEFAULT 0.0,  -- 0.0 - 1.0
    velocity_flag       TINYINT(1) NOT NULL DEFAULT 0,
    is_fraud            TINYINT(1) NOT NULL DEFAULT 0,
    fraud_type          VARCHAR(50) NULL,             -- Card Skimming / PIN Compromise / etc
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_card       (card_number),
    INDEX idx_atm        (atm_id),
    INDEX idx_time       (transaction_time),
    INDEX idx_fraud      (is_fraud)
);

-- ------------------------------------------------------------
-- Fraud Alerts & Prevention Actions
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fraud_alerts (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    transaction_id      INT NOT NULL,
    transaction_ref     VARCHAR(20) NOT NULL,
    model_used          VARCHAR(50) NOT NULL,
    fraud_probability   FLOAT NOT NULL,
    confidence_level    ENUM('Low','Medium','High','Critical') NOT NULL,
    fraud_type_predicted VARCHAR(50) NULL,
    action_taken        ENUM('Blocked','Flagged','Alerted','Allowed') NOT NULL DEFAULT 'Flagged',
    alert_status        ENUM('Open','Reviewed','Resolved','False Positive') NOT NULL DEFAULT 'Open',
    reviewed_by         VARCHAR(100) NULL,
    reviewed_at         DATETIME NULL,
    notes               TEXT NULL,
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id),
    INDEX idx_status    (alert_status),
    INDEX idx_created   (created_at)
);

-- ------------------------------------------------------------
-- Model Performance Metrics
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS model_performance (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    algorithm   VARCHAR(100) NOT NULL,
    accuracy    FLOAT NOT NULL,
    precision_score  FLOAT NOT NULL,
    recall      FLOAT NOT NULL,
    f1_score    FLOAT NOT NULL,
    auc_roc     FLOAT NOT NULL,
    train_size  INT NOT NULL DEFAULT 0,
    test_size   INT NOT NULL DEFAULT 0,
    trained_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------
-- Audit Logs
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NULL,
    action      VARCHAR(200) NOT NULL,
    entity_type VARCHAR(50) NULL,
    entity_id   INT NULL,
    ip_address  VARCHAR(45) NULL,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user      (user_id),
    INDEX idx_created   (created_at)
);
