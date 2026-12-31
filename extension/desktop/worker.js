// The existing, pinned upstream worker controls the opt-in local session.
importScripts('background.js');
chrome.runtime.onInstalled.addListener(({reason}) => {
  if (reason === 'install') chrome.runtime.openOptionsPage();
});
chrome.runtime.onMessageExternal.addListener((message, sender, reply) => {
  if (message?.action !== 'choose' || !sender.url) return;
  chrome.storage.local.get('server').then(({server}) => {
    if (!server || sender.url.split('#')[0] !== server + '/status') return reply(false);
    chrome.runtime.openOptionsPage().then(() => reply(true), () => reply(false));
  });
  return true;
});
