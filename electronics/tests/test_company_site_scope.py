"""Company-host boundaries, including correct passwords on the wrong website."""
import unittest
import test_director_http as http
import agent
from local_domains import COMPANY_DOMAINS
from database.floors import ACCOUNTS


class CompanySiteScopeTests(unittest.TestCase):
    setUp=http.DirectorHTTPTests.setUp
    request=http.DirectorHTTPTests.request
    login=http.DirectorHTTPTests.login

    def test_every_company_rejects_other_company_credentials_without_a_session(self):
        for company,host in COMPANY_DOMAINS.items():
            for owner in COMPANY_DOMAINS:
                if owner==company:
                    continue
                username='toko.biz' if owner=='biz' else 'admin.'+owner
                with self.subTest(site=company,account=owner):
                    with agent.connect() as db:
                        before=db.execute('SELECT count(*) FROM user_sessions').fetchone()[0]
                    status,data=self.request('/api/auth/login',{'username':username,'password':self.credentials[username]['password']},host=host)
                    self.assertEqual(status,403)
                    self.assertNotIn('token',data)
                    with agent.connect() as db:
                        self.assertEqual(db.execute('SELECT count(*) FROM user_sessions').fetchone()[0],before)
        self.assertEqual(self.request('/api/auth/login',{'username':'simulator','password':self.credentials['simulator']['password']},host=COMPANY_DOMAINS['quickdeliver'])[0],403)

    def test_all_biz_floors_and_seven_companies_can_login_on_their_own_site(self):
        identities=[('biz',username) for username in ACCOUNTS.values()]+[(slug,'admin.'+slug) for slug in COMPANY_DOMAINS if slug!='biz']
        for company,username in identities:
            status,data=self.request('/api/auth/login',{'username':username,'password':self.credentials[username]['password'],'company_slug':company},host=COMPANY_DOMAINS[company])
            self.assertEqual(status,200,(company,username,data))
            self.assertEqual(data['user']['company_slug'],company)

    def test_existing_tokens_cannot_be_reused_on_a_foreign_company_site(self):
        for owner in COMPANY_DOMAINS:
            username='toko.biz' if owner=='biz' else 'admin.'+owner
            token=self.login(username)
            for target,host in COMPANY_DOMAINS.items():
                self.assertEqual(self.request('/api/auth/me',token=token,host=host)[0],200 if owner==target else 403,(owner,target))
            if owner!='biz':
                endpoint='/api/companies/'+owner+'/workspace'
                self.assertEqual(self.request(endpoint,token=token,host=COMPANY_DOMAINS[owner])[0],200)
                foreign='quickdeliver' if owner!='quickdeliver' else 'furniworks'
                self.assertEqual(self.request(endpoint,token=token,host=COMPANY_DOMAINS[foreign])[0],403)

    def test_payload_spoofing_direct_workspace_url_and_local_context_are_rejected(self):
        password=self.credentials['admin.furniworks']['password']
        payload={'username':'admin.furniworks','password':password,'company_slug':'furniworks'}
        self.assertEqual(self.request('/api/auth/login',payload,host=COMPANY_DOMAINS['quickdeliver'])[0],403)
        self.assertEqual(self.request('/companies/furniworks/workspace/',host=COMPANY_DOMAINS['quickdeliver'])[0],403)
        self.assertEqual(self.request('/api/companies/furniworks/access',{'username':'admin.furniworks','password':password},host=COMPANY_DOMAINS['quickdeliver'])[0],403)
        payload['company_slug']='quickdeliver'
        self.assertEqual(self.request('/api/auth/login',payload,host='localhost:8081')[0],403)
        payload={'username':'toko.biz','password':self.credentials['toko.biz']['password'],'company_slug':'biz','floor_slug':'finance'}
        self.assertEqual(self.request('/api/auth/login',payload,host=COMPANY_DOMAINS['biz'])[0],403)
