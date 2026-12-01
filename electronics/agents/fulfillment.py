"""Yield blocked deliveries so approved procurement can dispatch independently."""
from .availability import held_partner
from .approval import open_product
from supply_chain import activate_order

PHASES = {'packing','shipping','receive','invoice_check','invoice_correction'}


def blocked(world, phase, case):
    if held_partner(world, phase, case):
        return True
    clock = world.get('calendar')
    if not clock:
        return False
    if phase in {'packing','receive','invoice_correction'} and not 480 <= clock['minute'] < 1020:
        return True
    if phase == 'receive':
        order = next((o for o in case.get('orders',[]) if o.get('id') == case.get('active_order_id')),None)
        return bool(order and world['day'] < order['arrival_day'])
    return False


def park(world):
    case = world['case']
    queue = world.setdefault('fulfillment_queue',[])
    if not any(entry['case']['batch_id'] == case['batch_id'] for entry in queue):
        queue.append(dict(case=case,phase=world['phase'],purchase=world['last_purchase']))
    world.update(case=None,phase='buyer')


def prioritize_arrivals(world,case):
    current=next((order for order in case.get('orders',[]) if order.get('id')==case.get('active_order_id')),None)
    ready=min((order for order in case.get('orders',[]) if order.get('status')=='shipping'
               and order['arrival_day']<=world['day']),
              key=lambda order:(order['arrival_day'],order['id']),default=None)
    if ready and current and ready['arrival_day']<current['arrival_day']:
        activate_order(case,ready)


def schedule(world):
    """Switch only at idle or blocked fulfillment phases; never skip PO rechecks."""
    if 'calendar' not in world:
        return
    case, phase = world.get('case') or {}, world['phase']
    if phase=='receive':
        prioritize_arrivals(world,case)
    can_yield = bool(case.get('batch_id') and phase in PHASES and blocked(world,phase,case))
    if phase != 'buyer' and not can_yield:
        return
    queue = world.setdefault('fulfillment_queue',[])
    for entry in queue:
        if entry['phase']=='receive':prioritize_arrivals(world,entry['case'])
    ready = next((entry for entry in queue if not blocked(world,entry['phase'],entry['case'])),None)
    if ready:
        queue.remove(ready)
        if can_yield:
            park(world)
        world.update(case=ready['case'],phase=ready['phase'],last_purchase=ready['purchase'])
        return
    planning_ready=any(not open_product(world,product) for product in world.get('restock_requests',{}))
    if can_yield and (planning_ready or any(d['state']=='approved' for d in world.get('procurement_drafts',{}).values())):
        park(world)


def reconnect(world):
    """Restore case/order aliases that JSON serializes as independent objects."""
    for entry in world.get('fulfillment_queue',[]):
        entry['case']['orders'] = entry['purchase']['orders']
        if (world.get('last_purchase') or {}).get('batch_id') == entry['case']['batch_id']:
            world['last_purchase'] = entry['purchase']


def purchases(world):
    return [entry['purchase'] for entry in world.get('fulfillment_queue',[])]
