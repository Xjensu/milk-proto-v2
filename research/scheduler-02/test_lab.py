import unittest,itertools,random
import numpy as np
from fec import decode,parity
from placement import allocate,values,success,fast_alloc
from stop import guaranteed,batch
from scipy.stats import binom
from live import trial as smoke
from endtoend import trial as send
from dp import check
class Lab(unittest.TestCase):
    def test_code_every_subset(self):
        for k in range(1,7):
            data=[bytes((i,j,i^j)) for i,j in enumerate(range(11,11+k))]
            code=data+[parity(k+i,data) for i in range(6)]
            for idx in itertools.combinations(range(k+6),k):
                self.assertEqual(decode(k,{i:code[i] for i in idx}),data)
    def test_code_full(self):
        rng=random.Random(52)
        for k in (16,64,128):
            data=[rng.randbytes(256) for i in range(k)]
            for _ in range(8):
                indexes=rng.sample(range(255),k)
                decoded=decode(k,{i:(data[i] if i<k else parity(i,data)) for i in indexes})
                self.assertEqual(decoded,data)
    def test_bad_rank(self):
        with self.assertRaises(AssertionError):decode(2,{0:b'a'})
    def test_placement_small(self):
        rng=random.Random(73)
        for _ in range(200):
            q=[rng.uniform(.3,.99) for _ in range(4)]
            b=rng.randrange(8)
            v=values(q,t=7,k=6,cap=3)
            c=allocate(v,b)
            best=max(sum(v[i,a] for i,a in enumerate(ix)) for ix in itertools.product(range(4),repeat=4) if sum(ix)==b)
            self.assertAlmostEqual(sum(v[i,a] for i,a in enumerate(c)),best)
    def test_placement_vector(self):
        rng=np.random.default_rng(33)
        q=rng.uniform(.45,.997,(100,8))
        v=values(q)
        for c,one in zip(fast_alloc(v),v):
            self.assertAlmostEqual(one[np.arange(8),c].sum(),one[np.arange(8),allocate(one,96)].sum())
    def test_deadline_impossible(self):
        with self.assertRaises(ValueError):allocate(values([.5,.7],t=5,k=8),4)
    def test_threshold(self):
        self.assertEqual(guaranteed([64]*8,[.9]*8,[.1]*8),0)
        self.assertEqual(guaranteed([64]*8,[.9]*8,[.25]*8),64)
        self.assertEqual(guaranteed([9,7,3],[.9]*3,[.7]*3),7)
    def test_batch_optimum(self):
        rng=np.random.default_rng(48)
        for _ in range(150):
            q=rng.uniform(.3,.99,4)
            u=rng.uniform(.1,1.2,4)
            d=rng.integers(0,9,4)
            fee=rng.uniform(0.,5.)
            chosen=batch(d,q,u,fee,12)
            costs=[]
            for a in range(13):
                y=np.arange(a+1)[:,None]
                residual=np.sum(np.maximum(d-y,0)*binom.pmf(y,a,q)*u)
                costs.append(residual+a+(fee if a else 0.))
            self.assertAlmostEqual(costs[chosen],min(costs))
    def test_opt(self):
        self.assertLess(max(check(13,3)),1.e-10)
    def test_tail(self):
        a=[send(m,72100,200) for m in ('hybrid','group','private')]
        self.assertTrue(all(r[-1]==8 and r[-2]==a[0][-2] for r in a))
    def test_smoke(self):
        a=[smoke(m,125001,355,0,.1,.1,.2) for m in ('mds','xor','repeat')]
        self.assertTrue(all(r[-1]==8 and r[-2]==a[0][-2] for r in a))
if __name__=='__main__':unittest.main()
