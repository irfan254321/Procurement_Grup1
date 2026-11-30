/* Independent floor sessions: no shared company token and no cross-floor UI. */
const floorAccounts={seller:['Toko','toko.biz'],stock:['Gudang','gudang.biz'],finance:['Keuangan','keuangan.biz'],
  procurement:['Pengadaan','pengadaan.biz'],deal:['Negosiasi','negosiasi.biz'],director:['Direktur','direktur.biz']};
for(const [slug,name] of Object.entries({cloudsoft:'CloudSoft Corp.',furniworks:'FurniWorks Ltd.',quickdeliver:'QuickDeliver Ltd.',techmart:'TechMart Inc.',jne:'JNE','jt-cargo':'J&T Cargo','pos-logistik':'Pos Logistik Indonesia'}))floorAccounts['company:'+slug]=[name,'admin.'+slug];
const floorTable=(title,headers,rows)=>'<section class="workspace-section"><h3>'+esc(title)+'</h3>'+(rows.length?
  '<div class="workspace-table"><table><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v??'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p class="workspace-empty">Belum ada catatan.</p>')+'</section>';
function floorSectionMenu(panel){
  const sections=[...panel.querySelectorAll('.workspace-section')];if(sections.length<2)return;
  const menu=document.createElement('nav');menu.className='workspace-tabs';menu.setAttribute('aria-label','Menu ruang kerja');
  menu.innerHTML=sections.map((section,i)=>'<button type="button" data-section="'+i+'">'+esc(section.querySelector('h3').textContent)+'</button>').join('');
  const choose=index=>{
    panel.dataset.section=String(index);
    sections.forEach((section,i)=>section.hidden=i!==index);
    menu.querySelectorAll('button').forEach((button,i)=>{button.classList.toggle('is-active',i===index);button.setAttribute('aria-pressed',String(i===index));});
  };
  menu.querySelectorAll('[data-section]').forEach(button=>button.onclick=()=>choose(Number(button.dataset.section)));
  if(document.body?.dataset?.workspacePortal==='true')$('portal-menu').replaceChildren(menu);else panel.prepend(menu);
  choose(Math.min(Number(panel.dataset.section??0),sections.length-1));
}
function renderFloorData(panel,data){
  const daily=floorTable('Permintaan harian · BIZ Store',['Hari','Produk','Diminta awal','Terjual','Gagal stok','Pengganti masuk / keluar','Status'],(data.daily_demand??[]).map(r=>[r.day,r.label,r.requested,r.sold,r.unfilled,(r.substituted_in??0)+' / '+(r.substituted_out??0),r.closed?'Selesai':'Sementara']));
  const money=v=>v==null?'—':rupiah(v);
  const idr=v=>v==null?'—':new Intl.NumberFormat('id-ID',{style:'currency',currency:'IDR',maximumFractionDigits:0}).format(v);
  if(data.floor==='company'){
    const ownProduct=p=>(data.catalogue??[]).find(item=>item.sku===p)?.display_name??productLabel(p);
    panel.innerHTML='<div class="company-workspace-bar"><span class="workspace-badge">'+(data.online?'Operasional online':'Operasional offline')+'</span><button type="button" id="own-company-toggle">'+(data.online?'Tutup perusahaan':'Aktifkan perusahaan')+'</button></div>'+
      ((data.catalogue??[]).length?floorTable('Katalog & harga perusahaan',['Kategori','Merek','Model','Harga / unit','Ketentuan'],data.catalogue.map(p=>[p.category,p.brand,p.model,idr(p.unit_price_idr),p.price_basis])):'')+
      (data.supplier?floorTable('Persediaan perusahaan',['Produk','Unit'],Object.entries(data.supplier.stock??{}).map(([p,q])=>[ownProduct(p),q])):'')+
      floorTable('Jadwal kiriman perusahaan',['PO','Produk','Unit','ETA','Status'],data.schedule.map(o=>[o.order_key??o.cycle,ownProduct(o.product),o.quantity,o.eta_day,o.gps_iot_status]))+
      floorTable('Riwayat perusahaan',['RFQ','Jenis','Giliran','Aksi'],data.rounds.map(r=>[r.cycle,r.kind,r.tick,r.action??r.shipment??'Penawaran']));
    panel.querySelector('#own-company-toggle').onclick=async event=>{
      const button=event.currentTarget;button.disabled=true;
      try{
        const session=JSON.parse(sessionStorage.getItem('biz.company.auth:'+data.company)??'null');
        const response=await fetch('/api/companies/'+data.company+'/availability',{method:'POST',headers:{Authorization:'Bearer '+session?.token,'Content-Type':'application/json'},body:JSON.stringify({online:!data.online})});
        if(!response.ok)throw new Error('Status belum dapat diubah. Masuk kembali dengan akun perusahaan ini.');
        renderFloorData(panel,{...data,online:!data.online});
      }catch(error){button.textContent=error.message;button.disabled=false;}
    };
    floorSectionMenu(panel);return;
  }
  if(data.floor==='director'){renderDirectorWorkspace(panel,data);return;}
  if(data.floor==='procurement'){
    const previous=panel.querySelector('#workspace-plans select')?.value;
    const latest=data.plans.plans[0],stage=latest?.human_approval?5:latest?.finance?4:latest?.carrier_quotes?.length?3:latest?.allocation?.length?2:latest?.offers?.length?1:0;
    panel.innerHTML='<p class="workspace-kicker">DIISI OTOMATIS OLEH AGENT PENGADAAN</p><ol class="workspace-steps">'+['Kebutuhan','Penawaran','Alokasi','Ekspedisi','Keuangan','Diajukan'].map((label,i)=>'<li class="'+(i<stage?'complete':i===stage?'current':'')+'">'+esc(label)+'</li>').join('')+'</ol><nav class="workspace-tabs"><button data-view="plans">Rencana otomatis</button><button data-view="supply">Pasokan & pengiriman</button><button data-view="analytics">Analitik & memori</button></nav><div id="workspace-plans"></div><div id="workspace-supply" hidden></div><div id="workspace-analytics" hidden></div>';
    renderProcurementPlans(panel.querySelector('#workspace-plans'),{...data.plans,active_rfq:previous??data.plans.active_rfq},null);
    const supply=panel.querySelector('#workspace-supply');
    const cataloguePanel=document.createElement('div');cataloguePanel.id='workspace-catalogue';cataloguePanel.hidden=true;panel.append(cataloguePanel);
    const workspaceTabs=panel.querySelector('.workspace-tabs');
    const catalogueTab=document.createElement('button');catalogueTab.type='button';catalogueTab.dataset.view='catalogue';catalogueTab.textContent='Katalog & harga';workspaceTabs.append(catalogueTab);
    cataloguePanel.innerHTML='<p class="workspace-empty">Harga katalog menjadi acuan negosiasi; harga kesepakatan tersedia pada rencana dan riwayat penawaran. Pengadaan membeli dari pemasok, BIZ Store menjual kepada pelanggan.</p>'+
      floorTable('Harga jual BIZ',['Kategori','Merek','Model','Harga / unit','PPN'],(data.catalogue??[]).map(p=>[p.category,p.brand,p.model,idr(p.unit_price_idr),'Termasuk 11%']))+
      floorTable('Harga katalog masing-masing pemasok',['Pemasok','Kategori','Merek','Model','Harga / unit','PPN & ongkir'],(data.supplier_catalogue??[]).map(p=>[p.company,p.category,p.brand,p.model,idr(p.unit_price_idr),'Belum termasuk']));
    supply.innerHTML=floorTable('Kapasitas pemasok',['Pemasok','Kapasitas','Lead time','Risiko'],Object.entries(data.suppliers).map(([n,s])=>[n,s.capacity_remaining,s.lead_days,s.late_probability==null?'—':percent(s.late_probability)]))+
      floorTable('Stok pemasok',['Pemasok','Produk','Unit'],Object.entries(data.suppliers).flatMap(([n,s])=>Object.entries(s.stock??{}).map(([p,q])=>[n,productLabel(p),q])))+
      floorTable('Pembagian pesanan dan kiriman',['PO','Pemasok','Produk','Unit','Ekspedisi','Rute','ETA','Status'],data.orders.map(o=>[o.id,o.vendor,o.product_label??o.product,o.quantity,o.route?.carrier,o.route?.path?.join(' → '),o.arrival_day,o.status]));
    const dailyPanel=document.createElement('div');dailyPanel.innerHTML=daily;panel.querySelector('#workspace-plans').append(dailyPanel);
    const analytics=panel.querySelector('#workspace-analytics');
    const show=async view=>{
      panel.dataset.tab=view;panel.querySelector('#workspace-plans').hidden=view!=='plans';supply.hidden=view!=='supply';analytics.hidden=view!=='analytics';cataloguePanel.hidden=view!=='catalogue';
      workspaceTabs.querySelectorAll('[data-view]').forEach(button=>{button.classList.toggle('is-active',button.dataset.view===view);button.setAttribute('aria-pressed',String(button.dataset.view===view));});
      if(view!=='analytics')return;
      analytics.textContent='Memuat analitik Pengadaan…';
      try{
        const session=JSON.parse(sessionStorage.getItem('biz.floor.auth:procurement')??'null');
        const responses=await Promise.all(['/api/control-tower','/api/memory/procurement'].map(url=>fetch(url,{headers:{Authorization:'Bearer '+session?.token},cache:'no-store'})));
        if(responses.some(r=>!r.ok))throw new Error('Masuk kembali menggunakan akun Pengadaan.');
        const [tower,memory]=await Promise.all(responses.map(r=>r.json()));
        if(!panel.isConnected||sessionStorage.getItem('biz.floor.auth:procurement')!==JSON.stringify(session))return;
        analytics.innerHTML=floorTable('GS1 EPCIS',['EPC','Langkah','Disposisi','Sumber','Hari'],tower.epcis_events.map(e=>[e.epc_id,e.biz_step,e.disposition_code,e.source_system,e.day]))+
          floorTable('Anomali',['Kode','Subjek','Keparahan','Alasan'],tower.anomaly_alerts.map(e=>[e.code,e.subject,e.severity,e.reason]))+
          floorTable('Vendor scorecard',['Vendor','OTD','Defect rate','Risiko posterior','Grade'],tower.scorecards.map(s=>[s.vendor,s.otd,s.defect_rate,s.posterior_risk,s.grade]))+
          floorTable('Memori Agent Pengadaan',['Giliran','Subjek','Keputusan','Alasan'],memory.memory.map(m=>[m.tick,m.subject,m.decision,m.reason]));
      }catch(error){analytics.textContent=error.message;}
    };
    show(panel.dataset.tab??'plans');
    workspaceTabs.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>show(b.dataset.view));
    if(document.body?.dataset?.workspacePortal==='true')$('portal-menu').replaceChildren(workspaceTabs);
    return;
  }
  if(data.floor==='seller')panel.innerHTML=floorTable('Etalase',['Merek','Model / produk','Unit','Harga jual · termasuk PPN 11%'],data.products.map(p=>[p.brand??'—',p.model??p.display_name??p.name,p.units,idr(p.retail_idr)]))+
    floorTable('Antrean pelanggan',['Pelanggan','Produk','Unit'],data.customers.map(c=>[c.id,productLabel(c.product),c.quantity]))+
    floorTable('Hasil transaksi',['Pelanggan','Produk','Status'],data.results.map(c=>[c.id,productLabel(c.product),c.status]));
  if(data.floor==='stock')panel.innerHTML=floorTable('Persediaan gudang',['Produk','Unit'],data.inventory.map(p=>[p.display_name??p.name,p.units]))+
    floorTable('Penerimaan & karantina',['PO','Produk','Dipesan','Diterima','Rusak','Status'],data.receipts.map(o=>[o.id,o.product_label,o.quantity,o.received_quantity,o.damaged_quantity,o.status]));
  if(['seller','stock'].includes(data.floor))panel.innerHTML+=daily;
  if(data.floor==='deal')panel.innerHTML=floorTable('Jadwal negosiasi',['RFQ','Mitra','Status'],data.schedule.map(s=>[s.cycle,s.partner,s.status]))+
    floorTable('Putaran penawaran',['RFQ','Vendor','Putaran','Aksi','Harga','Alasan'],data.rounds.map(r=>[r.cycle,r.vendor,r.round,r.action,money(r.amount),r.reason]));
  if(data.floor==='finance'){
    const previousEntry=panel.querySelector('#workspace-finance-action');
    const f=data.finance, b=f.balance_sheet, period=f.profit_report.periods.at(-1)??{};
    panel.innerHTML=floorTable('Kas & anggaran',['Pos','Nilai'],[['Kas',money(f.cash)],['Dana pengadaan',money(f.fund)],['Dicadangkan',money(f.reserved)],['Laba kotor',money(period.gross_profit)],['Laba bersih',money(period.net_profit)]])+
      floorTable('Neraca',['Pos','Nilai'],[['Aset',money(b.total_assets)],['Liabilitas',money(b.total_liabilities)],['Ekuitas',money(b.equity)]])+
      floorTable('Faktur & pembayaran',['PO','Vendor','Tagihan','PPN','Status'],data.invoices.map(o=>[o.id,o.vendor,money(o.invoice),money(o.vat),o.status]))+
      floorTable('Pemeriksaan kelayakan',['RFQ','Produk','Tagihan','Kas / anggaran / margin'],(f.checks??[]).map(c=>[c.rfq,c.product,money(c.finance?.invoice),Object.entries(c.finance?.checks??{}).map(([k,v])=>k+': '+(v?'memenuhi':'kurang')).join(' · ')]))+
      floorTable('Laba rugi per periode',['Bulan','Pendapatan','HPP','Beban usaha','Laba bersih'],f.profit_report.periods.map(p=>[p.month,money(p.sales),money(p.cogs),money(p.operating_expenses),money(p.net_profit)]))+
      floorTable('Arus kas',['Bulan','Kas awal','Penerimaan pelanggan','Pembayaran pemasok','Beban usaha','Kas akhir'],(f.cash_flow?.periods??[]).map(p=>[p.month,money(p.opening_cash),money(p.customer_receipts),money(p.supplier_payments),money(p.operating_payments),money(p.closing_cash)]))+
      (f.cash_flow?.legacy_categories_before_tick!=null?'<p class="workspace-empty" role="note">Kategori arus kas sebelum giliran '+esc(f.cash_flow.legacy_categories_before_tick)+' memakai pencatatan lama dan perlu rekonsiliasi. Saldo historis dipertahankan.</p>':'')+
      '<section class="workspace-section"><h3>Pencatatan beban & pajak</h3><form id="workspace-finance-action" class="finance-entry"><label>Tindakan<select name="action"><option value="expense">Bayar beban usaha</option><option value="assessment">Catat tagihan pajak</option><option value="pay">Bayar pajak</option></select></label><label>Jenis<select name="kind"></select></label><label>Nominal rupiah<input name="amount" type="number" min="1" step="1" required></label><button type="submit" class="primary">Simpan pencatatan</button><p role="status"></p></form></section>';
    const form=panel.querySelector('#workspace-finance-action');
    if(previousEntry?.dataset.runId===String(data.run_id??'')){
      form.replaceWith(previousEntry);
    }else if(form){
      form.dataset.runId=String(data.run_id??'');
      const updateKinds=()=>{
        const expense=form.elements.action.value==='expense';
        const taxes={pbb:'PBB-P2',pph_badan:'PPh badan',pph21:'PPh 21',pph23:'PPh 23',meterai:'Bea meterai'};
        const kinds=expense?{payroll:'Gaji',rent:'Sewa gudang',operations:'Operasional'}:form.elements.action.value==='pay'?{vat:'PPN',...taxes}:taxes;
        form.elements.kind.innerHTML=Object.entries(kinds).map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('');
        form.elements.amount.disabled=form.elements.action.value==='pay';form.elements.amount.required=!form.elements.amount.disabled;
      };
      form.elements.action.onchange=updateKinds;updateKinds();
      form.onsubmit=async event=>{
        event.preventDefault();const button=form.querySelector('[type="submit"]'),notice=form.querySelector('[role="status"]');if(button.disabled)return;button.disabled=true;
        try{
          const session=JSON.parse(sessionStorage.getItem('biz.floor.auth:finance')??'null');
          const response=await fetch('/api/companies/biz/finance',{method:'POST',headers:{Authorization:'Bearer '+session?.token,'Content-Type':'application/json'},body:JSON.stringify({action:form.elements.action.value,kind:form.elements.kind.value,amount:Number(form.elements.amount.value)})});
          const result=await response.json();if(!response.ok)throw new Error(result.error??'Pencatatan belum tersimpan.');
          notice.textContent='Pencatatan tersimpan pada hari '+result.day+'.';form.elements.amount.value='';
        }catch(error){notice.textContent=error.message;}finally{button.disabled=false;}
      };
    }
  }
  floorSectionMenu(panel);
}

const openFloorWorkspace=(()=>{
  const dialog=$('procurement-board');if(!dialog?.showModal)return ()=>{};
  const form=$('procurement-board-login'),panel=$('procurement-board-data'),message=$('procurement-board-message'),lock=$('procurement-board-lock');
  let floor,session,changing=false,timer,generation=0,reading=false,opener,signature;
  const inline=document.body?.dataset?.workspacePortal==='true';let active=false;
  const isOpen=()=>inline?active:dialog.open;
  const key=()=>floor.startsWith('company:')?'biz.company.auth:'+floor.split(':')[1]:'biz.floor.auth:'+floor;
  const save=()=>sessionStorage.setItem(key(),JSON.stringify(session));
  async function request(path,body){
    const headers=session?.token?{Authorization:'Bearer '+session.token}:{};
    if(body!==undefined)headers['Content-Type']='application/json';
    const response=await fetch(path,{method:body===undefined?'GET':'POST',headers,cache:'no-store',body:body===undefined?undefined:JSON.stringify(body)});
    return {status:response.status,data:await response.json()};
  }
  function prompt(text){panel.dataset.decisionEpoch=String(Number(panel.dataset.decisionEpoch??0)+1);delete panel.dataset.decisionNotice;panel.hidden=true;panel.replaceChildren();form.hidden=inline;lock.hidden=true;message.textContent=text;signature=null;if(inline)updatePortalSummary(null,null);}
  function passwordMode(value){changing=value;form.elements.new_password.closest('label').hidden=!value;form.elements.new_password.required=value;form.elements.username.readOnly=value;form.querySelector('button').textContent=value?'Simpan password baru':'Masuk ke '+floorAccounts[floor][0];}
  async function refresh(){
    if(reading||!session||changing||!isOpen())return;
    const version=generation;reading=true;
    try{
      const result=await request(floor.startsWith('company:')?'/api/companies/'+floor.split(':')[1]+'/workspace':'/api/companies/biz/floors/'+floor);
      if(version!==generation||!isOpen())return;
      if(result.status===401||result.status===403){sessionStorage.removeItem(key());session=null;passwordMode(false);prompt('Sesi tidak sesuai atau berakhir. Masuk dengan akun '+floorAccounts[floor][1]+'.');return;}
      if(result.status!==200)throw new Error(result.data.error??'Data belum tersedia.');
      const next=JSON.stringify(result.data);
      const editing=panel.dataset.deciding==='true'||panel.contains(document.activeElement)&&['TEXTAREA','INPUT','SELECT'].includes(document.activeElement?.tagName);
      if(inline)updatePortalSummary(result.data,session.user);
      if(signature!==next&&!editing){renderFloorData(panel,result.data);signature=next;}
      form.hidden=true;panel.hidden=false;lock.hidden=false;message.textContent='';
    }catch(error){message.textContent=error.message;}
    finally{reading=false;}
  }
  form.onsubmit=async event=>{
    event.preventDefault();const version=generation,submit=form.querySelector('button');submit.disabled=true;
    try{
      const result=await request(changing?'/api/auth/password':'/api/auth/login',changing?{current_password:form.elements.password.value,new_password:form.elements.new_password.value}:{username:form.elements.username.value,password:form.elements.password.value,company_slug:floor.startsWith('company:')?floor.split(':')[1]:'biz',...(floor.startsWith('company:')?{}:{floor_slug:floor})});
      if(version!==generation)return;
      if(result.status!==200)throw new Error(result.data.error??'Login gagal.');
      const user=result.data.user;
      const matches=floor.startsWith('company:')?user?.company_slug===floor.split(':')[1]&&user.role==='company_admin':user?.company_slug==='biz'&&user.floor_slug===floor;
      if(!matches){
        if(result.data.token)fetch('/api/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+result.data.token,'Content-Type':'application/json'},body:'{}'}).catch(()=>{});
        throw new Error('Gunakan akun '+floorAccounts[floor][1]+'. Akun lantai lain tidak dapat membuka papan ini.');
      }
      session={token:result.data.token??session?.token,user};
      if(user.must_change_password){passwordMode(true);prompt('Ganti password awal. Masukkan password saat ini dan password baru.');return;}
      passwordMode(false);save();signature=null;await refresh();
    }catch(error){message.textContent=error.message;}
    finally{form.elements.password.value='';form.elements.new_password.value='';submit.disabled=false;}
  };
  lock.onclick=async()=>{
    const version=++generation,previous=session;sessionStorage.removeItem(key());session=null;passwordMode(false);prompt(previous?'Mengakhiri sesi…':'Papan terkunci.');
    if(floor==='director')updateDirectorNotice(0);
    if(!previous)return;
    try{
      const response=await fetch('/api/auth/logout',{method:'POST',keepalive:true,headers:{Authorization:'Bearer '+previous.token,'Content-Type':'application/json'},body:'{}'});
      if(!response.ok)throw new Error('Logout belum terkonfirmasi.');
      if(version===generation&&!session)message.textContent='Sesi telah diakhiri. Papan terkunci.';
    }catch{
      if(version===generation&&!session)message.textContent='Tampilan terkunci. Pencabutan sesi di server belum terkonfirmasi; periksa koneksi.';
    }
  };
  $('procurement-board-close').onclick=()=>dialog.close();
  dialog.addEventListener('close',()=>{generation++;panel.dataset.decisionEpoch=String(Number(panel.dataset.decisionEpoch??0)+1);clearInterval(timer);panel.replaceChildren();form.elements.password.value='';form.elements.new_password.value='';signature=null;if(changing)session=null;opener?.focus?.();});
  const open=(target,floorName='procurement')=>{
    if(isOpen())return;
    floor=floorName;if(!floorAccounts[floor])return;
    delete panel.dataset.detailRfq;delete panel.dataset.tab;delete panel.dataset.section;
    opener=target;generation++;signature=null;
    try{session=JSON.parse(sessionStorage.getItem(key())??'null');}catch{session=null;}
    $('procurement-board-title').textContent=floorAccounts[floor][0]+' · ruang kerja';
    form.elements.username.value=floorAccounts[floor][1];passwordMode(false);prompt('Masuk dengan akun khusus lantai '+floorAccounts[floor][0]+'.');
    if(inline)active=true;else dialog.showModal();if(session){form.hidden=true;refresh();}timer=setInterval(refresh,2000);
  };
  open.refresh=refresh;return open;
})();
const openProcurementBoard=(button)=>openFloorWorkspace(button,typeof roomKey!=='undefined'&&floorAccounts[roomKey]?roomKey:'procurement');
