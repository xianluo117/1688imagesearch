"""Unified DingTalk alert configuration and history console page."""
from .ui_shell import render_workspace_page

_PAGE_CSS = r"""
.console-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1.25fr);
  gap: 20px;
  align-items: start;
}

.field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.field input,
.field textarea {
  width: 100%;
}

.field textarea {
  min-height: 96px;
  resize: vertical;
  line-height: 1.55;
}

.field-hint {
  margin: 8px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.actions-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.divider {
  border: 0;
  border-top: 1px solid var(--border);
  margin: 22px 0;
}

.sub-heading {
  margin: 0 0 12px;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
}

.status-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--surface-muted);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.alert-reason {
  font-weight: 600;
  color: var(--ink);
  word-break: break-word;
}

.alert-meta {
  margin-top: 4px;
  font-size: 12px;
  color: var(--ink-muted);
  white-space: pre-wrap;
  word-break: break-word;
}

.alert-err {
  margin-top: 4px;
  font-size: 12px;
  color: var(--danger);
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 1020px) {
  .console-grid { grid-template-columns: 1fr; }
}

@media (max-width: 640px) {
  .field-grid { grid-template-columns: 1fr; }
}
"""

_HEADER_ACTIONS = r"""
<span id="updatedAt" class="meta-pill">尚未更新</span>
<button id="refreshBtn" type="button" class="secondary">刷新状态</button>
"""

_BODY_HTML = r"""
<div class="console-grid">
  <section class="panel" aria-labelledby="configHeading">
    <div class="panel-head">
      <div>
        <h2 id="configHeading" class="panel-title">钉钉机器人配置</h2>
        <p class="panel-desc">填写机器人凭据并发送测试消息，配置全局失败与账号异常告警。</p>
      </div>
      <span id="configStateBadge" class="badge">未检查</span>
    </div>
    <div class="panel-body">
      <div class="field-grid">
        <div class="field">
          <label for="tokenInput">Webhook access_token</label>
          <input id="tokenInput" type="password" autocomplete="new-password" placeholder="输入机器人 access_token">
        </div>
        <div class="field">
          <label for="secretInput">加签 Secret</label>
          <input id="secretInput" type="password" autocomplete="new-password" placeholder="输入机器人加签 Secret">
        </div>
      </div>
      <p class="field-hint">出于安全考虑，已保存的凭据不会回显；保存成功后输入框会自动清空。</p>
      <div class="actions-row">
        <button id="saveConfigBtn" type="button">保存配置</button>
      </div>

      <hr class="divider">

      <h3 class="sub-heading">发送测试通知</h3>
      <div class="field">
        <label for="testText">测试消息内容</label>
        <textarea id="testText">1688 告警机器人测试消息</textarea>
      </div>
      <p class="field-hint">点击后将向当前已保存的钉钉机器人发送一条真实测试消息。</p>
      <div class="actions-row">
        <button id="sendTestBtn" type="button" class="secondary">发送测试消息</button>
      </div>
    </div>
  </section>

  <section class="panel" aria-labelledby="alertsHeading">
    <div class="panel-head">
      <div>
        <h2 id="alertsHeading" class="panel-title">告警通知记录 <span id="alertCount" class="badge">0 条</span></h2>
        <p class="panel-desc">每 30 秒自动同步最新告警投递状态。</p>
      </div>
    </div>
    <div class="status-banner">
      <div id="statusText" class="subtle" role="status" aria-live="polite">等待验证 · 请先输入 SEARCH_API_KEY</div>
      <span class="subtle">自动刷新：30s</span>
    </div>
    <div class="table-wrap">
      <table aria-label="最近告警记录">
        <thead>
          <tr>
            <th>告警原因与详情</th>
            <th>发送时间</th>
            <th>投递状态</th>
          </tr>
        </thead>
        <tbody id="alertsBody">
          <tr><td colspan="3" class="empty-state">验证访问密钥后，即可查看告警记录</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</div>
"""

_PAGE_JS = r"""
const { $, esc, formatTime, apiFetch, showNotice, setAuthState } = Workspace;

const ALERT_STATUS_LABELS = { sent: '已发送', pending: '待发送', sending: '发送中', failed: '发送失败' };
let loading = false;
let acting = false;

function renderEmpty(text) {
  $('alertsBody').innerHTML = `<tr><td colspan="3" class="empty-state">${esc(text)}</td></tr>`;
}

async function refreshAlerts() {
  if (loading) return false;
  loading = true;
  $('statusText').textContent = '正在更新告警状态…';
  try {
    const payload = await apiFetch('/api/v1/console/alerts');
    const configured = Boolean(payload.configured);
    $('configStateBadge').className = `badge ${configured ? 'ready' : 'pending'}`;
    $('configStateBadge').textContent = configured ? '已配置' : '未配置';
    $('statusText').textContent = configured
      ? '已配置 · 钉钉机器人已就绪'
      : '未配置 · 请先保存钉钉机器人 access_token 与 Secret';

    const alerts = payload.alerts || [];
    $('alertCount').textContent = `${alerts.length} 条`;
    $('alertsBody').innerHTML = alerts.length ? alerts.map(a => {
      const badgeCls = a.status === 'sent' ? 'sent' : (a.status === 'failed' ? 'failed' : 'pending');
      const statusText = ALERT_STATUS_LABELS[a.status] || a.status;
      const ts = a.sent_at || a.created_at;
      const metaParts = [];
      if (a.task_kind || a.task_id) metaParts.push([a.task_kind, a.task_id].filter(Boolean).join(' · '));
      if (a.message) metaParts.push(a.message);
      return `
        <tr>
          <td>
            <div class="alert-reason">${esc(a.reason)}</div>
            ${metaParts.length ? `<div class="alert-meta">${esc(metaParts.join(' — '))}</div>` : ''}
            ${a.error_details ? `<div class="alert-err">${esc(a.error_details)}</div>` : ''}
          </td>
          <td>${esc(formatTime(ts))}</td>
          <td><span class="badge ${esc(badgeCls)}">${esc(statusText)}</span></td>
        </tr>
      `;
    }).join('') : '<tr><td colspan="3" class="empty-state">暂无告警记录，后续通知将在这里展示</td></tr>';

    $('updatedAt').textContent = `更新于 ${new Date().toLocaleTimeString('zh-CN', { hour12: false })}`;
    setAuthState('ready', '凭据有效 · 钉钉告警控制台已连接');
    return true;
  } catch (error) {
    if (error.status === 401) setAuthState('error', error.message);
    $('statusText').textContent = `更新失败 · ${error.message}`;
    if ($('updatedAt').textContent === '尚未更新') renderEmpty('暂时无法读取告警记录，请检查密钥后重试');
    showNotice(error.message, 'error');
    return false;
  } finally {
    loading = false;
  }
}

async function runAction(button, busyText, work) {
  if (acting) return;
  acting = true;
  const orig = button.textContent;
  const buttons = [$('saveConfigBtn'), $('sendTestBtn'), $('refreshBtn')];
  buttons.forEach(b => { b.disabled = true; });
  button.textContent = busyText;
  try {
    await work();
  } catch (error) {
    showNotice(error.message || '操作失败，请稍后重试', 'error');
  } finally {
    buttons.forEach(b => { b.disabled = false; });
    button.textContent = orig;
    acting = false;
  }
}

$('saveConfigBtn').onclick = () => runAction($('saveConfigBtn'), '正在保存…', async () => {
  await apiFetch('/api/v1/console/config', {
    method: 'PUT',
    json: { access_token: $('tokenInput').value, secret: $('secretInput').value },
  });
  $('tokenInput').value = '';
  $('secretInput').value = '';
  showNotice('机器人配置已保存，凭据输入已清空', 'success');
  await refreshAlerts();
});

$('sendTestBtn').onclick = () => runAction($('sendTestBtn'), '正在发送…', async () => {
  await apiFetch('/api/v1/console/test-dingtalk', {
    method: 'POST',
    json: { content: $('testText').value },
  });
  showNotice('测试消息已发送，请到钉钉群查看', 'success');
});

$('refreshBtn').onclick = () => runAction($('refreshBtn'), '正在刷新…', async () => {
  if (await refreshAlerts()) {
    showNotice('告警状态已更新', 'success');
  }
});

setInterval(() => {
  if (!acting && !document.hidden) refreshAlerts();
}, 30000);

refreshAlerts();
"""

CONSOLE_PAGE = render_workspace_page(
    active="console",
    title="告警设置",
    eyebrow="WORKSPACE / ALERTS",
    heading="告警设置",
    subtitle="管理钉钉机器人通知渠道，实时追踪全局故障与账号异常告警。",
    body_html=_BODY_HTML,
    page_css=_PAGE_CSS,
    page_js=_PAGE_JS,
    header_actions_html=_HEADER_ACTIONS,
    narrow=True,
)
