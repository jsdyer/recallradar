import json
from contextlib import contextmanager
from types import SimpleNamespace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from check_seats import complete_html, PREFIX, browser_document, digest_notice, direct, verify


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


    def browser(self, responses):
        # Test the callback without requiring a real browser or a federal request.
        url = PREFIX + 'one'
        page = SimpleNamespace(main_frame=object(), goto=lambda *a, **kw: None)

        @contextmanager
        def expect_response(match, timeout):
            event = SimpleNamespace()
            yield event
            for status, kind, main, target in responses:
                response = SimpleNamespace(
                    status=status, url=target, frame=page.main_frame if main else object(),
                    request=SimpleNamespace(resource_type=kind),
                    headers={'content-type': 'text/html'}, body=lambda: self.body.encode())
                if match(response):
                    event.value = response
                    return
            raise TimeoutError()

        page.expect_response = expect_response
        mock = SimpleNamespace(TimeoutError=TimeoutError)
        with patch.dict(sys.modules, {'playwright.sync_api': mock}):
            return browser_document(page, url, 45_000)

    def test_browser_reports_only_exact_main_document_status(self):
        url = PREFIX + 'one'
        unrelated = [(200, 'document', True, url + '?unrelated'),
                     (200, 'document', False, url), (200, 'fetch', True, url)]
        for status in (301, 403, 429, 503):
            with self.assertRaisesRegex(RuntimeError, f'HTTP {status}.*unchanged') as caught:
                self.browser([(status, 'document', True, url)] + unrelated)
            self.assertNotIn('unrelated', str(caught.exception))
        with self.assertRaisesRegex(RuntimeError, 'No document response'):
            self.browser(unrelated)

    def test_browser_permits_later_complete_official_document(self):
        url = PREFIX + 'one'
        result = self.browser([(302, 'document', True, url), (200, 'document', True, url)])
        self.assertEqual(result, self.body.encode())

    def test_partial_ambiguous_or_incomplete_document_keeps_the_old_review(self):
        body = self.body.encode()
        headers = {"Content-Type":"text/html; charset=utf-8"}
        self.assertEqual(complete_html(body, headers), body)
        self.assertEqual(complete_html(body, {**headers, "Content-Encoding":"gzip", "Content-Length":"2"}), body)
        for extra in [{"Content-Type":"text/html-fake"}, {"Content-Range":"bytes 0-5/8"}, {"Content-Length":"4"}]:
            with self.assertRaises(ValueError):
                complete_html(body, {**headers, **extra})
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            verify(self.path, lambda url: body + b"<main>changed second section</main>")
        self.assertEqual(self.path.read_bytes(), before)
