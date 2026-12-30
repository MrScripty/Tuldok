"""Branch the W55 forecasting pipeline into a separate W58 Tuldok project."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_readouts import HERE, v1, write


def prepare(previous, root):
    root.mkdir()
    project = root/'project'
    v1.initialize(project, 'JEPA · What does front strength add beyond local density?', code_root='../code')
    shutil.copytree(previous/'code', root/'code')
    shutil.copyfile(HERE/'signal_scores.py', root/'code/signal_scores.py')
    for name in ('environments/cpu.json', 'steps/predict.json'):
        target = project/name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(previous/'project'/name, target)
    step = json.loads((previous/'project/steps/exchange.json').read_bytes())
    step['title'] = 'Test what learned magnitude adds to predicted density'
    step['run'].update(sources=['signal_scores.py', 'pattern_scores.py'],
                       command=['python', 'signal_scores.py', '{inputs.fields}', '{output}'])
    write(project/'steps/signals.json', step)
    (project/'notes').mkdir(exist_ok=True)
    shutil.copyfile(HERE.parents[1]/'docs/plans/single-computer-ai-research/w58-density-signals.md',
                    project/'notes/protocol.md')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    prepare(args.previous, args.root)
