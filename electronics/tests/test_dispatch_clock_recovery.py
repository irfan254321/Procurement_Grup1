"""Regression checks for queued approvals, persistent fleet visuals and demo recovery."""
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Thread
from urllib.request import urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
import simulation_clock
from agents import approval, calendar
from agents.fulfillment import purchases
from agents import vendor_agent, fulfillment
from agents.base import DecisionContext
from database import accounts, floors, storage
from company_registry import COMPANY_NAMES
from finance import balance_sheet
from web_views import visual_world, public_world


class DispatchClockRecoveryTests(unittest.TestCase):
    def test_shipping_reorders_real_eta_after_risk_delay(self):
        def order(identity,lead):
            return dict(id=identity,vendor='TechMart Inc.',quantity=2,unit_cost=10,cost=20,
                        freight=0,invoice=22.2,arrival_day=lead,lead_days=lead,route={},status='packing')
        first,second=order('first',2),order('second',3)
        case=dict(product='Laptop',vendor='TechMart Inc.',restock=2,orders=[first,second],active_order_id='first')
        world=dict(calendar={},day=0,tick=1,history=[],case=case)
        context=DecisionContext(lambda *args:True,lambda *args:'QA',{})
        class Outcomes:
            def __init__(self):self.values=iter([0,1])
            def random(self):return next(self.values)
            def randint(self,*args):return 2
        with patch('predictive.environment_risk',return_value=(.5,0)):
            vendor_agent.shipping(context,world,case,None,0,Outcomes(),'supply','supply')
        self.assertEqual(first['arrival_day'],4)
        self.assertEqual([o['id'] for o in case['orders']],['second','first'])
        self.assertEqual(case['active_order_id'],'second')
        self.assertEqual(first['promised_day'],2,'A real delay must retain the original promise')

    def test_saved_waiting_case_receives_earlier_arrival_before_delayed_active_truck(self):
        delayed=dict(id='delayed',vendor='TechMart Inc.',quantity=2,unit_cost=10,cost=20,
                     freight=0,invoice=22.2,arrival_day=5,status='shipping')
        ready={**delayed,'id':'ready','arrival_day':4}
        case=dict(batch_id='PO-1',orders=[delayed,ready],active_order_id='delayed')
        world=dict(calendar={'minute':600},day=4,phase='receive',case=case,
                   last_purchase={'batch_id':'PO-1','orders':case['orders']})
        fulfillment.schedule(world)
        self.assertEqual(case['active_order_id'],'ready')
        self.assertEqual(world['phase'],'receive')
        self.assertNotIn('received_quantity',ready,'Scheduling cannot invent receipt before the Stock agent runs')
        case['active_order_id']='delayed'
        purchase=world['last_purchase']
        world.update(phase='buyer',case=None,fulfillment_queue=[dict(case=case,purchase=purchase,phase='receive')])
        fulfillment.schedule(world)
        self.assertEqual(world['case']['active_order_id'],'ready','A restored parked case must also use the earliest ETA')

    def test_new_product_is_planned_while_first_delivery_waits_without_second_approval(self):
        world=agent.new_world('healthy');world['run_id']='planning-during-delivery'
        for _ in range(300):
            agent.step(world,'healthy')
            draft=next((d for d in world.get('procurement_drafts',{}).values()
                        if d['state']=='pending' and not approval.problems(world,d)),None)
            if draft:
                approval.decision(world,dict(run_id=world['run_id'],rfq=draft['rfq'],revision=draft['revision'],action='approve'),'direktur.biz')
                break
        else:self.fail('No first feasible proposal')
        for _ in range(250):
            agent.step(world,'healthy')
            if world['phase']=='receive':break
        else:self.fail('First shipment never departed')
        first=floors.orders(world)[0]
        self.assertGreater(first['arrival_day'],world['day'])
        product=next(p for p in world['products'] if p['name']!=draft['product'])
        world['queue']=[]
        world['restock_requests']={product['name']:dict(product=product['name'],quantity=0,buy=False,demand=6)}
        agent.step(world,'healthy')
        self.assertNotEqual(world['phase'],'receive','A waiting truck must yield to retail and a new product RFQ')
        self.assertTrue(world['fulfillment_queue'])
        for _ in range(250):
            agent.step(world,'healthy')
            if any(d['product']==product['name'] and d['state']=='pending'
                   for d in world['procurement_drafts'].values()):break
        else:self.fail('New product never reached human review while first delivery waited')
        self.assertLess(world['day'],first['arrival_day'])
        self.assertEqual(world.get('purchase_count'),1,'The second plan still requires a human Yes')
        self.assertTrue(any(o['status']=='shipping' for o in floors.orders(world)))

    def test_concurrent_asset_requests_do_not_drop_login_dependencies(self):
        with agent.ExclusiveHTTPServer(('127.0.0.1',0),agent.Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                barrier=Barrier(40)
                def fetch(index):
                    barrier.wait(timeout=10)
                    with urlopen(f'http://127.0.0.1:{server.server_address[1]}/floor-workspace.js?qa={index}',timeout=10) as response:
                        return response.status==200 and b'openFloorWorkspace' in response.read()
                with patch.object(agent.Handler,'log_message',lambda *args:None),ThreadPoolExecutor(max_workers=40) as pool:
                    self.assertTrue(all(pool.map(fetch,range(40))))
            finally:
                server.shutdown();thread.join(timeout=5)

    def pending_pair(self):
        world=agent.new_world('healthy');world['run_id']='parallel-dispatch'
        for _ in range(600):
            agent.step(world,'healthy')
            drafts=[d for d in world.get('procurement_drafts',{}).values() if d['state']=='pending' and not approval.problems(world,d)]
            if len(drafts)>=2 and world['phase']=='buyer':
                world['calendar']['minute']=600;calendar.update_status(world)
                # Isolate scheduling from a legitimate capacity conflict between POs.
                for name,supplier in world['suppliers'].items():
                    required=sum(o['quantity'] for draft in drafts[:2] for o in draft['case']['orders'] if o['vendor']==name)
                    supplier['capacity']=supplier['capacity_remaining']=max(supplier['capacity'],required)
                for draft in drafts[:2]:
                    approval.decision(world,dict(run_id=world['run_id'],rfq=draft['rfq'],revision=draft['revision'],action='approve'),'direktur.biz')
                return world
        self.fail('No pair of feasible proposals')

    def test_approved_second_po_dispatches_before_first_arrives_and_both_settle_after_restart(self):
        world=self.pending_pair();day=world['day']
        for _ in range(35):
            agent.step(world,'healthy')
            if world['purchase_count']==2 and world['phase']=='receive':break
        self.assertEqual(world['day'],day)
        self.assertEqual(world['purchase_count'],2)
        self.assertTrue(world['fulfillment_queue'])
        deliveries=floors.orders(world)
        self.assertTrue(all(order['status']=='shipping' for order in deliveries))
        self.assertFalse(any('received_quantity' in order for order in deliveries))
        self.assertAlmostEqual(world['reserved'],sum(o['invoice_original'] for o in deliveries),places=4)
        with closing(sqlite3.connect(':memory:')) as db:
            storage.create_schema(db);storage.save_world(db,world);world=agent.load_world(db)
            for entry in world['fulfillment_queue']:
                self.assertIs(entry['case']['orders'],entry['purchase']['orders'])
            for _ in range(1400):
                agent.step(world,'healthy')
                if all(o['status']=='paid' for o in floors.orders(world)):
                    break
            self.assertEqual(world['purchase_count'],2)
            self.assertTrue(all(o['status']=='paid' for o in floors.orders(world)))
            self.assertAlmostEqual(world['reserved'],0,places=4)
            self.assertFalse(world['fulfillment_queue'])

    def test_visual_shipments_survive_waiting_events_without_exposing_private_fields(self):
        world=self.pending_pair()
        for _ in range(35):
            agent.step(world,'healthy')
            if world['purchase_count']==2 and world['phase']=='receive':break
        public=visual_world(world);shipments=public['shipments']
        self.assertTrue(shipments)
        world['history'].insert(0,dict(tick=world['tick']+1,role='stock',title='Menunggu kedatangan barang',detail='Internal'))
        self.assertEqual(visual_world(world)['shipments'],shipments)
        self.assertNotIn('fulfillment_queue',public_world(world))
        for shipment in shipments:
            self.assertEqual(set(shipment),{'id','vendor','route'})
            self.assertEqual(set(shipment['route']),{'carrier'})
            self.assertNotIn('PO-',shipment['id'])

    def test_balance_sheet_counts_parked_received_invoices(self):
        world=agent.new_world('healthy')
        world.update(phase='buyer',case=None,fulfillment_queue=[dict(phase='invoice_correction',
            case=dict(expected_invoice=111,accepted_cost=100),purchase={})])
        report=balance_sheet(world)
        self.assertEqual(report['supplier_payable'],111)
        self.assertEqual(report['pending_input_vat'],11)

    def test_clock_runs_600_seconds_day_30_seconds_night_and_preserves_business_hours(self):
        with TemporaryDirectory() as folder:
            target=Path(folder)/'clock.sqlite3'
            connect=lambda:storage.connect(target)
            world=agent.new_world('healthy');world['run_id']='timing';world['calendar']['minute']=360
            with connect() as db,db:
                storage.create_schema(db);storage.save_world(db,world);simulation_clock.ensure_schema(db)
                with patch('simulation_clock.time.time',return_value=1000):
                    simulation_clock.configure(db,running=True,interval_ms=2000)
            def advance(db):
                state=storage.read_world(db);calendar.advance(state);storage.save_world(db,state)
            clock=simulation_clock.SimulationClock(connect,advance)
            stamp=1000
            for _ in range(72):
                with connect() as db:stamp=db.execute('SELECT next_tick_at FROM simulation_runtime').fetchone()[0]
                self.assertTrue(clock.run_once(now=stamp))
            self.assertAlmostEqual(stamp-1000,600,places=2)
            with connect() as db:
                current=storage.read_world(db)
                self.assertEqual(current['calendar']['minute'],1080)
                self.assertFalse(current['calendar']['store_open'])
            night_start=stamp
            for _ in range(72):
                with connect() as db:stamp=db.execute('SELECT next_tick_at FROM simulation_runtime').fetchone()[0]
                self.assertTrue(clock.run_once(now=stamp))
            self.assertAlmostEqual(stamp-night_start,30,places=2)
            with connect() as db:
                current=storage.read_world(db)
                self.assertEqual(current['calendar']['minute'],360)
                self.assertFalse(current['calendar']['store_open'])
                self.assertAlmostEqual(simulation_clock.cadence(db,1000)['effective_interval_ms'],4166.667,places=3)

    def test_other_laptop_recovery_replaces_existing_passwords_and_preserves_business_data(self):
        with TemporaryDirectory() as folder:
            target=Path(folder)/'copied.sqlite3'
            with storage.connect(target) as db,db:
                credentials=accounts.ensure_schema(db,COMPANY_NAMES,mode='random')
                ids=db.execute('SELECT id,username FROM users').fetchall()
                db.execute('CREATE TABLE saved_approvals(value TEXT)')
                db.execute("INSERT INTO saved_approvals VALUES ('keep existing director decisions')")
            command=[sys.executable,'-S',str(Path(agent.__file__).parent/'reset_demo_accounts.py')]
            result=subprocess.run(command,env={**os.environ,'BIZ_DATABASE_PATH':str(target)},text=True,capture_output=True,check=True)
            self.assertIn('14 akun direset',result.stdout)
            with storage.connect(target) as db,db:
                self.assertEqual(db.execute('SELECT id,username FROM users').fetchall(),ids)
                self.assertIn('keep existing',db.execute('SELECT value FROM saved_approvals').fetchone()[0])
                for account in credentials:
                    status,session=accounts.authenticate(db,account['username'],accounts.initial_password(account['company_slug'],mode='demo'))
                    self.assertEqual(status,200,account['username'])
                    self.assertFalse(session['must_change_password'])
