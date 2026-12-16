import json
import unittest
import httpx
from tongyu_desktop.api import BrainAPI, BrainError

TID='a'*32
NEW='b'*32

class Execution607ClientTests(unittest.TestCase):
    def setUp(self):
        self.requests=[]
        def handle(req):
            self.requests.append((req.method,req.url.path,json.loads(req.content)))
            return httpx.Response(202,json={'task_id':NEW,'id':NEW,'status':'queued'})
        self.api=BrainAPI('http://127.0.0.1:18760',httpx.MockTransport(handle))
        self.addCleanup(self.api.close)
    def test_job_sends_actual_execution_options(self):
        self.assertEqual(self.api.create_job('daily report',employee_id='public-606-chemical-industry',max_parallel_agents=2,max_retries=4),NEW)
        method,path,body=self.requests[-1]
        self.assertEqual((method,path),('POST','/api/workbench/jobs'))
        self.assertEqual(body['max_parallel_agents'],2);self.assertEqual(body['max_retries'],4)
    def test_retry_sends_source_task_id_and_new_options(self):
        self.assertEqual(self.api.retry_research(TID,max_parallel_agents=1,max_retries=3),NEW)
        self.assertEqual(self.requests[-1],('POST','/api/workbench/research-retry',{'task_id':TID,'max_parallel_agents':1,'max_retries':3}))
    def test_invalid_options_not_sent(self):
        for options in ({'max_parallel_agents':0},{'max_parallel_agents':11},{'max_parallel_agents':True},{'max_retries':6}):
            with self.assertRaises(BrainError):self.api.create_job('daily report',**options)
        self.assertEqual(self.requests,[])
    def test_schedule_captures_options(self):
        self.api.create_schedule('daily report',60,team_id='public-606-chemical-team',max_parallel_agents=2,max_retries=1)
        self.assertEqual(self.requests[-1][2]['max_parallel_agents'],2);self.assertEqual(self.requests[-1][2]['max_retries'],1)
