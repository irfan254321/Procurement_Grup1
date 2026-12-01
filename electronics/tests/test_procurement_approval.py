from approval_fixture import legacy_world
"""Human authorization, durable drafts, and demand-based planning."""
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent
from agents import approval
from agents.base import DecisionContext
from agents.procurement_agent import procurement
from agents.seller_agent import seller
from agents.stock_agent import stock
from database import accounts
from web_views import observer_world


class ProcurementApprovalTests(unittest.TestCase):
    def pending(self):
        world = legacy_world("supply")
        world["run_id"] = "approval-test"
        for _ in range(90):
            agent.step(world, "supply")
            if world.get("procurement_drafts"):
                return world
        self.fail("No draft created")

    def decide(self, world, action="approve", reason="Test review"):
        draft = next(iter(world["procurement_drafts"].values()))
        return approval.decision(world, {"rfq": draft["rfq"], "run_id": world["run_id"],
                                        "revision": draft["revision"], "action": action, "reason": reason}, "admin.biz")

    def test_waiting_is_durable_private_and_other_products_continue(self):
        world = self.pending()
        self.assertEqual(world["reserved"], 0)
        self.assertEqual(world["purchase_count"], 0)
        self.assertIsNone(world["last_purchase"])
        self.assertNotIn("procurement_drafts", observer_world(world))
        original = deepcopy(world["procurement_drafts"])
        product = next(p for p in world["products"] if p["name"] == "Laptop")
        product["units"] = 0
        world["restock_requests"]["Monitor"] = {"product": "Monitor", "quantity": 0, "buy": False}
        world["queue"] = []
        agent.step(world, "supply")
        self.assertEqual(world["case"]["product"], "Monitor")
        self.assertEqual(world["phase"], "procurement")
        world = json.loads(json.dumps(world))
        self.assertEqual(world["procurement_drafts"], original)
        context = DecisionContext(lambda *args: True, lambda role: "fixture", {})
        case = {"product": "Laptop", "quantity": 2, "buy": True, "budget": product["retail"]*3}
        seller(context, world, case, product, 2, None, "supply", "supply")
        self.assertEqual(world["history"][0]["title"], "STOK KOSONG")
        self.assertEqual(product["demand_dataset"][str(world["day"])]["unfilled"], 2)
        self.assertEqual(world["purchase_count"], 0)

    def test_one_approval_one_po_and_duplicate_rejected(self):
        world = self.pending()
        draft = self.decide(world)
        self.assertEqual(draft["state"], "approved", draft.get("reasons"))
        with self.assertRaises(RuntimeError):
            self.decide(world)
        agent.step(world, "supply")
        self.assertEqual(world["phase"], "finance")
        agent.step(world, "supply")
        self.assertEqual(world["phase"], "packing")
        self.assertEqual(world["purchase_count"], 1)
        self.assertEqual(draft["state"], "committed")
        self.assertTrue(all(order["deadline_day"] == draft["case"]["deadline_day"]
                            for order in world["case"]["orders"]))

    def test_stock_log_does_not_report_cash_shortage_for_director_wait(self):
        world = self.pending()
        product = next(p for p in world['products'] if p['name'] == 'Laptop')
        context = DecisionContext(lambda *args: True, lambda role: 'fixture', {})
        stock(context, world, {'product': 'Laptop'}, product, 0, None, 'supply', 'supply')
        self.assertIn('Direktur BIZ', world['history'][0]['detail'])
        self.assertNotIn('menunggu dana', world['history'][0]['detail'])
        self.assertNotIn('Laptop', world['restock_requests'])

    def test_stale_plan_requires_revision_and_new_rfq(self):
        world = self.pending()
        draft = next(iter(world["procurement_drafts"].values()))
        world["day"] = draft["case"]["deadline_day"] + 1
        result = self.decide(world)
        self.assertEqual(result["state"], "stale")
        self.assertIn("ETA", " ".join(result["reasons"]))
        old = draft["rfq"]
        self.decide(world, "revise")
        world["queue"] = []
        agent.step(world, "supply")
        agent.step(world, "supply")
        self.assertNotEqual(world["case"]["rfq_id"], old)
        self.assertEqual(world["purchase_count"], 0)
        self.assertEqual(world["case"]["revises"], old)
        self.assertEqual(world['case']['deadline_day'], draft['case']['deadline_day'])
        self.assertEqual(world['case']['deadline_days'], 0, 'An expired request cannot silently gain twelve more days')

    def test_offline_replacement_keeps_original_deadline(self):
        world = self.pending()
        draft = next(iter(world['procurement_drafts'].values()))
        original = draft['case']['deadline_day']
        world['day'] += 2
        vendor = draft['case']['orders'][0]['vendor']
        world['company_availability'][vendor] = False
        draft['state'] = 'stale'
        approval.refresh_expired(world)
        request = world['restock_requests'][draft['product']]
        self.assertEqual(request['deadline_day'], original)
        self.assertEqual(request['deadline_days'], max(0, original-world['day']))

    def test_recheck_before_commit_catches_offline_and_rejection_delays(self):
        world = self.pending()
        draft = self.decide(world)
        agent.step(world, "supply")
        vendor = draft["case"]["orders"][0]["vendor"]
        world["company_availability"][vendor] = False
        agent.step(world, "supply")
        self.assertEqual(draft["state"], "revised")
        self.assertEqual(world["reserved"], 0)
        self.assertEqual(world['restock_requests'][draft['product']]['revises'],draft['rfq'])
        world = self.pending()
        draft = self.decide(world, "reject")
        product = next(p for p in world["products"] if p["name"] == draft["product"])
        self.assertEqual(product["retry_after"], world["tick"] + 18)

    def test_cash_change_and_old_revision_require_review(self):
        world = self.pending()
        world["fund"] = 0
        draft = self.decide(world)
        self.assertEqual(draft["state"], "stale")
        self.assertIn("Kas", " ".join(draft["reasons"]))
        with self.assertRaises(RuntimeError):
            approval.decision(world, {"rfq": draft["rfq"], "run_id": world["run_id"],
                                     "revision": 1, "action": "approve"}, "admin.biz")

    def test_quantity_uses_seven_observed_days_and_keeps_explicit_request(self):
        world = legacy_world("healthy")
        world["day"] = 7
        product = world["products"][0]
        product["units"] = 2
        product["demand_dataset"] = {str(day): {"requested": 5, "sold": 3, "unfilled": 2} for day in range(1,8)}
        product["demand_observations"] = {str(day): 5 for day in range(1,8)}
        context = DecisionContext(lambda *args: True, lambda role: "fixture", {})
        case = {"product": product["name"], "quantity": 0}
        procurement(context, world, case, product, 0, None, "healthy", "healthy")
        self.assertEqual(case["restock"], 14)
        self.assertIn("ROP", case["plan_trace"]["need"]["dataset"]["method"])
        product["demand_dataset"].pop("1")
        case = {"product": product["name"], "quantity": 0}
        procurement(context, world, case, product, 0, None, "healthy", "healthy")
        self.assertEqual(case["restock"], 10)
        explicit = {"product": product["name"], "restock": 4, "quantity": 0}
        procurement(context, world, explicit, product, 0, None, "healthy", "healthy")
        self.assertEqual(explicit["restock"], 4)

    def test_private_api_requires_biz_and_serializes_repeated_decision(self):
        with TemporaryDirectory() as folder, patch.object(agent, "DB", Path(folder)/"test.sqlite3"):
            agent.initialize()
            def token_for(name):
                credential = next(c for c in reversed(agent.INITIAL_CREDENTIALS) if c["username"] == name)
                with agent.connect() as db, db:
                    _, result = accounts.authenticate(db, name, credential["password"])
                    token = result["token"]
                    accounts.change_password(db, "Bearer "+token, credential["password"], "test-secret-123")
                    return token
            world = self.pending()
            with agent.connect() as db, db:
                agent.storage.save_world(db, world)
                agent.operations.capture_turn(db, world)
            draft = next(iter(world["procurement_drafts"].values()))
            payload = {"rfq": draft["rfq"], "run_id": world["run_id"], "revision": 1, "action": "approve"}
            def post(token):
                handler = object.__new__(agent.Handler)
                handler.path = "/api/companies/biz/procurement-plans"
                content = json.dumps(payload).encode()
                handler.headers = {"Content-Type": "application/json", "Content-Length": str(len(content)), "Authorization": "Bearer "+token}
                handler.rfile = io.BytesIO(content)
                results = []
                handler.send_data = lambda body, status=200: results.append((status,body))
                handler.do_POST()
                return results[0]
            for role in ("pengadaan.biz", "simulator", "admin.techmart"):
                self.assertEqual(post(token_for(role))[0], 403)
            biz = token_for("direktur.biz")
            self.assertEqual(post(biz)[0], 200)
            self.assertEqual(post(biz)[0], 409)
            with agent.connect() as db:
                saved = agent.load_world(db)
                self.assertEqual(saved["procurement_drafts"][draft["rfq"]]["audit"][0]["actor"], "direktur.biz")
                self.assertEqual(db.execute("SELECT actor,action FROM procurement_approval_audit").fetchone(),
                                 ("direktur.biz", "approve"))
            with agent.connect() as db, db:
                agent.storage.clear_scenario(db)
                self.assertEqual(db.execute("SELECT count(*) FROM procurement_approval_audit").fetchone()[0], 1)
