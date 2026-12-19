"""Owner-only runner for the fixed synthetic classification evidence trial."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

BENCHMARKS = ("development", "return-visit", "new-people")
SUBJECTS = ("baseline", "candidate")
TRIAL_DIR = "docs/plans/case-context-trial"
PROJECT = f"{TRIAL_DIR}/packet/project"
PACKET = (
    "tuldok.json", "datasets/portraits.json", "notes/methods.md",
    *(f"benchmarks/{name}.json" for name in BENCHMARKS),
    *(f"results/{name}.csv" for name in BENCHMARKS),
    *(f"recipes/{name}.json" for name in SUBJECTS),
)
TIME_CAP = 300
REQUEST_CAP = 20
FILE_CAP = 3 * 1024
PACKET_CAP = 16 * 1024
APP_CAP = 8 * 1024 * 1024
CONTROL_CAP = 128 * 1024
REQUEST_BYTES = 512
ANSWER_BYTES = 16 * 1024
COMMON = "Requests: index | read PATH"
EXTRA = "Extra request: case-context BENCHMARK SUBJECT"
REFUSAL = "Request refused. Use only the request forms and names shown in the launch menu and index."
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def environment():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PYTHON"))}
    return dict(env, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                GIT_OPTIONAL_LOCKS="0", GIT_LITERAL_PATHSPECS="1", GIT_TERMINAL_PROMPT="0",
                GIT_ALLOW_PROTOCOL="", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                LC_ALL="C.UTF-8")


def run(*args, cwd=None, timeout=25):
    result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                            check=False, env=environment(), timeout=timeout)
    if result.returncode:
        raise ValueError("Pinned offline command refused; check selected local commits and tools.")
    return result.stdout


def git(repo, *args):
    return run("git", "-C", str(repo), *args)


def verify_commit(repo, rev):
    if not COMMIT.fullmatch(rev) or git(repo, "cat-file", "-t", rev).strip() != b"commit":
        raise ValueError("Select a complete local commit ID.")


def plain(path, limit):
    # Operator inputs and frozen copies must be ordinary bounded files.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("Select a bounded regular file.")
        data = f.read(limit + 1)
    if len(data) != info.st_size or len(data) > limit:
        raise ValueError("Selected file changed or exceeded its limit.")
    data.decode("utf-8")
    return data


def committed_packet(repo, rev):
    listing = git(repo, "ls-tree", "-r", "-z", rev, "--", PROJECT, f"{TRIAL_DIR}/task.md")
    actual = {}
    for line in listing.split(b"\0")[:-1]:
        header, path = line.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("Only regular committed packet files are allowed.")
        actual[path.decode("utf-8")] = blob
    expected = {f"{PROJECT}/{path}" for path in PACKET} | {f"{TRIAL_DIR}/task.md"}
    if set(actual) != expected:
        raise ValueError("Committed fixture does not match the fixed packet inventory.")
    content = {}
    for path, blob in actual.items():
        size = int(git(repo, "cat-file", "-s", blob))
        if size > FILE_CAP:
            raise ValueError("Committed packet file exceeds its byte limit.")
        raw = git(repo, "cat-file", "blob", blob)
        if len(raw) != size:
            raise ValueError("Committed packet blob size differs.")
        raw.decode("utf-8")
        content[path] = raw
    if sum(len(content[f"{PROJECT}/{p}"]) for p in PACKET) > PACKET_CAP:
        raise ValueError("Committed shared packet exceeds its total byte limit.")
    return ({p: content[f"{PROJECT}/{p}"] for p in PACKET},
            {p: actual[f"{PROJECT}/{p}"] for p in PACKET}, content[f"{TRIAL_DIR}/task.md"])


def unpack_app(repo, rev, target):
    # Only use exact selected app bytes; not dirty/ignored worktree Python.
    data = git(repo, "archive", "--format=tar", rev, "--", "tuldok_project")
    if len(data) > APP_CAP:
        raise ValueError("The pinned package archive exceeds its byte limit.")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for entry in archive:
            rel = Path(entry.name)
            if (not rel.parts or rel.parts[0] != "tuldok_project" or ".." in rel.parts
                    or not (entry.isdir() or entry.isreg())):
                raise ValueError("Expected regular paths in the pinned package archive.")
            path = target / rel
            if entry.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as out, archive.extractfile(entry) as source:
                    shutil.copyfileobj(source, out)


def context_id(benchmark, subject):
    return f"{benchmark}--{subject}.json"


def report_check(raw, rev, benchmark, subject, files, blobs):
    if len(raw) > FILE_CAP:
        raise ValueError("Pinned product response exceeds its byte limit.")
    data = json.loads(raw)
    expected = {"format": "tuldok_case_context_v1", "revision": rev, "project_path": PROJECT,
                "benchmark": f"benchmarks/{benchmark}", "subject": subject,
                "manifest": {"path": "tuldok.json", "blob": blobs["tuldok.json"]},
                "sampling": dict.fromkeys(("independent_unit", "nested_repetitions",
                                           "holdout_status", "case_identity_pairing"), "unknown")}
    if any(data.get(k) != v for k, v in expected.items()) or data.get("scientific_verification") is not False:
        raise ValueError("Product identity or unverified sampling states differ from the contract.")
    for kind, name in (("benchmark", benchmark), ("recipe", subject)):
        path = f"{kind}s/{name}.json"
        definition = json.loads(files[path])
        card = definition["card"]
        reported = data[f"{kind}_context"]
        if (reported["source"] != {"path": path, "blob": blobs[path]}
                or reported["authored_description"] != definition["description"]
                or reported["description_state"] != "declared-unverified"
                or reported["description_truncated"] is not False
                or reported["card"] != {"state": "available", "reference": card,
                                        "source": {"path": card, "blob": blobs[card]},
                                        "content_returned": False}):
            raise ValueError("Product declaration or card citations differ from committed input.")
        if kind == "benchmark" and reported["cases"] != {
                "state": "declared-unverified", "declaration": definition["cases"]}:
            raise ValueError("Product case declaration differs from committed input.")
        if kind == "recipe" and reported.get("reference") != f"recipes/{subject}":
            raise ValueError("Product recipe reference differs from selected subject.")


def write(path, data):
    with path.open("xb") as f:
        f.write(data)


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("ascii")


def prepare(args):
    repo, app = args.repository.resolve(), args.tuldok.resolve()
    verify_commit(repo, args.fixture_revision)
    verify_commit(app, args.app_revision)
    if git(repo, "rev-parse", "--show-toplevel").decode().strip() != str(repo):
        raise ValueError("Select the root of the fixture checkout.")
    files, blobs, task = committed_packet(repo, args.fixture_revision)
    controls = {"task.md": task, "rubric.md": plain(args.rubric, CONTROL_CAP),
                "protocol.md": plain(args.protocol, CONTROL_CAP), "relay.py": plain(args.relay, CONTROL_CAP)}
    controls["runner.py"] = plain(Path(__file__), CONTROL_CAP)
    reports = {}
    with tempfile.TemporaryDirectory(prefix="tuldok-context-exact-") as work:
        unpack_app(app, args.app_revision, Path(work))
        for benchmark in BENCHMARKS:
            for subject in SUBJECTS:
                raw = run(sys.executable, "-E", "-B", "-m", "tuldok_project.case_context",
                          str(repo / PROJECT), "--revision", args.fixture_revision, "--benchmark", benchmark,
                          "--subject", subject, cwd=work)
                report_check(raw, args.fixture_revision, benchmark, subject, files, blobs)
                reports[context_id(benchmark, subject)] = raw
    order = [{"block": block, "route": route, "id": uuid.uuid4().hex[:12]}
             for block, route in trial_order(args.seed)]
    root = args.out.absolute()
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    digests = {}
    for group, group_files in (("packet", files), ("reports", reports), ("controls", controls)):
        for name, data in group_files.items():
            path = root / group / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write(path, data)
            digests[f"{group}/{name}"] = digest(data)
    write(root / "owner.json", json_bytes({
        "fixture_revision": args.fixture_revision, "fixture_tree": git(repo, "rev-parse", f"{args.fixture_revision}^{{tree}}").decode().strip(),
        "app_revision": args.app_revision, "app_tree": git(app, "rev-parse", f"{args.app_revision}^{{tree}}").decode().strip(),
        "controls": {"time_seconds": TIME_CAP, "requests": REQUEST_CAP, "seed": args.seed,
                     "common_menu": COMMON, "candidate_extra": EXTRA, "product_mode": "exact-preflight-replay"},
        "launch_order": order, "sha256": digests,
    }))
    print("Froze 11 shared files, six exact product responses and six launch slots. No participants started.")


def trial_order(seed):
    first = random.Random(seed).randrange(2)
    routes = ("flat", "candidate")
    return [(block, route) for block in range(1, 4)
            for route in routes[::1 if (first + block) % 2 else -1]]


def load(root):
    allocation = json.loads(plain(root / "owner.json", CONTROL_CAP))
    packet = {f"packet/{name}" for name in PACKET}
    reports = {f"reports/{context_id(b, s)}" for b in BENCHMARKS for s in SUBJECTS}
    controls = {f"controls/{name}" for name in ("task.md", "rubric.md", "protocol.md", "relay.py", "runner.py")}
    if set(allocation["sha256"]) != packet | reports | controls:
        raise ValueError("Frozen manifest has the wrong inventory.")
    inputs = {path: plain(root / path, CONTROL_CAP if path in controls else FILE_CAP)
              for path in allocation["sha256"]}
    if (any(digest(data) != allocation["sha256"][p] for p, data in inputs.items())
            or inputs["controls/runner.py"] != plain(Path(__file__), CONTROL_CAP)
            or {k: allocation["controls"][k] for k in
                ("time_seconds", "requests", "common_menu", "candidate_extra", "product_mode")} != {
                    "time_seconds": TIME_CAP, "requests": REQUEST_CAP,
                    "common_menu": COMMON, "candidate_extra": EXTRA, "product_mode": "exact-preflight-replay"}):
        raise ValueError("Frozen input, runner or controls changed.")
    slots = allocation["launch_order"]
    identities = [slot["id"] for slot in slots]
    if ([(slot["block"], slot["route"]) for slot in slots] != trial_order(allocation["controls"]["seed"])
            or len(set(identities)) != len(identities)
            or not all(re.fullmatch(r"[a-f0-9]{12}", identity) for identity in identities)):
        raise ValueError("Frozen launch order is invalid.")
    return allocation, inputs


def selected_trial(allocation, identity):
    if not re.fullmatch(r"[a-f0-9]{12}", identity):
        raise ValueError("Unknown trial ID.")
    for trial in allocation["launch_order"]:
        if trial["id"] == identity and trial["route"] in ("flat", "candidate"):
            return trial
    raise ValueError("Unknown trial ID.")


def dispatch(request, route, revision, inputs):
    try:
        encoded = request.encode("utf-8")
    except UnicodeError:
        return False, REFUSAL
    if len(encoded) > REQUEST_BYTES or any(c < " " or c == "\x7f" for c in request):
        return False, REFUSAL
    parts = request.split()
    if parts == ["index"]:
        return True, json_bytes({"source_revision": revision, "files": sorted(PACKET),
                                 "benchmarks": BENCHMARKS, "subjects": SUBJECTS}).decode("ascii")
    if len(parts) == 2 and parts[0] == "read" and parts[1] in PACKET:
        return True, inputs[f"packet/{parts[1]}"].decode("utf-8")
    if len(parts) == 3 and parts[0] == "case-context" and route == "candidate":
        _, benchmark, subject = parts
        if benchmark in BENCHMARKS and subject in SUBJECTS:
            return True, inputs[f"reports/{context_id(benchmark, subject)}"].decode("utf-8")
    return False, REFUSAL


def log_request(text):
    try:
        byte_count = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        # A pipe can decode invalid UTF-8 as surrogates; the relay must
        # be able to serialize every request, including these refusals.
        return "<request is not valid UTF-8>"
    return text if byte_count <= REQUEST_BYTES else "<request exceeds byte limit>"


def session(args):
    root, identity = args.out, args.trial_id
    allocation, inputs = load(root)
    trial = selected_trial(allocation, identity)
    log_path = root / f"events-{identity}.jsonl"
    result_path = root / f"result-{identity}.json"
    if result_path.exists() or log_path.exists():
        raise ValueError("This slot already has a log or result; never rerun it.")
    for earlier in allocation["launch_order"]:
        if earlier["id"] == identity:
            break
        if not (root / f"result-{earlier['id']}.json").is_file():
            raise ValueError("Earlier slots require a terminal record before this one starts.")
    print(inputs["controls/task.md"].decode("utf-8"), end="\n")
    print(COMMON)
    if trial["route"] == "candidate":
        print(EXTRA)
    print("Owner only: request PARTICIPANT_TEXT | finish PRIVATE_ANSWER | stop | contaminated.")
    input("Press Enter immediately before delivering the brief. ")
    start = time.monotonic()
    accepted, answer, status = [], "", "stopped"
    over_cap = 0
    with log_path.open("x", encoding="utf-8") as log:
        def event(**values):
            log.write(json.dumps(values, ensure_ascii=True) + "\n")
            log.flush()

        event(type="start", utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), monotonic=start)
        while True:
            try:
                line = input("Owner relay: ")
            except EOFError:
                break
            elapsed = time.monotonic() - start
            if line == "contaminated":
                status = "contaminated"
                break
            if elapsed >= TIME_CAP:
                status = "timeout"
                break
            if line == "stop":
                break
            if line.startswith("finish "):
                answer = plain(Path(line[7:]), ANSWER_BYTES).decode("utf-8")
                status = "submitted"
                break
            if line == "request" or line.startswith("request "):
                text = line.removeprefix("request").lstrip(" ")
                if len(accepted) >= REQUEST_CAP:
                    over_cap += 1
                    event(type="over-cap", at_s=elapsed)
                    print("Request cap reached; relay no further evidence.")
                    continue
                ok, response = dispatch(text, trial["route"], allocation["fixture_revision"], inputs)
                ready = time.monotonic() - start
                accepted.append(ok)
                # No owner-detail text is needed even in the private log.
                event(type="request", request=log_request(text), accepted=ok, at_s=elapsed, ready_s=ready,
                      response=response if ready < TIME_CAP else None)
                if ready >= TIME_CAP:
                    status = "timeout"
                    break
                print(response, end="" if response.endswith("\n") else "\n")
            else:
                print("Owner: prefix participant evidence text with request.")
        elapsed = time.monotonic() - start
        event(type="end", status=status, elapsed_s=elapsed)
    write(result_path, json_bytes({"status": status, "answer": answer, "elapsed_s": elapsed,
                                   "answer_words": len(answer.split()), "over_cap_requests": over_cap,
                                   "requests": len(accepted) + over_cap,
                                   "failed_requests": accepted.count(False) + over_cap}))


def export(args):
    allocation, _ = load(args.out)
    selected_trial(allocation, args.trial_id)
    log = args.out / f"events-{args.trial_id}.jsonl"
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    with os.fdopen(os.open(log, flags), encoding="utf-8") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("Select a regular trial log.")
        start = json.loads(source.readline(4096))["monotonic"]
    if not 0 <= time.monotonic() - start < TIME_CAP:
        raise ValueError("Relay deadline passed; retain the last delivered cursor.")
    # Use the same relay format. Stage privately and publish only before the deadline.
    with tempfile.TemporaryDirectory(prefix=".relay-", dir=args.target.parent) as work:
        staged = Path(work) / "responses.json"
        result = run(sys.executable, "-I", "-B", str(args.out / "controls/relay.py"),
                     str(log), "--out", str(staged), "--limit", str(REQUEST_CAP))
        if time.monotonic() - start >= TIME_CAP:
            raise ValueError("Relay deadline passed; retain the last delivered cursor.")
        os.replace(staged, args.target)
    print(result.decode("utf-8"), end="")


def blind(args):
    allocation, _ = load(args.out)
    answers = []
    for slot in allocation["launch_order"]:
        data = json.loads(plain(args.out / f"result-{slot['id']}.json", CONTROL_CAP))
        if data["status"] not in ("submitted", "stopped", "timeout", "contaminated") or not isinstance(data["answer"], str):
            raise ValueError("Every slot needs one terminal record before blinding.")
        answers.append((uuid.uuid4().hex[:12], slot["id"], data["answer"]))
    key = args.out / "owner-blind-key.json"
    if key.exists():
        raise ValueError("Keep the original blind allocation.")
    args.target.mkdir(mode=0o700, parents=False, exist_ok=False)
    random.SystemRandom().shuffle(answers)
    for blind_id, _, answer in answers:
        write(args.target / f"{blind_id}.txt", answer.encode("utf-8"))
    write(key, json_bytes({blind_id: slot for blind_id, slot, _ in answers}))
    print("Send only the anonymous answers and the frozen rubric to scorers.")


def reconcile(args):
    allocation, _ = load(args.out)
    selected_trial(allocation, args.trial_id)
    result = args.out / f"result-{args.trial_id}.json"
    if not args.confirm_session_exited or result.exists():
        raise ValueError("Confirm the original session exited and had no terminal record.")
    raw = plain(args.out / f"events-{args.trial_id}.jsonl", CONTROL_CAP * 4)
    complete = [json.loads(line) for line in raw.splitlines(keepends=True) if line.endswith(b"\n")]
    if not complete or complete[0].get("type") != "start":
        raise ValueError("Cannot infer a start from the existing log.")
    requests = [e for e in complete if e.get("type") == "request"]
    over_cap = sum(e.get("type") == "over-cap" for e in complete)
    terminal = next((e for e in complete if e.get("type") == "end"), None)
    status, elapsed = "stopped", None
    if terminal:
        status, elapsed = terminal["status"], terminal["elapsed_s"]
    if status == "submitted":
        status = "stopped"  # The first answer was not durably captured.
    write(result, json_bytes({"status": status, "answer": "", "elapsed_s": elapsed,
                              "minimum_elapsed_s": max((e["ready_s"] for e in requests), default=0),
                              "answer_words": 0, "over_cap_requests": over_cap,
                              "requests": len(requests) + over_cap,
                              "failed_requests": sum(not e["accepted"] for e in requests) + over_cap,
                              "reconciled": True}))
    print("Recorded the interrupted slot without rerunning it.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    prepare_ = modes.add_parser("prepare")
    for flag in ("repository", "tuldok", "rubric", "protocol", "relay"):
        prepare_.add_argument(f"--{flag}", type=Path, required=True)
    for flag in ("fixture-revision", "app-revision"):
        prepare_.add_argument(f"--{flag}", required=True)
    prepare_.add_argument("--seed", required=True, type=int)
    for name in ("session", "reconcile", "export", "blind"):
        command = modes.add_parser(name)
        if name != "blind":
            command.add_argument("trial_id")
        if name in ("export", "blind"):
            command.add_argument("--target", type=Path, required=True)
        if name == "reconcile":
            command.add_argument("--confirm-session-exited", action="store_true")
    for command in modes.choices.values():
        command.add_argument("--out", type=Path, required=True, help="private owner allocation directory")
    args = parser.parse_args()
    os.umask(0o077)
    actions = {"prepare": prepare, "session": session, "export": export,
               "blind": blind, "reconcile": reconcile}
    try:
        actions[args.command](args)
    except (ValueError, KeyError, OSError, EOFError, subprocess.TimeoutExpired, tarfile.TarError) as error:
        parser.exit(1, f"Owner operation refused: {error}\n")


if __name__ == "__main__":
    main()
