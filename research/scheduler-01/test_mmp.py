import unittest,random
from policy import *
from bench import generate
from exact import advance
from coding import simulate
from integrated import trial
from allocation import candidates
class Check(unittest.TestCase):
    def test_causal(self):
        a=generate('random',4,5,100)
        for p in ('local','guard','predict'):
            x,y=[],[]
            run(a,382,8,p,log=x)
            run(a[:52]+[(1,1,1,1)]*48,382,8,p,log=y)
            self.assertEqual(x[:52],y[:52])
    def test_conflicts(self):
        rng=random.Random(9)
        for _ in range(10000):
            q=[50]+[rng.randrange(9) for _ in range(3)]+[0]
            rates=[rng.randrange(6) for _ in range(4)]
            plan=select(bids(q,rates,8,0,'guard'))
            for i,n in plan.items():
                self.assertNotIn(i+1,plan)
                self.assertLessEqual(n,min(q[i],rates[i]))
            z=move(q,plan)
            self.assertEqual(sum(z),sum(q))
            self.assertLessEqual(max(z[1:-1]),8)
    def test_candidates(self):
        self.assertEqual(len(candidates()),28)
        self.assertTrue(all(sum(c)==24 and min(c)>=4 for c in candidates()))
    def test_cut(self):
        self.assertEqual(run([(3,0)]*4+[(0,3)]*4,10,4),(8,4))
    def test_oracle(self):
        self.assertEqual(advance({(2,1,0)},(1,1)),{(2,1,0),(1,2,0),(2,0,1)})
    def test_watch(self):
        for c in candidates():
            run(generate('random',4,40),382,c,watch=True)
    def test_repair(self):
        self.assertEqual(repair([{0},{1}]),(0,1))
        self.assertEqual(len(repair([{0,1},{0},{1}])),1)
        self.assertEqual(repair([set()]),())
    def test_common(self):
        for i in range(20):
            self.assertEqual(simulate(i,.1,True,'plain'),simulate(i,.1,True,'xor'))
    def test_combined(self):
        row=trial(('periodic',True,2410))
        self.assertEqual(row[3:7],row[7:])
    def test_counterexample(self):
        # With one block at the relay, serving the wrong link wastes the next contact.
        a=[(1,0),(1,1),(0,1),(0,1)]
        self.assertEqual(run(a,2,2,'greedy')[1],1)
        self.assertEqual(run(a,2,2,'local')[1],1)
if __name__=='__main__':unittest.main()
