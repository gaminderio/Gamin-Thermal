#!/usr/bin/python3
import tkinter as tk
from frequency_ui import open_frequency
from session_ui import AdminSession
admin=AdminSession()
from tkinter import messagebox, ttk
import i18n
from tray import Instance, Tray
from floating import FloatingMeters
from fan_ui import FanLab
from process_ui import ProcessPanel
from status_led import Lamp
from help_ui import install_help
import sys
instance=Instance()
i18n.install(tk)
i18n.install_dialogs(messagebox)
from pathlib import Path
from collections import deque
import re, subprocess, time, shutil, json, os, tempfile, platform, math
from concurrent.futures import ThreadPoolExecutor
BG='#202529'; PANEL='#2b3237'; FG='#e5eaeb'; MUTED='#a2afb5'; GREEN='#a1d869'; RED='#f37668'; AMBER='#e7ae69'
UNIT='gamin-thermal.service'; P=Path('/usr/local/bin/gamin-thermal.py')
root=tk.Tk(); root.title('Gamín Thermal Controller 0.4.3 Boot Recovery'); root.geometry('760x650'); root.minsize(650,480); root.configure(bg=BG)
ICON=Path.home()/'.local/share/icons/gamin-thermal.png'
try:
    window_icon=tk.PhotoImage(file=str(ICON)); root.iconphoto(True,window_icon)
except tk.TclError: pass
root.option_add('*Font','{DejaVu Sans} 9'); root.option_add('*Spinbox.background',PANEL); root.option_add('*Spinbox.foreground',FG); root.option_add('*Spinbox.insertBackground',FG); root.option_add('*Spinbox.buttonBackground',PANEL); root.option_add('*Button.highlightThickness',0); root.option_add('*Button.borderWidth',0); root.option_add('*Scale.borderWidth',0); root.option_add('*Spinbox.highlightThickness',0); root.option_add('*Spinbox.relief','flat'); root.option_add('*Spinbox.selectBackground','#49545b'); root.option_add('*Spinbox.selectForeground',FG)
style=ttk.Style(root); style.theme_use('clam'); style.configure('.',background=BG,foreground=FG,fieldbackground=PANEL); style.configure('TButton',background=PANEL,foreground=FG); style.map('TButton',background=[('active','#465057')]); style.configure('TCombobox',fieldbackground=PANEL,foreground=FG); style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)])
style.configure('TNotebook',background=BG,borderwidth=0,bordercolor=BG,lightcolor=BG,darkcolor=BG); style.configure('TNotebook.Tab',background=PANEL,foreground=MUTED,padding=(18,6),borderwidth=0,bordercolor=BG,lightcolor=BG,darkcolor=BG); style.map('TNotebook.Tab',background=[('selected','#41494e')],foreground=[('selected',AMBER)]); style.configure('Vertical.TScrollbar',background='#39434a',troughcolor=BG,bordercolor=BG,lightcolor=BG,darkcolor=BG,arrowcolor=MUTED); style.configure('TFrame',background=BG); style.configure('TLabel',background=BG,foreground=FG)
# Scrollable dashboard for displays with limited vertical space.
outer=tk.Frame(root,bg=BG); outer.pack(fill='both',expand=True)
scroll=ttk.Scrollbar(outer,orient='vertical'); scroll.pack(side='right',fill='y')
viewport=tk.Canvas(outer,bg=BG,highlightthickness=0,yscrollcommand=scroll.set); viewport.pack(side='left',fill='both',expand=True)
scroll.config(command=viewport.yview)
main=tk.Frame(viewport,bg=BG); window_id=viewport.create_window((0,0),window=main,anchor='nw')
main.bind('<Configure>',lambda e:viewport.configure(scrollregion=viewport.bbox('all')))
viewport.bind('<Configure>',lambda e:viewport.itemconfigure(window_id,width=e.width))
root.bind('<Button-4>',lambda e:viewport.yview_scroll(-3,'units') if not isinstance(e.widget,(tk.Text,tk.Spinbox,ttk.Combobox,ttk.Treeview,tk.Scale,tk.Entry)) else None)
root.bind('<Button-5>',lambda e:viewport.yview_scroll(3,'units') if not isinstance(e.widget,(tk.Text,tk.Spinbox,ttk.Combobox,ttk.Treeview,tk.Scale,tk.Entry)) else None)
history=deque(maxlen=120); gpu_history=deque(maxlen=120); child=None; controls=[]
executor=ThreadPoolExecutor(max_workers=1); future=None; closing_after_save=False; previous_cpu=None; last_cpu_data={}; last_gpu_extra={}; advanced_window=None; advanced_view=None; previous_mem=None
def label(parent, text='', size=11, color=FG, **kw):
    return tk.Label(parent,text=text,font=('DejaVu Sans',size),fg=color,bg=parent['bg'],**kw)
def cmd(*args):
    return subprocess.run(args, capture_output=True,text=True,timeout=3)
def configured():
    return int(re.search(r'^LIMIT = (\d+)$',P.read_text(),re.M).group(1))
def temp():
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (h/'name').read_text().strip()=='k10temp':
                return int((h/'temp1_input').read_text())/1000
        except (OSError,ValueError): pass
    raise RuntimeError('Sensor AMD no disponible')
def read_text(p):
    try: return Path(p).read_text().strip()
    except OSError: return None

def cpu_identity():
    raw=read_text('/proc/cpuinfo') or ''
    blocks=[]
    for block in raw.split('\n\n'):
        fields=dict((k.strip(),v.strip()) for k,v in (line.split(':',1) for line in block.splitlines() if ':' in line))
        if 'processor' in fields: blocks.append(fields)
    model=next((b['model name'] for b in blocks if 'model name' in b),'CPU desconocido')
    pairs={(b.get('physical id','0'),b['core id']) for b in blocks if 'core id' in b}
    cores=len(pairs) if pairs else None
    return model, cores, len(blocks) or os.cpu_count()

def cpu_dynamic():
    global previous_cpu
    policies=sorted(Path('/sys/devices/system/cpu/cpufreq').glob('policy*'))
    freqs=[]; ceilings=[]; governors=set(); drivers=set()
    for policy in policies:
        for key, target in [('scaling_cur_freq',freqs),('scaling_max_freq',ceilings)]:
            try:
                val=int((policy/key).read_text())/1e6
                if val>0: target.append(val)
            except (OSError,ValueError): pass
        for key,target in [('scaling_governor',governors),('scaling_driver',drivers)]:
            val=read_text(policy/key)
            if val: target.add(val)
    usage=None
    raw=read_text('/proc/stat')
    if raw:
        try:
            fields=[int(v) for v in raw.splitlines()[0].split()[1:9]]
            total=sum(fields); idle=fields[3]+fields[4]
            if previous_cpu:
                dt=total-previous_cpu[0]; di=idle-previous_cpu[1]
                if dt>0: usage=max(0,min(100,100*(dt-di)/dt))
            previous_cpu=(total,idle)
        except (ValueError,IndexError): pass
    boost=read_text('/sys/devices/system/cpu/cpufreq/boost')
    if boost is None:
        nt=read_text('/sys/devices/system/cpu/intel_pstate/no_turbo'); boost={'0':'1','1':'0'}.get(nt)
    return dict(avg=sum(freqs)/len(freqs) if freqs else None, peak=max(freqs) if freqs else None,
                cap=max(ceilings) if ceilings else None, usage=usage, governor=', '.join(sorted(governors)) or 'N/D',
                driver=', '.join(sorted(drivers)) or 'N/D', boost={'0':'OFF','1':'ON'}.get(boost,'N/D'))

def memory_data():
    info={}
    for line in (read_text('/proc/meminfo') or '').splitlines():
        try:
            k,v=line.split(':',1); info[k]=int(v.split()[0])
        except (ValueError,IndexError): pass
    total=info.get('MemTotal',0); available=info.get('MemAvailable')
    if total<=0 or available is None: return None
    used=max(0,total-available)
    return dict(total=total/1048576,used=used/1048576,available=available/1048576,pct=100*used/total,
                cached=(info.get('Cached',0)+info.get('SReclaimable',0))/1048576,
                buffers=info.get('Buffers',0)/1048576,swap=info.get('SwapTotal',0)/1048576,
                swap_used=(info.get('SwapTotal',0)-info.get('SwapFree',0))/1048576)

def gpu_extra():
    exe=shutil.which('nvidia-smi')
    if not exe: return {}
    fields=['name','driver_version','memory.used','memory.total','power.limit','power.min_limit','power.max_limit','clocks.current.graphics','clocks.current.memory']
    try:
        out=cmd(exe,'--query-gpu='+','.join(fields),'--format=csv,noheader,nounits')
        rows=out.stdout.splitlines()
        if out.returncode or len(rows)!=1: return {}
        vals=[v.strip() for v in rows[0].split(',')]
        return dict(zip(fields,vals)) if len(vals)==len(fields) else {}
    except (OSError,subprocess.TimeoutExpired): return {}

def advanced_text():
    d=last_cpu_data; mem=memory_data(); g=last_gpu_extra
    raw=read_text('/proc/cpuinfo') or ''; first=raw.split('\n\n')[0]
    fields=dict((k.strip(),v.strip()) for k,v in (line.split(':',1) for line in first.splitlines() if ':' in line))
    result=[f'CPU  |  {model}',f'Fabricante: {fields.get("vendor_id","N/D")}  ·  Arquitectura: {platform.machine()}',
            f'Familia: {fields.get("cpu family","N/D")}  ·  Modelo: {fields.get("model","N/D")}  ·  Stepping: {fields.get("stepping","N/D")}',
            f'Núcleos físicos: {cores or "N/D"}  ·  Hilos lógicos: {threads or "N/D"}',
            f'Controlador: {d.get("driver","N/D")}  ·  Gobernador: {d.get("governor","N/D")}  ·  Turbo: {d.get("boost","N/D")}', '',
            'FRECUENCIA POR CPU LÓGICA (reportada por Linux)']
    for c in sorted(Path('/sys/devices/system/cpu').glob('cpu[0-9]*'),key=lambda p:int(p.name[3:])):
        v=read_text(c/'cpufreq/scaling_cur_freq'); result.append(f'  {c.name:7} '+(f'{int(v)/1000:7.0f} MHz' if v and v.isdigit() else 'N/D'))
    result+=['','CACHÉS (instancias únicas según sysfs)']; groups={}
    for c in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cache/index*'):
        level=read_text(c/'level'); typ=read_text(c/'type'); size=read_text(c/'size'); shared=read_text(c/'shared_cpu_list'); ways=read_text(c/'ways_of_associativity')
        if level and typ and size and shared: groups.setdefault((level,typ,size,ways),set()).add(shared)
    for (level,typ,size,ways),instances in sorted(groups.items(),key=lambda item:str(item[0])):
        result.append(f'  L{level} {typ}: {len(instances)} × {size}  ·  vías: {ways or "N/D"}')
    result+=['','MEMORIA DEL SISTEMA']
    if mem:
        result += [f'  Total: {mem["total"]:.2f} GiB   Usada: {mem["used"]:.2f} GiB ({mem["pct"]:.1f} %)',f'  Disponible: {mem["available"]:.2f} GiB   Caché aprox.: {mem["cached"]:.2f} GiB',f'  Buffers: {mem["buffers"]:.2f} GiB   Swap: {mem["swap_used"]:.2f} / {mem["swap"]:.2f} GiB']
    else: result.append('  N/D')
    result+=['','GPU NVIDIA']
    for key,title,unit in [('name','Modelo',''),('driver_version','Controlador',''),('memory.used','VRAM usada',' MiB'),('memory.total','VRAM total',' MiB'),('power.limit','Límite actual',' W'),('power.min_limit','Límite mínimo',' W'),('power.max_limit','Límite máximo',' W'),('clocks.current.graphics','Reloj gráfico',' MHz'),('clocks.current.memory','Reloj memoria',' MHz')]:
        result.append(f'  {title}: {g[key]+unit if key in g and not g[key].startswith("[") else "N/D"}')
    result+=['','SISTEMA',f'  Kernel: {platform.release()}',f'  Distribución: {platform.freedesktop_os_release().get("PRETTY_NAME","Linux") if hasattr(platform,"freedesktop_os_release") else "Linux"}',f'  Equipo: {platform.node()}']
    return '\n'.join(result)

def refresh_advanced():
    if advanced_view is None or not advanced_panel.winfo_ismapped(): return
    try:
        if advanced_view.tag_ranges('sel'): return
        pos=advanced_view.yview()[0]; advanced_view.config(state='normal'); advanced_view.delete('1.0','end'); advanced_view.insert('end',i18n.tr(advanced_text())); advanced_view.config(state='disabled'); advanced_view.yview_moveto(pos)
    except Exception: pass

def open_advanced():
    if advanced_panel.winfo_ismapped():
        advanced_panel.pack_forget(); advanced_btn.configure(text='Información avanzada')
    else:
        advanced_panel.pack(fill='both',expand=True,padx=8,pady=6); advanced_btn.configure(text='Ocultar información avanzada'); root.after_idle(refresh_advanced)
    root.after_idle(size_tab)

CONFIG=Path.home()/'.config/gamin-thermal/gpu.json'
def load_alert():
    try:
        v=int(json.loads(CONFIG.read_text())['alert'])
        return v if 60<=v<=95 else 85
    except (OSError,ValueError,KeyError,TypeError): return 85

def gpu_temperatures():
    nvidia = None; amd = None; power=None; utilization=None; amd_utilization=None
    try:
        exe=shutil.which('nvidia-smi')
        if exe:
            result=subprocess.run([exe,'--query-gpu=temperature.gpu,power.draw,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=3)
            if result.returncode==0:
                def number(v):
                    try:
                        n=float(v.strip()); return n if math.isfinite(n) else None
                    except ValueError: return None
                rows=[tuple(number(v) for v in x.split(',')) for x in result.stdout.splitlines() if len(x.split(','))==3]
                rows=[r for r in rows if r[0] is not None]
                if rows: nvidia,power,utilization=max(rows,key=lambda r:r[0])
    except (OSError,ValueError,subprocess.TimeoutExpired): pass
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (h/'name').read_text().strip()!='amdgpu': continue
            files=sorted(h.glob('temp*_input'))
            # Prefer the edge sensor, falling back to temp1 (not a hotspot claim).
            preferred=next((f for f in files if f.with_name(f.name.replace('_input','_label')).exists() and f.with_name(f.name.replace('_input','_label')).read_text().strip().lower()=='edge'),h/'temp1_input')
            v=int(preferred.read_text())/1000
            if -20 < v < 150 and (amd is None or v>amd):
                amd=v; amd_utilization=None
                # Read utilization from the exact device providing the temperature.
                raw=read_text(h/'device'/'gpu_busy_percent')
                try:
                    busy=float(raw)
                    if math.isfinite(busy) and 0<=busy<=100: amd_utilization=busy
                except (TypeError,ValueError): pass
        except (OSError,ValueError): pass
    return nvidia,amd,power,utilization,amd_utilization,gpu_extra()
header=tk.Frame(main,bg=BG); header.pack(fill='x',padx=12,pady=(8,2))
if 'window_icon' in globals():
    small_icon=window_icon.subsample(4,4); tk.Label(header,image=small_icon,bg=BG).pack(side='left',padx=(0,10))
brand=tk.Frame(header,bg=BG); brand.pack(side='left')
label(brand,'GAMÍN THERMAL',16,AMBER).pack(anchor='w')
label(brand,'CONTROL TÉRMICO AMD  /  V0.4.3 Boot Recovery',9,MUTED).pack(anchor='w')
lang_var=tk.StringVar(value=i18n.LANGS[i18n.lang]); lang_box=ttk.Combobox(header,textvariable=lang_var,values=list(i18n.LANGS.values()),state='readonly',width=13); lang_box.pack(side='right',padx=3)
def switch_language(*_):
    try:
        i18n.set_language(next(k for k,v in i18n.LANGS.items() if v==lang_var.get())); i18n.refresh(root); notebook.tab(monitor,text=i18n.tr('Monitor')); notebook.tab(setup,text=i18n.tr('Controles')); notebook.tab(about_tab,text=i18n.tr('Acerca de')); refresh_advanced(); root.after_idle(size_tab)
    except Exception as e: messagebox.showerror('Language',str(e))
lang_box.bind('<<ComboboxSelected>>',switch_language)

status=label(main,'Consultando servicio...',12); status.pack(pady=3)
BYPASS_FILE=Path('/var/lib/gamin-thermal/bypass.json')
def bypass_ui():
    try: return json.loads(BYPASS_FILE.read_text()).get('enabled') is not False
    except FileNotFoundError: return True
    except (OSError,ValueError,AttributeError): return True
band=tk.Frame(main,bg=PANEL); band.pack(fill='x',padx=12,pady=4)
bypass_label=label(band,'Intervenciones activas',10,AMBER); bypass_label.pack(side='left',padx=9,pady=8)
# GT-042 TRUE BYPASS
def toggle_bypass():
    if child is not None: return
    enabled=bypass_ui()
    msg='Reanudar la política guardada de Gamín?' if enabled else 'Restaurar los controles de Gamín a la referencia de arranque? AUTO y protección crítica configurada se conservan. Si falta referencia, BYPASS quedará pendiente de reinicio.'
    if messagebox.askyesno('Bypass',msg): action('bypass','off' if enabled else 'on')
bypass_btn=tk.Button(band,text='BYPASS',command=toggle_bypass,bg='#78552e',fg=FG,activebackground='#987040',activeforeground=FG,relief='flat',padx=12,pady=6); bypass_btn.pack(side='right',padx=6,pady=4)
lamp_row=tk.Frame(main,bg=PANEL); lamp_row.pack(fill='x',padx=12,pady=(0,3))
lamps={}
for key,name in [('bypass','BYPASS'),('thermal','CPU'),('adaptive','Adaptación dinámica'),('gpu','GPU auto'),('critical','Acción crítica:')]:
    lamps[key]=Lamp(lamp_row,name); lamps[key].pack(side='left',expand=True,padx=3,pady=4)
resource_label=label(main,'Gamín UI: --',9,MUTED); resource_label.pack(anchor='e',padx=12)
resource_last=(time.monotonic(),time.process_time())
def resources():
    global resource_last
    now,proc=time.monotonic(),time.process_time(); elapsed=now-resource_last[0]
    pct=100*(proc-resource_last[1])/elapsed if elapsed>0 else 0; resource_last=(now,proc)
    try:
        rss=int(re.search(r'^VmRSS:\s*(\d+)',Path('/proc/self/status').read_text(),re.M)[1])/1024
        resource_label.config(text=f'Gamín UI: {pct:.1f}% CPU · {rss:.1f} MiB RAM')
    except (OSError,ValueError,TypeError): resource_label.config(text=f'Gamín UI: {pct:.1f}% CPU')
def refresh_bypass():
    b=bypass_ui()
    try:
        flag=json.loads(BYPASS_FILE.read_text()).get('enabled')
        lamps['bypass'].set('on' if flag is True else 'off' if flag is False else 'wait')
    except (OSError,ValueError,AttributeError): lamps['bypass'].set('wait')
    if b:
        for key in ('thermal','adaptive','gpu'): lamps[key].set('off')
    bypass_label.config(text='BYPASS · consultar restauración' if b else 'Intervenciones activas',fg=AMBER if b else GREEN)
    bypass_btn.config(text='Reactivar Gamín' if b else 'BYPASS',state='disabled' if child is not None else 'normal')
    if b:
        for w in controls: w.config(state='disabled')
        slider.config(state='disabled')
    elif child is None:
        for w in controls: w.config(state='normal')
        slider.config(state='normal')
    return b

meters=tk.Frame(main,bg=BG); meters.pack(fill='x',padx=12,pady=3)
for col in range(4): meters.grid_columnconfigure(col,weight=1,uniform='meters')
leds={}; usage_values={}; led_states={}
def meter(col,title,subtitle):
    frame=tk.Frame(meters,bg=PANEL); frame.grid(row=0,column=col,sticky='nsew',padx=3)
    top=label(frame,title,10,AMBER); top.pack(pady=(4,0)); top._gamin_tip=('cpu','nvidia','amd','ram')[col]
    sub=label(frame,subtitle,8,MUTED); sub.pack(pady=(0,2)); sub._gamin_tip=top._gamin_tip
    def line(kind,caption,initial,tip):
        row=tk.Frame(frame,bg=PANEL); row.pack(fill='x',padx=7,pady=(2,0))
        name=label(row,caption,8,MUTED); name.pack(side='left')
        val=label(row,initial,10,FG); val.pack(side='right')
        bar=tk.Canvas(frame,height=12,bg=PANEL,highlightthickness=0); bar.pack(fill='x',padx=7,pady=(0,3))
        key=(col,kind); leds[key]=bar
        bar.bind('<Configure>',lambda e,k=key: redraw_led(k))
        for widget in (row,name,val,bar): widget._gamin_tip=tip
        return val
    if col==3:
        return line('usage','Uso','N/D','ram')
    val=line('temp','Temp. actual','N/D',('cpu','nvidia','amd')[col])
    usage_values[col]=line('usage','Uso','N/D',('cpu_usage','nvidia_usage','amd_usage')[col])
    return val

def redraw_led(key):
    bar=leds[key]; bar.delete('all'); w=max(bar.winfo_width(),24); n=24; step=w/n
    v,threshold=led_states.get(key,(None,95))
    for i in range(n):
        a=i*step; b=(i+1)*step; gap=min(2,step*.25); level=100*(i+1)/n
        color=('#78bce9' if key[1]=='usage' and key[0]!=3 else '#bba3e5' if key[1]=='usage' else RED if level>=threshold else AMBER if level>=threshold-12 else GREEN)
        bar.create_rectangle(a+gap/2,2,b-gap/2,10,fill='#202427',outline='')
        if v is not None:
            fraction=max(0,min(1,v*n/100-i))
            if fraction>0:
                bar.create_rectangle(a+gap/2,2,a+gap/2+(step-gap)*fraction,10,fill=color,outline='')
    if v is None:
        bar.create_line(1,6,w-1,6,fill=MUTED,dash=(2,4))
    if key[1]=='temp' and v is not None:
        x=max(1,min(w-1,w*threshold/100)); bar.create_line(x,0,x,12,fill=AMBER,width=1)

def led(col,v,threshold=95,kind=None):
    key=(col,kind or ('usage' if col==3 else 'temp'))
    led_states[key]=(v if v is not None and math.isfinite(v) else None,threshold)
    redraw_led(key)

def usage_meter(col,v):
    if v is None or not math.isfinite(v) or not 0<=v<=100: v=None
    usage_values[col].config(text=f'{v:.1f} %' if v is not None else 'N/D',fg='#78bce9' if v is not None else MUTED)
    led(col,v,kind='usage')

temperature=meter(0,'CPU','AMD · k10temp')
nvidia_temp=meter(1,'GPU NVIDIA','Sensor GPU')
amd_temp=meter(2,'GPU AMD','Integrada · edge/temp1')
ram_meter=meter(3,'RAM','Usada / total'); ram_detail=label(main,'RAM: --',10,MUTED); ram_detail.pack(pady=(3,0))
notebook=ttk.Notebook(main); notebook.pack(fill='both',expand=True,padx=12,pady=(5,3))
monitor=tk.Frame(notebook,bg=BG); setup=tk.Frame(notebook,bg=BG)
notebook.add(monitor,text=i18n.tr('Monitor')); notebook.add(setup,text=i18n.tr('Controles'))
frequency_tab=tk.Frame(notebook,bg=BG); notebook.add(frequency_tab,text='CPU Power')
about_tab=tk.Frame(notebook,bg=BG); notebook.add(about_tab,text=i18n.tr('Acerca de'))
process_tab=tk.Frame(notebook,bg=BG); notebook.add(process_tab,text='Processes')
process_panel=ProcessPanel(process_tab,root,notebook)
fan_tab=tk.Frame(notebook,bg=BG); notebook.add(fan_tab,text='Fan Lab')
fanlab=FanLab(fan_tab,root,admin,bypass_ui)
about_card=tk.Frame(about_tab,bg=PANEL); about_card.pack(fill='x',padx=10,pady=8)
label(about_card,'GAMÍN THERMAL CONTROLLER',16,AMBER).pack(anchor='w',padx=12,pady=(12,2))
label(about_card,'Edición Linux · Beta',10,MUTED).pack(anchor='w',padx=12)
label(about_card,'0.4.3 Boot Recovery',19,FG).pack(anchor='w',padx=12,pady=(2,8))
for about_key,about_value in [('Desarrollado por','Juan Pablo Alfonso (JP Alfonso)'),('Proyecto y marca','Gamín de Río · Gamín Software Labs'),('Fecha de esta edición','7 de diciembre de 2026')]:
    label(about_card,about_key,9,MUTED).pack(anchor='w',padx=12,pady=(4,0))
    label(about_card,about_value,11,FG).pack(anchor='w',padx=12)
label(about_card,'Monitorización y gestión térmica para Linux.',10,FG,wraplength=510,justify='left').pack(anchor='w',padx=12,pady=(12,6))
label(about_card,'Créditos técnicos',9,AMBER).pack(anchor='w',padx=12)
label(about_card,'RyzenAdj, Linux CPUFreq, NVIDIA nvidia-smi y LenovoLegionLinux (según disponibilidad).',9,MUTED,wraplength=510,justify='left').pack(anchor='w',padx=12,pady=(2,8))
label(about_card,'Versión experimental. Los controles dependen del hardware y no sustituyen las protecciones térmicas de fábrica.',9,MUTED,wraplength=510,justify='left').pack(anchor='w',padx=12,pady=(0,8))
def open_project_about():
    import webbrowser
    webbrowser.open('https://launchpad.net/gamin-thermal')
ttk.Button(about_card,text='Página del proyecto',command=open_project_about).pack(anchor='w',padx=12,pady=(0,12))
notebook._gamin_tip='tabs'
def size_tab(*_):
    tab=notebook.nametowidget(notebook.select()); notebook.configure(height=max(1,tab.winfo_reqheight()))
notebook.bind('<<NotebookTabChanged>>',lambda _:root.after_idle(size_tab))
cpu_panel=tk.Frame(monitor,bg=PANEL); cpu_panel.pack(fill='x',padx=12,pady=(6,0))
model,cores,threads=cpu_identity()
label(cpu_panel,model,11,FG,wraplength=620).pack(pady=(4,0))
quick=tk.Frame(cpu_panel,bg=PANEL); quick.pack(pady=2)
advanced_btn=tk.Button(quick,text='Información avanzada',command=open_advanced,bg='#465057',fg=FG,relief='flat'); advanced_btn.pack(side='left',padx=3)
manual_button=tk.Button(quick,text='Control manual del CPU ↗',command=lambda:notebook.select(frequency_tab),bg='#41494e',fg=FG,relief='flat'); manual_button.pack(side='left',padx=3)
label(cpu_panel,f'Núcleos físicos: {cores or "N/D"}   |   Hilos lógicos: {threads or "N/D"}   |   Linux {platform.release()}',9,MUTED).pack()
cpu_stats=label(cpu_panel,'Frecuencia media/máx.: -- GHz   |   Uso CPU: -- %',11); cpu_stats.pack(pady=3)
cpu_policy=label(cpu_panel,'Controlador: --   |   Gobernador: --   |   Turbo: --',9,MUTED); cpu_policy.pack(pady=(0,5))
advanced_panel=tk.Frame(cpu_panel,bg=BG)
adv_scroll=tk.Scrollbar(advanced_panel); adv_scroll.pack(side='right',fill='y')
advanced_view=tk.Text(advanced_panel,height=8,bg=BG,fg=FG,wrap='word',font=('DejaVu Sans Mono',10),yscrollcommand=adv_scroll.set,highlightthickness=0); advanced_view.pack(fill='both',expand=True); adv_scroll.config(command=advanced_view.yview)
gpu_details=label(monitor,'NVIDIA · Consumo: -- W  |  Uso: -- %',10,MUTED); gpu_details.pack(pady=(4,0))
gpu_warning=label(monitor,'GPU: monitorización sin cambios de potencia o frecuencia.',10,MUTED); gpu_warning.pack()
alert_value=tk.IntVar(value=load_alert()); saved_alert=load_alert(); last_nv=None
alert_panel=tk.Frame(setup,bg=PANEL); alert_panel.pack(fill='x',padx=12,pady=(5,0))
label(alert_panel,'Alerta NVIDIA (°C)',10,MUTED).pack(side='left',padx=8)
tk.Spinbox(alert_panel,from_=60,to=95,width=4,textvariable=alert_value).pack(side='left',padx=4,pady=5)
def show_alert():
    if last_nv is None: gpu_warning.config(text='GPU NVIDIA: sensor no disponible o en espera.',fg=MUTED)
    elif last_nv>=saved_alert: gpu_warning.config(text=f'ALERTA NVIDIA: {last_nv:.0f} °C (umbral {saved_alert} °C). Consulta el modo desatendido.',fg=RED)
    else: gpu_warning.config(text=f'NVIDIA: normal respecto a alerta de {saved_alert} °C.',fg=GREEN)
def save_alert():
    global saved_alert
    try:
        v=alert_value.get()
        if not 60<=v<=95: raise ValueError('Selecciona entre 60 y 95 °C.')
        CONFIG.parent.mkdir(parents=True,exist_ok=True)
        fd, path=tempfile.mkstemp(dir=str(CONFIG.parent))
        try:
            with os.fdopen(fd,'w') as f: json.dump({'alert':v},f)
            os.replace(path,CONFIG)
        finally:
            if os.path.exists(path): os.unlink(path)
        saved_alert=v; show_alert(); return True
    except (OSError,ValueError,tk.TclError) as e:
        messagebox.showerror('Alerta NVIDIA',str(e)); return False
tk.Button(alert_panel,text='Guardar alerta',command=save_alert,bg='#354555',fg=FG,relief='flat').pack(side='left',padx=6)
def gpu_diagnostic():
    exe=shutil.which('nvidia-smi')
    if not exe:
        messagebox.showinfo('Diagnóstico NVIDIA','nvidia-smi no está disponible.'); return
    win=tk.Toplevel(root); win.title('Diagnóstico NVIDIA · solo lectura'); win.geometry('750x550'); win.configure(bg=BG)
    label(win,'Consulta de límites de temperatura y potencia',12).pack(pady=4)
    view=tk.Text(win,wrap='word',bg=PANEL,fg=FG); view.pack(fill='both',expand=True)
    view.insert('end','Consultando controlador...'); view.config(state='disabled')
    def query():
        try:
            r=subprocess.run([exe,'-q','-d','TEMPERATURE,POWER'],capture_output=True,text=True,timeout=10)
            return (r.stdout+'\n'+r.stderr).strip() or 'Sin datos.'
        except (OSError,subprocess.TimeoutExpired) as e: return str(e)
    task=executor.submit(query)
    def done():
        if not win.winfo_exists(): return
        if not task.done(): win.after(200,done); return
        view.config(state='normal'); view.delete('1.0','end'); view.insert('end',task.result()); view.config(state='disabled')
    win.after(100,done)
tk.Button(alert_panel,text='Diagnóstico',command=gpu_diagnostic,bg='#354555',fg=FG,relief='flat').pack(side='right',padx=8)
info=tk.Frame(monitor,bg=PANEL); info.pack(fill='x',padx=12,pady=5)
settings=label(info,'Límite configurado: --',11); settings.pack(pady=(3,1))
effective=label(info,'Límite efectivo: --',9); effective.pack()
boot=label(info,'Inicio automático: --',10,MUTED); boot.pack(pady=(1,3))
label(monitor,'HISTORIAL CPU (verde) / NVIDIA (azul) · aprox. 4 min',10,MUTED).pack()
chart=tk.Canvas(monitor,bg=PANEL,height=70,highlightthickness=0); chart.pack(fill='x',padx=12,pady=5)
stats=label(monitor,'Mín. --  |  Máx. --  |  Media --',10,MUTED); stats.pack()
label(setup,'LÍMITE TÉRMICO',11,MUTED).pack(pady=(8,0))
value=tk.IntVar(value=configured())
slider=tk.Scale(setup,from_=70,to=95,resolution=1,orient='horizontal',variable=value,length=350,bg=BG,fg=FG,troughcolor=PANEL,highlightthickness=0); slider.pack(pady=(0,1)); controls.append(slider)
notice=label(setup,'',9,MUTED,wraplength=640); notice.pack()
buttons=tk.Frame(setup,bg=BG); buttons.pack(fill='x',padx=12,pady=4)
buttons.grid_columnconfigure(0,weight=1); buttons.grid_columnconfigure(1,weight=1)
def button(text,fn):
    b=tk.Button(buttons,text=text,command=fn,bg=PANEL,fg=FG,activebackground='#354555',activeforeground=FG,relief='flat',pady=6)
    i=len(controls)-1
    b.grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=2); controls.append(b)
def poll_action():
    global child, closing_after_save
    if child is None: return
    code=child.poll()
    if code is None:
        root.after(250,poll_action); return
    out,err=child.communicate(); child=None
    for w in controls: w.config(state='normal')
    if code==0: notice.config(text=(out.strip() or 'Cambio guardado. Verificando estado del servicio.')[-400:],fg=GREEN)
    else: notice.config(text='No se completó la operación.',fg=RED); messagebox.showerror('Control térmico', (err or out or 'Operación cancelada o permisos no concedidos.')[-1500:])
    refresh_bypass(); refresh_state(); refresh_adaptive()
    if code==0 and notebook.select()==str(frequency_tab):
        open_frequency(root,action,frequency_tab,manual_locked); root.after_idle(size_tab)
    if code!=0:
        ac=adapt_config(); adaptive_enabled.set(ac.get('enabled',False)); adaptive_target.set(ac.get('target',85))
    if closing_after_save:
        closing_after_save=False
        if code==0: finish_close()
def action(*args, helper='/usr/local/bin/gamin-thermal-control'):
    global child
    if child is not None: return
    if bypass_ui() and args[:1]!=('bypass',):
        messagebox.showwarning('Bypass','BYPASS: intervenciones bloqueadas.'); return False
    try:
        child=admin.action(helper,args)
        for w in controls: w.config(state='disabled')
        notice.config(text='Esperando autorización administrativa...',fg=MUTED)
        root.after(250,poll_action); return True
    except OSError as e:
        messagebox.showerror('Control térmico',str(e)); return False
def reset():
    value.set(95); action('limit','95')
def stop():
    if messagebox.askyesno('Desactivar protección','Se detendrá el servicio y su inicio automático. Se conservará el límite guardado, pero el firmware podría cambiarlo sin vigilancia. ¿Continuar?'):
        action('stop')
button('Aplicar y guardar límite',lambda:action('limit',str(value.get())))
button('Restaurar valor predeterminado (95 °C)',reset)
button('Activar protección e inicio automático',lambda:action('start'))
button('Detener vigilancia (conservar límite)',stop)
# GT-001: independent thermal limit
manual_thermal_widgets=[controls[-3],controls[-1]]
def gpu_emergency():
    if messagebox.askyesno('Emergencia NVIDIA','Reducir el límite actual de potencia aproximadamente un 25 %, dentro del rango permitido por NVIDIA. No se cancelarán procesos, pero pueden ir más despacio. ¿Aplicar ahora?'):
        action('emergency',helper='/usr/local/bin/gamin-gpu-emergency')
def gpu_restore():
    action('restore',helper='/usr/local/bin/gamin-gpu-emergency')
emergency_panel=tk.Frame(setup,bg=PANEL); emergency_panel.pack(fill='x',padx=12,pady=4)
label(emergency_panel,'NVIDIA · protección de emergencia manual',10,MUTED).pack(pady=(4,0))
gpu_limit_status=label(emergency_panel,'Límite actual: --',10); gpu_limit_status.pack()
row=tk.Frame(emergency_panel,bg=PANEL); row.pack(fill='x',pady=4)
for title,fn in [('Reducir potencia (emergencia)',gpu_emergency),('Restaurar potencia anterior',gpu_restore)]:
    b=tk.Button(row,text=title,command=fn,bg='#354555',fg=FG,relief='flat'); b.pack(side='left',expand=True,fill='x',padx=3); controls.append(b)
    if fn==gpu_restore: manual_thermal_widgets.append(b)
GUARD_CFG=Path('/etc/gamin-thermal-guard.json')
GUARD_STATUS=Path('/run/gamin-thermal-guard/status.json')
GUARD_DEFAULT={'gpu_auto':False,'shutdown':False,'critical_action':'poweroff','gpu_hot':85,'cpu_off':100,'gpu_off':90,'hold':30}
def guard_config():
    try: return {**GUARD_DEFAULT, **json.loads(GUARD_CFG.read_text())}
    except FileNotFoundError: return GUARD_DEFAULT.copy()

def guard_options():
    try: c=guard_config()
    except Exception as e: messagebox.showerror('Modo desatendido',str(e)); return
    win=tk.Toplevel(root); win.title('Modo desatendido · protección de emergencia'); win.configure(bg=BG); win.transient(root)
    win.geometry('610x505')
    label(win,'PROTECCIÓN DESATENDIDA',17,GREEN).pack(pady=12)
    variables={k:(tk.BooleanVar(win,value=v) if type(v) is bool else tk.StringVar(win,value=v) if type(v) is str else tk.IntVar(win,value=v)) for k,v in c.items() if k in GUARD_DEFAULT}
    for key,title in [('gpu_auto','Reducir potencia NVIDIA automáticamente (si compatible)'),('shutdown','Permitir acción crítica automática (suspender o apagar)')]:
        tk.Checkbutton(win,text=title,variable=variables[key],bg=BG,fg=FG,selectcolor=PANEL,activebackground=BG,activeforeground=FG).pack(anchor='w',padx=12,pady=5)
    row=tk.Frame(win,bg=BG); row.pack(fill='x',padx=12,pady=4)
    label(row,'Acción crítica:').pack(side='left')
    for val,title in [('suspend','Suspender'),('poweroff','Apagar')]:
        tk.Radiobutton(row,text=title,value=val,variable=variables['critical_action'],bg=BG,fg=FG,selectcolor=PANEL,activebackground=BG,activeforeground=FG).pack(side='left',padx=8)
    for key,title,lo,hi in [('gpu_hot','Reducir GPU a partir de (°C)',75,88),('cpu_off','Acción crítica por CPU (°C)',96,100),('gpu_off','Acción crítica por NVIDIA (°C)',85,95),('hold','Tiempo crítico sostenido (s)',10,120)]:
        row=tk.Frame(win,bg=BG); row.pack(fill='x',padx=12,pady=4)
        label(row,title).pack(side='left'); tk.Spinbox(row,from_=lo,to=hi,width=5,textvariable=variables[key]).pack(side='right')
    label(win,'GPU: reducción aproximada del 25 % tras 10 s; recuperación 7 °C por debajo del umbral durante 60 s. Desactivar conserva cualquier reducción ya aplicada; puedes restaurarla manualmente.',10,MUTED,wraplength=515,justify='left').pack(padx=15,pady=8)
    label(win,'Suspender puede invalidar tareas CUDA; apagar puede perder datos sin guardar. Sin autorización no se ejecutará ninguna de las dos acciones.',10,AMBER,wraplength=515).pack(pady=4)
    def save():
        try: data={k:v.get() for k,v in variables.items()}
        except tk.TclError: messagebox.showerror('Opciones','Valores inválidos',parent=win); return
        if data['shutdown'] and (data!=c) and not messagebox.askyesno('Autorizar acción crítica',('Se permite suspender el equipo (la tarea CUDA puede fallar).' if data['critical_action']=='suspend' else 'Se permite apagar el equipo (puede perderse trabajo).')+' Si la temperatura crítica persiste, actuará sin pedir confirmación. ¿Confirmar?',parent=win): return
        if action('save',json.dumps(data),helper='/usr/local/bin/gamin-thermal-guard'): win.destroy()
    tk.Button(win,text='Aplicar y guardar opciones',command=save,bg='#354555',fg=FG,relief='flat',pady=7).pack(fill='x',padx=12,pady=7)
    tk.Button(win,text='Cancelar',command=win.destroy,bg=PANEL,fg=FG,relief='flat').pack(pady=3)

guard_panel=tk.Frame(setup,bg=PANEL); guard_panel.pack(fill='x',padx=12,pady=5)
label(guard_panel,'MODO DESATENDIDO',11,GREEN).pack(pady=4)
guard_text=label(main,'Consultando guardia...',9,wraplength=690); guard_text.pack(before=notebook,padx=8,pady=2)
tk.Button(guard_panel,text='Opciones de emergencia ↗',command=guard_options,bg='#354555',fg=FG,relief='flat',pady=5).pack(pady=6)
def refresh_guard():
    for key in ('gpu','critical'): lamps[key].set('off' if bypass_ui() else 'wait')
    try:
        c=guard_config(); s=json.loads(GUARD_STATUS.read_text()); fresh=0<=time.time()-s['time']<25
        if bypass_ui(): c['gpu_auto']=False
        active=cmd('systemctl','is-active','gamin-thermal-guard.service').stdout.strip()=='active'
        if fresh and active and not s.get('sensor_error'):
            for key,flag in [('gpu','gpu_auto'),('critical','shutdown')]:
                lamps[key].set('on' if c.get(flag) is True and s.get(flag) is True else 'off' if c.get(flag) is False and s.get(flag) is False else 'wait')
        guard_text.config(text=('Guardia activa' if fresh and active and not s.get('sensor_error') else 'Guardia sin confirmar / sensor no disponible')+' | GPU auto: '+('SÍ' if c['gpu_auto'] else 'NO')+' | Acción crítica: '+(('SUSPENDER' if c['critical_action']=='suspend' else 'APAGAR') if c['shutdown'] else 'NO')+'\n'+str(s.get('event',''))[:220],fg=GREEN if fresh and active and not s.get('sensor_error') else AMBER)
    except Exception as e: guard_text.config(text='Guardia sin confirmar: '+str(e),fg=AMBER)

ADAPT_CFG=Path('/etc/gamin-thermal-adaptive.json')
ADAPT_STATUS=Path('/run/gamin-thermal-adaptive/status.json')
def adapt_config():
    try: return json.loads(ADAPT_CFG.read_text())
    except (OSError,ValueError): return {'enabled':False,'target':85}

def fans():
    result=[]
    for h in sorted(Path('/sys/class/hwmon').glob('hwmon*')):
        driver=read_text(h/'name') or 'hwmon'
        for f in sorted(h.glob('fan[0-9]*_input')):
            if not re.fullmatch(r'fan[0-9]+_input',f.name): continue
            try:
                rpm=int(f.read_text()); prefix=f.name[:-6]
                name=read_text(h/(prefix+'_label')) or prefix
                rawmax=read_text(h/(prefix+'_max'))
                maximum=int(rawmax) if rawmax and rawmax.isdigit() else None
                if rpm>=0: result.append((str(h.resolve())+'/'+prefix,driver+' '+name,rpm,maximum if maximum and maximum>=rpm else None))
            except (OSError,ValueError): pass
    return result

adapt_summary=label(monitor,'PPT sostenido: N/D',10,MUTED); adapt_summary.pack(pady=2)
fan_panel=tk.Frame(monitor,bg=PANEL); fan_panel.pack(fill='x',padx=12,pady=3)
fan_summary=label(fan_panel,'Ventiladores: N/D · Automático de fábrica',9,MUTED,wraplength=650); fan_summary.pack(pady=2)
fan_summary._gamin_tip='fans'
fan_rows=tk.Frame(fan_panel,bg=PANEL); fan_rows.pack(fill='x',padx=8,pady=2)
fan_items={}
def render_fans(data):
    keys={d[0] for d in data}
    for key in set(fan_items)-keys: fan_items.pop(key)[0].destroy()
    for key,name,rpm,maximum in data:
        if key not in fan_items:
            row=tk.Frame(fan_rows,bg=PANEL); row.pack(fill='x',pady=1)
            n=label(row,name,9,MUTED); n.pack(side='left')
            v=label(row,'N/D',10,FG,width=12); v.pack(side='right')
            bar=tk.Canvas(row,height=12,bg=PANEL,highlightthickness=0,width=160); bar.pack(side='right',fill='x',expand=True,padx=6)
            fan_items[key]=(row,v,bar)
            for w in (row,n,v,bar): w._gamin_tip='fan_rpm'
        row,v,bar=fan_items[key]; v.config(text=f'{rpm} RPM'); bar.delete('all')
        width=max(160,bar.winfo_width()); step=width/24
        for i in range(24):
            fill='#78bce9' if maximum and (i+0.5)/24<=rpm/maximum else '#202427'
            bar.create_rectangle(i*step+1,2,(i+1)*step-1,10,fill=fill,outline='')
        if not maximum: bar.create_line(1,6,width-1,6,fill=MUTED,dash=(2,4))
    fan_summary.config(text='Ventiladores: Fan Lab · '+str(fanlab.state.cget('text')) if data else 'Ventiladores: N/D')

adapt_panel=tk.Frame(setup,bg=PANEL); adapt_panel.pack(fill='x',padx=12,pady=5)
label(adapt_panel,'ADAPTACIÓN DINÁMICA',11,AMBER).pack(pady=(5,1))
a_conf=adapt_config(); adaptive_enabled=tk.BooleanVar(value=a_conf.get('enabled',False)); adaptive_target=tk.IntVar(value=a_conf.get('target',85))
a_row=tk.Frame(adapt_panel,bg=PANEL); a_row.pack(fill='x',padx=7,pady=3)
a_check=tk.Checkbutton(a_row,text='Adaptación dinámica de potencia',variable=adaptive_enabled,bg=PANEL,fg=FG,selectcolor=BG,activebackground=PANEL,activeforeground=FG); a_check.pack(side='left')
a_label=label(a_row,'Temperatura objetivo (°C)',9,MUTED); a_label.pack(side='left',padx=5)
a_spin=tk.Spinbox(a_row,from_=65,to=92,width=4,textvariable=adaptive_target); a_spin.pack(side='right')
def save_adaptive():
    try:
        target=adaptive_target.get()
        if not 65<=target<=92: raise ValueError('65–92 °C')
        enabled=bool(adaptive_enabled.get())
        if enabled and not adapt_config().get('enabled') and not messagebox.askyesno('ADAPTACIÓN DINÁMICA','Control experimental. Puede reducir el rendimiento. ¿Activar?'):
            adaptive_enabled.set(False); return
        action('save',json.dumps({'enabled':enabled,'target':target}),helper='/usr/local/bin/gamin-thermal-adaptive')
    except (ValueError,tk.TclError) as e: messagebox.showerror('ADAPTACIÓN DINÁMICA',str(e))
a_check.configure(command=save_adaptive); controls.extend([a_check,a_spin])
a_save=tk.Button(adapt_panel,text='Guardar adaptación',command=save_adaptive,bg='#354555',fg=FG,relief='flat'); a_save.pack(fill='x',padx=7,pady=3); controls.append(a_save)
fan_notice=label(adapt_panel,'Ventiladores: control manual no validado · Automático de fábrica',9,MUTED,wraplength=620); fan_notice.pack(pady=2); fan_notice._gamin_tip='fans'
mode_notice=label(adapt_panel,'',9,AMBER); mode_notice.pack(pady=2); mode_notice._gamin_tip='exclusive'
a_status=label(adapt_panel,'PPT sostenido: N/D',9,MUTED,wraplength=620); a_status.pack(pady=3)
for widget,key in [(a_check,'adaptive'),(a_label,'adaptive_target'),(a_spin,'adaptive_target'),(a_save,'adaptive_save'),(a_status,'adaptive_status'),(adapt_summary,'adaptive_status'),(fan_summary,'fans')]: widget._gamin_tip=key

def refresh_adaptive():
    lamps['adaptive'].set('off' if bypass_ui() else 'wait')
    def fmt(v): return f'{v:.1f}' if isinstance(v,(int,float)) and math.isfinite(v) else 'N/D'
    try:
        d=json.loads(ADAPT_STATUS.read_text())
        if not 0<=time.time()-d['time']<30: raise ValueError('stale')
        if not bypass_ui():
            phase=d.get('state','')
            lamps['adaptive'].set('on' if phase=='Native AMD thermal regulation' and adapt_config().get('enabled') is True else 'off' if phase=='Disabled' and not adapt_config().get('enabled') else 'fault' if str(phase).startswith('Error:') else 'wait')
        text=f"PPT sostenido: {fmt(d.get('watts'))} W  |  Tope: {fmt(d.get('cap'))} W  |  Temperatura objetivo efectiva: {fmt(d.get('target'))} °C"
        adapt_summary.config(text=text); a_status.config(text=text+'\n'+i18n.tr(str(d.get('state',''))))
    except (OSError,ValueError,KeyError,TypeError):
        adapt_summary.config(text='PPT sostenido: N/D'); a_status.config(text='Servicio de adaptación sin confirmar')
    render_fans(fans())
    try:
        exclusive=bypass_ui() or adapt_config().get('enabled',False) or any(json.loads(x.read_text()) for x in (Path('/run/gamin-thermal-adaptive/session.json'),Path('/run/gamin-thermal-adaptive/manual-session.json')) if x.exists())
    except (OSError,ValueError): exclusive=True
    for w in manual_thermal_widgets: w.config(state='disabled' if exclusive or child is not None else 'normal')
    mode_notice.config(text='BYPASS: intervenciones bloqueadas.' if bypass_ui() else 'Modo exclusivo: controles manuales bloqueados' if exclusive else 'Controles manuales disponibles')

label(setup,'Cerrar ventana: CPU y guardia desatendida siguen activos según configuración.',10,MUTED).pack(pady=6)
def refresh_state():
    lamps['thermal'].set('off' if bypass_ui() else 'wait')
    if bypass_ui():
        status.config(text='BYPASS · monitorización pasiva',fg=AMBER)
        try:
            d=json.loads(Path('/run/gamin-thermal-recovery/status.json').read_text())
            effective.config(text=d.get('message','No confirmado')[:180],fg=GREEN if d.get('state')=='verified' else AMBER)
        except (OSError,ValueError,TypeError): effective.config(text='Restauración sin verificar; pulsar BYPASS tras reiniciar',fg=AMBER)
        return configured()
    active=cmd('systemctl','is-active',UNIT).stdout.strip()=='active'
    enabled=cmd('systemctl','is-enabled',UNIT).stdout.strip()=='enabled'
    limit=configured(); settings.config(text=f'Límite configurado: {limit} °C')
    boot.config(text='Inicio automático: '+('SÍ' if enabled else 'NO'))
    verified=None
    if active:
        log=cmd('journalctl','-u',UNIT,'--since','15 seconds ago','-n','20','-o','cat','--no-pager')
        lines=[line for line in log.stdout.splitlines() if 'CPU:' in line or 'ERROR:' in line]
        if lines and 'ERROR:' not in lines[-1]:
            match=re.search(r'Limite:\s*([0-9.]+) C',lines[-1]); verified=float(match.group(1)) if match else None
    if not active:
        lamps['thermal'].set('off')
        status.config(text='SERVICIO NO ACTIVO',fg=RED); effective.config(text='Límite efectivo: no comprobado',fg=MUTED)
    elif verified is None:
        status.config(text='SERVICIO ACTIVO · límite sin verificar',fg=AMBER); effective.config(text='Límite efectivo: esperando registro accesible',fg=MUTED)
    else:
        expected=limit
        try:
            ac=adapt_config(); session=json.loads(Path('/run/gamin-thermal-adaptive/session.json').read_text()) if Path('/run/gamin-thermal-adaptive/session.json').exists() else None
            if ac.get('enabled'): expected=min(limit,ac['target'])
            elif session and session.get('native'): expected=min(limit,session['target'])
        except (OSError,ValueError,TypeError,KeyError): pass
        ok=abs(verified-expected)<0.1
        lamps['thermal'].set('on' if ok else 'wait')
        status.config(text='PROTECCIÓN ACTIVA' if ok else 'LÍMITE NO CONFIRMADO',fg=GREEN if ok else AMBER)
        effective.config(text=f'Último límite leído del firmware: {verified:.1f} °C',fg=GREEN if ok else AMBER)
    return limit

def tick():
    global future, last_nv, last_cpu_data, last_gpu_extra
    if future is not None and future.done():
        try:
            nv,amd,power,utilization,amd_usage,last_gpu_extra=future.result()
            usage_meter(1,utilization); usage_meter(2,amd_usage)
            last_nv=nv; show_alert(); led(1,nv,saved_alert); led(2,amd,90)
            cap=last_gpu_extra.get('power.limit','N/D'); saved=Path('/var/lib/gamin-thermal/gpu-emergency.json').exists()
            gpu_limit_status.config(text=f'Límite NVIDIA: {cap}'+(' W' if cap.replace('.','',1).isdigit() else '')+(' · recuperación guardada' if saved else ' · sin reducción registrada'))
            gpu_details.config(text="NVIDIA · Consumo: "+(f"{power:.1f} W" if power is not None else "N/D")+"  |  Uso: "+(f"{utilization:.0f} %" if utilization is not None else "N/D"))
            nvidia_temp.config(text=f'{nv:.0f} °C' if nv is not None else 'N/D',fg='#70baff' if nv is not None else MUTED)
            amd_temp.config(text=f'{amd:.1f} °C' if amd is not None else 'N/D',fg=FG if amd is not None else MUTED)
            gpu_history.append(nv)
        except Exception:
            nvidia_temp.config(text='N/D',fg=MUTED); amd_temp.config(text='N/D',fg=MUTED); gpu_history.append(None)
            last_nv=None; last_gpu_extra={}; show_alert(); led(1,None); led(2,None); usage_meter(1,None); usage_meter(2,None); gpu_details.config(text='NVIDIA · Consumo: N/D  |  Uso: N/D'); gpu_limit_status.config(text='Límite NVIDIA: N/D')
        future=None
    if future is None: future=executor.submit(gpu_temperatures)
    try:
        resources(); refresh_bypass(); refresh_guard(); refresh_adaptive(); d=cpu_dynamic(); last_cpu_data=d; usage_meter(0,d['usage'])
        m=memory_data()
        if m:
            ram_meter.config(text=f"{m['pct']:.1f} %",fg=AMBER if m['pct']>=85 else FG); led(3,m['pct'],95)
            ram_detail.config(text=f"RAM: {m['used']:.2f} / {m['total']:.2f} GiB  |  Disponible: {m['available']:.2f} GiB  |  Swap: {m['swap_used']:.2f} GiB")
        else: ram_meter.config(text="N/D"); led(3,None)
        refresh_advanced()
        ghz=lambda v: f'{v:.2f}' if v is not None else 'N/D'
        usage=f"{d['usage']:.0f} %" if d['usage'] is not None else 'N/D'
        cpu_stats.config(text=f"Frecuencia media/máx.: {ghz(d['avg'])} / {ghz(d['peak'])} GHz  |  Uso: {usage}")
        cpu_policy.config(text=f"{d['driver']}  |  {d['governor']}  |  Turbo: {d['boost']}  |  Tope: {ghz(d['cap'])} GHz")
        t=temp(); limit=refresh_state(); history.append(t)
        color=RED if t>=limit else AMBER if t>=limit-7 else GREEN
        temperature.config(text=f'{t:.1f} °C',fg=color); led(0,t,limit)
        stats.config(text=f'Mín. {min(history):.1f} °C  |  Máx. {max(history):.1f} °C  |  Media {sum(history)/len(history):.1f} °C')
        chart.delete('all'); w=max(chart.winfo_width(),200); h=chart.winfo_height(); y=lambda v: h-8-max(0,min(v,110))*(h-16)/110
        for v in (40,60,80,100):
            chart.create_line(30,y(v),w-8,y(v),fill='#344453'); chart.create_text(14,y(v),text=str(v),fill=MUTED,font=('DejaVu Sans',8))
        if not bypass_ui(): chart.create_line(30,y(limit),w-8,y(limit),fill=RED,dash=(5,4))
        pts=[]
        for i,v in enumerate(history): pts.extend([30+i*(w-38)/119,y(v)])
        if len(pts)>=4: chart.create_line(*pts,fill=GREEN,width=2)
        segment=[]
        for i,v in enumerate(gpu_history):
            if v is None:
                if len(segment)>=4: chart.create_line(*segment,fill='#70baff',width=2)
                segment=[]
            else: segment.extend([30+i*(w-38)/119,y(v)])
        if len(segment)>=4: chart.create_line(*segment,fill='#70baff',width=2)
    except Exception as e:
        if not bypass_ui():
            for key in ('thermal','adaptive','gpu','critical'): lamps[key].set('wait')
        temperature.config(text='N/D',fg=MUTED); led(0,None); status.config(text='Datos no disponibles: '+str(e),fg=RED)
    hud.update(hud_samples())
    if hud.win is not None:
        hud.title_label.configure(text='GAMÍN / HUD · BYPASS' if bypass_ui() else 'GAMÍN / HUD')
    root.after_idle(size_tab)
    root.after(2000 if root.state()!='withdrawn' or hud.visible else 5000,tick)
def finish_close():
    process_panel.close()
    hud.close()
    admin.close()
    executor.shutdown(wait=False, cancel_futures=True)
    tray.close(); instance.close(); root.destroy()
def close():
    global closing_after_save
    if child is not None:
        messagebox.showinfo('Control térmico','Hay un cambio administrativo en curso. Cierra la ventana cuando termine.'); return
    try:
        dirty_cpu=value.get()!=configured(); dirty_gpu=alert_value.get()!=saved_alert
    except (OSError,ValueError,AttributeError,tk.TclError) as e:
        if messagebox.askyesno('Cerrar',f'No se pueden validar los cambios ({e}). ¿Cerrar sin guardar?'): finish_close()
        return
    if bypass_ui(): finish_close(); return
    if adaptive_enabled.get()!=adapt_config().get('enabled',False) or adaptive_target.get()!=adapt_config().get('target',85):
        if not messagebox.askyesno('Cerrar','Hay cambios de adaptación sin guardar. ¿Cerrar sin guardarlos?'): return
    if dirty_cpu or dirty_gpu:
        answer=messagebox.askyesnocancel('Guardar opciones','Hay cambios sin guardar. ¿Guardarlos antes de cerrar?')
        if answer is None: return
        if answer:
            if dirty_gpu and not save_alert(): return
            if dirty_cpu:
                closing_after_save=True
                if not action('limit',str(value.get())): closing_after_save=False
                return
    finish_close()
def show_ui():
    hud.hide()
    root.deiconify(); root.lift(); root.focus_force(); admin.unlock()
def hide_ui():
    if child is not None: return
    if tray.available(): root.withdraw()
    else: root.iconify()
def minimize_event(e):
    if e.widget is root and root.state()=='iconic' and tray.available(): root.after_idle(root.withdraw)
def pump():
    tray.pump(); instance.poll(show_ui)
    if root.state()=='withdrawn' and not tray.available() and not hud.visible: root.deiconify()
    root.after(100,pump)
def tray_limit():
    hard=configured(); ac=adapt_config()
    if ac.get('enabled'): return min(hard,ac['target'])
    try:
        session=json.loads(Path('/run/gamin-thermal-adaptive/session.json').read_text())
        if session and session.get('native'): return min(hard,session['target'])
    except (OSError,ValueError,KeyError,TypeError): pass
    return hard
hud_keys={k:f'{k[0]}:{k[1]}' for k in leds}
def hud_samples():
    samples={hud_keys[k]:v for k,v in led_states.items()}
    for i in (1,2): samples[f'fan{i}']=(None,5659)
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        if read_text(h/'name')=='legion_hwmon':
            for i in (1,2):
                try: samples[f'fan{i}']=(int((h/f'fan{i}_input').read_text()),5659)
                except (OSError,ValueError): pass
            break
    return samples
hud=FloatingMeters(root,{'0:temp':('CPU','°C',GREEN),'0:usage':('Uso CPU','%','#78bce9'),'1:temp':('GPU NVIDIA','°C',GREEN),'1:usage':('NVIDIA %','%','#78bce9'),'2:temp':('GPU AMD','°C',GREEN),'2:usage':('AMD %','%','#78bce9'),'3:usage':('RAM','%','#bba3e5'),'fan1':('FAN 1',' RPM','#78bce9'),'fan2':('FAN 2',' RPM','#78bce9')},Path.home()/'.config/gamin-thermal/hud.json',show_ui,i18n.tr)
def show_hud(*_):
    if child is not None: return
    hud.update(hud_samples()); hud.show(); root.withdraw()
def bind_hud(w):
    w.bind('<Double-Button-1>',show_hud,add='+')
    for c in w.winfo_children(): bind_hud(c)
bind_hud(meters)
tk.Button(header,text='Flotante',command=show_hud,bg=PANEL,fg=AMBER,relief='flat').pack(side='right',padx=3)
tray=Tray(root,ICON,show_ui,close,i18n.tr,read_temperature=temp,read_limit=tray_limit,read_bypass=bypass_ui,preview=lambda: (hud.specs,hud.samples) if root.state() in ('withdrawn','iconic') and not hud.visible else None)
root.protocol('WM_DELETE_WINDOW',hide_ui); root.bind('<Unmap>',minimize_event,add='+')
# Only expose a quit button when the desktop has no tray; never make the UI unreachable.
exit_fallback=tk.Button(header,text='Salir del programa',command=close,bg=PANEL,fg=FG,relief='flat')
def fallback():
    if tray.available(): exit_fallback.pack_forget()
    elif not exit_fallback.winfo_ismapped(): exit_fallback.pack(side='right',padx=4)
    root.after(1500,fallback)
for widget,key in [(lang_box,'language'),(status,'status'),(guard_text,'guard'),(chart,'history'),(slider,'limit'),(ram_detail,'ram'),(cpu_stats,'frequency'),(cpu_policy,'policy'),(settings,'limit'),(effective,'effective'),(boot,'boot'),(gpu_details,'gpu_details'),(gpu_limit_status,'gpu_power'),(advanced_view,'advanced'),(gpu_warning,'alert'),(stats,'history'),(notice,'notice')]: widget._gamin_tip=key
def manual_locked():
    try:
        return bypass_ui() or child is not None or adapt_config().get('enabled',False) or any(json.loads(p.read_text()) for p in (Path('/run/gamin-thermal-adaptive/session.json'),Path('/run/gamin-thermal-adaptive/manual-session.json')) if p.exists())
    except (OSError,ValueError,TypeError): return True

def init_frequency(*_):
    if notebook.select()==str(frequency_tab) and not frequency_tab.winfo_children():
        open_frequency(root,action,frequency_tab,manual_locked)
        root.after_idle(size_tab)
notebook.bind('<<NotebookTabChanged>>',init_frequency,add='+')
install_help(root)
root.after_idle(size_tab)
if '--tray' not in sys.argv: root.after(500,admin.unlock)
root.after(100,pump); root.after(100,tick); root.after(1500,fallback)
if '--tray' in sys.argv: root.after(1800,lambda:hide_ui() if tray.available() else None)
# GT-008 POWER TIMER
from power_timer_ui import PowerTimer
power_timer_panel = PowerTimer(root, notebook)
root.title(root.title() + " | GT-008 Power Timer")
# GT-009 THERMAL SKIN BEGIN
from thermal_skin import ThermalSkin
thermal_skin_panel = ThermalSkin(root, notebook, globals())
root.title(root.title() + ' | GT-009.3 Appearance')
# GT-009 THERMAL SKIN END
root.mainloop()
