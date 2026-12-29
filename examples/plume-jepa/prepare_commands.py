"""Make matched JEPA controls from the plume replication project structure."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, SEEDS, WARMUP, record_design, templates, write

FULL = (1709, 1721, 1723, 1733, 1741, 1747, 1753, 1759, 1777, 1783, 1787, 1789)
SHORT = (1801, 1811)
ARMS = ('base', 'paired', 'rotated')


def generate(root, quick):
    templates(root, quick)
    project, code = root/'project', root/'code'
    manifest = project/'tuldok.json'
    study = json.loads(manifest.read_bytes())
    study['name'] = 'Does paired JEPA training improve command response?'
    manifest.write_text(json.dumps(study, indent=2)+'\n')
    for script in ('command_data.py', 'fit_commands.py', 'score_commands.py'):
        shutil.copy2(HERE/script, code/script)
    (code/'score_readouts.py').unlink()
    dataset = project/'datasets/plumes.json'
    data = json.loads(dataset.read_bytes())
    data['run']['command'][1] = 'command_data.py'
    data['run']['sources'].append('command_data.py')
    dataset.write_text(json.dumps(data, indent=2)+'\n')
    bench = project/'benchmarks/test.json'
    doc = json.loads(bench.read_bytes())
    doc['subjects'] = []
    doc['title'] = 'Response to paired commands'
    doc.pop('summary')
    doc['run']['command'][1] = 'score_commands.py'
    doc['run']['sources'].remove('score_readouts.py')
    doc['run']['sources'].append('score_commands.py')
    doc['metrics'] = [dict(id=d+'_'+m, title=d+' '+m, better='none' if m == 'gain' else 'lower')
                      for d in ('ordinary', 'sharp') for m in ('density', 'response', 'gain', 'magnitude')]
    for source, seed in zip((307, 311) if quick else SEEDS, SHORT if quick else FULL, strict=True):
        template = project/f'recipes/jepa-s{source}.json'
        recipe = json.loads(template.read_bytes())
        template.unlink()
        (project/f'recipes/direct-s{source}.json').unlink()
        run = recipe['run']
        run['command'][1] = 'fit_commands.py'
        run['sources'].append('fit_commands.py')
        for arm in ARMS:
            name = recipe['title'] = f'{arm}-s{seed}'
            run['settings'] = dict(width=16, steps=(8 if quick else 687)-WARMUP, seed=seed, batch=8, arm=arm)
            write(project/f'recipes/{name}.json', recipe)
            doc['subjects'].append(dict(name=name, recipe='recipes/'+name, argument='{recipe}/probe.safetensors'))
    bench.write_text(json.dumps(doc, indent=2)+'\n')
    record_design(project, lambda seed: dict(arm='base'), '{arm}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    generate(args.destination, args.quick)
