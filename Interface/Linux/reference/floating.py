"""Read-only desktop overlay. Shares the host's samples, never accesses hardware."""
import tkinter as tk
import json, math, os, tempfile
from pathlib import Path

BG='#202529'; FG='#e5eaeb'; MUTED='#a2afb5'; GREEN='#a1d869'; AMBER='#e7ae69'; RED='#f37668'

class FloatingMeters:
    def __init__(self, root, specs, prefs, restore, tr=lambda s:s):
        self.root=root; self.specs=specs; self.prefs=Path(prefs); self.restore=restore; self.tr=tr
        self.win=None; self.rows={}; self.samples={}; self.drag=None; self.opacity_ok=True
        try: data=json.loads(self.prefs.read_text(encoding='utf-8')); assert isinstance(data,dict)
        except (OSError,ValueError,AssertionError): data={}
        try: self.alpha=max(.25,min(1.,float(data.get('opacity',.9))))
        except (ValueError,TypeError): self.alpha=.9
        self.top=data.get('top',True) is not False
        selected=data.get('selected',list(specs)); self.selected=[k for k in specs if isinstance(selected,list) and k in selected] or list(specs)
        self.pos=data.get('position'); self.save_job=None; self.resize_start=None
        try: self.scale=max(.65,min(2.5,float(data.get('scale',1))))
        except (TypeError,ValueError): self.scale=1.
        self.orientation=data.get('orientation') if data.get('orientation') in ('vertical','horizontal') else 'vertical'
    @property
    def visible(self): return self.win is not None and self.win.state()!='withdrawn'
    def save(self):
        self.save_job=None
        if self.win is not None and self.visible:
            self.pos=[self.win.winfo_x(),self.win.winfo_y()]
        try:
            self.prefs.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.prefs.parent,delete=False) as f:
                p=f.name; json.dump({'opacity':self.alpha,'top':self.top,'selected':self.selected,'position':self.pos,'scale':self.scale,'orientation':self.orientation},f)
            try: os.replace(p,self.prefs)
            finally:
                if os.path.exists(p): os.unlink(p)
        except OSError: pass
    def apply(self):
        try:
            self.win.attributes('-alpha',self.alpha)
        except tk.TclError: self.opacity_ok=False
        try: self.win.attributes('-topmost',self.top)
        except tk.TclError: pass
    def show(self):
        if self.win is None:
            w=self.win=tk.Toplevel(self.root); w.withdraw(); w.title('Gamín · HUD'); w.configure(bg=BG); w.overrideredirect(True)
            outer=tk.Frame(w,bg=BG,highlightbackground='#56636a',highlightthickness=1); outer.pack(fill='both',expand=True)
            head=tk.Frame(outer,bg='#30383d'); head.pack(fill='x')
            title=self.title_label=tk.Label(head,text='GAMÍN  /  HUD',fg=AMBER,bg='#30383d',font=('TkDefaultFont',10,'bold')); title.pack(side='left',padx=8,pady=5)
            for txt,cmd in [('×',self.restore),('⋯',lambda:self.menu_at(w.winfo_pointerx(),w.winfo_pointery()))]:
                tk.Button(head,text=txt,command=cmd,fg=FG,bg='#30383d',activebackground='#465057',activeforeground=FG,relief='flat',borderwidth=0,padx=8,takefocus=False).pack(side='right')
            self.body=tk.Frame(outer,bg=BG); self.body.pack(fill='both',expand=True,padx=8,pady=5)
            self.bind_drag(title); self.bind_drag(head); self.bind_drag(self.body); self.bind_drag(outer)
            foot=tk.Frame(outer,bg=BG); foot.pack(fill='x')
            grip=tk.Label(foot,text='◢',bg=BG,fg=MUTED,cursor='bottom_right_corner'); grip.pack(side='right',padx=3)
            grip.bind('<ButtonPress-1>',self.resize_begin); grip.bind('<B1-Motion>',self.resize_move); grip.bind('<ButtonRelease-1>',self.resize_end)
            grip.bind('<Button-3>',lambda e:self.menu_at(e.x_root,e.y_root))
            w.bind('<Escape>',lambda e:self.restore()); w.protocol('WM_DELETE_WINDOW',self.restore)
            self.rebuild(); w.update_idletasks()
            sw=w.winfo_screenwidth(); sh=w.winfo_screenheight(); ww=w.winfo_reqwidth(); wh=w.winfo_reqheight()
            try:
                x,y=map(int,self.pos); assert 0<=x<sw-40 and 0<=y<sh-35
            except (ValueError,TypeError,AssertionError): x=max(0,sw-ww-24); y=55
            w.geometry(f'{x:+d}{y:+d}'); self.fit(); self.apply()
        self.win.deiconify(); self.apply(); self.win.lift(); self.update(self.samples)
    def hide(self):
        if self.visible: self.save(); self.win.withdraw()
    def bind_drag(self,w):
        w.bind('<ButtonPress-1>',self.start_drag); w.bind('<B1-Motion>',self.move); w.bind('<ButtonRelease-1>',self.end_drag)
        w.bind('<Double-Button-1>',lambda e:self.restore()); w.bind('<Button-3>',lambda e:self.menu_at(e.x_root,e.y_root))
    def start_drag(self,e): self.drag=(e.x_root-self.win.winfo_x(),e.y_root-self.win.winfo_y())
    def move(self,e):
        if self.drag:
            x=max(0,min(self.win.winfo_screenwidth()-45,e.x_root-self.drag[0])); y=max(0,min(self.win.winfo_screenheight()-35,e.y_root-self.drag[1]))
            self.win.geometry(f'{x:+d}{y:+d}')
    def end_drag(self,e): self.drag=None; self.save()
    def resize_begin(self,e):
        self.resize_start=(e.x_root,e.y_root,self.win.winfo_width(),self.win.winfo_height(),self.scale)
    def resize_move(self,e):
        if not self.resize_start: return
        x,y,w,h,scale=self.resize_start
        dx=(e.x_root-x)/max(w,1); dy=(e.y_root-y)/max(h,1)
        delta=dx if abs(dx)>=abs(dy) else dy
        self.set_scale(round(scale*(1+delta)*20)/20,save=False)
    def resize_end(self,e): self.resize_start=None; self.save()
    def set_scale(self,n,save=True):
        n=max(.65,min(2.5,float(n)))
        if abs(n-self.scale)>.001:
            self.scale=n; self.rebuild(); self.fit()
        if save:self.save()
    def fit(self):
        self.win.update_idletasks()
        ww=self.win.winfo_reqwidth(); wh=self.win.winfo_reqheight()
        sw=self.win.winfo_screenwidth(); sh=self.win.winfo_screenheight()
        if (ww>sw or wh>sh) and self.scale>.65:
            self.scale=max(.65,self.scale*min(sw/ww,sh/wh)*.96); self.rebuild(); self.win.update_idletasks(); ww=self.win.winfo_reqwidth(); wh=self.win.winfo_reqheight()
        x=max(0,min(self.win.winfo_x(),sw-ww)); y=max(0,min(self.win.winfo_y(),sh-wh))
        self.win.geometry(f'{x:+d}{y:+d}')
    def set_orientation(self,value): self.orientation=value; self.rebuild(); self.fit(); self.save()
    def set_alpha(self,n): self.alpha=n; self.apply(); self.save()
    def toggle_top(self): self.top=not self.top; self.apply(); self.save()
    def toggle_metric(self,k):
        if k in self.selected:
            if len(self.selected)==1:return
            self.selected.remove(k)
        else: self.selected=[i for i in self.specs if i in self.selected or i==k]
        self.rebuild(); self.fit(); self.save()
    def menu_at(self,x,y):
        m=tk.Menu(self.win,tearoff=0); t=self.tr
        m.add_command(label=t('Volver al panel'),command=self.restore); m.add_separator()
        a=tk.Menu(m,tearoff=0)
        for p in (25,40,60,75,90,100): a.add_command(label=('✓ ' if abs(self.alpha-p/100)<.001 else '  ')+str(p)+' %',command=lambda p=p:self.set_alpha(p/100))
        m.add_cascade(label=t('Opacidad') if self.opacity_ok else t('Opacidad')+' (N/D)',menu=a,state='normal' if self.opacity_ok else 'disabled')
        m.add_command(label=('✓ ' if self.top else '  ')+t('Siempre visible'),command=self.toggle_top)
        s=tk.Menu(m,tearoff=0)
        for k,(name,unit,color) in self.specs.items(): s.add_command(label=('✓ ' if k in self.selected else '  ')+t(name),command=lambda k=k:self.toggle_metric(k))
        m.add_cascade(label=t('Medidores'),menu=s)
        sizes=tk.Menu(m,tearoff=0)
        for pct in (65,80,100,125,150,175,200,250): sizes.add_command(label=('✓ ' if abs(self.scale-pct/100)<.001 else '  ')+f'{pct} %',command=lambda pct=pct:self.set_scale(pct/100))
        m.add_cascade(label=t('Tamaño'),menu=sizes)
        orient=tk.Menu(m,tearoff=0)
        for k,label in [('vertical','Vertical'),('horizontal','Horizontal')]: orient.add_command(label=('✓ ' if self.orientation==k else '  ')+t(label),command=lambda k=k:self.set_orientation(k))
        m.add_cascade(label=t('Orientación'),menu=orient)
        m.add_command(label=t('Restaurar tamaño'),command=lambda:self.set_scale(1))
        try: m.tk_popup(x,y)
        finally: m.grab_release()
    def rebuild(self):
        for w in self.body.winfo_children():w.destroy()
        self.rows={}
        scale=self.scale
        self.title_label.configure(font=('TkDefaultFont',max(7,round(10*scale)),'bold'))
        cols=1 if self.orientation=='vertical' else 2
        # Keep the overlay usable on small displays, even at maximum zoom.
        cols=min(cols,max(1,self.win.winfo_screenwidth()//max(1,round(265*scale))))
        for col in range(2): self.body.grid_columnconfigure(col,weight=1 if col<cols else 0)
        for i,k in enumerate(self.selected):
            name,unit,color=self.specs[k]; row=tk.Frame(self.body,bg=BG); row.grid(row=i//cols,column=i%cols,sticky='ew',pady=max(1,round(2*scale)),padx=4)
            l=tk.Label(row,text=self.tr(name),fg=MUTED,bg=BG,font=('TkDefaultFont',max(7,round(9*scale))),width=13,anchor='w'); l.pack(side='left')
            c=tk.Canvas(row,width=round(91*scale),height=max(7,round(12*scale)),bg=BG,highlightthickness=0); c.pack(side='left',padx=5)
            v=tk.Label(row,text='N/D',fg=FG,bg=BG,font=('TkDefaultFont',max(7,round(10*scale)),'bold'),width=9,anchor='e'); v.pack(side='right')
            self.rows[k]=(c,v)
            for w in (row,l,c,v): self.bind_drag(w)
        self.update(self.samples)
    def update(self,samples):
        self.samples=dict(samples)
        if not self.visible:return
        for k,(c,v) in self.rows.items():
            value,limit=self.samples.get(k,(None,95)); name,unit,color=self.specs[k]
            if not isinstance(value,(int,float)) or not math.isfinite(value) or value<0 or (unit=='°C' and not 0<value<=150) or (unit=='%' and value>100):value=None
            col=MUTED if value is None else (RED if value>=limit else AMBER if value>=limit-7 else GREEN) if unit=='°C' else color
            v.configure(text='N/D' if value is None else f'{value:.0f}{unit}',fg=col)
            c.delete('all'); ratio=0 if value is None else min(1,value/(limit if unit.strip()=='RPM' and limit>0 else 100))
            width=int(c.cget('width')); height=int(c.cget('height')); step=width/15
            for i in range(15):
                x=i*step; c.create_rectangle(x,1,x+step*.73,height-1,fill=col if value is not None and ratio>(i/15) else '#394349',outline='')
    def close(self):
        if self.visible:self.save()
        if self.win is not None:self.win.destroy();self.win=None
