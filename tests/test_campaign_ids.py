import csv
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build
from refresh_vehicle_history import campaign_id


class CampaignNumbers(unittest.TestCase):
    def test_preserve_numeric_and_historical_tire_ids(self):
        for value in ('2026012', '197801T', '0000123'):
            self.assertEqual(campaign_id(' ' + value + ' '), value)
        for value in ('', None, '197801', '197801t', '197801X', '1.97801', '12345678'):
            with self.assertRaises(ValueError):
                campaign_id(value)

    def test_transport_linked_using_full_number(self):
        data = io.StringIO()
        rows = csv.writer(data)
        rows.writerow(build.TRANSPORT_FIELDS)
        for number in ('197801T', '1978010'):
            rows.writerow([number, 'MOTOMASTER', 'SAFETY-99 E78-14', '1978.0',
                           '1978-04-28', '1978-04-28', 'Safety Mfr', 'Tire'])
        transport = build.transport_details(data.getvalue().encode())
        self.assertEqual(set(transport), {'197801T','1978010'})
        page = {field: '' for field in build.HEALTH_FIELDS}
        page.update(Title='Transport Canada Recall - 197801T - MOTOMASTER',
                    URL='https://recalls-rappels.canada.ca/en', Organization='TC')
        notices = [dict(page, NID='1')] + [dict(page, NID=str(i), Organization='HC') for i in range(2,501)]
        merged = build.merged_snapshot(json.dumps(notices), transport)
        result = {r['id']:r for r in merged['rows']}
        self.assertEqual(merged['matched'], 1)
        self.assertEqual(result['1']['number'], '197801T')
        self.assertEqual(result['TC-1978010']['number'], '1978010')
        self.assertNotIn('TC-197801T', result)
