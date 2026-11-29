"""Authorization matrix and role-specific response contracts."""
import unittest
import test_director_http as http
from database import floors, accounts
import agent
import json


class FloorAccessTests(unittest.TestCase):
    setUp = http.DirectorHTTPTests.setUp
    request = http.DirectorHTTPTests.request
    login = http.DirectorHTTPTests.login
    def test_floor_matrix_and_company_matrix(self):
        for owner,username in floors.ACCOUNTS.items():
            token=self.login(username)
            for target in floors.ACCOUNTS:
                status,data=self.request('/api/companies/biz/floors/'+target,token=token)
                self.assertEqual(status,200 if owner==target else 403,(owner,target,data))
            self.assertEqual(self.request('/api/control-tower',token=token)[0],200 if owner=='procurement' else 403)
        companies=[s for s in agent.COMPANY_NAMES if s!='biz']
        for owner in companies:
            token=self.login('admin.'+owner)
            for target in companies:
                status,_=self.request('/api/companies/'+target+'/negotiations',token=token)
                self.assertEqual(status,200 if owner==target else 403,(owner,target))
                status,_=self.request('/api/companies/'+target+'/workspace',token=token)
                self.assertEqual(status,200 if owner==target else 403,(owner,target,'workspace'))
                self.assertEqual(self.request('/api/companies/'+target+'/availability',{'online':True},token=token)[0],200 if owner==target else 403)
                if owner!=target:
                    self.assertEqual(self.request('/api/companies/'+target+'/logout',{},token=token)[0],403)
            for floor in floors.ACCOUNTS:
                self.assertEqual(self.request('/api/companies/biz/floors/'+floor,token=token)[0],403)
        with agent.connect() as db:
            for company in companies:
                self.assertEqual(db.execute('SELECT count(*) FROM users WHERE company_slug=? AND active=1',(company,)).fetchone()[0],1)

    def test_public_and_director_do_not_receive_operational_records(self):
        for user in ('simulator','pengadaan.biz','direktur.biz','admin.jne'):
            data=self.request('/api/world',token=self.login(user))[1]
            self.assertTrue(data['visual_only'])
            self.assertTrue(all(p['units'] in (0,1) for p in data['products']))
            self.assertNotIn('procurement_drafts',data)
            self.assertTrue(all(not supplier for supplier in data['suppliers'].values()))
        from test_procurement_approval import ProcurementApprovalTests
        world=ProcurementApprovalTests().pending()
        with agent.connect() as db,db:
            world['director_approval_version']=1
            agent.storage.save_world(db,world);agent.operations.capture_turn(db,world)
        status,data=self.request('/api/companies/biz/floors/director',token=self.login('direktur.biz'))
        self.assertEqual(status,200)
        encoded=json.dumps(data)
        for field in ('"allocation"','"route"','"suppliers"','"orders": [','"finance":'):
            self.assertNotIn(field,encoded)
        plan=data['plans']['plans'][0]
        self.assertIsNotNone(plan['invoice'])
        self.assertIsNotNone(plan['goods_cost'])
        token=self.login('pengadaan.biz')
        details=self.request('/api/companies/biz/floors/procurement',token=token)[1]
        self.assertTrue(details['suppliers'])
        payload=dict(run_id=world['run_id'],rfq=plan['rfq'],revision=plan['revision'],action='approve')
        self.assertEqual(self.request('/api/companies/biz/procurement-plans',payload,token=token)[0],403)

    def test_wrong_floor_legacy_endpoints_and_memory(self):
        mappings={'seller':'seller','stock':'stock','finance':'finance','deal':'deal','procurement':'procurement'}
        for floor,username in floors.ACCOUNTS.items():
            token=self.login(username)
            for command,owner in [('finance','finance'),('negotiations','deal')]:
                self.assertEqual(self.request('/api/companies/biz/'+command,token=token)[0],200 if floor==owner else 403)
            for role in mappings:
                self.assertEqual(self.request('/api/memory/'+role,token=token)[0],200 if role==floor else 403)
        self.assertEqual(self.request('/api/memory',token=self.login('simulator'))[0],403)
        self.assertEqual(self.request('/api/companies/jne/availability',{'online':False},token=self.login('simulator'))[0],403)

    def test_incomplete_saved_plan_has_safe_director_summary(self):
        with agent.connect() as db,db:
            payload={'purchase_plan':{'product':'Laptop','requested_units':6},
                     'plan_trace':{'allocation':None,'finance':None}}
            db.execute('INSERT INTO procurement_cycles(cycle,tick,payload) VALUES(?,?,?)',('legacy-incomplete',1,json.dumps(payload)))
        status,data=self.request('/api/companies/biz/floors/director',token=self.login('direktur.biz'))
        self.assertEqual(status,200)
        plan=next(p for p in data['plans']['plans'] if p['rfq']=='legacy-incomplete')
        self.assertEqual(plan['state'],'preparing')
        self.assertIsNone(plan['estimated_days'])
        self.assertEqual(plan['checks'],{})
