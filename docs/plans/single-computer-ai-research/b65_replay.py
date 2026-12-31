"""Count readout reversals by command for the twelve existing W19 pairs."""
import argparse
import csv
from itertools import combinations
from math import fsum
import sys

from tuldok_project import v1


def count(panel):
    before = [row['gap'] for row in panel['before']['by_seed']]
    after = [row['gap'] for row in panel['after']['by_seed']]
    return sum(fsum(before[i] for i in subset) < 0 < fsum(after[i] for i in subset)
               for subset in combinations(range(12), 6))


def read(project, directory):
    for width in ('ordinary', 'sharp'):
        result = v1.compare_saved_conditions(
            project, directory, 'test', width, arms=('objective', 'direct', 'jepa'),
            change=('method', 'magnitude', 'density'), split=('future', 'continue', 'turn'),
            all_cases=True)
        if len(result['pairs']) != 12 or result['cases'] != 64 or result['better'] != 'lower':
            raise ValueError('Expected the W19 replication')
        for case in result['case_details']:
            row = dict(panel=width, family=case['case'])
            for panel in [case['pooled'], *case['levels']]:
                key = panel.get('level', 'pooled')
                row[key] = count(panel)
                row[key+'_magnitude'] = round(100*panel['before']['gap'], 6)
                row[key+'_derived'] = round(100*panel['after']['gap'], 6)
            yield row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('directory')
    args = parser.parse_args()
    data = list(read(args.project, args.directory))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(data[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(data)
