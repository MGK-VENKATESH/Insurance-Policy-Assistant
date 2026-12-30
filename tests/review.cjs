// Read-only browser smoke. Never submit a label in the real research store.
const {chromium}=require('playwright'), fs=require('fs'),assert=require('assert')
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1380,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const snap=fs.readFileSync('data/active','utf8').trim()
  for(const role of ['A','B','Lead']){
   await page.goto((process.env.POLICY_TEST_URL||'http://127.0.0.1:8130')+'/review')
   await page.fill('#key',fs.readFileSync((process.env.POLICY_REVIEW_DIR||'data/v62')+'/'+snap+'/'+role+'.key','utf8').trim())
   await page.click('#enter')
   await page.locator('#finish').waitFor({timeout:7000})
   console.log(role,await page.textContent('#case'),await page.textContent('#total'))
   if(role==='Lead'){
    await page.selectOption('#q','graph')
    await page.waitForSelector('#grading input[type=checkbox]')
    assert.equal(await page.locator('#grading input[type=checkbox]').count(),8)
   }else{
    await page.selectOption('#q','gold')
    await page.waitForSelector('.source')
    assert.equal(await page.locator('#q option').count(),3)
   }
   assert.equal(await page.textContent('#notice'),'')
  }
  await page.goto(process.env.POLICY_TEST_URL||'http://127.0.0.1:8130')
  await page.waitForSelector('#validationChart canvas')
  await page.evaluate(()=>go(7))
  await page.getByText('V6.4 · Retrieval evaluation',{exact:true}).first().waitFor({timeout:7000})
  const content=await page.innerText('body')
  const scores=JSON.parse(fs.readFileSync('docs/v6.4/draft-scores.json','utf8'))
  for(const method of Object.values(scores.results))assert(content.includes(method.ndcg10.toFixed(4)))
  await page.evaluate(()=>go(8))
  await page.getByText('V6.4 · Retrieval latency',{exact:true}).first().waitFor({timeout:7000})
  const load=JSON.parse(fs.readFileSync('docs/v6.4/load.json','utf8'))
  const report=await page.innerText('body')
  assert(report.includes('Distinct editions'))
  assert(report.includes('Current server'))
  const health=await (await page.request.get(new URL('/health',page.url()).href)).json()
  assert.equal(health.version,'6.4.0')
  assert(report.includes(health.library_prepared?'Library prepared at startup':'Library loaded on demand'))
  for(const mode of ['hybrid_miss','bge_miss','hybrid_repeat','bge_repeat']){
   assert(report.includes(String(load.current[mode].p99_ms)))
  }
  await page.setViewportSize({width:390,height:842})
  await page.waitForTimeout(450)
  const overflow=await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth,
    [...document.querySelectorAll('main *')].filter(el=>!el.closest('.scroll')&&el.getBoundingClientRect().right>innerWidth+1)
    .slice(0,10).map(el=>[el.tagName,el.id,el.className,Math.round(el.getBoundingClientRect().right)])])
  assert(overflow[0]<=overflow[1]+1,JSON.stringify(overflow))
  console.log('Verified V6.4 retrieval scorecard and mobile width')
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
