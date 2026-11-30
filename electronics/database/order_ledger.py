"""Read the full current-run order ledger, including pre-upgrade cycle snapshots."""
import json


def legacy_orders(report):
    trace = report.get('plan_trace') or {}
    actual = {row['id']:row for row in trace.get('actual') or [] if row.get('id')}
    allocation = trace.get('allocation') or []
    for lot in (report.get('delivery_schedule') or {}).get('lots') or []:
        order_id = lot.get('order_key','')
        if not order_id.startswith('PO-'):
            continue
        original = next((row for row in allocation if row.get('vendor') == lot.get('vendor')
                         and row.get('quantity') == lot.get('units')), {})
        yield {**original,'id':order_id,'vendor':lot.get('vendor'),'product':lot.get('product'),
               'product_label':lot.get('product_label'),'quantity':lot.get('units',0),
               'status':lot.get('invoice_status','planned'), **actual.get(order_id,{})}


def persisted_orders(db, run_id):
    found = {}
    for (payload,) in db.execute('SELECT payload FROM procurement_cycles ORDER BY tick,cycle'):
        report = json.loads(payload)
        if report.get('run_id') not in (None,run_id):
            continue
        trace = report.get('plan_trace') or {}
        rows = trace['delivery_orders'] if 'delivery_orders' in trace else legacy_orders(report)
        for order in rows or []:
            if order.get('id'):
                found[order['id']] = order
    return found
