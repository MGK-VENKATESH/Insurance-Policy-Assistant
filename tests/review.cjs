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
   await page.goto('http://127.0.0.1:8130/review')
   await page.fill('#key',fs.readFileSync('data/v6/'+snap+'/'+role+'.key','utf8').trim())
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
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
