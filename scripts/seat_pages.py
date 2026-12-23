from html import escape
import json
from xml.etree import ElementTree as ET


def build_seats(stage):
    data=json.loads((stage/"car-seats/notices.json").read_text())
    rows=data["records"]
    if data["notices"]!=len(rows) or data["models"]!=len({m for row in rows for m in row["models"]}):
        raise ValueError("Child-seat source counts mismatch")
    source="https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats/safety-alerts-notices-child-car-seats"
    sources="".join(f'<li><a href="{escape(r["source"])}">{escape(r["seat"])} · {escape(r["subject"])}</a> ({r["published"]}). Manufactured {r["start"]} through {r["end"]}. Model numbers: {", ".join(map(escape,r["models"]))}.</li>' for r in rows)
    canonical="https://coolcode.ca/recallradar/car-seats/"
    html=f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Check a Canadian child car seat by model and manufacture date · Recall Radar</title><meta name="description" content="Match the model number and date on a Canadian child car seat label to reviewed Transport Canada notices for Evenflo, Diono and Cybex."><link rel="canonical" href="{canonical}"><link rel="icon" type="image/svg+xml" href="../tool-icon.svg">
<link rel="stylesheet" href="../style.css"><script type="module" src="./app.mjs"></script><script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script></head><body><header><div class="wrap"><a href="../">← Recall Radar</a><a href="https://coolcode.ca/">CoolCode.ca</a></div></header><main class="wrap"><h1>Canadian child car seat notice lookup</h1><p>Find the model or article number and manufacture date on the seat’s label. Check both against the dates printed on each Canadian notice.</p>
<p>Last complete check of these {data["notices"]} notices on <time datetime="{escape(data["checked_at"])}">{escape(data["checked_at"][:10])} UTC</time>. Check the <a href="{source}">full Transport Canada list</a> for other models and later notices.</p>
<section class="panel"><h2>Check the seat label</h2><form id="seat-lookup" class="filters"><label>Exact model or article number<input id="seat-model" maxlength="45" placeholder="e.g. 56100-NA-01" required></label><label>Manufacture date or month<input id="seat-date" maxlength="10" placeholder="YYYY-MM-DD or YYYY-MM"></label><button>Check notices</button></form><p id="seat-status" role="status"></p><div id="matches"></div></section>
<section class="panel"><h2>Read a date boundary</h2><p>Diono’s notice covers model 56100-NA-01 made from July 24 through October 12, 2024. July 23 falls outside the stated range. A label showing only July 2024 requires checking the day.</p><p><a href="?model=56100-NA-01&amp;made=2024-07-24">Check the first included day</a> · <a href="?model=56100-NA-01&amp;made=2024-07">Try a month without the day</a></p></section>
<section class="panel"><h2>Coverage and official notices</h2><p>This pilot covers {data["notices"]} reviewed Canadian notices and {data["models"]} unique model numbers, checked {escape(data["checked_at"])}. A seat can appear in several notices. An empty result cannot establish that a seat is safe, repaired, or free of other recalls.</p><p><a href="{source}">Search Transport Canada’s complete child car seat notice index</a> · <a href="../vehicle-history/">Check Canadian vehicle recall records</a> · <a href="https://coolcode.ca/carbench/">Compare vehicles in CarBench</a></p><ul>{sources}</ul></section></main></body></html>'''
    (stage/"car-seats/index.html").write_text(html,encoding="utf-8")
    path=stage/"sitemap.xml";t=ET.parse(path);ns="{http://www.sitemaps.org/schemas/sitemap/0.9}"
    ET.SubElement(ET.SubElement(t.getroot(),ns+"url"),ns+"loc").text=canonical
    ET.register_namespace("","http://www.sitemaps.org/schemas/sitemap/0.9");t.write(path,encoding="utf-8",xml_declaration=True)
