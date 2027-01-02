"""Opt-in diagnostics inside trusted PyTorch scripts. Return plain numbers, never live tensors."""
from contextlib import contextmanager, ExitStack
import math
import threading
import time

VALUES = 4_194_304
KEYS = 4096
SELECTIONS = 16


def _scheduler_sample():
    try:
        with open('/proc/thread-self/schedstat', 'rb') as source:
            runtime, waiting, slices = map(int, source.read(128).split())
    except (OSError, ValueError):
        return None
    if runtime <= 0 or waiting < 0 or slices < 0:
        return None
    return runtime, waiting, slices


@contextmanager
def host_timing():
    """Measure elapsed, calling-thread CPU and recorded runnable wait in seconds.

    Use one synchronous region on the same thread. Pass the resulting
    scalars to Logger.log after the block. No device synchronization.
    """
    reading = {}
    owner = threading.get_native_id()
    before = _scheduler_sample()
    start = time.perf_counter_ns()
    cpu = time.thread_time_ns()
    yield reading
    if threading.get_native_id() != owner:
        raise ValueError("Start and finish host timing on the same thread.")
    reading['host_thread_s'] = (time.thread_time_ns() - cpu) / 1e9
    reading['host_elapsed_s'] = (time.perf_counter_ns() - start) / 1e9
    after = _scheduler_sample()
    reading['host_runnable_s'] = None
    if before and after and all(a >= b for a, b in zip(after, before)):
        reading['host_runnable_s'] = (after[1] - before[1]) / 1e9


def _values(tensor, limit=VALUES):
    import torch
    if (not isinstance(tensor, torch.Tensor) or tensor.layout != torch.strided
            or not tensor.is_floating_point() or not 0 < tensor.numel() <= limit):
        raise ValueError(f'Choose a dense floating-point tensor with 1 to {limit} values.')
    return tensor.detach().to(dtype=torch.float64)


def summary(tensor):
    """Measure a single dense tensor, reducing in FP64 without recording autograd history."""
    values = _values(tensor)
    norm = values.norm().item()
    mean = values.mean().item()
    if not (math.isfinite(norm) and math.isfinite(mean)):
        raise ValueError('Nonfinite tensor or reduction overflow.')
    return dict(shape=list(tensor.shape), dtype=str(tensor.dtype).removeprefix('torch.'),
                mean=mean, l2=norm, rms=norm / math.sqrt(values.numel()), maximum_absolute=values.abs().max().item())


def _direction(values):
    # Squaring a tiny residual directly can erase its direction even in FP64.
    scale = values.abs().max().item()
    if not scale:
        return 0., None
    scaled = values / scale
    norm = scaled.norm().item()
    return scale * norm, scaled / norm


def paired_error(prediction, target, *, regions=None):
    """Split one pair's relative squared error into midpoint and response contributions.

    Outcome order must match on axis zero. All remaining axes form a single field.
    Use one call per case to give cases equal weight regardless of target energy.
    Optional int64 site labels 0..15 partition contributions to the same field totals.
    """
    x, y = _values(prediction), _values(target)
    if x.ndim < 2 or x.size(0) != 2 or x.shape != y.shape or x.is_meta or x.device != y.device:
        raise ValueError('Use two matching outcomes per tensor on one device.')
    scale = y.abs().max().item()
    if not scale or not math.isfinite(scale):
        raise ValueError('Expected finite targets with positive energy.')
    # A power of two preserves close FP64 values that dividing by the maximum can merge.
    scale = math.ldexp(1., math.frexp(scale)[1] - 1)
    different = not y[0].equal(y[1])
    x, y = x.reshape(2, -1) / scale, y.reshape(2, -1) / scale
    energy = y.square().sum() / 2
    a, b = x - y
    midpoint, response = (a + b) / 2, (a - b) / 2
    values = dict(shared=(midpoint.square().sum() / energy).item(),
                  response=(response.square().sum() / energy).item(),
                  total=((a.square() + b.square()).sum() / (2 * energy)).item())
    length, axis = _direction((y[0] - y[1]) / 2)
    if axis is None:
        if different:
            raise ValueError('Target response underflows at this field scale.')
        values.update(gain=None, off_axis=None)
    else:
        along = response @ axis
        values.update(gain=(((x[0] - x[1]) / 2 @ axis) / length).item(),
                      off_axis=((response - along * axis).square().sum() / energy).item())
    if not all(v is None or math.isfinite(v) for v in values.values()):
        raise ValueError('Nonfinite paired prediction or reduction overflow.')
    if regions is not None:
        import torch
        if (not isinstance(regions, torch.Tensor) or regions.layout != torch.strided
                or regions.dtype != torch.int64 or regions.shape != target.shape[1:]
                or regions.device != y.device or regions.min().item() < 0 or regions.max().item() >= SELECTIONS):
            raise ValueError('Use one int64 region label from 0 to 15 per site on the same device.')
        labels = regions.flatten()
        # Keep the pair denominator even for sites with zero target energy.
        terms = torch.stack([((y[0]-y[1])/2).square(), midpoint.square(), response.square()])
        parts = []
        for label, count in enumerate(labels.bincount().tolist()):
            if count:
                mask = labels == label
                signal, shared, change = (terms[:, mask].sum(1) / energy).tolist()
                parts.append(dict(region=label, sites=count, signal=signal, shared=shared,
                                  response=change, total=shared+change))
        values['regions'] = parts
    return dict(sites=a.numel(), **values)


def periodic_displacement(fields, *, min_concentration):
    """Shortest signed shift of each axis's circular center, from fields[0] to fields[1].

    One pair of periodic scalar fields in tensor axis order. Signed inputs
    keep their signs. Normalize each first harmonic by absolute mass.
    """
    import torch
    pair = _values(fields)
    if (pair.is_meta or not 2 <= pair.ndim <= 4 or pair.size(0) != 2
            or any(n < 3 for n in pair.shape[1:])):
        raise ValueError('Choose two periodic fields with 1 to 3 axes of at least three cells each.')
    if (type(min_concentration) not in (int, float) or not 1e-12 <= min_concentration <= 1):
        raise ValueError('Choose a minimum concentration from 1e-12 to 1.')
    peaks = pair.abs().flatten(1).amax(1)
    if not peaks.isfinite().all():
        raise ValueError('Expected finite fields.')
    scaled = pair / peaks.masked_fill(peaks == 0, 1).view(2, *([1]*(pair.ndim-1)))
    masses = scaled.abs().flatten(1).sum(1).tolist()
    axes = []
    for i, size in enumerate(pair.shape[1:], 1):
        # Project onto this axis first. Only two one-dimensional profiles need trigonometry.
        profiles = scaled.movedim(i, 1).reshape(2, size, -1).sum(2)
        angle = torch.arange(size, device=pair.device, dtype=torch.float64) * (math.tau/size)
        real = (profiles * angle.cos()).sum(1).tolist()
        imag = (profiles * angle.sin()).sum(1).tolist()
        concentration = [min(1., math.hypot(x, y)/m) if m else None
                         for x, y, m in zip(real, imag, masses)]
        cells = None
        if None in concentration:
            state = 'empty'
        elif min(concentration) < min_concentration:
            state = 'weak'
        else:
            delta = math.remainder(math.atan2(imag[1], real[1]) - math.atan2(imag[0], real[0]), math.tau)
            if math.pi - abs(delta) <= 1e-12:
                state = 'half-period'
            else:
                state, cells = 'measured', size*delta/math.tau
        axes.append(dict(size=size, concentration=concentration, state=state, cells=cells))
    return dict(axes=axes)


def readout_error(prediction, reference, target, weight, *, bias=None):
    """Decompose scalar linear readout MSE over sites. The last axis holds features.

    The projected feature residual and reference reconstruction residual can
    reinforce or cancel each other. Their signed cross term is included twice.
    """
    x, ref, y, w = map(_values, (prediction, reference, target, weight))
    if (x.ndim < 2 or x.shape != ref.shape or y.shape != x.shape[:-1] or w.shape != x.shape[-1:]
            or x.is_meta or not x.device == ref.device == y.device == w.device):
        raise ValueError('Use matching feature tensors, one target per site and one weight vector on one device.')
    offset = 0.
    if bias is not None:
        offset = _values(bias, 1)
        if offset.ndim or offset.device != x.device:
            raise ValueError('Use a scalar bias on the feature device.')

    residual = x - ref
    projected = residual @ w
    reconstruction = ref @ w + offset - y
    output = x @ w + offset - y
    feature_norm, errors = _direction(residual)
    weight_norm, direction = _direction(w)
    values = dict(feature_rms=feature_norm / math.sqrt(x.numel()), weight_l2=weight_norm,
                  projected_mse=projected.square().mean().item(), reference_mse=reconstruction.square().mean().item(),
                  interaction=2 * (projected * reconstruction).mean().item(), output_mse=output.square().mean().item())
    if not all(math.isfinite(value) for value in values.values()):
        raise ValueError('Nonfinite readout or reduction overflow.')
    fraction = None
    if errors is not None and direction is not None:
        fraction = min((errors @ direction).square().sum().item(), 1.)
    return dict(sites=y.numel(), features=w.numel(), aligned_fraction=fraction, **values)


def attention_row(query, keys, allowed):
    """Reconstruct one standard scaled dot-product distribution before dropout, with an explicit key mask."""
    import torch
    q, k = _values(query, VALUES // KEYS), _values(keys)
    if (q.ndim != 1 or k.ndim != 2 or k.shape[1] != q.numel() or k.shape[0] > KEYS
            or not isinstance(allowed, torch.Tensor) or allowed.dtype != torch.bool
            or allowed.shape != (k.shape[0],) or allowed.device != q.device or k.device != q.device
            or not allowed.any().item()):
        raise ValueError('Use a query vector, 1 to 4096 matching keys and a nonempty boolean mask on one device.')
    scores = (k @ q) / math.sqrt(q.numel())
    if not scores.isfinite().all().item():
        raise ValueError('Nonfinite attention score.')
    probabilities = scores.masked_fill(~allowed, -math.inf).softmax(0)
    return dict(weights=probabilities.tolist(), allowed=int(allowed.sum().item()),
                entropy_nats=torch.special.entr(probabilities).sum().item())


def _select(names, available):
    if (not isinstance(names, (tuple, list)) or len(names) > SELECTIONS
            or any(not isinstance(name, str) or name not in available for name in names)
            or len(set(names)) != len(names)):
        raise ValueError(f'Select up to {SELECTIONS} distinct existing names.')
    return {key: available[key] for key in names}


@contextmanager
def observe_update(model, optimizer, *, modules, parameters):
    """Observe exactly one optimizer step. Modules must each run once and return a single tensor.

    The gradient is the value presented to the optimizer after any clipping or unscaling.
    Optimizer statistics cover Adam moments when present, after the step. Use eager mode
    and call backward before step, without closures. No parameter values leave the context.
    """
    selected = _select(modules, dict(model.named_modules()))
    params = _select(parameters, dict(model.named_parameters()))
    if not params or sum(p.numel() for p in params.values()) > VALUES:
        raise ValueError(f'Select parameters with a combined size of 1 to {VALUES} values.')
    groups = {id(p): group for group in optimizer.param_groups for p in group['params']}
    if any(id(p) not in groups for p in params.values()):
        raise ValueError('Every selected parameter must belong to the optimizer.')
    before, rows, outputs = {}, {}, {}

    def capture(name):
        def observe(module, inputs, output):
            if name in outputs:
                raise ValueError(f'Module {name!r} ran more than once.')
            outputs[name] = summary(output)
        return observe

    def pre_step(opt, args, kwargs):
        if rows or len(args) > 1 or kwargs.get('closure') is not None:
            raise ValueError('Observe one optimizer step without a closure.')
        for name, p in params.items():
            lr = float(groups[id(p)]['lr'])
            if p.grad is None or not math.isfinite(lr):
                raise ValueError(f'Expected a gradient and finite learning rate for {name}.')
            before[name] = p.detach().clone()
            rows[name] = dict(before=summary(p), gradient=summary(p.grad), lr=lr)

    def post_step(opt, args, kwargs):
        for name, p in params.items():
            state = opt.state.get(p, {})
            stats = {key: summary(state[key]) for key in ('exp_avg', 'exp_avg_sq') if key in state}
            if 'step' in state:
                value = float(state['step'])
                if not value.is_integer() or not 0 <= value < 2**53:
                    raise ValueError('Expected an exact, nonnegative optimizer step.')
                stats['step'] = int(value)
            rows[name].update(delta=summary(_values(p) - _values(before.pop(name))), optimizer=stats)

    with ExitStack() as hooks:
        for name, module in selected.items():
            hooks.callback(module.register_forward_hook(capture(name)).remove)
        hooks.callback(optimizer.register_step_pre_hook(pre_step).remove)
        hooks.callback(optimizer.register_step_post_hook(post_step).remove)
        report = {}
        yield report
        if before or rows.keys() != params.keys() or outputs.keys() != selected.keys():
            raise ValueError('Expected one completed step and one output per selected module.')
        report.update(optimizer=type(optimizer).__name__, parameters=rows, activations=outputs)


def step_effects(before, *, neither, first, second, both):
    """Measure two loss removals across matched, independently stored parameter snapshots.

    Supply the pre-step weights and four one-step results from that same state.
    Neither uses zero gradients. First and second retain only their respective
    loss. Both is the actual update. The trainer owns restoration and clipping.
    """
    from collections.abc import Mapping
    import torch

    snapshots = before, neither, first, second, both
    if (not all(isinstance(state, Mapping) for state in snapshots)
            or not 1 <= len(before) <= SELECTIONS
            or not all(isinstance(key, str) and key for key in before)
            or any(state.keys() != before.keys() for state in snapshots)):
        raise ValueError(f'Supply the same 1 to {SELECTIONS} named parameters in each snapshot.')
    size = 0
    for name, base in before.items():
        group = [state[name] for state in snapshots]
        if not all(isinstance(t, torch.Tensor) and t.layout == torch.strided and t.is_floating_point()
                   and not t.is_meta and t.shape == base.shape and t.dtype == base.dtype and t.device == base.device
                   and t.numel() > 0 for t in group):
            raise ValueError(f'Use matching dense floating-point tensors on one device for {name}.')
        if len({t.untyped_storage().data_ptr() for t in group}) != len(group):
            raise ValueError(f'Clone {name} separately in each snapshot before the next update.')
        size += base.numel()
    if size > VALUES:
        raise ValueError(f'Select at most {VALUES} values per snapshot.')

    def measure(key):
        old, zero, a, b, joint = (_values(state[key]) for state in snapshots)
        x, u = _direction(joint - b)
        y, v = _direction(joint - a)
        cosine = (u * v).sum().item() if u is not None and v is not None else 0.
        return (x, y, cosine, _direction(joint - old)[0], _direction(zero - old)[0],
                _direction((joint - b) - (a - zero))[0])

    parts = [measure(name) for name in before]
    if not all(math.isfinite(x) for part in parts for x in part):
        raise ValueError('Nonfinite parameter or reduction overflow.')
    x, y, update, zero, interaction = (math.hypot(*[row[i] for row in parts]) for i in (0, 1, 3, 4, 5))
    if not all(map(math.isfinite, (x, y, update, zero, interaction))):
        raise ValueError('Combined step norm exceeds the supported range.')
    cosine = None
    if x and y:
        # Normalize before multiplication to retain directions of very small or large updates.
        dot = math.fsum((part[0] / x) * (part[1] / y) * part[2] for part in parts)
        cosine = max(-1., min(1., dot))
    return dict(values=size, update_l2=update, zero_l2=zero, first_removal_l2=x,
                second_removal_l2=y, removal_cosine=cosine, interaction_l2=interaction)
