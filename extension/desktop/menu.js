// Runs only on an explicitly opened Gemini home page and its visible Google
// account switcher. Never inspect sign-in forms, page internals or private chats.
function visibleAccounts(openMenu) {
  const root = window.top === window;
  if (document.visibilityState !== 'visible') return null;
  if (root) {
    if (location.hostname !== 'gemini.google.com' ||
        !/^\/(?:u\/\d+\/)?app\/?$/.test(location.pathname)) return null;
  } else if (location.hostname !== 'accounts.google.com' ||
             !/\/(?:SignOutOptions|AccountChooser)(?:\/|$)/i.test(location.pathname)) return null;
  function visible(el) {
    if (!el || el.closest('[hidden],[aria-hidden="true"]')) return false;
    const r=el.getBoundingClientRect(), s=getComputedStyle(el);
    return r.width>0 && r.height>0 && s.visibility==='visible' && s.display!=='none' && s.opacity!=='0';
  }
  function emails(el) {
    const text=[el.getAttribute('aria-label'),el.title,el.innerText].filter(Boolean).join(' ');
    return [...new Set((text.match(/[\p{L}0-9.+_%-]+@[\p{L}\d.-]+\.[\p{L}]{2,}/gu)||[]).map(x=>x.toLowerCase()))];
  }
  function slotFor(el) {
    const slots=new Set();
    for (const key of ['data-authuser','data-account-index']) {
      const value=el.getAttribute(key);
      if (/^\d{1,4}$/.test(value)) slots.add(Number(value));
    }
    const href=el.getAttribute('href');
    if(href) {
      try {
        const link=new URL(href,location.href);
        if(link.protocol!=='https:'||!/(^|\.)google\.com$/.test(link.hostname))return null;
        for(const [name,val] of link.searchParams) {
          if(name.toLowerCase()==='authuser' && /^\d{1,4}$/.test(val)) slots.add(Number(val));
        }
        const match=link.pathname.match(/\/u\/(\d+)\//);
        if(match)slots.add(Number(match[1]));
      } catch {return null;}
    }
    return slots.size===1?[...slots][0]:null;
  }
  let rows=[], frameOpen=false, avatarFound=false;
  if(root){
    const controls=[...document.querySelectorAll('a[aria-label],button[aria-label],[role=button][aria-label]')];
    const avatar=controls.find(a=>visible(a)&&/Google\s*(Account|账号|帐号|账户|帳戶|帳號)/i.test(a.getAttribute('aria-label')));
    if(avatar){
      avatarFound=true;
      const addresses=emails(avatar);
      if(addresses.length===1)rows.push({email:addresses[0],slot:Number(location.pathname.match(/\/u\/(\d+)\//)?.[1]||0)});
      frameOpen=[...document.querySelectorAll('iframe[src*="accounts.google.com"]')].some(frame=>visible(frame)&&frame.getBoundingClientRect().height>80);
      if(openMenu&&!frameOpen && avatar.getAttribute('aria-expanded')!=='true')avatar.click();
    }
  }
  const candidates=root ? document.querySelectorAll('[role=dialog] a[href],[role=menu] a[href],[role=menuitem][data-authuser]') :
    document.querySelectorAll('a[href],[data-authuser],[data-account-index]');
  for(const el of candidates){
    if(!visible(el))continue;
    const ids=emails(el), slot=slotFor(el);
    if(ids.length===1 && slot!==null)rows.push({email:ids[0],slot});
  }
  return {rows,root,frameOpen,avatarFound};
}

// Do not infer slot numbers from menu order. Drop ambiguous mappings.
function unambiguous(rows) {
  const bySlot=new Map(), byMail=new Map();
  for(const {email,slot} of rows){
    if(!email || !Number.isInteger(slot)||slot<0||slot>9999)continue;
    if(!bySlot.has(slot)) bySlot.set(slot,new Set());
    if(!byMail.has(email)) byMail.set(email,new Set());
    bySlot.get(slot).add(email); byMail.get(email).add(slot);
  }
  const out=[];
  for(const [slot,mails] of bySlot){
    const email=[...mails][0];
    if(mails.size===1 && byMail.get(email).size===1)out.push({slot,email});
  }
  return out.sort((a,b)=>a.slot-b.slot);
}
