# Model Committee for Google Antigravity

<p align="center">
  <img src="./assets/logo.svg" width="96" height="96" alt="Model Committee Logo" />
</p>

**Model Committee** (`model-committee`) is a shareable Google Antigravity plugin & skill that lets you assemble a council of **Gemini and 3rd-party models** (such as Claude Opus/Sonnet, GPT-OSS, Gemini 4 Hydrogen/Carbon/Argon, and Gemini Flash) inside any conversation.

When invoked, each selected model **independently** researches and answers your question first, then deliberates for **up to 3 structured rounds** to reach genuine consensus. The main agent acts as an impartial **Committee Chair**, bringing back either a unified consensus answer or a clear breakdown of split camps — and **automatically applies this committee workflow to all follow-up questions** in the conversation.

---

## How It Works

```mermaid
flowchart TD
    U["User Question (Q1, Q2, ...)"] --> C["Committee Chair (Main Agent)"]
    C --> R0["Phase 2: Blind Independent Research (R0)<br/>Each model researches solo & seals r0_seat.md"]
    R0 --> Check0{"Unanimous in R0?"}
    Check0 -- "Yes (0 debate rounds)" --> Aligned["Consensus Report"]
    Check0 -- "No" --> D1["Debate Round 1..3 (Parallel)<br/>Cross-examine cruxes + verify facts with tools"]
    D1 --> CheckR{"Consensus reached<br/>or Round 3 done?"}
    CheckR -- "Consensus" --> Aligned
    CheckR -- "Next round (< 3)" --> D1
    CheckR -- "After Round 3 (Still split)" --> Split["Split Decision Report<br/>Common ground + Camps + Decision rubric"]
    Aligned --> Warm["Swarm seats sleep at 0 idle token cost<br/>Ready with full memory for Q2, Q3, ..."]
    Split --> Warm
```

### Key Design Highlights
- **Dynamic Live Model & Quota Picker:** Queries `swarm{action: "models", all: true}` at runtime so new Gemini and 3rd-party models appear automatically, complete with an interactive multi-select picker (`ask_question`).
- **True Blind Independence ("Sealed Envelopes"):** Because `swarm` shares one message board, models write their Round 0 (`R0`) research to isolated files (`r0_<seat>.md`) without reading the board and post only a spoiler-free `[R0 SEALED]` ping — eliminating anchoring bias from faster models.
- **Anti-Sycophancy Deliberation Charter:** Models verify contested code, math, or web claims using tools and are instructed never to cave out of politeness or majority pressure — shifting only on stronger evidence or proposing explicit conditional syntheses when assumptions differ.
- **Controlled `O(K)` Parallel Rounds:** Seats only tag `@coordinator` (never `@all` or peers), preventing exponential message storms and enforcing a strict 3-round cap.
- **Persistent Warm Committee Across Follow-Ups:** Swarm workers stay `waiting` at **zero idle token cost** between turns while keeping full conversational memory for `Q2`, `Q3`, and beyond.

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

- **Interactive model picker first:**
  ```text
  /model-committee
  ```
- **Pick models + ask a question immediately:**
  ```text
  /model-committee Compare Postgres logical replication vs. Debezium + Kafka for CDC at 10k writes/sec.
  ```
- **Pre-specify your committee models:**
  ```text
  Form a model committee with Claude Opus, Gemini 4 Hydrogen, and GPT-OSS to audit our auth middleware for race conditions.
  ```

### Mid-Conversation Roster Controls
Once active, **all follow-up questions** automatically go through the committee until you end it. You can also say:
- *"Add Gemini 3.8 Flash to the committee"*
- *"Remove GPT-OSS from the committee"* or *"Switch Claude Sonnet to Claude Opus"*
- *"Ask just Claude Opus to expand on its second point"*
- *"Exit committee mode"* (returns to normal single-agent replies)

---

## Repository Layout

```text
model-committee/
├── plugin.json                              # Antigravity plugin manifest
├── assets/
│   └── logo.svg                             # Plugin icon (light & dark theme ready)
├── skills/
│   └── model-committee/
│       ├── SKILL.md                         # Chair orchestration runbook
│       └── references/
│           └── templates.md                 # Worker charters, round prompts & report templates
├── README.md
└── LICENSE
```
