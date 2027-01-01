# B100 · Recover a selected evaluation when neither transfer is complete

## Protocol before implementation

At 32d65dc3 selection needs all declared run directories, even
when requesting one score. Recovery with a second transfer requires
all original runs. A recipient investigating a single regression may
have the score and a separate copy of its damaged fit but no way to
fetch unrelated fits. Test the actual validation chains in the three
[B42 pilot exports](b42-saved-inputs.md).

Start from the original inventory with a separately recorded SHA-256.
Change one byte in the first evaluation's fit and remove an unrelated
fit from a disposable copy. Supply the first fit alone in the patch.
The original score and its dataset must be retained unchanged.
Require ordinary whole recovery and ordinary selection to fail.
With both sources and explicit recovery, selecting that evaluation
with inputs must reproduce a clean selection byte for byte. Read no
unselected trees. Refuse missing inputs, changed metadata, wrong pins,
changed membership, invalid selectors, links and broken replacements
without publishing. Keep the original inventory pin separate from
the new subset's digest. Include CLI and Python, offline only.

For the same fault also supply both fits. Compare direct selected
recovery with full Tuldok recovery then selection, and two direct
Python readers. Both controls know the trusted layout. They must
resolve inputs, choose sources, copy and verify all selected trees
and publish the same subset. Use serial copying and the mixed file
workers from [B98](b98-small-outputs.md). Time from the two transfers,
inventory pin and score ID to publication in a persistent process.
Exclude fixture setup, extra independent checks and deletion. Clear
process digests between methods. Run a warmup then all 24 orders per
project, reversing study order for a second pass. Record all timings.
Require the exact selected inventory, output digests and saved-input
trace. Seek at least 10% less median time than two stages, and
separately than the faster direct control, in both passes per project.
Report bytes written. Compare the same subset against direct clients.
Full recovery also delivers extra outputs.

Use Python 3.12, CPUs 4,6,8,10, one math thread, 4 GiB without swap,
warm local storage and hidden CUDA. Touch only disposable copies.
These timings cannot establish GPU continuation or researcher time.
