/* An authenticated workspace is a page, not a second modal landing page. */
const portalCompanies={biz:['PT. Biz Indonesia Market','BIZ'],cloudsoft:['CloudSoft Corp.','CS'],furniworks:['FurniWorks Ltd.','FW'],quickdeliver:['QuickDeliver Ltd.','QD'],techmart:['TechMart Inc.','TM'],jne:['JNE','JNE'],'jt-cargo':['J&T Cargo','J&T'],'pos-logistik':['Pos Logistik Indonesia','POS']};
function updatePortalSummary(data,user){
  const signedIn=!!data&&!!user;
  $('portal-locked').hidden=signedIn;$('portal-account').hidden=!signedIn;$('portal-metrics').hidden=!signedIn;
  if(!signedIn){$('portal-menu').innerHTML='<p class="portal-nav-note">Login untuk membuka menu sesuai akun Anda.</p>';$('portal-metrics').replaceChildren();$('portal-username').textContent='';return;}
  // Labels come from this account's response; no public-world fetch is needed.
  world={products:(data.catalogue??data.products??data.inventory??[]).map(product=>({name:product.sku??product.name,display_name:product.display_name??product.model??product.name}))};
  $('portal-username').textContent=user.username??'';$('portal-day').textContent='Hari '+data.day+(data.calendar?' · '+data.calendar.time+' · '+(data.calendar.store_open?'Toko buka':'Toko tutup'):' · Giliran '+data.tick);
  const rows=data.floor==='company'?[
    ['Status perusahaan',data.online?'Online':'Offline'],[(data.catalogue??[]).length?'SKU katalog':'Unit pada jadwal',(data.catalogue??[]).length||data.schedule.reduce((sum,lot)=>sum+(lot.quantity??lot.units??0),0)],['Jadwal pengiriman',data.schedule.length],['Aktivitas tercatat',data.rounds.length]
  ]:data.floor==='procurement'?[
    ['Rencana pengadaan',data.plans.plans.length],['Pemasok',Object.keys(data.suppliers).length],['SKU BIZ',(data.catalogue??[]).length],['Pesanan kiriman',data.orders.length]
  ]:data.floor==='director'?[
    ['Menunggu keputusan',data.pending_count??0],['Pesanan terbit',data.evaluation.orders],['Unit dipenuhi',data.evaluation.accepted],['Faktur ditahan',data.evaluation.invoice_hold]
  ]:data.floor==='seller'?[
    ['SKU toko',data.products.length],['Unit tersedia',data.products.reduce((s,p)=>s+p.units,0)],['Antrean',data.customers.length],['Hasil transaksi',data.results.length]
  ]:data.floor==='stock'?[
    ['SKU gudang',data.inventory.length],['Stok tersedia saat ini',data.inventory.reduce((s,p)=>s+p.units,0)],
    ['Kiriman sudah diperiksa',data.receipts.filter(p=>Number.isFinite(p.received_quantity)).length],
    ['Unit masuk kumulatif',data.receipts.reduce((s,p)=>s+(p.received_quantity??0),0)],
    ['Unit dalam perjalanan',data.receipts.filter(p=>p.status==='shipping').reduce((s,p)=>s+(p.quantity??0),0)],
    ['Barang rusak',data.receipts.reduce((s,p)=>s+(p.damaged_quantity??0),0)]
  ]:data.floor==='finance'?[
    ['Kas',rupiah(data.finance.cash)],['Dana pengadaan',rupiah(data.finance.fund)],['Dana dicadangkan',rupiah(data.finance.reserved)],['Faktur',data.invoices.length]
  ]:[['Jadwal negosiasi',data.schedule?.length??0],['Putaran tercatat',data.rounds?.length??0]];
  $('portal-metrics').innerHTML=rows.map(([label,value],i)=>'<article><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong><small>0'+(i+1)+' / '+esc(data.floor==='director'?'EVALUASI':'OPERASIONAL')+'</small></article>').join('');
}
(()=>{
  const parts=location.pathname.split('/').filter(Boolean);
  const floor=parts[0]==='companies'?'company:'+parts[1]:parts[1]==='direktur'?'director':parts[2];
  if(!floorAccounts[floor])return;
  const company=floor.startsWith('company:')?floor.split(':')[1]:'biz';
  const [name,monogram]=portalCompanies[company];
  document.body.dataset.workspaceFloor=floor;document.body.dataset.loginCompany=company;document.body.dataset.company=name;
  document.body.classList.add('portal-'+company);
  $('portal-company').textContent=name;$('portal-monogram').textContent=monogram;$('portal-footer-name').textContent=name;
  $('portal-brand').href='/'+company+'/';$('portal-site-link').href='/'+company+'/';
  if($('portal-district-link'))$('portal-district-link').href='/district/';
  const descriptions={seller:'Katalog, pelanggan, antrean, dan hasil penjualan BIZ Store.',stock:'Persediaan, penerimaan barang, pemeriksaan, dan karantina.',finance:'Kas, anggaran, kelayakan pengadaan, faktur, dan laporan keuangan.',procurement:'Kebutuhan, harga katalog, rencana otomatis, pemasok, dan pengiriman.',deal:'Jadwal penawaran, putaran negosiasi, dan kesepakatan.',director:'Tinjau usulan, putuskan pengadaan, dan evaluasi hasil pemenuhan.'};
  $('portal-title').textContent=floor.startsWith('company:')?name:floorAccounts[floor][0]+' BIZ';
  $('portal-description').textContent=descriptions[floor]??(company==='jne'||company==='jt-cargo'||company==='pos-logistik'?'Jadwal kiriman, aktivitas armada, dan status operasional ekspedisi.':'Katalog produk, harga penawaran, persediaan, dan jadwal pemenuhan.');
  $('portal-context').textContent=name+' / '+(floor.startsWith('company:')?'Operasional':floorAccounts[floor][0]);
  $('portal-eyebrow').textContent=floor==='director'?'DIREKTUR BIZ · KEPUTUSAN MANUSIA':'PORTAL INTERNAL / '+monogram;
  $('portal-login-copy').textContent='Hanya akun '+name+' yang dapat masuk. Menu mengikuti kewenangan akun Anda.';
  document.title=$('portal-title').textContent+' · Ruang kerja';
  const body=$('portal-body');body.append($('procurement-board-message'),$('procurement-board-data'));
  const key=floor.startsWith('company:')?'biz.company.auth:'+company:'biz.floor.auth:'+floor;
  let session;try{session=JSON.parse(sessionStorage.getItem(key)??'null');}catch{}
  if(session?.user?.company_slug!==company||(company==='biz'&&session?.user?.floor_slug!==floor)){sessionStorage.removeItem(key);session=null;}
  $('portal-workspace-open').onclick=event=>openUnifiedLogin(event.currentTarget);
  $('portal-logout').onclick=()=>$('procurement-board-lock').onclick();
  $('portal-refresh').onclick=()=>openFloorWorkspace.refresh();
  if(session&&!session.user?.must_change_password)openFloorWorkspace($('portal-workspace-open'),floor);
})();
