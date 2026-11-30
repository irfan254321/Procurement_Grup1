"""Regression cases reproduced in the November 2026 QA audit."""
import json
from pathlib import Path
from random import Random
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from agents import calendar
from agents.base import DecisionContext
from agents.deal_agent import counter, predicted_counter
from agents.procurement_agent import procurement
from agents.seller_agent import seller
from agents.stock_agent import stock
from database import floors, operations, storage
from predictive import completed_demand_rows


def context():
    return DecisionContext(lambda *args:True,lambda role:'QA',{})


class DemandRegressionTests(unittest.TestCase):
    def test_substitution_preserves_requested_sku_without_double_counting(self):
        w=agent.new_world('healthy');w['run_id']='qa-substitution';original=w['products'][0]
        original['units']=0
        customer=dict(id=501,product=original['name'],quantity=2,buy=True,visit_intent='buy',
                      substitution_allowed=True,total_budget=999999,budget=999999)
        seller(context(),w,customer,original,2,Random(1),'healthy','healthy')
        replacement=next(p for p in w['products'] if p['name']==customer['product'])
        self.assertIsNot(original,replacement)
        initial,fulfilled=calendar.row(w,original),calendar.row(w,replacement)
        self.assertEqual((initial['requested'],initial['sold'],initial['substituted_out']),(2,0,2))
        self.assertEqual((fulfilled['requested'],fulfilled['sold'],fulfilled['substituted_in']),(0,2,2))
        self.assertEqual(sum(r['requested'] for r in w['daily_demand'].values()),2)
        self.assertEqual(sum(r['unfilled'] for r in w['daily_demand'].values()),0)
        self.assertEqual(original['demand_dataset'][str(w['day'])]['requested'],2)
        self.assertEqual(replacement['demand_dataset'][str(w['day'])]['requested'],0)
        self.assertEqual(w['last_sale']['requested_product'],original['name'])
        stock(context(),w,customer,original,0,Random(1),'healthy','healthy')
        self.assertIn(original['name'],w['restock_requests'])
        calendar.close_day(w,w['day'])
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);storage.create_schema(db)
        storage.save_world(db,w);restored=storage.read_world(db)
        self.assertEqual(restored['products'][0]['demand_dataset'][str(w['day'])]['substituted_out'],2)
        self.assertEqual(sum(json.loads(row[0])['requested'] for row in db.execute('SELECT payload FROM daily_demand')),2)

    def test_browsing_does_not_trigger_substitution_or_purchase_demand(self):
        w=agent.new_world('healthy');p=w['products'][0];p['units']=0
        c=dict(id=502,product=p['name'],quantity=2,buy=True,visit_intent='browse',
               substitution_allowed=True,total_budget=999999,budget=999999)
        seller(context(),w,c,p,2,Random(1),'healthy','healthy')
        self.assertEqual(c['product'],p['name'])
        self.assertNotIn('substituted_from',c)
        self.assertFalse(w['daily_demand'])

    def test_closing_records_active_and_queued_customers_once(self):
        w=agent.new_world('healthy');p=w['products'][0]
        w['calendar']['minute']=1010
        w.update(phase='seller',case=dict(id=503,product=p['name'],quantity=2,buy=True),
                 queue=[dict(id=504,product=p['name'],quantity=1,buy=True)])
        calendar.advance(w)
        self.assertIsNone(w['case']);self.assertEqual(w['queue'],[])
        self.assertEqual(calendar.row(w,p)['abandoned'],2)
        self.assertEqual({r['id'] for r in w['customer_results']},{503,504})
        self.assertTrue(all(r['status']=='Batal · toko tutup' and r['minute']==1020 for r in w['customer_results']))
        self.assertEqual(sum(r['requested'] for r in w['daily_demand'].values()),0)
        calendar.advance(w)
        self.assertEqual(calendar.row(w,p)['abandoned'],2)

    def test_closing_does_not_remove_a_procurement_case(self):
        w=agent.new_world('healthy');w['calendar']['minute']=1010
        c=dict(product=w['products'][0]['name'],rfq_id='QA-RFQ')
        w.update(phase='finance',case=c)
        calendar.advance(w)
        self.assertIs(w['case'],c);self.assertEqual(w['phase'],'finance')

    def test_retail_continues_while_warehouse_waits_for_delivery(self):
        w=agent.new_world('healthy');p=w['products'][0]
        w['calendar']['minute']=600
        case=dict(product=p['name'],quantity=0,active_order_id='QA-INBOUND',
                  orders=[dict(id='QA-INBOUND',arrival_day=w['day']+5)])
        w.update(phase='receive',case=case,queue=[dict(id=505,product=p['name'],quantity=1,
                 buy=True,visit_intent='buy',budget=999999,total_budget=999999)])
        agent.step(w,'healthy')
        self.assertEqual(w['last_sale']['customer'],505)
        self.assertEqual(w['phase'],'receive')
        self.assertIs(w['case'],case)
        self.assertEqual(w['queue'],[])

    def test_zero_demand_days_count_and_partial_day_does_not(self):
        w=agent.new_world('healthy');w['day']=20;p=w['products'][0];p['units']=0
        p['demand_dataset']={str(day):dict(requested=2 if day<=15 else 0,sold=2 if day<=15 else 0,unfilled=0) for day in range(10,20)}
        p['demand_dataset']['20']=dict(requested=100,sold=0,unfilled=100)
        p['demand_observations']={day:r['requested'] for day,r in p['demand_dataset'].items()}
        c=dict(product=p['name'],quantity=0)
        procurement(context(),w,c,p,0,Random(1),'healthy','healthy')
        data=c['plan_trace']['need']['dataset']
        self.assertEqual(data['observation_days'],10)
        self.assertEqual(data['forecast']['observation_days'],10)
        self.assertEqual(data['requested'],12)
        self.assertEqual(data['method'],'ROP dinamis + prakiraan 3 hari')
        self.assertIn(str(c['restock']),c['plan_trace']['need']['reason'])

    def test_incomplete_history_falls_back_and_explicit_quantity_is_retained(self):
        w=agent.new_world('healthy');p=w['products'][0];w['day']=8;p['units']=0
        p['demand_dataset']={str(day):dict(requested=0,sold=0,unfilled=0) for day in range(2,8)}
        c=dict(product=p['name'],quantity=0,restock=4)
        procurement(context(),w,c,p,0,Random(1),'healthy','healthy')
        self.assertEqual(c['restock'],4)
        self.assertEqual(c['plan_trace']['need']['dataset']['method'],'Target stok awal')
        self.assertTrue(c['plan_trace']['need']['dataset']['quantity_override'])
        self.assertEqual(len(completed_demand_rows(p,8)),6)


class ModelIntegrationTests(unittest.TestCase):
    def test_knn_changes_offer_within_business_limits_and_is_auditable(self):
        case=dict(floor=90,ceiling=108,ask=110,cap=10,restock=6,quote_quantity=6,round=1)
        with patch('predictive.probabilities',side_effect=lambda kind,rows,fallback:[.99]*len(rows)):
            low,prediction=predicted_counter(case,99.55)
        with patch('predictive.probabilities',side_effect=lambda kind,rows,fallback:[.99 if x[0]>=1.2 else 0 for x in rows]):
            high,_=predicted_counter(case,99.55)
        self.assertLess(low,high)
        self.assertTrue(90<=low<=108 and 90<=high<=108)
        self.assertEqual(prediction['model'],'KNN')
        w=agent.new_world('healthy');w['run_id']='qa-knn';p=w['products'][0]
        c={**case,'round':0,'vendor':p['vendors'][0]['name'],'vendor_index':0,'candidates':[{**v,'capacity':10} for v in p['vendors']],
           'product':p['name'],'rfq_id':'QA-KNN','planning_day':0,'planned_quantity':6}
        w.update(case=c,phase='counter')
        with patch('predictive.probabilities',side_effect=lambda kind,rows,fallback:[.75]*len(rows)) as model:
            counter(context(),w,c,p,0,Random(1),'healthy','healthy')
        self.assertTrue(all(call.args[0]=='response' for call in model.call_args_list))
        self.assertEqual(model.call_count,1)
        event=w['history'][0]
        self.assertEqual(event['meeting']['event']['response_prediction']['model'],'KNN')
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);storage.create_schema(db)
        operations.capture_turn(db,w)
        logs=operations.logs(db,'PT. Biz Indonesia Market')
        self.assertEqual(logs[0]['response_prediction']['probability'],.75)

    def test_knn_missing_model_and_infeasible_limits_use_safe_formula(self):
        case=dict(floor=90,ceiling=108,ask=110,cap=10,restock=6,round=1)
        with patch('predictive.probabilities',side_effect=lambda kind,rows,fallback:[None]*len(rows)):
            self.assertEqual(predicted_counter(case,99.55),(99.55,None))
        with patch('predictive.probabilities') as model:
            self.assertEqual(predicted_counter({**case,'floor':109},99.55),(99.55,None))
            model.assert_not_called()

    def test_svm_uses_candidate_specific_risks_and_lead_times(self):
        w=agent.new_world('healthy');p=w['products'][0]
        stats={v['name']:(i+1,.05+i*.2) for i,v in enumerate(p['vendors'])}
        def routes(world,vendor,quantity,price):
            lead,risk=stats[vendor]
            return [dict(online=True,capacity=40,lead_days=lead,late_probability=risk,fixed_freight=0,unit_freight=0)]
        c=dict(product=p['name'],quantity=0)
        with patch('agents.procurement_agent.quote_routes',side_effect=routes),patch('agents.procurement_agent.probability',return_value=1) as model:
            procurement(context(),w,c,p,0,Random(1),'healthy','healthy')
        self.assertEqual(model.call_count,4)
        for vendor in c['candidates']:
            lead,risk=stats[vendor['name']]
            features=vendor['priority_prediction']['features']
            self.assertEqual(features[2],risk)
            self.assertAlmostEqual(features[3],lead/c['deadline_days'])

    def test_offline_carriers_cannot_get_svm_priority(self):
        w=agent.new_world('healthy');p=w['products'][0];c=dict(product=p['name'],quantity=0)
        with patch('agents.procurement_agent.quote_routes',return_value=[]),patch('agents.procurement_agent.probability') as model:
            procurement(context(),w,c,p,0,Random(1),'healthy','healthy')
        model.assert_not_called()
        self.assertTrue(all(not v['priority_prediction']['eligible'] for v in c['candidates']))


class DirectorEvidenceTests(unittest.TestCase):
    def test_risk_is_unit_weighted_and_does_not_invent_missing_estimates(self):
        allocation=[dict(quantity=2,route=dict(late_probability=.1,damage_probability=.02)),
                    dict(quantity=6,route=dict(late_probability=.3)),dict(quantity=4,route={})]
        risk=floors.decision_risk(allocation)
        self.assertEqual(risk['late_probability'],.25)
        self.assertEqual(risk['late_probability_units'],8)
        self.assertEqual(risk['damage_probability'],.02)
        self.assertEqual(risk['damage_probability_units'],2)
        self.assertIsNone(floors.decision_risk([])['late_probability'])

    def test_director_gets_numeric_basis_without_operational_details(self):
        from test_procurement_approval import ProcurementApprovalTests
        w=ProcurementApprovalTests().pending()
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);storage.create_schema(db)
        operations.capture_turn(db,w)
        plans=floors.director_plans(db,w)['plans'];self.assertTrue(plans)
        plan=plans[0]
        self.assertIsNotNone(plan['basis']['stock'])
        self.assertIsNotNone(plan['basis']['forecast_3_days'])
        self.assertIn(str(plan['quantity']),plan['reason'])
        self.assertIsNotNone(plan['risk_summary']['late_probability'])
        encoded=json.dumps(plan)
        for private in ('"vendor"','"route"','"allocation"','"suppliers"','"priority_prediction"'):
            self.assertNotIn(private,encoded)
