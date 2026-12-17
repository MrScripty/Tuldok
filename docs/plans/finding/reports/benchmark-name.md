# A copied evaluator gets its result name from the selected definition

[Protocol 43a6fbee](../plan.md#bind-the-result-name-to-its-benchmark-definition) · [Independent repeat daeea5c1](../plan.md#observe-binding-discovery-from-the-regenerated-companion) · [Prior handoff](delivered-experiments.md) · [Ownership and rollback](../../../decisions/project-experiment-names.md#pass-the-benchmark-name-to-the-evaluator) · [Usage](../../../contracts/script-v1.md#change-a-saved-benchmark)

Two participants had to notice a stale literal result name in their
previews. At 7441b42f, the editor rejected a replacement with
`{benchmark.name}`. At bc7568bb the same preview changes the literal
at position 5, leaving the panel argument at position 6 unchanged.
A bound result name now follows the definition across future copies.
Literal arguments retain their old meaning. The evaluator must still
accept the argument and write the correct benchmark and subject.

## Two generations in both orders

Use the original Lab author profile at 180a8caf4 and the two reviewed
implementations in 66e7f4ba8. Make a new private copy with the same 13
successful runs for each order. Let A be exp_equal_duration_quarter_91db0cba712c65b4
and B be exp_quarter_step_d2f9cc90802e4012. Start with A then repeat
the experiment in reverse order. Copy only model.py and test_model.py
for the first module under its own directory. From the Git root run

```bash
p=projects/surrogate-lab
tu vary "$p" benchmarks/equal-duration-half "$first" --module "$first.model" \
  --title "Quarter method $first" --replace 'equal-duration-half={benchmark.name}' \
  --replace half=quarter --preview > "$out/first.json"
```

Inspect the changed arguments, source paths and complete definition.
Save with `tu vary "$p" --from-preview "$out/first.json" --save-only`.
Check that the returned proposal matches the preview. Run the module
tests. Commit the method before evaluating. Review the plan and
authorize only the three subjects in the private new benchmark, on
one numerical thread with a 180-second timeout. For the next copy add
the second module and tests. Use the same review procedure on

```bash
tu vary "$p" "benchmarks/$first" "$second" --module "$second.model" \
  --title "Quarter method $second" --preview > "$out/second.json"
```

Only the module, title and source list changed on the second copy.
The editor retained the earlier module as a source dependency. Use
the common parent for independent experiments if changes to the
first method should leave the second current.

| Order | First method | Second method | Build seconds |
| --- | --- | --- | --- |
| A then B | eb94fe5cf | 082324744 | 4.96 and 4.92 |
| B then A | 2d31f5a89 | b2e306f73 | 4.96 and 4.90 |

All 12 new runs recorded their actual target name between the subject
name and the quarter argument. It agreed with the benchmark in every
output. All four extensions exactly matched the 36 earlier observations
per method. Every discrete control passed. Both tips retained all 13
old records and matched the original input fingerprint, 360 observations
and nine counts. Repeating the plans required no jobs.

## Independent use

**Both agents discovered and used the binding.** The two fresh
GPT-6.2 Sol Low authors received the same task as the earlier pair.
The generated companion kept the original counts and receipt and
showed the literal replacement option. Neither author needed coaching.
The clocks overlapped. Each passed nine tests and reported high
confidence in the measured cases and limited scope for generalization.

| Method | Finding | Elapsed s | Tests s | Build s | Panel |
| --- | --- | ---: | ---: | ---: | --- |
| 3ca1b8a58 | 90670547c | 95.315 | 0.42 | 4.93 | Changed half to quarter |
| 36b851f3e | c5808ee05 | 101.163 | 0.41 | 4.92 | Dropped half and used the module's own cases |

Both initially tried to preview before writing the module. Both created
the missing evaluator and retried. They used the supplied Python when
the bare python command was missing. The first author tried to read
the original narrative as a receipt. The supplied companion worked.
Each used the agent guides and command help.

The two submissions merged unchanged at 51cca61c7. Seven combined
tests passed in 0.46 s. The two benchmarks took 8.48 s to build in a
separate review copy, reusing the four shared products. Each of the
six subject runs used the expected name. At each individual tip and
at the merge, all quarter-step values matched the 36-value reference
per extension. The original 360 observations and nine counts matched
with unchanged producer records. All repeat plans required zero jobs.
The supported conclusion remains narrowing on two reused validation
pairs with neither reaching the joint target. Keep the [common
reference result](delivered-experiments.md#a-limit-on-the-interpretation)
separate.

## Check the complete definition

Both preview files inherited the statement that the study was a
registered evaluation. Both authors changed the description before
committing. The first also changed the title. Their other fields
matched the preview. Under [841abc5c](../plan.md#review-a-new-benchmark-description-with-the-method)
reconstruct the edits with the submitted titles, descriptions, module
paths and panel arguments. Use A's replacement in the example above
and B's `--drop half` in place of `--replace half=quarter`. Supply
the description with `--description` on the preview command. Compare
the saved text using the [number-preserving comparison](../check-benchmark-variants.py).

At 282cabfe the CLI and Python returned identical proposals in each
reconstruction. Saving the reviewed previews gave byte-identical
definitions at bdb9ca06b and ac29bd9ec in the two disposable copies.
Neither reconstruction ran a benchmark. All 13 run records stayed
unchanged. Both still checked all original observations and counts.
The new description is optional. When omitted the parent wording
still travels. Read it before relying on the scientific claim.

## Regression checks

Before implementation three focused tests failed for the binding.
The first retry compared the formatting of a JSON array. Checking
the exact numeric tokens independently of whitespace fixed the test.
The editor refused edits to protected placeholders and changed
previews. Wrong benchmark output still failed publication. Environment
and estimate expansion worked before a subject was selected. The
binding checks covered 196 distinct tests including 10 repeated on
the committed version.

The first two description tests failed on the unsupported Python
keyword and agent schema. The corrected version passed 73 distinct
checks across local variants, Python, agent permissions, command
help, handoff and trials. Four focused checks passed again after
integration. The two suites overlap. Two local verification commands
used the same path for logs and a capture directory. Those checks
ran again with separate names. Both integrated revisions preserved
the Digits comparison, all 25 historical objective outcomes and
5,808 statistics.
