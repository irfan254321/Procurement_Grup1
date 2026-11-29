const privateSlug=document.body.dataset.companyPath.split('/').filter(Boolean)[0];
const privatePath='/api/companies/'+privateSlug;
let tokenKey='biz-negotiations:'+privateSlug;
const unlockForm=$('company-unlock');
$('company-username').value='admin.'+privateSlug;
const authMessage=$('company-unlock-message');
const privateData=$('company-private-data');
const lockButton=$('company-lock');
let mustChangePassword=false, privateView='negotiations', privateLoadId=0;

async function privateRequest(path,{payload,token}={}){
  const headers={};
  if(token)headers.Authorization='Bearer '+token;
  if(payload!==undefined)headers['Content-Type']='application/json';
  const response=await fetch(privatePath+'/'+path,{
    method:payload===undefined?'GET':'POST',headers,
    cache:'no-store',
    body:payload===undefined?undefined:JSON.stringify(payload),
  });
  return {status:response.status,data:await response.json()};
}

function privateTable(title,headings,rows){
  return '<article class="company-block"><h2>'+esc(title)+'</h2>'+
    (rows.length?companyTable(title,headings,rows.map(cells=>({cells:cells.map(esc)}))):
      '<p>Belum ada catatan untuk perusahaan ini dalam skenario aktif.</p>')+'</article>';
}

function renderCompanyNegotiations(data){
  const rounds=data.negotiation_history.filter(row=>row.kind==='negotiation');
  const quotes=data.negotiation_history.filter(row=>row.kind==='carrier_quote');
  const model=row=>row.product_label??productLabel(row.product)??'—';
  privateData.innerHTML=privateTable('Jadwal negosiasi',['Siklus','Model','Perusahaan','Tahap','Rencana giliran','Giliran terakhir','Status'],
    data.negotiation_schedule.map(slot=>[slot.cycle,model(slot),slot.partner,slot.stage,slot.scheduled_tick??'—',
      slot.actual_tick??'—',slot.state]))+
    privateTable('Jadwal pengiriman',['Siklus','Model','Vendor','Rute','Berangkat','ETA','Tenggat','Pelacakan'],
    data.delivery_schedule.map(lot=>[lot.cycle,model(lot),lot.vendor,lot.delivery_route.join(' → '),'Hari '+lot.dispatch_day,
      'Hari '+lot.eta_day,'Hari '+lot.deadline_day,lot.gps_iot_status]))+
    privateTable('Riwayat tawar-menawar',['Siklus','Model','Giliran','Vendor','Putaran','Aksi','Harga','Alasan'],
      rounds.map(row=>[row.cycle,model(row),row.tick,row.vendor,row.round,row.action,rupiah(row.amount),row.reason]))+
    privateTable('Penawaran ekspedisi',['Siklus','Model','Vendor','Pengangkut','Layanan','Hari','Ongkir','Keputusan'],
      quotes.flatMap(row=>{
        const options=row.options??row.orders.flatMap(lot=>lot.options.map(option=>({...option,vendor:lot.vendor})));
        return options.map(option=>[row.cycle,model(row),option.vendor,option.carrier,option.name,option.lead_days,
          rupiah(option.freight),option.selected?'Terpilih':option.online===false?'Offline':option.eligible?'Layak':'Di luar batas']);
      }));
}

function hideCompanyPrivate(){
  privateData.hidden=true;
  const finance=$('biz-finance');
  if(finance)finance.hidden=true;
  lockButton.hidden=true;
}

async function loadCompanyPrivate(command=privateView){
  privateView=command;
  if(privateSlug==='biz')tokenKey='biz.portal.floor:'+({finance:'finance',negotiations:'deal','procurement-plans':'procurement'})[command];
  if(privateSlug==='biz')$('company-username').value=({finance:'keuangan.biz',negotiations:'negosiasi.biz','procurement-plans':'pengadaan.biz'})[command]??'pengadaan.biz';
  const requestId=++privateLoadId;
  hideCompanyPrivate();
  unlockForm.hidden=true;
  authMessage.textContent='Memuat akses perusahaan…';
  try{
    const token=sessionStorage.getItem(tokenKey);
    if(mustChangePassword){unlockForm.hidden=false;authMessage.textContent='Ganti password awal sebelum membuka data.';return}
    if(token){
      try{const auth=JSON.parse(sessionStorage.getItem('toweragent.auth')??'null');if(auth?.token===token&&auth.user?.must_change_password){mustChangePassword=true;$('company-new-password-label').hidden=false;$('company-new-password').required=true;$('company-unlock-submit').textContent='Simpan password baru';unlockForm.hidden=false;authMessage.textContent='Ganti password awal sebelum membuka data.';return}}catch{}
      const {status,data}=await privateRequest(command,{token});
      if(requestId!==privateLoadId)return;
      if(status===200){
        if(command==='finance'){
          renderBizFinance(data);
          $('biz-finance').hidden=false;
        }else{
          if(command==='procurement-plans')renderProcurementPlans(privateData,data,data.can_decide?payload=>privateRequest(command,{token,payload}):null);
          else{
            delete privateData.dataset.planRun;
            renderCompanyNegotiations(data);
          }
          privateData.hidden=false;
        }
        lockButton.hidden=false;
        authMessage.textContent='';
        return;
      }
      if(status!==401&&status!==403)throw new Error(data.error??'Data internal belum tersedia.');
      sessionStorage.removeItem(tokenKey);
    }
    if(typeof resetBizFinance==='function')resetBizFinance();
    const {status,data}=await privateRequest('access');
    if(requestId!==privateLoadId)return;
    if(status!==200)throw new Error(data.error??'Akses perusahaan belum tersedia.');
    $('company-unlock-help').textContent='Gunakan username dan password perusahaan dari dokumen akun lokal. Setiap akun hanya mengakses perusahaan sendiri.';
    $('company-password').autocomplete='current-password';
    $('company-unlock-submit').textContent='Login perusahaan';
    privateData.replaceChildren();
    unlockForm.hidden=false;
    authMessage.textContent='';
  }catch(error){if(requestId===privateLoadId)authMessage.textContent=error.message}
}

unlockForm.addEventListener('submit',async event=>{
  event.preventDefault();
  const input=$('company-password'), button=$('company-unlock-submit');
  button.disabled=true;
  try{
    if(mustChangePassword){
      const token=sessionStorage.getItem(tokenKey);
      const response=await fetch('/api/auth/password',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({current_password:input.value,new_password:$('company-new-password').value})});
      const data=await response.json();
      if(!response.ok)throw new Error(data.error??'Password gagal diganti.');
      mustChangePassword=false;
      if(privateSlug!=='biz')sessionStorage.setItem('toweragent.auth',JSON.stringify({token,user:data.user}));
      $('company-new-password-label').hidden=true;
      $('company-new-password').required=false;
      $('company-new-password').value='';
    }else{
      const {status,data}=await privateRequest('access',{payload:{username:$('company-username').value,password:input.value}});
      if(status!==200)throw new Error(data.error??'Akses ditolak.');
      sessionStorage.setItem(tokenKey,data.token);
      if(privateSlug!=='biz')sessionStorage.setItem('toweragent.auth',JSON.stringify({token:data.token,user:data.user}));
      if(data.must_change_password||data.user?.must_change_password){
        mustChangePassword=true;
        $('company-new-password-label').hidden=false;
        $('company-new-password').required=true;
        $('company-unlock-submit').textContent='Simpan password baru';
      }
    }
    await loadCompanyPrivate();
  }catch(error){authMessage.textContent=error.message}
  finally{input.value='';button.disabled=false}
});
lockButton.addEventListener('click',async()=>{
  const token=sessionStorage.getItem(tokenKey);
  sessionStorage.removeItem(tokenKey);
  if(privateSlug!=='biz')sessionStorage.removeItem('toweragent.auth');
  mustChangePassword=false;
  $('company-new-password-label').hidden=true;
  $('company-new-password').required=false;
  ++privateLoadId;
  privateData.replaceChildren();
  hideCompanyPrivate();
  if(typeof resetBizFinance==='function')resetBizFinance();
  try{if(token)await privateRequest('logout',{token,payload:{}});}
  finally{await loadCompanyPrivate()}
});
