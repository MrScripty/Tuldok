"""Exercise the native boundary before timing it. Run via g45_probe.py verify."""
import gc
from random import Random
from unittest import TestCase
import weakref

import torch

import g44_oracle
import g45_build
from tuldok_log import memory


def verify(read, census, directory):
    test = TestCase()
    with test.assertRaises(ValueError):
        g45_build.load(directory, 'invalid')
    with test.assertRaises(FileExistsError):
        g45_build.build(directory)

    empty = ([],) * 7
    test.assertEqual(read(empty), (0,) * 7)
    for invalid in [list(empty), empty[:-1], empty + ([],), ((),) + empty[1:],
                    ([None],) + empty[1:]]:
        with test.assertRaises(TypeError):
            read(invalid)

    class Derived(torch.Tensor):
        pass

    tensor = torch.ones(8)
    with test.assertRaises(TypeError):
        read(([tensor.as_subclass(Derived)],) + empty[1:])
    with test.assertRaises(ValueError):
        read(([tensor] * memory.MAX_NODES, [tensor]) + empty[2:])
    for unsupported in [tensor.to('meta'), tensor.to_sparse()]:
        with test.assertRaises(ValueError):
            read(([tensor, unsupported],) + empty[1:])
    for fail in (True, False):
        item = torch.arange(8)
        ref = weakref.ref(item)
        if fail:
            with test.assertRaises(TypeError):
                read(([item, None],) + empty[1:])
        else:
            test.assertEqual(read(([item],) + empty[1:])[0], 64)
        del item
        gc.collect()
        test.assertIsNone(ref())

    rng = Random(45617)
    for _ in range(100):
        source = bytearray(16384)
        groups, counts, seen = [], [], set()
        for _ in range(7):
            values, occupied = g44_oracle.group(source, rng.randrange(100), rng)
            groups.append(values)
            counts.append(len(occupied - seen))
            seen.update(occupied)
        test.assertEqual(read(tuple(groups)), tuple(counts))

    model = torch.nn.Linear(8, 8)
    model.register_buffer('shared', model.weight.detach().T)
    model.register_buffer('empty', torch.empty(0))
    optimizer = torch.optim.AdamW(model.parameters())
    model(tensor).sum().backward()
    optimizer.step()
    expected = memory.MemoryMeter(model, optimizer)
    expected.sample('initial', inputs=tensor, activations=tensor[1:])
    memory._Census = census
    actual = memory.MemoryMeter(model, optimizer)
    actual.sample('initial', inputs=tensor, activations=tensor[1:])
    test.assertEqual(actual.summary(), expected.summary())
    tensor.set_(torch.zeros(13))
    actual.sample('changed', inputs=tensor)
    test.assertEqual(actual.summary()['samples'][1]['devices']['cpu']['inputs_bytes'], 52)
    blank = memory.MemoryMeter(torch.nn.Module())
    blank.sample('absent')
    blank.sample('empty', inputs=torch.empty(0))
    absent, zero = blank.summary()['samples']
    test.assertEqual(absent['devices'], {})
    test.assertEqual(zero['devices']['cpu']['inputs_bytes'], 0)
    test.assertIsNone(zero['devices']['cpu']['optimizer_bytes'])
    rng = Random(805933)
    for _ in range(100):
        test.assertTrue(g44_oracle.check(rng))
    print('Passed boundary, lifetime, AdamW, alias, replacement, empty, 100 union and 100 mapping checks.')
