from datetime import datetime, timezone, timedelta
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
from shutil import copytree
from xml.etree import ElementTree as ET
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_seats
from seat_pages import build_seats
import vps_recovery as adapter


class Notices(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        original = json.loads(adapter.PATH.read_text())
        self.assertEqual(tuple(r["source"] for r in original["records"]), adapter.URLS)
        self.markup = [f"<main>Notice <b>{i}</b> &amp; text</main>" for i in range(6)]
        for r, body in zip(original["records"], self.markup):
            r["source_sha256"] = check_seats.digest_notice(body)
        original["checked_at"] = "2025-01-01T00:00:00Z"
        self.original = original
        self.path = Path(tmp.name) / "notices.json"
        self.path.write_text(json.dumps(original))
        active = patch.object(adapter, "PATH", self.path)
        active.start()
        self.addCleanup(active.stop)
        with patch.object(adapter, "download", side_effect=self.markup) as fetch:
            self.evidence = adapter.collect()
            self.assertEqual([call.args[0] for call in fetch.call_args_list], list(adapter.URLS))
        self.checked = "2025-01-02T00:00:00Z"

    def test_all_six_hashes_only_and_monotonic(self):
        self.assertEqual(self.evidence, {"notice_hashes": [r["source_sha256"] for r in self.original["records"]]})
        adapter.apply(self.evidence, self.checked)
        self.assertEqual(json.loads(self.path.read_text()), dict(self.original, checked_at=self.checked))
        for stamp in [self.checked, "2024-01-02T00:00:00Z",
                      (datetime.now(timezone.utc)+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")]:
            with self.assertRaises(ValueError):
                adapter.apply(self.evidence, stamp)

    def test_partial_changed_and_extra_fields_rejected(self):
        before = self.path.read_bytes()
        hashes = self.evidence["notice_hashes"]
        for evidence in [{}, {"notice_hashes": hashes[:-1]}, {"notice_hashes": hashes[::-1]},
                         {"notice_hashes": hashes[:-1] + ["0"*64]}, dict(self.evidence, extra=True)]:
            with self.assertRaises(ValueError):
                adapter.apply(evidence, self.checked)
            self.assertEqual(self.path.read_bytes(), before)
        self.original["records"][-1]["source"] = adapter.URLS[0]
        self.path.write_text(json.dumps(self.original))
        with self.assertRaises(ValueError):
            adapter.apply(self.evidence, self.checked)

    def test_unexpected_documents_never_count(self):
        for body in ("", "<main></main>", "<main>a</main><main>b</main>"):
            with self.assertRaises(ValueError):
                adapter.digest(body)
        with patch.object(adapter, "download", side_effect=PermissionError) as fetch:
            with self.assertRaises(PermissionError):
                adapter.collect()
            self.assertEqual(fetch.call_count, 1)
        for status, length, url in [(206, 4, adapter.URLS[0]), (200, 7, adapter.URLS[0]), (200, 4, "https://example.org")]:
            stream = BytesIO(b"data")
            stream.status, stream.url, stream.headers = status, url, Message()
            stream.headers["Content-Type"] = "text/html"
            stream.headers["Content-Length"] = str(length)
            with patch.object(adapter, "build_opener") as opener, self.assertRaises(ValueError):
                opener.return_value.open.return_value = stream
                adapter.download(adapter.URLS[0])

class Publication(unittest.TestCase):
    def test_build_verified_seats_into_existing_sitemap(self):
        # The VPS workflow runs this suite after applying the receipt. Use
        # the actual tracked review and the same sitemap prerequisite as Pages.
        root = Path(__file__).resolve().parents[1]
        source = root / "web/car-seats"
        review = json.loads((source / "notices.json").read_text())
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            copytree(source, stage / "car-seats")
            sitemap = stage / "sitemap.xml"
            ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
            home = "https://coolcode.ca/recallradar/"
            sitemap.write_text(f'<urlset xmlns="{ns[1:-1]}"><url><loc>{home}</loc></url></urlset>')
            build_seats(stage)
            rendered = (stage / "car-seats/index.html").read_text()
            self.assertIn(review["checked_at"], rendered)
            for row in review["records"]:
                self.assertIn(row["source"], rendered)
            self.assertEqual([loc.text for loc in ET.parse(sitemap).iter(ns+"loc")],
                             [home, home+"car-seats/"])
