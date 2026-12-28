// Run with an isolated empty POLICY_DB on 8134.
const {chromium}=require('playwright'),assert=require('node:assert')
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
 const p=await b.newPage({viewport:{width:390,height:844}})
 p.on('pageerror',e=>console.log('Error',e.message))
 p.setDefaultTimeout(75000)
 await p.goto('http://127.0.0.1:8134')
 const ask=async q=>{
   const n=await p.locator('.reply').count()
   await p.fill('#message',q);await p.press('#message','Enter')
   const t=await p.locator('.reply').nth(n).innerText()
   console.log(t.slice(0,450));return t
 }
 await ask('hi')
 const q='i need to know about the aditya birla group insurence policys'
 assert.match(await ask(q),/Aditya Birla group insurance/i)
 assert.match(await ask(q),/still need/i)
 await p.setInputFiles('#pdfFile','.runtime/ocr-policy.pdf')
 await p.waitForSelector('#detachPdf')
 assert.match(await ask('What is the dental waiting period?'),/73 days/)
 assert.match(await ask('What about exclusions?'),/cosmetic/i)
 await p.locator('.reply').last().getByText('[1] Page 3 · OCR',{exact:true}).click()
 assert.match(await p.locator('.reply').last().locator('blockquote').first().innerText(),/cosmetic/i)
 await p.reload();await p.waitForSelector('#detachPdf')
 assert.match(await ask('Is veterinary care included?'),/couldn’t find/)
 await p.click('#detachPdf');await p.click('#newChat')
 await p.click('#savedPdf');await p.locator('[data-pick]').first().click()
 assert.match(await ask('What is the dental waiting period?'),/73 days/)
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 console.log('PASS')
 }finally{await b.close()}
})()
