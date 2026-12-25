from pathlib import Path
import subprocess,sys,os,zipfile, argparse, tempfile, shutil
p=argparse.ArgumentParser()
p.add_argument('--java-home',required=True,type=Path)
p.add_argument('--build-tools',required=True,type=Path)
p.add_argument('--d8-jar',type=Path,help='Optional newer R8/D8 jar for modern JDK compatibility.')
p.add_argument('--android-jar',required=True,type=Path)
p.add_argument('--zxing',required=True,type=Path)
p.add_argument('--key',required=True,type=Path,help='Private PKCS#8 key (keep outside the published source).')
p.add_argument('--cert',required=True,type=Path,help='Existing signing certificate.')
p.add_argument('--out',required=True,type=Path)
a=p.parse_args()
src=Path(__file__).resolve().parent
java=a.java_home/'bin/java.exe'; javac=a.java_home/'bin/javac.exe'; jar=a.java_home/'bin/jar.exe'
bt=a.build_tools; android=a.android_jar; zxing=a.zxing
out=a.out.resolve(); out.parent.mkdir(parents=True,exist_ok=True)
def run(*args):
    subprocess.run([str(x) for x in args],check=True,cwd=src)
with tempfile.TemporaryDirectory(prefix='oncue34-android-') as td:
    t=Path(td); classes=t/'classes'; classes.mkdir(); dex=t/'dex'; dex.mkdir()
    run(bt/'aapt.exe','package','-f','-m','-J',t,'-S',src/'res','-A',src/'assets','-M',src/'AndroidManifest.xml','-I',android)
    run(javac,'-source','8','-target','8','-classpath',f'{android};{zxing}','-d',classes,src/'Main.java',t/'in/oneyem/oncue/R.java')
    run(jar,'cf',t/'main.jar','-C',classes,'.')
    run(java,'-cp',(a.d8_jar or bt/'lib/d8.jar'),'com.android.tools.r8.D8','--release','--min-api','26','--lib',android,'--output',dex,t/'main.jar',zxing)
    raw=t/'raw.apk'
    run(bt/'aapt.exe','package','-f','-S',src/'res','-A',src/'assets','-M',src/'AndroidManifest.xml','-I',android,'-F',raw)
    with zipfile.ZipFile(raw,'a',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(dex.glob('classes*.dex')): z.write(f,f.name)
        z.write(src/'LICENSE','LICENSE')
    aligned=t/'aligned.apk'
    run(bt/'zipalign.exe','-f','4',raw,aligned)
    run(java,'-jar',bt/'lib/apksigner.jar','sign','--key',a.key,'--cert',a.cert,'--out',out,aligned)
    run(java,'-jar',bt/'lib/apksigner.jar','verify','--verbose','--print-certs',out)
    run(bt/'zipalign.exe','-c','-v','4',out)
    run(bt/'aapt.exe','dump','badging',out)
print('Completed genuine source compilation:',out)

