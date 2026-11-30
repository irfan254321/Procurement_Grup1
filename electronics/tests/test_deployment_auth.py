"""Fresh-server credentials, persistent identities, and single-origin deployment."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_director_http as http
import agent
from database import accounts


class DeploymentAuthTests(unittest.TestCase):
    setUp=http.DirectorHTTPTests.setUp
    request=http.DirectorHTTPTests.request
    login=http.DirectorHTTPTests.login

    def test_new_server_credentials_and_passwords_survive_restart(self):
        username='direktur.biz';password=self.credentials[username]['password']
        self.assertEqual(password,'biz12345')
        token=self.login(username)
        with agent.connect() as db:
            before=db.execute('SELECT id,salt,digest FROM users WHERE username=?',(username,)).fetchone()
        agent.initialize()
        with agent.connect() as db:
            self.assertEqual(db.execute('SELECT id,salt,digest FROM users WHERE username=?',(username,)).fetchone(),before)
            self.assertIsNotNone(accounts.principal(db,'Bearer '+token))
            self.assertEqual(accounts.authenticate(db,username,password)[0],401)
            self.assertEqual(accounts.authenticate(db,username,'local-test-password-123')[0],200)

    def test_single_origin_deployment_uses_relative_sites_and_company_scopes(self):
        with patch.dict(os.environ,{'BIZ_LOCAL_DOMAINS':'0'}):
            status,data=self.request('/api/models',host='www.toweragent.com')
            self.assertEqual(status,200)
            self.assertTrue(all(path.startswith('/') for path in data['company_policy']['sites'].values()))
            password=self.credentials['admin.furniworks']['password']
            status,_=self.request('/api/auth/login',dict(username='admin.furniworks',password=password,company_slug='quickdeliver'))
            self.assertEqual(status,403)
            token=self.login('keuangan.biz')
            self.assertEqual(self.request('/api/companies/biz/floors/director',token=token)[0],403)
            self.assertEqual(self.request('/api/companies/biz/floors/finance',token=token)[0],200)

    def test_persistent_database_location_is_configurable_without_moving_model_data(self):
        target=Path(agent.DB).parent/'persistent'/'server.sqlite3'
        env={**os.environ,'BIZ_DATABASE_PATH':str(target)}
        command=[sys.executable,'-c','import paths,json; print(json.dumps([str(paths.WORLD_DATABASE),str(paths.DATA)]))']
        output=subprocess.check_output(command,cwd=Path(agent.__file__).parent,env=env,text=True)
        database,data=map(Path,json.loads(output))
        self.assertEqual(database,target)
        self.assertEqual(data,Path(agent.__file__).parent/'data')
        with patch.object(agent,'DB',target):
            agent.initialize()
            self.assertTrue(target.is_file())
            self.assertTrue((target.parent/'akun-lokal.md').is_file())
