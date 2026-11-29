const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,{dataset:{},textContent:'',innerHTML:'',open:false,querySelectorAll:()=>[],showModal(){this.open=true;},close(){this.open=false;}});return nodes.get(id);};
const context={$:get,esc:value=>String(value??'').replaceAll('<','&lt;'),vendors:{'CloudSoft Corp.':{}},carriers:{JNE:{}},document:{},window:{}};
vm.createContext(context);
for(const file of ['room-jobs.js','interiors.js'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../web',file),'utf8'),context);
vm.runInContext("renderInterior=()=>{throw new Error('A task click must never redraw the room');}",context);
const roles=vm.runInContext('Object.keys(floorRooms)',context);let count=0;
for(const role of roles){
 context.currentRole=role;
 vm.runInContext("roomRole=currentRole;roomKey=currentRole==='vendor'?'CloudSoft Corp.':currentRole==='carrier'?'JNE':currentRole;roomRoster=floorRooms[currentRole].staff.map(([task],i)=>({id:'staff-'+i,job:roomRoleNames[currentRole][i],name:roomRoleNames[currentRole][i],task,duties:roomDuties[currentRole]?.[i]}))",context);
 const names=vm.runInContext('roomRoster.map(p=>p.job)',context);
 names.forEach((name,i)=>{
  const button={dataset:{person:'staff-'+i}};
  get('floor-drawing').onclick({target:{closest:selector=>selector==='[data-person]'?button:null}});
  assert.equal(get('agent-task-title').textContent,name);assert.equal(get('agent-task-dialog').open,true);
  assert.equal((get('agent-task-content').innerHTML.match(/<li>/g)??[]).length,3,role+' must explain all three duties');
  if(role==='director')assert.match(get('agent-task-content').innerHTML,/pengguna manusia/);
  if(role==='vendor')assert.match(get('agent-task-company').textContent,/CloudSoft/);
  if(role==='carrier')assert.match(get('agent-task-company').textContent,/JNE/);
  get('agent-task-close').onclick();assert.equal(get('agent-task-dialog').open,false);count++;
 });
}
vm.runInContext("roomRole='seller';roomKey='seller';roomRoster=[{id:'reception-0',job:roomRoleNames.buyer[0],task:'Menyambut pelanggan.'},{id:'reception-1',job:roomRoleNames.buyer[1],task:'Konsultasi produk.'}];showRoomAgentTasks('reception-1')",context);
assert.equal(get('agent-task-title').textContent,'Agent Konsultasi Produk');assert.match(get('agent-task-content').innerHTML,/membandingkan/);
vm.runInContext("roomRole='finance';roomKey='finance';roomRoster=[{id:'staff-1',job:'Agent Anggaran',task:'Memantau anggaran.'}];selectRoomPerson('staff-1')",context);
assert.equal(get('agent-task-title').textContent,'Agent Anggaran');assert.match(get('agent-task-content').innerHTML,/kewajiban/);
function pinNode(){
 return {dataset:{},style:{},children:[],textContent:'',setAttribute(){},
  append(node){node.parent=this;this.children.push(node);},
  replaceChildren(...children){this.children=[];for(const node of children)this.append(node);},
  querySelector(selector){return this.children.find(node=>'.'+node.className===selector)??null;},
  querySelectorAll(){return this.children.filter(node=>node.dataset.person);},
  remove(){this.parent.children=this.parent.children.filter(node=>node!==this);},
 };
}
context.document.createElement=pinNode;context.pinContainer=pinNode();
vm.runInContext("roomPerson='staff-0';pinPeople=[{id:'staff-0',name:'Agent Keuangan',job:'Agent Keuangan',x:1,y:2,jobMotion:{kind:'idle'}}];syncRoomPins(pinContainer,pinPeople,'finance')",context);
const pin=context.pinContainer.children[0],name=pin.children[0];
vm.runInContext("pinPeople[0].jobMotion={kind:'stamp',label:'Memeriksa faktur'};syncRoomPins(pinContainer,pinPeople,'finance')",context);
assert.equal(context.pinContainer.children[0],pin,'Polling must retain the button pressed by the user');
assert.equal(pin.children[0],name,'Polling must retain nested click targets');
assert.equal(pin.children[1].textContent,'Memeriksa faktur');
vm.runInContext("syncRoomPins(pinContainer,[],'finance')",context);
assert.equal(context.pinContainer.children.length,0,'Departed people must not leave stale buttons');
for(const minute of [0,479,1020,1200,1439]){
 context.testMinute=minute;
 assert.equal(vm.runInContext('roomVisiblePeople([{id:"staff-0"}],{minute:testMinute}).length',context),0);
}
for(const minute of [480,720,1019]){
 context.testMinute=minute;
 assert.equal(vm.runInContext('roomVisiblePeople([{id:"staff-0"}],{minute:testMinute}).length',context),1);
}
assert.equal(vm.runInContext('roomVisiblePeople([{id:"staff-0"}],null).length',context),1,'Legacy scenes without a clock retain their occupants');
console.log('Checked '+count+' staff/director task popups plus reception, all department duties, company labels and close actions.');
