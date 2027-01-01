# A78 · Compare the complete steering panel in one verified read

[Steering cohort](https://github.com/MrScripty/Tuldok/pull/730)
used nine outcomes and nine contrasts on 24 existing controllers.
The proposed single-arm comparison at 0bf00e1b needed two calls,
one for policy changes and one for controls. Both read and verify
the same 48 trees. Keep controls with the changes they qualify.

## Before measuring

Try one bounded request for up to 16 metrics and 16 pairs on saved
seed comparisons. Keep the 200,000 default reading limit, one million
explicit ceiling, per-seed cap, selection limits and verification.
Check the Python contract, CLI, schema and both sides of each bound.
For independent-seed inference check that Holm adjustment covers the
whole requested family, including ties. Never combine separately
adjusted results to simulate one family.

Measure the descriptive steering comparison on a private merge with
0bf00e1b and on the unmodified reader from that commit. Use the same
trusted project, inventory pin and 442,368 reading allowance in both.
Alternate order for six paired measurements on each export after a
warmup. Reverse the initial order for the second export. Use one CPU
and a 1 GiB cap per worker. Time the complete Python reads through
JSON encoding with imports excluded. Record process peak RSS and
response bytes. Keep the wider request if all old levels, rankings,
changes, runs and input records agree, both exports reduce median
wall time by at least 10%, peak RSS stays below 512 MiB and the
combined response is smaller than the two reports. Check failure
on the default allowance and on a changed inventory pin. This
measures a repeated local analysis of one validation study.
