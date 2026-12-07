#!/usr/bin/env python3
"""Lint the research ledger so the desk's rules are enforced by code, not by trust.

Usage: python3 tools/ledger_lint.py [path/to/research.md]

Exit codes: 0 = clean, 1 = rule violations, 2 = ledger could not be read.
Problems are written to stderr, one per line.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = {"open", "accepted", "dead"}
VERDICTS = {"DATA VALIDATED", "TRADE-OFF", "NO EDGE"}
PENDING = "pending"
REQUIRED = ("status", "verdict", "sweep", "skeptic", "next")
OPTIONAL = ("notes",)
MAX_BYTES = 5 * 1024 * 1024

_HEADER = re.compile(r"^##\s+(Q-\d{3,})(?:\s+(.*))?$")
_FIELD = re.compile(r"^([A-Za-z_]+):(.*)$")
_EMPTYISH = {"", PENDING, "n/a", "na", "none", "-", "tbd", "todo"}


@dataclass
class Entry:
    qid: str
    question: str
    line: int
    fields: dict[str, str] = field(default_factory=dict)


def _is_unfilled(value: str) -> bool:
    """True for blanks, 'pending'-style stubs and leftover <template> placeholders."""
    v = value.strip()
    return v.lower() in _EMPTYISH or bool(re.search(r"<[^>]*>", v))


def lint_text(text: str) -> list[str]:
    """Return a list of human-readable problems; empty means the ledger is clean."""
    problems: list[str] = []
    entries: list[Entry] = []
    current: Entry | None = None
    in_fence = False

    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith("## "):
            m = _HEADER.match(line)
            if not m:
                problems.append(f"line {n}: heading is not '## Q-NNN  <question>': {line!r}")
                current = None
                continue
            current = Entry(m.group(1), (m.group(2) or "").strip(), n)
            entries.append(current)
            continue
        if current is None:
            continue
        m = _FIELD.match(line)
        if not m:
            continue  # free-form note lines inside an entry are allowed
        key, value = m.group(1).lower(), m.group(2).strip()
        if key not in REQUIRED and key not in OPTIONAL:
            problems.append(f"line {n}: {current.qid}: unknown field '{key}'")
        elif key in current.fields:
            problems.append(f"line {n}: {current.qid}: duplicate field '{key}'")
        else:
            current.fields[key] = value

    if in_fence:
        problems.append("unclosed ``` code fence: entries after it are not being checked")

    seen: dict[str, int] = {}
    for e in entries:
        where = f"line {e.line}: {e.qid}"
        if e.qid in seen:
            problems.append(f"{where}: duplicate id (first used on line {seen[e.qid]})")
        seen.setdefault(e.qid, e.line)
        if _is_unfilled(e.question):
            problems.append(f"{where}: missing question")

        missing = [k for k in REQUIRED if k not in e.fields]
        if missing:
            problems.append(f"{where}: missing field(s): {', '.join(missing)}")

        status = e.fields.get("status")
        verdict = e.fields.get("verdict")
        status_ok = status in STATUSES
        verdict_ok = verdict in VERDICTS or verdict == PENDING
        if status is not None and not status_ok:
            problems.append(f"{where}: status must be one of {sorted(STATUSES)}, got {status!r}")
        if verdict is not None and not verdict_ok:
            problems.append(
                f"{where}: verdict must be 'pending' or one of {sorted(VERDICTS)}, got {verdict!r}"
            )
        if not (status_ok and verdict_ok):
            continue

        if verdict == PENDING and status != "open":
            problems.append(f"{where}: verdict 'pending' is only allowed while status is 'open'")
        if verdict == "NO EDGE" and status != "dead":
            problems.append(f"{where}: NO EDGE must have status 'dead'")
        if status == "accepted":
            if verdict != "DATA VALIDATED":
                problems.append(f"{where}: only DATA VALIDATED can be accepted, got {verdict!r}")
            for key in ("sweep", "skeptic"):
                if key in e.fields and _is_unfilled(e.fields[key]):
                    problems.append(f"{where}: accepted without a completed '{key}'")
            if re.match(r"\s*broken\b", e.fields.get("skeptic", ""), re.IGNORECASE):
                problems.append(f"{where}: accepted although the skeptic broke it")
        if status == "dead" and "next" in e.fields and _is_unfilled(e.fields["next"]):
            problems.append(f"{where}: dead entries need a 'next' (why it died / do not retest)")

    return problems


def lint_file(path: Path) -> list[str]:
    """Read and lint a ledger file. Raises OSError / ValueError if it cannot be read."""
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise ValueError(f"ledger is {size} bytes, over the {MAX_BYTES} byte limit")
    return lint_text(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("usage: ledger_lint.py [path/to/research.md]", file=sys.stderr)
        return 2
    path = Path(args[0]) if args else Path(__file__).resolve().parent.parent / "research.md"
    try:
        problems = lint_file(path)
    except (OSError, ValueError) as exc:  # UnicodeDecodeError is a ValueError
        print(f"ledger_lint: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"ledger_lint: {p}", file=sys.stderr)
    if problems:
        print(f"ledger_lint: {len(problems)} problem(s) in {path}. Fix the ledger.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
