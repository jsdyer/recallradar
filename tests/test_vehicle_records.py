from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from vehicle_history_pages import build_vehicle_history


class VehicleRecords(unittest.TestCase):
    def test_example_links_and_neutral_record_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp)
            shutil.copytree(ROOT/'web/vehicle-history', stage/'vehicle-history')
            (stage/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>')
            build_vehicle_history(stage)
            page = (stage/'vehicle-history/bmw-x3-2011/index.html').read_text()
            self.assertIn('Transport Canada 2024544',page)
            self.assertNotIn('<h2>Recall 2024544',page)
            self.assertIn('www.bmw.ca', page)
            self.assertIn('checking-a-used-bmw-x3-for-recalls',page)
            self.assertIn('/vehicle-history/bmw-x3-2011/',(stage/'sitemap.xml').read_text())
