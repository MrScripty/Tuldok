"""Export a synchronized offline comparison of both rules and the held-out simulator fields."""
import argparse
import base64
import json
from pathlib import Path

import numpy as np

from tuldok_project import v1
from verify import fields, products, read, require, setup


def pack(array):
    require(np.isfinite(array).all(), 'Refusing non-finite fields.')
    return base64.b64encode(array.astype('<f4').tobytes()).decode('ascii')


def peak_cells(reference, forecast, actions):
    """Export only the local command at each step's largest absolute error."""
    delta = np.subtract(forecast[:, 1:], reference[:, 1:], dtype=np.float64)
    require(delta.shape == (2, 48, 24, 24) and actions.shape == delta.shape + (2,),
            'Expected two 48-step forecasts with x and y controls.')
    indices = np.abs(delta).reshape(2, 48, -1).argmax(axis=-1)
    y, x = np.divmod(indices, 24)
    u, v = actions[np.arange(2)[:, None], np.arange(48), y, x].transpose(2, 0, 1)
    return np.stack((x, y, u, v), axis=-1).tolist()


def scene_data(scene, reference, forecasts, actions):
    # Commands enter at step 1. A swapped branch or shifted time axis would
    # associate the correct error with the wrong control.
    _, expected = setup(scene)
    require(actions.shape == expected.shape and np.array_equal(actions, expected.astype('f4')),
            'Test commands do not match this scene.')
    require(reference[0, 0].sum(dtype=np.float64) > 0, 'Expected positive initial mass.')
    return dict(id=scene, arrays=[pack(a) for a in (reference, *forecasts)],
                peaks=[peak_cells(reference, forecast, actions) for forecast in forecasts])


def compare(root, destination, seed, scene=None):
    project = root / 'project'
    report = v1.matrix(project, read(root / 'design.json'), finalist='scatter', report=True)
    require(report['complete'] and seed in report['seeds'], 'Choose a completed test pair and a training seed.')
    with v1.Project(project) as client:
        paths, dataset = products(client)
    with np.load(dataset / 'test.npz') as data:
        ids, real, actions = data['ids'], data['frames'], data['actions']
    runs, outputs = {}, []
    for rule in ('gather', 'scatter'):
        name = f'plume-{rule}-s{seed}'
        run = report['runs'][name]
        runs[rule] = dict(fit=report['fits'][name]['run'], evaluation=run)
        path = paths[run]
        np.testing.assert_array_equal(real[:, :, 1:], fields(path, 'reference', len(ids)))
        with np.load(path / 'curves.npz') as curves:
            np.testing.assert_array_equal(ids, curves['ids'])
        predicted = fields(path, 'predicted', len(ids))
        np.testing.assert_array_equal(predicted[:, 0, :8], predicted[:, 1, :8])
        outputs.append(np.concatenate([real[:, :, :1], predicted], axis=2))
    require(len(actions) == len(ids), 'Missing test commands.')
    scenes = [scene_data(int(i), real[k], [a[k] for a in outputs], actions[k])
              for k, i in enumerate(ids) if scene is None or int(i) == scene]
    require(scenes, 'Choose a scene ID from the test split.')
    payload = dict(seed=seed, scenes=scenes, runs=runs, matrix=report['matrix'])
    write_viewer(destination, payload)


def write_viewer(destination, payload):
    template = Path(__file__).with_name('viewer.html').read_text()
    with destination.open('x', encoding='utf-8') as f:
        f.write(template.replace('__PLUME_DATA__', json.dumps(payload, allow_nan=False).replace('<', r'\u003c')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--scene', type=int)
    args = parser.parse_args()
    compare(args.root, args.destination, args.seed, args.scene)
