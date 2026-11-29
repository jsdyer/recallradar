"""Build source-backed model-year examples and add them to the sitemap."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

BASE = 'https://coolcode.ca/recallradar/vehicle-history/'
EXAMPLES = [('ford-f150-2020', 'FORD', 'F-150', '2020'), ('honda-civic-2018', 'HONDA', 'CIVIC', '2018'), ('toyota-corolla-2020', 'TOYOTA', 'COROLLA', '2020'), ('volvo-200-series-1975', 'VOLVO', '200 SERIES', '1975')]


def build_vehicle_history(stage):
    directory = Path(stage) / 'vehicle-history'
    index = json.loads((directory / 'data/index.json').read_text(encoding='utf-8'))
    makes = {item['make']: item for item in index['makes']}
    routes, links = [], []
    for slug, make, model, year in EXAMPLES:
        if make not in makes:
            continue
        records = json.loads((directory / 'data' / makes[make]['file']).read_text(encoding='utf-8'))
        matches = [record for record in records if any(model.casefold() in item[0].casefold() and item[1] == year for item in record['variants'])]
        if not matches:
            continue
        folder = directory / slug
        folder.mkdir()
        title = f'{year} {make.title()} {model} recalls in Canada'
        summaries = ''.join(f'<article><h2>Recall {escape(record["number"])}</h2><p>{escape(record["date"])} · {escape(record["system"])}</p><p>{escape(record["description"])}</p></article>' for record in matches[:8])
        query = urlencode({'make': make, 'model': model, 'year': year})
        url = BASE + slug + '/'
        html = f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Recall Radar</title><meta name="description" content="{escape(title, quote=True)} from Transport Canada's historical recall database."><link rel="canonical" href="{url}"><link rel="stylesheet" href="../../style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="recallradar"><header class="wrap"><a href="https://coolcode.ca/">CoolCode.ca</a> · <a href="../../">Recall Radar</a></header><main class="wrap"><h1>{escape(title)}</h1><p>{len(matches)} matching campaigns in the monthly Transport Canada dataset, retrieved {escape(index['retrieved'])}. Showing up to eight.</p>{summaries}<p>Campaign model lists do not establish whether an individual vehicle is affected or repaired. Check the current official notice and the manufacturer's VIN lookup.</p><p><a href="../?{escape(query, quote=True)}">Open all matching campaigns</a> · <a href="https://recalls-rappels.canada.ca/en">Official recall search</a> · <a href="{escape(index['source'], quote=True)}">Transport Canada source and licence</a></p><p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></main></body></html>'''
        (folder / 'index.html').write_text(html, encoding='utf-8')
        routes.append(url)
        links.append(f'<li><a href="./{slug}/">{escape(title)}</a></li>')
    index_path = directory / 'index.html'
    index_path.write_text(index_path.read_text(encoding='utf-8').replace('<!-- VEHICLE_HISTORY_EXAMPLES -->', '<ul>' + ''.join(links) + '</ul>'), encoding='utf-8')
    sitemap_path = Path(stage) / 'sitemap.xml'
    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    for url in [BASE] + routes:
        ET.SubElement(ET.SubElement(root, namespace + 'url'), namespace + 'loc').text = url
    tree.write(sitemap_path, encoding='utf-8', xml_declaration=True)
