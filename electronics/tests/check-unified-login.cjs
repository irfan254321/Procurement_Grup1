const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,{hidden:false,value:'',textContent:'',events:{},addEventListener(t,fn){this.events[t]=fn;},focus(){}});return nodes.get(id);};
const form=get('site-login-form'),submit={};form.elements={username:{value:'keuangan.biz'},password:{value:'initial'},new_password:{value:''}};form.querySelector=()=>submit;form.reset=()=>{};
const dialog=get('site-login');dialog.showModal=()=>dialog.open=true;dialog.close=()=>{dialog.open=false;dialog.events.close?.();};
const sessions=new Map(),routes=[],calls=[];let fail=false;
const context=vm.createContext({document:{getElementById:get,querySelectorAll:()=>[]},sessionStorage:{setItem:(k,v)=>sessions.set(k,v)},location:{assign:p=>routes.push(p)},
 fetch:async(url,options)=>{calls.push([url,JSON.parse(options.body)]);return {ok:!fail,status:fail?401:200,json:async()=>fail?{error:'Password salah'}:{token:'test-token',user:{company_slug:'biz',role:'company_admin',floor_slug:'finance',must_change_password:url.endsWith('/login')}}};}
});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/unified-login.js'),'utf8'),context);
(async()=>{
 for(const floor of ['seller','stock','finance','procurement','deal','director']){
  const result=context.workspaceDestination({company_slug:'biz',role:floor==='director'?'biz_director':'company_admin',floor_slug:floor});assert.equal(result.path,'/biz/floors/'+floor+'/');
 }
 for(const slug of ['cloudsoft','furniworks','quickdeliver','techmart','jne','jt-cargo','pos-logistik'])assert.equal(context.workspaceDestination({company_slug:slug,role:'company_admin'}).key,'biz.company.auth:'+slug);
 assert.throws(()=>context.workspaceDestination({company_slug:'biz',role:'company_admin',floor_slug:null}));
 vm.runInContext('openUnifiedLogin()',context);fail=true;await form.onsubmit({preventDefault(){}});assert.equal(sessions.size,0);assert.match(get('site-login-message').textContent,/Password salah/);
 fail=false;await form.onsubmit({preventDefault(){}});assert.equal(get('site-new-password').hidden,false);assert.equal(sessions.size,0);assert.equal(routes.length,0);
 form.elements.password.value='initial';form.elements.new_password.value='new-password';await form.onsubmit({preventDefault(){}});
 assert.equal(calls.at(-1)[0],'/api/auth/password');assert.equal(calls.at(-1)[1].new_password,'new-password');
 assert.equal(sessions.size,1);assert.ok(sessions.has('biz.floor.auth:finance'));assert.deepEqual(routes,['/biz/floors/finance/']);assert.equal(dialog.open,false);
 console.log('Checked one login entry, six BIZ destinations, seven company destinations, password change and isolated sessions.');
})().catch(e=>{console.error(e);process.exitCode=1;});
