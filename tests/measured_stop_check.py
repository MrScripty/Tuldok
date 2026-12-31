"""Check the real stop protocol between saves and during a scheduled write in all reference trainers."""
import json
import os
from unittest.mock import patch

from tuldok_log import checkpoint_stop, checkpoints


def check_stops(case, *args):
    from safetensors.torch import load_file

    training = case.train
    original = training.Fit.update
    selection = None
    pieces = []
    for name, request, saved, steps, count in [('first', 1, 3, 1, 0), ('second', 11, 11, 8, 1)]:
        directory = case.root / name
        directory.mkdir()
        out = directory / 'output'
        parents = [selection[2] if selection else None]

        def update(fit, measurement):
            # Observe the scheduled save before keep_last=1 can retire it.
            if fit.step == 8:
                periodic = checkpoints.inspect_checkpoint(out, 8)
                case.assertEqual(periodic.parent, parents[-1])
                parents.append(periodic.identity)
            row = original(fit, measurement)
            if fit.step == request:
                case.assertTrue((directory / checkpoint_stop.READY).exists())
                (directory / checkpoint_stop.REQUEST).touch()
            return row

        with patch.dict(os.environ, TULDOK_RUN_ID=name, TULDOK_CHECKPOINT_STOP=str(directory)), \
                patch.object(training.Fit, 'update', update), case.assertRaises(SystemExit) as stopped:
            training.train(*args, out, resume=selection)
        case.assertEqual(stopped.exception.code, checkpoint_stop.EXIT_STATUS)
        case.assertFalse((directory / checkpoint_stop.READY).exists())
        case.assertFalse(list(out.glob('*.safetensors')))
        item = checkpoints.inspect_checkpoint(out, saved)
        receipt = json.loads((directory / checkpoint_stop.RECEIPT).read_bytes())
        case.assertEqual(receipt, dict(step=saved, identity=item.identity))
        case.assertEqual(item.window['steps'], steps)
        case.assertEqual(item.window['phases']['checkpoint']['count'], count)
        case.assertEqual(len(parents), count + 1)
        case.assertEqual(item.parent, parents[-1])
        pieces.append((out / 'trace.jsonl').read_bytes())
        selection = out, saved, item.identity

    resumed, direct = case.root/'resumed', case.root/'direct'
    training.train(*args, resumed, resume=selection)
    training.train(*args, direct, bare=True)
    pieces.append((resumed / 'trace.jsonl').read_bytes())
    case.assertEqual(b''.join(pieces), (direct / 'trace.jsonl').read_bytes())
    _same_weights(case, load_file, direct, resumed)
    for step in (8, 15):
        with case.subTest(request_during_save=step):
            _during_save(case, load_file, direct, step,
                         *(dict(arg, save_every=step) if arg is case.cfg else arg for arg in args))


def _same_weights(case, load_file, direct, resumed):
    files = {p.name for p in direct.glob('*.safetensors')}
    case.assertTrue(files)
    case.assertEqual(files, {p.name for p in resumed.glob('*.safetensors')})
    for name in files:
        expected, actual = load_file(direct / name), load_file(resumed / name)
        case.assertEqual(expected.keys(), actual.keys())
        for key, tensor in expected.items():
            case.assertTrue(tensor.equal(actual[key]), key)


def _during_save(case, load_file, direct, step, *args):
    training = case.train
    # Deliver the request inside the scheduled write, after the normal
    # end-of-update check. The same bytes must serve both purposes.
    directory = case.root / f'during-save-{step}'
    directory.mkdir()
    out = directory / 'output'
    writes = []
    write = training.Fit.write

    def request_while_saving(fit, stream):
        writes.append(fit.step)
        case.assertTrue((directory / checkpoint_stop.READY).exists())
        (directory / checkpoint_stop.REQUEST).touch()
        write(fit, stream)

    with patch.dict(os.environ, TULDOK_RUN_ID='scheduled', TULDOK_CHECKPOINT_STOP=str(directory)), \
            patch.object(training.Fit, 'write', request_while_saving), case.assertRaises(SystemExit) as stopped:
        training.train(*args, out)
    case.assertEqual(stopped.exception.code, checkpoint_stop.EXIT_STATUS)
    case.assertEqual(writes, [step])
    case.assertFalse(list(out.glob('*.safetensors')))
    item = checkpoints.inspect_checkpoint(out, step)
    case.assertEqual(json.loads((directory / checkpoint_stop.RECEIPT).read_bytes()),
                     dict(step=step, identity=item.identity))
    case.assertEqual(item.window['steps'], step - 2)
    case.assertNotIn('stop_step', item.window)
    child = directory / 'resumed'
    training.train(*args, child, resume=(out, step, item.identity))
    case.assertEqual((out / 'trace.jsonl').read_bytes() + (child / 'trace.jsonl').read_bytes(),
                     (direct / 'trace.jsonl').read_bytes())
    _same_weights(case, load_file, direct, child)
