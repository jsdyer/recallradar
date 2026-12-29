"""Publish consumer topic results using the category labels in the Canadian recall export."""
from html import escape
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
import json

BASE = "https://coolcode.ca/recallradar/"
SOURCE = "https://recalls-rappels.canada.ca/en"
LIMIT = 12


def topic_matches(row, label):
    return label in [value.strip() for value in row.get("category", "").split(" - ")]


def link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def render(path, title, description, content, heading):
    url = BASE + path
    depth = "../" * path.count("/")
    return f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Recall Radar</title><meta name="description" content="{escape(description,quote=True)}">
<link rel="canonical" href="{url}"><meta property="og:title" content="{escape(title,quote=True)}">
<meta property="og:description" content="{escape(description,quote=True)}"><meta property="og:url" content="{url}">
<link rel="icon" type="image/svg+xml" href="{depth}tool-icon.svg">
<link rel="stylesheet" href="{depth}style.css?v=notice2"><script defer src="{depth}topics.js?v=notice2"></script><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script>
</head><body data-tool-id="recallradar"><a class="skip" href="#main">Skip to notices</a>
<header><div class="wrap">{link(depth,"Recall Radar")}{link("https://coolcode.ca/","CoolCode.ca")}</div></header>
<main class="wrap lookup" id="main"><h1 class="topic-title">{escape(heading)}</h1>{content}
<p data-coolcode-commitments>No account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></main>
<footer class="wrap">{link(SOURCE,"Government of Canada recalls and safety alerts")} · {link("https://coolcode.ca/report/?tool=recallradar","Report an issue")}</footer>
</body></html>'''


def notice_browser(directory, rows, links, base):
    # Only the selected categories are needed here. Keep the full vehicle feed out of the page.
    data = [{key: row.get(key, "") for key in
             ("id", "title", "product", "url", "issue", "updated", "category", "archived")} for row in rows]
    (directory / "notices.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    current = [r for r in rows if not r.get("archived")]
    preview = []
    for row in current[:LIMIT]:
        updated = escape(row.get("updated") or "Date unavailable")
        issue = escape(row.get("issue") or "")
        preview.append(f'<li class="topic-item">{link(row["url"],row["title"])}<br>'
                       f'<span class="muted">Updated {updated}{" · " + issue if issue else ""}</span></li>')
    return f"""<section class="panel lookup-box" aria-labelledby="notice-heading">
<div hidden id="topic-controls">
<form id="topic-search" role="search">
<label id="notice-heading" for="term">Product, brand or issue</label>
<div class="search-line"><input type="search" autocomplete="off" enterkeyhint="search" id="term"><button type="submit">Search</button></div>
</form>
<div class="row quick-actions">
<details id="topic-filters"><summary>Filters<span id="topic-filter-note"></span></summary>
<div class="filters"><label>Last updated in<select id="updated-year"><option value="">All years</option></select></label></div>
<label><input type="checkbox" id="archived"> Include archived notices</label></details>
<button type="button" id="clear" hidden>Clear filters</button>
<details id="issue-chart"><summary>Most frequent issues</summary>
<p class="muted">Choose a bar to filter notices. Each bar shows the share of matches with that issue. A notice can list several issues or none. Counts cannot measure product risk. <a href="./notices.json" download>Download this page’s source rows (JSON)</a>.</p>
<div id="issues"></div></details>
</div></div>
<p id="scope">Showing {len(preview)} of {len(current):,} non-archived notices by last update.</p>
<p id="matches" tabindex="-1" role="status"></p>
<p class="safety">Check models, lots and instructions in the official notice. No match doesn’t guarantee safety.</p>
<ul class="topic-results" id="notices" data-base="{base}">{''.join(preview)}</ul>
<button hidden id="more">Show more notices</button>
<p class="coverage">{links}</p>
<p><a href="#matches">Back to matches</a> · <a href="https://recalls-rappels.canada.ca/en">Check the federal database</a></p></section>"""


def publish_topics(stage, snapshot):
    topics = json.loads((stage / "product-topics.json").read_text())
    if len({t["slug"] for t in topics}) != len(topics) or len({t["label"] for t in topics}) != len(topics):
        raise ValueError("Duplicate recall topic")
    directory = stage / "records"
    directory.mkdir()
    paths = ["records/"]
    if (stage / "timelines/index.html").is_file():
        paths.extend(["timelines/", "us/"])
    entries = []
    date = (snapshot.get("retrievedAt") or snapshot["built"])[:10]
    date_note = ("Snapshot retrieved " if snapshot.get("retrievedAt") else "Snapshot built ") + date + "."
    options = []
    for topic in topics:
        label, slug = topic["label"], topic["slug"]
        options.append(f'<option value="{escape(slug,quote=True)}">{escape(label)}</option>')
        rows = [r for r in snapshot["rows"] if topic_matches(r, label)]
        current = [r for r in rows if not r.get("archived")]
        archived = len(rows) - len(current)
        heading = topic.get("heading",label)
        title = f"{heading} recalls and safety alerts in Canada"
        description = (f"Search {len(rows):,} Canadian notices for {label.lower()} by brand, product or issue. Include archived notices if needed. "
                       "Check affected models and instructions in the official notices.")
        search = "../../?" + urlencode({"category": slug}) + "#search-title"
        topic_dir = directory / slug
        topic_dir.mkdir()
        links = f'{link("../","All categories")} · {link(search, "Open in Recall Radar")}'
        body = (notice_browser(topic_dir, rows, links, "../../")
                + f'<p>{len(current):,} non-archived notices · {archived:,} archived. {escape(date_note)}</p>'
                + '<p>The publisher can assign a notice to several categories. '
                'A missing match or an archive flag cannot establish whether a particular product is safe. '
                'Use the model or lot number and the instructions in the official notice.</p>')
        (topic_dir / "index.html").write_text(render(f"records/{slug}/",title,description,body,heading+" recalls in Canada"),encoding="utf-8")
        latest = ("Latest update " + escape(current[0]["updated"])) if current and current[0].get("updated") else ""
        entries.append(f'<li class="topic-item">{link("./"+slug+"/",label)}<br>{len(current):,} non-archived · {archived:,} archived<br><small>{latest}</small></li>')
        if rows:
            paths.append(f"records/{slug}/")
    # Count a multi-category notice once in the combined view.
    combined = [r for r in snapshot["rows"] if any(topic_matches(r, t["label"]) for t in topics)]
    description = (f"Search {len(combined):,} Canadian recalls and safety alerts across {len(topics)} consumer product categories. "
                   "Find a brand or product and open its federal notice.")
    links = link("#categories","Browse categories") + " · " + link("../#query","Search all notices")
    body = (notice_browser(directory, combined, links, "../")
            + f'<p>{escape(date_note)} Each notice counts once here, even when listed in several categories.</p>'
            + '<nav class="task-entries" aria-label="Recall searches">'
            + link("#notice-heading","Search these products")
            + link("../#query","Search all categories including food")
            + link("../vehicle-history/","Vehicle recall history")
            + link("../car-seats/","Child seat notices") + '</nav>'
            + '<nav id="categories" aria-label="Product categories"><ul class="topic-grid">'+''.join(entries)+'</ul></nav>')
    (directory / "index.html").write_text(render("records/","Canadian product recalls by brand and category",description,body,"Canadian product recalls"),encoding="utf-8")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in paths:
        ET.SubElement(ET.SubElement(sitemap,"url"),"loc").text = BASE+path
    (stage / "sitemap.xml").write_bytes(ET.tostring(sitemap,encoding="utf-8",xml_declaration=True))
    return "".join(options)
