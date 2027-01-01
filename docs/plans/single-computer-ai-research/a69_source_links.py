"""Describe the sources checked by the F11 swap verifier. Send the JSON to map-results."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def declare(report, scenarios, inventory):
    subjects = json.loads(report.read_bytes())['records']
    expected = {f'timing-{a}-{s}' for a in ('constant', 'clock') for s in range(201, 233)}
    if subjects.keys() != expected:
        raise ValueError('Use a complete F11 verification report.')
    products = json.loads(inventory.read_bytes())
    roots = {r['subject']: r['run_id'] for r in products['products'] if r['reference'] == 'benchmarks/swap'}
    if roots != {key: row['evaluation'] for key, row in subjects.items()}:
        raise ValueError('Choose the F11 inventory for this verification report.')
    runs = {}
    for seed in range(201, 233):
        pair = [subjects[f'timing-{arm}-{seed}'] for arm in ('constant', 'clock')]
        for row in pair:
            runs[row['evaluation']] = [r['parent'] for r in pair]
    if len(runs) != 64 or len(set().union(*runs.values())) != 64:
        raise ValueError('Expected 64 distinct evaluations per benchmark.')
    return dict(format='tuldok_source_links_v1', project=products['project_id'], file='scenarios.json',
                sha256=sha256(scenarios.read_bytes()).hexdigest(), runs=runs)


if __name__ == '__main__':
    print(json.dumps(declare(*map(Path, sys.argv[1:])), indent=2))
