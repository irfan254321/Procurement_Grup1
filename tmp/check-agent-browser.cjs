const {chromium}=require('./browser-check/node_modules/playwright-core');
const path=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:900},reducedMotion:'reduce'});
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  await page.goto('http://127.0.0.1:8081/',{waitUntil:'networkidle'});
  await page.waitForFunction(()=>typeof world!=='undefined'&&world&&typeof models!=='undefined'&&models);
  const keys=await page.evaluate(()=>[...Object.keys(offices),...Object.keys(vendors),...Object.keys(carriers)]);
  const results=[];
  for(const key of keys){
   await page.evaluate(key=>openInterior(key),key);
   await page.waitForSelector('#floor-drawing [data-person]');
   await page.waitForFunction(()=>!room3DLoading||!!room3D);
   const people=await page.evaluate(()=>roomRoster.filter(person=>!person.id.startsWith('customer-')).map(person=>({id:person.id,job:person.job})));
   for(const person of people){
    const label=page.locator('#floor-drawing [data-person="'+person.id+'"]');
    if(!await label.isVisible())continue;
    const started=Date.now();await label.click();
    await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
    assert.equal(await page.locator('#agent-task-title').innerText(),person.job);
    assert.equal(await page.locator('#agent-task-content li').count(),3);
    results.push({key,agent:person.job,ms:Date.now()-started});
    await page.locator('#agent-task-close').click();
   }
  }
  await page.evaluate(()=>openInterior('finance'));
  const label=page.locator('#floor-drawing [data-person="staff-1"]');
  await label.scrollIntoViewIfNeeded();
  await page.evaluate(()=>window.pinBefore=document.querySelector('#floor-drawing [data-person="staff-1"]'));
  const box=await label.boundingBox();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();
  await page.evaluate(()=>{sceneSignature='';renderInterior();});
  assert.equal(await page.evaluate(()=>window.pinBefore===document.querySelector('#floor-drawing [data-person="staff-1"]')),true);
  await page.mouse.up();await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
  assert.equal(await page.locator('#agent-task-title').innerText(),'Agent Anggaran');
  await page.screenshot({path:path.join(__dirname,'agent-video/finance-fixed.png')});
  await page.locator('#agent-task-close').click();
  await page.setViewportSize({width:390,height:844});
  await page.locator('#floor-drawing [data-person="staff-2"]').click();
  await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
  assert.equal(await page.locator('#agent-task-title').innerText(),'Agent Pembayaran');
  await page.screenshot({path:path.join(__dirname,'agent-video/finance-mobile.png')});
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({webgl:await page.evaluate(()=>!!room3D),results,errors},null,2));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
