// Preferences only. The pinned upstream service worker is used unchanged.
const local = 'http://127.0.0.1:18083';
const get = id => document.getElementById(id);
const button = get('enable');
const stop = get('stop');
function show(message, ok = false) {
  get('state').textContent = message;
  get('state').dataset.good = ok ? 'yes' : 'no';
}
async function verify() {
  const material = await fetch(chrome.runtime.getURL('pair.json'), {cache:'no-store'});
  const {key} = await material.json();
  const response = await fetch(local + '/v1/local/extension', {
    headers: {Authorization: 'Bearer ' + key}, credentials:'omit', redirect:'error',
    signal: AbortSignal.timeout(3500), cache:'no-store'
  });
  if (response.status !== 204) throw new Error('pairing');
  return key;
}
function failed() {
  show('连接失败。先启动本机网关，再刷新此页。升级后请在扩展管理页点“重新加载”。');
}
async function init() {
  const old = await chrome.storage.local.get(['server','token']);
  stop.hidden = !old.server;
  try {
    const key = await verify();
    const paired = old.server === local && old.token === key;
    show(paired ? '已启用，可在扩展图标中查看同步结果。' : '本机服务就绪，等待你确认。', true);
    button.hidden = paired;
    button.disabled = false;
  } catch { failed(); }
}
button.onclick = async () => {
  button.disabled = true;
  try {
    const token = await verify();
    await chrome.storage.local.set({
      server: local, token, intervalMin:10, accounts:[{label:'Primary',authuser:0}]
    });
    stop.hidden = false;
    button.hidden = true;
    show('已启用，正在检查首次同步…');
    const result = await chrome.runtime.sendMessage({type:'sync-now'});
    const ok = result?.items?.length === 1 && result.items[0].ok && !result.warning;
    show(ok ? '同步完成。回到用量页点“刷新”确认身份。' : '已启用但会话尚未就绪。请先登录 Gemini，再点扩展中的“立即同步”。', ok);
  } catch { failed(); }
  finally { button.disabled = false; }
};
stop.onclick = async () => {
  await chrome.storage.local.remove(['server','token','accounts','intervalMin','lastResult']);
  stop.hidden = true;
  button.hidden = false;
  button.disabled = false;
  show('已停止后续同步。如需移除本机已有会话，请打开管理页。');
};
init();
