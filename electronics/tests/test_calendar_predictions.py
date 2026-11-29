import json,sqlite3,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from agents import calendar
from database import storage
from predictive import bundle,probability,demand_prediction
from approval_fixture import approve_pending

class CalendarTests(unittest.TestCase):
    def test_hours_and_day_do_not_depend_on_queue(self):
        w=agent.new_world("healthy");day=w['day']
        w['calendar']['minute']=1010;calendar.advance(w)
        self.assertFalse(w['calendar']['store_open'])
        self.assertTrue(all(r['closed'] for r in w['daily_demand'].values()))
        w['calendar']['minute']=1430;calendar.advance(w)
        self.assertEqual(w['day'],day+1)
        self.assertEqual(len([r for r in w['daily_demand'].values() if r['day']==day]),9)
        self.assertFalse(w['calendar']['store_open'])
        w['calendar']['minute']=470;calendar.advance(w);self.assertTrue(w['calendar']['store_open'])

    def test_daily_events_persist_once_and_zero_days(self):
        w=agent.new_world('healthy');w['run_id']='calendar-test';p=w['products'][0]
        calendar.record(w,p,'requested',5,1);calendar.record(w,p,'sold',2,1);calendar.record(w,p,'unfilled',3,1)
        calendar.close_day(w,w['day']);db=sqlite3.connect(':memory:');storage.create_schema(db)
        storage.save_world(db,w);storage.save_world(db,w)
        self.assertEqual(db.execute('select count(*) from demand_events').fetchone()[0],3)
        rows=[json.loads(r[0]) for r in db.execute('select payload from daily_demand')]
        self.assertEqual(len(rows),9);self.assertEqual(sum(r['requested'] for r in rows),5)
        self.assertEqual(sum(r['unfilled'] for r in rows),3)
        storage.clear_scenario(db);self.assertEqual(db.execute('select count(*) from daily_demand').fetchone()[0],0);db.close()

    def test_models_and_independent_risk_ranking(self):
        data=bundle();self.assertIsNotNone(data)
        self.assertGreater(probability('damage',[3,2,35,1,35,0]),probability('damage',[0,0,1,6,8,1]))
        self.assertGreater(probability('response',[1.25,.3,3]),probability('response',[.85,1.5,1]))
        p={'demand_dataset':{str(d):{'requested':3} for d in range(1,9)}}
        self.assertIsNotNone(demand_prediction(p,9))
        self.assertIsNone(demand_prediction({'demand_dataset':{}},9))

    def test_calendar_purchase_requires_human_and_settles_without_time_jump(self):
        w=agent.new_world('supply');w['calendar']['minutes_per_turn']=30
        for _ in range(1400):
            previous=w['day'];agent.step(w,'supply')
            self.assertLessEqual(w['day']-previous,1)
            drafts=w.get('procurement_drafts',{})
            if any(d['state']=='pending' for d in drafts.values()):
                self.assertEqual(w.get('purchase_count',0),0)
                break
        else:self.fail('No draft produced')
        approve_pending(w)
        for _ in range(1600):
            agent.step(w,'supply')
            if (w.get('last_purchase') or {}).get('orders') and all(o['status']=='paid' for o in w['last_purchase']['orders']):break
        else:self.fail('Approved calendar procurement did not settle')
        self.assertEqual(w['purchase_count'],1)
        self.assertTrue(any(r['visitors'] for r in w['daily_demand'].values()))

if __name__=='__main__':unittest.main()
