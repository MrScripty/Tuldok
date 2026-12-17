# Share an ordinary validation comparison

Your colleague has two working commands and wants a Tuldok project
they can rerun from Git. Use the supplied checkout, CPU and DATA.
Follow the existing scientific protocol. Adopt the two **validation**
commands below for your assigned task. Keep every original file and
command usable unchanged. No new science, final evaluation, tuning,
historical rebuilds or other panels. Work offline on one numerical
thread with the installed packages only.

* Digits uses PROTOCOL.md. DATA is the original archive.
  Run `"$CPU" -B digits.py "$DATA" "$out/controls.csv" --baseline`
  and `"$CPU" -B digits.py "$DATA" "$out/validate.csv"`.
  Allow 60 seconds per job.
* Lab uses docs/equal-duration-protocol.md. DATA is the original
  local training bank with manifest and all 28 cases. No Cargo or
  recorder work. Run `"$CPU" -m surrogate.experiments.equal_duration
  baseline "$DATA" "$out/baseline.json"` and the same command with
  validation in place of baseline in both places. Allow 60 seconds
  per Python evaluation here.

Choose your own approach using public Tuldok commands and docs.
Use a new project directory named project. Obtain both exploratory
working-file results in Tuldok before committing the definitions.
Then commit, rebuild both from Git, check every output against the
exploratory run, and leave a portable validation receipt for both.
Review all commands and inputs before allowing work. Keep private
inputs, paths, products, logs and settings outside Git. Use ordinary
code as needed. Do not edit internal records or use private APIs or SQL.

Commit a short REPLAY.md with the question, one observed comparison,
the controls, one limitation and what a colleague should do next.
Include exact prerequisites and how to check and reproduce with the
receipt. Verify an unchanged repeat needs no jobs. Leave Git clean.

Source your private env.sh before each shell command. Run mark start
before reading these instructions. Run mark baseline and mark second
when each exploratory result is usable, mark verified when every
committed output has matched, then mark finish after handoff checks.
Use timed NAME COMMAND ... for substantive commands. Keep private
notes in $D/observations on steps, help, errors and repeated work,
including anything you had to infer, rewrite or look up. Stop after
600 seconds even if incomplete. Retain failures.
