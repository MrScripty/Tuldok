"""Recompute aggregates from the published diagnostic, never replay agents."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
REPORT_SHA256 = '807715abc3db3370e80aa81ed902779a6b5509b58120e0f7f21b9fbed0f2bd69'
REPORT_COMMIT = 'd6584249143d2fd1a562c35b0c6c3a5259e809b1'
REPORT_BLOB = '799e47b361b0c71c14cb8632e608e52a2edefe06'
ROUTES = ('Comparison', 'Ordinary files')
FIELDS = ('score', 'requests', 'refused', 'observed_seconds', 'response_bytes')


def observations(text):
    """Read only the public six-row table, retaining its order and pairing."""
    heading = '| Block | Route | Score / 8 | Requests | Refused | Observed seconds | Response bytes |'
    if text.count(heading) != 1:
        raise ValueError('Expected one published attempts table.')
    lines = text.split(heading, 1)[1].splitlines()
    rows = []
    for line in lines[2:]:
        if not line.startswith('|'):
            break
        fields = [field.strip() for field in line.strip('|').split('|')]
        if len(fields) != 7 or fields[1] not in ROUTES:
            raise ValueError('Malformed attempts row.')
        block, route, score, requests, refused, seconds, size = fields
        row = dict(block=int(block), route=route, score=int(score), requests=int(requests),
                   refused=int(refused), observed_seconds=float(seconds),
                   response_bytes=int(size.replace(',', '')))
        if (row['block'] not in (1, 2, 3) or not 0 <= row['score'] <= 8
                or not 0 <= row['refused'] <= row['requests'] <= 45
                or not 0 <= row['observed_seconds'] <= 300
                or row['response_bytes'] < 0):
            raise ValueError('Attempts row exceeds the published diagnostic bounds.')
        rows.append(row)
    if len(rows) != 6 or {(r['block'], r['route']) for r in rows} != {
            (block, route) for block in (1, 2, 3) for route in ROUTES}:
        raise ValueError('Require both routes once in all three blocks, including failures.')
    return rows


def aggregate(report, provenance):
    """Only reconstruct published-row arithmetic; raw grading is unavailable."""
    raw = report.read_bytes()
    if (hashlib.sha256(raw).hexdigest() != REPORT_SHA256
            or provenance['report_sha256'] != REPORT_SHA256
            or provenance['commit'] != REPORT_COMMIT or provenance['report_blob'] != REPORT_BLOB
            or provenance['repository'] != 'MrScripty/Tuldok'
            or provenance['report_path'] != 'docs/plans/saved-evidence/reports/2026-12-19-reading-trial.md'):
        raise ValueError('Published report bytes changed; do not silently rebase this observation.')
    rows = observations(raw.decode('utf-8'))
    routes = {}
    for route in ROUTES:
        selected = [row for row in rows if row['route'] == route]
        passing = sum(row['score'] >= 7 for row in selected)
        # Report states no fatal error was established for any submitted answer.
        routes[route] = {
            'attempts': len(selected), 'passes': passing,
            'totals': {key: sum(row[key] for row in selected) for key in FIELDS},
            'medians': {key: statistics.median(row[key] for row in selected) for key in FIELDS},
            'ranges': {key: [min(row[key] for row in selected), max(row[key] for row in selected)]
                       for key in FIELDS},
            'failure_charged_seconds': {
                'total': sum(300 if row['score'] < 7 else row['observed_seconds'] for row in selected),
                'median': statistics.median(300 if row['score'] < 7 else row['observed_seconds']
                                            for row in selected)},
            'passing_only_seconds_median': statistics.median(
                [row['observed_seconds'] for row in selected if row['score'] >= 7]) if passing else None}
    paired = []
    for block in (1, 2, 3):
        a = next(r for r in rows if r['block'] == block and r['route'] == ROUTES[0])
        b = next(r for r in rows if r['block'] == block and r['route'] == ROUTES[1])
        paired.append({'block': block, 'comparison_minus_ordinary': {key: a[key] - b[key] for key in
                        ('score', 'requests', 'refused', 'response_bytes')}})
    return {
        'source': provenance, 'rows': rows, 'routes': routes, 'paired_differences': paired,
        'comparison_to_ordinary_median_response_bytes_ratio':
            routes[ROUTES[0]]['medians']['response_bytes'] / routes[ROUTES[1]]['medians']['response_bytes'],
        'status': 'negative-engineering-diagnostic',
        'interpretation': {
            'advantage_demonstrated': False,
            'basis': 'Both routes have zero qualifying attempts. This is published-row arithmetic only.',
            'not_verified': ['private log custody', 'independent regrading', 'agent behavior replay',
                             'active effort', 'tokens', 'causal effect', 'scientific validity',
                             'general productivity', 'human preference'],
            'next_test': 'Do not rerun this cohort. Predeclare a new matched task testing whether a concise '
                         'evidence path replaces raw reads while retaining scientific-quality criteria.'}}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='write a new aggregate file; never overwrite')
    parser.add_argument('--output-dir', type=Path, help='existing managed output directory; creates aggregate.json')
    parser.add_argument('--check', type=Path, help='recompute and compare an existing aggregate byte-for-byte')
    args = parser.parse_args()
    if sum(bool(value) for value in (args.output, args.output_dir, args.check)) > 1:
        parser.error('Choose --output, --output-dir or --check.')
    try:
        payload = encoded(aggregate(HERE / 'published-report.md',
                                    json.loads((HERE / 'provenance.json').read_text(encoding='utf-8'))))
        if args.check:
            if args.check.read_bytes() != payload:
                raise ValueError('Aggregate differs from the pinned published rows.')
            print('Published-row aggregate matched; private logs and grading remain unchecked.')
        elif args.output or args.output_dir:
            destination = args.output or args.output_dir / 'aggregate.json'
            with destination.open('xb') as stream:
                stream.write(payload)
        else:
            import sys
            sys.stdout.buffer.write(payload)
    except (ValueError, OSError, UnicodeError, KeyError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
