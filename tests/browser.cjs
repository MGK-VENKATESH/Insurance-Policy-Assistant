const {chromium}=require('playwright'),assert=require('node:assert')
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
 const p=await b.newPage({viewport:{width:1390,height:870}})
 p.setDefaultTimeout(45000)
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.goto('http://127.0.0.1:8131')
 await p.waitForSelector('#validationChart canvas')
 for(let i=0;i<12;i++){
 if(i>=5&&i<=10&&!await p.locator('nav [data-group="3"]').evaluate(n=>n.open))await p.click('nav [data-group="3"] summary');await p.locator('[data-view="'+i+'"]').click()
 await p.waitForFunction(()=>document.querySelector('#app').innerText!=='Loading…')
 await p.waitForTimeout(250)
 console.log(i,await p.locator('h1').innerText())
 if(i===0)await p.screenshot({path:'docs/v4/dashboard.png'})
 if(i===1){
 await p.fill('#message','What does Star Health say about PED waiting periods?')
 await p.click('#send')
 await p.waitForSelector('.reply details summary')
 await p.locator('.reply details summary').first().click()
 await p.waitForSelector('.reply blockquote')
 }
 if(i===4){
 await p.locator('form button').click()
 await p.waitForSelector('#reply blockquote')
 assert.equal(await p.locator('#reply article').count(),i===4?2:1)
 if(i===1)await p.screenshot({path:'docs/assistant.png'})
 }
 if(i===2){await p.locator('input').fill('senior');await p.waitForSelector('#list article')}
 if(i===3){await p.locator('input').fill('injury');await p.waitForSelector('blockquote')}
 if(i===5){await p.click('#saved');await p.waitForSelector('#trace article');await p.locator('#run').click();await p.getByText('Live retrieval',{exact:true}).waitFor()}
 if([6,7,8].includes(i))await p.waitForSelector('canvas')
 if(i===11){await p.locator('article button').click();await p.getByText('Preferences saved.').waitFor()}
 assert.equal(await p.locator('#notice').innerText(),i===11?'Preferences saved.':'')
 }
 await p.setViewportSize({width:390,height:840})
 await p.locator('#menu').click();await p.locator('[data-view="0"]').click()
 await p.waitForSelector('canvas')
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert.deepEqual(errors,[])
 console.log('PASS')
 }finally{await b.close()}
})()
