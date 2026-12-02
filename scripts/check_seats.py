"""Advance the independent seat review timestamp only for unchanged official notice text."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib
from html import unescape
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.request import Request,urlopen

PATH=Path(__file__).resolve().parents[1]/"web/car-seats/notices.json"


def digest_notice(markup):
    main=re.search(r'<main\b[^>]*>(.*?)</main>',markup,re.I|re.S)
    if not main:raise ValueError("Review changed federal notice layout")
    text=" ".join(unescape(re.sub("<[^>]+>"," ",main[1])).split())
    return hashlib.sha256(text.encode()).hexdigest()


def check(row):
    if not row["source"].startswith("https://tc.canada.ca/en/road-transportation/"):
        raise ValueError("Expected a Transport Canada notice")
    req=Request(row["source"],headers={"User-Agent":"CoolCode Recall Radar editorial source verification"})
    with urlopen(req,timeout=45) as r:digest=digest_notice(r.read().decode())
    if digest!=row["source_sha256"]:
        raise ValueError("Review the changed official notice before updating its scope: "+row["source"])


if __name__=="__main__":
    data=json.loads(PATH.read_text())
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(check,data["records"]))
    data["checked_at"]=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    with NamedTemporaryFile(dir=PATH.parent,delete=False,mode="w",encoding="utf8") as fp:
        json.dump(data,fp,indent=2,ensure_ascii=False);fp.write("\n")
    Path(fp.name).replace(PATH)
    print("Verified",len(data["records"]),"reviewed federal notices")
