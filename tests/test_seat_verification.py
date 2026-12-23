import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from check_seats import PREFIX, digest_notice, direct, verify


class SeatVerification(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'notices.json'
        self.body = '<main>Example &amp; text</main>'
        self.data = dict(checked_at='2025-01-01T00:00:00Z', notices=2, models=1,
                         records=[dict(source=PREFIX + name, models=['A'],
                                       source_sha256=digest_notice(self.body)) for name in ('one','two')])
        self.path.write_text(json.dumps(self.data))

    def test_complete_match_only_changes_timestamp(self):
        verify(self.path, lambda _: self.body.encode())
        new = json.loads(self.path.read_text())
        self.assertNotEqual(new['checked_at'], self.data['checked_at'])
        self.assertEqual(new, dict(self.data, checked_at=new['checked_at']))

    def test_rejected_final_notice_keeps_entire_capture(self):
        original = self.path.read_bytes()
        for last in [b'<main>Changed</main>',b'<title>Security Check</title>',b'']:
            with self.assertRaises(ValueError):
                verify(self.path, lambda url: last if url.endswith('two') else self.body.encode())
            self.assertEqual(self.path.read_bytes(), original)

    def test_denial_is_actionable_and_does_not_retry(self):
        with patch('check_seats.urlopen', side_effect=HTTPError(PREFIX+'one',403,'Denied',{},None)) as get:
            with self.assertRaisesRegex(RuntimeError,'unchanged'):
                verify(self.path, direct)
            self.assertEqual(get.call_count,1)
            self.assertEqual(json.loads(self.path.read_text()),self.data)

    def test_incomplete_or_duplicate_list_never_fetches(self):
        for rows in [[], self.data['records'][:1], self.data['records'][:1]*2]:
            self.path.write_text(json.dumps(dict(self.data, records=rows)))
            with self.assertRaises(ValueError):
                verify(self.path, lambda _: self.fail('Invalid inventory'))
