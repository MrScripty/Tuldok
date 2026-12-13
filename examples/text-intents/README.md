# Routing service requests by intent

Can a multinomial Naive Bayes model give the right intent at least exp(−1)
probability on every evaluation message? This small, authored teaching study
uses 18 training messages and nine separate evaluation messages. Each line
contains the target, a tab and the text. Only tokens in the text enter the
feature vector. Labels, examples and split are visible. This sample cannot
establish performance on real support traffic.

## Try the study

Use Tuldok with PostgreSQL and a committed checkout. Prepare a Python 3.12
environment outside the repository with `numpy==2.3.5`. Open
`examples/text-intents/project/tuldok.json` in the desktop picker. The
**Benchmarks** tab shows the two published summaries before any computation.
**Map** shows how Light smoothing differs from its parent.

1. Under **Train**, connect NumPy on CPU to that environment's Python.
   On **Overview**, choose **Test class probabilities** and **Review plan**.
   Inspect the training import and its permissions. Request the two jobs.
   The check imports your classifier and verifies the labels, priors,
   normalisation and a manually counted token probability. Open the step
   in **Train** to inspect any error. Fix the code in your editor, commit
   the change and request a new plan. Then plan and build the whole project. One recipe uses smoothing 1 and the other uses 0.1.
2. **Annotate** shows the training records and an example review note, authored
   through the browser. **Data** shows the single accepted record under
   **Reviewed requests**. Create another such split via **New definition →
   Dataset → Keep accepted records from a review**. Select the original
   dataset and its task. Save and commit your decisions before building.
   The classifier still trains on all 18 records. To filter training,
   connect a curated split containing all classes as the recipe input.
3. Under **Benchmarks**, click the Light smoothing point. In **Inspect
   cases**, select `messages.txt__6` and compare the reference with the
   prediction. Open **Code, settings and inputs** and follow the training
   and evaluation runs. Switch the table between median and mean. The lower smoothing setting reduces the median loss while raising
   the mean. Both models interpret the sixth delivery-related message as
   account access. Its loss increases from 2.393 to 7.452. The 95% bootstrap
   intervals for mean loss overlap. The tiny sample and this exploratory
   comparison warrant a new evaluation set before choosing a production model.
4. Run `python -m tuldok_project assess examples/text-intents/project routing`
   with the Tuldok interpreter. Expect 12 matching summary statistics and
   eight of nine cases within the original model's target. Absolute tolerance
   1e-12 and relative tolerance 1e-9 allow rounding in double-precision log
   probabilities. The criterion is distinct from reproducing the published
   negative finding.
5. For another experiment, branch a recipe on **Map**, edit its smoothing
   value, keep and save. On **Overview**, edit the benchmark and choose
   **Add a recipe to this benchmark**. Keep, save and commit before rerunning.
   Document findings, write a summary for Git and review changes before sharing.

The two source revisions in the CSV refer to the standalone study in which
the measurements were made. The example is copied into Tuldok with its own
project ID. Its relative code root contains the classifier, authored records
and definitions. Products, histories and individual predictions stay local.

## Rehearse collaboration from scratch

On Linux, with PostgreSQL tools, Node with WebSocket support and Chromium
available, run the following in Tuldok's checkout. The second argument points
to the Python environment with NumPy.

```sh
.venv/bin/python tests/acceptance_text_project.py /absolute/path/to/numpy-env/bin/python
```

The harness starts with the classifier, check script and text files alone. It creates fresh
definitions through browser controls, trains, reviews, branches, scores,
publishes, exports a new Git bundle and clones it. The recipient starts with
a second empty database and project home. The test checks the committed
finding, complete replay, warm reuse and clean Git status in temporary folders.
