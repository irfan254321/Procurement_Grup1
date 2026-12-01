"""Upgrade saved installations without losing passwords, runs, or orders."""
import sqlite3
import sys
import unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import accounts, sessions, storage


class MigrationTests(unittest.TestCase):
    def test_old_accounts_keep_ids_passwords_and_sessions(self):
        with sqlite3.connect(':memory:') as db:
            credentials = accounts.ensure_schema(db, {'biz':'BIZ','cloudsoft':'CloudSoft'})
            password = next(c['password'] for c in credentials if c['username']=='admin.cloudsoft')
            _, login = accounts.authenticate(db, 'admin.cloudsoft', password)
            old = db.execute("SELECT id,salt,digest FROM users WHERE username='admin.cloudsoft'").fetchone()
            db.execute("DELETE FROM users WHERE role='biz_director'")
            schema = db.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()[0]
            schema = schema.replace('"users"','users').replace('CREATE TABLE users','CREATE TABLE old_users').replace("'biz_director'","'government'")
            db.execute(schema)
            db.execute('INSERT INTO old_users SELECT * FROM users')
            db.execute('DROP TABLE users')
            db.execute('ALTER TABLE old_users RENAME TO users')
            db.execute("INSERT INTO users(username,role,salt,digest) VALUES('pemerintah','government',?,?)",(old[1],old[2]))
            created = accounts.ensure_schema(db, {'biz':'BIZ','cloudsoft':'CloudSoft'})
            self.assertEqual(db.execute("SELECT id,salt,digest FROM users WHERE username='admin.cloudsoft'").fetchone(),old)
            self.assertIsNotNone(accounts.principal(db, 'Bearer '+login['token']))
            self.assertFalse(db.execute("SELECT 1 FROM users WHERE role='government'").fetchone())
            director = next(c for c in created if c['username']=='direktur.biz')
            self.assertNotEqual(director['password'],password)
            self.assertFalse(accounts.authenticate(db,'direktur.biz',director['password'])[1]['must_change_password'])
            self.assertEqual(accounts.ensure_schema(db,{'biz':'BIZ','cloudsoft':'CloudSoft'}),[])

    def test_transfer_preserves_active_run_and_committed_orders(self):
        with sqlite3.connect(':memory:') as db:
            storage.create_schema(db)
            db.execute('CREATE TABLE gm_runs(run_id TEXT PRIMARY KEY,created_at TEXT,start_tick INTEGER,archived INTEGER)')
            db.execute("INSERT INTO gm_runs VALUES('old','today',0,0)")
            committed=dict(rfq='PO',state='committed',revision=3,po='PO-1')
            world=dict(run_id='old',tick=12,day=2,phase='finance',case={'rfq_id':'RFQ','human_authorized':True},
                       procurement_drafts={'RFQ':dict(rfq='RFQ',state='approved',revision=1,audit=[]),'PO':deepcopy(committed)})
            sessions.initialize(db,world)
            self.assertEqual(world['run_id'],'old')
            self.assertEqual(world['phase'],'buyer')
            self.assertEqual(world['procurement_drafts']['RFQ']['state'],'pending')
            self.assertEqual(world['procurement_drafts']['PO'],committed)
            sessions.initialize(db,world)
            self.assertEqual(db.execute('SELECT count(*) FROM procurement_approval_audit').fetchone()[0],1)
            sessions.initialize(db,dict(tick=0,day=0))
            self.assertEqual(db.execute("SELECT archived FROM simulation_runs WHERE run_id='old'").fetchone()[0],1)
