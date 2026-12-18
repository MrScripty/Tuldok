"""Recreate the five withheld definitions in disposable Lab checkouts. No execution."""
import json
from pathlib import Path
import subprocess
import sys


PROJECT = Path('projects/surrogate-lab')
BENCHMARKS = PROJECT / 'benchmarks'
EXAMPLES = {
    'l1c21': ('30c05a4cd', 'equal-validation-original', [
        ('equal-validation-half', 'Equal duration validation · 64 half steps', ['original=half'], None),
        ('equal-final-original', 'Equal duration final · 32 original steps', ['validation=final'], 16),
        ('equal-final-half', 'Equal duration final · 64 half steps', ['validation=final', 'original=half'], 16),
    ]),
    'l3c21': ('305fa17d7', 'equal-duration-validation-original', [
        ('equal-duration-validation-matched', 'Equal-duration wave endpoints · validation-matched',
         ['validation-original=validation-matched'], 8),
        ('equal-duration-final', 'Equal-duration wave endpoints · final', ['validation-original=final'], 32),
    ]),
}


def tokens(raw):
    # Keep numbers distinct from both strings and other spellings of the same value.
    def number(token):
        return ('number', token)
    return json.loads(raw, parse_int=number, parse_float=number)


def check(cohort):
    revision, parent, edits = EXAMPLES[cohort]
    source = BENCHMARKS / (parent + '.json')
    baseline = source.read_bytes()
    assert baseline == subprocess.check_output(['git', 'show', f'{revision}:{source}'])
    assert json.loads(subprocess.check_output(['tu', 'runs', PROJECT, '--json'])) == []
    for name, title, pairs, count in edits:
        path = BENCHMARKS / (name + '.json')
        assert not path.exists(), path
        args = ['tu', 'vary', PROJECT, 'benchmarks/' + parent, name, '--title', title]
        for pair in pairs:
            args.extend(['--replace', pair])
        if count is not None:
            args.extend(['--cases', str(count)])
        proposal = subprocess.check_output([*args, '--preview'])
        assert not path.exists(), path
        saved = subprocess.check_output(['tu', 'vary', PROJECT, '--from-preview', '-', '--save-only'], input=proposal)
        assert json.loads(saved) == json.loads(proposal)
        assert path.read_text() == json.loads(saved)['text']
        expected = subprocess.check_output(['git', 'show', f'{revision}:{path}'])
        assert tokens(path.read_bytes()) == tokens(expected), path
        assert source.read_bytes() == baseline
        assert json.loads(subprocess.check_output(['tu', 'runs', PROJECT, '--json'])) == []
        print(name, len(expected.splitlines()), 'original lines,', len(json.loads(saved)['changes']), 'edits')


if __name__ == '__main__':
    check(sys.argv[1])
