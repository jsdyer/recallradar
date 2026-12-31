"""Build the search snapshot from Health Canada and Transport Canada."""
import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import io
from http.client import IncompleteRead
import json
from pathlib import Path
import re
import shutil
import tempfile
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from refresh_vehicle_history import CAMPAIGN_PATTERN, campaign_id
from notice_history import publish as publish_history
from notice_downloads import publish_canada, publish_us
from food_labels import publish as publish_food_labels
from seat_pages import build_seats
from product_topics import publish_topics
from public_pages import publish_pages
from vehicle_history_pages import build_vehicle_history

ROOT = Path(__file__).resolve().parents[1]
HEALTH = 'https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json'
HEALTH_CSV = HEALTH.removesuffix('.json') + '.csv'
TRANSPORT = 'https://opendatatc.tc.canada.ca/vrdb_60days_daily.csv'
HEALTH_FIELDS = ('NID', 'Title', 'URL', 'Organization', 'Product', 'Issue', 'Category', 'Last updated', 'Archived')
TRANSPORT_FIELDS = ('RECALL_NUMBER_NUM', 'MAKE_NAME_NM', 'MODEL_NAME_NM', 'YEAR', 'RECALL_DATE_DTE',
                    'LAST_UPDATE_DATE', 'NOTIFICATION_TYPE_ETXT', 'CATEGORY_ETXT')


def read_export(url, limit, chunk=None, *, metadata=None):
    """Accept a full response or contiguous ranges of one strongly identified edition."""
    data = bytearray()
    tag = total = None
    while True:
        headers = {'User-Agent': 'CoolCode/1.0', 'Accept-Encoding': 'identity'}
        if chunk:
            end = min(len(data) + chunk, total or limit) - 1
            headers['Range'] = f'bytes={len(data)}-{end}'
            if tag:
                headers['If-Range'] = tag
        with urlopen(Request(url, headers=headers), timeout=35) as response:
            if metadata is not None and not data:
                metadata['modified'] = response.headers.get('Last-Modified')
            if response.status == 200 and not data:
                part = response.read(limit + 1)
                if not 0 < len(part) <= limit or int(response.headers.get('Content-Length', len(part))) != len(part):
                    raise ValueError('Unexpected download size')
                return part
            if not chunk or response.status != 206:
                raise ValueError('Export changed or server did not return the requested range')
            match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', response.headers.get('Content-Range', ''))
            current = response.headers.get('ETag', '')
            if not match or not re.fullmatch(r'"[^"]+"', current):
                raise ValueError('Missing range or strong edition identifier')
            start, stop, size = map(int, match.groups())
            if ((tag is not None and (tag != current or total != size)) or not 0 < size <= limit
                    or start != len(data) or stop != min(end, size - 1) or start > stop):
                raise ValueError('Inconsistent export ranges')
            tag, total = current, size
            part = response.read(stop - start + 2)
            if len(part) != stop - start + 1:
                raise ValueError('Incomplete export range')
            data.extend(part)
            if len(data) == total:
                return bytes(data)


def download(url, limit, *, metadata=None):
    for attempt in range(3):
        try:
            chunk = 4 * 1024 ** 2 if url in (HEALTH, HEALTH_CSV) and attempt else None
            data = read_export(url, limit, chunk, metadata=metadata)
            if url == HEALTH:
                json.loads(data)  # A truncated response can still claim HTTP 200.
            return data
        except (OSError, ValueError, IncompleteRead):
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def clean(value):
    return ' '.join(str(value or '').split())


def iso(value):
    try:
        return date.fromisoformat(clean(value)).isoformat()
    except ValueError:
        return ''


def transport_details(data):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline=''))
    if not set(TRANSPORT_FIELDS).issubset(reader.fieldnames or []):
        raise ValueError('Missing fields in Transport Canada CSV.')
    recalls = defaultdict(lambda: {'vehicles': set(), 'types': set(), 'categories': set(), 'date': '', 'updated': ''})
    for row in reader:
        number = campaign_id(row[TRANSPORT_FIELDS[0]])
        entry = recalls[number]
        make, model, year = (clean(row[key]) for key in TRANSPORT_FIELDS[1:4])
        if make or model or year:
            entry['vehicles'].add((make, model, year.removesuffix('.0')))
        entry['date'] = max(entry['date'], iso(row[TRANSPORT_FIELDS[4]]))
        entry['updated'] = max(entry['updated'], iso(row[TRANSPORT_FIELDS[5]]))
        for key, field in zip(('types', 'categories'), TRANSPORT_FIELDS[6:]):
            if value := clean(row[field]):
                entry[key].add(value)
    if not recalls:
        raise ValueError('No Transport Canada vehicle notices found.')
    return {number: {key: sorted(value) if isinstance(value, set) else value for key, value in entry.items()}
            for number, entry in recalls.items()}


def merged_snapshot(health, transport):
    incoming = health if isinstance(health, list) else json.loads(health)
    if not isinstance(incoming, list) or len(incoming) < 500 or not set(HEALTH_FIELDS).issubset(incoming[0]):
        raise ValueError('Unexpected Health Canada JSON.')
    items = {}
    matched = set()
    for row in incoming:
        identity, title, url, org, product, issue, category, updated, archived = (
            clean(row.get(key)) for key in HEALTH_FIELDS)
        parsed = urlsplit(url)
        if not identity or not title or parsed.scheme != 'https' or parsed.netloc != 'recalls-rappels.canada.ca':
            continue
        item = {'id': identity, 'title': title, 'url': url, 'org': org, 'product': product, 'issue': issue,
                'category': category, 'updated': iso(updated), 'archived': archived == '1'}
        if org == 'TC' and (match := re.fullmatch(rf'Transport Canada Recall - ({CAMPAIGN_PATTERN}) - .+', title)):
            number = match.group(1)
            item['number'] = number
            if number in transport:
                item['transport'] = transport[number]
                matched.add(number)
        if identity not in items or items[identity]['updated'] < item['updated']:
            items[identity] = item
    if len(items) < 500:
        raise ValueError('Too few valid Health Canada notices.')
    for number, details in transport.items():
        if number not in matched:
            items[f'TC-{number}'] = {'id': f'TC-{number}', 'title': f'Transport Canada recall {number}', 'org': 'TC',
                                     'number': number, 'updated': details['updated'], 'transport': details}
    rows = sorted(items.values(), key=lambda item: (item['updated'], item['id']), reverse=True)
    return {'built': date.today().isoformat(), 'matched': len(matched),
            'transportUpdated': max(row['updated'] for row in transport.values()), 'rows': rows}


def portal_edition(data, kind, modified):
    """Validate the whole file before comparing its edition with the alternative."""
    if kind == 'csv':
        reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
        if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
            raise ValueError('Duplicate CSV headers')
        rows = list(reader)
    else:
        rows = json.loads(data)
    if not isinstance(rows, list) or len(rows) < 500:
        raise ValueError('Incomplete portal export')
    required = set(HEALTH_FIELDS)
    ids = set()
    latest = ''
    for r in rows:
        if (not isinstance(r, dict) or not required.issubset(r)
                or (kind == 'csv' and (None in r or None in r.values()))
                or not clean(r['NID']).isdigit() or not clean(r['Title'])
                or not clean(r['URL']).startswith('https://recalls-rappels.canada.ca/')
                or str(r['Archived']).strip() not in ('0', '1')):
            raise ValueError('Malformed portal record')
        ids.add(clean(r['NID']))
        latest = max(latest, iso(r['Last updated']))
    if len(ids) < 500 or not latest:
        raise ValueError('Too few distinct IDs or no dated records')
    stamp = parsedate_to_datetime(modified) if modified else None
    if not stamp or not stamp.tzinfo:
        raise ValueError('Missing dated export header')
    return rows, ids, dict(format=kind, modified=stamp.astimezone(timezone.utc).isoformat(),
                           latestUpdate=latest, notices=len(ids))


def portal_snapshot(transport):
    """Use a single official edition. Never fill gaps by combining different releases."""
    editions = []
    for kind, url in [('json', HEALTH), ('csv', HEALTH_CSV)]:
        meta = {}
        try:
            data = download(url, 64 * 1024 ** 2, metadata=meta)
            editions.append(portal_edition(data, kind, meta['modified']))
        except (OSError, ValueError, IncompleteRead, csv.Error, OverflowError) as exc:
            print(f'::warning::Cannot validate portal {kind.upper()} ({type(exc).__name__}).')
    if not editions:
        raise ValueError('No complete dated Health Canada export')
    editions.sort(key=lambda entry: entry[2]['modified'], reverse=True)
    rows, ids, source = editions[0]
    if len(editions) == 2:
        _, other_ids, other = editions[1]
        if source['latestUpdate'] < other['latestUpdate']:
            raise ValueError('Newer portal file omits the latest notice date')
        if source['modified'] == other['modified'] and ids != other_ids:
            raise ValueError('Cannot order conflicting portal releases')
        source['comparison'] = dict(other, selectedOnly=len(ids - other_ids), otherOnly=len(other_ids - ids))
    print('Portal edition:', source)
    result = merged_snapshot(rows, transport)
    result['portal'] = source
    return result


def publish_noticegarage(root, stage):
    """Package the independent feature without changing the public counter ID."""
    feature = root / 'merged' / 'noticegarage'
    subprocess.run([sys.executable, 'scripts/build.py'], cwd=feature, check=True)
    target = stage / 'noticegarage'
    shutil.copytree(feature / 'dist', target, ignore=shutil.ignore_patterns('.nojekyll'))
    for page in target.rglob('*.html'):
        html = page.read_text(encoding='utf-8')
        html = html.replace('https://coolcode.ca/noticegarage/', 'https://coolcode.ca/recallradar/noticegarage/')
        html = html.replace('https://github.com/jsdyer/noticegarage', 'https://github.com/jsdyer/recallradar/tree/main/merged/noticegarage')
        html = html.replace('/report/?tool=noticegarage', '/report/?tool=recallradar')
        page.write_text(html, encoding='utf-8')


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--health-file', type=Path)
    args.add_argument('--transport-file', type=Path)
    args.add_argument('--retain',action='store_true')
    sources = args.parse_args()
    transport_input = sources.transport_file.read_bytes() if sources.transport_file else download(TRANSPORT, 8 * 1024 ** 2)
    transport = transport_details(transport_input)
    snapshot = (merged_snapshot(sources.health_file.read_bytes(), transport)
                if sources.health_file else portal_snapshot(transport))
    retrieved = None
    if not (sources.health_file or sources.transport_file):
        retrieved = datetime.now(timezone.utc).isoformat(timespec='seconds')
    snapshot['retrievedAt'] = retrieved
    output = ROOT / 'dist'
    with tempfile.TemporaryDirectory(dir=ROOT) as work:
        stage = Path(work) / 'site'
        shutil.copytree(ROOT / 'web', stage)
        us_archive = stage / 'us' / 'data' / 'notices.json.gz'
        if us_archive.is_file():
            us_data = gzip.decompress(us_archive.read_bytes())
            us_archive.with_suffix('').write_bytes(us_data)
            publish_us(us_archive.parent, json.loads(us_data))
        for shard in (stage / 'us/data/nhtsa').glob('*.json.gz'):
            shard.with_suffix('').write_bytes(gzip.decompress(shard.read_bytes()))
            shard.unlink()
        publish_history(ROOT,stage,snapshot,sources.retain)
        publish_food_labels(ROOT, stage, snapshot, sources.retain)
        page = (stage / 'index.html').read_text(encoding='utf-8')
        page = page.replace("<!-- product-categories -->", publish_topics(stage, snapshot))
        publish_pages(stage, page, json.loads((ROOT / 'tool.json').read_text(encoding='utf-8')), snapshot)
        build_vehicle_history(stage)
        # Skip the large historical model index for searches unrelated to a vehicle.
        makes = json.loads((stage / 'vehicle-history/data/index.json').read_text(encoding='utf-8'))['makes']
        snapshot['vehicleMakes'] = [row['make'] for row in makes]
        build_seats(stage)
        publish_noticegarage(ROOT, stage)
        timeline_data = {
            'built': snapshot['built'],
            'rows': [{key: row.get(key, '') for key in ('title', 'product', 'updated', 'url')}
                     for row in snapshot['rows']
                     if row.get('org') == 'Consumer product safety' and row.get('updated')],
        }
        (stage / 'timelines/canada.json').write_text(
            json.dumps(timeline_data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        publish_canada(stage, snapshot)
        payload = json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')).encode()
        (stage / 'notices.json').write_bytes(payload)
        (stage / 'notices.json.gz').write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))
        status = {key: snapshot[key] for key in ('retrievedAt', 'built', 'transportUpdated', 'matched')}
        status['records'] = len(snapshot['rows'])
        if 'portal' in snapshot:
            status['portal'] = snapshot['portal']
        (stage / 'data-status.json').write_text(json.dumps(status) + '\n', encoding='utf-8')
        if output.exists():
            shutil.rmtree(output)
        stage.rename(output)
    print(f"{len(snapshot['rows']):,} notices, with vehicle model details joined to {snapshot['matched']:,} official identifiers")


if __name__ == '__main__':
    main()
