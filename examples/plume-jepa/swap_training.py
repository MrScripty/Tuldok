"""Branch a trusted W60 study bundle, changing only the training families."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import uuid

GENERATOR = 'a8f91ccb0e39555a5553a594b93d3b9ae50e88f0a962ba280f23973a07d23c40'


def prepare(bundle, root):
    if root.exists():
        raise ValueError('Use a new destination for the training exchange.')
    subprocess.run(['git', 'clone', '-q', '-b', 'teacher', '--', bundle.resolve(), root], check=True)
    subprocess.run(['git', '-C', root, 'switch', '-qc', 'training-scenes'], check=True)
    source = root/'code/readout_data.py'
    if hashlib.sha256(source.read_bytes()).hexdigest() != GENERATOR:
        raise ValueError('Expected the original W60 dataset generator.')
    # Preserve the held panel offsets and the complete trainer. Select only
    # the training IDs before the simulator checks family and state overlap.
    before = """        if original and not quick and split == 'train':
            ids = np.random.default_rng(741).permutation(120)[:count]"""
    after = """        if split == 'train':
            if quick:
                ids = np.arange(12_000_000, 12_000_000 + count)
            elif original:
                ids = np.arange(6_000_000, 6_000_000 + count)
            else:
                ids = np.random.default_rng(741).permutation(120)[:count]"""
    source.write_text(source.read_text().replace(before, after))
    path = root/'project/tuldok.json'
    doc = json.loads(path.read_bytes())
    doc.update(id=uuid.uuid4().hex, name=doc['name'].replace('teacher neighborhood', 'training scene exchange'))
    path.write_text(json.dumps(doc, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('root', type=Path)
    prepare(**vars(parser.parse_args()))
