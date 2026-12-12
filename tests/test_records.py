import json
import unittest
from io import BytesIO
from pathlib import Path
from tools.records import Lease, encode, missing, read_record

V = json.loads((Path(__file__).resolve().parents[1] / 'vectors/records.json').read_text())


class Fragmented(BytesIO):
    def read(self, n):
        return super().read(min(n, 1))


class Records(unittest.TestCase):
    def test_fragmented_and_concatenated(self):
        frames = [bytes.fromhex(v) for v in V['positive'].values()]
        stream = Fragmented(b''.join(frames))
        for kind, expected in enumerate(frames, 1):
            t, body = read_record(stream)
            self.assertEqual(t, kind)
            self.assertEqual(encode(t, body), expected)
        self.assertEqual(stream.tell(), sum(map(len, frames)))

    def test_malformed(self):
        for name, value in V['negative'].items():
            with self.subTest(case=name):
                err = EOFError if name == 'truncated_cancel' else ValueError
                with self.assertRaises(err):
                    read_record(BytesIO(bytes.fromhex(value)))

    def test_credit(self):
        lease = Lease([3, 5])
        self.assertTrue(lease.commit(3))
        self.assertFalse(lease.commit(3))
        with self.assertRaises(ValueError):
            lease.commit(7)
        self.assertEqual(lease.pending, {5})

    def test_resume_after_lost_ack(self):
        lease = Lease([0, 1, 2])
        lease.commit(0)
        self.assertEqual(lease.pending, {1, 2})
        self.assertEqual(missing(3, b'\x05'), [1])

    def test_maximum_bitmap(self):
        self.assertEqual(missing(3815, bytes([255]) * 476 + b'\x7f'), [])
        with self.assertRaises(ValueError):
            missing(3815, bytes([255]) * 477)

    def test_block_depth(self):
        with self.assertRaises(ValueError):
            encode(3, bytes(52) + bytes([13]) + bytes(433))

    def test_window(self):
        for indices in ([], [0, 0], list(range(33)), [-1]):
            with self.assertRaises(ValueError):
                Lease(indices)
