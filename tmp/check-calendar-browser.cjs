const {chromium}=require('./browser-check/node_modules/playwright-core');
const assert=require('node:assert/strict');
(async()=>{const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});try{
const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'reduce'});const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.goto('http://127.0.0.1:8081/',{waitUntil:'networkidle'});await page.waitForFunction(()=>!!district3D);await page.evaluate(async()=>{playing=false;clearTimeout(timer);if(activePoll)await activePoll;clearTimeout(timer);});
for(const [hour,open] of [[8,true],[17,false],[20,false]]){
 await page.evaluate(({hour,open})=>{world.calendar={...world.calendar,minute:hour*60,hour,time:hour+':00',store_open:open,daylight:hour>=6&&hour<18};render();},{hour,open});
 console.log(hour,await page.locator('#clock').innerText());assert.ok((await page.locator('#clock').innerText()).includes(open?'Toko buka':'Toko tutup'));
 await page.screenshot({path:'tmp/calendar-'+hour+'.png'});
}
await page.locator('[data-tab="models"]').click();assert.ok((await page.locator('#benchmark').innerText()).includes('GradientBoostingRegressor'));
const data=await page.evaluate(async()=>{const login=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:'pengadaan.biz',password:'biz12345',company_slug:'biz',floor_slug:'procurement'})});const user=await login.json();if(!login.ok)throw Error('Company login failed '+login.status);try{const r=await fetch('/api/companies/biz/floors/procurement',{headers:{Authorization:'Bearer '+user.token}});const d=await r.json();return {status:r.status,calendar:d.calendar,daily:d.daily_demand?.length};}finally{await fetch('/api/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+user.token,'Content-Type':'application/json'},body:'{}'});}});
assert.equal(data.status,200);assert.ok(data.calendar);assert.ok(data.daily>0);assert.deepEqual(errors,[]);console.log(JSON.stringify({district3D:true,privateLedger:data,errors}));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
