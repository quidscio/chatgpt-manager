'use strict';
// Keep the current conversation separate from every inventory record and CSV field.
const reader=(()=>{
  const dialog=$('reader'), pageSize=25;
  let record, request, messages=[], full=false, page=0;
  function clear(){
    request?.abort();
    request=null;
    messages=[];
    page=0;
    full=false;
    $('readerFile').value=$('findMessage').value=$('readerStatus').textContent='';
    $('messageOrder').selectedIndex=0;
    $('messages').replaceChildren();
    $('readerTools').hidden=$('messagePager').hidden=$('readHistory').hidden=true;
  }
  function draw(){
    const query=$('findMessage').value.trim().toLowerCase();
    const matches=messages.filter(m=>m.text.toLowerCase().includes(query));
    const labels=new Map();
    let shown;
    if(full){
      if($('messageOrder').selectedIndex)matches.reverse();
      shown=matches.slice(page*pageSize,(page+1)*pageSize);
    }else{
      const users=messages.filter(m=>m.role==='user');
      const replies=messages.filter(m=>m.role==='assistant');
      if(users.length)labels.set(users[0],users.length>1?'First request':'Only request');
      if(users.length>1)labels.set(users.at(-1),'Latest request');
      const reply=replies.filter(m=>!m.update).at(-1)||replies.at(-1);
      if(reply)labels.set(reply,reply.update?'Latest update':'Latest reply');
      shown=messages.filter(m=>labels.has(m));
    }
    $('preview').setAttribute('aria-pressed',!full);
    $('allMessages').setAttribute('aria-pressed',full);
    $('messageOrder').hidden=!full;
    $('messagePager').hidden=!full||matches.length<=pageSize;
    $('prevMessages').disabled=!page;
    $('nextMessages').disabled=(page+1)*pageSize>=matches.length;
    $('messagePage').textContent='Page '+(page+1)+' of '+Math.ceil(matches.length/pageSize)+' / '+matches.length+' messages';
    const pane=$('messages');
    pane.replaceChildren();
    if(!shown.length)pane.textContent='No messages match this search.';
    for(const m of shown){
      const block=document.createElement('section');
      block.className='message '+(m.role==='user'?'request':'reply');
      const label=document.createElement('b');
      const name=m.role==='user'?'You':m.update?'Assistant update':'Assistant';
      label.textContent=[name,labels.get(m),'#'+m.number,m.time&&time(m.time)].filter(Boolean).join(' / ');
      const text=document.createElement('div');
      text.textContent=m.text;
      block.append(label,text);
      pane.append(block);
    }
    pane.scrollTop=0;
  }
  async function read(file,historyOnly=false){
    clear();
    const controller=request=new AbortController();
    const source=$('readerSource');
    const headers={'X-Inventory':'1'};
    if(file){
      headers['X-File']=encodeURIComponent(file.name);
      headers['X-Session']=encodeURIComponent(record.key);
    }
    $('readerStatus').textContent=file?'Checking the selected export locally...':'Reading '+source.selectedOptions[0].text+'...';
    try{
      const resp=await fetch(file?'/inspect-export':'/inspect',{method:'POST',headers,signal:controller.signal,
        body:file||JSON.stringify({key:record.key,source:Number(source.value),historyOnly})});
      if(resp.status===404)throw Error('Reader unavailable. Restart the local manager and reload this page.');
      const d=await resp.json();
      if(controller!==request)return;
      if(!resp.ok||d.error)throw Error(d.error||'Unable to read this profile. Refresh local and try again.');
      messages=d.messages;
      $('readHistory').hidden=!d.hasHistory;
      messages.forEach((m,i)=>m.number=i+1);
      const users=messages.filter(m=>m.role==='user').length, replies=messages.length-users;
      const counts=messages.length?users+' user / '+replies+' assistant'+
        (!users||!replies?' / Only one side has readable text.':''):'';
      $('readerStatus').textContent=[d.origin,counts,d.note].filter(Boolean).join(' / ');
      if(messages.length){
        $('readerTools').hidden=false;
        draw();
      }
    }catch(e){
      if(controller===request)$('readerStatus').textContent=e.message;
    }
  }
  $('readerSource').onchange=$('readAgain').onclick=()=>read();
  $('readHistory').onclick=()=>read(null,true);
  $('chooseExport').onclick=()=>$('readerFile').click();
  $('readerFile').onchange=e=>{const file=e.target.files[0];if(file)read(file)};
  $('preview').onclick=()=>{full=false;page=0;$('findMessage').value='';draw()};
  $('allMessages').onclick=$('messageOrder').onchange=$('findMessage').oninput=()=>{full=true;page=0;draw()};
  $('prevMessages').onclick=()=>{page--;draw()};
  $('nextMessages').onclick=()=>{page++;draw()};
  $('closeReader').onclick=()=>dialog.close();
  function destinations(r,profiles){
    const id=/^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(r.uid);
    const chat=id&&r.family==='ChatGPT';
    const local=id&&r.family==='Codex'&&profiles.some(i=>['windows','native'].includes(data.sources[i].platform));
    $('openWeb').hidden=!chat;
    if(chat)$('openWeb').href='https://chatgpt.com/c/'+r.uid+'?no_universal_links=1';
    $('openApp').hidden=!chat||!data.chatgptLauncher;
    $('openApp').disabled=false;
    $('openCodex').hidden=!local;
    if(local)$('openCodex').href='codex://threads/'+r.uid;
    $('openStatus').textContent=chat?
      (data.chatgptLauncher?'Both open the same ChatGPT conversation. ':'Windows desktop launcher unavailable. ')+
      'Use the matching account and workspace.':
      local?'Opens this ID in the desktop profile. Local Codex sessions have no verified web link.':
      profiles.length&&id?'WSL only. A desktop route to this host is unverified. See How to reopen in the details.':
      'No verified direct link. See How to reopen in the details.';
  }
  $('openCodex').onclick=()=>{
    $('openStatus').textContent='Choose Open if prompted. If the chat is missing, check the desktop profile and archive.';
  };
  $('openApp').onclick=async()=>{
    if(!record||$('openApp').hidden)return;
    const current=record;
    $('openApp').disabled=true;
    $('openStatus').textContent='Requesting ChatGPT App...';
    try{
      const resp=await fetch('/open-app',{method:'POST',headers:{'X-Inventory':'1'},body:JSON.stringify({key:current.key})});
      const d=await resp.json();
      if(!resp.ok||!d.requested)throw Error(d.error||'The desktop launcher is unavailable.');
      if(record===current)$('openStatus').textContent='Requested ChatGPT App. Check the active account and workspace if the chat is missing.';
    }catch(e){
      if(record===current)$('openStatus').textContent=e.message;
    }finally{
      if(record===current)$('openApp').disabled=false;
    }
  };
  dialog.onclose=()=>{
    clear();
    record=null;
    $('readerTitle').textContent=$('readerId').textContent=$('readerGuide').textContent='';
    $('readerSource').replaceChildren();
    $('openWeb').removeAttribute('href');
    $('openCodex').removeAttribute('href');
    $('openStatus').textContent='';
  };
  function open(r){
    record=r;
    $('readerTitle').textContent=r.name;
    $('readerId').textContent=r.family+' / '+r.uid;
    const profiles=[...new Set(r.observations.map(o=>o.source))].filter(i=>
      r.family==='Codex'&&['windows','wsl','native'].includes(data.sources[i].platform));
    const source=$('readerSource');
    destinations(r,profiles);
    source.replaceChildren(...profiles.map(i=>new Option(data.sources[i].label,i)));
    source.hidden=$('readAgain').hidden=!profiles.length;
    $('readerGuide').textContent='Visible text only. History may be incomplete. An export ZIP, JSON or JSONL is checked locally for this ID without saving an import.';
    dialog.showModal();
    if(profiles.length)read();
    else $('readerStatus').textContent='Only metadata is available here. Choose an export for a local preview. '+reopen(r);
  }
  return {open};
})();
