// Isolated V9 preview with a public question and no reviewer actions.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
;(async()=>{
  assert(process.env.POLICY_PORT==='8196' && process.env.POLICY_DB && process.env.POLICY_REVIEW_DIR)
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try {
    const errors=[]
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    page.on('pageerror',e=>errors.push(e.message))
    await page.goto('http://127.0.0.1:8196/')
    await page.waitForSelector('#providersChart canvas')
    assert.match(await page.locator('#badge').innerText(),/V9\.2/)
    const api=await page.request.get('http://127.0.0.1:8196/api/observability?traffic=synthetic')
    const {metrics}=await api.json()
    assert(metrics.n>0)
    const view=page.locator('#monitor82')
    for(const i of [7,8,10]){
      await page.evaluate(n=>go(n),i)
      await view.getByText(/No live requests/).waitFor({timeout:15000})
      await view.locator('select').selectOption('synthetic')
      await view.locator('.summary').waitFor()
      const body=await view.innerText()
      assert(body.includes(String(metrics.n)))
      if(i===7){
        assert(body.includes(metrics.probe_pass+' / '+metrics.n))
        await page.locator('#evaluation81').waitFor()
        await page.locator('#release91').getByText('Citations located',{exact:true}).waitFor()
        await page.locator('#release92').getByText('Mixed traffic',{exact:true}).waitFor()
        const card=page.locator('#correction9')
        await card.getByText('Action gains',{exact:true}).waitFor()
        assert.match(await card.innerText(),/paired hallucination test/)
        await card.locator('summary').click()
        assert.match(await card.innerText(),/T13-08/)
        assert.match(body,/answers recovered/)
        await page.locator('#release92').evaluate(el=>el.closest('article').scrollIntoView({block:'start'}))
        await page.screenshot({path:'.runtime/v92/evaluation.png'})
      }
      if(i===8){
        assert.match(body,/colpali/)
        await view.evaluate(el=>el.closest('article').scrollIntoView({block:'start'}))
        await page.screenshot({path:'.runtime/v92/dashboard.png'})
      }
      if(i===10){
        await view.locator('summary').first().click()
        assert.match(await view.innerText(),/route.input/)
      }
      await page.setViewportSize({width:390,height:844})
      await page.evaluate(()=>document.body.classList.add('dark'))
      assert(await view.evaluate(el=>el.getBoundingClientRect().right<=innerWidth && el.scrollWidth<=el.clientWidth+1))
      if(i===7){
        const panel=page.locator('#release92')
        await panel.evaluate(el=>el.closest('article').scrollIntoView({block:'start'}))
        assert(await panel.evaluate(el=>el.getBoundingClientRect().right<=innerWidth && el.scrollWidth<=el.clientWidth+1))
        assert(await panel.locator('.scroll').evaluateAll(rows=>rows.length>=3 && rows.every(el=>el.scrollWidth<=el.clientWidth+1)))
        await page.screenshot({path:'.runtime/v92/mobile.png'})
      }
      await page.setViewportSize({width:1440,height:1000})
      await page.evaluate(()=>document.body.classList.remove('dark'))
    }
    await page.evaluate(()=>go(1))
    await page.click('#newChat')
    const policy='06ce9d2853da81'
    const question='What waiting period and portability exception apply to pre-existing diseases?'
    await page.evaluate(p=>{scopeFilter={policy:p}},policy)
    await page.fill('#message',question)
    await page.click('#send')
    const evidence=page.locator('.agentEvidence').last()
    await evidence.getByText(/How I checked/).click({timeout:90000})
    await evidence.getByText(/Sentence sources/).click()
    assert((await evidence.locator('blockquote').count())>0)
    assert.match(await evidence.innerText(),/Followed clause links/)
    assert.match(await evidence.innerText(),/Citation checks passed/)
    await page.screenshot({path:'.runtime/v92/automatic.png'})
    assert.deepEqual(errors,[])
    console.log('All three monitor views passed, including empty live traffic, synthetic data and mobile layout.')
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
