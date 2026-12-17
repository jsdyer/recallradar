import csv
from datetime import date
import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from scripts import us_products as products


class Products(unittest.TestCase):
    def test_lagging_exports_and_new_official_headlines(self):
        day = "2026-12-10"
        latest = dict(Recall=day, Warning=day)
        rows = [dict(type=k, date=day, number="123", link="also in headlines") for k in latest]
        rows.append(dict(type="Recall", date="2026-12-17", link="new recall"))
        self.assertEqual(products.notice_sources(rows, latest), {
            "Recall": dict(exported=1, added=1, latestAdded="2026-12-17"),
            "Warning": dict(exported=1, added=0, latestAdded=None)})
        for change in [dict(date=day), dict(type="unknown"), dict(link="")]:
            with self.assertRaises(products.Unavailable):
                products.notice_sources(rows[:2] + [dict(rows[2], **change)], latest)


    def test_auth_cannot_follow_a_continuation_or_redirect(self):
        self.assertIsNone(products.NoRedirect().redirect_request(None))
        with self.assertRaises(products.Unavailable):
            products.fetch("https://example.org/", "fixture")
        page = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><properties><Name>Chair</Name></properties></entry>{}</feed>'
        with patch.object(products, 'fetch', side_effect=[
            page.format('<link rel="next" href="http://example.org/"/>').encode(), page.format("").encode()
        ]) as fetch:
            rows = list(products.pages('fixture', 'ProductCategories', ('Name',), {}))
        self.assertEqual(len(rows), 2)
        self.assertEqual([parse_qs(urlsplit(call.args[0]).query)["$skip"] for call in fetch.call_args_list],
                         [["0"], ["1"]])
        for call in fetch.call_args_list:
            self.assertTrue(call.args[0].startswith(products.REPORTS + "ProductCategories?"))
            self.assertNotIn("fixture", call.args[0])

    def test_private_fields_never_published_and_history_retained(self):
        def row(month, key):
            return {"ProductCategoryId": "12", "IncidentReportPublicationDate": "2026-" + month + "-04",
                    "IncidentReportId": key, "Description": "sensitive narrative"}

        earlier = {"from": "2026-10-01", "checked": "2026-12-11", "counts": [["Chairs", "2026-10", 5],
                   ["Chairs", "2026-11", 7]]}
        with patch.object(products, 'pages', side_effect=[
            [{"ProductCategoryId": "12", "ProductCategoryPublicName": "Chairs"}],
            [row("11", "private 1"), row("11", "private 2")], [row("09", "private 3")]
        ]) as pages:
            totals = products.report_totals("fixture", date(2026, 12, 12), earlier)
        self.assertEqual(totals["reports"], 8)
        self.assertEqual(totals["counts"], [["Chairs", "2026-09", 1], ["Chairs", "2026-10", 5], ["Chairs", "2026-11", 2]])
        self.assertNotIn("sensitive", json.dumps(totals))
        self.assertNotIn("private", json.dumps(totals))
        self.assertNotIn("Description", pages.call_args_list[1].args[2])

    def test_announcement_excludes_incident_text_and_protects_urls(self):
        body = io.StringIO()
        writer = csv.writer(body)
        writer.writerow(["Recall Number", "Date", "Recall Heading", "Name of product", "Description", "Hazard Description", "Incidents"])
        writer.writerow(["11-222", "May 2, 2026", "Test product recall", "Lamp", "Model 81", "Overheat", "Excluded"])
        entries = list(products.parse_notices(body.getvalue().encode(), "Recall"))
        products.add_headlines(entries, {"Recall": "2026-05-02"}, [
            ("https://www.cpsc.gov/Recalls/2026/Lamp", "Test product recall", "May 2, 2026"),
            ("https://www.cpsc.gov.evil.example/Recalls/2026/Other", "Other", "May 3, 2026"),
            ("https://www.cpsc.gov/Recalls/2026/Table", "Table", "May 4, 2026")
        ])
        self.assertEqual(len(entries), 2)
        self.assertTrue(entries[0]["link"].endswith("/Lamp"))
        self.assertNotIn("Excluded", json.dumps(entries))
        self.assertEqual(entries[1]["title"], "Table")
        with self.assertRaises(products.Unavailable):
            list(products.parse_notices(b"bad", "Warning"))
