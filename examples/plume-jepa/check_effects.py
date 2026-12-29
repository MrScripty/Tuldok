"""Recompute the W49 decision offline from the eight evaluations cited by a delivery."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from statistics import fmean

from tuldok_project import v1


SEEDS = (227, 233)
FAMILIES = tuple(f'scene-{i}' for i in range(8000000, 8000064))
FUTURES = ('continue', 'turn')


def score(rows):
    """Use both density forecasts for every sharp plume family, independent of row order."""
    observed = {}
    for row in rows:
        if row['metric'] != 'sharp' or row['group']['method'] != 'density':
            continue
        key = row['case'], row['group']['future']
        value = row['value']
        if key in observed or type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f'Duplicate or invalid error for {key}')
        observed[key] = value
    if observed.keys() != set(product(FAMILIES, FUTURES)):
        raise ValueError('Expected exactly both futures in each of the 64 recorded families')
    return fmean(fmean(observed[family, future] for future in FUTURES) for family in FAMILIES)


def decision(scores):
    if scores.keys() != set(product(SEEDS, repeat=3)):
        raise ValueError('Expected all eight backbone, head and sampling stream combinations')
    switches = {}
    for name, axis in [('backbone', 0), ('head', 1)]:
        changes = []
        for stream, other in product(SEEDS, repeat=2):
            def error(seed):
                return scores[(seed, other, stream) if axis == 0 else (other, seed, stream)]
            changes.append(dict(stream=stream, fixed=other, points=100 * (error(227) - error(233))))
        switches[name] = dict(changes=changes, passed=all(change['points'] > 5.4 for change in changes))
    return switches


def check(folder, outputs):
    record = v1.read_decision(folder, protocol='protocol.md')
    study, protocol = record['study'], record['protocol']
    if any(row['state'] != 'same' for row in protocol['history'].values()):
        raise ValueError('Review the protocol changes before applying this decision rule')
    pins = json.loads(v1.read_committed_note(folder, 'effects.json', revision=record['commit']))
    if (pins['study'], pins['protocol']) != (study['checksum'], protocol['sha256']):
        raise ValueError('Study or protocol changed since the result files were selected')
    citations = study['cited_runs']
    subjects = {f'direct-b{b}-h{h}-w{w}': (b, h, w) for b, h, w in product(SEEDS, repeat=3)}
    if set(citations) != {'benchmarks/test#'+name for name in subjects}:
        raise ValueError('Unexpected evaluation selection')
    evidence = v1.verify_saved_files(outputs, [(row['run'], 'results.json') for row in citations.values()])
    scores = {}
    for item in evidence['products']:
        subject, run = item['subject'], item['run_id']
        cited = citations['benchmarks/test#'+subject]
        if item['reference'] != 'benchmarks/test' or (run, item['commit']) != (cited['run'], cited['commit']):
            raise ValueError('Evaluation does not belong to the cited run')
        raw = (outputs/run/'results.json').read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != item['files']['results.json'] or digest != pins['results'][run]:
            raise ValueError('Results differ from the delivery')
        doc = json.loads(raw)
        if doc['benchmark'] != 'test' or doc['subject'] != subject:
            raise ValueError('Unexpected benchmark or subject')
        scores[subjects[subject]] = score(doc['values'])
    return dict(study=study['checksum'], protocol=protocol['sha256'], switches=decision(scores))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--project', type=Path, default=Path('project'))
    args = parser.parse_args()
    print(json.dumps(check(args.project, args.outputs), indent=2, allow_nan=False))
