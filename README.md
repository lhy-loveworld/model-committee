# Model Committee for Google Antigravity

<p align="center">
  <img src="./assets/logo.svg" width="96" height="96" alt="Model Committee Logo" />
</p>

**Model Committee** (`model-committee`) is a shareable Google Antigravity plugin & skill that lets you assemble a council of **Antigravity swarm models** (Gemini, Claude Opus/Sonnet, GPT-OSS, etc.) and/or **local headless CLI agents** (**Claude Code** via `claude -p` and **OpenAI Codex CLI** via `codex exec`) inside any conversation.

When invoked, each selected seat **independently** researches and answers your question first, then deliberates for **up to 3 structured rounds** to reach genuine consensus. The main agent acts as an impartial **Committee Chair**, bringing back either a unified consensus answer or a clear breakdown of split camps — and **automatically applies this committee workflow to all follow-up questions** in the conversation.

---

## How It Works

```mermaid
flowchart TD
    U["User Question (Q1, Q2, ...)"] --> C["Committee Chair (Main Agent)"]
    C --> R0["Phase 2: Blind Independent Research (R0)<br/>Swarm seats seal r0_seat.md | Headless CLI seats run via cli_seat.py"]
    R0 --> Check0{"Unanimous in R0?"}
    Check0 -- "Yes (0 debate rounds)" --> Aligned["Consensus Report"]
    Check0 -- "No" --> D1["Debate Round 1..3 (Parallel)<br/>Cross-examine cruxes + verify facts with read-only tools"]
    D1 --> CheckR{"Consensus reached<br/>or Round 3 done?"}
    CheckR -- "Consensus" --> Aligned
    CheckR -- "Next round (< 3)" --> D1
    CheckR -- "After Round 3 (Still split)" --> Split["Split Decision Report<br/>Common ground + Camps + Decision rubric"]
    Aligned --> Warm["Swarm seats sleep at 0 idle tokens &<br/>CLI seats persist session_id/thread_id for Q2, Q3, ..."]
    Split --> Warm
```

### Key Design Highlights
- **Swarm, Headless CLI, or Hybrid Committees:** Mix Antigravity `swarm` models with locally installed **Claude Code (`claude -p`)** and **OpenAI Codex CLI (`codex exec`)** seats in parallel — or run a 100% CLI-only committee with no swarm workers needed.
- **Dynamic Live Model & CLI Discovery:** Queries `swarm{action: "models", all: true}` and probes installed local CLIs (`scripts/cli_seat.py probe`) at runtime, presenting an interactive multi-select picker (`ask_question`).
- **True Blind Independence ("Sealed Envelopes"):** Swarm seats write Round 0 (`R0`) answers to isolated files (`r0_<seat>.md`) without reading the board and post only a spoiler-free `[R0 SEALED]` ping; headless CLI seats receive `question.md` over `stdin` with zero exposure to `<SCRATCH>` paths, while `cli_seat.py` writes `r0_<seat>.md` directly from the host process — eliminating anchoring bias.
- **Read-Only Sandboxed Research:** Headless CLI seats default to strict read-only execution (`claude -p --permission-mode dontAsk --allowedTools Read,Glob,Grep,WebSearch,WebFetch --disallowedTools Edit,Write,NotebookEdit`; `codex exec --sandbox read-only` / `-c sandbox_mode="read-only"`).
- **Persistent Context Across Rounds & Follow-Ups:** Swarm workers stay `waiting` at **zero idle token cost** between turns, while `cli_seat.py` saves each CLI seat's `session_id` / `thread_id` under `<SCRATCH>/cli_sessions/<seat>.json` and automatically resumes it (`--resume` / `codex exec ... resume`) across `D1..D3` and `Q2`, `Q3`, ...
- **Anti-Sycophancy Deliberation Charter:** Seats verify contested code, math, or web claims using tools and are instructed never to cave out of politeness or majority pressure — shifting only on stronger evidence or proposing explicit conditional syntheses when assumptions differ.

---

## Headless CLI Support (Claude Code & Codex CLI)

To use local headless CLI seats, install and authenticate whichever CLI(s) you want on your machine (Python 3 standard library only — no extra pip packages required):

- **Claude Code (`claude`)**: Auto-discovered on `PATH`, `~/.local/bin`, `~/.claude/local`, `~/.claude/remote/ccd-cli` (Claude Desktop remote SSH), nvm/volta/bun/homebrew, or via `CLAUDE_BIN`. Must be authenticated locally on the host (`claude auth login`, `claude setup-token`, or `ANTHROPIC_API_KEY`; note that Claude Desktop remote SSH installs the binary under `~/.claude/remote/ccd-cli/` without persisting local OAuth credentials for standalone headless runs).
- **OpenAI Codex CLI (`codex`)**: Auto-discovered on `PATH`, `~/.local/bin`, `~/.codex/packages/standalone/current/bin`, nvm/volta/bun/homebrew, or via `CODEX_BIN`. Authenticate with `codex login` or `OPENAI_API_KEY`.

The bundled helper [`skills/model-committee/scripts/cli_seat.py`](./skills/model-committee/scripts/cli_seat.py) handles:
- `probe` — detects installed `claude` / `codex` binaries (including common non-login shell locations), versions, and local authentication status (`claude auth status` / `codex login status`).
- `run` / `run-batch` — executes one or many CLI seats concurrently in read-only mode, captures structured JSON/JSONL output, strips nested `CLAUDECODE` env vars, re-applies model/effort/read-only flags on resumed Claude runs, uses `-c sandbox_mode="read-only"` on resumed Codex runs, and persists `session_id` / `thread_id` per seat.
- `status` / `reset` — inspects or clears saved per-seat session state.

---

## Installation

This repository is packaged as an **Antigravity Plugin** (`plugin.json` + `skills/model-committee/`), so you can install it as a one-command plugin **or** copy the standalone skill folder directly.

> [!IMPORTANT]
> If you previously installed `model-committee` manually in `~/.gemini/config/skills/model-committee`, remove that folder before installing the plugin version so you don't have duplicate copies.

### Option 1: Antigravity CLI (1 Command)
```bash
agy plugin install https://github.com/lhy-loveworld/model-committee
```

### Option 2: Ask Antigravity Directly in Chat
Paste this into any Antigravity conversation on another device:
> Install the `model-committee` plugin from `https://github.com/lhy-loveworld/model-committee` into `~/.gemini/config/plugins/model-committee`.

### Option 3: Manual Clone / Copy (Global or Project-Scoped)

**Global plugin (macOS / Linux):**
```bash
git clone https://github.com/lhy-loveworld/model-committee ~/.gemini/config/plugins/model-committee
```

**Global plugin (Windows PowerShell):**
```powershell
git clone https://github.com/lhy-loveworld/model-committee "$HOME\.gemini\config\plugins\model-committee"
```

**Workspace / Team Repository (`.agents/skills/`):**
Copy `skills/model-committee` into `<your-repo>/.agents/skills/model-committee` and commit it to share with teammates automatically.

---

## Usage

Invoke the skill in any conversation with **`/model-committee`** or natural language:

- **Interactive model & CLI picker first:**
  ```text
  /model-committee
  ```
- **Pick seats + ask a question immediately:**
  ```text
  /model-committee Compare Postgres logical replication vs. Debezium + Kafka for CDC at 10k writes/sec.
  ```
- **Hybrid committee (Antigravity swarm + local headless CLIs):**
  ```text
  Form a model committee with Gemini 4 Hydrogen, headless Claude Code (opus), and headless Codex CLI to audit our auth middleware for race conditions.
  ```
- **Headless CLI-only committee:**
  ```text
  Convene a committee with headless Claude Code and Codex CLI to review our database migration plan.
  ```

### Mid-Conversation Roster Controls
Once active, **all follow-up questions** automatically go through the committee until you end it. You can also say:
- *"Add headless Codex CLI to the committee"* or *"Add Gemini 3.8 Flash to the committee"*
- *"Remove GPT-OSS from the committee"* or *"Switch Claude Code to sonnet"*
- *"Ask just Codex CLI to expand on its second point"*
- *"Exit committee mode"* (returns to normal single-agent replies)

---

## Testing

Run the unit tests (uses mock `claude` and `codex` binaries, no API keys required):

```bash
python3 -m unittest discover -s tests -v
```

---

## Repository Layout

```text
model-committee/
├── plugin.json                              # Antigravity plugin manifest
├── assets/
│   └── logo.svg                             # Plugin icon (light & dark theme ready)
├── skills/
│   └── model-committee/
│       ├── SKILL.md                         # Chair orchestration runbook (Swarm + Headless CLI)
│       ├── references/
│       │   └── templates.md                 # Swarm & CLI charters, manifests, round prompts & reports
│       └── scripts/
│           └── cli_seat.py                  # Headless Claude Code & Codex CLI seat runner (stdlib-only)
├── tests/
│   └── test_cli_seat.py                     # Unit tests with mock claude & codex CLIs
├── README.md
└── LICENSE
```
