import os,sys,threading,http.client,json,re
os.environ['ONCUE_MEMORY_ONLY']='1'
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'app'))
import oncue as a
s=a.Server((a.LOCAL,0),a.Handler)
t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
def post(path,data,cookie=''):
    c=http.client.HTTPConnection(a.LOCAL,s.server_port,timeout=5)
    c.request('POST',path,json.dumps(data),{'Origin':f'http://{a.LOCAL}:{s.server_port}','X-OnCue':'1','Content-Type':'application/json','Cookie':cookie})
    r=c.getresponse();out=(r.status,r.getheader('Set-Cookie') or '');r.read();c.close();return out
try:
    assert post('/api/state',{})[0]==401
    token=a.pair.qr;status,cookie=post('/api/pair',{'code':token})
    assert status==200 and re.fullmatch(r'oncue=[A-Za-z0-9_-]{43};[^\r\n]*',cookie)
    session=cookie.split(';')[0];assert post('/api/state',{},session)[0]==200
    assert post('/api/pair',{'code':token})[0]==400
    assert post('/api/pair',{'code':a.pair.pin})[0]==200
    assert post('/api/state',{},session)[0]==200
    print('PASS: actual local QR and PIN HTTP handshake, valid cookie, one-use QR and saved session')
finally:s.shutdown();s.server_close()

