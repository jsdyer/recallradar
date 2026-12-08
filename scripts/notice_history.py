"""Compare only fields present in the official portal export. Never infer withdrawals."""

import gzip, json, re
from pathlib import Path

FIELDS = ("title", "product", "issue", "category", "archived")


def compare(state, snapshot):
    now = snapshot["retrievedAt"]
    if not now:
        raise ValueError("History needs a verified capture time")
    if state.get("last", "") > now:
        raise ValueError("Out-of-order snapshot")
    seen = state.setdefault("seen", {})
    changes = state.setdefault("changes", [])
    actual = [
        r
        for r in snapshot["rows"]
        if r.get("url", "").startswith("https://recalls-rappels.canada.ca/")
    ]
    if len(actual) < state.get("size", 0) * 0.85:
        raise ValueError("Review unusually small portal export")
    for r in actual:
        item = {k: r[k] for k in FIELDS}
        prev = seen.get(r["id"])
        if prev and item != prev["fields"]:
            changed = {
                k: [prev["fields"][k], item[k]]
                for k in FIELDS
                if prev["fields"][k] != item[k]
            }
            changes.append(
                dict(
                    id=r["id"],
                    title=r["title"],
                    url=r["url"],
                    before=prev["at"],
                    after=now,
                    fields=changed,
                )
            )
        seen[r["id"]] = dict(at=now, fields=item)
    state.setdefault("first", now)
    state.update(last=now, size=len(actual))
    # Keep the matching phrase narrow. "Expanded polystyrene" is a material.
    wording = re.compile(
        r"\b(?:expand(?:ed|s|ing)|expansion of)\b.{0,42}\b(?:recall|alert|warning|advisory)\b|\b(?:recall|alert|warning|advisory)\b.{0,40}\bexpand(?:ed|s|ing)\b",
        re.I,
    )
    return dict(
        first=state["first"],
        last=now,
        changes=changes[::-1],
        mentions=[
            {k: r[k] for k in ("id", "title", "url", "updated", "archived")}
            for r in actual
            if wording.search(r["title"])
        ],
    )


def publish(root, stage, snapshot, retain):
    p = root / "history" / "portal.json.gz"
    state = json.loads(gzip.decompress(p.read_bytes())) if p.exists() else {}

    def encode(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()

    if snapshot.get("retrievedAt"):
        result = compare(state, snapshot)
        if retain:
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(gzip.compress(encode(state), mtime=0))
    elif retain:
        raise ValueError("Use the official online collection to retain history")
    else:
        result = dict(first=None, last=None, changes=[], mentions=[])
    (stage / "changes" / "records.json").write_bytes(encode(result))
