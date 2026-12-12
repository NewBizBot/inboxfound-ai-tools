"""Local, deterministic audit of an email verification export. Python 3.10+."""
import argparse
import csv
import io
import json
import os
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

SOURCES = {
    "generic": ((), ()),
    "apollo": (("email", "primary email"), ("email status", "primary email status")),
    "zerobounce": (("zb email", "zb email address"), ("zb status", "zero bounce status", "zerobounce status")),
    "millionverifier": (("mv email",), ("mv result", "mv status", "millionverifier result", "millionverifier status", "million verifier result")),
}
VERDICTS = {"catchall": "catch_all", "acceptall": "accept_all", "unknown": "unknown", "risky": "risky"}
ADDRESS = re.compile(r"[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9-]+(?:\.[a-z0-9-]+)+")


def audit(raw, source):
    text = raw.decode("utf-8-sig").lstrip("\r\n")
    first = re.sub(r'"(?:[^"]|"")*"', "", text.split("\n", 1)[0])
    delimiter = max(",;\t", key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    headers = [re.sub(r"[ _-]+", " ", s.strip().lower()) for s in next(reader, [])]

    def column(*groups):
        for group in groups:
            matches = [i for i, h in enumerate(headers) if h in group]
            if len(matches) > 1:
                raise ValueError("ambiguous header")
            if matches:
                return matches[0]
        return None

    email_fields, status_fields = SOURCES[source]
    email = column(email_fields, ("email", "email address", "work email", "business email"))
    status = column(status_fields, ("result",) if source == "millionverifier" else (),
                    ("status", "email status", "verification status", "verifier status", "result"))
    flag = column(("primary email catch all status", "primary email catchall status")) if source == "apollo" else None
    prior = column(("inboxfound status",))
    if email is None or (status is None and flag is None):
        raise ValueError("missing header")

    counts = Counter()
    candidates = []
    total = 0
    unresolved = 0
    for cells in reader:
        if not any(c.strip() for c in cells):
            continue
        total += 1
        if total > 10_000 or len(cells) > len(headers):
            raise ValueError("invalid dimensions")

        def value(index):
            return cells[index].strip().lower() if index is not None and index < len(cells) else ""

        address = value(email)
        counts[address] += 1
        token = re.sub(r"[\s_-]+", "", value(status))
        if token in ("", "unverified") and re.fullmatch(r"true|yes|1|(?:catch|accept)[ _-]?all", value(flag)):
            token = "catchall"
        if token not in VERDICTS:
            continue
        unresolved += 1
        if value(prior) not in ("", "pending", "retry"):
            continue
        if len(address) <= 254 and ADDRESS.fullmatch(address):
            candidates.append((address, VERDICTS[token]))

    if not total:
        raise ValueError("no records")
    rows = [(email, verdict) for email, verdict in candidates if counts[email] == 1]
    summary = dict(rows=total, unresolved=unresolved, unresolved_percent=round(100 * unresolved / total, 2),
                   excluded_unresolved=unresolved - len(rows), eligible=len(rows))
    return summary, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--source", choices=SOURCES, default="generic")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify-micros", type=int)
    args = parser.parse_args()
    if args.verify_micros is not None and args.verify_micros < 0:
        parser.error("Provide a nonnegative unit rate.")
    try:
        with args.input.open("rb") as handle:
            raw = handle.read(1_000_001)
        if len(raw) > 1_000_000:
            parser.error("Use a UTF-8 file of at most 1 MB.")
        summary, rows = audit(raw, args.source)
        if args.verify_micros is not None:
            summary["maximum_usd"] = str(Decimal(len(rows) * args.verify_micros) / 1_000_000)
        if args.output:
            fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as out:
                writer = csv.writer(out)
                writer.writerow(["email", "status"])
                writer.writerows(rows)
    except (OSError, csv.Error, ValueError):
        parser.error("Check UTF-8 encoding, email and verdict headers, 10,000-row limit and unused output path.")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
