from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from vehicle_history_pages import build_vehicle_history, model_counts


class VehicleRecords(unittest.TestCase):
    def test_years_and_model_punctuation_do_not_double_count(self):
        records = [
            {'variants': [['CX-3', '2020'], ['CX3', '2020'], ['CX-3', '2021'], ['CX-30','2021']]},
            {'variants': [['CX-3','2020'], ['CX-3','']]},
        ]
        self.assertEqual(dict(model_counts(records)), {
            'CX-3': {'all': 2, '2020': 2, '2021': 1},
            'CX-30': {'all': 1, '2021': 1},
        })

    def test_example_links_and_neutral_record_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp)
            shutil.copytree(ROOT/'web/vehicle-history', stage/'vehicle-history')
            (stage/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>')
            build_vehicle_history(stage)
            page = (stage/'vehicle-history/bmw-x3-2011/index.html').read_text()
            self.assertIn('Transport Canada 2024544',page)
            self.assertNotIn('<h2>Recall 2024544',page)
            self.assertLess(page.index('www.bmw.ca'),page.index('class="record-summary"'))
            self.assertIn('Open all matching records',page)
            self.assertIn('Transport Canada source and licence',page)
            self.assertIn('checking-a-used-bmw-x3-for-recalls',page)
            self.assertIn('/vehicle-history/bmw-x3-2011/',(stage/'sitemap.xml').read_text())
