import sys, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import native_broadcast as n
from obs import Problem
class NativeBroadcastTests(unittest.TestCase):
    def test_confirmed_dialog(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='ONCUE_OPEN_OK')) as run:
            self.assertIn('is open',n.open_dialog()['message'])
            self.assertIn('BroadcastBridge.exe',str(run.call_args.args[0]))
            self.assertNotIn('powershell',str(run.call_args.args[0]))
    def test_already_open(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='ONCUE_ALREADY_OPEN')):
            self.assertIn('no separate event',n.open_dialog()['message'])
    def test_button_missing(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=4,stdout='OBS_BROADCAST_BUTTON_NOT_FOUND')):
            with self.assertRaisesRegex(Problem,'Controls dock'): n.open_dialog()
    def test_never_confirms_unverified_success(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='')):
            with self.assertRaises(Problem): n.open_dialog()
    def test_timeout_releases_guard(self):
        with patch.object(n.subprocess,'run',side_effect=subprocess.TimeoutExpired('bridge',17)):
            with self.assertRaises(Problem): n.open_dialog()
        self.assertFalse(n._guard.locked())
    def test_native_form_readback(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"open":true,"fields":{"title":"test"},"editable":{"title":true}}')) as run:
            self.assertEqual(n.native_form('form',{})['fields']['title'],'test')
            self.assertIn('--form',run.call_args.args[0])
    def test_native_form_apply(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"open":true,"errors":{"title":"not confirmed"}}')) as run:
            self.assertIn('title',n.native_form('apply',{'title':'test'})['errors'])
            self.assertIn('--apply',run.call_args.args[0])
    def test_invalid_action_rejected(self):
        with patch.object(n.subprocess,'run') as run:
            for command,data in [('commit',{'action':'start'}),('apply',{'evil':'x'}),('tab',{'tab':'other'})]:
                with self.assertRaises(Problem):n.native_form(command,data)
            run.assert_not_called()
    def test_failed_request(self):
        with patch.object(n.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"error":"Native action unavailable"}')):
            with self.assertRaisesRegex(Problem,'Native action unavailable'):n.native_form('form',{})
if __name__=='__main__': unittest.main(verbosity=2)
