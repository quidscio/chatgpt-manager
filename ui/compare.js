'use strict';
// Inventory keys include product and ID. Similarity never alters these sets.
const graph=(()=>{
  const modes={projects:'Projects',sources:'Sources',sections:'Sections'};
  const rules={title:'Title similarity',folder:'Same working folder',repo:'Same repository',none:'Exact IDs only'};
  let kind='projects', rule='title', filter='all', query='', chosen='', zoom=1;
  let groups=[], pairs={}, result, version, maps, features, suggestions, lookup;
  const keywords={projects:'',sources:'',sections:''};
  const groupOrder={projects:'Name A-Z',sources:'Source order',sections:'Section order'};
  let listOrder='Paired first', smallest=false;
  const order=(a,b)=>b.updated.localeCompare(a.updated)||a.key.localeCompare(b.key);
  const group=(id,name,keys,note='',projects=[])=>({id,name,ids:new Set(keys),note,projects});
  const words=s=>s.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
  const stop=new Set('a an and or to for in on the from of my at with this that is are how i do what can you help please use using new chat untitled conversation open window'.split(' '));
  function signature(r){
    const tokens=r.observations.some(o=>o.name)?words(r.name):[];
    const terms=new Set(tokens.filter(t=>t.length>1&&!stop.has(t)));
    return {full:terms.size?tokens.join(' '):'',terms,folder:r.paths.filter(x=>x!=='/'&&!/^[a-z]:$/i.test(x)),repo:unique(r.observations.map(o=>o.repo))};
  }
  function inventory(){
    const sessions=data.items.filter(session).sort(order);
    features=new Map(sessions.map(r=>[r.key,signature(r)]));
    const ps=data.items.filter(project).sort((a,b)=>a.name.localeCompare(b.name)||a.key.localeCompare(b.key));
    const projects=ps.map(r=>group(r.key,recordLabel(r),r.linked,'Direct project assignments',[r.key]));
    const sources=[],sections=[];
    function source(id,name,include,note,allowEmpty=false){
      const rows=sessions.filter(r=>r.observations.some(include));
      if(rows.length||allowEmpty)sources.push(group(id,name,rows.map(r=>r.key),note));
    }
    const desktop=o=>['windows','native'].includes(data.sources[o.source]?.platform);
    const indexed=o=>o.desktop==='catalog'&&(desktop(o)||data.sources[o.source]?.platform==='chatgpt');
    const host=data.sources.find(s=>s.catalogChecked);
    data.sources.forEach((s,i)=>{
      if(['Unavailable','Unsupported','Skipped'].includes(s.status)||s.label==='Manual')return;
      const label=s.platform==='chatgpt'?'ChatGPT cache / sidebar and index':s.label;
      source('source/'+s.label,label,o=>o.source===i,s.label+' / '+s.status+' / '+time(s.checked),!!s.Project);
      if(s===host){
        const extra=s.unmatchedCatalog?' / '+s.unmatchedCatalog+' unresolved local IDs excluded':'';
        source('index','Desktop index / both products',indexed,'Indexed conversations found in the inventory'+extra,true);
        source('local','Desktop index / local Codex',o=>indexed(o)&&desktop(o),'Local index IDs matched to this profile'+extra,true);
        source('cloud','Desktop index / ChatGPT',o=>indexed(o)&&!desktop(o),'Cached ChatGPT IDs only. Online history can be larger.',true);
      }
      if(['windows','native','wsl'].includes(s.platform)){
        source('cli/'+s.label,s.label+' / CLI label',o=>o.source===i&&o.sourceKind==='cli','Recorded source is cli. The originating client may be unknown.');
        source('desktop/'+s.label,s.label+' / Codex Desktop origin',o=>o.source===i&&o.origin==='Codex Desktop','Recorded originator is Codex Desktop.');
      }
    });
    const listed=new Set();
    for(const section of data.sources.flatMap(s=>s.sections||[])){
      const keys=section.keys.filter(k=>byId.has(k));
      const members=keys.filter(k=>project(byId.get(k)));
      const direct=keys.filter(k=>session(byId.get(k)));
      keys.forEach(k=>listed.add(k));
      sections.push(group(section.id,section.name,[...members.flatMap(k=>byId.get(k).linked),...direct],
        members.length+' projects / '+direct.length+' individual chats'+(section.missing?' / '+section.missing+' unresolved items':''),members));
    }
    if(sections.length){
      const other=ps.filter(r=>!listed.has(r.key)&&r.observations.some(o=>['local-projects','sidebar'].includes(o.desktop)));
      sections.push(group('other','Other desktop projects',other.flatMap(p=>p.linked).filter(k=>!listed.has(k)),
        other.length+' projects outside the recorded groups. Calculated locally.',other.map(p=>p.key)));
    }
    return {projects,sources,sections};
  }

  function match(left,right){
    const shared=[],a=[],b=[];
    for(const k of left.ids)(right.ids.has(k)?shared:a).push(k);
    for(const k of right.ids)if(!left.ids.has(k))b.push(k);
    const matches=[],used=new Set();
    const add=(x,y,why)=>{
      if(used.has(x)||used.has(y))return;
      used.add(x);used.add(y);matches.push({x,y,why});
    };
    if(rule!=='none'){
      // Match identical values first. Keep common folder populations linear in size.
      const values=f=>rule==='title'?(f.full?[f.full]:[]):f[rule];
      const index=new Map();
      for(const y of b)for(const value of values(features.get(y))){
        if(!index.has(value))index.set(value,[]);
        index.get(value).push(y);
      }
      for(const x of a)for(const value of values(features.get(x))){
        const list=index.get(value);
        while(list?.length&&used.has(list.at(-1)))list.pop();
        if(list?.length&&!used.has(x))add(x,list.pop(),rule==='title'?'Same normalized title':rules[rule]+' / '+value);
      }
      if(rule==='title'){
        const buckets=new Map(), edges=[];
        for(const y of b)if(!used.has(y))for(const w of features.get(y).terms){
          if(!buckets.has(w))buckets.set(w,[]);
          buckets.get(w).push(y);
        }
        for(const x of a)if(!used.has(x)){
          const terms=features.get(x).terms;
          if(terms.size<2)continue;
          const counts=new Map();
          for(const w of terms)for(const y of buckets.get(w)||[])counts.set(y,(counts.get(y)||0)+1);
          for(const [y,n] of counts){
            const score=n/(terms.size+features.get(y).terms.size-n);
            if(n>=2&&score>=0.5)edges.push({x,y,score});
          }
        }
        edges.sort((a,b)=>b.score-a.score);
        for(const {x,y,score} of edges){
          if(used.has(x)||used.has(y))continue;
          const common=[...features.get(x).terms].filter(w=>features.get(y).terms.has(w));
          add(x,y,Math.round(score*100)+'% title word overlap / '+common.join(', '));
        }
      }
    }
    return {a,b,shared,matches,used};
  }
  function open(type,a='',b=''){
    if(type==='projects'){
      const checked=selectedProjectPair();
      if(view!=='Compare')keywords.projects=$('query').value;
      // A focused project may be B. Keep check order unless an explicit pair was requested.
      if(checked&&!b&&(!a||checked.includes(a)))[a,b]=checked;
      if(a&&b&&[a,b].some(id=>!matchesQuery(byId.get(id),searchQuery(keywords.projects))))
        keywords.projects='';
    }
    kind=type;view='Compare';matrixMode=false;
    if(a)pairs[kind]=[a,b];
    reset();render();
  }
  function reset(){
    filter='all';query='';chosen='';zoom=1;
  }
  function filterGroups(){
    const q=searchQuery(keywords[kind]);
    const hits=groups.map(g=>{
      if(!q||searchText(g.name).includes(q))return true;
      if(kind==='projects')return matchesQuery(byId.get(g.id),q);
      return g.projects.some(k=>matchesQuery(byId.get(k),q))||
        [...g.ids].some(k=>matchesQuery(byId.get(k),q));
    });
    const n=hits.filter(Boolean).length;
    const hidden=[];
    const indexes=groups.map((_,i)=>i);
    const sort=groupOrder[kind];
    const names=(a,b)=>groups[a].name.localeCompare(groups[b].name)||a-b;
    if(sort==='Name A-Z')indexes.sort(names);
    if(sort==='Name Z-A')indexes.sort((a,b)=>names(b,a));
    if(sort==='Largest first')indexes.sort((a,b)=>groups[b].ids.size-groups[a].ids.size||names(a,b));
    if(sort==='Smallest first')indexes.sort((a,b)=>groups[a].ids.size-groups[b].ids.size||names(a,b));
    if(sort.startsWith('Reverse '))indexes.reverse();
    ['A','B'].forEach((side,i)=>{
      const picker=$('group'+side),current=pairs[kind][i];
      picker.replaceChildren();
      indexes.forEach(j=>{
        const g=groups[j];
        const active=g.id===current;
        if(!hits[j]&&!active)return;
        const option=new Option(g.name+' ('+g.ids.size+')',g.id,active,active);
        option.hidden=!hits[j];
        if(option.hidden)hidden.push(side);
        picker.add(option);
      });
      picker.disabled=!n;
    });
    $('groupCount').textContent=n+' of '+groups.length+' '+kind+
      (hidden.length?' / '+hidden.join(' and ')+' outside filter':'');
    $('clearGroups').hidden=!keywords[kind];
  }
  function renderGraph(){
    const active=$('conversation').open?chosen:'';
    if(version!==data){version=data;maps=inventory();chosen=''}
    groups=maps[kind];
    const old=pairs[kind]||[];
    let first=groups.find(g=>g.id===old[0]);
    if(!first&&kind==='projects'){
      first=groups.filter(g=>Object.values(byId.get(g.id).related).some(v=>v.includes('Refers to')))
        .sort((a,b)=>b.ids.size-a.ids.size)[0];
    }
    first=first||groups[0];
    const at=$('explore');
    const heading='<div class="mapTop"><div class="mapSwitch" role="group" aria-label="Compare by">'+
      Object.entries(modes).map(([k,n])=>'<button data-mode="'+k+'" aria-pressed="'+(kind===k)+'">'+n+'</button>').join('')+
      '</div><span>Local snapshot / Read only</span></div>';
    at.onclick=act;
    if(groups.length<2){
      at.innerHTML=heading+'<article><h2>Two groups needed</h2><p>'+
        (kind==='sections'?'No comparable desktop sections were found in this snapshot.':'Refresh sources or add another '+(kind==='projects'?'project.':'source.'))+'</p></article>';
      return;
    }
    const ranked=groups.filter(g=>g!==first).map(g=>{
      const m=match(first,g), shared=m.shared.length, suggested=m.matches.length;
      const count=shared+suggested, total=first.ids.size+g.ids.size;
      const rel=byId.get(first.id)?.related[g.id]||[];
      return {g,shared,suggested,count,coverage:total?2*count/total:0,rel};
    });
    ranked.sort((a,b)=>b.count-a.count||b.coverage-a.coverage||b.shared-a.shared||b.rel.length-a.rel.length);
    suggestions=ranked.filter(r=>r.count);
    if(smallest)suggestions.reverse();
    const second=ranked.find(r=>r.g.id===old[1])?.g||
      (kind==='sources'&&ranked.find(r=>r.g.id==='index')?.g)||
      (kind==='sections'&&ranked.find(r=>r.g.id==='other')?.g)||
      ranked.find(r=>r.rel.some(v=>v==='Refers to'||v==='Referred to by'))?.g||ranked[0].g;
    pairs[kind]=[first.id,second.id];
    result=match(first,second);
    lookup=new Map();
    for(const {x,y,why} of result.matches){
      lookup.set(x,{key:y,why});lookup.set(y,{key:x,why});
    }
    const checked=kind==='projects'&&selectedProjectPair();
    const selection=checked?(checked[0]===first.id&&checked[1]===second.id?
      '<span class="tag green" id="fromInventory">Inventory selection</span>':
      '<button class="compact" data-use-selection>Use Inventory selection</button>'):'';
    const select=(g,side)=>'<label><span><i class="dot '+side+'"></i>Group '+side+' / '+g.ids.size+'</span>'+
      (kind==='projects'?'<span class="sourceHint">'+esc(sourceHint(byId.get(g.id)))+'</span>':'')+
      '<select id="group'+side+'" title="'+esc(g.name)+'"></select></label>';
    const related=byId.get(first.id)?.related[second.id]||[];
    const linkDirection=related.find(v=>v==='Refers to'||v==='Referred to by');
    const otherReasons=related.filter(v=>v!==linkDirection);
    const detail=kind==='projects'?'<span class="rel">'+esc(linkDirection?'A '+linkDirection+' B':'No recorded project reference')+'</span>'+
      otherReasons.map(v=>tag(v)).join('')+'<button data-records class="compact">Compare records</button>':
      kind==='sections'?'Desktop only / Includes directly placed chats and linked project conversations. Web sync unverified.':'Source sets can overlap. Presence in the index does not confirm sidebar visibility.';
    const percent=(x,y)=>y?Math.round(x*100/y)+'%':'-';
    const n=result.shared.length+result.matches.length;
    const options=Object.entries(rules).map(([v,label])=>'<option value="'+v+'" '+(v===rule?'selected':'')+'>'+label+'</option>').join('');
    const rankedItems=suggestions.slice(0,6).map(({g,shared,suggested,count})=>'<button data-suggest="'+groups.indexOf(g)+'" aria-pressed="'+(second===g)+'"><span>'+esc(g.name)+'</span><b>'+shared+' shared / '+suggested+' paired / '+percent(count,g.ids.size)+' of B</b></button>').join('');
    const members=g=>g.projects.map(k=>'<button class="link" data-go="'+esc(k)+'">'+esc(recordLabel(byId.get(k)))+'</button>').join('');
    const sections=kind==='sections'?'<details><summary>Projects in these sections</summary><div class="sectionMembers">'+[first,second].map(g=>'<div><b>'+esc(g.name)+'</b>'+small(g.note)+members(g)+'</div>').join('')+'</div></details>':'';
    const groupFilter='<div class="groupFilter"><input type="search" id="groupQuery" placeholder="Filter '+kind+' in both dropdowns" aria-label="Filter '+kind+' in both dropdowns" aria-controls="groupA groupB">'+
      '<button class="compact" id="clearGroups">Clear filter</button><select id="groupOrder" aria-label="Group order">'+
      (kind==='projects'?'':kind==='sources'?'<option>Source order</option><option>Reverse source order</option>':'<option>Section order</option><option>Reverse section order</option>')+
      '<option>Name A-Z</option><option>Name Z-A</option><option>Largest first</option><option>Smallest first</option></select><small id="groupCount" role="status"></small></div>';
    at.innerHTML=heading+groupFilter+'<div class="mapControls">'+select(first,'A')+'<button id="swapGroups" aria-label="Swap groups" title="Swap groups"><svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><path d="M2 6h15l-4-4M18 14H3l4 4" fill="none" stroke="currentColor" stroke-width="1.7"/></svg></button>'+
      select(second,'B')+'<label>Suggest pairs by<select id="mapRule">'+options+'</select></label></div>'+
      '<div class="mapContext">'+selection+detail+'</div>'+sections+
      (rankedItems?'<details id="candidates"><summary>'+(smallest?'Smallest':'Largest')+' matches for A</summary>'+
        '<select id="rankOrder" aria-label="Match order"><option>Largest first</option><option>Smallest first</option></select>'+rankedItems+'</details>':'')+
      '<div class="graphGrid"><article class="mapPanel"><div class="row"><div><h2>Conversation map</h2><p id="mapTotals">'+result.shared.length+' shared ID'+(result.shared.length===1?'':'s')+' / '+result.matches.length+' suggested pair'+(result.matches.length===1?'':'s')+'</p></div>'+
      '<div class="mapZoom"><button data-zoom="out" aria-label="Zoom out">-</button><button data-zoom="fit" title="Fit diagram">Fit</button><button data-zoom="in" aria-label="Zoom in">+</button></div></div>'+
      '<div class="mapScroll" id="mapScroll"><div id="mapPlot"></div></div>'+
      '<div class="mapKey"><span><i class="dot A"></i>A only ('+result.a.length+')</span><span><i class="dot shared"></i>In both ('+result.shared.length+')</span><span><i class="dot B"></i>B only ('+result.b.length+')</span><span class="suggestKey">Suggested pair</span></div>'+
      '<div id="hoverName">Select a dot to inspect the conversation and any suggested match.</div>'+
      '<div class="coverage"><b>Shared or paired</b><span>A &nbsp; '+n+' of '+first.ids.size+' ('+percent(n,first.ids.size)+')</span><span>B &nbsp; '+n+' of '+second.ids.size+' ('+percent(n,second.ids.size)+')</span></div>'+
      '<details class="mapHelp"><summary>How to read this comparison</summary><p>A / '+esc(first.note)+'</p><p>B / '+esc(second.note)+'</p>'+
      '<p>Each dot is one product and conversation ID. Spokes indicate group membership. A shared ID appears once, in the center. A project reference never combines conversations.</p>'+
      '<p>Dashed lines are one-to-one suggestions among the remaining records. Equal normalized titles are paired first. Otherwise at least two significant words must match and cover half the distinct words across both titles. Common filler words are ignored. The strongest remaining overlaps are paired first.</p>'+
      '<p>Folder and repository modes pair records with the same recorded value. Ties can have several possible matches. Only one example per conversation is shown. No message bodies are compared. Coverage is not proof of equivalent work.</p></details>'+
      '</article><article class="mapPanel side"><div class="row"><h2>Conversations</h2><span id="mapCount"></span></div>'+
      '<div class="mapFilters"><input type="search" id="mapSearch" placeholder="Find a title, folder or ID" aria-label="Search compared conversations">'+
      '<select id="mapOrder" aria-label="Conversation order"><option>Paired first</option><option>Unpaired first</option>'+$('sort').innerHTML+'</select></div>'+
      '<div class="mapChips" id="mapChips"></div><div id="mapRows"></div></article></div>';
    $('groupOrder').value=groupOrder[kind];
    $('groupOrder').onchange=e=>{groupOrder[kind]=e.target.value;filterGroups()};
    if($('rankOrder')){
      $('rankOrder').selectedIndex=smallest?1:0;
      $('rankOrder').onchange=e=>{
        smallest=!!e.target.selectedIndex;renderGraph();$('candidates').open=true;$('rankOrder').focus();
      };
    }
    $('mapOrder').value=listOrder;
    $('mapOrder').onchange=e=>{listOrder=e.target.value;drawList();$('mapRows').scrollTop=0};
    $('groupQuery').value=keywords[kind];
    $('groupQuery').oninput=e=>{keywords[kind]=e.target.value;filterGroups()};
    $('clearGroups').onclick=()=>{
      keywords[kind]=$('groupQuery').value='';filterGroups();$('groupQuery').focus();
    };
    filterGroups();
    for(const [i,id] of ['groupA','groupB'].entries())$(id).onchange=e=>{
      const pair=pairs[kind], key=e.target.value;
      if(pair[1-i]===key)pair[1-i]=pair[i];
      pair[i]=key;reset();renderGraph();
    };
    $('mapRule').onchange=e=>{rule=e.target.value;reset();renderGraph()};
    $('mapSearch').value=query;
    $('mapSearch').oninput=e=>{query=e.target.value;drawList()};
    drawPlot();drawList();
    if(active&&byId.has(active))inspect(active);
  }
  function drawPlot(){
    const columns=[{side:'A',title:'A only',keys:result.a},{side:'shared',title:'In both',keys:result.shared},
      {side:'B',title:'B only',keys:result.b}].filter(c=>c.keys.length);
    const plot=$('mapPlot');
    if(!columns.length){plot.innerHTML='<div class="empty">Neither group has linked conversations in this inventory.</div>';return}
    const width=900, height=414, middle=219;
    const widthPer=width/columns.length;
    const positions=new Map(),hubs=[],areas=[],spokes=[],nodes=[],edges=[];
    const max=Math.max(...columns.map(c=>c.keys.length));
    columns.forEach(({side,title,keys},i)=>{
      const cx=(i+.5)*widthPer,cy=middle;
      const radius=Math.min(widthPer/2-14,176)*(.53+.47*Math.sqrt(keys.length/max));
      const step=Math.min(16,(radius-22)/Math.sqrt(keys.length));
      const dot=Math.max(1.6,Math.min(8,step*.65));
      const label=title+' / '+keys.length;
      areas.push('<g class="cloud '+side+'"><circle class="boundary" cx="'+cx+'" cy="'+cy+'" r="'+radius+'"/><text x="'+cx+'" y="24">'+label+'</text></g>');
      const hub=side==='shared'?'AB':side;
      hubs.push('<g class="hub '+side+'"><circle cx="'+cx+'" cy="'+cy+'" r="16"/><text x="'+cx+'" y="'+(cy+5)+'">'+hub+'</text></g>');
      const points=keys.map((k,j)=>{
        const theta=j*2.39996323+(side==='B'?Math.PI:0);
        const dist=22+(radius-35)*Math.sqrt((j+.5)/keys.length);
        return {x:+(cx+dist*Math.cos(theta)).toFixed(1),y:+(cy+dist*Math.sin(theta)).toFixed(1)};
      });
      points.sort((a,b)=>side==='B'?a.x-b.x:b.x-a.x);
      const matched=result.matches.map(m=>side==='A'?m.x:m.y);
      const count=side==='shared'?0:matched.length;
      const slots=[...points.slice(0,count).sort((a,b)=>a.y-b.y),...points.slice(count)];
      const ordered=count?[...matched,...keys.filter(k=>!result.used.has(k))]:keys;
      ordered.forEach((k,j)=>{
        const {x,y}=slots[j];
        positions.set(k,{x,y});
        spokes.push('<path class="spoke '+side+'" d="M'+cx+' '+cy+'L'+x+' '+y+'"/>');
        const r=byId.get(k);
        nodes.push('<circle data-node="'+esc(k)+'" class="node '+side+(result.used.has(k)?' paired':'')+'" cx="'+x+'" cy="'+y+'" r="'+dot.toFixed(2)+'"><title>'+esc(recordLabel(r))+'</title></circle>');
      });
    });
    for(const {x,y} of result.matches){
      const a=positions.get(x),b=positions.get(y);
      const cx=(a.x+b.x)/2;
      // Keep inferred links out of the envelope for confirmed shared IDs.
      const lane=(a.y+b.y)/2<middle?54:385;
      const curve=result.shared.length?
        ' C300 '+a.y+' 260 '+lane+' 425 '+lane+' H475 C640 '+lane+' 600 '+b.y+' '+b.x+' '+b.y:
        ' C'+cx+' '+a.y+' '+cx+' '+b.y+' '+b.x+' '+b.y;
      edges.push('<path data-x="'+esc(x)+'" data-y="'+esc(y)+'" class="pairEdge" d="M'+a.x+' '+a.y+curve+'"/>');
    }
    plot.innerHTML='<svg viewBox="0 0 '+width+' '+height+'" role="img" aria-label="Conversation groups. The same conversations are selectable in the list.">'+
      areas.join('')+spokes.join('')+edges.join('')+hubs.join('')+nodes.join('')+'</svg>';
    plot.onpointerover=e=>{if(e.target.dataset.node)highlight(e.target.dataset.node)};
    plot.onpointerleave=()=>highlight(chosen);
    scale();highlight(chosen);
  }
  function scale(){
    const scroll=$('mapScroll'),svg=scroll.querySelector('svg');
    if(svg)svg.setAttribute('width',zoom*100+'%');
    if(zoom===1)scroll.scrollTop=scroll.scrollLeft=0;
    $('explore').querySelector('[data-zoom="out"]').disabled=zoom<=1;
    $('explore').querySelector('[data-zoom="in"]').disabled=zoom>=5;
  }
  function highlight(id){
    const mate=lookup.get(id)?.key;
    const root=$('explore');
    root.querySelectorAll('.lit').forEach(el=>el.classList.remove('lit'));
    if(id)for(const el of root.querySelectorAll('[data-node],[data-x],[data-conv]')){
      const key=el.dataset.node||el.dataset.conv||el.dataset.x;
      if(key===id||key===mate)el.classList.add('lit');
    }
    $('hoverName').textContent=id&&byId.has(id)?recordLabel(byId.get(id))+(mate?' / '+lookup.get(id).why:''):
      'Select a dot to inspect the conversation and any suggested match.';
  }
  function drawList(){
    const parts={shared:result.shared,A:result.a,B:result.b};
    const rows=Object.entries(parts).flatMap(([side,keys])=>keys.map(k=>({side,k,r:byId.get(k)})));
    const selections=[['all','All',rows.length],['shared','Both',parts.shared.length],['pairs','Paired',lookup.size],
      ['A','A only',parts.A.length],['B','B only',parts.B.length],['single','Unpaired',parts.A.length+parts.B.length-lookup.size]];
    $('mapChips').innerHTML=selections.map(([id,label,n])=>'<button data-subset="'+id+'" aria-pressed="'+(id===filter)+'">'+label+' '+n+'</button>').join('');
    const q=searchQuery(query);
    const visible=rows.filter(({k,side,r})=>matchesQuery(r,q)&&(filter==='all'||filter===side||
      (filter==='pairs'&&lookup.has(k))||(filter==='single'&&side!=='shared'&&!lookup.has(k))));
    const shown=new Set(visible.map(v=>v.k));
    $('mapCount').textContent=visible.length+' / '+rows.length;
    for(const el of $('mapPlot').querySelectorAll('[data-node]'))el.classList.toggle('dim',!shown.has(el.dataset.node));
    for(const el of $('mapPlot').querySelectorAll('[data-x]'))el.classList.toggle('dim',!shown.has(el.dataset.x)&&!shown.has(el.dataset.y));
    const sort=recordOrder(listOrder);
    const rank=item=>lookup.has(item.k)?2:item.side==='shared'?1:0;
    if(listOrder==='Paired first'||listOrder==='Unpaired first'){
      const dir=listOrder==='Paired first'?1:-1;
      visible.sort((a,b)=>dir*(rank(b)-rank(a))||order(a.r,b.r));
    }else visible.sort((a,b)=>sort(a.r,b.r));
    $('mapRows').innerHTML=visible.map(({k,side,r})=>{
      const m=lookup.get(k);
      return '<button data-conv="'+esc(k)+'"><span class="mark '+side+'">'+(side==='shared'?'AB':side)+'</span><span><b>'+highlightText(r.name,q)+'</b>'+
        small(recordMeta(r)+' / '+date(r.updated)+(listOrder.endsWith(' links')?' / '+knownLinks(r)+' known links':''))+matchLines(r,q)+(m?'<em>'+esc(m.why+' / '+getName(m.key))+'</em>':'')+'</span></button>';
    }).join('')||'<p class="empty">No conversations in this selection.</p>';
    $('mapRows').onpointerover=e=>{const b=e.target.closest('[data-conv]');if(b)highlight(b.dataset.conv)};
    $('mapRows').onpointerleave=()=>highlight(chosen);
    highlight(chosen);
  }
  function inspect(key){
    const r=byId.get(key),mate=lookup.get(key);
    chosen=key;highlight(key);
    const groupsHere=pairs[kind].map(id=>groups.find(g=>g.id===id)).flatMap((g,i)=>
      g.ids.has(key)?[(i?'B':'A')+' / '+g.name]:[]);
    $('conversationBody').innerHTML=summary(r)+matchLines(r,searchQuery(query),true)+'<div class="box">'+groupsHere.map(small).join('')+
      (groupsHere.length===2?'<b>Same product and session ID in both groups</b>':'')+'</div>'+
      (mate?'<div class="section"><b>Suggested pair</b><p>'+esc(mate.why)+'</p><button class="link" data-mate="'+esc(mate.key)+'">'+esc(getName(mate.key))+'</button>'+small(recordMeta(byId.get(mate.key)))+'</div>':'')+
      (r.links.length?'<h3>Project links</h3>'+r.links.map(link).join(''):'')+
      '<button class="compact graphStart" data-go="'+esc(key)+'">Open inventory record</button>'+
      visibilitySummary(r)+reopen(r)+'<h3>Source evidence</h3>'+evidence(r);
    $('conversationBody').onclick=e=>{const mate=e.target.closest('[data-mate]');if(mate)inspect(mate.dataset.mate)};
    if(!$('conversation').open)$('conversation').showModal();
    $('conversation').scrollTop=0;
  }
  function act(e){
    const el=e.target.closest('[data-node],button');
    if(!el||busy)return;
    const d=el.dataset;
    if('useSelection' in d){open('projects');return}
    if(d.mode){open(d.mode);return}
    if(d.node||d.conv){inspect(d.node||d.conv);return}
    if(d.subset){filter=d.subset;drawList();return}
    if(d.zoom){zoom=d.zoom==='fit'?1:Math.min(5,Math.max(1,zoom+(d.zoom==='in'?1:-1)));scale();return}
    if('records' in d){
      selected=pairs.projects[0];drawComparison(pairs.projects[1]);$('comparison').showModal();return;
    }
    if('suggest' in d)pairs[kind][1]=groups[+d.suggest].id;
    else if(el.id==='swapGroups')pairs[kind].reverse();
    else return;
    reset();renderGraph();
  }
  return {open,render:renderGraph};
})();
