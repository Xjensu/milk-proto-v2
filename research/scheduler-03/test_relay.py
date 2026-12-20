import unittest,pandas as pd,numpy as np
from guarded import accept
from analyze import choose,clashes
from online import Controller
class Test(unittest.TestCase):
 def test_limit(self):
    self.assertEqual(accept(1,2),(1.1,False,True))
    self.assertEqual(accept(1,.9),(.9,False,False))
    self.assertEqual(accept(1,.8),(.8,True,False))
 def test_zero(self):
    with self.assertRaises(ValueError):accept(0,1)
 def test_control(self):
    c=Controller()
    self.assertEqual(c.next(),'A')
    c.commit(5)
    self.assertEqual(c.next(),'AB')
    c.commit(6)
    self.assertEqual(c.next(),'A')
 def test_strict(self): self.assertEqual(choose(100,90),'A')
 def test_radios(self):
    for z in range(4):
        self.assertTrue(clashes(0,3,z) and clashes(2,5,z))
        self.assertEqual(clashes(5,6,z),z!=3)
 def test_counts(self):
    for f,n in [('runs',600),('micro',2700),('body',400),('five',540),('micro_new',660),('five_new',528)]:
        d=pd.read_csv(f+'.csv')
        self.assertEqual(len(d),124*n)
        self.assertTrue((d.query('zone==2').peak==1).all())
        self.assertTrue((d.seconds>=d.last_s-1e-6).all())
 def test_lp(self):
    g=pd.read_csv('bounds.csv')
    self.assertEqual(len(g),40)
    self.assertTrue((g.gap_percent>=-1e-6).all())
 def test_seed(self):
    r=pd.read_csv('hold.csv')
    self.assertEqual(len(r),44*33)
    self.assertTrue(r.retries.between(0,4).all())
 def test_legacy(self):
    d=pd.read_csv('runs.csv')
    t=d.query("mb==100 and policy==0 and zone==0 and profile=='fast'").seconds.mean()
    self.assertAlmostEqual(t,116.29362574222223,places=7)
