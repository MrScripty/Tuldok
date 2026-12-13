"""A small CPU experiment in routing short service requests by intent."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re

import numpy as np


def messages(data):
    """The first column is the hand-authored target. Only the second enters the feature vector."""
    for line in (data / 'records.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        label, text = row['text'].split('\t', 1)
        yield row['id'], label, Counter(re.findall('[a-z]+', text.lower()))


def write(path, value):
    path.write_text(json.dumps(value, allow_nan=False, indent=2) + '\n', encoding='utf-8')


def fit(data, output, settings):
    alpha = json.loads(settings.read_text())['smoothing']
    if not 0 < alpha < float('inf'):
        raise ValueError('Smoothing must be finite and positive.')
    rows = list(messages(data))
    labels = sorted({label for _, label, _ in rows})
    vocab = sorted({word for _, _, counts in rows for word in counts})
    if len(labels) < 2 or not vocab:
        raise ValueError('Training requires at least two classes and a nonempty vocabulary.')
    counts = np.full((len(labels), len(vocab)), alpha, dtype=np.float64)
    priors = np.zeros(len(labels))
    for i, (_, label, words) in enumerate(rows, 1):
        target = labels.index(label)
        priors[target] += 1
        counts[target] += [words[word] for word in vocab]
        print(json.dumps({'format': 'tuldok_progress_v1', 'stage': 'fit', 'completed': i,
                          'total': len(rows), 'metrics': {'classes_seen': int(np.count_nonzero(priors))}}))
    weights = np.log(counts / counts.sum(axis=1, keepdims=True))
    write(output / 'model.json', {'labels': labels, 'words': vocab, 'log_prior': np.log(priors / len(rows)).tolist(),
                                  'log_likelihood': weights.tolist()})


def evaluate(data, output, model, benchmark, subject):
    fitted = json.loads(model.read_text())
    labels, vocab = fitted['labels'], fitted['words']
    values, predictions = [], []
    for record, target, words in messages(data):
        features = np.array([words[word] for word in vocab])
        scores = fitted['log_prior'] + np.asarray(fitted['log_likelihood']) @ features
        log_p = scores - np.logaddexp.reduce(scores)
        guess = labels[int(np.argmax(scores))]
        loss = float(-log_p[labels.index(target)])
        values.append({'case': record, 'metric': 'log_loss', 'value': loss})
        predictions.append({'case': record, 'target': target, 'prediction': guess, 'log_loss': loss})
    write(output / 'predictions.json', predictions)
    write(output / 'values.json', {'format': 'tuldok_results_v1', 'benchmark': benchmark, 'subject': subject,
                                  'commit': os.environ.get('TULDOK_SNAPSHOT_COMMIT', ''),
                                  'produced': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                  'values': values})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['fit', 'evaluate'])
    parser.add_argument('--data', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--settings', type=Path)
    parser.add_argument('--model', type=Path)
    parser.add_argument('--benchmark')
    parser.add_argument('--subject')
    args = parser.parse_args()
    if args.action == 'fit':
        if not args.settings:
            parser.error('fit requires --settings')
        fit(args.data, args.out, args.settings)
    else:
        if not all((args.model, args.benchmark, args.subject)):
            parser.error('evaluate requires --model, --benchmark and --subject')
        evaluate(args.data, args.out, args.model, args.benchmark, args.subject)


if __name__ == '__main__':
    main()
