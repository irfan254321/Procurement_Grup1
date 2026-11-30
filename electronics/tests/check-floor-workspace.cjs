const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
function node(){return {hidden:false,dataset:{},innerHTML:'',value:'',textContent:'',tagName:'DIV',listeners:{},
  querySelector(){return null;},querySelectorAll(){return [];},contains(){return false;},focus(){},append(){},
  replaceChildren(){this.innerHTML='';},addEventListener(type,fn){this.listeners[type]=fn;},closest(){return this.label??(this.label=node());}};}
const nodes=new Map(), get=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);};
const dialog=get('procurement-board');dialog.showModal=()=>{dialog.open=true;};dialog.close=()=>{dialog.open=false;dialog.listeners.close?.();};
const form=get('procurement-board-login'),submit=node();form.elements={username:node(),password:node(),new_password:node()};form.querySelector=()=>submit;
const store=new Map(),calls=[];let timer,expire=false,logoutFailure=false;
const finance={cash:10,fund:5,reserved:0,balance_sheet:{total_assets:10,total_liabilities:0,equity:10},profit_report:{periods:[]}};
const context=vm.createContext({$:get,esc:String,rupiah:String,percent:String,productLabel:String,Intl,
  document:{activeElement:null},sessionStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},
  setInterval(fn){timer=fn;},clearInterval(){},
  fetch:async(url,opts)=>{
    calls.push([url,opts]);let data,status=200;
    if(url==='/api/auth/login'){
      const {username}=JSON.parse(opts.body);const floor=username==='keuangan.biz'?'finance':'seller';
      data={token:floor+'-token',user:{company_slug:'biz',floor_slug:floor,must_change_password:true}};
    }else if(url==='/api/auth/password')data={user:{company_slug:'biz',floor_slug:'finance',must_change_password:false}};
    else if(url==='/api/auth/logout'){if(logoutFailure)throw new Error('offline');data={logged_out:true};}
    else{status=expire?403:200;data=expire?{error:'Sesi berakhir'}:{floor:'finance',finance,invoices:[]};}
    return {status,ok:status>=200&&status<300,json:async()=>data};
  },
});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/floor-workspace.js'),'utf8'),context);
const open=(floor)=>vm.runInContext(`openFloorWorkspace(null,'${floor}')`,context);
const submitForm=()=>form.onsubmit({preventDefault(){}});
(async()=>{
  open('finance');assert.equal(form.elements.username.value,'keuangan.biz');assert.equal(calls.length,0);
  form.elements.username.value='toko.biz';form.elements.password.value='wrong-floor';await submitForm();
  assert.match(get('procurement-board-message').textContent,/keuangan.biz/);assert.equal(store.size,0,'Wrong floor gets no saved session.');
  form.elements.username.value='keuangan.biz';await submitForm();
  assert.equal(form.elements.new_password.required,true);assert.equal(store.size,0,'Initial session is not published before password change.');
  form.elements.password.value='initial';form.elements.new_password.value='new-password';await submitForm();
  assert.ok(store.has('biz.floor.auth:finance'));assert.equal(form.hidden,true);assert.match(get('procurement-board-data').innerHTML,/Neraca/);
  dialog.close();assert.equal(get('procurement-board-data').innerHTML,'');
  open('stock');assert.equal(form.elements.username.value,'gudang.biz');assert.equal(form.hidden,false);
  assert.equal(calls.filter(([url])=>url.endsWith('/stock')).length,0,'Finance session is never sent to stock.');
  dialog.close();open('finance');await new Promise(setImmediate);
  const saved=store.get('biz.floor.auth:finance');
  await get('procurement-board-lock').onclick();
  assert.equal(store.has('biz.floor.auth:finance'),false);
  assert.equal(get('procurement-board-data').innerHTML,'');
  assert.match(get('procurement-board-message').textContent,/Sesi telah diakhiri/);
  assert.equal(calls.at(-1)[1].keepalive,true);
  store.set('biz.floor.auth:finance',saved);dialog.close();open('finance');await new Promise(setImmediate);
  logoutFailure=true;await get('procurement-board-lock').onclick();
  assert.match(get('procurement-board-message').textContent,/belum terkonfirmasi/);
  assert.equal(store.has('biz.floor.auth:finance'),false);
  logoutFailure=false;store.set('biz.floor.auth:finance',saved);dialog.close();open('finance');await new Promise(setImmediate);
  expire=true;await timer();assert.equal(store.has('biz.floor.auth:finance'),false);assert.equal(form.hidden,false);
  console.log('Checked floor-specific login, wrong-account rejection, password change, logout confirmation/failure, private cleanup and session isolation.');
})().catch(e=>{console.error(e);process.exitCode=1;});
