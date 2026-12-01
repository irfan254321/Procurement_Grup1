import sqlite3
import sys
import time
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import accounts, company_access
import simulation_clock


class AccountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = sqlite3.connect(":memory:")
        cls.credentials = accounts.ensure_schema(cls.seed, {"biz": "BIZ", "cloudsoft": "CloudSoft"})
        cls.seed.commit()

    @classmethod
    def tearDownClass(cls):
        cls.seed.close()

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.seed.backup(self.db)
        self.addCleanup(self.db.close)

    def login(self, username="keuangan.biz"):
        password = next(c["password"] for c in self.credentials if c["username"] == username)
        status, body = accounts.authenticate(self.db, username, password)
        self.assertEqual(status, 200)
        return "Bearer " + body["token"], password

    def test_company_identity_and_initial_password_change(self):
        authorization, password = self.login()
        user = accounts.principal(self.db, authorization)
        self.assertEqual(user["role"], "company_admin")
        self.assertEqual(user["company_slug"], "biz")
        self.assertFalse(user["must_change_password"])
        status, body = accounts.change_password(self.db, authorization, password, "new-secret-password")
        self.assertEqual(status, 200)
        self.assertFalse(body["user"]["must_change_password"])
        self.assertEqual(accounts.authenticate(self.db, "keuangan.biz", password)[0], 401)
        self.assertEqual(accounts.authenticate(self.db, "keuangan.biz", "new-secret-password")[0], 200)

    def test_password_change_revokes_other_sessions_and_logout_revokes_current(self):
        authorization, password = self.login()
        other, _ = self.login()
        self.assertEqual(accounts.change_password(self.db, authorization, password, "new-password-123")[0], 200)
        self.assertIsNone(accounts.principal(self.db, other))
        self.assertIsNotNone(accounts.principal(self.db, authorization))
        accounts.logout(self.db, authorization)
        self.assertIsNone(accounts.principal(self.db, authorization))

    def test_government_and_admin_are_distinct_from_company(self):
        for username, role in (("direktur.biz", "biz_director"), ("simulator", "simulator_admin")):
            authorization, _ = self.login(username)
            user = accounts.principal(self.db, authorization)
            self.assertEqual(user["role"], role)
            self.assertEqual(user["company_slug"], "biz" if role == "biz_director" else None)

    def test_expiry_disabled_user_and_bruteforce(self):
        authorization, _ = self.login()
        self.db.execute("UPDATE user_sessions SET expires=0")
        self.assertIsNone(accounts.principal(self.db, authorization))
        authorization, _ = self.login()
        self.db.execute("UPDATE users SET active=0 WHERE username='keuangan.biz'")
        self.assertIsNone(accounts.principal(self.db, authorization))
        for _ in range(5):
            self.assertEqual(accounts.authenticate(self.db, "admin.cloudsoft", "bad-password")[0], 401)
        self.assertEqual(accounts.authenticate(self.db, "admin.cloudsoft", "bad-password")[0], 429)

    def test_bootstrap_is_idempotent_and_does_not_store_plaintext(self):
        self.assertEqual(accounts.ensure_schema(self.db, {"biz": "BIZ", "cloudsoft": "CloudSoft"}), [])
        dump = "\n".join(self.db.iterdump())
        self.assertTrue(all(c["password"] not in dump for c in self.credentials))

    def test_existing_company_password_is_preserved(self):
        self.db.execute("CREATE TABLE company_passwords(slug TEXT PRIMARY KEY,salt BLOB,digest BLOB)")
        salt = b"legacy salt 123"
        self.db.execute("INSERT INTO company_passwords VALUES (?,?,?)", ("newco", salt, company_access.password_digest("legacy-secret", salt)))
        created = accounts.ensure_schema(self.db, {"biz": "BIZ", "cloudsoft": "CloudSoft", "newco": "New company"})
        self.assertTrue(created[0]["migrated"])
        self.assertEqual(accounts.authenticate(self.db, "admin.newco", "legacy-secret")[0], 200)

    def test_document_exports_only_initial_credentials_explicitly(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "private-accounts.md"
            accounts.export_credentials(path, self.credentials)
            contents = path.read_text(encoding="utf-8")
            self.assertIn("Jangan unggah ke GitHub", contents)
            self.assertTrue(all(c["password"] in contents for c in self.credentials))
            accounts.export_credentials(path, [])
            self.assertEqual(path.read_text(encoding="utf-8"), contents)


class ClockTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "clock.sqlite3"
        self.connect = lambda: closing(sqlite3.connect(self.path, timeout=2))
        with self.connect() as db, db:
            simulation_clock.ensure_schema(db)
            db.execute("CREATE TABLE counter(value INTEGER)")
            db.execute("INSERT INTO counter VALUES (0)")
        self.stamp = time.time() + 10

    @staticmethod
    def advance(db):
        db.execute("UPDATE counter SET value=value+1")

    def test_two_workers_share_single_due_time(self):
        first, second = [simulation_clock.SimulationClock(self.connect, self.advance) for _ in range(2)]
        self.assertTrue(first.run_once(now=self.stamp))
        self.assertFalse(second.run_once(now=self.stamp))
        self.assertTrue(second.run_once(now=self.stamp + 2))
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT value FROM counter").fetchone()[0], 2)

    def test_pause_and_interval_are_durable(self):
        clock = simulation_clock.SimulationClock(self.connect, self.advance)
        with self.connect() as db, db:
            simulation_clock.configure(db, running=False, interval_ms=1000)
        self.assertFalse(clock.run_once(now=self.stamp))
        with self.connect() as db, db:
            self.assertFalse(simulation_clock.state(db)["running"])
            simulation_clock.configure(db, running=True)
        self.assertTrue(clock.run_once(now=self.stamp))
        self.assertTrue(clock.run_once(now=self.stamp + 1))

    def test_failed_turn_rolls_back_and_pauses_with_error(self):
        def failure(db):
            self.advance(db)
            raise ValueError("Test business failure")
        clock = simulation_clock.SimulationClock(self.connect, failure)
        self.assertFalse(clock.run_once(now=self.stamp))
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT value FROM counter").fetchone()[0], 0)
            self.assertFalse(simulation_clock.state(db)["running"])
            self.assertIn("Test business failure", simulation_clock.state(db)["last_error"])

    def test_reading_clock_does_not_advance_world(self):
        with self.connect() as db:
            for _ in range(20):
                simulation_clock.state(db)
            self.assertEqual(db.execute("SELECT value FROM counter").fetchone()[0], 0)

    def test_clock_control_validation(self):
        with self.connect() as db:
            for arguments in ({"running": 1}, {"interval_ms": 10000}, {"interval_ms": True}):
                with self.assertRaises(ValueError):
                    simulation_clock.configure(db, **arguments)


if __name__ == "__main__":
    unittest.main()
