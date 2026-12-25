import os,sys,socket,threading,time,json,http.client,gzip,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["ONCUE_MEMORY_ONLY"]="1"
import oncue as a
import relay

class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.s=a.Server((a.LOCAL,0),a.Handler)
        threading.Thread(target=self.s.serve_forever,daemon=True).start()
        self.url="http://127.0.0.1:"+str(self.s.server_port)
        a.links[:]=[{"address":"http://192.168.1.12:8795","internet":False}]
    def tearDown(self):
        self.s.shutdown();self.s.server_close();a.links.clear()
    def req(self,path,d=None,headers=None):
        c=http.client.HTTPConnection(a.LOCAL,self.s.server_port,timeout=4)
        h={"X-OnCue":"1","Origin":self.url,"X-Host":a.HOST_TOKEN,"Content-Type":"application/json"}
        h.update(headers or {})
        c.request("GET" if d is None else "POST",path,None if d is None else json.dumps(d),h)
        r=c.getresponse();out=r.read();headers=dict(r.getheaders());c.close();return r.status,headers,out
    def test_occupied_port(self):
        with socket.socket() as blocker:
            blocker.bind((a.LOCAL,0));blocker.listen()
            port=blocker.getsockname()[1]
            listener=a.open_listener(port,a.LOCAL)
            try:
                self.assertNotEqual(listener.server_port,port)
                with socket.create_connection((a.LOCAL,port),timeout=1): pass
            finally: listener.server_close()
    def test_fast_qr_without_obs(self):
        with patch.object(a.obs,"call",side_effect=AssertionError("status must not wait for OBS")):
            t=time.monotonic();status,_,data=self.req("/pc/info",{})
            self.assertEqual(status,200);self.assertLess(time.monotonic()-t,1.0)
            result=json.loads(data);addr=a.links[0]["address"];qr=result["matrices"][addr]
            self.assertEqual(len(qr["matrix"]),41)
            _,_,data=self.req("/pc/info",{});self.assertEqual(json.loads(data)["matrices"][addr],qr)
            _,_,data=self.req("/pc/code",{});self.assertNotEqual(json.loads(data)["matrices"][addr]["token"],qr["token"])
            a.pair.expires=0
            _,_,data=self.req("/pc/info",{});self.assertGreater(json.loads(data)["seconds"],0)
    def test_static_compression_cache(self):
        status,headers,data=self.req("/app.js",headers={"Accept-Encoding":"gzip"})
        self.assertEqual(status,200);self.assertEqual(headers["Content-Encoding"],"gzip")
        self.assertIn(b"function sync",gzip.decompress(data))
        status,headers,data=self.req("/app.js",headers={"If-None-Match":headers["ETag"],"Accept-Encoding":"gzip"})
        self.assertEqual(status,304);self.assertEqual(data,b"")
    def test_mode_no_rebind(self):
        class FakeTunnel:
            enabled=False;status="Off"
            def start(self):self.enabled=True;self.status="Connecting"
            def stop(self):self.enabled=False;self.status="Off"
        a.tunnel=FakeTunnel()
        try:
            result=json.loads(self.req("/pc/mode",{"on":True})[2]);self.assertTrue(result["internetEnabled"])
            self.assertEqual(result["links"],a.links);self.assertEqual(result["matrices"][a.links[0]["address"]]["token"],a.pair.qr)
            result=json.loads(self.req("/pc/mode",{"on":False})[2]);self.assertFalse(result["internetEnabled"])
            self.assertEqual(result["links"],a.links)
            self.assertEqual(self.req("/pc/info",{})[0],200)
        finally:a.tunnel=None
if __name__=="__main__":unittest.main(verbosity=2)
