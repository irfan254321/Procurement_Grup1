const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
function node(tag='div'){
 return {tag,dataset:{},children:[],hidden:false,value:'',textContent:'',setAttribute(){},
  append(n){this.children.push(n);},insertAdjacentHTML(){},
  set innerHTML(value){this.html=value;this.buttons=[...value.matchAll(/data-order="([^"]+)"/g)].map(m=>({dataset:{order:m[1]}}));this.quick=[...value.matchAll(/<button[^>]*data-decision="([^"]+)"[^>]*data-rfq="([^"]+)"[^>]*>/g)].map(m=>({dataset:{decision:m[1],rfq:m[2]},disabled:/\bdisabled\b/.test(m[0])}));this.feedback={};this.back={};if(tag==='form'){this.elements={reason:{value:''}};this.notice={};this.actions=[...value.matchAll(/value="(approve|reject|revise)"/g)].map(m=>({value:m[1]}));}},
  get innerHTML(){return this.html??'';},querySelector(s){return s==='#director-back'?this.back:s==='[role="status"]'?this.notice:s==='[data-decision-feedback]'?this.feedback:null;},querySelectorAll(s){return s==='[data-order]'?this.buttons:s==='[data-decision]'?this.quick:s==='button'?[...(this.actions??[]),...(this.quick??[]),...(this.buttons??[])]:[];}
 };
}
const store=new Map([['biz.floor.auth:director',JSON.stringify({token:'director-token'})]]),panel=node(),body={dataset:{workspaceFloor:'stock'}};
let callback,opens=0,posting=0,release,modal=false,lastPayload;
const plan={rfq:'RFQ-1',product:'Laptop',quantity:6,state:'pending',revision:1,goods_cost:100,freight:5,vat:11,invoice:116,issues:[],checks:{cash:true},estimated_days:2,current_day:1,deadline_day:4};
plan.basis={source:'Riwayat BIZ',observation_days:10,stock:3,incoming:0,forecast_3_days:12,dynamic_rop:4,method:'ROP dinamis',recommended_units:6};
plan.risk_summary={late_probability:.2,damage_probability:.03,late_probability_units:6,damage_probability_units:6};
const data={run_id:'run',plans:{plans:[plan]},evaluation:{orders:0,accepted:0,damaged:0,paid:0,invoice_hold:0,total_cost:0},recent_decisions:[]};
data.pending_count=5;
const badges=new Map(['director-notice-map','director-notice-floor','director-notice-board','director-notice-portal'].map(id=>[id,node()]));
const context=vm.createContext({document:{body,hidden:false,createElement:node,querySelector:()=>modal?{}:null},$:id=>badges.get(id)??null,esc:String,rupiah:String,
 floorTable:(title,headers,rows)=>title+JSON.stringify(rows),sessionStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)},
 setInterval(fn){callback=fn;},openFloorWorkspace(_,floor){assert.equal(floor,'director');opens++;},
 fetch:async(url,options)=>{
  if(options.method==='POST'){
   posting++;const payload=JSON.parse(options.body);lastPayload=payload;assert.equal(payload.rfq,'RFQ-1');assert.equal(payload.revision,1);assert.equal(options.headers.Authorization,'Bearer director-token');
   await new Promise(resolve=>release=resolve);return {ok:true,status:200,json:async()=>({run_id:'run',plans:[{...plan,state:'approved',revision:2}]})};
  }
  return {ok:true,status:200,json:async()=>data};
 }
});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/director-workspace.js'),'utf8'),context);
(async()=>{
 context.renderDirectorWorkspace(panel,data);assert.match(panel.innerHTML,/Detail pesanan/);assert.doesNotMatch(panel.innerHTML,/Rute|Alokasi/);
 panel.querySelectorAll('[data-order]')[0].onclick();assert.match(panel.innerHTML,/Total faktur/);
 assert.match(panel.innerHTML,/10 hari pengamatan lengkap/);assert.match(panel.innerHTML,/12 unit/);assert.match(panel.innerHTML,/20%/);assert.doesNotMatch(panel.innerHTML,/Alokasi|Rute/);
 const form=panel.children.at(-1),event={preventDefault(){},submitter:{value:'approve'}};
 const first=form.onsubmit(event);await form.onsubmit(event);assert.equal(posting,1,'Double clicks cannot duplicate decisions.');
 assert.deepEqual(form.actions.map(b=>b.value),['approve','reject']);assert.doesNotMatch(form.innerHTML,/Minta revisi/);
 release();await first;assert.match(panel.innerHTML,/Ya · menunggu PO/);
 context.renderDirectorWorkspace(panel,data);
 const yes=panel.quick.find(button=>button.dataset.decision==='approve');
 const direct=yes.onclick();await yes.onclick();assert.equal(posting,2,'Quick actions must prevent duplicate requests.');
 assert.equal(lastPayload.run_id,'run');assert.equal(lastPayload.action,'approve');release();await direct;
 assert.ok(panel.quick.every(button=>button.disabled),'Already approved proposals must disable both decisions.');
 context.renderDirectorWorkspace(panel,data);
 const reject=panel.quick.find(button=>button.dataset.decision==='reject').onclick();
 assert.equal(lastPayload.action,'reject');assert.equal(lastPayload.reason,'Tidak disetujui Direktur BIZ.');release();await reject;
 await callback();assert.equal(opens,0,'Director notifications do not appear in other floors.');
 body.dataset.workspaceFloor='director';plan.revision=3;await callback();
 assert.equal(badges.get('director-notice-portal').textContent,'5');
 assert.equal(badges.get('director-notice-portal').hidden,false);
 await callback();assert.equal(opens,0,'Polling must never open the board automatically.');
 plan.revision=4;modal=true;await callback();assert.equal(opens,0,'New revisions do not trigger popups.');
 modal=false;data.pending_count=3;await callback();assert.equal(badges.get('director-notice-portal').textContent,'3');
 data.pending_count=9;await callback();
 for(const id of ['director-notice-map','director-notice-floor','director-notice-portal'])assert.equal(badges.get(id).textContent,'9');
 const css=fs.readFileSync(path.join(__dirname,'../web/style.css'),'utf8');
 const expandedSelectors=[...css.matchAll(/([^{}]+)\{[^{}]*rotate\(180deg\)[^{}]*\}/g)].map(match=>match[1]);
 assert.ok(expandedSelectors.some(selector=>selector.includes('#biz-tower-badge[aria-expanded="true"] .biz-tower-chevron')));
 assert.ok(!expandedSelectors.some(selector=>/biz-tower-badge.*\]\s+span\s*$/.test(selector)),'Opening the floor drawer must not rotate the numeric notification.');
 data.pending_count=0;await callback();assert.equal(badges.get('director-notice-portal').hidden,true);
 data.pending_count=5;await callback();store.delete('biz.floor.auth:director');await callback();
 assert.equal(badges.get('director-notice-portal').hidden,true,'Signing out clears private notification counts.');
 assert.equal(opens,0);
 store.set('biz.floor.auth:director',JSON.stringify({token:'expired'}));
 let expiredRequests=0;
 context.fetch=async()=>{expiredRequests++;return {ok:false,status:403};};
 await callback();await callback();
 assert.equal(expiredRequests,1,'Expired sessions must stop notification requests.');
 assert.equal(store.has('biz.floor.auth:director'),false);
 console.log('Checked executive decisions and count-only notifications: 5 → 3 → 0, logout cleanup, and no automatic popups.');
})().catch(error=>{console.error(error);process.exitCode=1;});
