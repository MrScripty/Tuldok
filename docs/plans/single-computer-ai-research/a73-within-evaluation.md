# A73 · Find the starts that made a controller worse

## Protocol before implementation

At e1756b8a the saved case reader requires two different subjects.
The steering experiment records comparable policies in one evaluation.
An aggregate fit loss and a rank across training arms cannot identify
which starting states account for that loss.

Extend compare-saved-cases and its Python v1 descriptor with an explicit
baseline metric in place of a baseline subject. Keep all existing report
formats. Check direction and units, case and group coverage, missing
values, ties, limits, averaging and traces. Check one evaluation once
against its saved identity and historical definition. Refuse ambiguous
requests, changed evidence and invalid pairings. Keep fit verification
separate. Test the CLI including incomplete coverage and discovery.

On the two F18 exports rank lookahead against cheap for countdown fits
202 and 228, and against intact for 208, 214 and 224. Check every case
against ten-step cost replay from saved initial states and commands.
Expect a negative mean in each comparison and identical ranks on the
second copy. Compare counts and the 20 worst cases, including group,
sign and order, with the recorded scores. For each worst case identify
the first different command and separate savings over that command
and the next from all later costs. These are selected examples on
previously inspected trajectories. Make no new generalization claim.

Run offline on CPU with hidden CUDA, one numerical thread, at most
four logical CPUs and 4 GiB. Keep the study archives unchanged.
