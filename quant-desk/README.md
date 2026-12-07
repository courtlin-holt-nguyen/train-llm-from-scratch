# quant-desk

A Claude Code research desk: a lead (your main session), four subagents, a ledger
that remembers what failed, and a linter that enforces the ledger's rules.

## Setup

1. Create a QuantGPT account and issue a key (ACCOUNT -> "Keys for your AI").
2. Export it in your shell, never in a file here:
   `export QUANTGPT_API_KEY=qg_sk_...`
3. `cd quant-desk && claude`, approve the two project MCP servers (`quantgpt`,
   `playwright`), then check them with `/mcp`.
4. First session: ask Claude to call `describe_capabilities`, list the real tool
   names, and switch on the categories you need. If the names differ from the ones
   in `.claude/agents/*.md`, fix the `tools:` lines (and `KNOWN_MCP` in the tests).
5. Run a question: `/research 200-day moving average on the S&P 500 since 1999 vs buy and hold`

Gmail, Calendar and Drive are account-level connectors (claude.ai settings); nothing
in this folder configures them.

## Layout

| Path | What it is |
|------|------------|
| `CLAUDE.md` | the desk's rules, loaded every session |
| `research.md` | the ledger: one entry per question, never deleted |
| `MEMORY/` | durable facts, read before planning |
| `.claude/agents/` | scout, sweeper, skeptic, librarian |
| `.claude/skills/research/` | the `/research <question>` pipeline |
| `.claude/settings.json` | hook that lints the ledger after every edit |
| `.mcp.json` | QuantGPT (key from env) and Playwright |
| `tools/ledger_lint.py` | the rule checker; `tests/` covers it and the config |

Tests: `python3 -m pytest tests -q`
