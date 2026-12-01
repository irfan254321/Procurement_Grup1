from approval_fixture import legacy_world
"""Old deadlines cannot trap a product or silently authorize a new proposal."""
import sys
import json
import sqlite3
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from agents import approval
from agents.availability import change_availability
from database import operations, storage
import test_procurement_approval as fixtures
import test_director_http as http


class ApprovalRefreshTests(unittest.TestCase):
    def test_expired_revision_cannot_extend_deadline_and_new_need_requires_new_yes(self):
        w=fixtures.ProcurementApprovalTests().pending()
        old=next(iter(w['procurement_drafts'].values()))
        deadline=old['case']['deadline_day'];w['day']=deadline+200
        agent.step(w,'supply')
        self.assertEqual(old['state'],'revised')
        self.assertEqual(old['case']['deadline_day'],deadline)
        self.assertEqual(w['restock_requests'][old['product']]['revises'],old['rfq'])
        self.assertEqual(w['restock_requests'][old['product']]['deadline_day'],deadline)
        self.assertEqual(w['restock_requests'][old['product']]['deadline_days'],0)
        revision=old['revision'];approval.refresh_expired(w)
        self.assertEqual(old['revision'],revision)
        w['queue']=[]
        for _ in range(100):
            agent.step(w,'supply')
            replacement=next((d for d in w['procurement_drafts'].values() if d['rfq']!=old['rfq'] and d['state']=='pending'),None)
            if replacement:break
        self.assertIsNotNone(replacement)
        self.assertNotIn('revises',replacement['case'],'An expired revision is infeasible; a later stock request is a new need')
        self.assertGreater(replacement['case']['deadline_day'],deadline)
        self.assertNotIn('human_authorized',replacement['case'])
        self.assertEqual(w['purchase_count'],0);self.assertEqual(w['reserved'],0)
        approval.decision(w,dict(run_id=w['run_id'],rfq=replacement['rfq'],revision=replacement['revision'],action='approve'),'direktur.biz')
        for _ in range(10):
            agent.step(w,'supply')
            if w['purchase_count']:break
        self.assertEqual(w['purchase_count'],1)
        self.assertEqual(replacement['state'],'committed')
        self.assertGreater(w['reserved'],0)
        with self.assertRaises(RuntimeError):
            approval.decision(w,dict(run_id=w['run_id'],rfq=replacement['rfq'],revision=replacement['revision'],action='approve'),'direktur.biz')

    def test_auto_refresh_audit_survives_reload_and_is_written_once(self):
        w=fixtures.ProcurementApprovalTests().pending();old=next(iter(w['procurement_drafts'].values()))
        w['day']=old['case']['deadline_day']+50;approval.refresh_expired(w)
        w=json.loads(json.dumps(w))
        with sqlite3.connect(':memory:') as db:
            storage.create_schema(db)
            operations.persist_approval_audits(db,w);operations.persist_approval_audits(db,w)
            self.assertEqual(db.execute("SELECT count(*) FROM procurement_approval_audit WHERE action='auto_refresh'").fetchone()[0],1)
            storage.save_world(db,w);saved=storage.read_world(db)
            self.assertEqual(saved['procurement_drafts'][old['rfq']]['state'],'revised')
            self.assertEqual(saved['purchase_count'],0)

    def test_partner_change_does_not_strip_human_authorization(self):
        w=fixtures.ProcurementApprovalTests().pending();d=next(iter(w['procurement_drafts'].values()))
        approval.decision(w,dict(run_id=w['run_id'],rfq=d['rfq'],revision=d['revision'],action='approve'),'direktur.biz')
        agent.step(w,'supply');self.assertTrue(w['case']['human_authorized'])
        partner=w['case']['orders'][0]['vendor'];change_availability(w,partner,False)
        self.assertEqual(w['phase'],'finance');self.assertTrue(w['case']['human_authorized'])
        agent.step(w,'supply')
        self.assertEqual(w['purchase_count'],0);self.assertEqual(w['reserved'],0)
        self.assertEqual(d['state'],'revised')


class ApprovalRefreshHTTPTests(unittest.TestCase):
    setUp=http.DirectorHTTPTests.setUp
    request=http.DirectorHTTPTests.request
    login=http.DirectorHTTPTests.login

    def test_yes_on_expired_screen_explains_refresh_and_cannot_issue_a_po(self):
        token=self.login('direktur.biz');w=fixtures.ProcurementApprovalTests().pending()
        d=next(iter(w['procurement_drafts'].values()));w['day']=d['case']['deadline_day']+100
        with agent.connect() as db,db:
            storage.save_world(db,w);operations.capture_turn(db,w)
        payload=dict(run_id=w['run_id'],rfq=d['rfq'],revision=d['revision'],action='approve')
        status,result=self.request('/api/companies/biz/procurement-plans',payload,token=token)
        self.assertEqual(status,200);self.assertEqual(result['decision_result']['state'],'revised')
        self.assertTrue(result['refreshing'])
        self.assertEqual(self.request('/api/companies/biz/procurement-plans',payload,token=token)[0],409)
        with agent.connect() as db:
            saved=storage.read_world(db)
            self.assertEqual(saved['purchase_count'],0);self.assertEqual(saved['reserved'],0)
            self.assertEqual([r[0] for r in db.execute('SELECT action FROM procurement_approval_audit ORDER BY id')],['approve','auto_refresh'])
