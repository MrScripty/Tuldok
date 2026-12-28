"""Render paired, unselected draws and integration paths for the first trained seed on the test panel."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tuldok_project import v1


def comparison(root, destination):
    project = root / 'project'
    report = v1.matrix(project, json.loads((root / 'design.json').read_bytes()), finalist='gate', report=True)
    if not report['complete']:
        raise ValueError('Build the paired test panel first.')
    with v1.Project(project) as client:
        paths = {p['run_id']: Path(p['directory']) for p in client.call('products')['products']}
    paper, ink, muted = '#101824', '#f4f6ff', '#aabbd3'
    canvas = Image.new('RGB', (1240, 948), paper)
    draw = ImageDraw.Draw(canvas)

    def text(x, y, line, size=18, color=ink):
        draw.text((x, y), line, fill=color, font=ImageFont.load_default(size=size))

    text(30, 20, 'How does conditioning change the same noise?', 31)
    text(30, 69, 'KMNIST    /    Test panel    /    Fit seed 17    /    Noise seed 821    /    32 Euler steps with EMA',
         18, muted)
    text(30, 122, 'Class', 17, muted)
    text(695, 120, 'First draw through time', 22)
    for j, label in enumerate(['0', '0.25', '0.50', '0.75', '1']):
        text(880 + j*72, 164, label, 16, muted)

    def tile(x, y, pixels):
        array = np.rint(np.clip((pixels + 1) * 127.5, 0, 255)).astype('uint8')
        canvas.paste(Image.fromarray(array.reshape(28, 28)).resize((66, 66), Image.Resampling.NEAREST), (x, y))

    for i, (arm, title, accent) in enumerate([('add', 'Additive', '#6be2d3'), ('gate', 'Gated', '#ffbd75')]):
        path = paths[report['runs'][f'chars-{arm}-s17']]
        with np.load(path / 'observations.npz') as obs:
            samples, trajectory = obs['generated'].reshape(10, 64, 784), obs['path']
        left = 86 + 300*i
        text(left, 120, title, 22, accent)
        for j in range(4):
            text(left+j*70+28, 164, str(j+1), 16, muted)
        for k in range(10):
            y = 198 + k * 71
            text(42, y+20, str(k), 22)
            for j in range(4):
                tile(left+j*70, y, samples[k, j])
        for r, k in enumerate([0, 3, 6, 9]):
            y = 198 + r*182 + i*71
            text(694, y+22, f'{k}   /   {title}', 18, accent)
            for j in range(5):
                tile(857+j*72, y, trajectory[j, k])
    text(695, 910, 'Each column on the left reuses one draw across all labels.', 16, muted)
    with destination.open('xb') as stream:
        canvas.save(stream, format='PNG')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    comparison(args.root, args.destination)
