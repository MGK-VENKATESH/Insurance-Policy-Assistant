// V4 uses the same dashboard shell and shared metadata. No benchmark data
// enters the chat composer, including when regenerating a previous turn.
let sessionId=sessionStorage.getItem('lastThread')||'',threadData=null,scopeFilter={},pendingDraft='',job=null
const engines={hybrid:'Hybrid RAG',bge:'Hybrid + BGE',naive:'Naive RAG',bm25:'BM25',dense:'Dense',graph:'GraphRAG'}
const cleanTitle=r=>r.name.replace(/^policy clauses?\s*[-_ ]*/i,'').trim()||r.name
const edition=r=>issuer(r)+' · '+cleanTitle(r)
const optionLabel=r=>edition(r)+' — '+(r.uin||r.version||'Edition')+' · '+r.id.slice(0,6)
const policyLink=p=>'<a href="/api/pdf/'+p+'" target="_blank" rel="noopener">'+esc(edition(byId(p)))+'</a>'
function filterFields(id,values={}){
 const lists={insurer:[...new Map(data.policies.map(r=>[r.insurer_id,r.insurer])).entries()],category:Object.keys(data.categories).sort().map(c=>[c,c]),policy:data.policies.map(r=>[r.id,optionLabel(r)])}
 return '<div class="filters">'+Object.entries(lists).map(([k,a])=>'<label>'+({insurer:'Insurer',category:'Category',policy:'Policy or edition'}[k])+'<input autocomplete="off" list="'+id+k+'s" id="'+id+k+'" placeholder="Automatic" value="'+esc(a.find(v=>v[0]==values[k])?.[1]||'')+'"><datalist id="'+id+k+'s">'+a.map(([v,t])=>'<option data-id="'+v+'" value="'+esc(t)+'"></option>').join('')+'</datalist></label>').join('')+'</div>'
}
function readFilters(id){
 let f={}
 for(let key of ['insurer','category','policy']){
  const input=$('#'+id+key),v=input.value.trim()
  if(!v)continue
  const hit=[...input.list.options].find(o=>o.value==v)
  if(!hit)throw Error('Select a matching '+key+' from the list or clear the field.')
  f[key]=hit.dataset.id
 }
 return f
}
function startChat(f={},draft=''){
 sessionStorage.removeItem('lastThread');sessionId='';scopeFilter=f;pendingDraft=draft;go(1)
}
function modal(html){
 const dlg=document.createElement('dialog')
 dlg.innerHTML=html;document.body.append(dlg);dlg.onclose=()=>dlg.remove();dlg.showModal()
 return dlg
}
async function historyModal(){
 const list=await api('chats')
 const dlg=modal('<div class="row"><h2>Conversations</h2><button id="close">Close</button></div><input id="findChat" placeholder="Search conversations"><div id="past"></div>')
 $('#close').onclick=()=>dlg.close()
 function render(){
  const a=list.filter(x=>x.title.toLowerCase().includes($('#findChat').value.toLowerCase()))
  $('#past').innerHTML=a.map(x=>'<div class="historyrow"><button data-open="'+x.id+'">'+esc(x.title)+'</button><button data-name="'+x.id+'">Rename</button><button data-remove="'+x.id+'">Delete</button></div>').join('')||'<p>No conversations found.</p>'
 }
 $('#findChat').oninput=render;render()
 $('#past').onclick=async e=>{
  const {open,name,remove}=e.target.dataset
  if(open){dlg.close();sessionId=open;sessionStorage.setItem('lastThread',open);scopeFilter={};go(1)}
  if(name){let row=list.find(x=>x.id==name),title=prompt('Conversation title',row.title)?.trim();if(title){await api('chats/'+name+'/rename',{title});row.title=title;render();if(name===sessionId)$('#threadTitle').textContent=title}}
  if(remove&&confirm('Delete this conversation, its traces and feedback?')){
   const r=await fetch('/api/chats/'+remove,{method:'DELETE',headers:{'X-Confirm':'delete'}})
   if(!r.ok)throw Error('Could not delete conversation')
   list.splice(list.findIndex(x=>x.id===remove),1);render()
   if(remove===sessionId){dlg.close();startChat()}
  }
 }
}
function sources(d){
 if(!d.primary&&!d.citations?.length)return ''
 const r=byId(d.policy)
 return details('Sources & restrictions · '+d.citations.length,'<small>'+esc(r.insurer)+' · '+esc(r.uin||'UIN unavailable')+' · '+esc(r.version||'Version unavailable')+'</small>'+d.citations.map((u,i)=>'<p class="tag">['+(i+1)+'] '+(!d.support?.includes(u.id)?'Check applicability · '+esc(u.tags.join(' / ')):'Answer source')+'</p>'+cite(u)).join('')+details('All restriction candidates',Object.entries(d.restrictions).map(([tag,ids])=>'<p>'+esc(tag)+' · '+ids.length+'</p>'+ids.map(id=>'<a href="/api/pdf/'+d.policy+'#page='+id.split(':')[1]+'" target="_blank">'+esc(id)+'</a> ').join('')).join('')))
}
function wording92(text){
 const split='Related restrictions to check (applicability depends on the schedule)'
 const at=text.indexOf('\n\n'+split)
 if(at<0)return '<p>'+esc(text)+'</p>'
 const body=text.slice(at+2+split.length).trim()
 return '<p>'+esc(text.slice(0,at))+'</p><p>Check the schedule, exceptions and linked clauses before relying on this wording.</p>'+
  details(split,'<p style="white-space:pre-line">'+esc(body)+'</p>')
}
function answerHTML(run){
 if(run.documents?.[0]?.pdf){
  const d=run.documents[0],url='/api/uploads/'+d.pdf.id
  return '<p><small>Attached PDF · '+esc(d.pdf.name)+(d.citations.some(u=>u.method==='ocr')?' · OCR read this scan. Check numbers and exclusions on the original page.':'')+(d.pdf.skipped?.length?' · No readable text on pages '+d.pdf.skipped.join(', '):'')+'</small></p><p>'+esc(d.response)+'</p>'+d.citations.map((u,i)=>details('['+(i+1)+'] Page '+u.page+(u.method==='ocr'?' · OCR':''),'<blockquote>'+esc(u.text)+'</blockquote><a target="_blank" rel="noopener" href="'+url+'#page='+u.page+'">Open page '+u.page+' ↗</a>')).join('')
 }
 if(run.error)return '<p role="alert">'+esc(run.error)+'</p>'
 let a=run.documents
 const head=d=>policyLink(d.policy)+'<br><small>'+esc(byId(d.policy).version||byId(d.policy).uin||'Edition on file')+'</small>'
 if(a.length===1)return '<h3>'+head(a[0])+'</h3>'+wording92(a[0].response)+sources(a[0])
 return '<div class="scroll"><table class="compareAnswer"><tr>'+a.map(d=>'<th>'+head(d)+'</th>').join('')+'</tr><tr>'+a.map(d=>'<td>'+esc(d.response)+'</td>').join('')+'</tr></table></div>'+a.map(d=>d.primary?'<small>'+esc(edition(byId(d.policy)))+'</small>'+sources(d):'').join('')
}
function roomEvidence(item){
 if(!item)return ''
 const ref='Page '+item.page+' · Clause '+item.clause+' · '+item.row
 const original='<a href="'+esc(item.sources[0].url)+'" target="_blank" rel="noopener">Open original PDF · page '+item.page+' ↗</a>'
 const preview='<a href="'+esc(item.preview)+'" target="_blank" rel="noopener"><img loading="lazy" src="'+esc(item.preview)+'" alt="'+esc(ref+' · '+item.quote)+'"></a>'
 const conditions=item.sources.slice(2).map(s=>details(esc(s.title+' · page '+s.page),
  '<p>'+esc(s.text)+'</p><a href="'+esc(s.url)+'" target="_blank" rel="noopener">Open page '+s.page+' ↗</a>')).join('')
 return '<div class="roomEvidence">'+original+details('View highlighted table and conditions',
  '<strong>'+esc(ref)+'</strong><blockquote>'+esc(item.quote)+'</blockquote>'+preview+conditions)+'</div>'
}
function visualEvidence(item){
 if(!item?.policy)return ''
 const ref=item.citation
 const pdf=n=>'<a href="/api/pdf/'+encodeURIComponent(item.policy)+'#page='+Number(n)+'" target="_blank" rel="noopener">Page '+Number(n)+' ↗</a>'
 const nearby=(ref?.notes||[]).map(note=>'<p>'+esc(note)+'</p>').join('')
 let content='<strong>'+esc(optionLabel(byId(item.policy)))+'</strong>'
 if(ref){
  const title=ref.row==null?ref.kind.replaceAll('_',' '):'Row '+(ref.row+1)+' · Column '+(ref.col+1)
  const caption='Page '+ref.page+' · '+title+' · '+ref.source
  const preview='<a target="_blank" rel="noopener" href="'+esc(ref.preview)+'"><img loading="lazy" src="'+esc(ref.preview)+'" alt="'+esc(caption)+' highlighted"></a>'
  content+='<div class="visualMeta">'+pdf(ref.page)+'<span>'+esc(title)+'</span></div>'+
   (ref.row!=null?'<a target="_blank" rel="noopener" href="'+esc(ref.preview)+'"><img class="visualStrip" src="'+esc(ref.preview)+'&amp;detail=true" alt="Highlighted table row on page '+ref.page+'"></a>':'')+
   details('View highlighted page', '<small>'+esc(caption)+'</small>'+preview+
    (ref.header?'<strong>'+esc(ref.header)+'</strong>':'')+(ref.body?'<blockquote>'+esc(ref.body)+'</blockquote>':'')+
    (nearby?details('Nearby wording and notes',nearby):''))
 }
 for(const [index,other] of (item.other_regions||[]).entries()){
  content+=details('Additional table '+(index+2)+' · page '+Number(other.page),
   '<a target="_blank" rel="noopener" href="'+esc(other.preview)+'"><img loading="lazy" src="'+esc(other.preview)+'" alt="Additional highlighted table"></a>')
 }
 content+='<small>'+esc(item.method)+' · '+esc(item.reader)+'</small>'
 if(item.pages.length)content+=details('Retrieved pages in rank order','<div class="visualMeta">'+item.pages.map(pdf).join('')+'</div>')
 return '<div class="roomEvidence visualEvidence">'+content+'</div>'
}
function visualConditions(item){
 if(!item?.policy)return ''
 const notes=item.exclusions.map(s=>'<blockquote>'+esc(s.text)+'</blockquote><a target="_blank" rel="noopener" href="/api/pdf/'+encodeURIComponent(item.policy)+'#page='+Number(s.page)+'">Page '+Number(s.page)+' ↗</a>').join('')
 return notes?details('Related exclusions to check · '+item.exclusions.length,notes):
  '<small>No matching exclusion identified. Other conditions may apply.</small>'
}
function automaticAnswer(t){
 if(!t.context.agent)return studioRuns(t)
 return t.runs.map(run=>answerHTML(run)).join('')
}
function agentEvidence(context){
 if(!context.agent)return ''
 return context.agent.map(a=>{
  const matches=a.checks.flatMap(c=>c.exclusions||[])
  const groups=a.history.flatMap(h=>h.restriction_groups||[])
  const byIdRef=new Map(matches.map(r=>[r.id,r]))
  const grouped=groups.filter(g=>byIdRef.has(g.ids[0])).map(g=>
   '<h4>'+esc(g.kind)+' · '+esc(g.clause)+'</h4>'+cite(byIdRef.get(g.ids[0]))+
   (g.ids.length>1?details('Other locations · '+(g.ids.length-1),g.ids.slice(1).map(id=>byIdRef.get(id)).filter(Boolean).map(cite).join('')):''))
  const missed=a.checks.flatMap(c=>c.unresolved||[])
  const method={hybrid:'Hybrid text search',visual:'Visual search',sql:'Table calculation',duration:'Duration calculation',aggregate:'Cross-policy search'}
  const scope=a.screen.length?details('Editions checked · '+a.screen.length,
   a.screen.map(r=>'<p>'+esc(optionLabel(byId(r.policy)))+' · '+esc(r.state)+'</p>').join('')):''
  const sources=a.sources.map(cite).join('')
  const modes={initial:'First pass',rewrite:'Refined search',duration_rule:'Checked duration',linked:'Followed clause links',alternate:'Switched source'}
  const rows=a.history.map((h,i)=>{
   const title=modes[h.mode]||(i?'Retry':'First pass')
   const grade=h.grade?' · '+esc(h.grade)+' · '+Number(h.new_sources)+' new sources':''
   const stop=h.stop&&h.stop!=='continue'?'<br>Stopped · '+esc(h.stop.replaceAll('_',' '))+
    ' · Citation checks passed · '+Number(h.verified_claims||0)+(h.source_fallback?' · Original wording only':''):''
   return '<li><b>'+esc(title)+'</b> · '+esc(h.tool)+grade+' · '+esc(h.action)+'<br>'+
    esc(h.reason)+' · '+Number(h.score).toFixed(2)+' · '+Math.round(h.tool_ms)+' ms'+stop+'</li>'
  }).join('')
  const claims=a.history.flatMap(h=>h.sentence_citations||[])
  const mapped=claims.length?details('Sentence sources · '+claims.length,claims.map(c=>{
   const cell=Number.isInteger(c.row)&&Number.isInteger(c.col)&&c.row>=0&&c.col>=0?
    ' · Row '+(c.row+1)+' · Column '+(c.col+1):''
   const url='/api/pdf/'+encodeURIComponent(c.policy)+'#page='+Number(c.page)
   return '<p><a target="_blank" rel="noopener" href="'+url+'">Page '+Number(c.page)+cell+
    ' ↗</a> · '+esc(c.kind)+' · '+esc(c.id)+'</p><blockquote>'+esc(c.text)+'</blockquote>'
  }).join('')):''
  const checked=a.checks.reduce((n,c)=>n+c.searched,0)
  const audit=a.coverage&&a.history.length?
   '<div class="agentCheck"><b>Exclusion check</b> · '+(checked?checked.toLocaleString()+' passages checked':'Incomplete')+
    (matches.length?(grouped.length?grouped[0]+(grouped.length>1?details('Other clause groups · '+(grouped.length-1),grouped.slice(1).join('')):''):
      details('Related clauses to review · '+matches.length,matches.map(cite).join(''))):
     '<p>I couldn’t verify an applicable exclusion. Check the policy and schedule before relying on this result.</p>')+
    (missed.length?'<p>Unresolved references · '+esc([...new Set(missed)].join(', '))+'</p>':'')+'</div>':''
  return '<section class="agentEvidence">'+scope+sources+mapped+audit+
   (a.history.length?details('How I checked · '+esc(method[a.route]||a.route)+' · '+(a.ms/1000).toFixed(2)+' s',
    '<p>'+esc(a.tools.join(' → '))+'</p><ol>'+rows+'</ol><small>These scores guide retrieval. They do not estimate coverage. Provisional retry and answer thresholds are '+a.thresholds.map(x=>Number(x).toFixed(2)).join(' and ')+'.</small>'):'')+'</section>'
 }).join('')
}
function turnHTML(t,rating){
 const text=t.error||t.context.message
 return '<div class="exchange" data-turn="'+t.id+'"><div class="mine">'+esc(t.question)+'</div><div class="reply"><span class="tag">◈ PolicyLens</span>'+(t.context.agent?'':visualConditions(t.context.visual))+(text?'<p>'+esc(text)+'</p>':'')+roomEvidence(t.context.room)+visualEvidence(t.context.visual)+automaticAnswer(t)+agentEvidence(t.context)+(t.context.choices||[]).map(p=>'<button data-choice="'+p+'">'+esc(optionLabel(byId(p)))+'</button>').join('')+(t.runs.some(r=>r.documents.some(d=>d.primary))?'<small>Check exclusions, limits and your schedule. This is not a coverage decision.</small>':'')+'<div class="tools"><button data-act="copy">Copy</button><button data-act="again">Regenerate</button><button data-act="good">Helpful</button><select aria-label="Negative feedback"><option value="">Not helpful…</option>'+opts(['Not helpful','Incorrect policy','Irrelevant answer','Incorrect conversation context','Incomplete explanation','Missing exclusion','Incorrect citation','Incomplete answer','Other'])+'</select><small>'+esc(rating)+'</small></div></div></div>'
}
async function stream(payload,progress,partial=()=>{}){
 if(job)throw Error('A request is already running.')
 const controller=new AbortController();job=controller
 try{
  let res=await fetch('/api/converse',{method:'POST',body:JSON.stringify(payload),headers:{'Content-Type':'application/json'},signal:controller.signal})
  if(!res.ok)throw Error((await res.json()).detail?.toString()||'Request failed')
  const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf=''
  while(true){
   let {done,value}=await reader.read();if(done)break
   buf+=value
   const lines=buf.split('\n');buf=lines.pop()
   for(const line of lines){
    const e=JSON.parse(line)
    if(e.error)throw Object.assign(Error(e.error),{validation:e.validation})
    if(e.result)return e
    if(e.delta||e.verified_branch){partial(e);continue}
    progress(e.progress,e.method)
   }
  }
  throw Error('Connection interrupted. Try again.')
 }finally{if(job===controller)job=null}
}
// Both entry points use the same live edition list and send visual=true.
function visualOptions(state,filters){
 const indexed=new Set(state.indexed)
 const rows=matching(filterRows(),{...filters,policy:''}).sort((a,b)=>Number(indexed.has(b.policy))-Number(indexed.has(a.policy)))
 return rows.map(r=>'<option value="'+esc(r.policy)+'" '+(filters.policy===r.policy?'selected':'')+'>'+esc((indexed.has(r.policy)?'ColPali · ':'Text + tables · ')+optionLabel(r.row))+'</option>').join('')
}

async function visualLibrary(box,input){
 const panel=document.createElement('section')
 panel.className='visual-library'
 panel.innerHTML='<div><label for="visualEdition">Policy edition</label><small role="status">Checking page index…</small></div>'+
  '<select id="visualEdition" required disabled><option value="">Choose a policy edition</option></select>'
 box.before(panel)
 const select=panel.querySelector('select'),status=panel.querySelector('small')
 try{
  const state=await api('v7/visual/status')
  if(!panel.isConnected)return
  select.insertAdjacentHTML('beforeend',visualOptions(state,scopeFilter))
  status.textContent=fmt(state.indexed.length)+' indexed editions · '+fmt(state.indexed_pages)+' pages'
  if(!state.runtime)status.textContent+=' · Text and tables only'
  if(select.options.length===1){status.textContent='No library editions available.';return}
  select.disabled=false
  select.onchange=()=>{
   scopeFilter=select.value?{policy:select.value}:{}
   input.oninput()
   if(select.value)input.focus()
  }
 }catch{
  status.textContent='Could not load the visual library. Reopen Visual Document RAG to retry.'
 }
}

async function chat(){
 const visualOnly=idx===visualView
 const current=sessionId
 threadData=current?(threadData?.id===current&&!cfg.persist?threadData:await api('chats/'+current).catch(()=>{sessionId='';sessionStorage.removeItem('lastThread');return null})):{title:visualOnly?'Visual Document RAG':'AI Assistant',turns:[],feedback:{}}
 if(!threadData)return startChat()
 if((idx!==1&&!currentArch()&&idx!==visualView)||current!==sessionId)return
 if(current&&threadData.filters)scopeFilter={...threadData.filters}
 const starters=visualOnly?['What room rent percentages appear in the benefits table?','Which waiting periods are listed in the policy?','Where does the policy list treatment exclusions?']:['How long is the waiting period for pre-existing diseases?','Does HDFC ERGO cover ambulance charges?','What if I miss a LIC premium payment?','What is my daily room rent limit?']
 app.innerHTML='<div class="chatbar"><strong id="threadTitle">'+esc(threadData.title)+'</strong><button id="pastChats">History</button><button id="newChat">＋ New chat</button></div><div class="thread" id="conversation" role="log"></div><div id="progress" class="pending" role="status"></div><form class="composer"><small id="scopeNote"></small><div id="pdfNote" aria-live="polite"></div><input type="file" hidden accept=".pdf,application/pdf" id="pdfFile"><textarea id="message" maxlength="800" rows="2" aria-label="Message PolicyLens" placeholder="Ask about a policy, benefit or exclusion…" required></textarea><div class="row"><div class="pdfActions"><button type="button" id="attachPdf" title="Save a PDF on this device">＋ Attach PDF</button><button type="button" id="savedPdf">My PDFs</button><button type="button" id="filterChat">Filters</button><button type="button" id="visualChat" aria-pressed="false">Visual search</button></div><button class="primary" id="send" disabled>Send ↑</button></div></form><div class="helper">'+(cfg.persist?'Saved on this device.':'Temporary conversation.')+' PDFs are saved locally. Remove personal details before uploading.</div>'
 const box=$('#conversation'),input=$('#message'),send=$('#send'),progress=$('#progress')
 box.innerHTML=threadData.turns.map(t=>turnHTML(t,threadData.feedback[t.id])).join('')||'<section class="welcome">'+(visualOnly?'<span class="tag">▧ &nbsp; Visual search</span><h2>Find answers on the page</h2><p>Choose a policy above, then ask about a table, scan or clause. I’ll highlight the matching section and link to the original PDF.</p>':'<span class="tag">◈ &nbsp; PolicyLens</span><h2>What would you like to know?</h2><p>Hello! I’m PolicyLens. I can explain insurance terms, check exclusions and compare policies using the original wording.</p>')+'<div class="suggestions">'+starters.map((s,i)=>'<button data-fill="'+i+'"><span>0'+(i+1)+'</span>'+esc(s)+'</button>').join('')+'</div></section>'
 if(currentArch()){
  const [name,path,limit]=architectures[currentArch()]
  box.insertAdjacentHTML('afterbegin','<div class="pathway">'+name+' · '+path+'<p>'+limit+'</p>'+technical('Historical architecture replay · draft labels',studioData?.replay?.methods?.find(r=>r.method===currentArch())||'No replay loaded')+'</div>')
 }
 const mode=modePanel(box,visualOnly)
 const originalStarters=[...starters]
 let attached=null,uploading=false
 const visualButton=$('#visualChat')
 let visual=false
 function setVisual(on){
  visual=on
  visualButton.hidden=!!attached||!!currentArch()||mode.payload().assistant_mode!=='automatic'
  visualButton.setAttribute('aria-pressed',String(on))
  visualButton.textContent=on?'Visual search ✓':'Visual search'
 }
 setVisual(visualOnly)
 if(visualOnly){
  visualLibrary(box,input)
  input.placeholder='Ask about a table, scan or policy clause…'
  $('.pdfActions').hidden=true
  $('#scopeNote').hidden=true
  $('.helper').textContent='Check highlighted values and exclusions against the original PDF.'
 }else $('.modebar').addEventListener('click',()=>setVisual(false))
 visualButton.onclick=async()=>{
  if(job||uploading||attached)return
  if(visual){setVisual(false);return}
  let state
  try{state=await api('v7/visual/status')}catch{progress.textContent='Could not load the visual catalog.';return}
  if(!box.isConnected||attached||job)return
  const options=visualOptions(state,scopeFilter)
  const dlg=modal('<span class="tag">Visual search</span><h2>Which edition should I read?</h2>'+
   '<p>Search tables, scans and page layouts. I’ll show the matching region in the original wording.</p>'+
   '<label>Policy document<select id="visualEdition" required><option value="">Choose one edition</option>'+options+'</select></label>'+
   '<p><small>'+state.indexed.length+' editions have a full page index. Other editions use text and tables. Clear Filters to see the full library.</small></p>'+
   '<div class="row"><button id="visualCancel">Cancel</button><button class="primary" id="visualUse">Use this edition</button></div>')
  dlg.querySelector('#visualCancel').onclick=()=>dlg.close()
  dlg.querySelector('#visualUse').onclick=async()=>{
   const select=dlg.querySelector('select')
   if(!select.reportValidity())return
   const p=select.value
   const updated=await applyFilters({policy:p})
   if(updated?.validation){progress.textContent=updated.validation.message;return}
   setVisual(true);dlg.close();input.focus()
  }
 }
 const picker=$('#pdfFile'),pdfNote=$('#pdfNote')
 function choosePdf(doc){
  attached=doc
  setVisual(false)
  if(doc){scopeFilter={};threadData.filters={}}
  showFilter()
  $('#filterChat').hidden=!!doc
  pdfNote.innerHTML=doc?'<span>Searching only <b>'+esc(doc.name)+'</b> · '+doc.pages+' pages'+(doc.ocr_pages?.length?' · OCR on '+doc.ocr_pages.length:'')+(doc.skipped?.length?' · '+doc.skipped.length+' unreadable or blank':'')+'</span><button type="button" id="detachPdf">Detach</button>':''
  {
   box.querySelectorAll('[data-fill]').forEach((b,i)=>{
    starters[i]=doc?['Summarize this PDF and explain the main benefits.','What are the exclusions?','What waiting periods are mentioned?','What does this PDF say about room rent?'][i]:originalStarters[i]
    b.lastChild.textContent=starters[i]
   })
  }
  input.placeholder=doc?'Ask a question about this PDF…':'Ask about a policy, benefit or exclusion…'
  if(doc)$('#detachPdf').onclick=()=>{choosePdf(null);input.focus()}
 }
 const last=threadData.turns.at(-1)
 if(last?.input.upload){
  const saved=await api('uploads')
  if(!box.isConnected)return
  choosePdf(saved.find(d=>d.id===last.input.upload)||null)
 }
 $('#attachPdf').onclick=()=>{if(!job&&!uploading)picker.click()}
 picker.onchange=async()=>{
  const file=picker.files[0];picker.value=''
  if(!file||job||uploading)return
  uploading=true;send.disabled=true;progress.textContent='Reading '+file.name+'… Scanned pages use local OCR and can take longer.'
  try{
   const res=await fetch('/api/uploads?name='+encodeURIComponent(file.name),{method:'POST',body:file,headers:{'Content-Type':'application/pdf'}})
   const doc=await res.json()
   if(!res.ok)throw Error(doc.detail||'Unable to read the PDF.')
   if(!box.isConnected)return
   choosePdf(doc);progress.textContent='Saved to My PDFs. Ask a question below.'
   if(!input.value.trim()&&threadData.turns.at(-1)?.context.state?.missing_name)draft('Summarize this PDF and explain the main benefits and exclusions.')
   input.focus()
  }catch(e){progress.textContent=e.message}
  finally{uploading=false;input.oninput?.()}
 }
 $('#savedPdf').onclick=async()=>{
  if(job||uploading)return
  const docs=await api('uploads')
  if(!box.isConnected)return
  const dlg=modal('<h2>My PDFs</h2><p>Saved on this device, separately from the verified library. Choose a document to search.</p>'+docs.map((d,i)=>'<div class="historyrow"><button data-pick="'+i+'">'+esc(d.name)+' · '+d.pages+' pages</button><button data-forget="'+i+'">Remove</button></div>').join('')+(!docs.length?'<p>No PDFs yet. Use Attach PDF in the chat.</p>':'')+'<button id="donePdf">Close</button>')
  dlg.onclick=async e=>{
   const {pick,forget}=e.target.dataset
   if(pick!==undefined){choosePdf(docs[pick]);dlg.close();input.focus()}
   if(e.target.id==='donePdf')dlg.close()
   if(forget!==undefined&&confirm('Remove this PDF and its index? Saved chats will still contain past answers and excerpts.')){
    const doc=docs[forget]
    const r=await fetch('/api/uploads/'+doc.id,{method:'DELETE',headers:{'X-Confirm':'remove-pdf'}})
    if(!r.ok)return alert('Could not remove the PDF.')
    if(attached?.id===doc.id)choosePdf(null)
    e.target.closest('.historyrow').remove()
   }
  }
 }
 const scroll=()=>box.scrollTop=box.scrollHeight
 scroll();showFilter(threadData.filter_issue?.message||'')
 $('#pastChats').onclick=historyModal;$('#newChat').onclick=()=>{if(visualOnly||currentArch()){sessionId='';scopeFilter={};chat()}else startChat()};$('#filterChat').onclick=()=>filters()
 input.oninput=()=>{send.disabled=uploading||input.value.trim().length<2||(visualOnly&&!scopeFilter.policy);input.style.height='auto';input.style.height=input.scrollHeight+'px'}
 function draft(v){input.value=v;input.oninput();input.focus()}
 if(pendingDraft){draft(pendingDraft);pendingDraft=''}
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!send.disabled&&!job)submit()}}
 $('.composer').onsubmit=e=>{e.preventDefault();if(job){job.abort();return}submit()}
 async function submit(regenerate=false,selection={},original=null){
  if(job||uploading)return
  const question=regenerate?threadData.turns.at(-1).question:input.value.trim()
  if(question.length<2)return
  const editionPicker=visualOnly?$('#visualEdition'):null
  if(visualOnly&&!scopeFilter.policy){editionPicker.reportValidity();return}
  if(editionPicker)editionPicker.disabled=true
  box.querySelector('.pick')?.remove()
  $('#draft')?.remove()
  const options=selection
  const payload={insurer:'',category:'',sector:'',product:'',policy:'',...scopeFilter,upload:attached?.id||'',question,thread:sessionId,regenerate,top:cfg.top,...mode.payload(),visual:visual&&!attached&&mode.payload().assistant_mode==="automatic",...original,...options}
  box.querySelector('.welcome')?.remove()
  box.insertAdjacentHTML('beforeend','<div class="exchange" id="draft"><div class="mine">'+esc(question)+'</div></div>');scroll()
  input.value='';input.disabled=true;send.disabled=false;send.textContent='Stop';progress.classList.add('busy')
  try{
   const r=await stream(payload,v=>progress.textContent=v,e=>{
    if(!box.isConnected)return
    if(!$('#draft .reply'))$('#draft').insertAdjacentHTML('beforeend','<div class="reply"></div>')
    if(e.delta)$('#draft .reply').append(document.createTextNode(e.delta))
    if(e.verified_branch)$('#draft .reply').innerHTML=card('Your choice',answerHTML(e.verified_branch))
    scroll()
   })
   if(!box.isConnected)return
   if(r.result.pick){
    progress.textContent=''
    pipelinePicker(box,r.result,payload,changes=>{
     draft(question)
     submit(false,{...selection,...changes},payload)
    })
    scroll();return
   }
   sessionId=r.thread;mode.save()

   threadData.id=sessionId;if(r.result.persisted&&!visualOnly&&!currentArch())sessionStorage.setItem('lastThread',sessionId);threadData.turns.push(r.result)
   if(threadData.turns.length===1&&!visualOnly)$('#threadTitle').textContent=question.slice(0,64)
   $('#draft').outerHTML=turnHTML(r.result,'')
   progress.textContent='';delete scopeFilter.clause;showFilter();scroll()
   // Long answers should open at the question, with details available below.
   const latest=box.querySelector('.exchange:last-child')
   if(r.result.context?.agent && latest?.offsetHeight>box.clientHeight)latest.scrollIntoView({block:'start'})
  }catch(e){
   if(!box.isConnected)return
   $('#draft')?.remove();progress.textContent=e.name==='AbortError'?'Stopped.':e.message;input.value=question
   if(e.validation)setTimeout(()=>filters(e.validation),0)
  }finally{if(editionPicker)editionPicker.disabled=false;progress.classList.remove('busy');send.textContent='Send ↑';input.disabled=false;input.oninput();input.focus()}
 }
 async function rate(el,reason){
  if(!cfg.persist){el.closest('.tools').querySelector('small').textContent='Temporary chat · feedback not saved';return}
  const item=el.closest('.exchange'),note=reason==='Other'?prompt('Optional feedback')||'':''
  await api('chats/'+sessionId+'/feedback/'+item.dataset.turn,{reason,note})
  item.querySelector('.tools small').textContent='Saved · '+reason
 }
 box.onchange=e=>{if(e.target.matches('.tools select')&&e.target.value)rate(e.target,e.target.value)}
 box.onclick=async e=>{
  const el=e.target.closest('button');if(!el||job)return
  const {act,fill,choice}=el.dataset
  if(fill!==undefined)return draft(starters[fill])
  const item=el.closest('.exchange'),t=threadData.turns.find(v=>v.id==item?.dataset.turn)
  if(choice){if(attached){progress.textContent='Detach the PDF before choosing a library policy.';return}scopeFilter={policy:choice};if(visualOnly)$('#visualEdition').value=choice;showFilter();draft(t.context.state?.pending?.question||t.question);submit();return}
  if(!t?.persisted&&t?.persisted===false&&act==='good')return el.textContent='Temporary chat';if(act==='good')return rate(el,'Helpful')
  if(act==='again'){if((!visualOnly||t.input?.policy===scopeFilter.policy)&&t===threadData.turns.at(-1)&&t.input?.assistant_mode===mode.payload().assistant_mode&&t.input?.interactive&&(t.input.solo?t.input.architecture:'')===currentArch())submit(true);else{draft(t.question);submit()}}
  if(act==='copy'){await navigator.clipboard.writeText([t.context.message,...t.runs.flatMap(r=>r.documents.map(d=>d.pdf?d.pdf.name+'\n'+d.response:edition(byId(d.policy))+'\n'+d.response+'\n'+byId(d.policy).source))].join('\n'));el.textContent='Copied'}
 }
}

async function experiment(saved=false){
 $('#experimentPanel').innerHTML='<div class="row"><button id="custom" class="'+(saved?'':'primary')+'">Interactive query</button><button id="saved" class="'+(saved?'primary':'')+'">Saved benchmark questions</button></div><div id="labBody"></div>'
 $('#custom').onclick=()=>experiment();$('#saved').onclick=()=>experiment(true)
 const el=$('#labBody')
 if(saved){
  let cases=await api('benchmarks');if(!el.isConnected)return
  el.innerHTML=card('Search saved questions','<select id="dataset"><option>Paired lab cases</option><option>All draft questions</option></select><div class="row"><input id="match" placeholder="Search ID, product or question"><select id="brand">'+opts(['All insurers',...Object.keys(data.insurers)])+'</select><select id="kind">'+opts(['All types',...new Set(cases.map(c=>c.category))])+'</select></div><div id="pageList"></div><div class="row"><button id="back">Previous</button><small id="numbers"></small><button id="forward">Next</button></div>')+'<div id="savedDetail"></div>'
  let page=0
  function draw(){
   const a=cases.filter(c=>[c.id,c.question,edition(byId(c.policy)),c.version].join(' ').toLowerCase().includes($('#match').value.toLowerCase())&&(!$('#brand').selectedIndex||c.insurer==$('#brand').value)&&(!$('#kind').selectedIndex||c.category==$('#kind').value))
   $('#pageList').innerHTML=a.slice(page*5,page*5+5).map(c=>'<button class="benchrow" data-case="'+c.id+'">'+esc(c.id+' · '+c.question)+'<small>'+esc(optionLabel(byId(c.policy))+' · '+c.category)+'</small></button>').join('')||'No matches'
   $('#back').disabled=!page;$('#forward').disabled=(page+1)*5>=a.length;$('#numbers').textContent='Page '+(page+1)+' · '+a.length+' questions'
  }
  $('#match').oninput=$('#brand').onchange=$('#kind').onchange=()=>{page=0;draw()}
  $('#back').onclick=()=>{page--;draw()};$('#forward').onclick=()=>{page++;draw()};draw()
  $('#pageList').onclick=e=>{const id=e.target.closest('button')?.dataset.case;if(id)detail(cases.find(c=>c.id===id))}
  async function detail(c){
   if($('#dataset').selectedIndex){
    const saved=await api('benchmark-results/'+c.id)
    $('#savedDetail').innerHTML=card(c.id+' · '+c.question,policyLink(c.policy)+'<p>'+esc(c.insurance_category+' · '+c.category+' · '+c.split)+'</p>'+details('Draft reference and expected evidence',esc(c.reference||c.expected)+raw(c.qrels))+(saved.length?table(saved,['method','ndcg10','mrr10','recall5','complete5'])+details('Saved rankings',raw(saved)):'No saved ranking for this guard question.'))
    return
   }
   $('#savedDetail').innerHTML=card(c.id+' · '+c.question,policyLink(c.policy)+'<p>'+esc(c.insurance_category+' · '+c.category+' · '+c.split)+'</p>'+details('Reference and expected evidence',esc(c.reference||c.expected)+raw(c.qrels))+'<div class="row"><select id="method">'+opts(['fixed','overlap','bm25','dense','hybrid','bge','bge5','bge3','graph'],'hybrid')+'</select><button id="run">Run retrieval</button></div>')+'<div id="trace"></div>'
   async function trace(live=false){
    const box=$('#trace'),path='experiment/'+$('#method').value+'/'+c.id
    box.textContent='Loading…'
    const r=await api(path,live?{}:undefined)
    box.innerHTML=card(live?'Live retrieval':'Saved trace · '+c.id,esc(r.response||'')+details('Scores and evidence',raw(r)))
   }
   $('#method').onchange=()=>trace();$('#run').onclick=()=>trace(true);trace()
  }
  $('#dataset').onchange=async e=>{
   cases=await api('benchmarks?full='+Boolean(e.target.selectedIndex))
   $('#kind').innerHTML=opts(['All types',...new Set(cases.map(c=>c.category))])
   $('#brand').selectedIndex=0;$('#match').value='';page=0;draw();detail(cases[0])
  }
  detail(cases[0])
  el.insertAdjacentHTML('beforeend',card('Executed lab notebooks',Array.from({length:data.books},(_,i)=>'<a href="/api/labs/'+(i+1)+'">Lab '+(i+1)+'</a>').join(' · ')+table(data.results.filter(x=>x.split=='test'),['method','ndcg10','mrr10','complete'])+details('Sample and configuration',raw([data.sample,data.config]))+details('Historical ten-policy results',table(data.historical.filter(x=>x.split=='test'),['method','ndcg10','mrr10']))+chartbox('labPlot')))
  chart('labPlot',bars(data.results.filter(x=>x.split=='test'),['ndcg10','mrr10']))
  return
 }
 el.innerHTML=card('Run a question across retrieval methods','<label>Pipeline <select id="pipeline"><option value="validated">Context and relevance checks</option><option value="context">Context rewrite</option><option value="intent">Intent routing only</option><option value="direct">Direct policy retrieval</option></select></label><textarea id="labQ" rows="3" maxlength="800" placeholder="Type your own insurance question"></textarea><p class="row">'+Object.entries(engines).map(([k,v])=>'<label><input type="checkbox" name="engine" value="'+k+'" '+(k==='hybrid'?'checked':'')+'> '+v+'</label>').join('')+'</p>'+details('Optional policy scope',filterFields('lab'))+'<div class="row"><label>Chunking <select id="chunk">'+opts(['structure','fixed','overlap'])+'</select></label><label>Top K <input id="topK" type="number" min="1" max="20" value="6" style="width:75px"></label><label><input type="checkbox" id="extraBge"> Rerank all with BGE</label></div><p class="muted">Naive uses fixed windows. BGE and GraphRAG include reranking. New windows may take longer on first use.</p><button id="execute" class="primary">Run query</button> <small id="state" role="status"></small>')+'<div id="customResults"></div>'
 $('#execute').onclick=async e=>{
  if(job){job.abort();return}
  const button=e.target,state=$('#state'),out=$('#customResults'),question=$('#labQ').value.trim(),methods=[...document.querySelectorAll('[name=engine]:checked')].map(n=>n.value)
  if(!methods.length||question.length<2||!$('#topK').checkValidity()||!+$('#topK').value){state.textContent='Enter a question, choose a method and set Top K from 1 to 20.';return}
  button.textContent='Stop';out.innerHTML=''
  try{
   const response=await stream({question,methods,pipeline:$('#pipeline').value,top:+$('#topK').value,rerank:$('#extraBge').checked,chunking:$('#chunk').value,...readFilters('lab')},(v,m)=>state.textContent=(engines[m]||'')+' '+v)
   const t=response.result
   state.textContent=t.status+' · '+t.ms+' ms'
   out.innerHTML='<p>'+esc(t.error||t.context.message)+'</p><p>Quality metrics · Not available – reference annotation required.</p>'+details('Resolved question and filters',raw(t.context))+details('Execution trace',raw(t))+'<div class="labresult">'+t.runs.map(r=>card(engines[r.method],answerHTML(r)+raw({total_ms:r.ms,stages_ms:r.stages,chunks:r.documents.reduce((n,d)=>n+d.ranking.length,0)})+r.documents.map(d=>details('Ranked chunks · '+edition(byId(d.policy)),raw(d.ranking))).join(''))).join('')+'</div>'
  }catch(err){state.textContent=err.name==='AbortError'?'Stopped':err.message}finally{button.textContent='Run query'}
 }
}
async function activityPanel(i){
 const host=$('#app'),a=await api('activity')
 if(idx!==i)return
 const tilesLive=tiles({'Chats':a.chats,'Chat queries':a.queries,'Mean ms':a.average??'—','Answered':a.statuses.answer||0,'Insufficient':a.statuses.insufficient||0,'Clarifications':a.statuses.clarify||0,'Refusals':a.statuses.refuse||0,'Feedback':Object.values(a.feedback).reduce((s,v)=>s+v,0)})
 if(i===0)host.insertAdjacentHTML('beforeend',card('Local conversations',tilesLive))
 if(i===7||i===8)host.insertAdjacentHTML('afterbegin',card('Unlabelled chat activity',tilesLive+(i===7?'<p>Independent validation pending. Feedback is separate from academic judgments.</p>'+raw(a.feedback):table(a.recent.slice(0,10),['time','ms','status']))))
 if([7,8,9].includes(i)){
  const m=(await api('model')).evaluation
  if(m&&idx===i)host.insertAdjacentHTML('beforeend',card('Conversational evaluation · automatic checks',details('V3 and V4 measured results',raw(m))))
 }
 if(i===9||i===10){
  const list=i===9?a.failures:a.recent
  host.insertAdjacentHTML('afterbegin',card(i===9?'Live issues and clarifications':'Conversation traces',list.map(x=>'<details data-thread="'+x.thread+'" data-id="'+x.id+'"><summary>'+esc(x.status+' · '+x.question+' · '+x.ms+' ms')+'</summary><div></div></details>').join('')||'No entries yet.'))
  if(i===10){
   const filters=['thread','question','mode','retrieval','architecture','models','status','measured']
   const container=document.createElement('div')
   container.className='row'
   container.innerHTML=filters.map(k=>'<label>'+esc(k==='measured'?'Ground truth available':k)+'<input type="search" data-match="'+k+'"></label>').join('')+'<label>Maximum ms<input type="number" id="timeCap" min="0"></label>'
   host.querySelector('article h2').after(container)
   container.oninput=()=>{
    const cap=$('#timeCap').value
    const checks=[...container.querySelectorAll('[data-match]')]
    host.querySelectorAll('[data-thread]').forEach((el,j)=>{
     const item=list[j]
     el.hidden=!!((cap&&item.ms>+cap)||checks.some(f=>!String(item[f.dataset.match]??'').toLowerCase().includes(f.value.toLowerCase())))
    })
   }
  }
  document.querySelectorAll('[data-thread]').forEach(d=>d.ontoggle=async()=>{if(d.open){const chat=await api('chats/'+d.dataset.thread);d.querySelector('div').innerHTML=raw({...chat.turns.find(t=>t.id===d.dataset.id),feedback:chat.feedback[d.dataset.id]})}})
 }
}
