"""Download the market-data snapshots that are not redistributed here.

Yahoo Finance ETF histories and Moody's corporate yields (via FRED) carry
provider terms that do not allow redistribution, so they are fetched at run
time and checked against data/manifest.json. Treasury curves and the H.10
EURUSD series are public domain and are committed.

Yahoo responses embed live quote metadata, so their bytes change on every
download. They are checked instead by date count, first/last timestamp and
the sum of adjusted closes (relative tolerance 1e-5). Other files are checked
by SHA-256. Providers can revise history; any difference is reported, and
reruns may then differ slightly from the committed outputs.

`python fetch_data.py --allow-missing` keeps going when a download still fails
after its retries, and lists the missing files. CI uses it because FRED often
times out from GitHub-hosted runners; the full pipeline still needs every file.
"""
import hashlib, json, sys, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'


def download(url, path, attempts=5):
    for i in range(attempts):
        try:
            r = requests.get(url, timeout=60, headers={'User-Agent': 'counterparty-market-risk-validation/1.0 (research reproduction)'})
            r.raise_for_status()
            path.write_bytes(r.content)
            return
        except requests.RequestException as err:
            if i == attempts - 1:
                raise
            print(f'  retrying {path.name} after {type(err).__name__}', flush=True)
            time.sleep(2 * (i + 1))


def matches(row, path):
    if 'series_check' in row:
        r = json.loads(path.read_text())['chart']['result'][0]
        v = [x for x in r['indicators']['adjclose'][0]['adjclose'] if x is not None]
        c = row['series_check']
        return (len(r['timestamp']) == c['rows'] and r['timestamp'][0] == c['first_timestamp']
                and r['timestamp'][-1] == c['last_timestamp']
                and abs(sum(v) - c['adjclose_sum']) <= 1e-5 * abs(c['adjclose_sum']))
    return hashlib.sha256(path.read_bytes()).hexdigest() == row['sha256']


def main(allow_missing=False):
    RAW.mkdir(parents=True, exist_ok=True)
    changed, missing = [], []
    for row in json.loads((ROOT / 'data' / 'manifest.json').read_text()):
        path = RAW / row['file']
        if not path.exists():
            try:
                download(row['url'], path)
            except requests.RequestException as err:
                if not allow_missing:
                    raise
                missing.append(row['file'])
                print(f"{row['file']:20s} NOT DOWNLOADED ({type(err).__name__})", flush=True)
                continue
        ok = matches(row, path)
        if not ok:
            changed.append(row['file'])
        print(f"{row['file']:20s} {'matches snapshot' if ok else 'DIFFERS FROM 2026-11-12 SNAPSHOT'}", flush=True)
    if changed:
        print('Provider data changed since the snapshot; reruns may not match the committed outputs exactly.', file=sys.stderr)
    if missing:
        print('Missing after retries: ' + ', '.join(missing) + '. Steps that read these files will not run.', file=sys.stderr)


if __name__ == '__main__':
    main(allow_missing='--allow-missing' in sys.argv[1:])
