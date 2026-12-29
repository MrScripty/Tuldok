"""Prepare a controlled frozen-model comparison on fresh plume families."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, record_design, templates, write
from scale_probe import MODES

FULL = (1201, 1213, 1217, 1223, 1229, 1231, 1237, 1249, 1259, 1277, 1279, 1283)
SHORT = (1291, 1297)


def generate(root, quick):
    templates(root, quick)
    project, code = root/'project', root/'code'
    for script in ('scale_data.py', 'scale_score.py', 'scale_probe.py'):
        shutil.copy2(HERE/script, code/script)
    (code/'score_readouts.py').unlink()
    dataset = project/'datasets/plumes.json'
    data = json.loads(dataset.read_bytes())
    data['run']['command'][1] = 'scale_data.py'
    data['run']['sources'].append('scale_data.py')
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
        run['command'][1] = 'scale_probe.py'
        run['sources'].append('scale_probe.py')
        del run['outputs']['probe']
        for mode in MODES:
            run['outputs'][mode] = dict(path=mode+'.safetensors', role='weights')
            test['subjects'].append(dict(name=mode+'-'+name, recipe='recipes/'+name,
                                         argument='{recipe}/'+mode+'.safetensors'))
        write(project/'recipes'/(name+'.json'), recipe)
    test['title'] = 'Observed mass and prediction error'
    test['summary']['group_by'] = ['future']
    test['run']['command'][1] = 'scale_score.py'
    test['run']['sources'].remove('score_readouts.py')
    test['run']['sources'].extend(['scale_probe.py', 'scale_score.py'])
    test['metrics'] = []
    for domain, target, suffix in product(('ordinary', 'sharp'), ('field', 'derived', 'magnitude'),
                                          ('', '_offset', '_contrast', '_residual')):
        key = domain+'_'+target+suffix
        test['metrics'].append(dict(id=key, title=key.replace('_', ' ').title(), better='lower'))
    bench.write_text(json.dumps(test, indent=2)+'\n')
    record_design(project, lambda seed: dict(objective='direct'), '{objective}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
