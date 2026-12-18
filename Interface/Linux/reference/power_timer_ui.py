"""GT-008: independent system power timer, no thermal writes."""
import json, time, subprocess, shutil
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
HELPER='/usr/local/bin/gamin-thermal-scheduler'
UNIT='gamin-thermal-scheduled-power.timer'
RECORD=Path('/run/gamin-thermal-scheduler/schedule.json')
def deadline(mode,h,m,s,now=None):
    now=now or datetime.now()
    h,m,s=map(int,(h,m,s))
    if not 0<=m<=59 or not 0<=s<=59: raise ValueError('Minutos y segundos: 0 a 59')
    if mode=='clock':
        if not 0<=h<=23: raise ValueError('Hora: 0 a 23')
        d=now.replace(hour=h,minute=m,second=s,microsecond=0)
        if d<=now: d+=timedelta(days=1)
    else:
        if not 0<=h<=8760: raise ValueError('Horas: 0 a 8760')
        d=now+timedelta(hours=h,minutes=m,seconds=s)
    epoch=int(d.timestamp())
    if epoch-now.timestamp()<10: raise ValueError('Selecciona al menos 10 segundos')
    return epoch
class PowerTimer:
    def __init__(self,root,notebook):
        self.root=root; self.proc=None; self.active=None; self.record=None; self.last_check=0
        self.tab=ttk.Frame(notebook,padding=12); notebook.add(self.tab,text='Power Timer')
        self.action=tk.StringVar(value='poweroff'); self.mode=tk.StringVar(value='countdown')
        self.h=tk.StringVar(value='01'); self.m=tk.StringVar(value='00'); self.s=tk.StringVar(value='00')
        ttk.Label(self.tab,text='APAGADO / SUSPENSION PROGRAMADA',font=('DejaVu Sans',13,'bold')).pack(anchor='w',pady=(0,8))
        r=ttk.Frame(self.tab); r.pack(fill='x',pady=4)
        ttk.Radiobutton(r,text='Apagar',value='poweroff',variable=self.action).pack(side='left',padx=5)
        ttk.Radiobutton(r,text='Suspender',value='suspend',variable=self.action).pack(side='left',padx=5)
        r=ttk.Frame(self.tab); r.pack(fill='x',pady=4)
        ttk.Radiobutton(r,text='Cuenta regresiva',value='countdown',variable=self.mode,command=self.change_mode).pack(side='left',padx=5)
        ttk.Radiobutton(r,text='Hora local (24 h)',value='clock',variable=self.mode,command=self.change_mode).pack(side='left',padx=5)
        r=ttk.Frame(self.tab); r.pack(fill='x',pady=5)
        for label,var,maximum in [('Horas',self.h,8760),('Min',self.m,59),('Seg',self.s,59)]:
            ttk.Label(r,text=label).pack(side='left',padx=(6,3)); w=ttk.Spinbox(r,from_=0,to=maximum,textvariable=var,width=5); w.pack(side='left');
            if label=='Horas': self.hour_widget=w
        r=ttk.Frame(self.tab); r.pack(fill='x',pady=5)
        for n in (15,30,60,120): ttk.Button(r,text=f'{n} min',command=lambda n=n:self.quick(n)).pack(side='left',padx=3)
        r=ttk.Frame(self.tab); r.pack(fill='x',pady=6)
        self.start=ttk.Button(r,text='PROGRAMAR',command=self.schedule); self.start.pack(side='left',padx=4)
        self.cancel_btn=ttk.Button(r,text='CANCELAR',command=self.cancel); self.cancel_btn.pack(side='left',padx=4)
        self.status=ttk.Label(self.tab,text='Comprobando...',wraplength=600,justify='left'); self.status.pack(anchor='w',pady=5)
        self.remaining=ttk.Label(self.tab,text='--:--:--',font=('DejaVu Sans',22,'bold')); self.remaining.pack(anchor='w',pady=4)
        ttk.Label(self.tab,text='Independiente de BYPASS. Cerrar Gamín no cancela el temporizador. No sobrevive a un reinicio ni despierta el equipo. Guarda tus trabajos; no se comprueba si hay renders activos.',wraplength=600,justify='left').pack(anchor='w',pady=4)
        self.tick()
    def change_mode(self):
        if self.mode.get()=='clock':
            d=datetime.now()+timedelta(hours=1); self.h.set(f'{d.hour:02}'); self.m.set(f'{d.minute:02}'); self.s.set('00'); self.hour_widget.configure(to=23)
        else: self.hour_widget.configure(to=8760); self.h.set('01'); self.m.set('00'); self.s.set('00')
    def quick(self,n):
        self.mode.set('countdown'); self.hour_widget.configure(to=8760); self.h.set(str(n//60)); self.m.set(str(n%60)); self.s.set('00')
    def invoke(self,*args):
        if self.proc is not None: return
        if not shutil.which('pkexec'): messagebox.showerror('Power Timer','No se encuentra pkexec',parent=self.root); return
        try: self.proc=subprocess.Popen(['pkexec',HELPER,*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True); self.start.configure(state='disabled'); self.cancel_btn.configure(state='disabled')
        except OSError as e: messagebox.showerror('Power Timer',str(e),parent=self.root)
    def schedule(self):
        try: epoch=deadline(self.mode.get(),self.h.get(),self.m.get(),self.s.get())
        except (ValueError,OverflowError) as e: messagebox.showerror('Power Timer',str(e),parent=self.root); return
        action=self.action.get(); label='APAGAR' if action=='poweroff' else 'SUSPENDER'; when=datetime.fromtimestamp(epoch).strftime('%Y-%m-%d %H:%M:%S')
        if messagebox.askyesno('Confirmar accion',f'{label} el equipo el {when} (hora local).\nPuede interrumpir renders y trabajo sin guardar. ¿Programar?',parent=self.root): self.invoke('schedule',action,str(epoch))
    def cancel(self): self.invoke('cancel')
    def tick(self):
        if self.proc is not None and self.proc.poll() is not None:
            out,err=self.proc.communicate(); code=self.proc.returncode; self.proc=None; self.last_check=0
            if code: messagebox.showerror('Power Timer',err.strip() or out.strip() or 'Accion rechazada',parent=self.root)
        if time.monotonic()-self.last_check>=2 or not self.last_check:
            self.last_check=time.monotonic()
            try:
                p=subprocess.run(['/usr/bin/systemctl','show',UNIT,'-p','LoadState','-p','ActiveState'],text=True,capture_output=True,timeout=1)
                d=dict(x.split('=',1) for x in p.stdout.splitlines() if '=' in x); st=d.get('ActiveState'); self.active=False if d.get('LoadState')=='not-found' else st=='active' if p.returncode==0 and st in ('active','inactive','failed') else None
                self.record=json.loads(RECORD.read_text()) if self.active and RECORD.exists() else None
            except (OSError,ValueError,subprocess.TimeoutExpired): self.active=None; self.record=None
        if self.active and self.record:
            d=self.record; left=max(0,int(d['epoch']-time.time()+0.999)); h,r=divmod(left,3600); m,s=divmod(r,60)
            self.remaining.configure(text=f'{h:02}:{m:02}:{s:02}'); label='APAGAR' if d['action']=='poweroff' else 'SUSPENDER'; self.status.configure(text=f'{label} · {datetime.fromtimestamp(d["epoch"]):%Y-%m-%d %H:%M:%S}')
        else:
            self.remaining.configure(text='--:--:--'); self.status.configure(text='Sin temporizador activo' if self.active is False else 'Temporizador activo sin datos' if self.active else 'Estado sin verificar')
        self.start.configure(state='normal' if self.proc is None and self.active is False else 'disabled'); self.cancel_btn.configure(state='normal' if self.proc is None and self.active is not False else 'disabled')
        self.root.after(500,self.tick)
