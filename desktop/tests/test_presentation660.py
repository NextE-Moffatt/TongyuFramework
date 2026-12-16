import unittest
from copy import deepcopy
from tongyu_desktop.task_presentation660 import display_result
from tongyu_desktop.history_state import RecentHistory

class TaskPresentation660Tests(unittest.TestCase):
    def test_clarification_not_report_or_internal_error(self):
        task={'task_id':'hidden','status':'awaiting_input','result':'Which product?','steps':[{'id':'scope','status':'succeeded','result':'internal'}],'recovery660':{'question':'Which product?','can_resume':True},'error':'Awaiting user clarification'}
        original=deepcopy(task);text=display_result(task)
        self.assertIn('Which product?',text);self.assertNotIn('hidden',text);self.assertNotIn('Awaiting user clarification',text);self.assertEqual(task,original)
    def test_report_keeps_math_and_source(self):
        result='## PPO\n\n$$r_t=\\frac{a}{b}$$';self.assertEqual(display_result({'status':'succeeded','result':result}),result)
    def test_partial_result_not_final(self):
        text=display_result({'status':'paused','steps':[{'id':'p','status':'succeeded','result':'evidence'},{'id':'c','status':'queued','result':'not ready'}]})
        self.assertIn('evidence',text);self.assertNotIn('not ready',text);self.assertIn('尚非完整',text)
    def test_same_task_resumed_newer_status(self):
        h=RecentHistory();tid='a'*32;h.upsert_task({'task_id':tid,'status':'failed','updated_at':'2026-12-14T08:00:00'})
        h.upsert_task({'task_id':tid,'status':'running','updated_at':'2026-12-14T08:01:00'});self.assertEqual(h.get('task',tid)['status'],'running')
        h.upsert_task({'task_id':tid,'status':'failed','updated_at':'2026-12-14T08:00:00'});self.assertEqual(h.get('task',tid)['status'],'running')
