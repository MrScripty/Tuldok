#!/usr/bin/env bash
# Coordinator only. Use a disposable profile, an installed NumPy CPU runtime and a new folder.
set -eu
umask 077
case "$2" in paired|numeric) ;; *) exit 2 ;; esac
mkdir "$1"
cd "$1"
git init -q -b practice
cat > example.py <<'PY'
"""Synthetic rows, independent of any research project."""
import csv
from pathlib import Path
import sys

import numpy as np

with Path(sys.argv[1]).open('x', newline='') as stream:
    writer = csv.writer(stream)
    writer.writerow(['case', 'truth', 'original', 'current', 'vote', 'relative', 'absolute'])
    for i in np.arange(23):
        changed = sys.argv[2] == 'changed'
        writer.writerow([f'sample-{i:02}', 'A', 'A', 'B' if i == 2 else 'A',
                         'B' if changed and i == 21 else 'A',
                         '2e-10' if i in (8, 22) else '1e-11', '1e-12' if i == 8 else '2e-12'])
PY
runtime=$("$CPU" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
version=$("$CPU" -c 'import numpy; print(numpy.__version__)')
for step in original changed; do
    tu script --python "$runtime" --package "numpy=$version" --seconds 60 --output rows=rows.csv \
        project "$step" -- python example.py '{output}/rows.csv' "$step"
done
git add example.py project
git diff --cached --check
git commit -qm 'Define a synthetic control exercise'
tu build project steps/changed steps/original --connect cpu="$CPU" --yes
case "$2" in
    paired)
        view='{"target":"changed","output":"rows","outcome":"regressed",
               "compare":{"target":"original","output":"rows","key":"case","truth":"truth",
                          "prediction":"current","baseline":"original"},"controls":{"agreement":["vote"]}}'
        ;;
    numeric)
        view='{"target":"changed","output":"rows","columns":["case","relative"],
               "controls":{"key":"case","limits":[{"column":"relative","maximum":"1e-10",
                            "fallback":{"column":"absolute","maximum":"1e-12"}}]}}'
        ;;
esac
mkdir -p project/notes
printf '%s\n' "$view" | tu handoff project --validation steps/changed --validation steps/original \
    --question 'Do the selected controls hold on every synthetic case?' \
    --outcome 'Check the saved comparison before deciding.' \
    --limitation 'Synthetic exercise only.' --next-experiment 'Inspect any exception.' \
    --evidence 'Use the author criteria in the saved view across all cases.' \
    --view - > practice.md
mv practice.md project/notes/validation-case.md
git add project/notes/validation-case.md
git diff --cached --check
git commit -qm 'Record the practice comparison'
tu resume project project/notes/validation-case.md --view
