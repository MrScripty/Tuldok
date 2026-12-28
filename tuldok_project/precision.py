"""Plan independent, fixed-panel paired t studies from validation differences."""
import math
import statistics

from . import study_runs, uncertainty

# Upper multipliers for population SD given pilot SD, then future SD given
# population SD. Invert the regularized gamma CDF for chi-square df 1..63.
# Round up to 12 decimals. See w11_precision.py for independent verification.
_PILOT = (
    15.947239402184, 4.415396442702, 2.920008544125, 2.372355691410, 2.089257462962,
    1.915428300199, 1.797150731652, 1.711015869923, 1.645197574395, 1.593071995540,
    1.550635296926, 1.515321185371, 1.485406455153, 1.459689439397, 1.437305501982,
    1.417615885583, 1.400137961520, 1.384499912912, 1.370410397683, 1.357637703529,
    1.345995093290, 1.335330291317, 1.325517803105, 1.316453212897, 1.308048887417,
    1.300230695751, 1.292935474556, 1.286109047449, 1.279704661610, 1.273681742111,
    1.268004890766, 1.262643075025, 1.257568965919, 1.252758393890, 1.248189898605,
    1.243844354250, 1.239704655860, 1.235755455334, 1.231982938137, 1.228374633517,
    1.224919252479, 1.221606548864, 1.218427199749, 1.215372702105, 1.212435283151,
    1.209607822339, 1.206883783223, 1.204257153783, 1.201722393985, 1.199274389579,
    1.196908411269, 1.194620078546, 1.192405327563, 1.190260382530, 1.188181730195,
    1.186166097012, 1.184210428680, 1.182311871763, 1.180467757151, 1.178675585143,
    1.176933011976, 1.175237837628, 1.173587994766,
)
_FUTURE = (
    1.959963984541, 1.730818382603, 1.613973141377, 1.540107872585, 1.487985059974,
    1.448653814394, 1.417600611161, 1.392269417887, 1.371089493985, 1.353035034775,
    1.337403779808, 1.323696522920, 1.311547309767, 1.300680901486, 1.290885746035,
    1.281996187711, 1.273880399740, 1.266431983312, 1.259563984829, 1.253204549231,
    1.247293705454, 1.241780951103, 1.236623411569, 1.231784418737, 1.227232400705,
    1.222940005130, 1.218883400212, 1.215041712268, 1.211396569429, 1.207931728559,
    1.204632768033, 1.201486833057, 1.198482423217, 1.195609214232, 1.192857907575,
    1.190220102961, 1.187688189699, 1.185255253688, 1.182914997477, 1.180661671256,
    1.178490013067, 1.176395196807, 1.174372786847, 1.172418698309, 1.170529162163,
    1.168700694486, 1.166930069303, 1.165214294522, 1.163550590562, 1.161936371318,
    1.160369227177, 1.158846909813, 1.157367318561, 1.155928488169, 1.154528577773,
    1.153165860944, 1.151838716700, 1.150545621360, 1.149285141156, 1.148055925525,
    1.146856700989, 1.145686265597, 1.144543483828,
)


def plan(comparison, per_fit, target=None):
    """Size a separate two-arm study. Only verified validation contrasts reach here."""
    if comparison['unit'] != 'fit':
        return dict(reason='Fresh seed counts alone cannot plan for new cases or sources.')
    if comparison['status'] != 'estimated':
        return dict(reason='Resolve missing data and fit issues before estimating a budget.')
    pilot = comparison['units']
    if comparison['truncated'] or len(comparison['examples']) != pilot or not 2 <= pilot <= study_runs.MAX_PAIRS:
        return dict(reason='Use the full set of 2 to 64 pilot pairs.')
    rows = max(pair['keys'] for pair in comparison['pairs'])
    limit = min(study_runs.MAX_PAIRS, study_runs.MAX_ROWS // (2 * rows))
    try:
        spread = statistics.stdev(row['difference'] for row in comparison['examples'])
    except OverflowError:
        spread = math.inf
    if spread == 0:
        return dict(reason='The pilot shows no measurable spread. Gather more independent pairs.')
    grid = []
    for pairs in range(2, limit + 1):
        width = uncertainty.paired_t_margin(spread / math.sqrt(pairs), pairs)
        cautious = width * _PILOT[pilot - 2] * _FUTURE[pairs - 2]
        if not 0 < width < cautious < math.inf:
            return dict(reason='Cannot represent these margins. Rescale the measurements.')
        grid.append(dict(pairs=pairs, training_flops=str(2 * pairs * per_fit),
                         half_width=width, cautious_half_width=cautious))
    result = dict(pilot_sd=spread, grid=grid, assumptions=(
        'Plan one fresh two-arm 95% paired t interval on the same validation cases. '
        'Assume independent, identically distributed normal seed differences. '
        'The cautious scenario allows for uncertainty in both pilot and future spread. '
        'Fix the sample size before training. Neither scenario guarantees precision or significance. '
        'Training FLOPs exclude evaluation and retries. Check result file sizes separately.'))
    if target is not None:
        result['target_half_width'] = target
        for key in ('half_width', 'cautious_half_width'):
            result[key + '_plan'] = next((row for row in grid if row[key] <= target), None)
    return result
