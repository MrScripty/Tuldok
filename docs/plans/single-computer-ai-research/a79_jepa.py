"""Check a saved JEPA contrast against the grouped sharp readings."""

from itertools import combinations
import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
from tuldok_project import v1

if not __debug__:
    raise SystemExit("Run with assertions enabled.")
project, archive = map(Path, sys.argv[1:])
pins = {
    "study": "9abc1ca0472fdbae10a4a4494af1374e6ef8ee8bd7fabac519227d5281c816b1",
    "replay": "bc000e96af3aaeb016765160911541b08a05a20b593710dd4a3f0d6bbac88555",
}
for key in ("study", "replay"):
    data = archive / key / "outputs"
    assert sha256((data / "products.json").read_bytes()).hexdigest() == pins[key]
    report = v1.compare_saved_seeds(
        project, data, "test", "sharp", arms=["objective", "direct", "jepa"], limit=1
    )
    assert len(report["runs"]) == 12 and report["cases"] == 64
    assert not report["fit_lineage_verified"]
    (change,) = report["comparisons"]
    series = {k: [] for k in ("pooled", "density", "magnitude", "interaction")}
    for row in report["runs"]:
        panel = {}
        for arm, fit in row["arms"].items():
            doc = json.loads((data / fit["run_id"] / "results.json").read_bytes())
            assert doc["subject"] == f"{arm}-s{row['seed']}"
            panel[arm] = {
                (r["case"], r["group"]["method"], r["group"]["future"]): r["value"]
                for r in doc["values"]
                if r["metric"] == "sharp"
            }
        assert (
            panel["direct"].keys() == panel["jepa"].keys()
            and len(panel["direct"]) == 256
        )
        diff = {k: v - panel["direct"][k] for k, v in panel["jepa"].items()}
        for name in ("density", "magnitude"):
            series[name].append(mean(d for k, d in diff.items() if k[1] == name))
        series["pooled"].append(mean(diff.values()))
        series["interaction"].append(series["density"][-1] - series["magnitude"][-1])
    result = {}
    for name, values in series.items():

        def leave_out(omit):
            return mean(x for i, x in enumerate(values) if i not in omit)

        bounds = [leave_out(pair) for pair in combinations(range(len(values)), 2)]
        result[name] = dict(
            mean=mean(values),
            median=median(values),
            minimum=min(bounds),
            maximum=max(bounds),
            positive=sum(v > 0 for v in values),
            negative=sum(v < 0 for v in values),
        )
        if name == "pooled":
            assert all(
                abs(x - y) < 1e-15
                for x, y in zip(change["by_seed"], values, strict=True)
            )
            s = change["seed"]
            assert abs(s["median"] - median(values)) < 1e-15
            for pair, bound, goal in zip(
                s["omit_two_indices"],
                s["omit_two_range"],
                [min(bounds), max(bounds)],
                strict=True,
            ):
                assert abs(leave_out(pair) - goal) < 1e-15 and abs(bound - goal) < 1e-15
    print(json.dumps(dict(copy=key, results=result), allow_nan=False))
    if key == "study":
        original = result
    else:
        assert result == original
