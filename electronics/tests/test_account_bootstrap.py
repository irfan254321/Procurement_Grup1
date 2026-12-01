"""Portable demo identities, private exports, and administrator account recovery."""
from contextlib import closing, redirect_stdout, redirect_stderr
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from company_registry import COMPANY_NAMES
from database import accounts
import manage_accounts
from paths import ROOT, account_document


class AccountBootstrapTests(unittest.TestCase):
    def database(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        return db

    def test_every_fresh_demo_identity_matches_public_document_without_change(self):
        db = self.database()
        created = accounts.ensure_schema(db, COMPANY_NAMES, mode='demo')
        public = (Path(__file__).resolve().parents[1]/'akun-lokal.md').read_text(encoding='utf-8')
        self.assertEqual(len(created), 14)
        for credential in created:
            with self.subTest(username=credential['username']):
                self.assertIn(f"`{credential['username']}` | `{credential['password']}`", public)
                status, session = accounts.authenticate(db, credential['username'], credential['password'])
                self.assertEqual(status, 200)
                self.assertFalse(session['must_change_password'])
        self.assertFalse(db.execute("SELECT 1 FROM users WHERE username='admin.biz' AND active=1").fetchone())

    def test_random_mode_is_opt_in_and_does_not_change_existing_accounts(self):
        db = self.database()
        with patch.dict(os.environ, {'BIZ_INITIAL_PASSWORD_MODE':'random'}):
            created = accounts.ensure_schema(db, COMPANY_NAMES)
        self.assertEqual(len({row['password'] for row in created}), 14)
        for row in created:
            self.assertNotEqual(row['password'], accounts.initial_password(row['company_slug'], mode='demo'))
            self.assertTrue(accounts.authenticate(db,row['username'],row['password'])[1]['must_change_password'])
        identities = db.execute('SELECT id,username,salt,digest FROM users').fetchall()
        self.assertEqual(accounts.ensure_schema(db, COMPANY_NAMES, mode='demo'), [])
        self.assertEqual(db.execute('SELECT id,username,salt,digest FROM users').fetchall(), identities)

    def test_update_releases_only_documented_demo_gate_without_resetting_passwords(self):
        db = self.database()
        accounts.ensure_schema(db, COMPANY_NAMES, mode='demo')
        _, login = accounts.authenticate(db, 'admin.jne', 'jne12345')
        accounts.change_password(db, 'Bearer '+login['token'], 'jne12345', 'my-own-password-123')
        db.execute('UPDATE users SET must_change_password=1')
        before = db.execute('SELECT id,salt,digest FROM users').fetchall()
        self.assertEqual(accounts.ensure_schema(db, COMPANY_NAMES, mode='demo'), [])
        self.assertEqual(db.execute('SELECT id,salt,digest FROM users').fetchall(), before)
        self.assertFalse(accounts.authenticate(db,'direktur.biz','biz12345')[1]['must_change_password'])
        self.assertTrue(accounts.authenticate(db,'admin.jne','my-own-password-123')[1]['must_change_password'])
        self.assertEqual(accounts.authenticate(db,'admin.jne','jne12345')[0],401)

    def test_reset_revokes_target_sessions_preserves_other_accounts_and_audits(self):
        db = self.database()
        accounts.ensure_schema(db, COMPANY_NAMES, mode='demo')
        _, target = accounts.authenticate(db, 'direktur.biz', 'biz12345')
        _, other = accounts.authenticate(db, 'admin.jne', 'jne12345')
        token = 'Bearer ' + target['token']
        accounts.change_password(db, token, 'biz12345', 'changed-director-123')
        before = db.execute('SELECT id,username,company_slug,role,floor_slug FROM users').fetchall()
        reset = accounts.reset_password(db, 'direktur.biz', mode='demo')
        self.assertEqual(reset['password'], 'biz12345')
        self.assertIsNone(accounts.principal(db, token))
        self.assertIsNotNone(accounts.principal(db, 'Bearer '+other['token']))
        self.assertEqual(accounts.authenticate(db, 'direktur.biz', 'changed-director-123')[0], 401)
        status, session = accounts.authenticate(db, 'direktur.biz', 'biz12345')
        self.assertEqual(status, 200)
        self.assertFalse(session['must_change_password'])
        self.assertEqual(db.execute('SELECT id,username,company_slug,role,floor_slug FROM users').fetchall(), before)
        self.assertEqual(db.execute("SELECT count(*) FROM account_audit WHERE action='password_reset_local'").fetchone()[0], 1)
        with self.assertRaises(ValueError):
            accounts.reset_password(db, 'admin.biz')

    def test_export_replaces_reset_row_without_disclosing_other_passwords(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'akun-lokal.md'
            credentials = accounts.ensure_schema(self.database(), COMPANY_NAMES, mode='random')
            accounts.export_credentials(path, credentials)
            target = next(row for row in credentials if row['username']=='direktur.biz')
            original = target['password']
            accounts.export_credentials(path, [{**target,'password':'biz12345'}])
            document = path.read_text(encoding='utf-8')
            self.assertEqual(document.count('`direktur.biz`'), 1)
            self.assertNotIn(original, document)
            self.assertIn(next(row['password'] for row in credentials if row['username']=='admin.jne'), document)

    def test_cli_runs_without_site_packages_or_models_and_keeps_state_on_reset(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'server.sqlite3'
            command = [sys.executable,'-S',str(Path(manage_accounts.__file__)),'--database',str(path)]
            output = subprocess.check_output([*command,'init','--mode','demo'],text=True)
            self.assertIn('14 akun dibuat', output)
            self.assertNotIn('biz12345', output)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE qa_business_data (value TEXT)')
                db.execute("INSERT INTO qa_business_data VALUES ('preserved')")
                before = db.execute('SELECT id,username,digest FROM users').fetchall()
            output = subprocess.check_output([*command,'list'],text=True)
            self.assertIn('admin.jt-cargo', output)
            self.assertNotIn('jnt12345', output)
            subprocess.check_output([*command,'init','--mode','random'],text=True)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT id,username,digest FROM users').fetchall(), before)
            subprocess.check_output([*command,'reset','--username','direktur.biz','--mode','demo'],text=True)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT value FROM qa_business_data').fetchone()[0], 'preserved')
                after = db.execute('SELECT id,username,digest FROM users').fetchall()
                self.assertEqual([row for row in before if row[1]!='direktur.biz'],
                                 [row for row in after if row[1]!='direktur.biz'])
            self.assertEqual(len(list(path.parent.glob('*.before-account-reset-*.bak'))), 1)

    def test_invalid_mode_does_not_partially_create_accounts(self):
        db = self.database()
        with self.assertRaises(ValueError):
            accounts.ensure_schema(db, COMPANY_NAMES, mode='invalid')
        self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='users'").fetchone())

    def test_missing_database_list_or_reset_does_not_create_an_empty_file(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'missing.sqlite3'
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                manage_accounts.main(['--database',str(path),'reset','--username','direktur.biz'])
            self.assertFalse(path.exists())

    def test_runtime_exports_cannot_overwrite_public_demo_document(self):
        self.assertNotEqual(account_document(ROOT/'server.sqlite3'), ROOT/'akun-lokal.md')
        self.assertEqual(account_document(ROOT/'data'/'server.sqlite3'), ROOT/'data'/'akun-lokal.md')
