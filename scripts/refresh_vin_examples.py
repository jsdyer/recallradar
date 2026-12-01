"""Recheck the public partial VIN examples in NHTSA's own vPIC documentation."""
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

EXAMPLES = [('5UXWX7C5*BA', 2011), ('3D7KU28C*4G', 2004), ('3GNDA13D*6S', 2006), ('5XYKT3A1*CG', 2012)]
OUT = Path(__file__).resolve().parents[1] / 'web/vehicle-history/vin-examples.mjs'
if __name__ == '__main__':
    rows = []
    for pattern, year in EXAMPLES:
        source = f'https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{quote(pattern)}?format=json&modelyear={year}'
        with urlopen(Request(source, headers={'User-Agent': 'CoolCode Recall Radar source check'}), timeout=25) as response:
            record = json.load(response)['Results'][0]
        if (record['ModelYear'] != str(year) or not record['Make'] or not record['Model']
                or not set(record['ErrorCode'].replace(' ', '').split(',')) <= {'0', '6'}):
            raise ValueError(f'Check the published vPIC example and model year: {pattern}')
        rows.append({'pattern': pattern, 'year': str(year), 'make': record['Make'], 'model': record['Model'], 'source': source})
    OUT.write_text('// NHTSA public example patterns. Rebuild with scripts/refresh_vin_examples.py.\n'
                   + 'export const examples = ' + json.dumps(rows, indent=2) + ';\n', encoding='utf-8')
    print(f'{len(rows)} official partial patterns checked')
