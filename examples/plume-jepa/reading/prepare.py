"""Reconstruct the six A18 reading items without model outputs or author conclusions."""
import csv
import json
from pathlib import Path
from statistics import mean, stdev
import sys

from tuldok_project.uncertainty import _assess_margins


ROOT = Path(__file__).resolve().parents[3] / 'docs/research'
SEEDS = {
    'command': [1709, 1721, 1723, 1733, 1741, 1747, 1753, 1759, 1777, 1783, 1787, 1789],
    'conservation': [1601, 1607, 1609, 1613, 1619, 1621, 1627, 1637, 1657, 1663, 1667, 1669],
}
QUESTION = """Read a paired model comparison on one fixed panel. Give only one JSON object with these eight keys.
pairs and families are integers. shared is true if the two alternatives use the same trained weights per seed.
gain and protection are each "met", "missed" or "unknown". Require a primary improvement strictly greater than min_gain and a secondary loss strictly less than max_loss. Use the adverse ends of the two 95% intervals in the recorded better directions. Missing interval means unknown for that check.
joint is "met" if both pass, "unknown" if either is unknown, otherwise "missed".
sign is "negative", "positive", "uncertain" or "unknown" for the primary change interval. Use uncertain if it contains zero and unknown if unavailable.
mass_violation is "yes" if the separate mean absolute mass error exceeds 0.01, "no" otherwise or "unknown" when unmeasured. All numbers are in fractional units.
"""


def values(filename, selectors, column, seeds):
    result = {}
    with (ROOT / filename).open(newline='', encoding='utf-8') as source:
        for row in csv.DictReader(source):
            fields = dict(row)
            if 'subject' in row:
                fields['arm'], fields['seed'] = row['subject'].rsplit('-s', 1)
            if all(fields[k] == v for k, v in selectors.items()):
                seed = int(fields['seed'])
                if seed in result:
                    raise ValueError('Repeated seed')
                result[seed] = float(row[column])
    if sorted(result) != seeds:
        raise ValueError('Incomplete seed selection')
    return [result[s] for s in seeds]


def metric(name, low, high, better='lower'):
    return dict(name=name, better=better, interval=None if low is None else dict(low=low, high=high))


def measured(study, domain):
    seeds = SEEDS[study]
    command = study == 'command'
    first, second = ('rotated', 'paired') if command else ('raw-jepa', 'joint-jepa')

    def outcome(key):
        def arm(name):
            if command:
                return values('jepa-command-loss.csv', dict(arm=name, domain=domain), key, seeds)
            return values('jepa-conservation.csv', dict(arm=name), domain + '_' + key, seeds)

        differences = [y - x for x, y in zip(arm(first), arm(second), strict=True)]
        half = 2.200985160082949 * stdev(differences) / len(seeds)**0.5
        return metric(key, mean(differences) - half, mean(differences) + half)

    mass = None if command else mean(values('jepa-physics.csv', dict(arm=second, domain=domain),
                                            'absolute_mass', seeds))
    return dict(unit='fit' if command else 'within-fit', pairs=len(seeds), families=64,
                baseline=first, candidate=second, panel=domain, mean_absolute_mass_error=mass,
                primary=outcome('response' if command else 'density'),
                secondary=outcome('density' if command else 'front'),
                min_gain=0.005 if command else 0.010, max_loss=0.005)


def cases():
    yield 'commands', measured('command', 'sharp')
    yield 'projection', measured('conservation', 'sharp')
    yield 'sink', measured('conservation', 'sink')
    for name, unit, pairs, families, mass, primary, secondary in (
        ('ties', 'fit', 6, 96, 0.01, metric('error', -0.02, -0.01), metric('cost', -0.02, 0.005)),
        ('higher', 'within-fit', 9, 24, 0.03, metric('score', 0.02, 0.04, 'higher'),
         metric('quality', -0.02, -0.01, 'higher')),
        ('missing', 'fit', 5, 32, None, metric('error', None, None), metric('cost', -0.02, 0.001)),
    ):
        yield name, dict(unit=unit, pairs=pairs, families=families, baseline='A', candidate='B',
                         panel='synthetic', mean_absolute_mass_error=mass, primary=primary,
                         secondary=secondary, min_gain=0.010, max_loss=0.005)


def render(item, style):
    def panel(m):
        return dict(benchmark=dict(metric=dict(better=m['better'])), interval=m['interval'])

    data = dict(item, contrast='candidate_minus_baseline',
                design='same frozen weights per seed' if item['unit'] == 'within-fit' else 'separate fits per seed')
    if style != 'table':
        limits = _assess_margins(panel(item['primary']), panel(item['secondary']),
                                 data.pop('min_gain'), data.pop('max_loss'))
        data['margins'] = limits
        if style == 'checks':
            def check(bound, operator, limit):
                value = limits[bound]
                passed = None if value is None else (value > limits[limit] if operator == '>' else value < limits[limit])
                return dict(requirement=f'{bound} {operator} {limit}', passed=passed)
            data['gain'] = check('gain_lower', '>', 'min_gain')
            data['protection'] = check('loss_upper', '<', 'max_loss')
    return QUESTION + json.dumps(data, separators=(',', ':'), allow_nan=False)


if __name__ == '__main__':
    items = [dict(item=name, style=style, prompt=render(data, style))
             for name, data in cases() for style in ('table', 'margins', 'checks')]
    with Path(sys.argv[1]).open('x', encoding='utf-8') as out:
        json.dump(items, out, indent=2)
