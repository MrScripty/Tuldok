"""Account for the observed endpoint error along a saved plume forecast."""
import torch

from verify import require
from simulate import FORK, STEPS
from transport import DIRECTIONS


def _move(field, weights, scatter, *, transpose=False):
    # Transposing reverses every edge and exchanges source and destination weights.
    stay, *moves = weights.unbind(-1)
    result = stay * field
    for weight, (shift, axis) in zip(moves, DIRECTIONS, strict=True):
        offset = -shift if transpose else shift
        if scatter != transpose:
            result += (weight * field).roll(offset, axis)
        else:
            result += weight * field.roll(offset, axis)
    return result


@torch.inference_mode()
def guided_routes(model, truth, commands, free, *, windows=False):
    """Reuse the teacher's routing weights but transport each rollout's own density."""
    require(truth.ndim == 4 and truth.shape[1] == STEPS + 1 and truth[:, 1:].shape == free.shape
            and commands.shape == free.shape + (2,), 'Expected a complete forecast and commands.')
    require(all(torch.isfinite(t).all() for t in (truth, commands, free)), 'Expected finite routing inputs.')
    full = truth[:, 0]
    suffix = free[:, FORK - 1]
    forced, captured = [], []
    releases = {}
    window = suffix
    if windows:
        require(STEPS % FORK == 0, 'Expected whole fork-length windows.')
    with model.net.register_forward_hook(lambda net, inputs, logits: captured.append(logits)):
        for k, action in enumerate(commands.unbind(1)):
            forced.append(model(truth[:, k], action))
            weights = captured.pop().float().softmax(-1)
            full = _move(full, weights, model.scatter)
            if k + 1 == FORK:
                prefix = full
            if k >= FORK:
                suffix = _move(suffix, weights, model.scatter)
            if windows and k >= FORK:
                window = _move(window, weights, model.scatter)
                if (k + 1) % FORK == 0:
                    releases[k + 1] = window
                    # The next intervention starts from the unmodified forecast.
                    window = free[:, k]
    # Resume ordinary feedback at the fork from the guided prefix.
    for action in commands[:, FORK:].unbind(1):
        prefix = model(prefix, action)
    endpoints = dict(prefix=prefix, suffix=suffix, full=full)
    if windows:
        endpoints[f'1-{FORK}'] = prefix
        for stop, field in releases.items():
            for action in commands[:, stop:].unbind(1):
                field = model(field, action)
            endpoints[f'{stop - FORK + 1}-{stop}'] = field
    require(all(torch.isfinite(t).all() for t in endpoints.values()), 'Nonfinite guided endpoint.')
    return torch.stack(forced, dim=1), endpoints


@torch.inference_mode()
def endpoint_trace(model, reference, forecast, actions):
    """Project signed one-step and routing errors onto the final relative L2 direction."""
    require(reference.shape == forecast.shape == (len(reference), 2, 49, 24, 24)
            and actions.shape == reference[:, :, 1:].shape + (2,) and len(reference),
            'Expected complete paired forecasts and commands.')
    truth, saved, commands = (torch.from_numpy(x).flatten(0, 1) for x in (reference, forecast, actions))
    require(torch.equal(truth[:, 0], saved[:, 0]), 'The initial fields differ.')
    require(all(x.dtype == torch.float32 and torch.isfinite(x).all() for x in (truth, saved, commands)),
            'Expected finite FP32 fields and commands.')
    target = truth[:, -1].double()
    error = saved[:, -1] - target
    scale = target.norm(dim=(1, 2))
    length = error.norm(dim=(1, 2))
    require((scale > 0).all(), 'Relative error is undefined for a zero endpoint.')
    # Perfect forecasts have no final error direction. Still verify their whole history.
    direction = error / (scale * length.masked_fill(length == 0, 1))[:, None, None]
    captured = []

    def capture(net, inputs, logits):
        captured.append(logits.float().softmax(-1).double())

    terms = torch.empty((len(saved), 3, 48), dtype=torch.float64)
    with model.net.register_forward_hook(capture):
        for k in reversed(range(48)):
            previous, actual = saved[:, k], truth[:, k]
            expected = model(previous, commands[:, k])
            require((expected - saved[:, k+1]).abs().max() < 1e-5,
                    f'Model replay differs from the saved forecast at step {k+1}.')
            model(actual, commands[:, k])
            free, forced = captured
            captured.clear()
            local = _move(actual, forced, model.scatter) - truth[:, k+1]
            routing = _move(actual, free - forced, model.scatter)
            residual = saved[:, k+1] - _move(previous, free, model.scatter)
            for i, term in enumerate((local, routing, residual)):
                terms[:, i, k] = (term * direction).sum((1, 2))
            direction = _move(direction, free, model.scatter, transpose=True)
    require((terms[:, 2].abs().sum(1) < 1e-5).all()
            and ((terms.sum((1, 2)) - length / scale).abs() < 1e-9).all(),
            'The projected terms do not explain the recorded endpoint error.')
    rows = [dict(local=a, routing=b, residual=c) if size else None
            for (a, b, c), size in zip(terms.tolist(), length.tolist(), strict=True)]
    return [rows[i:i+2] for i in range(0, len(rows), 2)]
