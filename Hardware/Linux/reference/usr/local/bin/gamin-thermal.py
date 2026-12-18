#!/usr/bin/python3
"""Single writer of AMD Tctl: native adaptive target or the saved hard limit."""
import json, math, os, re, subprocess, sys, time
from pathlib import Path
from gamin_thermal_mode import locked, bypassed
LIMIT = 82
CFG=Path('/etc/gamin-thermal-adaptive.json')
STATE=Path('/run/gamin-thermal-adaptive/session.json')
RYZENADJ='/usr/local/bin/ryzenadj'

def load(p,default):
    try:return json.loads(p.read_text())
    except FileNotFoundError:return default

def desired(hard,c,s):
    if type(hard) is not int or not 70<=hard<=95:raise ValueError('Invalid saved CPU limit')
    if not isinstance(c,dict) or type(c.get('enabled')) is not bool or type(c.get('target')) is not int or not 65<=c['target']<=92:raise ValueError('Invalid adaptive configuration')
    if c['enabled']:return min(hard,c['target'])
    if s and s.get('native') is True and type(s.get('target')) is int and 65<=s['target']<=92:return min(hard,s['target'])
    return hard

def command(*args):
    r=subprocess.run([RYZENADJ,*args],text=True,capture_output=True,timeout=8,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
    if r.returncode:raise RuntimeError((r.stderr or r.stdout)[:200])
    return r.stdout

def thermal_limit():
    for line in command('--info').splitlines():
        if 'THM LIMIT CORE' in line:
            v=float(line.split('|')[2]);
            if math.isfinite(v):return v
    raise RuntimeError('AMD thermal limit unavailable')

def temperature():
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (h/'name').read_text().strip()=='k10temp':
                t=int((h/'temp1_input').read_text())/1000
                if 0<t<=125:return t
        except (OSError,ValueError):pass
    raise RuntimeError('CPU sensor unavailable')

def main():
    print('Gamin Thermal Controller 0.4.0 / native thermal protection',flush=True)
    while True:
        try:
            with locked():
                if not bypassed():
                    try: target=desired(LIMIT,load(CFG,{'enabled':False,'target':85}),load(STATE,None))
                    except (ValueError,TypeError,AttributeError,OSError):
                        # Invalid settings must not increase an already applied limit.
                        target=min(LIMIT,int(thermal_limit()))
                        if not 65<=target<=95:raise RuntimeError('Invalid settings and unverified firmware limit')
                    actual=thermal_limit()
                    if abs(actual-target)>.1:
                        command(f'--tctl-temp={target}');actual=thermal_limit()
                    if abs(actual-target)>.1:raise RuntimeError('AMD did not confirm the thermal limit')
                    print(f'CPU: {temperature():.1f} C | Limite: {actual:.1f} C | '+('ADAPTIVE' if target<LIMIT else 'NORMAL'),flush=True)
        except Exception as e:print(f'ERROR: {e}',flush=True)
        time.sleep(2)
if __name__=='__main__':main()
