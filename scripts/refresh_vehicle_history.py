#!/usr/bin/env python3
"""Import Transport Canada's complete monthly vehicle recall history."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://opendatatc.tc.canada.ca/vrdb_full_monthly.csv'
SOURCE = 'https://open.canada.ca/data/en/dataset/1ec92326-47ef-4110-b7ca-959fab03f96d'


def write_json(path, value):
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(',', ':'))
        temporary = Path(handle.name)
    temporary.replace(path)


def import_file(path):
    groups = defaultdict(dict)
    with Path(path).open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        required = {'RECALL_NUMBER_NUM', 'YEAR', 'MAKE_NAME_NM', 'MODEL_NAME_NM', 'SYSTEM_TYPE_ETXT', 'COMMENT_ETXT', 'RECALL_DATE_DTE'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('The full recall file is missing required columns')
        for row in reader:
            make = row['MAKE_NAME_NM'].strip()
            number = row['RECALL_NUMBER_NUM'].strip()
            if not make or not number.isascii() or not number.isdigit():
                continue
            campaign = groups[make].setdefault(number, {'number': number, 'date': row['RECALL_DATE_DTE'].strip(), 'system': row['SYSTEM_TYPE_ETXT'].strip(), 'description': row['COMMENT_ETXT'].strip(), 'variants': set()})
            model = row['MODEL_NAME_NM'].strip()
            year = row['YEAR'].strip().removesuffix('.0')
            campaign['variants'].add((model, year))
    count = sum(len(campaigns) for campaigns in groups.values())
    if count < 15000 or 'FORD' not in groups or 'TOYOTA' not in groups:
        raise ValueError('The recall history is unexpectedly small; previous data was kept')
    dest = ROOT / 'web/vehicle-history/data'
    dest.mkdir(parents=True, exist_ok=True)
    index = []
    for make, campaigns in sorted(groups.items()):
        records = []
        for campaign in campaigns.values():
            campaign['variants'] = sorted([list(pair) for pair in campaign['variants']])
            records.append(campaign)
        records.sort(key=lambda item: (item['date'], item['number']), reverse=True)
        filename = hashlib.sha256(make.encode()).hexdigest()[:16] + '.json'
        write_json(dest / filename, records)
        index.append({'make': make, 'file': filename, 'count': len(records)})
    write_json(dest / 'index.json', {'source': SOURCE, 'retrieved': datetime.now(timezone.utc).date().isoformat(), 'makes': index, 'campaigns_by_make': count})
    print(f'Saved {count:,} make-campaign combinations across {len(groups):,} makes')


def refresh(path=None):
    if path:
        return import_file(path)
    with tempfile.TemporaryDirectory(prefix='vehicle-history-') as temporary:
        archive = Path(temporary) / 'recalls.csv'
        request = urllib.request.Request(URL, headers={'User-Agent': 'CoolCode.ca vehicle recall history'})
        with urllib.request.urlopen(request, timeout=300) as response, archive.open('wb') as output:
            shutil.copyfileobj(response, output)
        import_file(archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', help='Use a downloaded Transport Canada monthly CSV')
    refresh(parser.parse_args().file)
