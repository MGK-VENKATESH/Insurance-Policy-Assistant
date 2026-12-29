// Search narrows a menu, never the value sent to the backend.
const filterKeys=['insurer','sector','category','product','policy']
const filterLabels=['Provider','Sector','Category','Product','Edition']
const anyLabels=['All providers','All sectors','All categories','All compatible policies','Automatic matching']
function filterRows(){
 return data.policies.filter(r=>r.indexed&&r.active!==false&&r.product_id).map(r=>({
  insurer:r.insurer_id,sector:r.sector,category:r.category,product:r.product_id,policy:r.id,row:r
 }))
}
function fieldText(r,key){
 if(key==='insurer')return r.row.insurer
 if(key==='product')return r.row.product_label
 if(key==='policy')return optionLabel(r.row)
 return r[key]
}
function matching(rows,f){return rows.filter(r=>filterKeys.every(k=>!f[k]||f[k]===r[k]))}
async function applyFilters(values){
 const result=await api('filters',{...values,thread:cfg.persist?sessionId:''})
 if(!result.validation){
  scopeFilter=result.filters
  threadData.filters=scopeFilter
  showFilter('Filters updated · '+result.count+' matching documents')
  const box=$('#conversation')
  if(box.querySelector('.pick')){
   $('#message').value=box.querySelector('#draft .mine').textContent
   $('#message').oninput()
   box.querySelector('.pick').remove()
   box.querySelector('#draft').remove()
  }
 }
 return result
}
function filters(problem){
 if(job)return
 const rows=filterRows()
 let f={...scopeFilter}
 delete f.clause
 const dlg=modal('<h2>Filter this conversation</h2><p>Leave fields open for automatic matching. Search to narrow a list, then choose a value.</p>'+
 '<div class="filters">'+filterKeys.map((k,i)=>'<div><label for="scope'+k+'">'+filterLabels[i]+'</label>'+
 (['insurer','category','product','policy'].includes(k)?'<input type="search" id="find'+k+'" aria-label="Search '+k+'" placeholder="Search '+k+'">':'')+
 '<select id="scope'+k+'"></select></div>').join('')+'</div><p id="matches"></p><p role="alert" id="filterWarning"></p><div class="row"><button id="clear">Clear all</button><button id="cancel">Cancel</button><button id="apply" class="primary">Apply</button></div>')
 function render(msg='',errors=[]){
  const parent={}
  for(const [i,k] of filterKeys.entries()){
   const menu=$('#scope'+k),term=$('#find'+k)?.value.trim().toLowerCase()
   const choices=new Map()
   for(const r of matching(rows,parent)){
    const text=fieldText(r,k)
    if(!term||r[k]===f[k]||[text,r[k],...r.row.aliases].join(' ').toLowerCase().includes(term))choices.set(r[k],text)
   }
   menu.innerHTML='<option value="">'+anyLabels[i]+'</option>'+[...choices].sort((a,b)=>a[1].localeCompare(b[1])).map(([id,text])=>'<option value="'+esc(id)+'">'+esc(text)+'</option>').join('')
   menu.value=f[k]||''
   menu.setAttribute('aria-invalid',String(errors.includes(k)))
   if(f[k])parent[k]=f[k]
  }
  const matches=matching(rows,f)
  const summary=filterKeys.filter(k=>f[k]).map(k=>$('#scope'+k).selectedOptions[0]?.textContent).join(' · ')
  $('#matches').textContent=matches.length+' matching documents · '+(summary||'Automatic matching')
  $('#filterWarning').textContent=msg||(!matches.length?'No compatible documents. Clear a filter to continue.':'')
  $('#apply').disabled=!matches.length||!!errors.length
 }
 for(const [i,k] of filterKeys.entries()){
  const search=$('#find'+k)
  if(search)search.oninput=()=>render()
  $('#scope'+k).onchange=e=>{
   const value=e.target.value
   if(value)f[k]=value
   else delete f[k]
   const cleared=[]
   if(f.other){delete f.other;cleared.push('comparison')}
   for(const [j,child] of filterKeys.entries()){
    if(j<=i)continue
    const field=$('#find'+child)
    if(field)field.value=''
    if(f[child]&&!matching(rows,Object.fromEntries(filterKeys.slice(0,j+1).map(a=>[a,f[a]]))).length){
     delete f[child];cleared.push(filterLabels[j])
    }
   }
   const pool=matching(rows,f)
   if(value&&(k==='product'||k==='policy')&&pool.length){
    for(const parent of filterKeys.slice(0,i))f[parent]=pool[0][parent]
    if(pool.length===1)f.policy=pool[0].policy
   }
   render(cleared.length?'Cleared incompatible fields · '+cleared.join(', ')+'. Review before applying.':'')
  }
 }
 $('#clear').onclick=()=>{f={};dlg.querySelectorAll('input').forEach(el=>el.value='');render('Apply to confirm clearing all filters.')}
 $('#cancel').onclick=()=>dlg.close()
 $('#apply').onclick=async()=>{
  $('#apply').disabled=true
  try{
   const result=await applyFilters(f)
   if(result.validation)render(result.validation.message,result.validation.fields)
   else dlg.close()
  }catch(e){render(e.message)}
 }
 render(problem?.message,problem?.fields)
}
function showFilter(msg=''){
 const rows=filterRows()
 const keys=[...filterKeys,'other','clause'].filter(k=>scopeFilter[k])
 $('#filterChat').textContent=keys.length?'Filters •':'Filters'
 const host=$('#scopeNote')
 host.innerHTML=keys.map(k=>{
  const r=rows.find(row=>row[k]===scopeFilter[k])
  const label=r?fieldText(r,k):k==='other'&&byId(scopeFilter[k])?optionLabel(byId(scopeFilter[k])):'Selected clause'
  return '<button type="button" data-clear-filter="'+k+'" aria-label="Remove '+k+'">'+esc(label)+' ×</button>'
 }).join('')+'<span role="status">'+esc(msg)+'</span>'
 host.onclick=async e=>{
  const k=e.target.dataset.clearFilter
  if(!k||job)return
  const next={...scopeFilter}
  delete next[k]
  if(k==='policy'){delete next.other;delete next.clause}
  const result=await applyFilters(next)
  if(result.validation)filters(result.validation)
 }
}
