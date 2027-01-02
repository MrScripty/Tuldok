"""Replay one selected cancellation with the trusted Steering cohort code on PYTHONPATH."""
import json
from pathlib import Path
import sys
from types import FunctionType

import numpy as np
from safetensors import safe_open
import torch

import cohort_eval as cohort
from tuldok_project import v1


def selection(workspace, scores, pin):
    report = v1.compare_saved_seed_metrics(
        workspace/'project', scores, 'cohort', ['group_blocks', 'group_deal'],
        arms=['signal', 'clock'], paired_change='within-arm', verify_inputs=True,
        expect_inventory=pin, follow=True, limit=5)
    detail = report['paired_change']['ranking']['hidden_case_detail']
    assert detail['case'] == 'p720304-482' and detail['mean'] == 0
    chosen = {}
    for run, delta in zip(report['runs'], detail['by_seed'], strict=True):
        if delta:
            evaluation = run['arms']['clock']['run_id']
            chosen[run['seed']] = (evaluation, report['fit_inputs']['by_evaluation'][evaluation]['run_id'])
    assert set(chosen) == {303, 311}
    return chosen


def replay(net, data, layout, other, ids):
    index = ids.tolist().index(482)
    states = torch.from_numpy(data['720304_states'])[ids]
    before = cohort.group(net, states, 'group', 720304)
    for name, values in before.items():
        np.testing.assert_array_equal(values.numpy(), data[f'720304_group_{layout}_{name}'][ids.numpy()])
    assert before['offer'][index] == 6
    requesting = (before['offer'] == 6).nonzero().flatten()
    position = requesting.tolist().index(index)
    changes = []

    def toggle(gap, rule, draw):
        ordinary = cohort.allocate(gap, rule, draw)
        if draw != 7203046:
            return ordinary
        assert torch.equal(gap, before['gap'][requesting])
        changes.append(len(gap))
        if len(ordinary):
            return ordinary[ordinary != position]
        return torch.tensor([position])

    drive = FunctionType(cohort.group.__code__, dict(cohort.group.__globals__, allocate=toggle))
    after = drive(net, states, 'group', 720304)
    assert changes == [len(requesting)]
    for name in ('extended', 'actions', 'cost'):
        assert torch.equal((before[name] != after[name]).reshape(128, -1).any(1), ids == 482)
        np.testing.assert_array_equal(after[name][index].numpy(), data[f'720304_group_{other}_{name}'][482])
    return dict(layout=layout, requests=changes[0], extended=bool(before['extended'][index]),
                before=before['actions'][index].tolist(), after=after['actions'][index].tolist(),
                cost=float(before['cost'][index]), changed_cost=float(after['cost'][index]))


@torch.inference_mode()
def study(workspace, folder, copy):
    scores = folder/(copy+'-scores')
    pin, = [value for value, name in (line.split() for line in (folder/'input-pins.sha256').read_text().splitlines())
            if name == copy+'-scores/products.json']
    for seed, (evaluation, fit) in selection(workspace, scores, pin).items():
        with safe_open(scores/fit/'model.safetensors', framework='pt', device='cpu') as file:
            cfg = json.loads(file.metadata()['settings'])
            assert cfg['seed'] == seed
            cohort.seed(seed)
            net = cohort.planner.timing.model(cfg, None)
            net.load_state_dict({k: file.get_tensor(k) for k in file.keys()})
        net.eval()
        with np.load(scores/evaluation/'episodes.npz', allow_pickle=False) as data:
            for layout, other, ids in [('blocks', 'deal', torch.arange(384, 512)),
                                       ('deal', 'blocks', torch.arange(2, 512, 4))]:
                print(json.dumps(dict(copy=copy, seed=seed, **replay(net, data, layout, other, ids))))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for the replay.')
    workspace, archive = map(Path, sys.argv[1:])
    for copy in ('study', 'replay'):
        study(workspace, archive, copy)
