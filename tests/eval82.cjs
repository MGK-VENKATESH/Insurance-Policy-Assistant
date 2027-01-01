// Read only the isolated preview. No chat submissions or reviewer actions.
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
;(async()=>{
  assert(process.env.POLICY_PORT==='8182' && process.env.POLICY_DB && process.env.POLICY_REVIEW_DIR)
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try {
    const errors=[]
    const page=await browser.newPage({viewport:{width:1440,height:1000}})
    page.on('pageerror',e=>errors.push(e.message))
    await page.goto('http://127.0.0.1:8182/')
    await page.waitForSelector('#providersChart canvas')
    assert.match(await page.locator('#badge').innerText(),/V9\.0/)
    const api=await page.request.get('http://127.0.0.1:8182/api/observability?traffic=synthetic')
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
      }
      if(i===8){
        assert.match(body,/colpali/)
        await view.evaluate(el=>el.closest('article').scrollIntoView({block:'start'}))
        await page.screenshot({path:'.runtime/v82/dashboard.png'})
      }
      if(i===10){
        await view.locator('summary').first().click()
        assert.match(await view.innerText(),/route.input/)
      }
      await page.setViewportSize({width:390,height:844})
      await page.evaluate(()=>document.body.classList.add('dark'))
      assert(await view.evaluate(el=>el.getBoundingClientRect().right<=innerWidth && el.scrollWidth<=el.clientWidth+1))
      if(i===7){
        await view.evaluate(el=>el.closest('article').scrollIntoView({block:'start'}))
        await page.screenshot({path:'.runtime/v82/mobile.png'})
      }
      await page.setViewportSize({width:1440,height:1000})
      await page.evaluate(()=>document.body.classList.remove('dark'))
    }
    assert.deepEqual(errors,[])
    console.log('All three monitor views passed, including empty live traffic, synthetic data and mobile layout.')
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
