# Return a completed study to the original decision

[Registered task](../plan.md#return-a-completed-study-to-the-originating-decision) · [Brief](../return-study-brief.md) · [Researcher guide](../../../researcher-quickstart.md#read-and-record-a-follow-up)

The Digits decision asked for a repeated test. The author had completed
it in a separate report. Two unfamiliar Sol Low agents started at
47755c8 in private checkouts. Both preserved the original note as a
byte prefix, kept its two cited studies, added one checkable follow-up
and committed only the decision. Both previewed one validation job.
Neither requested or ran work or needed operator help.

| Route | What the author did | Fields preserved verbatim |
| --- | --- | --- |
| Before, 8ad4bef | Extracted study fields from JSON, used Git to find revisions and appended source and producer details to the evidence. Linked the comparison separately in the draft command. | 3 of 4 |
| After, 762788f | Found the generated command via experiment notes and the study summary. Reviewed the draft and diff before committing. | 4 of 4 |

The first agent narrowed a truncated guide read to the relevant
sections. The second tried previewing after copying the draft into
the checkout. Git changes prevented review until the commit. To check
before committing, keep the draft outside the clean checkout and run
`tu resume project DRAFT.md --followup 1` for this first follow-up.
We confirmed this with the browser download. Each route has one
observation. Neither productivity nor human preference was measured.

## One source for the draft

At e1b1ce94 the CLI, Python, agent and Train can use the selected
committed study. The draft takes its four fields and comparison link
from the same bytes. The check on the selected study rejects a stale
choice. A manual report remains available. Switching modes preserves
typed text and discards an obsolete preview. The author reviews the
download before changing Git. The browser, CLI, Python and second
agent produced the same 4,712 bytes.

![The author reviews a linked study and draft before downloading](screens/return-study.png)

## What the link checks

A clean replay exposed a difference between opening the study and
following its link. The latter lost the DATA file guidance. The file
digest remained enforced. A regression test also found that a linked
study with a contradictory input declaration could pass inspection.
Both assertions failed before df7c54ff. The [comparison inspector](../../../decisions/project-replay-coverage.md)
now requires the study context and checks prerequisites in one place.
At ac00eac2 the browser exercises compare the two routes before and
after a build, allowing only the link citation to differ.

In a separate private profile we imported the 37,151-byte full-history
bundle of 762788f. The export review found five comparisons. Direct
and linked previews agreed on one CPU setup and one validation job.
After reviewing the command and pinned archive we built just the
linked study. Run 769f706e reproduced a25430b7 at cffb075. Its CSV
matched the standalone output byte for byte. Both routes then planned
zero jobs. The original case still needed its own build. The author’s
interpretation stayed unchecked. No final work was declared or run.

The separate checker reproduced all 1,800 validation appearances of
1,106 distinct examples. Only case 1149 in split 3 improved, from 2
to the true 8. Weighting improved one of five splits, below the
required four. Keep uniform voting. The overlapping splits cannot
establish performance on new writers. See the [study](repeated-votes.md).

## Review order and scope

Review Tuldok 7f95ebc4, e1b1ce94, df7c54ff and ac00eac2 in order.
Digits rc/returned-study takes 47755c8 to 762788f. The separate
audited delivery rc/repeated-decision at fd6bfee remains intact.

The draft initially lacked the Python argument and browser action.
A fixture needed its code root restored and an HTTP test expected
server rejection for a request already rejected by the client.
After corrections, 40 case tests, 36 export, service, HTTP, notes
and Python interface tests, 18 workspace read tests and ten
signed-in exercises passed at e1b1ce94. After the prerequisite fix,
41 case and 34 replay tests passed. We repeated both voting projects
and the initial and rebuilt decision checks, including keyboard
opening, closing, stale selections and narrow layouts. This was a
focused regression run. No historical training campaigns were run.
