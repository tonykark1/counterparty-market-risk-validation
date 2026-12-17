"""Clone the five upstream libraries at the exact commits this study used.

Two of them (market-risk-engine, counterparty-exposure-engine) publish no
licence, so their code is fetched from the authors' repositories rather than
redistributed here. Requires git on PATH.
"""
import json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / 'vendor'
OWNERS = {
    'market-risk-engine': 'US30',
    'counterparty-exposure-engine': 'siddhantsingh-1',
    'baselkit': 'ankitjha67',
    'xva-calculator': 'L-A-Furjes',
    'frtb-ima-risk-monitor': 'marksguo',
}


def git(*args, cwd=None):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def main():
    VENDOR.mkdir(exist_ok=True)
    for item in json.loads((ROOT / 'upstream_manifest.json').read_text()):
        name, commit = item['repository'], item['commit']
        dest = VENDOR / name
        if not dest.exists():
            git('clone', '--quiet', f'https://github.com/{OWNERS[name]}/{name}.git', str(dest))
        # An upstream history rewrite can leave the pinned commit off every branch.
        # GitHub still serves it by hash, so fetch it directly before checking out.
        git('fetch', '--quiet', 'origin', commit, cwd=dest)
        git('-c', 'advice.detachedHead=false', 'checkout', '--quiet', commit, cwd=dest)
        head = git('rev-parse', 'HEAD', cwd=dest)
        if head != commit:
            raise SystemExit(f'{name}: expected {commit}, got {head}')
        print(f'{name} @ {commit[:12]}')


if __name__ == '__main__':
    main()
