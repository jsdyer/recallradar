"""Compare editions without turning file lag or cross-links into new incidents."""
import csv
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build
from notice_history import compare


FIRST = 'Tue, 29 Dec 2026 02:12:54 GMT'
SECOND = 'Thu, 31 Dec 2026 02:27:46 GMT'


def notice(number, updated='2026-12-24'):
    return dict(NID=str(number), Title='Same title, with a comma',
                URL='https://recalls-rappels.canada.ca/en/alert-recall/example',
                Organization='CFIA', Product='A\nB', Issue='Example', Category='Dairy',
                Archived='0', **{'Last updated': updated})


def csv_bytes(rows):
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=build.HEALTH_FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode('utf-8-sig')


class PortalEditions(unittest.TestCase):
    def setUp(self):
        self.common = [notice(n) for n in range(1, 501)]
        self.files = {
            build.HEALTH: (FIRST, json.dumps(self.common).encode()),
            build.HEALTH_CSV: (SECOND, csv_bytes(self.common + [notice(510, '2026-12-30')])),
        }

    def collect(self):
        def get(url, limit, *, metadata):
            metadata['modified'], data = self.files[url]
            return data
        with patch.object(build, 'download', side_effect=get):
            snapshot = build.portal_snapshot({'1234567': {'updated': '2026-12-30'}})
        snapshot['retrievedAt'] = '2026-12-31T21:00:00+00:00'
        return snapshot

    def test_csv_ahead_and_different_ids_with_same_title(self):
        s = self.collect()
        self.assertEqual(s['portal']['format'], 'csv')
        self.assertEqual(s['portal']['comparison']['selectedOnly'], 1)
        self.assertEqual(s['portal']['notices'], 501)
        self.assertEqual(next(r for r in s['rows'] if r['id']=='510')['product'], 'A B')
        self.assertEqual(compare({}, s)['changes'], [])

    def test_json_ahead_does_not_union_older_csv(self):
        self.files[build.HEALTH_CSV] = FIRST, csv_bytes(self.common + [notice(555)])
        updated = self.common + [notice(5, '2026-12-30')]
        self.files[build.HEALTH] = SECOND, json.dumps(updated).encode()
        s = self.collect()
        self.assertEqual(s['portal']['format'], 'json')
        self.assertEqual(s['portal']['comparison']['otherOnly'], 1)
        self.assertFalse(any(r['id']=='555' for r in s['rows']))
        self.assertEqual([r['updated'] for r in s['rows'] if r['id']=='5'], ['2026-12-30'])

    def test_malformed_csv_or_missing_timestamp_cannot_replace_valid_export(self):
        for bad in [(SECOND, csv_bytes(self.common) + b'541,incomplete'),
                    (None, csv_bytes(self.common)), (SECOND, b'<html>error</html>')]:
            self.files[build.HEALTH_CSV] = bad
            self.assertEqual(self.collect()['portal']['format'], 'json')
        self.files[build.HEALTH] = FIRST, b'[]'
        with self.assertRaises(ValueError):
            self.collect()

    def test_older_fallback_does_not_rewrite_history(self):
        state = {}
        compare(state, self.collect())
        saved = json.dumps(state)
        self.files[build.HEALTH_CSV] = SECOND, b'broken'
        s = self.collect()
        s['retrievedAt'] = '2027-01-01T21:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'Older portal edition'):
            compare(state, s)
        self.assertEqual(saved, json.dumps(state))

    def test_conflicting_timestamps_or_dates_stop_publication(self):
        for stamp, rows in [(SECOND, self.common + [notice(520, '2026-12-30')]),
                            ('Fri, 01 Jan 2027 00:00:00 GMT', self.common)]:
            self.files[build.HEALTH] = stamp, json.dumps(rows).encode()
            with self.assertRaises(ValueError):
                self.collect()

    def test_repeat_capture_and_conflicting_ids_at_the_same_file_time(self):
        state = {}
        s = self.collect()
        compare(state, s)
        s['retrievedAt'] = '2026-12-31T21:30:00+00:00'
        self.assertEqual(compare(state, s)['changes'], [])
        next(r for r in s['rows'] if r['id']=='510')['id'] = '511'
        with self.assertRaisesRegex(ValueError, 'conflicting IDs'):
            compare(state, s)

    def test_json_failure_can_use_valid_csv(self):
        self.files[build.HEALTH] = FIRST, b'['
        self.assertEqual(self.collect()['portal']['format'], 'csv')
