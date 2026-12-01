const floorRooms = {
  director:{title:"Ruang Direktur",subtitle:"Direktur BIZ · keputusan manusia",color:"#b49b60",floor:"#e5ddcb",staff:[["Meninjau dan memutuskan rencana pengadaan BIZ.",3.02,3.78]]},
  seller:{title:'BIZ Store', subtitle:'Lobi pelanggan, booth Lenovo dan Epson, serta kasir', color:'#5099b1',floor:'#c9e0e8',
    staff:[['Melayani pelanggan, menjelaskan model, dan mengarahkan pembeli ke kasir.',11.7,7.2],
      ['Membawa barang layak jual yang diterima dari gudang ke booth sesuai model.',5.8,3.5],
      ['Memeriksa barang di kasir dan mencatat pembayaran pembeli.',2.5,10.17]]},
  stock:{title:'Gudang', subtitle:'Inventaris dan penerimaan barang', color:'#7394b9',floor:'#d0dbe6',
    staff:[['Memeriksa stok dan memicu permintaan restok.',7.9,2.5],['Mencocokkan barang masuk dengan pesanan pengadaan.',8.1,5.4],['Menata barang yang tersedia di rak.',3.5,4.4]]},
  finance:{title:'Keuangan', subtitle:'Kas, anggaran, dan laba pengadaan', color:'#947bc1',floor:'#ded6ea',
    staff:[['Memutuskan kelayakan dari kas bebas, anggaran, dan proyeksi laba.',3.5,2.5],['Memantau anggaran pengadaan dan dana yang dicadangkan.',7.5,2.9],['Memantau pembayaran saat barang diterima.',7.5,5.6]]},
  procurement:{title:'Pengadaan', subtitle:'Permintaan restok dan perbandingan pemasok', color:'#bc834f',floor:'#eddec8',
    staff:[['Mengundang dan membandingkan pemasok untuk restok.',3.5,2.5],['Membandingkan hasil penawaran final vendor.',7.5,2.9],['Menyiapkan rincian jumlah barang untuk pengadaan.',7.5,5.6]]},
  deal:{title:'Ruang negosiasi', subtitle:'Penawaran, tawar balik, dan kesepakatan', color:'#be797e',floor:'#ecd4d9',
    staff:[['Menilai tawaran dan batas harga pembeli.',4.2,4.2],['Mencatat nilai tawaran terakhir dan hasil pembicaraan.',8.1,4.6]]},
  vendor:{title:'Kantor vendor', subtitle:'Penawaran pemasok dan persiapan pesanan', color:'#608c73',floor:'#d6e4d6',
    staff:[['Menilai tawaran berdasarkan harga minimum dan kapasitas.',3.5,2.5],['Menyiapkan dan mengirim pesanan vendor.',7.5,5.6]]},
  carrier:{title:'Terminal logistik', subtitle:'Penjemputan di pemasok dan pengantaran ke Gudang BIZ',color:'#467787',floor:'#d7e7e9',
    staff:[['Memeriksa muatan, rute, dan jadwal pengiriman.',3.5,2.5],['Menjemput barang dan menyerahkannya ke gudang tujuan.',7.5,5.6]]},
};

let roomKey = null;
let sceneSignature = '';
let roomPerson = '';
let room3D;
let room3DLoading;
let roomRoster=[],roomRole='';
let fallbackClosing=null,fallbackCloseTimer;
const storeBooths = [
  {category:'Laptop',name:'Laptop Lenovo',x:10,z:4.7},
  {category:'Monitor',name:'Monitor Lenovo',x:17.2,z:8.5},
  {category:'Printer',name:'Printer Epson',x:16.9,z:2.6},
];
let selectedBooth='Laptop';
let procurementMeeting, procurementMeetingTimer;
const planBoardX=1.72, planBoardZ=5.91;

function showProcurementMeeting(role,state,replay=false){
  if(role!=='director'&&$('director-notice-board'))$('director-notice-board').hidden=true;
  clearTimeout(procurementMeetingTimer);
  const tools=$('floor-plan-tools');
  tools.hidden=!Object.hasOwn(floorAccounts,role);
  if(tools.hidden){
    procurementMeeting=null;
    return null;
  }
  if(role!=='procurement'){
    procurementMeeting=null;
    $('floor-plan-replay').hidden=true;
    $('floor-plan-activity').textContent='Data internal hanya tersedia melalui akun lantai '+floorAccounts[role][0]+'.';
    return null;
  }
  const review=state.procurement_review;
  $('floor-plan-replay').hidden=!review;
  if(!review){
    procurementMeeting=null;
    $('floor-plan-activity').textContent='';
    return null;
  }
  const key=state.run_id+'-'+review.start_tick;
  const now=performance.now();
  if(replay||procurementMeeting?.key!==key){
    procurementMeeting={key,started:now,generation:now,finished:null,
      done:!replay&&!['review','pending','queued','stale'].includes(review.state)&&state.tick-review.tick>4,replay};
  }
  const meeting=procurementMeeting;
  const result=procurementDecisionLabels[review.state];
  if(meeting.done){
    $('floor-plan-activity').textContent=review.state==='review'?'Menunggu keputusan Keuangan':result;
    return null;
  }
  const elapsed=now-meeting.started;
  const times=[2700,4600,6500];
  const labels=['Menuju meja rapat','Pengadaan menjelaskan hasil penawaran',
    review.state==='no_offer'?'Keuangan menyimak hasil perbandingan':'Keuangan meninjau kelayakan rencana'];
  let stage=times.findIndex(time=>elapsed<time);
  let text, delay;
  if(stage>=0){
    text=labels[stage];
    delay=times[stage]-elapsed;
  }else if(['review','pending','queued','stale'].includes(review.state)){
    stage=2;
    text=review.state==='review'?'Menunggu keputusan Keuangan':result;
  }else{
    meeting.finished??=now;
    const remaining=2900-(now-meeting.finished);
    if(remaining<=0){
      meeting.done=true;
      $('floor-plan-activity').textContent=result;
      return null;
    }
    stage=3;
    text=result;
    delay=remaining;
  }
  $('floor-plan-activity').textContent=text;
  if(delay!=null)procurementMeetingTimer=setTimeout(()=>renderInterior(),Math.ceil(delay)+10);
  return {stage,text,review,key:meeting.generation+'-'+stage,replay:stage===0&&meeting.replay};
}

function applyProcurementMeeting(staff,jobs,meeting){
  const {stage,review}=meeting;
  const procurementAction=stage===1?'Menjelaskan kebutuhan dan hasil penawaran':stage===0?'Menuju meja rapat':'Menyimak Keuangan';
  jobs['staff-0']={kind:stage===1?'talk':stage===0?'walk':'idle',label:procurementAction,
    from:[3.02,3.78],to:[4.45,5.22],facing:0,meeting:true};
  staff.push({id:'finance-visitor',name:'Agent Keuangan',job:'Agent Keuangan',role:'finance',
    task:'Memeriksa kas, anggaran, dan proyeksi laba sebelum PO.',uniform:floorRooms.finance.color,
    gender:'male',variant:7,x:10.25,y:8.18,called:stage===0});
  const unavailable=review.state==='no_offer';
  jobs['finance-visitor']={kind:stage===0?'walk':stage===1?'idle':stage===2||unavailable?'read':'talk',
    label:stage===0?'Masuk ruang rapat':stage===1?'Menyimak Pengadaan':stage===2?
      unavailable?'Meninjau hasil penawaran':'Memeriksa kas, anggaran, dan target laba':meeting.text,
    to:[5.03,6.97],facing:Math.PI,prop:'paper',meeting:true};
}

function selectStoreBooth(category){
  if(!storeBooths.some(booth=>booth.category===category))return;
  if(selectedBooth!==category){selectedBooth=category;renderInterior();}
  const dialog=$('booth-catalogue');if(!dialog)return;
  const products=(world?.products??[]).filter(p=>(p.category??p.name)===category);
  $('booth-catalogue-title').textContent='Booth '+category;
  $('booth-catalogue-summary').textContent=products.filter(p=>p.units>0).length+' dari '+products.length+' model tersedia. Pilih berdasarkan merek dan model berikut.';
  $('booth-catalogue-products').innerHTML=products.map(p=>'<article class="booth-product-card">'+(p.image?'<img src="'+esc(p.image)+'" alt="'+esc(p.display_name??p.name)+'" width="320" height="200">':'')+'<p class="booth-product-brand">'+esc(p.brand??p.display_name?.split(' ')[0]??category)+'</p><h3>'+esc(p.model??p.display_name??p.name)+'</h3><span class="booth-product-stock '+(p.units>0?'available':'empty')+'">'+(p.units>0?'Tersedia':'Habis')+'</span><strong>'+esc(productPriceLabel(p))+'</strong><small>SKU: '+esc(p.name)+'</small></article>').join('');
  const close=$('booth-catalogue-close');if(close)close.onclick=()=>dialog.close?.();
  if(!dialog.open)dialog.showModal?.();
}

function showRoomAgentTasks(id){
  const person=roomRoster.find(item=>item.id===id);
  if(!person||id.startsWith('customer-'))return;
  const dialog=$('agent-task-dialog');if(!dialog)return;
  const human=roomRole==='director'&&id==='staff-0';
  const job=person.job??person.name??'Petugas';
  const title=human?'Direktur BIZ':job.startsWith('Agent ')?job:'Agent '+job;
  let duties=person.duties??roomDuties[roomRole]?.[Number(id.match(/^staff-(\d+)$/)?.[1])];
  if(!duties&&id.startsWith('reception-'))duties=roomDuties.buyer[Number(id.slice(-1))];
  if(!duties&&id==='finance-visitor')duties=roomDuties.finance[0];
  if(!duties&&id==='visitor')duties=roomDuties.vendor[0];
  $('agent-task-kicker').textContent=human?'KEPUTUSAN MANUSIA':'TUGAS & TANGGUNG JAWAB AGEN';
  $('agent-task-title').textContent=title;
  $('agent-task-company').textContent=(person.company??(vendors[roomKey]||carriers[roomKey]?roomKey:'PT. Biz Indonesia Market'))+' · '+floorRooms[roomRole].title;
  $('agent-task-content').innerHTML='<p class="agent-task-purpose">'+esc(person.task)+'</p><ol>'+ (duties??[person.task]).map(task=>'<li>'+esc(task)+'</li>').join('')+'</ol>'+(human?'<p class="agent-human-note">Direktur adalah pengguna manusia yang memberikan keputusan akhir.</p>':'');
  $('agent-task-close').onclick=()=>dialog.close?.();
  if(!dialog.open)dialog.showModal?.();
}

function selectRoomPerson(id){
  if(!roomRoster.some(person=>person.id===id))return;
  roomPerson=id;
  // Opening a task is independent of the scene, path planning and live polling.
  showRoomAgentTasks(id);
  for(const container of [$('floor-drawing'),$('floor-roster')]){
    for(const button of container.querySelectorAll('[data-person]')){
      const chosen=button.dataset.person===id;
      button.classList.toggle('chosen',chosen);
      button.setAttribute('aria-pressed',String(chosen));
    }
  }
}

function roomPinText(person,role){
  const customer=person.id.startsWith('customer-');
  const badge=person.location==='Kasir'?'Kasir':person.intent==='consult'?'Tanya':person.intent==='browse'?'Lihat':person.location==='Antrean kasir'?'Antre':'';
  const staffBadge=person.jobMotion?.kind==='carry'?' · Restok':person.id==='staff-2'&&person.jobMotion?.kind==='scan'?' · Cek barang':'';
  return {
    label:customer?'#'+person.id.slice(9)+(badge?' · '+badge:''):person.job+(role==='seller'?staffBadge:''),
    task:person.jobMotion?.kind!=='idle'&&role!=='seller'?person.jobMotion?.label:'',customer,
  };
}

window.addEventListener?.('resize',()=>{
  if(!room3D&&roomKey){sceneSignature='';renderInterior();}
});

function syncRoomPins(container,people,role,position=false){
  const pins=new Map([...container.querySelectorAll('[data-person]')].map(pin=>[pin.dataset.person,pin]));
  const current=new Set(people.map(person=>person.id));
  for(const [id,pin] of pins)if(!current.has(id)){pin.remove();pins.delete(id);}
  const [width,height,minX]=roomView(role);
  for(const person of people){
    let pin=pins.get(person.id);
    if(!pin){
      pin=document.createElement('button');pin.type='button';pin.dataset.person=person.id;
      container.append(pin);pins.set(person.id,pin);
    }
    // Keep the actual button and its children alive between pointer-down and click.
    // Replacing them on every simulation update used to discard pending clicks.
    let name=pin.querySelector('.agent-pin-name'),task=pin.querySelector('.agent-pin-task');
    if(!name){
      name=document.createElement('span');name.className='agent-pin-name';
      task=document.createElement('small');task.className='agent-pin-task';
      pin.replaceChildren(name,task);
    }
    const text=roomPinText(person,role);
    if(name.textContent!==text.label)name.textContent=text.label;
    if(task.textContent!==text.task)task.textContent=text.task??'';
    task.hidden=!text.task;
    pin.className='floor-pin'+(person.id===roomPerson?' chosen':'');
    pin.hidden=!!person.offline;
    pin.setAttribute('aria-label',person.name);
    pin.setAttribute('aria-pressed',String(person.id===roomPerson));
    if(!text.customer){pin.setAttribute('aria-haspopup','dialog');pin.title='Lihat tugas '+person.job;}
    if(position){
      const [x,y]=roomPoint(...(person.jobMotion?.to??[person.x,person.y]),56);
      pin.style.left=100*(x-minX)/width+'%';pin.style.top=100*y/height+'%';
    }
  }
  return pins;
}

function loadRoom3D(){
  if(room3DLoading||typeof window==='undefined'||!window.WebGL2RenderingContext)return;
  room3DLoading=import('/room-3d.mjs').then(async({createRoom3D})=>{
    room3D=await createRoom3D();
    sceneSignature='';
    renderInterior();
  }).catch(error=>console.warn('Interior 2D digunakan.',error));
}

function roomOrders(state){
  const serving=state.phase==='seller'&&state.case?.id&&!state.case.restocked?state.case:null;
  const status=(order,active)=>{
    switch(order.visit_intent){
      case 'browse': return 'Lihat-lihat di booth';
      case 'consult': return active?'Bertanya kepada Penjual':'Menunggu Penjual di booth';
      case 'buy': return active?'Di kasir · cek barang':'Antre kasir';
      default: return active?'Sedang dilayani':'Antre di lobi';
    }
  };
  return [
    ...(serving?[{...serving,room:'seller',status:status(serving,true)}]:[]),
    ...(state.queue??[]).filter(c=>!c.restocked).map(c=>({...c,room:'buyer',status:status(c,false)})),
  ];
}

function roomAction(role,event){
  if(!event)return null;
  if(role==='carrier')return [event.inspection?'Serah terima dicatat':event.shipment==='shipping'?
    'Menjemput dan mengantar kiriman':'Menyiapkan rute dan jadwal penjemputan','▤',0];
  const inspectionActions={
    inspected:['Memeriksa jumlah dan kondisi barang','📦',1],
    invoice_hold:['Menahan pembayaran dan meminta koreksi','▥',2],
    invoice_corrected:['Mengirim faktur yang sudah dikoreksi','✉',0],
    paid:['Mencocokkan hasil pemeriksaan dan membayar faktur','▥',2],
  };
  if(event.inspection)return inspectionActions[event.inspection.state]??[event.title,'▥',0];
  const title=event.title;
  if(role==='buyer')return ['Menyambut pelanggan','🎫',0];
  if(role==='seller')return title==='Penjualan berhasil'?['Memindai barang dan mencetak struk','🧾',2]:['Memeriksa pesanan pelanggan','▤',0];
  if(role==='stock')return event.shipment==='delivered'?['Memindahkan kardus ke gudang','📦',1]:['Mengecek rak dan stok','▤',0];
  if(role==='finance')return [title==='Pembelian disetujui'?'Mencadangkan dana pengadaan':'Memeriksa kas dan anggaran','▥',0];
  if(role==='procurement')return title==='Permintaan penawaran'?['Mengirim permintaan ke vendor','✉',0]:['Membandingkan penawaran vendor','▥',1];
  if(role==='deal')return ['Bertukar penawaran di meja rapat','▤',0];
  if(event.shipment==='packing')return ['Mengemas pesanan','📦',1];
  if(event.shipment==='shipping')return ['Menyerahkan kardus untuk dikirim','📦',1];
  return ['Meninjau tawaran harga','▤',0];
}

function boothForProduct(products,key){
  const product=products.find(item=>item.name===key);
  const category=product?productCategory(product):key;
  return storeBooths.find(booth=>booth.category===category)??storeBooths[0];
}

function recentStoreReceipt(state){
  return state.history?.find(event=>state.tick-event.tick<=4 && event.inspection?.state==='inspected' && event.inspection.accepted>0);
}

function floorJobs(role,event,live,state){
  const {products}=state;
  if(role==='deal'&&state.negotiation){
    return roomJobs(role,{...event,meeting:state.negotiation},!roomOfficeClosed(state.calendar),products);
  }
  if(role!=='seller')return roomJobs(role,event,live,products);
  const jobs=roomJobs('seller',null,false,products);
  const reception=roomJobs('buyer',event,live&&event?.role==='buyer',products);
  jobs['reception-0']=reception['staff-0'];
  jobs['reception-1']=reception['staff-1'];
  if(jobs['reception-1'].to)jobs['reception-1'].to=[8.3,11.15];
  const active=roomOrders(state).find(order=>order.room==='seller');
  const consultation=active?.visit_intent==='consult'?active:null;
  if(consultation){
    const booth=boothForProduct(products,consultation.product);
    jobs['staff-0']={kind:'talk',to:[booth.x-.7,booth.z+1.53],facing:Math.PI/2,
      label:'Menjelaskan '+productLabel(consultation.product)+' ke Pelanggan '+consultation.id};
  }else if(active?.visit_intent==='buy'||active?.buy){
    jobs['staff-0']={kind:'talk',to:[4.6,8.25],facing:-Math.PI/2,label:'Mengarahkan Pelanggan '+active.id+' ke kasir'};
    jobs['staff-2']={kind:'scan',label:'Memeriksa '+productLabel(active.product)+' untuk Pelanggan '+active.id};
  }else if(live&&event?.title==='Penjualan berhasil'){
    jobs['staff-2']={kind:'scan',label:'Mencatat pembayaran dan mencetak struk'};
  }
  const received=recentStoreReceipt(state)?.inspection;
  if(received){
    const booth=boothForProduct(products,received.product);
    jobs['staff-1']={kind:'carry',to:[booth.x,booth.z+1.18],facing:Math.PI,
      prop:booth.category==='Laptop'?'laptop':'box',label:'Mengisi booth · '+received.accepted+' × '+productLabel(received.product)};
  }
  return jobs;
}

function roomPeople(role, room, state, currentEvent, roomIdentity=role) {
  const seed=[...roomIdentity].reduce((sum,letter)=>sum+letter.charCodeAt(0),0);
  const appearance=variant=>({variant,gender:variant%2?'female':'male'});
  const activeOrder = state.phase==='seller' && state.case?.id ? state.case : null;
  const staff = room.staff.map(([task,x,y],i)=>({
    ...appearance(seed+i),
    id:'staff-'+i,name:roomRoleNames[role][i],job:roomRoleNames[role][i],task,duties:roomDuties[role]?.[i],x,y,
    live:i===0 && role!=='buyer',
  }));
  if(role==='seller'){
    staff.push(
      {...appearance(seed+3),id:'reception-0',name:roomRoleNames.buyer[0],job:roomRoleNames.buyer[0],
        task:'Mencatat kedatangan pelanggan dan mengarahkan antrean.',x:6.2,y:12.77},
      {...appearance(seed+4),id:'reception-1',name:roomRoleNames.buyer[1],job:roomRoleNames.buyer[1],
        task:'Membantu pelanggan memilih model di booth.',x:7.6,y:11.02},
    );
  }
  const negotiation=Object.hasOwn(state,'negotiation')?state.negotiation:currentEvent?.meeting;
  if(role==='deal' && negotiation?.vendor)staff.push({
    ...appearance([...negotiation.vendor].reduce((sum,letter)=>sum+letter.charCodeAt(0),staff.length)),
    id:'visitor',name:'Agent Vendor · '+negotiation.vendor,job:'Agent Perwakilan Vendor',
    role:'vendor',uniform:vendors[negotiation.vendor]?.color??'#476f81',company:negotiation.vendor,
    duties:roomDuties.vendor[0],
    task:'Membahas tawaran pengadaan dengan PT. Biz Indonesia Market.',
    x:6.7,y:2.6,live:true,
  });
  const orders=role==='seller'?roomOrders(state):[];
  const paid=role==='seller'&&state.history?.find(event=>state.tick-event.tick<=2&&event.title==='Penjualan berhasil'&&event.customer);
  if(paid&&!orders.some(order=>order.id===paid.customer.id)){
    orders.push({...paid.customer,status:'Selesai bayar',paid:true});
  }
  let queuePosition=0;
  const customers=orders.map(order=>{
    const queued=order.room==='buyer';
    const slot=queued?queuePosition++:0;
    const booth=boothForProduct(state.products,order.product);
    const intent=order.visit_intent??'buy';
    let x=7.6+slot*.78,y=12,location='Lobi',kind='idle',facing=Math.PI;
    if(order.paid||(!queued&&intent==='buy')){
      x=order.paid?1.55:2.5;
      y=8.34;
      location='Kasir';
      kind=order.paid?'idle':'talk';
      facing=0;
    }else if(intent==='browse'||intent==='consult'){
      const activeConsult=intent==='consult'&&!queued;
      x=booth.x+(activeConsult ? .55 : [-.8,0,.8][slot%3]);
      y=booth.z+(activeConsult?1.53:1.95+Math.floor(slot/3)*.55);
      location='Booth '+booth.category;
      kind=activeConsult?'talk':'inspect';
      facing=activeConsult?-Math.PI/2:Math.PI;
    }else if(queued&&order.visit_intent==='buy'){
      x=4.9+(slot%5)*.9;y=7.45-Math.floor(slot/5)*.72;
      location='Antrean kasir';
    }
    return {...appearance(order.id),
      id:'customer-'+order.id,name:'Pelanggan '+order.id,job:order.status,intent,location,
      task:order.quantity+' × '+productLabel(order.product)+(Number.isFinite(order.budget)?' · batas bayar '+rupiah(order.budget)+' per unit.':''),
      x,y,jobMotion:{kind,to:[x,y],facing,label:location},
      buyerPrediction:order.prediction,
      enters:queued&&currentEvent?.customers?.some(c=>c.id===order.id),
      called:!queued&&order.id===activeOrder?.id,
    };
  });
  return {staff,customers};
}

const roomPoint=(x,y,z=0)=>[390+(x-y)*36,189+(x+y)*18-z];
const roomView = role=>role==='seller'?[1250,835,-145]:[940,550,0];
function roomPolygon(points,fill,stroke=''){
  return '<polygon points="'+points.map(p=>roomPoint(...p).join(',')).join(' ')+'" fill="'+fill+'"'+(stroke?' stroke="'+stroke+'"':'')+'/>';
}
function roomTile(x,y,w,d,z,fill,stroke){
  return roomPolygon([[x,y,z],[x+w,y,z],[x+w,y+d,z],[x,y+d,z]],fill,stroke);
}
function roomBox(x,y,w,d,h,top,front,side,z=0){
  return roomPolygon([[x,y+d,z],[x+w,y+d,z],[x+w,y+d,z+h],[x,y+d,z+h]],front)+
    roomPolygon([[x+w,y,z],[x+w,y+d,z],[x+w,y+d,z+h],[x+w,y,z+h]],side)+
    roomTile(x,y,w,d,z+h,top);
}
function roomDesk(x,y,color) {
  return roomBox(x,y,1.6,.75,21,'#dfc8a7','#8e735e','#745e53')+
    roomBox(x+.2,y+.15,.56,.12,14,'#657b85','#233d4a','#152a37',21)+
    roomBox(x+1,y+.37,.39,.27,2,color,'#f5f4eb','#d8d0c2',21);
}
function roomShelf(x,y,boxes){
  let furniture=roomBox(x,y,1.9,.62,44,'#a8bfc2','#446373','#3d5361');
  for(const z of [8,23,38]) for(let i=0;i<3;i++){
    furniture+=roomBox(x+.13+i*.57,y+.53,.37,.14,8,boxes?'#f0c384':'#d8f3f4',boxes?'#bf8759':'#7298a7','#546973',z);
  }
  return furniture;
}
function roomPlant(x,y){
  const [px,py]=roomPoint(x,y,3);
  return '<g transform="translate('+px+' '+py+')"><path d="M-7-9H7L5 2H-5Z" fill="#aa765e"/><path d="M0-8Q-15-11-12-23Q-2-22 0-10Q0-28 12-26Q13-16 0-8" fill="#5b9475"/></g>';
}

function drawRoom(room,role,people){
  const seller=role==='seller';
  const [viewWidth,viewHeight,minX]=roomView(role);
  const [width,depth]=seller?[20,14]:[11,8];
  let svg='<svg class="floor-art" viewBox="'+minX+' 0 '+viewWidth+' '+viewHeight+'" aria-hidden="true">'+
    '<defs><linearGradient id="room-bg" x2="0" y2="1"><stop stop-color="#e7eeec"/><stop offset="1" stop-color="#f6f8f4"/></linearGradient></defs>'+
    '<rect x="'+minX+'" width="'+viewWidth+'" height="'+viewHeight+'" fill="url(#room-bg)"/>';
  svg+=roomBox(0,0,width,depth,9,room.floor,'#91a9a5','#738e92',-9);
  for(let x=0;x<width;x++)for(let y=0;y<depth;y++)svg+=roomTile(x,y,1,Math.min(1,depth-y),.2,room.floor,'#ffffff6c');
  svg+=roomPolygon([[0,0,0],[0,depth,0],[0,depth,104],[0,0,104]],'#55727a')+
    roomPolygon([[0,0,0],[width,0,0],[width,0,104],[0,0,104]],'#344e5b');
  for(const x of [1,4.45,8]) {
    svg+=roomPolygon([[x,0,29],[x+2,0,29],[x+2,0,84],[x,0,84]],'#b4e5e6','#d8f2eb')+
      roomPolygon([[x,0,48],[x+2,0,48],[x+2,0,51],[x,0,51]],'#81acb0')+
      roomPolygon([[x+1,0,29],[x+1.06,0,29],[x+1.06,0,84],[x+1,0,84]],'#81acb0');
  }
  for(const y of [2,4,6])svg+=roomPolygon([[0,y,29],[0,y+1.15,29],[0,y+1.15,67],[0,y,67]],room.color,'#d6e2da');
  svg+=roomTile(2,4.7,6.8,2.5,1,'#ffffff60');
  const objects=[[2,()=>roomPlant(1.15,.85)],[10,()=>roomPlant(9.3,1.1)],[15,()=>roomPlant(8.6,6.5)]];
  const place=(x,y,draw)=>objects.push([x+y,()=>draw(x,y)]);
  if(seller){
    const colors=['#416b8b','#24766b','#83566d'];
    svg+=roomTile(7.1,11.4,4.75,1.4,1,'#b6d5c8')+roomTile(2.2,6.45,4.2,2.6,1,'#e6d8ba');
    place(5.4,11.74,(x,y)=>{
      const [labelX,labelY]=roomPoint(6.2,12.1,32);
      return roomDesk(x,y,'#3f7c73')+'<text x="'+labelX+'" y="'+labelY+'" text-anchor="middle" fill="#19383b" font-weight="700" font-size="13">Lobi pelanggan</text>';
    });
    for(const [index,booth] of storeBooths.entries()){
      place(booth.x-1.6,booth.z-.625,(x,y)=>{
        const accent=colors[index];
        const [labelX,labelY]=roomPoint(booth.x,booth.z,48);
        let display=roomBox(x,y,3.2,1.25,23,'#f4e8ca',accent,'#465765');
        const variants=world.products.filter(product=>productCategory(product)===booth.category);
        for(const [slot,offset] of [.32,1.31,2.31].entries())if(variants[slot]?.units>0)display+=roomBox(x+offset,y+.35,.55,.5,8,'#bcced0','#455d72','#293f4d',23);
        return '<g class="fallback-booth-select" data-booth-label="'+esc(booth.category)+'" role="button" tabindex="0" aria-label="Lihat produk booth '+esc(booth.category)+'">'+display+'<text x="'+labelX+'" y="'+labelY+'" text-anchor="middle" fill="#19383b" font-weight="700" font-size="13">'+esc(booth.name)+'</text></g>';
      });
    }
    place(4.8,1.85,(x,y)=>roomShelf(x,y,true));
    place(1.7,9.14,(x,y)=>{
      const [labelX,labelY]=roomPoint(2.5,9.5,32);
      return roomDesk(x,y,room.color)+'<text x="'+labelX+'" y="'+labelY+'" text-anchor="middle" fill="#19383b" font-weight="700" font-size="13">Kasir</text>';
    });
  }else if(role==='stock'){
    for(const [x,y] of [[1.2,1.2],[4.2,1.2],[1.2,3]])place(x,y,(a,b)=>roomShelf(a,b,true));
    place(7,3.4,(a,b)=>roomDesk(a,b,room.color));
  }else if(role==='deal'){
    place(3.4,2.8,(x,y)=>roomBox(x,y,3.7,1.2,23,'#d7b68f','#957258','#745c54')+
      roomBox(x+1.4,y+.29,1,.65,2,'#f6f3e3','#d5dddf','#c5c8c4',23));
    place(7.4,1.1,roomShelf);
  }else if(role==='buyer'){
    place(2.3,2.7,(x,y)=>roomDesk(x,y,room.color));
    place(6.1,2,(x,y)=>roomBox(x,y,2.4,.8,16,'#8ab2a2','#668c80','#4d6f68'));
  }else{
    for(const [x,y] of [[2.2,2.8],[6.2,3.2],[6.2,5.7]])place(x,y,(a,b)=>roomDesk(a,b,room.color));
    if(['procurement','director'].includes(role)){
      place(3.575,5.65,(x,y)=>roomBox(x,y,2.35,.86,24,'#e4cca7','#8e735e','#745e53'));
      place(planBoardX-.86,planBoardZ,(x,y)=>roomBox(x,y,1.72,.14,57,'#365761','#24444a','#1e3540'));
    }
  }
  const props={carry:'📦',scan:'▤',stamp:'✓',mail:'✉'};
  const tones=['#bd8262','#ecb989','#9c654e','#e2a67f'];
  const suits=[room.color,'#2b6380','#b96875','#8466a1','#688548'];
  people.forEach((p,i)=>place(p.x,p.y,(x,y)=>{
    const [px,py]=roomPoint(x,y,0),skin=tones[i%tones.length],shirt=suits[i%suits.length];
    const walking=(role!=='seller'||p.leaving)&&p.jobMotion?.to&&p.live;
    const entering=p.enters||p.called;
    const destination=walking?roomPoint(...p.jobMotion.to):null;
    const moving=p.leaving?' class="floor-exit" style="--dx:'+(destination[0]-px)+'px;--dy:'+(destination[1]-py)+'px;animation-delay:'+(i%4)*100+'ms"':walking?' class="floor-move" style="--dx:'+(destination[0]-px)+'px;--dy:'+(destination[1]-py)+'px"':entering?' class="floor-enter" style="--dx:-82px;--dy:46px;animation-delay:'+(i%8)*70+'ms"':'';
    return '<g transform="translate('+px+' '+py+')"><g'+moving+'><ellipse cy="1" rx="13" ry="6" fill="#243f4b30"/><g class="'+(p.live?'floor-worker':'')+'">'+
      '<path d="M-8-17L-8-2L-12 0H-3L0-15L4-1H11L8-5L8-17" fill="#294459"/>'+
      '<path d="M-10-32Q0-37 10-32L9-16H-9Z" fill="'+shirt+'"/>'+
      '<path d="M-8-30L-13-21" stroke="'+shirt+'" stroke-width="6" stroke-linecap="round"/>'+
      '<g class="'+(p.live?'floor-arm':'')+'"><path d="M8-30L14-23" stroke="'+shirt+'" stroke-width="6" stroke-linecap="round"/>'+
      '<path d="M14-23L17-25" stroke="'+skin+'" stroke-width="4" stroke-linecap="round"/></g>'+
      (p.live&&props[p.jobMotion.kind]?'<g transform="translate(20 -25)"><text fill="#22544d" font-size="21">'+props[p.jobMotion.kind]+'</text></g>':'')+
      (p.gender==='female'?'<path d="M-10-40Q-13-50 0-52Q13-52 11-34L9-27L-10-30Z" fill="#30404a"/>':'')+
      '<circle cy="-40" r="9" fill="'+skin+'"/><path d="M-9-39Q-13-50 0-51Q11-50 9-41L3-46L-7-41Z" fill="#30404a"/>'+
      '<path d="M1-34l4-1" stroke="#7a5150" stroke-width="1.4"/>'+
      (p.live?'<path d="M0-70L7-62L0-54L-7-62Z" fill="#a7df62" stroke="#476d38"/>':'')+'</g></g></g>';
  }));
  objects.sort((a,b)=>a[0]-b[0]).forEach(([,draw])=>svg+=draw());
  return svg+'</svg>';
}

const displayProductArtwork={
  Laptop:'<path d="M14 13h51a3 3 0 0 1 3 3v29H11V16a3 3 0 0 1 3-3Z" fill="#24394c"/><path d="M15 17h49v24H15z" fill="#71c1ba"/><path d="M11 45h57l12 9a3 3 0 0 1-2 5H2a2 2 0 0 1-1-4z" fill="#a3b7bc"/><path d="M22 49h36l4 3H18zM32 54h16l3 2H29z" fill="#5b7680"/>',
  Monitor:'<rect x="7" y="8" width="66" height="36" rx="4" fill="#24394c"/><rect x="11" y="12" width="58" height="27" rx="1" fill="#71c1ba"/><path d="M36 44h8v8h15v4H21v-4h15z" fill="#506a76"/><circle cx="65" cy="42" r="1" fill="#a4eabe"/>',
  Printer:'<path d="M23 7h34v26H23z" fill="#f6faf8" stroke="#738e91"/><path d="M29 14h22M29 20h22M29 26h13" stroke="#9cb4b3" stroke-width="2"/><rect x="8" y="22" width="64" height="30" rx="5" fill="#a4bcbd"/><path d="M8 38h64v8a6 6 0 0 1-6 6H14a6 6 0 0 1-6-6z" fill="#4d6974"/><path d="M22 39h36v4H22z" fill="#253a4a"/><path d="M24 43h32l4 14H20z" fill="#f7f8ef"/><circle cx="64" cy="30" r="2" fill="#2c8d6b"/>',
};

function showRoomProducts(role,products){
  const panel=$('floor-showroom');
  panel.hidden=role!=='buyer'&&role!=='seller';
  if(panel.hidden)return;
  const visible=products.filter(product=>productCategory(product)===selectedBooth);
  const html='<h3>Etalase elektronik</h3><div class="showroom-booths" role="group" aria-label="Pilih booth">'+
    storeBooths.map(booth=>'<button type="button" data-booth="'+esc(booth.category)+'" aria-pressed="'+(selectedBooth===booth.category)+'">'+esc(booth.name)+'</button>').join('')+
    '</div><ul class="showroom-products">'+visible.map(product=>
    '<li class="showroom-product"><svg viewBox="0 0 80 64" aria-hidden="true">'+(displayProductArtwork[productCategory(product)]??'')+
    '</svg><div><strong>'+esc(product.display_name??product.name)+'</strong><span>'+esc(productPriceLabel(product))+' / unit</span><small class="'+
    (product.units>0?'product-available':'product-out')+'">'+
    (product.units>0?(world.visual_only?'Tersedia':esc(product.units)+' unit tersedia'):'Stok habis')+'</small></div></li>').join('')+'</ul>';
  if(panel.dataset.content!==html){
    const focus=document.activeElement?.dataset?.booth;
    panel.innerHTML=html;
    panel.dataset.content=html;
    if(focus)panel.querySelector('[data-booth="'+esc(focus)+'"]')?.focus({preventScroll:true});
  }
  panel.onclick=event=>{
    const button=event.target.closest('[data-booth]');
    if(button)selectStoreBooth(button.dataset.booth);
  };
}

function renderInterior() {
  if($('booth-catalogue')?.open&&roomKey==='seller')selectStoreBooth(selectedBooth);
  if(!roomKey||!world||!models||$('world').hidden)return;
  const vendor=vendors[roomKey],carrier=carriers[roomKey];
  const role=carrier?'carrier':vendor?'vendor':roomKey,room=floorRooms[role];
  if(!room)return;
  const ownShipments=e=>(e?.shipments??[]).filter(order=>carrier?order.route?.carrier===roomKey:order.vendor===roomKey);
  const belongs=e=>role==='seller'?e.role==='seller'||e.role==='buyer':carrier?ownShipments(e).length>0||e.inspection?.carrier===roomKey:
    vendor?e.role==='vendor'&&(e.meeting?.vendor===roomKey||e.vendor===roomKey||e.inspection?.vendor===roomKey||ownShipments(e).length>0):
    role==='deal'?e.role==='deal'||!!e.meeting:role==='finance'?e.role==='finance'||(e.shipment==='delivered'&&!e.inspection):e.role===role;
  const event=world.history.find(belongs);
  const liveEvent=world.history[0];
  const {staff,customers}=roomPeople(role,room,world,event,roomKey);
  const offline=!!(vendor||carrier)&&!companyOnline(roomKey);
  const officeClosed=roomOfficeClosed(world.calendar);
  const onDuty=!offline&&!officeClosed&&((role==='deal'&&!!world.negotiation)||!!liveEvent&&belongs(liveEvent));
  const jobs=floorJobs(role,event,onDuty,world);
  const meeting=officeClosed?null:showProcurementMeeting(role,world);
  if(meeting)applyProcurementMeeting(staff,jobs,meeting);
  if(offline)for(const id of Object.keys(jobs))jobs[id]={kind:'idle',label:'Di luar kantor · perusahaan offline'};
  const roster=[...staff,...customers].map(person=>({...person,offline,jobMotion:jobs[person.id]??person.jobMotion}));
  roomRoster=roster;roomRole=role;
  const selectedPerson=roster.find(p=>p.id===roomPerson)??roster[0];
  roomPerson=selectedPerson.id;
  const floorName=carrier?room.title:vendor?roomKey:'Lantai '+(offices[role].level+1)+' · '+room.title;
  $('floor-title').textContent=floorName;
  $('floor-subtitle').textContent=room.subtitle;
  $('floor-status').textContent=offline?'Offline · perusahaan tutup':officeClosed?'Kantor tutup · buka 08.00–17.00':onDuty?'Sedang bertugas':'Giliran '+world.tick;
  const availability=$('room-company-offline');
  availability.hidden=!companySlug(roomKey)||!(vendor||carrier);
  availability.textContent=offline?'Aktifkan perusahaan':'Jadikan offline';
  availability.setAttribute('aria-pressed',String(offline));
  $('floor-tabs').value=roomKey;
  if(!renderCompanyDashboard(vendor||carrier ? roomKey : null))return;
  const action=roomAction(role==='seller'&&event?event.role:role,event);
  const moveCustomers=!!liveEvent&&(onDuty||world.phase==='seller'&&role==='seller');
  const stockState=['buyer','seller','stock'].includes(role)?world.products.map(p=>p.units):null;
  const signature=JSON.stringify([roomKey,offline,world.calendar?.minute,onDuty?liveEvent?.tick:null,
    roster.map(p=>[p.id,p.name,p.company,p.uniform,p.variant,p.gender,p.job,p.jobMotion]),stockState,selectedBooth,meeting?.key]);
  const focused=document.activeElement;
  const focusContainer=focused?.closest('#floor-drawing,#floor-roster');
  const rosterScroll=$('floor-roster').scrollTop;
  if(signature!==sceneSignature){
    sceneSignature=signature;
    renderRoomDrawing(room,role,roster,moveCustomers,meeting?.key??(onDuty?event?.tick??world.tick:null),meeting?.replay);
    if(meeting?.replay)procurementMeeting.replay=false;
  }
  const activity=$('floor-activity');
  const shipments=(vendor||carrier)?ownShipments(event):[];
  const activityDetail=shipments.length?shipments.map(order=>
    (carrier?order.vendor:order.route?.carrier??'Pengangkut')+' · '+amount(order.quantity)+' unit').join(' • '):event?.detail;
  const replayFocused=document.activeElement?.id==='floor-replay';
  activity.innerHTML=event?'<div><small>'+esc(onDuty?'Aktivitas giliran ini':'Aktivitas terakhir · Giliran '+event.tick)+
    '</small><strong>'+esc(onDuty?action[0]:event.title)+'</strong><small>'+esc(activityDetail)+'</small></div>'+
    '<button id="floor-replay">Putar ulang</button>':'<small>Belum ada aktivitas simulasi di ruangan ini.</small>';
  if(event){
    const replay=$('floor-replay');
    replay.onclick=()=>{
      const replayJobs=floorJobs(role,event,!offline,world);
      renderRoomDrawing(room,role,roster.map(p=>({...p,jobMotion:replayJobs[p.id]??p.jobMotion})),true,event.tick,true);
    };
    replay.disabled=offline;
    if(replayFocused)replay.focus({preventScroll:true});
  }
  $('floor-roster').innerHTML=roster.map(p=>'<button class="floor-member'+(p.id===roomPerson?' chosen':'')+'" data-person="'+esc(p.id)+'" aria-pressed="'+(p.id===roomPerson)+'"><span>'+esc(p.name.slice(0,1))+'</span><span><strong>'+esc(p.name)+'</strong>'+(p.job!==p.name?'<small>'+esc(p.job)+'</small>':'')+(p.jobMotion?'<small class="floor-job-state">'+esc(p.jobMotion.label)+'</small>':'')+'</span></button>' ).join('');
  $('floor-roster').scrollTop=rosterScroll;
  if(focusContainer&&focused.dataset.person){
    [...focusContainer.querySelectorAll('[data-person]')].find(b=>b.dataset.person===focused.dataset.person)?.focus({preventScroll:true});
  }
  const reception=selectedPerson.id==='reception-0';
  const showActivity=reception?event?.role==='buyer':selectedPerson.id==='visitor'||
    (selectedPerson.id==='staff-0'&&(role!=='seller'||event?.role==='seller'));
  const customer=selectedPerson.id.startsWith('customer-');
  const model=customer||reception?models.benchmark.agents.buyer.main:
    selectedPerson.id==='finance-visitor'?models.benchmark.agents.finance?.main:
    selectedPerson.id==='staff-0'&&role!=='buyer'?models.benchmark.agents[role]?.main:null;
  $('floor-agent').innerHTML=role==='seller'?'<strong>Pembeli &amp; Penjual</strong><span>Antrean pelanggan, pemilihan model, dan transaksi kasir</span>':
    role==='director'?'<strong>Direktur BIZ · keputusan manusia</strong><span>Persetujuan akhir pengadaan dan laporan BIZ</span>':
    carrier?'<strong>Tim logistik</strong><span>Penjemputan, pemuatan, dan serah terima kiriman</span>':
    '<strong>'+esc(models.roles[role][0])+'</strong><span>'+esc(models.roles[role][1])+
    '</span><small>Model · '+esc(models.benchmark.agents[role].main)+'</small>';
  $('floor-roster-title').textContent=vendor||carrier?'Agen di ruangan':'Orang di ruangan';
  const ownOrders=vendor||carrier?companyOrders(roomKey):[];
  const order=ownOrders.find(order=>order.status!=='paid')??ownOrders[0];
  const shippingAgent=(vendor||carrier)&&selectedPerson.id==='staff-1';
  const orderParty=carrier?order?.vendor:order?.route?.carrier;
  const orderSummary=order?[order.id,`${amount(order.quantity)} unit ${productLabel(order.product)??'elektronik'}`,orderParty].filter(Boolean).join(' · '):'';
  $('floor-person').innerHTML='<h3>'+esc(selectedPerson.name)+'</h3>'+(selectedPerson.job!==selectedPerson.name?'<small>'+esc(selectedPerson.job)+'</small>':'')+
    '<p>'+esc(selectedPerson.task)+'</p>'+
    (selectedPerson.duties?'<div class="floor-tasks"><h4>Tugas di '+esc(roomKey)+'</h4><ul>'+
      selectedPerson.duties.map(task=>'<li>'+esc(task)+'</li>').join('')+'</ul></div>':'')+
    (selectedPerson.jobMotion?'<p class="floor-job-state">'+esc(selectedPerson.jobMotion.label)+'</p>':'')+
    (shippingAgent?'<div class="decision"><small>Kiriman '+esc(roomKey)+'</small>'+
      (order?'<strong>'+esc(orderSummary)+'</strong><p>'+esc(companyOrderStatus[order.status])+'</p>':'<p>Belum ada kiriman tercatat.</p>')+'</div>':'')+
    (model?'<p class="floor-model">Model · '+esc(model)+'</p>':'')+
    (customer&&typeof selectedPerson.buyerPrediction==='boolean'?'<p>Prediksi Agent Pembeli · '+(selectedPerson.buyerPrediction?'Beli':'Lewat')+'</p>':'')+
    (showActivity&&event?'<div class="decision"><small>Aktivitas terakhir · Giliran '+event.tick+'</small><strong>'+esc(event.title)+'</strong><p>'+esc(activityDetail)+'</p>'+
      (event.prediction&&event.role===role?'<small>Prediksi · '+esc(event.prediction)+'</small>':'')+'</div>':'');
  let facts='';
  showRoomProducts(role,world.products);
  if(role==='stock')facts=world.products.map(p=>line(p.display_name??p.name,p.units?p.units+' unit':'Stok kosong')).join('');
  if(role==='seller'){
    facts='<h3>Pengunjung di toko</h3>'+customers.map(person=>line(person.name,person.job+' · '+person.location)).join('');
    if(!customers.length)facts+='<p>Belum ada pelanggan di toko.</p>';
  }
  if(role==='finance'){
    const site=models.company_policy?.sites?.[bizCompanyName]??'/biz/';
    facts='<a class="company-title-link" href="'+esc(site)+'#keuangan">Buka portal keuangan BIZ →</a>';
  }
  if(carrier)facts=ownOrders.slice(0,4).map(order=>line(order.id,
    order.vendor+' → Gudang BIZ · '+companyOrderStatus[order.status])).join('');
  if(role==='deal'||role==='procurement'||role==='vendor'){
    const offers=world.case?.offers??[];
    facts=offers.filter(o=>!vendor||o.vendor===roomKey).map(o=>line(o.vendor,o.accepted?'Sepakat':'Gagal sepakat')).join('');
    if(vendor&&world.suppliers?.[roomKey])facts=companyCatalogue(roomKey)+facts;
    if(['procurement','director'].includes(role)){
      const site=models.company_policy?.sites?.[bizCompanyName]??'/biz/';
      const active=world.case?.product;
      facts=(active?'<h3>'+esc(productLabel(active))+'</h3>':'')+facts+
        '<a class="company-title-link" href="'+esc(site)+'#pengadaan">Bandingkan katalog dan harga pemasok →</a>';
    }
  }
  $('floor-facts').innerHTML=facts;
}

function roomOfficeClosed(clock){
  return !!clock&&!(clock.minute>=480&&clock.minute<1020);
}

function roomVisiblePeople(people,clock){
  return roomOfficeClosed(clock)?[]:people;
}

function renderRoomDrawing(room,role,people,moveCustomers,activityKey,replay){
  const closed=roomOfficeClosed(world.calendar);
  if(room3D){
    // Keep existing actors so their presence rig can walk them to the exit.
    // Initial visits to an already closed office never create new actors.
    people=people.map(person=>closed?{...person,offline:true}:person);
  }else{
    if(!closed){
      clearTimeout(fallbackCloseTimer);
      fallbackClosing={key:roomKey,closed:false,people};
    }else if(fallbackClosing?.key===roomKey&&!fallbackClosing.closed){
      const departing=fallbackClosing.people;
      fallbackClosing={key:roomKey,closed:true,departing,started:performance.now()};
      fallbackCloseTimer=setTimeout(()=>{if(!room3D&&roomKey===fallbackClosing?.key){sceneSignature='';renderInterior();}},3400);
    }
    const departing=closed&&fallbackClosing?.key===roomKey&&performance.now()-fallbackClosing.started<3300;
    people=closed?(departing?fallbackClosing.departing.map(person=>({...person,offline:false,leaving:true,
      x:person.jobMotion?.to?.[0]??person.x,y:person.jobMotion?.to?.[1]??person.y,
      jobMotion:{kind:'walk',to:role==='seller'?[12.4,13.28]:[10.25,8.18],label:'Pulang · menuju pintu keluar'}})):[]):people;
  }
  const roomStyle=role==='carrier'?'vendor':role;
  const drawing=$('floor-drawing');
  drawing.dataset.room=role;
  const cast=people.map(p=>({...p,live:p.jobMotion?.kind!=='idle'&&!!p.jobMotion,
    enters:moveCustomers&&p.enters,called:(moveCustomers||p.id==='finance-visitor')&&p.called}));
  const [viewWidth,viewHeight,minX]=roomView(role);
  const names=people.map(p=>{
    const [x,y]=roomPoint(...(p.jobMotion?.to??[p.x,p.y]),56);
    const {label,task,customer}=roomPinText(p,role);
    return '<button class="floor-pin'+(p.id===roomPerson?' chosen':'')+'" style="left:'+(100*(x-minX)/viewWidth)+'%;top:'+(100*y/viewHeight)+
      '%" data-person="'+esc(p.id)+'" aria-label="'+esc(p.name)+'"'+(!customer?' aria-haspopup="dialog" title="Lihat tugas '+esc(p.job)+'"':'')+' aria-pressed="'+(p.id===roomPerson)+'">'+esc(label)+
      (task?'<small>'+esc(task)+'</small>':'')+'</button>';
  }).join('');
  const boardHadFocus=document.activeElement?.id==='floor-plan-pin';
  function planPin(){
    if(!['procurement','director'].includes(role)){
      $('floor-plan-pin')?.remove();return null;
    }
    let pin=$('floor-plan-pin');
    if(!pin){
      pin=document.createElement('button');
      pin.type='button';
      pin.id='floor-plan-pin';
      pin.className='floor-pin plan-board-pin';
      pin.textContent='Papan rencana';
      drawing.append(pin);
    }
    pin.onclick=()=>openProcurementBoard(pin);
    if(boardHadFocus)pin.focus({preventScroll:true});
    return pin;
  }
  if(room3D){
    if(!$('room-3d-mount'))drawing.innerHTML='<div id="room-3d-mount"></div><div id="room-3d-products"></div><div id="room-3d-labels"></div>';
    const pins=syncRoomPins($('room-3d-labels'),people,role);
    if(!Object.hasOwn(floorAccounts,role))$('floor-plan-pin')?.remove();
    const planButton=planPin();
    room3D.update($('room-3d-mount'),$('room-3d-products'),roomKey,room,role,cast.map(p=>({...p,pin:pins.get(p.id)})),
      activityKey,replay,world.products,carriers[roomKey]?.color??room.color,{calendar:world.calendar,selectedBooth,onSelectBooth:selectStoreBooth,
        planButton,onOpenPlan:()=>openProcurementBoard(planButton)});
  }else{
    const present=cast.filter(person=>!person.offline).map(person=>person.jobMotion?.meeting?
      {...person,x:person.jobMotion.to[0],y:person.jobMotion.to[1],called:false,
        jobMotion:{...person.jobMotion,to:undefined}}:person);
    const art=drawing.querySelector('.floor-art');
    if(closed&&people.length&&art?.querySelector('.floor-exit')){
      // Polling must not restart a departure that is already in progress.
    }else if(art){
      art.outerHTML=drawRoom(room,roomStyle,present);
      syncRoomPins(drawing,present,role,true);
    }else drawing.innerHTML=drawRoom(room,roomStyle,present)+(present.length?names:'');
    function separateFallbackPins(){
    const occupied=[];
    const width=drawing.clientWidth,height=drawing.clientHeight;
    if(width&&height)for(const label of drawing.querySelectorAll('[data-person]')){
      const w=label.offsetWidth,h=label.offsetHeight;
      const x=parseFloat(label.style.left)*width/100;
      let bottom=parseFloat(label.style.top)*height/100;
      for(let attempt=0;attempt<people.length;attempt++){
        const overlap=occupied.find(rect=>x+w/2>rect.left-4&&x-w/2<rect.right+4&&bottom>rect.top-4&&bottom-h<rect.bottom+4);
        if(!overlap)break;
        bottom=overlap.top-5;
      }
      label.style.top=bottom/height*100+'%';
      occupied.push({left:x-w/2,right:x+w/2,top:bottom-h,bottom});
    }
    }
    separateFallbackPins();
    window.requestAnimationFrame?.(separateFallbackPins);
    const pin=planPin();
    if(pin){
      const [x,y]=roomPoint(planBoardX,planBoardZ,56);
      pin.style.left=(100*(x-minX)/viewWidth)+'%';
      pin.style.top=(100*y/viewHeight)+'%';
    }
  }
  let sign=$('room-closed-sign');
  if(!sign){
    sign=document.createElement('div');sign.id='room-closed-sign';sign.className='room-closed-sign';
    sign.setAttribute('role','status');sign.innerHTML='<span class="room-closed-dot" aria-hidden="true"></span><div><strong>TUTUP</strong><small>Buka kembali pukul 08.00</small></div>';
    drawing.append(sign);
  }
  sign.hidden=!closed;
}

function openInterior(key, focus=true){
  if(!offices[key]&&!vendors[key]&&!carriers[key])return;
  sceneSignature='';
  roomKey=key;
  selected=key;
  roomPerson='';
  $('map').hidden=true;
  $('floor-view').hidden=false;
  $('floor-tabs').innerHTML=Object.entries(offices).map(([k,o])=>'<option value="'+esc(k)+'">Lantai '+(o.level+1)+' · '+esc(floorRooms[k].title)+'</option>').join('')+
    '<optgroup label="Pemasok">'+Object.keys(vendors).map(name=>'<option value="'+esc(name)+'">'+esc(name)+'</option>').join('')+'</optgroup>'+
    '<optgroup label="Pengangkut">'+Object.keys(carriers).map(name=>'<option value="'+esc(name)+'">'+esc(name)+'</option>').join('')+'</optgroup>';
  renderInterior();
  if(!$('company-room').hidden)loadRoom3D();
  if(focus)$('floor-tabs').focus();
}

function closeInterior(){
  if(!roomKey)return;
  const previous=roomKey;
  roomKey=null;
  clearTimeout(fallbackCloseTimer);fallbackClosing=null;
  clearTimeout(procurementMeetingTimer);
  procurementMeeting=null;
  resetCompanyDashboard();
  room3D?.stop();
  $('floor-view').hidden=true;
  $('map').hidden=false;
  district3D?.update(world);
  if(district3D&&offices[previous])$('biz-tower-badge').focus();
  else [...$('markers').children].find(b=>b.dataset.role===previous)?.focus();
}

$('floor-back').onclick=closeInterior;
$('floor-plan-button').onclick=event=>openProcurementBoard(event.currentTarget);
$('floor-plan-replay').onclick=()=>{
  showProcurementMeeting('procurement',world,true);
  renderInterior();
};
$('floor-tabs').onchange=()=>openInterior($('floor-tabs').value,false);
const legacyCompanyNav=$('company-nav');
if(legacyCompanyNav)legacyCompanyNav.onclick=event=>{
  const button=event.target.closest('[data-company-tab]');
  if(!button||button.dataset.companyTab===companyDashboard.tab)return;
  companyDashboard.tab=button.dataset.companyTab;
  if(companyDashboard.tab==='room'){
    sceneSignature='';
    loadRoom3D();
  }else{
    room3D?.stop();
  }
  renderInterior();
};
if($('company-panel'))$('company-panel').onchange=event=>updateCompanyEstimate(event,renderInterior);
$('room-company-offline').onclick=()=>toggleCompany(roomKey);
for(const id of ['floor-roster','floor-drawing'])$(id).onclick=event=>{
  const booth=event.target.closest('[data-booth-label]');
  if(id==='floor-drawing'&&booth){
    event.preventDefault();event.stopPropagation();
    selectStoreBooth(booth.dataset.boothLabel);return;
  }
  const button=event.target.closest('[data-person]');
  if(!button)return;
  selectRoomPerson(button.dataset.person);
};
$('floor-drawing').onkeydown=event=>{
  if((event.key==='Enter'||event.key===' ')&&event.target.closest('[data-booth-label]'))$('floor-drawing').onclick(event);
};
