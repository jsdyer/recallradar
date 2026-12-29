"""Date the whole seat review only after every official notice still matches."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

if __package__:
    from .vps_recovery import LIMIT, PREFIX, digest as digest_notice
else:
    from vps_recovery import LIMIT, PREFIX, digest as digest_notice

PATH = Path(__file__).resolve().parents[1] / "web/car-seats/notices.json"


def complete_html(body, headers):
    # Chrome exposes decompressed bodies. Compare the declared transfer
    # length only when the response is uncompressed.
    fields = {key.lower(): value for key, value in headers.items()}
    if (not body or len(body) > LIMIT or "content-range" in fields
            or fields.get("content-type", "").split(";")[0].strip().lower() != "text/html"
            or ("content-encoding" not in fields and int(fields.get("content-length", len(body))) != len(body))):
        raise ValueError("Expected a complete Transport Canada HTML notice")
    return body


def direct(url):
    request = Request(url, headers={"User-Agent": "CoolCode Recall Radar editorial source verification"})
    try:
        with urlopen(request, timeout=45) as response:
            if response.status != 200 or response.url != url:
                raise ValueError("Review the Transport Canada response location")
            return complete_html(response.read(LIMIT + 1), response.headers)
    except HTTPError as error:
        if error.code != 403:
            raise
        raise RuntimeError("Transport Canada denied the request. Try an interactive review with --browser. "
                           "The previous check date is unchanged.") from error


def browser_document(page, url, timeout):
    """Use the publisher's actual document response, never a rendered or edited DOM."""
    from playwright.sync_api import TimeoutError as BrowserTimeout
    # A browser can see an initial refusal or redirect before JavaScript delivers
    # the real page. Keep waiting for that exact document, and retain only the
    # status code if the wait expires. Never log challenge content or redirects.
    last_status = None

    def complete(response):
        nonlocal last_status
        if (response.url != url or response.request.resource_type != 'document'
                or response.frame != page.main_frame):
            return False
        last_status = response.status
        return last_status == 200

    try:
        with page.expect_response(complete, timeout=timeout) as document:
            page.goto(url, wait_until="commit", timeout=timeout)
        response = document.value
        return complete_html(response.body(), response.headers)
    except BrowserTimeout as error:
        if last_status is None:
            detail = "No document response arrived for the reviewed URL."
        elif 300 <= last_status < 400:
            detail = f"HTTP {last_status} redirect at the reviewed URL."
        elif last_status == 200:
            detail = "HTTP 200 arrived but the document did not finish loading."
        else:
            detail = f"Last document response at the reviewed URL was HTTP {last_status}."
        raise RuntimeError(f"Transport Canada notice check timed out. {detail} "
                           "Review the source manually. The previous check date is unchanged.") from error


def verify(path, download):
    data = json.loads(path.read_text(encoding="utf8"))
    rows = data["records"]
    if (not rows or len(rows) != data["notices"] or len({r["source"] for r in rows}) != len(rows)
            or data["models"] != len({m for row in rows for m in row["models"]})):
        raise ValueError("Incomplete or duplicated child-seat review")
    for number, row in enumerate(rows, 1):
        url = row["source"]
        if not url.startswith(PREFIX) or not re.fullmatch(r"(?:[a-z0-9-]+/)*[a-z0-9-]+", url[len(PREFIX):]):
            raise ValueError("Expected a Transport Canada notice")
        print(f"Checking notice {number} of {len(rows)} at {url}", flush=True)
        body = download(url)
        if len(body) > LIMIT or digest_notice(body.decode("utf8")) != row["source_sha256"]:
            raise ValueError("Review the changed official notice before updating its scope: " + url)
    data["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
        fp.write("\n")
    Path(fp.name).replace(path)
    print("Verified", len(rows), "reviewed federal notices")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--browser", action="store_true", help="Open a visible browser for a local review")
    mode.add_argument("--chrome", help="Use the runner's installed Chrome for the weekly check")
    args = parser.parse_args()
    if not (args.browser or args.chrome):
        return verify(PATH, direct)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as client:
        browser = client.chromium.launch(headless=not args.browser, executable_path=args.chrome)
        try:
            page = browser.new_page(service_workers="block")
            verify(PATH, lambda url: browser_document(page, url, 120000 if args.browser else 45000))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
