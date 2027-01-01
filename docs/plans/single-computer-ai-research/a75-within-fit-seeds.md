# A75 · Compare outcomes on one training arm

## Decision before implementation

The fresh steering experiment on project revision 56af89e0 has 24
fits with the same countdown setup. Each evaluation records five
different policies on the same starts. At 9b3439de the saved seed
reader refuses this complete design because there is only one arm.

Keep existing requests and report formats intact. Let callers opt into
descriptive changes within one arm, including multiple pairs, complete
case alignment, case rankings and follow-up details. Never invent
another arm or assume independence. Require a single complete roster,
matching units and direction, identical case and group keys and the
usual reading budget. Preserve historical recipe checks and optional
verification of fit inputs. Check Python discovery, API and CLI.

Use the two independent saved exports and trusted inventory digests.
Compare all seven contrasts over 24 seeds and four panels against the
separate trajectory verifier. Require per-seed changes, sign counts,
means and leave-one-out ranges within 1e-12, every fit linked and no
changed inputs. Check ranked cases against direct score subtraction.
Test budget refusal, missing coverage and incompatible designs. Work
offline with CUDA hidden and one numerical thread.
