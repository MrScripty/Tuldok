"""Compare validation forecasts across a stopped gather fit and its interrupted continuation."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from tuldok_log import checkpoints
from tuldok_project import builds, continuation, integrity

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from compare import endpoint_trace, mass_trace, scene_data, write_viewer  # noqa: E402
from endpoint_error import guided_routes  # noqa: E402
from evaluate import measure, relative  # noqa: E402
from simulate import COUNTS, FORK, simulate  # noqa: E402
from train import compatibility  # noqa: E402
from transport import Transport  # noqa: E402
from verify import require  # noqa: E402


def squared_errors(previous, truth, predicted):
    """Any gather forecast is a convex combination of five neighboring densities."""
    neighbors = [previous] + [np.roll(previous, s, a) for a in (-1, -2) for s in (-1, 1)]
    low, high = np.minimum.reduce(neighbors), np.maximum.reduce(neighbors)
    require(((predicted >= low - 1e-6) & (predicted <= high + 1e-6)).all(),
            'Prediction exceeds the local convex interval.')
    best = np.clip(truth, low, high)
    floor = np.abs(best - truth)
    observed = np.abs(predicted - truth)
    require((floor <= observed + 1e-6).all(), 'The proposed bound exceeds the observed error.')
    return tuple(np.square(x).sum(axis=(1, 2, 3, 4)) for x in (floor, observed))


def adjust_mass(initial, endpoint):
    target = initial.sum(axis=(-2, -1), keepdims=True)
    actual = endpoint.sum(axis=(-2, -1), keepdims=True)
    require(np.isfinite(actual).all() and (actual > 0).all(), 'Endpoint mass must be finite and positive.')
    return endpoint * (target / actual)


def sources(root, run):
    with builds.opened(root / 'project') as project:
        child = builds.run_details(project, run)
        selected = child.get('continuation')
        require(selected and (child.get('restoration') or {}).get('status') == 'confirmed',
                'Choose an interrupted gather continuation with a confirmed restoration.')
        parent = builds.run_details(project, selected['run'])
        training = child['inputs']['data']
        require(training['output'] == 'train' and training['reference'] == 'datasets/plumes'
                and parent['inputs']['data'] == training and child['settings'] == parent['settings']
                and child['reference'] == parent['reference'], 'Expected one training trajectory.')
        dataset = builds.inspection_product(project, training['run_id'])
    cfg = json.loads(child['settings'])
    require(cfg['scatter'] is False and child['reference'] == f"recipes/plume-gather-s{cfg['seed']}"
            and type(cfg['width']) is int and 1 <= cfg['width'] <= 512, 'Choose the gather rule.')
    require(dataset['reference'] == 'datasets/plumes' and dataset['commit'] and not dataset['adopted']
            and not dataset['scratch'] and integrity.tree_digest(dataset['directory']) == dataset['content_sha256'],
            'The original simulator product is missing or changed.')
    return cfg, dataset, parent, child


def trajectory(parent, child):
    selected = child['continuation']
    last = None
    for row in (parent, child):
        report = continuation.verify_checkpoints(row)
        require(report['status'] == 'verified', 'Expected verified saves in both interrupted attempts.')
        output = Path(row['directory']) / 'output'
        for saved in reversed(report['checkpoints']):
            if row is parent and saved['step'] > selected['step']:
                continue
            item = checkpoints.inspect_checkpoint(output, saved['step'])
            require(item.identity == saved['identity'] and item.run_id == row['id'], 'Checkpoint changed.')
            require(last is None or (item.step > last.step and item.parent == last.identity),
                    'Checkpoint ancestry is incomplete.')
            yield row, item, output
            last = item
        if row is parent:
            require(last and last.identity == selected['identity'] and last.step == selected['step'],
                    'The selected parent checkpoint is missing.')


def restore(output, item, key, width):
    with checkpoints.open_checkpoint(output, item.step, identity=item.identity, compatibility=key) as stream:
        state = torch.load(stream, weights_only=True, map_location='cpu')
    require(state['key'] == key and state['step'] == item.step == state['schedule']['last_epoch'],
            'Incompatible training state.')
    model = Transport(width, False)
    model.load_state_dict(state['raw'])
    return model.eval()


@torch.inference_mode()
def score(model, frames, actions, *, feedback=False, windows=False):
    feedback = feedback or windows
    x = torch.from_numpy(frames).flatten(0, 1)
    commands = torch.from_numpy(actions).flatten(0, 1)
    shape = frames[:, :, 1:].shape
    free = model.rollout(x[:, 0], commands)
    if feedback:
        teacher, endpoints = guided_routes(model, x, commands, free, windows=windows)
    else:
        teacher = torch.stack([model(x[:, k], a) for k, a in enumerate(commands.unbind(1))], 1)
    rollout = free.numpy().reshape(shape)
    forced = teacher.numpy().reshape(shape)
    require(np.isfinite(rollout).all() and np.isfinite(forced).all(), 'Nonfinite forecast.')
    scores, _ = measure(frames, rollout, forced)
    real = frames.astype('f8')
    corrected = adjust_mass(real[:, :, 0], rollout[:, :, -1].astype('f8'))
    scores['corrected'] = relative(corrected, real[:, :, -1]).mean(1)
    floor, observed = squared_errors(real[:, :, :-1], real[:, :, 1:], forced.astype('f8'))
    require((observed > 0).all(), 'A zero one-step error has no defined error fraction.')
    scores['bound_fraction'] = floor / observed
    means = {key: float(values.mean()) for key, values in scores.items() if key != 'bound_fraction'}
    summary = dict(means=means, pooled_bound_fraction=float(floor.sum() / observed.sum()),
                   families_improved_by_correction=int((scores['corrected'] < scores['endpoint']).sum()))
    if feedback:
        target = real[:, :, -1]
        summary['routing'] = {name: relative(value.numpy().reshape(target.shape).astype('f8'), target)
                              for name, value in dict(free=free[:, -1], **endpoints).items()}
    return scores, summary, np.concatenate([frames[:, :, :1], rollout], axis=2)


def fork_contrast(ids, gaps):
    """How much more does guidance narrow the checkpoint gap just after the fork?"""
    before, after = f'1-{FORK}', f'{FORK + 1}-{2 * FORK}'
    difference = gaps[before] - gaps[after]
    require(difference.shape == (len(ids), 2) and np.isfinite(difference).all(),
            'Expected finite paired errors for both commands.')
    commands = difference.mean(axis=0)
    families = difference.mean(axis=1)
    omitted = [float(np.delete(families, k).mean()) for k in range(len(ids))]
    checks = [*commands, *omitted]
    return dict(before=before, after=after, mean=float(families.mean()), by_command=commands.tolist(),
                by_family=dict(zip(map(str, ids), families.tolist(), strict=True)),
                without_family=dict(zip(map(str, ids), omitted, strict=True)),
                positive=int((families > 0).sum()), negative=int((families < 0).sum()),
                tied=int((families == 0).sum()), stable=bool(min(checks) > 0 or max(checks) < 0))


def routing_report(ids, endpoints, scores):
    """Pair checkpoints within each command, then give families equal weight."""
    require(len(ids) >= 2 and len(set(ids)) == len(ids), 'Expected distinct validation families.')
    first, last = scores['from_step'], scores['to_step']
    averages = {step: {name: float(values.mean()) for name, values in policies.items()}
                for step, policies in endpoints.items()}
    gaps = {name: values - endpoints[first][name] for name, values in endpoints[last].items()}
    means = {name: float(values.mean()) for name, values in gaps.items()}
    require(abs(means['free'] - scores['endpoint_change']) < 1e-12, 'Free endpoint scores disagree.')
    effects = (gaps['free'] - gaps['full']).mean(axis=1)
    families = {}
    for k, scene in enumerate(ids):
        readings = {step: {name: rows[k].tolist() for name, rows in policies.items()}
                    for step, policies in endpoints.items()}
        families[str(scene)] = dict(endpoint=readings, feedback_effect=float(effects[k]),
                                    without_family=float(np.delete(effects, k).mean()))
    report = dict(scope='Validation only. Guided routing uses the previous true density. Lower error is better.',
                  data_run=scores['data_run'], data_digest=scores['data_digest'], seed=scores['seed'],
                  torch=scores['torch'], inference=scores['inference'], fork_after=FORK,
                  commands=['continue', 'turn'], families=families, mean_endpoint=averages,
                  checkpoints=[{k: row[k] for k in ('step', 'run', 'commit', 'checkpoint')}
                               for row in scores['checkpoints'] if row['step'] in (first, last)],
                  late_minus_early=means, feedback_effect=float(effects.mean()),
                  interaction=means['full'] - means['prefix'] - means['suffix'] + means['free'])
    if f'1-{FORK}' in gaps:
        report['fork_contrast'] = fork_contrast(ids, gaps)
    return report


def diagnose(root, run, destination, *, mass_budget=False, error_budget=False, feedback=False, windows=False):
    feedback = feedback or windows
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    cfg, dataset, parent, child = sources(root, run)
    data = Path(dataset['directory'])
    key = compatibility(data / 'train.npz', cfg)
    order = np.random.default_rng(741).permutation(sum(COUNTS.values()))
    ids = order[COUNTS['train']:COUNTS['train'] + COUNTS['validation']]
    frames, actions = simulate(ids)
    with np.load(data / 'validation.npz', allow_pickle=False) as saved:
        for name, expected in [('ids', ids), ('frames', frames), ('actions', actions)]:
            np.testing.assert_array_equal(expected, saved[name])
    baseline = child['continuation']['step']
    records, predictions, budgets, contributions = [], {}, {}, {}
    history = list(trajectory(parent, child))
    endpoints = {}
    for row, item, output in history:
        model = restore(output, item, key, cfg['width'])
        selected = item.step in (baseline, history[-1][1].step)
        scores, summary, fields = score(model, frames, actions, feedback=feedback and selected,
                                         windows=windows and selected)
        if feedback and selected:
            endpoints[item.step] = summary.pop('routing')
        cases = {str(i): {key: float(v[k]) for key, v in scores.items()} for k, i in enumerate(ids)}
        records.append(dict(run=row['id'], commit=row['commit'], step=item.step, checkpoint=item.identity,
                            cases=cases, **summary))
        predictions[item.step] = fields
        if selected:
            if mass_budget:
                budgets[item.step] = mass_trace(model, fields, actions)
            if error_budget:
                contributions[item.step] = endpoint_trace(model, frames, fields, actions)
    before = next(r for r in records if r['step'] == baseline)
    after = records[-1]
    require(after['step'] > baseline, 'No later checkpoint for comparison.')
    changes = {i: after['cases'][i]['endpoint'] - case['endpoint'] for i, case in before['cases'].items()}
    report = dict(seed=cfg['seed'], data_run=dataset['id'], data_digest=dataset['content_sha256'],
                  inference='CPU FP32', torch=torch.__version__, split='validation', checkpoints=records,
                  from_step=baseline, to_step=after['step'], endpoint_change=float(np.mean(list(changes.values()))),
                  families_worse=sum(v > 0 for v in changes.values()), change_by_scene=changes)
    pair = (baseline, after['step'])
    scenes = [scene_data(int(ids[k]), frames[k], [predictions[s][k] for s in pair], actions[k],
                         [budgets[s][k] for s in pair] if mass_budget else None,
                         [contributions[s][k] for s in pair] if error_budget else None)
              for k in sorted(range(len(ids)), key=lambda k: -changes[str(ids[k])])]
    runs = {str(r['step']): {key: r[key] for key in ('run', 'commit', 'checkpoint')} for r in (before, after)}
    if feedback:
        routing = routing_report(ids, endpoints, report)
    destination.mkdir()
    (destination / 'scores.json').write_text(json.dumps(report, allow_nan=False, indent=2) + '\n')
    write_viewer(destination / 'comparison.html', dict(seed=cfg['seed'], scenes=scenes, runs=runs,
                                                       steps=pair, validation=report))
    if feedback:
        (destination / 'routing.json').write_text(json.dumps(routing, indent=2, allow_nan=False) + '\n')
        return dict(report, routing=routing)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', help='Stopped continuation run ID or unique prefix')
    parser.add_argument('destination', type=Path, help='New private directory outside the project')
    parser.add_argument('--mass-budget', action='store_true', help='trace source contributions on CPU')
    parser.add_argument('--error-budget', action='store_true', help='explain final error by forecast step on CPU')
    parser.add_argument('--feedback', action='store_true', help='test routing with previous validation densities')
    parser.add_argument('--feedback-windows', action='store_true',
                        help='include --feedback and test six equal eight-step guidance windows')
    args = parser.parse_args()
    result = diagnose(args.root, args.run, args.destination, mass_budget=args.mass_budget,
                      error_budget=args.error_budget, feedback=args.feedback, windows=args.feedback_windows)
    print(f"Validation endpoint error changed by {100 * result['endpoint_change']:+.2f} percentage points "
          f"across {len(result['change_by_scene'])} families.")
    if args.feedback or args.feedback_windows:
        routing = result['routing']
        print('Validation endpoint error with routing guided by previous true densities. Lower is better.')
        print('Guidance           Early      Late    Late minus early')
        for name, gap in routing['late_minus_early'].items():
            early, late = [routing['mean_endpoint'][result[key]][name] for key in ('from_step', 'to_step')]
            print(f'{name:<14} {early:9.3%} {late:9.3%} {100 * gap:+10.3f} points')
        print(f"Prefix ends at step {FORK}. See routing.json for each command and family.")
        if args.feedback_windows:
            contrast = routing['fork_contrast']
            print(f"Checkpoint gap with guidance at steps {contrast['before']} minus "
                  f"the gap with guidance at steps {contrast['after']}: {100 * contrast['mean']:+.3f} points.")
            for command, value in zip(routing['commands'], contrast['by_command'], strict=True):
                print(f"{command.capitalize()} {100 * value:+.3f} points")
            omissions = contrast['without_family'].values()
            print(f"Families positive {contrast['positive']}, negative {contrast['negative']}, "
                  f"tied {contrast['tied']}. Omitting one family gives "
                  f"{100 * min(omissions):+.3f} to {100 * max(omissions):+.3f} points.")
            print('The direction holds across commands and family omissions.' if contrast['stable']
                  else 'The direction does not hold across commands and family omissions.')
