import sys,threading,http.client,json
sys.path.insert(0,'.')
import oncue as a
s=a.Server((a.LOCAL,0),a.Handler)
s.internet=True
s.domain='test.trycloudflare.com'
threading.Thread(target=s.serve_forever,daemon=True).start()
def call(path,code=None,cookie='',host=s.domain):
 c=http.client.HTTPConnection(a.LOCAL,s.server_port)
 c.request('GET' if code is None else 'POST',path,json.dumps(dict(code=code)),{'Host':host,'Origin':'https://'+host,'X-OnCue':'1','Content-Type':'application/json','Cookie':cookie})
 r=c.getresponse()
 print(path,r.status,r.read()[:65])
 return r
assert call('/host').status==403
assert call('/',host='bad').status==403
assert call('/').status==200
assert call('/api/pair',a.remote.pin).status==400
assert call('/api/pair',a.pair.qr).status==400
qr=a.remote.qr
r=call('/api/pair',qr)
assert r.status==200
cookie=r.getheader('Set-Cookie')
assert 'Secure' in cookie
assert call('/api/pair',qr).status==400
assert call('/api/state','',cookie.split(';')[0]).status==200
a.remote.forget()
assert call('/api/state','',cookie.split(';')[0]).status==401
s.shutdown()
