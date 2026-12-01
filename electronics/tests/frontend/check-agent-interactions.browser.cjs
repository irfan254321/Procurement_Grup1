// Read-only browser regression. Requires playwright-core and a running local server.
// Optional: PLAYWRIGHT_MODULE, BROWSER_EXECUTABLE and BIZ_TEST_URL.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE??'playwright-core');
const assert=require('node:assert/strict');

async function checkRooms(browser,webgl){
  const page=await browser.newPage({viewport:{width:1280,height:900}});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  if(!webgl)await page.addInitScript(()=>{window.WebGL2RenderingContext=undefined;});
  await page.goto(process.env.BIZ_TEST_URL??'http://127.0.0.1:8081/',{waitUntil:'networkidle'});
  await page.waitForFunction(()=>typeof world!=='undefined'&&world&&typeof models!=='undefined'&&models);
  await page.evaluate(async()=>{
    playing=false;clearTimeout(timer);if(activePoll)await activePoll;clearTimeout(timer);
    if(world.calendar)world.calendar.minute=720;
  });
  const keys=await page.evaluate(()=>[...Object.keys(offices),...Object.keys(vendors),...Object.keys(carriers)]);
  let count=0;
  for(const key of keys){
    await page.evaluate(key=>openInterior(key),key);
    await page.waitForSelector('#floor-drawing [data-person]');
    if(webgl)await page.waitForFunction(()=>!!room3D);
    const people=await page.evaluate(()=>roomRoster.filter(person=>!person.id.startsWith('customer-')).map(person=>({id:person.id,job:person.job})));
    for(const person of people){
      const label=page.locator('#floor-drawing [data-person="'+person.id+'"]');
      if(!await label.isVisible())continue; // Closed companies have no staff present.
      await label.click({timeout:5000});
      await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
      assert.equal(await page.locator('#agent-task-title').innerText(),person.job);
      assert.equal(await page.locator('#agent-task-content li').count(),3);
      await page.locator('#agent-task-close').click();count++;
    }
    if(await page.evaluate(()=>!!world.calendar)){
      const daytimeCount=await page.locator('#floor-drawing [data-person]').count();
      for(const minute of [1020,1200,479]){
        await page.evaluate(minute=>{world.calendar.minute=minute;renderInterior();},minute);
        await page.waitForFunction(()=>[...document.querySelectorAll('#floor-drawing [data-person]')].every(node=>node.hidden),{},{timeout:10000});
        assert.equal(await page.locator('#room-closed-sign').isVisible(),true,key+' must show the closed sign');
      }
      await page.evaluate(()=>{world.calendar.minute=480;renderInterior();});
      assert.equal(await page.locator('#floor-drawing [data-person]').count(),daytimeCount,key+' must restore staff at 08:00');
    }
  }
  await page.evaluate(()=>openInterior('finance'));
  const label=page.locator('#floor-drawing [data-person="staff-1"]');
  await label.scrollIntoViewIfNeeded();
  await page.evaluate(()=>window.pinBefore=document.querySelector('#floor-drawing [data-person="staff-1"]'));
  // A public poll between press and release must preserve the pending click.
  const box=await label.boundingBox();
  await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();
  assert.equal(await label.evaluate(node=>{
    const matrix=new DOMMatrix(getComputedStyle(node).transform),box=node.getBoundingClientRect();
    return Math.abs(matrix.e+box.width/2)<.1&&Math.abs(matrix.f+box.height)<.1;
  }),true,'Press styling must preserve the projected label position');
  await page.evaluate(()=>{sceneSignature='';renderInterior();});
  assert.equal(await page.evaluate(()=>window.pinBefore===document.querySelector('#floor-drawing [data-person="staff-1"]')),true);
  await page.mouse.up();await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
  assert.equal(await page.locator('#agent-task-title').innerText(),'Agent Anggaran');
  await page.keyboard.press('Escape');
  await label.focus();await page.keyboard.press('Enter');
  assert.equal(await page.locator('#agent-task-title').innerText(),'Agent Anggaran');
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});
  await page.locator('#floor-drawing [data-person="staff-2"]').click();
  await page.locator('#agent-task-dialog').waitFor({state:'visible',timeout:2000});
  assert.equal(await page.locator('#agent-task-title').innerText(),'Agent Pembayaran');
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:1280,height:900});
  await page.evaluate(()=>openInterior('seller'));
  for(const category of ['Laptop','Monitor','Printer']){
    await page.locator('#floor-drawing [data-booth-label="'+category+'"]').click();
    await page.locator('#booth-catalogue').waitFor({state:'visible',timeout:2000});
    assert.equal(await page.locator('#booth-catalogue-title').innerText(),'Booth '+category);
    await page.keyboard.press('Escape');
  }
  assert.deepEqual(errors,[]);
  console.log((webgl?'WebGL':'SVG fallback')+': '+count+' staff/director labels, live refresh during press, keyboard, mobile and three booths passed.');
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({headless:true,
    ...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader'],
  });
  try{if(process.env.BIZ_QA_RENDERER!=='fallback')await checkRooms(browser,true);if(process.env.BIZ_QA_RENDERER!=='webgl')await checkRooms(browser,false);}
  finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
