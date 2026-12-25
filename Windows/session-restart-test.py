import os,tempfile,sys
from pathlib import Path
os.environ['ONCUE_MEMORY_ONLY']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent/'app'))
import oncue
with tempfile.TemporaryDirectory(prefix='oncue-reconnect-') as d:
 os.environ['LOCALAPPDATA']=d;os.environ.pop('ONCUE_MEMORY_ONLY',None)
 v=oncue.Vault();p=oncue.Pairing(v);key=p.issue(p.qr)
 assert v.file and v.file.is_file(),'DPAPI settings unavailable'
 p2=oncue.Pairing(oncue.Vault());assert p2.check(key),'saved session lost after restart'
 p2.forget(key);assert not oncue.Pairing(oncue.Vault()).check(key)
 print('PASS: Local session survives recreated encrypted vault; revocation persists')
