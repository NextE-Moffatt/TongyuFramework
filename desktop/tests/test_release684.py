import unittest
from types import SimpleNamespace as NS, MethodType
from unittest.mock import Mock
from test_history_516 import methods
from tongyu_desktop.task_presentation660 import display_result

class Release684(unittest.TestCase):
    def test_toggle_without_workspace_or_picker(self):
        funcs=methods('project_ui.py','ProjectUI',{'enable_joint609','toggle_joint609','set_joint609','joint_requested609'}, {})
        button=Mock();button.isChecked.return_value=True
        owner=NS(statusBar=Mock(),workspace=NS(attach_files609=Mock(side_effect=AssertionError('picker forbidden'))))
        ui=NS(owner=owner,joint_button609=button)
        for k in ('enable_joint609','toggle_joint609','set_joint609','joint_requested609'):setattr(ui,k,MethodType(funcs[k],ui))
        ui.toggle_joint609(True);button.setChecked.assert_called_once_with(True);owner.workspace.attach_files609.assert_not_called()
    def test_legacy_report_keeps_content_without_pending_title(self):
        s=display_result({'status':'incomplete','result':'old report','steps':[{'id':'report','status':'succeeded','result':'old report'}]})
        self.assertIn('old report',s)
