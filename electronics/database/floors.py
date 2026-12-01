"""Private workspaces. Each projection is owned by exactly one BIZ floor."""
from finance import company_finance
from . import operations
from product_catalogue import catalogue, supplier_catalogue

ACCOUNTS = {'seller':'toko.biz', 'stock':'gudang.biz', 'finance':'keuangan.biz',
            'procurement':'pengadaan.biz', 'deal':'negosiasi.biz', 'director':'direktur.biz'}
LABELS = {'seller':'Toko', 'stock':'Gudang', 'finance':'Keuangan', 'procurement':'Pengadaan',
          'deal':'Negosiasi', 'director':'Direktur'}


def decision_basis(need):
    dataset = need.get('dataset') or {}
    forecast = dataset.get('forecast') or {}
    return dict(source=dataset.get('source'),observation_days=dataset.get('observation_days'),
                stock=dataset.get('stock',need.get('stock_at_rfq')),incoming=dataset.get('incoming'),
                forecast_3_days=forecast.get('forecast_3_days'),dynamic_rop=forecast.get('dynamic_rop'),
                method=dataset.get('method'),recommended_units=dataset.get('recommended_units'),
                quantity_override=dataset.get('quantity_override',False))


def decision_risk(allocation):
    """Unit-weighted estimates only; supplier identities and routes remain private."""
    result = {}
    for key in ('late_probability','damage_probability'):
        known = [(lot.get('quantity') or 0,(lot.get('route') or {}).get(key)) for lot in allocation]
        known = [(quantity,risk) for quantity,risk in known if quantity > 0 and risk is not None]
        units = sum(quantity for quantity,_ in known)
        result[key] = round(sum(quantity*risk for quantity,risk in known)/units,6) if units else None
        result[key+'_units'] = units
    return result


def orders(world, db=None):
    from .order_ledger import persisted_orders
    from agents.fulfillment import purchases
    found = persisted_orders(db,world.get('run_id')) if db is not None else {}
    for purchase in [*world.get('purchase_orders', []),*purchases(world), world.get('last_purchase') or {}, world.get('case') or {}]:
        for order in purchase.get('orders', []):
            if order.get('id'):
                found[order['id']] = order
    return list(found.values())


def director_plans(db, world):
    """Explicit decision document; no operational allocation or routing fields."""
    source = operations.company_procurement_plans(db, world)
    deliveries = orders(world,db)
    plans = []
    for plan in source['plans']:
        human = plan.get('human_approval') or {}
        finance = plan.get('finance') or {}
        need = plan.get('need') or {}
        basis = decision_basis(need)
        allocation = plan.get('allocation') or []
        reason = need.get('reason')
        if not reason and basis['method']:
            reason = (f"Usulan {plan['requested_units']} unit; stok {basis['stock']} unit, "
                      f"prakiraan 3 hari {basis['forecast_3_days']} unit. Dasar: {basis['method']}; "
                      f"{basis['observation_days']} hari pengamatan lengkap.")
        draft = world.get('procurement_drafts', {}).get(plan['rfq'])
        from agents.approval import problems
        issues = problems(world,draft) if draft and draft['state'] in {'pending','stale','approved'} else human.get('reasons') or []
        execution = None
        if draft and draft['state']=='approved':
            execution = dict(label='Antrean penerbitan PO · diperiksa ulang sebelum terbit',state='queued')
        elif draft and draft.get('po'):
            batch = [order for order in deliveries if order['id'].startswith(draft['po']+'-')]
            states = {order.get('status') for order in batch}
            status = ('paid' if states=={'paid'} else 'invoice_hold' if 'invoice_hold' in states or 'corrected' in states else
                      'shipping' if 'shipping' in states else 'packing' if 'packing' in states else
                      'inspected' if 'inspected' in states else 'reserved')
            labels = dict(paid='Selesai · seluruh faktur dibayar',invoice_hold='Pemeriksaan / koreksi faktur',
                          shipping='Barang dalam perjalanan',packing='Pemasok menyiapkan barang',
                          inspected='Barang diterima · pemeriksaan faktur',reserved='PO terbit · menunggu pengemasan')
            execution = dict(po=draft['po'],state=status,label=labels[status],
                             eta_day=max((o.get('arrival_day',world['day']) for o in batch),default=None))
        plans.append(dict(rfq=plan['rfq'], product=plan['product'], quantity=plan['requested_units'],
                          state=human.get('state','preparing'), revision=human.get('revision'),
                          goods_cost=finance.get('goods_cost'), freight=finance.get('freight'),
                          vat=finance.get('vat'), invoice=finance.get('invoice'), profit=finance.get('profit'),
                          deadline_day=human.get('deadline_day'), current_day=world['day'],
                          reason=reason or 'Rencana tersimpan belum memiliki rincian dasar jumlah.',
                          basis=basis,risk_summary=decision_risk(allocation),execution=execution,
                          issues=issues, checks=finance.get('checks') or {},
                          revises=need.get('revises'), previous_deadline_day=need.get('previous_deadline_day'),
                          refresh_reason=need.get('refresh_reason'),
                          estimated_days=max((lot.get('lead_days') or 0 for lot in (plan.get('allocation') or [])),default=None)))
    refreshing = {request['product']:request for request in world.get('restock_requests',{}).values() if request.get('revises')}
    active = world.get('case') or {}
    if active.get('revises') and world['phase'] not in {'buyer','seller','stock','packing','shipping','receive','invoice_check','invoice_correction'} and not world.get('procurement_drafts',{}).get(active.get('rfq_id')):
        refreshing[active['product']] = active
    return dict(run_id=world['run_id'], tick=world['tick'], plans=plans, can_decide=True,
                refreshing=[dict(product=next((p.get('display_name',p['name']) for p in world['products'] if p['name']==name),name),revises=request['revises']) for name,request in refreshing.items()])


def workspace(db, world, floor):
    daily=sorted(world.get("daily_demand",{}).values(),key=lambda r:(r["day"],r["sku"]),reverse=True)[:180]
    base = dict(calendar=world.get("calendar"), **({"daily_demand":daily} if floor in {"seller","stock","procurement"} else {}),run_id=world['run_id'], tick=world['tick'], day=world['day'], floor=floor)
    if floor == 'director':
        from .director import overview
        return {**base, **overview(db,world)}
    if floor == 'seller':
        return {**base, 'products':[{k:p.get(k) for k in ('name','display_name','brand','model','category','units','retail_idr')} for p in world['products']],
                'customers':world.get('queue',[]), 'results':world.get('customer_results',[])[-20:]}
    if floor == 'stock':
        return {**base, 'inventory':[{k:p.get(k) for k in ('name','display_name','units')} for p in world['products']],
                'receipts':[{k:o.get(k) for k in ('id','product_label','quantity','received_quantity','damaged_quantity','status')} for o in orders(world,db)]}
    if floor == 'finance':
        data=company_finance(world)
        data.pop('last_purchase',None)
        sale=data.get('last_sale')
        data['last_sale']={key:sale.get(key) for key in ('day','revenue','cost','total','vat')} if sale else None
        data['checks']=[dict(rfq=plan['rfq'],product=plan['product'],finance=plan.get('finance'),decision=plan.get('decision'))
                        for plan in operations.company_procurement_plans(db,world)['plans']]
        return {**base, 'finance':data, 'invoices':[{k:o.get(k) for k in ('id','vendor','invoice','vat','status','paid_invoice')} for o in orders(world,db)]}
    if floor == 'deal':
        return {**base, 'rounds':[r for r in operations.logs(db,'PT. Biz Indonesia Market') if r['kind']=='negotiation'],
                'schedule':operations.negotiation_schedule(db,'PT. Biz Indonesia Market')}
    return {**base, 'plans':{**operations.company_procurement_plans(db,world),'can_decide':False},
            'suppliers':world['suppliers'], 'orders':orders(world,db), 'requests':world.get('restock_requests',{}),
            'catalogue':catalogue(world['products']),
            'supplier_catalogue':supplier_catalogue(world['products'], world['suppliers'])}
