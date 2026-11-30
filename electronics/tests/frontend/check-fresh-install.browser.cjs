// Changes passwords: run only against an explicitly disposable QA installation.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE??'playwright-core');
const assert=require('node:assert/strict');
if(process.env.BIZ_QA_DISPOSABLE!=='1')throw new Error('Set BIZ_QA_DISPOSABLE=1 for a disposable QA database only.');
const base=process.env.BIZ_TEST_URL??'http://127.0.0.1:8094';
const password=process.env.BIZ_TEST_PASSWORD??'qa-demo-changed-20261130';
const floors={seller:'toko.biz',stock:'gudang.biz',finance:'keuangan.biz',procurement:'pengadaan.biz',deal:'negosiasi.biz',director:'direktur.biz'};
const companies={cloudsoft:'cloudsoft12345',furniworks:'furniworks12345',quickdeliver:'quickdeliver12345',techmart:'techmart12345',jne:'jne12345','jt-cargo':'jnt12345','pos-logistik':'poslogistik12345'};
const identities=[...Object.entries(floors).map(([floor,username])=>({company:'biz',floor,username,initial:'biz12345',endpoint:'/api/companies/biz/floors/'+floor,path:'/biz/floors/'+floor+'/'})),
  ...Object.entries(companies).map(([company,initial])=>({company,username:'admin.'+company,initial,endpoint:'/api/companies/'+company+'/workspace',path:'/companies/'+company+'/workspace/'}))];

(async()=>{
  const browser=await chromium.launch({headless:true,...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const errors=[],results=[];
  try{
    for(const identity of identities){
      const page=await browser.newPage({viewport:{width:1366,height:900}});
      page.on('pageerror',error=>errors.push({account:identity.username,error:error.message}));
      await page.goto(base+'/'+identity.company+'/',{waitUntil:'networkidle'});
      await page.locator('[data-login-open]').click();
      const form=page.locator('#site-login-form');
      if(identity.company==='quickdeliver'){
        await form.locator('[name=username]').fill('admin.furniworks');
        await form.locator('[name=password]').fill(password);
        const rejected=page.waitForResponse(response=>response.url().endsWith('/api/auth/login'));
        await form.locator('[type=submit]').click();
        assert.equal((await rejected).status(),403,'Foreign company must be rejected on QuickDeliver login');
        await page.locator('#site-login-message').filter({hasText:'Akun tidak sesuai'}).waitFor();
      }
      await form.locator('[name=username]').fill(identity.username);
      await form.locator('[name=password]').fill(identity.initial);
      const authentication=page.waitForResponse(response=>response.url().endsWith('/api/auth/login'));
      await form.locator('[type=submit]').click();
      const response=await authentication,session=await response.json();
      assert.equal(response.status(),200,identity.username);
      assert.equal(session.must_change_password,true);
      assert.equal((await page.request.get(base+identity.endpoint,{headers:{Authorization:'Bearer '+session.token}})).status(),403);
      await form.locator('[name=new_password]').waitFor({state:'visible'});
      await form.locator('[name=password]').fill(identity.initial);
      await form.locator('[name=new_password]').fill(password);
      await form.locator('[type=submit]').click();
      await page.waitForURL(base+identity.path);
      await page.locator('#portal-account').waitFor({state:'visible'});
      const stored=await page.evaluate(key=>JSON.parse(sessionStorage.getItem(key)),identity.company==='biz'?'biz.floor.auth:'+identity.floor:'biz.company.auth:'+identity.company);
      assert.equal(stored.user.username,identity.username);
      assert.equal(stored.user.must_change_password,false);
      const headers={Authorization:'Bearer '+stored.token};
      assert.equal((await page.request.get(base+identity.endpoint,{headers})).status(),200);
      const foreign=identity.company==='biz'?'/api/companies/jne/workspace':'/api/companies/biz/floors/finance';
      assert.equal((await page.request.get(base+foreign,{headers})).status(),403);
      for(const width of [1366,768,390]){
        await page.setViewportSize({width,height:900});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,identity.username+' overflow at '+width);
      }
      const logout=page.waitForResponse(response=>response.url().endsWith('/api/auth/logout'));
      await page.locator('#portal-logout').click();
      assert.equal((await logout).status(),200);
      await page.locator('#portal-locked').waitFor({state:'visible'});
      assert.equal(await page.locator('#procurement-board-data').innerText(),'');
      assert.ok([401,403].includes((await page.request.get(base+identity.endpoint,{headers})).status()),'Logged-out token must be denied');
      results.push({account:identity.username,firstPasswordChange:true,ownAccess:true,foreignAccessDenied:true,logoutRevoked:true});
      console.log('Checked '+identity.username);
      await page.close();
    }
    // Simulator has its own entry and cannot read business data.
    const response=await browser.newContext();
    const login=await response.request.post(base+'/api/auth/login',{data:{username:'simulator',password:'simulator12345'}});
    assert.equal(login.status(),200);
    const simulator=await login.json(),headers={Authorization:'Bearer '+simulator.token};
    assert.equal((await response.request.post(base+'/api/simulation/control',{headers,data:{running:false}})).status(),403);
    assert.equal((await response.request.post(base+'/api/auth/password',{headers,data:{current_password:'simulator12345',new_password:password}})).status(),200);
    assert.equal((await response.request.post(base+'/api/simulation/control',{headers,data:{running:false}})).status(),200);
    assert.equal((await response.request.get(base+'/api/companies/biz/floors/finance',{headers})).status(),403);
    await response.close();
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({accounts:results.length+1,allFirstLoginChecksPassed:true,desktopAndMobile:true,companyLoginIsolation:true,errors}));
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
