"""Count work and apply the frozen criteria independently of the planner."""


def work(first, extend, layout):
    if layout not in ('full', 'blocks', 'deal'):
        raise ValueError('Unknown layout.')
    calls = set()
    batches = set()
    rows = 0
    for i, (t, take) in enumerate(zip(first, extend, strict=True)):
        batch = 0 if layout == 'full' else i//128 if layout == 'blocks' else i % 4
        batches.add(batch)
        if take and t >= 8:
            raise ValueError('No extra commands remain.')
        for step in range(1, min(10-t, 4 if take else 2)):
            calls.add((batch, int(t), step))
            rows += 6
    return [40*len(batches)+len(calls), 40*len(first)+rows]


def decide(fits):
    if len(fits) < 2:
        raise ValueError('Require at least two paired fits.')

    def trial(skip):
        def total(name, unit):
            return sum(row[name][unit] for i, row in enumerate(fits) if i != skip)
        gain = total('deep', 'gain')
        rows = total('deep', 'rows')
        if gain <= 0 or rows <= 0:
            return None
        result = {}
        for name in ('reverse', 'near'):
            value = total(name, 'gain')
            used = total(name, 'rows')
            if used <= 0:
                return None
            result[name] = dict(retained=value/gain, share=used/rows, efficiency=value/used)
        return result

    full = trial(None)
    checks = [full]+[trial(i) for i in range(len(fits))]
    valid = None not in checks
    minimum = min(c['reverse']['retained'] for c in checks) if valid else None
    ratio = full['reverse']['share'] if full else None
    return dict(full=full, minimum_retained=minimum,
                budget_pass=valid and minimum >= .5 and ratio <= .25,
                more_efficient=valid and all(c['reverse']['efficiency'] > c['near']['efficiency'] for c in checks),
                omissions=checks[1:])
