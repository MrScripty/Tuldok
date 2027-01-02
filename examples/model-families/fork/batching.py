"""Control for batching both ordinary queries in the shorter forecasts."""
from pathlib import Path
from types import FunctionType
import json
import sys

import torch

from fork_eval import METHODS, drive
import replay


def packed():
    # The archived simulator asks for the proposal then the veto at the
    # same state. Supply both from one forward pass, leaving advance intact.
    pending = []

    def action(net, x, v):
        z = torch.zeros_like(x)
        tick = torch.full_like(x, -10/19)
        u = 5*v
        batch = (torch.stack((x, u, z), 1), torch.stack((-x, -u, z), 1),
                 torch.stack((x, u, tick), 1), torch.stack((-x, -u, tick), 1))
        a, b, c, d = net(torch.cat(batch)).chunk(4)
        left, coast, right = ((c+d.flip(1))/2).unbind(1)
        pending.append((x, v, coast >= torch.maximum(left, right)))
        left, coast, right = ((a+b.flip(1))/2).unbind(1)
        toward = -torch.where(x != 0, x, v).sign().long()
        thrust = torch.where(left == right, toward, (right > left).long()*2-1)
        return torch.where(coast >= torch.maximum(left, right), 0, thrust)

    def veto(net, x, v, tick):
        a, b, result = pending.pop()
        assert a is x and b is v and tick == -10/19
        return result, None

    return FunctionType(drive.__code__, dict(drive.__globals__, proposal=action, decisions=veto))


def compare(net, states, saved, number, values):
    replay.compare(net, states, saved, number, values)
    for method in METHODS[:2]:
        sizes = []
        with net.register_forward_pre_hook(lambda _, args: sizes.append(len(args[0]))):
            result = optimized(net, states, method, number)
        expected = drive(net, states, method, number)
        assert all(torch.equal(result[k], expected[k]) for k in expected)
        work = saved[f'{number}-{method}_work']
        assert len(sizes) == len(work)-30 and sum(sizes) == sum(work)


optimized = packed()


def control(net, states, method, number):
    return (replay.simulate if method == 'complete' else optimized)(net, states, method, number)


if __name__ == '__main__':
    if not __debug__ or sys.argv[4] not in ('forward', 'reverse'):
        raise SystemExit('Use forward or reverse with assertions enabled.')
    args = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_bytes()
    replay.replay(*args, "check", validate=compare)
    print(json.dumps(replay.replay(*args, sys.argv[4], run_method=control)))
