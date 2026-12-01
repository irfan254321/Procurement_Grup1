const moneyFeatures = new Set(['harga pengadaan','kas bebas','dana tersedia','potensi penjualan','harga jual','kesediaan bayar',
  'penawaran','harga acuan','tawaran pembeli','harga minimum','tawaran penjual','batas pembeli']);
const openingLabels = {
  healthy:'stok banyak dan kas sehat',
  stock:'stok kosong',
  cash:'stok kosong dan dana terbatas',
  damage:'risiko kerusakan pada kiriman pertama',
  supply:'permintaan naik dan kapasitas vendor utama turun',
  normal:'hari penjualan biasa',
};
const autoUnavailable = 'Server yang berjalan belum mendukung mode otomatis. Hentikan server lama dengan Ctrl+C, lalu jalankan kembali server dari folder proyek ini.';
function activeMode(state){
  const mode=state?.mode;
  return Object.hasOwn(openingLabels,mode)||state?.scenario?.id===mode?mode:'auto';
}

function configureScenarioOptions(metadata){
  const choices=metadata.scenario_catalog;
  if(Array.isArray(choices)&&choices.length){
    $('scenario').innerHTML=choices.map(item=>'<option value="'+esc(item.id)+'">'+esc(item.label)+'</option>').join('');
  }
  $('scenario').onchange=renderScenarioGuide;
}

function renderScenarioGuide(){
  const description=$('scenario-description');if(!description)return;
  const choice=models?.scenario_catalog?.find(item=>item.id===$('scenario').value);
  description.textContent=choice?.description??'';
  const steps=$('scenario-steps'),expected=$('scenario-expected');
  if(steps)steps.textContent=choice?.steps??'';
  if(expected)expected.textContent=choice?.expected??'';
  const current=$('scenario-selected');
  if(current){
    current.hidden=!world?.scenario;
    current.textContent=world?.scenario?'Skenario sesi ini: '+world.scenario.label+'. '+world.scenario.description:'';
  }
}
const offices = {
 director:{name:"Ruang Direktur",color:"#bc9b51",icon:"◇",level:5,x:3,y:3},
 seller:{name:'BIZ Store',color:'#5ba591',icon:'▣',level:0,x:3,y:3},
 stock:{name:'Gudang',color:'#749cd4',icon:'▤',level:1,x:3,y:3},
 finance:{name:'Keuangan',color:'#b79bd3',icon:'$',level:2,x:3,y:3},
 procurement:{name:'Pengadaan',color:'#efad6f',icon:'≡',level:3,x:3,y:3},
 deal:{name:'Negosiasi',color:'#d28491',icon:'⇄',level:4,x:3,y:3},
};
const floorForAgent=role=>role==='buyer'?'seller':role;
const vendorLots=[[8.2,.8,2],[12.2,.8,3],[9.8,6.6,2],[15.0,6.6,3]];
const carrierLots=[[8.2,13.2,'#3f70bb'],[15,13.2,'#b6524c'],[21.8,13.2,'#b47836']];
const colors=['#76aa86','#c4936a','#ef963d','#8c86b8'];
const vendors={};
const carriers={};
const canvas = $('scene'), ctx = canvas.getContext('2d');
let world, models, selected='stock', timer, busy=false, playing=true, activePoll=null, demoBusy=false;
let movement=0, paintedTick=-1, paintedRun, district3D;
let districtZoom=1;
function selectDistrictBuilding(key){
  if(!offices[key]&&!vendors[key]&&!carriers[key])return;
  followActivity=false;selected=key;
  render();
  openInterior(key);
}
function activateDistrict(){
  if(!window.WebGL2RenderingContext)return;
  import('/district-3d.mjs').then(async({createDistrict})=>{
    district3D=await createDistrict(canvas,offices,vendors,$('markers'),carriers,updateDistrictZoom,{
      onSelect:selectDistrictBuilding,
      bizMarker:$('biz-tower-marker'),
      onAutoRotate:active=>$('map-auto-rotate').setAttribute('aria-pressed',String(active)),
      onFollowTruck:active=>$('map-follow-truck').setAttribute('aria-pressed',String(active)),
    });
    district3D.update(world);
    $('map-view-controls').hidden=false;
    $('map-camera-help').hidden=false;
  }).catch(error=>console.warn('Peta 2D digunakan.',error));
}
const project=(x,y,z=0)=>[730+(x-y)*45,333+(x+y-5)*16-z];
function poly(points,color,stroke){
  ctx.beginPath();
  points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
  ctx.closePath();ctx.fillStyle=color;ctx.fill();
  if(stroke){ctx.strokeStyle=stroke;ctx.stroke()}
}
function tile(x,y,w,d,z,color,stroke){
  poly([project(x,y,z),project(x+w,y,z),project(x+w,y+d,z),project(x,y+d,z)],color,stroke);
}
function block(x,y,w,d,h,base,top,left,right){
  poly([project(x,y+d,base),project(x+w,y+d,base),project(x+w,y+d,base+h),project(x,y+d,base+h)],left);
  poly([project(x+w,y,base),project(x+w,y+d,base),project(x+w,y+d,base+h),project(x+w,y,base+h)],right);
  tile(x,y,w,d,base+h,top);
}
function tree(x,y){
  block(x,y,.13,.13,18,0,'#9c7250','#76583c','#654630');
  block(x-.2,y-.2,.52,.52,32,16,'#98c273','#659d5a','#518451');
}
function person(px,py,t,color){
  const bob=Math.sin(t/145)*1.8;
  ctx.fillStyle=color;ctx.fillRect(px-5,py-15+bob,10,12);
  ctx.fillStyle='#e6b390';ctx.beginPath();ctx.arc(px,py-20+bob,5.5,0,7);ctx.fill();
}
function vendorBuilding(o){
  for(let floor=0;floor<o.floors;floor++){
    block(o.x,o.y,1.6,1.55,29,floor*31,o.color,'#f2ead6','#b7c7c3');
    for(const offset of [.16,.67,1.15])block(o.x+offset,o.y+1.55,.27,.03,14,floor*31+8,'#9fe0e4','#81b6c6','#6697a0');
  }
  block(o.x-.07,o.y-.07,1.74,1.69,8,o.floors*31,o.color,o.color,'#446654');
}
function tower(t, latest){
  const {x,y}=offices.stock;
  const height=Object.keys(offices).length*62+10;
  block(x,y,2.8,3,height,0,'#466b6d','#305254','#244343');
  for(const [role,o] of Object.entries(offices)){
    const z=o.level*62, [px,py]=project(x,y+3,z), active=role===floorForAgent(latest?.role);
    poly([[px,py],[px+154,py+56],[px+154,py-4],[px,py-60]],active?'#f6ffca':'#e2ecde','#294943');
    const [dx,dy]=project(x+2,y+3,z+7);
    ctx.fillStyle=o.color;ctx.fillRect(dx-7,dy-10,32,10);
    ctx.fillStyle='#385b64';ctx.fillRect(dx+6,dy-21,11,11);
    person(dx-14+(active?Math.sin(t/320)*6:0),dy-6,active?t:0,o.color);
    if(role==='seller'){
      const count=Math.min(4,(world?.queue?.length??0)+Number(world?.phase==='seller'&&!!world?.case?.id));
      for(let index=0;index<count;index++){
        person(px+15+index*17,py-9+index*7,t+index*220,colors[index%colors.length]);
      }
    }
    if(active)poly([[dx-14,dy-48],[dx-8,dy-40],[dx-14,dy-32],[dx-20,dy-40]],'#8ac84c','#376239');
  }
  const [sx,sy]=project(x+2.83,y+1.55,height-82);
  ctx.save();ctx.translate(sx,sy);ctx.rotate(-.4);ctx.textAlign='center';ctx.font='bold 24px Trebuchet MS';ctx.fillStyle='#e9fbd8';ctx.fillText('BIZ',0,0);ctx.restore();
}
function fallbackTruckPosition(vendor, terminal, elapsed){
  const warehouse={x:5.1,y:3.55};
  const travel=(from,to,progress)=>[from.x+(to.x-from.x)*progress,from.y+(to.y-from.y)*progress];
  if(!terminal)return travel(vendor,warehouse,Math.max(0,Math.min(1,elapsed/1450)));
  if(elapsed<1250)return travel(terminal,vendor,Math.max(0,elapsed/1250));
  if(elapsed<1970)return [vendor.x,vendor.y];
  if(elapsed<3100)return travel(vendor,terminal,(elapsed-1970)/1130);
  return travel(terminal,warehouse,Math.min(1,(elapsed-3100)/1350));
}
function draw(t){
  if(district3D)return;
  if($('map').hidden){requestAnimationFrame(draw);return;}
  ctx.fillStyle='#e5f2d4';ctx.fillRect(0,0,2000,1000);
  const latest=world?.history[0];
  for(let x=0;x<27;x++)for(let y=0;y<17;y++){
    const street=y===4||y===11||x===7||x===12||x===17||x===23;
    tile(x,y,1,1,0,street?'#829e92':(x+y)%2?'#bbdca4':'#b1d49c','#ffffff17');
    if(y===4)tile(x+.17,y+.48,.55,.06,1,'#dce5cd');
  }
  const objects=[[9,()=>tower(t,latest)]];
  for(const o of Object.values(vendors))objects.push([o.x+o.y+1,()=>vendorBuilding(o)]);
  for(const o of Object.values(carriers))objects.push([o.x+o.y+2,()=>{
    block(o.x,o.y,3,2,58,0,o.color,'#edf1e9','#a1b4b2');
    block(o.x+.17,o.y+2,2.65,.08,29,4,'#718784','#53706e','#7d9592');
  }]);
  for(const [x,y] of [[1,1],[2,8],[6,1],[19,2.7],[20.5,6.5],[8,9],[13.1,9.2]])objects.push([x+y,()=>tree(x,y)]);
  if(latest?.shipment==='shipping'){
    const shipments=latest.shipments?.length?latest.shipments:[{vendor:latest.vendor}];
    for(const shipment of shipments){
      const start=vendors[shipment.vendor],terminal=carriers[shipment.route?.carrier];
      if(!start)continue;
      const elapsed=window.matchMedia?.('(prefers-reduced-motion: reduce)').matches?4450:t-movement;
      const [x,y]=fallbackTruckPosition(start,terminal,elapsed);
      objects.push([x+y,()=>{block(x,y,.7,.36,18,0,terminal?.color??'#fff3bd','#ebd687','#b7823c');block(x-.26,y,.26,.36,12,0,'#6fadd4','#568dad','#426d97')}]);
    }
  }
  objects.sort((a,b)=>a[0]-b[0]).forEach(([,paint])=>paint());
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);

async function api(path,method='GET',payload){
  const options={method,headers:{},cache:'no-store'};
  const auth=controlSession();
  if(auth?.token)options.headers.Authorization='Bearer '+auth.token;
  if(payload!==undefined){
    options.headers['Content-Type']='application/json';
    options.body=JSON.stringify(payload);
  }
  const response=await fetch(path,options);
  if(response.status===404&&path==='/api/reset/auto')throw new Error(autoUnavailable);
  const result=await response.json();
  const simulationAction=path.startsWith('/api/reset/')||path.startsWith('/api/step/')||path==='/api/simulation/control';
  if(response.status===401||(response.status===403&&simulationAction&&auth?.user?.role==='simulator_admin')){
    sessionStorage.removeItem('biz.demo.auth');
    try{
      const shared=JSON.parse(sessionStorage.getItem('toweragent.auth')??'null');
      if(shared?.token===auth?.token)sessionStorage.removeItem('toweragent.auth');
    }catch{}
    simulationControls();
  }
  if(!response.ok)throw new Error(result.error||'Simulasi gagal dimuat. Coba lagi.');
  return result;
}
function line(name,value){return '<div class="line"><span>'+esc(name)+'</span><strong>'+esc(value)+'</strong></div>'}
function companyOnline(name){return world?.company_availability?.[name]!==false}
function companySlug(name){
  return models?.company_policy?.pages?.[name]?.split('/').filter(Boolean)[0];
}
function renderCompanySwitches(){
  const switches=$('map-company-switches');
  const names=[...Object.keys(vendors),...Object.keys(carriers)];
  const signature=JSON.stringify(names.map(name=>[name,companyOnline(name)]));
  if(switches.dataset.availability===signature)return;
  switches.dataset.availability=signature;
  switches.innerHTML=names.filter(companySlug).map(name=>'<div><span>'+esc(name)+'</span>'+
    '<button type="button" data-company-toggle="'+esc(name)+'" aria-pressed="'+!companyOnline(name)+'">'+
    (companyOnline(name)?'Online · Tutup':'Offline · Buka')+'</button></div>').join('');
}
async function toggleCompany(name){
  const slug=companySlug(name);
  if(!slug||busy)return;
  openFloorWorkspace($('room-company-offline'),'company:'+slug);
}
$('map-company-switches').onclick=event=>{
  const button=event.target.closest('[data-company-toggle]');
  if(button)toggleCompany(button.dataset.companyToggle);
};
function activeShipments(event){
  if(event?.shipment!=='shipping')return '';
  const shipments=(event.shipments??[]).filter(order=>order.route?.carrier);
  if(!shipments.length)return '';
  const rows=shipments.map(order=>'<li><div><strong>'+esc(order.route.carrier)+'</strong>'+(Number.isFinite(order.quantity)?'<span>'+esc(order.quantity)+' unit</span>':'')+'</div>'+
    '<p>Terminal → Jemput di '+esc(order.vendor)+' → Gudang BIZ</p></li>');
  return '<section class="active-shipments" aria-label="Kiriman aktif"><h3>Penjemputan dan pengantaran</h3><ul>'+rows.join('')+'</ul></section>';
}
function supplierFacts(supplier){
  if(!supplier)return '';
  return '<div class="supplier-stock">'+Object.entries(supplier.stock??{}).map(([product,quantity])=>
    '<span>'+esc(productLabel(product))+' · '+esc(amount(quantity))+' unit</span>').join('')+'</div>'+
    line('Kapasitas tersedia',amount(supplier.capacity_remaining??supplier.capacity??0)+' unit')+
    line('Estimasi kirim simulasi',supplier.lead_days==null?'Belum dikutip':amount(supplier.lead_days)+' hari')+
    line('Skor risiko model',supplier.late_probability==null?'Belum dikutip':percent(supplier.late_probability));
}

const supplyOrderStatus={
  reserved:'Dana dicadangkan',
  packing:'Dikemas',
  shipping:'Dikirim',
  inspected:'Sudah diperiksa',
  invoice_hold:'Faktur ditahan',
  corrected:'Faktur dikoreksi',
  paid:'Dibayar',
};

function supplyOrderCard(order){
  const status=supplyOrderStatus[order.status]??'Direncanakan';
  const reference=[order.id,status].filter(Boolean).join(' · ');
  const route=order.route;
  return '<article class="supply-order">'+
    '<strong>'+esc(order.vendor)+' · '+esc(amount(order.quantity))+' unit</strong>'+
    (order.product?'<small>'+esc(productLabel(order.product))+'</small>':'')+
    '<small>'+esc(reference)+'</small>'+
    (order.goods_cost!=null?line('Biaya barang',rupiah(order.goods_cost)):'')+
    (order.freight!=null?line('Ongkir',rupiah(order.freight)):'')+
    (order.invoice!=null?line('Total faktur',rupiah(order.invoice)):'')+
    (route?.carrier?line('Pengangkut',route.carrier):'')+
    (route?line('Layanan',route.name)+line('Rute',(route.path??[]).slice(1).join(' → ')):'')+
    (order.arrival_day==null?'':line('Perkiraan tiba','Hari '+amount(order.arrival_day)))+
    (order.deadline_day==null?'':line('Tenggat','Hari '+amount(order.deadline_day)))+
    (order.received_quantity==null?'':line('Layak jual / rusak',amount(order.received_quantity)+' / '+amount(order.damaged_quantity??0)+' unit'))+
    '</article>';
}

function renderSuppliers(){
  const suppliers=Object.entries(world.suppliers??{});
  $('supplier-section').hidden=suppliers.length===0;
  if(!suppliers.length)return;
  $('supplier-day').textContent='Hari simulasi '+amount(world.day??0);
  $('supplier-context').textContent='Stok dan kapasitas mengikuti kondisi simulasi. Jadwal dan skor risiko memakai acuan pengiriman komoditas kesehatan. Skor belum dikalibrasi atau divalidasi untuk pengiriman elektronik.';
  $('supplier-list').innerHTML=suppliers.map(([name,supplier])=>'<article class="supplier-item"><h3><button data-supplier="'+esc(name)+'">'+esc(name)+'</button></h3>'+
    supplierFacts(supplier)+(supplier.source_vendor?'<p class="supplier-source">Acuan pemasok · '+esc(supplier.source_vendor)+'</p>':'')+'</article>').join('');
  const current=world.case?.orders;
  const orders=current?.length?current:world.last_purchase?.orders??[];
  $('supply-orders').innerHTML=orders.length
    ?'<h3>Pembagian pesanan dan kiriman</h3><div class="supply-order-list">'+orders.map(supplyOrderCard).join('')+'</div>'
    :'';
}
if($('supplier-list'))$('supplier-list').onclick=event=>{
  const button=event.target.closest('[data-supplier]');
  if(button&&vendors[button.dataset.supplier])selectDistrictBuilding(button.dataset.supplier);
};

function vendorFromEvent(event){
  return event?.meeting?.vendor||event?.vendor||event?.inspection?.vendor;
}

function renderLiveScene(latest){
  if(paintedTick===world.tick&&paintedRun===world.run_id)return;
  paintedTick=world.tick;
  paintedRun=world.run_id;
  movement=performance.now();

  const panel=$('live-scene');
  const activity=liveSceneEvent(world,latest);
  panel.hidden=!activity;
  if(!activity){panel.replaceChildren();delete panel.dataset.activity;return;}
  const signature=JSON.stringify([world.run_id,activity]);
  if(panel.dataset.activity===signature)return;
  panel.dataset.activity=signature;
  if(activity.carrier_quote)panel.innerHTML=carrierNegotiationScene(activity.carrier_quote);
  else if(activity.meeting)panel.innerHTML=negotiationScene({company:'PT. Biz Indonesia Market',...activity.meeting});
  else if(activity.inspection&&activity.shipment==='delivered')panel.innerHTML=shippingScene('delivered',activity.inspection.vendor,activity);
  else if(activity.inspection)panel.innerHTML=inspectionScene(activity);
  else panel.innerHTML=shippingScene(activity.shipment,
    activity.shipments?.length>1?'Kiriman pemasok':activity.vendor)+activeShipments(activity);
}

function renderDistrictMarkers(latest){
  const empty=world.products.some(p=>!p.units);
  const allEmpty=world.products.every(p=>!p.units);
  const showroomFloor=$('biz-tower-floors').querySelector('[data-floor="seller"]');
  if(showroomFloor)showroomFloor.dataset.empty=String(empty);

  const activeCompanies=new Set([floorForAgent(world.scene),vendorFromEvent(latest),latest?.inspection?.carrier]);
  for(const order of latest?.shipments??[]){
    activeCompanies.add(order.vendor);
    activeCompanies.add(order.route?.carrier);
  }
  for(const button of $('markers').children){
    const key=button.dataset.role,o=offices[key]||vendors[key]||carriers[key];
    if(!o)continue;
    button.classList.toggle('selected',key===selected);
    button.classList.toggle('current',activeCompanies.has(key));
    button.classList.toggle('empty',key==='seller'&&empty);
    const offline=!offices[key]&&!companyOnline(key);
    button.classList.toggle('company-offline',offline);
    const label=(o.level!==undefined?'L'+(o.level+1)+' · ':'')+o.name+
      (offline?' · OFFLINE':key==='seller'&&empty?(allEmpty?' · STOK KOSONG':' · Ada model habis'):'');
    const shortLabel=o.level!==undefined?'L'+(o.level+1):(carriers[key]?'K':'V')+(o.index+1)+(offline?' · Tutup':'');
    button.innerHTML='<span class="marker-full">'+esc(label)+'</span><span class="marker-short" aria-hidden="true">'+esc(shortLabel)+'</span>';
    button.setAttribute('aria-label',label);
    button.title=label;
    button.setAttribute('aria-pressed',key===selected);
  }
}

function renderAgentInspector(){
  if(!offices[selected]&&!vendors[selected]&&!carriers[selected])selected='stock';
  const vendor=vendors[selected];
  const carrier=carriers[selected];
  const role=vendor?'vendor':carrier?'procurement':selected;
  const building=vendor||carrier||offices[selected];
  const agent=(role==='director'?['Direktur BIZ','Keputusan manusia']:models.roles[role])??['Agen','Aktivitas simulasi'];
  const event=world.history.find(entry=>{
    if(carrier){
      return entry.shipments?.some(order=>order.route?.carrier===selected)||entry.inspection?.carrier===selected;
    }
    if(vendor){
      return entry.meeting?.vendor===selected||entry.vendor===selected||entry.inspection?.vendor===selected||
        entry.shipments?.some(order=>order.vendor===selected);
    }
    return entry.role===role;
  });
  const agentModel=models.benchmark.agents[role];
  const supplier=vendor&&world.suppliers?.[selected];
  const offers=world.case?.offers;
  const inspector=$('inspector');
  inspector.innerHTML='<h2>'+esc(building.name)+'</h2><p>'+esc(carrier?'Terminal dan pengiriman ke Gudang BIZ':vendor?building.floors+' lantai · pemasok elektronik':agent[1])+'</p>'+
    '<div class="decision">'+(event?'<strong>'+esc(event.title)+'</strong><p>'+esc(event.detail)+'</p>':'<p>Menunggu giliran agen.</p>')+'</div>'+
    (agentModel?'<small>Model utama · '+esc(agentModel.main)+'</small>':'')+
    (event?.prediction?'<p>Prediksi: '+esc(event.prediction)+'</p><details><summary>Masukan model</summary>'+
      Object.entries(event.features??{}).map(([n,v])=>line(n,moneyFeatures.has(n)?rupiah(v):amount(v))).join('')+'</details>':'')+
    (supplier?'<div class="decision"><strong>Kondisi pemasok</strong>'+supplierFacts(supplier)+'</div>':'')+
    (offers?.length?'<details><summary>Hasil penawaran ('+offers.length+' / '+Object.keys(vendors).length+')</summary>'+
      offers.map(o=>line(o.vendor,o.accepted?'Sepakat':'Gagal sepakat')).join('')+'</details>':'');
  if(simulatorAccount()&&typeof refreshInspectorMemory==='function'){
    inspector.insertAdjacentHTML('beforeend','<div id="inspector-memories"></div>');
    refreshInspectorMemory(role,world.tick,$('inspector-memories'));
  }
}

function renderStoreStatus(){
  const shelves=$('shelves');
  const previous=new Map([...shelves.querySelectorAll('.shelf-group')].map(group=>[group.dataset.category,group.open]));
  const categories=new Map();
  for(const product of world.products){
    const category=productCategory(product);
    if(!categories.has(category))categories.set(category,[]);
    categories.get(category).push(product);
  }
  shelves.innerHTML=[...categories].map(([category,products],index)=>
    '<details class="shelf-group" data-category="'+esc(category)+'"'+((previous.get(category)??index===0)?' open':'')+'><summary>'+esc(category)+' · '+products.filter(product=>product.units>0).length+'/'+products.length+' model tersedia</summary>'+
    products.map(product=>line(product.display_name??product.name,(product.units?product.units+' unit':'STOK KOSONG')+' · '+productPriceLabel(product))).join('')+'</details>').join('');
  const holds=Object.entries(world.restock_holds??{});
  $('restock-holds').hidden=holds.length===0;
  $('restock-hold-lines').innerHTML=holds.map(([product,hold])=>'<div class="decision">'+
    line(productLabel(product),amount(hold.quantity)+' unit')+
    line('Status','Menunggu dana pengadaan')+'</div>').join('');
}

function renderCustomerOrders(){
  const pending=roomOrders(world);
  const recent=(world.customer_results??[])
    .filter(customer=>customer.status!=='Menunggu stok'&&!pending.some(order=>order.id===customer.id))
    .slice(0,5);
  const pendingOrders=pending.map(order=>line('Pelanggan '+order.id,order.quantity+' × '+productLabel(order.product)+' · '+order.status));
  const recentOrders=recent.map(order=>line('Pelanggan '+order.id,productLabel(order.product)+' · '+order.status));
  $('customers').innerHTML=(pendingOrders.length?'<div class="customer-list">'+pendingOrders.join('')+'</div>':'<p>Antrean kosong.</p>')+
    (recentOrders.length?'<details><summary>Hasil terakhir</summary>'+recentOrders.join('')+'</details>':'');
}

function render(next){
  if(next)world=next;
  if(!world||!models)return;
  district3D?.update(world);
  const mode=activeMode(world);
  const opening=world.scenario?.label??openingLabels[world.opening]??openingLabels[mode];
  $('scenario-current').textContent=[mode==='auto'?'Sesi otomatis':'Sesi uji',opening&&'Awal '+opening].filter(Boolean).join(' · ');
  renderScenarioGuide();
  const latest=world.history[0];
  renderLiveScene(latest);
  $('clock').textContent=world.calendar?'Hari '+world.day+' · '+world.calendar.time+' · '+(world.calendar.store_open?'Toko buka':'Toko tutup'):'Giliran '+world.tick;
  if(document.body)document.body.dataset.light=world.calendar?.daylight===false?'night':'day';
  renderCompanySwitches();
  renderDistrictMarkers(latest);
  if($("inspector"))renderAgentInspector();
  if($("shelves"))renderStoreStatus();
  if($("customers"))renderCustomerOrders();
  renderInterior();
  if($("supplier-section"))renderSuppliers();
  $('history').innerHTML=world.history.slice(0,historyExpanded?20:3).map(e=>'<li><small>Giliran '+e.tick+'</small><div><strong>'+esc(e.title)+'</strong> · '+esc(models.roles[e.role]?.[0]??'Simulasi')+'<p>'+esc(e.detail)+'</p></div></li>').join('')||'<li>Menunggu giliran pertama.</li>';
  if(!$('control-tower').hidden&&typeof refreshControlTower==='function')refreshControlTower();
  simulationControls();
}
function evaluationValue(value,metric){
  return !Number.isFinite(value)?'—':metric==='MAE'?amount(value)+' unit':percent(value);
}
function evaluationGap(train,validation,metric){
  if(!Number.isFinite(train)||!Number.isFinite(validation))return 'Belum tersedia';
  const gap=metric==='MAE'?validation-train:100*(train-validation);
  return (gap>0?'+':'')+amount(gap)+(metric==='MAE'?' unit':' poin');
}
function benchmark(){
  const tasks=models.predictive_models?.tasks??{};
  const titles={demand:'Prakiraan permintaan',late:'Risiko terlambat',damage:'Risiko rusak',response:'Respons negosiasi',priority:'Prioritas pemasok'};
  const names={GradientBoostingRegressor:'Gradient Boosting',LogisticRegression:'Logistic Regression',KNeighborsClassifier:'KNN',SVC:'SVM'};
  const taskRows=Object.entries(tasks).map(([key,row])=>{
    const metric=row.metric==='MAE'?'MAE':'balanced_accuracy';
    const baseline=metric==='MAE'?row.test_mean7_mae:row.baseline_test_balanced;
    return '<tr><td><strong>'+esc(titles[key]??key)+'</strong><small>'+esc(names[row.algorithm]??row.algorithm)+'</small></td><td><span class="evaluation-metric">'+(metric==='MAE'?'MAE ↓':'Balanced accuracy ↑')+'</span></td>'+['train','validation','test'].map(split=>'<td>'+esc(evaluationValue(row[split],metric))+'</td>').join('')+'<td>'+esc(evaluationGap(row.train,row.validation,metric))+'</td><td>'+esc(evaluationValue(baseline,metric))+'<small>'+(metric==='MAE'?'Rata-rata 7 hari':'Selalu kelas mayoritas latih')+'</small></td></tr>';
  }).join('');
  const ruleCards=Object.entries(models.benchmark.agents).map(([role,data])=>{
    const rows=Object.entries(data.candidates).sort(([a,x],[b,y])=>(a===data.main?-1:b===data.main?1:y.validation-x.validation));
    return '<section class="card evaluation-rule-card"><h3>'+esc(models.roles[role][0])+'</h3><p>'+esc(models.roles[role][1])+'</p><div class="evaluation-scroll"><table class="metrics"><thead><tr><th>Metode</th><th>Latih</th><th>Validasi</th><th>Uji</th></tr></thead><tbody>'+rows.map(([name,row])=>'<tr class="'+(name===data.main?'main':'')+'"><td>'+esc(name)+(name===data.main?'<small>Pilihan benchmark</small>':'')+'</td><td>'+evaluationValue(row.train,'balanced_accuracy')+'</td><td>'+evaluationValue(row.validation,'balanced_accuracy')+'</td><td>'+evaluationValue(row.balanced,'balanced_accuracy')+'</td></tr>').join('')+'</tbody></table></div><p class="evaluation-baseline">Pembanding tanpa pembelajaran: '+evaluationValue(data.baseline_test_balanced,'balanced_accuracy')+' balanced accuracy pada data uji.</p></section>';
  }).join('');
  $('benchmark').innerHTML='<section class="card evaluation-overview"><p class="evaluation-eyebrow">EVALUASI MODEL</p><h2>Prediksi untuk perencanaan pembelian</h2><p>Bandingkan latih, validasi, dan uji pada tugas serta metrik yang sama. Skor berikut berasal dari skenario elektronik sintetis, belum validasi transaksi nyata.</p><div class="evaluation-legend"><span><strong>MAE ↓</strong> Rata-rata kesalahan jumlah; lebih kecil lebih baik.</span><span><strong>Balanced accuracy ↑</strong> Rata-rata recall tiap kelas; lebih besar lebih baik.</span><span><strong>Baseline</strong> Pembanding sederhana tanpa pembelajaran, bukan skor training.</span></div><div class="evaluation-scroll"><table class="metrics evaluation-table"><thead><tr><th>Tugas / algoritme</th><th>Metrik</th><th>Latih</th><th>Validasi</th><th>Uji</th><th>Celah latih–validasi</th><th>Pembanding uji</th></tr></thead><tbody>'+taskRows+'</tbody></table></div><p class="evaluation-note">Celah skor membantu meninjau generalisasi; skor berdekatan tidak membuktikan model bebas overfitting atau kebocoran data. Untuk klasifikasi, celah ditulis dalam poin persentase; untuk MAE, dalam unit.</p></section><details class="evaluation-rules"><summary><span>Benchmark meniru aturan bisnis</span><small>'+Object.keys(models.benchmark.agents).length+' peran · semua skor memakai balanced accuracy</small></summary><p class="evaluation-note">Label pada benchmark ini dibuat dari aturan stok, harga, kas, dan kapasitas. Skor 100% menunjukkan kecocokan dengan aturan sintetis tersebut; bukan akurasi forecasting atau bukti performa perusahaan nyata.</p><div class="evaluation-rule-grid">'+ruleCards+'</div></details>';
  const supplier=models.supplier_model;
  const panel=$('supplier-benchmark');
  panel.hidden=!supplier?.late?.test||!supplier?.lead?.test;
  if(panel.hidden)return;
  const risk=supplier.late.test,lead=supplier.lead.test,parts=supplier.split?.partitions??[];
  const source=supplier.dataset??{};
  const url=/^https:\/\/www\.kaggle\.com\/datasets\//.test(source.kaggle_url??'')?source.kaggle_url:null;
  panel.innerHTML='<h2>Benchmark historis pengiriman · domain kesehatan</h2><p class="evaluation-note">Eksperimen historis terpisah dari model elektronik di atas. CatBoost dipertahankan sebagai pembanding; hasilnya belum divalidasi untuk elektronik.</p><p>'+(url?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(source.title??'Dataset Kaggle pemasok')+'</a>':esc(source.title??'Riwayat pemasok'))+
    ' · '+esc(amount(supplier.cleaning?.source_rows??0))+' baris sumber. Riwayat pengiriman komoditas kesehatan digunakan sebagai acuan simulasi elektronik.</p>'+
    '<p class="supplier-partitions">'+parts.map(part=>esc(({train:'Latih',validation:'Validasi',test:'Uji'})[part.name]??part.name)+' '+esc(amount(part.rows))).join(' · ')+'</p>'+
    '<div class="supplier-evaluation"><div><h3>Risiko terlambat · CatBoost</h3><table class="metrics"><thead><tr><th>Ukuran uji</th><th>Model</th><th>Pembanding</th></tr></thead><tbody>'+
    '<tr><td>Balanced accuracy</td><td>'+percent(risk.balanced_accuracy)+'</td><td>'+percent(risk.baseline_balanced_accuracy)+'</td></tr>'+
    '<tr><td>Akurasi</td><td>'+percent(risk.accuracy)+'</td><td>'+percent(risk.baseline_always_on_time_accuracy)+'</td></tr>'+
    '<tr><td>Precision terlambat</td><td>'+percent(risk.precision)+'</td><td>—</td></tr>'+
    '<tr><td>Recall terlambat</td><td>'+percent(risk.recall)+'</td><td>—</td></tr></tbody></table><p>Pembanding selalu menebak tepat waktu. Kejadian terlambat jarang; periksa precision dan recall bersama akurasi.</p></div>'+
    '<div><h3>Waktu kirim · '+esc(supplier.lead.selected_model==='ScheduledBaseline'?'jadwal sebagai acuan':'CatBoost residual')+'</h3>'+line('MAE uji yang dipakai',amount(lead.mae_days)+' hari')+
    line('MAE model regresi',amount(lead.residual_model_mae_days)+' hari')+line('MAE jadwal acuan',amount(lead.baseline_scheduled_mae_days)+' hari')+
    '<p>MAE lebih kecil lebih baik. Metode waktu dipilih dari validasi. Waktu historis dibagi 30 dan dibatasi 1–12 hari untuk simulasi; akurasinya belum diuji pada elektronik.</p></div></div>';
  panel.innerHTML='<details class="evaluation-historical"><summary>Eksperimen historis pengiriman · domain kesehatan</summary>'+panel.innerHTML+'</details>';
}
function controlSession(){
  for(const key of ['biz.demo.auth','toweragent.auth']){
    try{
      const auth=JSON.parse(sessionStorage.getItem(key)??'null');
      if(auth?.token)return auth;
    }catch{}
  }
  return null;
}
function simulatorAccount(){
  const auth=controlSession();
  return auth?.user?.role==='simulator_admin'&&!auth.user.must_change_password;
}
function schedule(){
  clearTimeout(timer);
  if(!playing||!models||document.hidden)return;
  timer=setTimeout(advance,Math.min(2000,world?.simulation?.interval_ms??2000));
}
function pause(){playing=false;clearTimeout(timer);$('play').textContent='▶ Lanjutkan tampilan'}
function simulationControls(){
  const admin=simulatorAccount();
  if($('simulation-settings'))$('simulation-settings').hidden=false;
  if($('runtime-status'))$('runtime-status').textContent=world?.simulation?.running===false?'Dunia dijeda':'Dunia berjalan';
  $('reset').hidden=false;
  $('scenario').disabled=false;
  $('pace').disabled=false;
  $('demo-toggle').textContent=world?.simulation?.running===false?'Jalankan dunia':'Jeda dunia';
  $('demo-controls-open').textContent=admin?'Akun simulator · aktif':'Akses kontrol';
  $('step').textContent=admin?'Satu giliran (saat server dijeda)':'Segarkan tampilan';
  $('play').textContent=playing?'⏸ Jeda tampilan':'▶ Lanjutkan tampilan';
  for(const id of ['demo-toggle','demo-step','reset'])$(id).disabled=demoBusy;
}
async function runDemoAction(action){
  if(demoBusy||!models)return;
  demoBusy=true;simulationControls();
  try{
    if(activePoll)await activePoll;
    await action();
  }catch(error){$('error').textContent=error.message;}
  finally{demoBusy=false;simulationControls();}
}
async function change(path,payload,autoSelect=true){
  if(busy||!models)return;
  busy=true;$('step').disabled=true;$('reset').disabled=true;$('error').textContent='';
  try{
    const next=await api(path,'POST',payload),e=next.history[0];
    if(autoSelect&&followActivity){
      const supplier=vendorFromEvent(e);
      selected=e?.role==='vendor'?(Object.hasOwn(vendors,supplier)?supplier:'procurement'):floorForAgent(next.scene);
    }
    render(next);
    return true;
  }catch(e){
    if(payload!==undefined)throw e;
    pause();$('error').textContent=e.message;
  }
  finally{busy=false;$('step').disabled=false;simulationControls()}
}
async function advance(){
  if(busy){schedule();return}
  busy=true;
  try{
    activePoll=api('/api/world');
    const next=await activePoll;
    if(next.tick!==world?.tick||next.run_id!==world?.run_id||JSON.stringify(next.company_availability)!==JSON.stringify(world?.company_availability))render(next);
    else{world.simulation=next.simulation;simulationControls();}
    $('error').textContent=next.simulation?.last_error?'Waktu server dijeda: '+next.simulation.last_error:'';
  }catch(error){$('error').textContent=error.message}
  finally{activePoll=null;busy=false;schedule()}
}
let followActivity=true;
let historyExpanded=false;
$('history-more').onclick=()=>{historyExpanded=!historyExpanded;$('history-more').textContent=historyExpanded?'Ringkas aktivitas':'Lihat aktivitas lainnya';render();};
function markers(){
 for(const [key,o] of Object.entries({...offices,...vendors,...carriers})){
   const button=document.createElement('button');
   const position=o.level===undefined?project(o.x+.8,o.y+.8,o.floors*31+20):project(o.x+.68,o.y+3,o.level*62+31);
   button.className='office'+(o.level!==undefined?' floor-marker':carriers[key]?' carrier-marker':'');
   button.dataset.role=key;button.style.left=position[0]/20+'%';button.style.top=position[1]/10+'%';
   button.textContent=o.name;button.onclick=()=>selectDistrictBuilding(key);
   $('markers').append(button);
 }
}
$('step').onclick=async()=>{if(simulatorAccount()){await demoSingleStep()}else await advance()};
$('play').onclick=()=>{if(playing){pause();return}playing=true;followActivity=true;$('play').textContent='⏸ Jeda tampilan';advance()};
$('pace').onchange=async()=>{
  if(!simulatorAccount()){openDemoControls(()=>$('pace').onchange());return;}
  try{world.simulation=await api('/api/simulation/control','POST',{interval_ms:Number($('pace').value)});schedule();}
  catch(error){$('error').textContent=error.message}
};
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearTimeout(timer);else if(playing)advance()});
function updateDistrictZoom(value){
  districtZoom=value;
  const label=$('map-zoom-value');
  const text=Math.round(value*100)+'%';
  if(label.textContent!==text)label.textContent=text;
}
$('map-zoom-in').onclick=()=>district3D?.setZoom(districtZoom+.15);
$('map-zoom-out').onclick=()=>district3D?.setZoom(districtZoom-.15);
$('map-zoom-reset').onclick=()=>district3D?.resetView();
$('map-auto-rotate').onclick=()=>district3D?.setAutoRotate($('map-auto-rotate').getAttribute('aria-pressed')!=='true');
$('map-follow-truck').onclick=()=>district3D?.setFollowTruck($('map-follow-truck').getAttribute('aria-pressed')!=='true');
const towerMarker=$('biz-tower-marker');
const towerBadge=$('biz-tower-badge');
const towerFloors=$('biz-tower-floors');
let towerPinned=false;
function showTowerFloors(open){
  towerFloors.hidden=!open;
  towerBadge.setAttribute('aria-expanded',String(open));
}
towerBadge.onclick=()=>{towerPinned=!towerPinned;showTowerFloors(towerPinned)};
towerMarker.addEventListener('pointerenter',event=>{if(event.pointerType==='mouse')showTowerFloors(true)});
towerMarker.addEventListener('pointerleave',()=>{
  if(!towerPinned&&!towerMarker.contains(document.activeElement))showTowerFloors(false);
});
towerMarker.addEventListener('focusout',event=>{
  if(!towerPinned&&!towerMarker.contains(event.relatedTarget))showTowerFloors(false);
});
towerMarker.addEventListener('keydown',event=>{
  if(event.key==='Escape'){towerPinned=false;showTowerFloors(false);towerBadge.focus()}
});
towerFloors.onclick=event=>{
  const control=event.target.closest('[data-floor]');
  if(!control)return;
  towerPinned=false;
  showTowerFloors(false);
  selectDistrictBuilding(control.dataset.floor);
};
$('reset').onclick=async()=>{
  if(!models)return;
  if(!simulatorAccount()){openDemoControls(()=>$('reset').onclick());return;}
  const scenario=$('scenario').value;
  if(scenario==='auto'&&Array.isArray(models.scenarios)&&!models.scenarios.includes(scenario)){
    pause();
    $('error').textContent=autoUnavailable;
    return;
  }
  if(!confirm('Mulai ulang stok, kas, dan riwayat simulasi?'))return;
  await runDemoAction(async()=>{
    pause();followActivity=true;
    if(await change('/api/reset/'+scenario)){
      if(world.simulation?.running===false)world.simulation=await api('/api/simulation/control','POST',{running:true});
      playing=true;simulationControls();schedule();
    }
  });
};

let demoContinuation=null, demoLoginSession=null;
function openDemoControls(continuation=null){
  const dialog=$('demo-controls');
  if(!dialog.showModal){$('error').textContent='Gunakan Kontrol demo untuk login sebagai simulator.';return;}
  demoContinuation=continuation;
  $('demo-login').hidden=!!simulatorAccount();
  $('demo-session').hidden=!simulatorAccount();
  $('demo-session-status').textContent='Admin Simulator aktif. Gunakan tombol di distrik untuk mulai ulang dan mengatur giliran.';
  $('demo-message').textContent='';
  if(!dialog.open)dialog.showModal();
}
async function demoSingleStep(){
  if(!simulatorAccount()){openDemoControls(demoSingleStep);return;}
  await runDemoAction(async()=>{
    if(world?.simulation?.running){
      world.simulation=await api('/api/simulation/control','POST',{running:false});
    }
    await change('/api/step/'+activeMode(world));
  });
}
$('demo-controls-open').onclick=()=>openDemoControls();
$('demo-controls-close').onclick=()=>$('demo-controls').close();
$('demo-step').onclick=demoSingleStep;
$('demo-toggle').onclick=async()=>{
  if(!simulatorAccount()){openDemoControls(()=>$('demo-toggle').onclick());return;}
  await runDemoAction(async()=>{
    world.simulation=await api('/api/simulation/control','POST',{running:world?.simulation?.running===false});
    simulationControls();
    await advance();
  });
};
$('demo-login').onsubmit=async event=>{
  event.preventDefault();
  const form=event.currentTarget, button=$('demo-login-submit');
  if(button.disabled)return;
  button.disabled=true;
  const password=form.elements.password.value;
  try{
    const endpoint=demoLoginSession?'/api/auth/password':'/api/auth/login';
    const payload=demoLoginSession?{current_password:password,new_password:form.elements.new_password.value}:
      {username:form.elements.username.value,password};
    const headers={'Content-Type':'application/json'};
    if(demoLoginSession)headers.Authorization='Bearer '+demoLoginSession.token;
    const response=await fetch(endpoint,{method:'POST',headers,body:JSON.stringify(payload)});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error??'Login gagal.');
    const session={token:data.token??demoLoginSession?.token,user:data.user};
    if(session.user?.role!=='simulator_admin')throw new Error('Gunakan akun Admin Simulator untuk kontrol demo.');
    if(session.user.must_change_password){
      demoLoginSession=session;
      $('demo-new-password-label').hidden=false;
      form.elements.new_password.required=true;
      form.elements.username.readOnly=true;
      button.textContent='Simpan password baru';
      $('demo-message').textContent='Ganti password awal. Isi password saat ini dan password baru.';
      return;
    }
    sessionStorage.setItem('biz.demo.auth',JSON.stringify(session));
    demoLoginSession=null;
    form.reset();
    $('demo-new-password-label').hidden=true;
    form.elements.new_password.required=false;
    form.elements.username.readOnly=false;
    button.textContent='Masuk & lanjutkan';
    simulationControls();
    $('demo-controls').close();
    const continuation=demoContinuation;
    demoContinuation=null;
    if(continuation)await continuation();
    else await advance();
  }catch(error){$('demo-message').textContent=error.message;}
  finally{
    form.elements.password.value='';form.elements.new_password.value='';
    button.disabled=false;
  }
};
$('demo-logout').onclick=async()=>{
  const auth=controlSession();
  try{
    if(auth?.token)await fetch('/api/auth/logout',{method:'POST',headers:{
      'Content-Type':'application/json',Authorization:'Bearer '+auth.token},body:'{}'});
  }finally{
    sessionStorage.removeItem('biz.demo.auth');
    try{
      const shared=JSON.parse(sessionStorage.getItem('toweragent.auth')??'null');
      if(shared?.token===auth?.token)sessionStorage.removeItem('toweragent.auth');
    }catch{}
    simulationControls();
    openDemoControls();
  }
};
$('demo-controls').addEventListener('close',()=>{
  demoLoginSession=null;
  const form=$('demo-login');
  form.elements.password.value='';form.elements.new_password.value='';
  form.elements.new_password.required=false;form.elements.username.readOnly=false;
  $('demo-new-password-label').hidden=true;
  $('demo-login-submit').textContent='Masuk & lanjutkan';
});
document.querySelectorAll('.tab').forEach(button=>button.onclick=()=>{
 document.querySelectorAll('.tab').forEach(b=>{
   b.classList.toggle('active',b===button);
   b.setAttribute('aria-pressed',b===button);
 });
 window.scrollTo(0,0);
 for(const id of ['world','models','control-tower'])$(id).hidden=id!==button.dataset.tab;
 if(button.dataset.tab==='control-tower')refreshControlTower();
 if(button.dataset.tab==='world'){
   district3D?.update(world);
   sceneSignature='';
   renderInterior();
 }else{
   room3D?.stop();
 }
});
document.addEventListener('DOMContentLoaded',async()=>{
 try{
  if(typeof roomOrders!=='function'||typeof renderInterior!=='function'||typeof roomJobs!=='function'
      ||typeof renderCompanyDashboard!=='function'||typeof negotiationScene!=='function'
      ||typeof shippingScene!=='function'||typeof inspectionScene!=='function'||typeof carrierQuoteScene!=='function'
      ||typeof carrierNegotiationScene!=='function'||typeof liveSceneEvent!=='function'){
    throw new Error('Berkas tampilan belum lengkap. Muat ulang halaman untuk melanjutkan.');
  }
  const [initial,metadata]=await Promise.all([api('/api/world'),api('/api/models')]);
  models=metadata;
  configureScenarioOptions(metadata);
  $('scenario').value=activeMode(initial);
  const names=[...new Set(initial.products.flatMap(p=>p.vendors.map(v=>v.name)))].sort();
  names.slice(0,vendorLots.length).forEach((name,i)=>{const [x,y,floors]=vendorLots[i];vendors[name]={name,x,y,floors,index:i,color:colors[i]}});
  Object.keys(models.company_policy?.carriers??{}).forEach((name,i)=>{
    const [x,y,color]=carrierLots[i];
    carriers[name]={name,x,y,color,floors:1,index:i};
  });
  markers();render(initial);benchmark();activateDistrict();simulationControls();
  if(playing){$('play').textContent='⏸ Jeda tampilan';schedule()}
 }catch(error){
  pause();
  $('error').textContent=error.message;
 }
},{once:true});
