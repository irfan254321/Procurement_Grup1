from pathlib import Path
import sys,json,random,sqlite3
sys.path.insert(0,str(Path('electronics').resolve()))
import agent
from agents import approval
from agents.availability import change_availability
from database import storage,operations
from database.agent_memory import AgentMemory

def run(mode, turns=210):
    world=agent.new_world(mode,rng=random.Random(42))
    world['run_id']='isolated-audit-'+mode
    committed=set();paid=set();events=set();decisions=0;held=False;outage=None
    db=sqlite3.connect(':memory:');storage.create_schema(db)
    try:
        memory=AgentMemory(db)
        for turn in range(turns):
            for draft in list(world.get('procurement_drafts',{}).values()):
                if draft['state'] in {'pending','stale'}:
                    payload={'rfq':draft['rfq'],'revision':draft['revision'],'run_id':world['run_id'],'action':'approve','reason':'Isolated simulation review'}
                    if draft['state']=='stale':payload['action']='revise'
                    approval.decision(world,payload,'direktur.biz');decisions+=1
            agent.step(world,mode,memory=memory)
            operations.capture_turn(db,world)
            assert min(world['cash'],world['fund'],world['reserved'])>=-.01,(mode,'negative money',world['tick'])
            assert all(p['units']>=0 for p in world['products'])
            assert all(s['capacity_remaining']>=0 and min(s['stock'].values())>=0 for s in world['suppliers'].values())
            for product in world['products']:
                assert sum(d['product']==product['name'] and d['state'] in approval.OPEN for d in world.get('procurement_drafts',{}).values())<=1
            purchase=world.get('last_purchase')or{}
            if purchase.get('batch_id'):
                committed.add(purchase['batch_id'])
                for order in purchase.get('orders',[]):
                    if order['status']=='paid':paid.add(order['id'])
            events.update(h['title'] for h in world['history'])
            if mode=='supply' and world['phase']=='packing' and not held:
                outage=world['case']['orders'][0]['route']['carrier'];change_availability(world,outage,False);held=True
            elif outage and world['phase']=='packing':
                change_availability(world,outage,True);outage=None
            if turn==100:
                storage.save_world(db,world);world=storage.read_world(db)
        assert len(committed)==world['purchase_count'],(mode,'PO count mismatch')
        assert db.execute('select count(*) from agent_memory').fetchone()[0]>0
        print(json.dumps({'scenario':mode,'turns':world['tick'],'PO':len(committed),'paid_shipments':len(paid),'decisions':decisions,'damage':bool(world.get('damage_simulated')),'outage_recovered':held,'memory':db.execute('select count(*) from agent_memory').fetchone()[0]}),flush=True)
    finally:db.close()

for scenario in agent.SCENARIOS:run(scenario)
