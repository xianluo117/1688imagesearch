"""Unified queue, account environment, and task diagnostics page."""
from .ui_shell import render_workspace_page

_PAGE_CSS = r"""
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 12px;
}

.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 14px 16px;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kpi-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
}

.kpi-value {
  font-size: 24px;
  font-weight: 750;
  line-height: 1.2;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.kpi-sub {
  font-size: 11px;
  color: var(--ink-faint);
  font-variant-numeric: tabular-nums;
}

.kpi-card.queued .kpi-value { color: var(--warning); }
.kpi-card.running .kpi-value { color: var(--accent); }
.kpi-card.succeeded .kpi-value { color: var(--success); }
.kpi-card.failed .kpi-value { color: var(--danger); }

.scheduler-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
}

.scheduler-info {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink-secondary);
}

/* Account cards */
.accounts-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(520px, 1fr));
  gap: 14px;
  padding: 18px 22px 22px;
}

.account-card {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.account-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border);
}

.account-identity {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.account-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
}

.account-row {
  display: grid;
  grid-template-columns: 82px minmax(0, 1fr) auto;
  gap: 8px 10px;
  align-items: center;
}

.account-row-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.account-row input {
  width: 100%;
  min-width: 0;
}

.account-row-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.account-row-status {
  grid-column: 2 / 4;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-muted);
  min-height: 18px;
}

.account-row-status:empty {
  display: none;
}

.status-text.ok { color: var(--success); font-weight: 600; }
.status-text.err { color: var(--danger); font-weight: 600; }

/* Filters & Table */
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 14px 22px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-muted);
}

.filter-bar input[type="search"] {
  flex: 1;
  min-width: 210px;
}

.task-error {
  margin-top: 6px;
  font-size: 12px;
  color: var(--danger);
  max-width: 300px;
  white-space: normal;
  line-height: 1.45;
}

.task-note {
  margin-top: 5px;
  font-size: 11px;
  color: var(--ink-muted);
}

.task-actions {
  margin-top: 6px;
}

.attempts-details {
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.attempts-details summary {
  cursor: pointer;
  color: var(--ink-muted);
}

.attempts-list {
  margin: 6px 0 0;
  padding-left: 16px;
  display: grid;
  gap: 3px;
}

.table-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 22px;
  border-top: 1px solid var(--border);
  background: var(--surface-muted);
}

.pagination {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.page-jump {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-left: 4px;
  font-size: 12px;
  color: var(--ink-muted);
}

.page-jump input {
  width: 68px;
  padding: 5px 8px;
}

@media (max-width: 1180px) {
  .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .accounts-list { grid-template-columns: 1fr; }
}

@media (max-width: 720px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .accounts-list { padding: 14px; }
  .account-row { grid-template-columns: 1fr; }
  .account-row-status { grid-column: 1; }
  .panel-head, .filter-bar, .table-footer { padding-left: 14px; padding-right: 14px; }
}
"""

_BODY_HTML = r"""
<section class="kpi-grid" id="cards" aria-label="队列统计概览">
  <div class="kpi-card"><span class="kpi-label">排队中</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
  <div class="kpi-card"><span class="kpi-label">执行中</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
  <div class="kpi-card"><span class="kpi-label">成功</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
  <div class="kpi-card"><span class="kpi-label">失败</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
  <div class="kpi-card"><span class="kpi-label">已取消</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
  <div class="kpi-card"><span class="kpi-label">队列容量</span><strong class="kpi-value">—</strong><span class="kpi-sub">连接后加载</span></div>
</section>

<div class="scheduler-bar" id="schedulerBar">
  <div class="scheduler-info" id="schedulerInfo">
    <span class="badge">调度器</span>
    <span>等待连接 · 验证访问密钥后加载调度状态</span>
  </div>
  <button id="resumeBtn" type="button" class="sm" hidden>恢复调度</button>
</div>

<section class="panel" aria-labelledby="accountsHeading">
  <div class="panel-head">
    <div>
      <h2 id="accountsHeading" class="panel-title">账号与运行环境 <span id="accountCount" class="badge">0</span></h2>
      <p class="panel-desc">按账号管理备注、代理与单次商品诊断，共用统一的定期检测商品链接（每 5 秒同步最新状态）。</p>
    </div>
    <span class="subtle">正在编辑的输入框不会被自动刷新覆盖</span>
  </div>
  <div class="filter-bar" id="periodicConfigBar">
    <span class="account-row-label">统一定期探测链接</span>
    <span id="periodicGlobalUrl" class="subtle" style="flex:1;min-width:200px;overflow-wrap:anywhere;">等待连接…</span>
    <a href="/setting" class="badge info" style="text-decoration:none;">去运行设置配置</a>
  </div>
  <div id="accounts" class="accounts-list">
    <div class="empty-state">连接后显示已同步账号</div>
  </div>
</section>

<section class="panel" aria-labelledby="tasksHeading">
  <div class="panel-head">
    <div>
      <h2 id="tasksHeading" class="panel-title">任务记录 <span id="taskCount" class="badge">0 条</span></h2>
      <p class="panel-desc">统一查看上传、图搜、SKU 采集任务；支持按类型/状态筛选与批量取消。</p>
    </div>
    <button id="cancelBtn" type="button" class="danger" disabled>取消选中任务</button>
  </div>

  <div class="filter-bar">
    <input id="searchInput" type="search" placeholder="搜索任务 ID 或账号…" aria-label="搜索任务">
    <select id="kindFilter" aria-label="任务类型">
      <option value="">全部类型</option>
      <option value="upload">图片上传</option>
      <option value="product">商品搜索</option>
      <option value="sku">SKU 采集</option>
    </select>
    <select id="statusFilter" aria-label="任务状态">
      <option value="">全部状态</option>
      <option value="queued">排队中</option>
      <option value="running">执行中</option>
      <option value="succeeded">成功</option>
      <option value="failed">失败</option>
      <option value="cancelled">已取消</option>
    </select>
    <select id="pageSizeSelect" aria-label="每页条数">
      <option value="25" selected>每页 25 条</option>
      <option value="50">每页 50 条</option>
      <option value="100">每页 100 条</option>
    </select>
  </div>

  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th style="width:40px;"><input id="selectAll" type="checkbox" aria-label="全选当前可取消任务"></th>
          <th>序号</th>
          <th>类型</th>
          <th>状态与诊断</th>
          <th>任务 ID / 执行账号</th>
          <th>依赖任务</th>
          <th>创建时间 / 开始时间</th>
          <th>取消请求</th>
        </tr>
      </thead>
      <tbody id="tasksBody">
        <tr><td colspan="8" class="empty-state">请输入 SEARCH_API_KEY 后加载任务记录</td></tr>
      </tbody>
    </table>
  </div>

  <div class="table-footer">
    <span id="pageInfo" class="subtle">第 1 / 1 页</span>
    <div class="pagination">
      <button id="firstPage" type="button" class="secondary sm">首页</button>
      <button id="prevPage" type="button" class="secondary sm">上一页</button>
      <button id="nextPage" type="button" class="secondary sm">下一页</button>
      <button id="lastPage" type="button" class="secondary sm">末页</button>
      <span class="page-jump">
        <label for="pageNumber">跳至</label>
        <input id="pageNumber" type="number" min="1" max="1" step="1" value="1">
        <button id="jumpPage" type="button" class="secondary sm">跳转</button>
      </span>
    </div>
  </div>
</section>
"""

_HEADER_ACTIONS = r"""
<span id="updatedAt" class="meta-pill">尚未更新</span>
<button id="autoRefreshBtn" type="button" class="secondary">暂停自动刷新</button>
<button id="refreshBtn" type="button">刷新数据</button>
"""

_PAGE_JS = r"""
const { $, esc, formatTime, apiFetch, showNotice, setAuthState } = Workspace;

const STATUS_LABELS = { queued: '排队中', running: '执行中', succeeded: '成功', failed: '失败', cancelled: '已取消' };
const KIND_LABELS = { upload: '图片上传', product: '商品搜索', sku: 'SKU 采集' };
const SCHEDULER_LABELS = { running: '正常运行', normal: '正常运行', paused: '已暂停', stopped: '已停止', cooldown: '冷却中', stopping: '停止中' };
const REASON_LABELS = { MANUAL: '手动暂停', RISK_CONTROL: '触发风控', LOGIN_REQUIRED: '需要重新登录', COOKIE_INVALID: 'Cookie 失效', MTOP_TOKEN_INVALID: '接口令牌失效' };
const ACCOUNT_LABELS = { normal: '正常', active: '正常', ready: '就绪', paused: '已暂停', cooldown: '冷却中', deleting: '删除中', disabled: '已禁用' };

let taskRows = [];
let pageIndex = 0;
let pageCount = 1;
let pageSize = 25;
let refreshing = false;
let refreshAgain = false;
let automatic = true;
let globalPeriodicUrl = '';
const selected = new Set();
const accountEditors = new Map();

function renderSummary(snapshot) {
  const c = snapshot.counts || {};
  const cards = [
    ['queued', '排队中', c.queued || 0, '等待分配 / 依赖'],
    ['running', '执行中', c.running || 0, `全局并发 ${snapshot.global_workers ?? '-'}`],
    ['succeeded', '成功', c.succeeded || 0, '已完成任务'],
    ['failed', '失败', c.failed || 0, '最终失败'],
    ['cancelled', '已取消', c.cancelled || 0, '人工或上游取消'],
    ['capacity', '队列容量', `${(c.queued || 0) + (c.running || 0)}/${snapshot.capacity ?? '-'}`, `接纳新任务：${snapshot.accepting ? '是' : '否'}`],
  ];
  $('cards').innerHTML = cards.map(([cls, label, val, sub]) => `
    <div class="kpi-card ${cls}">
      <span class="kpi-label">${esc(label)}</span>
      <strong class="kpi-value">${esc(val)}</strong>
      <span class="kpi-sub">${esc(sub)}</span>
    </div>
  `).join('');

  const s = snapshot.scheduler || {};
  const stateCls = s.state === 'normal' || s.state === 'running' ? 'normal' : (s.state === 'paused' ? 'paused' : 'cooldown');
  const stateLabel = SCHEDULER_LABELS[s.state] || s.state || '未知';
  const parts = [`接纳新任务：${snapshot.accepting ? '是' : '否'}`];
  if (s.reason) parts.push(`原因：${s.reason}`);
  if (s.cooldown_remaining > 0) parts.push(`冷却剩余：${Math.ceil(s.cooldown_remaining)} 秒`);

  $('schedulerInfo').innerHTML = `
    <span class="badge ${esc(stateCls)}">调度器：${esc(stateLabel)}</span>
    <span>${esc(parts.join(' · '))}</span>
  `;
  const resumeBtn = $('resumeBtn');
  resumeBtn.hidden = !(s.state === 'paused' || s.state === 'cooldown');
}

function renderTaskStatus(task) {
  const historicalFailure = (task.attempts || []).some(a => a.status === 'failed');
  const succeeded = task.status === 'succeeded';
  const errorText = task.error_code === 'access_restricted' && task.error_message === 'captcha_required'
    ? '触发安全验证，需要完成验证码验证；未获取到商品数据'
    : [task.error_code, task.error_message].filter(Boolean).join(': ');
  const currentError = !succeeded && (task.status === 'failed' || Boolean(errorText));
  const label = succeeded && historicalFailure
    ? '重试后成功'
    : (task.status === 'queued' && !task.account_id
      ? (task.requested_account_id ? '指定账号待执行' : '待分配账号')
      : (STATUS_LABELS[task.status] || task.status));
  const detailLabel = currentError ? '错误详情' : (historicalFailure ? '历史失败详情' : '');

  return `
    <span class="badge ${esc(task.status)}">${esc(label)}</span>
    ${currentError && errorText ? `<div class="task-error">${esc(errorText)}</div>` : ''}
    ${succeeded && historicalFailure ? '<div class="task-note">最终结果成功，历史失败不影响本次结果</div>' : ''}
    ${detailLabel ? `<div class="task-actions"><button type="button" class="secondary sm task-detail-btn" data-id="${esc(task.task_id)}">${esc(detailLabel)}</button></div>` : ''}
  `;
}

function renderAttempts(task) {
  const attempts = task.attempts || [];
  if (!attempts.length) return '';
  const items = attempts.map(a =>
    `<li>第 ${esc(a.attempt)} 次：${esc(a.account_id || '-')} / ${esc(STATUS_LABELS[a.status] || a.status)} / ${esc(a.error_message || a.error_code || '-')}</li>`
  ).join('');
  return `<details class="attempts-details"><summary>执行记录（${attempts.length} 次）</summary><ul class="attempts-list">${items}</ul></details>`;
}

function cancellable(task) {
  return ['queued', 'running'].includes(task.status) && !task.cancel_requested;
}

function syncSelection() {
  const boxes = [...document.querySelectorAll('.task-check:not(:disabled)')];
  const selectAll = $('selectAll');
  selectAll.disabled = !boxes.length;
  selectAll.checked = boxes.length > 0 && boxes.every(box => box.checked);
  selectAll.indeterminate = boxes.some(box => box.checked) && !selectAll.checked;
  const cancelBtn = $('cancelBtn');
  cancelBtn.disabled = !selected.size;
  cancelBtn.textContent = selected.size ? `取消选中任务（${selected.size}）` : '取消选中任务';
}

function renderTasks() {
  const kind = $('kindFilter').value;
  const status = $('statusFilter').value;
  const query = $('searchInput').value.trim().toLowerCase();

  for (const id of [...selected]) {
    if (!taskRows.some(t => t.task_id === id && cancellable(t))) selected.delete(id);
  }

  const filtered = taskRows
    .filter(task =>
      (!kind || task.kind === kind) &&
      (!status || task.status === status) &&
      (!query || `${task.task_id} ${task.account_id || ''} ${task.requested_account_id || ''}`.toLowerCase().includes(query))
    )
    .sort((a, b) => b.created_at - a.created_at || b.seq - a.seq);

  pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  pageIndex = Math.max(0, Math.min(pageIndex, pageCount - 1));
  const rows = filtered.slice(pageIndex * pageSize, (pageIndex + 1) * pageSize);

  $('taskCount').textContent = `${filtered.length} 条`;
  $('pageInfo').textContent = `第 ${pageIndex + 1} / ${pageCount} 页 · 共 ${filtered.length} 条`;
  $('firstPage').disabled = $('prevPage').disabled = pageIndex === 0;
  $('lastPage').disabled = $('nextPage').disabled = pageIndex === pageCount - 1;
  $('pageNumber').max = pageCount;
  if (document.activeElement !== $('pageNumber')) $('pageNumber').value = pageIndex + 1;
  $('pageNumber').disabled = $('jumpPage').disabled = !filtered.length;

  $('tasksBody').innerHTML = rows.length ? rows.map(task => {
    const accountText = task.account_id || (task.requested_account_id ? `请求账号：${task.requested_account_id}（未执行）` : '待分配账号');
    return `
      <tr>
        <td><input class="task-check" type="checkbox" aria-label="选择任务 ${esc(task.task_id)}" value="${esc(task.task_id)}" ${cancellable(task) ? '' : 'disabled'} ${selected.has(task.task_id) ? 'checked' : ''}></td>
        <td class="mono">${esc(task.seq)}</td>
        <td><span class="badge">${esc(KIND_LABELS[task.kind] || task.kind)}</span></td>
        <td>${renderTaskStatus(task)}</td>
        <td>
          <div>
            <button type="button" class="secondary sm mono task-detail-btn" title="${esc(task.task_id)}" data-id="${esc(task.task_id)}">${esc(task.task_id.slice(0, 8))}…</button>
            <span class="subtle" style="margin-left:6px;">${esc(accountText)} · 第 ${esc(task.attempt_count)} 次</span>
          </div>
          ${renderAttempts(task)}
        </td>
        <td class="mono subtle">${task.dependency_id ? esc(task.dependency_id.slice(0, 8)) + '…' : '—'}</td>
        <td>
          <div>${esc(formatTime(task.created_at))}</div>
          <div class="subtle">开始：${esc(formatTime(task.started_at))}</div>
        </td>
        <td>${task.cancel_requested ? '<span class="badge cancelled">已请求</span>' : '<span class="subtle">—</span>'}</td>
      </tr>
    `;
  }).join('') : '<tr><td colspan="8" class="empty-state">暂无匹配任务 · 调整筛选条件或等待新任务入队</td></tr>';

  syncSelection();
}

function setNotePreview(editor, note) {
  const text = note || '';
  editor.notePreview.hidden = !text;
  editor.notePreview.textContent = text.length > 24 ? `${text.slice(0, 24)}…` : text;
  editor.notePreview.title = text;
}

function createAccountEditor(account) {
  const card = document.createElement('article');
  card.className = 'account-card';

  const head = document.createElement('div');
  head.className = 'account-head';

  const identity = document.createElement('div');
  identity.className = 'account-identity';
  const nameEl = document.createElement('span');
  nameEl.className = 'account-name';
  const idBadge = document.createElement('span');
  idBadge.className = 'badge mono';
  const stateBadge = document.createElement('span');
  const reasonEl = document.createElement('span');
  reasonEl.className = 'subtle';
  const notePreview = document.createElement('span');
  notePreview.className = 'badge info';
  notePreview.hidden = true;
  identity.append(nameEl, idBadge, notePreview, stateBadge, reasonEl);

  const removeBtn = document.createElement('button');
  removeBtn.type = 'button';
  removeBtn.className = 'danger-outline sm';
  removeBtn.textContent = '删除账号';
  const pauseBtn = document.createElement('button');
  pauseBtn.type = 'button';
  pauseBtn.className = 'secondary sm';
  pauseBtn.textContent = '暂停账号';
  const headActions = document.createElement('div');
  headActions.className = 'account-row-actions';
  headActions.append(pauseBtn, removeBtn);
  head.append(identity, headActions);

  // Row 0: Note
  const noteRow = document.createElement('div');
  noteRow.className = 'account-row';
  const noteLabel = document.createElement('span');
  noteLabel.className = 'account-row-label';
  noteLabel.textContent = '账号备注';
  const noteInput = document.createElement('input');
  noteInput.placeholder = '例如：主账号 / 采购专用 / 手机号尾号…（最多 500 字）';
  noteInput.maxLength = 500;
  noteInput.setAttribute('aria-label', `${account.display_name} 账号备注`);
  noteInput.autocomplete = 'off';
  const noteActions = document.createElement('div');
  noteActions.className = 'account-row-actions';
  const noteSaveBtn = document.createElement('button');
  noteSaveBtn.type = 'button';
  noteSaveBtn.className = 'sm';
  noteSaveBtn.textContent = '保存备注';
  noteActions.append(noteSaveBtn);
  const noteStatusLine = document.createElement('div');
  noteStatusLine.className = 'account-row-status';
  const noteStatus = document.createElement('span');
  noteStatus.className = 'status-text';
  noteStatus.setAttribute('role', 'status');
  noteStatusLine.append(noteStatus);
  noteRow.append(noteLabel, noteInput, noteActions, noteStatusLine);

  // Row 1: Proxy
  const proxyRow = document.createElement('div');
  proxyRow.className = 'account-row';
  const proxyLabel = document.createElement('span');
  proxyLabel.className = 'account-row-label';
  proxyLabel.textContent = '代理地址';
  const proxyInput = document.createElement('input');
  proxyInput.placeholder = 'http://、socks5:// 或 socks5h://，留空直连';
  proxyInput.setAttribute('aria-label', `${account.display_name} 代理地址`);
  proxyInput.autocomplete = 'off';
  proxyInput.spellcheck = false;
  const proxyActions = document.createElement('div');
  proxyActions.className = 'account-row-actions';
  const proxySaveBtn = document.createElement('button');
  proxySaveBtn.type = 'button';
  proxySaveBtn.className = 'sm';
  proxySaveBtn.textContent = '保存代理';
  const proxyTestBtn = document.createElement('button');
  proxyTestBtn.type = 'button';
  proxyTestBtn.className = 'secondary sm';
  proxyTestBtn.textContent = '测试代理';
  proxyActions.append(proxySaveBtn, proxyTestBtn);
  const proxyStatusLine = document.createElement('div');
  proxyStatusLine.className = 'account-row-status';
  const proxyStatus = document.createElement('span');
  proxyStatus.className = 'status-text';
  const proxyTestStatus = document.createElement('span');
  proxyTestStatus.className = 'status-text';
  proxyTestStatus.setAttribute('role', 'status');
  proxyStatusLine.append(proxyStatus, proxyTestStatus);
  proxyRow.append(proxyLabel, proxyInput, proxyActions, proxyStatusLine);

  // Row 2: Product Test
  const productRow = document.createElement('div');
  productRow.className = 'account-row';
  const productLabel = document.createElement('span');
  productLabel.className = 'account-row-label';
  productLabel.textContent = '单次诊断';
  const productInput = document.createElement('input');
  productInput.placeholder = '输入 1688 商品链接';
  productInput.setAttribute('aria-label', `${account.display_name} 产品测试链接`);
  const productActions = document.createElement('div');
  productActions.className = 'account-row-actions';
  const productBtn = document.createElement('button');
  productBtn.type = 'button';
  productBtn.className = 'sm';
  productBtn.textContent = '产品测试';
  const productDetailsBtn = document.createElement('button');
  productDetailsBtn.type = 'button';
  productDetailsBtn.className = 'secondary sm';
  productDetailsBtn.textContent = '测试详情';
  productDetailsBtn.hidden = true;
  productActions.append(productBtn, productDetailsBtn);
  const productStatusLine = document.createElement('div');
  productStatusLine.className = 'account-row-status';
  const productStatus = document.createElement('span');
  productStatus.className = 'status-text';
  productStatus.setAttribute('role', 'status');
  productStatusLine.append(productStatus);
  productRow.append(productLabel, productInput, productActions, productStatusLine);

  // Row 3: Periodic Test
  const periodicRow = document.createElement('div');
  periodicRow.className = 'account-row';
  const periodicLabel = document.createElement('span');
  periodicLabel.className = 'account-row-label';
  periodicLabel.textContent = '定期探测';
  const periodicStatus = document.createElement('span');
  periodicStatus.className = 'status-text';
  periodicStatus.setAttribute('role', 'status');
  const periodicActions = document.createElement('div');
  periodicActions.className = 'account-row-actions';
  const periodicSaveBtn = document.createElement('button');
  periodicSaveBtn.type = 'button';
  periodicSaveBtn.className = 'sm';
  periodicSaveBtn.textContent = '启用';
  const periodicStopBtn = document.createElement('button');
  periodicStopBtn.type = 'button';
  periodicStopBtn.className = 'secondary sm';
  periodicStopBtn.textContent = '停止';
  periodicActions.append(periodicSaveBtn, periodicStopBtn);
  periodicRow.append(periodicLabel, periodicStatus, periodicActions);

  card.append(head, noteRow, proxyRow, productRow, periodicRow);

  const editor = {
    card, nameEl, idBadge, stateBadge, reasonEl, removeBtn, pauseBtn, pauseBusy: false,
    notePreview, noteInput, noteSaveBtn, noteStatus, noteDirty: false, noteSaving: false,
    proxyInput, proxySaveBtn, proxyTestBtn, proxyStatus, proxyTestStatus,
    productInput, productBtn, productDetailsBtn, productStatus,
    periodicSaveBtn, periodicStopBtn, periodicStatus,
    dirty: false, revision: 0, testing: false, deleting: false,
    productTesting: false, productResult: null,
    periodicSaving: false, periodicEnabled: false, periodicError: '',
  };

  removeBtn.onclick = async () => {
    if (!confirm(`确认删除账号“${account.display_name}”？该账号的登录凭据将被移除。`)) return;
    removeBtn.disabled = true;
    try {
      await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}`, { method: 'DELETE' });
      await refresh();
    } catch (error) {
      showNotice(error.message, 'error');
      removeBtn.disabled = false;
    }
  };

  pauseBtn.onclick = async () => {
    const resume = pauseBtn.dataset.action === 'resume';
    const name = account.display_name || account.account_id;
    if (!confirm(resume
      ? `确认恢复账号“${name}”？恢复后会重新参与任务分配。`
      : `确认暂停账号“${name}”？暂停后不再分配新任务，定期探测不会自动恢复它，直到你手动恢复。`)) return;
    editor.pauseBusy = true;
    pauseBtn.disabled = true;
    try {
      await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}/${resume ? 'resume' : 'pause'}`, { method: 'POST' });
      showNotice(resume ? `账号“${name}”已恢复` : `账号“${name}”已暂停`, 'success');
      await refresh();
    } catch (error) {
      showNotice(error.message, 'error');
    } finally {
      editor.pauseBusy = false;
      pauseBtn.disabled = editor.deleting;
    }
  };

  noteInput.oninput = () => {
    editor.noteDirty = true;
    noteStatus.textContent = '';
    noteStatus.className = 'status-text';
  };

  const saveNote = async () => {
    const value = noteInput.value.trim();
    editor.noteSaving = true;
    noteSaveBtn.disabled = true;
    noteStatus.textContent = '保存中…';
    noteStatus.className = 'status-text';
    try {
      const result = await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}/note`, {
        method: 'PUT', json: { note: value },
      });
      if (noteInput.value.trim() === value) {
        noteInput.value = result.note;
        editor.noteDirty = false;
      }
      setNotePreview(editor, result.note);
      noteStatus.textContent = result.note ? '备注已保存' : '备注已清空';
      noteStatus.className = 'status-text ok';
    } catch (error) {
      noteStatus.textContent = error.message;
      noteStatus.className = 'status-text err';
    } finally {
      editor.noteSaving = false;
      noteSaveBtn.disabled = editor.deleting;
    }
  };
  noteSaveBtn.onclick = saveNote;
  noteInput.onkeydown = event => {
    if (event.key === 'Enter' && !event.isComposing && !noteSaveBtn.disabled) {
      event.preventDefault();
      saveNote();
    }
  };

  proxyInput.oninput = () => {
    editor.dirty = true;
    editor.revision++;
    proxyStatus.textContent = '';
    proxyStatus.className = 'status-text';
    proxyTestStatus.textContent = '';
    proxyTestStatus.className = 'status-text';
  };

  proxySaveBtn.onclick = async () => {
    const value = proxyInput.value.trim();
    proxySaveBtn.disabled = true;
    proxyStatus.textContent = '保存中…';
    proxyStatus.className = 'status-text';
    try {
      const result = await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}/proxy`, {
        method: 'PUT', json: { proxy_url: value },
      });
      if (proxyInput.value.trim() === value) {
        proxyInput.value = result.proxy_url;
        editor.dirty = false;
      }
      proxyStatus.textContent = '代理已保存';
      proxyStatus.className = 'status-text ok';
    } catch (error) {
      proxyStatus.textContent = error.message;
      proxyStatus.className = 'status-text err';
    } finally {
      proxySaveBtn.disabled = editor.deleting;
    }
  };

  proxyTestBtn.onclick = async () => {
    const value = proxyInput.value.trim();
    const revision = editor.revision;
    editor.testing = true;
    proxyTestBtn.disabled = true;
    proxyTestStatus.textContent = value ? '正在测试代理…' : '正在测试直连…';
    proxyTestStatus.className = 'status-text';
    try {
      const result = await apiFetch('/api/v1/proxy-test', {
        method: 'POST', json: { proxy_url: value, account_id: account.account_id },
      });
      if (editor.revision !== revision || proxyInput.value.trim() !== value) return;
      if (result.success) {
        proxyTestStatus.textContent = `${result.mode === 'proxy' ? '代理连通' : '直连成功'} · 出口 IP：${result.ip} · ${result.elapsed_ms} ms`;
        proxyTestStatus.className = 'status-text ok';
      } else {
        proxyTestStatus.textContent = `测试失败 · ${result.elapsed_ms} ms · ${result.error}`;
        proxyTestStatus.className = 'status-text err';
      }
    } catch (error) {
      if (editor.revision === revision && proxyInput.value.trim() === value) {
        proxyTestStatus.textContent = error.message;
        proxyTestStatus.className = 'status-text err';
      }
    } finally {
      editor.testing = false;
      proxyTestBtn.disabled = editor.deleting;
    }
  };

  productDetailsBtn.onclick = () => {
    Workspace.openModal(`产品测试（独立诊断） · ${account.display_name}`, editor.productResult);
  };

  productBtn.onclick = async () => {
    editor.productTesting = true;
    productBtn.disabled = true;
    productDetailsBtn.hidden = true;
    productStatus.textContent = '产品测试中…';
    productStatus.className = 'status-text';
    const started = performance.now();
    try {
      const result = await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}/product-test`, {
        method: 'POST', json: { product_url: productInput.value.trim() },
      });
      editor.productResult = result;
      const elapsed = result.elapsed_ms ?? Math.round(performance.now() - started);
      if (result.success) {
        productStatus.textContent = `测试成功${result.account_recovered ? ' · 账号已恢复正常' : ''} · ${elapsed} ms`;
        productStatus.className = 'status-text ok';
        await refresh(true);
      } else {
        productStatus.textContent = `测试失败 · ${elapsed} ms`;
        productStatus.className = 'status-text err';
      }
    } catch (error) {
      editor.productResult = error.data || { kind: 'account_product_test', account_id: account.account_id, error: { message: error.message } };
      productStatus.textContent = `测试失败 · ${error.message}`;
      productStatus.className = 'status-text err';
    } finally {
      editor.productTesting = false;
      productBtn.disabled = editor.deleting;
      productDetailsBtn.hidden = false;
    }
  };

  const savePeriodic = async enabled => {
    editor.periodicSaving = true;
    editor.periodicError = '';
    periodicSaveBtn.disabled = periodicStopBtn.disabled = true;
    periodicStatus.textContent = '保存中…';
    periodicStatus.className = 'status-text';
    try {
      const result = await apiFetch(`/api/v1/accounts/${encodeURIComponent(account.account_id)}/periodic-test`, {
        method: 'PUT', json: { enabled },
      });
      editor.periodicEnabled = Boolean(result.periodic_test_enabled);
      periodicStatus.textContent = enabled ? '定期测试已启用' : '定期测试已停止';
      periodicStatus.className = enabled ? 'status-text ok' : 'status-text';
    } catch (error) {
      editor.periodicError = error.message;
      periodicStatus.textContent = error.message;
      periodicStatus.className = 'status-text err';
    } finally {
      editor.periodicSaving = false;
      periodicSaveBtn.disabled = editor.deleting || editor.periodicEnabled;
      periodicStopBtn.disabled = editor.deleting || !editor.periodicEnabled;
    }
  };

  periodicSaveBtn.onclick = () => savePeriodic(true);
  periodicStopBtn.onclick = () => savePeriodic(false);

  return editor;
}

function renderAccounts(accounts) {
  $('accountCount').textContent = String(accounts.length);
  const container = $('accounts');
  if (!accounts.length) {
    accountEditors.clear();
    container.innerHTML = '<div class="empty-state">暂无已同步账号 · 请使用 Cookie 同步扩展上传 1688 账号</div>';
    return;
  }
  if (!accountEditors.size) container.replaceChildren();

  const ids = new Set(accounts.map(a => a.account_id));
  for (const [id, editor] of accountEditors) {
    if (!ids.has(id)) {
      editor.card.remove();
      accountEditors.delete(id);
    }
  }

  for (const account of accounts) {
    let editor = accountEditors.get(account.account_id);
    if (!editor) {
      editor = createAccountEditor(account);
      container.append(editor.card);
      accountEditors.set(account.account_id, editor);
    }

    editor.nameEl.textContent = account.display_name || account.account_id;
    editor.idBadge.textContent = account.account_id;
    editor.idBadge.hidden = account.display_name === account.account_id;
    const stateCls = account.enabled === false ? 'disabled' : (account.state || 'normal');
    editor.stateBadge.className = `badge ${stateCls}`;
    editor.stateBadge.textContent = account.enabled === false ? '已禁用' : (ACCOUNT_LABELS[account.state] || account.state);
    editor.reasonEl.textContent = account.reason ? `原因：${REASON_LABELS[account.reason] || account.reason}` : '';

    editor.deleting = account.state === 'deleting';
    editor.removeBtn.disabled = editor.deleting;
    const canResume = account.state === 'paused' || account.state === 'cooldown';
    editor.pauseBtn.dataset.action = canResume ? 'resume' : 'pause';
    editor.pauseBtn.textContent = canResume ? '恢复账号' : '暂停账号';
    editor.pauseBtn.className = canResume ? 'sm' : 'secondary sm';
    if (!editor.pauseBusy) editor.pauseBtn.disabled = editor.deleting;
    editor.removeBtn.textContent = editor.deleting ? '删除中' : '删除账号';

    editor.noteInput.disabled = editor.deleting;
    if (!editor.noteSaving) editor.noteSaveBtn.disabled = editor.deleting;
    if (!editor.noteDirty && !editor.noteSaving) editor.noteInput.value = account.note || '';
    setNotePreview(editor, account.note || '');

    editor.proxyInput.disabled = editor.deleting;
    editor.proxySaveBtn.disabled = editor.deleting;
    editor.proxyTestBtn.disabled = editor.testing || editor.deleting;
    if (!editor.dirty && !editor.proxySaveBtn.disabled && !editor.testing) {
      const proxyVal = account.proxy_url || '';
      if (editor.proxyInput.value !== proxyVal) {
        editor.revision++;
        editor.proxyTestStatus.textContent = '';
      }
      editor.proxyInput.value = proxyVal;
    }

    editor.productInput.disabled = editor.deleting;
    editor.productBtn.disabled = editor.productTesting || editor.deleting;

    if (!editor.periodicSaving) {
      editor.periodicEnabled = Boolean(account.periodic_test_enabled);
      editor.periodicSaveBtn.disabled = editor.deleting || editor.periodicEnabled;
      editor.periodicStopBtn.disabled = editor.deleting || !editor.periodicEnabled;
      if (globalPeriodicUrl) editor.periodicError = '';
      if (editor.periodicError) {
        editor.periodicStatus.textContent = editor.periodicError;
        editor.periodicStatus.className = 'status-text err';
      } else if (!globalPeriodicUrl) {
        editor.periodicStatus.textContent = editor.periodicEnabled
          ? '定期测试已启用 · 等待配置统一检测链接'
          : '定期测试已停止 · 尚未配置统一检测链接';
        editor.periodicStatus.className = editor.periodicEnabled ? 'status-text ok' : 'status-text';
      } else {
        editor.periodicStatus.textContent = editor.periodicEnabled
          ? (account.state === 'paused'
            ? (account.reason === 'MANUAL' ? '定期测试已启用 · 手动暂停中，不自动探测' : '定期测试已启用 · 暂停期间每 30 秒探测')
            : '定期测试已启用 · 等待账号暂停')
          : '定期测试已停止';
        editor.periodicStatus.className = editor.periodicEnabled ? 'status-text ok' : 'status-text';
      }
    }
  }
}

async function refresh(afterProductTest = false) {
  if (refreshing) {
    if (afterProductTest === true) refreshAgain = true;
    return;
  }
  refreshing = true;
  $('refreshBtn').disabled = true;
  try {
    const [summary, tasksPayload, accountsPayload] = await Promise.all([
      apiFetch('/api/v1/queue'),
      apiFetch('/api/v1/queue/tasks?status=all'),
      apiFetch('/api/v1/accounts'),
    ]);
    renderSummary(summary);
    taskRows = tasksPayload.tasks || [];
    renderTasks();
    globalPeriodicUrl = accountsPayload.periodic_test_url || '';
    const globalUrlEl = $('periodicGlobalUrl');
    globalUrlEl.textContent = globalPeriodicUrl || '未配置（请在运行设置中填写 1688 商品详情链接）';
    globalUrlEl.className = globalPeriodicUrl ? 'mono' : 'subtle';
    renderAccounts(accountsPayload.accounts || []);
    $('updatedAt').textContent = `更新于 ${new Date().toLocaleTimeString('zh-CN', { hour12: false })}`;
    setAuthState('ready', '凭据有效 · 每 5 秒自动同步队列与账号状态');
    showNotice('', 'info');
  } catch (error) {
    if (error.status === 401) {
      setAuthState('error', error.message);
    }
    showNotice(error.message, 'error');
    if (afterProductTest === true) throw error;
  } finally {
    refreshing = false;
    $('refreshBtn').disabled = false;
    if (refreshAgain) {
      refreshAgain = false;
      await refresh();
    }
  }
}

$('refreshBtn').onclick = () => refresh();

$('autoRefreshBtn').onclick = () => {
  automatic = !automatic;
  $('autoRefreshBtn').textContent = automatic ? '暂停自动刷新' : '恢复自动刷新';
};

$('resumeBtn').onclick = async () => {
  if (!confirm('确认恢复全局调度器并清除冷却/暂停状态？')) return;
  $('resumeBtn').disabled = true;
  try {
    const snapshot = await apiFetch('/api/v1/queue/resume', { method: 'POST' });
    renderSummary(snapshot);
    showNotice('调度器已恢复正常运行', 'success');
    await refresh();
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    $('resumeBtn').disabled = false;
  }
};

for (const id of ['kindFilter', 'statusFilter']) {
  $(id).onchange = () => { pageIndex = 0; renderTasks(); };
}
$('searchInput').oninput = () => { pageIndex = 0; renderTasks(); };
$('pageSizeSelect').onchange = () => {
  pageSize = Number($('pageSizeSelect').value) || 25;
  pageIndex = 0;
  renderTasks();
};

$('firstPage').onclick = () => { pageIndex = 0; renderTasks(); };
$('prevPage').onclick = () => { pageIndex--; renderTasks(); };
$('nextPage').onclick = () => { pageIndex++; renderTasks(); };
$('lastPage').onclick = () => { pageIndex = pageCount - 1; renderTasks(); };

function jumpToPage() {
  if (!$('pageNumber').value || !$('pageNumber').reportValidity()) return;
  pageIndex = Number($('pageNumber').value) - 1;
  renderTasks();
}
$('jumpPage').onclick = jumpToPage;
$('pageNumber').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); jumpToPage(); } };

$('selectAll').onchange = event => {
  document.querySelectorAll('.task-check:not(:disabled)').forEach(box => {
    box.checked = event.target.checked;
    box.checked ? selected.add(box.value) : selected.delete(box.value);
  });
  syncSelection();
};

$('tasksBody').onchange = event => {
  if (event.target.matches('.task-check')) {
    event.target.checked ? selected.add(event.target.value) : selected.delete(event.target.value);
    syncSelection();
  }
};

$('cancelBtn').onclick = async () => {
  const ids = [...selected];
  if (ids.length > 500) {
    showNotice('每次最多取消 500 个任务，请减少选择。', 'error');
    return;
  }
  if (!ids.length || !confirm(`确认取消选中的 ${ids.length} 个任务？`)) return;
  $('cancelBtn').disabled = true;
  try {
    await apiFetch('/api/v1/queue/cancel', { method: 'POST', json: { task_ids: ids } });
    selected.clear();
    showNotice(`已提交取消请求（${ids.length} 个任务）`, 'success');
    await refresh();
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    syncSelection();
  }
};

$('tasksBody').onclick = async event => {
  const button = event.target.closest('.task-detail-btn');
  if (!button) return;
  try {
    const details = await apiFetch(`/api/v1/queue/tasks/${encodeURIComponent(button.dataset.id)}/details`);
    Workspace.openModal('队列任务详情', details);
  } catch (error) {
    showNotice(error.message, 'error');
  }
};

setInterval(() => {
  if (automatic && !document.hidden) refresh();
}, 5000);

refresh();
"""

QUEUE_PAGE = render_workspace_page(
    active="queue",
    title="任务队列",
    eyebrow="WORKSPACE / QUEUE",
    heading="任务队列",
    subtitle="实时监控调度状态、账号环境与任务执行结果。",
    body_html=_BODY_HTML,
    page_css=_PAGE_CSS,
    page_js=_PAGE_JS,
    header_actions_html=_HEADER_ACTIONS,
)
