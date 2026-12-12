"""Collect CPSC recall notices and aggregate SaferProducts reports separately."""
import base64
from collections import Counter
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPORTS = "https://www.saferproducts.gov/WebApi/Cpsc.Cpsrms.Web.Api.svc/"
RECALLS = "https://www.saferproducts.gov/RestWebServices/Recall"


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
    for _ in range(max_pages):
        params = {"$select": ",".join(fields), **query, "$top": size, "$skip": offset}
        url = base + "?" + urlencode(params, safe="$,")
        root = ET.fromstring(fetch(url, key, accept="application/atom+xml"))
        if root.tag != "{http://www.w3.org/2005/Atom}feed":
            raise Unavailable("unexpected feed")
        entries = root.findall("{*}entry")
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


def report_totals(key, today):
    first = date(today.year - 4, 1, 1)
    categories = {r["ProductCategoryId"]: r["ProductCategoryPublicName"].strip()
                  for r in pages(key, "ProductCategories", ("ProductCategoryId", "ProductCategoryPublicName"), {})}
    if not categories:
        raise Unavailable("no public product categories")
    print(f"Read {len(categories)} public categories.")
    counts, ids = Counter(), set()
    fields = ("IncidentReportId", "IncidentReportPublicationDate", "ProductCategoryId")
    records = pages(key, "IncidentDetails", fields, {
        "$filter": f"IncidentReportPublicationDate ge datetime'{first.isoformat()}T00:00:00'",
        "$orderby": "IncidentReportPublicationDate desc,IncidentReportId",
    }, 650)
    for row in records:
        ident = row["IncidentReportId"]
        published = date.fromisoformat(row["IncidentReportPublicationDate"][:10])
        if not ident or published < first or published > today:
            raise Unavailable("invalid report or publication date")
        if ident in ids:
            raise Unavailable("duplicate report")
        ids.add(ident)
        category = categories.get(row["ProductCategoryId"]) or "Unclassified"
        counts[(category, published.isoformat()[:7])] += 1
    if not ids:
        raise Unavailable("no reports")
    print(f"Aggregated {len(ids):,} distinct public reports.")
    return {"from": first.isoformat(), "reports": len(ids),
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


def main():
    checked = datetime.now(timezone.utc)
    key = os.getenv("SAFERPRODUCTS_APP_KEY", "").strip()
    if key:
        try:
            save("reports", report_totals(key, checked.date()), checked)
        except Unavailable as exc:
            print(f"::warning::SaferProducts unavailable ({exc}). Retaining earlier totals if present.")
        except Exception as exc:
            print(f"::warning::SaferProducts unavailable ({type(exc).__name__}). Retaining earlier totals if present.")
    else:
        print("::warning::Missing SAFERPRODUCTS_APP_KEY")


if __name__ == "__main__":
    main()
