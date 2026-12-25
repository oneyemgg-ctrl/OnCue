from pathlib import Path
import os, subprocess, hashlib, zipfile, re, sys
root=Path(__file__).resolve().parent
app=root/'app'; installer=root/'installer'
csc=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if not csc.exists():
    csc=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root/'OnCue-4.3-Setup.exe'
def compile(args):
    subprocess.run([str(csc),'/nologo','/target:winexe','/platform:anycpu',*map(str,args)], check=True)
icon=app/'branding/OnCue.ico'
compile(['/out:'+str(app/'OnCue.exe'),'/win32icon:'+str(icon),'/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll','/reference:System.Web.Extensions.dll',app/'Desktop.cs'])
wpf=csc.parent/'WPF'
subprocess.run([str(csc),'/nologo','/target:exe','/platform:anycpu','/out:'+str(app/'BroadcastBridge.exe'),'/reference:Accessibility.dll','/reference:System.Web.Extensions.dll',*('/reference:'+str(wpf/x) for x in ('UIAutomationClient.dll','UIAutomationTypes.dll','WindowsBase.dll')),str(app/'BroadcastBridge.cs')],check=True)
payload=installer/'payload.zip'
with zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(app.rglob('*')):
        rel=p.relative_to(app)
        if p.is_file() and not any(s in rel.parts for s in ('android-source','__pycache__')) and p.suffix not in ('.cs','.pyc','.cmd') and p.name!='qr-check.js':
            z.write(p,rel.as_posix())
script=installer/'install.ps1'
s=script.read_text(encoding='utf-8-sig')
s,n=re.subn(r"if \(\$actualHash -ne '[A-F0-9]{64}'", "if ($actualHash -ne '"+hashlib.sha256(payload.read_bytes()).hexdigest().upper()+"'",s)
if n!=1: raise RuntimeError('Expected exactly one package checksum')
script.write_text(s,encoding='utf-8')
compile(['/out:'+str(out),'/win32icon:'+str(icon),'/resource:'+str(payload)+',OnCue.Payload','/resource:'+str(script)+',OnCue.Install','/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll',installer/'Setup.cs'])
print(out)
