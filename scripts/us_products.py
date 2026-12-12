"""Collect CPSC recall notices and aggregate SaferProducts reports separately."""
import base64
import os
import re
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


def schema(key):
    doc = ET.fromstring(fetch(REPORTS + "$metadata", key, accept="application/xml"))
    for entity in doc.findall(".//{*}EntityType"):
        names = [p.get("Name", "") for p in entity.findall("{*}Property") + entity.findall("{*}NavigationProperty")]
        print("Public API schema", entity.get("Name")[:70], " ".join(n for n in names if re.fullmatch(r"\w{1,80}", n)))
    print("Public collections", " ".join(e.get("Name") for e in doc.findall(".//{*}EntitySet")))


if __name__ == "__main__":
    key = os.getenv("SAFERPRODUCTS_APP_KEY", "").strip()
    if key:
        try:
            schema(key)
        except Unavailable as exc:
            print(f"::warning::SaferProducts schema unavailable ({exc})")
        except Exception as exc:
            print(f"::warning::SaferProducts schema unavailable ({type(exc).__name__})")
    else:
        print("::warning::Missing SAFERPRODUCTS_APP_KEY")
