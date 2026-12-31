"""Fresh-process timings for the trusted CPU plume checkpoint comparison."""
import itertools
import json
import resource
import shutil
from pathlib import Path
import sys
import tempfile
from time import perf_counter, process_time

from b67_save import BASE, b, check


def resume(root, folder, engine, started):
    stamps = {}

    def mark(stage):
        stamps[stage] = [perf_counter() - started, process_time()]

    sys.path.insert(0, str(root/'template/code'))
    mark('launch')
    import torch
    mark('torch')
    import train
    mark('trainer')
    spec = BASE.read(root/'spec.json')
    fit = train.Fit(root/'data/train.npz', spec['settings'])
    mark('setup')
    runner = b.Trainer(fit, engine, folder)
    receipt = BASE.read(folder/'receipt.json')
    torch.manual_seed(987654)
    fit.rng.manual_seed(654321)
    mark('engine')
    runner.restore(receipt)
    mark('restore')
    trace = []
    for phase in ('first_update', 'caught_up', 'first_new_update'):
        trace.append(fit.update(None))
        mark(phase)
    result = dict(stamps=stamps, trace=trace, interrupted_step=602, first_new_step=fit.step,
                  restore=stamps['restore'][0]-stamps['engine'][0],
                  **{name: stamps[name][0] for name in ('first_update', 'caught_up', 'first_new_update')})
    while fit.step < fit.total:
        trace.append(fit.update(None))
    result.update(state=runner.state(), rejected_damage=runner.damage_test(receipt),
                  peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    BASE.write(folder/'resume.json', result)


def trial(root, source, output, control, number, engine):
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp)/engine
        shutil.copytree(source/engine, folder)
        saved = BASE.read(folder/'save.json')
        pressure = {k: Path('/proc/pressure', k).read_text().splitlines()[0] for k in ('cpu', 'io')}
        BASE.invoke(root, sys.executable, Path(__file__).resolve(), 'worker', folder, engine, str(perf_counter()),
                    app=True, variables={'HF_HUB_OFFLINE': '1'})
        result = BASE.read(folder/'resume.json')
        summary = b.compare(control, saved, result, 600)
        (folder/'resume.json').rename(output/f'{number}-{engine}.json')
        report = dict(round=number, engine=engine, pressure=pressure, stamps=result['stamps'], comparison=summary)
        with (output/'trials.jsonl').open('a') as stream:
            print(json.dumps(report, allow_nan=False, separators=(',', ':')), file=stream)
        print(number, engine, round(summary['first_new_update'], 4), summary['peak_kib'], flush=True)


def run(root, source, output):
    control = check(root)
    output.mkdir()
    for number, order in enumerate([b.ENGINES, *itertools.permutations(b.ENGINES)]):
        for engine in order:
            trial(root, source, output, control, number, engine)


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        resume(Path.cwd(), Path(sys.argv[2]), sys.argv[3], float(sys.argv[4]))
    else:
        run(*(Path(p).resolve() for p in sys.argv[1:]))
