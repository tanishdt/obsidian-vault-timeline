"""Acquire a fixed officially released build at build time, not runtime."""
import bz2,hashlib,io,os,pathlib,platform,urllib.request,zipfile
ROOT=pathlib.Path(__file__).resolve().parent.parent
VERSION='0.18.1'
if platform.machine().lower() not in ('x86_64','amd64'):raise SystemExit('x86-64 only in preview')
if os.name=='nt':
 name='restic_0.18.1_windows_amd64.zip';target='restic.exe'
 archive_sha='0c1a713440578cb400d2e76208feb24f1b339426b075a21f73b6b2132692515d';binary_sha='034b7bf67a23049d30d58ddf4fb318239726cc74728b80bff876de824f2fc786'
else:
 name='restic_0.18.1_linux_amd64.bz2';target='restic'
 archive_sha='680838f19d67151adba227e1570cdd8af12c19cf1735783ed1ba928bc41f363d';binary_sha='01143daba61a1dc8afb0cb3d03ba83e6b118f55b6b146b27473a09efc3df13d6'
def digest(data):return hashlib.sha256(data).hexdigest()
out=ROOT/'bin'/target;out.parent.mkdir(exist_ok=True)
if out.exists():
 if digest(out.read_bytes())!=binary_sha:raise SystemExit('Existing engine checksum mismatch; refusing overwrite')
 print('Pinned engine already verified');raise SystemExit(0)
url='https://github.com/restic/restic/releases/download/v'+VERSION+'/'+name
with urllib.request.urlopen(url,timeout=90) as response:data=response.read(64*1024*1024)
if digest(data)!=archive_sha:raise SystemExit('Archive SHA-256 mismatch')
binary=zipfile.ZipFile(io.BytesIO(data)).read('restic_0.18.1_windows_amd64.exe') if os.name=='nt' else bz2.decompress(data)
if digest(binary)!=binary_sha:raise SystemExit('Binary SHA-256 mismatch')
with out.open('xb') as f:f.write(binary)
if os.name!='nt':out.chmod(0o755)
print('Verified pinned engine:',target)
