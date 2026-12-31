'use strict';
// One interpretation of the desktop settings for Inventory, CSV and Compare.
// The Web is never scanned. A name match never contributes a project ID.
const organization=(()=>{
  let groups=[];
  const collapsed=new Set();
  const webProject=r=>project(r)&&r.family==='ChatGPT';
  const checkedWeb=r=>r.visibility[chatWeb];
  const pairReasons=['Refers to','Referred to by'];
  const nameReasons=['Same name','Similar name'];
  const related=(r,why)=>Object.keys(r.related).filter(k=>r.related[k].some(v=>why.includes(v)));
  const named=r=>r.observations.some(o=>!o.referenceOnly);
  const plan=r=>r.review.companion||'';
  const count=(n,noun)=>n+' '+noun+(n===1?'':noun.endsWith('match')?'es':'s');
  function build(){
    groups=[];
    const listed=new Set();
    const sections=data.sources.flatMap(s=>s.sections||[]);
    for(const r of data.items){
      r.placements=[];
      r.pairs=related(r,pairReasons);
      r.similar=related(r,nameReasons).sort((a,b)=>byName(byId.get(a),byId.get(b)));
    }
    function group(id,name,direct,missing=0,other=false){
      const projects=direct.filter(k=>project(byId.get(k))).sort((a,b)=>byName(byId.get(a),byId.get(b)));
      const chats=direct.filter(k=>session(byId.get(k)));
      const ids=new Set(chats);
      const note=other?count(projects.length,'project')+' outside the recorded groups. Calculated locally.':
        count(projects.length,'project')+' / '+count(chats.length,'individual chat')+(missing?' / '+missing+' unresolved items':'');
      const g={id,name,projects,ids,note,direct:new Set(direct),other,missing};
      groups.push(g);
      for(const k of projects){
        for(const chat of byId.get(k).linked)if(!other||!listed.has(chat))ids.add(chat);
      }
      for(const k of [...projects,...ids]){
        const r=byId.get(k),isDirect=g.direct.has(k);
        const via=!isDirect?' via project':'';
        const label=other?name:id==='pinned'?(isDirect?'Pinned on desktop':'Via pinned project'):'Section - '+name+via;
        r.placements.push({id,name,label,other,isDirect});
      }
    }
    for(const s of sections){
      const direct=unique(s.keys.filter(k=>byId.has(k)));
      for(const k of direct)listed.add(k);
      group(s.id,s.name,direct,s.missing);
    }
    if(data.sources.some(s=>Array.isArray(s.sections))){
      const other=data.items.filter(r=>project(r)&&!listed.has(r.key)&&
        r.observations.some(o=>['local-projects','sidebar'].includes(o.desktop)));
      group('other','Other desktop projects',other.map(p=>p.key),0,true);
    }
    const picker=$('desktopGroup'), previous=picker.value;
    picker.replaceChildren(new Option('All desktop sections',''));
    for(const g of groups)picker.add(new Option(g.name,g.id));
    if(groups.some(g=>g.id===previous))picker.value=previous;
    picker.hidden=!groups.length;
  }
  function matches(r){
    const group=$('desktopGroup').value;
    if(group&&!r.placements.some(p=>p.id===group))return false;
    return true;
  }
  const eligible=r=>project(r)&&['Codex','ChatGPT'].includes(r.family)&&named(r);
  function companionMatch(r){
    if(!eligible(r))return false;
    const web=webProject(r),c=checkedWeb(r);
    switch($('companionFilter').value){
      case 'Name matches without a link':return r.similar.some(k=>!r.pairs.includes(k));
      case 'Linked by ID':case 'No ChatGPT link':case 'No Codex link':case 'ChatGPT ID only':
        return pairStatus(r)===$('companionFilter').value;
      case 'Check on Web':return web&&!c.seen;
      case 'Check in app':return web&&!r.visibility[chatApp].seen;
      case 'Zero linked ChatGPT chats':return web&&!r.linked.length;
      case 'Web shows no chats':return web&&c.web?.chats==='No chats shown';
      case 'Pinned on Web':return web&&c.web?.pin==='Pinned';
      case 'Find companion':case 'Standalone':return plan(r)===$('companionFilter').value;
      default:return true;
    }
  }
  function pairStatus(r){
    if(r.pairs.length)return 'Linked by ID';
    if(webProject(r))return 'No Codex link';
    return r.observations.some(o=>o.backing)?'ChatGPT ID only':'No ChatGPT link';
  }
  function labels(r){
    const tags=r.placements.filter(p=>!p.other).map(p=>tag(p.label,'sectionLabel'));
    if(r.similar.length)tags.push(tag('Review for convergence','gold'));
    if(view==='Companions'&&eligible(r)){
      tags.push(tag(pairStatus(r),r.pairs.length?'green':''));
      if(webProject(r)){
        const c=checkedWeb(r);
        tags.push(tag(c.seen?'Web checked':'Check on Web','blue'));
        if(c.web?.chats)tags.push(tag(c.web.chats));
        if(c.web?.pin)tags.push(tag('Web / '+c.web.pin));
      }
      if(plan(r))tags.push(tag(plan(r),'green'));
    }
    return tags.length?'<span class="orgTags">'+tags.join('')+'</span>':'';
  }
  function placement(r){
    if(!r.placements.length)return '';
    return '<div class="placements"><b>Desktop</b> '+r.placements.map(p=>{
      if(p.other)return 'Other desktop projects (calculated)';
      if(!p.isDirect)return esc(p.name)+' via project '+esc(getName(r.links[0]));
      return p.id==='pinned'?'Pinned directly':'Section - '+esc(p.name);
    }).join(' / ')+'</div>';
  }
  function companions(r){
    if(!project(r))return '';
    const web=webProject(r);
    const check=(p,iface)=>'<button class="compact" data-why="'+iface+'" data-row="'+esc(p.key)+'">'+
      iface+' / '+esc(p.visibility[iface].status)+'</button>';
    const webEvidence=p=>{
      const c=checkedWeb(p);
      const detail=[c.web?.chats,c.web?.pin].filter(Boolean);
      return '<div class="webEvidence">'+small(c.seen?'Web checked '+time(c.seen)+(detail.length?' / '+detail.join(' / '):''):
        'Web unchecked. Expand the existing project on ChatGPT Web to check its chats and pin.')+
        '<div class="actions">'+check(p,chatApp)+check(p,chatWeb)+
        (data.webChecks?'<button class="compact" data-web-check="'+esc(p.key)+'">'+(c.seen?'Update Web check':'Record Web check')+'</button>':'')+
        '</div></div>';
    };
    const others=unique([...r.pairs,...r.similar]);
    const cards=others.map(k=>{
      const p=byId.get(k),reasons=r.related[k],paired=r.pairs.includes(k);
      const reason=[...pairReasons,...nameReasons].filter(v=>reasons.includes(v)).join(' / ');
      const counts=paired?'<div class="pairCounts">'+(web?[p,r]:[r,p]).map(x=>
        '<span>'+esc(x.family)+' <strong>'+x.linked.length+'</strong></span>').join('')+' linked chats</div>':'';
      return '<div class="companionRow"><div class="row"><div>'+link(k)+small(recordMeta(p)+(paired?'':' / '+count(p.linked.length,'linked session')))+
        small(reason+(paired?' / Exact ID':' / Name only'))+'</div>'+
        '<button class="compact" data-compare="'+esc(k)+'">Compare</button></div>'+
        counts+
        (paired&&webProject(p)&&named(p)?webEvidence(p):'')+'</div>';
    }).join('');
    if(!eligible(r)&&!cards)return '';
    const guidance=web?'Check the same project in ChatGPT App and Web. A separate Codex project is optional.':
      (r.observations.some(o=>o.backing)?'A ChatGPT ID was recorded. Check the original account or workspace before creating anything.':
      'Check Web for an existing project first. Local work can stay in Codex.');
    return '<section class="section companions"><div class="row"><h3>Companions</h3>'+
      (eligible(r)?tag(pairStatus(r),r.pairs.length?'green':''):'')+'</div>'+
      (r.pairs.length?small('Codex stores the ID of its ChatGPT companion. The link alone does not put local conversations on Web. Counts include only project assignments found in this inventory.'):'')+
      (plan(r)?small('Local plan / '+plan(r)):'')+
      (eligible(r)&&!r.pairs.length&&!plan(r)?small(guidance):'')+
      (web&&named(r)?webEvidence(r):'')+
      (r.similar.length?'<div class="convergence"><b>Review for convergence</b> / '+count(r.similar.length,'name match')+
        '<small>Compare the conversations before deciding. Similar names alone do not establish a link.</small></div>':'')+
      cards+'</section>';
  }
  function tools(){
    const sections=view==='Sections', audit=view==='Companions';
    $('companionFilter').hidden=!audit;
    $('organizationTools').hidden=!sections&&!audit;
    $('pickScope').textContent=sections?'Select expanded rows':'Select page';
    if(sections){
      $('organizationTools').innerHTML='<div><b>Desktop sections</b><p>Expand a group to see its projects and individual chats. '+
        'Choose a section above, then Sessions, to include its project conversations. Web placement is tracked separately.</p></div>'+
        (groups.length>1?'<button class="compact" data-compare-groups>Compare sections</button>':'');
    }else if(audit){
      const projects=data.items.filter(eligible);
      const links=projects.reduce((n,p)=>n+p.pairs.filter(k=>p.related[k].includes('Refers to')).length,0);
      const nameOnly=projects.reduce((n,p)=>n+p.similar.filter(k=>eligible(byId.get(k))&&p.key<k&&!p.pairs.includes(k)).length,0);
      $('organizationTools').innerHTML='<div><b>Whole inventory / '+count(links,'ID link')+' / '+count(nameOnly,'name-only pair')+'</b>'+
        '<p>Each project record has its own row. A ChatGPT project can serve both Web and desktop. Check for an existing companion before creating another.</p></div>'+
        '<button class="compact" data-converge aria-pressed="'+($('filter').value==='Similar names')+'">Review for convergence</button>';
    }
  }
  function sectionList(records,row){
    if(!groups.length)return '<div class="empty">No desktop section data. Check the desktop scan in Sources.</div>';
    const shown=groups.filter(g=>!$('desktopGroup').value||$('desktopGroup').value===g.id);
    const parts=shown.map(g=>{
      const members=records.filter(r=>g.direct.has(r.key));
      if(!members.length&&!g.missing&&g.direct.size)return '';
      const expanded=!collapsed.has(g.id)||!!$('query').value.trim();
      return '<details class="desktopSection" data-group="'+esc(g.id)+'" '+(expanded?'open':'')+'><summary>'+
        '<strong>'+esc(g.name)+'</strong> <span>'+count(members.length,'record')+
        ' / '+count(g.ids.size,'chat')+' total</span></summary>'+
        (g.other?small('Calculated from desktop projects outside custom sections and pins.'):
          g.missing?small(g.missing+' additional items could not be matched.'):'')+
        members.map(row).join('')+'</details>';
    });
    return parts.join('')||emptyResults();
  }
  function init(){
    $('list').addEventListener('toggle',e=>{
      if(view!=='Sections'||!e.target.matches('[data-group]'))return;
      const id=e.target.dataset.group;
      if(e.target.open)collapsed.delete(id);else collapsed.add(id);
      updateSelection();
    },true);
  }
  return {build,matches,eligible,companionMatch,placement,labels,companions,tools,sectionList,init,
    groups:()=>groups};
})();

// Manager cannot call the native project-section tool. Prepare a single, ID-only
// request, keep a comparison snapshot in this tab and check a fresh scan afterward.
const sectionMove=(()=>{
  const uuid=/^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i;
  const sectionId=g=>g.id.slice(g.id.lastIndexOf('/')+1);
  const scope=g=>g.id.slice(0,g.id.lastIndexOf('/'));
  let plan;
  function inspect(r){
    if(!r||!project(r))return {reason:'The selected project is missing.'};
    const local=r.family==='Codex';
    const obs=r.observations.filter(o=>!o.referenceOnly&&
      (local?o.desktop==='local-projects':r.family==='ChatGPT'&&o.desktop==='sidebar'));
    if(!obs.length)return {reason:'No desktop listing found. Check the project in the desktop app and refresh.'};
    // Desktop list_projects can use the original key from local-projects even
    // when the inventory uses a newer app-server ID. Never match by display name.
    const aliases=unique(obs.flatMap(o=>o.aliases));
    const nativeId=local&&aliases.length?aliases[0]:r.uid;
    if(aliases.length>1||!(local?uuid.test(nativeId):/^g-p-[a-f\d]{32}$/i.test(nativeId)))
      return {reason:'No unambiguous desktop project ID. Verify the project in the app.'};
    const accounts=unique(obs.map(o=>o.account));
    const placed=r.placements.filter(p=>!p.other&&p.isDirect);
    if(placed.some(p=>p.id==='pinned'))return {reason:'This project is pinned. Check its pin in the desktop app before changing sections.'};
    if(placed.length>1||accounts.length>1)return {reason:'Multiple placements or accounts found. Check the desktop sidebar first.'};
    const custom=organization.groups().filter(g=>!g.other&&g.id!=='pinned');
    const valid=custom.filter(g=>g.id.includes('/')&&uuid.test(sectionId(g))&&(!accounts.length||scope(g)===accounts[0]));
    if(new Set(valid.map(scope)).size>1)return {reason:'Several desktop accounts have sections. The project account is unclear.'};
    const from=placed[0]&&valid.find(g=>g.id===placed[0].id);
    if(placed.length&&!from)return {reason:'Current section could not be identified. Check the desktop sidebar.'};
    const targets=valid.filter(g=>g!==from&&custom.filter(v=>sectionId(v)===sectionId(g)).length===1);
    return {key:r.key,name:r.name,kind:local?'local Codex':'ChatGPT',nativeId,from,targets,
      account:accounts[0]||'',links:[...r.linked].sort(),checked:data.sources[obs[0].source].checked};
  }
  function controls(r){
    if(!project(r))return '';
    const info=inspect(r);
    const why=info.reason||(!info.targets.length?(info.from?'Already in '+info.from.name+'. No other eligible custom section was found.':
      'No eligible desktop section found. Check your sections in the app and refresh.'):'');
    return '<div class="moveActions"><div class="actions">'+
      '<button class="compact" disabled aria-describedby="moveHelp">Move to section</button>'+
      '<button id="prepareMove" class="compact" '+(why?'disabled':'')+'>Prepare move</button></div>'+
      '<small id="moveHelp">'+esc(why||'Direct moves require the desktop app. Prepare a request for Codex, then verify the result here.')+'</small></div>';
  }
  function message(text,warn=false){
    $('moveResult').textContent=text;
    $('moveResult').classList.toggle('caution',warn);
  }
  function preview(){
    const {name,kind,nativeId,from,links,checked,targets}=plan;
    const target=targets.find(g=>g.id===$('moveDest').value);
    plan.target=target;
    $('moveName').textContent=name;
    $('moveFrom').textContent=kind+' / Desktop ID ...'+nativeId.slice(-8)+' / Checked '+time(checked);
    $('movePreview').textContent=target?
      (from?from.name:'Projects')+' to '+target.name+' / '+links.length+' linked session'+(links.length===1?'':'s')+'. Only the sidebar placement should change.':
      'Choose an existing desktop section.';
    // No user-controlled names, notes, paths or account IDs go into the request.
    $('moveRequest').value=target?'Move only the existing '+kind+' project with desktop ID '+nativeId+
      ' to the existing desktop sidebar section with ID '+sectionId(target)+'. Verify both IDs first. Stop if uncertain, pinned or '+
      (from?'no longer in section '+sectionId(from):'already in a custom section')+
      '. Change only that project placement. Do not create, rename or delete anything or change chats, folders or pins. Verify the result.':'';
    $('copyMove').disabled=$('verifyMove').disabled=!target;
    $('moveDescription').textContent=target?'Move preview / '+name+' to '+target.name:'';
    $('moveReminder').hidden=!target;
    message('');
  }
  function prepare(r){
    const info=inspect(r);
    if(info.reason||!info.targets.length)return;
    plan=info;
    const picker=$('moveDest');
    picker.disabled=$('moveRequest').disabled=false;
    picker.replaceChildren(new Option('Choose a section',''));
    for(const g of info.targets){
      const repeated=info.targets.some(o=>o!==g&&o.name===g.name);
      picker.add(new Option(g.name+(repeated?' / '+sectionId(g).slice(-8):''),g.id));
    }
    if(info.targets.length===1)picker.selectedIndex=1;
    preview();
    $('sectionMove').showModal();
  }
  async function copy(){
    if(!plan?.target||!$('moveRequest').value)return;
    const request=$('moveRequest').value;
    try{
      await navigator.clipboard.writeText(request);
      if(request===$('moveRequest').value)message('Copied. Send it in Codex only when ready. Manager has made no changes.');
    }catch{
      $('moveRequest').select();
      message('Clipboard access unavailable. Copy the selected request manually.',true);
    }
  }
  async function verify(){
    if(!plan?.target||busy)return;
    const before=plan, to=before.target;
    $('moveDest').disabled=$('verifyMove').disabled=$('copyMove').disabled=$('moveRequest').disabled=true;
    message('Refreshing the local inventory...');
    const ok=await load('refresh');
    if(plan!==before)return;
    $('verifyMove').disabled=false;
    if(!ok){message('Refresh failed. Placement is unverified. Retry the check before requesting another move.',true);return}
    const current=inspect(byId.get(before.key));
    const target=organization.groups().find(g=>g.id===to.id);
    if(current.reason||!target||current.nativeId!==before.nativeId||current.account!==before.account||
       current.name!==before.name||target.name!==to.name){
      message('Could not verify the same project and section. Check the desktop app before taking further action.',true);return;
    }
    if(current.from?.id!==to.id){
      if(current.from?.id===before.from?.id&&current.targets.some(g=>g.id===to.id)){
        $('moveDest').disabled=$('copyMove').disabled=$('moveRequest').disabled=false;
      }
      message('The refreshed snapshot does not show this project in '+to.name+'. Check the app, then refresh again.',true);
      return;
    }
    const same=JSON.stringify(before.links)===JSON.stringify(current.links);
    message('Verified in the desktop snapshot. '+current.name+' is in '+to.name+'. '+
      (same?'Linked session IDs unchanged ('+current.links.length+').':'The linked session IDs have changed. Review the project in Inventory.'),!same);
    $('moveReminder').hidden=true;
  }
  function init(){
    $('moveDest').onchange=preview;
    $('copyMove').onclick=copy;
    $('verifyMove').onclick=verify;
    $('closeMove').onclick=()=>$('sectionMove').close();
    $('resumeMove').onclick=()=>$('sectionMove').showModal();
    $('forgetMove').onclick=()=>{plan=null;$('moveReminder').hidden=true};
    $('sectionMove').addEventListener('close',()=>{
      if($('moveReminder').hidden)plan=null;
    });
  }
  return {controls,prepare,init};
})();
