"""Boundary and refusal checks. Supply a trusted R14 archive as the only argument."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

import d14_exposure as audit


def boundaries():
    test = TestCase()
    phrase = ('a', 'b', 'c')
    for length in (128, 512):
        for gap in range(length - 8, length + 2):
            raw = b' ' * gap + b'a b c ' + b' ' * length
            occurrences, replay, _ = audit.index([raw], {phrase})
            for target in [0, 1]:
                result = audit.selected((occurrences, replay), length, {0}, target)
                # First byte follows BOS. The phrase needs five bytes.
                test.assertEqual(phrase in result, gap + 6 <= length + target)
    occurrences, replay, _ = audit.index([b'a b', b'c d'], {phrase})
    test.assertFalse(occurrences)
    test.assertFalse(replay)
    test.assertEqual(audit.spans(' Ａ Straße é'.encode(), 0), [('a', 1, 4), ('strasse', 5, 12), ('é', 13, 15)])


def damage(root, work):
    test = TestCase()
    audit.retained(root)
    checks = root / 'SHA256SUMS'
    shutil.copyfile(checks, work / checks.name)
    for line in checks.read_text().splitlines():
        name = line.split('  ', 1)[1]
        if name.startswith(('./outputs/', './attempts/')) and Path(name).name in {
                'products.json', 'trace.jsonl', 'continuation.json', 'validation.npz', 'train.bin', 'results.json'}:
            (work / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / name, work / name)
    packed, _, _ = audit.retained(work)
    changed = next((work / 'attempts').glob('*/output/trace.jsonl'))
    data = bytearray(changed.read_bytes())
    data[26] ^= 1
    changed.write_bytes(data)
    with test.assertRaisesRegex(ValueError, 'trace.jsonl'):
        audit.retained(work)
    study = audit.read(audit.PLAN / 'l3-results.json')
    study['identical']['fits']['span-local-s17']['schedule'] = '0' * 64
    with test.assertRaisesRegex(ValueError, 'L3 schedule'):
        list(audit.long_schedules(packed / 'train.bin', study))


if __name__ == '__main__':
    boundaries()
    with TemporaryDirectory() as tmp:
        damage(Path(sys.argv[1]), Path(tmp))
    print('Context boundaries, documents, UTF-8 and both damage refusals passed.')
