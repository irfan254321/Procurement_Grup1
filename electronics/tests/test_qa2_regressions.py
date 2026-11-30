"""Accounting, durable procurement reports, cooldowns, and per-execution memory."""
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import sqlite3
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from agents import approval
from agents.availability import change_availability
from agents.base import DecisionContext
from agents.stock_agent import stock
from database import storage,operations,floors,director
from database.agent_memory import AgentMemory
from finance import apply_tax_action,initialize_finance


def world(mode='healthy',calendar_enabled=True):
    w=agent.new_world(mode,calendar_enabled=calendar_enabled);w['run_id']='qa2-regression'
    return w


def approve(w):
    for d in list(w.get('procurement_drafts',{}).values()):
        if d['state']=='pending' and not approval.problems(w,d):
            approval.decision(w,dict(run_id=w['run_id'],rfq=d['rfq'],revision=d['revision'],action='approve'),'direktur.biz')


class QA2Regressions(unittest.TestCase):
    def database(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);storage.create_schema(db)
        return db

    def test_receipt_and_payment_same_turn_are_both_recorded_including_month_rollover(self):
        source=world()
        for _ in range(1800):
            approve(source);agent.step(source,'healthy')
            if source['phase']=='invoice_check' and source['case'].get('damaged_quantity')==0:break
        else:self.fail('No payable invoice')
        for new_month in (False,True):
            with self.subTest(new_month=new_month):
                w=deepcopy(source);w['calendar']['minute']=600
                if new_month:w['day']=30
                p=next(p for p in w['products'] if p['units']>0)
                w['queue']=[dict(id=8001,product=p['name'],quantity=1,buy=True,visit_intent='buy',budget=999999,total_budget=999999)]
                before=deepcopy(w['cash_flow']['periods'][-1]);cash=w['cash'];invoice=w['case']['invoice']
                agent.step(w,'healthy');period=w['cash_flow']['periods'][-1]
                previous_receipts=0 if new_month else before['customer_receipts']
                previous_payments=0 if new_month else before['supplier_payments']
                self.assertAlmostEqual(period['customer_receipts']-previous_receipts,w['last_sale']['total'],places=4)
                self.assertAlmostEqual(period['supplier_payments']-previous_payments,invoice,places=4)
                self.assertAlmostEqual(w['cash'],cash+w['last_sale']['total']-invoice,places=4)
                self.assertAlmostEqual(period['closing_cash'],w['cash'],places=4)
                if new_month:self.assertEqual(period['opening_cash'],cash)

    def test_requote_replaces_uncommitted_allocation_and_preserves_committed_original(self):
        w=world(calendar_enabled=False);p=w['products'][0];db=self.database()
        w.update(phase='procurement',case=dict(product=p['name'],quantity=0,buy=False,restock=6))
        def until_finance():
            for _ in range(180):
                agent.step(w,'healthy');operations.capture_turn(db,w)
                if w['phase']=='finance':return
            self.fail('No finance proposal')
        until_finance();old=w['case']['orders'][0]['vendor'];rfq=w['case']['rfq_id']
        change_availability(w,old,False)
        agent.step(w,'healthy');operations.capture_turn(db,w)
        plan=next(p for p in operations.company_procurement_plans(db,w)['plans'] if p['rfq']==rfq)
        self.assertIsNone(plan['allocation'])
        until_finance()
        actual=[o['vendor'] for o in w['case']['orders']]
        plan=next(p for p in operations.company_procurement_plans(db,w)['plans'] if p['rfq']==rfq)
        self.assertNotIn(old,actual)
        self.assertEqual([o['vendor'] for o in plan['allocation']],actual)
        self.assertEqual(w['purchase_count'],0);self.assertEqual(w['reserved'],0)
        agent.step(w,'healthy');operations.capture_turn(db,w);approve(w)
        for _ in range(10):
            agent.step(w,'healthy');operations.capture_turn(db,w)
            if w['purchase_count']:break
        self.assertEqual(w['purchase_count'],1)
        original=json.loads(db.execute('SELECT payload FROM procurement_cycles WHERE cycle=?',(rfq,)).fetchone()[0])['plan_trace']['allocation']
        order=w['case']['orders'][0];order.update(received_quantity=4,status='corrected',invoice=order['invoice']-1)
        operations.capture_turn(db,w)
        report=json.loads(db.execute('SELECT payload FROM procurement_cycles WHERE cycle=?',(rfq,)).fetchone()[0])
        self.assertEqual(report['plan_trace']['allocation'],original)
        self.assertEqual(report['plan_trace']['delivery_orders'][0]['invoice'],order['invoice'])

    def test_full_ledger_survives_window_restart_legacy_data_and_reset(self):
        db=self.database();w=world();batches=[]
        for batch in range(1,57):
            orders=[dict(id=f'PO-{batch:05d}-{i}',vendor='TechMart Inc.',quantity=3,received_quantity=2,
                         damaged_quantity=1,invoice=100,status='paid',product_label='Laptop') for i in (1,2)]
            batches.append(dict(orders=orders))
            if batch<=6:
                trace=dict(actual=orders,allocation=[dict(vendor='TechMart Inc.',quantity=3,invoice=110)])
            else:trace=dict(delivery_orders=orders)
            report=dict(run_id=w['run_id'],purchase_plan=dict(product='Laptop',requested_units=6),plan_trace=trace,
                        delivery_schedule=dict(lots=[dict(order_key=o['id'],vendor=o['vendor'],units=3,invoice_status='paid') for o in orders]))
            db.execute('INSERT INTO procurement_cycles VALUES (?,?,?)',(f'RFQ-{batch}',batch,json.dumps(report)))
        foreign=dict(report,run_id='another-run');foreign['plan_trace']=dict(delivery_orders=[dict(id='PO-FOREIGN',quantity=999,invoice=999999)])
        db.execute('INSERT INTO procurement_cycles VALUES (?,?,?)',('foreign',999,json.dumps(foreign)))
        w['purchase_orders']=batches[-50:];w['last_purchase']=batches[-1];w['case']=None
        w=json.loads(json.dumps(w))
        result=director.overview(db,w)['evaluation']
        self.assertEqual(result['orders'],112);self.assertEqual(result['accepted'],224)
        self.assertEqual(result['damaged'],112);self.assertEqual(result['paid'],112)
        self.assertEqual(result['total_cost'],11200)
        self.assertEqual(len(floors.workspace(db,w,'finance')['invoices']),112)
        storage.clear_scenario(db);self.assertEqual(director.overview(db,world())['evaluation']['orders'],0)

    def test_unissued_lots_are_not_counted_and_live_updates_override_snapshot(self):
        db=self.database();w=world()
        report=dict(purchase_plan=dict(product='Laptop',requested_units=100),plan_trace=dict(actual=[]),delivery_schedule=dict(lots=[dict(order_key='lot-1',units=100)]))
        db.execute('INSERT INTO procurement_cycles VALUES (?,?,?)',('proposal',1,json.dumps(report)))
        self.assertEqual(floors.orders(w,db),[])
        report=dict(purchase_plan=dict(product='Laptop',requested_units=2),plan_trace=dict(delivery_orders=[dict(id='PO-1-1',quantity=2,invoice=100,status='paid')]))
        db.execute('INSERT INTO procurement_cycles VALUES (?,?,?)',('issued',2,json.dumps(report)))
        w['case']=dict(orders=[dict(id='PO-1-1',quantity=2,invoice=90,status='invoice_hold')])
        found=floors.orders(w,db)
        self.assertEqual(len(found),1);self.assertEqual(found[0]['invoice'],90)
        self.assertEqual(director.overview(db,w)['evaluation']['invoice_hold'],1)

    def test_rejection_cooldown_is_unchanged_by_company_toggle_including_legacy(self):
        from test_procurement_approval import ProcurementApprovalTests
        for legacy in (False,True):
            w=ProcurementApprovalTests().pending();d=next(iter(w['procurement_drafts'].values()))
            approval.decision(w,dict(run_id=w['run_id'],rfq=d['rfq'],revision=d['revision'],action='reject',reason='QA rejection'),'direktur.biz')
            p=next(p for p in w['products'] if p['name']==d['product']);p['units']=0
            until=p['retry_after']
            if legacy:p.pop('retry_reason')
            change_availability(w,'JNE',False);change_availability(w,'JNE',True)
            self.assertEqual(p['retry_after'],until)
            ctx=DecisionContext(lambda *a:True,lambda *a:'QA',{})
            stock(ctx,w,dict(product=p['name']),p,0,Random(1),'supply','supply')
            self.assertNotIn(p['name'],w['restock_requests'])
            w['tick']=until;stock(ctx,w,dict(product=p['name']),p,0,Random(1),'supply','supply')
            self.assertIn(p['name'],w['restock_requests'])

    def test_only_supplier_unavailability_cooldown_is_cleared(self):
        w=world();a,b=w['products'][:2]
        a.update(retry_after=20,retry_reason='supplier_unavailable')
        b.update(retry_after=20,retry_reason='margin')
        change_availability(w,'JNE',False);change_availability(w,'JNE',True)
        self.assertNotIn('retry_after',a);self.assertEqual(b['retry_after'],20)

    def test_background_roles_remember_own_facts_and_correct_plan_quantity(self):
        w=world();p=w['products'][0];customer=w['products'][3];w['calendar']['minute']=600;db=self.database()
        w.update(phase='procurement',case=dict(product=p['name'],quantity=0,buy=False),
                 queue=[dict(id=8002,product=customer['name'],quantity=1,buy=True,visit_intent='buy',budget=999999,total_budget=999999)])
        memory=AgentMemory(db);agent.step(w,'healthy',memory=memory)
        self.assertEqual({r['role'] for r in memory.recall()},{'seller','stock','procurement','orchestrator'})
        self.assertEqual(memory.recall('procurement')[0]['facts']['requested_units'],w['case']['restock'])
        self.assertEqual(memory.recall('seller')[0]['subject'],customer['name'])
        self.assertEqual(memory.recall('seller')[0]['facts']['requested_units'],1)
        self.assertEqual(memory.recall('seller')[0]['facts']['stock_units'],customer['units'])

    def test_two_stock_actions_in_one_turn_are_retained(self):
        w=world();p=w['products'][0];customer=w['products'][3];w['calendar']['minute']=600;db=self.database()
        w.update(phase='receive',case=dict(product=p['name'],quantity=0,restock=6,planned_quantity=6,
                 active_order_id='PO-QA',orders=[dict(id='PO-QA',arrival_day=w['day']+5)]),
                 queue=[dict(id=8003,product=customer['name'],quantity=1,buy=True,visit_intent='buy',budget=999999,total_budget=999999)])
        agent.step(w,'healthy',memory=AgentMemory(db));row=AgentMemory(db).recall('stock')[0]
        self.assertEqual(len(row['facts']['actions']),2)
        self.assertEqual({a['subject'] for a in row['facts']['actions']},{p['name'],customer['name']})
        self.assertEqual(row['facts']['requested_units'],6)

    def test_idle_buyer_does_not_reuse_a_completed_purchase_as_new_demand(self):
        w=world();w['calendar']['minute']=600;db=self.database()
        w.update(phase='buyer',queue=[],case=dict(product=w['products'][0]['name'],quantity=0,restock=14,planned_quantity=14))
        agent.step(w,'healthy',memory=AgentMemory(db))
        row=AgentMemory(db).recall('buyer')[0]
        self.assertEqual(row['facts']['requested_units'],0)
        self.assertEqual(row['subject'],'Distrik')

    def test_vat_assessment_has_actionable_error_and_other_assessments_work(self):
        w=world();before=deepcopy(w['tax'])
        with self.assertRaisesRegex(ValueError,'Bayar pajak'):
            apply_tax_action(w,'assessment',dict(kind='vat',amount=1000000))
        self.assertEqual(w['tax'],before)
        apply_tax_action(w,'assessment',dict(kind='pbb',amount=1000000))
        self.assertEqual(w['tax']['assessed']['pbb'],100)

    def test_legacy_cashflow_is_marked_for_reconciliation_without_inventing_history(self):
        w=world();w['tick']=90;w['cash_flow'].pop('tracking_version')
        before=deepcopy(w['cash_flow']['periods'])
        initialize_finance(w)
        self.assertEqual(w['cash_flow']['legacy_categories_before_tick'],91)
        self.assertEqual(w['cash_flow']['periods'],before)
        initialize_finance(w)
        self.assertEqual(w['cash_flow']['legacy_categories_before_tick'],91)
        self.assertNotIn('legacy_categories_before_tick',world()['cash_flow'])

    def test_existing_pending_draft_overrides_stale_saved_allocation(self):
        from test_procurement_approval import ProcurementApprovalTests
        w=ProcurementApprovalTests().pending();db=self.database();operations.capture_turn(db,w)
        draft=next(iter(w['procurement_drafts'].values()))
        row=db.execute('SELECT payload FROM procurement_cycles WHERE cycle=?',(draft['rfq'],)).fetchone()
        payload=json.loads(row[0]);payload['plan_trace']['allocation'][0]['vendor']='Stale vendor'
        db.execute('UPDATE procurement_cycles SET payload=? WHERE cycle=?',(json.dumps(payload),draft['rfq']))
        plan=next(p for p in operations.company_procurement_plans(db,w)['plans'] if p['rfq']==draft['rfq'])
        self.assertEqual([o['vendor'] for o in plan['allocation']],[o['vendor'] for o in draft['case']['orders']])
        self.assertNotIn('Stale vendor',str(floors.director_plans(db,w)))
