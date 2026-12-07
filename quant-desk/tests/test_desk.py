"""Tests for the ledger linter and the desk's static configuration.

Run from the quant-desk folder:  python3 -m pytest tests -q
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

DESK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DESK / "tools"))

import ledger_lint  # noqa: E402
from ledger_lint import lint_text, main  # noqa: E402


def entry(qid="Q-001", question="200-day MA on S&P 500 vs buy and hold", **over):
    f = {
        "status": "accepted",
        "verdict": "DATA VALIDATED",
        "sweep": "20 cells, plateau",
        "skeptic": "NOT BROKEN: held-out years, nearby settings, other universes",
        "next": "paper trade and compare with backtest",
    }
    f.update(over)
    body = "\n".join(f"{k}: {v}" for k, v in f.items() if v is not None)
    return f"## {qid}  {question}\n{body}\n"


# ---------- happy paths ----------

def test_empty_and_prose_only_ledgers_are_clean():
    assert lint_text("") == []
    assert lint_text("# Research ledger\n\nintro: prose before any entry\n") == []


def test_valid_entries_of_each_kind():
    text = (
        entry("Q-001")
        + entry("Q-002", status="dead", verdict="NO EDGE", sweep="not run", skeptic="not run",
                next="do not retest without a new reason")
        + entry("Q-003", status="open", verdict="pending", sweep="pending", skeptic="pending",
                next="pending")
        + entry("Q-004", status="open", verdict="TRADE-OFF", next="user to decide")
    )
    assert lint_text(text) == []


def test_notes_field_free_text_and_crlf_are_allowed():
    text = entry("Q-001") + "notes: gross of costs\nsome free-form line, with a colon: later\n"
    assert lint_text(text.replace("\n", "\r\n")) == []


def test_fenced_template_is_ignored():
    template = "```\n## Q-014  <the question>\nstatus: open | accepted | dead\n```\n"
    assert lint_text(template + entry()) == []


# ---------- rule violations ----------

@pytest.mark.parametrize(
    "over, expected",
    [
        ({"verdict": "TRADE-OFF"}, "only DATA VALIDATED can be accepted"),
        ({"verdict": "NO EDGE"}, "NO EDGE must have status 'dead'"),
        ({"verdict": "pending"}, "only allowed while status is 'open'"),
        ({"skeptic": "pending"}, "accepted without a completed 'skeptic'"),
        ({"skeptic": ""}, "accepted without a completed 'skeptic'"),
        ({"skeptic": "<weakest point found>"}, "accepted without a completed 'skeptic'"),
        ({"skeptic": "BROKEN: dies outside the US"}, "skeptic broke it"),
        ({"sweep": "TBD"}, "accepted without a completed 'sweep'"),
        ({"status": "Accepted"}, "status must be one of"),
        ({"status": "open | accepted | dead"}, "status must be one of"),
        ({"verdict": "VALIDATED"}, "verdict must be"),
        ({"verdict": "data validated"}, "verdict must be"),
        ({"next": None}, "missing field(s): next"),
        ({"status": "dead", "verdict": "NO EDGE", "next": ""}, "dead entries need a 'next'"),
    ],
)
def test_violations(over, expected):
    problems = lint_text(entry(**over))
    assert any(expected in p for p in problems), problems


def test_open_entry_cannot_claim_no_edge():
    assert any("NO EDGE must" in p for p in lint_text(entry(status="open", verdict="NO EDGE")))


def test_duplicate_ids_fields_and_unknown_fields():
    assert any("duplicate id" in p for p in lint_text(entry("Q-001") + entry("Q-001")))
    assert any("duplicate field 'status'" in p for p in lint_text(entry() + "status: dead\n"))
    assert any("unknown field 'sharpe'" in p for p in lint_text(entry() + "sharpe: 9.9\n"))


def test_second_status_line_cannot_override_the_first():
    # A later "status: accepted" must be flagged, not silently win.
    text = entry(status="dead", verdict="NO EDGE") + "status: accepted\n"
    assert any("duplicate field" in p for p in lint_text(text))


@pytest.mark.parametrize("heading", ["## Results", "## Q-1  too few digits", "## q-001  lowercase"])
def test_malformed_headings(heading):
    assert any("heading is not" in p for p in lint_text(heading + "\nstatus: open\n"))


def test_missing_question_and_placeholder_question():
    assert any("missing question" in p for p in lint_text(entry(question="")))
    assert any("missing question" in p for p in lint_text(entry(question="<the question>")))


def test_unclosed_fence_cannot_hide_entries():
    hidden = "```\n" + entry(verdict="NO EDGE")
    assert any("unclosed" in p for p in lint_text(hidden))


# ---------- CLI / file handling ----------

def test_main_exit_codes(tmp_path, capsys):
    good, bad = tmp_path / "good.md", tmp_path / "bad.md"
    good.write_text(entry(), encoding="utf-8")
    bad.write_text(entry(verdict="NO EDGE"), encoding="utf-8")
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    assert "NO EDGE" in capsys.readouterr().err
    assert main([str(tmp_path / "missing.md")]) == 2
    assert main([str(tmp_path)]) == 2  # a directory, not a file
    assert main(["a", "b"]) == 2


def test_main_rejects_non_utf8_and_oversized(tmp_path, monkeypatch):
    binary = tmp_path / "bin.md"
    binary.write_bytes(b"\xff\xfe\x00 not utf-8 \x80")
    assert main([str(binary)]) == 2
    big = tmp_path / "big.md"
    big.write_text(entry(), encoding="utf-8")
    monkeypatch.setattr(ledger_lint, "MAX_BYTES", 10)
    assert main([str(big)]) == 2


def test_shipped_ledger_is_clean():
    assert main([str(DESK / "research.md")]) == 0


# ---------- static configuration ----------

AGENTS = sorted((DESK / ".claude" / "agents").glob("*.md"))
READ_ONLY_FILE_TOOLS = {"Read"}
KNOWN_MCP = {
    "query_warehouse", "run_backtest", "run_sweep", "challenge_finding",
    "search_library", "fetch_job",
}


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.+)", text, re.DOTALL)
    assert m, f"{path.name}: missing frontmatter or empty body"
    out = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(":")
        assert sep, f"{path.name}: bad frontmatter line {line!r}"
        out[key.strip()] = value.strip()
    return out


def test_all_four_agents_exist():
    assert [p.stem for p in AGENTS] == ["librarian", "scout", "skeptic", "sweeper"]


@pytest.mark.parametrize("path", AGENTS, ids=lambda p: p.stem)
def test_agent_definitions_are_valid_and_read_only(path):
    fm = frontmatter(path)
    assert fm["name"] == path.stem
    assert fm["description"]
    assert fm["model"] in {"haiku", "sonnet", "opus"}
    tools = [t.strip() for t in fm["tools"].split(",")]
    assert tools and all(tools)
    for tool in tools:
        if tool.startswith("mcp__"):
            server, _, name = tool[len("mcp__"):].partition("__")
            assert server == "quantgpt" and name in KNOWN_MCP, tool
        else:
            assert tool in READ_ONLY_FILE_TOOLS, f"{path.stem} must not have {tool}"


def test_roles_are_separated():
    tools = {p.stem: frontmatter(p)["tools"] for p in AGENTS}
    assert "run_backtest" not in tools["scout"] and "run_sweep" not in tools["scout"]
    assert tools["librarian"].count("mcp__") == 1 and "search_library" in tools["librarian"]
    assert "challenge_finding" in tools["skeptic"] and "run_sweep" not in tools["skeptic"]
    assert frontmatter(DESK / ".claude/agents/skeptic.md")["model"] == "opus"


def test_mcp_config_has_no_literal_secret():
    raw = (DESK / ".mcp.json").read_text(encoding="utf-8")
    cfg = json.loads(raw)["mcpServers"]
    assert cfg["quantgpt"]["url"].startswith("https://")
    assert cfg["quantgpt"]["headers"]["Authorization"] == "Bearer ${QUANTGPT_API_KEY}"
    assert "qg_sk_" not in raw
    assert cfg["playwright"]["command"] == "npx"


def test_no_key_committed_anywhere_in_the_desk():
    for path in DESK.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            if path == Path(__file__).resolve():
                continue
            assert not re.search(r"qg_sk_[A-Za-z0-9]{8,}", path.read_text(errors="ignore")), path


def test_settings_hook_and_skill():
    settings = json.loads((DESK / ".claude/settings.json").read_text(encoding="utf-8"))
    hook = settings["hooks"]["PostToolUse"][0]
    assert hook["matcher"] == "Edit|Write"
    assert "ledger_lint.py" in hook["hooks"][0]["command"]
    skill = frontmatter(DESK / ".claude/skills/research/SKILL.md")
    assert skill["name"] == "research" and skill["description"]
    assert "$ARGUMENTS" in (DESK / ".claude/skills/research/SKILL.md").read_text(encoding="utf-8")
