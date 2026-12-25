"""Derive smaller entry points from the exact editions published by the build."""
import gzip
from hashlib import sha256
import json


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


def write(path, data, limit):
    print(f'{path.name}: {len(data):,} bytes (budget {limit:,})')
    if len(data) > limit:
        # Flag regressions without holding back a new safety notice.
        print(f'::warning::{path.name} exceeds its {limit:,} byte transfer budget.')
    path.write_bytes(data)


def publish_canada(stage, snapshot):
    # Preserve positions, even when old and current notices have identical dates.
    # Keep every transport match so the vehicle filters see the same model list.
    current, archived, months = [], [], set()
    for row in snapshot['rows']:
        if row.get('url') and row.get('updated'):
            months.add(row['updated'][:7])
        if row.get('archived') and not row.get('transport'):
            archived.append(row)
            current.append(None)
        else:
            current.append(row)
    extra = gzip.compress(encode(archived), compresslevel=9, mtime=0)
    archive = dict(count=len(archived), sha256=sha256(extra).hexdigest(), months=sorted(months))
    initial = encode(dict(snapshot, rows=current, archive=archive))
    write(stage / 'current.json.gz', gzip.compress(initial, compresslevel=9, mtime=0), 1_300_000)
    write(stage / 'archived.json.gz', extra, 1_300_000)


def publish_us(directory, snapshot):
    # The first three ten-result pages need the global count and year menu,
    # but searching any field still requires the full local CPSC index.
    rows = snapshot['rows']
    if len(rows) != snapshot['notices']:
        raise ValueError('CPSC listing count mismatch')
    years = sorted({row['date'][:4] for row in rows}, reverse=True)
    recent = dict(snapshot, rows=rows[:30], years=years)
    write(directory / 'recent.json', encode(recent), 100_000)
