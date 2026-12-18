"""Read-only status lamps for Gamín. No privileged actions."""
import tkinter as tk
import time
COLORS={'on':'#a1d869','off':'#465057','wait':'#e7ae69','fault':'#f37668'}
class Lamp(tk.Frame):
    def __init__(self,parent,text,bg='#2b3237'):
        super().__init__(parent,bg=bg)
        self.dot=tk.Canvas(self,width=25,height=25,bg=bg,highlightthickness=0)
        self.dot.pack(side='left',padx=(0,4))
        self.halo=self.dot.create_oval(1,1,24,24,fill='#54462f',outline='')
        self.ring=self.dot.create_oval(5,5,20,20,fill=COLORS['wait'],outline='#a6afb4',width=1)
        self.shine=self.dot.create_oval(8,7,12,11,fill='#ffdf9c',outline='')
        self.name=tk.Label(self,text=text,bg=bg,fg='#e5eaeb',font=('DejaVu Sans',9))
        self.name.pack(side='left')
    def set(self,state):
        state=state if state in COLORS else 'wait'
        self.dot.itemconfigure(self.ring,fill=COLORS[state])
        self.dot.itemconfigure(self.halo,fill={'on':'#415d35','off':'#343c42','wait':'#54462f','fault':'#633938'}[state])
        self.dot.itemconfigure(self.shine,fill={'on':'#e1ffbc','off':'#657078','wait':'#ffdf9c','fault':'#ffb5a9'}[state])

def fresh(d,now,age):
    try: return isinstance(d,dict) and 0<=now-float(d['time'])<age
    except (KeyError,TypeError,ValueError,OverflowError): return False

def fan_lamps(d,now,auto_verified,pending,bypass):
    if isinstance(d,dict) and d.get('state')=='FAULT': return ('fault','fault','fault')
    if pending: return ('wait','wait','wait')
    if fresh(d,now,10) and d.get('running') is True:
        if bypass: return ('wait','wait','wait')
        if d.get('state') not in ('AUTO','MAX') or d.get('mode') not in ('max','smart'): return ('wait','wait','wait')
        return ('on' if d['state']=='AUTO' else 'off','on' if d['state']=='MAX' else 'off','on' if d['mode']=='smart' else 'off')
    if auto_verified: return ('on','off','off')
    return ('wait','wait','wait')
