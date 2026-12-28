"""Recompute study results, compare retained artifacts and distinguish learning from reproduction."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np
from safetensors import safe_open
from safetensors.torch import load_file
import torch

from tuldok_project import v1

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from common import family, fingerprint, seed  # noqa: E402


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(rows, count, keys):
    table = {}
    for row in rows:
        case = table.setdefault(row['case'], {})
        key = row['metric']
        require(key in keys and key not in case and np.isfinite(row['value']), 'Duplicate or invalid observation.')
        case[key] = row['value']
    require(len(table) == count and all(c.keys() == keys for c in table.values()), 'Incomplete panel.')
    return table, {key: float(np.mean([c[key] for c in table.values()])) for key in sorted(keys)}


def check_audio(module, model, artifact, table):
    """Generate every sample recursively in complex128 and check the uncompressed PCM file."""
    notes = torch.tensor(module.HELD)
    b = torch.linspace(0.1, 0.9, len(notes))
    gain, decay, angle = [a.double().numpy() for a in model.poles(notes, b)]
    y = model(notes, b).numpy()
    state = gain.astype('complex128')
    multiplier = np.exp(-decay + 1j*angle)
    oracle = np.empty_like(y, dtype='f8')
    for i in range(len(y[0])):
        oracle[:, i] = state.imag.sum(axis=1)
        state *= multiplier
    discrepancy = float(np.abs(y-oracle).max())
    require(discrepancy < 0.0001, 'Parallel note synthesis differs from the recursive calculation.')
    with wave.open(str(artifact), 'rb') as audio:
        require((audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) == (8000, 2, 1), 'Wrong PCM format.')
        pcm = np.frombuffer(audio.readframes(audio.getnframes()), '<i2').reshape(len(notes), -1)
    np.testing.assert_array_equal(pcm[:, :2048], np.rint(np.clip(y, -1, 1)*32767).astype('<i2'))
    require(pcm.shape[1] == 6048 and not pcm[:, 2048:].any(), 'Expected a half-second gap.')
    target = module.reference(notes, b).double().numpy()
    for note, raw, expected in zip(module.HELD, y, target, strict=True):
        row = table[f'note-{note}']
        peak = int(np.abs(np.fft.rfft(raw)).argmax())
        frequency = 440 * 2**((note-69)/12)
        require(row['pitch'] == float(abs(peak - frequency*2048/8000) <= 1), 'Pitch check failed.')
        np.testing.assert_allclose(row['relative'], np.linalg.norm(raw-expected)/np.linalg.norm(expected),
                                   rtol=0, atol=1e-6)
    return dict(recursive_max_error=discrepancy, peak=float(abs(y).max()))


def check_control(module, model, artifact, table):
    """Replay all three action sequences independently of the training environment."""
    with np.load(artifact) as data:
        initial = data['initial']
        actions = {key: data[key] for key in ['cost', 'untrained', 'coast']}
    require(initial.shape == (128, 2), 'Check the control panel.')
    for key, a in actions.items():
        require(a.shape == (128, 20) and np.isin(a, [-1, 0, 1]).all(), 'Invalid episode.')
        if key == 'coast':
            require(not a.any(), 'Coasting must apply no thrust.')
        x, v = initial.astype('f8').T
        cost = np.zeros(128)
        for command in a.T:
            v = 0.9*v + 0.045*command
            x = x+v
            cost += x*x + 0.4*v*v + 0.002*command**2
        np.testing.assert_allclose([table[f'episode-{i}'][key] for i in range(128)], cost, rtol=2e-6, atol=2e-5)
    states = module.starts(128, torch.Generator().manual_seed(module.TEST_SEED))
    np.testing.assert_array_equal(initial, torch.stack(states, 1).numpy())
    np.testing.assert_array_equal(actions['cost'], module.rollout(model, states)[0].numpy())
    return dict(replayed_actions=sum(a.size for a in actions.values()))


def check_vision(module, model, artifact, table, base, cfg):
    adapt = base is not None
    x, words, labels = module.examples(128, torch.Generator().manual_seed(module.TEST_SEED), adapt)
    logits = model(x, words)
    details = {}
    if adapt:
        # Reconstruct the exact source, including packed kernel bytes and dequantization scales.
        fresh = module.model(cfg, base)
        frozen = fingerprint(fresh.base.state_dict())
        require(frozen == fingerprint(model.base.state_dict()), 'The frozen base changed.')
        require(sum(p.numel() for p in model.parameters() if p.requires_grad) == 32, 'Incorrect LoRA rank.')
        merged = model.merged()(x, words)
        torch.testing.assert_close(merged, logits, rtol=1e-5, atol=1e-5)
        tensors = model.base.state_dict()
        details.update(base_sha256=frozen, base_bytes=sum(t.nbytes for t in tensors.values()),
                       merged_max_error=float((merged-logits).abs().max()))
        if cfg['task'] == 'int4':
            source = load_file(base)
            packed = 0
            for key, codes in tensors.items():
                if key.endswith('.codes'):
                    prefix = key.removesuffix('.codes')
                    w = source[prefix+'.weight'].numpy().reshape(len(tensors[prefix+'.scale']), -1)
                    scale = np.maximum(abs(w).max(1, keepdims=True), 1e-12)/7
                    quant = np.rint(w/scale).clip(-7, 7).astype('i2').ravel()
                    unpack = np.array([int(byte)//divisor % 16-7 for byte in codes for divisor in (1, 16)])
                    require(codes.numel() == (w.size+1)//2, 'Incorrect packed size.')
                    np.testing.assert_array_equal(unpack[:w.size], quant)
                    np.testing.assert_array_equal(scale, tensors[prefix+'.scale'].numpy())
                    packed += w.size
            require(packed > 0 and details['base_bytes'] < sum(t.nbytes for t in source.values()),
                    'No reduction in retained base tensors.')
            details['packed_weights'] = packed
        controls = {'frozen': model.base(x, words)}
    else:
        controls = dict(no_image=model(torch.zeros_like(x), words), no_text=model(x, torch.zeros_like(words)))
    with np.load(artifact) as data:
        np.testing.assert_array_equal(data['labels'], labels.numpy())
        for key, scores in dict(accuracy=logits, **controls).items():
            np.testing.assert_array_equal(data[key], scores.numpy())
            actual = (scores.argmax(-1) == labels).double().mean(1).numpy()
            np.testing.assert_array_equal(actual, [table[f'scene-{i}'][key] for i in range(128)])
    return details


def learning(task, m):
    if task == 'sound':
        return m['relative'] < 0.25 and m['pitch'] >= 0.90
    if task == 'control':
        return m['cost'] < m['untrained'] and m['cost'] <= 0.60*m['coast']
    if task == 'vision':
        return m['accuracy'] >= 0.90 and m['accuracy'] - max(m['no_text'], m['no_image']) >= 0.25
    if task in ['int4', 'lora']:
        return m['accuracy'] >= 0.85 and m['accuracy']-m['frozen'] >= 0.30
    return None


def identity(fit, score, artifact):
    return dict(tensors=fingerprint(load_file(fit/'model.safetensors')), trace=sha(fit/'trace.jsonl'),
                results=read(score/'results.json')['values'], artifact=sha(score/artifact))


@torch.inference_mode()
def verify(root, direct=None):
    project = root / 'project'
    with v1.Project(project) as client:
        products = client.call('products')['products']
    lookup = {(p['reference'], p.get('subject') or None): p for p in products}
    results = {}
    for path in sorted((project/'benchmarks').glob('*.json')):
        study = read(path)
        task = path.stem
        artifact = study['run']['outputs']['artifact']['path']
        for subject in study['subjects']:
            name = subject['name']
            recipe = read(project/'recipes'/(name+'.json'))['run']
            cfg = recipe['settings']
            fit_row = lookup[subject['recipe'], None]
            score_row = lookup['benchmarks/'+task, name]
            fit, score = [Path(row['directory']) for row in (fit_row, score_row)]
            record = identity(fit, score, artifact)
            if direct:
                require(record == identity(direct/name, direct/name, artifact), f'Direct control differs for {name}.')
            cases, averages = metrics(record.pop('results'), study['cases']['count'], {m['id'] for m in study['metrics']})
            record['cases'] = cases
            measurement = read(fit/'fit.json')
            require(measurement['weights'] == record['tensors'], 'Training receipt differs from saved weights.')
            require(measurement['work']['units'] == cfg['steps']*cfg['batch'], 'Training count differs.')
            trace = [json.loads(line) for line in (fit/'trace.jsonl').read_bytes().splitlines()]
            require([r['step'] for r in trace] == list(range(1, cfg['steps']+1)), 'Missing updates.')
            base = None
            if 'inputs' in recipe:
                upstream = lookup[recipe['inputs']['base']['from'], None]
                base = Path(upstream['directory'])/'model.safetensors'
                require(fingerprint(load_file(base)) == measurement['parent'], 'Wrong base fit.')
            weights = fit/'model.safetensors'
            with safe_open(weights, framework='pt') as f:
                require(json.loads(f.metadata()['settings']) == cfg, 'The exported settings have changed.')
            evidence = score/artifact
            checks = {}
            # Unknown families get structural and direct checks without importing their project code.
            expected = dict(sound='sound', control='control', vision='vision', int4='vision', lora='vision').get(task)
            if expected:
                filename = expected + '.py'
                require(cfg['module'] == expected and
                        sha(root/'code'/filename) == sha(Path(__file__).resolve().parent/'code'/filename),
                        f'{task} differs from the reference implementation. Update its independent check.')
                module = family(expected)
                seed(cfg['seed'])
                model = module.model(cfg, None).eval()
                model.load_state_dict(load_file(weights))
                if task == 'sound':
                    checks = check_audio(module, model, evidence, cases)
                elif task == 'control':
                    checks = check_control(module, model, evidence, cases)
                else:
                    checks = check_vision(module, model, evidence, cases, base, cfg)
            results[name] = dict(fit=fit_row['run_id'], evaluation=score_row['run_id'], identity=record, checks=checks,
                                 means=averages, learning=learning(task, averages), measurement=measurement)
    require(bool(results), 'Build at least one benchmark.')
    return dict(runs=results, direct=direct is not None)


def replay(original, current):
    a, b = original['runs'], current['runs']
    require(a.keys() == b.keys(), 'Replayed subjects differ.')
    for key in a:
        for run in ['fit', 'evaluation']:
            require(a[key][run] != b[key][run], 'Reproduce in fresh storage.')
        require(a[key]['identity'] == b[key]['identity'], f'Replay differs for {key}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--replay-of', type=Path)
    args = parser.parse_args()
    report = verify(args.root, args.direct)
    if args.replay_of:
        replay(read(args.replay_of), report)
        report['matched_replay'] = True
    print(json.dumps(report, allow_nan=False, indent=2))
