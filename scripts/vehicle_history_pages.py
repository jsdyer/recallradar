"""Build source-backed model-year examples and add them to the sitemap."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

BASE = 'https://coolcode.ca/recallradar/vehicle-history/'
EXAMPLES = [('bmw-x3-2011', 'BMW', 'X3', '2011'), ('ford-f150-2020', 'FORD', 'F-150', '2020'), ('honda-civic-2018', 'HONDA', 'CIVIC', '2018'), ('toyota-corolla-2020', 'TOYOTA', 'COROLLA', '2020'), ('volvo-200-series-1975', 'VOLVO', '200 SERIES', '1975')]


def model_counts(records):
    """Count once per campaign, even when multiple years or model spellings match."""
    models = {}
    for record in records:
        seen = set()
        for model, year in record['variants']:
            key = ''.join(c for c in model.lower() if c.isalnum())
            if not key:
                continue
            _, counts = models.setdefault(key, (model, {}))
            for bucket in ('all', year):
                if bucket and (key, bucket) not in seen:
                    counts[bucket] = counts.get(bucket, 0) + 1
                    seen.add((key, bucket))
    return list(models.values())


def model_index(directory, index):
    rows, campaigns = [], 0
    for entry in index['makes']:
        records = json.loads((directory / 'data' / entry['file']).read_text(encoding='utf-8'))
        if len(records) != entry['count'] or len({r['number'] for r in records}) != len(records):
            raise ValueError('Vehicle campaign count mismatch for ' + entry['make'])
        campaigns += len(records)
        for model, counts in model_counts(records):
            rows.append([entry['make'], model, counts])
    if campaigns != index['campaigns_by_make'] or not rows:
        raise ValueError('Vehicle index does not match the monthly file')
    (directory / 'models.json').write_text(json.dumps(
        {'retrieved': index['retrieved'], 'rows': rows}, separators=(',', ':')), encoding='utf-8')


def build_vehicle_history(stage):
    directory = Path(stage) / 'vehicle-history'
    index = json.loads((directory / 'data/index.json').read_text(encoding='utf-8'))
    model_index(directory, index)
    makes = {item['make']: item for item in index['makes']}
    manufacturer_links = json.loads((directory / 'manufacturers.json').read_text(encoding='utf-8'))
    routes, links = [], []
    saved_bmw = []
    for slug, make, model, year in EXAMPLES:
        if make not in makes:
            continue
        records = json.loads((directory / 'data' / makes[make]['file']).read_text(encoding='utf-8'))
        matches = [record for record in records if any(model.casefold() in item[0].casefold() and item[1] == year for item in record['variants'])]
        if not matches:
            continue
        if slug == 'bmw-x3-2011':
            # Keep the worked VIN example functional after the page has loaded offline.
            for record in matches:
                variants = [v for v in record['variants'] if v == [model, year]]
                if variants:
                    saved_bmw.append({**record, 'variants': variants})
        folder = directory / slug
        folder.mkdir()
        title = f"{year} {make if make == 'BMW' else make.title()} {model} recalls in Canada"
        summaries = ''.join(
            f'<details><summary class="record-summary">{escape(record["system"] or "System unspecified")}'
            f'<small>Transport Canada {escape(record["number"])} · {escape(record["date"])}</small></summary>'
            f'<p>{escape(record["description"])}</p></details>'
            for record in matches[:8])
        query = urlencode({'make': make, 'model': model, 'year': year})
        url = BASE + slug + '/'
        individual = manufacturer_links['makes'].get(make)
        check = (f'<a href="{escape(individual, quote=True)}" rel="noreferrer">Check your VIN with {escape(make)}</a>' if individual
                 else f'<a href="{escape(manufacturer_links["source"], quote=True)}">Find the manufacturer’s VIN lookup</a>')
        note = ('<p><a href="/field-notes/checking-a-used-bmw-x3-for-recalls/">Read the used BMW X3 Field Note</a>. Compare '
                '<a href="https://recalls-rappels.canada.ca/en/alert-recall/transport-canada-recall-2024544-bmw">Transport Canada’s label notice 2024544</a> '
                'with <a href="https://recalls-rappels.canada.ca/en/alert-recall/transport-canada-recall-2024392-bmw">its airbag recall 2024392</a>. '
                'The label notice explains why a recall was unnecessary. A matching archive row alone cannot establish an outstanding repair.</p>'
                if slug == 'bmw-x3-2011' else '')
        html = f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Recall Radar</title><meta name="description" content="{escape(title, quote=True)} from Transport Canada's historical recall database."><link rel="canonical" href="{url}"><link rel="icon" type="image/svg+xml" href="../../tool-icon.svg">
<link rel="stylesheet" href="../../style.css?v=notice2"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head>
<body data-tool-id="recallradar"><header><div class="wrap"><a href="../../">Recall Radar</a><a href="https://coolcode.ca/">CoolCode.ca</a></div></header>
<main class="wrap lookup">
<section class="panel lookup-box vehicle-record"><h1>{escape(title)}</h1>
<p><strong>{len(matches)} matching records</strong> · Transport Canada monthly archive</p>
<div>{check}</div>
<p>A record can’t confirm an outstanding repair. Check the VIN or ask a dealer.</p>
<p class="meta">Archive retrieved {escape(index['retrieved'])}</p>
<a href="../?{escape(query, quote=True)}">Open all matching records</a> · <a href="../#vin-check">Check another VIN or vehicle</a></section>
<section class="panel record-list"><h2>Campaign details</h2>
<p class="muted">Showing {len(matches[:8])} of {len(matches)} · Select a system for details.</p>
{summaries}</section>
{note}
<p><a href="https://recalls-rappels.canada.ca/en">Official recall search</a> · <a href="{escape(index['source'], quote=True)}">Transport Canada source and licence</a></p>
<p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></main></body></html>'''
        (folder / 'index.html').write_text(html, encoding='utf-8')
        routes.append(url)
        links.append(f'<li><a href="./{slug}/">{escape(title)}</a></li>')
    index_path = directory / 'index.html'
    embedded = json.dumps(saved_bmw, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    page = index_path.read_text(encoding='utf-8').replace('<!-- VEHICLE_HISTORY_EXAMPLES -->', '<ul>' + ''.join(links) + '</ul>')
    index_path.write_text(page.replace('<!-- SAVED_BMW_RECORDS -->', '<script type="application/json" id="saved-bmw">' + embedded + '</script>'), encoding='utf-8')
    sitemap_path = Path(stage) / 'sitemap.xml'
    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    for url in [BASE] + routes:
        ET.SubElement(ET.SubElement(root, namespace + 'url'), namespace + 'loc').text = url
    tree.write(sitemap_path, encoding='utf-8', xml_declaration=True)
