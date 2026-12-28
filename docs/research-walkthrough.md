# Can you reproduce a research decision?

You have received a study of two models that route support requests.
The author changed the smoothing setting. Decide whether to adopt
that change, using evidence you can reproduce on your machine.

Use the supplied clean Tuldok clone, CPU interpreter and local wheels.
Your facilitator will give you the paths. Work in this disposable
clone and keep all changes local. The exercise runs entirely on CPU
and should take at most 45 minutes. You can stop at any time.

## What to do

1. Install a private Tuldok profile and check that it works. Inspect
   `examples/text-intents/project` and the code it will execute.
   Check whether you can reproduce the published `routing` benchmark
   with the supplied study interpreter. Explain any problem you find.
   Use the wheels to resolve project requirements before building.
2. Review the plan. Predict how many targets and training runs are
   needed. Build the project and compare your observations with the
   published evidence. Show what you used to decide whether the result
   reproduced and whether the original model met its target.
3. Treat Laplace smoothing as the baseline. Find the message where
   light smoothing increased log loss the most. Show its identifier,
   reference label, both predictions and losses, and the two fit run IDs.
   Explain what the mean and median tell you about the change.
4. Write your recommendation and one follow-up experiment in a new
   `decision.md` at the clone root. Commit only that file. Check what
   Tuldok would rebuild and whether the two fits are still current.

From the checkout, you can start with `python3 -I scripts/install_research.py --help`.
After installation, add `"$PROFILE/bin"` to your PATH. The command
`tu --help` and the [case inspection guide](agent-quickstart.md#find-the-worst-measured-cases)
can help. Use the workspace or CLI as you prefer. Some worked examples
describe expected results. Tell the facilitator if you see them.
Use your own observations in the explanation.

Ask for help when you need it. Mention anything that made you hesitate
or that you would have expected to work differently. You need only
show evidence locally. No uploads, credentials or screen recording
are needed.
