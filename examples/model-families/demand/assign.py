"""Select eight controllers using only the verified calibration export."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from tuldok_project import v1

REVISION = '8b4bf78676e5fec306a00207081505cc2233f096'
SEEDS = range(401, 425)


def choose(counts):
    if set(counts) != set(SEEDS) or any(type(n) is not int or not 0 <= n <= 2048 for n in counts.values()):
        raise ValueError('Expected a count per fresh controller.')
    return sorted(counts, key=lambda k: (-counts[k], k))[:8]


def rows(scores, benchmark, pin):
    info = v1.verify_saved_benchmark_inputs(scores, benchmark, expect=pin)
    products = {p['run_id']: p for p in info['products']}
    seen = set()
    if len(products) != 48 or len(info['roots']) != 24:
        raise ValueError('Incomplete cohort.')
    for run in info['roots']:
        row = products[run]
        subject = row['subject']
        seed = int(subject.split('-')[-1])
        fit = row['inputs']['{recipe}']['run_id']
        name = f'timing-clock-{seed}'
        if (seed not in SEEDS or seed in seen or subject != name or products[fit]['reference'] != 'recipes/'+name
                or products[fit]['commit'] != REVISION or row['commit'] != REVISION):
            raise ValueError('Unexpected steering producer.')
        seen.add(seed)
        saved = json.loads((scores/run/'results.json').read_bytes())
        if saved['benchmark'] != benchmark or saved['subject'] != subject:
            raise ValueError('Unexpected result identity.')
        weights = sha256((scores/fit/'model.safetensors').read_bytes()).hexdigest()
        yield seed, dict(fit=fit, evaluation=run, weights=weights), saved['values']
    if v1.verify_saved_benchmark_inputs(scores, benchmark, expect=pin) != info:
        raise ValueError('Input set changed during inspection.')


def assign(scores, pin):
    counts, producers = {}, {}
    names = {f'{number}-{i}' for number in range(720801, 720805) for i in range(512)}
    for k, producer, values in rows(scores, 'demand', pin):
        if (len(values) != len(names) or {r['case'] for r in values} != names
                or any(r['metric'] != 'replaced' or r['value'] not in (0, 1) for r in values)):
            raise ValueError('Expected one replacement flag per start.')
        counts[k] = sum(int(r['value']) for r in values)
        producers[k] = producer
    return dict(inventory=pin, counts=counts, reverse=choose(counts), producers=producers)


if __name__ == '__main__':
    print(json.dumps(assign(Path(sys.argv[1]), sys.argv[2]), sort_keys=True))
