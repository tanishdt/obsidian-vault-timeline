"""One serialized agent; authenticated local IPC, no HTTP service."""
from __future__ import annotations
import ctypes, json, os, pathlib, secrets, sys, threading, time, queue, subprocess
from multiprocessing.connection import Listener, Client
from .core import Service,VaultError,now
P=pathlib.Path
MAX_MESSAGE=4*1024*1024

def default_root():
    return P(os.environ['LOCALAPPDATA'])/'VaultHistory'/'state' if os.name=='nt' else P(os.environ.get('XDG_DATA_HOME',P.home()/'.local/share'))/'vault-history'
def engine_path():
    base=P(getattr(sys,'_MEIPASS',P(__file__).resolve().parent.parent))
    return base/'bin'/('restic.exe' if os.name=='nt' else 'restic')
def address(root):
    import hashlib
    suffix=hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:24]
    return (r'\\.\pipe\VaultHistory-'+suffix,'AF_PIPE') if os.name=='nt' else (str(root/'agent.sock'),'AF_UNIX')
def key(root):
    path=root/'agent.key'
    if not path.exists():
        try:
            with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:f.write(secrets.token_bytes(32))
        except FileExistsError:pass
    if os.name!='nt' and path.stat().st_mode&0o077:raise VaultError('Agent key permissions are too broad.')
    return path.read_bytes()
class SingleInstance:
    def __init__(self,root):self.file=open(root/'agent.lock','a+b')
    def __enter__(self):
        try:
            if os.name=='nt':
                import msvcrt
                self.file.seek(0);self.file.write(b'0');self.file.flush();self.file.seek(0);msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.file.close();raise VaultError('Agent already running.')
        return self
    def __exit__(self,*args):self.file.close()

def dpapi(data,protect):
    if os.name!='nt':raise VaultError('Unattended credential storage is not available on this Linux prototype.')
    from ctypes import wintypes
    class Blob(ctypes.Structure):_fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    inp=Blob(len(data),buf);out=Blob()
    crypt=ctypes.windll.crypt32
    fn=crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)):raise VaultError('Windows secure credential operation failed.')
    try:return ctypes.string_at(out.pbData,out.cbData)
    finally:
        free=ctypes.windll.kernel32.LocalFree
        free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
        free(ctypes.cast(out.pbData,ctypes.c_void_p))
def save_password(root,pw):
    encrypted=dpapi(pw.encode(),True);tmp=root/'credential.tmp';tmp.write_bytes(encrypted);os.replace(tmp,root/'credential.dpapi')
def load_password(root):
    p=root/'credential.dpapi'
    if not p.exists():return None
    try:return dpapi(p.read_bytes(),False).decode()
    except Exception:return None

class Schedule:
    def __init__(self,mono=time.monotonic,wall=now):
        self.mono=mono;self.wall=wall;self.last_start=None;self.last_wall=None;self.due=0;self.overruns=0;self.failures=0;self.last_tick_mono=self.mono();self.last_tick_wall=self.wall();self.clock_anomaly=False
    def observe(self):
        m,w=self.mono(),self.wall();delta=(w-self.last_tick_wall)-(m-self.last_tick_mono)
        if abs(delta)>60:self.clock_anomaly=True;self.due=min(self.due,m)
        self.last_tick_mono=m;self.last_tick_wall=w
    def start(self,interval):
        self.last_start=self.mono();self.last_wall=self.wall();self.due=self.last_start+interval*60
    def finish(self,success,interval):
        t=self.mono()
        if success:
            self.failures=0
            if t>=self.due:self.overruns+=1;self.due=t+15
            else:self.overruns=0
        else:
            self.failures+=1;self.due=t+[30,120,300,900][min(self.failures-1,3)]
    def change(self,interval):
        self.due=max(self.mono(),(self.last_start if self.last_start is not None else self.mono())+interval*60)
    def ready(self):return self.mono()>=self.due
    def timestamp(self):return self.wall()+max(0,self.due-self.mono())

class Agent:
    def __init__(self,root,exe):
        self.root=P(root);self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.service=Service(self.root,exe,load_password(self.root));self.schedule=Schedule();self.stop=False
    def call(self,method,payload):
        s=self.service; p=payload
        if method=='unlock':
            password=p.get('password')
            if not isinstance(password,str) or not password:raise VaultError('Enter repository password.')
            old=s.password;s.password=password
            try:
                if s.config():s.engine()
                if p.get('remember'):save_password(self.root,password)
            except Exception:s.password=old;raise
            return True
        if method=='status':
            r=s.status();r.update(locked=not bool(s.password),next_due=self.schedule.timestamp(),overruns=self.schedule.overruns);return r
        if method=='inspect':return s.inspect(p['source'])
        if method=='enroll':
            self.schedule.start(p['interval'])
            try:r=s.enroll(p['source'],p['repo'],p['interval']);self.schedule.finish(r['state']=='complete',p['interval']);return r
            except Exception:self.schedule.finish(False,p['interval']);raise
        if method=='open_existing':return s.open_existing(p['repo'])
        if method=='check':return self.backup()
        if method=='startup':
            if os.name!='nt':raise VaultError('Automatic Windows login startup is only available on Windows.')
            import winreg
            if not getattr(sys,'frozen',False):raise VaultError('Login startup requires the packaged Windows application.')
            enabled=bool(p['enabled'])
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run',0,winreg.KEY_SET_VALUE) as k:
                if enabled:
                    if not (self.root/'credential.dpapi').exists():raise VaultError('Save the repository password securely first.')
                    cmd=subprocess.list2cmdline([sys.executable,'--agent','--profile',str(self.root),'--engine',str(self.service.exe)])
                    winreg.SetValueEx(k,'VaultHistory',0,winreg.REG_SZ,cmd)
                else:
                    try:winreg.DeleteValue(k,'VaultHistory')
                    except FileNotFoundError:pass
            return True
        if method=='pause':s.pause(p.get('minutes'));return True
        if method=='resume':s.resume();self.schedule.due=0;return True
        if method=='interval':s.set_interval(p['minutes']);self.schedule.change(p['minutes']);return True
        if method=='snapshots':return s.list_snapshots(p.get('offset',0),p.get('limit',50))
        if method=='tree':return s.tree(p['id'])
        if method=='changes':return s.changes(p['id'])
        if method=='history':return s.history(p['path'])
        if method=='preview':return s.preview(p['id'],p['path'])
        if method=='export':return s.export(p['id'],p['parent'],p.get('selection'))
        if method=='verify':return s.verify(p.get('full',False))
        if method=='retention_preview':return s.retention_preview(p['days'])
        if method=='retention_apply':s.apply_retention(p['plan_id']);return True
        if method=='forever':s.forever();return True
        if method=='quit':self.stop=True;return True
        raise VaultError('Unknown operation.')
    def backup(self):
        s=self.service;p=s.policy()
        self.schedule.start(p['interval']);success=False
        try:
            r=s.check();success=r['state'] in ('complete','unchanged')
            if success:
                if now()-s.cat.get('last_verify',0)>7*86400:s.verify()
                if not self.schedule.clock_anomaly and now()-s.cat.get('last_expiry_check',0)>86400:
                    s.expiry();s.cat.set('last_expiry_check',now());s.cat.save()
            return r
        finally:self.schedule.finish(success,p['interval'])
    def tick(self):
        self.schedule.observe();s=self.service;p=s.policy();v=s.config()
        if not v or not v['source'] or not s.password:return
        if p.get('paused'):
            if p.get('pause_until') and now()>=p['pause_until']:s.resume()
            else:return
        if self.schedule.ready():
            try:self.backup()
            except Exception:pass
    def serve(self):
        a,family=address(self.root)
        with SingleInstance(self.root):
            if family=='AF_UNIX' and P(a).exists():P(a).unlink()
            old_umask=os.umask(0o077)
            listener=Listener(a,family=family,authkey=key(self.root))
            os.umask(old_umask)
            incoming=queue.Queue(maxsize=32)
            def accept():
                while not self.stop:
                    try:
                        conn=listener.accept()
                        if not conn.poll(5):conn.close();continue
                        raw=conn.recv_bytes(MAX_MESSAGE)
                        try:incoming.put_nowait((conn,raw))
                        except queue.Full:conn.close()
                    except (OSError,EOFError):break
                    except Exception:continue
            threading.Thread(target=accept,daemon=True).start()
            try:
                while not self.stop:
                    try:conn,raw=incoming.get(timeout=0.5)
                    except queue.Empty:self.tick();continue
                    try:
                        req=json.loads(raw)
                        if req.get('protocol')!=1:raise VaultError('Protocol mismatch.')
                        result=self.call(req['method'],req.get('payload',{}))
                        response={'ok':True,'result':result}
                    except Exception as e:response={'ok':False,'error':str(e)}
                    try:
                        data=json.dumps(response,ensure_ascii=False).encode()
                        if len(data)>MAX_MESSAGE:data=json.dumps({'ok':False,'error':'Response too large. Select a smaller result.'}).encode()
                        conn.send_bytes(data)
                    except (OSError,EOFError):pass
                    finally:conn.close()
                    self.tick()
            finally:listener.close();self.service.cat.close()

def rpc(root,method,**payload):
    a,family=address(root)
    with Client(a,family=family,authkey=key(root)) as c:
        raw=json.dumps({'protocol':1,'method':method,'payload':payload},ensure_ascii=False).encode()
        if len(raw)>MAX_MESSAGE:raise VaultError('Request too large.')
        c.send_bytes(raw);response=json.loads(c.recv_bytes(MAX_MESSAGE))
    if not response['ok']:raise VaultError(response['error'])
    return response['result']
