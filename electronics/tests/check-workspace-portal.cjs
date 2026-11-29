const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const web=path.join(__dirname,'../web');
function element(){return {dataset:{},hidden:false,children:[],value:'',textContent:'',tagName:'DIV',elements:{action:{value:'expense'},kind:{},amount:{}},style:{},events:{},classList:{add(){},toggle(){}},setAttribute(){},contains(){return false;},insertAdjacentHTML(_,html){this.innerHTML=html+(this.innerHTML??'');},focus(){},append(...items){this.children.push(...items);},prepend(...items){this.children.unshift(...items);},replaceChildren(...items){this.children=items;this.innerHTML='';},addEventListener(type,fn){this.events[type]=fn;},querySelectorAll(){return [];},querySelector(selector){if(selector.includes('select'))return null;this.queries??=new Map();if(!this.queries.has(selector))this.queries.set(selector,element());return this.queries.get(selector);},closest(){return this.label??(this.label=element());}};}
async function run(floor,company){
 const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
 const dialog=get('procurement-board');let modals=0;dialog.showModal=()=>{modals++;dialog.open=true;};dialog.close=()=>{dialog.open=false;dialog.events.close?.();};
 const form=get('procurement-board-login');form.elements={username:element(),password:element(),new_password:element()};
 const session={token:'private-test-token',user:{username:company==='biz'?floor+'.biz':'admin.'+company,company_slug:company,floor_slug:floor,role:floor==='director'?'biz_director':'company_admin',must_change_password:false}};
 const key=company==='biz'?'biz.floor.auth:'+floor:'biz.company.auth:'+company;
 const store=new Map([[key,JSON.stringify(session)]]),calls=[],timers=[];
 const product={name:'Laptop',sku:'Laptop',brand:'Lenovo',model:'IdeaPad Slim 3i 14IRH10',display_name:'Lenovo IdeaPad Slim 3i 14IRH10',units:4,retail_idr:7499000,unit_price_idr:5000000,price_basis:'Sebelum PPN',company:'Test',category:'Laptop'};
 const data={floor:company==='biz'?floor:'company',company,name:'QuickDeliver Ltd.',day:5,tick:12,online:true,catalogue:[product],supplier_catalogue:[product],supplier:{stock:{Laptop:4}},schedule:[],rounds:[],products:[product],customers:[],results:[],inventory:[product],receipts:[],plans:{plans:[]},suppliers:{Test:{stock:{Laptop:4}}},orders:[],finance:{cash:1,fund:1,reserved:0,balance_sheet:{total_assets:1,total_liabilities:0,equity:1},profit_report:{periods:[]}},invoices:[],evaluation:{orders:0,accepted:0,damaged:0,paid:0,invoice_hold:0,total_cost:0},recent_decisions:[]};
 const pathname=company==='biz'?'/biz/floors/'+floor+'/':'/companies/'+company+'/workspace/';
 const context={world:null,document:{body:{dataset:{workspacePortal:'true'},classList:{add(){}}},activeElement:null,hidden:false,getElementById:get,querySelector:()=>null,createElement:element},location:{pathname,hostname:'www.'+company+'-bizdistrik.com'},sessionStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},setInterval:fn=>timers.push(fn),clearInterval(){},Intl,openUnifiedLogin(){},renderProcurementPlans(panel){panel.innerHTML='Rencana otomatis';},fetch:async(url,options)=>{calls.push([url,options]);return {ok:true,status:200,json:async()=>data};}};
 vm.createContext(context);
 for(const file of ['format.js','floor-workspace.js','director-workspace.js','workspace-portal.js'])vm.runInContext(fs.readFileSync(path.join(web,file),'utf8'),context);
 await new Promise(setImmediate);
 assert.equal(get('procurement-board-message').textContent,'',floor+' render must have no runtime error');
 assert.equal(modals,0,'An authenticated company portal must not open a second modal.');
 assert.equal(get('procurement-board-data').hidden,false,floor+' must show its own workspace');
 assert.equal(get('portal-locked').hidden,true,floor+' must remove the login cover');
 assert.equal(get('portal-account').hidden,false);assert.equal(get('portal-company').textContent,company==='biz'?'PT. Biz Indonesia Market':'QuickDeliver Ltd.');
 assert.equal(calls[0][0],company==='biz'?'/api/companies/biz/floors/'+floor:'/api/companies/'+company+'/workspace');
 assert.equal(get('procurement-board-message').textContent,'',floor+' render must have no runtime error');
 get('portal-logout').onclick();assert.equal(store.has(key),false);assert.equal(get('portal-locked').hidden,false);assert.equal(get('procurement-board-data').innerHTML,'');
}
(async()=>{for(const floor of ['seller','stock','finance','procurement','deal','director'])await run(floor,'biz');await run('company','quickdeliver');console.log('Checked six inline BIZ dashboards, branded company workspace, scoped data calls, no second modal and logout cleanup.');})().catch(error=>{console.error(error);process.exitCode=1;});
