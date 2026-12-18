"""Passive process monitor for Gamín Thermal Controller. Linux /proc and optional NVIDIA telemetry."""
import csv, math, os, shutil, subprocess, time, json, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk
import i18n

# This panel supports the five languages exposed by the host and is ready for the other three.
LANG={
'en':('Processes','Search','Pause','NVIDIA telemetry','Process','User','CPU %','RAM MiB','RAM %','Threads','Read MiB/s','Write MiB/s','GPU SM %','VRAM MiB','Device','Power W','GPU %','Waiting for sample','Processes: {}','N/D: unavailable. CPU % is normalized to all logical CPUs; RAM is RSS. GPU metrics depend on driver. Power is per device, not per process.','GPU telemetry may wake the discrete GPU.'),
'es':('Procesos','Buscar','Pausar','Telemetría NVIDIA','Proceso','Usuario','CPU %','RAM MiB','RAM %','Hilos','Lectura MiB/s','Escritura MiB/s','GPU SM %','VRAM MiB','Dispositivo','Potencia W','GPU %','Esperando muestra','Procesos: {}','N/D: no disponible. CPU % normalizado a todos los hilos; RAM es RSS. GPU depende del driver. Vatios por dispositivo, no por proceso.','La telemetría puede despertar la GPU dedicada.'),
'pt':('Processos','Buscar','Pausar','Telemetria NVIDIA','Processo','Usuário','CPU %','RAM MiB','RAM %','Threads','Leitura MiB/s','Escrita MiB/s','GPU SM %','VRAM MiB','Dispositivo','Potência W','GPU %','Aguardando amostra','Processos: {}','N/D: indisponível. CPU % normalizado para todos os núcleos lógicos; RAM é RSS. GPU depende do driver. Potência por dispositivo, não por processo.','A telemetria pode ativar a GPU dedicada.'),
'zh':('进程','搜索','暂停','NVIDIA 遥测','进程','用户','CPU %','RAM MiB','RAM %','线程','读取 MiB/s','写入 MiB/s','GPU SM %','VRAM MiB','设备','功率 W','GPU %','等待采样','进程数：{}','N/D：不可用。CPU % 按全部逻辑核心归一化；RAM 为 RSS。GPU 指标取决于驱动。功率按设备统计，而非进程。','遥测可能唤醒独立显卡。'),
'ja':('プロセス','検索','一時停止','NVIDIA テレメトリー','プロセス','ユーザー','CPU %','RAM MiB','RAM %','スレッド','読取 MiB/s','書込 MiB/s','GPU SM %','VRAM MiB','デバイス','電力 W','GPU %','サンプル待機中','プロセス数：{}','N/D：取得不可。CPU % は全論理CPUで正規化。RAM は RSS。GPU 指標はドライバーに依存。電力はデバイス単位。','計測により専用GPUが起動する場合があります。'),
'fr':('Processus','Rechercher','Pause','Télémétrie NVIDIA','Processus','Utilisateur','CPU %','RAM Mio','RAM %','Threads','Lecture Mio/s','Écriture Mio/s','GPU SM %','VRAM Mio','Périphérique','Puissance W','GPU %','Attente de mesure','Processus : {}','N/D : indisponible. CPU % normalisé sur tous les cœurs logiques ; RAM RSS. GPU selon le pilote. Puissance par périphérique, pas par processus.','La télémétrie peut réveiller le GPU dédié.'),
'ko':('프로세스','검색','일시 정지','NVIDIA 원격 측정','프로세스','사용자','CPU %','RAM MiB','RAM %','스레드','읽기 MiB/s','쓰기 MiB/s','GPU SM %','VRAM MiB','장치','전력 W','GPU %','샘플 대기 중','프로세스: {}','N/D: 사용 불가. CPU %는 전체 논리 CPU 기준, RAM은 RSS. GPU는 드라이버에 따라 다름. 전력은 장치별 측정값.','측정 시 외장 GPU가 활성화될 수 있습니다.'),
'hi':('प्रक्रियाएँ','खोजें','रोकें','NVIDIA टेलीमेट्री','प्रक्रिया','उपयोगकर्ता','CPU %','RAM MiB','RAM %','थ्रेड','पढ़ना MiB/s','लिखना MiB/s','GPU SM %','VRAM MiB','उपकरण','पावर W','GPU %','नमूने की प्रतीक्षा','प्रक्रियाएँ: {}','N/D: उपलब्ध नहीं। CPU % सभी लॉजिकल CPU पर सामान्यीकृत है; RAM RSS है। GPU आँकड़े ड्राइवर पर निर्भर हैं। पावर प्रति उपकरण है, प्रति प्रक्रिया नहीं।','टेलीमेट्री से समर्पित GPU जाग सकता है।')}
COLS=('pid','name','user','cpu','rss','ram','threads','read','write','gpu','vram')
MIB=1024**2

def number(x):
    try:
        v=float(x); return v if math.isfinite(v) and v>=0 else None
    except (ValueError,TypeError): return None

def parse_pmon(raw):
    """Returns metrics by PID; GPU SM is the max observed across devices, VRAM sums."""
    header=None; results={}; seen=set()
    for line in raw.splitlines():
        p=line.strip().split()
        if not p: continue
        if p[0]=='#':
            if 'pid' in p and 'sm' in p: header=p[1:]
            continue
        if header is None or len(p)<len(header): continue
        try: pid=int(p[header.index('pid')]); gpu=int(p[header.index('gpu')])
        except (ValueError,IndexError): continue
        if pid<=0 or (gpu,pid) in seen: continue
        seen.add((gpu,pid)); d=results.setdefault(pid,{'gpu':None,'vram':None})
        sm=number(p[header.index('sm')]); fb=number(p[header.index('fb')]) if 'fb' in header else None
        if sm is not None and sm<=100: d['gpu']=max(sm,d['gpu'] or 0)
        if fb is not None: d['vram']=(d['vram'] or 0)+fb
    return results

def run_nv(args):
    exe=shutil.which('nvidia-smi')
    if not exe: return ''
    try:
        p=subprocess.run([exe,*args],capture_output=True,text=True,timeout=4,env={**os.environ,'LC_ALL':'C'})
        return p.stdout if p.returncode==0 else ''
    except (OSError,subprocess.TimeoutExpired): return ''

def nv_sample():
    rows=parse_pmon(run_nv(['pmon','-s','um','-c','1']))
    # Compute memory fallback; no fabricated utilization for unknown PIDs.
    if not rows or any(r['vram'] is None for r in rows.values()):
        sums={}
        for rec in csv.reader(run_nv(['--query-compute-apps=pid,used_gpu_memory','--format=csv,noheader,nounits']).splitlines()):
            try:
                p=int(rec[0]); v=number(rec[1])
                if p>0 and v is not None: sums[p]=sums.get(p,0)+v
            except (ValueError,IndexError): pass
        for p,v in sums.items():
            d=rows.setdefault(p,{'gpu':None,'vram':None})
            if d['vram'] is None: d['vram']=v
    devices=[]
    for r in csv.reader(run_nv(['--query-gpu=index,name,power.draw,utilization.gpu,memory.used','--format=csv,noheader,nounits']).splitlines()):
        if len(r)==5: devices.append((f'NVIDIA {r[0].strip()} · {r[1].strip()}',number(r[2]),number(r[3]),number(r[4])))
    return rows,devices

def amd_devices():
    out=[]
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (h/'name').read_text().strip()!='amdgpu': continue
            dev=h/'device'; power=None
            for f in ('power1_average','power1_input'):
                try:
                    power=number((h/f).read_text()); power=power/1e6 if power is not None else None
                    if power is not None: break
                except OSError: pass
            def val(f):
                try: return number(f.read_text())
                except OSError: return None
            busy=val(dev/'gpu_busy_percent'); mem=val(dev/'mem_info_vram_used')
            out.append(('AMD · '+dev.resolve().name,power,busy,mem/MIB if mem is not None else None))
        except OSError: pass
    return out

def total_mem():
    try: return int(next(s.split()[1] for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemTotal:')))*1024
    except (OSError,StopIteration,ValueError): return None

def stat_fields(s):
    p=s.index('('); q=s.rindex(')'); f=s[q+2:].split()
    return s[p+1:q],int(f[11])+int(f[12]),int(f[17]),int(f[19]),max(0,int(f[21]))

def scan(previous, gpu_enabled):
    import pwd
    now=time.monotonic(); cur={}; rows=[]; ramtotal=total_mem(); users={}; ncpu=os.cpu_count() or 1
    ticks=os.sysconf('SC_CLK_TCK'); page=os.sysconf('SC_PAGE_SIZE')
    for p in Path('/proc').iterdir():
        if not p.name.isdecimal(): continue
        try:
            pid=int(p.name); name,cput,threads,start,rss=stat_fields((p/'stat').read_text(errors='replace')); uid=p.stat().st_uid
            if uid not in users:
                try: users[uid]=pwd.getpwuid(uid).pw_name
                except KeyError: users[uid]=str(uid)
            io={}
            try:
                for l in (p/'io').read_text().splitlines():
                    k,_,v=l.partition(':'); io[k]=int(v)
            except (OSError,ValueError): pass
            read=io.get('read_bytes'); write=io.get('write_bytes'); key=(pid,start)
            cur[key]=(now,cput,read,write); old=previous.get(key); cpu=rd=wr=None
            if old and now>old[0]:
                dt=now-old[0]; cpu=max(0,min(100,(cput-old[1])/ticks/dt/ncpu*100))
                def rate(v,o): return (v-o)/dt/MIB if v is not None and o is not None and v>=o else None
                rd=rate(read,old[2]); wr=rate(write,old[3])
            rows.append(dict(pid=pid,name=name,user=users[uid],cpu=cpu,rss=rss*page/MIB,ram=rss*page/ramtotal*100 if ramtotal else None,threads=threads,read=rd,write=wr,gpu=None,vram=None,start=start))
        except (OSError,ValueError,IndexError,OverflowError): continue
    devices=amd_devices()
    if gpu_enabled:
        nv,dev=nv_sample(); devices+=dev
        for row in rows:
            if row['pid'] not in nv: continue
            # Protect against PID reuse while GPU sampling.
            try:
                if stat_fields(Path(f"/proc/{row['pid']}/stat").read_text(errors='replace'))[3]==row['start']: row.update(nv[row['pid']])
            except (OSError,ValueError,IndexError): pass
    return cur,rows,devices

def ordered(rows,key,descending=True):
    available=[r for r in rows if r.get(key) is not None]; missing=[r for r in rows if r.get(key) is None]
    return sorted(available,key=lambda r:r[key].casefold() if isinstance(r[key],str) else r[key],reverse=descending)+missing

class ProcessPanel:
    def __init__(self,parent,root,notebook):
        self.parent=parent; self.root=root; self.nb=notebook; self.pool=ThreadPoolExecutor(max_workers=1); self.future=None; self.prev={}; self.rows=[]; self.devices=[]; self.sort='cpu'; self.desc=True; self.ds='watts'; self.dd=True; self.closed=False; self.last_lang=None; self.next_sample=0; self.was_visible=False
        self.cfg=Path.home()/'.config/gamin-thermal/processes.json'; pref={}
        try: pref=json.loads(self.cfg.read_text()); assert isinstance(pref,dict)
        except (OSError,ValueError,AssertionError): pref={}
        if pref.get('sort') in COLS: self.sort=pref['sort']; self.desc=bool(pref.get('desc',True))
        self.search=tk.StringVar(); self.paused=tk.BooleanVar(value=False); self.gpu=tk.BooleanVar(value=bool(pref.get('gpu',True)))
        bar=ttk.Frame(parent); bar.pack(fill='x',padx=8,pady=5)
        self.search_label=ttk.Label(bar); self.search_label.pack(side='left'); ttk.Entry(bar,textvariable=self.search,width=18).pack(side='left',padx=5,fill='x',expand=True)
        self.pause_btn=ttk.Checkbutton(bar,variable=self.paused,command=self.reset); self.pause_btn.pack(side='left',padx=4)
        self.gpu_btn=ttk.Checkbutton(bar,variable=self.gpu,command=self.gpu_changed); self.gpu_btn.pack(side='left',padx=4)
        style=ttk.Style(root); style.configure('Process.Treeview',background='#2b3237',fieldbackground='#2b3237',foreground='#e5eaeb',rowheight=23); style.map('Process.Treeview',background=[('selected','#465665')]); style.configure('Process.Treeview.Heading',background='#41494e',foreground='#e7ae69')
        body=ttk.Frame(parent); body.pack(fill='both',expand=True,padx=8)
        self.tree=ttk.Treeview(body,columns=COLS,show='headings',height=9,style='Process.Treeview'); self.tree.grid(row=0,column=0,sticky='nsew'); body.rowconfigure(0,weight=1); body.columnconfigure(0,weight=1)
        sy=ttk.Scrollbar(body,orient='vertical',command=self.tree.yview); sy.grid(row=0,column=1,sticky='ns'); sx=ttk.Scrollbar(body,orient='horizontal',command=self.tree.xview); sx.grid(row=1,column=0,sticky='ew'); self.tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        for k,w in zip(COLS,(60,145,85,65,82,65,65,100,100,85,85)):
            self.tree.column(k,width=w,minwidth=50,stretch=False,anchor='w' if k in ('name','user') else 'e'); self.tree.heading(k,command=lambda k=k:self.order(k))
        # GT-004: GPU visible en primera posicion
        self.tree.configure(displaycolumns=(
            'name', 'gpu', 'vram', 'cpu', 'rss',
            'pid', 'user', 'ram', 'threads',
            'read', 'write'
        ))
        for key, width in (
            ('name', 145),
            ('gpu', 75),
            ('vram', 85),
            ('cpu', 65),
            ('rss', 85),
            ('pid', 60)
        ):
            self.tree.column(
                key, width=width,
                minwidth=50, stretch=False
            )
        self.tree.tag_configure('hot',foreground='#e7ae69')
        self.status=ttk.Label(parent); self.status.pack(anchor='w',padx=8,pady=3)
        self.dt=ttk.Treeview(parent,columns=('device','watts','gpu','vram'),show='headings',height=3,style='Process.Treeview'); self.dt.pack(fill='x',padx=8)
        for k,w in zip(('device','watts','gpu','vram'),(225,90,80,100)):
            self.dt.column(k,width=w,minwidth=65,stretch=k=='device',anchor='w' if k=='device' else 'e'); self.dt.heading(k,command=lambda k=k:self.dev_order(k))
        self.note=ttk.Label(parent,wraplength=620,justify='left'); self.note.pack(fill='x',padx=8,pady=5); self.search.trace_add('write',lambda *_:self.render())
        self.translate(); self.render(); self.timer=root.after(350,self.poll)
    def tr(self): return LANG.get(getattr(i18n,'lang','en'),LANG['en'])
    def translate(self):
        l=self.tr(); self.last_lang=getattr(i18n,'lang','en'); self.nb.tab(self.parent,text=l[0]); self.search_label.configure(text=l[1]); self.pause_btn.configure(text=l[2]); self.gpu_btn.configure(text=l[3]); self.note.configure(text=l[19]+' '+l[20]);
        for k,t in zip(COLS,['PID',*l[4:14]]): self.tree.heading(k,text=t+(' ▼' if self.desc else ' ▲') if self.sort==k else t)
        for k,t in zip(('device','watts','gpu','vram'),[l[14],l[15],l[16],l[13]]): self.dt.heading(k,text=t+(' ▼' if self.dd else ' ▲') if self.ds==k else t)
    def save(self):
        try:
            self.cfg.parent.mkdir(parents=True,exist_ok=True); fd,p=tempfile.mkstemp(dir=self.cfg.parent)
            try:
                with os.fdopen(fd,'w') as f: json.dump({'sort':self.sort,'desc':self.desc,'gpu':self.gpu.get()},f)
                os.replace(p,self.cfg)
            finally:
                if os.path.exists(p): os.unlink(p)
        except OSError: pass
    def order(self,k): self.desc=not self.desc if k==self.sort else k not in ('name','user','pid'); self.sort=k; self.translate(); self.render(); self.save()
    def dev_order(self,k): self.dd=not self.dd if k==self.ds else k!='device'; self.ds=k; self.translate(); self.render()
    def reset(self): self.prev={}; self.next_sample=0
    def gpu_changed(self): self.save(); self.reset()
    @staticmethod
    def fmt(v): return 'N/D' if v is None else f'{v:.1f}' if isinstance(v,float) else str(v)
    def render(self):
        needle=self.search.get().casefold().strip(); rows=[r for r in self.rows if not needle or any(needle in str(r[k]).casefold() for k in ('name','user','pid'))]
        rows=ordered(rows,self.sort,self.desc); selected=self.tree.selection(); top=self.tree.yview()[0]; want=set(str(r['pid'])+':'+str(r['start']) for r in rows); existing=set(self.tree.get_children())
        for i in existing-want: self.tree.delete(i)
        for pos,r in enumerate(rows):
            iid=str(r['pid'])+':'+str(r['start']); values=[self.fmt(r[k]) for k in COLS]; tags=('hot',) if (r['cpu'] or 0)>=20 or (r['gpu'] or 0)>=80 else ()
            if iid in existing: self.tree.item(iid,values=values,tags=tags); self.tree.move(iid,'',pos)
            else: self.tree.insert('',pos,iid=iid,values=values,tags=tags)
        if selected and selected[0] in want: self.tree.selection_set(selected[0])
        self.tree.yview_moveto(top)
        for i in self.dt.get_children(): self.dt.delete(i)
        for d in ordered([dict(zip(('device','watts','gpu','vram'),r)) for r in self.devices],self.ds,self.dd): self.dt.insert('','end',values=[self.fmt(d[k]) for k in ('device','watts','gpu','vram')])
        l=self.tr(); self.status.configure(text=l[18].format(len(rows)) if self.rows else l[17])
    def visible(self): return self.root.state()=='normal' and self.nb.select()==str(self.parent)
    def poll(self):
        if self.closed: return
        active=self.visible() and not self.paused.get()
        if getattr(i18n,'lang','en')!=self.last_lang: self.translate(); self.render()
        if self.future and self.future.done():
            try:
                prev,rows,devices=self.future.result()
                if active and self.was_visible and self.sample_gpu==self.gpu.get(): self.prev,self.rows,self.devices=prev,rows,devices; self.render()
            except Exception: self.prev={}
            self.future=None
        if active and not self.was_visible: self.reset()
        if not active: self.prev={}
        if active and self.future is None and time.monotonic()>=self.next_sample:
            self.sample_gpu=self.gpu.get(); self.future=self.pool.submit(scan,self.prev,self.sample_gpu); self.next_sample=time.monotonic()+3
        self.was_visible=active; self.timer=self.root.after(350,self.poll)
    def close(self):
        self.closed=True; self.root.after_cancel(self.timer); self.pool.shutdown(wait=False,cancel_futures=True)
