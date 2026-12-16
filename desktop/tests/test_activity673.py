import unittest
from tongyu_desktop.activity608 import render_activity,event_line

class RecoveryDisplay673Tests(unittest.TestCase):
    def test_selected_step_error_visible_in_actual_output(self):
        step={'id':'identity','agent_id':'scope','status':'failed','error':'HTTP 403; native_no_extracted_content','depends_on':['scope']}
        t={'steps':[step],'activity608':{'items':[]}}
        text=render_activity(t,step,'output',False,{})
        self.assertIn('HTTP 403',text);self.assertIn('native_no_extracted_content',text)
    def test_real_tool_counters_and_recovery_label(self):
        e={'id':1,'kind':'web.search.completed','status':'ok','timestamp':'2026-12-14T02:00:00+00:00','agent_id':'scope','details':{'step_id':'identity','search_calls':2,'extract_calls':3}}
        text=event_line(e,{},True);self.assertIn('\u5b8c\u6210\u641c\u7d22\u5de5\u5177\u6b21\u6570\uff1a2',text);self.assertIn('\u5b8c\u6210\u6293\u53d6\u5de5\u5177\u6b21\u6570\uff1a3',text)
        e['kind']='research.cloud_targeted_extract';self.assertIn('\u5355\u7f51\u9875\u4e91\u7aef\u8865\u5145\u6293\u53d6',event_line(e,{},True))
