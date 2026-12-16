import unittest
import httpx
from tongyu_desktop.connection import ConnectionSettings,Tunnel,BRAIN_ORIGIN,ConnectionErrorSafe
from tongyu_desktop.api import BrainAPI,BrainError
from tongyu_desktop.settings import secret_scope
class DirectBrain690(unittest.TestCase):
    def test_fixed_vpn_origin_health_and_ws(self):
        s=ConnectionSettings(mode='https',brain_url=BRAIN_ORIGIN)
        s.validate();t=Tunnel(s);self.assertEqual(t.open(),BRAIN_ORIGIN);t.close()
        def mock(req):
            self.assertEqual(str(req.url),BRAIN_ORIGIN+'/api/health')
            return httpx.Response(200,json={'service':'Tongyu Brain','platform_version':'0.6.0-rc6.9.0','status':'online','model':'qwen4-max','authentication':'account_password'})
        a=BrainAPI(BRAIN_ORIGIN,httpx.MockTransport(mock));self.addCleanup(a.close)
        self.assertEqual(a.health()['platform_version'],'0.6.0-rc6.9.0')
        self.assertEqual(a.websocket_origin,'ws://192.168.100.202:18760')
    def test_not_arbitrary_http_and_old_tokens_are_not_reused(self):
        for url in ('http://192.168.100.203:18760','http://192.168.100.202:18761','http://192.168.100.202:18760/extra','http://abc@192.168.100.202:18760'):
            with self.assertRaises(BrainError):BrainAPI(url)
            with self.assertRaises(ConnectionErrorSafe):ConnectionSettings(mode='https',brain_url=url).validate()
        self.assertNotEqual(secret_scope(ConnectionSettings(mode='https',brain_url='https://old.example.test'),'owner'),secret_scope(ConnectionSettings(mode='https',brain_url=BRAIN_ORIGIN),'owner'))
