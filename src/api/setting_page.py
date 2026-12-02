"""Unified scheduling concurrency and request interval settings page."""
from .ui_shell import render_workspace_page

_PAGE_CSS = r"""
.settings-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.settings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.setting-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.setting-field label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.setting-field input {
  width: 100%;
  font-variant-numeric: tabular-nums;
}

.setting-help {
  font-size: 12px;
  color: var(--ink-muted);
}

fieldset {
  border: 0;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

@media (max-width: 720px) {
  .settings-grid { grid-template-columns: 1fr; }
}
"""

_HEADER_ACTIONS = r"""
<span id="settingsState" class="meta-pill">未加载</span>
<button id="reloadBtn" type="button" class="secondary">重新加载</button>
"""

_BODY_HTML = r"""
<form id="settingsForm" class="settings-stack">
  <fieldset id="fields" disabled>
    <section class="panel" aria-labelledby="concurrencyHeading">
      <div class="panel-head">
        <div>
          <h2 id="concurrencyHeading" class="panel-title">并发数量</h2>
          <p class="panel-desc">控制队列工作协程总数及单个 1688 账号的最大同时执行数（允许范围：1–32）。</p>
        </div>
        <span class="badge">Workers</span>
      </div>
      <div class="panel-body">
        <div class="settings-grid">
          <div class="setting-field">
            <label for="f_global_worker_count">全局并发 (global_worker_count)</label>
            <input id="f_global_worker_count" name="global_worker_count" type="number" min="1" max="32" step="1" required>
            <span class="setting-help">同时运行的工作器数量，范围 1–32。</span>
          </div>
          <div class="setting-field">
            <label for="f_account_max_concurrency">统一单账号并发 (account_max_concurrency)</label>
            <input id="f_account_max_concurrency" name="account_max_concurrency" type="number" min="1" max="32" step="1" required>
            <span class="setting-help">每个账号允许同时执行的任务上限，范围 1–32。</span>
          </div>
        </div>
      </div>
    </section>

    <section class="panel" aria-labelledby="globalIntervalHeading">
      <div class="panel-head">
        <div>
          <h2 id="globalIntervalHeading" class="panel-title">全局请求间隔（秒）</h2>
          <p class="panel-desc">每次全局请求发出的随机等待区间，须大于 0 且不超过 3600 秒。</p>
        </div>
        <span class="badge">Global Pacing</span>
      </div>
      <div class="panel-body">
        <div class="settings-grid">
          <div class="setting-field">
            <label for="f_request_interval_min_seconds">最小间隔 (min_seconds)</label>
            <input id="f_request_interval_min_seconds" name="request_interval_min_seconds" type="number" min="0" max="3600" step="any" required>
            <span class="setting-help">必须大于 0，且不大于最大间隔。</span>
          </div>
          <div class="setting-field">
            <label for="f_request_interval_max_seconds">最大间隔 (max_seconds)</label>
            <input id="f_request_interval_max_seconds" name="request_interval_max_seconds" type="number" min="0" max="3600" step="any" required>
            <span class="setting-help">必须大于 0，且不超过 3600 秒。</span>
          </div>
        </div>
      </div>
    </section>

    <section class="panel" aria-labelledby="accountIntervalHeading">
      <div class="panel-head">
        <div>
          <h2 id="accountIntervalHeading" class="panel-title">单账号请求间隔（秒）</h2>
          <p class="panel-desc">同一账号连续请求之间的随机冷却区间，须大于 0 且不超过 3600 秒。</p>
        </div>
        <span class="badge">Per-Account Pacing</span>
      </div>
      <div class="panel-body">
        <div class="settings-grid">
          <div class="setting-field">
            <label for="f_account_request_interval_min_seconds">最小间隔 (min_seconds)</label>
            <input id="f_account_request_interval_min_seconds" name="account_request_interval_min_seconds" type="number" min="0" max="3600" step="any" required>
            <span class="setting-help">必须大于 0，且不大于最大间隔。</span>
          </div>
          <div class="setting-field">
            <label for="f_account_request_interval_max_seconds">最大间隔 (max_seconds)</label>
            <input id="f_account_request_interval_max_seconds" name="account_request_interval_max_seconds" type="number" min="0" max="3600" step="any" required>
            <span class="setting-help">必须大于 0，且不超过 3600 秒。</span>
          </div>
        </div>
      </div>
    </section>

    <section class="panel" aria-labelledby="periodicTestHeading">
      <div class="panel-head">
        <div>
          <h2 id="periodicTestHeading" class="panel-title">定期检测商品链接</h2>
          <p class="panel-desc">所有启用定期探测的暂停账号共用此 1688 商品详情链接，每 30 秒自动检测一次是否恢复；留空则暂停探测。</p>
        </div>
        <span class="badge">Periodic Probe</span>
      </div>
      <div class="panel-body">
        <div class="setting-field">
          <label for="f_periodic_test_url">统一检测链接 (periodic_test_url)</label>
          <input id="f_periodic_test_url" name="periodic_test_url" type="url" maxlength="4096" placeholder="https://detail.1688.com/offer/....html">
          <span class="setting-help">标准 1688 商品详情链接，例如 https://detail.1688.com/offer/844536936070.html（留空表示不启用定期检测）。</span>
        </div>
      </div>
    </section>

    <div class="form-actions">
      <button id="resetBtn" type="button" class="secondary">恢复已保存值</button>
      <button id="saveBtn" type="submit">保存设置</button>
    </div>
  </fieldset>
</form>
"""

_PAGE_JS = r"""
const { $, apiFetch, showNotice, setAuthState } = Workspace;
const fields = $('fields');
const inputs = [...document.querySelectorAll('#fields input')];
let lastSaved = null;

function applyValues(data) {
  lastSaved = data;
  inputs.forEach(input => {
    input.value = data[input.name] ?? '';
  });
}

async function loadSettings() {
  $('reloadBtn').disabled = true;
  fields.disabled = true;
  try {
    const data = await apiFetch('/api/v1/settings');
    applyValues(data);
    fields.disabled = false;
    $('settingsState').textContent = '已同步当前配置';
    setAuthState('ready', '凭据有效 · 运行设置已加载');
    showNotice('', 'info');
  } catch (error) {
    if (error.status === 401) setAuthState('error', error.message);
    $('settingsState').textContent = '加载失败';
    showNotice(error.message, 'error');
    throw error;
  } finally {
    $('reloadBtn').disabled = false;
  }
}

$('reloadBtn').onclick = () => {
  loadSettings().catch(() => {});
};

$('resetBtn').onclick = () => {
  if (!lastSaved) return;
  applyValues(lastSaved);
  showNotice('已恢复为当前已保存的配置值', 'info');
};

$('settingsForm').onsubmit = async event => {
  event.preventDefault();
  const values = Object.fromEntries(inputs.map(input => [
    input.name,
    input.type === 'number' ? Number(input.value) : input.value.trim(),
  ]));
  for (const prefix of ['request_interval_', 'account_request_interval_']) {
    if (values[prefix + 'min_seconds'] <= 0 || values[prefix + 'max_seconds'] <= 0) {
      showNotice('请求间隔必须大于 0 秒', 'error');
      return;
    }
    if (values[prefix + 'min_seconds'] > values[prefix + 'max_seconds']) {
      showNotice('最小间隔不能大于最大间隔', 'error');
      return;
    }
  }
  fields.disabled = true;
  $('reloadBtn').disabled = true;
  $('saveBtn').textContent = '正在保存…';
  try {
    const updated = await apiFetch('/api/v1/settings', { method: 'PUT', json: values });
    applyValues(updated);
    $('settingsState').textContent = `已保存（${new Date().toLocaleTimeString('zh-CN', { hour12: false })}）`;
    showNotice('已保存，后续调度和请求将使用新设置', 'success');
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    fields.disabled = false;
    $('reloadBtn').disabled = false;
    $('saveBtn').textContent = '保存设置';
  }
};

loadSettings().catch(() => {});
"""

SETTING_PAGE = render_workspace_page(
    active="setting",
    title="运行设置",
    eyebrow="WORKSPACE / SETTINGS",
    heading="运行设置",
    subtitle="动态调整全局并发、单账号并发与请求防风控节奏，实时持久化生效。",
    body_html=_BODY_HTML,
    page_css=_PAGE_CSS,
    page_js=_PAGE_JS,
    header_actions_html=_HEADER_ACTIONS,
    narrow=True,
)
