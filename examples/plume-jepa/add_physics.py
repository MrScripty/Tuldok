"""Add mass and sign checks to an existing W33 project without editing training sources."""
import argparse
import json
from pathlib import Path


def extend(root):
    benchmark = root/'project/benchmarks/test.json'
    doc = json.loads(benchmark.read_bytes())
    run = doc['run']
    if run['command'][1] != 'constrained_readout.py':
        raise ValueError('Expected the original W33 scoring command.')
    name = 'score_physics.py'
    with (root/'code'/name).open('xb') as destination:
        destination.write(Path(__file__).with_name(name).read_bytes())
    run['command'][1] = name
    run['sources'].append(name)
    for domain in ('ordinary', 'sharp', 'sink'):
        for key in ('mass_error', 'negative_fraction'):
            doc['metrics'].append(dict(id=domain+'_'+key, title=domain+' '+key.replace('_', ' '), better='lower'))
    benchmark.write_text(json.dumps(doc, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    extend(parser.parse_args().root)
