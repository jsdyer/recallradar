"""Index literal CFIA food tables alongside the complete non-archived CFIA title list."""
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
from urllib.request import Request, urlopen

# Keep the two notices for the same UPC and the expanded and conditional examples.
EXAMPLES = {"81354", "81287", "83113", "83108", "82969"}
OFFICIAL = re.compile(r"https://recalls-rappels\.canada\.ca/en/alert-recall/[a-zA-Z0-9_%-]+")
BATCH = 8
WINDOW = 100
RECHECK = 14


class ProductTable(HTMLParser):
    """Reject ambiguous table layouts instead of guessing which code belongs to which item."""
    def __init__(self, identity):
        super().__init__()
        self.identity = identity
        self.modified = None
        self.inside = self.finished = False
        self.rows = []
        self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "dcterms.modified":
            self.modified = attrs.get("content")
        if tag == "table":
            table = attrs.get("id", "")
            if self.inside:
                raise ValueError("Nested table")
            if "field_affected_products" in table:
                if self.finished or table != f"tablefield-node-{self.identity}-field_affected_products-0":
                    raise ValueError("Unexpected product table")
                self.inside = True
        if not self.inside:
            return
        if tag == "tr":
            if self.row is not None:
                raise ValueError("Unfinished row")
            self.row = []
        if tag in {"td", "th"}:
            if (self.cell is not None or self.row is None or
                    attrs.get("rowspan", "1") != "1" or attrs.get("colspan", "1") != "1"):
                raise ValueError("Ambiguous cells")
            self.cell = []
        elif tag in {"p", "br", "li", "div"} and self.cell is not None:
            self.cell.append("\n")

    def handle_endtag(self, tag):
        if not self.inside:
            return
        if tag in {"td", "th"}:
            if self.cell is None:
                raise ValueError("Unexpected end of cell")
            lines = [" ".join(x.split()) for x in "".join(self.cell).splitlines()]
            self.row.append("\n".join(x for x in lines if x))
            self.cell = None
        elif tag == "tr":
            if self.row is None or self.cell is not None or len(self.row) != 5:
                raise ValueError("Expected five fields")
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            if self.row is not None:
                raise ValueError("Unfinished table")
            self.inside, self.finished = False, True

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def parse(record, html):
    reader = ProductTable(record["id"])
    reader.feed(html)
    reader.close()
    if not reader.finished or len(reader.rows) < 2 or reader.modified != record["updated"]:
        raise ValueError("Missing or revised table")
    header = [s.lower().strip("\ufeff` ") for s in reader.rows[0]]
    # These spellings are present on the source pages.
    if (header[0] != "brand" or header[1] not in ("product", "procdut")
            or header[2] not in ("size", "format") or header[3] != "upc"
            or header[4] not in ("code", "codes")):
        raise ValueError("Unexpected headings")
    return [dict(zip(("brand", "product", "size", "upc", "codes"), row))
            for row in reader.rows[1:] if any(row)]


def download(url):
    if not OFFICIAL.fullmatch(url):
        raise ValueError("Expected a public CFIA page")
    with urlopen(Request(url, headers={"User-Agent": "CoolCode.ca Recall Radar"}), timeout=9) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError("Unexpected page")
        body = response.read(2000001)
        if len(body) > 2000000:
            raise ValueError("Page too large")
        return body.decode("utf-8")


def edition(n):
    return {k: n[k] for k in ("updated", "title", "url", "issue", "product")}


def collect(notices, saved, checked, fetch=download, batch=BATCH):
    """Limit requests. Never reuse a package table if a notice changes or disappears."""
    day = date.fromisoformat(checked)
    data = {}
    work = []
    for i, n in enumerate(notices):
        key = n["id"]
        if (i >= WINDOW and key not in EXAMPLES) or not n["updated"] or not OFFICIAL.fullmatch(n["url"]):
            continue
        prev = saved.get(key)
        if prev and prev["edition"] == edition(n) and prev["checked"] <= checked:
            age = (day - date.fromisoformat(prev["checked"])).days
            if age < (RECHECK if prev["rows"] else 2):
                data[key] = prev
                continue
        # New and amended notices first. Cap work per build to avoid burdening the site.
        work.append((0 if key in saved and saved[key]["edition"] != edition(n)
                     else 1 if key in EXAMPLES else 2 if i < 12 else 3, i, n))
    for _, _, n in sorted(work)[:batch]:
        try:
            rows = parse(n, fetch(n["url"]))
        except (OSError, ValueError, HTTPException) as exc:
            print(f'Food label {n["id"]} unavailable ({type(exc).__name__}). Linking the notice only.')
            rows = []
        data[n["id"]] = dict(edition=edition(n), rows=rows, checked=checked)
    return data


def publish(root, stage, snapshot, retain):
    path = root / "history/food-labels.json"
    saved = json.loads(path.read_text()) if path.is_file() else {}
    notices = [dict(id=n["id"], **edition(n)) for n in snapshot["rows"]
               if n.get("org") == "CFIA" and not n["archived"]]
    live = snapshot.get("retrievedAt")
    if live:
        saved = collect(notices, saved, datetime.now(timezone.utc).date().isoformat())
        if retain and notices:
            path.write_text(json.dumps(saved, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    for n in notices:
        entry = saved.get(n["id"])
        if entry and entry["edition"] == edition(n) and entry["rows"]:
            n.update(rows=entry["rows"], checked=entry["checked"])
    output = stage / "food/labels.json"
    output.write_text(json.dumps({"retrieved": live, "notices": notices}, ensure_ascii=False, separators=(",", ":")))
