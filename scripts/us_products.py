"""Collect CPSC recall notices and aggregate SaferProducts reports separately."""
import base64
import csv
import gzip
from html import unescape
import io
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPORTS = "https://www.saferproducts.gov/WebApi/Cpsc.Cpsrms.Web.Api.svc/"
INDEX = "https://www.cpsc.gov/Recalls"
RSS = "https://www.cpsc.gov/Newsroom/CPSC-RSS-Feed/Recalls-RSS"
EXPORTS = "https://www.cpsc.gov/s3fs-public/recall-data/"
FILES = {"Recall": "recalls_recall_listing.csv", "Warning": "product_safety_warning_listing.csv"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Unavailable(ValueError):
    """Fixed diagnostics only. Never expose URLs, response bodies or credentials."""


def fetch(url, key=None, accept="application/json", limit=12_000_000):
    headers = {"Accept": accept, "User-Agent": "CoolCode Recall Radar (+https://coolcode.ca/recallradar/)"}
    if key:
        if not url.startswith(REPORTS):
            raise Unavailable("unrecognized API")
        token = base64.b64encode((key + ":").encode()).decode("ascii")
        headers["Authorization"] = "Basic " + token
    try:
        with build_opener(NoRedirect).open(Request(url, headers=headers), timeout=90) as response:
            raw = response.read(limit + 1)
    except HTTPError as exc:
        raise Unavailable(f"HTTP {exc.code}") from None
    except OSError:
        raise Unavailable("source unavailable") from None
    if not raw or len(raw) > limit:
        raise Unavailable("unexpected response size")
    return raw


TARGET = Path(__file__).resolve().parents[1] / "web" / "us" / "data"


def pages(key, collection, fields, query, max_pages=200):
    base = REPORTS + collection
    offset = 0
    size = 1000
    start = time.monotonic()
    for page in range(max_pages):
        if time.monotonic() - start > 240:
            raise Unavailable("time budget exceeded")
        params = {"$select": ",".join(fields), **query, "$top": size, "$skip": offset}
        url = base + "?" + urlencode(params, safe="$,")
        root = ET.fromstring(fetch(url, key, accept="application/atom+xml"))
        if root.tag != "{http://www.w3.org/2005/Atom}feed":
            raise Unavailable("unexpected feed")
        entries = root.findall("{*}entry")
        if page == 0:
            print(f"Read {len(entries)} {collection} records on the first page.", flush=True)
        for record in entries:
            props = record.find(".//{*}properties")
            if props is None:
                raise Unavailable("missing fields")
            yield {field: props.findtext("{*}" + field, "") or "" for field in fields}
        # Only use a continuation to detect additional pages. Never send a key to its address.
        more = any(link.get("rel") == "next" for link in root.findall("{*}link"))
        if len(entries) < size and not more:
            return
        if not entries:
            raise Unavailable("empty continuation")
        offset += len(entries)
    raise Unavailable("unexpected pagination")


def previous_month(day):
    return (day.replace(day=1) - timedelta(days=1)).replace(day=1)


def report_totals(key, today, prior=None):
    """Refresh recent months and up to two older months per check. Keep earlier totals explicitly dated."""
    earliest = date(today.year - 4, 1, 1)
    first = previous_month(today)
    counts, ids = Counter(), set()
    if prior:
        first = max(earliest, min(first, previous_month(date.fromisoformat(prior["checked"][:10]))))
        for label, period, n in prior["counts"]:
            if earliest.isoformat()[:7] <= period < first.isoformat()[:7]:
                counts[(label, period)] += n
    categories = {r["ProductCategoryId"]: r["ProductCategoryPublicName"].strip()
                  for r in pages(key, "ProductCategories", ("ProductCategoryId", "ProductCategoryPublicName"), {})}
    if not categories:
        raise Unavailable("no public product categories")
    print(f"Read {len(categories)} public categories.")
    fields = ("IncidentReportId", "IncidentReportPublicationDate", "ProductCategoryId")

    def collect(start, end):
        bounds = (f"IncidentReportPublicationDate ge datetime'{start.isoformat()}T00:00:00' and "
                  f"IncidentReportPublicationDate lt datetime'{end.isoformat()}T00:00:00'")
        records = pages(key, "IncidentDetails", fields, {
            "$filter": bounds, "$orderby": "IncidentReportPublicationDate desc,IncidentReportId",
        }, 200)
        for row in records:
            ident = row["IncidentReportId"]
            published = date.fromisoformat(row["IncidentReportPublicationDate"][:10])
            if not ident or not start <= published < end:
                raise Unavailable("invalid report or publication date")
            if ident in ids:
                raise Unavailable("duplicate report")
            ids.add(ident)
            category = categories.get(row["ProductCategoryId"]) or "Unclassified"
            counts[(category, published.isoformat()[:7])] += 1

    collect(first, today + timedelta(days=1))
    if not ids:
        raise Unavailable("no reports")
    start = first
    if prior:
        start = max(earliest, min(first, date.fromisoformat(prior["from"])))
        if start > earliest:
            back = start
            for _ in range(2):
                back = max(earliest, previous_month(back))
            collect(back, start)
            start = back
    if not any(label != "Unclassified" for label, _ in counts):
        raise Unavailable("unrecognized categories")
    print(f"Aggregated {len(ids):,} distinct public reports in refreshed months.")
    return {"from": start.isoformat(), "refreshedFrom": first.isoformat(), "reports": sum(counts.values()),
            "counts": [[label, period, count] for (label, period), count in sorted(counts.items())]}


def save(name, data, checked):
    TARGET.mkdir(parents=True, exist_ok=True)
    path = TARGET / (name + ".json")
    if path.is_file():
        before = json.loads(path.read_text())
        if data.get("reports") and data["from"] == before["from"] and data["reports"] < before["reports"] * .95:
            raise Unavailable("incomplete report refresh")
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps({"checked": checked.isoformat(timespec="seconds"), **data},
                                  ensure_ascii=False, separators=(",", ":")) + "\n")
    pending.replace(path)


def clean(text):
    return " ".join(unescape(text or "").split())


def publication(text):
    return datetime.strptime(clean(text), "%B %d, %Y").date().isoformat()


def parse_notices(raw, kind):
    """Keep public product descriptions for model-number searches, exclude incident fields."""
    recall = kind == "Recall"
    title = "Recall Heading" if recall else "Product Safety Warning Title"
    when = "Date" if recall else "Product Safety Warning Date"
    number = "Recall Number" if recall else "Product Safety Warning Number"
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if not {title, when, number, "Description", "Name of product", "Hazard Description"}.issubset(rows.fieldnames or ()):
        raise Unavailable("unexpected export")
    for row in rows:
        if recall and not row[title] and row.get("Product Safety Warning Number"):
            continue  # The dedicated warning file has the full announcement.
        if None in row or None in row.values():
            raise Unavailable("invalid notice")
        yield {"type": kind, "date": publication(row[when]), "number": clean(row[number]),
               "title": clean(row[title]) or clean(row["Name of product"]) or "CPSC notice " + clean(row[number]), "product": clean(row["Name of product"]),
               "description": clean(row["Description"]), "hazard": clean(row["Hazard Description"]),
               "firms": " · ".join(filter(None, [clean(row.get(k)) for k in ("Manufacturers", "Importers", "Distributors")]))}


def headlines():
    """Supplement lagging exports. Only link to published CPSC recall/warning pages."""
    try:
        feed = ET.fromstring(fetch(RSS, accept="application/rss+xml,*/*"))
        for item in feed.findall("./channel/item"):
            yield (item.findtext("link", ""), item.findtext("title", ""), item.findtext("pubDate", ""))
    except Exception:
        print("::warning::Recent CPSC RSS headlines unavailable.")
    try:
        index = fetch(INDEX, accept="text/html").decode("utf-8")
        for part in index.split('class="recall-list__date">')[1:]:
            anchor = re.search(r'class="recall-list__title">\s*<a [^>]*href="(/(?:Recalls|Warnings)/[^"]+)"[^>]*>([^<]+)</a>', part)
            if anchor:
                yield ("https://www.cpsc.gov" + anchor[1], anchor[2], part.split("<", 1)[0])
    except Exception:
        print("::warning::Recent CPSC listing unavailable.")


def add_headlines(entries, latest, extra):
    def identity(kind, day, title):
        return kind, day, re.sub(r"[\W_]+", "", title).casefold()

    lookup = {identity(n["type"], n["date"], n["title"]): n for n in entries}
    urls = set()
    for url, title, stamp in extra:
        match = re.fullmatch(r"https://www\.cpsc\.gov/(Recalls|Warnings)/[0-9]{4}/[\w.%~-]+", url)
        if not match or url in urls or not clean(title):
            continue
        kind = match[1][:-1]
        try:
            day = publication(stamp)
        except ValueError:
            continue
        urls.add(url)
        key = identity(kind, day, clean(title))
        if key in lookup:
            lookup[key]["link"] = url
        elif day > latest[kind]:
            entry = {"type": kind, "date": day, "title": clean(title), "link": url}
            lookup[key] = entry
            entries.append(entry)


def notice_sources(entries, latest):
    """Account for each row by origin. An export row may also have a headline link."""
    result = {}
    for kind in ("Recall", "Warning"):
        rows = [r for r in entries if r["type"] == kind]
        exported = [r["date"] for r in rows if "number" in r]
        newer = [r for r in rows if "number" not in r]
        if (not exported or max(exported) != latest[kind]
                or any(r["date"] <= latest[kind] or not r.get("link") for r in newer)):
            raise Unavailable("notice sources disagree")
        result[kind] = {"exported": len(exported), "added": len(newer),
                        "latestAdded": max((r["date"] for r in newer), default=None)}
    if sum(v["exported"] + v["added"] for v in result.values()) != len(entries):
        raise Unavailable("unexpected notice type")
    return result


def collect_notices(checked):
    entries, latest = [], {}
    for kind, filename in FILES.items():
        raw = fetch(EXPORTS + filename, accept="text/csv,*/*", limit=50_000_000)
        notices = list(parse_notices(raw, kind))
        if len(notices) < (9_000 if kind == "Recall" else 300):
            raise Unavailable("incomplete exports")
        latest[kind] = max(n["date"] for n in notices)
        entries.extend(notices)
    add_headlines(entries, latest, headlines())
    entries.sort(key=lambda n: n["date"], reverse=True)
    status = TARGET / "status.json"
    if status.exists():
        previous = json.loads(status.read_text())
        if len(entries) < previous["notices"] * .99 or entries[0]["date"] < previous["latest"]:
            raise Unavailable("incomplete refresh")
    if entries[0]["date"] > checked.date().isoformat():
        raise Unavailable("future notice")
    data = {"latest": entries[0]["date"], "exports": latest, "notices": len(entries)}
    TARGET.mkdir(parents=True, exist_ok=True)
    sources = notice_sources(entries, latest)
    archive = TARGET / "notices.json.gz"
    payload = json.dumps({**data, "rows": entries}, ensure_ascii=False, separators=(",", ":")).encode()
    pending = archive.with_suffix(".tmp")
    pending.write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))
    pending.replace(archive)
    save("status", {**data, "sources": sources}, checked)
    print(f"Prepared {len(entries):,} CPSC notices and warnings.")



def main():
    try:
        import vehicle_complaints
        vehicle_complaints.refresh()
    except Exception as exc:
        if not (TARGET / "nhtsa/index.json").is_file():
            raise RuntimeError("First NHTSA import failed") from exc
        print(f"::warning::NHTSA refresh unavailable ({type(exc).__name__}). Keeping previous vehicle counts.")
    checked = datetime.now(timezone.utc)
    try:
        collect_notices(checked)
    except Exception as exc:
        print(f"::warning::CPSC refresh failed ({type(exc).__name__}). Retaining previous notices.")
    key = os.getenv("SAFERPRODUCTS_APP_KEY", "").strip()
    if key:
        try:
            existing = TARGET / "reports.json"
            prior = json.loads(existing.read_text()) if existing.is_file() else None
            if prior and prior["checked"][:10] == checked.date().isoformat() and os.getenv("GITHUB_EVENT_NAME") == "push":
                print("Incident reports are already current for this UTC date.")
                return
            save("reports", report_totals(key, checked.date(), prior), checked)
        except Unavailable as exc:
            print(f"::warning::SaferProducts unavailable ({exc}). Retaining earlier totals if present.")
        except Exception as exc:
            print(f"::warning::SaferProducts unavailable ({type(exc).__name__}). Retaining earlier totals if present.")
    else:
        print("::warning::Missing SAFERPRODUCTS_APP_KEY")


if __name__ == "__main__":
    main()
