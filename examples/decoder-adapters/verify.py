"""Check saved products offline with NumPy quantization and a merged, dense FP32 decoder."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys

import numpy as np
from safetensors import safe_open
from safetensors.torch import load_file
import torch
from torch.nn import functional as F

from tuldok_project import saved_products

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'byte-decoder' / 'code'))
sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from adapter import Frozen  # noqa: E402
from model import Decoder  # noqa: E402


def require(ok, what):
    if not ok:
        raise ValueError(what)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_gradient(weight, packed, scale):
    # Recompute an input gradient with independent dense arithmetic on every projection.
    with torch.inference_mode(False):
        x = torch.randn(2, 3, weight.shape[1], requires_grad=True)
        buffers = []

        def retain(tensor):
            buffers.append(tensor.data_ptr())
            return tensor

        codes, scales = packed.clone(), scale.clone()
        with torch.autograd.graph.saved_tensors_hooks(retain, lambda t: t):
            y = Frozen.apply(x, codes, scales)
        require(buffers == [codes.data_ptr(), scales.data_ptr()], 'Expanded weights retained for backward.')
        delta = torch.randn_like(y)
        y.backward(delta)
        dense = weight.clone()
        torch.testing.assert_close(y, F.linear(x, dense), atol=1e-5, rtol=1e-5)
        torch.testing.assert_close(x.grad, delta @ dense, atol=1e-5, rtol=1e-5)


def reconstruct(original, packed):
    dense = {}
    count = 0
    for name, tensor in original.items():
        if not name.startswith('blocks.') or tensor.ndim != 2:
            require(torch.equal(tensor, packed[name]), name)
            dense[name] = tensor
            continue
        count += 1
        prefix = name.removesuffix('weight')
        blocks = tensor.numpy().reshape(-1, 32)
        scale = np.max(np.abs(blocks), axis=1, keepdims=True) / np.float32(7)
        scale[scale == 0] = 1
        codes = np.rint(blocks / scale).clip(-7, 7).astype(np.int16)
        encoded = packed[prefix + 'packed'].numpy().reshape(-1, 16)
        np.testing.assert_array_equal(scale, packed[prefix + 'scale'].numpy(), strict=True)
        np.testing.assert_array_equal(codes[:, ::2] + 7, encoded % 16)
        np.testing.assert_array_equal(codes[:, 1::2] + 7, encoded // 16)
        dense[name] = torch.from_numpy((codes * scale).reshape(tensor.shape))
        check_gradient(dense[name], packed[prefix + 'packed'], packed[prefix + 'scale'])
    require(len(packed) == len(original) + count, 'Unexpected packed tensors.')
    return dense, count


@torch.inference_mode()
def verify(root, replay=None, resumed=None):
    torch.set_num_threads(1)
    torch.manual_seed(101)
    torch.use_deterministic_algorithms(True)
    runs = saved_products.verify(root)['products']
    paths = {(r['reference'], r['subject']): root / r['run_id'] for r in runs}
    require(len(paths) == len(runs), 'Duplicate run selector.')
    if replay:
        fresh = saved_products.verify(replay)['products']
        copies = {(r['reference'], r['subject']): replay / r['run_id'] for r in fresh}
        require(copies.keys() == paths.keys() and len(copies) == len(fresh), 'Different replay design.')
        for key, path in paths.items():
            copy = copies[key]
            require(copy.name != path.name, 'Replay reused a run.')
            for file in path.glob('*.safetensors'):
                a, b = load_file(file), load_file(copy / file.name)
                require(a.keys() == b.keys() and all(torch.equal(a[k], b[k]) for k in a), key)
                del a, b
            if (path / 'trace.jsonl').exists():
                require(digest(path / 'trace.jsonl') == digest(copy / 'trace.jsonl'), key)
            if key[0] == 'benchmarks/adapters':
                require(read(path / 'results.json')['values'] == read(copy / 'results.json')['values'], key)
    if resumed:
        path = paths['recipes/int4-s29', '']
        receipt = read(resumed / 'continuation.json')
        trace = (path / 'trace.jsonl').read_bytes().splitlines(keepends=True)
        require(receipt['parent_run'] == path.name and receipt['restored_step'] == len(trace) // 2, 'Wrong midpoint.')
        require(b''.join(trace[len(trace)//2:]) == (resumed / 'trace.jsonl').read_bytes(), 'Repeated updates differ.')
        a, b = [load_file(p / 'adapter.safetensors') for p in (path, resumed)]
        require(a.keys() == b.keys() and all(torch.equal(a[k], b[k]) for k in a), 'Resumed adapters differ.')
    fp = paths['recipes/decoder', ''] / 'model.safetensors'
    low = paths['recipes/pack', ''] / 'packed.safetensors'
    with safe_open(low, framework='pt') as saved:
        require(saved.metadata()['parent'] == digest(fp), 'Different master.')
        cfg = json.loads(saved.metadata()['settings'])
    original, packed = load_file(fp), load_file(low)
    dense, projections = reconstruct(original, packed)
    sizes = [sum(t.nbytes for t in state.values()) for state in (original, packed)]
    require(projections == cfg['layers'] * 4, 'Check packing coverage.')
    with np.load(paths['datasets/python', ''] / 'validation.npz', allow_pickle=False) as data:
        rows = torch.from_numpy(data['data'].astype(np.int64))
        ids = data['ids'].tolist()
    require(len(set(ids)) == len(ids) == 32, 'Incomplete validation panel.')

    def score():
        values = []
        for batch in rows.split(4):
            logits = net(batch[:, :-1])
            loss = F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), reduction='none')
            values.extend(loss.view(len(batch), -1).double().mean(1).tolist())
        return np.array(values)

    summaries = {}
    for seed in ([29] if cfg['width'] == 96 else [29, 43]):
        pair = {}
        for mode, parent, weights in [('fp32', fp, original), ('int4', low, dense)]:
            name = f'{mode}-s{seed}'
            fit = paths['recipes/' + name, '']
            report = read(fit / 'fit.json')
            require(report['base'] == digest(parent), 'Wrong frozen base.')
            trace = list(map(json.loads, (fit / 'trace.jsonl').read_text().splitlines()))
            require([r['step'] for r in trace] == list(range(1, (4 if cfg['width'] == 96 else 48) + 1)), name)
            paired = report['initial'], [r['offsets'] for r in trace]
            if mode == 'fp32':
                control = paired
            else:
                require(control == paired, 'Initialization or stream differs.')
            with torch.device('meta'):
                net = Decoder(cfg)
            net.load_state_dict(weights, assign=True)
            net.eval()
            before = score()
            adapter = load_file(fit / 'adapter.safetensors')
            require(len(adapter) == 2 * cfg['layers'], 'Unexpected adapter tensors.')
            for i, layer in enumerate(net.blocks):
                prefix = f'blocks.{i}.qkv.'
                delta = adapter[prefix + 'up.weight'] @ adapter[prefix + 'down.weight']
                layer.qkv.weight = torch.nn.Parameter(layer.qkv.weight + delta, requires_grad=False)
            after = score()
            result = read(paths['benchmarks/adapters', name] / 'results.json')
            values = {(r['case'], r['metric']): r['value'] for r in result['values']}
            require(len(values) == len(result['values']) == 96 and result['subject'] == name, 'Wrong results.')
            for key, oracle in [('before', before), ('nll', after), ('change', after - before)]:
                np.testing.assert_allclose([values[k, key] for k in ids], oracle, atol=1e-5, rtol=1e-5, equal_nan=False)
            pair[mode] = dict(before=statistics.mean(values[k, 'before'] for k in ids),
                              after=statistics.mean(values[k, 'nll'] for k in ids),
                              improved=sum(values[k, 'change'] < 0 for k in ids),
                              trace=digest(fit / 'trace.jsonl'),
                              **{k: report[k] for k in ('initial', 'final', 'trainable', 'seconds', 'peak_rss_kib')})
        gap = pair['int4']['after'] - pair['fp32']['after']
        summaries[str(seed)] = dict(**pair, gap=gap, met=pair['int4']['after'] < pair['int4']['before'] and abs(gap) <= .05)
    return dict(projections=projections, fp32_bytes=sizes[0], packed_bytes=sizes[1],
                below_twenty_percent=sizes[1] * 5 < sizes[0], seeds=summaries,
                replay_runs=[r['run_id'] for r in fresh] if replay else None,
                continuation=receipt if resumed else None,
                runs={r['run_id']: [r['reference'], r['subject'], r['commit']] for r in runs})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--resumed', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.outputs, args.replay, args.resumed), indent=2, allow_nan=False))
