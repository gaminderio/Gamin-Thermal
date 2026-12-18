import tkinter as tk
from tkinter import ttk,messagebox
import json,subprocess,re
from pathlib import Path
from decimal import Decimal, InvalidOperation
import i18n
from i18n import tr

HELPER='/usr/local/bin/gamin-cpufreq-control'

# Numeric limits are not new hardware P-states. Keep the same policy request schema.
STRINGS={
'es':('Escribe cualquier límite en MHz dentro del rango. La lista muestra estados físicos anunciados; el intervalo debe incluir al menos uno por política.','Estados anunciados (MHz): ','Introduce un número válido en MHz (hasta tres decimales).','El intervalo debe estar dentro del rango de todas las políticas y contener al menos un estado disponible por política.','Controles bloqueados por el modo activo.'),
'en':('Type any limit in MHz within the range. The list shows reported hardware states; the interval must contain at least one per policy.','Reported states (MHz): ','Enter a valid MHz value (up to three decimal places).','The interval must be within every policy range and contain at least one available state per policy.','Controls locked by the active mode.'),
'pt':('Digite qualquer limite em MHz dentro da faixa. A lista mostra estados físicos informados; o intervalo deve incluir pelo menos um por política.','Estados informados (MHz): ','Digite um valor válido em MHz (até três casas decimais).','O intervalo deve estar dentro de todas as faixas e conter pelo menos um estado disponível por política.','Controles bloqueados pelo modo ativo.'),
'fr':('Saisissez toute limite en MHz dans la plage. La liste indique les états matériels ; un état au moins doit être inclus par politique.','États disponibles (MHz) : ','Saisissez une valeur en MHz valide (trois décimales au maximum).','La plage doit être valide et inclure au moins un état par politique.','Commandes verrouillées par le mode actif.'),
'zh':('可输入范围内任意 MHz 限值。列表显示硬件报告的频率状态；每项策略的区间至少应包含一个状态。','报告的频率状态 (MHz)：','请输入有效 MHz 数值（最多三位小数）。','区间必须位于所有策略的范围内，并且每项策略至少包含一个可用状态。','当前模式已锁定控制。'),
'ja':('範囲内の任意の MHz 制限値を入力できます。一覧はハードウェアの周波数状態で、各ポリシーの範囲に最低1つ必要です。','報告された周波数状態 (MHz)：','有効な MHz 値を入力してください（小数点以下3桁まで）。','すべてのポリシーの範囲内で、各ポリシーに最低1つの利用可能な状態が必要です。','現在のモードで操作がロックされています。'),
'ko':('범위 내의 MHz 제한값을 입력하세요. 목록은 보고된 하드웨어 상태이며 정책마다 최소 하나를 포함해야 합니다.','보고된 상태 (MHz): ','유효한 MHz 값을 입력하세요(소수점 이하 최대 3자리).','범위는 모든 정책의 한계 내에 있고 정책마다 가능한 상태가 하나 이상 포함되어야 합니다.','현재 모드에서 제어가 잠겨 있습니다.'),
'hi':('सीमा में कोई भी MHz मान लिखें। सूची हार्डवेयर की अवस्थाएँ दिखाती है; प्रत्येक नीति में कम से कम एक अवस्था होनी चाहिए।','उपलब्ध अवस्थाएँ (MHz): ','मान्य MHz मान लिखें (अधिकतम तीन दशमलव अंक)।','अंतराल सभी नीतियों की सीमा में हो और प्रत्येक में कम से कम एक उपलब्ध अवस्था हो।','सक्रिय मोड ने नियंत्रण लॉक किए हैं।')}
def msg(i): return STRINGS.get(getattr(i18n,'lang','en'),STRINGS['en'])[i]
def parse_mhz(text):
    try:
        raw=text.strip().replace(',','.')
        if not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,3})?',raw): raise ValueError
        n=Decimal(raw)
        if not n.is_finite() or not 0<n<=100000: raise ValueError
        k=n*1000
        if k!=k.to_integral_value(): raise ValueError
        return int(k)
    except (InvalidOperation,ValueError,OverflowError): raise ValueError(msg(2)) from None

def validate_range(rows,a,b):
    for p in rows:
        if not p['cpuinfo_min_freq']<=a<=b<=p['cpuinfo_max_freq'] or (p['available'] and not any(a<=f<=b for f in p['available'])):
            raise ValueError(msg(3))


def open_frequency(root,action,embedded=None,locked=lambda:False):
    if embedded is not None:
        for w in embedded.winfo_children(): w.destroy()
    try:
        data=json.loads(subprocess.check_output(['/usr/bin/python3',HELPER,'status'],text=True,timeout=4))
        policies=data['policies']
        if not policies: raise ValueError('No hay políticas CPUFreq disponibles.')
    except Exception as e:
        if embedded is not None: ttk.Label(embedded,text=str(e),wraplength=600).pack(pady=8)
        else: messagebox.showerror('Frecuencia CPU',str(e),parent=root)
        return
    win=embedded if embedded is not None else tk.Toplevel(root)
    if embedded is None: win.title('Gamín · Control manual CPU'); win.geometry('700x570'); win.transient(root)
    parent=root if embedded is not None else win
    outer=ttk.Frame(win,padding=16); outer.pack(fill='both',expand=True)
    ttk.Label(outer,text='CONTROL MANUAL DEL PROCESADOR',font=('DejaVu Sans',15,'bold')).pack(anchor='w',pady=(0,12))
    ttk.Label(outer,text=msg(0),wraplength=610).pack(anchor='w')
    options=[tr('Todas las políticas')]+list(policies)
    scope=tk.StringVar(win,value=options[0]); low=tk.StringVar(win); high=tk.StringVar(win); gov=tk.StringVar(win); turbo=tk.StringVar(win,value=tr('Sin cambios')); boot=tk.BooleanVar(win,value=bool((data.get('saved') or {}).get('boot')))
    def field(title,var,values=()):
        row=ttk.Frame(outer); row.pack(fill='x',pady=5)
        ttk.Label(row,text=title).pack(side='left'); cb=ttk.Combobox(row,textvariable=var,values=values,width=24); cb.pack(side='right'); return cb
    scopebox=field('Ámbito (CPU lógicas según política)',scope,options); scopebox.configure(state='readonly')
    detail=ttk.Label(outer,text='',wraplength=610); detail.pack(anchor='w',pady=4)
    states_label=ttk.Label(outer,text='',wraplength=610); states_label.pack(anchor='w',pady=2)
    bounds=[0,0]; scales=[]; numeric=[]; syncing=[False]
    def numeric_field(title,var):
        row=ttk.Frame(outer); row.pack(fill='x',pady=3)
        ttk.Label(row,text=title).pack(anchor='w')
        line=ttk.Frame(row); line.pack(fill='x')
        slider_var=tk.DoubleVar(win,value=0)
        def drag(value):
            if syncing[0] or locked(): return
            k=max(bounds[0],min(bounds[1],round(float(value)*1000)))
            var.set(f'{k/1000:g}')
        scale=tk.Scale(line,from_=0,to=1,resolution=1,orient='horizontal',showvalue=False,variable=slider_var,bg='#202529',fg='#e5eaeb',troughcolor='#394349',activebackground='#a1d869',highlightthickness=0,sliderlength=20)
        scale.pack(side='left',fill='x',expand=True,padx=(0,8)); scales.append(scale)
        def slide_event(_=None):
            if scale.cget('state')!='disabled': drag(slider_var.get())
        # Class bindings change the scale value; read it afterwards. No hardware calls.
        for ev in ('<Button-1>','<B1-Motion>','<ButtonRelease-1>','<KeyRelease>'):
            scale.bind(ev,lambda e:scale.after_idle(slide_event),add='+')
        def step(delta):
            if locked(): return
            try: k=parse_mhz(var.get())
            except ValueError: k=bounds[0]
            var.set(f'{max(bounds[0],min(bounds[1],k+delta*1000))/1000:g}')
        minus=ttk.Button(line,text='−',width=3,command=lambda:step(-1)); minus.pack(side='left')
        box=ttk.Entry(line,textvariable=var,width=10); box.pack(side='left',padx=3)
        plus=ttk.Button(line,text='+',width=3,command=lambda:step(1)); plus.pack(side='left'); numeric.extend((minus,box,plus))
        ttk.Label(line,text='MHz').pack(side='left',padx=3)
        def from_entry(*_):
            try: k=parse_mhz(var.get())
            except ValueError: return
            if bounds[0]<=k<=bounds[1] and not syncing[0]:
                syncing[0]=True
                try: slider_var.set(k/1000)
                finally: syncing[0]=False
        var.trace_add('write',from_entry)
        return box
    lo_box=numeric_field('Frecuencia mínima (MHz)',low); hi_box=numeric_field('Frecuencia máxima (MHz)',high); gov_box=field('Gobernador',gov); gov_box.configure(state='readonly')
    readback=ttk.Label(outer,text='',wraplength=650); readback.pack(anchor='w',pady=4)
    b_box=field('Turbo global',turbo,tuple(map(tr,('Sin cambios','Activado','Desactivado'))) if data['boost'] is not None else (tr('Sin cambios'),)); b_box.configure(state='readonly')
    ttk.Label(outer,wraplength=640,text='Turbo actual: '+{True:'Activado',False:'Desactivado',None:'No disponible'}[data['boost']]+' · El máximo Turbo no es un límite editable salvo que el driver lo exponga.').pack(anchor='w',pady=5)
    ttk.Checkbutton(outer,text='Reaplicar perfil al iniciar Linux (opcional)',variable=boot).pack(anchor='w',pady=5)
    ttk.Label(outer,text='Sin esta opción, se guardan los valores y el perfil, pero no se fuerza al reiniciar. Otros gestores de energía pueden cambiar las políticas.',wraplength=610).pack(anchor='w',pady=4)
    def selected(): return list(policies) if scope.get()==options[0] else [scope.get()]
    def refresh(*_):
        rows=[policies[k] for k in selected()]; lo=max(p['cpuinfo_min_freq'] for p in rows); hi=min(p['cpuinfo_max_freq'] for p in rows)
        discrete=[set(p['available']) for p in rows if p['available']]; allowed=sorted(x for x in set.intersection(*discrete) if lo<=x<=hi) if discrete else []
        fmt=lambda n: f'{n/1000:g}'
        bounds[:]=[lo,hi]
        syncing[0]=True
        try:
            for scale in scales: scale.configure(from_=lo/1000,to=max(lo,hi)/1000,resolution=1 if lo%1000==hi%1000==0 else .001)
        finally: syncing[0]=False
        states_label.configure(text=msg(1)+(' / '.join(', '.join(fmt(x) for x in sorted(s)) for s in dict.fromkeys(tuple(sorted(s)) for s in discrete)) if discrete else '—'))
        lows={p['scaling_min_freq'] for p in rows}; highs={p['scaling_max_freq'] for p in rows}; gs={p['governor'] for p in rows}
        # Mixed policies have no single current limit. Never silently apply a made-up value.
        low.set(fmt(next(iter(lows))) if len(lows)==1 else ''); high.set(fmt(next(iter(highs))) if len(highs)==1 else '')
        requested=(data.get('saved') or {}).get('requested',{})
        requests=[requested.get(k) for k in selected()]
        if requests and all(isinstance(r,dict) for r in requests):
            a={r.get('scaling_min_freq') for r in requests}; b={r.get('scaling_max_freq') for r in requests}
            if len(a)==len(b)==1 and all(isinstance(x,int) for x in a|b) and lo<=next(iter(a))<=next(iter(b))<=hi:
                low.set(fmt(next(iter(a)))); high.set(fmt(next(iter(b))))
        governors=sorted(set.intersection(*(set(p['governors']) for p in rows))); gov_box.configure(values=governors); gov.set(next(iter(gs)) if len(gs)==1 else '')
        detail.config(text=f'Rango común editable: {fmt(lo)}–{fmt(hi)} MHz | '+', '.join(sorted({p['driver'] for p in rows}))+'\nCPU lógicas: '+ ' / '.join(p['cpus'] for p in rows) + '\nFrecuencias actuales: '+ ' / '.join(fmt(int(p['current_freq'])) if (p.get('current_freq') or '').isdigit() else 'N/D' for p in rows)+' MHz')
    scopebox.bind('<<ComboboxSelected>>',refresh); refresh()
    def apply():
        try:
            if locked(): raise ValueError(msg(4))
            a=parse_mhz(low.get()); b=parse_mhz(high.get())
            validate_range([policies[k] for k in selected()],a,b)
            target={k:{'driver':policies[k]['driver'],'cpus':policies[k]['cpus'],'scaling_min_freq':a,'scaling_max_freq':b,'governor':gov.get()} for k in selected()}
            req={'policies':target,'boost':{tr('Sin cambios'):None,tr('Activado'):True,tr('Desactivado'):False}[turbo.get()],'boot':boot.get()}
            if not messagebox.askyesno('Aplicar perfil','Se modificarán los límites de frecuencia del CPU. Esto puede cambiar el rendimiento y el consumo. ¿Continuar?',parent=parent): return
            if locked(): raise ValueError('Modo exclusivo: controles manuales bloqueados')
            if action('apply',json.dumps(req),helper=HELPER) and embedded is None: win.destroy()
        except (ValueError,OverflowError) as e: messagebox.showerror('Frecuencia CPU',str(e),parent=parent)
    def restore():
        if messagebox.askyesno('Restaurar','Restaurar los valores previos al primer ajuste manual y quitar el perfil de arranque?',parent=parent):
            if locked(): return
            if action('restore',helper=HELPER) and embedded is None: win.destroy()
    apply_btn=ttk.Button(outer,text='Aplicar y guardar perfil',command=apply); apply_btn.pack(fill='x',pady=3)
    restore_btn=ttk.Button(outer,text='Restaurar configuración anterior',command=restore); restore_btn.pack(fill='x',pady=3)
    if embedded is None: ttk.Button(outer,text='Cerrar sin cambiar nada',command=win.destroy).pack(fill='x',pady=3)
    else: ttk.Button(outer,text='Actualizar datos CPUFreq',command=lambda:open_frequency(root,action,embedded,locked)).pack(fill='x',pady=3)
    jobs={}
    def show_readback():
        if not outer.winfo_exists(): return
        if outer.winfo_ismapped():
            try:
                vals=[]; cur=[]
                for k in selected():
                    path=Path('/sys/devices/system/cpu/cpufreq')/k
                    a=int((path/'scaling_min_freq').read_text()); b=int((path/'scaling_max_freq').read_text())
                    vals.append(f'{a/1000:g}–{b/1000:g}')
                    try: cur.append(int((path/'scaling_cur_freq').read_text())/1000)
                    except (OSError,ValueError): pass
                actual=' / '.join(dict.fromkeys(vals)); current=f'{min(cur):g}–{max(cur):g}' if cur else 'N/D'
                readback.configure(text=tr('Límites solicitados')+f': {low.get() or "—"}–{high.get() or "—"} MHz\n'+tr('Límites aceptados por Linux')+f': {actual} MHz\n'+tr('Frecuencia instantánea')+f': {current} MHz')
            except (OSError,ValueError): readback.configure(text=tr('Lectura no disponible'))
        jobs["readback"]=outer.after(1500,show_readback)
    show_readback()
    def sync():
        if not outer.winfo_exists(): return
        state='disabled' if locked() else 'normal'
        apply_btn.configure(state=state); restore_btn.configure(state=state)
        for w in (*numeric,*scales): w.configure(state=state if bounds[0]<=bounds[1] else "disabled")
        if bounds[0]>bounds[1]: apply_btn.configure(state="disabled")
        for box in (scopebox,gov_box,b_box): box.configure(state='disabled' if state=='disabled' else 'readonly')
        jobs["sync"]=outer.after(500,sync)
    sync()
    def cancel_jobs(event):
        if event.widget is outer:
            for job in jobs.values():
                try: outer.after_cancel(job)
                except tk.TclError: pass
    outer.bind('<Destroy>',cancel_jobs,add='+')
