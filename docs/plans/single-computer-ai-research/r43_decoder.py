"""Publish two real continuation states and explicitly restore the newer one."""
import json
import os
from pathlib import Path
import sys
import uuid

from tuldok_log import checkpoints


def run(source, work, action):
    sys.path.insert(0, str(source/'template/code'))
    import train

    spec = json.loads((source/'restore.json').read_bytes())
    reference = json.loads(Path(__file__).with_name('b48-starts.json').read_bytes())['trace']
    output = work/'decoder'
    if action == 'save':
        output.mkdir()
        fit = train.Fit(spec['settings'], source/'train.bin', resume=(source, 24, spec['identity']), output=output)
        os.environ['TULDOK_RUN_ID'] = uuid.uuid4().hex
        writer = checkpoints.CheckpointWriter(output, compatibility=fit.key, parent=fit.parent)
        for expected in reference[:2]:
            row = fit.update(None)
            if row != expected:
                raise ValueError('Continuation diverged from B48.')
            item = writer.save(row['step'], fit.write)
            print(json.dumps(dict(update=row, identity=item.identity, size=item.size)), flush=True)
    elif action == 'restore':
        a, b = checkpoints.discover(output)
        report = checkpoints.verify_recent(output, b.run_id)
        if ([a.step, b.step] != [25, 26] or b.parent != a.identity or report['status'] != 'verified'
                or [r['identity'] for r in report['checkpoints']] != [b.identity, a.identity]):
            raise ValueError('Expected two verified saves with matching parentage.')
        child = work/'restored'
        child.mkdir()
        fit = train.Fit(spec['settings'], source/'train.bin', resume=(output, 26, b.identity), output=child)
        row = fit.update(None)
        if row != reference[2]:
            raise ValueError('First new update diverged from B48.')
        print(json.dumps(dict(update=row, report=report)))
    else:
        raise ValueError('Choose save or restore.')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
