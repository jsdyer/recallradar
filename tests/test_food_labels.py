import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'scripts'))
import food_labels as food

ROW=dict(id='123',title='Example',url='https://recalls-rappels.canada.ca/en/alert-recall/example',
         issue='Example issue',product='Test',updated='2026-01-01')
SOURCE="""<meta name="dcterms.modified" content="2026-01-01">
<table id="tablefield-node-123-field_affected_products-0">
<tr><th>Brand</th><th>Product</th><th>Size</th><th>UPC</th><th>Codes</th></tr>
<tr><td>A</td><td>Test</td><td>5 g</td><td>0 60383 20488 4</td>
<td><p>Lot 014 &amp; A<br>Best before: 2026 MY 06</p></td></tr>
</table>"""

class FoodTests(unittest.TestCase):
    def test_scope_alignment_and_fidelity(self):
        row,=food.parse(ROW,SOURCE)
        self.assertEqual(row['upc'],'0 60383 20488 4')
        self.assertEqual(row['codes'],'Lot 014 & A\nBest before: 2026 MY 06')
        for bad in [SOURCE[:-10],SOURCE*2,SOURCE.replace('123','456'),SOURCE.replace('UPC','Product'),
                    SOURCE.replace('2026-01-01','2026-01-02'),SOURCE.replace('<td>','<td rowspan="2">')]:
            with self.assertRaises(ValueError):
                food.parse(ROW,bad)

    def test_revision_retires_old_row_even_if_unreadable(self):
        old=food.collect([ROW],{},'2026-01-02',lambda _:SOURCE)
        new=dict(ROW,updated='2026-01-03')
        failed=food.collect([new],old,'2026-01-03',lambda _:SOURCE)
        self.assertEqual(failed['123']['rows'],[])
        self.assertEqual(food.collect([],old,'2026-01-03'),{})
        self.assertEqual(food.collect([new],old,'2026-01-03',batch=0),{})
        refreshed=food.collect([new],old,'2026-01-03',lambda _:SOURCE.replace('2026-01-01','2026-01-03').replace('014','025'))
        self.assertIn('025',refreshed['123']['rows'][0]['codes'])

    def test_recapture_budget_and_notice_host(self):
        requests=[]
        def fetch(url):
            requests.append(url)
            return SOURCE
        bad=dict(ROW,id='555',url='https://example.org/en/alert-recall/test')
        more=dict(ROW,id='456')
        first=food.collect([bad,ROW,more],{},'2026-01-01',fetch,batch=1)
        self.assertEqual(requests,[ROW['url']])
        self.assertEqual(food.collect([ROW],first,'2026-01-05',fetch),first)
        self.assertEqual(len(requests),1)
        food.collect([ROW],first,'2026-01-15',fetch)
        self.assertEqual(len(requests),2)

    def test_retained_rows_have_provenance(self):
        saved=json.loads((ROOT/'history/food-labels.json').read_text())
        for key,value in saved.items():
            self.assertTrue(key.isdecimal())
            self.assertRegex(value['edition']['url'],food.OFFICIAL)
            self.assertRegex(value['checked'],r'^\d{4}-\d\d-\d\d$')
            for row in value['rows']:
                self.assertEqual(set(row),{'brand','product','upc','size','codes'})
