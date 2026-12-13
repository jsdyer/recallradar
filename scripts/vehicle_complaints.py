"""Build monthly public, de-identified vehicle series. Never publish source records."""
import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
import time
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'web/us/data/nhtsa'
FILES = ['https://static.nhtsa.gov/odi/ffdd/cmpl/FLAT_CMPL.zip',
         'https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip']


def model(make, name, year):
    if not b"2011" <= year <= b"2099" or len(year)!=4 or not year.isdigit():
        return None
    def text(v):
        return ' '.join(v.decode('latin1').strip().upper().split())
    make, name = text(make), text(name)
    if not make or not name or len(make)>40 or len(name)>145:
        return None
    return make, name, int(year)


def month(raw, today):
    if len(raw) == 8 and raw.isdigit() and b'20100101' <= raw <= today:
        try:
            return int(date.fromisoformat(raw.decode()).strftime('%Y%m'))
        except ValueError:
            pass
    return 0


def complaint(row, today):
    if len(row)<46 or row[45]!=b'V' or not row[1].isdigit():
        return
    vehicle = model(*row[3:6])
    if not vehicle:
        return
    received = month(row[16],today)
    if not received:
        return
    incident = month(row[7], row[16])
    part = row[11].split(b':',1)[0].decode('latin1').strip().upper() or 'UNSPECIFIED'
    return (*vehicle,int(row[1]),received,incident,part)


def campaign(row, today):
    if len(row)<16 or row[10]!=b'V' or not re.fullmatch(rb'\d\dV\d{6}',row[1]):
        return
    vehicle = model(*row[2:5])
    if not vehicle or not month(row[15],today):
        return
    return (*vehicle,row[1].decode(),date.fromisoformat(row[15].decode()).isoformat(),
            row[6].decode('latin1').strip().upper() or 'UNSPECIFIED')


def records(path, parser, today):
    with path.open('rb', buffering=8*1024*1024) as f, zipfile.ZipFile(f) as z:
        [file] = z.infolist()
        if file.file_size > 3_500_000_000:
            raise ValueError('Unexpected archive size')
        with z.open(file) as src:
            for line in src:
                record = parser(line.rstrip(b'\r\n').split(b'\t'),today)
                if record:
                    yield record


def aggregate(db, cases, campaigns):
    # Drop duplicates within a component. '*' counts a multi-component
    # complaint just once for a given make, model and model year.
    db.executescript("""
        PRAGMA synchronous=OFF;
        PRAGMA journal_mode=OFF;
        PRAGMA cache_size=-65536;
        CREATE TABLE c(make,model,yr,odi,received,incident,part);
        CREATE TABLE r(make,model,yr,number,day,system);
    """)
    db.executemany('INSERT INTO c VALUES(?,?,?,?,?,?,?)',cases)
    db.executemany('INSERT INTO r VALUES(?,?,?,?,?,?)',campaigns)
    db.executescript("""
        CREATE INDEX ix ON c(make,model,yr,odi,part);
        CREATE TEMP TABLE totals AS
          SELECT make,model,yr,received,incident,part FROM c GROUP BY make,model,yr,odi,part
          UNION ALL SELECT make,model,yr,received,incident,'*' FROM c GROUP BY make,model,yr,odi;
        CREATE TABLE counts AS
          SELECT make,model,yr,part,received AS period,count(*) AS filed,0 AS events
            FROM totals GROUP BY make,model,yr,part,received
          UNION ALL SELECT make,model,yr,part,incident,0,count(*)
            FROM totals WHERE incident>0 GROUP BY make,model,yr,part,incident;
    """)
    return db.execute('SELECT count(*) FROM totals WHERE part="*"').fetchone()[0]


def dump(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()


def encode(db, path, total, stamp):
    path.mkdir(exist_ok=True)
    with db:
        db.executescript('CREATE INDEX countkeys ON counts(make);CREATE INDEX rkeys ON r(make);')
    groups = sorted({r[0] for r in db.execute("SELECT make FROM counts UNION SELECT make FROM r")})
    makers = []
    bucket = {}
    for make in groups:
        shard = hashlib.sha256(make.encode()).hexdigest()[:2]
        block = bucket.setdefault(shard,{})
        types = block[make] = {}
        def category(name,y):
            return types.setdefault(name,{}).setdefault(y,{'totals':{},'campaigns':[]})
        for name,y,part,period,a,b in db.execute('SELECT model,yr,part,period,sum(filed),sum(events) FROM counts WHERE make=? GROUP BY model,yr,part,period ORDER BY model,yr,part,period',(make,)):
            category(name,y)['totals'].setdefault(part,[]).append([period,a,b])
        for name,y,number,day,system in db.execute('SELECT model,yr,number,day,group_concat(DISTINCT system) FROM r WHERE make=? GROUP BY model,yr,number,day ORDER BY day DESC,number',(make,)):
            category(name,y)['campaigns'].append([number,day,system])
        makers.append([make,shard])
    for shard,block in bucket.items():
        (path / (shard+'.json.gz')).write_bytes(gzip.compress(dump(block),compresslevel=4,mtime=0))
    status={'checked':stamp, 'reports':total, 'campaigns':db.execute('SELECT count(distinct number) FROM r').fetchone()[0],
            'makes':makers, 'files':FILES}
    (path/'index.json').write_bytes(dump(status))
    print(f'Prepared {total:,} reports by model-year and {status["campaigns"]:,} campaigns in {len(makers)} makes.',flush=True)


def build(files,target=TARGET,workspace=None):
    stamp = datetime.now(timezone.utc).date()
    today = stamp.strftime('%Y%m%d').encode()
    with tempfile.TemporaryDirectory(dir=workspace) as w:
        db = sqlite3.connect(Path(w)/'temp.sqlite')
        try:
            total = aggregate(db,records(files[0],complaint,today),records(files[1],campaign,today))
            prior = target / 'index.json'
            if total<100000 or db.execute('SELECT count(*) FROM r').fetchone()[0] < 10000:
                raise ValueError("Short archive")
            if prior.exists() and total < json.loads(prior.read_bytes())['reports']*.94:
                raise ValueError("Complaint count fell unexpectedly")
            stage = Path(w) / 'nhtsa'
            encode(db,stage,total,stamp.isoformat())
            shutil.copytree(stage,target,dirs_exist_ok=True)
        finally:
            db.close()


def refresh():
    today = datetime.now(timezone.utc).date()
    prior = TARGET / 'index.json'
    if prior.exists() and json.loads(prior.read_bytes())['checked'][:7] == today.isoformat()[:7]:
        return
    with tempfile.TemporaryDirectory() as w:
        paths = []
        for url in FILES:
            p = Path(w) / url.split('/')[-1]
            started = time.monotonic()
            print('Downloading NHTSA '+p.name,flush=True)
            with urlopen(Request(url,headers={'User-Agent':'CoolCode Recall Radar (+https://coolcode.ca/recallradar/)'}),timeout=120) as source, p.open('wb') as output:
                while block := source.read(1024*1024):
                    if time.monotonic()-started > 420:
                        raise TimeoutError('Slow NHTSA archive transfer')
                    if output.tell() > 650_000_000:
                        raise ValueError('Unexpected download size')
                    output.write(block)
            paths.append(p)
        build(paths)


if __name__ == '__main__':
    refresh()
