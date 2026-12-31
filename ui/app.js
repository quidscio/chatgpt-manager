'use strict';
const $ = id => document.getElementById(id);
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tag = (s, cls='') => '<span class="tag '+cls+'">'+esc(s)+'</span>';
const small = s => '<small>'+esc(s)+'</small>';
const unique = xs => [...new Set(xs.filter(Boolean))];
const date = d => d ? new Date(d).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}) : 'Unknown';
const time = d => d ? new Date(d).toLocaleString() : 'Unknown';
const skippedScan=s=>['Skipped','Unavailable','Unsupported'].includes(s.status);
const importedSource=s=>s.label.startsWith('Export /');
const optionalExport=s=>s.status==='Skipped'&&s.label==='Account export';
const updatedAt=s=>s.fileTime||(importedSource(s)?s.checked:'');
const week=7*86400000;
function freshness(s){
  const d=updatedAt(s);
  if(!d)return '';
  return (s.fileTime?'Database last changed ':'Import saved ')+time(d)+
    (Date.now()-Date.parse(d)>week?' (over 7 days ago)':'');
}

// Keep scan outcome and age independent. An idle database can scan successfully.
function sourceReport(s,now){
  const missing=skippedScan(s), partial=s.status==='Partial', optional=optionalExport(s);
  const cache=s.platform==='chatgpt'||s.label==='ChatGPT cache', wsl=s.platform==='wsl';
  const age=now-Date.parse(updatedAt(s));
  const old=!missing&&age>week;
  const badges=[],actions=[],tips=[];
  if(missing){
    if(optional){
      badges.push('Not imported');
      tips.push('An account export is optional. If chats are missing from the desktop cache, import a ChatGPT account export for the matching account and workspace.');
      actions.push('import');
    }else if(wsl&&s.status==='Skipped'){
      badges.push('Disabled');
      tips.push('Leave WSL disabled if you only use Windows. To include Linux conversations, enable wsl_enabled in the local settings and restart the server without --no-wsl.');
    }else{
      badges.push(s.status);
      if(wsl)tips.push('Check that the selected WSL distribution starts and has Python 3. Verify wsl_distro and wsl_home in the local settings. Restart the server after changing settings, then refresh.');
      else if(cache)tips.push('Open ChatGPT App in the correct account and workspace. Refresh local after the sidebar loads. If chats are still missing, use an account export.');
      else tips.push('Check that the Codex profile below is the one you use and that its files are readable. Refresh local after any ongoing updates finish.');
      actions.push('refresh');
      if(cache)actions.push('import');
    }
  }else if(partial){
    badges.push('Partial coverage');
    if(cache){
      tips.push('The desktop cache can omit chats. If a chat is missing, check the same account and workspace in ChatGPT App or ChatGPT Web, including archived chats. Import an account export to include more history.');
      actions.push('import');
    }else if(importedSource(s)){
      tips.push('Some records may be missing. Check the scan details and choose a complete account export. Reusing a label replaces that import.');
      actions.push('import');
    }else{
      tips.push('Some local records could not be read. Check the profile path and scan details, then refresh after Codex finishes updating its files.');
      actions.push('refresh');
    }
  }
  if(old){
    badges.push((importedSource(s)?'Imported ':'Last change ')+Math.floor(age/86400000)+' days ago');
    if(importedSource(s)){
      if(!partial)tips.push('Keep this snapshot if it covers the dates you need. For newer activity, import a newer export. Reusing a label replaces that import.');
      actions.push('import');
    }else{
      const check=wsl?'check the named WSL distribution and its Codex profile path below':
        cache?'open ChatGPT App in the matching account and let the sidebar load':'check the Codex profile shown below';
      tips.push('No action is needed if this source has been idle since '+date(s.fileTime)+'. If you expected newer activity, '+check+', then refresh locally.');
      actions.push('refresh');
    }
  }
  if(!badges.length)badges.push(s.status);
  const limited=partial&&cache;
  return {missing,old,partial:partial&&!limited,badges,tips,actions:unique(actions),
    tone:missing||old||(partial&&!limited)?'warning':limited?'info':'normal'};
}
function showStatus(action){
  const lines=[];
  for(const [flag,label] of [['missing','Sources not scanned'],['old','Last update over 7 days ago'],['partial','Partially scanned']]){
    const names=data.sources.flatMap((s,i)=>s.report[flag]?
      ['<button class="noticeLink" data-source-index="'+i+'">'+esc(s.label)+(optionalExport(s)?' (optional)':'')+'</button>']:[]);
    if(names.length)lines.push('<span>'+label+' - '+names.join(', ')+'.</span>');
  }
  if(lines.length)lines.push('<button class="noticeLink" data-show-sources>See Sources for guidance</button>');
  if(data.missingReviews)lines.push('<span>'+esc(data.missingReviews)+' reviews retained for missing records.</span>');
  if(action==='import')lines.push('<span>Import saved. Check Sources for coverage.</span>');
  $('status').innerHTML=lines.join(' ');
}
const paths = r => r.folders.map(f=>'<code>'+esc(f)+'</code>').join('');
const srcs = r => unique(r.observations.map(o=>data.sources[o.source].label));
const sources = r => srcs(r).join(' / ');
const recent = r => r.last || r.updated;
const project = r => r.kind==='Project';
const session = r => r.kind==='Session';
// Labels describe where to look. Identity always uses the full inventory key.
const recordMeta = r => r.interfaceLabel+' / '+r.uid.slice(-8);
const recordLabel = r => r.name+' / '+recordMeta(r);
const sourceHint = r => 'Source - '+srcs(r).join(', ');
function recordInfo(r,extra=''){
  const label=recordMeta(r), hint=sourceHint(r);
  return '<small class="recordInfo" title="'+esc([label,extra,hint].filter(Boolean).join(' / '))+'">'+
    '<span class="recordMeta">'+esc(label)+'</span>'+(extra?'<span>'+esc(extra)+'</span>':'')+
    '<span class="sourceHint">'+esc(hint)+'</span></small>'+organization.labels(r);
}
const knownLinks = r => project(r)?r.linked.length:r.links.length;
const byName = (a,b) => a.name.localeCompare(b.name)||a.key.localeCompare(b.key);
function byActivity(a,b,dir){
  if(!recent(a)||!recent(b))return Number(!recent(a))-Number(!recent(b));
  return dir*(Date.parse(recent(a))-Date.parse(recent(b)));
}
function recordOrder(sort){
  switch(sort){
    case 'Name A-Z':return byName;
    case 'Name Z-A':return (a,b)=>byName(b,a);
    case 'Fewest links':return (a,b)=>knownLinks(a)-knownLinks(b)||byName(a,b);
    case 'Most links':return (a,b)=>knownLinks(b)-knownLinks(a)||byName(a,b);
    default:{
      const dir=sort==='Oldest first'?1:-1;
      return (a,b)=>byActivity(a,b,dir)||a.kind.localeCompare(b.kind)||byName(a,b);
    }
  }
}
const labels = {All:'All',Project:'Projects',Session:'Sessions',Sections:'Sections',Companions:'Companions',Selected:'Selected',Compare:'Compare',Review:'Review',Sources:'Sources'};
const size = 50;
let data, byId, rows=[], selected='', page=0, view='Project', mode='', busy=false;
let matrixMode=false;
const picked=new Set();
let pickAnchor='';
const meanings={
  Confirmed:'You recorded seeing the item in this interface on the date shown.',
  Expected:'Inferred from local records or normal account sync. The interface has not been checked.',
  Possible:'Inferred access depends on the profile, client support or a linked project.',
  Unavailable:'This interface does not offer this type of record in its normal project or chat history.',
  Unknown:'The evidence is insufficient. An item missing from a scan may still be available.'
};
function badge(status){
  return '<span class="rating '+esc(status)+'">'+esc(status)+'</span>';
}
function basis(cell){
  if(cell.seen)return 'Observed by you on '+time(cell.seen);
  if(cell.relatedOnly)return 'Inferred for the linked project only';
  if(cell.status==='Unavailable')return 'Interface rule';
  if(cell.status==='Unknown')return 'Insufficient evidence';
  return 'Inferred';
}
function ratingButton(r,name,compact){
  const cell=r.visibility[name];
  return '<button class="whyButton" data-row="'+esc(r.key)+'" data-why="'+esc(name)+
    '" aria-label="'+esc([r.name,name,cell.status,'Show evidence'].join(', '))+
    '" title="'+esc(basis(cell)+' / '+cell.reason)+'">'+
    (compact?'<span>'+esc(name)+'</span>':'')+'<span>'+badge(cell.status)+
    (cell.relatedOnly?small('Linked only'):'')+'</span></button>';
}
function visibilitySummary(r){
  if(!r.visibility)return '';
  return '<section class="section visibility"><div class="row"><h3>Where to look</h3>'+
    '<button class="link" data-guide>Rating guide</button></div>'+
    '<p>Select a rating for evidence. Expected and Possible are inferred.</p>'+
    data.interfaces.map(name=>ratingButton(r,name,true)).join('')+'</section>';
}
function showGuide(){
  $('whyTitle').textContent='Visibility ratings';
  $('whyError').textContent='';
  $('why').innerHTML=Object.entries(meanings).map(([status,text])=>
    '<div class="guide">'+badge(status)+'<span>'+esc(text)+'</span></div>').join('')+
    '<p>Projects refer to named listings. Sessions include sidebar listings, history or archives. '+
    'Opening the same folder does not establish either. Check the same account, workspace and computer.</p>'+
    '<p>Inspecting a record stays local. Choosing an Open action asks the browser or app to open the conversation. Only your own check can confirm visibility.</p>';
  $('visibilityDialog').showModal();
}
function showWhy(key,name){
  const r=byId.get(key), c=r.visibility[name], src=data.sources[c.source];
  const confirmed=!!c.seen;
  $('whyTitle').textContent=name;
  $('whyError').textContent='';
  const evidence=src?[src.label+' / Checked '+time(src.checked),
    c.modified && c.modified!==src.checked?'File modified '+time(c.modified):'',
    c.modified && Date.now()-Date.parse(c.modified)>week?'Evidence is over seven days old. Check Sources if newer activity is missing.':''
  ].filter(Boolean).join('\n'):unique(r.observations.map(o=>{
    const s=data.sources[o.source];
    return s.label+' / Checked '+time(s.checked);
  })).join('\n');
  const linked=Object.entries(r.related).filter(([,why])=>why.includes('Refers to')||why.includes('Referred to by')).map(([id])=>id);
  const related=c.relatedOnly?'<div class="section"><h3>Check the linked record</h3>'+
    (linked.length?linked.map(id=>'<button class="link" data-linked="'+esc(id)+'">'+esc(getName(id))+
      ' / '+esc(recordMeta(byId.get(id)))+'</button><code>'+esc(byId.get(id).uid)+'</code>').join(''):
      '<p>The linked ID is missing from the current inventory.</p>'+
      unique(r.observations.map(o=>o.backing)).map(id=>'<code>'+esc(id)+'</code>').join(''))+'</div>':'';
  $('why').innerHTML='<div class="section"><b>'+esc(r.name)+'</b>'+small(r.interfaceLabel+' / '+r.kind)+
    '<code>'+esc(r.uid)+'</code></div>'+
    '<div class="guide">'+badge(c.status)+'<b>'+esc(basis(c))+'</b></div>'+
    (confirmed?'<p>This check records past visibility. Clearing it restores the automatic rating.</p>'+
      '<h3>Automatic rating / '+esc(c.estimate)+'</h3>':'')+
    (c.web?small([c.web.chats,c.web.pin].filter(Boolean).join(' / ')):'')+
    '<p>'+esc(c.reason)+'</p><div class="box"><b>Source</b><small>'+esc(evidence)+'</small></div>'+
    related+(c.status==='Unavailable'||c.relatedOnly&&!confirmed?'':'<div class="section"><p>'+
      (confirmed?'This changes only your local check.':'Only confirm after seeing this exact '+r.kind.toLowerCase()+
        ' in '+esc(name)+'. A related project or matching folder is a different record.')+
      '</p><button id="confirmSeen" data-row="'+esc(key)+'" data-interface="'+esc(name)+'" class="'+
      (confirmed?'':'primary')+'">'+(confirmed?'Clear confirmation':'I saw it here')+'</button></div>');
  $('visibilityDialog').showModal();
}
function emptyResults(){
  return view==='Selected'?'<div class="empty">No checked records match these filters.</div>':
    '<div class="empty">No matches. <button data-reset>Clear filters</button></div>';
}
function drawMatrix(subset,q){
  const focus=$('interface').value;
  const column=name=>name===focus?' class="focusColumn"':'';
  $('matrix').innerHTML=subset.length?'<table aria-label="Visibility matrix"><thead><tr><th scope="col">Record</th>'+
    data.interfaces.map(n=>'<th scope="col"'+column(n)+'>'+esc(n)+'</th>').join('')+'</tr></thead><tbody>'+
    subset.map(r=>'<tr><th scope="row"><div class="matrixTitle">'+pickBox(r)+icon(r)+
      '<div class="matrixText"><button class="link" data-open="'+esc(r.key)+'">'+highlightText(r.name,q)+'</button>'+
      recordInfo(r,r.kind+(session(r)&&r.archive==='Archived'?' / Archived':''))+matchLines(r,q)+'</div></div></th>'+
      data.interfaces.map(n=>'<td data-name="'+esc(n)+'"'+column(n)+'>'+ratingButton(r,n,false)+'</td>').join('')+'</tr>').join('')+
    '</tbody></table>':emptyResults();
}
function icon(r) {
  const shape = project(r) ? 'M3 6h7l2 2h9v12H3z M3 11h18' :
    'M4 4h16v13H9l-5 4z M8 9h8 M8 12h5';
  return '<span class="icon '+esc(r.family.toLowerCase())+'" title="'+esc(r.kind+' / '+r.interfaceLabel)+'"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24"><path d="'+shape+'" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/></svg></span>';
}
function getName(id) {return byId.get(id)?.name || id}
function link(id) {
  return '<button class="link" data-go="'+esc(id)+'">'+esc(getName(id))+'</button>';
}
const searchText=value=>value.toLowerCase().replaceAll('\\','/');
const searchQuery=value=>searchText(value.trim()).replace(/^\/mnt\/([a-z])\//,'$1:/');
const matchesQuery=(r,q)=>!q||r.fields.some(f=>f.text.includes(q));
function indexRow(r){
  const fields=[],seen=new Set();
  function add(label,...values){
    for(const value of values){
      if(!value)continue;
      const text=searchText(value);
      if(seen.has(label+'|'+text))continue;
      seen.add(label+'|'+text);
      fields.push({label,value,text});
    }
  }
  add('Name',r.name);
  add('Folder',...r.folders,...r.paths);
  add('ID',r.uid);
  add('Product',r.family);
  r.interfaceLabel=interfaceLabel(r);
  add('Interface',r.interfaceLabel);
  add('Desktop section',...r.placements.filter(p=>!p.other).map(p=>p.label));
  add('Alias',r.review.aliases);
  add('Notes',r.review.notes);
  for(const o of r.observations){
    if(o.name!==r.name)add('Source name',o.name);
    add('Account',o.account);
    add('Workspace',o.workspace);
    add('Origin',o.origin);
    add('Repository',o.repo);
    add('Unverified ID',o.hint);
    add('Refers to',o.backing);
    add('Legacy ID',...o.aliases);
  }
  for(const k of r.links){
    const p=byId.get(k);
    add('Project',getName(k));
    add('Project ID',p?.uid);
    add('Project alias',p?.review.aliases);
  }
  add('Source',...srcs(r));
  r.fields=fields;
}
function highlightText(value,q,excerpt=false){
  if(!q)return esc(value);
  const text=searchText(value);
  let start=text.indexOf(q);
  if(start<0)return esc(value);
  let pos=excerpt?Math.max(0,start-38):0;
  const end=excerpt?Math.min(value.length,start+q.length+52):value.length;
  let html=pos?'...':'';
  while(start>=0&&start<end){
    html+=esc(value.slice(pos,start))+'<mark>'+esc(value.slice(start,start+q.length))+'</mark>';
    pos=start+q.length;
    start=text.indexOf(q,pos);
  }
  return html+esc(value.slice(pos,end))+(end<value.length?'...':'');
}
function matchLines(r,q,all=false){
  if(!q)return '';
  const hits=r.fields.filter(f=>f.text.includes(q)&&(all||f.label!=='Name'));
  const lines=all?hits:hits.slice(0,2);
  return lines.map(f=>'<small class="searchHit"><strong>'+esc(f.label)+'</strong> '+highlightText(f.value,q,true)+'</small>').join('')+
    (hits.length>lines.length?small('+'+(hits.length-lines.length)+' more in details'):'');
}
function pickBox(r){
  const label='Select '+r.kind.toLowerCase()+' / '+recordLabel(r);
  return '<label class="pickBox" title="'+esc(label)+' (Shift-click for a range)"><input type="checkbox" data-pick="'+esc(r.key)+
    '" aria-label="'+esc(label)+'"></label>';
}
const pageKeys=()=>view==='Sections'?
  unique([...$('list').querySelectorAll('details[open] [data-pick]')].map(b=>b.dataset.pick)):
  rows.slice(page*size,(page+1)*size).map(r=>r.key);
const searchHint=$('query').placeholder;
function selectedProjectPair(){
  if(picked.size!==2)return null;
  const keys=[...picked];
  return keys.every(k=>project(byId.get(k)))?keys:null;
}
function pickLabel(key,i){
  const r=byId.get(key),label=recordLabel(r);
  return '<button data-remove-pick="'+esc(key)+'" aria-label="Remove '+esc(r.kind+' / '+label)+'" title="Remove '+esc(label+' / '+sourceHint(r))+'">'+
    '<b>'+(i?'B':'A')+'</b><span>'+esc(label)+'</span><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 3l8 8M11 3l-8 8" fill="none" stroke="currentColor" stroke-width="1.7"/></svg></button>';
}
function updateSelection(){
  const keys=pageKeys(),checked=keys.filter(k=>picked.has(k)).length;
  const count=picked.size,projects=[...picked].filter(k=>project(byId.get(k))).length;
  $('selectionBar').hidden=$('workspace').hidden||(!count&&!rows.length);
  $('pickPage').checked=checked>0&&checked===keys.length;
  $('pickPage').indeterminate=checked>0&&checked<keys.length;
  $('pickPage').disabled=!keys.length;
  $('selectedTab').hidden=!count;
  $('selectedCount').textContent=count;
  $('compareSelected').disabled=count<2||(count>2&&view==='Selected'&&matrixMode&&rows.length===count);
  $('compareSelected').textContent=count>2?'Compare in matrix':'Compare selected';
  $('clearSelection').hidden=!count;
  $('selectionNames').innerHTML=count>2?
    '<strong>'+count+' selected</strong>'+small('Projects '+projects+' / Sessions '+(count-projects)):
    Array.from(picked,pickLabel).join('')+(count===2?'':small(count?'Select one more record to compare':'Check projects or sessions to compare'));
  document.querySelectorAll('[data-pick]').forEach(box=>{
    box.checked=picked.has(box.dataset.pick);
  });
}
function changeSelection(keys,checked,anchor=''){
  for(const key of keys){
    if(checked)picked.add(key);
    else picked.delete(key);
  }
  pickAnchor=anchor;
  if(view==='Selected'){
    if(!picked.size)view='All';
    render();
  }else updateSelection();
}
function pickRecord(key,checked,range){
  const keys=pageKeys(),a=keys.indexOf(pickAnchor),b=keys.indexOf(key);
  if(range&&a>=0&&b>=0)changeSelection(keys.slice(Math.min(a,b),Math.max(a,b)+1),checked,pickAnchor);
  else changeSelection([key],checked,key);
}
$('pickPage').onchange=e=>changeSelection(pageKeys(),e.target.checked);
$('workspace').onclick=e=>{
  const box=e.target;
  if(box.dataset.pick)pickRecord(box.dataset.pick,box.checked,e.shiftKey);
};
async function requestInventory(action,body,headers){
  let resp,d;
  try {
    resp=await fetch('/'+action,{method:'POST',headers:{'X-Inventory':'1',...headers},body});
    d=await resp.json();
  } catch(e) {
    if(!(e instanceof TypeError))throw e;
    const reading=action==='inventory'||action==='refresh';
    const outcome=reading?(data?'Showing the last inventory. ':''):'Save unconfirmed. Check the result before trying again. ';
    throw Error('Cannot reach Project library at '+location.host+'. '+outcome+
      'Check the local server. On Windows, double-click start-server.cmd in the project folder to start it. '+
      'Then click Refresh local in this tab.');
  }
  if(!resp.ok || d.error)throw Error(d.error || 'Could not read inventory.');
  return d;
}
async function load(action,body='',headers={}) {
  if (busy) return;
  busy=true;
  $('refresh').disabled=$('save').disabled=true;
  $('status').textContent=action==='import'?'Reading selected export locally...':'Updating inventory...';
  try {
    data=await requestInventory(action,body,headers);
    if(data.interfaces && !$('interface').options.length){
      $('interface').innerHTML='<option value="">Any interface</option>'+data.interfaces.map(n=>'<option>'+esc(n)+'</option>').join('');
    }
    byId=new Map(data.items.map(r=>[r.key,r]));
    organization.build();
    for(const k of picked)if(!byId.has(k))picked.delete(k);
    if(view==='Selected'&&!picked.size)view='All';
    data.items.forEach(indexRow);
    const prev=$('src').value;
    $('src').innerHTML='<option value="">All sources</option>'+data.sources.map(s=>'<option>'+esc(s.label)+'</option>').join('');
    $('src').value=data.sources.some(s=>s.label===prev)?prev:'';
    const n=data.totals;
    $('summary').textContent=n.Project+' projects / '+n.Session+' sessions / '+n.archiveArchived+' known archived / '+n.Unassigned+' unassigned / '+n.Unknown+' unknown membership';
    const now=Date.now();
    for(const s of data.sources)s.report=sourceReport(s,now);
    showStatus(action);
    if(action==='confirm'){
      $('visibilityDialog').close();
      if($('comparison').open)drawComparison($('comparison').dataset.other,$('comparison').dataset.first);
    }
    if(action==='manual'||action==='import') {
      matrixMode=false;
      clearFilters();
      view=action==='manual'?'Project':'Sources';
      selected=data.selected;
    }
    $('editor').close();
    render();
    return true;
  } catch(e) {
    if(!data)$('summary').textContent='Inventory unavailable.';
    $('status').textContent=$('error').textContent=$('whyError').textContent=e.message;
  } finally {
    busy=false;
    $('manual').disabled=$('import').disabled=!data;
    $('refresh').disabled=$('save').disabled=false;
  }
}

function clearFilters() {
  $('desktopGroup').value=$('companionFilter').value='';
  $('src').value=$('filter').value=$('query').value=$('interface').value=$('rating').value='';
  page=0;
}
function check(r) {
  if(!organization.matches(r))return false;
  const f=$('filter').value;
  if(matrixMode && $('rating').value){
    const name=$('interface').value;
    if(!data.interfaces.some(n=>(!name||name===n) && r.visibility[n]?.status===$('rating').value))return false;
  }
  if($('src').value && !srcs(r).includes($('src').value)) return false;
  if(f==='Reviewed') return !!r.review.decision;
  if(f==='Shared folder')return Object.values(r.related).flat().includes('Shared folder');
  if(f==='Similar names')return Object.values(r.related).flat().some(s=>s==='Same name'||s==='Similar name');
  if(['Refers to','Referred to by'].includes(f))return Object.values(r.related).flat().includes(f);
  if(f==='Archive unknown') return session(r) && r.archive==='Unknown';
  return !f || r.flags.includes(f) || (session(r) && (f===r.state || (f!=='Unknown' && f===r.archive)));
}
function inTab(r,t) {
  if(t==='Sections')return r.placements.some(p=>p.isDirect&&(!$('desktopGroup').value||p.id===$('desktopGroup').value));
  if(t==='Companions')return organization.companionMatch(r);
  if(t==='Selected')return picked.has(r.key);
  return t==='All' || r.kind===t || (t==='Review' && project(r) && (r.flags.length || r.review.decision));
}
function render() {
  if(!data)return;
  pickAnchor='';
  const q=searchQuery($('query').value);
  const found=data.items.filter(r=>matchesQuery(r,q) && check(r));
  $('nav').innerHTML=Object.entries(labels).map(([t,l])=>{
    const selection=t==='Selected';
    const count=selection?'<span id="selectedCount">'+picked.size+'</span>':
      ['Sources','Compare','Sections','Companions'].includes(t)?'':'<span>'+found.filter(r=>inTab(r,t)).length+'</span>';
    return '<button data-tab="'+t+'" '+(selection?'id="selectedTab" ':'')+'class="'+(view===t?'current':'')+
      '" aria-pressed="'+(view===t)+'">'+esc(l)+count+'</button>';
  }).join('');
  $('selectedTab').hidden=!picked.size;
  const scope={Selected:'Search selected records',Sections:'Search desktop sections and their entries',Companions:'Search projects by name, section or ID'}[view];
  $('query').placeholder=scope||searchHint;
  $('query').setAttribute('aria-label',scope||'Search all records');
  $('explore').hidden=view!=='Compare';
  $('searchbar').hidden=view==='Compare';
  $('selectionBar').hidden=$('workspace').hidden=$('filters').hidden=['Sources','Compare'].includes(view);
  const counting=$('sort').value.endsWith(' links');
  $('sortHint').hidden=!counting;
  const grouped=view==='Sections';
  $('views').hidden=grouped||!data.interfaces||$('workspace').hidden;
  organization.tools();
  $('listView').setAttribute('aria-pressed',!matrixMode);
  $('matrixView').setAttribute('aria-pressed',matrixMode);
  $('visibilityTools').hidden=$('matrix').hidden=!matrixMode;
  $('workspace').classList.toggle('matrixMode',matrixMode);
  $('list').hidden=$('detail').hidden=matrixMode;
  $('sources').hidden=view!=='Sources';
  if(view==='Compare'){graph.render();return}
  if(view==='Sources'){showSources();return}
  rows=found.filter(r=>inTab(r,view));
  rows.sort(recordOrder($('sort').value));
  const filteredSelection=view==='Selected'&&rows.length<picked.size;
  $('count').textContent=filteredSelection?rows.length+' of '+picked.size+' selected shown':rows.length+' results';
  $('showAllSelected').hidden=!filteredSelection;
  $('csv').disabled=!rows.length;
  if(page*size>=rows.length) page=0;
  $('pager').hidden=grouped;
  const subset=grouped?rows:rows.slice(page*size,page*size+size);
  if(!subset.some(r=>r.key===selected))selected=subset[0]?.key;
  $('pager').innerHTML='<button data-step="-1" '+(!page?'disabled':'')+'>Previous</button>Page '+(page+1)+' of '+Math.max(1,Math.ceil(rows.length/size))+'<button data-step="1" '+((page+1)*size>=rows.length?'disabled':'')+'>Next</button>';
  if(matrixMode){drawMatrix(subset,q);updateSelection();return}
  const row=r=>{
    const info=project(r)?r.linked.length+' linked':(counting?knownLinks(r)+' / ':'')+r.state;
    const line=session(r)?r.links.map(getName).join(', '):r.flags.join(' / ');
    return '<div class="resultRow'+(r.similar.length?' converge':'')+'">'+pickBox(r)+'<button class="record '+(r.key===selected?'selected':'')+'" data-id="'+esc(r.key)+'">'+icon(r)+
      '<span class="text"><b>'+highlightText(r.name,q)+'</b>'+recordInfo(r,line)+matchLines(r,q)+'</span><span class="end">'+
      esc(counting?info:r.review.decision || info)+small(date(recent(r)))+'</span></button></div>';
  };
  $('list').innerHTML=grouped?organization.sectionList(subset,row):subset.map(row).join('')||emptyResults();
  updateSelection();
  detail();
}
function evidence(r) {
  return r.observations.map(o=>{
    const s=data.sources[o.source];
    const lines=[o.via,o.name!==r.name?o.name:'',o.origin,o.account?'Account '+o.account:'',
      o.workspace?'Workspace '+o.workspace:'',o.repo?'Repository '+o.repo:'',o.hint?'Unverified '+o.hint:'',
      ...o.aliases.map(a=>'Legacy ID '+a),o.backing?'Refers to ChatGPT project '+o.backing:'',
      ...o.links.map(k=>'Project '+k),o.unassigned?'Explicitly unassigned':'',
      o.archived===null?'':o.archived?'Archived':'Active',o.updated?'Updated '+time(o.updated):''];
    return '<div class="box"><b>'+esc(s.label)+'</b>'+small(s.status+' / Checked '+time(s.checked))+
      small(freshness(s))+'<code>'+esc(lines.filter(Boolean).join('\n'))+'</code></div>';
  }).join('');
}
function summary(r) {
  const a=r.review;
  const membership={
    Unknown:'No project ID found. The sources do not say whether this conversation belongs to a project.',
    Unassigned:'A source explicitly reports no project assignment.',
    Conflict:'Project evidence disagrees. Check the IDs and sources below.'
  };
  return '<div class="tags">'+tag(r.interfaceLabel,r.family==='Codex'?'blue':'green')+tag(r.kind)+
    r.flags.map(f=>tag(f,'gold')).join('')+(session(r)?tag(r.state)+tag(r.archive==='Unknown'?'Archive unknown':r.archive):'')+'</div>'+
    '<h2>'+esc(r.name)+'</h2><code>'+esc(r.uid)+'</code>'+paths(r)+organization.placement(r)+
    (session(r)?'<div class="inspectLine"><button class="primary" data-inspect="'+esc(r.key)+'">Inspect conversation</button>'+
      small(membership[r.state]||'Linked to '+getName(r.links[0]))+'</div>':'')+
    (project(r)?'<div class="box"><b>'+r.linked.length+' linked sessions</b>'+small('Last linked activity / '+time(r.last))+
      small('Project updated / '+time(r.updated))+'</div>':'')+
    (a.decision?'<div class="box"><b>'+esc(a.decision)+'</b><p>'+esc([a.preferred?'Preferred - '+getName(a.preferred):'',a.aliases,a.notes].filter(Boolean).join('\n'))+'</p></div>':'');
}
const chatApp='ChatGPT App', codexApp='Codex App', chatWeb='ChatGPT Web';
const windowsCli='Codex CLI (Windows)', wslCli='Codex CLI (WSL)';
const cliPlatform={[windowsCli]:'windows',[wslCli]:'wsl'};
const sessionId=/^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i;

// Only a matching product and ID can supply a destination. Folder hints,
// similarly named projects and conversation pairs never participate.
function reopenPlan(r){
  const observations=r.observations.filter(o=>!o.referenceOnly);
  if(r.family==='Manual')return {routes:[],note:'Local entry only. Use your notes to locate the original.'};
  if(!observations.length)return {routes:[],note:'Only a reference to this ID was found. No listing to reopen.'};
  const source=o=>data.sources[o.source];
  const host=observations.find(o=>['windows','native'].includes(source(o).platform));
  const linux=observations.find(o=>source(o).platform==='wsl');
  const exact=session(r)&&sessionId.test(r.uid)&&r.key==='Session/'+r.family+'/'+r.uid;
  const origins=new Set();
  if(session(r))for(const o of observations){
    const platform=source(o).platform;
    if(r.family==='ChatGPT'){
      if([chatApp,chatWeb].includes(o.origin))origins.add(o.origin);
    }else if(r.family==='Codex'){
      if(o.origin==='Codex Desktop')origins.add(codexApp);
      if(['cli','codex_cli_rs','codex-tui'].includes(o.origin)){
        if(platform==='windows')origins.add(windowsCli);
        if(platform==='wsl')origins.add(wslCli);
      }
    }
  }
  const ranks={Confirmed:3,Expected:2,Possible:1};
  const routes=[];
  // The shared sidebar can list a Codex chat without supplying a ChatGPT reopen route.
  const names=r.family==='ChatGPT'?[chatApp,chatWeb]:[codexApp,windowsCli,wslCli,...(project(r)?[chatApp]:[])];
  for(const name of names){
    const cell=r.visibility?.[name];
    if(!cell||!ranks[cell.status]||cell.relatedOnly)continue;
    const platform=cliPlatform[name];
    const origin=origins.size===1&&origins.has(name);
    const route={name,origin,status:cell.status,label:name,rank:ranks[cell.status]+(origin?4:0)};
    if(platform){
      if(!session(r))continue;
      const obs=platform==='wsl'?linux:host;
      if(obs&&source(obs).platform===platform){
        const s=source(obs);
        route.profile=obs.source;
        route.home=s.location;
        if(platform==='wsl'&&s.distro)route.label+=' / '+s.distro;
        if(exact&&!['Archived','Conflict'].includes(r.archive)&&
            (platform==='windows'||['home','path'].includes(s.wslCli))){
          const exe=platform==='wsl'&&s.wslCli==='home'?'~/.local/bin/codex':'codex';
          route.command=exe+' resume '+r.uid;
        }
      }
    }else if(name===codexApp){
      if(host){
        route.profile=host.source;
        route.label+=' / '+source(host).label;
        if(exact)route.href='codex://threads/'+r.uid;
      }else if(linux){
        route.label+=' / '+source(linux).label;
        route.remote=true;
      }
    }else if(exact&&r.family==='ChatGPT'){
      if(name===chatWeb)route.href='https://chatgpt.com/c/'+r.uid+'?no_universal_links=1';
      if(name===chatApp&&data.chatgptLauncher)route.launch=true;
    }
    routes.push(route);
  }
  // On a tie prefer a direct target, then a profile we actually scanned.
  const direct=route=>route.href||route.launch||route.command?2:route.profile!==undefined?1:0;
  routes.sort((a,b)=>b.rank-a.rank||direct(b)-direct(a));
  let note='';
  if(!routes.length)note='No supported destination for this record. Check its source before continuing.';
  else if(session(r)&&!origins.size){
    if(r.family==='ChatGPT')note='App or Web origin unknown. Use the same account and workspace.';
    else{
      const labels=unique(observations.map(o=>o.origin));
      note=labels.length?'Other recorded origin - '+labels.join(', ')+'.':'Origin unknown. Ranked by visibility.';
    }
  }else if(origins.size>1)note='Origins differ across profiles. Check the profile before continuing.';
  return {routes,note};
}

function interfaceLabel(r){
  if(r.family==='Manual')return 'Local entry';
  const {routes:[first,second]}=reopenPlan(r);
  if(!first)return r.family+' (interface unknown)';
  if(r.family==='ChatGPT'&&!first.origin&&first.status===second?.status)
    return chatApp+' or '+chatWeb;
  return first.name;
}

function routeInstructions(r,route){
  const archived=r.archive==='Archived', conflict=r.archive==='Conflict';
  if(project(r)){
    return esc((route.remote?'Select the connected WSL host. ':'')+
      'Find the existing project "'+r.name+'" in Projects. Check its ID before using it.');
  }
  if(archived||conflict)return conflict?'Archive records disagree. Check history and archived chats first.':
    'Find this conversation in archived chats. Leave it archived to preserve its current state.';
  if(cliPlatform[route.name]){
    if(route.profile===undefined)return 'No matching ID in the scanned profile. Check the existing history manually.';
    const wsl=route.name===wslCli;
    const place=wsl?'Use the Linux CLI inside this distribution.':'Use Windows PowerShell.';
    const profile='<small>Check that CODEX_HOME matches this profile</small><code>'+esc(route.home)+'</code>';
    if(!route.command)return place+profile+small(wsl&&sessionId.test(r.uid)?
      'Linux launcher unverified. Check the installed CLI before resuming.':'No supported session ID for a resume command.');
    return place+profile+'<small>Manual resume only. Compatibility unverified.</small><code class="resumeCommand">'+esc(route.command)+'</code>';
  }
  const linked=r.state==='Linked'&&byId.get(r.links[0]);
  const location=linked&&linked.observations.some(o=>!o.referenceOnly)?' under "'+linked.name+'"':' in history';
  const find=route.remote?'Check this title on the connected WSL host. Desktop access is unverified.':
    'Find this title'+location+'.';
  return esc(find)+(route.href||route.launch?' Or choose <strong>Inspect conversation</strong> &gt; <strong>Open in '+esc(route.name)+'</strong>.':'');
}

function reopen(r){
  const {routes,note}=reopenPlan(r);
  return '<section class="section reopen"><h3>How to reopen</h3>'+(note?small(note):'')+
    routes.map((route,i)=>{
      const heading='<b class="routeLabel">'+esc(route.label)+'</b>'+badge(route.status);
      const body='<div class="routeSteps">'+routeInstructions(r,route)+'</div>';
      return i?'<details class="route"><summary>Alternative - '+heading+'</summary>'+body+'</details>':
        '<div class="route firstRoute"><small>'+(route.origin?'Recorded origin':'First choice by visibility')+
        '</small><div class="row">'+heading+'</div>'+body+'</div>';
    }).join('')+
    (routes.length?small('If the original is missing, stop and check the account or profile. Do not create a replacement.'):'')+
    '</section>';
}
function detail() {
  const r=byId.get(selected);
  $('detail').scrollTop=0;
  if(!r){$('detail').innerHTML='<p>Select a record to inspect its evidence.</p>';return}
  const related=Object.entries(r.related).filter(([id])=>!r.similar.includes(id)&&!r.pairs.includes(id)).map(([id,why])=>
    '<div class="row match"><div>'+link(id)+small(recordMeta(byId.get(id))+' / '+why.join(' / '))+'</div><button data-compare="'+esc(id)+'">Compare</button></div>').join('');
  const linked=r.linked.map(k=>byId.get(k)).sort(recordOrder($('sort').value)).map(t=>t.key);
  const matches=matchLines(r,searchQuery($('query').value),true);
  $('detail').innerHTML=summary(r)+sectionMove.controls(r)+(matches?'<div class="box"><b>Search matches</b>'+matches+'</div>':'')+
    (project(r)?'<button class="compact graphStart" data-map="'+esc(r.key)+'">Compare conversations</button>':'')+
    organization.companions(r)+
    '<div class="section row"><div>'+esc(sourceHint(r))+small('Checked '+time(data.sources[r.observations[0].source].checked))+'</div><button id="edit">Review &amp; notes</button></div>'+
    visibilitySummary(r)+reopen(r)+
    (r.links.length?'<h3>'+r.state+' project IDs</h3>'+r.links.map(link).join(''):'')+
    (related?'<div class="section"><h3>Related records</h3>'+related+'</div>':'')+
    (project(r)?'<div class="section"><h3>Linked sessions ('+linked.length+')</h3>'+
      (linked.map(id=>'<div class="match">'+link(id)+small(date(byId.get(id).updated)+' / '+byId.get(id).observations.filter(o=>o.links.includes(r.uid)).map(o=>o.via).join(', '))+'</div>').join('')||
       '<p>No confirmed links in this inventory. Coverage may be incomplete.</p>')+'</div>':'')+
    (r.hints.length?'<details><summary>Folder hints ('+r.hints.length+')</summary><p>Same folder or a subfolder. Membership unconfirmed.</p>'+r.hints.map(id=>link(id)+paths(byId.get(id))).join('')+'</details>':'')+
    '<div class="section"><h3>Source evidence</h3>'+evidence(r)+'</div>';
}
function drawComparison(other,first=selected){
  $('comparison').dataset.first=first;
  $('comparison').dataset.other=other;
  const projects=[first,other].every(id=>project(byId.get(id)));
  $('graphPair').hidden=!projects;
  $('pair').innerHTML=[first,other].map(id=>{
    const r=byId.get(id);
    const why=r.related[id===first?other:first]||[];
    return '<article>'+summary(r)+why.map(reason=>tag(reason)).join(' ')+(projects?'<p><button data-prefer="'+esc(id)+'">Prefer this project</button></p>':'')+visibilitySummary(r)+reopen(r)+evidence(r)+'</article>';
  }).join('');
}
function sourceBadges(s){
  return s.report.badges.map(b=>tag(b,{warning:'gold',info:'blue',normal:'green'}[s.report.tone])).join(' ');
}
function sourceCard(s,i){
  const {tone,tips,actions}=s.report;
  const advice=tips.length?'<div class="sourceAdvice"><strong>What to do</strong>'+
    tips.map(t=>'<p>'+esc(t)+'</p>').join('')+
    actions.map(a=>'<button class="compact" data-source-action="'+a+'">'+
      (a==='import'?'Import export':'Refresh local')+'</button>').join('')+'</div>':'';
  const timestamps=skippedScan(s)?'':small([
    s.fileTime?'Scanned '+time(s.checked):importedSource(s)?'':'Checked '+time(s.checked),freshness(s)
  ].filter(Boolean).join(' / '));
  return '<article class="sourceCard '+tone+'" id="source-'+i+'" tabindex="-1">'+
    '<div class="row"><h2>'+esc(s.label)+'</h2><div>'+sourceBadges(s)+'</div></div>'+
    timestamps+advice+'<code>'+esc(s.location)+'</code>'+
    (s.notes.length?'<details><summary>Scan details</summary>'+s.notes.map(n=>'<p>'+esc(n)+'</p>').join('')+'</details>':'')+
    (s.origins?'<h3>Recorded session origins</h3><p>Originator when known, otherwise the source field. These rows are included above.</p>'+
      '<div class="scroll"><table><thead><tr><th>Origin</th><th>Sessions</th><th>Linked</th><th>Unassigned</th><th>Unknown link</th><th>Archived</th></tr></thead><tbody>'+
      Object.entries(s.origins).map(([n,v])=>'<tr><td>'+esc(n)+'</td><td>'+v.Session+'</td><td>'+v.Linked+'</td><td>'+v.Unassigned+'</td><td>'+v.Unknown+'</td><td>'+v.archiveArchived+'</td></tr>').join('')+'</tbody></table></div>':'')+'</article>';
}
function showSources(){
  const cols=['Project','Session','Linked','Unassigned','Unknown','Conflict','archiveArchived','archiveUnknown','archiveConflict'];
  const tableRow=(s,i)=>'<tr class="'+(s.report?s.report.tone:'total')+'"><td>'+
    (s.report?'<button class="link" data-source-index="'+i+'">'+esc(s.label)+'</button>':'Distinct total')+
    '</td><td>'+(s.report?sourceBadges(s):'')+'</td>'+cols.map(c=>'<td>'+
    (skippedScan(s)?'-':s[c])+'</td>').join('')+'</tr>';
  $('sources').innerHTML='<article id="sourceCoverage" tabindex="-1"><div class="row"><h2>Source coverage</h2><button data-map-sources>Compare sources</button></div>'+
    '<p>Select a source for guidance and scan details. The total counts each product and ID once, including records found in multiple sources.</p>'+
    '<div class="scroll"><table><thead><tr><th>Source</th><th>Status</th><th>Projects</th><th>Sessions</th><th>Linked</th><th>Unassigned</th><th>Unknown link</th><th>Conflict</th><th>Archived</th><th>Archive unknown</th><th>Archive conflict</th></tr></thead><tbody>'+
    data.sources.map(tableRow).join('')+tableRow(data.totals)+'</tbody></table></div>'+
    '<p>No live web access. Archived counts are lower bounds. A dash means coverage is unavailable or excluded.</p></article>'+
    data.sources.map(sourceCard).join('');
}

function edit(action,preferred=''){
  mode=action;
  const r=byId.get(selected),a=r?.review||{};
  $('heading').textContent={manual:'Add local project',review:'Review record',import:'Import account export',web:'Record Web check'}[mode];
  $('save').textContent=mode==='import'?'Import locally':'Save locally';
  $('error').textContent='';
  const input=(label,name,val='',req='')=>'<label>'+label+'<input name="'+name+'" '+req+' value="'+esc(val)+'"></label>';
  const choices=(label,name,values,current)=>'<label>'+label+'<select name="'+name+'">'+
    values.map(([v,text])=>'<option value="'+v+'" '+(v===current?'selected':'')+'>'+text+'</option>').join('')+'</select></label>';
  if(mode==='web'){
    const p=byId.get(preferred), c=p.visibility[chatWeb];
    $('form').dataset.webProject=p.key;
    $('fields').innerHTML='<h3>'+esc(p.name)+'</h3><code>'+esc(p.uid)+'</code>'+
      '<p>Check this project in the same account and workspace on <a href="https://chatgpt.com/" target="_blank" rel="noopener noreferrer">ChatGPT Web</a>. Expand it to check for chats.</p>'+
      (c.seen?small('Last check / '+time(c.seen)+' / '+[c.web?.chats,c.web?.pin].filter(Boolean).join(' / ')):'')+
      choices('What did the project show?','chats',[['','Chats not checked'],['Chats shown','Chats shown'],['No chats shown','No chats shown']])+
      choices('Web sidebar','pin',[['','Pin not checked'],['Pinned','Pinned'],['Not pinned','Not pinned']])+
      '<p>Saving replaces your previous Web check for this ID. It leaves the project, chats and pins unchanged.</p>'+
      '<label class="pickBox"><input type="checkbox" required> I saw this project on ChatGPT Web</label>';
  }
  if(mode==='manual')$('fields').innerHTML=input('Project name','name','','required maxlength="240"')+input('Folder','folder')+input('Account or workspace','scope');
  if(mode==='import')$('fields').innerHTML='<p>Use an account ZIP or recognized JSON or JSONL file. The same label replaces its previous import, including when the new export is partial. Use a different label to keep both.</p>'+
    input('Account / workspace label','scope','','required maxlength="100"')+'<label>Export file<input type="file" name="file" accept=".zip,.json,.jsonl" required></label><p>Only inventory metadata is retained. The file stays on this computer.</p>';
  if(mode==='review'){
    const pref=preferred||a.preferred;
    const projects=data.items.filter(project);
    $('fields').innerHTML='<p>'+esc(r.name)+'</p><label>Decision<select name="decision">'+
      ['Unreviewed','Keep','Separate','Consolidate','Revisit'].map(v=>'<option '+(v===a.decision?'selected':'')+'>'+v+'</option>').join('')+
      '</select></label>'+
      (organization.eligible(r)?choices('Companion plan','companion',[['','Undecided'],['Find companion','Find companion'],['Standalone','Standalone']],a.companion):'')+
      '<div class="row"><label for="preferred">Preferred project</label>'+
      '<select id="preferenceOrder" aria-label="Preferred project order"><option>Name A-Z</option><option>Name Z-A</option></select></div>'+
      '<select id="preferred" name="preferred"></select>'+
      input('Aliases','aliases',a.aliases)+'<label>Notes<textarea name="notes" maxlength="8000">'+esc(a.notes)+'</textarea></label><p>Decisions are local. No source records will change.</p>';
    function preferences(current){
      const picker=$('preferred');
      picker.replaceChildren(new Option('None',''));
      if(current&&!byId.has(current))picker.add(new Option('Missing / '+current,current));
      for(const p of projects.sort(recordOrder($('preferenceOrder').value)))
        picker.add(new Option(recordLabel(p),p.key));
      picker.value=current||'';
    }
    preferences(pref);
    $('preferenceOrder').onchange=()=>preferences($('preferred').value);
  }
  $('editor').showModal();
}
$('form').onsubmit=e=>{
  e.preventDefault();
  const values=Object.fromEntries(new FormData(e.target));
  if(mode==='web'){
    load('confirm',JSON.stringify({key:e.target.dataset.webProject,interface:chatWeb,seen:true,web:values}));
    return;
  }
  if(mode==='import')load(mode,values.file,{'X-File':encodeURIComponent(values.file.name),'X-Scope':encodeURIComponent(values.scope)});
  else load(mode,JSON.stringify({...values,key:selected}));
};
function csv(){
  const quote=x=>{
    let v=String(x??'');
    if(/^[\s\x00-\x1f]*[=+@-]/.test(v))v="'"+v;
    return '"'+v.replaceAll('"','""')+'"';
  };
  const interfaces=data.interfaces||[];
  const table=[['Type','Product','Name','ID','Sources','Checked','Folders','Repositories','Membership','Project IDs','Linked sessions','Archive','Last activity','Decision','Preferred','Aliases','Notes','Evidence',
    'Desktop placement','Companion plan','Linked project records','Convergence candidates','Web chats observed','Web pin observed','Web checked',
    ...interfaces.flatMap(n=>[n,n+' basis',n+' reason'])],
    ...rows.map(r=>[r.kind,r.family,r.name,r.uid,sources(r),unique(r.observations.map(o=>data.sources[o.source].checked)).join(' | '),
      r.folders.join(' | '),unique(r.observations.map(o=>o.repo)).join(' | '),session(r)?r.state:'',r.links.join(' | '),
      project(r)?r.linked.length:'',session(r)?r.archive:'',recent(r),r.review.decision,r.review.preferred,r.review.aliases,r.review.notes,
      r.observations.map(o=>o.via).join(' | '),r.placements.map(p=>p.label).join(' | '),r.review.companion,
      r.pairs.join(' | '),r.similar.join(' | '),r.visibility[chatWeb].web?.chats,r.visibility[chatWeb].web?.pin,r.visibility[chatWeb].seen,
      ...interfaces.flatMap(n=>{
        const v=r.visibility[n];
        return v?[v.status,basis(v),(v.seen?'Automatic rating / '+v.estimate+'. ':'')+v.reason]:['','',''];
      })])];
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\ufeff',table.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  a.download='Inventory-'+view+'.csv';
  a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$('query').oninput=()=>{
  if(!['Selected','Sections','Companions'].includes(view)){
    view='All';
    $('src').value=$('filter').value='';
  }
  page=0;selected='';render();
};
for(const id of ['src','filter','sort','desktopGroup','companionFilter','interface','rating'])$(id).onchange=()=>{
  page=0;selected='';
  const f=$('filter').value;
  if(id==='filter'&&!['Selected','Sections','Companions'].includes(view)){
    if(['Active','Archived','Unassigned','Linked','Unknown','Archive unknown','Conflict'].includes(f))view='Session';
    if(['Low count','Shared folder','Refers to','Referred to by'].includes(f))view='Project';
  }
  render();
};
document.onkeydown=e=>{if(e.key==='/'&&!document.querySelector('dialog[open]')&&!e.target.matches('input,select,textarea')){e.preventDefault();$(view==='Compare'?'groupQuery':'query')?.focus()}};
// Older browsers without closedby report backdrop clicks on the dialog itself.
// Check both ends of the click so padding and drags from inside are safe.
for(const dialog of document.querySelectorAll('dialog[closedby="any"]')){
  if('closedBy' in dialog)continue;
  let startedOutside=false;
  const outside=e=>{
    const r=dialog.getBoundingClientRect();
    return e.target===dialog&&(e.clientX<r.left||e.clientX>=r.right||e.clientY<r.top||e.clientY>=r.bottom);
  };
  dialog.addEventListener('pointerdown',e=>{startedOutside=outside(e)});
  dialog.addEventListener('click',e=>{
    if(startedOutside&&outside(e))dialog.close();
    startedOutside=false;
  });
}
document.onclick=e=>{
  const b=e.target.closest('button');
  if(!b || busy)return;
  const d=b.dataset;
  if(b.id==='prepareMove'){sectionMove.prepare(byId.get(selected));return}
  if('sourceIndex' in d||'showSources' in d){
    if(view!=='Sources'){
      view='Sources';page=0;selected='';matrixMode=false;
      render();
    }
    const target=$('source-'+d.sourceIndex)||$('sourceCoverage');
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'start'});
    return;
  }
  if(d.sourceAction==='import'){edit('import');return}
  if(d.sourceAction==='refresh'){
    b.disabled=true;
    b.textContent='Refreshing...';
    load('refresh').finally(()=>{
      // A successful scan replaces this card. On failure keep the retry here.
      if(b.isConnected){
        b.disabled=false;
        b.textContent='Refresh local';
        $('status').scrollIntoView({block:'center'});
      }
    });
    return;
  }
  if((d.id||d.open)&&(e.ctrlKey||e.metaKey||e.shiftKey)){
    const key=d.id||d.open;
    pickRecord(key,!picked.has(key),e.shiftKey);return;
  }
  if(d.removePick||b.id==='clearSelection'){
    changeSelection(d.removePick?[d.removePick]:[...picked],false);return;
  }
  if(d.tab==='Selected'||b.id==='showAllSelected'||(b.id==='compareSelected'&&picked.size>2)){
    // Only the explicit full-selection actions should remove the current search.
    if(d.tab!=='Selected')clearFilters();
    view='Selected';page=0;selected='';
    if(b.id==='compareSelected')matrixMode=true;
    render();$(matrixMode?'matrix':'list').scrollTop=0;return;
  }
  if(b.id==='compareSelected'){
    const [first,other]=picked;
    if(selectedProjectPair())graph.open('projects');
    else{
      drawComparison(other,first);
      $('comparison').showModal();
    }
    return;
  }
  if(d.tab==='Compare'){
    const [first]=picked;
    if(picked.size===1&&project(byId.get(first))){graph.open('projects',first);return}
    if(selectedProjectPair()||$('query').value.trim()){graph.open('projects');return}
  }
  if(d.tab){
    view=d.tab;page=0;selected='';
    if(['Sources','Compare','Sections'].includes(view))matrixMode=false;
    render();
  }
  if('compareGroups' in d){graph.open('sections',$('desktopGroup').value);return}
  if('converge' in d){
    $('filter').value=$('filter').value==='Similar names'?'':'Similar names';
    page=0;selected='';render();return;
  }
  if(d.webCheck){edit('web',d.webCheck);return}
  if(b.id==='matrixView'){matrixMode=true;render()}
  if(d.linked){
    $('visibilityDialog').close();
    if($('comparison').open)$('comparison').close();
    $('conversation').close();
    matrixMode=false;
  }
  if(b.id==='listView'||d.open){
    matrixMode=false;
    if(d.open)selected=d.open;
    const keep=selected;
    render();
    const index=rows.findIndex(r=>r.key===keep);
    if(index>=0){
      page=Math.floor(index/size);selected=keep;render();
      document.querySelector('.selected')?.scrollIntoView({block:'nearest'});
    }
  }
  if(d.why)showWhy(d.row,d.why);
  if(d.inspect){
    if(typeof reader==='undefined'||typeof reader.open!=='function'){
      b.disabled=true;
      const error=document.createElement('p');
      error.setAttribute('role','alert');
      error.textContent='The conversation reader failed to load. Restart the local manager and reload this page.';
      b.after(error);
    }else reader.open(byId.get(d.inspect));
  }
  if(b.id==='legend'||'guide' in d)showGuide();
  if(b.id==='closeWhy')$('visibilityDialog').close();
  if(b.id==='confirmSeen'){
    const seen=!byId.get(d.row).visibility[d.interface].seen;
    load('confirm',JSON.stringify({key:d.row,interface:d.interface,seen}));
  }
  if(d.id){selected=d.id;document.querySelectorAll('.record').forEach(x=>x.classList.toggle('selected',x===b));detail()}
  if(d.step){page+=Number(d.step);render();$(matrixMode?'matrix':'list').scrollTop=0}
  if('reset' in d){
    clearFilters();
    if(!['Sections','Companions'].includes(view))view='All';
    render();
  }
  if(d.go||d.linked){
    const key=d.go||d.linked;
    $('conversation').close();
    clearFilters();selected=key;view=byId.get(key).kind;
    render();page=Math.floor(rows.findIndex(r=>r.key===key)/size);selected=key;render();
    document.querySelector('.selected')?.scrollIntoView({block:'nearest'});
  }
  if(d.compare){
    drawComparison(d.compare);
    $('comparison').showModal();
  }
  if(d.map||b.id==='graphPair'){
    $('comparison').close();
    graph.open('projects',d.map||selected,d.map?'':$('comparison').dataset.other);
  }
  if('mapSources' in d)graph.open('sources');
  if(b.id==='exitConversation')$('conversation').close();
  if(d.prefer){$('comparison').close();edit('review',d.prefer)}
  if(b.id==='close')$('comparison').close();
  if(b.id==='cancel')$('editor').close();
  if(b.id==='refresh')load('refresh');
  if(b.id==='edit')edit('review');
  if(['import','manual'].includes(b.id))edit(b.id);
  if(b.id==='csv')csv();
};
function openMatrixLink(){
  const area={'#sections':'Sections','#companions':'Companions'}[location.hash];
  if(area){clearFilters();view=area;selected='';matrixMode=false;render();return}
  const group={'#compare':'projects','#compare-sources':'sources','#compare-sections':'sections'}[location.hash];
  if(group){graph.open(group);return}
  const tab={'#visibility-projects':'Project','#visibility-sessions':'Session'}[location.hash];
  if(!tab)return;
  clearFilters();
  view=tab;
  selected='';
  matrixMode=true;
  render();
}
window.addEventListener('hashchange',openMatrixLink);
organization.init();
sectionMove.init();
openMatrixLink();
load('inventory');
