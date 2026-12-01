"""Capture Transport Canada's passenger-vehicle links without any visitor VINs."""
import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SOURCE = 'https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats/find-vehicle-tire-child-car-seat-manufacturer'
OUT = Path(__file__).resolve().parents[1] / 'web/vehicle-history/manufacturers.json'


def collect(text):
    lookups = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row['category'] != 'Vehicle' or row['sub_category'] != 'Car, SUV, light truck and van':
            continue
        brand = re.fullmatch(r'title: (.+?)url: https?://.+', row['manufacturer_url'])
        # The federal file still carries Mopar's legacy HTTP redirect.
        if row['recall_url'] == 'title: Check recallsurl: http://recalls.mopar.ca/':
            row['recall_url'] = 'title: Check recallsurl: https://www.mopar.com/en-ca/my-vehicle/recalls/search.html'
        if row['recall_url'] == 'title: Check recallsurl: http://www.kia.ca/kia-recall?sourceid=hp-dropdown':
            row['recall_url'] = 'title: Check recallsurl: https://www.kia.ca/en/owners/recalls'
        link = re.fullmatch(r'title: Check recallsurl: (https://\S+)', row['recall_url'])
        if brand and link:
            make, url = brand[1].strip().upper(), link[1]
            address = urlsplit(url)
            if not address.hostname or address.username or address.password:
                raise ValueError(f'Invalid manufacturer link for {make}')
            if make in lookups and lookups[make] != url:
                raise ValueError(f'Ambiguous manufacturer link for {make}')
            lookups[make] = url
    if not {'BMW', 'FORD', 'TOYOTA', 'HONDA'} <= lookups.keys():
        raise ValueError('Transport Canada manufacturer directory is incomplete')
    # In the federal directory GM brands share the General Motors recall centre.
    if gm := lookups.get('GENERAL MOTORS (GM)'):
        for brand in ('BUICK', 'CADILLAC', 'CHEVROLET', 'GMC'):
            lookups.setdefault(brand, gm)
    return dict(sorted(lookups.items()))


if __name__ == '__main__':
    with urlopen(Request(SOURCE + '/export', headers={'User-Agent': 'CoolCode Recall Radar source check'}), timeout=40) as response:
        links = collect(response.read().decode('utf-8-sig'))
    data = {'source': SOURCE, 'checked': datetime.now(timezone.utc).date().isoformat(), 'makes': links}
    temp = OUT.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(OUT)
    print(f'{len(links)} passenger-vehicle make entries with HTTPS lookup links')
