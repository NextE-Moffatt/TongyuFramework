"""Exercise production Window methods with widget doubles, without Qt installed."""
import unittest
from types import SimpleNamespace as NS, MethodType
from unittest.mock import Mock
from tongyu_desktop.chat_navigation683 import LiveChat,HistoryRead
from tongyu_desktop.history_state import RecentHistory,stamp
from tongyu_desktop.presentation618 import display_turns
from tongyu_desktop.workflow import Workflow
from tongyu_desktop.api import BrainError
from test_history_516 import methods

A='a'*32;B='b'*32;T='c'*32

class TestState683(unittest.TestCase):
    def test_live_state_does_not_mutate_prior_view(self):
        original=[{'role':'user','content':'older'},{'role':'assistant','content':'old answer'}]
        a=LiveChat(A,'A',original,'new');b=[{'role':'assistant','content':'B'}]
        a.append('first');a.append(' second');a.finish({'answer':'final answer','history_saved':True,'finish_reason':'stop'})
        a.append('late');self.assertEqual(a.messages[-1]['content'],'final answer');self.assertEqual(b[0]['content'],'B');self.assertEqual(len(original),2)
    def test_failure_stays_in_origin(self):
        a=LiveChat(A,'A',[],'new');a.append('partial');a.finish(error='network');self.assertIn('partial',a.messages[-1]['content']);self.assertIn('不会自动重发',a.messages[-1]['content'])
    def test_superseded_history_generation(self):
        h=HistoryRead();a=h.begin('session',A);b=h.begin('task',T);self.assertFalse(h.matches(a,'session',A));self.assertTrue(h.matches(b,'task',T));h.invalidate();self.assertFalse(h.matches(b,'task',T))

class TestWindow683(unittest.TestCase):
    def setUp(self):
        names={'set_busy','select_session','open_history','cancel_history683','chat_visible683','show_live_chat683','browse_history683','apply_history683','append_delta','flush_chat_preview682','show_web_progress','finish_chat683','recent_selection','return_chat','render_history'}
        qt=NS(ItemDataRole=NS(UserRole=1));qmessage=Mock();self.ns=methods('app.py','Window',names,{'Qt':qt,'QPushButton':object,'QMessageBox':qmessage,'Workflow':Workflow,'BrainError':BrainError,'ConnectionErrorSafe':RuntimeError,'display_turns':display_turns,'stamp':stamp})
        w=NS(_live_chat683=LiveChat(A,'A',[],'Question A'),_history683=HistoryRead(),_history_future683=None,_chat_render_dirty683=None,_chat_detail683={},_feedback683={},_lake611_feedback_request=None,session_id=A,task_id=None,_monitor_id=None,_monitor_snapshot=None,_messages=[],_pending_delta682=[],logged_in=True,busy=True,recent_state=RecentHistory(),client=NS(api=Mock()),work_pages=Mock(),task_tabs=Mock(),statusBar=Mock(),history_pool683=Mock(),bus=Mock(),repaint_recent=Mock(),clear_navigation=Mock(),set_home=Mock(),workspace=Mock(),project_tools=Mock(),inspect_task_result=Mock(),render_task=Mock(),render_conversation=Mock(),update_continue605=Mock(),render_timer=Mock(),output=Mock(),detail=Mock(),heading=Mock(),send=Mock(),input=Mock(),continue605=Mock(),sessions=Mock(),trace_timer674=Mock())
        for k in ('task_id_input','advanced_panel','step_list','step_detail','task_subject','task_summary','task_output','clarify660','clarify_submit660','pause660_btn','resume660_btn','retry607_btn','login_page','chat_page','nav','_stream_composer682','_stream_body682','_stream_sidebar682','history_button683','refresh','new','disconnect_button','logout_button','task_submit','task_input','task_refresh','task_cancel','task_recent','local_read'):
            setattr(w,k,Mock())
        w._stream_body682.findChildren.return_value=[];w._stream_sidebar682.findChildren.return_value=[w.history_button683]
        self.tab=0;self.page=0;w.work_pages.currentIndex.side_effect=lambda:self.page;w.work_pages.setCurrentIndex.side_effect=lambda v:setattr(self,'page',v);w.task_tabs.currentIndex.side_effect=lambda:self.tab;w.task_tabs.setCurrentIndex.side_effect=lambda v:setattr(self,'tab',v)
        for name in names:
            if name in ('render_history','set_busy'):
                continue
            setattr(w,name,MethodType(self.ns[name],w))
        w.set_busy=Mock(side_effect=lambda busy,*a,**k:setattr(w,'busy',busy));w.render_history=Mock(side_effect=lambda d:setattr(w,'_messages',d['messages']))
        w._messages=w._live_chat683.messages;w.recent_state.set_sessions([{'id':A,'title':'A'},{'id':B,'title':'B'}]);w.recent_state.upsert_task({'id':T,'status':'succeeded'},title='T')
        self.w=w
    def take_read(self):
        w=self.w;w.history_pool683.submit.call_args.args[0]();return w.bus.result.emit.call_args.args[1]
    def test_sidebar_not_locked_only_mutations(self):
        w=self.w;self.ns['set_busy'](w,True,'stream',chat_stream=True)
        w.sessions.setEnabled.assert_called_with(True);w.history_button683.setEnabled.assert_called_with(True);w.send.setEnabled.assert_called_with(False);w.chat_page.setEnabled.assert_called_with(True);w._stream_sidebar682.setEnabled.assert_not_called()
    def test_click_completed_task_while_streaming(self):
        w=self.w;w.client.api.task.return_value={'task_id':T,'status':'succeeded','result':'task output'}
        item=Mock();item.data.return_value={'kind':'task','id':T};w.select_session(item)
        self.assertEqual(w.task_id,T);self.assertTrue(w.busy);self.assertEqual(w._history683.target,('task',T))
        w.append_delta('hidden generation');self.assertEqual(w._live_chat683.messages[-1]['content'],'hidden generation');w.output.append_chat_delta.assert_not_called()
        result=self.take_read();w.apply_history683(result);w.inspect_task_result.assert_called_once_with(w.client.api.task.return_value);self.assertTrue(w.busy);self.assertEqual(self.tab,1)
        w.finish_chat683({'answer':'finished A','complete':True,'history_saved':True,'finish_reason':'stop','request_id':'reqA','usage':{'total_tokens':10}})
        self.assertEqual(self.tab,1);self.assertEqual(w.task_id,T);w.render_conversation.assert_not_called();self.assertEqual(w._messages[-1]['content'],'finished A');self.assertEqual(w._chat_render_dirty683,A)
        w.return_chat();w.render_conversation.assert_called_once();self.assertEqual(w._messages[-1]['content'],'finished A')
    def test_rapid_switch_rejects_out_of_order_history_result_and_delta(self):
        w=self.w;w.client.api.history.return_value={'session_id':B,'messages':[{'role':'assistant','content':'existing B'}]}
        w.open_history('session',B);old=self.take_read();self.assertEqual(w._history683.target,('session',B))
        w.client.api.task.return_value={'task_id':T,'status':'succeeded'};w.open_history('task',T);new=self.take_read()
        w.apply_history683(old);w.render_history.assert_not_called();w.apply_history683(new);w.inspect_task_result.assert_called_once()
        w.append_delta(' while elsewhere');w.open_history('session',A);self.assertEqual(w.session_id,A);self.assertEqual(w._messages[-1]['content'],' while elsewhere');w.client.api.history.assert_called_once_with(B)
        w.append_delta(' and back');w.flush_chat_preview682();w.output.append_chat_delta.assert_called_with(' and back')
        self.assertEqual(w._messages[-1]['content'],' while elsewhere and back')
    def test_stream_finishes_while_viewing_other_session(self):
        w=self.w;w.client.api.history.return_value={'session_id':B,'messages':[{'role':'assistant','content':'B only'}]}
        w.open_history('session',B);w.apply_history683(self.take_read());self.assertEqual(w._messages[-1]['content'],'B only')
        w.append_delta('A only');self.assertEqual(w._messages[-1]['content'],'B only')
        w.finish_chat683({'answer':'A final','history_saved':True,'finish_reason':'stop','request_id':'reqA','complete':True,'usage':{}})
        self.assertEqual(w.session_id,B);self.assertEqual(w._messages[-1]['content'],'B only');w.render_conversation.assert_not_called();self.assertIsNone(w._lake611_feedback_request);self.assertEqual(w._feedback683[A],'reqA')
    def test_read_finishes_after_stream_keeps_view_and_send_state(self):
        w=self.w;w.client.api.history.return_value={'session_id':B,'messages':[{'role':'assistant','content':'B only'}]}
        w.open_history('session',B);r=self.take_read();w.finish_chat683({'answer':'A final','history_saved':True,'finish_reason':'stop','complete':True,'usage':{}})
        self.assertTrue(w._history683.pending);w.apply_history683(r);self.assertFalse(w._history683.pending);self.assertEqual(w._messages[-1]['content'],'B only');w.send.setEnabled.assert_called_with(True)
    def test_wrong_api_and_wrong_ticket_ignored(self):
        w=self.w;w.open_history('session',B);ticket=w._history683.generation
        w.apply_history683((ticket,'session',B,object(),{'session_id':B},None));w.render_history.assert_not_called();self.assertTrue(w._history683.pending)
        w.apply_history683((ticket-1,'session',B,w.client.api,{'session_id':B},None));w.render_history.assert_not_called()
