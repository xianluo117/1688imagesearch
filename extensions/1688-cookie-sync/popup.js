import {syncConfig} from './sync-config.js';

const $ = id => document.getElementById(id);
const fields = ['account', 'lastResult', 'lastTime'];
const button = $('sync');
$('server').textContent = new URL(syncConfig.server).host;

function render({account, lastResult, lastTime}) {
  $('account').textContent = account || '未同步';
  $('result').textContent = [lastTime ? new Date(lastTime).toLocaleString() : '', lastResult || '尚未同步'].filter(Boolean).join('\n');
}

render(await chrome.storage.local.get(fields));
chrome.storage.onChanged.addListener(async (changes, area) => {
  if (area === 'local' && fields.some(field => field in changes)) render(await chrome.storage.local.get(fields));
});

if (!syncConfig.key) {
  button.disabled = true;
  $('result').textContent = '此版本未配置上传密钥，请使用内部安装包。';
}

button.onclick = async () => {
  button.disabled = true;
  $('result').textContent = '正在检查登录状态并同步…';
  try {
    const response = await chrome.runtime.sendMessage({type: 'sync'});
    if (response?.error) throw new Error(response.error);
    if (!response?.ok) throw new Error('未收到同步结果，请打开扩展查看。');
    render(await chrome.storage.local.get(fields));
  } catch (error) {
    $('result').textContent = error.message;
  } finally {
    button.disabled = false;
  }
};
