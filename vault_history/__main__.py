import argparse, pathlib, sys
from .agent import Agent,default_root,engine_path
def main():
    p=argparse.ArgumentParser(description="Vault History")
    p.add_argument('--agent',action='store_true')
    p.add_argument('--profile',type=pathlib.Path,default=default_root())
    p.add_argument('--engine',type=pathlib.Path,default=engine_path())
    args=p.parse_args()
    if args.agent:Agent(args.profile,args.engine).serve()
    else:
        from .ui import launch
        launch(args.profile,args.engine)
if __name__=='__main__':main()
