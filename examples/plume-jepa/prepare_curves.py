"""Prepare an independent study, or add the new step to a recovered local branch."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, v1


def prepare(previous, root):
    project = root/'project'
    if previous.resolve() != root.resolve():
        root.mkdir()
        v1.initialize(project, 'JEPA · Which calibration change flips the winner?', code_root='../code')
        shutil.copytree(previous/'code', root/'code')
        for name in ('environments/cpu.json', 'steps/predict.json'):
            target = project/name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(previous/'project'/name, target)
    step = json.loads((previous/'project/steps/signals.json').read_bytes())
    step['title'] = 'Exchange the two density curves and the remaining signal weight'
    step['run'].update(sources=['curve_exchange.py', 'pattern_scores.py'],
                       command=['python', 'curve_exchange.py', '{inputs.fields}', '{output}'])
    (project/'notes').mkdir(exist_ok=True)
    for source, target in [
        (HERE/'curve_exchange.py', root/'code/curve_exchange.py'),
        (HERE.parents[1]/'docs/plans/single-computer-ai-research/w59-calibration-curves.md', project/'notes/curves.md')
    ]:
        with target.open('xb') as f:
            f.write(source.read_bytes())
    with (project/'steps/curves.json').open('x') as f:
        json.dump(step, f, indent=2)
        f.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    prepare(args.previous, args.root)
