"""Check the six reviewed notices from a pinned, read-only VPS installation."""
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.request import HTTPRedirectHandler, Request, build_opener

PATH = Path(__file__).resolve().parents[1] / "web/car-seats/notices.json"
PREFIX = "https://tc.canada.ca/en/road-transportation/defects-recalls-vehicles-tires-child-car-seats/"
NOTICES = PREFIX + "safety-alerts-notices-child-car-seats/"
URLS = (
    PREFIX + "evenflo-revolve360-slim-car-seats-non-compliance-french-label",
    PREFIX + "evenflo-revolve360-slim-car-seats-non-compliance-chest-acceleration",
    NOTICES + "evenflo-revolve360-slim-convertible-car-seats-headrest-foam-access",
    NOTICES + "diono-liteclik30-xt-safeplus-infant-car-seats-non-compliance-handle-position-instructions",
    PREFIX + "cybex-aton-g-swivel-car-seats-loose-detached-harness",
    NOTICES + "evenflo-reo-car-seats-non-compliance-change-position-headrest",
)
LIMIT = 3_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(url):
    if url not in URLS:
        raise ValueError("Unexpected Transport Canada URL")
    request = Request(url, headers={"User-Agent": "CoolCode Recall Radar editorial source verification"})
    with build_opener(NoRedirect).open(request, timeout=35) as response:
        if (response.status != 200 or response.url != url or response.headers.get("Content-Range")
                or response.headers.get_content_type() != "text/html"):
            raise ValueError("Expected the complete official notice")
        raw = response.read(LIMIT + 1)
        if not raw or len(raw) > LIMIT or int(response.headers.get("Content-Length", len(raw))) != len(raw):
            raise ValueError("Unexpected notice size")
    return raw.decode("utf-8")


def digest(markup):
    # Match check_seats.digest_notice exactly for an unambiguous document.
    mains = re.findall(r"<main\b[^>]*>(.*?)</main>", markup, re.I | re.S)
    if len(mains) != 1 or len(re.findall(r"<main\b", markup, re.I)) != 1:
        raise ValueError("Review changed federal notice layout")
    text = " ".join(unescape(re.sub("<[^>]+>", " ", mains[0])).split())
    if not text:
        raise ValueError("Empty federal notice")
    return sha256(text.encode()).hexdigest()


def collect():
    # Stop on the first failed request. Only the six digests leave the VPS.
    return {"notice_hashes": [digest(download(url)) for url in URLS]}


def apply(evidence, checked_at):
    data = json.loads(PATH.read_text(encoding="utf8"))
    at = datetime.strptime(checked_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if at <= datetime.fromisoformat(data["checked_at"].replace("Z", "+00:00")) or at > datetime.now(timezone.utc):
        raise ValueError("A newer completed notice check is required")
    records = data["records"]
    if (data["notices"] != len(URLS) or tuple(r["source"] for r in records) != URLS
            or data["models"] != len({model for row in records for model in row["models"]})):
        raise ValueError("Reviewed Transport Canada coverage changed")
    expected = [row["source_sha256"] for row in records]
    if (not all(re.fullmatch("[a-f0-9]{64}", h) for h in expected)
            or evidence != {"notice_hashes": expected}):
        raise ValueError("Independent notice hashes differ from the reviewed set")
    data["checked_at"] = checked_at
    with NamedTemporaryFile(dir=PATH.parent, delete=False, mode="w", encoding="utf8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
        fp.write("\n")
    Path(fp.name).replace(PATH)
