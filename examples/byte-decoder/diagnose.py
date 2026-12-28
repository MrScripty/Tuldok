"""Inspect two trusted CPU decoder checkpoints and replay the exact next update offline."""
import argparse
from contextlib import ExitStack
import hashlib
from importlib import metadata
import json
import math
from pathlib import Path
import resource
from statistics import median
import sys
import tempfile
import time

import numpy as np
from safetensors import safe_open
import torch
from torch.nn import functional as F

from tuldok_log import checkpoints, probes
from tuldok_project import builds, integrity, v1

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from model import generate, layout  # noqa: E402
from train import Fit  # noqa: E402


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_products(products):
    for product in products:
        if (not product['current'] or product['scratch'] or product['adopted'] or not product['commit']
                or not product['content_sha256']
                or integrity.tree_digest(product['directory']) != product['content_sha256']):
            raise ValueError(f"Expected an intact committed product for {product['id']}.")


def select(root, seed):
    """Pin the study's actual producers. Never import modules from the supplied project."""
    folder = root / 'project'
    report = v1.matrix(folder, read(root / 'design.json'), report=True)
    require(report['complete'] and report['metric'] == 'nll' and report['control'] == 'full'
            and report['target'] == 'benchmarks/span-validation' and seed in report['seeds'],
            'Build the paired decoder validation study for the requested seed first.')
    arms, products = {}, {}
    with builds.opened(folder) as project:
        for arm in ('full', 'local'):
            name = f'span-{arm}-s{seed}'
            require(name in report['fits'] and name in report['runs'], 'Missing paired subject.')
            run = report['fits'][name]['run']
            row = builds.run_details(project, run)
            data = row['inputs']['data']['run_id']
            benchmark = report['runs'][name]
            scored = builds.run_details(project, benchmark)
            require(row['inputs']['data']['output'] == 'train' and scored['inputs']['data']['output'] == 'validation'
                    and scored['inputs']['data']['run_id'] == data and scored['inputs']['{recipe}']['run_id'] == run,
                    'Validation inputs differ from the selected pair.')
            for key in (data, run, benchmark):
                if key not in products:
                    products[key] = builds.inspection_product(project, key)
            arms[arm] = dict(run=run, validation=benchmark, data=data, settings=json.loads(row['settings']))
    full, local = arms['full'], arms['local']
    cfg = full['settings']
    require(full['data'] == local['data'] and full['run'] != local['run'] and cfg['seed'] == seed
            and cfg['device'] == 'cpu' and cfg['threads'] == 1 and cfg['window'] == 0
            and local['settings'] == dict(cfg, window=cfg['context'] // 4)
            and cfg['context'] == 128 and cfg['batch'] == 2
            and (cfg['layers'], cfg['width'], cfg['heads'], cfg['save_every'], cfg['steps'], cfg['precision'])
            in ((3, 96, 3, 8, 14, 'bf16'), (16, 512, 8, 24, 46, 'fp32')),
            'Use two matching full and local CPU decoder fits.')
    check_products(products.values())
    return report['matrix'], arms, products


def restore(arm, directory, data, temporary):
    item = checkpoints.inspect_checkpoint(directory, arm['settings']['save_every'])
    require(item.run_id == arm['run'] and item.identity == arm['checkpoint'], 'Wrong checkpoint run or identity.')
    fit = Fit(arm['settings'], data)
    # Only the trusted trainer reads its own state. Fit checks the complete payload and compatibility key.
    fit.restore(directory, item.step, item.identity, temporary)
    return fit


@torch.inference_mode()
def losses(model, rows):
    model.eval()
    scores = []
    for batch in rows.split(4):
        output = model(batch[:, :-1])
        cost = F.cross_entropy(output.flatten(0, 1), batch[:, 1:].flatten(), reduction='none')
        scores.append(cost.reshape(len(batch), -1).double())
    result = torch.cat(scores)
    require(result.isfinite().all().item(), 'Nonfinite validation loss.')
    return result


def worst_case(ids, full, local):
    require(len(ids) == len(set(ids)) == len(full) and full.shape == local.shape and full.ndim == 2,
            'Require distinct cases with aligned predictions.')
    changes = local - full
    require(changes.isfinite().all().item(), 'Nonfinite loss change.')
    means = changes.mean(dim=1).tolist()
    index = min(range(len(ids)), key=lambda i: (-means[i], ids[i]))
    return index, int(changes[index].argmax()), means


def layers(model):
    return [0, len(model.blocks) - 1]


@torch.inference_mode()
def case_probe(model, row, position):
    """Check the reconstructed head against the vector consumed by the output projection."""
    x = row[None, :-1]
    _, mask = layout(x, model.window)
    result = {}
    with ExitStack() as stack:
        for index in layers(model):
            layer = model.blocks[index]
            record = result[f'blocks.{index}'] = {}

            def collect(module, inputs, output, *, record=record, heads=layer.heads):
                q, k, v = output.reshape(len(x[0]), 3, heads, -1)[:, :, 0].unbind(1)
                stats = probes.attention_row(q[position], k, mask[0, 0, position])
                weights = torch.tensor(stats['weights'], dtype=torch.float64)
                record.update(attention=stats, expected=weights @ v.double())

            def verify(module, inputs, *, record=record):
                expected = record.pop('expected')
                actual = inputs[0][0, position, :len(expected)].double()
                error = (actual - expected).abs().max().item()
                require(error <= 2e-5, 'Reconstructed attention disagrees with the projection input.')
                record['max_value_error'] = error

            def activation(module, inputs, output, *, record=record):
                record['activation'] = probes.summary(output[0, position])

            stack.callback(layer.qkv.register_forward_hook(collect).remove)
            stack.callback(layer.output.register_forward_pre_hook(verify).remove)
            stack.callback(layer.register_forward_hook(activation).remove)
        logits = model.eval()(x)[0, position]
    nll = F.cross_entropy(logits, row[position + 1]).item()
    return dict(head=0, query=position, nll=nll, argmax=int(logits.argmax()), blocks=result)


def state_digest(fit):
    """Hash every tensor and scalar the trainer would save, without writing a new checkpoint."""
    class Sink:
        def __init__(self):
            self.hash = hashlib.sha256()

        def write(self, data):
            self.hash.update(data)
            return len(data)

        def flush(self):
            pass

    stream = Sink()
    fit.write(stream)
    return stream.hash.hexdigest()


def measure(fit, observed):
    names = [f'blocks.{i}' for i in layers(fit.model)]
    params = [name + '.output.weight' for name in names]
    started = time.perf_counter()
    if observed:
        with probes.observe_update(fit.model, fit.optimizer, modules=names, parameters=params) as report:
            row = fit.update(None)
        json.dumps(report, allow_nan=False)
    else:
        row, report = fit.update(None), None
    elapsed = time.perf_counter() - started
    return elapsed, row, report


def verify_suffix(fit, directory, trace):
    """Continue the instrumented replay through the saved final weights without extra builds."""
    start = fit.step
    while fit.step < fit.total:
        expected = trace[fit.step]
        require(fit.update(None) == expected, 'Replay diverged after the observed step.')
    weights = fit.model.state_dict()
    with safe_open(directory / 'model.safetensors', framework='pt', device='cpu') as saved:
        require(set(saved.keys()) == weights.keys(), 'Final parameter names differ.')
        for key, value in weights.items():
            expected = saved.get_tensor(key)
            require(value.dtype == expected.dtype and torch.equal(value, expected), f'Final tensor changed at {key}.')
    return dict(additional_updates=fit.total - start, final_tensors=len(weights),
                final_parameters=sum(value.numel() for value in weights.values()))


def profile(arm, directory, data, temporary):
    trials = []
    state = observation = None
    for pair in range(5):
        first = pair % 2 == 1
        times = {'first': 'probes' if first else 'plain'}
        for enabled in (first, not first):
            fit = restore(arm, directory, data, temporary)
            elapsed, row, report = measure(fit, enabled)
            require(row == arm['trace'][arm['step']], 'The next update differs from the original trace.')
            current = state_digest(fit)
            require(state is None or state == current, 'Replay changed the next training state.')
            state = current
            if enabled:
                require(observation is None or observation == report, 'Inconsistent repeated probe measurements.')
                observation = report
            times['probes' if enabled else 'plain'] = elapsed
            if pair == 4 and enabled:
                suffix = verify_suffix(fit, directory, arm['trace'])
            del fit
        if pair:
            trials.append(times)
    medians = {name: median(t[name] for t in trials) for name in ('plain', 'probes')}
    return dict(step=arm['step'] + 1, state_sha256=state, observation=observation, pairs_seconds=trials, suffix=suffix,
                median_seconds=medians, overhead_fraction=medians['probes'] / medians['plain'] - 1)


def inspect_save(arm, paths, data, rows, ids, temporary):
    directory = paths[arm['run']]
    item = checkpoints.inspect_checkpoint(directory, arm['settings']['save_every'])
    arm.update(checkpoint=item.identity, step=item.step, state_sha256=item.sha256)
    fit = restore(arm, directory, data, temporary)
    trace = [json.loads(line) for line in (directory / 'trace.jsonl').read_bytes().splitlines()]
    require([r['step'] for r in trace] == list(range(1, fit.total + 1)) and item.step < fit.total,
            'Use an uninterrupted run with a complete trace.')
    final = read(paths[arm['validation']] / 'results.json')['values']
    require([r['case'] for r in final] == ids and all(r['metric'] == 'nll' and math.isfinite(r['value']) for r in final),
            'Final validation scores do not match the validation panel.')
    scores = losses(fit.model, rows)
    prompt = 'def count(items):\n    '
    sample = generate(fit.model, prompt.encode(), 32, 23)
    arm.update(trace=trace, sample=dict(prompt=prompt, seed=23, hex=sample.hex()),
               final_weights_sha256=digest(directory / 'model.safetensors'), final_step=fit.total,
               validation_nll=scores.mean(1).tolist(), final_validation_nll=[r['value'] for r in final])
    return scores


def diagnose(root, seed):
    require(metadata.version('torch').endswith('+cpu'), 'Use CPU-only PyTorch.')
    started = time.perf_counter()
    matrix, arms, products = select(root, seed)
    paths = {run: Path(p['directory']) for run, p in products.items()}
    dataset = paths[arms['full']['data']]
    data = dataset / 'train.bin'
    with np.load(dataset / 'validation.npz', allow_pickle=False) as panel:
        ids, rows = panel['ids'].tolist(), torch.tensor(panel['data'], dtype=torch.long)
    require(rows.shape == (32, 129), 'Expected 32 windows of 128 predictions.')
    with tempfile.TemporaryDirectory() as scratch:
        temporary = Path(scratch)
        scores = {k: inspect_save(arm, paths, data, rows, ids, temporary) for k, arm in arms.items()}
        index, position, changes = worst_case(ids, scores['full'], scores['local'])
        for key, arm in arms.items():
            directory = paths[arm['run']]
            fit = restore(arm, directory, data, temporary)
            for name, query in [('selected', position), ('last_query', rows.shape[1] - 2)]:
                arm[name] = case_probe(fit.model, rows[index], query)
                require(abs(arm[name]['nll'] - scores[key][index, query].item()) <= 1e-5,
                        'The selected prediction changed during inspection.')
            del fit
            arm['replay'] = profile(arm, directory, data, temporary)
    check_products(products.values())
    provenance = {run: {key: p[key] for key in ('reference', 'commit', 'content_sha256')} for run, p in products.items()}
    elapsed = time.perf_counter() - started
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    require(elapsed <= 600 and rss <= 4 * 1024**2, 'Exceeded the diagnostic time or peak RSS target.')
    selected = dict(case=ids[index], query=position, target=int(rows[index, position + 1]), regression=changes[index] > 0)
    return dict(format='byte_decoder_diagnostics_v1', matrix=matrix, seed=seed, torch=torch.__version__,
                script=digest(Path(__file__)), probes=digest(Path(probes.__file__)), products=provenance,
                cases=ids, local_minus_full_nll=changes, selected=selected,
                arms=arms, seconds=elapsed, peak_rss_kib=rss)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Trusted local study directory with the validation matrix built')
    parser.add_argument('--seed', type=int, default=17)
    args = parser.parse_args()
    print(json.dumps(diagnose(args.root, args.seed), allow_nan=False, indent=2))
