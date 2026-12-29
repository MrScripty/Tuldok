"""W55. Freeze both readouts and generate new calibration and test predictions."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA
from simulate import simulate


@torch.no_grad()
def predict(frozen, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    panels = json.loads((frozen/'panels.json').read_bytes())
    seen = set(panels['previous'])
    ids = np.r_[91_000_000:91_000_032, 92_000_000:92_000_064]
    arrays = {'ids': ids}
    commands = None
    for width, scale in [('ordinary', 1.), ('sharp', .5)]:
        frames, actions = simulate(ids, scale)
        for initial in frames[:, 0, 0]:
            key = sha256(initial.tobytes()).hexdigest()
            if key in seen:
                raise ValueError('Repeated initial condition.')
            seen.add(key)
        if commands is not None:
            np.testing.assert_array_equal(commands, actions)
        commands = actions
        x = torch.from_numpy(frames[:, :, 8]).flatten(0, 1)
        u = torch.from_numpy(actions[:, :, 8:16]).flatten(0, 1)
        arrays[width] = frames[:, :, 16].astype('f8')
        for cohort, seeds in panels['seeds'].items():
            arrays[cohort] = seeds
            for seed in seeds:
                for arm in ('direct', 'jepa'):
                    state = load_file(frozen/f'{cohort}-{seed}-{arm}.safetensors')
                    start = 4_000_000 if cohort == 'six' else 7_000_000
                    np.testing.assert_array_equal(state['calibration'].numpy(), np.arange(start, start+32))
                    model = JEPA(16).eval()
                    model.load_state_dict({k: state[k] for k in model.state_dict()})
                    features = model(x, u, True).movedim(1, -1).double()
                    for name in ('density', 'magnitude'):
                        field = features @ state[name] + state[name+'_bias']
                        arrays[f'{width}/{cohort}/{seed}/{arm}/{name}'] = field.numpy().reshape(96, 2, 24, 24)
    np.savez(output/'forecasts.npz', **arrays)


if __name__ == '__main__':
    predict(Path(sys.argv[1]), Path(sys.argv[2]))
