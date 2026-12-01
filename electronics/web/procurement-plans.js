const procurementDecisionLabels={
  pending:'Menunggu persetujuan Direktur BIZ',stale:'Perlu revisi',committed:'PO diterbitkan',
  feasible:'Lolos Keuangan · menunggu manusia',queued:'Disetujui · menunggu penerbitan',
  review:'Dalam pemeriksaan',approved:'Disetujui',held:'Ditahan',no_offer:'Tidak ada penawaran yang layak',
};
const forecastUnits=value=>value==null?'—':Number(value).toLocaleString('id-ID',{maximumFractionDigits:2});

function renderProcurementPlans(container,data,decide){
  const previous=container.dataset.planRun===data.run_id?container.querySelector('select')?.value:null;
  const plans=data.plans;
  container.dataset.planRun=data.run_id??'';
  if(!plans.length){
    container.textContent='Belum ada rencana pengadaan di sesi ini.';
    return;
  }
  const selected=plans.find(plan=>plan.rfq===previous)??plans.find(plan=>plan.rfq===data.active_rfq)??plans[0];
  const signature=JSON.stringify([data.can_decide,data.run_id,data.active_rfq,plans.map(plan=>[plan.rfq,plan.tick,plan.human_approval]),selected.rfq]);
  if(container.dataset.planSignature===signature&&container.querySelector('select'))return;
  const wasFocused=document.activeElement===container.querySelector('select');
  container.dataset.planSignature=signature;
  container.innerHTML='<label class="procurement-plan-select">Rencana pengadaan<select>'+
    plans.map(plan=>'<option value="'+esc(plan.rfq)+'"'+(plan===selected?' selected':'')+'>'+
      esc([plan.rfq,plan.product,plan.rfq===data.active_rfq?'Aktif':null].filter(Boolean).join(' · '))+'</option>').join('')+
    '</select></label><div class="procurement-plan-tables"></div>';
  const select=container.querySelector('select');
  const tables=container.querySelector('.procurement-plan-tables');
  const show=plan=>{
    if(data.can_decide&&typeof sessionStorage!=='undefined'){
      let seen=[];try{seen=JSON.parse(sessionStorage.getItem('biz.director.seen')??'[]');}catch{}
      sessionStorage.setItem('biz.director.seen',JSON.stringify([...new Set([...seen,data.run_id+':'+plan.rfq+':'+plan.human_approval?.revision])].slice(-200)));
    }
    tables.innerHTML=procurementPlanTables(plan);
    const human=plan.human_approval;
    if(human){
      const summary=document.createElement('p');
      summary.textContent='Persetujuan manusia: '+(procurementDecisionLabels[human.state]??human.state)+
        ' · Tenggat hari '+human.deadline_day+' · Hari ini '+human.current_day+
        ' · Stok saat ini '+human.current_stock+'. '+(human.reasons??[]).join(' ');
      tables.prepend(summary);
    }
    const dataset=plan.need?.dataset;
    if(dataset){
      const evidence=document.createElement('p');
      evidence.textContent=dataset.source+' · '+dataset.observation_days+' hari pengamatan · '+dataset.method+
        ' · Prakiraan 3 hari '+forecastUnits(dataset.forecast.forecast_3_days)+' unit · ROP '+dataset.forecast.dynamic_rop+
        ' · Stok '+dataset.stock+' · Dalam pengiriman '+dataset.incoming+
        ' · Unit diminta '+(dataset.requested??0)+' · Terjual '+(dataset.sold??0)+
        ' · Gagal karena stok '+(dataset.unfilled??0);
      tables.prepend(evidence);
    }
    if(decide&&data.can_decide!==false&&['pending','stale'].includes(human?.state)){
      const form=document.createElement('form');
      form.className='procurement-approval-form';
      const reason=document.createElement('textarea');
      reason.setAttribute('aria-label','Alasan revisi atau penolakan');
      reason.placeholder='Alasan revisi atau penolakan';
      reason.maxLength=2000;
      form.append(reason);
      for(const [action,label] of [['approve','Setujui'],['revise','Minta revisi'],['reject','Tolak']]){
        if(action==='approve'&&human.state==='stale')continue;
        const button=document.createElement('button');
        button.className='profile-button';
        button.type='submit';button.value=action;button.textContent=label;
        form.append(button);
      }
      const notice=document.createElement('p');notice.setAttribute('role','status');form.append(notice);
      let submitting=false;
      form.onsubmit=async event=>{
        event.preventDefault();
        if(submitting)return;
        const action=event.submitter?.value;
        if(action!=='approve'&&reason.value.trim().length<5){notice.textContent='Isi alasan minimal 5 karakter.';return;}
        submitting=true;
        form.querySelectorAll('button').forEach(button=>button.disabled=true);
        try{
          const response=await decide({rfq:plan.rfq,run_id:data.run_id,revision:human.revision,action,reason:reason.value.trim()});
          if(response.status===409&&response.data.plans){
            delete container.dataset.planSignature;
            renderProcurementPlans(container,response.data,decide);
            return;
          }
          if(response.status===401||response.status===403){
            container.textContent='Login kembali sebagai Direktur BIZ untuk memutuskan rencana.';
            return;
          }
          if(response.status!==200)throw new Error(response.data.error??'Keputusan belum tersimpan.');
          delete container.dataset.planSignature;
          renderProcurementPlans(container,response.data,decide);
        }catch(error){notice.textContent=error.message;form.querySelectorAll('button').forEach(button=>button.disabled=false);}
        finally{submitting=false;}
      };
      tables.prepend(form);
    }
  };
  show(selected);
  select.onchange=()=>show(plans.find(plan=>plan.rfq===select.value)??selected);
  if(wasFocused)select.focus({preventScroll:true});
}

function procurementPlanTables(plan){
  const missing='Detail belum tercatat';
  const money=value=>value==null?'—':rupiah(value);
  const day=value=>value==null?'—':value+' hari';
  const rate=value=>value==null?'—':new Intl.NumberFormat('id-ID',{style:'percent',maximumFractionDigits:1}).format(value);
  const section=(title,headers,rows,empty=missing)=>'<section><h3>'+esc(title)+'</h3>'+
    (rows.length?'<div class="procurement-plan-scroll"><table><thead><tr>'+
      headers.map(label=>'<th scope="col">'+esc(label)+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map(row=>'<tr>'+row.map(value=>'<td>'+esc(value??'—')+'</td>').join('')+'</tr>').join('')+
      '</tbody></table></div>':'<p>'+esc(empty)+'</p>')+'</section>';
  const facts=(title,rows,empty)=>section(title,['Ukuran','Catatan'],rows,empty);
  const {need,finance,decision}=plan;
  const request=need?.stock_at_request;
  const offers=new Map((plan.offers??[]).map(offer=>[offer.vendor,offer]));
  const invited=new Map((plan.invited??[]).map(item=>[item.vendor,item.capacity]));
  const vendors=[...new Set([...invited.keys(),...offers.keys()])];
  const allocation=plan.allocation??[];
  const routes=plan.carrier_quotes?.length?plan.carrier_quotes.flatMap(lot=>lot.options.map(route=>[
    lot.vendor,route.carrier,route.name,lot.quantity,route.capacity,day(route.lead_days),money(route.freight),
    rate(route.late_probability),route.selected?'Terpilih':route.online===false?'Offline':route.eligible?'Layak':'Di luar batas',
  ])):[...offers.values()].flatMap(offer=>(offer.routes??[]).map(route=>[
    offer.vendor,route.carrier,route.name,'—',route.capacity,day(route.lead_days),'—',rate(route.late_probability),
    route.online===false?'Offline':'Tawaran awal',
  ]));
  const needRows=[
    ['Model',plan.product],['Jumlah diminta',need?.requested_units??plan.requested_units],
    ['Stok saat kebutuhan muncul',request?.stock??missing],['Titik pesan ulang',request?.reorder_point??missing],
    ['Permintaan saat pengecekan',request?.demand??missing],['Pemicu',request?.triggers?.join(' ')||missing],
    ['Stok saat RFQ',need?.stock_at_rfq??missing],['Tenggat sejak pengajuan',need?day(need.deadline_days):missing],
  ];
  if(need?.dataset){
    const d=need.dataset,f=d.forecast??{};
    needRows.push(['Sumber permintaan',d.source],['Hari pengamatan',d.observation_days],['Metode prakiraan',f.method??d.method],['Prakiraan 3 hari',forecastUnits(f.forecast_3_days)],['Safety stock',f.safety_stock],['ROP dinamis',f.dynamic_rop],['PO belum diterima',d.incoming],['Rekomendasi unit',d.recommended_units]);
  }
  const financeRows=finance?[
    ['Dasar perhitungan',finance.source==='allocation'?'Penyaringan dana saat alokasi':'Pemeriksaan Agent Keuangan'],
    ['Biaya barang',money(finance.goods_cost)],['Ongkir',money(finance.freight)],['PPN',money(finance.vat)],
    ['Total tagihan',money(finance.invoice)],['Kas bebas setelah komitmen',money(finance.cash_after_reservations)],
    ['Anggaran pengadaan',money(finance.fund)],['Dana tersedia',money(finance.available)],
    [finance.shortfall>0?'Kekurangan dana':'Sisa dana jika dibeli',money(finance.shortfall>0?
      finance.shortfall:Math.max(0,finance.available-finance.invoice))],
    ['Proyeksi omzet sebelum PPN',money(finance.revenue)],['Proyeksi laba kotor jika seluruh unit terjual',money(finance.profit)],
    ['Target laba kotor terhadap biaya barang dan ongkir',rate(finance.minimum_markup)],
  ]:[];
  const checks=finance?.checks;
  if(checks)financeRows.push(
    ['Cek kas',checks.cash?'Memenuhi':'Kurang'],['Cek anggaran',checks.budget?'Memenuhi':'Kurang'],
    ['Cek target laba',checks.profit?'Memenuhi':'Di bawah target']);
  return facts('1. Kebutuhan',needRows)+
    section('2. Penawaran vendor',['Vendor','Kapasitas','Harga terakhir / unit','Status'],
      vendors.map(vendor=>{
        const quote=offers.get(vendor);
        return [vendor,quote?.capacity??invited.get(vendor),money(quote?.price),
          quote?(quote.accepted?'Sepakat':'Gagal sepakat'):'Menunggu penawaran'];
      }),need?'Belum ada penawaran':missing)+
    section('Pilihan ekspedisi',['Vendor','Ekspedisi','Layanan','Unit lot','Kapasitas','ETA','Ongkir','Risiko terlambat','Status'],routes,
      need?'Belum ada penawaran ekspedisi':missing)+
    section(plan.funding_option?'3. Alokasi yang dapat diajukan jika dana cukup':'3. Alokasi',
      ['Vendor','Jumlah','Harga / unit','Ekspedisi','ETA','Ongkir','PPN','Tagihan'],
      allocation.map(lot=>[lot.vendor,lot.quantity,money(lot.unit_cost),
        [lot.route?.carrier,lot.route?.name].filter(Boolean).join(' · '),day(lot.lead_days),
        money(lot.freight),money(lot.vat),money(lot.invoice)]),
      decision?.state==='no_offer'?'Tidak ada alokasi yang memenuhi syarat.':need?'Belum ada alokasi':missing)+
    facts('4. Pemeriksaan Keuangan',financeRows,
      decision?.state==='no_offer'?'Rencana belum mencapai tahap pemeriksaan Keuangan.':need?'Menunggu pemeriksaan':missing)+
    facts('5. Keputusan PO',decision?[
      ['Hasil',procurementDecisionLabels[decision.state]],['Giliran',decision.tick],['Nomor PO',decision.po],
      ['Alasan',decision.reasons?.join(' ')],
    ]:[],need?'Belum ada keputusan PO':missing)+
    (plan.actual?.length?section('Realisasi setelah penerimaan',['Nomor lot','Vendor','Dipesan','Lolos','Rusak','Tagihan awal',
      'Tagihan sesuai inspeksi','Dibayar','Status'],
      plan.actual.map(lot=>[lot.id,lot.vendor,lot.quantity,lot.received_quantity,lot.damaged_quantity,money(lot.invoice_original),
        money(lot.expected_invoice),money(lot.paid_invoice),({
          inspected:'Diperiksa',invoice_hold:'Faktur ditahan',corrected:'Faktur dikoreksi',paid:'Dibayar',
        })[lot.status]??lot.status])):'');
}

