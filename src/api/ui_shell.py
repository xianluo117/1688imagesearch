"""Shared workspace layout, design tokens, and client helpers for console pages."""
from __future__ import annotations

from html import escape

_NAV_ITEMS: tuple[tuple[str, str, str, str], ...] = (
    ("queue", "/queue", "任务队列", "01"),
    ("console", "/console", "告警设置", "02"),
    ("setting", "/setting", "运行设置", "03"),
    ("keys", "/keys", "密钥管理", "04"),
)

_SHARED_CSS = r"""
:root {
  color-scheme: light;
  --bg: #f5f7fb;
  --surface: #ffffff;
  --surface-muted: #f8fafc;
  --surface-hover: #f1f5f9;
  --border: #e2e8f0;
  --border-strong: #cbd5e1;
  --ink: #0f172a;
  --ink-secondary: #475569;
  --ink-muted: #64748b;
  --ink-faint: #94a3b8;
  --accent: #2563eb;
  --accent-hover: #1d4ed8;
  --accent-soft: #eff6ff;
  --accent-border: #bfdbfe;
  --success: #15803d;
  --success-bg: #ecfdf3;
  --success-border: #bbf7d0;
  --warning: #b45309;
  --warning-bg: #fffbeb;
  --warning-border: #fde68a;
  --danger: #dc2626;
  --danger-hover: #b91c1c;
  --danger-bg: #fef2f2;
  --danger-border: #fecaca;
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04);
  --shadow-md: 0 6px 20px rgba(15, 23, 42, 0.06);
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
}

*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}

.app-shell {
  min-height: 100vh;
  display: flex;
}

/* Sidebar */
.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  width: 236px;
  background: var(--surface);
  border-right: 1px solid var(--border);
  padding: 24px 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 24px;
  z-index: 20;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 8px;
  text-decoration: none;
  color: var(--ink);
}

.brand-mark {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  display: grid;
  place-items: center;
  font-weight: 800;
  font-size: 13px;
  letter-spacing: -0.02em;
  flex-shrink: 0;
  box-shadow: 0 4px 10px rgba(37, 99, 235, 0.22);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-title {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--ink);
  line-height: 1.2;
}

.brand-sub {
  font-size: 11px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.nav-section-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-faint);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  padding: 0 12px;
  margin-bottom: 8px;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-link {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 10px;
  color: var(--ink-secondary);
  text-decoration: none;
  font-weight: 600;
  font-size: 14px;
  transition: background 0.14s ease, color 0.14s ease;
}

.nav-link:hover {
  background: var(--surface-hover);
  color: var(--ink);
}

.nav-link[aria-current="page"] {
  background: var(--accent-soft);
  color: var(--accent);
}

.nav-index {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-faint);
}

.nav-link[aria-current="page"] .nav-index {
  color: var(--accent);
}

.sidebar-footer {
  margin-top: auto;
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--surface-muted);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.session-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--ink-faint);
  flex-shrink: 0;
}

.status-dot.connected {
  background: #16a34a;
  box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.16);
}

.status-dot.error {
  background: var(--danger);
  box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.16);
}

.sidebar-hint {
  font-size: 11px;
  color: var(--ink-muted);
  line-height: 1.5;
}

/* Main Content */
.main-wrap {
  flex: 1;
  margin-left: 236px;
  min-width: 0;
  padding: 28px 32px 56px;
}

.container {
  max-width: 1440px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.container.narrow {
  max-width: 1120px;
}

.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.eyebrow {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--accent);
  text-transform: uppercase;
  margin: 0 0 4px;
}

.page-title {
  margin: 0;
  font-size: 26px;
  font-weight: 750;
  letter-spacing: -0.02em;
  color: var(--ink);
  line-height: 1.25;
}

.page-subtitle {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--ink-muted);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 11px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 12px;
  color: var(--ink-secondary);
  font-variant-numeric: tabular-nums;
}

/* Auth Bar */
.auth-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}

.auth-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  flex-wrap: wrap;
}

.auth-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.auth-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: var(--surface-muted);
  color: var(--ink-secondary);
  border: 1px solid var(--border);
}

.auth-badge[data-state="ready"] {
  background: var(--success-bg);
  color: var(--success);
  border-color: var(--success-border);
}

.auth-badge[data-state="error"] {
  background: var(--danger-bg);
  color: var(--danger);
  border-color: var(--danger-border);
}

.auth-note {
  font-size: 12px;
  color: var(--ink-muted);
}

.auth-form {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 16px 14px;
  border-top: 1px solid var(--border);
  padding-top: 12px;
  flex-wrap: wrap;
}

.auth-form[hidden] {
  display: none;
}

.auth-input-wrap {
  position: relative;
  flex: 1;
  min-width: 240px;
  display: flex;
  align-items: center;
}

.auth-input-wrap input {
  width: 100%;
  padding-right: 64px;
  font-family: var(--font-mono);
  font-size: 13px;
}

.toggle-visibility {
  position: absolute;
  right: 6px;
  padding: 4px 8px;
  font-size: 12px;
  background: var(--surface-muted);
  color: var(--ink-secondary);
  border: 1px solid var(--border);
  border-radius: 6px;
}

.toggle-visibility:hover {
  background: var(--surface-hover);
}

/* Panels & Cards */
.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px;
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.panel-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink);
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-desc {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.panel-body {
  padding: 20px 22px;
}

/* Controls */
input, select, textarea, button {
  font-family: inherit;
  font-size: 13px;
  line-height: 1.4;
}

input[type="text"],
input[type="password"],
input[type="search"],
input[type="number"],
input:not([type]),
select,
textarea {
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  padding: 8px 11px;
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}

input:focus, select:focus, textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14);
}

input:disabled, select:disabled, textarea:disabled {
  background: var(--surface-muted);
  color: var(--ink-muted);
  cursor: not-allowed;
}

button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--accent);
  background: var(--accent);
  color: #ffffff;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.14s ease, border-color 0.14s ease, transform 0.06s ease;
}

button:hover:not(:disabled) {
  background: var(--accent-hover);
  border-color: var(--accent-hover);
}

button:active:not(:disabled) {
  transform: translateY(1px);
}

button:focus-visible, a:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

button.secondary {
  background: var(--surface);
  color: var(--ink-secondary);
  border-color: var(--border-strong);
}

button.secondary:hover:not(:disabled) {
  background: var(--surface-hover);
  border-color: var(--border-strong);
  color: var(--ink);
}

button.ghost {
  background: transparent;
  color: var(--ink-secondary);
  border-color: transparent;
  padding: 6px 10px;
}

button.ghost:hover:not(:disabled) {
  background: var(--surface-hover);
  color: var(--ink);
}

button.danger {
  background: var(--danger);
  border-color: var(--danger);
  color: #ffffff;
}

button.danger:hover:not(:disabled) {
  background: var(--danger-hover);
  border-color: var(--danger-hover);
}

button.danger-outline {
  background: var(--surface);
  color: var(--danger);
  border-color: var(--danger-border);
}

button.danger-outline:hover:not(:disabled) {
  background: var(--danger-bg);
  border-color: var(--danger);
}

button.sm {
  padding: 5px 10px;
  font-size: 12px;
  border-radius: 6px;
}

button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Global Notice / Banner */
.notice {
  display: none;
  padding: 11px 14px;
  border-radius: var(--radius-md);
  font-size: 13px;
  line-height: 1.5;
  border: 1px solid var(--border);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.notice.show { display: block; }
.notice.error { background: var(--danger-bg); color: var(--danger); border-color: var(--danger-border); }
.notice.success { background: var(--success-bg); color: var(--success); border-color: var(--success-border); }
.notice.info { background: var(--accent-soft); color: var(--accent); border-color: var(--accent-border); }

/* Component display rules (e.g. .badge inline-flex) must not defeat the hidden attribute. */
[hidden] { display: none !important; }

/* Badges */
.badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.3;
  background: var(--surface-hover);
  color: var(--ink-secondary);
  border: 1px solid var(--border);
  white-space: nowrap;
}

.badge.queued, .badge.cooldown, .badge.pending {
  background: var(--warning-bg);
  color: var(--warning);
  border-color: var(--warning-border);
}

.badge.running, .badge.info {
  background: var(--accent-soft);
  color: var(--accent);
  border-color: var(--accent-border);
}

.badge.succeeded, .badge.normal, .badge.ready, .badge.active, .badge.sent {
  background: var(--success-bg);
  color: var(--success);
  border-color: var(--success-border);
}

.badge.failed, .badge.paused, .badge.deleting {
  background: var(--danger-bg);
  color: var(--danger);
  border-color: var(--danger-border);
}

.badge.cancelled, .badge.disabled {
  background: var(--surface-muted);
  color: var(--ink-muted);
  border-color: var(--border);
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
}

.subtle {
  color: var(--ink-muted);
  font-size: 12px;
}

.empty-state {
  text-align: center;
  padding: 36px 16px;
  color: var(--ink-muted);
  font-size: 13px;
}

/* Tables */
.table-wrap {
  width: 100%;
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

th {
  background: var(--surface-muted);
  color: var(--ink-muted);
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  padding: 11px 14px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}

td {
  padding: 12px 14px;
  border-bottom: 1px solid #eef2f6;
  vertical-align: top;
  font-variant-numeric: tabular-nums;
}

tbody tr:hover {
  background: #fafcff;
}

tbody tr:last-child td {
  border-bottom: 0;
}

/* Modal Dialog */
dialog.ws-dialog {
  width: min(860px, calc(100vw - 24px));
  max-height: calc(100vh - 32px);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 0;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.2);
  background: var(--surface);
  color: var(--ink);
}

dialog.ws-dialog::backdrop {
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(2px);
}

.dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border);
}

.dialog-head h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
}

.dialog-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dialog-body {
  padding: 16px 20px 20px;
  overflow: auto;
  max-height: calc(100vh - 120px);
}

.dialog-pre {
  margin: 0;
  padding: 14px;
  border-radius: var(--radius-sm);
  background: #0f172a;
  color: #e2e8f0;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.55;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 900px) {
  .sidebar {
    position: static;
    width: auto;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding: 14px 16px;
    border-right: 0;
    border-bottom: 1px solid var(--border);
  }
  .nav-section-label, .sidebar-footer { display: none; }
  .nav-list { flex-direction: row; gap: 6px; }
  .nav-link { padding: 8px 12px; }
  .nav-index { display: none; }
  .main-wrap { margin-left: 0; padding: 20px 14px 40px; }
}
"""

_SHARED_JS = r"""
window.Workspace = (() => {
  const $ = id => document.getElementById(id);
  // Remove keys left by the pre-login workspace; new sessions use an HttpOnly cookie.
  try {
    sessionStorage.removeItem('queue-api-key');
    sessionStorage.removeItem('console-api-key');
  } catch {}
  addEventListener('pageshow', event => {
    if (event.persisted) location.reload();
  });

  function esc(value) {
    const span = document.createElement('span');
    span.textContent = value ?? '';
    return span.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function formatTime(ts) {
    if (!ts) return '—';
    return new Date(ts * 1000).toLocaleString('zh-CN', { hour12: false });
  }

  function parseErrorDetail(data, status, statusText) {
    if (!data) return `${statusText || '请求失败'}（HTTP ${status}）`;
    const detail = data.detail;
    if (status === 401) return '登录已失效，请重新登录（HTTP 401）';
    if (typeof detail === 'string') return `${detail}（HTTP ${status}）`;
    if (Array.isArray(detail)) {
      const msg = detail.map(item => item.msg || JSON.stringify(item)).join('；');
      return `${msg || '参数校验失败'}（HTTP ${status}）`;
    }
    if (detail && typeof detail === 'object') {
      return `${detail.message || detail.code || '请求失败'}（HTTP ${status}）`;
    }
    return `${statusText || '请求失败'}（HTTP ${status}）`;
  }

  async function apiFetch(path, options = {}) {
    const headers = { ...(options.headers || {}), 'X-Workspace-Request': '1' };
    if (options.json !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    const response = await fetch(path, {
      method: options.method || 'GET',
      credentials: 'same-origin',
      cache: 'no-store',
      headers,
      body: options.json !== undefined ? JSON.stringify(options.json) : options.body,
    });
    const text = await response.text();
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch { data = null; }
    }
    if (response.status === 401) location.replace(`/login?next=${encodeURIComponent(location.pathname)}`);
    if (!response.ok) {
      const err = new Error(parseErrorDetail(data, response.status, response.statusText));
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function showNotice(text, type = 'info') {
    const el = $('wsNotice');
    if (!el) return;
    if (!text) {
      el.textContent = '';
      el.className = 'notice';
      return;
    }
    el.textContent = text;
    el.className = `notice show ${type}`;
  }

  function setAuthState(state, note) {
    const badge = $('authBadge');
    const dot = $('sidebarDot');
    const sidebarText = $('sidebarAuthText');
    const noteEl = $('authNote');
    if (badge) {
      badge.dataset.state = state;
      badge.textContent = state === 'ready' ? '已连接' : state === 'error' ? '鉴权异常' : '未连接';
    }
    if (dot) {
      dot.className = `status-dot ${state === 'ready' ? 'connected' : state === 'error' ? 'error' : ''}`;
    }
    if (sidebarText) {
      sidebarText.textContent = state === 'ready' ? '会话密钥已就绪' : state === 'error' ? '密钥无效或过期' : '等待输入密钥';
    }
    if (noteEl && note !== undefined) noteEl.textContent = note;
  }

  let activeCopyLabel = '复制 JSON';

  function openModal(title, content, copyLabel = '复制 JSON') {
    const dialog = $('wsDialog');
    if (!dialog) return;
    activeCopyLabel = copyLabel;
    $('wsDialogTitle').textContent = title || '详情';
    $('wsDialogBody').textContent = typeof content === 'string' ? content : JSON.stringify(content, null, 2);
    $('wsCopyBtn').textContent = activeCopyLabel;
    if (!dialog.open) dialog.showModal();
  }

  function initModal() {
    const dialog = $('wsDialog');
    if (!dialog) return;
    $('wsCloseDialogBtn').onclick = () => dialog.close();
    dialog.onclick = e => {
      if (e.target === dialog) dialog.close();
    };
    $('wsCopyBtn').onclick = async () => {
      try {
        await navigator.clipboard.writeText($('wsDialogBody').textContent);
        $('wsCopyBtn').textContent = '已复制';
        setTimeout(() => { $('wsCopyBtn').textContent = activeCopyLabel; }, 1600);
      } catch (err) {
        showNotice(`复制失败：${err.message}`, 'error');
      }
    };
  }

  return { $, esc, formatTime, apiFetch, showNotice, setAuthState, openModal, initModal };
})();
"""


def render_workspace_page(
    *,
    active: str,
    title: str,
    eyebrow: str,
    heading: str,
    subtitle: str,
    body_html: str,
    page_css: str = "",
    page_js: str = "",
    header_actions_html: str = "",
    narrow: bool = False,
) -> str:
    """Render a full HTML workspace page sharing navigation, tokens, and auth helpers."""
    nav_items = []
    for key, href, label, index in _NAV_ITEMS:
        current_attr = ' aria-current="page"' if key == active else ""
        nav_items.append(
            f'<a class="nav-link" href="{href}"{current_attr}>'
            f'<span>{escape(label)}</span><span class="nav-index">{index}</span></a>'
        )
    nav_links = "\n".join(nav_items)
    container_cls = "container narrow" if narrow else "container"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 1688 WORKSPACE</title>
<style>
{_SHARED_CSS}
{page_css}
</style>
</head>
<body>
<div class="app-shell">
  <aside class="sidebar">
    <a class="brand" href="/queue">
      <div class="brand-mark">1688</div>
      <div class="brand-text">
        <span class="brand-title">WORKSPACE</span>
        <span class="brand-sub">采集管理工作台</span>
      </div>
    </a>
    <div>
      <div class="nav-section-label">工作空间</div>
      <nav class="nav-list" aria-label="主导航">
        {nav_links}
      </nav>
    </div>
    <div class="sidebar-footer">
      <div class="session-pill">
        <span id="sidebarDot" class="status-dot connected"></span>
        <span id="sidebarAuthText">已登录</span>
      </div>
      <div class="sidebar-hint">1688 管理员会话</div>
    </div>
  </aside>

  <main class="main-wrap">
    <div class="{container_cls}">
      <header class="page-header">
        <div>
          <p class="eyebrow">{escape(eyebrow)}</p>
          <h1 class="page-title">{escape(heading)}</h1>
          <p class="page-subtitle">{escape(subtitle)}</p>
        </div>
        <div class="header-actions">{header_actions_html}</div>
      </header>

      <section class="auth-card" aria-label="登录状态">
        <div class="auth-bar">
          <div class="auth-summary">
            <span id="authBadge" class="auth-badge" data-state="ready">已登录</span>
            <span id="authNote" class="auth-note">正在加载工作台数据…</span>
          </div>
          <form action="/logout" method="post">
            <button type="submit" class="secondary sm">退出登录</button>
          </form>
        </div>
      </section>

      <div id="wsNotice" class="notice" role="status" aria-live="polite"></div>

      {body_html}
    </div>
  </main>
</div>

<dialog id="wsDialog" class="ws-dialog">
  <div class="dialog-head">
    <h2 id="wsDialogTitle">详情</h2>
    <div class="dialog-actions">
      <button id="wsCopyBtn" type="button" class="secondary sm">复制 JSON</button>
      <button id="wsCloseDialogBtn" type="button" class="sm">关闭</button>
    </div>
  </div>
  <div class="dialog-body">
    <pre id="wsDialogBody" class="dialog-pre"></pre>
  </div>
</dialog>

<script>
{_SHARED_JS}
(() => {{
  Workspace.initModal();
  {page_js}
}})();
</script>
</body>
</html>
"""
