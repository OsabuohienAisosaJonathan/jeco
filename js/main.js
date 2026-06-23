/* main.js — Shared UI components & navigation */

// ── Auth guard ────────────────────────────────────────────────
function requireAuth() {
  const user = sessionStorage.getItem('atm_user');
  if (!user) { window.location.href = 'index.html'; return null; }
  return JSON.parse(user);
}

// ── Sidebar HTML ──────────────────────────────────────────────
function buildSidebar(activePage) {
  const user = requireAuth();
  if (!user) return;

  const navItems = [
    { href: 'dashboard.html',     icon: '📊', label: 'Dashboard',       id: 'dashboard' },
    { href: 'transactions.html',  icon: '💳', label: 'Transactions',    id: 'transactions' },
    { href: 'alerts.html',        icon: '🚨', label: 'Fraud Alerts',    id: 'alerts',     badge: true },
    { href: 'analysis.html',      icon: '🧠', label: 'Model Analysis',  id: 'analysis' },
    { href: 'predict.html',       icon: '⚡', label: 'Live Detection',  id: 'predict' },
  ];

  const adminItems = [
    { href: 'index.html', icon: '🔐', label: 'Sign Out', id: 'logout' },
  ];

  const sidebarHTML = `
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-brand">
        <div class="sidebar-brand-icon">🛡️</div>
        <div class="sidebar-brand-text">
          <div class="title">ATM FraudGuard</div>
          <div class="subtitle">Detection System</div>
        </div>
      </div>
      <nav class="sidebar-nav">
        <div class="nav-section-label">Navigation</div>
        ${navItems.map(item => `
          <a href="${item.href}" class="nav-item ${activePage === item.id ? 'active' : ''}" id="nav-${item.id}">
            <span class="nav-item-icon">${item.icon}</span>
            <span>${item.label}</span>
            ${item.badge ? `<span class="nav-badge" id="alert-badge">…</span>` : ''}
          </a>
        `).join('')}

        <div class="nav-section-label" style="margin-top:1rem">Account</div>
        <div class="nav-item" style="cursor:default">
          <span class="nav-item-icon">👤</span>
          <span style="font-size:0.8rem">${user.username} <span style="color:var(--text-muted);font-size:0.7rem">(${user.role})</span></span>
        </div>
        <a href="index.html" class="nav-item" onclick="sessionStorage.clear()">
          <span class="nav-item-icon">🚪</span>
          <span>Sign Out</span>
        </a>
      </nav>
      <div class="sidebar-footer">
        <span class="status-dot"></span>
        API: <span id="api-status">Checking…</span>
      </div>
    </aside>`;

  document.body.insertAdjacentHTML('afterbegin', sidebarHTML);
  checkApiStatus();
  loadAlertBadge();
}

async function checkApiStatus() {
  const el = document.getElementById('api-status');
  if (!el) return;
  try {
    const r = await fetch('http://127.0.0.1:5000/api/health');
    if (r.ok) { el.textContent = 'Connected'; el.style.color = 'var(--accent-green)'; }
    else throw new Error();
  } catch {
    el.textContent = 'Offline'; el.style.color = 'var(--accent-red)';
  }
}

async function loadAlertBadge() {
  try {
    const data = await Api.dashboardStats();
    const badge = document.getElementById('alert-badge');
    if (badge && data.open_alerts > 0) badge.textContent = data.open_alerts;
    else if (badge) badge.style.display = 'none';
  } catch { /* silent */ }
}

// ── Topbar HTML ───────────────────────────────────────────────
function buildTopbar(title, subtitle) {
  const topbarHTML = `
    <div class="app-wrapper">
      <div class="main-content" id="main-content">
        <header class="topbar">
          <div class="topbar-left">
            <div class="topbar-title">${title}</div>
            <div class="topbar-subtitle">${subtitle}</div>
          </div>
          <div class="topbar-right">
            <div class="topbar-search">
              <span>🔍</span>
              <input type="text" placeholder="Search transactions…" id="globalSearch">
            </div>
            <button class="icon-btn" id="refreshBtn" title="Refresh data" onclick="location.reload()">↻</button>
            <div class="avatar" title="Current user">AD</div>
          </div>
        </header>
        <div class="page-body" id="page-body">`;

  // Insert wrapper
  const existing = document.getElementById('app-root');
  if (existing) existing.outerHTML = topbarHTML + existing.innerHTML + '</div></div>';
}

// ── Number counter animation ──────────────────────────────────
function animateCounter(el, target, duration = 1200) {
  const start = 0;
  const startTime = performance.now();
  const isFloat = target % 1 !== 0;
  function step(now) {
    const elapsed = now - startTime;
    const progress = Math.min(elapsed / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    const val = start + (target - start) * eased;
    el.textContent = isFloat ? val.toFixed(2) : Math.round(val).toLocaleString();
    if (progress < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

// ── Skeleton loaders ──────────────────────────────────────────
function showSkeleton(container, rows = 5) {
  container.innerHTML = Array(rows).fill(`
    <tr>
      ${Array(6).fill('<td><div class="skeleton" style="height:14px;width:80%"></div></td>').join('')}
    </tr>`).join('');
}

// ── Generic table builder ─────────────────────────────────────
function buildPagination(total, page, limit, onPage) {
  const totalPages = Math.ceil(total / limit);
  const fnName = typeof onPage === 'function' ? onPage.name : onPage;
  let html = `<div class="pagination">`;
  html += `<button class="page-btn" ${page<=1?'disabled':''} onclick="${fnName}(${page-1})">‹</button>`;
  for (let i = Math.max(1,page-2); i <= Math.min(totalPages, page+2); i++) {
    html += `<button class="page-btn ${i===page?'active':''}" onclick="${fnName}(${i})">${i}</button>`;
  }
  html += `<button class="page-btn" ${page>=totalPages?'disabled':''} onclick="${fnName}(${page+1})">›</button>`;
  html += `<span style="font-size:0.75rem;color:var(--text-muted);margin-left:0.5rem">${total.toLocaleString()} total</span>`;
  html += `</div>`;
  return html;
}
