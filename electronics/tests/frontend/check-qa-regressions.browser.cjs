// Browser regressions against an isolated QA server. Finance POSTs are mocked.
// PLAYWRIGHT_MODULE, BROWSER_EXECUTABLE, BIZ_TEST_URL, BIZ_TEST_PASSWORD are configurable.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE??'playwright-core');
const assert=require('node:assert/strict');
const base=process.env.BIZ_TEST_URL??'http://127.0.0.1:8081';

async function login(page,username){
  await page.goto(base+'/biz/',{waitUntil:'networkidle'});
  await page.locator('[data-login-open]').click();
  await page.locator('#site-login-form [name=username]').fill(username);
  await page.locator('#site-login-form [name=password]').fill(process.env.BIZ_TEST_PASSWORD??'qa-local-20261130');
  await page.locator('#site-login-form [type=submit]').click();
  await page.locator('#portal-account').waitFor({state:'visible'});
}

(async()=>{
  const browser=await chromium.launch({headless:true,
    ...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  let debugPage;
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
    await page.addInitScript(()=>{
      const interval=window.setInterval;window.qaIntervals=[];
      window.setInterval=(...args)=>{const id=interval(...args);window.qaIntervals.push(id);return id;};
    });
    page.on('pageerror',error=>errors.push(error.message));
    await login(page,'keuangan.biz');
    await page.evaluate(()=>window.qaIntervals.forEach(clearInterval));
    let tick=0,run='qa-same-run',expired=false,payload;
    await page.route('**/api/companies/biz/floors/finance',async route=>{
      if(expired)return route.fulfill({status:403,contentType:'application/json',body:JSON.stringify({error:'QA expired'})});
      const response=await route.fetch(),data=await response.json();
      await route.fulfill({response,json:{...data,tick:++tick,run_id:run}});
    });
    await page.evaluate(()=>openFloorWorkspace.refresh());
    await page.getByRole('button',{name:'Pencatatan beban & pajak',exact:true}).click();
    const form=page.locator('#workspace-finance-action');
    await form.locator('[name=action]').selectOption('assessment');
    assert.equal(await form.locator('[name=kind] option[value=vat]').count(),0,'VAT assessment is automatic');
    assert.equal(await form.locator('[name=kind]').inputValue(),'pbb');
    await form.locator('[name=kind]').selectOption('pph23');
    await form.locator('[name=amount]').fill('1250000');
    await page.evaluate(()=>window.qaEntry=document.querySelector('#workspace-finance-action'));
    await page.locator('#portal-title').click();
    for(let i=0;i<3;i++)await page.evaluate(()=>openFloorWorkspace.refresh());
    assert.equal(await form.locator('[name=action]').inputValue(),'assessment');
    assert.equal(await form.locator('[name=kind]').inputValue(),'pph23');
    assert.equal(await form.locator('[name=amount]').inputValue(),'1250000');
    assert.equal(await form.evaluate(node=>node===window.qaEntry),true,'Polling must retain the existing finance form');
    await page.route('**/api/companies/biz/finance',async route=>{
      assert.equal(route.request().method(),'POST');payload=route.request().postDataJSON();
      await new Promise(resolve=>setTimeout(resolve,450));
      await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({day:5})});
    });
    await form.locator('[type=submit]').click();
    await page.evaluate(()=>openFloorWorkspace.refresh());
    await form.locator('[role=status]').filter({hasText:'Pencatatan tersimpan'}).waitFor();
    assert.deepEqual(payload,{action:'assessment',kind:'pph23',amount:1250000});
    await page.locator('#portal-title').click();await page.evaluate(()=>openFloorWorkspace.refresh());
    assert.match(await form.locator('[role=status]').innerText(),/tersimpan/);
    run='qa-new-run';await page.evaluate(()=>openFloorWorkspace.refresh());
    assert.equal(await form.locator('[name=action]').inputValue(),'expense');
    assert.equal(await form.locator('[name=amount]').inputValue(),'');
    expired=true;await page.evaluate(()=>openFloorWorkspace.refresh());
    await page.locator('#portal-locked').waitFor({state:'visible'});
    assert.equal(await page.locator('#workspace-finance-action').count(),0);
    await page.close();

    const director=await browser.newPage({viewport:{width:1440,height:1000}});
    debugPage=director;
    director.on('pageerror',error=>errors.push(error.message));
    await login(director,'direktur.biz');
    await director.locator('[data-order]').first().click();
    await director.locator('.director-evidence').waitFor();
    assert.match(await director.locator('.director-evidence').innerText(),/hari pengamatan lengkap/);
    const directorMenu=director.locator('#portal-menu');
    await directorMenu.getByRole('button',{name:'Evaluasi & keputusan',exact:true}).click();
    assert.equal(await director.locator('.director-proposals').count(),0);
    await director.waitForTimeout(2400);
    assert.equal(await directorMenu.getByRole('button',{name:'Evaluasi & keputusan',exact:true}).getAttribute('aria-pressed'),'true');
    await directorMenu.getByRole('button',{name:'Persetujuan pengadaan',exact:true}).press('Enter');
    await director.locator('.director-proposals').first().waitFor();
    await directorMenu.getByRole('button',{name:'Detail usulan',exact:true}).click();
    await director.locator('.director-evidence').waitFor();
    for(const width of [1440,768,390]){
      await director.setViewportSize({width,height:900});
      assert.equal(await director.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'Director overflow at '+width);
    }
    await director.close();

    const landing=await browser.newPage();
    landing.on('pageerror',error=>errors.push(error.message));
    await landing.goto(base+'/quickdeliver/',{waitUntil:'networkidle'});
    for(const width of [1440,1280,1024,768,390,320]){
      await landing.setViewportSize({width,height:900});await landing.waitForTimeout(100);
      assert.equal(await landing.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'QuickDeliver overflow at '+width);
      assert.equal(await landing.evaluate(()=>{
        const text=document.querySelector('.quick-label strong').firstChild,range=document.createRange();
        range.selectNodeContents(text);return range.getClientRects().length;
      }),1,'The warehouse name must not split mid-word at '+width);
    }
    await landing.close();
    assert.deepEqual(errors,[]);
    console.log('Passed finance polling/submission/reset/expiry, director evidence on desktop/mobile, and QuickDeliver at six widths. All finance writes mocked.');
  }catch(error){
    if(debugPage&&!debugPage.isClosed())console.error(await debugPage.evaluate(()=>({
      menu:document.querySelector('#portal-menu')?.innerHTML,
      message:document.querySelector('#procurement-board-message')?.textContent,
      state:document.querySelector('#procurement-board-data')?.dataset,
      dialogs:[...document.querySelectorAll('dialog[open]')].map(d=>d.id)
    })));
    throw error;
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
