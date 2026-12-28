"""Synthetic 5,000-file benchmark. Deliberately compressible large attachment."""
import json,tempfile,time,pathlib,os
from vault_history.core import Service,scan,P
ROOT=P(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='vh-benchmark-',dir=ROOT.parent) as d:
 d=P(d); source=d/'vault';repo=d/'repo';state=d/'state';export=d/'export'
 for x in (source,repo,export):x.mkdir()
 for i in range(4998):
  p=source/f'folder-{i//100:02d}'/f'note-{i:04d}.md';p.parent.mkdir(exist_ok=True)
  p.write_text(f'# Note {i}\nSynthetic study fixture.\n'*50)
 (source/'.obsidian').mkdir();(source/'.obsidian'/'app.json').write_text('{}')
 block=os.urandom(1024*1024)
 with (source/'synthetic-large.pdf').open('wb') as f:
  for _ in range(2000):f.write(block)
 def size(path):return sum(p.stat().st_size for p in path.rglob('*') if p.is_file())
 s=Service(state,ROOT/'bin'/'restic','synthetic-only-benchmark-password')
 records=[]
 def run(name,fn):
  t=time.perf_counter();r=fn();rec={'step':name,'seconds':round(time.perf_counter()-t,3),'repository_bytes':size(repo),'result':r};records.append(rec);print(json.dumps(rec),flush=True);return r
 print(json.dumps({'fixture_bytes':size(source),'files':5000,'note':'Large attachment is repeated random data, intentionally deduplicable; not representative of unique 2GiB.'}),flush=True)
 first=run('initial+full verified restore',lambda:s.enroll(source,repo))
 run('unchanged',s.check)
 for i in range(4):(source/'folder-00'/f'note-{i:04d}.md').write_text(f'Changed {i}')
 second=run('four notes changed',s.check)
 assert first['state']=='complete' and second['state']=='complete'
 out=P(run('single file verified export',lambda:s.export(second['id'],export,['folder-00/note-0000.md'])))
 assert (out/'folder-00/note-0000.md').read_text()=='Changed 0'
 run('full data read',lambda:s.verify(True))
 s.cat.close()
