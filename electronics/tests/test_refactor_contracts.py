"""Characterize pre-refactor responses and deterministic simulation state.

The checked-in fixture was recorded before any structural changes. Production
data, account hashes, session tokens, and wall-clock audit times are excluded.
"""
from contextlib import closing
import ast
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sqlite3
import sys
import unittest

import test_director_http as fixture
import agent
from agents import approval
from database import operations, storage
from database.agent_memory import AgentMemory

FIXTURE = Path(__file__).with_name('fixtures') / 'refactor_contracts.json'


def canonical(value):
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items() if key != 'at'}
    if isinstance(value, list):
        return [canonical(item) for item in value]
    return value


def digest(value):
    body = value if isinstance(value, bytes) else json.dumps(canonical(value), sort_keys=True, ensure_ascii=False).encode('utf-8')
    return sha256(body).hexdigest()


def simulation_contract():
    result = {}
    for mode in agent.OPENINGS:
        for calendar_enabled in (True, False):
            world = agent.new_world(mode, rng=Random(4), calendar_enabled=calendar_enabled)
            world['run_id'] = 'refactor-contract'
            key = mode + ('/calendar' if calendar_enabled else '/legacy')
            snapshots = {'initial': digest(world)}
            with closing(sqlite3.connect(':memory:')) as db:
                storage.create_schema(db)
                memory = AgentMemory(db)
                for tick in range(1, 501):
                    for draft in list(world.get('procurement_drafts', {}).values()):
                        if draft['state'] == 'pending' and not approval.problems(world, draft):
                            approval.decision(world, dict(run_id=world['run_id'], rfq=draft['rfq'], revision=draft['revision'], action='approve'), 'direktur.biz')
                    agent.step(world, mode, memory=memory)
                    operations.capture_turn(db, world)
                    if tick in (1, 25, 100, 250, 500):
                        storage.save_world(db, world)
                        world = agent.load_world(db)
                        snapshots[str(tick)] = digest(world)
                snapshots['schema'] = digest(db.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall())
            result[key] = snapshots
    return result


class RefactorContracts(unittest.TestCase):
    setUp = fixture.DirectorHTTPTests.setUp
    request = fixture.DirectorHTTPTests.request
    login = fixture.DirectorHTTPTests.login

    def http_contract(self):
        with agent.connect() as db, db:
            world = agent.new_world('healthy', rng=Random(4))
            world['run_id'] = 'refactor-http'
            agent._save_simulation(db, world)
        responses = {}
        public = ['/api/world', '/api/models', '/api/simulation', '/', '/biz/', '/not-found', '/api/not-found']
        public += ['/' + slug + '/' for slug in agent.COMPANY_NAMES if slug != 'biz']
        for path in public:
            status, body = self.request(path)
            responses['public:' + path] = dict(status=status, sha256=digest(body))
        for floor, username in agent.floors.ACCOUNTS.items():
            token = self.login(username, change=False)
            for path in ('/api/companies/biz/floors/' + floor, '/api/companies/biz/procurement-plans', '/api/companies/biz/director', '/api/memory/' + floor):
                status, body = self.request(path, token=token)
                responses[username + ':' + path] = dict(status=status, sha256=digest(body))
        for slug in agent.COMPANY_NAMES:
            if slug == 'biz':
                continue
            token = self.login('admin.' + slug, change=False)
            for command in ('workspace', 'negotiations', 'status', 'access'):
                path = '/api/companies/' + slug + '/' + command
                status, body = self.request(path, token=token)
                responses[slug + ':' + path] = dict(status=status, sha256=digest(body))
        return responses

    def test_http_responses_match_before_refactor(self):
        self.assertEqual(self.http_contract(), json.loads(FIXTURE.read_text(encoding='utf-8'))['http'])

    def test_simulation_and_sqlite_schema_match_before_refactor(self):
        self.assertEqual(simulation_contract(), json.loads(FIXTURE.read_text(encoding='utf-8'))['simulation'])

    def test_account_schema_statements_match_before_refactor(self):
        from database import account_schema
        tree = ast.parse(Path(account_schema.__file__).read_text(encoding='utf-8'))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef))
        statements = ast.dump(ast.Module(body=function.body, type_ignores=[]), include_attributes=False)
        expected = json.loads(FIXTURE.read_text(encoding='utf-8'))['account_schema_statements']
        self.assertEqual(digest(statements), expected)


if __name__ == '__main__' and '--record' in sys.argv:
    case = RefactorContracts()
    try:
        case.setUp()
        result = dict(http=case.http_contract(), simulation=simulation_contract())
        FIXTURE.parent.mkdir(exist_ok=True)
        FIXTURE.write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(f'Recorded {len(result["http"])} HTTP responses and {len(result["simulation"])} simulation paths.')
    finally:
        case.doCleanups()
elif __name__ == '__main__':
    unittest.main()
