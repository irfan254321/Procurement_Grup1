"""HTTP authorization, consent and observational integrity of government views."""
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent


class DirectorHTTPTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(agent, "DB", Path(folder) / "district.sqlite3"))
        agent.initialize()
        self.credentials = {row["username"]: row for row in agent.INITIAL_CREDENTIALS}
        self.tokens = {}

    def request(self, path, payload=None, *, token=None, method=None, host='www.toweragent.com'):
        handler = object.__new__(agent.Handler)
        handler.path = path
        handler.headers = {"Host": host}
        if token:
            handler.headers["Authorization"] = "Bearer " + token
        encoded = json.dumps(payload).encode()
        handler.headers.update({"Content-Type": "application/json", "Content-Length": str(len(encoded))})
        handler.rfile = io.BytesIO(encoded)
        result = []
        handler.send_data = lambda body, mime="application/json", status=200: result.append((status, body))
        getattr(handler, "do_" + (method or ("POST" if payload is not None else "GET")))()
        self.assertEqual(len(result), 1)
        return result[0]

    def login(self, username, *, change=True):
        if username in self.tokens:
            return self.tokens[username]
        password = self.credentials[username]["password"]
        status, body = self.request("/api/auth/login", {"username": username, "password": password})
        self.assertEqual(status, 200)
        self.assertEqual(body["user"]["username"], username)
        token = body["token"]
        if change:
            status, changed = self.request("/api/auth/password", {
                "current_password": password, "new_password": "local-test-password-123"}, token=token)
            self.assertEqual(status, 200)
            self.assertFalse(changed["user"]["must_change_password"])
            self.tokens[username] = token
        return token

    def simulator(self):
        token = self.login("simulator")
        self.assertEqual(self.request("/api/simulation/control", {"running": False}, token=token)[0], 200)
        return token

    def test_old_government_routes_removed(self):
        for path in ('/pemerintah/', '/api/government/overview', '/api/companies/biz/inspections'):
            self.assertEqual(self.request(path)[0], 404)

    def test_director_role_is_private_and_read_only(self):
        self.assertEqual(self.request('/api/companies/biz/director')[0], 401)
        for account in ('pengadaan.biz', 'admin.techmart', 'simulator'):
            self.assertEqual(self.request('/api/companies/biz/director', token=self.login(account))[0], 403)
        token = self.login('direktur.biz')
        before = self.request('/api/world')[1]['tick']
        status, data = self.request('/api/companies/biz/director', token=token)
        self.assertEqual(status, 200)
        self.assertIn('evaluation', data)
        self.assertEqual(self.request('/api/world')[1]['tick'], before)
        self.assertTrue(self.request('/api/companies/biz/procurement-plans',token=token)[1]['can_decide'])
        self.assertFalse(self.request('/api/companies/biz/procurement-plans',token=self.login('pengadaan.biz'))[1]['can_decide'])
        self.assertEqual(self.request('/api/simulation/control', {'running':False},token=token)[0],403)

    def test_initial_password_and_reset_identity(self):
        token = self.login('direktur.biz',change=False)
        self.assertEqual(self.request('/api/companies/biz/director',token=token)[0],200)
        sim = self.simulator()
        before = self.request('/api/world')[1]['run_id']
        after = self.request('/api/reset/stock',{},token=sim)[1]['run_id']
        self.assertNotEqual(before,after)
