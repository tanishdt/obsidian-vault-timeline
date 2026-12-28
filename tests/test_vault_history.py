import os, tempfile, unittest, shutil, time, pathlib, json, subprocess, hashlib
from vault_history.core import *
from vault_history.agent import Schedule,SingleInstance
EXE=P(__file__).resolve().parents[1]/'bin'/('restic.exe' if os.name=='nt' else 'restic')
class Pure(unittest.TestCase):
 def test_intervals(self):
  for n in (1,10,15,37,1440):self.assertEqual(validate_interval(n),n)
  for n in (0,-1,1.5,1441,True):self.assertRaises(VaultError,validate_interval,n)
 def test_retention_boundary(self):
  clock=10*86400
  rows=[{'id':str(i),'status':'complete','completed':t} for i,t in enumerate([0,86400,2*86400,3*86400,9*86400,10*86400])]
  self.assertEqual(expiry_candidates(rows,7,clock),['0','1'])
  self.assertEqual(expiry_candidates(rows,100,clock),[])
  rows.append({'id':'bad','status':'unknown','completed':None});self.assertRaises(VaultError,expiry_candidates,rows,7,clock)
 def test_scheduler(self):
  t=[0];s=Schedule(lambda:t[0],lambda:1000+t[0]);s.start(1);self.assertEqual(s.due,60)
  t[0]=95;s.finish(True,1);self.assertEqual(s.due,110);self.assertEqual(s.overruns,1)
  t[0]=110;s.start(1);s.finish(False,1);self.assertEqual(s.due,140)
  t[0]=140;s.start(1);s.finish(False,1);self.assertEqual(s.due,260)
  s.change(37);self.assertEqual(s.due,2360)
 def test_paths(self):
  for p in ('../a','/a','a/../b','a\\b','C:/a','NUL','con.txt','a.','a:b','a//b'):
   self.assertRaises(VaultError,relative,p)
  self.assertEqual(str(relative('Quant/हिंदी [1].md')),'Quant/हिंदी [1].md')
 def test_compare(self):
  a={'x':{'type':'file','sha256':'a','mtime':1},'y':{'type':'file','sha256':'b'}}
  b={'x':{'type':'file','sha256':'a','mtime':2},'z':{'type':'file','sha256':'c'}}
  self.assertEqual(compare_manifests(a,b),[{'path':'x','kind':'metadata'},{'path':'y','kind':'removed'},{'path':'z','kind':'added'}])
 def test_guard(self):
  with tempfile.TemporaryDirectory() as d:
   d=P(d);(d/'a').mkdir();self.assertRaises(VaultError,separate,d,d/'a')
   if os.name!='nt':
    (d/'b').symlink_to(d/'a',target_is_directory=True);self.assertRaises(VaultError,safe_path,d/'b')
 def test_single_instance(self):
  with tempfile.TemporaryDirectory() as d:
   with SingleInstance(P(d)):
    with self.assertRaises(VaultError):
     with SingleInstance(P(d)):pass
class Integration(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(prefix='vh-tests-');cls.d=P(cls.tmp.name);cls.src=cls.d/'vault';cls.repo=cls.d/'repo';cls.state=cls.d/'state';cls.export=cls.d/'exports'
  for p in (cls.src,cls.repo,cls.export):p.mkdir()
  (cls.src/'Quant').mkdir();(cls.src/'Quant'/'empty').mkdir();(cls.src/'.obsidian').mkdir();(cls.src/'Attachments').mkdir()
  (cls.src/'.obsidian'/'app.json').write_text('{}');(cls.src/'Quant'/'नोट [1].md').write_bytes(b'AAAA');(cls.src/'Quant'/'Regression.canvas').write_text('{"nodes":[],"edges":[]}');(cls.src/'Attachments'/'example.png').write_bytes(b'fake image content');(cls.src/'zero').touch()
  cls.s=Service(cls.state,EXE,'synthetic-passphrase');cls.m1=scan(cls.src);cls.r1=cls.s.enroll(cls.src,cls.repo)
  cls.nochange=[cls.s.check() for _ in range(3)]
  p=cls.src/'Quant'/'नोट [1].md';st=p.stat();p.write_bytes(b'BBBB');os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
  cls.m2=scan(cls.src);cls.r2=cls.s.check()
  p.unlink();(cls.src/'Attachments'/'example.png').rename(cls.src/'Attachments'/'Moved.png');(cls.src/'Quant'/'empty').rmdir()
  cls.m3=scan(cls.src);cls.r3=cls.s.check()
 @classmethod
 def tearDownClass(cls):cls.s.cat.close();cls.tmp.cleanup()
 def test_01_changed_and_unchanged(self):
  self.assertEqual(self.r1['state'],'complete');self.assertEqual([x['state'] for x in self.nochange],['unchanged']*3)
  self.assertEqual(self.r2['state'],'complete');self.assertEqual(self.r3['state'],'complete')
  self.assertEqual(len(self.s.engine().snapshots()),3)
 def test_02_recover_versions_and_deleted_file(self):
  for r,expected in ((self.r1,b'AAAA'),(self.r2,b'BBBB')):
   out=P(self.s.export(r['id'],self.export,['Quant/नोट [1].md']))
   self.assertEqual((out/'Quant'/'नोट [1].md').read_bytes(),expected);self.assertFalse((out/'Attachments').exists())
  self.assertFalse((self.src/'Quant'/'नोट [1].md').exists())
 def test_03_full_manifest_restore(self):
  for r,m in ((self.r1,self.m1),(self.r2,self.m2),(self.r3,self.m3)):
   out=P(self.s.export(r['id'],self.export))
   manifest=scan(out)
   self.assertEqual({x:(c['type'],c['size'],c.get('sha256')) for x,c in manifest.items()},{x:(c['type'],c['size'],c.get('sha256')) for x,c in m.items()})
 def test_04_recovery_without_catalog(self):
  fresh=Service(self.d/'fresh-state',EXE,'synthetic-passphrase')
  try:
   fresh.open_existing(self.repo)
   self.assertTrue(all(r['status']=='unknown' for r in fresh.list_snapshots()['items']))
   out=P(fresh.export(self.r1['id'],self.export,['Quant/नोट [1].md']))
   self.assertEqual((out/'Quant'/'नोट [1].md').read_bytes(),b'AAAA')
   self.assertRaises(VaultError,fresh.retention_preview,5)
   standalone=self.export/'standalone';standalone.mkdir()
   fresh.engine().restore(self.r2['id'],standalone)
   self.assertEqual((standalone/'Quant'/'नोट [1].md').read_bytes(),b'BBBB')
  finally:fresh.cat.close()
 def test_05_preview_and_history(self):
  self.assertEqual(self.s.preview(self.r2['id'],'Quant/नोट [1].md')['text'],'BBBB')
  self.assertEqual([x['kind'] for x in self.s.history('Quant/नोट [1].md')],['removed','modified','added'])
  self.assertEqual(self.s.changes(self.r2['id']),[{'path':'Quant/नोट [1].md','kind':'modified'}])
 def test_06_guards_and_forever(self):
  self.assertRaises(VaultError,self.s.export,self.r1['id'],self.src)
  self.assertRaises(VaultError,self.s.export,'latest',self.export)
  self.assertRaises(VaultError,self.s.export,self.r1['id'],self.export,['../outside'])
  self.assertEqual(self.s.expiry(),[])
  self.assertEqual(len(self.s.engine().snapshots()),3)
 def test_07_source_readonly(self):self.assertEqual(scan(self.src),self.m3)
 def test_08_integrity(self):self.assertTrue(self.s.verify(True))
 def test_09_policy_stale(self):
  p=self.s.retention_preview(10);self.s.set_interval(37)
  self.assertRaises(VaultError,self.s.apply_retention,p['id']);self.s.forever()
 def test_10_wrong_repo(self):
  v=self.s.config();moved=self.d/'moved'
  self.repo.rename(moved);self.repo.mkdir()
  try:self.assertRaises(VaultError,self.s.engine)
  finally:self.repo.rmdir();moved.rename(self.repo)
 def test_11_expiry_disposable(self):
  # Age catalog evidence on the disposable vault only, with actual explicit-ID
  # restic forgetting; never touch user repository.
  t=now();self.s.cat.db.execute('UPDATE snapshots SET completed=? WHERE id=?',(t-10*86400,self.r1['id']))
  self.s.cat.db.execute('UPDATE snapshots SET completed=? WHERE id=?',(t-5*86400,self.r2['id']))
  self.s.cat.db.execute('UPDATE snapshots SET completed=? WHERE id=?',(t,self.r3['id']));self.s.cat.save()
  plan=self.s.retention_preview(2);self.assertEqual(plan['ids'],[self.r1['id']]);self.s.apply_retention(plan['id'])
  self.assertEqual(self.s.expiry(),[]) # 24h grace
  p=self.s.policy();p['eligible_after']=t-1;self.s.cat.set('policy',p); self.s.cat.save()
  self.assertEqual(self.s.expiry(),[self.r1['id']])
  self.assertEqual({s['id'] for s in self.s.engine().snapshots()},{self.r2['id'],self.r3['id']})
  self.s.forever();self.assertEqual(self.s.expiry(),[])
  out=P(self.s.export(self.r2['id'],self.export,['Quant/नोट [1].md']));self.assertEqual((out/'Quant'/'नोट [1].md').read_bytes(),b'BBBB')
if __name__=='__main__':unittest.main(verbosity=2)
