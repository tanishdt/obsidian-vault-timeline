from __future__ import annotations
import contextlib, datetime as dt, hashlib, json, os, pathlib, re, shutil, sqlite3, stat, subprocess, tempfile, time, uuid
from dataclasses import dataclass

VERSION='0.18.1'
ENGINE_SHA={'posix':'01143daba61a1dc8afb0cb3d03ba83e6b118f55b6b146b27473a09efc3df13d6','nt':'034b7bf67a23049d30d58ddf4fb318239726cc74728b80bff876de824f2fc786'}
ID=re.compile(r'^[0-9a-f]{64}$')
P=pathlib.Path
class VaultError(Exception): pass

def now(): return time.time()
def iso(t): return dt.datetime.fromtimestamp(t,dt.timezone.utc).isoformat()
def parse_time(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def valid_id(s):
    if not isinstance(s,str) or not ID.fullmatch(s): raise VaultError('Expected full snapshot identifier.')
    return s
def safe_path(path):
    p=P(path).expanduser().absolute()
    if os.name=='nt' and str(p).startswith('\\\\'):raise VaultError('Network shares are not supported.')
    if not p.exists() or not p.is_dir(): raise VaultError('Directory unavailable: '+str(p))
    for x in [p,*p.parents]:
        st=x.lstat()
        if x.is_symlink() or getattr(st,'st_file_attributes',0)&0x400:
            raise VaultError('Symbolic links and reparse points are unsupported: '+str(x))
    return p.resolve(strict=True)
def same_or_nested(a,b):
    a,b=map(lambda p:os.path.normcase(str(p)),(a,b))
    try: return os.path.commonpath([a,b]) in (a,b)
    except ValueError:return False
def separate(*paths):
    for i,a in enumerate(paths):
        for b in paths[i+1:]:
            if same_or_nested(a,b): raise VaultError('Folders must not overlap: '+str(a)+' and '+str(b))
def identity(p):
    s=p.stat()
    if not s.st_ino: raise VaultError('Filesystem cannot establish directory identity.')
    return [s.st_dev,s.st_ino]
def check_identity(p,i):
    if identity(safe_path(p))!=i: raise VaultError('Directory identity changed: '+str(p))
def relative(s):
    if not isinstance(s,str) or not s or '\\' in s or s.startswith('/') or '\x00' in s: raise VaultError('Unsafe relative path.')
    parts=s.split('/')
    for part in parts:
        if part in ('','.','..') or len(part)>255 or any(c in part for c in '<>:"|?*') or part[-1] in ' .':
            raise VaultError('Unsupported path component: '+part)
        if re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])',part.split('.')[0]): raise VaultError('Reserved name: '+part)
    return pathlib.PurePosixPath(*parts)
def hash_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while chunk:=f.read(1024*1024): h.update(chunk)
    return h.hexdigest()
def safe_stat(p):
    s=p.lstat(); a=getattr(s,'st_file_attributes',0)
    if stat.S_ISLNK(s.st_mode) or a & (0x400|0x1000|0x40000|0x400000): raise VaultError('Link/offline placeholder: '+str(p))
    if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)): raise VaultError('Unsupported file type: '+str(p))
    return s
def stable(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode)
def scan(root):
    """Hash every ordinary file. No path exclusions and no source writes."""
    root=safe_path(root); out={}; folded=set()
    def walk(parent):
        before=safe_stat(parent)
        for p in sorted(parent.iterdir(),key=lambda x:x.name):
            rel=p.relative_to(root).as_posix(); relative(rel)
            if rel.casefold() in folded: raise VaultError('Case-insensitive collision: '+rel)
            folded.add(rel.casefold()); s=safe_stat(p)
            if stat.S_ISDIR(s.st_mode):
                out[rel]={'type':'dir','size':0,'mtime':s.st_mtime_ns,'mode':stat.S_IMODE(s.st_mode)}
                walk(p)
            else:
                digest=hash_file(p)
                if stable(s)!=stable(safe_stat(p)): raise VaultError('File changed while reading: '+rel)
                out[rel]={'type':'file','size':s.st_size,'mtime':s.st_mtime_ns,'mode':stat.S_IMODE(s.st_mode),'sha256':digest}
        if stable(before)!=stable(safe_stat(parent)): raise VaultError('Directory changed while reading: '+str(parent))
    walk(root);return out
def canonical(m):return hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def compare_manifests(old,new):
    rows=[]
    for p in sorted(set(old)|set(new)):
        a,b=old.get(p),new.get(p)
        if a==b:continue
        kind='added' if a is None else 'removed' if b is None else 'modified' if a.get('sha256')!=b.get('sha256') or a['type']!=b['type'] else 'metadata'
        rows.append({'path':p,'kind':kind})
    return rows

class Engine:
    def __init__(self,exe,repo,password,cache):
        self.exe=P(exe).resolve(strict=True); self.repo=P(repo); self.password=password; self.cache=P(cache); self.cache.mkdir(parents=True,exist_ok=True)
        if not password:raise VaultError('Repository is locked.')
        if hash_file(self.exe)!=ENGINE_SHA.get(os.name):raise VaultError('Backup engine checksum mismatch or unsupported platform.')
        version=subprocess.run([str(self.exe),'version'],capture_output=True,text=True,check=True).stdout
        if not version.startswith('restic '+VERSION+' '): raise VaultError('Unsupported restic version.')
    def run(self,args,cwd=None,allow=(),progress=None):
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('RESTIC_','AWS_','AZURE_','B2_','GOOGLE_')) and k.upper() not in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY')}
        env['RESTIC_PASSWORD']=self.password
        cmd=[str(self.exe),'-r',str(self.repo),'--cache-dir',str(self.cache),*args]
        # Output streams drained concurrently by communicate. No passwords in argv.
        r=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode not in (0,*allow):
            raise VaultError('Backup engine failed (exit '+str(r.returncode)+'). Check repository availability, password, permissions and space.')
        return r
    def config(self):
        d=json.loads(self.run(['cat','config']).stdout);return valid_id(d['id'])
    def snapshots(self):return json.loads(self.run(['snapshots','--json']).stdout)
    def tree(self,sid):
        rows={}
        for line in self.run(['ls','--json',valid_id(sid)]).stdout.splitlines():
            d=json.loads(line)
            if d.get('message_type')!='node':continue
            p=relative(d['path'].removeprefix('/')).as_posix()
            if d['type'] not in ('file','dir') or p in rows:raise VaultError('Unsupported snapshot entry: '+p)
            rows[p]={'type':d['type'],'size':int(d.get('size',0)),'mtime':d.get('mtime')}
        if len({p.casefold() for p in rows})!=len(rows):raise VaultError('Snapshot contains case-colliding paths.')
        return rows
    def restore(self,sid,out):self.run(['restore',valid_id(sid),'--target',str(out),'--verify'])
    def backup(self,source,vault_id):
        result=self.run(['backup','.','--json','--force','--host','vaulthistory-'+vault_id,'--tag','vault-'+vault_id],cwd=source,allow=(3,))
        messages=[json.loads(l) for l in result.stdout.splitlines() if l.strip()]
        summary=[x for x in messages if x.get('message_type')=='summary']
        return result.returncode,(summary[-1] if summary else {}),any(x.get('message_type')=='error' for x in messages)
    def verify(self,full=False):self.run(['check']+(['--read-data'] if full else []))

SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS snapshots (id TEXT PRIMARY KEY, engine_time REAL NOT NULL, completed REAL, status TEXT NOT NULL, tree TEXT NOT NULL, manifest TEXT);
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT NOT NULL, started REAL NOT NULL, ended REAL, state TEXT NOT NULL, result TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL);
"""
class Catalog:
    def __init__(self,root):
        self.root=P(root).absolute();self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.db=sqlite3.connect(self.root/'catalog.sqlite',timeout=30)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL');self.db.executescript(SCHEMA)
    def get(self,k,default=None):
        r=self.db.execute('SELECT value FROM config WHERE key=?',(k,)).fetchone();return json.loads(r[0]) if r else default
    def set(self,k,v):self.db.execute('INSERT OR REPLACE INTO config VALUES (?,?)',(k,json.dumps(v)))
    def save(self):self.db.commit()
    def rows(self):return [dict(r) for r in self.db.execute('SELECT id,engine_time,completed,status,tree FROM snapshots ORDER BY engine_time DESC,id DESC')]
    def latest(self):return self.db.execute("SELECT * FROM snapshots WHERE status='complete' ORDER BY completed DESC LIMIT 1").fetchone()
    def manifest(self,sid):
        r=self.db.execute('SELECT manifest FROM snapshots WHERE id=?',(valid_id(sid),)).fetchone()
        return json.loads(r[0]) if r and r[0] else None
    def job(self,kind):
        j=uuid.uuid4().hex;self.db.execute('INSERT INTO jobs(id,kind,started,state) VALUES(?,?,?,?)',(j,kind,now(),'running'));self.save();return j
    def end(self,j,state,result=None,error=None):
        self.db.execute('UPDATE jobs SET ended=?,state=?,result=?,error=? WHERE id=?',(now(),state,result,error,j));self.save()
    def reconcile(self,engine):
        existing={r['id']:r for r in self.rows()}; seen=set()
        for s in engine.snapshots():
            sid=valid_id(s['id']);seen.add(sid)
            if sid not in existing:self.db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?,?)',(sid,parse_time(s['time']),None,'unknown',s['tree'],None))
        for sid in existing.keys()-seen:self.db.execute('DELETE FROM snapshots WHERE id=?',(sid,))
        self.db.execute("UPDATE jobs SET ended=?,state='uncertain' WHERE state='running'",(now(),));self.save()
    def close(self):self.db.close()

def validate_interval(n):
    if type(n) is not int or not 1<=n<=1440:raise VaultError('Interval must be a whole number from 1 to 1440 minutes.')
    return n
def validate_days(n):
    if type(n) is not int or not 1<=n<=36500:raise VaultError('Retention must be a whole number from 1 to 36500 days.')
    return n
def expiry_candidates(rows,days,clock):
    validate_days(days)
    if any(r['status']!='complete' or r['completed'] is None or r['completed']>clock for r in rows): raise VaultError('Unconfirmed, incomplete or future-dated snapshot: no expiry.')
    if not rows:return []
    ordered=sorted(rows,key=lambda r:(r['completed'],r['id']))
    cutoff=min(ordered[-1]['completed'],clock)-days*86400
    old=[r for r in ordered if r['completed']<cutoff]
    return [r['id'] for r in old[:-1]] # protect boundary predecessor

class Service:
    def __init__(self,root,exe,password):
        self.cat=Catalog(root);self.exe=exe;self.password=password
    def config(self):return self.cat.get('vault')
    def engine(self):
        v=self.config()
        if not v:raise VaultError('No repository enrolled.')
        check_identity(v['repo'],v['repo_identity'])
        e=Engine(self.exe,v['repo'],self.password,self.cat.root/'cache')
        if e.config()!=v['repo_id']:raise VaultError('Repository identity changed.')
        return e
    def inspect(self,source):
        p=safe_path(source); m=scan(p);return {'path':str(p),'files':sum(x['type']=='file' for x in m.values()),'bytes':sum(x['size'] for x in m.values()),'obsidian':'.obsidian' in m}
    def enroll(self,source,repo,interval=10):
        if self.config():raise VaultError('Already enrolled; use a separate profile or open existing.')
        source,repo=safe_path(source),safe_path(repo);separate(source,repo,self.cat.root)
        if any(repo.iterdir()):raise VaultError('Repository directory must be empty.')
        validate_interval(interval);scan(source)
        e=Engine(self.exe,repo,self.password,self.cat.root/'cache');e.run(['init'])
        self.cat.set('vault',{'source':str(source),'source_identity':identity(source),'repo':str(repo),'repo_identity':identity(repo),'repo_id':e.config(),'id':uuid.uuid4().hex})
        self.cat.set('policy',{'mode':'forever','interval':interval,'revision':1,'paused':False,'pause_until':None});self.cat.save()
        return self.check()
    def open_existing(self,repo):
        if self.config():raise VaultError('Profile already enrolled.')
        repo=safe_path(repo);separate(repo,self.cat.root)
        e=Engine(self.exe,repo,self.password,self.cat.root/'cache')
        self.cat.set('vault',{'source':None,'repo':str(repo),'repo_identity':identity(repo),'repo_id':e.config(),'id':uuid.uuid4().hex});self.cat.set('policy',{'mode':'forever','interval':10,'revision':1,'paused':True,'pause_until':None});self.cat.save();self.cat.reconcile(e)
    def policy(self):return self.cat.get('policy',{'mode':'forever','interval':10,'revision':0,'paused':True})
    def check(self):
        v=self.config()
        if not v or not v['source']:raise VaultError('Recovery-only profile.')
        if self.cat.get('integrity_failed'):raise VaultError('Integrity failure: backups paused until successful verification.')
        try:e=self.engine();self.cat.reconcile(e)
        except Exception as err:
            j=self.cat.job('backup');self.cat.set('last_attempt',now());self.cat.set('state','failed');self.cat.end(j,'failed',error=str(err));raise
        j=self.cat.job('backup');self.cat.set('last_attempt',now());self.cat.save()
        try:
            check_identity(v['source'],v['source_identity']);source=P(v['source']);separate(source,P(v['repo']),self.cat.root)
            m=scan(source); latest=self.cat.latest()
            if latest and not m and json.loads(latest['manifest'] or '{}'):raise VaultError('Previously populated source is now empty. No automatic baseline.')
            unresolved=any(r['status']!='complete' and (not latest or r['engine_time']>latest['engine_time']) for r in self.cat.rows())
            if latest and not unresolved and m==json.loads(latest['manifest'] or '{}'):
                check_identity(v['source'],v['source_identity']);self.engine()
                self.cat.set('last_success',now());self.cat.set('state','unchanged');self.cat.end(j,'unchanged',latest['id']);return {'state':'unchanged','id':latest['id']}
            if shutil.disk_usage(v['repo']).free<16*1024*1024:raise VaultError('Repository disk is low on free space. No automatic deletion.')
            code,summary,errors=e.backup(source,v['id']);sid=summary.get('snapshot_id')
            if sid:valid_id(sid)
            # Commit evidence only if engine, both identities, and before/after content agree.
            check_identity(v['source'],v['source_identity']);self.engine()
            after=scan(source); snaps={s['id']:s for s in e.snapshots()}
            s=snaps.get(sid)
            complete=bool(code==0 and not errors and s and s.get('tags')==['vault-'+v['id']] and s.get('hostname')=='vaulthistory-'+v['id'] and len(s.get('paths',[]))==1 and os.path.normcase(os.path.normpath(s['paths'][0]))==os.path.normcase(os.path.normpath(str(source))) and m==after)
            if s:
                t=e.tree(sid);complete=complete and set(t)==set(m) and all(t[p]['type']==m[p]['type'] and t[p]['size']==m[p]['size'] for p in t)
                self.cat.db.execute('INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?,?)',(sid,parse_time(s['time']),now() if complete else None,'complete' if complete else 'incomplete',s['tree'],json.dumps(m) if complete else None))
            if not complete:
                self.cat.set('state','incomplete');self.cat.end(j,'incomplete',sid,'Source changed or backup incomplete.');return {'state':'incomplete','id':sid}
            # Qualify all newly committed versions with an independent verified
            # restore. This catches an A→B→A race between the two source scans.
            # The extra space/read cost is deliberate; unchanged checks skip it.
            if shutil.disk_usage(self.cat.root).free<sum(x['size'] for x in m.values())+16*1024*1024:
                raise VaultError('Insufficient local staging space for independent snapshot verification.')
            if not latest:e.verify()
            with tempfile.TemporaryDirectory(prefix='backup-verify-',dir=self.cat.root) as tmp:
                e.restore(sid,P(tmp)); restored=scan(P(tmp))
                if {k:(x['type'],x['size'],x.get('sha256')) for k,x in restored.items()}!={k:(x['type'],x['size'],x.get('sha256')) for k,x in m.items()}:raise VaultError('Snapshot restore comparison failed.')
            if not latest:self.cat.set('last_verify',now())
            self.cat.set('last_success',now());self.cat.set('state','complete');self.cat.end(j,'complete',sid);return {'state':'complete','id':sid}
        except Exception as err:
            if 'sid' in locals() and sid:
                self.cat.db.execute("UPDATE snapshots SET status='incomplete',completed=NULL,manifest=NULL WHERE id=?",(sid,))
            self.cat.set('state','failed');self.cat.end(j,'failed',error=str(err));raise
    def list_snapshots(self,offset=0,limit=50):
        if not 0<=offset or not 1<=limit<=100:raise VaultError('Invalid page.')
        self.cat.reconcile(self.engine());rows=self.cat.rows();return {'items':rows[offset:offset+limit],'next':offset+limit if offset+limit<len(rows) else None}
    def tree(self,sid):return self.engine().tree(sid)
    def changes(self,sid):
        m=self.cat.manifest(sid)
        if m is None:raise VaultError('Content index unavailable for this snapshot.')
        rows=self.cat.rows();idx=next(i for i,r in enumerate(rows) if r['id']==sid)
        old=next((self.cat.manifest(r['id']) for r in rows[idx+1:] if r['status']=='complete'),{})
        return compare_manifests(old or {},m)
    def history(self,path):
        path=relative(path).as_posix();out=[];prior=None;started=False
        for r in reversed(self.cat.rows()):
            m=self.cat.manifest(r['id'])
            if m is None:continue
            obj=m.get(path)
            if not started or obj!=prior:
                if obj is not None or prior is not None:out.append({**r,'kind':'removed' if obj is None else 'added' if prior is None else 'modified' if obj.get('sha256')!=prior.get('sha256') else 'metadata'})
            started=True;prior=obj
        return list(reversed(out))
    def preview(self,sid,path):
        path=relative(path).as_posix();e=self.engine();t=e.tree(sid);entry=t.get(path)
        if not entry or entry['type']!='file':raise VaultError('Select a file.')
        if entry['size']>2*1024*1024:return {'text':'File exceeds text preview ceiling. Export to inspect.'}
        # dump uses literal engine path and full ID.
        result=e.run(['dump',valid_id(sid),'/'+path])
        if '\x00' in result.stdout or '\ufffd' in result.stdout:return {'text':'Binary file — export to inspect.'}
        if path.lower().endswith('.canvas'):
            try:
                body=json.loads(result.stdout);return {'text':result.stdout,'summary':f"{len(body.get('nodes',[]))} nodes · {len(body.get('edges',[]))} edges"}
            except (ValueError,TypeError,AttributeError):pass
        return {'text':result.stdout}
    def export(self,sid,parent,selection=None):
        e=self.engine(); v=self.config();parent=safe_path(parent)
        separate(parent,P(v['repo']),self.cat.root,*([P(v['source'])] if v['source'] else []))
        tree=e.tree(sid);selected=set(tree) if not selection else set()
        if selection:
            for s in selection:
                s=relative(s).as_posix()
                if s not in tree:raise VaultError('Selection missing from snapshot: '+s)
                selected.update(p for p in tree if p==s or p.startswith(s+'/'))
                selected.update(p for p in tree if s.startswith(p+'/'))
        required=sum(x['size'] for x in tree.values())+sum(tree[p]['size'] for p in selected)
        if shutil.disk_usage(parent).free<required+16*1024*1024:raise VaultError('Not enough free space for verified full staging and selected export.')
        ident=identity(parent); stage=P(tempfile.mkdtemp(prefix='.vaulthistory-',dir=parent));j=self.cat.job('export')
        try:
            whole=stage/'whole';whole.mkdir();e.restore(sid,whole)
            actual=scan(whole)
            if set(actual)!=set(tree) or any(actual[p]['type']!=tree[p]['type'] or actual[p]['size']!=tree[p]['size'] for p in tree):raise VaultError('Restored tree did not match snapshot listing.')
            recorded=self.cat.manifest(sid)
            if recorded and any(actual[p].get('sha256')!=recorded[p].get('sha256') for p in tree):raise VaultError('Restore content differs from recorded manifest.')
            output=stage/'output';output.mkdir()
            for p in sorted(selected,key=lambda x:(x.count('/'),x)):
                dest=output/p
                if tree[p]['type']=='dir':dest.mkdir(exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(whole/p,dest)
                    if hash_file(dest)!=actual[p]['sha256']:raise VaultError('Copied output verification failed.')
            for p in sorted(selected,key=lambda x:x.count('/'),reverse=True):
                if tree[p]['type']=='dir':shutil.copystat(whole/p,output/p,follow_symlinks=False)
            if set(scan(output))!=selected:raise VaultError('Output selection mismatch.')
            check_identity(parent,ident);self.engine()
            final=parent/('Recovered-'+sid[:8]+'-'+uuid.uuid4().hex[:10]);os.rename(output,final)
            self.cat.end(j,'complete',sid);return str(final)
        except Exception as err:self.cat.end(j,'failed',sid,str(err));raise
        finally:shutil.rmtree(stage)
    def verify(self,full=False):
        e=self.engine();j=self.cat.job('verify')
        try:
            e.verify(full);self.cat.set('last_verify',now());self.cat.set('integrity_failed',False);self.cat.end(j,'complete');return True
        except Exception as err:self.cat.set('integrity_failed',True);self.cat.end(j,'failed',error=str(err));raise
    def set_interval(self,n):
        p=self.policy();p['interval']=validate_interval(n);p['revision']+=1;self.cat.set('policy',p);self.cat.save()
    def pause(self,minutes=None):
        p=self.policy();p['paused']=True;p['pause_until']=now()+minutes*60 if minutes else None;self.cat.set('policy',p);self.cat.save()
    def resume(self):
        p=self.policy();p['paused']=False;p['pause_until']=None;self.cat.set('policy',p);self.cat.save()
    def retention_preview(self,days):
        self.cat.reconcile(self.engine());p=self.policy();rows=self.cat.rows(); ids=expiry_candidates(rows,days,now())
        plan={'id':uuid.uuid4().hex,'days':days,'revision':p['revision'],'ids':ids,'created':now(),'repo':self.config()['repo_id'],'affected':[{'id':r['id'],'time':r['engine_time']} for r in rows if r['id'] in ids]}
        self.cat.set('preview',plan);self.cat.save();return plan
    def apply_retention(self,plan_id):
        a=self.cat.get('preview');p=self.policy()
        if not a or a['id']!=plan_id or now()-a['created']>300 or a['revision']!=p['revision'] or a['repo']!=self.config()['repo_id']:raise VaultError('Expired or stale policy preview.')
        self.cat.reconcile(self.engine())
        if expiry_candidates(self.cat.rows(),a['days'],now())!=a['ids']:raise VaultError('Eligible set changed. Preview again.')
        p.update(mode='days',days=a['days'],revision=p['revision']+1,eligible_after=now()+86400)
        self.cat.set('policy',p);self.cat.set('preview',None);self.cat.save()
    def forever(self):
        p=self.policy();p.update(mode='forever',revision=p['revision']+1);p.pop('days',None);p.pop('eligible_after',None);self.cat.set('policy',p);self.cat.set('preview',None);self.cat.save()
    def expiry(self):
        p=self.policy()
        if p.get('mode')!='days' or not self.config()['source'] or p.get('paused') or now()<p.get('eligible_after',float('inf')):return []
        if self.cat.get('state') not in ('complete','unchanged') or self.cat.get('integrity_failed') or now()-self.cat.get('last_verify',0)>7*86400 or now()-self.cat.get('last_success',0)>p['interval']*120+60:return []
        v=self.config();check_identity(v['source'],v['source_identity']);latest=self.cat.latest()
        if not latest or scan(P(v['source']))!=json.loads(latest['manifest'] or '{}'):return []
        e=self.engine();self.cat.reconcile(e);ids=expiry_candidates(self.cat.rows(),p['days'],now())
        if not ids:return []
        # No prune or wildcard retention. Explicit IDs only. Verify dry-run output.
        removed=[]
        for i in range(0,len(ids),40):
            batch=ids[i:i+40]
            if self.policy()!=p:raise VaultError('Policy changed.')
            # Explicit-ID dry-run in pinned restic 0.18.1 emits no JSON,
            # but prints its exact short-ID set without --json. Parse only
            # this qualified stdout grammar and resolve uniquely against live full IDs.
            dry=e.run(['forget','--dry-run',*batch]).stdout.strip()
            match=re.fullmatch(r'Would have removed the following snapshots:\s*\{([0-9a-f ,]+)\}',dry)
            if not match:raise VaultError('Unrecognized dry-run response.')
            current={s['id'] for s in e.snapshots()}
            reported=set()
            for short in re.findall(r'[0-9a-f]+',match.group(1)):
                matches={x for x in current if x.startswith(short)}
                if len(matches)!=1:raise VaultError('Ambiguous dry-run identifier.')
                reported.update(matches)
            if reported!=set(batch):raise VaultError('Dry-run did not match reviewed IDs.')
            e.run(['forget',*batch]);survivors={s['id'] for s in e.snapshots()}
            if set(batch)&survivors:raise VaultError('Expiry not fully completed.')
            removed+=batch
            self.cat.db.execute('INSERT INTO receipts VALUES(?,?,?)',(uuid.uuid4().hex,now(),json.dumps({'removed':batch,'policy':p['revision']})));self.cat.save();self.cat.reconcile(e)
        return removed
    def status(self):
        p=self.policy();v=self.config();latest=self.cat.latest()
        disk=None
        if v:
            try:disk=shutil.disk_usage(v['repo']).free
            except OSError:pass
        return {'free_space':disk,'vault':v,'policy':p,'state':self.cat.get('state','ready'),'last_attempt':self.cat.get('last_attempt'),'last_success':self.cat.get('last_success'),'last_change':latest['completed'] if latest else None,'count':len(self.cat.rows()),'last_verify':self.cat.get('last_verify'),'error':None if self.cat.get('state') in ('complete','unchanged') else self.cat.db.execute("SELECT error FROM jobs WHERE error IS NOT NULL ORDER BY started DESC LIMIT 1").fetchone()[0] if self.cat.db.execute("SELECT 1 FROM jobs WHERE error IS NOT NULL LIMIT 1").fetchone() else None}
