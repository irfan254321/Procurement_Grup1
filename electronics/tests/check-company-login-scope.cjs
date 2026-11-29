const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,{events:{},addEventListener(k,fn){this.events[k]=fn;},textContent:'',hidden:false,focus(){}});return nodes.get(id);};
const form=get('site-login-form'),submit={};form.elements={username:{value:'admin.furniworks'},password:{value:'correct-password'},new_password:{value:''}};form.querySelector=()=>submit;form.reset=()=>{};
const dialog=get('site-login');dialog.showModal=()=>dialog.open=true;dialog.close=()=>{dialog.open=false;dialog.events.close?.();};
const sessions=new Map(),calls=[],routes=[];let company='furniworks';
const context={document:{body:{dataset:{companyPath:'/quickdeliver/',company:'QuickDeliver Ltd.'}},getElementById:get,querySelectorAll:()=>[]},sessionStorage:{setItem:(k,v)=>sessions.set(k,v)},location:{assign:value=>routes.push(value)},fetch:async(url,options)=>{calls.push([url,JSON.parse(options.body)]);return {ok:true,json:async()=>({token:'scoped-test-token',user:{company_slug:company,role:'company_admin',must_change_password:false}})};}};
vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/unified-login.js'),'utf8'),context);
(async()=>{
 vm.runInContext('openUnifiedLogin()',context);
 await form.onsubmit({preventDefault(){}});
 assert.equal(calls[0][1].company_slug,'quickdeliver');assert.equal(sessions.size,0);assert.equal(routes.length,0);assert.equal(calls.at(-1)[0],'/api/auth/logout');assert.match(get('site-login-message').textContent,/akun perusahaan/);
 company='quickdeliver';form.elements.username.value='admin.quickdeliver';form.elements.password.value='correct-password';await form.onsubmit({preventDefault(){}});
 assert.ok(sessions.has('biz.company.auth:quickdeliver'));assert.deepEqual(routes,['/companies/quickdeliver/workspace/']);
 console.log('Checked company-specific login context, foreign account rejection, token cleanup and correct workspace destination.');
})().catch(error=>{console.error(error);process.exitCode=1;});
