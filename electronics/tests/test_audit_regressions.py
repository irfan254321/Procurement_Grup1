"""Regression coverage for independently reproduced audit findings."""
import http.client
import json
import os
import socket
import sqlite3
import threading
import unittest
from unittest.mock import patch

import test_director_http as fixture
import agent
import simulation_clock
from database import accounts


class AuditRegressionTests(unittest.TestCase):
    setUp = fixture.DirectorHTTPTests.setUp
    request = fixture.DirectorHTTPTests.request
    login = fixture.DirectorHTTPTests.login

    def test_unicode_password_and_attempt_limit(self):
        token = self.login('direktur.biz', change=False)
        endpoint = '/api/auth/password'
        self.assertEqual(self.request(endpoint, dict(current_password='biz12345',new_password='rahasia😀123'),token=token)[0],200)
        self.assertEqual(self.request('/api/auth/login',dict(username='direktur.biz',password='rahasia😀123'))[0],200)
        for _ in range(5):
            self.assertEqual(self.request(endpoint,dict(current_password='wrong',new_password='different123'),token=token)[0],403)
        self.assertEqual(self.request(endpoint,dict(current_password='wrong',new_password='different123'),token=token)[0],429)

    def test_wrong_password_does_not_reveal_company_membership(self):
        for username in ('admin.cloudsoft','does-not-exist'):
            status,body=self.request('/api/auth/login',dict(username=username,password='wrong',company_slug='biz'))
            self.assertEqual(status,401)
            self.assertEqual(body['error'],'Username atau kata sandi salah.')

    def test_internal_errors_are_redacted_on_both_public_endpoints(self):
        with agent.connect() as db,db:
            db.execute("UPDATE simulation_runtime SET last_error='private/path/secret-error'")
        for path in ('/api/simulation','/api/world'):
            status,body=self.request(path)
            self.assertEqual(status,200)
            self.assertNotIn('secret-error',json.dumps(body))

    def test_clock_retries_transient_database_contention(self):
        def busy(db):
            raise sqlite3.OperationalError('database is locked')
        clock=simulation_clock.SimulationClock(agent.connect,busy)
        self.assertFalse(clock.run_once(now=10**12))
        with agent.connect() as db:
            self.assertTrue(simulation_clock.state(db)['running'])
            self.assertIsNone(simulation_clock.state(db)['last_error'])

    def test_manual_biz_tax_disabled_without_affecting_vendor_vat(self):
        token=self.login('keuangan.biz')
        with patch.dict(os.environ,{'BIZ_MANUAL_FINANCE':'0'}):
            before=self.request('/api/companies/biz/finance',token=token)[1]
            self.assertEqual(self.request('/api/companies/biz/finance',dict(action='assessment',kind='pbb',amount=10**12),token=token)[0],400)
            after=self.request('/api/companies/biz/finance',token=token)[1]
        self.assertEqual(before,after)
        from finance import vat
        self.assertGreater(vat(100),0)

    def test_offline_private_data_still_requires_owner(self):
        with agent.connect() as db,db:
            world=agent.load_world(db)
            world['company_availability']['JNE']=False
            agent.storage.save_world(db,world)
        path='/api/companies/jne/negotiations'
        self.assertEqual(self.request(path)[0],401)
        self.assertEqual(self.request(path,token=self.login('admin.techmart'))[0],403)
        self.assertEqual(self.request(path,token=self.login('admin.jne'))[0],503)

    def test_partial_http_login_never_holds_database_lock(self):
        reading=threading.Event()
        class ProbeHandler(agent.Handler):
            def do_POST(self):
                original=self.rfile
                class Reader:
                    def read(self,length):
                        reading.set()
                        return original.read(length)
                    def __getattr__(self,name):
                        return getattr(original,name)
                self.rfile=Reader()
                super().do_POST()
            def log_message(self,*args):
                pass
        server=agent.ExclusiveHTTPServer(('127.0.0.1',0),ProbeHandler)
        server.daemon_threads=True
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        connection=socket.create_connection(server.server_address,timeout=3)
        try:
            connection.sendall(b'POST /api/auth/login HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: 4000\r\n\r\n')
            self.assertTrue(reading.wait(3))
            with agent.connect() as db,db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE simulation_runtime SET revision=revision+1')
            # Finish the body and response so no request thread outlives its DB.
            payload=json.dumps(dict(username='not-real',password='wrong')).encode().ljust(4000,b' ')
            connection.sendall(payload)
            self.assertIn(b'401',connection.recv(4096))
            client=http.client.HTTPConnection(*server.server_address,timeout=3)
            client.request('HEAD','/api/world')
            response=client.getresponse()
            self.assertEqual(response.status,200)
            self.assertEqual(response.getheader('X-Content-Type-Options'),'nosniff')
            self.assertEqual(response.read(),b'')
            client.close()
        finally:
            connection.close()
            server.shutdown();server.server_close();worker.join(3)

    def test_unchanged_demand_history_is_not_rewritten(self):
        with agent.connect() as db,db:
            world=agent.load_world(db)
            world['daily_demand']={'probe':dict(day=0,sku='Laptop',requested=2)}
            agent.storage.save_world(db,world)
            statements=[]
            db.set_trace_callback(statements.append)
            agent.storage.save_world(db,world)
            db.set_trace_callback(None)
            self.assertFalse(any('REPLACE INTO daily_demand' in sql for sql in statements))
            world['daily_demand']['probe']['requested']=3
            agent.storage.save_world(db,world)
            payload=db.execute('SELECT payload FROM daily_demand WHERE sku=?',('Laptop',)).fetchone()[0]
            self.assertEqual(json.loads(payload)['requested'],3)

    def test_active_vendor_ids_match_training_range(self):
        from supply_chain import quote_routes
        world=agent.new_world('healthy')
        for expected,vendor in enumerate(('CloudSoft Corp.','FurniWorks Ltd.','QuickDeliver Ltd.','TechMart Inc.')):
            for route in quote_routes(world,vendor,1,100):
                self.assertEqual(route['risk_features'][0],expected)


if __name__=='__main__':
    unittest.main()
