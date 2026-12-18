"""GT-009: presentation only. No hardware controls or privileged commands."""
import colorsys, json, math, os, re, tempfile, weakref, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, colorchooser
from tkinter import font as tkfont

STOPS=('#2685ff','#00d9f5','#ffc04a','#ff822e','#ff4d42')
NAMES=('Azul','Cian','Ámbar','Naranja','Rojo')
DEFAULT=dict(mode='dynamic', source='CPU', cold=35, low=0, high=4, shift=0, span=0, fixed='#00d9f5', glow=75)
PREF=Path.home()/'.config/gamin-thermal/skin.json'

def clamp(v,a,b): return max(a,min(b,v))
def rgb(c): return tuple(int(c[i:i+2],16) for i in (1,3,5))
def mix(a,b,t): return '#'+''.join(f'{round(x+(y-x)*t):02x}' for x,y in zip(rgb(a),rgb(b)))
def normalize(d):
    d={**DEFAULT,**(d if isinstance(d,dict) else {})}
    for k,allowed in [('mode',('classic','dynamic','fixed')),('source',('CPU','NVIDIA','AMD','Máximo'))]:
        if d[k] not in allowed: d[k]=DEFAULT[k]
    for k,lo,hi in [('cold',0,80),('low',0,4),('high',0,4),('shift',-25,25),('span',0,100),('glow',0,100)]:
        try: d[k]=clamp(int(d[k]),lo,hi)
        except (TypeError,ValueError,OverflowError): d[k]=DEFAULT[k]
    d['low']=min(d['low'],d['high'])
    if not isinstance(d['fixed'],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',d['fixed']): d['fixed']=DEFAULT['fixed']
    return {k:d[k] for k in DEFAULT}

def limits(cfg,base):
    end=base+cfg['shift']; start=cfg['cold'] if not cfg['span'] else end-cfg['span']
    return min(start,end-1),end

def color_at(pos):
    p=clamp(pos,0,4); i=min(int(p),3); return mix(STOPS[i],STOPS[i+1],p-i)

def accent(cfg,t,base):
    if cfg['mode']=='classic': return None
    if cfg['mode']=='fixed': return cfg['fixed']
    if t is None or base is None: return None
    lo,hi=limits(cfg,base); ratio=clamp((t-lo)/(hi-lo),0,1)
    return color_at(cfg['low']+(cfg['high']-cfg['low'])*ratio)

def valid(v):
    try:
        v=float(v); return v if math.isfinite(v) and 0<v<130 else None
    except (ValueError,TypeError): return None

# Only presentation colors are translated. Semantic red/green/amber are not.
SURF={'#202529':0.00,'#2b3237':0.035,'#202427':0.015,'#39434a':0.12,'#394349':0.12,'#41494e':0.16,'#465057':0.18,'#49545b':0.18,'#465665':0.20,'#344453':0.10,'#343c42':0.08,'#657078':0.22,'#30383e':0.08,'#242a2e':0.02}
STYLE_NAMES=('.', 'TFrame','TLabel','TButton','TNotebook','TNotebook.Tab','TCombobox','TEntry','TSpinbox','TCheckbutton','TRadiobutton','Horizontal.TScale','Vertical.TScrollbar','Horizontal.TScrollbar','Treeview','Treeview.Heading','Process.Treeview','Process.Treeview.Heading','TLabelframe','TLabelframe.Label','TProgressbar','Horizontal.TProgressbar','TSeparator')
OPTIONS=('background','foreground','activebackground','activeforeground','highlightbackground','highlightcolor','selectbackground','selectforeground','insertbackground','buttonbackground','troughcolor','disabledforeground','readonlybackground','bordercolor','lightcolor','darkcolor','fieldbackground','arrowcolor','indicatorcolor','selectcolor')

def tint(c,a,opt='',decor=False):
    if not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c): return c
    c=c.lower()
    if c in SURF:
        return mix('#101112',a,.035+SURF[c]*1.25)
    r,g,b=rgb(c); h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255)
    if .47<=h<=.73 and s>=.16:
        # Dark blue surface vs bright blue decorative accent.
        return mix('#101112',a,clamp(v*.32,.05,.28)) if v<.53 else a
    if decor and c in ('#e7ae69','#ffdf9c'): return a
    return c


class ThermalSkin:
    """Read-only presentation. Does not call any administrative or hardware writers."""
    def __init__(self,root,nb,env,pref=None,auto=True):
        self.root,self.nb,self.env=root,nb,env
        self.pref=Path(pref) if pref else PREF
        try: self.cfg=normalize(json.loads(self.pref.read_text()))
        except (OSError,ValueError): self.cfg=normalize({})
        self.style=ttk.Style(root); self.native_theme=self.style.theme_use(); self.neon_theme='GaminAppearanceGT0093'
        self.native_style=nb.cget('style'); self.orig=weakref.WeakKeyDictionary(); self.current=None; self.last_valid=None; self.last_base=None
        self.last_key=None; self.art_keys={}; self.press=False; self.last_input=0.; self.pending=None; self.save_id=None; self.layout_on=False; self.last_walk=0.; self.last_info=None; self.closed=False
        self._make_theme()
        self.tab=ttk.Frame(nb,padding=12); nb.add(self.tab,text='Settings')
        self.mode=tk.StringVar(value=self.cfg['mode']); self.source=tk.StringVar(value=self.cfg['source']); self.low=tk.StringVar(value=NAMES[self.cfg['low']]); self.high=tk.StringVar(value=NAMES[self.cfg['high']]); self.cold=tk.IntVar(value=self.cfg['cold']); self.shift=tk.IntVar(value=self.cfg['shift']); self.span=tk.IntVar(value=self.cfg['span']); self.glow=tk.IntVar(value=self.cfg['glow']); self.fixed=self.cfg['fixed']
        self.build(); self.capture_layout(); self.build_brand(); self.install_tips()
        root.bind_all('<ButtonPress-1>',self.begin_input,add='+'); root.bind_all('<ButtonRelease-1>',self.end_input,add='+'); root.bind_all('<B1-Motion>',self.drag_input,add='+'); root.bind_all('<KeyPress>',self.key_input,add='+')
        nb.bind('<<NotebookTabChanged>>',lambda e:self.queue(),add='+')
        root.bind('<Destroy>',self.destroy,add='+')
        if self.cfg['mode']!='classic' and root.winfo_screenwidth()>=1150:
            root.update_idletasks()
            if root.winfo_width()<1000: root.geometry(f'{min(1280,root.winfo_screenwidth()-60)}x{min(820,root.winfo_screenheight()-90)}')
        self.refresh(force=True)
        if auto: root.after(1000,self.loop)
    def _make_theme(self):
        # Tcl themes are separate namespaces. Never blank/reset native style options.
        names=tuple(dict.fromkeys(STYLE_NAMES+('Process.Treeview','Process.Treeview.Heading',)))
        self.base_styles={n:(self.style.configure(n) or {},self.style.map(n) or {}) for n in names}
        settings={n:{'configure':cfg,'map':mp} for n,(cfg,mp) in self.base_styles.items() if cfg or mp}
        if self.neon_theme not in self.style.theme_names(): self.style.theme_create(self.neon_theme,parent=self.native_theme,settings=settings)
    def build(self):
        p=self.tab
        # Settings is a regular application tab, Appearance is its section.
        top=ttk.Frame(p);top.pack(fill='x',pady=(0,8))
        ttk.Label(top,text='Settings  /  Appearance',font=('DejaVu Sans',18,'bold')).pack(side='left')
        ttk.Label(top,text='GT-009.3',font=('DejaVu Sans',9)).pack(side='right')
        ttk.Label(p,text='Personalización visual · independiente del hardware',wraplength=550).pack(anchor='w',pady=(0,8))
        self.preview=tk.Canvas(p,height=123,highlightthickness=0,bg='#090d12');self.preview.pack(fill='x',pady=(0,8));self.preview.bind('<Configure>',lambda e:self.queue())
        self.info=ttk.Label(p,text='',wraplength=600);self.info.pack(anchor='w',pady=(0,7))
        self.tip_specs=[]
        def tip(w,es,en):self.tip_specs.append((w,es,en));return w
        tip(self.preview,'Vista del color actual. No modifica la temperatura ni los límites.','Preview of the current color. No hardware settings are changed.')
        row=ttk.Frame(p);row.pack(fill='x',pady=3); self.mode_buttons={}
        for text,value,es,en in [('Dinámico','dynamic','Sigue las temperaturas reales del sensor seleccionado.','Follow real sensor temperatures.'),('Fijo','fixed','Mantiene un color, sin afectar las alertas.','Keep a fixed appearance without affecting alerts.'),('Clásico','classic','Restaura el tema y las pestañas originales.','Restore the original theme and tabs.')]:
            b=tk.Radiobutton(row,text=text,value=value,variable=self.mode,command=self.changed,bg='#202529',fg='#e5eaeb',activebackground='#2b3237',activeforeground='#ffffff',selectcolor='#2b3237',highlightthickness=0,bd=0);b.pack(side='left',padx=(0,14));self.mode_buttons[value]=tip(b,es,en)
        row=ttk.Frame(p);row.pack(fill='x',pady=4);self.swatches=[]
        for c,n in zip(STOPS,NAMES):
            b=tk.Button(row,text=n,bg=c,fg='#101112',activebackground=c,relief='flat',command=lambda c=c:self.set_fixed(c));b.pack(side='left',expand=True,fill='x',padx=2);self.swatches.append(tip(b,f'Fija la apariencia en {n}; no modifica el hardware.','Use this fixed color; hardware is unchanged.'))
        row=ttk.Frame(p);row.pack(fill='x',pady=4)
        b=ttk.Button(row,text='Congelar actual',command=self.freeze);b.pack(side='left',padx=(0,4));tip(b,'Conserva el color visual actual aunque cambie la temperatura.','Keep the current visual color even when temperature changes.')
        b=ttk.Button(row,text='Elegir color…',command=self.choose);b.pack(side='left');tip(b,'Abre el selector de color del sistema.','Open the system color picker.')
        fields=ttk.Frame(p);fields.pack(fill='x',pady=6);fields.columnconfigure(1,weight=1);fields.columnconfigure(3,weight=1)
        def field(r,c,text,w,es,en):
            l=ttk.Label(fields,text=text);l.grid(row=r,column=c,sticky='w',padx=(0,5),pady=4);w.grid(row=r,column=c+1,sticky='ew',padx=(0,10),pady=4);tip(w,es,en);tip(l,es,en);return w
        def combo(var,vals):
            w=ttk.Combobox(fields,textvariable=var,values=vals,state='readonly',width=10);w.bind('<<ComboboxSelected>>',lambda e:self.changed());return w
        def spin(var,lo,hi):
            w=ttk.Spinbox(fields,from_=lo,to=hi,textvariable=var,width=5,command=self.changed);w.bind('<Return>',lambda e:self.changed());w.bind('<FocusOut>',lambda e:self.changed());return w
        self.source_box=field(0,0,'Sensor',combo(self.source,('CPU','NVIDIA','AMD','Máximo')),'Elige la temperatura real que da color a la interfaz. Máximo usa la mayor lectura disponible.','Select the real temperature used for the appearance. Maximum uses the hottest available sensor.')
        self.low_box=field(1,0,'Color mínimo',combo(self.low,NAMES),'Color de inicio de la escala visual.','Starting color of the visual scale.')
        self.high_box=field(1,2,'Color máximo',combo(self.high,NAMES),'Tope visual de color. No es un límite térmico.','Visual color cap, not a thermal limit.')
        self.cold_box=field(2,0,'Inicio frío °C',spin(self.cold,0,80),'Temperatura visual a la que empieza el degradado.','Visual start temperature for the gradient.')
        self.shift_box=field(2,2,'Offset visual °C',spin(self.shift,-25,25),'Desplaza el final del degradado respecto al límite leído; no cambia el límite real.','Shift the visual endpoint relative to the read-only limit; never changes the real limit.')
        self.span_box=field(3,0,'Rango °C (0 auto)',spin(self.span,0,100),'Amplitud visual del degradado. 0 utiliza el inicio frío.','Visual range. Zero uses the cold start.')
        row=ttk.Frame(p);row.pack(fill='x',pady=(4,0));l=ttk.Label(row,text='Intensidad luminosa');l.pack(side='left');self.glow_label=ttk.Label(row,text=f'{self.glow.get()} %');self.glow_label.pack(side='right')
        self.glow_scale=ttk.Scale(p,from_=0,to=100,variable=self.glow,command=self.glow_changed);self.glow_scale.pack(fill='x',pady=3);tip(self.glow_scale,'Intensidad de halos y ondas. 0 elimina el resplandor.','Glow and ribbon intensity; zero disables the glow.');tip(l,'Intensidad exclusivamente gráfica.','Presentation-only intensity.')
        ttk.Label(p,text='Los límites, alertas, ventiladores y BYPASS conservan su funcionamiento original.',wraplength=560).pack(anchor='w',pady=(5,0))
    def install_tips(self):
        from help_ui import TIPS, key_for
        def add(w,es,en,key):
            TIPS[key]={'es':es,'en':en,'pt':en,'zh':en,'ja':en};w._gamin_tip=key
        for i,(w,es,en) in enumerate(self.tip_specs):add(w,es,en,f'gt0093_appearance_{i}')
        # Existing help engine remains authoritative; supplement missing Power Timer and Fan Lab entries.
        extra={
         'Apagar':('Apaga el equipo al vencer el temporizador.','Shut down when the timer expires.'), 'Suspender':('Suspende al vencer el temporizador; puede interrumpir procesos.','Suspend when the timer expires; workloads may be interrupted.'),
         'Cuenta regresiva':('Programa un intervalo desde ahora.','Schedule a duration from now.'),'Hora local (24 h)':('Programa una hora local; si ya pasó, usa mañana.','Schedule a local clock time; past times use tomorrow.'),
         'PROGRAMAR':('Solicita confirmación antes de programar la acción.','Confirm before scheduling the action.'),'CANCELAR':('Cancela la acción programada.','Cancel the scheduled action.'),
         'AUTO / RESTORE':('Devuelve el control de ventilación al fabricante.','Restore manufacturer fan control.'),'MAX COOLING':('Solicita máxima refrigeración compatible en sesión supervisada.','Request supported maximum cooling in a supervised session.'),'SMART COOLING':('Solicita refrigeración supervisada según umbrales.','Request supervised cooling based on thresholds.'),'EMERGENCY RESTORE':('Finaliza el control experimental y solicita restaurar AUTO.','End experimental control and request AUTO restoration.'),
         'Activación CPU (°C)':('Umbral de CPU de la sesión SMART.','CPU threshold for SMART mode.'),'Activación GPU (°C)':('Umbral de GPU de la sesión SMART.','GPU threshold for SMART mode.'),'Histéresis (°C)':('Margen de enfriamiento antes de abandonar la refrigeración activa.','Cooling margin before leaving active cooling.'),
         'Horas':('Horas de duración o de reloj, según el modo.','Duration or clock hours, depending on mode.'),'Min':('Minutos del temporizador, de 0 a 59.','Timer minutes, 0 to 59.'),'Seg':('Segundos del temporizador, de 0 a 59.','Timer seconds, 0 to 59.')}
        def walk(w):
            try:
                t=getattr(w,'_gamin_original','') or (str(w.cget('text')) if 'text' in w.keys() else '')
                if t in extra and not key_for(w):add(w,*extra[t],f'gt0093_extra_{len(TIPS)}')
                if w.winfo_class() in ('TSpinbox','Spinbox') and not key_for(w):
                    texts=[getattr(s,'_gamin_original','') for s in w.master.winfo_children() if s.winfo_class() in ('TLabel','Label')]
                    # Fan Lab rows have one label; timer spinboxes use immediately preceding label.
                    siblings=w.master.winfo_children();idx=siblings.index(w);prev=siblings[idx-1] if idx else None
                    t=getattr(prev,'_gamin_original','') if prev else ''
                    if t in extra:add(w,*extra[t],f'gt0093_extra_{len(TIPS)}')
                for c in w.winfo_children():walk(c)
            except tk.TclError:pass
        walk(self.root)
        self.nb._gamin_tip='gt0093_tabs';TIPS['gt0093_tabs']={l:('Selecciona el panel. Settings contiene Appearance; no altera el hardware.' if l=='es' else 'Select a panel. Settings contains Appearance; it does not change hardware.') for l in ('es','en','pt','zh','ja')}
    def capture_layout(self):
        self.layout=None; self.side=None
        main,m,ram=(self.env.get(k) for k in ('main','meters','ram_detail'))
        if not all(isinstance(x,tk.Widget) for x in (main,m,ram)) or self.nb.master is not main:return
        self.layout=(main,m,ram,[(w,w.pack_info()) for w in main.pack_slaves()]);self.side=tk.Canvas(main,width=235,height=535,bg='#090d12',highlightthickness=0);self.side.bind('<Configure>',lambda e:self.queue());self.side_key=None
        self.side._gamin_tip='gt0093_side'
        from help_ui import TIPS
        TIPS['gt0093_side']={l:('Lecturas reales de sensores. El panel es de solo lectura.' if l=='es' else 'Real sensor readings. This panel is read-only.') for l in ('es','en','pt','zh','ja')}
    def set_layout(self,on):
        if self.layout is None or self.layout_on==on:return
        main,m,ram,pack=self.layout
        if on:
            for w,_ in pack:w.pack_forget()
            main.grid_columnconfigure(0,weight=0);main.grid_columnconfigure(1,weight=1)
            row=0
            for w,_ in pack:
                if w in (m,self.nb,ram):continue
                w.grid(row=row,column=0,columnspan=2,sticky='ew',padx=8,pady=2);row+=1
            self.side.grid(row=row,column=0,sticky='nsew',padx=(8,4),pady=4)
            self.nb.grid(row=row,column=1,sticky='nsew',padx=(4,8),pady=4)
            ram.grid(row=row+1,column=0,columnspan=2,sticky='ew',padx=8,pady=4)
        else:
            for w in main.grid_slaves():w.grid_forget()
            for i in (0,1):main.grid_columnconfigure(i,weight=0)
            for w,opts in pack:w.pack(**{k:v for k,v in opts.items() if k!='in'})
        self.layout_on=on;self.side_key=None
        self.root.after_idle(self.env.get('size_tab',lambda:None))
    def build_brand(self):
        self.brand_art=None;self.brand_hidden=False;self.brand_saved=[]
        header,brand=self.env.get('header'),self.env.get('brand')
        if not isinstance(header,tk.Frame) or not isinstance(brand,tk.Frame):return
        self.brand_saved=[(w,w.pack_info()) for w in header.pack_slaves() if w is brand or (isinstance(w,tk.Label) and str(w.cget('image')))]
        self.brand_art=tk.Canvas(header,height=66,width=285,highlightthickness=0,bg='#090d12');self.brand_art.bind('<Configure>',lambda e:self.queue())
    def brand_mode(self,on):
        if self.brand_art is None or self.brand_hidden==on:return
        if on:
            for w,_ in self.brand_saved:w.pack_forget()
            self.brand_art.pack(side='left',fill='x',expand=True,padx=(0,7))
        else:
            self.brand_art.pack_forget()
            for w,opts in self.brand_saved:w.pack(**{k:v for k,v in opts.items() if k!='in'})
        self.brand_hidden=on
    def begin_input(self,e):
        # A combobox popup may consume the mouse release; only drag widgets need this latch.
        self.press=isinstance(e.widget,(tk.Scale,ttk.Scale,tk.Scrollbar,ttk.Scrollbar));self.last_input=time.monotonic()
    def drag_input(self,e):
        if self.press:self.last_input=time.monotonic()
    def end_input(self,e):self.press=False;self.last_input=time.monotonic();self.queue(180)
    def key_input(self,e):self.last_input=time.monotonic();self.queue(180)
    def busy(self):
        # Native dropdowns and modal color picker own the grab. Do not recolor/reflow them.
        try:
            if self.root.grab_current() is not None:return True
        except (tk.TclError,KeyError):return True
        age=time.monotonic()-self.last_input
        if self.press and age>3:self.press=False  # recover from releases outside the app
        return self.press or age<.16
    def queue(self,ms=180):
        if self.closed:return
        if self.pending is None:self.pending=self.root.after(ms,self._queued)
    def _queued(self):
        self.pending=None
        if self.busy():self.queue(180);return
        self.refresh()
    def changed(self):
        try:d=normalize(dict(mode=self.mode.get(),source=self.source.get(),cold=self.cold.get(),shift=self.shift.get(),span=self.span.get(),low=NAMES.index(self.low.get()),high=NAMES.index(self.high.get()),fixed=self.fixed,glow=self.glow.get()))
        except (tk.TclError,ValueError):return
        if d==self.cfg:return
        self.cfg=d;self.low.set(NAMES[d['low']]);self.high.set(NAMES[d['high']]);self.glow_label.configure(text=f'{d["glow"]} %')
        if self.save_id is not None:self.root.after_cancel(self.save_id)
        self.save_id=self.root.after(450,self.save);self.queue()
    def glow_changed(self,v):
        try:self.glow_label.configure(text=f'{int(float(v))} %');self.changed()
        except (tk.TclError,ValueError):pass
    def set_fixed(self,c):self.fixed=c;self.mode.set('fixed');self.changed()
    def freeze(self):
        if self.current:self.set_fixed(getattr(self,'rendered',None) or self.current)
    def choose(self):
        _,c=colorchooser.askcolor(color=self.current or self.fixed,parent=self.root)
        if c:self.set_fixed(c)
    def save(self):
        self.save_id=None
        try:
            self.pref.parent.mkdir(parents=True,exist_ok=True);fd,n=tempfile.mkstemp(dir=self.pref.parent)
            try:
                with os.fdopen(fd,'w') as f:json.dump(self.cfg,f)
                os.replace(n,self.pref)
            finally:
                if os.path.exists(n):os.unlink(n)
        except OSError:pass
    def destroy(self,e):
        if e.widget is self.root:
            self.closed=True
            if self.save_id is not None:self.save()
    def read(self):
        v=self.env.get('led_states',{});vals={n:valid(v.get((i,'temp'),(None,))[0]) for i,n in enumerate(('CPU','NVIDIA','AMD'))};present=[x for x in vals.values() if x is not None];vals['Máximo']=max(present) if present else None
        try:b=valid(self.env['configured']())
        except Exception:b=None
        return vals[self.cfg['source']],b
    def apply_style(self,a):
        if a is None:
            if self.style.theme_use()!=self.native_theme:self.style.theme_use(self.native_theme)
            return
        if self.style.theme_use()!=self.neon_theme:self.style.theme_use(self.neon_theme)
        panel=mix('#090e13',a,.10);edge=mix('#101112',a,.42);hover=mix('#101112',a,.25)
        for name,(cfg,mp) in self.base_styles.items():
            opts={k:tint(str(v),a,k,True) for k,v in cfg.items() if k in OPTIONS}
            if opts:self.style.configure(name,**opts)
            maps={k:[tuple(x[:-1])+(tint(str(x[-1]),a,k,True),) for x in arr] for k,arr in mp.items() if k in OPTIONS}
            if maps:self.style.map(name,**maps)
        self.style.configure('.',background=mix('#101112',a,.035),foreground='#e5eaeb',fieldbackground=panel)
        self.style.configure('TNotebook.Tab',padding=(9,7),font=('DejaVu Sans',9,'bold'),background=panel,foreground='#dce6eb',bordercolor=edge,lightcolor=edge,darkcolor=panel)
        self.style.map('TNotebook.Tab',background=[('selected',hover),('active',mix(panel,a,.13))],foreground=[('selected',a)])
        self.style.configure('TButton',background=panel,foreground='#f2f5f7',bordercolor=edge,lightcolor=edge,darkcolor=panel,padding=(8,5))
        self.style.map('TButton',background=[('disabled','#25282a'),('pressed',hover),('active',hover)],foreground=[('disabled','#879095')])
        for n in ('TEntry','TSpinbox','TCombobox'):
            self.style.configure(n,fieldbackground=panel,bordercolor=edge,lightcolor=edge,darkcolor=panel,arrowcolor=a,foreground='#e5eaeb')
        self.style.map('TCombobox',fieldbackground=[('readonly',panel)],foreground=[('readonly','#e5eaeb')])
        self.style.configure('Horizontal.TScale',background=a,troughcolor=panel,bordercolor=edge,lightcolor=a,darkcolor=panel)
    def apply_widgets(self,a):
        # Widget identities, state, layout, geometry and commands are never replaced.
        def walk(w):
            if w in (self.preview,self.brand_art,self.side) or w in self.swatches:return
            # Don't recolor indicator canvas items, charts, LED lamps or modal windows.
            if isinstance(w,tk.Toplevel) or (w is not self.root and not w.winfo_ismapped()):return
            if not isinstance(w,ttk.Widget):
                try:
                    keys=w.keys();record=self.orig.setdefault(w,{})
                    for opt in ('background','activebackground','highlightbackground','highlightcolor','selectbackground','troughcolor','buttonbackground','selectcolor','foreground'):
                        if opt not in keys:continue
                        cur=str(w.cget(opt));original,last=record.get(opt,(cur,None))
                        if cur!=last:original=cur
                        text=getattr(w,'_gamin_original','')
                        # Foregrounds only on known decorative headings. Preserve telemetry, warning, and state colors.
                        decor=opt=='foreground' and (text in ('CPU','GPU NVIDIA','GPU AMD','RAM') or text.startswith(('GAMÍN THERMAL','FAN LAB','CPU Power')))
                        target=(tint(original,a,opt,decor) if opt!='foreground' or decor else original) if a else original
                        if target!=cur:w.configure(**{opt:target})
                        record[opt]=(original,target)
                except tk.TclError:pass
            for c in w.winfo_children():walk(c)
        if a is None:
            # Restore even hidden pages, without walking or altering theme defaults.
            for w,record in list(self.orig.items()):
                try:
                    for opt,(old,last) in list(record.items()):
                        if str(w.cget(opt))==last and old!=last:w.configure(**{opt:old})
                except tk.TclError:pass
            self.orig.clear();return
        walk(self.root)
    def art(self,w,a,hero):
        if w is None or not w.winfo_ismapped():return
        W,H=max(w.winfo_width(),100),max(w.winfo_height(),60);power=self.cfg['glow']/100
        key=(W,H,a,power,hero,self.cfg['low'],self.cfg['high'],self.cfg['mode'])
        if self.art_keys.get(w)==key:return
        self.art_keys[w]=key;w.delete('all');base='#070c11';w.configure(bg=base)
        # Native vector layers: bounded number of drawing operations, zero per-pixel Python work.
        if a is None:
            w.create_text(15,15,anchor='nw',text='Apariencia clásica',fill='#b7c2ca',font=('DejaVu Sans',14,'bold'));return
        for j in range(9):
            y=H*(.38+.065*j);w.create_line(0,y,W,y,fill=mix(base,a,.028*power))
        for n in range(3):
            coords=[]
            for j in range(25):
                f=j/24;x=W*f;y=H*(.78-.54*f+.16*math.sin(f*math.tau+.3)+n*.12)
                coords.extend((x,y))
            for sw,op in ((21,.08),(11,.18),(5,.38),(2,.83)):
                if power>0:w.create_line(*coords,fill=mix(base,a,op*power),width=max(1,sw*power),smooth=True,splinesteps=8)
        for inset,t in ((1,.7),(3,.24),(6,.08)):
            if power>0:w.create_rectangle(inset,inset,W-inset-1,H-inset-1,outline=mix(base,a,t*power))
        w.create_text(14,8,anchor='nw',text='APPEARANCE' if hero else 'Gamín Thermal',fill=a,font=('DejaVu Sans',17 if hero else 21,'bold'))
        w.create_text(15,34 if hero else 40,anchor='nw',text='NEON WORKSPACE  /  GT-009.3',fill='#dce6eb',font=('DejaVu Sans',9))
        if hero:
            x0,x1=15,W-15;y=H-22
            for i in range(48):
                c=color_at(self.cfg['low']+(self.cfg['high']-self.cfg['low'])*i/47);w.create_rectangle(x0+(x1-x0)*i/48,y,x0+(x1-x0)*(i+1)/48+1,y+8,fill=c,outline='')
    def draw_side(self,a):
        if not self.layout_on or self.side is None:return
        w=self.side;states=self.env.get('led_states',{});W=max(205,w.winfo_width());base='#090d12';power=self.cfg['glow']/100
        try:samples=self.env['hud_samples']()
        except Exception:samples={}
        vals=[]
        for i,n in enumerate(('CPU','GPU NVIDIA','GPU AMD','RAM')):
            v,threshold=states.get((i,'usage' if i==3 else 'temp'),(None,95));u=states.get((i,'usage'),(None,))[0];vals.append((n,v,u,threshold))
        fans=[samples.get(k,(None,))[0] for k in ('fan1','fan2')]
        key=(a,power,W,repr(vals),repr(fans),self.last_base)
        if self.side_key==key:return
        self.side_key=key;w.delete('all');w.configure(bg=base)
        w.create_text(13,12,anchor='nw',text='SENSORES EN VIVO',fill=a,font=('DejaVu Sans',12,'bold'))
        y=45
        for i,(n,v,u,threshold) in enumerate(vals):
            ok=isinstance(v,(int,float)) and math.isfinite(v) and v>=0
            danger=ok and i!=3 and isinstance(threshold,(int,float)) and v>=threshold;warn=ok and i!=3 and isinstance(threshold,(int,float)) and v>=threshold-7
            col='#ff6868' if danger else '#ffc04a' if warn else '#e5eaeb'
            for inset,energy in ((3,.12),(1,.35),(0,.65)):
                w.create_rectangle(8-inset,y-inset,W-9+inset,y+73+inset,outline=mix(base,a,energy*power),fill=mix(base,a,.055) if inset==0 else '')
            w.create_text(16,y+10,anchor='nw',text=n,fill='#e5eaeb',font=('DejaVu Sans',10,'bold'));w.create_text(W-15,y+10,anchor='ne',text=(f'{v:.1f}'+(' %' if i==3 else ' °C')) if ok else 'N/D',fill=col,font=('DejaVu Sans',12,'bold'))
            x0,x1,yy=16,W-16,y+38;w.create_rectangle(x0,yy,x1,yy+8,fill=mix(base,a,.12),outline='')
            if ok:
                xx=x0+(x1-x0)*clamp(v/100,0,1);bar=col if danger or warn else a
                for d,t in ((3,.15),(1,.4),(0,.95)):w.create_rectangle(x0,yy-d,xx,yy+8+d,fill=mix(base,bar,t*power if d else t),outline='')
            w.create_text(16,y+53,anchor='nw',text='Carga: '+(f'{u:.1f} %' if isinstance(u,(int,float)) else 'N/D'),fill='#b9c6cd',font=('DejaVu Sans',9));y+=82
        for i,v in enumerate(fans):
            w.create_text(15,y,anchor='nw',text=f'FAN 0{i+1}',fill='#e5eaeb');w.create_text(W-15,y,anchor='ne',text=f'{v:.0f} RPM' if isinstance(v,(int,float)) else 'N/D',fill='#e5eaeb');y+=23
        w.create_text(15,y+8,anchor='nw',text='Límite CPU',fill='#e5eaeb');w.create_text(W-15,y+8,anchor='ne',text=f'{self.last_base:g} °C' if self.last_base is not None else 'N/D',fill='#e5eaeb')
    def refresh(self,force=False):
        if self.closed or (not force and self.busy()):return
        t,b=self.read();self.last_valid=t;self.last_base=b;self.current=accent(self.cfg,t,b)
        a=self.current if self.current is not None else None if self.cfg['mode']=='classic' else '#aab5bf'
        # Quantize only the visual palette: stable shades during small fluctuations; exact endpoints.
        if a and self.cfg['mode']=='dynamic' and t is not None and b is not None:
            lo,hi=limits(self.cfg,b);pos=self.cfg['low']+(self.cfg['high']-self.cfg['low'])*clamp((t-lo)/(hi-lo),0,1);a=color_at(round(pos*24)/24)
        self.rendered=a
        active=a is not None
        self.set_layout(active and self.root.winfo_width()>=1080);self.brand_mode(active)
        key=(a,self.cfg['glow'],active)
        if key!=self.last_key:
            self.apply_style(a);self.last_key=key
        now=time.monotonic()
        if key!=getattr(self,'walk_key',None) or (active and now-self.last_walk>=1):
            self.apply_widgets(a);self.walk_key=key;self.last_walk=now
        self.art(self.preview,a,True)
        if active:self.art(self.brand_art,a,False);self.draw_side(a)
        label=f'{self.cfg["source"]}: '+(f'{t:.1f} °C' if t is not None else 'N/D')+'  |  Escala visual: '+(f'{limits(self.cfg,b)[0]:g}–{limits(self.cfg,b)[1]:g} °C' if b is not None else 'N/D')
        if label!=self.last_info:self.info.configure(text=label);self.last_info=label
    def loop(self):
        if self.closed:return
        try:
            if self.root.state() not in ('withdrawn','iconic'):self.refresh()
        finally:
            if not self.closed:self.root.after(1000,self.loop)
