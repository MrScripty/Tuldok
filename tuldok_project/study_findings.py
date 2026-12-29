"""Facts derivable from a validation receipt without interpreting authored text."""


def findings(receipt):
    """Keep file agreement, producer identity and declared study outcomes independent."""
    coverage = receipt['coverage']['validation']
    pending = coverage == 'unchecked'
    producers = receipt.get('pending_producers', {}) if pending else receipt['producers']
    if not producers:
        identity = 'unknown'
    elif set(producers) == {'cited-run', 'different-run'}:
        identity = 'mixed'
    elif set(producers) == {'cited-run'}:
        identity = 'cited'
    elif set(producers) == {'different-run'}:
        identity = 'different'
    else:
        identity = 'unknown'

    # The counters describe local results. Attribute a decision to the cited
    # study only after the whole selection matches by its recorded methods.
    rules = receipt['objectives']
    if not rules:
        outcome = 'undeclared'
    elif coverage != 'matched':
        outcome = 'unverified'
    elif 'missed' in rules:
        outcome = 'missed'
    elif set(rules) == {'met'}:
        outcome = 'met'
    else:
        outcome = 'unevaluable'

    return dict(coverage=coverage, producers=identity, producer_scope='available' if pending else 'checked',
                objectives=outcome, interpretation='unchecked')
