/* Executive decision documents contain no supplier allocations or fleet routes. */
function renderDirectorWorkspace(panel,data){
  const plans=data.plans.plans;
  updateDirectorNotice(plans.filter(p=>['pending','stale'].includes(p.state)).length);
  const labels={pending:'Menunggu Ya / Tidak',stale:'Menunggu pembaruan agen',approved:'Ya · menunggu PO',committed:'PO diterbitkan',rejected:'Tidak disetujui',revised:'Diganti usulan baru',preparing:'Disusun agen'};
  let busy=false;
  async function decide(plan,action,reason='',notice,controls=[]){
    if(busy||!['pending','stale'].includes(plan.state)||!['approve','reject'].includes(action))return;
    busy=true;panel.dataset.deciding='true';
    const buttons=[...new Set([...panel.querySelectorAll('button'),...controls])].filter(Boolean);
    const previous=new Map(buttons.map(button=>[button,button.disabled]));
    buttons.forEach(button=>button.disabled=true);
    if(notice)notice.textContent=action==='approve'?'Keputusan Ya sedang disimpan…':'Keputusan Tidak sedang disimpan…';
    const epoch=panel.dataset.decisionEpoch;
    try{
      const session=JSON.parse(sessionStorage.getItem('biz.floor.auth:director')??'null');
      if(!session?.token)throw new Error('Sesi Direktur berakhir. Masuk kembali untuk memberikan keputusan.');
      const response=await fetch('/api/companies/biz/procurement-plans',{method:'POST',headers:{Authorization:'Bearer '+session.token,'Content-Type':'application/json'},body:JSON.stringify({run_id:data.run_id,rfq:plan.rfq,revision:plan.revision,action,reason:reason||(action==='reject'?'Tidak disetujui Direktur BIZ.':'')})});
      const result=await response.json();
      let current;try{current=JSON.parse(sessionStorage.getItem('biz.floor.auth:director')??'null');}catch{}
      if(current?.token!==session.token||epoch!==panel.dataset.decisionEpoch)return;
      if(response.status===409&&Array.isArray(result.plans)){
        panel.dataset.decisionNotice=result.error??'Usulan sudah berubah. Tinjau versi terkini sebelum memilih Ya atau Tidak.';
        delete panel.dataset.detailRfq;renderDirectorWorkspace(panel,{...data,plans:result});return;
      }
      if(!response.ok)throw new Error(result.error??'Keputusan belum tersimpan.');
      const outcome=result.decision_result?.state??result.plans?.find(p=>p.rfq===plan.rfq)?.state;
      panel.dataset.decisionNotice=outcome==='revised'?'Usulan lama diganti. Agen sedang menyusun pengganti; belum ada PO atau dana dicadangkan.':action==='reject'?'Keputusan Tidak tersimpan. Usulan ditutup.':'Keputusan Ya tersimpan. Penerbitan PO menunggu giliran aman dan pemeriksaan akhir.';
      delete panel.dataset.detailRfq;renderDirectorWorkspace(panel,{...data,plans:result});
    }catch(error){if(notice)notice.textContent=error.message;}
    finally{
      busy=false;delete panel.dataset.deciding;
      for(const [button,disabled] of previous)button.disabled=disabled;
    }
  }
  function details(plan){
    panel.dataset.detailRfq=plan.rfq;
    const issues=plan.issues??[];
    panel.innerHTML='<button type="button" id="director-back">← Daftar usulan</button><section class="director-order-detail"><div class="director-document-head"><div><p class="workspace-kicker">USULAN PENGADAAN / '+esc(plan.rfq)+'</p><h2>'+esc(plan.product)+'</h2></div><span class="workspace-badge director-state-'+esc(plan.state)+'">'+esc(labels[plan.state]??plan.state)+'</span></div><div class="director-proposal-summary"><article><span>Jumlah pengadaan</span><strong>'+esc(plan.quantity)+' <small>unit</small></strong></article><article><span>Total faktur usulan</span><strong>'+esc(plan.invoice==null?'—':rupiah(plan.invoice))+'</strong></article><article><span>Estimasi selesai</span><strong>'+esc(plan.estimated_days==null?'Belum tersedia':'Hari '+(plan.current_day+plan.estimated_days))+'</strong><small>Estimasi sampai PO terbit</small></article></div><div class="director-explanation"><h3>Keterangan usulan</h3><p>'+esc(plan.reason)+'</p>'+(plan.revises?'<p class="director-refresh-note">Usulan pengganti '+esc(plan.revises)+'. Tenggat sebelumnya: hari '+esc(plan.previous_deadline_day??'—')+'; tenggat usulan ini: hari '+esc(plan.deadline_day)+'. Perubahan memerlukan keputusan baru.</p>':'')+'</div>'+floorTable('Rincian biaya & kelayakan',['Keterangan','Nilai'],[
      ['Biaya barang',plan.goods_cost==null?'—':rupiah(plan.goods_cost)],['Ongkir',plan.freight==null?'—':rupiah(plan.freight)],['PPN',plan.vat==null?'—':rupiah(plan.vat)],['Total faktur',plan.invoice==null?'—':rupiah(plan.invoice)],['Tenggat usulan','Hari '+(plan.deadline_day??'—')],['Hari simulasi saat ini',plan.current_day],['Pemeriksaan saat usulan disusun',Object.entries(plan.checks??{}).map(([k,v])=>({cash:'Kas',budget:'Anggaran',profit:'Margin'}[k]??k)+': '+(v?'memenuhi':'belum memenuhi')).join(' · ')]])+'</section>';
    panel.querySelector('#director-back').onclick=()=>{delete panel.dataset.detailRfq;renderDirectorWorkspace(panel,data);};
    if(!['pending','stale'].includes(plan.state))return;
    const form=document.createElement('form');form.className='director-decision';
    form.innerHTML='<div class="director-readiness '+(issues.length?'needs-update':'ready')+'"><strong>'+(issues.length?'Kondisi usulan sudah berubah':'Siap ditinjau Direktur')+'</strong><p>'+esc(issues.length?issues.join(' '):'Usulan memenuhi pemeriksaan terkini. Kondisi diperiksa kembali sebelum PO diterbitkan.')+'</p>'+(issues.length?'<p>Jika memilih Ya, agen menyiapkan usulan pengganti. Anda tetap perlu menyetujui usulan baru sebelum PO terbit.</p>':'')+'</div><p class="workspace-kicker">KEPUTUSAN MANUSIA</p><h3>Setujui usulan pengadaan ini?</h3><label>Keterangan keputusan <span class="decision-optional">Opsional</span><textarea name="reason" maxlength="2000" placeholder="Tambahkan keterangan keputusan bila diperlukan."></textarea></label><div class="decision-actions"><button type="submit" class="primary" value="approve"><span>Ya</span><small>'+(issues.length?'Minta usulan terkini':'Setujui usulan')+'</small></button><button type="submit" class="danger" value="reject"><span>Tidak</span><small>Tolak usulan ini</small></button></div><p role="status" aria-live="polite"></p>';
    form.onsubmit=event=>{
      event.preventDefault();
      return decide(plan,event.submitter?.value,form.elements.reason.value.trim(),form.querySelector('[role="status"]'),[...form.querySelectorAll('button'),panel.querySelector('#director-back')]);
    };
    panel.append(form);
  }
  const selected=plans.find(p=>p.rfq===panel.dataset.detailRfq);
  if(selected){details(selected);return;}
  const pending=plans.filter(p=>['pending','stale','approved'].includes(p.state));
  const history=plans.filter(p=>!['pending','stale','approved'].includes(p.state));
  const table=items=>'<div class="workspace-table director-proposals"><table><thead><tr><th>RFQ</th><th>Produk</th><th>Unit</th><th>Total usulan</th><th>Status</th><th class="director-actions-heading">Keputusan</th></tr></thead><tbody>'+items.map(p=>{
    const actionable=['pending','stale'].includes(p.state);
    const disabled=actionable?'':' disabled';
    return '<tr class="director-proposal-row" data-rfq="'+esc(p.rfq)+'"><td data-label="RFQ"><span class="director-rfq">'+esc(p.rfq)+'</span></td><td data-label="Produk"><strong class="director-product">'+esc(p.product)+'</strong>'+(p.issues?.length?'<small class="director-row-warning">Kondisi berubah · Ya meminta usulan terbaru</small>':'')+'</td><td data-label="Unit">'+esc(p.quantity)+'</td><td data-label="Total usulan"><strong class="director-invoice">'+esc(p.invoice==null?'—':rupiah(p.invoice))+'</strong></td><td data-label="Status"><span class="workspace-badge director-state-'+esc(p.state)+'">'+esc(labels[p.state]??p.state)+'</span></td><td class="director-action-cell"><div class="director-row-actions" role="group" aria-label="Tindakan '+esc(p.rfq)+'"><button type="button" class="director-quick-yes" data-decision="approve" data-rfq="'+esc(p.rfq)+'" aria-label="Ya, setujui '+esc(p.rfq)+'"'+disabled+'><span aria-hidden="true">✓</span> Ya</button><button type="button" class="director-quick-no" data-decision="reject" data-rfq="'+esc(p.rfq)+'" aria-label="Tidak, tolak '+esc(p.rfq)+'"'+disabled+'><span aria-hidden="true">×</span> Tidak</button><button type="button" class="director-quick-detail" data-order="'+esc(p.rfq)+'">Detail pesanan <span aria-hidden="true">↗</span></button></div></td></tr>';
  }).join('')+'</tbody></table></div>';

  panel.innerHTML='<div class="director-queue-heading"><div><p class="workspace-kicker">KEPUTUSAN PENGADAAN</p><h2>Usulan untuk Direktur</h2><p>Putuskan langsung dari daftar, atau buka detail untuk meninjau keterangan dan biaya.</p></div><span class="workspace-badge">'+pending.filter(p=>p.state!=='approved').length+' perlu keputusan</span></div>'+
    ((data.plans.refreshing??[]).length?'<div class="director-refreshing"><strong>Agen sedang memperbarui '+data.plans.refreshing.length+' usulan</strong><p>'+esc(data.plans.refreshing.map(p=>p.product).join(' · '))+'. Pengganti akan muncul setelah negosiasi dan pemeriksaan Keuangan selesai.</p></div>':'')+
    (pending.length?table(pending):'<p class="workspace-empty">Belum ada usulan yang menunggu keputusan. Dunia simulasi tetap berjalan.</p>')+
    '<p class="director-inline-feedback" data-decision-feedback role="status" aria-live="polite"></p>'+
    (history.length?'<details class="director-plan-history"><summary>Riwayat usulan · '+history.length+'</summary>'+table(history.slice(0,20))+'</details>':'')+
    floorTable('Evaluasi hasil pengadaan',['Indikator','Hasil'],[['Pesanan terbit',data.evaluation.orders],['Unit dipenuhi',data.evaluation.accepted],['Unit rusak',data.evaluation.damaged],['Faktur lunas',data.evaluation.paid],['Faktur ditahan',data.evaluation.invoice_hold],['Total faktur PO',rupiah(data.evaluation.total_cost)]])+
    floorTable('Riwayat keputusan',['RFQ','Keputusan','Akun','Hari'],data.recent_decisions.map(d=>[d.rfq,({approve:'Ya',reject:'Tidak',auto_refresh:'Usulan diperbarui agen',revise:'Revisi (riwayat)'}[d.action]??d.action),d.actor,d.day]));
  if(panel.dataset.decisionNotice)panel.insertAdjacentHTML('afterbegin','<p class="director-decision-feedback" role="status">'+esc(panel.dataset.decisionNotice)+'</p>');
  panel.querySelectorAll('[data-decision]').forEach(button=>button.onclick=()=>{
    const plan=plans.find(item=>item.rfq===button.dataset.rfq);
    if(plan)return decide(plan,button.dataset.decision,'',panel.querySelector('[data-decision-feedback]'));
  });
  panel.querySelectorAll('[data-order]').forEach(b=>b.onclick=()=>details(plans.find(p=>p.rfq===b.dataset.order)));
}

function updateDirectorNotice(count){
  const total=Number.isInteger(count)&&count>0?count:0;
  for(const id of ['director-notice-map','director-notice-floor','director-notice-board','director-notice-portal']){
    const badge=$(id);if(!badge)continue;
    const board=id==='director-notice-board';
    const ownRoom=typeof roomKey!=='undefined'&&roomKey==='director';
    badge.hidden=!total||(board&&!ownRoom);
    badge.textContent=String(total);
    badge.setAttribute('aria-label',total+' pengajuan perlu ditinjau');
  }
}

(()=>{
  let reading=false;
  async function refreshNotice(){
    const district=!!$('biz-tower-badge')&&(typeof roomKey==='undefined'||roomKey===null||roomKey==='director')&&!$('world')?.hidden;
    const active=district||document.body.dataset.workspaceFloor==='director';
    let session;try{session=JSON.parse(sessionStorage.getItem('biz.floor.auth:director')??'null');}catch{}
    if(!active||!session){updateDirectorNotice(0);return;}
    if(document.hidden||reading||document.querySelector('dialog[open]'))return;
    reading=true;
    try{
      const response=await fetch('/api/companies/biz/floors/director',{headers:{Authorization:'Bearer '+session.token},cache:'no-store'});
      const current=()=>{try{return JSON.parse(sessionStorage.getItem('biz.floor.auth:director')??'null')?.token===session.token;}catch{return false;}};
      if(!current())return;
      if(!response.ok){updateDirectorNotice(0);return;}
      const data=await response.json();
      if(current())updateDirectorNotice(data.pending_count);
    }catch{updateDirectorNotice(0);}finally{reading=false;}
  }
  setInterval(refreshNotice,2000);
})();
