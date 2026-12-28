"""Describe overlap sensitivity on an existing decoder validation panel. Never train or select."""
import argparse
import json
import math
from pathlib import Path

from tuldok_project import builds, contamination, integrity, matrix, plan, study_runs
from tuldok_project.errors import ProjectError


AUDIT = 'datasets/validation-audit'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def average(values):
    return math.fsum(values) / len(values)


def summarize(rows, cases, matches):
    """Each seed contributes one paired mean, irrespective of how many cases match."""
    require(len(rows) >= 2 and cases, 'Need two or more paired seeds and a nonempty panel.')
    for panel in rows.values():
        require(panel.keys() == cases, 'Missing or unexpected validation case.')
        for full, local in panel.values():
            require(all(type(x) in (float, int) and math.isfinite(x) for x in (full, local)),
                    'Missing or nonfinite validation measurement.')

    def subset(selected):
        if not selected:
            return None
        scores = []
        for seed, panel in sorted(rows.items()):
            values = [panel[case] for case in sorted(selected)]
            scores.append(dict(seed=seed, full=average([a for a, b in values]), local=average([b for a, b in values]),
                               difference=average([b - a for a, b in values])))
        return dict(cases=len(selected), by_seed=scores,
                    **{k: average([s[k] for s in scores]) for k in ('full', 'local', 'difference')})

    primary = subset(cases)
    sensitivity = []
    for width, matched in matches.items():
        require(matched <= cases, 'Match outside the scored panel.')
        remaining = subset(cases - matched)
        delta = primary['difference']
        reversal = None if not remaining else delta < 0 < remaining['difference'] or remaining['difference'] < 0 < delta
        sensitivity.append(dict(phrase_words=width, matched_cases=sorted(matched), matched=subset(matched),
                                remaining=remaining, reversal=reversal))
    return dict(primary=primary, sensitivity=sensitivity)


def check_inputs(audit, dataset, fit, score, run):
    expected = {name: dict(run_id=dataset, reference='datasets/python', output=name) for name in ('train', 'validation')}
    require(audit == expected and fit == {'data': expected['train']} and score.get('data') == expected['validation']
            and score.get('{recipe}', {}).get('run_id') == run, 'Audit, training and validation inputs disagree.')


def capture(root):
    """Resolve run identities once. The matrix checks the fit design, seed identities and budget."""
    with builds.opened(root / 'project') as project:
        report = matrix.run(project, json.loads((root / 'design.json').read_bytes()), report=True)
        require(report['complete'] and report['target'] == 'benchmarks/span-validation'
                and report['control'] == 'full' and report['metric'] == 'nll'
                and set(report['comparisons']) == {'local'} and report['comparisons']['local']['unit'] == 'fit',
                'Use the complete paired span validation study.')
        steps = plan.build_plan(project, [AUDIT])['steps']
        require(all(step['kind'] == 'environment' or step['action'] == 'built' for step in steps),
                'Build datasets/validation-audit for the current dataset first.')

        def current(name):
            product, = builds.products(project, name)
            item = builds.inspection_product(project, product['run_id'])
            require(item['current'] and item['commit'] and not item['scratch'] and not item['adopted'],
                    'Use a committed managed dataset.')
            return item

        audit, data = current(AUDIT), current('datasets/python')
        inputs = builds.run_details(project, audit['id'])['inputs']
        pairs = []
        for seed in report['seeds']:
            pair = []
            for arm in ('full', 'local'):
                name = f'span-{arm}-s{seed}'
                run = report['fits'][name]['run']
                score = report['runs'][name]
                check_inputs(inputs, data['id'], builds.run_details(project, run)['inputs'],
                             builds.run_details(project, score)['inputs'], run)
                pair.append(score)
            pairs.append(pair)
        study = study_runs.read(project, 'nll', pairs)
    return report, study, audit, data


def audit_cases(raw):
    cases = {}
    for line in raw.splitlines():
        record = json.loads(line)
        if record['split'] == 'validation':
            case = record['meta']['case']
            require(record['id'] not in cases and record['id'] == case.replace('/', '.').replace('@', '.')
                    and record['meta']['source'] == case.rpartition('@')[0], 'Invalid validation identity.')
            cases[record['id']] = case
        else:
            require(record['split'] == 'train', 'Unexpected audit split.')
    require(len(cases) == len(set(cases.values())) == 32, 'Expected 32 different validation windows.')
    return cases


def analyze(root):
    report, study, audit, data = capture(root)
    integrity.verified_files(data['directory'], data['content_sha256'], (), limit=0)
    manifest = integrity.verified_files(audit['directory'], audit['content_sha256'], ['records.jsonl'], limit=32 << 20)
    cases = audit_cases(manifest['records.jsonl'])
    matches = {}
    for width in (5, 3):
        check = contamination.compare(audit, audit, train_split='train', benchmark_split='validation',
                                      group_by=['meta.source'], phrase_words=width, limit=len(cases))
        require(not check['truncated'] and check['benchmark']['with_phrase'] == len(cases)
                and check['training']['with_phrase'] == check['training']['selected'],
                'Incomplete phrase coverage. Review the audit before comparing subsets.')
        require(check['matched'] == check['by_reason'].get('phrase', 0),
                'Review non-phrase overlap separately before interpreting this comparison.')
        matches[width] = {cases[row['benchmark']] for row in check['examples']}
    rows = {}
    for seed, (a, b) in zip(report['seeds'], study.pairs, strict=True):
        require(a.rows.keys() == b.rows.keys() == {(case, ()) for case in cases.values()},
                'Scores do not cover the exact ungrouped audit panel.')
        rows[seed] = {case: (a.rows[case, ()][0], b.rows[case, ()][0]) for case in cases.values()}
    result = summarize(rows, set(cases.values()), matches)
    estimate = report['comparisons']['local']['estimate']
    for key, name in [('baseline', 'full'), ('candidate', 'local'), ('difference', 'difference')]:
        require(math.isclose(estimate[key], result['primary'][name], rel_tol=0, abs_tol=1e-12),
                'Primary panel differs from the matrix estimate.')
    return dict(format='decoder_validation_sensitivity_v1', matrix=report['matrix'], audit_run=audit['id'],
                audit_sha256=audit['content_sha256'], data_run=data['id'], data_sha256=data['content_sha256'],
                evaluations=report['runs'], fits={k: v['run'] for k, v in report['fits'].items()},
                contrast='local_minus_full_nll', units='nats per byte', independence='unknown',
                interpretation='Descriptive subsets of the same validation cases and fits. Keep the primary panel.',
                **result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(args.root), indent=2, sort_keys=True, allow_nan=False))
    except (KeyError, ValueError, OSError, ProjectError) as error:
        parser.error(str(error))
