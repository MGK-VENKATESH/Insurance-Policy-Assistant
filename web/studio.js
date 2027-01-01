const architectures={
 naive:['Naive RAG','Rank → top passages → verified answer','Single search. Lower-ranked dependencies may be missed.'],
 advanced:['Advanced RAG','Rank → BGE cross-encoder → verified answer','Rescoring the shortlist costs extra CPU. It cannot recover absent candidates.'],
 modular:['Modular RAG','Split → retrieve each part → interleave → check restrictions','Question boundaries and duration rules are heuristic.'],
 graph:['GraphRAG','Rank → passage → shared topic → linked clauses','Term links are evidence leads, not coverage decisions.'],
 microsoft:['Microsoft GraphRAG','Edition graph → nested communities → local or global reports → synthesis','Local equivalent with bounded reports. No Microsoft SDK, DRIFT or cross-edition search.'],
 light:['LightRAG','Local entity search + global relation search → combine linked passages','Local dual-level equivalent using rule-extracted keywords, not the official package.'],
 property:['LlamaIndex Property Graph RAG','Entity → typed relations → source nodes → answer','LlamaIndex SimplePropertyGraphStore scoped to one edition. Rule extraction can miss paraphrases.'],
 neo:['Neo4j Graph + Vector RAG','Vector candidates + Neo4j paths → rank fusion → answer','Requires dense or hybrid retrieval and a live indexed Neo4j release. Library only.']
}
for(const key of ['light','microsoft'])architectures[key][0]+=' · local equivalent'
const archIds=Object.keys(architectures)
// Visual retrieval uses Automatic chat, outside the manual text pipelines.
const visualView=12+archIds.length
const currentArch=()=>archIds[idx-12]||''
function navigation(i){
 const groups=[['Workspace',[0,1]],['Corpus',[2,3,4]],['RAG Architectures',[...archIds.map((_,j)=>j+12),visualView]],['Research & Experiments',[5,6,7,8,9,10]]]
 const icons=['▦','◌','▤','§','⇄','⚗','⌘','✓','↗','△','◷','⚙']
 const name=j=>j===visualView?'Visual Document RAG':j>=12?architectures[archIds[j-12]][0]:j===10?'Query History & Traces':pages[j]
 const item=j=>'<button data-view="'+j+'" '+(j===i?'aria-current="page" class="on"':'')+' onclick="go('+j+')"><b aria-hidden="true">'+(j===visualView?'▧':icons[j]||'◇')+'</b>'+name(j)+'</button>'
 $('h1').textContent=name(i)
 $('nav').innerHTML=groups.map(([label,items],k)=>'<details data-group="'+k+'" '+(items.includes(i)||(localStorage['group'+k]??(k<2?'1':'0'))==='1'?'open':'')+'><summary>'+label+'</summary>'+items.map(item).join('')+(k===3?'<a href="/review">Validation Workspace ↗</a>':'')+'</details>').join('')+item(11)
 document.querySelectorAll('nav details').forEach(d=>d.ontoggle=()=>{if(d.isConnected)localStorage['group'+d.dataset.group]=d.open?'1':'0'})
 if(i===visualView)$('nav [aria-current="page"]').scrollIntoView({block:'nearest'})
 if(!$('#fold')){
  $('header').insertAdjacentHTML('afterbegin','<button id="fold" aria-label="Toggle sidebar">☰</button>')
  document.body.classList.toggle('folded',localStorage.fold==='1')
  $('#fold').onclick=()=>{localStorage.fold=document.body.classList.toggle('folded')?'1':'0';window.onresize()}
 }
}
const fmt=x=>x==null?'—':x.toLocaleString()
const technical=(label,value)=>details(label,raw(value))
let studioData
async function overview(rows){
 const a=data
 const measures={'Active documents':a.indexed,'Indexed passages':a.units,'Source pages':a.pages,'Evaluation questions':a.evaluation,'Policy wordings':a.kinds.wording,'Riders':a.kinds.rider,'Providers':Object.keys(a.insurers).length,'Sectors':Object.keys(a.sectors).length,'Graph nodes':a.graph?.current?.nodes,'Graph relationships':a.graph?.current?.edges,'Categories':Object.keys(a.categories).length}
 const panels=[['providersChart','Documents by provider'],['sectorChart','Sectors'],['passages','Indexed passages by provider'],['categoryChart','Categories · document count'],['quality','Retrieval · historical test, K = 10'],['architecture','Architecture replay · draft evidence'],['latencies','Answer timing · latest requests (ms)'],['relations','Knowledge graph · release snapshot'],['validationChart','Independent validation · lead decisions'],['failuresChart','Replay misses by architecture · draft labels'],['runtimeChart','Recorded median by architecture · ms'],['graphChart','Graph snapshot · counts']]
 app.innerHTML='<div class="hero"><div><small>POLICYLENS / RESEARCH LIBRARY</small><h2>Explore policy wording</h2><p>Find a clause, compare editions or inspect the evidence behind an answer.</p></div><button onclick="go(1)">Ask a question ↗</button></div><div class="shortcuts">'+[[2,'Policy library'],[4,'Compare policies'],[12,'RAG architectures'],[7,'Experimental results']].map(([j,t])=>'<button onclick="go('+j+')">'+t+' ↗</button>').join('')+'</div><section class="summary">'+Object.entries(measures).map(([k,v])=>'<div><small>'+k+'</small><strong>'+fmt(v)+'</strong></div>').join('')+'</section><div class="dashgrid">'+panels.map(([id,title])=>card(title,'<div role="img" aria-label="'+title+'" class="plot" id="'+id+'"></div>')).join('')+'</div>'
 const s=studioData=await api('studio')
 if(idx!==0)return
 function draw(id,opt){chart(id,{aria:{enabled:true},...opt})}
 function horizontal(id,values,scroll=false){
  const pairs=Object.entries(values).sort((a,b)=>b[1]-a[1])
  if(!pairs.length){$('#'+id).textContent='No measurements recorded yet.';return}
  const names=pairs.map(x=>x[0])
  draw(id,{grid:{containLabel:true,left:4,right:50,top:6,bottom:20},xAxis:{type:'value',min:0},yAxis:{type:'category',inverse:true,data:names,axisLabel:{width:110,overflow:'truncate'}},dataZoom:scroll?[{type:'slider',yAxisIndex:0,startValue:0,endValue:5,width:10,right:0}]:[],series:[{type:'bar',barMaxWidth:21,data:pairs.map(x=>x[1]),label:{show:true,position:'right'}}]})
 }
 const group={}
 for(const p of a.policies)if(p.indexed)group[issuer(p)]=(group[issuer(p)]||0)+p.units
 horizontal('providersChart',Object.fromEntries(Object.entries(a.insurers).map(([k,v])=>[issuer(a.policies.find(p=>p.insurer===k)),v])))
 horizontal('passages',group)
 horizontal('categoryChart',a.categories,true)
 draw('sectorChart',{legend:{bottom:0,type:'scroll'},series:[{type:'pie',radius:['38%','64%'],center:['50%','43%'],label:{formatter:'{c}'},data:Object.entries(a.sectors).map(([name,value])=>({name,value}))}]})
 draw('quality',bars(rows.filter(r=>['dense','bm25','hybrid','bge'].includes(r.method)),['ndcg10','mrr10']))
 const replay=(s.replay?.methods||[]).filter(r=>r.scoring&&r.completed)
 if(replay.length)draw('architecture',bars(replay,['recall','ndcg']))
 else $('#architecture').textContent='No comparable architecture replay yet.'
 if(!s.history.length)$('#latencies').textContent='No completed comparison timings yet.'
 else draw('latencies',{legend:{bottom:0},grid:{containLabel:true,left:5,right:12,top:12,bottom:50},xAxis:{type:'category',data:s.history.map(x=>x.time.slice(11,19))},yAxis:{type:'value'},series:['retrieval','generation'].map(name=>({name,type:'line',data:s.history.map(r=>r[name])}))})
 horizontal('relations',s.graph,true)
 horizontal('failuresChart',Object.fromEntries(replay.map(r=>[r.method,r.failures])))
 horizontal('runtimeChart',Object.fromEntries(Object.entries(s.performance).map(([k,v])=>[k,v.p50_ms])))
 draw('graphChart',{legend:{bottom:0},series:[{type:'pie',radius:['35%','60%'],data:Object.entries(a.graph?.current||{}).map(([name,value])=>({name,value}))}]})
 if(s.validation.length)draw('validationChart',bars(s.validation,['sealed','pending']))
 else $('#validationChart').textContent='Review data unavailable.'
}
function benchmark65(report,quality){
 if(!report?.batched)return ''
 const rows=[]
 for(const [method,label] of [['tiny','TinyBERT · '+report.depth],['hybrid','Hybrid']]){
  for(const [stage,name] of [['startup','First'],['miss','New'],['repeat','Repeat']]){
   const r=report.batched[method+'_'+stage]
   rows.push({method:label,request:name,n:r.requests,'req/s':stage==='startup'?'—':r.rps,'p50 ms':r.p50_ms,'p95 ms':r.p95_ms,'p99 ms':r.p99_ms,failures:r.failures})
  }
 }
 for(const [name,r] of [['TinyBERT · distinct editions',report.distinct_tiny?.miss],['BGE · 10',report.bge10?.miss]]){
  if(r)rows.push({method:name,request:'New',n:r.requests,'req/s':r.rps,'p50 ms':r.p50_ms,'p95 ms':r.p95_ms,'p99 ms':r.p99_ms,failures:r.failures})
 }
 const methods=quality?.validation?.methods||{}
 const scores=Object.entries(methods).map(([name,v])=>({method:name,'NDCG@10':v.ndcg10.toFixed(4),'MRR@10':v.mrr10.toFixed(4),'Recall@10':v.recall10.toFixed(4)}))
 return card('V6.5 · Prepared retrieval',
  '<p>Recorded on the local library with three clients targeting five requests per second. The first row is a single request. TinyBERT ran first. Hybrid can reuse embeddings.</p>'+
  table(rows,['method','request','n','req/s','p50 ms','p95 ms','p99 ms','failures'])+
  '<p>Ranking cache misses use new policy and question pairs. Times exclude answer generation. BGE and the distinct-edition test each used a fresh server. Timings from the prior release appear below.</p>'+
  (scores.length?'<h3>Development comparison</h3><p>'+esc(quality.validation.positive)+' provisional questions. Independent review is pending.</p>'+table(scores,['method','NDCG@10','MRR@10','Recall@10']):''))
}

function retrievalTiming(report,wide,prepared){
 const heading='V6.4 · Retrieval latency'
 if(!report?.current)return card(heading,'<p>No load test is available for this snapshot.</p>')
 const rows=[]
 for(const [method,label] of [['hybrid','Hybrid'],['bge','Hybrid + BGE']]){
  const key=method+'_miss'
  const trials=[['V6.3 · miss',report.baseline[key]],['V6.4 · miss',report.current[key]],
                ['V6.4 · repeat',report.current[method+'_repeat']]]
  for(const [run,m] of trials){
   rows.push({method:label,run,n:m.requests,'req/s':m.rps,'p50 ms':m.p50_ms,
    'p95 ms':m.p95_ms,'p99 ms':m.p99_ms,failures:m.failures})
  }
 }
 const status=Object.entries(report.comparison).map(([name,m])=>
  '<strong>'+esc(name==='hybrid'?'Hybrid':'Hybrid + BGE')+'</strong> · '+
  (m.meets_target?'met target':'outside target')+' · '+esc(m.identical)+' matched responses').join('<br>')
 const start=report.current
 let stress=''
 if(wide?.prepared?.wide_miss){
  const lazy=wide.lazy.wide_miss, ready=wide.prepared.wide_miss
  stress='<h3>Distinct editions</h3><p>'+esc(ready.requests)+' unique questions across as many policies after one startup request. '+
   'Hybrid p99 was '+esc(lazy.p99_ms)+' ms with on-demand loading and '+esc(ready.p99_ms)+
   ' ms with the library prepared at startup, at '+esc(ready.rps)+' requests/s in the prepared run.</p>'
 }
 const live=prepared?'Library prepared at startup':'Library loaded on demand'
 return card(heading,'<p><strong>Current server</strong> · '+live+'</p><p>Recorded local load test · '+esc(report.users)+' users · target p99 below '+
  esc(report.threshold_ms)+' ms at '+esc(report.target_rps)+' requests/s on new rankings.</p>'+
  '<p>'+status+'</p>'+table(rows,['method','run','n','req/s','p50 ms','p95 ms','p99 ms','failures'])+
  '<p>First requests measured separately · Hybrid '+esc(start.hybrid_startup.p50_ms)+' ms · BGE '+
  esc(start.bge_startup.p50_ms)+' ms.</p><p>Misses use new policy and question pairs. Embeddings may be reused. Repeats reuse rankings. Timings exclude answer generation.</p>'+stress)
}

function evaluation81(v){
 if(!v?.overall)return card('V8.1 · Evaluation','No matching report for the active library.')
 const {overall:o,groups,coverage,judge:j,targets,sample}=v
 const pct=x=>(100*x).toFixed(1)+'%'
 const ci=m=>m?.ci?m.ci.map(pct).join(' – '):'—'
 const value=m=>m?pct(m.mean):'Pending'
 const metric=(label,key)=>{const m=o.metrics[key]
   return {measure:label,cases:m?.n,estimate:value(m),interval_95:ci(m),decision:targets[key]||'—'}}
 const labels={routed:'Multi-step',visual:'Visual',fact:'Facts',exact:'Definitions',negative:'Scope controls'}
 const bars=Object.entries(groups).map(([key,g])=>{
   const m=g.metrics.all_sources||g.metrics.expected_action
   return '<div class="v81bar"><span>'+esc(labels[key])+'</span><progress max="1" value="'+Number(m.mean)+'" aria-label="'+esc(labels[key])+'"></progress><b>'+Math.round(m.mean*m.n)+' / '+m.n+'</b></div>'
 }).join('')
 const rows=Object.entries(groups).map(([k,g])=>({group:labels[k],total:g.n,answered:g.counts.answer||0,
    abstained:g.counts.abstain||0,refused:g.counts.refuse||0,errors:g.counts.error||0,
    interval_95:ci(g.metrics.all_sources||g.metrics.expected_action)}))
 const stats=[['Cases',o.n],['Answered',o.counts.answer||0],['Abstained',o.counts.abstain||0],['Refused',o.counts.refuse||0]]
 const numbers='<div class="v81stats">'+stats.map(([k,n])=>'<div>'+k+'<strong>'+Number(n)+'</strong></div>').join('')+'</div>'
 const diagnostic=[['All draft sources','all_sources'],['Verified citation links','verified_links'],['Draft citation precision','citation_precision'],
    ['False abstentions','false_abstention'],['Missing facts','abstain_accuracy'],['Required refusals','refuse_accuracy'],
    ['Page Recall@5','page_recall5'],['Exact table cells','exact_cell'],['Recall@3','recall3'],['Recall@10','recall10'],['MRR@10','mrr10'],['NDCG@10','ndcg10']]
 const formal=[['Context precision','context_precision'],['Context recall','context_recall'],['Faithfulness','faithfulness'],
    ['Answer relevancy','answer_relevancy'],['Answer correctness','answer_correctness'],['Exclusion recall','exclusion_recall'],['Including abstentions','exclusion_all']]
 const byGroup=Object.entries(groups).flatMap(([k,g])=>formal.flatMap(([name,key])=>{
   const m=g.metrics[key]
   return m?[{group:labels[k],measure:name,cases:m.n,estimate:value(m),interval_95:ci(m)}]:[]
 }))
 const measures=a=>table(a.map(([label,key])=>metric(label,key)),['measure','cases','estimate','interval_95','decision'])
 return card('V8.1 · Automatic evaluation','<section id="evaluation81"><span class="tag">'+
    (j.approved?'Judge approved':'Human review pending')+'</span><p>Local replay · '+sample.editions+' editions · '+sample.families+' product families · Extractive answers</p>'+numbers+
    '<h3>Draft source matches and scope checks</h3>'+bars+
    '<p>The first four groups require every draft source. Scope controls measure the expected refusal or abstention. A source match alone cannot establish correctness.</p>'+
    '<details><summary>Outcomes and 95% intervals</summary>'+table(rows,Object.keys(rows[0]))+measures(diagnostic)+
    '<p>Ranking metrics exclude '+v.missing_rankings+' text cases without a returned ranking. Local median '+o.p50_ms.toFixed(1)+' ms · p99 '+(o.p99_ms/1000).toFixed(2)+' s with a reusable visual worker.</p></details>'+
    '<details><summary>Human validation and RAGAS metrics</summary><p>Sample audit '+j.audit+' / '+sample.audit+
    ' · Judge labels '+j.human+' / 50 · Exclusion reviews '+(coverage.total-(coverage.states.missing||0))+' / '+coverage.total+'</p>'+
    (j.agreement.n?'<p>Cohen’s κ '+(j.agreement.kappa?.toFixed(3)??'undefined')+' · False passes '+j.agreement.fp+' / '+j.agreement.human_failures+'</p>':'')+
    measures(formal)+(byGroup.length?table(byGroup,Object.keys(byGroup[0])):'')+
    '<p>Acceptance requires a validated judge and a lower 95% bound above 70% for context precision and 85% for faithfulness. RAGAS uses answered, answerable cases. Missing scores stay pending.</p></details></section>')
}

function agentReport(v){
 if(!v?.routing)return ''
 const count=m=>Number(m.correct)+' / '+Number(m.count)
 let body='<p class="tag">Development checks · independent review pending</p>'+
   '<p>Routing decisions '+count(v.routing)+' · Grading actions '+count(v.grading)+'</p>'+
   '<p>Routing uses scripted questions. Grading was measured on the examples used to tune the thresholds.</p>'
 if(v.tools)body+='<p>Tool audit · '+v.tools.required_checks+' questions required exclusion checks. '+
   v.tools.missing_tools.length+' cases missed a required tool or check. Human review of applicability is pending.</p>'
 if(v.regression){
   const r=v.regression
   body+='<p>Regression · '+r.passed+' / '+r.count+' action and evidence checks passed.</p>'
   if(r.scorable)body+='<p>Reference sources · '+r.hits+' / '+r.scorable+' matched, compared with '+r.baseline_hits+
    ' in the earlier text baseline. Local p99 was '+(r.p99_ms/1000).toFixed(2)+' s against a target below 2 s.</p>'
 }
 if(v.metrics){
   const rows=Object.entries(v.metrics).map(([type,m])=>({type,cases:m.n,text:m.text,automatic:m.automatic,
    change:(m.difference*100).toFixed(1)+' pp',interval:m.interval?m.interval.map(x=>(x*100).toFixed(1)).join(' to ')+' pp':'Single case'}))
   body+='<h3>V7.1 · Reference matches by evidence type</h3>'+table(rows,Object.keys(rows[0]))+
    '<p>Counts reflect the cited page and, for tables, the reference value. Forms and images use field or region checks. Intervals use paired resampling. A source match alone cannot verify the answer.</p>'+
    '<p>Median local time · Text '+v.totals.text.median_ms+' ms · Automatic '+v.totals.automatic.median_ms+' ms</p>'
 }
 return card('V8.0 · Routing and evidence checks',body)
}

async function research(i){
 const s=await api('studio')
 if(idx!==i)return
 app.insertAdjacentHTML('afterbegin',card('Historical V6 · measured results', '<p>V6 notebooks · '+s.labs.map(n=>'<a href="/api/studio/labs/'+n+'">Lab '+n+'</a>').join(' · ')+'</p><p>Draft labels · '+esc(s.snapshot)+' · compare only within the same sample and cutoff.</p>'+table(s.replay?.methods||[],['method','n','completed','failures','recall','ndcg','p50','p95'])+technical('Architecture replay and failures',s.replay)+technical('RRF weight sweep · validation',s.weights)+technical('Recent pipeline times and percentiles',s.performance)+technical('Graph distribution',s.graph)+technical('Review progress',s.validation)+technical('Adjudicated graph metrics and human agreement',{relations:s.relations,agreement:s.agreement})+technical('Historical validation · separate configurations',s.bench)))
 const names={draft:'Development',gold:'Adjudicated regression',benchmark:'Independent benchmark'}
 const reports=Object.entries(s.v62||{}).map(([key,report])=>
  '<h3>'+esc(names[key])+' · '+report.n+' answerable cases</h3>'+
  '<p>'+esc(report.labels)+' · reproduced rankings · visual evidence scored by page</p>'+
  table(report.methods.map(m=>({method:m.method,'NDCG@10':m.ndcg10.toFixed(4),'MRR@10':m.mrr10.toFixed(4),
    'Recall@5':m.context_recall5.toFixed(4),'Recall@10':m.context_recall10.toFixed(4)})),
    ['method','NDCG@10','MRR@10','Recall@5','Recall@10'])).join('')
 const pending=s.v62?.benchmark?'':'<p>Independent retrieval scores are pending review and adjudication.</p>'
 app.insertAdjacentHTML('afterbegin',card('V6.4 · Retrieval evaluation',reports+pending+
  '<p>These measures track retrieved evidence. Answer support and complete exclusions require separate checks.</p>'))
 if(i===7)app.insertAdjacentHTML('afterbegin',evaluation81(s.v81)+agentReport(s.v8))
 if(i===8)app.insertAdjacentHTML('afterbegin',benchmark65(s.load65,s.quality65)+retrievalTiming(s.load64,s.wide64,s.library_prepared))
 if([7,8,10].includes(i))monitorPanel(i)
 if(i===7){correctionPanel();releasePanel91();releasePanel92()}
}

const methodNames={bm25:'Sparse · BM25',dense:'Dense · vectors',hybrid:'Hybrid · RRF'}
function pipelinePicker(box,r,payload,retry){
 const panel=document.createElement('div')
 panel.className='pick'
 const only=currentArch()

 if(r.pick==='method'){
  panel.innerHTML='<h3>How should I search?</h3><p>'+r.scope.map(policyLink).join(' · ')+'</p>'+
  '<p>BM25 finds exact terms and clause numbers. Dense matches paraphrases. Hybrid combines both rankings.</p>'+
  '<label>Chunking <select id="split">'+opts(['structure','fixed','overlap','sentence','semantic'])+'</select></label>'+
  '<label>Candidates <input id="depth" type="number" required min="1" max="40" value="20"></label>'+
  '<label>Top K <input id="top" type="number" required min="1" max="20" value="'+cfg.top+'"></label>'+
  '<label>RRF constant <input id="fusion" type="number" required min="1" max="200" value="20"></label>'+
  '<div id="chunkOpts"></div><small>Semantic splitting uses embeddings. RRF applies to hybrid or graph fusion only.</small><br>'+
  Object.entries(methodNames).map(([id,name])=>'<button data-method="'+id+'" '+(only==='neo'&&id==='bm25'?'disabled':'')+'>'+name+'</button>').join('')
  const split=panel.querySelector('#split')
  split.onchange=()=>{
   panel.querySelector('#chunkOpts').innerHTML=split.value==='semantic'?'<label>Similarity <input type="number" required id="threshold" min="0" max="1" step=".01" value=".45"></label>':
   ['fixed','overlap'].includes(split.value)?'<label>Words <input type="number" required id="size" min="32" max="512" value="256"></label>'+(split.value==='overlap'?'<label>Overlap <input type="number" required id="overlap" min="0" max="256" value="32"></label>':''):''
  }
 }else{
  panel.innerHTML='<h3>'+methodNames[payload.retrieval]+' · evidence preview</h3>'+
  r.preview.map(p=>'<p>'+ (payload.upload?'Attached PDF':policyLink(p.policy))+' · '+p.count+' candidates · '+p.ms+' ms</p>'+
  p.sources.map(u=>details('Page '+u.page+' · clause '+(u.clause||'—')+' · score '+u.score.toFixed(4),'<p>'+esc(u.text)+'</p><small>'+esc(u.id)+'</small>'+raw({sources:u.source_ids,scores:u.signals}))).join('')).join('')+
  '<p>Graph pipelines only <label>Rank weight <input id="weight" type="number" value="1" min=".1" max="5" step=".1"></label><label>Property depth <input id="hops" type="number" value="2" min="1" max="3"></label></p>'+
  '<small>Advanced uses BGE. Other architectures skip cross-encoding. Ranking scores are not accuracy. Final runs repeat retrieval independently.</small><h3>'+(only?'Confirm this architecture':'Choose an architecture')+'</h3>'+
  '<button data-reset="true">Change search</button>'+
  (!only||only==='microsoft'?'<label>Microsoft equivalent mode <select id="gmode">'+opts(['local','global'])+'</select></label>':'')+
  (only?[only]:archIds).map(id=>'<div><button data-arch="'+id+'" '+(id==='neo'&&(payload.upload||payload.retrieval==='bm25')?'disabled':'')+'>'+architectures[id][0]+'</button> <small>'+architectures[id][2]+'</small></div>').join('')
 }
 panel.onclick=e=>{
  const {method,arch,reset}=e.target.dataset
  if([...panel.querySelectorAll("input")].some(el=>!el.reportValidity()))return
  if(reset){retry({retrieval:'',remember:false});return}
  if(method){
   if(!$('#depth').reportValidity()||!$('#fusion').reportValidity())return
   retry({retrieval:method,split:$('#split').value,depth:+$('#depth').value,fusion_k:+$('#fusion').value,top:+$('#top').value,size:Number($('#size')?.value||256),overlap:Number($('#overlap')?.value??32),threshold:Number($('#threshold')?.value??.45)})
  }
  if(arch)retry({architecture:arch,confirmed:true,graph_mode:arch==='microsoft'?$('#gmode').value:'local',graph_weight:+$('#weight').value,traversal:+$('#hops').value})
 }
 box.append(panel)
}
function studioRuns(t){
 if(!t.runs[0]?.architecture)return t.runs.map(answerHTML).join('')
 const rec=t.context.recommendation,dual=t.runs.length===2
 const rows=t.runs.map(r=>({
  retrieval:r.method,architecture:r.architecture,chunking:r.split,reranker:r.traces.some(a=>a.reranker)?(r.configuration?.reranker||'BGE'):'—',
  graph:r.traces.some(a=>a.graph)?r.architecture:'—',evidence:r.documents.reduce((n,d)=>n+d.citations.length,0),
  grounding:r.status,validation_ndcg10:rec?.historical_validation?.[r.method]?.ndcg10??'N/A',
  claim_pass:r.traces.map(a=>a.estimate?.claim_pass_rate?.toFixed(2)??'—').join(' / '),
  term_coverage:r.traces.map(a=>a.estimate?.query_term_coverage?.toFixed(2)??'—').join(' / '),
  recall:r.traces.map(a=>a.ground_truth?.recall??'N/A').join(' / '),tokens:r.tokens??'—',...r.timings
 }))
 return (dual?'<p><b>AI recommendation · '+esc(rec.retrieval+' / '+rec.architecture)+'</b> '+esc(rec.reason)+'</p>'+technical('Selection signals and historical validation · not live quality',rec):'')+
 '<div class="'+(dual?'dual':'single')+'">'+t.runs.map((r,i)=>card((dual?(i?'AI choice':'Your choice'):rec?'Automatic':'Manual')+' · '+architectures[r.architecture][0],
 answerHTML(r)+'<p><small>'+methodNames[r.method]+' · '+esc(r.split)+' · '+esc(r.configuration?.reranker||'none')+' reranking · '+r.timings.total+' ms</small></p>'+
 technical('Executed configuration and limitations',{...r.configuration,limit:architectures[r.architecture][2]})+
 (!dual&&rec?details('Why this approach?',esc(rec.reason)+raw(rec)):'')+
 r.traces.map(a=>details('Evaluation and evidence estimates','<p>Ground truth</p>'+(typeof a.ground_truth==='string'?esc(a.ground_truth):raw(a.ground_truth||'Unavailable'))+
 technical('Evidence estimates · lexical coverage and claim checks',a.estimate))+technical('Technical details · ranking, paths, timings and generation',a)).join(''))).join('')+'</div>'+
 (dual?(t.context.agreement?'<p>Both approaches chose the same configuration. Each ran independently.</p>':'')+'<h3>Comparison · time in milliseconds</h3><p>Validation NDCG@10 describes historical retrieval only. Term coverage and claim pass rates are estimates. Runs execute sequentially and may share cached embeddings.</p>'+table(rows,Object.keys(rows[0]))+'<p>'+esc(t.context.verdict)+'</p>':'')+
 technical('End-to-end time and process resources',{ms:t.ms,...t.resources,routing:t.context.timings,first_token:'Unavailable · non-streaming model',cost:'No configured price'})
}

function monitorPanel(i){
 const title={7:'Evidence checks',8:'Request performance',10:'Request traces'}[i]
 app.insertAdjacentHTML('afterbegin',card(title,
  '<section id="monitor82"><div class="monitorTools"><label>Traffic <select aria-label="Traffic"><option value="live">Live requests</option><option value="synthetic">Synthetic probes</option></select></label><button>Refresh</button><small>V9.0 · Last 1,000 requests within 14 days</small></div><div aria-live="polite"></div></section>'))
 const root=$('#monitor82'), picker=root.querySelector('select'), body=root.querySelector('[aria-live]')
 let seq=0
 async function refresh(){
  const id=++seq
  body.textContent='Loading local traces…'
  try{
   const data=await api('observability?traffic='+picker.value)
   if(id!==seq || !root.isConnected)return
   if(!data.available)throw Error()
   body.innerHTML=monitorBody(i,data)
  }catch{
   if(id===seq)body.textContent='Local telemetry is unavailable. Check the development spool and refresh.'
  }
 }
 picker.onchange=refresh
 root.querySelector('button').onclick=refresh
 refresh()
}

function monitorBody(i,d){
 const m=d.metrics, synthetic=d.traffic==='synthetic'
 const ratio=(n,t)=>t?n+' / '+t:'—'
 const ms=v=>v==null?'—':v+' ms'
 const cards=i===7?{'Checked samples':ratio((m.samples.passed||0)+(m.samples.failed||0),m.n),
   'Missing exclusion checks':ratio(m.unchecked,m.required),'Expected page cited':ratio(m.hits,m.known),
   [synthetic?'Probes passed':'Missing links']:synthetic?ratio(m.probe_pass,m.n):m.missing_links}:
   {'Requests':m.n,'Median':ms(m.p50),'P95':ms(m.p95),'P99':ms(m.p99)}
 const summary='<div class="summary">'+Object.entries(cards).map(([k,v])=>'<div><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>').join('')+'</div>'
 const alerts='<h3>Daily probe alerts · UTC</h3>'+
   (d.probe_days.length?table(d.probe_days,['day','passed','n','state']):'')+(d.alerts.length?table(d.alerts,['day','state','rate','n']):
   '<p>No notifications recorded. Two consecutive closed days below 85% trigger an alert. Each day needs at least 10 distinct probes.</p>')
 if(!m.n)return '<p>No '+(synthetic?'synthetic probes':'live requests')+' in this window.</p>'+alerts
 const routes=Object.entries(d.by_route).map(([route,r])=>({route,n:r.n,errors:r.errors,
   answers:r.actions.answer||0,abstained:r.actions.abstain||0,refused:r.actions.refuse||0,
   retries:r.retries,fallbacks:r.fallbacks,unchecked:ratio(r.unchecked,r.required),unresolved:r.unresolved,
   verification_failures:r.verification_failures,empty:ratio(r.empty,r.attempts),p99_ms:r.p99}))
 const times='<h3>Stage latency</h3>'+table(m.timings,['stage','n','p50_ms','p95_ms'])+
   '<p>Stages may overlap. Total time includes response streaming and excludes background export.</p>'
 const traffic='<p>'+d.rpm+' requests in the last minute · '+m.errors+' errors or interruptions · '+m.incomplete+' incomplete traces</p>'+
   '<p>Local export queue · '+d.pending+' pending · '+d.retrying+' retrying · '+(d.lag_s??0)+' s oldest wait · '+d.dropped+' dropped across this process</p>'
 const checks='<h3>Evidence and routing</h3>'+table(routes,Object.keys(routes[0]))+
   '<p>Empty searches '+ratio(m.empty,m.attempts)+' · Ranked requests with a matching citation '+ratio(m.matched,m.ranked)+
   ' · Retries '+m.retries+'</p><p>Structural samples · '+Object.entries(m.samples).map(([k,v])=>esc(k)+' '+v).join(' · ')+
   '. Linked sources alone cannot establish answer accuracy or complete exclusion recall.</p>'+
   (synthetic?'<p>Probe checks also require the expected action and, where labelled, the expected page. These results are separate from human evaluation.</p>':'')
 const usage=details('Model usage and cost',table(Object.entries(m.tokens).map(([token,t])=>({token,reported:ratio(t.reported,m.n),total:t.reported?t.total:null})),['token','reported','total'])+
   '<p>External API charges $'+m.external_usd+' · Local compute cost unavailable. Missing counts are shown as —.</p>')
 const days=details('By UTC day',table(Object.entries(d.daily).map(([day,r])=>({day,n:r.n,errors:r.errors,p99_ms:r.p99,probes:synthetic?ratio(r.probe_pass,r.n):null})),['day','n','errors','p99_ms','probes']))
 const traces='<h3>Latest requests</h3>'+d.recent.map(r=>details(r.started.slice(0,19).replace('T',' ')+' UTC · '+r.route+' · '+r.action+' · '+ms(r.total_ms),
   '<code>'+esc(r.trace_id)+'</code><p>Grade '+esc(r.grader_score??'—')+' · '+esc(r.verification_status)+' · Sample '+esc(r.sample)+'</p>'+
   (r.spans.length?table(r.spans,['name','offset_ms','ms','count','score','decision','hop','mode','new_sources','grade']):'<p>No recorded stages</p>')+
   (r.turns.length?table(r.turns,['route','required','checked','cited','verbatim_exclusions','hops','stop','verified_claims','source_fallback']):''))).join('')
 const recovery=m.corrective_turns?'<h3>Correction activity</h3><p>'+m.hops+' retrieval rounds across '+m.corrective_turns+
   ' turns · '+m.recovered+' answers recovered · '+m.verified_claims+' citation checks passed · '+m.source_fallbacks+' wording fallbacks</p>'+
   '<p>Stop reasons · '+Object.entries(m.stops).map(([key,n])=>esc(key.replaceAll('_',' '))+' '+n).join(' · ')+'</p>':''
 return summary+recovery+(i===7?checks+alerts+days:i===8?traffic+times+usage+days+checks:traffic+traces)
}

async function correctionPanel(){
 app.insertAdjacentHTML('afterbegin',card('V9.0 · Evidence recovery',
  '<section id="correction9" aria-live="polite">Loading open diagnostics…</section>'))
 const panel=$('#correction9')
 try{
  const data=await api('correction')
  if(!panel.isConnected)return
  if(!data.available)throw Error()
  const d=data.development, reg=data.regression.v9, v=data.visual, m=data.probes.metrics
  const fraction=value=>Math.round(value.mean*value.n)+' / '+value.n
  const rows=[['Expected action','expected_action'],['All draft sources found','all_sources'],
    ['False abstentions','false_abstention'],['Answers with valid links','verified_links']].map(([measure,k])=>({
     measure,earlier_replay:fraction(d.previous[k]),V9:fraction(d.current[k])
    }))
  const counts={'Open questions':d.current.n,'Action gains':d.action_wins,'Action losses':d.action_losses,
    'Regression checks':reg.passed+' / '+reg.n}
  panel.innerHTML='<span class="tag">'+(data.enabled?'Correction enabled':'V8.2 rollback active')+'</span>'+
    '<p>Open development replay using policy quotations. Action gains count responses that changed to the expected action.</p>'+
    '<div class="summary">'+Object.entries(counts).map(([k,n])=>'<div><small>'+esc(k)+'</small><strong>'+esc(n)+'</strong></div>').join('')+'</div>'+
    table(rows,['measure','earlier_replay','V9'])+
    '<p>Draft evidence checks only. Human review and the paired hallucination test are pending.</p>'+
    details('Retrieval rounds and remaining failures',
      table(Object.entries(d.hops).map(([rounds,questions])=>({rounds,questions})),['rounds','questions'])+
      '<p>Zero rounds includes requests stopped by the policy guard.</p>'+
      '<p>Visual page hits '+v.page_hits+' / '+v.n+' · Exact table cells '+v.correct_cells+' / '+v.tables+
      (m?' · Operational probes passed '+m.probe_pass+' / '+m.n:'')+'</p>'+
      Object.entries(reg.failures).map(([k,s])=>'<p>'+esc(k)+' · '+esc(s)+'</p>').join(''))
 }catch{panel.textContent='Matching V9 replay reports are unavailable. Run the development evaluation to refresh them.'}
}

async function releasePanel91(){
 app.insertAdjacentHTML('afterbegin',card('V9.1 · Private deployment',
  '<section id="release91" aria-live="polite">Checking release evidence…</section>'))
 const panel=$('#release91')
 try{
  const data=await api('release91')
  if(!panel.isConnected)return
  if(!data.available)throw Error()
  const d=data.development,a=d.audit,r=data.regression.current
  const counts={'Draft regressions':r.passed+' / '+r.n,'Citations located':a.located+' / '+a.records,
   'Text rankings retained':a.retained_text||0,'Open questions':d.open.n}
  const rows=Object.entries(data.load.warm||{}).map(([route,s])=>({
   route,requests:s.n,errors:s.errors,p99_ms:s.p99_ms,target_ms:s.target_ms,
   status:s.errors?'Errors':s.p99_ms<s.target_ms?'Within time target':'Missed time target'
  }))
  panel.innerHTML='<span class="tag">Local study only</span><div class="summary">'+
   Object.entries(counts).map(([k,v])=>'<div><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>').join('')+'</div>'+
   '<p>Fixed set of '+d.fixed_n+' text questions · NDCG@10 '+d.ndcg10.ranking.toFixed(4)+
   '. Earlier matches are diagnostic. A missing table value still requires an abstention.</p>'+
   (rows.length?table(rows,['route','requests','errors','p99_ms','target_ms','status']):'<p>Load test pending.</p>')+
   '<p>Cross-role checks passed · '+esc(data.security.denied??'Pending')+
   ' · Comparison questions prepared · '+esc(data.comparison.n??'Pending')+'</p>'+
   '<p>Source locations are checked automatically. Claim support, exclusion completeness, T13-08 and the blinded comparison await review.</p>'
 }catch{panel.textContent='V9.1 evidence unavailable. Run the private development replay.'}
}

async function releasePanel92(){
 app.insertAdjacentHTML('afterbegin',card('V9.2 · Evidence quality & response time',
  '<section id="release92" aria-live="polite">Checking local results…</section>'))
 const panel=$('#release92')
 try{
  const data=await api('release92')
  if(!panel.isConnected)return
  if(!data.available)throw Error()
  const d=data.development, a=d.audit, old=data.previous.development, w=data.load.warm
  const count=s=>Math.round(s.mean*s.n)+' / '+s.n
  const score=x=>({
   'Expected action':count(x.open.expected_action),
   'All draft sources':count(x.open.all_sources),
   'False abstentions':count(x.open.false_abstention),
   'Final text NDCG@10':x.ndcg10.final_ranking.toFixed(4),
   'Visual page hits':count(x.open.page_recall5),
   'Exact table cells':count(x.open.exact_cell),
   'Original visual set · cells':x.visual.cell_hits+' / '+x.visual.tables,
   'Original visual set · pages':x.visual.page_hits+' / '+x.visual.n
  })
  const prev=score(old)
  const rows=Object.entries(score(d)).map(([measure,current])=>({measure,previous:prev[measure],current}))
  const timing=(route,s,prior)=>({route,requests:s.n,previous_ms:prior?.p99_ms??'—',
   p99_ms:s.p99_ms,rate:s.rps??'—',errors:s.errors,
   status:s.errors?'Errors':s.p99_ms>=s.target_ms?'Missed latency':
     (s.rps??Infinity)<data.load.target_rps?'Missed rate':s.rps?'Met':'Route only'})
  const times=w?Object.entries(w).map(([k,s])=>timing(k==='mixed'?'Mixed traffic':k,s,data.previous.load.warm[k])):[]
  if(w)for(const [k,s] of Object.entries(w.mixed.routes))times.push(timing('Mixed · '+k,s,data.previous.load.warm.mixed.routes[k]))
  const trials=data.trials.worker===data.load.worker?(data.trials.trials||[]):[]
  const p=data.probes.overall
  const cold=data.load.first_requests||[]
  const initial=cold.map(r=>({route:r.route,ms:r.ms,
    status:r.ms<(r.route==='retrieve'?100:2000)?'Within time target':'Missed time target'}))
  const paired=data.retrieval.metrics?Object.entries(data.retrieval.metrics).map(([metric,m])=>({
   metric,baseline:m.tagged,candidate:m.candidate,delta:m.delta.mean
  })):[]
  trials.forEach((s,i)=>times.push(timing('Trial '+(i+1),s)))
  const counts={'Draft regressions':data.regression.current.passed+' / 30','Citations located':a.located+' / '+a.records,
    'Exclusion searches':a.searched+' / '+a.coverage,'Operational probes':data.probes.overall?.passed!=null?data.probes.overall.passed+' / 60':'Pending'}
  panel.innerHTML='<span class="tag">Private tests · provisional labels</span><div class="summary">'+
    Object.entries(counts).map(([k,v])=>'<div><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>').join('')+'</div>'+
    '<h3>V9.1 compared with V9.2</h3>'+table(rows,['measure','previous','current'])+
    '<h3>Response times · p99 in milliseconds</h3><p>Target of 5 requests/s. Retrieval must finish below 100 ms and answers below 2,000 ms.</p>'+
    (times.length?table(times,['route','requests','previous_ms','p99_ms','rate','errors','status']):'<p>Load test pending.</p>')+
    '<h3>First requests after startup</h3>'+table(initial,['route','ms','status'])+
    (p?'<p>Dashboard probes · '+esc(p.p99)+' ms p99 · '+(p.p99<2000?'Within time target':'Missed time target')+'</p>':'')+
    (paired.length?'<h3>Retrieval comparison · '+Number(data.retrieval.n)+' provisional queries</h3>'+
      table(paired,['metric','baseline','candidate','delta']):'')+
    '<p>'+trials.length+' / 3 extended trials recorded. Repeated prompts benefit from the local cache.</p>'+
    '<p>Pending review · T13-08, claim support, complete exclusion recall, judge agreement and external comparison. No publication approved.</p>'
  // Repeat the column names inside wide tables when a phone shows one record at a time.
  for(const grid of panel.querySelectorAll('table')){
   const headers=Array.from(grid.rows[0].cells,cell=>cell.textContent)
   if(headers.length<=3)continue
   grid.classList.add('wide')
   for(const cell of grid.querySelectorAll('td'))cell.dataset.label=headers[cell.cellIndex]
  }
 }catch{panel.textContent='Results unavailable. Check the release files and run identifiers.'}
}
