"""Evaluate a saved state. Use a module from the reviewed command, never from weight metadata."""
from datetime import date
import json
from pathlib import Path
import sys

from safetensors import safe_open
import torch

from common import family, seed, write


@torch.inference_mode()
def score(module, path, subject, benchmark, out):
    task = family(module)
    with safe_open(path, framework='pt', device='cpu') as file:
        cfg = json.loads(file.metadata()['settings'])
        if cfg['module'] != module or cfg['task'] != benchmark or subject != f"{benchmark}-s{cfg['seed']}":
            raise ValueError('Wrong family, subject or seed.')
        seed(cfg['seed'])
        net = task.model(cfg, None)
        net.load_state_dict({k: file.get_tensor(k) for k in file.keys()})
    out.mkdir(exist_ok=True)
    rows = family(module + '_eval').evaluate(task, net.eval(), cfg, out)
    values = [dict(case=k, metric=m, value=float(v)) for k, row in rows.items() for m, v in row.items()]
    write(out / 'results.json', dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                                     produced=date.today().isoformat(), values=values))


if __name__ == '__main__':
    score(*sys.argv[1:5], Path(sys.argv[5]))
