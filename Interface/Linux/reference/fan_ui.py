"""Fan Lab UI. Explicit start, supervised lease, no curve writes."""
import json, time, os, tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from status_led import Lamp, fan_lamps
BG='#202529'; PANEL='#2b3237'; FG='#e5eaeb'; MUTED='#a2afb5'; GREEN='#a1d869'; RED='#f37668'; AMBER='#e7ae69'; BLUE='#78bce9'
HELPER='/usr/local/bin/gamin-fanlab'; STATUS=Path('/run/gamin-fanlab/status.json'); PREF=Path.home()/'.config/gamin-thermal/fanlab.json'
class FanLab:
    def __init__(self, parent, root, admin, bypass):
        self.root,self.admin,self.bypass=root,admin,bypass; self.pending=None; self.session=None; self.next=0; self.started=0; self.last_error=''; self.stopping=False
        self.frame=tk.Frame(parent,bg=PANEL); self.frame.pack(fill='x',padx=12,pady=8)
        def label(text,**kw): return tk.Label(self.frame,text=text,bg=PANEL,fg=kw.pop('fg',FG),**kw)
        label('FAN LAB / EXPERIMENTAL',font=('DejaVu Sans',15,'bold'),fg=AMBER).pack(anchor='w',padx=12,pady=(10,3))
        label('Solo AUTO / MAX / SMART · Sin escritura de curvas',fg=MUTED).pack(anchor='w',padx=12)
        self.bars=[]
        for i in (1,2):
            row=tk.Frame(self.frame,bg=PANEL); row.pack(fill='x',padx=12,pady=3)
            tk.Label(row,text=f'FAN 0{i}',bg=PANEL,fg=MUTED).pack(side='left')
            val=tk.Label(row,text='— RPM',bg=PANEL,fg=BLUE,width=12); val.pack(side='right')
            bar=tk.Canvas(row,bg=PANEL,height=14,highlightthickness=0,width=180); bar.pack(side='left',fill='x',expand=True,padx=8); self.bars.append((bar,val))
        row=tk.Frame(self.frame,bg=PANEL); row.pack(fill='x',padx=12,pady=4)
        self.mode_lamps=[Lamp(row,n) for n in ('AUTO','MAX','SMART')]
        for lamp in self.mode_lamps: lamp.pack(side='left',expand=True)
        self.state=label('AUTO',fg=GREEN,font=('DejaVu Sans',12,'bold')); self.state.pack(pady=4)
        try: d=json.loads(PREF.read_text())
        except (OSError,ValueError): d={}
        if not isinstance(d,dict): d={}
        def val(k,default,lo,hi):
            v=d.get(k); return v if type(v) is int and lo<=v<=hi else default
        self.cpu=tk.IntVar(value=val('cpu',85,65,90)); self.gpu=tk.IntVar(value=val('gpu',80,60,85)); self.hyst=tk.IntVar(value=val('hyst',5,3,15)); self.inputs=[]
        for title,var,lo,hi in [('Activación CPU (°C)',self.cpu,65,90),('Activación GPU (°C)',self.gpu,60,85),('Histéresis (°C)',self.hyst,3,15)]:
            row=tk.Frame(self.frame,bg=PANEL); row.pack(fill='x',padx=12)
            tk.Label(row,text=title,bg=PANEL,fg=FG).pack(side='left')
            w=tk.Spinbox(row,from_=lo,to=hi,textvariable=var,width=5); w.pack(side='right'); self.inputs.append(w)
        self.threshold=label('',fg=MUTED); self.threshold.pack(pady=3)
        row=tk.Frame(self.frame,bg=PANEL); row.pack(fill='x',padx=10,pady=5)
        self.auto=ttk.Button(row,text='AUTO / RESTORE',command=self.stop); self.auto.pack(side='left',expand=True,fill='x',padx=2)
        self.max=ttk.Button(row,text='MAX COOLING',command=lambda:self.start('max')); self.max.pack(side='left',expand=True,fill='x',padx=2)
        self.smart=ttk.Button(row,text='SMART COOLING',command=lambda:self.start('smart')); self.smart.pack(side='left',expand=True,fill='x',padx=2)
        ttk.Button(self.frame,text='EMERGENCY RESTORE',command=self.stop).pack(fill='x',padx=12,pady=3)
        self.note=label('Sesión supervisada: máximo 15 minutos. Las curvas permanecen intactas.',fg=MUTED,wraplength=580,justify='left'); self.note.pack(anchor='w',padx=12,pady=(4,9))
        self.curves=label('Curvas personalizadas: no disponibles para escritura.',fg=MUTED); self.curves.pack(anchor='w',padx=12,pady=(0,9))
        self.tick()
    def settings(self):
        a,b,c=self.cpu.get(),self.gpu.get(),self.hyst.get()
        if not (65<=a<=90 and 60<=b<=85 and 3<=c<=15): raise ValueError('Invalid thresholds')
        return a,b,c
    def save(self):
        a,b,c=self.settings(); PREF.parent.mkdir(parents=True,exist_ok=True); fd,n=tempfile.mkstemp(dir=PREF.parent)
        try:
            with os.fdopen(fd,'w') as f: json.dump(dict(cpu=a,gpu=b,hyst=c),f)
            os.replace(n,PREF)
        finally:
            if os.path.exists(n): os.unlink(n)
    def send(self,*a): self.pending=self.admin.action(HELPER,a)
    def start(self,mode):
        if self.pending or self.session or self.bypass(): return
        try:
            self.save(); a,b,c=self.settings()
            if not messagebox.askyesno('Fan Lab','Activar control experimental supervisado? Mantén el equipo vigilado. La sesión termina en 15 minutos o al perder la interfaz.'): return
            self.last_error=''; self.session=(mode,str(a),str(b),str(c)); self.started=time.monotonic(); self.next=self.started+8; self.send('start',*self.session)
        except Exception as e: self.last_error=str(e)
    def stop(self):
        self.session=None; self.stopping=True
        if not self.pending:
            self.send('auto'); self.stopping=False
    def tick(self):
        try:
            now=time.monotonic()
            if self.pending and self.pending.poll() is not None:
                code=self.pending.poll(); out,err=self.pending.communicate(); self.pending=None
                if code: self.session=None; self.last_error=err or out or 'Fan Lab failed'
                if self.stopping: self.send('auto'); self.stopping=False
            if self.session and (self.bypass() or now-self.started>=900): self.stop()
            if self.session and not self.pending and now>=self.next:
                # Never trigger a new authorization automatically.
                if self.admin.p is None or self.admin.p.poll() is not None: self.session=None
                else: self.send('renew',*self.session); self.next=now+8
            try: d=json.loads(STATUS.read_text())
            except (OSError,ValueError): d={}
            if not isinstance(d,dict): d={}
            if d.get('state')=='FAULT': self.session=None; self.last_error=d.get('error','Fault')
            rpm=[]
            for h in Path('/sys/class/hwmon').glob('hwmon*'):
                try:
                    if (h/'name').read_text().strip()=='legion_hwmon': rpm=[int((h/f'fan{i}_input').read_text()) for i in (1,2)]; break
                except (OSError,ValueError): pass
            for i,(bar,v) in enumerate(self.bars):
                n=rpm[i] if len(rpm)==2 else None; v.config(text=f'{n} RPM' if n is not None else '— RPM'); bar.delete('all'); w=max(180,bar.winfo_width())/24
                for j in range(24): bar.create_rectangle(j*w+1,2,(j+1)*w-1,12,fill=BLUE if n is not None and (j+.5)/24<=n/5659 else BG,outline='')
            auto_verified=False
            try:
                root=Path('/sys/module/legion_laptop')
                dirs=[p for p in (root/'drivers/platform:legion').glob('*') if (p/'fan_fullspeed').is_file()]
                auto_verified=(len(dirs)==1 and len(rpm)==2 and d.get('state')=='AUTO' and d.get('running') is False and all((dirs[0]/n).read_text().strip()=='0' for n in ('fan_fullspeed','fan_maxspeed','lockfancontroller')))
            except OSError: pass
            for lamp,level in zip(self.mode_lamps,fan_lamps(d,now,auto_verified,bool(self.pending or self.stopping),self.bypass())): lamp.set(level)
            status=d.get('state','—')
            self.state.config(text=('BYPASS · ' if self.bypass() else '')+status,fg=RED if status=='FAULT' else AMBER if status=='MAX' else GREEN)
            supported=Path('/usr/local/lib/gamin-thermal/legion-laptop.ko').is_file() and len(rpm)==2
            allowed=supported and not self.bypass() and not self.session and not self.pending and status!='FAULT'
            for w in [self.max,self.smart]: w.config(state='normal' if allowed else 'disabled')
            for w in self.inputs: w.config(state='disabled' if self.session or self.pending else 'normal')
            try:
                a,b,c=self.settings(); self.threshold.config(text=f'AUTO ≤ CPU {a-c} °C / GPU {b-c} °C · MAX ≥ CPU {a} °C / GPU {b} °C')
            except (ValueError,tk.TclError): pass
            self.note.config(text=self.last_error or ('Driver no disponible o kernel cambiado; consultar diagnóstico.' if not supported else 'Sesión supervisada: máximo 15 minutos. Las curvas permanecen intactas.'),fg=RED if self.last_error else MUTED)
        except Exception as e:
            self.session=None; self.last_error=str(e)
            for lamp in self.mode_lamps: lamp.set('wait')
        finally: self.root.after(1000,self.tick)
