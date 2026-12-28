"""Explicit network step. Download the publisher archives into a local cache and verify each digest."""
from pathlib import Path
import sys
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from data import FILES, URL, verified  # noqa: E402


def fetch(directory):
    directory.mkdir(exist_ok=True)
    for name in FILES:
        path = directory / name
        if path.exists():
            with path.open('rb') as f:
                verified(f, name)
        else:
            with urlopen(URL + name, timeout=60) as response:
                blob = verified(response, name)
            with path.open('xb') as output:
                output.write(blob)
        print('Verified', name)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Supply a cache directory.')
    fetch(Path(sys.argv[1]))
