"""Headless diagnostic interface, serialized against the desktop agent."""
import argparse, getpass, json
from pathlib import Path
from .agent import default_root,engine_path,SingleInstance
from .core import Service,VaultError
def main(argv=None):
 p=argparse.ArgumentParser(description='Vault History local diagnostic CLI')
 p.add_argument('--profile',type=Path,default=default_root());p.add_argument('--engine',type=Path,default=engine_path())
 sub=p.add_subparsers(dest='command',required=True)
 a=sub.add_parser('enroll');a.add_argument('source');a.add_argument('repo');a.add_argument('--interval',type=int,default=10)
 a=sub.add_parser('open');a.add_argument('repo')
 sub.add_parser('check');sub.add_parser('status');sub.add_parser('snapshots')
 a=sub.add_parser('tree');a.add_argument('snapshot')
 a=sub.add_parser('export');a.add_argument('snapshot');a.add_argument('destination');a.add_argument('paths',nargs='*')
 a=sub.add_parser('verify');a.add_argument('--full',action='store_true')
 a=p.parse_args(argv);a.profile.mkdir(parents=True,exist_ok=True,mode=0o700)
 with SingleInstance(a.profile):
  password=None if a.command=='status' else getpass.getpass('Repository password: ')
  s=Service(a.profile,a.engine,password)
  try:
   cmds={'enroll':lambda:s.enroll(a.source,a.repo,a.interval),'open':lambda:s.open_existing(a.repo),'check':s.check,'status':s.status,'snapshots':s.list_snapshots,'tree':lambda:s.tree(a.snapshot),'export':lambda:s.export(a.snapshot,a.destination,a.paths),'verify':lambda:s.verify(a.full)}
   print(json.dumps(cmds[a.command](),ensure_ascii=False,indent=2))
  finally:s.cat.close()
if __name__=='__main__':
 try:main()
 except VaultError as e:raise SystemExit(str(e))
