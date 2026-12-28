"""Train only the rank-eight updates. Reuse the decoder stream and record a small restart."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

from safetensors.torch import save_file
import torch
from torch.nn import functional as F

from adapter import attach, digest, load_base
from train import Packed, compatibility
from tuldok_log import Logger, WorkMeter, checkpoints


def fingerprint(tensors):
    h = hashlib.sha256()
    for name, tensor in sorted(tensors.items()):
        h.update(name.encode())
        h.update(tensor.detach().numpy())
    return h.hexdigest()


def train(data, base, cfg, out, resume=None):
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    net = load_base(base, cfg['mode'])
    stream = Packed(data, cfg)
    params = attach(net, cfg)
    frozen = {k: v for k, v in net.state_dict().items() if k not in params}
    before, initial = fingerprint(frozen), fingerprint(params)
    base_hash = digest(base)
    code = [digest(Path(__file__).with_name(name)) for name in ('adapter.py', 'adapt.py')]
    inputs = [compatibility(cfg, data), base_hash, *code]
    key = 'adapter-v1/' + hashlib.sha256(json.dumps(inputs).encode()).hexdigest()
    optimizer = torch.optim.AdamW(params.values(), lr=cfg['lr'], foreach=False, fused=False)
    midpoint = cfg['steps'] // 2
    parent, start = None, 0
    if resume:
        source, start, identity = resume
        parent = checkpoints.inspect_checkpoint(source, start)
        if start != midpoint or parent.identity != identity:
            raise ValueError('Select this fit’s midpoint.')
        with checkpoints.open_checkpoint(source, start, identity=identity, compatibility=key) as f:
            state = torch.load(f, weights_only=True, map_location='cpu')
        if state['key'] != key or state['step'] != start or set(state['adapter']) != set(params):
            raise ValueError('Incompatible adapter, base or stream.')
        with torch.no_grad():
            for name, param in params.items():
                param.copy_(state['adapter'][name])
        optimizer.load_state_dict(state['optimizer'])
        torch.set_rng_state(state['rng'])
        receipt = dict(parent_run=parent.run_id, parent_checkpoint=identity, restored_step=start)
        (out / 'continuation.json').write_text(json.dumps(receipt))

    def save(f):
        torch.save(dict(step=midpoint, key=key, adapter=params, optimizer=optimizer.state_dict(),
                        rng=torch.get_rng_state()), f)

    writer = checkpoints.CheckpointWriter(out, compatibility=key, parent=parent)
    meter = WorkMeter('python-bytes', 'tokens', batch_size=cfg['batch'], context_length=cfg['context'], precision='fp32')
    begin = time.perf_counter()
    with Logger(out) as log, (out / 'trace.jsonl').open('x') as trace:
        for step in range(start + 1, cfg['steps'] + 1):
            with meter.step() as measurement:
                x, y, offsets = stream.fetch(step - 1, 'cpu')
                measurement.compute(x.numel())
                optimizer.zero_grad(set_to_none=True)
                loss = F.cross_entropy(net(x).flatten(0, 1), y.flatten())
                loss.backward()
                grad = torch.nn.utils.clip_grad_norm_(params.values(), 1, error_if_nonfinite=True, foreach=False)
                optimizer.step()
            row = dict(step=step, offsets=offsets, loss=loss.item(), grad=grad.item())
            print(json.dumps(row, allow_nan=False), file=trace, flush=True)
            log.log(step, loss=row['loss'], grad=row['grad'])
            if step == midpoint:
                saved = writer.save(step, save)
                log.checkpoint(step, saved.path, loss=row['loss'])
    seconds = time.perf_counter() - begin
    if fingerprint(frozen) != before or not all(torch.isfinite(p).all() for p in params.values()):
        raise ValueError('Frozen weights changed or adapter is nonfinite.')
    save_file(params, str(out / 'adapter.safetensors'), metadata=dict(settings=json.dumps(cfg), base=base_hash))
    report = dict(base=base_hash, frozen=before, initial=initial, final=fingerprint(params),
                  trainable=sum(p.numel() for p in params.values()), frozen_bytes=sum(t.nbytes for t in frozen.values()),
                  seconds=seconds, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, work=meter.publish())
    (out / 'fit.json').write_text(json.dumps(report, allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('data', 'base', 'settings', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--resume-from', type=Path)
    parser.add_argument('--step', type=int)
    parser.add_argument('--identity')
    args = parser.parse_args()
    selection = args.resume_from, args.step, args.identity
    if any(x is not None for x in selection) and None in selection:
        parser.error('Provide all checkpoint arguments together.')
    train(args.data, args.base, json.loads(args.settings.read_bytes()), args.out, selection if args.resume_from else None)
