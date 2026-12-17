"""Observer only. Execute one trusted validation command in a fresh, cache-free clone."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys


def check(task, stage, output):
    if task == 'digits':
        command = ['python', '-B', 'digits.py', os.environ['DATA'], output]
        if stage == 'baseline':
            command.append('--baseline')
    elif task == 'lab':
        command = ['python', '-m', 'surrogate.experiments.equal_duration', stage, os.environ['DATA'], output]
    else:
        raise ValueError(task)
    root = Path.cwd()
    if (stage not in ('baseline', 'validation') or Path(output).exists()
            or Path(output).resolve().is_relative_to(root) or not sys.dont_write_bytecode):
        raise ValueError('Use -B and a new validation output outside the source tree.')
    review = json.loads(subprocess.check_output(['tu', 'sources', '.', '--', *command]))
    opened = set()

    def observe(event, args):
        if event == 'open' and isinstance(args[0], str):
            path = Path(args[0]).absolute()
            if path.is_relative_to(root) and path.is_file():
                opened.add(str(path.relative_to(root)))

    sys.path[0] = str(root)
    sys.argv = command[2:]
    sys.addaudithook(observe)
    if task == 'lab':
        runpy.run_module(command[2], run_name='__main__', alter_sys=True)
    else:
        runpy.run_path(command[2], run_name='__main__')
    suggested = set(review['sources'])
    print(json.dumps(dict(task=task, stage=stage, opened=sorted(opened), missing=sorted(opened - suggested),
                          extra=sorted(suggested - opened))))
    if opened != suggested:
        raise SystemExit(1)


if __name__ == '__main__':
    check(*sys.argv[1:])
