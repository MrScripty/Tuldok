"""Compare learning rates with identical mini-batches and a fixed validation panel."""
import json
from pathlib import Path
import sys

import torch
from torch.nn import functional as F

from fit import Decoder, update
from tuldok_log import Logger


def sequences(count, seed):
    # A random token in [0, 128) predicts its partner in [128, 256).
    symbols = torch.randint(128, (count, 33), generator=torch.Generator().manual_seed(seed))
    return torch.stack((symbols, symbols + 128), dim=-1).flatten(1)[:, :65]


@torch.inference_mode()
def validate(model, tokens):
    model.eval()
    logits = model(tokens[:, :-1])
    loss = F.cross_entropy(logits.flatten(0, 1), tokens[:, 1:].reshape(-1))
    model.train()
    return loss.item()


def fit(settings, output, *, on_validation=None):
    torch.set_num_threads(1)
    torch.manual_seed(1729)
    model = Decoder()
    optimizer = torch.optim.AdamW(model.parameters(), lr=settings['rate'])
    train = sequences(240 * 16, 100)
    validation = sequences(64, 101)
    if set(map(tuple, train.tolist())).intersection(map(tuple, validation.tolist())):
        raise ValueError('The validation panel overlaps training.')
    with Logger(output) as log:
        for step, tokens in enumerate(train.split(16), 1):
            loss = update(model, optimizer, tokens, 'fp32')
            scores = {'val/loss': validate(model, validation)} if step % 20 == 0 else {}
            log.log(step, loss=loss, **scores)
            if scores and on_validation is not None:
                on_validation(step, scores['val/loss'])
    torch.save(model.state_dict(), output / 'weights.pt')
    return scores['val/loss']


if __name__ == '__main__':
    fit(json.loads(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]))
