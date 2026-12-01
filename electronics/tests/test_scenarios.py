"""Scenario presets use real agents and retain account/HITL boundaries."""
from random import Random
import unittest

import test_director_http as fixture
import agent
import scenarios
from agents import approval
from supply_chain import quote_routes


class ScenarioTests(unittest.TestCase):
    setUp = fixture.DirectorHTTPTests.setUp
    request = fixture.DirectorHTTPTests.request
    login = fixture.DirectorHTTPTests.login

    def reset(self, mode):
        token = self.login('simulator')
        self.request('/api/simulation/control', {'running': False}, token=token)
        status, body = self.request('/api/reset/' + mode, {}, token=token)
        self.assertEqual(status, 200, body)
        with agent.connect() as db:
            return agent.load_world(db)

    def test_every_choice_is_advertised_and_random_can_choose_all_presets(self):
        metadata = self.request('/api/models')[1]
        self.assertEqual(metadata['scenarios'], scenarios.MODES)
        self.assertEqual({row['id'] for row in metadata['scenario_catalog']}, set(scenarios.MODES))
        selected = {agent.new_world('auto', rng=Random(seed))['scenario']['id'] for seed in range(200)}
        self.assertEqual(selected, set(scenarios.CATALOG))
        for seed in range(15):
            world = agent.new_world('auto', rng=Random(seed))
            self.assertEqual(world['mode'], 'auto')
            self.assertEqual(world['opening'], scenarios.CATALOG[world['scenario']['id']]['opening'])

    def test_new_resets_require_simulator_and_never_add_privileges(self):
        token = self.login('toko.biz')
        for mode in scenarios.EXTRA_MODES:
            self.assertEqual(self.request('/api/reset/' + mode, {})[0], 403)
            self.assertEqual(self.request('/api/reset/' + mode, {}, token=token)[0], 403)
        world = self.reset('access_control')
        self.assertEqual(world['purchase_count'], 0)
        self.assertEqual(self.request('/api/companies/biz/floors/finance', token=token)[0], 403)

    def test_ready_presets_create_pending_drafts_without_po_or_stock_reservation(self):
        for mode in ('approval_wait', 'approval_decision', 'restart_recovery'):
            with self.subTest(mode=mode):
                world = self.reset(mode)
                self.assertGreater(world['tick'], 0)
                self.assertLessEqual(world['tick'], 60)
                self.assertTrue(any(d['state'] == 'pending' for d in world['procurement_drafts'].values()))
                self.assertEqual(world['reserved'], 0)
                self.assertEqual(world['purchase_count'], 0)
                for supplier in world['suppliers'].values():
                    self.assertEqual(supplier['capacity_remaining'], supplier['capacity'])
                visible = self.request('/api/world')[1]
                self.assertEqual(visible['scenario']['id'], mode)
                self.assertNotIn('procurement_drafts', visible)
                for _ in range(12):
                    agent.step(world, mode)
                self.assertEqual(world['purchase_count'], 0)
                self.assertEqual(world['reserved'], 0)

    def test_director_decision_commits_once_and_rejection_keeps_cooldown(self):
        world = self.reset('approval_decision')
        draft = next(d for d in world['procurement_drafts'].values() if d['state'] == 'pending')
        payload = dict(run_id=world['run_id'], rfq=draft['rfq'], revision=draft['revision'], action='approve')
        approval.decision(world, payload, 'direktur.biz')
        with self.assertRaises(RuntimeError):
            approval.decision(world, payload, 'direktur.biz')
        for _ in range(40):
            agent.step(world, world['mode'])
        self.assertEqual(world['purchase_count'], 1)
        world = self.reset('approval_decision')
        draft = next(d for d in world['procurement_drafts'].values() if d['state'] == 'pending')
        approval.decision(world, dict(run_id=world['run_id'], rfq=draft['rfq'], revision=draft['revision'],
                          action='reject', reason='Uji penolakan dosen'), 'direktur.biz')
        product = next(p for p in world['products'] if p['name'] == draft['product'])
        self.assertEqual(product['retry_after'], world['tick'] + 18)
        self.assertEqual(world['purchase_count'], 0)

    def test_supplier_and_carrier_offline_target_the_cheapest_quoted_option(self):
        for mode in ('supplier_offline', 'carrier_offline'):
            world = self.reset(mode)
            product = world['products'][0]
            vendor = min(product['vendors'], key=lambda v: (v['price'], v['name']))
            if mode == 'supplier_offline':
                closed = vendor['name']
            else:
                routes = quote_routes(world, vendor['name'], 6, vendor['price'])
                eligible = [r for r in routes if r['capacity'] >= 6]
                closed = min(eligible, key=lambda r: (r['fixed_freight']+6*r['unit_freight'], r['carrier']))['carrier']
            self.assertFalse(world['company_availability'][closed])
            agent.step(world, mode)
            if mode == 'supplier_offline':
                self.assertNotIn(closed, [v['name'] for v in world['case']['candidates']])
            else:
                self.assertTrue(all(not r['online'] for r in quote_routes(world, vendor['name'], 6, vendor['price']) if r['carrier'] == closed))

    def test_closing_time_and_pending_plan_survive_real_reload(self):
        world = self.reset('closing_time')
        self.assertEqual(world['calendar']['time'], '16:50')
        agent.step(world, world['mode'])
        self.assertEqual(world['calendar']['time'], '17:00')
        self.assertFalse(world['calendar']['store_open'])
        world = self.reset('restart_recovery')
        token = self.login('direktur.biz')
        before = self.request('/api/companies/biz/director', token=token)[1]
        agent.initialize()
        after = self.request('/api/companies/biz/director', token=token)[1]
        self.assertEqual(before, after)
        with agent.connect() as db:
            self.assertEqual(agent.load_world(db)['scenario'], world['scenario'])


if __name__ == '__main__':
    unittest.main()
