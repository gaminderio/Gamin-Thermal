"""Temporarily suspend a Gamín CPUFreq profile without deleting its saved preferences."""
from pathlib import Path
from importlib.machinery import SourceFileLoader
from importlib.util import spec_from_loader, module_from_spec

def frequency():
    loader=SourceFileLoader('gamin_cpufreq_backend','/usr/local/bin/gamin-cpufreq-control')
    spec=spec_from_loader(loader.name,loader); mod=module_from_spec(spec); loader.exec_module(mod); return mod

class ManualProfile:
    def __init__(self,backend,store,initial=None):
        self.f=backend; self.store=store; self.s=initial
    def commit(self,s): self.store(s); self.s=s
    def matches(self,values,boost):
        current=self.f.discover()
        return all(k in current and self.f.snapshot(current[k])==v for k,v in values.items()) and (boost is None or self.f.boost_get()==boost)
    def enter(self):
        if self.s is not None:
            s=self.s
            if s.get('phase')=='skipped': return
            if self.matches(s['temporary'],s['temp_boost']):
                if s['phase']!='active': self.commit({**s,'phase':'active'})
                return
            if s['phase']=='intent' and self.matches(s['previous'],s['previous_boost']):
                self.f.change(s['temporary'],s['temp_boost']); self.commit({**s,'phase':'active'}); return
            raise RuntimeError('CPUFreq profile changed externally; disable adaptive mode and review.')
        p=self.f.saved()
        if not p or not self.matches(p['desired'],p['boost']):
            self.commit({'phase':'skipped'}); return
        # Only undo a profile that is actually in effect. Preserve other programs' settings.
        current=self.f.discover()
        prev={k:self.f.snapshot(current[k]) for k in p['original']}
        prev_boost=self.f.boost_get() if p['original_boost'] is not None else None
        s={'phase':'intent','previous':prev,'previous_boost':prev_boost,'temporary':p['original'],'temp_boost':p['original_boost']}
        self.commit(s)
        self.f.change(s['temporary'],s['temp_boost'])
        self.commit({**s,'phase':'active'})
    def needs_restore(self):
        s=self.s
        return bool(s and s.get('phase')!='skipped' and self.matches(s['temporary'],s['temp_boost']) and not self.matches(s['previous'],s['previous_boost']))
    def leave(self):
        if self.s is None: return
        s=self.s
        if s['phase']=='skipped' or self.matches(s['previous'],s['previous_boost']): self.commit(None); return
        if not self.matches(s['temporary'],s['temp_boost']):
            self.commit(None); return 'CPUFreq changed externally; previous profile not reapplied.'
        self.f.change(s['previous'],s['previous_boost']); self.commit(None)
    def applied(self):
        p=self.f.saved()
        return bool(p and self.matches(p['desired'],p['boost']))
