import unittest
from controller import decide
from latency import run
import numpy as np
class Contract(unittest.TestCase):
    def call(self,**kw):
        args=dict(d=[64]*8,q=[.98,.97,.95,.93,.90,.86,.79,.68],u=[.25]*8,fee=2,left=191,
            authorized=True,rank_current=True,stable=True)
        args.update(kw)
        return decide(**args)
    def test_no_grant(self):self.assertEqual(self.call(authorized=False).action,'stop')
    def test_no_state(self):self.assertEqual(self.call(rank_current=False).action,'poll')
    def test_no_delivery_inference(self):self.assertEqual(self.call(d=[0]*8).action,'verify')
    def test_group(self):self.assertEqual(self.call().count,68)
    def test_silent(self):self.assertEqual(self.call(fee=0).count,64)
    def test_expensive(self):self.assertEqual(self.call(u=[.1]*8).action,'individual')
    def test_bound(self):self.assertLessEqual(self.call(left=10).count,10)
    def test_stale(self):self.assertEqual(self.call(stable=False).action,'individual')
    def test_bad(self):
        with self.assertRaises(ValueError): self.call(left=192)
    def test_units(self):
        med,p95,p99,p100,good=run(np.array([.000001,.025]),8,0.,4)
        self.assertLess(p99,18.39)
        self.assertGreater(p99,16)
        self.assertGreater(good,3)
    def test_strict(self):
        self.assertEqual(self.call(authorized='false').action,'stop')
        self.assertEqual(self.call(rank_current='false').action,'poll')
        self.assertEqual(self.call(allow_multicast='false').action,'individual')
        self.assertEqual(self.call(stable='false').action,'individual')

from mmp_airtime import compare
class BusyTime(unittest.TestCase):
    def test_two(self): self.assertEqual(compare([160],108,83).delta_seconds,25)
    def test_three(self): self.assertEqual(compare([100,100],108,83).delta_seconds,8)
    def test_four(self): self.assertEqual(compare([160]*3,108,83).delta_seconds,0)
    def test_shared(self): self.assertEqual(compare([160]*3,108,83,3).delta_seconds,25)
    def test_regression(self): self.assertLess(compare([10,12],83,108).delta_percent,0)
    def test_bad_estimate(self):
        with self.assertRaises(ValueError):compare([float("nan")],10,10)
    def test_windows(self):
        from itertools import combinations
        from random import Random
        rng=Random(285)
        for h in (2,3,4):
            for radius in range(1,h):
                for _ in range(100):
                    t=[rng.randrange(1,1000) for _ in range(h)]
                    best=max(sum(t[i] for i in c) for k in range(1,h+1)
                        for c in combinations(range(h),k) if max(c)-min(c)<=radius)
                    self.assertEqual(compare(t[:-1],t[-1],1,radius).baseline_bound,best)
