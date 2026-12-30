// Check the real workspace read-only. Only a separate disposable server can run write tests.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const snap=fs.readFileSync('data/active','utf8').trim()
const version=JSON.parse(fs.readFileSync('config/v65.json','utf8')).version.split('.').slice(0,2).join('.')
const sandbox=process.env.REVIEW_TEST_DIR
const origin=sandbox?'http://127.0.0.1:8167':'http://127.0.0.1:8130'
if(sandbox)assert.match(sandbox,/^\.runtime\/v63\/scratch\.[a-zA-Z0-9]+$/)
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1390,height:945}})
  page.setDefaultTimeout(6000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  if(!sandbox)page.on('request',r=>{if(!['GET','HEAD'].includes(r.method()))errors.push(r.method())})
  async function login(role){
   await page.goto(origin+'/review')
   await page.fill('#key',fs.readFileSync((sandbox||'data/v62')+'/'+snap+'/'+role+'.key','utf8').trim())
   await page.click('#enter')
   await page.locator('#finish').waitFor()
   assert.equal(await page.textContent('#identity'),'V'+version+' · '+role+' · '+snap)
  }
  await login('A')
  assert.equal(await page.inputValue('#q'),'gold')
  const all=await page.locator('#steps option').evaluateAll(nodes=>nodes.map(n=>n.value))
  assert.equal(all.length,30)
  for(const id of all){
   await page.selectOption('#steps',id)
   await page.waitForFunction(key=>document.getElementById('case').textContent.endsWith(key)&&
     !document.getElementById('workspace').inert,id)
   assert.equal(await page.textContent('#notice'),'')
   assert.equal(await page.locator('#material pre').count(),0)
  }
  await page.selectOption('#steps','T13-01')
  await page.waitForSelector('#grading .source')
  await page.getByText('Page 10 ↗',{exact:true}).first().click()
  assert.match(await page.getAttribute('#pdf','href'),/#page=10$/)
  await page.setViewportSize({width:390,height:850})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.setViewportSize({width:1390,height:945})
  if(sandbox){
   await page.fill('#notes','Test only. Private incomplete draft.')
   await page.click('#saveDraft')
   await page.getByText(/Draft saved on this Mac/).waitFor()
   await login('B')
   assert.equal(await page.inputValue('#notes'),'')
   await login('A')
   assert.match(await page.inputValue('#notes'),/incomplete draft/)
   await page.locator('#grading select').first().selectOption('no')
   for(const sel of await page.locator('.source select').all())await sel.selectOption('0')
   await page.check('#checkedPdf')
   page.once('dialog',d=>d.accept())
   await page.click('#finish')
   await page.getByText('1 of 30',{exact:true}).waitFor()
   await page.getByText(/30 regression cases \/ T13-02/).waitFor()
   await page.selectOption('#steps','T13-01')
   await page.getByText('Sealed · read only').waitFor()
   assert(await page.isDisabled('#finish'))
  }
  assert.deepEqual(errors,[])
  console.log('30 cases, initial queue, PDF links, mobile width verified.',sandbox?'Disposable draft and seal passed.':'Read-only mode.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
