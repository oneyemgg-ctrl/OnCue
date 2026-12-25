"""OnCue - local companion server. Launch with Python 3.10 or newer."""
import base64, ctypes, gzip, hashlib, ipaddress, json, os, secrets, socket, sys, threading, time, webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from obs import OBS,Problem
from youtube import YouTube

HERE=Path(__file__).resolve().parent
PORT=int(os.environ.get('ONCUE_PORT','8787'))
LOCAL='127.0.0.1'
HOST_TOKEN=secrets.token_urlsafe(32)
LAN=[ipaddress.ip_network(x) for x in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')]
def allowed(address):
    ip=ipaddress.ip_address(address)
    return ip.is_loopback or any(ip in n for n in LAN)
def addresses():
    ips=set()
    try:
        ips.update(item[4][0] for item in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET))
    except OSError: pass
    if sys.platform=='win32' and not ips:
        import subprocess
        try:
            # Get local interface addresses only. No network configuration is changed.
            output=subprocess.check_output(['ipconfig.exe'],timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
            import re
            for line in output.splitlines():
                if b'IPv4' in line:
                    ips.update(m.decode() for m in re.findall(rb'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b',line))
        except Exception: pass
    return sorted((s for s in ips if allowed(s) and not ipaddress.ip_address(s).is_loopback),
                  key=lambda s:(not s.startswith('192.168.'),s))

def dpapi(value,read=False):
    from ctypes import wintypes as w
    class Blob(ctypes.Structure):
        _fields_=[('size',w.DWORD),('ptr',ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(value)).from_buffer_copy(value)
    src=Blob(len(value),buf); dst=Blob()
    f=ctypes.windll.crypt32.CryptUnprotectData if read else ctypes.windll.crypt32.CryptProtectData
    if not f(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)): raise ctypes.WinError()
    try: return ctypes.string_at(dst.ptr,dst.size)
    finally: ctypes.windll.kernel32.LocalFree(ctypes.cast(dst.ptr,ctypes.c_void_p))

class Vault:
    def __init__(self):
        self.data={}
        self.lock=threading.RLock()
        self.file=None
        if sys.platform=='win32' and 'LOCALAPPDATA' in os.environ and not os.environ.get('ONCUE_MEMORY_ONLY'):
            self.file=Path(os.environ['LOCALAPPDATA'])/'OnCue'/'settings.bin'
            if self.file.exists():
                try: self.data=json.loads(dpapi(self.file.read_bytes(),True))
                except Exception:
                    print('Saved settings unavailable. Running in memory only.')
                    self.file=None

    def save(self,**fields):
        with self.lock:
            self.data.update(fields)
            if not self.file: return
            try:
                self.file.parent.mkdir(parents=True,exist_ok=True)
                tmp=self.file.with_suffix('.tmp')
                tmp.write_bytes(dpapi(json.dumps(self.data).encode()))
                tmp.replace(self.file)
            except Exception:
                self.file=None
                print('Could not save Windows settings. Running in memory only.')

def hashid(token): return hashlib.sha256(token.encode()).hexdigest()

class Pairing:
    def __init__(self,vault):
        self.vault=vault
        self.lock=threading.RLock()
        self.sessions={k:v for k,v in vault.data.get('sessions',{}).items() if v>time.time()}
        self.fails=[]
        self.new()
    def new(self):
        with self.lock:
            self.pin=f'{secrets.randbelow(1000000):06d}'
            self.qr=secrets.token_urlsafe(24)
            self.expires=time.time()+300
    def check(self,key):
        with self.lock: return self.sessions.get(hashid(key),0)>time.time()
    def forget(self,key=None):
        with self.lock:
            if key: self.sessions.pop(hashid(key),None)
            else:
                self.sessions.clear()
                self.new()
            self.vault.save(sessions=self.sessions.copy())
    def issue(self,code):
        with self.lock:
            now=time.time()
            self.fails=[t for t in self.fails if now-t<60]
            if len(self.fails)>=6: raise Problem('Too many attempts. Wait one minute.')
            if now>self.expires: raise Problem('Code expired. Generate a new code on the PC.')
            if not code.isascii() or not (secrets.compare_digest(code,self.pin) or secrets.compare_digest(code,self.qr)):
                self.fails.append(now)
                raise Problem('Code did not match. Use the latest code on your PC.')
            key=secrets.token_urlsafe(32)
            self.sessions[hashid(key)]=now+2592000
            self.vault.save(sessions=self.sessions.copy())
            self.new()
            return key

vault=Vault()
pair=Pairing(vault)
class Memory:
    data={}
    def save(self,**kwargs): pass
remote=Pairing(Memory())
obs=OBS()
obs.port=vault.data.get('port',4455)
obs.password=vault.data.get('password') or None
yt=YouTube(vault,PORT)
links=[]
shutdown_event=threading.Event()
tunnel=None
lan_links=[]
obs_status=('', '')
qr_cache={}
def update_obs_status():
    global obs_status
    try: obs_status=(obs.call('GetVersion').get('obsVersion','connected') if obs.password else '', '')
    except Problem as e: obs_status=('',str(e))
def monitor_obs():
    while not shutdown_event.is_set():
        update_obs_status()
        shutdown_event.wait(2)
def refresh_lan():
    while not shutdown_event.is_set():
        try: lan_links[:]=[dict(address=f'http://{ip}:{PORT}',internet=False) for ip in addresses()]
        except Exception: pass
        shutdown_event.wait(2)
def current_links():
    return lan_links.copy()+links.copy() if getattr(main,'running',False) else links.copy()
def qr_for(address,auth):
    from qr_native import encode
    with auth.lock:
        if auth.expires<=time.time(): auth.new()
        token=auth.qr
        key=(address,token)
        matrix=qr_cache.get(key)
        if matrix is None:
            matrix=encode(address+'/#pair='+token)
            if len(qr_cache)>12: qr_cache.clear()
            qr_cache[key]=matrix
        return {'matrix':matrix,'token':token}
assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css','/host':'host.html','/host.js':'host.js','/qr.js':'qr.js','/icon.svg':'icon.svg','/brand.png':'brand.png','/symbol.png':'symbol.png'}
mime={'js':'text/javascript','css':'text/css','html':'text/html','svg':'image/svg+xml','png':'image/png'}

STATIC={}
def static_asset(name):
    if name not in STATIC:
        data=(HERE/'web'/name).read_bytes()
        packed=gzip.compress(data,compresslevel=5) if name.endswith(('.js','.css','.html','.svg')) else None
        STATIC[name]=(data,packed,'"'+hashlib.sha256(data).hexdigest()+'"')
    return STATIC[name]

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def server_bind(self):
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
    def get_request(self):
        sock,addr=super().get_request()
        sock.settimeout(15)
        return sock,addr
    def verify_request(self,sock,addr):
        return allowed(addr[0]) and allowed(sock.getsockname()[0])
    def handle_error(self,*args): pass

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def valid(self):
        self.internet=getattr(self.server,'internet',False)
        self.auth=remote if self.internet else pair
        if self.internet:
            self.pc=False
            self.host=self.server.domain
            return bool(self.host and self.headers.get('Host')==self.host)
        destination=self.connection.getsockname()[0]
        self.host=f'{destination}:{self.server.server_port}'
        self.pc=self.client_address[0]==LOCAL and destination==LOCAL
        return self.headers.get('Host')==self.host

    def reply(self,data,status=200,typ='application/json',cookie=None,etag=None,compressed=False,immutable=False):
        if isinstance(data,dict): data=json.dumps(data,allow_nan=False).encode()
        if isinstance(data,str): data=data.encode()
        self.send_response(status)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control',('max-age=86400, private' if immutable else 'no-cache, private') if etag else 'no-store')
        if etag: self.send_header('ETag',etag)
        if compressed: self.send_header('Content-Encoding','gzip')
        if etag: self.send_header('Vary','Accept-Encoding')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; img-src data: 'self'; style-src 'self' 'unsafe-inline'; form-action 'self'")
        if cookie is not None:
            self.send_header('Set-Cookie',f'oncue={cookie}; HttpOnly; Path=/; SameSite=Strict; Max-Age={2592000 if cookie else 0}'+('; Secure' if self.internet else ''))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.valid(): return self.reply({},403)
        u=urlsplit(self.path)
        if u.path=='/discover' and not self.internet: return self.reply({'app':'OnCue','port':PORT,'obsOnline':bool(obs_status[0])})
        if u.path in ('/host','/host.js','/qr.js','/oauth') and not self.pc: return self.reply({},403)
        if u.path=='/oauth':
            p=parse_qs(u.query)
            try:
                yt.callback(p.get('code',[''])[0],p.get('state',[''])[0])
                return self.reply('YouTube connected. Close this tab and return to OnCue.',200,'text/plain')
            except Problem as e: return self.reply(str(e),400,'text/plain')
            except Exception: return self.reply('Connection failed. Try signing in again.',400,'text/plain')
        if u.path not in assets: return self.reply({},404)
        name=assets[u.path]
        payload,packed,etag=static_asset(name)
        if self.headers.get('If-None-Match')==etag:
            return self.reply(b'',304,mime[name.split('.')[-1]],etag=etag)
        compressed=packed is not None and 'gzip' in self.headers.get('Accept-Encoding','').lower()
        return self.reply(packed if compressed else payload,200,mime[name.split('.')[-1]],etag=etag,compressed=compressed,immutable=u.query=='v=3.5.2' and name.endswith(('.css','.js','.png','.svg')))

    def do_POST(self):
        if not self.valid() or self.headers.get('Origin')!=('https://' if self.internet else 'http://')+self.host or self.headers.get('X-OnCue')!='1' or self.headers.get_content_type()!='application/json':
            return self.reply({'error':'Invalid origin.'},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=(2900000 if self.path in ('/api/thumbnail','/api/banner') else 60000): return self.reply({'error':'Invalid size.'},413)
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict): raise ValueError()
            if self.path.startswith('/pc/'):
                if not self.pc or not secrets.compare_digest(self.headers.get('X-Host',''),HOST_TOKEN): return self.reply({'error':'Open the original PC setup link.'},403)
                return self.reply(self.admin(d))
            if self.path=='/api/pair':
                if self.internet and len(str(d.get('code','')))!=32: raise Problem('Scan the Internet QR on your PC.')
                return self.reply({'ok':True},cookie=self.auth.issue(str(d.get('code',''))))
            jar=SimpleCookie(self.headers.get('Cookie',''))
            key=jar['oncue'].value if 'oncue' in jar else ''
            if not key or not self.auth.check(key): return self.reply({'error':'Pair this device on your PC.'},401)
            if self.path=='/api/logout':
                self.auth.forget(key)
                return self.reply({'ok':True},cookie='')
            return self.reply(self.phone(d))
        except Problem as e: return self.reply({'error':str(e)},400)
        except (ValueError,TypeError,KeyError,AttributeError): return self.reply({'error':'Check your entries. Use the latest app version.'},400)
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception: return self.reply({'error':'Request failed. Refresh before retrying.'},500)

    def admin(self,d):
        global obs_status
        if self.path=='/pc/connect':
            password=obs.password if d.get('reuse') is True else str(d.get('password',''))
            if not password: raise Problem('Enter your OBS WebSocket password.')
            obs.configure(int(d['port']),password)
            vault.save(port=obs.port,password=obs.password if d.get('remember') else '')
            update_obs_status()
        elif self.path=='/pc/clear':
            with obs.lock:
                obs.password=None
                obs.close()
                vault.save(password='')
                obs_status=('', '')
        elif self.path=='/pc/reset': pair.forget(); remote.forget()
        elif self.path=='/pc/code': pair.new(); remote.new()
        elif self.path=='/pc/google': return yt.login(d.get('client'))
        elif self.path=='/pc/signout': yt.logout()
        elif self.path=='/pc/allow': yt.allow_load=d.get('on') is True
        elif self.path=='/pc/mode':
            if tunnel is None: raise Problem('Internet mode is not available in this session.')
            if d.get('on') is True: tunnel.start()
            else: tunnel.stop()
            vault.save(anywhere=tunnel.enabled)
        elif self.path=='/pc/shutdown':
            shutdown_event.set()
            return {'ok':True}
        elif self.path=='/pc/qr':
            address=str(d.get('address',''))
            if address not in [x['address'] for x in current_links()]: raise Problem('Connection changed. Refresh.')
            auth=remote if address.startswith('https:') else pair
            return qr_for(address,auth)
        elif self.path!='/pc/info': raise Problem('Unknown request.')
        version,err=obs_status
        available=current_links()
        # Build only once per token/address and send the selected LAN or Internet QR with status.
        with pair.lock,remote.lock:
            for auth in (pair,remote):
                if auth.expires<=time.time(): auth.new()
            matrices={x['address']:qr_for(x['address'],remote if x['address'].startswith('https:') else pair) for x in available}
            return dict(port=obs.port,version=version,err=err,links=available,internetQR=remote.qr,internetTime=max(0,int(remote.expires-time.time())),code=pair.pin,qr=pair.qr,
                        seconds=max(0,int(pair.expires-time.time())),devices=sum(t>time.time() for t in remote.sessions.values())+sum(t>time.time() for t in pair.sessions.values()),
                        internetEnabled=bool(tunnel and tunnel.enabled),internetStatus=tunnel.status if tunnel else 'Off',youtube=yt.info(),persist=bool(vault.file),saved=bool(vault.data.get('password')),configured=bool(obs.password),matrices=matrices,servicePort=PORT)

    def phone(self,d):
        p=self.path
        if p=='/api/state':
            try: result=obs.snapshot(d.get('tab','live'),d.get('sourceScene'),'sourceScene' in d)
            except Problem as e: result={'online':False,'errorMessage':str(e)}
            return dict(result,youtube=yt.info())
        if p=='/api/action': return obs.action(d)
        if p=='/api/frame':
            scene=obs.call('GetSceneList')['currentProgramSceneName']
            return {'image':obs.call('GetSourceScreenshot',sourceName=scene,imageFormat='jpg',imageWidth=480,imageCompressionQuality=55)['imageData'],'scene':scene}
        if p=='/api/nativeBroadcast':
            from native_broadcast import open_dialog
            return open_dialog()
        if p in ('/api/nativeForm','/api/nativeApply','/api/nativeTab','/api/nativeCommit'):
            from native_broadcast import native_form
            return native_form({'/api/nativeForm':'form','/api/nativeApply':'apply','/api/nativeTab':'tab','/api/nativeCommit':'commit'}[p],d)
        if p=='/api/events': return yt.events()
        if p=='/api/create': return yt.create(d)
        if p=='/api/editEvent': return yt.create(d,edit=True)
        if p=='/api/load': return yt.load(d,obs)
        if p=='/api/startBroadcast': return yt.start(d,obs)
        if p=='/api/banner': return obs.banner(d)
        if p=='/api/thumbnail': return yt.thumbnail(d)
        if p=='/api/transition': return yt.transition(d)
        raise Problem('Unsupported request.')

def open_listener(preferred,host):
    candidates=[preferred]+[p for p in range(8787,8808) if p!=preferred]+[0]
    for port in candidates:
        try: return Server((host,port),Handler)
        except OSError: continue
    raise OSError('No local listener available. Check Windows network settings.')

def discovery():
    # Local UDP discovery only, independent of the HTTP listener. No pairing credentials.
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.bind(('0.0.0.0',8788));sock.settimeout(.5)
        while not shutdown_event.is_set():
            try: data,addr=sock.recvfrom(128)
            except socket.timeout: continue
            if data!=b'ONCUE_DISCOVER_V1' or not allowed(addr[0]) or addr[0]=='127.0.0.1': continue
            payload=json.dumps({'app':'OnCue','port':PORT,'obsOnline':bool(obs_status[0])}).encode()
            if len(payload)<128: sock.sendto(payload,addr)
    except OSError: pass
    finally: sock.close()

def main():
    global tunnel,PORT
    test=bool(os.getenv('ONCUE_DESKTOP_TEST'))
    # One listener survives network changes; Windows exclusive bind prevents stealing any occupied port.
    preferred=PORT if test else int(vault.data.get('service_port',PORT))
    if not 1<=preferred<=65535: preferred=8787
    listener=open_listener(preferred,LOCAL if test else '0.0.0.0')
    PORT=listener.server_port
    yt.redirect=f'http://127.0.0.1:{PORT}/oauth'
    if not test: vault.save(service_port=PORT)
    main.running=True
    import relay
    edge=Server((LOCAL,0),Handler)
    edge.internet=True
    edge.domain=None
    servers=[listener,edge]
    tunnel=relay.Tunnel(edge,links,remote.forget)
    for server in servers: threading.Thread(target=server.serve_forever,daemon=True).start()
    if not test:
        threading.Thread(target=refresh_lan,daemon=True).start()
        threading.Thread(target=discovery,daemon=True).start()
    threading.Thread(target=monitor_obs,daemon=True).start()
    if not test and (os.getenv('ONCUE_INTERNET')=='1' or vault.data.get('anywhere')): tunnel.start()
    url=f'http://{LOCAL}:{PORT}/host#'+HOST_TOKEN
    print(url,flush=True)
    if '--no-browser' not in sys.argv: webbrowser.open(url)
    try: shutdown_event.wait()
    except KeyboardInterrupt: pass
    finally:
        tunnel.stop()
        for server in servers: server.shutdown();server.server_close()
        obs.close()
if __name__=='__main__': main()