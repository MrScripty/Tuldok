# A22 · Can we see the cost of an evaluator edit before launching it?

A full plan on 120 JEPA evaluations repeats one reason per subject.
For an initial local decision, ask how many recipe definitions stay
current, which definitions need work, how many evaluations or sweep
trials that expands to, and what resources are declared. Keep the
ordinary plan for detailed inspection and execution review.

Use one plan read. Summarize all action counts by kind, pending
launch limits with undeclared counts, GPU steps, blocked targets,
skipped subjects, exploratory reuse, and examples of reasons and
affected definitions with explicit omission counts. Keep plan notes,
including capacity advice. Do not pass through commands, an approval
token or permission to launch. A summary must never replace review.
Leave existing CLI, Python and negotiated operation defaults intact.

Compare complete CLI JSON output sizes on the W33 archived pending
plan and a fresh evaluation change. Require at least 60% fewer bytes
on the archived plan, fewer on the fresh one and exact agreement on
the above decisions. Require 24 already built recipes, 120 pending
evaluations, 30 GB and 19.992 summed run hours on the archive.

Rebuild the retained W33 quick project at 2de2075 on CPU in a new
database. Check cold, note only, evaluator only and unchanged states.
Compare every predicted pending evaluation and recipe count with
actual execution, check all model IDs and result values and verify
that reads add no runs. Exercise setup, blocked, scratch, sweeps and
limited displays separately. Measure bytes sent to a local caller,
without inferring researcher time, token consumption or MCP savings.
