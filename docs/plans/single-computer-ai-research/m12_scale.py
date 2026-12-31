"""Check exact comparisons at the full local read limit. Needs 4 GB of temporary storage."""
import json
from pathlib import Path
import resource
import tempfile
from time import perf_counter

from scripts.check_weight_comparison import model
from tuldok_project import inside, inside_weights


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    sizes = [1_000_000_000 // 77 // 4 * 4] * 76
    sizes.append(1_000_000_000 - sum(sizes))
    for name, shards in [('before', 8), ('after', 7)]:
        model(root, name, shards, 'BF16', sizes, (1, -2, 0, 0.5))
    product = inside.Product('synthetic', root)
    for change in (False, True):
        if change:
            with (root/'after-00007-of-00007.safetensors').open('r+b') as f:
                f.seek(-1, 2)
                final = f.read(1)[0]
                f.seek(-1, 2)
                f.write(bytes([final ^ 1]))
        start = perf_counter()
        report = inside_weights.scan_weights(product, path='after.safetensors.index.json', other=product,
                                             other_path='before.safetensors.index.json', engine='exact')
        elapsed = perf_counter() - start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        changed = [r['array'] for r in report['tensors'] if not r['identical']]
        if (peak >= 128*1024 or len(report['tensors']) != 77 or report['unread'] or not report['coverage']['complete']
                or changed != (['block.76.weight'] if change else [])
                or report['total'] != dict(parameters=10**9, changed_tensors=int(change), identical=not change)):
            raise ValueError('Coverage, identity or memory check failed.')
        print(json.dumps(dict(seconds=elapsed, peak_kib=peak, changed=changed, **report['total'])), flush=True)
