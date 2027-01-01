"""Freeze the decisions of both veto networks along each saved history."""
import json
from pathlib import Path
import sys

from safetensors.torch import load_file
import torch

from tuldok_project import v1


ARMS = {'c': 'constant', 'k': 'clock'}
PARENT = '2b35b2ba9182e7a1c0202f0cd3e1e79fa2d010c0'


def first_veto(actions, coast):
    if actions.shape != coast.shape or actions.ndim != 2 or coast.dtype != torch.bool:
        raise ValueError('Expected one coast decision per action.')
    eligible = (actions != 0) & coast
    return torch.where(eligible.any(1), eligible.int().argmax(1), actions.shape[1])


@torch.inference_mode()
def decisions_on_path(net, actions):
    from coasting_eval import decisions, panel
    from control import transition

    planned = torch.tensor(actions, dtype=torch.long)
    if planned.shape != (512, 10) or (planned.abs() > 1).any():
        raise ValueError('Expected 512 ten-command histories.')
    planned = torch.cat([planned, -planned])
    x, v = panel(717195).unbind(1)
    coast = []
    for action in planned.T:
        wait, _ = decisions(net, x, v, -10/19)
        coast.append(wait)
        x, v, _ = transition(x, v, action)
    first = first_veto(planned, torch.stack(coast, 1))
    if not torch.equal(first[:512], first[512:]):
        raise ValueError('Mirrored vetoes disagree.')
    return first[:512].tolist()


def compile_vetoes(outputs, histories):
    from timing import model
    from safetensors import safe_open

    verified = v1.verify_saved_benchmark_inputs(outputs, 'swap')
    rows = [r for r in verified['products'] if r['run_id'] in verified['roots']]
    names = {f'timing-{a}-{s}' for a in ARMS.values() for s in range(201, 233)}
    if (len(rows) != 64 or {r['subject'] for r in rows} != names or set(histories) != names
            or {r['commit'] for r in rows} != {PARENT}):
        raise ValueError('Use the original complete swap panel.')
    result = {}
    for row in rows:
        fit = row['inputs']['{recipe}']['run_id']
        path = outputs/fit/'model.safetensors'
        with safe_open(path, framework='pt', device='cpu') as f:
            cfg = json.loads(f.metadata()['settings'])
        if row['subject'] != f"timing-{cfg['signal']}-{cfg['seed']}":
            raise ValueError('Unexpected policy.')
        net = model(cfg, None)
        net.load_state_dict(load_file(path))
        net.eval()
        result[row['subject']] = {}
        for letter, arm in ARMS.items():
            source = histories[f"timing-{arm}-{cfg['seed']}"]
            first = decisions_on_path(net, source['actions'])
            if arm == cfg['signal'] and first != source['first']:
                raise ValueError('Veto network disagrees with the prior study.')
            result[row['subject']][letter] = first
    return dict(commit=PARENT, panel=result)


def add(root, outputs):
    torch.set_num_threads(1)
    code = root/'code'
    sys.path.insert(0, str(code.resolve()))
    histories = json.loads((code/'scenarios.json').read_bytes())['panel']
    doc = compile_vetoes(outputs, histories)
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'swap.json').read_bytes())
    names = [row['name'] for row in spec['subjects']]
    if len(names) != 64 or set(names) != set(histories) or spec['cases']['count'] != 512:
        raise ValueError('Use the completed swap project.')
    spec.update(title='Does the veto transfer to another steering policy?',
                metrics=[dict(id=f'{h}{g}_{a}', title=f'{history} history, {gate} veto, {a}', better='lower')
                         for h, history in ARMS.items() for g, gate in ARMS.items() for a in ('deliver', 'omit')])
    spec['run']['command'][1] = 'veto_eval.py'
    spec['run']['sources'].extend(['veto_eval.py', 'vetoes.json'])
    with (code/'veto_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('veto_eval.py').read_bytes())
    with (code/'vetoes.json').open('x') as target:
        print(json.dumps(doc, sort_keys=True, separators=(',', ':')), file=target)
    with (benchmarks/'veto.json').open('x') as target:
        print(json.dumps(spec, indent=2), file=target)


if __name__ == '__main__':
    add(*map(Path, sys.argv[1:]))
