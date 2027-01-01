"""L4. Replay the trusted quick decoder study. Never read the test panel."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

from tuldok_project import v1

EXAMPLE = Path(__file__).resolve().parents[3] / 'examples/byte-decoder'
sys.path[:0] = [str(EXAMPLE), str(EXAMPLE/'code')]
from byte_report import analyse, capture  # noqa: E402
from evaluate import load_model  # noqa: E402


def effects(grid):
    ff, fl, lf, ll = grid
    return dict(observed=ll-ff, mask_on_full=fl-ff, mask_on_local=ll-lf,
                weights_under_full=lf-ff, weights_under_local=ll-fl)


@torch.inference_mode()
def replay(project, root, pin):
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(4)
    summary = analyse(project, root, pin)
    report = v1.compare_saved_matrix(project, root, 'design.json', expect_inventory=pin)
    inventory = json.loads((root/'products.json').read_bytes())
    subject = summary['largest']
    window, length = summary['window'], summary['length']
    assert (length, window) == (128, 32)
    panel, results = None, []
    for run, recorded, chosen in zip(report['runs'], summary['seeds'], subject['by_seed'], strict=True):
        grid = []
        for arm in ('full', 'local'):
            row = run['arms'][arm]
            inputs = inventory['inputs'][row['run_id']]
            assert inputs['data']['output'] == 'validation'
            dataset = inputs['data']['run_id']
            if panel is None:
                panel = dataset
                with np.load(root/dataset/'validation.npz', allow_pickle=False) as data:
                    ids = data['ids'].tolist()
                    tokens = data['data'].astype(np.int64)
                case, pos = ids.index(subject['case']), subject['step']-1
            assert panel == dataset
            model = load_model(root/inputs['{recipe}']['run_id']/'model.safetensors')
            assert model.window == (0 if arm == 'full' else window)
            trace = capture(root, row)
            points = [trace[key] for key in ids]
            np.testing.assert_array_equal([[r['target'] for r in rows] for rows in points], tokens[:, 1:])
            for mask in (0, window):
                original = mask == (0 if arm == 'full' else window)
                model.window = mask
                logits = np.concatenate([model(batch[:, :-1]).numpy()
                                         for batch in torch.from_numpy(tokens).split(4)]).astype('f8')
                gold = np.take_along_axis(logits, tokens[:, 1:, None], axis=2).squeeze(2)
                losses = np.logaddexp.reduce(logits, axis=2) - gold
                assert np.isfinite(losses).all()
                if original:
                    np.testing.assert_array_equal(logits.argmax(2), [[r['prediction'] for r in rows] for rows in points])
                    np.testing.assert_allclose(losses, [[r['byte_nll'] for r in rows] for rows in points],
                                               atol=1e-5, rtol=0)
                grid.append(losses)
        first = max(np.max(np.abs((a-b)[:, :window])) for a,b in (grid[:2], grid[2:]))
        assert first <= 1e-5
        block = np.stack(grid)
        outputs = dict(position=block[:, case, pos], case=block[:, case].mean(1),
                       beyond=block[:, :, window:].mean((1, 2)), panel=block.mean((1, 2)))
        values = {}
        expected = [chosen['at_position'], chosen['mean'], recorded['beyond'], recorded['mean']]
        for (name, levels), observed in zip(outputs.items(), expected, strict=True):
            result = effects(levels.tolist())
            assert abs(observed-result['observed']) <= 1e-5
            assert abs(observed-result['mask_on_full']-result['weights_under_local']) <= 1e-5
            assert abs(observed-result['mask_on_local']-result['weights_under_full']) <= 1e-5
            values[name] = dict(levels=levels.tolist(), **result)
        results.append(dict(seed=run['seed'], prefix_max_error=float(first), **values))
    assert v1.compare_saved_matrix(project, root, 'design.json', expect_inventory=pin) == report
    return dict(summary=summary, levels='weights/mask FF FL LF LL', effects=results)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Enable assertions. Supply PROJECT OUTPUTS INVENTORY_SHA256.')
    print(json.dumps(replay(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]), allow_nan=False, indent=2))
