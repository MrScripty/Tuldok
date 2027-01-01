"""Commit one rule per model from previously saved validation cases."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys


def choose(rows):
    cases = {f'p{n}-{i}' for n in range(720401, 720405) for i in range(512)}
    totals = {}
    for rule in ('reverse', 'near'):
        scores = [r for r in rows if r['metric'] == rule+'_full']
        if (len(scores) != len(cases) or {r['case'] for r in scores} != cases
                or not all(math.isfinite(r['value']) for r in scores)):
            raise ValueError('Use the four original complete calibration panels.')
        totals[rule] = math.fsum(r['value'] for r in scores)
    return 'reverse' if totals['reverse'] < totals['near'] else 'near'


def calibrate(root, scores, pin):
    from tuldok_project import v1

    report = v1.compare_saved_seed_metrics(
        root/'project', scores, 'gate', ['near_full', 'reverse_full'], arms=['signal', 'clock'],
        paired_change='within-arm', metric_pairs=[('near_full', 'reverse_full')],
        expect_inventory=pin, reading_limit=1000000)
    choices = {}
    products = {r['run_id']: r for r in report['verified_inputs']['products']}
    for run, fit in report['fit_inputs']['by_evaluation'].items():
        subject = products[run]['subject']
        rows = json.loads((scores/run/'results.json').read_bytes())['values']
        model = scores/fit['run_id']/'model.safetensors'
        choices[subject] = dict(rule=choose(rows), weights=sha256(model.read_bytes()).hexdigest(),
                                evaluation=run, fit=fit['run_id'])
    seeds = [f'timing-clock-{s}' for s in range(301, 325)]
    selected = [s for s in seeds if choices[s]['rule'] == 'reverse']
    winners = [s for s, x in zip(seeds, report['paired_changes'][0]['by_seed'], strict=True) if x > 0]
    if len(selected) != 8 or winners != selected or len(choices) != 24:
        raise ValueError('Calibration disagrees with the original paired comparison.')
    v1.verify_saved_benchmark_inputs(scores, 'gate', expect=pin)
    return dict(inventory=pin, choices=choices)


def add(root, scores, pin):
    code = root/'code'
    folder = root/'project/benchmarks'
    raw = (folder/'gate.json').read_bytes()
    if (sha256(raw).hexdigest() != 'c8e3a88453c54a3170f4960107983729726115d4404c9db71c18cb619cb9d330'
            or sha256((code/'gate_eval.py').read_bytes()).hexdigest() !=
            '8268b150974ffca7b3a11cb2ba1b5ab2f243bb55bfbf5a0e911baf118e133b55'):
        raise ValueError('Use a clean Steering gate recovery.')
    frozen = calibrate(root, scores, pin)
    doc = json.loads(raw)
    doc['title'] = 'Can past trips predict which rule suits each controller?'
    doc['metrics'] = [dict(id=key, title=title+' · cost', better='lower') for key, title in (
        ('short', 'Two steps'), ('deep', 'Four steps'), ('reverse', 'Reversal or tie'),
        ('near', 'Small gap'), ('chosen', 'Chosen on earlier starts'))]
    doc['run']['command'][1] = 'choice_eval.py'
    doc['run']['sources'].extend(['choice_eval.py', 'choices.json'])
    with (code/'choice_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('choice_eval.py').read_bytes())
    with (code/'choices.json').open('x') as target:
        print(json.dumps(frozen, sort_keys=True, indent=2), file=target)
    with (folder/'choice.json').open('x') as target:
        print(json.dumps(doc, indent=2), file=target)


if __name__ == '__main__':
    add(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
