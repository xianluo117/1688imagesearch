"""API key overview, verification, and dynamic SKU client key management page."""
from .ui_shell import render_workspace_page

_PAGE_CSS = r"""
.keys-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.master-card {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.master-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.master-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
}

.master-secret-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.secret-pill {
  font-family: var(--font-mono);
  font-size: 13px;
  padding: 4px 10px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--ink);
}

.tools-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.tool-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tool-box label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.tool-row {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.tool-row input,
.tool-row select {
  flex: 1;
  min-width: 150px;
}

.policy-row {
  display: flex;
  align-items: flex-end;
  gap: 14px;
  flex-wrap: wrap;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.create-grid {
  display: grid;
  grid-template-columns: 1.1fr 0.7fr 0.7fr 1.6fr auto;
  gap: 12px;
  align-items: end;
}

.check-field {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-secondary);
  height: 36px;
  cursor: pointer;
}

.reveal-banner {
  margin: 0 22px 16px;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid #86efac;
  background: var(--success-bg);
  color: var(--success);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.reveal-banner[hidden] {
  display: none;
}

.reveal-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.reveal-code {
  font-family: var(--font-mono);
  font-size: 13px;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid #bbf7d0;
  color: var(--ink);
  word-break: break-all;
}

.inline-num {
  width: 82px;
  padding: 5px 8px;
  font-variant-numeric: tabular-nums;
}

.row-actions {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.status-msg {
  font-size: 12px;
  min-height: 18px;
  color: var(--ink-muted);
}

.status-msg.ok { color: var(--success); font-weight: 600; }
.status-msg.err { color: var(--danger); font-weight: 600; }

@media (max-width: 1080px) {
  .create-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 820px) {
  .keys-grid,
  .tools-grid,
  .create-grid { grid-template-columns: 1fr; }
  .reveal-banner { margin-left: 14px; margin-right: 14px; }
}
"""

_HEADER_ACTIONS = r"""
<span id="keysUpdatedAt" class="meta-pill">尚未加载</span>
<button id="refreshKeysBtn" type="button" class="secondary">刷新数据</button>
"""

_BODY_HTML = r"""
<section class="panel" aria-labelledby="masterKeysHeading">
  <div class="panel-head">
    <div>
      <h2 id="masterKeysHeading" class="panel-title">系统主密钥</h2>
      <p class="panel-desc">环境变量注入的主密钥仅以脱敏形式展示，用于保护全局搜索、后台管理与 Cookie 同步。</p>
    </div>
    <span class="badge">Environment</span>
  </div>
  <div class="panel-body">
    <div id="masterCards" class="keys-grid">
      <div class="empty-state">验证访问密钥后查看主密钥信息</div>
    </div>

    <div class="tools-grid">
      <div class="tool-box">
        <label for="verifyUploadInput">核验 Cookie 上传密钥 (COOKIE_UPLOAD_API_KEY)</label>
        <div class="tool-row">
          <input id="verifyUploadInput" type="password" autocomplete="off" placeholder="粘贴扩展中配置的 UPLOAD_KEY 进行比对">
          <button id="verifyUploadBtn" type="button" class="secondary">核验匹配</button>
        </div>
        <div id="verifyUploadResult" class="status-msg" role="status"></div>
      </div>

      <div class="tool-box">
        <label for="generatedKeyBox">安全随机密钥生成器（仅浏览器本地生成）</label>
        <div class="tool-row">
          <select id="genLengthSelect" aria-label="生成长度" style="flex:0 0 110px;">
            <option value="32">32 位</option>
            <option value="40" selected>40 位</option>
            <option value="48">48 位</option>
          </select>
          <input id="generatedKeyBox" type="text" readonly placeholder="点击右侧生成合规 ASCII 密钥">
          <button id="genKeyBtn" type="button" class="secondary">生成</button>
          <button id="copyGenKeyBtn" type="button" class="secondary" disabled>复制</button>
        </div>
        <div class="status-msg">可用于新建 SKU 密钥，或更新服务端 .env 配置。</div>
      </div>
    </div>
  </div>
</section>

<section class="panel" aria-labelledby="defaultPolicyHeading">
  <div class="panel-head">
    <div>
      <h2 id="defaultPolicyHeading" class="panel-title">默认 SKU 调度策略 <span class="badge mono">default</span></h2>
      <p class="panel-desc">使用主搜索密钥（SEARCH_API_KEY）调用 SKU 接口时采用的默认优先级与加权轮询权重。</p>
    </div>
  </div>
  <div class="panel-body">
    <form id="defaultPolicyForm" class="policy-row">
      <div class="field">
        <label for="defaultPriority">优先级 (priority &ge; 0)</label>
        <input id="defaultPriority" type="number" min="0" step="1" value="0" required disabled>
      </div>
      <div class="field">
        <label for="defaultWeight">权重 (weight &ge; 1)</label>
        <input id="defaultWeight" type="number" min="1" step="1" value="1" required disabled>
      </div>
      <button id="saveDefaultPolicyBtn" type="submit" disabled>保存默认策略</button>
    </form>
  </div>
</section>

<section class="panel" aria-labelledby="skuKeysHeading">
  <div class="panel-head">
    <div>
      <h2 id="skuKeysHeading" class="panel-title">
        SKU 专用客户端密钥
        <span id="skuKeyCount" class="badge">0 个</span>
        <span id="skuStorageMode" class="badge">未加载</span>
      </h2>
      <p class="panel-desc">按调用方分发独立密钥，支持优先级抢占（priority 越高越优先）与同优先级加权轮询（weight），保存后立即加密持久化并实时生效。</p>
    </div>
    <button id="resetEnvBtn" type="button" class="secondary sm" hidden>重置为环境变量默认</button>
  </div>

  <div class="panel-body" style="border-bottom:1px solid var(--border); background:var(--surface-muted);">
    <form id="createSkuKeyForm" class="create-grid">
      <div class="field">
        <label for="newKeyName">客户端标识</label>
        <input id="newKeyName" type="text" maxlength="64" placeholder="例如 erp-main" required disabled>
      </div>
      <div class="field">
        <label for="newKeyPriority">优先级</label>
        <input id="newKeyPriority" type="number" min="0" step="1" value="0" required disabled>
      </div>
      <div class="field">
        <label for="newKeyWeight">权重</label>
        <input id="newKeyWeight" type="number" min="1" step="1" value="1" required disabled>
      </div>
      <div class="field">
        <label for="newKeySecret">自定义密钥（留空自动生成 40 位）</label>
        <input id="newKeySecret" type="password" autocomplete="off" placeholder="选填，至少 24 位可见 ASCII 字符" disabled>
      </div>
      <div style="display:flex; align-items:center; gap:10px;">
        <label class="check-field"><input id="newKeyEnabled" type="checkbox" checked disabled> 启用</label>
        <button id="createSkuKeyBtn" type="submit" disabled>新增密钥</button>
      </div>
    </form>
  </div>

  <div id="secretReveal" class="reveal-banner" hidden>
    <div class="reveal-meta">
      <strong id="revealTitle">密钥已生成（仅本次完整显示，请立即复制保存）</strong>
      <code id="revealSecret" class="reveal-code"></code>
    </div>
    <div class="row-actions">
      <button id="copyRevealBtn" type="button" class="sm">复制明文密钥</button>
      <button id="closeRevealBtn" type="button" class="secondary sm">收起</button>
    </div>
  </div>

  <div class="table-wrap">
    <table aria-label="SKU 客户端密钥列表">
      <thead>
        <tr>
          <th>客户端名称</th>
          <th>脱敏密钥</th>
          <th>优先级</th>
          <th>权重</th>
          <th>状态</th>
          <th>更新时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody id="skuKeysBody">
        <tr><td colspan="7" class="empty-state">请输入 SEARCH_API_KEY 后加载密钥列表</td></tr>
      </tbody>
    </table>
  </div>
</section>
"""

_PAGE_JS = r"""
const { $, esc, formatTime, apiFetch, showNotice, setAuthState } = Workspace;

let currentState = null;

function setFormControlsEnabled(enabled) {
  for (const id of [
    'defaultPriority', 'defaultWeight', 'saveDefaultPolicyBtn',
    'newKeyName', 'newKeyPriority', 'newKeyWeight', 'newKeySecret', 'newKeyEnabled', 'createSkuKeyBtn',
  ]) {
    $(id).disabled = !enabled;
  }
}

function showSecretReveal(title, secret) {
  $('revealTitle').textContent = title;
  $('revealSecret').textContent = secret;
  $('secretReveal').hidden = false;
}

function renderMasterKeys(masterKeys) {
  if (!masterKeys || !masterKeys.length) {
    $('masterCards').innerHTML = '<div class="empty-state">未获取到主密钥元数据</div>';
    return;
  }
  $('masterCards').innerHTML = masterKeys.map(item => `
    <article class="master-card">
      <div class="master-head">
        <span class="master-title">${esc(item.name)}</span>
        <span class="badge mono">${esc(item.env_var)}</span>
      </div>
      <div class="master-secret-row">
        <code class="secret-pill">${esc(item.masked_key)}</code>
        <span class="badge">${esc(item.length)} 字符</span>
        <span class="badge">${esc(item.source === 'env' ? '环境变量' : item.source)}</span>
      </div>
      <div class="subtle">${esc(item.scope)}</div>
    </article>
  `).join('');
}

function renderSkuKeys(data) {
  currentState = data;
  const def = data.default_sku_policy || { priority: 0, weight: 1 };
  $('defaultPriority').value = def.priority;
  $('defaultWeight').value = def.weight;

  const list = data.sku_keys || [];
  $('skuKeyCount').textContent = `${list.length} 个`;
  $('skuStorageMode').className = `badge ${data.persisted_in_db ? 'ready' : ''}`;
  $('skuStorageMode').textContent = data.persisted_in_db ? '数据库加密托管' : '环境变量初始配置';
  $('resetEnvBtn').hidden = !data.persisted_in_db;

  if (!list.length) {
    $('skuKeysBody').innerHTML = '<tr><td colspan="7" class="empty-state">暂无 SKU 专用密钥 · 可在上方表单新增</td></tr>';
    return;
  }

  $('skuKeysBody').innerHTML = list.map(item => `
    <tr data-name="${esc(item.name)}">
      <td>
        <strong class="mono">${esc(item.name)}</strong>
        <span class="badge" style="margin-left:6px;">${esc(item.source === 'env' ? '环境变量' : '托管')}</span>
      </td>
      <td>
        <code class="secret-pill">${esc(item.masked_key)}</code>
        <span class="subtle" style="margin-left:6px;">${esc(item.length)} 位</span>
      </td>
      <td><input class="inline-num row-priority" type="number" min="0" step="1" value="${esc(item.priority)}" aria-label="${esc(item.name)} 优先级"></td>
      <td><input class="inline-num row-weight" type="number" min="1" step="1" value="${esc(item.weight)}" aria-label="${esc(item.name)} 权重"></td>
      <td><span class="badge ${item.enabled ? 'normal' : 'disabled'}">${item.enabled ? '启用中' : '已停用'}</span></td>
      <td class="subtle">${esc(formatTime(item.updated_at))}</td>
      <td>
        <div class="row-actions">
          <button type="button" class="secondary sm act-save">保存策略</button>
          <button type="button" class="secondary sm act-toggle">${item.enabled ? '停用' : '启用'}</button>
          <button type="button" class="secondary sm act-rotate">轮换密钥</button>
          <button type="button" class="danger-outline sm act-delete">删除</button>
        </div>
      </td>
    </tr>
  `).join('');
}

async function loadKeys() {
  $('refreshKeysBtn').disabled = true;
  try {
    const data = await apiFetch('/api/v1/keys');
    renderMasterKeys(data.master_keys);
    renderSkuKeys(data);
    setFormControlsEnabled(true);
    $('keysUpdatedAt').textContent = `更新于 ${new Date().toLocaleTimeString('zh-CN', { hour12: false })}`;
    setAuthState('ready', '凭据有效 · 密钥管理已连接');
    showNotice('', 'info');
  } catch (error) {
    if (error.status === 401) setAuthState('error', error.message);
    setFormControlsEnabled(false);
    showNotice(error.message, 'error');
    throw error;
  } finally {
    $('refreshKeysBtn').disabled = false;
  }
}

$('refreshKeysBtn').onclick = () => {
  loadKeys().catch(() => {});
};

$('verifyUploadBtn').onclick = async () => {
  const candidate = $('verifyUploadInput').value.trim();
  const resultEl = $('verifyUploadResult');
  if (!candidate) {
    resultEl.textContent = '请先输入待核验的上传密钥';
    resultEl.className = 'status-msg err';
    return;
  }
  $('verifyUploadBtn').disabled = true;
  resultEl.textContent = '核验中…';
  resultEl.className = 'status-msg';
  try {
    const res = await apiFetch('/api/v1/keys/verify-upload-key', {
      method: 'POST',
      json: { api_key: candidate },
    });
    if (res.matched) {
      resultEl.textContent = '匹配成功 · 与服务端当前 COOKIE_UPLOAD_API_KEY 一致';
      resultEl.className = 'status-msg ok';
    } else {
      resultEl.textContent = '不匹配 · 请检查是否误填成 SEARCH_API_KEY 或旧环境密钥';
      resultEl.className = 'status-msg err';
    }
  } catch (error) {
    resultEl.textContent = error.message;
    resultEl.className = 'status-msg err';
  } finally {
    $('verifyUploadInput').value = '';
    $('verifyUploadBtn').disabled = false;
  }
};

$('genKeyBtn').onclick = () => {
  const len = Number($('genLengthSelect').value) || 40;
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
  const bytes = new Uint8Array(len);
  crypto.getRandomValues(bytes);
  let out = '';
  for (let i = 0; i < len; i++) out += alphabet[bytes[i] % alphabet.length];
  $('generatedKeyBox').value = out;
  $('copyGenKeyBtn').disabled = false;
};

$('copyGenKeyBtn').onclick = async () => {
  const val = $('generatedKeyBox').value;
  if (!val) return;
  try {
    await navigator.clipboard.writeText(val);
    showNotice('随机密钥已复制到剪贴板', 'success');
  } catch (error) {
    showNotice(`复制失败：${error.message}`, 'error');
  }
};

$('copyRevealBtn').onclick = async () => {
  const val = $('revealSecret').textContent;
  if (!val) return;
  try {
    await navigator.clipboard.writeText(val);
    showNotice('明文密钥已复制到剪贴板', 'success');
  } catch (error) {
    showNotice(`复制失败：${error.message}`, 'error');
  }
};

$('closeRevealBtn').onclick = () => {
  $('secretReveal').hidden = true;
  $('revealSecret').textContent = '';
};

$('defaultPolicyForm').onsubmit = async event => {
  event.preventDefault();
  const priority = Number($('defaultPriority').value);
  const weight = Number($('defaultWeight').value);
  $('saveDefaultPolicyBtn').disabled = true;
  try {
    const data = await apiFetch('/api/v1/keys/default-policy', {
      method: 'PUT',
      json: { priority, weight },
    });
    renderSkuKeys(data);
    showNotice('默认 SKU 调度策略已保存并生效', 'success');
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    $('saveDefaultPolicyBtn').disabled = false;
  }
};

$('createSkuKeyForm').onsubmit = async event => {
  event.preventDefault();
  const payload = {
    name: $('newKeyName').value.trim(),
    priority: Number($('newKeyPriority').value),
    weight: Number($('newKeyWeight').value),
    secret: $('newKeySecret').value.trim() || null,
    enabled: $('newKeyEnabled').checked,
  };
  $('createSkuKeyBtn').disabled = true;
  try {
    const res = await apiFetch('/api/v1/keys/sku', { method: 'POST', json: payload });
    renderSkuKeys(res.state);
    $('newKeyName').value = '';
    $('newKeySecret').value = '';
    $('newKeyPriority').value = '0';
    $('newKeyWeight').value = '1';
    $('newKeyEnabled').checked = true;
    showSecretReveal(`已创建客户端「${res.client.name}」的密钥（仅本次完整展示，请立即复制保存）`, res.secret);
    showNotice(`已新增 SKU 密钥：${res.client.name}`, 'success');
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    $('createSkuKeyBtn').disabled = false;
  }
};

$('skuKeysBody').onclick = async event => {
  const btn = event.target.closest('button');
  if (!btn) return;
  const row = btn.closest('tr');
  const name = row?.dataset?.name;
  if (!name) return;

  if (btn.classList.contains('act-save')) {
    const priority = Number(row.querySelector('.row-priority').value);
    const weight = Number(row.querySelector('.row-weight').value);
    btn.disabled = true;
    try {
      const res = await apiFetch(`/api/v1/keys/sku/${encodeURIComponent(name)}`, {
        method: 'PUT',
        json: { priority, weight },
      });
      renderSkuKeys(res.state);
      showNotice(`已更新「${name}」调度策略`, 'success');
    } catch (error) {
      showNotice(error.message, 'error');
      btn.disabled = false;
    }
    return;
  }

  if (btn.classList.contains('act-toggle')) {
    const item = (currentState?.sku_keys || []).find(k => k.name === name);
    const nextEnabled = item ? !item.enabled : true;
    btn.disabled = true;
    try {
      const res = await apiFetch(`/api/v1/keys/sku/${encodeURIComponent(name)}`, {
        method: 'PUT',
        json: { enabled: nextEnabled },
      });
      renderSkuKeys(res.state);
      showNotice(`客户端「${name}」已${nextEnabled ? '启用' : '停用'}`, 'success');
    } catch (error) {
      showNotice(error.message, 'error');
      btn.disabled = false;
    }
    return;
  }

  if (btn.classList.contains('act-rotate')) {
    if (!confirm(`确认轮换客户端「${name}」的密钥？旧密钥将立即失效。`)) return;
    btn.disabled = true;
    try {
      const res = await apiFetch(`/api/v1/keys/sku/${encodeURIComponent(name)}`, {
        method: 'PUT',
        json: { rotate: true },
      });
      renderSkuKeys(res.state);
      if (res.secret) {
        showSecretReveal(`已轮换客户端「${name}」的新密钥（旧密钥已失效，仅本次完整展示）`, res.secret);
      }
      showNotice(`已轮换「${name}」密钥`, 'success');
    } catch (error) {
      showNotice(error.message, 'error');
      btn.disabled = false;
    }
    return;
  }

  if (btn.classList.contains('act-delete')) {
    if (!confirm(`确认永久删除 SKU 客户端「${name}」？使用该密钥的请求将立即被拒绝。`)) return;
    btn.disabled = true;
    try {
      const res = await apiFetch(`/api/v1/keys/sku/${encodeURIComponent(name)}`, {
        method: 'DELETE',
      });
      renderSkuKeys(res);
      $('closeRevealBtn').click();
      showNotice(`已删除 SKU 密钥：${name}`, 'success');
    } catch (error) {
      showNotice(error.message, 'error');
      btn.disabled = false;
    }
  }
};

$('resetEnvBtn').onclick = async () => {
  if (!confirm('确认清除数据库中的 SKU 密钥托管配置，恢复为环境变量 SKU_API_KEYS 的启动配置？这可能重新启用旧的环境变量密钥。')) return;
  $('resetEnvBtn').disabled = true;
  try {
    const res = await apiFetch('/api/v1/keys/sku/reset-env', { method: 'POST' });
    renderSkuKeys(res);
    $('secretReveal').hidden = true;
    $('revealSecret').textContent = '';
    showNotice('已恢复为环境变量 SKU_API_KEYS 初始配置', 'success');
  } catch (error) {
    showNotice(error.message, 'error');
  } finally {
    $('resetEnvBtn').disabled = false;
  }
};

loadKeys().catch(() => {});
"""

KEYS_PAGE = render_workspace_page(
    active="keys",
    title="密钥管理",
    eyebrow="WORKSPACE / KEYS",
    heading="密钥管理",
    subtitle="集中查看系统主密钥状态，动态维护 SKU 客户端密钥、启用状态与调度优先级权重。",
    body_html=_BODY_HTML,
    page_css=_PAGE_CSS,
    page_js=_PAGE_JS,
    header_actions_html=_HEADER_ACTIONS,
)
