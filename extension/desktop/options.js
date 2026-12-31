'use strict';
const el=id=>document.getElementById(id);
const tell=s=>el('status').textContent=s;
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let base,token,choices=[],policy,localTicket;
async function post(action,body){
  const headers={'Content-Type':'application/json'};
  if(token)headers.Authorization='Bearer '+token;
  const res=await fetch(base+'/v1/local/setup/'+action,{method:'POST',headers,
    body:JSON.stringify(body),redirect:'error',credentials:'omit',signal:AbortSignal.timeout(10000)});
  if(!res.ok)throw new Error('本机配对失效或设置已变更。请重开安装器，再刷新此页。');
  return res.json();
}
async function authorize(){
  const active=await chrome.storage.local.get(['token','server','paired']);
  token=active.paired||active.token;
  if(token){
    try{return await post('selection',{});}catch{token=null;}
  }
  const pair=await post('pair',{ticket:localTicket});
  token=pair.key;
  await chrome.storage.local.set({paired:token});
  return post('selection',{});
}
async function digest(s){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s.trim().toLowerCase()));
  return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
}
function update(){
  const n=choices.filter(c=>c.input.checked).length;
  el('connect').disabled=!n;
  el('auto').disabled=n<2;
  el('auto').parentNode.hidden=n<2;
  el('connect').textContent=n?'确认并连接（'+n+'）':'请先选择账号';
}
async function list(rows){
  choices=[];el('list').replaceChildren();
  for(const row of rows){
    const hash=await digest(row.email);
    const input=document.createElement('input');
    input.type='checkbox';
    input.checked=policy.ids.includes(hash);
    input.onchange=update;
    const label=document.createElement('label'),slot=document.createElement('code');
    slot.textContent='/u/'+row.slot+'/';
    label.append(input,document.createTextNode(row.email),slot);
    el('list').append(label);
    choices.push({input,hash,slot:row.slot,alias:row.email.slice(0,1)+'•••'});
  }
  el('auto').checked=policy.ids.length?policy.auto:true;
  el('login').checked=policy.login;
  el('prefs').hidden=el('connect').hidden=false;
  el('scan').className='';el('scan').textContent='重新识别';
  el('title').textContent='选择 Gemini 账号';
  el('hint').textContent='识别到 '+rows.length+' 个可确认的账号。可只选其中任意一个。若有遗漏，请展开账号菜单后重试。确认会替换原名单。';
  tell('');update();
}
async function scan(){
  el('scan').disabled=true;el('connect').hidden=true;
  let home,back;
  try{
    tell('正在连接本机网关…');policy=await authorize();
    back=await chrome.tabs.getCurrent();
    home=await chrome.tabs.create({url:'https://gemini.google.com/app',active:true});
    let clicked=false, rows=[],same=0,opened=false;
    for(let i=0;i<42;i++){
      await wait(420);
      const tab=await chrome.tabs.get(home.id);
      if(!tab.active && clicked) break;
      if(tab.status!=='complete')continue;
      let result=[];
      try{
        result=await chrome.scripting.executeScript({target:{tabId:home.id,allFrames:true},func:visibleAccounts,args:[!clicked]});
      }catch{
        try{result=await chrome.scripting.executeScript({target:{tabId:home.id},func:visibleAccounts,args:[!clicked]});}catch{continue;}
      }
      const top=result.find(r=>r.frameId===0)?.result;
      if(!top?.root)continue;
      clicked=clicked||top.avatarFound||top.frameOpen;
      opened=opened||top.frameOpen||top.rows.length>1;
      const candidates=result.flatMap(r=>r.frameId===0||top.frameOpen?r.result?.rows||[]:[]);
      const next=unambiguous(candidates);
      same=next.length&&JSON.stringify(rows)===JSON.stringify(next)?same+1:0;
      if(next.length||opened)rows=next;
      if(opened&&rows.length&&same>=5)break;
    }
    if(!rows.length&&back?.id&&home?.id){
      const current=await chrome.tabs.get(home.id);
      if(current.active)await chrome.tabs.update(back.id,{active:true});
    }
    if(!rows.length)throw new Error('未识别到可确认的账号。请确认 Chrome 已登录 Gemini，重新识别时展开右上角的 Google 账号菜单。');
    await list(rows);
    if(!opened)tell('仅确认到当前账号，未能读到完整菜单。若还有其他账号，请重新识别。');
    const current=await chrome.tabs.get(home.id);
    if(current.active){
      await chrome.tabs.update(back.id,{active:true});
      if(/^https:\/\/gemini\.google\.com\/(u\/\d+\/)?app\/?$/.test(current.url||''))await chrome.tabs.remove(home.id);
    }
  }catch(e){tell(e.message.includes('账号')||e.message.includes('配对')?e.message:'无法访问本机服务或 Gemini 首页。确认网关已启动、Chrome 有访问权限后重试。');}
  finally{el('scan').disabled=false;}
}
el('scan').onclick=scan;
el('connect').onclick=async()=>{
  el('connect').disabled=true;
  try{
    const accounts=choices.filter(c=>c.input.checked).map(({hash,slot,alias})=>({hash,slot,alias}));
    if(!accounts.length)return;
    if(policy.ids.some(id=>!choices.some(c=>c.hash===id))&&!confirm('部分原账号未识别到。确认只保留本次勾选的账号？'))return;
    const old=id=>{const n=policy.ids.indexOf(id);return n<0?Infinity:n};
    accounts.sort((a,b)=>old(a.hash)-old(b.hash));
    const selected=await post('confirm',{accounts,auto:accounts.length>1&&el('auto').checked,
      login:el('login').checked,revision:policy.revision});
    policy.revision=selected.revision;
    await chrome.storage.local.set({server:base,token,intervalMin:10,accounts:[{label:'Primary',authuser:0}]});
    el('stop').hidden=false;
    tell('正在确认登录并读取用量…');
    const result=await chrome.runtime.sendMessage({type:'sync-now'});
    if(!result?.items?.[0]?.ok||result.warning)throw new Error('请确认账号已登录，回到扩展中点“立即同步”。');
    await post('verify',{});
    tell('已同步。身份和用量的验证结果见本机用量页。');
    await chrome.tabs.create({url:base+'/status'});
  }catch(e){tell(e.message.includes('账号')||e.message.includes('配对')?e.message:'连接未完成，请打开用量页检查本机服务。');}
  finally{update();}
};
el('stop').onclick=async()=>{
  await chrome.storage.local.remove(['server','token','accounts','intervalMin','lastResult']);
  el('stop').hidden=true;tell('后续同步已停。已保存的登录会话需另外从本机管理页移除。');
};
(async()=>{
 const link=await (await fetch(chrome.runtime.getURL('pair.json'),{cache:'no-store'})).json();
 base=link.base;localTicket=link.ticket;
 if(!/^http:\/\/127\.0\.0\.1:(1808[3-9]|1809\d|1810[0-3])$/.test(base))throw new Error();
 el('address').textContent=base;el('view').href=base+'/status';
 el('stop').hidden=!(await chrome.storage.local.get('server')).server;
})().catch(()=>{el('scan').disabled=true;tell('本机信息缺失，请重新运行安装器。')});
