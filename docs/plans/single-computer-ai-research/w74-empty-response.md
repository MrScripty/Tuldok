# W74 · Does a prediction on empty space explain the widening JEPA lead?

## Protocol before observing scores

[W72](https://github.com/MrScripty/Tuldok/pull/619) reduced the amount
of material without narrowing the plume. Both learned magnitude errors
grew in relative terms and direct training lost more. Test whether
a nonzero prediction at zero input accounts for most of the extra gap.
The earlier material response analysis concerns differences between
commands on density. Here the primary outcome is absolute predicted
gradient magnitude learned from the representation, scored separately
under both commands.

Keep the twelve W19 fit pairs, calibration and commands fixed. At step
8 multiply each ordinary observation by 1, 0.75, 0.5, 0.25 or the
ratio of that family's sharp to ordinary mass. Include zero as an
input only. Simulate to 16. Check that the true fields scale with
amount. Use all 256 previous families starting at 183000000 and a
separate 256 starting at 197000000. Check initial IDs and fields
against the fit inventory and within and across panels. Reproduce
both W72 endpoints on the first panel to absolute tolerance 1e-12.
Never include the rejected W72 revision.

For a fraction a and final prediction p(a), separate two ways the
forecast can fail to scale. Define

    base = a p(1)
    offset = (1 − a) p(0)
    remainder = p(a) − base − offset

Compute relative L2 error against the true scaled future for base,
base plus offset, base plus remainder and the actual prediction.
Average the two orders of adding the terms so each receives half
their interaction in the error. Apply the same analysis separately
to density and to gradient magnitude computed from predicted density.
On that last route, decompose after taking the gradient magnitude.
No claim that the intermediate fields are outputs of real networks.

For the family-specific mass ratio, predict that the offset explains
more than half of a **positive** increase in direct minus JEPA error
on learned magnitude on the fresh panel. Require the same verdict
for both commands separately and after dropping each pair in turn.
Average commands within family, families within fit and then pairs.
Use unrounded values. Report failures, per-fit variation, both
secondary routes and fixed fractions. No generalization from twelve
fits to other architectures or from this accounting to a training
mechanism. A nonzero empty prediction could arise anywhere in the
network or its calibration.

Run as a CPU Tuldok project. Require a separately implemented check
to 1e-9 on all observations, a clean rebuild, another preparation from
replay inputs, a restored project with zero pending builds, and source
and result links in the native research library.
