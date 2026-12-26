from pathlib import Path
import unittest, tempfile
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, publish_noticegarage

class GarageView(unittest.TestCase):
    def test_published_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            publish_noticegarage(ROOT, Path(tmp))
            page = (Path(tmp) / 'noticegarage/index.html').read_text()
            self.assertIn('https://coolcode.ca/recallradar/noticegarage/',page)
            self.assertEqual(page.count('/assets/tool-metrics.js'),1)
            self.assertIn('data-tool-id="noticegarage"',page)
            self.assertTrue((Path(tmp) / 'noticegarage/mark.svg').is_file())
