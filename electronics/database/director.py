"""Reports addressed to the director, without operational allocation or routing."""
from .floors import director_plans, orders

def overview(db, world):
    plans = director_plans(db,world)
    deliveries = orders(world,db)
    decisions = db.execute('SELECT rfq,actor,action,tick,day FROM procurement_approval_audit WHERE run_id=? ORDER BY id DESC LIMIT 20', (world['run_id'],)).fetchall()
    from simulation_clock import state
    simulation = state(db) if db.execute("SELECT 1 FROM sqlite_master WHERE name='simulation_runtime'").fetchone() else None
    return dict(run_id=world['run_id'], tick=world['tick'], day=world['day'], plans=plans,simulation=simulation,
                pending_count=sum(p['state'] in {'pending','stale'} for p in plans['plans']),
                evaluation=dict(orders=len(deliveries), units=sum(o.get('quantity') or 0 for o in deliveries),
                                accepted=sum(o.get('received_quantity') or 0 for o in deliveries),
                                damaged=sum(o.get('damaged_quantity') or 0 for o in deliveries),
                                paid=sum(o.get('status')=='paid' for o in deliveries),
                                invoice_hold=sum(o.get('status')=='invoice_hold' for o in deliveries),
                                total_cost=sum(o.get('invoice') or 0 for o in deliveries)),
                recent_decisions=[dict(zip(('rfq','actor','action','tick','day'), row)) for row in decisions])
