"""Owner-operated, offline saved-evidence experiment. Python 3.10+; Git."""
import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
REV = "113ad75b13d2742e0b615acfaf82b028fc16c5b8"
PROJECT = "projects/surrogate-lab"
GROUPS = ("K1", "K4")
BENCH = {k: "matched-gpu-generators-and-f64-baseline-" + k.lower() + "-same-64-cases"
         for k in GROUPS}
SUBJECTS = {k: {"learned": "b" + k[1] + "-fixed-viscosity",
                "f64": "f64-n1-" + k.lower()} for k in GROUPS}
STATS = ("mean", "median", "p10", "p90", "min", "max")
CAP = 300
LIMIT = 45
GIT_READ_ENV = {"GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": ""}


def run(*args, cwd=None):
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, check=True,
                              env=dict(os.environ, **GIT_READ_ENV), timeout=25).stdout
    except subprocess.CalledProcessError as error:
        raise ValueError(error.stderr.decode("utf-8", "replace").strip()
                         or "command returned a nonzero status") from error


def git(directory, *args):
    return run("git", "-C", str(directory), *args)


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def git_file(directory, path):
    return git(directory, "show", f"{REV}:{PROJECT}/{path}")


def packet(lab):
    files = {name: (HERE / name).read_bytes() for name in ("task.md", "methods.md")}
    files["manifest"] = git_file(lab, "tuldok.json")
    for group in GROUPS:
        name = BENCH[group]
        for suffix, path in (("def", f"benchmarks/{name}.json"), ("csv", f"results/{name}.csv")):
            files[f"{group}-{suffix}"] = git_file(lab, path)
        subjects = json.loads(files[f"{group}-def"])["subjects"]
        recipe = next(row["recipe"] for row in subjects
                      if row["name"] == SUBJECTS[group]["learned"])
        files[f"{group}-recipe"] = git_file(lab, recipe + ".json")
    return files


def comparison(tuldok, lab, a, b, metric, *, batch=False):
    ka, sa = a
    kb, sb = b
    return json.loads(run(
        sys.executable, "-m", "tuldok_project", "compare-saved-evidence",
        str(lab / PROJECT), "--revision", REV,
        "--baseline-benchmark", BENCH[ka], "--baseline-subject", SUBJECTS[ka][sa],
        "--candidate-benchmark", BENCH[kb], "--candidate-subject", SUBJECTS[kb][sb],
        *(["--metrics", *metric] if batch else ["--metric", metric]), "--json", cwd=tuldok))


def parse_rows(files, k, s):
    rows = csv.DictReader(io.StringIO(files[f"{k}-csv"].decode("utf-8")))
    return {r["metric"]: r for r in rows if r["subject"] == SUBJECTS[k][s] and not r["group"]}


def compare_checked(tuldok, lab, files, a, b, metric):
    p = comparison(tuldok, lab, a, b, metric)
    return validate_report(p, files, a, b, metric)


def validate_report(p, files, a, b, metric):
    if p.get("metric") != metric:
        raise ValueError("candidate metric order or identity mismatch")
    if p["revision"] != REV or p["pairing"]["state"] != "unavailable":
        raise ValueError("candidate does not preserve the pinned revision or absence of case pairing")
    for name, (group, subject) in zip(("baseline", "candidate"), (a, b)):
        row = parse_rows(files, group, subject)[metric]
        record = p[name]
        m = next(m for m in json.loads(files[f"{group}-def"])["metrics"] if m["id"] == metric)
        if record["metric"] != m or record["subject"] != row["subject"] or record["benchmark"] != "benchmarks/" + BENCH[group]:
            raise ValueError(f"{name}: identity, unit or metric mismatch")
        summary = record["summary"]
        for key in ("count", "unavailable"):
            if summary[key] != int(row[key]):
                raise ValueError(f"{name}: {key} mismatch")
        for key in STATS:
            if summary["statistics"][key] != (float(row[key]) if row[key] else None):
                raise ValueError(f"{name}: {key} mismatch")
    return p


def compare_many_checked(tuldok, lab, files, a, b, metrics):
    available = parse_rows(files, *a).keys() & parse_rows(files, *b).keys()
    if (not 1 <= len(metrics) <= 16 or len(set(metrics)) != len(metrics)
            or any(metric not in available for metric in metrics)):
        raise ValueError("choose one to sixteen distinct available metric IDs")
    reports = comparison(tuldok, lab, a, b, metrics, batch=True)
    if not isinstance(reports, list) or len(reports) != len(metrics):
        raise ValueError("candidate batch is not one report per requested metric")
    # Return nothing until every item is checked.
    return [validate_report(report, files, a, b, metric)
            for report, metric in zip(reports, metrics)]


def preflight(tuldok, lab, files, *, batch=False):
    panels = [(k, s) for k in GROUPS for s in SUBJECTS[k]]
    checks = 0
    for a, b in itertools.combinations(panels, 2):
        metrics = sorted(parse_rows(files, *a).keys() & parse_rows(files, *b).keys())
        singles = [compare_checked(tuldok, lab, files, a, b, metric) for metric in metrics]
        checks += len(singles)
        if batch and compare_many_checked(tuldok, lab, files, a, b, metrics) != singles:
            raise ValueError("batch differs from the single-read reports")
    if not checks:
        raise ValueError("no comparisons preflighted")
    return checks


def write_json(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")


def prepare(args):
    tuldok, lab = args.tuldok.resolve(), args.lab.resolve()
    if git(lab, "rev-parse", REV).decode().strip() != REV:
        raise ValueError("wrong Lab commit")
    app = git(tuldok, "rev-parse", "HEAD").decode().strip()
    if git(tuldok, "status", "--porcelain"):
        raise ValueError("candidate Tuldok must be clean to preflight")
    files = packet(lab)
    checks = preflight(tuldok, lab, files, batch=args.batch_metrics)
    root = args.out.resolve()
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    (root / "packet").mkdir()
    for name, data in files.items():
        (root / "packet" / name).write_bytes(data)
    launch = []
    # Three time blocks. One trial per route in each. Alternate which route goes
    # first; randomize the starting side without touching the participant brief.
    sides = ("flat", "candidate")
    start = random.SystemRandom().randrange(2)
    for block in range(1, 4):
        for route in sides[::1 if (start + block) % 2 else -1]:
            launch.append(dict(id=uuid.uuid4().hex[:12], block=block, route=route))
    controls = ["harness.py", "scorecard.md"]
    if (HERE / "relay.py").is_file():
        controls.append("relay.py")
    frozen = {name: digest((HERE / name).read_bytes()) for name in controls}
    write_json(root / "owner.json", dict(tuldok=str(tuldok), lab=str(lab),
               candidate_commit=app, lab_commit=REV, time_cap=CAP, action_cap=LIMIT,
               batch_metrics=args.batch_metrics,
               checks=checks, files={k: digest(v) for k, v in sorted(files.items())},
               frozen=frozen, launch_order=launch))
    print(f"Preflight: {checks} comparison calls matched independently parsed CSV rows.")
    print("No agents run. Next: follow the private launch order in", root / "owner.json")


def load_owner(root):
    owner = json.loads((root / "owner.json").read_bytes())
    files = {name: (root / "packet" / name).read_bytes() for name in owner["files"]}
    if any(digest(v) != owner["files"][k] for k, v in files.items()):
        raise ValueError("packet no longer matches the frozen manifest")
    if any(digest((HERE / k).read_bytes()) != v for k, v in owner["frozen"].items()):
        raise ValueError("driver or sealed scorecard changed")
    return owner, files


def subject_alias(group, value):
    """Accept only an alias or exact ID declared for this panel, never fuzzy labels."""
    panel = SUBJECTS.get(group, {})
    if value in panel:
        return value
    for alias, identity in panel.items():
        if value == identity:
            return alias
    raise ValueError("unknown subject for the selected panel")


def extract_data(parts, files, owner, route):
    if parts == ["index"]:
        index = {"source_revision": REV, "benchmark_names": BENCH, "subjects": SUBJECTS,
                 "metrics": sorted(parse_rows(files, "K1", "learned")),
                 "files": sorted(set(files) - {"task.md"})}
        return json.dumps(index, indent=2)
    if len(parts) == 2 and parts[0] == "read" and parts[1] in files and parts[1] != "task.md":
        return files[parts[1]].decode("utf-8")
    if len(parts) == 3 and parts[0] == "rows":
        k, s = parts[1:]
        s = subject_alias(k, s)
        return json.dumps(parse_rows(files, k, s), indent=2)
    if len(parts) == 6 and parts[0] == "compare" and route == "candidate":
        _, k1, s1, k2, s2, metric = parts
        return json.dumps(compare_checked(Path(owner["tuldok"]), Path(owner["lab"]),
                          files, (k1, subject_alias(k1, s1)), (k2, subject_alias(k2, s2)), metric), indent=2)
    if (len(parts) >= 6 and parts[0] == "compare-many" and route == "candidate"
            and owner.get("batch_metrics", False)):
        _, k1, s1, k2, s2, *metrics = parts
        return json.dumps(compare_many_checked(Path(owner["tuldok"]), Path(owner["lab"]),
                          files, (k1, subject_alias(k1, s1)), (k2, subject_alias(k2, s2)), metrics), indent=2)
    raise ValueError("unknown or unavailable request; see the launch card")


def session(args):
    root = args.out.resolve()
    owner, files = load_owner(root)
    trial = next((r for r in owner["launch_order"] if r["id"] == args.trial_id), None)
    if trial is None:
        raise ValueError("unknown trial ID")
    tuldok, lab = Path(owner["tuldok"]), Path(owner["lab"])
    if git(tuldok, "rev-parse", "HEAD").decode().strip() != owner["candidate_commit"] or git(tuldok, "status", "--porcelain"):
        raise ValueError("candidate revision/worktree changed")
    if packet(lab) != files:
        raise ValueError("live packet no longer agrees with frozen inputs")
    route = trial["route"]
    print(files["task.md"].decode("utf-8"))
    print("Requests: index | read FILE | rows K1|K4 SUBJECT")
    print("SUBJECT: learned|f64 or the exact subject ID listed for that K panel.")
    if route == "candidate":
        print("Extra request: compare BASE_K BASE_SUBJECT CAND_K CAND_SUBJECT METRIC")
        if owner.get("batch_metrics", False):
            print("Extra request: compare-many BASE_K BASE_SUBJECT CAND_K CAND_SUBJECT METRIC [METRIC ...]")
    print("Operator only: request PARTICIPANT_TEXT | finish PATH | stop | contaminated. Don't relay owner paths.")
    started = None
    actions = []
    status, answer = "stopped", ""
    with (root / f"events-{args.trial_id}.jsonl").open("x", encoding="utf-8") as log:
        def event(**x):
            log.write(json.dumps(x, ensure_ascii=False) + "\n")
            log.flush()

        input("Press Enter immediately before sending the brief. ")
        started = time.monotonic()
        event(type="start", utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        while True:
            try:
                line = input("Evidence request / owner control: ").strip()
            except EOFError:
                break
            elapsed = time.monotonic() - started
            if line == "contaminated":
                status = "contaminated"
                break
            if elapsed >= CAP:
                status = "timeout"
                break
            if line == "stop":
                break
            if line.startswith("finish "):
                answer = Path(line[7:]).read_text(encoding="utf-8")
                status = "submitted"
                break
            if line != "request" and not line.startswith("request "):
                print("Operator: prefix participant text with request; controls are owner-only.")
                continue
            request = line.removeprefix("request").lstrip()
            if len(actions) >= LIMIT:
                print("Request cap reached. Relay no more evidence; ask for a partial answer.")
                continue
            successful = False
            detail = None
            try:
                response = extract_data(request.split(), files, owner, route)
                successful = True
            except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
                detail = str(error)
                response = "Request refused. Use the identifiers and request forms in the launch card and index."
            duration = time.monotonic() - started
            actions.append(successful)
            event(type="request", request=request, accepted=successful, at_s=elapsed,
                  ready_s=duration, response=response if duration < CAP else None,
                  owner_error=detail)
            if duration >= CAP:
                status = "timeout"
                break
            print(response)
        elapsed = time.monotonic() - started
        event(type="end", status=status, elapsed_s=elapsed)
    write_json(root / f"result-{args.trial_id}.json",
               dict(status=status, elapsed_s=elapsed, requests=len(actions),
                    failed_requests=actions.count(False), answer=answer))


def reconcile(args):
    """Record an actual interrupted session; never rerun or invent a timestamp."""
    if not args.confirm_session_exited:
        raise ValueError("verify the original session has exited before reconciling")
    root = args.out.resolve()
    owner, _ = load_owner(root)
    if not any(r["id"] == args.trial_id for r in owner["launch_order"]):
        raise ValueError("unknown trial ID")
    result_path = root / f"result-{args.trial_id}.json"
    if result_path.exists():
        raise ValueError("this trial already has a terminal result")
    raw = (root / f"events-{args.trial_id}.jsonl").read_bytes()
    events = []
    truncated_tail = False
    lines = raw.splitlines(keepends=True)
    for i, line in enumerate(lines):
        try:
            events.append(json.loads(line))
        except (ValueError, UnicodeError):
            if i != len(lines) - 1 or line.endswith(b"\n"):
                raise ValueError("event log has a malformed complete record")
            truncated_tail = True
    if not events or events[0].get("type") != "start":
        raise ValueError("missing start event; no participant launch can be inferred")
    requests = [e for e in events if e.get("type") == "request"]
    terminal = next((e for e in events if e.get("type") == "end"), None)
    lower = max((e["ready_s"] for e in requests), default=0.0)
    elapsed = terminal["elapsed_s"] if terminal else args.observed_elapsed
    if elapsed is not None and (not math.isfinite(elapsed) or elapsed < lower):
        raise ValueError("observed elapsed seconds cannot precede the last recorded response")
    if (terminal and args.observed_elapsed is not None
            and args.observed_elapsed != terminal["elapsed_s"]):
        raise ValueError("use the existing terminal elapsed time")
    status = terminal["status"] if terminal else "stopped"
    if status == "submitted":
        status = "timeout" if elapsed >= CAP else "stopped"
    if not terminal and (lower >= CAP or (elapsed is not None and elapsed >= CAP)):
        status = "timeout"
    write_json(result_path, dict(status=status, elapsed_s=elapsed,
               minimum_elapsed_s=lower, requests=len(requests),
               failed_requests=sum(not e["accepted"] for e in requests),
               answer="", reconciled=True, truncated_tail=truncated_tail,
               owner_reason=args.reason))
    print(f"Reconciled existing event log as {status}; no new trial scored.")


def blind(args):
    root = args.out.resolve()
    owner, _ = load_owner(root)
    target = args.target.resolve()
    records = {}
    for row in owner["launch_order"]:
        identity = row["id"]
        f = root / f"result-{identity}.json"
        if not f.is_file():
            raise ValueError("all scheduled trials need a terminal record before blinding")
        result = json.loads(f.read_bytes())
        if result.get("status") not in {"submitted", "stopped", "timeout", "contaminated"} or not isinstance(result.get("answer"), str):
            raise ValueError("a scheduled trial is missing a valid terminal record")
        records[identity] = result["answer"]
    if (root / "owner-blind-key.json").exists():
        raise ValueError("this run has already been blinded; use its original key")
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    mapping = {}
    for identity, answer in records.items():
        blind_id = uuid.uuid4().hex[:12]
        mapping[blind_id] = identity
        (target / (blind_id + ".txt")).write_text(answer, encoding="utf-8")
    write_json(root / "owner-blind-key.json", mapping)
    print("Send the grader only the anonymous answer copies and scorecard, not the key.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("prepare")
    a.add_argument("--tuldok", type=Path, required=True)
    a.add_argument("--lab", type=Path, required=True)
    a.add_argument("--batch-metrics", action="store_true", help="freeze opt-in candidate batch requests")
    b = sub.add_parser("session")
    b.add_argument("trial_id")
    d = sub.add_parser("reconcile")
    d.add_argument("trial_id")
    d.add_argument("--confirm-session-exited", action="store_true")
    d.add_argument("--reason", required=True)
    d.add_argument("--observed-elapsed", type=float, help="actual stopwatch seconds only")
    c = sub.add_parser("blind")
    c.add_argument("--target", type=Path, required=True)
    for mode in (a, b, c, d):
        mode.add_argument("--out", type=Path, required=True, help="private owner run directory")
    args = p.parse_args()
    os.umask(0o077)
    try:
        {"prepare": prepare, "session": session, "blind": blind,
         "reconcile": reconcile}[args.mode](args)
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        p.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
