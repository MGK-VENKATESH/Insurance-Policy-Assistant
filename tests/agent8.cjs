// Run only against an isolated local workspace with disposable storage.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
;(async()=>{
  const url=process.env.POLICY_TEST_URL
  assert(url && url==='http://127.0.0.1:8180' && process.env.POLICY_REVIEW_DIR && process.env.POLICY_DB)
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    const page=await browser.newPage({viewport:{width:1440,height:940}})
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    await page.goto(url)
    await page.waitForSelector('#providersChart canvas')
    assert.match(await page.locator('#badge').innerText(),/V9\.2/)
    await page.evaluate(()=>go(1))
    await page.click('#newChat')
    const question='What waiting period applies to pre-existing diseases?'
    const policy='06ce9d2853da81'
    await page.evaluate(p=>{scopeFilter={policy:p}},policy)
    await page.fill('#message',question)
    await page.click('#send')
    await page.waitForSelector('.agentCheck',{timeout:90000})
    const evidence=page.locator('.agentEvidence').last()
    assert.match(await evidence.innerText(),/Hybrid text search/)
    await evidence.getByText(/How I checked/).click()
    assert.match(await evidence.innerText(),/exclusions/)
    const api=await page.request.post(url+'/ask',{data:{policy,question}})
    assert.equal(api.status(),200)
    const result=await api.json()
    assert.equal(result.status,'answer')
    assert((await page.locator('.reply').last().innerText()).includes(result.primary[0].text.slice(0,35)))
    await page.screenshot({path:'.runtime/v8/automatic.png'})
    await page.reload()
    await page.waitForSelector('#providersChart canvas')
    await page.evaluate(()=>go(7))
    await page.getByText('V8.0 · Routing and evidence checks').first().waitFor()
    await page.screenshot({path:'.runtime/v8/evaluation.png'})
    await page.setViewportSize({width:390,height:844})
    // Responsive charts resize asynchronously when Chrome changes the viewport.
    await page.waitForFunction(()=>document.documentElement.scrollWidth<=innerWidth+1,null,{timeout:3000})
    assert(await page.getByText(/Regression · \d+ \/ 30 action and evidence/).first().isVisible())
    assert.deepEqual(errors,[])
    console.log('V8 dashboard, evidence details, API equivalence, reload and mobile width passed')
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
