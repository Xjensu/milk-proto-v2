import json,csv,unittest
from pathlib import Path
from compare import evaluate
from tracecheck import check
base=Path(__file__).parent/'examples'
class Kit(unittest.TestCase):
    def setUp(self):
        self.events=[json.loads(s) for s in (base/'resume.jsonl').read_text().splitlines()]
        with (base/'pairs.csv').open() as f:self.pairs=list(csv.DictReader(f))
    def test_resume(self):
        self.assertFalse(check(self.events))
    def test_order(self):
        broken=[json.loads(s) for s in (base/'early-commit.jsonl').read_text().splitlines()]
        self.assertTrue(any('COMMIT before' in p for p in check(broken)))
    def test_early(self):
        self.assertTrue(check(self.events[:-2]+self.events[-1:]))
    def test_recipient(self):
        self.events[-2]['reader']='D'
        self.assertTrue(check(self.events))
    def test_missing(self):
        self.events.pop(1)
        self.assertTrue(check(self.events))
    def test_pilot(self):
        self.assertEqual(evaluate(self.pairs)['screen'],'pilot')
    def test_duplicate(self):
        with self.assertRaises(ValueError):evaluate(self.pairs*2)
    def test_timeout(self):
        self.pairs[1]['b_status']='timeout'
        self.assertEqual(evaluate(self.pairs)['timeouts_B'],1)
    def test_above(self):
        r=[dict(self.pairs[0],pair_id=str(i),a_s='50',b_s='20') for i in range(30)]
        self.assertEqual(evaluate(r)['screen'],'above')
    def test_below(self):
        r=[dict(self.pairs[0],pair_id=str(i),a_s='20',b_s='40') for i in range(30)]
        self.assertEqual(evaluate(r)['screen'],'below')
if __name__=='__main__':unittest.main()
