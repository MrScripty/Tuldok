"""Compare checkpoint layers in fresh CPU trainers. Use only private, locally produced state."""
import argparse
import hashlib
from importlib import metadata
import math
import os
from pathlib import Path
import resource
from statistics import median
import sys
import tempfile
from time import perf_counter

from scripts import benchmark_research as base

ENGINES = ('pytorch', 'accelerate', 'tuldok')


def inventory(folder):
    return {path.name: base.file_digest(path) for path in folder.iterdir() if path.name != 'manifest.json'}


def sync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(folder, step, key, write):
    """Add durability, identity and whole-file checks to the two controls."""
    staging = folder / 'writing'
    staging.mkdir()
    write(staging)
    manifest = staging / 'manifest.json'
    base.require(not manifest.exists(), 'Unexpected checkpoint layout.')
    base.write(manifest, dict(step=step, key=key, files=inventory(staging)))
    for path in staging.iterdir():
        sync(path)
    receipt = base.file_digest(manifest)
    sync(staging)
    staging.rename(folder / 'saved')
    sync(folder)
    return receipt


def validate(folder, step, key, receipt):
    manifest = folder / 'manifest.json'
    base.require(base.file_digest(manifest) == receipt
                 and base.read(manifest) == dict(step=step, key=key, files=inventory(folder)),
                 'Checkpoint identity mismatch.')


class Cursor:
    """Trainer-owned state outside the optimizer, model and scheduler."""
    def __init__(self, fit):
        self.fit = fit

    def state_dict(self):
        state = dict(step=self.fit.step, key=self.fit.key)
        if hasattr(self.fit, 'rng'):
            state['draws'] = self.fit.rng.get_state()
        if hasattr(self.fit, 'ema'):
            state['ema'] = self.fit.ema.state_dict()
        return state

    def load_state_dict(self, state):
        base.require(state['key'] == self.fit.key, 'Wrong trainer or data.')
        self.fit.step = state['step']
        if hasattr(self.fit, 'rng'):
            self.fit.rng.set_state(state['draws'])
        if hasattr(self.fit, 'ema'):
            self.fit.ema.load_state_dict(state['ema'])


def fingerprint(state):
    """Compare tensor values and metadata independently of the storage format."""
    import torch

    def encode(value):
        if isinstance(value, torch.Tensor):
            array = value.detach().cpu().contiguous().numpy()
            return [str(array.dtype), list(array.shape), hashlib.sha256(array).hexdigest()]
        if isinstance(value, dict):
            return {str(k): encode(v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [encode(v) for v in value]
        return value

    return base.digest(encode(state))


class Trainer:
    def __init__(self, fit, engine, folder):
        self.fit, self.engine, self.folder = fit, engine, folder
        self.step = fit.cfg['save_every']
        self.cursor = Cursor(fit)
        self.optimizer, self.scheduler = ((fit.optimizer, fit.schedule) if hasattr(fit, 'optimizer')
                                          else (fit.opt, fit.scheduler))
        if engine == 'accelerate':
            from accelerate import Accelerator

            self.accelerator = Accelerator(cpu=True)
            fit.model, self.optimizer, self.scheduler = self.accelerator.prepare(
                fit.model, self.optimizer, self.scheduler)
            if hasattr(fit, 'optimizer'):
                fit.optimizer, fit.schedule = self.optimizer, self.scheduler
            else:
                fit.opt, fit.scheduler = self.optimizer, self.scheduler
            self.accelerator.register_for_checkpointing(self.cursor)
        if engine == 'tuldok':
            from tuldok_log import checkpoints
            self.writer = checkpoints.CheckpointWriter(folder, compatibility=fit.key)

    def state(self):
        import torch
        return {name: fingerprint(value) for name, value in dict(
            model=self.fit.model.state_dict(), optimizer=self.optimizer.state_dict(),
            scheduler=self.scheduler.state_dict(), rng=torch.get_rng_state(), **self.cursor.state_dict()).items()}

    def save(self):
        if self.engine == 'tuldok':
            item = self.writer.save(self.step, self.fit.write)
            return dict(identity=item.identity, path=item.path)

        def write(staging):
            if self.engine == 'accelerate':
                self.accelerator.save_state(str(staging))
            else:
                with (staging / 'state.pt').open('xb') as stream:
                    self.fit.write(stream)

        return publish(self.folder, self.step, self.fit.key, write)

    def restore(self, receipt):
        import torch

        if self.engine == 'tuldok':
            self.fit.restore(self.folder, self.step, receipt['identity'], self.folder)
        else:
            source = self.folder / 'saved'
            validate(source, self.step, self.fit.key, receipt)
            if self.engine == 'accelerate':
                self.accelerator.load_state(str(source))
            else:
                state = torch.load(source / 'state.pt', map_location='cpu', weights_only=True)
                decoder = 'model' in state
                self.cursor.load_state_dict(state)
                self.fit.model.load_state_dict(state['model' if decoder else 'raw'])
                self.optimizer.load_state_dict(state['optimizer'])
                self.scheduler.load_state_dict(state['scheduler' if decoder else 'schedule'])
                torch.set_rng_state(state['rng' if decoder else 'cpu'])
        base.require(self.fit.step == self.step and self.scheduler.state_dict()['last_epoch'] == self.step,
                     'Wrong training step.')

    def damage_test(self, receipt):
        # Only called after a successful restart, in a disposable directory.
        path = (self.folder / receipt['path'] if self.engine == 'tuldok'
                else max((self.folder / 'saved').iterdir(), key=lambda p: p.stat().st_size))
        with path.open('r+b') as stream:
            byte = stream.read(1)[0]
            stream.seek(0)
            stream.write(bytes([byte ^ 1]))
        try:
            self.restore(receipt)
        except ValueError as error:
            if 'digest mismatch' in str(error) or 'Checkpoint identity mismatch' in str(error):
                return path.name
            raise
        raise ValueError('Accepted damaged state.')


def worker(root, folder, engine, phase, started, interrupted_step):
    sys.path.insert(0, str(root / 'template/code'))
    import torch
    import train

    spec = base.read(root / 'spec.json')
    data, config = root / 'data' / spec['data'], spec['settings']
    fit = train.Fit(config, data) if root.name == 'byte-decoder' else train.Fit(data, config)
    run = Trainer(fit, engine, folder)
    trace, report = [], {}
    if phase == 'resume':
        receipt = base.read(folder / 'receipt.json')
        # An unused or reseeded global generator could otherwise look restored.
        torch.manual_seed(987654)
        if hasattr(fit, 'rng'):
            fit.rng.manual_seed(654321)
        start = perf_counter()
        run.restore(receipt)
        report['restore'] = perf_counter() - start
        base.require(run.step + 1 < interrupted_step < fit.total, 'No distinct recovery boundaries.')
        report['interrupted_step'] = interrupted_step
        for name, target in [('first_update', run.step + 1), ('caught_up', interrupted_step),
                             ('first_new_update', interrupted_step + 1)]:
            while fit.step < target:
                trace.append(fit.update(None))
            report[name] = perf_counter() - started
        report['first_new_step'] = fit.step
    else:
        for _ in range(run.step):
            trace.append(fit.update(None))
        if phase == 'save':
            start = perf_counter()
            receipt = run.save()
            report['save'] = perf_counter() - start
            report['bytes'] = sum(p.stat().st_size for p in folder.rglob('*') if p.is_file())
            base.write(folder / 'receipt.json', receipt)
    stop = run.step + 2 if phase == 'save' else fit.total
    while fit.step < stop:
        trace.append(fit.update(None))
    if phase != 'save':
        report['state'] = run.state()
        if phase == 'resume':
            report['rejected_damage'] = run.damage_test(receipt)
    report.update(trace=trace, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    base.write(folder / (phase + '.json'), report)


def execute(root, folder, engine, phase, interrupted_step=0):
    base.invoke(root, sys.executable, '-c',
                'from scripts.benchmark_restarts import worker, Path, sys; '
                'worker(Path.cwd(), Path(sys.argv[1]), *sys.argv[2:4], float(sys.argv[4]), int(sys.argv[5]))',
                folder, engine, phase, str(perf_counter()), str(interrupted_step),
                app=True, variables={'HF_HUB_OFFLINE': '1'})
    return base.read(folder / (phase + '.json'))


PROGRESS = ('interrupted_step', 'first_new_step', 'caught_up', 'first_new_update')


def check_progress(entry, last):
    base.require(type(last) is int and last > 0 and type(entry.get('interrupted_step')) is int
                 and entry['interrupted_step'] == last and type(entry.get('first_new_step')) is int
                 and entry['first_new_step'] == last + 1, 'Wrong recovery step.')
    times = [entry.get(key) for key in ('restore', 'first_update', 'caught_up', 'first_new_update')]
    base.require(all(type(t) in (float, int) and math.isfinite(t) for t in times)
                 and 0 < times[0] < times[1] < times[2] < times[3], 'Incomplete or unordered recovery times.')


def compare(control, saved, resumed, midpoint):
    rows = control['trace']
    base.require(len(rows) == 2 * midpoint and [row['step'] for row in rows] == list(range(1, len(rows) + 1)),
                 'Incomplete control.')
    base.require(midpoint + 2 < len(rows) and saved['trace'] == rows[:midpoint + 2],
                 'Interrupted trace diverged or no new update remains.')
    check_progress(resumed, saved['trace'][-1]['step'])
    base.require(resumed['trace'] == rows[midpoint:], 'Resumed trace diverged.')
    base.require(control['state'] == resumed['state'], 'Final state diverged.')
    return dict(save=saved['save'], bytes=saved['bytes'], restore=resumed['restore'],
                first_update=resumed['first_update'], peak_kib=[saved['peak_kib'], resumed['peak_kib']],
                rejected_damage=resumed['rejected_damage'], interrupted=base.digest(saved['trace']),
                resumed=base.digest(resumed['trace']), final=base.digest(resumed['state']),
                **{key: resumed[key] for key in PROGRESS})


def summarize(rounds):
    result = {}
    metrics = ['save', 'restore', 'first_update']
    # Archived B12 reports stopped at the first repeated update.
    entries = [row[engine] for row in rounds for engine in ENGINES]
    if any(key in entry for entry in entries for key in PROGRESS):
        for entry in entries:
            check_progress(entry, entries[0].get('interrupted_step'))
        metrics.extend(['caught_up', 'first_new_update'])
    for metric in metrics:
        values = {engine: median(row[engine][metric] for row in rounds) for engine in ENGINES}
        values['ratio'] = values['tuldok'] / min(values['pytorch'], values['accelerate'])
        result[metric] = values
    return result


def study(root, kmnist, quick):
    root.mkdir()
    template = root / 'template'
    profile = 'quick' if quick else base.STUDIES[root.name][0]
    extra = [kmnist] if root.name == 'character-flow' else []
    base.invoke(root, sys.executable, base.ROOT / 'examples' / root.name / 'prepare.py',
                template, *extra, '--profile', profile, app=True)
    design = base.read(template / 'design.json')
    recipe = base.read(template / 'project' / (design['recipe'] + '.json'))['run']
    link = recipe['inputs']['data']
    data = base.read(template / 'project' / (link['from'] + '.json'))['run']
    source = root / 'data'
    source.mkdir()
    base.invoke(template / 'code', sys.executable, *(str(source) if arg == '{output}' else arg
                for arg in data['command'][1:]), variables=data['env'])
    config = recipe['settings']
    spec = dict(settings=config, data=data['outputs'][link['output']]['path'])
    base.write(root / 'spec.json', spec)
    control = execute(root, root, 'pytorch', 'control')
    rounds = []
    for i in range(1 if quick else 3):
        order = ENGINES[i:] + ENGINES[:i]
        row = dict(order=list(order))
        for engine in order:
            print(root.name, i + 1, engine, flush=True)
            with tempfile.TemporaryDirectory(dir=root) as directory:
                folder = Path(directory)
                saved = execute(root, folder, engine, 'save')
                resumed = execute(root, folder, engine, 'resume', saved['trace'][-1]['step'])
                row[engine] = compare(control, saved, resumed, config['save_every'])
                for phase in ('save', 'resume'):
                    (folder / (phase + '.json')).rename(root / f'{i+1}-{engine}-{phase}.json')
        rounds.append(row)
    return dict(settings=config, trainer=base.file_digest(template / 'code/train.py'),
                data=base.file_digest(source / spec['data']), control=control['state'],
                trace=base.digest(control['trace']), rounds=rounds, summary=summarize(rounds))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('kmnist', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    args.root.mkdir()
    versions = {name: metadata.version(name) for name in ('torch', 'accelerate', 'safetensors', 'numpy')}
    for name in base.STUDIES:
        result = study(args.root.resolve() / name, args.kmnist.resolve(), args.quick)
        base.write(args.root / (name + '.json'), dict(versions=versions, **result))
