"""Verify that splitting a notice snapshot preserves every record and link."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from notice_downloads import publish_canada, publish_us


class NoticeDownloads(unittest.TestCase):
    def test_order_and_coverage(self):
        rows = [
            dict(id='4', updated='2025-03-04', archived=True, url='https://example.org/4'),
            dict(id='3', updated='2025-03-04', archived=False, url='https://example.org/3'),
            dict(id='2', updated='2025-02-04', archived=True, url='https://example.org/2'),
            dict(id='1', updated='2025-01-04', archived=True, transport={'vehicles': [['A','B','2019']]}),
            dict(id='0', updated='2024-12-01'),
        ]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            publish_canada(root, dict(rows=rows, built='2025-03-05'))
            active = json.loads(gzip.decompress((root / 'current.json.gz').read_bytes()))
            extra = (root / 'archived.json.gz').read_bytes()
        self.assertEqual(active['archive']['sha256'], sha256(extra).hexdigest())
        self.assertEqual(active['archive']['months'], ['2025-02', '2025-03'])
        self.assertEqual(active['archive']['count'], 2)
        self.assertEqual(active['rows'][3], rows[3])
        archive = iter(json.loads(gzip.decompress(extra)))
        self.assertEqual([r if r is not None else next(archive) for r in active['rows']], rows)
        self.assertIsNone(next(archive, None))

    def test_years_and_count_include_rows_beyond_first_three_pages(self):
        rows = [dict(number=i, date='2026-01-01') for i in range(31)] + [dict(number=31, date='2001-12-31')]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            publish_us(root, dict(rows=rows, notices=len(rows)))
            recent = json.loads((root / 'recent.json').read_bytes())
        self.assertEqual(recent['notices'], len(rows))
        self.assertEqual(recent['rows'], rows[:30])
        self.assertEqual(recent['years'], ['2026', '2001'])
