"""Check both W54 exports using explicit sine/cosine projection and the published W47 counts."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from case_overlap import PANELS
from tuldok_project.saved_products import verify


def output(path):
    products = verify(path)['products']
    if len(products) != 1 or products[0]['reference'] != 'steps/bands':
        raise ValueError('Choose a complete bands export.')
    return path/products[0]['run_id']


def basis(component):
    y, x = np.indices((24, 24)).reshape(2, -1)
    waves = []
    for i in range(-6, 7):
        for j in range(-6, 7):
            if (i == j == 0 and component == 'pattern') or ((i or j) and component == 'mean'):
                continue
            if i*i + j*j <= 36:
                phase = (2*np.pi/24)*(x*i + y*j)
                waves.extend([np.cos(phase), np.sin(phase)])
    return np.asarray(waves)/24


def project_field(fields, waves):
    matrix = fields.reshape(-1, 576)
    return ((matrix @ waves.T) @ waves).reshape(fields.shape)


def strength(fields):
    extended = np.pad(fields, ((0, 0), (1, 1), (1, 1)), mode='wrap')
    a = extended[:, :-2, 1:-1] - extended[:, 2:, 1:-1]
    b = extended[:, 1:-1, :-2] - extended[:, 1:-1, 2:]
    return .5*np.sqrt(a*a+b*b)


def check(left, right):
    np.testing.assert_allclose(left, right, rtol=1e-9, atol=1e-9, equal_nan=False)


def report_check(fits, record, learned):
    check(fits, record['dd_dj_jd_jj'])
    controls = fits if learned else fits[:, [3, 2, 1, 0]]
    gains = controls[:, :1]-controls
    differences = gains[:, 3]
    check(differences.mean(), record['gain'])
    check((differences-gains[:, 1]-gains[:, 2]).mean(), record['interaction'])
    check((differences > 0).sum(), record['positive'])
    for name, a, b in [('selected', 2, 1), ('other', 1, 2)]:
        early, late = gains[:, a], differences-gains[:, b]
        check(early.mean(), record[name+'_first'])
        check(late.mean(), record[name+'_second'])
        check(sum((early < 0) | (late < 0)), record[name+'_adverse'])
        check(sum((differences > 0) & (2*early > differences) & (2*late > differences)), record[name+'_fits'])
        passed = differences.mean() > 0 and all(2*x.mean() > differences.mean() for x in (early, late))
        check(passed, record[name+'_pass'])


def validate(project, study, replay, component):
    waves = basis(component)
    original, repeat = output(study), output(replay)
    report, other = [json.loads((p/'report.json').read_bytes())[component] for p in (original, repeat)]
    published = Path(__file__).resolve().parents[2]/'docs/research/jepa-case-overlap.csv'
    with published.open() as source:
        counts = {(r['cohort'], r['width'], int(r['seed'])): int(r['gradient_routes']) for r in csv.DictReader(source)}
    checked = 0
    with np.load(original/'errors.npz') as scores, np.load(repeat/'errors.npz') as again:
        for cohort, (start, seeds, _) in PANELS.items():
            for archive in (scores, again):
                np.testing.assert_array_equal(archive[cohort+'/seeds'], seeds)
                np.testing.assert_array_equal(archive[cohort+'/ids'], np.arange(start, start+64))
            with np.load(project/'code/inputs'/(cohort+'.npz')) as fields:
                np.testing.assert_array_equal(fields['seeds'], seeds)
                np.testing.assert_array_equal(fields['ids'], np.arange(start, start+64))
                for width in ('sharp', 'ordinary'):
                    gaps = {}
                    for route in ('learned', 'via_density', 'density'):
                        truth = fields[width]
                        if route != 'density':
                            truth = strength(truth)
                        key = f'{component}/{cohort}/{width}/{route}'
                        check(scores[key], again[key])
                        expected = []
                        for seed in seeds:
                            method = 'magnitude' if route == 'learned' else 'density'
                            prefix = f'{width}/{seed}/{method}/'
                            donors = [fields[prefix+name] for name in ('direct', 'jepa')]
                            broad = [project_field(x, waves) for x in donors]
                            cells = []
                            for low in broad:
                                for raw, smooth in zip(donors, broad, strict=True):
                                    hybrid = low + (raw-smooth)
                                    if route == 'via_density':
                                        hybrid = strength(hybrid)
                                    cells.append(np.sqrt(((hybrid-truth)**2).sum((1, 2))/(truth**2).sum((1, 2))))
                            expected.append(cells)
                        expected = np.asarray(expected).reshape(len(seeds), 4, 64, 2)
                        check(expected, scores[key])
                        if route == 'via_density' and component == 'mean':
                            check(expected[:, 1], expected[:, 3])
                            check(expected[:, 2], expected[:, 0])
                            expected[:, 1] = expected[:, 3]
                            expected[:, 2] = expected[:, 0]
                        checked += expected.size
                        for result in (report, other):
                            check(result[cohort]['seeds'], seeds)
                            report_check(expected.mean(axis=(2, 3)), result[cohort][width][route], route == 'learned')
                        gaps[route] = (expected[:, 3]-expected[:, 0]).mean(axis=2)
                    actual = ((gaps['learned'] < 0) & (gaps['via_density'] > 0)).sum(axis=1)
                    check(actual, [counts[cohort, width, seed] for seed in seeds])
    for band in ('selected', 'other'):
        passed = all(report[c]['sharp'][r][band+'_pass'] for c in PANELS for r in ('learned', 'via_density'))
        check(passed, report[band])
        check(passed, other[band])
    print(f'{component} checked {checked} errors per export and {len(counts)} original reversal counts.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('project', 'study', 'replay'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    for component in ('broad', 'mean', 'pattern'):
        validate(args.project, args.study, args.replay, component)
