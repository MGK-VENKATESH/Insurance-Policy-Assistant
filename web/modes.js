// Mode is a conversation preference. Each send also records the effective settings.
function modePanel(box,visualOnly=false){
 const locked=currentArch()
 const last=threadData.turns.at(-1)?.input||{}
 const key=()=> 'v6:'+sessionId+':'+locked
 const stored=sessionId?JSON.parse(sessionStorage.getItem(key())||'{}'):{}
 let mode=visualOnly?'automatic':locked?'manual':stored.mode||last.assistant_mode||'automatic'
 const fields=['retrieval','architecture','split','size','overlap','threshold','top','depth','fusion_k','traversal','graph_weight','graph_mode','llm','temperature','budget','output_limit']
 const remembered=last.assistant_mode==='manual'?Object.fromEntries(fields.filter(k=>last[k]!=null).map(k=>[k,last[k]])):{}
 let manual={retrieval:'hybrid',architecture:'naive',split:'structure',size:256,overlap:32,threshold:.45,top:cfg.top,depth:20,fusion_k:20,traversal:2,graph_weight:1,graph_mode:'local',llm:cfg.model,temperature:cfg.temperature,budget:cfg.context_size,output_limit:cfg.max_tokens,...remembered,...stored.manual}
 if(locked)manual.architecture=locked
 const panel=document.createElement('section')
 panel.className='modebar'
 if(!visualOnly)box.before(panel)
 function save(){if(sessionId)sessionStorage.setItem(key(),JSON.stringify({mode,manual}))}
 function render(){
  const labels={automatic:'Automatic',comparison:'Comparison',manual:'Manual'}
  panel.innerHTML=(locked?'<b>'+esc(architectures[locked][0])+'</b>':Object.entries(labels).map(([k,label])=>'<button data-mode="'+k+'" aria-pressed="'+(mode===k)+'">'+label+'</button>').join(''))+
  (mode==='manual'?'<button id="configure">Configure · '+esc(manual.retrieval)+' / '+esc(manual.architecture)+'</button>':
    '<small>'+(mode==='automatic'?'Ask about a clause, table or benefit. I’ll check the sources and flag exclusions.':'Choose a search method, inspect passages and compare two answers.')+'</small>')
 }
 panel.onclick=async e=>{
  if(job)return
  if(e.target.dataset.mode){
   mode=e.target.dataset.mode
   const pending=box.querySelector('#draft')
   if(pending){$('#message').value=pending.innerText;$('#message').oninput();pending.remove()}
   box.querySelector('.pick')?.remove()
   save();render()
  }else if(e.target.id==='configure'){
   const service=await api('model')
   const draft={...manual}
   const dlg=modal('<h2>Configure one pipeline</h2><form id="controls"></form>')
   const form=dlg.querySelector('form')
   function fill(){
    const arch=draft.architecture,graph=!['advanced','naive','modular'].includes(arch)
    function select(k,title,values){
     return '<label>'+title+'<select name="'+k+'">'+Object.entries(values).map(([v,label])=>'<option value="'+esc(v)+'" '+(v===draft[k]?'selected':'')+'>'+esc(label)+'</option>').join('')+'</select></label>'
    }
    const num=(k,title,min,max,step=1)=>'<label>'+title+'<input name="'+k+'" type="number" required min="'+min+'" max="'+max+'" step="'+step+'" value="'+draft[k]+'"></label>'
    const models=Object.fromEntries(Object.keys(service.models||{}).map(k=>[k,k]))
    if(!models[draft.llm])models[draft.llm]=draft.llm+' · unavailable'
    form.innerHTML='<div class="params">'+
      (locked?'<b>'+esc(architectures[arch][0])+'</b>':select('architecture','Architecture',Object.fromEntries(archIds.map(id=>[id,architectures[id][0]]))))+
      select('retrieval','Retrieval',methodNames)+
      select('split','Chunking',{structure:'Clause-aware',fixed:'Fixed words',overlap:'Overlapping windows',sentence:'Sentences',semantic:'Semantic'})+
      (['fixed','overlap'].includes(draft.split)?num('size','Words per window',32,512):'')+
      (draft.split==='overlap'?num('overlap','Overlap in words',0,256):'')+
      (draft.split==='semantic'?num('threshold','Merge similarity',0,1,.01):'')+
      num('top','Top K',1,20)+num('depth','Candidates',1,40)+
      (draft.retrieval==='hybrid'||graph?num('fusion_k','RRF constant',1,200):'')+
      (graph?num('graph_weight','Graph rank weight',.1,5,.1):'')+
      (arch==='property'?num('traversal','Traversal depth',1,3):'')+
      (arch==='microsoft'?select('graph_mode','Community mode',{local:'Local',global:'Global'}):'')+
      (locked?'<small>Reranker · '+(arch==='advanced'?'BGE':'None')+'</small>':select('reranker','Reranker · paired architecture',arch==='advanced'?{bge:'BGE · Advanced',none:'None · Naive'}:arch==='naive'?{none:'None · Naive',bge:'BGE · Advanced'}:{none:'None'}))+
      select('llm','Local model',models)+num('temperature','Temperature',0,.5,.01)+num('budget','Context tokens',2048,4096)+num('output_limit','Output tokens',96,512)+'</div>'+
      '<p>'+esc(architectures[arch][1])+'</p><small>'+esc(architectures[arch][2])+'</small>'+
      (draft.retrieval!=='bm25'||draft.split==='semantic'||['light','microsoft'].includes(arch)?'<p>MiniLM-L6-v2 · local normalized embeddings · batch 8 · '+(service.encoder_available?'cache present':'cache unconfirmed')+'</p>':'')+
      '<p role="alert"></p><button class="primary">Apply configuration</button> <button type="button" id="back">Cancel</button>'
    $('#back').onclick=()=>dlg.close()
   }
   form.oninput=e=>{
    const el=e.target
    if(el.name==='reranker')draft.architecture=el.value==='bge'?'advanced':'naive'
    else draft[el.name]=el.type==='number'?Number(el.value):el.value
    if(el.tagName==='SELECT')fill()
   }
   form.onsubmit=e=>{
    e.preventDefault()
    const issue=draft.top>draft.depth?'Increase candidates to at least Top K.':
     draft.split==='overlap'&&draft.overlap>=draft.size?'Overlap must be smaller than the window.':
     draft.architecture==='neo'&&draft.retrieval==='bm25'?'Neo4j needs Dense or Hybrid. Select a compatible method.':
     !service.models[draft.llm]?'Start Ollama with the selected model.':''
    if(issue){form.querySelector('[role=alert]').textContent=issue;return}
    manual=draft;save();render();dlg.close()
   }
   fill()
  }
 }
 render()
 return {save,payload(){
   const payload={assistant_mode:mode,interactive:true,solo:!!locked,llm:cfg.model,budget:cfg.context_size,temperature:cfg.temperature,output_limit:cfg.max_tokens}
   if(mode==='manual')Object.assign(payload,manual,{reranker:manual.architecture==='advanced'?'bge':'none',graph_mode:manual.architecture==='microsoft'?manual.graph_mode:'local'})
   return payload
 }}
}
