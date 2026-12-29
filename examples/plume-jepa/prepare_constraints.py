"""Generate W33 on fresh simulation families. No changes to the replication project."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, record_design, templates, write
from constrained_readout import DOMAINS, METRICS, MODES

FULL = (1601, 1607, 1609, 1613, 1619, 1621, 1627, 1637, 1657, 1663, 1667, 1669)
SHORT = (1693, 1697)


def generate(root, quick):
    templates(root, quick)
    project, code = root/'project', root/'code'
    for script in ('constraint_data.py', 'fit_constraints.py', 'constrained_readout.py'):
        shutil.copy2(HERE/script, code/script)
    (code/'score_readouts.py').unlink()
    dataset = project/'datasets/plumes.json'
    data = json.loads(dataset.read_bytes())
    data['run']['command'][1] = 'constraint_data.py'
    data['run']['sources'].append('constraint_data.py')
    dataset.write_text(json.dumps(data, indent=2)+'\n')
    mapping = dict(zip((307, 311) if quick else SEEDS, SHORT if quick else FULL, strict=True))
    bench = project/'benchmarks/test.json'
    test = json.loads(bench.read_bytes())
    subjects, test['subjects'] = test['subjects'], []
    for item in subjects:
        path = project/(item['recipe']+'.json')
        recipe = json.loads(path.read_bytes())
        path.unlink()
        run = recipe['run']
        cfg = run['settings']
        cfg['seed'] = mapping[cfg['seed']]
        name = f"{cfg['objective']}-s{cfg['seed']}"
        recipe['title'] = name
        run['command'][1] = 'fit_constraints.py'
        run['sources'].append('fit_constraints.py')
        run['outputs']['probe']['path'] = 'probes.safetensors'
        for mode in MODES:
            test['subjects'].append(dict(name=mode+'-'+name, recipe='recipes/'+name,
                                         argument=mode+':{recipe}/probes.safetensors'))
        write(project/'recipes'/(name+'.json'), recipe)
    test['title'] = 'Physical constraints on density and fronts'
    test['summary']['group_by'] = ['future']
    test['run']['command'][1] = 'constrained_readout.py'
    test['run']['sources'].remove('score_readouts.py')
    test['run']['sources'].extend(['fit_constraints.py', 'constrained_readout.py'])
    test['metrics'] = [dict(id=d+'_'+m, title=f'{d} {m}', better='lower') for d, m in product(DOMAINS, METRICS)]
    bench.write_text(json.dumps(test, indent=2)+'\n')
    record_design(project, lambda seed: dict(objective='direct'), '{objective}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
