"""Repeatable QA with real trained models and disposable worlds/SQLite only.

Run from the repository root: python electronics/tests/run_simulation_qa.py
"""
from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
from random import Random
import sqlite3
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent
from agents import approval
from agents.availability import change_availability
from database import director, operations, storage
from database.agent_memory import AgentMemory
from scenarios import CATALOG as SCENARIO_CATALOG


def check_world(world, approvals):
    assert all(p['units'] >= 0 for p in world['products']), 'Negative product stock'
    assert world['cash'] >= -.001, 'Negative cash'
    assert world['reserved'] >= -.001, 'Negative reserved cash'
    assert world.get('purchase_count', 0) <= approvals, 'PO issued without a human Yes'
    assert 0 <= world['calendar']['minute'] < 1440, 'Invalid simulation time'
    pending = [d['product'] for d in world.get('procurement_drafts', {}).values() if d['state'] in approval.OPEN]
    assert len(pending) == len(set(pending)), 'Duplicate open plan for one product'
    for period in world['cash_flow']['periods']:
        expected = (period['opening_cash'] + period['customer_receipts'] - period['supplier_payments']
                    - period['operating_payments'] - period['tax_payments'])
        assert abs(expected-period['closing_cash']) < .001, 'Unbalanced gross cash flow'


def run_scenario(mode, policy, ticks):
    world = agent.new_world(mode, rng=Random(4))
    world['run_id'] = f'qa-{mode}-{policy}'
    seen, issued, phases = {}, {}, set()
    approvals = rejections = 0
    with closing(sqlite3.connect(':memory:')) as db:
        storage.create_schema(db)
        memory = AgentMemory(db)
        for index in range(ticks):
            if policy == 'supplier_offline' and index in (90, 450):
                change_availability(world, 'CloudSoft Corp.', index == 450)
            if policy == 'carriers_offline' and index in (90, 450):
                for name in ('JNE', 'J&T Cargo', 'Pos Logistik Indonesia'):
                    change_availability(world, name, index == 450)
            for draft in list(world.get('procurement_drafts', {}).values()):
                seen.setdefault(draft['rfq'], world['tick'])
                if draft['state'] != 'pending':
                    continue
                payload = dict(run_id=world['run_id'], rfq=draft['rfq'], revision=draft['revision'])
                if policy == 'reject' and rejections < 3:
                    approval.decision(world, dict(payload, action='reject', reason='QA kebutuhan ditolak'), 'direktur.biz')
                    rejections += 1
                elif (policy != 'wait' or world['tick']-seen[draft['rfq']] >= 360) and not approval.problems(world, draft):
                    approval.decision(world, dict(payload, action='approve'), 'direktur.biz')
                    approvals += 1
            phases.add(world['phase'])
            agent.step(world, mode, memory=memory)
            operations.capture_turn(db, world)
            for batch in [world.get('case') or {}, world.get('last_purchase') or {}]:
                for order in batch.get('orders', []):
                    if order.get('id'):
                        issued[order['id']] = deepcopy(order)
            check_world(world, approvals)
            if index and index % 400 == 0:
                storage.save_world(db, world)
                world = agent.load_world(db)
        storage.save_world(db, world)
        restored = agent.load_world(db)
        evaluation = director.overview(db, restored)['evaluation']
        assert evaluation['orders'] == len(issued), 'Director order count differs from actual POs'
        assert evaluation['accepted'] == sum(order.get('received_quantity', 0) for order in issued.values()), 'Received units differ'
        assert restored['tick'] == ticks, 'Restart lost simulation ticks'
        assert db.execute('SELECT count(*) FROM agent_memory').fetchone()[0] > ticks, 'Agent memory missing'
        for (payload,) in db.execute('SELECT payload FROM procurement_cycles'):
            outputs = json.loads(payload)
            assert all(key in outputs for key in ('purchase_plan', 'supplier_allocation', 'negotiation_history',
                                                  'delivery_schedule', 'projected_completion')), 'Case Study output missing'
        result = dict(mode=mode, policy=policy, ticks=ticks, day=world['day'], approvals=approvals,
                      rejections=rejections, batches=world.get('purchase_count', 0), orders=len(issued),
                      paid=sum(order.get('status') == 'paid' for order in issued.values()),
                      damaged=sum(order.get('damaged_quantity', 0) for order in issued.values()),
                      pending=sum(d['state'] in approval.OPEN for d in world.get('procurement_drafts', {}).values()),
                      memory_rows=db.execute('SELECT count(*) FROM agent_memory').fetchone()[0],
                      unfilled=sum(row['unfilled'] for row in world['daily_demand'].values()),
                      phases=sorted(phases), ok=True)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--ticks', type=int, default=2400)
    parser.add_argument('--output', type=Path, default=Path('tmp/simulation-qa.json'))
    options = parser.parse_args()
    if options.ticks < 800:
        parser.error('Gunakan minimal 800 giliran agar penantian/restart ikut diuji.')
    scenarios = [(mode, 'normal') for mode in (*SCENARIO_CATALOG, 'auto')]
    scenarios += [('healthy', policy) for policy in ('wait', 'reject', 'supplier_offline', 'carriers_offline')]
    results = []
    options.output.parent.mkdir(parents=True, exist_ok=True)
    for mode, policy in scenarios:
        try:
            result = run_scenario(mode, policy, options.ticks)
        except Exception as error:
            result = dict(mode=mode, policy=policy, ok=False, error=str(error), traceback=traceback.format_exc())
        results.append(result)
        options.output.write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps(result), flush=True)
    if any(not result['ok'] for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
