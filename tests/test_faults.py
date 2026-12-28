"""Fault-oriented tests use only temporary repositories."""
import os,tempfile,unittest
from vault_history.core import Service,P,VaultError,scan
EXE=P(__file__).resolve().parents[1]/'bin'/('restic.exe' if os.name=='nt' else 'restic')
class Faults(unittest.TestCase):
 def test_corruption_and_empty_source(self):
  with tempfile.TemporaryDirectory() as t:
   d=P(t);src=d/'vault';repo=d/'repo';out=d/'out'
   for p in (src,repo,out):p.mkdir()
   (src/'note.md').write_text('Initial unique content')
   s=Service(d/'state',EXE,'temporary-only')
   try:
    a=s.enroll(src,repo);(src/'note.md').unlink()
    self.assertRaises(VaultError,s.check)
    self.assertEqual(s.status()['state'],'failed')
    self.assertEqual(len(s.engine().snapshots()),1)
    (src/'note.md').write_text('Second unique content')
    b=s.check();self.assertEqual(b['state'],'complete')
    p=next(p for p in (repo/'data').rglob('*') if p.is_file())
    p.chmod(0o600) # disposable fixture only; restic packs are intentionally read-only
    with p.open('r+b') as f:
     f.seek(10);v=f.read(1);f.seek(10);f.write(bytes([v[0]^1]))
    self.assertRaises(VaultError,s.verify,True)
    self.assertTrue(s.cat.get('integrity_failed'))
    self.assertRaises(VaultError,s.check)
    self.assertEqual(s.expiry(),[])
   finally:s.cat.close()
 def test_link_block(self):
  if os.name=='nt':self.skipTest('Windows link behavior requires dedicated test fixture and privilege.')
  with tempfile.TemporaryDirectory() as t:
   d=P(t);src=d/'vault';repo=d/'repo';src.mkdir();repo.mkdir();(d/'outside').write_text('outside')
   (src/'link').symlink_to(d/'outside')
   s=Service(d/'state',EXE,'temporary-only')
   try:self.assertRaises(VaultError,s.enroll,src,repo);self.assertFalse(any(repo.iterdir()))
   finally:s.cat.close()
 def test_unknown_commit_reconciliation(self):
  with tempfile.TemporaryDirectory() as t:
   d=P(t);src=d/'vault';repo=d/'repo';src.mkdir();repo.mkdir();(src/'note.md').write_text('first')
   s=Service(d/'state',EXE,'temporary-only')
   try:
    first=s.enroll(src,repo);(src/'note.md').write_text('unrecorded commit')
    e=s.engine();code,summary,errors=e.backup(src,s.config()['id'])
    self.assertEqual(code,0);self.assertFalse(errors)
    rows=s.list_snapshots()['items'];self.assertEqual(rows[0]['status'],'unknown')
    self.assertRaises(VaultError,s.retention_preview,30)
    fresh=s.check();self.assertEqual(fresh['state'],'complete')
    self.assertEqual(s.check()['state'],'unchanged')
    self.assertRaises(VaultError,s.retention_preview,30)
   finally:s.cat.close()
if __name__=='__main__':unittest.main()
