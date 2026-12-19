"""Export participant responses from one owner-selected trial log; never run evidence requests."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile

LOG_BYTES = 64 * 1024 * 1024
OUTPUT_BYTES = 16 * 1024 * 1024


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate log key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("nonfinite log value")


def _read(path):
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LOG_BYTES:
            raise ValueError("choose a regular trial event log within the size limit")
        remaining, parts = info.st_size, []
        while remaining:
            part = os.read(fd, min(remaining, 1024 * 1024))
            if not part:
                raise ValueError("trial event log shrank while reading")
            parts.append(part)
            remaining -= len(part)
        return b"".join(parts)
    finally:
        os.close(fd)


def transcript(path, *, after=0, limit=45):
    """Read complete event lines only, selecting requests after a request-count cursor.

    A concurrent writer may have appended a partial final line; it is left
    unread until the next export. Existing complete log entries must be valid.
    The cursor counts requests, including responses withheld by the time cap.
    """
    if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 45:
        raise ValueError("use a nonnegative cursor and a limit from 1 to 45")
    raw = _read(path)
    lines = raw.splitlines(keepends=True)
    responses, withheld = [], []
    requests, selected = 0, 0
    for line in lines:
        if not line.endswith(b"\n"):
            break
        event = json.loads(line, object_pairs_hook=_object, parse_constant=_constant)
        if not isinstance(event, dict):
            raise ValueError("invalid trial event")
        if event.get("type") != "request":
            continue
        requests += 1
        if requests <= after or selected >= limit:
            continue
        request, response = event.get("request"), event.get("response")
        if not isinstance(request, str) or (response is not None and not isinstance(response, str)):
            raise ValueError("invalid request/response entry")
        selected += 1
        if response is None:
            withheld.append(requests)
        else:
            # No owner_error, path, timing, route or owner control is copied.
            responses.append({"request_number": requests, "request": request, "response": response})
    if after > requests:
        raise ValueError("cursor exceeds the complete logged requests")
    result = {"format": "tuldok_trial_relay_v1", "next_request": after + selected,
              "responses": responses, "withheld_requests": withheld}
    if len(_payload(result)) > OUTPUT_BYTES:
        raise ValueError("relay exceeds output limit; choose a smaller request limit")
    return result


def _payload(report):
    return (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def publish(path, report):
    """Publish complete private bytes once; an existing entry, even a link, wins."""
    payload = _payload(report)
    target = Path(path).absolute()
    with tempfile.NamedTemporaryFile(dir=target.parent) as temporary:
        temporary.write(payload)
        temporary.flush()
        os.fsync(temporary.fileno())
        os.link(temporary.name, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event_log", type=Path, help="owner-selected events-TRIAL_ID.jsonl")
    parser.add_argument("--out", required=True, type=Path, help="new private participant-only response file")
    parser.add_argument("--after", default=0, type=int, help="prior next_request cursor")
    parser.add_argument("--limit", default=45, type=int)
    args = parser.parse_args()
    try:
        result = transcript(args.event_log, after=args.after, limit=args.limit)
        publish(args.out, result)
    except (OSError, ValueError, UnicodeError) as error:
        parser.exit(1, f"Cannot export trial responses: {error}\n")
    print(f"Exported through request {result['next_request']}; no evidence requests executed.")


if __name__ == "__main__":
    main()
