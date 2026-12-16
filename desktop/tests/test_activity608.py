import json
import unittest
import httpx
from tongyu_desktop.api import BrainAPI
from tongyu_desktop.activity608 import render_activity

TID='1'*32

def event(i,kind,step,agent,text=None):
    return {'id':i,'timestamp':'2026-12-14T02:00:00+00:00','kind':kind,'status':'running','agent_id':agent,'details':{'step_id':step,'call_id':str(i),'provider_call':1},**({'text':text} if text is not None else {})}

class ActivityView608Tests(unittest.TestCase):
    def test_filters_and_structured_scope(self):
        step={'id':'scope','agent_id':'planner','status':'succeeded','result':json.dumps({'scope':'Industry study','clarify':'','queries':[['price'],['supply'],['policy']]})}
        es=[event(1,'activity.model.reasoning','scope','planner','real reasoning'),event(2,'activity.model.output','scope','planner','draft answer'),event(3,'activity.model.output','other','planner','other node text'),event(4,'web.search.started','scope','planner')]
        task={'steps':[step],'activity608':{'items':es}}
        view=render_activity(task,step,'all',False,{'planner':'Planner'});self.assertIn('real reasoning',view);self.assertIn('draft answer',view);self.assertNotIn('other node text',view);self.assertIn('Industry study',view);self.assertIn('price',view)
        self.assertNotIn('draft answer',render_activity(task,step,'think',False,{}))
        self.assertNotIn('real reasoning',render_activity(task,step,'run',False,{}))
        self.assertIn('other node text',render_activity(task,step,'all',True,{}))
    def test_cursor_poll_and_old_server(self):
        calls=[]
        def handle(req):
            cursor=int(req.url.params.get('activity_after',req.url.params.get('after_id',0)));calls.append(cursor)
            result={'items':[event(1,'web.started','s','a')] if cursor==0 else [event(2,'web.completed','s','a')] if cursor==1 else [],'next_after_id':min(cursor+1,2),'has_more':cursor==0}
            return httpx.Response(200,json=result if req.url.path.endswith('/activity608') else {'task_id':TID,'activity608':result})
        api=BrainAPI('https://example.org',transport=httpx.MockTransport(handle));api.token='a';self.addCleanup(api.close)
        self.assertEqual([e['id'] for e in api.task(TID)['activity608']['items']],[1,2]);self.assertEqual(calls,[0,1]);api.task(TID);self.assertEqual(calls,[0,1,2]);api._clear_activity608();api.task(TID);self.assertEqual(calls[-2:],[0,1])
    def test_legacy_task_no_fake_activity(self):
        api=BrainAPI('https://example.org',transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'task_id':TID,'status':'succeeded'})));self.addCleanup(api.close)
        self.assertNotIn('activity608',api.task(TID))
