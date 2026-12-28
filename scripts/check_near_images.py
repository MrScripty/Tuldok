"""Check the CPU image review against all 4,194,304 thumbnail distances. NumPy is only for the oracle."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import random
import resource
import shutil
import sys
import tempfile
import time

from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuldok_project import contamination, integrity  # noqa: E402

SEED = 65208
CUTOFF = 5
CHANGES = ('jpeg', 'resize', 'resize_jpeg', 'noise')


def original(number, seed):
    # Independent smooth fields with local texture, rather than a uniform background shared by all cases.
    rng = random.Random(seed + number)
    return Image.frombytes('RGB', (10, 8), rng.randbytes(240)).resize((96, 80), Image.Resampling.BICUBIC)


def sample(number, change, seed):
    image = original(number, seed)
    if change in ('resize', 'resize_jpeg'):
        image = image.resize((60, 50), Image.Resampling.LANCZOS)
    elif change == 'noise':
        rng = random.Random(seed - number)
        noisy = bytes(min(255, max(0, x + rng.randint(-8, 8))) for x in image.tobytes())
        image = Image.frombytes('RGB', image.size, noisy)
    buffer = io.BytesIO()
    if change in ('jpeg', 'resize_jpeg'):
        image.save(buffer, 'JPEG', quality=75)
    else:
        image.save(buffer, 'PNG', compress_level=0)
    return buffer.getvalue()


def product(root, rows, seed):
    root.mkdir()
    with (root / 'records.jsonl').open('w') as listing:
        for name, (index, change) in rows.items():
            (root / name).write_bytes(sample(index, change, seed))
            print(json.dumps(dict(id=name, path=name, kind='image')), file=listing)
    return dict(id=root.name, directory=str(root), reference='datasets/' + root.name,
                content_sha256=integrity.tree_digest(root))


def exhaustive(root, training, queries):
    import numpy as np

    def read(folder, names):
        data = np.empty((len(names), 768), dtype=np.float64)
        for i, name in enumerate(names):
            with Image.open(root / folder / name) as image:
                resized = image.convert('RGB').resize((16, 16), Image.Resampling.BILINEAR, reducing_gap=4.0)
                data[i] = np.asarray(resized.filter(ImageFilter.GaussianBlur(0.5))).ravel()
        return data

    names = sorted(training)
    train = read('train', names)
    cases = read('test', queries)
    norms = (train**2).sum(axis=1)
    hits = []
    # Compute each squared distance using a dot product, independently of both pruning bounds.
    for i in range(0, len(cases), 64):
        block = cases[i:i+64]
        distances = (block**2).sum(axis=1)[:, None] + norms - 2 * block @ train.T
        for name, row in zip(list(queries)[i:i+64], distances):
            chosen = np.flatnonzero(row <= 768 * CUTOFF**2)
            if len(chosen):
                top = sorted((int(row[j]), names[j]) for j in chosen)[:3]
                hits.append((top[0][0], name, top, int((row == row.min()).sum()), len(chosen)))
    return sorted(hits)


def verify(root, training, queries, review):
    hits = []
    for example in review['examples']:
        top = [(r['squared_error'], r['training']) for r in [example, *example['alternatives']]]
        hits.append((top[0][0], example['benchmark'], top, example['tied_records'], example['within_threshold']))
    if (review['truncated'] or hits != exhaustive(root, training, queries) or review['candidates'] != len(hits)
            or review['ambiguous'] != sum(hit[-1] > 1 for hit in hits)):
        raise SystemExit('The indexed ranking differs from the exhaustive comparison.')
    return hits


def screens(root):
    """Hold the same screen out under a second encoding. Similar pages can be close competitors."""
    folder = Path(__file__).resolve().parents[1] / 'docs/plans/finding/reports/screens'
    sources = {p.stem: p for p in sorted(folder.glob('*.png'))}
    if not sources:
        raise SystemExit('No repository screenshots found.')
    products = []
    for name in ('train', 'test'):
        target = root / name
        target.mkdir()
        with (target / 'records.jsonl').open('w') as listing:
            for key, path in sources.items():
                if name == 'train':
                    shutil.copyfile(path, target / key)
                else:
                    with Image.open(path) as image:
                        size = image.width // 2, image.height // 2
                        image.convert('RGB').resize(size, Image.Resampling.LANCZOS).save(target / key, 'JPEG', quality=75)
                print(json.dumps(dict(id=key, path=key, kind='image')), file=listing)
        products.append(dict(id=name, directory=str(target), reference='datasets/' + name,
                             content_sha256=integrity.tree_digest(target)))
    start = time.monotonic()
    review = contamination.compare(*products, image_rmse=CUTOFF, limit=1000)['near_images']
    seconds = time.monotonic() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    hits = verify(root, sources, sources, review)
    print(json.dumps(dict(images=len(sources), seconds=seconds, peak_kib_before_oracle=peak,
                          top_one=sum(key == top[0][1] for _, key, top, _, _ in hits),
                          top_three=sum(any(key == ref for _, ref in top) for _, key, top, _, _ in hits),
                          **{k: v for k, v in review.items() if k != 'examples'}), indent=2))


def check(root, seed):
    training = {f't{i:04}': (i, 'original') for i in range(4096)}
    sources = random.Random(seed).sample(range(4096), 512)
    queries = {f'q{i:04}': (number, CHANGES[i % 4]) for i, number in enumerate(sources)}
    queries.update({f'n{i:04}': (4096 + i, 'control') for i in range(512)})
    left = product(root / 'train', training, seed)
    right = product(root / 'test', queries, seed)
    start = time.monotonic()
    report = contamination.compare(left, right, image_rmse=CUTOFF, limit=1000)
    seconds = time.monotonic() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    review = report['near_images']
    hits = verify(root, training, queries, review)
    correct = Counter()
    wrong = 0
    for _, key, top, _, _ in hits:
        number, change = queries[key]
        if change == 'control' or training[top[0][1]][0] == number:
            correct[change] += 1
        else:
            wrong += 1
    print(json.dumps(dict(seed=seed, seconds=seconds, peak_kib_before_oracle=peak,
                          training=left['content_sha256'], benchmark=right['content_sha256'],
                          pillow=report['training']['image_pixels']['pillow'],
                          exact=report['matched'], wrong_witnesses=wrong,
                          recovered={name: correct[name] for name in CHANGES}, control_alerts=correct['control'],
                          **{k: v for k, v in review.items() if k != 'examples'}), indent=2))
    if (report['matched'] or review['searched'] != 1024 or wrong or correct['control'] / 512 >= 0.01
            or any(correct[name] / 128 < 0.95 for name in CHANGES)):
        raise SystemExit('Review failed a predeclared check.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--screens', action='store_true', help='evaluate the repository screenshot set')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as workspace:
        if args.screens:
            screens(Path(workspace))
        else:
            check(Path(workspace), args.seed)
