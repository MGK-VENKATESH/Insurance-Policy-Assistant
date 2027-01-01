const $=s=>document.querySelector(s), app=$('#app'),note=$('#notice')
const pages=['Overview','AI Assistant','Policy Library','Clause Explorer','Policy Comparison','RAG Experiment Lab','Knowledge Graph','Evaluation & Quality','Performance Analytics','Failure Analysis','History & Traces','Settings']
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const opts=(a,v)=>a.map(x=>'<option '+(x==v?'selected':'')+'>'+esc(x)+'</option>').join('')
const card=(title,html)=>'<article><h2>'+esc(title)+'</h2>'+html+'</article>'
const details=(title,html)=>'<details><summary>'+esc(title)+'</summary>'+html+'</details>'
const raw=x=>'<pre>'+esc(JSON.stringify(x,null,2))+'</pre>'
const tiles=o=>'<div class="tiles">'+Object.entries(o).map(([k,v])=>'<article><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></article>').join('')+'</div>'
const table=(a,keys)=>'<div class="scroll"><table><tr>'+keys.map(k=>'<th>'+esc(k.replaceAll('_',' '))+'</th>').join('')+'</tr>'+a.map(r=>'<tr>'+keys.map(k=>'<td>'+esc(typeof r[k]=='number'?+r[k].toFixed(3):r[k]??'—')+'</td>').join('')+'</tr>').join('')+'</table></div>'
let data,pid,idx=0,charts=[],cfg,query='What is the waiting period for pre-existing diseases?'
async function api(path,obj){let r=await fetch('/api/'+path,obj?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)}:{});if(!r.ok)throw Error((await r.text()).slice(0,200));return r.json()}
window.onunhandledrejection=e=>note.textContent='Unable to complete request. '+e.reason
function chart(id,config){if(!$('#'+id))throw Error('Missing plot '+id+' on '+idx);let c=echarts.init($('#'+id),cfg.dark?'dark':null);charts.push(c);c.setOption({animation:false,backgroundColor:'transparent',color:['#15998b','#6189dc','#dda04d','#b478c1','#d66579'],tooltip:{renderMode:'richText'},...config});return c}
window.onresize=()=>charts.forEach(c=>c.resize())
const chartbox=id=>'<div class="chart" id="'+id+'"></div>'
const issuer=x=>x.aliases?.[0]||x.insurer
const title=x=>issuer(x)+' · '+x.name+' · '+(x.uin||x.id)+(x.historical?' (archive)':'')+(x.kind=='rider'?' · Rider':'')+(x.label?.includes('(')?' · '+x.label:'')
const selector=(id='policy',v=pid)=>'<select aria-label="Policy edition" id="'+id+'">'+data.policies.filter(x=>x.indexed).map(x=>'<option value="'+x.id+'" '+(x.id===v?'selected':'')+'>'+esc(title(x))+' · '+esc(x.uin||x.id)+' · '+x.id.slice(0,6)+'</option>').join('')+'</select>'
const byId=id=>data.policies.find(x=>x.id==id)
const fields=(keys,prefix='f')=>'<div class="row">'+keys.map(k=>'<label>'+esc(k.replace('_id',''))+' <select id="'+prefix+k+'">'+opts(['Any',...new Set(data.policies.map(x=>x[k]).filter(Boolean).sort())])+'</select></label>').join('')+'</div>'
// Filters work on the same active metadata as the API. A version change binds a new evidence scope.
function bindPicker(id,keys,automatic=false){
 const el=$('#'+id),prefix=id+'-'
 el.insertAdjacentHTML('beforebegin',fields(keys,prefix))
 function update(){
  const keep=el.value,a=data.policies.filter(x=>x.indexed&&keys.every(k=>{let v=$('#'+prefix+k).value;return v=='Any'||v==x[k]}))
  el.innerHTML=(automatic?'<option value="auto">Detect from unique name or UIN</option>':'')+a.map(x=>'<option value="'+x.id+'">'+esc(title(x))+'</option>').join('')
  el.value=a.some(x=>x.id==keep)?keep:a[0]?.id||'auto'
  el.disabled=!a.length
  if(el.onchange&&el.value!='auto')el.onchange({target:el})
 }
 for(const k of keys)$('#'+prefix+k).onchange=update
 if(automatic)el.insertAdjacentHTML('beforeend','<option value="auto">Detect from unique name or UIN</option>')
}
const cite=u=>'<blockquote><small>'+esc(title(byId(u.policy)))+' · '+esc(u.section)+'</small><br>'+esc(u.text)+'<br><a target="_blank" rel="noopener" href="/api/pdf/'+u.policy+'#page='+u.page+'">Page '+u.page+' · '+esc(u.clause?'Clause '+u.clause:'Paragraph '+u.id.split(':')[2])+' ↗</a> <small>'+esc(u.id)+'</small> · <a href="'+esc(byId(u.policy).source)+'" target="_blank" rel="noopener">Issuer ↗</a></blockquote>'
function response(r){return card(title(data.policies.find(x=>x.id==r.policy)),'<span class="tag">'+esc(r.status)+'</span> <small>'+r.ms+' ms · '+r.method+'</small><p>'+esc(r.message)+' '+esc(r.fallback)+'</p>'+(r.parts?r.parts.map(x=>'<h2>Question '+x.part+' · '+esc(x.status)+'</h2>'+x.primary.map(cite).join('')).join(''):r.primary.map(cite).join(''))+Object.entries(r.related).map(([k,a])=>details(k+' · '+a.length+' possible matches',a.map(cite).join('')||'No verified passage')).join('')+details('Retrieval trace',raw([r.stages,r.scores])))}
function bars(rows,keys){return {legend:{bottom:0},grid:{top:16,bottom:72,left:45,right:15},xAxis:{type:'category',data:rows.map(r=>r.method),axisLabel:{rotate:30,interval:0}},yAxis:{type:'value'},series:keys.map(k=>({name:k,type:'bar',data:rows.map(r=>r[k])}))}}
const examples=['How long is the grace period for premium payment? How long is the free look period?', 'Define injury','What are the ambulance charges?','What is excluded under Excl04?','Will my claim be approved?']
async function go(i){
 if(job)job.abort()
 document.body.classList.toggle('chat',i===1)
 document.body.classList.toggle('visual-view',i===visualView)
 if(i===visualView||location.hash==='#visual-rag'){
  history.replaceState(null,'',location.pathname+location.search+(i===visualView?'#visual-rag':''))
 }
 if((idx>=12||i>=12)&&idx!==i){
  scopeFilter={};sessionId=i===1?sessionStorage.getItem('lastThread')||'':''
 }
 idx=i;charts.forEach(c=>c.dispose());charts=[];note.textContent='';app.innerHTML='Loading…';$('aside').classList.remove('open');$('h1').textContent=pages[i];window.scrollTo(0,0)
 navigation(i)
 const rows=data.results.filter(r=>r.split=='test')
 if(i===0)return overview(rows)
 if(i===1||i>=12){document.body.classList.add('chat');return chat()}
 if(i===4){
 app.innerHTML=card('Choose a policy edition',selector()+(i===4?'<p>Compare with</p>'+selector('other',(data.policies.find(x=>x.category==byId(pid)?.category&&x.insurer_id!=byId(pid)?.insurer_id)||data.policies.find(x=>x.id!=pid)).id):'')+'<p class="muted">Use general policy terms only. Avoid personal or medical information.</p><form class="row"><input required maxlength="400" aria-label="Question" value="'+esc(query)+'"><button class="primary">'+(i===1?'Ask':'Compare')+'</button></form><p class="row">'+examples.map((s,j)=>'<button onclick="document.querySelector(\'form input\').value=examples['+j+']">'+s+'</button>').join('')+'</p>')+'<div id="reply" class="grid"></div>'
 bindPicker('policy',['insurer_id','category','version'],i===1)
 if(i===4)bindPicker('other',['insurer_id','category','version'])
 $('#reply').insertAdjacentHTML('beforebegin','<button id="talkPair">Compare in chat</button>')
 $('#talkPair').onclick=()=>startChat({policy:$('#policy').value,other:$('#other').value},'Compare these policies for '+$('form input').value)
 $('form').onsubmit=async e=>{e.preventDefault();query=$('form input').value;let selected=$('#policy').value;if(!selected)throw Error('Choose a matching edition');if(selected!='auto')pid=selected;let b=$('form button'),out=$('#reply');b.disabled=true;out.innerHTML='Retrieving evidence…';try{let r=await api(i===1?'ask':'compare',{policy:selected,question:query,...(i===4?{other:$('#other').value}:{})});if(i===1)pid=r.policy;out.innerHTML=(i===4?'<p>Comparing separate editions. '+(r[0].category!==r[1].category?'Different product categories. Benefits may be incomparable. ':'')+'Missing wording does not establish absence of a benefit.</p>':'')+(i===1?[r]:r).map(response).join('')}finally{b.disabled=false;if(out.textContent=='Retrieving evidence…')out.innerHTML='Check your selections and try again.'}}
 }
 if(i===2||i===3){
 app.innerHTML='<div class="row">'+(i===3?selector():'<select aria-label="Insurer" id="insurer">'+opts(['All insurers',...Object.keys(data.insurers)])+'</select>')+'<input placeholder="Search title, UIN, ID or wording" aria-label="Search"><select id="filter">'+opts(['All',...(i===2?Object.keys(data.categories):['exclusion','waiting','condition','definition','benefit','limit'])])+'</select></div><div id="list"></div><div class="row"><button id="prev">Previous</button><small id="pos"></small><button id="next">Next</button></div>'
 const dimensions=['sector','subcategory','version','kind','effective_date']
 if(i===2)$('#list').insertAdjacentHTML('beforebegin',fields(dimensions)+'<label>Sort by <select id="sort">'+opts(['name','insurer','pages','units'])+'</select></label>')
 else bindPicker('policy',['insurer_id','category'])
 $('#list').insertAdjacentHTML('beforebegin',i===3?'<input type="number" id="sourcePage" min="1" placeholder="Page number" aria-label="Page number">':'<select id="docState" aria-label="Document status"><option>All statuses</option><option>Indexed</option><option>Review required</option><option>Archived edition</option></select>')
 let page=0,all=i===2?data.policies:[],requestId=0
 function draw(){let q=$('input').value.toLowerCase(),f=$('#filter').value,a=all.filter(x=>(i===3||$('#insurer').value=='All insurers'||$('#insurer').value===x.insurer)&&(f=='All'||(i===2?x.category==f:x.tags.includes(f)))&&[x.id,x.insurer,x.name,x.uin,x.text,x.clause].join(' ').toLowerCase().includes(q))
 if(i===3&&q&&!a.length){
  const words=q.match(/[a-z0-9]+/g)?.filter(w=>w.length>2&&!['how','what','the','for','and','are','does','this','policy'].includes(w))||[]
  const score=u=>words.filter(w=>u.text.toLowerCase().includes(w)).length
  a=all.filter(u=>(f==='All'||u.tags.includes(f))&&score(u)>0).sort((x,y)=>score(y)-score(x))
 }
 if(i===3&&$('#sourcePage').value)a=a.filter(u=>u.page===Number($('#sourcePage').value))
 if(i===2){a=a.filter(r=>[true,r.indexed,!r.indexed,r.historical][$('#docState').selectedIndex]);const k=$('#sort').value;a=a.filter(x=>dimensions.every(d=>$('#f'+d).value=='Any'||$('#f'+d).value==x[d])).sort((x,y)=>typeof x[k]=='number'?y[k]-x[k]:x[k].localeCompare(y[k]))}
 $('#list').innerHTML=a.slice(page*8,page*8+8).map(x=>i===3?card(x.tags.join(' · '),cite(x)+'<button data-clause="'+x.id+'">Explain in chat</button>'):card(title(x),'<small>'+esc(x.uin||x.id)+' · '+x.pages+' pages · '+esc(x.category)+' · '+(x.indexed?'Indexed':'Review required')+'</small><p><a href="/api/pdf/'+x.id+'" target="_blank">Open PDF ↗</a> · <a href="'+esc(x.source)+'" target="_blank" rel="noopener">Original source ↗</a></p>'+(x.indexed?'<button onclick="startChat({policy:\''+x.id+'\'})">Ask about this policy</button> ':'')+details('Metadata',raw(x)))).join('')||'No matches'
 document.querySelectorAll('[data-clause]').forEach(el=>el.onclick=()=>startChat({policy:pid,clause:el.dataset.clause},'Explain this clause in simple English.'))
 $('#prev').disabled=!page;$('#next').disabled=(page+1)*8>=a.length;$('#pos').textContent='Page '+(page+1)+' · '+a.length+' results'}
 $('input').oninput=$('#filter').onchange=()=>{page=0;draw()};if(i===2)for(let el of document.querySelectorAll('#app select'))el.onchange=()=>{page=0;draw()};if(i===3){
 const picker=$('#policy')
 $('#list').insertAdjacentHTML('beforebegin','<details id="rank65"><summary>Rank evidence for this edition</summary><p>Enter a question in the search box above. This search runs across the selected edition, independent of page and tag filters.</p><div class="row"><select id="engine65" aria-label="Ranking method"><option value="hybrid">Hybrid</option><option value="tiny">TinyBERT · top 3</option><option value="bge">BGE · top 10</option></select><button id="run65">Rank passages</button></div><div id="hits65" aria-live="polite"></div></details>')
 const result65=$('#hits65'),question65=$('input'),engine65=$('#engine65')
 let trial65=0
 function clear65(){trial65++;result65.replaceChildren()}
 question65.addEventListener('input',clear65)
 engine65.onchange=clear65
 $('#run65').onclick=async()=>{
  const policy=picker.value,query=question65.value.trim(),engine=engine65.value,trial=++trial65
  if(!policy||query.length<2){result65.textContent='Select a policy and enter a question above.';return}
  result65.textContent='Checking this edition…'
  try{
   const r=await api('v6/retrieve',{policy,query,k:5,rerank:engine!=='hybrid',reranker:engine==='tiny'?'tiny':'bge',rerank_depth:engine==='tiny'?3:10})
   if(trial!==trial65||!result65.isConnected||policy!==picker.value)return
   result65.innerHTML='<p>'+esc(engine65.selectedOptions[0].textContent)+' · '+esc(r.ms)+' ms · '+(r.ranking_cache_hit?'cached':'fresh ranking')+' · '+r.restrictions.exclusion.length+' exclusion candidates in the edition</p>'+r.hits.map(u=>cite({...u,policy})).join('')
  }catch(err){if(trial===trial65)result65.textContent='Check the question, selected edition and local model availability.'}
 }
 // A late reply must never replace clauses from a more recent selection.
 picker.onchange=async()=>{
  clear65()
  const requested=++requestId,edition=picker.value
  page=0;all=[];draw()
  if(!edition)return
  pid=edition
  const rows=await api('policies/'+edition+'/clauses')
  if(requestId!==requested||!picker.isConnected||picker.value!==edition)return
  all=rows;draw()
 }
 $('#sourcePage').oninput=()=>{page=0;draw()};picker.onchange()
 }
 $('#prev').onclick=()=>{page--;draw()};$('#next').onclick=()=>{page++;draw()};draw()
 }
 if(i===5){
  // Switching lab tabs must leave the shared historical results and links in place.
  app.innerHTML='<div id="experimentPanel"></div>'
  await experiment()
  if(idx===5)await research(5)
  return
 }
 if(i===6){
 let edges=await api('graph');if(idx!==i)return;app.innerHTML=card('Neo4j · structured extraction',selector()+'<div class="row"><input placeholder="Search topic" aria-label="Search topic"><select id="rel">'+opts(['All',...new Set(edges.map(x=>x.rel))])+'</select></div>'+chartbox('network')+'<div id="edge">Select a node to inspect its source.</div>')
 bindPicker('policy',['insurer_id','category']);let c=chart('network',{});function draw(){let p=$('#policy').value,a=edges.filter(e=>e.policy==p&&e.term.includes($('input').value.toLowerCase())&&($('#rel').value=='All'||e.rel==$('#rel').value));const meta=byId(p);if(!meta){c.clear();$('#edge').textContent='No matching edition';return}c.setOption({series:[{type:'graph',layout:'force',roam:true,force:{repulsion:220,edgeLength:100},label:{show:true,position:'right'},data:[{name:meta.uin||p,symbolSize:30},...a.map((e,j)=>({name:e.term+' · '+(j+1),symbolSize:18,itemStyle:{color:'#6189dc'}})),...[issuer(meta),meta.sector,meta.category,meta.kind].map((v,j)=>({name:v+' · '+['issuer','sector','category','type'][j],symbolSize:23}))],links:[...a.map((e,j)=>({source:0,target:j+1,value:e.rel})),...[1,2,3,4].map(j=>({source:0,target:a.length+j}))]}]});c.off('click');c.on('click',e=>{let x=a[e.dataType=='edge'?e.dataIndex:e.dataIndex-1];if(x)$('#edge').innerHTML=esc(x.rel)+' · '+esc(x.term)+cite(x.evidence)});$('#edge').textContent=a.length?'Select a topic for provenance.':'No extracted relationships for this filter.'}
 $('#policy').onchange=$('#rel').onchange=$('input').oninput=draw;draw()
 }
 if(i===7||i===8){
 let perf=i===8,m=await api('metrics');if(idx!==i)return;app.innerHTML=(perf?tiles({'Form queries':m.count,'Form p50 ms':m.p50??'—','Form p99 ms':m.p99??'—','Index MB':m.mb,'Shard build seconds':m.index_seconds.toFixed(1)}):'')+card('Expanded lab subset · '+data.snapshot,'<select>'+opts(['test','validation'])+'</select> &nbsp; <a href="/api/results.csv">CSV</a> · <a href="/api/results.json">JSON</a>'+chartbox('scores')+'<div id="scoresTable"></div>')+card(perf?'Stage times in milliseconds':'Paired differences from fixed windows',perf?chartbox('stage'):details('95% intervals · held-out cases',raw(data.paired)))
 let c=chart('scores',{}),b=perf?chart('stage',{}):null
 function draw(){let a=data.results.filter(x=>x.split==$('select').value),keys=perf?['p50','p95','p99']:['ndcg10','mrr10','exclusion_recall'];c.setOption(bars(a,keys));$('#scoresTable').innerHTML=table(a,['method',...keys,...(perf?['retrieval_ms','rank_ms','graph_ms']:['context_recall','complete','multi_hop','citation_match','abstention'])]);if(b){let o=bars(a,['retrieval_ms','rank_ms','graph_ms','generation_ms']);o.series.forEach(s=>s.stack='time');b.setOption(o)}}$('select').onchange=draw;draw();morePlots(perf,rows,m)
 if(!perf)app.insertAdjacentHTML('beforeend',card('Automatic evidence checks · human review pending',raw(data.live_results)+details('By insurer, category and question type',table(data.groups,['method','dimension','group','n','ndcg10','complete','contamination']))))
 }
 if(i===9){let r=await api('failures');if(idx!==i)return;app.innerHTML=card('Historical baseline failures · overlapping categories',table(r.cases,Object.keys(r.cases[0])))+r.probes.map(x=>details(x.scenario,esc(x.question)+raw(x))).join('');distribution(r.cases)}
 if(i===10){let a=await api('history');if(idx!==i)return;app.innerHTML=card('Recent local requests','Legacy form requests redact non-benchmark queries. Conversation text is stored locally until deleted.')+ (a.map(x=>details(x.time+' · '+(x.insurer_id||x.insurer)+' · '+x.question+' · '+x.status+' · '+x.ms+' ms',raw(x))).join('')||'No requests yet.');timing(a)}
 if(i===11){
 app.innerHTML=card('Local preferences',fields(['insurer_id','category'],'pref')+'<label>Retrieval</label><select id="retr">'+opts(['hybrid','bge'],cfg.mode)+'</select><label>Legacy form answer selection</label><select id="gen">'+opts(['quotes','qwen'],cfg.generator)+'</select><label>Legacy form passages</label><select id="count">'+opts([1,2,3,4,5],cfg.count)+'</select><label><input type="checkbox" '+(cfg.dark?'checked':'')+'> Dark theme</label><button class="primary">Save preferences</button>')+card('Services',raw(await api('health')))
 $('#prefinsurer_id').value=cfg.insurer||'Any';$('#prefcategory').value=cfg.category||'Any'
 const service=await api('model');if(idx!==i)return
 const number=(k,v,min,max,step=1)=>'<label>'+v+'<input type="number" id="p_'+k+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+cfg[k]+'" required></label>'
 const check=(k,label)=>'<label><input type="checkbox" id="p_'+k+'" '+(cfg[k]?'checked':'')+'> '+label+'</label>'
 const selectorField=(k,values)=>'<select id="p_'+k+'">'+opts(values,cfg[k])+'</select>'
 const b=$('article button')
 b.insertAdjacentHTML('beforebegin','<h2>Conversation model</h2><p>Ollama · '+(service.models[cfg.model]?'Available locally':'Unavailable · source-only fallback')+'</p><div class="filters"><label>Local model'+selectorField('model',[...new Set([cfg.model,...Object.keys(service.models)])])+'</label>'+number('context_size','Context tokens',2048,4096)+number('temperature','Temperature',0,0.5,0.05)+number('max_tokens','Response tokens',96,512)+number('timeout','Timeout in seconds',5,120)+number('top','Chat top K',3,12)+'<label>Evidence checks'+selectorField('relevance',['standard','strict'])+'</label><label>Explanation length'+selectorField('verbosity',['concise','detailed'])+'</label></div>'+check('chat_bge','Rerank chat results with BGE')+check('automatic','Automatic policy detection')+check('persist','Save new conversations locally')+details('Corpus and model status',raw({...service,evaluation:undefined})))
 b.onclick=async()=>{
  try{
   const changed={...cfg}
   for(const el of document.querySelectorAll('[id^="p_"]')){
    if(!el.reportValidity())return
    changed[el.id.slice(2)]=el.type=='checkbox'?el.checked:el.type=='number'?Number(el.value):el.value
   }
   const reset=cfg.persist!==changed.persist
   cfg=await api('settings',{...changed,insurer:$('#prefinsurer_id').value.replace(/^Any$/,''),category:$('#prefcategory').value.replace(/^Any$/,''),mode:$('#retr').value,count:+$('#count').value,generator:$('#gen').value,dark:$('article input[type=checkbox]').checked})
   if(reset){sessionId='';sessionStorage.removeItem('lastThread');scopeFilter={}}
   document.body.classList.toggle('dark',cfg.dark);note.textContent='Preferences saved.'
  }catch(e){note.textContent='Could not save settings. '+e.message}
 }
 }
 if([7,8,9,10].includes(i)){await activityPanel(i);await research(i)}
}
$('#menu').onclick=()=>$('aside').classList.toggle('open')
api('overview').then(async x=>{data=x;data.candidates=(await api('activity')).registry;$('#providers').textContent=Object.keys(x.insurers).join(' · ');cfg=x.settings;pid=(cfg.insurer||cfg.category)?x.policies.find(o=>(!cfg.insurer||o.insurer_id==cfg.insurer)&&(!cfg.category||o.category==cfg.category))?.id||x.default:x.default;document.body.classList.toggle('dark',cfg.dark);$('#badge').textContent='V9.1 · Local · '+x.indexed+' documents · '+x.units.toLocaleString()+' units';go(location.hash==='#visual-rag'?visualView:0)})
window.addEventListener('hashchange',()=>{
 if(data&&cfg&&location.hash==='#visual-rag'&&idx!==visualView)go(visualView)
})
function morePlots(perf,rows,m)
{
 if(!perf&&data.expanded_results?.length){
  const a=data.expanded_results.filter(x=>x.split=='test'&&x.multi)
  app.insertAdjacentHTML('afterbegin',card('Expanded corpus · two-part retrieval','<p>Held-out questions, snapshot '+esc(data.snapshot)+'. Complete@5 measures whether both reference passages were found in five results. Split searches each question separately. These draft labels await human review.</p>'+table(a,['method','n','ndcg10','recall5','complete5'])+chartbox('twoPart')))
  chart('twoPart',bars(a,['recall5','complete5']))
 }
 if(perf){
  if(!m.load)return
  const ordered=Object.values(m.load.wall_ms)
  if(m.load.n>0)app.insertAdjacentHTML('beforeend',card('Recorded load profile',esc(m.load.processor)+' · '+m.load.n+' requests · '+m.load.offered_rps+' requests/s offered'))
  const l=m.load
  app.insertAdjacentHTML('beforeend',card('Local load test · '+l.n+' requests',tiles({'Requests / sec':l.throughput.toFixed(2),'Peak RSS MB':l.peak_sample_mb.toFixed(1),'CPU %':l.cpu_percent,'p99 ms':l.wall_ms.p99.toFixed(1)})+chartbox('latency')+esc(l.cache)))
  chart('latency',{legend:{bottom:0},xAxis:{type:'category',data:['p50','p95','p99']},yAxis:{type:'value',name:'ms'},series:['wall_ms','retrieval_ms'].map(k=>({name:k,type:'line',data:['p50','p95','p99'].map(j=>l[k][j])}))})
 }else{
 app.insertAdjacentHTML('beforeend','<div class="grid">'+card('Evidence quality · held out',chartbox('radar'))+card('Quality vs runtime · held out',chartbox('scatter'))+'</div>')
 let keys=['ndcg10','mrr10','complete','context_recall','exclusion_recall']
 chart('radar',{legend:{bottom:0},radar:{radius:'52%',indicator:keys.map(name=>({name:name.replace('_',' '),max:1}))},series:[{type:'radar',data:rows.filter(r=>['fixed','hybrid','bge','graph'].includes(r.method)).map(r=>({name:r.method,value:keys.map(k=>r[k])}))}]})
 chart('scatter',{xAxis:{type:'log',name:'p50 ms',nameLocation:'center',nameGap:28},yAxis:{type:'value',name:'NDCG@10',scale:true},series:[{type:'scatter',symbolSize:12,data:rows.map(x=>({name:x.method,value:[x.p50,x.ndcg10]}))}]})
 }
}
function distribution(a){
 const div=document.createElement('div')
 div.className='grid'
 div.innerHTML=card('Failure frequency · overlapping labels',chartbox('frequency'))+card('Residual misses after hybrid',chartbox('heat'))
 app.prepend(div)
 chart('frequency',{series:[{type:'pie',radius:['35%','70%'],label:{show:false},data:a.map(x=>({name:x.mode,value:+x.frequency}))}]})
 chart('heat',{grid:{left:52,right:18,top:15,bottom:65},xAxis:{type:'category',data:['Baseline','Hybrid']},yAxis:{type:'category',data:a.map((_,j)=>'F'+(j+1))},visualMap:{min:0,max:Math.max(...a.flatMap(r=>[+r.frequency,+r.hybrid_remaining])),orient:'horizontal',bottom:0,left:'center',inRange:{color:['#d5f4eb','#138776']}},series:[{type:'heatmap',label:{show:true},data:a.flatMap((x,j)=>[[0,j,+x.frequency],[1,j,+x.hybrid_remaining]])}]})
}
function timing(a){
 if(!a.length)return
 const div=document.createElement('div');div.innerHTML=card('Most recent query · milliseconds',chartbox('waterfall'));app.prepend(div)
 let total=0,stages=Object.entries(a[0].stages),start=stages.map(([k,v])=>{let n=total;total+=v;return n})
 if(!stages.length){div.remove();return}
 chart('waterfall',{grid:{left:105,top:15},xAxis:{type:'value'},yAxis:{type:'category',inverse:true,data:stages.map(x=>x[0])},series:[{type:'bar',stack:'t',silent:true,itemStyle:{color:'transparent'},data:start},{type:'bar',stack:'t',name:'ms',data:stages.map(x=>x[1])}]})
}
