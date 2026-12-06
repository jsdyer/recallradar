import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build


def response(body, span=None, tag='"edition"'):
    result = io.BytesIO(body)
    result.status = 206 if span else 200
    result.headers = {'Content-Range': span, 'ETag': tag}
    return result


class DownloadTests(unittest.TestCase):
    def test_partial_success_retries_with_ranges(self):
        with patch.object(build, 'urlopen', side_effect=[response(b'["'), response(b'["ok"]', 'bytes 0-5/6')]) as get, patch.object(build.time, 'sleep'):
            self.assertEqual(build.download(build.HEALTH, 64), b'["ok"]')
            self.assertEqual(get.call_args.args[0].get_header('Range'), 'bytes=0-63')

    def test_matching_ranges_join_exactly(self):
        with patch.object(build, 'urlopen', side_effect=[response(b'123', 'bytes 0-2/5'), response(b'45', 'bytes 3-4/5')]) as get:
            self.assertEqual(build.read_export(build.HEALTH, 10, 3), b'12345')
            self.assertEqual(get.call_args.args[0].get_header('If-range'), '"edition"')

    def test_rejects_changed_or_incomplete_ranges(self):
        for last in (response(b'45', 'bytes 3-4/5', '"new"'), response(b'4', 'bytes 3-4/5'),
                     response(b'34', 'bytes 2-3/5'), response(b'45', 'bytes 3-4/6'), response(b'12345')):
            with patch.object(build, 'urlopen', side_effect=[response(b'123', 'bytes 0-2/5'), last]):
                with self.assertRaises(ValueError):
                    build.read_export(build.HEALTH, 10, 3)
