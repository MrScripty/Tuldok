"""Held-out vision observations and controls."""
import numpy as np
import torch


def evaluate(module, net, cfg, out):
    adapt = isinstance(net, module.Adapter)
    x, tokens, labels = module.examples(128, torch.Generator().manual_seed(module.TEST_SEED), adapt)
    logits = net(x, tokens)
    if adapt:
        controls = {'frozen': net.base(x, tokens)}
        torch.testing.assert_close(logits, net.merged()(x, tokens), rtol=1e-5, atol=1e-5)
    else:
        controls = dict(no_image=net(torch.zeros_like(x), tokens), no_text=net(x, torch.zeros_like(tokens)))
    arrays = {key: value.numpy() for key, value in dict(accuracy=logits, **controls).items()}
    np.savez(out / 'queries.npz', labels=labels.numpy(), **arrays)
    return {f'scene-{i}': {k: float((a[i].argmax(1) == row).mean()) for k, a in arrays.items()}
            for i, row in enumerate(labels.numpy())}
