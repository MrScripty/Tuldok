"""Focused checks on the imported training split and the classifier's fitted probabilities."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np

import classify


def check(data, output):
    examples = list(classify.messages(data))
    labels = {label for _, label, _ in examples}
    if labels != {'billing', 'delivery', 'access'} or any(not words for _, _, words in examples):
        raise ValueError('Check the training labels and empty feature vectors.')
    with tempfile.TemporaryDirectory(dir=output) as temp:
        root = Path(temp)
        (root / 'settings.json').write_text('{"smoothing": 1}')
        classify.fit(data, root, root / 'settings.json')
        model = json.loads((root / 'model.json').read_text())
        np.testing.assert_allclose(np.exp(model['log_prior']), [1 / 3] * 3)
        np.testing.assert_allclose(np.exp(model['log_likelihood']).sum(axis=1), 1)
        # Check a single conditional probability against the raw training messages.
        billing = [words for _, label, words in examples if label == 'billing']
        expected = (1 + sum(words['invoice'] for words in billing)) / (
            len(model['words']) + sum(sum(words.values()) for words in billing))
        row = model['log_likelihood'][model['labels'].index('billing')]
        np.testing.assert_allclose(np.exp(row[model['words'].index('invoice')]), expected)
    classify.write(output / 'checks.json', {'examples': len(examples), 'classes': len(labels),
                                             'invoice_given_billing': expected})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    check(args.data, args.output)
