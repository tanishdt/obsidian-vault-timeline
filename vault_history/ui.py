"""Desktop interface. All repository operations are performed by the agent."""
from __future__ import annotations
import datetime as dt, difflib, os, pathlib, subprocess, sys, threading, time, tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from .agent import rpc
P=pathlib.Path
BG='#f3f6fb'; WHITE='#ffffff'; INK='#17233a'; MUTED='#526078'; ACCENT='#3659dc'

def fmt(t):return dt.datetime.fromtimestamp(t).strftime('%d %b %Y, %H:%M:%S') if t else '—'
def bytestr(n):
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if n<1024 or unit=='TiB':return f'{n:.1f} {unit}'
        n/=1024
class Window:
    def __init__(self,root,profile,exe):
        self.root=root;self.profile=profile;self.exe=exe;self.busy=False;self.snapshots=[];self.offset=0;self.sid=None;self.entries={};self.selected=None;self.prev_id=None;self.status_data={}
        root.title('Vault History');root.geometry('1180x760');root.minsize(900,580);root.configure(bg=BG)
        style=ttk.Style(root);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background=BG,foreground=INK)
        style.configure('TFrame',background=BG);style.configure('Card.TFrame',background=WHITE)
        style.configure('TLabel',background=BG,foreground=INK);style.configure('Hero.TLabel',font=('Segoe UI',24,'bold'))
        style.configure('Sub.TLabel',foreground=MUTED,font=('Segoe UI',10))
        style.configure('TButton',padding=(12,8));style.configure('Accent.TButton',background=ACCENT,foreground=WHITE)
        style.map('Accent.TButton',background=[('active','#2949bd')])
        style.configure('Treeview',rowheight=26,background=WHITE,fieldbackground=WHITE,foreground=INK)
        style.configure('Treeview.Heading',background='#e6edf8',foreground=INK,font=('Segoe UI',10,'bold'))
        top=ttk.Frame(root,padding=18);top.pack(fill='x')
        ttk.Label(top,text='Vault History',style='Hero.TLabel').pack(side='left')
        ttk.Label(top,text='LOCAL  •  ENCRYPTED  •  VERSIONED',style='Sub.TLabel').pack(side='right')
        self.bar=ttk.Label(root,text='Connecting to backup agent…',padding=(18,8),style='Sub.TLabel');self.bar.pack(fill='x')
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill='both',expand=True,padx=18,pady=(0,18))
        self.home=ttk.Frame(self.tabs,padding=18);self.history=ttk.Frame(self.tabs,padding=12);self.settings=ttk.Frame(self.tabs,padding=18)
        for pane,name in [(self.home,'Overview'),(self.history,'History'),(self.settings,'Settings')]:self.tabs.add(pane,text=name)
        self.make_home();self.make_history();self.make_settings()
        root.protocol('WM_DELETE_WINDOW',root.destroy)
        self.refresh();self.root.after(5000,self.poll)
    def action(self,method,callback=None,**payload):
        if self.busy:return
        self.busy=True;self.bar.configure(text='Working… '+method.replace('_',' '))
        def task():
            try:res=rpc(self.profile,method,**payload);err=None
            except Exception as e:res=None;err=str(e)
            def done():
                self.busy=False;self.bar.configure(text='Ready' if not err else 'Operation stopped: '+err)
                if err:messagebox.showerror('Vault History',err,parent=self.root)
                elif callback:callback(res)
            try:self.root.after(0,done)
            except RuntimeError:pass
        threading.Thread(target=task,daemon=True).start()
    def refresh(self):self.action('status',self.update_status)
    def poll(self):
        if not self.busy:self.refresh()
        self.root.after(5000,self.poll)
    def make_home(self):
        ttk.Label(self.home,text='Your vault, recoverable.',style='Hero.TLabel').pack(anchor='w',pady=(0,6))
        ttk.Label(self.home,text='Preserve each observed version. Restore only what you need.',style='Sub.TLabel').pack(anchor='w')
        self.overview=tk.StringVar(value='Loading…')
        ttk.Label(self.home,textvariable=self.overview,font=('Segoe UI',13),justify='left',wraplength=980,padding=(0,20)).pack(anchor='w',fill='x')
        buttons=ttk.Frame(self.home);buttons.pack(fill='x',pady=10)
        for text,cmd,style in [('Protect a vault',self.enroll,'Accent.TButton'),('Open existing backup',self.open_existing,'TButton'),('Unlock',self.unlock,'TButton'),('Check now',lambda:self.action('check',lambda _:self.refresh()),'TButton'),('Browse history',self.browse,'TButton')]:
            ttk.Button(buttons,text=text,command=cmd,style=style).pack(side='left',padx=(0,8))
        ttk.Label(self.home,text='Backup safety',font=('Segoe UI',15,'bold')).pack(anchor='w',pady=(30,5))
        ttk.Label(self.home,text='Forever is the default. Checks read the selected local folder; they do not modify it.\nOnly saved, locally available files are captured. Closing this window leaves the agent running.\nKeep the repository password and a separate verified copy of your backup.',wraplength=950,justify='left',style='Sub.TLabel').pack(anchor='w')
    def update_status(self,r):
        self.status_data=r;v=r.get('vault');p=r.get('policy',{})
        if not v:self.overview.set('No vault protected yet. Choose a local vault and an empty backup folder.')
        else:
            state='Locked' if r['locked'] else 'Paused' if p.get('paused') else str(r.get('state','ready')).title()
            if not p.get('paused') and r.get('last_success') and time.time()-r['last_success']>2*p['interval']*60+60:state='Overdue • '+state
            retention='Keep forever' if p.get('mode')=='forever' else f"Keep for {p.get('days')} days"
            self.overview.set(f"{state}  •  {retention}  •  every {p.get('interval',10)} minutes\n\nSource: {v.get('source') or 'Recovery only'}\nRepository: {v['repo']}\n\nChecked: {fmt(r.get('last_success'))}\nLast change saved: {fmt(r.get('last_change'))}\nNext check: {fmt(r.get('next_due')) if not p.get('paused') and v.get('source') else 'Paused / recovery only'}\nVersions: {r.get('count',0)}   |   Free space: {bytestr(r['free_space']) if r.get('free_space') is not None else '—'}\nIntegrity check: {fmt(r.get('last_verify'))}\n"+(f"\nLast issue: {r['error']}" if r.get('error') else ''))
            self.interval.set(str(p.get('interval',10)))
            self.retention_label.configure(text=retention+(f" • Removal not before {fmt(p.get('eligible_after'))}" if p.get('eligible_after') else ''))
        self.bar.configure(text='Ready • Agent connected' if not r.get('locked') else 'Agent connected • unlock the repository')
    def prompt_password(self,confirm=False):
        pw=simpledialog.askstring('Repository password','Enter the repository password. Save it separately; it cannot be reset.',show='•',parent=self.root)
        if not pw:return None
        if confirm and pw!=simpledialog.askstring('Confirm password','Repeat the password:',show='•',parent=self.root):messagebox.showerror('Password mismatch','Passwords did not match.');return None
        remember=os.name=='nt' and messagebox.askyesno('Unattended checks','Store the password using Windows user-scoped encryption for checks after login?')
        return {'password':pw,'remember':remember}
    def unlock(self):
        p=self.prompt_password()
        if p:self.action('unlock',lambda _:self.refresh(),**p)
    def enroll(self):
        if self.status_data.get('vault'):messagebox.showinfo('Already enrolled','Use a separate profile to enroll another vault.');return
        src=filedialog.askdirectory(title='Choose the local vault'); 
        if not src:return
        def inspected(info):
            dst=filedialog.askdirectory(title='Choose an empty backup folder outside the vault and sync tree')
            if not dst:return
            n=simpledialog.askinteger('Check interval','Minutes between checks (1–1440):',initialvalue=10,minvalue=1,maxvalue=1440,parent=self.root)
            if n is None:return
            prompt=f"Source: {info['path']}\n{info['files']} files • {bytestr(info['bytes'])}\nBackup location: {dst}\nEvery {n} minutes • Keep forever\n\nUse a locally mirrored vault. A separate physical drive is recommended. Files changed and reverted between checks may not be captured.\n\nContinue?"
            if not info['obsidian']:prompt+='\nNo .obsidian folder was found.'
            if not messagebox.askyesno('Confirm protection',prompt):return
            pw=self.prompt_password(True)
            if not pw:return
            self.action('unlock',lambda _:self.action('enroll',lambda r:(messagebox.showinfo('First check',str(r['state']).title()+' — first restore verification performed for a complete backup.'),self.refresh()),source=src,repo=dst,interval=n),**pw)
        self.action('inspect',inspected,source=src)
    def open_existing(self):
        if self.status_data.get('vault'):messagebox.showinfo('Already enrolled','Open a separate profile for recovery-only access.');return
        repo=filedialog.askdirectory(title='Select existing restic repository')
        if not repo:return
        pw=self.prompt_password()
        if pw:self.action('unlock',lambda _:self.action('open_existing',lambda _:self.browse(),repo=repo),**pw)
    def make_history(self):
        top=ttk.Frame(self.history);top.pack(fill='x',pady=(0,9))
        ttk.Button(top,text='Refresh',command=self.browse).pack(side='left')
        ttk.Button(top,text='← Newer',command=lambda:self.page(-50)).pack(side='left',padx=5)
        ttk.Button(top,text='Older →',command=lambda:self.page(50)).pack(side='left')
        ttk.Button(top,text='Recover selected',command=lambda:self.export(False),style='Accent.TButton').pack(side='right')
        ttk.Button(top,text='Recover entire vault',command=lambda:self.export(True)).pack(side='right',padx=5)
        self.crumb=ttk.Label(self.history,text='Select a version',style='Sub.TLabel');self.crumb.pack(fill='x',pady=(0,8))
        split=ttk.Panedwindow(self.history,orient='horizontal');split.pack(fill='both',expand=True)
        f1=ttk.Frame(split);f2=ttk.Frame(split);f3=ttk.Frame(split)
        split.add(f1,weight=1);split.add(f2,weight=2);split.add(f3,weight=3)
        ttk.Label(f1,text='Versions',font=('Segoe UI',11,'bold')).pack(anchor='w')
        self.list=ttk.Treeview(f1,show='tree',selectmode='browse');self.list.pack(fill='both',expand=True);self.list.bind('<<TreeviewSelect>>',self.choose_snapshot)
        ttk.Label(f2,text='Original folders and files',font=('Segoe UI',11,'bold')).pack(anchor='w')
        self.tree=ttk.Treeview(f2,columns=('size',),show='tree headings',selectmode='extended');self.tree.heading('#0',text='Path');self.tree.heading('size',text='Size');self.tree.column('size',width=70,stretch=False);self.tree.pack(fill='both',expand=True);self.tree.bind('<<TreeviewSelect>>',self.choose_path)
        opts=ttk.Frame(f3);opts.pack(fill='x')
        ttk.Button(opts,text='Changes',command=self.show_changes).pack(side='left')
        ttk.Button(opts,text='File history',command=self.show_file_history).pack(side='left')
        ttk.Button(opts,text='Compare',command=self.compare).pack(side='left')
        self.preview=tk.Text(f3,wrap='none',font=('Consolas',10),bg=WHITE,fg=INK,relief='flat',padx=10,pady=10);self.preview.pack(fill='both',expand=True,pady=(5,0));self.preview.configure(state='disabled')
    def browse(self):
        self.tabs.select(self.history);self.offset=0;self.load_page()
    def page(self,n):
        next_offset=max(0,self.offset+n)
        self.offset=next_offset;self.load_page()
    def load_page(self):
        def display(r):
            self.snapshots=r['items'];self.list.delete(*self.list.get_children())
            for x in self.snapshots:self.list.insert('', 'end',iid=x['id'],text=fmt(x['engine_time'])+' • '+x['status'])
            if self.snapshots:self.list.selection_set(self.snapshots[0]['id']);self.choose_snapshot()
            else:self.set_preview('No snapshots on this page.')
        self.action('snapshots',display,offset=self.offset)
    def choose_snapshot(self,event=None):
        sel=self.list.selection()
        if not sel:return
        sid=sel[0]
        if self.sid and self.sid!=sid:self.prev_id=self.sid
        self.sid=sid;self.selected=None;self.set_preview('Choose a file to preview.')
        def display(entries):
            self.entries=entries;self.tree.delete(*self.tree.get_children())
            for p in sorted(entries,key=lambda p:(p.count('/'),p)):
                d=entries[p];parent=p.rpartition('/')[0]
                if parent and not self.tree.exists(parent):continue
                self.tree.insert(parent,'end',iid=p,text=p.rsplit('/',1)[-1],values=(bytestr(d['size']) if d['type']=='file' else '',))
            self.crumb.configure(text='Version '+sid[:12]+' • '+next((fmt(x['engine_time']) for x in self.snapshots if x['id']==sid),''))
        self.action('tree',display,id=sid)
    def choose_path(self,event=None):
        paths=self.tree.selection()
        if len(paths)!=1:self.selected=None;return
        p=paths[0];self.selected=p;self.crumb.configure(text='Version '+self.sid[:12]+' / '+p)
        if self.entries[p]['type']=='dir':self.set_preview('Folder • select Recover selected to export.');return
        self.action('preview',lambda r:self.set_preview((r.get('summary','')+'\n\n' if r.get('summary') else '')+r['text']),id=self.sid,path=p)
    def set_preview(self,s):
        self.preview.configure(state='normal');self.preview.delete('1.0','end');self.preview.insert('1.0',s);self.preview.configure(state='disabled')
    def show_changes(self):
        if self.sid:self.action('changes',lambda r:self.set_preview('\n'.join(x['kind'].upper()+'  '+x['path'] for x in r) or 'No changes'),id=self.sid)
    def show_file_history(self):
        if self.selected:self.action('history',lambda r:self.set_preview('\n'.join(fmt(x['engine_time'])+'  '+x['kind']+'  '+x['id'][:12] for x in r) or 'No indexed history'),path=self.selected)
    def compare(self):
        if not self.sid or not self.selected or not self.prev_id:
            self.set_preview('Select a previous version, then a second version and a file to compare.');return
        older,newer,path=self.prev_id,self.sid,self.selected
        def left(a):
            def right(b):
                x,y=a['text'],b['text']
                if len(x)+len(y)>200000 or len(x.splitlines())+len(y.splitlines())>2500:self.set_preview('Diff is too large; use safe exports.');return
                self.set_preview(''.join(difflib.unified_diff(x.splitlines(True),y.splitlines(True),fromfile=older[:12],tofile=newer[:12])) or 'No text difference.')
            self.action('preview',right,id=newer,path=path)
        self.action('preview',left,id=older,path=path)
    def export(self,whole):
        if not self.sid:return
        sel=None if whole else list(self.tree.selection())
        if not whole and not sel:return
        dest=filedialog.askdirectory(title='Choose a separate recovery destination')
        if not dest:return
        state=next((x['status'] for x in self.snapshots if x['id']==self.sid),'unknown')
        if not messagebox.askyesno('Recover a copy',f"Snapshot: {self.sid[:12]} ({state})\nDestination: {dest}\nSelection: {'Entire vault' if whole else ', '.join(sel)}\nThis version is restored privately in full, verified, and copied into a new folder. Current notes remain unchanged. Continue?"):return
        self.action('export',lambda p:messagebox.showinfo('Recovered and verified',p),id=self.sid,parent=dest,selection=sel)
    def make_settings(self):
        ttk.Label(self.settings,text='Backup preferences',style='Hero.TLabel').pack(anchor='w',pady=(0,16))
        row=ttk.Frame(self.settings);row.pack(fill='x',pady=6)
        ttk.Label(row,text='Check every (minutes):').pack(side='left');self.interval=tk.StringVar(value='10')
        ttk.Entry(row,textvariable=self.interval,width=8).pack(side='left',padx=8)
        ttk.Button(row,text='Save interval',command=self.save_interval).pack(side='left')
        row=ttk.Frame(self.settings);row.pack(fill='x',pady=12)
        for label,m in [('Pause 15 min',15),('Pause 1 hour',60),('Pause until resumed',None)]:
            ttk.Button(row,text=label,command=lambda m=m:self.action('pause',lambda _:self.refresh(),minutes=m)).pack(side='left',padx=(0,5))
        ttk.Button(row,text='Resume',command=lambda:self.action('resume',lambda _:self.refresh())).pack(side='left')
        self.retention_label=ttk.Label(self.settings,text='Keep forever',font=('Segoe UI',14,'bold'));self.retention_label.pack(anchor='w',pady=(22,6))
        ttk.Label(self.settings,text='Forever never expires snapshots. Optional expiry protects the newest snapshot and cutoff boundary.\nChanging back to Forever cannot reclaim deleted versions. A confirmed policy has a 24-hour grace period.',wraplength=940,justify='left',style='Sub.TLabel').pack(anchor='w')
        row=ttk.Frame(self.settings);row.pack(fill='x',pady=10)
        ttk.Button(row,text='Keep forever / cancel expiry',command=lambda:self.action('forever',lambda _:self.refresh())).pack(side='left',padx=(0,8))
        ttk.Button(row,text='Preview finite retention',command=self.retention).pack(side='left')
        row=ttk.Frame(self.settings);row.pack(fill='x',pady=(22,10))
        ttk.Button(row,text='Verify repository',command=lambda:self.action('verify',lambda _:messagebox.showinfo('Verified','Structural check passed.'),full=False)).pack(side='left')
        ttk.Button(row,text='Full data verification',command=lambda:self.action('verify',lambda _:messagebox.showinfo('Verified','Full stored-data check passed.'),full=True)).pack(side='left',padx=8)
        if os.name=='nt':
            startup=ttk.Frame(self.settings);startup.pack(fill='x',pady=5)
            ttk.Button(startup,text='Start at Windows login',command=lambda:self.action('startup',lambda _:messagebox.showinfo('Startup','Enabled for this Windows account.'),enabled=True)).pack(side='left')
            ttk.Button(startup,text='Disable login startup',command=lambda:self.action('startup',lambda _:messagebox.showinfo('Startup','Disabled.'),enabled=False)).pack(side='left',padx=8)
        ttk.Button(self.settings,text='Quit background agent',command=self.quit_agent).pack(anchor='w',pady=10)
    def save_interval(self):
        try:n=int(self.interval.get())
        except ValueError:messagebox.showerror('Invalid interval','Enter a whole number from 1–1440.');return
        self.action('interval',lambda _:self.refresh(),minutes=n)
    def retention(self):
        n=simpledialog.askinteger('Retention','Keep for how many days? (1–36500)',minvalue=1,maxvalue=36500,parent=self.root)
        if n is None:return
        def preview(p):
            dates='\n'.join(fmt(x['time'])+' · '+x['id'][:12] for x in p['affected'][:10])
            if len(p['affected'])>10:dates+='\n… and '+str(len(p['affected'])-10)+' more'
            if messagebox.askyesno('Confirm irreversible expiry',f"Repository: {self.status_data.get('vault',{}).get('repo')}\nKeep for {n} days.\n{len(p['ids'])} existing versions eligible, boundary protected.\n{dates}\nApplies to future versions too. Actual eligible set is recalculated at execution. First deletion cannot occur for 24 hours.\n\nEnable this policy?"):
                self.action('retention_apply',lambda _:self.refresh(),plan_id=p['id'])
        self.action('retention_preview',preview,days=n)
    def quit_agent(self):
        if messagebox.askyesno('Stop protection','No checks will run until the agent is restarted. Stop now?'):self.action('quit',lambda _:self.root.destroy())

def launch(profile,exe):
    profile.mkdir(parents=True,exist_ok=True,mode=0o700)
    try:rpc(profile,'status')
    except Exception:
        command=([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,'-m','vault_history'])+['--agent','--profile',str(profile),'--engine',str(exe)]
        subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),start_new_session=os.name!='nt')
        for _ in range(30):
            try:rpc(profile,'status');break
            except Exception:time.sleep(.1)
    root=tk.Tk();Window(root,profile,exe);root.mainloop()
