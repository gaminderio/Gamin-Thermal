"""Pure logic tests: no hardware writes, process launches or privileged commands."""
import runpy, sys, unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]/'Hardware/Linux/reference/usr/local/bin'
sys.path.insert(0,str(ROOT))
import gamin_thermal_mode as mode
thermal=runpy.run_path(str(ROOT/'gamin-thermal.py'))
adaptive=runpy.run_path(str(ROOT/'gamin-thermal-adaptive'))
fan=runpy.run_path(str(ROOT/'gamin-fanlab'))
guard=runpy.run_path(str(ROOT/'gamin-thermal-guard'))
session=runpy.run_path(str(ROOT/'gamin-thermal-session'))
gpu=runpy.run_path(str(ROOT/'gamin-gpu-emergency'))
freq=runpy.run_path(str(ROOT/'gamin-cpufreq-control'))
class Tests(unittest.TestCase):
 def test_hard(self): self.assertEqual(thermal['desired'](82,{'enabled':False,'target':85},None),82)
 def test_adaptive_ceiling(self): self.assertEqual(thermal['desired'](82,{'enabled':True,'target':90},None),82)
 def test_adaptive_lower(self): self.assertEqual(thermal['desired'](82,{'enabled':True,'target':75},None),75)
 def test_bad_limit(self):
  with self.assertRaises(ValueError): thermal['desired'](100,{'enabled':False,'target':85},None)
 def test_pending_target(self): self.assertEqual(thermal['desired'](82,{'enabled':False,'target':85},{'native':True,'target':75}),75)
 def test_waiting(self): self.assertEqual(adaptive['plan']({'enabled':True,'target':80},None,False,70,82,82,True),('waiting',80))
 def test_fan_hot(self): self.assertTrue(fan['decide'](False,82,65,80,75,5,1))
 def test_fan_hysteresis(self): self.assertTrue(fan['decide'](True,70,65,80,75,5,10)); self.assertFalse(fan['decide'](True,70,65,80,75,5,31))
 def test_fan_bounds(self): self.assertFalse(fan['valid_settings']({'mode':'max','target':100,'gpu_target':70,'hyst':5}))
 def test_guard_disabled_default(self): self.assertFalse(guard['DEFAULT']['shutdown']);self.assertFalse(guard['DEFAULT']['gpu_auto']);guard['validate'](guard['DEFAULT'])
 def test_guard_bad_thresholds(self):
  with self.assertRaises(ValueError): guard['validate']({**guard['DEFAULT'],'gpu_auto':True,'shutdown':True,'gpu_hot':88,'gpu_off':89})
 def test_guard_hold(self):
  h=guard['Held']();self.assertFalse(h.test(True,0,10));self.assertFalse(h.test(True,5,10));self.assertTrue(h.test(True,10,10));self.assertFalse(h.test(False,11,10))
 def test_session_allow(self): self.assertEqual(session['validate']({'helper':'gamin-thermal-control','args':['limit','82']})[0],'gamin-thermal-control')
 def test_session_arbitrary_denied(self):
  with self.assertRaises(ValueError): session['validate']({'helper':'bash','args':['-c','true']})
 def test_session_bounds(self):
  with self.assertRaises(ValueError): session['validate']({'helper':'gamin-thermal-control','args':['limit','110']})
 def test_bypass_missing_corrupt(self):
  with TemporaryDirectory() as t:
   p=Path(t)/'flag.json'
   with patch.object(mode,'BYPASS',p):
    self.assertTrue(mode.bypassed());p.write_text('garbage');self.assertTrue(mode.bypassed());p.write_text('{"enabled":false}');self.assertFalse(mode.bypassed())
 def test_gpu_multiple_rejected(self):
  with patch.dict(gpu['query'].__globals__,{'command':lambda *a:'GPU-a, 100, 50, 120\nGPU-b, 100, 50, 120'}):
   with self.assertRaises(RuntimeError): gpu['query']()
 def test_freq_bounds(self):
  p={'driver':'test','cpus':'0','cpuinfo_min_freq':100,'cpuinfo_max_freq':500,'governors':['powersave'],'available':[100,200,500]}
  with self.assertRaises(ValueError): freq['validate'](p,{'driver':'test','cpus':'0','scaling_min_freq':100,'scaling_max_freq':600,'governor':'powersave'})
if __name__=='__main__': unittest.main(verbosity=2)
