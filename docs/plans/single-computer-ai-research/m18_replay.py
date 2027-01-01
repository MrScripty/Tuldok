"""Exercise pinned weight scans against the original five M16 controls without a database."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from b93_replay import PINS
from b95_replay import previous
from m16_replay import projects, require
from tuldok_project import v1


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


if __name__ == '__main__':
    archive, checkout = map(Path, sys.argv[1:])
    _, _, prior = previous(checkout)
    recorded = json.loads(Path(__file__).with_name('m16-times.json').read_bytes())
    pins = dict(PINS, handoff='2ea0e9051d64cc93200ff8c227e0d316e375403694f70d055208037f542777bf',
                local='43377798f210af6601da26c77830efb1e1bf27831bc53ad603fd048c4d12de1e')
    for task, (left, right), names, stem in projects(archive):
        one = stem+'.safetensors'
        args = left, 'recipes/'+names[0], one, 'recipes/'+names[1], one
        options = dict(engine='exact')
        expected = dict(expect_inventory=pins[task])
        if left != right:
            options.update(other_directory=right)
            expected.update(expect_other_inventory=pins[task])
            diff = v1.compare_saved_products(left, right, **expected)
            require(diff['identical'] and diff == prior.compare_saved_products(left, right), 'Handoff')
            require(diff['shared_runs'] == len(diff['products']) == 3, 'Expected dataset, fit and validation')
            require(all(r['before'] == r['after'] for r in diff['products']), 'Changed origin')
            print('Both directories', digest(diff))
        report = v1.compare_saved_weights(*args, **options, **expected)
        require(report == prior.compare_saved_weights(*args, **options), task)
        require(digest(report) == recorded[task]['report'], task)
        print(task, digest(report), report['total']['parameters'], report['total']['changed_tensors'])
        try:
            v1.compare_saved_weights(*args, **options, **dict(expected, expect_inventory='0'*64))
        except v1.Error as error:
            require('digest' in str(error), task)
        else:
            raise AssertionError('Unexpected report for '+task)
