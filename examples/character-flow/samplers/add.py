"""Add two sampler benchmarks to a completed character-flow matrix without modifying its fits."""
import argparse
import json
from pathlib import Path

from tuldok_project import v1


def definition(original, split):
    doc = json.loads(original.read_bytes())
    if (doc['cases'] != dict(dataset='datasets/characters', split=split, count=10)
            or doc['run']['inputs']['data'] != {'from': 'datasets/characters', 'output': split}
            or not doc['subjects'] or any(s['argument'] != '{recipe}/ema.safetensors' for s in doc['subjects'])):
        raise ValueError('Expected the original character-flow EMA panel.')
    doc['title'] = 'Sampling budget · ' + split
    doc['description'] = 'Paired Euler and explicit midpoint draws on frozen character models.'
    doc['subjects'] = [dict(s, name=s['name'] + '-' + method) for s in doc['subjects']
                       for method in ('euler32', 'euler8', 'midpoint4')]
    doc['metrics'] = [m for m in doc['metrics'] if m['id'] in ('energy', 'spread', 'agreement')]
    run = doc['run']
    run['command'] = ['python', 'solver.py', '{inputs.data}', '{inputs.bank}', split, '{subject}',
                      '{subject.name}', '{benchmark.name}', '{output}']
    run['sources'] = ['solver.py', 'evaluate.py', 'flow.py']
    return json.dumps(doc, indent=2).encode() + b'\n'


def add(root):
    project = root / 'project'
    report = v1.matrix(project, json.loads((root / 'design.json').read_bytes()), finalist='gate', report=True)
    if not report['complete']:
        raise ValueError('Finish the character-flow validation and final panels first.')
    folder = project / 'benchmarks'
    files = {root / 'code/solver.py': Path(__file__).with_name('solver.py').read_bytes()}
    for stage, split in [('validation', 'validation'), ('final', 'test')]:
        files[folder / f'sampling-{stage}.json'] = definition(folder / f'chars-{stage}.json', split)
    for path in files:
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    for path, content in files.items():
        with path.open('xb') as stream:
            stream.write(content)
        print(path.relative_to(root))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    add(parser.parse_args().root)
