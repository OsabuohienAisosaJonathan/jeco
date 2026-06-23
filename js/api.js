/* api.js — Flask API client for ATM Fraud Detection System */
const API_BASE = "https://jeco-284w.onrender.com/api";

const Api = {
  async get(path) {
    const res = await fetch(API_BASE + path);
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  },
  async post(path, body) {
    const res = await fetch(API_BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  },
  async patch(path, body) {
    const res = await fetch(API_BASE + path, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  },

  // Convenience methods
  dashboardStats:       () => Api.get("/dashboard-stats"),
  getTransactions:      (page=1, limit=50, fraudOnly=false) =>
    Api.get(`/transactions?page=${page}&limit=${limit}&fraud_only=${fraudOnly}`),
  getAlerts:            (page=1, limit=50) => Api.get(`/alerts?page=${page}&limit=${limit}`),
  getMetrics:           () => Api.get("/metrics"),
  getResults:           () => Api.get("/results"),
  getFeatureImportance: () => Api.get("/feature-importance"),
  predict:              (data) => Api.post("/predict", data),
  trainModels:          () => Api.post("/train", {}),
  updateAlert:          (id, body) => Api.patch(`/alerts/${id}`, body),
  health:               () => Api.get("/health"),
};

// ── Toast notifications ──────────────────────────────────────
function showToast(msg, type = "success", icon = "✓") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icon}</span><span>${msg}</span>`;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = "0"; setTimeout(() => toast.remove(), 300); }, 3500);
}

// ── Formatters ────────────────────────────────────────────────
function fmt(n) {
  if (n === null || n === undefined) return "—";
  return Number(n).toLocaleString("en-NG");
}
function fmtAmt(n) {
  if (n === null || n === undefined) return "—";
  return "₦" + Number(n).toLocaleString("en-NG", { minimumFractionDigits: 2 });
}
function fmtPct(n) {
  return (Number(n) * 100).toFixed(1) + "%";
}
function fmtScore(n) {
  return (Number(n) * 100).toFixed(2) + "%";
}
function timeAgo(dateStr) {
  const d = new Date(dateStr);
  const now = new Date();
  const s = Math.floor((now - d) / 1000);
  if (s < 60) return s + "s ago";
  const m = Math.floor(s / 60);
  if (m < 60) return m + "m ago";
  const h = Math.floor(m / 60);
  if (h < 24) return h + "h ago";
  return Math.floor(h / 24) + "d ago";
}
function riskColor(prob) {
  if (prob >= 0.7) return "var(--accent-red)";
  if (prob >= 0.4) return "var(--accent-amber)";
  if (prob >= 0.2) return "var(--primary)";
  return "var(--accent-green)";
}

// ── Risk bar renderer ─────────────────────────────────────────
function renderRiskBar(prob, showVal = true) {
  const pct = Math.round(prob * 100);
  const col = riskColor(prob);
  return `
    <div class="risk-bar">
      <div class="risk-bar-track">
        <div class="risk-bar-fill" style="width:${pct}%;background:${col}"></div>
      </div>
      ${showVal ? `<span class="risk-val" style="color:${col}">${pct}%</span>` : ""}
    </div>`;
}

// ── Active nav highlighter ────────────────────────────────────
function setActiveNav() {
  const page = window.location.pathname.split("/").pop() || "index.html";
  document.querySelectorAll(".nav-item").forEach(el => {
    const href = el.getAttribute("href") || "";
    el.classList.toggle("active", href.includes(page) || (page === "" && href.includes("dashboard")));
  });
}
document.addEventListener("DOMContentLoaded", setActiveNav);
