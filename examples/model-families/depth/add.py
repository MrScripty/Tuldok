"""Add fresh countdown fits and an evaluation to a recovered Steering tail."""
import json
from pathlib import Path
import sys


def save(path, record):
    with path.open('x') as output:
        print(json.dumps(record, indent=2), file=output)


def add(root):
    recipes = root/'project/recipes'
    benchmarks = root/'project/benchmarks'
    spec = json.loads((benchmarks/'lookahead.json').read_bytes())
    template = json.loads((recipes/'timing-clock-201.json').read_bytes())
    labels = dict(intact='Original veto', lookahead='Two steps', drift='Two then drift',
                  feedback='Four steps with feedback', ceiling='Best of intact and cheap in hindsight')
    spec.update(title='Does predicting the controller matter beyond two steps?', subjects=[],
                metrics=[dict(id=k, title=v+' · cost saved', better='higher') for k, v in labels.items()])
    spec['run']['command'][1] = 'depth_eval.py'
    spec['run']['sources'].append('depth_eval.py')
    for number in range(301, 325):
        name = f'timing-clock-{number}'
        template['title'] = f'Clock training · seed {number}'
        template['labels']['short'] = f'clock {number}'
        template['run']['settings']['seed'] = number
        save(recipes/f'{name}.json', template)
        spec['subjects'].append(dict(name=name, recipe='recipes/'+name,
                                     argument='{recipe}/model.safetensors'))
    with (root/'code/depth_eval.py').open('xb') as target:
        target.write(Path(__file__).with_name('depth_eval.py').read_bytes())
    save(benchmarks/'depth.json', spec)


if __name__ == '__main__':
    add(Path(sys.argv[1]))
