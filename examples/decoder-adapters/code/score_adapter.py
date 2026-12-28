"""Score the same validation windows with and without the saved update."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch
from torch.nn import functional as F

from adapter import attach, digest, load_base


@torch.inference_mode()
def evaluate(data, fp32, int4, adapter, subject, benchmark, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with np.load(data, allow_pickle=False) as panel:
        ids = panel['ids'].tolist()
        rows = torch.from_numpy(panel['data'].astype(np.int64))

    def losses():
        result = []
        for batch in rows.split(4):
            logits = net(batch[:, :-1])
            loss = F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), reduction='none')
            result.extend(loss.view(len(batch), -1).double().mean(-1).tolist())
        return result

    with safe_open(adapter, framework='pt', device='cpu') as file:
        cfg = json.loads(file.metadata()['settings'])
        path = {'int4': int4, 'fp32': fp32}[cfg['mode']]
        if subject != f"{cfg['mode']}-s{cfg['seed']}" or digest(path) != file.metadata()['base']:
            raise ValueError('The selected base or adapter differs from the fit.')
        net = load_base(path, cfg['mode'])
        before = losses()
        params = attach(net, cfg)
        if set(file.keys()) != set(params):
            raise ValueError('The adapter has missing or extra weights.')
        for name, param in params.items():
            value = file.get_tensor(name)
            if value.shape != param.shape or value.dtype != param.dtype:
                raise ValueError('Unexpected adapter shape or dtype.')
            param.copy_(value)
    values = []
    for name, left, right in zip(ids, before, losses(), strict=True):
        for key, score in [('before', left), ('nll', right), ('change', right - left)]:
            values.append(dict(case=name, metric=key, value=score))
    result = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                  produced=date.today().isoformat(), values=values)
    (Path(out) / 'results.json').write_text(json.dumps(result, allow_nan=False))


if __name__ == '__main__':
    evaluate(*sys.argv[1:])
