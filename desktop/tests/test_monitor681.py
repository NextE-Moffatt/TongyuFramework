"""Headless auth/monitor contract tests; Qt GUI is separately validated on Windows."""
import json
import unittest
from unittest.mock import patch
import httpx
from tongyu_desktop.api import BrainAPI,BrainError
from tongyu_desktop.client import DesktopClient
from tongyu_desktop.workflow import Workflow
from tongyu_desktop.task_presentation660 import display_result
from tongyu_desktop.activity608 import event_line

A='a'*32;B='b'*32;T='c'*32
OLD='test-expired-token';NEW='test-new-token'

class Monitor681(unittest.TestCase):
    def api(self,wrong_account=False,wrong_password=False,page401=False):
        seen=[]
        def handle(r):
            path=r.url.path;seen.append((r.method,path,r.headers.get('authorization')))
            if path=='/api/auth/login':
                self.assertNotIn('authorization',r.headers);self.assertEqual(json.loads(r.content)['username'],'owner')
                return httpx.Response(401 if wrong_password else 200,json={} if wrong_password else {'access_token':NEW})
            if path=='/api/auth/me':return httpx.Response(200,json={'username':'owner','account_id':B if wrong_account else A})
            if path=='/api/auth/logout':return httpx.Response(200,json={'logged_out':True})
            if path=='/api/tasks/'+T:
                if r.headers.get('authorization')=='Bearer '+OLD and not page401:return httpx.Response(401)
                return httpx.Response(200,json={'task_id':T,'status':'running','activity608':{'items':[{'id':1}],'next_after_id':1,'has_more':True}} if page401 and r.headers.get('authorization')=='Bearer '+OLD else {'task_id':T,'status':'succeeded','result':'report','steps':[]})
            if path=='/api/tasks/'+T+'/activity608':return httpx.Response(401)
            raise AssertionError(path)
        a=BrainAPI('http://127.0.0.1:18760',transport=httpx.MockTransport(handle));a.token=OLD;a.identity={'account_id':A,'username':'owner'};self.addCleanup(a.close)
        return a,seen
    def test_401_relogin_same_account_get_existing_task_no_resubmit(self):
        a,seen=self.api()
        with self.assertRaisesRegex(BrainError,'HTTP 401'):Workflow(a).inspect(T)
        c=DesktopClient();c.api=a;c.remember=False
        self.assertEqual(c.reauthenticate('test-password',A)['identity']['account_id'],A)
        self.assertEqual(Workflow(a).inspect(T)['status'],'succeeded')
        self.assertEqual([x[:2] for x in seen],[('GET','/api/tasks/'+T),('POST','/api/auth/login'),('GET','/api/auth/me'),('GET','/api/tasks/'+T)])
        self.assertEqual(a.token,NEW)
    def test_wrong_account_same_name_refused(self):
        a,seen=self.api(wrong_account=True)
        with self.assertRaisesRegex(BrainError,'账号 ID'):a.reauthenticate('test-password',A)
        self.assertFalse(a.token);self.assertEqual(a.identity['account_id'],A)
        self.assertIn(('POST','/api/auth/logout','Bearer '+NEW),seen)
        self.assertFalse(any('/api/tasks/' in p for _,p,_ in seen))
    def test_wrong_password_does_not_lose_original_account_or_retry(self):
        a,seen=self.api(wrong_password=True)
        with self.assertRaisesRegex(BrainError,'HTTP 401'):a.reauthenticate('bad',A)
        self.assertEqual(a.identity['account_id'],A);self.assertEqual(a.token,'');self.assertEqual(len(seen),1)
    def test_activity_page_401_is_not_swallowed(self):
        a,seen=self.api(page401=True)
        with self.assertRaisesRegex(BrainError,'HTTP 401'):a.task(T)
    def test_report_delivery_and_true_failure_are_distinct(self):
        report='# 企业对接价值研判报告\n\n已验证事实'
        self.assertIn('历史报告已交付 · 可补充研究',display_result({'status':'incomplete','result':report}))
        self.assertIn('报告已生成 · 存在执行异常',display_result({'status':'failed','result':report}))
        self.assertIn('执行失败',display_result({'status':'failed','result':'ordinary failure'}))
    def test_active_partial_step_visible_and_recovery_label(self):
        task={'status':'running','steps':[{'id':'identity','status':'incomplete','result':'保留的证据'},{'id':'operations','status':'running','result':'not ready'}]}
        text=display_result(task);self.assertIn('保留的证据',text);self.assertNotIn('not ready',text)
        line=event_line({'kind':'research.cloud_partial_recovered','status':'incomplete','details':{'reason':'timeout','sources':1}}, {},True)
        self.assertIn('已保留',line);self.assertIn('timeout',line)
