"""Managed Quick Tunnel lifecycle. LAN is independent and stays enabled."""
import os, pathlib, shutil, subprocess, threading, re, time

class Tunnel:
    def __init__(self,server,links,revoke):
        self.server,self.links,self.revoke=server,links,revoke
        self.lock=threading.RLock()
        self.enabled=False;self.status='Off';self.process=None;self.generation=0
    def executable(self):
        candidates=[os.getenv('ONCUE_CLOUDFLARED'),shutil.which('cloudflared')]
        for k in ('ProgramFiles','ProgramFiles(x86)'):
            if os.getenv(k):candidates.append(str(pathlib.Path(os.environ[k])/'cloudflared'/'cloudflared.exe'))
        local=pathlib.Path(os.getenv('LOCALAPPDATA',''))
        candidates.append(str(local/'Microsoft/WinGet/Links/cloudflared.exe'))
        candidates += [str(p) for p in (local/'Microsoft/WinGet/Packages').glob('Cloudflare.cloudflared_*/cloudflared.exe')]
        return next((x for x in candidates if x and pathlib.Path(x).is_file()),None)
    def start(self):
        with self.lock:
            if self.enabled:return
            if not self.executable():self.status='Cloudflared missing. Install it, then enable Anywhere.';return
            self.enabled=True;self.status='Connecting';self.generation+=1
            threading.Thread(target=self.run,args=(self.generation,),daemon=True).start()
    def clear(self):
        self.server.domain=None
        self.links[:]=[x for x in self.links if not x.get('internet')]
        self.revoke()
    def stop(self):
        with self.lock:
            self.enabled=False;self.generation+=1;self.status='Off';self.clear()
            if self.process:
                try:self.process.terminate()
                except OSError:pass
                self.process=None
    def run(self,generation):
        while True:
            with self.lock:
                if not self.enabled or self.generation!=generation:return
                exe=self.executable()
                if not exe:self.enabled=False;self.status='Cloudflared missing';return
                try:p=subprocess.Popen([exe,'tunnel','--url','http://127.0.0.1:'+str(self.server.server_port)],
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                except OSError:self.status='Tunnel unavailable';self.enabled=False;return
                self.process=p;self.status='Connecting'
            for line in p.stdout:
                found=re.search(r'https://([a-z0-9-]+\.trycloudflare\.com)\b',line)
                if found:
                    with self.lock:
                        if not self.enabled or self.generation!=generation:break
                        if self.server.domain!=found[1]:
                            self.clear();self.server.domain=found[1]
                            self.links.append(dict(address=found[0],internet=True))
                            self.status='Online'
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.terminate()
            with self.lock:
                if not self.enabled or self.generation!=generation:return
                self.clear();self.process=None;self.status='Reconnecting'
            for _ in range(3):
                time.sleep(1)
                with self.lock:
                    if not self.enabled or self.generation!=generation:return
