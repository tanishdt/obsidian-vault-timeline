"""Windows-only preview qualification, separate from Linux tests."""
import os, sys, pathlib, tempfile, subprocess, time, unittest
from vault_history.agent import rpc, dpapi
from vault_history.core import P
ROOT=P(__file__).resolve().parents[1]
@unittest.skipUnless(os.name=='nt','Windows only')
class Acceptance(unittest.TestCase):
 def test_dpapi(self):
  plaintext=b'disposable sample passphrase'
  encrypted=dpapi(plaintext,True)
  self.assertNotEqual(encrypted,plaintext)
  self.assertEqual(dpapi(encrypted,False),plaintext)
 def test_named_pipe_agent(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=P(tmp);source=d/'vault';repo=d/'repo';exports=d/'exports';profile=d/'profile'
   for p in (source,repo,exports,profile):p.mkdir()
   (source/'note.md').write_text('First version',encoding='utf8')
   p=subprocess.Popen([sys.executable,'-m','vault_history','--agent','--profile',str(profile),'--engine',str(ROOT/'bin'/'restic.exe')],cwd=ROOT)
   try:
    for _ in range(60):
     try:rpc(profile,'status');break
     except (OSError,ValueError):time.sleep(.15)
    else:self.fail('Agent did not start')
    rpc(profile,'unlock',password='disposable-runner-password',remember=True)
    result=rpc(profile,'enroll',source=str(source),repo=str(repo),interval=10);self.assertEqual(result['state'],'complete')
    s1=result['id'];rpc(profile,'pause',minutes=None)
    (source/'note.md').write_text('Second version',encoding='utf8')
    s2=rpc(profile,'check');self.assertEqual(s2['state'],'complete')
    export=rpc(profile,'export',id=s1,parent=str(exports),selection=['note.md'])
    self.assertEqual((P(export)/'note.md').read_text(encoding='utf8'),'First version')
    self.assertEqual((source/'note.md').read_text(encoding='utf8'),'Second version')
    self.assertEqual(rpc(profile,'status')['policy']['mode'],'forever')
    rpc(profile,'interval',minutes=1);self.assertEqual(rpc(profile,'status')['policy']['interval'],1)
    rpc(profile,'quit');p.wait(timeout=30)
    # Fresh agent process loads encrypted local credential and persisted settings.
    p=subprocess.Popen([sys.executable,'-m','vault_history','--agent','--profile',str(profile),'--engine',str(ROOT/'bin'/'restic.exe')],cwd=ROOT)
    for _ in range(60):
     try:status=rpc(profile,'status');break
     except (OSError,ValueError):time.sleep(.15)
    else:self.fail('Agent did not restart')
    self.assertFalse(status['locked']);self.assertEqual(status['policy']['interval'],1);self.assertTrue(status['policy']['paused'])
    rpc(profile,'quit');p.wait(timeout=30)
   finally:
    if p.poll() is None:p.terminate();p.wait(timeout=10)
if __name__=='__main__':unittest.main(verbosity=2)
