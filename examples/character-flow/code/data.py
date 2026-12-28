"""Verify the four publisher archives and materialize disjoint, label-balanced splits."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np

URL = 'https://codh.rois.ac.jp/kmnist/dataset/kmnist/'
FILES = {
    'kmnist-train-imgs.npz': '11d69e17c8fd294905864aef177fd10c2185e5a3655f4da03d72ea5a64c17a72',
    'kmnist-train-labels.npz': 'a325c877035602cb9b9ba54f4194a2a1b5f718026a463db5b5e0cdc124c03720',
    'kmnist-test-imgs.npz': '692d824896bec8f3c357ebf7a0fe904ed67ac632ce953d0b58f7fbef7bb27d87',
    'kmnist-test-labels.npz': '660f13a4705431ea2a6391c41ecbe384cd0d932c595a101ec4f3b8989e785046',
}
LIMIT = 19_000_000


def verified(file, name):
    blob = file.read(LIMIT + 1)
    if len(blob) > LIMIT or hashlib.sha256(blob).hexdigest() != FILES[name]:
        raise ValueError(f'Unexpected size or digest for {name}. Check the KMNIST release.')
    return blob


def read(directory, split):
    def array(kind):
        name = f'kmnist-{split}-{kind}.npz'
        with (directory / name).open('rb') as f:
            blob = verified(f, name)
        with np.load(BytesIO(blob), allow_pickle=False) as packed:
            return packed['arr_0']

    return array('imgs'), array('labels')


def partition(train, test, holdout=500):
    """Shuffle inside each class independently of model seeds. Preserve the original test membership."""
    seen = set()
    panels = {}
    rng = np.random.default_rng(4815)
    for name, (x, y) in [('train', train), ('test', test)]:
        if (x.dtype != np.uint8 or x.shape != (len(y), 28, 28) or y.dtype != np.uint8
                or y.ndim != 1 or set(y) != set(range(10))):
            raise ValueError('Expected uint8 KMNIST arrays with ten classes.')
        for image in x:
            key = hashlib.sha256(image).digest()
            if key in seen:
                raise ValueError('Duplicate image inside or across partitions. Review the source.')
            seen.add(key)
        order = np.stack([rng.permutation(np.flatnonzero(y == label)) for label in range(10)])
        if name == 'train':
            if not 0 < holdout < order.shape[1]:
                raise ValueError('Need nonempty training and validation classes.')
            panels['validation'] = (x, y, order[:, :holdout])
            order = order[:, holdout:]
        panels[name] = (x, y, order)
    return panels


def build(directory, out):
    panels = partition(read(directory, 'train'), read(directory, 'test'))
    out.mkdir(exist_ok=True)
    counts = {}
    for name, (x, y, order) in panels.items():
        ids = order.reshape(-1)
        np.savez(out / (name + '.npz'), images=x[ids], labels=y[ids], ids=ids)
        counts[name] = len(ids)
    x, y, train = panels['train']
    ids = train[:, :200].reshape(-1)
    np.savez(out / 'bank.npz', images=x[ids], labels=y[ids], ids=ids)
    (out / 'provenance.json').write_text(json.dumps(dict(url=URL, sha256=FILES, counts=counts,
                                                         unique_images=sum(counts.values())), indent=2))
    print(counts)


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
