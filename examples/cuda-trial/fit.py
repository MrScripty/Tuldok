"""Can an attention head read the symbol at a requested position?"""
import argparse
import csv
import os
from pathlib import Path
import random

import torch
from torch import nn

SYMBOLS = 16
WIDTH = 32
SEED = 17


def examples():
    rng = random.Random(SEED)
    seen = set()
    rows = []
    while len(rows) < 8192 + 256:
        sequence = tuple(rng.sample(range(SYMBOLS), SYMBOLS))
        if sequence not in seen:
            seen.add(sequence)
            rows.append((sequence, rng.randrange(SYMBOLS)))
    return rows[:8192], rows[8192:]


def train(device, positions):
    torch.manual_seed(SEED)
    training, validation = examples()
    sequences, indices = zip(*(training + validation))
    queries = torch.tensor(indices, device=device)
    symbols = torch.tensor(sequences, device=device)
    targets = symbols.gather(1, queries[:, None]).squeeze(1)
    values = nn.functional.one_hot(symbols, SYMBOLS).float()

    # Each query asks for one slot. With the keys masked, attention
    # sees the same bag of symbols in every example.
    query = nn.Embedding(SYMBOLS, WIDTH).to(device)
    keys = nn.Parameter(torch.randn(SYMBOLS, WIDTH).to(device))
    optimizer = torch.optim.AdamW([query.weight, keys], lr=0.05)

    def predict(batch):
        scores = query(queries[batch]) @ (keys * float(positions)).T
        attention = (scores / WIDTH**0.5).softmax(dim=-1)
        pooled = (attention.unsqueeze(-1) * values[batch]).sum(dim=1)
        return pooled

    for start in range(0, len(training), 64):
        batch = slice(start, start + 64)
        optimizer.zero_grad()
        nn.functional.nll_loss(predict(batch).log(), targets[batch]).backward()
        optimizer.step()

    with torch.no_grad():
        held_out = slice(len(training), None)
        confidence, predictions = predict(held_out).max(dim=-1)
        return list(zip(range(len(validation)), targets[held_out].tolist(),
                        predictions.tolist(), confidence.tolist(), strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=['cpu', 'cuda'], required=True)
    parser.add_argument('--positions', choices=['on', 'off'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    rows = train(args.device, args.positions == 'on')
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / 'cases.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['case', 'truth', 'prediction', 'confidence'])
        writer.writerows(rows)
    correct = sum(truth == prediction for _, truth, prediction, _ in rows)
    print(f'{correct}/{len(rows)} correct on validation')


if __name__ == '__main__':
    main()
