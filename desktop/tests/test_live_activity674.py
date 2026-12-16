"""Trace performance/recovery regressions without live service calls."""
import json
import tempfile
import time
import unittest
from pathlib import Path
import httpx
from tongyu_desktop.api import BrainAPI, BrainError
from tongyu_desktop.live_activity674 import live_activity, live_result, view_signature, LIVE_CHARS, LIVE_EVENTS
from tongyu_desktop.workflow import Workflow

TID='a'*32

def event(i,step='identity',text=None):
    return {'id':i,'kind':'activity.model.output' if text is not None else 'web.search.completed','timestamp':'2026-12-14T02:00:00+00:00','status':'ok','agent_id':'expert','details':{'step_id':step,'query':'real query '+str(i),'call_id':str(i)},**({'text':text} if text is not None else {})}

def page(events, cursor, n=200, tail=False):
    es=[e for e in events if e['id']>cursor]
    if tail:return {'items':es[-n:],'next_after_id':es[-1]['id'] if es else cursor,'has_more':False,'tail':True,'older_available':len(es)>n}
    return {'items':es[:n],'next_after_id':es[min(n,len(es))-1]['id'] if es else cursor,'has_more':len(es)>n}

class LiveViewTests(unittest.TestCase):
    def test_large_trace_is_bounded_and_does_not_mutate_history(self):
        es=[event(i,text='marker '+str(i)+' '+('真实正文'*600)) for i in range(1,5001)]
        t={'task_id':TID,'status':'running','steps':[],'activity608':{'items':es,'next_after_id':5000}}
        start=time.perf_counter();text,shown,older=live_activity(t,None,'all',True,{});elapsed=time.perf_counter()-start
        self.assertLessEqual(shown,LIVE_EVENTS);self.assertLessEqual(len(text),LIVE_CHARS)
        self.assertTrue(older);self.assertIn('5000',text);self.assertNotIn('真实正文'*600,text)
        self.assertEqual(len(es),5000);self.assertEqual(es[-1]['text'],'marker 5000 '+('真实正文'*600))
        print(f'\nProjection: 5000 synthetic events, {shown} rendered, {len(text)} chars, {elapsed*1000:.1f} ms (pure Python, not Qt)')
    def test_filter_before_window_and_error_visible(self):
        step={'id':'identity','agent_id':'expert','status':'incomplete','error':'no_valid_claims','result':'evidence remains','depends_on':[]}
        es=[event(1,'identity','earlier selected output')]+[event(i,'operations','different branch') for i in range(2,1000)]
        t={'steps':[step],'activity608':{'items':es}}
        text,n,_=live_activity(t,step,'output',False,{})
        self.assertIn('earlier selected output',text);self.assertNotIn('different branch',text);self.assertIn('no_valid_claims',text);self.assertEqual(n,1)
    def test_preview_only_active_report_full_terminal(self):
        original='complete evidence '+('x'*20000)
        t={'status':'running','steps':[{'id':'identity','status':'succeeded','result':original}]}
        self.assertLess(len(live_result(t)),3000);self.assertNotIn(original,live_result(t))
        t.update(status='succeeded',result=original)
        self.assertEqual(live_result(t),original)
    def test_no_repaint_signature_unchanged_and_changes_on_state(self):
        t={'task_id':TID,'status':'running','steps':[],'activity608':{'items':[event(1)],'next_after_id':1}}
        key=view_signature(t,None,'run',True,True)
        self.assertEqual(key,view_signature(dict(t),None,'run',True,True))
        self.assertNotEqual(key,view_signature(t,None,'output',True,True))
        self.assertNotEqual(key,view_signature(t,None,'run',True,False))
        t['activity608']['items'].append(event(2));t['activity608']['next_after_id']=2
        self.assertNotEqual(key,view_signature(t,None,'run',True,True))

class TransportTests(unittest.TestCase):
    def setup_api(self,events,legacy=False,fail_export=False):
        calls=[]
        def handle(r):
            self.assertEqual(r.headers.get('Authorization'),'Bearer fixture')
            cursor=int(r.url.params.get('activity_after',r.url.params.get('after_id',0)))
            tail=r.url.params.get('activity_tail')=='true' and not legacy
            calls.append((cursor,tail))
            if fail_export and r.url.path.endswith('/activity608'):return httpx.Response(503,json={})
            p=page(events,cursor,tail=tail)
            if r.url.path.endswith('/activity608'):return httpx.Response(200,json=p)
            return httpx.Response(200,json={'task_id':TID,'status':'running','activity608':p})
        api=BrainAPI('https://example.org',transport=httpx.MockTransport(handle));api.token='fixture';self.addCleanup(api.close)
        return api,calls
    def test_tail_incremental_cache_limit(self):
        events=[event(i) for i in range(1,1301)]
        api,calls=self.setup_api(events)
        result=api.task(TID)['activity608'];self.assertEqual(calls,[(0,True)])
        self.assertEqual(result['items'][0]['id'],1101);self.assertTrue(result['older_available'])
        events.extend(event(i) for i in range(1301,2301));calls.clear()
        result=api.task(TID)['activity608'];self.assertEqual(len(calls),2);self.assertTrue(result['has_more']);self.assertEqual(result['next_after_id'],1700)
        result=api.task(TID)['activity608'];self.assertEqual(len(result['items']),600);self.assertEqual(result['next_after_id'],2100)
        result=api.task(TID)['activity608'];self.assertEqual(result['items'][-1]['id'],2300);self.assertFalse(result['has_more']);self.assertEqual(len(result['items']),600)
    def test_full_export_not_limited_by_preview(self):
        events=[event(i) for i in range(1,1301)];api,calls=self.setup_api(events)
        api.task(TID);self.assertEqual(len(api.task(TID)['activity608']['items']),200)
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'trace.jsonl';n=api.export_activity674(TID,dest)
            records=[json.loads(line) for line in dest.read_text(encoding='utf-8').splitlines()]
            self.assertEqual(n,1300);self.assertEqual(records[0]['through_trace_id'],1300)
            self.assertEqual([e['id'] for e in records[1:]],list(range(1,1301)))
    def test_export_failure_does_not_overwrite_existing_file(self):
        api,_=self.setup_api([event(i) for i in range(1,300)],fail_export=True)
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'trace.jsonl';dest.write_text('keep')
            with self.assertRaises(BrainError):api.export_activity674(TID,dest)
            self.assertEqual(dest.read_text(),'keep');self.assertEqual(list(Path(td).iterdir()),[dest])
    def test_legacy_backlog_is_bounded(self):
        api,calls=self.setup_api([event(i) for i in range(1,1001)],legacy=True)
        a=api.task(TID)['activity608'];self.assertEqual(len(calls),2);self.assertEqual(a['next_after_id'],400);self.assertTrue(a['has_more'])
    def test_incomplete_is_terminal_not_unknown(self):
        class API:
            def task(self,tid):return {'task_id':tid,'status':'incomplete'}
        self.assertEqual(Workflow(API()).inspect(TID)['status'],'incomplete')

if __name__=='__main__':unittest.main()
